from pathlib import Path
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from companies.models import Company, Installation
from core.utils import get_safe_next_url

from .forms import (
    InputFileForm,
    EnergyBillForm,
    EnergyBillFormSet,
    EnergyBillManualForm,
    EnergyBillBatchHeaderForm,
    EnergyBillBatchRowFormSet,
    meses_do_lote,
)
from .models import InputFile, EnergyBill

from energy.service.processamento_contas import (
    conta_alterada_a_mao,
    processar_arquivo,
)


@login_required
def input_file_create(request):
    next_url = get_safe_next_url(
        request,
        reverse("energy:input_file_company_list"),
    )

    if request.method == "POST":
        form = InputFileForm(
            request.POST,
            request.FILES,
            user=request.user,
        )

        if form.is_valid():
            installation = form.cleaned_data["installation"]
            uploaded_files = form.cleaned_data["original_files"]

            with transaction.atomic():
                for uploaded_file in uploaded_files:
                    InputFile.objects.create(
                        installation=installation,
                        original_file=uploaded_file,
                        original_name=uploaded_file.name,
                        status="pending",
                    )

            file_count = len(uploaded_files)

            if file_count == 1:
                message = "Arquivo enviado e armazenado com sucesso."
            else:
                message = (
                    f"{file_count} arquivos foram enviados "
                    "e armazenados com sucesso."
                )

            messages.success(request, message)

            return redirect(
                "energy:input_file_list",
                installation_id=installation.id,
            )

    else:
        initial = {}

        installation_id = request.GET.get("installation")

        if installation_id:
            installation = get_object_or_404(
                Installation,
                id=installation_id,
                company__owner=request.user,
            )

            initial["installation"] = installation.id
            initial["company"] = installation.company_id

        form = InputFileForm(
            user=request.user,
            initial=initial,
        )

    return render(
        request,
        "energy/input_file_form.html",
        {
            "form": form,
            "next_url": next_url,
        },
    )


from django.db.models import Count, Q

@login_required
def input_file_company_list(request):
    # Empresas e instalações inativas não aparecem aqui, como nos
    # formulários de envio, de conta manual e de cálculo. Os dados delas
    # continuam guardados e voltam a aparecer se forem reativadas.
    instalacao_ativa = Q(installations__is_active=True)

    companies = (
        Company.objects
        .filter(owner=request.user, is_active=True)
        .annotate(
            input_file_count=Count(
                "installations__input_files",
                filter=instalacao_ativa,
                distinct=True,
            ),
            manual_bill_count=Count(
                "installations__energy_bills",
                filter=instalacao_ativa & Q(
                    installations__energy_bills__source="manual",
                    installations__energy_bills__input_file__isnull=True,
                ),
                distinct=True,
            ),
            installation_count=Count(
                "installations",
                filter=instalacao_ativa,
                distinct=True,
            ),
        )
        .order_by("name")
    )

    for company in companies:
        company.displayed_bill_count = (
            company.input_file_count
            + company.manual_bill_count
        )

        company.single_installation = (
            company.installations.filter(is_active=True).first()
            if company.installation_count == 1
            else None
        )

    return render(
        request,
        "energy/input_file_company_list.html",
        {
            "companies": companies,
        },
    )

@login_required
def input_file_list(request, installation_id):
    installation = get_object_or_404(
        Installation,
        id=installation_id,
        company__owner=request.user,
    )

    back_url = get_safe_next_url(
        request,
        reverse(
            "companies:installation_list",
            kwargs={"company_id": installation.company_id},
        ),
    )

    input_files = list(
        InputFile.objects
        .filter(installation=installation)
        .prefetch_related("energy_bills")
        .order_by("-created_at")
    )

    # Ao reprocessar, o usuário escolhe se mantém essas correções.
    for input_file in input_files:
        input_file.contas_editadas = ", ".join(
            f"{conta.month:02d}/{conta.year}"
            for conta in sorted(
                input_file.energy_bills.all(),
                key=lambda conta: (conta.year, conta.month),
            )
            if conta_alterada_a_mao(conta)
        )

    manual_bills = (
        EnergyBill.objects
        .filter(
            installation=installation,
            source="manual",
            input_file__isnull=True,
        )
        .order_by("-year", "-month")
    )

    return render(
        request,
        "energy/input_file_list.html",
        {
            "installation": installation,
            "input_files": input_files,
            "manual_bills": manual_bills,
            "back_url": back_url,
        },
    )

