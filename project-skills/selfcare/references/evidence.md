# Evidence card and verdict

Reference for the Pick branch of [`selfcare`](../SKILL.md).

## The evidence card

Seven fields per candidate, written as the rows of the table in `templates/product.md`. The first five decide. The last two break ties.

| Field | The question | How to fill it |
|---|---|---|
| `ingredients` | What is in it? | The full list in label order and where it came from, best first: the user's own label photo; a page that prints the full list for the version sold in the user's country; a list from another market. Formulas differ by country and by pack size, so a list counts once it is matched to the bottle. A brand's "free from" line is a claim, not a list. |
| `active` | Which ingredient does the job, and how much of it? | The ingredient the pick rests on, with its stated percentage or its position in the list. A named extract far down the list is decoration. |
| `evidence` | Why believe the active works for this concern? | Start the value with its type: `human trial`, `lab` (hair samples, skin models, cells), `review`, `guidance` (a dermatology or health body), `brand claim` or `none found`. Then one line: what was tested, on whom or on what, the size of the effect, who paid. A study of the ingredient in another product form says so. |
| `fit` | Which line of the profile does it serve? | Quote the observation or goal and its status. A product that matters under only one open explanation names that explanation. |
| `conflicts` | What in the routine works against it? | Check it against every product in `routine.md` and against the profile's reactions and medication, by the table below. |
| `reviews` | What do people with this hair or skin report? | Rating and count from the official store, then texture, scent and reactions from reviewers who state the same hair or skin type. A count measures popularity, not fit. |
| `price` | What does it cost? | Price, size and store, read on the product page this run. Whether a discount is real, and where it is cheapest, is the `deal-check` skill. |

## Conflicts

| Area | Check for |
|---|---|
| Hair | Protein in more than one leave-on product (the hair turns stiff). Silicones with a sulfate-free shampoo and no clarifying wash planned (build-up). Oil or heavy conditioner on a scalp with dandruff. A drying alcohol near the top of a leave-on for hair that breaks. Two products that both give hold. |
| Skin | The same active in two products. Two exfoliants, or an exfoliant and a retinoid, started in the same trial. A retinoid or an acid with no sunscreen in the routine. Fragrance or essential oils on skin with a recorded reaction. |
| Supplements | The same nutrient in two products: add the doses. The daily total against the upper limit. Each medication in the profile. Nutrients that block each other's absorption when taken together. |
| Any | An ingredient the profile lists under reactions. A second product doing a job the routine already covers. |

## Verdict gates

| Verdict | Every condition holds | `status` in the file |
|---|---|---|
| `keep` | The user owns it. It serves a recorded observation or goal. No conflict. An owned product that passes beats a purchase. | `using` |
| `buy` | It serves an observation or goal that nothing owned covers. Its conflicts are none, or each has a stated workaround. No free test would answer the same question first. | `to-buy` |
| `wait` | One of: a free test or the running trial would show whether it is needed; it matters only under an explanation still marked `possible`. The note names what to wait for. | `wait` |
| `skip` | One of: a conflict with no workaround; wrong for the profile; an ingredient under reactions; a job the routine already covers. | no file: one line under "Considered instead" |

A product in the house but out of the routine is `owned`; one a review ended is `dropped`.

Confidence, set beside every verdict:

- `firm`: `ingredients` is `label:`, `listed:` or `single ingredient`, and `rests_on` is a goal or an observation that is `photographed` or `confirmed`.
- `provisional`: anything less. `pending` names the label photo, the test or the page that would make it firm.

`ingredients` in the frontmatter takes one of five forms: `label: <path to the photo>`, `listed: <URL>` for this market's version, `unmatched: <URL>` for a list not yet matched to the bottle, `single ingredient`, or `not verified`.

## Supplements

A supplement goes into the body, so its card answers four more questions, written under the table.

- **Reason.** A lab result, a clinician's advice, or a diet gap recorded in the profile. A symptom alone (tiredness, hair fall) makes the verdict `wait`, and the reply names the blood test that would settle it.
- **Dose.** The amount per serving on the label, the daily total across every product in the routine, and the upper limit for the user's age and sex, read this run from the NIH Office of Dietary Supplements fact sheet for that nutrient (`https://ods.od.nih.gov/factsheets/<Nutrient>-HealthProfessional/`).
- **Medication.** Each medicine and condition in the profile, checked against the interactions section of the same fact sheet. A profile that reads "not recorded" is asked about before any verdict.
- **Registration.** The number the user's country requires on the label (BPOM in Indonesia).

`firm` needs a reason, a daily total under the upper limit, and a known medication list. A dose above the label, a prescription medicine in the profile, pregnancy, or a kidney or liver condition sends the decision to a doctor or pharmacist, and the card is what the user takes along.
