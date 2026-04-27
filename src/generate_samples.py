"""
Generate sample documents for pipeline demo.
Creates a PDF-like text file, a Word doc, and an HTML file.
Run:  python generate_samples.py
"""

from pathlib import Path

SAMPLE_DIR = Path("sample_docs")
SAMPLE_DIR.mkdir(exist_ok=True)


# ── 1. Sample "extracted PDF" text (simulates PyMuPDF output) ─────────────────

PDF_LIKE_TEXT = """\
<!-- page 1 -->
Annual Financial Report 2023
Page 1 of 45
Confidential

# EXECUTIVE SUMMARY

This report presents the financial performance of Acme Corporation for the fiscal
year ending December 31, 2023.  Revenue grew by 18 % year-over-year, driven by
strong demand in the North American and Asia-Pacific markets.

Key highlights:
- Total revenue: $4.2 billion (up 18 % YoY)
- Net income: $620 million (up 22 % YoY)
- EBITDA margin: 28.4 %

<!-- page 2 -->
Page 2 of 45

## REVENUE BREAKDOWN

The following table shows revenue by segment.

| Segment        | 2023 ($M) | 2022 ($M) | Growth |
|----------------|-----------|-----------|--------|
| North America  | 1,890     | 1,540     | 22.7%  |
| Europe         | 1,120     |   980     | 14.3%  |
| Asia-Pacific   |   890     |   710     | 25.4%  |
| Rest of World  |   300     |   330     | -9.1%  |
| **Total**      | **4,200** | **3,560** | **18.0%** |

## OPERATING EXPENSES

Operating expenses increased by 12 % to $3.0 billion.  The primary drivers were
increased headcount in R&D and higher cloud infrastructure costs due to the
migration to a multi-cloud architecture completed in Q2 2023.

<!-- page 3 -->
Page 3 of 45

## RISK FACTORS

The company faces several key risks in the coming fiscal year:

1. **Regulatory risk** — Evolving data-privacy regulations in the EU and emerging
   markets may require additional compliance investment.

2. **FX risk** — Approximately 45 % of revenue is denominated in non-USD currencies,
   creating exposure to adverse exchange-rate movements.

3. **Competition** — Three new entrants have entered the enterprise segment, poten-
   tially compressing margins.

## OUTLOOK

Management expects revenue growth of 12–15 % in FY 2024, with EBITDA margin stable
at 27–29 %.  Capital expenditure is forecast at $180 million, primarily for
data-centre expansion in Singapore and Frankfurt.
"""

with open(SAMPLE_DIR / "annual_report.txt", "w", encoding="utf-8") as f:
    f.write(PDF_LIKE_TEXT)
print("Created sample_docs/annual_report.txt  (simulated PDF extraction)")


# ── 2. Sample HTML document ───────────────────────────────────────────────────

HTML_CONTENT = """\
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>Product Manual — CloudSync Pro</title></head>
<body>

<nav>Home | Docs | API Reference | Support</nav>

<h1>CloudSync Pro — User Manual</h1>
<p>Version 3.2  |  Last updated: March 2024</p>

<h2>Getting Started</h2>
<p>CloudSync Pro is an enterprise-grade file synchronisation platform.
This manual covers installation, configuration, and advanced usage.</p>

<h3>System Requirements</h3>
<table>
  <tr><th>Component</th><th>Minimum</th><th>Recommended</th></tr>
  <tr><td>OS</td><td>Ubuntu 20.04 / Windows 10</td><td>Ubuntu 22.04 / Windows 11</td></tr>
  <tr><td>RAM</td><td>4 GB</td><td>16 GB</td></tr>
  <tr><td>Disk</td><td>20 GB free</td><td>100 GB SSD</td></tr>
  <tr><td>Network</td><td>10 Mbps</td><td>1 Gbps</td></tr>
</table>

<h2>Installation</h2>
<p>Download the installer from the official portal and run the following commands:</p>
<pre><code>curl -sSL https://cloudsync.example.com/install.sh | bash
cloudsync init --workspace /data/sync</code></pre>

<h3>Configuration File</h3>
<p>The main configuration file is located at <code>/etc/cloudsync/config.yaml</code>.
Edit the following keys to match your environment before starting the service.</p>

<h2>Troubleshooting</h2>
<p>If the sync daemon fails to start, check the log at <code>/var/log/cloudsync/daemon.log</code>.
Common issues include port conflicts on 8443 and missing SSL certificates.</p>

<footer>© 2024 CloudSync Inc.  All rights reserved.</footer>
</body>
</html>
"""

with open(SAMPLE_DIR / "product_manual.html", "w", encoding="utf-8") as f:
    f.write(HTML_CONTENT)
print("Created sample_docs/product_manual.html")


# ── 3. Create a real .docx using python-docx ─────────────────────────────────

def create_sample_docx():
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        print("python-docx not installed — skipping .docx sample generation")
        return

    doc = Document()
    doc.add_heading("Technical Specification: API Gateway v2", level=1)
    doc.add_paragraph(
        "This document describes the architecture and configuration of the API Gateway v2, "
        "including routing rules, authentication, rate limiting, and observability."
    )

    doc.add_heading("Architecture Overview", level=2)
    doc.add_paragraph(
        "The API Gateway sits at the edge of the service mesh and is responsible for "
        "TLS termination, request routing, JWT validation, and rate limiting. "
        "It is deployed as a Kubernetes Deployment with a HorizontalPodAutoscaler "
        "targeting 60 % CPU utilisation."
    )

    doc.add_heading("Rate Limiting Configuration", level=2)
    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, h in enumerate(["Tier", "Requests/min", "Burst", "Penalty (s)"]):
        hdr[i].text = h

    rows_data = [
        ("Free", "60", "10", "30"),
        ("Pro", "600", "100", "10"),
        ("Enterprise", "6000", "500", "5"),
    ]
    for row_vals in rows_data:
        row = table.add_row().cells
        for i, v in enumerate(row_vals):
            row[i].text = v

    doc.add_heading("Authentication", level=2)
    doc.add_paragraph(
        "All requests must include a valid JWT in the Authorization header. "
        "Tokens are validated against the JWKS endpoint at /auth/.well-known/jwks.json. "
        "Token lifetime is 3600 seconds; refresh tokens are valid for 30 days."
    )

    doc.save(SAMPLE_DIR / "api_spec.docx")
    print("Created sample_docs/api_spec.docx")

create_sample_docx()
print("\nAll sample documents generated in ./sample_docs/")
