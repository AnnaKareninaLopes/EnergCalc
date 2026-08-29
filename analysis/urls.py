from django.urls import path

from . import views

app_name = "analysis"

urlpatterns = [
    path(
        "novo_calculo/",
        views.calculation_create,
        name="calculation_create",
    ),
    path(
        "resultados/<int:pk>/",
        views.result_detail,
        name="result_detail",
    ),
    path(
        "resultados/",
        views.result_list,
        name="result_list",
    ),
]