# mainstreet-invest — Design Spec

**Date:** 2026-04-25
**Status:** Approved (brainstorming complete, awaiting implementation plan)
**Repo:** `mainstreet-invest`
**Tagline:** AI 研究輔助工具集，給「指數＋衛星」風格的長期投資者

---

## 1. Positioning & Principles

A research-assist toolkit for everyday long-term investors who run an **index-core + satellite-stock-picking** strategy across Taiwan and US markets. Built on top of Claude Code, MCP servers, and (later) multi-agent orchestration.

### Non-negotiable principles

1. **Research, not trading.** Agents and skills produce research reports. All buy/sell decisions are made by the human.
2. **No broker integration. Ever.** Read-only data; no order execution; no API keys for trading platforms.
3. **Free data sources first.** TWSE OpenAPI, MOPS, SEC EDGAR, yfinance. Paid sources are a v2 extension point.
4. **Honest about limits.** Cite STOCKBENCH: most LLM agents do not beat buy-and-hold on timing. Position the tool accordingly.
5. **Privacy by default.** Personal portfolio lives on local disk only.

### Out of scope (now and forever)

- Order execution / broker APIs
- Tax filing / CPA-grade reports
- A web/mobile UI (separate project: `invest-tree`)
- Day-trading / technical analysis / sentiment timing

---

## 2. Repository Structure

```
mainstreet-invest/
├── README.md                    # quickstart + 「不構成投資建議」聲明
├── LICENSE                       # MIT
├── pyproject.toml                # uv + ruff + mypy + pytest
├── .python-version               # 3.12
├── .gitignore                    # 含 ~/.mainstreet-invest/ 的引用說明
├── .github/workflows/ci.yml      # lint + type + test
│
├── docs/
│   ├── superpowers/specs/        # 設計文件（本檔）
│   ├── playbooks/                # 中文 SOP（給人讀）
│   │   ├── 01-record-trades.md
│   │   ├── 02-monthly-etf-check.md
│   │   ├── 03-stock-due-diligence.md
│   │   └── 04-annual-review.md
│   └── architecture/             # 模組關係圖、資料流
│
├── mcp_servers/
│   ├── shared/                   # cache、ratelimit、pydantic schemas
│   ├── tw_market/                # 台股 MCP server
│   ├── us_market/                # 美股 MCP server
│   └── portfolio/                # 個人持股 MCP server
│
├── skills/                        # Claude Code skills
│   ├── log-trade/
│   ├── etf-health-check/
│   ├── value-stock-dd/
│   ├── growth-stock-dd/
│   ├── industry-watch/
│   ├── earnings-watch/
│   └── annual-portfolio-review/
│
├── agents/                        # v2: LangGraph multi-agent (skeleton only in v1)
│   └── README.md                  # 解釋為何 v1 不實作
│
├── tests/
│   ├── shared/
│   ├── tw_market/
│   ├── us_market/
│   └── portfolio/
│
└── scripts/                       # one-off：資料下載、驗證、遷移
```

**User-data location** (NOT in repo): `~/.mainstreet-invest/`
```
~/.mainstreet-invest/
├── portfolio.yaml                 # 持股
├── watchlist.yaml                 # 關注清單 + 產業
├── reports/
│   ├── etf-health/<YYYY-MM>.md
│   ├── dd/<ticker>-<date>.md
│   ├── industry/<industry>-<date>.md
│   ├── earnings/<ticker>-<YYYYqQ>.md
│   └── annual/<YYYY>.md
├── memory/<ticker>.md             # 個股累積觀察
└── .cache/                        # API response cache (SQLite)
```

---

## 3. MCP Servers

Three Python MCP servers; all read-only; all Pydantic-typed I/O.

### 3.1 `mcp_servers/tw_market`

| Tool | Source | Purpose |
|---|---|---|
| `get_company_profile(ticker)` | TWSE OpenAPI | 基本資料、產業別 |
| `get_monthly_revenue(ticker, n=24)` | TWSE 月營收 | 24 個月營收 + YoY |
| `get_financial_statements(ticker, type, n=8)` | TWSE 季報 | 損益/資負/現金流 |
| `get_dividend_history(ticker, n=10)` | TWSE 股利 | 10 年股息 |
| `get_price_history(ticker, period)` | yfinance (`.TW`) | OHLCV |
| `get_etf_holdings(ticker)` | TWSE ETF | 0050、006208 持股 |
| `get_material_announcements(ticker, since)` | MOPS 重訊 | 公司重大訊息 |
| `get_earnings_call_materials(ticker, year, q)` | MOPS 法說會 | 簡報 PDF + 議事錄 |
| `screen_by_fundamentals(filters)` | local cache | 批次篩選 |

