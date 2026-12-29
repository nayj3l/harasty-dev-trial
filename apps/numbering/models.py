from django.db import models


class Sequence(models.Model):
    team = models.ForeignKey("teams.Team", on_delete=models.CASCADE, related_name="+")
    prefix = models.CharField(max_length=20)
    last = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["team", "prefix"], name="one_sequence_per_prefix"),
        ]

    def __str__(self):
        return f"{self.prefix} ({self.team_id}): {self.last}"
