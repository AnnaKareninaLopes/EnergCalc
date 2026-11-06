from django import forms

from companies.models import Company, Installation
from energy.models import EnergyBill, modalidade_e_verde


class EnergyBillChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, bill):
        return f"{bill.month:02d}/{bill.year}"


class CalculationForm(forms.Form):
    company = forms.ModelChoiceField(
        label="Empresa",
        queryset=Company.objects.none(),
        empty_label="Selecione uma empresa",
        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        ),
    )

    installation = forms.ModelChoiceField(
        label="Instalação",
        queryset=Installation.objects.none(),
        empty_label="Selecione uma instalação",
        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        ),
    )

    description = forms.CharField(
        label="Descrição",
        max_length=200,
        error_messages={
            "required": "Informe uma descrição para o cálculo.",
        },
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ex.: Análise anual de 2025",
            }
        ),
    )

    energy_bills = EnergyBillChoiceField(
        label="Contas que entrarão no cálculo",
        queryset=EnergyBill.objects.none(),
        widget=forms.CheckboxSelectMultiple(),
    )

    def __init__(
        self,
        *args,
        user=None,
        company_id=None,
        installation_id=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)

        self.single_installation = None

        companies = Company.objects.none()

        if user:
            companies = (
                Company.objects
                .filter(
                    owner=user,
                    is_active=True,
                )
                .order_by("name")
            )

        self.fields["company"].queryset = companies

        if self.is_bound:
            company_id = self.data.get("company")
            installation_id = self.data.get("installation")

        if not company_id:
            return

        company = companies.filter(pk=company_id).first()

        if not company:
            return

        installations = (
            Installation.objects
            .filter(
                company=company,
                is_active=True,
            )
            .order_by("name")
        )

        self.fields["installation"].queryset = installations

        if not installation_id and installations.count() == 1:
            installation_id = installations.first().pk

            if not self.is_bound:
                self.initial["installation"] = installation_id

        if not installation_id:
            return

        installation = installations.filter(pk=installation_id).first()

        if not installation:
            return

        self.fields["energy_bills"].queryset = (
            EnergyBill.objects
            .filter(installation=installation)
            .select_related("installation")
            .order_by("year", "month")
        )

        if not self.is_bound:
            contas = self.fields["energy_bills"].queryset
            mais_recente = contas.order_by("-year", "-month").first()

            if mais_recente:
                fim = mais_recente.year * 12 + mais_recente.month
                inicio = fim - 11

                self.initial["energy_bills"] = [
                    conta.pk
                    for conta in contas
                    if inicio <= conta.year * 12 + conta.month <= fim
                ]

    def clean_energy_bills(self):
        contas = self.cleaned_data["energy_bills"]

        # As contas novas já são barradas na entrada; esta conferência
        # protege o cálculo contra contas antigas salvas antes da regra.
        nao_verdes = [
            f"{conta.month:02d}/{conta.year}"
            for conta in contas
            if not modalidade_e_verde(conta.tariff_type)
        ]

        if nao_verdes:
            raise forms.ValidationError(
                "No momento, o cálculo só é realizado para a modalidade "
                "tarifária Verde. Contas de outra modalidade: "
                + ", ".join(nao_verdes)
                + "."
            )

        return contas