import { useState, useEffect, useCallback } from 'react';

/**
 * Generic hook for async API calls with loading/error states.
 * @template T
 * @param {() => Promise<T>} fetchFn
 * @param {Array<unknown>} deps
 * @returns {{ data: T|null, loading: boolean, error: string|null, refetch: () => void }}
 */
export function useApi(fetchFn, deps = []) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchFn()
      .then(setData)
      .catch((err) => setError(err.message || 'An error occurred'))
      .finally(() => setLoading(false));
  }, deps);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}
