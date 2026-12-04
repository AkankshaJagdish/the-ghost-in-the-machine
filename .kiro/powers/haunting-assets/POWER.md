---
name: "haunting-assets"
displayName: "Haunting Assets"
description: "Ghostly 3D asset catalog and non-gory narrative templates for The Ghost in the Machine"
keywords: ["haunting", "ghost", "assets", "narrative", "template"]
---
# Haunting Assets Power

Provides the asset library used by the Haunting Engine and the narrative templates used by the fallback Narrative provider.

## Contents
- `assets/library.json`: assets with `id`, `name`, `compatible_labels`, `effect`, `model` (primitive recipe for Three.js).
- `templates/narrative.json`: opening, per-label beat, and closing sentences.

## Usage
- Read the library when changing the Haunting Engine; keep `compatible_labels` within the Vision label set.
- Keep templates eerie and non-gory.
- The local MCP server `haunting-assets` (`scripts/asset_mcp_server.py`) exposes `list_assets` and `get_template`.
