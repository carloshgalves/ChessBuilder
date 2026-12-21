import axe from 'axe-core'

export async function contrast(page, state) {
  await page.addScriptTag({content: axe.source})
  const {violations, incomplete, pairs} = await page.evaluate(async () => {
    const report = await window.axe.run(document, {runOnly: ['color-contrast']})
    const summarize = results => results.flatMap(rule => rule.nodes.map(node => ({
      target: node.target.join(' '),
      details: node.any.map(check => check.data),
    })))
    const luminance = color => {
      const rgb = color.match(/[\d.]+/g).slice(0, 3).map(value => Number(value) / 255)
      const linear = rgb.map(value => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4)
      return linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722
    }
    const compare = (target, foreground, background, threshold) => {
      const [a,b] = [foreground,background].map(luminance).sort((x,y) => y-x)
      return {target, foreground, background, ratio:(a+0.05)/(b+0.05), threshold}
    }
    const surface = node => {
      for (let el = node.parentElement; el; el = el.parentElement) {
        const background = getComputedStyle(el).backgroundColor
        if (background.startsWith('rgb(')) return background
      }
      return getComputedStyle(document.body).backgroundColor
    }
    const visible = el => el.getClientRects().length && getComputedStyle(el).visibility === 'visible'
    const controls = document.querySelectorAll(
      ':is(.training-home,.puzzle-workspace,.wood-home,.endgame-home,.books-page) :is(select,input:not([type=checkbox]),textarea):enabled',
    )
    const pairs = [...controls].filter(visible).map(el => compare(
      el.labels?.[0]?.textContent?.trim() || el.tagName,
      getComputedStyle(el).borderTopColor, surface(el), 3,
    ))
    const coordinates = document.querySelectorAll('.cb-board :is(.rank-label,.file-label)')
    for (const el of [...coordinates].filter(visible)) {
      const style = getComputedStyle(el)
      pairs.push(compare('Coordenadas do tabuleiro', style.color, style.backgroundColor.startsWith('rgb(') ? style.backgroundColor : surface(el), 4.5))
    }
    const focus = document.activeElement
    if (focus?.matches('main :focus-visible')) {
      const style = getComputedStyle(focus)
      pairs.push(compare('Foco de ' + focus.textContent?.trim(), style.outlineColor, surface(focus), 3))
    }
    const distinct = [...new Map(pairs.map(pair => [JSON.stringify(pair), pair])).values()]
    return {
      violations: [...summarize(report.violations), ...distinct.filter(pair => pair.ratio < pair.threshold)],
      incomplete: summarize(report.incomplete),
      pairs: distinct,
    }
  })
  return {state, violations, incomplete, pairs}
}
