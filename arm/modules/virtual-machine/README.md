# Virtual Machine Module

Linux VM (Ubuntu 22.04 LTS) with SSH key authentication and system-assigned managed identity.

## Prerequisites

Create a network interface (and optional public IP) before deploy:

```powershell
$subnetId = az network vnet subnet show `
  -g rg-mycompany-app-dev `
  --vnet-name vnet-mycompany-dev `
  -n public `
  --query id -o tsv

az network public-ip create --name pip-vm-dev --resource-group rg-mycompany-app-dev --sku Standard
az network nic create `
  --name nic-mycompany-dev `
  --resource-group rg-mycompany-app-dev `
  --subnet $subnetId `
  --public-ip-address pip-vm-dev

$nicId = az network nic show -n nic-mycompany-dev -g rg-mycompany-app-dev --query id -o tsv
```

Use a real OpenSSH public key (not a placeholder). Copy `parameters.example.json` to `parameters.local.json` for the key value.

## Parameters

| Name | Default | Notes |
|------|---------|-------|
| `vmName` | n/a | VM name |
| `networkInterfaceId` | n/a | Existing NIC resource ID |
| `sshPublicKey` | n/a | Full `ssh-rsa` or `ssh-ed25519` public key line |
| `vmSize` | `Standard_B2s` | Override if SKU unavailable in region (e.g. `Standard_D2s_v7`) |
| `adminUsername` | `azureuser` | Linux admin user |
| `osDiskType` | `Premium_LRS` | Or `Standard_LRS` for lower cost |

## Usage

```powershell
az deployment group create `
  --resource-group rg-mycompany-app-dev `
  --template-file arm/modules/virtual-machine/template.json `
  --parameters @arm/modules/virtual-machine/parameters.example.json
```

## What this module does not manage

- Network interface or public IP creation
- NSG rules or Bastion access
- Data disks, extensions, or backup policies
