variable "location" {
  description = "Azure region for TradeMind resources"
  type        = string
  default     = "westeurope"
}

variable "resource_group_name" {
  description = "Name of the resource group"
  type        = string
  default     = "rg-trademind"
}

variable "environment" {
  description = "Deployment environment label"
  type        = string
  default     = "prod"
}

variable "admin_username" {
  description = "SSH admin username for the VM"
  type        = string
  default     = "azureuser"
}

variable "ssh_public_key" {
  description = "SSH public key (contents of ~/.ssh/id_rsa.pub). Required."
  type        = string
}

variable "ssh_cidr" {
  description = "CIDR allowed to SSH (port 22). Example: 203.0.113.10/32"
  type        = string
}

variable "app_cidr" {
  description = "CIDR allowed to reach API (8000) and Streamlit (8501)"
  type        = string
  default     = "0.0.0.0/0"
}

variable "vm_size" {
  description = "Azure VM size for the Docker host"
  type        = string
  default     = "Standard_B2s"
}

variable "subscription_id" {
  description = "Azure subscription ID. Leave empty to use az login context."
  type        = string
  default     = ""
}
