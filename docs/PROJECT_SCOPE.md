# Project scope

## Question

How do a simple nearest-road baseline and an interpretable sequence-based matcher behave on the same prepared vehicle GPS trajectories and road network?

## Minimum viable module

1. Read a bounded or staged slice of the Rome Taxi dataset. Normalize positions and timestamps, preserve row identifiers, and form trajectory segments.
2. Flag invalid observations and implausible jumps under documented policies. Preserve genuine stops and turns. Keep an auditable distinction between flags and removed records.
3. Build or load a Rome drive network with reproducible provenance. Generate a bounded set of projected road candidates per GPS point and a nearest-road baseline.
4. Implement a log-space HMM and Viterbi decoder using point-to-road distance and the difference between observed and routed displacement. Handle unmatched observations and disconnected routes explicitly.
5. Provide an installable package, synthetic fixtures, offline unit tests and a small notebook. Compare coverage, residuals, connected segments and runtime under a common configuration.

## Evaluation boundaries

Real Rome Taxi traces have no verified position ground truth available to this team. A small road residual measures consistency with the chosen road network. A synthetic experiment with known reference points can measure position error under its stated noise and sampling model. Report those results separately. Network changes between 2014 and the chosen OSM snapshot are a source of uncertainty. Coordinate reprojection changes representation and units.

Exclude real-time processing, deep learning, city-scale experiment sweeps, exact driven-route reconstruction and exhaustive OSM turn-restriction support. Reference GNSS experiments are optional after the MVP.

The team brief calls for a small, explainable module, GitHub code and README, reproducible environment, an example or notebook, and meaningful tests and commits by all three members. Verify the official schedule and individual examination requirements with the course materials before submission.

## Historical Phase 0 boundary

Phase 0 established responsibilities, draft contracts, evidence and repository conventions. Processing algorithms, real-data runs and the notebook were subsequently integrated through PR #7. Current final-delivery checks are tracked in [submission readiness](SUBMISSION_READINESS.md).
