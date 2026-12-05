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

variable "eks_cluster_arn" {
  description = "ARN del clúster EKS contra el que despliega el pipeline (eks:DescribeCluster, necesario para generar el kubeconfig con 'aws eks update-kubeconfig'; separado de los permisos RBAC dentro del clúster, que da el access entry)."
  type        = string
}

variable "root_volume_size_gb" {
  type    = number
  default = 30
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
