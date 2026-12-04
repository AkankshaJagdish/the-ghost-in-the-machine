# Test fixtures

Real room photos for the container smoke test (`scripts/compose_smoke.sh`) and the opt-in live YOLO test. Both come from Wikimedia Commons, are CC0 (public domain dedication), and were downscaled to 960 px wide.

- `dining_room.jpg`: "Abbotsford House Dining Room.jpg". YOLO11n finds tables and chairs.
- `kitchen.jpg`: "Futuro House no. 001, kitchen area, sink, kitchen table.jpg". YOLO11n finds no supported class, so the API returns the default room flagged as fallback.
