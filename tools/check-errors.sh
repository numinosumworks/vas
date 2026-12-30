#!/bin/sh
# Fails when the code uses an error code that docs/errors.md does not explain, or the other way round.
# From Nekyia, commit 3031ece.
set -eu
cd "$(dirname "$0")/.."
codes='[A-Z]{2,}(_[A-Z]+)+'
# The container program gives its settings in names such as CNI_COMMAND. They are no error codes.
used=$(find src -name '*.blood' ! -name '*_tests.blood' -exec grep -hoE "\"$codes\"" {} + | tr -d '"' | grep -v '^CNI_' | sort -u)
explained=$(grep -oE "\`$codes\`" docs/errors.md | tr -d '`' | sort -u)
[ -n "$used" ]
if [ "$used" != "$explained" ]; then
    echo "docs/errors.md and the code differ:" >&2
    printf '%s\n' "$used" "$explained" | sort | uniq -u >&2
    exit 1
fi
echo "ok: every error code is explained"
