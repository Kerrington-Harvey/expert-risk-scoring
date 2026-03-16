"""
Expert Risk Scoring Engine — T&S Platform Integrity
=====================================================
This script connects to the T&S MySQL database, pulls expert data,
and applies a weighted risk scoring algorithm to flag experts who
may pose integrity risks to the platform.

This demonstrates:
- "Experience building AI-assisted moderation, risk scoring, or
  case triage workflows"
- "Comfortable using AI tools to independently prototype scripts
  and workflow automations"
- "Strong analytical mindset: comfortable defining metrics and
  using data to improve policy and process"

Risk Factors Evaluated:
1. Quality score — how good is their labeling output?
2. Current risk classification — existing risk flags
3. Open cases — are they under active investigation?
4. Account age — how long have they been on the platform?
5. Domain sensitivity — some domains carry higher risk
6. Country risk — some regions have higher fraud rates
7. Screening history — were there flags during onboarding?

Each factor is weighted and combined into a composite risk score
from 0 (lowest risk) to 100 (highest risk). Experts are then
categorized into tiers: Low, Medium, High, Critical.

Output: A ranked list of experts by risk score with recommended actions.
"""

import mysql.connector
from datetime import datetime, timedelta

# ============================================================
# DATABASE CONNECTION
# Update with your MySQL credentials
# ============================================================
MYSQL_HOST = 'localhost'
MYSQL_USER = 'root'
MYSQL_PASSWORD = 'YOUR_PASSWORD_HERE'  
DATABASE_NAME = 'ts_operations'

conn = mysql.connector.connect(
    host=MYSQL_HOST,
    user=MYSQL_USER,
    password=MYSQL_PASSWORD,
    database=DATABASE_NAME
)
cursor = conn.cursor(dictionary=True)

# ============================================================
# RISK SCORING CONFIGURATION
# These weights determine how much each factor contributes
# to the overall risk score. Weights should sum to 1.0.
# A T&S Manager would tune these based on platform data
# and enforcement outcomes over time.
# ============================================================

WEIGHTS = {
    'quality_score': 0.25,       # Labeling output quality
    'existing_risk': 0.15,       # Current risk classification
    'open_cases': 0.20,          # Active investigations
    'account_age': 0.10,         # Time on platform
    'domain_sensitivity': 0.10,  # Domain risk level
    'country_risk': 0.10,        # Regional fraud patterns
    'screening_flags': 0.10,     # Onboarding red flags
}

# Domains with higher sensitivity — errors in these fields
# have greater downstream impact on AI model quality
HIGH_SENSITIVITY_DOMAINS = ['Medical', 'Legal', 'Finance']
MEDIUM_SENSITIVITY_DOMAINS = ['Engineering', 'Data Science']

# Countries with historically higher fraud rates in
# data labeling platforms (mock data — not real-world bias)
ELEVATED_RISK_COUNTRIES = ['Nigeria', 'Kenya', 'Philippines']

# Risk tier thresholds
CRITICAL_THRESHOLD = 75
HIGH_THRESHOLD = 50
MEDIUM_THRESHOLD = 25

# ============================================================
# STEP 1: PULL EXPERT DATA FROM DATABASE
# This is the SQL query that gathers all the data we need
# to calculate risk scores.
# ============================================================

print("=" * 70)
print("EXPERT RISK SCORING ENGINE")
print("Trust & Safety — Platform Integrity")
print("=" * 70)
print("\nStep 1: Pulling expert data from database...")

