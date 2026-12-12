# Nürburg Coffee — Django-версия

Сайт кофейни в стиле трассы Nürburgring Nordschleife, перенесённый с Laravel (PHP) на Django (Python).

На сайте есть:
- меню («повороты» и «прямые») с карточками позиций;
- корзина и оформление заказа;
- регистрация с автоматической гоночной лицензией;
- личный кабинет с аватаром, штрихкодом лицензии и историей заказов;
- отзывы с SVG-капчей;
- страница «Легенда»;
- страницы «О нас» и «Контакты» (лабораторная №3);
- админ-панель.

## Запуск

Нужен Python 3.10 или новее.

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux / Kali:
source venv/bin/activate

pip install -r requirements.txt

python manage.py makemigrations accounts shop   # создать миграции (один раз)
python manage.py migrate                        # создать таблицы
python manage.py seed_products                  # заполнить меню (аналог db:seed)
python manage.py createsuperuser                # администратор для /admin/ (необязательно)
python manage.py runserver
```

Сайт откроется на http://127.0.0.1:8000/, админка — на http://127.0.0.1:8000/admin/.

По умолчанию используется SQLite (файл `db.sqlite3`), ничего настраивать не нужно.

### PostgreSQL (как в Laravel-версии)

1. Скопируйте `.env.example` в `.env`.
2. Укажите в `.env` параметр `DB_ENGINE=postgresql` и параметры подключения: `DB_NAME`, `DB_USER`, `DB_PASSWORD` и т. д.
3. Установите драйвер: `pip install "psycopg[binary]"`.
4. Выполните `migrate` и `seed_products`.

### Шрифты без Google Fonts

```bash
python manage.py install_fonts
```

Команда скачивает `.woff2` в `static_dev/fonts/` и создаёт `static_dev/css/fonts.local.css`. После этого шаблоны подключают локальные шрифты автоматически. Это замена `scripts/install_fonts.sh`, и она работает и на Windows.

### Тесты

```bash
python manage.py test
```

Тесты проверяют:
- открытие страниц;
- регистрацию с выдачей лицензии;
- вход и ограничение попыток входа;
- обновление профиля;
- оформление заказа из корзины (цены берутся из БД);
- API карточки товара;
- отзывы с капчей и вырезанием ссылок.

### Сброс пароля

В версии ЛР №6 сброс пароля записывает письма в папку `sent_emails/`, ссылка находится внутри файла. Реальной отправки на email нет. После входа пароль также можно сменить в личном кабинете.

## Структура проекта

```
nurburg_coffee/
├── manage.py                  ← аналог artisan
├── config/                    ← настройки проекта (settings.py, urls.py)
├── accounts/                  ← пользователи: модель User, вход, регистрация, кабинет
│   ├── models.py              ← User (вход по email, лицензия NRB-ГГГГ-XXXXXX)
│   ├── forms.py               ← RegisterForm, LoginForm, ProfileForm
│   ├── views.py, urls.py, admin.py
├── shop/                      ← кофейня: меню, корзина, заказы, отзывы
│   ├── models.py              ← Product, Order, OrderItem, Review
│   ├── views.py, urls.py, forms.py, admin.py
│   ├── captcha.py             ← SVG-капча для отзывов
│   ├── data/products.json     ← данные меню (из ProductSeeder.php)
│   ├── management/commands/   ← seed_products, install_fonts
│   ├── templatetags/shop_tags.py ← фильтр |rub (форматирование цен)
│   └── tests.py
├── templates/                 ← шаблоны (бывшие resources/views/*.blade.php)
└── static_dev/                    ← css, js, картинки (бывшая папка public/)
```

## Соответствие Laravel → Django

| Laravel | Django |
|---|---|
| `routes/web.php`, `routes/auth.php` | `config/urls.py`, `shop/urls.py`, `accounts/urls.py` |
| `app/Models/*.php` (Eloquent) | `accounts/models.py`, `shop/models.py` (Django ORM) |
| `database/migrations/*.php` | `*/migrations/` (создаются через `makemigrations`) |
| `database/seeders/ProductSeeder.php` | `python manage.py seed_products` |
| `app/Http/Controllers/*` | `views.py` в приложениях |
| `$request->validate([...])`, `FormRequest` | `forms.py` (Django Forms) |
| Blade: `@extends`, `@section`, `@yield` | `{% extends %}`, `{% block %}` |
| Blade: `@foreach`, `@if`, `@auth` | `{% for %}`, `{% if %}`, `{% if user.is_authenticated %}` |
| `{{ route('menu') }}`, `{{ asset('...') }}` | `{% url 'menu' %}`, `{% static '...' %}` |
| `@csrf`, мета-тег `csrf-token` | `{% csrf_token %}`, `{{ csrf_token }}`, заголовок `X-CSRFToken` |
| `number_format($price, 0, ',', ' ')` | `{{ price\|rub }}` |
| `session()->flash('success')` | фреймворк `messages` |
| `middleware('auth')` | декоратор `@login_required` |
| `storage/app/public` + `storage:link` | `MEDIA_ROOT` (`media/avatars/`) |
| `.env` | `.env` (читается в `config/settings.py`) |
| Laravel Breeze (вход, сброс пароля) | `django.contrib.auth` + свои шаблоны |

## Отличия от исходной Laravel-версии

**Исправлено:**
- Маршрута `/api/products/{slug}` в Laravel не было, поэтому модальное окно в меню и на главной не загружало состав и легенду. Теперь есть `/api/products/<slug>/`, и модалка показывает ингредиенты, аллергены и совет PIT STOP.
- `placeOrder` падал для неавторизованного пользователя. Теперь такой пользователь попадает на страницу входа, а JSON-заказ из корзины возвращает 401 со ссылкой на вход.
- Отзыв, состоящий из одних ссылок, раньше отклонялся с «успешным» сообщением. Теперь он отклоняется с сообщением об ошибке.

**Упрощено:**
- Одинаковые скрипты модалки с главной и из меню вынесены в общий `static_dev/js/product-modal.js`.
- Первая картинка капчи рисуется сервером и не требует лишнего запроса.

**Не перенесено** (в Laravel-версии не использовалось):
- `cabinet.blade.php`, `account.js`, `layouts/menu.blade.php` — старый кабинет на localStorage без маршрута;
- `welcome.blade.php`, `dashboard.blade.php`, компоненты Breeze;
- подтверждение email;
- сборка Vite/Tailwind.

## Лабораторная работа №3: HTML и шаблоны Django

В проекте настроены общий шаблон `templates/base.html`, фрагменты
`templates/includes/header.html` и `templates/includes/footer.html`. Макеты
`templates/layouts/app.html` и `templates/layouts/auth.html` наследуют `base.html`
через `{% extends %}`, а страницы наследуют свои макеты. Повторяющиеся элементы
включаются с `{% include %}`. Контекстные данные передаются через `render()`.

Добавлены страницы `/about/` и `/contacts/` с адаптивной сеткой Bootstrap
(CDN `bootstrap-grid.min.css`, предусмотрена локальная CSS-подстраховка).
Для проверки доступны тесты `Lab3TemplateTests` в `shop/tests.py`.


## Лабораторная работа №4

См. `LAB4_README.md`: управление пространствами имён, `truncatewords:10` и подключение `static_dev`.
