from fastapi import FastAPI

from app.core.observability import configure_observability
from app.core.database import AsyncSessionLocal
from app.integrations.redis.client import redis_client

app = FastAPI(
    title="Enterprise API",
    version="1.0.0",
)

configure_observability(
    app=app,
    db_session_factory=AsyncSessionLocal,
    redis_client=redis_client,
)

SUCCESS_STATUS_CODE = 200
STATUS = "success"
MESSAGE = "API is running successfully 🚀"

@app.get("/", status_code=SUCCESS_STATUS_CODE)
def home():
    return {
        "status_code": SUCCESS_STATUS_CODE,
        "status": STATUS,
        "message": MESSAGE
    }