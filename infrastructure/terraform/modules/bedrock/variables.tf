variable "name" {
  type = string
}

variable "documents_bucket_arn" {
  type = string
}

variable "documents_bucket_name" {
  type = string
}

variable "kms_key_arn" {
  description = "Clave KMS con la que se cifra el bucket de documentos."
  type        = string
}

variable "embedding_model_arn" {
  description = "Modelo de embeddings (Titan Embeddings). El acceso al modelo debe habilitarse manualmente en la consola de Bedrock antes de desplegar (ARCHITECTURE.md §2.6)."
  type        = string
  default     = "arn:aws:bedrock:eu-west-1::foundation-model/amazon.titan-embed-text-v2:0"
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
