import { api } from './client'
import type { AxiomConcern } from './types'

export const axiomConcernsApi = {
  /** The active concerns. Anything but a list is a failure, never "no concern". */
  list: async (signal?: AbortSignal) => {
    const value = await api.get<unknown>('/axiom-concerns', { signal })
    if (!Array.isArray(value)) throw new Error('Invalid axiom concern response')
    return value as AxiomConcern[]
  },
}
