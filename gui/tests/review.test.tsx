import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ReviewResult } from "@/app/(dashboard)/explainer/review-panel";
import type { Schemas } from "@/lib/api/client";
import { reviewFallbackText } from "@/lib/labels";
import newsFixture from "./fixtures/review-news.json";
import infeasibleFixture from "./fixtures/review-infeasible.json";

// Fixtures are real API outputs (synthetic snapshot, fixture news, scripted model), passed through api.sanitize.public().
const withNews = newsFixture as unknown as Schemas["PortfolioReviewResponse"];
const infeasible = infeasibleFixture as unknown as Schemas["PortfolioReviewResponse"];

describe("ReviewResult", () => {
  it("renders rationale, risk and news as separate sections with dates and sources", () => {
    render(<ReviewResult review={withNews} />);
    for (const name of ["Why this portfolio", "Explanation", "Historical risk", "Recent news"]) {
      expect(screen.getByRole("region", { name })).toBeInTheDocument();
    }
    const news = screen.getByRole("region", { name: "Recent news" });
    expect(within(news).getByText("Conflicting reports")).toBeInTheDocument();
    expect(within(news).getByText(/Wire One, 1 Dec 2026/)).toBeInTheDocument();
    expect(within(news).getByText(/Wire Two, 1 Dec 2026/)).toBeInTheDocument();
    expect(within(news).getByText(/publication delay not confirmed/)).toBeInTheDocument();
    for (const link of within(news).getAllByRole("link")) {
      expect(link).toHaveAttribute("rel", "noopener noreferrer nofollow");
      expect(link.getAttribute("href")).toMatch(/^https:\/\//);
    }
    expect(screen.getByText("Question answered")).toBeInTheDocument();
  });

  it("shows exact allocation strings unchanged", () => {
    render(<ReviewResult review={withNews} />);
    const allocation = withNews.allocation!;
    const ticker = Object.keys(allocation.target_amounts).find((t) => allocation.weights[t] > 0)!;
    expect(screen.getByText(allocation.target_amounts[ticker])).toBeInTheDocument();
  });

  it("labels the infeasible illustration and the unsupported forecast", () => {
    render(<ReviewResult review={infeasible} />);
    expect(screen.getByText("No portfolio meets your limits")).toBeInTheDocument();
    expect(screen.getByText("Illustration only: does not meet your limits")).toBeInTheDocument();
    expect(screen.getByText("Outside this review")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Allocate my amount here" })).not.toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "Recent news" })).getByText("not_requested")).toBeInTheDocument();
  });

  it("offers allocation only on real candidates", () => {
    render(<ReviewResult review={withNews} onAllocate={() => undefined} />);
    expect(screen.getAllByRole("button", { name: "Allocate my amount here" })).toHaveLength(
      withNews.candidates.filter((c) => c.kind !== "illustration").length);
  });
});

describe("reviewFallbackText", () => {
  it("explains validation failures and unknown codes readably", () => {
    expect(reviewFallbackText("invalid_plan:cross_candidate_block")).toBe("The AI plan failed validation (cross candidate block).");
    expect(reviewFallbackText("model_unavailable")).toMatch(/not configured/);
    expect(reviewFallbackText("brand_new")).toBe("brand new");
  });
});
