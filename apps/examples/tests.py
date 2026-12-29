"""Tests for the Suppliers worked example. Copy this shape for your own module.

The kinds of test that matter most here:
- Role tests: a viewer can't add, edit or delete, even by posting straight to the URL
  (test_viewer_post_to_add_edit_delete_403_and_nothing_changes), and only an admin can delete
  (test_member_cannot_delete_403).
- Cross-team tests: one team can never see or change another team's records
  (test_other_team_detail_edit_delete_404).
- Delete tests: deleting needs a confirmation step and leaves an audit entry
  (test_admin_delete_requires_post_confirm).

Run just this file with:  uv run pytest apps/examples/tests.py
"""

import io

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from openpyxl import load_workbook

from apps.audit.models import AuditEntry
from apps.examples.models import Supplier
from apps.teams.models import Membership, Team
from apps.teams.roles import Role

User = get_user_model()


def login(client, email, team, role):
    user = User.objects.create_user(username=email, email=email, password="x")
    Membership.objects.create(team=team, user=user, role=role)
    client.force_login(user)
    return user


@pytest.fixture
def team():
    return Team.objects.create(name="Demo Co", slug="demo-co")


@pytest.fixture
def other_team():
    return Team.objects.create(name="Other Co", slug="other-co")


@pytest.fixture
def make_client(team):
    from django.test import Client

    def make(role):
        client = Client()
        login(client, f"{role.name.lower()}@demo.test", team, role)
        return client

    return make


@pytest.fixture
def admin(make_client):
    return make_client(Role.ADMIN)


@pytest.fixture
def member(make_client):
    return make_client(Role.MEMBER)


@pytest.fixture
def viewer(make_client):
    return make_client(Role.VIEWER)


@pytest.fixture
def supplier(team):
    return Supplier.objects.create(
        team=team,
        name="Harbour Office Supplies",
        contact_email="a@example.com",
        phone="02 5550 0101",
    )


FORM = {
    "name": "Red Gum Tools",
    "contact_email": "",
    "phone": "",
    "payment_terms_days": 14,
    "active": "on",
}


@pytest.mark.django_db
def test_list_search_sort_filter_active(member, team):
    Supplier.objects.create(team=team, name="Bravo Co", active=True, contact_email="b@example.com")
    Supplier.objects.create(team=team, name="Alpha Co", active=False)
    Supplier.objects.create(team=team, name="Charlie Co", active=True)
    url = reverse("suppliers:list")
    html = member.get(url).content.decode()
    assert html.index("Alpha Co") < html.index("Bravo Co") < html.index("Charlie Co")
    html = member.get(url, {"q": "b@example"}).content.decode()
    assert "Bravo Co" in html and "Alpha Co" not in html
    html = member.get(url, {"sort": "-name"}).content.decode()
    assert html.index("Charlie Co") < html.index("Alpha Co")
    html = member.get(url, {"active": "False"}).content.decode()
    assert "Alpha Co" in html and "Bravo Co" not in html
    html = member.get(url, {"active": "True"}).content.decode()
    assert "Bravo Co" in html and "Alpha Co" not in html


@pytest.mark.django_db
def test_member_can_add_and_audit_created(member, team):
    response = member.post(reverse("suppliers:add"), FORM, follow=True)
    supplier = Supplier.objects.get(name="Red Gum Tools")
    assert supplier.team == team and supplier.payment_terms_days == 14
    assert "Supplier added." in response.content.decode()
    entry = AuditEntry.objects.get(action="created")
    assert entry.object_id == str(supplier.pk)


@pytest.mark.django_db
def test_member_edit_audits_diff(member, supplier):
    data = {**FORM, "name": supplier.name, "payment_terms_days": 60}
    response = member.post(reverse("suppliers:edit", args=[supplier.pk]), data, follow=True)
    assert "Supplier updated." in response.content.decode()
    supplier.refresh_from_db()
    assert supplier.payment_terms_days == 60
    entry = AuditEntry.objects.get(action="updated")
    assert entry.changes["payment_terms_days"] == ["30", "60"]
    assert "name" not in entry.changes


