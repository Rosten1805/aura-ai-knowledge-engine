#!/bin/bash
set -euo pipefail

dnf update -y
dnf install -y docker git java-21-amazon-corretto

systemctl enable docker --now
usermod -aG docker ec2-user

# Jenkins LTS, repo oficial
wget -O /etc/yum.repos.d/jenkins.repo https://pkg.jenkins.io/redhat-stable/jenkins.repo
rpm --import https://pkg.jenkins.io/redhat-stable/jenkins.io-2023.key
dnf install -y jenkins
usermod -aG docker jenkins

systemctl enable jenkins --now
