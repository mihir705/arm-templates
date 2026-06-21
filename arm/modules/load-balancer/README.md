# Load Balancer Module

Azure Layer-4 Standard SKU load balancer with public frontend IP configuration.

## Prerequisites

Create a Standard public IP before deploy and pass its resource ID as `publicIpAddressId`.

## Parameters

| Name | Default | Notes |
|------|---------|-------|
| `loadBalancerName` | n/a | Load balancer name |
| `publicIpAddressId` | n/a | Standard public IP resource ID |

## Usage

```powershell
az deployment group create `
  --resource-group rg-mycompany-app-dev `
  --template-file arm/modules/load-balancer/template.json `
  --parameters @arm/modules/load-balancer/parameters.example.json
```

## What this module does not manage

- Public IP creation
- Backend pool members (VMs or IP addresses)
- Health probes and load-balancing rules beyond the template defaults
