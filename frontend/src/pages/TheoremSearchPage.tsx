import { useLanguage } from "../i18n/useLanguage"
import { t } from "../i18n/translate"
import { EntityBadge } from '../components/BetaIdentity'
import { usePageTitle } from '../hooks/usePageTitle'
import { memo, useCallback, useEffect, useState } from 'react'
import { useNavigate, useSearchParams, type NavigateFunction } from 'react-router-dom'
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { tagsApi } from '../api/tags'
import { theoremsApi } from '../api/theorems'
import type { Theorem } from '../api/types'
import { TheoremStatementPreview, theoremFormulaIds } from '../components/TheoremStatementPreview'
import { SearchFilterBar } from '../components/SearchFilterBar'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { usePrimeFormulas } from '../hooks/useFormulaLatex'
import { hasPassedExternalCheck, theoremValidationCounts } from '../externalChecks'
import { ConcernListBanner, TheoremConcernNotice } from '../components/AxiomConcern'
import { concernStatusOf } from '../axiomConcernModel'

/** How long the search box must stay unchanged before a theorem request is sent. */
export const SEARCH_DEBOUNCE_MS = 300

const NO_THEOREMS: Theorem[] = []

function parseTagIds(value: string | null): number[] {
  if (!value) return []
  return value
    .split(',')
    .map(Number)
    .filter((id) => !Number.isNaN(id))
}

const STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: '', get label() { return t("TheoremSearchPage_795") } },
  { value: 'conjecture', get label() { return t("DependencyGraph_125") } },
  { value: 'proven', get label() { return t("DependencyGraph_126") } },
]

const STATUS_BADGE: Record<string, string> = {
  conjecture: 'bg-slate-200 text-slate-700',
  proven: 'bg-green-100 text-green-800',
}

const STATUS_LABEL: Record<string, string> = {
  get conjecture() { return t("DependencyGraph_125") },
  get proven() { return t("DependencyGraph_126") },
}

export function TheoremSearchPage() {
  useLanguage()

  usePageTitle(t("TheoremSearchPage_800"))
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()

  const [search, setSearch] = useState(() => searchParams.get('q') ?? '')
  const [selectedTagIds, setSelectedTagIds] = useState<number[]>(() => parseTagIds(searchParams.get('tags')))
  const [status, setStatus] = useState(() => searchParams.get('status') ?? '')
  const toggleTag = useCallback(
    (tagId: number) =>
      setSelectedTagIds((prev) => (prev.includes(tagId) ? prev.filter((id) => id !== tagId) : [...prev, tagId])),
    [],
  )
  // The input follows every keystroke; the URL and the request follow the
  // search only once typing pauses.
  const debouncedSearch = useDebouncedValue(search, SEARCH_DEBOUNCE_MS)

  useEffect(() => {
    const next = new URLSearchParams()
    if (debouncedSearch) next.set('q', debouncedSearch)
    if (selectedTagIds.length > 0) next.set('tags', selectedTagIds.join(','))
    if (status) next.set('status', status)
    setSearchParams(next, { replace: true })
  }, [debouncedSearch, selectedTagIds, status, setSearchParams])

  const { data: theorems = NO_THEOREMS } = useQuery({
    queryKey: ['theorems', { search: debouncedSearch, tagIds: selectedTagIds, status }],
    queryFn: () =>
      theoremsApi.listVisible(
        { search: debouncedSearch || undefined, tagIds: selectedTagIds, status: status || undefined },
        // Shares SearchFilterBar's ['tags'] query instead of refetching /tags per
        // search, but refetches once it has been invalidated (e.g. the onboarding
        // tag was just created), so the exclusion is not built from a stale list.
        () => queryClient.fetchQuery({ queryKey: ['tags'], queryFn: () => tagsApi.list(), staleTime: 5 * 60_000 }),
      ),
    // Keep the current cards on screen while the next result loads, rather than
    // unmounting them and showing "no results" in between.
    placeholderData: keepPreviousData,
  })

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-slate-800">{t("TheoremSearchPage_800")}</h2>

      <SearchFilterBar
        search={search}
        onSearchChange={setSearch}
        selectedTagIds={selectedTagIds}
        onToggleTag={toggleTag}
        placeholder={t("SearchFilterBar_363")}
      />

      <div className="flex gap-2">
        {STATUS_OPTIONS.map((opt) => (
          <button
            key={opt.value}
            type="button"
            onClick={() => setStatus(opt.value)}
            className={`rounded-full px-3 py-1 text-xs font-medium ${
              status === opt.value ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
            }`}
          >
            {opt.label}
          </button>
        ))}
      </div>

      <TheoremResults theorems={theorems} navigate={navigate} />
    </div>
  )
}

