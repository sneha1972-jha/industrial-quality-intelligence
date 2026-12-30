"""Start the service with: python -m iqip_inference"""

import uvicorn

from iqip_inference.app import create_app
from iqip_inference.config import Settings


def main() -> None:
    settings = Settings()
    # Always this computer only, because the service has no login.
    uvicorn.run(create_app(settings), host="127.0.0.1", port=settings.port)


if __name__ == "__main__":
    main()
