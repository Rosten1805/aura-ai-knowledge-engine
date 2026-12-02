variable "aws_region" {
  description = "Región AWS donde vive el bucket de estado."
  type        = string
  default     = "eu-west-1"
}

variable "account_id" {
  description = "Account ID de AWS, para dar un nombre único al bucket de estado."
  type        = string
}
