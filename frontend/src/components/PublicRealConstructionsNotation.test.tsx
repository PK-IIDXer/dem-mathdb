import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import katex from 'katex'
import { afterEach, expect, it } from 'vitest'
import type { Symbol } from '../api/types'
import { setLanguage } from '../i18n/language'
import { publicSetCopy } from '../i18n/translate'
import fixture from '../test/fixtures/public-real-constructions.json'
import { buildSymbolCompletionItems, createSymbolNode, renderLatex, serialize, tokensToTree } from './FormulaEditor/model'

const symbols = fixture.symbols as Symbol[]
const byId = new Map(symbols.map(symbol => [symbol.id, symbol]))

afterEach(() => setLanguage('ja'))

it('pins the real constructions notation fixture', () => {
  expect(createHash('sha256').update(readFileSync('src/test/fixtures/public-real-constructions.json')).digest('hex'))
    .toBe('edf7c796229d1875fcfcbc1b889592badff88f477b2935a21126c2c2e92153d6')
})

it.each(fixture.samples)('round-trips and renders $text', ({ text, tokens }) => {
  const parsed = tokensToTree(tokens, byId)
  expect(parsed.ok).toBe(true)
  expect(serialize(parsed.tree)?.tokens.map(t => ({
    symbol_id: t.symbol_id ?? null, de_bruijn_index: t.de_bruijn_index ?? null,
  }))).toEqual(tokens)
  const latex = renderLatex(parsed.tree, byId)
  expect(katex.renderToString(latex, { throwOnError: true })).toContain('katex')
  if (text === 'RealCut(x)') expect(latex).toBe('\\mathsf{Cut}\\left(x\\right)')
  if (text === 'RealCut(x) ∈ DedCuts') expect(latex).toContain('\\mathsf{Ded}')
  if (text === 'ev(DedEval, RealCut(x)) = x') expect(latex).toContain('\\Phi_{\\mathsf{Ded}}')
  if (text === '{}(x) ∈ WeierSets') expect(latex).toContain('\\mathsf{Wei}')
  if (text === 'x ∈ RatUpper({}(x))') expect(latex).toContain('\\mathsf{UB}_{\\mathbb{Q}}')
  if (text === 'WeierEq') expect(latex).toBe('\\mathsf{Eq}_{\\mathsf{Wei}}')
  if (text === 'WeierLe') expect(latex).toBe('\\mathsf{Le}_{\\mathsf{Wei}}')
  if (text === 'ev(WeierEval, {}(x)) = ev(ιℝ, x)') expect(latex).toContain('\\Phi_{\\mathsf{Wei}}')
  if (text === 'x ∈ MonoSeqs') expect(latex).toContain('\\mathsf{Mon}')
  if (text === 'MonoEq') expect(latex).toBe('\\mathsf{Eq}_{\\mathsf{Mon}}')
  if (text === 'MonoLe') expect(latex).toBe('\\mathsf{Le}_{\\mathsf{Mon}}')
  if (text === 'ev(MonoEval, x)') expect(latex).toContain('\\Phi_{\\mathsf{Mon}}')
  if (text === 'PrefixMax(x)') expect(latex).toBe('\\mathsf{Pmax}\\left(x\\right)')
  if (text === 'PrefixMin(x)') expect(latex).toBe('\\mathsf{Pmin}\\left(x\\right)')
  if (text === 'GridUp(r)') expect(latex).toBe('\\mathsf{G}^{+}\\left(r\\right)')
  if (text === 'GridLow(r)') expect(latex).toBe('\\mathsf{G}^{-}\\left(r\\right)')
  if (text === 'IntLeft(x)') expect(latex).toBe('\\mathsf{L}\\left(x\\right)')
  if (text === 'IntRight(x)') expect(latex).toBe('\\mathsf{U}\\left(x\\right)')
  if (text === 'IntEval') expect(latex).toBe('\\Phi_{\\mathsf{Nest}}')
  if (text === 'DedLe') expect(latex).toBe('\\mathsf{Le}_{\\mathsf{Ded}}')
  if (text.startsWith('QuotLe(')) expect(latex).toContain('\\mathsf{QLe}')
  if (text.startsWith('RealLift(')) expect(latex).toContain('\\mathsf{Lift}')
  if (text.endsWith('Rat')) expect(latex).toBe('\\iota_{\\mathsf{' + text.slice(0, -3) + '}}')
  if (text === 'IntLe' || text === 'IntEq' || text === 'x ∈ IntSeqs') expect(latex).toContain('\\mathsf{Nest}')
  if (text === 'lim(ℝ, a)') expect(latex).toBe('\\lim_{n\\to\\infty}^{\\mathbb{R}}\\left(a\\right)_{n}')
  if (text === 'IsConvergentSeq(x, F)') expect(latex).toContain('ConvergesIn')
})

it.each([
  ['lim', 2], ['IsConvergentSeq', 2], ['RealCut', 1], ['DedCuts', 0], ['DedEval', 0],
  ['WeierSets', 0], ['RatUpper', 1], ['WeierEq', 0], ['WeierLe', 0], ['WeierEval', 0],
  ['MonoSeqs', 0], ['MonoEq', 0], ['MonoLe', 0], ['MonoEval', 0],
  ['PrefixMax', 1], ['PrefixMin', 1], ['GridUp', 1], ['GridLow', 1],
  ['IntLeft', 1], ['IntRight', 1], ['IntSeqs', 0], ['IntEq', 0], ['IntLe', 0], ['IntEval', 0],
  ['QuotLe', 3], ['RealLift', 3], ['DedLe', 0], ['DedRat', 0], ['WeierRat', 0], ['MonoRat', 0], ['IntRat', 0],
] as const)('offers %s with %i arguments', (name, arity) => {
  const item = buildSymbolCompletionItems(symbols, new Map(), {}).find(i => i.insertionSpelling === name)
  expect(createSymbolNode(item!.symbol).children).toHaveLength(arity)
})

it.each(['ja', 'en'] as const)('labels the new definitions and proofs in %s', language => {
  setLanguage(language)
  expect(fixture.copy).toHaveLength(657)
  for (const row of fixture.copy) {
    const copy = publicSetCopy(row.id)
    expect(copy?.name).toBe(row[language])
    expect(copy?.description.trim()).toBeTruthy()
  }
})
