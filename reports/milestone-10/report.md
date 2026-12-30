# Milestone 10 | Local release and recovery

On December 24, the local workflow rejected one model, raised one alert during a simulated February replay and restored release A. The restart and verification took 11.42 seconds on this workstation.

## Release decision

The workflow reapplied the original Milestone 7 rules to recorded June results. The neural model lost to the April-fitted boosting comparator on MAE (4.467 vs 4.395 minutes) and P90 error (9.560 vs 9.491). It met the latency limit. The active release stayed unchanged and the neural model was never served.

## Recovery evidence

| Stage | Observed outcome |
| --- | --- |
| Verified B | 10/10 predictions matched the frozen model |
| Corrupted disposable copy | Liveness stayed available. Two consecutive prediction and readiness checks returned HTTP 503 and triggered one alert. |
| Restored A | Readiness returned HTTP 200. Both saved examples and all ten historical predictions matched exactly. |

Both releases used the same January-trained pipeline. Rollback restored the intact artifact and the outstanding request limit from two to four. All four temporary processes stopped. This simulation covers local restart recovery only. Historical rows remain local.

The core suite passed 64 tests and the assistant environment passed 89. These suites overlap and include the 12 release tests. See the [workflow](../../docs/mlops-workflow.md) and [frozen plan](../../docs/mlops-plan.md).
