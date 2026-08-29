import re

from django import forms

from .models import Company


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