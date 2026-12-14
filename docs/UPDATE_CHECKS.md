# 14 December 2026 update checks

## Scope and current files

Prepared from the Desktop project's actual local changes. The current report is
[Webots_Research_Report_2026-12-14.pdf](Webots_Research_Report_2026-12-14.pdf),
copied byte-for-byte from `Webots_Research_Report_last.pdf` in the project root.
All four pages were rendered and visually reviewed. It remains unchanged:
its statements that the fresh CSVs had not yet been audited and no new suite
pass was asserted describe its preparation time. The checks below were performed
later. Slides are excluded at the user's request.

The current App Inventor source is `webots_mobile_addon/WebotsTiltFix.aia`.
It is preserved without rebuilding. The user-confirmed working iPhone controls
are distinct from automated tests. No physical iPhone or Webots simulation was
run during this review, and no measured disconnect timing is claimed.

## Reproducibility checks

Used `/Users/dilrabo/Desktop/webots-project-final/.venv/bin/python`:
Python 3.12.12, installed TensorFlow 2.22.0 and Keras 3.15.1.
`pip freeze` agrees with `requirements-lock-macos.txt`.
Training remains separately pinned to TensorFlow 2.21.0 in the notebook.
Notebook JSON parses; its only cell-source change is that dependency pin.
Other notebook differences are saved outputs/formatting, preserved as supplied.
No training cells or TensorFlow inference were rerun.

- `scripts/validate.py --help`: inspected.
- `scripts/validate.py`: PASS, including five-sign reference, dataset/evaluation,
  canonical world generation, and source/artifact checks.
- `scripts/validate.py --course-summary controllers/closed_lap/logs/course_20261209T173448_751660Z_summary.json`:
  FAIL on the historical closed-world hash. The regenerated clean world differs
  from the saved world measured on 9 December. This is not waived; historical
  logs and hashes remain untouched.
- `-m unittest discover -s scripts -p 'test_*.py'`: PASS, 15 tests.
- Changed/new Python sources compile; notebook JSON is valid; `git -c core.whitespace=cr-at-eol diff --cached --check`
  passes with original CSV CRLF endings preserved. Canonical mobile world equals route-builder output with only the
  controller name changed to `mobile_closed_lap`. Shared controller/model/route
  paths remain relative to the project.
- AIA ZIP integrity, screen JSON and block XML parse successfully. Both
  RequestHeaders assignments use nested lists with `Accept: application/json`.

The existing reference validator selects closed-lap artifacts only for course
`closed_lap`; mobile evidence uses `closed_lap_mobile_demo`. It is not claimed
as a full mobile-validator pass. No validation rules or historical hashes were
changed to conceal the distinction.

## Fresh mobile evidence

`controllers/mobile_closed_lap/logs/course_20261214T090928_249751Z` has summary,
frames and detections files. Summary endpoint is `done`, lap completed, override
false, 16/16 completed responses, 8 turns and zero duplicate/unexpected actions.
The 14,002 frame rows include 10,501 tracking samples. Independently recomputing
from frame CSV yields MAE 0.6504856680316159 px, RMSE 4.035594916592303 px, and
summed XY distance 11.795101487713518 m (floating-point equivalent to summary).
Summary reports duration 448.064 s, position residual 0.000612780296988248 m,
heading residual 0.004723979139859086 degrees and overall/moving speeds
0.026324590879235044 / 0.029436518208343174 m/s.
Controller, mobile helper, world, model, settings and route SHA-256 values match
current files exactly. This was a focused arithmetic and artifact check, not a
complete independent reconstruction of every detection/action event.
The recorded route-helper hash is null, so its run-time identity is unverified.

All seven other supplied summaries have endpoint `interrupted` and completed
false; only some have the mobile-override flag. Do not classify every interruption
as manual takeover. The `course_20261214T105459_307527Z` frame/detection pair has
no summary and is incomplete evidence, not a successful lap. These supplied files
are preserved without changing their labels. Historical 9 December evidence and
README metrics remain unchanged.

## Remaining device and presentation work

A measured phone disconnect test and any new phone/video demonstration require
the devices. Auto restarts the saved clean world; it cannot recover an arbitrary
manual pose. The service exits when autonomous completion ends the controller.
Slides and their pending screenshots were deliberately not included or edited.
