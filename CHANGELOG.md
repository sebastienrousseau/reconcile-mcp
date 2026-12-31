<!-- SPDX-License-Identifier: Apache-2.0 OR MIT -->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.0.10] - Unreleased

### Added

- The wheel and the source archive carry the manual page: `pip install` puts
  `reconcile-mcp(1)` into `share/man/man1` below the prefix. The section for
  0.0.9 said that poetry-core cannot do this. It can: `make wheel-man` stages
  the page in the data folder of the wheel format, and `pyproject.toml`
  includes it. `make wheel-check`, run in CI and before a release, fails when
  a wheel has no page.
- `make mail-addresses`, part of `make check` and of the tests: it fails on
  any mail address in the repository that is not a GitHub noreply one.

### Changed

- The `langchain` extra asks for `langchain-core >= 1.9.4` and installs from
  Python 3.11, which that release needs. On 3.10 it now installs nothing.
- `reconcile_mcp.engine`, `reconcile_mcp.server` and `reconcile_mcp._app` name
  what they export in `__all__`. The same names can be imported as before.

### Removed

- The `llamaindex` extra. `as_llamaindex_tools()` is unchanged and works with
  a LlamaIndex you install yourself (`pip install llama-index-core`).

### Fixed

- File headers and the package metadata name the author by the GitHub noreply
  address and no longer by a private one.

### Security

- No extra pulls orjson any more. Every release from 3.10.6 up to 3.13.0, the
  newest, is advised with no fix (GHSA-x24x-6cph-g679, critical;
  GHSA-8w9h-qcf8-jg86 and GHSA-gxwc-9pfr-x84p, high; GHSA-xx49-6mph-j9xm).
  It came with `langchain-core` by way of langsmith, which uses the fork
  meteorjson since 0.16.11.
- No extra pulls Pillow any more. Every release up to 13.0.0, the newest, is
  advised with no fix (GHSA-rr9w-vmjp-9cg9), and `llama-index-core` requires
  it. This package never used Pillow itself.

## [0.0.9] - 2026-12-05

### Added

- A manual page, `reconcile-mcp(1)`. `make man` builds it from the argument
  parser with `argparse-manpage`; what the parser cannot say (exit status,
  examples, where to report a bug) stands in `man/reconcile-mcp.include`.
  `make install-man` and `make uninstall-man` take `PREFIX` and `DESTDIR`.
  A test compares the page with `--help` both ways, and CI fails when the
  page is missing or `man` warns about it. The wheel does not carry the
  page: poetry-core cannot put files under `share/man`.

### Fixed

- `requirements/ci.in` can be compiled again: it asked for `black` 26.12,
  which needs Python 3.11, while the lock covers 3.10. The floor is 26.10.1.

### Security

- `docutils` 0.23.2 in the build tools, with a floor of 0.23.1: older
  releases have two advisories. `ruff` 0.17.8 and `mypy` 2.5.0.

### Added

- Fuzzing (AGENTS.md 6.1). `fuzz/fuzz_tools.py` is an Atheris target that
  sends JSON tool calls, checked against each tool's signature as the MCP
  layer does, to every tool, the prompt and the scenario resource.
  ClusterFuzzLite builds it from `.clusterfuzzlite/` (base image pinned by
  digest, moved by Dependabot) and runs it for five minutes on every pull
  request (`.github/workflows/cflite-pr.yml`). `make check` replays the
  committed corpus in `fuzz/corpus/fuzz_tools/`, so a regression fails
  without Atheris installed.

### Fixed

- Tools raised instead of returning an `{"error": ...}` payload on inputs
  the fuzzer found:
  - an amount or tolerance of `NaN`, `Infinity` or a magnitude that
    overflows Decimal (`9e999999`) raised `InvalidOperation` or `Overflow`
    out of `reconcile`, `explain_match` and `run_sandbox_scenario`. Such a
    value is now non-numeric, as is any magnitude of 10**18 or more (ISO
    20022 amounts have at most 18 digits);
  - an option of the wrong type (`{"date_window_days": {}}`, a
    `max_combination` of `1e999`) raised `TypeError` or `OverflowError`; it
    is now an error naming the option;
  - `match_amounts_with_fx_drift` raised on a NaN or infinite argument, on
    `amount_b` of zero (`DivisionByZero`), and on a converted amount wider
    than 28 digits (`InvalidOperation` from `quantize`). The first two are
    now errors; the third converts.
  - an amount whose exponent is past the Decimal context's limit
    (`1e1000000`) raised `Overflow` out of `explain_match` and `reconcile`
    before the 10**18 limit could refuse it; it is now non-numeric too.

