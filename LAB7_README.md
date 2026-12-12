# ЛР №7 — PostgreSQL и открытие сайта на телефоне

Основа — проект Nürburg Coffee после ЛР №6. Приложения `accounts`, `shop`, `feedback`
сохранены. **В версии ЛР7 PostgreSQL выбран по умолчанию**; конфигурация хранится
в `.env`, который не включается в архив. Приведённый ниже IP — пример, а не ваш адрес.

## 1. Установить PostgreSQL и подготовить базу

Установите PostgreSQL и pgAdmin. В pgAdmin через Query Tool под суперпользователем
выполните (замените пароль):

```sql
CREATE USER nurburg_user WITH PASSWORD 'change-this-password';
CREATE DATABASE nurburg_coffee OWNER nurburg_user ENCODING 'UTF8';
```

Можно создать БД из pgAdmin графически. В Visual Studio Code откройте папку
`nurburg_coffee` с `manage.py` и установите Python-зависимости:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Откройте `.env` и укажите настоящий пароль, имя БД и имя пользователя. В `.env`
оставьте `DB_ENGINE=postgresql`, `DB_HOST=127.0.0.1` и `DB_PORT=5432` для
PostgreSQL, работающего на том же компьютере. **Не передавайте пароль БД телефону:**
браузер телефона общается с Django, а Django самостоятельно подключается к PostgreSQL.

Выполните миграции и загрузите начальное меню:

```powershell
python manage.py makemigrations accounts shop
python manage.py migrate
python manage.py seed_products
python manage.py check
python manage.py createsuperuser
```

Модели из предыдущих лабораторных не менялись. Если БД уже содержит данные SQLite,
используйте процедуру переноса до создания новых заказов в PostgreSQL.

### При необходимости перенести данные из SQLite

1. **Сохраните копию** старого `db.sqlite3` вне папки проекта.
2. Временно в `.env` укажите `DB_ENGINE=sqlite`, затем выполните
   `python manage.py dumpdata accounts shop feedback --natural-foreign --natural-primary --indent 2 -o sqlite_backup.json`.
   Убедитесь, что команда выполнилась без ошибки (и что ваши миграции и модели совпадают).
3. Верните в `.env` `DB_ENGINE=postgresql`. Настройте пустую базу и выполните
   `python manage.py migrate`.
4. Выполните `python manage.py loaddata sqlite_backup.json`. Не запускайте
   `seed_products` после восстановления без необходимости.
5. Проверьте аккаунты, товары и заказы вручную и сделайте резервную копию PostgreSQL.

Это способ переноса прикладных данных между одинаковыми версиями моделей,
а не универсальная миграция произвольной базы. **Не удаляйте старую SQLite-БД**, пока
в PostgreSQL не проверены все записи.

## 2. На компьютере

```powershell
python manage.py runserver 0.0.0.0:8000
```

Откройте `http://127.0.0.1:8000/`, меню `/menu/`, регистрацию `/register/`,
страницу `/contacts/`, а также `/admin/`. Проверьте, что заявки и заказы сохраняются
в PostgreSQL (pgAdmin → Schemas → public → Tables → View/Edit Data).

## 3. На телефоне в той же сети Wi-Fi

1. Подключите телефон и компьютер к одному Wi-Fi (без гостевой изоляции клиентов).
2. На Windows выполните `ipconfig`, найдите IPv4-адрес адаптера Wi-Fi,
   например `192.168.1.106`. В Linux используйте `ip -4 addr`.
3. Укажите **этот фактический адрес** в `.env`:
   `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.106`.
4. Перезапустите Django командой `python manage.py runserver 0.0.0.0:8000`.
5. При запросе брандмауэра разрешите Python доступ **только в частной сети**.
6. На телефоне откройте `http://192.168.1.106:8000/` (IP замените своим).
   Убедитесь, что открываются главная, меню, карточки, страницы входа/регистрации.
7. Повторите на ширине 360–390 px или в инструментах разработчика браузера.

`0.0.0.0` — адрес прослушивания сервера, **его не нужно** вводить на телефоне.
`DJANGO_ALLOWED_HOSTS` должен включать IP компьютера; подстановку `*` не используйте.
Сервер Django `runserver` предназначен **только для учебной разработки** в доверенной
локальной сети, не публикуйте порт 8000 в Интернет. В настоящем развёртывании используйте
production ASGI/WSGI и `DEBUG=False` с отдельной настройкой статики.

## 4. Отдельная проверка расширения Live Server

Откройте `live_server_preview/index.html` в VS Code с расширением **Live Server**.
Это самостоятельный статический макет, доступный по порту 5500 при включённом доступе
в локальную сеть. При необходимости в настройках VS Code задайте
`"liveServer.settings.host": "0.0.0.0"`, разрешите порт 5500 только в частной сети
и откройте `http://ВАШ_IPV4:5500/live_server_preview/`.
Он предназначен только для демонстрации HTML/CSS и не обращается
к PostgreSQL. Все живые функции сайта запускаются только через Django (порт 8000).

## 5. Проверки

```powershell
python manage.py check
python manage.py test
python manage.py test shop.tests_lab7
```

Можно отдельно проверить `DB_ENGINE=sqlite python manage.py test` в Linux или
в PowerShell временно задать `$env:DB_ENGINE='sqlite'` и запустить тесты, после чего
удалить эту временную переменную. Это позволяет тестировать код без локального PostgreSQL,
**но не доказывает**, что подключение PostgreSQL действительно работает.

## Проверка оформления (ЛР №7)

На экранах до 680 px таблицы товаров преобразуются в отдельные карточки с подписями
полей. Навигация размещается над основным содержимым и переносится по строкам.
Проверьте отсутствие горизонтальной прокрутки страницы и возможность нажать кнопки.
