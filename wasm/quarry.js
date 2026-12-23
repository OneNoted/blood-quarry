const FIRST_REPLY_BYTES = 65536

export async function loadQuarry(source) {
  const { instance } = await WebAssembly.instantiateStreaming(source)
  return bindQuarry(instance)
}

export function bindQuarry(instance) {
  const { memory, blood_alloc, blood_free, quarry_run } = instance.exports
  const allocate = (size) => {
    const at = blood_alloc(size, 16) >>> 0
    if (at === 0) throw new RangeError("Quarry is out of memory")
    return at
  }
  const reserve = (size, use) => {
    const at = allocate(size)
    try {
      return use(at)
    } finally {
      blood_free(at, size)
    }
  }

  return function run({ sql, tables = [], parameters = [] }) {
    const request = new TextEncoder().encode(JSON.stringify({ sql, tables, parameters }))
    return reserve(request.length, (requestAt) => {
      new Uint8Array(memory.buffer, requestAt, request.length).set(request)
      const attempt = (capacity) =>
        reserve(capacity, (replyAt) => {
          const size = quarry_run(requestAt, request.length, replyAt, capacity) >>> 0
          if (size > capacity) return attempt(size)
          return JSON.parse(new TextDecoder().decode(new Uint8Array(memory.buffer, replyAt, size)))
        })
      return attempt(FIRST_REPLY_BYTES)
    })
  }
}
