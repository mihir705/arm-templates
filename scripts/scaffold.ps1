#Requires -Version 5.1
<#
.SYNOPSIS
  Generate ARM module templates, READMEs, and parameter examples.
#>
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$ArmModules = Join-Path $Root 'arm\modules'

function New-ModuleDir([string]$Name) {
    $path = Join-Path $ArmModules $Name
    New-Item -ItemType Directory -Force -Path $path | Out-Null
    return $path
}

function Write-JsonFile([string]$Path, $Object) {
    $Object | ConvertTo-Json -Depth 30 | Set-Content -Path $Path -Encoding UTF8
}

function Get-CommonTagParams() {
    return @{
        environment = @{ type = 'string'; metadata = @{ description = 'Environment name (dev, staging, prod)' }; allowedValues = @('dev','staging','prod') }
        project     = @{ type = 'string'; metadata = @{ description = 'Project name used in tagging and naming' }; minLength = 2; maxLength = 32 }
        owner       = @{ type = 'string'; defaultValue = 'platform-team'; metadata = @{ description = 'Team or individual responsible for the resource' } }
        commonTags  = @{ type = 'object'; defaultValue = @{}; metadata = @{ description = 'Additional tags merged with standard tags' } }
    }
}

function Get-TagsExpr([string]$Module) {
    return "[union(createObject('Environment', parameters('environment'), 'Project', parameters('project'), 'Owner', parameters('owner'), 'ManagedBy', 'ARM', 'Module', '$Module'), parameters('commonTags'))]"
}

function New-Readme([string]$Module, [string]$Title, [string]$Description, [string[]]$Security, [string[]]$NotManaged) {
    $sec = ($Security | ForEach-Object { "- $_" }) -join "`n"
    $nm = ($NotManaged | ForEach-Object { "- $_" }) -join "`n"
    $codeBlock = @'
```powershell
az deployment group create `
  --resource-group rg-mycompany-app-prod `
  --template-file arm/modules/{MODULE}/template.json `
  --parameters @arm/modules/{MODULE}/parameters.example.json
```
'@ -replace '\{MODULE\}', $Module

    $deployBlock = @'
```powershell
cd arm/scripts
.\deploy.ps1 -Environment prod -TemplateStorageAccount myarmtemplates -Layer foundation
```
'@

    return @"
# $Title

$Description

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

$codeBlock

Deploy via nested stack (production):

$deployBlock

## Security defaults

$sec

## What this module does not manage

$nm
"@
}

$modules = @(
    'resource-group','storage-account','key-vault','key-vault-secret','key-vault-key',
    'function-app','cdn','vnet','load-balancer','application-gateway','nsg',
    'container-registry','rbac-role','virtual-machine','postgresql-flexible',
    'api-management','service-bus-topic','service-bus-queue','storage-queue',
    'aks','container-apps','storage-share','event-hubs'
)

# --- resource-group ---
$dir = New-ModuleDir 'resource-group'
$tpl = @{
    '`$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#'
    contentVersion = '1.0.0.0'
    metadata = @{ description = 'Resource Group module. Azure foundation module to scope resources in a region.' }
    parameters = (Get-CommonTagParams) + @{
        resourceGroupName = @{ type = 'string'; metadata = @{ description = 'Name of the resource group' } }
        location = @{ type = 'string'; metadata = @{ description = 'Azure region' } }
    }
    resources = @(@{
        type = 'Microsoft.Resources/resourceGroups'
        apiVersion = '2021-04-01'
        name = "[parameters('resourceGroupName')]"
        location = "[parameters('location')]"
        tags = (Get-TagsExpr 'resource-group')
    })
    outputs = @{
        resourceGroupName = @{ type = 'string'; value = "[parameters('resourceGroupName')]" }
        resourceGroupId   = @{ type = 'string'; value = "[resourceId('Microsoft.Resources/resourceGroups', parameters('resourceGroupName'))]" }
        location          = @{ type = 'string'; value = "[parameters('location')]" }
    }
}
Write-JsonFile (Join-Path $dir 'template.json') $tpl
Write-JsonFile (Join-Path $dir 'parameters.example.json') @{
    '`$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'
    contentVersion = '1.0.0.0'
    parameters = @{
        resourceGroupName = @{ value = 'rg-mycompany-app-prod' }
        location = @{ value = 'eastus' }
        environment = @{ value = 'prod' }
        project = @{ value = 'mycompany' }
        owner = @{ value = 'platform-team' }
        commonTags = @{ value = @{ Purpose = 'application' } }
    }
}
(New-Readme 'resource-group' 'Resource Group Module' 'ARM module to create and manage an Azure resource group. Foundation module used to scope other resources in a region.' @('Standard tagging via Environment, Project, Owner, ManagedBy, Module') @('Resource locks','Role assignments at resource group scope','Management group hierarchy')) | Set-Content (Join-Path $dir 'README.md') -Encoding UTF8

