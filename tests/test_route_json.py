"""Reading route JSON back (schema 3): exact round trip and strict checks."""

import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from test_properties import add_ornaments, cell_lists, ornament_specs, project_with

from stitchroute.core import serialization
from stitchroute.core.errors import RouteFormatError
from stitchroute.core.geometry import Diagonal
from stitchroute.core.samples import demo_project
from stitchroute.core.serialization import dumps_route, load_route, loads_route, route_from_dict
from stitchroute.routing import route_project


def round_trips(route) -> bool:
    text = dumps_route(route)
    back = loads_route(text)
    return dumps_route(back) == text and back == route


@pytest.mark.parametrize(
    "name",
    ["three_cherries", "slavic_emblem", "two_emblems_mirror_v", "green_apple", "red_currant", "folk_panel", "three_bands"],
)
def test_fixture_routes_round_trip(name):
    route = route_project(serialization.load(f"tests/fixtures/{name}.json"))
    assert round_trips(route)


def test_the_demo_with_ornaments_and_three_colours_round_trips():
    assert round_trips(route_project(demo_project()))


@settings(max_examples=40, deadline=None)
@given(cells=cell_lists, specs=ornament_specs, over=st.sampled_from(list(Diagonal)))
def test_generated_routes_round_trip(cells, specs, over):
    project = project_with(cells, over)
    add_ornaments(project, specs)
    assert round_trips(route_project(project))


def test_load_route_reads_a_file(tmp_path):
    route = route_project(demo_project())
    path = tmp_path / "route.json"
    serialization.save_route(route, path)
    assert load_route(path) == route
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(RouteFormatError, match="not UTF-8"):
        load_route(path)


@pytest.fixture(scope="module")
def document():
    return json.loads(dumps_route(route_project(demo_project())))


def first_move(doc):
    return next(i for t in doc["threads"] for i in t["items"] if i["type"] == "backside_move")


@pytest.mark.parametrize(
    "change, problem",
    [
        (lambda d: d.__setitem__("extra", 1), "$.extra: unknown key"),
        (lambda d: d.__setitem__("format", "stitchroute.project"), "$.format: expected 'stitchroute.route'"),
        (lambda d: d.__setitem__("schema_version", 1), "schema version 1 lists no copied or re-solved block ids"),
        (lambda d: d.__setitem__("schema_version", 2), "schema version 2 gives no band column ranges"),
        (lambda d: d.__setitem__("schema_version", 4), "written by a newer stitchroute"),
        (lambda d: d["symmetry"]["bands"][0].pop("x_range"), "missing key 'x_range'"),
        (lambda d: d["symmetry"]["bands"][0].__setitem__("x_range", [0]), ".x_range: expected"),
        (lambda d: d["summary"].__setitem__("threads", 99), "$.summary.threads: expected"),
        (lambda d: first_move(d).__setitem__("length", 7), ".length: expected"),
        (lambda d: first_move(d)["path"].append([0, 99]), "$.summary.travel_steps: expected"),  # continuity: validate_route
        (lambda d: d["threads"][0]["items"][0].__setitem__("role", "sideways"), ".role: expected 'under' or 'over'"),
        (lambda d: d["steps"][1].__setitem__("segment", {"thread": 0, "item": 1}), "names no segment"),
        (lambda d: d["steps"].pop(), "$.summary.steps: expected"),
        (lambda d: d["diagnostics"].append({"severity": "fatal", "code": "x", "message": "y"}), "severity: expected"),
        (lambda d: d["symmetry"]["bands"][0].__setitem__("band_id", 7), ".band_id: expected a string"),
    ],
)
def test_a_broken_document_is_refused_with_its_path(document, change, problem):
    doc = json.loads(json.dumps(document))
    change(doc)
    with pytest.raises(RouteFormatError) as excinfo:
        route_from_dict(doc)
    assert any(problem in p for p in excinfo.value.problems), excinfo.value.problems


def test_invalid_json_and_duplicate_keys_are_refused():
    with pytest.raises(RouteFormatError, match="invalid JSON"):
        loads_route("{")
    with pytest.raises(RouteFormatError, match="duplicate key 'format'"):
        loads_route('{"format": 1, "format": 2}')
    with pytest.raises(RouteFormatError, match="expected an object"):
        loads_route("[]")
