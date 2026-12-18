---
name: name-check
description: Check name candidates for a product or app against every registry in one pass. Screens each for meaning and sound in the market's languages, reads the App Store and Play Store per country and the domains per TLD with a script, then the trademark registries (the home office and WIPO) in a browser, and reports one table in which every cell is a result or says why it was not checked. Use when the user wants a name for a product, asks whether a name is taken or available, or asks for a domain or trademark check. A mascot's own name is character-design; the product's brief and positioning is design-direction.
---

# Name check

A name is cleared one registry at a time, and each registry the owner has to ask for is a turn in which the pick can fall. In one product's naming the owner asked four times (the App Store, then the Play Store and the domains, then the trademarks), the first pick was dropped after the second answer, and the script that read the stores was written in a scratch folder and lost. This skill reads every registry for every candidate before the owner sees a pick.

`<skill-dir>` below is the folder holding this file. The script needs curl, and whois when it is installed.

## Steps

### 1. Frame the check

Write down, from the conversation and the product's `PRODUCT.md` when it exists, asking the owner once for what is missing:

- **What is named** and what it does, in one line.
- **The markets**: the countries it launches in first, and the languages a buyer there reads the name in.
- **The platforms**: iOS, Android, web. They decide which stores and TLDs matter.
- **The candidates**: the owner's own, or, when the owner asks for ideas, twenty or more drawn from the product's own words for what it does differently, in the market's languages.

Done when the product line, the countries, the languages, the platforms and the candidate list are written down.

### 2. Screen meaning and sound

For each candidate, in each market language: what it means or sounds like, the brand it could be mistaken for, and whether a speaker of each language says it one way. A name that fails here is dropped with its reason, so no registry is read for it.

| Fails on | Example |
|---|---|
| Sounds like something unwanted | a finance app named like a gambling game |
| One letter from a known brand | a shop named one letter off a marketplace |
| Said two ways | English reads it "eye", the home market reads it "ee" |
| Means nothing outside the home market | fine for a local launch, a cost for a global one |

Done when every candidate has a line per language and is kept or dropped with a reason, and at most eight are kept.

### 3. Read the stores and the domains

```sh
python3 <skill-dir>/references/namecheck.py <name> [<name> ...] --countries <cc,cc> --tlds <tld,tld> --json <scratch>/names.json
```

Pass the countries from step 1 and the TLDs the platforms need: `com` and the market's own always, `app` for a mobile product, the others the owner cares about. It prints one table for the stores, one for the domains, and the matches behind each cell. A store match in another category still counts: note the category and how many ratings it has. A `not checked` cell is run again once, then reported as it is.

Done when every kept candidate has a row in both tables and no cell is empty.

### 4. Read the trademarks

For the three candidates that came through best, read the home market's trademark office and WIPO's Global Brand Database in a browser, as `references/registries.md` sets out: a control search first, then the exact name, then the sound-alike search, and the classes of every hit.

Done when each of the three has, per registry, its exact hits and nearest sound-alikes with their classes and owners, or a `not checked` line with the reason (a captcha the owner must pass, a registry that would not load).

### 5. Report

Render in chat, pick first:

1. **The pick** in one line, and the reason it beats the next one.
2. **One table**, a row per kept candidate: meaning and sound, App Store and Play Store per country, each TLD, each trademark registry. Every cell is a result or `not checked` with its reason.
3. **Dropped names** with the reason for each, so the owner does not spend time on them again.
4. **Limits**: how many apps each store search read, that filings of the last weeks may not show, that a free domain can be priced as premium, and that this is a search and no legal opinion.
5. **What to do now**: the domains to register today, and the classes to file in, from `references/registries.md`.

Done when the report is in chat and every candidate from step 1 appears in the table or the dropped list.

## Working habits

- One pass for everything. A registry left for the owner to ask about is a turn in which a pick can fall after it was announced.
- A lookup that failed is `not checked`, never clear.
- Recommend one name. A list of five equally good names hands the work back to the owner.