# --- storage-account ---
$dir = New-ModuleDir 'storage-account'
$tpl = @{
    '`$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#'
    contentVersion = '1.0.0.0'
    metadata = @{ description = 'Storage Account module with secure defaults.' }
    parameters = (Get-CommonTagParams) + @{
        storageAccountName = @{ type = 'string'; minLength = 3; maxLength = 24 }
        accountTier = @{ type = 'string'; defaultValue = 'Standard'; allowedValues = @('Standard','Premium') }
        accountReplicationType = @{ type = 'string'; defaultValue = 'LRS'; allowedValues = @('LRS','GRS','RAGRS','ZRS','GZRS','RAGZRS') }
        versioningEnabled = @{ type = 'bool'; defaultValue = $true }
        enableNetworkRules = @{ type = 'bool'; defaultValue = $false }
        networkRulesDefaultAction = @{ type = 'string'; defaultValue = 'Deny'; allowedValues = @('Allow','Deny') }
        containerNames = @{ type = 'array'; defaultValue = @() }
    }
    resources = @(
        @{
            type = 'Microsoft.Storage/storageAccounts'
            apiVersion = '2023-01-01'
            name = "[parameters('storageAccountName')]"
            location = '[resourceGroup().location]'
            sku = @{ name = "[concat(parameters('accountTier'), '_', parameters('accountReplicationType'))]" }
            kind = 'StorageV2'
            properties = @{
                accessTier = 'Hot'
                supportsHttpsTrafficOnly = $true
                minimumTlsVersion = 'TLS1_2'
                allowBlobPublicAccess = $false
                allowSharedKeyAccess = $true
                encryption = @{
                    keySource = 'Microsoft.Storage'
                    services = @{ blob = @{ enabled = $true }; file = @{ enabled = $true } }
                    requireInfrastructureEncryption = $true
                }
                networkAcls = @{
                    defaultAction = "[if(parameters('enableNetworkRules'), parameters('networkRulesDefaultAction'), 'Allow')]"
                    bypass = 'AzureServices'
                    ipRules = @()
                    virtualNetworkRules = @()
                }
                blobServices = @{
                    deleteRetentionPolicy = @{ enabled = $true; days = 7 }
                    containerDeleteRetentionPolicy = @{ enabled = $true; days = 7 }
                }
            }
            tags = (Get-TagsExpr 'storage-account')
        },
        @{
            condition = "[parameters('versioningEnabled')]"
            type = 'Microsoft.Storage/storageAccounts/blobServices'
            apiVersion = '2023-01-01'
            name = "[concat(parameters('storageAccountName'), '/default')]"
            dependsOn = @("[resourceId('Microsoft.Storage/storageAccounts', parameters('storageAccountName'))]")
            properties = @{ isVersioningEnabled = $true }
        },
        @{
            type = 'Microsoft.Storage/storageAccounts/blobServices/containers'
            apiVersion = '2023-01-01'
            name = "[concat(parameters('storageAccountName'), '/default/', parameters('containerNames')[copyIndex()])]"
            copy = @{ name = 'containerCopy'; count = "[length(parameters('containerNames'))]" }
            dependsOn = @("[resourceId('Microsoft.Storage/storageAccounts', parameters('storageAccountName'))]")
            properties = @{ publicAccess = 'None' }
        }
    )
    outputs = @{
        storageAccountId = @{ type = 'string'; value = "[resourceId('Microsoft.Storage/storageAccounts', parameters('storageAccountName'))]" }
        storageAccountName = @{ type = 'string'; value = "[parameters('storageAccountName')]" }
        primaryBlobEndpoint = @{ type = 'string'; value = "[reference(resourceId('Microsoft.Storage/storageAccounts', parameters('storageAccountName')), '2023-01-01').primaryEndpoints.blob]" }
        versioningEnabled = @{ type = 'bool'; value = "[parameters('versioningEnabled')]" }
        networkRulesEnabled = @{ type = 'bool'; value = "[parameters('enableNetworkRules')]" }
    }
}
Write-JsonFile (Join-Path $dir 'template.json') $tpl
Write-JsonFile (Join-Path $dir 'parameters.example.json') @{
    '`$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'
    contentVersion = '1.0.0.0'
    parameters = @{
        storageAccountName = @{ value = 'stmycompanyappprod01' }
        versioningEnabled = @{ value = $true }
        containerNames = @{ value = @('uploads','logs') }
        environment = @{ value = 'prod' }
        project = @{ value = 'mycompany' }
        owner = @{ value = 'platform-team' }
        commonTags = @{ value = @{ Purpose = 'application-data' } }
    }
}
(New-Readme 'storage-account' 'Storage Account Module' 'ARM module for Azure Storage Account with secure defaults. Azure equivalent of AWS S3.' @('HTTPS required, TLS 1.2','Infrastructure encryption enabled','Public blob access blocked','Soft-delete retention 7 days') @('Private endpoints','Customer-managed keys','Static website hosting')) | Set-Content (Join-Path $dir 'README.md') -Encoding UTF8

