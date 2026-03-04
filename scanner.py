#!/usr/bin/env python3
"""
Reddit Pain Scanner
Scans subreddits for creator pain signals and generates an HTML report.
"""

import json
import time
import sys
import os
import argparse
from datetime import datetime, timezone
from pathlib import Path

try:
    import praw
except ImportError:
    print("Installing praw...")
    os.system(f"{sys.executable} -m pip install praw --quiet")
    import praw

# ─────────────────────────────────────────────
# CONFIGURATION — edit before first run
# ─────────────────────────────────────────────

DEFAULT_CONFIG = {
    "reddit": {
        "client_id":     "YOUR_CLIENT_ID",
        "client_secret": "YOUR_CLIENT_SECRET",
        "user_agent":    "PainScanner/1.0 by YOUR_USERNAME"
    },
    "subreddits": [
        "NewTubers",
        "PartneredYoutube",
        "juststart",
        "YouTubeCreators",
        "ContentCreators"
    ],
    "pain_keywords": [
        "i don't know how much",
        "i cant track",
        "can't track",
        "spreadsheet",
        "so confusing",
        "wish there was",
        "how do you manage",
        "income is unpredictable",
        "unpredictable income",
        "sponsor deal",
        "sponsorship",
        "tax",
        "invoice",
        "i never know",
        "no idea how much",
        "impossible to track",
        "nightmare",
        "drives me crazy",
        "so frustrating",
        "hate dealing with",
        "media kit",
        "cash flow",
        "cashflow",
        "adsense delay",
        "payment delay",
        "revenue dashboard",
        "income breakdown",
        "multiple income streams",
        "wish i had",
        "does anyone know a tool",
        "any tool for",
        "is there an app"
    ],
    "scan": {
        "posts_per_subreddit": 100,
        "scan_comments": True,
        "max_comments_per_post": 20,
        "min_score_to_include": 1
    }
}

# Intensity boosters — words that signal strong emotion
INTENSITY_WORDS = [
    "hate", "nightmare", "impossible", "frustrating", "annoying",
    "drives me crazy", "so hard", "terrible", "awful", "pain",
    "struggle", "wish", "please", "help", "lost", "confused",
    "overwhelming", "stress", "anxiety", "fear"
]

# ─────────────────────────────────────────────
# SCANNER CORE
# ─────────────────────────────────────────────

def load_config(config_path: str) -> dict:
    if Path(config_path).exists():
        with open(config_path) as f:
            return json.load(f)
    # First run — write default config and exit
    with open(config_path, "w") as f:
        json.dump(DEFAULT_CONFIG, f, indent=2)
    print(f"\n✅ Config file created: {config_path}")
    print("👉 Edit it with your Reddit API credentials, then run again.\n")
    print("How to get credentials:")
    print("  1. Go to https://www.reddit.com/prefs/apps")
    print("  2. Click 'create another app' → choose 'script'")
    print("  3. Fill in name and redirect URI: http://localhost:8080")
    print("  4. Copy client_id (under app name) and client_secret\n")
    sys.exit(0)


def score_text(text: str, keywords: list) -> tuple[int, list]:
    """Returns (score, matched_keywords)"""
    text_lower = text.lower()
    matched = []
    score = 0

    for kw in keywords:
        if kw.lower() in text_lower:
            matched.append(kw)
            score += 2

    # Bonus for emotional intensity
    for word in INTENSITY_WORDS:
        if word in text_lower:
            score += 1

    return score, matched


