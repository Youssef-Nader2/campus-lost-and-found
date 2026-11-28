"""Explicit local-only admin listener. Do not expose through a public proxy."""

import uvicorn

from app.main import create_admin_app


def main():
    uvicorn.run(create_admin_app(), host="127.0.0.1", port=8001, proxy_headers=False)


if __name__ == "__main__":
    main()
