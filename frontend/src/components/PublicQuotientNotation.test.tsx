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
import fixture from '../test/fixtures/public-quotients.json'
import { FormulaEditor } from './FormulaEditor/FormulaEditor'
import { renderLatex, serialize, tokensToTree } from './FormulaEditor/model'
import { Latex } from './Latex'

const symbols = fixture.symbols as Symbol[]
const lookup = new Map(symbols.map(symbol => [symbol.id, symbol]))
afterEach(() => { cleanup(); vi.restoreAllMocks(); setLanguage('ja') })

function latexFor(text: string) {
  const sample = fixture.samples.find(row => row.text === text)!
  const parsed = tokensToTree(sample.tokens, lookup)
  expect(parsed.ok, text).toBe(true)
  const tokens = serialize(parsed.tree)?.tokens.map(token => ({
    symbol_id: token.symbol_id ?? null,
    de_bruijn_index: token.de_bruijn_index ?? null,
  }))
  expect(tokens, text).toEqual(sample.tokens)
  return renderLatex(parsed.tree, lookup)
}

it.each(fixture.samples.map(row => row.text))('renders %s with KaTeX', text => {
  const latex = latexFor(text)
  expect(latex).not.toContain('square')
  const view = render(<Latex>{latex}</Latex>)
  expect(view.container.querySelector('.katex-error')).toBeNull()
  expect(view.container.querySelector('.katex')).not.toBeNull()
})

it('groups linear quotients in nested expressions and separates indices', () => {
  expect(latexFor('Quot(X, R) × Quot(X, R)')).toBe(String.raw`\left(X / {\sim} R\right) \times \left(X / {\sim} R\right)`)
  expect(latexFor('Quot(X × Y, R)')).toBe(String.raw`\left(X \times Y\right) / {\sim} R`)
  expect(latexFor('Quot(Quot(X, R), R)')).toBe(String.raw`\left(X / {\sim} R\right) / {\sim} R`)
  expect(latexFor('Quot(X, KerRel(f, X))')).toBe(String.raw`X / {\sim} \mathsf{Eq}_{f, X}`)
  expect(latexFor('QuotMap(X × Y, R)')).toBe(String.raw`\pi_{X \times Y, R}`)
  expect(latexFor('ev(QuotMap(X, R), x)')).toBe(String.raw`\pi_{X, R}\left(x\right)`)
  expect(latexFor('QuotOp(Opr(G), Car(G), R)')).toBe(String.raw`\overline{\cdot_{G}}_{\left\|G\right\|, R}`)
})

it.each(['ja', 'en'] as const)('resolves names and descriptions by public ID in %s', language => {
  setLanguage(language)
  for (const row of fixture.copy) {
    const copy = publicSetCopy(row.id)
    expect(copy?.name).toBe(row[language])
    expect(copy?.description.trim()).toBeTruthy()
    expect(copy?.description.trim().replace(/[.。]$/, '')).not.toBe(copy?.name)
  }
})

it.each(fixture.editor)('round-trips %s through the formula editor', async text => {
  const sample = fixture.samples.find(row => row.text === text)!
  const parse = vi.spyOn(formulasApi, 'parse').mockResolvedValue({ tokens: sample.tokens, formula_id: null })
  const print = vi.spyOn(formulasApi, 'print').mockResolvedValue({ text })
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
