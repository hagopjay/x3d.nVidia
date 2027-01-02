"""Gate A0 generator: writes gates/gate_scene.x3d (X3D 4.0) with a source -> Convolver -> SpatialSound chain,
the impulse response and the source both inline as MFFloat, plus gates/gate_scene.manifest.json
(sha256 of every array, so a browser witness can rebuild the offline reference exactly).

Never hand-edit the .x3d; edit this script.
Run: python gates/make_gate_scene.py --xsd /path/to/x3d_mcp/src/x3d_mcp/validation/schemas/x3d-4.0.xsd
"""
import argparse, hashlib, json, pathlib, sys
import numpy as np
from lxml import etree
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from acousticlib import t60 as T

FS = 48000
ap = argparse.ArgumentParser(); ap.add_argument("--xsd"); ap.add_argument("--t60", type=float, default=0.6)
a = ap.parse_args()

ir = T.synth_ir(a.t60, FS, duration=1.0, seed=7).astype(np.float32)
ir /= np.max(np.abs(ir))                                    # normalise HERE, so Convolver.normalize can stay false
t = np.arange(int(0.30 * FS)) / FS                          # 0.3 s source: 440 Hz tone, 20 ms raised-cosine edges
env = np.minimum(1.0, np.minimum(t, t[-1] - t) / 0.02); env = 0.5 - 0.5 * np.cos(np.pi * np.clip(env, 0, 1))
src = (0.5 * np.sin(2 * np.pi * 440.0 * t) * env).astype(np.float32)

def mf(x):                                                   # 6 significant digits; the manifest hashes the ROUNDED values
    return " ".join("%.6g" % v for v in x)
ir_r = np.array([float("%.6g" % v) for v in ir], dtype=np.float32)
src_r = np.array([float("%.6g" % v) for v in src], dtype=np.float32)

xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<X3D profile="Immersive" version="4.0" xsi:noNamespaceSchemaLocation="http://www.web3d.org/specifications/x3d-4.0.xsd" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <head>
    <component name="Sound" level="3"/>
    <meta name="title" content="Gate A0: Convolver in X_ITE"/>
    <meta name="generator" content="x3d.acoustic/gates/make_gate_scene.py"/>
  </head>
  <Scene>
    <WorldInfo title="Gate A0" info='["source 440 Hz 0.3 s -> Convolver(normalize=false) -> SpatialSound", "ir synthetic T60 {a.t60} s, fs {FS}"]'/>
    <Viewpoint position="0 1.6 6" description="front"/>
    <ListenerPointSource DEF="LISTENER" position="0 1.6 0" trackCurrentView="true"/>
    <SpatialSound DEF="EMITTER" location="2 1.6 -3" spatialize="true" enableHRTF="false" distanceModel="INVERSE">
      <Convolver DEF="ROOM" normalize="false" buffer="{mf(ir_r)}">
        <BufferAudioSource DEF="SRC" sampleRate="{FS}" numberOfChannels="1" loop="true" startTime="1" buffer="{mf(src_r)}"/>
      </Convolver>
    </SpatialSound>
    <Transform translation="2 1.6 -3"><Shape><Appearance><Material diffuseColor="0.9 0.5 0.1"/></Appearance><Sphere radius="0.2"/></Shape></Transform>
    <Transform translation="0 -0.05 -3"><Shape><Appearance><Material diffuseColor="0.3 0.3 0.35"/></Appearance><Box size="8 0.1 8"/></Shape></Transform>
  </Scene>
</X3D>
'''
(HERE / "gate_scene.x3d").write_text(xml, encoding="utf-8")
man = {"schema": "loom.acoustic.ir/1", "id": "gate-a0", "fs": FS, "channels": 1, "length": int(len(ir_r)),
       "method": {"kind": "synthetic", "params": {"t60_s": a.t60, "seed": 7, "peak_normalised": True}},
       "t60": {"estimator": "schroeder-T20", **T.t60_from_ir(ir_r, FS)},
       "normalize": False, "embedding": {"mode": "inline_mffloat", "digits": 6},
       "sha256": hashlib.sha256(ir_r.tobytes()).hexdigest(),
       "source": {"fs": FS, "length": int(len(src_r)), "sha256": hashlib.sha256(src_r.tobytes()).hexdigest()},
       "x3d_bytes": len(xml.encode()), "x3d_sha256": hashlib.sha256(xml.encode()).hexdigest()}
(HERE / "gate_scene.manifest.json").write_text(json.dumps(man, indent=1))
print("wrote gate_scene.x3d", len(xml.encode()), "bytes;  T60 re-estimated from the ROUNDED ir: %.4f s" % man["t60"]["t60_s"])
if a.xsd:
    schema = etree.XMLSchema(etree.parse(a.xsd))
    doc = etree.fromstring(xml.encode())
    ok = schema.validate(doc)
    print("XSD 4.0:", "VALID" if ok else "INVALID"); [print("  ", e) for e in schema.error_log][:5]
    # negative control: the same scene with the draft node names must be refused
    bad = xml.replace("BufferAudioSource", "AudioBufferSource").replace("ListenerPointSource", "ListenerPoint")
    print("control (draft node names) refused:", not schema.validate(etree.fromstring(bad.encode())))
    sys.exit(0 if ok else 1)
