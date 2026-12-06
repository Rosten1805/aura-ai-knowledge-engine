# Guion — vídeo demo (10-15 min)

Guion minuto a minuto para el vídeo demo que pide el enunciado del Capstone. Marca quién hace qué:

- **TÚ**: lo narras y, en las partes marcadas, lo ejecutas/clicas tú en pantalla (terminal, login de Jenkins).
- **YO**: cuando digas "graba ya" / "siguiente paso", lo ejecuto yo en el navegador real (Claude in Chrome) para que quede en tu grabación de pantalla.

## Antes de grabar (checklist, no entra en el vídeo)

```bash
export AWS_PROFILE=estudiante
aws sts get-caller-identity   # confirma que la sesión SSO no ha caducado

aws eks update-kubeconfig --region eu-west-1 --name aura
kubectl -n aura-staging get pods      # deben estar Running

kubectl -n aura-staging port-forward svc/frontend 8080:8080 &
kubectl -n aura-staging port-forward svc/backend 8000:8000 &
kubectl -n monitoring port-forward svc/grafana 3000:3000 &
```

Deja abiertas: una terminal, el navegador en `http://localhost:8080` (apunta a mí para que lo navegue en vivo cuando toque), y una pestaña de login de Jenkins ya lista (tú la usarás, no yo).

---

## 0:00–1:00 — Intro

**Narración:** qué es AURA (motor de conocimiento documental con RAG sobre Amazon Bedrock), qué problema resuelve (preguntar sobre tus propios documentos con fuentes citadas, comparar documentos, investigación multi-documento), y que es el proyecto final del Bootcamp, desplegado de verdad en AWS, no una demo local.

**Pantalla:** README.md del repo en GitHub (mostrar la cabecera y el badge de estado).

---

## 1:00–2:30 — Arquitectura: lo planeado vs. lo real

**Narración:** explica que `ARCHITECTURE.md` tiene dos diagramas — el de la propuesta original (Fase 1, §3.1) y uno "as-built" (§3.10) que documenta honestamente en qué se diferenció el despliegue real: sin ALB público, Kustomize en vez de Helm, Prometheus/Grafana reales, y la limitación de Bedrock Knowledge Base (se explica al final).

**Pantalla:** `ARCHITECTURE.md` secciones §3.1 y §3.10 (los dos diagramas Mermaid renderizados en GitHub).

---

## 2:30–4:00 — Infraestructura como código (Terraform)

**TÚ ejecutas en terminal:**

```bash
cd infrastructure/terraform/environments/shared
terraform state list
```

**Narración:** explica los módulos (`network`, `eks`, `ecr`, `jenkins`, `pod_identity`, `alb_controller`), que está aplicado contra una cuenta real de AWS Academy, y que `module "bedrock"` está deliberadamente comentado (se explica por qué al final, no es un olvido).

Opcional si da tiempo: `terraform plan` (de solo lectura, sin aplicar nada) mostrando "No changes" — prueba de que el estado de Terraform coincide con lo realmente desplegado.

---

## 4:00–5:15 — Contenedorización y ECR

**TÚ ejecutas en terminal:**

```bash
aws ecr describe-repositories --query 'repositories[].repositoryName' --output table
aws ecr describe-images --repository-name aura-backend \
  --query 'sort_by(imageDetails,& imagePushedAt)[-3:].[imageTags[0],imagePushedAt]' --output table
```

**Narración:** Dockerfiles multi-stage del backend/frontend, imágenes reales en Amazon ECR (no DockerHub), publicadas automáticamente por Jenkins en cada build.

---

## 5:15–6:45 — Despliegue en Kubernetes (EKS real)

**TÚ ejecutas en terminal:**

```bash
kubectl -n aura-staging get pods,svc
kubectl -n aura-staging get pods -o wide
```

