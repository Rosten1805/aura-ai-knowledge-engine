# AURA — AI Knowledge Engine

## Documento de Arquitectura Técnica (Fase 1 — Diseño)

**Estado:** Pendiente de aprobación para iniciar Fase 2.
**Región objetivo:** `eu-west-1` (Irlanda), salvo justificación técnica en contra.
**Audiencia:** documento de referencia del propio proyecto — guía todas las fases posteriores y sirve como pieza de portfolio.

---

## 1. Resumen ejecutivo

AURA es una plataforma de inteligencia documental (RAG) sobre AWS que permite subir documentos, indexarlos semánticamente y consultarlos mediante Amazon Bedrock. El proyecto se construye en 10 fases verificables, cada una con entregables probados antes de avanzar. Este documento cierra la Fase 1: valida la propuesta técnica original, corrige incompatibilidades, define la arquitectura definitiva, el MVP, el presupuesto estimado y el orden de implementación.

No se ha creado ningún recurso en AWS. No se ha ejecutado código. Este es un documento de diseño.

---

## 2. Observaciones sobre la propuesta técnica original

Antes de fijar la arquitectura definitiva, se identifican los siguientes puntos que requieren decisión o corrección:

### 2.1 Amazon S3 Vectors + Bedrock Knowledge Bases
Amazon S3 Vectors (almacenamiento vectorial nativo en S3) es una capacidad relativamente nueva y su integración como *vector store* de Bedrock Knowledge Bases debe verificarse en el momento de implementar:
- **Disponibilidad regional**: las capacidades nuevas de AWS suelen lanzarse primero en `us-east-1`. Debe confirmarse disponibilidad en `eu-west-1` antes de la Fase 6. Si no está disponible, la alternativa validada y estable es **OpenSearch Serverless** como vector store de la Knowledge Base (mayor coste fijo) o **Aurora PostgreSQL Serverless v2 con pgvector** (coste más predecible en entornos pequeños).
- **Decisión**: se mantiene S3 Vectors como opción preferente por coste (sin coste base cuando no hay tráfico, frente a OpenSearch Serverless que factura capacidad mínima reservada), con OpenSearch Serverless como plan B documentado. Se verificará disponibilidad real en `eu-west-1` al inicio de la Fase 6, antes de escribir Terraform.

### 2.2 LangChain + boto3 + Bedrock Knowledge Bases: solapamiento
La Knowledge Base de Bedrock ya expone `RetrieveAndGenerate` / `Retrieve` vía boto3 (`bedrock-agent-runtime`), cubriendo chunking, embeddings, recuperación y citación de fuentes de forma nativa. Introducir LangChain para re-implementar ese mismo flujo sería redundancia, no valor.
- **Decisión**: la ingestión y el RAG base (Smart Chat) usan **boto3 directo** contra Bedrock Knowledge Bases. LangChain se reserva para funcionalidades donde sí aporta algo que boto3 no da gratis: orquestación multi-documento en **Document Compare** y **Deep Research** (fases avanzadas), donde se necesita encadenar múltiples llamadas, comparar resultados y sintetizar. Esto respeta la restricción explícita de la propuesta ("LangChain cuando aporte valor real").

### 2.3 NAT Gateway multi-AZ: coste vs. disponibilidad — decisión cerrada: 2 NAT Gateways
Un NAT Gateway por AZ (2 en total) es la práctica recomendada para alta disponibilidad, pero duplica un coste fijo relativamente alto (~0,05 $/h cada uno + procesamiento de datos).
- **Decisión final**: **2 NAT Gateways** (uno por AZ), priorizando fidelidad a un entorno de producción real sobre el ahorro de ~30 €/mes que daría un único NAT. Se acepta el sobrecoste a cambio de eliminar el punto único de fallo de red saliente. Reflejado en el presupuesto de la §6.
- Adicionalmente, se añadirán **VPC Endpoints de Gateway** (S3) y, si el coste lo permite, **Interface Endpoints** (Secrets Manager, ECR, Bedrock) para reducir tráfico por NAT y mejorar la seguridad (tráfico privado sin salir a internet). Esto corrige un supuesto implícito de la propuesta: *ningún servicio AWS gestionado tiene conectividad privada por defecto desde una VPC sin configurar explícitamente el endpoint correspondiente*.

### 2.4 Terraform state locking con `use_lockfile`
`use_lockfile = true` en el backend S3 es una función nativa de Terraform ≥ 1.10 que sustituye el locking vía DynamoDB usando un lockfile dentro del propio bucket S3. Es coherente con el requisito de "no usar DynamoDB".
- **Decisión**: se fija **Terraform ≥ 1.10** como versión mínima del proyecto (se documentará en `infrastructure/terraform/versions.tf` en Fase 6). El bootstrap crea el bucket S3 (versionado + cifrado SSE-S3 o KMS + bloqueo de acceso público) de forma manual/aislada, sin backend remoto para el propio bootstrap (backend local solo para ese estado inicial).

### 2.5 Jenkins con DAST (OWASP ZAP) contra "despliegue temporal"
Requiere un entorno efímero desplegado solo para pruebas de seguridad antes de ir a producción. Esto añade tiempo y coste variable al pipeline.
- **Decisión**: el "despliegue temporal" del pipeline no es un entorno AWS nuevo cada vez, sino el mismo clúster EKS con un **namespace `aura-staging`** separado de `aura-prod`, usando los mismos nodos. ZAP ataca únicamente la URL interna/Ingress de staging. Esto evita multiplicar infraestructura y mantiene el coste controlado. Nunca se lanza ZAP contra producción. Ver estrategia completa de entornos (dev/staging/prod) en §3.6.

### 2.6 Modelo Nova + embeddings en Bedrock
Se confirma la disponibilidad de modelos **Amazon Nova** (generación) y modelos de embeddings de Amazon/Cohere en Bedrock en `eu-west-1`, pero la lista exacta de modelos habilitados por región cambia con el tiempo y requiere **activación manual del acceso al modelo** en la consola de Bedrock antes de poder invocarlo (requisito de habilitación explícito, según restricción de la propuesta). Esto se marcará como **acción manual pendiente del usuario** antes de la Fase 3, no automatizable por Terraform de forma completa en todas las cuentas.

### 2.7 Validación final
No se detectan incompatibilidades bloqueantes. Los puntos anteriores son ajustes de diseño, no contradicciones graves. Se procede con la arquitectura definitiva.

---

## 3. Arquitectura definitiva

### 3.1 Vista de infraestructura AWS

```mermaid
flowchart TB
    subgraph Internet
        User[Usuario / Navegador]
    end

    subgraph AWS["AWS Account - eu-west-1"]
        subgraph VPC["VPC 10.0.0.0/16"]
            IGW[Internet Gateway]

            subgraph AZ_A["AZ a"]
                PubA[Subred pública A]
                PrivA[Subred privada A]
                NatA[NAT Gateway A]
            end
            subgraph AZ_B["AZ b"]
                PubB[Subred pública B]
                PrivB[Subred privada B]
                NatB[NAT Gateway B]
            end

            ALB[Application Load Balancer]

            subgraph EKS["Amazon EKS"]
                NodeA[Managed Node - AZ a]
                NodeB[Managed Node - AZ b]
                PodA[Pods frontend+backend - réplica AZ a]
                PodB[Pods frontend+backend - réplica AZ b]
            end

            EP_S3[VPC Endpoint: S3 Gateway]
            EP_SM[VPC Endpoint: Secrets Manager]
            EP_ECR[VPC Endpoint: ECR]
        end

        ECR[Amazon ECR]
        S3Docs[(S3 - Documentos originales)]
        S3Vec[(S3 Vectors - Índice embeddings)]
        SecretsMgr[Secrets Manager]
        Bedrock[Amazon Bedrock\nNova + Embeddings + Knowledge Bases]
        CW[CloudWatch Logs y Métricas]

        Jenkins[Jenkins en EC2\nInstance Profile]
    end

    User -->|HTTPS| IGW --> ALB
    ALB --> PubA & PubB
    PubA --> PrivA
    PubB --> PrivB
    PrivA --> NodeA
    PrivB --> NodeB
    NodeA --> PodA
    NodeB --> PodB

    PrivA --> NatA --> IGW
    PrivB --> NatB --> IGW

    PodA & PodB -. EKS Pod Identity .-> Bedrock
    PodA & PodB -. EKS Pod Identity .-> S3Docs
    PodA & PodB -. EKS Pod Identity .-> SecretsMgr
    PodA & PodB --> CW

    Bedrock --> S3Vec
    Bedrock --> S3Docs

    EP_S3 -. tráfico privado .- S3Docs
    EP_SM -. tráfico privado .- SecretsMgr
    EP_ECR -. tráfico privado .- ECR

    Jenkins -->|push imagen| ECR
    Jenkins -->|kubectl / helm| EKS
    Jenkins -. terraform plan/apply manual .-> VPC
    ECR --> NodeA
    ECR --> NodeB
```

