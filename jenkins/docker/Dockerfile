# SOLO para probar el Jenkinsfile en local. El Jenkins real (Fase 6,
# module.jenkins) corre en una EC2 provisionada por Terraform, con las
# mismas herramientas instaladas vía user_data.sh / pasos del propio
# pipeline, no con esta imagen.
FROM jenkins/jenkins:lts-jdk17

USER root

RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-pip python3-venv \
      curl unzip gnupg ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Docker CLI (DooD: se monta el socket del host, no se instala un daemon aquí)
RUN install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian bookworm stable" \
       > /etc/apt/sources.list.d/docker.list \
    && apt-get update && apt-get install -y --no-install-recommends docker-ce-cli \
    && rm -rf /var/lib/apt/lists/*

# Node.js 22 (frontend: lint + build)
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

# Terraform
RUN curl -fsSL -o /tmp/terraform.zip https://releases.hashicorp.com/terraform/1.16.5/terraform_1.16.5_linux_amd64.zip \
    && unzip /tmp/terraform.zip -d /usr/local/bin && rm /tmp/terraform.zip

# kubectl
RUN curl -fsSL -o /usr/local/bin/kubectl "https://dl.k8s.io/release/v1.37.3/bin/linux/amd64/kubectl" \
    && chmod +x /usr/local/bin/kubectl

# kustomize (standalone CLI; kubectl trae uno embebido pero el Jenkinsfile
# usa `kustomize edit`, que solo existe en el binario independiente)
RUN curl -fsSL "https://raw.githubusercontent.com/kubernetes-sigs/kustomize/master/hack/install_kustomize.sh" | bash -s -- 5.4.3 /usr/local/bin

# gitleaks
RUN curl -fsSL -o /tmp/gitleaks.tar.gz https://github.com/gitleaks/gitleaks/releases/download/v8.21.2/gitleaks_8.21.2_linux_x64.tar.gz \
    && tar -xzf /tmp/gitleaks.tar.gz -C /usr/local/bin gitleaks && rm /tmp/gitleaks.tar.gz

# trivy (repo APT oficial; más fiable que el script de instalación)
RUN curl -fsSL https://aquasecurity.github.io/trivy-repo/deb/public.key | gpg --dearmor -o /usr/share/keyrings/trivy.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/trivy.gpg] https://aquasecurity.github.io/trivy-repo/deb generic main" \
       > /etc/apt/sources.list.d/trivy.list \
    && apt-get update && apt-get install -y --no-install-recommends trivy \
    && rm -rf /var/lib/apt/lists/*

# aws-cli (solo necesario para la etapa de publicación en ECR contra AWS real)
RUN curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o /tmp/awscliv2.zip \
    && unzip -q /tmp/awscliv2.zip -d /tmp && /tmp/aws/install && rm -rf /tmp/awscliv2.zip /tmp/aws

# semgrep, pip-audit, checkov: en un venv propio (pip3 install directo
# choca con paquetes gestionados por dpkg en esta imagen base).
RUN python3 -m venv /opt/devsecops-venv \
    && /opt/devsecops-venv/bin/pip install --no-cache-dir semgrep pip-audit checkov
ENV PATH="/opt/devsecops-venv/bin:${PATH}"

# El socket de Docker montado desde el host (Docker Desktop) suele
# pertenecer al grupo root dentro del contenedor; se añade jenkins a ese
# grupo para poder construir imágenes sin tener que correr como root.
RUN usermod -aG root jenkins

USER jenkins

RUN jenkins-plugin-cli --plugins \
      git \
      workflow-aggregator \
      pipeline-stage-view \
      timestamper \
      ws-cleanup

COPY --chown=jenkins:jenkins init.groovy.d /usr/share/jenkins/ref/init.groovy.d
ENV JAVA_OPTS="-Djenkins.install.runSetupWizard=false"
