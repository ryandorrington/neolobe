"""Block page generation for neolobe."""

import html
from pathlib import Path
from urllib.parse import quote

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"


def _load_template(name: str) -> str:
    """Load a template file."""
    template_path = TEMPLATES_DIR / name
    if template_path.exists():
        return template_path.read_text()
    # Return inline fallback if template not found
    return _get_fallback_template(name)


def _get_fallback_template(name: str) -> str:
    """Get fallback inline template."""
    if name == "block.html":
        return BLOCK_TEMPLATE
    elif name == "override_form.html":
        return OVERRIDE_FORM_TEMPLATE
    elif name == "override_granted.html":
        return OVERRIDE_GRANTED_TEMPLATE
    elif name == "override_denied.html":
        return OVERRIDE_DENIED_TEMPLATE
    return "<html><body>Template not found</body></html>"


BLOCK_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Content Blocked - neolobe</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #e0e0e0;
        }
        .container {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 16px;
            padding: 48px;
            max-width: 600px;
            width: 90%;
            text-align: center;
            backdrop-filter: blur(10px);
        }
        .icon {
            font-size: 64px;
            margin-bottom: 24px;
        }
        h1 {
            font-size: 28px;
            margin-bottom: 16px;
            color: #ff6b6b;
        }
        .url {
            background: rgba(0, 0, 0, 0.3);
            padding: 12px 16px;
            border-radius: 8px;
            font-family: monospace;
            font-size: 14px;
            margin: 16px 0;
            word-break: break-all;
            color: #a0a0a0;
        }
        .reason {
            font-size: 16px;
            color: #b0b0b0;
            margin-bottom: 32px;
            line-height: 1.6;
        }
        .divider {
            height: 1px;
            background: rgba(255, 255, 255, 0.1);
            margin: 32px 0;
        }
        .appeal-section {
            text-align: left;
        }
        .appeal-section h2 {
            font-size: 18px;
            margin-bottom: 12px;
            color: #e0e0e0;
        }
        .appeal-section p {
            font-size: 14px;
            color: #808080;
            margin-bottom: 16px;
            line-height: 1.5;
        }
        .btn {
            display: inline-block;
            padding: 12px 24px;
            border-radius: 8px;
            text-decoration: none;
            font-weight: 500;
            transition: all 0.2s;
            cursor: pointer;
        }
        .btn-primary {
            background: #4a5568;
            color: white;
            border: none;
        }
        .btn-primary:hover {
            background: #5a6578;
        }
        .no-appeal {
            color: #666;
            font-size: 14px;
            font-style: italic;
        }
        .quote {
            font-style: italic;
            color: #606060;
            font-size: 14px;
            margin-top: 32px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="icon">🚫</div>
        <h1>Content Blocked</h1>
        <div class="url">{{URL}}</div>
        <p class="reason">{{REASON}}</p>

        <div class="divider"></div>

        <div class="appeal-section">
            {{APPEAL_SECTION}}
        </div>

        <p class="quote">"The greatest weapon against stress is our ability to choose one thought over another." — William James</p>
    </div>
</body>
</html>"""


APPEAL_ALLOWED = """<h2>Think you should be able to access this?</h2>
<p>You'll need to convince me. Write a compelling argument explaining why this content is actually productive for you right now.</p>
<a href="http://neolobe.local/override?url={{ENCODED_URL}}" class="btn btn-primary">Request Override</a>
<p style="margin-top: 12px; font-size: 12px; color: #666;">Your argument will be judged. Make it good.</p>"""


APPEAL_DENIED = """<p class="no-appeal">This content is explicitly blocked and cannot be appealed. If you need access, edit your blocklist configuration.</p>"""


OVERRIDE_FORM_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Override Request - neolobe</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #e0e0e0;
        }
        .container {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 16px;
            padding: 48px;
            max-width: 600px;
            width: 90%;
            backdrop-filter: blur(10px);
        }
        h1 {
            font-size: 24px;
            margin-bottom: 8px;
        }
        .subtitle {
            color: #808080;
            margin-bottom: 24px;
        }
        .url {
            background: rgba(0, 0, 0, 0.3);
            padding: 12px 16px;
            border-radius: 8px;
            font-family: monospace;
            font-size: 14px;
            margin-bottom: 24px;
            word-break: break-all;
            color: #a0a0a0;
        }
        .original-reason {
            background: rgba(255, 107, 107, 0.1);
            border-left: 3px solid #ff6b6b;
            padding: 12px 16px;
            margin-bottom: 24px;
            font-size: 14px;
        }
        .original-reason strong {
            color: #ff6b6b;
        }
        label {
            display: block;
            font-weight: 500;
            margin-bottom: 8px;
        }
        textarea {
            width: 100%;
            min-height: 150px;
            padding: 16px;
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 8px;
            background: rgba(0, 0, 0, 0.3);
            color: #e0e0e0;
            font-family: inherit;
            font-size: 14px;
            resize: vertical;
            margin-bottom: 8px;
        }
        textarea:focus {
            outline: none;
            border-color: rgba(255, 255, 255, 0.3);
        }
        .char-count {
            font-size: 12px;
            color: #666;
            margin-bottom: 24px;
        }
        .char-count.warning {
            color: #ff6b6b;
        }
        .btn {
            padding: 12px 24px;
            border-radius: 8px;
            font-weight: 500;
            cursor: pointer;
            border: none;
            font-size: 14px;
        }
        .btn-primary {
            background: #4a5568;
            color: white;
        }
        .btn-primary:hover {
            background: #5a6578;
        }
        .btn-primary:disabled {
            background: #333;
            cursor: not-allowed;
        }
        .btn-secondary {
            background: transparent;
            color: #808080;
            margin-left: 12px;
        }
        .btn-secondary:hover {
            color: #a0a0a0;
        }
        .tips {
            margin-top: 24px;
            padding-top: 24px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            font-size: 13px;
            color: #666;
        }
        .tips h3 {
            font-size: 14px;
            color: #808080;
            margin-bottom: 8px;
        }
        .tips ul {
            margin-left: 20px;
        }
        .tips li {
            margin-bottom: 4px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Request Override</h1>
        <p class="subtitle">Make your case for why you need access to this content.</p>

        <div class="url">{{URL}}</div>

        <div class="original-reason">
            <strong>Blocked because:</strong> {{REASON}}
        </div>

        <form method="POST" action="http://neolobe.local/override/submit">
            <input type="hidden" name="url" value="{{URL}}">
            <input type="hidden" name="reason" value="{{REASON}}">

            <label for="argument">Your argument (minimum 50 characters):</label>
            <textarea
                id="argument"
                name="argument"
                placeholder="Explain why accessing this content is productive and necessary right now..."
                minlength="50"
                required
            ></textarea>
            <p class="char-count"><span id="count">0</span>/50 minimum</p>

            <button type="submit" class="btn btn-primary" id="submit-btn" disabled>Submit Argument</button>
            <button type="button" class="btn btn-secondary" onclick="history.back()">Never mind</button>
        </form>

        <div class="tips">
            <h3>Tips for a successful appeal:</h3>
            <ul>
                <li>Be specific about why you need this content</li>
                <li>Explain how it relates to your work or learning</li>
                <li>Vague arguments like "I just need it" won't work</li>
            </ul>
        </div>
    </div>

    <script>
        const textarea = document.getElementById('argument');
        const count = document.getElementById('count');
        const btn = document.getElementById('submit-btn');

        textarea.addEventListener('input', function() {
            const len = this.value.length;
            count.textContent = len;
            count.parentElement.classList.toggle('warning', len < 50);
            btn.disabled = len < 50;
        });
    </script>
</body>
</html>"""


OVERRIDE_GRANTED_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Override Granted - neolobe</title>
    <meta http-equiv="refresh" content="3;url={{URL}}">
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #e0e0e0;
        }
        .container {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 16px;
            padding: 48px;
            max-width: 500px;
            width: 90%;
            text-align: center;
            backdrop-filter: blur(10px);
        }
        .icon {
            font-size: 64px;
            margin-bottom: 24px;
        }
        h1 {
            font-size: 24px;
            margin-bottom: 16px;
            color: #4ade80;
        }
        .reason {
            font-size: 14px;
            color: #808080;
            margin-bottom: 24px;
            line-height: 1.6;
        }
        .redirect {
            font-size: 14px;
            color: #606060;
        }
        a {
            color: #60a5fa;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="icon">✓</div>
        <h1>Override Granted</h1>
        <p class="reason">{{GRANT_REASON}}</p>
        <p class="redirect">Redirecting in 3 seconds... <a href="{{URL}}">Click here</a> if not redirected.</p>
    </div>
</body>
</html>"""


OVERRIDE_DENIED_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Override Denied - neolobe</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #e0e0e0;
        }
        .container {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 16px;
            padding: 48px;
            max-width: 500px;
            width: 90%;
            text-align: center;
            backdrop-filter: blur(10px);
        }
        .icon {
            font-size: 64px;
            margin-bottom: 24px;
        }
        h1 {
            font-size: 24px;
            margin-bottom: 16px;
            color: #ff6b6b;
        }
        .reason {
            font-size: 14px;
            color: #808080;
            margin-bottom: 24px;
            line-height: 1.6;
            background: rgba(255, 107, 107, 0.1);
            padding: 16px;
            border-radius: 8px;
        }
        .btn {
            display: inline-block;
            padding: 12px 24px;
            border-radius: 8px;
            text-decoration: none;
            font-weight: 500;
            margin: 8px;
        }
        .btn-primary {
            background: #4a5568;
            color: white;
        }
        .btn-secondary {
            background: transparent;
            color: #808080;
            border: 1px solid rgba(255, 255, 255, 0.1);
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="icon">✗</div>
        <h1>Override Denied</h1>
        <p class="reason">{{DENY_REASON}}</p>
        <a href="http://neolobe.local/override?url={{ENCODED_URL}}" class="btn btn-primary">Try Again</a>
        <a href="javascript:history.go(-2)" class="btn btn-secondary">Go Back</a>
    </div>
</body>
</html>"""


def generate_block_page(url: str, reason: str, appealable: bool = True) -> str:
    """Generate a block page HTML."""
    template = _load_template("block.html")

    encoded_url = quote(url, safe="")

    if appealable:
        appeal_section = APPEAL_ALLOWED.replace("{{ENCODED_URL}}", encoded_url)
    else:
        appeal_section = APPEAL_DENIED

    page = template.replace("{{URL}}", html.escape(url))
    page = page.replace("{{REASON}}", html.escape(reason))
    page = page.replace("{{APPEAL_SECTION}}", appeal_section)

    return page


def generate_override_form(url: str, reason: str) -> str:
    """Generate the override request form HTML."""
    template = _load_template("override_form.html")

    page = template.replace("{{URL}}", html.escape(url))
    page = page.replace("{{REASON}}", html.escape(reason))

    return page


def generate_override_granted(url: str, grant_reason: str) -> str:
    """Generate the override granted page HTML."""
    template = _load_template("override_granted.html")

    page = template.replace("{{URL}}", html.escape(url))
    page = page.replace("{{GRANT_REASON}}", html.escape(grant_reason))

    return page


def generate_override_denied(url: str, deny_reason: str) -> str:
    """Generate the override denied page HTML."""
    template = _load_template("override_denied.html")

    encoded_url = quote(url, safe="")

    page = template.replace("{{ENCODED_URL}}", encoded_url)
    page = page.replace("{{DENY_REASON}}", html.escape(deny_reason))

    return page
