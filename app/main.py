from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import router


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Database schema is managed by Alembic before the API starts.
    yield


app = FastAPI(title="Reliable Webhooks", version="0.1.0", lifespan=lifespan)
app.include_router(router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}
