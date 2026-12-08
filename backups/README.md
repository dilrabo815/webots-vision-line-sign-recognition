# Historical controller backups

`vision_controller/vision_controller_backup.py` and `vision_controller/vision_controller_old.py` are byte-preserved older source files moved out of the active controller directory during packaging. Neither is assigned by a world. The active implementation remains `controllers/vision_controller/vision_controller.py`.

For historical inspection, compare these files without overwriting the active controller. The backup that imports `collect_signs` needs that module alongside it (or the corresponding module search path) if independently exercised. These files are historical context, not a supported alternate launch procedure. Their original relative locations and SHA-256 values appear in `docs/SOURCE_MANIFEST.json`.
