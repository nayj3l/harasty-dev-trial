import pytest
from django.contrib.auth import get_user_model


@pytest.mark.django_db
def test_home_requires_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response["Location"] == "/accounts/login/?next=/"


@pytest.mark.django_db
def test_login_page_renders(client):
    response = client.get("/accounts/login/")
    assert response.status_code == 200
    assert "Sign in" in response.content.decode()


@pytest.mark.django_db
def test_login_with_email_works(client):
    get_user_model().objects.create_user(
        username="a@example.test", email="a@example.test", password="trial-pass-123"
    )
    response = client.post(
        "/accounts/login/", {"username": "a@example.test", "password": "trial-pass-123"}
    )
    assert response.status_code == 302
    assert response["Location"] == "/"


@pytest.mark.django_db
def test_password_reset_sends_email(client, mailoutbox):
    get_user_model().objects.create_user(
        username="a@example.test", email="a@example.test", password="trial-pass-123"
    )
    response = client.post("/accounts/password_reset/", {"email": "a@example.test"})
    assert response.status_code == 302
    assert len(mailoutbox) == 1
    assert "/accounts/reset/" in mailoutbox[0].body
