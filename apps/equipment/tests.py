from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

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
def member(make_client):
    return make_client(Role.MEMBER)


@pytest.fixture
def viewer(make_client):
    return make_client(Role.VIEWER)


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
