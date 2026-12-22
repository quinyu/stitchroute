"""Thread catalogues and favourites (amendment 15)."""

import pytest

from stitchroute.core.errors import ModelError
from stitchroute.flosses import (
    MAX_FAVOURITES,
    Brand,
    Favourites,
    FavouritesFull,
    Floss,
    Order,
    matches,
    number_key,
    ordered,
    parse_catalogue,
)

SAMPLE = """# source: a test
number,name,rgb
3865,Winter White,#F9F7F1
310,Black,#000000
B5200,Snow White,#FFFFFF
01,White Tin,#E3E3E6
ECRU,Ecru,#F0EADA
150,"Dusty Rose, Ult Vy Dk",#AB0249
BLANC,White,#FCFBF8
E130,Light Effects Blue,#3F6CA8
E1000,Light Effects Pearl,#F2F2EE
E5200,Light Effects White,#FCFCFC
"""


def flosses():
    return parse_catalogue(Brand.DMC, SAMPLE, "sample")


def numbers(items):
    return [f.number for f in items]


def test_a_catalogue_in_shade_card_order():
    items = flosses()
    assert numbers(items) == ["B5200", "BLANC", "E130", "E1000", "E5200", "ECRU", "01", "150", "310", "3865"]
    rose = items[7]
    assert rose == Floss(Brand.DMC, "150", "Dusty Rose, Ult Vy Dk", "#ab0249") and rose.key == "DMC 150"
    assert number_key("B5200") < number_key("blanc") < number_key("01") < number_key("150") < number_key("3865")


def test_catalogue_errors_name_the_line():
    with pytest.raises(ModelError, match=r"sample, line 2: the first row must be number,name,rgb"):
        parse_catalogue(Brand.DMC, "# x\nnumber,title,rgb\n", "sample")
    with pytest.raises(ModelError, match=r"sample, line 3: colour '#12345' must look like #rrggbb"):
        parse_catalogue(Brand.DMC, "number,name,rgb\n310,Black,#000000\n311,Navy,#12345\n", "sample")
    with pytest.raises(ModelError, match=r"line 3: number ECRU is listed twice"):
        parse_catalogue(Brand.DMC, "number,name,rgb\necru,Ecru,#f0eada\nECRU,Ecru,#f0eada\n", "sample")
    with pytest.raises(ModelError, match=r"line 2: expected 3 fields, got 2"):
        parse_catalogue(Brand.DMC, "number,name,rgb\n310,Black\n", "sample")
    with pytest.raises(ModelError, match=r"line 2: a floss needs a number and a name"):
        parse_catalogue(Brand.DMC, "number,name,rgb\n310,,#000000\n", "sample")
    with pytest.raises(ModelError, match="no number,name,rgb header"):
        parse_catalogue(Brand.DMC, "# only a comment\n", "sample")


def test_search_by_number_start_or_name():
    items = flosses()
    assert numbers(f for f in items if matches(f, "31")) == ["310"]
    assert numbers(f for f in items if matches(f, "white")) == ["B5200", "BLANC", "E5200", "01", "3865"]
    assert numbers(f for f in items if matches(f, " e1")) == ["E130", "E1000"]
    assert all(matches(f, "") for f in items)


def test_favourites_come_first_in_either_order():
    items = flosses()
    favourites = Favourites(["DMC ECRU", "DMC 310", "DMC B5200"])
    assert numbers(ordered(items, Order.NUMBER, favourites)) == [
        "B5200", "ECRU", "310", "BLANC", "E130", "E1000", "E5200", "01", "150", "3865",
    ]
    assert numbers(ordered(items, Order.NAME, favourites)) == [
        "310", "ECRU", "B5200", "150", "E130", "E1000", "E5200", "BLANC", "01", "3865",
    ]
    assert numbers(ordered(items, Order.NAME, favourites, search="white")) == [
        "B5200", "E5200", "BLANC", "01", "3865",
    ]


def test_at_most_32_favourites():
    items = [Floss(Brand.DMC, str(n), f"Colour {n}", "#000000") for n in range(1, 40)]
    favourites = Favourites()
    for floss in items[:MAX_FAVOURITES]:
        assert favourites.toggle(floss)
    assert len(favourites) == MAX_FAVOURITES == 32 and favourites.full
    with pytest.raises(FavouritesFull, match="there are 32 favourites already: take one off before adding DMC 33"):
        favourites.toggle(items[32])
    assert items[32] not in favourites
    favourites.add(items[0])  # already one: no change
    assert not favourites.toggle(items[0]) and items[0] not in favourites and not favourites.full
    favourites.add(items[32])
    assert list(favourites)[-1] == "DMC 33"
    assert len(Favourites([f.key for f in items])) == 32  # a longer list is cut to the limit
    assert list(Favourites(["DMC 1", "DMC 1", "DMC 2"])) == ["DMC 1", "DMC 2"]


def test_the_packaged_dmc_catalogue():
    from stitchroute.flosses import catalogue, find

    items = catalogue(Brand.DMC)
    assert len(items) == 501 and len({f.number.upper() for f in items}) == 501
    assert numbers(items[:6]) == ["B5200", "Blanc", "Ecru", "White", "1", "2"] and items[-1].number == "3895"
    assert find("310") == Floss(Brand.DMC, "310", "Black", "#000000")
    assert find("ecru").name == "Ecru/off-white" and find(" BLANC ").rgb == "#fcfcff"
    assert find("868").name == "Hazel Nut Brown (disputed)"  # the page's pointer to further reading dropped
    assert find("3892").name == "Tangerine (US only)" and find("9999") is None and find(None) is None
    assert all(f.rgb.startswith("#") and len(f.rgb) == 7 for f in items)