def scan_subreddit(reddit, subreddit_name: str, config: dict) -> list:
    hits = []
    scan_cfg = config["scan"]
    keywords = config["pain_keywords"]

    print(f"  Scanning r/{subreddit_name}...", end="", flush=True)

    try:
        sub = reddit.subreddit(subreddit_name)

        # Scan hot + new posts for freshness
        posts_seen = 0
        for post in sub.hot(limit=scan_cfg["posts_per_subreddit"] // 2):
            score, matched = score_text(post.title + " " + (post.selftext or ""), keywords)
            if score > 0:
                hits.append({
                    "type": "post",
                    "subreddit": subreddit_name,
                    "title": post.title,
                    "text": post.selftext[:500] if post.selftext else "",
                    "url": f"https://reddit.com{post.permalink}",
                    "score": post.score,
                    "pain_score": score,
                    "matched_keywords": matched,
                    "author": str(post.author) if post.author else "[deleted]",
                    "created_utc": post.created_utc,
                    "num_comments": post.num_comments,
                    "source": "hot"
                })

            # Scan comments in this post
            if scan_cfg["scan_comments"] and post.num_comments > 0:
                try:
                    post.comments.replace_more(limit=0)
                    for comment in list(post.comments)[:scan_cfg["max_comments_per_post"]]:
                        if not hasattr(comment, 'body'):
                            continue
                        c_score, c_matched = score_text(comment.body, keywords)
                        if c_score > 0 and comment.score >= scan_cfg["min_score_to_include"]:
                            hits.append({
                                "type": "comment",
                                "subreddit": subreddit_name,
                                "title": f"Comment in: {post.title}",
                                "text": comment.body[:500],
                                "url": f"https://reddit.com{comment.permalink}",
                                "score": comment.score,
                                "pain_score": c_score,
                                "matched_keywords": c_matched,
                                "author": str(comment.author) if comment.author else "[deleted]",
                                "created_utc": comment.created_utc,
                                "num_comments": 0,
                                "source": "comment"
                            })
                except Exception:
                    pass

            posts_seen += 1
            if posts_seen % 10 == 0:
                print(".", end="", flush=True)
            time.sleep(0.5)  # Rate limiting

        # Also scan newest posts
        for post in sub.new(limit=scan_cfg["posts_per_subreddit"] // 2):
            score, matched = score_text(post.title + " " + (post.selftext or ""), keywords)
            if score > 0:
                hits.append({
                    "type": "post",
                    "subreddit": subreddit_name,
                    "title": post.title,
                    "text": post.selftext[:500] if post.selftext else "",
                    "url": f"https://reddit.com{post.permalink}",
                    "score": post.score,
                    "pain_score": score,
                    "matched_keywords": matched,
                    "author": str(post.author) if post.author else "[deleted]",
                    "created_utc": post.created_utc,
                    "num_comments": post.num_comments,
                    "source": "new"
                })
            time.sleep(0.3)

    except Exception as e:
        print(f" ERROR: {e}")
        return hits

    print(f" ✓ {len(hits)} hits")
    return hits


# ─────────────────────────────────────────────
# HTML REPORT GENERATOR
# ─────────────────────────────────────────────

def generate_html_report(hits: list, config: dict, output_path: str):
    # Deduplicate by URL
    seen_urls = set()
    unique_hits = []
    for h in hits:
        if h["url"] not in seen_urls:
            seen_urls.add(h["url"])
            unique_hits.append(h)

    # Sort by pain_score desc, then reddit score
    unique_hits.sort(key=lambda x: (x["pain_score"], x["score"]), reverse=True)

    # Keyword frequency analysis
    kw_freq = {}
    for h in unique_hits:
        for kw in h["matched_keywords"]:
            kw_freq[kw] = kw_freq.get(kw, 0) + 1
    top_keywords = sorted(kw_freq.items(), key=lambda x: x[1], reverse=True)[:15]

    # Subreddit breakdown
    sub_counts = {}
    for h in unique_hits:
        sub_counts[h["subreddit"]] = sub_counts.get(h["subreddit"], 0) + 1

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    total = len(unique_hits)
    high_signal = len([h for h in unique_hits if h["pain_score"] >= 6])

    def highlight_keywords(text, keywords):
        import html as htmlmod
        safe = htmlmod.escape(text)
        for kw in sorted(keywords, key=len, reverse=True):
            import re
            safe = re.sub(
                re.escape(kw),
                f'<mark>{kw}</mark>',
                safe,
                flags=re.IGNORECASE
            )
        return safe

    def time_ago(ts):
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        delta = datetime.now(tz=timezone.utc) - dt
        d = delta.days
        if d == 0:
            h = delta.seconds // 3600
            return f"{h}h ago" if h > 0 else "just now"
        elif d < 30:
            return f"{d}d ago"
        elif d < 365:
            return f"{d//30}mo ago"
        return f"{d//365}y ago"

    # Build hits HTML
    hits_html = ""
    for i, h in enumerate(unique_hits[:200]):  # max 200 in report
        intensity = "high" if h["pain_score"] >= 6 else "medium" if h["pain_score"] >= 3 else "low"
        kw_badges = "".join(f'<span class="kw-badge">{kw}</span>' for kw in h["matched_keywords"])
        type_icon = "💬" if h["type"] == "comment" else "📝"
        highlighted_text = highlight_keywords(h["text"][:300], h["matched_keywords"]) if h["text"] else "<em>No text</em>"
        highlighted_title = highlight_keywords(h["title"], h["matched_keywords"])

        hits_html += f"""
        <div class="hit {intensity}" data-subreddit="{h['subreddit']}" data-score="{h['pain_score']}">
            <div class="hit-header">
                <span class="hit-type">{type_icon} r/{h['subreddit']}</span>
                <span class="hit-meta">{time_ago(h['created_utc'])} · ↑{h['score']} · Pain score: <strong>{h['pain_score']}</strong></span>
                <span class="intensity-badge {intensity}">{intensity.upper()}</span>
            </div>
            <div class="hit-title"><a href="{h['url']}" target="_blank">{highlighted_title}</a></div>
            <div class="hit-text">{highlighted_text}{'...' if len(h['text']) > 300 else ''}</div>
            <div class="hit-footer">
                {kw_badges}
                <a href="{h['url']}" target="_blank" class="view-link">View on Reddit →</a>
            </div>
        </div>
        """

    # Keyword chart data
    kw_labels = json.dumps([k for k, v in top_keywords])
    kw_values = json.dumps([v for k, v in top_keywords])

    # Subreddit chart data
    sub_labels = json.dumps(list(sub_counts.keys()))
    sub_values = json.dumps(list(sub_counts.values()))

    scanned_subs = ", ".join(f"r/{s}" for s in config["subreddits"])

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Pain Scanner Report · {now}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
  :root {{
    --bg: #0a0a0f;
    --surface: #13131a;
    --surface2: #1c1c27;
    --border: #2a2a3d;
    --accent: #ff4d6d;
    --accent2: #7b61ff;
    --accent3: #00d4aa;
    --text: #e8e8f0;
    --text-muted: #6b6b8a;
    --high: #ff4d6d;
    --medium: #ffb347;
    --low: #4a9eff;
    --font-display: 'Syne', sans-serif;
    --font-mono: 'JetBrains Mono', monospace;
  }}

  * {{ margin: 0; padding: 0; box-sizing: border-box; }}

  body {{
    background: var(--bg);
    color: var(--text);
    font-family: var(--font-display);
    min-height: 100vh;
  }}

  /* Header */
  .header {{
    padding: 3rem 2rem 2rem;
    border-bottom: 1px solid var(--border);
    background: linear-gradient(135deg, #0a0a0f 0%, #12101e 100%);
    position: relative;
    overflow: hidden;
  }}
  .header::before {{
    content: 'PAIN SCANNER';
    position: absolute;
    right: -1rem;
    top: 50%;
    transform: translateY(-50%);
    font-size: 8rem;
    font-weight: 800;
    color: rgba(255,77,109,0.04);
    letter-spacing: -0.05em;
    pointer-events: none;
    white-space: nowrap;
  }}
  .header-inner {{ max-width: 1200px; margin: 0 auto; }}
  .header-label {{
    font-family: var(--font-mono);
    font-size: 0.7rem;
    color: var(--accent);
    letter-spacing: 0.2em;
    text-transform: uppercase;
    margin-bottom: 0.75rem;
  }}
  h1 {{
    font-size: clamp(2rem, 5vw, 3.5rem);
    font-weight: 800;
    line-height: 1;
    letter-spacing: -0.03em;
    margin-bottom: 0.5rem;
  }}
  h1 span {{ color: var(--accent); }}
  .header-sub {{
    color: var(--text-muted);
    font-size: 0.9rem;
    font-family: var(--font-mono);
    margin-top: 0.75rem;
  }}

  /* Stats bar */
  .stats-bar {{
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 1.25rem 2rem;
  }}
  .stats-inner {{
    max-width: 1200px;
    margin: 0 auto;
    display: flex;
    gap: 2rem;
    flex-wrap: wrap;
    align-items: center;
  }}
  .stat {{
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
  }}
  .stat-value {{
    font-size: 1.8rem;
    font-weight: 800;
    line-height: 1;
    letter-spacing: -0.04em;
  }}
  .stat-label {{
    font-family: var(--font-mono);
    font-size: 0.65rem;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.1em;
  }}
  .stat-value.accent {{ color: var(--accent); }}
  .stat-value.accent2 {{ color: var(--accent2); }}
  .stat-value.accent3 {{ color: var(--accent3); }}
  .stat-divider {{ width: 1px; height: 2.5rem; background: var(--border); }}

  /* Layout */
  .main {{ max-width: 1200px; margin: 0 auto; padding: 2rem; }}

  /* Charts section */
  .charts-grid {{
    display: grid;
    grid-template-columns: 2fr 1fr;
    gap: 1.5rem;
    margin-bottom: 2rem;
  }}
  .chart-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1.5rem;
  }}
  .chart-card h3 {{
    font-size: 0.7rem;
    font-family: var(--font-mono);
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.15em;
    margin-bottom: 1.25rem;
  }}
  .chart-container {{ height: 200px; }}

  /* Filters */
  .filters {{
    display: flex;
    gap: 0.75rem;
    margin-bottom: 1.5rem;
    flex-wrap: wrap;
    align-items: center;
  }}
  .filter-label {{
    font-family: var(--font-mono);
    font-size: 0.7rem;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-right: 0.25rem;
  }}
  .filter-btn {{
    background: var(--surface2);
    border: 1px solid var(--border);
    color: var(--text-muted);
    padding: 0.4rem 1rem;
    border-radius: 20px;
    cursor: pointer;
    font-family: var(--font-mono);
    font-size: 0.75rem;
    transition: all 0.2s;
  }}
  .filter-btn:hover, .filter-btn.active {{
    border-color: var(--accent);
    color: var(--accent);
    background: rgba(255,77,109,0.08);
  }}
  .filter-btn.active-medium {{ border-color: var(--medium); color: var(--medium); background: rgba(255,179,71,0.08); }}
  .filter-btn.active-low {{ border-color: var(--low); color: var(--low); background: rgba(74,158,255,0.08); }}

  /* Search */
  .search-box {{
    background: var(--surface2);
    border: 1px solid var(--border);
    color: var(--text);
    padding: 0.5rem 1rem;
    border-radius: 8px;
    font-family: var(--font-mono);
    font-size: 0.8rem;
    width: 240px;
    outline: none;
    transition: border-color 0.2s;
    margin-left: auto;
  }}
  .search-box:focus {{ border-color: var(--accent2); }}
  .search-box::placeholder {{ color: var(--text-muted); }}

  /* Hit cards */
  .hit {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-left: 3px solid var(--border);
    border-radius: 10px;
    padding: 1.25rem;
    margin-bottom: 1rem;
    transition: transform 0.15s, border-color 0.15s;
  }}
  .hit:hover {{ transform: translateX(3px); }}
  .hit.high {{ border-left-color: var(--high); }}
  .hit.medium {{ border-left-color: var(--medium); }}
  .hit.low {{ border-left-color: var(--low); }}

  .hit-header {{
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin-bottom: 0.6rem;
    flex-wrap: wrap;
  }}
  .hit-type {{
    font-family: var(--font-mono);
    font-size: 0.7rem;
    color: var(--accent2);
  }}
  .hit-meta {{
    font-family: var(--font-mono);
    font-size: 0.7rem;
    color: var(--text-muted);
    margin-left: auto;
  }}
  .intensity-badge {{
    font-family: var(--font-mono);
    font-size: 0.6rem;
    font-weight: 600;
    padding: 0.2rem 0.6rem;
    border-radius: 4px;
    letter-spacing: 0.1em;
  }}
  .intensity-badge.high {{ background: rgba(255,77,109,0.15); color: var(--high); }}
  .intensity-badge.medium {{ background: rgba(255,179,71,0.15); color: var(--medium); }}
  .intensity-badge.low {{ background: rgba(74,158,255,0.15); color: var(--low); }}

  .hit-title {{
    font-size: 0.95rem;
    font-weight: 600;
    margin-bottom: 0.5rem;
    line-height: 1.4;
  }}
  .hit-title a {{ color: var(--text); text-decoration: none; }}
  .hit-title a:hover {{ color: var(--accent2); }}

  .hit-text {{
    font-size: 0.82rem;
    color: #9090aa;
    line-height: 1.6;
    margin-bottom: 0.75rem;
    font-family: var(--font-mono);
  }}

  .hit-footer {{
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
    align-items: center;
  }}
  .kw-badge {{
    font-family: var(--font-mono);
    font-size: 0.65rem;
    background: rgba(123,97,255,0.12);
    color: var(--accent2);
    border: 1px solid rgba(123,97,255,0.25);
    padding: 0.15rem 0.5rem;
    border-radius: 4px;
  }}
  .view-link {{
    margin-left: auto;
    font-family: var(--font-mono);
    font-size: 0.7rem;
    color: var(--text-muted);
    text-decoration: none;
    transition: color 0.2s;
  }}
  .view-link:hover {{ color: var(--accent3); }}

  mark {{
    background: rgba(255,77,109,0.25);
    color: #ff8fa3;
    border-radius: 2px;
    padding: 0 2px;
  }}

  /* Result count */
  .result-count {{
    font-family: var(--font-mono);
    font-size: 0.75rem;
    color: var(--text-muted);
    margin-bottom: 1rem;
  }}
  .result-count span {{ color: var(--accent3); font-weight: 600; }}

  .hidden {{ display: none !important; }}

  /* Empty state */
  .empty {{
    text-align: center;
    padding: 4rem 2rem;
    color: var(--text-muted);
    font-family: var(--font-mono);
    font-size: 0.85rem;
  }}

  /* Scanned subs */
  .scanned-subs {{
    font-family: var(--font-mono);
    font-size: 0.7rem;
    color: var(--text-muted);
    margin-top: 0.5rem;
  }}
  .scanned-subs span {{ color: var(--accent3); }}
