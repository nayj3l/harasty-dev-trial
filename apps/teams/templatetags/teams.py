from django import template

from apps.teams.roles import Role, has_role

register = template.Library()


@register.filter
def has_role_filter(request, role_name):
    """True if request.user has at least this role (admin/member/viewer) in request.team."""
    try:
        role = Role[str(role_name).strip().upper()]
    except KeyError:
        return False
    return has_role(getattr(request, "user", None), getattr(request, "team", None), role)


register.filter("has_role", has_role_filter)
