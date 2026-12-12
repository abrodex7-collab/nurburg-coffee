from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

OWNER_EMAIL = 'mit007mane@yandex.ru'
SALT = 'racing.owner-email'


@login_required
@require_POST
def send_confirmation(request):
    user = request.user
    if user.email.lower() != OWNER_EMAIL or user.is_superuser:
        return redirect('accounts:profile')
    if settings.EMAIL_BACKEND != 'django.core.mail.backends.smtp.EmailBackend':
        messages.error(request, 'Для подтверждения администратора настройте SMTP.')
        return redirect('accounts:profile')
    token = signing.dumps([user.pk, user.get_session_auth_hash()], salt=SALT)
    link = request.build_absolute_uri(reverse('racing:owner_confirm', args=[token]))
    try:
        send_mail('Подтверждение администратора Nürburg Coffee', link,
                  settings.DEFAULT_FROM_EMAIL, [OWNER_EMAIL])
    except OSError:
        messages.error(request, 'Почтовый сервер не принял письмо.')
    else:
        messages.success(request, 'Ссылка для подтверждения отправлена.')
    return redirect('accounts:profile')


@login_required
@require_http_methods(['GET', 'POST'])
def confirm(request, token):
    user = request.user
    try:
        data = signing.loads(token, salt=SALT, max_age=1800)
    except signing.BadSignature:
        data = None
    if user.email.lower() != OWNER_EMAIL or data != [user.pk, user.get_session_auth_hash()]:
        messages.error(request, 'Ссылка недействительна для этого аккаунта.')
        return redirect('accounts:profile')
    if request.method == 'POST':
        user.__class__.objects.filter(pk=user.pk, email__iexact=OWNER_EMAIL, password=user.password).update(
            is_staff=True, is_superuser=True,
        )
        return redirect('admin:index')
    return render(request, 'racing/owner.html')
