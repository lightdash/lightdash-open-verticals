from datetime import datetime

import pytest

from loaders.sources.uci_online_retail_ii import rows_from_sheet

HEADER = ("Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country")


def test_ids_stay_strings_and_customer_id_loses_its_decimal():
    out = list(rows_from_sheet([HEADER, (489434, "79323P", "PINK CHERRY LIGHTS", 12, datetime(2009, 12, 1, 7, 45), 6.75,
                                         13085.0, "United Kingdom")], "Year 2009-2010"))
    assert out == [["Year 2009-2010", "1", "489434", "79323P", "PINK CHERRY LIGHTS", "12", "2009-12-01 07:45:00", "6.75",
                    "13085", "United Kingdom"]]


def test_blank_customer_and_description_are_kept_blank():
    out = list(rows_from_sheet([HEADER, ("C489449", 22087, None, -12, datetime(2009, 12, 1, 10, 33), 2.95, None,
                                         "Australia")], "Year 2009-2010"))
    assert out[0][2:5] == ["C489449", "22087", ""]
    assert out[0][5] == "-12"
    assert out[0][8] == ""


def test_rows_are_numbered_in_sheet_order():
    line = (489434, "85048", "X", 1, datetime(2009, 12, 1, 7, 45), 1.0, 1.0, "France")
    assert [r[1] for r in rows_from_sheet([HEADER, line, line, line], "Year 2010-2011")] == ["1", "2", "3"]


def test_unexpected_header_fails():
    with pytest.raises(ValueError, match="header"):
        list(rows_from_sheet([("Invoice", "Stock")], "Year 2009-2010"))


def test_fractional_quantity_fails():
    with pytest.raises(ValueError, match="quantity"):
        list(rows_from_sheet([HEADER, (1, "A", "X", 1.5, datetime(2009, 12, 1), 1.0, None, "France")], "Year 2009-2010"))


def test_date_that_is_not_a_date_fails():
    with pytest.raises(ValueError, match="invoice date"):
        list(rows_from_sheet([HEADER, (1, "A", "X", 1, "01/12/2009", 1.0, None, "France")], "Year 2009-2010"))
