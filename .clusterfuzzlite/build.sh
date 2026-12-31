#!/bin/bash
# SPDX-FileCopyrightText: 2026 Sebastien Rousseau <sebastienrousseau@users.noreply.github.com>
# SPDX-License-Identifier: Apache-2.0 OR MIT
#
# Builds every fuzz/fuzz_*.py Atheris target into a libFuzzer binary in
# $OUT for ClusterFuzzLite (AGENTS.md 6.1). Each target ships its
# committed corpus (fuzz/corpus/<target>/) as <target>_seed_corpus.zip
# and a <target>.options capping the input size: reconcile's cost grows
# steeply with the record count, so a large input only finds a timeout.
#
# Runtime dependencies come from the hash-pinned requirements/fuzz.txt;
# the package itself is put on PyInstaller's search path (--paths)
# instead of an unpinnable `pip install .`. numpy and scipy.optimize are
# imported with importlib by the many-to-many solver, which PyInstaller
# cannot see, so they are named as hidden imports.
set -euo pipefail
cd "${SRC:?}/reconcile-mcp"
: "${OUT:?}"

pip3 install --require-hashes -r requirements/fuzz.txt

built=0
for harness in fuzz/fuzz_*.py; do
  target="$(basename "$harness" .py)"
  compile_python_fuzzer "$harness" \
    --paths "$PWD" \
    --hidden-import numpy \
    --hidden-import scipy.optimize
  (cd "fuzz/corpus/${target}" && zip -q "${OUT}/${target}_seed_corpus.zip" ./*)
  printf '[libfuzzer]\nmax_len = 4096\n' > "${OUT}/${target}.options"
  built=$((built + 1))
done

# An empty target list would otherwise pass as a build.
if [[ $built -eq 0 ]]; then
  echo "error: no fuzz/fuzz_*.py targets found" >&2
  exit 1
fi
