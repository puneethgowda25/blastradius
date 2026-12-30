"""Works out what depends on a service account. Never calls Google."""

from app.models import Asset, Grant, Impact, Policy, Use

ACCOUNT_TYPE = "iam.googleapis.com/ServiceAccount"
TRANSFER_TYPE = "bigquerydatatransfer.googleapis.com/TransferConfig"
REVISION_TYPE = "run.googleapis.com/Revision"
# Records of something that already happened.
HISTORY_TYPES = {"cloudbuild.googleapis.com/Build", REVISION_TYPE, "backupdr.googleapis.com/Backup"}
# Workloads that are live unless their status says otherwise.
RUNNING_TYPES = {"run.googleapis.com/Service", "compute.googleapis.com/Instance",
                 "cloudfunctions.googleapis.com/Function", "cloudfunctions.googleapis.com/CloudFunction"}
ACT_AS_ROLES = {"roles/owner", "roles/editor", "roles/iam.serviceAccountUser",
                "roles/iam.serviceAccountTokenCreator", "roles/iam.workloadIdentityUser"}
PUBLIC_MEMBERS = {"allUsers", "allAuthenticatedUsers"}


def _strings(value, path=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _strings(child, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for child in value:
            yield from _strings(child, f"{path}[]")
    elif isinstance(value, str):
        yield path, value


def _field_naming(asset: Asset, email: str) -> str | None:
    """The first field whose whole value refers to the account."""
    for path, value in _strings(asset.data):
        value = value.lower()
        if value in (email, f"serviceaccount:{email}") or value.endswith(f"/serviceaccounts/{email}"):
            return path
    return None


def _state(asset: Asset) -> str:
    status = asset.data.get("status")
    if (status in ("TERMINATED", "STOPPED", "SUSPENDED") or asset.data.get("state") == "PAUSED"
            or asset.data.get("disabled") is True):
        return "stopped"
    return "running" if asset.asset_type in RUNNING_TYPES else "configured"


def _revisions_with_traffic(assets) -> set[str]:
    names = set()
    for a in assets:
        if a.asset_type == "run.googleapis.com/Service":
            for target in a.data.get("status", {}).get("traffic", []):
                if target.get("revisionName") and target.get("percent", 100):
                    names.add(target["revisionName"])
    return names


def find_dependencies(email: str, assets: list[Asset], policies: list[Policy]) -> Impact:
    email = email.strip().lower()
    account = next((a for a in assets
                    if a.asset_type == ACCOUNT_TYPE and a.data.get("email", "").lower() == email), None)
    if account is None:
        return Impact(found=False)

    impact = Impact(found=True)
    # Asset Inventory does not record which account these run as.
    impact.unchecked = [f"Scheduled query or transfer: {a.data.get('displayName', a.name)}"
                        for a in assets if a.asset_type == TRANSFER_TYPE]
    public = {p.resource.rsplit("/", 1)[-1]
              for p in policies if p.asset_type == "run.googleapis.com/Service"
              for _, members in p.bindings if PUBLIC_MEMBERS & set(members)}
    matches = [(a, field) for a in assets
               if not a.asset_type.startswith("iam.googleapis.com/")
               and (field := _field_naming(a, email))]
    current_services = {a.name.rsplit("/", 1)[-1] for a, _ in matches
                        if a.asset_type == "run.googleapis.com/Service"}
    serving = _revisions_with_traffic(assets)

    for asset, field in matches:
        short = asset.name.rsplit("/", 1)[-1]
        use = Use(asset.asset_type, asset.name, field, _state(asset),
                  asset.asset_type == "run.googleapis.com/Service" and short in public)
        if asset.asset_type == REVISION_TYPE and short in serving:
            # Already listed through its service when the service itself uses the account.
            if short.rsplit("-", 2)[0] not in current_services:
                impact.uses.append(Use(use.asset_type, use.name, field, "running"))
        elif asset.asset_type in HISTORY_TYPES:
            impact.past.append(use)
        else:
            impact.uses.append(use)

    own_ids = {email, str(account.data.get("uniqueId", ""))}
    for policy in policies:
        is_own = policy.asset_type == ACCOUNT_TYPE and policy.resource.rsplit("/", 1)[-1] in own_ids
        is_project = policy.asset_type == "cloudresourcemanager.googleapis.com/Project"
        for role, members in policy.bindings:
            for member in members:
                if member.lower() == f"serviceaccount:{email}":
                    impact.roles.append(Grant(role, policy.resource, member))
                elif is_own or (is_project and role in ACT_AS_ROLES):
                    impact.actors.append(Grant(role, policy.resource, member))
    return impact
