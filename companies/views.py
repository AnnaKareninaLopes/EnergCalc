from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from .forms import CompanyForm
from .models import Company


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
    if request.method == "POST":
        form = CompanyForm(request.POST)

        if form.is_valid():
            company = form.save(commit=False)
            company.owner = request.user
            company.save()

            messages.success(
                request,
                "Empresa cadastrada com sucesso.",
            )

            return redirect("companies:company_list")

    else:
        form = CompanyForm()

    return render(
        request,
        "companies/company_form.html",
        {
            "form": form,
            "is_editing": False,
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

    if request.method == "POST":
        form = CompanyForm(
            request.POST,
            instance=company,
        )

        if form.is_valid():
            company = form.save(commit=False)

            # Garante que o proprietário não seja alterado.
            company.owner = request.user
            company.save()

            messages.success(
                request,
                "Empresa atualizada com sucesso.",
            )

            return redirect(
                "companies:company_detail",
                company_id=company.id,
            )

    else:
        form = CompanyForm(instance=company)

    return render(
        request,
        "companies/company_form.html",
        {
            "form": form,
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