# Demo — AURA en el EKS real (Fase 10)

Este walkthrough documenta una demo real contra el `aura-staging` desplegado en el EKS de AWS Academy (los mismos pods que dejó en pie el build `aura-pipeline #14`, `SUCCESS`), accedido solo vía `kubectl port-forward` — sin Ingress ni ALB público (ver [ARCHITECTURE.md §3.10](../ARCHITECTURE.md#310-vista-as-built-lo-realmente-desplegado-fase-10)).

![Demo de Smart Chat, Deep Research y Document Compare contra el backend real](demo/aura-demo-document-compare-deep-research.gif)

## Cómo se grabó

```bash
kubectl -n aura-staging port-forward svc/frontend 18200:8080 &
kubectl -n aura-staging port-forward svc/backend 18201:8000 &
```

Frontend real en `http://localhost:18200`, backend real en `http://localhost:18201` (verificado antes con `GET /health` → `{"status":"ok"}`). Ningún login: el frontend de AURA no tiene pantalla de autenticación.

## Qué muestra la grabación

1. **UI real cargada contra el backend real** — Smart Chat, Deep Research y Document Compare, tal como están desplegados en `aura-staging` en este momento (sin documentos indexados en la cuenta).
2. **Deep Research**, pregunta: *"¿Cuáles son las condiciones de cancelación del contrato de arrendamiento?"* → `502 Dependencia de AWS no disponible temporalmente. Reintenta más tarde.`
3. **Smart Chat**, pregunta: *"¿Qué dice la cláusula tercera del contrato?"* → el mismo `502` controlado.

Ambas respuestas son el comportamiento **correcto y esperado**, no un fallo de la demo: esta cuenta de AWS Academy no tiene una Bedrock Knowledge Base real desplegada (bloqueada por una SCP de organización sobre `aoss:CreateSecurityPolicy`, documentado en [ARCHITECTURE.md §3.9](../ARCHITECTURE.md#39-despliegue-real-en-aws-academy-learner-lab--restricciones-propias-de-la-cuenta)). El backend detecta esa dependencia no disponible y devuelve un 502 con un mensaje claro en vez de alucinar una respuesta o devolver un 500 sin explicación — el mismo contrato que verifica en real el framework de `evaluations/` dentro del pipeline (Security Gate 3, Fase 9).

Document Compare, visible en la grabación, refleja lo mismo desde el propio frontend: con 0 documentos `INDEXED` en la cuenta, el panel muestra directamente *"Todavía no hay documentos indexados para comparar"* en vez de dejar elegir una comparación imposible.

## Qué demuestra esto para el portfolio

- El pipeline DevSecOps de Fase 7-9 no es teórico: los pods que sirven esta demo son los que dejó corriendo un build real de Jenkins contra el EKS real.
- El diseño de "evidencia insuficiente" (`has_sufficient_evidence=false`) y el de "dependencia AWS no disponible" (502 controlado) no son solo tests unitarios — se comportan igual en una sesión de navegador real contra infraestructura real.
- La limitación de esta cuenta (sin Knowledge Base real) es una restricción de la plataforma de laboratorio, no del diseño de AURA — el mismo código, en una cuenta AWS sin esa SCP, serviría las respuestas de verdad.
