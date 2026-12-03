import pytest

from loaders.sources import ni_councils, portals

PAGE = """<html><body>
<a href="/dataset/house_sales/resource/3d9a31a5-4b62-436a-a537-7d9bbeba1723">Explore</a>
<a href="/dataset/house_sales/resource/3d9a31a5-4b62-436a-a537-7d9bbeba1723/download">Download</a>
<dt>Date updated</dt>
<dd>9 Sept 2026</dd>
</body></html>"""


def test_the_one_download_link_is_found():
    assert portals.scot_download_url(PAGE, "house_sales") == (
        "https://data.gov.scot/dataset/house_sales/resource/3d9a31a5-4b62-436a-a537-7d9bbeba1723/download")


def test_two_download_links_raise():
    page = PAGE + '<a href="/dataset/house_sales/resource/00000000-0000-0000-0000-000000000000/download">x</a>'
    with pytest.raises(ValueError, match="expected one download link, found 2"):
        portals.scot_download_url(page, "house_sales")


@pytest.mark.parametrize("shown, iso", [("9 Sept 2026", "2026-09-09"), ("13 Aug 2026", "2026-08-13"),
                                        ("1 March 2025", "2025-03-01")])
def test_date_updated_is_read_across_tags(shown, iso):
    assert portals.scot_updated(PAGE.replace("9 Sept 2026", shown), "x") == iso


def test_a_page_without_a_date_raises():
    with pytest.raises(ValueError, match="no 'Date updated'"):
        portals.scot_updated("<html></html>", "x")


def test_a_ckan_file_is_picked_by_its_exact_name():
    files = [{"name": "New dwelling starts by LGD", "url": "a", "last_modified": "1"},
             {"name": "New dwelling starts by LGD Q1 2005 - Q1 2015", "url": "b", "last_modified": "2"}]
    assert portals.ckan_pick(files, "new dwelling starts by LGD", package="p")["url"] == "a"
    with pytest.raises(ValueError, match="found 0"):
        portals.ckan_pick(files, "Starts", package="p")


@pytest.mark.parametrize("name", ["NEWRY, MOURNE AND DOWN", "Newry, Mourne and Down", "Newry Mourne & Down Council",
                                  "  newry,  mourne and down "])
def test_northern_irish_council_names_in_any_spelling(name):
    assert ni_councils.code_for(name) == ("N09000010", "Newry, Mourne and Down")


def test_eleven_councils_and_an_unknown_name_raises():
    assert len(set(ni_councils.CODES.values())) == 11
    with pytest.raises(ValueError, match="not one of Northern Ireland's eleven councils"):
        ni_councils.code_for("Craigavon")
