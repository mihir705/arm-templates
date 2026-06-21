# CDN Module

Azure Front Door / CDN profile using `Standard_AzureFrontDoor`. Classic `Standard_Microsoft` CDN profiles can no longer be created (retired Aug 2025).

## Parameters

| Name | Default | Notes |
|------|---------|-------|
| `profileName` | n/a | Profile name |
| `skuName` | `Standard_AzureFrontDoor` | Or `Premium_AzureFrontDoor` |
| `location` | `global` | Required for Azure Front Door profiles |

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
  --template-file arm/modules/cdn/template.json `
  --parameters @arm/modules/cdn/parameters.example.json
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

