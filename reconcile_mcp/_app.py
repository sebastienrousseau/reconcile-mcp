# Copyright (C) 2023-2026 Sebastien Rousseau.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
# implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The shared MCP server object and the annotations its tools carry.

Built here rather than in :mod:`reconcile_mcp.server` so the tool modules
can register on it without importing the server module back.
"""

from mcp.types import ToolAnnotations

from reconcile_mcp import __version__
from reconcile_mcp._mcp_compat import build_server

__all__ = ["_OPTIONS_DESC", "_PURE_READ", "_RECORD_DESC", "server"]

# The shim picks FastMCP (mcp 1.x) or MCPServer (mcp 2.x) and reports
# the package version in serverInfo either way.
server = build_server("reconcile", __version__)

# Every tool here is a pure, side-effect-free reader: it computes solely from
# its arguments (and the bundled sandbox fixtures). Nothing opens a
# caller-supplied path or reaches an external system, so all are marked
# ``readOnlyHint`` + ``idempotentHint``, never ``destructiveHint``, and
# closed-world (``openWorldHint=False``).
_PURE_READ = ToolAnnotations(  # type: ignore[call-arg]
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)

_RECORD_DESC = (
    "List of canonical records. Each is an object with 'id' (string) and "
    "'amount' (number) required, plus optional 'currency' (ISO 4217), 'date' "
    "(ISO-8601), 'counterparty' (name), 'reference' (remittance/end-to-end id)."
)
_OPTIONS_DESC = (
    "Optional tuning object: 'abs_tol'/'rel_tol' (amount tolerance), "
    "'date_window_days', 'high_threshold', 'review_threshold', "
    "'currency_strict', 'enable_one_to_many', 'max_combination'."
)