@login_required
@require_POST
def input_file_process(request, pk):
    input_file = get_object_or_404(
        InputFile,
        pk=pk,
        installation__company__owner=request.user,
    )

    success, message, avisos = processar_arquivo(
        input_file,
        substituir_editadas=request.POST.get("editadas") == "substituir",
    )

    for aviso in avisos:
        messages.warning(request, aviso)

    if success:
        messages.success(request, message)

        return redirect(
            "energy:input_file_bills",
            pk=input_file.id,
        )

    messages.error(request, message)

    return redirect(
        "energy:input_file_list",
        installation_id=input_file.installation_id,
    )


@login_required
def input_file_process_batch(request, installation_id):
    installation = get_object_or_404(
        Installation,
        id=installation_id,
        company__owner=request.user,
    )

    if request.method == "POST":
        input_file_ids = request.POST.getlist("input_file_ids")

        input_files = InputFile.objects.filter(
            pk__in=input_file_ids,
            installation=installation,
        )

        if not input_files:
            messages.warning(
                request,
                "Nenhum arquivo selecionado para processamento.",
            )

        else:
            processed_ids = []
            avisos = []
            meses_do_lote = {}

            for input_file in input_files.order_by("created_at"):
                success, message, avisos_arquivo = processar_arquivo(
                    input_file,
                    meses_do_lote=meses_do_lote,
                )

                avisos.extend(avisos_arquivo)

                if success:
                    processed_ids.append(str(input_file.id))
                else:
                    messages.error(request, message)

            for aviso in avisos:
                messages.warning(request, aviso)

            if processed_ids:
                messages.success(
                    request,
                    f"{len(processed_ids)} arquivo(s) processado(s) com sucesso.",
                )

            if processed_ids:
                bills_url = reverse(
                    "energy:input_file_bills_batch",
                    kwargs={"installation_id": installation.id},
                )

                return redirect(
                    f"{bills_url}?input_file_ids={','.join(processed_ids)}"
                )

    return redirect(
        "energy:input_file_list",
        installation_id=installation.id,
    )


@login_required
def energy_bill_review_batch(request, installation_id):
    installation = get_object_or_404(
        Installation,
        id=installation_id,
        company__owner=request.user,
    )

    if request.method == "POST":
        input_file_ids_raw = request.POST.get("input_file_ids", "")
    else:
        input_file_ids_raw = request.GET.get("input_file_ids", "")

    input_file_ids = [
        value for value in input_file_ids_raw.split(",") if value
    ]

    queryset = EnergyBill.objects.filter(installation=installation)

    if input_file_ids:
        queryset = queryset.filter(input_file_id__in=input_file_ids)

    queryset = queryset.order_by("year", "month")

    if request.method == "POST":
        formset = EnergyBillFormSet(
            request.POST,
            queryset=queryset,
        )

        if formset.is_valid():
            for form in formset.forms:
                if form.has_changed():
                    bill = form.save(commit=False)
                    bill.manually_edited = True
                    bill.save()

            messages.success(
                request,
                "Contas revisadas com sucesso.",
            )

            return redirect(
                "energy:input_file_list",
                installation_id=installation.id,
            )

    else:
        formset = EnergyBillFormSet(queryset=queryset)

    return render(
        request,
        "energy/energy_bill_review_batch.html",
        {
            "installation": installation,
            "formset": formset,
            "input_file_ids": input_file_ids_raw,
        },
    )


@login_required
def input_file_delete(request, pk):
    input_file = get_object_or_404(
        InputFile,
        pk=pk,
        installation__company__owner=request.user,
    )

    installation_id = input_file.installation_id

    if request.method == "POST":

        if input_file.energy_bills.exists():
            messages.error(
                request,
                "Este arquivo possui dados processados "
                "e não pode ser excluído.",
            )

            return redirect(
                "energy:input_file_list",
                installation_id=installation_id,
            )

        if input_file.original_file:
            input_file.original_file.delete(save=False)

        input_file.delete()

        messages.success(
            request,
            "Arquivo excluído com sucesso."
        )

    return redirect(
        "energy:input_file_list",
        installation_id=installation_id,
    )


