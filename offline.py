"""Process-local guard, installed before any third-party imports."""

import os
import sys

_installed = False


def enable_offline() -> None:
    global _installed
    os.environ["HAYSTACK_TELEMETRY_ENABLED"] = "false"
    if _installed:
        return
    if any(name == "haystack" or name.startswith("haystack.") for name in sys.modules):
        raise RuntimeError("Offline guard must be enabled before importing Haystack")

    def deny_network(event, args):
        if event in {
            "socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg",
            "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr",
        }:
            raise PermissionError(f"Offline retrieval harness blocked {event}")

    sys.addaudithook(deny_network)
    _installed = True
