# TripTime | NYC taxi duration prediction

**A rider knows the pickup zone, intended destination and departure time. What can we tell them before the meter starts?** For the [first example](../examples/trips.json), a weekday morning ride from zone 161 to 236, the API returns 13.08 minutes. This is metered travel time. It excludes pickup wait and has no live traffic signal.

[Watch the captioned local demo](../reports/milestone-6/triptime.webm) · [Run it yourself](runbook.md)

![Training, serving and separate deployment exercises](architecture.svg)

## What the tests establish

| Question | Measurement | Interpretation |
|---|---|---|
| Did learning help? | [March holdout](../reports/milestone-2/report.md) · 100,000 trips | MAE fell from 8.365 minutes for the median to 4.118 for boosting, about 51% lower. This average gives no guarantee for a particular ride. |
| Did a neural network improve it? | [Separate June comparison](../reports/milestone-10/report.md) · 4.467 vs 4.395 minutes MAE | PyTorch lost to the April-trained boosting comparator. The January serving model stayed in place. |
| How fast was serving? | [Local benchmark](../reports/milestone-3/report.md) · 1,050 successful requests | Across three repeats, single-client p95 ranged from 39.72 to 45.65 ms. With four clients it ranged from 133.38 to 195.01 ms. Batches of 32 served 997–1,040 trips/s with one client. |
| Can it recover? | [Local replay](../reports/milestone-10/rollback.json) · 11.42 seconds | A corrupted disposable copy caused two failed checks and one alert. Rollback restored both examples and all ten replayed predictions. |
| Did cloud serving agree? | [AWS verification](../reports/milestone-5/aws.json) · two exact matches | One tunneled batch took 189 ms. A single observation cannot establish a cloud latency distribution. |

The HTTP benchmark used one Windows workstation, one Uvicorn worker and two native threads. Each repetition excluded ten warmups. Requests used repeated synthetic inputs. Production throughput, live drift and service availability remain unmeasured.

## Decisions to explain in an interview

**What would cause leakage?** Trip distance, fare and drop-off time are known after the ride. The API excludes them. The historical drop-off zone proxies for intended destination, which assumes riders follow their stated plan. January trained the models, February selected one, and March tested the frozen choice. See [data decisions](data-decisions.md) and [model card](model-card.md).

**Why keep the assistant separate?** It answers questions from project documents. The prediction tool sends structured inputs to FastAPI. A fluent answer can still be wrong, and matching an earlier prediction only proves consistency. Accuracy needs observed trip durations.

**Why two deployments?** Local Kubernetes demonstrated probes, resource limits and a Service. A single temporary EC2 host demonstrated repeatable provisioning with Terraform at a smaller cost. The host is a single point of failure. Access requires an SSH tunnel. There is no public inference endpoint.

**What happens if the artifact is corrupt?** Liveness can stay green while readiness fails. Stop sending requests, preserve the failed version identity, restore a trusted release and verify its digest and predictions. The timed rollback was a local exercise.

## Cost and scope

The [cost worksheet and demo instructions](../deploy/aws/README.md) estimate roughly $0.049 per hour for compute, storage and IPv4. Two sequential attempts totaled about 71 minutes, approximately $0.06 at those rates before taxes or other charges. Billing remains unreconciled. The first host shut down after a Windows encoding error. The second recovered from an SSH interruption. Terraform removed the resources and independent AWS checks confirmed cleanup.
