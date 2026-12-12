# Nürburg Coffee · Лабораторная работа №4

Тема: «HTML и шаблоны Django. Часть 2». Продолжение ЛР3.

## Сделанные изменения

1. `shop.views.menu()` формирует `context` со словарями `title` и `description` для каждой активной позиции. `templates/menu.html` выводит данные через `ul`, `li`, `h3`, `p`, `for`, `if not forloop.last`, `hr` и фильтр `truncatewords:10`. Основные таблицы и корзина сохранены.
2. Для приложений заданы `app_name = 'shop'` и `app_name = 'accounts'`. Во всех шаблонах ссылки используют `{% url 'shop:...' %}` / `{% url 'accounts:...' %}`. Имена URL для представлений-функций совпадают с именами обработчиков (в частности, `product_detail`, `login_view`, `logout_view`). Для встроенных class-based views сброса пароля сохранены их осмысленные имена.
3. Локальные файлы CSS/JS/изображения перенесены в `static_dev/`; `STATICFILES_DIRS = [BASE_DIR / 'static_dev']`. Через `{% load static %}` подключены `bootstrap.min.css` (Bootstrap v5.3.6, лицензия MIT), favicon 32×32 и Apple Touch Icon. Общий `includes/header.html` использует `logo.png`, `height="50"`, `alt=""`.
4. Сохранены логика заказов и отзывы, включая JS. Добавлены проверки требований ЛР4.

## Запуск

```bash
python -m venv venv
# Windows: venv\Scripts\activate
# Linux: source venv/bin/activate
pip install -r requirements.txt
python manage.py makemigrations accounts shop
python manage.py migrate
python manage.py seed_products
python manage.py check
python manage.py test
python manage.py runserver
```

Проверка в браузере: http://127.0.0.1:8000/menu/ . На странице меню должен появиться маркированный список всех 7 позиций с сокращёнными описаниями. Убедитесь, что открываются страница товара, «О нас», «Контакты», регистрация и формы заказов.

**Примечание:** в среде подготовки архива Django не был установлен и загрузка пакетов из внешнего репозитория не удалась. Поэтому интеграционные тесты нужно запустить на локальном компьютере. Синтаксис Python и структуру шаблонов можно проверить без Django.
