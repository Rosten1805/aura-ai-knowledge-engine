# Rol de IAM que usa el backend vía EKS Pod Identity (no IRSA, no claves
# estáticas): permisos mínimos sobre S3 (solo el bucket de documentos),
# Bedrock (Knowledge Base + modelo) y Secrets Manager (solo los secretos
# de la app).

resource "aws_iam_role" "backend" {
  # AWS Academy Learner Lab exige el prefijo "student-" en el nombre de
  # cualquier rol IAM nuevo, además del permissions boundary.
  name                 = "student-${var.cluster_name}-${var.namespace}-backend"
  permissions_boundary = var.permissions_boundary_arn

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "pods.eks.amazonaws.com"
      }
      Action = ["sts:AssumeRole", "sts:TagSession"]
    }]
  })

  tags = var.tags
}

resource "aws_iam_role_policy" "backend" {
  name = "app-permissions"
  role = aws_iam_role.backend.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat(
      [
        {
          Sid    = "DocumentsBucket"
          Effect = "Allow"
          Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"]
          Resource = [
            var.documents_bucket_arn,
            "${var.documents_bucket_arn}/*",
          ]
        },
        {
          # El bucket de documentos cifra por defecto con KMS (no SSE-S3):
          # sin esto, cualquier GetObject/PutObject del backend fallaría.
          Sid      = "DocumentsBucketKms"
          Effect   = "Allow"
          Action   = ["kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey"]
          Resource = var.kms_key_arn
        },
        {
          Sid    = "BedrockRAG"
          Effect = "Allow"
          Action = [
            "bedrock:InvokeModel",
            "bedrock:Retrieve",
            "bedrock:RetrieveAndGenerate",
            "bedrock:StartIngestionJob",
            "bedrock:GetIngestionJob",
          ]
          # Bedrock no admite scoping por recurso tan fino como S3; se acepta
          # "*" aquí y se compensa con el resto de controles (namespace
          # separado, Secrets Manager con mínimos privilegios, red privada).
          Resource = "*"
        },
      ],
      length(var.secrets_manager_secret_arns) > 0 ? [{
        Sid      = "SecretsManager"
        Effect   = "Allow"
        Action   = ["secretsmanager:GetSecretValue"]
        Resource = var.secrets_manager_secret_arns
      }] : []
    )
  })
}

resource "aws_eks_pod_identity_association" "backend" {
  cluster_name    = var.cluster_name
  namespace       = var.namespace
  service_account = var.service_account_name
  role_arn        = aws_iam_role.backend.arn
}
