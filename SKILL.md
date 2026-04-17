---
name: "amac-fund-api"
description: "Use when the user wants to query the Asset Management Association of China (AMAC) private fund public disclosure site at `gs.amac.org.cn/amac-infodisc/res/pof/fund/index.html` and prefers API-based retrieval instead of visual browser pagination. Suitable for official searches by keyword, manager, filing date, establishment date, status, region, and CSV or JSON export."
---

# AMAC Fund API

## When to use
- The user asks to search the AMAC private fund public disclosure site, the "中国私募基金备案网", or `gs.amac.org.cn/amac-infodisc/res/pof/fund/index.html`.
- The user wants official private fund filing results by keyword, manager, filing date, establishment date, status, region, or manager cross-check.
- The user wants bulk retrieval, reproducible searches, CSV/JSON export, or result counts across many pages.
- The user explicitly wants API-based pulling instead of visual browser pagination.

## Default approach
1. Prefer the bundled script at [scripts/query_amac_fund_api.py](scripts/query_amac_fund_api.py).
2. Query the official endpoint directly instead of paging the browser UI.
3. If the network call fails in the sandbox, rerun with escalated permissions rather than switching to Computer Use.
4. Export raw structured results before summarizing.
5. Use visual browser checks only as a fallback when the endpoint changes or the front-end script must be re-inspected.

## Quick start
YTD keyword search:

```bash
python3 /Users/jaysonyu/.codex/skills/amac-fund-api/scripts/query_amac_fund_api.py \
  --keyword 多策略 \
  --record-from 2026-01-01 \
  --record-to 2026-04-17 \
  --format csv \
  --output /tmp/amac_multistrategy.csv
```

Filter to specific managers after pulling:

```bash
python3 /Users/jaysonyu/.codex/skills/amac-fund-api/scripts/query_amac_fund_api.py \
  --keyword 宏观 \
  --record-from 2026-01-01 \
  --record-to 2026-04-17 \
  --manager-regex '明汯|黑翼|龙旗|半鞅' \
  --format tsv
```

If your local Python environment hits an SSL certificate chain error, retry with:

```bash
python3 /Users/jaysonyu/.codex/skills/amac-fund-api/scripts/query_amac_fund_api.py \
  --keyword 多策略 \
  --record-from 2026-01-01 \
  --record-to 2026-04-17 \
  --insecure
```

Inject less-common API payload fields directly:

```bash
python3 /Users/jaysonyu/.codex/skills/amac-fund-api/scripts/query_amac_fund_api.py \
  --keyword 明汯 \
  --payload-json '{"managerType":"mt01","workingState":"inOperation"}' \
  --format json
```

## Output schema
The bundled script normalizes each record into:

- `manager_name`
- `fund_name`
- `fund_no`
- `record_date`
- `establish_date`
- `manager_type`
- `working_state`
- `mandator_name`
- `source_url`
- `manager_url`

Use `csv` or `json` when handing data back to the user. Use `tsv` for quick terminal filtering.

## Query guidance
- The site search is fuzzy. `keyword` matches fund name, manager name, and mandator name together.
- If the user needs an exact subset of managers, pull broadly first, then filter locally with `--manager-regex`.
- This endpoint does not expose a clean normalized "strategy" field in the result list. For requests like "多策略" or "宏观", treat that as product-name keyword filtering unless you verify another official field.
- Always state the absolute date range you used, for example `2026-01-01` to `2026-04-17`.
- Keep official AMAC links in the final answer. The public search page is `https://gs.amac.org.cn/amac-infodisc/res/pof/fund/index.html`.
- If Python SSL verification fails because of the local certificate chain, retry with `--insecure` and say so explicitly in your summary.

## If the API changes
1. Fetch the public page HTML.
2. Inspect `res/pof/fund/js/fundlist.js` to confirm the current endpoint and payload mapping.
3. Update the bundled script instead of falling back permanently to visual pagination.

## Reference
For endpoint details and payload field names, read [references/api.md](references/api.md).