**Notas de la vista:**
- Los recursos dentro del recuadro `VPC` viven en red privada/pública gestionada por el proyecto; `ECR`, `S3`, `S3 Vectors`, `Secrets Manager`, `Bedrock` y `CloudWatch` son servicios gestionados por AWS, fuera de la VPC, alcanzados por endpoint privado (Gateway/Interface) o por NAT cuando no hay endpoint configurado.
- Jenkins corre en una instancia EC2 independiente (no dentro de EKS), con su propio Instance Profile de IAM, distinto del rol de los pods.

### 3.2 Flujo RAG (Smart Chat)

```mermaid
sequenceDiagram
    participant U as Usuario
    participant API as FastAPI (EKS)
    participant KB as Bedrock Knowledge Base
    participant VEC as S3 Vectors (índice)
    participant LLM as Bedrock - Modelo Nova

    U->>API: POST /chat {pregunta, doc_ids opcional}
    API->>KB: Retrieve(pregunta)
    KB->>VEC: búsqueda semántica (top-k)
    VEC-->>KB: fragmentos relevantes + metadatos
    KB-->>API: fragmentos + score + referencia a documento origen
    alt fragmentos insuficientes / score bajo
        API-->>U: "Información insuficiente en los documentos indexados"
    else contexto suficiente
        API->>LLM: prompt (pregunta + contexto recuperado)
        LLM-->>API: respuesta generada
        API-->>U: respuesta + lista de fuentes citadas
    end
```

### 3.3 Procesamiento documental (ingestión)

```mermaid
flowchart LR
    Upload[Usuario sube PDF/DOCX/TXT/MD] --> Validate{Validación\ntipo, tamaño, contenido}
    Validate -- rechazado --> Err[Error controlado al usuario]
    Validate -- aceptado --> S3[Guardar original en S3 - bucket documentos]
    S3 --> Status1[Estado: PENDIENTE]
    S3 --> Ingest[Bedrock Knowledge Base - Data Source Sync]
    Ingest --> Chunk[Chunking + extracción de texto]
    Chunk --> Embed[Generación de embeddings - Bedrock]
    Embed --> IndexVec[(S3 Vectors - índice)]
    IndexVec --> Status2[Estado: INDEXADO]
    Status2 --> Notify[Disponible para consulta en Smart Chat]
    Ingest -. fallo .-> StatusErr[Estado: ERROR + motivo]
```

### 3.4 Pipeline Jenkins DevSecOps

```mermaid
flowchart TD
    A[1. Checkout] --> B[2. Lint - Ruff + Tests unitarios - Pytest]
    B --> C[3. SAST - Semgrep]
    C --> D[4. SCA - pip-audit]
    D --> E[5. Secret scanning - Gitleaks]
    E --> F[6. Terraform validate/fmt]
    F --> G[7. IaC scan - Checkov]
    G --> H{Security Gate 1\n¿vulnerabilidades críticas?}
    H -- sí --> STOP1[Pipeline detenido]
    H -- no --> I[8. Build imagen Docker]
    I --> J[9. Trivy - escaneo de imagen]
    J --> K{Security Gate 2}
    K -- crítico --> STOP2[Pipeline detenido]
    K -- ok --> L[10. Deploy temporal - namespace staging en EKS]
    L --> M[11. DAST - OWASP ZAP contra staging]
    M --> N[12. Evaluación automatizada de IA - evaluations/]
    N --> O{Security Gate 3\nDAST + eval IA}
    O -- falla --> STOP3[Pipeline detenido + rollback staging]
    O -- ok --> P[14. Push imagen a ECR]
    P --> Q[15. Deploy a EKS - namespace prod, rolling update]
    Q --> R[16. Smoke tests + verificación de rollout]
    R --> S[Pipeline completado]
```

**Separación de responsabilidades:** el pipeline anterior cubre CI + despliegue de aplicación. El despliegue/cambio de **infraestructura** (`terraform plan` / `apply`) se ejecuta en un job Jenkins **separado y manual** (requiere aprobación humana explícita), nunca disparado automáticamente por un commit de aplicación.

### 3.5 Comunicación Kubernetes ↔ servicios AWS

```mermaid
flowchart LR
    subgraph EKS_NS["Namespace aura-prod (misma estructura en aura-staging, 1 réplica)"]
        SA[ServiceAccount aura-backend]
        DeployFE[Deployment frontend React\n2 réplicas, multi-AZ]
        DeployBE[Deployment backend FastAPI\n2 réplicas, multi-AZ]
        CM[ConfigMap - parámetros no sensibles]
        SVC[Service ClusterIP]
        Ing[Ingress - AWS LB Controller]
    end

    PodIdentity[EKS Pod Identity Agent]
    IAMRole[IAM Role - permisos mínimos]

    SA -.asociado.-> PodIdentity
    PodIdentity -.asume.-> IAMRole
    IAMRole -->|s3:GetObject/PutObject| S3[S3 documentos]
    IAMRole -->|bedrock:InvokeModel, Retrieve| BR[Bedrock]
    IAMRole -->|secretsmanager:GetSecretValue| SM[Secrets Manager]
    IAMRole -->|cloudwatch:PutMetricData, logs| CWL[CloudWatch]

    DeployBE --> SVC --> Ing
    DeployFE --> Ing
    CM --> DeployBE
    SA --> DeployBE
```

### 3.6 Estrategia de entornos (dev / staging / prod)

AURA usa tres entornos lógicos, pero no tres copias completas de infraestructura AWS: la separación por namespace dentro del mismo clúster es suficiente para un proyecto de un solo desarrollador y evita multiplicar el coste fijo de EKS y de los NAT Gateways.

```mermaid
flowchart LR
    Dev[Dev - local\nDocker Compose / kind\nsin AWS, sin coste]
    Stg[Staging - namespace aura-staging\nmismo clúster EKS y VPC\n1 réplica, recursos reducidos]
    Prod[Prod - namespace aura-prod\nmismo clúster EKS y VPC\n2 réplicas, multi-AZ]

    Dev -->|PR + merge a main| Stg
    Stg -->|Security Gates + DAST + smoke tests OK| Prod
```

| Entorno | Dónde vive | Propósito |
|---|---|---|
| **Dev** | Local (Docker Compose o `kind`/`minikube`), sin AWS | Iteración rápida, mocks de Bedrock/S3 cuando aplique. Fase 5 del roadmap. |
| **Staging** | Namespace `aura-staging`, mismo clúster EKS y VPC que prod | Destino del despliegue temporal del pipeline; target real de OWASP ZAP y smoke tests antes de promocionar. |
| **Prod** | Namespace `aura-prod`, mismo clúster EKS y VPC | Entorno final: 2 AZ, 2 NAT Gateways, 2 réplicas mínimo por servicio. |

