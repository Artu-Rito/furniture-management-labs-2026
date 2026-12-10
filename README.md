# Furniture Management System

Учебный backend мебельной компании. Клиент покупает готовую мебель или оставляет
заявку на изготовление. Менеджер уточняет параметры, назначает стоимость и ведёт заказ.
Команда: Artu-Rito и YrLuck (Настя). Лицензия MIT.

## Запуск

Нужны Git и Docker с Compose v2 (Linux или Docker Desktop на Windows).
Из чистой копии достаточно четырёх команд:

```bash
git clone https://github.com/Artu-Rito/furniture-management-labs-2026.git
cd furniture-management-labs-2026
docker compose run --build --rm -T tests
docker compose up --build app
```

API: http://localhost:8000/docs. Готовность: GET /health -> 200 и {"status":"ok"}.
В Compose есть отдельные PostgreSQL для приложения и тестов. Порт БД наружу не открыт.
Менеджер для локальной демонстрации: manager@example.com / Manager-demo-42.
Это открытые учебные данные. Для другого окружения задать MANAGER_EMAIL,
MANAGER_PASSWORD и DB_PASSWORD в .env **до первого запуска**. APP_PORT меняет порт API.
Seed не меняет пароль уже существующего менеджера и не восстанавливает проданные остатки.

Проверка работающего приложения и остановка:

```bash
docker compose exec -T app python scripts/smoke.py
docker compose down
```

Сценарий smoke создаёт отдельного клиента, заказ и заявку, проверяет роли, обработку
и отменяет покупку, возвращая товар на склад. Документация: [развёртывание](docs/05-deployment.md).

## Проверки

```bash
docker compose config --quiet
docker compose run --build --rm -T tests
docker compose run --rm --no-deps tests ruff check src tests scripts migrations
docker compose run --rm tests alembic check
docker compose exec -T app python scripts/load_check.py
```

Для установки Python-зависимостей вне Docker: Python 3.11, затем
`python -m pip install -r requirements.txt`. Команда `python -m pytest -q`
требует DATABASE_URL отдельной PostgreSQL с именем fms_test и применённых миграций.
Тесты намеренно отказываются очищать рабочую БД.

## Статус требований

| ID | Функция | Приоритет | Состояние / проверка |
|---|---|---|---|
| FR-1 | Готовность API и БД | Обязательно | Реализовано, T-01 |
| FR-2 | Регистрация и вход | Обязательно | Реализовано, T-02 |
| FR-3 | Каталог | Обязательно | Реализовано, T-03 |
| FR-4 | Корзина клиента | Обязательно | Реализовано, T-04, T-05 |
| FR-5 | Оформление заказа | Обязательно | Реализовано, T-06, T-07, T-16, T-17 |
| FR-6 | Индивидуальная заявка | Обязательно | Реализовано, T-09, T-11, T-12 |
| FR-7 | Свои заказы и заявки | Желательно | Реализовано, T-08 |
| FR-8 | Обзор менеджера | Обязательно | Реализовано, T-10 |
| FR-9 | Обработка заявки | Обязательно | Реализовано, T-11, T-12 |
| FR-10 | Статусы заказа | Обязательно | Реализовано, T-13, T-14, T-15 |

Подробные исходные данные, ожидаемые результаты и протокол находятся в
[таблице приёмки](docs/04-testing.md). Граница проекта - HTTP API, без отдельного frontend,
платежей и доставки. Рабочие данные сохраняются в Docker volume.

## Документы

- [Паспорт, структура, план и команда](docs/00-project.md)
- [Требования, сценарии и модели](docs/01-requirements.md)
- [CR-1 и анализ влияния](docs/02-validation.md)
- [Контракт POST /orders](docs/interface-contract.md)
- [Архитектура](docs/03-architecture.md)
- [Тестирование](docs/04-testing.md)
- [Выпуск и демонстрация](docs/05-deployment.md)
- [Аудит лабораторных](docs/06-audit.md)

Изменения принимаются через PR. Теги lab-1..lab-6 фиксируют этапы;
исправления исходного выпуска отражены в отдельном PR и CHANGELOG.
Согласование темы преподавателем отслеживается в issue #7.
