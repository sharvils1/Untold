import { Heading, Text } from "@untold/ui";
import {
  providerName,
  type DemoClaim,
  type DemoGroup,
  type DemoSourceRow,
} from "@/copy/judge-demo";
import { CATEGORY_LABEL } from "@/lib/judge/demo-world";

const KIND: Record<
  DemoGroup["kind"],
  { heading: string; id: string; lead: string; badge: string }
> = {
  contradiction: {
    heading: "Conflicts",
    id: "conflicts",
    lead: "These statements cannot both be true. The guest chose how to settle each one.",
    badge: "Conflict",
  },
  variation: {
    heading: "Described differently",
    id: "variations",
    lead: "The assistants describe the same thing in ways that do not rule each other out.",
    badge: "Described differently",
  },
  agreement: {
    heading: "Agreement",
    id: "agreement",
    lead: "More than one source says the same thing. Agreement is a stronger hint, not proof.",
    badge: "Agreement",
  },
  unique: {
    heading: "Mentioned by one source",
    id: "unique",
    lead: "Only one source said this. Others staying quiet is not disagreement.",
    badge: "One source",
  },
};
const ORDER: DemoGroup["kind"][] = ["contradiction", "variation", "agreement", "unique"];

const REVIEW: Record<DemoSourceRow["review"]["status"], string> = {
  confirmed: "Confirmed by the guest",
  edited: "Edited by the guest",
  rejected: "Rejected by the guest",
};

const pill = "rounded-pill border border-border-strong px-3 py-0.5 text-xs text-muted";

function ClaimView({ claim }: { claim: DemoClaim }) {
  return (
    <li className="rounded-card border border-border bg-bg-deep/40 p-4">
      <p className="text-xs font-semibold uppercase tracking-[0.2em] text-accent">
        {providerName(claim.provider)} <span className="text-muted">(synthetic)</span>
      </p>
      <p className="mt-1 text-text">
        <span className="font-semibold">{claim.label}:</span> {claim.value}
      </p>
      <p className="mt-1 text-sm text-muted">
        {claim.basis === "explicit" ? "Stated" : claim.basis === "inferred" ? "Inferred" : "Mixed"},{" "}
        {Math.round(claim.confidence * 100)}% confidence. {claim.evidence}
      </p>
    </li>
  );
}

function decisionText(group: DemoGroup): string {
  const d = group.decision;
  if (d.action === "defer") return "The guest is deciding later. Nothing has been settled.";
  if (d.action === "keep_multiple") return "The guest kept both statements together.";
  if (d.action === "edit") return `The guest wrote their own version: \u201c${d.label}\u201d.`;
  const source = group.claims.find((c) => c.label === d.label && c.value === d.value);
  return source
    ? `The guest accepted ${providerName(source.provider)}'s wording.`
    : "The guest accepted this statement.";
}

const OUTCOME: Record<DemoGroup["outcome"], { label: string; text: string }> = {
  public: {
    label: "Promoted to the public identity",
    text: "The guest chose to publish this, so it is on their public page.",
  },
  private: {
    label: "Not promoted to the public identity",
    text: "This is a synthetic source observation. The guest kept it in their own private identity, so it never appears on their public page. It is sample content for a fictional guest, not any real person\u2019s private statement.",
  },
  undecided: {
    label: "Not promoted to the public identity",
    text: "The guest has not decided yet, so it is not in the identity at all. It is a synthetic source observation.",
  },
};

/** Which outcome each source observation reached, by source and (reviewed) wording. */
function outcomes(groups: DemoGroup[]): Map<string, DemoGroup["outcome"]> {
  const map = new Map<string, DemoGroup["outcome"]>();
  for (const g of groups) for (const c of g.claims) map.set(`${c.provider}|${c.label}`, g.outcome);
  return map;
}

/** Said once, above everything else: the two things this page keeps apart. */
export function Legend() {
  return (
    <div className="grid max-w-3xl gap-3 md:grid-cols-2">
      <div className="rounded-card border border-border bg-surface p-4">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-accent">
          Source observation
        </p>
        <Text size="small" className="mt-1">
          Something an assistant said about the guest. Here they are synthetic samples written for
          the demo, not output from a real assistant. An observation is only a proposal.
        </Text>
      </div>
      <div className="rounded-card border border-border bg-surface p-4">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-accent">
          Public identity
        </p>
        <Text size="small" className="mt-1">
          Only what the guest chose to publish. Some observations are never promoted to it: they are
          rejected, left undecided, or kept private. The guest&rsquo;s public page shows no
          unpromoted observation.
        </Text>
      </div>
    </div>
  );
}

