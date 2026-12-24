import { useLanguage } from "../i18n/useLanguage"
import { t } from "../i18n/translate"
import { EntityBadge } from '../components/BetaIdentity'
import { usePageTitle } from '../hooks/usePageTitle'
import { PublicIdRoute } from '../components/PublicIdRoute'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { axiomsApi } from '../api/axioms'
import { FormulaPreview } from '../components/FormulaPreview'
import { DescriptionEditor } from '../components/DescriptionEditor'
import { TagEditor } from '../components/TagEditor'
import { UsedInTheoremsSection } from '../components/UsedInTheoremsSection'
import { AxiomConcernBanner } from '../components/AxiomConcern'

export function AxiomDetailPage() {
  useLanguage()

  return <PublicIdRoute><AxiomDetailPageContent /></PublicIdRoute>
}

function AxiomDetailPageContent() {
  useLanguage()

  const { id } = useParams<{ id: string }>()
  const axiomRef = id ?? ''
  const queryClient = useQueryClient()
  const { data: axiom } = useQuery({ queryKey: ['axioms', axiomRef], queryFn: () => axiomsApi.get(axiomRef) })
  const axiomId = axiom?.id ?? 0

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['axioms'] })
  const setDescriptionMutation = useMutation({
    mutationFn: (description: string | null) => axiomsApi.setDescription(axiomId, description),
    onSuccess: invalidate,
  })
  const addTagMutation = useMutation({
    mutationFn: (tagId: number) => axiomsApi.addTag(axiomId, tagId),
    onSuccess: invalidate,
  })
  const removeTagMutation = useMutation({
    mutationFn: (tagId: number) => axiomsApi.removeTag(axiomId, tagId),
    onSuccess: invalidate,
  })

  usePageTitle(axiom?.name ?? t("ProofStepJustification_291"))

  if (!axiom) return <p className="text-sm text-slate-400">{t("BetaGettingStarted_109")}</p>

  return (
    <div className="space-y-4">
      <Link to="/axioms" className="text-xs text-indigo-600 hover:underline">
        {t("AxiomDetailPage_478")}</Link>
      <section className="space-y-4 rounded-lg border border-slate-200 p-4">
        <AxiomConcernBanner axiomPublicId={axiom.public_id} />
        <div className="flex items-center justify-between">
          <span className="font-mono text-base text-slate-800">{axiom.name}</span> <EntityBadge namespace={axiom.namespace_name} detail />
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">{axiom.origin_kind}</span>
        </div>
        <div className="overflow-x-auto rounded border border-slate-100 bg-white px-4 py-4 text-base">
          <FormulaPreview formulaId={axiom.formula_id} />
        </div>
        <div>
          <div className="mb-1 text-xs text-slate-500">description</div>
          <DescriptionEditor
            value={axiom.description}
            onSave={(description) => setDescriptionMutation.mutate(description)}
            isSaving={setDescriptionMutation.isPending}
          />
        </div>
        <div>
          <div className="mb-1 text-xs text-slate-500">tags</div>
          <TagEditor
            tags={axiom.tags}
            onAdd={(tagId) => addTagMutation.mutate(tagId)}
            onRemove={(tagId) => removeTagMutation.mutate(tagId)}
          />
        </div>
        {axiom.remarks && <div className="text-sm text-slate-600">{axiom.remarks}</div>}
        <UsedInTheoremsSection
          title={t("AxiomDetailPage_479")}
          queryKey={['axioms', axiomId, 'used-in-theorems']}
          queryFn={() => axiomsApi.listUsedInTheorems(axiomId)}
        />
        {axiom.definition_id == null && (
          <Link
            to={`/what-if/axioms?without=${axiom.public_id}`}
            className="inline-block rounded border border-amber-300 bg-amber-50 px-3 py-1.5 text-sm text-amber-900 hover:bg-amber-100"
          >
            {t('whatIfEntry')}
          </Link>
        )}
      </section>
    </div>
  )
}