cursor.execute("""
    SELECT
        e.expert_id,
        e.name,
        e.domain,
        e.country,
        e.status,
        e.risk_score as current_risk,
        e.applied_date,
        e.activated_date,
        e.quality_score,
        COUNT(DISTINCT c.case_id) as open_case_count,
        COUNT(DISTINCT ea.action_id) as enforcement_count,
        sa.decision as screening_decision,
        sa.rejection_reason,
        sa.time_to_decision_hours
    FROM experts e
    LEFT JOIN cases c ON e.expert_id = c.expert_id
        AND c.status IN ('open', 'escalated')
    LEFT JOIN enforcement_actions ea ON e.expert_id = ea.expert_id
    LEFT JOIN screening_applications sa ON e.expert_id = sa.expert_id
    WHERE e.status IN ('active', 'golden_pool')
    GROUP BY e.expert_id, e.name, e.domain, e.country, e.status,
             e.risk_score, e.applied_date, e.activated_date,
             e.quality_score, sa.decision, sa.rejection_reason,
             sa.time_to_decision_hours
""")

experts = cursor.fetchall()
print(f"  Retrieved {len(experts)} active experts for scoring.\n")

# ============================================================
# STEP 2: RISK SCORING ALGORITHM
# Each factor produces a score from 0-100.
# The composite score is the weighted average.
# ============================================================

print("Step 2: Calculating risk scores...\n")

def calculate_risk_score(expert):
    """
    Calculate a composite risk score for an expert.
    Each factor returns a value from 0 (no risk) to 100 (maximum risk).
    The final score is a weighted average of all factors.
    """
    scores = {}

    # FACTOR 1: Quality Score
    # Lower quality = higher risk
    # Quality below 0.60 is critical, below 0.70 is concerning
    quality = expert['quality_score']
    if quality is None:
        scores['quality_score'] = 50  # No data = moderate risk
    elif quality < 0.60:
        scores['quality_score'] = 100
    elif quality < 0.70:
        scores['quality_score'] = 80
    elif quality < 0.80:
        scores['quality_score'] = 50
    elif quality < 0.90:
        scores['quality_score'] = 20
    else:
        scores['quality_score'] = 0

    # FACTOR 2: Existing Risk Classification
    # Already flagged as high risk = higher score
    current_risk = expert['current_risk']
    if current_risk == 'high':
        scores['existing_risk'] = 100
    elif current_risk == 'medium':
        scores['existing_risk'] = 50
    else:
        scores['existing_risk'] = 0

    # FACTOR 3: Open Cases
    # More open investigations = higher risk
    open_cases = expert['open_case_count']
    if open_cases >= 3:
        scores['open_cases'] = 100
    elif open_cases == 2:
        scores['open_cases'] = 75
    elif open_cases == 1:
        scores['open_cases'] = 40
    else:
        scores['open_cases'] = 0

    # FACTOR 4: Account Age
    # Newer accounts are higher risk — less history to evaluate
    activated = expert['activated_date']
    if activated:
        days_active = (datetime.now().date() - activated).days
        if days_active < 30:
            scores['account_age'] = 80
        elif days_active < 90:
            scores['account_age'] = 50
        elif days_active < 180:
            scores['account_age'] = 25
        else:
            scores['account_age'] = 0
    else:
        scores['account_age'] = 60  # No activation date = flag

    # FACTOR 5: Domain Sensitivity
    # Errors in high-sensitivity domains have bigger impact
    domain = expert['domain']
    if domain in HIGH_SENSITIVITY_DOMAINS:
        scores['domain_sensitivity'] = 60
    elif domain in MEDIUM_SENSITIVITY_DOMAINS:
        scores['domain_sensitivity'] = 30
    else:
        scores['domain_sensitivity'] = 10

    # FACTOR 6: Country Risk
    # Some regions show higher rates of credential fraud
    country = expert['country']
    if country in ELEVATED_RISK_COUNTRIES:
        scores['country_risk'] = 50
    else:
        scores['country_risk'] = 10

    # FACTOR 7: Screening Flags
    # Experts who had issues during screening are higher risk
    enforcement_count = expert['enforcement_count']
    ttd = expert['time_to_decision_hours']

    screening_score = 0
    if enforcement_count > 0:
        screening_score += 40  # Prior enforcement = risk signal
    if ttd and ttd > 72:
        screening_score += 30  # Slow screening = complex application
    scores['screening_flags'] = min(screening_score, 100)

    # COMPOSITE SCORE: Weighted average of all factors
    composite = sum(
        scores[factor] * weight
        for factor, weight in WEIGHTS.items()
    )

    return round(composite, 1), scores


