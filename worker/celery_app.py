from celery import Celery

import config

celery_app = Celery("worker", broker=config.REDIS_URL, include=["tasks"])
celery_app.conf.update(
    task_default_queue="scraping",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=60 * 60,
    task_soft_time_limit=55 * 60,
    broker_connection_retry_on_startup=True,
    timezone="UTC",
)
