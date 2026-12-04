from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from PIL import Image

from app.agents.vision import HeuristicDetector
from app.schemas import SUPPORTED_LABELS


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(
    w=st.integers(min_value=1, max_value=64),
    h=st.integers(min_value=1, max_value=64),
    color=st.tuples(*[st.integers(0, 255)] * 3),
)
def test_heuristic_bboxes_valid(w, h, color):
    objs = HeuristicDetector().detect(Image.new("RGB", (w, h), color))
    assert 3 <= len(objs) <= 6
    for o in objs:
        b = o.bbox
        assert o.label in SUPPORTED_LABELS
        assert 0 <= b.x and 0 <= b.y and b.w > 0 and b.h > 0
        assert b.x + b.w <= 1.0 + 1e-9 and b.y + b.h <= 1.0 + 1e-9
        assert 0 <= o.confidence <= 1