**Trade-off aceptado**: compartir clúster y VPC entre staging y prod no da aislamiento total (un pod mal configurado en staging podría competir por recursos del nodo si los `resources.limits` no están bien puestos; se mitiga con `ResourceQuota`/`LimitRange` por namespace). El aislamiento total exigiría una cuenta AWS independiente por entorno — se documenta como mejora futura, no se implementa ahora porque el coste (un EKS control plane adicional ≈ 73 $/mes, más NAT y ALB) no es proporcional a un proyecto de portfolio de un solo desarrollador.

### 3.7 Dockerización y Kubernetes local — decisiones y lecciones (Fase 5)

Verificado en dos entornos: `docker-compose` (dev individual) y un clúster `kind` real (`kubectl apply -k kubernetes/overlays/local`), ambos con subida, listado y borrado de documentos funcionando de extremo a extremo contra un S3 simulado (moto).

- **El frontend actúa como edge proxy.** El contenedor de Nginx no solo sirve los estáticos: reenvía `/api/`, `/health` y `/metrics` al Service `backend` (`frontend/nginx.conf.template`). Esto simplifica el `Ingress` a una única regla (todo el tráfico va al Service `frontend`) en vez de reglas de path por cada servicio — así está construido el `Ingress` de `aura-prod` (§6.2 más abajo en la propuesta / `kubernetes/overlays/prod/ingress.yaml`).
- **URL prefirmada "firmable" vs. "navegable".** Con S3 real, el endpoint de firma y el endpoint público son el mismo. Contra un S3 simulado en Docker/K8s, el backend resuelve el nombre interno (`moto:5000` o `moto.<namespace>.svc.cluster.local`) pero el navegador del host no. Se resuelve con un **segundo cliente boto3 solo para firmar** (`S3_PRESIGN_ENDPOINT_URL`, apuntando a `http://localhost:5001`), separado del cliente que usa el backend para sus propias llamadas a S3. En AWS real esta variable se deja vacía y no tiene efecto.
- **`MAX_UPLOAD_SIZE_MB` solo se puede aplicar con POST prefirmado, no con PUT.** Se cambió `create_upload_url` de `generate_presigned_url("put_object")` a `generate_presigned_post` con la condición `content-length-range`, para que el límite de tamaño sea real y no configuración muerta.
- **`enableServiceLinks: false` obligatorio.** Kubernetes inyecta variables de entorno al estilo Docker Links por cada Service del namespace (`<SERVICE>_PORT`, etc.). El Service `moto` provocaba que se inyectara `MOTO_PORT=tcp://...`, que colisiona con la variable `MOTO_PORT` que el propio `moto_server` usa para elegir su puerto — el pod entraba en `CrashLoopBackOff`. Se desactiva en todos los Deployments (no solo en `moto`) como higiene general.
- **Idempotencia del `bucket-init`.** Tanto en `docker-compose` como en el `Job` de Kubernetes, crear el bucket falla si ya existe (al repetir `up`/`apply`). Se antepone un `s3api head-bucket` para que el paso sea seguro de repetir.
- **Kustomize `base/` + `overlays/{local,staging,prod}`** en vez de manifiestos duplicados por entorno: los Deployments/Services son únicos; cada overlay aporta su `Namespace`, su `ConfigMap` (vía `configMapGenerator`, sin credenciales estáticas en staging/prod — la autenticación AWS la da EKS Pod Identity) y, en `prod`, el `Ingress` con anotaciones de ALB y el parche de réplicas a 2.
- **Seguridad de los contenedores**: ambos Deployments corren como no-root, con `readOnlyRootFilesystem: true`, capacidades Linux eliminadas (`drop: ["ALL"]`) y `emptyDir` para los directorios que sí necesitan escritura (`/tmp`, y en Nginx también `/var/cache/nginx`, `/var/run`, `/etc/nginx/conf.d`).
- **No probado, por quedar fuera del alcance de esta fase**: Ingress real con AWS Load Balancer Controller (solo existe en EKS) y el ingreso real de Bedrock/Knowledge Base (no hay mock disponible para `bedrock-agent` en moto) — ambos se verificarán en la Fase 6, contra AWS real y con aprobación previa.

### 3.8 Infraestructura AWS con Terraform — decisiones y verificación (Fase 6)

Código completo (`infrastructure/terraform/`), validado primero con `terraform init` + `terraform validate` contra el proveedor AWS real (v5.100.0) sin crear recursos, y desplegado después **de verdad** contra una cuenta real de AWS Academy Learner Lab, con aprobación explícita previa (ver §3.9 para las restricciones propias de esa cuenta y cómo se resolvieron).

- **Un único entorno Terraform (`shared`), no `staging` + `prod`.** La propuesta inicial de este documento (§7, versión anterior) tenía dos carpetas Terraform separadas, lo cual habría creado **dos VPCs y dos clústeres EKS** — exactamente lo contrario de la decisión de §3.6 de compartir un único clúster. Se corrige: Terraform aprovisiona una sola vez la infraestructura AWS compartida (VPC, EKS, ECR, S3, Bedrock, Jenkins); la separación `staging`/`prod` sigue siendo solo de Kubernetes (namespaces, ya hecho en la Fase 5), con un rol de IAM (Pod Identity) distinto por namespace para no perder aislamiento de permisos aunque compartan clúster.
- **S3 Vectors vs. OpenSearch Serverless — resuelto.** La duda que quedó abierta en §2.1 ("verificar disponibilidad real antes de escribir Terraform") se resuelve aquí: el módulo `bedrock` usa **OpenSearch Serverless** como *vector store* de la Knowledge Base, la opción validada y con esquema de Terraform confirmado (`aws_opensearchserverless_collection` + `aws_bedrockagent_knowledge_base` con `storage_configuration.type = "OPENSEARCH_SERVERLESS"`, ambos pasan `terraform validate`). S3 Vectors no se ha probado como backend de Terraform por ser un servicio demasiado reciente para tener confianza en reproducir su esquema de memoria sin una cuenta real contra la que verificarlo; queda como posible migración futura, no como bloqueante.
- **Política de IAM del AWS Load Balancer Controller: descargada, no transcrita.** Es una política larga que cambia con cada versión del controller. En vez de copiarla a mano (riesgo de transcribirla mal o de que quede obsoleta), el módulo `alb_controller` la descarga en el momento del `apply` desde el release oficial de `kubernetes-sigs/aws-load-balancer-controller` fijado a una versión concreta (`data "http"`), para que el resultado sea íntegro y reproducible.
- **Un rol de IAM (Pod Identity) por namespace**, no uno compartido: `module.pod_identity_staging` y `module.pod_identity_prod` crean roles separados aunque ambos namespaces vivan en el mismo clúster, para que un fallo o una fuga en staging no dé acceso automático a los recursos de producción.
- **Acceso de Jenkins al clúster vía EKS Access Entry** con la política `AmazonEKSEditPolicy` (puede desplegar, no administrar el clúster), en vez de acceso de administrador total — mínimos privilegios también para el propio pipeline.
- **Bucket de documentos compartido entre namespaces** (un único `aura-documents-<account-id>`, no uno por entorno): es un proyecto de laboratorio de una sola cuenta, y duplicar el bucket no aporta aislamiento real adicional sobre el que ya dan los roles de IAM separados; si se quisiera aislamiento de datos más estricto en el futuro, se dividiría por prefijo o por bucket separado.
- **`aws_s3_bucket_lifecycle_configuration` exige `filter {}`** incluso para aplicar la regla a todo el bucket — lo señaló el propio `terraform validate` como advertencia (versión del provider que lo hace obligatorio pronto); corregido en el bucket de tfstate del bootstrap.

### 3.9 Despliegue real en AWS Academy Learner Lab — restricciones propias de la cuenta