</style>
</head>
<body>

<div class="header">
  <div class="header-inner">
    <div class="header-label">Reddit Pain Scanner · Creator Economy</div>
    <h1>Pain <span>Signals</span> Report</h1>
    <div class="header-sub">Generated: {now} · Scanned: {scanned_subs}</div>
  </div>
</div>

<div class="stats-bar">
  <div class="stats-inner">
    <div class="stat">
      <span class="stat-value accent">{total}</span>
      <span class="stat-label">Total Hits</span>
    </div>
    <div class="stat-divider"></div>
    <div class="stat">
      <span class="stat-value accent2">{high_signal}</span>
      <span class="stat-label">High Signal</span>
    </div>
    <div class="stat-divider"></div>
    <div class="stat">
      <span class="stat-value accent3">{len(top_keywords)}</span>
      <span class="stat-label">Active Keywords</span>
    </div>
    <div class="stat-divider"></div>
    <div class="stat">
      <span class="stat-value">{len(config['subreddits'])}</span>
      <span class="stat-label">Subreddits</span>
    </div>
  </div>
</div>

<div class="main">
  <div class="charts-grid">
    <div class="chart-card">
      <h3>Top Pain Keywords by Frequency</h3>
      <div class="chart-container">
        <canvas id="kwChart"></canvas>
      </div>
    </div>
    <div class="chart-card">
      <h3>Hits by Subreddit</h3>
      <div class="chart-container">
        <canvas id="subChart"></canvas>
      </div>
    </div>
  </div>

  <div class="filters">
    <span class="filter-label">Filter:</span>
    <button class="filter-btn active" onclick="filterHits('all', this)">All ({total})</button>
    <button class="filter-btn" onclick="filterHits('high', this)">🔴 High ({len([h for h in unique_hits if h['pain_score'] >= 6])})</button>
    <button class="filter-btn" onclick="filterHits('medium', this)">🟡 Medium ({len([h for h in unique_hits if 3 <= h['pain_score'] < 6])})</button>
    <button class="filter-btn" onclick="filterHits('low', this)">🔵 Low ({len([h for h in unique_hits if h['pain_score'] < 3])})</button>
    <input type="text" class="search-box" placeholder="Search hits..." oninput="searchHits(this.value)">
  </div>

  <div class="result-count">Showing <span id="visibleCount">{min(total, 200)}</span> results</div>

  <div id="hits-container">
    {hits_html if hits_html else '<div class="empty">No pain signals found. Try adding more keywords or scanning additional subreddits.</div>'}
  </div>