export function Sources({
  sources,
  groups,
}: {
  sources: { provider: string; name: string; rows: DemoSourceRow[] }[];
  groups: DemoGroup[];
}) {
  const reached = outcomes(groups);
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {sources.map((s) => (
        <section
          key={s.provider}
          aria-labelledby={`source-${s.provider}`}
          className="rounded-card border border-border bg-surface p-5"
        >
          <Heading as="h3" size="subheading" id={`source-${s.provider}`}>
            {s.name} <span className="text-muted">(synthetic sample)</span>
          </Heading>
          <ul className="mt-4 grid gap-3">
            {s.rows.map((r) => (
              <li key={r.id} className="rounded-card border border-border bg-bg-deep/40 p-4">
                <p className="text-text">
                  <span className="font-semibold">{r.label}:</span> {r.value}
                </p>
                <p className="mt-1 text-sm text-muted">
                  {r.evidence_kind === "inference" ? "Inferred" : "Stated"},{" "}
                  {Math.round(r.confidence * 100)}% confidence
                </p>
                <p className="mt-2 flex flex-wrap items-center gap-2">
                  <span className={pill}>Source observation (synthetic)</span>
                  <span className={pill}>{REVIEW[r.review.status]}</span>
                  <span
                    className={
                      reached.get(`${s.provider}|${r.review.label}`) === "public"
                        ? "rounded-pill border border-accent px-3 py-0.5 text-xs text-accent-strong"
                        : pill
                    }
                  >
                    {OUTCOME[reached.get(`${s.provider}|${r.review.label}`) ?? "undecided"].label}
                  </span>
                  <span className="text-xs text-muted">
                    {CATEGORY_LABEL[r.category] ?? r.category}
                  </span>
                </p>
                {r.review.status === "edited" ? (
                  <p className="mt-2 text-sm text-accent-strong">
                    Now reads: &ldquo;{r.review.value}&rdquo;
                  </p>
                ) : null}
                {r.review.status === "rejected" ? (
                  <p className="mt-2 text-sm text-muted">
                    Left out of the comparison. It stays in the review history.
                  </p>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

export function Groups({ groups }: { groups: DemoGroup[] }) {
  return (
    <div className="grid gap-12">
      {ORDER.map((kind) => {
        const items = groups.filter((g) => g.kind === kind);
        if (items.length === 0) return null;
        const meta = KIND[kind];
        return (
          <section
            key={kind}
            id={meta.id}
            aria-labelledby={`h-${meta.id}`}
            className="scroll-mt-20"
          >
            <Heading as="h3" size="heading" id={`h-${meta.id}`}>
              {meta.heading}
            </Heading>
            <Text tone="muted" size="small" className="mt-1">
              {meta.lead}
            </Text>
            <ul className="mt-5 grid gap-5 lg:grid-cols-2">
              {items.map((g) => (
                <li key={g.key} className="rounded-card border border-border bg-surface p-5">
                  <p className="flex flex-wrap gap-2">
                    <span className={pill}>{meta.badge}</span>
                    <span className={pill}>{CATEGORY_LABEL[g.category] ?? g.category}</span>
                  </p>
                  <Heading as="h4" size="subheading" className="mt-3">
                    {g.title}
                  </Heading>
                  <Text tone="muted" size="small" className="mt-1">
                    {g.reason}
                  </Text>
                  <ul className="mt-4 grid gap-3">
                    {g.claims.map((c) => (
                      <ClaimView key={`${c.provider}-${c.label}`} claim={c} />
                    ))}
                  </ul>
                  {g.not_mentioned_by.length > 0 ? (
                    <Text tone="muted" size="small" className="mt-3">
                      Not mentioned by {g.not_mentioned_by.map(providerName).join(" or ")}. Silence
                      is not disagreement.
                    </Text>
                  ) : null}
                  <div className="mt-4 rounded-card border border-border-strong p-3">
                    <Text size="small">{decisionText(g)}</Text>
                    <p
                      className={
                        g.outcome === "public"
                          ? "mt-2 inline-block rounded-pill border border-accent px-3 py-0.5 text-xs text-accent-strong"
                          : "mt-2 inline-block rounded-pill border border-border-strong px-3 py-0.5 text-xs text-muted"
                      }
                    >
                      {OUTCOME[g.outcome].label}
                    </p>
                    <Text size="small" tone="muted" className="mt-1">
                      {OUTCOME[g.outcome].text}
                    </Text>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
