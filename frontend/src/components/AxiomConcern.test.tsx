// @vitest-environment jsdom

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Axiom, AxiomConcern, Proof, ProofState, ProofStep, Theorem } from '../api/types'
import { ja } from '../i18n/messages/ja'
import { AxiomDetailPage } from '../pages/AxiomDetailPage'
import { HomePage } from '../pages/HomePage'
import { ProofsPage } from '../pages/ProofsPage'
import { TheoremDetailPage } from '../pages/TheoremDetailPage'
import { TheoremSearchPage } from '../pages/TheoremSearchPage'
import { TheoremsPage } from '../pages/TheoremsPage'
import { setupUser } from '../test/user'
import { InferenceRulePicker } from './InferenceRulePicker'
import { ProofDetail } from './ProofDetail'
import { StepForm } from './StepForm/StepForm'
import { TopDownProofEditor } from './TopDownProofEditor'

// The screens under test are real; only formula rendering, unrelated panels and
// the step input ProofDetail embeds are replaced.
vi.mock('./FormulaPreview', () => ({ FormulaPreview: () => null }))
vi.mock('./FormulaPicker', () => ({ FormulaPicker: () => null }))
vi.mock('./TheoremStatement', () => ({ TheoremStatement: () => null }))
vi.mock('./TheoremStatementPreview', () => ({ TheoremStatementPreview: () => null, theoremFormulaIds: () => [] }))
vi.mock('./TagEditor', () => ({ TagEditor: () => null }))
vi.mock('./DescriptionEditor', () => ({ DescriptionEditor: () => null }))
vi.mock('./UsedInTheoremsSection', () => ({ UsedInTheoremsSection: () => null }))
vi.mock('./DependencyGraph', () => ({ DependencyGraph: () => null }))
vi.mock('./ExternalChecksPanel', () => ({ ExternalChecksPanel: () => null }))
vi.mock('./BetaGettingStarted', () => ({ BetaGettingStarted: () => null }))
vi.mock('./StepForm', () => ({
  StepForm: ({ onAdded }: { onAdded: () => void }) => <button type="button" onClick={onAdded}>add-step</button>,
}))

