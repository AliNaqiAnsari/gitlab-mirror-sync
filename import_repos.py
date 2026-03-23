#!/usr/bin/env python3
"""
GitLab Mirror Import Script
Imports all GitHub repos into GitLab with proper group mapping.
Uses HTTPS import with GitHub token for authentication.
"""

import json
import os
import sys
import time
import urllib.request
import urllib.error
import urllib.parse

GITLAB_URL = os.environ["GITLAB_URL"]
GITLAB_TOKEN = os.environ["GITLAB_TOKEN"]
GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]


def gitlab_api(method, endpoint, data=None):
    """Make a GitLab API request via curl subprocess to avoid Cloudflare blocks."""
    import subprocess
    url = f"{GITLAB_URL}/api/v4{endpoint}"
    cmd = ["curl", "-s", "-X", method, url, "-H", f"PRIVATE-TOKEN: {GITLAB_TOKEN}"]
    if data:
        cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(data)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.stdout.strip():
        return json.loads(result.stdout)
    return {}


def import_repo(github_org, repo_name, gitlab_namespace_id, gitlab_path=None):
    """Import a GitHub repo into GitLab as a new project."""
    path = gitlab_path or repo_name.lower().replace(" ", "-")
    import_url = f"https://oauth2:{GITHUB_TOKEN}@github.com/{github_org}/{repo_name}.git"

    data = {
        "name": repo_name,
        "path": path,
        "namespace_id": gitlab_namespace_id,
        "import_url": import_url,
        "visibility": "private",
        "mirror": False,
    }

    result = gitlab_api("POST", "/projects", data)
    if "id" in result:
        print(f"  OK  {repo_name} -> ID:{result['id']}")
        return result["id"]
    elif "message" in result:
        msg = result["message"]
        if "has already been taken" in str(msg):
            print(f"  SKIP {repo_name} (already exists)")
            return None
        else:
            print(f"  ERR {repo_name}: {msg}")
            return None
    else:
        print(f"  ERR {repo_name}: {result}")
        return None


# ============================================================
# GROUP ID MAPPING (from our creation step)
# ============================================================

# Top-level
G_ALI = 44
G_3LI = 45
G_AIR = 46
G_EIADA = 47

# ali/
G_ALI_PRODUCTS = 48
G_ALI_TOOLS = 49
G_ALI_ARCHIVE = 50

# 3li-global/
G_3LI_WEBSITE = 51
G_3LI_HRPILOT = 52
G_3LI_DATAPLATFORMS = 53
G_3LI_ZENDESK = 54
G_3LI_HUBSPOT = 55
G_3LI_LOGISTICS = 56
G_3LI_UTILITIES = 57
G_3LI_ARCHIVE = 58

# air-global/
G_AIR_ERPZOHO = 59
G_AIR_ERPZOHOEU = 60
G_AIR_SERVICEBUS = 61
G_AIR_OFFLINESALES = 62
G_AIR_INFRA = 63
G_AIR_BRANDS = 64
G_AIR_SHARED = 65
G_AIR_ZOHOMIGRATION = 66
G_AIR_ARCHIVE = 67

# air-global/brands/
G_OOKA = 68
G_HOOKAH_WHOLESALERS = 69
G_HOOKAH_SHISHA = 70
G_SOUTH_SMOKE = 71
G_VANT = 72
G_CROWN_SWITCH = 73
G_GLOBAL_HOOKAH = 74
G_ZOHO_EU_FORMS = 75

# air-global/erp-zoho/
G_ERPZOHO_PROD = 76
G_ERPZOHO_STAGING = 77
G_ERPZOHO_PREPROD = 78

# air-global/erp-zoho-eu/
G_ERPZOHOEU_PROD = 79
G_ERPZOHOEU_STAGING = 80
G_ERPZOHOEU_PREPROD = 81

# eiada/
G_EIADA_ANDROID = 82
G_EIADA_FLUTTER = 83
G_EIADA_BACKEND = 84
G_EIADA_WEB = 85


