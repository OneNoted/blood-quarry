export class Engine {
  #worker
  #tables = []
  #calls = new Map()
  #lastId = 0

  constructor() {
    this.#start()
  }

  #start() {
    this.#worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" })
    this.#worker.onmessage = ({ data: { id, value, failure } }) => {
      const call = this.#calls.get(id)
      this.#calls.delete(id)
      if (failure === undefined) call.resolve(value)
      else call.reject(new Error(failure))
    }
    this.#worker.onerror = ({ message }) => this.#abandon(message || "The query engine did not load.")
  }

  #abandon(reason) {
    for (const call of this.#calls.values()) call.reject(new Error(reason))
    this.#calls.clear()
  }

  #call(job, value) {
    return new Promise((resolve, reject) => {
      this.#calls.set(++this.#lastId, { resolve, reject })
      this.#worker.postMessage({ id: this.#lastId, job, value })
    })
  }

  restart() {
    this.#worker.terminate()
    this.#start()
    this.#abandon("stopped")
    return this.open(this.#tables)
  }

  open(tables) {
    this.#tables = tables
    return this.#call("files", tables)
  }

  describe(table) {
    return this.#call("describe", table)
  }

  query(sql) {
    return this.#call("query", sql)
  }

  save(index) {
    return this.#call("save", index)
  }
}
