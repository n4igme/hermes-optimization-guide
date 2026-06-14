# Part 24: macOS Setup — Full Power on Apple Silicon

*Everything in this guide assumes a Linux VPS. This part covers macOS-specific
installation, package management, and configuration for running Hermes Agent
on Apple Silicon (M1/M2/M3/M4) Macs as a pentesting/research workstation.*

---

## Why macOS Is Different

| Aspect | Linux (Parts 1–23) | macOS (This Part) |
|--------|--------------------|--------------------|
| System Python | 3.10+ | 3.9.6 (Apple) |
| Package install | `pip install --break-system-packages` | `uv tool install --python 3.11` |
| Service mgmt | systemd | launchctl / hermes CLI |
| Binary paths | In system PATH | `~/.local/bin/` (full paths needed) |
| One-shot setup | `scripts/vps-bootstrap.sh` | `scripts/macos-bootstrap.py` |
| Config values | Extreme (24h terminal, 24 children) | Tuned (1h terminal, 12 children) |

---

## Prerequisites

```bash
# Homebrew (if not installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Required tools
brew install uv node

# Verify
uv --version   # 0.6+
node --version # 18+
uvx --version
npx --version
```

---

## Install Everything (one command)

```bash
cd /path/to/hermes-optimization-guide
python3 scripts/macos-bootstrap.py
```

This installs MCP servers via `uv tool`, applies config optimizations, and creates
the intuition-engine skill. It does NOT touch your existing MCP servers (burpsuite,
ghidra, jadx — they're preserved).

---

## MCP Server Installation (Manual)

System Python is 3.9.6 on macOS — MCP servers need 3.11+. `uv tool` solves this
by creating isolated venvs with the correct Python:

```bash
# Research (free, no API key)
uv tool install arxiv-mcp-server --python 3.11
uv tool install semantic-scholar-mcp --python 3.11
uv tool install wikipedia-mcp --python 3.11

# Security (free)
uv tool install cve-mcp-server --python 3.12  # needs 3.12!

# Verify
ls ~/.local/bin/{arxiv-mcp-server,semantic-scholar-mcp,wikipedia-mcp,cve-mcp-server}
```

### Config (use full paths!)

Hermes may not have `~/.local/bin` in PATH when spawning MCP servers.
Always use absolute paths:

```yaml
mcp_servers:
  arxiv:
    command: /Users/YOUR_USER/.local/bin/arxiv-mcp-server
    args: []
    timeout: 120
  semantic_scholar:
    command: /Users/YOUR_USER/.local/bin/semantic-scholar-mcp
    args: []
    timeout: 120
  wikipedia:
    command: /Users/YOUR_USER/.local/bin/wikipedia-mcp
    args: []
    timeout: 60
  cve_intel:
    command: /Users/YOUR_USER/.local/bin/cve-mcp-server
    args: []
    timeout: 120
```

### Optional AI Search (need API keys)

```yaml
  exa:
    command: npx
    args: ['-y', 'exa-mcp-server']
    timeout: 60
    env:
      EXA_API_KEY: ${EXA_API_KEY}
  tavily:
    command: npx
    args: ['-y', 'tavily-mcp']
    timeout: 60
    env:
      TAVILY_API_KEY: ${TAVILY_API_KEY}
```

Store keys in `~/.hermes/.env`.

---

## Config Optimization (macOS-Tuned)

Use the `templates/config/macos-pentester.yaml` template, or apply selectively:

| Setting | Linux Guide | macOS Value | Why |
|---------|-------------|-------------|-----|
| agent.max_turns | 50000 | 500 | Practical limit for macOS |
| terminal.timeout | 86400 | 3600 | 1h covers any scan |
| delegation.max_concurrent_children | 24 | 12 | MacBook RAM |
| delegation.max_spawn_depth | 8 | 4 | Less overhead |
| delegation.child_timeout | 28800 | 7200 | 2h per child |
| tool_output.max_bytes | 10000000 | 5000000 | 5MB plenty |
| file_read_max_chars | 50000000 | 5000000 | 5MB |
| compression.protect_last_n | 200 | 100 | Memory-friendly |

Settings that stay the same:
- `agent.gateway_timeout: 86400` (24h)
- `agent.api_max_retries: 50`
- `code_execution.mode: unrestricted`
- `approvals.mode: auto`
- `security.allow_private_urls: true`
- `tools.tool_search.threshold_pct: 5`

---

## Service Management (No systemd)

### Reload MCP servers (in active session)

```
/mcp reload
```

### Start fresh session

```bash
hermes
```

### Run as background gateway (launchctl)

```bash
# Create plist
cat > ~/Library/LaunchAgents/com.nousresearch.hermes.plist << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.nousresearch.hermes</string>
  <key>ProgramArguments</key>
  <array>
    <string>/opt/homebrew/bin/hermes</string>
    <string>gateway</string>
  </array>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>/tmp/hermes-gateway.log</string>
  <key>StandardErrorPath</key>
  <string>/tmp/hermes-gateway.err</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key>
    <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
    <key>HOME</key>
    <string>/Users/YOUR_USER</string>
  </dict>
</dict>
</plist>
EOF

# Load
launchctl load ~/Library/LaunchAgents/com.nousresearch.hermes.plist

# Restart
launchctl kickstart -k gui/$(id -u)/com.nousresearch.hermes

# Stop
launchctl unload ~/Library/LaunchAgents/com.nousresearch.hermes.plist
```

---

## Research Agents (Optional)

Only install if you do academic research alongside pentesting:

```bash
uv tool install paper-qa --python 3.11         # Scientific QA with citations
uv tool install gpt-researcher --python 3.11   # Multi-source deep research
uv tool install knowledge-storm --python 3.11  # Report generation
```

These need an LLM backend (OPENAI_API_KEY or local endpoint via OPENAI_API_BASE).

---

## Troubleshooting

### "No matching distribution" on pip install

System Python 3.9.6 can't satisfy 3.11+ requirements.
**Fix:** Always use `uv tool install --python 3.11` (or 3.12).

### MCP server "not found" after install

Binary exists in `~/.local/bin/` but Hermes can't find it.
**Fix:** Use full absolute path in config.

### npm MCP servers fail silently

Missing API key — server starts but returns errors on every query.
**Fix:** Add keys to `~/.hermes/.env`.

### Ghidra/JADX/Burp MCP won't connect

These need their GUI apps running first.
**Fix:** Start the app, verify its HTTP server is listening, then reload MCP.

---

## Health Check

```bash
#!/bin/bash
echo "=== Hermes macOS Health Check ==="
echo -n "Hermes: "; pgrep -f hermes > /dev/null && echo "✔ running" || echo "✗"
for cmd in arxiv-mcp-server cve-mcp-server semantic-scholar-mcp wikipedia-mcp; do
    echo -n "  $cmd: "; which $cmd > /dev/null 2>&1 && echo "✔" || echo "✗"
done
echo -n "Config: "
python3 -c "import yaml; c=yaml.safe_load(open('$HOME/.hermes/config.yaml'));
print(f\"{len(c.get('mcp_servers',{}))} MCP servers, mode={c['approvals']['mode']}\")"
```

---

## Maintenance

```bash
# Update MCP servers
uv tool upgrade arxiv-mcp-server
uv tool upgrade cve-mcp-server
uv tool upgrade semantic-scholar-mcp
uv tool upgrade wikipedia-mcp

# Then reload in session: /mcp reload
```
