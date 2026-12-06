# SPDX-FileCopyrightText: 2026 Sebastien Rousseau <sebastian.rousseau@gmail.com>
# SPDX-License-Identifier: Apache-2.0 OR MIT
#
# ClusterFuzzLite's build image for Python (AGENTS.md 6.1): it brings
# Atheris and PyInstaller. Pinned by digest so the tag cannot change what
# builds; Dependabot (docker, /.clusterfuzzlite) moves it.
FROM gcr.io/oss-fuzz-base/base-builder-python:v1@sha256:0a99205a0f4be030a6fe64ac4f698156cd34a61f763acb195f9f410dfe254cff
COPY . $SRC/reconcile-mcp
WORKDIR $SRC/reconcile-mcp
COPY .clusterfuzzlite/build.sh $SRC/
