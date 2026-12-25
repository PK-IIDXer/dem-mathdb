// @vitest-environment jsdom
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { formulasApi } from '../api/formulas'
import type { Symbol } from '../api/types'
import { CommandProvider } from '../commands/CommandProvider'
import { setLanguage } from '../i18n/language'
import { publicSetCopy } from '../i18n/translate'
import fixture from '../test/fixtures/public-reals.json'
import { FormulaEditor } from './FormulaEditor/FormulaEditor'
import { buildSymbolCompletionItems, createSymbolNode, renderLatex, serialize, tokensToTree } from './FormulaEditor/model'
import { Latex } from './Latex'

it('pins the reals notation fixture', () => {
  expect(createHash('sha256').update(readFileSync('src/test/fixtures/public-reals.json')).digest('hex'))
    .toBe('ca60c304553fba934904163f2f25084162e19edc45a0e937478703b24cf63bd9')
})

const symbols = fixture.symbols as Symbol[]
const byId = new Map(symbols.map(symbol => [symbol.id, symbol]))

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  setLanguage('ja')
})

function sampleFor(text: string) {
  const sample = fixture.samples.find(candidate => candidate.text === text)
  if (!sample) throw new Error('Missing real formula: ' + text)
  return sample
}

function latexOf(text: string) {
  const parsed = tokensToTree(sampleFor(text).tokens, byId)
  expect(parsed.ok, text).toBe(true)
  return renderLatex(parsed.tree, byId)
}

it.each(['ja', 'en'] as const)('renders and serializes the real formulas in %s', language => {
  setLanguage(language)
  expect(fixture.samples).toHaveLength(475)
  for (const sample of fixture.samples) {
    const parsed = tokensToTree(sample.tokens, byId)
    expect(parsed.ok, sample.text).toBe(true)
    expect(serialize(parsed.tree)?.tokens.map(token => ({
      symbol_id: token.symbol_id ?? null,
      de_bruijn_index: token.de_bruijn_index ?? null,
    }))).toEqual(sample.tokens)
    const view = render(<Latex>{renderLatex(parsed.tree, byId)}</Latex>)
    expect(view.container.querySelector('.katex-error'), sample.text).toBeNull()
    expect(view.container.querySelector('.katex'), sample.text).not.toBeNull()
    view.unmount()
  }
}, 60_000)

it.each([
  ['ℝ', '\\mathbb{R}'],
  ['ιℝ', '\\iota_{\\mathbb{R}}'],
  ['ev(ιℝ, x)', '\\iota_{\\mathbb{R}}\\left(x\\right)'],
  ['SeqRing(R)', '{R}^{\\omega}'],
  ['CauchyRing(ℚ)', '\\operatorname{Cau}\\left(\\mathbb{Q}\\right)'],
  ['NullIdeal(ℚ)', '\\operatorname{Null}\\left(\\mathbb{Q}\\right)'],
  ['LeqR', '\\mathrm{Leq}_{\\mathbb{R}}'],
  ['IsSeqLimit(x, a, R)', 'x \\xrightarrow{R} a'],
  ['IsCauchySeq(x, R)', 'x \\mathrel{\\mathsf{IsCauchyIn}} R'],
  ['IsCompleteOrderedField(ℝ)', '\\mathbb{R} \\mathrel{\\mathsf{IsCompleteOrderedField}}'],
  ['IsOrderedRingIso(f, R, S)', 'f \\mathrel{\\mathsf{IsOrderedRingIsoFrom}} R \\mathrel{\\mathsf{To}} S'],
  ['le(ℝ, x, y)', 'x \\leq_{\\mathbb{R}} y'],
])('renders %s', (text, latex) => {
  expect(latexOf(text)).toBe(latex)
})

it('renders the key conclusions about the reals', () => {
  expect(latexOf('IsField(ℝ)')).toBe('\\mathbb{R} \\mathrel{\\mathsf{IsField}}')
  for (const [text, predicate] of [
    ['IsOrderedField(ℝ)', 'IsOrderedField'],
    ['IsArchimedean(ℝ)', 'IsArchimedean'],
    ['HasLubProperty(ℝ)', 'HasLeastUpperBounds'],
  ]) {
    expect(latexOf(text)).toContain('\\mathbb{R}')
    expect(latexOf(text)).toContain(predicate)
  }
  const [categoricity, pairCategoricity, squareRoot] = fixture.display.slice(14, 17).map(latexOf)
  for (const latex of [categoricity, pairCategoricity]) {
    expect(latex).toContain('\\exists!')
    expect(latex).toContain('\\mathsf{IsOrderedRingIsoFrom}')
  }
  expect(categoricity).toContain('\\mathbb{R}')
  expect(squareRoot).toContain('\\exists')
  expect(squareRoot).toContain('\\cdot_{\\mathbb{R}}')
})

it.each([
  ['SeqRing', 1],
  ['IsSeqLimit', 3],
  ['IsCauchySeq', 2],
  ['CauchyRing', 1],
  ['NullIdeal', 1],
  ['LeqR', 0],
  ['ℝ', 0],
  ['ιℝ', 0],
] as const)('offers %s in completion with arity %d', (name, arity) => {
  const items = buildSymbolCompletionItems(symbols, new Map(), {})
  const item = items.find(candidate => candidate.insertionSpelling === name)
  expect(item).toBeDefined()
  expect(createSymbolNode(item!.symbol).children).toHaveLength(arity)
})

it.each(['ja', 'en'] as const)('shows names and descriptions for the public real entities in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(643)
  for (const row of fixture.copy) {
    const copy = publicSetCopy(row.id)
    expect(copy?.name, row.id).toBe(row[language])
    expect(copy?.description.trim()).toBeTruthy()
    const title = copy!.name.replace(/^[^:]+:\s*/, '')
    expect(copy!.description.trim().replace(/[.。]$/, '')).not.toBe(title)
  }
})

it.each([...fixture.display, ...fixture.premises])('round-trips %s through the editor', async text => {
  const sample = sampleFor(text)
  const parse = vi.spyOn(formulasApi, 'parse').mockResolvedValue({ tokens: sample.tokens, formula_id: null })
  const print = vi.spyOn(formulasApi, 'print').mockResolvedValue({ text: sample.text })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  client.setQueryData(['symbols', 'with-usage'], symbols)
  client.setQueryData(['symbol-aliases'], [])
  client.setQueryData(['formula-types'], [])
  client.setQueryData(['workspace', 'info'], null)
  const view = render(
    <MemoryRouter>
      <QueryClientProvider client={client}>
        <CommandProvider><FormulaEditor /></CommandProvider>
      </QueryClientProvider>
    </MemoryRouter>,
  )
  fireEvent.change(view.container.querySelector('textarea')!, { target: { value: text } })
  await waitFor(() => expect(parse).toHaveBeenCalledWith(text, {}))
  await waitFor(() => expect(print).toHaveBeenCalledWith(sample.tokens))
  await waitFor(() => expect(view.container.querySelector('.katex')).not.toBeNull())
  expect(screen.queryByRole('alert')).toBeNull()
})
