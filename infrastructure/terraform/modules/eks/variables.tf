variable "cluster_name" {
  type = string
}

variable "kubernetes_version" {
  type    = string
  default = "1.37"
}

variable "private_subnet_ids" {
  type = list(string)
}

variable "kms_key_arn" {
  description = "Clave KMS para cifrar los Secrets de Kubernetes (Checkov CKV_AWS_58)."
  type        = string
}

variable "public_subnet_ids" {
  type = list(string)
}

variable "node_instance_types" {
  type    = list(string)
  default = ["t3.medium"]
}

variable "node_desired_size" {
  type    = number
  default = 2
}

variable "node_min_size" {
  type    = number
  default = 2
}

variable "node_max_size" {
  type    = number
  default = 3
}

variable "node_capacity_type" {
  description = "ON_DEMAND o SPOT para el node group único del clúster compartido (aura-staging y aura-prod corren sobre los mismos nodos, ver ARCHITECTURE.md §3.6). Usar Spot por namespace exigiría un segundo node group con taints/tolerations: queda fuera de esta fase, anotado como mejora futura."
  type        = string
  default     = "ON_DEMAND"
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
