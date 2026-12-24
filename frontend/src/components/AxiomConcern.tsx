import { Link } from 'react-router-dom'
import type { AxiomConcern, Proof, Theorem } from '../api/types'
import {
  affectedTheoremCount,
  concernAnchor,
  concernIdsOf,
  concernPath,
  concernPickerLabel,
  concernProofMessage,
  concernStatusOf,
  isSetConcern,
  safeExternalUrl,
} from '../axiomConcernModel'
import { useAxiomConcerns } from '../hooks/useAxiomConcerns'
import { locale } from '../i18n/language'
import { t } from '../i18n/translate'
import { useLanguage } from '../i18n/useLanguage'

// Red is for real warnings about axioms; it never appears without the icon and
// words. None of these change a proof's or theorem's own status badge.
const WARNING_BOX = 'rounded border border-red-200 bg-red-50 px-3 py-2 text-red-900'
const LINK = 'underline hover:no-underline'

export function ConcernIcon() {
  return (
    <svg aria-hidden="true" data-concern-icon viewBox="0 0 20 20" fill="currentColor" className="inline-block h-4 w-4 shrink-0">
      <path fillRule="evenodd" d="M8.7 2.8a1.5 1.5 0 0 1 2.6 0l6.5 11.5a1.5 1.5 0 0 1-1.3 2.2h-13a1.5 1.5 0 0 1-1.3-2.2L8.7 2.8ZM9 7v4.5h2V7H9Zm0 6v2h2v-2H9Z" />
    </svg>
  )
}

/** One line for each concern affecting the proof. */
export function ProofConcernNotice({ proof }: { proof: Proof }) {
  useLanguage()

  const ids = concernIdsOf(proof)
  const { data: concerns = [] } = useAxiomConcerns(ids.length > 0)
  if (ids.length === 0) return null
  return (
    <ul className={`space-y-1 text-sm ${WARNING_BOX}`}>
      {ids.map((id) => {
        const concern = concerns.find((item) => item.public_id === id)
        return (
          <li key={id} className="flex items-start gap-2">
            <ConcernIcon />
            <span>
              <span className="font-semibold">{concernProofMessage(concern)}</span>{' '}
              <Link to={concernAnchor(id)} className={LINK}>{concern?.title ?? t('concernDetails')}</Link>
            </span>
          </li>
        )
      })}
    </ul>
  )
}

/** A card (`compact`) has one link; a detail page links every concern. No axiom
 * is named here, so the warning needs no further request to be complete. */
export function TheoremConcernNotice({ theorem, compact = false }: { theorem: Theorem; compact?: boolean }) {
  useLanguage()

  const status = concernStatusOf(theorem)
  const ids = concernIdsOf(theorem)
  const { data: concerns = [] } = useAxiomConcerns(!compact && status !== 'none' && ids.length > 0)
  if (status === 'none') return null
  const all = status === 'all_proofs'
  const links = compact || ids.length === 0
    ? [{ to: concernPath(ids), label: t('concernDetails') }]
    : ids.map((id) => ({
        to: concernAnchor(id),
        label: concerns.find((item) => item.public_id === id)?.title ?? t('concernDetails'),
      }))
  return (
    <div
      data-concern-status={status}
      className={`flex items-start gap-2 ${compact ? 'text-xs' : 'text-sm'} ${all ? WARNING_BOX : 'text-red-800'}`}
    >
      <ConcernIcon />
      <span>
        <span className={all ? 'font-semibold' : undefined}>
          {all ? t('concernTheoremAll') : t('concernTheoremSome')}
        </span>
        {links.map((link) => (
          <Link key={link.to} to={link.to} className={`ml-2 ${LINK}`}>{link.label}</Link>
        ))}
      </span>
    </div>
  )
}

/** Above a theorem list: how many of the shown theorems are affected. */
export function ConcernListBanner({ theorems }: { theorems: Theorem[] }) {
  useLanguage()

  const affected = affectedTheoremCount(theorems)
  if (affected === 0) return null
  return (
    <div className={`flex items-center gap-2 text-sm ${WARNING_BOX}`}>
      <ConcernIcon />
      <span>{t('concernListBanner', theorems.length, affected)}</span>
      <Link to="/axiom-concerns" className={LINK}>{t('concernDetails')}</Link>
    </div>
  )
}

/** The warning next to a theorem offered for use. It never blocks the choice. */
export function ConcernPickerMark({ theorem }: { theorem: Theorem }) {
  useLanguage()

  const label = concernPickerLabel(theorem)
  if (label == null) return null
  return (
    <span className="ml-2 inline-flex items-center gap-1 text-xs text-red-800">
      <ConcernIcon />
      {label}
    </span>
  )
}

export function ConcernSourceLink({ url }: { url: string }) {
  const href = safeExternalUrl(url)
  return href == null
    ? <span className="break-all">{url}</span>
    : <a href={href} target="_blank" rel="noopener noreferrer" className={`break-all text-indigo-700 ${LINK}`}>{url}</a>
}

/** The recorded content of one concern. All of it is rendered as text. */
export function ConcernFacts({ concern }: { concern: AxiomConcern }) {
  useLanguage()

  const raised = new Date(concern.raised_at).toLocaleDateString(locale(), { timeZone: 'UTC' })
  return (
    <div className="space-y-2 text-sm text-slate-700">
      {concern.description && <p className="whitespace-pre-wrap">{concern.description}</p>}
      <div>
        <div className="text-xs text-slate-500">{t('concernAxioms')}</div>
        <ul>
          {concern.axioms.map((axiom) => (
            <li key={axiom.public_id}>
              <Link to={`/axioms/${axiom.public_id}`} className="text-indigo-700 hover:underline">{axiom.name}</Link>
              <span className="ml-2 text-xs text-slate-500">{axiom.namespace_name}</span>
            </li>
          ))}
        </ul>
      </div>
      <p className="text-xs text-slate-500">{t('concernRaisedAt', raised)}</p>
      {concern.source_url && (
        <p className="text-xs">
          <span className="mr-2 text-slate-500">{t('concernSource')}</span>
          <ConcernSourceLink url={concern.source_url} />
        </p>
      )}
    </div>
  )
}

/** Every active concern containing this axiom. A failed request is reported,
 * or one still running is reported, so that neither can pass for "no concern". */
export function AxiomConcernBanner({ axiomPublicId }: { axiomPublicId: string }) {
  useLanguage()

  const { data, isError } = useAxiomConcerns()
  if (data === undefined) {
    return isError
      ? <p role="alert" className="text-sm text-red-700">{t('concernLoadError')}</p>
      : <p role="status" className="text-xs text-slate-500">{t('concernChecking')}</p>
  }
  return data
    .filter((concern) => concern.axioms.some((axiom) => axiom.public_id === axiomPublicId))
    .map((concern) => (
      <div key={concern.public_id} className={`space-y-2 ${WARNING_BOX}`}>
        <p className="flex items-center gap-2 font-semibold">
          <ConcernIcon />
          {isSetConcern(concern) ? t('concernAxiomSetBanner') : t('concernAxiomBanner')}
        </p>
        <p className="text-sm font-semibold">{concern.title}</p>
        <ConcernFacts concern={concern} />
        <Link to={concernAnchor(concern.public_id)} className={`text-sm ${LINK}`}>{t('concernDetails')}</Link>
      </div>
    ))
}
