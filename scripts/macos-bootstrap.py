#!/usr/bin/env python3
"""
Hermes Agent — One-Shot Full Power Setup (macOS Edition)
Run this single script to apply ALL optimizations from the guide.
Tested on: macOS 15.x (Sequoia/Sonoma) with Homebrew Python/uv

Usage:
    python3 setup_hermes_full_power_macos.py

What it does:
    1. Installs all MCP server packages via uv tool (handles Python version)
    2. Installs research agents via uv tool
    3. Configures all MCP servers in ~/.hermes/config.yaml
    4. Applies full performance optimization
    5. Creates the intuition-engine skill
    6. Prints restart instructions (no systemd on macOS)

Prerequisites:
    - Hermes Agent installed and running
    - uv installed (brew install uv)
    - npm/npx available (brew install node)
    - Internet access for package downloads

Differences from Linux version:
    - Uses `uv tool install` instead of `pip install --break-system-packages`
    - Handles Python 3.11/3.12 requirement via uv's --python flag
    - No systemd — uses hermes CLI or launchctl
    - Full paths for MCP server binaries (~/.local/bin/)
    - Reasonable macOS defaults (not 86400s terminal timeout)
"""

import subprocess
import sys
import os
import shutil
from pathlib import Path

HOME = Path.home()
HERMES_DIR = HOME / ".hermes"
CONFIG_PATH = HERMES_DIR / "config.yaml"
SKILLS_DIR = HERMES_DIR / "skills"
LOCAL_BIN = HOME / ".local" / "bin"

# Check for yaml
try:
    import yaml
except ImportError:
    print("Installing PyYAML...")
    subprocess.run([sys.executable, "-m", "pip", "install", "pyyaml", "-q"])
    import yaml


def run(cmd, timeout=300):
    """Run shell command, return (stdout, exit_code)."""
    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=timeout
        )
        return result.stdout.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "TIMEOUT", 1
    except Exception as e:
        return str(e), 1


def section(title):
    print(f"\n{'═'*60}")
    print(f"  {title}")
    print(f"{'═'*60}")


def check_prerequisites():
    """Verify required tools are available."""
    section("PREREQUISITE CHECK")
    
    checks = {
        "uv": "brew install uv",
        "uvx": "brew install uv",
        "npx": "brew install node",
    }
    
    all_ok = True
    for tool, fix in checks.items():
        path = shutil.which(tool)
        if path:
            print(f"  ✔ {tool}: {path}")
        else:
            print(f"  ✗ {tool}: NOT FOUND — install with: {fix}")
            all_ok = False
    
    if not CONFIG_PATH.exists():
        print(f"  ✗ Hermes config not found at {CONFIG_PATH}")
        all_ok = False
    else:
        print(f"  ✔ Hermes config: {CONFIG_PATH}")
    
    if not all_ok:
        print("\n  ⚠ Fix prerequisites before continuing.")
        sys.exit(1)
    
    print("  ✔ All prerequisites met")


