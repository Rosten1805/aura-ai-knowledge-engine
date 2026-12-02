variable "bucket_name" {
  type = string
}

variable "kms_key_arn" {
  description = "Clave KMS compartida para el cifrado por defecto del bucket (Checkov CKV_AWS_145)."
  type        = string
}

variable "cors_allowed_origins" {
  description = "Orígenes desde los que el navegador puede usar la URL prefirmada para subir."
  type        = list(string)
}

variable "enable_test_document_expiry" {
  type    = bool
  default = false
}

variable "test_document_expiry_days" {
  type    = number
  default = 30
}

variable "tags" {
  type    = map(string)
  default = {}
}
