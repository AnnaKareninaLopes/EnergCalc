from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import (
    redirect,
    render,
    get_object_or_404,
)
from django.db import transaction
from django.db.models import Prefetch, Count, F, Max, Min

from decimal import Decimal, ROUND_HALF_UP

from .forms import CalculationForm
from .services.calculation_data import build_model_data
from .services.optimization import calculate_optimal_demand, period_cost
from .models import Results, ResultPerPeriod
from core.models import MathematicalModel


# Menor demanda contratada aceita no simulador (Grupo A).
# A CONFIRMAR: valor provisório até conferir a regra da distribuidora.
DEMANDA_MINIMA_GRUPO_A_KW = 30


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

    energy_bills_by_year = {}

    for checkbox, bill in zip(
        form["energy_bills"],
        form.fields["energy_bills"].queryset,
    ):
        energy_bills_by_year.setdefault(bill.year, []).append(checkbox)

    energy_bills_by_year = sorted(
        energy_bills_by_year.items(),
        reverse=True,
    )

    return render(
        request,
        "analysis/calculation_form.html",
        {
            "form": form,
            "energy_bills_available": energy_bills_available,
            "energy_bills_by_year": energy_bills_by_year,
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

    # Demanda contratada atual = a da última conta do período.
    # Mínima e máxima mostram se o contrato mudou no meio do período.
    contracted_values = [
        demand
        for demand in actual_contracted_demands
        if demand is not None
    ]

    current_contracted_demand = None
    min_contracted_demand = None
    max_contracted_demand = None
    demand_difference = None
    demand_difference_abs = None
    demand_difference_percent = None

    if contracted_values:
        current_contracted_demand = contracted_values[-1]
        min_contracted_demand = min(contracted_values)
        max_contracted_demand = max(contracted_values)

        demand_difference = (
            result.optimal_demand - current_contracted_demand
        )
        demand_difference_abs = abs(demand_difference)

        if current_contracted_demand > 0:
            demand_difference_percent = (
                100 * demand_difference_abs / current_contracted_demand
            )

    penalty_limit = float(
        result.optimal_demand
        * (1 + result.mathematical_model.epsilon)
    )

    penalty_limits = [
        penalty_limit
        for _ in result_periods
    ]

    penalty_factor = float(result.mathematical_model.penalty_factor)
    penalty_tolerance = float(result.mathematical_model.epsilon)

    actual_costs = []
    optimal_costs = []

    # Dados de cada mês para o simulador, que refaz a conta de
    # period_cost no navegador com a demanda escolhida no slider.
    simulation_periods = []

    for item in result_periods:
        measured = item.measured_demand_used or 0
        price_with_icms = float(item.price_with_icms or 0)
        price_without_icms = float(item.price_without_icms or 0)

        simulation_periods.append(
            {
                "measured_demand": measured,
                "price_with_icms": price_with_icms,
                "price_without_icms": price_without_icms,
            }
        )

        actual_costs.append(
            period_cost(
                item.contracted_demand_used or 0,
                measured,
                price_with_icms,
                price_without_icms,
                penalty_factor,
                penalty_tolerance,
            )
        )

        optimal_costs.append(
            period_cost(
                result.optimal_demand,
                measured,
                price_with_icms,
                price_without_icms,
                penalty_factor,
                penalty_tolerance,
            )
        )

    analyzed_period = (
        f"{chart_labels[0]} a {chart_labels[-1]}"
        if len(chart_labels) > 1
        else chart_labels[0] if chart_labels else "—"
    )

    return render(
        request,
        "analysis/result_detail.html",
        {
            "result": result,
            "analyzed_period": analyzed_period,
            "period_count": len(result_periods),
            "chart_labels": chart_labels,
            "measured_demands": measured_demands,
            "actual_contracted_demands": actual_contracted_demands,
            "optimal_demands": optimal_demands,
            "penalty_limits": penalty_limits,
            "actual_costs": actual_costs,
            "optimal_costs": optimal_costs,
            "current_contracted_demand": current_contracted_demand,
            "min_contracted_demand": min_contracted_demand,
            "max_contracted_demand": max_contracted_demand,
            "demand_difference": demand_difference,
            "demand_difference_abs": demand_difference_abs,
            "demand_difference_percent": demand_difference_percent,
            "simulation_periods": simulation_periods,
            "simulation_params": {
                "optimal_demand": result.optimal_demand,
                "penalty_factor": penalty_factor,
                "penalty_tolerance": penalty_tolerance,
                "minimum_demand": DEMANDA_MINIMA_GRUPO_A_KW,
            },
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
            ),
            # ano * 100 + mês (ex.: 202403) permite achar o primeiro
            # e o último mês com um único Min/Max
            first_period=Min(
                F("result_per_period__bill_year") * 100
                + F("result_per_period__bill_month")
            ),
            last_period=Max(
                F("result_per_period__bill_year") * 100
                + F("result_per_period__bill_month")
            ),
        )
        .order_by("-created_at")
    )

    def format_period(value):
        year, month = divmod(value, 100)
        return f"{month:02d}/{year}"

    for result in results:
        if result.first_period is None:
            result.analyzed_period = None
        elif result.first_period == result.last_period:
            result.analyzed_period = format_period(result.first_period)
        else:
            result.analyzed_period = (
                f"{format_period(result.first_period)} a "
                f"{format_period(result.last_period)}"
            )

    return render(
        request,
        "analysis/result_list.html",
        {
            "results": results,
        },
    )