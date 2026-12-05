data "aws_caller_identity" "current" {}

locals {
  cluster_name = "aura"
  tags = {
    Project   = "aura"
    ManagedBy = "terraform"
  }
}

# Clave compartida: cifra los Secrets de Kubernetes (EKS) y el bucket de
# documentos. Una sola clave para ambos usos, no una por recurso: en un
# proyecto de laboratorio de una sola cuenta no aporta aislamiento extra
# tener varias, y cada clave KMS adicional tiene un coste fijo mensual.
resource "aws_kms_key" "shared" {
  description             = "AURA - cifrado de Secrets de EKS y del bucket de documentos"
  deletion_window_in_days = 30
  enable_key_rotation     = true
  tags                    = local.tags

  # Política explícita (Checkov CKV2_AWS_64): además del control total de
  # la cuenta vía IAM, se concede a CloudWatch Logs el uso de la clave —
  # sin esto, cifrar los log groups con esta clave (CKV_AWS_158) fallaría,
  # ya que esa integración siempre comprueba la política de recursos de la
  # clave, no solo los permisos IAM del rol que la usa.
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AccountRootFullAccess"
        Effect    = "Allow"
        Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
        Action    = "kms:*"
        Resource  = "*"
      },
      {
        Sid       = "AllowCloudWatchLogs"
        Effect    = "Allow"
        Principal = { Service = "logs.${var.aws_region}.amazonaws.com" }
        Action = [
          "kms:Encrypt*",
          "kms:Decrypt*",
          "kms:ReEncrypt*",
          "kms:GenerateDataKey*",
          "kms:Describe*",
        ]
        Resource = "*"
      },
    ]
  })
}

resource "aws_kms_alias" "shared" {
  name          = "alias/${local.cluster_name}-shared"
  target_key_id = aws_kms_key.shared.key_id
}

module "network" {
  source                   = "../../modules/network"
  name                     = local.cluster_name
  azs                      = var.azs
  eks_cluster_name         = local.cluster_name
  kms_key_arn              = aws_kms_key.shared.arn
  permissions_boundary_arn = var.permissions_boundary_arn
  tags                     = local.tags
}

module "ecr" {
  source = "../../modules/ecr"
  tags   = local.tags
}

module "s3_documents" {
  source               = "../../modules/s3_documents"
  bucket_name          = "aura-documents-${data.aws_caller_identity.current.account_id}"
  cors_allowed_origins = var.cors_allowed_origins
  kms_key_arn          = aws_kms_key.shared.arn
  tags                 = local.tags
}

module "eks" {
  source                   = "../../modules/eks"
  cluster_name             = local.cluster_name
  private_subnet_ids       = module.network.private_subnet_ids
  public_subnet_ids        = module.network.public_subnet_ids
  node_instance_types      = var.node_instance_types
  node_desired_size        = var.node_desired_size
  node_min_size            = var.node_desired_size
  kms_key_arn              = aws_kms_key.shared.arn
  permissions_boundary_arn = var.permissions_boundary_arn
  tags                     = local.tags
}

# Un rol de Pod Identity por namespace: aislamiento de permisos entre
# staging y prod aunque compartan clúster (ARCHITECTURE.md §3.6/§9).
module "pod_identity_staging" {
  source                   = "../../modules/pod_identity"
  cluster_name             = local.cluster_name
  namespace                = "aura-staging"
  documents_bucket_arn     = module.s3_documents.bucket_arn
  kms_key_arn              = aws_kms_key.shared.arn
  permissions_boundary_arn = var.permissions_boundary_arn
  tags                     = local.tags
  depends_on               = [module.eks]
}

module "pod_identity_prod" {
  source                   = "../../modules/pod_identity"
  cluster_name             = local.cluster_name
  namespace                = "aura-prod"
  documents_bucket_arn     = module.s3_documents.bucket_arn
  kms_key_arn              = aws_kms_key.shared.arn
  permissions_boundary_arn = var.permissions_boundary_arn
  tags                     = local.tags
  depends_on               = [module.eks]
}

# Deshabilitado en esta cuenta: OpenSearch Serverless (backend vectorial
# de este módulo) está bloqueado por una SCP explícita a nivel de
# organización de AWS Academy (confirmado al desplegar: "explicit deny in
# a service control policy" sobre aoss:CreateSecurityPolicy). No es un
# problema de permisos del rol/boundary — no hay forma de evitarlo desde
# Terraform. Módulo conservado para desplegar fuera de Academy.
# module "bedrock" {
#   source                   = "../../modules/bedrock"
#   name                     = local.cluster_name
#   documents_bucket_arn     = module.s3_documents.bucket_arn
#   documents_bucket_name    = module.s3_documents.bucket_name
#   kms_key_arn              = aws_kms_key.shared.arn
#   permissions_boundary_arn = var.permissions_boundary_arn
#   tags                     = local.tags
# }

module "alb_controller" {
  source                   = "../../modules/alb_controller"
  cluster_name             = local.cluster_name
  permissions_boundary_arn = var.permissions_boundary_arn
  tags                     = local.tags
  depends_on               = [module.eks]
}

