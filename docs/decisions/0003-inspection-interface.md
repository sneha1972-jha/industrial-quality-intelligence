# 0003: Inspection interface

- Status: accepted
- Date: 2026-12-28

## Context

Phase 4 gives inspectors screens for the inspection backend from Phase 3.

## Decisions

| Decision | Reason |
| --- | --- |
| The interface before the AI model | Inspectors can record real images now, which the model needs later. |
| React Router 7 | Every page has its own address, so Back, reload and bookmarks work. Version 8 needs a newer Node.js than this project. |
| Filters and page in the web address | They survive a reload and can be shared. |
| No backend change for the dashboard | The inspection list already returns an exact `total` for every filter. |
| `XMLHttpRequest` for uploads only | `fetch` cannot report upload progress. |
| Check images in the browser and again in the backend | The browser check saves a useless upload. Only the backend decides. |
| Handwritten checks of API responses | They are short, so a validation library is not needed yet. |
| Prettier | Oxlint finds errors but does not check formatting. |

## Consequences

- The dashboard sends one small request per counted value, ten in total. The numbers can briefly
  differ if inspections are created at the same moment. Add one summary endpoint if this gets slow.
- The allowed values and image limits exist in both apps. Change them together: the backend in
  `inspection_types.py`, `request_checks.py` and `image_validation.py`, the frontend in
  `inspectionTypes.ts` and `checkImage.ts`. An unknown value shows an error instead of wrong data.
- A web server that hosts the built frontend must answer every unknown address with `index.html`.
- After a lost connection nobody knows whether an inspection was saved, so the form asks the user to
  check the list before submitting again.
