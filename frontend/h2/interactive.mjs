// One stdio MCP connection owns one ephemeral app. No URL, selector, JS or file argument.
import { createInterface } from 'node:readline'
import { Lab, pgn } from './lab.mjs'
import fs from 'node:fs'
const [role, report, viewport, mission] = process.argv.slice(2)
const h4 = mission === 'h4'
const lab = h4 ? new Lab('H4-' + role, 'H4', 'Experiência') : new Lab('H2-' + role, 'E1/E5', 'A4/R1')
fs.writeFileSync(report, lab.dir, { flag: 'wx' })
const actions = [
  'observe',
  'expand',
  'toggle',
  'click',
  ...(h4 ? ['link'] : []),
  'fill',
  'pgn',
  'square',
  'key',
  'scroll',
  'restart',
  'refresh',
  'select',
]
const tool = {
  name: 'board',
  description:
    'Use a aplicação. observe mostra tela e árvore. click por nome acessível exato de botão, link por nome exato se disponível, expand por título de seção, toggle por rótulo de caixa, fill por rótulo, pgn preenche somente o PGN de treino, square por casa, key seta, scroll em pixels, select por nome do controle e opção visível ou valor, restart reinicia app e navegador preservando dados. index começa em zero.',
  inputSchema: {
    type: 'object',
    additionalProperties: false,
    required: ['action'],
    properties: {
      action: { type: 'string', enum: actions },
      name: { type: 'string' },
      value: { type: 'string' },
      index: { type: 'integer', minimum: 0 },
    },
  },
}
let remaining = h4 ? 40 : 24
async function interact({ action, name = '', value = '', index = 0 }) {
  if (--remaining < 0) throw Error('Limite de ações')
  if (
    !actions.includes(action) ||
    typeof name !== 'string' ||
    name.length > 160 ||
    typeof value !== 'string' ||
    value.length > 120 ||
    !Number.isInteger(index) ||
    index < 0
  )
    throw Error('Entrada inválida')
  if (!lab.page) await lab.boot(viewport === 'mobile')
  const page = lab.page
  lab.log('action', { action, name, value, index })
  const input = page.getByLabel(name, { exact: true }).nth(index)
  let error = ''
  try {
    switch (action) {
      case 'click':
        await page.getByRole('button', { name, exact: true }).nth(index).click()
        break
      case 'link':
        await page.getByRole('link', { name, exact: true }).nth(index).click()
        break
      case 'expand':
        await page.getByText(name, { exact: true }).and(page.locator('summary')).nth(index).click()
        break
      case 'toggle':
        await page.getByRole('checkbox', { name, exact: true }).nth(index).click()
        break
      case 'fill':
        await input.fill(value)
        break
      case 'select': {
        const select = h4 ? page.getByRole('combobox', { name, exact: true }).nth(index) : input
        if (!h4) {
          await select.selectOption(value)
          break
        }
        const option = await select.evaluate((element, choice) =>
          Array.from(element.options).find(item =>
            item.value === choice || item.label.trim() === choice
          )?.value ?? null, value)
        if (option === null) throw Error('Opção indisponível')
        await select.selectOption(option)
        break
      }
      case 'pgn':
        await page.getByLabel('PGN', { exact: true }).fill(pgn)
        break
      case 'square':
        if (!/^[a-h][1-8]$/.test(name)) throw Error()
        await page
          .locator('[data-square="' + name + '"]')
          .nth(index)
          .click()
        break
      case 'scroll':
        await page.mouse.wheel(0, Math.max(-900, Math.min(900, Number(value) || 0)))
        break
      case 'key':
        if (!['ArrowLeft', 'ArrowRight', 'Tab', 'Enter', 'Escape'].includes(name)) throw Error()
        await page.keyboard.press(name)
        break
      case 'refresh':
        await page.reload()
        break
      case 'restart':
        await lab.stop()
        await lab.boot(viewport === 'mobile')
        break
    }
  } catch {
    error = 'Ação indisponível ou controle não encontrado.'
  }
  await lab.page.waitForLoadState('networkidle', { timeout: 2000 }).catch(() => {})
  const { aria, png } = await lab.capture(action)
  return {
    content: [
      {
        type: 'text',
        text: `Passo ${lab.step}, restam ${remaining}. ${error}\n${aria.slice(0, 6000)}`,
      },
      { type: 'image', data: png.toString('base64'), mimeType: 'image/png' },
    ],
  }
}

async function handle({ method, params }) {
  if (method === 'initialize')
    return {
      protocolVersion: params.protocolVersion,
      capabilities: { tools: {} },
      serverInfo: { name: 'h2', version: '1' },
    }
  if (method === 'tools/list') return { tools: [tool] }
  if (method === 'ping') return {}
  if (method === 'tools/call' && params.name === 'board') return interact(params.arguments)
  throw Error()
}
const lines = createInterface({ input: process.stdin })
process.on('SIGTERM', () => lines.close())
try {
  for await (const line of lines) {
    const m = JSON.parse(line)
    if (m.id === undefined) continue
    const reply = { jsonrpc: '2.0', id: m.id }
    try {
      reply.result = await handle(m)
    } catch {
      reply.error = { code: -32602, message: 'Operação indisponível' }
    }
    console.log(JSON.stringify(reply))
  }
} finally {
  await lab.stop()
}
