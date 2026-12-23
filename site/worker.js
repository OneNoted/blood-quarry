import { loadQuarry } from "./quarry.js"

const SHOWN_ROWS = 300
const loading = loadQuarry(fetch("quarry.wasm"))
let tables = []
let answers = []

const isNumber = (value) => typeof value === "number" || value?.digits !== undefined
const textOf = (value) => String(value?.digits ?? value)
const nameOf = (table) => `"${table.name.replaceAll('"', '""')}"`

const jobs = {
  files(_run, list) {
    tables = list
  },

  describe(run, table) {
    const sql = `select * from ${nameOf(table)} limit 1; select count(*) from ${nameOf(table)}`
    const { results, error } = run({ sql, tables: [table], exact: true })
    if (error) return { problem: error.message }
    const [sample, count] = results
    const columns = sample.columns.map((name, i) => {
      const value = sample.rows[0]?.[i] ?? null
      return { name, sample: value === null ? "" : textOf(value), number: isNumber(value) }
    })
    return { columns, rows: count.rows[0][0] }
  },

  query(run, sql) {
    const start = performance.now()
    const { results, error } = run({ sql, tables, exact: true })
    const took = performance.now() - start
    if (error) return { took, error }
    answers = results
    return { took, results: results.map(preview) }
  },

  save(_run, index) {
    const { columns, rows } = answers[index]
    const lines = [columns.map((name) => cell(name, false)), ...rows.map((row) => row.map((value) => cell(value, true)))]
    return new Blob([lines.map((line) => line.join(",")).join("\n"), "\n"], { type: "text/csv" })
  },
}

function preview({ columns, rows }) {
  const shown = rows.slice(0, SHOWN_ROWS)
  return {
    total: rows.length,
    columns: columns.map((name, i) => ({ name, number: shown.some((row) => isNumber(row[i])) && shown.every((row) => row[i] === null || isNumber(row[i])) })),
    rows: shown.map((row) => row.map((value) => (value === null ? null : { text: textOf(value), number: isNumber(value) }))),
  }
}

function cell(value, typed) {
  if (value === null) return ""
  if (isNumber(value)) return textOf(value)
  const ambiguous = typed && (value === "" || /^-?[\d.]+$/.test(value))
  return ambiguous || /[",;\t\r\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value
}

onmessage = async ({ data: { id, job, value } }) => {
  try {
    postMessage({ id, value: jobs[job](await loading, value) })
  } catch (failure) {
    postMessage({ id, failure: failure.message })
  }
}
