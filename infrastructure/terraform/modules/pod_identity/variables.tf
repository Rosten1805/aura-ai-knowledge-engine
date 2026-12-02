variable "cluster_name" {
  type = string
}

variable "namespace" {
  description = "Namespace de Kubernetes (aura-staging o aura-prod)."
  type        = string
}

variable "service_account_name" {
  type    = string
  default = "aura-backend"
}

variable "documents_bucket_arn" {
  type = string
}

variable "kms_key_arn" {
  description = "Clave KMS con la que se cifra el bucket de documentos."
  type        = string
}

variable "secrets_manager_secret_arns" {
  description = "ARNs de los secretos de Secrets Manager que puede leer el backend. Vacío al principio; se completa cuando existan secretos reales."
  type        = list(string)
  default     = []
}

variable "tags" {
  type    = map(string)
  default = {}
}
