import datetime
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.test import RequestFactory

from apps.audit.log import ACTIONS, diff, history_for, record
from apps.audit.models import AuditEntry
from apps.teams.models import Team
from tests.testapp.models import Widget

User = get_user_model()


@pytest.fixture
def team():
    return Team.objects.create(name="Demo Co", slug="demo-co")


@pytest.fixture
def user():
    return User.objects.create_user(username="a@demo.test", email="a@demo.test", password="x")


@pytest.fixture
def request_(team, user):
    req = RequestFactory().get("/")
    req.team = team
    req.user = user
    return req


@pytest.fixture
def widget(team):
    return Widget.objects.create(team=team, name="Sprocket")


def test_actions_constant():
    assert ACTIONS == ("created", "updated", "deleted", "imported", "import_undone", "exported")


@pytest.mark.django_db
def test_record_created(request_, widget, team, user):
    entry = record(request_, "created", widget, {"name": [None, "Sprocket"]})
    assert entry.team == team
    assert entry.user == user
    assert entry.action == "created"
    assert entry.object_repr == str(widget)
    assert entry.object_id == str(widget.pk)
    assert entry.changes == {"name": [None, "Sprocket"]}


@pytest.mark.django_db
def test_record_anonymous_and_default_changes(team, widget):
    req = RequestFactory().get("/")
    req.team = team
    req.user = AnonymousUser()
    entry = record(req, "deleted", widget)
    assert entry.user is None
    assert entry.changes == {}


@pytest.mark.django_db
def test_record_makes_changes_json_safe(request_, widget):
    changes = {"price": [Decimal("1.5"), datetime.date(2026, 1, 2)]}
    entry = record(request_, "updated", widget, changes)
    entry.refresh_from_db()
    assert entry.changes == {"price": ["1.5", "2026-01-02"]}


@pytest.mark.django_db
def test_unknown_action_raises(request_, widget):
    with pytest.raises(ValueError):
        record(request_, "exploded", widget)
    assert AuditEntry.objects.count() == 0


def test_diff_only_changed_fields():
    assert diff({"a": 1, "b": 2}, {"a": 1, "b": 3}) == {"b": ["2", "3"]}


def test_diff_decimal_and_date_serialise():
    result = diff(
        {"price": Decimal("1.50"), "bought": datetime.date(2026, 1, 1)},
        {"price": Decimal("2.00"), "bought": datetime.date(2026, 2, 1)},
    )
    assert result == {"price": ["1.50", "2.00"], "bought": ["2026-01-01", "2026-02-01"]}


def test_diff_none_stays_none():
    assert diff({"a": None}, {"a": 5}) == {"a": [None, "5"]}


@pytest.mark.django_db
def test_history_for_object_newest_first(request_, widget, team):
    first = record(request_, "created", widget)
    second = record(request_, "updated", widget, {"name": ["a", "b"]})
    other = Widget.objects.create(team=team, name="Other")
    record(request_, "created", other)
    assert list(history_for(widget)) == [second, first]


@pytest.mark.django_db
def test_history_for_is_team_scoped(request_, widget):
    other_team = Team.objects.create(name="Other Co", slug="other-co")
    entry = record(request_, "created", widget)
    AuditEntry.objects.filter(pk=entry.pk).update(team=other_team)
    assert list(history_for(widget)) == []


@pytest.mark.django_db
def test_record_for_model_class_export(request_):
    entry = record(request_, "exported", Widget)
    assert entry.object_id == ""
    assert entry.object_repr == Widget._meta.verbose_name_plural


@pytest.mark.django_db
def test_history_include_renders_row(request_, widget):
    record(request_, "updated", widget, {"name": ["Old", "Sprocket"]})
    html = render_to_string("audit/history.html", {"obj": widget})
    assert "a@demo.test" in html
    assert "updated" in html
    assert "name: Old → Sprocket" in html


@pytest.mark.django_db
def test_history_include_empty_state(widget):
    html = render_to_string("audit/history.html", {"obj": widget})
    assert "No history yet." in html


@pytest.mark.django_db
def test_history_include_renders_scalar_change(request_, widget):
    record(request_, "imported", widget, {"rows": 6})
    html = render_to_string("audit/history.html", {"obj": widget})
    assert "rows: 6" in html
    assert "→" not in html


def test_diff_keys_are_sorted():
    result = diff({"b": 1, "a": 1, "c": 1}, {"b": 2, "a": 2, "c": 2, "d": 1})
    assert list(result) == ["a", "b", "c", "d"]
