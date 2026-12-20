#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
cc -DQW_SELFTEST -O2 -Wall -Wextra -Werror winmap.c mock_test.c -o mock-test
./mock-test
