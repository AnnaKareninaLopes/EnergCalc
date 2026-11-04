from django.shortcuts import render, redirect
from .forms import (
    CustomUserCreationForm,
    CustomPasswordChangeForm,
    UserProfileForm,
)
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required


def create_account(request):
    form = CustomUserCreationForm()

    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Conta criada com sucesso! Faça login para continuar.",
            )
            return redirect('accounts:login')

    return render(request, 'accounts/create_account.html', {'form': form})

@login_required
def user_profile(request):
    profile_form = UserProfileForm(
        instance=request.user,
        prefix="profile",
    )

    password_form = CustomPasswordChangeForm(
        user=request.user,
        prefix="password",
    )

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "update_profile":
            profile_form = UserProfileForm(
                request.POST,
                instance=request.user,
                prefix="profile",
            )

            if profile_form.is_valid():
                profile_form.save()

                messages.success(
                    request,
                    "Dados pessoais atualizados com sucesso.",
                )

                return redirect("accounts:user_profile")

        elif action == "change_password":
            password_form = CustomPasswordChangeForm(
                user=request.user,
                data=request.POST,
                prefix="password",
            )

            if password_form.is_valid():
                user = password_form.save()

                update_session_auth_hash(request, user)

                messages.success(
                    request,
                    "Senha alterada com sucesso.",
                )

                return redirect("accounts:user_profile")

    context = {
        "profile_form": profile_form,
        "password_form": password_form,
    }

    return render(
        request,
        "accounts/user_profile.html",
        context,
    )