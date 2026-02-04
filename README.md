# neolobe

An AI-powered local proxy that filters unproductive web content before it reaches your browser.

## What is this?

neolobe is a local MITM (Man-in-the-Middle) proxy that intercepts your web traffic, evaluates whether content is productive using Claude, and blocks anything that doesn't pass the filter. It's designed to be difficult to bypass—you can override blocks, but you'll have to make a convincing argument to the LLM.

Think of it as a digital prefrontal cortex. Your biological one evolved for a world of scarcity, not infinite algorithmically-optimized slop. neolobe is the prosthetic willpower the modern attention economy demands.

## How it works

```
Browser → neolobe proxy → Router → Allow/Block decision → Internet
                            ↓
                     ┌──────┴──────┐
                     │ 1. Allowlist │ → Allow
                     │ 2. Blocklist │ → Block (no appeal)
                     │ 3. Cache     │ → Return cached decision
                     │ 4. LLM       │ → Claude evaluates content
                     └─────────────┘
```

**Default behavior is DENY** — everything must be explicitly allowed or approved by the LLM. The first time you visit any site not on your allowlist, it will be evaluated by Claude. Once approved, the decision is cached.

## Features

- **Smart content filtering**: Uses Claude (Haiku) to evaluate if content is productive
- **Time-aware decisions**: Different rules for work hours vs. evenings vs. weekends
- **Site-specific extraction**: Rich metadata for YouTube, Twitter/X, Reddit, Spotify
- **Override challenges**: Blocked something you need? Argue your case to the LLM
- **Path-level rules**: Allow `facebook.com/marketplace` while blocking `facebook.com/`
- **Simple file-based storage**: Human-readable YAML config, easy to backup

## Installation

### Prerequisites

- Python 3.10+
- pipx
- Claude API key

### Setup

```bash
# 1. Install pipx if you don't have it
brew install pipx  # macOS
pipx ensurepath
source ~/.zshrc    # Or restart your terminal

# 2. Clone and install neolobe
git clone https://github.com/ryandorrington/neolobe.git
cd neolobe
pipx install .

# 3. Set your API key
export ANTHROPIC_API_KEY="sk-ant-..."

# 4. Generate the CA certificate (run mitmproxy once)
mitmproxy --mode regular@8080
# Press 'q' to quit after it starts

# 5. Install the CA certificate
./scripts/install-cert.sh

# 6. Start neolobe
neolobe start
```

### Browser Configuration

**Option A: System-wide proxy (macOS)**
```bash
./scripts/set-proxy.sh enable
```

**Option B: Launch browser with proxy flag**

**Important**: The browser must be fully quit first (Cmd+Q). If the browser is already running, the `--proxy-server` flag is ignored and traffic won't go through the proxy.

```bash
# Brave
/Applications/Brave\ Browser.app/Contents/MacOS/Brave\ Browser \
  --proxy-server="http://127.0.0.1:8080"

# Chrome
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --proxy-server="http://127.0.0.1:8080"
```

**Option C: Browser extension**

Use a proxy extension like "Proxy SwitchyOmega" to route traffic through `127.0.0.1:8080`.

## CLI Usage

### Allowlist Management

```bash
# Add to allowlist
neolobe allow add --domain github.com
neolobe allow add --path "facebook.com/marketplace"
neolobe allow add --youtube-channel "@AndrejKarpathy"
neolobe allow add --twitter-user "karpathy"

# View and remove
neolobe allow list
neolobe allow remove github.com
```

### Blocklist Management

```bash
# Add to blocklist (no appeal possible)
neolobe block add --domain tiktok.com
neolobe block add --path "facebook.com/watch"

# View and remove
neolobe block list
neolobe block remove tiktok.com
```

### Cache Management

```bash
neolobe cache list              # Show recent LLM decisions
neolobe cache search "youtube"  # Search cached decisions
neolobe cache clear             # Clear all cached decisions
neolobe cache clear --url <key> # Clear specific entry
```

### Override Requests

When content is blocked, you can argue your case:

```bash
neolobe override "https://youtube.com/watch?v=..."
# Then type your argument (min 50 chars) explaining why you need access
```

