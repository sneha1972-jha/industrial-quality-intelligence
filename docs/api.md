# API guide

Everything except `POST /api/v1/auth/login`, `GET /health` and `GET /health/ready` needs a login.

Start the backend and open http://localhost:8000/docs for the complete interactive documentation.

| Method and address | Purpose | Success |
| --- | --- | --- |
| `POST /api/v1/auth/login` | Log in and receive the session cookie | 200 |
| `GET /api/v1/auth/me` | The own account with roles and permissions | 200 |
| `POST /api/v1/auth/password` | Replace the own password and end all other sessions | 200 |
| `POST /api/v1/auth/logout` | End the session | 204 |
| `POST /api/v1/inspections` | Create an inspection with one image | 201 |
| `GET /api/v1/inspections` | List inspections, newest first | 200 |
| `GET /api/v1/inspections/{id}` | Read one inspection | 200 |
| `GET /api/v1/images/{id}/content` | Download the original image | 200 |
| `POST /api/v1/inspections/{id}/analyses` | Start an AI analysis in the background | 202 |
| `GET /api/v1/inspections/{id}/analyses` | Progress and results, newest first | 200 |
| `POST /api/v1/inspections/{id}/reviews` | Add the decision of a person | 201 |
| `GET /api/v1/inspections/{id}/reviews` | Complete review history, newest first | 200 |
| `POST /api/v1/inspections/{id}/reports` | Create a report | 201 |
| `POST /api/v1/inspections/{id}/reports/exports` | Record that a report is exported | 201 |
| `GET /api/v1/users` | List accounts | 200 |
| `POST /api/v1/users` | Create an account with a temporary password | 201 |
| `PATCH /api/v1/users/{id}` | Change `full_name`, `roles` or `is_active` | 200 |
| `POST /api/v1/users/{id}/password-reset` | New temporary password | 200 |
| `POST /api/v1/users/{id}/session-revocation` | End all sessions of a person | 200 |
| `GET /api/v1/audit-events` | Read the audit log, newest first | 200 |
| `GET /health` | The application is running | 200 |
| `GET /health/ready` | The database answers | 200 |
| `GET /health/inference` | The inference service has a usable model, and which one | 200 |

Inspections, analyses and reviews cannot be edited or deleted. An inspection stays `pending` until
somebody starts an analysis.

## Log in

Send `{"username": "...", "password": "..."}` to `POST /api/v1/auth/login`. The answer sets the cookie
`iqip_session` (`__Host-iqip_session` in production), which every other request must send. Requests that
change something also need an `Origin` header with an allowed website. Browsers add it by themselves.

For the examples below, log in once with `curl.exe`. `login.json` contains your user name and password,
so keep it outside the repository and delete it and `cookies.txt` afterwards:

```powershell
curl.exe -c cookies.txt -H "Origin: http://localhost:5173" -H "Content-Type: application/json" -d "@login.json" http://localhost:8000/api/v1/auth/login
```

