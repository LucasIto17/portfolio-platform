import { Banner } from "./common";

export function PhaseDPlaceholder({
  title,
  description,
  plannedFeatures,
}: {
  title: string;
  description: string;
  plannedFeatures: string[];
}) {
  return (
    <div>
      <h1>{title}</h1>
      <Banner kind="info">
        Scaffolded, not yet implemented. This route and its API contract exist so the
        information architecture is visible today; the backend returns{" "}
        <code>501 Not Implemented</code> for the corresponding endpoints. See{" "}
        <code>docs/production-readiness.md</code> for the honest status of every module.
      </Banner>
      <div className="card">
        <p>{description}</p>
        <h3>Planned functionality</h3>
        <ul>
          {plannedFeatures.map((feature) => (
            <li key={feature}>{feature}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
