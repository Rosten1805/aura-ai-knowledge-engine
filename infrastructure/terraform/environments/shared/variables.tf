variable "aws_region" {
  type    = string
  default = "eu-west-1"
}

variable "azs" {
  type    = list(string)
  default = ["eu-west-1a", "eu-west-1b"]
}

variable "cors_allowed_origins" {
  description = "Orígenes permitidos para subir documentos vía URL prefirmada (frontend de staging y prod)."
  type        = list(string)
  default     = ["https://staging.aura.internal", "https://aura.example.com"]
}

# AWS Academy deniega ec2:RunInstances lanzado directamente por el rol del
# estudiante salvo con instance types t2/t3(a).micro/small (SCP
# DenyExpensiveEC2Instances, ver memoria de proyecto). Esto no afecta a los
# nodos de EKS (los lanza el service-linked role de EKS), pero sí a esta
# instancia EC2 creada directamente por nuestro Terraform.
variable "jenkins_instance_type" {
  type    = string
  default = "t3.small"
}

variable "node_instance_types" {
  type    = list(string)
  default = ["t3.medium"]
}

variable "node_desired_size" {
  type    = number
  default = 2
}

# AWS Academy Learner Lab exige adjuntar este permissions boundary a
# cualquier rol IAM nuevo o la creación es denegada (ver ARCHITECTURE.md
# y memoria de proyecto: StudentBoundary, confirmado por el mentor del
# bootcamp). Pasar "" o null al desplegar fuera de Academy para omitirlo.
variable "permissions_boundary_arn" {
  type    = string
  default = "arn:aws:iam::921049725767:policy/StudentBoundary"
}
