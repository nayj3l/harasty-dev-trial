"""Declarative list tables: search, filter, sort and page a queryset from GET params."""

from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone

from apps.money import format_aud


@dataclass
class Column:
    """One table column.

    field may be a dotted path ("supplier.name"); sorting converts "." to "__".
    Sortable columns must be real database fields (or dotted paths to them);
    set sortable=False for properties and methods.
    """

    field: str
    label: str
    sortable: bool = True
    link: bool = False
    format: str | None = None  # "aud", "date" or None


@dataclass
class Filter:
    field: str
    label: str
    choices: list[tuple[str, str]]


def _resolve(obj, path):
    value = obj
    for part in path.split("."):
        if value is None:
            return None
        value = getattr(value, part, None)
        if callable(value):
            value = value()
    return value


def _format(value, fmt, obj=None, path=""):
    display = getattr(obj, f"get_{path}_display", None) if "." not in path else None
    if display is not None and value not in (None, ""):
        return str(display())
    if value is None or value == "":
        return "—"
    if isinstance(value, datetime) and timezone.is_aware(value):
        value = timezone.localtime(value)
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if fmt == "aud":
        return format_aud(value)
    if fmt == "date":
        return value.strftime("%d/%m/%Y")
    return str(value)


def _orm(path):
    return path.replace(".", "__")


@dataclass
class TableResult:
    page: object
    columns: list
    filters: list  # dicts: field, label, choices, value ("" means All)
    q: str
    sort: str  # the effective sort, including the default
    params: dict  # validated GET params: q, sort, page and filter values
    headers: list = field(default_factory=list)

    @property
    def rows(self):
        """List of (obj, cells); each cell is {"text": str, "link": bool}."""
        return [
            (
                obj,
                [
                    {
                        "text": _format(_resolve(obj, c.field), c.format, obj, c.field),
                        "link": c.link,
                    }
                    for c in self.columns
                ],
            )
            for obj in self.page.object_list
        ]

    @property
    def querystring_prev(self):
        return self.querystring(page=self.page.previous_page_number())

    @property
    def querystring_next(self):
        return self.querystring(page=self.page.next_page_number())

    def querystring(self, **overrides):
        """Current params with overrides applied, as "?a=b&...".

        None or "" drops a param. It does not reset the page by itself: pass
        page=None when changing sort, q or a filter.
        """
        merged = {**self.params, **overrides}
        pairs = {k: v for k, v in merged.items() if v not in (None, "")}
        return "?" + urlencode(pairs) if pairs else "?"


@dataclass
class TableSpec:
    model: type
    columns: list
    search_fields: list
    filters: list = field(default_factory=list)
    default_sort: str = "-id"
    page_size: int = 25

    def build(self, request, queryset):
        get = request.GET
        params = {}

        q = get.get("q", "").strip()
        if q:
            params["q"] = q
            cond = Q()
            for name in self.search_fields:
                cond |= Q(**{f"{_orm(name)}__icontains": q})
            queryset = queryset.filter(cond)

        filter_state = []
        for f in self.filters:
            value = get.get(f.field, "")
            choices = [(str(key), label) for key, label in f.choices]
            if value not in {key for key, _ in choices}:
                value = ""
            if value:
                params[f.field] = value
                queryset = queryset.filter(**{_orm(f.field): value})
            filter_state.append(
                {"field": f.field, "label": f.label, "choices": choices, "value": value}
            )

        sortable = {c.field for c in self.columns if c.sortable}
        requested = get.get("sort", "")
        field_name = requested[1:] if requested.startswith("-") else requested
        if field_name in sortable:
            params["sort"] = requested
            sort = requested
        else:
            sort = self.default_sort
        tiebreak = "-pk" if sort.startswith("-") else "pk"
        queryset = queryset.order_by(_orm(sort), tiebreak)

        page = Paginator(queryset, self.page_size).get_page(get.get("page"))
        if get.get("page"):
            params["page"] = page.number

        result = TableResult(
            page=page,
            columns=self.columns,
            filters=filter_state,
            q=q,
            sort=sort,
            params=params,
        )
        result.headers = [self._header(c, result) for c in self.columns]
        return result

    @staticmethod
    def _header(column, result):
        header = {"label": column.label, "sortable": column.sortable, "url": "", "arrow": ""}
        if column.sortable:
            descending = result.sort == column.field
            header["url"] = result.querystring(
                sort=f"-{column.field}" if descending else column.field, page=None
            )
            if result.sort == column.field:
                header["arrow"] = "▲"
            elif result.sort == f"-{column.field}":
                header["arrow"] = "▼"
        return header
