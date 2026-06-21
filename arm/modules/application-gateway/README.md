# Application Gateway Module

Azure Application Gateway v2 with a minimal HTTP listener, backend pool, and routing rule. Defaults to **Standard_v2**; set `skuName`/`skuTier` to `WAF_v2` for WAF.

## Resources created

| Resource | Always created | Notes |
|----------|----------------|-------|
| `Microsoft.Network/applicationGateways` | Yes | v2 SKU with HTTP frontend on port 80 |

## Prerequisites

Create a dedicated subnet and public IP before deploy:

```powershell
az network vnet subnet create `
  --name agw-subnet `
  --resource-group rg-mycompany-app-dev `
  --vnet-name vnet-mycompany-dev `
  --address-prefixes 10.1.3.0/24 `
  --delegations Microsoft.Network/applicationGateways

az network public-ip create `
  --name pip-agw-dev `
  --resource-group rg-mycompany-app-dev `
  --sku Standard `
  --allocation-method Static
```

## Parameters

| Name | Default | Notes |
|------|---------|-------|
| `applicationGatewayName` | n/a | Gateway name |
| `subnetId` | n/a | Dedicated subnet ID (delegated to Application Gateway) |
| `publicIpAddressId` | n/a | Standard public IP resource ID |
| `skuName` / `skuTier` | `Standard_v2` | Or `WAF_v2` |
| `capacity` | `2` | Instance count |
| `backendPort` | `80` | Backend HTTP port |

## Usage

```powershell
az deployment group create `
  --resource-group rg-mycompany-app-dev `
  --template-file arm/modules/application-gateway/template.json `
  --parameters @arm/modules/application-gateway/parameters.example.json
```

Deploy via nested stack (production):

```powershell
cd arm/scripts
.\deploy.ps1 -Environment prod -TemplateStorageAccount myarmtemplates -Layer network
```

## What this module does not manage

- TLS certificates or HTTPS listeners
- Backend VM scale sets or AKS ingress integration
- WAF policy rules (when using WAF_v2 SKU)
- Diagnostic settings