@pytest.mark.django_db
def test_edit_with_no_changes_records_nothing(member, supplier):
    data = {
        "name": supplier.name,
        "contact_email": supplier.contact_email,
        "phone": supplier.phone,
        "payment_terms_days": supplier.payment_terms_days,
        "active": "on",
    }
    member.post(reverse("suppliers:edit", args=[supplier.pk]), data)
    assert not AuditEntry.objects.filter(action="updated").exists()


@pytest.mark.django_db
def test_member_cannot_delete_403(member, supplier):
    url = reverse("suppliers:delete", args=[supplier.pk])
    assert member.get(url).status_code == 403
    assert member.post(url).status_code == 403
    assert Supplier.objects.filter(pk=supplier.pk).exists()


@pytest.mark.django_db
def test_admin_delete_requires_post_confirm(admin, supplier):
    url = reverse("suppliers:delete", args=[supplier.pk])
    response = admin.get(url)
    assert response.status_code == 200
    assert "Harbour Office Supplies" in response.content.decode()
    assert Supplier.objects.filter(pk=supplier.pk).exists()
    response = admin.post(url, follow=True)
    assert "Supplier deleted." in response.content.decode()
    assert not Supplier.objects.filter(pk=supplier.pk).exists()
    entry = AuditEntry.objects.get(action="deleted")
    assert entry.object_id == str(supplier.pk)
    assert entry.object_repr == "Harbour Office Supplies"


@pytest.mark.django_db
def test_viewer_sees_no_buttons(viewer, supplier):
    html = viewer.get(reverse("suppliers:list")).content.decode()
    assert "Harbour Office Supplies" in html
    assert "Add supplier" not in html and "Export" not in html
    html = viewer.get(reverse("suppliers:detail", args=[supplier.pk])).content.decode()
    assert ">Edit<" not in html and ">Delete<" not in html


@pytest.mark.django_db
def test_viewer_post_to_add_edit_delete_403_and_nothing_changes(viewer, supplier):
    assert viewer.post(reverse("suppliers:add"), FORM).status_code == 403
    assert (
        viewer.post(
            reverse("suppliers:edit", args=[supplier.pk]), {**FORM, "name": "X"}
        ).status_code
        == 403
    )
    assert viewer.post(reverse("suppliers:delete", args=[supplier.pk])).status_code == 403
    assert Supplier.objects.count() == 1
    supplier.refresh_from_db()
    assert supplier.name == "Harbour Office Supplies"
    assert AuditEntry.objects.count() == 0


@pytest.mark.django_db
def test_other_team_detail_edit_delete_404(admin, other_team):
    other = Supplier.objects.create(team=other_team, name="Elsewhere Pty Ltd")
    for name in ("detail", "edit", "delete"):
        assert admin.get(reverse(f"suppliers:{name}", args=[other.pk])).status_code == 404
    assert admin.post(reverse("suppliers:delete", args=[other.pk])).status_code == 404
    assert Supplier.objects.filter(pk=other.pk).exists()


@pytest.mark.django_db
def test_export_xlsx_and_csv_member_only_and_audited(member, viewer, supplier):
    xlsx, csv_url = reverse("suppliers:export_xlsx"), reverse("suppliers:export_csv")
    assert viewer.get(xlsx).status_code == 403
    assert viewer.get(csv_url).status_code == 403
    response = member.get(xlsx)
    sheet = load_workbook(io.BytesIO(response.content)).active
    assert sheet["A2"].value == "Harbour Office Supplies"
    response = member.get(csv_url)
    assert "Harbour Office Supplies" in response.content.decode("utf-8-sig")
    rows = list(AuditEntry.objects.filter(action="exported").order_by("id"))
    assert [r.changes for r in rows] == [
        {"format": "xlsx", "rows": "1"},
        {"format": "csv", "rows": "1"},
    ]


@pytest.mark.django_db
def test_detail_shows_history(member, supplier):
    data = {**FORM, "name": supplier.name, "payment_terms_days": 7}
    member.post(reverse("suppliers:edit", args=[supplier.pk]), data)
    html = member.get(reverse("suppliers:detail", args=[supplier.pk])).content.decode()
    assert "updated" in html
    assert "payment_terms_days" in html


