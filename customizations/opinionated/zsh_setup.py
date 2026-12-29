import curses
import os
import shutil
import subprocess
from pathlib import Path

from customizations import util
from customizations.base import Customization, Detection, Status

ZSHRC = Path.home() / ".zshrc"
ZSH = Path("/usr/local/bin/zsh")
AUTOSUGGESTIONS = Path("/usr/local/share/zsh-autosuggestions/zsh-autosuggestions.zsh")
PACKAGES = {"zsh": ZSH, "zsh-autosuggestions": AUTOSUGGESTIONS}

MARKER = "freebsd-configurations: zsh setup"
ZSHRC_BLOCK = r"""path=(~/.local/bin $path)
export EDITOR=vim
export PAGER=less
export CLAUDE_CODE_SCROLL_SPEED=12

alias ll='ls -l'

HISTFILE=~/.zsh_history
HISTSIZE=10000
SAVEHIST=10000

# Prompt: user@host folder (branch) [exit code] >
autoload -Uz vcs_info
precmd() { vcs_info }
zstyle ':vcs_info:*' enable git
zstyle ':vcs_info:git:*' formats ' (%b)'
zstyle ':vcs_info:git:*' actionformats ' (%b|%a)'
setopt prompt_subst
PROMPT='%F{green}%n%f@%m %F{blue}%~%f%F{magenta}${vcs_info_msg_0_}%f%(?.. %F{red}[%?]%f) %(?.%F{green}.%F{red})>%f '

bindkey -e
source /usr/local/share/zsh-autosuggestions/zsh-autosuggestions.zsh"""


def _missing_packages() -> list[str]:
    return [name for name, path in PACKAGES.items() if not path.exists()]


def _zshrc_is_set_up() -> bool:
    """Whether ~/.zshrc has this tool's block, or already loads the
    suggestions some other way. The block is a starting point, so one edited
    since still counts."""
    if not ZSHRC.exists():
        return False
    text = ZSHRC.read_text()
    return MARKER in text or any(
        "zsh-autosuggestions.zsh" in line and not line.lstrip().startswith("#")
        for line in text.splitlines()
    )


def _install_command(packages: list[str]) -> list[str]:
    command = ["pkg", "install", "-y", *packages]
    if os.geteuid() == 0:
        return command
    for tool in ("sudo", "doas"):
        if shutil.which(tool) is not None:
            return [tool, *command]
    raise RuntimeError(f"neither sudo nor doas found; as root, run: {' '.join(command)}")


class ZshSetup(Customization):
    id = "zsh-setup"
    title = "Set up zsh with fish-style suggestions"

    def detect(self) -> Detection:
        if shutil.which("pkg") is None:
            return Detection(Status.NOT_APPLICABLE, "pkg not found")
        missing = _missing_packages()
        write_zshrc = not _zshrc_is_set_up()
        if not missing and not write_zshrc:
            return Detection(Status.ALREADY_APPLIED, f"{ZSHRC} already loads zsh-autosuggestions")
        reasons = []
        if missing:
            reasons.append(f"not installed: {', '.join(missing)}")
        if write_zshrc:
            reasons.append(f"{ZSHRC} doesn't load zsh-autosuggestions")
        return Detection(Status.APPLICABLE, "; ".join(reasons), value=(missing, write_zshrc))

    def explain(self, detection: Detection) -> str:
        missing, write_zshrc = detection.value
        parts = [
            f"It appears zsh isn't fully set up ({detection.reason}). zsh runs "
            "nearly all bash syntax, including !!, !$ and !:N, and the "
            "zsh-autosuggestions plugin adds fish's grey suggestions from "
            "history: Ctrl+E accepts one."
        ]
        if missing:
            parts.append(
                f"This installs {' and '.join(missing)} with pkg, leaving "
                "this screen for a moment in case a password is needed."
            )
        if write_zshrc:
            if ZSHRC.exists():
                parts.append(
                    f"It adds this to the end of your existing {ZSHRC}, after "
                    "backing it up next to the original. Everything already "
                    "there stays, but where both set the same thing (the "
                    "prompt, EDITOR, the ll alias, history), these lines win:"
                )
            else:
                parts.append(f"It writes {ZSHRC}:")
            parts.append(util.indent(ZSHRC_BLOCK))
        parts.append(
            "Your login shell isn't changed. To do that afterwards, run "
            f"`chsh -s {ZSH}`, then log out and back in."
        )
        return "\n\n".join(parts)

    def apply(self) -> str:
        done = []
        missing = _missing_packages()
        if missing:
            command = _install_command(missing)
            # Give the terminal back while pkg runs, so its output and any
            # password prompt are visible; the next refresh restores the TUI.
            curses.endwin()
            print(f"\n$ {' '.join(command)}", flush=True)
            if subprocess.run(command, check=False).returncode != 0:
                raise RuntimeError(f"`{' '.join(command)}` failed")
            done.append(f"Installed {' and '.join(missing)}.")

        if not _zshrc_is_set_up():
            util.append_block(ZSHRC, ZSHRC_BLOCK, MARKER)
            done.append(f"Added the zsh setup to {ZSHRC}.")

        if util.login_shell() != "zsh":
            done.append(f"To make zsh your login shell, run `chsh -s {ZSH}`, then log out and back in.")
        return " ".join(done)


CUSTOMIZATION = ZshSetup()
