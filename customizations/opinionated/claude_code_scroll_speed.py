import re
import shutil
from pathlib import Path

from customizations import util
from customizations.base import Customization, Detection, Status

ENV_VAR = "CLAUDE_CODE_SCROLL_SPEED"
# Lines scrolled per wheel/touchpad tick inside claude's own virtual scroll.
# claude itself clamps whatever this is set to at 20.
SPEED = 12
# `export VAR=n` (sh, bash, zsh) or `set -gx VAR n` (fish)
SET_RE = re.compile(
    r"^\s*(?:export\s+" + ENV_VAR + r"=|set\s+(?:-\S+\s+)*" + ENV_VAR + r"\s+)(\S+)",
    re.MULTILINE,
)
MARKER = "freebsd-configurations: speed up scrolling inside the claude CLI"

# The startup file each POSIX-style shell reads when interactive (sh through
# $ENV, which FreeBSD's stock ~/.profile points at ~/.shrc).
POSIX_RC = {"zsh": ".zshrc", "bash": ".bashrc", "sh": ".shrc"}


def _target_and_line() -> tuple[Path, str] | None:
    """The login shell's startup file and the line that sets ENV_VAR in it,
    or None for a shell this doesn't know."""
    shell = util.login_shell()
    if shell == "fish":
        return util.fish_user_target(), f"set -gx {ENV_VAR} {SPEED}"
    if shell in POSIX_RC:
        return Path.home() / POSIX_RC[shell], f"export {ENV_VAR}={SPEED}"
    return None


class ClaudeCodeScrollSpeed(Customization):
    id = "claude-code-scroll-speed"
    title = "Speed up mouse-wheel/touchpad scrolling inside the claude CLI"

    def detect(self) -> Detection:
        if shutil.which("claude") is None:
            return Detection(Status.NOT_APPLICABLE, "claude is not installed")
        found = _target_and_line()
        if found is None:
            return Detection(
                Status.NOT_APPLICABLE,
                f"your login shell ({util.login_shell()}) isn't one of zsh, bash, sh or fish",
            )
        target, _line = found
        text = target.read_text() if target.exists() else ""

        matches = SET_RE.findall(text)
        if matches:
            return Detection(Status.ALREADY_APPLIED, f"{ENV_VAR} is already set to {matches[-1]} in {target}")
        return Detection(Status.APPLICABLE, f"{ENV_VAR} isn't set in {target}", value=found)

    def explain(self, detection: Detection) -> str:
        target, line = detection.value
        return (
            f"It appears {ENV_VAR} isn't set in {target}, your login shell's "
            "startup file.\n\n"
            "The claude CLI handles scrolling of the conversation itself, "
            "rather than leaving it to the terminal's scrollback, so the "
            "terminal's own scroll speed settings don't reach it. How many "
            "lines each wheel or touchpad tick moves is claude's decision, "
            "and its default can be as low as 1.\n\n"
            f"claude reads an override from the {ENV_VAR} environment "
            "variable (any positive number, capped at 20 by claude itself). "
            f"This adds to {target}:\n\n"
            f"{util.indent(line)}\n\n"
            "It only affects scrolling inside claude, in sessions started "
            "from a new shell."
        )

    def apply(self) -> str:
        target, line = _target_and_line()
        util.append_block(target, line, MARKER)
        return (
            f"Set {ENV_VAR} to {SPEED} in {target}. Open a new terminal and "
            "start a new claude session to pick it up."
        )


CUSTOMIZATION = ClaudeCodeScrollSpeed()
