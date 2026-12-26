"""The user's own levels (SPEC amendment 21): runners kept as open repeats in their smallest form, motifs, the twelve
signs of the zodiac among them, Hungarian Gyergyói patterns imported from the user's pictures (amendment 23), Ukrainian
patterns read off redrawn charts of eleven pages of a book of 1930, five patterns from a book titled Russian Rushnik,
the Jabberwock, patterns from a book of 1938, Risunki, and alphabets from a book of 1899, Shaposhnikov, with the frames
of one of its pages, the borders and corners of another and the band, anchor, strip, corner and motto of a third, the
square, band, corners and motto of a fourth, the corners, band, strip and motto of a fifth, the corners, plant, border
and motto of a sixth, the corner, star, border and motto of a seventh and the corners, two strips and motto of an
eighth, each read off a chart.
Each routes validly, every stitch once, at no more than it did when it was added; each runner is drawn in its smallest
form; the mirrored motifs, six florets among them, are found mirrored; mirror lanes lay black on one runner at the least
it could cost; the alphabets are routed letter by letter; the frames stretch to rows and grids of frames with the book's
knots; the borders turn their corners true and repeat; the third page's patterns repeat and mirror as it draws them, and
the fourth's to eighth's as their slips, made whole, mean them to.

The levels are described in ``fixtures/levels/README.md``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from test_open_repeats import ACROSS, CLEAN, DOWN, FLIPPED, routed

from stitchroute.core import serialization
from stitchroute.core.geometry import HolePair
from stitchroute.core.model import GeneratorKind, Project, orientation_sign
from stitchroute.core.route import BacksideMove
from stitchroute.routing import route_project
from stitchroute.routing.chains import chain_options
from stitchroute.routing.mirror import solve_mirror
from stitchroute.routing.periodic import solve_band
from stitchroute.routing.regions import ornament_cells
from stitchroute.stretch import stretched

LEVELS = Path(__file__).resolve().parent / "fixtures" / "levels"

#: Each colour's cost routed as saved, the default way (its moves, and the break cost for each thread), when the
#: level was added; a route may cost less, never more.
COSTS = {
    "Aquarius": {"black": 426},
    "Aries": {"black": 493},
    "Cancer": {"black": 484},
    "Gemini": {"black": 470},
    "Leo": {"black": 551},
    "Libra": {"black": 439},
    "Sagittarius": {"black": 317},
    "Scorpio": {"black": 412},
    "Taurus": {"black": 441},
    "Virgo": {"black": 425},
    "Capricorn": {"black": 377},
    "Igy_himezzunk_2": {"black": 214, "red": 299},
    "Igy_himezzunk_3": {"black": 88, "red": 138},
    "Igy_himezzunk_4": {"black": 54, "red": 108},
    "Igy_himezzunk_5": {"black": 239, "red": 397},
    "Igy_himezzunk_6": {"black": 419, "red": 270},
    "Igy_himezzunk_7": {"black": 313, "red": 215},
    "Igy_himezzunk_8": {"black": 389, "red": 332},
    "Igy_himezzunk_9": {"black": 275, "red": 190},
    "Igy_himezzunk_10": {"black": 53, "red": 445},
    "Igy_himezzunk_11": {"black": 215, "red": 423},
    "Igy_himezzunk_12": {"black": 137, "red": 77},
    "Igy_himezzunk_13": {"black": 601, "red": 452},
    "Igy_himezzunk_14": {"black": 299, "red": 254},
    "Igy_himezzunk_15": {"black": 356, "red": 778},
    "Igy_himezzunk_16": {"black": 227, "red": 1476},
    "Igy_himezzunk_17": {"black": 638, "red": 1793},
    "Igy_himezzunk_18": {"black": 416, "red": 1260},
    "Igy_himezzunk_19": {"black": 974, "red": 1060},
    "Igy_himezzunk_20": {"black": 465, "red": 1564},
    "Igy_himezzunk_21": {"black": 356, "red": 1579},
    "Igy_himezzunk_22": {"black": 1079, "red": 1332},
    "Narodni_vyshyvky_1": {"black": 2193, "red": 1869},
    "Narodni_vyshyvky_2": {"black": 1329, "red": 2051},
    "Narodni_vyshyvky_3": {"black": 1162, "red": 2679},
    "Narodni_vyshyvky_4": {"black": 1133, "red": 2285},
    "Narodni_vyshyvky_5": {"black": 1207, "red": 1264},
    "Narodni_vyshyvky_6": {"black": 877, "red": 2568},
    "Narodni_vyshyvky_7": {"black": 600, "red": 255},
    "Narodni_vyshyvky_8": {"black": 2196, "red": 1151},
    "Narodni_vyshyvky_9": {"black": 654, "red": 494},
    "Narodni_vyshyvky_10": {"black": 1425, "red": 1502},
    "Narodni_vyshyvky_11": {"black": 1396, "red": 1662},
    "Narodni_vyshyvky_12": {"black": 2088, "red": 983},
    "Narodni_vyshyvky_13": {"black": 1504, "red": 1657},
    "Narodni_vyshyvky_14": {"black": 835, "red": 1354},
    "Narodni_vyshyvky_15": {"black": 1244, "red": 1753},
    "Narodni_vyshyvky_16": {"black": 1084, "red": 966},
    "Narodni_vyshyvky_17": {"black": 1971, "red": 2103},
    "Narodni_vyshyvky_18": {"black": 1639, "red": 1766},
    "Narodni_vyshyvky_19": {"black": 1781, "red": 1349},
    "Narodni_vyshyvky_20": {"black": 1618, "red": 1588},
    "Narodni_vyshyvky_21": {"black": 1263, "red": 989},
    "Narodni_vyshyvky_22": {"black": 2438, "red": 2047},
    "Narodni_vyshyvky_23": {"black": 967, "red": 1174},
    "Narodni_vyshyvky_24": {"black": 620, "red": 1212},
    "Narodni_vyshyvky_25": {"black": 2011, "red": 1139},
    "Narodni_vyshyvky_26": {"black": 615, "red": 813},
    "Narodni_vyshyvky_27": {"black": 1232, "red": 1140},
    "Narodni_vyshyvky_28": {"black": 836, "red": 567},
    "Narodni_vyshyvky_29": {"black": 1201, "red": 1437},
    "Narodni_vyshyvky_30": {"black": 2571, "red": 1853},
    "Narodni_vyshyvky_31": {"black": 909, "red": 1296},
    "Narodni_vyshyvky_32": {"black": 699, "red": 886},
    "Narodni_vyshyvky_33": {"black": 797, "red": 547},
    "Narodni_vyshyvky_34": {"black": 1557, "red": 1851},
    "Narodni_vyshyvky_35": {"black": 1606, "red": 1218},
    "Narodni_vyshyvky_36": {"black": 1236, "red": 958},
    "Narodni_vyshyvky_37": {"black": 1015, "red": 1017},
    "Narodni_vyshyvky_38": {"black": 1744, "red": 2344},
    "Narodni_vyshyvky_39": {"black": 1729, "red": 1788},
    "Narodni_vyshyvky_40": {"black": 1313, "red": 1343},
    "Narodni_vyshyvky_41": {"black": 1298, "red": 1049},
    "Narodni_vyshyvky_42": {"black": 1696, "red": 2592},
    "Narodni_vyshyvky_43": {"black": 1048, "red": 1012},
    "Narodni_vyshyvky_44": {"black": 929, "red": 1115},
    "Narodni_vyshyvky_45": {"black": 621, "red": 842},
    "Narodni_vyshyvky_46": {"black": 1609, "red": 934},
    "Narodni_vyshyvky_47": {"black": 799, "red": 1083},
    "Narodni_vyshyvky_48": {"black": 2465, "red": 1419},
    "Narodni_vyshyvky_49": {"black": 930, "red": 808},
    "Narodni_vyshyvky_50": {"black": 919, "red": 574},
    "Narodni_vyshyvky_51": {"black": 804, "red": 509},
    "Narodni_vyshyvky_52": {"black": 1415, "red": 1401},
    "Narodni_vyshyvky_53": {"black": 1069, "red": 551},
    "Narodni_vyshyvky_54": {"black": 1994, "red": 2127},
    "Narodni_vyshyvky_55": {"black": 1870, "red": 1526},
    "Narodni_vyshyvky_56": {"black": 2131, "red": 2162},
    "Narodni_vyshyvky_57": {"black": 1492, "red": 2047},
    "Narodni_vyshyvky_58": {"black": 821, "red": 740},
    "Narodni_vyshyvky_59": {"black": 1173, "red": 1907},
    "Narodni_vyshyvky_60": {"black": 1328, "red": 945},
    "Narodni_vyshyvky_61": {"black": 1311, "red": 537},
    "Narodni_vyshyvky_62": {"black": 1943, "red": 1295},
    "Narodni_vyshyvky_63": {"black": 903, "red": 606},
    "Narodni_vyshyvky_64": {"black": 2667, "red": 1669},
    "Narodni_vyshyvky_65": {"black": 644, "red": 774},
    "Narodni_vyshyvky_66": {"black": 2776, "red": 2361},
    "Narodni_vyshyvky_67": {"black": 539, "red": 313},
    "Narodni_vyshyvky_68": {"black": 789, "red": 1248},
    "Narodni_vyshyvky_69": {"red": 552},
    "Narodni_vyshyvky_70": {"red": 509},
    "Narodni_vyshyvky_71": {"red": 519},
    "Narodni_vyshyvky_72": {"red": 454},
    "Narodni_vyshyvky_73": {"red": 543},
    "Narodni_vyshyvky_74": {"red": 470},
    "Narodni_vyshyvky_75": {"red": 680},
    "Narodni_vyshyvky_76": {"red": 502},
    "Narodni_vyshyvky_77": {"red": 323},
    "Narodni_vyshyvky_78": {"red": 510},
    "Narodni_vyshyvky_79": {"red": 493},
    "Narodni_vyshyvky_80": {"red": 511},
    "Narodni_vyshyvky_81": {"red": 710},
    "Narodni_vyshyvky_82": {"red": 503},
    "Narodni_vyshyvky_83": {"red": 432},
    "Narodni_vyshyvky_84": {"red": 486},
    "Narodni_vyshyvky_85": {"red": 445},
    "Narodni_vyshyvky_86": {"red": 459},
    "Narodni_vyshyvky_87": {"red": 506},
    "Narodni_vyshyvky_88": {"red": 471},
    "Narodni_vyshyvky_89": {"red": 534},
    "Narodni_vyshyvky_90": {"red": 520},
    "Narodni_vyshyvky_91": {"red": 509},
    "Narodni_vyshyvky_92": {"red": 428},
    "Narodni_vyshyvky_93": {"red": 653},
    "Narodni_vyshyvky_94": {"red": 681},
    "Narodni_vyshyvky_95": {"red": 485},
    "Narodni_vyshyvky_96": {"red": 539},
    "Narodni_vyshyvky_97": {"red": 463},
    "Narodni_vyshyvky_98": {"red": 525},
    "Narodni_vyshyvky_99": {"red": 600},
    "Narodni_vyshyvky_100": {"red": 503},
    "Narodni_vyshyvky_101": {"red": 521},
    "Narodni_vyshyvky_102": {"red": 453},
    "Narodni_vyshyvky_103": {"red": 517},
    "Narodni_vyshyvky_104": {"black": 825, "red": 556},
    "Narodni_vyshyvky_105": {"black": 583, "red": 1181},
    "Narodni_vyshyvky_106": {"black": 891, "red": 853},
    "Narodni_vyshyvky_107": {"black": 1080, "red": 1053},
    "Narodni_vyshyvky_108": {"black": 1557, "red": 1131},
    "Narodni_vyshyvky_109": {"black": 1256, "red": 1346},
    "Narodni_vyshyvky_110": {"black": 1112, "red": 2158},
    "Narodni_vyshyvky_111": {"black": 1956, "red": 2068},
    "Narodni_vyshyvky_112": {"black": 830, "red": 728},
    "Narodni_vyshyvky_113": {"black": 1088, "red": 1678},
    "Narodni_vyshyvky_114": {"black": 1719, "red": 1408},
    "Narodni_vyshyvky_115": {"black": 2327, "red": 2402},
    "Narodni_vyshyvky_116": {"black": 759, "red": 461},
    "Pisces": {"black": 518},
    "Russian_Rushnik_1": {"black": 876, "red": 1625},
    "Russian_Rushnik_2": {"red": 13354},
    "Russian_Rushnik_3": {"red": 19687},
    "Russian_Rushnik_4": {"red": 3037},
    "Russian_Rushnik_5": {"red": 3806, "electric-blue-dark": 1530, "shell-pink-very-dark": 496},
    "Jabberwock": {"red": 11790},
    "Risunki_1": {"baby-blue-medium": 1013, "red": 177},
    "Risunki_2": {"baby-blue-medium": 2166, "red": 217},
    "Risunki_3": {"baby-blue-medium": 937, "red": 465, "emerald-green-light": 385},
    "Risunki_4": {"red": 1189, "baby-blue-medium": 1145, "yellow-medium": 290},
    "Risunki_5": {"baby-blue-medium": 688, "red": 329},
    "Risunki_6": {"baby-blue-medium": 731, "emerald-green-light": 637, "red": 370},
    "Risunki_7": {"baby-blue-medium": 981, "emerald-green-light": 868, "red": 1056},
    "Risunki_8": {"emerald-green-light": 3139, "baby-blue-medium": 2463, "red": 2160},
    "Risunki_9": {"emerald-green-light": 1751, "red": 1238, "baby-blue-medium": 903},
    "Risunki_10": {"baby-blue-medium": 1337, "red": 484},
    "Risunki_11": {"red": 1818, "baby-blue-medium": 1885, "emerald-green-light": 407},
    "Risunki_12": {"red": 2681, "baby-blue-medium": 2285, "emerald-green-light": 558},
    "Risunki_13": {"baby-blue-medium": 781, "red": 400, "emerald-green-light": 681},
    "Risunki_14": {"red": 442, "emerald-green-light": 383, "baby-blue-medium": 457},
    "Risunki_15": {"baby-blue-medium": 1548, "red": 1242},
    "Risunki_16": {"baby-blue-medium": 2463, "red": 2212},
    "Risunki_17": {"baby-blue-medium": 3638, "red": 1565},
    "Risunki_18": {"baby-blue-medium": 1464, "red": 1002},
    "Risunki_19": {"baby-blue-medium": 1896, "red": 1374},
    "Risunki_20": {"red": 926, "baby-blue-medium": 771},
    "Risunki_21": {"red": 678, "baby-blue-medium": 503},
    "Risunki_22": {"baby-blue-medium": 690, "yellow-medium": 556, "red": 435},
    "Risunki_23": {"red": 1578},
    "Risunki_24": {"emerald-green-light": 1642},
    "Risunki_25": {"red": 1159, "baby-blue-medium": 1048},
    "Risunki_26": {"baby-blue-medium": 679, "red": 314},
    "Risunki_27": {"baby-blue-medium": 836, "red": 382},
    "Risunki_28": {"baby-blue-medium": 505},
    "Risunki_29": {"baby-blue-medium": 606},
    "Risunki_30": {"baby-blue-medium": 980, "red": 679},
    "Risunki_31": {"baby-blue-medium": 2073, "red": 1424},
    "Risunki_32": {"red": 2039, "baby-blue-medium": 1227},
    "Risunki_33": {"red": 1091, "baby-blue-medium": 454, "emerald-green-light": 228, "yellow-medium": 205},
    "Risunki_33a": {"red": 295, "baby-blue-medium": 179, "emerald-green-light": 84, "yellow-medium": 85},
    "Risunki_34": {"red": 1477, "yellow-medium": 1009, "baby-blue-medium": 587},
    "Risunki_35": {"baby-blue-medium": 1689, "emerald-green-light": 651, "red": 342, "yellow-medium": 342},
    "Risunki_35a": {"baby-blue-medium": 433, "emerald-green-light": 183, "red": 117, "yellow-medium": 117},
    "Risunki_36": {"baby-blue-medium": 1686, "red": 1777, "emerald-green-light": 350},
    "Risunki_37": {"baby-blue-medium": 2044, "red": 927, "emerald-green-light": 714, "yellow-medium": 408},
    "Risunki_38": {"red": 772, "emerald-green-light": 1330, "baby-blue-medium": 565},
    "Risunki_39": {"baby-blue-medium": 988, "red": 392},
    "Risunki_40": {"baby-blue-medium": 1157, "red": 594},
    "Risunki_41": {"baby-blue-medium": 1326, "emerald-green-light": 849, "red": 744},
    "Risunki_42": {"emerald-green-light": 2889, "baby-blue-medium": 933, "yellow-medium": 735, "red": 594},
    "Risunki_43": {"red": 1887, "baby-blue-medium": 956, "emerald-green-light": 1814},
    "Risunki_44": {"baby-blue-medium": 1264, "red": 956, "emerald-green-light": 420, "yellow-medium": 79},
    "Risunki_45": {"baby-blue-medium": 1206, "yellow-medium": 740, "red": 596, "emerald-green-light": 404},
    "Risunki_46": {"baby-blue-medium": 254, "red": 94},
    "Risunki_47": {"baby-blue-medium": 521, "red": 385},
    "Risunki_48": {"red": 430, "baby-blue-medium": 350},
    "Risunki_49": {"baby-blue-medium": 259, "red": 150},
    "Risunki_50": {"red": 325, "baby-blue-medium": 67},
    "Risunki_51": {"red": 737, "baby-blue-medium": 468},
    "Risunki_52": {"red": 495, "baby-blue-medium": 331},
    "Shaposhnikov_1": {"red": 10028},
    "Shaposhnikov_2": {"black": 3824, "red": 6025},
    "Shaposhnikov_3": {"black": 1731, "red": 7406},
    "Shaposhnikov_4": {"red": 7427, "black": 5859},
    "Shaposhnikov_5": {"red": 6724, "black": 4972},
    "Shaposhnikov_6": {"red": 7577, "black": 2663, "yellow": 819},
    "Shaposhnikov_7": {"red": 6425, "black": 3450, "yellow": 737},
    "Shaposhnikov_8": {"red": 6976, "black": 2208, "yellow": 75},
    "Shaposhnikov_9": {"red": 6393, "black": 2280, "yellow": 177},
    "Shaposhnikov_10": {"red": 5065, "black": 2198},
    "Shaposhnikov_11": {"red": 6331, "black": 815},
    "Shaposhnikov_11a": {"black": 289},
    "Shaposhnikov_11b": {"black": 1116},
    "Shaposhnikov_11c": {"black": 2661},
    "Shaposhnikov_12": {"red": 5990, "black": 2124},
    "Shaposhnikov_13": {"red": 3300, "black": 3375},
    "Shaposhnikov_14": {"red": 2826, "black": 3309},
    "Shaposhnikov_15": {"red": 2867, "black": 2841},
    "Shaposhnikov_16a": {"red": 1914, "black": 2097, "yellow": 190},
    "Shaposhnikov_16b": {"red": 359, "black": 547},
    "Shaposhnikov_16c": {"red": 396, "black": 527},
    "Shaposhnikov_16d": {"red": 2231, "black": 1308},
    "Shaposhnikov_16e": {"red": 489, "black": 469},
    "Shaposhnikov_16f": {"red": 446, "black": 430},
    "Shaposhnikov_17a": {"red": 1806, "black": 1616},
    "Shaposhnikov_17b": {"red-dark": 199, "yellow": 685},
    "Shaposhnikov_17c": {"red": 1423, "red-dark": 1616, "black": 383, "yellow": 1043},
    "Shaposhnikov_17d": {"red": 1035, "black": 1785, "yellow": 872},
    "Shaposhnikov_17e": {"red": 697, "black": 582},
    "Shaposhnikov_18a": {"red": 509, "black": 855, "yellow": 172},
    "Shaposhnikov_18b": {"red": 904, "black": 1675},
    "Shaposhnikov_18c": {"red": 1530, "black": 1395, "yellow": 2368},
    "Shaposhnikov_18d": {"red": 613, "black": 541},
    "Shaposhnikov_18e": {"red": 2481, "black": 2322},
    "Shaposhnikov_19a": {"red": 1565, "black": 1613},
    "Shaposhnikov_19b": {"red": 393, "black": 1063},
    "Shaposhnikov_19c": {"red": 2765, "black": 1460},
    "Shaposhnikov_19d": {"red": 801, "black": 682},
    "Shaposhnikov_19e": {"red": 2087, "black": 2303},
    "Shaposhnikov_20a": {"red": 1292, "black": 1748},
    "Shaposhnikov_20b": {"red": 345, "black": 353},
    "Shaposhnikov_20c": {"red": 2617, "black": 2068},
    "Shaposhnikov_20d": {"red": 1249, "black": 822},
    "Shaposhnikov_20e": {"red": 759, "black": 659},
    "Shaposhnikov_20f": {"red": 2095, "black": 671, "yellow": 1448},
    "Shaposhnikov_21a": {"red": 3060, "black": 3490},
    "Shaposhnikov_21b": {"red": 221, "black": 268, "yellow": 200, "red-dark": 77},
    "Shaposhnikov_21c": {"red": 845, "black": 2946, "yellow": 3614},
    "Shaposhnikov_21d": {"red": 646, "black": 580},
    "Shaposhnikov_22a": {"red": 1815, "black": 3132},
    "Shaposhnikov_22b": {"red": 1063, "black": 247},
    "Shaposhnikov_22c": {"red": 1017, "black": 1050, "yellow": 574, "red-dark": 1274},
    "Shaposhnikov_22d": {"red": 548, "black": 529},
    "Shaposhnikov_22e": {"red": 2028, "black": 2033, "yellow": 1460},
    "gyergyoi_01": {"black": 6079},
    "gyergyoi_02": {"carnation-med-dk": 11376},
    "gyergyoi_03": {"blueberry-medium-light": 5127},
    "gyergyoi_04": {"black": 10750},
}


def load(name: str) -> Project:
    return serialization.load(LEVELS / f"{name}.stitchroute.json")


#: Page 11 of Shaposhnikov's album: one frame, a row of frames (an open repeat across) and a grid of them (open repeats
#: across and down).
FRAMES = ["Shaposhnikov_11a", "Shaposhnikov_11b", "Shaposhnikov_11c"]
RUNNERS = [name for name in COSTS if load(name).stretches and name not in FRAMES]


def test_every_level_is_here_in_the_current_format():
    files = sorted(LEVELS.glob("*.stitchroute.json"))
    assert sorted(f.name.removesuffix(".stitchroute.json") for f in files) == sorted(COSTS)
    for f in files:
        text = f.read_text(encoding="utf-8")
        project = serialization.loads(text)
        assert serialization.dumps(project) == text
        assert f.name == project.name.replace(" ", "_") + ".stitchroute.json"
    assert len(RUNNERS) == 12
    assert {"Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn",
            "Aquarius", "Pisces"} <= COSTS.keys()  # the zodiac


@pytest.mark.parametrize("name", sorted(COSTS))
def test_each_level_routes_validly_at_no_more_than_it_did(name):
    project = load(name)
    _, route = routed(project)  # checked against every route invariant and for doubles
    limit = project.route_settings.thread_break_cost
    cost: dict[str, int] = {}
    for thread in route.threads:
        moves = sum(m.cost for m in thread.items if isinstance(m, BacksideMove))
        cost[thread.colour_id] = cost.get(thread.colour_id, 0) + limit + moves
    assert cost.keys() == COSTS[name].keys()
    assert {c: v for c, v in cost.items() if v > COSTS[name][c]} == {}


@pytest.mark.parametrize(
    "name, kinds, mirrored",
    [
        ("Gemini", {GeneratorKind.MIRROR_V}, True),
        ("Cancer", {GeneratorKind.MIRROR_V}, True),
        ("Libra", {GeneratorKind.MIRROR_V}, True),
        ("Igy_himezzunk_2", {GeneratorKind.MIRROR_H}, True),
        ("Igy_himezzunk_17", set(GeneratorKind) - {GeneratorKind.TRANSLATE}, False),  # a floret: all eight ways
        ("Igy_himezzunk_18", set(GeneratorKind) - {GeneratorKind.TRANSLATE}, False),  # another
        ("Igy_himezzunk_19", set(GeneratorKind) - {GeneratorKind.TRANSLATE}, False),  # and a third
        ("Igy_himezzunk_20", set(GeneratorKind) - {GeneratorKind.TRANSLATE}, False),  # crosses alone
        ("Igy_himezzunk_21", set(GeneratorKind) - {GeneratorKind.TRANSLATE}, False),  # crosses alone too
        ("Igy_himezzunk_22", set(GeneratorKind) - {GeneratorKind.TRANSLATE}, False),  # even: centred on a hole
        ("Scorpio", set(), True),  # mirrored but for its tail
        ("Leo", set(), False),
    ],
)
def test_the_mirrored_motifs_are_found_mirrored(name, kinds, mirrored):
    route = route_project(load(name))
    assert {g.kind for g in route.symmetry.info.global_generators} == kinds
    # The half turn and the diagonal mirrors keep the diagonals, so the blocks they pair are copied. The straight
    # mirrors and quarter turns turn them over: a block a straight mirror pairs with another is worked as its mirror
    # image, worked backwards (amendment 25), unless the turns have fixed both already; a floret's are solved again.
    keep = {k for k in kinds if orientation_sign(k) == 1}
    assert {g.kind for b in route.symmetry.info.bands for g in b.route_copy_generators} == keep
    assert any(d.code == "symmetry_mirror_copied" for d in route.diagnostics) is mirrored
    assert bool(route.symmetry.re_solved_blocks) == (bool(kinds - keep) and not mirrored)
    assert bool(route.symmetry.copied_blocks) == (bool(keep) or mirrored)


@pytest.mark.parametrize(
    "name, line, copies",
    [("gyergyoi_01", None, 0), ("gyergyoi_02", "x = 71 and 72", 70), ("gyergyoi_03", "x = 50", 12),
     ("gyergyoi_04", "x = 71", 73)],
)
def test_the_gyergyoi_patterns_mirrored_left_to_right_have_mirror_copies(name, line, copies):
    """Each is mirrored left to right but for some crosses; where working blocks as each other's mirror images costs
    no more, they are worked so (amendment 25): about a fifth of 02, 03 and 04, none of 01."""
    route = route_project(load(name))
    notes = [d.message for d in route.diagnostics if d.code == "symmetry_mirror_copied"]
    assert len(route.symmetry.copied_blocks) == copies
    if line is None:
        assert notes == []
    else:
        (note,) = notes
        assert "mirrored left to right about " in note and f"{line} (" in note


def columns(project: Project) -> tuple[dict[int, tuple], set[frozenset[tuple[int, int]]]]:
    """Each column's cells, top to bottom, and the lines (as pairs of holes)."""
    at = {c.position: c.colour_id for c in project.cells}
    cells = {x: tuple(at.get((x, y)) for y in range(project.height)) for x in range(project.width)}
    lines = {frozenset({(o.p1.x, o.p1.y), (o.p2.x, o.p2.y)}) for o in project.ornaments}
    return cells, lines


