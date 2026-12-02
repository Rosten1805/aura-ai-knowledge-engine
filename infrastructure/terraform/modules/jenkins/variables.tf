variable "name" {
  type    = string
  default = "aura-jenkins"
}

variable "vpc_id" {
  type = string
}

variable "subnet_id" {
  description = "Subred privada donde vive la instancia de Jenkins."
  type        = string
}

variable "instance_type" {
  type    = string
  default = "t3.medium"
}

variable "ecr_repository_arns" {
  type = list(string)
}

variable "root_volume_size_gb" {
  type    = number
  default = 30
}

variable "tags" {
  type    = map(string)
  default = {}
}
