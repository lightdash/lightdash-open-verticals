import pytest

from loaders.warehouse_columns import lightdash_columns


def _manifest(*names, tag="lightdash"):
    return {"nodes": {f"model.housing.{n}": {"resource_type": "model", "name": n, "tags": [tag]} for n in names}}


def test_lists_columns_in_warehouse_order_for_lightdash_models_only():
    manifest = _manifest("fct_b", "fct_a")
    manifest["nodes"]["model.housing.stg_x"] = {"resource_type": "model", "name": "stg_x", "tags": []}
    catalog = {"nodes": {
        "model.housing.fct_a": {"columns": {"Z": {"name": "Z", "index": 2}, "y": {"name": "y", "index": 1}}},
        "model.housing.fct_b": {"columns": {"x": {"name": "x", "index": 1}}},
        "model.housing.stg_x": {"columns": {"q": {"name": "q", "index": 1}}},
    }}
    assert lightdash_columns(manifest, catalog) == {"fct_a": ["y", "z"], "fct_b": ["x"]}


def test_a_lightdash_model_missing_from_the_catalog_raises():
    with pytest.raises(ValueError, match="fct_new"):
        lightdash_columns(_manifest("fct_new"), {"nodes": {}})
