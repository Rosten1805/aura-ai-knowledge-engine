# AURA — AI Knowledge Engine

Proyecto final de Bootcamp y pieza de portfolio profesional orientada a los perfiles **Cloud Engineer**, **DevOps Engineer** y **AI Engineer**.

AURA es una plataforma de inteligencia documental: convierte archivos (PDF, DOCX, TXT, Markdown) en conocimiento consultable mediante **Amazon Bedrock** y una arquitectura **RAG** (Retrieval-Augmented Generation), desplegada sobre infraestructura real en AWS con automatización DevSecOps completa.

> **Estado actual: Fases 1–10 completadas — proyecto cerrado.** Smart Chat (backend + frontend) funciona de extremo a extremo contra S3 simulado, en local (Docker Compose) y en un clúster Kubernetes real (`kind`). La infraestructura AWS (VPC, EKS en la última versión con soporte estándar — 1.37 —, ECR, S3, Jenkins, IAM) está **desplegada de verdad** sobre una cuenta real de AWS Academy Learner Lab, con aprobación explícita previa; Bedrock Knowledge Base/OpenSearch Serverless queda bloqueado por una política de organización de esa cuenta y no está desplegado (ver ARCHITECTURE.md §3.9). El pipeline Jenkins DevSecOps (Semgrep, pip-audit, Gitleaks, Checkov, Trivy, OWASP ZAP, evaluación de IA) está **verificado de verdad contra el Jenkins real (EC2) y el EKS real**: build `aura-pipeline #14` completo con `SUCCESS` de punta a punta, incluyendo push de imágenes a ECR, deploy a `aura-staging`, DAST con ZAP contra el frontend real y la evaluación de IA del Security Gate 3 ejecutándose contra el backend real (ver ARCHITECTURE.md §3.9). Observabilidad (Prometheus + Grafana) **desplegada de verdad** en el EKS real, scrapeando métricas reales del backend de `aura-staging` (ver ARCHITECTURE.md §3.9). Document Compare y Deep Research amplían Smart Chat con orquestación LangChain (sin cambios de IAM). La Fase 10 añade un diagrama **as-built** que documenta honestamente en qué se diferencia lo realmente desplegado de la propuesta original (ARCHITECTURE.md §3.10) y una demo grabada contra el `aura-staging` real ([docs/demo.md](docs/demo.md)). El diseño detallado de la arquitectura, los diagramas, el presupuesto y las decisiones técnicas están en [ARCHITECTURE.md](ARCHITECTURE.md).

---

## ¿Qué hace AURA?

- **Gestión documental** — subir, almacenar en S3, indexar y eliminar documentos; consultar el estado de procesamiento.
- **Smart Chat** — preguntar sobre los documentos subidos y recibir respuestas generadas por Bedrock, con las fuentes citadas y reconocimiento explícito de cuándo falta información.
- **Document Compare** — comparar dos documentos para detectar diferencias, coincidencias y posibles contradicciones.
- **Deep Research** — responder preguntas complejas sintetizando evidencia de múltiples documentos en un informe con referencias verificables.
- **AI Evaluation** — medir calidad de recuperación y respuesta, latencia, tokens y coste estimado, y detectar regresiones al cambiar prompts o modelos.

Estas funcionalidades se construyen de forma progresiva: primero el motor RAG (Gestión documental + Smart Chat), y después las capacidades avanzadas.

## Stack tecnológico

| Capa | Tecnología |
|---|---|
| Frontend | React + TypeScript |
| Backend | Python 3.12, FastAPI, Pydantic, Boto3 (LangChain solo donde aporta valor real) |
| IA | Amazon Bedrock (modelo Nova + Titan Embeddings), Bedrock Knowledge Bases, S3 Vectors |
| Infraestructura | Terraform, VPC multi-AZ (2 NAT Gateways), Amazon EKS, ALB, ECR, S3, Secrets Manager, Systems Manager |
| CI/CD | Jenkins (Pipeline as Code) con SAST (Semgrep), SCA (pip-audit), secret scanning (Gitleaks), IaC scanning (Checkov), DAST (OWASP ZAP) y security gates |
| Observabilidad | Prometheus + Grafana + CloudWatch |

Detalle completo de la arquitectura, diagramas (infraestructura, flujo RAG, pipeline DevSecOps), presupuesto estimado y decisiones técnicas: ver [ARCHITECTURE.md](ARCHITECTURE.md).

## Metodología

