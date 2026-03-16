# Expert Risk Scoring Engine

Python-based risk scoring automation for Trust & Safety operations at an expert marketplace platform. Connects to a MySQL database, evaluates experts across 7 weighted risk factors, and outputs a prioritized enforcement list with recommended actions.

Built to demonstrate how a T&S Manager can independently prototype risk scoring workflows without engineering support.

## How It Works

1. Connects to MySQL and pulls all active expert data via SQL
2. Scores each expert across 7 risk factors (quality, open cases, credentials, account age, domain, country, screening history)
3. Calculates a composite risk score (0–100) using weighted averages
4. Assigns risk tiers: **Critical** (75+), **High** (50–74), **Medium** (25–49), **Low** (0–24)
5. Outputs a ranked list with recommended enforcement actions
6. Generates an interactive visual report (Plotly HTML)

## Risk Factors

| Factor | Weight | What It Measures |
|--------|--------|-----------------|
| Quality Score | 25% | Labeling output quality |
| Open Cases | 20% | Active investigations against the expert |
| Existing Risk Flag | 15% | Current risk classification |
| Account Age | 10% | Time on platform — newer = riskier |
| Domain Sensitivity | 10% | Medical, Legal, Finance carry higher impact |
| Country Risk | 10% | Regional credential fraud patterns |
| Screening Flags | 10% | Prior enforcement or onboarding issues |

## Quick Start

```bash
# Prerequisites: Python 3.8+, MySQL with ts_operations database
# (See ts-operations-dashboard repo for database setup)

# Install dependencies
pip install mysql-connector-python plotly

# Update MYSQL_PASSWORD in risk_scoring_engine.py
# Then run:
python risk_scoring_engine.py

# Open risk_scoring_report.html in your browser for the visual report
```

## Visual Report

[View the full risk scoring report (PDF)](risk_scoring_report.html.pdf)

The script generates an interactive HTML report with:
- Risk tier distribution
- Top 10 highest risk experts
- Average risk by domain and country
- Factor breakdown for top 5 experts
- Quality score vs risk score correlation

## Production Use Cases

- **Daily automated screening** — run on a schedule to flag new high-risk experts
- **Pre-activation gate** — score experts before granting platform access
- **Golden Pool eligibility** — only experts below a risk threshold qualify
- **Team workload planning** — use tier counts to allocate investigation resources

## Tech Stack

MySQL · Python · SQL · Plotly

## Related

This project uses the same database from the [T&S Operations Dashboard](https://github.com/Kerrington-Harvey/ts-operations-dashboard).

## Author

Kerrington Harvey, CFE — [LinkedIn](https://linkedin.com/in/kerringtonharvey) · [GitHub](https://github.com/Kerrington-Harvey)
