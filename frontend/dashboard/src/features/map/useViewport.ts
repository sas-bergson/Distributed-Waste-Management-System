import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { fetchViewport, ViewportError, type Bounds } from '../../api/viewport';

/**
 * Locations of the visible box. A new box cancels the call for the previous one (TanStack Query
 * aborts its signal), and the previous markers stay on screen until the new answer arrives.
 */
export function useViewport(bounds: Bounds | null) {
  return useQuery({
    queryKey: ['viewport', bounds],
    queryFn: ({ signal }) => fetchViewport(bounds!, signal),
    enabled: bounds !== null,
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    // A 4xx answer will not change on retry; a 503 or a network failure may.
    retry: (count, error) =>
      count < 2 && !(error instanceof ViewportError && error.status >= 400 && error.status < 500),
  });
}
