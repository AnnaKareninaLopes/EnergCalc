import re
import unicodedata

from .models import User

def generate_username(first_name: str, last_name: str) -> str:
    """
    Usa o primeiro nome e o último sobrenome.

    Exemplo:
    Anna Karenina + Lopes Silva -> anna_silva

    Se já existir:
    anna_lopes2
    anna_lopes3
    ...
    """

    def normalize(text: str) -> str:
        text = text or ""

        text = unicodedata.normalize("NFKD", text) # Remove acentos (Separa letra e acento)
        text = text.encode("ascii", "ignore").decode("ascii") # Elimina os acentos, converte pra ASCII (que não tem acentos), então eles são eliminados
        text = text.lower().strip() # Converte pra minúsculas / remove espaços no início e no final
        text = re.sub(r"[^a-z0-9]", "", text) # Remove tudo que não é letra ou número
        return text

    first_names = first_name.strip().split()
    last_names = last_name.strip().split()

    first_part = first_names[0] if first_names else ""
    last_part = last_names[-1] if last_names else ""

    first = normalize(first_part)
    last = normalize(last_part)

    parts = [part for part in (first, last) if part]
    base_username = "_".join(parts) or "usuario"

    username = base_username
    i = 2
    while User.objects.filter(username=username).exists():
        username = f"{base_username}{i}"
        i += 1
    return username