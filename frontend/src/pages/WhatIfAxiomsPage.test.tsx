// @vitest-environment jsdom

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Axiom, WhatIfAxiomsResult, WhatIfTheorem } from '../api/types'
import { setLanguage } from '../i18n/language'
import { en } from '../i18n/messages/en'
import { ja } from '../i18n/messages/ja'
import { setupUser } from '../test/user'
import { WhatIfAxiomsPage } from './WhatIfAxiomsPage'

const A = '00000000-0000-4000-8000-00000000000a'
const B = '00000000-0000-4000-8000-00000000000b'
const C = '00000000-0000-4000-8000-00000000000c'
const DEFINING = '00000000-0000-4000-8000-00000000000d'

function axiom(publicId: string, name: string, definitionId: number | null = null) {
  return { public_id: publicId, name, namespace_name: 'local', definition_id: definitionId } as Axiom
}
const axioms = [axiom(A, 'alpha'), axiom(B, 'beta'), axiom(C, 'gamma'), axiom(DEFINING, 'delta-def', 3)]

function row(id: number, change: Partial<WhatIfTheorem> = {}): WhatIfTheorem {
  return {
    theorem: {
      id, public_id: `00000000-0000-4000-8000-0000000001${String(id).padStart(2, '0')}`,
      name: `theorem-${id}`, namespace_name: 'local',
    } as WhatIfTheorem['theorem'],
    impact: 'all_proofs',
    citation: 'direct',
    direct_axiom_public_ids: [A],
    indirect_axiom_public_ids: [],
    verified_proof_count: 1,
    affected_proof_count: 1,
    ...change,
  }
}

const rows = [
  row(1),
  row(2, {
    impact: 'some_proofs', citation: 'indirect', direct_axiom_public_ids: [],
    indirect_axiom_public_ids: [A], verified_proof_count: 3, affected_proof_count: 2,
  }),
]

function result(params: URLSearchParams, change: Partial<WhatIfAxiomsResult> = {}): WhatIfAxiomsResult {
  return {
    without: params.getAll('without').map((id) => axioms.find((item) => item.public_id === id)!),
    direct_only: params.get('direct_only') === 'true',
    verified_proof_count: 14,
    affected_proof_count: 8,
    theorem_counts: { all_proofs: 6, some_proofs: 2, none: 7 },
    direct_theorem_count: 4,
    items: rows,
    next_cursor: null,
    ...change,
  }
}

type Reply = { status?: number; body: unknown; offline?: boolean }

function stubApi(
  respond: (params: URLSearchParams) => Reply = (params) => ({ body: result(params) }),
  axiomsReply: Reply = { body: axioms },
) {
  const calls: URLSearchParams[] = []
  vi.stubGlobal('fetch', vi.fn((input: unknown) => {
    const url = new URL(String(input), 'http://test')
    let reply: Reply = { status: 404, body: { detail: 'not found' } }
    if (url.pathname === '/api/axioms') reply = axiomsReply
    if (url.pathname === '/api/what-if/axioms') {
      calls.push(url.searchParams)
      reply = respond(url.searchParams)
    }
    if (reply.offline) return Promise.reject(new TypeError('Failed to fetch'))
    return Promise.resolve(new Response(JSON.stringify(reply.body), { status: reply.status ?? 200 }))
  }))
  return calls
}

let search = ''
function Location() {
  search = useLocation().search
  return null
}

