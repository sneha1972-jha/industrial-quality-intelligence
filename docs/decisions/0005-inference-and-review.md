# 0005: AI analysis and human review

- Status: accepted. The first trained model was connected on 2026-12-30.
- Date: 2026-12-29

## Context

Phase 6 connects the steel defect model of [decision 0004](0004-steel-defect-model.md) to the
application. The model is still being trained, so the software must be complete and testable without
it, and nobody may mistake a test result for a real one.

## Decisions

| Decision | Reason |
| --- | --- |
| Separate inference service that listens only on this computer | PyTorch stays out of the backend, and the service needs no database access. |
| Mock engine with its own kind, name and checksum | The complete workflow can be tested. The kind is saved with every result. |
| Never fall back to the mock | Missing weights must be an error, not an invented result. |
| A person starts each analysis | Uploads stay fast and also work without the AI service. |
| Background work in the backend process, one image at a time | Enough for one computer. PostgreSQL holds the state, so an interrupted analysis can be started again. A queue such as Celery would add another server. |
| Row lock plus a unique index for running analyses | Repeated and simultaneous requests cannot analyse twice. |
| New rows for new analyses and reviews | History and traceability. Nothing is overwritten. |
| The backend checks the output contract again | A wrong result is refused before it is saved. |
| Boxes in pixels of the upright image | Browsers and the model both apply the rotation of phone photos. |
| `review_status` separate from `status` | "Completed" describes the analysis. Only a person decides about the part. |

## Consequences

- Reviewer names are typed and not verified until login exists (Phase 8). *Solved by [decision 0007](0007-accounts-and-security.md).*
- After a crash of the backend, an analysis stays "Processing" until the timeout plus one minute has
  passed. Then the page offers **Start again**.
- On a two-core processor, one image took 23 to 104 seconds. The time limit is therefore 300 seconds.
- The result of a trained model cannot be replaced. Analysing old inspections with a newer model needs
  a new decision.
- Several backend processes would each analyse one image at a time.