const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`
const SINGLE = uuid(101)
const SET = uuid(102)
const [A, B, C] = [uuid(1), uuid(2), uuid(3)]

function concern(public_id: string, title: string, members: [string, string][]): AxiomConcern {
  return {
    public_id, title, description: `${title} description`, source_url: null, raised_at: '2026-01-02T00:00:00Z',
    axioms: members.map(([id, name]) => ({ public_id: id, name, namespace_name: 'local' })),
  }
}
const single = concern(SINGLE, 'single-title', [[A, 'alpha']])
const combination = concern(SET, 'set-title', [[B, 'beta'], [C, 'gamma']])

function theorem(id: number, change: Partial<Theorem> = {}): Theorem {
  return {
    id, public_id: uuid(1000 + id), namespace_id: 1, namespace_name: 'local', name: `theorem-${id}`,
    conclusion_formula_id: 1, conclusion_formula: { id: 1 } as Theorem['conclusion_formula'],
    premise_formula_ids: [], status: 'proven', description: null, tags: [], external_checks: [], remarks: null,
    created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z',
    concern_status: 'none', concern_ids: [], ...change,
  }
}
const allAffected = theorem(1, { concern_status: 'all_proofs', concern_ids: [SINGLE] })
const someAffected = theorem(2, { concern_status: 'some_proofs', concern_ids: [SINGLE, SET] })
const unaffected = theorem(3)
const theorems = [allAffected, someAffected, unaffected]

function proof(id: number, change: Partial<Proof> = {}): Proof {
  return {
    id, public_id: uuid(2000 + id), theorem_id: 1, name: null, status: 'verified', remarks: null,
    created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z', concern_ids: [], ...change,
  }
}

const axiom = (id: number, public_id: string, name: string) => ({
  id, public_id, name, namespace_name: 'local', formula_id: 1, origin_kind: 'primitive',
  definition_id: null, description: null, tags: [], remarks: null,
}) as unknown as Axiom

const proofState: ProofState = {
  goal_tokens: [], premises: [], established: [], open_assumptions: [], reached_goal: false, blocking: [],
}

/** Answers by path (without the query string). An unlisted path is an empty list. */
function stubApi(routes: Record<string, unknown> = {}) {
  const requested: string[] = []
  vi.stubGlobal('fetch', vi.fn((input: unknown) => {
    const path = String(input).replace(/^\/api/, '').split('?')[0]
    requested.push(path)
    const route = path in routes ? routes[path] : []
    const body = typeof route === 'function' ? (route as () => unknown)() : route
    return Promise.resolve(body instanceof Response || body instanceof Promise ? body : new Response(JSON.stringify(body)))
  }))
  return requested
}
const failure = () => new Response(JSON.stringify({ detail: 'broken' }), { status: 500 })

function client() {
  return new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
}
function mount(node: ReactNode, at = '/', path = '*', queryClient = client()) {
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[at]}>
        <Routes><Route path={path} element={node} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const provenBadges = () => screen.getAllByText(`DEM: ${ja.DependencyGraph_126}`)
const noticeOf = (element: HTMLElement) => element.querySelector<HTMLElement>('[data-concern-status]')
const noNestedControls = () => expect(document.querySelector('a a, a button, button a, button button')).toBeNull()

describe('theorem cards and lists', () => {
  it('F2/F3: frames, words and icon on the search cards, with the link outside the button', async () => {
    const requested = stubApi({ '/theorems': theorems })
    mount(<TheoremSearchPage />)

    const card = async (name: string) => (await screen.findByText(name)).closest('button')!.parentElement!
    const all = await card('theorem-1')
    expect(all.className).toContain('border-red-200')
    expect(noticeOf(all)!.className).toContain('bg-red-50')
    expect(noticeOf(all)!.textContent).toContain(ja.concernTheoremAll)
    expect(noticeOf(all)!.querySelector('[data-concern-icon]')).not.toBeNull()

    const some = await card('theorem-2')
    expect(some.className).not.toContain('border-red-200')
    expect(noticeOf(some)!.className).not.toContain('bg-')
    expect(noticeOf(some)!.textContent).toContain(ja.concernTheoremSome)
    expect(noticeOf(some)!.querySelector('[data-concern-icon]')).not.toBeNull()

    expect(noticeOf(await card('theorem-3'))).toBeNull()
    // Every theorem is still shown as proven.
    expect(provenBadges().filter((badge) => badge.tagName === 'SPAN')).toHaveLength(3)

    const links = [all, some].map((item) => within(item).getByRole('link', { name: ja.concernDetails }))
    expect(links.map((link) => link.getAttribute('href'))).toEqual([`/axiom-concerns#${SINGLE}`, '/axiom-concerns'])
    for (const link of links) expect(link.closest('button')).toBeNull()
    noNestedControls()
    // F8: the banner counts the affected theorems among the shown ones.
    expect(screen.getByText(ja.concernListBanner(3, 2))).not.toBeNull()
    // F9: cards are complete without the concern list.
    expect(requested).not.toContain('/axiom-concerns')
  })

  it('F2/F8: marks the table rows and keeps the status column', async () => {
    stubApi({ '/theorems': theorems })
    mount(<TheoremsPage />)
    const row = async (name: string) => (await screen.findByRole('link', { name })).closest('tr')!
    expect((await row('theorem-1')).className).toContain('bg-red-50')
    expect((await row('theorem-2')).className).not.toContain('bg-red-50')
    expect(noticeOf(await row('theorem-2'))).not.toBeNull()
    expect(noticeOf(await row('theorem-3'))).toBeNull()
    expect(screen.getAllByText(`DEM: ${ja.DependencyGraph_126}`)).toHaveLength(3)
    expect(screen.getByText(ja.concernListBanner(3, 2))).not.toBeNull()
    noNestedControls()
  })

  it.each([
    ['search', <TheoremSearchPage key="search" />],
    ['table', <TheoremsPage key="table" />],
  ])('F8/F9: shows no banner on the %s page when nothing is affected', async (_name, page) => {
    const requested = stubApi({ '/theorems': [unaffected] })
    mount(page)
    await screen.findByText('theorem-3')
    expect(document.querySelector('[data-concern-icon]')).toBeNull()
    expect(screen.queryByText(ja.concernListBanner(1, 0))).toBeNull()
    expect(requested).not.toContain('/axiom-concerns')
  })

  it('F2: puts the home page notice beside the card link', async () => {
    stubApi({ '/theorems': theorems, '/stats': failure, '/config': { read_only: false } })
    mount(<HomePage />)
    const item = (await screen.findByText('theorem-1')).closest('li')!
    expect(noticeOf(item)!.textContent).toContain(ja.concernTheoremAll)
    expect(noticeOf(item)!.closest('a')).toBeNull()
    expect(within(item).getByText(ja.DependencyGraph_126)).not.toBeNull()
    noNestedControls()
  })
})

