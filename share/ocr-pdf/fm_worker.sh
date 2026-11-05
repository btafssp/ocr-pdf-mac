#!/bin/bash
# Copyright (C) 2026 Brian T. Austin
# SPDX-License-Identifier: GPL-3.0-only
# One batch request. Input is UTF-8 on stdin; stdout is only the response.
# A real bash worker avoids zsh's unsupported export -f / xargs pattern.
set -euo pipefail
exec /usr/bin/fm respond --model system \
  --guardrails permissive-content-transformations --no-stream \
  --instructions "$1"
