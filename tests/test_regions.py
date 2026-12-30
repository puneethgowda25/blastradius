from app.models import Asset
from app.regions import list_regions, region_report


def asset(kind, name, location, data=None):
    return Asset(f"//x/{name}", kind, data or {}, location)


ASSETS = [
    asset("compute.googleapis.com/Instance", "vm", "asia-south1-a", {"status": "RUNNING"}),
    asset("compute.googleapis.com/Instance", "old", "asia-south1-b", {"status": "TERMINATED"}),
    asset("run.googleapis.com/Service", "api", "asia-south1"),
    asset("compute.googleapis.com/Subnetwork", "auto", "asia-east1"),
    asset("storage.googleapis.com/Bucket", "files", "US"),
    asset("storage.googleapis.com/Bucket", "logs", "ASIA-SOUTH1"),
]


def test_only_regions_holding_real_resources_are_listed():
    assert list_regions(ASSETS) == ["asia-south1"]


def test_region_includes_zones_and_ranks_stopped_last():
    report = region_report("asia-south1", ASSETS)
    assert [(u["level"], u["name"]) for u in report["uses"]] == [
        ("HIGH", "api"), ("HIGH", "logs"), ("HIGH", "vm"), ("LOW", "old")]


def test_region_with_nothing_is_not_found():
    assert region_report("europe-west9", ASSETS) is None
