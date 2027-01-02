# Can one X3D file carry a room you can hear?

*2 January 2027. Receipts: `receipts/acoustic-20270102-browser.json`, `receipts/acoustic-20270102-rtf.json`.*

**Go, with one workaround in the file until X_ITE changes.** X_ITE 16.9.3 in Chrome 159 convolves exactly as numpy does (error 1.8e-7 of the signal). No GPU is needed for an ordinary room.

| Criterion (SPEC section 8) | Result |
|---|---|
| G1 browser output equals offline convolution, and a wrong response is caught | **pass**: 1.8e-7 against a bound of 1e-3; the wrong response gives 0.11 |
| G2 reverberation time recovered | pass (28 December) |
| G3 file stays valid and under size limits | pass for one second, mono, 48 kHz; longer and stereo not tried |
| G4 at least 4 times faster than real time | **pass** for a 2 s response: 101 times with one convolver, 9.2 with eight. A 6 s response with eight convolvers fails at 2.5 |
| G5 a second renderer agrees | not run |

## What the browser showed that validation did not

`gate_scene.x3d` passes the X3D 4.0 schema and plays **silence**. Three separate causes, all read in X_ITE's source and confirmed by recording:

1. `BufferAudioSource.load` defaults to true, and X_ITE ignores inline `buffer` samples unless it is false.
2. X_ITE also needs `bufferLength`, which the X3D 4.0 schema lists as an output and so does not allow in a file. A valid file therefore cannot play inline samples there. Putting the sound in `url` as a `data:` WAV works and is valid.
3. X_ITE gives the response to the browser's `ConvolverNode` before it sets `normalize`. The browser scales at that moment with its own default, true. `normalize="false"` in the file has no effect, and this room comes out 35.3 dB too quiet, which is exactly Web Audio's normalising factor (-35.26 dB predicted, -35.26 measured).

The workaround for the third is a small Script that assigns `Convolver.buffer` to itself on the first frame. With it the level is right to a millionth of a decibel. `gates/make_witness_scenes.py` writes all the variants.

At the right level this response peaks at 1.34 and would clip, so a scene for listeners needs a lower `gain` (AC-10).
