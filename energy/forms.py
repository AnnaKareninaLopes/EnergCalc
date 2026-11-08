from django import forms
from django.forms import modelformset_factory

from companies.models import Company, Installation
from .models import EnergyBill, modalidade_e_verde


class InstallationSelect(forms.Select):
    """
    Select de instalação com um data-company em cada <option>,
    usado pelo JS de filtro em cascata (empresa -> instalação).
    """

    company_map = {}

    def create_option(
        self, name, value, label, selected, index, subindex=None, attrs=None,
    ):
        option = super().create_option(
            name, value, label, selected, index, subindex, attrs,
        )

        company_id = self.company_map.get(str(value))

        if company_id:
            option["attrs"]["data-company"] = company_id

        return option


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault(
            "widget",
            MultipleFileInput(
                attrs={
                    "accept": "application/pdf,.pdf",
                    "class": "form-control",
                }
            ),
        )
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean

        if isinstance(data, (list, tuple)):
            result = [
                single_file_clean(file, initial)
                for file in data
            ]
        else:
            result = [single_file_clean(data, initial)]

        return result


class InputFileForm(forms.Form):
    company = forms.ModelChoiceField(
        label="Empresa",
        queryset=Company.objects.none(),
        required=True,
        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        ),
    )

    installation = forms.ModelChoiceField(
        label="Instalação",
        queryset=Installation.objects.none(),
        required=True,
        widget=InstallationSelect(
            attrs={
                "class": "form-select",
            }
        ),
    )

    original_files = MultipleFileField(
        label="Contas de energia",
        required=True,
        help_text="Selecione um ou mais arquivos PDF.",
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if user is not None:
            self.fields["company"].queryset = Company.objects.filter(
                owner=user,
                is_active=True,
            ).order_by("name")

            installations = Installation.objects.filter(
                company__owner=user,
                is_active=True,
                company__is_active=True,
            ).select_related("company").order_by("company__name", "name")

            self.fields["installation"].queryset = installations
            self.fields["installation"].widget.company_map = {
                str(installation.pk): installation.company_id
                for installation in installations
            }

    def clean(self):
        cleaned_data = super().clean()

        company = cleaned_data.get("company")
        installation = cleaned_data.get("installation")

        if company and installation and installation.company_id != company.id:
            self.add_error(
                "installation",
                "Selecione uma instalação pertencente à empresa escolhida.",
            )

        return cleaned_data

    def clean_original_files(self):
        files = self.cleaned_data["original_files"]

        for uploaded_file in files:
            if uploaded_file.content_type != "application/pdf":
                raise forms.ValidationError(
                    f'O arquivo "{uploaded_file.name}" não é um PDF válido.'
                )

            if uploaded_file.size > 10 * 1024 * 1024:
                raise forms.ValidationError(
                    f'O arquivo "{uploaded_file.name}" ultrapassa o limite de 10 MB.'
                )

        return files


class EnergyBillForm(forms.ModelForm):
    class Meta:
        model = EnergyBill
        fields = [
            "month",
            "year",
            "tariff_type",
            "demand_with_icms_kw",
            "demand_with_icms_unit_price",
            "demand_without_icms_kw",
            "demand_without_icms_unit_price",
            "icms_tax_rate",
            "contracted_demand",
        ]

        widgets = {
            "month": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": 1,
                    "max": 12,
                }
            ),
            "year": forms.NumberInput(
                attrs={
                    "class": "form-control",
                }
            ),
            "tariff_type": forms.TextInput(
                attrs={
                    "class": "form-control",
                }
            ),
            "demand_with_icms_kw": forms.NumberInput(
                attrs={
                    "class": "form-control",
                }
            ),
            "demand_with_icms_unit_price": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.000000001",
                }
            ),
            "demand_without_icms_kw": forms.NumberInput(
                attrs={
                    "class": "form-control",
                }
            ),
            "demand_without_icms_unit_price": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.000000001",
                }
            ),
            "icms_tax_rate": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.01",
                }
            ),
            "contracted_demand": forms.NumberInput(
                attrs={
                    "class": "form-control",
                }
            ),
        }

    # Valores usados no cálculo da demanda ótima: no model eles podem ficar
    # vazios (a conta é criada pelo PDF antes da revisão), mas no formulário
    # são obrigatórios para a conta não chegar incompleta ao Novo Cálculo.
    CAMPOS_DO_CALCULO = (
        "demand_with_icms_kw",
        "demand_with_icms_unit_price",
        "demand_without_icms_unit_price",
        "contracted_demand",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for campo in self.CAMPOS_DO_CALCULO:
            self.fields[campo].required = True
            self.fields[campo].error_messages["required"] = (
                "Informe este valor: ele é usado no cálculo."
            )

        for campo in ("demand_with_icms_unit_price", "demand_without_icms_unit_price"):
            valor = self.initial.get(campo)
            if valor is not None:
                self.initial[campo] = format(valor, "f")

    def clean_tariff_type(self):
        modalidade = self.cleaned_data["tariff_type"]

        if not modalidade_e_verde(modalidade):
            raise forms.ValidationError(
                "No momento, a ferramenta só aceita contas da modalidade "
                "tarifária Verde (ex.: THS Verde A4)."
            )

        return modalidade

    def _installation_for_unique_check(self, cleaned_data):
        # Na edição, a instalação vem da própria conta (não é campo do form),
        # então a restrição única do banco precisa ser conferida no clean.
        if self.instance.installation_id:
            return self.instance.installation

        return None

    def clean(self):
        cleaned_data = super().clean()

        month = cleaned_data.get("month")
        year = cleaned_data.get("year")
        installation = self._installation_for_unique_check(cleaned_data)

        if not installation or not month or not year:
            return cleaned_data

        if EnergyBill.objects.filter(
                installation=installation,
                month=month,
                year=year,
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                f"Já existe uma conta cadastrada para "
                f"{installation.name} no período "
                f"{month:02d}/{year}."
            )

        return cleaned_data


class EnergyBillReviewForm(EnergyBillForm):
    class Meta(EnergyBillForm.Meta):
        widgets = {
            **EnergyBillForm.Meta.widgets,
            "month": forms.HiddenInput(),
            "year": forms.HiddenInput(),
        }


EnergyBillFormSet = modelformset_factory(
    EnergyBill,
    form=EnergyBillReviewForm,
    extra=0,
)


class EnergyBillManualForm(EnergyBillForm):
    company = forms.ModelChoiceField(
        queryset=Company.objects.none(),
        label="Empresa",
        required=True,
        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        ),
    )

    installation = forms.ModelChoiceField(
        queryset=Installation.objects.none(),
        label="Instalação",
        required=True,
        widget=InstallationSelect(
            attrs={
                "class": "form-select",
            }
        ),
    )

    class Meta(EnergyBillForm.Meta):
        fields = [
            "installation",
            *EnergyBillForm.Meta.fields,
        ]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.order_fields(
            ["company", "installation"]
            + [
                name for name in self.fields
                if name not in ("company", "installation")
            ]
        )

        if user:
            self.fields["company"].queryset = Company.objects.filter(
                owner=user,
                is_active=True,
            ).order_by("name")

            installations = (
                Installation.objects
                .filter(
                    company__owner=user,
                    is_active=True,
                    company__is_active=True,
                )
                .select_related("company")
                .order_by("company__name", "name")
            )

            self.fields["installation"].queryset = installations
            self.fields["installation"].widget.company_map = {
                str(installation.pk): installation.company_id
                for installation in installations
            }

    def _installation_for_unique_check(self, cleaned_data):
        # Na conta manual, a instalação é escolhida no próprio formulário.
        return cleaned_data.get("installation")

    def clean(self):
        cleaned_data = super().clean()

        company = cleaned_data.get("company")
        installation = cleaned_data.get("installation")

        if company and installation and installation.company_id != company.id:
            self.add_error(
                "installation",
                "Selecione uma instalação pertencente à empresa escolhida.",
            )

        return cleaned_data

    def validate_constraints(self):
        pass


