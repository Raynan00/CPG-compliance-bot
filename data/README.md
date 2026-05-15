# data/

Rule sources the agents retrieve at runtime. All public-domain or
synthetic. Nothing here requires authentication or scraping past a
robots.txt.

## Files

### FTC rules — `ftc_rules.md`

Targeted excerpts (~3K tokens) from:

- 16 CFR Part 255 (endorsements & testimonials, esp. §255.5 on
  disclosure of material connections)
- 16 CFR Part 233 (deceptive pricing — was/now, comparison to suggested
  retail, "free" claims)
- FTC Truth in Advertising business guidance (general principles)
- 3-5 recent FTC enforcement cases as concrete examples the agent can
  cite (e.g., the Skechers Shape-ups case for unsupported health
  claims)

Each rule with a stable ID the agent cites: `FTC.16CFR255.5`,
`FTC.16CFR233.1`, etc.

### Retailer policies

- `retailer_walmart.md` — Walmart Connect Open Call public submission
  guidelines, ad creative specs, restricted-category list
- `retailer_amazon.md` — Amazon Vendor Central Sponsored Products
  policies, A+ Content guidelines, restricted health/medical claims
- `retailer_target.md` — Target Roundel media kit, in-store endcap
  display rules

Each retailer file follows the same section structure so the agent
prompts can swap data without changing logic.

### Brand guidelines

- `brand_example.md` — synthetic example brand book. Explicitly labeled
  as fictional in the file header. Includes voice/tone, banned claims,
  retailer-exclusivity rules, internal review thresholds.

For demo runs against `examples/promo_*.json` we'll use the brand from
the promo if a matching file exists (`brand_pringles.md`, etc.), else
fall back to `brand_example.md`.

## Format

Each file is markdown with `## rule_id` H2 headers followed by the rule
text. The agent retrieves by keyword + structural match against these
headers.
