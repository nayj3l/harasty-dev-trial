import threading

import pytest
from django.db import connection

from apps.numbering import next_number
from apps.numbering.models import Sequence
from apps.teams.models import Team


@pytest.fixture
def team(db):
    return Team.objects.create(name="A Co", slug="a-co")


def test_first_number(team):
    assert next_number(team) == "EQ-0001"


def test_increments(team):
    next_number(team)
    assert next_number(team) == "EQ-0002"
    assert next_number(team) == "EQ-0003"


def test_per_team_separate(team):
    other = Team.objects.create(name="B Co", slug="b-co")
    next_number(team)
    next_number(team)
    assert next_number(other) == "EQ-0001"


def test_per_prefix_separate(team):
    next_number(team)
    assert next_number(team, "SUP") == "SUP-0001"


def test_width_grows_past_limit(team):
    Sequence.objects.create(team=team, prefix="EQ", last=9999)
    assert next_number(team) == "EQ-10000"


def test_invalid_arguments(team):
    with pytest.raises(ValueError):
        next_number(team, width=0)
    with pytest.raises(ValueError):
        next_number(team, prefix="")


def test_works_inside_outer_transaction_and_rolls_back(team):
    from django.db import transaction

    with transaction.atomic():
        assert next_number(team) == "EQ-0001"
    try:
        with transaction.atomic():
            assert next_number(team) == "EQ-0002"
            raise RuntimeError
    except RuntimeError:
        pass
    assert next_number(team) == "EQ-0002"


@pytest.mark.django_db(transaction=True)
def test_concurrent_no_duplicates():
    team = Team.objects.create(name="C Co", slug="c-co")
    results = []
    errors = []

    def worker():
        try:
            for _ in range(5):
                results.append(next_number(team))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(results) == 40
    assert sorted(int(r.split("-")[1]) for r in results) == list(range(1, 41))


@pytest.mark.django_db(transaction=True)
def test_concurrent_inside_outer_transaction_after_read():
    from django.db import transaction

    team = Team.objects.create(name="D Co", slug="d-co")
    results = []
    errors = []

    def worker():
        try:
            for _ in range(5):
                with transaction.atomic():
                    Team.objects.get(pk=team.pk)  # read first, as a view would
                    results.append(next_number(team))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert sorted(int(r.split("-")[1]) for r in results) == list(range(1, 41))
