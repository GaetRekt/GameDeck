"""Short-lived Steam-user process: create IPC listener, transfer fds, exit."""
import os
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, '') and str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from gamedeck.core.launch_mode_endpoint import ModeEndpoint
from gamedeck.core.launch_mode_endpoint_transfer import send_endpoint


def main():
    import argparse
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--channel', required=True, type=int)
    parser.add_argument('--runtime', required=True)
    args = parser.parse_args()
    endpoint = None
    with socket.socket(fileno=args.channel) as channel:
        try:
            endpoint = ModeEndpoint.create(args.runtime, os.geteuid(), os.getegid())
            send_endpoint(channel, endpoint)
        finally:
            if endpoint is not None:
                endpoint.close()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        # Parent reports a bounded typed status. No path/token traceback on stderr.
        raise SystemExit(1)
