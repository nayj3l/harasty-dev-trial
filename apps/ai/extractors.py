"""Reading an invoice PDF into a draft record.

The rest of the app only talks to `get_invoice_extractor().extract(pdf_bytes)`,
which returns an `InvoiceDraft`. A draft is a suggestion for a person to check
and edit. It is never saved automatically.

By default the starter uses the "fake" extractor. It never reads the PDF and
always returns `settings.FAKE_INVOICE_DRAFT`, so tests and demos work offline
with no account or key.

Adding a real provider (use whichever AI service you like):

1. Write a class with an `extract(self, pdf_bytes: bytes) -> InvoiceDraft`
   method. It takes no constructor arguments. Install any SDK you need
   yourself and import it inside your own class.
2. Read the API key from an environment variable (for example with
   `os.environ["MY_PROVIDER_API_KEY"]`). Never commit a key to the repo.
3. Register the class in `AI_PROVIDERS` in `config/settings.py`, using its
   dotted path, for example `"mine": "apps.ai.my_provider.MyExtractor"`.
4. Choose it by setting the `AI_PROVIDER` environment variable to "mine".
   `settings.AI_PROVIDER` reads that variable and falls back to "fake".
5. Keep the tests on "fake" so they stay fast, free and repeatable.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Protocol

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

CENTS = Decimal("0.01")


@dataclass(frozen=True)
class InvoiceDraft:
    name: str
    supplier: str
    purchase_date: date | None
    price_inc_gst: Decimal | None
    category: str | None


class InvoiceExtractor(Protocol):
    def extract(self, pdf_bytes: bytes) -> InvoiceDraft: ...


def _date(value):
    if value is None or isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ImproperlyConfigured(
            f"FAKE_INVOICE_DRAFT purchase_date must be a date or YYYY-MM-DD, got {value!r}."
        ) from None


def _price(value):
    if value is None:
        return None
    try:
        return Decimal(str(value)).quantize(CENTS)
    except (InvalidOperation, ValueError):
        raise ImproperlyConfigured(
            f"FAKE_INVOICE_DRAFT price_inc_gst must be a number, got {value!r}."
        ) from None


class FakeInvoiceExtractor:
    """Returns settings.FAKE_INVOICE_DRAFT as a draft. Never reads the PDF."""

    def extract(self, pdf_bytes: bytes) -> InvoiceDraft:
        data = settings.FAKE_INVOICE_DRAFT
        return InvoiceDraft(
            name=data.get("name") or "",
            supplier=data.get("supplier") or "",
            purchase_date=_date(data.get("purchase_date")),
            price_inc_gst=_price(data.get("price_inc_gst")),
            category=data.get("category"),
        )


def get_invoice_extractor() -> InvoiceExtractor:
    """Return the invoice extractor named by settings.AI_PROVIDER ("fake" unless you change it)."""
    providers = settings.AI_PROVIDERS
    name = settings.AI_PROVIDER
    if name not in providers:
        known = ", ".join(sorted(providers))
        raise ImproperlyConfigured(
            f"Unknown AI_PROVIDER {name!r}. Known providers: {known}."
        )
    try:
        cls = import_string(providers[name])
    except ImportError as exc:
        raise ImproperlyConfigured(
            f"Could not load AI provider {name!r} ({providers[name]}): {exc}"
        ) from exc
    return cls()