# ============================================================
# PERSONAL REPOS (AliNaqiAnsari) -> ali/ and 3li-global/
# ============================================================

PERSONAL_MAPPING = {
    # ali/products/
    "m365-migration-platform": G_ALI_PRODUCTS,
    "school-management-system": G_ALI_PRODUCTS,
    "AyaFlow-Chatflow-Builder": G_ALI_PRODUCTS,
    "zendesk-snooze-app": G_ALI_PRODUCTS,
    # ali/tools/
    "Pipedrive": G_ALI_TOOLS,
    "My-Twilio": G_ALI_TOOLS,
    # ali/archive/
    "3li-vaultwarden": G_ALI_ARCHIVE,
    # 3li-global/website/
    "3LI-Website": G_3LI_WEBSITE,
    # 3li-global/hr-pilot/
    "HR-Pilot": G_3LI_HRPILOT,
    # 3li-global/zendesk/
    "petroapp-zendesk": G_3LI_ZENDESK,
    "maxifyfx": G_3LI_ZENDESK,
    "sevenhr-zendesk": G_3LI_ZENDESK,
    "Future-Kid": G_3LI_ZENDESK,
    "ZeroBounce": G_3LI_ZENDESK,
    # air-global/
    "AIR-GLOBAL": G_AIR_ARCHIVE,
    "ksa-offline-sales-app": G_AIR_OFFLINESALES,
}


# ============================================================
# 3liGlobal ORG REPOS -> 3li-global/ and air-global/
# ============================================================

