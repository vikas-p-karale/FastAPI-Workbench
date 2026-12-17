from fastapi import FastAPI

from app.api.routes.users import router as users_router
from app.core.database import AsyncSessionLocal
from app.core.observability import configure_observability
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
app.include_router(users_router)

SUCCESS_STATUS_CODE = 200
STATUS = "success"
MESSAGE = "API is running successfully 🚀"

@app.get("/", status_code=SUCCESS_STATUS_CODE)
def home() -> dict[str, object]:
    return {
        "status_code": SUCCESS_STATUS_CODE,
        "status": STATUS,
        "message": MESSAGE
    }