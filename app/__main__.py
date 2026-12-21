import argparse
import os
from pathlib import Path

import uvicorn

from .server import app_for, configuration


def main():
    parser = argparse.ArgumentParser(description="Run the local workspace on loopback.")
    parser.add_argument("--db", type=Path, default=Path.home() / ".agently-local" / "workspace.sqlite")
    parser.add_argument("--port", type=int, default=4173)
    parser.add_argument("--user", default="local@example.invalid", help="Trusted local identity")
    parser.add_argument("--site-origin", action="append", default=[], help="Enable public, read-only URL import from this origin")
    parser.add_argument("--agent-origin", action="append", default=[],
                        help="Allow public Agent Cards and explicitly reviewed A2A text messages on this origin")
    parser.add_argument("--tool-url", action="append", default=[],
                        help="Allow one exact stateless, local, no-auth read-only MCP endpoint")
    parser.add_argument("--brain-folder", action="append", default=[], metavar="LABEL=PATH",
                        help="Offer one dedicated directory for private read-only Brain sync")
    parser.add_argument("--save-folder", action="append", default=[], metavar="LABEL",
                        help="Allow separately reviewed new files in a named Brain folder")
    args = parser.parse_args()
    models = [s.strip() for s in os.environ.get("AGENTLY_OLLAMA_MODELS", "").split(",")]
    os.umask(0o077)
    app = app_for(args.db, args.user, port=args.port, config=configuration(models, args.site_origin, args.agent_origin,
                                                           args.tool_url, args.brain_folder, args.save_folder))
    uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
