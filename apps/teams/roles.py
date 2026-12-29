from django.db import models


class Role(models.IntegerChoices):
    """Roles in ascending order of power: the value order is the role order."""

    VIEWER = 10, "Viewer"
    MEMBER = 20, "Member"
    ADMIN = 30, "Admin"


def has_role(user, team, role: Role) -> bool:
    """True if the user belongs to the team with a role at or above the given role."""
    if user is None or team is None or not user.is_authenticated:
        return False
    from apps.teams.models import Membership

    return Membership.objects.filter(user=user, team=team, role__gte=role).exists()