function open(query = '') {
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })}>
      <MemoryRouter initialEntries={[`/what-if/axioms${query}`]}>
        <Routes>
          <Route path="/what-if/axioms" element={<><WhatIfAxiomsPage /><Location /></>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

/** Valid public IDs that name no stubbed axiom, so their chips show the ID. */
const manyIds = (count: number) =>
  Array.from({ length: count }, (_, index) => `00000000-0000-4000-8000-0000000002${index.toString(16).padStart(2, '0')}`)
const withoutQuery = (ids: string[]) => `?${ids.map((id) => `without=${id}`).join('&')}`

const optionNames = () => within(screen.getByRole('combobox')).getAllByRole('option').map((item) => item.textContent)
const summaryValue = (label: string) => screen.getByText(label, { selector: 'dt' }).nextElementSibling?.textContent
const nextButton = () => screen.getByRole<HTMLButtonElement>('button', { name: ja.whatIfNext })
const previousButton = () => screen.getByRole<HTMLButtonElement>('button', { name: ja.whatIfPrevious })

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('WhatIfAxiomsPage', () => {
  it('asks for an axiom before requesting anything', async () => {
    const calls = stubApi()
    open()
    expect(screen.getByText(ja.whatIfEmpty)).toBeTruthy()
    expect(screen.getByText(ja.whatIfNotice)).toBeTruthy()
    await screen.findByRole('option', { name: 'alpha (local)' })
    expect(calls).toHaveLength(0)
  })

  it('sends every axiom of the URL as a repeated parameter', async () => {
    const calls = stubApi()
    open(`?without=${A}&without=${B.toUpperCase()}&without=${A}`)
    await screen.findByText('theorem-1')
    expect(calls).toHaveLength(1)
    expect(calls[0].getAll('without')).toEqual([A, B])
    expect(calls[0].get('limit')).toBe('50')
    expect(calls[0].has('direct_only')).toBe(false)
    expect(calls[0].has('cursor')).toBe(false)
  })

  it('shows the totals, the citation badges, the links and the hypothetical notice', async () => {
    stubApi()
    open(`?without=${A}`)
    const link = await screen.findByRole('link', { name: 'theorem-1' })
    expect(link.getAttribute('href')).toBe(`/theorems/${rows[0].theorem.public_id}`)
    expect(summaryValue(ja.whatIfAffectedProofs)).toBe('8 / 14')
    expect(summaryValue(ja.whatIfAllProofs)).toBe('6')
    expect(summaryValue(ja.whatIfSomeProofs)).toBe('2')
    expect(summaryValue(ja.whatIfNone)).toBe('7')
    expect(summaryValue(ja.whatIfDirectCount)).toBe('4')
    const [first, second] = screen.getAllByRole('listitem').slice(-2)
    expect(within(first).getByText(ja.whatIfBadgeDirect)).toBeTruthy()
    expect(within(first).getByText(ja.whatIfBadgeAll)).toBeTruthy()
    expect(within(second).getByText(ja.whatIfBadgeIndirect)).toBeTruthy()
    expect(within(second).getByText(ja.whatIfBadgeSome)).toBeTruthy()
    expect(within(second).getByText(ja.whatIfProofRatio(2, 3))).toBeTruthy()
    // With a single axiom the row does not repeat its name.
    expect(screen.queryByText(ja.whatIfDirectAxioms('alpha'))).toBeNull()
    expect(screen.getByText(ja.whatIfNotice)).toBeTruthy()
    expect(screen.getByText(ja.whatIfLimits)).toBeTruthy()
    expect(screen.getByText(ja.whatIfExcluded)).toBeTruthy()
    expect(screen.getByText(ja.whatIfIndirectNote)).toBeTruthy()
    expect(document.title).toContain(ja.whatIfTitle)
  })

  it('adds and removes axioms through the URL, keeping other parameters', async () => {
    const calls = stubApi()
    const user = setupUser()
    open(`?lang=ja&without=${A}`)
    await screen.findByRole('option', { name: 'beta (local)' })

    await user.selectOptions(screen.getByRole('combobox', { name: ja.whatIfAddLabel }), B)
    await user.click(screen.getByRole('button', { name: ja.whatIfAddButton }))
    await screen.findByText(ja.whatIfDirectAxioms('alpha'))
    expect(new URLSearchParams(search).getAll('without')).toEqual([A, B])
    expect(new URLSearchParams(search).get('lang')).toBe('ja')
    expect(calls.at(-1)?.getAll('without')).toEqual([A, B])

    await user.click(screen.getByRole('button', { name: ja.whatIfRemoveAxiom('alpha') }))
    await waitFor(() => expect(calls.at(-1)?.getAll('without')).toEqual([B]))
    expect(new URLSearchParams(search).getAll('without')).toEqual([B])
    expect(new URLSearchParams(search).get('lang')).toBe('ja')
  })

  it('offers neither defining nor already selected axioms', async () => {
    stubApi()
    open(`?without=${A}`)
    await screen.findByRole('option', { name: 'beta (local)' })
    expect(optionNames()).toEqual([ja.whatIfAddPlaceholder, 'beta (local)', 'gamma (local)'])
  })

  it('returns to the first page when the direct filter changes', async () => {
    const calls = stubApi((params) => ({
      body: result(params, { next_cursor: params.has('cursor') ? null : 'page-2' }),
    }))
    const user = setupUser()
    open(`?lang=ja&without=${A}`)
    await screen.findByText('theorem-1')
    await user.click(nextButton())
    await waitFor(() => expect(previousButton().disabled).toBe(false))

    await user.click(screen.getByRole('checkbox', { name: ja.whatIfDirectOnly }))
    await waitFor(() => expect(calls.at(-1)?.get('direct_only')).toBe('true'))
    expect(calls.at(-1)?.has('cursor')).toBe(false)
    expect(new URLSearchParams(search).get('direct_only')).toBe('1')
    expect(new URLSearchParams(search).get('lang')).toBe('ja')
    await screen.findByText('theorem-1')
    expect(previousButton().disabled).toBe(true)

    await user.click(screen.getByRole('checkbox', { name: ja.whatIfDirectOnly }))
    await waitFor(() => expect(new URLSearchParams(search).has('direct_only')).toBe(false))
  })

  it('moves forward and back with cursors and stops on the last page', async () => {
    const calls = stubApi((params) => ({
      body: params.has('cursor')
        ? result(params, { items: [row(3)] })
        : result(params, { next_cursor: 'page-2' }),
    }))
    const user = setupUser()
    open(`?without=${A}`)
    await screen.findByText('theorem-1')
    expect(previousButton().disabled).toBe(true)

    await user.click(nextButton())
    await screen.findByText('theorem-3')
    expect(calls.at(-1)?.get('cursor')).toBe('page-2')
    expect(nextButton().disabled).toBe(true)
    expect(new URLSearchParams(search).has('cursor')).toBe(false)

    await user.click(previousButton())
    await screen.findByText('theorem-1')
    await waitFor(() => expect(nextButton().disabled).toBe(false))
    expect(previousButton().disabled).toBe(true)
  })

  it.each([
    [404, 'what_if.axiom_not_found', 'whatIfErrorNotFound'],
    [422, 'what_if.defining_axiom', 'whatIfErrorDefining'],
  ] as const)('explains the %s %s error and recovers', async (status, code, key) => {
    const calls = stubApi((params) => params.getAll('without').includes(B)
      ? { status, body: { code, detail: 'server wording', details: { public_ids: [B] } } }
      : { body: result(params) })
    const user = setupUser()
    open(`?without=${A}&without=${B}`)
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toBe(ja[key])
    expect(screen.queryByText(ja.whatIfAffectedProofs)).toBeNull()
    expect(screen.getByText(ja.whatIfNotice)).toBeTruthy()
    expect(calls).toHaveLength(1)

    await screen.findByRole('button', { name: ja.whatIfRemoveAxiom('beta') })
    await user.click(screen.getByRole('button', { name: ja.whatIfRemoveAxiom('beta') }))
    await screen.findByText('theorem-1')
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('refuses an invalid ID without requesting a result', async () => {
    const calls = stubApi()
    const user = setupUser()
    open(`?without=${A}&without=123`)
    expect((await screen.findByRole('alert')).textContent).toBe(ja.whatIfInvalidReference)
    await screen.findByRole('option', { name: 'beta (local)' })
    expect(calls).toHaveLength(0)

    await user.click(screen.getByRole('button', { name: ja.whatIfRemoveAxiom('123') }))
    await screen.findByText('theorem-1')
    expect(calls.at(-1)?.getAll('without')).toEqual([A])
  })

  it('tells no effect apart from no direct citation', async () => {
    stubApi((params) => ({
      body: result(params, {
        affected_proof_count: 0, theorem_counts: { all_proofs: 0, some_proofs: 0, none: 15 },
        direct_theorem_count: 0, items: [],
      }),
    }))
    open(`?without=${A}`)
    expect(await screen.findByText(ja.whatIfNoAffected)).toBeTruthy()
    expect(summaryValue(ja.whatIfNone)).toBe('15')
    expect(screen.queryByText(ja.whatIfNoDirect)).toBeNull()
    cleanup()

    stubApi((params) => ({ body: result(params, { direct_theorem_count: 0, items: [] }) }))
    open(`?without=${A}&direct_only=1`)
    expect(await screen.findByText(ja.whatIfNoDirect)).toBeTruthy()
    expect(screen.queryByText(ja.whatIfNoAffected)).toBeNull()
  })

  it('leaves a failed second page by retrying it or going back', async () => {
    let failing = true
    const calls = stubApi((params) => {
      if (!params.has('cursor')) return { body: result(params, { next_cursor: 'page-2' }) }
      return failing
        ? { status: 503, body: { detail: 'busy' } }
        : { body: result(params, { items: [row(3)] }) }
    })
    const user = setupUser()
    open(`?without=${A}`)
    await screen.findByText('theorem-1')

    await user.click(nextButton())
    await screen.findByRole('alert')
    expect(screen.queryByText(ja.whatIfAffectedProofs)).toBeNull()
    expect(screen.queryByRole('link')).toBeNull()
    await user.click(previousButton())
    await screen.findByText('theorem-1')
    expect(screen.queryByRole('alert')).toBeNull()

    await waitFor(() => expect(nextButton().disabled).toBe(false))
    await user.click(nextButton())
    await screen.findByRole('alert')
    failing = false
    await user.click(screen.getByRole('button', { name: ja.whatIfRetry }))
    await screen.findByText('theorem-3')
    expect(screen.queryByRole('alert')).toBeNull()
    expect(calls.at(-1)?.get('cursor')).toBe('page-2')
    expect(previousButton().disabled).toBe(false)
  })

  it('reports a network failure and retries it', async () => {
    let offline = true
    const calls = stubApi((params) => ({ body: result(params), offline }))
    const user = setupUser()
    open(`?without=${A}`)
    expect((await screen.findByRole('alert')).textContent).toBe(ja.whatIfErrorNetwork)
    expect(calls).toHaveLength(3)
    // There is no earlier page to go back to.
    expect(screen.queryByRole('button', { name: ja.whatIfPrevious })).toBeNull()

    offline = false
    await user.click(screen.getByRole('button', { name: ja.whatIfRetry }))
    await screen.findByText('theorem-1')
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('keeps keyboard focus on the direct filter while it changes the results', async () => {
    const calls = stubApi()
    const user = setupUser()
    open(`?without=${A}`)
    await screen.findByText('theorem-1')
    const checkbox = screen.getByRole<HTMLInputElement>('checkbox', { name: ja.whatIfDirectOnly })
    checkbox.focus()

    for (const direct of [true, false]) {
      await user.keyboard(' ')
      await waitFor(() => expect(checkbox.checked).toBe(direct))
      await screen.findByText('theorem-1')
      expect(screen.getByRole('checkbox', { name: ja.whatIfDirectOnly })).toBe(checkbox)
      expect(document.activeElement).toBe(checkbox)
    }
    expect(calls[1].get('direct_only')).toBe('true')
  })

  it('requests nothing for too many axioms until one is removed', async () => {
    const calls = stubApi((params) => ({ body: result(params, { without: [] }) }))
    const user = setupUser()
    const ids = manyIds(51)
    open(withoutQuery(ids))
    expect((await screen.findByRole('alert')).textContent).toBe(ja.whatIfTooManyAxioms(50))
    await screen.findByRole('option', { name: 'alpha (local)' })
    expect(screen.queryByRole('checkbox')).toBeNull()
    expect(calls).toHaveLength(0)

    await user.click(screen.getByRole('button', { name: ja.whatIfRemoveAxiom(ids[0]) }))
    await screen.findByText('theorem-1')
    expect(screen.queryByRole('alert')).toBeNull()
    expect(calls.at(-1)?.getAll('without')).toEqual(ids.slice(1))
  })

  it('stops accepting axioms at the limit', async () => {
    stubApi((params) => ({ body: result(params, { without: [] }) }))
    const user = setupUser()
    open(withoutQuery(manyIds(49)))
    await screen.findByRole('option', { name: 'alpha (local)' })
    const select = screen.getByRole<HTMLSelectElement>('combobox', { name: ja.whatIfAddLabel })
    const addButton = screen.getByRole<HTMLButtonElement>('button', { name: ja.whatIfAddButton })
    expect(select.disabled).toBe(false)

    await user.selectOptions(select, A)
    expect(addButton.disabled).toBe(false)
    await user.click(addButton)
    await waitFor(() => expect(select.disabled).toBe(true))
    expect(addButton.disabled).toBe(true)
    expect(new URLSearchParams(search).getAll('without')).toHaveLength(50)
  })

  it('reports that the axiom list could not be loaded', async () => {
    stubApi(undefined, { status: 503, body: { detail: 'busy' } })
    open()
    expect((await screen.findByRole('alert')).textContent).toBe(ja.whatIfErrorAxiomsList)
  })

  it('uses amber for the simulation and no red for its results', async () => {
    stubApi()
    const { container } = open(`?without=${A}&without=${B}`)
    await screen.findByText('theorem-1')
    expect(container.querySelector('[class*="red-"]')).toBeNull()
    expect(screen.getByText(ja.whatIfNotice).parentElement?.className).toContain('amber-')
  })

  it('leaves no Japanese wording in English', async () => {
    setLanguage('en')
    stubApi()
    open(`?without=${A}&without=${B}`)
    await screen.findByText('theorem-1')
    await screen.findByRole('option', { name: 'gamma (local)' })
    expect(screen.getByText(en.whatIfNotice)).toBeTruthy()
    expect(document.body.innerHTML).not.toMatch(/[\u3040-\u30ff\u3400-\u9fff]/u)
  })
})