@pytest.mark.parametrize("name", RUNNERS)
def test_each_runner_is_drawn_in_its_smallest_form(name):
    project = load(name)
    (stretch,) = project.stretches
    assert stretch.axis is ACROSS
    if stretch.kind is FLIPPED:  # the canvas is the part, from the middle of its first column to its last's
        assert (stretch.start, stretch.end) == (1, 2 * project.width - 1)
    else:
        assert stretch.kind is CLEAN and (stretch.start, stretch.end) == (0, 2 * project.width)
    st = stretched(project, copies={ACROSS: 9})
    period = st.bands[0].period
    cells, lines = columns(st.project)
    middle = st.project.width // 2
    window = range(middle - period, middle + period)
    # No shorter period, cells and lines together.
    for t in range(1, period):
        moved = {frozenset((x + t, y) for x, y in line) for line in lines}
        inside = {line for line in moved if all(x in window for x, _ in line)}
        assert not (all(cells[x] == cells[x + t] for x in window) and inside <= lines), f"a period of {t}"
    if stretch.kind is CLEAN:
        # No mirror line across the band either (a line at half cell a takes column x to a - 1 - x, hole x to a - x):
        # else it could be drawn flipped, in half the columns.
        for a in range(2 * (middle - period), 2 * middle):
            mirrored = {frozenset((a - x, y) for x, y in line) for line in lines}
            inside = {line for line in mirrored if all(x in window for x, _ in line)}
            same = all(cells[x] == cells[a - 1 - x] for x in window) and inside <= lines
            assert not same, f"a mirror line at half cell {a}"


