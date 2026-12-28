"""The two tmux servers behind deckrail.

`<socket>-ui` holds the layout (sidebar + main pane). `<socket>-s` owns the
sessions. They are separate so the layout can be restarted without touching
any running session.
"""
import os
import re
import shutil
import subprocess
import sys

SOCKET = os.environ.get("DECKRAIL_SOCKET", "deckrail")
MIN_VERSION = (3, 4)
HERE = os.path.dirname(os.path.abspath(__file__))


def run(*cmd):
    # The limit only guards against a hang. A busy machine can need several
    # seconds just to start tmux, and giving up then would break the launch.
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 1, "", "%s did not answer" % cmd[0])
    except OSError as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


def clean_env():
    return {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}


def command(layer):
    """The tmux command line for a layer: "ui" or "s" (sessions)."""
    conf = {"ui": "ui.conf", "s": "sessions.conf"}[layer]
    return ["tmux", "-u", "-L", "%s-%s" % (SOCKET, layer),
            "-f", os.path.join(HERE, "common.conf"), "-f", os.path.join(HERE, conf)]


def sessions(*args):
    return run(*command("s"), *args)


def ui(*args):
    return run(*command("ui"), *args)


def parse_version(text):
    m = re.search(r"(\d+)\.(\d+)", text)
    return (int(m[1]), int(m[2])) if m else None


def problem(require_version=False):
    """Why tmux can't be used, or None if it can. Doctor requires a known version."""
    need = "deckrail needs tmux %d.%d or newer" % MIN_VERSION
    if not shutil.which("tmux"):
        hint = "brew install tmux" if sys.platform == "darwin" else "install it with your package manager"
        return "%s (%s)." % (need, hint)
    result = run("tmux", "-V")
    text = result.stdout.strip()
    version = parse_version(text)
    if require_version and (result.returncode or version is None):
        return "%s, but could not determine the installed version." % need
    if version and version < MIN_VERSION:
        return "%s, but this is %s." % (need, text)
    return None


def copy_command():
    """The system clipboard command, or "" to rely on the terminal (OSC 52)."""
    if shutil.which("pbcopy"):
        return "pbcopy"
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
        return "wl-copy"
    if os.environ.get("DISPLAY") and shutil.which("xclip"):
        return "xclip -selection clipboard -in"
    return ""
