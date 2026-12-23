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
import fixture from '../test/fixtures/public-integers.json'
import { FormulaEditor } from './FormulaEditor/FormulaEditor'
import { buildSymbolCompletionItems, createSymbolNode, renderLatex, serialize, tokensToTree } from './FormulaEditor/model'
import { Latex } from './Latex'

it('pins the integers notation fixture', () => {
  expect(createHash('sha256').update(readFileSync('src/test/fixtures/public-integers.json')).digest('hex'))
    .toBe('b2984c43eb03da95ff9d5fece7439a2d9343139e4f5b8acef0d98c1fcd9ca0fe')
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
  if (!sample) throw new Error('Missing integer formula: ' + text)
  return sample
}

function latexOf(text: string) {
  const parsed = tokensToTree(sampleFor(text).tokens, byId)
  expect(parsed.ok, text).toBe(true)
  return renderLatex(parsed.tree, byId)
}

it.each(['ja', 'en'] as const)('renders and serializes the integer formulas in %s', language => {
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

it('renders the classes, both multiplication graphs and the embedded sum', () => {
  const [equivalenceClass, multiplication, quotient, embeddedSum, integers] = fixture.display.map(latexOf)
  expect(equivalenceClass).toContain('\\left[')
  expect(equivalenceClass).toContain('\\langle a,b\\rangle')
  expect(equivalenceClass).toContain('{\\approx}_{\\left(\\omega')
  expect(multiplication).toBe('\\cdot_{\\mathbb{Z}}')
  expect(quotient).toContain('\\overline{\\mathrm{mul}_{\\omega \\times \\omega}}')
  expect(quotient).toContain('{\\approx}_{\\left(\\omega')
  expect(embeddedSum).toBe('\\iota_{\\mathbb{Z}}\\left(n\\right) +_{\\mathbb{Z}} \\iota_{\\mathbb{Z}}\\left(m\\right)')
  expect(integers).toBe('\\mathbb{Z}')
})

it('renders the natural and integer order notation', () => {
  expect(latexOf('LeqN')).toBe('\\mathrm{Leq}_{\\omega}')
  expect(latexOf('ordN')).toBe('\\mathbb{N}')
  expect(latexOf('LeqZ')).toBe('\\mathrm{Leq}_{\\mathbb{Z}}')
  expect(latexOf('le(ℤ, x, y)')).toBe('x \\leq_{\\mathbb{Z}} y')
})

it.each(['LeqN', 'ordN', 'LeqZ', 'ZPairMul', 'ℤ', 'ιℤ'])('offers the nullary symbol %s in completion', name => {
  const items = buildSymbolCompletionItems(symbols, new Map(), {})
  const item = items.find(candidate => candidate.insertionSpelling === name)
  expect(item).toBeDefined()
  expect(createSymbolNode(item!.symbol).children).toHaveLength(0)
  expect(items.some(candidate => candidate.insertionSpelling === 'ZMul')).toBe(false)
})

it.each(['ja', 'en'] as const)('shows names and descriptions for the public entities in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(278)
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
