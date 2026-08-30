# Reliable Webhooks

Небольшой сервис доставки webhooks с моделью, рассчитанной на реальные сбои: HTTP endpoint получателя может временно не отвечать, воркер может упасть после запроса, одна задача может быть выполнена повторно.

## Что здесь интересно

- **Idempotent event ingestion** через `Idempotency-Key`.
- **Durable delivery state** в PostgreSQL — очередь не является источником истины.
- **At-least-once delivery**: повторная доставка допустима и ожидаема.
- **HMAC SHA-256 signature** каждого webhook.
- **Exponential backoff** между попытками.
- **Concurrent workers** забирают записи через `SELECT ... FOR UPDATE SKIP LOCKED`.
- **Celery + Redis** используются как исполнительный контур, PostgreSQL хранит состояние.
- API, domain/service layer и persistence разделены.

## Архитектура

```text
Client
  │ POST /v1/events + Idempotency-Key
  ▼
FastAPI ───────► PostgreSQL
                  │ events
                  │ subscriptions
                  │ deliveries (source of truth)
                  ▼
             Celery Beat
                  │ finds due deliveries
                  ▼
                Redis
                  ▼
             Celery Worker
                  │ HMAC signed POST
                  ▼
             Consumer API
```

- **Alembic migrations** запускаются отдельным one-shot сервисом перед API.

## Быстрый запуск

```bash
cp .env.example .env
docker compose up --build
```

API: `http://localhost:8000`
Swagger: `http://localhost:8000/docs`

Создать подписку:

```bash
curl -X POST http://localhost:8000/v1/subscriptions \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com/webhooks","secret":"super-secret"}'
```

Отправить событие:

```bash
curl -X POST http://localhost:8000/v1/events \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: order-42-paid' \
  -d '{"type":"order.paid","payload":{"order_id":42}}'
```

## Гарантии

Сервис даёт **at-least-once**, а не exactly-once delivery. Получатель webhook должен дедуплицировать события по `X-Webhook-Event-Id`. Exactly-once между двумя независимыми системами без общего transactional boundary обещать некорректно.

## Проверки

```bash
ruff check .
pytest
```
