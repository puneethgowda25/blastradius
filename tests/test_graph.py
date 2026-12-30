from app.graph import find_dependencies
from app.models import Asset, Policy

SA = "billing@demo.iam.gserviceaccount.com"
RUN = "run.googleapis.com/Service"


def account(email=SA):
    return Asset("//iam/sa/123", "iam.googleapis.com/ServiceAccount",
                 {"email": email, "uniqueId": "123"})


def service(name, email=SA, traffic=()):
    return Asset(f"//run/services/{name}", RUN, {
        "spec": {"template": {"spec": {"serviceAccountName": email}}},
        "status": {"traffic": [{"revisionName": r} for r in traffic]},
    })


def test_finds_use_in_any_field_and_ignores_similar_emails():
    trigger = Asset("//build/triggers/t", "cloudbuild.googleapis.com/BuildTrigger",
                    {"serviceAccount": f"projects/demo/serviceAccounts/{SA}"})
    other = service("other", "x" + SA)
    impact = find_dependencies(SA, [account(), service("api"), trigger, other], [])
    assert [u.short_name for u in impact.uses] == ["api", "t"]
    assert impact.uses[0].field == "spec.template.spec.serviceAccountName"


def test_email_case_and_spaces_are_ignored():
    impact = find_dependencies(f"  {SA.upper()} ", [account(), service("api")], [])
    assert impact.found and len(impact.uses) == 1


def test_unknown_account_is_not_found():
    impact = find_dependencies("nobody@demo.iam.gserviceaccount.com", [account()], [])
    assert not impact.found


def test_builds_are_history_not_current_use():
    build = Asset("//build/builds/b", "cloudbuild.googleapis.com/Build", {"serviceAccount": SA})
    impact = find_dependencies(SA, [account(), build], [])
    assert impact.uses == [] and len(impact.past) == 1


def test_old_revision_serving_traffic_is_current_use():
    revision = Asset("//run/revisions/api-001", "run.googleapis.com/Revision",
                     {"spec": {"serviceAccountName": SA}})
    api = service("api", "new@demo.iam.gserviceaccount.com", traffic=["api-001"])
    impact = find_dependencies(SA, [account(), api, revision], [])
    assert [u.short_name for u in impact.uses] == ["api-001"] and impact.past == []


def test_public_and_stopped_are_detected():
    vm = Asset("//compute/instances/vm", "compute.googleapis.com/Instance",
               {"status": "TERMINATED", "serviceAccounts": [{"email": SA}]})
    public = Policy("//run/services/api", RUN, [("roles/run.invoker", ["allUsers"])])
    impact = find_dependencies(SA, [account(), service("api"), vm], [public])
    states = {u.short_name: (u.state, u.public) for u in impact.uses}
    assert states == {"api": ("running", True), "vm": ("stopped", False)}


def test_roles_held_and_who_can_act_as_it():
    project = Policy("//crm/projects/demo", "cloudresourcemanager.googleapis.com/Project", [
        ("roles/bigquery.dataEditor", [f"serviceAccount:{SA}"]),
        ("roles/editor", ["user:boss@example.com"]),
        ("roles/viewer", ["user:reader@example.com"]),
    ])
    own = Policy("//iam.googleapis.com/projects/demo/serviceAccounts/123",
                 "iam.googleapis.com/ServiceAccount",
                 [("roles/iam.serviceAccountTokenCreator", ["group:dev@example.com"])])
    impact = find_dependencies(SA, [account()], [project, own])
    assert [g.role for g in impact.roles] == ["roles/bigquery.dataEditor"]
    assert sorted(g.member for g in impact.actors) == ["group:dev@example.com", "user:boss@example.com"]


def test_scheduled_queries_are_reported_as_unchecked():
    query = Asset("//bq/transferConfigs/1", "bigquerydatatransfer.googleapis.com/TransferConfig",
                  {"displayName": "Nightly report", "dataSourceId": "scheduled_query"})
    impact = find_dependencies(SA, [account(), query], [])
    assert impact.unchecked == ["Scheduled query or transfer: Nightly report"]
