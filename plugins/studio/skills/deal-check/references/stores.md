# Store playbook, Indonesia

Reference for steps 2 and 3 of [`deal-check`](../SKILL.md): what worked on each store on 2026-11-25. Stores change their pages. When a fact here fails, correct it in the same run; a store that is not here gets a section before the run ends. "Not tried" marks what nobody has tested yet.

Read only the sections for the stores in the run.

| Store | Access | Photo | curl for photos |
|---|---|---|---|
| [Foot Locker](#foot-locker-footlockerid) | browser, in-page fetch | `og:image` | works |
| [Zalora](#zalora-zaloracoid) | browser text | `og:image`, inner URL | works |
| [Tokopedia Mall](#tokopedia-mall) | browser text, `data-testid` | `og:image` | works |
| [adidas](#adidas-adidascoid) | browser text | not tried | not tried |
| [Nike](#nike-nikecomid) | browser text | `og:image` | works |
| [Planet Sports](#planet-sports-planetsportsasia) | browser | `og:image` | blocked |
| [Sports Station](#sports-station-sportsstationid) | browser | second large image | works |
| [Eiger](#eiger-eigeradventurecom) | browser | `og:image` | works |
| [Samsonite](#samsonite-samsonitecoid) | browser, in-page grid fetch | tile `data-variant-json` | blocked |
| [American Tourister](#american-tourister) | own site offline | via Zalora, Tokopedia | — |
| [Lojel](#lojel) | no Indonesian store | — | — |
| [Decathlon](#decathlon-decathloncoid) | browser | `og:image` | works |
| [Levi's](#levis-levicoid) | browser, in-page JSON | `og:image` | works |
| [Uniqlo](#uniqlo-uniqlocomid) | browser, in-page API | details API | works |
| [H&M](#hm-idhmcom) | browser, in-page JSON | `og:image` | works |
| [Volcom](#volcom-volcomcoid) | browser text | not tried | not tried |

Shopee needs a login: on 2026-11-26 a Mall search redirected to `/verify/traffic/error` with "Masuk Diperlukan".

## Foot Locker (footlocker.id)

A Magento store. `curl` on a listing returns a 3 KB stub; `/graphql` returns an empty body and `/rest/V1/products` a 401.

**Listings.**

- Sale: `/sale.html?gender=Pria&productDivision=Sepatu&p=1`. A promo: `/promo/id/<slug>.html` with the same parameters.
- `gender=Pria` | `Unisex` | `Wanita`, and `gender=Pria,Unisex` selects both. `productDivision=Sepatu` | `Aksesoris`. `accessories=Tas` for bags. `brand=Lacoste`. `p=N` pages.
- 28 cards per live page. `product_list_limit` and `q=` are ignored.
- **The `size=` filter undercounts**: `size=UK+8` returned 6 shoes where the per-product check found 125. Check sizes per product.
- The count is in the text `Menunjukkan 2089 hasil pencarian`.
- Live promos: homepage links matching `/promo/id/`.

**A card** is `li.product-item`. Brand: `h3`. Name: `img.product-image-main` `alt`. URL: `a.product-item-photo` (in fetched HTML, `a.product-item-link`). Prices: `/Rp\.?\s?([\d.]+)/g` on the card text, now then was (in fetched HTML, `.price` elements, digits only, de-duplicated). Discount: `/(\d+)% OFF/`. Rating: `/([\d.]+) dari 5 bintang/` on `innerHTML`. Review count: `/\((\d+)\)\s*$/`. `0.0` and `(0)` mean no reviews, which is most Lacoste items. Promo label: `.amasty-label-image` `title`.

Fetching listing pages inside the page, six at a time (24 pages in 59 s; a tab per page took 13 s each). This and the size loop below are the code that ran, with the URL lifted into `BASE` and the retry folded in; the edited form has not been re-run:

```js
const t = open(BASE + '2'); sleep(3000); keep.tid = t.id;   // BASE ends in "&p="
const fn = `async(pages)=>{const res=await Promise.all(pages.map(async p=>{const h=await (await fetch(${JSON.stringify(BASE)}+p)).text();const d=new DOMParser().parseFromString(h,'text/html');
return [...d.querySelectorAll('li.product-item')].map(li=>{const a=li.querySelector('a.product-item-link')||li.querySelector('a');
const prices=[...li.querySelectorAll('.price')].map(x=>x.textContent.replace(/[^0-9]/g,'')).filter(Boolean).map(Number);
return {n:(a?.textContent||'').trim(),u:a?.href,b:(li.querySelector('.product-brand, .brand, [class*=brand]')?.textContent||'').trim(),pr:[...new Set(prices)],rv:((li.textContent.match(/\\((\\d+)\\)/)||[])[1])}})}));
return JSON.stringify(res.flat())}`;
keep.L = [];
for (const ch of [[1,2,3,4,5,6],[7,8,9,10,11,12]]) {
  let a = JSON.parse(t.eval(`(${fn})(${JSON.stringify(ch)})`)); if (typeof a === 'string') a = JSON.parse(a);
  keep.L.push(...a); console.log(ch[0], a.length);
}
```

Fetched pages hold 30 cards with repeats: 720 rows were 668 unique URLs. De-duplicate by URL. Ratings and photos are missing from fetched cards (lazy loaded); take them from the product page.

**Sizes in stock, the fast way.** Each product page embeds Magento `jsonConfig`; a size option with a non-empty `products` array is in stock. Eight pages per `eval`: 256 products took 4.6 minutes. Sixteen per `eval` hit `CDP timeout`.

```js
const t = tab(keep.tid);   // a tab on footlocker.id; keep.C = candidates with .u
const fn = `async(urls)=>{const res=await Promise.all(urls.map(async u=>{try{const h=await (await fetch(u)).text();
const i=h.indexOf('"jsonConfig"');let sz=null;
const m=h.slice(i).match(/"options":(\\[.*?\\]),"position"/);
if(m){sz=JSON.parse(m[1]).filter(o=>o.products&&o.products.length).map(o=>o.label)}
return {u,sz,og:(h.match(/og:image" content="([^"]+)/)||[])[1]}}catch(e){return {u,err:String(e)}}}));return JSON.stringify(res)}`;
keep.S = keep.S || {};
const todo = keep.C.map(x => x.u).filter(u => !keep.S[u] || keep.S[u].err);
for (let i = 0; i < todo.length; i += 8) {
  let a = JSON.parse(t.eval(`(${fn})(${JSON.stringify(todo.slice(i, i + 8))})`)); if (typeof a === 'string') a = JSON.parse(a);
  for (const x of a) keep.S[x.u] = x;
}
```

Rerun it until `todo` is empty. A page with `sz: null` has no `jsonConfig` (8 of 256): treat it as unknown, not as in stock. The in-stock rule was checked against the visible page on one product only.

**Size labels differ by brand**: adidas `EU 42 2/3` (some products `UK 8.5`); Nike, New Balance, ASICS, Vans `US 9` (half sizes as `US 8H`); PUMA and Lacoste `UK 8`; Converse `US M8.5 / W10.5` with varying spacing. Match the labels in the profile.

**Product page.** Text order: brand, name, SKU, price now, price was with `NN% OFF`, the rating line, `Panduan Ukuran`, `Ukuran`, one line per in-stock size, then `Pengembalian` (shoes) or `Kuantitas` (bags), then the description, which holds a bag's capacity and laptop size. The `Panduan Ukuran` size chart is in the HTML (`#sizechart-id`) and has never been read: read it before trusting a size conversion.

**Photos.** `og:image`; set `width` and `height` in its query to 480.

**Terms.** Not in the listing text, not on product pages. They are an image at the top of the promo page. List the candidates from a tab on the store:

```js
t.eval(`(async()=>{const h=await (await fetch('https://www.footlocker.id/promo/id/<slug>.html')).text();return [...h.matchAll(/src="([^"]*tnc[^"]*)"/gi)].map(m=>m[1])})()`)
```

Download the mobile version with curl and read it as an image. The homepage carousel banner carries only the headline and dates: it left out "cheapest item free" and "no returns".

**Traps.** One model is listed per colour at different discounts (Samba OG from 1.0M to 1.76M). Colour names disagree with photos. The item count of a promo moves during the day. A coupon label such as `Disc $20: FLSGSP20` on a card is untested.

## Zalora (zalora.co.id)

- Search: `/search?q=<terms>&gender=men`; read the text after `Barang ditemukan`. Per item: badges, rating, voucher line and its terms, brand, name, price now, price was, percent.
- No hits reads `Tidak ada item yang ditemukan`, followed by suggestions with prices: those are not results. A brand and model search can return another category.
- **Prices shown include the best voucher**, even one with a minimum spend: 429.025 shown, 504.735 payable alone. Use the price before the voucher.
- Product URL: `/p/<brand>-<slug>-<colour>-<id>`. Photo: `og:image`; the inner `https://static-id.zacdn.com/p/...-1.jpg` downloads with curl.
- A helper read the whole backpack category (about 3,100 items with seller, rating, review count, stock left and voucher codes) from Zalora's product feed in 9 minutes. The feed URL was not recorded: find it in the page's network requests and write it here.
- **Sellers.** Coach and Michael Kors come from a reseller with inflated "original" prices. Hush Puppies, Nixon, Navy Club, Hamlin, Obermain, American Tourister and Hedgren show a discount on nearly every listing. Official brand stores: Samsonite, Herschel, Hedgren, Eiger, PUMA.
- **Feed** (found 2026-11-26): `https://api.zalora.co.id/v1/dynproducts/datajet/list?enableRelevanceClassifier=true&fullFacetCategory=true&shop=m&limit=100&offset=0&query=<q>` with header `Accept: application/json` (without it the reply is binary). Vouchers: `api.zalora.co.id/v1/promotions?config_sku=..&config_sku=..`. Stock: `/v1/products/<ConfigSku>/availability`. Specs, `NonRefundable` and `ReturnPeriod` are in the product page's `__NEXT_DATA__`. The feed count (1,634 for `koper`) did not match the search page (1,322).
- Luggage: `/c/koper/c-2040` is a 404; search `koper`. American Tourister is sold by Samsonite Official Store. Lojel and Thule come from Bags City Official, Bric's from MAP Fashion (distributors). 364 of 365 suitcase rows were `NonRefundable=true`.
- **A whole category from the feed** (2026-11-26; 1,092 men's jeans in 11 parallel calls, under 2 s, count matched): `.../datajet/list?categoryId=28&gender=men&shop=m&sort=popularity&limit=100&offset=N`, sent with `credentials:'include'` from a tab on zalora.co.id. `limit` caps at 100; `NumProductFound` is the stated count. Category ids: men's clothing 26, men's jeans 28; others are in `BreadcrumbsDetail` of a product's details. Fields: `SpecialPriceInDecimal` (price before voucher), `SupplierName` (the seller; `OfficialstoreInformation.Label` is empty), `ReviewStatistics`, `ProductUrl` (slugs cannot be guessed).
- **Stock per size with names:** `/v1/products/<ConfigSku>/details`, `Simples[]` with `Size`, `Quantity` (capped at 10), `StockStatus` (0 ok, 1 to 2 low, 3 out); 232 calls in batches of 30 took 6 s. `/availability` has no size names. Levi's sizes read `W3232` (waist, then length). Vouchers per product: `/v1/promotions/products/<ConfigSku>?`; all are flagged `nonstackable`, yet a page price combined a seller voucher with a flash voucher.
- On 2026-11-27 the feed and the promotions reply were wrapped in `data` (`j.data.Products`): read `j.data || j`. A voucher's `FromDateTime` and `ExpiredDateTime` give flash windows of a few hours.
- Fetching a `/p/...` or `/sale/...` page same-origin returns only the app shell. `/search?q=jeans&gender=men` mixes in women's items.
- **Jeans sellers:** Edwin, Emba, Gap, Trendyol, Cardinal and Cotton On discount nearly every listing, Wrangler too (median 12%). Real sales, about a third of listings: Levi's Official Shop, Calvin Klein, Tommy Hilfiger, Volcom. Emba and Edwin cost less in their own Tokopedia Mall shops.
- Sale pages: `/sale/black-friday`, `/sale/1111-sale`, `/sale/harbolnas`, `/sale/big-sale`. Check the year in the page text: the Black Friday page still showed last year's.

## Tokopedia Mall

- Search: `https://www.tokopedia.com/search?q=<terms>&ob=3&shop_tier=2`. `ob=3` sorts by lowest price; `shop_tier=2` keeps Mall (official) shops. Read the text after `Menampilkan`. Per item: percent, name, price now, price was, rating, `N terjual`, shop, city.
- Without `shop_tier=2` the lowest prices are fakes and used pairs.
- Mall shops seen for sneakers: Sneakers Dept, Sneakers Flash, Hoops Indonesia, Ncr Sport, Arkais. Arkais listings were pre-order.
- Compare by the article code in the title.
- Brand Mall shops for jeans: `/wranglerid`, `/emba-jeans`, `/edwin-jeans`, `/volcomindonesia`; append `/product` for the full list, newest first. Levi's, H&M and Uniqlo have no Mall shop: "Levi's Indonesia Store" is a reseller priced above Levi's list.
- An empty Mall search reads "Oops, produk nggak ditemukan". The `Menampilkan` header is wrong for few results: count the cards. The Mall filter leaked a non-brand item on the bare query "levis": read the shop name.
- **A product page opens on the smallest size**: price and stock are for that size. The size chips are `button[class*="unf-chip"]`. `locate` plus `click` did not change the size; `click()` on the button inside `eval` did, and `Terpilih:` and `Stok:` then show that size and its stock. A discount timer of months ("130 hari") marks a permanent price.
- **Product page** (2026-11-26): price `[data-testid="lblPDPDetailProductPrice"]`, was `lblPDPDetailOriginalPrice`, percent `lblPDPDetailDiscountPercentage`. The visible text has `Stok Total: N` (or `Sisa N`, `Stok habis`), `N (M rating`, `Terjual N+`. The first `Rp` line in the text is the was-price, not the price. A listing can show an item that its page says is sold out.
- **Photos:** `og:image` is a 700 px JPEG on tokopedia-static.net; curl downloads it.
- Luggage Mall shops: AmericanTourister, Samsonite Indonesia, President Luggage. A search stopped at 175 results for both brands. Cards show `Hemat s.d 8% Pakai Bonus` (terms not read); more promos are app-only.

## adidas (adidas.co.id)

Search: `/id/search?q=<terms>` (the form without `/id/` redirects). Read after `produk ditemukan`. Sale items show `Harga penjualan`, `Rp.1.540.000,00`, `Rp.2.200.000,00 Harga asli`, `-30%`: note the `,00`. A cookie banner sits at the top of the text and does not block reading.

## Nike (nike.com/id)

Search: `/id/w?q=<terms>`; read after `Search results for`. Per item: an optional `Bestseller`, `Just In` or `Sold Out`, name, category, price, and on sale items the sale price, list price and `NN% off`. Product URL: `/id/t/<slug>/<style-colour>`. Photo: `og:image`, a PNG that curl downloads.

## Planet Sports (planetsports.asia)

Magento, same owner as Sports Station. Bags: `/men/accessories/bags.html`; 24 items load, then a `LOAD MORE` button. The `DISKON` filter is broken: use `/sale.html` and its category instead. Listing prices can be stale (50% on the list, 30% on the product page): trust the product page. Photo: `og:image`, but curl gets HTML, so use the browser `download` tool.

## Sports Station (sportsstation.id)

Bags: `/men-accessories-bags.html`, with discount buckets in the facets. Product URL: `/pdp/<Name-With-Dashes>/<SP + digits>`. **`og:image` is the site logo**: the photo is the second image over 300 px wide, on `bb-scm-prod-pim.oss-ap-southeast-5.aliyuncs.com`; drop its query string and curl works. Product pages have no description, so no capacity or laptop size. Sold-out items stay listed with their discount: check stock on the product page.

## Eiger (eigeradventure.com)

Product URL: `/d/<slug>`. The product data gives sale and list price, capacity, laptop size, sold count, rating and stock per colour. Prices have no space: `Rp381.750`. Photo: `og:image`. **Flash sales end during the day**: two bags went from 30% off to full price and to 10% off inside two hours. Listing URL: not recorded.

## Samsonite (samsonite.co.id)

Product URL ends `ss-<product id>-<colour id>.html`. Sale prices carry no end date; many discounted items are out of stock. `og:image` is empty and the first large images are a sign-up popup. Find the photo by the product id in the page HTML:

```js
t.eval(`(()=>{const h=document.documentElement.innerHTML;const m=h.match(/https?:[^"' )]*${id}_[^"' )]*\\.(?:jpg|png|webp)/g)||[];return [...new Set(m)].slice(0,2)})()`)
```

Append `?sw=400` to resize. curl gets HTML: use the browser `download` tool. Zalora's Samsonite store had the same prices.

Luggage (2026-11-26): the sale listing filtered to suitcases is `/en/sale/?prefn1=shopByType&prefv1=HARDSIDE|SOFTSIDE|aluminium`, one tile per colour, text `Showing 18 of N products`. Fetch the grid inside the page from `/on/demandware.store/Sites-MonoSamsoniteID-Site/en_ID/Search-UpdateGrid?cgid=SALE&prefn1=...&start=S&sz=60`; six in parallel took 25 s, and `sz=400` timed out. Each tile's `[data-variant-json]` holds price, list price, size in cm, weight, volume, expandable, rating (no count), `isInStock`, manufacturer SKU, colour, warranty and the photo URL, so the product-id photo regex is rarely needed. Bundle tiles (`.product-set-tile`) have no variant data: read price and button text. About half the discounted items were out of stock; the tile flag agreed with 10 product pages. **Terms:** all sales final, returns only for wrong or defective items within 3 business days (`/en/returns-and-exchanges.html`); warranty per collection, 3 years (Volant, Niar, Varro) to 10 (Fyrm, Neopod, Lite-Box) (`/en/warranty.html`). The same models sat Rp100–220K cheaper at the Samsonite Indonesia shop on Tokopedia.

## Decathlon (decathlon.co.id)

Product URL: `/p/<slug>-<id>.html`. Prices have no space: `Rp560.000`. Photo: `og:image`. Promo codes appear on the homepage with a minimum spend (`PD40K`: 40.000 off from 800.000). "Turun Harga" items show no struck-out price.

Luggage (2026-11-26): search `koper` (12 results; `trolley` finds camping trolleys). Only soft-sided bags, no hardcases. Product data sits in `__NEXT_DATA__` (no ld+json); stock reads `Tersedia` in the page text after load. `og:image` is on contents.mediadecathlon.com; add `?format=auto&f=800x0` and curl works. Returns: new with tags and packaging, refund in 7–14 days (`/s/pengembalian-penukaran`).

## American Tourister

americantourister.co.id showed a maintenance page on 2026-11-26 ("Temporary Site Closure"), pointing to its stores on Lazada, Shopee, Zalora, Tokopedia and Blibli. Use the Tokopedia shop `AmericanTourister` (cheapest by Rp70–200K) and Zalora's Samsonite Official Store.

## Lojel

No official Indonesian online store (2026-11-26): lojel.co.id and lojel.id have no DNS record, id.lojel.com serves a default hosting page, and lojel.com shows no prices or cart to an Indonesian visitor ("Invalid country code"). lojel.com specs and `og:image` (WebP on s1.lojelcdn.com) download with curl. Rupiah prices only from distributors: Bags City Official (Zalora, Tokopedia) and Beachwalk Bali.

## Levi's (levi.co.id)

Shopify (2026-11-26). `curl` gets HTML and CDN images, but every `.json` and `.js` endpoint returns 429: fetch them inside a tab on the store.

- Listings: `/collections/pria-jeans`, `/collections/pria-sale`, per fit `pria-511-slim`, `pria-505-regular`. `fetch('/collections/pria-jeans/products.json?limit=250&page=N')` returned 134 jeans with per-variant stock in 3 s. The stated count is `#ProductCountDesktop` on the rendered page; the default sort is best-selling. The page listed 3 products the JSON lacks.
- **The Sale collection holds about half the marked-down jeans** (12 of 23): read `compare_at_price` over the whole jeans collection.
- Sizes: options `Waist` and `Length`, `available` per variant; `/products/<handle>.js` gives the same with prices in cents. Most jeans are sold in L32 only.
- Article code: the last 9 digits of the handle, 5 + 4 (`045115877` is 04511-5877). The colour is the variant's own `option1`; the product's `Color` option lists every sibling colour. `published_at` dates the listing.
- Rating: script-rendered beside the price, 3 reviews at most. Photo: `og:image`, curl works.
- **Promo eligibility is in product tags**: `Nov-26-PaydayDeals`, `Nov2026BlackFriday`, `LSCO1111Deals2026`, `*-Promo-Exclusion`. A tag for an event that has not started hints at its selection.
- Terms: text at `/pages/terms-conditions`; the hero image carries none. Threshold promos (Rp150.000 off from 1.299.000) cover full-price items and do not stack. 14-day free returns.
- Every product page has "Obral" and "Habis" in hidden markup: do not read "Habis" as sold out.
- The same jeans cost the same at Levi's Official Shop on Zalora, which adds ratings (up to 29 a wash) and a 30-day return.
- **A tagged pair can get dearer on the event day** (Black Friday, 27 Nov 2026): the 14 pairs tagged `Nov2026BlackFriday` went from 30 to 40% off to 25% off, and "buy 2, extra 20%" brought two of them back to the earlier price. Untagged pairs dropped from 40% to 50% the same night. Re-read prices on the day instead of trusting the tag.
- During the event (2026-11-28) `pria-sale` held all 46 marked-down jeans and its JSON count matched the page (149). The listing badge "Beli 2 Sale Item Tertentu, Ekstra Diskon 20%" marks the same products as the tag, across categories (126 products; the cheapest size-free one was a pouch at 279.920).
- **Zalora mirrors the buy-2 promo as a cart rule** (`LEVI92393`): its `DescriptionText` reads "Tanpa min. belanja" and `PriceAfter` already shows the extra 20% on one pair. Read `PromoCodeText` ("Buy 2 Get 20% off") and `PromoTemplateType` (`campaign_cart_rule`) before quoting a `PriceAfter`.
- Size chart: `/pages/men-bottom-size-chart`, tables in page HTML (body waist, seat and thigh per size in cm; length 30 for 168 to 173 cm height, 32 for 173 to 183 cm). No outseam is published: estimate it as inseam plus front rise, which levis.co.nz lists per article (`/products/<same handle>`).
- Seen in the buyer's own Zalora cart (2026-11-28, not signed in): `LEVI92393` took 20% off two marked pairs and the flash voucher `6FS49869` took a further 6% of the remainder, although both are flagged `nonstackable`. Cart total = (sum of sale prices) x 0.8 x 0.94 + Rp2.000 service fee, shipping added at checkout.
- Zalora's Levi's Official Shop also lists "(Special Price)" washes that levi.co.id does not sell (505 00505-1447 at 649.900, list price equal to price): they undercut the 50%-off pairs and never show in a sale filter.

## Uniqlo (uniqlo.com/id)

From a tab on the store (2026-11-26), `fetch` the commerce API with the header `x-fr-clientid: uq.id.web-spa` (without it: 400).

- Listing: `/id/api/commerce/v5/id/products?path=%2C%2C15975&limit=100&offset=0&httpFailure=true` (15975 is men's jeans, in the third path slot). One call gives names, base and promo prices, rating, count, and flags with start and end epochs (Limited Offer, Sale).
- Stock and price per colour and size: `/id/api/commerce/v5/id/products/<id>/price-groups/<pg>/l2s?withPrices=true&withStocks=true&httpFailure=true`; `stocks[l2Id].statusCode` is `IN_STOCK` or `STOCK_OUT`; sizes are display codes (`032` is 32inch, `004` M, `005` L).
- **Sale colours sit in a second price group (`/01`)** of the same product id: de-duplicate on id, price group and colour.
- Details (composition, `images.main[colour]`): `.../price-groups/<pg>/details`. Reviews with text, fit score and the buyer's size: `/products/<id>/reviews?limit=25&offset=0` (over 25: 400). Counts include reviews from other countries; the US site has the same article ids.
- Photo: take the URL from the details API; curl works.
- Limited Offers run about a week and end at 02:00 WIB on the day after the last date shown. Returns: 30 days, FAQ on `faq-id.uniqlo.com`.

## H&M (id.hm.com)

Shopify (2026-11-26). From a tab on the store: `/collections/men-jeans/products.json?limit=250` (41 jeans in one call), and a promo's membership from `/collections/<promo handle>/products.json?limit=250&page=N` (`men-black-friday`).

- Product URL: `/products/<english-slug>-<10-digit article>`; each colour is its own product. `/products/<handle>.js` gives price in cents and `available` per variant.
- Sizes are SAP codes in the JSON (`028` is 32/30, `029` 32/32, `030` 32/34); the readable label is on the page: `input[type=radio][name^="SAP Size"]` with `data-option-available` and `data-is-low-qty`.
- No ratings or reviews on the Indonesian site. hm.com in other countries has them for the same article number but refuses plain fetches.
- **Terms** are plain text in the "Lihat S&K" popup on the homepage (`.hm-legal-popup__body`). Black Friday 2026 was Buy 1 Get 1, online only, no stacking, **no returns or exchanges on promo items**, and it did not say which item is free.
- No compare-at price on promo items; a compare-at equal to the price, or "0.00", is no discount. `/pages/home-sale` is a stale template from 2025.
- Photo: `og:image` on `cdn.shopify.com`, curl works.
- Size guide: a table already in every product page's DOM (`[class*="hm-size-guide"] table`), body measurements. Men's bottoms: waist label 28 is 70-74 cm, 30 is 74-78, 32 is 78-82, 33 is 82-86; S covers labels 30 and 32 (74-82 cm). The length label is the inseam in inches. No garment measurements are published.
- `www2.hm.com/en_sg/productpage.<10-digit article>.html` opens in the browser for the same article (try colour suffixes 001 to 003) and adds a rating with "True to size" and "Length" scales; `[data-testid^="description-"]` holds length class, rise and fit. It gave no garment measurements or model height for the Loose Barrel Jeans 1357808.
- **H&M Official ID on Zalora** (2026-11-28) sold the same jeans at about 50% off through a cart voucher (699.900 to 339.451) with a 30-day return, while id.hm.com's Buy 1 Get 1 items cannot be returned. Zalora names every pair "Jeans": match it by the description text and the sizes left, and note Zalora carries colours id.hm.com no longer lists.

## Volcom (volcom.co.id)

`/search?q=<term>` shows list and sale price per card (2026-11-26). A 50% price there was the same on Zalora and in the Tokopedia Mall shop: a brand-wide sale.

## Brand sites that did not answer

wrangler.co.id, edwin.co.id, emba.co.id and leejeans.co.id gave no answer in 25 s on 2026-11-26, and embajeans.com is blank. Use the brand's Tokopedia Mall shop.

## Finding a store's promos

A web search for a sale event returned nothing useful. Open the stores' homepages in one `run` and filter each page's text:

```js
for (const [k, id] of Object.entries(keep.tabs)) {
  const s = String(tab(id).text());
  console.log('=== ' + k + '\n' + s.split('\n').filter(l => /black|friday|11\.11|12\.12|sale|diskon|promo|off|%/i.test(l)).slice(0, 15).join('\n').slice(0, 900));
}
```

## VPS and cloud providers (run of 2026-11-27)

Compare a VPS by first-year cost **and** renewal, vCPU/RAM/disk type, and data-centre location (latency from Indonesia). Convert USD at the day's BI rate (18,250 used). Indonesian providers often quote ex-PPN 11%.

| Provider | Access | Where the price and terms are |
|---|---|---|
| RackNerd | browser | racknerd.com/BlackFriday renders prices by JS (text shows "$ /year"); read `my.racknerd.com/cart.php?a=add&pid=969/970/971`, which lists price and locations (LA DC03, Strasbourg +$5.99 in 2026). LET thread holds the terms. |
| HostArmada | browser text | /vps-hosting/ shows sale and regular price; "Discounts apply to initial billing term". |
| Namecheap | browser text | Black Friday page lists VPS with the promo code and first-year total. |
| IDCloudHost | browser text | /server-vps/ (Rocket VPS, Bulan/Tahun tabs; inflated strike-through), /cloud-vps/ (hourly). |
| Biznet Gio | browser text | /product/vps-murah-indonesia; DISKON10 for annual; 26% banner is NEO Lite Pro only. |
| Jagoan Hosting | browser text | /harga-vps/; "Harga belum termasuk PPN 11%". |
| ServerPoint | browser text | LET cart `portal.serverpoint.com/public/cart/vs/letsep26amd`. |
| Contabo, netcup, Hostinger | helper used WebFetch + browser | Asia surcharges are on the configurator, not the plan card. |

Photos: `og:image` works with curl for all of these except ServerPoint (none) and netcup (SVG; cards.py can't resize it).

Trap: `prices.py add` de-duplicates by URL **without the query string**, so RackNerd cart URLs that differ only by `?pid=` collapse into one row, as do two plans on one pricing page. Check `grep <date> ~/deals/prices.csv` after `add` and append the skipped rows.

GreenCloud (greencloudvps.com): no Black Friday sale in 2026 (its LET 13th-birthday post). Sale categories are at `/billing/store/budget-kvm-sale`, `premium-kvm-sale` and `storage-kvm-sale`, with "N Available" per plan; read them in the browser. HostDZire: its cart `hostdzire.com/billing/cart.php?a=add&pid=<id>` shows prices in EUR. Check Trustpilot in the browser (`trustpilot.com/review/<domain>`); search snippets gave wrong scores (1 star, then 3.2, against a real 2.3).

## Used goods: Facebook Marketplace, OLX, Tokopedia non-Mall (run of 2026-12-09, used mini PCs)

Private and refurb sellers, so the official-seller rule is relaxed and no listing has a brand list price. Compare by CPU model, RAM and SSD, not by title.

**Facebook Marketplace.** Readable signed out. Search: `facebook.com/marketplace/<city>/search/?query=<q>&exact=false` (`jakarta` works; without a city it falls back to San Francisco). About 24 cards per query, radius 65 km; scrolling added none. Cards are `a[href*="/marketplace/item/"]`: `innerText` lines are price, title, area. An item page `/marketplace/item/<id>/` gives `og:title`, `og:description` (truncated) and `og:image` (curl downloads it); the body text after "Toys and games" has price, "Listed N weeks ago in <area>", condition, the full description and "Seller details" (name, rating count in brackets when there is one, "Joined Facebook in YYYY"). Two of 18 pages came back as the login wall after 3.8 s: reload with a 5.5 s wait. Traps: placeholder prices (`IDR123`, `Free`, `IDR1,500` for 1.5jt); "terima/tampung/menerima" listings are buyers, not sellers; a shop's headline price can be the unit without RAM and SSD, with the real tiers in the description; "mini PC" titles include towers, so look at the photo.

**OLX (olx.co.id).** Search: `/items/q-<words-with-dashes>`. Cards are `a[href*="/item/"]`: price, title, area, date. Most hits for a generic query are buyers' ads. The item page hides the description behind "Selengkapnya": click it, then read from "Deskripsi". The card price can be the barebone price (RAM and disk as add-ons in the description). Photo: `og:image` on apollo.olx.co.id.

**Tokopedia, used PCs.** Search without `shop_tier` and without `condition=2`: refurb shops list used units as new, and the "Bekas" filter returned 8 items. `pmin`/`pmax` keep out spare parts. **The search price and the title disagree**: the title names the top variant (i5, 16GB, 512GB) and the price is the cheapest one (i3, no RAM, no SSD). On the product page, click the chips inside `eval` (`button[class*="unf-chip"]` matched by exact text, 800 to 900 ms apart) and read `lblPDPDetailProductPrice` and `Terpilih:` per combination; three or four combinations fit one `eval`. The same trap is on Mall listings of new mini PCs ("BARBONE, DOS" as the default variant). Shop rating is the line `4.9 (833)` under the shop name.

Shopee still needs a login (2026-12-09, `spaces` reported signed out).
