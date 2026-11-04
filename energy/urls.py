from django.urls import path

from . import views

app_name = "energy"

urlpatterns = [
    path(
        "arquivos/",
        views.input_file_company_list,
        name="input_file_company_list",
    ),
    path(
        "arquivos/instalacao/<int:installation_id>/",
        views.input_file_list,
        name="input_file_list",
    ),
    path(
        "arquivos/criar/",
        views.input_file_create,
        name="input_file_create",
    ),
    path(
        "arquivos/<int:pk>/processar/",
        views.input_file_process,
        name="input_file_process"
    ),
    path(
        "arquivos/instalacao/<int:installation_id>/processar-lote/",
        views.input_file_process_batch,
        name="input_file_process_batch",
    ),
    path(
        "arquivos/instalacao/<int:installation_id>/revisar/",
        views.energy_bill_review_batch,
        name="energy_bill_review_batch",
    ),
    path(
        "arquivos/<int:pk>/excluir/",
        views.input_file_delete,
        name="input_file_delete",
    ),
    path(
        "arquivos/instalacao/<int:installation_id>/excluir-lote/",
        views.input_file_delete_batch,
        name="input_file_delete_batch",
    ),
    path(
        "arquivos/<int:pk>/contas/",
        views.input_file_bills,
        name="input_file_bills",
    ),
    path(
        "arquivos/instalacao/<int:installation_id>/dados-extraidos/",
        views.input_file_bills_batch,
        name="input_file_bills_batch",
    ),
    path(
        "contas/<int:pk>/dados/",
        views.energy_bill_detail,
        name="energy_bill_detail",
    ),
    path(
        "contas/<int:pk>/editar/",
        views.energy_bill_update,
        name="energy_bill_update",
    ),
    path(
        "contas/inserir/",
        views.energy_bill_create_manual,
        name="energy_bill_create_manual",
    ),
    path(
        "contas/<int:pk>/excluir/",
        views.energy_bill_delete_manual,
        name="energy_bill_delete_manual",
    ),
]