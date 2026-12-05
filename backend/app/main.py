from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import chat, compare, documents, health, research
from app.config import get_settings
from app.metrics import PrometheusMiddleware, metrics_response

app = FastAPI(title="AURA - Smart Chat API", version="0.1.0")

app.add_middleware(PrometheusMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _aws_error_handler(request: Request, exc: Exception) -> JSONResponse:
    # Nunca se devuelve el detalle de boto3/AWS al cliente: puede filtrar
    # nombres de recursos, buckets, cuentas o parámetros de configuración.
    # Se registra en el log del servidor (stdout -> CloudWatch) y se
    # responde con un 502 genérico. Cubre tanto errores devueltos por AWS
    # (ClientError) como errores de botocore antes de llegar a la red
    # (BotoCoreError: ParamValidationError, NoCredentialsError, ...), por
    # ejemplo si la Knowledge Base todavía no está configurada.
    print(f"AWS error: {exc}")  # noqa: T201 - sustituido por logging estructurado en Fase 8
    return JSONResponse(
        status_code=502,
        content={"detail": "Dependencia de AWS no disponible temporalmente. Reintenta más tarde."},
    )


app.add_exception_handler(ClientError, _aws_error_handler)
app.add_exception_handler(BotoCoreError, _aws_error_handler)


app.include_router(health.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(compare.router)
app.include_router(research.router)


@app.get("/metrics", tags=["health"])
def metrics():
    return metrics_response()
