"""Start the hub. Binds 127.0.0.1 only. Port 8795 (real) or 8796 (test); data dir from UMT_DATA."""
import os
import sys

import uvicorn

from app.main import create_app

port = int(os.environ.get("UMT_PORT", "8795"))
if port not in (8795, 8796):
    sys.exit("UMT_PORT must be 8795 or 8796")
uvicorn.run(create_app(), host="127.0.0.1", port=port, log_level="warning")