Or use the web interface — blocked pages have a "Request Override" button.

### Override History

```bash
neolobe overrides list   # See recent override attempts
neolobe overrides stats  # Success rate, most overridden URLs
```

### Service Control

```bash
neolobe start   # Start the proxy
neolobe stop    # Stop the proxy
neolobe status  # Check if running
neolobe config  # Show current configuration
```

## Configuration

Configuration is stored in `~/.neolobe/config.yaml`:

```yaml
allowlist:
  domains:
    - github.com
    - stackoverflow.com
    - arxiv.org
    # Infrastructure/CDN domains (included by default)
    - googlevideo.com    # YouTube video streams
    - ytimg.com          # YouTube thumbnails
    - gstatic.com        # Google static assets
    - googleapis.com     # Google APIs
    - google.com         # Google services
    - googleusercontent.com
  paths:
    - facebook.com/marketplace
  youtube_channels:
    - "@AndrejKarpathy"
  twitter_users:
    - "karpathy"

blocklist:
  domains:
    - instagram.com
    - tiktok.com
    - netflix.com
  paths:
    - facebook.com/
    - facebook.com/watch

schedule:
  timezone: "Australia/Brisbane"
  context: |
    Work hours are 9am-6pm Monday through Friday.
    During work hours, only work-related content is allowed.
    After 6pm, educational content is fine.
    Entertainment should be blocked after 8pm.

profile:
  role: "software/ML engineer"
```

**`profile.role`** tells the LLM what you do, so it can make better decisions about professional tools. For example, a software engineer accessing `platform.claude.com` is productive; the same URL might not be for other roles.

**`schedule.context`** is natural language that Claude uses to make time-aware decisions. For example:
- Peter Attia's health podcast at 6pm (educational, after work) → allowed
- Comedy podcast at 9pm (entertainment, should be blocked per schedule) → blocked

## Data Storage

```
~/.neolobe/
├── config.yaml      # Your allowlist, blocklist, schedule (edit this!)
├── cache.json       # LLM decisions (auto-managed)
└── overrides.jsonl  # Override attempt log (append-only)
```

## Performance

| Scenario | Latency |
|----------|---------|
| Allowlisted domain | <10ms |
| Blocklisted domain | <10ms |
| Cached decision | <10ms |
| New site → LLM call | 500-1500ms |

The LLM latency is noticeable on first visit to new sites. After that, decisions are cached.

## Native Apps vs Web

**Important**: This proxy only works for browser traffic.

Native desktop apps (Spotify, Discord, etc.) use certificate pinning and won't work through the proxy. Use web versions instead:

| Instead of... | Use... |
|---------------|--------|
| Spotify app | open.spotify.com |
| Discord app | discord.com |
| Twitter/X app | x.com |

## Security Notes

1. **CA Certificate**: The mitmproxy CA cert (`~/.mitmproxy/`) can decrypt your HTTPS traffic. Keep it secure.

2. **API Key**: Store `ANTHROPIC_API_KEY` securely. Consider using a secrets manager.

3. **Local Only**: The proxy binds to localhost only—it can't intercept traffic from other devices.

4. **Bypassing**: To bypass the filter, you'd need to disable the proxy, stop mitmproxy, or use a different browser. This friction is the point.

## Troubleshooting

**Certificate errors in browser**
- Make sure you ran `./scripts/install-cert.sh`
- Restart your browser after installing the cert
- For Firefox, you may need to import the cert manually in Settings → Privacy & Security → Certificates

**Proxy not intercepting traffic**
- Check that mitmproxy is running: `neolobe status`
- Verify proxy settings: `./scripts/set-proxy.sh status`
- Make sure browser is configured to use `127.0.0.1:8080`
- If using `--proxy-server`, make sure the browser was fully quit (Cmd+Q) before relaunching

**Can't download browser extensions**
- mitmproxy's SSL interception breaks Chrome/Brave extension downloads (certificate pinning)
- Stop neolobe (`Ctrl+C`), download the extension, then restart `neolobe start`

**LLM classification errors**
- Verify your API key: `echo $ANTHROPIC_API_KEY`
- Check you have API credits available

## License

MIT