</div>

<script>
// ─── Charts ───────────────────────────────────
const chartDefaults = {{
  font: {{ family: "'JetBrains Mono', monospace", size: 11 }},
  color: '#6b6b8a'
}};
Chart.defaults.font = chartDefaults.font;
Chart.defaults.color = chartDefaults.color;

new Chart(document.getElementById('kwChart'), {{
  type: 'bar',
  data: {{
    labels: {kw_labels},
    datasets: [{{
      data: {kw_values},
      backgroundColor: 'rgba(255,77,109,0.7)',
      borderColor: 'rgba(255,77,109,1)',
      borderWidth: 1,
      borderRadius: 4,
    }}]
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    plugins: {{ legend: {{ display: false }} }},
    scales: {{
      x: {{ grid: {{ color: 'rgba(255,255,255,0.04)' }}, ticks: {{ maxRotation: 35 }} }},
      y: {{ grid: {{ color: 'rgba(255,255,255,0.04)' }}, beginAtZero: true, ticks: {{ stepSize: 1 }} }}
    }}
  }}
}});

new Chart(document.getElementById('subChart'), {{
  type: 'doughnut',
  data: {{
    labels: {sub_labels},
    datasets: [{{
      data: {sub_values},
      backgroundColor: ['rgba(255,77,109,0.8)','rgba(123,97,255,0.8)','rgba(0,212,170,0.8)','rgba(255,179,71,0.8)','rgba(74,158,255,0.8)'],
      borderColor: '#13131a',
      borderWidth: 2,
    }}]
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    plugins: {{
      legend: {{ position: 'bottom', labels: {{ padding: 12, boxWidth: 10 }} }}
    }}
  }}
}});

