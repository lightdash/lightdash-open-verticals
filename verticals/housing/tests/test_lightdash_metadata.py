"""Checks on the Lightdash metadata of the marts, read straight from the dbt yml.

Every mart is tagged for Lightdash (dbt_project.yml), so every model in dbt/models/marts is
checked: each is described in exactly one yml entry, every column listed has a description, no
description or label has an em dash, no sum metric sits on a column that is not additive, every
sum metric on a fact with published total rows (is_total) filters on them, every sum metric
on the possessions fact keeps to one action, every warehouse column is listed (against the committed
snapshot tests/fixtures/warehouse_columns.json, which `make catalog` rewrites from the warehouse
and the weekly refresh checks), raw category values are hidden behind a label dimension that
covers every value, every groups value is a flat list of names, and the local authority by year
hub has the planned rates.
"""
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
MARTS = ROOT / "dbt" / "models" / "marts"
WAREHOUSE_COLUMNS = ROOT / "tests" / "fixtures" / "warehouse_columns.json"
PROJECT = yaml.safe_load((ROOT / "dbt" / "dbt_project.yml").read_text())

# Columns holding raw codes such as local_authority or financial_year. To add one, list it here
# (or in RAW_CATEGORIES_IN for one model); any column with an accepted-values test whose values
# look like codes (an underscore, or all lower case) and is shown is also caught by
# raw_category_problems. Each must be a hidden
# dimension (metric filters still use it) beside a visible label dimension that names every
# value. (model, column) entries apply to one model only.
RAW_CATEGORIES = {"area_level", "mapping_status", "tenure", "stage", "development_type", "publisher_area_level"}
# Ofsted's old-framework grades are published as codes (1 Outstanding to 4 Inadequate, 0 insufficient
# evidence, 9 no judgement); each is hidden behind a label in words. The places marts have no raw
# crime_type, risk_band, stop_type or fuel column: crime types are already words and the other three are
# pivoted into named columns in dim_neighbourhood and fct_energy_consumption.
OFSTED_GRADES = [
    "oeif_overall_effectiveness", "oeif_quality_of_education", "oeif_behaviour_and_attitudes",
    "oeif_personal_development", "oeif_leadership_and_management", "oeif_early_years_provision",
    "oeif_sixth_form_provision",
]
RAW_CATEGORIES_IN = {("fct_house_building", "period_type")} | {("dim_school", c) for c in OFSTED_GRADES}
NOT_RAW = {
    ("fct_sales", "tenure"): "already plain words (Freehold, Leasehold)",
    ("data_sources", "stage"): "the build stage number, hidden",
    ("fct_repossession_sales", "mapping_status"): "always empty there (no local authorities), hidden",
}

