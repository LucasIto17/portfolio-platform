import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Banner } from "../components/common";
import { ApiError } from "../lib/api";
import { benchmarkApi, portfolioApi } from "../lib/endpoints";

const CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CHF"];

export function PortfolioNewPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [baseCurrency, setBaseCurrency] = useState("USD");
  const [allowShort, setAllowShort] = useState(false);
  const [benchmarkId, setBenchmarkId] = useState("");
  const [error, setError] = useState<string | null>(null);

  const benchmarksQuery = useQuery({ queryKey: ["benchmarks"], queryFn: benchmarkApi.list });

  const mutation = useMutation({
    mutationFn: () =>
      portfolioApi.create({
        name,
        description: description || undefined,
        base_currency: baseCurrency,
        allow_short_positions: allowShort,
        benchmark_id: benchmarkId || null,
      }),
    onSuccess: async (portfolio) => {
      await queryClient.invalidateQueries({ queryKey: ["portfolios"] });
      navigate(`/portfolios/${portfolio.id}`);
    },
    onError: (err) => setError(err instanceof ApiError ? String(err.detail) : "Could not create portfolio"),
  });

  return (
    <div>
      <h1>New portfolio</h1>
      <div className="card" style={{ maxWidth: 520 }}>
        {error && <Banner kind="error">{error}</Banner>}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            mutation.mutate();
          }}
        >
          <div className="form-field">
            <label htmlFor="name">Name</label>
            <input id="name" required value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="form-field">
            <label htmlFor="description">Description (optional)</label>
            <textarea
              id="description"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>
          <div className="form-row">
            <div className="form-field">
              <label htmlFor="base_currency">Base currency</label>
              <select
                id="base_currency"
                value={baseCurrency}
                onChange={(e) => setBaseCurrency(e.target.value)}
              >
                {CURRENCIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label htmlFor="allow_short">Short positions</label>
              <select
                id="allow_short"
                value={allowShort ? "yes" : "no"}
                onChange={(e) => setAllowShort(e.target.value === "yes")}
              >
                <option value="no">Not permitted</option>
                <option value="yes">Permitted</option>
              </select>
            </div>
          </div>
          <div className="form-field">
            <label htmlFor="benchmark">Benchmark (optional)</label>
            <select id="benchmark" value={benchmarkId} onChange={(e) => setBenchmarkId(e.target.value)}>
              <option value="">No benchmark</option>
              {benchmarksQuery.data?.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.symbol} — {b.name}
                </option>
              ))}
            </select>
          </div>
          <button type="submit" className="btn btn-primary" disabled={mutation.isPending}>
            {mutation.isPending ? "Creating…" : "Create portfolio"}
          </button>
        </form>
      </div>
    </div>
  );
}
