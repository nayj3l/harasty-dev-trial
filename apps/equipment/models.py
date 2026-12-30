from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

from apps.teams.models import TeamScopedModel


class Equipment(TeamScopedModel):
    """One asset on a team's register. Always query with for_team()."""

    CATEGORY_COMPUTER = "Computer"
    CATEGORY_VEHICLE = "Vehicle"
    CATEGORY_TOOL = "Tool"
    CATEGORY_FURNITURE = "Furniture"
    CATEGORY_CHOICES = [
        (CATEGORY_COMPUTER, CATEGORY_COMPUTER),
        (CATEGORY_VEHICLE, CATEGORY_VEHICLE),
        (CATEGORY_TOOL, CATEGORY_TOOL),
        (CATEGORY_FURNITURE, CATEGORY_FURNITURE),
    ]

    STATUS_IN_USE = "In use"
    STATUS_REPAIR = "Under repair"
    STATUS_RETIRED = "Retired"
    STATUS_CHOICES = [
        (STATUS_IN_USE, STATUS_IN_USE),
        (STATUS_REPAIR, STATUS_REPAIR),
        (STATUS_RETIRED, STATUS_RETIRED),
    ]

    asset_number = models.CharField(max_length=20)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    location = models.CharField(max_length=200, blank=True)
    purchase_date = models.DateField()
    purchase_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_IN_USE)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["asset_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["team", "asset_number"],
                name="unique_equipment_asset_number_per_team",
            ),
        ]

    def __str__(self):
        return f"{self.asset_number} {self.name}"