# Columns that must never be summed, taken from each model's header comment: rents, prices, pay,
# ratios, indices, bills, rates, yields, stocks that do not add across periods, and values
# repeated on every row.
NON_ADDITIVE = {
    "fct_rents": "re:^(rent_index|monthly_change|annual_change|average_rent)",
    "fct_rent_quartiles": "re:(rent|rents_counted)",
    "fct_affordability": {
        "median_price_gbp", "median_earnings_gbp", "median_ratio",
        "lower_quartile_price_gbp", "lower_quartile_earnings_gbp", "lower_quartile_ratio",
    },
    "fct_earnings": {"median_annual_pay_gbp", "lower_quartile_annual_pay_gbp"},
    "fct_council_tax_levels": {
        "band_d_whole_area_gbp", "band_d_including_parish_gbp", "band_d_excluding_parish_gbp",
        "average_per_dwelling_gbp",
    },
    "fct_interest_rates": {"bank_rate", "fixed_2yr_75ltv", "fixed_5yr_75ltv", "revert_to_rate"},
    "fct_bank_rate_daily": {"bank_rate"},
    "fct_planning_applications": {
        "applications_at_beginning_of_the_quarter", "applications_at_end_of_the_quarter",
    },
    "fct_house_building": {"inferred_share"},
    "fct_house_price_index": "re:(price|index|change_pct)",
    "agg_local_authority_monthly": {
        "median_price_gbp", "new_build_share", "price_index", "index_average_price_gbp",
        "index_annual_change_pct", "average_rent_gbp", "rent_index",
        "standard_sales_median_price_gbp", "rental_yield",
        "bank_rate", "fixed_2yr_75ltv", "fixed_5yr_75ltv", "revert_to_rate",
    },
    "dim_local_authority_year": {
        "standard_sales_median_price_year_ending_september_gbp", "rental_yield",
        "dwellings_in_sales_rate_year", "dwellings_in_possession_rate_year",
        "sales_per_1000_dwellings", "possession_claims_per_1000_dwellings", "repossessions_per_1000_dwellings",
        "population_in_rate_year", "new_homes_completed_per_1000_people",
        "median_price_for_ratio_gbp", "median_annual_pay_for_ratio_gbp", "price_to_pay_ratio",
    },
    "fct_council_house_prices": "re:_price_gbp$",
    # Stage 3: every share, decile, rank and score in the neighbourhood dimension, the grid position,
    # the published energy means and medians, the sales median, the certificate floor area median, and population (a count on one day
    # that overlaps across levels and years).
    "dim_neighbourhood": "re:(_share$|_decile$|_rank$|_score$|^welsh_deprivation_group$|^latitude$|^longitude$|^median_floor_area_m2$)",
    "agg_neighbourhood": {
        "median_price_last_36_months_gbp", "electricity_median_kwh_per_meter", "gas_median_kwh_per_meter",
        "crime_months_published_last_12", "population",
    },
    "fct_energy_consumption": {
        "electricity_mean_kwh_per_meter", "electricity_median_kwh_per_meter",
        "gas_mean_kwh_per_meter", "gas_median_kwh_per_meter",
        # the same meters are counted again every year
        "electricity_meters", "gas_meters",
    },
    "fct_population": {"population"},
    "dim_school": {"statutory_low_age", "statutory_high_age", "easting", "northing"},
    # One row per decile: quartiles and medians of prices, never added.
    "agg_english_deprivation_decile_prices": "re:(_price_gbp|_decile)$",
    "agg_welsh_deprivation_decile_prices": "re:(_price_gbp|_decile)$",
    "agg_investor_local_authority": "re:(_gbp$|yield|growth|mortgage_rate|property_type_order)",
    "agg_yield_and_mortgage_rates": "re:(yield|fixed_|bank_rate|local_authorities)",
    "agg_flat_owner_local_authority": "re:(_gbp$|change|against_peak|yield|mortgage_rate)",
    "agg_flat_and_house_prices": "re:_gbp$",
}

# Sums allowed on a non-additive column, each with the reason. The 2026 dwelling stock is
# repeated on every year of the hub, but added over the rate years only it is the dwelling-years a rate
# per 1,000 dwellings divides by. These metrics are hidden.
ALLOWED_SUMS = {
    ("dim_local_authority_year", "dwellings_in_sales_rate_year", "dwellings_in_sales_rate_years"),
    ("dim_local_authority_year", "dwellings_in_possession_rate_year", "dwellings_in_possession_rate_years"),
    # Population is a count on one day. Added over areas that do not overlap, in one year, it is the
    # population of the larger area: agg_neighbourhood holds one year per neighbourhood, and each
    # fct_population sum keeps to one area level (test_population_sums_keep_to_one_level) in an explore
    # that shows the newest year unless the filter is changed.
    ("agg_neighbourhood", "population", "sum_population"),
    ("fct_population", "population", "neighbourhood_population"),
    ("fct_population", "population", "local_authority_population"),
    # Added over the council-years that have a new homes rate, the person-years New homes per 1,000
    # people divides by (hidden; the rate is per year).
    ("dim_local_authority_year", "population_in_rate_year", "population_in_rate_years"),
    # Meters are a stock counted each year. Added over neighbourhoods in one year they are the area's
    # meters; the explore shows the newest year unless the filter is changed
    # (test_energy_explore_shows_one_year_by_default), and the descriptions say never across years.
    ("fct_energy_consumption", "electricity_meters", "sum_electricity_meters"),
    ("fct_energy_consumption", "gas_meters", "sum_gas_meters"),
}