### Changed

- `scripts/check_file_length.py` fails on any tracked `.py` file over 500
  lines, with no baseline and no exemption, vendored files included; it
  runs in `make check` and, through `tests/test_file_length.py`, in CI.
- The shared suite conformance file (678 lines) is split by theme into
  `tests/test_suite_conformance.py` (versioning, the coverage gate, the
  Python floor) and `tests/test_suite_conformance_tooling.py` (shipped
  files, toolchain, CI), each with its own canonical stamp. Every
  assertion is unchanged; `_dev_spec` is split into helpers to bring it
  under the complexity ceilings, and a new check fails if either file goes
  missing.
- `engine.py` (852 lines) and `server.py` (595) are split into cohesive
  modules under the 500-line file ceiling; both still re-export every name,
  so imports and behaviour are unchanged.
- CI installs every dependency from the hash-pinned `requirements/ci.txt`
  (OpenSSF Scorecard PinnedDependencies), and the release tooling floors
  moved up with Dependabot (`filelock`, `virtualenv`, `dulwich`, `certifi`,
  `cyclonedx-bom`, `tomli`, the GitHub Actions group).
- `glama.json` and the README badge row follow the MCP server standard.
- `tests/test_suite_conformance.py` and
  `tests/test_suite_conformance_tooling.py` take the current canonical
  copies from code-portfolio-compliance (`suite_conformance/`, rolled
  out with `tools/suite_rollout.py`): their docstrings and the
  self-check's failure message now say where to change them. No
  assertion changes. `CONTRIBUTING.md` now say the same, and no longer
  describe one file from one canonical set.
- Dependencies move up in the lockfiles: poetry 2.5.1 to 2.5.2,
  pip-licenses 5.5.5 to 6.0.1, cryptography 50.0.2 to 51.0.1 and
  rapidfuzz 3.14.6 to 3.14.7 in `requirements/build.txt` (ci.txt and
  fuzz.txt already locked them), with the cryptography floor in
  `ci.in` and `fuzz.in` raised to 51.0.0. The ClusterFuzzLite
  base-builder-python image digest moved to 1947f32.

## [0.0.8] - 2026-11-13

### Removed

