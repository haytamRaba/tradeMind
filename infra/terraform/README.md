# TradeMind Azure infrastructure

This directory contains an initial Azure configuration for the existing
`rg-devops-lab` resource group. It defines a Basic Container Registry and a
Container Apps environment in West Europe. The AWS configuration in the parent
directory is independent.

The Azure configuration is **partial**. It does not yet deploy the application,
database or frontend, and the validation workflow does not apply changes.
No remote state backend has been configured.

## Local validation

From the repository root

```powershell
terraform -chdir=infra/terraform fmt -check -recursive
terraform -chdir=infra/terraform init -backend=false
terraform -chdir=infra/terraform validate
```

The example variables file describes the inputs. Choose a globally unique
registry name before planning. Registry storage and other Azure services can
incur charges. Review the [Azure Pricing Calculator](https://azure.microsoft.com/pricing/calculator/)
before provisioning.

Keep Terraform state, plans and real variable files outside version control.
The provider lock file is intended to be committed.
