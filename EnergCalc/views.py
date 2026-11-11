from django.shortcuts import render
from django.contrib.auth.decorators import login_required

from analysis.models import Results
from companies.models import Installation
from energy.models import EnergyBill


@login_required
def index(request):
    # Visão Geral: orientações de uso + quais passos o usuário já fez.
    # Conta só empresas e instalações ativas (as inativas ficam escondidas no sistema).
    instalacoes = Installation.objects.filter(
        company__owner=request.user,
        company__is_active=True,
        is_active=True,
    )

    contexto = {
        "total_empresas": instalacoes.values("company").distinct().count(),
        "total_instalacoes": instalacoes.count(),
        "total_contas": EnergyBill.objects.filter(installation__in=instalacoes).count(),
        "total_calculos": Results.objects.filter(installation__company__owner=request.user).count(),
    }

    return render(request, 'energcalc/index.html', contexto)
