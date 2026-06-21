# AKS Module

Azure Kubernetes Service with system-assigned identity and **Azure CNI Overlay** networking.

## Resources created

| Resource | Always created | Notes |
|----------|----------------|-------|
| `Microsoft.ContainerService/managedClusters` | Yes | Single system node pool |

## Prerequisites

Create a dedicated node subnet (`/24` or larger recommended) in your VNet. **Do not delegate the subnet** — Azure CNI Overlay does not require subnet delegation.

```powershell
az network vnet subnet create `
  --name aks-subnet `
  --resource-group rg-mycompany-app-dev `
  --vnet-name vnet-mycompany-dev `
  --address-prefixes 10.1.4.0/23

$subnetId = az network vnet subnet show `
  -g rg-mycompany-app-dev `
  --vnet-name vnet-mycompany-dev `
  -n aks-subnet `
  --query id -o tsv
```

## Parameters

| Name | Default | Notes |
|------|---------|-------|
| `clusterName` | n/a | AKS cluster name |
| `dnsPrefix` | n/a | DNS prefix for API server FQDN |
| `subnetId` | n/a | Node subnet resource ID |
| `nodeVmSize` | `Standard_D2s_v7` | Must be allowed for AKS in target region |
| `nodeCount` | `3` | System node pool count |
| `podCidr` | `10.244.0.0/16` | Overlay pod CIDR (must not overlap VNet) |
| `skuTier` | `Standard` | `Free` or `Standard` |

## Usage

Copy [parameters.example.json](./parameters.example.json), set `subnetId`, then deploy:

```powershell
az deployment group create `
  --resource-group rg-mycompany-app-dev `
  --template-file arm/modules/aks/template.json `
  --parameters @arm/modules/aks/parameters.example.json
```

Deploy via nested stack (production):

```powershell
cd arm/scripts
.\deploy.ps1 -Environment prod -TemplateStorageAccount myarmtemplates -Layer application
```

## Security defaults

- System-assigned managed identity
- Azure CNI Overlay (pods on private overlay CIDR)
- Standard load balancer SKU

## What this module does not manage

- Additional user node pools
- Azure RBAC role assignments for cluster access
- Ingress controllers, cert-manager, or add-ons
- AKS node resource group lifecycle (created automatically by Azure)
