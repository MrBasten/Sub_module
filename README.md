## Python: продвинутый уровень  
### Кейс: сервис подписок и платежей

Сервис управления подписками: планы и промокоды, платежи и возвраты, уведомления, автопродление, плюс тестовый платежный шлюз.

## Команда

- Шангин Даниил - архитектура, реализация
- Стенин Констатин - тимлид, тесты, реализация

## Архитектура

Компоненты проекта:

- **FastAPI** — REST API для подписок, планов, промо, платежей, уведомлений  
- **SQLAlchemy + PostgreSQL/SQLite** — хранение пользователей, подписок, транзакций (SQL Lite для тестов)
- **JWT аутентификация** — регистрация и логин  
- **Fake Payment Gateway** — сервис для платежей, работающий через Webhook 
- **Планировщик продлений** — авто-обновление подписок по настраевомуму расписанию 
- **Streamlit UI** — простой интерфейсы для работы с API. 

## Платежи

Платежи обрабатываются через **fake payment gateway**. Сервис получает запрос, симулирует успех/ошибки и шлёт webhook в `POST /payments/webhook`.

## Уведомления

Сервис формирует уведомления по ключевым событиям:

- **payment_success / payment_failed** — результат оплаты  
- **renewal_success / renewal_canceled** — автопродление подписки  
- **subscription_expired / subscription_canceled** — изменение статуса  
- **refund_success** — успешный возврат  

## Запуск

### Полезные порты

- API (FastAPI): http://localhost:8000  
- Fake Gateway (webhook server): http://localhost:8001  
- Streamlit UI: http://localhost:8501  

### Установка зависимостей

``` bash
pip install -r requirements.txt --upgrade  
```

### Запуск сервисов

API
```bash
uvicorn app.main:app --reload  
```

Fake Gateway (webhook)
```bash
python -m app.fake_payment_gateway.webhook_server  
```

Streamlit UI
```bash
streamlit run streamlit_app.py  
```

#### Примечание
Для упрощенния получения прав аминистратора первая созданная учётая запись в БД получает права админа.  