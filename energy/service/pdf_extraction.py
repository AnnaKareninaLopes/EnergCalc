import pdfplumber


# Áreas de interesse no formato:
# (x0, y0, x1, y1)
AREAS = {
    "documento_auxiliar": (150, 17, 204, 31),

    "mes_conta": (285, 63, 355, 78),

    # Layout antigo: número da instalação (abaixo de "N.º DA INSTALAÇÃO").
    "numero_instalacao": (125, 148, 232, 164.5),

    # Layout novo (a partir de 2026): número da unidade consumidora
    # (abaixo de "N.º DA UNIDADE CONSUMIDORA"), ex.: 7.013.394.018-60.
    "numero_unidade_consumidora": (60, 148, 195, 164.5),

    "nome_modalidade_tarifaria": (
        300, 170, 380, 183
    ),

    "modalidade_tarifaria": (
        302, 183, 361, 193
    ),

    # Demanda de energia 1
    "nome demanda_energia 1": (
        25, 244, 118, 252
    ),

    "demanda_energia 1": (
        209, 244, 222, 252
    ),

    "valor demanda_energia 1": (
        237, 244, 279, 252
    ),

    # Demanda de energia 2
    "nome demanda_energia 2": (
        26, 252.5, 91.5, 261
    ),

    "demanda_energia 2": (
        209, 253, 222, 261
    ),

    "valor demanda_energia 2": (
        237, 253, 279, 261
    ),

    "aliquota_icms": (
        432, 253, 451, 261
    ),

    "aliquota_icms_1": (
        432, 244, 451, 252
    ),

    # Demanda fora ponta
    "demanda_fora_ponta": (
        242, 439, 314, 448
    ),

    "valor_fora_ponta": (
        520, 439, 534, 448
    ),
}


def extrair_texto_area(page, area):
    """
    Extrai o texto existente em uma região da página.
    """
    texto = page.within_bbox(area).extract_text()

    return texto.strip() if texto else None


def processar_pagina(page, num_pagina):
    """
    Processa uma página do PDF.

    A página somente é considerada válida quando contém
    a expressão DOCUMENTO AUXILIAR na região esperada.
    """
    dados_extraidos = []

    texto_referencia = extrair_texto_area(
        page,
        AREAS["documento_auxiliar"],
    )

    if (
        not texto_referencia
        or "DOCUMENTO AUXILIAR" not in texto_referencia
    ):
        return []

    for nome, area in AREAS.items():
        if nome == "documento_auxiliar":
            continue

        texto = extrair_texto_area(page, area)

        if texto:
            dados_extraidos.append(
                (num_pagina, nome, texto)
            )

    return dados_extraidos


def extrair_dados_pdf(caminho_pdf):
    """
    Percorre as páginas do PDF e retorna os dados extraídos.
    """
    tabela = []

    with pdfplumber.open(caminho_pdf) as pdf:
        for numero_pagina, page in enumerate(
            pdf.pages,
            start=1,
        ):
            dados_pagina = processar_pagina(
                page,
                numero_pagina,
            )

            tabela.extend(dados_pagina)

    return tabela