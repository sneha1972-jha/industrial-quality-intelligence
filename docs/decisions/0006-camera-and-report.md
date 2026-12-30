# 0006: Camera, inspection report and advisory guidance

- Status: accepted
- Date: 2026-12-30

## Context

Phase 7 lets inspectors take a photo in the browser, shows the evidence of every finding, and turns an
inspection into a printable report. The trained model is experimental, so nothing here may look like an
automatic decision about a part.

## Decisions

| Decision | Reason |
| --- | --- |
| A camera photo becomes a normal JPEG file and takes the way of an upload | The same checks, limits, storage and AI analysis apply. The backend needed no change. |
| JPEG quality 0.95 in the full size of the camera | PNG files of large photos could exceed 20 MB. Stronger compression would hide details. |
| Removing the live picture always switches the camera off | One place stops every track: after a capture, a cancellation, an upload, a page change or in the background. |
| Guidance is a versioned rule set in the frontend, `features/guidance/guidance.ts` | The texts are in one reviewable file, separate from the AI and from the screens. |
| Every result with findings starts with "Hold for qualified human review" | A detected class does not establish a nonconformance. |
| Guidance names no causes, severity levels, permitted sizes or standards | Nobody has validated such statements. A test checks the texts. |
| The report is a view of the inspection page, `?view=report` | It always shows the stored data, has its own address, and a review in progress is not lost. |
| Printing by the browser | It creates paper and PDF files without another dependency. |
| The report appears only when all its data is loaded | A report without its reviews would be misleading. |

## Consequences

- Reports are not stored. An old inspection opened later shows the current rule set. The report prints
  its version. Keep the PDF file if the exact document matters.
- The reference `IQIP-<inspection>-<analysis>-R<number of reviews>` changes with every new analysis and
  review. It contains shortened IDs, so the report also prints the complete inspection ID.
- The database does not record whether a file came from the camera or which guidance a reviewer saw.
- Browsers only offer the camera on https addresses and on localhost. The backend may only run on this
  computer until it is deployed with HTTPS (Phase 11), so a separate phone cannot use the camera yet.
- The model was trained on line-scan images. Its quality on camera photos is not known.
- Change `GUIDANCE_VERSION` with every change of the guidance. A quality engineer should review the texts
  before any real use.
