from django.urls import path
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static

from .forms import LoginForm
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

] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)