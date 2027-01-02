"""AC-04, offline half: does the recorded scene equal numpy's convolution of the recorded bypass scene with the impulse response in the file?

The source loops with period P, everything after the Convolver is linear and time-invariant, so in steady state one period of the output is the CIRCULAR convolution of one period of the
bypass recording with the response folded to P. Scale is fitted separately and reported: shape error and gain are two different questions.
Run: python compare_witness.py --scenes DIR --recordings DIR [--out receipt.json]
"""
import argparse, hashlib, json, pathlib, sys
import numpy as np
from lxml import etree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from acousticlib import t60 as T

NRMSE_MAX = 1e-3        # declared before the first comparison
CONTROL_FACTOR = 10.0   # SPEC section 5, step 5
GAIN_MAX_DB = 0.1


def fold(x, period):
    x = np.pad(x, (0, -len(x) % period))
    return x.reshape(-1, period).sum(axis=0)


def compare(out, dry, ir, period, start=0):
    """out, dry: (n, 2) recordings at steady state. Returns shape error after the best lag and one gain, and that gain."""
    y, x = out[start:start + period], dry[start:start + period]
    want = np.fft.irfft(np.fft.rfft(x, axis=0) * np.fft.rfft(fold(ir, period))[:, None], period, axis=0)
    cross = np.fft.irfft((np.fft.rfft(y, axis=0) * np.conj(np.fft.rfft(want, axis=0))).sum(axis=1), period)
    want = np.roll(want, int(np.argmax(cross)), axis=0)
    gain = float((y * want).sum() / (want * want).sum())
    return {"nrmse": float(np.linalg.norm(y - gain * want) / np.linalg.norm(y)), "gain": gain, "gain_db": 20 * float(np.log10(abs(gain)))}


def web_audio_scale(ir, rate):
    """The factor Web Audio applies when ConvolverNode.normalize is true at the time the buffer is set (one channel)."""
    return 10 ** (-58 / 20) * (44100 / rate) / float(np.sqrt(np.mean(ir ** 2)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenes", required=True)
    ap.add_argument("--recordings", required=True)
    ap.add_argument("--log", help="JSON lines printed by browser_witness.mjs")
    ap.add_argument("--out")
    a = ap.parse_args()
    root = etree.parse(str(pathlib.Path(a.scenes) / "shipped.x3d"), etree.XMLParser(huge_tree=True))
    conv, src = root.find(".//Convolver"), root.find(".//BufferAudioSource")
    ir, period, rate = np.array(conv.get("buffer").split(), dtype=np.float32), len(src.get("buffer").split()), 48000
    tape = lambda n: np.fromfile(pathlib.Path(a.recordings) / f"{n}.f32", "<f4").reshape(-1, 2).astype(float)
    dry = tape("url-bypass")
    other = T.synth_ir(0.3, rate, duration=1.0, seed=7)
    rows = {"shipped": {"peak": float(np.abs(tape("shipped")).max())}}
    for name in ("url", "url-rearm"):
        rows[name] = {**compare(tape(name), dry, ir, period), "control_other_ir_nrmse": compare(tape(name), dry, other / np.abs(other).max(), period)["nrmse"]}
    scale = web_audio_scale(ir, rate)
    out = {"what": "X_ITE Convolver against numpy, recorded in Chrome", "rows": rows, "web_audio_normalize_scale": scale, "web_audio_normalize_scale_db": 20 * float(np.log10(scale)),
           "thresholds": {"nrmse_max": NRMSE_MAX, "control_factor": CONTROL_FACTOR, "gain_max_db": GAIN_MAX_DB},
           "ir_sha256": hashlib.sha256(ir.tobytes()).hexdigest(), "period_samples": period, "rate": rate,
           "browser": [json.loads(l) for l in open(a.log)] if a.log else None}
    print(json.dumps({k: v for k, v in out.items() if k != "browser"}, indent=1))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(out, indent=1))