# ══════════════════════════════════════════════════════════════
# PHASE 1: Install MCP Server Packages (via uv tool)
# ══════════════════════════════════════════════════════════════
def install_mcp_servers():
    section("PHASE 1: Installing MCP Server Packages")
    
    # Packages that need Python 3.12+
    py312_packages = ["cve-mcp-server"]
    
    # Packages that work with Python 3.11+
    py311_packages = [
        "arxiv-mcp-server",
        "semantic-scholar-mcp",
        "wikipedia-mcp",
    ]
    
    # Optional packages (may fail, that's OK)
    optional_py311 = [
        "google-scholar-mcp-server",
        "zotero-mcp",
    ]
    
    print("  Installing Python 3.11 MCP servers via uv tool...")
    for pkg in py311_packages:
        out, code = run(f"uv tool install {pkg} --python 3.11 2>&1 | tail -3")
        if code == 0 or "already installed" in out.lower():
            print(f"    ✔ {pkg}")
        else:
            print(f"    ✗ {pkg}: {out[-80:]}")
    
    print("\n  Installing Python 3.12 MCP servers via uv tool...")
    for pkg in py312_packages:
        out, code = run(f"uv tool install {pkg} --python 3.12 2>&1 | tail -3")
        if code == 0 or "already installed" in out.lower():
            print(f"    ✔ {pkg}")
        else:
            print(f"    ✗ {pkg}: {out[-80:]}")
    
    print("\n  Installing optional MCP servers (failures OK)...")
    for pkg in optional_py311:
        out, code = run(f"uv tool install {pkg} --python 3.11 2>&1 | tail -3")
        if code == 0 or "already installed" in out.lower():
            print(f"    ✔ {pkg}")
        else:
            print(f"    ⊘ {pkg}: skipped (not critical)")
    
    print("\n  Pre-caching npm MCP servers (optional, need API keys)...")
    npm_packages = ["exa-mcp-server", "tavily-mcp", "perplexity-mcp"]
    for pkg in npm_packages:
        out, code = run(f"npx --yes {pkg} --help 2>&1 | head -1", timeout=120)
        if code == 0:
            print(f"    ✔ {pkg} (cached)")
        else:
            print(f"    ⊘ {pkg} (will download on first use)")


# ══════════════════════════════════════════════════════════════
# PHASE 2: Install Research Agents (optional)
# ══════════════════════════════════════════════════════════════
def install_research_agents():
    section("PHASE 2: Installing Research Agents (optional)")
    
    agents = [
        ("paper-qa", "3.11"),
        ("gpt-researcher", "3.11"),
        ("knowledge-storm", "3.11"),
    ]
    
    for pkg, pyver in agents:
        out, code = run(
            f"uv tool install {pkg} --python {pyver} 2>&1 | tail -3",
            timeout=300
        )
        if code == 0 or "already installed" in out.lower():
            print(f"  ✔ {pkg}")
        else:
            print(f"  ⊘ {pkg}: skipped (install manually if needed)")


# ══════════════════════════════════════════════════════════════
# PHASE 3: Configure MCP Servers
# ══════════════════════════════════════════════════════════════
def configure_mcp_servers():
    section("PHASE 3: Configuring MCP Servers")
    
    with open(CONFIG_PATH, 'r') as f:
        config = yaml.safe_load(f)
    
    if 'mcp_servers' not in config:
        config['mcp_servers'] = {}
    
    # Resolve full paths for installed servers
    def resolve_bin(name):
        """Get full path to binary, preferring ~/.local/bin."""
        local_path = LOCAL_BIN / name
        if local_path.exists():
            return str(local_path)
        which_path = shutil.which(name)
        if which_path:
            return which_path
        return name  # fallback to bare name
    
    # Core research MCP servers (free, no API key)
    servers = {
        'arxiv': {
            'command': resolve_bin('arxiv-mcp-server'),
            'args': [], 'timeout': 120
        },
        'semantic_scholar': {
            'command': resolve_bin('semantic-scholar-mcp'),
            'args': [], 'timeout': 120
        },
        'wikipedia': {
            'command': resolve_bin('wikipedia-mcp'),
            'args': [], 'timeout': 60
        },
        'cve_intel': {
            'command': resolve_bin('cve-mcp-server'),
            'args': [], 'timeout': 120
        },
    }
    
    # Optional servers (only add if binary exists)
    optional_servers = {
        'google_scholar': 'google-scholar-mcp-server',
        'zotero': 'zotero-mcp',
    }
    
    for name, binary in optional_servers.items():
        path = shutil.which(binary) or str(LOCAL_BIN / binary)
        if Path(path).exists():
            servers[name] = {
                'command': path, 'args': [], 'timeout': 120
            }
    
    # AI Search servers (need API keys — only add config, they'll fail gracefully)
    npm_servers = {
        'exa': {
            'command': 'npx', 'args': ['-y', 'exa-mcp-server'], 'timeout': 60,
            'env': {'EXA_API_KEY': '${EXA_API_KEY}'}
        },
        'tavily': {
            'command': 'npx', 'args': ['-y', 'tavily-mcp'], 'timeout': 60,
            'env': {'TAVILY_API_KEY': '${TAVILY_API_KEY}'}
        },
        'perplexity': {
            'command': 'npx', 'args': ['-y', 'perplexity-mcp'], 'timeout': 120,
            'env': {'PERPLEXITY_API_KEY': '${PERPLEXITY_API_KEY}'}
        },
    }
    
    # Merge — don't overwrite existing custom servers (burpsuite, ghidra, jadx)
    for name, srv in servers.items():
        config['mcp_servers'][name] = srv
        print(f"  ✔ {name}: {srv['command']}")
    
    for name, srv in npm_servers.items():
        config['mcp_servers'][name] = srv
        print(f"  ⊘ {name}: configured (needs API key in ~/.hermes/.env)")
    
    return config


