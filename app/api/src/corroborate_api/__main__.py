"""Production entry point: `python -m corroborate_api` or `uvicorn corroborate_api.asgi:app`."""

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "corroborate_api.asgi:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        proxy_headers=os.environ.get("CORROBORATE_TRUST_PROXY", "0") == "1",
        log_level="info",
    )


if __name__ == "__main__":
    main()
