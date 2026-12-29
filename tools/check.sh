#!/bin/sh
# Runs every quick check and stops at the first failure. It changes no network.
set -eu
cd "$(dirname "$0")/.."

# Downloads the packages when this computer does not have them yet. That must not change package.lock.
blood pkg fetch
git diff --exit-code package.lock
blood check
blood lint
blood test
tools/check-errors.sh
blood build vas.main -o target/vas
python3 tools/make-docs.py target/vas --check