def per_period(band, lanes) -> float:
    return lanes.period_cost * band.period / lanes.period


def test_black_on_runner_15_is_laid_at_two_a_cross_in_mirror_lanes():
    """Two strands of 31 crosses a period, one the other's mirror image: the lane solver lays the upper at 78 and the
    lower at 62 by themselves; the lower and its image make 124, two a cross, every move one step."""
    band = stretched(load("Igy_himezzunk_15")).bands[0]
    lanes = solve_mirror(band, "black")
    assert lanes is not None and lanes.mirrored == "mirror"
    assert per_period(band, lanes) == 124 == 2 * lanes.crosses
    assert per_period(band, solve_band(band, "black")) > 124
    assert min(per_period(band, c) for c in chain_options(band, "black")) > 124


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Shaposhnikov_1", [*"АБВГДЕЖЗИКЛМНОПРСТУФХЦЧЩѢЭЮЯ"]),
        ("Shaposhnikov_2", [*"АБВГДЕЖЗИІКЛМНОПРСТУФХЦЧШѢЭЮЯ", *(f"Crown {n}" for n in range(1, 6))]),
        ("Shaposhnikov_3", [*"АБВГДЕЖЗИКЛМНОПРСТУФХЦЧШѢЭЮЯ"]),
        ("Shaposhnikov_4", [*"ABCDEFGабвгдежзиіHJKLMN"]),  # Latin capitals, small Cyrillic letters in lower case
        ("Shaposhnikov_5", [*"OPQRSTUклмнопрстуфVXYZцх"]),
        ("Shaposhnikov_6", [*"АБВГДЕЖЗЧЩЫЪѢЭЮЯ", "Full stop", *"ИІКЛМНО", *"абвгдежзиклм"]),
        ("Shaposhnikov_7", [*"ПРСТУФХЦЧЩЭЮЯ", *"нопрстуфхцчш", *"12345ѣэюя67890"]),
        ("Shaposhnikov_8", [*"АБВГДЕЖЗИК", *(f"Crown {n}" for n in range(1, 4))]),
        ("Shaposhnikov_9", [*"ЛМНОПРСТУФ", *(f"Crown {n}" for n in range(1, 4))]),
        ("Shaposhnikov_10", [*"ХЦЧШѢ", "Anchor 1", *"ЭЮЯ", "Anchor 2", *"1234567890"]),
        ("Shaposhnikov_11", [*"ABCDEFGHJKLMNOP", *"1234567890", "Full stop"]),  # Latin capitals, no I
        ("Shaposhnikov_12", [*"QRSTUVXYZ", "Crown", "Gothic K", *"АБВГДЕЖЗІИКЛМНОП", *"РСТУФХЦЧШЪѢЭЮЯѲ", "Full stop"]),
        ("Shaposhnikov_13", [*"АБВГДЕЖЗИІКЛМН", *"ОПРСТУФХЦЧШЩЪ", "Y", *"ЫѢЭЮЯѲ", "Z", *"ABCDEFGHIKLMNOPQRSTUVWX"]),
        (
            "Shaposhnikov_14",
            [*"АБВГДЕЖЗИІКЛМНОПР", *"СТУФХЦЧЩЪЫѢЭЮЯѲ", "Full stop", *"ABCDEFGHIKLMNOPQRSTUVWXY", *"12345Z67890"]
            + ["НЕ", "НАДОБЕНЪ", "КЛАДЪ", "КОГДА", "ВЪ", "СЕМЬѢ", "ЛАДЪ"],  # the saying by its words
        ),
        (
            "Shaposhnikov_15",
            [*"АБВГДЕЖЗИІКЛМНОПРСТУ", *"ФХЦЧШЪЫЬѢЭЮЯѲ", *"1234567", *"ABCDEFGHIKLMNOPQRSTUVWXYZ"]
            + ["8", "9", "10", "Crown"]
            + ["I.", "II.", "III.", "IV.", "V.", "VI.", "VII.", "VIII.", "IX."],  # Roman numerals with their stops
        ),
        (
            "Shaposhnikov_17e",  # the motto, a letter met again numbered
            ["С 1", "Ч", "А 1", "С 2", "Т", "Ь 1", "Ю", "Н 1", "Е 1", "В", "Ѣ 1", "Р", "Ь 2", "Dash"]
            + ["Б", "Ѣ 2", "Д", "Ы", "Н 2", "Е 2", "П", "У", "Г", "А 2", "Й", "С 3", "Я", "Full stop"],
        ),
        (
            "Shaposhnikov_18d",  # the motto, a letter met again numbered
            ["Б 1", "Ы 1", "Л", "О", "Б 2", "Ы 2", "С 1", "Ч", "А 1", "С 2", "Т", "І", "Е 1"]
            + ["А 2", "Д 1", "Н", "И 1", "В", "П", "Е 2", "Р", "Е 3", "Д 2", "И 2"],
        ),
        (
            "Shaposhnikov_19d",  # the motto, a letter met again numbered
            ["Н", "А", "Х", "О 1", "Р", "О 2", "Ш", "І", "Й", "Ц", "В", "Ѣ", "Т 1", "О 3", "К 1", "Ъ 1"]
            + ["Л 1", "Е 1", "Т 2", "И", "Т 3", "Ъ 2", "М", "О 4", "Т 4", "Ы", "Л 2", "Е 2", "К 2", "Ъ 3", "Full stop"],
        ),
        (
            "Shaposhnikov_20e",  # the motto, a letter met again numbered
            ["Д", "О 1", "Б 1", "Р", "А 1", "Я", "С 1", "Л 1", "А 2", "В 1", "А 3", "Dash"]
            + ["Н", "А 4", "И", "Л 2", "У", "Ч", "Ш", "Е 1", "Е 2"]
            + ["Б 2", "О 2", "Г", "А 5", "Т 1", "С 2", "Т 2", "В 2", "О 3"],
        ),
        (
            "Shaposhnikov_21d",  # the motto, a letter met again numbered
            ["С 1", "Ч", "А 1", "С 2", "Т 1", "Л", "И 1", "В 1", "Ъ 1", "Т 2", "О 1", "Т 3", "Ъ 2", "Comma"]
            + ["К", "Т 4", "О 2", "В 2", "И 2", "Н 1", "А 2", "Н 2", "Е 1", "П", "Ь", "Е 2", "Т 5", "Ъ 3"]
            + ["Full stop"],
        ),
        (
            "Shaposhnikov_22d",  # the motto, a letter met again numbered
            ["Ж", "И", "З", "Н 1", "Ь", "Д 1", "А 1", "Н 2", "А 2"]
            + ["Н 3", "А 3", "Д 2", "О", "Б", "Р", "Ы", "Я", "Д 3", "Ѣ", "Л", "А 4", "Full stop"],
        ),
    ],
)
def test_the_alphabets_are_routed_letter_by_letter(name, expected):
    """Each Shaposhnikov page has a region for each of its letters, digits and numerals, in chart order, for each
    crown, dash, comma or full stop beside them and for each word of a saying; each thread stitches one region's
    crosses and back stitches alone, the regions in turn, and no stitch is left for the rest."""
    project = load(name)
    names = [r.name for r in project.regions]
    assert names == expected
    owner = {c: r.name for r in project.regions for c in r.cells}

    def regions_of(cells):
        return {owner[c] for c in cells if c in owner}

    assert all(c.position in owner for c in project.cells)
    assert all(len(regions_of(ornament_cells(o))) == 1 for o in project.ornaments)
    _, route = routed(project)
    order = [t.region for t in route.threads]
    assert order == sorted(order, key=names.index) and set(order) == set(names)
    for thread in route.threads:
        found = set()
        for s in thread.segments:
            cells = [s.cell] if s.cell else ornament_cells(project.ornament_at(HolePair(s.p1, s.p2)))
            found |= regions_of(cells)
        assert found == {thread.region}


