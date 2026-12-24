"""Thread catalogues, conversions, favourites and the nearest flosses to a colour (amendment 15)."""

import pytest
from support import load_fixture_tool

from stitchroute.colour_match import difference
from stitchroute.core.errors import ModelError
from stitchroute.flosses import (
    MAX_FAVOURITES,
    NEAREST,
    Brand,
    Favourites,
    FavouritesFull,
    Floss,
    Order,
    catalogue,
    conversions,
    equivalents,
    find,
    matches,
    nearest,
    number_key,
    ordered,
    parse_catalogue,
    parse_conversions,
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
    items = catalogue(Brand.DMC)
    assert len(items) == 501 and len({f.number.upper() for f in items}) == 501
    assert numbers(items[:6]) == ["B5200", "Blanc", "Ecru", "White", "1", "2"] and items[-1].number == "3895"
    assert find("310") == Floss(Brand.DMC, "310", "Black", "#000000")
    assert find("ecru").name == "Ecru/off-white" and find(" BLANC ").rgb == "#fcfcff"
    assert find("868").name == "Hazel Nut Brown (disputed)"  # the page's pointer to further reading dropped
    assert find("3892").name == "Tangerine (US only)" and find("9999") is None and find(None) is None
    assert find("152").name == "Shell Pink – Medium Light"  # "Tawny – Dark" on the page, for a light pink
    assert find("154").name == "Grape – Very Dark" and find("3766").rgb == "#99cfd9"  # 3766 as dark as 807 there
    assert all(f.rgb.startswith("#") and len(f.rgb) == 7 for f in items)


def test_the_packaged_anchor_catalogue():
    items = catalogue(Brand.ANCHOR)
    assert len(items) == 444 and all(f.brand is Brand.ANCHOR and f.number.isdigit() for f in items)
    assert [int(f.number) for f in items] == sorted({int(f.number) for f in items})
    assert numbers(items[:4]) == ["1", "2", "6", "8"] and numbers(items[-4:]) == ["8581", "9046", "9159", "9575"]
    assert find("1", Brand.ANCHOR).name == "Snow White" and find("403", Brand.ANCHOR).name == "Black"
    assert find("187", Brand.ANCHOR).name == "Sea Green Med"  # "Seagreenmed" on the chart
    assert find("23", Brand.ANCHOR).name == "Carnation Ul Lt" and find("1050", Brand.ANCHOR).name == "Tawny Med Dk"
    assert find("310", Brand.ANCHOR).name == "Topaz Vy Dk" and find("4", Brand.ANCHOR) is None
    assert find("403", Brand.ANCHOR).key == "Anchor 403"
    assert find("1017", Brand.ANCHOR).name == "Antique Mauve Med"  # "Antique" on the chart
    assert find("970", Brand.ANCHOR).name == "Wineberry Med Dk" and find("904", Brand.ANCHOR).name == "Tawny"
    assert find("1072", Brand.ANCHOR).rgb == "#46a88f"  # the chart's swatch prints too blue


def test_the_dmc_corrections_are_in_the_catalogue():
    tool = load_fixture_tool("flosses")
    for number, (name, rgb) in tool.CORRECTIONS["dmc"].items():
        floss = find(number)
        assert (floss.name, floss.rgb) == (name or floss.name, rgb or floss.rgb)
    assert len(tool.CORRECTIONS["dmc"]) == 40
    rows = [("150", "Red – Bright", "#cf0053"), ("310", "Black", "#000000")]
    fixed = tool.corrected(rows, {"150": ("Dusty Rose – Ultra Very Dark", None)})
    assert fixed == [("150", "Dusty Rose – Ultra Very Dark", "#cf0053"), rows[1]]
    with pytest.raises(ValueError, match="the correction to 310 changes nothing"):
        tool.corrected(rows, {"310": ("Black", None)})
    with pytest.raises(ValueError, match="corrected numbers not on the page: 9999"):
        tool.corrected(rows, {"9999": ("Nothing", None)})


def test_the_packaged_conversions():
    pairs = conversions()
    assert len(pairs) == 448 and len({dmc for dmc, _ in pairs}) == 448  # one Anchor number for each DMC number
    assert ("310", "403") in pairs and ("321", "47") in pairs and ("552", "99") in pairs and ("995", "410") in pairs
    assert ("Blanc", "2") in pairs and ("603", "62") in pairs  # not on the chart: from the other charts
    assert ("3859", "914") in pairs and ("3857", "936") in pairs and ("153", "95") in pairs  # shuffled on the chart
    assert ("318", "399") in pairs  # both other charts: the chart's 235 is a charcoal grey
    assert max(difference(find(d).rgb, find(a, Brand.ANCHOR).rgb) for d, a in pairs) < 28  # the shuffled: 29 to 54
    assert equivalents(find("310")) == (find("403", Brand.ANCHOR),)
    assert equivalents(find("1")) == () and equivalents(find("3880")) == ()  # newer than the chart
    white = find("2", Brand.ANCHOR)
    three = equivalents(white)
    assert {f.number for f in three} == {"Blanc", "White", "3865"}
    assert [difference(f.rgb, white.rgb) for f in three] == sorted(difference(f.rgb, white.rgb) for f in three)
    assert {f.number for f in equivalents(find("59", Brand.ANCHOR))} == {"150", "326", "600"}


def test_conversion_errors_name_the_line():
    assert parse_conversions("# x\ndmc,anchor\n310,403\nb5200,1\n") == (("310", "403"), ("B5200", "1"))
    with pytest.raises(ModelError, match=r"sample, line 1: the first row must be dmc,anchor"):
        parse_conversions("anchor,dmc\n", "sample")
    with pytest.raises(ModelError, match=r"sample, line 3: Anchor 4 is not in the catalogue"):
        parse_conversions("dmc,anchor\n310,403\n321,4\n", "sample")
    with pytest.raises(ModelError, match=r"line 2: DMC 9999 is not in the catalogue"):
        parse_conversions("dmc,anchor\n9999,403\n", "sample")
    with pytest.raises(ModelError, match=r"line 3: DMC 310 and Anchor 403 are paired twice"):
        parse_conversions("dmc,anchor\n310,403\n310,403\n", "sample")
    with pytest.raises(ModelError, match=r"line 2: expected a DMC number and an Anchor number"):
        parse_conversions("dmc,anchor\n310\n", "sample")
    with pytest.raises(ModelError, match="no dmc,anchor header"):
        parse_conversions("", "sample")


def test_the_nearest_flosses_by_ciede2000():
    items = flosses()
    found = nearest(items, "#000000")
    black = next(f for f in items if f.number == "310")
    assert len(found) == NEAREST == 4 and found[0] == (black, 0.0)
    assert [d for _, d in found] == sorted(d for _, d in found)
    assert nearest(items, "#ac0349", 1)[0][0].number == "150"
    whites = nearest(items, "#ffffff", 2)
    assert numbers(f for f, _ in whites) == ["B5200", "E5200"] and whites[0][1] == 0.0
    real = nearest(catalogue(Brand.DMC), find("321").rgb)
    assert real[0] == (find("321"), 0.0) and all(d > 0 for _, d in real[1:])
    assert nearest(catalogue(Brand.ANCHOR), find("403", Brand.ANCHOR).rgb)[0][0].name == "Black"


def test_nearest_come_first_then_favourites_then_the_rest():
    items = flosses()
    favourites = Favourites(["DMC ECRU", "DMC 310"])
    listed = ordered(items, Order.NUMBER, favourites, near="#fdfdfd")
    assert numbers(f for f, _ in nearest(items, "#fdfdfd")) == ["E5200", "B5200", "BLANC", "E1000"]
    assert numbers(listed) == ["E5200", "B5200", "BLANC", "E1000", "ECRU", "310", "E130", "01", "150", "3865"]
    by_ecru = numbers(ordered(items, Order.NUMBER, favourites, near="#f0eada"))
    assert by_ecru[0] == "ECRU" and by_ecru.count("ECRU") == 1 and len(by_ecru) == 10  # a favourite, but not twice
    assert numbers(ordered(items, Order.NAME, favourites, "light", near="#3f6ca8")) == ["E130", "E1000", "E5200"]
