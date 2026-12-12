import re
import secrets
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.contrib import messages
from django.http import Http404
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .models import Competition, Entry, SteamAccount
from .live import leaderboard
from .steam_profile import fetch_nickname

STEAM = 'https://steamcommunity.com/openid/login'
NS = 'http://specs.openid.net/auth/2.0'
IDENTIFIER = NS + '/identifier_select'


@require_GET
def competitions(request, archived=False):
    now = timezone.now()
    if archived:
        events = Competition.objects.filter(hidden=False, ends_at__lte=now).order_by('-ends_at', '-pk')
    else:
        events = Competition.objects.filter(hidden=False, ends_at__gt=now).order_by('-starts_at', '-pk')
    return render(request, 'racing/list.html', {
        'competitions': events,
        'archived': archived,
    })


def visible_competition(request, pk):
    competition = get_object_or_404(Competition, pk=pk)
    if competition.hidden and not (request.user.is_authenticated and (
        request.user.is_superuser or competition.entries.filter(user=request.user).exists()
    )):
        raise Http404
    return competition


@require_GET
@never_cache
def detail(request, pk):
    competition = visible_competition(request, pk)
    now = timezone.now()
    archived = competition.ends_at <= now
    leaders = leaderboard(competition, now)
    entries = list(competition.entries.order_by('joined_at', 'pk'))
    nicknames = dict(SteamAccount.objects.filter(
        steam_id__in=[entry.steam_id for entry in entries],
    ).values_list('steam_id', 'nickname'))
    joined = request.user.is_authenticated and any(entry.user_id == request.user.pk for entry in entries)
    return render(request, 'racing/detail.html', {
        'archived': archived,
        'competition': competition,
        'leaders': leaders,
        'participants': [nicknames.get(entry.steam_id) or 'Ник Steam недоступен' for entry in entries],
        'joined': joined,
        'can_join': not competition.hidden and not archived and not competition.finalized_at,
    })


@require_GET
@never_cache
def live_results(request, pk):
    competition = visible_competition(request, pk)
    return render(request, 'racing/leaderboard.html', {
        'competition': competition,
        'leaders': leaderboard(competition, timezone.now()),
    })


@login_required
@require_POST
def join(request, pk):
    with transaction.atomic():
        competition = get_object_or_404(Competition.objects.select_for_update(), pk=pk, hidden=False)
        steam = SteamAccount.objects.filter(user=request.user).first()
        if not steam:
            messages.error(request, 'Сначала привяжите Steam в личном кабинете.')
            return redirect('accounts:profile')
        if competition.ends_at <= timezone.now() or competition.finalized_at:
            messages.error(request, 'Регистрация закрыта.')
        else:
            Entry.objects.get_or_create(
                competition=competition, user=request.user, defaults={'steam_id': steam.steam_id},
            )
            messages.success(request, 'Вы записаны. В зачёт идут круги, начатые после записи.')
    return redirect('racing:detail', pk=pk)


@login_required
@require_POST
def steam_start(request):
    state = secrets.token_urlsafe(32)
    callback = request.build_absolute_uri(reverse('racing:steam_callback')) + '?' + urlencode({'state': state})
    request.session['steam_link'] = [request.user.pk, state, callback, int(time.time())]
    params = {
        'openid.ns': NS, 'openid.mode': 'checkid_setup',
        'openid.return_to': callback, 'openid.realm': request.build_absolute_uri('/'),
        'openid.identity': IDENTIFIER, 'openid.claimed_id': IDENTIFIER,
    }
    return redirect(STEAM + '?' + urlencode(params))


@login_required
@require_GET
def steam_callback(request):
    pending = request.session.pop('steam_link', None)
    params = {key: value for key, value in request.GET.items() if key.startswith('openid.')}
    claimed = params.get('openid.claimed_id', '')
    identity = re.fullmatch(r'https?://steamcommunity\.com/openid/id/([0-9]{17})', claimed)
    signed = set(params.get('openid.signed', '').split(','))
    required = {'op_endpoint', 'claimed_id', 'identity', 'return_to', 'response_nonce', 'assoc_handle'}
    valid = (
        pending and pending[0] == request.user.pk and pending[1] == request.GET.get('state')
        and time.time() - pending[3] <= 600 and pending[2] == params.get('openid.return_to')
        and identity and claimed == params.get('openid.identity') and required <= signed
        and params.get('openid.op_endpoint') == STEAM and params.get('openid.mode') == 'id_res'
        and params.get('openid.ns') == NS
    )
    if valid:
        params['openid.mode'] = 'check_authentication'
        try:
            with urlopen(Request(STEAM, data=urlencode(params).encode()), timeout=8) as response:
                valid = b'is_valid:true' in response.read(4096).splitlines()
        except OSError:
            valid = False
    if valid:
        try:
            account, _ = SteamAccount.objects.get_or_create(user=request.user, defaults={'steam_id': identity[1]})
            if account.steam_id == identity[1]:
                nickname = fetch_nickname(account.steam_id)
                if nickname and nickname != account.nickname:
                    account.nickname = nickname
                    account.save(update_fields=['nickname'])
                messages.success(request, 'Steam привязан.')
                return redirect('accounts:profile')
        except IntegrityError:
            pass
    messages.error(request, 'Не удалось привязать Steam. Проверьте аккаунт и попробуйте ещё раз.')
    return redirect('accounts:profile')