### 3.2 `mcp_servers/us_market`

| Tool | Source | Purpose |
|---|---|---|
| `get_company_profile(ticker)` | yfinance | 基本資料 |
| `get_financials(ticker, period)` | yfinance | 10-K/10-Q 數值 |
| `get_sec_filing(ticker, form_type, n=4)` | SEC EDGAR | 10-K / 10-Q / 8-K / DEF 14A 原文 |
| `get_price_history(ticker, period)` | yfinance | OHLCV |
| `get_etf_holdings(ticker)` | yfinance | VTI / VOO / QQQ 等 |
| `get_insider_trades(ticker)` | SEC EDGAR Form 4 | 內部人交易 |
| `get_earnings_press_release(ticker, year, q)` | yfinance + IR pages | Earnings PR |

### 3.3 `mcp_servers/portfolio`

讀本機 `~/.mainstreet-invest/*.yaml` 的純函式 server。

| Tool | Purpose |
|---|---|
| `get_holdings()` | 全部持股 + lots |
| `get_holding(ticker)` | 單檔詳細 |
| `compute_returns(ticker?, period?)` | 已實現 / 未實現報酬，TWD 統一 |
| `compute_allocation()` | 核心/衛星實際比例 |
| `detect_drift(threshold=0.05)` | 偵測偏離目標配置 |
| `get_watchlist()` | 全部關注清單 |
| `get_industry(name)` | 單一產業設定 + 標的 |
| `append_trade(payload)` | 互動寫入新交易（給 `log-trade` skill 用） |

### 3.4 `mcp_servers/shared`

- **HTTP cache**：`hishel` (async) + SQLite，預設 TTL 1 day per ticker
- **Rate limit**：自製 token bucket，TWSE ≤ 3 req/s，SEC EDGAR 加 `User-Agent` 並遵守 10 req/s 限制
- **Schemas**：Pydantic v2，所有 tool 共用 `Ticker`, `Money`, `FinancialPeriod` 等基礎型別
- **Errors**：API 失敗時回 cache；cache miss 則明確報錯（不假裝資料）
- **Logging**：寫到 `~/.mainstreet-invest/.cache/logs/`，僅本機

### 3.5 Data sources & licensing

| Source | Cost | Notes |
|---|---|---|
| TWSE OpenAPI | Free | 官方、無 key、有 rate limit |
| MOPS 公開資訊觀測站 | Free | 半結構化，需要 HTML/PDF 解析 |
| SEC EDGAR | Free | 須遵守 fair-use、放 User-Agent |
| yfinance | Free | 非官方，可能斷線；不可商業使用須留意 |
| FinMind 免費版 | Free w/ 註冊 | 補強籌碼資料 |
| Polygon.io | Paid | v2 擴充點 |

---

## 4. Skills Catalog (Claude Code)

7 個 skills，全部依賴 MCP servers 取資料。每個 skill 開頭顯示「⚠️ 此報告為研究觀察，不構成買賣建議」。

| # | Skill | Trigger | Frequency |
|---|---|---|---|
| 1 | `log-trade` | 「我今天買了 X」 | 每次交易 |
| 2 | `etf-health-check` | 月度檢查 | 每月 |
| 3 | `value-stock-dd` | 價值股 DD | ad hoc |
| 4 | `growth-stock-dd` | 成長股 DD | ad hoc |
| 5 | `industry-watch` | 產業掃描 + 前瞻 | 每季 |
| 6 | `earnings-watch` | 財報 / 法說會分析 | 每次財報 |
| 7 | `annual-portfolio-review` | 年度持股回顧 | 每年 |

### 4.1 `log-trade`
互動式問 ticker / 日期 / 股數 / 價格 / 幣別 / 券商 / 備註，append 到 `portfolio.yaml`。寫入前 dry-run 顯示 diff，使用者確認再落檔。

### 4.2 `etf-health-check`
讀 portfolio → 對每個 `category=core_etf` 的標的：抓持股明細、expense ratio、追蹤誤差、計價幣別暴險、跨 ETF 重複持股、單一個股集中度（>20% 警示）、配置漂移（vs `target_allocation`）。產出 markdown 健檢報告 + 再平衡建議。

