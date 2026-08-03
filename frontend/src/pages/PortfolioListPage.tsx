import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { EmptyState, Skeleton } from "../components/common";
import { portfolioApi } from "../lib/endpoints";
import { formatDateTime } from "../lib/format";

export function PortfolioListPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["portfolios"],
    queryFn: portfolioApi.list,
  });

  return (
    <div>
      <div className="topbar">
        <h1>Portfolios</h1>
        <Link to="/portfolios/new" className="btn btn-primary">
          + New portfolio
        </Link>
      </div>

      <div className="card">
        {isLoading && (
          <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
            <Skeleton height="1.5rem" />
            <Skeleton height="1.5rem" />
            <Skeleton height="1.5rem" />
          </div>
        )}
        {isError && <EmptyState title="Could not load portfolios" description="Check your connection and try again." />}
        {data && data.length === 0 && (
          <EmptyState
            title="No portfolios yet"
            description="Create your first portfolio to start adding positions and running analytics."
          />
        )}
        {data && data.length > 0 && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Base currency</th>
                  <th>Status</th>
                  <th>Positions</th>
                  <th>Last updated</th>
                </tr>
              </thead>
              <tbody>
                {data.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <Link to={`/portfolios/${p.id}`}>{p.name}</Link>
                    </td>
                    <td>{p.base_currency}</td>
                    <td>
                      <span className={`badge badge-${p.status === "active" ? "valid" : "incomplete"}`}>
                        {p.status}
                      </span>
                    </td>
                    <td>{p.position_count}</td>
                    <td>{formatDateTime(p.updated_at)}</td>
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
