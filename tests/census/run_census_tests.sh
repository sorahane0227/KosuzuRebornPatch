#!/usr/bin/env bash
# Run the standard-library master-text census tests against synthetic fixtures.
# Usage: tests/census/run_census_tests.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
python3 -I "$ROOT/tests/census/test_master_census.py"
