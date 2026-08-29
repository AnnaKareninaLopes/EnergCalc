from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        'username',
        'first_name',
        'last_name',
        'email',
        'phone',
        'job_title',
        'is_staff',
        'is_active'
    )

    fieldsets = UserAdmin.fieldsets + (
        (
            "Informações adicionais",
            {
                "fields": (
                    'phone',
                    'job_title'
                )
            },
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Informações pessoais",
            {
                "fields": (
                    'first_name',
                    'last_name',
                    'email',
                    'phone',
                    'job_title'
                )
            },
        ),
    )