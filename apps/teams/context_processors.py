from apps.teams.roles import Role


def team(request):
    role = getattr(request, "role", None)
    return {
        "team": getattr(request, "team", None),
        "role": role,
        "is_admin": role is not None and role >= Role.ADMIN,
        "can_edit": role is not None and role >= Role.MEMBER,
    }
