// @vitest-environment jsdom
import { cleanup, render } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import type { Symbol } from '../api/types'
import { setLanguage } from '../i18n/language'
import { publicSetCopy } from '../i18n/translate'
import fixture from '../test/fixtures/public-algebra.json'
import { Latex } from './Latex'
import { inferDefinitionKind } from './DefinitionKind/definitionKindInference'
import {
  buildSymbolCompletionItems, renderLatex, serialize, tokensToTree,
} from './FormulaEditor/model'

const symbols = fixture.symbols as Symbol[]
const byId = new Map(symbols.map(symbol => [symbol.id, symbol]))
afterEach(() => { cleanup(); setLanguage('ja') })

function latexOf(text: string) {
  const sample = fixture.samples.find(candidate => candidate.text === text)
  expect(sample, text).toBeDefined()
  const parsed = tokensToTree(sample!.tokens, byId)
  expect(parsed.ok, text).toBe(true)
  return renderLatex(parsed.tree, byId)
}

it.each(['ja', 'en'] as const)('renders and serializes the public algebra notation in %s', language => {
  setLanguage(language)
  for (const sample of fixture.samples) {
    const parsed = tokensToTree(sample.tokens, byId)
    expect(parsed.ok, sample.text).toBe(true)
    expect(serialize(parsed.tree)?.tokens.map(token => ({
      symbol_id: token.symbol_id ?? null,
      de_bruijn_index: token.de_bruijn_index ?? null,
    }))).toEqual(sample.tokens)
    const latex = renderLatex(parsed.tree, byId)
    expect(latex).not.toContain('#')
    expect(latex).not.toContain('square')
    const view = render(<Latex>{latex}</Latex>)
    expect(view.container.querySelector('.katex-error'), sample.text).toBeNull()
    expect(view.container.querySelector('.katex'), sample.text).not.toBeNull()
    view.unmount()
  }
})

it('displays the carrier and operation of a bundled structure', () => {
  expect(latexOf('Car(G)')).toBe('\\left\\|G\\right\\|')
  expect(latexOf('unit(G)')).toBe('\\mathrm{e}_{G}')
  expect(latexOf('op(G, op(G, x, y), z)')).toBe('\\left(x \\cdot_{G} y\\right) \\cdot_{G} z')
  expect(latexOf('op(G, x, op(G, y, z))')).toBe('x \\cdot_{G} \\left(y \\cdot_{G} z\\right)')
  expect(latexOf('IsSemigroup(G)')).toBe('G \\mathrel{\\mathsf{IsSemigroup}}')
  expect(latexOf('IsMonoid(G)')).toBe('G \\mathrel{\\mathsf{IsMonoid}}')
  expect(latexOf('mag({}(a), {}(⟨,⟩(⟨,⟩(a, a), a)))')).toMatch(/^\\left\(\\\{a\\\}, /)
  expect(latexOf('op(mag(ω, Mul), x, y)')).toContain('\\cdot_{\\left(\\omega, \\mathrm{mul}\\right)}')
})

it('offers the algebra symbols for input and recognizes the definition kinds', () => {
  const completion = buildSymbolCompletionItems(symbols, new Map(), {})
  for (const name of ['ℓcar', 'ℓop', 'mag', 'Car', 'Opr', 'op', 'unit', 'IsSemigroup', 'IsMonoid']) {
    expect(completion.some(item => item.symbol.name === name), name).toBe(true)
  }
  expect(completion.find(item => item.symbol.name === 'ℓcar')?.symbol.arity).toBe(0)
  const x = symbols.find(symbol => symbol.name === 'x')!
  const terms = (count: number) => Array.from({ length: count }, () => ({
    symbolTypeName: x.symbol_type.name, arity: 0,
  }))
  expect(inferDefinitionKind(terms(3), 'term')).toBe('function')
  expect(inferDefinitionKind(terms(2), 'proposition')).toBe('predicate')
  expect(inferDefinitionKind(terms(3), 'proposition')).toBe('predicate')
})

it.each(['ja', 'en'] as const)('shows the algebra names and explanatory copy in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(32)
  for (const row of fixture.copy) {
    const copy = publicSetCopy(row.id)
    expect(copy?.name).toBe(row[language])
    expect(copy?.description.trim()).toBeTruthy()
    const title = copy!.name.replace(/^[^:]+:\s*/, '')
    for (const ending of ['。', '.']) {
      expect(copy!.description.trim()).not.toBe(copy!.name + ending)
      expect(copy!.description.trim()).not.toBe(title + ending)
    }
  }
})
