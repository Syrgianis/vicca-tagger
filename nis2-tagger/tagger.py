# tagger.py

import os
import sys
from azure.identity import AzureCliCredential
from azure.mgmt.resource import ResourceManagementClient

# --- CONFIGURATION ---
# Define the exact tag key and value for NIS2 compliance
NIS2_TAG_KEY = "GRC_Compliance"
NIS2_TAG_VALUE = "NIS2_TARGET"

def init_azure_client():
    """
    Initializes the Azure Resource Management Client using Azure CLI credentials.
    Returns the client object and the subscription ID.
    """
    try:
        # CRITICAL: This requires AZURE_SUBSCRIPTION_ID to be set in the environment.
        SUBSCRIPTION_ID = os.environ["AZURE_SUBSCRIPTION_ID"]
    except KeyError:
        print("FATAL: AZURE_SUBSCRIPTION_ID environment variable not found.")
        print("Please set it (e.g., 'export AZURE_SUBSCRIPTION_ID=\"<YOUR-ID>\"').")
        return None, None

    # Authenticate using the token from 'az login'
    try:
        credential = AzureCliCredential()
        resource_client = ResourceManagementClient(credential, SUBSCRIPTION_ID)
        print(f"INFO: Connection established for Subscription ID: {SUBSCRIPTION_ID}")
        return resource_client, SUBSCRIPTION_ID
    except Exception as e:
        print(f"FATAL: Could not initialize Azure client. Ensure 'az login' is complete. Error: {e}")
        return None, None


def run_tagging_scan(client: ResourceManagementClient):
    """
    Scans all resources in the subscription and applies the NIS2 tag if missing.
    """
    if not client:
        print("STATUS: Cannot run scan, client failed to initialize.")
        return

    print("\n--- Starting NIS2 Tagging Scan ---")
    tagged_count = 0
    compliant_count = 0
    total_count = 0

    # Retrieve all resources in the entire subscription
    all_resources = client.resources.list()

    for resource in all_resources:
        total_count += 1
        
        # Determine the resource's current tags, defaulting to an empty dictionary
        current_tags = resource.tags if resource.tags else {}
        
        # Check if the NIS2 compliance tag is already present and correct
        is_compliant = (NIS2_TAG_KEY in current_tags and 
                        current_tags[NIS2_TAG_KEY] == NIS2_TAG_VALUE)

        if is_compliant:
            compliant_count += 1
            # We skip compliant resources for efficiency
            continue
        
        # --- LOGIC: APPLY NEW TAG ---
        # Add or update the required NIS2 tag
        new_tags = current_tags.copy()
        new_tags[NIS2_TAG_KEY] = NIS2_TAG_VALUE
        
        resource_id = resource.id

        try:
            # Apply the update to Azure
            client.resources.begin_update_by_id(
                resource_id=resource_id,
                api_version="2021-04-01", 
                parameters={'tags': new_tags}
            ).wait() 

            tagged_count += 1
            print(f" ✓ TAGGED: {resource.name} ({resource.type})")

        except Exception as e:
            print(f" ✘ ERROR tagging {resource.name}: {e}")


    # --- FINAL SUMMARY ---
    print("\n--- NIS2 Tagging Scan Complete ---")
    print(f"Total Resources Scanned: {total_count}")
    print(f"Already Compliant: {compliant_count}")
    print(f"Newly Tagged: {tagged_count}")
    print(f"Resources with Errors: {total_count - tagged_count - compliant_count}")


# --- MAIN EXECUTION BLOCK ---
if __name__ == "__main__":
    resource_client, sub_id = init_azure_client()
    
    if resource_client:
        run_tagging_scan(resource_client)
    else:
        sys.exit(1)
