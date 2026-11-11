from django.urls import path
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from django.urls import reverse_lazy

from .forms import CustomPasswordResetForm, CustomSetPasswordForm, LoginForm
from . import views

app_name = "accounts"

urlpatterns = [
    path('login/',
         auth_views.LoginView.as_view(
             template_name="accounts/login.html",
             authentication_form=LoginForm
         ),
         name='login'),
    path('create_account/', views.create_account, name='create_account'),
    path('usuario/', views.user_profile, name='user_profile'),

    # "Esqueci minha senha": 4 telas, usando as views prontas do Django.
    # 1. Esqueci minha senha (informa o e-mail)
    path('senha/esqueci/',
         auth_views.PasswordResetView.as_view(
             template_name="accounts/forgot_password.html",
             form_class=CustomPasswordResetForm,
             email_template_name="accounts/emails/password_reset_email.txt",
             subject_template_name="accounts/emails/password_reset_subject.txt",
             success_url=reverse_lazy('accounts:password_reset_done'),
         ),
         name='password_reset'),
    # 2. E-mail enviado
    path('senha/email-enviado/',
         auth_views.PasswordResetDoneView.as_view(
             template_name="accounts/password_reset_done.html",
         ),
         name='password_reset_done'),
    # 3. Definir nova senha (link do e-mail)
    path('senha/nova/<uidb64>/<token>/',
         auth_views.PasswordResetConfirmView.as_view(
             template_name="accounts/password_reset_confirm.html",
             form_class=CustomSetPasswordForm,
             success_url=reverse_lazy('accounts:password_reset_complete'),
         ),
         name='password_reset_confirm'),
    # 4. Senha alterada
    path('senha/alterada/',
         auth_views.PasswordResetCompleteView.as_view(
             template_name="accounts/password_reset_complete.html",
         ),
         name='password_reset_complete'),

] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)