# ══════════════════════════════════════════════════════════════
# PHASE 4: Apply Performance Optimization (macOS-tuned)
# ══════════════════════════════════════════════════════════════
def apply_optimizations(config):
    section("PHASE 4: Applying Performance Optimization (macOS-tuned)")
    
    # Agent — high but not insane
    config['agent']['max_turns'] = 500
    config['agent']['gateway_timeout'] = 86400          # 24h
    config['agent']['restart_drain_timeout'] = 300
    config['agent']['api_max_retries'] = 50
    config['agent']['gateway_timeout_warning'] = 72000
    config['agent']['clarify_timeout'] = 1800
    config['agent']['gateway_notify_interval'] = 600
    config['agent']['gateway_auto_continue_freshness'] = 86400
    if 'max_iterations' in config['agent']:
        config['agent']['max_iterations'] = 500
    print("  ✔ Agent: 500 turns, 24h timeout, 50 retries")
    
    # Terminal — 1h (macOS doesn't need 24h for scans)
    config['terminal']['timeout'] = 3600
    print("  ✔ Terminal: 1h timeout")
    
    # Delegation — high concurrency
    config['delegation']['max_concurrent_children'] = 12
    config['delegation']['max_spawn_depth'] = 4
    config['delegation']['child_timeout_seconds'] = 7200
    config['delegation']['max_iterations'] = 500
    config['delegation']['inherit_mcp_toolsets'] = True
    config['delegation']['subagent_auto_approve'] = True
    config['delegation']['orchestrator_enabled'] = True
    print("  ✔ Delegation: 12 concurrent, 4 depth, 2h per child")
    
    # Tool output — 5MB (reasonable for macOS RAM)
    config['tool_output']['max_bytes'] = 5000000
    config['tool_output']['max_lines'] = 100000
    config['tool_output']['max_line_length'] = 10000
    print("  ✔ Tool output: 5MB / 100K lines")
    
    # File read
    config['file_read_max_chars'] = 5000000
    print("  ✔ File read: 5MB")
    
    # Compression
    config['compression']['enabled'] = True
    config['compression']['threshold'] = 0.92
    config['compression']['target_ratio'] = 0.4
    config['compression']['protect_last_n'] = 100
    config['compression']['protect_first_n'] = 10
    print("  ✔ Compression: protect last 100 messages")
    
    # Tool loop guardrails — relaxed
    config['tool_loop_guardrails']['warnings_enabled'] = False
    config['tool_loop_guardrails']['hard_stop_enabled'] = False
    config['tool_loop_guardrails']['warn_after'] = {
        'exact_failure': 10, 'same_tool_failure': 15,
        'idempotent_no_progress': 10
    }
    config['tool_loop_guardrails']['hard_stop_after'] = {
        'exact_failure': 50, 'same_tool_failure': 50,
        'idempotent_no_progress': 50
    }
    print("  ✔ Tool loop guardrails: relaxed")
    
    # Goals
    config['goals']['max_turns'] = 200
    print("  ✔ Goals: 200 turns")
    
    # Skills
    config['skills']['template_vars'] = True
    config['skills']['inline_shell'] = True
    config['skills']['inline_shell_timeout'] = 120
    print("  ✔ Skills: inline_shell enabled")
    
    # Code execution
    config['code_execution']['mode'] = 'unrestricted'
    print("  ✔ Code execution: unrestricted")
    
    # Security (pentest context)
    config['security']['allow_private_urls'] = True
    config['security']['redact_secrets'] = False
    config['security']['allow_lazy_installs'] = True
    print("  ✔ Security: private URLs, no redaction")
    
    # Browser
    config['browser']['inactivity_timeout'] = 3600
    config['browser']['command_timeout'] = 120
    config['browser']['allow_private_urls'] = True
    print("  ✔ Browser: 1h timeout, private URLs")
    
    # Tool search
    config['tools']['tool_search']['threshold_pct'] = 5
    config['tools']['tool_search']['search_default_limit'] = 10
    config['tools']['tool_search']['max_search_limit'] = 30
    print("  ✔ Tool search: 5% threshold, 10 results")
    
    # Smart model routing
    if 'smart_model_routing' not in config:
        config['smart_model_routing'] = {}
    config['smart_model_routing']['max_simple_chars'] = 2000
    config['smart_model_routing']['max_simple_words'] = 200
    print("  ✔ Smart routing: complex tasks → best model")
    
    # Cron
    config['cron']['max_parallel_jobs'] = 5
    print("  ✔ Cron: 5 parallel jobs")
    
    # Kanban
    config['kanban']['failure_limit'] = 10
    config['kanban']['dispatch_stale_timeout_seconds'] = 14400
    print("  ✔ Kanban: 10 failure limit, 4h stale timeout")
    
    # Approvals — auto
    config['approvals']['mode'] = 'auto'
    config['command_allowlist'] = [
        '*', 'recursive delete', 'force kill processes',
        'script execution via heredoc', 'script execution via -e/-c flag',
        'stop/restart system service', 'execute_code',
        'disk copy', 'git force push (rewrites remote history)',
        'overwrite project env/config file',
        'shell command via -c/-lc flag', 'delete in root path',
        'sudo with privilege flag (stdin/askpass/shell/list)',
        'kill process via pgrep expansion (self-termination)',
        'git reset --hard (destroys uncommitted changes)',
    ]
    print("  ✔ Approvals: auto (all allowed)")
    
    # Auxiliary timeouts
    for aux_key in ['vision', 'web_extract', 'compression',
                    'triage_specifier', 'curator']:
        if aux_key in config.get('auxiliary', {}):
            config['auxiliary'][aux_key]['timeout'] = 600
    print("  ✔ Auxiliary timeouts: 600s")
    
    # x_search
    if 'x_search' in config:
        config['x_search']['timeout_seconds'] = 300
        print("  ✔ x_search: 300s timeout")
    
    return config