def frame_cells(across: int, down: int) -> set[tuple[int, int]]:
    """``across`` by ``down`` frames as page 11 of Shaposhnikov's album draws them: black lines on every 32nd row and
    column, the cells beside each place where lines meet left white along the lines and the four diagonal to it
    filled, so that a corner turns on a diagonal step, an edge meets a line in a T and two lines cross in a ring."""
    width, height = 32 * across, 32 * down
    meets = {(x, y) for x in range(0, width + 1, 32) for y in range(0, height + 1, 32)}
    lines = {(x, y) for x in range(width + 1) for y in range(height + 1) if x % 32 == 0 or y % 32 == 0}
    beside = {(x + dx, y + dy) for x, y in meets for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}
    diagonal = {(x + dx, y + dy) for x, y in meets for dx in (1, -1) for dy in (1, -1)}
    return (lines - beside) | {(x, y) for x, y in diagonal if 0 <= x <= width and 0 <= y <= height}


@pytest.mark.parametrize(
    "name, copies, frames",
    [
        ("Shaposhnikov_11a", None, (1, 1)),
        ("Shaposhnikov_11b", {ACROSS: 1}, (2, 1)),
        ("Shaposhnikov_11b", None, (5, 1)),  # as saved: a row of the page
        ("Shaposhnikov_11b", {ACROSS: 8}, (9, 1)),
        ("Shaposhnikov_11c", {ACROSS: 1, DOWN: 1}, (2, 2)),
        ("Shaposhnikov_11c", None, (5, 3)),  # as saved: the page's grid
        ("Shaposhnikov_11c", {ACROSS: 2, DOWN: 5}, (3, 6)),
        ("Shaposhnikov_11c", {ACROSS: 4, DOWN: 1}, (5, 2)),  # page 12's grid
    ],
)
def test_the_frames_stretch_to_rows_and_grids_with_the_books_knots(name, copies, frames):
    """Page 11's frames, and page 12's: one frame, and a row and a grid of them that open repeats stretch to any
    length, the corners staying corners, the edges' meetings T's and the inner ones rings."""
    project = load(name)
    assert [r.axis for r in project.stretches] == [ACROSS, DOWN][: len(project.stretches)]
    assert all((r.kind, r.start, r.end) == (CLEAN, 32, 96) for r in project.stretches)
    stitched = stretched(project, copies=copies, bands=False).project
    across, down = frames
    assert (stitched.width, stitched.height) == (32 * across + 1, 32 * down + 1)
    assert {c.position for c in stitched.cells} == frame_cells(across, down)
    assert {c.colour_id for c in stitched.cells} == {"black"} and not stitched.ornaments


