# IAM para el AWS Load Balancer Controller (gestiona el ALB del Ingress de
# aura-prod). La política oficial es larga y cambia con cada versión del
# controller: en vez de copiarla a mano (riesgo real de transcribirla mal o
# que quede desactualizada), se descarga la versión publicada por el propio
# proyecto, fijada a un tag concreto para que el resultado sea reproducible.

terraform {
  required_providers {
    http = {
      source  = "hashicorp/http"
      version = "~> 3.4"
    }
  }
}

data "http" "alb_controller_policy" {
  url = "https://raw.githubusercontent.com/kubernetes-sigs/aws-load-balancer-controller/${var.controller_version}/docs/install/iam_policy.json"
}

# AWS Academy Learner Lab exige el prefijo "student-" en el nombre de
# cualquier rol/política IAM nueva, además del permissions boundary.
resource "aws_iam_policy" "alb_controller" {
  name   = "student-${var.cluster_name}-alb-controller"
  policy = data.http.alb_controller_policy.response_body
}

resource "aws_iam_role" "alb_controller" {
  name                 = "student-${var.cluster_name}-alb-controller"
  permissions_boundary = var.permissions_boundary_arn

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "pods.eks.amazonaws.com" }
      Action    = ["sts:AssumeRole", "sts:TagSession"]
    }]
  })

  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "alb_controller" {
  role       = aws_iam_role.alb_controller.name
  policy_arn = aws_iam_policy.alb_controller.arn
}

resource "aws_eks_pod_identity_association" "alb_controller" {
  cluster_name    = var.cluster_name
  namespace       = "kube-system"
  service_account = "aws-load-balancer-controller"
  role_arn        = aws_iam_role.alb_controller.arn
}
