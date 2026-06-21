# arm-templates

Production-grade Azure Resource Manager (ARM) templates for layered infrastructure deployment with reusable modules and production-safe defaults.

## Architecture

Layered stacks with reusable nested module templates:

```
arm/
├── modules/              # Reusable nested ARM templates (23 services)
│   ├── resource-group/
│   ├── storage-account/
│   ├── key-vault/
│   ├── key-vault-secret/
│   ├── key-vault-key/
│   ├── function-app/
│   ├── cdn/
│   ├── vnet/
│   ├── load-balancer/
│   ├── application-gateway/
│   ├── nsg/
│   ├── container-registry/
│   ├── rbac-role/
│   ├── virtual-machine/
│   ├── postgresql-flexible/
│   ├── api-management/
│   ├── service-bus-topic/
│   ├── service-bus-queue/
│   ├── storage-queue/
│   ├── aks/
│   ├── container-apps/
│   ├── storage-share/
│   └── event-hubs/
├── stacks/               # Root orchestration stacks
│   ├── foundation/       # RG + Storage + Key Vault + Identity
│   ├── network/          # VNet + NSGs
│   ├── data/             # PostgreSQL + Event Hubs + Files
│   └── application/      # Function App + Container Apps + AKS + APIM
├── parameters/           # Environment-specific values
└── scripts/
    └── deploy.ps1
```

Each module contains:

- `template.json` — ARM deployment template
- `parameters.example.json` — copy-paste parameter examples
- `README.md` — resources, parameters, outputs, security defaults, scope boundaries

## AWS module mapping

| AWS module | ARM module |
|------------|------------|
| — | `resource-group` |
| `s3-bucket` | `storage-account` |
| — | `key-vault` |
| `secrets-manager` | `key-vault-secret` |
| `kms` | `key-vault-key` |
| `lambda` | `function-app` |
| `cloudfront` | `cdn` |
| `vpc` | `vnet` |
| `nlb` | `load-balancer` |
| `alb` | `application-gateway` |
| `security-group` | `nsg` |
| `ecr` | `container-registry` |
| `iam-role` | `rbac-role` |
| `ec2` | `virtual-machine` |
| `rds` | `postgresql-flexible` |
| `apigateway` | `api-management` |
| `sns` | `service-bus-topic` |
| `sqs` | `service-bus-queue` or `storage-queue` |
| `eks` | `aks` |
| `ecs` | `container-apps` |
| `efs` | `storage-share` |
| `msk` | `event-hubs` |

## Deployment order

```
foundation  →  network  →  data  →  application
```

Each layer exports values via ARM `outputs` for downstream stacks and manual parameter wiring.

## Prerequisites

