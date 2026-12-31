# SPDX-FileCopyrightText: 2026 Sebastien Rousseau <sebastienrousseau@users.noreply.github.com>
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""No file publishes a private mail address.

CI runs pytest rather than ``make check``, so the gate runs here as well.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1] / "scripts" / "check_mail_addresses.py"
)


def _check():
    spec = importlib.util.spec_from_file_location("check_mail", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_no_file_holds_a_private_mail_address():
    result = subprocess.run(
        [sys.executable, str(SCRIPT)], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("line", "found"),
    [
        ("# Name <{}@{}>".format("someone", "mail.example"), [1]),
        ("a@users.noreply.github.com {}@{}".format("b", "x.example"), [1]),
        ("{}@{}".format("b", "users.noreply.github.com.example"), [1]),
        ("# Name <someone@users.noreply.github.com>", []),
        ("uses: actions/checkout@3d3c42e5 # v7", []),
        ("reconcile-mcp@0.0.10", []),
    ],
)
def test_only_noreply_addresses_pass_the_check(line, found):
    assert _check().other_addresses(line) == found
