"""The only file that reads Google Cloud. Read-only. Needs roles/cloudasset.viewer."""

from google.cloud import asset_v1
from google.protobuf.json_format import MessageToDict

from app.models import Asset, Policy


def collect(project: str) -> tuple[list[Asset], list[Policy]]:
    client = asset_v1.AssetServiceClient()

    listing = client.list_assets(request={
        "parent": f"projects/{project}",
        "content_type": asset_v1.ContentType.RESOURCE,
        "page_size": 1000,
    })
    assets = [Asset(a.name, a.asset_type,
                    MessageToDict(a._pb.resource.data) if a.resource.data else {},
                    a.resource.location)
              for a in listing]

    found = client.search_all_iam_policies(request={"scope": f"projects/{project}", "page_size": 500})
    policies = [Policy(r.resource, r.asset_type,
                       [(b.role, list(b.members)) for b in r.policy.bindings])
                for r in found]
    return assets, policies
