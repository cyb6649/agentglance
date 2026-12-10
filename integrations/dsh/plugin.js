// Cordis plugin for dsh: run icloud-ai-todo sync shortly after a session goes
// quiet, in that session's project directory. No daemon, no per-turn cost.
import { spawn } from 'node:child_process'

export const name = 'icloud-ai-todo'

export function apply(ctx, config = {}) {
  const command = config.command ?? 'icloud-ai-todo sync --optional'
  const delayMs = config.delayMs ?? 15000
  const timers = new Map()

  const schedule = (session) => {
    const cwd = session?.header?.cwd ?? process.cwd()
    if (timers.has(cwd)) clearTimeout(timers.get(cwd))
    timers.set(cwd, setTimeout(() => {
      timers.delete(cwd)
      spawn('/bin/sh', ['-c', command], { cwd, stdio: 'ignore', detached: true }).on('error', () => {}).unref()
    }, delayMs))
  }

  ctx.on('session/created', schedule)
  ctx.on('session/event', schedule)
  ctx.on('session/disposed', schedule)
  ctx.effect(() => () => {
    for (const timer of timers.values()) clearTimeout(timer)
    timers.clear()
  })
}