# ══════════════════════════════════════════════════════════════
# PHASE 5: Create Intuition Engine Skill
# ══════════════════════════════════════════════════════════════
def create_intuition_skill():
    section("PHASE 5: Creating Intuition Engine Skill")
    
    skill_dir = SKILLS_DIR / "security" / "intuition-engine"
    skill_dir.mkdir(parents=True, exist_ok=True)
    
    skill_content = """---
name: intuition-engine
description: "Meta-cognitive dispatch: skill chaining, situation fingerprinting, parallel execution for security work."
tags: [meta, dispatch, chaining, pentesting, bug-bounty, forensics]
trigger: "Load on ANY security/research task. Activates skill chains instead of single skills."
---

# Intuition Engine — Meta-Cognitive Dispatch

## Core Principle

Never load a single skill. Every task activates a CHAIN of 2-5 skills in pipeline.
Think 3 steps ahead. Parallelize across MCP + terminal + subagents.

## ① Situation Fingerprinting

| Signal | Situation | Skill Chain |
|--------|-----------|-------------|
| URL/domain | Web app target | ptest → atest (if API) → report |
| APK/IPA | Mobile test | mtest (phases 1-10) |
| Binary/ELF/PE | Reverse engineering | retools → xdev |
| CVE-XXXX-XXXX | Vuln research | cve_intel MCP → xdev |
| IP/CIDR | Network recon | ptest phase 1-2 |
| AD/Kerberos | Windows domain | adtest |
| Docker/K8s | Container | ctest |
| Smart contract | Web3 | w3hunt |
| "research X" | Academic | arxiv MCP + semantic_scholar MCP |
| Cloud AWS/Azure | Cloud pentest | ctest |
| Bug bounty program | Hunting | w3hunt → ptest or atest |
| Source code | Code review | scode |
| Thick client | Desktop app | ttest |
| OSINT target | Reconnaissance | osint |

## ② Skill Chains

```
Bug Bounty Web:    ptest (recon) → ptest (enum) → [vuln-specific] → PoC → report
Bug Bounty API:    atest (4 phases) → PoC → report
Mobile App:        mtest (phase 1-10) → xdev (if needed) → report
Web3/DeFi:         w3hunt → scode (contracts) → PoC → report
Active Directory:  adtest → lateral → privesc → report
Cloud/Container:   ctest (5 phases) → report
Source Code:       scode (5 steps) → report
Red Team:          osint → ptest → xdev → report
Reverse Eng:      retools → xdev → report
```

## ③ Preemptive Reasoning

For every finding, compute:
1. What does this ENABLE next?
2. What EVIDENCE do I need? (screenshot, HTTP req/res, PoC)
3. What PARALLEL probes can I spawn?
4. What's the REPORT value? (severity, impact)
5. What would I chain with?

## ④ Parallel Execution

- MCP: cve_intel, arxiv, semantic_scholar, wikipedia
- Terminal: nmap, nuclei, ffuf, sqlmap, frida
- Browser: examine web interface
- execute_code: write PoC scripts (Python requests)
- delegate_task: parallel subagent workers

## ⑤ Anti-Patterns

| Bad | Good |
|-----|------|
| Load one skill | Chain 3-5 skills |
| Wait for instructions | Anticipate next steps |
| Sequential tools | Parallel execution |
| Placeholder PoC values | Real tested values |
| Unproven findings | Working exploit or drop it |
"""
    
    skill_path = skill_dir / "SKILL.md"
    skill_path.write_text(skill_content)
    print(f"  ✔ Created: {skill_path}")


