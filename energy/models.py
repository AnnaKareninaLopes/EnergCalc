from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator
import os


def modalidade_e_verde(modalidade):
    """O modelo de otimização foi feito só para a modalidade Verde."""
    return "verde" in (modalidade or "").lower()


class InputFile(models.Model):
    installation = models.ForeignKey(
        'companies.Installation',
        on_delete=models.CASCADE,
        related_name='input_files'
    )

    original_file = models.FileField(
        upload_to='input_files/original/'
    )

    processed_file = models.FileField(
        upload_to='input_files/processed/',
        null=True,
        blank=True
    )

    original_name = models.CharField(
        max_length=200,
        blank=True,
    )

    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('processed', 'Processed'),
        ('error', 'Error'),
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.installation.company.name} - {self.original_name}'

    def save(self, *args, **kwargs):
        if self.original_file and not self.original_name:
            self.original_name = os.path.basename(self.original_file.name)
        super().save(*args, **kwargs)


class EnergyBill(models.Model):
    installation = models.ForeignKey(
        'companies.Installation',
        on_delete=models.CASCADE,
        related_name='energy_bills'
    )

    input_file = models.ForeignKey(
        InputFile,
        on_delete=models.SET_NULL, # Se o arquivo for apagado a conta não é apagada
        null=True,
        blank=True,
        related_name='energy_bills'
    )

    SOURCE_CHOICES = (
        ("pdf", "Extraído de PDF"),
        ("manual", "Inserido manualmente"),
    )

    source = models.CharField(
        max_length=20,
        choices=SOURCE_CHOICES,
        default="pdf",
    )

    manually_edited = models.BooleanField(
        default=False
    )

    month = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    year = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(2010)]
    )

    tariff_type = models.CharField(max_length=50)

    demand_with_icms_kw = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    demand_with_icms_unit_price = models.DecimalField(
        max_digits=15,
        decimal_places=9,
        null=True,
        blank=True
    )

    demand_without_icms_kw = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    demand_without_icms_unit_price = models.DecimalField(
        max_digits=15,
        decimal_places=9,
        null=True,
        blank=True
    )

    icms_tax_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    contracted_demand = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['installation', 'month', 'year'],
                name='unique_energy_bill_per_installation_month_year')
        ]