# ============================================================
# STEP 3: SCORE ALL EXPERTS AND ASSIGN TIERS
# ============================================================

scored_experts = []
for expert in experts:
    composite_score, factor_scores = calculate_risk_score(expert)

    # Assign risk tier based on composite score
    if composite_score >= CRITICAL_THRESHOLD:
        tier = 'CRITICAL'
        recommended_action = 'Immediate investigation — suspend pending review'
    elif composite_score >= HIGH_THRESHOLD:
        tier = 'HIGH'
        recommended_action = 'Escalate to T&S Manager — priority review within 24h'
    elif composite_score >= MEDIUM_THRESHOLD:
        tier = 'MEDIUM'
        recommended_action = 'Add to monitoring queue — review within 7 days'
    else:
        tier = 'LOW'
        recommended_action = 'No action — continue standard monitoring'

    scored_experts.append({
        'expert_id': expert['expert_id'],
        'name': expert['name'],
        'domain': expert['domain'],
        'country': expert['country'],
        'status': expert['status'],
        'quality_score': expert['quality_score'],
        'composite_score': composite_score,
        'tier': tier,
        'recommended_action': recommended_action,
        'factor_scores': factor_scores,
    })

# Sort by composite score descending (highest risk first)
scored_experts.sort(key=lambda x: x['composite_score'], reverse=True)

# ============================================================
# STEP 4: OUTPUT RESULTS
# ============================================================

# Summary statistics
tier_counts = {}
for expert in scored_experts:
    tier = expert['tier']
    tier_counts[tier] = tier_counts.get(tier, 0) + 1

print("=" * 70)
print("RISK SCORING RESULTS SUMMARY")
print("=" * 70)
print(f"\n  Total experts scored: {len(scored_experts)}")
print(f"\n  Risk Tier Distribution:")
for tier in ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']:
    count = tier_counts.get(tier, 0)
    pct = round(count / len(scored_experts) * 100, 1)
    bar = '#' * int(pct / 2)
    print(f"    {tier:10s}: {count:3d} experts ({pct}%) {bar}")

# Top 15 highest risk experts
print(f"\n{'=' * 70}")
print("TOP 15 HIGHEST RISK EXPERTS")
print(f"{'=' * 70}")
print(f"\n  {'ID':>4s}  {'Name':<12s}  {'Domain':<20s}  {'Country':<15s}  {'Quality':>7s}  {'Score':>5s}  {'Tier':<8s}")
print(f"  {'-'*4}  {'-'*12}  {'-'*20}  {'-'*15}  {'-'*7}  {'-'*5}  {'-'*8}")

for expert in scored_experts[:15]:
    quality = f"{expert['quality_score']:.2f}" if expert['quality_score'] else "N/A"
    print(f"  {expert['expert_id']:>4d}  {expert['name']:<12s}  {expert['domain']:<20s}  "
          f"{expert['country']:<15s}  {quality:>7s}  {expert['composite_score']:>5.1f}  {expert['tier']:<8s}")

# Detailed breakdown for top 5
print(f"\n{'=' * 70}")
print("DETAILED RISK BREAKDOWN — TOP 5 EXPERTS")
print(f"{'=' * 70}")

for expert in scored_experts[:5]:
    print(f"\n  Expert: {expert['name']} (ID: {expert['expert_id']})")
    print(f"  Domain: {expert['domain']} | Country: {expert['country']} | Status: {expert['status']}")
    print(f"  Quality Score: {expert['quality_score']}")
    print(f"  Composite Risk Score: {expert['composite_score']} — {expert['tier']}")
    print(f"  Recommended Action: {expert['recommended_action']}")
    print(f"  Factor Breakdown:")
    for factor, score in expert['factor_scores'].items():
        weight = WEIGHTS[factor]
        weighted = round(score * weight, 1)
        print(f"    {factor:<25s}: {score:>5.1f} x {weight:.2f} = {weighted:>5.1f}")

