variable "name" {
  description = "Prefijo para nombrar los recursos de red (p. ej. aura-staging)."
  type        = string
}

variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}

variable "azs" {
  description = "Exactamente dos Availability Zones."
  type        = list(string)

  validation {
    condition     = length(var.azs) == 2
    error_message = "La arquitectura de AURA está fijada a 2 AZ (ver ARCHITECTURE.md)."
  }
}

variable "public_subnet_cidrs" {
  type    = list(string)
  default = ["10.0.1.0/24", "10.0.2.0/24"]
}

variable "private_subnet_cidrs" {
  type    = list(string)
  default = ["10.0.11.0/24", "10.0.12.0/24"]
}

variable "kms_key_arn" {
  description = "Clave KMS para cifrar el log group de VPC Flow Logs."
  type        = string
}

variable "eks_cluster_name" {
  description = "Nombre del clúster EKS, para las etiquetas kubernetes.io/cluster/* que necesita el AWS Load Balancer Controller."
  type        = string
}

variable "permissions_boundary_arn" {
  description = "ARN de un permissions boundary IAM a adjuntar a los roles de este módulo (AWS Academy Learner Lab lo exige para poder crear roles; null si no aplica)."
  type        = string
  default     = null
}

variable "tags" {
  type    = map(string)
  default = {}
}