EM_DASH = "—"


def _entries():
    entries = []
    for path in sorted(MARTS.glob("*.yml")):
        for model in yaml.safe_load(path.read_text()).get("models", []):
            entries.append((path.name, model))
    return entries


def _meta(node):
    return {**(node.get("meta") or {}), **((node.get("config") or {}).get("meta") or {})}


def _metrics(model):
    """Every metric on a model as (column or None, name, definition)."""
    out = [(None, name, metric) for name, metric in (_meta(model).get("metrics") or {}).items()]
    for column in model.get("columns") or []:
        for name, metric in (_meta(column).get("metrics") or {}).items():
            out.append((column["name"], name, metric))
    return out


def _summed_columns(model, column, metric):
    """Columns a sum metric adds: its own column, or those its sql names."""
    sql = metric.get("sql")
    if not sql:
        return {column} if column else set()
    names = {c["name"] for c in model.get("columns") or []}
    return {name for name in names if re.search(rf"\b{re.escape(name)}\b", sql)}


def _is_non_additive(model_name, column):
    rule = NON_ADDITIVE.get(model_name, set())
    if isinstance(rule, str):
        return re.search(rule[3:], column) is not None
    return column in rule


def _filter_keys(metric):
    keys = set()
    for item in metric.get("filters") or []:
        keys.update(item)
    return keys


def _texts(model):
    """Every description and label on a model, with where it sits."""
    yield model["name"], model.get("description")
    yield f"{model['name']} label", _meta(model).get("label")
    for column in model.get("columns") or []:
        where = f"{model['name']}.{column['name']}"
        yield where, column.get("description")
        yield f"{where} label", (_meta(column).get("dimension") or {}).get("label")
    for column, name, metric in _metrics(model):
        yield f"{model['name']} metric {name}", metric.get("description")
        yield f"{model['name']} metric {name} label", metric.get("label")


ENTRIES = _entries()
MODELS = [model for _, model in ENTRIES]


def test_every_mart_is_described_exactly_once():
    sql_models = sorted(path.stem for path in MARTS.glob("*.sql"))
    described = sorted(model["name"] for model in MODELS)
    assert described == sql_models


@pytest.mark.parametrize("model", MODELS, ids=lambda m: m["name"])
def test_model_and_every_column_have_a_description(model):
    assert (model.get("description") or "").strip(), f"{model['name']} has no description"
    assert model.get("columns"), f"{model['name']} lists no columns"
    missing = [c["name"] for c in model["columns"] if not (c.get("description") or "").strip()]
    assert not missing, f"{model['name']} columns with no description: {missing}"


@pytest.mark.parametrize("model", MODELS, ids=lambda m: m["name"])
def test_no_em_dashes(model):
    found = [where for where, text in _texts(model) if text and EM_DASH in text]
    assert not found, f"em dash in: {found}"


def non_additive_sums(model):
    """Sum metrics that add a column listed as not additive."""
    bad = []
    for column, name, metric in _metrics(model):
        if metric.get("type") != "sum":
            continue
        for summed in _summed_columns(model, column, metric):
            if _is_non_additive(model["name"], summed) and (model["name"], summed, name) not in ALLOWED_SUMS:
                bad.append(f"{name} sums {summed}")
    return bad


