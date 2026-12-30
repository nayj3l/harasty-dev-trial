from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.forms.models import model_to_dict
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.audit.log import diff, record
from apps.files.exporting import export_csv, export_xlsx
from apps.files.pdf import Section, render_pdf
from apps.money import format_aud
from apps.numbering import next_number
from apps.teams.decorators import role_required, team_required
from apps.teams.roles import Role

from .forms import EquipmentForm
from .models import Equipment
from .tables import EQUIPMENT_TABLE

FORM_FIELDS = ["name", "category", "location", "purchase_date", "purchase_price", "status"]
EXPORT_COLUMNS = [
    ("asset_number", "Asset no."),
    ("name", "Name"),
    ("category", "Category"),
    ("location", "Location"),
    ("purchase_date", "Purchased"),
    ("purchase_price", "Price (inc GST)"),
    ("status", "Status"),
]


def _item(request, pk):
    return get_object_or_404(Equipment.objects.for_team(request.team), pk=pk)


def _save_new(request, form):
    item = form.save(commit=False)
    item.team = request.team
    item.asset_number = next_number(request.team, prefix="EQ", width=4)
    item.save()
    record(request, "created", item)
    return item


@team_required
def equipment_list(request):
    qs = Equipment.objects.for_team(request.team)
    table = EQUIPMENT_TABLE.build(request, qs)
    return render(
        request,
        "equipment/list.html",
        {"table": table, "has_items": qs.exists()},
    )


@team_required
def equipment_detail(request, pk):
    return render(request, "equipment/detail.html", {"item": _item(request, pk)})


@role_required(Role.MEMBER)
def equipment_add(request):
    form = EquipmentForm(request.POST or None, instance=Equipment(team=request.team))
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            item = _save_new(request, form)
        messages.success(request, "Equipment added.")
        return redirect("equipment:detail", pk=item.pk)
    return render(request, "equipment/form.html", {"form": form, "item": None})


@role_required(Role.MEMBER)
def equipment_edit(request, pk):
    item = _item(request, pk)
    saved_name = item.name
    before = model_to_dict(item, fields=FORM_FIELDS)
    form = EquipmentForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            item = form.save()
            changes = diff(before, model_to_dict(item, fields=FORM_FIELDS))
            if changes:
                record(request, "updated", item, changes)
        messages.success(request, "Equipment updated.")
        return redirect("equipment:detail", pk=item.pk)
    return render(
        request,
        "equipment/form.html",
        {"form": form, "item": item, "saved_name": saved_name},
    )


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def equipment_delete(request, pk):
    item = _item(request, pk)
    if request.method == "POST":
        with transaction.atomic():
            record(request, "deleted", item)
            item.delete()
        messages.success(request, "Equipment deleted.")
        return redirect("equipment:list")
    return render(request, "equipment/confirm_delete.html", {"item": item})


@role_required(Role.MEMBER)
def equipment_export_xlsx(request):
    items = Equipment.objects.for_team(request.team)
    record(request, "exported", Equipment, {"format": "xlsx", "rows": items.count()})
    return export_xlsx(items, EXPORT_COLUMNS, "equipment")


@role_required(Role.MEMBER)
def equipment_export_csv(request):
    items = Equipment.objects.for_team(request.team)
    record(request, "exported", Equipment, {"format": "csv", "rows": items.count()})
    return export_csv(items, EXPORT_COLUMNS, "equipment")


@team_required
def equipment_pdf(request):
    items = list(Equipment.objects.for_team(request.team).order_by("category", "asset_number"))
    sections = []
    grand = Decimal("0.00")
    for category, _label in Equipment.CATEGORY_CHOICES:
        group = [item for item in items if item.category == category]
        if not group:
            continue
        subtotal = sum((item.purchase_price for item in group), Decimal("0.00"))
        grand += subtotal
        rows = [
            [
                item.asset_number,
                item.name,
                item.location or "-",
                item.purchase_date.strftime("%d/%m/%Y"),
                format_aud(item.purchase_price),
                item.status,
            ]
            for item in group
        ]
        sections.append(
            Section(
                category,
                ["Asset no.", "Name", "Location", "Purchased", "Price", "Status"],
                rows,
                f"{category} subtotal",
                format_aud(subtotal),
            )
        )
    sections.append(Section("", [], [], "Total purchase value", format_aud(grand)))
    return render_pdf("Equipment register", sections, "equipment-report")
