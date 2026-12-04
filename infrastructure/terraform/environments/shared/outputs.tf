output "cluster_name" {
  value = module.eks.cluster_name
}

output "cluster_endpoint" {
  value = module.eks.cluster_endpoint
}

output "documents_bucket_name" {
  value = module.s3_documents.bucket_name
}

output "ecr_repository_urls" {
  value = module.ecr.repository_urls
}

# module.bedrock deshabilitado en AWS Academy (bloqueado por SCP de
# organización, ver main.tf). Outputs comentados junto con el módulo.
# output "knowledge_base_id" {
#   value = module.bedrock.knowledge_base_id
# }
#
# output "data_source_id" {
#   value = module.bedrock.data_source_id
# }

output "jenkins_instance_id" {
  value = module.jenkins.instance_id
}
