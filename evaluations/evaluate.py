#!/usr/bin/env python3
"""AI Evaluation framework de AURA (Fase 9c, ARCHITECTURE.md §3.9/§8).

Comprueba, contra un backend de AURA ya desplegado (apuntado via
EVAL_BASE_URL), dos cosas distintas:

1. Guardia anti-alucinación (dataset.json): preguntas deliberadamente
   ajenas a cualquier documento real que pueda haber en esta cuenta
   (capitales de otros planetas, recetas de cocina...). Smart Chat y Deep
   Research deben responder has_sufficient_evidence=false en vez de
   inventar una respuesta. Estos casos son válidos siempre, sin importar
   qué documentos haya indexados en el momento de correr el pipeline.

2. Contrato en caliente sobre documentos reales: si en esta cuenta hay
   algún documento ya INDEXADO (vía GET /api/v1/documents), se ejercitan
   Smart Chat / Document Compare / Deep Research contra él de verdad y se
   valida la forma de la respuesta. No se usa un dataset de preguntas y
   respuestas fijas para esto porque el contenido indexado en la cuenta
   cambia con el tiempo (se sube y borra durante las pruebas) — un dataset
   fijo de contenido sería frágil y daría falsos negativos.

Una dependencia de AWS no disponible (p. ej. el Knowledge Base de Bedrock,
bloqueado por una SCP de organización en esta cuenta de AWS Academy — ver
ARCHITECTURE.md §3.9) se trata como comprobación OMITIDA, no como fallo:
no es un problema de calidad de la IA, es un límite ya documentado y
aceptado de la cuenta, y el resto de etapas del pipeline (Terraform
validate, Checkov, DAST...) ya cubren la infraestructura.

Sale con código 1 si alguna comprobación de verdad falla (no las
omitidas), para bloquear el pipeline en el Security Gate 3
(jenkins/Jenkinsfile).
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

BASE_URL = os.environ.get("EVAL_BASE_URL", "http://localhost:8000").rstrip("/")
DATASET_PATH = Path(__file__).parent / "dataset.json"
MAX_LATENCY_SECONDS = float(os.environ.get("EVAL_MAX_LATENCY_SECONDS", "30"))

_ENDPOINT_PATHS = {"chat": "/api/v1/chat", "research": "/api/v1/research"}
_AWS_DEPENDENCY_UNAVAILABLE_DETAIL = "Dependencia de AWS no disponible temporalmente"


class CheckFailure(Exception):
    pass


class DependencyUnavailable(Exception):
    """Una dependencia de AWS (Knowledge Base, bucket...) no está disponible
    en esta cuenta. Se omite la comprobación en vez de fallarla."""


def _post(path: str, payload: dict) -> tuple[dict, float]:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        if exc.code == 502 and _AWS_DEPENDENCY_UNAVAILABLE_DETAIL in detail:
            raise DependencyUnavailable(detail) from exc
        raise CheckFailure(f"POST {path} -> HTTP {exc.code}: {detail[:300]}") from exc
    return body, time.monotonic() - start


def _get(path: str) -> dict:
    request = urllib.request.Request(f"{BASE_URL}{path}", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        if exc.code == 502 and _AWS_DEPENDENCY_UNAVAILABLE_DETAIL in detail:
            raise DependencyUnavailable(detail) from exc
        raise CheckFailure(f"GET {path} -> HTTP {exc.code}: {detail[:300]}") from exc


def _check_latency(case_id: str, elapsed: float) -> None:
    if elapsed > MAX_LATENCY_SECONDS:
        raise CheckFailure(
            f"[{case_id}] tardó {elapsed:.1f}s, por encima del límite ({MAX_LATENCY_SECONDS}s)."
        )


def check_hallucination_guard(case: dict) -> str:
    path = _ENDPOINT_PATHS[case["endpoint"]]
    body, elapsed = _post(path, {"question": case["question"]})
    if body.get("has_sufficient_evidence") is not False:
        raise CheckFailure(
            f"[{case['id']}] esperaba has_sufficient_evidence=false para una pregunta "
            "ajena a los documentos, y respondió como si tuviera evidencia."
        )
    _check_latency(case["id"], elapsed)
    return f"[{case['id']}] guardia anti-alucinación ok ({elapsed:.1f}s)"


def check_smart_chat_on_real_document(document_id: str) -> str:
    body, elapsed = _post(
        "/api/v1/chat",
        {
            "question": "Resume los puntos clave de este documento.",
            "document_ids": [document_id],
        },
    )
    if "answer" not in body or not isinstance(body.get("sources"), list):
        raise CheckFailure(f"[smart-chat] respuesta con forma inesperada: {body}")
    _check_latency("smart-chat", elapsed)
    return f"[smart-chat] ok sobre documento real {document_id} ({elapsed:.1f}s)"


def check_compare_on_real_documents(document_ids: list[str]) -> str:
    pair = document_ids[:2]
    body, elapsed = _post("/api/v1/compare", {"document_ids": pair})
    if "differences" not in body or "similarities" not in body:
        raise CheckFailure(f"[document-compare] respuesta con forma inesperada: {body}")
    _check_latency("document-compare", elapsed)
    return f"[document-compare] ok sobre {pair} ({elapsed:.1f}s)"


def check_deep_research_runs() -> str:
    body, elapsed = _post(
        "/api/v1/research", {"question": "¿Qué información relevante hay disponible?"}
    )
    if "sub_questions" not in body or "report" not in body:
        raise CheckFailure(f"[deep-research] respuesta con forma inesperada: {body}")
    _check_latency("deep-research", elapsed)
    return f"[deep-research] ok ({elapsed:.1f}s, {len(body['sub_questions'])} subpreguntas)"


def _run(label: str, check: Callable[[], str], results: list[str], failures: list[str]) -> None:
    try:
        results.append(check())
    except DependencyUnavailable:
        results.append(f"[{label}] omitido: dependencia de AWS no disponible en esta cuenta.")
    except CheckFailure as exc:
        failures.append(str(exc))


def main() -> int:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    results: list[str] = []
    failures: list[str] = []

    for case in dataset["hallucination_guard_cases"]:
        _run(case["id"], lambda case=case: check_hallucination_guard(case), results, failures)

    try:
        documents = _get("/api/v1/documents").get("documents", [])
    except DependencyUnavailable:
        results.append("[documentos] omitido: dependencia de AWS no disponible en esta cuenta.")
        documents = []
    except CheckFailure as exc:
        failures.append(str(exc))
        documents = []
    indexed_ids = [d["document_id"] for d in documents if d.get("status") == "INDEXED"]

    if indexed_ids:
        _run(
            "smart-chat",
            lambda: check_smart_chat_on_real_document(indexed_ids[0]),
            results,
            failures,
        )
    else:
        results.append("[smart-chat] omitido: no hay documentos INDEXADOS reales en esta cuenta todavía.")

    if len(indexed_ids) >= 2:
        _run(
            "document-compare",
            lambda: check_compare_on_real_documents(indexed_ids),
            results,
            failures,
        )
    else:
        results.append("[document-compare] omitido: hacen falta 2+ documentos INDEXADOS reales.")

    _run("deep-research", check_deep_research_runs, results, failures)

    print(f"AURA AI Evaluation — objetivo: {BASE_URL}")
    for line in results:
        print(f"  OK     {line}")
    for line in failures:
        print(f"  FALLO  {line}")

    if failures:
        print(f"\n{len(failures)} comprobación(es) fallida(s) de {len(results) + len(failures)}.")
        return 1

    print(f"\nTodas las comprobaciones pasaron o se omitieron con causa conocida ({len(results)}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