describe('theorem and proof screens', () => {
  const detail = () => mount(<TheoremDetailPage />, `/theorems/${someAffected.public_id}`, '/theorems/:id')

  it('links every concern and marks the affected proofs on the theorem page', async () => {
    stubApi({
      [`/theorems/${someAffected.public_id}`]: someAffected,
      '/theorems/2/proofs': [proof(1, { concern_ids: [SINGLE] }), proof(2)],
      '/axiom-concerns': [single, combination],
    })
    detail()
    expect(await screen.findByRole('link', { name: 'set-title' })).not.toBeNull()
    expect(screen.getByRole('link', { name: 'single-title' }).getAttribute('href')).toBe(`/axiom-concerns#${SINGLE}`)
    expect(provenBadges()).toHaveLength(1)
    const marked = await screen.findByRole('link', { name: new RegExp(`${ja.ProofsPage_702}1`) })
    expect(marked.textContent).toContain(` · ${ja.concernProofMark}`)
    expect(marked.className).toContain('border-red-200')
    const plain = screen.getByRole('link', { name: new RegExp(`${ja.ProofsPage_702}2`) })
    expect(plain.textContent).not.toContain(ja.concernProofMark)
    expect(plain.className).not.toContain('red')
  })

  it('F9: asks for no concern list on an unaffected theorem page', async () => {
    const requested = stubApi({
      [`/theorems/${unaffected.public_id}`]: unaffected,
      '/theorems/3/proofs': [proof(1)],
    })
    mount(<TheoremDetailPage />, `/theorems/${unaffected.public_id}`, '/theorems/:id')
    await screen.findByRole('link', { name: new RegExp(ja.ProofsPage_702) })
    expect(requested).not.toContain('/axiom-concerns')
  })

  it('marks the theorem option and the proof links on the proofs page', async () => {
    stubApi({ '/theorems': theorems, '/theorems/1/proofs': [proof(1, { concern_ids: [SINGLE] }), proof(2)] })
    mount(<ProofsPage />)
    const option = await screen.findByRole('option', { name: new RegExp('theorem-1') })
    expect(option.textContent).toContain(` — ${ja.concernPickerAll}`)
    expect(screen.getByRole('option', { name: new RegExp('theorem-3') }).textContent).not.toContain(ja.concernProofMark)
    await setupUser().selectOptions(screen.getByRole('combobox'), '1')
    const marked = await screen.findByRole('link', { name: new RegExp(`${ja.ProofsPage_702}1`) })
    expect(marked.textContent).toContain(` · ${ja.concernProofMark}`)
    expect(marked.querySelector('[data-concern-icon]')).not.toBeNull()
    expect(screen.getByRole('link', { name: new RegExp(`${ja.ProofsPage_702}2`) }).textContent).not.toContain(ja.concernProofMark)
  })
})

