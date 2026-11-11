import re

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
    UserCreationForm,
)

from .models import User
from .utils import generate_username

class LoginForm(AuthenticationForm):
    username = forms.EmailField(widget=forms.EmailInput(attrs={
        'placeholder': 'Entre com seu e-mail',
        'class': 'form-control py-2',
    }))

    password = forms.CharField(widget=forms.PasswordInput(attrs={
        'placeholder': 'Senha',
        'class': 'form-control py-2',
    }))

class CustomUserCreationForm(UserCreationForm):

    first_name = forms.CharField(required=True)
    last_name = forms.CharField(required=True)

    class Meta:
        model = User
        fields = ('email', 'first_name', 'last_name', 'phone', 'job_title', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["first_name"].required = True
        self.fields["last_name"].required = True

        self.fields["first_name"].error_messages["required"] = (
            "Informe o nome."
        )
        self.fields["last_name"].error_messages["required"] = (
            "Informe o sobrenome."
        )

        placeholders = {
            'email': 'E-mail',
            'first_name': 'Nome',
            'last_name': 'Sobrenome',
            'phone': 'Telefone (opcional)',
            'job_title': 'Cargo (opcional)',
            'password1': 'Senha',
            'password2': 'Confirme a senha',
        }

        for field_name, field in self.fields.items():
            field.widget.attrs.update({
                'class': 'form-control py-2',
                'placeholder': placeholders.get(field_name, ''),
            })

        self.fields["phone"].widget.attrs.update({
            "inputmode": "numeric",
            "autocomplete": "tel",
            "maxlength": "15",
        })

    def save(self, commit=True):
        user = super().save(commit=False)

        user.email = self.cleaned_data['email']

        user.username = generate_username(
            user.first_name,
            user.last_name,
        )

        if commit:
            user.save()

        return user

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Já existe uma conta com esse e-mail."
            )

        return email

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").strip()

        if not phone:
            return ""

        digits = re.sub(r"\D", "", phone)

        if len(digits) not in (10, 11):
            raise forms.ValidationError(
                "Informe um telefone com DDD."
            )

        if len(digits) == 11:
            return (
                f"({digits[:2]}) "
                f"{digits[2:7]}-"
                f"{digits[7:]}"
            )

        return (
            f"({digits[:2]}) "
            f"{digits[2:6]}-"
            f"{digits[6:]}"
        )

class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            "first_name",
            "last_name",
            "email",
            "phone",
            "job_title",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["first_name"].required = True
        self.fields["last_name"].required = True

        placeholders = {
            "first_name": "Nome",
            "last_name": "Sobrenome",
            "email": "E-mail",
            "phone": "Telefone",
            "job_title": "Cargo",
        }

        for field_name, field in self.fields.items():
            field.widget.attrs.update({
                "class": "form-control py-2",
                "placeholder": placeholders.get(field_name, ""),
            })

        self.fields["phone"].widget.attrs.update({
            "inputmode": "numeric",
            "autocomplete": "tel",
            "maxlength": "15",
        })

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        email_exists = User.objects.filter(
            email__iexact=email
        ).exclude(
            pk=self.instance.pk
        ).exists()

        if email_exists:
            raise forms.ValidationError(
                "Já existe uma conta com esse e-mail."
            )

        return email

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").strip()

        if not phone:
            return ""

        digits = re.sub(r"\D", "", phone)

        if len(digits) not in (10, 11):
            raise forms.ValidationError(
                "Informe um telefone com DDD."
            )

        if len(digits) == 11:
            return (
                f"({digits[:2]}) "
                f"{digits[2:7]}-"
                f"{digits[7:]}"
            )

        return (
            f"({digits[:2]}) "
            f"{digits[2:6]}-"
            f"{digits[6:]}"
        )

class CustomPasswordChangeForm(PasswordChangeForm):
    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)

        placeholders = {
            "old_password": "Senha atual",
            "new_password1": "Nova senha",
            "new_password2": "Confirme a nova senha",
        }

        for field_name, field in self.fields.items():
            field.widget.attrs.update({
                "class": "form-control py-2",
                "placeholder": placeholders.get(field_name, ""),
            })

class CustomPasswordResetForm(PasswordResetForm):
    """Tela "Esqueci minha senha": só o campo de e-mail, no estilo do sistema."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["email"].widget.attrs.update({
            "class": "form-control py-2",
            "placeholder": "Entre com seu e-mail",
        })


class CustomSetPasswordForm(SetPasswordForm):
    """Tela "Definir nova senha" (aberta pelo link do e-mail)."""

    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)

        placeholders = {
            "new_password1": "Nova senha",
            "new_password2": "Confirme a nova senha",
        }

        for field_name, field in self.fields.items():
            field.widget.attrs.update({
                "class": "form-control py-2",
                "placeholder": placeholders.get(field_name, ""),
            })
