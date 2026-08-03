import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../lib/auth";

const NAV_SECTIONS: { title: string; items: { to: string; label: string }[] }[] = [
  {
    title: "Portfolios",
    items: [
      { to: "/portfolios", label: "Portfolio list" },
    ],
  },
  {
    title: "Analysis",
    items: [
      { to: "/methodology", label: "Methodology & assumptions" },
    ],
  },
  {
    title: "Phase D (scaffolded)",
    items: [
      { to: "/optimisation", label: "Optimisation lab" },
      { to: "/efficient-frontier", label: "Efficient frontier" },
      { to: "/scenarios", label: "Scenario & stress testing" },
      { to: "/rebalancing", label: "Rebalancing" },
      { to: "/macro", label: "Macro dashboard" },
      { to: "/data-quality", label: "Data-quality centre" },
      { to: "/reports", label: "Report centre" },
      { to: "/admin", label: "Administration" },
    ],
  },
];

export function Layout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();

  return (
    <div className="app-shell">
      <nav className="app-nav">
        <div className="app-nav-brand">Portfolio Platform</div>
        {NAV_SECTIONS.map((section) => (
          <div key={section.title}>
            <div className="app-nav-section">{section.title}</div>
            {section.items.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) => (isActive ? "active" : undefined)}
              >
                {item.label}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <main className="app-main">
        <div className="topbar">
          <div />
          <div className="topbar-user">
            {user?.email} &middot; {user?.role_name}{" "}
            <button className="link-button" onClick={logout} style={{ marginLeft: 8 }}>
              Sign out
            </button>
          </div>
        </div>
        {children}
      </main>
    </div>
  );
}
