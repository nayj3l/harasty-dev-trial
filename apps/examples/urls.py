from django.urls import path

from . import views

app_name = "suppliers"

urlpatterns = [
    path("", views.supplier_list, name="list"),
    path("add/", views.supplier_add, name="add"),
    path("export.xlsx", views.supplier_export_xlsx, name="export_xlsx"),
    path("export.csv", views.supplier_export_csv, name="export_csv"),
    path("<int:pk>/", views.supplier_detail, name="detail"),
    path("<int:pk>/edit/", views.supplier_edit, name="edit"),
    path("<int:pk>/delete/", views.supplier_delete, name="delete"),
]
