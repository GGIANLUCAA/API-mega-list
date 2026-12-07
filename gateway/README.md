# Keyless Gateway — public research only

Repository: GGIANLUCAA/API-mega-list
Branch: research/keyless-gateway-20261207

This gateway routes public read-only requests via a standard GitHub-hosted runner, not the restricted local ChatGPT runtime. No API credentials, paid actors, or arbitrary URLs. The branch and all request history/logs are public: never submit confidential information, personal data or secrets. No automatic schedule, no production deployment.

## How to use from a future conversation

1. Fetch gateway/keyless_gateway.py and gateway/request.json on the branch.
2. Select supported operations based on the user task, checking provider policies.
3. Update gateway/request.json using its current blob SHA. Use a fresh request ID; at most four distinct operations.
4. Fetch workflow runs for the returned commit SHA with event push. Inspect the job and actual GATEWAY_RECEIPT log lines. Only report verified results, distinguish NO_MATCH from DATA_OK and errors. If not complete, report pending, not success.
5. Never retry access denial or rate limit automatically. No requests on unrelated branches, no changes to artistic projects.

Example:
```json
{"version":1,"id":"example-public-001","operations":[{"op":"companies.gleif","arg":"Ferrari"},{"op":"currency.ecb","arg":"GBP,PLN"}]}
```

## Operations

| Operation | Argument | Scope |
|---|---|---|
| currency.ecb | GBP,PLN | ECB-based currencies, date included |
| supplier.fr | revetement sol | French public company search, not product stock |
| catalog.apify | google shopping | Actor metadata only, never runs actors |
| github.public | owner/repo | Public repository metadata |
| product.food | 3017620422003 | Food barcode |
| prices.open | 3017620422003 | Historical observations, not live cheapest price |
| knowledge.wikidata | linoleum | Entity matches, possibly ambiguous |
| vehicle.models | Fiat | US-market vPIC coverage |
| books.openlibrary | Italian design | Bibliographic metadata |
| art.artic | Monet | Museum metadata, public domain filter; review image rights |
| research.crossref | linoleum flooring | DOI and publication metadata |
| companies.gleif | Ferrari | LEI entities only; not exhaustive business registry |
| art.cleveland | Monet | Cleveland museum open-access metadata |
| images.commons | linoleum flooring | Commons file metadata and reported licenses |
| research.europepmc | vinyl flooring | Scientific literature metadata |
| software.npm | json schema | JavaScript package discovery |

| vehicle.recalls.us | Dodge,Journey,2018 | US safety recalls by make/model/year, not VIN-specific |
| data.fr | caravanes | French public dataset discovery |
| economy.worldbank | ITA | GDP indicator in current USD with year |
| software.github.search | price comparison | Public repository discovery |

V4 acceptance: 15 of 16 operations returned data; Europe PMC timed out. V5 adds four operations, tested separately at request commit 188d719b01ad6ccce0c41cfa496796e2d8d999ea.

Verified first 12 routes in runs 47716399088, 47716651173, 47717100792, 47718669097. Four further routes added; test run 47745452166. Check actual run receipts for individual operation status.

No paid services or API credits. Standard public GitHub-hosted runner subject to provider usage policies and limits. A successful response does not imply completeness, accuracy, commercial-use clearance, or real-time availability. This is a fixed allowlist gateway, not a general HTTP proxy. Private/authenticated gateway is separate future work.
