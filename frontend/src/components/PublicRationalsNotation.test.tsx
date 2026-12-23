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
import fixture from '../test/fixtures/public-rationals.json'
import { FormulaEditor } from './FormulaEditor/FormulaEditor'
import { buildSymbolCompletionItems, createSymbolNode, renderLatex, serialize, tokensToTree } from './FormulaEditor/model'
import { Latex } from './Latex'

it('pins the rationals notation fixture', () => {
  expect(createHash('sha256').update(readFileSync('src/test/fixtures/public-rationals.json')).digest('hex'))
    .toBe('29b728c66c00f58b5e46f8866ea7818d825bb8e8cb440d024915756b5f4a9889')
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
  if (!sample) throw new Error('Missing rational formula: ' + text)
  return sample
}

function latexOf(text: string) {
  const parsed = tokensToTree(sampleFor(text).tokens, byId)
  expect(parsed.ok, text).toBe(true)
  return renderLatex(parsed.tree, byId)
}

it.each(['ja', 'en'] as const)('renders and serializes the rational formulas in %s', language => {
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
}, 15_000)

it('renders the rationals, embedding, field predicate, and non-inclusion', () => {
  const [rat, embed, isField, hom, nonIncZ, nonIncN] = fixture.display.map(latexOf)
  expect(rat).toBe('\\mathbb{Q}')
  expect(embed).toBe('\\iota_{\\mathbb{Q}}\\left(x\\right)')
  expect(isField).toBe('\\mathbb{Q} \\mathrel{\\mathsf{IsField}}')
  expect(hom).toBe('\\iota_{\\mathbb{Q}} \\mathrel{\\mathsf{IsRingHomFrom}} \\mathbb{Z} \\mathrel{\\mathsf{To}} \\mathbb{Q}')
  expect(nonIncZ).toBe('\\neg\\left(\\left\\|\\mathbb{Z}\\right\\| \\subset \\left\\|\\mathbb{Q}\\right\\|\\right)')
  expect(nonIncN).toBe('\\neg\\left(\\omega \\subset \\left\\|\\mathbb{Q}\\right\\|\\right)')
})

it('renders absolute value, order, and the upper-bound characterization', () => {
  expect(latexOf('abs(ℚ, x)')).toBe('\\left|x\\right|_{\\mathbb{Q}}')
  expect(latexOf('le(ℚ, x, y)')).toBe('x \\leq_{\\mathbb{Q}} y')
  const upperBound = latexOf(fixture.display[fixture.display.length - 1])
  expect(upperBound).toContain('\\mathsf{IsBoundedAboveIn}')
  expect(upperBound).toContain('\\subset')
  expect(upperBound).toContain('\\leq_{\\mathbb{Q}}')
})

it.each([
  ['ℚ', 0],
  ['ιℚ', 0],
] as const)('offers %s in completion with arity %d', (name, arity) => {
  const items = buildSymbolCompletionItems(symbols, new Map(), {})
  const item = items.find(candidate => candidate.insertionSpelling === name)
  expect(item).toBeDefined()
  expect(createSymbolNode(item!.symbol).children).toHaveLength(arity)
})

it.each(['ja', 'en'] as const)('shows names and descriptions for the public rational entities in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(162)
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
