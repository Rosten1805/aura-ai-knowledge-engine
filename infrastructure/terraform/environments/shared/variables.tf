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

variable "jenkins_instance_type" {
  type    = string
  default = "t3.medium"
}

variable "node_instance_types" {
  type    = list(string)
  default = ["t3.medium"]
}

variable "node_desired_size" {
  type    = number
  default = 2
}
