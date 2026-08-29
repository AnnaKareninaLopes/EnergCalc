from django.db import models

class MathematicalModel(models.Model):

    name_model = models.CharField(max_length=100)
    version = models.CharField(max_length=20)

    penalty_factor = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    epsilon = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    excess = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name_model} - {self.version}"

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['name_model', 'version'],
                name='unique_mathematical_model')
        ]