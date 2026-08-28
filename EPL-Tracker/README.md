# EPL Match Tracker — Static Deployment

A **single HTML file** that tracks Premier League schedule changes, highlights updated kickoff times in green, and sends email alerts — all running in the browser with zero backend.

---

## Quick Start (local)

```
open index.html
```

That's it. The page loads `schedule.json` from the same folder, stores baselines in `localStorage`, and diffs against them on every load. Two sample matches in Matchweek 3 already show as changed (green) so you can see the UI immediately.

---

## Deploy to GitHub Pages (free, auto-updating)

This is the recommended setup. GitHub Actions runs the scraper 3× daily and publishes fresh data to your free GitHub Pages site.

### 1. Create a repository

```bash
git init epl-tracker && cd epl-tracker
```

Copy these files into the repo:

```
epl-tracker/
├── index.html          ← the entire UI
├── schedule.json       ← fixture data (auto-updated by the scraper)
├── scrape.py           ← Python scraper (runs in GitHub Actions)
└── .github/
    └── workflows/
        └── scrape.yml  ← cron schedule (06:00, 14:00, 22:00 MT)
```

### 2. Push to GitHub

```bash
git add -A
git commit -m "Initial commit"
git remote add origin https://github.com/YOUR_USER/epl-tracker.git
git push -u origin main
```

### 3. Enable GitHub Pages

1. Go to **Settings → Pages**
2. Under **Source**, select **GitHub Actions**
3. The first workflow run triggers automatically on push

Your site will be live at:
```
https://YOUR_USER.github.io/epl-tracker/
```

### 4. Verify cron runs

Go to **Actions** tab → you'll see "Scrape & Publish EPL Fixtures" running on schedule. You can also click **Run workflow** to trigger it manually.

---

## How It Works

```
┌──────────────┐     cron 3×/day      ┌───────────────┐
│  GitHub       │ ──────────────────→  │  scrape.py    │
│  Actions      │                      │  fetches PL   │
│  (scheduler)  │ ←────────────────── │  writes JSON  │
└──────┬───────┘    git commit+push   └───────────────┘
       │
       │  deploy
       ▼
┌──────────────┐     fetch JSON       ┌───────────────┐
│  GitHub      │ ──────────────────→  │  Browser      │
│  Pages       │                      │  (index.html) │
│  (static)    │                      │  compares     │
└──────────────┘                      │  highlights   │
                                      │  emails       │
                                      └───────────────┘
```

**Baseline logic (runs in the browser):**

| Event | What happens |
|---|---|
| First page load of the day | Saves the current schedule as today's baseline in `localStorage` |
| Subsequent loads | Compares fetched schedule against baseline; any time differences are highlighted green |
| Next day | Baseline resets automatically |

**Scraper** tries the PL's Pulse Live JSON API first (fast, structured), then falls back to HTML scraping if that fails.

---

## Email Notifications (optional)

Email is powered by **[EmailJS](https://www.emailjs.com/)** — it sends from the browser, no server needed. Free tier: 200 emails/month.

### Setup

1. Create a free account at [emailjs.com](https://www.emailjs.com/)
2. Add an **Email Service** (Gmail, Outlook, etc.)
3. Create a **Template** with these variables:
   - `{{to_email}}` — recipient
   - `{{to_name}}` — recipient name
   - `{{subject}}` — email subject
   - `{{message}}` — the change details
4. On your tracker page, click **✉ Email Notifications → ⚙** and paste your:
   - Public Key
   - Service ID
   - Template ID
5. Add subscriber emails in the panel
6. Click **Send Test Email** to verify

When the page detects a time change, it automatically emails all active subscribers.

---

## Alternative: Any Static Host

The HTML file works on any static host — Netlify, Vercel, S3, a local web server, etc. Just make sure `schedule.json` is in the same directory. You can update the JSON any way you like:

- **Manual**: edit `schedule.json` and re-upload
- **Cron job on your server**: run `python scrape.py` periodically
- **Cloudflare Worker**: set up a scheduled worker that fetches + writes

---

## File Reference

| File | Purpose |
|---|---|
| `index.html` | Complete UI — schedule display, change detection, subscriber management, EmailJS integration |
| `schedule.json` | Current fixture data (updated by scraper) |
| `scrape.py` | Python scraper — fetches from PL API/site, writes JSON |
| `.github/workflows/scrape.yml` | GitHub Actions cron — runs scraper 3×/day, deploys to Pages |

---

## Data Storage

All user data lives in the browser's `localStorage`:

| Key | Contents |
|---|---|
| `epl_baseline` | Today's baseline schedule (set on first load) |
| `epl_baseline_date` | Date string of when baseline was set |
| `epl_changes` | Detected changes for today |
| `epl_subscribers` | Email subscriber list |
| `epl_smtp` | EmailJS configuration |
| `epl_last_schedule` | Cached schedule for offline use |

Clearing browser data resets everything. Each user's browser maintains its own baseline independently.