def unfiltered_total_sums(model):
    """Sum metrics with no is_total filter, on a model that has total rows."""
    if "is_total" not in {c["name"] for c in model.get("columns") or []}:
        return []
    return [name for _, name, metric in _metrics(model) if metric.get("type") == "sum" and "is_total" not in _filter_keys(metric)]


@pytest.mark.parametrize("model", MODELS, ids=lambda m: m["name"])
def test_no_sum_on_a_non_additive_column(model):
    assert not non_additive_sums(model), f"{model['name']}: {non_additive_sums(model)}"


@pytest.mark.parametrize("model", MODELS, ids=lambda m: m["name"])
def test_sums_on_facts_with_totals_filter_on_them(model):
    assert not unfiltered_total_sums(model), f"{model['name']} sum metrics with no is_total filter: {unfiltered_total_sums(model)}"


def _column(name, **metrics):
    return {"name": name, "description": "x", "config": {"meta": {"metrics": metrics}}}


def test_the_checks_catch_a_sum_on_a_rent_and_an_unfiltered_total():
    rents = {"name": "fct_rents", "columns": [_column("average_rent_gbp", total_rent={"type": "sum"})]}
    assert non_additive_sums(rents) == ["total_rent sums average_rent_gbp"]
    stock = {"name": "fct_council_tax_stock", "columns": [
        _column("is_total"),
        _column("dwellings", all_rows={"type": "sum"}, parts={"type": "sum", "filters": [{"is_total": False}]}),
    ]}
    assert unfiltered_total_sums(stock) == ["all_rows"]


def test_possession_sums_keep_to_one_action():
    (model,) = [m for m in MODELS if m["name"] == "fct_possessions"]
    sums = [(name, metric) for _, name, metric in _metrics(model) if metric.get("type") == "sum"]
    assert sums, "fct_possessions has no sum metrics"
    bad = []
    for name, metric in sums:
        actions = [item["possession_action"] for item in metric.get("filters") or [] if "possession_action" in item]
        if len(actions) != 1 or isinstance(actions[0], list):
            bad.append(name)
    assert not bad, f"possession sums not kept to one action: {bad}"


def _vocabulary(model, column):
    """Every value a raw category column can hold, from the project vars or the column's accepted_values test."""
    tests = [t for t in column.get("data_tests") or [] if isinstance(t, str)]
    if column["name"] == "area_level" or "accepted_area_level" in tests:
        return set(PROJECT["vars"]["area_levels"])
    if column["name"] == "period_type" or "accepted_period_type" in tests:
        return set(PROJECT["vars"]["period_types"])
    for test in column.get("data_tests") or []:
        if isinstance(test, dict) and "accepted_values" in test:
            return set(test["accepted_values"]["arguments"]["values"])
    return None


def _labelled_values(model, column):
    """Values named by the column's label: a case in a yml additional dimension, or a *_label column."""
    extra = _meta(column).get("additional_dimensions") or {}
    labels = [d for name, d in extra.items() if name == f"{column['name']}_label" and not d.get("hidden")]
    if labels:
        return set(re.findall(r"when \$\{" + column["name"] + r"\} = '([^']+)'", labels[0].get("sql", "")))
    label_column = [c for c in model.get("columns") or [] if c["name"] == f"{column['name']}_label"]
    if label_column and not (_meta(label_column[0]).get("dimension") or {}).get("hidden"):
        return "sql"
    return None


def _looks_raw(vocabulary):
    """True for a vocabulary of codes: any value with an underscore, or every value lower case."""
    values = [str(v) for v in vocabulary or [] if isinstance(v, str)]
    return bool(values) and (any("_" in v for v in values) or all(v == v.lower() for v in values))


def _accepted_area_or_period(column):
    tests = [t for t in column.get("data_tests") or [] if isinstance(t, str)]
    return "accepted_area_level" in tests or "accepted_period_type" in tests