@pytest.mark.django_db
def test_unique_name_per_team_message(member, supplier, other_team):
    response = member.post(reverse("suppliers:add"), {**FORM, "name": "harbour office supplies"})
    assert response.status_code == 200
    assert "A supplier with this name already exists." in response.content.decode()
    assert Supplier.objects.count() == 1
    # Another team may reuse the name.
    Supplier.objects.create(team=other_team, name="Red Gum Tools")
    assert member.post(reverse("suppliers:add"), FORM).status_code == 302


@pytest.mark.django_db
@pytest.mark.parametrize("days", [-1, 366])
def test_terms_out_of_range(member, days):
    response = member.post(reverse("suppliers:add"), {**FORM, "payment_terms_days": days})
    assert response.status_code == 200
    assert Supplier.objects.count() == 0


@pytest.mark.django_db
def test_name_required(member):
    response = member.post(reverse("suppliers:add"), {**FORM, "name": ""})
    assert response.status_code == 200 and Supplier.objects.count() == 0


@pytest.mark.django_db
def test_seed_demo_suppliers_counts_and_idempotent(team):
    call_command("seed_demo")
    call_command("seed_demo")
    assert Supplier.objects.filter(team__name="Demo Co").count() == 30
    assert Supplier.objects.filter(team__name="Other Co").count() == 3


@pytest.mark.django_db
def test_invalid_edit_heading_keeps_saved_name(member, supplier):
    data = {**FORM, "name": "New Name", "payment_terms_days": 999}
    html = member.post(reverse("suppliers:edit", args=[supplier.pk]), data).content.decode()
    assert "Edit Harbour Office Supplies" in html
    assert "Edit New Name" not in html


@pytest.mark.django_db
def test_edit_page_renders_form_and_cancel(member, supplier):
    html = member.get(reverse("suppliers:edit", args=[supplier.pk])).content.decode()
    assert 'name="name"' in html and 'value="Harbour Office Supplies"' in html
    assert reverse("suppliers:detail", args=[supplier.pk]) in html and "Cancel" in html


@pytest.mark.django_db
def test_detail_delete_button_admin_only(admin, member, supplier):
    url = reverse("suppliers:detail", args=[supplier.pk])
    delete_url = reverse("suppliers:delete", args=[supplier.pk])
    assert delete_url in admin.get(url).content.decode()
    assert delete_url not in member.get(url).content.decode()


@pytest.mark.django_db
def test_db_constraint_blocks_case_variant_duplicate(team, supplier):
    from django.db import IntegrityError, transaction

    with pytest.raises(IntegrityError), transaction.atomic():
        Supplier.objects.create(team=team, name="HARBOUR OFFICE SUPPLIES")


def test_daisy_mixin_classes():
    from django import forms

    from apps.examples.forms import DaisyFormMixin

    class Demo(DaisyFormMixin, forms.Form):
        text = forms.CharField()
        note = forms.CharField(widget=forms.Textarea)
        pick = forms.ChoiceField(choices=[("a", "A")])
        radio = forms.ChoiceField(choices=[("a", "A")], widget=forms.RadioSelect)
        many = forms.MultipleChoiceField(choices=[("a", "A")], widget=forms.CheckboxSelectMultiple)
        flag = forms.BooleanField()
        upload = forms.FileField()

    cls = {name: f.widget.attrs["class"] for name, f in Demo().fields.items()}
    assert cls == {
        "text": "input w-full",
        "note": "textarea w-full",
        "pick": "select w-full",
        "radio": "radio",
        "many": "checkbox",
        "flag": "checkbox",
        "upload": "file-input w-full",
    }


@pytest.mark.django_db
def test_403_page_for_viewer(viewer):
    response = viewer.get(reverse("suppliers:add"))
    assert response.status_code == 403
    html = response.content.decode()
    assert "You don&#x27;t have access to this page" in html or "You don't have access" in html
    assert "Ask your team admin if you need it." in html