# --- key-vault ---
$dir = New-ModuleDir 'key-vault'
$tpl = @{
    '`$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#'
    contentVersion = '1.0.0.0'
    metadata = @{ description = 'Key Vault module with RBAC, purge protection, and network ACLs.' }
    parameters = (Get-CommonTagParams) + @{
        keyVaultName = @{ type = 'string'; minLength = 3; maxLength = 24 }
        skuName = @{ type = 'string'; defaultValue = 'standard'; allowedValues = @('standard','premium') }
        enableRbacAuthorization = @{ type = 'bool'; defaultValue = $true }
        purgeProtectionEnabled = @{ type = 'bool'; defaultValue = $true }
        softDeleteRetentionInDays = @{ type = 'int'; defaultValue = 90; minValue = 7; maxValue = 90 }
        enableNetworkAcls = @{ type = 'bool'; defaultValue = $true }
        networkAclsDefaultAction = @{ type = 'string'; defaultValue = 'Deny'; allowedValues = @('Allow','Deny') }
        tenantId = @{ type = 'string'; defaultValue = '[subscription().tenantId]' }
    }
    resources = @(@{
        type = 'Microsoft.KeyVault/vaults'
        apiVersion = '2023-07-01'
        name = "[parameters('keyVaultName')]"
        location = '[resourceGroup().location]'
        properties = @{
            tenantId = "[parameters('tenantId')]"
            sku = @{ family = 'A'; name = "[parameters('skuName')]" }
            enabledForDeployment = $false
            enabledForDiskEncryption = $false
            enabledForTemplateDeployment = $false
            enableSoftDelete = $true
            softDeleteRetentionInDays = "[parameters('softDeleteRetentionInDays')]"
            enableRbacAuthorization = "[parameters('enableRbacAuthorization')]"
            enablePurgeProtection = "[parameters('purgeProtectionEnabled')]"
            networkAcls = @{
                defaultAction = "[if(parameters('enableNetworkAcls'), parameters('networkAclsDefaultAction'), 'Allow')]"
                bypass = 'AzureServices'
                ipRules = @()
                virtualNetworkRules = @()
            }
        }
        tags = (Get-TagsExpr 'key-vault')
    })
    outputs = @{
        keyVaultId = @{ type = 'string'; value = "[resourceId('Microsoft.KeyVault/vaults', parameters('keyVaultName'))]" }
        keyVaultName = @{ type = 'string'; value = "[parameters('keyVaultName')]" }
        keyVaultUri = @{ type = 'string'; value = "[reference(resourceId('Microsoft.KeyVault/vaults', parameters('keyVaultName')), '2023-07-01').vaultUri]" }
        rbacAuthorizationEnabled = @{ type = 'bool'; value = "[parameters('enableRbacAuthorization')]" }
        purgeProtectionEnabled = @{ type = 'bool'; value = "[parameters('purgeProtectionEnabled')]" }
        networkAclsEnabled = @{ type = 'bool'; value = "[parameters('enableNetworkAcls')]" }
    }
}
Write-JsonFile (Join-Path $dir 'template.json') $tpl
Write-JsonFile (Join-Path $dir 'parameters.example.json') @{
    '`$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'
    contentVersion = '1.0.0.0'
    parameters = @{
        keyVaultName = @{ value = 'kv-mycompany-app-prod' }
        enableRbacAuthorization = @{ value = $true }
        purgeProtectionEnabled = @{ value = $true }
        environment = @{ value = 'prod' }
        project = @{ value = 'mycompany' }
        owner = @{ value = 'platform-team' }
        commonTags = @{ value = @{ Purpose = 'application-secrets' } }
    }
}
(New-Readme 'key-vault' 'Key Vault Module' 'ARM module for Azure Key Vault with RBAC, purge protection, and network ACLs. Prerequisite for secrets and keys modules.' @('RBAC enabled by default','Purge protection enabled','Soft-delete 90 days','Network ACLs deny by default') @('RBAC role assignments','Private endpoints','Secrets and keys (separate modules)')) | Set-Content (Join-Path $dir 'README.md') -Encoding UTF8

Write-Host "Generated foundation modules. Generating remaining modules..."