def test_the_borders_of_page_16_turn_their_corners_true_and_repeat():
    """Shaposhnikov 16a and 16d, page 16's two borders, as set at the user's word: 16a's corner is its own mirror image
    about its diagonal, crosses and back stitch, as far as its short top arm reaches, its top lines moved up a row for
    that, and its left arm repeats every 30 rows; 16d's corner is its own mirror image about its diagonal, and its
    chain of diamonds mirrors left to right and repeats every 17 rows, the row the redrawn chart drops put back."""
    a = load("Shaposhnikov_16a")
    cells = {(c.x, c.y): c.colour_id for c in a.cells}
    sts = {frozenset({(o.p1.x, o.p1.y), (o.p2.x, o.p2.y)}) for o in a.ornaments}
    assert (a.width, a.height) == (36, 106) and len(sts) == 415
    assert {(x, y): k for (x, y), k in cells.items() if x < 35 and y < 35} == {
        (y, x): k for (x, y), k in cells.items() if x < 35 and y < 35
    }
    near = {s for s in sts if all(x < 35 and y < 35 for x, y in s)}
    assert near == {frozenset((y, x) for x, y in s) for s in near}
    assert all(cells.get((x, y)) == cells.get((x, y + 30)) for x in range(24) for y in range(24, 76))
    assert {s for s in sts if min(y for _, y in s) >= 24 and max(y for _, y in s) <= 76} == {
        frozenset((x, y - 30) for x, y in s) for s in sts if min(y for _, y in s) >= 54
    }
    d = load("Shaposhnikov_16d")
    cells = {(c.x, c.y): c.colour_id for c in d.cells}
    assert (d.width, d.height) == (31, 105) and not d.ornaments
    corner = {(x, y): k for (x, y), k in cells.items() if x >= 4 and y <= 26}  # the top arm cut at the page's edge
    assert corner == {(30 - y, 30 - x): k for (x, y), k in corner.items()}
    chain = {(x, y): k for (x, y), k in cells.items() if 12 <= x <= 27 and y >= 22}
    assert chain == {(40 - x, y): k for (x, y), k in chain.items()}
    assert all(chain.get((x, y)) == chain.get((x, y + 17)) for x in range(12, 28) for y in range(22, 105 - 17))


