from django.db import models

class Results(models.Model):
    installation = models.ForeignKey(
        'companies.Installation',
        on_delete=models.CASCADE,
        related_name='results'
    )

    mathematical_model = models.ForeignKey(
        'core.MathematicalModel',
        on_delete=models.PROTECT,
        related_name='results'
    )

    optimal_demand = models.PositiveIntegerField()

    optimal_total_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    actual_total_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    optimal_penalty_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    actual_penalty_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    absolute_economy = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    relative_economy = models.DecimalField(
        max_digits=6,
        decimal_places=2
    )

    description = models.CharField(
        max_length=200,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class ResultPerPeriod(models.Model):
    energy_bill = models.ForeignKey(
        "energy.EnergyBill",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="results_per_period",
    )

    results = models.ForeignKey(
        "analysis.Results",
        on_delete=models.CASCADE,
        related_name="result_per_period",
    )

    period = models.PositiveIntegerField()

    bill_month = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    bill_year = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    measured_demand = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    contracted_demand = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    price_with_icms = models.DecimalField(
        max_digits=15,
        decimal_places=9,
        null=True,
        blank=True,
    )

    price_without_icms = models.DecimalField(
        max_digits=15,
        decimal_places=9,
        null=True,
        blank=True,
    )

    source = models.CharField(
        max_length=20,
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return (
            f"{self.results.installation.name} "
            f"- período {self.period}"
        )

    @property
    def month_used(self):
        if self.bill_month is not None:
            return self.bill_month

        if self.energy_bill:
            return self.energy_bill.month

        return None

    @property
    def year_used(self):
        if self.bill_year is not None:
            return self.bill_year

        if self.energy_bill:
            return self.energy_bill.year

        return None

    @property
    def measured_demand_used(self):
        if self.measured_demand is not None:
            return self.measured_demand

        if self.energy_bill:
            return self.energy_bill.demand_with_icms_kw

        return None

    @property
    def contracted_demand_used(self):
        if self.contracted_demand is not None:
            return self.contracted_demand

        if self.energy_bill:
            return self.energy_bill.contracted_demand

        return None

    @property
    def source_used(self):
        if self.source:
            return self.source

        if self.energy_bill:
            return self.energy_bill.source

        return None