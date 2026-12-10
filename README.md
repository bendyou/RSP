# Лабораторная работа №3

**Тема:** создание каркаса приложения, слоистая архитектура и настройка окружения.

Проект — CommandX, панель управления серверами по SSH. Используются Python и Django REST Framework. В работе сделаны структура проекта, загрузка `.env` и `GET /api/v1/health`.

[Задание](https://drive.google.com/file/d/1ItS06gGjfcJxSDQE92Z3sed-lO74Onh0/view)

## Структура

```text
main.py                запуск
app/config.py          настройки
app/controller.py      HTTP
app/service.py         логика health-check
app/repository/        будущая работа с БД
```

## Запуск

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp -n .env.example .env
```

В `.env` задайте `DJANGO_SECRET_KEY`. Случайное значение можно получить командой:

```sh
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Затем запустите приложение:

```sh
python main.py
```

Проверка в другом терминале:

```sh
curl -i http://127.0.0.1:8000/api/v1/health
```

Ответ: HTTP 200, `Content-Type: application/json`.

```json
{"status":"pass","app_name":"CommandX","version":"1.0.0","environment":"development","uptime_seconds":0}
```

`uptime_seconds` — время работы в секундах. `.env` хранится локально и исключён из Git. Описание слоёв — в [ARCHITECTURE.md](ARCHITECTURE.md), описание эндпоинта — в [openapi.yaml](openapi.yaml).

## Контрольные вопросы

**1. Почему слой бизнес-логики (Service Layer) не должен знать о деталях HTTP-запросов (например, о структуре JSON-тела или заголовках)?**

Чтобы бизнес-логика не зависела от способа вызова. Её можно использовать из HTTP, консоли или теста; разбор запроса выполняет контроллер.

**2. В чем опасности хранения секретов (пароли к БД, API-ключи) непосредственно в исходном коде программы?**

Секреты могут попасть в Git и стать доступны другим людям. Их нужно хранить в переменных окружения или локальном `.env`.

**3. Зачем нужен файл .env.example, если сам файл .env находится в .gitignore?**

Он показывает, какие настройки нужны для запуска, но не содержит настоящих секретов. Другой разработчик создаёт по нему свой `.env`.

**4. Для чего в микросервисной и серверной архитектуре используется эндпоинт Health Check (/health)?**

Он позволяет проверить, что сервис запущен и отвечает. Его могут опрашивать системы мониторинга, балансировщики и оркестраторы.

**5. Что такое инверсия зависимостей (Dependency Inversion) и как она помогает связывать между собой слой API, слой сервисов и слой репозиториев?**

Это принцип, по которому бизнес-логика зависит от интерфейсов, а не от конкретных реализаций. API вызывает сервис, а сервис работает с интерфейсом репозитория; реализацию репозитория передают снаружи, поэтому её можно заменить без изменения бизнес-логики.


## ЛР4 — Docker

Собрать образ из корня проекта:

```sh
docker build -t commandx:lab4 .
```

Запустить приложение и передать секрет через окружение:

```sh
docker run --rm --name commandx -p 8000:8000 \
  -e DJANGO_SECRET_KEY=local-lab-key \
  -e HTTP_HOST=0.0.0.0 -e HTTP_PORT=8000 commandx:lab4
```

В другом терминале проверить `http://localhost:8000/api/v1/health`. Остановить контейнер — `Ctrl+C`.


## ЛР5 — PostgreSQL и Docker Compose

Создайте локальный `.env` по шаблону и задайте `DJANGO_SECRET_KEY` и `DB_PASSWORD`:

```sh
cp -n .env.example .env
docker compose up --build -d
```

Compose запускает PostgreSQL, применяет Django-миграции и поднимает API. Проверка: `curl -i http://localhost:8000/api/v1/health`. Данные PostgreSQL сохраняются в именованном томе `pgdata`. Остановить сервисы без удаления данных: `docker compose down`.


## ЛР6 — репозитории

Репозитории находятся в `app/repository/`: интерфейсы описаны отдельно от Django ORM реализаций. Все обращения к PostgreSQL идут через ORM с параметрами. Запуск проверок:

```sh
python main.py test
```


## ЛР7 — сервисы и CRUD

Серверы поддерживают `GET/POST /api/v1/servers/` и `GET/PUT/DELETE /api/v1/servers/{id}/`. Для снимков мониторинга доступны `GET/POST /api/v1/servers/{id}/metrics/`. Создание метрики проверяет владельца, активность сервера и диапазон значений 0–100. Контракт — в `openapi.yaml`.

```sh
python main.py test
```


## ЛР8 — валидация и ошибки

DTO отклоняют неизвестные поля; некорректный JSON возвращает `MALFORMED_JSON`. Ошибки содержат `code`, `message`, `details`, `requestId` и UTC-время. Middleware добавляет `X-Request-ID` и пишет в access log только метод, путь, статус и время выполнения.

```sh
python main.py test
```
