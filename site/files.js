const LARGEST = 64_000_000
const SPREADSHEET = /\.(xlsx?|xlsm|ods|numbers)$/i

export async function readFile(file, taken) {
  if (SPREADSHEET.test(file.name)) throw new Error(`${file.name} is a spreadsheet. Save it as CSV, then open that file.`)
  if (file.size > LARGEST) {
    throw new Error(`${file.name} has ${Math.round(file.size / 1e6)} MB. This page reads up to 64 MB. The command line program takes larger files.`)
  }
  const csv = decode(new Uint8Array(await file.arrayBuffer()))
  if (csv.includes("\0")) throw new Error(`${file.name} is not a text file.`)
  return { name: nameTable(file.name, taken), csv }
}

function decode(bytes) {
  if (bytes[0] === 0xff && bytes[1] === 0xfe) return new TextDecoder("utf-16le").decode(bytes)
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes)
  } catch {
    return new TextDecoder("windows-1252").decode(bytes)
  }
}

export function nameTable(fileName, taken) {
  const words = fileName.replace(/\.[^.]*$/, "").normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase()
  const cleaned = words.replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "table_1"
  const base = /^\d/.test(cleaned) ? `t_${cleaned}` : cleaned
  let name = base
  for (let i = 2; taken.includes(name); i++) name = `${base}_${i}`
  return name
}
