# Singapore Government 24/7 Urgent Public Alert Monitor

Automated 24/7 monitor running every **5 minutes** on GitHub Actions to detect **real, actionable, urgent updates** issued directly by verified Singapore Government Ministries, Departments, Organs of State, and Statutory Boards—with zero third-party rumours, strict signal-to-noise filtering, cross-agency deduplication, and `[SG ALERT UPDATE]` follow-up tracking.

Zero third-party Python dependencies (pure Python 3.12 standard library) so every 5-minute run completes in ~10–15 seconds.

## Official Verified Sources Monitored

1. **Verified Official Telegram Channels** (enforces Telegram's `verified-icon` badge):
   - `@PUBFloodAlerts` (PUB Flash Flood & NEA Heavy Rain Warnings)
   - `@Govsg` (Gov.sg)
   - `@LTASingapore` (Land Transport Authority)
   - `@SingaporeHDB` (HDB)
   - `@CPFBoard` (CPF Board)
   - `@MTISingapore` (MTI)
2. **Real-Time Official `data.gov.sg` (NEA) Environmental APIs:**
   - 24-hour PSI (alerts on Unhealthy > 100, with `[SG ALERT UPDATE]` on tier escalation)
   - 1-hour PM2.5 (alerts on Elevated > 55 µg/m³, with `[SG ALERT UPDATE]` on tier escalation)
3. **Direct Official `.gov.sg` Advisory & Newsroom Scrapers:**
   - CSA / SingCERT Alerts, Advisories & Press Releases (`csa.gov.sg`)
   - HSA Announcements & Safety Alerts (`hsa.gov.sg`)
   - MOH Newsroom (`moh.gov.sg`)
   - CPSO Consumer Product Suspensions & Recalls (`consumerproductsafety.gov.sg`)
   - CAAS Newsroom (`caas.gov.sg`)
   - SPF Media Hub (`police.gov.sg`)
   - MOM Press Releases (`mom.gov.sg`)
   - PUB Media Releases (`pub.gov.sg`)
4. **Islandwide `*.gov.sg` Discovery Feed:**
   - Strictly enforces that every item's publisher domain ends with `.gov.sg`, covering SFA, SCDF, NEA, HDB, ICA, MAS, IMDA, EMA, IRAS, NParks, MPA, MHA, MOE, MSF, MND, MOF, MFA, MINDEF, and all other statutory boards.

## Quick Setup (2 Minutes)

Add these **Repository Secrets** under **Settings → Secrets and variables → Actions → New repository secret**:

| Secret Name | Required | Value |
| :--- | :--- | :--- |
| `ALERT_TO_EMAIL` | Yes | Recipient email address (e.g. `you@example.com`) |
| `SMTP_USERNAME` | Yes | Your Gmail address (e.g. `you@gmail.com`) |
| `SMTP_PASSWORD` | Yes | A 16-character [Google App Password](https://myaccount.google.com/apppasswords) (requires 2-Step Verification enabled on your Google Account) |
| `GEMINI_API_KEY` | Optional | Free Gemini API key to enable Stage-2 LLM verification & even crisper summaries (falls back cleanly to the built-in deterministic rule engine if omitted) |

*(Optional overrides if using non-Gmail SMTP: `SMTP_HOST`, `SMTP_PORT`, `ALERT_FROM_EMAIL`.)*

### Test Manually
Go to **Actions → SG Gov Urgent Alert Monitor → Run workflow**:
- Set `dry_run = true` to inspect qualifying alerts in the workflow logs without sending emails.
- Run with `dry_run = false` to send live alerts.

### Note on GitHub Actions Free-Tier Minutes
Running every 5 minutes (`*/5 * * * *`) triggers ~8,640 runs/month (~8,640 billed minutes/month on GitHub Actions since each run rounds up to 1 minute):
- **Public repository:** Unlimited free GitHub Actions minutes (all personal info & email addresses stay safely inside GitHub Secrets—none are stored in code).
- **Private repository:** GitHub Free includes 2,000 Actions minutes/month; if keeping the repo private on the free plan, either switch the cron in `.github/workflows/monitor.yml` to `*/20 * * * *` (~2,160 runs/month) or `*/25 * * * *` (~1,728 runs/month), or upgrade GitHub billing / make the repo public.

## Local Usage

```bash
# Run unit tests
python3 -m unittest discover -s tests -v

# Preview live official alerts without sending emails
python3 -m src.main --dry-run

# Seed current baseline into state/alerts_state.json without sending emails
python3 -m src.main --seed-baseline
```
