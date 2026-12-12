from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator

from .acc_catalog import CAR_GROUPS, CAR_MODELS, TRACKS


class SteamAccount(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='steam_account')
    steam_id = models.CharField(max_length=17, unique=True)
    nickname = models.CharField(max_length=128, blank=True)


class Competition(models.Model):
    class Mode(models.TextChoices):
        TIME_ATTACK = 'time_attack', 'Time Attack'
        RACE = 'race', 'Гонка'

    mode = models.CharField('режим', max_length=16, choices=Mode.choices, default=Mode.TIME_ATTACK)
    qualifying_minutes = models.PositiveSmallIntegerField(
        'квалификация, мин', default=10, validators=[MinValueValidator(1), MaxValueValidator(180)],
        help_text='Используется в режиме «Гонка».',
    )
    track = models.CharField('трасса', max_length=32, choices=TRACKS, default='monza')
    car_group = models.CharField('допустимый класс', max_length=10, choices=CAR_GROUPS, default='FreeForAll')
    car_model = models.PositiveSmallIntegerField(
        'монокласс — одна модель', choices=CAR_MODELS, blank=True, null=True,
        help_text='При выборе модели класс игнорируется. Вход только по списку заявок на момент запуска.',
    )
    session_minutes = models.PositiveSmallIntegerField(
        'основная сессия, мин', default=15, validators=[MinValueValidator(1), MaxValueValidator(180)],
        help_text='Длительность тренировки Time Attack или самой гонки.',
    )
    title = models.CharField('название', max_length=150)
    starts_at = models.DateTimeField('начало')
    ends_at = models.DateTimeField('окончание')
    hidden = models.BooleanField('скрыто с сайта', default=False)
    finalized_at = models.DateTimeField('подведены итоги', null=True, blank=True)

    class Meta:
        verbose_name = 'соревнование'
        verbose_name_plural = 'соревнования'
        constraints = [models.CheckConstraint(condition=models.Q(ends_at__gt=models.F('starts_at')), name='acc_competition_window')]

    def __str__(self):
        return self.title


class Entry(models.Model):
    competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name='entries')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    steam_id = models.CharField(max_length=17)
    joined_at = models.DateTimeField(auto_now_add=True)
    place = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['competition', 'user'], name='acc_unique_entrant'),
            models.UniqueConstraint(fields=['competition', 'steam_id'], name='acc_unique_steam_entry'),
        ]


class SessionReport(models.Model):
    competition = models.ForeignKey(Competition, on_delete=models.CASCADE)
    filename = models.CharField(max_length=255)
    digest = models.CharField(max_length=64, unique=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    payload = models.JSONField()


class Lap(models.Model):
    report = models.ForeignKey(SessionReport, on_delete=models.CASCADE)
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name='laps')
    time_ms = models.PositiveIntegerField()
    sectors = models.JSONField(default=list)
    valid = models.BooleanField()


class LiveLap(models.Model):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name='live_laps')
    source = models.UUIDField()
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField()
    time_ms = models.PositiveIntegerField()
    valid = models.BooleanField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['entry', 'source', 'finished_at'], name='acc_unique_live_lap'),
        ]
