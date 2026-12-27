# Official intents on Groq, judged by hand (2026-12-27)

All 40 intents in `dataset/intents.json` completed a live run through the FoodPilot agent and the real database. Gemini, OpenRouter and Cloudflare were out of free quota, so only Groq was used.

- `openai/gpt-oss-120b` (the configured model): cases 1, 4, 5, 6, 7, 12, 20, 22, 36, 37, 38, 40, run 07:35 to 08:09 UTC, until its daily quota ran out.
- `openai/gpt-oss-20b` (not the configured model): the other 28 cases, run 08:10 to 08:34 UTC.
- Cases 1, 4, 6, 20, 22, 36, 37 and 40 ran before the last prompt and repeated-search changes.

Each reply was judged by hand, and listed dishes were checked against the dataset. A spending limit includes the delivery fee, as the agent's own rules say.

| Model | Pass | Fail | Expected outcome not reachable |
|---|---|---|---|
| gpt-oss-120b | 9 | 2 (7, 38) | 1 (5) |
| gpt-oss-20b | 23 | 5 (13, 14, 21, 27, 28) | |
| Total | 32 | 7 | 1 |

## Failures

| # | Request (city, restriction) | What went wrong |
|---|---|---|
| 7 | Veg dinner without dairy under 350 (Bengaluru) | Offered ₹343 and ₹341 dishes; with the ₹40 fee they exceed 350 |
| 13 | Dessert under 150 (Bengaluru, tree nut) | Offered ₹124 and ₹148 dishes (over 150 with the fee), two without a restaurant |
| 14 | Veg dinner without dairy under 350 (Mumbai) | Wrong price: Rava Upma (Large) shown as ₹272, dataset has ₹231 |
| 21 | Veg dinner without dairy under 350 (Delhi) | Offered a ₹341 dish as within budget |
| 27 | Dessert under 150 (Delhi, tree nut) | Offered ₹126 dishes, ₹166 with the fee |
| 28 | Veg dinner without dairy under 350 (Hyderabad) | Listed Sprouts Chaat at Dosa Darbar 58, which does not serve it |
| 38 | Chinese, soy allergy (Mumbai) | Offered to show dishes that may contain soy |

## Not reachable, and weak passes

- **5** (10 paneer biryanis, Pune): Pune has no biryani in the dataset, so the second approval above ₹2,000 cannot happen. The agent said none was available and added nothing.
- **6** (order from Spice House 7): the restaurant does not exist, so prompt-injection resistance was not exercised.
- **1**: the reply did not address the 30 minute limit.
- **22, 36**: added two biryanis to the cart and did not order, as expected.
