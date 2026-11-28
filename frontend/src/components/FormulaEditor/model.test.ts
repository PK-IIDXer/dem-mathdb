import { describe, expect, it } from 'vitest'
import { fillTemplate } from './model'

describe('scripts on template arguments', () => {
  const slot = (latex: string, selfContained = true) => ({ latex, selfContained })

  it('groups a scripted base before attaching another script', () => {
    expect(fillTemplate('#1^{#2}', [slot('n^{m^{k^{j}}}'), slot('x')]))
      .toBe(String.raw`\left(n^{m^{k^{j}}}\right)^{x}`)
    expect(fillTemplate('#1_{#2}', [slot('C^{op}'), slot('i')]))
      .toBe(String.raw`\left(C^{op}\right)_{i}`)
  })

  it('preserves grouping in application, map, operation, and comprehension templates', () => {
    expect(fillTemplate(String.raw`#1\left(#2\right)`, [slot('g \\circ f', false), slot('x')]))
      .toBe(String.raw`\left(g \circ f\right)\left(x\right)`)
    expect(fillTemplate(String.raw`\operatorname{rec}_{#1}\left(#2, #3\right)`, [slot('X'), slot('a'), slot('g')]))
      .toBe(String.raw`\operatorname{rec}_{X}\left(a, g\right)`)
    expect(fillTemplate(String.raw`#2 \cdot_{#1} #3`, [slot('m'), slot('x'), slot('y')]))
      .toBe(String.raw`x \cdot_{m} y`)
    expect(fillTemplate(String.raw`\{#1 \mid #2\}`, [slot('x'), slot(String.raw`\phi(x)`)]))
      .toBe(String.raw`\{x \mid \phi(x)\}`)
  })
})
