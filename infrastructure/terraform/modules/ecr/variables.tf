variable "repository_names" {
  type    = list(string)
  default = ["aura-backend", "aura-frontend"]
}

variable "tags" {
  type    = map(string)
  default = {}
}
