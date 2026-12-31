<!-- SPDX-FileCopyrightText: 2026 Sebastien Rousseau <sebastienrousseau@users.noreply.github.com> -->
<!-- SPDX-License-Identifier: Apache-2.0 OR MIT -->

# Development

Developer entry point for `reconcile-mcp`.

## Setup

```console
git clone https://github.com/sebastienrousseau/reconcile-mcp.git
cd reconcile-mcp
python3 -m venv .venv
source .venv/bin/activate
make dev
```

## Running Verification Gates

```console
make check
```

This runs:
1. `make lint`: `ruff` and `black --check`.
2. `make type-check`: `mypy` strict mode.
3. `make test`: `pytest` with 100% line and branch coverage requirement,
   including the fuzz corpus replay (see Fuzzing below).
4. `make verify-versions`: proves `pyproject.toml`, `glama.json`, `server.json`, `CITATION.cff`, and `CHANGELOG.md` agree.

## Fuzzing

`fuzz/fuzz_tools.py` is an [Atheris](https://github.com/google/atheris)
target for the MCP tool arguments, the input this server takes from
clients it does not control. Each input is one JSON tool call; its
arguments are checked against the tool's signature as the MCP layer does,
then passed to `reconcile`, `explain_match`, `normalize_pain001`,
`normalize_camt053`, `reconcile_many_to_many`, `match_amounts_with_fx_drift`,
`match_names_probabilistic`, the sandbox tools, the prompt and the
scenario resource. A tool must answer with a JSON-serialisable dict or an
`{"error": ...}` payload; any exception is a crash.

- **On pull requests**, ClusterFuzzLite (`.github/workflows/cflite-pr.yml`)
  builds the target from `.clusterfuzzlite/` and fuzzes it for five
  minutes. Inputs are capped at 4 KiB: `reconcile` grows steeply with the
  record count (see `CONTRIBUTING.md`), so a larger input only finds a
  timeout.
- **In `make check`**, `tests/test_fuzz_corpus.py` replays every file in
  `fuzz/corpus/fuzz_tools/` through the same target, so a regression fails
  without Atheris installed. The `crash-*` files are inputs that once
  crashed a tool; keep each one there when fixing what it found.
- **Locally** (Linux x86_64; Atheris has no macOS wheels):

  ```console
  pip install atheris
  python fuzz/fuzz_tools.py -max_total_time=60 -max_len=4096 \
      work-corpus/ fuzz/corpus/fuzz_tools/
  ```

## Guidelines

- All commits follow Conventional Commits format (`feat:`, `fix:`, `docs:`, etc.) and signoffs.
- Releases increment strictly by 0.0.1 on `feat/v<next-version>`.
- Dual licensing is maintained under Apache-2.0 OR MIT.
