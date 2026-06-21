<#
.SYNOPSIS
  Upload ARM templates to Azure Storage and deploy layered stacks.

.DESCRIPTION
  Deployment workflow:
    1. Upload module and stack templates to a storage account container
    2. Deploy foundation -> network -> data -> application stacks in order

.PARAMETER Environment
  Target environment: dev, staging, prod

.PARAMETER TemplateStorageAccount
  Storage account name hosting nested ARM templates (must exist)

.PARAMETER TemplateContainer
  Blob container name (default: arm-templates)

.PARAMETER TemplateVersion
  Version prefix for immutable deployments (default: v1)

.PARAMETER Location
  Azure region (default: eastus)

.PARAMETER Project
  Project name used in deployment naming (default: mycompany)

.PARAMETER ResourceGroup
  Target resource group for deployments (created if missing for foundation)

.PARAMETER Layer
  Which stack to deploy: all, foundation, network, data, application

.EXAMPLE
  .\deploy.ps1 -Environment dev -TemplateStorageAccount myarmtemplates -Layer all
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('dev', 'staging', 'prod')]
    [string]$Environment,

    [Parameter(Mandatory = $true)]
    [string]$TemplateStorageAccount,

    [string]$TemplateContainer = 'arm-templates',
    [string]$TemplateVersion = 'v1',
    [string]$Location = 'eastus',
    [string]$Project = 'mycompany',
    [string]$ResourceGroup = '',
    [ValidateSet('all', 'foundation', 'network', 'data', 'application')]
    [string]$Layer = 'all'
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$ArmRoot = Join-Path $Root 'arm'

if ([string]::IsNullOrWhiteSpace($ResourceGroup)) {
    $ResourceGroup = "rg-$Project-app-$Environment"
}

function Get-TemplateBaseUri {
    $account = az storage account show --name $TemplateStorageAccount --query "primaryEndpoints.blob" -o tsv
    if (-not $account) { throw "Storage account not found: $TemplateStorageAccount" }
    return "$account$TemplateContainer/$TemplateVersion/"
}

function Upload-Templates {
    Write-Host "Ensuring container $TemplateContainer exists..."
    az storage container create `
        --account-name $TemplateStorageAccount `
        --name $TemplateContainer `
        --auth-mode login `
        --only-show-errors 2>$null | Out-Null

    Write-Host "Uploading templates to $TemplateStorageAccount/$TemplateContainer/$TemplateVersion/ ..."
    az storage blob upload-batch `
        --account-name $TemplateStorageAccount `
        --destination "$TemplateContainer/$TemplateVersion" `
        --source (Join-Path $ArmRoot 'modules') `
        --destination-path modules `
        --auth-mode login `
        --overwrite true | Out-Null

    az storage blob upload-batch `
        --account-name $TemplateStorageAccount `
        --destination "$TemplateContainer/$TemplateVersion" `
        --source (Join-Path $ArmRoot 'stacks') `
        --destination-path stacks `
        --auth-mode login `
        --overwrite true | Out-Null
}

function Ensure-ResourceGroup {
    $exists = az group exists --name $ResourceGroup
    if ($exists -eq 'false') {
        Write-Host "Creating resource group $ResourceGroup in $Location ..."
        az group create --name $ResourceGroup --location $Location --tags Environment=$Environment Project=$Project ManagedBy=ARM | Out-Null
    }
}

function Deploy-Stack {
    param(
        [string]$StackLayer,
        [string]$DeploymentName,
        [string]$TemplateFile,
        [string]$ParametersFile
    )

    if (-not (Test-Path $ParametersFile)) {
        throw "Parameter file not found: $ParametersFile"
    }

    Write-Host "Validating $StackLayer template..."
    az deployment group validate `
        --resource-group $ResourceGroup `
        --template-file $TemplateFile `
        --parameters "@$ParametersFile" | Out-Null

    $paramsJson = Get-Content $ParametersFile -Raw | ConvertFrom-Json
    $paramsJson.parameters.templateBaseUri.value = Get-TemplateBaseUri
    $tempParams = Join-Path $env:TEMP "arm-params-$StackLayer-$Environment.json"
    $paramsJson | ConvertTo-Json -Depth 20 | Set-Content $tempParams -Encoding UTF8

    Write-Host "Deploying $StackLayer stack as $DeploymentName ..."
    az deployment group create `
        --resource-group $ResourceGroup `
        --name $DeploymentName `
        --template-file $TemplateFile `
        --parameters "@$tempParams" `
        --only-show-errors

    if ($LASTEXITCODE -ne 0) {
        Remove-Item $tempParams -Force -ErrorAction SilentlyContinue
        throw "Stack deployment failed: $DeploymentName (exit code $LASTEXITCODE)"
    }

    Remove-Item $tempParams -Force -ErrorAction SilentlyContinue
    Write-Host "Stack $DeploymentName deployed successfully."
}

Ensure-ResourceGroup
Upload-Templates

$stacks = @(
    @{
        Layer      = 'foundation'
        Name       = "$Project-$Environment-foundation"
        Template   = Join-Path $ArmRoot 'stacks/foundation/template.json'
        Parameters = Join-Path $ArmRoot "parameters/foundation-$Environment.json"
    },
    @{
        Layer      = 'network'
        Name       = "$Project-$Environment-network"
        Template   = Join-Path $ArmRoot 'stacks/network/template.json'
        Parameters = Join-Path $ArmRoot "parameters/network-$Environment.json"
    },
    @{
        Layer      = 'data'
        Name       = "$Project-$Environment-data"
        Template   = Join-Path $ArmRoot 'stacks/data/template.json'
        Parameters = Join-Path $ArmRoot "parameters/data-$Environment.json"
    },
    @{
        Layer      = 'application'
        Name       = "$Project-$Environment-application"
        Template   = Join-Path $ArmRoot 'stacks/application/template.json'
        Parameters = Join-Path $ArmRoot "parameters/application-$Environment.json"
    }
)

foreach ($stack in $stacks) {
    if ($Layer -eq 'all' -or $Layer -eq $stack.Layer) {
        Deploy-Stack -StackLayer $stack.Layer -DeploymentName $stack.Name -TemplateFile $stack.Template -ParametersFile $stack.Parameters
    }
}

Write-Host "Done."
