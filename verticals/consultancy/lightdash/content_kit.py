"""Helpers for writing charts, dashboards and spaces as code. Shared by every showcase; build_content.py uses them.

Field ids are `<explore>_<column>`; metric ids are `<explore>_<metric name>`. Two custom chart types ship in
chart-types/ and are uploaded once per project with `make upload-chart-types`:
- `cart(...)`: customizable-cartesian-chart (bar, line, area; stacking; colour groups).
- `headline(...)`: big-number-with-sparkline-trend (latest value, change on the previous period, sparkline).
Plain Lightdash table charts use `table_config(...)`.
"""
from __future__ import annotations

import pathlib
import uuid

import yaml

OUT = pathlib.Path(__file__).resolve().parent
ROOT = OUT.parent
SLUG = "consultancy"
# Brand-neutral default palette; a showcase may set its own.
PALETTE = ["#3b6fb6", "#1a9e8f", "#d4a017", "#7b4fa8", "#e07b39", "#c0392b", "#76b900", "#9aa5b1"]
INK, GREY = "#2c3e50", "#9aa5b1"
HAND_KEPT = {"data-sources-and-loads"}


def fid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{SLUG}/{seed}"))


def flt(slug, rules):
    """Rules are (field, operator, values), with a fourth item "metric" for a rule on a metric."""
    if not rules:
        return {}
    out = {}
    for i, rule in enumerate(rules):
        field, op, values = rule[0], rule[1], rule[2]
        kind = "metrics" if len(rule) > 3 and rule[3] == "metric" else "dimensions"
        out.setdefault(kind, {"and": [], "id": fid(f"{slug}/{kind}")})["and"].append(
            {"id": fid(f"{slug}/{i}"), "operator": op, "target": {"fieldId": field}, "values": values})
    return out


def chart(slug, name, desc, dims, metrics, config, *, table, dash, space, rules=(), sorts=(), limit=500,
          table_calculations=()):
    doc = {
        "chartConfig": config, "contentType": "chart", "dashboardSlug": dash, "description": desc,
        "metricQuery": {"additionalMetrics": [], "customDimensions": [], "dimensions": list(dims), "exploreName": table,
                        "filters": flt(slug, rules), "limit": limit, "metricOverrides": {}, "metrics": list(metrics),
                        "sorts": [{"descending": d, "fieldId": f} for f, d in sorts],
                        "tableCalculations": list(table_calculations), "timezone": "project_timezone"},
        "name": name, "slug": slug, "spaceSlug": space, "tableConfig": {"columnOrder": list(dims) + list(metrics)},
        "tableName": table, "verification": None, "version": 1}
    (OUT / "charts" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))


def cart(x, m, split=None, **opts):
    """Options seen in use: seriesType (bar|line|area), stack ("normal"), showLegend, legendPosition, xAxisType
    ("time"|"category"), xTimeFormat ("{MMM} {yyyy}"), xName, yName, splitColorGroups ("Label=match=#hex; ...")."""
    fields = {"x": x}
    for i, f in enumerate(m if isinstance(m, list) else [m], start=1):
        fields[f"m{i}"] = f
    if split:
        fields["splitBy"] = split
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "customizable-cartesian-chart",
                                                 "fieldMapping": fields, "optionValues": opts}}


def headline(value, time, label, cmp_label, fmt="percentage", color=INK, **extra):
    """`label` may name a dimension in braces, e.g. "12 months to {fct_x_month}". Sort the time field descending."""
    opts = {"colorSparklineByTrend": False, "comparisonFormat": fmt, "comparisonLabel": cmp_label,
            "comparisonSource": "previousPeriod", "comparisonDecimals": 1, "label": label, "labelTransform": "none",
            "showCardBorder": False, "showCardShadow": False, "sparklineColor": color, "valueAggregation": "latest"}
    opts.update(extra)
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "big-number-with-sparkline-trend",
                                                 "fieldMapping": {"value": value, "time": time}, "optionValues": opts}}


