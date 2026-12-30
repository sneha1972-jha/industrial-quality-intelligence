"""Talks to the separate inference service."""

import logging

import httpx2
from pydantic import ValidationError

from app.integrations.inference_contract import InferenceHealth, InferenceReply

logger = logging.getLogger(__name__)

HEALTH_TIMEOUT_SECONDS = 3


class InferenceError(Exception):
    """The service gave no usable result. The code is stored and explained by the frontend."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class InferenceClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self._client = httpx2.Client(
            base_url=base_url,
            timeout=httpx2.Timeout(timeout_seconds, connect=5),
            transport=transport,
            # Ignore proxy settings of the computer: images go directly to the local service.
            trust_env=False,
        )

    def close(self) -> None:
        self._client.close()

    def analyse(self, image: bytes, media_type: str) -> InferenceReply:
        """Send the unchanged original image and return a checked result."""
        try:
            response = self._client.post(
                "/v1/predictions", content=image, headers={"Content-Type": media_type}
            )
        except httpx2.ConnectTimeout as error:
            raise InferenceError("inference_unreachable") from error
        except httpx2.TimeoutException as error:
            raise InferenceError("inference_timeout") from error
        except httpx2.HTTPError as error:
            raise InferenceError("inference_unreachable") from error

        if response.status_code != 200:
            logger.error(
                "The inference service answered %d: %.500s", response.status_code, response.text
            )
            known = {503: "model_unavailable", 422: "image_refused", 413: "image_refused"}
            raise InferenceError(known.get(response.status_code, "inference_failed"))
        try:
            return InferenceReply.model_validate_json(response.content)
        except ValidationError as error:
            logger.error("The inference service sent an invalid result: %s", error)
            raise InferenceError("invalid_result") from error

    def health(self) -> InferenceHealth | None:
        """Return what the service reports, or None if it does not answer correctly."""
        try:
            response = self._client.get("/health", timeout=HEALTH_TIMEOUT_SECONDS)
            response.raise_for_status()
            return InferenceHealth.model_validate_json(response.content)
        except (httpx2.HTTPError, ValidationError) as error:
            logger.warning("The inference service is not available: %s", type(error).__name__)
            return None
