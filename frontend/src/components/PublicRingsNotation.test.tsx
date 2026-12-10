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
import fixture from '../test/fixtures/public-rings.json'
import { FormulaEditor } from './FormulaEditor/FormulaEditor'
import { Latex } from './Latex'
import {
  buildSymbolCompletionItems, createSymbolNode, renderLatex, serialize, tokensToTree,
} from './FormulaEditor/model'

const symbols = fixture.symbols as Symbol[]
const byId = new Map(symbols.map(symbol => [symbol.id, symbol]))
afterEach(() => { cleanup(); vi.restoreAllMocks(); setLanguage('ja') })

function latexOf(text: string) {
  const sample = fixture.samples.find(candidate => candidate.text === text)
  expect(sample, text).toBeDefined()
  const parsed = tokensToTree(sample!.tokens, byId)
  expect(parsed.ok, text).toBe(true)
  return renderLatex(parsed.tree, byId)
}

it.each(['ja', 'en'] as const)('renders the ring conclusions and serializes their input in %s', language => {
  setLanguage(language)
  for (const sample of fixture.samples) {
    const parsed = tokensToTree(sample.tokens, byId)
    expect(parsed.ok, sample.text).toBe(true)
    expect(serialize(parsed.tree)?.tokens.map(token => ({
      symbol_id: token.symbol_id ?? null,
      de_bruijn_index: token.de_bruijn_index ?? null,
    }))).toEqual(sample.tokens)
    const latex = renderLatex(parsed.tree, byId)
    expect(latex).not.toContain('square')
    const view = render(<Latex>{latex}</Latex>)
    expect(view.container.querySelector('.katex-error'), sample.text).toBeNull()
    expect(view.container.querySelector('.katex'), sample.text).not.toBeNull()
    view.unmount()
  }
})

it('groups nested addition, multiplication, negation and composition', () => {
  const [reduct, distribution, negativeFactor, negativeUnit, doubleNegative, carrier, composition, preservesZero] =
    fixture.display.map(latexOf)
  expect(reduct).toBe('\\left(\\left\\|R\\right\\|, +_{R}\\right) \\mathrel{\\mathsf{IsAbelianGroup}}')
  expect(distribution).toContain('x \\cdot_{R} \\left(y +_{R} z\\right)')
  expect(distribution).toContain('\\left(x \\cdot_{R} y\\right) +_{R} \\left(x \\cdot_{R} z\\right)')
  expect(negativeFactor).toContain('-_{R} x')
  expect(negativeFactor).toContain('-_{R} \\left(x \\cdot_{R} y\\right)')
  expect(negativeUnit).toContain('-_{R} \\mathrm{e}_{R}')
  expect(doubleNegative).toContain('-_{R} \\left(-_{R} x\\right)')
  expect(carrier).toContain('\\left(X, a, m\\right)')
  expect(composition).toContain('\\left(f')
  expect(composition).toContain('\\circ f\\right) \\mathrel{\\mathsf{IsRingHomFrom}}')
  expect(preservesZero).toBe('f\\left(0_{R}\\right) = 0_{S}')
})

it('offers addition, negation, zero and ring homomorphisms with their argument slots', () => {
  const completion = buildSymbolCompletionItems(symbols, new Map(), {})
  for (const [name, arity] of [['add', 3], ['neg', 2], ['zero', 1], ['IsRingHom', 3]] as const) {
    const item = completion.find(candidate => candidate.insertionSpelling === name)
    expect(item).toBeDefined()
    expect(createSymbolNode(item!.symbol).children).toHaveLength(arity)
  }
})

it.each(['ja', 'en'] as const)('shows the ring names and explanatory copy in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(161)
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

it.each([fixture.display[1], fixture.display[2], fixture.display[8], ...fixture.premises, ...fixture.kernelInput])('round-trips %s through the formula editor', async text => {
  const sample = fixture.samples.find(candidate => candidate.text === text)!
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

it('distinguishes ring notation from the group notation and groups nested terms', () => {
  const cases = fixture.kernelNotation.map(latexOf)
  expect(cases[0]).toBe(String.raw`I \mathrel{\mathsf{IsIdealOf}} R`)
  expect(cases[1]).toContain(String.raw`\operatorname{Ker}`)
  expect(cases[1]).toContain(String.raw`\mathrel{\mathsf{IsIdealOf}} R`)
  expect(cases[2]).toContain(String.raw`\mathrel{\mathsf{IsSubringOf}} S`)
  expect(cases[3]).toBe(String.raw`R /_{\mathrm{ring}} I`)
  expect(cases[4]).toBe(String.raw`\left\|R /_{\mathrm{ring}} I\right\|`)
  expect(cases[5]).toContain(String.raw`+_{R /_{\mathrm{ring}} I}`)
  expect(cases[6]).toBe(String.raw`0_{R /_{\mathrm{ring}} I}`)
  expect(cases[7]).toBe(String.raw`\mathrm{e}_{R /_{\mathrm{ring}} I}`)
  expect(cases[8]).toBe(String.raw`\left(R /_{\mathrm{ring}} I\right) /_{\mathrm{ring}} N`)
  expect(cases[9]).toContain(String.raw`\mathrel{\mathsf{IsRingIsoFrom}}`)
  expect(cases[9]).toContain(String.raw`\mathrel{\mathsf{To}} \left(S \restriction_{\mathrm{ring}}`)
  expect(cases[10]).toBe(String.raw`\left\|R \restriction_{\mathrm{ring}} S\right\|`)
  expect(cases[11]).toBe(String.raw`G /_{\mathrm{group}} N`)
  expect(cases[12]).toBe(String.raw`H \restriction_{\mathrm{group}} S`)
  expect(cases[13]).toBe(String.raw`\left(G /_{\mathrm{group}} N\right) /_{\mathrm{group}} N`)
  expect(cases[14]).toBe(String.raw`\left(R \restriction_{\mathrm{ring}} S\right) \restriction_{\mathrm{ring}} I`)
})
