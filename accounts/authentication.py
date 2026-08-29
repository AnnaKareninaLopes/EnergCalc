from django.contrib.auth.backends import ModelBackend

from .models import User


class EmailBackend(ModelBackend):
    def authenticate(
        self,
        request,
        username=None,
        password=None,
        **kwargs,
    ):
        email = kwargs.get("email") or username

        if not email or not password:
            return None

        user = User.objects.filter(
            email__iexact=email.strip()
        ).first()

        if user is None:
            return None

        if (
            user.check_password(password)
            and self.user_can_authenticate(user)
        ):
            return user

        return None