describe('proof detail', () => {
  const open = (routes: Record<string, unknown>) => {
    const requested = stubApi({ '/proofs/1/state': proofState, ...routes })
    mount(<ProofDetail proofId={1} theoremId={1} />)
    return requested
  }

  it.each([
    ['one axiom', single, ja.concernProofSingle('「alpha」')],
    ['a combination', combination, ja.concernProofSet('「beta」「gamma」')],
  ])('F4: names %s and links to the concern', async (_name, item, message) => {
    open({ '/proofs/1': proof(1, { concern_ids: [item.public_id] }), '/axiom-concerns': [single, combination] })
    expect(await screen.findByText(message)).not.toBeNull()
    expect(screen.getByRole('link', { name: item.title }).getAttribute('href')).toBe(`/axiom-concerns#${item.public_id}`)
  })

  it.each([
    ['the list request fails', failure],
    ['the list is not a list', { detail: 'unexpected' }],
    ['the concern is not in the list', []],
  ])('F4: keeps an unnamed warning when %s', async (_name, reply) => {
    const requested = open({ '/proofs/1': proof(1, { concern_ids: [SINGLE] }), '/axiom-concerns': reply })
    await waitFor(() => expect(requested).toContain('/axiom-concerns'))
    expect(await screen.findByText(ja.concernProofUnknown)).not.toBeNull()
    expect(screen.getByRole('link', { name: ja.concernDetails }).getAttribute('href')).toBe(`/axiom-concerns#${SINGLE}`)
  })

  it('F4: shows rejection and concern side by side', async () => {
    open({ '/proofs/1': proof(1, { status: 'rejected', concern_ids: [SINGLE] }), '/axiom-concerns': [single] })
    expect(await screen.findByText(ja.concernProofSingle('「alpha」'))).not.toBeNull()
    expect(await screen.findByText(ja.ProofDetail_241)).not.toBeNull()
    expect(screen.getByText('rejected')).not.toBeNull()
  })

  const usedAxioms = [axiom(1, A, 'alpha'), axiom(2, B, 'beta')]
  const markOf = async (name: string) => {
    const link = await screen.findByRole('link', { name })
    return link.closest('li')!.textContent!.slice(name.length)
  }

  it('F5: marks only the axioms of the concerns this proof is affected by', async () => {
    // beta belongs to a combination this proof does not complete.
    open({
      '/proofs/1': proof(1, { concern_ids: [SINGLE] }),
      '/proofs/1/used-axioms': usedAxioms,
      '/axiom-concerns': [single, combination],
    })
    await screen.findByText(ja.concernMarkAxiom)
    expect(await markOf('alpha')).toBe(ja.concernMarkAxiom)
    expect(await markOf('beta')).toBe('')
  })

  it('F5: marks members of an affecting combination as such', async () => {
    open({
      '/proofs/1': proof(1, { concern_ids: [SET] }),
      '/proofs/1/used-axioms': usedAxioms,
      '/axiom-concerns': [single, combination],
    })
    await screen.findByText(ja.concernMarkSetMember)
    expect(await markOf('beta')).toBe(ja.concernMarkSetMember)
    expect(await markOf('alpha')).toBe('')
  })

  it('F9: asks for no concern list for an unaffected proof', async () => {
    const requested = open({ '/proofs/1': proof(1), '/proofs/1/used-axioms': usedAxioms })
    await screen.findByRole('link', { name: 'alpha' })
    expect(requested).not.toContain('/axiom-concerns')
    expect(document.querySelector('[data-concern-icon]')).toBeNull()
  })

  it('F10: reloads the draft after a step is added and shows the new warning', async () => {
    let added = false
    open({
      '/proofs/1': () => proof(1, { status: 'draft', concern_ids: added ? [SINGLE] : [] }),
      '/axiom-concerns': [single],
    })
    const button = await screen.findByRole('button', { name: 'add-step' })
    expect(screen.queryByText(ja.concernProofSingle('「alpha」'))).toBeNull()
    added = true
    await setupUser().click(button)
    expect(await screen.findByText(ja.concernProofSingle('「alpha」'))).not.toBeNull()
  })
})

describe('axiom detail (F6)', () => {
  const open = (publicId: string, concerns: unknown) => {
    stubApi({ [`/axioms/${publicId}`]: axiom(1, publicId, 'target-axiom'), '/axiom-concerns': concerns })
    mount(<AxiomDetailPage />, `/axioms/${publicId}`, '/axioms/:id')
  }
  const whatIfRemains = () => expect(screen.getByRole('link', { name: ja.whatIfEntry }).className).toContain('amber')

  it('says there is a concern about the axiom when it is alone', async () => {
    open(A, [single, combination])
    expect(await screen.findByText(ja.concernAxiomBanner)).not.toBeNull()
    expect(screen.queryByText(ja.concernAxiomSetBanner)).toBeNull()
    expect(screen.getByText('single-title description')).not.toBeNull()
    expect(screen.queryByText('set-title')).toBeNull()
    expect(screen.getByRole('link', { name: ja.concernDetails }).getAttribute('href')).toBe(`/axiom-concerns#${SINGLE}`)
    whatIfRemains()
  })

  it('speaks of the combination for one of its members', async () => {
    open(B, [single, combination])
    expect(await screen.findByText(ja.concernAxiomSetBanner)).not.toBeNull()
    expect(screen.queryByText(ja.concernAxiomBanner)).toBeNull()
    expect(screen.getByRole('link', { name: 'gamma' }).getAttribute('href')).toBe(`/axioms/${C}`)
    whatIfRemains()
  })

  it('shows nothing for an axiom no concern names', async () => {
    open(uuid(9), [single, combination])
    await screen.findByText('target-axiom')
    await waitFor(() => expect(vi.mocked(fetch).mock.calls.map(([url]) => url)).toContain('/api/axiom-concerns'))
    expect(document.querySelector('[data-concern-icon]')).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
    whatIfRemains()
  })

  it('says it is still checking until the list arrives', async () => {
    let answer: ((response: Response) => void) | undefined
    open(A, () => new Promise<Response>((resolve) => { answer = resolve }))
    expect((await screen.findByText(ja.concernChecking)).getAttribute('role')).toBe('status')
    await waitFor(() => expect(answer).toBeDefined())
    answer!(new Response(JSON.stringify([single])))
    expect(await screen.findByText(ja.concernAxiomBanner)).not.toBeNull()
    expect(screen.queryByText(ja.concernChecking)).toBeNull()
  })

  it('reports a failed request instead of looking unconcerned', async () => {
    open(A, failure)
    expect((await screen.findByRole('alert')).textContent).toBe(ja.concernLoadError)
    whatIfRemains()
  })
})

