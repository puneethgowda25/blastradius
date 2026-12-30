"""What sits in a region. Never calls Google."""

import re

from app.graph import RUNNING_TYPES, _state
from app.models import Asset, Use
from app.ranker import rank
from app.report import fact, use_rows

REGION = re.compile(r"^([a-z]+-[a-z]+\d+)(-[a-z])?$")
# Created by Google in every region, or records of the past: not things you would miss.
IGNORED = ("serviceusage.", "/Route", "/Subnetwork", "/InstanceSettings", "/Revision", "/Build",
           "/DockerImage", "/Occurrence", "/SecretVersion")
DATA_TYPES = {"storage.googleapis.com/Bucket", "bigquery.googleapis.com/Dataset",
              "sqladmin.googleapis.com/Instance", "firestore.googleapis.com/Database",
              "spanner.googleapis.com/Instance", "redis.googleapis.com/Instance"}


def _region_of(asset: Asset) -> str:
    match = REGION.match(asset.location.lower())
    if not match or any(part in asset.asset_type for part in IGNORED):
        return ""
    return match[1]


def list_regions(assets: list[Asset]) -> list[str]:
    return sorted({r for a in assets if (r := _region_of(a))})


def region_report(region: str, assets: list[Asset]) -> dict | None:
    uses = []
    for a in assets:
        if _region_of(a) != region:
            continue
        state = _state(a)
        if state != "stopped" and (a.asset_type in RUNNING_TYPES or a.asset_type in DATA_TYPES):
            state = "running"
        uses.append(Use(a.asset_type, a.name, "location", state))
    if not uses:
        return None
    return {
        "kind": "region",
        "action": "have this region unavailable during an outage (nothing is deleted)",
        "target": region,
        "noun": "region",
        "uses": use_rows(rank(uses)),
        "unchecked": [],
        "legend": ["High: running or holds data", "Medium: other resources", "Low: stopped"],
        "facts": [fact("Kinds of resource here",
                       sorted({u.asset_type.split("/")[-1] for u in uses}), "")],
        "blind_spots": ["Global and multi-region resources", "Services elsewhere that call into this region",
                        "Whether another region can take over"],
        "note": "",
    }
