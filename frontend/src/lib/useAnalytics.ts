import { useQueryClient, useQuery, useMutation } from "@tanstack/react-query";
import { analyticsApi } from "./endpoints";
import type { AnalyticsRunResult } from "./types";

export function analyticsQueryKey(portfolioId: string) {
  return ["analytics", portfolioId] as const;
}

/**
 * Analytics runs are triggered manually (they call the market-data provider
 * and can take a moment), so this wraps a query that is cache-only (never
 * auto-fetches) plus a mutation that populates that same cache entry — the
 * Performance and Risk pages both read from `analyticsQueryKey`, so running
 * once from the portfolio detail page is enough for both dashboards.
 */
export function usePortfolioAnalytics(portfolioId: string) {
  const queryClient = useQueryClient();

  const query = useQuery<AnalyticsRunResult>({
    queryKey: analyticsQueryKey(portfolioId),
    queryFn: () => analyticsApi.run(portfolioId),
    enabled: false,
    staleTime: Infinity,
  });

  const runMutation = useMutation({
    mutationFn: () => analyticsApi.run(portfolioId),
    onSuccess: (result) => {
      queryClient.setQueryData(analyticsQueryKey(portfolioId), result);
    },
  });

  return {
    result: query.data,
    isFetched: query.isFetched || runMutation.isSuccess,
    run: () => runMutation.mutate(),
    isRunning: runMutation.isPending,
    error: runMutation.error,
  };
}
