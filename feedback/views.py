"""Учебные обработчики GET/POST и сообщения посетителей."""
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import FeedbackForm


@require_POST
def send_feedback(request):
    """ЛР5, п. 4.9: обработка POST, валидация, вывод в консоль, redirect на главную."""
    form = FeedbackForm(request.POST)
    if not form.is_valid():
        return render(request, 'contacts.html', {'feedback_form': form}, status=400)

    data = form.cleaned_data
    if settings.DEBUG:
        # Только для демонстрационного сервера! Не сохранять персональные данные в журналах production.
        print('[ЛР5] Новая обратная связь:', flush=True)
        print(f"  Имя: {data['name']}", flush=True)
        print(f"  Email: {data['email']}", flush=True)
        print(f"  Сообщение: {data['message']}", flush=True)
    messages.success(request, 'Спасибо! Ваше сообщение отправлено.')
    return redirect('shop:home')