def raw_category_problems(model):
    bad = []
    for column in model.get("columns") or []:
        name = column["name"]
        listed = name in RAW_CATEGORIES or (model["name"], name) in RAW_CATEGORIES_IN
        hidden = (_meta(column).get("dimension") or {}).get("hidden")
        if not listed and (hidden or not _looks_raw(_vocabulary(model, column))):
            continue
        if (model["name"], name) in NOT_RAW:
            continue
        if not (_meta(column).get("dimension") or {}).get("hidden"):
            bad.append(f"{name} is shown raw")
        labelled = _labelled_values(model, column)
        if labelled is None:
            bad.append(f"{name} has no label dimension")
        elif labelled != "sql":
            vocabulary = _vocabulary(model, column)
            if vocabulary is None:
                bad.append(f"{name} has no accepted_values test to check its labels against")
            elif vocabulary - labelled:
                bad.append(f"{name} values with no label: {sorted(vocabulary - labelled)}")
    return bad


@pytest.mark.parametrize("model", MODELS, ids=lambda m: m["name"])
def test_raw_categories_are_hidden_behind_labels(model):
    assert not raw_category_problems(model), f"{model['name']}: {raw_category_problems(model)}"


def test_the_label_check_catches_a_raw_column_and_a_missing_label():
    shown = {"name": "x", "columns": [{"name": "tenure", "description": "x"}]}
    assert raw_category_problems(shown) == ["tenure is shown raw", "tenure has no label dimension"]
    partial = {"name": "x", "columns": [{
        "name": "stage", "description": "x",
        "data_tests": [{"accepted_values": {"arguments": {"values": ["starts", "completions"]}}}],
        "config": {"meta": {"dimension": {"hidden": True}, "additional_dimensions": {
            "stage_label": {"type": "string", "sql": "case when ${stage} = 'starts' then 'Starts' end"}}}},
    }]}
    assert raw_category_problems(partial) == ["stage values with no label: ['completions']"]


def test_every_warehouse_column_is_listed():
    assert WAREHOUSE_COLUMNS.exists(), f"{WAREHOUSE_COLUMNS} is missing: run `make catalog` and commit it"
    snapshot = json.loads(WAREHOUSE_COLUMNS.read_text())
    listed = {m["name"]: {c["name"] for c in m.get("columns") or []} for m in MODELS}
    assert sorted(snapshot) == sorted(listed), "the snapshot and the yml cover different models: run `make catalog`"
    missing = {name: sorted(set(columns) - listed[name]) for name, columns in snapshot.items() if set(columns) - listed[name]}
    assert not missing, f"warehouse columns not in the yml: {missing}"


def _groups_problems(model):
    bad = []
    def check(where, node):
        if "groups" in (node or {}):
            groups = node["groups"]
            if not isinstance(groups, list) or not all(isinstance(g, str) and g.strip() for g in groups):
                bad.append(f"{where}: {groups!r}")
    for column in model.get("columns") or []:
        meta = _meta(column)
        check(f"{column['name']} dimension", meta.get("dimension"))
        for name, extra in (meta.get("additional_dimensions") or {}).items():
            check(f"{name} dimension", extra)
        for name, metric in (meta.get("metrics") or {}).items():
            check(f"{name} metric", metric)
    for name, metric in (_meta(model).get("metrics") or {}).items():
        check(f"{name} metric", metric)
    return bad


@pytest.mark.parametrize("model", MODELS, ids=lambda m: m["name"])
def test_groups_are_flat_lists_of_names(model):
    assert not _groups_problems(model), f"{model['name']}: {_groups_problems(model)}"


def test_the_groups_check_catches_a_nested_list():
    model = {"name": "x", "columns": [{"name": "a", "config": {"meta": {"dimension": {"groups": [["Area"]]}}}}]}
    assert _groups_problems(model) == ["a dimension: [['Area']]"]


