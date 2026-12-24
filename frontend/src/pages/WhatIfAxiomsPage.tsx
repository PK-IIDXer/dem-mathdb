import { useLanguage } from "../i18n/useLanguage"
import { t } from "../i18n/translate"
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { axiomsApi } from '../api/axioms'
import { ApiError } from '../api/client'
import { MAX_WHAT_IF_AXIOMS, whatIfApi } from '../api/whatIf'
import type { WhatIfAxiom, WhatIfTheorem } from '../api/types'
import { EntityBadge } from '../components/BetaIdentity'
import { usePageTitle } from '../hooks/usePageTitle'
import { isPublicId } from '../publicId'

// Amber and neutral colours only: red is reserved for real warnings, and here
// for request or input errors. The URL is the only copy of the selection.
export function WhatIfAxiomsPage() {
  useLanguage()

  const [searchParams, setSearchParams] = useSearchParams()
  const without = [...new Set(searchParams.getAll('without').map((value) => value.toLowerCase()))]
  const directOnly = searchParams.get('direct_only') === '1'
  usePageTitle(t('whatIfTitle'))

  const updateParams = (change: (params: URLSearchParams) => void) =>
    setSearchParams((previous) => {
      const next = new URLSearchParams(previous)
      change(next)
      return next
    })
  const setWithout = (ids: string[]) =>
    updateParams((params) => {
      params.delete('without')
      for (const id of ids) params.append('without', id)
    })
  const setDirectOnly = (value: boolean) =>
    updateParams((params) => {
      if (value) params.set('direct_only', '1')
      else params.delete('direct_only')
    })

  return (
    <div className="space-y-4">
      <div className="space-y-1 rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-950">
        <h2 className="text-lg font-semibold">{t('whatIfTitle')}</h2>
        <p className="text-sm">{t('whatIfNotice')}</p>
        <p className="text-sm">{t('whatIfLimits')}</p>
      </div>
      <WhatIfAxiomPicker without={without} onChange={setWithout} />
      {without.length === 0 ? (
        <p className="text-sm text-slate-500">{t('whatIfEmpty')}</p>
      ) : !without.every(isPublicId) ? (
        <p role="alert" className="text-sm text-red-700">{t('whatIfInvalidReference')}</p>
      ) : without.length > MAX_WHAT_IF_AXIOMS ? (
        <p role="alert" className="text-sm text-red-700">{t('whatIfTooManyAxioms', MAX_WHAT_IF_AXIOMS)}</p>
      ) : (
        <>
          {/* Outside the keyed results, so that toggling it keeps keyboard focus. */}
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={directOnly} onChange={(event) => setDirectOnly(event.target.checked)} />
            {t('whatIfDirectOnly')}
          </label>
          <WhatIfResults
            key={`${without.join(',')}|${directOnly}`}
            without={without}
            directOnly={directOnly}
          />
        </>
      )}
    </div>
  )
}

