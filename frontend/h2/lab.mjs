import { chromium } from '@playwright/test'
import { spawn, execFileSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { once } from 'node:events'
import fs from 'node:fs'
import os from 'node:os'
import { fileURLToPath } from 'node:url'
import { setTimeout as sleep } from 'node:timers/promises'

const root = fileURLToPath(new URL('../../', import.meta.url))
export const pgn =
  '[Event "H0"]' +
  fs
    .readFileSync(root + 'docs/auditoria-h0.md', 'utf8')
    .split('[Event "H0"]')[1]
    .split('```')[0]
    .trimEnd()
const zones = ['America/Sao_Paulo', 'UTC']
const resources =
  /^\/api\/(events(\/Candidates1950)?|historical\/catalog|explorer\/(position|themes)|auto-sync|competition|health|profile|accounts|dashboard(\/revision)?|games(\/\d+(\/pgn)?)?|analysis\/jobs|training\/(items|attempts\/\d+|performance|session-items|difficulty)|sync\/status)$/
const writes =
  /^\/api\/(explore\/(position|evaluate)|import\/pgn|analysis\/(queue|preview)|training\/(tactics\/next|generate|items\/\d+\/start|attempts\/\d+\/(answer|hint|reveal|skip)))$/

// H4 uses more first-party surfaces of the same offline, disposable app.
const h4Reads = /^\/api\/(time-management|explorer\/thematic-games|repetition\/(due|collections(\/\d+\/cycles)?|cycles\/\d+)|coach\/(report|curriculum|preferences|adherence|timeline|sessions\/\d+)|goals|my-profile(\/calendar)?|tournaments(\/\d+)?|chess-results\/events|opening-catalog(\/family\/[\w-]+)?|repertoire(\/\d+(\/deviations)?)?|champions|historical\/(games|positions)|training\/(performance\/timeline|items\/\d+\/attempts\/\d+))$/
const h4Posts = /^\/api\/(tournaments|repertoire(\/caro-kann|\/\d+\/prepare)?|repetition\/(collections(\/recent|\/\d+\/cycles)?|cycles\/\d+\/(complete|items\/\d+\/start))|coach\/(sessions(\/\d+\/(complete|items\/\d+\/start))?|curriculum\/start)|my-profile\/calendar|opening-catalog\/(family\/[\w-]+\/practice|position|save)|training\/(generate-masters|historical-study|attempts\/\d+\/(clock(\/expire)?|evaluate)))$/

const integralReads = /^\/api\/(endgames\/catalog|books(\/\d+(\/(pdf|candidates|pages\/\d+|batches(\/\d+\/download)?)?)?|\/candidates\/\d+\/(fen|pgn))?|tournaments\/\d+\/(plan|opponent)|explorer\/(categories|events|model-positions)|games\/\d+\/themes|repertoire\/\d+\/pgn)$/
const integralPosts = /^\/api\/(endgames\/(prepare|historical-prepare)|books\/(import|\d+\/(candidates|generate-reviewed|batches|pages\/\d+\/ocr)|candidates\/\d+\/(review|position))|import\/sync|analysis\/bulk|analysis\/jobs\/\d+\/(pause|resume|cancel)|competition)$/
const integralPuts = /^\/api\/(coach\/preferences|my-profile\/(calendar\/\d+|identity\/(fide|cbx)|ratings\/cbx)|tournaments\/\d+(\/rounds\/\d+)?|repertoire\/\d+|competition)$/


export function allowed(url, method, origin, h4 = false) {
  const u = new URL(url)
  if (u.origin !== origin) return false
  if (method === 'POST') return writes.test(u.pathname) || (h4 && (h4Posts.test(u.pathname) || integralPosts.test(u.pathname)))
  if (method === 'PUT') return h4 && integralPuts.test(u.pathname)
  return (
    method === 'GET' &&
    (u.pathname === '/' ||
      u.pathname.startsWith('/assets/') ||
      u.pathname.startsWith('/piece-assets/') ||
      resources.test(u.pathname) ||
      (h4 && (h4Reads.test(u.pathname) || integralReads.test(u.pathname))))
  )
}

export class Lab {
  constructor(task, journey, criterion) {
    this.h4 = journey === "H4"
    this.dir = fs.mkdtempSync(os.tmpdir() + '/h2-web-')
    console.error(this.dir)
    this.meta = {
      task,
      journey,
      criterion,
      revision: execFileSync(process.env.H2_PYTHON || 'python', ['.harness/gate.py', 'verify'], { cwd: root, encoding: 'utf8' }).trim(),
    }
    this.start = performance.now()
    this.step = this.epoch = 0
    this.log('host', {
      platform: os.platform(),
      cpu: os.cpus()[0].model,
      memory: os.totalmem(),
      node: process.version,
    })
  }
  log(kind, data) {
    fs.appendFileSync(
      this.dir + '/events.jsonl',
      JSON.stringify({
        ...this.meta,
        kind,
        epoch: this.epoch,
        step: this.step,
        at: new Date(),
        ms: Math.round(performance.now() - this.start),
        ...data,
      }) + '\n',
    )
  }
  async boot(mobile = false, zone = zones[0], days = 0, restore) {
    this.epoch++
    this.headers = { 'x-h2': randomUUID() }
    const env = {
      PATH: process.env.PATH,
      HOME: this.dir,
      H2_HISTORY: days === 3 || this.h4 ? '1' : '0',
      H2_DAYS: String(days),
      H4_FIXTURES: this.h4 ? '1' : '0',
      CHESSBUILDER_SYZYGY_DIR: this.h4 ? process.env.CHESSBUILDER_SYZYGY_DIR : undefined,
      H2_RUN: this.dir,
      H2_PORT: restore?.port,
      H2_TOKEN: this.headers['x-h2'],
      CHESSBUILDER_STOCKFISH: process.env.CHESSBUILDER_STOCKFISH,
      TZ: zone,
    }
    this.api = spawn(process.env.H2_PYTHON || 'python', ['acceptance/server.py'], {
      cwd: root,
      env,
    })
    this.api.stderr.pipe(fs.createWriteStream(this.dir + '/api.log', { flags: 'a' }))
    const timeout = AbortSignal.timeout(15000)
    const [line] = await once(this.api.stdout, 'data', { signal: timeout })
    this.origin = 'http://127.0.0.1:' + Number(line)
    while (!timeout.aborted) {
      try {
        if ((await this.request('/health')).status === 'ok') break
      } catch {}
      await sleep(100)
    }
    timeout.throwIfAborted()
    this.browser = await chromium.launch()
    const viewport = mobile ? { width: 390, height: 844 } : { width: 1440, height: 900 }
    this.log('start', { browser: this.browser.version(), zone, viewport, days })
    this.ctx = await this.browser.newContext({
      locale: 'pt-BR',
      timezoneId: zone,
      viewport,
      hasTouch: mobile,
      serviceWorkers: 'block',
      acceptDownloads: false,
      storageState: restore?.storageState,
    })
    await this.ctx.route('**/*', (route) => {
      const r = route.request(),
        ok = allowed(r.url(), r.method(), this.origin, this.h4)
      this.log('request', { path: new URL(r.url()).pathname, method: r.method(), ok })
      return ok ? route.continue({ headers: { ...r.headers(), ...this.headers } }) : route.abort()
    })
    await this.ctx.tracing.start({ screenshots: true, snapshots: true })
    this.page = await this.ctx.newPage()
    this.page.setDefaultTimeout(this.h4 ? 12000 : 5000)
    this.page.on('console', (msg) =>
      this.log('console', { level: msg.type(), message: msg.text() }),
    )
    this.page.on('pageerror', (e) => this.log('error', { message: e.message }))
    this.page.on('response', (r) =>
      this.log('response', { status: r.status(), path: new URL(r.url()).pathname }),
    )
    await this.page.goto(this.origin)
  }
  async restart(mobile) {
    const port = new URL(this.origin).port
    const storageState = await this.ctx.storageState()
    await this.stop()
    await this.boot(mobile, zones[0], 0, {port, storageState})
  }
  async request(path, data, method = data ? 'POST' : 'GET') {
    const r = await fetch(this.origin + '/api' + path, {
      headers: { ...this.headers, 'Content-Type': 'application/json' },
      method,
      body: JSON.stringify(data),
      signal: AbortSignal.timeout(10000),
    })
    if (!r.ok) throw Error(path + ' ' + r.status + ' ' + (await r.text()))
    const body = await r.json()
    this.log('api', { path, data, body })
    return body
  }
  async capture(label) {
    this.step++
    const base = this.dir + '/' + this.step
    this.log('capture', { label })
    const aria = await this.page.locator('body').ariaSnapshot()
    fs.writeFileSync(base + '.aria', aria)
    fs.writeFileSync(base + '.html', await this.page.content())
    const png = await this.page.screenshot({ path: base + '.png', animations: 'disabled' })
    return { aria, png }
  }
  async stop(crash = false) {
    try {
      if (this.ctx)
        await this.ctx.tracing.stop({ path: this.dir + '/trace-' + this.epoch + '.zip' })
    } finally {
      try {
        await this.browser?.close()
      } finally {
        this.ctx = this.browser = null
        if (this.api?.exitCode === null && !this.api.signalCode) {
          const done = once(this.api, 'exit')
          this.api.kill(crash ? 'SIGKILL' : 'SIGTERM')
          const timer = setTimeout(() => this.api.kill('SIGKILL'), 10000)
          const [code, signal] = await done
          clearTimeout(timer)
          this.log('stop', { code, signal, crash })
        }
      }
    }
  }
}
