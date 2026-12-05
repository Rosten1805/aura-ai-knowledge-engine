# Clúster EKS multi-AZ. Nodos en subredes privadas; el control plane expone
# endpoint público (para kubectl/CI) y privado (para los propios nodos).

resource "aws_iam_role" "cluster" {
  # AWS Academy Learner Lab exige el prefijo "student-" en el nombre de
  # cualquier rol IAM nuevo, además del permissions boundary.
  name                 = "student-${var.cluster_name}-cluster"
  permissions_boundary = var.permissions_boundary_arn

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "eks.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })

  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "cluster_policy" {
  role       = aws_iam_role.cluster.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSClusterPolicy"
}

# AmazonEKSClusterPolicy no incluye permisos de KMS; sin esto, el cifrado
# de Secrets con encryption_config fallaría al crear el clúster.
resource "aws_iam_role_policy" "cluster_kms" {
  name = "kms-secrets-encryption"
  role = aws_iam_role.cluster.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["kms:DescribeKey", "kms:CreateGrant", "kms:Encrypt", "kms:Decrypt"]
      Resource = var.kms_key_arn
    }]
  })
}

resource "aws_eks_cluster" "this" {
  name     = var.cluster_name
  role_arn = aws_iam_role.cluster.arn
  version  = var.kubernetes_version

  vpc_config {
    subnet_ids = concat(var.private_subnet_ids, var.public_subnet_ids)
    # Endpoint público necesario para que Jenkins/kubectl puedan desplegar
    # sin una VPN o bastión (decisión aceptada y documentada, ver
    # ARCHITECTURE.md §3.8 — CKV_AWS_39/CKV_AWS_38 se excluyen a propósito).
    endpoint_public_access  = true
    endpoint_private_access = true
  }

  # Necesario para usar aws_eks_access_entry/aws_eks_access_policy_association
  # (acceso de Jenkins vía IAM, no vía aws-auth ConfigMap).
  # bootstrap_cluster_creator_admin_permissions se fija explícitamente a su
  # valor por defecto real (true): es un atributo solo de creación — si se
  # deja en null aquí, Terraform ve un diff frente al valor ya existente y
  # fuerza un reemplazo completo del clúster.
  access_config {
    authentication_mode                         = "API_AND_CONFIG_MAP"
    bootstrap_cluster_creator_admin_permissions = true
  }

  # Cifra los Secrets de Kubernetes en reposo con KMS, además del cifrado
  # de disco de etcd que ya aplica EKS por defecto (Checkov CKV_AWS_58).
  encryption_config {
    resources = ["secrets"]
    provider {
      key_arn = var.kms_key_arn
    }
  }

  enabled_cluster_log_types = ["api", "audit", "authenticator", "controllerManager", "scheduler"]

  tags = var.tags

  # El log group se crea antes para fijar su retención: si no existe, EKS
  # lo crearía él solo con retención infinita al activar el logging.
  depends_on = [aws_iam_role_policy_attachment.cluster_policy, aws_cloudwatch_log_group.cluster]
}

#checkov:skip=CKV_AWS_338:14 días basta para depurar en un proyecto de laboratorio; 1 año de retención en CloudWatch tiene un coste de almacenamiento recurrente desproporcionado aquí
resource "aws_cloudwatch_log_group" "cluster" {
  name              = "/aws/eks/${var.cluster_name}/cluster"
  retention_in_days = 14
  kms_key_id        = var.kms_key_arn
  tags              = var.tags
}

resource "aws_iam_role" "node" {
  name                 = "student-${var.cluster_name}-node"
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

resource "aws_iam_role_policy_attachment" "node_worker" {
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSWorkerNodePolicy"
}

resource "aws_iam_role_policy_attachment" "node_cni" {
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKS_CNI_Policy"
}

resource "aws_iam_role_policy_attachment" "node_ecr" {
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryReadOnly"
}

resource "aws_eks_node_group" "default" {
  cluster_name    = aws_eks_cluster.this.name
  node_group_name = "${var.cluster_name}-default"
  node_role_arn   = aws_iam_role.node.arn
  subnet_ids      = var.private_subnet_ids
  instance_types  = var.node_instance_types
  capacity_type   = var.node_capacity_type

  # Sin esto, el grupo de nodos queda fijado para siempre a la versión
  # de Kubernetes/AMI con la que se creó: una subida del plano de
  # control (aws_eks_cluster.version) NO lo actualiza automáticamente,
  # solo afecta a la creación inicial.
  version = var.kubernetes_version

  scaling_config {
    desired_size = var.node_desired_size
    min_size     = var.node_min_size
    max_size     = var.node_max_size
  }

  update_config {
    max_unavailable = 1
  }

  tags = var.tags

  depends_on = [
    aws_iam_role_policy_attachment.node_worker,
    aws_iam_role_policy_attachment.node_cni,
    aws_iam_role_policy_attachment.node_ecr,
  ]
}

# Addons gestionados en vez de dejarlos en su versión por defecto del clúster.
resource "aws_eks_addon" "vpc_cni" {
  cluster_name = aws_eks_cluster.this.name
  addon_name   = "vpc-cni"
}

resource "aws_eks_addon" "coredns" {
  cluster_name = aws_eks_cluster.this.name
  addon_name   = "coredns"
  depends_on   = [aws_eks_node_group.default]
}

resource "aws_eks_addon" "kube_proxy" {
  cluster_name = aws_eks_cluster.this.name
  addon_name   = "kube-proxy"
}

# Necesario para EKS Pod Identity (la alternativa a IRSA que usa este
# proyecto): sin este addon, aws_eks_pod_identity_association no funciona.
resource "aws_eks_addon" "pod_identity" {
  cluster_name = aws_eks_cluster.this.name
  addon_name   = "eks-pod-identity-agent"
}
