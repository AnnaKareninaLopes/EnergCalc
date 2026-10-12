from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models


class Company(models.Model):

    STATE_CHOICES = [
        ("AC", "Acre"),
        ("AL", "Alagoas"),
        ("AP", "Amapá"),
        ("AM", "Amazonas"),
        ("BA", "Bahia"),
        ("CE", "Ceará"),
        ("DF", "Distrito Federal"),
        ("ES", "Espírito Santo"),
        ("GO", "Goiás"),
        ("MA", "Maranhão"),
        ("MT", "Mato Grosso"),
        ("MS", "Mato Grosso do Sul"),
        ("MG", "Minas Gerais"),
        ("PA", "Pará"),
        ("PB", "Paraíba"),
        ("PR", "Paraná"),
        ("PE", "Pernambuco"),
        ("PI", "Piauí"),
        ("RJ", "Rio de Janeiro"),
        ("RN", "Rio Grande do Norte"),
        ("RS", "Rio Grande do Sul"),
        ("RO", "Rondônia"),
        ("RR", "Roraima"),
        ("SC", "Santa Catarina"),
        ("SP", "São Paulo"),
        ("SE", "Sergipe"),
        ("TO", "Tocantins"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="companies",
    )

    name = models.CharField(
        max_length=200,
        verbose_name="Nome da empresa",
    )

    zipcode = models.CharField(
        max_length=8,
        validators=[
            RegexValidator(
                regex=r"^\d{8}$",
                message="O CEP deve conter exatamente 8 dígitos.",
            )
        ],
        verbose_name="CEP",
    )

    street = models.CharField(
        max_length=200,
        verbose_name="Logradouro",
    )

    number = models.CharField(
        max_length=30,
        verbose_name="Número",
    )

    complement = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="Complemento",
    )

    neighborhood = models.CharField(
        max_length=100,
        verbose_name="Bairro",
    )

    city = models.CharField(
        max_length=200,
        verbose_name="Cidade",
    )

    state = models.CharField(
        max_length=2,
        choices=STATE_CHOICES,
        verbose_name="Estado",
    )

    country = models.CharField(
        max_length=100,
        default="Brasil",
        verbose_name="País",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Criado em",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Atualizado em",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="Ativa",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"

    def __str__(self):
        return f"{self.name} - {self.city}/{self.state}"


class Installation(models.Model):

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="installations",
    )

    name = models.CharField(
        max_length=200,
        verbose_name="Nome da instalação",
    )

    installation_number = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="Número da instalação",
    )

    # Contas no layout novo (a partir de 2026) trazem só este número.
    consumer_unit_number = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="Número da unidade consumidora",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="Ativa",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Criada em",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Atualizada em",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Instalação"
        verbose_name_plural = "Instalações"
        constraints = [
            models.UniqueConstraint(
                fields=["company", "name"],
                name="unique_installation_name_per_company",
            )
        ]

    def __str__(self):
        return f"{self.name} - {self.company.name}"