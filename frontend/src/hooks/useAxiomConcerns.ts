import { useQuery } from '@tanstack/react-query'
import { axiomConcernsApi } from '../api/axiomConcerns'

/** One shared copy of the concern list. Screens that only need it to name a
 * warning pass `enabled: false` while nothing is affected. */
export function useAxiomConcerns(enabled = true) {
  return useQuery({
    queryKey: ['axiom-concerns'],
    queryFn: ({ signal }) => axiomConcernsApi.list(signal),
    staleTime: 5 * 60_000,
    enabled,
  })
}