def test_the_label_check_catches_an_unlisted_raw_column():
    model = {"name": "x", "columns": [{
        "name": "heating", "description": "x",
        "data_tests": [{"accepted_values": {"arguments": {"values": ["gas_boiler", "heat_pump"]}}}],
    }]}
    assert raw_category_problems(model) == ["heating is shown raw", "heating has no label dimension"]


def test_local_authority_year_hub_has_the_planned_rates():
    (model,) = [m for m in MODELS if m["name"] == "dim_local_authority_year"]
    rates = {name: metric for _, name, metric in _metrics(model) if metric.get("type") == "number"}
    for wanted in ["sales_per_1000_dwellings_rate", "possession_claims_per_1000_dwellings_rate", "repossessions_per_1000_dwellings_rate",
                   "new_homes_per_1000_people"]:
        assert wanted in rates, f"dim_local_authority_year has no {wanted}"


# ---------------------------------------------------------------------------------------------------------
# Stage 3, the places marts.

PLACES = [m for f, m in ENTRIES if f == "_places.yml"]
BY_NAME = {m["name"]: m for m in MODELS}
STOP_COLUMNS = [
    "bus_stops_count", "rail_stations_count", "metro_and_tram_stops_count", "ferry_terminals_count",
    "airports_count", "taxi_ranks_count",
]


def _field_names_and_sql(model):
    """Every column, additional dimension and metric name on a model, and every sql string."""
    names, sqls = [], []
    for column in model.get("columns") or []:
        names.append(column["name"])
        meta = _meta(column)
        if (meta.get("dimension") or {}).get("sql"):
            sqls.append((column["name"], meta["dimension"]["sql"]))
        for name, extra in (meta.get("additional_dimensions") or {}).items():
            names.append(name)
            sqls.append((name, extra.get("sql") or ""))
    for _, name, metric in _metrics(model):
        names.append(name)
        sqls.append((name, metric.get("sql") or ""))
    for join in _meta(model).get("joins") or []:
        names.extend(join.get("fields") or [])
        sqls.append((f"join {join['join']}", join.get("sql_on") or ""))
    return names, sqls


def pooled_deprivation(model):
    names, sqls = _field_names_and_sql(model)
    bad = [f"{n} names deprivation without a nation" for n in names
           if "deprivation" in n and not ("english_" in n or "welsh_" in n)]
    bad += [f"{n} mixes English and Welsh deprivation" for n, sql in sqls
            if re.search(r"english_\w*deprivation", sql) and re.search(r"welsh_\w*deprivation", sql)]
    return bad


@pytest.mark.parametrize("model", MODELS, ids=lambda m: m["name"])
def test_deprivation_is_never_pooled(model):
    assert not pooled_deprivation(model), f"{model['name']}: {pooled_deprivation(model)}"


def test_the_deprivation_check_catches_a_pooled_field():
    model = {"name": "x", "columns": [
        {"name": "deprivation_decile", "config": {"meta": {"metrics": {"any_decile": {
            "type": "number", "sql": "coalesce(${english_deprivation_decile}, ${welsh_deprivation_decile})"}}}}},
    ]}
    assert pooled_deprivation(model) == [
        "deprivation_decile names deprivation without a nation",
        "any_decile mixes English and Welsh deprivation",
    ]


def test_crime_metrics_filter_on_published_forces():
    crime = BY_NAME["fct_crime"]
    counted = [(n, m) for _, n, m in _metrics(crime) if m.get("type") in {"sum", "count", "count_distinct"}]
    assert counted, "fct_crime has no crime metrics"
    bad = [n for n, m in counted if {"is_force_published": True} not in (m.get("filters") or [])]
    assert not bad, f"fct_crime metrics that count unpublished force months: {bad}"
    rates = {n: m for _, n, m in _metrics(BY_NAME["agg_neighbourhood"]) if "per_1000" in n}
    assert rates, "agg_neighbourhood has no crime rate"
    for name, metric in rates.items():
        sql = metric.get("sql") or ""
        assert "${sum_crimes_last_12_months}" in sql and "${sum_population_where_crime_published}" in sql, name
    (pop_sum,) = [m for c, n, m in _metrics(BY_NAME["agg_neighbourhood"]) if n == "sum_population_where_crime_published"]
    assert pop_sum["type"] == "sum"


