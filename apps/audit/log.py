from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.audit.models import ACTIONS, AuditEntry

__all__ = ["ACTIONS", "diff", "history_for", "record"]


def _plain(value):
    """JSON-safe form of a value: None stays None, everything else becomes a string."""
    return None if value is None else str(value)


def diff(before: dict, after: dict) -> dict[str, list]:
    """Return {field: [old, new]} for the fields whose value changed."""
    return {
        key: [_plain(before.get(key)), _plain(after.get(key))]
        for key in sorted(before.keys() | after.keys())
        if before.get(key) != after.get(key)
    }


def record(request, action: str, obj, changes: dict | None = None) -> AuditEntry:
    """Write one audit entry. obj is a model instance, or a model class (a list export)."""
    if action not in ACTIONS:
        raise ValueError(f"Unknown audit action: {action!r}")
    if isinstance(obj, type) and issubclass(obj, models.Model):
        model, object_id, object_repr = obj, "", str(obj._meta.verbose_name_plural)
    else:
        model, object_id, object_repr = type(obj), str(obj.pk), str(obj)[:200]
    user = getattr(request, "user", None)
    safe_changes = {
        field: [_plain(v) for v in pair] if isinstance(pair, (list, tuple)) else _plain(pair)
        for field, pair in (changes or {}).items()
    }
    return AuditEntry.objects.create(
        team=request.team,
        user=user if user is not None and user.is_authenticated else None,
        action=action,
        content_type=ContentType.objects.get_for_model(model),
        object_id=object_id,
        object_repr=object_repr,
        changes=safe_changes,
    )


def history_for(obj):
    """Audit entries for one object, newest first, limited to the object's team if it has one."""
    entries = AuditEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(type(obj)), object_id=str(obj.pk)
    ).select_related("user")
    team_id = getattr(obj, "team_id", None)
    if team_id is not None:
        entries = entries.filter(team_id=team_id)
    return entries
