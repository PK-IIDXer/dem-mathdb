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
import fixture from '../test/fixtures/public-orders.json'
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
  if (!sample) throw new Error('Missing order formula: ' + text)
  return sample
}

function latexOf(text: string) {
  const parsed = tokensToTree(sampleFor(text).tokens, byId)
  expect(parsed.ok, text).toBe(true)
  return renderLatex(parsed.tree, byId)
}

it.each(['ja', 'en'] as const)('renders and serializes the order formulas in %s', language => {
  setLanguage(language)
  expect(fixture.samples).toHaveLength(154)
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

it('groups infix operands, keeps closed terms bare and protects a second script', () => {
  expect(latexOf('le(P, add(R, x, y), add(R, y, z))')).toBe(
    '\\left(x +_{R} y\\right) \\leq_{P} \\left(y +_{R} z\\right)',
  )
  expect(latexOf('lt(P, max(P, x, y), min(P, y, z))')).toBe(
    '\\max_{P}\\left(x, y\\right) <_{P} \\min_{P}\\left(y, z\\right)',
  )
  expect(latexOf('OrdRel(P)')).toBe('{\\leq}_{P}')
  expect(latexOf('Loc(R, OrdRel(P))')).toBe('\\left({\\leq}_{P}\\right)^{-1} R')
  expect(latexOf('le(ordStr(X, R), x, y)')).toBe('x \\leq_{\\left(X, R\\right)_{\\leq}} y')
  expect(latexOf('sup(P, A)')).toBe('\\sup_{P}\\left(A\\right)')
  expect(latexOf('inf(P, A)')).toBe('\\inf_{P}\\left(A\\right)')
})

it.each([
  ['IsPreorder', 2],
  ['IsPartialOrder', 2],
  ['IsTotalOrder', 2],
  ['IsWellOrder', 2],
  ['ℓord', 0],
  ['OrdRel', 1],
  ['ordStr', 2],
  ['le', 3],
  ['lt', 3],
  ['IsPoset', 1],
  ['IsLinearOrder', 1],
  ['IsUpperBound', 3],
  ['IsLowerBound', 3],
  ['IsBoundedAbove', 2],
  ['IsBoundedBelow', 2],
  ['IsGreatest', 3],
  ['IsLeast', 3],
  ['IsSupremum', 3],
  ['IsInfimum', 3],
  ['sup', 2],
  ['inf', 2],
  ['max', 3],
  ['min', 3],
  ['IsDense', 1],
  ['HasLubProperty', 1],
] as const)('offers %s in completion with arity %d', (name, arity) => {
  const items = buildSymbolCompletionItems(symbols, new Map(), {})
  const item = items.find(candidate => candidate.insertionSpelling === name)
  expect(item).toBeDefined()
  expect(createSymbolNode(item!.symbol).children).toHaveLength(arity)
})

it.each(['ja', 'en'] as const)('shows names and descriptions for the public order entities in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(273)
  const singleton = fixture.copy.filter(row => row.en === 'Order examples: Total order on a singleton')
  expect(singleton.map(row => row.ja)).toEqual(['全順序:一点集合の全関係', '全順序:一点集合の全関係'])
  for (const row of fixture.copy) {
    const copy = publicSetCopy(row.id)
    expect(copy?.name).toBe(row[language])
    if (row.ja.startsWith('上に有界:')) expect(row.en).toMatch(/^Bounded above: /)
    if (row.ja.startsWith('下に有界:')) expect(row.en).toMatch(/^Bounded below: /)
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
