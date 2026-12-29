from apps.teams.models import Membership
from apps.teams.roles import Role


class TeamMiddleware:
    """Set request.team and request.role from the user's membership (or None)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.team = None
        request.role = None
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            membership = Membership.objects.select_related("team").filter(user=user).first()
            if membership is not None:
                request.team = membership.team
                request.role = Role(membership.role)
        return self.get_response(request)
