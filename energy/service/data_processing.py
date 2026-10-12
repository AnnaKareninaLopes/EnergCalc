from decimal import Decimal

MESES = {
    "JAN": 1,
    "FEV": 2,
    "MAR": 3,
    "ABR": 4,
    "MAI": 5,
    "JUN": 6,
    "JUL": 7,
    "AGO": 8,
    "SET": 9,
    "OUT": 10,
    "NOV": 11,
    "DEZ": 12,
}


def extrair_mes_ano(mes_conta):
    mes_texto, ano_texto = mes_conta.split("/")

    mes = MESES[mes_texto.upper()]
    ano = int(ano_texto)

    return mes, ano


def calcular_valor_sem_aliquota(valor_com_aliquota, aliquota):
    """Calcula o valor sem a alíquota de ICMS."""
    try:
        aliquota_decimal = float(
            aliquota.replace(",", ".")
        )

        valor_com_a = float(
            valor_com_aliquota.replace(",", ".")
        )

        valor_sem_a = (
            valor_com_a
            - (valor_com_a * aliquota_decimal / 100)
        )

        return valor_sem_a

    except (ValueError, ZeroDivisionError, AttributeError):
        return None


def organizar_por_pagina(dados_extraidos):
    """
    Agrupa os dados extraídos por página.

    Entrada:
    [
        (1, "mes_conta", "AGO/2025"),
        (1, "modalidade_tarifaria", "THS Verde A4"),
        ...
    ]

    Saída:
    [
        {
            "mes_conta": "AGO/2025",
            "modalidade_tarifaria": "THS Verde A4",
            ...
        }
    ]
    """

    paginas = {}

    for numero_pagina, chave, valor in dados_extraidos:

        if numero_pagina not in paginas:
            paginas[numero_pagina] = {}

        paginas[numero_pagina][chave] = valor

    return list(paginas.values())


def organiza_dados(pagina):
    dados = {}

    dados["mes_conta"] = pagina["mes_conta"]

    dados["numero_instalacao"] = pagina.get("numero_instalacao")

    dados["numero_unidade_consumidora"] = pagina.get(
        "numero_unidade_consumidora"
    )

    dados["modalidade_tarifaria"] = (
        pagina["modalidade_tarifaria"]
    )

    nome_demanda = pagina[
        "nome demanda_energia 1"
    ]

    if nome_demanda == "Demanda Ativa HFP s/ ICMS":

        dados["demanda_s_ICMS"] = (
            pagina["demanda_energia 1"]
        )

        dados["valor_demanda_s_ICMS"] = (
            pagina["valor demanda_energia 1"]
        )

        if pagina["nome demanda_energia 2"] == "Demanda Ativa HFP":

            dados["demanda_ICMS"] = (
                pagina["demanda_energia 2"]
            )

            dados["valor_demanda_ICMS"] = (
                pagina["valor demanda_energia 2"]
            )

            dados["aliq_icms"] = (
                pagina["aliquota_icms"]
            )

        else:

            dados["demanda_ICMS"] = "0"
            dados["valor_demanda_ICMS"] = "0"
            dados["aliq_icms"] = "0"

    elif nome_demanda == "Demanda Ativa HFP":

        valor_sem_ICMS = calcular_valor_sem_aliquota(
            pagina["valor demanda_energia 1"],
            pagina["aliquota_icms_1"],
        )

        dados["demanda_s_ICMS"] = "0"

        dados["valor_demanda_s_ICMS"] = (
            valor_sem_ICMS
        )

        dados["demanda_ICMS"] = (
            pagina["demanda_energia 1"]
        )

        dados["valor_demanda_ICMS"] = (
            pagina["valor demanda_energia 1"]
        )

        dados["aliq_icms"] = (
            pagina["aliquota_icms_1"]
        )

    dados["demanda_contratada"] = (
        pagina["valor_fora_ponta"]
    )

    return dados


def to_float(valor):
    """Converte string com vírgula ou número para float."""
    if isinstance(valor, str):
        return float(valor.replace(",", "."))

    return float(valor)


def dados_para_modelo(dados):
    quantidade_ICMS = []
    demanda_contratada = []
    preco_ICMS = []
    preco_s_ICMS = []

    for item in dados:

        quantidade_ICMS.append(
            int(item["demanda_ICMS"])
        )

        demanda_contratada.append(
            int(item["demanda_contratada"])
        )

        preco_ICMS.append(
            to_float(
                item["valor_demanda_ICMS"]
            )
        )

        preco_s_ICMS.append(
            to_float(
                item["valor_demanda_s_ICMS"]
            )
        )

    return (
        quantidade_ICMS,
        demanda_contratada,
        preco_ICMS,
        preco_s_ICMS,
    )


def processar_dados_extraidos(dados_extraidos):
    paginas = organizar_por_pagina(
        dados_extraidos
    )

    todos_dados = [
        organiza_dados(pagina)
        for pagina in paginas
    ]

    return todos_dados


def to_decimal(valor):
    """
    Converte string com vírgula ou valor numérico
    para Decimal.
    """
    if isinstance(valor, str):
        valor = valor.replace(",", ".")

    return Decimal(str(valor))


def dados_para_energy_bill(dados):
    """
    Converte os dados organizados para os campos
    esperados pelo model EnergyBill.
    """

    mes, ano = extrair_mes_ano(
        dados["mes_conta"]
    )

    return {
        "month": mes,
        "year": ano,

        "tariff_type": (
            dados["modalidade_tarifaria"]
        ),

        "demand_with_icms_kw": (
            to_decimal(
                dados["demanda_ICMS"]
            )
        ),

        "demand_with_icms_unit_price": (
            to_decimal(
                dados["valor_demanda_ICMS"]
            )
        ),

        "demand_without_icms_kw": (
            to_decimal(
                dados["demanda_s_ICMS"]
            )
        ),

        "demand_without_icms_unit_price": (
            to_decimal(
                dados["valor_demanda_s_ICMS"]
            )
        ),

        "icms_tax_rate": (
            to_decimal(
                dados["aliq_icms"]
            )
        ),

        "contracted_demand": (
            to_decimal(
                dados["demanda_contratada"]
            )
        ),
    }