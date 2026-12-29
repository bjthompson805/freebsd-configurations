import shutil
from pathlib import Path

from customizations import util
from customizations.base import Customization, Detection, Status

CLAUDE_DIR = Path.home() / ".claude"
CLAUDE_MD = CLAUDE_DIR / "CLAUDE.md"

# The section's heading doubles as the marker that it's already there.
HEADING = "Change files with the Edit tool"
BODY = """
Make every change to an existing file with the Edit tool, and create new
files with the Write tool. Don't change files from the shell: no
`python3 - <<EOF` string replacement, no `sed -i`, no `cat >>`/heredoc
appends, no `perl -pi`. This covers code, scripts, configs, docs and memory
files, in this repository and in any other (kernel trees, dotfiles,
scratchpad clones).

Why: the user asked for this more than once. Edit shows each change in the
session, so they can follow and review it; a shell script hides the change.

The shell is still fine for reading, searching, building, testing, git, and
for files a tool generates (builds, `cargo`, `config`, and so on)."""


class ClaudeMd(Customization):
    id = "claude-md-edit-tool"
    title = "Tell Claude Code to change files with its Edit tool"

    def detect(self) -> Detection:
        if shutil.which("claude") is None and not CLAUDE_DIR.exists():
            return Detection(
                Status.NOT_APPLICABLE,
                "Claude Code doesn't appear to be installed (no `claude` on PATH and no ~/.claude directory)",
            )
        if not CLAUDE_MD.exists():
            return Detection(Status.APPLICABLE, f"{CLAUDE_MD} doesn't exist")
        if HEADING in CLAUDE_MD.read_text():
            return Detection(Status.ALREADY_APPLIED, f"{CLAUDE_MD} already has this instruction")
        return Detection(Status.APPLICABLE, f"{CLAUDE_MD} doesn't have this instruction")

    def explain(self, detection: Detection) -> str:
        if CLAUDE_MD.exists():
            action = (
                f"This adds a section to the end of {CLAUDE_MD}, after "
                "backing it up next to the original. Everything already "
                "there stays:"
            )
        else:
            action = f"This creates {CLAUDE_MD} with:"
        return (
            f"It appears {detection.reason}. Claude Code reads that file at "
            "the start of every session, in every project.\n\n"
            "Claude sometimes changes files with shell commands (sed, "
            "heredocs, small scripts), which hides what changed. Its Edit "
            "tool shows each change in the session, so you can follow and "
            f"review it. {action}\n\n"
            f"{util.indent(f'## {HEADING}')}\n"
            f"{util.indent(BODY)}"
        )

    def apply(self) -> str:
        util.append_block(CLAUDE_MD, BODY, HEADING, comment="##")
        return f"Added the instruction to {CLAUDE_MD}. New Claude Code sessions pick it up."


CUSTOMIZATION = ClaudeMd()
