# Лабораторная работа № 3 — HTML и шаблоны Django

Тема: **Nürburg Coffee**. Этот архив является доработанной копией проекта из
лабораторной работы № 2, подготовленной к лабораторной работе № 3.

## Изменения

- Создан `templates/base.html` с общим каркасом HTML5, подключением CSS,
  Bootstrap Grid и блоками `title`, `head`, `page_layout`, `scripts`.
- Созданы `templates/includes/header.html` и `templates/includes/footer.html`.
  В `base.html` используется `{% include %}`.
- Макеты `templates/layouts/app.html` и `templates/layouts/auth.html` теперь
  расширяют `base.html`, а остальные страницы продолжают наследовать свои
  макеты. Это сохраняет внешний вид и уменьшает дублирование.
- Добавлены страницы `/about/` («О нас») и `/contacts/` («Контакты»),
  соответствующие маршруты и view-функции.
- Обновлены боковая навигация, ссылки в подвале и CSS. Bootstrap Grid
  загружается через CDN; при отсутствии доступа к CDN предусмотрен локальный
  CSS для адаптивности новых страниц.
- В `shop/tests.py` добавлен класс `Lab3TemplateTests`.

## Запуск

```bash
cd nurburg_coffee
python -m venv venv
# Kali/Linux: source venv/bin/activate
# Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py makemigrations accounts shop
python manage.py migrate
python manage.py seed_products
python manage.py check
python manage.py test
python manage.py runserver
```

В браузере откройте `http://127.0.0.1:8000/`, `/menu/`, `/about/`,
`/contacts/`, `/legend/`, `/login/`. Проверьте шапку и подвал, ссылки,
соответствующие страницы и возврат 404 для неизвестного адреса.

**Проверка перед выдачей:** подтверждена синтаксическая корректность Python
(AST/compileall) и наличие ожидаемых файлов, шаблонных включений и маршрутов.
Интеграционные тесты и запуск Django в данной среде не выполнены, поскольку
Django в ней не установлен. Их нужно выполнить по приведённым командам.