function WhatIfAxiomPicker({ without, onChange }: { without: string[]; onChange: (ids: string[]) => void }) {
  useLanguage()

  const { data: axioms = [], error } = useQuery({ queryKey: ['axioms'], queryFn: () => axiomsApi.list() })
  const [choice, setChoice] = useState('')
  const byId = new Map(axioms.map((axiom) => [axiom.public_id, axiom]))
  const candidates = axioms.filter((axiom) => axiom.definition_id == null && !without.includes(axiom.public_id))
  const full = without.length >= MAX_WHAT_IF_AXIOMS
  const canAdd = !full && candidates.some((axiom) => axiom.public_id === choice)

  return (
    <div className="space-y-2 rounded-lg border border-slate-200 p-4">
      {without.length > 0 && (
        <div>
          <div className="mb-1 text-xs text-slate-500">{t('whatIfSelected')}</div>
          <ul className="flex flex-wrap gap-2">
            {without.map((id) => {
              const name = byId.get(id)?.name ?? id
              return (
                <li key={id} className="flex items-center gap-1 rounded-full bg-slate-100 py-0.5 pl-3 pr-1 text-sm text-slate-800">
                  <span className="font-mono">{name}</span>
                  <button
                    type="button"
                    aria-label={t('whatIfRemoveAxiom', name)}
                    onClick={() => onChange(without.filter((other) => other !== id))}
                    className="rounded-full px-1.5 text-slate-500 hover:bg-slate-200 hover:text-slate-900"
                  >
                    ×
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
      )}
      {error && <p role="alert" className="text-sm text-red-700">{t('whatIfErrorAxiomsList')}</p>}
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          if (!canAdd) return
          onChange([...without, choice])
          setChoice('')
        }}
      >
        <label className="flex flex-col text-xs text-slate-500">
          {t('whatIfAddLabel')}
          <select
            value={choice}
            onChange={(event) => setChoice(event.target.value)}
            disabled={full}
            className="rounded border border-slate-300 px-2 py-1 text-sm text-slate-800 disabled:opacity-40"
          >
            <option value="" disabled>{t('whatIfAddPlaceholder')}</option>
            {candidates.map((axiom) => (
              <option key={axiom.public_id} value={axiom.public_id}>
                {axiom.name} ({axiom.namespace_name})
              </option>
            ))}
          </select>
        </label>
        <button
          type="submit"
          disabled={!canAdd}
          className="rounded bg-indigo-600 px-3 py-1.5 text-sm text-white disabled:opacity-40"
        >
          {t('whatIfAddButton')}
        </button>
      </form>
    </div>
  )
}

function errorMessage(error: Error): string {
  if (!(error instanceof ApiError)) return t('whatIfErrorNetwork')
  const code = (error.body as { code?: unknown } | null)?.code
  if (code === 'what_if.axiom_not_found') return t('whatIfErrorNotFound')
  if (code === 'what_if.defining_axiom') return t('whatIfErrorDefining')
  return error.message
}

function WhatIfResults({ without, directOnly }: { without: string[]; directOnly: boolean }) {
  useLanguage()

  const [cursors, setCursors] = useState<(string | null)[]>([null])
  const cursor = cursors[cursors.length - 1]
  const { data, error, isPending, isFetching, isPlaceholderData, refetch } = useQuery({
    queryKey: ['what-if', 'axioms', { without, directOnly, cursor }],
    queryFn: ({ signal }) => whatIfApi.axioms({ without, directOnly, cursor }, signal),
    placeholderData: keepPreviousData,
    // Every request walks all proofs: no refetch on focus, no retry of answers.
    refetchOnWindowFocus: false,
    retry: (count, failure) => !(failure instanceof ApiError) && count < 2,
  })

  // No totals or list beside an error, but always a way out of the failed page.
  if (error) return (
    <div className="space-y-2">
      <p role="alert" className="text-sm text-red-700">{errorMessage(error)}</p>
      <div className="flex gap-2">
        <button
          type="button"
          disabled={isFetching}
          onClick={() => void refetch()}
          className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700 disabled:opacity-40"
        >
          {t('whatIfRetry')}
        </button>
        {cursors.length > 1 && (
          <button
            type="button"
            onClick={() => setCursors(cursors.slice(0, -1))}
            className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700"
          >
            {t('whatIfPrevious')}
          </button>
        )}
      </div>
    </div>
  )
  if (isPending) return <p role="status" className="text-sm text-slate-400">{t('BetaGettingStarted_109')}</p>

  const counts = data.theorem_counts
  const summary: [string, string | number][] = [
    [t('whatIfAffectedProofs'), `${data.affected_proof_count} / ${data.verified_proof_count}`],
    [t('whatIfAllProofs'), counts.all_proofs],
    [t('whatIfSomeProofs'), counts.some_proofs],
    [t('whatIfNone'), counts.none],
    [t('whatIfDirectCount'), data.direct_theorem_count],
  ]
  const emptyMessage =
    counts.all_proofs + counts.some_proofs === 0 ? t('whatIfNoAffected')
      : directOnly && data.direct_theorem_count === 0 ? t('whatIfNoDirect')
        : null

  return (
    <div className="space-y-4">
      <div>
        <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 rounded-lg border border-slate-200 p-4 text-sm">
          {summary.map(([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-slate-600">{label}</dt>
              <dd className="text-right font-semibold text-slate-900">{value}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-1 text-xs text-slate-500">{t('whatIfExcluded')}</p>
      </div>
      <section className="space-y-2" aria-busy={isPlaceholderData}>
        <h3 className="text-sm font-semibold text-slate-700">{t('whatIfAffectedList')}</h3>
        <p className="text-xs text-slate-500">{t('whatIfIndirectNote')}</p>
        {emptyMessage ? (
          <p className="text-sm text-slate-500">{emptyMessage}</p>
        ) : (
          <ul className="space-y-2">
            {data.items.map((item) => (
              <WhatIfTheoremRow key={item.theorem.id} item={item} without={data.without} />
            ))}
          </ul>
        )}
      </section>
      <div className="flex gap-2">
        <button
          type="button"
          disabled={cursors.length === 1 || isPlaceholderData}
          onClick={() => setCursors(cursors.slice(0, -1))}
          className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700 disabled:opacity-40"
        >
          {t('whatIfPrevious')}
        </button>
        <button
          type="button"
          disabled={!data.next_cursor || isPlaceholderData}
          onClick={() => setCursors([...cursors, data.next_cursor])}
          className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700 disabled:opacity-40"
        >
          {t('whatIfNext')}
        </button>
      </div>
    </div>
  )
}

function WhatIfTheoremRow({ item, without }: { item: WhatIfTheorem; without: WhatIfAxiom[] }) {
  useLanguage()

  const names = (ids: string[]) =>
    without.filter((axiom) => ids.includes(axiom.public_id)).map((axiom) => axiom.name).join(', ')

  return (
    <li className="rounded border border-slate-200 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span>
          <Link to={`/theorems/${item.theorem.public_id}`} className="text-indigo-700 hover:underline">
            {item.theorem.name}
          </Link>
          <EntityBadge namespace={item.theorem.namespace_name} />
        </span>
        {item.impact === 'all_proofs' ? (
          <span className="rounded bg-amber-200 px-1.5 py-0.5 text-xs font-semibold text-amber-950">
            {t('whatIfBadgeAll')}
          </span>
        ) : (
          <>
            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs font-semibold text-amber-900">
              {t('whatIfBadgeSome')}
            </span>
            <span className="text-xs text-slate-600">
              {t('whatIfProofRatio', item.affected_proof_count, item.verified_proof_count)}
            </span>
          </>
        )}
        <span className="rounded border border-slate-300 px-1.5 py-0.5 text-xs text-slate-700">
          {item.citation === 'direct' ? t('whatIfBadgeDirect') : t('whatIfBadgeIndirect')}
        </span>
      </div>
      {without.length > 1 && (
        <div className="mt-1 text-xs text-slate-500">
          {item.direct_axiom_public_ids.length > 0 && (
            <p>{t('whatIfDirectAxioms', names(item.direct_axiom_public_ids))}</p>
          )}
          {item.indirect_axiom_public_ids.length > 0 && (
            <p>{t('whatIfIndirectAxioms', names(item.indirect_axiom_public_ids))}</p>
          )}
        </div>
      )}
    </li>
  )
}