El `terraform apply` real (bootstrap + `environments/shared`) se ejecutó contra una cuenta de AWS Academy Learner Lab (rol `StudentLabAccess` vía SSO), con autorización explícita previa y coste/alcance revisados antes de aplicar. Esta cuenta impone varias restricciones que no existen en una cuenta AWS normal y que obligaron a cambios reales en el código (no solo teóricos):

- **Permissions boundary obligatorio + prefijo de nombre obligatorio.** La política inline adjunta al rol `StudentLabAccess` solo permite `iam:CreateRole`/`PutRolePolicy`/`AttachRolePolicy`/etc. cuando (a) el rol lleva adjunto un permissions boundary concreto (`StudentBoundary`, gestionado por el mentor del bootcamp) **y** (b) el nombre del recurso IAM empieza literalmente por `student-`. Esto aplica a roles, políticas e instance profiles por igual. Todos los módulos (`network`, `eks`, `bedrock`, `pod_identity`, `jenkins`, `alb_controller`) añaden `permissions_boundary = var.permissions_boundary_arn` y prefijan sus nombres (`aura-cluster` → `student-aura-cluster`, etc.). Diagnosticado leyendo la política real con `aws iam get-role-policy` (solo lectura), no por ensayo y error contra la consola.
- **Bedrock Knowledge Base / OpenSearch Serverless bloqueado a nivel de organización.** `aoss:CreateSecurityPolicy` falla con un **explicit deny en una Service Control Policy** de AWS Organizations — no es un problema de permisos del rol, es un bloqueo total del servicio en esta cuenta. El módulo `bedrock` se mantiene en el código (útil fuera de Academy) pero su instanciación en `environments/shared/main.tf` está comentada; el RAG real contra Bedrock no es demostrable en esta cuenta.
- **EC2 lanzado directamente por el estudiante limitado a instancias pequeñas.** Otra SCP deniega `ec2:RunInstances` salvo `t2.micro`, `t2.small`, `t3.micro`, `t3.small`, `t3a.micro` o `t3a.small` cuando la llamada la hace la sesión del estudiante directamente. No afecta a los nodos de EKS (los lanza el service-linked role del propio EKS, un principal distinto), pero sí a la instancia EC2 de Jenkins, creada directamente por este Terraform — de ahí `jenkins_instance_type = "t3.small"` en vez de `t3.medium`.
- **`access_config.bootstrap_cluster_creator_admin_permissions` debe fijarse explícitamente.** Al añadir `access_config` a un clúster EKS ya existente para habilitar `aws_eks_access_entry` (acceso de Jenkins), dejar ese campo en `null` provoca que Terraform detecte una diferencia frente al valor real (`true`, fijado por AWS en la creación) y **fuerce el reemplazo completo del clúster**. Se fija explícitamente a `true` para que el cambio sea una actualización in-place, no una recreación.

Memoria de estas restricciones (para no tener que re-descubrirlas en una futura sesión): `project_aws_academy_boundary` en el sistema de memoria del proyecto.

**Verificación real del pipeline de Jenkins contra el EKS (no solo contra `kind` local, ver §3.7).** Ejecutar el `Jenkinsfile` real contra la infraestructura real expuso varios problemas que la verificación local (clúster `kind` compartiendo el daemon de Docker del host) nunca podía detectar:

- AL2023 monta `/tmp` como tmpfs al 50% de la RAM (957 MiB en una `t3.small` de 2 GB): por debajo del 1 GiB que exige el monitor de espacio de Jenkins, dejaba el nodo *offline* indefinidamente. Se desmonta el tmpfs y `/tmp` pasa a vivir en el disco raíz (`modules/jenkins/user_data.sh`).
- El `python3` por defecto de AL2023 es 3.9; el backend exige `>=3.12`. Se instala Python 3.12 y se fija como `alternatives` por defecto.
- El Lab de AWS Academy **bloquea el puerto 80 saliente** (solo 443 funciona): el `apt-get update` del `Dockerfile` del backend, que usa el mirror `http://deb.debian.org` por defecto, colgaba en timeout. Se fuerza `https://`.
- El rol IAM de Jenkins necesita `eks:DescribeCluster` (para que `aws eks update-kubeconfig` resuelva el endpoint/CA) **además** del `aws_eks_access_entry` (RBAC dentro del clúster) — son dos permisos independientes, uno de IAM y otro de Kubernetes, y faltaba el primero.
- El security group propio del clúster EKS solo se autoriza a sí mismo (regla por defecto nodo↔plano de control): con el acceso privado al endpoint activado, Jenkins resolvía la IP privada del endpoint pero la conexión se descartaba ahí, dejando `kubectl` colgado en timeout. Se añade una regla de ingreso explícita al SG del clúster desde el SG de Jenkins (puerto 443).
- El overlay `kubernetes/overlays/staging` (a diferencia de `.../local`, pensado para `kind` compartiendo el daemon de Docker) referencia imágenes de ECR: sin publicarlas antes del despliegue, los pods quedaban en `InvalidImageName` con el placeholder `CHANGE_ME` sin sustituir. El `Jenkinsfile` solo hacía ese `docker push`/`kustomize edit set image` para producción, nunca para staging. Se adelanta la publicación en ECR a justo antes del deploy a staging.
- Una variable `KCTX` precalculada en el bloque `environment {}` del `Jenkinsfile` (un ternario dependiente de `params`) quedaba en `null` real en tiempo de ejecución — Jenkins declarativo no evalúa bien expresiones con `params` ahí — y el paso `sh` la interpolaba como el texto literal `"null"` (`kubectl null apply ...`). Se elimina de `environment {}` y se calcula inline en cada paso `sh`.

