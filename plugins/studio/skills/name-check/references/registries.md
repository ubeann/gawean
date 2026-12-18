# Trademark registries

The two registries of step 4, how to read them, and the classes to check and file in. Both need a real browser: a plain request gets a redirect from the first and a challenge page from the second. Use the host's browser tools (in T3 Code the `yab-browser` skill), and close the tabs afterwards.

## How to read a registry

1. **Control search first.** Search a mark that is certain to exist in that registry (a large local brand). A registry that shows nothing for it is not answering, and its "no results" for the candidate means nothing.
2. **Exact search** for the candidate, as one word.
3. **Sound-alike search**, with the registry's own phonetic or fuzzy option. Read the first page and note the three nearest marks: a mark that differs in one letter or one sound, in the same class, is the kind that blocks a filing.
4. **Classes and owner of every hit.** A hit in an unrelated class is a note, not a block; a hit in the product's own classes is a block until a professional says otherwise.
5. **A captcha goes to the owner.** Hand the tab over and wait; a skipped registry is `not checked`.

## The registries

| Registry | Covers | Search page | Notes |
|---|---|---|---|
| PDKI | Indonesia's office, DJKI | `https://pdki-indonesia.dgip.go.id/search?type=trademark&keyword=<name>&page=1` | the "Fonetik" tab is the sound-alike search; the page says "kata kunci" with the name when it has answered; a plain request is redirected |
| WIPO Global Brand Database | about 90 national and regional sources | `https://branddb.wipo.int/en/similarname`, type the name into "Brand name" | the default search is "contains the word"; the strategy menu has fuzzy and phonetic; a plain request gets a challenge page |

For another home market, read that country's own office the same way and keep WIPO as the second registry. Add a row here once a registry has been read successfully.

## Classes

A product is checked and filed in the class of its software and the class of the service it sells. The Nice classes that come up for apps:

| Class | Covers | Applies to |
|---|---|---|
| 9 | downloadable software, mobile apps | every app |
| 42 | software as a service, hosted software | every product with an online service |
| 36 | financial and monetary services | finance, payments, budgeting |
| 41 | education and entertainment services | learning, games, media |
| 35 | advertising, retail and business services | marketplaces, shops |

Confirm the wording against the office's own class list before filing. Where the office gives the mark to whoever files first, as Indonesia's does, recommend filing the software class and the service class as soon as the name is chosen.

## What a search cannot tell

- Applications filed in the last weeks may not be in either database.
- An unregistered mark in use can still have rights in some countries.
- Whether two marks are confusingly similar is a legal judgement. Say that a registered consultant can run a full clearance, and that the office itself warns against deciding on its search alone.
