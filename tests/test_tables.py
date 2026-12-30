import pytest

from app.models import Asset, Policy
from app.tables import list_tables, table_report

TABLE = "bigquery.googleapis.com/Table"


def table(name, sql=None, project="demo"):
    dataset, short = name.split(".")
    return Asset(f"//bigquery.googleapis.com/projects/{project}/datasets/{dataset}/tables/{short}",
                 TABLE, {"view": {"query": sql}} if sql else {})


def names(report):
    return [(u["level"], u["name"]) for u in report["uses"]]


@pytest.mark.parametrize("sql", [
    "SELECT * FROM `demo.sales.orders`",
    "SELECT * FROM `demo`.`sales`.`orders` o",
    "select * from sales.orders",
    "SELECT * FROM `demo.sales.ord*`",
])
def test_a_view_reading_the_table_is_found(sql):
    report = table_report("sales.orders", [table("sales.orders"), table("rep.v", sql)], [])
    assert names(report) == [("HIGH", "rep.v")]


@pytest.mark.parametrize("sql", [
    "SELECT * FROM `other.sales.orders`",
    "SELECT * FROM sales.orders_old",
    "SELECT 'sales.orders' AS label -- sales.orders\n/* sales.orders */",
])
def test_lookalikes_are_not_reported(sql):
    assert table_report("sales.orders", [table("sales.orders"), table("rep.v", sql)], [])["uses"] == []


def test_views_on_views_are_reported_one_level_down():
    assets = [table("sales.orders"), table("rep.a", "select * from sales.orders"),
              table("rep.b", "select * from rep.a")]
    assert names(table_report("sales.orders", assets, [])) == [("HIGH", "rep.a"), ("MEDIUM", "rep.b")]


def test_subscription_writing_into_it_and_unchecked_queries():
    sub = Asset("//pubsub/subscriptions/load", "pubsub.googleapis.com/Subscription",
                {"bigqueryConfig": {"table": "demo.sales.orders"}})
    query = Asset("//bq/transferConfigs/1", "bigquerydatatransfer.googleapis.com/TransferConfig",
                  {"displayName": "Nightly report"})
    report = table_report("sales.orders", [table("sales.orders"), sub, query], [])
    assert names(report) == [("HIGH", "load")]
    assert report["unchecked"] == ["Scheduled query or transfer: Nightly report"]


def test_access_on_the_table_and_unknown_table():
    assets = [table("sales.orders")]
    policy = Policy(assets[0].name, TABLE, [("roles/bigquery.dataViewer", ["group:bi@example.com"])])
    report = table_report("sales.orders", assets, [policy])
    assert report["facts"][0]["items"] == ["group:bi@example.com (roles/bigquery.dataViewer)"]
    assert table_report("sales.nothing", assets, []) is None
    assert list_tables(assets) == ["sales.orders"]
