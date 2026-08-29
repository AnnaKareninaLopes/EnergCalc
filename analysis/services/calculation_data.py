def build_model_data(energy_bills):
    quantities_with_icms = []
    contracted_demands = []
    prices_with_icms = []
    prices_without_icms = []

    for bill in energy_bills:
        missing_fields = []

        if bill.demand_with_icms_kw is None:
            missing_fields.append("demanda com ICMS")

        if bill.contracted_demand is None:
            missing_fields.append("demanda contratada")

        if bill.demand_with_icms_unit_price is None:
            missing_fields.append("preço com ICMS")

        if bill.demand_without_icms_unit_price is None:
            missing_fields.append("preço sem ICMS")

        if missing_fields:
            period = f"{bill.month:02d}/{bill.year}"

            raise ValueError(
                f"A conta de {period} não possui: "
                f"{', '.join(missing_fields)}."
            )

        quantities_with_icms.append(
            bill.demand_with_icms_kw
        )

        contracted_demands.append(
            bill.contracted_demand
        )

        prices_with_icms.append(
            float(bill.demand_with_icms_unit_price)
        )

        prices_without_icms.append(
            float(bill.demand_without_icms_unit_price)
        )

    return (
        quantities_with_icms,
        contracted_demands,
        prices_with_icms,
        prices_without_icms,
    )