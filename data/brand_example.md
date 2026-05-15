# Example Brand Guidelines (Synthetic / Demo)

**This is a synthetic brand book for demo purposes only.** Not affiliated
with any real brand. Used by `brand_agent.py` as the default brand
ruleset when no brand-specific file is found.

For the demo runs against the Pringles example promotions, this brand
book is what `brand_agent.py` retrieves against.

---

## BRAND.VOICE.tone

Voice attributes:
- Playful, never serious-corporate
- Confident but never aggressive
- Direct, plain language; avoid marketing fluff
- Sentence case in all headlines (no ALL CAPS)
- Exclamation points: max one per piece of creative

Banned tones:
- Urgent / desperate ("act now or miss out!")
- Authoritative / medical ("doctors recommend")
- Comparative without substantiation ("better than [competitor]")

---

## BRAND.CLAIMS.banned

Claims this brand does not make under any circumstances:
- "Healthy" or "health food" (the products are snacks; positioning as
  health food is off-brand)
- "Diet" or weight-loss claims
- Medical or therapeutic benefits
- Specific nutritional superlatives without backing data ("highest
  fiber", "lowest sodium")

Approved positioning language:
- "Tasty", "snackable", "shareable"
- "Whole grain" (if product contains ≥51% whole grain by weight)
- "Made with [ingredient]" (factually accurate ingredient callouts)

---

## BRAND.RETAILER.exclusivity_program

This brand participates in retailer exclusivity programs as follows:
- Walmart Memorial Day weekend: full participation, no concurrent
  promotions at Amazon or Target with same or deeper discount during
  the exclusivity window
- Walmart Black Friday week: full participation, same restriction
- Other holiday windows: no formal exclusivity, free to run parallel

---

## BRAND.REVIEW.thresholds

Promotional campaigns require additional internal review based on
spend:
- Under $250K: brand manager approval only
- $250K – $1M: brand manager + legal review
- $1M – $5M: brand manager + legal + CMO review
- Over $5M: full executive committee review

Influencer-driven campaigns specifically:
- Under $500K: brand team review of influencer talent and copy
- $500K – $1M: brand team + legal disclosure review
- Over $1M: full agency-of-record involvement required

Promotions sitting close to a threshold (within 10%) should be flagged
for human review rather than auto-approved.

---

## BRAND.INFLUENCER.disclosure

In addition to FTC and retailer requirements, this brand requires:
- Influencer's first-line caption: "[paid partnership with [brand]]"
  or "#ad" + the brand handle
- Video disclosure: verbal mention within first 10 seconds
- Influencer must have actually tasted/used the product before posting

---

## How to cite

Use rule_id format `BRAND.<SECTION>.<rule>`. Reference the section
above in citation.excerpt.