def _ids_do_post(request, nome):
    """Ids marcados nas caixas de seleção (ignora valores que não são número)."""
    return [valor for valor in request.POST.getlist(nome) if valor.isdigit()]


@login_required
@require_POST
def input_file_delete_batch(request, installation_id):
    """
    Exclui os PDFs e as contas manuais marcados na página de contas.
    PDFs com contas extraídas continuam protegidos, como na exclusão
    de um arquivo só: são pulados e listados no aviso.
    """
    installation = get_object_or_404(
        Installation,
        id=installation_id,
        company__owner=request.user,
    )

    # filtrar pela instalação garante que só entra o que é do usuário
    input_files = InputFile.objects.filter(
        pk__in=_ids_do_post(request, "input_file_ids"),
        installation=installation,
    ).order_by("original_name")

    manual_bills = EnergyBill.objects.filter(
        pk__in=_ids_do_post(request, "manual_bill_ids"),
        installation=installation,
        source="manual",
        input_file__isnull=True,
    )

    if not input_files and not manual_bills:
        messages.warning(request, "Nenhum item selecionado para exclusão.")

        return redirect("energy:input_file_list", installation_id=installation.id)

    arquivos_excluidos = 0
    pulados = []

    for input_file in input_files:
        if input_file.energy_bills.exists():
            pulados.append(input_file.original_name)
            continue

        if input_file.original_file:
            input_file.original_file.delete(save=False)

        input_file.delete()
        arquivos_excluidos += 1

    # delete() devolve (total, {modelo: quantidade}); conta só as EnergyBill
    _, por_modelo = manual_bills.delete()
    contas_excluidas = por_modelo.get("energy.EnergyBill", 0)

    partes = []

    if arquivos_excluidos:
        partes.append(f"{arquivos_excluidos} arquivo(s)")

    if contas_excluidas:
        partes.append(f"{contas_excluidas} conta(s) manual(is)")

    if partes:
        messages.success(request, f"{' e '.join(partes)} excluído(s) com sucesso.")

    if pulados:
        messages.warning(
            request,
            f"Não foram excluídos porque têm contas extraídas: "
            f"{', '.join(pulados)}.",
        )

    return redirect("energy:input_file_list", installation_id=installation.id)


@login_required
def input_file_bills(request, pk):
    input_file = get_object_or_404(
        InputFile,
        pk=pk,
        installation__company__owner=request.user,
    )

    return render(
        request,
        "energy/input_file_bills.html",
        {
            "input_file": input_file,
            "installation": input_file.installation,
            "groups": _bills_by_input_file([input_file]),
        },
    )


@login_required
def input_file_bills_batch(request, installation_id):
    installation = get_object_or_404(
        Installation,
        id=installation_id,
        company__owner=request.user,
    )

    input_file_ids = [
        value
        for value in request.GET.get("input_file_ids", "").split(",")
        if value.isdigit()
    ]

    input_files = list(
        InputFile.objects
        .filter(pk__in=input_file_ids, installation=installation)
        .order_by("original_name")
    )

    return render(
        request,
        "energy/input_file_bills.html",
        {
            # com um arquivo só, a página fica igual à de um PDF
            "input_file": input_files[0] if len(input_files) == 1 else None,
            "installation": installation,
            "groups": _bills_by_input_file(input_files),
        },
    )


def _bills_by_input_file(input_files):
    # Uma consulta só, separada por arquivo depois.
    bills_by_file = {input_file.pk: [] for input_file in input_files}

    for bill in (
        EnergyBill.objects
        .filter(input_file__in=input_files)
        .order_by("year", "month")
    ):
        bills_by_file[bill.input_file_id].append(bill)

    return [
        {
            "input_file": input_file,
            "bills": bills_by_file[input_file.pk],
        }
        for input_file in input_files
    ]


@login_required
def energy_bill_detail(request, pk):
    energy_bill = get_object_or_404(
        EnergyBill,
        pk=pk,
        installation__company__owner=request.user,
        source="manual",
        input_file__isnull=True,
    )

    return render(
        request,
        "energy/input_file_bills.html",
        {
            "input_file": None,
            "installation": energy_bill.installation,
            "groups": [{"input_file": None, "bills": [energy_bill]}],
        },
    )


