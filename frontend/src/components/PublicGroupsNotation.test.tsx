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

const quotientSymbols = new Set(symbols.filter(symbol =>
  ['Cos', 'QuotGroup', 'IsGroupIso', 'Res'].includes(symbol.name),
).map(symbol => symbol.id))
const hasQuotientSymbol = (sample: (typeof fixture.samples)[number]) =>
  sample.tokens.some(token => token.symbol_id !== null && quotientSymbols.has(token.symbol_id))
const renderingCases = (['ja', 'en'] as const).flatMap(language => [
  { language, branch: 'group', samples: fixture.samples.filter(sample => !hasQuotientSymbol(sample)) },
  { language, branch: 'quotient group', samples: fixture.samples.filter(hasQuotientSymbol) },
])

it.each(renderingCases)('renders $branch conclusions and serializes their input in $language', ({ language, samples }) => {
  setLanguage(language)
  for (const sample of samples) {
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
}, 30_000)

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
  expect(fixture.copy).toHaveLength(223)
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
  'ev(GrMap(M), x)',
  'EqClass(GrRel(M), ⟨,⟩(a, b))',
  "y ∈ EqClass(Cos(N, G), x) ↔ (∃ n. (n ∈ N ∧ y = op(G, x, n)))",
  "op(QuotGroup(G, N), EqClass(Cos(N, G), x), EqClass(Cos(N, G), y)) = EqClass(Cos(N, G), op(G, x, y))",
  "∃! g. (IsGroupIso(g, QuotGroup(G, Ker(f, G, H)), H) ∧ (∀ x. (x ∈ Car(G) → ev(g, EqClass(Cos(Ker(f, G, H), G), x)) = ev(f, x))))",
  "∃! g. (IsGroupIso(g, QuotGroup(G, Ker(f, G, H)), Res(H, Image(f, Car(G)))) ∧ (∀ x. (x ∈ Car(G) → ev(g, EqClass(Cos(Ker(f, G, H), G), x)) = ev(f, x))))",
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

it('shows the quotient, its operations, the projection, and the restricted target', () => {
  expect(latexOf('QuotGroup(G, N)')).toBe(String.raw`G /_{\mathrm{group}} N`)
  expect(latexOf('Car(QuotGroup(G, N))')).toBe(String.raw`\left\|G /_{\mathrm{group}} N\right\|`)
  expect(latexOf('QuotGroup(QuotGroup(G, N), S)')).toBe(String.raw`\left(G /_{\mathrm{group}} N\right) /_{\mathrm{group}} S`)
  expect(latexOf('QuotGroup(G, N × S)')).toBe(String.raw`G /_{\mathrm{group}} \left(N \times S\right)`)
  expect(latexOf('QuotGroup(G, Ker(f, G, H))')).toBe(String.raw`G /_{\mathrm{group}} \operatorname{Ker}\left(f \colon G \to H\right)`)
  expect(latexOf('QuotGroup(G, {}(unit(G)))')).toBe(String.raw`G /_{\mathrm{group}} \{\mathrm{e}_{G}\}`)
  expect(latexOf('op(QuotGroup(G, N), EqClass(Cos(N, G), x), EqClass(Cos(N, G), y))')).toBe(
    String.raw`\left[x\right]_{{\equiv}_{N}^{G}} \cdot_{G /_{\mathrm{group}} N} \left[y\right]_{{\equiv}_{N}^{G}}`,
  )
  expect(latexOf('unit(QuotGroup(G, N))')).toBe(String.raw`\mathrm{e}_{G /_{\mathrm{group}} N}`)
  expect(latexOf('inv(QuotGroup(G, N), c)')).toBe(String.raw`c^{-1}_{G /_{\mathrm{group}} N}`)
  expect(latexOf('Quot(Car(G), Cos(N, G))')).toBe(String.raw`\left\|G\right\| / {\sim} {\equiv}_{N}^{G}`)
  expect(latexOf('ev(QuotMap(Car(G), Cos(N, G)), x)')).toBe(String.raw`\pi_{\left\|G\right\|, {\equiv}_{N}^{G}}\left(x\right)`)
  expect(latexOf('Car(Res(H, S))')).toBe(String.raw`\left\|H \restriction_{\mathrm{group}} S\right\|`)
  expect(latexOf('IsGroupIso(g, QuotGroup(G, Ker(f, G, H)), Res(H, Image(f, Car(G))))')).toContain(
    String.raw`\mathrel{\mathsf{To}} \left(H \restriction_{\mathrm{group}} \operatorname{Image}\left(f, \left\|G\right\|\right)\right)`,
  )
})


it('renders the group completion notation with nested arguments', () => {
  expect(latexOf('GrRel(M)')).toBe('{\\approx}_{M}')
  expect(latexOf('GrOp(M)')).toBe('{\\cdot}_{M \\times M}')
  expect(latexOf('Groth(M)')).toBe('\\operatorname{Gr}\\left(M\\right)')
  expect(latexOf('ev(GrMap(M), x)')).toBe('\\iota_{M}\\left(x\\right)')
  expect(latexOf('EqClass(GrRel(M), ⟨,⟩(a, b))')).toContain('_{{\\approx}_{M}}')
})

it('offers the completion symbols in the formula editor', () => {
  const completion = buildSymbolCompletionItems(symbols, new Map(), {})
  for (const spelling of ['GrRel', 'GrOp', 'Groth', 'GrMap']) {
    const item = completion.find(candidate => candidate.insertionSpelling === spelling)
    expect(item).toBeDefined()
    expect(createSymbolNode(item!.symbol).children).toHaveLength(1)
  }
})
