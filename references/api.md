# AMAC fund search API

## Public search page
- `https://gs.amac.org.cn/amac-infodisc/res/pof/fund/index.html`

## Endpoint
- `POST https://gs.amac.org.cn/amac-infodisc/api/pof/fund?page=<zero-based-page>&size=<page-size>`
- Content type: `application/json`

## Request payload
Include only the fields you need. Common fields from the front-end script:

```json
{
  "keyword": "多策略",
  "keywordCode": "SBRH56",
  "putOnRecordPhase": "someCode",
  "managerType": "someCode",
  "workingState": "someCode",
  "fundType": "someCode",
  "province": "someCode",
  "city": "someCode",
  "district": "someCode",
  "establishDateQuery": {
    "from": "2026-01-01",
    "to": "2026-04-17"
  },
  "putOnRecordDate": {
    "from": "2026-01-01",
    "to": "2026-04-17"
  }
}
```

## Response shape
The API returns paginated JSON with:

- `content`
- `totalElements`
- `totalPages`
- `number`
- `size`

Each item in `content` usually contains:

- `id`
- `fundNo`
- `fundName`
- `managerName`
- `managerType`
- `workingState`
- `putOnRecordDate`
- `establishDate`
- `url`
- `managerUrl`
- `mandatorName`
- `managersInfo`

## Notes
- Pagination is zero-based.
- The official front-end uses page sizes like 20, but the API accepts larger values such as 100.
- The search is fuzzy across fund name, manager name, and mandator name.
- `fundSpecicalTipsCode` exists in the front-end code and has some special serialization behavior. If you need it, pass it via `--payload-json` and verify the server response.
- If dropdown code values are unclear, re-inspect the current front-end page and JavaScript before guessing.
- In some local environments, Python may fail SSL verification on this host. The bundled script supports `--insecure` as a fallback for that case.