def map_3liglobal_repo(name):
    """Map a 3liGlobal org repo to the correct GitLab group."""

    # --- 3li-global/ ---
    if name in ("3li.Global-Website", "3li-Global-server", "ansari.global"):
        return G_3LI_WEBSITE
    if name in ("SyncWise-API", "SyncWise-Web", "Staging-SyncWise", "Integrate360", "DocsUploadOnAzure"):
        return G_3LI_DATAPLATFORMS
    if name in ("ZajelShipmate", "Production-ZajelShipmate"):
        return G_3LI_LOGISTICS
    if name in ("Holidays-API", "HS-Country-Update", "Forms"):
        return G_3LI_UTILITIES
    if name in ("Ali-delete-spam-hubspot", "Resal-Code", "Website-Code-Old",
                 "databeys.github.io", "build-cloudbeys"):
        return G_3LI_ARCHIVE

    # Zendesk projects
    if name in ("Zendesk-Backup-App", "WhatsApp-Connector-Zendesk", "Zendesk-Pyypl-Ticket",
                 "qualitenr-close-tickets", "mxl.zendesk.com",
                 "Databeys-Zendesk-Integrations", "DreamITReel-Workflow-Integration"):
        return G_3LI_ZENDESK

    # HubSpot projects
    if name in ("HubSpot-Themes", "OtherHubSpotIntegrations", "RDS-Xero-HubSpot",
                 "Databeys-HubSpot-Zoho-Integration", "TSL-CallRail-HubSpot-Integration"):
        return G_3LI_HUBSPOT

    # --- air-global/ ERP Zoho Production ---
    if name in ("Production-ERP-Zoho-Order", "Production-ERP-Zoho-Customer",
                 "Production-ERP-Zoho-Quotation", "Production-Zoho-ERP-Customer",
                 "Production-Zoho-ERP-Customer-Update", "Production-Zoho-ERP-Contact-Update",
                 "Production-Zoho-ERP-Address", "Production-Zoho-ERP-Additional-Contact",
                 "Production-Order-RequestHandler", "Production-Customer-RequestHandler",
                 "Production-Quotation-RequestHandler", "Production-Registration-Docs",
                 "DB-ORDER-ZOHO", "ExitB-Order-DB"):
        return G_ERPZOHO_PROD

    # ERP Zoho Staging
    if name in ("Staging-DB-ORDER-ZOHO", "Staging-ExitB-Order-DB",
                 "Staging-Order-RequestHandler", "Staging-Customer-RequestHandler",
                 "Staging-AIR-keyManager", "Staging-AIR-ERP-To-Zoho",
                 "Staging-Zoho-ERP-Customer", "Staging-Zoho-ERP-Customer-Update",
                 "Staging-Zoho-ERP-Address"):
        return G_ERPZOHO_STAGING

    # ERP Zoho PreProd
    if name in ("AIR-ERP-To-Zoho", "PrePod-AIR-ERP-To-Zoho",
                 "PrePod-ERP-Zoho-Order", "PrePod-ERP-ZOHO-Quotation",
                 "PrePod-ERP-Zoho-Customer", "PrePod-Zoho-ERP-Customer",
                 "PrePod-Zoho-ERP-Customer-Update", "PrePod-Zoho-ERP-Address",
                 "PrePod-Zoho-ERP-Additional-Contact",
                 "PrePod-Order-RequestHandler", "PrePod-Customer-RequestHandler",
                 "PrePod-Registration-Docs",
                 "PreProd-Zoho-ERP-Contact-Update",
                 "DB-ORDER-ZOHO-NAT-PRE", "ExitB-Order-DB-NAT-PRE"):
        return G_ERPZOHO_PREPROD

    # ERP Zoho EU Production
    if name in ("Prod-EU-ZOHO-ERP-Account-Creation", "Prod-EU-ZOHO-ERP-Account-Update",
                 "Production-ZOHO-EU-Create-Credit-Memo", "Production-ZOHO-EU-Order-CreationUpdation",
                 "Production-ZOHO-EU-Customer-CreationUpdation"):
        return G_ERPZOHOEU_PROD

    # ERP Zoho EU Staging
    if name in ("Staging-ZOHO-EU-Create-Credit-Memo", "Staging-ZOHO-EU-Order-CreationUpdation",
                 "Staging-ZOHO-EU-Customer-CreationUpdation"):
        return G_ERPZOHOEU_STAGING

    # ERP Zoho EU PreProd
    if name in ("PreProd-EU-ZOHO-ERP-Account-Creation", "PreProd-EU-ZOHO-ERP-Account-Update"):
        return G_ERPZOHOEU_PREPROD

    # EU Key Manager
    if name in ("ZOHO-EU-KeyManager", "AIR-keyManager"):
        return G_AIR_INFRA

    # Service Bus
    if name.endswith("Service-Bus") or name in ("AIR-Zoho-To-ERP-Address",
                                                  "AIR-Zoho-to-ERP-customer-update",
                                                  "ERP-Zoho-Service-Bus"):
        return G_AIR_SERVICEBUS

    # Offline Sales
    if name in ("air-global-offline-sales-agent-dashboard", "air-global-offline-sales-server",
                 "Offline-Sales-New-Store-Registration-Form"):
        return G_AIR_OFFLINESALES

    # OOKA brand
    if "OOKA" in name or "ooka" in name:
        return G_OOKA

    # Hookah Wholesalers / GHW
    if "GHW" in name or "hookah-wholesalers" in name.lower() or "Hookah-Wholsalers" in name or "Hookah-Wholesalers" in name:
        return G_HOOKAH_WHOLESALERS

    # HookahShisha
    if "HookahShisha" in name or "hookahshisha" in name.lower():
        return G_HOOKAH_SHISHA

    # South Smoke
    if "SouthSmoke" in name or "southsmoke" in name.lower():
        return G_SOUTH_SMOKE

    # VANT brand
    if name.startswith("Vant-") or "VANT" in name:
        return G_VANT

    # Crown Switch
    if "Crown" in name or "crown" in name.lower():
        return G_CROWN_SWITCH

    # Global Hookah
    if "global-hookah" in name.lower() or "Global-Hookah" in name:
        return G_GLOBAL_HOOKAH

    # Zoho EU Forms
    if "Zoho-EU" in name or "zoho-eu" in name.lower():
        return G_ZOHO_EU_FORMS
    if "Contact_Us_EU" in name:
        return G_ZOHO_EU_FORMS

    # Zoho Migration
    if "Zoho-Migration" in name:
        return G_AIR_ZOHOMIGRATION

    # Shared / cross-brand
    if name in ("iframe-script-for-form", "contact-us-iframe-script",
                 "Arabic_Contact-Us-Iframe-Script", "Arabic_Contact_Us-Form_OOKA_UAE",
                 "B2B-Lead-trial-Contact-Form", "AirGlobalEmailTemplates",
                 "Zoho-Documents"):
        return G_AIR_SHARED

    # Infrastructure
    if name in ("AIR-Other-Integrations",):
        return G_AIR_INFRA

    # Retail/Horeca contact forms
    if "retail-horeca" in name.lower():
        return G_ZOHO_EU_FORMS

    # Credit applications that don't match specific brands
    if "Credit-Application-Form" in name or "Credit-Limit-Increase" in name:
        return G_HOOKAH_WHOLESALERS

    # HubSpot integrations in org
    if "HubSpot" in name or "hubspot" in name.lower():
        return G_3LI_HUBSPOT

    # Submit-New-Address
    if "Submit-New-Address" in name:
        return G_HOOKAH_WHOLESALERS

    # Anything else -> archive
    return G_AIR_ARCHIVE


