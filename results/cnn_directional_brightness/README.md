# Directional-brightness export evidence

These eight JSON/CSV files were copied unchanged from the user's `epuck_cnn_candidate (1).zip` export. Its `sign_cnn.keras` hash was verified against the deployed model before importing the evidence. The model is stored once at [the deployment path](../../controllers/autonomous/model/sign_cnn.keras).

Model SHA-256: `a92f86f6ad21f17091a49f90210787533f07908ca017573c26e3ae163d813574`.

The user explicitly selected `directional_brightness` after reviewing validation direction-pair results. The original automatic brightness ranking selected `dim`, which failed those pairs. The export correctly names the selected model but retains the original automatic `selection_rule` description; that description does not record the manual override. The current notebook includes the override cell. Do not interpret the stale wording as evidence that automatic ranking selected this model.

The export's temporal and complete-course fields are `NOT_EVALUATED` because they predate the Webots run. The later [measured course summary](../../controllers/autonomous/logs/course_20261209T170631_509929Z_summary.json) identifies the same model and records completed actions. The export files are preserved rather than retrospectively editing the notebook's reported results.

The 128/128 result comes from saved reloaded-model predictions; the repository validator verifies their arithmetic, split membership, image hashes, and model identity without rerunning TensorFlow. The test set has been inspected and used before, so it is not a pristine external benchmark. Lighting stress reuses the same test images at synthetic brightness factors. These measurements and one successful course run do not establish general reliability.