- [Decision 0007](decisions/0007-accounts-and-security.md#roles) shows which role may do what.
- With a temporary password, everything except changing it answers 403 `password_change_required`.
- Temporary passwords appear only in the answer that creates them.
- `GET /api/v1/users` has `limit` and `offset`. `GET /api/v1/audit-events` has the filters `action` and
  `username`, and `limit`. For older events, send `next_before` of the last answer as `before`.

## Create an inspection

Send a form (`multipart/form-data`):

| Field | Required | Values |
| --- | --- | --- |
| `target` | Yes | `steel_surface`, `weld`, `casting` |
| `imaging_method` | Yes | `visual`, `radiographic` |
| `stage` | Yes | `incoming`, `in_process`, `final` |
| `batch_reference` | No | Up to 100 characters |
| `image` | Yes | JPEG or PNG, at most 20 MB, from 32 x 32 pixels up to 25 megapixels, not animated |

```powershell
curl.exe -b cookies.txt -H "Origin: http://localhost:5173" -F target=steel_surface -F imaging_method=visual -F stage=incoming -F "image=@C:\path\to\plate.png" http://localhost:8000/api/v1/inspections
```

The answer contains `created_by`, the name of the person. It is `null` for inspections from before Phase 8.

Photos from the camera of the browser use this same request.

20 MB means 20 x 1024 x 1024 bytes.

## List inspections

Optional filters: `target`, `imaging_method`, `stage`, `status`, `review_status` and
`batch_reference` (exact match).
Pages: `limit` from 1 to 100, by default 20, and `offset`, by default 0.

```text
GET /api/v1/inspections?target=weld&stage=final&limit=20&offset=0
```

The response contains `items`, `total`, `limit` and `offset`.

## Analyse an image

Only inspections with the target `steel_surface` and the method `visual` are accepted, because the
model knows nothing else. The request needs no body and returns at once:

```powershell
curl.exe -b cookies.txt -H "Origin: http://localhost:5173" -X POST http://localhost:8000/api/v1/inspections/<id>/analyses
```

Then read `GET .../analyses` until the first item is no longer `running`. The response contains:

| Field | Meaning |
| --- | --- |
| `supported` | Whether the model can be used for this kind of inspection |
| `can_start` | Whether a new analysis would be accepted now |
| `items` | All analyses, newest first |

Each analysis has:

| Field | Meaning |
| --- | --- |
| `status` | `running`, `succeeded` or `failed` |
| `error_code` | Reason of a failure, see below |
| `model_kind` | `model` is a trained model. **`mock` and `smoke_test` are not real predictions.** |
| `model_name`, `model_version`, `model_sha256` | The exact model |
| `confidence_threshold` | Detections with a lower score were left out |
| `image_width`, `image_height` | Size of the **upright** image, which the boxes refer to |
| `detections` | Class, `confidence` and box (`x1`, `y1`, `x2`, `y2`) in pixels from the top left corner |

A `confidence` is a score, **not a probability**. An empty list **does not prove** that the steel is
free of defects.

Rules for starting again:

- One inspection has at most one running analysis. After the timeout plus one minute, a running
  analysis counts as interrupted and can be started again.
- A failed analysis can be started again.
- The result of a trained model is final.
- The result of a mock or smoke test can be replaced by sending
  `{"replaces_analysis_id": "<id of that analysis>"}`. The old result stays in the list.

| `error_code` | Meaning |
| --- | --- |
| `inference_unreachable`, `inference_timeout` | The service does not run or is too slow |
| `model_unavailable` | The service has no usable model |
| `inference_failed`, `image_refused` | The service could not analyse or read the image |
| `invalid_result` | The answer breaks the output contract and was not saved |
| `image_file_missing`, `image_file_changed` | The stored file is not the uploaded one |
| `interrupted`, `internal_error` | A restart or an unexpected problem |

## Review an inspection

```json
{
  "request_id": "6f1c1c1e-3d0f-4d0e-9a53-0f3f1f1b8f11",
  "analysis_id": "<newest analysis, or null if there is no result>",
  "decision": "needs_follow_up",
  "notes": "Optional text",
  "findings": [{ "detection_id": "<id>", "verdict": "confirmed" }]
}
```

- `decision` is `accepted`, `rejected` or `needs_follow_up`.
- `verdict` is `confirmed`, `rejected` or `flagged`. Every detection needs exactly one.
- `request_id` is a new random UUID per review. Repeating a request does not add a second review.
- The reviewer is always the logged-in person. A request with `reviewer` is refused. **This changed in
  Phase 8.**
- Answers contain `reviewer` (the name at that time) and `reviewer_username`. If the user name is `null`,
  the review is from before Phase 8 and its typed name is not verified.
- Without an AI result, for example for a weld, a person can still decide with `analysis_id: null`.

The newest decision becomes the `review_status` of the inspection. A new analysis sets it back to
`not_reviewed`. **The AI never changes it.**

## Create a report

`POST .../reports` needs no body. The answer contains `reference`, `created_at`, `created_by`, the
`inspection`, its `analyses` and its `reviews`. The reference changes with every analysis and review.
Reports are not stored, but the audit log records each one.

Before exporting, send `{"reference": "..."}` to `POST .../reports/exports`. It answers 409
`report_not_created` if this person has not created that report.

## Errors

Every error has a readable `detail` and a stable `code`. Validation errors also list the fields.

```json
{ "detail": "Only JPEG and PNG images are supported", "code": "unsupported_image_type" }
```

| Status | Codes |
| --- | --- |
| 400 | `bad_request`, `host_not_allowed` |
| 401 | `not_authenticated`, `invalid_credentials` |
| 403 | `permission_denied`, `password_change_required`, `temporary_password_expired`, `origin_not_allowed`, `origin_required` |
| 404 | `inspection_not_found`, `image_not_found`, `user_not_found`, `not_found` |
| 405 | `method_not_allowed` |
| 409 | `analysis_running`, `already_analysed`, `image_count_not_supported`, `review_outdated`, `request_id_used`, `account_changed`, `report_not_created`, `username_taken`, `last_administrator` |
| 413 | `upload_too_large` |
| 415 | `unsupported_image_type` |
| 422 | `validation_error`, `invalid_image`, `animated_image`, `image_dimensions_not_allowed`, `unsupported_inspection_type`, `incomplete_review`, `wrong_password`, `password_not_allowed` |
| 429 | `too_many_attempts`, with the header `Retry-After` in seconds |
| 500 | `internal_error`, `image_file_missing` |
| 503 | `database_unavailable`, `storage_unavailable`, `inference_unavailable`, `model_unavailable` |
