"""Orphaned Saves — entry writer for The Hundred-Play Pitch Jam.

Writes the four-line game pitch to ``<output-dir>/entry.txt``.

Usage:
    python3 main.py [output-dir]        # default: /output

The pitch is exactly four lines (Name, Hook, Core loop, Why replay),
574 characters and 106 words — inside the bounty caps of 800 characters
and 120 words. The write is deterministic: the same bytes every run.

Safety notes (grader runs as a different user, output dir is a mount):
- the output directory itself is never removed, only its contents;
- a stale file or subdirectory that cannot be removed is skipped
  (best effort) instead of aborting the run;
- the entry is staged in a temporary file inside the output directory
  and atomically renamed, then set to mode 0644 so the grader can read it.
"""

import os
import sys
import tempfile

CHAR_CAP = 800
WORD_CAP = 120
LINE_COUNT = 4
READABLE_MODE = 0o644


class PitchText:
    """The four-line pitch, with the bounty gates as methods."""

    LINES = (
        "Orphaned Saves",
        "Every run hands you a stranger's abandoned save file \u2014 a "
        "half-built farm, a doomed colony, a bankrupt shop \u2014 and thirty "
        "in-game days to rescue it before it is deleted for good.",
        "In your first thirty seconds you walk the wreck, read the last "
        "owner's final note, and pick one rescue \u2014 plug the leak, sell "
        "the junk, win back the one loyal customer \u2014 then act while the "
        "countdown ticks.",
        "No two saves are ever alike, each one seeded from a different "
        "abandoned-run archetype, and the world you save \u2014 or fail "
        "\u2014 becomes the starting mess of another player's next run.",
    )

    def __init__(self):
        self.text = "\n".join(self.LINES)

    def __len__(self):
        return len(self.text)

    def word_count(self):
        return len(self.text.split())

    def assert_not_blank(self):
        if not self.text.strip():
            raise GateError("entry text is blank")

    def assert_within_cap(self):
        if len(self) > CHAR_CAP:
            raise GateError(
                "entry text is %d characters, over the %d cap"
                % (len(self), CHAR_CAP)
            )
        if self.word_count() > WORD_CAP:
            raise GateError("entry text is over the %d-word cap" % WORD_CAP)

    def assert_four_lines(self):
        if len(self.text.split("\n")) != LINE_COUNT:
            raise GateError("entry text must be exactly four lines")

    def assert_no_control_chars(self):
        for char in self.text:
            if ord(char) < 0x20 and char not in ("\n", "\t"):
                raise GateError("entry text holds a control character")

    def validate(self):
        self.assert_not_blank()
        self.assert_within_cap()
        self.assert_four_lines()
        self.assert_no_control_chars()


class GateError(ValueError):
    """A bounty gate refused the entry text."""


class EntryPublisher:
    """Publishes a PitchText into an output directory, safely."""

    def __init__(self, directory):
        self.directory = directory
        self.target = os.path.join(directory, "entry.txt")

    def _clear_entry(self, path):
        if os.path.isdir(path) and not os.path.islink(path):
            self._clear_tree(path)
            os.rmdir(path)
        else:
            os.unlink(path)

    def _clear_tree(self, directory):
        """Remove a directory's contents, best effort; never the dir."""
        for name in os.listdir(directory):
            try:
                self._clear_entry(os.path.join(directory, name))
            except OSError:
                # Stale entries owned by someone else must not kill the
                # run; entry.txt is written (or overwritten) below anyway.
                continue

    def prepare(self):
        os.makedirs(self.directory, exist_ok=True)
        self._clear_tree(self.directory)

    def publish(self, pitch):
        pitch.validate()
        self.prepare()
        handle, staging = tempfile.mkstemp(
            dir=self.directory, prefix=".entry-", suffix=".tmp"
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="") as out:
                out.write(pitch.text)
            os.chmod(staging, READABLE_MODE)
            os.replace(staging, self.target)
        except BaseException:
            try:
                os.unlink(staging)
            except OSError:
                pass
            raise
        os.chmod(self.target, READABLE_MODE)
        return self.target


def run(argv):
    output_dir = argv[1] if len(argv) > 1 else "/output"
    pitch = PitchText()
    target = EntryPublisher(output_dir).publish(pitch)
    print(
        "wrote %s (%d characters, %d words)"
        % (target, len(pitch), pitch.word_count())
    )
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv))
