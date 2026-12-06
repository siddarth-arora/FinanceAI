"use client";

import clsx from "clsx";
import { ExternalLink, Loader2, Newspaper, ShieldAlert, Sparkles, Square } from "lucide-react";
import { useRef, useState } from "react";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorCard, Footnote, Note, Select, Switch } from "@/components/ui/primitives";
import { ApiError, type Schemas } from "@/lib/api/client";
import { useHealth, useReview, type ReviewParams } from "@/lib/api/queries";
import { dateLong, dateTime, isValidAmount, money, pct, ratio, type Currency } from "@/lib/format";
import {
  EMPHASIS_LABELS, NEWS_REASON_TEXT, NEWS_STATUS_TEXT, PROFILE_LABELS, PROFILE_NAMES, reviewFallbackText, warningText,
  type Emphasis, type ProfileName,
} from "@/lib/labels";

type Review = Schemas["PortfolioReviewResponse"];
type Candidate = Schemas["ReviewCandidate"];

const RISK_KINDS = new Set(["risk", "warning", "preference_breach"]);

function Section({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <section aria-label={title} className="border-t border-border pt-4">
      <h3 className="text-sm font-semibold text-text">{title}</h3>
      {subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}
      <div className="mt-3">{children}</div>
    </section>
  );
}

function CandidateCard({ candidate, onAllocate, allocating }: {
  candidate: Candidate; onAllocate?: (id: string) => void; allocating?: boolean;
}) {
  const illustration = candidate.kind === "illustration";
  return (
    <div className={clsx("rounded-xl border p-3", candidate.highlighted ? "border-primary" : "border-border",
      illustration && "border-dashed")}>
      <div className="flex flex-wrap items-center gap-2">
        <p className="text-sm font-semibold text-text">{candidate.label}</p>
        {candidate.highlighted && <Badge tone="primary">Matches your emphasis</Badge>}
        {illustration && <Badge tone="warning">Illustration only: does not meet your limits</Badge>}
        <span className="text-xs text-muted">Frontier point {candidate.frontier_index}</span>
      </div>
      <dl className="mt-2 grid grid-cols-3 gap-2 text-xs">
        <div><dt className="text-muted">Volatility</dt><dd className="font-semibold">{pct(candidate.volatility)}</dd></div>
        <div><dt className="text-muted">Hist. return</dt><dd className="font-semibold">{pct(candidate.expected_return)}</dd></div>
        <div><dt className="text-muted">Sharpe</dt><dd className="font-semibold">{ratio(candidate.sharpe_ratio)}</dd></div>
      </dl>
      <p className="mt-2 text-xs text-slate-700">{candidate.selection.description}</p>
      {candidate.unmet_limits.map((limit) => (
        <p key={limit.limit} className="mt-1 text-xs text-warning">
          {limit.limit === "max_volatility" ? "Maximum volatility" : "Minimum return"} requested {pct(limit.requested)};
          this point has {pct(limit.candidate_value)}.
        </p>
      ))}
      {candidate.warnings.length > 0 && (
        <ul className="mt-2 space-y-0.5 text-xs text-warning">
          {candidate.warnings.map((code) => <li key={code}>{warningText(code)}</li>)}
        </ul>
      )}
      {onAllocate && !illustration && (
        <Button size="sm" className="mt-2" disabled={allocating} onClick={() => onAllocate(candidate.id)}>
          Allocate my amount here
        </Button>
      )}
    </div>
  );
}

