variable "aws_region" {
  description = "Región AWS donde vive el bucket de estado."
  type        = string
  default     = "eu-west-1"
}

variable "account_id" {
  description = "Account ID de AWS, para dar un nombre único al bucket de estado."
  type        = string
}

variable "budget_limit_usd" {
  description = "Límite de gasto mensual vigilado por la alarma de AWS Budgets (p. ej. el tope del Lab de AWS Academy)."
  type        = string
  default     = "50"
}

variable "budget_alert_email" {
  description = "Email al que se notifica al superar los umbrales de la alarma de presupuesto. No tiene valor por defecto a propósito: se pasa vía terraform.tfvars (gitignored), para no commitear un email personal en un repo público."
  type        = string
  sensitive   = true
}
