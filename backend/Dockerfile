FROM python:3.12-slim AS base

# Parches de seguridad del SO base (encontrado por Trivy en el pipeline:
# libzstd1 traía una vulnerabilidad HIGH ya corregida en el repositorio
# de Debian, pero nunca se instalaba porque esta imagen no actualizaba
# nada tras el FROM).
# El Lab de AWS Academy bloquea el puerto 80 saliente (confirmado: HTTPS
# funciona, HTTP da timeout) y el mirror de deb.debian.org de esta imagen
# usa http:// por defecto — se fuerza https:// para que apt pueda salir.
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml ./
COPY app ./app

RUN pip install --no-cache-dir .

RUN useradd --create-home --uid 1000 appuser
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
