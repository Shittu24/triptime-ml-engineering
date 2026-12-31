# Experiment scope and release decisions

The production candidate is the frozen January gradient boosting pipeline. Each experiment below answers a separate engineering question. Historical milestone numbers identify the corresponding reports.

| Question | Decision | Evidence |
|---|---|---|
| Should a neural predictor replace boosting? | Keep boosting. The PyTorch candidate passed the latency rule and missed both error gates. | [Controlled June comparison](../reports/milestone-7/report.md) |
| Can generated answers be trusted without verification? | The local language model produced unsupported answers. Separate retrieval from prediction. | [Transformer evaluation](../reports/milestone-8/report.md) |
| Can the assistant ground explanations and call the model? | Keep the revised retrieval workflow. The original result remains available for comparison. | [Original](../reports/milestone-9/report.md) and [revision](../reports/milestone-9/revision-1/report.md) |
| Can a release recover after an artifact failure? | Verify readiness, model digest and replayed predictions before marking the restored release active. | [Local rollback](../reports/milestone-10/report.md) |
| Can we serve the same artifact outside the workstation? | The API ran in [local Kubernetes](../deploy/local/README.md) and on [temporary EC2](../deploy/aws/README.md). Both environments were removed. | [AWS results](../reports/milestone-5/aws.json) |

Historical plans record the decisions made before evaluation. Observed test sets are no longer fresh holdouts. The local chat pilot has separate [evidence](../reports/milestone-10.6/report.md) from the retrieval regression suite.
