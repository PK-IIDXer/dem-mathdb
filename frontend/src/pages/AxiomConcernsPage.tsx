import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import { ConcernFacts, ConcernIcon } from '../components/AxiomConcern'
import { useAxiomConcerns } from '../hooks/useAxiomConcerns'
import { usePageTitle } from '../hooks/usePageTitle'
import { t } from '../i18n/translate'
import { useLanguage } from '../i18n/useLanguage'
import { isPublicId } from '../publicId'

export function AxiomConcernsPage() {
  useLanguage()

  usePageTitle(t('concernTitle'))
  const { hash } = useLocation()
  const target = hash.slice(1)
  const { data: concerns, isError, refetch } = useAxiomConcerns()
  const listed = concerns?.some((concern) => concern.public_id === target) ?? false

  // The sections exist only once the list has arrived, after the browser's own
  // jump to the fragment.
  useEffect(() => {
    if (listed) document.getElementById(target)?.scrollIntoView?.()
  }, [listed, target])

  return (
    <div className="space-y-4">
      <div className="space-y-1">
        <h2 className="text-lg font-semibold text-slate-800">{t('concernTitle')}</h2>
        <p className="text-sm text-slate-600">{t('concernIntro')}</p>
      </div>
      {concerns === undefined ? (
        isError ? (
          <div role="alert" className="space-y-2 text-sm text-red-700">
            <p>{t('concernLoadError')}</p>
            <button type="button" onClick={() => void refetch()} className="rounded bg-slate-100 px-3 py-1.5 text-slate-700 hover:bg-slate-200">
              {t('concernRetry')}
            </button>
          </div>
        ) : (
          <p className="text-sm text-slate-400">{t('BetaGettingStarted_109')}</p>
        )
      ) : (
        <>
          {isPublicId(target) && !listed && (
            <p role="status" className="text-sm text-slate-700">{t('concernNotActive')}</p>
          )}
          {concerns.length === 0 && <p className="text-sm text-slate-500">{t('concernEmpty')}</p>}
          {concerns.map((concern) => (
            <section key={concern.public_id} id={concern.public_id} className="space-y-2 rounded-lg border border-red-200 p-4">
              <h3 className="flex items-center gap-2 text-base font-semibold text-red-900">
                <ConcernIcon />
                {concern.title}
              </h3>
              <ConcernFacts concern={concern} />
            </section>
          ))}
        </>
      )}
    </div>
  )
}
