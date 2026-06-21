# Key Vault Secret Module

Creates a secret in an existing Key Vault. Deploy after key-vault module.

## Resources created

| Resource | Always created | Notes |
|----------|----------------|-------|
| Core Azure resource | Yes | See template.json |

## Requirements

| Name | Version |
|------|---------|
| [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) | >= 2.55 |
| Target subscription | Contributor on resource group scope |

## Usage

See [parameters.example.json](./parameters.example.json) for copy-paste parameter values.

```powershell
az deployment group create `
  --resource-group rg-mycompany-app-prod `
  --template-file arm/modules/key-vault-secret/template.json `
  --parameters @arm/modules/key-vault-secret/parameters.example.json
```

Deploy via nested stack (production):

```powershell
cd arm/scripts
.\deploy.ps1 -Environment prod -TemplateStorageAccount myarmtemplates -Layer foundation
```

## Security defaults

- Standard tagging and secure defaults where applicable

## What this module does not manage

- Downstream integrations in separate modules or stacks

