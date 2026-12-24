import { api } from './client'
import type { WhatIfAxiomsResult } from './types'

export const WHAT_IF_PAGE_SIZE = 50
/** Matches MAX_WITHOUT in webapi/routers/what_if.py. */
export const MAX_WHAT_IF_AXIOMS = 50

export const whatIfApi = {
  axioms: (
    { without, directOnly = false, cursor }: { without: string[]; directOnly?: boolean; cursor?: string | null },
    signal?: AbortSignal,
  ) => {
    const params = new URLSearchParams()
    for (const id of without) params.append('without', id)
    if (directOnly) params.set('direct_only', 'true')
    params.set('limit', String(WHAT_IF_PAGE_SIZE))
    if (cursor) params.set('cursor', cursor)
    return api.get<WhatIfAxiomsResult>(`/what-if/axioms?${params}`, { signal })
  },
}
