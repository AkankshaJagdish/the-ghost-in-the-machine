"""Pydantic contracts shared by all agents and the API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

SUPPORTED_LABELS: tuple[str, ...] = (
    "sofa",
    "chair",
    "window",
    "door",
    "mirror",
    "lamp",
    "painting",
    "tv",
    "bed",
    "table",
    "bookshelf",
)

HorizontalPosition = Literal["left", "center", "right"]


class BBox(BaseModel):
    """Normalized box, top-left origin, all values in [0, 1]."""

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def _inside(self) -> BBox:
        if self.x + self.w > 1 + 1e-9 or self.y + self.h > 1 + 1e-9:
            raise ValueError("bbox exceeds image bounds")
        return self


class DetectedObject(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    label: str
    confidence: float = Field(ge=0, le=1)
    bbox: BBox
    position: HorizontalPosition


class VisionResult(BaseModel):
    objects: list[DetectedObject]
    fallback: bool = False
    detector: str = "heuristic"
    reason: str | None = None


class Asset(BaseModel):
    id: str
    name: str
    compatible_labels: list[str]
    effect: str
    model: str


class Placement(BaseModel):
    """A ghostly asset anchored to a detected object. Rect is normalized, top-left origin."""

    asset_id: str
    object_id: str
    name: str
    effect: str
    model: str
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)


class Beat(BaseModel):
    object_id: str
    text: str


class Narrative(BaseModel):
    text: str
    beats: list[Beat]
    fallback: bool = False
    provider: str = "template"


class SceneObject(BaseModel):
    id: str
    label: str
    position: tuple[float, float, float]
    size: tuple[float, float, float]


class SceneAsset(BaseModel):
    asset_id: str
    object_id: str
    name: str
    model: str
    effect: str
    position: tuple[float, float, float]
    scale: float


class Interaction(BaseModel):
    target_id: str
    beat: str


class SceneConfig(BaseModel):
    room: tuple[float, float, float]
    camera: tuple[float, float, float]
    fog_density: float
    candles: list[tuple[float, float, float]]
    objects: list[SceneObject]
    assets: list[SceneAsset]
    interactions: list[Interaction]
    fallback: bool = False


class QAIssue(BaseModel):
    code: str
    message: str


class QAReport(BaseModel):
    passed: bool
    issues: list[QAIssue]
    checks_run: int


class Fallbacks(BaseModel):
    vision: bool = False
    narrative: bool = False
    scene: bool = False
    haunting: bool = False


class HauntResponse(BaseModel):
    scene_id: str
    objects: list[DetectedObject]
    placements: list[Placement]
    story: Narrative
    scene: SceneConfig
    qa: QAReport
    fallbacks: Fallbacks