El proyecto avanza en 10 fases verificables (diseño → backend → motor RAG → frontend → contenedorización → infraestructura AWS → Jenkins → observabilidad → funcionalidades avanzadas → entrega). No se avanza de fase sin verificar lo construido en la anterior. El detalle de cada fase y su estado está en [ARCHITECTURE.md](ARCHITECTURE.md#8-orden-de-implementación-resumen-de-fases).

El proyecto trabaja con tres entornos: **dev** (local, Docker Compose, sin AWS), y **staging**/**prod** como namespaces separados dentro del mismo clúster EKS — detalle completo en [ARCHITECTURE.md §3.6](ARCHITECTURE.md#36-estrategia-de-entornos-dev--staging--prod).

## Ejecutar en local

Sin tocar AWS, con S3 simulado (moto):

```bash
docker compose up -d --build
# frontend: http://localhost:8080  (Nginx hace de proxy a /api, /health, /metrics)
# backend:  http://localhost:8000
```

En local (Docker Compose/`kind`), el chat y la ingesta llaman a Bedrock real y fallan con un 502 controlado si no hay credenciales/Knowledge Base configuradas — comportamiento esperado, ya que Bedrock Knowledge Base no está desplegado en la cuenta de AWS Academy usada para este proyecto (ver ARCHITECTURE.md §3.9). Subida, listado y borrado de documentos funcionan completos contra el S3 simulado.

También hay manifests de Kubernetes (Kustomize) en `kubernetes/`, verificados en un clúster `kind` local — ver [ARCHITECTURE.md §3.7](ARCHITECTURE.md#37-dockerización-y-kubernetes-local--decisiones-y-lecciones-fase-5).

## Operar contra el EKS real

La infraestructura (Terraform en `infrastructure/terraform/environments/shared`) y el despliegue (`kubernetes/overlays/staging` y `.../prod`, aplicados por el pipeline de Jenkins) ya están desplegados de verdad en una cuenta de AWS Academy. Ni `aura-staging` ni `aura-prod` tienen Ingress/ALB público (ver [ARCHITECTURE.md §3.10](ARCHITECTURE.md#310-vista-as-built-lo-realmente-desplegado-fase-10)): todo el acceso es vía `kubectl port-forward`.

```bash
# Apuntar kubectl al clúster EKS real
aws eks update-kubeconfig --region eu-west-1 --name aura

# Ver el estado real de los pods/servicios desplegados
kubectl -n aura-staging get pods,svc
kubectl -n monitoring get pods,svc

# Acceder a la app desplegada en staging
kubectl -n aura-staging port-forward svc/frontend 8080:8080 &
kubectl -n aura-staging port-forward svc/backend 8000:8000 &
# frontend: http://localhost:8080   backend: http://localhost:8000/health

# Acceder al dashboard de Grafana desplegado (credenciales en Secrets Manager,
# secreto "aura/monitoring/grafana-admin" — ver ARCHITECTURE.md §3.9)
kubectl -n monitoring port-forward svc/grafana 3000:3000 &
# http://localhost:3000
```

Para desplegar/actualizar manualmente sin pasar por Jenkins (el pipeline real ya lo hace en su etapa de deploy):

```bash
cd kubernetes/overlays/staging
kubectl apply -k .
```

## Restricciones del proyecto

- No se despliega ni destruye infraestructura en AWS sin aprobación explícita.
- No se inventan precios ni resultados de pruebas: todo coste y toda afirmación de funcionamiento se verifica antes de documentarse.
- Sin credenciales ni secretos permanentes en el repositorio; gestión vía AWS Secrets Manager e IAM de mínimos privilegios.

## Estructura del repositorio

```text
aura-ai-knowledge-engine/
├── backend/            # FastAPI, lógica de negocio, tests
├── frontend/           # React + TypeScript
├── infrastructure/     # Terraform (bootstrap, environments/shared, modules) — ver ARCHITECTURE.md §3.8
├── kubernetes/         # Kustomize: base/ + overlays/{local,staging,prod}
├── jenkins/            # Jenkinsfile y pipeline DevSecOps
├── monitoring/         # Prometheus y Grafana
├── security/           # Políticas y configuración de seguridad
├── evaluations/        # Framework de evaluación de IA
├── docs/               # Diagramas y documentación adicional
├── scripts/            # Automatizaciones (arranque, apagado, utilidades)
└── docker-compose.yml  # entorno dev local, sin AWS
```

## Próximos pasos

Las 10 fases del roadmap están completas. Cualquier nueva acción que genere coste en AWS seguirá pidiendo aprobación explícita antes de ejecutarse.
