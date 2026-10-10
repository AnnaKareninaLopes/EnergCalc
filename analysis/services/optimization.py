import pulp as pl
from pulp import lpSum


def period_cost(
    contracted_demand,
    measured_demand,
    price_with_icms,
    price_without_icms,
    penalty_factor,
    penalty_tolerance,
):
    unused_demand = max(0, contracted_demand - measured_demand)
    excess_demand = max(0, measured_demand - contracted_demand)

    has_penalty = (
        measured_demand
        > (1 + penalty_tolerance) * contracted_demand
    )

    penalty_cost = (
        penalty_factor * price_with_icms * excess_demand
        if has_penalty
        else 0
    )

    total_cost = (
        price_with_icms * measured_demand
        + price_without_icms * unused_demand
        + penalty_cost
    )

    return {
        "used_demand": min(measured_demand, contracted_demand),
        "unused_demand": unused_demand,
        "tolerated_excess": 0 if has_penalty else excess_demand,
        "penalized_excess": excess_demand if has_penalty else 0,
        "penalty_cost": penalty_cost,
        "total_cost": total_cost,
    }


def calculate_optimal_demand(
    quantities_with_icms,
    contracted_demands,
    prices_with_icms,
    prices_without_icms,
    penalty_factor,
    penalty_tolerance,
):
    number_of_periods = len(quantities_with_icms)

    if number_of_periods == 0:
        raise ValueError(
            "Selecione pelo menos uma conta para realizar o cálculo."
        )

    vector_sizes = {
        len(quantities_with_icms),
        len(contracted_demands),
        len(prices_with_icms),
        len(prices_without_icms),
    }

    if len(vector_sizes) != 1:
        raise ValueError(
            "Os vetores do modelo possuem tamanhos diferentes."
        )

    penalty_factor = float(penalty_factor)
    penalty_tolerance = float(penalty_tolerance)
    big_m = 1e5

    model = pl.LpProblem(
        "Demanda_Contratada_MILP",
        pl.LpMinimize,
    )

    optimal_demand = pl.LpVariable(
        "C",
        cat="Integer",
        lowBound=0,
    )

    penalty_activated = pl.LpVariable.dicts(
        "e",
        range(number_of_periods),
        cat="Binary",
    )

    penalty_excess = pl.LpVariable.dicts(
        "m",
        range(number_of_periods),
        lowBound=0,
    )

    unused_demand = pl.LpVariable.dicts(
        "d_s",
        range(number_of_periods),
        cat="Integer",
        lowBound=0,
    )

    model += lpSum(
        (
            prices_without_icms[t] * unused_demand[t]
            + prices_with_icms[t] * quantities_with_icms[t]
            + penalty_factor
            * prices_with_icms[t]
            * penalty_excess[t]
        )
        for t in range(number_of_periods)
    )

    for t in range(number_of_periods):
        model += (
            quantities_with_icms[t]
            - (1 + penalty_tolerance) * optimal_demand
            <= big_m * penalty_activated[t]
        )

        model += (
            big_m * (1 - penalty_activated[t])
            + penalty_excess[t]
            >= quantities_with_icms[t] - optimal_demand
        )

        model += (
            unused_demand[t]
            >= optimal_demand - quantities_with_icms[t]
        )

    model.solve(
        pl.PULP_CBC_CMD(msg=False)
    )

    status = pl.LpStatus[model.status]

    if status != "Optimal":
        raise RuntimeError(
            f"O modelo não encontrou uma solução ótima. "
            f"Status: {status}."
        )

    optimal_demand_value = int(
        round(pl.value(optimal_demand))
    )

    optimal_total_cost = float(
        pl.value(model.objective)
    )

    optimal_penalty_cost = sum(
        penalty_factor
        * prices_with_icms[t]
        * max(0, pl.value(penalty_excess[t]))
        for t in range(number_of_periods)
    )

    actual_total_cost = 0
    actual_penalty_cost = 0

    for t in range(number_of_periods):
        cost = period_cost(
            contracted_demands[t],
            quantities_with_icms[t],
            prices_with_icms[t],
            prices_without_icms[t],
            penalty_factor,
            penalty_tolerance,
        )

        actual_total_cost += cost["total_cost"]
        actual_penalty_cost += cost["penalty_cost"]

    absolute_economy = (
        actual_total_cost - optimal_total_cost
    )

    relative_economy = (
        100 * absolute_economy / actual_total_cost
        if actual_total_cost > 0
        else 0
    )

    return {
        "optimal_demand": optimal_demand_value,
        "optimal_total_cost": optimal_total_cost,
        "actual_total_cost": actual_total_cost,
        "optimal_penalty_cost": optimal_penalty_cost,
        "actual_penalty_cost": actual_penalty_cost,
        "absolute_economy": absolute_economy,
        "relative_economy": relative_economy,
    }