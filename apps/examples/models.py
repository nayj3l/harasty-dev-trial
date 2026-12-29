from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from apps.teams.models import TeamScopedModel


class Supplier(TeamScopedModel):
    """A business we buy from. Belongs to one team; always query with for_team()."""

    name = models.CharField(max_length=200)
    contact_email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    payment_terms_days = models.PositiveIntegerField(
        "Payment terms (days)",
        default=30,
        validators=[MinValueValidator(0), MaxValueValidator(365)],
    )
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), "team", name="unique_supplier_name_per_team"),
        ]

    def __str__(self):
        return self.name
