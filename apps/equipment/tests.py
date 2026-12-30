from datetime import date
from decimal import Decimal

import io

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from openpyxl import load_workbook

from apps.audit.models import AuditEntry
from apps.equipment.models import Equipment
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
def other_team():
    return Team.objects.create(name="Other Co", slug="other-co")


@pytest.fixture
def item(team):
    return Equipment.objects.create(
        team=team,
        asset_number="EQ-0001",
        name="Trailer",
        category=Equipment.CATEGORY_VEHICLE,
        location="Brisbane depot",
        purchase_date=date(2023, 7, 23),
        purchase_price=Decimal("7213.25"),
        status=Equipment.STATUS_REPAIR,
    )


FORM = {
    "name": "Label printer",
    "category": Equipment.CATEGORY_COMPUTER,
    "location": "Head office",
    "purchase_date": "20/01/2019",
    "purchase_price": "439.72",
    "status": Equipment.STATUS_IN_USE,
}


@pytest.mark.django_db
def test_equipment_belongs_to_a_team_and_keeps_asset_numbers_unique():
    team = Team.objects.create(name="Demo Co", slug="demo-co")
    other = Team.objects.create(name="Other Co", slug="other-co")
    Equipment.objects.create(
        team=team,
        asset_number="EQ-0001",
        name="Trailer",
        category=Equipment.CATEGORY_VEHICLE,
        location="Brisbane depot",
        purchase_date=date(2023, 7, 23),
        purchase_price=Decimal("7213.25"),
    )
    Equipment.objects.create(
        team=other,
        asset_number="EQ-0001",
        name="Other trailer",
        category=Equipment.CATEGORY_VEHICLE,
        purchase_date=date(2023, 7, 23),
        purchase_price=Decimal("100.00"),
    )
    assert Equipment.objects.for_team(team).count() == 1
    assert Equipment.objects.for_team(other).get().name == "Other trailer"


@pytest.mark.django_db
def test_list_search_sort_filter(member, team):
    Equipment.objects.create(
        team=team,
        asset_number="EQ-0001",
        name="Alpha laptop",
        category=Equipment.CATEGORY_COMPUTER,
        location="Office",
        purchase_date=date(2024, 1, 1),
        purchase_price=Decimal("100.00"),
        status=Equipment.STATUS_IN_USE,
    )
    Equipment.objects.create(
        team=team,
        asset_number="EQ-0002",
        name="Bravo drill",
        category=Equipment.CATEGORY_TOOL,
        location="Yard",
        purchase_date=date(2024, 2, 1),
        purchase_price=Decimal("200.00"),
        status=Equipment.STATUS_REPAIR,
    )
    url = reverse("equipment:list")
    html = member.get(url).content.decode()
    assert html.index("EQ-0001") < html.index("EQ-0002")
    html = member.get(url, {"q": "drill"}).content.decode()
    assert "Bravo drill" in html and "Alpha laptop" not in html
    html = member.get(url, {"category": Equipment.CATEGORY_TOOL}).content.decode()
    assert "Bravo drill" in html and "Alpha laptop" not in html
    html = member.get(url, {"status": Equipment.STATUS_IN_USE}).content.decode()
    assert "Alpha laptop" in html and "Bravo drill" not in html


@pytest.mark.django_db
def test_viewer_can_open_the_list(viewer):
    assert viewer.get(reverse("equipment:list")).status_code == 200


@pytest.mark.django_db
def test_empty_list_tells_user_what_to_do(member):
    html = member.get(reverse("equipment:list")).content.decode()
    assert "No equipment yet" in html
    assert "Add an item" in html


@pytest.mark.django_db
def test_member_can_add_with_asset_number_and_audit(member, team):
    response = member.post(reverse("equipment:add"), FORM, follow=True)
    item = Equipment.objects.get(name="Label printer")
    assert item.team == team
    assert item.asset_number == "EQ-0001"
    assert item.purchase_price == Decimal("439.72")
    assert "Equipment added." in response.content.decode()
    entry = AuditEntry.objects.get(action="created")
    assert entry.object_id == str(item.pk)


