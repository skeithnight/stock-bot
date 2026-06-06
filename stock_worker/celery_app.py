import os
from celery import Celery

REDIS_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")

app = Celery(
    "stock_worker",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["stock_worker.tasks"]
)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Jakarta",
    enable_utc=True,
    task_routes={
        "stock_worker.tasks.fetch_market_data": {"queue": "market_data"},
        "stock_worker.tasks.fetch_news": {"queue": "news"},
    },
)

# Optional: Celery beat schedule for automated tasks
app.conf.beat_schedule = {
    'fetch-market-data-daily': {
        'task': 'stock_worker.tasks.fetch_market_data',
        'schedule': 3600.0, # Every hour
    },
}
