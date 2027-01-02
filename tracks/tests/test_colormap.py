import numpy as np, pytest
from fieldlayer import colormap as cm

def test_roundtrip_8bit_within_derived_bound():
    r = cm.roundtrip_witness(-120.0, -40.0, bits=8)
    print("8-bit: measured %.4g dB, derived bound %.4g dB" % (r["max_error"], r["bound"]))
    assert r["ok"] and r["max_error"] <= r["bound"]

def test_roundtrip_3_decimals_within_derived_bound():
    r = cm.roundtrip_witness(0.0, 1.0, decimals=3, bits=None)
    print("3-decimal: measured %.4g, derived bound %.4g (fraction of range)" % (r["max_error"], r["bound"]))
    assert r["ok"]

def test_channels_never_exceed_one():
    col, _ = cm.encode(np.linspace(-5, 5, 1001), 0, 1, bits=None, decimals=3)
    assert col.max() <= 1.0 and col.min() >= 0.0

def test_out_of_range_is_flagged_not_decoded_silently():
    _, clipped = cm.encode([-1.0, 0.5, 2.0, np.nan], 0.0, 1.0)
    assert clipped.tolist() == [True, False, True, True]

def test_control_flat_segment_is_refused():
    stops = cm.STOPS.copy(); stops[3, 1:] = stops[2, 1:]          # segment 2->3 has zero speed
    with pytest.raises(cm.ColormapRefused, match="flat segment"):
        cm.derive_bound(stops)

def test_control_looping_map_is_refused():
    stops = cm.STOPS.copy(); stops[-1, 1:] = stops[0, 1:] + 0.001  # ends where it began
    with pytest.raises(cm.ColormapRefused, match="self-proximity"):
        cm.check_injective(stops)

def test_control_channel_above_one_is_refused():
    stops = cm.STOPS.copy(); stops[4, 1] = 1.0059                  # the Earth export failure value
    with pytest.raises(cm.ColormapRefused, match="above 1"):
        cm.derive_bound(stops)

def test_error_scales_with_range():
    a = cm.roundtrip_witness(0, 1, n=20001)["max_error"]
    b = cm.roundtrip_witness(0, 100, n=20001)["max_error"]
    assert abs(b / a - 100) < 1.0
