"""Narrative agent: LLM provider (server-side key) with coherent template fallback."""

from __future__ import annotations

import json
import logging
import random
import re
from collections.abc import Sequence
from typing import Protocol

import httpx

from app.config import Settings
from app.haunting.assets import load_templates
from app.schemas import Beat, DetectedObject, Narrative, Placement

log = logging.getLogger(__name__)

MIN_WORDS, MAX_WORDS, TARGET_WORDS = 150, 250, 195
BANNED = re.compile(
    r"\b(blood\w*|gor(e|y)|guts?|mutilat\w*|decapitat\w*|corpses?|murder\w*|kill\w*|stab\w*|"
    r"dismember\w*|entrails|torture\w*|slaughter\w*)\b",
    re.IGNORECASE,
)


class NarrativeProvider(Protocol):
    name: str

    def generate(self, objects: Sequence[DetectedObject], placements: Sequence[Placement]) -> Narrative: ...


def word_count(text: str) -> int:
    return len(text.split())


def _anchors(objects: Sequence[DetectedObject], placements: Sequence[Placement]) -> list[DetectedObject]:
    by_id = {o.id: o for o in objects}
    return [by_id[p.object_id] for p in placements if p.object_id in by_id]


class TemplateProvider:
    name = "template"

    def generate(self, objects: Sequence[DetectedObject], placements: Sequence[Placement]) -> Narrative:
        t = load_templates()
        anchors = _anchors(objects, placements)
        if not anchors:
            return Narrative(text=t["generic"], beats=[], fallback=True, provider=self.name)
        beats = [
            Beat(object_id=o.id, text=t["beats"][o.label].format(position=o.position))
            for o in anchors
            if o.label in t["beats"]
        ]
        if not beats:
            return Narrative(text=t["generic"], beats=[], fallback=True, provider=self.name)
        # The story text covers each distinct label once; every object still gets its own beat.
        first_of_label: dict[str, str] = {}
        label_of = {o.id: o.label for o in anchors}
        for b in beats:
            first_of_label.setdefault(label_of[b.object_id], b.text)
        shown = list(first_of_label.values())
        extra = list(t["atmosphere"])
        random.Random(len(shown) * 7 + sum(len(s) for s in shown)).shuffle(extra)
        base = [t["opening"], *shown, t["closing"]]
        words = sum(word_count(s) for s in base)
        fillers: list[str] = []
        while words < TARGET_WORDS and extra:
            s = extra.pop()
            fillers.append(s)
            words += word_count(s)
        # Weave fillers between beats, keeping the closing last.
        body = [t["opening"]]
        for i, s in enumerate(shown):
            body.append(s)
            if i < len(fillers):
                body.append(fillers[i])
        body.extend(fillers[len(shown) :])
        body.append(t["closing"])
        return Narrative(text=" ".join(body), beats=beats, fallback=False, provider=self.name)


class LLMProvider:
    """OpenAI-compatible chat completions client. The key is read from server settings only and
    is never logged or returned. UNTESTED against a live API: no key is available in CI; tests
    exercise it with a mocked transport."""

    name = "llm"

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        if not settings.llm_api_key:
            raise ValueError("LLM key not configured")
        self._settings = settings
        self._transport = transport

    def generate(self, objects: Sequence[DetectedObject], placements: Sequence[Placement]) -> Narrative:
        anchors = _anchors(objects, placements)
        listing = [{"object_id": o.id, "label": o.label, "position": o.position} for o in anchors]
        prompt = (
            "Write an eerie but gentle, non-gory ghost story of about 200 words set in the room described by "
            "this list of objects. Mention every label by name. Respond with JSON only: "
            '{"story": string, "beats": {"<object_id>": "one sentence"}}. Objects: ' + json.dumps(listing)
        )
        with httpx.Client(timeout=20.0, transport=self._transport) as client:
            resp = client.post(
                f"{self._settings.llm_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {self._settings.llm_api_key}"},
                json={
                    "model": self._settings.llm_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.8,
                },
            )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
        story = str(data["story"]).strip()
        raw_beats = data.get("beats", {})
        known = {o.id for o in anchors}
        beats = [Beat(object_id=k, text=str(v)) for k, v in raw_beats.items() if k in known]
        return Narrative(text=story, beats=beats, fallback=False, provider=self.name)


def check_narrative(n: Narrative, objects: Sequence[DetectedObject], placements: Sequence[Placement]) -> list[str]:
    problems: list[str] = []
    wc = word_count(n.text)
    if not MIN_WORDS <= wc <= MAX_WORDS:
        problems.append(f"word_count:{wc}")
    if BANNED.search(n.text) or any(BANNED.search(b.text) for b in n.beats):
        problems.append("banned_term")
    lowered = n.text.lower()
    for o in _anchors(objects, placements):
        if o.label not in lowered:
            problems.append(f"missing_label:{o.label}")
    return problems


def run_narrative(
    objects: Sequence[DetectedObject],
    placements: Sequence[Placement],
    provider: NarrativeProvider | None,
) -> Narrative:
    """Never raises. Falls back to the template provider on error or failed post-checks."""
    if provider is None or isinstance(provider, TemplateProvider):
        return TemplateProvider().generate(objects, placements)
    try:
        result = provider.generate(objects, placements)
        issues = check_narrative(result, objects, placements)
        if not issues:
            known = {b.object_id for b in result.beats}
            # Fill any missing beats from templates so every placed object stays clickable.
            tmpl = TemplateProvider().generate(objects, placements)
            missing = [b for b in tmpl.beats if b.object_id not in known]
            return result.model_copy(update={"beats": [*result.beats, *missing]})
        log.warning("narrative post-check failed: %s", issues)
    except Exception as exc:
        log.warning("narrative provider failed: %s", type(exc).__name__)
    result = TemplateProvider().generate(objects, placements)
    return result.model_copy(update={"fallback": True})


def build_provider(settings: Settings) -> NarrativeProvider:
    if settings.llm_api_key:
        return LLMProvider(settings)
    return TemplateProvider()
