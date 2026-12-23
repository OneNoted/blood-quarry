import { Engine } from "./engine.js"
import { readFile } from "./files.js"
import { askAbout } from "./questions.js"
import { tint } from "./tint.js"

const TONES = ["rosso", "verde", "azul", "ocra", "viola"]
const TYPING_PAUSE = 120
const SLOW = 700

const $ = (id) => document.getElementById(id)
const make = (tag, className, ...content) => {
  const node = document.createElement(tag)
  if (className) node.className = className
  node.append(...content)
  return node
}

const engine = new Engine()
const samples = [...document.querySelectorAll("#tables [data-csv]")]
const sampleQuestions = [...document.querySelectorAll("[data-question]")].map((node) => ({
  title: node.querySelector("h3").textContent,
  sql: node.querySelector("pre").textContent.trimEnd(),
}))

let tables = []
let ownTables = false
let questions = sampleQuestions
let draft = null
let asked = 0
let wrongAt = null
let running = false
let again = false
let startedAt = 0
let slowTimer
let typingTimer

function paint(into, sql, at = null) {
  const tokens = tint(sql, tables)
  const first = at === null ? -1 : tokens.findIndex(({ at: start, text }) => at < start + text.length)
  const last = tokens[first + 1]?.text === "." ? first + 2 : first
  const spans = tokens.map(({ text, kind, tone }, i) => {
    const wrong = first >= 0 && i >= first && i <= last
    return make("span", [kind, tone, wrong && "wrong"].filter(Boolean).join(" "), text)
  })
  into.replaceChildren(...spans, "\n")
}

function paintEditor() {
  const sql = $("sql").value
  const end = sql.trimEnd().length - 1
  paint($("ink"), sql, wrongAt === null ? null : Math.min(wrongAt, Math.max(end, 0)))
}

function ask(index) {
  const choices = draft ? [...questions, draft] : questions
  asked = index % choices.length
  $("question").textContent = choices[asked].title
  $("sql").value = choices[asked].sql
  wrongAt = null
  paintEditor()
  return run()
}

async function run() {
  clearTimeout(typingTimer)
  if (running) {
    again = true
    if (performance.now() - startedAt > SLOW) engine.restart()
    return
  }
  running = true
  do {
    again = false
    startedAt = performance.now()
    slowTimer = setTimeout(() => ($("busy").hidden = false), SLOW)
    const sql = $("sql").value
    try {
      const answer = await engine.query(sql)
      if (!again) show(sql, answer)
    } catch (failure) {
      if (failure.message !== "stopped") {
        engine.restart()
        complain(`The query could not finish: ${failure.message}`)
      } else if (!again) complain("Stopped. Change the query to run it again.")
    }
    clearTimeout(slowTimer)
    $("busy").hidden = true
  } while (again)
  running = false
}

function complain(text) {
  $("problem").textContent = text
  $("rows").classList.add("stale")
}

function show(sql, { took, results, error }) {
  if (error) {
    wrongAt = error.at === null ? null : new TextDecoder().decode(new TextEncoder().encode(sql).slice(0, error.at)).length
    paintEditor()
    const line = wrongAt === null ? "" : `Line ${sql.slice(0, wrongAt).split("\n").length}: `
    complain(line + error.message.replace("; the columns are ", ". The columns are ") + ".")
    return
  }
  if (wrongAt !== null) {
    wrongAt = null
    paintEditor()
  }
  $("problem").textContent = ""
  $("rows").classList.remove("stale")
  $("rows").replaceChildren(...(results.length ? results.map(block) : [make("p", "none", "The query ran and returned no table. Add a SELECT to see rows.")]))
  $("rows").scrollTop = 0
  $("save").hidden = results.length !== 1
  const size = results.length === 0 ? "Done" : results.length === 1 ? counted(results[0].total) : `${results.length} results`
  $("took").textContent = `${size} in ${took < 1 ? "under 1 ms" : `${Math.round(took)} ms`}`
}

const counted = (total) => `${total.toLocaleString("en")} ${total === 1 ? "row" : "rows"}`

const styleOf = ({ number, text }) => (number ? "number" : text.length > 36 || text.includes("\n") ? "long" : "")

