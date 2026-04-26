# Wiring mainstreet-invest into Claude Desktop

This guide assumes you've cloned the repo and `uv sync --all-extras` works.

## 1. Find your Claude Desktop config

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

If the file doesn't exist, create it.

## 2. Add the MCP servers

Add the following entries (replace `/ABS/PATH/TO/mainstreet-invest` with your repo path):

```json
{
  "mcpServers": {
    "mainstreet-tw": {
      "command": "uv",
      "args": ["--directory", "/ABS/PATH/TO/mainstreet-invest", "run", "mainstreet-tw"]
    },
    "mainstreet-us": {
      "command": "uv",
      "args": ["--directory", "/ABS/PATH/TO/mainstreet-invest", "run", "mainstreet-us"],
      "env": {
        "EDGAR_CONTACT_EMAIL": "you@example.com"
      }
    }
  }
}
```

`EDGAR_CONTACT_EMAIL` is recommended — SEC's EDGAR edge requires a contactful
User-Agent and may rate-limit or block requests with the placeholder address.
Set it to a real address you can be reached at.

## 3. Restart Claude Desktop

Quit completely (cmd-Q on macOS) and re-open. You should see a tools indicator
appear once both servers boot successfully.

## 4. Verify

In a new chat, ask:

> What's the company profile for 2330.TW?

Claude will call `mainstreet-tw.get_company_profile` and return the data.

Or for US:

> Fetch the two most recent 10-Ks for AAPL.

Claude will call `mainstreet-us.get_sec_filing(ticker="AAPL", form_type="10-K", n=2)`.

## Troubleshooting

- **Tools don't appear:** Check Claude Desktop logs at:
  - macOS: `~/Library/Logs/Claude/mcp*.log`
- **`uv: command not found`:** Use the full path to `uv` in `command` (e.g.
  `/Users/you/.local/bin/uv`).
- **Smoke test outside Claude Desktop:** Run
  `uv run python scripts/verify_setup.py` from the repo root. It should print
  `OK` after fetching the TSMC and Apple profiles.
- **EDGAR returns 403:** Set `EDGAR_CONTACT_EMAIL` in the `env` block above.
