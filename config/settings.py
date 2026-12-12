"""
Настройки Django-проекта Nürburg Coffee.

Параметры локальной базы и доступа по Wi-Fi читаются из .env или окружения.
Для ЛР7 основная СУБД — PostgreSQL; SQLite доступна как явный резервный режим.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file(path: Path) -> None:
    """Минимальный загрузчик .env (KEY=VALUE), чтобы не тянуть лишнюю зависимость."""
    if not path.exists():
        return
    for raw in path.read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _env_bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


_load_env_file(BASE_DIR / '.env')

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-nurburg-coffee-dev-key-change-me')
DEBUG = _env_bool('DJANGO_DEBUG', True)
ALLOWED_HOSTS = [h.strip() for h in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,192.168.0.121').split(',') if h.strip()]
# На телефоне адрес должен совпадать с разрешённым IPv4 компьютера.
# Пример: DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,192.168.1.106
CSRF_TRUSTED_ORIGINS = [origin.strip() for origin in
                        os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',')
                        if origin.strip()]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # приложения проекта
    'accounts',   # пользователи, вход/регистрация, личный кабинет
    'shop',       # меню, корзина, заказы, отзывы, легенда
    'racing',
    'feedback',  # формы посетителя и обратная связь (ЛР5)
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'shop.context_processors.site',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# --- База данных (ЛР №7: PostgreSQL) ------------------------------------
# Настройки из .env: секреты нельзя помещать в репозиторий.
# Для переноса данных со старого SQLite используйте DB_ENGINE=sqlite отдельно.
DB_ENGINE = os.environ.get('DB_ENGINE', 'postgresql').strip().lower()
if DB_ENGINE in ('postgres', 'postgresql', 'pgsql'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('DB_NAME', 'nurburg_coffee'),
            'USER': os.environ.get('DB_USER', 'nurburg_user'),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', '127.0.0.1'),
            'PORT': os.environ.get('DB_PORT', '5432'),
            'CONN_MAX_AGE': int(os.environ.get('DB_CONN_MAX_AGE', '60')),
            'OPTIONS': {'connect_timeout': 5},
        },
    }
    if os.environ.get('DB_SSLMODE'):
        DATABASES['default']['OPTIONS']['sslmode'] = os.environ['DB_SSLMODE']
elif DB_ENGINE in ('sqlite', 'sqlite3'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        },
    }
else:
    raise ValueError('DB_ENGINE должен быть postgresql или sqlite')

# --- Пользователи и авторизация ---------------------------------------------
AUTH_USER_MODEL = 'accounts.User'
AUTHENTICATION_BACKENDS = ['accounts.backends.OwnerBackend']

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LOGIN_URL = 'accounts:login_view'
LOGIN_REDIRECT_URL = 'shop:home'
LOGOUT_REDIRECT_URL = 'shop:home'

# ЛР №6: учебный файловый почтовый бэкенд. Письма не уходят в Интернет.
# После запроса восстановления Django создаёт текстовый файл в sent_emails/.
EMAIL_BACKEND = 'django.core.mail.backends.filebased.EmailBackend'
EMAIL_FILE_PATH = BASE_DIR / 'sent_emails'
DEFAULT_FROM_EMAIL = 'Nürburg Coffee <no-reply@nurburg-coffee.example>'

# --- Локализация -------------------------------------------------------------
LANGUAGE_CODE = 'ru-ru'
TIME_ZONE = 'Europe/Moscow'
USE_I18N = True
USE_TZ = True

# --- Статика и загружаемые файлы ---------------------------------------------
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static_dev']
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Аватары пользователей (аналог storage/app/public/avatars + storage:link)
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Импорт отчётов с локального выделенного сервера ACC.
ACC_SERVER_DIR = os.environ.get(
    'ACC_SERVER_DIR',
    r'D:\Games\steamapps\common\Assetto Corsa Competizione Dedicated Server\server',
)
ACC_CONTROL_DIR = BASE_DIR / '.acc-runtime'
ACC_LIVE_LOG = os.environ.get('ACC_LIVE_LOG', '')
ACC_RESULTS_DIR = os.environ.get(
    'ACC_RESULTS_DIR',
    r'D:\Games\steamapps\common\Assetto Corsa Competizione Dedicated Server\server\results',
)
if os.environ.get('SMTP_HOST'):
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = os.environ['SMTP_HOST']
    EMAIL_PORT = int(os.environ.get('SMTP_PORT', '587'))
    EMAIL_HOST_USER = os.environ.get('SMTP_USER', '')
    EMAIL_HOST_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
    EMAIL_USE_SSL = _env_bool('SMTP_SSL', False)
    EMAIL_USE_TLS = _env_bool('SMTP_TLS', not EMAIL_USE_SSL)
    EMAIL_TIMEOUT = 10
    DEFAULT_FROM_EMAIL = os.environ.get('SMTP_FROM', EMAIL_HOST_USER)
