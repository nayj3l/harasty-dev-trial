from apps.tables import Column, Filter, TableSpec

from .models import Equipment

EQUIPMENT_TABLE = TableSpec(
    Equipment,
    columns=[
        Column("asset_number", "Asset no.", link=True),
        Column("name", "Name", link=True),
        Column("category", "Category"),
        Column("location", "Location"),
        Column("purchase_date", "Purchased", format="date"),
        Column("purchase_price", "Price (inc GST)", format="aud"),
        Column("status", "Status"),
    ],
    search_fields=["asset_number", "name", "location"],
    filters=[
        Filter("category", "Category", Equipment.CATEGORY_CHOICES),
        Filter("status", "Status", Equipment.STATUS_CHOICES),
    ],
    default_sort="asset_number",
    page_size=25,
)