# Generic module generator for remaining services
$generic = @{
    'key-vault-secret' = @{
        Title = 'Key Vault Secret Module'
        Desc = 'Creates a secret in an existing Key Vault. Deploy after key-vault module.'
        Type = 'Microsoft.KeyVault/vaults/secrets'
        Api = '2023-07-01'
        NameParam = 'secretName'
        NameExpr = "[concat(parameters('keyVaultName'), '/', parameters('secretName'))]"
        ExtraParams = @{ keyVaultName = @{ type = 'string' }; secretValue = @{ type = 'securestring' }; contentType = @{ type = 'string'; defaultValue = 'text/plain' } }
        Props = @{ value = "[parameters('secretValue')]"; contentType = "[parameters('contentType')]" }
        Example = @{ keyVaultName = 'kv-mycompany-app-prod'; secretName = 'database-password' }
        Security = @('Use securestring; never commit secret values')
        NotManaged = @('Key Vault container','RBAC assignments')
    }
    'key-vault-key' = @{
        Title = 'Key Vault Key Module'
        Desc = 'Creates an RSA key in an existing Key Vault.'
        Type = 'Microsoft.KeyVault/vaults/keys'
        Api = '2023-07-01'
        NameParam = 'keyName'
        NameExpr = "[concat(parameters('keyVaultName'), '/', parameters('keyName'))]"
        ExtraParams = @{ keyVaultName = @{ type = 'string' }; keySize = @{ type = 'int'; defaultValue = 2048; allowedValues = @(2048,3072,4096) } }
        Props = @{ kty = 'RSA'; keySize = "[parameters('keySize')]"; keyOps = @('encrypt','decrypt','sign','verify','wrapKey','unwrapKey') }
        Example = @{ keyVaultName = 'kv-mycompany-app-prod'; keyName = 'app-encryption-key' }
        Security = @('Requires Key Vault Crypto Officer RBAC')
        NotManaged = @('Key rotation policies')
    }
    'nsg' = @{
        Title = 'Network Security Group Module'
        Desc = 'Azure NSG with optional default egress. Equivalent of AWS security-group.'
        Type = 'Microsoft.Network/networkSecurityGroups'
        Api = '2023-11-01'
        NameParam = 'nsgName'
        ExtraParams = @{ createDefaultEgress = @{ type = 'bool'; defaultValue = $true } }
        PropsExpr = @{ securityRules = "[if(parameters('createDefaultEgress'), createArray(createObject('name', 'allow-all-outbound', 'properties', createObject('priority', 100, 'protocol', '*', 'access', 'Allow', 'direction', 'Outbound', 'sourceAddressPrefix', '*', 'sourcePortRange', '*', 'destinationAddressPrefix', '*', 'destinationPortRange', '*'))), createArray())]" }
        Example = @{ nsgName = 'nsg-mycompany-app-prod' }
        Security = @('Default egress can be disabled for database tier')
        NotManaged = @('Custom ingress rules','Subnet associations')
    }
    'vnet' = @{
        Title = 'Virtual Network Module'
        Desc = 'Azure VNet with public and private subnets. Equivalent of AWS VPC.'
        Type = 'Microsoft.Network/virtualNetworks'
        Api = '2023-11-01'
        NameParam = 'vnetName'
        ExtraParams = @{
            addressPrefixes = @{ type = 'array'; defaultValue = @('10.0.0.0/16') }
            publicSubnetPrefix = @{ type = 'string'; defaultValue = '10.0.1.0/24' }
            privateSubnetPrefix = @{ type = 'string'; defaultValue = '10.0.2.0/24' }
            enableNatGateway = @{ type = 'bool'; defaultValue = $true }
        }
        Props = @{
            addressSpace = @{ addressPrefixes = "[parameters('addressPrefixes')]" }
            subnets = @(
                @{ name = 'public'; properties = @{ addressPrefix = "[parameters('publicSubnetPrefix')]"; defaultOutboundAccess = $true } }
                @{ name = 'private'; properties = @{ addressPrefix = "[parameters('privateSubnetPrefix')]"; defaultOutboundAccess = "[not(parameters('enableNatGateway'))]" } }
            )
        }
        Example = @{ vnetName = 'vnet-mycompany-prod' }
        Security = @('Private subnet outbound access configurable')
        NotManaged = @('Multi-AZ subnet layout','NSG associations','VNet peering')
    }
    'container-registry' = @{
        Title = 'Container Registry Module'
        Desc = 'Azure Container Registry with admin user disabled.'
        Type = 'Microsoft.ContainerRegistry/registries'
        Api = '2023-07-01'
        NameParam = 'registryName'
        ExtraParams = @{ skuName = @{ type = 'string'; defaultValue = 'Standard' }; publicNetworkAccess = @{ type = 'string'; defaultValue = 'Enabled' } }
        TopLevel = @{ sku = @{ name = "[parameters('skuName')]" } }
        Props = @{ adminUserEnabled = $false; publicNetworkAccess = "[parameters('publicNetworkAccess')]" }
        Example = @{ registryName = 'acrmycompanyprod' }
        Security = @('Admin user disabled by default')
        NotManaged = @('ACR tasks','Private endpoints')
    }
    'rbac-role' = @{
        Title = 'RBAC Role Module'
        Desc = 'User-assigned managed identity for workload authentication.'
        Type = 'Microsoft.ManagedIdentity/userAssignedIdentities'
        Api = '2023-01-31'
        NameParam = 'identityName'
        Example = @{ identityName = 'id-mycompany-app-prod' }
        Security = @('Prefer managed identities over service principals')
        NotManaged = @('Custom roles','Multiple assignments')
    }
    'storage-queue' = @{
        Title = 'Storage Queue Module'
        Desc = 'Azure Storage Queue in an existing storage account.'
        Type = 'Microsoft.Storage/storageAccounts/queueServices/queues'
        Api = '2023-01-01'
        NameParam = 'queueName'
        NameExpr = "[concat(parameters('storageAccountName'), '/default/', parameters('queueName'))]"
        ExtraParams = @{ storageAccountName = @{ type = 'string' } }
        Props = @{ metadata = @{} }
        Example = @{ storageAccountName = 'stmycompanyappprod01'; queueName = 'jobs' }
        NotManaged = @('Storage account creation')
    }
    'storage-share' = @{
        Title = 'Storage Share Module'
        Desc = 'Azure Files share in an existing storage account.'
        Type = 'Microsoft.Storage/storageAccounts/fileServices/shares'
        Api = '2023-01-01'
        NameParam = 'shareName'
        NameExpr = "[concat(parameters('storageAccountName'), '/default/', parameters('shareName'))]"
        ExtraParams = @{ storageAccountName = @{ type = 'string' }; shareQuota = @{ type = 'int'; defaultValue = 100 } }
        Props = @{ shareQuota = "[parameters('shareQuota')]"; enabledProtocols = 'SMB' }
        Example = @{ storageAccountName = 'stmycompanyappprod01'; shareName = 'appdata' }
        NotManaged = @('Private endpoints')
    }
    'service-bus-queue' = @{
        Title = 'Service Bus Queue Module'
        Desc = 'Service Bus queue in an existing namespace.'
        Type = 'Microsoft.ServiceBus/namespaces/queues'
        Api = '2022-10-01-preview'
        NameParam = 'queueName'
        NameExpr = "[concat(parameters('namespaceName'), '/', parameters('queueName'))]"
        ExtraParams = @{ namespaceName = @{ type = 'string' } }
        Props = @{ enablePartitioning = $false; maxDeliveryCount = 10; lockDuration = 'PT1M' }
        Example = @{ namespaceName = 'sb-mycompany-prod'; queueName = 'orders' }
        NotManaged = @('Service Bus namespace')
    }
    'service-bus-topic' = @{
        Title = 'Service Bus Topic Module'
        Desc = 'Service Bus topic in an existing namespace.'
        Type = 'Microsoft.ServiceBus/namespaces/topics'
        Api = '2022-10-01-preview'
        NameParam = 'topicName'
        NameExpr = "[concat(parameters('namespaceName'), '/', parameters('topicName'))]"
        ExtraParams = @{ namespaceName = @{ type = 'string' } }
        Props = @{ enablePartitioning = $false; supportOrdering = $true }
        Example = @{ namespaceName = 'sb-mycompany-prod'; topicName = 'notifications' }
        NotManaged = @('Subscriptions','Namespace')
    }
    'event-hubs' = @{
        Title = 'Event Hubs Module'
        Desc = 'Event Hubs namespace with Kafka endpoint and TLS 1.2.'
        Type = 'Microsoft.EventHub/namespaces'
        Api = '2023-01-01-preview'
        NameParam = 'namespaceName'
        TopLevel = @{ sku = @{ name = "[parameters('skuName')]"; tier = "[parameters('skuName')]"; capacity = "[parameters('capacity')]" } }
        ExtraParams = @{ skuName = @{ type = 'string'; defaultValue = 'Standard' }; capacity = @{ type = 'int'; defaultValue = 1 } }
        Props = @{ isAutoInflateEnabled = $false; kafkaEnabled = $true; minimumTlsVersion = '1.2' }
        Example = @{ namespaceName = 'evh-mycompany-prod' }
        Security = @('Minimum TLS 1.2')
        NotManaged = @('Event hub entities','Capture')
    }
    'cdn' = @{
        Title = 'CDN Module'
        Desc = 'Azure CDN profile (Microsoft CDN standard).'
        Type = 'Microsoft.Cdn/profiles'
        Api = '2023-05-01'
        NameParam = 'profileName'
        TopLevel = @{ sku = @{ name = "[parameters('skuName')]" } }
        ExtraParams = @{ skuName = @{ type = 'string'; defaultValue = 'Standard_Microsoft' } }
        Example = @{ profileName = 'cdn-mycompany-prod' }
        NotManaged = @('Endpoints','Custom domains','WAF')
    }
    'api-management' = @{
        Title = 'API Management Module'
        Desc = 'Azure API Management service instance.'
        Type = 'Microsoft.ApiManagement/service'
        Api = '2023-05-01-preview'
        NameParam = 'serviceName'
        TopLevel = @{ sku = @{ name = "[parameters('skuName')]"; capacity = "[parameters('capacity')]" } }
        ExtraParams = @{
            skuName = @{ type = 'string'; defaultValue = 'Developer' }
            capacity = @{ type = 'int'; defaultValue = 1 }
            publisherEmail = @{ type = 'string' }
            publisherName = @{ type = 'string'; defaultValue = 'My Company' }
            virtualNetworkType = @{ type = 'string'; defaultValue = 'None' }
        }
        Props = @{ publisherEmail = "[parameters('publisherEmail')]"; publisherName = "[parameters('publisherName')]"; virtualNetworkType = "[parameters('virtualNetworkType')]" }
        Example = @{ serviceName = 'apim-mycompany-prod'; publisherEmail = 'apim-admin@mycompany.com' }
        NotManaged = @('APIs','Products','Policies')
    }
    'postgresql-flexible' = @{
        Title = 'PostgreSQL Flexible Server Module'
        Desc = 'Azure Database for PostgreSQL flexible server with secure defaults.'
        Type = 'Microsoft.DBforPostgreSQL/flexibleServers'
        Api = '2023-06-01-preview'
        NameParam = 'serverName'
        TopLevel = @{ sku = @{ name = "[parameters('skuName')]"; tier = "[parameters('skuTier')]" } }
        ExtraParams = @{
            skuName = @{ type = 'string'; defaultValue = 'Standard_B1ms' }
            skuTier = @{ type = 'string'; defaultValue = 'Burstable' }
            postgresVersion = @{ type = 'string'; defaultValue = '16' }
            storageSizeGB = @{ type = 'int'; defaultValue = 32 }
            backupRetentionDays = @{ type = 'int'; defaultValue = 7 }
            publicNetworkAccess = @{ type = 'string'; defaultValue = 'Disabled' }
            administratorLogin = @{ type = 'string'; defaultValue = 'pgadmin' }
            administratorLoginPassword = @{ type = 'securestring' }
        }
        Props = @{
            version = "[parameters('postgresVersion')]"
            administratorLogin = "[parameters('administratorLogin')]"
            administratorLoginPassword = "[parameters('administratorLoginPassword')]"
            storage = @{ storageSizeGB = "[parameters('storageSizeGB')]"; autoGrow = 'Enabled' }
            backup = @{ backupRetentionDays = "[parameters('backupRetentionDays')]" }
            network = @{ publicNetworkAccess = "[parameters('publicNetworkAccess')]" }
        }
        Example = @{ serverName = 'psql-mycompany-prod' }
        Security = @('Public network access disabled by default')
        NotManaged = @('Firewall rules','Private endpoints')
    }
    'virtual-machine' = @{
        Title = 'Virtual Machine Module'
        Desc = 'Linux VM with SSH key auth and system-assigned identity.'
        Type = 'Microsoft.Compute/virtualMachines'
        Api = '2023-09-01'
        NameParam = 'vmName'
        TopLevel = @{ identity = @{ type = 'SystemAssigned' } }
        ExtraParams = @{
            vmSize = @{ type = 'string'; defaultValue = 'Standard_B2s' }
            adminUsername = @{ type = 'string'; defaultValue = 'azureuser' }
            sshPublicKey = @{ type = 'string' }
            networkInterfaceId = @{ type = 'string' }
            osDiskType = @{ type = 'string'; defaultValue = 'Premium_LRS' }
        }
        Props = @{
            hardwareProfile = @{ vmSize = "[parameters('vmSize')]" }
            storageProfile = @{
                imageReference = @{ publisher = 'Canonical'; offer = '0001-com-ubuntu-server-jammy'; sku = '22_04-lts-gen2'; version = 'latest' }
                osDisk = @{ createOption = 'FromImage'; managedDisk = @{ storageAccountType = "[parameters('osDiskType')]" } }
            }
            osProfile = @{
                computerName = "[parameters('vmName')]"
                adminUsername = "[parameters('adminUsername')]"
                linuxConfiguration = @{
                    disablePasswordAuthentication = $true
                    ssh = @{ publicKeys = @(@{ path = "[concat('/home/', parameters('adminUsername'), '/.ssh/authorized_keys')]"; keyData = "[parameters('sshPublicKey')]" }) }
                }
            }
            networkProfile = @{ networkInterfaces = @(@{ id = "[parameters('networkInterfaceId')]" }) }
        }
        Example = @{ vmName = 'vm-mycompany-app-01' }
        Security = @('Password auth disabled','SSH key required')
        NotManaged = @('NIC creation','Extensions')
    }
    'load-balancer' = @{
        Title = 'Load Balancer Module'
        Desc = 'Azure Layer-4 load balancer (public or internal).'
        Type = 'Microsoft.Network/loadBalancers'
        Api = '2023-11-01'
        NameParam = 'loadBalancerName'
        TopLevel = @{ sku = @{ name = "[parameters('skuName')]" } }
        ExtraParams = @{
            skuName = @{ type = 'string'; defaultValue = 'Standard' }
            loadBalancerType = @{ type = 'string'; defaultValue = 'public' }
            publicIpAddressId = @{ type = 'string'; defaultValue = '' }
            subnetId = @{ type = 'string'; defaultValue = '' }
        }
        Props = @{
            frontendIPConfigurations = @(@{ name = 'frontend'; properties = @{} })
            backendAddressPools = @(@{ name = 'backend' })
        }
        Example = @{ loadBalancerName = 'lb-mycompany-prod' }
        NotManaged = @('Health probes','Backend pool members')
    }
    'application-gateway' = @{
        Title = 'Application Gateway Module'
        Desc = 'Azure Application Gateway v2 with WAF-capable SKU.'
        Type = 'Microsoft.Network/applicationGateways'
        Api = '2023-11-01'
        NameParam = 'applicationGatewayName'
        ExtraParams = @{
            skuName = @{ type = 'string'; defaultValue = 'WAF_v2' }
            skuTier = @{ type = 'string'; defaultValue = 'WAF_v2' }
            capacity = @{ type = 'int'; defaultValue = 2 }
            subnetId = @{ type = 'string' }
            publicIpAddressId = @{ type = 'string' }
        }
        Props = @{
            sku = @{ name = "[parameters('skuName')]"; tier = "[parameters('skuTier')]"; capacity = "[parameters('capacity')]" }
            gatewayIPConfigurations = @(@{ name = 'gateway-ip'; properties = @{ subnet = @{ id = "[parameters('subnetId')]" } } })
            frontendIPConfigurations = @(@{ name = 'frontend-ip'; properties = @{ publicIPAddress = @{ id = "[parameters('publicIpAddressId')]" } } })
            frontendPorts = @(@{ name = 'http-port'; properties = @{ port = 80 } })
            backendAddressPools = @(@{ name = 'backend-pool' })
        }
        Example = @{ applicationGatewayName = 'agw-mycompany-prod' }
        Security = @('WAF_v2 SKU by default')
        NotManaged = @('SSL certificates','Custom WAF rules')
    }
    'function-app' = @{
        Title = 'Function App Module'
        Desc = 'Azure Function App on Linux with HTTPS-only and managed identity.'
        Type = 'Microsoft.Web/sites'
        Api = '2023-12-01'
        NameParam = 'functionAppName'
        TopLevel = @{ kind = 'functionapp,linux'; identity = @{ type = 'SystemAssigned' } }
        ExtraParams = @{
            appServicePlanId = @{ type = 'string' }
            storageAccountConnectionString = @{ type = 'securestring' }
            linuxFxVersion = @{ type = 'string'; defaultValue = 'Python|3.11' }
            workerRuntime = @{ type = 'string'; defaultValue = 'python' }
        }
        Props = @{
            serverFarmId = "[parameters('appServicePlanId')]"
            httpsOnly = $true
            siteConfig = @{
                linuxFxVersion = "[parameters('linuxFxVersion')]"
                minTlsVersion = '1.2'
                ftpsState = 'Disabled'
                appSettings = @(
                    @{ name = 'AzureWebJobsStorage'; value = "[parameters('storageAccountConnectionString')]" }
                    @{ name = 'FUNCTIONS_EXTENSION_VERSION'; value = '~4' }
                    @{ name = 'FUNCTIONS_WORKER_RUNTIME'; value = "[parameters('workerRuntime')]" }
                )
            }
        }
        Example = @{ functionAppName = 'func-mycompany-api-prod' }
        Security = @('HTTPS only','TLS 1.2 minimum','FTPS disabled')
        NotManaged = @('App Service plan','Application Insights')
    }
    'aks' = @{
        Title = 'AKS Module'
        Desc = 'Azure Kubernetes Service with system-assigned identity and Azure CNI.'
        Type = 'Microsoft.ContainerService/managedClusters'
        Api = '2024-01-01'
        NameParam = 'clusterName'
        TopLevel = @{ identity = @{ type = 'SystemAssigned' }; sku = @{ name = 'Base'; tier = "[parameters('skuTier')]" } }
        ExtraParams = @{
            dnsPrefix = @{ type = 'string' }
            nodeCount = @{ type = 'int'; defaultValue = 3 }
            nodeVmSize = @{ type = 'string'; defaultValue = 'Standard_D2s_v3' }
            skuTier = @{ type = 'string'; defaultValue = 'Standard' }
        }
        Props = @{
            dnsPrefix = "[parameters('dnsPrefix')]"
            agentPoolProfiles = @(@{
                name = 'system'; count = "[parameters('nodeCount')]"; vmSize = "[parameters('nodeVmSize')]"
                mode = 'System'; osType = 'Linux'; type = 'VirtualMachineScaleSets'
            })
            networkProfile = @{ networkPlugin = 'azure'; loadBalancerSku = 'standard' }
        }
        Example = @{ clusterName = 'aks-mycompany-prod'; dnsPrefix = 'mycompany-prod' }
        Security = @('System-assigned identity','Standard load balancer SKU')
        NotManaged = @('Private cluster','AAD integration')
    }
    'container-apps' = @{
        Title = 'Container Apps Module'
        Desc = 'Azure Container App with managed identity and HTTPS ingress.'
        Type = 'Microsoft.App/containerApps'
        Api = '2023-05-01'
        NameParam = 'containerAppName'
        TopLevel = @{ identity = @{ type = 'SystemAssigned' } }
        ExtraParams = @{
            managedEnvironmentId = @{ type = 'string' }
            containerImage = @{ type = 'string'; defaultValue = 'mcr.microsoft.com/azuredocs/containerapps-helloworld:latest' }
            externalIngress = @{ type = 'bool'; defaultValue = $true }
            targetPort = @{ type = 'int'; defaultValue = 80 }
            minReplicas = @{ type = 'int'; defaultValue = 1 }
            maxReplicas = @{ type = 'int'; defaultValue = 3 }
            cpu = @{ type = 'string'; defaultValue = '0.5' }
            memory = @{ type = 'string'; defaultValue = '1Gi' }
        }
        Props = @{
            managedEnvironmentId = "[parameters('managedEnvironmentId')]"
            configuration = @{
                ingress = @{ external = "[parameters('externalIngress')]"; targetPort = "[parameters('targetPort')]"; allowInsecure = $false }
            }
            template = @{
                containers = @(@{ name = 'app'; image = "[parameters('containerImage')]"; resources = @{ cpu = "[json(parameters('cpu'))]"; memory = "[parameters('memory')]" } })
                scale = @{ minReplicas = "[parameters('minReplicas')]"; maxReplicas = "[parameters('maxReplicas')]" }
            }
        }
        Example = @{ containerAppName = 'ca-mycompany-api-prod' }
        Security = @('HTTPS ingress','Insecure traffic disabled')
        NotManaged = @('Container Apps Environment','Dapr')
    }
}