- Azure CLI v2.55+ (`az login`)
- Contributor role on the target subscription or resource group
- A storage account for hosting nested templates (private container recommended)
- Optional: [ARM Template Test Toolkit](https://github.com/Azure/arm-ttk) for local validation

## Quick start

### 1. Deploy a single module (resource group scope)

```powershell
az group create --name rg-mycompany-app-dev --location eastus

az deployment group create `
  --resource-group rg-mycompany-app-dev `
  --template-file arm/modules/key-vault/template.json `
  --parameters @arm/modules/key-vault/parameters.example.json
```

### 2. Deploy layered stacks (production pattern)

Update parameter files in `arm/parameters/`:

- Replace `REPLACE_WITH_STORAGE_ACCOUNT` with your template hosting storage account
- Replace `REPLACE_SUBSCRIPTION_ID` with your subscription ID
- Set secrets (`REPLACE_AT_DEPLOY_TIME`) via CI/CD or `--parameters` overrides

Upload templates and deploy all layers:

```powershell
cd arm/scripts
.\deploy.ps1 -Environment dev -TemplateStorageAccount myarmtemplates -Layer all
```

Deploy a single layer:

```powershell
.\deploy.ps1 -Environment prod -TemplateStorageAccount myarmtemplates -Layer foundation
```

## Key Vault dependency order

Secrets and keys live inside a Key Vault. Create vaults first, then assign RBAC, then deploy secrets/keys:

1. Deploy `key-vault` module (foundation stack)
2. Assign `Key Vault Secrets Officer` / `Key Vault Crypto Officer` to your deploying principal
3. Deploy `key-vault-secret` and `key-vault-key` modules

## Module feature toggles

Each module uses boolean parameters with ARM `condition` to enable or disable optional resources:

| Module | Key toggles |
|--------|-------------|
| Storage Account | `versioningEnabled`, `enableNetworkRules`, `containerNames` |
| Key Vault | `enableRbacAuthorization`, `purgeProtectionEnabled`, `enableNetworkAcls` |
| VNet | `enableNatGateway` |
| NSG | `createDefaultEgress` |
| Container Registry | `publicNetworkAccess` |
| PostgreSQL | `publicNetworkAccess`, `highAvailabilityMode` |
| Function App | `workerRuntime`, `linuxFxVersion` |
| AKS | `nodeVmSize`, `nodeCount`, `skuTier`, `subnetId`, `podCidr` |
| Container Apps | `externalIngress`, `minReplicas`, `maxReplicas` |

## Production defaults

- **Key Vault**: RBAC, purge protection, soft-delete 90 days, network ACLs deny by default
- **Storage Account**: HTTPS only, TLS 1.2, no public blob access, infrastructure encryption, soft-delete
- **PostgreSQL**: public network access disabled by default, auto-grow storage
- **Function App**: HTTPS only, TLS 1.2, FTPS disabled, system-assigned identity
- **AKS**: Azure CNI Overlay, standard load balancer, system-assigned identity
- **NSG**: database tier NSGs can disable default egress

## Module documentation

| Module | Description |
|--------|-------------|
| [resource-group](arm/modules/resource-group/README.md) | Azure resource group foundation |
| [storage-account](arm/modules/storage-account/README.md) | Secure blob storage (S3 equivalent) |
| [key-vault](arm/modules/key-vault/README.md) | Key Vault with RBAC and purge protection |
| [key-vault-secret](arm/modules/key-vault-secret/README.md) | Secrets in existing vault |
| [key-vault-key](arm/modules/key-vault-key/README.md) | RSA keys in existing vault |
| [function-app](arm/modules/function-app/README.md) | Linux Function App (Lambda equivalent) |
| [cdn](arm/modules/cdn/README.md) | CDN profile |
| [vnet](arm/modules/vnet/README.md) | VNet with public/private subnets |
| [load-balancer](arm/modules/load-balancer/README.md) | Layer-4 load balancer |
| [application-gateway](arm/modules/application-gateway/README.md) | Layer-7 WAF-capable gateway |
| [nsg](arm/modules/nsg/README.md) | Network security groups |
| [container-registry](arm/modules/container-registry/README.md) | Azure Container Registry |
| [rbac-role](arm/modules/rbac-role/README.md) | User-assigned managed identity |
| [virtual-machine](arm/modules/virtual-machine/README.md) | Linux VM with SSH key auth |
| [postgresql-flexible](arm/modules/postgresql-flexible/README.md) | PostgreSQL Flexible Server |
| [api-management](arm/modules/api-management/README.md) | API Management service |
| [service-bus-topic](arm/modules/service-bus-topic/README.md) | Service Bus topic |
| [service-bus-queue](arm/modules/service-bus-queue/README.md) | Service Bus queue |
| [storage-queue](arm/modules/storage-queue/README.md) | Storage queue |
| [aks](arm/modules/aks/README.md) | Azure Kubernetes Service |
| [container-apps](arm/modules/container-apps/README.md) | Azure Container Apps |
| [storage-share](arm/modules/storage-share/README.md) | Azure Files share |
| [event-hubs](arm/modules/event-hubs/README.md) | Event Hubs namespace |

## Conventions

See [docs/CONVENTIONS.md](docs/CONVENTIONS.md) for naming, tagging, module design standards, and validation guidance.

## Validate locally

```powershell
az deployment group validate `
  --resource-group rg-mycompany-app-dev `
  --template-file arm/modules/storage-account/template.json `
  --parameters @arm/modules/storage-account/parameters.example.json
```

## Security reminder

Never commit secrets, connection strings, or passwords to this repository. Use `securestring` parameters, Azure Key Vault references, or CI/CD secret stores at deploy time. Copy `parameters.example.json` to `parameters.local.json` for local overrides — local parameter files are gitignored.

## Regenerating modules

Module templates are generated from `scripts/scaffold.ps1` (and `scripts/scaffold.py`). After editing the scaffold, re-run:

```powershell
powershell -File scripts/scaffold.ps1
```

## License

Apache 2.0
