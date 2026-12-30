from django.shortcuts import render

from apps.teams.decorators import team_required

from .models import Equipment
from .tables import EQUIPMENT_TABLE


@team_required
def equipment_list(request):
    qs = Equipment.objects.for_team(request.team)
    table = EQUIPMENT_TABLE.build(request, qs)
    return render(
        request,
        "equipment/list.html",
        {"table": table, "has_items": qs.exists()},
    )