foreach ($key in $generic.Keys) {
    $cfg = $generic[$key]
    $dir = New-ModuleDir $key
    $nameParam = if ($cfg.NameParam) { $cfg.NameParam } else { ($key -replace '-','') + 'Name' }
    if (-not $cfg.NameParam) { $nameParam = switch ($key) { default { ($key.Split('-') | ForEach-Object { $_ }) -join ''; break } } }

    # Fix name params per module
    $nameParam = switch ($key) {
        'key-vault-secret' { 'secretName'; break }
        'key-vault-key' { 'keyName'; break }
        'nsg' { 'nsgName'; break }
        'vnet' { 'vnetName'; break }
        'container-registry' { 'registryName'; break }
        'rbac-role' { 'identityName'; break }
        'storage-queue' { 'queueName'; break }
        'storage-share' { 'shareName'; break }
        'service-bus-queue' { 'queueName'; break }
        'service-bus-topic' { 'topicName'; break }
        'event-hubs' { 'namespaceName'; break }
        'cdn' { 'profileName'; break }
        'api-management' { 'serviceName'; break }
        'postgresql-flexible' { 'serverName'; break }
        'virtual-machine' { 'vmName'; break }
        'load-balancer' { 'loadBalancerName'; break }
        'application-gateway' { 'applicationGatewayName'; break }
        'function-app' { 'functionAppName'; break }
        'aks' { 'clusterName'; break }
        'container-apps' { 'containerAppName'; break }
        default { 'resourceName' }
    }

    $resourceName = if ($cfg.NameExpr) { $cfg.NameExpr } else { "[parameters('$nameParam')]" }
    $resource = @{
        type = $cfg.Type
        apiVersion = $cfg.Api
        name = $resourceName
        location = '[resourceGroup().location]'
        tags = (Get-TagsExpr $key)
    }
    if ($cfg.TopLevel) { foreach ($k in $cfg.TopLevel.Keys) { $resource[$k] = $cfg.TopLevel[$k] } }
    if ($cfg.PropsExpr) { $resource.properties = $cfg.PropsExpr } elseif ($cfg.Props) { $resource.properties = $cfg.Props }

    $params = Get-CommonTagParams
    $params[$nameParam] = @{ type = 'string' }
    if ($cfg.ExtraParams) { foreach ($k in $cfg.ExtraParams.Keys) { $params[$k] = $cfg.ExtraParams[$k] } }

    $tpl = @{
        '`$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#'
        contentVersion = '1.0.0.0'
        metadata = @{ description = $cfg.Desc }
        parameters = $params
        resources = @($resource)
        outputs = @{
            resourceId = @{ type = 'string'; value = "[resourceId('$($cfg.Type)', $($resourceName -replace '\[|\]|parameters\(|\)|''|concat\(|\)|/| |,.*', ''))]" }
            resourceName = @{ type = 'string'; value = "[parameters('$nameParam')]" }
        }
    }
    # Simpler output resourceId
    $typeParts = $cfg.Type -split '/'
    $outputId = if ($cfg.NameExpr) {
        "[resourceId('$($cfg.Type)', split('$resourceName', '/')[0], split('$resourceName', '/')[1])]"
    } else {
        "[resourceId('$($cfg.Type)', parameters('$nameParam'))]"
    }
    if ($cfg.NameExpr -match 'concat') {
        if ($key -match 'key-vault') {
            $tpl.outputs.resourceId.value = "[resourceId('$($cfg.Type)', parameters('keyVaultName'), parameters('$nameParam'))]"
        } elseif ($key -match 'storage-|service-bus') {
            $parent = if ($key -match 'storage') { 'storageAccountName' } else { 'namespaceName' }
            $tpl.outputs.resourceId.value = "[resourceId('$($cfg.Type)', parameters('$parent'), parameters('$nameParam'))]"
        }
    } else {
        $tpl.outputs.resourceId.value = "[resourceId('$($cfg.Type)', parameters('$nameParam'))]"
    }

    Write-JsonFile (Join-Path $dir 'template.json') $tpl

    $exampleParams = @{
        environment = @{ value = 'prod' }
        project = @{ value = 'mycompany' }
        owner = @{ value = 'platform-team' }
        commonTags = @{ value = @{ Purpose = ($key -replace '-',' ') } }
    }
    if ($cfg.Example) {
        foreach ($ek in $cfg.Example.Keys) { $exampleParams[$ek] = @{ value = $cfg.Example[$ek] } }
    } else {
        $exampleParams[$nameParam] = @{ value = "$key-prod" }
    }
    Write-JsonFile (Join-Path $dir 'parameters.example.json') @{
        '`$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'
        contentVersion = '1.0.0.0'
        parameters = $exampleParams
    }

    $sec = if ($cfg.Security) { $cfg.Security } else { @('Standard tagging and secure defaults where applicable') }
    $nm = if ($cfg.NotManaged) { $cfg.NotManaged } else { @('Downstream integrations in separate modules or stacks') }
    (New-Readme $key $cfg.Title $cfg.Desc $sec $nm) | Set-Content (Join-Path $dir 'README.md') -Encoding UTF8
}

Write-Host "Generated $($modules.Count) ARM modules under $ArmModules"
