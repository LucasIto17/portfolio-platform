import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Banner, EmptyState, QualityBadge, Skeleton } from "../components/common";
import { ApiError } from "../lib/api";
import { instrumentApi, portfolioApi, positionApi, analyticsApi } from "../lib/endpoints";
import { usePortfolioAnalytics } from "../lib/useAnalytics";
import type { InstrumentRead } from "../lib/types";

export function PortfolioDetailPage() {
  const { portfolioId } = useParams<{ portfolioId: string }>();
  if (!portfolioId) return null;
  return <PortfolioDetailInner portfolioId={portfolioId} />;
}

function PortfolioDetailInner({ portfolioId }: { portfolioId: string }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const portfolioQuery = useQuery({
    queryKey: ["portfolio", portfolioId],
    queryFn: () => portfolioApi.get(portfolioId),
  });
  const positionsQuery = useQuery({
    queryKey: ["positions", portfolioId],
    queryFn: () => positionApi.list(portfolioId),
  });
  const versionsQuery = useQuery({
    queryKey: ["portfolio-versions", portfolioId],
    queryFn: () => portfolioApi.versions(portfolioId),
  });

  const analytics = usePortfolioAnalytics(portfolioId);

  const [symbol, setSymbol] = useState("");
  const [quantity, setQuantity] = useState("");
  const [marketValue, setMarketValue] = useState("");
  const [purchasePrice, setPurchasePrice] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [addError, setAddError] = useState<string | null>(null);
  const [searchResults, setSearchResults] = useState<InstrumentRead[] | null>(null);
  const [isSearching, setIsSearching] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [importSummary, setImportSummary] = useState<string | null>(null);

  const invalidatePositions = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["positions", portfolioId] }),
      queryClient.invalidateQueries({ queryKey: ["portfolios"] }),
    ]);

  const addPositionMutation = useMutation({
    mutationFn: () =>
      positionApi.add(portfolioId, {
        symbol: symbol.toUpperCase(),
        quantity: quantity || undefined,
        market_value: marketValue || undefined,
        purchase_price: purchasePrice || undefined,
        currency,
      }),
    onSuccess: async () => {
      setSymbol("");
      setQuantity("");
      setMarketValue("");
      setPurchasePrice("");
      setSearchResults(null);
      setAddError(null);
      await invalidatePositions();
    },
    onError: (err) => setAddError(err instanceof ApiError ? String(err.detail) : "Could not add position"),
  });

  const removePositionMutation = useMutation({
    mutationFn: (positionId: string) => positionApi.remove(positionId),
    onSuccess: invalidatePositions,
  });

  const importCsvMutation = useMutation({
    mutationFn: (file: File) => positionApi.importCsv(portfolioId, file),
    onSuccess: async (result) => {
      setImportSummary(
        `Imported ${result.imported_count}, skipped ${result.skipped_count}${
          result.errors.length ? `: ${result.errors.map((e) => `row ${e.row_number}: ${e.message}`).join("; ")}` : ""
        }`,
      );
      await invalidatePositions();
    },
  });

  const updatePositionMutation = useMutation({
    mutationFn: ({ positionId, quantity }: { positionId: string; quantity: string }) =>
      positionApi.update(positionId, { quantity }),
    onSuccess: invalidatePositions,
  });

  const duplicateMutation = useMutation({
    mutationFn: () => portfolioApi.duplicate(portfolioId, `${portfolioQuery.data?.name} (copy)`),
    onSuccess: async (clone) => {
      await queryClient.invalidateQueries({ queryKey: ["portfolios"] });
      navigate(`/portfolios/${clone.id}`);
    },
  });

  const archiveMutation = useMutation({
    mutationFn: () => portfolioApi.archive(portfolioId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["portfolio", portfolioId] });
      await queryClient.invalidateQueries({ queryKey: ["portfolios"] });
    },
  });

  const exportMutation = useMutation({
    mutationFn: async (format: "csv" | "xlsx") => {
      const blob = await analyticsApi.exportBlob(portfolioId, format);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${portfolioQuery.data?.name ?? "portfolio"}.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    },
  });

  const onSearch = async () => {
    if (!symbol) return;
    setIsSearching(true);
    try {
      const { results } = await instrumentApi.search(symbol);
      setSearchResults(results);
    } finally {
      setIsSearching(false);
    }
  };

  if (portfolioQuery.isLoading) return <Skeleton height="8rem" />;
  if (portfolioQuery.isError || !portfolioQuery.data) {
    return <EmptyState title="Portfolio not found" description="It may have been archived or you may not have access." />;
  }

  const portfolio = portfolioQuery.data;

  return (
    <div>
      <div className="topbar">
        <div>
          <h1>{portfolio.name}</h1>
          <p className="text-muted">
            {portfolio.base_currency} &middot;{" "}
            <span className={`badge badge-${portfolio.status === "active" ? "valid" : "incomplete"}`}>
              {portfolio.status}
            </span>
            {portfolio.allow_short_positions ? " · Short positions permitted" : ""}
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <Link to={`/portfolios/${portfolioId}/performance`} className="btn">
            Performance
          </Link>
          <Link to={`/portfolios/${portfolioId}/risk`} className="btn">
            Risk
          </Link>
          <button className="btn" onClick={() => duplicateMutation.mutate()} disabled={duplicateMutation.isPending}>
            Duplicate
          </button>
          {portfolio.status === "active" && (
            <button className="btn btn-danger" onClick={() => archiveMutation.mutate()}>
              Archive
            </button>
          )}
        </div>
      </div>

      <div className="card">
        <div className="card-title">
          <h2>Analytics</h2>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            <button className="btn btn-primary" onClick={analytics.run} disabled={analytics.isRunning}>
              {analytics.isRunning ? "Running…" : "Run analytics"}
            </button>
            <button className="btn" onClick={() => exportMutation.mutate("csv")} disabled={exportMutation.isPending}>
              Export CSV
            </button>
            <button className="btn" onClick={() => exportMutation.mutate("xlsx")} disabled={exportMutation.isPending}>
              Export Excel
            </button>
          </div>
        </div>
        {analytics.error && (
          <Banner kind="error">
            {analytics.error instanceof ApiError ? String(analytics.error.detail) : "Analytics run failed"}
          </Banner>
        )}
        {!analytics.isFetched && !analytics.isRunning && (
          <p className="text-muted">
            Run analytics to calculate valuation, weights, returns, risk and benchmark comparison — then
            view results on the Performance and Risk pages.
          </p>
        )}
        {analytics.result && (
          <p className="text-muted">
            NAV {analytics.result.nav} {analytics.result.base_currency} as of{" "}
            {new Date(analytics.result.as_of).toLocaleString()}. See the Performance and Risk pages for
            full results.
          </p>
        )}
      </div>

      <div className="card">
        <div className="card-title">
          <h2>Add position</h2>
        </div>
        {addError && <Banner kind="error">{addError}</Banner>}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addPositionMutation.mutate();
          }}
        >
          <div className="form-row">
            <div className="form-field">
              <label htmlFor="symbol">Symbol</label>
              <div style={{ display: "flex", gap: "0.4rem" }}>
                <input
                  id="symbol"
                  required
                  value={symbol}
                  onChange={(e) => setSymbol(e.target.value)}
                  placeholder="AAPL"
                />
                <button type="button" className="btn" onClick={onSearch} disabled={isSearching}>
                  Search
                </button>
              </div>
            </div>
            <div className="form-field">
              <label htmlFor="quantity">Quantity</label>
              <input id="quantity" value={quantity} onChange={(e) => setQuantity(e.target.value)} placeholder="e.g. 100" />
            </div>
            <div className="form-field">
              <label htmlFor="market_value">Or market value</label>
              <input
                id="market_value"
                value={marketValue}
                onChange={(e) => setMarketValue(e.target.value)}
                placeholder="e.g. 20000"
              />
            </div>
            <div className="form-field">
              <label htmlFor="purchase_price">Purchase price</label>
              <input
                id="purchase_price"
                value={purchasePrice}
                onChange={(e) => setPurchasePrice(e.target.value)}
                placeholder="optional"
              />
            </div>
            <div className="form-field">
              <label htmlFor="currency">Currency</label>
              <input id="currency" required value={currency} onChange={(e) => setCurrency(e.target.value)} />
            </div>
          </div>
          {searchResults && (
            <div style={{ marginBottom: "0.75rem" }}>
              {searchResults.length === 0 && <p className="text-muted">No matches.</p>}
              {searchResults.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  className="btn"
                  style={{ marginRight: "0.4rem", marginBottom: "0.4rem" }}
                  onClick={() => {
                    setSymbol(r.symbol);
                    setCurrency(r.currency);
                    setSearchResults(null);
                  }}
                >
                  {r.symbol} — {r.name}
                </button>
              ))}
            </div>
          )}
          <button type="submit" className="btn btn-primary" disabled={addPositionMutation.isPending}>
            {addPositionMutation.isPending ? "Adding…" : "Add position"}
          </button>
        </form>

        <div style={{ marginTop: "1rem", borderTop: "1px solid var(--color-border)", paddingTop: "1rem" }}>
          <label htmlFor="csv_file" style={{ fontWeight: 500, fontSize: "0.85rem" }}>
            Import holdings from CSV (columns: symbol, quantity or market_value or target_weight, currency)
          </label>
          <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.4rem" }}>
            <input ref={fileInputRef} type="file" accept=".csv" id="csv_file" />
            <button
              className="btn"
              onClick={() => {
                const file = fileInputRef.current?.files?.[0];
                if (file) importCsvMutation.mutate(file);
              }}
              disabled={importCsvMutation.isPending}
            >
              {importCsvMutation.isPending ? "Importing…" : "Import"}
            </button>
          </div>
          {importSummary && <p className="text-muted">{importSummary}</p>}
        </div>
      </div>

      <div className="card">
        <div className="card-title">
          <h2>Holdings</h2>
        </div>
        {positionsQuery.isLoading && <Skeleton height="4rem" />}
        {positionsQuery.data && positionsQuery.data.length === 0 && (
          <EmptyState title="No positions yet" description="Add a position above or import a CSV." />
        )}
        {positionsQuery.data && positionsQuery.data.length > 0 && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Symbol</th>
                  <th>Quantity</th>
                  <th>Purchase price</th>
                  <th>Target weight</th>
                  <th>Currency</th>
                  <th>Quality (latest run)</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {positionsQuery.data.map((p) => {
                  const valuation = analytics.result?.positions.find((pv) => pv.instrument_id === p.instrument_id);
                  return (
                    <tr key={p.id}>
                      <td>{p.symbol}</td>
                      <td>
                        <input
                          defaultValue={p.quantity}
                          style={{ width: "6rem" }}
                          onBlur={(e) => {
                            const value = e.target.value;
                            if (value && value !== p.quantity) {
                              updatePositionMutation.mutate({ positionId: p.id, quantity: value });
                            }
                          }}
                          aria-label={`Quantity for ${p.symbol}`}
                        />
                      </td>
                      <td>{p.purchase_price ?? "—"}</td>
                      <td>{p.target_weight ?? "—"}</td>
                      <td>{p.currency}</td>
                      <td>{valuation ? <QualityBadge status={valuation.quality_status} /> : "—"}</td>
                      <td>
                        <button
                          className="link-button"
                          onClick={() => removePositionMutation.mutate(p.id)}
                          aria-label={`Remove ${p.symbol}`}
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-title">
          <h2>Versions</h2>
        </div>
        {versionsQuery.data && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Version</th>
                  <th>Reason</th>
                  <th>Created at</th>
                </tr>
              </thead>
              <tbody>
                {versionsQuery.data.map((v) => (
                  <tr key={v.id}>
                    <td>{v.version_number}</td>
                    <td>{v.change_reason ?? "—"}</td>
                    <td>{new Date(v.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
