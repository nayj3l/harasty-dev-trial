from django.http import HttpResponse
from django.urls import path

from apps.teams.decorators import role_required, team_required
from apps.teams.roles import Role
from config.urls import urlpatterns as base_patterns


@team_required
def team_only(request):
    return HttpResponse("ok")


@role_required(Role.MEMBER)
def guarded(request):
    return HttpResponse("ok")


urlpatterns = [
    *base_patterns,
    path("team-only/", team_only),
    path("guarded/", guarded),
]
