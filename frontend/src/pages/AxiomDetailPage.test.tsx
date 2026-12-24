// @vitest-environment jsdom

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { ja } from '../i18n/messages/ja'
import { AxiomDetailPage } from './AxiomDetailPage'

vi.mock('../components/FormulaPreview', () => ({ FormulaPreview: () => null }))
vi.mock('../components/TagEditor', () => ({ TagEditor: () => null }))
vi.mock('../components/DescriptionEditor', () => ({ DescriptionEditor: () => null }))

const publicId = '00000000-0000-4000-8000-00000000000a'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function open(definitionId: number | null) {
  const axiom = {
    id: 1, public_id: publicId, name: 'alpha', namespace_name: 'local', formula_id: 1,
    origin_kind: definitionId == null ? 'primitive' : 'definition_derived',
    definition_id: definitionId, description: null, tags: [], remarks: null,
  }
  vi.stubGlobal('fetch', vi.fn((input: unknown) => {
    const url = String(input)
    const list = url.endsWith('/used-in-theorems') || url.endsWith('/axiom-concerns')
    return Promise.resolve(new Response(JSON.stringify(list ? [] : axiom)))
  }))
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[`/axioms/${publicId}`]}>
        <Routes><Route path="/axioms/:id" element={<AxiomDetailPage />} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  await screen.findByText('alpha')
}

it('links a non-defining axiom to the what-if page', async () => {
  await open(null)
  const link = screen.getByRole('link', { name: ja.whatIfEntry })
  expect(link.getAttribute('href')).toBe(`/what-if/axioms?without=${publicId}`)
})

it('offers no what-if entry for a defining axiom', async () => {
  await open(3)
  expect(screen.queryByRole('link', { name: ja.whatIfEntry })).toBeNull()
})
