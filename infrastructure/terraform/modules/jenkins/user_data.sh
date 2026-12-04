#!/bin/bash
set -euo pipefail

dnf update -y
dnf install -y docker git java-21-amazon-corretto python3-pip unzip

systemctl enable docker --now
usermod -aG docker ec2-user

# AL2023 no monta /tmp sobre disco: es tmpfs limitado al 50% de la RAM
# (visto en real: en una t3.small de 2GB eso son ~957MiB, por debajo del
# umbral de 1GiB que exige el monitor de espacio de Jenkins, que marcaba
# el nodo offline y dejaba todos los builds en cola indefinidamente). Se
# usa el disco raíz (30GB) en vez de RAM también para evitar quedarse sin
# memoria si una build llena /tmp (ya visto antes con pip).
systemctl stop tmp.mount 2>/dev/null || true
systemctl mask tmp.mount
chmod 1777 /tmp

# El backend (pyproject.toml) exige Python >=3.12, pero el "python3" por
# defecto de AL2023 es 3.9. Se instala 3.12 y se fija como alternativa
# por defecto (si no, "python3 -m venv" en el Jenkinsfile usa 3.9 y falla
# con "requires a different Python").
dnf install -y python3.12
alternatives --install /usr/bin/python3 python3 /usr/bin/python3.12 20
alternatives --set python3 /usr/bin/python3.12
python3.12 -m ensurepip --upgrade

# Instalado explícitamente, no asumido: la variante "al2023-ami-minimal-*"
# de Amazon Linux 2023 no trae el agente SSM preinstalado (visto en real:
# la instancia nunca se registraba). El data source de la AMI ya evita esa
# variante, pero esto queda como defensa adicional si eso cambiara.
dnf install -y amazon-ssm-agent
systemctl enable amazon-ssm-agent --now

# Jenkins LTS, repo oficial. AL2023 no trae wget preinstalado (solo curl) —
# usar wget aquí abortaba todo el script por el set -e, antes de llegar a
# instalar Jenkins (visto en el arranque real: "wget: command not found").
curl -fsSL -o /etc/yum.repos.d/jenkins.repo https://pkg.jenkins.io/redhat-stable/jenkins.repo
rpm --import https://pkg.jenkins.io/redhat-stable/jenkins.io-2023.key
dnf install -y jenkins
usermod -aG docker jenkins

# Herramientas DevSecOps que el propio Jenkinsfile invoca directamente en
# el host (no dentro de contenedores): Node.js para frontend, Terraform,
# kubectl/kustomize para desplegar, Gitleaks, Trivy, y aws-cli para ECR.
curl -fsSL https://rpm.nodesource.com/setup_22.x | bash -
dnf install -y nodejs

curl -fsSL -o /tmp/terraform.zip https://releases.hashicorp.com/terraform/1.16.5/terraform_1.16.5_linux_amd64.zip
unzip -o /tmp/terraform.zip -d /usr/local/bin && rm /tmp/terraform.zip

curl -fsSL -o /usr/local/bin/kubectl "https://dl.k8s.io/release/v1.31.14/bin/linux/amd64/kubectl"
chmod +x /usr/local/bin/kubectl

# kustomize (standalone CLI; kubectl trae uno embebido pero el Jenkinsfile
# usa `kustomize edit`, que solo existe en el binario independiente).
curl -fsSL "https://raw.githubusercontent.com/kubernetes-sigs/kustomize/master/hack/install_kustomize.sh" | bash -s -- 5.4.3 /usr/local/bin

curl -fsSL -o /tmp/gitleaks.tar.gz https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz
tar -xzf /tmp/gitleaks.tar.gz -C /usr/local/bin gitleaks && rm /tmp/gitleaks.tar.gz

# Paquete .rpm directo del release de GitHub, no el repo APT/yum de
# aquasecurity: su repo rpm espera un $releasever de RHEL/CentOS (7/8/9),
# no el de Amazon Linux, y falla al resolver la URL.
curl -fsSL -o /tmp/trivy.rpm https://github.com/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_Linux-64bit.rpm
rpm -i /tmp/trivy.rpm && rm /tmp/trivy.rpm

curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o /tmp/awscliv2.zip
unzip -q -o /tmp/awscliv2.zip -d /tmp && /tmp/aws/install && rm -rf /tmp/awscliv2.zip /tmp/aws

# semgrep y checkov en un venv propio: pip install directo choca con
# paquetes gestionados por dnf en esta imagen base (mismo problema ya
# documentado para el Jenkins de pruebas local). Se instalan en dos
# pasos separados, no en un único "pip install semgrep checkov": juntos
# saturan la CPU/RAM del t3.small (resolución de dependencias de checkov
# es muy pesada) y en real llegaron a competir por recursos hasta colgar
# la instancia.
python3 -m venv /opt/devsecops-venv
/opt/devsecops-venv/bin/pip install --no-cache-dir --upgrade pip
/opt/devsecops-venv/bin/pip install --no-cache-dir semgrep
/opt/devsecops-venv/bin/pip install --no-cache-dir checkov
ln -sf /opt/devsecops-venv/bin/semgrep /usr/local/bin/semgrep
ln -sf /opt/devsecops-venv/bin/checkov /usr/local/bin/checkov

systemctl enable jenkins --now
