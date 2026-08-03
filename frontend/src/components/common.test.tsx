import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { EmptyState, QualityBadge, StatCard } from "./common";

describe("QualityBadge", () => {
  it("renders a human-readable label for a known status", () => {
    render(<QualityBadge status="stale" />);
    expect(screen.getByText("Stale")).toBeInTheDocument();
  });
});

describe("StatCard", () => {
  it("renders the label and value", () => {
    render(<StatCard label="Sharpe ratio" value="1.23" />);
    expect(screen.getByText("Sharpe ratio")).toBeInTheDocument();
    expect(screen.getByText("1.23")).toBeInTheDocument();
  });
});

describe("EmptyState", () => {
  it("renders a title and optional description", () => {
    render(<EmptyState title="No portfolios yet" description="Create one to get started." />);
    expect(screen.getByText("No portfolios yet")).toBeInTheDocument();
    expect(screen.getByText("Create one to get started.")).toBeInTheDocument();
  });
});
