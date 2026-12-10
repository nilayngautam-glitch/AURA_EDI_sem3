# MCIA action ranking

## Report-aligned scoring

The default utility is `0.40 R + 0.25 F - 0.20 M - 0.15 T`, where R is the retention-benefit proxy, F is segment fit, M is estimated monetary cost, and T is estimated turnaround. Compute each criterion's minimum and maximum **after** eligibility filtering. Normalize each value with `(value - min) / (max - min)`. A constant criterion contributes zero. Scores are comparable within the eligible set for one customer and policy snapshot.

The six actions use different need signals. Billing assistance uses failures, overdue days and disputes. Priority support uses ticket counts, unresolved tickets, downtime and API errors. Onboarding uses low login and feature usage plus inactivity. Success follow-up uses satisfaction, inactivity and unresolved tickets. Retention discount uses dissatisfaction, approaching renewal and payment failures. Contract review uses approaching renewal. Numeric features scale to [0, 1] using the thresholds in the scoring code. A matching diagnosis adds up to 0.10 to a nonzero signal, capped at 1. The strongest signal supplies the action's need score.

Segment and subscription plan are mapped in order from Basic to Enterprise. The action-specific affinity can favor either end. Onboarding also favors shorter tenure and contract review favors longer tenure, up to 24 months. Available fit inputs are averaged, with neutral fit of 0.5 when none are available. Raw benefit is `churn_score * (0.85 * need + 0.15 * fit)`. A preview without a saved risk score uses the parenthesized affinity directly and records no model probability. Since the churn score is constant across one customer's candidates, a positive score scales the raw benefit but cancels during min-max normalization. These are deterministic heuristics. They do not estimate treatment effects, retention lift, ROI, or successful intervention probability.

| Action | Demo cost units | Estimated business days |
|---|---:|---:|
| Billing assistance | 20 | 2 |
| Priority technical support | 35 | 2 |
| Product onboarding | 25 | 3 |
| Customer-success follow-up | 10 | 1 |
| Retention discount | 80 | 1 |
| Contract review | 30 | 3 |

## Policy and compatibility

- Customer eligibility retains the existing billing, support, usage, discount and renewal rules, plus tenant exclusions and the maximum relative money rating. Renewal on day zero is in the renewal window.
- Owners and admins can set `max_action_cost` and `cooldown_days` through `PUT /api/settings/mcia/policy`. The default is a null ceiling and zero cooldown days. The budget is a per-action ceiling. Cooldown checks the last recorded execution of the same action for the same tenant and customer. These checks apply when a recommendation is generated.
- With no configured currency estimates, the budget and scoring use the table's demo units. A complete set of tenant costs supplies a comparable estimate basis. With a ceiling and partial configured costs, unpriced actions are excluded. Without a ceiling, partial configured costs stay available as metadata and ranking uses demo costs for comparison.
- Tenants with no saved weights use `report-v2`. Explicitly stored Money, Time, Relation and Feasibility weights keep `legacy-v1` rating-based scoring. Owners can opt in to the new criteria in Settings or send the canonical keys `retention_benefit`, `segment_fit`, `monetary_cost`, and `turnaround_time` to `PUT /api/settings/mcia`. Each full set of finite nonnegative inputs is normalized. The Settings API exposes `mcia_mode` and `mcia_effective_weights`; its legacy `mcia_weights` field remains available. Old scores are read from storage.
- For new recommendations, `mcia.breakdown` stores the scoring mode, raw and normalized values, canonical weights, signed contributions, full utility, rank, eligibility, cost basis, and supporting features and diagnosis references. The existing flat `mcia_score` and rating keys remain. On report-mode results, the flat legacy `weights` keys are compatibility aliases for the canonical coefficient positions. Consult the breakdown for criterion semantics.

Human approval and the existing idempotent simulated execution path are unchanged.

## Verified examples

These examples used the fitted churn model and rows from the supplied synthetic held-out CSV. Scores are from the same default MCIA policy with no cooldown history.

| Synthetic customer | Recorded inputs | Ranking by utility |
|---|---|---|
| `CUST_06897` | Basic segment and plan, two payment failures, 12 overdue days, one support ticket and none unresolved | Billing assistance **0.4950**, contract review **0.0072**, success follow-up **0.0000**, priority support **−0.1615** |
| `CUST_09146` | Basic segment, Standard plan, four support tickets and three unresolved, one payment failure and seven overdue days | Priority support **0.1250**, billing assistance **0.0950**, success follow-up **0.0357**, contract review **−0.0130** |

Billing affinity and payment evidence favor the first customer's highest-ranked action. Unresolved tickets give the second customer's support intervention a higher benefit proxy, enough to outweigh its higher estimated cost.
