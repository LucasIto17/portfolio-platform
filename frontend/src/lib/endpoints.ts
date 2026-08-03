import { apiFetch } from "./api";
import type {
  AnalyticsRunResult,
  BenchmarkRead,
  CsvImportResult,
  InstrumentRead,
  PortfolioListItem,
  PortfolioRead,
  PortfolioVersionRead,
  PositionRead,
  TokenPair,
  UserRead,
} from "./types";

export const benchmarkApi = {
  list: () => apiFetch<BenchmarkRead[]>("/benchmarks"),
};

export const authApi = {
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    organization_name: string;
  }) => apiFetch<UserRead>("/auth/register", { method: "POST", body: payload, skipAuth: true }),

  login: (payload: { email: string; password: string }) =>
    apiFetch<TokenPair>("/auth/login", { method: "POST", body: payload, skipAuth: true }),

  me: () => apiFetch<UserRead>("/auth/me"),
};

export const portfolioApi = {
  list: () => apiFetch<PortfolioListItem[]>("/portfolios"),

  get: (id: string) => apiFetch<PortfolioRead>(`/portfolios/${id}`),

  create: (payload: {
    name: string;
    description?: string;
    base_currency: string;
    benchmark_id?: string | null;
    allow_short_positions?: boolean;
  }) => apiFetch<PortfolioRead>("/portfolios", { method: "POST", body: payload }),

  update: (
    id: string,
    payload: Partial<{
      name: string;
      description: string;
      benchmark_id: string | null;
      allow_short_positions: boolean;
    }>,
  ) => apiFetch<PortfolioRead>(`/portfolios/${id}`, { method: "PATCH", body: payload }),

  duplicate: (id: string, newName: string) =>
    apiFetch<PortfolioRead>(
      `/portfolios/${id}/duplicate?new_name=${encodeURIComponent(newName)}`,
      { method: "POST" },
    ),

  archive: (id: string) => apiFetch<PortfolioRead>(`/portfolios/${id}/archive`, { method: "POST" }),

  versions: (id: string) => apiFetch<PortfolioVersionRead[]>(`/portfolios/${id}/versions`),
};

export const positionApi = {
  list: (portfolioId: string) => apiFetch<PositionRead[]>(`/portfolios/${portfolioId}/positions`),

  add: (
    portfolioId: string,
    payload: {
      symbol: string;
      quantity?: string;
      market_value?: string;
      target_weight?: string;
      purchase_price?: string;
      currency: string;
    },
  ) =>
    apiFetch<PositionRead>(`/portfolios/${portfolioId}/positions`, {
      method: "POST",
      body: payload,
    }),

  update: (positionId: string, payload: Partial<{ quantity: string; purchase_price: string; target_weight: string }>) =>
    apiFetch<PositionRead>(`/positions/${positionId}`, { method: "PATCH", body: payload }),

  remove: (positionId: string) => apiFetch<void>(`/positions/${positionId}`, { method: "DELETE" }),

  importCsv: (portfolioId: string, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiFetch<CsvImportResult>(`/portfolios/${portfolioId}/positions/import-csv`, {
      method: "POST",
      body: formData,
      isFormData: true,
    });
  },
};

export const instrumentApi = {
  search: (query: string) =>
    apiFetch<{ query: string; results: InstrumentRead[] }>(
      `/instruments/search?q=${encodeURIComponent(query)}`,
    ),
};

export const analyticsApi = {
  run: (portfolioId: string, params: Record<string, unknown> = {}) =>
    apiFetch<AnalyticsRunResult>(`/portfolios/${portfolioId}/analytics/run`, {
      method: "POST",
      body: params,
    }),

  exportBlob: (portfolioId: string, format: "csv" | "xlsx") =>
    apiFetch<Blob>(`/portfolios/${portfolioId}/export?format=${format}`, { responseType: "blob" }),
};
