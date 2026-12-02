from fastapi import FastAPI

from app.api import chat, documents, health
from app.metrics import PrometheusMiddleware, metrics_response

app = FastAPI(title="AURA - Smart Chat API", version="0.1.0")

app.add_middleware(PrometheusMiddleware)

app.include_router(health.router)
app.include_router(documents.router)
app.include_router(chat.router)


@app.get("/metrics", tags=["health"])
def metrics():
    return metrics_response()
