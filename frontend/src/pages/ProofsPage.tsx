import { useLanguage } from "../i18n/useLanguage"
import { t } from "../i18n/translate"
import { usePageTitle } from '../hooks/usePageTitle'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { theoremsApi } from '../api/theorems'
import { proofsApi } from '../api/proofs'
import { useReadOnly } from '../ReadOnlyContext'
import { ConcernIcon } from '../components/AxiomConcern'
import { concernIdsOf, concernPickerSuffix } from '../axiomConcernModel'

export function ProofsPage() {
  useLanguage()

  usePageTitle(t("ProofDetail_248"))
  const readOnly = useReadOnly()
  const navigate = useNavigate()
  const { data: theorems = [] } = useQuery({ queryKey: ['theorems'], queryFn: () => theoremsApi.listVisible() })
  const [theoremId, setTheoremId] = useState<number | ''>('')
  const selectedTheorem = theorems.find((theorem) => theorem.id === theoremId)

  const { data: proofs = [] } = useQuery({
    queryKey: ['theorems', theoremId, 'proofs'],
    queryFn: () => proofsApi.listForTheorem(Number(theoremId)),
    enabled: theoremId !== '',
  })

  const createProofMutation = useMutation({
    mutationFn: () => proofsApi.create({ theorem_id: Number(theoremId) }),
    onSuccess: (proof) => navigate(`/theorems/${selectedTheorem?.public_id}/proofs/${proof.public_id}`),
  })

  return (
    <div className="space-y-6">
      <section className="rounded-lg border border-slate-200 p-4">
        <h2 className="mb-3 text-sm font-semibold text-slate-700">{t("ProofsPage_698")}</h2>
        <div className="flex items-center gap-2">
          <select
            value={theoremId}
            onChange={(e) => setTheoremId(Number(e.target.value))}
            className="rounded border border-slate-300 px-2 py-1 text-sm"
          >
            <option value="" disabled>
              {t("StepForm_381")}</option>
            {theorems.map((theorem) => (
              <option key={theorem.id} value={theorem.id}>
                {theorem.name} ({theorem.status}){concernPickerSuffix(theorem)}
              </option>
            ))}
          </select>
          {!readOnly && (
            <button
              type="button"
              disabled={theoremId === '' || createProofMutation.isPending}
              onClick={() => createProofMutation.mutate()}
              className="rounded bg-indigo-600 px-3 py-1.5 text-sm text-white disabled:opacity-40"
            >
              {t("ProofsPage_700")}</button>
          )}
        </div>

        {theoremId !== '' && (
          <div className="mt-3">
            <div className="mb-1 text-xs text-slate-500">{t("ProofsPage_701")}{proofs.length})</div>
            <div className="flex flex-wrap gap-2">
              {proofs.map((proof, index) => {
                const concerned = concernIdsOf(proof).length > 0
                return (
                  <Link
                    key={proof.id}
                    to={`/theorems/${selectedTheorem?.public_id}/proofs/${proof.public_id}`}
                    className={`rounded px-2 py-1 text-xs ${
                      concerned ? 'border border-red-200 bg-red-50 text-red-900 hover:bg-red-100' : 'bg-slate-100 hover:bg-slate-200'
                    }`}
                  >
                    {concerned && <ConcernIcon />}
                    {t("ProofsPage_702")}{index + 1} {proof.name ?? '(no name)'} — {proof.status}
                    {concerned && ` · ${t('concernProofMark')}`}
                  </Link>
                )
              })}
              {proofs.length === 0 && <span className="text-xs text-slate-400">{t("AxiomSystemDetailPage_505")}</span>}
            </div>
          </div>
        )}
      </section>
    </div>
  )
}
