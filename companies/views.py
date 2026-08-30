from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.utils import get_safe_next_url

from .forms import (
    CompanyForm,
    InstallationForm,
    InstallationFormSet,
)
from .models import Company, Installation


@login_required
def company_list(request):
    companies = Company.objects.filter(
        owner=request.user
    )

    return render(
        request,
        "companies/company_list.html",
        {
            "companies": companies,
        },
    )


@login_required
def create_company(request):
    next_url = get_safe_next_url(
        request,
        reverse("companies:company_list"),
    )

    if request.method == "POST":
        form = CompanyForm(request.POST)
        formset = InstallationFormSet(
            request.POST,
            prefix="installations",
        )

        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                company = form.save(commit=False)
                company.owner = request.user
                company.save()

                formset.instance = company
                formset.save()

                if not company.installations.exists():
                    Installation.objects.create(
                        company=company,
                        name=company.name,
                    )

            messages.success(
                request,
                "Empresa cadastrada com sucesso.",
            )

            return redirect(next_url)

    else:
        form = CompanyForm()
        formset = InstallationFormSet(prefix="installations")

    return render(
        request,
        "companies/company_form.html",
        {
            "form": form,
            "formset": formset,
            "is_editing": False,
            "next_url": next_url,
        },
    )


@login_required
@require_POST
def company_toggle_status(request, company_id):
    company = get_object_or_404(
        Company,
        id=company_id,
        owner=request.user,
    )

    company.is_active = not company.is_active
    company.save(update_fields=["is_active"])

    if company.is_active:
        messages.success(
            request,
            f'A empresa "{company.name}" foi ativada.',
        )
    else:
        messages.success(
            request,
            f'A empresa "{company.name}" foi inativada.',
        )

    return redirect("companies:company_list")

@login_required
def company_detail(request, company_id):
    company = get_object_or_404(
        Company,
        id=company_id,
        owner=request.user,
    )

    return render(
        request,
        "companies/company_detail.html",
        {
            "company": company,
        },
    )

@login_required
def company_update(request, company_id):
    company = get_object_or_404(
        Company,
        id=company_id,
        owner=request.user,
    )

    next_url = get_safe_next_url(
        request,
        reverse(
            "companies:company_detail",
            kwargs={"company_id": company.id},
        ),
    )

    if request.method == "POST":
        form = CompanyForm(
            request.POST,
            instance=company,
        )

        formset = InstallationFormSet(
            request.POST,
            instance=company,
            prefix="installations",
        )

        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                company = form.save(commit=False)

                # Garante que o proprietário não seja alterado.
                company.owner = request.user
                company.save()

                formset.save()

            messages.success(
                request,
                "Empresa atualizada com sucesso.",
            )

            return redirect(next_url)

    else:
        form = CompanyForm(instance=company)
        formset = InstallationFormSet(
            instance=company,
            prefix="installations",
        )

    return render(
        request,
        "companies/company_form.html",
        {
            "next_url": next_url,
            "form": form,
            "formset": formset,
            "company": company,
            "is_editing": True,
        },
    )


@login_required
@require_POST
def company_toggle_status(request, company_id):
    company = get_object_or_404(
        Company,
        id=company_id,
        owner=request.user,
    )

    company.is_active = not company.is_active
    company.save()

    if company.is_active:
        messages.success(
            request,
            f'A empresa "{company.name}" foi ativada com sucesso.',
        )
    else:
        messages.warning(
            request,
            f'A empresa "{company.name}" foi inativada com sucesso.',
        )

    redirect_to = request.POST.get("next")

    if redirect_to == "detail":
        return redirect(
            "companies:company_detail",
            company_id=company.id,
        )

    return redirect("companies:company_list")


@login_required
def installation_list(request, company_id):
    company = get_object_or_404(
        Company,
        id=company_id,
        owner=request.user,
    )

    installations = company.installations.all()

    back_url = get_safe_next_url(
        request,
        reverse(
            "companies:company_detail",
            kwargs={"company_id": company.id},
        ),
    )

    return render(
        request,
        "companies/installation_list.html",
        {
            "company": company,
            "installations": installations,
            "back_url": back_url,
        },
    )


@login_required
def installation_create(request, company_id):
    company = get_object_or_404(
        Company,
        id=company_id,
        owner=request.user,
    )

    default_next = reverse(
        "companies:installation_list",
        kwargs={"company_id": company.id},
    )

    next_url = get_safe_next_url(request, default_next)

    if request.method == "POST":
        form = InstallationForm(
            request.POST,
            company=company,
        )

        if form.is_valid():
            installation = form.save(commit=False)
            installation.company = company
            installation.save()

            messages.success(
                request,
                "Instalação cadastrada com sucesso.",
            )

            return redirect(next_url)

    else:
        form = InstallationForm(company=company)

    return render(
        request,
        "companies/installation_form.html",
        {
            "form": form,
            "company": company,
            "is_editing": False,
            "next_url": next_url,
        },
    )


@login_required
def installation_update(request, installation_id):
    installation = get_object_or_404(
        Installation,
        id=installation_id,
        company__owner=request.user,
    )

    company = installation.company

    default_next = reverse(
        "companies:installation_list",
        kwargs={"company_id": company.id},
    )

    next_url = get_safe_next_url(request, default_next)

    if request.method == "POST":
        form = InstallationForm(
            request.POST,
            instance=installation,
            company=company,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Instalação atualizada com sucesso.",
            )

            return redirect(next_url)

    else:
        form = InstallationForm(
            instance=installation,
            company=company,
        )

    return render(
        request,
        "companies/installation_form.html",
        {
            "form": form,
            "company": company,
            "installation": installation,
            "is_editing": True,
            "next_url": next_url,
        },
    )


@login_required
@require_POST
def installation_toggle_status(request, installation_id):
    installation = get_object_or_404(
        Installation,
        id=installation_id,
        company__owner=request.user,
    )

    installation.is_active = not installation.is_active
    installation.save(update_fields=["is_active"])

    if installation.is_active:
        messages.success(
            request,
            f'A instalação "{installation.name}" foi ativada com sucesso.',
        )
    else:
        messages.warning(
            request,
            f'A instalação "{installation.name}" foi inativada com sucesso.',
        )

    default_next = reverse(
        "companies:installation_list",
        kwargs={"company_id": installation.company_id},
    )

    return redirect(get_safe_next_url(request, default_next))