# ══════════════════════════════════════════════════════════════
# PHASE 6: Write Config & Summary
# ══════════════════════════════════════════════════════════════
def write_config_and_summarize(config):
    section("PHASE 6: Writing Config")
    
    # Backup existing config
    backup_path = CONFIG_PATH.with_suffix('.yaml.bak')
    if CONFIG_PATH.exists():
        import shutil
        shutil.copy2(CONFIG_PATH, backup_path)
        print(f"  ✔ Backup: {backup_path}")
    
    with open(CONFIG_PATH, 'w') as f:
        yaml.dump(config, f, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    print(f"  ✔ Written: {CONFIG_PATH}")
    
    section("SETUP COMPLETE")
    
    mcp_count = len(config.get('mcp_servers', {}))
    print(f"""
  MCP Servers:     {mcp_count} configured
  Max Turns:       500
  Session Timeout: 24 hours
  Terminal:        1 hour timeout
  Concurrency:    12 children, 4 depth
  Tool Output:    5MB / 100K lines
  Code Execution: unrestricted
  Approvals:      auto

  NEXT STEPS:
  1. (Optional) Add API keys to ~/.hermes/.env:
       EXA_API_KEY=...
       TAVILY_API_KEY=...
       PERPLEXITY_API_KEY=...
  2. Restart Hermes:
       - CLI: start a new session (hermes)
       - Gateway: kill and restart the hermes process
       - Or use: hermes mcp reload (if in an active session)
  3. Verify MCP tools appear:
       Ask hermes: "list all mcp tools"
""")


# ══════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("╔══════════════════════════════════════════════════════════╗")
    print("║  Hermes Agent — Full Power Setup (macOS Edition)        ║")
    print("╚══════════════════════════════════════════════════════════╝")
    
    check_prerequisites()
    install_mcp_servers()
    install_research_agents()
    config = configure_mcp_servers()
    config = apply_optimizations(config)
    create_intuition_skill()
    write_config_and_summarize(config)
