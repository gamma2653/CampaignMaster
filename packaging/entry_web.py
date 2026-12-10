"""
Entry point for CampaignMaster Web executable.

This script is used by PyInstaller to create the Web-only executable.
It excludes all GUI-related dependencies (PySide6).
The React frontend is bundled with the executable.
"""

import argparse
import sys


def main():
    parser = argparse.ArgumentParser(description="CampaignMaster Web - Browser-based campaign management")
    parser.add_argument(
        "--debug",
        action="store_true",
        default=None,
        help="Enable debug mode with verbose logging (default: CM_debug_mode, else off)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=None,
        help="Host for the web server (default: CM_web_host, else 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port for the web server (default: CM_web_port, else 8000)",
    )
    args = parser.parse_args()

    from campaign_master.web import app as web_app
    from campaign_master.web.settings import resolve_server_options

    host, port, debug = resolve_server_options(args.host, args.port, args.debug, web_app.settings)
    print(f"Starting CampaignMaster Web on http://{host}:{port}")
    web_app.run_dev(host=host, port=port, debug=debug)
    sys.exit(0)


if __name__ == "__main__":
    main()
