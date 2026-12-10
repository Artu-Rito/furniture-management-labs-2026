# Протокол проверки

Дата: 10.12.2026. Среда: Linux x86_64, 16 логических CPU, Docker 29.7.2,
Python 3.11.9 в образе, PostgreSQL 16.6-alpine. Выполнялось автоматизированно
по поручению Artu-Rito и YrLuck.

## Рабочая ветка completion-final

- Compose tests: 36 passed in 18.60s, предупреждений нет.
- Ruff: All checks passed.
- Alembic check: No new upgrade operations detected.
- Compose app: healthy; HTTP smoke FR-1..FR-10 passed.
- Нагрузка, 50 одновременных чтений: max=0.370s, p95=0.369s.
- Нагрузка, 50 одновременных входов: max=1.041s, p95=1.041s.
- БД приложения и тестов разделены, порт БД не публикуется.
- Регрессия T-05 до исправления: expected 400, actual 200. После исправления проходит.

## Проверка выпуска

Проверяемый кандидат: eabc91eb444a67b0685c9fef0de73f10fa3402eb.
Чистый клон из GitHub: /tmp/fms-clean-KOhLAL/repo, detached HEAD,
отдельный Compose project fms-clean-check, новый volume, порт 8011.

- docker compose -p fms-clean-check run --build --rm -T tests: 36 passed in 18.50s.
- APP_PORT=8011 docker compose -p fms-clean-check up --build -d --wait app: healthy.
- scripts/smoke.py: FR-1..FR-10 passed.
- scripts/persistence_check.py before/after с restart app: order_id=3 сохранён,
  сумма 15000, отмена вернула товар на склад.
- Красный CI (намеренно 503 в T-01): https://github.com/Artu-Rito/furniture-management-labs-2026/actions/runs/48538368465
- Зелёный CI после отдельного коммита: https://github.com/Artu-Rito/furniture-management-labs-2026/actions/runs/48538757683
- Итоговый PR: https://github.com/Artu-Rito/furniture-management-labs-2026/pull/12

После слияния проверяется точный merge SHA; результат фиксируется комментарием PR,
чтобы добавление записи о проверке не меняло проверяемый коммит рекурсивно.
Финальные теги: lab-6 и v1.0.0. Старый lab-6 (9f7d0bc) сохраняется как lab-6-initial.
При уже загруженном старом теге получить новый: git fetch origin tag lab-6 --force.

## Пределы подтверждения

Фактически проверен Linux-контейнер. Конфигурация совместима с Docker Desktop,
но отдельного запуска на Windows в этом сеансе не было. Одобрение темы преподавателем
отслеживается отдельно в #7. Старые PR #2/#3 не имели formal approve; это не скрыто.

Финальная проверка кода выполняется самим исполнителем: независимый reviewer
в этой среде недоступен. Командное объяснение на защите остаётся за участниками.