def table_config(names: dict[str, str]):
    return {"type": "table", "config": {"columns": {f: {"name": n, "visible": True} for f, n in names.items()},
                                        "hideRowNumbers": True, "showColumnCalculation": False,
                                        "showResultsTotal": False, "showTableNames": False}}


def space(slug, name):
    (OUT / "spaces" / f"{slug}.space.yml").write_text(yaml.safe_dump({
        "access": {"groups": [], "inheritParentPermissions": True, "projectMemberAccessRole": None,
                   "users": []},
        "contentType": "space", "slug": slug, "spaceName": name, "version": 1}))


class Dash:
    """Tiles on a 36-wide grid, laid out top to bottom."""

    def __init__(self):
        self.tiles, self.y = [], 0

    def md(self, title, content, h):
        self.tiles.append({"h": h, "properties": {"content": content, "hideFrame": False, "title": title},
                           "tabSlug": None, "type": "markdown", "w": 36, "x": 0, "y": self.y})
        self.y += h

    def heading(self, text):
        self.tiles.append({"h": 1, "properties": {"showDivider": False, "text": text}, "tabSlug": None,
                           "type": "heading", "w": 36, "x": 0, "y": self.y})
        self.y += 1

    def app(self, slug, title, h):
        """A data app across the full width; make upload pushes only apps that sit on a tile."""
        self.tiles.append({"h": h, "properties": {"appSlug": slug, "hideTitle": False, "title": title},
                           "tabSlug": None, "type": "data_app", "w": 36, "x": 0, "y": self.y})
        self.y += h

    def row(self, h, *charts):
        """Each chart is (slug, tile title, width); widths in a row add up to 36."""
        x = 0
        for slug, title, w in charts:
            name = yaml.safe_load((OUT / "charts" / f"{slug}.yml").read_text())["name"]
            self.tiles.append({"h": h, "properties": {"chartName": name, "chartSlug": slug, "hideTitle": False,
                                                      "title": title}, "tabSlug": None, "tileSlug": slug,
                               "type": "saved_chart", "w": w, "x": x, "y": self.y})
            x += w
        self.y += h

    def save(self, slug, name, desc, space_slug, verified=False):
        doc = {"config": {"isAddFilterDisabled": False, "isDateZoomDisabled": True}, "contentType": "dashboard",
               "description": desc, "filters": {"dimensions": [], "metrics": [], "tableCalculations": []},
               "name": name, "slug": slug, "spaceSlug": space_slug, "tabs": [],
               "tiles": self.tiles, "verification": None, "version": 1}
        if verified:  # the story dashboards carry the verified badge; upload applies it
            doc["verified"] = True
        (OUT / "dashboards" / f"{slug}.yml").write_text(
            yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))


def start():
    """Clear the generated charts (keeping hand-kept ones) and make the folders."""
    for folder in ("charts", "dashboards", "spaces"):
        (OUT / folder).mkdir(exist_ok=True)
    for old in (OUT / "charts").glob("*.yml"):
        if old.stem not in HAND_KEPT:
            old.unlink()


def sources_markdown() -> str:
    """One paragraph per source from sources.yml: name, publisher, cadence, licence and attribution."""
    entries = yaml.safe_load((ROOT / "sources.yml").read_text())["sources"] or []
    parts = []
    for s in entries:
        parts.append(f"**{s['publisher']}: {s['name']}.** Updated {s['cadence']}. Licence: {s['licence']}. "
                     + " ".join(s["attribution"]) + f" [Source]({s['url']})")
    return "\n\n".join(parts)


def about_dashboard(space_slug, intro, links=""):
    """The About the data dashboard every showcase has: how it fits together, the sources, and the load table."""
    d = Dash()
    body = intro + "\n\n" + sources_markdown() + ("\n\n" + links if links else "")
    d.md("About this project", body, max(4, 2 + body.count("\n\n")))
    d.row(5, ("data-sources-and-loads", "Sources, licences and latest loads", 36))
    d.save("about-the-data", "About the data",
           "Where each source comes from, its licence, how the sources join, which edition is loaded and when each was last loaded.",
           space_slug, verified=True)
