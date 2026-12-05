# EC2 de Jenkins: sin par de claves, sin puertos de entrada, administración
# exclusivamente vía AWS Systems Manager Session Manager (ARCHITECTURE.md §2.3/§4).

data "aws_ami" "al2023" {
  most_recent = true
  owners      = ["amazon"]

  # "al2023-ami-*-x86_64" hace match también con la variante
  # "al2023-ami-minimal-*-x86_64", que NO trae el agente SSM preinstalado
  # (visto en real: la instancia nunca se registraba en SSM). Se exige
  # "al2023-ami-20XX." justo después de "ami-" para quedarnos con la AMI
  # estándar. El user_data instala el agente de todos modos como defensa
  # adicional, por si esto cambiara en el futuro.
  filter {
    name   = "name"
    values = ["al2023-ami-20*-x86_64"]
  }
}

resource "aws_iam_role" "jenkins" {
  # AWS Academy Learner Lab exige el prefijo "student-" en el nombre de
  # cualquier rol/instance profile IAM nuevo, además del permissions boundary.
  name                 = "student-${var.name}-role"
  permissions_boundary = var.permissions_boundary_arn

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })

  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.jenkins.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "ecr_push" {
  name = "ecr-push"
  role = aws_iam_role.jenkins.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "AuthToken"
        Effect   = "Allow"
        Action   = ["ecr:GetAuthorizationToken"]
        Resource = "*"
      },
      {
        Sid    = "PushPull"
        Effect = "Allow"
        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:PutImage",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          "ecr:BatchGetImage",
        ]
        Resource = var.ecr_repository_arns
      },
    ]
  })
}

resource "aws_iam_role_policy" "eks_describe" {
  # Solo da acceso al plano de control de AWS para leer el endpoint/CA del
  # clúster ("aws eks update-kubeconfig"), no RBAC dentro de Kubernetes
  # (eso lo da el aws_eks_access_entry en el módulo eks). Sin este permiso
  # "aws eks update-kubeconfig" falla con AccessDenied y kubectl, sin
  # kubeconfig, cae al fallback histórico "localhost:8080" — que en esta
  # instancia es el propio Jenkins (visto en real: el error de kubectl
  # era la página HTML de login de Jenkins, no un error de EKS).
  name = "eks-describe-cluster"
  role = aws_iam_role.jenkins.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "DescribeCluster"
      Effect   = "Allow"
      Action   = ["eks:DescribeCluster"]
      Resource = var.eks_cluster_arn
    }]
  })
}

resource "aws_iam_instance_profile" "jenkins" {
  name = "student-${var.name}-profile"
  role = aws_iam_role.jenkins.name
}

resource "aws_security_group" "jenkins" {
  name        = "${var.name}-sg"
  description = "Jenkins: sin ingreso; solo egreso HTTPS (SSM, ECR, GitHub, registries)"
  vpc_id      = var.vpc_id

  # Solo 443: cubre SSM, ECR, GitHub, PyPI/npm y las APIs de AWS. Sin
  # egress -1/0.0.0.0:0 (Checkov CKV_AWS_382).
  egress {
    description = "HTTPS saliente"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.tags, { Name = "${var.name}-sg" })
}

resource "aws_instance" "jenkins" {
  ami                    = data.aws_ami.al2023.id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.jenkins.id]
  iam_instance_profile   = aws_iam_instance_profile.jenkins.name
  ebs_optimized          = true

  # Sin key_name: no hay par de claves SSH. El único acceso es SSM Session Manager.
  metadata_options {
    http_tokens = "required" # IMDSv2 obligatorio
  }

  root_block_device {
    volume_size = var.root_volume_size_gb
    volume_type = "gp3"
    encrypted   = true
  }

  user_data = file("${path.module}/user_data.sh")

  tags = merge(var.tags, { Name = var.name })

  # El data source usa most_recent = true: sin esto, cualquier AMI de
  # AL2023 nueva publicada por AWS después de crear la instancia fuerza
  # su reemplazo completo en el siguiente terraform plan/apply, aunque el
  # cambio real que se quisiera aplicar sea otro completamente distinto
  # (visto en real: un cambio en el clúster EKS arrastró un reemplazo no
  # solicitado de esta instancia). Una AMI más nueva se adopta a propósito
  # recreando la instancia explícitamente (terraform apply -replace), no
  # como efecto colateral de otro cambio.
  lifecycle {
    ignore_changes = [ami]
  }
}
