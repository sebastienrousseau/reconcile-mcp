#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Sebastien Rousseau <sebastienrousseau@users.noreply.github.com>
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Fail when a file holds a mail address other than a GitHub noreply one.

File headers and package metadata are public: they go to PyPI with every
release. A person is named there by the address that GitHub gives for this
purpose. The report names the file and the line, not the address, because
the log of a public CI run is public as well.

Run::

    python3 scripts/check_mail_addresses.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = "@users.noreply.github.com"
ADDRESS = re.compile(r"[\w.%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[a-z]{2,}")


def other_addresses(text: str) -> list[int]:
    """Give the number of every line that holds an address not allowed."""
    return [
        number
        for number, line in enumerate(text.splitlines(), 1)
        if any(not a.endswith(ALLOWED) for a in ADDRESS.findall(line))
    ]


def repository_files() -> list[Path]:
    """Every file that git tracks or would track, in the working tree."""
    listing = subprocess.run(
        ["git", "ls-files", "-z", "-co", "--exclude-standard"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    paths = (ROOT / name for name in listing.split("\0") if name)
    return sorted(path for path in paths if path.is_file())


def main() -> int:
    """Read every file; name each line with another address."""
    found = 0
    for path in repository_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for number in other_addresses(text):
            print(f"ERROR: {path.relative_to(ROOT).as_posix()}:{number}")
            found += 1
    if found:
        print(f"FAILED: {found} line(s) with a mail address, see {ALLOWED}")
        return 1
    print(f"OK: every mail address ends with {ALLOWED}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