def test_the_patterns_of_page_17_repeat_and_mirror_as_drawn():
    """Shaposhnikov 17a to 17e as page 17 draws them, with the user's rulings. 17a, the band: flowers along the top
    every 16 columns, the black cross the redrawn chart drops put back, and mirrored top to bottom; between them a strip
    every 28 columns, each repeat its own half turn. 17b: the anchor's yellow is its own mirror image, the rope in the
    second red apart. 17c, the right strip, does not repeat, but the scroll down its right edge, with the sprig and
    scroll above it, is drawn again 68 rows down but for three cells, as in the book, and its flower is the same turned
    a quarter or mirrored. 17d, the corner: its bottom arm repeats every 58 columns but for eleven cells, as in the
    book. 17e, the motto: the Й's breve and its И's stroke one red back stitch each."""

    def cells(name):
        return {(c.x, c.y): c.colour_id for c in load(name).cells}

    band = cells("Shaposhnikov_17a")
    assert band[(30, 1)] == "black" and set(band.values()) == {"red", "black"}
    assert all(band.get((x, y)) == band.get((x + 16, y)) for x in range(65) for y in range(10))
    assert all(band.get((x, y)) == band.get((x, 41 - y)) for x in range(81) for y in range(42) if not 15 <= y <= 26)
    assert all(band.get((x, y)) == band.get((x + 28, y)) for x in range(53) for y in range(15, 27))
    assert all(band.get((x, y)) == band.get((25 - x, 41 - y)) for x in range(26) for y in range(15, 27))
    anchor = cells("Shaposhnikov_17b")
    yellow = {c for c, k in anchor.items() if k == "yellow"}
    assert yellow == {(26 - x, y) for x, y in yellow} and set(anchor.values()) == {"yellow", "red-dark"}
    strip = cells("Shaposhnikov_17c")
    scroll = [(x, y) for x in range(18, 44) for y in range(28) if x >= 35 or y < 12]
    assert {(x, y) for x, y in scroll if strip.get((x, y)) != strip.get((x, y + 68))} == {(41, 8), (42, 8), (37, 17)}
    flower = {(x, y): k for (x, y), k in strip.items() if abs(x - 27) <= 4 and abs(y - 59) <= 4}
    assert flower == {(86 - y, 32 + x): k for (x, y), k in flower.items()}
    assert flower == {(54 - x, y): k for (x, y), k in flower.items()}
    corner = cells("Shaposhnikov_17d")
    arm = {(x, y) for x in range(10, 45) for y in range(38, 63) if corner.get((x, y)) != corner.get((x + 58, y))}
    stroke = {(35, 55), (36, 56), (37, 57), (38, 58)}  # into the first roundel, missing from the second
    assert arm == stroke | {(17, 54), (18, 51), (26, 50), (30, 58), (27, 60), (28, 61)} | {(37, 43)}
    motto = load("Shaposhnikov_17e")
    assert {(o.colour_id, frozenset({(o.p1.x, o.p1.y), (o.p2.x, o.p2.y)})) for o in motto.ornaments} == {
        ("red", frozenset({(56, 14), (57, 13)})),
        ("red", frozenset({(56, 18), (55, 19)})),
    }


def test_the_patterns_of_page_18_repeat_and_mirror_with_their_slips_made_whole():
    """Shaposhnikov 18a to 18e as page 18 means them, with the user's rulings. 18a, the square: its crosses the same
    about both diagonals and turned half way round, its back stitch the same all eight ways, with the chevron and the
    corner diagonal both charts lack put in. 18b, the band: its red lines repeat every 3 columns and are mirrored top
    to bottom, each white block four black diagonal back stitches across it, and its scroll repeats every 38 columns,
    the three crosses both charts' second repeat lacks put in. 18c, the right corner: down its arm the same mirrored
    across every 26 rows, sprigs every 12 rows in the side lanes, and its foot the arm mirrored about the corner's
    diagonal, back stitch and all, but for two red crosses where the foot is cut off. 18d, the motto: each И's stroke
    one red back stitch. 18e, the key corner: stars every 22 columns, the key every 8, mirrored about its diagonal."""

    def cells(project):
        return {(c.x, c.y): c.colour_id for c in project.cells}

    def ends(ornament):
        return frozenset({(ornament.p1.x, ornament.p1.y), (ornament.p2.x, ornament.p2.y)})

    square = load("Shaposhnikov_18a")
    a = cells(square)
    assert all(a.get((x, y)) == a.get((y, x)) == a.get((31 - x, 31 - y)) for x in range(32) for y in range(32))
    steps = {ends(o) for o in square.ornaments}
    for turn in (lambda x, y: (32 - x, y), lambda x, y: (y, x)):
        assert {frozenset(turn(*h) for h in s) for s in steps} == steps
    assert {frozenset({(23, 1), (22, 0)}), frozenset({(3, 3), (4, 4)})} <= steps and len(steps) == 188
    band = load("Shaposhnikov_18b")
    b = cells(band)
    lines = [*range(4), *range(27, 31)]
    assert all(b.get((x, y)) == b.get((x + 3, y)) == b.get((x, 30 - y)) for x in range(64) for y in lines)
    assert all(b.get((x, y)) == b.get((x + 38, y)) for x in range(29) for y in range(4, 27))
    assert b[(52, 23)] == b[(59, 14)] == b[(66, 17)] == "black"
    blocks = [(x, y) for x in range(1, 65, 3) for y in (1, 28)]
    assert not {(x + dx, y + dy) for x, y in blocks for dx in (0, 1) for dy in (0, 1)} & set(b)
    across = (((0, 0), (1, 1)), ((1, 1), (2, 2)), ((2, 0), (1, 1)), ((1, 1), (0, 2)))
    assert {(o.colour_id, ends(o)) for o in band.ornaments} == {
        ("black", frozenset({(x + i, y + j), (x + k, y + m)})) for x, y in blocks for (i, j), (k, m) in across
    }
    corner = load("Shaposhnikov_18c")
    c = cells(corner)
    assert all(c.get((x, y)) == c.get((90 - x, y + 26)) for x in range(35, 56) for y in range(2, 54))
    assert all(c.get((x, y)) == c.get((x, y + 12)) for x in range(29, 34) for y in range(61))
    assert all(c.get((x, y)) == c.get((x, y + 12)) for x in range(57, 62) for y in range(88))
    cut = {(0, 83), (1, 83)}
    assert {(x, y) for x in range(63) for y in range(43, 106) if c.get((x, y)) != c.get((y - 43, x + 43))} == cut | {
        (y - 43, x + 43) for x, y in cut
    }
    steps = {ends(o) for o in corner.ornaments}
    kept = {s for s in steps if all(0 <= y - 43 and x + 43 <= 106 for x, y in s)}
    assert len(kept) == 48 and {frozenset((y - 43, x + 43) for x, y in s) for s in kept} <= steps
    assert (55, 32) not in c and (32, 66) not in c and c[(55, 87)] == c[(51, 96)] == "yellow"
    motto = load("Shaposhnikov_18d")
    assert {(o.colour_id, ends(o)) for o in motto.ornaments} == {
        ("red", frozenset({(22, 17), (21, 18)})),
        ("red", frozenset({(54, 17), (53, 18)})),
    }
    key = cells(load("Shaposhnikov_18e"))
    assert all(key.get((x, y)) == key.get((x + 22, y)) for x in range(41, 61) for y in range(12, 42))
    assert all(key.get((x, y)) == key.get((x + 8, y)) for x in range(41, 75) for y in range(39, 53))
    assert all(key.get((x, y)) == key.get((52 - y, 52 - x)) for x in range(53) for y in range(53))
    assert key[(30, 24)] == key[(31, 24)] == "red"


