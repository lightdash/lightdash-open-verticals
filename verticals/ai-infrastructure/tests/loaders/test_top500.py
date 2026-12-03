import pytest

from loaders.sources import top500
from loaders.sources.top500 import check_lists, lists_until, read_list

NEW = ("Rank", "Name", "Computer", "Site", "Manufacturer", "Country", "Year", "Segment", "Total Cores",
       "Accelerator/Co-Processor Cores", "Rmax [TFlop/s]", "Rpeak [TFlop/s]", "Power (kW)", "Processor",
       "Accelerator/Co-Processor", "Continent", "System ID")
OLD = tuple(h.replace(" [TFlop/s]", "").replace(" (kW)", "") for h in NEW if h != "System ID")


def system(rank, rmax, accelerator="NVIDIA H100", system_id="180001", old=False):
    row = (rank, "Big One", "Cluster", "A lab", "HPE", "United States", 2025, "Research", 1000, 500, rmax, rmax * 2, 1500,
           "AMD EPYC", accelerator, "North America")
    return row if old else row + (system_id,)


def test_new_lists_keep_teraflops_and_blank_none_accelerators():
    rows = read_list([NEW, system(1, 2000.5), system(2, 10.0, accelerator="None")], 2026, 11)
    assert rows[0][:4] == ["2026-11-01", 1, "180001", "Big One"]
    assert rows[0][13] == 2000.5 and rows[0][14] == 4001.0
    assert rows[1][-1] == ""


def test_old_lists_turn_gigaflops_into_teraflops_and_have_no_system_id():
    rows = read_list([OLD, system(1.0, 16324751.0, old=True)], 2012, 6)
    assert rows[0][1] == 1 and rows[0][2] == ""
    assert rows[0][13] == 16324.751


def test_a_missing_column_stops_the_load():
    with pytest.raises(ValueError, match="Rmax"):
        read_list([tuple(h for h in NEW if not h.startswith("Rmax")), system(1, 1.0)[:-1]], 2026, 11)


def test_text_in_a_figure_stops_the_load():
    with pytest.raises(ValueError, match="not a number"):
        read_list([NEW, system(1, "fast")], 2026, 11)


def test_lists_run_june_and_november_from_june_2012():
    assert lists_until((2013, 6)) == [(2012, 6), (2012, 11), (2013, 6)]


def test_every_list_needs_ranks_1_to_500(monkeypatch):
    monkeypatch.setattr(top500, "RANKS", 2)
    full = [["2012-06-01", 1], ["2012-06-01", 2], ["2012-11-01", 1], ["2012-11-01", 2]]
    check_lists(full, [(2012, 6), (2012, 11)])
    with pytest.raises(ValueError, match="ranks"):
        check_lists(full[:3], [(2012, 6), (2012, 11)])
    with pytest.raises(ValueError, match="missing"):
        check_lists(full[:2], [(2012, 6), (2012, 11)])
