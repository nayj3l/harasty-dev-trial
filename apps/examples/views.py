"""Suppliers: the worked example. Each view notes the helper it demonstrates."""

from django.contrib import messages
from django.db import transaction
from django.forms.models import model_to_dict
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.audit.log import diff, record
from apps.files.exporting import export_csv, export_xlsx
from apps.teams.decorators import role_required, team_required
from apps.teams.roles import Role

from .forms import SupplierForm
from .models import Supplier
from .tables import SUPPLIER_TABLE

EXPORT_COLUMNS = [
    ("name", "Name"),
    ("contact_email", "Email"),
    ("phone", "Phone"),
    ("payment_terms_days", "Terms (days)"),
    ("active", "Active"),
]


def _supplier(request, pk):
    """Every lookup is limited to the user's team, so another team's id is a 404."""
    return get_object_or_404(Supplier.objects.for_team(request.team), pk=pk)


# Shows: @team_required and TableSpec (search, filter, sort, paging).
@team_required
def supplier_list(request):
    table = SUPPLIER_TABLE.build(request, Supplier.objects.for_team(request.team))
    return render(request, "examples/supplier_list.html", {"table": table})


# Shows: @team_required, the audit history include.
@team_required
def supplier_detail(request, pk):
    return render(request, "examples/supplier_detail.html", {"supplier": _supplier(request, pk)})


# Shows: @role_required, a ModelForm, audit record("created").
@role_required(Role.MEMBER)
def supplier_add(request):
    form = SupplierForm(request.POST or None, instance=Supplier(team=request.team))
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():  # the change and its audit entry commit together or not at all
            supplier = form.save()
            record(request, "created", supplier)
        messages.success(request, "Supplier added.")
        return redirect("suppliers:detail", pk=supplier.pk)
    return render(request, "examples/supplier_form.html", {"form": form, "supplier": None})


# Shows: audit diff() of a before/after snapshot; nothing is recorded if nothing changed.
@role_required(Role.MEMBER)
def supplier_edit(request, pk):
    supplier = _supplier(request, pk)
    saved_name = supplier.name  # the form overwrites the instance, so keep the heading's name
    before = model_to_dict(supplier, fields=SupplierForm._meta.fields)
    form = SupplierForm(request.POST or None, instance=supplier)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():  # save and audit entry commit together
            supplier = form.save()
            changes = diff(before, model_to_dict(supplier, fields=SupplierForm._meta.fields))
            if changes:
                record(request, "updated", supplier, changes)
        messages.success(request, "Supplier updated.")
        return redirect("suppliers:detail", pk=supplier.pk)
    return render(
        request,
        "examples/supplier_form.html",
        {"form": form, "supplier": supplier, "saved_name": saved_name},
    )


# Shows: admin-only delete with a confirm page (GET asks, POST deletes), audit "deleted".
@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def supplier_delete(request, pk):
    supplier = _supplier(request, pk)
    if request.method == "POST":
        with transaction.atomic():  # delete and audit entry commit together
            record(request, "deleted", supplier)  # before delete, so the id and name are captured
            supplier.delete()
        messages.success(request, "Supplier deleted.")
        return redirect("suppliers:list")
    return render(request, "examples/supplier_confirm_delete.html", {"supplier": supplier})


# Shows: export_xlsx() and audit record("exported"). Exports the whole team list.
@role_required(Role.MEMBER)
def supplier_export_xlsx(request):
    suppliers = Supplier.objects.for_team(request.team)
    record(request, "exported", Supplier, {"format": "xlsx", "rows": suppliers.count()})
    return export_xlsx(suppliers, EXPORT_COLUMNS, "suppliers")


# Shows: export_csv() and audit record("exported").
@role_required(Role.MEMBER)
def supplier_export_csv(request):
    suppliers = Supplier.objects.for_team(request.team)
    record(request, "exported", Supplier, {"format": "csv", "rows": suppliers.count()})
    return export_csv(suppliers, EXPORT_COLUMNS, "suppliers")
