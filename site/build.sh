#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
root=$PWD
out=$root/build/site
rm -rf "$out"
mkdir -p "$out"

blood build -o build/quarry
blood build quarry.wasm --target wasm32-unknown-unknown --emit cdylib -o "$out/quarry.wasm"
chmod 644 "$out/quarry.wasm"
cp site/*.js site/style.css site/aleo.woff2 site/mark.svg site/touch.png site/card.png site/sitemap.xml wasm/quarry.js examples/yard/*.csv "$out"

parts=$(mktemp -d)
trap 'rm -rf "$parts"' EXIT
escape() { sed 's/&/\&amp;/g; s/</\&lt;/g'; }

for sql in examples/yard/*.sql; do
    escape < "$sql" > "$parts/$(basename "$sql" .sql)"
done

build/quarry -f csv "$(cat examples/yard/earners.sql)" examples/yard/orders.csv examples/yard/stones.csv | escape | awk -F, '
    { print NR == 1 ? "<thead><tr>" : (NR == 2 ? "<tbody>" : "") "<tr>" }
    { for (i = 1; i <= NF; i++) {
        kind = i > 2 ? " class=\"number\"" : ""
        print NR == 1 ? "<th scope=\"col\"" kind ">" $i "</th>" : "<td" kind ">" $i "</td>"
    } }
    { print NR == 1 ? "</tr></thead>" : "</tr>" }
    END { print "</tbody>" }' > "$parts/rows"

PATH=$root/build:$PATH
cp examples/yard/*.csv "$parts"
cd "$parts"
show() {
    printf '$ quarry %s\n' "$1"
    eval "quarry -f table $1" 2>&1 || :
}
{
    show "'select stone, sum(area) as sold
  from orders group by stone
  order by sold desc limit 3' orders.csv"
    echo
    show "'select sum(aera) from orders' orders.csv"
    echo
    show "import yard.qdb orders orders.csv"
    echo
    show "db yard.qdb '
  create index by_buyer on orders(buyer)'"
    show "db yard.qdb \"
  explain select sum(area) from orders
  where buyer = 'Harbour Hotel'\""
} | escape > session
cd "$root"

set -- -e "s/{{size}}/$((($(wc -c < "$out/quarry.wasm") + 5000) / 10000 * 10))/"
for part in "$parts"/*; do
    name=$(basename "$part")
    set -- "$@" -e "/^{{$name}}\$/{" -e "r $part" -e d -e "}"
done
sed "$@" site/index.html > "$out/index.html"
if grep '{{' "$out/index.html"; then exit 1; fi
