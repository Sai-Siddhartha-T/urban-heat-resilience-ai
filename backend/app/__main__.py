"""Convenience entry point for running the Heatwise backend directly."""

from app.settings import env
import os

import uvicorn


def main() -> None:
    host = env("HOST", "127.0.0.1")
    port = int(env("PORT", "8000"))
    reload = env("UVICORN_RELOAD", "0") == "1"
    uvicorn.run("app.main:app", host=host, port=port, reload=reload)


if __name__ == "__main__":
    main()
