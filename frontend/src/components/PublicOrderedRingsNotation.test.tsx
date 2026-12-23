// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { formulasApi } from '../api/formulas'
import type { Symbol } from '../api/types'
import { CommandProvider } from '../commands/CommandProvider'
import { setLanguage } from '../i18n/language'
import { publicSetCopy } from '../i18n/translate'
import fixture from '../test/fixtures/public-ordered-rings.json'
import { FormulaEditor } from './FormulaEditor/FormulaEditor'
import { buildSymbolCompletionItems, createSymbolNode, renderLatex, serialize, tokensToTree } from './FormulaEditor/model'
import { Latex } from './Latex'

const symbols = fixture.symbols as Symbol[]
const byId = new Map(symbols.map(symbol => [symbol.id, symbol]))

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  setLanguage('ja')
})

function sampleFor(text: string) {
  const sample = fixture.samples.find(candidate => candidate.text === text)
  if (!sample) throw new Error('Missing ordered ring formula: ' + text)
  return sample
}

function latexOf(text: string) {
  const parsed = tokensToTree(sampleFor(text).tokens, byId)
  expect(parsed.ok, text).toBe(true)
  return renderLatex(parsed.tree, byId)
}

it.each(['ja', 'en'] as const)('renders and serializes the ordered ring formulas in %s', language => {
  setLanguage(language)
  expect(fixture.samples).toHaveLength(219)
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
}, 15_000)

it('renders absolute values, keeps closed terms bare and protects a second script', () => {
  expect(latexOf('ordRingStr(X, a, m, O)')).toBe('\\left(X, a, m, O\\right)')
  expect(latexOf('abs(R, add(R, x, y))')).toBe('\\left|x +_{R} y\\right|_{R}')
  expect(latexOf('le(R, abs(R, x), abs(R, y))')).toBe('\\left|x\\right|_{R} \\leq_{R} \\left|y\\right|_{R}')
  expect(latexOf('NatIn(R)')).toBe('\\mathbb{N}_{R}')
  expect(latexOf('Loc(R, NatIn(R))')).toBe('\\left(\\mathbb{N}_{R}\\right)^{-1} R')
  expect(latexOf('FracOrd(R)')).toBe('\\operatorname{FracOrd}\\left(R\\right)')
  expect(latexOf('le(ordFrac(R), x, y)')).toBe('x \\leq_{\\operatorname{Frac}_{\\leq}\\left(R\\right)} y')
})

it.each([
  ['ordRingStr', 4],
  ['IsOrderedRing', 1],
  ['IsOrderedField', 1],
  ['abs', 2],
  ['NatIn', 1],
  ['IsArchimedean', 1],
  ['IsCompleteOrderedField', 1],
  ['FracOrd', 1],
  ['ordFrac', 1],
] as const)('offers %s in completion with arity %d', (name, arity) => {
  const items = buildSymbolCompletionItems(symbols, new Map(), {})
  const item = items.find(candidate => candidate.insertionSpelling === name)
  expect(item).toBeDefined()
  expect(createSymbolNode(item!.symbol).children).toHaveLength(arity)
})

it.each(['ja', 'en'] as const)('shows names and descriptions for the public ordered ring entities in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(303)
  const root = fixture.copy.filter(row => row.ja === '完備順序体:二の正の平方根')
  expect(root.map(row => row.en)).toEqual(Array(2).fill('Complete ordered field: A positive square root of two'))
  const cut = fixture.copy.filter(row => row.ja === '順序体:平方が二未満の元の集合性')
  expect(cut.map(row => row.en)).toEqual(Array(2).fill('Ordered field: Sethood of the elements with square below two'))
  for (const row of fixture.copy) {
    const copy = publicSetCopy(row.id)
    expect(copy?.name).toBe(row[language])
    if (row.ja.startsWith('商体の順序:')) expect(row.en).toMatch(/^Fraction field order: /)
    if (row.ja.startsWith('順序体:')) expect(row.en).toMatch(/^Ordered field: /)
    if (row.ja.startsWith('完備順序体:')) expect(row.en).toMatch(/^Complete ordered field: /)
    if (row.ja.startsWith('順序環:')) expect(row.en).toMatch(/^Ordered ring: /)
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
