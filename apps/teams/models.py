from django.conf import settings
from django.db import models

from apps.teams.roles import Role


class Team(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)

    def __str__(self):
        return self.name


class Membership(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.PositiveSmallIntegerField(choices=Role.choices, default=Role.MEMBER)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user"], name="one_team_per_user"),
        ]

    def __str__(self):
        return f"{self.user} in {self.team} ({self.get_role_display()})"


class TeamScopedManager(models.Manager):
    def for_team(self, team):
        return self.get_queryset().filter(team=team)


class TeamScopedModel(models.Model):
    """Abstract base for rows that belong to one team. Always query with for_team()."""

    team = models.ForeignKey(Team, on_delete=models.CASCADE)

    objects = TeamScopedManager()

    class Meta:
        abstract = True
