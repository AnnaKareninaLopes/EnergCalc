from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import (
    redirect,
    render,
    get_object_or_404,
)
from django.db import transaction
from django.db.models import Prefetch, Count

from decimal import Decimal, ROUND_HALF_UP

from .forms import CalculationForm
from .services.calculation_data import build_model_data
from .services.optimization import calculate_optimal_demand
from .models import Results, ResultPerPeriod
from core.models import MathematicalModel


@login_required
def calculation_create(request):
    if request.method == "POST":
        form = CalculationForm(
            request.POST,
            user=request.user,
        )

        if form.is_valid():
            installation = form.cleaned_data["installation"]
            description = form.cleaned_data["description"]
            energy_bills = list(form.cleaned_data["energy_bills"])

            try:
                mathematical_model = MathematicalModel.objects.get(
                    name_model="Demanda Contratada Única",
                    version="1.0",
                )

                (
                    quantities_with_icms,
                    contracted_demands,
                    prices_with_icms,
                    prices_without_icms,
                ) = build_model_data(energy_bills)

                result = calculate_optimal_demand(
                    quantities_with_icms=quantities_with_icms,
                    contracted_demands=contracted_demands,
                    prices_with_icms=prices_with_icms,
                    prices_without_icms=prices_without_icms,
                    penalty_factor=mathematical_model.penalty_factor,
                    penalty_tolerance=mathematical_model.epsilon,
                )

            except MathematicalModel.DoesNotExist:
                form.add_error(
                    None,
                    (
                        "O modelo matemático Demanda Contratada Única "
                        "versão 1.0 não está cadastrado."
                    ),
                )

            except (ValueError, RuntimeError) as error:
                form.add_error(None, str(error))

            else:
                def decimal_with_two_places(value):
                    return Decimal(str(value)).quantize(
                        Decimal("0.01"),
                        rounding=ROUND_HALF_UP,
                    )

                with transaction.atomic():
                    saved_result = Results.objects.create(
                        installation=installation,
                        mathematical_model=mathematical_model,
                        optimal_demand=result["optimal_demand"],
                        optimal_total_cost=decimal_with_two_places(
                            result["optimal_total_cost"]
                        ),
                        actual_total_cost=decimal_with_two_places(
                            result["actual_total_cost"]
                        ),
                        optimal_penalty_cost=decimal_with_two_places(
                            result["optimal_penalty_cost"]
                        ),
                        actual_penalty_cost=decimal_with_two_places(
                            result["actual_penalty_cost"]
                        ),
                        absolute_economy=decimal_with_two_places(
                            result["absolute_economy"]
                        ),
                        relative_economy=decimal_with_two_places(
                            result["relative_economy"]
                        ),
                        description=description,
                    )

                    ResultPerPeriod.objects.bulk_create(
                        [
                            ResultPerPeriod(
                                energy_bill=bill,
                                results=saved_result,
                                period=period,

                                bill_month=bill.month,
                                bill_year=bill.year,

                                measured_demand=(
                                    bill.demand_with_icms_kw
                                ),

                                contracted_demand=(
                                    bill.contracted_demand
                                ),

                                price_with_icms=(
                                    bill.demand_with_icms_unit_price
                                ),

                                price_without_icms=(
                                    bill.demand_without_icms_unit_price
                                ),

                                source=bill.source,
                            )
                            for period, bill in enumerate(
                            energy_bills,
                            start=1,
                        )
                        ]
                    )

                print("\n=== RESULTADO DO MODELO ===")
                print("Instalação:", installation.name)
                print("Empresa:", installation.company.name)
                print("Descrição:", description or "Sem descrição")
                print("Modelo:", mathematical_model)
                print("Epsilon:", mathematical_model.epsilon)
                print(
                    "Fator de penalização:",
                    mathematical_model.penalty_factor,
                )
                print("Períodos analisados:", len(energy_bills))
                print("Demanda ótima:", result["optimal_demand"])

                print(
                    "Custo total ótimo:",
                    f'R$ {result["optimal_total_cost"]:.2f}',
                )

                print(
                    "Custo total real:",
                    f'R$ {result["actual_total_cost"]:.2f}',
                )

                print(
                    "Multa no cenário ótimo:",
                    f'R$ {result["optimal_penalty_cost"]:.2f}',
                )

                print(
                    "Multa no cenário real:",
                    f'R$ {result["actual_penalty_cost"]:.2f}',
                )

                print(
                    "Economia absoluta:",
                    f'R$ {result["absolute_economy"]:.2f}',
                )

                print(
                    "Economia relativa:",
                    f'{result["relative_economy"]:.2f}%',
                )

                print("===========================\n")

                messages.success(
                    request,
                    "O cálculo foi executado e salvo com sucesso.",
                )

                return redirect(
                    "analysis:result_detail",
                    pk=saved_result.pk,
                )

    else:
        company_id = request.GET.get("company")
        installation_id = request.GET.get("installation")

        form = CalculationForm(
            user=request.user,
            company_id=company_id,
            installation_id=installation_id,
            initial={
                "company": company_id,
                "installation": installation_id,
            },
        )

    energy_bills_available = (
        form.fields["energy_bills"]
        .queryset
        .exists()
    )

    return render(
        request,
        "analysis/calculation_form.html",
        {
            "form": form,
            "energy_bills_available": energy_bills_available,
        },
    )


@login_required
def result_detail(request, pk):
    periods = (
        ResultPerPeriod.objects
        .select_related("energy_bill")
        .order_by("period")
    )

    result = get_object_or_404(
        Results.objects
        .select_related(
            "installation__company",
            "mathematical_model",
        )
        .prefetch_related(
            Prefetch(
                "result_per_period",
                queryset=periods,
            )
        ),
        pk=pk,
        installation__company__owner=request.user,
    )

    result_periods = list(
        result.result_per_period.all()
    )

    chart_labels = [
        (
            f"{item.month_used:02d}/{item.year_used}"
            if item.month_used and item.year_used
            else f"Período {item.period}"
        )
        for item in result_periods
    ]

    measured_demands = [
        item.measured_demand_used
        for item in result_periods
    ]

    actual_contracted_demands = [
        item.contracted_demand_used
        for item in result_periods
    ]

    optimal_demands = [
        result.optimal_demand
        for _ in result_periods
    ]

    penalty_limit = float(
        result.optimal_demand
        * (1 + result.mathematical_model.epsilon)
    )

    penalty_limits = [
        penalty_limit
        for _ in result_periods
    ]

    return render(
        request,
        "analysis/result_detail.html",
        {
            "result": result,
            "chart_labels": chart_labels,
            "measured_demands": measured_demands,
            "actual_contracted_demands": actual_contracted_demands,
            "optimal_demands": optimal_demands,
            "penalty_limits": penalty_limits,
        },
    )


@login_required
def result_list(request):
    results = (
        Results.objects
        .filter(installation__company__owner=request.user)
        .select_related(
            "installation__company",
            "mathematical_model",
        )
        .annotate(
            period_count=Count(
                "result_per_period"
            )
        )
        .order_by("-created_at")
    )

    return render(
        request,
        "analysis/result_list.html",
        {
            "results": results,
        },
    )