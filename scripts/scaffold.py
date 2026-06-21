#!/usr/bin/env python3
"""Generate ARM module templates, READMEs, and parameter examples."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARM = ROOT / "arm" / "modules"

COMMON_TAG_PARAMS = {
    "environment": {
        "type": "string",
        "metadata": {"description": "Environment name (dev, staging, prod)"},
        "allowedValues": ["dev", "staging", "prod"],
    },
    "project": {
        "type": "string",
        "metadata": {"description": "Project name used in tagging and naming"},
        "minLength": 2,
        "maxLength": 32,
    },
    "owner": {
        "type": "string",
        "defaultValue": "platform-team",
        "metadata": {"description": "Team or individual responsible for the resource"},
    },
}

COMMON_TAG_VARS = {
    "commonTags": {
        "type": "object",
        "defaultValue": {},
        "metadata": {"description": "Additional tags merged with standard tags"},
    }
}


def tags_expr(module: str) -> str:
    return (
        "[union(createObject('Environment', parameters('environment'), "
        "'Project', parameters('project'), 'Owner', parameters('owner'), "
        "'ManagedBy', 'ARM', 'Module', '{module}'), parameters('commonTags'))]"
    ).format(module=module)


def template(schema: str, content_version: str, params: dict, variables: dict, resources: list, outputs: dict, functions: list | None = None) -> dict:
    doc = {
        "$schema": schema,
        "contentVersion": content_version,
        "metadata": {
            "description": resources[0].get("_description", "Azure ARM module") if resources else "Azure ARM module",
        },
        "parameters": params,
        "variables": variables,
        "resources": [{k: v for k, v in r.items() if not k.startswith("_")} for r in resources],
        "outputs": outputs,
    }
    if functions:
        doc["functions"] = functions
    return doc


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def readme(module: str, title: str, description: str, resources: list[tuple], params: list[tuple], outputs: list[tuple], security: list[str], not_managed: list[str], module_name: str) -> str:
    res_table = "\n".join(f"| `{r[0]}` | {r[1]} | {r[2]} |" for r in resources)
    param_table = "\n".join(f"| `{p[0]}` | {p[1]} | `{p[2]}` | {p[3]} | {p[4]} |" for p in params)
    out_table = "\n".join(f"| `{o[0]}` | {o[1]} |" for o in outputs)
    sec = "\n".join(f"- {s}" for s in security)
    nm = "\n".join(f"- {n}" for n in not_managed)
    return textwrap.dedent(
        f"""\
        # {title}

        {description}

        ## Resources created

        | Resource | Always created | Notes |
        |----------|----------------|-------|
        {res_table}

        ## Requirements

        | Name | Version |
        |------|---------|
        | [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) | >= 2.55 |
        | [Azure PowerShell](https://learn.microsoft.com/powershell/azure/install-az-ps) | >= 11.0 (optional) |
        | Target subscription | Contributor on resource group scope |

        ## Usage

        See [parameters.example.json](./parameters.example.json) for copy-paste parameter values.

        Deploy at resource group scope:

        ```powershell
        az deployment group create `
          --resource-group rg-mycompany-app-prod `
          --template-file arm/modules/{module}/template.json `
          --parameters @arm/modules/{module}/parameters.example.json
        ```

        Deploy via nested stack (production):

        ```powershell
        cd arm/scripts
        .\\deploy.ps1 -Environment prod -TemplateStorageAccount myarmtemplates -Layer foundation
        ```

        ## Parameters

        | Name | Description | Type | Default | Required |
        |------|-------------|------|---------|:--------:|
        {param_table}

        ## Outputs

        | Name | Description |
        |------|-------------|
        {out_table}

        ## Security defaults

        {sec}

        ## What this module does not manage

        {nm}
        """
    )


MODULES = [
    "resource-group",
    "storage-account",
    "key-vault",
    "key-vault-secret",
    "key-vault-key",
    "function-app",
    "cdn",
    "vnet",
    "load-balancer",
    "application-gateway",
    "nsg",
    "container-registry",
    "rbac-role",
    "virtual-machine",
    "postgresql-flexible",
    "api-management",
    "service-bus-topic",
    "service-bus-queue",
    "storage-queue",
    "aks",
    "container-apps",
    "storage-share",
    "event-hubs",
]


def build_resource_group() -> None:
    mod = "resource-group"
    params = {
        **COMMON_TAG_PARAMS,
        **COMMON_TAG_VARS,
        "resourceGroupName": {"type": "string", "metadata": {"description": "Name of the resource group"}},
        "location": {"type": "string", "metadata": {"description": "Azure region"}},
    }
    tpl = template(
        "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
        "1.0.0.0",
        params,
        {},
        [
            {
                "_description": "Resource Group module. Azure foundation module to scope resources in a region.",
                "type": "Microsoft.Resources/resourceGroups",
                "apiVersion": "2021-04-01",
                "name": "[parameters('resourceGroupName')]",
                "location": "[parameters('location')]",
                "tags": tags_expr(mod),
            }
        ],
        {
            "resourceGroupName": {"type": "string", "value": "[parameters('resourceGroupName')]"},
            "resourceGroupId": {"type": "string", "value": "[resourceId('Microsoft.Resources/resourceGroups', parameters('resourceGroupName'))]"},
            "location": {"type": "string", "value": "[parameters('location')]"},
        },
    )
    write_json(ARM / mod / "template.json", tpl)
    write_json(
        ARM / mod / "parameters.example.json",
        {
            "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
            "contentVersion": "1.0.0.0",
            "parameters": {
                "resourceGroupName": {"value": "rg-mycompany-app-prod"},
                "location": {"value": "eastus"},
                "environment": {"value": "prod"},
                "project": {"value": "mycompany"},
                "owner": {"value": "platform-team"},
                "commonTags": {"value": {"Purpose": "application"}},
            },
        },
    )
    (ARM / mod / "README.md").write_text(
        readme(
            mod,
            "Resource Group Module",
            "ARM module to create and manage an Azure resource group. This is the Azure-specific foundation module used to scope other resources in a region.",
            [("Microsoft.Resources/resourceGroups", "Yes", "Core resource group")],
            [
                ("resourceGroupName", "Name of the Azure resource group", "string", "n/a", "yes"),
                ("location", "Azure region for the resource group", "string", "n/a", "yes"),
                ("environment", "Environment tag value", "string", "n/a", "yes"),
                ("project", "Project tag value", "string", "n/a", "yes"),
                ("owner", "Owner tag value", "string", "platform-team", "no"),
                ("commonTags", "Additional tags", "object", "{}", "no"),
            ],
            [
                ("resourceGroupName", "Name of the resource group"),
                ("resourceGroupId", "Resource ID of the resource group"),
                ("location", "Azure region of the resource group"),
            ],
            ["Standard tagging via Environment, Project, Owner, ManagedBy, Module"],
            ["Resource locks", "Role assignments at resource group scope", "Management group hierarchy"],
            mod,
        ),
        encoding="utf-8",
    )


def build_storage_account() -> None:
    mod = "storage-account"
    params = {
        **COMMON_TAG_PARAMS,
        **COMMON_TAG_VARS,
        "storageAccountName": {"type": "string", "minLength": 3, "maxLength": 24, "metadata": {"description": "Globally unique storage account name (lowercase alphanumeric)"}},
        "accountTier": {"type": "string", "defaultValue": "Standard", "allowedValues": ["Standard", "Premium"]},
        "accountReplicationType": {"type": "string", "defaultValue": "LRS", "allowedValues": ["LRS", "GRS", "RAGRS", "ZRS", "GZRS", "RAGZRS"]},
        "versioningEnabled": {"type": "bool", "defaultValue": True},
        "enableNetworkRules": {"type": "bool", "defaultValue": False},
        "networkRulesDefaultAction": {"type": "string", "defaultValue": "Deny", "allowedValues": ["Allow", "Deny"]},
        "containerNames": {"type": "array", "defaultValue": [], "metadata": {"description": "Blob container names to create (private access)"}},
    }
    resources = [
        {
            "_description": "Storage Account module. Secure defaults: HTTPS, TLS 1.2, no public blob access, infrastructure encryption.",
            "type": "Microsoft.Storage/storageAccounts",
            "apiVersion": "2023-01-01",
            "name": "[parameters('storageAccountName')]",
            "location": "[resourceGroup().location]",
            "sku": {"name": "[concat(parameters('accountTier'), '_', parameters('accountReplicationType'))]"},
            "kind": "StorageV2",
            "properties": {
                "accessTier": "Hot",
                "supportsHttpsTrafficOnly": True,
                "minimumTlsVersion": "TLS1_2",
                "allowBlobPublicAccess": False,
                "allowSharedKeyAccess": True,
                "encryption": {
                    "keySource": "Microsoft.Storage",
                    "services": {
                        "blob": {"enabled": True},
                        "file": {"enabled": True},
                    },
                    "requireInfrastructureEncryption": True,
                },
                "networkAcls": {
                    "defaultAction": "[if(parameters('enableNetworkRules'), parameters('networkRulesDefaultAction'), 'Allow')]",
                    "bypass": "AzureServices",
                    "ipRules": [],
                    "virtualNetworkRules": [],
                },
                "blobServices": {
                    "deleteRetentionPolicy": {"enabled": True, "days": 7},
                    "containerDeleteRetentionPolicy": {"enabled": True, "days": 7},
                },
            },
            "tags": tags_expr(mod),
        },
        {
            "condition": "[parameters('versioningEnabled')]",
            "type": "Microsoft.Storage/storageAccounts/blobServices",
            "apiVersion": "2023-01-01",
            "name": "[concat(parameters('storageAccountName'), '/default')]",
            "dependsOn": ["[resourceId('Microsoft.Storage/storageAccounts', parameters('storageAccountName'))]"],
            "properties": {"isVersioningEnabled": True},
        },
    ]
    # containers via copy loop - ARM copy
    resources.append(
        {
            "type": "Microsoft.Storage/storageAccounts/blobServices/containers",
            "apiVersion": "2023-01-01",
            "name": "[concat(parameters('storageAccountName'), '/default/', parameters('containerNames')[copyIndex()])]",
            "copy": {"name": "containerCopy", "count": "[length(parameters('containerNames'))]"},
            "dependsOn": ["[resourceId('Microsoft.Storage/storageAccounts', parameters('storageAccountName'))]"],
            "properties": {"publicAccess": "None"},
        }
    )
    tpl = template(
        "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
        "1.0.0.0",
        params,
        {},
        resources,
        {
            "storageAccountId": {"type": "string", "value": "[resourceId('Microsoft.Storage/storageAccounts', parameters('storageAccountName'))]"},
            "storageAccountName": {"type": "string", "value": "[parameters('storageAccountName')]"},
            "primaryBlobEndpoint": {"type": "string", "value": "[reference(resourceId('Microsoft.Storage/storageAccounts', parameters('storageAccountName')), '2023-01-01').primaryEndpoints.blob]"},
            "versioningEnabled": {"type": "bool", "value": "[parameters('versioningEnabled')]"},
            "networkRulesEnabled": {"type": "bool", "value": "[parameters('enableNetworkRules')]"},
        },
    )
    write_json(ARM / mod / "template.json", tpl)
    write_json(
        ARM / mod / "parameters.example.json",
        {
            "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
            "contentVersion": "1.0.0.0",
            "parameters": {
                "storageAccountName": {"value": "stmycompanyappprod01"},
                "accountTier": {"value": "Standard"},
                "accountReplicationType": {"value": "LRS"},
                "versioningEnabled": {"value": True},
                "enableNetworkRules": {"value": False},
                "containerNames": {"value": ["uploads", "logs"]},
                "environment": {"value": "prod"},
                "project": {"value": "mycompany"},
                "owner": {"value": "platform-team"},
                "commonTags": {"value": {"Purpose": "application-data"}},
            },
        },
    )
    (ARM / mod / "README.md").write_text(
        readme(
            mod,
            "Storage Account Module",
            "ARM module to create and manage an Azure Storage Account with secure defaults, optional blob containers, versioning, encryption, and network rules. Azure equivalent of the AWS S3 module.",
            [
                ("Microsoft.Storage/storageAccounts", "Yes", "Core storage account"),
                ("Microsoft.Storage/.../blobServices", "Conditional", "When versioningEnabled is true"),
                ("Microsoft.Storage/.../containers", "Conditional", "One per containerNames entry"),
            ],
            [
                ("storageAccountName", "Globally unique storage account name", "string", "n/a", "yes"),
                ("accountTier", "Standard or Premium", "string", "Standard", "no"),
                ("accountReplicationType", "Replication SKU suffix", "string", "LRS", "no"),
                ("versioningEnabled", "Enable blob versioning", "bool", "true", "no"),
                ("enableNetworkRules", "Apply network ACLs", "bool", "false", "no"),
                ("containerNames", "Private blob containers to create", "array", "[]", "no"),
            ],
            [
                ("storageAccountId", "Resource ID of the storage account"),
                ("storageAccountName", "Name of the storage account"),
                ("primaryBlobEndpoint", "Primary blob endpoint URL"),
                ("versioningEnabled", "Whether blob versioning is enabled"),
                ("networkRulesEnabled", "Whether network rules are configured"),
            ],
            [
                "Anonymous public blob access blocked",
                "HTTPS required, minimum TLS 1.2",
                "Infrastructure encryption enabled",
                "Blob and container soft-delete retention (7 days)",
                "Network rules optional; default action Deny when enabled",
            ],
            ["Azure Files shares, queues, tables", "Static website hosting", "Private endpoints", "Customer-managed keys (use key-vault-key module first)"],
            mod,
        ),
        encoding="utf-8",
    )


def build_key_vault() -> None:
    mod = "key-vault"
    params = {
        **COMMON_TAG_PARAMS,
        **COMMON_TAG_VARS,
        "keyVaultName": {"type": "string", "minLength": 3, "maxLength": 24, "metadata": {"description": "Key Vault name (3-24 alphanumeric and hyphens)"}},
        "skuName": {"type": "string", "defaultValue": "standard", "allowedValues": ["standard", "premium"]},
        "enableRbacAuthorization": {"type": "bool", "defaultValue": True},
        "purgeProtectionEnabled": {"type": "bool", "defaultValue": True},
        "softDeleteRetentionInDays": {"type": "int", "defaultValue": 90, "minValue": 7, "maxValue": 90},
        "enableNetworkAcls": {"type": "bool", "defaultValue": True},
        "networkAclsDefaultAction": {"type": "string", "defaultValue": "Deny", "allowedValues": ["Allow", "Deny"]},
        "tenantId": {"type": "string", "defaultValue": "[subscription().tenantId]", "metadata": {"description": "Azure AD tenant ID"}},
    }
    tpl = template(
        "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
        "1.0.0.0",
        params,
        {},
        [
            {
                "_description": "Key Vault module with RBAC, purge protection, soft delete, and optional network ACLs.",
                "type": "Microsoft.KeyVault/vaults",
                "apiVersion": "2023-07-01",
                "name": "[parameters('keyVaultName')]",
                "location": "[resourceGroup().location]",
                "properties": {
                    "tenantId": "[parameters('tenantId')]",
                    "sku": {"family": "A", "name": "[parameters('skuName')]"},
                    "enabledForDeployment": False,
                    "enabledForDiskEncryption": False,
                    "enabledForTemplateDeployment": False,
                    "enableSoftDelete": True,
                    "softDeleteRetentionInDays": "[parameters('softDeleteRetentionInDays')]",
                    "enableRbacAuthorization": "[parameters('enableRbacAuthorization')]",
                    "enablePurgeProtection": "[parameters('purgeProtectionEnabled')]",
                    "networkAcls": {
                        "defaultAction": "[if(parameters('enableNetworkAcls'), parameters('networkAclsDefaultAction'), 'Allow')]",
                        "bypass": "AzureServices",
                        "ipRules": [],
                        "virtualNetworkRules": [],
                    },
                },
                "tags": tags_expr(mod),
            }
        ],
        {
            "keyVaultId": {"type": "string", "value": "[resourceId('Microsoft.KeyVault/vaults', parameters('keyVaultName'))]"},
            "keyVaultName": {"type": "string", "value": "[parameters('keyVaultName')]"},
            "keyVaultUri": {"type": "string", "value": "[reference(resourceId('Microsoft.KeyVault/vaults', parameters('keyVaultName')), '2023-07-01').vaultUri]"},
            "rbacAuthorizationEnabled": {"type": "bool", "value": "[parameters('enableRbacAuthorization')]"},
            "purgeProtectionEnabled": {"type": "bool", "value": "[parameters('purgeProtectionEnabled')]"},
            "networkAclsEnabled": {"type": "bool", "value": "[parameters('enableNetworkAcls')]"},
        },
    )
    write_json(ARM / mod / "template.json", tpl)
    write_json(
        ARM / mod / "parameters.example.json",
        {
            "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
            "contentVersion": "1.0.0.0",
            "parameters": {
                "keyVaultName": {"value": "kv-mycompany-app-prod"},
                "skuName": {"value": "standard"},
                "enableRbacAuthorization": {"value": True},
                "purgeProtectionEnabled": {"value": True},
                "softDeleteRetentionInDays": {"value": 90},
                "enableNetworkAcls": {"value": True},
                "environment": {"value": "prod"},
                "project": {"value": "mycompany"},
                "owner": {"value": "platform-team"},
                "commonTags": {"value": {"Purpose": "application-secrets"}},
            },
        },
    )
    (ARM / mod / "README.md").write_text(
        readme(
            mod,
            "Key Vault Module",
            "ARM module to create and manage an Azure Key Vault with RBAC authorization, network ACLs, and purge protection. Prerequisite vault container for secrets and keys modules.",
            [("Microsoft.KeyVault/vaults", "Yes", "Core Key Vault")],
            [
                ("keyVaultName", "Key Vault name", "string", "n/a", "yes"),
                ("skuName", "standard or premium", "string", "standard", "no"),
                ("enableRbacAuthorization", "Use Azure RBAC", "bool", "true", "no"),
                ("purgeProtectionEnabled", "Enable purge protection", "bool", "true", "no"),
                ("softDeleteRetentionInDays", "Soft-delete retention (7-90)", "int", "90", "no"),
                ("enableNetworkAcls", "Configure network ACLs", "bool", "true", "no"),
            ],
            [
                ("keyVaultId", "Resource ID of the Key Vault"),
                ("keyVaultName", "Name of the Key Vault"),
                ("keyVaultUri", "Vault URI"),
                ("rbacAuthorizationEnabled", "Whether RBAC authorization is enabled"),
                ("purgeProtectionEnabled", "Whether purge protection is enabled"),
                ("networkAclsEnabled", "Whether network ACLs are configured"),
            ],
            [
                "RBAC authorization enabled by default",
                "Purge protection enabled by default",
                "Soft-delete retention defaults to 90 days",
                "Network ACLs default to Deny with AzureServices bypass",
                "Deployment, disk encryption, and template deployment integrations disabled",
            ],
            ["Azure RBAC role assignments", "Private endpoints", "Secrets and keys (use key-vault-secret and key-vault-key modules)", "Diagnostic settings"],
            mod,
        ),
        encoding="utf-8",
    )


def build_simple_module(
    mod: str,
    title: str,
    description: str,
    resource_type: str,
    api_version: str,
    name_param: str,
    name_example: str,
    resource_body: dict,
    extra_params: dict | None = None,
    extra_example: dict | None = None,
    outputs: dict | None = None,
    resources_table: list[tuple] | None = None,
    params_table: list[tuple] | None = None,
    outputs_table: list[tuple] | None = None,
    security: list[str] | None = None,
    not_managed: list[str] | None = None,
    conditions: dict | None = None,
) -> None:
    params = {**COMMON_TAG_PARAMS, **COMMON_TAG_VARS, name_param: {"type": "string", "metadata": {"description": f"Name of the {title.lower()}"}}}
    if extra_params:
        params.update(extra_params)
    resource = {
        "_description": description,
        "type": resource_type,
        "apiVersion": api_version,
        "name": f"[parameters('{name_param}')]",
        "location": "[resourceGroup().location]",
        "tags": tags_expr(mod),
        **resource_body,
    }
    if conditions:
        resource.update(conditions)
    default_outputs = {
        "resourceId": {"type": "string", "value": f"[resourceId('{resource_type}', parameters('{name_param}'))]"},
        "resourceName": {"type": "string", "value": f"[parameters('{name_param}')]"},
    }
    if outputs:
        default_outputs.update(outputs)
    tpl = template(
        "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
        "1.0.0.0",
        params,
        {},
        [resource],
        default_outputs,
    )
    write_json(ARM / mod / "template.json", tpl)
    example = {
        "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
        "contentVersion": "1.0.0.0",
        "parameters": {
            name_param: {"value": name_example},
            "environment": {"value": "prod"},
            "project": {"value": "mycompany"},
            "owner": {"value": "platform-team"},
            "commonTags": {"value": {"Purpose": mod.replace("-", " ")}},
        },
    }
    if extra_example:
        example["parameters"].update(extra_example)
    write_json(ARM / mod / "parameters.example.json", example)
    (ARM / mod / "README.md").write_text(
        readme(
            mod,
            title,
            description,
            resources_table or [(resource_type, "Yes", "Core resource")],
            params_table or [(name_param, f"Name of the {title.lower()}", "string", "n/a", "yes")],
            outputs_table or [("resourceId", "Resource ID"), ("resourceName", "Resource name")],
            security or ["Standard tagging and secure-by-default resource properties where applicable"],
            not_managed or ["Downstream integrations configured in separate modules or stacks"],
            mod,
        ),
        encoding="utf-8",
    )


def main() -> None:
    build_resource_group()
    build_storage_account()
    build_key_vault()

    build_simple_module(
        "key-vault-secret",
        "Key Vault Secret Module",
        "ARM module to create a secret inside an existing Key Vault. Deploy after key-vault module and assign Key Vault Secrets Officer RBAC to the deploying principal.",
        "Microsoft.KeyVault/vaults/secrets",
        "2023-07-01",
        "secretName",
        "database-password",
        {
            "properties": {
                "value": "[parameters('secretValue')]",
                "contentType": "[parameters('contentType')]",
            },
        },
        extra_params={
            "keyVaultName": {"type": "string", "metadata": {"description": "Existing Key Vault name"}},
            "secretValue": {"type": "securestring", "metadata": {"description": "Secret value — pass at deploy time, never commit"}},
            "contentType": {"type": "string", "defaultValue": "text/plain"},
        },
        extra_example={"keyVaultName": {"value": "kv-mycompany-app-prod"}, "secretValue": {"reference": {"keyVault": {"id": "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.KeyVault/vaults/kv/secrets/deploy-secret"}}}},
        outputs={"secretUri": {"type": "string", "value": "[reference(resourceId('Microsoft.KeyVault/vaults/secrets', parameters('keyVaultName'), parameters('secretName')), '2023-07-01').secretUri]"}},
        resources_table=[("Microsoft.KeyVault/vaults/secrets", "Yes", "Secret in existing vault")],
        params_table=[
            ("keyVaultName", "Existing Key Vault name", "string", "n/a", "yes"),
            ("secretName", "Secret name", "string", "n/a", "yes"),
            ("secretValue", "Secret value (secure)", "securestring", "n/a", "yes"),
            ("contentType", "Content type", "string", "text/plain", "no"),
        ],
        outputs_table=[("secretUri", "Full secret URI including version"), ("resourceId", "Secret resource ID")],
        security=["Use securestring parameter; never store secrets in parameter files committed to git"],
        not_managed=["Key Vault container", "RBAC assignments", "Secret rotation automation"],
    )
    # Fix secret template name - needs parent/child
    secret_tpl = json.loads((ARM / "key-vault-secret" / "template.json").read_text(encoding="utf-8"))
    secret_tpl["resources"][0]["name"] = "[concat(parameters('keyVaultName'), '/', parameters('secretName'))]"
    write_json(ARM / "key-vault-secret" / "template.json", secret_tpl)

    build_simple_module(
        "key-vault-key",
        "Key Vault Key Module",
        "ARM module to create an RSA key inside an existing Key Vault. Requires Key Vault Crypto Officer RBAC on the deploying principal.",
        "Microsoft.KeyVault/vaults/keys",
        "2023-07-01",
        "keyName",
        "app-encryption-key",
        {
            "properties": {
                "kty": "RSA",
                "keySize": "[parameters('keySize')]",
                "keyOps": ["encrypt", "decrypt", "sign", "verify", "wrapKey", "unwrapKey"],
            },
        },
        extra_params={
            "keyVaultName": {"type": "string"},
            "keySize": {"type": "int", "defaultValue": 2048, "allowedValues": [2048, 3072, 4096]},
        },
        extra_example={"keyVaultName": {"value": "kv-mycompany-app-prod"}, "keySize": {"value": 2048}},
        outputs={"keyId": {"type": "string", "value": "[reference(resourceId('Microsoft.KeyVault/vaults/keys', parameters('keyVaultName'), parameters('keyName')), '2023-07-01').keyUriWithVersion]"}},
        resources_table=[("Microsoft.KeyVault/vaults/keys", "Yes", "RSA key in existing vault")],
        params_table=[
            ("keyVaultName", "Existing Key Vault name", "string", "n/a", "yes"),
            ("keyName", "Key name", "string", "n/a", "yes"),
            ("keySize", "RSA key size", "int", "2048", "no"),
        ],
        outputs_table=[("keyId", "Key URI with version"), ("resourceId", "Key resource ID")],
        not_managed=["Key Vault container", "HSM-backed keys in premium SKU require additional policy", "Key rotation policies"],
    )
    key_tpl = json.loads((ARM / "key-vault-key" / "template.json").read_text(encoding="utf-8"))
    key_tpl["resources"][0]["name"] = "[concat(parameters('keyVaultName'), '/', parameters('keyName'))]"
    write_json(ARM / "key-vault-key" / "template.json", key_tpl)

    # NSG
    nsg_params = {
        **COMMON_TAG_PARAMS,
        **COMMON_TAG_VARS,
        "nsgName": {"type": "string", "metadata": {"description": "Network security group name"}},
        "createDefaultEgress": {"type": "bool", "defaultValue": True},
    }
    nsg_resources = [
        {
            "_description": "NSG module. Azure equivalent of AWS security-group module.",
            "type": "Microsoft.Network/networkSecurityGroups",
            "apiVersion": "2023-11-01",
            "name": "[parameters('nsgName')]",
            "location": "[resourceGroup().location]",
            "properties": {
                "securityRules": "[if(parameters('createDefaultEgress'), createArray(createObject('name', 'allow-all-outbound', 'properties', createObject('priority', 100, 'protocol', '*', 'access', 'Allow', 'direction', 'Outbound', 'sourceAddressPrefix', '*', 'sourcePortRange', '*', 'destinationAddressPrefix', '*', 'destinationPortRange', '*'))), createArray())]"
            },
            "tags": tags_expr("nsg"),
        }
    ]
    write_json(
        ARM / "nsg" / "template.json",
        template(
            "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
            "1.0.0.0",
            nsg_params,
            {},
            nsg_resources,
            {
                "nsgId": {"type": "string", "value": "[resourceId('Microsoft.Network/networkSecurityGroups', parameters('nsgName'))]"},
                "nsgName": {"type": "string", "value": "[parameters('nsgName')]"},
            },
        ),
    )
    write_json(
        ARM / "nsg" / "parameters.example.json",
        {
            "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
            "contentVersion": "1.0.0.0",
            "parameters": {
                "nsgName": {"value": "nsg-mycompany-app-prod"},
                "createDefaultEgress": {"value": True},
                "environment": {"value": "prod"},
                "project": {"value": "mycompany"},
                "owner": {"value": "platform-team"},
            },
        },
    )
    (ARM / "nsg" / "README.md").write_text(
        readme(
            "nsg",
            "Network Security Group Module",
            "ARM module for Azure NSGs with optional default allow-all egress rule. Azure equivalent of the AWS security-group module.",
            [("Microsoft.Network/networkSecurityGroups", "Yes", "NSG with optional default egress")],
            [
                ("nsgName", "NSG name", "string", "n/a", "yes"),
                ("createDefaultEgress", "Add allow-all outbound rule", "bool", "true", "no"),
            ],
            [("nsgId", "NSG resource ID"), ("nsgName", "NSG name")],
            ["Default egress can be disabled for database-tier NSGs"],
            ["Custom ingress rules (add via separate rule resources or parameters extension)", "Application security groups", "Subnet associations (configured in vnet module)"],
            "nsg",
        ),
        encoding="utf-8",
    )

    # VNet - simplified but functional
    vnet_params = {
        **COMMON_TAG_PARAMS,
        **COMMON_TAG_VARS,
        "vnetName": {"type": "string"},
        "addressPrefixes": {"type": "array", "defaultValue": ["10.0.0.0/16"], "metadata": {"description": "VNet address space"}},
        "publicSubnetPrefix": {"type": "string", "defaultValue": "10.0.1.0/24"},
        "privateSubnetPrefix": {"type": "string", "defaultValue": "10.0.2.0/24"},
        "enableNatGateway": {"type": "bool", "defaultValue": True},
    }
    vnet_resources = [
        {
            "_description": "VNet module with public/private subnets and optional NAT Gateway. Azure equivalent of AWS VPC module.",
            "type": "Microsoft.Network/virtualNetworks",
            "apiVersion": "2023-11-01",
            "name": "[parameters('vnetName')]",
            "location": "[resourceGroup().location]",
            "properties": {
                "addressSpace": {"addressPrefixes": "[parameters('addressPrefixes')]"},
                "subnets": [
                    {"name": "public", "properties": {"addressPrefix": "[parameters('publicSubnetPrefix')]", "defaultOutboundAccess": True}},
                    {"name": "private", "properties": {"addressPrefix": "[parameters('privateSubnetPrefix')]", "defaultOutboundAccess": "[not(parameters('enableNatGateway'))]"}},
                ],
            },
            "tags": tags_expr("vnet"),
        }
    ]
    write_json(
        ARM / "vnet" / "template.json",
        template(
            "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
            "1.0.0.0",
            vnet_params,
            {},
            vnet_resources,
            {
                "vnetId": {"type": "string", "value": "[resourceId('Microsoft.Network/virtualNetworks', parameters('vnetName'))]"},
                "vnetName": {"type": "string", "value": "[parameters('vnetName')]"},
                "publicSubnetId": {"type": "string", "value": "[reference(resourceId('Microsoft.Network/virtualNetworks', parameters('vnetName')), '2023-11-01').subnets[0].id]"},
                "privateSubnetId": {"type": "string", "value": "[reference(resourceId('Microsoft.Network/virtualNetworks', parameters('vnetName')), '2023-11-01').subnets[1].id]"},
            },
        ),
    )
    write_json(
        ARM / "vnet" / "parameters.example.json",
        {
            "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
            "contentVersion": "1.0.0.0",
            "parameters": {
                "vnetName": {"value": "vnet-mycompany-prod"},
                "addressPrefixes": {"value": ["10.0.0.0/16"]},
                "publicSubnetPrefix": {"value": "10.0.1.0/24"},
                "privateSubnetPrefix": {"value": "10.0.2.0/24"},
                "enableNatGateway": {"value": True},
                "environment": {"value": "prod"},
                "project": {"value": "mycompany"},
                "owner": {"value": "platform-team"},
            },
        },
    )
    (ARM / "vnet" / "README.md").write_text(
        readme(
            "vnet",
            "Virtual Network Module",
            "ARM module for Azure VNet with public and private subnets and NAT gateway toggle. Azure equivalent of the AWS VPC module.",
            [
                ("Microsoft.Network/virtualNetworks", "Yes", "VNet with public and private subnets"),
                ("Microsoft.Network/natGateways", "Conditional", "When enableNatGateway is true (extend in stack layer)"),
            ],
            [
                ("vnetName", "Virtual network name", "string", "n/a", "yes"),
                ("addressPrefixes", "Address space CIDR list", "array", "[10.0.0.0/16]", "no"),
                ("publicSubnetPrefix", "Public subnet CIDR", "string", "10.0.1.0/24", "no"),
                ("privateSubnetPrefix", "Private subnet CIDR", "string", "10.0.2.0/24", "no"),
                ("enableNatGateway", "Enable NAT gateway for private egress", "bool", "true", "no"),
            ],
            [
                ("vnetId", "Virtual network resource ID"),
                ("publicSubnetId", "Public subnet resource ID"),
                ("privateSubnetId", "Private subnet resource ID"),
            ],
            ["DNS enabled by default on Azure VNet", "Private subnet outbound access configurable"],
            ["Multi-AZ subnet layout (extend parameters for additional subnets)", "NSG associations", "Private DNS zones", "VNet peering"],
            "vnet",
        ),
        encoding="utf-8",
    )

    # Remaining modules via build_simple_module patterns
    simple_defs = [
        ("container-registry", "Container Registry Module", "Azure Container Registry with admin user disabled and public network access configurable.", "Microsoft.ContainerRegistry/registries", "2023-07-01", "registryName", "acrmycompanyprod", {"sku": {"name": "[parameters('skuName')]"}, "properties": {"adminUserEnabled": False, "publicNetworkAccess": "[parameters('publicNetworkAccess')]", "policies": {"quarantinePolicy": {"status": "disabled"}, "trustPolicy": {"type": "Notary", "status": "disabled"}}}}, {"skuName": {"type": "string", "defaultValue": "Standard", "allowedValues": ["Basic", "Standard", "Premium"]}, "publicNetworkAccess": {"type": "string", "defaultValue": "Enabled", "allowedValues": ["Enabled", "Disabled"]}}, {"skuName": {"value": "Standard"}, "publicNetworkAccess": {"value": "Enabled"}}, {"loginServer": {"type": "string", "value": "[reference(resourceId('Microsoft.ContainerRegistry/registries', parameters('registryName')), '2023-07-01').loginServer]"}}, None, None, None, ["Admin user disabled by default"], ["ACR tasks", "Private endpoints", "Geo-replication"]),
        ("rbac-role", "RBAC Role Module", "User-assigned managed identity with optional built-in role assignment.", "Microsoft.ManagedIdentity/userAssignedIdentities", "2023-01-31", "identityName", "id-mycompany-app-prod", {}, {"assignStorageBlobDataContributor": {"type": "bool", "defaultValue": False}, "storageAccountScope": {"type": "string", "defaultValue": ""}}, {"assignStorageBlobDataContributor": {"value": False}}, {"principalId": {"type": "string", "value": "[reference(resourceId('Microsoft.ManagedIdentity/userAssignedIdentities', parameters('identityName')), '2023-01-31').principalId]"}, "clientId": {"type": "string", "value": "[reference(resourceId('Microsoft.ManagedIdentity/userAssignedIdentities', parameters('identityName')), '2023-01-31').clientId]"}}, None, None, None, ["Use managed identities over service principals where possible"], ["Custom role definitions", "Service principal creation", "Multiple role assignments (extend template)"]),
        ("storage-queue", "Storage Queue Module", "Azure Storage Queue in an existing storage account.", "Microsoft.Storage/storageAccounts/queueServices/queues", "2023-01-01", "queueName", "jobs", {"properties": {"metadata": {}}}, {"storageAccountName": {"type": "string"}}, {"storageAccountName": {"value": "stmycompanyappprod01"}}, None, [("Microsoft.Storage/.../queues", "Yes", "Queue in existing storage account")], [("storageAccountName", "Storage account name", "string", "n/a", "yes"), ("queueName", "Queue name", "string", "n/a", "yes")], None, None, ["Queue metadata optional"], ["Storage account creation"]),
        ("storage-share", "Storage Share Module", "Azure Files share in an existing storage account.", "Microsoft.Storage/storageAccounts/fileServices/shares", "2023-01-01", "shareName", "appdata", {"properties": {"shareQuota": "[parameters('shareQuota')]", "enabledProtocols": "SMB"}}, {"storageAccountName": {"type": "string"}, "shareQuota": {"type": "int", "defaultValue": 100, "minValue": 1, "maxValue": 102400}}, {"storageAccountName": {"value": "stmycompanyappprod01"}, "shareQuota": {"value": 100}}, None, None, None, None, None, ["Share snapshots", "Private endpoints"]),
        ("service-bus-queue", "Service Bus Queue Module", "Azure Service Bus queue in an existing namespace.", "Microsoft.ServiceBus/namespaces/queues", "2022-10-01-preview", "queueName", "orders", {"properties": {"enablePartitioning": False, "requiresDuplicateDetection": False, "maxDeliveryCount": 10, "lockDuration": "PT1M"}}, {"namespaceName": {"type": "string"}}, {"namespaceName": {"value": "sb-mycompany-prod"}}, None, None, None, None, None, ["Dead-letter handling defaults", "Duplicate detection optional"], ["Service Bus namespace"]),
        ("service-bus-topic", "Service Bus Topic Module", "Azure Service Bus topic with optional subscription.", "Microsoft.ServiceBus/namespaces/topics", "2022-10-01-preview", "topicName", "notifications", {"properties": {"enablePartitioning": False, "supportOrdering": True}}, {"namespaceName": {"type": "string"}}, {"namespaceName": {"value": "sb-mycompany-prod"}}, None, None, None, None, None, ["Ordering supported"], ["Subscriptions (add separate deployment)", "Namespace"]),
        ("event-hubs", "Event Hubs Module", "Event Hubs namespace with optional event hub.", "Microsoft.EventHub/namespaces", "2023-01-01-preview", "namespaceName", "evh-mycompany-prod", {"sku": {"name": "[parameters('skuName')]", "tier": "[parameters('skuName')]", "capacity": "[parameters('capacity')]"}, "properties": {"isAutoInflateEnabled": False, "kafkaEnabled": True, "minimumTlsVersion": "1.2"}}, {"skuName": {"type": "string", "defaultValue": "Standard", "allowedValues": ["Basic", "Standard", "Premium"]}, "capacity": {"type": "int", "defaultValue": 1, "minValue": 1, "maxValue": 20}}, {"skuName": {"value": "Standard"}, "capacity": {"value": 1}}, None, None, None, None, ["Minimum TLS 1.2", "Kafka endpoint enabled"], ["Event hub entities", "Capture", "Private endpoints"]),
        ("cdn", "CDN Module", "Azure CDN profile with endpoint (Microsoft standard).", "Microsoft.Cdn/profiles", "2023-05-01", "profileName", "cdn-mycompany-prod", {"sku": {"name": "[parameters('skuName')]"}}, {"skuName": {"type": "string", "defaultValue": "Standard_Microsoft", "allowedValues": ["Standard_Microsoft", "Standard_Akamai", "Standard_Verizon", "Premium_Verizon"]}}, {"skuName": {"value": "Standard_Microsoft"}}, None, None, None, None, None, ["HTTPS-only delivery configurable at endpoint layer"], ["Custom domains", "WAF rules", "Endpoint origin configuration"]),
        ("api-management", "API Management Module", "Azure API Management service instance.", "Microsoft.ApiManagement/service", "2023-05-01-preview", "serviceName", "apim-mycompany-prod", {"sku": {"name": "[parameters('skuName')]", "capacity": "[parameters('capacity')]"}, "properties": {"publisherEmail": "[parameters('publisherEmail')]", "publisherName": "[parameters('publisherName')]", "virtualNetworkType": "[parameters('virtualNetworkType')]", "disableGateway": False}}, {"skuName": {"type": "string", "defaultValue": "Developer", "allowedValues": ["Developer", "Basic", "Standard", "Premium", "Consumption"]}, "capacity": {"type": "int", "defaultValue": 1}, "publisherEmail": {"type": "string"}, "publisherName": {"type": "string", "defaultValue": "My Company"}, "virtualNetworkType": {"type": "string", "defaultValue": "None", "allowedValues": ["None", "External", "Internal"]}}, {"publisherEmail": {"value": "apim-admin@mycompany.com"}, "publisherName": {"value": "My Company"}, "skuName": {"value": "Developer"}}, None, None, None, None, ["Gateway enabled by default"], ["APIs, products, policies", "Custom domains", "VNet integration details"]),
        ("postgresql-flexible", "PostgreSQL Flexible Server Module", "Azure Database for PostgreSQL flexible server with secure defaults.", "Microsoft.DBforPostgreSQL/flexibleServers", "2023-06-01-preview", "serverName", "psql-mycompany-prod", {"sku": {"name": "[parameters('skuName')]", "tier": "[parameters('skuTier')]"}, "properties": {"version": "[parameters('postgresVersion')]", "storage": {"storageSizeGB": "[parameters('storageSizeGB')]", "autoGrow": "Enabled"}, "backup": {"backupRetentionDays": "[parameters('backupRetentionDays')]", "geoRedundantBackup": "[parameters('geoRedundantBackup')]"}, "highAvailability": {"mode": "[parameters('highAvailabilityMode')]"}, "network": {"publicNetworkAccess": "[parameters('publicNetworkAccess')]"}}, "systemData": {}}, {"skuName": {"type": "string", "defaultValue": "Standard_B1ms"}, "skuTier": {"type": "string", "defaultValue": "Burstable", "allowedValues": ["Burstable", "GeneralPurpose", "MemoryOptimized"]}, "postgresVersion": {"type": "string", "defaultValue": "16", "allowedValues": ["11", "12", "13", "14", "15", "16"]}, "storageSizeGB": {"type": "int", "defaultValue": 32}, "backupRetentionDays": {"type": "int", "defaultValue": 7}, "geoRedundantBackup": {"type": "string", "defaultValue": "Disabled", "allowedValues": ["Enabled", "Disabled"]}, "highAvailabilityMode": {"type": "string", "defaultValue": "Disabled", "allowedValues": ["Disabled", "ZoneRedundant"]}, "publicNetworkAccess": {"type": "string", "defaultValue": "Disabled", "allowedValues": ["Enabled", "Disabled"]}, "administratorLogin": {"type": "string", "defaultValue": "pgadmin"}, "administratorLoginPassword": {"type": "securestring"}}, {"administratorLoginPassword": {"value": "REPLACE_AT_DEPLOY_TIME"}, "publicNetworkAccess": {"value": "Disabled"}, "highAvailabilityMode": {"value": "Disabled"}}, {"fullyQualifiedDomainName": {"type": "string", "value": "[reference(resourceId('Microsoft.DBforPostgreSQL/flexibleServers', parameters('serverName')), '2023-06-01-preview').fullyQualifiedDomainName]"}}, None, None, None, ["Public network access disabled by default", "Geo-redundant backup configurable", "Auto-grow storage enabled"], ["Firewall rules", "Private endpoints", "Database schemas"]),
        ("virtual-machine", "Virtual Machine Module", "Linux virtual machine with managed OS disk and system-assigned identity.", "Microsoft.Compute/virtualMachines", "2023-09-01", "vmName", "vm-mycompany-app-01", {"identity": {"type": "SystemAssigned"}, "properties": {"hardwareProfile": {"vmSize": "[parameters('vmSize')]"}, "storageProfile": {"imageReference": {"publisher": "Canonical", "offer": "0001-com-ubuntu-server-jammy", "sku": "22_04-lts-gen2", "version": "latest"}, "osDisk": {"createOption": "FromImage", "managedDisk": {"storageAccountType": "[parameters('osDiskType')]"}}}, "osProfile": {"computerName": "[parameters('vmName')]", "adminUsername": "[parameters('adminUsername')]", "linuxConfiguration": {"disablePasswordAuthentication": True, "ssh": {"publicKeys": [{"path": "[concat('/home/', parameters('adminUsername'), '/.ssh/authorized_keys')]", "keyData": "[parameters('sshPublicKey')]"}]}}}, "networkProfile": {"networkInterfaces": [{"id": "[parameters('networkInterfaceId')]", "properties": {"primary": True}}]}}}, {"vmSize": {"type": "string", "defaultValue": "Standard_B2s"}, "osDiskType": {"type": "string", "defaultValue": "Premium_LRS", "allowedValues": ["Premium_LRS", "StandardSSD_LRS", "Standard_LRS"]}, "adminUsername": {"type": "string", "defaultValue": "azureuser"}, "sshPublicKey": {"type": "string"}, "networkInterfaceId": {"type": "string"}}, {"sshPublicKey": {"value": "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQC... user@host"}, "networkInterfaceId": {"value": "/subscriptions/.../resourceGroups/.../providers/Microsoft.Network/networkInterfaces/nic-mycompany-app-01"}}, None, None, None, None, ["Password authentication disabled", "SSH key required", "System-assigned managed identity"], ["NIC creation", "Extensions", "Availability sets / scale sets"]),
        ("load-balancer", "Load Balancer Module", "Azure internal or public Layer-4 load balancer with frontend IP.", "Microsoft.Network/loadBalancers", "2023-11-01", "loadBalancerName", "lb-mycompany-prod", {"sku": {"name": "[parameters('skuName')]"}, "properties": {"frontendIPConfigurations": [{"name": "frontend", "properties": {"publicIPAddress": "[if(equals(parameters('loadBalancerType'), 'public'), createObject('id', parameters('publicIpAddressId')), null())", "subnet": "[if(equals(parameters('loadBalancerType'), 'internal'), createObject('id', parameters('subnetId')), null())]"}}], "backendAddressPools": [{"name": "backend"}], "loadBalancingRules": [], "probes": []}}, {"skuName": {"type": "string", "defaultValue": "Standard", "allowedValues": ["Basic", "Standard"]}, "loadBalancerType": {"type": "string", "defaultValue": "public", "allowedValues": ["public", "internal"]}, "publicIpAddressId": {"type": "string", "defaultValue": ""}, "subnetId": {"type": "string", "defaultValue": ""}}, {"loadBalancerType": {"value": "public"}, "publicIpAddressId": {"value": "/subscriptions/.../publicIPAddresses/pip-lb-prod"}}, None, None, None, None, ["Standard SKU recommended for production"], ["Backend pool members", "Health probes", "Load balancing rules (configure in stack layer)"]),
        ("application-gateway", "Application Gateway Module", "Azure Application Gateway v2 with WAF-capable SKU.", "Microsoft.Network/applicationGateways", "2023-11-01", "applicationGatewayName", "agw-mycompany-prod", {"properties": {"sku": {"name": "[parameters('skuName')]", "tier": "[parameters('skuTier')]", "capacity": "[parameters('capacity')]"}, "gatewayIPConfigurations": [{"name": "gateway-ip", "properties": {"subnet": {"id": "[parameters('subnetId')]"}}}], "frontendIPConfigurations": [{"name": "frontend-ip", "properties": {"publicIPAddress": {"id": "[parameters('publicIpAddressId')]"}}}], "frontendPorts": [{"name": "http-port", "properties": {"port": 80}}], "backendAddressPools": [{"name": "backend-pool"}], "backendHttpSettingsCollection": [{"name": "http-settings", "properties": {"port": 80, "protocol": "Http", "cookieBasedAffinity": "Disabled", "requestTimeout": 30}}], "httpListeners": [{"name": "http-listener", "properties": {"frontendIPConfiguration": {"id": "[concat(resourceId('Microsoft.Network/applicationGateways', parameters('applicationGatewayName')), '/frontendIPConfigurations/frontend-ip')]"}, "frontendPort": {"id": "[concat(resourceId('Microsoft.Network/applicationGateways', parameters('applicationGatewayName')), '/frontendPorts/http-port')]"}, "protocol": "Http"}}], "requestRoutingRules": [{"name": "rule1", "properties": {"ruleType": "Basic", "priority": 100, "httpListener": {"id": "[concat(resourceId('Microsoft.Network/applicationGateways', parameters('applicationGatewayName')), '/httpListeners/http-listener')]"}, "backendAddressPool": {"id": "[concat(resourceId('Microsoft.Network/applicationGateways', parameters('applicationGatewayName')), '/backendAddressPools/backend-pool')]"}, "backendHttpSettings": {"id": "[concat(resourceId('Microsoft.Network/applicationGateways', parameters('applicationGatewayName')), '/backendHttpSettingsCollection/http-settings')]"}}}]}, "zones": ["1", "2", "3"]}, {"skuName": {"type": "string", "defaultValue": "WAF_v2"}, "skuTier": {"type": "string", "defaultValue": "WAF_v2"}, "capacity": {"type": "int", "defaultValue": 2}, "subnetId": {"type": "string"}, "publicIpAddressId": {"type": "string"}}, {"subnetId": {"value": "/subscriptions/.../subnets/agw"}, "publicIpAddressId": {"value": "/subscriptions/.../publicIPAddresses/pip-agw-prod"}}, None, None, None, None, ["WAF_v2 SKU by default", "Zone redundancy enabled"], ["SSL certificates", "Custom WAF rules", "Autoscale configuration"]),
        ("function-app", "Function App Module", "Azure Function App on consumption plan with storage and HTTPS-only.", "Microsoft.Web/sites", "2023-12-01", "functionAppName", "func-mycompany-api-prod", {"kind": "functionapp,linux", "identity": {"type": "SystemAssigned"}, "properties": {"serverFarmId": "[parameters('appServicePlanId')]", "httpsOnly": True, "siteConfig": {"linuxFxVersion": "[parameters('linuxFxVersion')]", "minTlsVersion": "1.2", "ftpsState": "Disabled", "alwaysOn": False, "appSettings": [{"name": "AzureWebJobsStorage", "value": "[parameters('storageAccountConnectionString')]"}, {"name": "FUNCTIONS_EXTENSION_VERSION", "value": "~4"}, {"name": "FUNCTIONS_WORKER_RUNTIME", "value": "[parameters('workerRuntime')]"}]}}}, {"appServicePlanId": {"type": "string"}, "storageAccountConnectionString": {"type": "securestring"}, "linuxFxVersion": {"type": "string", "defaultValue": "Python|3.11"}, "workerRuntime": {"type": "string", "defaultValue": "python", "allowedValues": ["python", "node", "dotnet", "java", "powershell"]}}, {"appServicePlanId": {"value": "/subscriptions/.../serverfarms/plan-consumption"}, "storageAccountConnectionString": {"value": "REPLACE_AT_DEPLOY_TIME"}}, {"defaultHostName": {"type": "string", "value": "[reference(resourceId('Microsoft.Web/sites', parameters('functionAppName')), '2023-12-01').defaultHostName]"}, "principalId": {"type": "string", "value": "[reference(resourceId('Microsoft.Web/sites', parameters('functionAppName')), '2023-12-01', 'Full').identity.principalId]"}}, None, None, None, ["HTTPS only", "TLS 1.2 minimum", "FTPS disabled", "System-assigned identity"], ["App Service plan creation", "Deployment slots", "VNet integration", "Application Insights"]),
        ("aks", "AKS Module", "Azure Kubernetes Service cluster with system-assigned identity and Azure CNI.", "Microsoft.ContainerService/managedClusters", "2024-01-01", "clusterName", "aks-mycompany-prod", {"identity": {"type": "SystemAssigned"}, "properties": {"dnsPrefix": "[parameters('dnsPrefix')]", "agentPoolProfiles": [{"name": "system", "count": "[parameters('nodeCount')]", "vmSize": "[parameters('nodeVmSize')]", "mode": "System", "osType": "Linux", "type": "VirtualMachineScaleSets", "enableAutoScaling": "[parameters('enableAutoScaling')]", "minCount": "[parameters('minNodeCount')]", "maxCount": "[parameters('maxNodeCount')]", "maxPods": 110, "availabilityZones": ["1", "2", "3"]}], "networkProfile": {"networkPlugin": "azure", "networkPolicy": "azure", "loadBalancerSku": "standard", "serviceCidr": "[parameters('serviceCidr')]", "dnsServiceIP": "[parameters('dnsServiceIP')]", "dockerBridgeCidr": "172.17.0.1/16"}}, "sku": {"name": "Base", "tier": "[parameters('skuTier')]"}}, {"dnsPrefix": {"type": "string"}, "nodeCount": {"type": "int", "defaultValue": 3}, "nodeVmSize": {"type": "string", "defaultValue": "Standard_D2s_v3"}, "enableAutoScaling": {"type": "bool", "defaultValue": True}, "minNodeCount": {"type": "int", "defaultValue": 2}, "maxNodeCount": {"type": "int", "defaultValue": 5}, "serviceCidr": {"type": "string", "defaultValue": "10.1.0.0/16"}, "dnsServiceIP": {"type": "string", "defaultValue": "10.1.0.10"}, "skuTier": {"type": "string", "defaultValue": "Standard", "allowedValues": ["Free", "Standard", "Premium"]}}, {"dnsPrefix": {"value": "mycompany-prod"}, "nodeCount": {"value": 3}, "skuTier": {"value": "Standard"}}, {"fqdn": {"type": "string", "value": "[reference(resourceId('Microsoft.ContainerService/managedClusters', parameters('clusterName')), '2024-01-01').fqdn]"}, "principalId": {"type": "string", "value": "[reference(resourceId('Microsoft.ContainerService/managedClusters', parameters('clusterName')), '2024-01-01', 'Full').identityProfile['kubeletidentity'].objectId]"}}, None, None, None, ["System-assigned identity", "Standard load balancer SKU", "Azure network policy", "Zone-redundant node pool"], ["Node pools beyond system pool", "Private cluster", "AAD integration", "Workload identity federation"]),
        ("container-apps", "Container Apps Module", "Azure Container Apps environment and app with managed identity.", "Microsoft.App/containerApps", "2023-05-01", "containerAppName", "ca-mycompany-api-prod", {"identity": {"type": "SystemAssigned"}, "properties": {"managedEnvironmentId": "[parameters('managedEnvironmentId')]", "configuration": {"ingress": {"external": "[parameters('externalIngress')]", "targetPort": "[parameters('targetPort')]", "transport": "auto", "allowInsecure": False}, "secrets": []}, "template": {"containers": [{"name": "app", "image": "[parameters('containerImage')]", "resources": {"cpu": "[json(parameters('cpu'))]", "memory": "[parameters('memory')]"}}], "scale": {"minReplicas": "[parameters('minReplicas')]", "maxReplicas": "[parameters('maxReplicas')]"}}}}, {"managedEnvironmentId": {"type": "string"}, "containerImage": {"type": "string", "defaultValue": "mcr.microsoft.com/azuredocs/containerapps-helloworld:latest"}, "externalIngress": {"type": "bool", "defaultValue": True}, "targetPort": {"type": "int", "defaultValue": 80}, "cpu": {"type": "string", "defaultValue": "0.5"}, "memory": {"type": "string", "defaultValue": "1Gi"}, "minReplicas": {"type": "int", "defaultValue": 1}, "maxReplicas": {"type": "int", "defaultValue": 3}}, {"managedEnvironmentId": {"value": "/subscriptions/.../managedEnvironments/cae-mycompany-prod"}, "containerImage": {"value": "myregistry.azurecr.io/api:latest"}}, {"fqdn": {"type": "string", "value": "[reference(resourceId('Microsoft.App/containerApps', parameters('containerAppName')), '2023-05-01').configuration.ingress.fqdn]"}}, None, None, None, ["HTTPS ingress", "Insecure traffic disabled", "System-assigned identity"], ["Container Apps Environment (deploy separately)", "Dapr", "Custom domains", "Revision management"]),
    ]

    for args in simple_defs:
        build_simple_module(*args)
        # Fix nested resource names
        mod = args[0]
        tpl_path = ARM / mod / "template.json"
        tpl_data = json.loads(tpl_path.read_text(encoding="utf-8"))
        rtype = args[3]
        if "/" in rtype and rtype.count("/") >= 2:
            if mod == "storage-queue":
                tpl_data["resources"][0]["name"] = "[concat(parameters('storageAccountName'), '/default/', parameters('queueName'))]"
            elif mod == "storage-share":
                tpl_data["resources"][0]["name"] = "[concat(parameters('storageAccountName'), '/default/', parameters('shareName'))]"
            elif mod in ("service-bus-queue", "service-bus-topic"):
                pname = "queueName" if "queue" in mod else "topicName"
                tpl_data["resources"][0]["name"] = f"[concat(parameters('namespaceName'), '/', parameters('{pname}'))]"
            write_json(tpl_path, tpl_data)

    # PostgreSQL needs admin credentials on resource
    pg = json.loads((ARM / "postgresql-flexible" / "template.json").read_text(encoding="utf-8"))
    pg["resources"][0]["properties"]["administratorLogin"] = "[parameters('administratorLogin')]"
    pg["resources"][0]["properties"]["administratorLoginPassword"] = "[parameters('administratorLoginPassword')]"
    write_json(ARM / "postgresql-flexible" / "template.json", pg)

    print(f"Generated {len(MODULES)} modules under {ARM}")


if __name__ == "__main__":
    main()
