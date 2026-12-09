import test from 'node:test'
import assert from 'node:assert'
import { mkdtempSync, readFileSync, existsSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { apply } from './plugin.js'

function fakeCtx() {
  const listeners = new Map()
  return {
    on(event, fn) {
      const list = listeners.get(event) ?? []
      list.push(fn)
      listeners.set(event, list)
      return () => {}
    },
    effect(fn) {
      return fn()
    },
    emit(event, arg) {
      for (const fn of listeners.get(event) ?? []) fn(arg)
    },
  }
}

const session = (cwd) => ({ header: { cwd } })

test('a burst of session events runs sync once', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'ag-dsh-'))
  const out = join(dir, 'runs')
  const ctx = fakeCtx()
  apply(ctx, { command: `printf x >> ${out}`, delayMs: 20 })

  ctx.emit('session/created', session(dir))
  ctx.emit('session/event', session(dir))
  ctx.emit('session/event', session(dir))
  await sleep(120)

  assert.equal(existsSync(out) ? readFileSync(out, 'utf8').length : 0, 1)
})

test('two projects sync independently', async () => {
  const a = mkdtempSync(join(tmpdir(), 'ag-a-'))
  const b = mkdtempSync(join(tmpdir(), 'ag-b-'))
  const ctx = fakeCtx()
  apply(ctx, { command: 'printf x >> runs', delayMs: 20 })

  ctx.emit('session/created', session(a))
  ctx.emit('session/created', session(b))
  await sleep(160)

  assert.equal(readFileSync(join(a, 'runs'), 'utf8').length, 1)
  assert.equal(readFileSync(join(b, 'runs'), 'utf8').length, 1)
})