function NewsSection({ news }: { news: Review["news"] }) {
  return (
    <Section title="Recent news" subtitle="Reported context only. It never changes a weight, metric or amount.">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Badge tone={news.status === "available" ? "primary" : news.status === "unavailable" ? "warning" : "neutral"}>
          <Newspaper className="h-3 w-3" /> {news.status}
        </Badge>
        {news.reason && <Badge tone="warning">{news.reason}</Badge>}
        {news.freshness_label && <span className="text-muted">{news.freshness_label}</span>}
      </div>
      <p className="mt-2 text-xs text-slate-700">
        {NEWS_STATUS_TEXT[news.status]} {news.reason ? NEWS_REASON_TEXT[news.reason] ?? "" : ""}
      </p>
      {news.window_start && news.window_end && (
        <p className="mt-1 text-xs text-muted">
          {news.provider} · window {dateLong(news.window_start)} to {dateLong(news.window_end)}
          {news.retrieved_at && <> · retrieved {dateTime(news.retrieved_at)}</>}
          {news.confirmed_delay_minutes === null && " · publication delay not confirmed by the provider"}
        </p>
      )}
      {news.coverage.length > 0 && (
        <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="News coverage by ticker">
          {news.coverage.map((row) => (
            <li key={row.ticker}><Badge tone={row.article_count ? "primary" : "neutral"}>{row.ticker}: {row.article_count}</Badge></li>
          ))}
        </ul>
      )}
      {news.findings.length > 0 && (
        <div className="mt-3 space-y-2">
          {news.findings.map((finding) => (
            <div key={finding.id} className="rounded-lg bg-surface-muted p-2.5 text-xs">
              <p className="font-semibold">
                {finding.ticker} · {finding.event_label}{" "}
                {finding.evidence_status === "conflicting" && <Badge tone="warning">Conflicting reports</Badge>}
              </p>
              <ul className="mt-1 space-y-0.5">
                {finding.evidence.map((ev) => (
                  <li key={`${ev.article_id}-${ev.span}`}>{ev.source}, {dateLong(ev.published_at)}: &ldquo;{ev.span}&rdquo;</li>
                ))}
              </ul>
              <p className="mt-1 text-muted">Worth monitoring: {finding.monitor}.</p>
            </div>
          ))}
        </div>
      )}
      {news.interpretation.mode !== "not_applicable" && (
        <p className="mt-2 text-xs text-muted">
          AI interpretation: {news.interpretation.mode}
          {news.interpretation.reason ? ` (${news.interpretation.reason})` : ""}
          {news.interpretation.mode === "llm" ? ` · ${news.interpretation.accepted} accepted` : ""}
        </p>
      )}
      {news.articles.length > 0 && (
        <ul className="mt-3 space-y-1.5 text-xs" aria-label="Articles">
          {news.articles.map((article) => (
            <li key={article.article_id}>
              <span className="font-medium text-text">{article.headline}</span>{" "}
              <span className="text-muted">({article.tickers.join(", ")}) · {article.source} · {dateTime(article.published_at)}</span>
              {article.url && (
                <a href={article.url} target="_blank" rel="noopener noreferrer nofollow" className="ml-1 inline-flex items-center text-primary hover:underline">
                  source <ExternalLink className="ml-0.5 h-3 w-3" />
                </a>
              )}
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

export function ReviewResult({ review, onAllocate, allocating }: {
  review: Review; onAllocate?: (id: string) => void; allocating?: boolean;
}) {
  const { explanation } = review;
  const labels = Object.fromEntries(review.candidates.map((c) => [c.id, c.label]));
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {explanation.mode === "llm" && <Badge tone="primary"><Sparkles className="h-3 w-3" /> AI-planned from verified facts</Badge>}
        {explanation.mode === "deterministic" && <Badge>Deterministic</Badge>}
        {explanation.mode === "fallback" && (
          <Badge tone="warning" className="whitespace-normal">AI unavailable: {reviewFallbackText(explanation.fallback_reason ?? "")}</Badge>
        )}
        {explanation.question && (explanation.question_answered
          ? <Badge tone="positive">Question answered</Badge>
          : <Badge tone="warning">{explanation.status === "unsupported" ? "Outside this review" : explanation.status === "clarification_required" ? "Needs clarification" : explanation.status === "partial" ? "Partly answered" : "Not an answer to the question"}</Badge>)}
        {review.status === "infeasible" && <Badge tone="warning"><ShieldAlert className="h-3 w-3" /> No portfolio meets your limits</Badge>}
      </div>
      {explanation.notices.map((notice) => <Note key={notice} tone="warning">{notice}</Note>)}

      <Section title="Why this portfolio" subtitle="Existing efficient-frontier points; nothing is invented or interpolated.">
        <div className="grid gap-3 md:grid-cols-2 2xl:grid-cols-3">
          {review.candidates.map((candidate) => (
            <CandidateCard key={candidate.id} candidate={candidate} onAllocate={onAllocate} allocating={allocating} />
          ))}
        </div>
      </Section>

      {explanation.blocks.length > 0 && (
        <Section title="Explanation" subtitle="Every sentence is rendered by Python from approved facts.">
          <div className="space-y-3 text-sm leading-relaxed text-slate-700">
            {explanation.blocks.map((block, index) => (
              <p key={`${block.template}-${index}`}><span className="font-semibold text-text">{block.title}:</span> {block.text}</p>
            ))}
          </div>
        </Section>
      )}

      {review.allocation && (
        <Section title={`Allocation: ${labels[review.allocation.candidate_id] ?? ""}`} subtitle={review.allocation.notice}>
          <table className="w-full text-xs">
            <thead><tr className="text-left text-muted"><th className="py-1">Ticker</th><th>Weight</th><th>Exact target</th><th>Display</th></tr></thead>
            <tbody>
              {Object.entries(review.allocation.weights).filter(([, w]) => w > 0).map(([ticker, weight]) => (
                <tr key={ticker} className="border-t border-border">
                  <td className="py-1 font-medium">{ticker}</td><td>{pct(weight, { digits: 2 })}</td>
                  <td className="font-mono">{review.allocation!.target_amounts[ticker]}</td>
                  <td>{money(review.allocation!.display.amounts[ticker] ?? "0", review.allocation!.currency as Currency, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      )}

      <Section title="Historical risk" subtitle="In-sample estimates. Weight is exposure; risk share is contribution to variance.">
        <div className="space-y-3">
          {review.candidates.map((candidate) => {
            const facts = review.risk.by_candidate[candidate.id] ?? [];
            const shares = facts.filter((f) => f.id.endsWith(".risk_share")).sort((a, b) => (b.value ?? 0) - (a.value ?? 0)).slice(0, 3);
            const core = facts.filter((f) => RISK_KINDS.has(f.kind) && !f.id.endsWith(".risk_share"));
            return (
              <div key={candidate.id} className="text-xs text-slate-700">
                <p className="font-semibold text-text">{candidate.label}</p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {[...core, ...shares].map((fact) => <li key={fact.id}>{fact.text}</li>)}
                </ul>
              </div>
            );
          })}
        </div>
      </Section>

      <NewsSection news={review.news} />

      {explanation.mandatory.length > 0 && (
        <Section title="Always shown">
          <ul className="list-disc space-y-1 pl-4 text-xs text-slate-700">
            {explanation.mandatory.map((fact) => <li key={fact.id}>{fact.text}</li>)}
          </ul>
        </Section>
      )}

      <div className="space-y-1 border-t border-border pt-3 text-xs text-muted">
        <p>{explanation.provenance}</p>
        <p>{explanation.limitations}</p>
        <p>{explanation.disclaimer}</p>
        <p>
          Snapshot {review.provenance.snapshot_id} · as of {dateTime(review.provenance.as_of)} · {review.orchestration} orchestration
          · {review.usage.model_calls} model call(s){explanation.model ? ` · ${explanation.model}` : ""}
        </p>
      </div>
    </div>
  );
}

export function ReviewPanel({ amount, currency, initialProfile }: {
  amount: string; currency: Currency; initialProfile: ProfileName;
}) {
  const health = useHealth();
  const review = useReview();
  const llmAvailable = health.data?.llm_configured ?? false;
  const newsConfigured = health.data?.news_configured ?? false;
  const [profile, setProfile] = useState<ProfileName>(initialProfile);
  const [emphasis, setEmphasis] = useState<Emphasis | "">("");
  const [maxVol, setMaxVol] = useState("");
  const [withAmount, setWithAmount] = useState(false);
  const [includeNews, setIncludeNews] = useState(false);
  const [useLlm, setUseLlm] = useState(false);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<Review | null>(null);
  const [error, setError] = useState<unknown>(undefined);
  const controller = useRef<AbortController | null>(null);
  const amountOk = isValidAmount(amount);
  const maxVolValue = maxVol.trim() === "" ? null : Number(maxVol) / 100;
  const maxVolOk = maxVolValue === null || (Number.isFinite(maxVolValue) && maxVolValue > 0 && maxVolValue <= 5);
  const tooLong = question.length > 2000;

  const run = (allocationTarget?: string) => {
    const preferences = emphasis ? { emphasis, max_volatility: maxVolValue, min_expected_return: null } : null;
    const target = allocationTarget ?? (!preferences && withAmount ? profile : null);
    const body: ReviewParams = {
      preferences, currency, include_news: includeNews, use_llm: useLlm && llmAvailable,
      question: question.trim() ? question : null,
      allocation_target: target, amount: target && amountOk ? amount : null,
    };
    controller.current = new AbortController();
    setError(undefined);
    review.mutate({ body, signal: controller.current.signal }, {
      onSuccess: setResult,
      onError: (e) => setError(e),
    });
  };

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(300px,1fr)_minmax(0,2.4fr)]">
      <div className="space-y-5">
        <Card>
          <CardHeader title="Review inputs" subtitle="Structured choices only; the server never accepts weights." />
          <div className="space-y-4">
            <div>
              <p className="mb-1.5 text-xs font-semibold text-slate-700">My emphasis (optional)</p>
              <Select label="Review emphasis" className="w-full" value={emphasis} onChange={(e) => setEmphasis(e.target.value as Emphasis | "")}>
                <option value="">None: show the three fixed profiles</option>
                {(Object.keys(EMPHASIS_LABELS) as Emphasis[]).map((value) => <option key={value} value={value}>{EMPHASIS_LABELS[value]}</option>)}
              </Select>
            </div>
            {emphasis && (
              <label className="block text-xs font-semibold text-slate-700">
                Maximum annual volatility, % (optional)
                <input inputMode="decimal" value={maxVol} onChange={(e) => setMaxVol(e.target.value)} aria-invalid={!maxVolOk}
                  className={clsx("mt-1.5 w-full rounded-xl border px-3 py-2 text-sm", maxVolOk ? "border-border" : "border-negative")} />
              </label>
            )}
            {!emphasis && (
              <>
                <Select label="Profile to allocate" className="w-full" value={profile} onChange={(e) => setProfile(e.target.value as ProfileName)}>
                  {PROFILE_NAMES.map((name) => <option key={name} value={name}>{PROFILE_LABELS[name]}</option>)}
                </Select>
                <Switch label="Include my amount" checked={withAmount && amountOk} disabled={!amountOk} onChange={setWithAmount}
                  description={amountOk ? `${money(amount, currency)} in ${PROFILE_LABELS[profile]}` : "Set a valid planned amount first"} />
              </>
            )}
            {emphasis && <p className="text-xs text-muted">With an emphasis, run the review, then choose a candidate to allocate {amountOk ? money(amount, currency) : "your amount"} to it.</p>}
          </div>
        </Card>
        <Card className="space-y-4">
          <Switch label="Include recent news" checked={includeNews} onChange={setIncludeNews}
            description={newsConfigured
              ? "Fetches attributed headlines for material holdings. News never changes a weight or amount."
              : "No news provider is configured on the server; the review will report news as unavailable."} />
          <Switch label="AI interpretation" checked={useLlm && llmAvailable} disabled={!llmAvailable} onChange={setUseLlm}
            description={llmAvailable
              ? "Sends approved facts and headlines (never credentials or links) to Groq to classify news and plan the explanation."
              : "Not configured on the server (needs GROQ_API_KEY). The deterministic review still works."} />
        </Card>
      </div>

      <div className="space-y-5">
        <Card>
          <form onSubmit={(event) => { event.preventDefault(); if (!tooLong && maxVolOk) run(); }}>
            <label htmlFor="review-question" className="text-sm font-semibold text-text">Question (optional)</label>
            <textarea id="review-question" rows={2} value={question} onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g. Why is NVDA in Balanced, and how much goes to it?"
              className={clsx("mt-2 w-full resize-y rounded-xl border px-3 py-2.5 text-sm outline-none focus:border-primary",
                tooLong ? "border-negative" : "border-border")} />
            <div className="mt-3 flex flex-wrap gap-2">
              <Button type="submit" variant="primary" disabled={review.isPending || tooLong || !maxVolOk}>
                {review.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />} Run review
              </Button>
              {review.isPending && <Button type="button" variant="ghost" onClick={() => controller.current?.abort()}><Square className="h-4 w-4" /> Cancel</Button>}
            </div>
            <Footnote>Without AI, questions are routed by fixed rules; unclear ones ask which portfolio you mean.</Footnote>
          </form>
        </Card>
        {error !== undefined && (
          <ErrorCard error={error instanceof ApiError && error.code === "rate_limited"
            ? new Error("Too many news or AI requests; try again in a minute.")
            : error instanceof DOMException ? new Error("Request cancelled.") : error} />
        )}
        {result ? (
          <Card><ReviewResult review={result} allocating={review.isPending}
            onAllocate={result.rule === "preference_buckets" && amountOk ? (id) => run(id) : undefined} /></Card>
        ) : error === undefined && (
          <EmptyState title="No review yet">Run a review to see candidates, historical risk and, if enabled, recent news.</EmptyState>
        )}
      </div>
    </div>
  );
}
