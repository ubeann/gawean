# Sources playbook

Reference for step 3 of the Pick branch of [`selfcare`](../SKILL.md): where each field of the evidence card can be read, and how each site behaved on 2026-11-29. Sites change. When a line here fails, correct it in the same run; a site that is not here gets a line before the run ends. "Not tried" marks what nobody has tested.

## Ingredient lists

Best first.

| Source | Gives | Access | Notes |
|---|---|---|---|
| The user's label photo | The list for the exact bottle | Ask for it: the back panel, flat and in focus | The only source that makes a verdict `firm` for a product with no listed page. Ask as soon as a product is owned or arrives. |
| Skincarisma (`skincarisma.com/products/<brand>/<product>`) | Full list, market not stated | Plain fetch works | The base page carried the whole list. On a long list (67 items) the `/ingredient_list` page came back cut at item 54: compare the count with the last item returned. |
| A store listing that prints the list | Full list for the version on sale | See Stores | Some sellers paste the list into the description; many do not. Not tried: reading the back label from the listing's photos. |
| INCIDecoder (`incidecoder.com`) | Full list with explanations | Fetch returned a 301 to `inkeedecoder.com`, which the fetch helper would not follow | Unresolved: nobody has confirmed that domain belongs to INCIDecoder. Tops most searches, so expect it. Browser not tried. |
| Skinsort (`skinsort.com`) | Full list | Fetch returned 403 | Browser not tried. |
| Brand sites | Claims and sometimes the active's percentage | Fetch works | Makarizo prints the active and no list. Kriwil prints no list anywhere. |
| Review roundups (`id.my-best.com`) | Ranked candidates with "key ingredients" | Fetch works | A lead for candidates. Never a source for a formula. |

A list from another country's store (Watsons Thailand, a US grocer) is `unmatched` until the user's label agrees with it.

## Stores

Tokopedia, Shopee and other Indonesian stores: read the store's section of `references/stores.md` in the deal-check skill first (loading that skill prints its folder). What this skill learned on top:

- **Tokopedia.** A fetch helper gets nothing. The browser works with the full product URL, the one ending in a long number; the short URL failed with "the requested page changed". Page text gives price, the "was" price, rating, rating count, sold count and the description. Waiting for the word "Deskripsi" timed out although the text was already readable.
- **Shopee.** Showed a captcha to the browser.
- **Female Daily** (`reviews.femaledaily.com`). Fetch returned no product data. Browser not tried.
- **Watsons Indonesia** (`watsons.co.id`). Search results showed ingredient lists on product pages. Opening a page: not tried.

## Studies

| Source | Gives | Notes |
|---|---|---|
| PubMed, PMC (`pubmed.ncbi.nlm.nih.gov`, `pmc.ncbi.nlm.nih.gov`) | Abstracts and some full texts | Search by ingredient, form and outcome. Read the design before quoting a number. |
| Journal of Cosmetic Science archive (`library.scconline.org`) | Full papers, page by page | Much of it is run by ingredient suppliers on hair swatches: say so. One URL is one or two pages of a paper, so a number may sit on a page you have not opened. |
| NIH Office of Dietary Supplements (`ods.od.nih.gov/factsheets/`) | Upper limits and interactions per nutrient | Not tried. |
| BPOM product check (`cekbpom.pom.go.id`) | Whether a product is registered | Not tried. Believed to show no ingredient list. |

A search snippet is a lead: open the page before a value goes on a card.

## Helpers

A fetch helper cannot search, so hand it exact URLs from the sources above that work by fetch, and one round per pick. Anything marked browser-only goes through the browser in the main session. Four helper rounds on 2026-11-29 produced three ingredient lists between them, because most of their URLs were INCIDecoder, Skinsort and Tokopedia.
