#!/usr/bin/env bash
# 使い方: behavior.sh <fav のバイナリ> <出力の接頭辞>
# deploy・publish・watch の 5 通りを実行し、標準出力・標準エラー・終了コードを残す（deploy の時刻の 14 桁は伏せる）
set -u
bin="$1"; out="$2"; base="$(dirname "$out")/work-$(basename "$out")"
rm -rf "$base"; mkdir -p "$base/proj/runes/mylib" "$base/empty"
printf '[rune]\nname = "mylib"\nversion = "1.0.0"\ndescription = "test lib"\n' > "$base/proj/fav.toml"
printf '// mylib\n' > "$base/proj/runes/mylib/mylib.fav"
run() { name="$1"; dir="$2"; shift 2
  (cd "$base/$dir" && "$bin" "$@" > "$out-$name.stdout" 2> "$out-$name.stderr"; echo "$?" > "$out-$name.code")
  sed -i -E 's/[0-9]{14}/<TS>/g' "$out-$name.stdout" "$out-$name.stderr"; }
run deploy-proj proj deploy --dry-run
run deploy-empty empty deploy --dry-run
run publish-proj proj publish --dry-run
run publish-empty empty publish --dry-run
run watch-empty empty watch
