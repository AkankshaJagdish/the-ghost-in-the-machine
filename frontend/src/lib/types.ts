export type Vec3 = [number, number, number];

/** Normalised 0..1 box, origin top-left of the (EXIF-corrected) uploaded image. */
export interface BBox {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface DetectedObject {
  id: string;
  label: string;
  confidence: number;
  bbox: BBox;
  position: "left" | "center" | "right";
}

/** Normalised 0..1 rect where the haunting asset is anchored on the photo. */
export interface Placement {
  asset_id: string;
  object_id: string;
  name: string;
  effect: string;
  model: string;
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface SceneObject {
  id: string;
  label: string;
  position: Vec3;
  size: Vec3;
}

export interface SceneAsset {
  asset_id: string;
  object_id: string;
  name: string;
  model: string;
  effect: string;
  position: Vec3;
  scale: number;
}

export interface Interaction {
  target_id: string;
  beat: string;
}

export interface SceneConfig {
  room: Vec3;
  camera: Vec3;
  fog_density: number;
  candles: Vec3[];
  objects: SceneObject[];
  assets: SceneAsset[];
  interactions: Interaction[];
  fallback: boolean;
}

export interface Narrative {
  text: string;
  beats: { object_id: string; text: string }[];
  fallback: boolean;
  provider: string;
}

export interface QAReport {
  passed: boolean;
  issues: { code: string; message: string }[];
  checks_run: number;
}

export interface HauntResponse {
  scene_id: string;
  objects: DetectedObject[];
  placements: Placement[];
  story: Narrative;
  scene: SceneConfig;
  qa: QAReport;
  fallbacks: { vision: boolean; narrative: boolean; scene: boolean; haunting: boolean };
}