// ─── Filter & Search ──────────────────────────
let activeFilter = 'all';
let activeSearch = '';

function filterHits(intensity, btn) {{
  activeFilter = intensity;
  document.querySelectorAll('.filter-btn').forEach(b => {{
    b.className = 'filter-btn';
  }});
  btn.className = intensity === 'high' ? 'filter-btn active' :
                  intensity === 'medium' ? 'filter-btn active-medium' :
                  intensity === 'low' ? 'filter-btn active-low' : 'filter-btn active';
  applyFilters();
}}

function searchHits(val) {{
  activeSearch = val.toLowerCase();
  applyFilters();
}}

function applyFilters() {{
  const hits = document.querySelectorAll('.hit');
  let visible = 0;
  hits.forEach(hit => {{
    const matchIntensity = activeFilter === 'all' || hit.classList.contains(activeFilter);
    const text = hit.textContent.toLowerCase();
    const matchSearch = !activeSearch || text.includes(activeSearch);
    if (matchIntensity && matchSearch) {{
      hit.classList.remove('hidden');
      visible++;
    }} else {{
      hit.classList.add('hidden');
    }}
  }});
  document.getElementById('visibleCount').textContent = visible;
}}
</script>
</body>
</html>"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\n✅ Report saved: {output_path}")


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Reddit Pain Scanner")
    parser.add_argument("--config", default="config.json", help="Path to config file")
    parser.add_argument("--output", default="report.html", help="Output HTML report path")
    args = parser.parse_args()

    print("\n🔍 Reddit Pain Scanner")
    print("=" * 40)

    config = load_config(args.config)

    # Validate credentials
    if config["reddit"]["client_id"] == "YOUR_CLIENT_ID":
        print("❌ Please edit config.json with your Reddit API credentials first.")
        sys.exit(1)

    print(f"📡 Connecting to Reddit API...")
    reddit = praw.Reddit(
        client_id=config["reddit"]["client_id"],
        client_secret=config["reddit"]["client_secret"],
        user_agent=config["reddit"]["user_agent"]
    )

    print(f"🎯 Scanning {len(config['subreddits'])} subreddits for {len(config['pain_keywords'])} pain keywords\n")

    all_hits = []
    for sub in config["subreddits"]:
        hits = scan_subreddit(reddit, sub, config)
        all_hits.extend(hits)
        time.sleep(1)  # Polite pause between subreddits

    print(f"\n📊 Total raw hits: {len(all_hits)}")
    print(f"🔧 Generating HTML report...")

    generate_html_report(all_hits, config, args.output)

    # Summary
    unique = len(set(h["url"] for h in all_hits))
    high = len([h for h in all_hits if h["pain_score"] >= 6])
    print(f"\n📈 Summary:")
    print(f"   Unique hits: {unique}")
    print(f"   High signal: {high}")
    print(f"\n👉 Open {args.output} in your browser\n")


if __name__ == "__main__":
    main()
