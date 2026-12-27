# API guide

Start the backend and open http://localhost:8000/docs for the complete interactive documentation.

| Method and address | Purpose | Success |
| --- | --- | --- |
| `POST /api/v1/inspections` | Create an inspection with one image | 201 |
| `GET /api/v1/inspections` | List inspections, newest first | 200 |
| `GET /api/v1/inspections/{id}` | Read one inspection | 200 |
| `GET /api/v1/images/{id}/content` | Download the original image | 200 |
| `GET /health` | The application is running | 200 |
| `GET /health/ready` | The database answers | 200 |

Inspections cannot be edited or deleted. They stay `pending`, because no AI service exists yet.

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
curl.exe -F target=steel_surface -F imaging_method=visual -F stage=incoming -F "image=@C:\path\to\plate.png" http://localhost:8000/api/v1/inspections
```

20 MB means 20 x 1024 x 1024 bytes.

## List inspections

Optional filters: `target`, `imaging_method`, `stage`, `status` and `batch_reference` (exact match).
Pages: `limit` from 1 to 100, by default 20, and `offset`, by default 0.

```text
GET /api/v1/inspections?target=weld&stage=final&limit=20&offset=0
```

The response contains `items`, `total`, `limit` and `offset`.

## Errors

Every error has a readable `detail` and a stable `code`. Validation errors also list the fields.

```json
{ "detail": "Only JPEG and PNG images are supported", "code": "unsupported_image_type" }
```

| Status | Codes |
| --- | --- |
| 400 | `bad_request`, `host_not_allowed` |
| 403 | `origin_not_allowed` |
| 404 | `inspection_not_found`, `image_not_found`, `not_found` |
| 405 | `method_not_allowed` |
| 413 | `upload_too_large` |
| 415 | `unsupported_image_type` |
| 422 | `validation_error`, `invalid_image`, `animated_image`, `image_dimensions_not_allowed` |
| 500 | `internal_error`, `image_file_missing` |
| 503 | `database_unavailable`, `storage_unavailable` |
