"""
Processamento de um PDF de contas: lê as contas, confere se são da
instalação (pelo número da instalação ou da unidade consumidora) e grava.

As views só chamam processar_arquivo(); as outras funções são as etapas.
"""
import re
from dataclasses import dataclass, field
from urllib.parse import urlencode

from django.db import transaction
from django.urls import reverse
from django.utils.html import format_html

from companies.models import Installation
from core.utils import INSTALACAO_REGEX, UNIDADE_CONSUMIDORA_REGEX
from energy.models import EnergyBill, modalidade_e_verde

from .data_processing import dados_para_energy_bill, processar_dados_extraidos
from .pdf_extraction import extrair_dados_pdf


# "instalacao" = layout antigo das contas; "unidade" = layout novo (2026).
CAMPOS = {
    "instalacao": "installation_number",
    "unidade": "consumer_unit_number",
}

ROTULOS = {
    "instalacao": "instalação",
    "unidade": "unidade consumidora",
}


@dataclass
class ContaLida:
    """Uma conta lida do PDF, antes de ser gravada."""

    month: int
    year: int
    dados: dict
    tipo: str | None
    numero_lido: str

    @property
    def periodo(self):
        return f"{self.month:02d}/{self.year}"


@dataclass
class Resultado:
    """O que aconteceu com as contas de um arquivo."""

    salvas: int = 0
    confirmadas: list = field(default_factory=list)
    mantidas: list = field(default_factory=list)
    puladas: list = field(default_factory=list)
    sem_numero: list = field(default_factory=list)
    outra_modalidade: list = field(default_factory=list)
    repetidas: list = field(default_factory=list)
    removidas: list = field(default_factory=list)
    antigas_mantidas: list = field(default_factory=list)


def apenas_digitos(texto):
    return re.sub(r"\D", "", texto or "")


def identificar_conta(dados):
    """
    Retorna (tipo, numero_lido) do número que identifica a conta:
    "instalacao" no layout antigo, "unidade" no layout novo,
    ou (None, "") quando nenhum dos dois foi lido.
    """
    numero_instalacao = dados.get("numero_instalacao") or ""

    if re.fullmatch(INSTALACAO_REGEX, numero_instalacao):
        return "instalacao", numero_instalacao

    numero_unidade = (dados.get("numero_unidade_consumidora") or "").replace(" ", "")

    # Só o formato completo (0.000.000.000-00): um pedaço do número da
    # instalação, lido pela caixa vizinha, nunca tem esse formato.
    if re.fullmatch(UNIDADE_CONSUMIDORA_REGEX, numero_unidade):
        return "unidade", numero_unidade

    return None, ""


def conta_alterada_a_mao(conta):
    return conta.manually_edited or conta.source == "manual"


def instalacao_com_numero(installation, campo, digitos):
    """Outra instalação do mesmo usuário que já usa esse número."""
    outras = (
        Installation.objects
        .filter(company__owner=installation.company.owner)
        .exclude(pk=installation.pk)
        .select_related("company")
    )

    for outra in outras:
        if apenas_digitos(getattr(outra, campo)) == digitos:
            return outra

    return None


def ler_contas(input_file):
    """PDF -> lista de ContaLida, ou None se nada foi extraído."""
    dados_extraidos = extrair_dados_pdf(input_file.original_file.path)

    if not dados_extraidos:
        return None

    contas = []

    for dados in processar_dados_extraidos(dados_extraidos):
        dados_energy_bill = dados_para_energy_bill(dados)
        tipo, numero_lido = identificar_conta(dados)

        contas.append(
            ContaLida(
                month=dados_energy_bill.pop("month"),
                year=dados_energy_bill.pop("year"),
                dados=dados_energy_bill,
                tipo=tipo,
                numero_lido=numero_lido,
            )
        )

    return contas


def link_edicao_instalacao(installation, texto):
    """
    Link para a edição da instalação, para usar dentro de um aviso.
    O "Voltar" da edição (?next=) leva às contas dessa instalação.
    """
    url = reverse(
        "companies:installation_update",
        kwargs={"installation_id": installation.id},
    )
    voltar = reverse(
        "energy:input_file_list",
        kwargs={"installation_id": installation.id},
    )

    return format_html(
        '<a href="{}?{}" class="alert-link">{}</a>',
        url,
        urlencode({"next": voltar}),
        texto,
    )


