import os

DATABASE_URL_SYNC = os.environ["DATABASE_URL_SYNC"]
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
FLUSH_EVERY = int(os.getenv("FLUSH_EVERY", "25"))
