import { quoteName } from "./tint.js"

const MONEY = /^-?([$€£¥]?) ?-?\d{1,3}(,?\d{3})*(\.\d+)?$/

const isKey = ({ name }) => /(^|[_ ])(id|nr|no|key|code|zip|year)$|Id$|ID$|^column\d+$/.test(name)

export function askAbout(tables) {
  const [table] = tables
  const from = quoteName(table.name)
  const amount = table.columns.map(readAmount).find((found) => found)
  const labels = table.columns.filter((column) => !column.number && column.sample !== "" && !isKey(column) && column.name !== amount?.name)
  const label = labels.find(({ sample }) => !/\d[-/.:]\d/.test(sample)) ?? labels[0]
  const questions = [{ title: `What is in ${table.name}?`, sql: `select *\nfrom ${from}\nlimit 100` }]
  if (label && amount) {
    questions.push({
      title: `What is the total ${amount.name} for each ${label.name}?`,
      sql: `select ${quoteName(label.name)}, sum(${amount.sql}) as total\nfrom ${from}\ngroup by ${quoteName(label.name)}\norder by total desc\nlimit 20`,
    })
  }
  if (label) {
    questions.push({
      title: `How many rows for each ${label.name}?`,
      sql: `select ${quoteName(label.name)}, count(*) as many\nfrom ${from}\ngroup by ${quoteName(label.name)}\norder by many desc\nlimit 20`,
    })
  }
  if (amount) {
    questions.push({
      title: `Where is ${amount.name} the highest?`,
      sql: `select *\nfrom ${from}\norder by ${amount.sql} desc\nlimit 10`,
    })
  }
  const match = findMatch(tables)
  if (match) {
    questions.splice(1, 0, {
      title: `How do ${table.name} and ${match.other.name} fit together?`,
      sql: `select *\nfrom ${from} a\njoin ${quoteName(match.other.name)} b on a.${quoteName(match.column)} = b.${quoteName(match.column)}\nlimit 100`,
    })
  }
  return questions
}

function readAmount(column) {
  if (isKey(column)) return
  const { name, sample, number } = column
  if (number) return { name, sql: quoteName(name) }
  const money = sample.match(MONEY)
  if (!money || (!money[1] && !sample.includes(","))) return
  const digits = [money[1], ","].filter(Boolean).reduce((sql, mark) => `replace(${sql}, '${mark}', '')`, quoteName(name))
  return { name, sql: `cast(${digits} as decimal)` }
}

function findMatch([table, ...others]) {
  for (const { name } of table.columns) {
    const other = others.find(({ columns }) => columns.some((column) => column.name.toLowerCase() === name.toLowerCase()))
    if (other) return { other, column: name }
  }
}