def _flood_columns(model):
    return [c for c in model["columns"] if c["name"].startswith(("properties_at_flood_risk", "flood_"))]


def test_flood_fields_say_england_only():
    columns = _flood_columns(BY_NAME["dim_neighbourhood"])
    assert len(columns) == 9, [c["name"] for c in columns]
    bad = [c["name"] for c in columns if "England only" not in c["description"]]
    for column in columns:
        for name, metric in (_meta(column).get("metrics") or {}).items():
            if "England only" not in (metric.get("description") or ""):
                bad.append(name)
    for _, name, metric in _metrics(BY_NAME["dim_neighbourhood"]):
        if "flood" in name and "England only" not in (metric.get("description") or ""):
            bad.append(name)
    assert not bad, f"flood fields that do not say England only: {sorted(set(bad))}"
    shares = [c for c in columns if c["name"].endswith("_share")]
    assert all("100%" in c["description"] and "caravan" in c["description"] for c in shares), (
        "flood shares must say they can exceed 100% where holiday and caravan parks hold homes"
    )


def test_stop_fields_say_nearest_postcode():
    model = BY_NAME["dim_neighbourhood"]
    columns = {c["name"]: c for c in model["columns"]}
    bad = []
    for name in STOP_COLUMNS:
        if "nearest postcode" not in columns[name]["description"]:
            bad.append(name)
        metrics = _meta(columns[name]).get("metrics") or {}
        if not metrics:
            bad.append(f"{name} has no metric")
        bad += [m for m, d in metrics.items() if "nearest postcode" not in (d.get("description") or "")]
    assert not bad, f"stop fields that do not say they are placed by nearest postcode: {bad}"


def test_population_sums_keep_to_one_level():
    model = BY_NAME["fct_population"]
    sums = [(n, m) for _, n, m in _metrics(model) if m.get("type") == "sum"]
    assert sums, "fct_population has no population metric"
    bad = []
    for name, metric in sums:
        levels = [f["area_level"] for f in metric.get("filters") or [] if "area_level" in f]
        if len(levels) != 1 or isinstance(levels[0], list):
            bad.append(name)
    assert not bad, f"population sums not kept to one area level: {bad}"
    defaults = _meta(model).get("default_filters") or []
    assert {"is_latest_year": True} in defaults, "the population explore must show the newest year by default"


@pytest.mark.parametrize("model", PLACES, ids=lambda m: m["name"])
def test_no_average_of_a_published_figure(model):
    bad = []
    for column, name, metric in _metrics(model):
        if metric.get("type") == "average":
            bad += [f"{name} averages {c}" for c in _summed_columns(model, column, metric) if _is_non_additive(model["name"], c)]
    assert not bad, f"{model['name']}: {bad}"


@pytest.mark.parametrize("model", PLACES, ids=lambda m: m["name"])
def test_every_places_column_has_a_label(model):
    missing = [c["name"] for c in model["columns"]
               if not (_meta(c).get("dimension") or {}).get("hidden") and not (_meta(c).get("dimension") or {}).get("label")]
    assert not missing, f"{model['name']} columns shown with no label: {missing}"
    assert _meta(model).get("label"), f"{model['name']} has no explore label"


def test_neighbourhoods_explore_joins_the_rollup_and_local_authorities():
    meta = _meta(BY_NAME["dim_neighbourhood"])
    assert meta["label"] == "Neighbourhoods"
    joins = {j["join"]: j for j in meta.get("joins") or []}
    assert set(joins) >= {"agg_neighbourhood", "dim_local_authority"}
    assert "lsoa_code" in joins["agg_neighbourhood"]["sql_on"]


