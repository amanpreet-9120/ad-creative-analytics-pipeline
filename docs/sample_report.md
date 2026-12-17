# Weekly creative report: week ending 2026-12-13

Sample data for a made-up brand. Every figure is calculated in code from the pipeline's database. Creative labels: answer_key.

## Cost by angle (last 28 days)

Conversion is compared with the account-wide 3.34%; an angle needs 50+ purchases to be judged.

| Angle | Spend | Purchases | Cost per purchase | First-order ROAS | Conversion (95% range) | Verdict |
|---|---|---|---|---|---|---|
| routine | $8,783.23 | 225 | $39.04 | 1.00 | 3.21% (2.82% to 3.65%) | in line |
| problem_solution | $8,412.57 | 228 | $36.90 | 1.06 | 3.11% (2.74% to 3.53%) | in line |
| discount | $8,392.18 | 425 | $19.75 | 1.19 | 3.88% (3.54% to 4.26%) | above |
| ingredient_science | $8,178.82 | 192 | $42.60 | 0.92 | 3.40% (2.96% to 3.91%) | in line |
| social_proof | $7,703.25 | 218 | $35.34 | 1.10 | 2.78% (2.44% to 3.17%) | below |
| founder_story | $675.52 | 30 | $22.52 | 1.73 | 4.52% (3.19% to 6.39%) | not enough data |

## Customer value by angle (customers acquired up to 2026-10-14)

Revenue per customer in their first 60 days, after chargebacks, compared with the account-wide $49.45. An angle needs 50+ customers to be judged.

| Angle | Customers | 60-day value (95% range) | Repeat rate | Chargebacks | 60-day ROAS | Verdict |
|---|---|---|---|---|---|---|
| discount | 423 | $25.98 ($24.98 to $26.99) | 9.5% | 2.8% | 1.25 | below |
| problem_solution | 282 | $62.53 ($59.44 to $65.61) | 45.7% | 0.7% | 1.97 | above |
| social_proof | 252 | $56.19 ($53.20 to $59.19) | 35.7% | 0.8% | 1.71 | above |
| routine | 243 | $54.79 ($52.01 to $57.58) | 34.2% | 0.0% | 1.40 | above |
| ingredient_science | 222 | $61.85 ($58.20 to $65.50) | 41.9% | 0.5% | 1.55 | above |
| founder_story | 23 | $70.64 ($59.88 to $81.39) | 60.9% | 0.0% | 2.29 | not enough data |

## Funnel by ad (last 7 days, top 10 by spend)

Weak stage = the stage furthest below the median of ads with 20,000+ impressions, if it is at least 20% below.

| Ad | Angle | Spend | Hook | Hold | Click | Conversion | Weak stage |
|---|---|---|---|---|---|---|---|
| LB_discount_pattern_interrupt_19 | discount | $428.31 | 25.3% | 25.0% | 1.26% | 3.86% | none |
| LB_problem_solution_pattern_interrupt_06 | problem_solution | $405.35 | 31.3% | 31.3% | 1.25% | 3.04% | none |
| LB_problem_solution_pattern_interrupt_07 | problem_solution | $404.03 | 31.6% | 31.5% | 1.23% | 1.41% | conversion |
| LB_routine_bold_claim_30 | routine | $398.82 | 22.7% | 27.8% | 1.00% | 2.46% | hook |
| LB_social_proof_question_09 | social_proof | $384.72 | 38.8% | 29.1% | 1.55% | 2.34% | none |
| LB_routine_testimonial_open_29 | routine | $373.18 | 31.7% | 28.8% | 1.35% | 3.33% | none |
| LB_ingredient_science_question_24 | ingredient_science | $369.25 | 20.6% | 38.0% | 1.11% | 2.56% | hook |
| LB_discount_bold_claim_21 | discount | $366.57 | 32.7% | 24.3% | 1.76% | 2.82% | none |
| LB_discount_pattern_interrupt_18 | discount | $364.94 | 36.7% | 23.4% | 1.98% | 2.87% | hold |
| LB_ingredient_science_bold_claim_28 | ingredient_science | $363.50 | 17.9% | 37.8% | 1.08% | 3.05% | hook |
| Median | | | 31.3% | 29.2% | 1.25% | 2.65% | |

## Key learnings

- discount has the best conversion (3.88%) and a $19.75 cost per purchase, but its customers are worth $25.98 over 60 days, with 2.8% chargebacks, and it has the lowest 60-day ROAS (1.25). Judge it on 60-day value, not on cost per purchase.
- Customers worth more than average over 60 days come from problem_solution ($62.53, 45.7% come back), social_proof ($56.19, 35.7% come back), routine ($54.79, 34.2% come back), ingredient_science ($61.85, 41.9% come back).
- 4 ingredient_science ads lose people at the hook stage: LB_ingredient_science_question_24, LB_ingredient_science_bold_claim_28, LB_ingredient_science_bold_claim_23, LB_ingredient_science_pattern_interrupt_25.
- Too little data to judge: founder_story. No conclusions drawn.

## Next tests

- ingredient_science: test a new first line or opening shot (4 ads: LB_ingredient_science_question_24, LB_ingredient_science_bold_claim_28, LB_ingredient_science_bold_claim_23, LB_ingredient_science_pattern_interrupt_25).
- problem_solution: check the landing page matches the ad's promise (1 ad: LB_problem_solution_pattern_interrupt_07).
- routine: test a new first line or opening shot (1 ad: LB_routine_bold_claim_30).
- discount: tighten the middle; people start watching but don't stay (1 ad: LB_discount_pattern_interrupt_18).
- problem_solution: test a new first line or opening shot (1 ad: LB_problem_solution_question_05).
- founder_story: give it enough budget to reach 50 purchases before judging it.

## Hypotheses

Registered before the test window; judged in code with the evidence rules above.

| ID | Hypothesis | Verdict | Evidence |
|---|---|---|---|
| H1 | Discount ads bring customers worth more than average over 60 days | rejected | $25.98 against $49.45 account-wide, 423 customers |
| H2 | Problem-solution ads bring customers worth more than average over 60 days | confirmed | $62.53 against $49.45 account-wide, 282 customers |
| H3 | Ingredient-science openings stop the scroll better than average | rejected | 17.46% against 29.04% account-wide, 545,182 impressions |
| H4 | Social-proof ads convert better than average | rejected | 2.78% against 3.34% account-wide, 218 purchases |
| H5 | Founder-story ads convert better than average | not enough data | 4.52% against 3.34% account-wide, 30 purchases |

## Product fit

3 competitor ideas rejected before any script was written:

- DermaNova top ad, "Retinol night serum that smooths fine lines": relies on retinol, which the product doesn't contain
- PureSkin top ad, "Cures acne permanently in two weeks": makes a claim the brand can't make: 'cures'; makes a claim the brand can't make: 'permanently'
- SunVeil top ad, "One step: moisturiser with SPF 50 for the school run": relies on SPF, which the product doesn't contain