def cadastrar_numeros(input_file, contas, avisos):
    """
    Campo vazio na instalação: se todas as contas daquele layout trazem o
    mesmo número, ele é cadastrado automaticamente. Se trazem números
    diferentes (PDF misturado) ou o número já é de outra instalação, esse
    layout fica bloqueado e as contas dele não são salvas.

    Retorna (cadastrados, bloqueados): os números da instalação (só
    dígitos) e o conjunto de tipos bloqueados.
    """
    installation = input_file.installation
    nome = input_file.original_name

    cadastrados = {
        tipo: apenas_digitos(getattr(installation, campo))
        for tipo, campo in CAMPOS.items()
    }
    bloqueados = set()

    for tipo, campo in CAMPOS.items():
        if cadastrados[tipo]:
            continue

        lidos = {}

        for conta in contas:
            if conta.tipo == tipo:
                lidos.setdefault(
                    apenas_digitos(conta.numero_lido),
                    (conta.numero_lido, conta.periodo),
                )

        if len(lidos) > 1:
            bloqueados.add(tipo)

            avisos.append(
                format_html(
                    '{}: tem contas de mais de uma {} ({}) e "{}" não tem '
                    "esse número cadastrado. Essas contas não foram salvas: "
                    "{} e processe o arquivo de novo.",
                    nome,
                    ROTULOS[tipo],
                    ", ".join(n for n, _ in lidos.values()),
                    installation.name,
                    link_edicao_instalacao(
                        installation, "cadastre o número na edição da instalação"
                    ),
                )
            )
            continue

        if not lidos:
            continue

        digitos, (numero_lido, periodo) = next(iter(lidos.items()))
        outra = instalacao_com_numero(installation, campo, digitos)

        if outra:
            bloqueados.add(tipo)

            avisos.append(
                f"{nome}: o número da {ROTULOS[tipo]} {numero_lido} "
                f"já está cadastrado em \"{outra.name}\" "
                f"({outra.company.name}). Essas contas não foram "
                f"salvas em \"{installation.name}\"."
            )
            continue

        setattr(installation, campo, numero_lido)
        installation.save(update_fields=[campo, "updated_at"])
        cadastrados[tipo] = digitos

        # format_html escapa os valores (o nome da instalação foi digitado
        # pelo usuário) e marca o texto como seguro, para o link aparecer.
        avisos.append(
            format_html(
                'Número da {} {} cadastrado automaticamente em "{}" a '
                "partir da conta {}. {}",
                ROTULOS[tipo],
                numero_lido,
                installation.name,
                periodo,
                link_edicao_instalacao(
                    installation, "Conferir na edição da instalação"
                ),
            )
        )

    return cadastrados, bloqueados


def gravar_contas(input_file, contas, cadastrados, bloqueados,
                  substituir_editadas, meses_do_lote):
    """Confere o número de cada conta e grava as que são da instalação."""
    installation = input_file.installation
    nome = input_file.original_name
    resultado = Resultado()

    for conta in contas:

        if conta.tipo is None:
            # número ilegível: sem como conferir a instalação, não salva
            resultado.sem_numero.append(conta.periodo)
            continue

        if conta.tipo in bloqueados:
            continue

        elif apenas_digitos(conta.numero_lido) != cadastrados[conta.tipo]:
            resultado.puladas.append(
                f"{conta.periodo} ({ROTULOS[conta.tipo]} {conta.numero_lido})"
            )
            continue

        # O cálculo só vale para a modalidade Verde. Se a modalidade não
        # foi lida (vazia), a conta é salva e o usuário a informa na revisão.
        modalidade = conta.dados.get("tariff_type")

        if modalidade and not modalidade_e_verde(modalidade):
            resultado.outra_modalidade.append(f"{conta.periodo} ({modalidade})")
            continue

        existente = EnergyBill.objects.filter(
            installation=installation,
            month=conta.month,
            year=conta.year,
        ).first()

        # Correções feitas à mão só são trocadas pelo PDF se o
        # usuário escolheu "Substituir pelos valores do PDF".
        if existente and conta_alterada_a_mao(existente) and not substituir_editadas:
            resultado.mantidas.append(conta.periodo)
            resultado.confirmadas.append(existente.pk)
            continue

        if meses_do_lote is not None:
            anterior = meses_do_lote.get((conta.month, conta.year))

            if anterior and anterior != nome:
                resultado.repetidas.append(
                    f"{conta.periodo} (está em {anterior} e {nome}; ficou a de {nome})"
                )

            meses_do_lote[(conta.month, conta.year)] = nome

        gravada, _ = EnergyBill.objects.update_or_create(
            installation=installation,
            month=conta.month,
            year=conta.year,
            defaults={
                "input_file": input_file,
                "source": "pdf",
                "manually_edited": False,
                **conta.dados,
            },
        )

        resultado.confirmadas.append(gravada.pk)
        resultado.salvas += 1

    return resultado


