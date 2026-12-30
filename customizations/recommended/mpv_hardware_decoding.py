import re
import shutil
from pathlib import Path

from customizations import util
from customizations.base import Customization, Detection, Status

MPV_CONF = Path.home() / ".config" / "mpv" / "mpv.conf"
VA_DRIVER_DIR = Path("/usr/local/lib/dri")
SETTING = "hwdec=auto"
MARKER = "freebsd-configurations: decode video in hardware when possible"

# "hwdec=x", "hwdec = x" or a bare "hwdec", with an optional leading "--"
HWDEC_RE = re.compile(r"^\s*(?:--)?hwdec\s*(?:=\s*([^#]*))?(?:#.*)?$")


def _split(text: str) -> tuple[list[str], list[str]]:
    """(the lines for every video, the profiles after them). A [profile]
    runs to the next one or the end of the file, so nothing may be added
    after the first."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.lstrip().startswith("["):
            return lines[:i], lines[i:]
    return lines, []


def _hwdec(text: str) -> str | None:
    """hwdec's value for every video, or None when it isn't set."""
    value = None
    for line in _split(text)[0]:
        m = HWDEC_RE.match(line)
        if m:  # the last one wins
            value = (m.group(1) or "yes").strip().strip("\"'")
    return value


class MpvHardwareDecoding(Customization):
    id = "mpv-hardware-decoding"
    title = "Let mpv decode video in hardware"

    def detect(self) -> Detection:
        if shutil.which("mpv") is None:
            return Detection(Status.NOT_APPLICABLE, "mpv is not installed")
        if not any(VA_DRIVER_DIR.glob("*_drv_video.so")):
            return Detection(
                Status.NOT_APPLICABLE,
                "no VA-API driver is installed, which mpv needs for this "
                "(on Eclipse FreeBSD: pkg install libva-v4l2_request)",
            )
        value = _hwdec(MPV_CONF.read_text() if MPV_CONF.exists() else "")
        if value not in (None, "no"):
            return Detection(Status.ALREADY_APPLIED, f"hwdec is already set to {value}")
        reason = "hwdec is not set" if value is None else "hwdec is set to no"
        return Detection(Status.APPLICABLE, reason, value=value)

    def explain(self, detection: Detection) -> str:
        found = (
            "mpv has no hwdec setting, and its default is to decode every "
            "video on the CPU"
            if detection.value is None
            else "mpv is set to decode every video on the CPU (hwdec=no)"
        )
        return (
            f"It appears {found}, although a VA-API driver for hardware "
            f"decoding is installed. This writes to {MPV_CONF}:\n\n"
            f"{util.indent(SETTING)}\n\n"
            "mpv then uses the video decoder for the formats it supports, "
            "which takes less power, so a laptop's battery lasts longer. "
            "Videos it doesn't support still play on the CPU, as before.\n\n"
            "auto is the value mpv's manual recommends over naming a specific "
            "decoding method: mpv picks one that works. Ctrl+h switches "
            "hardware decoding off and on while a video plays."
        )

    def apply(self) -> str:
        text = MPV_CONF.read_text() if MPV_CONF.exists() else ""
        if MPV_CONF.exists():
            util.backup(MPV_CONF)
        top, profiles = _split(text)
        kept = [
            line for line in top
            if line.strip() != f"# {MARKER}" and not HWDEC_RE.match(line)
        ]
        while kept and not kept[-1].strip():
            kept.pop()
        lines = kept + ([""] if kept else []) + [f"# {MARKER}", SETTING]
        if profiles:
            lines += [""] + profiles
        MPV_CONF.parent.mkdir(parents=True, exist_ok=True)
        MPV_CONF.write_text("\n".join(lines) + "\n")
        return f"Set {SETTING} in {MPV_CONF}. It applies to the next video you open."


CUSTOMIZATION = MpvHardwareDecoding()
