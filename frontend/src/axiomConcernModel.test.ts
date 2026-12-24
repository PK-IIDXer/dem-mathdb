import { describe, expect, it } from 'vitest'
import type { AxiomConcern, Proof, Theorem } from './api/types'
import {
  affectedTheoremCount,
  concernAxiomMarks,
  concernAxiomNames,
  concernIdsOf,
  concernPath,
  concernPickerSuffix,
  concernProofMessage,
  concernStatusOf,
  safeExternalUrl,
} from './axiomConcernModel'
import { setLanguage } from './i18n/language'
import { en } from './i18n/messages/en'
import { ja } from './i18n/messages/ja'

function concern(id: string, ...axioms: string[]): AxiomConcern {
  return {
    public_id: id, title: id, description: null, source_url: null, raised_at: '2026-01-02T00:00:00Z',
    axioms: axioms.map((name) => ({ public_id: `axiom-${name}`, name, namespace_name: 'local' })),
  }
}
const theorem = (concern_status: Theorem['concern_status']) => ({ concern_status }) as Theorem

describe('F1: accessors on a response without the concern fields', () => {
  it('reads them as not affected', () => {
    expect(concernIdsOf({} as Proof)).toEqual([])
    expect(concernStatusOf({} as Theorem)).toBe('none')
    expect(concernPickerSuffix({} as Theorem)).toBe('')
  })
})

describe('F1: the wording', () => {
  it.each([
    ['ja', '「A」', '「A」「B」', ja],
    ['en', '“A”', '“A”, “B”', en],
  ] as const)('joins axiom names in %s and tells one axiom from a combination', (language, one, two, messages) => {
    setLanguage(language)
    expect(concernAxiomNames(concern('c', 'A'))).toBe(one)
    expect(concernAxiomNames(concern('c', 'A', 'B'))).toBe(two)
    expect(concernProofMessage(concern('c', 'A'))).toBe(messages.concernProofSingle(one))
    expect(concernProofMessage(concern('c', 'A', 'B'))).toBe(messages.concernProofSet(two))
    expect(concernProofMessage(undefined)).toBe(messages.concernProofUnknown)
    expect(concernPickerSuffix(theorem('all_proofs'))).toBe(` — ${messages.concernPickerAll}`)
    expect(concernPickerSuffix(theorem('some_proofs'))).toBe(` — ${messages.concernPickerSome}`)
    expect(concernPickerSuffix(theorem('none'))).toBe('')
  })

  it('links one concern to its section and several to the list', () => {
    expect(concernPath(['x'])).toBe('/axiom-concerns#x')
    expect(concernPath(['x', 'y'])).toBe('/axiom-concerns')
  })

  it('counts the affected theorems', () => {
    expect(affectedTheoremCount([theorem('none'), theorem('some_proofs'), theorem('all_proofs')])).toBe(2)
  })
})

describe('axiom marks', () => {
  const concerns = [concern('set', 'A', 'B'), concern('single', 'A'), concern('other', 'C')]

  it('marks only the axioms of concerns that affect the proof', () => {
    expect([...concernAxiomMarks(['single'], concerns)]).toEqual([['axiom-A', 'single']])
    expect([...concernAxiomMarks([], concerns)]).toEqual([])
  })

  it.each([
    [concerns],
    [[...concerns].reverse()],
  ])('prefers a concern about the axiom alone in either order', (ordered) => {
    const marks = concernAxiomMarks(['set', 'single'], ordered)
    expect(marks.get('axiom-A')).toBe('single')
    expect(marks.get('axiom-B')).toBe('set')
    expect(marks.has('axiom-C')).toBe(false)
  })
})

describe('F1: source URLs', () => {
  it.each(['http://example.org/a', 'https://example.org/a?b=1#c'])('accepts %s', (url) => {
    expect(safeExternalUrl(url)).toBe(url)
  })

  it.each([
    'javascript:alert(1)', 'JavaScript:alert(1)', ' javascript:alert(1)', 'data:text/html,x', 'ftp://example.org/',
    '//example.org/', 'example.org', 'https://', 'not a url', '',
  ])('does not link %j', (url) => {
    expect(safeExternalUrl(url)).toBeNull()
  })
})
