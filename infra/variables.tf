variable "region" {
  description = "AWS region"
  type        = string
  default     = "eu-west-3"
}

variable "instance_type" {
  description = "EC2 size for the Docker host"
  type        = string
  default     = "t3.small"
}

variable "key_name" {
  description = "Existing EC2 key pair for SSH. Leave empty to skip."
  type        = string
  default     = ""
}

variable "ssh_cidr" {
  description = "CIDR allowed to SSH (port 22). Example: 203.0.113.10/32"
  type        = string
}

variable "app_cidr" {
  description = "CIDR allowed to reach the API (8000) and Streamlit (8501)"
  type        = string
  default     = "0.0.0.0/0"
}
