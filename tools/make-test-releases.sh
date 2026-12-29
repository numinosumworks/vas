#!/bin/sh
# Makes the releases for tests/install.py, signed with a throwaway key: two that work, and three that
# are broken on purpose. From Nekyia, commit 3031ece.
#
# Use: tools/make-test-releases.sh FOLDER
set -eu
cd "$(dirname "$0")/.."
folder=$(realpath "$1")
work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
openssl genpkey -algorithm ed25519 -out "$work/key"
public=$(openssl pkey -in "$work/key" -pubout -outform DER | tail -c 32 | od -An -v -tx1 | tr -d ' \n')
line=$(openssl pkey -in "$work/key" -pubout | sed -n 2p)

# make NAME VERSION [FILE EXPRESSION]: a release of a copy of the source, changed with sed.
make() {
    copy="$work/$1"
    mkdir -p "$copy/tools" "$folder/$1"
    cp -r src install.sh package.blood package.lock "$copy/"
    cp tools/make-release.sh "$copy/tools/"
    sed -i "s|^const RELEASE_KEY: str = .*|const RELEASE_KEY: str = \"$public\"|" "$copy/src/release.blood"
    sed -i "s|^PUBLIC_KEY=.*|PUBLIC_KEY='$line'|" "$copy/install.sh"
    sed -i "s|^const VERSION: str = .*|const VERSION: str = \"$2\"|" "$copy/src/main.blood"
    if [ $# -gt 2 ]; then
        cp "$copy/src/$3" "$work/before"
        sed -i "$4" "$copy/src/$3"
        if cmp -s "$copy/src/$3" "$work/before"; then echo "the change for $1 does not fit any more" >&2; exit 1; fi
    fi
    (cd "$copy" && blood pkg fetch > /dev/null && tools/make-release.sh "$work/key" "$folder/$1")
    mv "$folder/$1"/*.release "$folder/$1.release"
    rmdir "$folder/$1"
    cp "$copy/install.sh" "$folder/install.sh"
}

make first 0.1.0
make second 0.2.0
# Destroys what it finds, and ends.
make ends 0.3.0 serve.blood 's|^fn serve() .*{$|&\n    std.sys.write_text("/var/lib/vas/accepted.json", "") ?? ()\n    if VERSION != "" { return }|'
# Runs, and never answers.
make silent 0.3.0 serve.blood 's|^fn serve_tools() .*{$|&\n    std.sys.Clock.sleep(std.time.millis(3600000))|'
# Answers, but looks for its name and the accepted machines in another place. Only this machine knows
# them. A version that loses the range hears it again from the other machine, and is healthy then.
make forgets 0.3.0 serve.blood 's|^const ACCEPTED: str = "/var/lib/vas/accepted.json"|const ACCEPTED: str = "/var/lib/vas/new.json"|'
