#!/bin/sh
# Builds the program for this processor and makes a signed release of it. From Nekyia, commit 3031ece.
#
# Use: tools/make-release.sh KEY_FILE FOLDER [--older]
#
# KEY_FILE is an Ed25519 key, made with: openssl genpkey -algorithm ed25519 -out KEY_FILE
# --older builds for processors that the normal release does not run on (BL5).
set -eu
cd "$(dirname "$0")/.."
key=$1
folder=$2
suffix=
if [ "${3:-}" = --older ]; then
    suffix=-older
    export BLOOD_CPU=generic
fi

# The program and install.sh must know exactly this key, or nobody could install the release.
public=$(openssl pkey -in "$key" -pubout -outform DER | tail -c 32 | od -An -v -tx1 | tr -d ' \n')
line=$(openssl pkey -in "$key" -pubout | sed -n 2p)
grep -q "^const RELEASE_KEY: str = \"$public\"\$" src/release.blood || { echo "src/release.blood has another key" >&2; exit 1; }
grep -q "^PUBLIC_KEY='$line'\$" install.sh || { echo "install.sh has another key" >&2; exit 1; }

version=$(sed -n 's/^const VERSION: str = "\(.*\)"$/\1/p' src/main.blood)
echo "$version" | grep -Eq '^(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2}$' || { echo "the version $version is not like 1.2.3, and nobody could install it" >&2; exit 1; }
case $(uname -m) in
    x86_64) processor=x86_64 ;;
    aarch64) processor=arm64 ;;
    *) echo "no release for $(uname -m)" >&2; exit 1 ;;
esac

work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
blood build vas.main -o "$work/vas"
{
    echo "vas release 1"
    echo "version $version"
    echo "processor $processor"
    echo "size $(wc -c < "$work/vas" | tr -d ' ')"
    echo "sha256 $(sha256sum "$work/vas" | cut -d ' ' -f 1)"
} > "$work/text"
openssl pkeyutl -sign -inkey "$key" -rawin -in "$work/text" -out "$work/signature"
file="$folder/vas-linux-$processor$suffix.release"
{
    cat "$work/text"
    echo "signature $(openssl base64 -A -in "$work/signature")"
    cat "$work/vas"
} > "$file"
echo "ok: $file, version $version"
