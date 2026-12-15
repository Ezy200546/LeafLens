import pytest

from leaflens import plots
from leaflens.common import ServiceError


def err(fn, *a, **k):
    with pytest.raises(ServiceError) as e:
        fn(*a, **k)
    return e.value


GOOD = {"name": "North field", "area_hectares": 1.5, "rice_variety": "BRRI dhan28", "growth_stage": "tillering",
        "planting_date": "2026-11-20", "district": "Mymensingh"}


def test_create_list_get_update_delete(con, make):
    f = make.farmer()
    p = plots.create(con, f, GOOD)
    assert p["name"] == "North field" and p["area_hectares"] == 1.5
    assert len(plots.list_plots(con, f)) == 1
    up = plots.update(con, f, p["id"], {"growth_stage": "flowering"})
    assert up["growth_stage"] == "flowering" and up["name"] == "North field"
    plots.delete(con, f, p["id"])
    assert err(plots.get, con, f, p["id"]).status == 404


def test_validation(con, make):
    f = make.farmer()
    for bad in [{"name": ""}, {"area_hectares": -1}, {"area_hectares": "abc"}, {"growth_stage": "dancing"},
                {"planting_date": "not-a-date"}, {"status": "weird"}]:
        assert err(plots.create, con, f, {**GOOD, **bad}).status == 400


def test_duplicate_name_is_409(con, make):
    f = make.farmer()
    plots.create(con, f, GOOD)
    assert err(plots.create, con, f, {**GOOD, "name": " north FIELD "}).status == 409


def test_only_owner_can_see_or_change(con, make):
    a, b = make.farmer(), make.farmer()
    p = plots.create(con, a, GOOD)
    assert err(plots.get, con, b, p["id"]).status == 404
    assert err(plots.update, con, b, p["id"], {"name": "Hijack"}).status == 404
    assert err(plots.delete, con, b, p["id"]).status == 404
    assert plots.list_plots(con, b) == []


def test_agronomist_cannot_manage_plots(con, make):
    ag = make.agronomist()
    assert err(plots.create, con, ag, GOOD).status == 403
