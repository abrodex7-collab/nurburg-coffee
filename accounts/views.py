from django.db.models import Count, Exists, Min, OuterRef, Prefetch, Q, Subquery

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from racing.live import unconfirmed_laps
from django.views.decorators.cache import never_cache
from racing.models import Entry, SteamAccount

from .forms import LoginForm, ProfileForm, RegisterForm
from .models import User


def _mark_invalid_fields(form):
    """Визуально выделяем поля, не прошедшие валидацию."""
    for name in form.errors:
        if name in form.fields:
            widget = form.fields[name].widget
            classes = widget.attrs.get('class', '').split()
            if 'is-invalid' not in classes:
                classes.append('is-invalid')
            widget.attrs['class'] = ' '.join(classes)
            widget.attrs['aria-invalid'] = 'true'



def register(request):
    """Регистрация: создаёт пользователя с лицензией и сразу авторизует его."""
    if request.user.is_authenticated:
        return redirect('shop:home')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('shop:home')
        _mark_invalid_fields(form)
    else:
        form = RegisterForm()

    return render(request, 'auth/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('shop:home')

    next_url = request.POST.get('next') or request.GET.get('next') or ''

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.user)
            if not form.cleaned_data.get('remember'):
                # без галочки «Запомнить» сессия живёт до закрытия браузера
                request.session.set_expiry(0)
            safe = url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
            )
            return redirect(next_url if next_url and safe else 'shop:home')
        _mark_invalid_fields(form)
    else:
        form = LoginForm(request)

    return render(request, 'auth/login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    return redirect('shop:home')


@login_required
@never_cache
def profile(request):
    if request.method == 'GET' and request.GET.get('tab') == 'racing':
        entries = racing_entries(request.user).prefetch_related(
            'laps__report', Prefetch('live_laps', queryset=unconfirmed_laps().order_by('-finished_at'),
                                    to_attr='pending_laps'),
        )
        template = ('accounts/racing_entries.html' if request.GET.get('fragment') == '1'
                    else 'accounts/racing_history.html')
        return render(request, template, {'entries': entries, 'show_laps': True})
    """Личный кабинет: лицензия, редактирование профиля, история заказов."""
    user = request.user
    if not user.license_number:
        user.save()  # save() выдаст лицензию старым пользователям без неё

    if request.method == 'POST':
        # Отдельный экземпляр, чтобы при ошибках карточка лицензии
        # продолжала показывать сохранённые данные, а не введённые.
        instance = User.objects.get(pk=user.pk)
        form = ProfileForm(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            form.save()
            messages.success(request, 'Профиль обновлён')
            return redirect('accounts:profile')
    else:
        form = ProfileForm(instance=user)

    orders = user.orders.prefetch_related('items__product').order_by('-created_at')
    entries = racing_entries(user)
    stats = Entry.objects.filter(user=user).aggregate(
        placed=Count('pk', filter=Q(place__isnull=False)),
        first=Count('pk', filter=Q(place=1)),
        second=Count('pk', filter=Q(place=2)),
        third=Count('pk', filter=Q(place=3)),
    )
    return render(request, 'profile.html', {
        'form': form, 'orders': orders,
        'steam_account': SteamAccount.objects.filter(user=user).first(),
        'podium': list(enumerate((stats['first'], stats['second'], stats['third']), 1)),
        'placed_count': stats['placed'],
        'recent_entries': entries.filter(Q(lap_count__gt=0) | Q(has_live=True) | Q(place__isnull=False))[:3],
    })



def racing_entries(user):
    return (Entry.objects.filter(user=user)
            .select_related('competition')
            .annotate(best=Min('laps__time_ms', filter=Q(laps__valid=True)), lap_count=Count('laps'),
                      has_live=Exists(unconfirmed_laps().filter(entry_id=OuterRef('pk'))),
                      live_best=Subquery(unconfirmed_laps().filter(
                          entry_id=OuterRef('pk'), valid=True,
                      ).order_by('time_ms').values('time_ms')[:1]))
            .order_by('-competition__starts_at', '-pk'))