function block({ total, columns, rows }, index, { length }) {
  const head = make("tr", "", ...columns.map(({ name, number }) => {
    const cell = make("th", number ? "number" : "", name)
    cell.scope = "col"
    return cell
  }))
  const body = rows.map((row) => make("tr", "", ...row.map((value, i) =>
    value === null ? make("td", `null ${columns[i].number ? "number" : ""}`, "null") : make("td", styleOf(value), value.text))))
  const shape = `${rows.length > 14 ? "dense" : ""} ${columns.length < 3 ? "narrow" : ""}`
  const table = make("table", shape, make("thead", "", head), make("tbody", "", ...body))
  const parts = [table]
  if (length > 1) {
    const save = make("button", "plain", "Save as CSV")
    save.type = "button"
    save.addEventListener("click", () => download(index))
    parts.unshift(make("div", "above", make("span", "", counted(total)), save))
  }
  if (total > rows.length) parts.push(make("p", "more", `These are the first ${rows.length}. The saved file has all ${total.toLocaleString("en")}.`))
  return make("section", "result", ...parts)
}

async function download(index) {
  const link = make("a")
  link.href = URL.createObjectURL(await engine.save(index))
  link.download = "rows.csv"
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000)
}

function listTable({ name, tone, rows, columns }) {
  const items = columns.map((column) => make("div", "", make("dt", "", column.name), make("dd", column.sample === "" ? "null" : "", column.sample || "empty")))
  const node = make("details", tone, make("summary", "", make("strong", "", name), make("span", "", rows.toLocaleString("en"), make("i", "", rows === 1 ? " row" : " rows"))), make("dl", "", ...items))
  node.open = matchMedia("(min-width: 1040px)").matches
  return node
}

async function take(files) {
  const added = []
  const problems = []
  for (const file of files) {
    try {
      const table = await readFile(file, [...(ownTables ? tables : []), ...added].map(({ name }) => name))
      const known = await engine.describe(table)
      if (known.problem) throw new Error(`${file.name} was not opened: ${known.problem.replace(`${table.name}: `, "")}.`)
      added.push({ ...table, ...known })
    } catch (failure) {
      problems.push(failure.message)
    }
  }
  $("notice").textContent = problems.join(" ")
  if (added.length === 0) return
  tables = [...added, ...(ownTables ? tables : [])].map((table, i) => ({ ...table, tone: TONES[i % TONES.length] }))
  ownTables = true
  questions = askAbout(tables)
  draft = null
  $("tables").replaceChildren(...tables.map(listTable))
  $("reset").hidden = false
  await engine.open(tables.map(({ name, csv }) => ({ name, csv })))
  await ask(0)
}

async function useSamples() {
  tables = await Promise.all(samples.map(async (node, i) => {
    const csv = await (await fetch(node.dataset.csv)).text()
    const columns = [...node.querySelectorAll("dt")].map((name) => ({ name: name.textContent }))
    return { name: node.querySelector("strong").textContent, csv, columns, tone: TONES[i] }
  }))
  ownTables = false
  questions = sampleQuestions
  draft = null
  $("tables").replaceChildren(...samples)
  $("reset").hidden = true
  $("notice").textContent = ""
  await engine.open(tables.map(({ name, csv }) => ({ name, csv })))
}

$("sql").addEventListener("input", () => {
  const sql = $("sql").value
  if (questions.every((question) => question.sql !== sql)) {
    draft = { title: "Your query", sql }
    $("question").textContent = draft.title
  }
  wrongAt = null
  paintEditor()
  clearTimeout(typingTimer)
  typingTimer = setTimeout(run, TYPING_PAUSE)
})
$("next").addEventListener("click", () => ask(asked + 1))
$("save").addEventListener("click", () => download(0))
$("stop").addEventListener("click", () => engine.restart())
$("open").addEventListener("change", async ({ target }) => {
  await take([...target.files])
  target.value = ""
})
$("reset").addEventListener("click", async () => {
  await useSamples()
  await ask(0)
})

for (const button of document.querySelectorAll("[data-ask]")) {
  button.addEventListener("click", async () => {
    if (ownTables) await useSamples()
    $("sql").scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" })
    await ask(Number(button.dataset.ask))
  })
}

let depth = 0
const hasFiles = (event) => event.dataTransfer?.types.includes("Files")
addEventListener("dragenter", (event) => {
  if (hasFiles(event) && ++depth === 1) document.body.classList.add("dropping")
})
addEventListener("dragleave", (event) => {
  if (hasFiles(event) && --depth === 0) document.body.classList.remove("dropping")
})
addEventListener("dragover", (event) => {
  if (hasFiles(event)) event.preventDefault()
})
addEventListener("drop", (event) => {
  if (!hasFiles(event)) return
  event.preventDefault()
  depth = 0
  document.body.classList.remove("dropping")
  scrollTo({ top: 0 })
  take([...event.dataTransfer.files])
})

if (!matchMedia("(min-width: 1040px)").matches) for (const node of samples) node.open = false
await useSamples()
for (const node of document.querySelectorAll("[data-question] pre")) paint(node, node.textContent.trimEnd())
paintEditor()
await run()
