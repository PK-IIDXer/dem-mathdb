/** Pure helpers for showing axiom concerns. Screens read the concern fields
 * only through these: a response from before the fields existed (an old static
 * snapshot, a half-finished deployment) must not break a page. */
import type { AxiomConcern, ConcernStatus, Proof, Theorem } from './api/types'
import { t } from './i18n/translate'

export const concernIdsOf = (item: Theorem | Proof): string[] => item.concern_ids ?? []

export const concernStatusOf = (theorem: Theorem): ConcernStatus => theorem.concern_status ?? 'none'

/** A concern about two or more axioms is about using them together. */
export const isSetConcern = (concern: AxiomConcern) => concern.axioms.length > 1

export function concernAxiomNames(concern: AxiomConcern): string {
  const names = concern.axioms.map((axiom) => t('concernQuotedName', axiom.name))
  return names.length === 0 ? '' : names.reduce((joined, name) => t('concernNameJoin', joined, name))
}

/** The warning for one affected proof. Without the concern's content (still
 * loading, failed, or no longer listed) the warning stays, unnamed. */
export function concernProofMessage(concern: AxiomConcern | undefined): string {
  if (!concern || concern.axioms.length === 0) return t('concernProofUnknown')
  return isSetConcern(concern)
    ? t('concernProofSet', concernAxiomNames(concern))
    : t('concernProofSingle', concernAxiomNames(concern))
}

export const concernAnchor = (concernId: string) => `/axiom-concerns#${concernId}`

/** A card links to its concern when there is exactly one, else to the list. */
export const concernPath = (concernIds: string[]) =>
  concernIds.length === 1 ? concernAnchor(concernIds[0]) : '/axiom-concerns'

/** The mark for each axiom of the concerns that affect one proof. Concerns that
 * do not affect it are ignored, even when they name an axiom the proof uses.
 * A concern about the axiom alone wins over one about a combination. */
export function concernAxiomMarks(concernIds: string[], concerns: AxiomConcern[]) {
  const marks = new Map<string, 'single' | 'set'>()
  for (const concern of concerns) {
    if (!concernIds.includes(concern.public_id)) continue
    for (const axiom of concern.axioms) {
      if (marks.get(axiom.public_id) === 'single') continue
      marks.set(axiom.public_id, isSetConcern(concern) ? 'set' : 'single')
    }
  }
  return marks
}

export function concernPickerLabel(theorem: Theorem): string | null {
  const status = concernStatusOf(theorem)
  if (status === 'none') return null
  return status === 'all_proofs' ? t('concernPickerAll') : t('concernPickerSome')
}

/** `<option>` can show neither colour nor icon, so the warning is text. */
export function concernPickerSuffix(theorem: Theorem): string {
  const label = concernPickerLabel(theorem)
  return label == null ? '' : ` — ${label}`
}

export const affectedTheoremCount = (theorems: Theorem[]) =>
  theorems.filter((theorem) => concernStatusOf(theorem) !== 'none').length

/** The URL if it may become a link: a parsable http(s) address, nothing else. */
export function safeExternalUrl(url: string): string | null {
  try {
    const { protocol } = new URL(url)
    return protocol === 'http:' || protocol === 'https:' ? url : null
  } catch {
    return null
  }
}