Con estos fixes, un build real (`aura-pipeline` #9) completó con `SUCCESS` de punta a punta: checkout, Semgrep, pip-audit, Gitleaks, Terraform validate, Checkov, build + push de imágenes a ECR, deploy real a `aura-staging` en el EKS, y OWASP ZAP contra el frontend real (0 `FAIL-NEW`, 9 `WARN-NEW`, 59 `PASS`). `Deploy a producción` y `Smoke tests` se omiten correctamente cuando `DEPLOY_TO_PROD=false`.

**Observabilidad (Fase 8): Prometheus + Grafana desplegados contra el EKS real.** Manifests planos de Kubernetes (no Helm, para no introducir una herramienta nueva en un repo que ya usa Kustomize) en `monitoring/`, aplicados como configuración de plataforma de una sola vez — igual que la creación de los namespaces `aura-staging`/`aura-prod` en la Fase 7, no algo que ejecute el rol IAM limitado del pipeline de Jenkins:

- **Prometheus** descubre objetivos por anotación (`prometheus.io/scrape`/`port`/`path`), sin necesitar el Prometheus Operator ni sus CRDs. El backend (`kubernetes/base/backend-deployment.yaml`) ya lleva esas anotaciones, así que se scrapea automáticamente tanto en `aura-staging` como en `aura-prod` sin configuración por entorno.
- **cAdvisor** se scrapea vía el proxy del API server (`/api/v1/nodes/<nodo>/proxy/metrics/cadvisor`) en vez de desplegar `node-exporter` como DaemonSet aparte — menos piezas, mismo dato (CPU/memoria real por contenedor).
- **kube-state-metrics** (RBAC recortado a los recursos que usa el dashboard: pods, nodes, namespaces, deployments/replicasets/statefulsets/daemonsets) da el estado declarado de los objetos de Kubernetes (fases de pod, reinicios).
- **Grafana** con datasource y dashboard (`AURA - Overview`: tasa de peticiones, p95, errores 5xx, reinicios de pods, CPU/memoria y fases de pod por namespace) provisionados por ConfigMap — nada que configurar a mano tras el despliegue. Credenciales de admin generadas por Terraform (`random_password`) y guardadas en **AWS Secrets Manager** (`aura/monitoring/grafana-admin`, cifrado con la misma clave KMS compartida) como fuente única de verdad; el Secret de Kubernetes del namespace `monitoring` se sincroniza desde ahí, no se escribe a mano ni se guarda en ningún fichero local.
- **Sin exposición pública** (ni Ingress ni ALB nuevos): acceso solo vía `kubectl port-forward`, igual que el acceso a staging para las pruebas de ZAP — consistente con que ni `aura-staging` ni `aura-prod` tienen URL pública todavía.
- **Limitación conocida y aceptada**: Prometheus y Grafana usan `emptyDir`, no un volumen persistente — el clúster no tiene instalado el addon `aws-ebs-csi-driver` (el único `StorageClass` presente, `gp2`, usa el provisioner in-tree de AWS EBS, retirado de Kubernetes en 1.27+, por lo que ya no funciona realmente en este clúster en 1.37). Las métricas se pierden si el pod de Prometheus reinicia; aceptable para un proyecto de laboratorio de un solo desarrollador. Añadir el addon y un `StorageClass` real con provisioner `ebs.csi.aws.com` queda anotado como mejora futura si se quisiera retención real.

**Auditoría de secretos del proyecto y Jenkins en Secrets Manager.** Revisión completa de todo el repo (backend, frontend, Terraform, Kubernetes, `docker-compose`) para localizar cualquier secreto real: el backend no tiene ninguno (toda la autenticación AWS es vía EKS Pod Identity, no credenciales estáticas — `secrets_manager_secret_arns` del módulo `pod_identity` sigue vacío a propósito), y las credenciales `AWS_ACCESS_KEY_ID=testing`/`AWS_SECRET_ACCESS_KEY=testing` del overlay `local`/`docker-compose` son las credenciales dummy estándar de moto, no secretos reales. El único secreto real que quedaba sin gestionar era la cuenta de administrador de Jenkins, creada a mano en el asistente de instalación (Fase 7) y sin guardar en ningún sitio. Se resuelve con el mismo patrón que Grafana: Terraform genera la contraseña (`random_password`) y la guarda en Secrets Manager (`aura/jenkins/admin`); el propio Jenkins obtiene permiso de mínimos privilegios (`secretsmanager:GetSecretValue` + `kms:Decrypt`, ambos scoped a su secreto y a la clave KMS compartida — sin el segundo, el primero falla con `Access to KMS is not allowed` aunque el permiso de Secrets Manager ya esté concedido) para leer su propia contraseña, en vez de que alguien la escriba a mano en un comando. La cuenta real se actualiza ejecutando un script Groovy de arranque de Jenkins (`init.groovy.d`, mecanismo estándar de Jenkins para automatizar configuración al iniciar) que llama a `HudsonPrivateSecurityRealm.createAccount()`; el script se borra después de aplicarse, no queda residente. Verificado con un reinicio real del servicio y login contra la API de Jenkins con la contraseña nueva (200 OK), confirmando además que el job `aura-pipeline` seguía intacto.

**Fase 9: Document Compare, Deep Research y AI Evaluation.** Las tres funcionalidades avanzadas del roadmap, construidas sobre Smart Chat (`app/services/rag.py`) en vez de duplicar su lógica de recuperación+generación:

- **Document Compare** (`POST /api/v1/compare`, `app/services/compare.py`): pide un resumen RAG por documento (una llamada a `RAGEngine.ask` por `document_id`, filtrando la recuperación a ese documento) y sintetiza las similitudes/diferencias con una llamada estructurada a LangChain (`ChatPromptTemplate | chat_model.with_structured_output(...)`). Si ningún documento tiene evidencia suficiente, responde `has_sufficient_evidence=false` sin inventar una comparación.
- **Deep Research** (`POST /api/v1/research`, `app/services/research.py`): descompone la pregunta en 2-5 subpreguntas (salida estructurada de LangChain), resuelve cada una con una llamada RAG independiente (reutilizando `RAGEngine.ask`, con la misma guardia de evidencia insuficiente que Smart Chat) y sintetiza un informe final con una cadena LCEL (`prompt | chat_model | StrOutputParser()`). Esta orquestación multi-llamada — encadenar varias peticiones, comparar resultados, sintetizar — es exactamente el caso de uso para el que la Decisión de Arquitectura de §1 reserva LangChain frente a boto3 directo; Smart Chat, con una sola llamada RAG, no lo necesitaba.
- Ambas funcionalidades reutilizan el modelo (`bedrock_model_arn`, Nova Pro) vía la API Converse de Bedrock Runtime (`langchain-aws` `ChatBedrockConverse`), un servicio distinto (`bedrock-runtime`) del que usa el Knowledge Base (`bedrock-agent-runtime`) para `retrieve`/`retrieve_and_generate`. No hizo falta ningún cambio de IAM: la acción `bedrock:InvokeModel` ya concedida al rol del backend (`modules/pod_identity`) cubre también `Converse`/`ConverseStream` (misma acción de IAM para las cuatro operaciones, según la referencia de autorización de servicio de Bedrock), así que no hubo que tocar Terraform para esta fase.
- **AI Evaluation** (`evaluations/`, enganchado de verdad al Security Gate 3 del `Jenkinsfile`, que hasta ahora era un placeholder sin efecto): un dataset fijo (`dataset.json`) de preguntas deliberadamente ajenas a cualquier documento real ("¿cuál es la capital de Marte?") verifica que Smart Chat/Deep Research respondan `has_sufficient_evidence=false` en vez de alucinar — válido sin importar qué haya indexado en la cuenta en ese momento. Además, `evaluate.py` descubre en caliente (`GET /api/v1/documents`) si existe algún documento ya `INDEXED` real y, si lo hay, ejercita Smart Chat/Document Compare/Deep Research contra él de verdad, comprobando la forma de la respuesta y la latencia. No se usa un dataset de preguntas/respuestas de contenido fijo para esto: el contenido indexado en la cuenta cambia con las pruebas, y un dataset así habría sido frágil. El script es solo `stdlib` (sin dependencias que instalar en el agente de Jenkins) y sale con código 1 si falla cualquier comprobación, bloqueando el pipeline igual que el resto de gates. La etapa `Evaluación de IA` del `Jenkinsfile` expone el backend de `aura-staging` en un puerto local con el mismo patrón de `kubectl port-forward` que usa OWASP ZAP contra el frontend.
**Verificación real del pipeline con la Fase 9 (build `aura-pipeline` real, no solo local).** Disparar un build real contra el Jenkins/EKS reales (vía la propia API de Jenkins, autenticada con las credenciales de Secrets Manager — sin guardar ninguna contraseña en texto plano) expuso cuatro problemas que ni los tests locales ni `ruff` podían detectar, cada uno corregido con un build real de vuelta:

- **`pip-audit` real, no solo local**: `langchain-core>=0.3,<0.4` resolvía 0.3.86, con 2 CVE cuyo parche solo existe en la rama 1.x; y `fastapi<1.0` resuelve por defecto `starlette` 0.52.1, con varios CVE cuyo parche solo existe en la 1.x de `starlette` (fastapi sigue funcionando con ella aunque su propio metadata no la declare). Se suben ambos pines (`langchain-core>=1.2.22,<2.0`, `langchain-aws>=1.2,<2.0`, `starlette>=1.0.1,<2.0`), verificado con una instalación limpia replicando el pipeline (ruff + pytest + pip-audit en verde).
- **Checkov real, dos hallazgos nuevos** desde que existen los secretos de Secrets Manager y el EKS en 1.37 (primer build desde esos cambios): `CKV_AWS_339` es un falso positivo de esta versión de Checkov, cuya lista de versiones EKS "soportadas" está hardcodeada y llega solo hasta 1.35 (`EKSPlatformVersion.py`, confirmado leyendo el propio código del check); `CKV2_AWS_57` (rotación automática de secretos) es un trade-off aceptado igual que el resto de exclusiones ya documentadas — montar una Lambda de rotación es desproporcionado para 2 credenciales de laboratorio que ya se rotan a mano de forma controlada. Ambos añadidos al `--skip-check` con la misma justificación inline que el resto de la lista.
- **`host.docker.internal` no resuelve fuera de un contenedor**: la etapa de evaluación de IA copió el patrón de host usado por el DAST (`host.docker.internal`, necesario porque ZAP corre dentro de un `docker run`), pero `evaluate.py` corre directamente en el agente de Jenkins vía `sh`, sin contenedor de por medio — ahí ese nombre no resuelve (`socket.gaierror`). Se corrige a `localhost`.
- **`ChatBedrockConverse` exige el `provider` cuando `model_id` es un ARN completo**: sin él, falla con un `ValidationError` de pydantic al construirse (visto en el 500 real de `/api/v1/research` y en los logs del pod de `aura-staging`), antes de llegar a hacer ninguna llamada a AWS. Se añade `provider="amazon"` en `get_chat_model()`, con un test de regresión (`test_deps.py`) que lo detecta sin necesitar AWS real — la validación ocurre al construir el objeto.

Con estos cuatro fixes, el build real `aura-pipeline #14` completó con `SUCCESS` de punta a punta: lint+tests, SAST, SCA, secret scanning, Terraform validate, Checkov (222 passed, 0 failed), build+push de imágenes a ECR, deploy real a `aura-staging`, DAST con ZAP (0 `FAIL-NEW`, 9 `WARN-NEW`, 59 `PASS`) y, por primera vez, la evaluación de IA real: las 7 comprobaciones se ejecutaron contra el backend real y todas se resolvieron como **omitidas con causa conocida** (sin Knowledge Base real en esta cuenta, sin documentos `INDEXED` todavía) — ninguna como fallo, confirmando que el Gate 3 distingue correctamente una limitación de cuenta ya documentada de una regresión real de la IA. `Deploy a producción` y `Smoke tests` se omitieron correctamente por `DEPLOY_TO_PROD=false` (no se desplegó nada a `aura-prod` en esta verificación).

**Actualización de versión de Kubernetes del clúster EKS (1.31 → 1.37).** La consola de AWS marcó la versión 1.31 (la de creación inicial del clúster) como fuera de soporte estándar. Se subió el clúster y su node group en seis saltos consecutivos (1.31→1.32→...→1.37), uno por `terraform apply`, verificando tras cada uno que el clúster y el node group quedaran `ACTIVE` en la nueva versión y los nodos `Ready` antes de continuar. 1.37 es, a fecha de esta subida, la versión más reciente con soporte estándar (`aws eks describe-cluster-versions`). Dos riesgos detectados y corregidos antes de aplicar ningún cambio de versión: el `aws_eks_node_group.default` no tenía fijado `version`, por lo que quedaría congelado en la versión de creación mientras el plano de control subía solo; y el `data "aws_ami" "al2023"` de la instancia de Jenkins usa `most_recent = true`, que habría forzado un reemplazo completo de esa instancia (ya configurada y en uso) en el primer `terraform plan` posterior a la publicación de una AMI más reciente de Amazon — sin relación alguna con el cambio de EKS que se quería aplicar. Se corrigen añadiendo `version = var.kubernetes_version` al node group y `lifecycle { ignore_changes = [ami] }` a la instancia de Jenkins.

### 3.10 Vista as-built: lo realmente desplegado (Fase 10)

El diagrama de §3.1 es la **propuesta original de la Fase 1** (ALB público, Bedrock Knowledge Base + S3 Vectors desplegados, namespace `aura-prod` accesible desde internet). Tras las Fases 6-9 contra una cuenta real de AWS Academy, varios de esos puntos no son lo que acabó desplegado de verdad — no por error, sino por las restricciones reales documentadas en §3.9 (SCP de organización, cuenta de laboratorio). Este diagrama separado documenta el estado **as-built** real, sin sustituir el original — el contraste entre ambos es en sí mismo parte del valor de portfolio del proyecto (plan vs. lo que realmente se pudo montar en un Lab de Academy):

```mermaid
flowchart TB
    subgraph Local["Máquina del desarrollador"]
        Dev[kubectl port-forward]
    end

    subgraph AWS["AWS Account - eu-west-1 (AWS Academy Learner Lab)"]
        subgraph VPC["VPC 10.0.0.0/16"]
            subgraph AZ_A["AZ a"]
                PrivA[Subred privada A]
                NatA[NAT Gateway A]
            end
            subgraph AZ_B["AZ b"]
                PrivB[Subred privada B]
                NatB[NAT Gateway B]
            end
            IGW[Internet Gateway]

            subgraph EKS["Amazon EKS 1.37 (Kustomize, sin Helm)"]
                subgraph NS_Staging["namespace aura-staging"]
                    FeS[frontend]
                    BeS[backend]
                end
                subgraph NS_Prod["namespace aura-prod (sin tráfico real)"]
                    FeP[frontend]
                    BeP[backend]
                end
                subgraph NS_Mon["namespace monitoring"]
                    Prom[Prometheus + kube-state-metrics]
                    Graf[Grafana]
                end
            end

            EP_S3[VPC Endpoint: S3 Gateway]
            EP_SM[VPC Endpoint: Secrets Manager]
            EP_ECR[VPC Endpoint: ECR]
        end

        ECR[Amazon ECR]
        S3Docs[(S3 - Documentos originales)]
        SecretsMgr[Secrets Manager]
        BedrockRuntime["Amazon Bedrock Runtime\n(Converse API - Nova Pro)\nDocument Compare / Deep Research"]
        BedrockKB["Bedrock Knowledge Base\nNO DESPLEGADO - bloqueado por SCP\n(ver 3.9)"]
        CW[CloudWatch Logs]
        Jenkins["Jenkins en EC2 t3.small\n(Instance Profile, solo SSM, sin SSH)"]
    end

    Dev -. "port-forward (sin Ingress/ALB público)" .-> FeS
    Dev -. "port-forward" .-> BeS
    Dev -. "port-forward" .-> Graf

    BeS -. EKS Pod Identity .-> BedrockRuntime
    BeS -. EKS Pod Identity .-> S3Docs
    BeS -. EKS Pod Identity .-> SecretsMgr
    BeS -.->|intento bloqueado: 502 controlado| BedrockKB
    BeS --> Prom
    BeP -.->|sin tráfico: DEPLOY_TO_PROD=false| BedrockKB

    PrivA --> NatA --> IGW
    PrivB --> NatB --> IGW

    EP_S3 -. tráfico privado .- S3Docs
    EP_SM -. tráfico privado .- SecretsMgr
    EP_ECR -. tráfico privado .- ECR

    Jenkins -->|push imagen tras cada build| ECR
    Jenkins -->|kustomize + kubectl apply, vía SSM| EKS
    ECR --> NS_Staging
    ECR --> NS_Prod
```

**Diferencias clave frente a la propuesta original (§3.1), todas verificadas contra infraestructura real:**

| Punto | Propuesta original (§3.1) | As-built real |
|---|---|---|
| Acceso a `aura-staging`/`aura-prod` | ALB público + Internet Gateway | Sin Ingress ni ALB: únicamente `kubectl port-forward`, igual que para Grafana (ver §3.9) |
| Bedrock Knowledge Base / S3 Vectors | Desplegado, alimentando Smart Chat | **No desplegado** — bloqueado por una SCP de organización sobre `aoss:CreateSecurityPolicy` (módulo `bedrock` comentado); cualquier llamada que lo necesite responde con un 502 controlado |
| Bedrock para Document Compare/Deep Research | No contemplado (Fase 9 no existía aún) | `bedrock-runtime` (API Converse, `ChatBedrockConverse`) — servicio distinto del anterior, sin bloqueo, reutilizando el mismo rol de Pod Identity |
| Namespace `aura-prod` | Etiquetado "(Público)" | Namespace existe (verificado en Fase 7) pero sin tráfico real ni exposición — `DEPLOY_TO_PROD` permanece en `false` por defecto |
| Orquestación de despliegue | "kubectl / helm" | Exclusivamente **Kustomize** (`base` + `overlays/{local,staging,prod}`), nunca Helm |
| Observabilidad | CloudWatch como servicio principal | Prometheus + Grafana reales en el namespace `monitoring` (Fase 8), CloudWatch como complementario |
| VPC Endpoints (S3 Gateway, Secrets Manager, ECR) | Como se muestra | **Confirmado idéntico** contra el Terraform real (`modules/network/main.tf`) — única parte de §3.1 sin cambios |

---

## 4. Stack tecnológico (confirmado)

| Capa | Tecnología | Notas |
|---|---|---|
| Frontend | React + TypeScript, servido vía Nginx en contenedor | 2 réplicas, multi-AZ, mismo patrón que el backend |
| Backend | Python 3.12, FastAPI, Pydantic v2, Boto3 | LangChain solo en Document Compare / Deep Research |
| IA | Amazon Bedrock (modelo Nova + Titan Embeddings), Bedrock Knowledge Bases, S3 Vectors | OpenSearch Serverless como plan B si S3 Vectors no está disponible en `eu-west-1` |
| Infra | Terraform ≥ 1.10, backend S3 con `use_lockfile = true` | Bootstrap aislado, sin backend remoto; un único entorno `shared` (ver §3.8), módulos validados contra el provider real |
| Orquestación | Amazon EKS (Managed Node Groups, multi-AZ), AWS Load Balancer Controller, manifests con Kustomize (`base` + `overlays/{local,staging,prod}`) | 2 réplicas mínimo por servicio; namespaces `aura-staging` y `aura-prod` en el mismo clúster (ver §3.6); overlay `local` verificado en `kind` (§3.7) |
| CI/CD | Jenkins en EC2 (Instance Profile, sin acceso SSH) | Pipeline as Code (`Jenkinsfile`); administración vía AWS Systems Manager |
| Seguridad del pipeline | Semgrep, pip-audit, Gitleaks, Checkov, Trivy, OWASP ZAP | Gates bloqueantes; **pip-audit** confirmado como herramienta de SCA (no Dependabot, para que el gate bloquee dentro del propio pipeline de Jenkins) |
| Seguridad de infraestructura | IAM de mínimos privilegios, Secrets Manager, Systems Manager, Security Groups + NACLs, cifrado (S3 SSE, EBS con KMS, TLS en tránsito) | |
| Observabilidad | Prometheus + Grafana, CloudWatch | Métricas de negocio (tokens, coste, latencia RAG) además de infraestructura |
| Testing | Pytest, Ruff | Cobertura mínima a definir en Fase 2 |

---

## 5. MVP y funcionalidades posteriores

### MVP (Fases 2–3, objetivo de la primera entrega funcional)
1. Subida de documentos (PDF/DOCX/TXT/MD) a S3 con validación.
2. Ingestión y indexado automático vía Bedrock Knowledge Base + S3 Vectors.
3. Consulta de estado de procesamiento.
4. **Smart Chat**: preguntas sobre documentos, respuesta con fuentes citadas, reconocimiento de información insuficiente.
5. Listado y eliminación de documentos.
6. Tests automatizados del backend (sin AWS real: mocks de boto3 para CI).

### Endpoints principales (orientativos)

| Funcionalidad | Endpoint |
|---|---|
| Subir documento (URL prefirmada) | `POST /api/v1/documents/upload-url` |
| Listar documentos | `GET /api/v1/documents` |
| Eliminar documento | `DELETE /api/v1/documents/{id}` |
| Indexar en la base de conocimiento | `POST /api/v1/documents/{id}/ingest` |
| Preguntas RAG con citas (Smart Chat) | `POST /api/v1/chat` |
| Comparación de documentos (ampliación) | `POST /api/v1/compare` |
| Investigación en profundidad (ampliación) | `POST /api/v1/research` |
| Estado del servicio | `GET /health` |
| Métricas (scraping Prometheus) | `GET /metrics` |

El patrón de subida usa una **URL prefirmada de S3** (`upload-url`) en lugar de enviar el binario a través de FastAPI: el backend genera la URL, el cliente sube directo a S3, y la indexación (`ingest`) se dispara como paso independiente. Esto evita saturar el backend con archivos grandes y permite reintentar la indexación sin volver a subir el documento.

### Post-MVP (orden sugerido)
7. Contenedorización + despliegue local (Fase 5) y en EKS (Fase 6–7) del MVP.
8. Observabilidad básica (Fase 8).
9. **Document Compare** (Fase 9a).
10. **Deep Research** (Fase 9b).
11. **AI Evaluation** framework (Fase 9c) — idealmente antes de dar por cerrado el pipeline DevSecOps, ya que el gate 3 del pipeline depende de él.
12. Entrega final: documentación, diagramas, demo (Fase 10).

---

## 6. Presupuesto estimado — `eu-west-1`

> **Aviso importante:** las siguientes cifras son estimaciones orientativas basadas en tarifas públicas conocidas de AWS para `eu-west-1`, sujetas a cambio. **Antes de desplegar nada real, se verificarán los precios vigentes con la AWS Pricing Calculator y la consola de Bedrock**, especialmente coste por token de los modelos Nova y de embeddings, que cambian con frecuencia y no se inventan aquí. Los importes de Bedrock de la tabla son marcadores de posición pendientes de verificación.

### Escenario A — Laboratorio temporal (pocas horas, ej. 4h de demo/pruebas)

| Recurso | Estimación | Base de cálculo |
|---|---|---|
| EKS clúster (control plane) | ~0,40 $ | 0,10 $/h × 4h |
| 2× EC2 nodos (t3.medium) | ~0,13 $ | ~0,0166 $/h × 2 × 4h (On-Demand, a verificar) |
| 1× EC2 Jenkins (t3.medium) | ~0,07 $ | igual que arriba, 1 instancia |
| ALB | ~0,11 $ | ~0,0225 $/h × 4h + LCU mínimas |
| NAT Gateway (2, uno por AZ) | ~0,40 $ | ~0,045 $/h × 2 × 4h + procesamiento mínimo |
| EBS (nodos, ~40GB) | ~0,02 $ | gp3 prorrateado a 4h |
| S3 (documentos + vectores) | <0,01 $ | volumen mínimo de prueba |
| Bedrock (Nova + embeddings) | **A VERIFICAR** | depende de nº de tokens de las pruebas; no se inventa cifra |
| CloudWatch | ~0,01 $ | logs mínimos |
| **Total aproximado (sin Bedrock)** | **≈ 1,15 $ por sesión de 4h** | |

### Escenario B — Funcionamiento continuo 30 días

| Recurso | Estimación mensual | Base de cálculo |
|---|---|---|
| EKS control plane | ~73,00 $ | 0,10 $/h × 730h |
| 2× EC2 nodos (t3.medium, On-Demand) | ~24,20 $ | 0,0166 $/h × 2 × 730h |
| 1× EC2 Jenkins (t3.medium) | ~12,10 $ | igual, 1 instancia (parar fuera de horario reduce esto) |
| ALB | ~16,43 $ + LCU | 0,0225 $/h × 730h, LCU según tráfico real |
| NAT Gateway (2, uno por AZ) | ~65,70 $ + datos | 0,045 $/h × 2 × 730h + 0,045 $/GB procesado |
| EBS (gp3, ~40GB × 3 instancias) | ~9,60 $ | ~0,08 $/GB-mes × 120GB |
| S3 estándar (documentos) | ~0,02 $/GB-mes | volumen bajo en fase de desarrollo |
| S3 Vectors | **A VERIFICAR** | servicio nuevo, tarifa a confirmar en consola |
| Bedrock (Nova + embeddings) | **A VERIFICAR** | depende del volumen real de consultas y tokens |
| CloudWatch (logs + métricas) | ~5–10 $ | estimación conservadora, uso moderado |
| Transferencia de datos saliente | ~5–15 $ | depende de tráfico; demo con tráfico bajo |
| **Total aproximado (sin Bedrock/S3 Vectors)** | **≈ 205–230 $/mes** | Sube ~30 $/mes respecto a un único NAT, a cambio de eliminar el punto único de fallo de red saliente (decisión §2.3) |

### Medidas de optimización de coste
- Para una sesión de laboratorio puntual especialmente sensible al coste, se puede bajar temporalmente a 1 solo NAT Gateway asumiendo el riesgo de disponibilidad documentado en §2.3; el entorno de referencia del proyecto mantiene 2.
- Apagar Jenkins y los nodos EKS fuera de horario de trabajo mediante script (`scripts/`) que escale a 0 el Node Group y detenga la instancia EC2 de Jenkins.
- Usar instancias **Spot** para el Node Group de `aura-staging` (no para producción si se quiere SLA, pero aceptable en un portfolio).
- Definir `terraform destroy` documentado y controlado para desmontar todo el laboratorio al finalizar una sesión de pruebas (nunca automático, siempre con aprobación explícita, según §9 de restricciones).
- Activar lifecycle policies en S3 para documentos de prueba (expiración automática).
- Presupuestos y alarmas de AWS Budgets configurados en Fase 6 antes del primer despliegue real.

---

## 7. Estructura del repositorio (confirmada)

Se adopta la estructura propuesta, sin cambios sustanciales:

```text
aura-ai-knowledge-engine/
├── backend/
│   ├── app/
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/              # React + TypeScript
├── infrastructure/
│   └── terraform/
│       ├── bootstrap/         # crea el bucket de tfstate; backend local, sin DynamoDB
│       ├── environments/
│       │   └── shared/        # LA infraestructura AWS (1 VPC, 1 EKS...): staging y prod
│       │                      # son namespaces de Kubernetes, no entornos Terraform separados
│       │                      # (ver §3.6 — dos Terraform envs habrían creado dos VPCs/clústeres)
│       └── modules/           # network, eks, ecr, s3_documents, bedrock, pod_identity,
│                              # jenkins, alb_controller
├── kubernetes/            # Kustomize: base/ + overlays/{local,staging,prod}
│   ├── base/              # Deployments, Services, ServiceAccounts (genéricos)
│   └── overlays/
│       ├── local/         # namespace aura-local, moto+bucket-init incluidos, sin Ingress
│       ├── staging/       # namespace aura-staging, sin Ingress (interno)
│       └── prod/          # namespace aura-prod, 2 réplicas, Ingress ALB
├── jenkins/
│   └── Jenkinsfile
├── monitoring/
│   ├── prometheus/
│   └── grafana/
├── security/
├── evaluations/
├── docs/
│   └── diagrams/          # fuentes Mermaid y, si procede, draw.io
├── scripts/
├── docker-compose.yml      # entorno dev local (sin AWS)
├── .gitignore
└── README.md
```

El entorno **dev** vive en `docker-compose.yml` (local, sin AWS); **staging** y **prod** son namespaces del mismo clúster EKS, parametrizados por carpeta en Terraform y Kubernetes (ver §3.6).

---

## 8. Orden de implementación (resumen de fases)

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Diseño, arquitectura, costes, estructura | Hecho |
| 2 | Backend FastAPI, endpoints, modelos, validaciones, tests | Hecho — Smart Chat (documentos + chat), 18 tests, lint limpio |
| 3 | Motor RAG: Bedrock, ingestión, embeddings, recuperación, generación, fuentes | Hecho (código); pendiente de probar contra una Knowledge Base real en AWS |
| 4 | Frontend básico | Hecho — subida, listado/borrado y chat verificados en navegador contra S3 real (moto) |
| 5 | Dockerización + Kubernetes local | Hecho — imágenes Docker, `docker-compose` y overlay `local` desplegados y probados en un clúster `kind` real (ver §3.7) |
| 6 | Infraestructura AWS (Terraform) | **Hecho y desplegado de verdad** en una cuenta real de AWS Academy Learner Lab (VPC, EKS en la última versión con soporte estándar — 1.37 —, node group, ECR, S3, Jenkins EC2, IAM, Pod Identity) — ver §3.8/§3.9. Bedrock/OpenSearch Serverless queda bloqueado por una SCP de la organización (fuera de nuestro control) y no está desplegado en esta cuenta |
| 7 | Jenkins DevSecOps | **Hecho y verificado de verdad** contra el Jenkins real (EC2) y el EKS real: pipeline completo ejecutado de punta a punta (checkout, Semgrep, pip-audit, Gitleaks, Terraform validate, Checkov, build+push a ECR, deploy a `aura-staging`, OWASP ZAP contra el frontend real) con `SUCCESS` — ver §3.9 |
| 8 | Observabilidad | **Hecho y desplegado de verdad** contra el EKS real: Prometheus + kube-state-metrics + Grafana en el namespace `monitoring`, scrapeando el backend real de `aura-staging` (métricas de negocio vía `/metrics`) y cAdvisor de los nodos — ver §3.9 |
| 9 | Document Compare, Deep Research, AI Evaluation | **Hecho y verificado de verdad** con un build real (`aura-pipeline #14`, `SUCCESS` de punta a punta): `/api/v1/compare` y `/api/v1/research` orquestados con LangChain sobre el Smart Chat existente (sin cambios de IAM), y `evaluations/` enganchado de verdad al Security Gate 3 del pipeline — ver §3.9 |
| 10 | Entrega final | **Hecho** — diagrama as-built añadido (§3.10, contraste explícito con la propuesta original de §3.1), demo grabada contra el `aura-staging` real (`docs/demo.md`), y repaso de consistencia en README/ARCHITECTURE.md |

No se avanzará de fase sin aprobación explícita del usuario, conforme a la restricción general del proyecto.

---

## 9. Riesgos identificados y mitigación

| Riesgo | Mitigación |
|---|---|
| S3 Vectors no disponible/estable en `eu-west-1` al llegar a Fase 6 | Verificar antes de escribir Terraform; fallback a OpenSearch Serverless documentado en §2.1 |
| Coste de Bedrock no verificable de antemano | No se inventan precios; se mide con pruebas controladas y de bajo volumen antes de escalar |
| Acceso a modelos Bedrock no habilitado por defecto | Acción manual del usuario en consola, documentada como prerequisito de la Fase 3 |
| Namespaces `aura-staging` y `aura-prod` comparten clúster/VPC (sin aislamiento total) | `ResourceQuota`/`LimitRange` por namespace; aislamiento total por cuenta AWS independiente documentado como mejora futura, no implementado por coste (ver §3.6) |
| ZAP contra entorno incorrecto | Namespace `staging` aislado, nunca contra producción ni contra endpoints fuera del clúster del proyecto |
| Secretos en código | Secrets Manager + IAM de mínimos privilegios + Gitleaks en pipeline como red de seguridad adicional |

---

## 10. Próximo paso

Este documento cierra la Fase 1. Para continuar con la **Fase 2 (Backend)** se necesita tu aprobación explícita sobre:
1. Las decisiones de los §2.1–2.6 (correcciones a la propuesta original).
2. El MVP definido en §5.
3. Que el presupuesto de Bedrock/S3 Vectors quede pendiente de verificación real antes de desplegar (no se inventan tarifas).

Con tu aprobación, se inicia la Fase 2: definición de endpoints FastAPI, modelos Pydantic y estructura de tests, sin tocar AWS todavía.
