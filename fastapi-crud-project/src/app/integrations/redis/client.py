from redis.asyncio import Redis, from_url

from app.core.config import settings


redis_client: Redis = from_url(
    settings.REDIS_URL.get_secret_value(),
    encoding="utf-8",
    decode_responses=True,
    socket_connect_timeout=5,
    socket_timeout=5,
    health_check_interval=30,
)