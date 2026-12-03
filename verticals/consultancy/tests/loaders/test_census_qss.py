import pytest

from loaders.sources import census_qss as q

SAMPLE = '''CATEGORIES
cat_idx,cat_code,cat_desc,cat_indent
1,22T,"22: Utilities",0
71,5416T,"5416: Management, Scientific, and Technical Consulting Services",1


DATA TYPES
dt_idx,dt_code,dt_desc,dt_unit
1,QREV,"Total Revenue",MLN$
2,PQREV,"Total Revenue Percent Change",PCT
7,GOV,"Revenue From Governments",MLN$


TIME PERIODS
per_idx,per_name
1,Q1-2003
95,Q3-2026


DATA UPDATED ON
Thursday, 19-Nov-26 09:02:09 EST


DATA
per_idx,cat_idx,dt_idx,et_idx,geo_idx,is_adj,val
95,71,1,0,1,0,124377
95,71,0,1,1,0,4.5
95,71,7,0,1,0,S
95,71,2,0,1,0,3.1
1,1,1,0,1,0,999
'''


def test_parse_keeps_consulting_dollar_estimates():
    updated, rows = q.parse(SAMPLE)
    assert updated == "Thursday, 19-Nov-26 09:02:09 EST"
    assert rows == [
        ["5416", "Management, Scientific, and Technical Consulting Services", "revenue", "2026-07-01", False, "124377", ""],
        ["5416", "Management, Scientific, and Technical Consulting Services", "revenue_from_governments", "2026-07-01", False, "", "S"],
    ]


def test_too_few_quarters_stops_the_load():
    with pytest.raises(ValueError, match="only"):
        q.check(q.parse(SAMPLE)[1])