# ---------------------------------------------------------------------
# Inserir várias contas de uma vez (lançamento manual em tabela)
# ---------------------------------------------------------------------

MESES_POR_LOTE = 12

MESES_NOMES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]


def meses_do_lote(mes_inicial, ano_inicial, quantidade=MESES_POR_LOTE):
    """(10, 2024) -> [(10, 2024), (11, 2024), (12, 2024), (1, 2025), ...]"""
    meses = []

    for i in range(quantidade):
        indice = mes_inicial - 1 + i
        meses.append((indice % 12 + 1, ano_inicial + indice // 12))

    return meses


class EnergyBillBatchHeaderForm(forms.Form):
    """Dados digitados uma vez só, valendo para todas as linhas."""

    company = forms.ModelChoiceField(
        queryset=Company.objects.none(),
        label="Empresa",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    installation = forms.ModelChoiceField(
        queryset=Installation.objects.none(),
        label="Instalação",
        widget=InstallationSelect(attrs={"class": "form-select"}),
    )

    start_month = forms.TypedChoiceField(
        label="Mês inicial",
        choices=[(i, nome) for i, nome in enumerate(MESES_NOMES, start=1)],
        coerce=int,
        initial=1,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    start_year = forms.IntegerField(
        label="Ano inicial",
        min_value=2010,
        max_value=2100,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )

    tariff_type = forms.CharField(
        label="Modalidade tarifária",
        max_length=50,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Ex.: THS Verde A4"}
        ),
    )

    icms_tax_rate = forms.DecimalField(
        label="Alíquota ICMS (%)",
        required=False,
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
    )

    contracted_demand = forms.IntegerField(
        label="Demanda contratada (kW)",
        min_value=0,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if user is not None:
            self.fields["company"].queryset = Company.objects.filter(
                owner=user,
                is_active=True,
            ).order_by("name")

            installations = (
                Installation.objects
                .filter(
                    company__owner=user,
                    is_active=True,
                    company__is_active=True,
                )
                .select_related("company")
                .order_by("company__name", "name")
            )

            self.fields["installation"].queryset = installations
            self.fields["installation"].widget.company_map = {
                str(installation.pk): installation.company_id
                for installation in installations
            }

    def clean_tariff_type(self):
        modalidade = self.cleaned_data["tariff_type"]

        if not modalidade_e_verde(modalidade):
            raise forms.ValidationError(
                "No momento, a ferramenta só aceita contas da modalidade "
                "tarifária Verde (ex.: THS Verde A4)."
            )

        return modalidade

    def clean(self):
        cleaned_data = super().clean()

        company = cleaned_data.get("company")
        installation = cleaned_data.get("installation")

        if company and installation and installation.company_id != company.id:
            self.add_error(
                "installation",
                "Selecione uma instalação pertencente à empresa escolhida.",
            )

        return cleaned_data


class EnergyBillBatchRowForm(forms.Form):
    """
    Uma linha da tabela (um mês). Linha toda em branco é ignorada; linha
    com algum valor precisa ter os campos usados no cálculo. Alíquota e
    demanda contratada em branco usam o valor informado no topo.
    """

    demand_with_icms_kw = forms.IntegerField(
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )

    demand_with_icms_unit_price = forms.DecimalField(
        required=False,
        max_digits=15,
        decimal_places=9,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "step": "0.000000001"}
        ),
    )

    demand_without_icms_kw = forms.IntegerField(
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )

    demand_without_icms_unit_price = forms.DecimalField(
        required=False,
        max_digits=15,
        decimal_places=9,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "step": "0.000000001"}
        ),
    )

    icms_tax_rate = forms.DecimalField(
        required=False,
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "step": "0.01",
                "placeholder": "do topo",
            }
        ),
    )

    contracted_demand = forms.IntegerField(
        required=False,
        min_value=0,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "placeholder": "do topo"}
        ),
    )

    OBRIGATORIOS = (
        "demand_with_icms_kw",
        "demand_with_icms_unit_price",
        "demand_without_icms_unit_price",
    )

    def clean(self):
        cleaned_data = super().clean()

        # só chega aqui se a linha tiver algum valor (linha em branco é
        # pulada pelo formset, por causa do empty_permitted)
        for campo in self.OBRIGATORIOS:
            if cleaned_data.get(campo) is None and campo not in self.errors:
                self.add_error(campo, "Informe este valor.")

        return cleaned_data


EnergyBillBatchRowFormSet = forms.formset_factory(
    EnergyBillBatchRowForm,
    extra=MESES_POR_LOTE,
    min_num=0,
    max_num=MESES_POR_LOTE,
    validate_max=True,
)