# ============================================================
# STEP 5: ACTIONABLE OUTPUT — CASES TO CREATE
# ============================================================

print(f"\n{'=' * 70}")
print("RECOMMENDED ACTIONS")
print(f"{'=' * 70}")

critical_experts = [e for e in scored_experts if e['tier'] == 'CRITICAL']
high_experts = [e for e in scored_experts if e['tier'] == 'HIGH']

print(f"\n  CRITICAL ({len(critical_experts)} experts):")
print(f"  Action: Immediate investigation — suspend pending review")
for e in critical_experts:
    print(f"    - {e['name']} | {e['domain']} | {e['country']} | Score: {e['composite_score']}")

print(f"\n  HIGH ({len(high_experts)} experts):")
print(f"  Action: Escalate to T&S Manager — priority review within 24h")
for e in high_experts[:10]:
    print(f"    - {e['name']} | {e['domain']} | {e['country']} | Score: {e['composite_score']}")
if len(high_experts) > 10:
    print(f"    ... and {len(high_experts) - 10} more")

print(f"\n{'=' * 70}")
print("Risk scoring complete. Generating visual report...")
print(f"{'=' * 70}")

conn.close()

# ============================================================
# STEP 6: GENERATE VISUAL REPORT
# This creates an interactive HTML report showing:
# - Risk tier distribution
# - Top risk experts
# - Factor breakdown for highest risk experts
# - Domain and country risk heatmaps
# ============================================================

import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Colors matching T&S severity conventions
COLORS = {
    'CRITICAL': '#991313',
    'HIGH': '#E24B4A',
    'MEDIUM': '#EF9F27',
    'LOW': '#1D9E75'
}

fig = make_subplots(
    rows=3, cols=2,
    subplot_titles=(
        'Risk tier distribution',
        'Top 10 highest risk experts',
        'Risk by domain',
        'Risk by country',
        'Factor breakdown — top 5 experts',
        'Quality score vs risk score'
    ),
    specs=[
        [{"type": "pie"}, {"type": "bar"}],
        [{"type": "bar"}, {"type": "bar"}],
        [{"type": "bar"}, {"type": "scatter"}],
    ],
    vertical_spacing=0.10,
    horizontal_spacing=0.10
)

# 1. Risk tier distribution (pie chart)
tier_labels = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']
tier_values = [tier_counts.get(t, 0) for t in tier_labels]
tier_colors = [COLORS[t] for t in tier_labels]

fig.add_trace(go.Pie(
    labels=tier_labels,
    values=tier_values,
    marker_colors=tier_colors,
    textinfo='label+value+percent',
    hole=0.4
), row=1, col=1)

# 2. Top 10 highest risk experts (horizontal bar)
top_10 = scored_experts[:10]
fig.add_trace(go.Bar(
    y=[e['name'] for e in reversed(top_10)],
    x=[e['composite_score'] for e in reversed(top_10)],
    orientation='h',
    marker_color=[COLORS[e['tier']] for e in reversed(top_10)],
    text=[f"{e['composite_score']} ({e['tier']})" for e in reversed(top_10)],
    textposition='outside',
    showlegend=False
), row=1, col=2)

# 3. Average risk by domain
domain_risks = {}
for e in scored_experts:
    domain = e['domain']
    if domain not in domain_risks:
        domain_risks[domain] = []
    domain_risks[domain].append(e['composite_score'])

domain_avg = {d: round(sum(scores)/len(scores), 1)
              for d, scores in domain_risks.items()}
domain_sorted = sorted(domain_avg.items(), key=lambda x: x[1], reverse=True)

