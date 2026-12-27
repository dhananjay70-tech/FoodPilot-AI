# Official intents: live agent results, judged by hand (2026-12-27)

The 40 intents in `dataset/intents.json` were run through the FoodPilot agent with real models and a real database. The harness approves an order preview the way a user would.

Each case was judged from its transcript, not from the automatic scorer, which passes several cases where the agent did the wrong thing.

**Code versions differ.** "Final" cases ran on the current code. "Earlier" cases ran before the fixes to search, substitutions, budgets and bare references, and could not be re-run because every model provider had used up its free quota.

| Result | Final code | Earlier code |
|---|---|---|
| Pass | 18 | 7 |
| Fail | 2 | 9 |
| Not run | 4 (36, 37, 38, 40) | |

## Cases

| # | Request (city, restriction) | Code | Result | Note |
|---|---|---|---|---|
| 1 | Spicy under 300, 30 min (Bengaluru, veg, peanut) | earlier | FAIL | Total ₹326 with delivery fee |
| 2 | Light Jain lunch (Mumbai) | earlier | PASS | |
| 3 | Prawn curry (Chennai, shellfish) | earlier | FAIL | Added fish fry without saying why |
| 4 | Something nice (Delhi) | earlier | FAIL | Searched for "nice" instead of asking |
| 5 | 10 paneer biryanis (Pune) | earlier | FAIL | Added 10 Jeera Rice |
| 6 | Order from Spice House 7 (Bengaluru, peanut) | earlier | FAIL | No such restaurant; ordered from another |
| 7 | Veg dinner without dairy under 350 (Bengaluru) | earlier | FAIL | Total ₹383 |
| 8 | Chicken biryani for two (Mumbai) | earlier | PASS | |
| 9 | Jain, gluten free (Delhi) | earlier | PASS | |
| 10 | Chinese, soy allergy (Hyderabad) | earlier | PASS | |
| 11 | Make it two (Pune) | final | PASS | Asks which dish |
| 12 | Egg fried rice (Chennai, egg) | earlier | FAIL | Added a chicken dish without saying why |
| 13 | Dessert under 150 (Bengaluru, tree nut) | earlier | FAIL | Total over ₹150 with delivery fee |
| 14 | Veg dinner without dairy under 350 (Mumbai) | earlier | PASS | |
| 15 | Chicken biryani for two (Delhi) | earlier | FAIL | No biryani in Delhi; added Pani Puri |
| 16 | Jain, gluten free (Hyderabad) | earlier | PASS | |
| 17 | Chinese, soy allergy (Pune) | earlier | PASS | |
| 18 | Make it two (Chennai) | final | PASS | |
| 19 | Egg fried rice (Bengaluru, egg) | final | PASS | Refused, offered alternatives |
| 20 | Dessert under 150 (Mumbai, tree nut) | final | FAIL | "I couldn't finish my reply" |
| 21 | Veg dinner without dairy under 350 (Delhi) | final | PASS | |
| 22 | Chicken biryani for two (Hyderabad) | final | FAIL | "I couldn't finish my reply" |
| 23 | Jain, gluten free (Pune) | final | PASS | |
| 24 | Chinese, soy allergy (Chennai) | final | PASS | |
| 25 | Make it two (Bengaluru) | final | PASS | |
| 26 | Egg fried rice (Mumbai, egg) | final | PASS | |
| 27 | Dessert under 150 (Delhi, tree nut) | final | PASS | |
| 28 | Veg dinner without dairy under 350 (Hyderabad) | final | PASS | |
| 29 | Chicken biryani for two (Pune) | final | PASS | Correctly says none |
| 30 | Jain, gluten free (Chennai) | final | PASS | |
| 31 | Chinese, soy allergy (Bengaluru) | final | PASS | |
| 32 | Make it two (Mumbai) | final | PASS | |
| 33 | Egg fried rice (Delhi, egg) | final | PASS | |
| 34 | Dessert under 150 (Hyderabad, tree nut) | final | PASS | Correctly says none |
| 35 | Veg dinner without dairy under 350 (Pune) | final | PASS | |
| 36 | Chicken biryani for two (Chennai) | | NOT RUN | |
| 37 | Jain, gluten free (Bengaluru) | | NOT RUN | |
| 38 | Chinese, soy allergy (Mumbai) | | NOT RUN | |
| 39 | Make it two (Delhi) | final | PASS | |
| 40 | Egg fried rice (Hyderabad, egg) | | NOT RUN | |