### 4.3 `value-stock-dd`（巴菲特式 checklist）
1. **生意品質**：5 年 ROE / 毛利率 / 營利率
2. **資本結構**：負債比、利息覆蓋、FCF 穩定性
3. **護城河訊號**：毛利 vs 同業、市占、研發/營收
4. **管理品質**：股息一致性、回購紀錄、ROIC
5. **估值**：本益比 vs 歷史、PEG、保守 DCF
6. **紅旗**：應收/存貨/商譽異常
7. **產出**：合理價區間 + 是否進入安全邊際

### 4.4 `growth-stock-dd`
1. **成長軌跡**：營收/EPS 5 年 CAGR + 8 季 YoY
2. **TAM 與滲透率**
3. **單位經濟**：毛利擴張、Rule of 40、研發產出
4. **領先指標**：在手訂單、產能、客戶集中度
5. **估值**：EV/Sales、PSG、隱含成長率
6. **風險**：成長維持性、競爭格局
7. **產出**：成長性評分 + 「目前價隱含的市場預期」

### 4.5 `industry-watch`
讀 `watchlist.yaml` 的產業清單 → 對每個產業：聚合所有標的的營收 YoY、毛利、籌碼、重訊摘要。LLM 判斷 S 曲線位置（早期/成長/成熟/衰退）+ 主要催化劑與風險 + 同業相對強弱。**交叉比對你 portfolio 在該產業的暴險與標的相對 alpha**，產出「需要深度檢視的部位」清單。

### 4.6 `earnings-watch`
**輸入**：單一 ticker 或 `--from-watchlist`。
**台股**：MOPS 法說簡報 + 議事錄 + 季報 MD&A + 重訊。
**美股**：SEC 10-K/10-Q/8-K + IR earnings PR；transcript 用 Anthropic web search 補（v1，不接付費 transcript API）。
**萃取**：guidance 變化、管理階層語氣、Q&A 痛點、新揭露風險、資本配置訊號。
**比對**：公布後 D+1 / D+3 / D+5 股價 + 法人 + 產業同期表現。
**產出**：2-3 頁 brief；自動 append 到 `~/.mainstreet-invest/memory/<ticker>.md` 累積 guidance 履歷。

### 4.7 `annual-portfolio-review`
讀 portfolio → 算每檔已實現/未實現/相對 0050 / VTI / 配息 → 重跑簡版 DD（複用 4.3/4.4 核心邏輯）→ 標記繼續持有 / 深度檢視 / 賣出候選 → 配置漂移 → 再平衡建議。

### 4.8 Skill 共通設計

- 報告寫到 `~/.mainstreet-invest/reports/<category>/<filename>.md`
- 都有 `--mode=quick|standard|deep`（quick = 5min, deep = 30min + extended thinking）
- Skills 不直接打外部 API，只透過 MCP server tools
- 每個 skill 有對應的 playbook 教使用者怎麼讀報告、怎麼使用結果

---

## 5. User Data Schemas

### 5.1 `portfolio.yaml`

```yaml
profile:
  base_currency: TWD
  target_allocation:
    core_etf: 0.80
    satellite_value: 0.10
    satellite_growth: 0.10

holdings:
  - ticker: "0050.TW"
    category: core_etf       # core_etf | satellite_value | satellite_growth
    lots:
      - date: 2024-03-15
        shares: 1000
        price: 142.5
        currency: TWD
        broker: "永豐"
        note: "首次買入"
    dividends_received:
      - date: 2024-07-15
        amount: 3500
        currency: TWD

  - ticker: "AAPL"
    category: satellite_growth
    lots:
      - date: 2024-05-10
        shares: 10
        price: 185.4
        currency: USD
        fx_rate_to_base: 31.8   # USD → TWD at trade time
        broker: "Firstrade"
```

### 5.2 `watchlist.yaml`

```yaml
industries:
  - name: "AI 半導體"
    us_tickers: [NVDA, AMD, AVGO, TSM, ASML]
    tw_tickers: ["2330.TW", "2454.TW", "3231.TW"]
    keywords: ["AI accelerator", "HBM", "advanced packaging"]
    last_review: 2026-04-15
    notes: |
      自由文字筆記。例：關注 HBM4 量產時程、輝達下一代架構。

individual_watchlist:
  - ticker: "BRK.B"
    style: value
    added_on: 2026-03-01
    why: "巴菲特退場後估值修正，等安全邊際"
```

