from datetime import date
from decimal import Decimal

import pytest

from apps.equipment.models import Equipment
from apps.teams.models import Team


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