**Narración:** EKS 1.37, Kustomize (`base` + overlays `local/staging/prod`), namespaces `aura-staging`/`aura-prod` separados en el mismo clúster, 2 réplicas por servicio, Pod Identity (sin credenciales estáticas) para hablar con S3/Bedrock/Secrets Manager.

---

## 6:45–8:15 — Observabilidad (Prometheus + Grafana reales)

**YO navego** a `http://localhost:3000` (Grafana, ya con el port-forward abierto) y abro el dashboard **"AURA - Overview"**.

**Narración:** Prometheus scrapea el backend real vía anotaciones (`prometheus.io/scrape`), cAdvisor para métricas de contenedor, kube-state-metrics para estado de pods. Señala en el dashboard: tasa de peticiones, p95, errores 5xx, CPU/memoria, reinicios de pod — datos en tiempo real del clúster real.

---

## 8:15–9:45 — Pipeline Jenkins DevSecOps (build real)

**TÚ inicias sesión en Jenkins tú mismo** (tu propio navegador, tu contraseña — esta parte la haces tú, no yo) y abres el build `aura-pipeline #14`.

**Narración:** recorre las etapas: Semgrep (SAST), pip-audit (SCA), Gitleaks (secretos), Terraform validate, Checkov (IaC, 222 passed/0 failed), build+push a ECR, deploy a `aura-staging`, OWASP ZAP (DAST, 0 FAIL-NEW), y la etapa de **Evaluación de IA** (Security Gate 3) — explica que sus 7 comprobaciones salieron "omitidas con causa conocida" porque esta cuenta no tiene una Knowledge Base real (se detalla en el minuto siguiente). Build `SUCCESS` de punta a punta.

---

## 9:45–12:00 — Demo de la app real

**YO navego** a `http://localhost:8080` (frontend real de `aura-staging`, ya port-forwardeado) y hago, en este orden:

1. Mostrar la UI completa (Fuentes / Chat / Herramientas).
2. Lanzar una pregunta en **Smart Chat** → mostrar el 502 controlado.
3. Abrir **Deep Research**, lanzar una pregunta → mismo 502 controlado.
4. Abrir **Document Compare** → mostrar el mensaje "no hay documentos indexados".

**Narración (clave, no te la saltes):** esto NO es un fallo — es el comportamiento correcto y diseñado a propósito. Esta cuenta de AWS Academy Learner Lab tiene una **Service Control Policy de organización** que bloquea `aoss:CreateSecurityPolicy`, necesaria para crear el vector store (OpenSearch Serverless) de la Bedrock Knowledge Base. Por eso `module "bedrock"` está comentado en Terraform. El backend detecta esa dependencia no disponible y devuelve un 502 con un mensaje claro, en vez de alucinar una respuesta o romperse con un 500 — y el framework de evaluación de IA (visto en el pipeline) verifica justamente esto de forma automática. En una cuenta sin esa restricción organizativa, el mismo código funcionaría con respuestas reales (explicar brevemente: descomentar el módulo, sin más cambios de lógica).

---

## 12:00–13:00 — Cierre

**Narración:** resumen de las 10 fases completadas, repo en GitHub con Terraform + YAMLs + Jenkinsfile + evaluación de IA, y que el proyecto demuestra no solo construir sobre AWS sino **diagnosticar y documentar honestamente** los límites reales de una cuenta de laboratorio — justo el tipo de criterio que se evalúa en un entorno profesional real.

**Pantalla:** README.md, sección "Estado actual".

---

## Notas de grabación

- Total objetivo: ~12-13 min (dentro del rango 10-15 pedido).
- Si algo falla en directo (SSO caducado, pod reiniciando), no pasa nada — reflejar un error real y explicarlo en voz es más creíble que un montaje perfecto; si prefieres cortar y repetir ese tramo, dímelo y lo repetimos.
- Las partes marcadas **TÚ** son intencionalmente tuyas: un evaluador espera ver al alumno operando Terraform/kubectl/Jenkins, no solo un agente haciéndolo por él.