---

## 6. Tooling

| Concern | Choice | Notes |
|---|---|---|
| Package manager | `uv` | rust-based, fast |
| Python | 3.12 | |
| Lint / Format | `ruff` | replaces black + flake8 + isort |
| Type check | `mypy --strict` | 強制嚴格 |
| Test | `pytest` + `pytest-asyncio` | |
| Test data | `vcrpy` | 錄 API response 給 CI 用 |
| MCP SDK | `mcp` (Anthropic 官方) | |
| HTTP | `httpx` + `hishel` (cache) | async |
| Schema | `pydantic` v2 | |
| LLM | `anthropic` 官方 SDK | model: `claude-sonnet-4-6`, summaries 可降 `claude-haiku-4-5` |
| Agents (v2) | `langgraph` | v1 不裝 |

### 6.1 CI

GitHub Actions：lint + type + test on PR。不接 codecov / Sentry / 任何外部服務（隱私）。

### 6.2 License & Visibility

- **License**：MIT
- **Visibility**：建議 public（無商業敏感邏輯、可被 fork）；若有疑慮可先 private
- **README 開頭**：明顯標示「⚠️ 本工具產出研究觀察，不構成投資建議。本工具不接券商 API、不執行交易。」

---

## 7. Agents (v2 — Deferred)

V1 不實作 agents。`agents/README.md` 會說明 v2 的設計：

- 4 agents（fundamental, news, debate-team, portfolio-risk）
- LangGraph orchestrator
- 兩個主要任務：單檔深度研究、投組週度掃描
- Memory 機制：`~/.mainstreet-invest/memory/<ticker>.md`
- Bull / Bear 辯論用 Sonnet；快速摘要用 Haiku（成本 3x 省）

從 TradingAgents 移除：sentiment / technical / trader（與長期投資不相關）。

---

## 8. V1 Milestones

4 phases，目標 4 週內完成 v1。

| Phase | Scope | Deliverable | Acceptance |
|---|---|---|---|
| **P1** | Repo skeleton + shared MCP base | `uv run pytest` 通過、CI 綠 | Empty servers boot in Claude Desktop |
| **P2** | `tw_market` + `us_market` MCP | 7-9 tools each + cache + tests | 在 Claude 內查到 2330 / AAPL 完整基本面 |
| **P3** | `portfolio` MCP + `log-trade` + `etf-health-check` | 持股紀錄 + 月度健檢 | 自己跑一次月度健檢產出有用報告 |
| **P4** | 其餘 5 skills（DD x2 / industry / earnings / annual） | 全 skills 上線 + 4 篇 playbook | 對 1 台股 + 1 美股各做一次 deep DD |

### Acceptance criteria for v1 ship

- [ ] `/value-stock-dd 2330.TW` 在 30 分鐘內產出扎實 DD 報告
- [ ] `/log-trade` 互動式記錄一筆交易並正確寫入 portfolio.yaml
- [ ] `/etf-health-check` 能識別「核心配置漂移 > 5%」並建議再平衡
- [ ] 測試覆蓋 ≥ 80%（共用層 + MCP server 層）
- [ ] 無 hardcoded secrets，所有 API key 走 env var
- [ ] README + 4 篇中文 playbook 完成

---

## 9. Open Questions / Future Work

- **付費資料源**：FinMind 付費版、Polygon.io、Refinitiv — v2 評估
- **法說會 transcript**：v1 用 web search 拼湊，v2 評估接 AlphaSense / Seeking Alpha 付費
- **多人協作**：portfolio.yaml 目前單人；未來若家庭共用要加多 profile
- **稅務**：v1 完全不碰；台美雙重課稅、海外所得規劃留給 CPA
- **Backtest**：v1 不做；長期投資也不太需要 backtest 工具

---

## 10. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| yfinance / TWSE API 突然斷線 | 多源 fallback；cache + 明確錯誤訊息 |
| Claude / LLM 對財報判讀錯誤 | 報告永遠列出 raw data 來源；強調研究而非建議 |
| 使用者誤信 AI 報告做決策 | README + 每份報告開頭聲明；Playbook 教如何質疑 AI 結論 |
| API 用量 / 成本失控 | aggressive caching；quick mode 用 Haiku |
| 隱私洩漏（持股資訊） | 全本機 / 不上傳 / `~/.mainstreet-invest/` 不在 repo |

---

**End of Spec.**
