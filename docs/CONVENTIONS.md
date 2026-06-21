# ARM Template Conventions

Reusable, composable modules with explicit feature toggles, consistent tagging, and production-safe defaults.

## Core concepts

| Concept | Implementation |
|---------|----------------|
| Module | Nested deployment (`Microsoft.Resources/deployments` with `templateLink`) |
| Input | `parameters` |
| Output | `outputs` (referenced by parent stacks via `reference()`) |
| Derived values | `variables` + ARM functions |
| Optional resources | Boolean parameters + `condition` |
| Tags | `environment`, `project`, `owner`, `commonTags` parameters |
| Environment config | `parameters/{layer}-{env}.json` |
| Cross-stack references | Parent stack `outputs` passed to downstream parameter files |
| Template versioning | Blob storage URL + pinned version prefix in deploy script |

## Naming

| Resource | Pattern | Example |
|----------|---------|---------|
| Resource Group | `rg-{org}-{purpose}-{env}` | `rg-mycompany-app-prod` |
| Key Vault | `kv-{org}-{purpose}-{env}` | `kv-mycompany-app-prod` |
| Storage Account | lowercase, no hyphens, 3–24 chars | `stmycompanyappprod01` |
| Function App | `{name}-{env}` | `func-mycompany-api-prod` |
| VNet | `vnet-{org}-{env}` | `vnet-mycompany-prod` |
| Deployment name | `{project}-{environment}-{layer}` | `mycompany-prod-foundation` |

## Tagging (required on all resources)

Every module accepts:

| Parameter | Tag key | Example |
|-----------|---------|---------|
| `environment` | `Environment` | `prod` |
| `project` | `Project` | `mycompany` |
| `owner` | `Owner` | `platform-team` |

Additional tags: `ManagedBy: ARM`, `Module: {module-name}`, plus any keys in `commonTags`.

## Module design rules

1. **Feature toggles** — Use boolean parameters with `condition` for optional resources (e.g. `enableNetworkRules`, `versioningEnabled`).
2. **Safe defaults** — Encryption on, public access blocked, purge protection for Key Vault, RBAC enabled, TLS 1.2 minimum.
3. **No hardcoded secrets** — Use `securestring` parameters; pass at deploy time via Key Vault references or CI/CD secrets.
4. **Outputs** — Export IDs and names needed by downstream stacks; document in module README.
5. **Scope boundaries** — Document what each module does **not** manage (see module READMEs).
6. **Version pinning** — Upload templates to blob storage with versioned prefixes; never deploy unversioned local paths in production.

## Stack layering

Deploy in order (each layer exports values consumed by the next):

```
foundation  →  network  →  data  →  application
  RG             VNet        PostgreSQL    Function App
  Storage        NSGs        Event Hubs    Container Apps
  Key Vault                  Storage Share  AKS
  Managed Identity                          API Management
```

## Key Vault dependency order

1. Deploy `key-vault` module
2. Assign RBAC roles (`Key Vault Secrets Officer`, `Key Vault Crypto Officer`) to deploying principal or managed identity
3. Deploy `key-vault-secret` and `key-vault-key` modules

## Environment parameters

Use separate JSON parameter files under `arm/parameters/`:

| File | Purpose |
|------|---------|
| `foundation-dev.json` | Minimal foundation for dev |
| `foundation-prod.json` | Production foundation with purge protection |
| `network-dev.json` | Smaller address space, single NAT option |
| `network-prod.json` | Production CIDR layout |
| `data-dev.json` | Dev database SKUs, shorter retention |
| `data-prod.json` | Production database with public access disabled |
| `application-dev.json` | Dev compute and API resources |
| `application-prod.json` | Production-scale application layer |

Replace placeholders before deploy:

- `REPLACE_WITH_STORAGE_ACCOUNT` — template hosting storage account
- `REPLACE_SUBSCRIPTION_ID` — your Azure subscription ID
- `REPLACE_AT_DEPLOY_TIME` — secrets (database password, storage connection string)

## Validation

Before deploy:

```powershell
az deployment group validate `
  --resource-group rg-mycompany-app-dev `
  --template-file arm/modules/key-vault/template.json `
  --parameters @arm/modules/key-vault/parameters.example.json
```

Optional: use [ARM Template Test Toolkit (arm-ttk)](https://github.com/Azure/arm-ttk) for policy checks.

## AWS cross-reference

| AWS CloudFormation | ARM module |
|--------------------|------------|
| `vpc` | `vnet` |
| `security-group` | `nsg` |
| `s3-bucket` | `storage-account` |
| `iam-role` | `rbac-role` |
| `rds` | `postgresql-flexible` |
| `lambda` | `function-app` |
| `alb` | `application-gateway` |
| `ecs-service` | `container-apps` |
| `ecs-cluster` / EKS | `aks` |
