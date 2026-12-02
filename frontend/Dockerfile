FROM node:22-slim AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf.template /etc/nginx/templates/default.conf.template

# El entrypoint de nginx sustituye por defecto CUALQUIER $VAR en el template,
# incluidas variables propias de nginx como $host o $uri si no se filtra:
# se restringe explícitamente a BACKEND_HOST.
ENV BACKEND_HOST=backend:8000
ENV NGINX_ENVSUBST_FILTER=BACKEND_HOST

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s CMD wget -q -O- http://localhost:8080/ || exit 1
