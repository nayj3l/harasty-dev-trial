from apps.tables import Column, Filter, TableSpec

from .models import Supplier

# Filter values are strings; Django turns "True"/"False" into booleans for a BooleanField.
SUPPLIER_TABLE = TableSpec(
    Supplier,
    columns=[
        Column("name", "Name", link=True),
        Column("contact_email", "Email"),
        Column("phone", "Phone"),
        Column("payment_terms_days", "Terms (days)"),
        Column("active", "Active"),
    ],
    search_fields=["name", "contact_email", "phone"],
    filters=[Filter("active", "Status", [("True", "Active"), ("False", "Inactive")])],
    default_sort="name",
    page_size=25,
)