@login_required
def energy_bill_update(request, pk):
    energy_bill = get_object_or_404(
        EnergyBill,
        pk=pk,
        installation__company__owner=request.user,
    )

    input_file = energy_bill.input_file

    # guardado antes da validação, que copia os valores digitados para a conta
    period = f"{energy_bill.month:02d}/{energy_bill.year}"

    if input_file:
        default_url = reverse(
            "energy:input_file_bills",
            kwargs={"pk": input_file.id},
        )
    else:
        default_url = reverse(
            "energy:input_file_list",
            kwargs={"installation_id": energy_bill.installation_id},
        )

    # volta para a página que chamou (ex.: dados extraídos de vários PDFs)
    back_url = get_safe_next_url(request, default_url)

    if request.method == "POST":
        form = EnergyBillForm(
            request.POST,
            instance=energy_bill,
        )

        if form.is_valid():
            energy_bill = form.save(
                commit=False
            )

            energy_bill.manually_edited = True

            energy_bill.save()

            messages.success(
                request,
                "Dados da conta atualizados com sucesso.",
            )

            return redirect(back_url)

    else:
        form = EnergyBillForm(
            instance=energy_bill,
        )

    return render(
        request,
        "energy/energy_bill_form.html",
        {
            "form": form,
            "energy_bill": energy_bill,
            "period": period,
            "cancel_url": back_url,
        },
    )


@login_required
def energy_bill_create_manual(request):
    next_url = get_safe_next_url(
        request,
        reverse("energy:input_file_company_list"),
    )

    if request.method == "POST":
        form = EnergyBillManualForm(
            request.POST,
            user=request.user,
        )

        if form.is_valid():
            energy_bill = form.save(
                commit=False
            )

            energy_bill.source = "manual"
            energy_bill.manually_edited = False
            energy_bill.input_file = None

            energy_bill.save()

            messages.success(
                request,
                "Conta de energia inserida com sucesso.",
            )

            return redirect(
                "energy:input_file_company_list"
            )

    else:
        installation_id = request.GET.get("installation")

        initial = {}

        if installation_id:
            installation = get_object_or_404(
                Installation,
                id=installation_id,
                company__owner=request.user,
            )

            initial["installation"] = installation.id
            initial["company"] = installation.company_id

        form = EnergyBillManualForm(
            user=request.user,
            initial=initial,
        )

    return render(
        request,
        "energy/energy_bill_manual_form.html",
        {
            "form": form,
            "next_url": next_url,
        },
    )

