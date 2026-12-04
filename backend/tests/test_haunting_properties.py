import math

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.haunting.assets import default_library
from app.haunting.engine import _overlaps, place_assets
from app.schemas import SUPPORTED_LABELS, BBox, DetectedObject

LIB = list(default_library())
ASSETS = {a.id: a for a in LIB}

unit = st.floats(min_value=0, max_value=1, allow_nan=False)


@st.composite
def bboxes(draw):
    w = draw(st.floats(min_value=0.001, max_value=1))
    h = draw(st.floats(min_value=0.001, max_value=1))
    x = draw(st.floats(min_value=0, max_value=1 - w))
    y = draw(st.floats(min_value=0, max_value=1 - h))
    return BBox(x=x, y=y, w=w, h=h)


@st.composite
def detections(draw):
    n = draw(st.integers(min_value=0, max_value=25))
    ids = draw(st.lists(st.text(min_size=1, max_size=6), min_size=n, max_size=n))  # may contain duplicates
    out = []
    for i in ids:
        out.append(
            DetectedObject(
                id=i,
                label=draw(st.sampled_from([*SUPPORTED_LABELS, "unicorn", ""])),
                confidence=draw(unit),
                bbox=draw(bboxes()),
                position=draw(st.sampled_from(["left", "center", "right"])),
            )
        )
    return out


CFG = settings(max_examples=200, deadline=None, suppress_health_check=[HealthCheck.too_slow])


@CFG
@given(detections(), st.integers(0, 2**32))
def test_assets_inside_bounds(objs, seed):
    for p in place_assets(objs, LIB, seed):
        assert 0 <= p.x and 0 <= p.y
        assert p.x + p.w <= 1 + 1e-9 and p.y + p.h <= 1 + 1e-9
        assert all(math.isfinite(v) for v in (p.x, p.y, p.w, p.h))


@CFG
@given(detections(), st.integers(0, 2**32))
def test_no_overlaps(objs, seed):
    ps = place_assets(objs, LIB, seed)
    rects = [(p.x, p.y, p.w, p.h) for p in ps]
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            assert not _overlaps(rects[i], rects[j])


@CFG
@given(detections(), st.integers(0, 2**32))
def test_every_asset_compatible_with_anchor(objs, seed):
    by_id = {}
    for o in objs:
        by_id.setdefault(o.id, o)
    ps = place_assets(objs, LIB, seed)
    assert len({p.object_id for p in ps}) == len(ps)
    for p in ps:
        anchors = [o for o in objs if o.id == p.object_id]
        assert anchors, "placement references a missing object"
        assert any(o.label in ASSETS[p.asset_id].compatible_labels for o in anchors)


@CFG
@given(detections(), st.integers(0, 2**32))
def test_deterministic_and_order_independent(objs, seed):
    a = place_assets(objs, LIB, seed)
    b = place_assets(list(objs), LIB, seed)
    assert a == b
    c = place_assets(list(reversed(objs)), LIB, seed)
    # Reversal can change which duplicate-id object wins, so compare only when ids are unique.
    if len({o.id for o in objs}) == len(objs):
        assert a == c


@CFG
@given(detections(), st.integers(0, 2**32), st.lists(st.sampled_from(LIB), max_size=7))
def test_never_crashes_with_any_library(objs, seed, lib):
    place_assets(objs, lib, seed)


def test_asset_use_limit():
    objs = [
        DetectedObject(
            id=f"s{i}", label="mirror", confidence=0.9, bbox=BBox(x=i * 0.2, y=0.1, w=0.1, h=0.1), position="left"
        )
        for i in range(5)
    ]
    ps = place_assets(objs, LIB, 1)
    assert len(ps) == 2


@given(xff=st.text(max_size=80), peer=st.sampled_from(["8.8.8.8", "203.0.113.9", "::1", "testclient"]))
def test_client_key_ignores_forwarded_header_from_untrusted_peer(xff, peer):
    from app.limits import client_key, parse_trusted_proxies

    assert client_key(peer, xff, parse_trusted_proxies(["172.28.0.10/32"])) == peer
