from django import forms

from companies.models import Company
from energy.models import EnergyBill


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

    description = forms.CharField(
        label="Descrição",
        required=False,
        max_length=200,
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
        **kwargs,
    ):
        super().__init__(*args, **kwargs)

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

        if not company_id:
            return

        company = companies.filter(pk=company_id).first()

        if not company:
            return

        self.fields["energy_bills"].queryset = (
            EnergyBill.objects
            .filter(company=company)
            .select_related("company")
            .order_by("year", "month")
        )