def test_sales_join_neighbourhoods_on_lsoa_code():
    joins = {j["join"]: j for j in _meta(BY_NAME["fct_sales"]).get("joins") or []}
    assert "dim_neighbourhood" in joins
    join = joins["dim_neighbourhood"]
    assert join["sql_on"] == "${fct_sales.lsoa_code} = ${dim_neighbourhood.lsoa_code}"
    fields = set(join["fields"])
    wanted = {
        "english_deprivation_decile", "welsh_deprivation_decile", "households_owned_share",
        "households_social_rented_share", "households_private_rented_share", "flood_data_published",
        "properties_at_flood_risk_high_share", "premises_gigabit_share",
    }
    assert wanted <= fields, sorted(wanted - fields)


def test_energy_explore_shows_one_year_by_default():
    model = BY_NAME["fct_energy_consumption"]
    assert {"is_latest_year": True} in (_meta(model).get("default_filters") or []), (
        "meters repeat every year, so the energy explore must show the newest year by default"
    )
    meters = [(n, m) for c, n, m in _metrics(model) if c in {"electricity_meters", "gas_meters"} and m.get("type") == "sum"]
    assert len(meters) == 2
    bad = [n for n, m in meters if "never added across years" not in m["description"]]
    assert not bad, f"meter sums that do not say they are never added across years: {bad}"


def test_default_year_copy_holds_when_the_filter_is_cleared():
    for model in ("fct_population", "fct_energy_consumption"):
        for _, name, metric in _metrics(BY_NAME[model]):
            text = metric.get("description") or ""
            assert "years are never added together" not in text, name
    for _, name, metric in _metrics(BY_NAME["fct_population"]):
        assert "pick one year if you clear the filter" in metric["description"], name


# A description of a source that reloads must stay true after the next load, so it names the edition
# shown on About the data rather than a date. Fixed editions (Census 2021, deprivation 2025, the old
# Ofsted framework's end) and examples given with "such as" are fine.
RELOADED_EDITION_DATES = re.compile(
    r"(as at|at|from|edition|snapshot|file of|NaPTAN,|Ofsted,) (\d{1,2} )?(January|February|March|April|May|June|July|"
    r"August|September|October|November|December|Spring|Autumn) 2026|2026 (edition|file|snapshot)"
)


@pytest.mark.parametrize("model", PLACES, ids=lambda m: m["name"])
def test_reloaded_sources_carry_no_fixed_edition_date(model):
    found = [where for where, text in _texts(model) if text and RELOADED_EDITION_DATES.search(text)]
    for column in model["columns"]:
        for name, extra in (_meta(column).get("additional_dimensions") or {}).items():
            if RELOADED_EDITION_DATES.search(extra.get("description") or ""):
                found.append(name)
    assert not found, f"{model['name']}: fixed edition dates in {found}"


def _places_column(model, column):
    places = yaml.safe_load((MARTS / "_places.yml").read_text())
    entry = next(m for m in places["models"] if m["name"] == model)
    return next(c for c in entry["columns"] if c["name"] == column)


def test_an_unmapped_crime_code_warns_like_the_unmapped_test():
    """fct_crime keeps crimes whose old neighbourhood code is not in dim_neighbourhood (mapping_status unmapped, a
    warn test), so the relationships test on the same codes must warn too, not fail the build."""
    tests = _places_column("fct_crime", "lsoa_code")["data_tests"]
    relationships = next(t["relationships"] for t in tests if isinstance(t, dict) and "relationships" in t)
    assert relationships.get("config", {}).get("severity") == "warn"


def test_population_years_are_open_ended():
    """Each mid-year edition adds a year, so the description gives the first year only."""
    places = yaml.safe_load((MARTS / "_places.yml").read_text())
    description = next(m for m in places["models"] if m["name"] == "fct_population")["description"]
    assert not re.search(r"2011 to 20\d\d", description), description
    assert "from 2011" in description
