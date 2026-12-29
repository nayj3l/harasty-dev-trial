import secrets

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.teams.models import Team, TeamScopedModel


def _new_token() -> str:
    return secrets.token_urlsafe(24)


class PendingImport(models.Model):
    """A parsed upload waiting for the user to confirm it. Deleted on confirm or after 24 hours."""

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    token = models.CharField(max_length=64, unique=True, default=_new_token)
    rows = models.JSONField(default=list)
    header_row = models.PositiveIntegerField(default=1)
    unmatched_headers = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Pending import {self.token[:8]}"


class ImportBatch(TeamScopedModel):
    """One confirmed import. Its items let the whole import be undone."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    undone_at = models.DateTimeField(null=True, blank=True)
    row_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Import of {self.row_count} rows"


class ImportBatchItem(models.Model):
    batch = models.ForeignKey(ImportBatch, on_delete=models.CASCADE, related_name="items")
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name="+")
    object_id = models.CharField(max_length=64)

    def __str__(self):
        return f"{self.content_type_id}:{self.object_id}"