@login_required
def energy_bill_create_manual_batch(request):
    next_url = get_safe_next_url(
        request,
        reverse("energy:input_file_company_list"),
    )

    if request.method == "POST":
        header = EnergyBillBatchHeaderForm(request.POST, user=request.user)
        formset = EnergyBillBatchRowFormSet(request.POST, prefix="linhas")

        if header.is_valid() and formset.is_valid():
            installation = header.cleaned_data["installation"]
            meses = meses_do_lote(
                header.cleaned_data["start_month"],
                header.cleaned_data["start_year"],
            )

            preenchidas = [
                (form, mes, ano)
                for form, (mes, ano) in zip(formset.forms, meses)
                if form.has_changed()
            ]

            if not preenchidas:
                messages.error(
                    request,
                    "Preencha pelo menos um mês da tabela.",
                )

            else:
                ja_existem = set(
                    EnergyBill.objects
                    .filter(installation=installation)
                    .values_list("month", "year")
                )

                for form, mes, ano in preenchidas:
                    if (mes, ano) in ja_existem:
                        form.add_error(
                            None,
                            f"Já existe uma conta de {mes:02d}/{ano} "
                            f"para esta instalação.",
                        )

                # tudo ou nada: com qualquer erro, nenhuma conta é salva
                if not any(form.errors for form, _, _ in preenchidas):
                    with transaction.atomic():
                        for form, mes, ano in preenchidas:
                            dados = form.cleaned_data

                            EnergyBill.objects.create(
                                installation=installation,
                                input_file=None,
                                source="manual",
                                manually_edited=False,
                                month=mes,
                                year=ano,
                                tariff_type=header.cleaned_data["tariff_type"],
                                demand_with_icms_kw=dados["demand_with_icms_kw"],
                                demand_with_icms_unit_price=(
                                    dados["demand_with_icms_unit_price"]
                                ),
                                demand_without_icms_kw=(
                                    dados["demand_without_icms_kw"]
                                ),
                                demand_without_icms_unit_price=(
                                    dados["demand_without_icms_unit_price"]
                                ),
                                icms_tax_rate=(
                                    dados["icms_tax_rate"]
                                    if dados["icms_tax_rate"] is not None
                                    else header.cleaned_data["icms_tax_rate"]
                                ),
                                contracted_demand=(
                                    dados["contracted_demand"]
                                    if dados["contracted_demand"] is not None
                                    else header.cleaned_data["contracted_demand"]
                                ),
                            )

                    quantidade = len(preenchidas)

                    messages.success(
                        request,
                        "1 conta de energia inserida com sucesso."
                        if quantidade == 1
                        else f"{quantidade} contas de energia inseridas com sucesso.",
                    )

                    return redirect(
                        "energy:input_file_list",
                        installation_id=installation.id,
                    )

    else:
        initial = {}

        installation_id = request.GET.get("installation")

        if installation_id:
            installation = get_object_or_404(
                Installation,
                id=installation_id,
                company__owner=request.user,
            )

            initial["installation"] = installation.id
            initial["company"] = installation.company_id

        header = EnergyBillBatchHeaderForm(user=request.user, initial=initial)
        formset = EnergyBillBatchRowFormSet(prefix="linhas")

    # nomes das linhas (ex.: "10/2024") a partir do mês/ano do topo;
    # o JavaScript da página atualiza quando o usuário muda esses campos
    try:
        mes_inicial = int(header["start_month"].value() or 1)
        ano_inicial = int(header["start_year"].value())
        meses = meses_do_lote(mes_inicial, ano_inicial)
    except (TypeError, ValueError):
        meses = [(None, None)] * len(formset.forms)

    return render(
        request,
        "energy/energy_bill_manual_batch_form.html",
        {
            "form": header,
            "formset": formset,
            "linhas": zip(formset.forms, meses),
            "next_url": next_url,
        },
    )


@login_required
def energy_bill_delete_manual(request, pk):
    energy_bill = get_object_or_404(
        EnergyBill,
        pk=pk,
        installation__company__owner=request.user,
        source="manual",
        input_file__isnull=True,
    )

    installation_id = energy_bill.installation_id

    if request.method == "POST":
        energy_bill.delete()

        messages.success(
            request,
            "Conta de energia excluída com sucesso.",
        )

    return redirect(
        "energy:input_file_list",
        installation_id=installation_id,
    )


@login_required(redirect_field_name=None)
def protected_media(request, path):
    """
    Entrega um PDF enviado só para o dono dele.
    Responde 404 para quem não é dono (sem revelar que o arquivo existe).
    Sem login, vai para a tela de login sem ?next= (o nome do arquivo
    não aparece no endereço).
    """
    input_file = (
        InputFile.objects
        .filter(installation__company__owner=request.user)
        .filter(Q(original_file=path) | Q(processed_file=path))
        .first()
    )

    if not input_file:
        raise Http404

    # No Docker o nginx envia o arquivo: o Django só confere o dono e avisa
    # o nginx pelo cabeçalho X-Accel-Redirect (pasta "internal" do nginx).
    if settings.SERVE_MEDIA_WITH_NGINX:
        response = HttpResponse(content_type="application/pdf")
        response["X-Accel-Redirect"] = f"/protected-media/{quote(path)}"
    else:
        # Sem nginx (runserver no Windows), o próprio Django envia.
        full_path = Path(settings.MEDIA_ROOT) / path

        if not full_path.is_file():
            raise Http404

        response = FileResponse(open(full_path, "rb"), content_type="application/pdf")

    # Fatura é dado sensível: o navegador não deve guardar cópia
    # (num computador compartilhado, outra pessoa abriria pelo cache).
    response["Cache-Control"] = "private, no-store"

    return response
