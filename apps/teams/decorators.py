from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import render


def team_required(view):
    """Require a signed-in user who belongs to a team (sets request.team)."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if getattr(request, "team", None) is None:
            return render(request, "teams/no_team.html", status=403)
        return view(request, *args, **kwargs)

    return wrapper


def role_required(role):
    """Require at least the given role in the user's team."""

    def decorator(view):
        @team_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.role is None or request.role < role:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