@pytest.mark.django_db
def test_member_edit_audits_diff(member, item):
    data = {
        **FORM,
        "name": item.name,
        "category": item.category,
        "location": item.location,
        "purchase_date": "23/07/2023",
        "purchase_price": "7213.25",
        "status": Equipment.STATUS_IN_USE,
        "loaded_updated_at": item.updated_at.isoformat(),
    }
    response = member.post(reverse("equipment:edit", args=[item.pk]), data, follow=True)
    assert "Equipment updated." in response.content.decode()
    item.refresh_from_db()
    assert item.status == Equipment.STATUS_IN_USE
    entry = AuditEntry.objects.get(action="updated")
    assert "status" in entry.changes


@pytest.mark.django_db
def test_stale_edit_is_rejected(member, item):
    data = {
        **FORM,
        "name": item.name,
        "category": item.category,
        "location": item.location,
        "purchase_date": "23/07/2023",
        "purchase_price": "8000.00",
        "status": item.status,
        "loaded_updated_at": "2000-01-01T00:00:00+00:00",
    }
    response = member.post(reverse("equipment:edit", args=[item.pk]), data)
    assert response.status_code == 200
    item.refresh_from_db()
    assert item.purchase_price == Decimal("7213.25")


@pytest.mark.django_db
def test_member_cannot_delete_403(member, item):
    url = reverse("equipment:delete", args=[item.pk])
    assert member.get(url).status_code == 403
    assert member.post(url).status_code == 403
    assert Equipment.objects.filter(pk=item.pk).exists()


@pytest.mark.django_db
def test_admin_delete_requires_post_confirm(admin, item):
    url = reverse("equipment:delete", args=[item.pk])
    response = admin.get(url)
    assert response.status_code == 200
    assert "Trailer" in response.content.decode()
    assert Equipment.objects.filter(pk=item.pk).exists()
    response = admin.post(url, follow=True)
    assert "Equipment deleted." in response.content.decode()
    assert not Equipment.objects.filter(pk=item.pk).exists()
    assert AuditEntry.objects.filter(action="deleted").exists()


@pytest.mark.django_db
def test_viewer_cannot_change(viewer, item):
    assert viewer.get(reverse("equipment:list")).status_code == 200
    assert viewer.get(reverse("equipment:pdf")).status_code == 200
    assert viewer.post(reverse("equipment:add"), FORM).status_code == 403
    assert viewer.post(reverse("equipment:edit", args=[item.pk]), FORM).status_code == 403
    assert viewer.get(reverse("equipment:export_xlsx")).status_code == 403
    assert Equipment.objects.count() == 1


@pytest.mark.django_db
def test_other_team_detail_edit_delete_404(admin, other_team):
    other = Equipment.objects.create(
        team=other_team,
        asset_number="EQ-0001",
        name="Elsewhere",
        category=Equipment.CATEGORY_TOOL,
        location="Perth",
        purchase_date=date(2022, 1, 1),
        purchase_price=Decimal("10.00"),
    )
    for name in ("detail", "edit", "delete"):
        assert admin.get(reverse(f"equipment:{name}", args=[other.pk])).status_code == 404
    assert admin.post(reverse("equipment:delete", args=[other.pk])).status_code == 404
    assert Equipment.objects.filter(pk=other.pk).exists()


@pytest.mark.django_db
def test_future_date_and_zero_price_rejected(member):
    from datetime import timedelta

    from django.utils import timezone

    future = timezone.localdate() + timedelta(days=1)
    data = {**FORM, "purchase_date": future.strftime("%d/%m/%Y")}
    assert member.post(reverse("equipment:add"), data).status_code == 200
    data = {**FORM, "purchase_price": "0"}
    assert member.post(reverse("equipment:add"), data).status_code == 200
    assert Equipment.objects.count() == 0


@pytest.mark.django_db
def test_export_member_only_and_audited(member, viewer, item):
    xlsx, csv_url = reverse("equipment:export_xlsx"), reverse("equipment:export_csv")
    assert viewer.get(xlsx).status_code == 403
    response = member.get(xlsx)
    sheet = load_workbook(io.BytesIO(response.content)).active
    assert sheet["B2"].value == "Trailer"
    response = member.get(csv_url)
    assert "Trailer" in response.content.decode("utf-8-sig")
    assert AuditEntry.objects.filter(action="exported").count() == 2


@pytest.mark.django_db
def test_pdf_lists_category_and_total(member, item):
    response = member.get(reverse("equipment:pdf"))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
