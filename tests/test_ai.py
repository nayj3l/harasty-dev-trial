from datetime import date
from decimal import Decimal

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from apps.ai import (
    FakeInvoiceExtractor,
    InvoiceDraft,
    get_invoice_extractor,
)


def test_default_is_fake():
    assert settings.AI_PROVIDER == "fake"
    assert isinstance(get_invoice_extractor(), FakeInvoiceExtractor)


def test_fake_returns_settings_draft_typed():
    draft = get_invoice_extractor().extract(b"not even a pdf")
    assert isinstance(draft, InvoiceDraft)
    assert draft.name == "Dell Latitude 5450 laptop"
    assert draft.supplier == "Example Supplies Pty Ltd"
    assert draft.purchase_date == date(2026, 11, 3)
    assert draft.price_inc_gst == Decimal("1899.00")
    assert draft.category == "Computer"


def test_override_settings_changes_draft():
    custom = {
        "name": "Chair",
        "supplier": "Seats Co",
        "purchase_date": date(2026, 1, 2),
        "price_inc_gst": 99.5,
        "category": None,
    }
    with override_settings(FAKE_INVOICE_DRAFT=custom):
        draft = get_invoice_extractor().extract(b"")
    assert draft.name == "Chair"
    assert draft.purchase_date == date(2026, 1, 2)
    assert draft.price_inc_gst == Decimal("99.50")
    assert draft.category is None


def test_missing_values_become_empty_or_none():
    with override_settings(FAKE_INVOICE_DRAFT={}):
        draft = get_invoice_extractor().extract(b"")
    assert draft == InvoiceDraft("", "", None, None, None)


def test_bad_draft_values_raise_improperly_configured():
    with override_settings(FAKE_INVOICE_DRAFT={"purchase_date": "03/11/2026"}):
        with pytest.raises(ImproperlyConfigured, match="purchase_date"):
            get_invoice_extractor().extract(b"")
    with override_settings(FAKE_INVOICE_DRAFT={"price_inc_gst": "lots"}):
        with pytest.raises(ImproperlyConfigured, match="price_inc_gst"):
            get_invoice_extractor().extract(b"")


def test_unknown_provider_raises():
    with override_settings(AI_PROVIDER="nope"):
        with pytest.raises(ImproperlyConfigured, match="fake"):
            get_invoice_extractor()


def test_import_failure_raises_improperly_configured():
    with override_settings(
        AI_PROVIDER="broken", AI_PROVIDERS={"broken": "apps.ai.nothing.Missing"}
    ):
        with pytest.raises(ImproperlyConfigured, match="broken"):
            get_invoice_extractor()