module "jenkins" {
  source                   = "../../modules/jenkins"
  vpc_id                   = module.network.vpc_id
  subnet_id                = module.network.private_subnet_ids[0]
  instance_type            = var.jenkins_instance_type
  ecr_repository_arns      = [for repo in module.ecr.repository_urls : "arn:aws:ecr:${var.aws_region}:${data.aws_caller_identity.current.account_id}:repository/${split("/", repo)[1]}"]
  eks_cluster_arn          = module.eks.cluster_arn
  permissions_boundary_arn = var.permissions_boundary_arn
  tags                     = local.tags
}

# Acceso de Jenkins a la API de Kubernetes del clúster (para los `kubectl
# apply` del pipeline), con una política acotada en vez de admin total.
resource "aws_eks_access_entry" "jenkins" {
  cluster_name  = module.eks.cluster_name
  principal_arn = module.jenkins.role_arn
}

# El SG propio del clúster EKS solo se autoriza a sí mismo (regla por
# defecto nodo<->plano de control): sin esto, Jenkins resuelve el
# endpoint PRIVADO del clúster (tiene private access habilitado) pero la
# conexión se descarta ahí y kubectl se queda colgado en timeout (visto
# en real: "Connection timed out" contra el endpoint HTTPS del EKS).
resource "aws_security_group_rule" "eks_from_jenkins" {
  type                     = "ingress"
  from_port                = 443
  to_port                  = 443
  protocol                 = "tcp"
  security_group_id        = module.eks.cluster_security_group_id
  source_security_group_id = module.jenkins.security_group_id
  description              = "API del plano de control de EKS desde Jenkins"
}

resource "aws_eks_access_policy_association" "jenkins" {
  cluster_name  = module.eks.cluster_name
  principal_arn = module.jenkins.role_arn
  policy_arn    = "arn:aws:eks::aws:cluster-access-policy/AmazonEKSEditPolicy"

  access_scope {
    type = "cluster"
  }

  # Sin esta dependencia explícita, ambos recursos se crean en paralelo (solo
  # comparten atributos de entrada, no una dependencia real de Terraform) y
  # la asociación puede llegar antes de que el access entry esté propagado,
  # fallando con ResourceNotFoundException (visto al desplegar).
  depends_on = [aws_eks_access_entry.jenkins]
}

# Credenciales de admin de Grafana (namespace monitoring, Fase 8): generadas
# por Terraform y guardadas en Secrets Manager en vez de en un fichero local
# o escritas a mano, para que no dependan del scratchpad de una sesión y
# puedan rotarse igual que cualquier otro secreto del proyecto.
resource "random_password" "grafana_admin" {
  length  = 24
  special = false # evita caracteres que compliquen el Secret de Kubernetes o un env var
}

resource "aws_secretsmanager_secret" "grafana_admin" {
  name        = "aura/monitoring/grafana-admin"
  description = "Credenciales de admin de Grafana (namespace monitoring, clúster EKS aura)."
  kms_key_id  = aws_kms_key.shared.arn
  tags        = local.tags
}

resource "aws_secretsmanager_secret_version" "grafana_admin" {
  secret_id = aws_secretsmanager_secret.grafana_admin.id
  secret_string = jsonencode({
    username = "admin"
    password = random_password.grafana_admin.result
  })
}

# Credenciales de admin de Jenkins: la cuenta se creó a mano en el asistente
# de instalación (Fase 7) y no quedaba guardada en ningún sitio gestionado.
# Mismo patrón que Grafana: Terraform genera la contraseña y la guarda en
# Secrets Manager; la cuenta real de Jenkins se actualiza para que coincida
# (fuera de Terraform, vía un script de arranque de Jenkins — Jenkins no es
# un recurso de AWS, no hay un "aws_jenkins_user" que gestionar aquí).
resource "random_password" "jenkins_admin" {
  length  = 24
  special = false
}

resource "aws_secretsmanager_secret" "jenkins_admin" {
  name        = "aura/jenkins/admin"
  description = "Credenciales de admin de Jenkins (instancia EC2, pipeline DevSecOps)."
  kms_key_id  = aws_kms_key.shared.arn
  tags        = local.tags
}

resource "aws_secretsmanager_secret_version" "jenkins_admin" {
  secret_id = aws_secretsmanager_secret.jenkins_admin.id
  secret_string = jsonencode({
    username = "admin"
    password = random_password.jenkins_admin.result
  })
}

# Permite que el propio Jenkins lea su contraseña desde Secrets Manager
# (para aplicarla a su cuenta de admin) sin que nadie tenga que pegarla a
# mano en un comando — mismo patrón de mínimos privilegios que eks_describe.
resource "aws_iam_role_policy" "jenkins_read_own_secret" {
  name = "read-own-admin-secret"
  role = module.jenkins.role_name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadJenkinsAdminSecret"
        Effect   = "Allow"
        Action   = ["secretsmanager:GetSecretValue"]
        Resource = aws_secretsmanager_secret.jenkins_admin.arn
      },
      {
        # El secreto está cifrado con la clave KMS compartida: sin esto,
        # GetSecretValue falla con "Access to KMS is not allowed" aunque el
        # permiso de Secrets Manager ya esté concedido (visto en real).
        Sid      = "DecryptSharedKey"
        Effect   = "Allow"
        Action   = ["kms:Decrypt"]
        Resource = aws_kms_key.shared.arn
      },
    ]
  })
}