/** Memoized so a keystroke, which re-renders the page, leaves the cards alone
 * until the result list itself changes. `navigate` is passed in rather than
 * read here: useNavigate subscribes to the location, which changes whenever the
 * page rewrites the query string. */
const TheoremResults = memo(function TheoremResults({
  theorems,
  navigate,
}: {
  theorems: Theorem[]
  navigate: NavigateFunction
}) {
  useLanguage()

  // Prime the statements together while keeping cached cards visible.
  const formulasWaiting = usePrimeFormulas(theorems.flatMap(theoremFormulaIds))
  const counts = theoremValidationCounts(theorems)
  return (
    <>
      <div className="text-xs text-slate-500">
        <span>{counts.total} {t("InferenceRulePicker_230")}</span>
        <span>{t("TheoremSearchPage_804")}{counts.demProven} {t("TheoremSearchPage_805")}{counts.leanOnly}）</span>
      </div>

      <ConcernListBanner theorems={theorems} />

      <div className="grid grid-cols-2 gap-3">
        {theorems.map((theorem) => (
          // The card is a div so that the concern link sits beside the button, not inside it.
          <div
            key={theorem.id}
            className={`flex min-w-0 flex-col rounded-lg border hover:bg-indigo-50/40 ${
              concernStatusOf(theorem) === 'all_proofs' ? 'border-red-200' : 'border-slate-200 hover:border-indigo-300'
            }`}
          >
          <button
            type="button"
            onClick={() => navigate(`/theorems/${theorem.public_id}`)}
            className="w-full flex-1 rounded-lg p-4 text-left"
          >
            <div className="mb-1 flex items-center justify-between">
              <span className="font-mono text-sm text-slate-800">{theorem.name}</span> <EntityBadge namespace={theorem.namespace_name} />
              <span className="flex flex-wrap justify-end gap-1">
                <span className={`rounded px-2 py-0.5 text-[10px] font-semibold ${STATUS_BADGE[theorem.status]}`}>
                  DEM: {STATUS_LABEL[theorem.status] ?? theorem.status}
                </span>
                {hasPassedExternalCheck(theorem) && (
                  <span className="rounded bg-indigo-100 px-2 py-0.5 text-[10px] font-semibold text-indigo-800">
                    {t("TheoremSearchPage_806")}</span>
                )}
              </span>
            </div>
            <div className="mb-2 text-sm">
              <TheoremStatementPreview theorem={theorem} formulasWaiting={formulasWaiting} />
            </div>
            {theorem.description && (
              <p className="mb-2 text-xs text-slate-500">{theorem.description}</p>
            )}
            {theorem.tags.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {theorem.tags.map((tag) => (
                  <span
                    key={tag.id}
                    className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] text-indigo-700"
                  >
                    {tag.name}
                  </span>
                ))}
              </div>
            )}
          </button>
            {concernStatusOf(theorem) !== 'none' && (
              <div className="px-4 pb-3">
                <TheoremConcernNotice theorem={theorem} compact />
              </div>
            )}
          </div>
        ))}
        {theorems.length === 0 && (
          <p className="col-span-2 text-sm text-slate-400">{t("TheoremSearchPage_808")}</p>
        )}
      </div>
    </>
  )
})
