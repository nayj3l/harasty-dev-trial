from django.db import IntegrityError, transaction
from django.db.models import F


def next_number(team, prefix: str = "EQ", width: int = 4) -> str:
    """Return the next gap-free number for this team and prefix, e.g. "EQ-0001".

    Safe inside an outer transaction.atomic(); if that transaction rolls back,
    the number is released again, so there are no gaps. To stay gap-free the
    caller must call next_number and save the record in the same
    transaction.atomic(): a number taken in autocommit before a failed save is lost.
    """
    # Imported here so apps.numbering can be listed in INSTALLED_APPS: importing
    # models while the app registry loads would raise AppRegistryNotReady.
    from .models import Sequence

    if not prefix:
        raise ValueError("prefix must not be empty")
    if width < 1:
        raise ValueError("width must be at least 1")

    with transaction.atomic():
        # UPDATE first: it takes the write lock straight away on SQLite, so
        # concurrent callers queue up instead of deadlocking on a lock upgrade.
        rows = Sequence.objects.filter(team=team, prefix=prefix).update(last=F("last") + 1)
        if not rows:
            try:
                with transaction.atomic():
                    Sequence.objects.create(team=team, prefix=prefix, last=0)
            except IntegrityError:
                pass  # lost the race to create the row; it exists now
            Sequence.objects.filter(team=team, prefix=prefix).update(last=F("last") + 1)
        last = Sequence.objects.values_list("last", flat=True).get(team=team, prefix=prefix)
    return f"{prefix}-{last:0{width}d}"
