# Test results and evidence

> Historical recordings and packaging analysis from 8 December 2026. See the [current README](../README.md) and [validation details](VALIDATION.md) for the current CNN and measured five-sign run.

These results come from existing user-run simulation recordings, recalculated during packaging on 2026-12-08. No fresh end-to-end simulation, CNN, autonomous sign-response, or lap-completion claim is made.

## P/PD comparison

Original source files:

- [Baseline CSV](../controllers/vision_controller/logs/baseline_20261208_182542_065861.csv) and [JSON](../controllers/vision_controller/logs/baseline_20261208_182542_065861.json).
- [Working PD CSV](../controllers/vision_controller/logs/working_pd_20261208_182857_122371.csv) and [JSON](../controllers/vision_controller/logs/working_pd_20261208_182857_122371.json).

| Measurement | Baseline | Working PD |
| --- | ---: | ---: |
| Kp / Ki / Kd | 1.0 / 0 / 0 | 2.0 / 0 / 0.1 |
| Base wheel speed (rad/s) | 1.5 | 1.5 |
| Summary duration (simulated s) | 180 | 180 |
| Sample count | 5625 | 5625 |
| Sampling interval (s) | 0.032 | 0.032 |
| Last sample elapsed time (s) | 179.968 | 179.968 |
| Missing-line samples | 0 | 0 |
| Mean signed image error (px) | -11.517301429265821 | -5.786690675186033 |
| MAE (px) | 11.517301429265821 | 5.786690675186033 |
| Population error variance (px²) | 0.9074698815272396 | 0.8396513136672286 |
| RMSE (px) | 11.55663022226184 | 5.8587917085310535 |
| Estimated mean forward speed (m/s) | 0.030000000000000006 | 0.030000000000000006 |

Recomputed MAE reduction: 49.7565405340%; variance reduction: 7.4733684545%. Both Kp and Kd changed. The comparison cannot isolate the derivative term. Error is measured in image pixels, not metres. Speed equals wheel radius × mean commanded wheel velocity, not observed robot displacement. Zero missing-line samples does not prove a lap. Summaries correctly leave lap completion null.

Samples span 0 through 179.968 s; each represents a 0.032 s control interval, and the controller finishes at the 180 s limit before adding another row. There is no padding. All startup transients are retained. Metrics use line-found FOLLOW_LINE samples; old CSVs without a state column implicitly contain line-following samples. Variance is population variance (`numpy.var`, ddof=0). No extra trimmed analysis is presented.

![Tracking error](../results/plots/tracking_error.png)
![MAE and variance](../results/plots/error_comparison.png)

## Keyboard stop/resume

The user manually verified the three-second stop and automatic resume. [CSV](../controllers/vision_controller/logs/working_pd_20261208_184247_069562.csv) and [JSON](../controllers/vision_controller/logs/working_pd_20261208_184247_069562.json) also provide recorded evidence: 798 samples, one accepted test stop, 94 contiguous STOP_HOLD samples at 0.032 s = 3.008 simulated seconds of hold commands, followed by FOLLOW_LINE. Both wheel commands are zero throughout the hold. The run ended with `controller_ended` after about 25.504 s, not the 180 s limit. Hold duration is discretised logged command time, not external physical timing. Its error/speed metrics are separate from the designated working-PD comparison run; stopping reduces whole-recording estimated mean speed.

## T-junction manoeuvres

| Trial | Source CSV | Matching original JSON | Encoder turn (deg) | Approach distance (m) | Exit distance (m) | Missing line in APPROACH/EXIT |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| right | [190103 CSV](../controllers/junction_controller/logs/junction_20261208_190103_602424.csv) | absent | -89.26241711372747 | 0.5991120000000001 | 0.2505092000000002 | 0 |
| left | [190303 CSV](../controllers/junction_controller/logs/junction_20261208_190303_334700.csv) | [JSON](../controllers/junction_controller/logs/junction_20261208_190303_334700.json) | +89.26241711372747 | 0.5991120000000001 | 0.2505092000000002 | 0 |

Both transition APPROACH → ALIGN → TURN → EXIT → DONE in 32.032 simulated seconds from APPROACH to first DONE. Right transition times are 1.856, 15.872, 22.784, 25.536, 33.888 s. Left transition times are 1.472, 15.488, 22.400, 25.152, 33.504 s. CSVs include IDLE and post-DONE rows: 1586 total rows for right (527 additional DONE rows), 1142 for left (95 additional DONE rows). These stationary tails are retained in the originals but excluded from active-driving plots/duration; the first DONE sample marks the endpoint.

Angles and distances are encoder estimates assuming wheel radius 0.02 m, axle length 0.052 m and no slip. They are not external ground truth. Direction was selected by keyboard, not CNN. Junction location is calibrated from the starting pose, not visually recognised. The first 0.035 m of EXIT is straight clearance before camera steering resumes. No missing-line sample in approach/exit does not independently confirm branch placement; inspect the simulation visually.

![Junction progression](../results/plots/junction_progression.png)

## Reproduction and limitations

Run `python scripts/analyze.py` from an environment with `requirements-analysis.txt` installed. It reads the exact original files above, checks summary metrics/gains/counts, time intervals and speed calculations, verifies stop hold/resume commands and available junction summary values/events, then writes [metrics JSON](../results/metrics.json) and the plots. The missing original right-turn summary is explicitly reported rather than manufactured. Earlier `pid_*.csv` logs are preserved as exploratory history and are not used for the controlled comparison.

Static checks and dataset inspection are described in [VALIDATION.md](VALIDATION.md). Full autonomous integration, CNN evaluation and independent lap verification remain pending.

## Repeat right-turn trial — 2026-12-08, 19:31 session

The user reran the right turn and exited cleanly. Both original controller-generated files are now included: [CSV](../controllers/junction_controller/logs/junction_20261208_193155_753337.csv) and [JSON](../controllers/junction_controller/logs/junction_20261208_193155_753337.json). This adds a complete right-turn recording pair; it does not fabricate or replace the absent JSON from the earlier 19:01 trial.

CSV and JSON agree: selected direction `right`, final state `DONE`, encoder turn -89.26241711372747°, approach distance 0.5991120000000001 m and exit distance 0.2505092000000002 m. Zero line-missing samples occur in APPROACH/EXIT. State times are APPROACH 2.592 s, ALIGN 16.608 s, TURN 23.52 s, EXIT 26.272 s and DONE 34.624 s; active duration through first DONE is 32.032 simulated seconds. As before, measurements are encoder estimates, and direction comes from keyboard input. Packaging validated the supplied logs; no fresh agent-run simulation is claimed.
