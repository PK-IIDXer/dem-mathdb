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
import fixture from '../test/fixtures/public-fields.json'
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
  if (!sample) throw new Error('Missing field formula: ' + text)
  return sample
}

function latexOf(text: string) {
  const parsed = tokensToTree(sampleFor(text).tokens, byId)
  expect(parsed.ok, text).toBe(true)
  return renderLatex(parsed.tree, byId)
}

it.each(['ja', 'en'] as const)('renders and serializes the field and localization formulas in %s', language => {
  setLanguage(language)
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
})

it('renders localization, fraction field, and parenthesized nonzero denominator', () => {
  const [domain, field, multSubset, loc, locNonZero, frac, locMap, locClass] = fixture.display.map(latexOf)
  expect(domain).toBe('R \\mathrel{\\mathsf{IsIntegralDomain}}')
  expect(field).toBe('F \\mathrel{\\mathsf{IsField}}')
  expect(multSubset).toBe('S \\mathrel{\\mathsf{IsMultSubsetOf}} R')
  expect(loc).toBe('S^{-1} R')
  expect(locNonZero).toBe('\\left(\\left\\|R\\right\\|^{\\neq 0_{R}}\\right)^{-1} R')
  expect(frac).toBe('\\operatorname{Frac}\\left(R\\right)')
  expect(locMap).toBe('\\iota_{R, S}\\left(x\\right)')
  expect(locClass).toContain('\\left[\\langle a,s\\rangle\\right]_{{\\approx}_{R, S}}')
})

it.each([
  ['IsIntegralDomain', 1],
  ['IsField', 1],
  ['IsMultSubset', 2],
  ['LocRel', 2],
  ['LocAdd', 2],
  ['LocMul', 2],
  ['Loc', 2],
  ['LocMap', 2],
  ['NonZero', 1],
  ['Frac', 1],
] as const)('offers %s in completion with arity %d', (name, arity) => {
  const items = buildSymbolCompletionItems(symbols, new Map(), {})
  const item = items.find(candidate => candidate.insertionSpelling === name)
  expect(item).toBeDefined()
  expect(createSymbolNode(item!.symbol).children).toHaveLength(arity)
})

it.each(['ja', 'en'] as const)('shows names and descriptions for the public field entities in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(290)
  for (const row of fixture.copy) {
    const copy = publicSetCopy(row.id)
    expect(copy?.name).toBe(row[language])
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
