"""What depends on a BigQuery table. Works from view SQL; never calls Google."""

import re

from app.graph import TRANSFER_TYPE
from app.models import Asset, Policy, Use
from app.report import fact, use_rows

TABLE_TYPE = "bigquery.googleapis.com/Table"
NAME = re.compile(r"/projects/([^/]+)/datasets/([^/]+)/tables/([^/]+)$")
# Comments and string literals can mention a table without reading it.
NOISE = re.compile(r"--[^\n]*|#[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"", re.S)
REFERENCE = re.compile(r"[\w\-]+(?:[.:][\w\-$*]+)+")


def _tables(assets: list[Asset]) -> dict[str, tuple[Asset, str]]:
    """"dataset.table" -> (asset, project)."""
    found = {}
    for a in assets:
        match = a.asset_type == TABLE_TYPE and NAME.search(a.name)
        if match:
            found[f"{match[2]}.{match[3]}"] = (a, match[1])
    return found


def list_tables(assets: list[Asset]) -> list[str]:
    return sorted(_tables(assets))


def _reads(sql: str, project: str, table: str) -> bool:
    dataset, short = table.split(".")
    for token in REFERENCE.findall(NOISE.sub(" ", sql).replace("`", "")):
        parts = re.split(r"[.:]", token)
        if parts[0] == project:
            parts = parts[1:]
        if len(parts) >= 2 and parts[0] == dataset:
            name = parts[1]
            if name == short or (name.endswith("*") and short.startswith(name[:-1])):
                return True
    return False


def _view_sql(asset: Asset) -> tuple[str, str]:
    for key in ("view", "materializedView"):
        query = asset.data.get(key, {}).get("query")
        if query:
            return query, f"{key}.query"
    return "", ""


def table_report(table: str, assets: list[Asset], policies: list[Policy]) -> dict | None:
    tables = _tables(assets)
    if table not in tables:
        return None
    target, project = tables[table]

    uses, seen, frontier, level = [], {table}, [table], "HIGH"
    while frontier:  # direct readers first, then views built on those views
        found = []
        for name, (asset, _) in sorted(tables.items()):
            sql, field = _view_sql(asset)
            if name not in seen and any(_reads(sql, project, source) for source in frontier):
                found.append(name)
                uses.append((level, Use(TABLE_TYPE, name, field, "view")))
        seen.update(found)
        frontier, level = found, "MEDIUM"

    destination = f"{project}.{table}"
    for a in assets:
        written = a.data.get("bigqueryConfig", {}).get("table", "").replace(":", ".")
        if written == destination:
            uses.append(("HIGH", Use(a.asset_type, a.name, "bigqueryConfig.table", "writes into it")))

    access = [f"{member} ({role})" for p in policies if p.resource == target.name
              for role, members in p.bindings for member in members]
    return {
        "kind": "table",
        "action": "delete this table",
        "target": table,
        "noun": "table",
        "uses": use_rows(uses, name=lambda u: u.name if u.asset_type == TABLE_TYPE else u.short_name),
        "unchecked": [f"Scheduled query or transfer: {a.data.get('displayName', a.name)}"
                      for a in assets if a.asset_type == TRANSFER_TYPE],
        "legend": ["High: uses it directly", "Medium: uses it through a view", "Low: not used"],
        "facts": [fact("Access granted on this table", access,
                       "None on the table itself (dataset and project roles not listed)")],
        "blind_spots": ["Dashboards and reports (Looker Studio and others)",
                        "Queries run by people or applications", "Views in other projects"],
        "note": "",
    }