describe('lemma pickers (F7)', () => {
  it('adds text to the lemma option and button, and leaves both selectable', async () => {
    const suggest = vi.fn(() => failure())
    // One premise, so that the existing "too few premises" rule does not apply.
    const lemma = { ...allAffected, premise_formula_ids: [1] }
    stubApi({ '/theorems/applicable': [{ theorem: lemma, is_schematic: false, score: 1 }], '/proofs/1/steps/suggest': suggest, '/proofs/1/state': proofState })
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
    queryClient.setQueryData(['theorems', 1, 'premises'], [])
    queryClient.setQueryData(['theorems', 'lemma-picker'], [lemma, someAffected, unaffected])
    const step = { ord: 0, step_kind: 'premise', conclusion_formula: { id: 1, description: null } } as unknown as ProofStep
    mount(<StepForm proofId={1} theoremId={1} priorSteps={[step]} onAdded={() => undefined} showRules={false} />, '/', '*', queryClient)

    const user = setupUser()
    await user.click(screen.getByRole('button', { name: ja.StepForm_375 }))
    const option = (name: string) => screen.getByRole<HTMLOptionElement>('option', { name: new RegExp(name) })
    expect(option('theorem-1').textContent).toBe(`theorem-1 — ${ja.concernPickerAll}`)
    expect(option('theorem-2').textContent).toBe(`theorem-2 — ${ja.concernPickerSome}`)
    expect(option('theorem-3').textContent).toBe('theorem-3')
    expect(option('theorem-1').disabled).toBe(false)
    await user.selectOptions(screen.getByRole('combobox', { name: ja.stepChooseLemma }), '1')
    await waitFor(() => expect(suggest).toHaveBeenCalledTimes(1))

    await user.click(screen.getByRole('checkbox', { name: '#0' }))
    const button = await screen.findByRole<HTMLButtonElement>('button', { name: new RegExp('theorem-1') })
    expect(button.textContent).toBe(`theorem-1${ja.concernPickerAll}`)
    expect(button.querySelector('[data-concern-icon]')).not.toBeNull()
    expect(button.disabled).toBe(false)
    await user.click(button)
    await waitFor(() => expect(suggest).toHaveBeenCalledTimes(2))
  })

  it('marks inference rules and still lets them be chosen', async () => {
    stubApi({ '/theorems/rules': theorems })
    const choose = vi.fn()
    mount(<InferenceRulePicker onChoose={choose} />)
    const rule = await screen.findByRole('button', { name: new RegExp('theorem-2') })
    expect(rule.textContent).toContain(ja.concernPickerSome)
    expect(screen.getByRole('button', { name: new RegExp('theorem-3') }).textContent).not.toContain(ja.concernProofMark)
    await setupUser().click(rule)
    expect(choose).toHaveBeenCalledWith(someAffected)
  })

  it('adds the same suffix to the top-down lemma options', async () => {
    stubApi({ '/theorems': theorems })
    mount(<TopDownProofEditor proofId={1} proofState={proofState} symbols={[]} context={{}} onAdded={() => undefined} showRules={false} />)
    const option = await screen.findByRole<HTMLOptionElement>('option', { name: new RegExp('theorem-1') })
    expect(option.textContent).toBe(`theorem-1 — ${ja.concernPickerAll}`)
    expect(option.disabled).toBe(false)
    expect(screen.getByRole('option', { name: new RegExp('theorem-3') }).textContent).toBe('theorem-3')
  })
})
