# Доставка еды

[![CI/CD](https://github.com/ta-pri/food-delivery_RGZ_RPP/actions/workflows/pipeline.yml/badge.svg?branch=main)](https://github.com/ta-pri/food-delivery_RGZ_RPP/actions/workflows/pipeline.yml)

Расчётно-графическое задание по дисциплине «Разработка программных приложений», вариант 14. ФБИ-33, Артемченко Е. С. и Привалова Т. Д.

Сервис ведёт заказ от черновика до передачи клиенту и хранит историю действий. Заказ можно вернуть на доработку, отклонить, отменить или закрыть по истечении срока ожидания. Для выдачи заказа нужны два события в любом порядке. Система должна зафиксировать готовность еды, а курьер – подтвердить прибытие в ресторан.

**Стек** – Python 3.12, FastAPI, SQLAlchemy 2.x, PostgreSQL 16, Docker Compose, GitHub Actions.

## Запуск

Нужны Git и Docker с поддержкой Compose. Запустите Docker Desktop или Docker Engine. Для первой загрузки проекта выполните команды ниже. Если репозиторий уже есть на компьютере, откройте его корневую папку.

```bash
git clone https://github.com/ta-pri/food-delivery_RGZ_RPP.git
cd food-delivery_RGZ_RPP
```

Создайте локальный файл `.env` одним из способов. Команды сохраняют существующий файл. Для повторного запуска используйте прежний пароль базы данных. Не добавляйте `.env` в Git.

**Windows PowerShell**

```powershell
if (!(Test-Path .env)) { "POSTGRES_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content .env -Encoding ascii }
```

**macOS или Linux**

```bash
[ -f .env ] || printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 16)" > .env
```

Соберите и запустите приложение из корня проекта.

```bash
docker compose up -d --build
docker compose ps -a
```

При первом запуске дождитесь статуса `healthy` у `db` и `app`. Сервис `migrate` создаёт схему и штатно завершается с кодом 0. Если приложение не запустилось, проверьте журнал командой `docker compose logs db migrate app`.

- [Swagger UI](http://localhost:8000/docs) – интерактивная документация и отправка запросов.
- [Проверка соединения с БД](http://localhost:8000/health) – ожидается HTTP 200 и `{"status":"ok","db":"ok"}`.

Для остановки выполните `docker compose down`. Данные останутся в именованном томе.

## Пример работы в Swagger UI

1. Откройте `POST /api/v1/orders`, нажмите **Try it out**, укажите `X-Role` = `client` и `X-Actor` = `Liza`. Вставьте тело запроса ниже и нажмите **Execute**.
2. Скопируйте поле `id` из ответа HTTP 201. Новый заказ имеет статус `draft`.
3. В `POST /api/v1/orders/{order_id}/actions/{action}` укажите полученный UUID, действие `submit` и те же заголовки. Передайте тело `{}`. В ответе HTTP 200 статус изменится на `checking`.
4. Откройте `GET /api/v1/orders/{order_id}/history` для того же заказа. В истории появятся действия `create` и `submit`.

```json
{
  "customer_name": "Лиза",
  "phone": "+79991234567",
  "address": "Новосибирск, ул. Кирова, 10",
  "restaurant_name": "Токио",
  "items": "Сет роллов",
  "amount": 1500,
  "distance_km": 5
}
```

Роли передаются в заголовке `X-Role` и используются для проверки допустимости действий. В учебной модели нет аутентификации. Действие `timeout` выполняет роль `system` вручную, без планировщика.

## Тестирование

Для запуска pytest используйте отдельный проект Compose `rgztests`. Из корня репозитория выполните команды в PowerShell или Bash.

```bash
docker compose -p rgztests up -d --build db
docker compose -p rgztests run --rm migrate
docker compose -p rgztests run --rm -v "./tests:/project/tests:ro" migrate python -m pytest -v -p no:cacheprovider
docker compose -p rgztests down
```

## Модели и правила

- Процесс доставки – [BPMN 2.0](docs/delivery.bpmn) · [PNG](docs/delivery.png)
- Диаграмма состояний заказа – [исходник draw.io](docs/states.drawio) · [PNG](docs/states.png)
- [11 состояний и 21 переход](docs/transitions.md)

## CI/CD

[Конвейер GitHub Actions](.github/workflows/pipeline.yml) запускается при открытии и обновлении pull request в `main` и при отправке изменений в `main`. Параллельно выполняются `lint`, `test` и `build`. Для тестовой базы и развёртывания используется секрет репозитория `POSTGRES_PASSWORD`.

После успешных проверок при push в `main` задача `deploy` временно разворачивает приложение на раннере, проверяет `/health`, создание заказа и действие `submit`, затем удаляет тестовое окружение. Изменения в защищённую ветку `main` вносятся через pull request.