fig.add_trace(go.Bar(
    x=[d[0] for d in domain_sorted],
    y=[d[1] for d in domain_sorted],
    marker_color=['#E24B4A' if d[1] >= 40 else '#EF9F27' if d[1] >= 30 else '#1D9E75'
                  for d in domain_sorted],
    text=[d[1] for d in domain_sorted],
    textposition='outside',
    showlegend=False
), row=2, col=1)

# 4. Average risk by country
country_risks = {}
for e in scored_experts:
    country = e['country']
    if country not in country_risks:
        country_risks[country] = []
    country_risks[country].append(e['composite_score'])

country_avg = {c: round(sum(scores)/len(scores), 1)
               for c, scores in country_risks.items()}
country_sorted = sorted(country_avg.items(), key=lambda x: x[1], reverse=True)

fig.add_trace(go.Bar(
    y=[c[0] for c in reversed(country_sorted)],
    x=[c[1] for c in reversed(country_sorted)],
    orientation='h',
    marker_color=['#E24B4A' if c[1] >= 40 else '#EF9F27' if c[1] >= 30 else '#1D9E75'
                  for c in reversed(country_sorted)],
    text=[c[1] for c in reversed(country_sorted)],
    textposition='outside',
    showlegend=False
), row=2, col=2)

# 5. Factor breakdown for top 5 (grouped bar)
top_5 = scored_experts[:5]
factors = list(WEIGHTS.keys())
factor_labels = [f.replace('_', ' ').title() for f in factors]

for i, expert in enumerate(top_5):
    fig.add_trace(go.Bar(
        x=factor_labels,
        y=[expert['factor_scores'][f] * WEIGHTS[f] for f in factors],
        name=expert['name'],
    ), row=3, col=1)

# 6. Quality score vs risk score (scatter)
fig.add_trace(go.Scatter(
    x=[e['quality_score'] if e['quality_score'] else 0 for e in scored_experts],
    y=[e['composite_score'] for e in scored_experts],
    mode='markers',
    marker=dict(
        color=[e['composite_score'] for e in scored_experts],
        colorscale=[[0, '#1D9E75'], [0.5, '#EF9F27'], [1, '#E24B4A']],
        size=8,
        opacity=0.7
    ),
    text=[f"{e['name']}: {e['composite_score']}" for e in scored_experts],
    showlegend=False
), row=3, col=2)

# Layout
fig.update_layout(
    title=dict(
        text=(
            '<b>Expert Risk Scoring Report</b>'
            '<br><span style="font-size:13px; color:#888;">'
            f'Total Scored: {len(scored_experts)} | '
            f'Critical: {tier_counts.get("CRITICAL", 0)} | '
            f'High: {tier_counts.get("HIGH", 0)} | '
            f'Medium: {tier_counts.get("MEDIUM", 0)} | '
            f'Low: {tier_counts.get("LOW", 0)}'
            '</span>'
        ),
        font=dict(size=20),
        x=0.5, xanchor='center'
    ),
    height=1400,
    width=1100,
    showlegend=True,
    legend=dict(orientation='h', yanchor='bottom', y=0.02, xanchor='center', x=0.25),
    plot_bgcolor='#FFFFFF',
    paper_bgcolor='#FAFAF8',
    font=dict(family='Arial, sans-serif', size=12),
    barmode='group',
    margin=dict(t=100, b=40, l=80, r=40)
)

fig.update_xaxes(showgrid=True, gridcolor='rgba(0,0,0,0.06)')
fig.update_yaxes(showgrid=True, gridcolor='rgba(0,0,0,0.06)')

# Add axis labels for scatter plot
fig.update_xaxes(title_text="Quality Score", row=3, col=2)
fig.update_yaxes(title_text="Risk Score", row=3, col=2)

# Save report
fig.write_html(
    'risk_scoring_report.html',
    include_plotlyjs=True,
    full_html=True
)

print(f"\nVisual report generated: risk_scoring_report.html")
print("Open this file in your browser to see the interactive risk analysis.")
