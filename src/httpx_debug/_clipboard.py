from __future__ import annotations

import base64
import shutil
import subprocess
import sys
from typing import BinaryIO, Union

import httpx

from httpx_debug._curl import to_curl

_TOOLS = (
    ["pbcopy"],
    ["wl-copy"],
    ["xclip", "-selection", "clipboard"],
    ["xsel", "--clipboard", "--input"],
    ["clip"],
)


def copy(request_or_text: Union[httpx.Request, str], *, redact: bool = True) -> bool:
    """Copy a request (as a curl command) or plain text to the clipboard.

    Returns True on success; never raises.
    """
    if isinstance(request_or_text, str):
        text = request_or_text
    else:
        text = to_curl(request_or_text, redact=redact)
    return copy_text(text)


def copy_text(text: str) -> bool:
    return _native_copy(text) or _osc52_copy(text)


def _native_copy(text: str) -> bool:
    for cmd in _TOOLS:
        if not shutil.which(cmd[0]):
            continue
        try:
            result = subprocess.run(
                cmd,
                input=text.encode("utf-8"),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except Exception:
            continue
        if result.returncode == 0:
            return True
    return False


def _osc52_copy(text: str) -> bool:
    # OSC 52 asks the terminal emulator to set the clipboard, so it reaches
    # the *local* clipboard even from an SSH session
    payload = base64.b64encode(text.encode("utf-8"))
    try:
        tty = _open_tty()
    except Exception:
        return False
    try:
        tty.write(b"\x1b]52;c;" + payload + b"\x07")
        tty.flush()
        return True
    except Exception:
        return False
    finally:
        try:
            tty.close()
        except Exception:
            pass


def _open_tty() -> BinaryIO:
    if sys.platform == "win32":
        raise OSError("OSC 52 fallback not supported on Windows")
    return open("/dev/tty", "wb")
