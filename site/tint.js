const TOKEN = /(--[^\n]*)|('(?:[^']|'')*'?)|("(?:[^"]|"")*"?)|((?:\d[\d.]*|\.\d+)(?:[eE][+-]?\d+)?)|([A-Za-z_]\w*)|(\s+)|([\s\S])/g
const KINDS = ["comment", "text", "name", "number", "word", "space", "sign"]
const KEYWORDS = new Set(
  `add all alter and as asc avg begin between btree by case cast check coalesce column commit count create cross default
  delete dense_rank desc describe distinct drop else end except exists explain filter first from full group having if
  in index inner insert intersect into is join key lag last lead left like limit max min not null nullif nulls offset
  on or order outer over partition primary rank references release rename right rollback round row_number savepoint
  select set show sum table then to union unique update using values when where with`.split(/\s+/),
)

const plain = (text) => (text[0] === '"' ? text.slice(1, -1).replaceAll('""', '"') : text).toLowerCase()

export const quoteName = (name) =>
  /^[A-Za-z_]\w*$/.test(name) && !KEYWORDS.has(name.toLowerCase()) ? name : `"${name.replaceAll('"', '""')}"`

export function split(sql) {
  return [...sql.matchAll(TOKEN)].map((match) => {
    const kind = KINDS[match.slice(1).findIndex((group) => group !== undefined)]
    const keyword = kind === "word" && KEYWORDS.has(match[0].toLowerCase())
    return { at: match.index, text: match[0], kind: keyword ? "keyword" : kind }
  })
}

const isName = (token) => token?.kind === "word" || token?.kind === "name"

function findSources(tokens, tables) {
  const sources = new Map()
  tokens.forEach((token, i) => {
    if (token.kind !== "keyword" || !["from", "join"].includes(token.text.toLowerCase()) || !isName(tokens[i + 1])) return
    const table = tables.find(({ name }) => name.toLowerCase() === plain(tokens[i + 1].text))
    if (!table) return
    tokens[i + 1].tone = table.tone
    sources.set(table.name.toLowerCase(), table)
    const alias = tokens[i + 2]?.text.toLowerCase() === "as" ? tokens[i + 3] : tokens[i + 2]
    if (!isName(alias)) return
    alias.tone = table.tone
    sources.set(plain(alias.text), table)
  })
  return sources
}

export function tint(sql, tables) {
  const all = split(sql)
  const tokens = all.filter(({ kind }) => kind !== "space" && kind !== "comment")
  const sources = findSources(tokens, tables)
  const used = new Set(sources.values())
  tokens.forEach((token, i) => {
    if (!isName(token) || token.tone) return
    if (tokens[i + 1]?.text === ".") token.tone = sources.get(plain(token.text))?.tone
    else if (tokens[i - 1]?.text === ".") token.tone = tokens[i - 2]?.tone
    else {
      const owners = [...used].filter(({ columns }) => columns.some(({ name }) => name.toLowerCase() === plain(token.text)))
      if (owners.length === 1) token.tone = owners[0].tone
    }
  })
  return all
}
