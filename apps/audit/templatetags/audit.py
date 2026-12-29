from django import template

from apps.audit.log import history_for as _history_for

register = template.Library()


@register.simple_tag
def history_for(obj):
    return _history_for(obj)


@register.simple_tag
def change_line(field, values):
    """One line of an entry's changes: "field: old → new" for a pair, else "field: value"."""
    if isinstance(values, (list, tuple)) and len(values) == 2:
        old, new = ("—" if v is None else v for v in values)
        return f"{field}: {old} → {new}"
    return f"{field}: {'—' if values is None else values}"
