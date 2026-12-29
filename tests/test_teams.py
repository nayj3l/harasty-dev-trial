import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.http import HttpResponse

from apps.teams.decorators import role_required, team_required
from apps.teams.models import Membership, Team
from apps.teams.roles import Role, has_role
from tests.testapp.models import Widget

User = get_user_model()


def make_user(email, team, role):
    user = User.objects.create_user(username=email, email=email, password="trial-pass-123")
    Membership.objects.create(team=team, user=user, role=role)
    return user


@pytest.fixture
def team():
    return Team.objects.create(name="Demo Co", slug="demo-co")


def test_role_order():
    assert Role.ADMIN > Role.MEMBER > Role.VIEWER
    assert Role.ADMIN.label == "Admin"


@pytest.mark.django_db
def test_has_role_hierarchy(team):
    admin = make_user("a@x.test", team, Role.ADMIN)
    viewer = make_user("v@x.test", team, Role.VIEWER)
    assert has_role(admin, team, Role.MEMBER)
    assert not has_role(viewer, team, Role.MEMBER)
    assert not has_role(None, team, Role.VIEWER)


@pytest.fixture
def guarded_urls(settings):
    settings.ROOT_URLCONF = "tests.urls_decorators"


@pytest.mark.django_db
def test_role_required_blocks_viewer_post(client, team, guarded_urls):
    make_user("v@x.test", team, Role.VIEWER)
    make_user("m@x.test", team, Role.MEMBER)
    client.login(username="v@x.test", password="trial-pass-123")
    assert client.post("/guarded/").status_code == 403
    client.login(username="m@x.test", password="trial-pass-123")
    assert client.post("/guarded/").status_code == 200


@pytest.mark.django_db
def test_anonymous_redirected_to_login(client, guarded_urls):
    response = client.get("/team-only/")
    assert response.status_code == 302
    assert response["Location"].startswith("/accounts/login/")


def test_decorators_keep_name():
    @role_required(Role.ADMIN)
    def my_view(request):
        return HttpResponse()

    @team_required
    def other_view(request):
        return HttpResponse()

    assert my_view.__name__ == "my_view"
    assert other_view.__name__ == "other_view"


@pytest.mark.django_db
def test_for_team_filters(team):
    other = Team.objects.create(name="Other Co", slug="other-co")
    Widget.objects.create(team=team, name="a")
    Widget.objects.create(team=other, name="b")
    assert list(Widget.objects.for_team(team).values_list("name", flat=True)) == ["a"]


@pytest.mark.django_db
def test_seed_demo_idempotent():
    call_command("seed_demo")
    call_command("seed_demo")
    assert User.objects.count() == 4
    assert Team.objects.count() == 2
    member = Membership.objects.get(user__email="member@demo.test")
    assert member.role == Role.MEMBER
    assert Membership.objects.get(user__email="other@demo.test").team.slug == "other-co"


@pytest.mark.django_db
def test_user_without_team_gets_no_team_page(client, guarded_urls):
    User.objects.create_user(username="n@x.test", email="n@x.test", password="trial-pass-123")
    client.login(username="n@x.test", password="trial-pass-123")
    response = client.get("/team-only/")
    assert response.status_code == 403
    assert "not a member of a team" in response.content.decode()


@pytest.mark.django_db
def test_context_processor_and_navbar(client, team):
    make_user("m@x.test", team, Role.MEMBER)
    client.login(username="m@x.test", password="trial-pass-123")
    response = client.get("/")
    assert response.context["team"] == team
    assert response.context["can_edit"] is True
    assert response.context["is_admin"] is False
    assert "Member" in response.content.decode()


@pytest.mark.django_db
def test_has_role_template_filter(team):
    from django.template import Context, Template
    from django.test import RequestFactory

    request = RequestFactory().get("/")
    request.team = team
    request.user = make_user("m2@x.test", team, Role.MEMBER)
    tpl = Template(
        '{% load teams %}{% if request|has_role:"Member" %}M{% endif %}'
        '{% if request|has_role:"viewer" %}V{% endif %}'
        '{% if request|has_role:"admin" %}A{% endif %}'
        '{% if request|has_role:"boss" %}B{% endif %}'
    )
    assert tpl.render(Context({"request": request})) == "MV"
