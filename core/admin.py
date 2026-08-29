from django.contrib import admin
from .models import MathematicalModel

@admin.register(MathematicalModel)
class MathematicalModelAdmin(admin.ModelAdmin):
    list_display = (
        'name_model',
        'version',
        'penalty_factor',
        'epsilon',
        'excess',
        'created_at',
    )
