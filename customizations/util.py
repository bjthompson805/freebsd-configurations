"""Small shared helpers for reading/writing config that customizations touch."""

from __future__ import annotations

import datetime
import json
import os
import pwd
import shutil
import subprocess
from pathlib import Path

FISH_DIR = Path.home() / ".config" / "fish"
KITTY_DIR = Path.home() / ".config" / "kitty"
KITTY_CONF = KITTY_DIR / "kitty.conf"


def indent(text: str, prefix: str = "  ") -> str:
    """Prefix every line of `text` (not just the first) for display in an explanation."""
    return "\n".join(prefix + line for line in text.splitlines())


def backup(path: Path) -> Path:
    """Copy `path` aside with a timestamp suffix before modifying it in place."""
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = path.with_name(f"{path.name}.bak.{stamp}")
    shutil.copy2(path, dest)
    return dest


def is_hyprland_active() -> bool:
    return shutil.which("hyprctl") is not None


def hyprctl_has_touchpad() -> bool:
    """Whether hyprctl reports a pointer device whose name looks like a touchpad."""
    if not is_hyprland_active():
        return False
    try:
        r = subprocess.run(
            ["hyprctl", "-j", "devices"],
            capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        return False
    if r.returncode != 0:
        return False
    try:
        data = json.loads(r.stdout)
    except ValueError:
        return False
    return any("touchpad" in m.get("name", "").lower() for m in data.get("mice", []))


def login_shell() -> str:
    """The name of the user's login shell, e.g. "zsh". Read from the password
    database rather than $SHELL, which stays stale after chsh until the next
    login."""
    return Path(pwd.getpwuid(os.getuid()).pw_shell).name


def fish_user_target() -> Path:
    """Where new fish config should be appended: user.fish when config.fish
    sources one (it then loads last, so its settings win), else config.fish.
    The file may not exist yet."""
    config_fish = FISH_DIR / "config.fish"
    if config_fish.exists() and "user.fish" in config_fish.read_text():
        return FISH_DIR / "user.fish"
    return config_fish


def kitty_conf_paths() -> list[Path]:
    """The kitty config files that exist, in the order kitty reads them.

    A user.conf counts when kitty.conf includes it, and is taken to be
    included at the end, so that its settings win.
    """
    if not KITTY_CONF.exists():
        return []
    paths = [KITTY_CONF]
    user_conf = KITTY_DIR / "user.conf"
    if "user.conf" in KITTY_CONF.read_text() and user_conf.exists():
        paths.append(user_conf)
    return paths


def kitty_effective_text() -> str:
    """Every kitty config file kitty reads, joined in load order, so the
    last match of a setting is its effective value."""
    return "\n".join(p.read_text() for p in kitty_conf_paths())


def kitty_user_target() -> Path | None:
    """Where kitty settings should be written, or None without kitty.

    That's user.conf when kitty.conf includes it, else kitty.conf itself.
    The file may not exist yet: kitty runs fine without a config, and
    eclipse-shell's installer doesn't write one.
    """
    if not KITTY_CONF.exists():
        return KITTY_CONF if shutil.which("kitty") is not None else None
    if "user.conf" in KITTY_CONF.read_text():
        return KITTY_DIR / "user.conf"
    return KITTY_CONF


def kitty_set(settings: dict[str, str], comment: str) -> Path:
    """Write `settings` to kitty_user_target() as one block under `# comment`.

    Earlier lines for the same keys in that file (and an earlier copy of
    the block's comment) are dropped first, so re-applying never stacks
    duplicates. Returns the file written.
    """
    target = kitty_user_target()
    text = target.read_text() if target.exists() else ""
    if target.exists():
        backup(target)
    kept = [
        line for line in text.splitlines()
        if line.strip() != f"# {comment}"
        and (line.split() or [""])[0] not in settings
    ]
    body = "\n".join(kept).rstrip("\n")
    block = "\n".join(f"{key} {value}" for key, value in settings.items())
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text((body + "\n\n" if body else "") + f"# {comment}\n{block}\n")
    return target


def append_block(path: Path, block: str, marker: str, comment: str = "#") -> None:
    """Append `block` to `path`, guarded by `marker` so re-runs are a no-op."""
    text = path.read_text() if path.exists() else ""
    if marker in text:
        return
    if path.exists():
        backup(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        if text and not text.endswith("\n"):
            f.write("\n")
        f.write(f"\n{comment} {marker}\n{block}\n")
