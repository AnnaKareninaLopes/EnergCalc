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
