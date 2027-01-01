"""Start the hub.

Local: binds 127.0.0.1 on 8795 (real) or 8796 (test); data dir from UMT_DATA.
Hosted (Railway): set UMT_HOSTED=1; binds 0.0.0.0 on $PORT.
"""
import os
import sys

import uvicorn

from app.main import create_app

if os.environ.get("UMT_HOSTED") == "1":
    host, port = "0.0.0.0", int(os.environ.get("PORT", "8080"))
else:
    host, port = "127.0.0.1", int(os.environ.get("UMT_PORT", "8795"))
    if port not in (8795, 8796):
        sys.exit("UMT_PORT must be 8795 or 8796")
uvicorn.run(create_app(), host=host, port=port, log_level="warning", proxy_headers=False)
