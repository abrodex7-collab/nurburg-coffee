import calendar
import secrets
import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

phone_validator = RegexValidator(
    regex=r'^(89\d{9}|\+79\d{9})$',
    message='Телефон: 89XXXXXXXXX или +79XXXXXXXXX.',
)


class UserManager(BaseUserManager):
    """Менеджер пользователей: вход по email вместо username."""

    use_in_migrations = True

    def get_by_natural_key(self, username):
        # email сравниваем без учёта регистра
        return self.get(**{f'{self.model.USERNAME_FIELD}__iexact': username})

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError('Email обязателен')
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if extra_fields.get('is_staff') is not True or extra_fields.get('is_superuser') is not True:
            raise ValueError('У суперпользователя должны быть is_staff=True и is_superuser=True')
        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Пользователь сайта = «пилот» с гоночной лицензией Nürburg Coffee."""

    LICENSE_CLASSES = [('B', 'B'), ('A', 'A'), ('S', 'S')]

    name = models.CharField('имя', max_length=255)
    last_name = models.CharField('фамилия', max_length=255, blank=True)
    email = models.EmailField('email', unique=True)
    phone = models.CharField('телефон', max_length=12, blank=True, validators=[phone_validator])
    birth_date = models.DateField('дата рождения', null=True, blank=True)

    license_class = models.CharField('класс лицензии', max_length=1, choices=LICENSE_CLASSES, default='B')
    license_number = models.CharField('номер лицензии', max_length=32, unique=True, null=True, blank=True)
    license_expires_at = models.DateField('лицензия действует до', null=True, blank=True)

    avatar = models.ImageField('аватар', upload_to='avatars/', blank=True)

    is_active = models.BooleanField('активен', default=True)
    is_staff = models.BooleanField('доступ в админку', default=False)
    created_at = models.DateTimeField('зарегистрирован', default=timezone.now)
    updated_at = models.DateTimeField('обновлён', auto_now=True)

    objects = UserManager()

    EMAIL_FIELD = 'email'
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name']

    class Meta:
        verbose_name = 'пользователь'
        verbose_name_plural = 'пользователи'

    def __str__(self):
        return self.email

    def get_full_name(self):
        return f'{self.name} {self.last_name}'.strip()

    def get_short_name(self):
        return self.name

    @property
    def initials(self):
        """Инициалы для заглушки вместо аватара (как в profile.blade.php)."""
        return ((self.name or 'N')[:1] + (self.last_name or '')[:1]).upper()

    # --- гоночная лицензия ---------------------------------------------------

    @staticmethod
    def license_expiry_date(today=None):
        """Срок лицензии: +3 года, до конца месяца (now()->addYears(3)->endOfMonth())."""
        today = today or timezone.localdate()
        year = today.year + 3
        last_day = calendar.monthrange(year, today.month)[1]
        return today.replace(year=year, day=last_day)

    @classmethod
    def generate_license_number(cls):
        """Номер вида NRB-2026-042137, уникальный в таблице пользователей."""
        year = timezone.localdate().year
        for _ in range(5):
            candidate = f'NRB-{year}-{secrets.randbelow(1_000_000):06d}'
            if not cls.objects.filter(license_number=candidate).exists():
                return candidate
        return f'NRB-{year}-{uuid.uuid4().hex[:12].upper()}'

    def ensure_license(self):
        """Выдаёт лицензию, если её ещё нет (регистрация, createsuperuser, админка)."""
        if not self.license_number:
            self.license_number = self.generate_license_number()
            self.license_expires_at = self.license_expiry_date()
        if not self.license_class:
            self.license_class = 'B'

    def save(self, *args, **kwargs):
        self.ensure_license()
        super().save(*args, **kwargs)
