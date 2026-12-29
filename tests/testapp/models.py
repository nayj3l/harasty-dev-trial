from django.db import models

from apps.teams.models import TeamScopedModel


class Widget(TeamScopedModel):
    COLOURS = [("red", "Red"), ("green", "Green"), ("blue", "Blue")]

    name = models.CharField(max_length=100)
    colour = models.CharField(max_length=10, choices=COLOURS, default="red")
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    bought = models.DateField(null=True, blank=True)
