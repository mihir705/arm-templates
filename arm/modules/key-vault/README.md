# Key Vault Module

ARM module to create and manage an Azure Key Vault with RBAC authorization, network ACLs, and purge protection. Prerequisite vault container for `key-vault-secret` and `key-vault-key` modules.

## Resources created

| Resource | Always created | Notes |
|----------|----------------|-------|
| `Microsoft.KeyVault/vaults` | Yes | Core Key Vault |

## Parameters

| Name | Description | Type | Default | Required |
|------|-------------|------|---------|:--------:|
| `keyVaultName` | Key Vault name (3–24 alphanumeric and hyphens) | `string` | n/a | yes |
| `skuName` | `standard` or `premium` | `string` | `standard` | no |
| `enableRbacAuthorization` | Use Azure RBAC instead of access policies | `bool` | `true` | no |
| `purgeProtectionEnabled` | Enable purge protection | `bool` | `true` | no |
| `softDeleteRetentionInDays` | Soft-delete retention (7–90) | `int` | `90` | no |
| `enableNetworkAcls` | Configure network ACLs | `bool` | `true` | no |
| `networkAclsDefaultAction` | Default network ACL action | `string` | `Deny` | no |
| `tenantId` | Azure AD tenant ID | `string` | current subscription tenant | no |

## Outputs

| Name | Description |
|------|-------------|
| `keyVaultId` | Resource ID of the Key Vault |
| `keyVaultName` | Name of the Key Vault |
| `keyVaultUri` | URI of the Key Vault |
| `rbacAuthorizationEnabled` | Whether RBAC authorization is enabled |
| `purgeProtectionEnabled` | Whether purge protection is enabled |
| `networkAclsEnabled` | Whether network ACLs are configured |

## Security defaults

- Azure RBAC authorization enabled by default
- Purge protection enabled by default
- Soft-delete retention defaults to 90 days
- Network ACLs default to deny with AzureServices bypass
- Deployment, disk encryption, and template deployment integrations disabled

## Key Vault dependency order

1. Deploy this module (or the `foundation` stack)
2. Assign `Key Vault Secrets Officer` / `Key Vault Crypto Officer` RBAC to the deploying principal
3. Deploy `key-vault-secret` and `key-vault-key` modules

## What this module does not manage

- Azure RBAC role assignments
- Private endpoints
- Key Vault secrets or keys (use sibling modules)
- Diagnostic settings

