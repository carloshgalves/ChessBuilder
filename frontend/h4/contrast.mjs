import axe from 'axe-core'

// Report the rendered color pairs axe can determine from the DOM.
export async function contrast(page, state) {
  await page.addScriptTag({content: axe.source})
  const {violations, incomplete} = await page.evaluate(async () => {
    const report = await window.axe.run(document, {runOnly: ['color-contrast']})
    const summarize = results => results.flatMap(rule => rule.nodes.map(node => ({
      target: node.target.join(' '),
      text: node.html,
      details: node.any.map(check => check.data),
    })))
    return {violations: summarize(report.violations), incomplete: summarize(report.incomplete)}
  })
  return {state, violations, incomplete}
}
