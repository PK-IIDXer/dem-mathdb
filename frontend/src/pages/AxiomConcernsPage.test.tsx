// @vitest-environment jsdom

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import App from '../App'
import type { AxiomConcern } from '../api/types'
import { ja } from '../i18n/messages/ja'
import { setupUser } from '../test/user'
import { AxiomConcernsPage } from './AxiomConcernsPage'

const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`
const FIRST = uuid(101)
const SECOND = uuid(102)
const RESOLVED = uuid(103)

const concerns: AxiomConcern[] = [
  {
    public_id: FIRST, title: 'first concern', description: 'line one\n<b>not markup</b>',
    source_url: 'https://example.org/report', raised_at: '2026-01-02T00:00:00Z',
    axioms: [{ public_id: uuid(1), name: 'alpha', namespace_name: 'local' }],
  },
  {
    public_id: SECOND, title: 'second concern', description: null,
    source_url: 'javascript:alert(1)', raised_at: '2026-02-03T00:00:00Z',
    axioms: [{ public_id: uuid(2), name: 'beta', namespace_name: 'local' }],
  },
]

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  delete (HTMLElement.prototype as { scrollIntoView?: unknown }).scrollIntoView
})

function stubScroll() {
  const scrolled: string[] = []
  HTMLElement.prototype.scrollIntoView = function () { scrolled.push(this.id) }
  return scrolled
}

function stubApi(reply: () => Response = () => new Response(JSON.stringify(concerns))) {
  vi.stubGlobal('fetch', vi.fn((input: unknown) => Promise.resolve(
    String(input) === '/api/axiom-concerns' ? reply() : new Response(JSON.stringify(
      String(input) === '/api/config' ? { read_only: true } : [],
    )),
  )))
}

function HashButton({ to }: { to: string }) {
  const navigate = useNavigate()
  return <button type="button" onClick={() => navigate(to)}>go</button>
}

function open(at = '/axiom-concerns', next = '/axiom-concerns') {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[at]}>
        <HashButton to={next} />
        <Routes><Route path="/axiom-concerns" element={<AxiomConcernsPage />} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const section = async (title: string) => (await screen.findByRole('heading', { name: title })).closest('section')!

it('lists each concern with its content, rendered as text', async () => {
  stubApi()
  open()
  const first = await section('first concern')
  expect(first.id).toBe(FIRST)
  const description = first.querySelector('p')!
  expect(description.textContent).toBe('line one\n<b>not markup</b>')
  expect(description.className).toContain('whitespace-pre-wrap')
  expect(first.querySelector('b')).toBeNull()
  expect(within(first).getByRole('link', { name: 'alpha' }).getAttribute('href')).toBe(`/axioms/${uuid(1)}`)
  expect(within(first).getByText(ja.concernRaisedAt('2026/1/2'))).not.toBeNull()
  expect(screen.queryByRole('status')).toBeNull()
})

it('F11: opens http sources in a new tab and never links other schemes', async () => {
  stubApi()
  open()
  const link = within(await section('first concern')).getByRole('link', { name: 'https://example.org/report' })
  expect(link.getAttribute('target')).toBe('_blank')
  expect(link.getAttribute('rel')).toBe('noopener noreferrer')
  const second = await section('second concern')
  expect(within(second).getByText('javascript:alert(1)').closest('a')).toBeNull()
})

it('F11: moves to the concern named by the fragment, and again when it changes', async () => {
  const scrolled = stubScroll()
  stubApi()
  open(`/axiom-concerns#${SECOND}`, `/axiom-concerns#${FIRST}`)
  await waitFor(() => expect(scrolled).toEqual([SECOND]))
  await setupUser().click(screen.getByRole('button', { name: 'go' }))
  await waitFor(() => expect(scrolled).toEqual([SECOND, FIRST]))
  expect(screen.queryByRole('status')).toBeNull()
})

it('F11: works where scrollIntoView does not exist', async () => {
  stubApi()
  open(`/axiom-concerns#${FIRST}`)
  expect(await section('first concern')).not.toBeNull()
})

it('F11: says that a resolved or unknown concern is not active', async () => {
  const scrolled = stubScroll()
  stubApi()
  open(`/axiom-concerns#${RESOLVED}`)
  expect((await screen.findByRole('status')).textContent).toBe(ja.concernNotActive)
  expect(scrolled).toEqual([])
})

it('F11: says so when there is no concern', async () => {
  stubApi(() => new Response('[]'))
  open()
  expect(await screen.findByText(ja.concernEmpty)).not.toBeNull()
  expect(screen.queryByRole('status')).toBeNull()
})

it('F11: shows a failure, not an empty list, and retries', async () => {
  let broken = true
  stubApi(() => broken
    ? new Response(JSON.stringify({ detail: 'broken' }), { status: 500 })
    : new Response(JSON.stringify(concerns)))
  open()
  expect((await screen.findByRole('alert')).textContent).toContain(ja.concernLoadError)
  expect(screen.queryByText(ja.concernEmpty)).toBeNull()
  broken = false
  await setupUser().click(screen.getByRole('button', { name: ja.concernRetry }))
  expect(await section('first concern')).not.toBeNull()
  expect(screen.queryByRole('alert')).toBeNull()
})

it('is routed by the application and left out of the header navigation', async () => {
  stubApi()
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={['/axiom-concerns']}><App /></MemoryRouter>
    </QueryClientProvider>,
  )
  expect(await section('first concern')).not.toBeNull()
  expect(document.querySelector('header a[href="/axiom-concerns"]')).toBeNull()
})
