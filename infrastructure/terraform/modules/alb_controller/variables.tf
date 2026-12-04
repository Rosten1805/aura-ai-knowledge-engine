variable "cluster_name" {
  type = string
}

variable "controller_version" {
  description = "Tag del release de aws-load-balancer-controller cuya iam_policy.json se usa."
  type        = string
  default     = "v2.11.0"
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