def test_the_patterns_of_page_19_repeat_and_mirror_with_their_slips_made_whole():
    """Shaposhnikov 19a to 19e as page 19 means them, with the user's rulings. 19a, the top left corner: its Greek key
    every 8 columns, with the two crosses both charts lack under its hooks put in, its flowers and sprigs every 24
    columns, the sprigs turned over, its saw-tooth every 6, and its left arm its top arm mirrored about the corner's
    diagonal but where the arm is cut off. 19b, the bell band: every 12 columns, mirrored about each motif. 19c, the
    right strip and corner: down the strip the same every 42 rows but where the corner turns, and its foot the strip
    mirrored about the corner's diagonal but where the foot is cut off. 19d, the motto: its second line a row higher
    than the redrawn chart has it, as the book prints it, and each И's stroke one red back stitch. 19e, the bottom left
    corner: its zigzags every 4 cells and, where they meet, mirrored about the corner's diagonal; each arm's rosettes
    mirrored as the book means them but where it is cut off; and the two arms' rosettes the same but for their leaves
    and knots."""

    def cells(project):
        return {(c.x, c.y): c.colour_id for c in project.cells}

    def ends(ornament):
        return frozenset({(ornament.p1.x, ornament.p1.y), (ornament.p2.x, ornament.p2.y)})

    a = cells(load("Shaposhnikov_19a"))
    assert all(a.get((x, y)) == a.get((x + 8, y)) for x in range(8, 73) for y in range(9))
    assert a[(18, 0)] == a[(26, 0)] == "black"
    assert all(a.get((x, y)) == a.get((x + 24, 30 - y)) for x in range(27, 57) for y in range(9, 22))
    assert all(a.get((x, y)) == a.get((x + 6, y)) for x in range(26, 75) for y in range(23, 26))
    cut = {(45, 3), (45, 5)}
    assert {(x, y) for x in range(46) for y in range(46) if a.get((x, y)) != a.get((y, x))} == cut | {
        (y, x) for x, y in cut
    }
    b = cells(load("Shaposhnikov_19b"))
    assert all(b.get((x, y)) == b.get((x + 12, y)) == b.get((42 - x, y)) for x in range(31) for y in range(23))
    assert all(b.get((x, y)) == b.get((6 - x, y)) for x in range(7) for y in range(23))
    c = cells(load("Shaposhnikov_19c"))
    assert {(x, y) for x in range(28, 55) for y in range(41) if c.get((x, y)) != c.get((x, y + 42))} == {(44, 40)}
    cut = {(32, 55), (33, 55), (34, 55)}
    assert {(x, y) for x in range(55) for y in range(55, 110) if c.get((x, y)) != c.get((y - 55, x + 55))} == cut | {
        (y - 55, x + 55) for x, y in cut
    }
    assert c[(48, 31)] == c[(48, 33)] == c[(8, 93)] == "red" and c[(11, 99)] == c[(8, 101)] == "black"
    motto = load("Shaposhnikov_19d")
    assert sorted({cell.y for cell in motto.cells}) == [0, 1, *range(3, 12), *range(23, 30)]
    assert {(o.colour_id, ends(o)) for o in motto.ornaments} == {
        ("red", frozenset({(18, 25), (17, 26)})),
        ("red", frozenset({(38, 5), (37, 6)})),
    }
    corner = load("Shaposhnikov_19e")
    e = cells(corner)
    assert corner.height == 55
    assert all(e.get((x, y)) == e.get((x, y + 4)) for x in range(8) for y in range(42))
    assert all(e.get((x, y)) == e.get((x + 4, y)) for x in range(8, 91) for y in range(47, 55))
    assert all(e.get((x, y)) == e.get((54 - y, 54 - x)) for x in range(55) for y in range(46, 55))
    assert all(e.get((x, y)) == e.get((x, 22 - y)) for x in range(8, 31) for y in range(23))
    lyre = {(x, y) for x in range(38, 67) for y in range(25, 46) if e.get((x, y)) != e.get((132 - x, y))}
    assert lyre == {(38, 32), (38, 36)} and (94, 32) not in e and (94, 36) not in e
    arms = {(x, y) for x in range(55) for y in range(55) if e.get((x, y)) != e.get((54 - y, 54 - x))}
    assert len(arms) == 48 and all((8 <= x <= 30 and y <= 24) or (35 <= x <= 53 and 25 <= y) for x, y in arms)
    assert e[(5, 51)] == "red" and (40, 33) not in e
    assert e[(18, 17)] == e[(25, 3)] == e[(25, 4)] == e[(26, 15)] == e[(43, 31)] == "black"


def test_the_patterns_of_page_20_repeat_and_mirror_with_their_slips_made_whole():
    """Shaposhnikov 20a to 20f as page 20 means them, with the user's rulings. 20a, the top left corner: its scroll
    bands every 7 columns, the hook both charts leave without its cross given it, its diamonds every 20, its arm
    mirrored top to bottom and its left arm its top arm mirrored about the corner's diagonal. 20c, the right corner:
    its arm mirrored left to right and, below its cut top, top to bottom, the slips both charts share made whole, and
    its foot the arm mirrored about the corner's diagonal but where the foot is cut off. 20d, the key border round it:
    every 24 cells and mirrored about its corner's diagonal. 20e, the motto: the И's stroke one red back stitch. 20f,
    the bottom left corner: its lattice every 8 cells, the stray yellow taken out, mirrored about its diagonal."""

    def cells(project):
        return {(c.x, c.y): c.colour_id for c in project.cells}

    def ends(ornament):
        return frozenset({(ornament.p1.x, ornament.p1.y), (ornament.p2.x, ornament.p2.y)})

    a = cells(load("Shaposhnikov_20a"))
    for period, rows in ((7, range(9)), (20, range(8, 19)), (7, range(18, 27))):
        assert all(a.get((x, y)) == a.get((x + period, y)) for x in range(27, 74 - period) for y in rows)
    assert all(a.get((x, y)) == a.get((x, 26 - y)) for x in range(27, 74) for y in range(27))
    assert all(a.get((x, y)) == a.get((y, x)) for x in range(44) for y in range(44))
    assert a[(72, 3)] == a[(72, 23)] == "black"
    c = cells(load("Shaposhnikov_20c"))
    assert all(c.get((x, y)) == c.get((100 - x, y)) for x in range(36, 64) for y in range(66))
    assert all(c.get((x, y)) == c.get((x, 72 - y)) for x in range(35, 64) for y in range(9, 64))
    assert all(c.get((x, y)) == c.get((x, 160 - y)) for x in range(35) for y in range(66, 94))
    cut = {(45, 30), (44, 31), (55, 30), (56, 31)}
    assert {(x, y) for x in range(35, 64) for y in range(30, 94) if c.get((x, y)) != c.get((y - 30, x + 30))} == cut
    assert all(c[k] == "black" for k in cut) and (43, 11) in c and (41, 20) in c and (57, 4) not in c
    d = cells(load("Shaposhnikov_20d"))
    assert all(d.get((x, y)) == d.get((x, y + 24)) for x in range(65, 74) for y in range(71))
    assert all(d.get((x, y)) == d.get((x + 24, y)) for x in range(41) for y in range(95, 104))
    assert all(d.get((x, y)) == d.get((y - 30, x + 30)) for x in range(65, 74) for y in range(30, 104))
    motto = load("Shaposhnikov_20e")
    assert {(o.colour_id, ends(o)) for o in motto.ornaments} == {("red", frozenset({(12, 22), (11, 23)}))}
    f = cells(load("Shaposhnikov_20f"))
    assert all(f.get((x, y)) == f.get((x, y + 8)) for x in range(26) for y in range(20))
    assert all(f.get((x, y)) == f.get((x + 8, y)) for x in range(26, 66) for y in range(28, 54))
    assert all(f.get((x, y)) == f.get((53 - y, 53 - x)) for x in range(54) for y in range(54))
    assert (15, 42) not in f and f[(14, 42)] == "yellow"


