# Storage Account Module

ARM module to create and manage an Azure Storage Account with secure defaults, optional blob containers, versioning, encryption, and network rules. Azure equivalent of the AWS S3 module.

## Resources created

| Resource | Always created | Notes |
|----------|----------------|-------|
| `Microsoft.Storage/storageAccounts` | Yes | Core storage account |
| `Microsoft.Storage/.../blobServices` | Conditional | When `versioningEnabled` is `true` |
| `Microsoft.Storage/.../containers` | Conditional | One per entry in `containerNames` |

## Parameters

| Name | Description | Type | Default | Required |
|------|-------------|------|---------|:--------:|
| `storageAccountName` | Globally unique name (3–24 lowercase alphanumeric) | `string` | n/a | yes |
| `accountTier` | `Standard` or `Premium` | `string` | `Standard` | no |
| `accountReplicationType` | Replication SKU suffix | `string` | `LRS` | no |
| `versioningEnabled` | Enable blob versioning | `bool` | `true` | no |
| `enableNetworkRules` | Apply network ACLs | `bool` | `false` | no |
| `networkRulesDefaultAction` | Default ACL action when rules enabled | `string` | `Deny` | no |
| `containerNames` | Private blob containers to create | `array` | `[]` | no |

## Outputs

| Name | Description |
|------|-------------|
| `storageAccountId` | Resource ID of the storage account |
| `storageAccountName` | Name of the storage account |
| `primaryBlobEndpoint` | Primary blob endpoint URL |
| `versioningEnabled` | Whether blob versioning is enabled |
| `networkRulesEnabled` | Whether network rules are configured |

## Security defaults

- Anonymous public blob access blocked (`allowBlobPublicAccess: false`)
- HTTPS required, minimum TLS 1.2
- Infrastructure encryption enabled
- Blob and container soft-delete retention (7 days)
- Network rules optional; default action `Deny` when enabled

## Validation rules

- `storageAccountName` must be 3–24 lowercase alphanumeric characters
- `accountTier` must be `Standard` or `Premium`
- `accountReplicationType` must be one of `LRS`, `GRS`, `RAGRS`, `ZRS`, `GZRS`, `RAGZRS`

## What this module does not manage

- Azure Files shares, queues, or tables (see `storage-share`, `storage-queue`)
- Static website hosting
- Private endpoints
- Customer-managed keys (requires `key-vault-key` and managed identity)

