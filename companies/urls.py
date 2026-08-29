from django.urls import path

from . import views

app_name = "companies"

urlpatterns = [
    path(
        "",
        views.company_list,
        name="company_list",
    ),
    path(
        "nova/",
        views.create_company,
        name="create_company",
    ),
    path(
        "<int:company_id>/",
        views.company_detail,
        name="company_detail"
    ),
    path(
        "<int:company_id>/editar/",
        views.company_update,
        name="company_update"
    ),
    path(
        "<int:company_id>/alterar-status/",
        views.company_toggle_status,
        name="company_toggle_status",
    ),
]