def remover_antigas(input_file, resultado, substituir_editadas):
    """
    Contas que vieram deste arquivo antes e agora não passaram na
    conferência (ex.: número da instalação corrigido) são removidas.
    As editadas à mão ficam, a menos que o usuário tenha escolhido substituir.
    """
    antigas = input_file.energy_bills.exclude(pk__in=resultado.confirmadas)

    if not substituir_editadas:
        resultado.antigas_mantidas = [
            f"{conta.month:02d}/{conta.year}"
            for conta in antigas.order_by("year", "month")
            if conta_alterada_a_mao(conta)
        ]

        antigas = antigas.exclude(manually_edited=True).exclude(source="manual")

    resultado.removidas = [
        f"{conta.month:02d}/{conta.year}"
        for conta in antigas.order_by("year", "month")
    ]

    antigas.delete()


def montar_avisos(input_file, resultado, avisos):
    """Avisos do arquivo, na ordem em que aparecem na tela."""
    installation = input_file.installation
    nome = input_file.original_name

    if resultado.sem_numero:
        manual_url = reverse("energy:energy_bill_create_manual")

        avisos.append(
            format_html(
                "{}: não foi possível ler o número da instalação nem da "
                "unidade consumidora em {}. Sem o número não dá para "
                'conferir se são de "{}", por isso essas contas não foram '
                'salvas. Se forem, <a href="{}?{}" class="alert-link">'
                "lance manualmente</a>.",
                nome,
                ", ".join(resultado.sem_numero),
                installation.name,
                manual_url,
                urlencode({"installation": installation.id}),
            )
        )

    if resultado.outra_modalidade:
        avisos.append(
            f"{nome}: contas não salvas porque, no momento, a ferramenta só "
            f"aceita a modalidade tarifária Verde: "
            f"{', '.join(resultado.outra_modalidade)}."
        )

    if resultado.mantidas:
        avisos.append(
            f"{nome}: contas mantidas porque foram editadas ou inseridas "
            f"manualmente: {', '.join(resultado.mantidas)}. Para usar os "
            f"valores do PDF, reprocesse este arquivo e escolha "
            f"\"Substituir pelos valores do PDF\"."
        )

    if resultado.repetidas:
        avisos.append(
            f"Mês repetido em mais de um arquivo: {'; '.join(resultado.repetidas)}."
        )

    if resultado.removidas:
        avisos.append(
            f"{nome}: contas removidas de \"{installation.name}\" porque "
            f"não passaram na conferência do número: {', '.join(resultado.removidas)}."
        )

    if resultado.antigas_mantidas:
        avisos.append(
            f"{nome}: contas que não passaram na conferência do número, "
            f"mas foram mantidas porque foram editadas manualmente: "
            f"{', '.join(resultado.antigas_mantidas)}."
        )


def processar_arquivo(input_file, substituir_editadas=False, meses_do_lote=None):
    """
    Extrai e grava as contas de um InputFile.
    Retorna (sucesso, mensagem, avisos).

    Contas editadas ou inseridas à mão não são trocadas pelo PDF, a menos
    que substituir_editadas seja True. meses_do_lote (dict compartilhado
    no processamento em lote) serve para avisar mês repetido entre arquivos.
    """
    installation = input_file.installation
    nome = input_file.original_name
    avisos = []

    try:
        contas = ler_contas(input_file)

        if contas is None:
            _salvar_status(input_file, "error")

            return False, f"{nome}: não foi possível extrair dados do arquivo.", avisos

        with transaction.atomic():
            cadastrados, bloqueados = cadastrar_numeros(input_file, contas, avisos)

            resultado = gravar_contas(
                input_file,
                contas,
                cadastrados,
                bloqueados,
                substituir_editadas,
                meses_do_lote,
            )

            remover_antigas(input_file, resultado, substituir_editadas)

            gravou = resultado.salvas or resultado.mantidas
            _salvar_status(input_file, "processed" if gravou else "error")

        montar_avisos(input_file, resultado, avisos)

        if not gravou:
            if resultado.puladas:
                mensagem = (
                    f"{nome}: nenhuma conta é de \"{installation.name}\". "
                    f"Contas encontradas: {', '.join(resultado.puladas)}."
                )
            else:
                mensagem = f"{nome}: nenhuma conta foi salva."

            return False, mensagem, avisos

        if resultado.puladas:
            avisos.append(
                f"{nome}: {len(resultado.puladas)} conta(s) de outra instalação "
                f"não foram salvas: {', '.join(resultado.puladas)}."
            )

        return True, "Conta processada com sucesso.", avisos

    except Exception as error:
        _salvar_status(input_file, "error")

        print(f"Erro ao processar {nome}: {error}")

        return False, f"{nome}: ocorreu um erro ao processar o arquivo.", avisos


def _salvar_status(input_file, status):
    input_file.status = status
    input_file.save(update_fields=["status", "updated_at"])
