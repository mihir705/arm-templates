# Resource Group Module

ARM module to create and manage an Azure resource group. This is the Azure-specific foundation module used to scope other resources in a region.

## Resources created

| Resource | Always created | Notes |
|----------|----------------|-------|
| `Microsoft.Resources/resourceGroups` | Yes | Core resource group |

## Requirements

| Name | Version |
|------|---------|
| [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) | >= 2.55 |
| Target subscription | Contributor at subscription scope (RG creation) |

## Usage

See [parameters.example.json](./parameters.example.json) for copy-paste parameter values.

```powershell
az deployment sub create `
  --location eastus `
  --template-file arm/modules/resource-group/template.json `
  --parameters @arm/modules/resource-group/parameters.example.json
```

## Parameters

| Name | Description | Type | Default | Required |
|------|-------------|------|---------|:--------:|
| `resourceGroupName` | Name of the Azure resource group | `string` | n/a | yes |
| `location` | Azure region for the resource group | `string` | n/a | yes |
| `environment` | Environment tag value | `string` | n/a | yes |
| `project` | Project tag value | `string` | n/a | yes |
| `owner` | Owner tag value | `string` | `platform-team` | no |
| `commonTags` | Additional tags merged with standard tags | `object` | `{}` | no |

## Outputs

| Name | Description |
|------|-------------|
| `resourceGroupName` | Name of the resource group |
| `resourceGroupId` | Resource ID of the resource group |
| `location` | Azure region of the resource group |

## Example output usage

Reference outputs from a parent stack when deploying storage or Key Vault into the same group:

```json
"storageAccountModule": {
  "properties": {
    "parameters": {
      "storageAccountName": { "value": "stmycompanyappprod01" }
    }
  }
}
```

## What this module does not manage

- Resource locks
- Role assignments at the resource group scope
- Management group hierarchy