# ============================================================
# AlFakher2019 ORG -> air-global/
# ============================================================

def map_alfakher_repo(name):
    """Map an AlFakher2019 repo to the correct GitLab group."""

    # Production ERP
    if name.startswith("Prod-") and ("ERP" in name or "Zoho" in name or "RequestHandler" in name):
        if "EU" in name:
            return G_ERPZOHOEU_PROD
        return G_ERPZOHO_PROD

    # PreProd ERP
    if name.startswith("PreProd-") or name.startswith("PrePod-"):
        if "EU" in name:
            return G_ERPZOHOEU_PREPROD
        return G_ERPZOHO_PREPROD

    # Staging
    if name.startswith("Staging-"):
        if "EU" in name:
            return G_ERPZOHOEU_STAGING
        return G_ERPZOHO_STAGING

    # EU specific
    if name.startswith("EU-"):
        if "Prod" in name:
            return G_ERPZOHOEU_PROD
        elif "Staging" in name:
            return G_ERPZOHOEU_STAGING
        return G_ERPZOHOEU_PREPROD

    # OOKA
    if "OOKA" in name or "ooka" in name:
        return G_OOKA

    # VANT
    if "VANT" in name or "Vant" in name:
        return G_VANT

    # Crown Switch
    if "Crown" in name or "CrownSwitch" in name:
        return G_CROWN_SWITCH

    # Hookah B2B / USA Hookah
    if "USA-Hookah" in name or "Hookah-B2B" in name:
        return G_HOOKAH_WHOLESALERS

    # GHW
    if "GHW" in name:
        return G_HOOKAH_WHOLESALERS

    # HookahShisha
    if "HookahShisha" in name or "Hookah-Shisha" in name:
        return G_HOOKAH_SHISHA

    # South Smoke
    if "SouthSmoke" in name or "southsmoke" in name:
        return G_SOUTH_SMOKE

    # Global Hookah
    if "global-hookah" in name.lower() or "Global-Hookah" in name:
        return G_GLOBAL_HOOKAH

    # Infrastructure
    if name in ("al-fakher-platform-integrations", "al_fakher_aws_orchestration",
                 "al-fakher-qa", "FORM-IFRAME-Dynamic-height-script"):
        return G_AIR_INFRA

    # Registration docs
    if "Registration-Docs" in name:
        return G_ERPZOHO_PROD if "Prod" in name else G_ERPZOHO_PREPROD

    # Zoho Documents
    if "Zoho-Documents" in name or "Zoho-Migration" in name:
        return G_AIR_ZOHOMIGRATION

    # CRM-ZOHO (forms)
    if name.startswith("CRM-ZOHO"):
        if "USA" in name:
            return G_HOOKAH_WHOLESALERS
        if "EU" in name:
            return G_ZOHO_EU_FORMS
        return G_AIR_SHARED

    # Thank-You pages
    if "Thank" in name or "thank" in name:
        if "VANT" in name or "Vant" in name:
            return G_VANT
        if "CrownSwitch" in name or "Crown" in name:
            return G_CROWN_SWITCH
        if "EU" in name:
            return G_ZOHO_EU_FORMS
        if "OOKA" in name:
            return G_OOKA
        return G_AIR_SHARED

    # Legacy / old sites
    if name in ("alfakher-drupal", "shisha.com", "sparcsrussia-ecommerce",
                 "egypt-ecommerce", "SparksEcommerce", "alfakhergermany",
                 "AlFakher", "configurator"):
        return G_AIR_ARCHIVE

    # Fallback
    return G_AIR_SHARED


