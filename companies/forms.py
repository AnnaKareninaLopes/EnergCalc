import re

from django import forms

from core.utils import (
    INSTALACAO_REGEX,
    UNIDADE_CONSUMIDORA_REGEX,
    formatar_unidade_consumidora,
)

from .models import Company, Installation


class ZipCodeField(forms.CharField):

    def to_python(self, value):
        value = super().to_python(value)

        if not value:
            return ""

        # Remove hífen, espaço e qualquer caracter não numérico.
        return re.sub(r"\D", "", value)

    def validate(self, value):
        super().validate(value)

        if value and len(value) != 8:
            raise forms.ValidationError(
                "Informe um CEP válido com 8 dígitos."
            )

    def prepare_value(self, value):
        """
        Recebe o CEP salvo no banco, como 35570000,
        e mostra no formulário como 35570-000.
        """
        if not value:
            return value

        digits = re.sub(r"\D", "", str(value))

        if len(digits) == 8:
            return f"{digits[:5]}-{digits[5:]}"

        return value


class CompanyForm(forms.ModelForm):

    zipcode = ZipCodeField(
        label="CEP",
        max_length=9,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "00000-000",
                "inputmode": "numeric",
                "autocomplete": "postal-code",
                "maxlength": "9",
            }
        ),
    )

    class Meta:
        model = Company

        fields = [
            "name",
            "zipcode",
            "street",
            "number",
            "complement",
            "neighborhood",
            "city",
            "state",
            "country",
        ]

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Nome da empresa",
                }
            ),
            "street": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Rua, avenida, praça...",
                    "autocomplete": "address-line1",
                }
            ),
            "number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Número",
                    "autocomplete": "address-line2",
                }
            ),
            "complement": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Sala, bloco, andar...",
                }
            ),
            "neighborhood": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Bairro",
                }
            ),
            "city": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Cidade",
                    "autocomplete": "address-level2",
                }
            ),
            "state": forms.Select(
                attrs={
                    "class": "form-select",
                    "autocomplete": "address-level1",
                }
            ),
            "country": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "autocomplete": "country-name",
                }
            ),
        }

    def clean_zipcode(self):
        zipcode = self.cleaned_data["zipcode"]

        if len(zipcode) != 8 or not zipcode.isdigit():
            raise forms.ValidationError(
                "Informe um CEP válido com 8 dígitos."
            )

        # Valor que será salvo no banco.
        return zipcode


class InstallationForm(forms.ModelForm):

    class Meta:
        model = Installation

        fields = [
            "name",
            "installation_number",
            "consumer_unit_number",
        ]

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ex.: Unidade industrial, Filial SP...",
                }
            ),
            "installation_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ex.: 0000000000 (conta antiga, opcional)",
                }
            ),
            "consumer_unit_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ex.: 0.000.000.000-00 (conta nova, opcional)",
                }
            ),
        }

    def __init__(self, *args, company=None, owner=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.company = company or getattr(
            self.instance, "company", None
        )

        self.owner = owner or getattr(self.company, "owner", None)

    def clean_name(self):
        name = self.cleaned_data["name"]

        if self.company and (
            Installation.objects
            .filter(company=self.company, name=name)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError(
                f'Já existe uma instalação chamada "{name}" '
                f"cadastrada para essa empresa."
            )

        return name

    def clean_installation_number(self):
        value = self.cleaned_data["installation_number"].strip()

        if not value:
            return ""

        digitos = re.sub(r"\s", "", value)

        if not re.fullmatch(INSTALACAO_REGEX, digitos):
            raise forms.ValidationError(
                "O número da instalação tem 10 dígitos, como está na "
                "conta (ex.: 0000000000)."
            )

        self._check_number_in_use("installation_number", digitos)

        return digitos

    def clean_consumer_unit_number(self):
        value = self.cleaned_data["consumer_unit_number"].strip()

        if not value:
            return ""

        digitos = re.sub(r"[\s.\-]", "", value)

        # aceita com ou sem pontos, mas precisa do dígito verificador
        if not (
            re.fullmatch(UNIDADE_CONSUMIDORA_REGEX, value)
            or re.fullmatch(r"\d{12}", digitos)
        ):
            raise forms.ValidationError(
                "Digite o número completo, como está na conta, com o "
                "dígito verificador (ex.: 0.000.000.000-00)."
            )

        formatado = formatar_unidade_consumidora(digitos)

        self._check_number_in_use("consumer_unit_number", formatado)

        return formatado

    def _check_number_in_use(self, field, value):
        if not self.owner:
            return

        other = (
            Installation.objects
            .filter(company__owner=self.owner, **{field: value})
            .exclude(pk=self.instance.pk)
            .select_related("company")
            .first()
        )

        if other:
            raise forms.ValidationError(
                f'Este número já está cadastrado na instalação '
                f'"{other.name}" (empresa {other.company.name}).'
            )


class BaseInstallationFormSet(forms.BaseInlineFormSet):

    # O próprio formset já recusa nomes repetidos (restrição única
    # company + name); aqui só trocamos a mensagem padrão do Django.
    def get_unique_error_message(self, unique_check):
        if "name" in unique_check:
            return "Não é possível repetir o nome da instalação."

        return super().get_unique_error_message(unique_check)

    def clean(self):
        super().clean()

        # mesmo número em duas linhas do mesmo formulário
        for field in ("installation_number", "consumer_unit_number"):
            vistos = set()

            for form in self.forms:
                if not hasattr(form, "cleaned_data"):
                    continue

                if form.cleaned_data.get("DELETE"):
                    continue

                value = form.cleaned_data.get(field)

                if not value:
                    continue

                if value in vistos:
                    form.add_error(
                        field,
                        "Não é possível repetir o número em duas instalações.",
                    )

                vistos.add(value)


InstallationFormSet = forms.inlineformset_factory(
    Company,
    Installation,
    form=InstallationForm,
    formset=BaseInstallationFormSet,
    extra=1,
    can_delete=True,
)