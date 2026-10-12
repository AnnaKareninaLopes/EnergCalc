import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count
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
)
from .models import InputFile, EnergyBill

from energy.service.pdf_extraction import (
    extrair_dados_pdf,
)

from energy.service.data_processing import (
    processar_dados_extraidos,
    dados_para_energy_bill,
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
    companies = (
        Company.objects
        .filter(owner=request.user)
        .annotate(
            input_file_count=Count(
                "installations__input_files",
                distinct=True,
            ),
            manual_bill_count=Count(
                "installations__energy_bills",
                filter=Q(
                    installations__energy_bills__source="manual",
                    installations__energy_bills__input_file__isnull=True,
                ),
                distinct=True,
            ),
            installation_count=Count(
                "installations",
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
            company.installations.first()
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

    input_files = (
        InputFile.objects
        .filter(installation=installation)
        .prefetch_related("energy_bills")
        .order_by("-created_at")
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

def _apenas_digitos(texto):
    return re.sub(r"\D", "", texto or "")


def _identificar_conta(dados):
    """
    Retorna (tipo, numero_lido) do número que identifica a conta:
    "instalacao" no layout antigo, "unidade" no layout novo,
    ou (None, "") quando nenhum dos dois foi lido.
    """
    numero_instalacao = dados.get("numero_instalacao") or ""

    if re.fullmatch(r"\d{10}", numero_instalacao):
        return "instalacao", numero_instalacao

    numero_unidade = dados.get("numero_unidade_consumidora") or ""

    if re.fullmatch(r"[\d.\-]+", numero_unidade) and len(_apenas_digitos(numero_unidade)) >= 8:
        return "unidade", numero_unidade

    return None, ""


def _process_input_file(input_file):
    """
    Extrai e grava as contas de um InputFile.
    Retorna (sucesso, mensagem, avisos).

    Cada conta é conferida pelo número que ela traz: número da
    instalação (layout antigo) ou da unidade consumidora (layout novo).
    Se esse número não estiver cadastrado, ele é preenchido a partir das
    contas (quando todas trazem o mesmo). Contas de outra instalação não
    são salvas e ficam nos avisos.
    """

    caminho_pdf = input_file.original_file.path
    installation = input_file.installation
    avisos = []

    cadastrados = {
        "instalacao": _apenas_digitos(installation.installation_number),
        "unidade": _apenas_digitos(installation.consumer_unit_number),
    }
    rotulos = {
        "instalacao": "instalação",
        "unidade": "unidade consumidora",
    }

    try:
        dados_extraidos = extrair_dados_pdf(
            caminho_pdf
        )

        if not dados_extraidos:
            input_file.status = "error"
            input_file.save(
                update_fields=["status", "updated_at"]
            )

            return False, "Não foi possível extrair dados do arquivo.", avisos

        dados_organizados = processar_dados_extraidos(
            dados_extraidos
        )

        contas = []

        for dados in dados_organizados:
            dados_energy_bill = dados_para_energy_bill(
                dados
            )

            month = dados_energy_bill.pop("month")
            year = dados_energy_bill.pop("year")
            tipo, numero_lido = _identificar_conta(dados)

            contas.append(
                (f"{month:02d}/{year}", month, year, dados_energy_bill, tipo, numero_lido)
            )

        nome = input_file.original_name
        campos = {
            "instalacao": "installation_number",
            "unidade": "consumer_unit_number",
        }
        tipos_ambiguos = set()

        # Campo vazio: se todas as contas daquele layout trazem o mesmo
        # número, ele é cadastrado automaticamente. Se trazem números
        # diferentes (PDF misturado), essas contas não são salvas.
        for tipo in ("instalacao", "unidade"):
            if cadastrados[tipo]:
                continue

            lidos = {}

            for periodo, _, _, _, tipo_conta, numero_lido in contas:
                if tipo_conta == tipo:
                    lidos.setdefault(_apenas_digitos(numero_lido), (numero_lido, periodo))

            if len(lidos) == 1:
                digitos, (numero_lido, periodo) = next(iter(lidos.items()))

                setattr(installation, campos[tipo], numero_lido)
                installation.save(update_fields=[campos[tipo], "updated_at"])
                cadastrados[tipo] = digitos

                avisos.append(
                    f"Número da {rotulos[tipo]} {numero_lido} cadastrado "
                    f"automaticamente em \"{installation.name}\" a partir da "
                    f"conta {periodo}. Confira na edição da instalação."
                )

            elif len(lidos) > 1:
                tipos_ambiguos.add(tipo)

                avisos.append(
                    f"{nome}: tem contas de mais de uma {rotulos[tipo]} "
                    f"({', '.join(n for n, _ in lidos.values())}) e "
                    f"\"{installation.name}\" não tem esse número cadastrado. "
                    f"Essas contas não foram salvas: cadastre o número na "
                    f"edição da instalação e processe o arquivo de novo."
                )

        contas_puladas = []
        contas_sem_numero_lido = []
        contas_salvas = 0

        with transaction.atomic():

            for periodo, month, year, dados_energy_bill, tipo, numero_lido in contas:

                if tipo is None:
                    contas_sem_numero_lido.append(periodo)

                elif tipo in tipos_ambiguos:
                    continue

                elif _apenas_digitos(numero_lido) != cadastrados[tipo]:
                    contas_puladas.append(
                        f"{periodo} ({rotulos[tipo]} {numero_lido})"
                    )
                    continue

                EnergyBill.objects.update_or_create(
                    installation=installation,
                    month=month,
                    year=year,
                    defaults={
                        "input_file": input_file,
                        **dados_energy_bill,
                    },
                )

                contas_salvas += 1

            if contas_salvas:
                input_file.status = "processed"
            else:
                input_file.status = "error"

            input_file.save(
                update_fields=["status", "updated_at"]
            )

        if contas_sem_numero_lido:
            avisos.append(
                f"{nome}: não foi possível ler o número da instalação nem da "
                f"unidade consumidora em {', '.join(contas_sem_numero_lido)}. "
                f"Confira se são de \"{installation.name}\"."
            )

        if not contas_salvas:
            if contas_puladas:
                mensagem = (
                    f"{nome}: nenhuma conta é de \"{installation.name}\". "
                    f"Contas encontradas: {', '.join(contas_puladas)}."
                )
            else:
                mensagem = f"{nome}: nenhuma conta foi salva."

            return False, mensagem, avisos

        if contas_puladas:
            avisos.append(
                f"{nome}: {len(contas_puladas)} conta(s) de outra instalação "
                f"não foram salvas: {', '.join(contas_puladas)}."
            )

        return True, "Conta processada com sucesso.", avisos

    except Exception as error:
        input_file.status = "error"

        input_file.save(
            update_fields=["status", "updated_at"]
        )

        print(
            f"Erro ao processar "
            f"{input_file.original_name}: {error}"
        )

        return False, "Ocorreu um erro ao processar o arquivo.", avisos


@login_required
@require_POST
def input_file_process(request, pk):
    input_file = get_object_or_404(
        InputFile,
        pk=pk,
        installation__company__owner=request.user,
    )

    success, message, avisos = _process_input_file(input_file)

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
            error_count = 0
            avisos = []

            for input_file in input_files:
                success, message, avisos_arquivo = _process_input_file(input_file)

                for aviso in avisos_arquivo:
                    # o aviso de "sem número cadastrado" se repete por arquivo
                    if aviso not in avisos:
                        avisos.append(aviso)

                if success:
                    processed_ids.append(str(input_file.id))
                else:
                    error_count += 1
                    messages.error(request, message)

            for aviso in avisos:
                messages.warning(request, aviso)

            if processed_ids:
                messages.success(
                    request,
                    f"{len(processed_ids)} arquivo(s) processado(s) com sucesso.",
                )

            if error_count:
                messages.error(
                    request,
                    f"{error_count} arquivo(s) não puderam ser processados.",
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
    return [
        {
            "input_file": input_file,
            "bills": (
                EnergyBill.objects
                .filter(input_file=input_file)
                .order_by("year", "month")
            ),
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