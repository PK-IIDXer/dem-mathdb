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
import fixture from '../test/fixtures/public-groups.json'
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

it.each(['ja', 'en'] as const)('renders the group conclusions and serializes their input in %s', language => {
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

it('groups nested products and inverses and displays homomorphisms', () => {
  expect(latexOf('inv(G, g)')).toBe('g^{-1}_{G}')
  expect(latexOf('inv(G, op(G, g, h))')).toBe('\\left(g \\cdot_{G} h\\right)^{-1}_{G}')
  expect(latexOf('inv(G, inv(G, g))')).toBe('\\left(g^{-1}_{G}\\right)^{-1}_{G}')
  expect(latexOf('IsInvertible(S, g)')).toBe('g \\mathrel{\\mathsf{IsInvertibleOf}} S')
  expect(latexOf('IsGroup(G)')).toBe('G \\mathrel{\\mathsf{IsGroup}}')
  expect(latexOf('IsGroupHom(f, G, H)')).toBe('f \\mathrel{\\mathsf{IsGroupHomFrom}} G \\mathrel{\\mathsf{To}} H')
  expect(latexOf('ev(f, op(G, x, y))')).toBe('f\\left(x \\cdot_{G} y\\right)')
})

it('displays subgroups, conjugates, and kernels with all arguments', () => {
  expect(latexOf('IsSubgroup(S, G)')).toBe('S \\mathrel{\\mathsf{IsSubgroupOf}} G')
  expect(latexOf('IsSubgroup(Ker(f, G, H), G)')).toContain(
    '\\operatorname{Ker}\\left(f \\colon G \\to H\\right) \\mathrel{\\mathsf{IsSubgroupOf}} G',
  )
  expect(latexOf('op(G, op(G, g, n), inv(G, g)) ∈ N')).toContain('\\left(g \\cdot_{G} n\\right)')
  expect(latexOf('Ker(Car(G) × {}(unit(H)), G, H) = Car(G)')).toContain('\\times')
  expect(latexOf('Ker(id(Car(G)), G, G) = {}(unit(G))')).toContain('\\operatorname{id}_{\\left\\|G\\right\\|}')
  expect(latexOf('IsSubgroup({}(unit(G)), G)')).toContain('\\{\\mathrm{e}_{G}\\}')
})

it('offers inv, IsGroupHom and Ker with their argument slots', () => {
  const completion = buildSymbolCompletionItems(symbols, new Map(), {})
  for (const [name, arity] of [['inv', 2], ['IsGroupHom', 3], ['Ker', 3]] as const) {
    const item = completion.find(candidate => candidate.insertionSpelling === name)
    expect(item).toBeDefined()
    expect(createSymbolNode(item!.symbol).children).toHaveLength(arity)
  }
})

it.each(['ja', 'en'] as const)('shows the group names and explanatory copy in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(76)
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

it.each([
  'ev(f, inv(G, g)) = inv(H, ev(f, g))',
  'IsGroupHom(f′ ∘ f, G, K)',
  'inv(G, op(G, g, h)) = op(G, inv(G, h), inv(G, g))',
  '(x ∈ Ker(f, G, H) ↔ (x ∈ Car(G) ∧ ev(f, x) = unit(H)))',
  'IsNormalSubgroup(Ker(f, G, H), G)',
  '(∀ x. ∀ y. (x ∈ Car(G) → (y ∈ Car(G) → (ev(f, x) = ev(f, y) → x = y))))',
  '(∀ x. ∀ y. (x ∈ S → (y ∈ S → op(G, x, inv(G, y)) ∈ S)))',
])('round-trips %s through the formula editor', async text => {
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
