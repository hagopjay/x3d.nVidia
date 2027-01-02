"""Variants of the gate scene for the browser witness (AC-04). Generated from gate_scene.x3d; nothing here is edited by hand.

  shipped      gate_scene.x3d as it is: inline source floats, no `load`, no length
  url          the source as a float32 WAV in a data: URL (valid against X3D 4.0)
  url-bypass   the same with Convolver.enabled="false", so the source reaches SpatialSound unchanged
  url-rearm    `url` plus a Script that assigns Convolver.buffer to itself on the first frame, after `normalize` is set
Run: python make_witness_scenes.py --out DIR [--xsd x3d-4.0.xsd]
"""
import argparse, base64, io, pathlib, struct, sys
import numpy as np
from lxml import etree

HERE = pathlib.Path(__file__).resolve().parent
REARM = (
    '<TimeSensor DEF="Once" loop="true" cycleInterval="1"/>',
    '<Script DEF="Rearm" directOutput="true"><field name="tick" accessType="inputOnly" type="SFTime"/>'
    '<field name="clock" accessType="initializeOnly" type="SFNode"><TimeSensor USE="Once"/></field>'
    '<field name="conv" accessType="initializeOnly" type="SFNode"><Convolver USE="ROOM"/></field>'
    '<![CDATA[ecmascript:\nfunction tick () { clock .enabled = false; conv .buffer = new MFFloat (... conv .buffer); }\n]]></Script>',
    '<ROUTE fromNode="Once" fromField="time" toNode="Rearm" toField="tick"/>')


def wav32(x: np.ndarray, fs: int) -> bytes:
    """Mono 32-bit float WAV."""
    data = np.asarray(x, "<f4").tobytes()
    return (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 3, 1, fs, fs * 4, 4, 32)
            + b"data" + struct.pack("<I", len(data)) + data)


def variants(text: str) -> dict:
    parser = etree.XMLParser(huge_tree=True)

    def build(url: bool, bypass: bool = False, rearm: bool = False) -> str:
        root = etree.fromstring(text.encode(), parser)
        src, conv = root.find(".//BufferAudioSource"), root.find(".//Convolver")
        if url:
            floats = np.array(src.attrib.pop("buffer").split(), dtype=np.float32)
            src.set("url", '"data:audio/wav;base64,' + base64.b64encode(wav32(floats, int(float(src.get("sampleRate"))))).decode() + '"')
        if bypass:
            conv.set("enabled", "false")
        if rearm:
            for node in REARM:
                root.find("Scene").append(etree.fromstring(node, etree.XMLParser(strip_cdata=False)))
            root.find("head/component").addnext(etree.fromstring('<component name="Scripting" level="1"/>'))
        return etree.tostring(root, encoding="unicode")

    return {"shipped": text, "url": build(True), "url-bypass": build(True, bypass=True), "url-rearm": build(True, rearm=True)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--xsd")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    schema = etree.XMLSchema(etree.parse(a.xsd)) if a.xsd else None
    for name, text in variants((HERE / "gate_scene.x3d").read_text()).items():
        (out / f"{name}.x3d").write_text(text)
        ok = None if schema is None else schema.validate(etree.fromstring(text.encode(), etree.XMLParser(huge_tree=True)))
        print(name, len(text), "bytes", "" if ok is None else ("XSD valid" if ok else f"XSD INVALID {schema.error_log.last_error}"))
