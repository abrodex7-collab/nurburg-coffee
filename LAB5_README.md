# Лабораторная работа № 5 — «Формы в Django»

**Проект:** Nürburg Coffee. Изменения внесены поверх версии из ЛР №4.

## Реализованные пункты методички

- **4.1–4.6:** используется уже настроенный Django-проект: `config/settings.py`, `templates/`, Bootstrap и маршрут главной страницы.
- **4.7–4.8:** `feedback/forms.py` содержит `VisitorForm` (имя, фамилия, отчество и возраст). Адрес `/feedback/visitor/` поддерживает GET и POST, выполняет `is_valid()` и показывает полученные значения на отдельной странице.
- **4.9:** новое приложение `feedback`; форма `FeedbackForm` встроена в страницу `/contacts/`. Обработчик `feedback:send_feedback` (`/feedback/send/`) проверяет ввод и при успехе печатает данные в консоль при `DEBUG=True`, затем перенаправляет на главную. Форма защищена `{% csrf_token %}`.
- **4.10:** `ProductOrderForm(forms.ModelForm)` используется на странице `/product/<slug>/`: POST формирует `Order` и `OrderItem` в рамках одной транзакции, данные сохраняются в SQLite / настроенной БД, пользователь перенаправляется в личный кабинет. Заказ доступен только после входа. Цена всегда считывается на сервере из `Product`, количество ограничено 1–99.

## Запуск

В корневой папке проекта выполните:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python manage.py makemigrations accounts shop
python manage.py migrate
python manage.py seed_products
python manage.py check
python manage.py test
python manage.py runserver
```

Откройте `http://127.0.0.1:8000/feedback/visitor/` для задания 4.8, `http://127.0.0.1:8000/contacts/` для задания 4.9, `http://127.0.0.1:8000/menu/` → позицию меню для задания 4.10.

Проверьте: с пустыми или некорректными данными форма показывает ошибки; с валидными данными обратная связь перенаправляет на главную, выводя информацию в терминал; заказ после авторизации появляется на странице `/profile/` и в `/admin/`.

## Безопасность

- CSRF Middleware включён в `config/settings.py`; все новые POST-формы содержат `{% csrf_token %}`.
- При неправильном email, пустом сообщении или неправильном количестве Django показывает ошибки и не сохраняет заказ.
- Используются `cleaned_data` и `form.save(commit=False)`, а не невалидированные значения POST.
- Для демонстрации данные обратной связи печатаются в терминале **только при DEBUG=True**. Для реального развёртывания следует отключить DEBUG и организовать безопасную обработку личных данных.
- Демонстрационные настройки разработки (включая SECRET_KEY) не предназначены для production.

## Проверки

Добавлены `feedback/tests.py` и `shop/tests_lab5.py`. Команда `python manage.py test` выполняет их после установки Django. Архив подготовлен без `db.sqlite3` и локального окружения, чтобы миграции работали на вашем компьютере.
