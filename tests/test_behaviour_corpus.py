"""behaviour_corpus: ROUTE classes follow the documented order; the census agrees with the converter's own chains."""
import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("behaviour_corpus", ROOT / "tools/behaviour_corpus.py")
bc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bc)


def test_classes():
    c = bc.classify
    assert c("Script", "x", "Transform", "y") == "script"
    assert c("RigidBody", "position", "Transform", "set_translation") == "physics"
    assert c("OrientationInterpolator", "value_changed", "HAnimJoint", "set_rotation") == "keyframe-next"  # not physics
    assert c("TouchSensor", "isActive", "BooleanFilter", "set_boolean") == "sensor"
    assert c("TimeSensor", "fraction_changed", "BooleanSequencer", "set_fraction") == "keyframe-next"
    assert c("IntegerSequencer", "value_changed", "Switch", "set_whichChoice") == "keyframe-next"
    assert c("BooleanToggle", "toggle_changed", "Transform", "visible") == "event-logic"
    assert c("TimeSensor", "isActive", "Transform", "visible") == "clock"
    assert c("Transform", "translation_changed", "PositionChaser", "set_destination") == "follower"
    assert c("CoordinateInterpolator2D", "value_changed", "TextureCoordinate", "set_point") == "keyframe-next"


def test_census_matches_the_converter_on_the_conformance_cases(tmp_path):
    out = tmp_path / "c.json"
    bc.run(out, [f"cases={ROOT / 'conformance/cases'}"])
    r = json.loads(out.read_text())
    by = {f["path"]: f for f in r["files"]}
    assert by["behaviour-position-interp.x3d"]["classes"] == {"baked": 2}
    assert by["behaviour-orientation-interp.x3d"]["classes"] == {"baked": 2}
    assert by["behaviour-probe-touch-route.x3d"]["classes"] == {"sensor": 1}
    assert by["instancing-use-transform.x3d"]["uses"] == 1 and by["instancing-use-shape.x3d"]["uses"] == 1


def _scalar_to(field):
    return ET.fromstring(
        "<X3D><Scene><TimeSensor DEF='T'/><ScalarInterpolator DEF='S' key='0 1' keyValue='0 1'/>"
        "<Material DEF='M'/><ROUTE fromNode='T' fromField='fraction_changed' toNode='S' toField='set_fraction'/>"
        f"<ROUTE fromNode='S' fromField='value_changed' toNode='M' toField='{field}'/></Scene></X3D>")


def test_census_scalar_chains():
    assert [c for c, _ in bc.census(_scalar_to("set_transparency"))[0]] == ["baked", "baked"]       # -> opacity
    assert [c for c, _ in bc.census(_scalar_to("set_shininess"))[0]] == ["keyframe-next", "keyframe-next"]
