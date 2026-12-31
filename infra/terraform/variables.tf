variable "resource_group_name" {
  description = "Existing Azure resource group."
  type        = string
  default     = "rg-devops-lab"
}

variable "location" {
  description = "Azure region for TradeMind resources."
  type        = string
  default     = "westeurope"
}

variable "registry_name" {
  description = "Globally unique Azure Container Registry name, 5 to 50 alphanumeric characters."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9]{5,50}$", var.registry_name))
    error_message = "Registry name must contain 5 to 50 alphanumeric characters."
  }
}

variable "environment" {
  description = "Deployment environment label."
  type        = string
  default     = "staging"
}
