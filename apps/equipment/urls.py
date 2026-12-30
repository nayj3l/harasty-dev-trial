from django.urls import path

from . import views

app_name = "equipment"

urlpatterns = [
    path("", views.equipment_list, name="list"),
    path("add/", views.equipment_add, name="add"),
    path("export.xlsx", views.equipment_export_xlsx, name="export_xlsx"),
    path("export.csv", views.equipment_export_csv, name="export_csv"),
    path("report.pdf", views.equipment_pdf, name="pdf"),
    path("import/", views.equipment_import, name="import"),
    path("import/confirm/", views.equipment_import_confirm, name="import_confirm"),
    path("import/<int:pk>/undo/", views.equipment_import_undo, name="import_undo"),
    path("<int:pk>/", views.equipment_detail, name="detail"),
    path("<int:pk>/edit/", views.equipment_edit, name="edit"),
    path("<int:pk>/delete/", views.equipment_delete, name="delete"),
]
