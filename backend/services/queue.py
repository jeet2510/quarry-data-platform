from celery import Celery

from core.config import get_settings

celery_client = Celery("datatrawl-api", broker=get_settings().redis_url)
celery_client.conf.broker_connection_timeout = 3

TASK_NAME = "worker.run_scrape_job"
QUEUE = "scraping"


def enqueue_scrape(job_id: str) -> str:
    result = celery_client.send_task(TASK_NAME, args=[job_id], queue=QUEUE, retry=False)
    return result.id