- **Breaking:** the `crewai` extra. `crewai` pins `chromadb ~= 1.5.9`, and
  every `chromadb` release carries unfixed advisories (GHSA-36p7-vc44-83pf and
  GHSA-f4j7-r4q5-qw2c, critical; GHSA-xph7-9rjv-w5fr and
  GHSA-2wm9-hf6c-p5cr, high). Removing the extra also keeps
  `poetry install --only main` in the release SBOM job resolvable across
  Python 3.10 through 3.14 (#52, #64). `as_crewai_tools()` is unchanged and
  works with a `crewai` you install yourself (`pip install crewai`).

### Security

- The `llamaindex` extra installs from Python 3.11 only and pulls
  `pillow >= 13.0.0` (every earlier Pillow is advised, 5 critical); the fix
  needs Python 3.11, and on 3.10 it had resolved Pillow 12.3.0. The core
  package still supports 3.10, and on 3.10 that extra now installs nothing
  (#53).
- The release tooling (`requirements/build.{in,txt}`) floors
  `filelock >= 4.2.9` (GHSA-9vhv-jxww-xfm5, GHSA-567q-5qvw-pf92,
  GHSA-v4x8-3wr5-3wq8; it pinned 4.0.10), `certifi >= 2026.10.23`
  (PYSEC-2026-4320; it pinned 2026.7.22), `dulwich >= 1.2.21`, and
  `virtualenv >= 21.15.5` (GHSA-cx6f-vjhg-g3cc). `filelock` 4.2.1+ needs
  Python 3.11 and only 3.12 jobs install the tree, so `requirements/build.txt`
  is compiled for 3.12 universally with hashes, restoring universal pins such
  as `cachecontrol` and `backports-zstd` (#46, #47, #48, #52, #56, #58, #59,
  #63, #66, #67, #69).
- The release SBOM job points `cyclonedx-py environment` and `pip-licenses`
  at the Poetry venv (`poetry env info --executable`). Run through `poetry
  run`, they described their own interpreter, so the SBOM listed the SBOM
  tooling instead of the runtime set (#52).
- `mcp >= 1.30.0, != 2.0.*, != 2.1.*` (GHSA-84m7-p3x7-pcfv), so neither
  affected range can resolve (#52).

### Changed

- Added a stable `Test (all)` aggregate check job in CI so branch protection
  has one required check name across Python matrix updates (#54).
- `requirements/sbom.txt` updates `cyclonedx-bom` to 8.0.1 with universal
  hash-pinned compilation (#60, #61, #68, #70).
- Widened dev dependency bounds for `ruff` (`>=0.1,<0.18`) and `mypy`
  (`>=1.11,<3.0`) (#57, #62).
- CI and release workflows update `actions/checkout` to 7.0.1,
  `actions/setup-python` to 7.1.0, `actions/setup-node` to 7.1.0,
  `actions/attest-build-provenance` to 4.2.2, `pypa/gh-action-pypi-publish`
  to 1.14.3, `anchore/sbom-action` to 0.24.3, `actions/upload-artifact` to
  7.0.2, `ossf/scorecard-action` to 2.5.0, `github/codeql-action` to 4.39.3,
  and `sigstore/cosign-installer` to 4.1.3 (#43, #55, #65).

### Fixed

- Reworded cross-tool imperatives across all 10 MCP tool descriptions into
  declarative scope boundaries with a catalogue vocabulary regression test so
  each tool governs only itself and reaches `passmcp` `99.0625/100` (Grade
  `A`) conformance (#71).

## [0.0.7] - 2026-10-04

### Changed

- Standardize license section heading in README to License for Glama directory and registry matcher consistency.
- Update locked dependencies to resolve transitive vulnerabilities.

## [0.0.6] - 2026-10-03

### Added

- Agent framework adapters in `reconcile_mcp.framework_adapters` wrapping
  all 10 reconciliation gateway tools into native tool formats for
  LangChain (`as_langchain_tools`), CrewAI (`as_crewai_tools`), and
  LlamaIndex (`as_llamaindex_tools`) via optional lazy extras.
- Structured Tool Definition Quality Score (TDQS) descriptions across all 10
  MCP tools with explicit Purpose, When to use, When NOT to use,
  Behavioral transparency, and parameter constraints.
- `--transport streamable-http` and `--transport sse`, with `--host` and
  `--port`. Streamable HTTP serves both current protocol revisions
  (2026-07-28 stateless with `server/discover`, and 2025-11-25 with the
  `initialize` handshake) on one endpoint and streams responses as
  server-sent events; `sse` serves the older HTTP+SSE transport. stdio
  stays the default and is unchanged. `--version` prints the version.
  ADR 0001 records the decision.
- Governance and supply-chain files at suite parity: `AGENTS.md`, `Makefile`,
  `DEVELOPMENT.md`, `.editorconfig`, `.pre-commit-config.yaml`,
  `ARCHITECTURE.md`, `GOVERNANCE.md`, `ROADMAP.md`, `MAINTAINERS.md`,
  `RELEASING.md`, `SUPPORT.md`, `CODE_OF_CONDUCT.md`, `CITATION.cff`,
  `DCO.txt` and `docs/adr/`; OpenSSF Scorecard and DCO workflows;
  Dependabot; every action in every workflow pinned by commit SHA.
- Dual-licensing standard with full Apache-2.0 `LICENSE`, `LICENSE-APACHE`,
  `LICENSE-MIT`, and `LICENSES/` tree.

### Changed

- The server is built through a small compatibility shim so it runs on
  both supported majors of the `mcp` SDK: 2.x (`MCPServer`, the
  2026-07-28 stateless revision with `server/discover`) and 1.x
  (`FastMCP`). The dependency range is now `mcp>=1.2,<3`, so a fresh
  install gets 2.x and speaks the current protocol revision.

## [0.0.5] - 2026-08-29

Adds the scheduled release-consistency check this repository was
missing, and refreshes the shared conformance gate.

### Added

- `scripts/check_suite_consistency.py` and a scheduled **Release
  Consistency** workflow compare this tree against what is actually
  published on PyPI. A version bumped in the tree and never released
  breaks nothing — the tree is consistent, the tests pass, the changelog
  is written — and only the index disagrees. That has happened three
  times in this suite, each time stranding a security floor that reached
  nobody.
- The check distinguishes the two directions: a tree ahead of the index
  is the expected transient between merging a bump and pushing its tag,
  while a tree *behind* it means a release was cut from somewhere other
  than this branch.

### Changed

- Refreshed `tests/test_suite_conformance.py` to the current canonical
  copy. This repository was carrying a 24-invariant version; the
  twenty-fifth is the one that requires the check added above, so it had
  been conformant only against an older bar.

## [0.0.4] - 2026-08-29

Brings this repository onto the suite conformance gate. It had no
`CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `docs/` or `benches/`.

### Added

- **`benches/bench_reconcile.py`**, and it found something that changes how
  this server should be used.

  **On clean data, matching is quadratic** — exponent ~2.0, which is what a
  pairwise matcher should be. 200 records takes about 0.5 s.

  **On realistic data it collapses.** With three kinds of discrepancy at
  once — some entries missing from the bank side, some references rewritten,
  some amounts short by a fee — the measured exponent is about **4.4**:

  | Records | One discrepancy type | Three at once |
  |---:|---:|---:|
  | 100 | 123 ms | **540 ms** |
  | 200 | 497 ms | **68,988 ms** |

  Doubling 100 to 200 multiplied the time by **128**, and the slope is still
  rising — the signature of a combinatorial search rather than a polynomial
  one. "Three at once" is not a stress case; it is what a month-end ledger
  looks like.

  **`reconcile_many_to_many` stays usable**: about 396 ms at 200 mixed
  records against 69 s for one-to-one, a **174x** gap in favour of the more
  general algorithm. That points at something specific in the one-to-one
  path rather than at the task being hard.

  It needs the `ilp` extra (scipy). Measured without it the solver degrades
  and returns almost instantly, which is easy to mistake for speed — the
  first draft of this benchmark did exactly that.

  Nothing is changed to address it. That is a substantial algorithmic fix
  with its own risks and deserves its own release rather than being
  smuggled into one that adds a benchmark. It is now measured, documented,
  and run by CI.

- **`docs/index.md`**, including the practical consequence: keep one-to-one
  batches under about 100 records and split larger ledgers by account, date
  or counterparty.

- **`SECURITY.md`**, which records this as an **availability** risk rather
  than a performance note. A caller can make the server unresponsive with a
  few hundred ordinary records — no malformed payload required.

- **`CONTRIBUTING.md`**, naming the exponent as the open problem and asking
  that any fix keep `explain_match` honest.

- **`tests/test_suite_conformance.py`** — invariants shared across the
  suite, vendored from one canonical copy and checksummed by its own test.

### Changed

- CI lints, formats and runs `benches/` alongside everything else.

[0.0.8]: https://github.com/sebastienrousseau/reconcile-mcp/compare/v0.0.7...v0.0.8
[0.0.7]: https://github.com/sebastienrousseau/reconcile-mcp/releases/tag/v0.0.7
[0.0.6]: https://github.com/sebastienrousseau/reconcile-mcp/releases/tag/v0.0.6
[0.0.5]: https://github.com/sebastienrousseau/reconcile-mcp/releases/tag/v0.0.5
[0.0.4]: https://github.com/sebastienrousseau/reconcile-mcp/releases/tag/v0.0.4
