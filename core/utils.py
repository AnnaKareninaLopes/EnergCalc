from django.utils.http import url_has_allowed_host_and_scheme


def get_safe_next_url(request, default):
    """
    Lê ?next=... (GET ou POST) e devolve ele se for uma URL local válida,
    senão devolve default. Usado pra "Voltar"/redirects sempre
    retornarem pra página que chamou, em vez de um destino fixo.
    """
    next_url = request.POST.get("next") or request.GET.get("next")

    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url

    return default


# Número da unidade consumidora no layout novo das contas CEMIG,
# com o dígito verificador: 0.000.000.000-00
UNIDADE_CONSUMIDORA_REGEX = r"\d\.\d{3}\.\d{3}\.\d{3}-\d{2}"

# Número da instalação no layout antigo: 10 dígitos.
INSTALACAO_REGEX = r"\d{10}"


def formatar_unidade_consumidora(digitos):
    """'701339401860' -> '7.013.394.018-60'"""
    return (
        f"{digitos[0]}.{digitos[1:4]}.{digitos[4:7]}."
        f"{digitos[7:10]}-{digitos[10:]}"
    )
