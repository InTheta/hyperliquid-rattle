#!/usr/bin/env bash
# Use a dedicated, bootstrapped checkout. Only write to the generated subpackage.
set -euo pipefail
src=$(realpath "$(dirname "$0")")
cd "${RATTLE_ROOT:?Set RATTLE_ROOT to a dedicated compiler checkout}/rattle"
test "$(git rev-parse HEAD)" = 3237c1496bb7566637d2bacf51c67d8c984d4e56
test -x build/rattle
if test -e hl_replay; then
    test -f hl_replay/.generated-by-hyperliquid-rattle || { echo "Refusing to overwrite hl_replay" >&2; exit 1; }
fi
mkdir -p hl_replay/{src,proofs,specs}
touch hl_replay/.generated-by-hyperliquid-rattle
cp "$src/book.rt" hl_replay/src/main.rt
for dir in proofs specs; do cp "$src/$dir/Lib.antt" "hl_replay/$dir/Lib.antt"; done
cat > hl_replay/BUILD.bazel <<'EOF'
load("//bazel:rules.bzl", "rattle_binary")
rattle_binary(name = "hl_replay", deps = ["//library/std"])
EOF
bazel --batch --output_user_root="${HL_BAZEL_ROOT:-$HOME/bazel}" build --jobs=8 --local_resources=memory=32000 --noshow_progress //hl_replay:hl_replay
b=bazel-bin/hl_replay/hl_replay
test -s "$b.theorem"
cmp "$b" "$b.verdict"
sha256sum "$b" "$b.theorem"