# ============================================================
# Eiada ORG -> eiada/
# ============================================================

EIADA_MAPPING = {
    "Eiada-Android-App": G_EIADA_ANDROID,
    "Eiada-Android-Pro": G_EIADA_ANDROID,
    "Updated-Reps": G_EIADA_ANDROID,
    "Eiada-App-Flutter": G_EIADA_FLUTTER,
    "Eiada-Pro-Flutter": G_EIADA_FLUTTER,
    "Eiada-APIs": G_EIADA_BACKEND,
    "Website": G_EIADA_WEB,
    "Eiada-Terms-and-Services": G_EIADA_WEB,
}


# ============================================================
# MAIN IMPORT
# ============================================================

def main():
    total = 0
    ok = 0
    skip = 0
    err = 0

    # Personal repos
    print("\n" + "=" * 60)
    print("IMPORTING: AliNaqiAnsari (Personal)")
    print("=" * 60)
    repos = json.load(open("/tmp/repos_personal.json"))
    for r in repos:
        name = r["name"]
        gid = PERSONAL_MAPPING.get(name)
        if gid is None:
            print(f"  UNMAPPED: {name}")
            err += 1
            continue
        total += 1
        result = import_repo("AliNaqiAnsari", name, gid)
        if result:
            ok += 1
        else:
            skip += 1
        time.sleep(0.5)  # Rate limit

    # 3liGlobal org repos
    print("\n" + "=" * 60)
    print("IMPORTING: 3liGlobal (Organization)")
    print("=" * 60)
    repos = json.load(open("/tmp/repos_3liglobal.json"))
    for r in repos:
        name = r["name"]
        gid = map_3liglobal_repo(name)
        total += 1
        result = import_repo("3liGlobal", name, gid)
        if result:
            ok += 1
        else:
            skip += 1
        time.sleep(0.5)

    # AlFakher2019 org repos
    print("\n" + "=" * 60)
    print("IMPORTING: AlFakher2019 (Client Organization)")
    print("=" * 60)
    repos = json.load(open("/tmp/repos_alfakher.json"))
    for r in repos:
        name = r["name"]
        gid = map_alfakher_repo(name)
        total += 1
        result = import_repo("AlFakher2019", name, gid)
        if result:
            ok += 1
        else:
            skip += 1
        time.sleep(0.5)

    # Eiada org repos
    print("\n" + "=" * 60)
    print("IMPORTING: Eiada (Organization)")
    print("=" * 60)
    repos = json.load(open("/tmp/repos_eiada.json"))
    for r in repos:
        name = r["name"]
        gid = EIADA_MAPPING.get(name, G_EIADA_WEB)
        total += 1
        result = import_repo("Eiada", name, gid)
        if result:
            ok += 1
        else:
            skip += 1
        time.sleep(0.5)

    print("\n" + "=" * 60)
    print(f"DONE: {total} total | {ok} imported | {skip} skipped | {err} unmapped")
    print("=" * 60)


if __name__ == "__main__":
    main()