def test_the_patterns_of_page_21_repeat_and_mirror_with_their_slips_made_whole():
    """Shaposhnikov 21a to 21d as page 21 means them, with the user's rulings. 21a, the top left corner: the black
    cross the book lacks taken out, its left arm its top arm mirrored about the corner's diagonal but where the left
    arm is cut off, and its top arm's rosettes every 36 columns, mirrored about each and about the flowers between.
    21b, the star: its own mirror image four ways, its middle ringed in dark red. 21c, the border: its band every 63
    columns, the slips both charts share made whole, but at its ends, kept as drawn, and its arm the band turned about
    a diagonal but at the arm's top. 21d, the motto: each И's stroke one red back stitch and the comma's tail one
    black."""

    def cells(project):
        return {(c.x, c.y): c.colour_id for c in project.cells}

    def ends(ornament):
        return frozenset({(ornament.p1.x, ornament.p1.y), (ornament.p2.x, ornament.p2.y)})

    a = cells(load("Shaposhnikov_21a"))
    assert {(x, y) for x in range(56) for y in range(56) if a.get((x, y)) != a.get((y, x))} == {(25, 55), (55, 25)}
    assert all(a.get((x, y)) == a.get((x + 36, y)) for x in range(55, 87) for y in range(33))
    assert all(a.get((x, y)) == a.get((188 - x, y)) for x in range(72, 95) for y in range(33))
    assert (10, 5) not in a and (5, 10) not in a  # the black that the book does not have, taken out
    b = cells(load("Shaposhnikov_21b"))
    four = [(x, y) for x in range(25) for y in range(25)]
    assert all(b.get((x, y)) == b.get((24 - x, y)) == b.get((x, 24 - y)) == b.get((y, x)) for x, y in four)
    ring = {(x, y) for x in range(9, 16) for y in range(9, 16) if 9 in (x, y) or 15 in (x, y)}
    ring = ring - {(12, 9), (12, 15), (9, 12), (15, 12)} | {(12, 10), (10, 12), (14, 12), (12, 14)}
    assert {k for k, v in b.items() if v == "red-dark"} == ring and b[(12, 9)] == b[(12, 12)] == "black"
    c = cells(load("Shaposhnikov_21c"))
    assert all(c.get((x, y)) == c.get((x + 63, y)) for x in range(6, 90) for y in range(40, 72))
    top = {(147, 5), (150, 3), (150, 4), (150, 5), (150, 6), (151, 6), (151, 7), (152, 7), (152, 8)}
    assert {(x, y) for x in range(121, 156) for y in range(33) if c.get((x, y)) != c.get((y + 22, x - 84))} == top
    assert c[(104, 41)] == c[(84, 51)] == c[(127, 63)] == c[(127, 5)] == c[(119, 50)] == c[(118, 51)] == "yellow"
    assert c[(142, 71)] == c[(136, 30)] == "black"
    assert all(k not in c for k in [(105, 42), (104, 43), (53, 61), (55, 61), (135, 60)])
    assert c[(5, 53)] == "black" and c[(153, 63)] == c[(147, 5)] == "yellow"  # the ends, as drawn
    assert not {(155, 62), (154, 63), (153, 64), (154, 64), (155, 64), (155, 65)} & c.keys()
    motto = load("Shaposhnikov_21d")
    assert {(o.colour_id, ends(o)) for o in motto.ornaments} == {
        ("red", frozenset({(38, 2), (37, 3)})),
        ("red", frozenset({(24, 18), (23, 19)})),
        ("black", frozenset({(76, 7), (75, 8)})),
    }
    m = cells(motto)
    assert m[(75, 6)] == m[(79, 22)] == "black" and (75, 7) not in m


def test_the_patterns_of_page_22_repeat_and_mirror_with_their_slips_made_whole():
    """Shaposhnikov 22a to 22e as page 22 means them, with the user's rulings. 22a, the top corner: its outer strip
    every 12 columns and 12 rows, its band every 42 columns, mirrored about each flower, but at its cut left end,
    the slips made whole. 22b, the lattice strip, every 8 rows; 22c, the scroll strip, every 35 rows, by majority.
    22d, the motto: the И's stroke and the З's bar one red back stitch each, the И otherwise the Н. 22e, the rose
    corner: its lines and lattice every 4 cells, the lattice's sides black back stitches joining its corners."""

    def cells(project):
        return {(c.x, c.y): c.colour_id for c in project.cells}

    def ends(ornament):
        return frozenset({(ornament.p1.x, ornament.p1.y), (ornament.p2.x, ornament.p2.y)})

    def off(grid, pairs):
        return {s for s, t in pairs if grid.get(s) != grid.get(t)}

    a = cells(load("Shaposhnikov_22a"))
    cut = {(0, 13), (0, 20), (0, 22), (0, 24), (1, 14), (1, 21), (1, 23)}  # the band's left end, cut
    assert off(a, [((x, y), (x + 42, y)) for x in range(37) for y in range(7, 37)]) == cut
    assert off(a, [((x, y), (22 - x, y)) for x in range(23) for y in range(7, 37)]) == cut | {
        (22 - x, y) for x, y in cut
    }
    assert not off(a, [((x, y), (106 - x, y)) for x in range(32, 75) for y in range(7, 37)])
    assert not off(a, [((x, y), (x + 12, y)) for x in range(97) for y in range(7)])
    assert not off(a, [((x, y), (x, y + 12)) for x in range(109, 116) for y in range(6, 31)])
    assert a[(19, 8)] == a[(18, 9)] == a[(22, 24)] == "red" and a[(48, 16)] == a[(48, 17)] == a[(11, 28)] == "black"
    assert (110, 32) not in a and not cut & a.keys()
    b = cells(load("Shaposhnikov_22b"))
    assert not off(b, [((x, y), (x, y + 8)) for x in range(10) for y in range(97)])
    assert b[(4, 85)] == "black" and b[(6, 14)] == b[(8, 16)] == b[(1, 11)] == "red"
    c = cells(load("Shaposhnikov_22c"))
    assert not off(c, [((x, y), (x, y + 35)) for x in range(30) for y in range(71)])
    assert c[(1, 54)] == c[(2, 55)] == c[(5, 58)] == "black" and (9, 64) not in c
    assert c[(17, 0)] == c[(14, 9)] == "red-dark" and sum(v == "red-dark" for v in c.values()) == 574
    motto = load("Shaposhnikov_22d")
    assert {(o.colour_id, o.kind.value, ends(o)) for o in motto.ornaments} == {
        ("red", "diagonal", frozenset({(19, 3), (18, 4)})),
        ("red", "orthogonal", frozenset({(23, 3), (24, 3)})),
    }
    m = cells(motto)
    assert off(m, [((17 + x, y), (27 + x, y)) for x in range(3) for y in range(7)]) == {(18, 3)}
    assert not off(m, [((27 + x, y), (53 + x, y)) for x in range(3) for y in range(7)])  # Н 1 and Н 2
    assert not off(m, [((27 + x, y), (x, y + 13)) for x in range(3) for y in range(7)])  # Н 1 and Н 3
    assert all(m.get((46 + x, y)) == m.get((58 + x, y)) == m.get((5 + x, y + 13)) == m.get((68 + x, y + 13))
               for x in range(5) for y in range(7))  # А 1 to 4
    assert all(m.get((39 + x, y)) == m.get((13 + x, y + 13)) == m.get((49 + x, y + 13)) for x in range(5)
               for y in range(8))  # Д 1 to 3
    assert m[(75, 19)] == "black"  # the full stop
    rose = load("Shaposhnikov_22e")
    e = cells(rose)
    assert not off(e, [((x, y), (x + 4, y)) for x in range(75) for y in range(19, 22)])
    assert not off(e, [((x, y), (x + 4, y)) for x in range(100) for y in range(48, 56)])
    assert not off(e, [((x, y), (x, y + 4)) for x in range(107, 116) for y in range(44)])
    assert e[(115, 21)] == "black" and e[(69, 21)] == "red" and (90, 31) not in e
    joined = 0
    for o in rose.ornaments:
        (x, y), (u, v) = sorted([(o.p1.x, o.p1.y), (o.p2.x, o.p2.y)])
        corners = [(x - 1, y - 1), (u, v)] if v > y else [(x - 1, y), (u, v - 1)]  # the crosses it runs between
        assert o.colour_id == "black" and o.kind.value == "diagonal" and (x, min(y, v)) not in e
        joined += all(e.get(k) == "black" for k in corners)
    assert len(rose.ornaments) == 168 and joined == 164  # the four at the lattice's ends join one corner
