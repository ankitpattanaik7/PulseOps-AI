from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, PageBreak,
    Table, TableStyle, KeepTogether, Flowable, NextPageTemplate,
)
from reportlab.platypus.tableofcontents import TableOfContents


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "PulseOps_AI_Project_Report.pdf"
NAVY = colors.HexColor("#101B2D")
INK = colors.HexColor("#17243A")
MUTED = colors.HexColor("#58677D")
TEAL = colors.HexColor("#11A89B")
BLUE = colors.HexColor("#3977D5")
PALE = colors.HexColor("#EEF4FA")
LINE = colors.HexColor("#D9E2EC")
GOLD = colors.HexColor("#D79B26")
RED = colors.HexColor("#C04C55")


class ReportDoc(BaseDocTemplate):
    def __init__(self, filename, **kwargs):
        super().__init__(filename, **kwargs)
        frame = Frame(19 * mm, 18 * mm, 172 * mm, 257 * mm,
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
                      id="normal")
        self.addPageTemplates([
            PageTemplate(id="cover", frames=frame, onPage=self.cover_page),
            PageTemplate(id="body", frames=frame, onPage=self.body_page),
        ])

    def cover_page(self, canvas, doc):
        canvas.saveState()
        w, h = A4
        canvas.setFillColor(NAVY)
        canvas.rect(0, h - 19 * mm, w, 19 * mm, stroke=0, fill=1)
        canvas.setFillColor(TEAL)
        canvas.circle(22 * mm, h - 9.5 * mm, 3.2 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(29 * mm, h - 11 * mm, "PULSEOPS AI  /  PROJECT REPORT")
        canvas.setStrokeColor(LINE)
        canvas.line(19 * mm, 14 * mm, w - 19 * mm, 14 * mm)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(19 * mm, 9 * mm, "Technical overview | implementation and evaluation")
        canvas.drawRightString(w - 19 * mm, 9 * mm, "22 November 2026")
        canvas.restoreState()

    def body_page(self, canvas, doc):
        canvas.saveState()
        w, h = A4
        canvas.setFillColor(NAVY)
        canvas.rect(0, h - 11 * mm, w, 11 * mm, stroke=0, fill=1)
        canvas.setFillColor(TEAL)
        canvas.circle(21 * mm, h - 5.5 * mm, 1.8 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawString(27 * mm, h - 7.1 * mm, "PULSEOPS AI")
        canvas.setFillColor(colors.HexColor("#B9C8DA"))
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(w - 19 * mm, h - 7.1 * mm, "TECHNICAL PROJECT REPORT")
        canvas.setStrokeColor(LINE)
        canvas.line(19 * mm, 14 * mm, w - 19 * mm, 14 * mm)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(19 * mm, 9 * mm, "PulseOps AI | Local-first monitoring and incident management")
        canvas.drawRightString(w - 19 * mm, 9 * mm, f"{doc.page}")
        canvas.restoreState()

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name in ("H1", "H2"):
            level = 0 if flowable.style.name == "H1" else 1
            text = flowable.getPlainText()
            if level == 1 and self.page <= 2:
                return
            key = f"h{level}-{self.page}-{abs(hash(text)) % 999999}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=False)
            self.notify("TOCEntry", (level, text, self.page, key))


class FlowDiagram(Flowable):
    def __init__(self, steps, width=172 * mm, height=25 * mm):
        super().__init__()
        self.steps, self.width, self.height = steps, width, height

    def draw(self):
        c = self.canv
        gap = 4 * mm
        bw = (self.width - gap * (len(self.steps) - 1)) / len(self.steps)
        for i, label in enumerate(self.steps):
            x = i * (bw + gap)
            c.setFillColor(PALE if i != len(self.steps) - 1 else colors.HexColor("#E3F5F1"))
            c.setStrokeColor(LINE)
            c.roundRect(x, 3 * mm, bw, self.height - 6 * mm, 2 * mm, stroke=1, fill=1)
            c.setFillColor(INK)
            c.setFont("Helvetica-Bold", 7.8)
            lines = label.split("\n")
            top = self.height / 2 + (len(lines) - 1) * 2.2 * mm
            for j, line in enumerate(lines):
                c.drawCentredString(x + bw / 2, top - j * 4.4 * mm, line)
            if i < len(self.steps) - 1:
                c.setStrokeColor(TEAL)
                c.setLineWidth(1.3)
                c.line(x + bw + .5 * mm, self.height / 2, x + bw + gap - 1.5 * mm, self.height / 2)
                c.line(x + bw + gap - 2.5 * mm, self.height / 2 + 1 * mm,
                       x + bw + gap - 1.5 * mm, self.height / 2)
                c.line(x + bw + gap - 2.5 * mm, self.height / 2 - 1 * mm,
                       x + bw + gap - 1.5 * mm, self.height / 2)


def build_styles():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle(name="CoverTitle", parent=s["Title"], fontName="Helvetica-Bold",
                         fontSize=31, leading=36, textColor=NAVY, alignment=TA_LEFT,
                         spaceAfter=5 * mm))
    s.add(ParagraphStyle(name="Subtitle", parent=s["Normal"], fontName="Helvetica",
                         fontSize=14, leading=20, textColor=MUTED, spaceAfter=5 * mm))
    s.add(ParagraphStyle(name="Deck", parent=s["Normal"], fontName="Helvetica-Bold",
                         fontSize=10, leading=15, textColor=TEAL, spaceAfter=8 * mm))
    s.add(ParagraphStyle(name="H1", parent=s["Heading1"], fontName="Helvetica-Bold",
                         fontSize=20, leading=25, textColor=NAVY, spaceBefore=3 * mm,
                         spaceAfter=4 * mm, keepWithNext=True))
    s.add(ParagraphStyle(name="H2", parent=s["Heading2"], fontName="Helvetica-Bold",
                         fontSize=12.5, leading=16, textColor=BLUE, spaceBefore=4 * mm,
                         spaceAfter=2 * mm, keepWithNext=True))
    s.add(ParagraphStyle(name="BodyX", parent=s["BodyText"], fontName="Helvetica",
                         fontSize=9.2, leading=13.3, textColor=INK, spaceAfter=2.5 * mm))
    s.add(ParagraphStyle(name="SmallX", parent=s["BodyText"], fontName="Helvetica",
                         fontSize=7.7, leading=10.2, textColor=MUTED, spaceAfter=1.5 * mm))
    s.add(ParagraphStyle(name="BulletX", parent=s["BodyText"], fontName="Helvetica",
                         fontSize=9, leading=12.5, leftIndent=12, firstLineIndent=-8,
                         bulletIndent=0, textColor=INK, spaceAfter=1.3 * mm))
    s.add(ParagraphStyle(name="TableHeadX", parent=s["BodyText"], fontName="Helvetica-Bold",
                         fontSize=7.7, leading=9.5, textColor=colors.white))
    s.add(ParagraphStyle(name="TableCellX", parent=s["BodyText"], fontName="Helvetica",
                         fontSize=7.5, leading=9.5, textColor=INK))
    s.add(ParagraphStyle(name="CalloutX", parent=s["BodyText"], fontName="Helvetica-Bold",
                         fontSize=9, leading=13, textColor=NAVY))
    s.add(ParagraphStyle(name="TOCX", parent=s["BodyText"], fontName="Helvetica",
                         fontSize=9, leading=13, textColor=INK))
    return s


S = build_styles()
story = []


def p(text, style="BodyX"):
    story.append(Paragraph(text, S[style]))


def h1(text):
    story.append(Paragraph(text, S["H1"]))


def h2(text):
    story.append(Paragraph(text, S["H2"]))


def bullet(text):
    story.append(Paragraph("• " + text, S["BulletX"]))


def callout(text, bg=PALE, accent=TEAL):
    t = Table([[Paragraph(text, S["CalloutX"])]], colWidths=[172 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), .5, LINE),
        ("LINEBEFORE", (0, 0), (0, -1), 3, accent),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.extend([t, Spacer(1, 3 * mm)])


def table(headers, rows, widths=None, font=7.5):
    data = [[Paragraph(escape(str(x)), S["TableHeadX"]) for x in headers]]
    for row in rows:
        data.append([Paragraph(str(x), S["TableCellX"]) for x in row])
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
        ("GRID", (0, 0), (-1, -1), .35, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([t, Spacer(1, 3 * mm)])


def section(title):
    story.extend([PageBreak(), Paragraph(title, S["H1"])])


# Cover
story.extend([Spacer(1, 18 * mm)])
story.append(Paragraph("PulseOps AI", S["CoverTitle"]))
story.append(Paragraph("Predictive infrastructure monitoring and incident management", S["Subtitle"]))
story.append(Paragraph("PROJECT WORKFLOW, SYSTEM DESIGN, MACHINE LEARNING AND VERIFICATION", S["Deck"]))
callout("A technical guide to what the application does, how data moves through it, how its models are trained and evaluated, and what the verified implementation can and cannot claim.", bg=colors.HexColor("#E3F5F1"), accent=TEAL)
story.append(Spacer(1, 3 * mm))
h2("The product in one sentence")
p("PulseOps AI collects service telemetry, scores it for unusual behavior and near-term degradation, organizes evidence into incidents, and helps an operator investigate and approve safe simulated actions from one local web application.")
story.append(Spacer(1, 3 * mm))
story.append(FlowDiagram(["Observe\n5-second metrics", "Enrich\nlag and trend features", "Score\nanomaly + risk", "Investigate\nRCA + assistant", "Respond\napproved action"]))
story.append(Spacer(1, 4 * mm))
h2("What this report covers")
for item in [
    "The problem the system addresses and the boundary between a demo and a production observability platform.",
    "The browser, API, database, simulator, trained models, incident workflow, assistant, remediation controls and optional monitoring stack.",
    "The exact training target, chronological data partitions, model methods, explainability, measured synthetic holdout results and limitations.",
    "How to present the project, start it locally, reproduce training and understand which runtime checks have actually passed.",
]: bullet(item)
p("Prepared from the implementation and its verification records. Evaluation figures refer to the recorded synthetic dataset and artifact version; see the model evaluation section for sample sizes and interpretation.", "SmallX")
story.append(NextPageTemplate("body"))
story.append(PageBreak())

# Contents
h1("Contents")
toc = TableOfContents()
toc.levelStyles = [
    ParagraphStyle(name="TOC0", parent=S["TOCX"], fontName="Helvetica-Bold", fontSize=9.2,
                   leading=15, leftIndent=0, firstLineIndent=0, textColor=NAVY),
    ParagraphStyle(name="TOC1", parent=S["TOCX"], fontSize=8.2, leading=12,
                   leftIndent=12, firstLineIndent=0, textColor=MUTED),
]
story.append(toc)

# 1
section("1  The core concept and the problem")
p("Cloud applications are made of services that depend on one another. A payment request may pass through an API gateway, authentication, payment processing, order management and inventory. When one component slows down or fails, customers experience timeouts, failed transactions or unavailable features. Engineers often have to piece together metrics, logs and service relationships under time pressure.")
p("PulseOps AI is a small operational control room for that investigation. It keeps current measurements in one place, highlights observations that differ from learned normal behavior, estimates whether a defined degradation condition appears in the next minute, and turns strong signals into a trackable incident. It also supplies evidence and suggested investigation steps so a human operator can choose what to do.")
h2("What it solves")
table(["Operational need", "PulseOps response"], [
    ("See service health together", "Four service views share CPU, memory, disk, network, latency, request count, error rate and availability."),
    ("Notice abnormal patterns", "An Isolation Forest score flags observations that look unlike the normal training baseline."),
    ("Prioritize investigation", "A calibrated classifier estimates the probability of a threshold-defined degradation in the next 60 seconds."),
    ("Connect evidence", "RCA rules correlate metric changes, logs, dependencies and historical incidents into a ranked hypothesis."),
    ("Keep response accountable", "Incidents preserve evidence and status history; remediation requires an authorized operator approval."),
])
h2("What it does not solve yet")
p("The default source is a deterministic local simulator. It does not automatically discover cloud resources, scrape arbitrary production hosts, page an on-call team or execute changes against real infrastructure. Trained model results are evaluated only on generated telemetry. Treat this as an engineered portfolio prototype and a safe demonstration environment, not a production SRE platform.")
callout("Core idea: turn telemetry into an explainable investigation queue, then keep a person in control of the response.", bg=colors.HexColor("#FFF5DF"), accent=GOLD)

# 2
section("2  System architecture and technology choices")
p("The implementation is a modular monolith: one FastAPI application owns the business logic and inference, with clear Python modules for authentication, telemetry, models, incidents, root-cause analysis, assistant retrieval, remediation and API routes. This keeps local setup and debugging manageable while leaving module boundaries visible for future scaling.")
table(["Layer", "Technology used", "Purpose in this project"], [
    ("Web client", "React 19, TypeScript 5.7, Vite 6", "Routed single-page interface, type-checked build and fast local development."),
    ("UI system", "Tailwind CSS 3, Radix UI, Lucide React", "Utility styling, accessible primitives, consistent icons and responsive surfaces."),
    ("Charts and data", "Recharts 2, TanStack Query 5", "Visualize backend observations; fetch, cache, invalidate and refresh API data."),
    ("API", "Python 3.11+ codebase, FastAPI, Pydantic Settings", "Validated REST and WebSocket interface, configuration and OpenAPI docs."),
    ("Persistence", "SQLAlchemy 2, Alembic, PostgreSQL 16; SQLite locally", "ORM and versioned schema; PostgreSQL is Compose target, SQLite supports native development and tests."),
    ("Identity", "PyJWT, pwdlib with Argon2", "Signed bearer sessions, password hashing, server-side revocation and role checks."),
    ("Machine learning", "NumPy, Pandas, scikit-learn, XGBoost, Joblib", "Synthetic data engineering, CPU model training, inference and persisted artifacts."),
    ("Monitoring", "Prometheus client, Grafana provisioning, OpenTelemetry SDK/exporter", "Metrics endpoint and optional dashboards/traces. These are additional profiles, not required for core operation."),
    ("Packaging", "Docker Compose, Nginx, optional Kubernetes manifests, GitHub Actions", "Local containers and optional deployment examples; local AWS credentials are unnecessary."),
])
h2("Request and data path")
story.append(FlowDiagram(["React UI", "Nginx / Vite proxy", "FastAPI modules", "SQLAlchemy", "PostgreSQL / SQLite"]))
p("The web client calls the REST API for authoritative data. A WebSocket sends authenticated invalidation notices at the simulator cadence; the client then fetches fresh REST records. Ten-second polling remains as a recovery path if a notice is missed. The browser does not invent dashboard metrics or run model inference.")
h2("Why one backend process matters")
p("The simulator is one asyncio task owned by the backend process. Running multiple Uvicorn workers or replicas would start duplicate collectors. The supported Compose configuration therefore keeps one backend worker and one replica. A future horizontally scaled version would move collection into an elected worker or durable queue before multiplying API replicas.")

# 3
section("3  Telemetry workflow from generation to screen")
h2("A repeatable local signal")
p("Four simulated services represent Authentication, Payments, Order Management and Inventory. With seed 42, the generator produces periodic load and bounded noise, then inserts fault episodes such as CPU saturation, memory growth, increased latency, traffic bursts, errors or unavailability. The initial demonstration replays about ten minutes of samples and intentionally includes a Payments latency ramp. Each tick is five seconds.")
h2("A single telemetry record")
table(["Field", "Meaning / unit"], [
    ("cpu, memory, disk", "Utilization percentages from 0 to 100."),
    ("network", "Network throughput in MB/s."),
    ("latency", "Service/API latency in milliseconds."),
    ("requests", "Requests observed during the five-second interval."),
    ("error_rate", "Percentage of requests that failed."),
    ("available", "Whether the service is currently available."),
    ("timestamp and source", "Timezone-aware observation time and provenance such as simulator or ingestion."),
])
h2("Tick processing sequence")
for item in [
    "The provider creates the current metric observation for each service and applies any active fault scenario.",
    "The telemetry module checks cadence, service identity, numeric bounds and whether simulation or real ingestion is active.",
    "The inference engine combines the current observation with the previous six observations. Six ticks equal 30 seconds of lag history.",
    "The API process stores the observation and its model results: anomaly score, calibrated risk estimate, explanations and CPU/memory forecasts.",
    "Rules decide whether the service warrants an incident; retained telemetry and logs are pruned to the configured 24-hour window.",
    "Authenticated clients receive a WebSocket update notice and retrieve the newest records from REST endpoints.",
]: bullet(item)
h2("Real telemetry adapter boundary")
p("A validated ingestion endpoint accepts a service ID, timezone-aware timestamp, metric values in documented units and an availability flag. Simulation must be disabled; samples are expected near the five-second cadence, must be monotonic and at least four seconds apart, and must be recent. A real collector is not included. The caller is responsible for collecting measurements and preserving source provenance.")
callout("Model predictions require enough history to calculate six-sample lags. New or newly ingested services can show no model output until that history exists.")

# 4
section("4  Data preparation and training discipline")
p("Training runs offline with `python -m app.ml.train`. Model fitting does not happen in an HTTP request. The default dataset contains 3,000 ticks per service at five seconds per tick, or about 4.17 hours per service before lag and target rows are removed. Seed 42 makes the generated sequence reproducible. The recorded run contains 11,928 usable rows across the four service sequences.")
h2("Prediction-time features")
p("Every feature is available when a prediction is made. The model receives the current CPU, memory, disk, network, latency, requests, error rate and availability fields, plus lag and trend features for CPU, memory, latency and errors. A lag stores the value six samples earlier; trend is the current-minus-lagged value divided by six. Fault labels, generator progress and future target labels are deliberately excluded from model input.")
h2("The 60-second target")
p("A training row is labeled positive when any of the next 12 samples is unavailable or exceeds CPU 92%, memory 94%, latency 500 ms or error rate 8%. At five seconds per sample, those 12 observations span 60 seconds. The target includes continuation of an already-degraded condition. It is therefore a next-window degradation classifier, not a promise of one-minute advance warning before a new failure begins.")
h2("Chronological partitions and leakage controls")
table(["Partition", "Share / role", "Rows in recorded run"], [
    ("Training", "First ~55%; fit models and baselines", "6,504"),
    ("Calibration", "Next ~15%; fit Platt mapping", "1,728"),
    ("Validation", "Next ~12%; select threshold and forecast residual radius", "1,368"),
    ("Test", "Final ~18%; one untouched final score", "2,112"),
])
p("The code applies global tick cutoffs across the service sequences and leaves an 18-tick purge gap between partitions. This gap covers both the 12-sample future target and the six-sample lag. The separation reduces the chance that adjacent observations with overlapping windows leak from one partition into another. Test data does not choose the threshold, calibration or forecast interval radius.")
h2("Saved artifact and provenance")
p("Training writes a versioned Joblib bundle containing estimators, calibration, thresholds, residual radii, feature definitions and normal baselines. A manifest records dataset identity, seed, split ranges, metrics, versions and SHA-256 digest. The manifest is published last so readers do not see a partially written artifact. At runtime, the engine checks the digest and loads trusted local training output. Joblib is executable Python serialization; never load an untrusted bundle.")

# 5
section("5  Model A: Isolation Forest anomaly detection")
h2("What anomaly detection means here")
p("An anomaly is an observation that sits in a sparse or unusual region of the feature space compared with normal examples. The detector is not told a catalogue of every possible fault at inference time. It produces a score for unusualness, which can help surface a new or unexpected pattern for review.")
h2("Training and scoring")
for item in [
    "A StandardScaler transforms the input features using statistics fitted from training observations labeled normal by the synthetic generator.",
    "Isolation Forest builds 120 randomized trees. Unusual points tend to be isolated with shorter paths; normal points tend to require more splits.",
    "The configured contamination is 0.04, which influences the detector's decision boundary during fitting. It is not a claim that exactly four percent of production traffic is faulty.",
    "The inference API negates scikit-learn's decision function so positive displayed scores mean the observation lies on the outlier side of the boundary.",
]: bullet(item)
h2("How the explanation is formed")
p("The explanation ranks standardized deviations from the training normal baseline. For each feature, the service computes a z-score from that baseline and displays the largest absolute deviations. This explains which values differ most from the learned normal profile. It is a descriptive deviation ranking, not an attribution of fault causality. The detector score itself is not a probability.")
h2("Measured held-out result")
table(["Metric", "Observed value"], [
    ("Test samples", "2,112"), ("Precision", "0.916538"), ("Recall", "0.881129"),
    ("F1", "0.898485"), ("Accuracy", "0.936553"), ("ROC-AUC / PR-AUC", "0.963515 / 0.919412"),
    ("False-positive rate", "0.037526"), ("Confusion matrix", "[[1385, 54], [80, 593]]"),
])
p("The test labels come from the same synthetic fault generator family. These results show that the training, scoring and evaluation path works for this generated distribution; the figures do not measure arbitrary real production traffic.")

# 6
section("6  Model B: failure-risk classification")
h2("The classifier")
p("The classifier is XGBoost with 150 depth-four trees, histogram-based CPU training, a fixed random seed, regularization, row and feature subsampling, and class weighting derived from the training labels. Gradient-boosted trees iteratively add small trees that correct the current ensemble's errors. They handle nonlinear thresholds and interactions without requiring a GPU.")
h2("Probability calibration and threshold")
p("The classifier first produces a raw margin (log-odds). A logistic regression model fitted on the separate chronological calibration partition maps those margins to demo probabilities using Platt scaling. On validation data only, the implementation searches a grid from 0.15 to 0.85 and chooses the threshold with the highest F1. In the recorded artifact this threshold is 0.225. The threshold for binary evaluation is distinct from the display risk bands.")
table(["Displayed band", "Probability range"], [
    ("Low", "below 0.25"), ("Medium", "0.25 to below 0.55"),
    ("High", "0.55 to below 0.80"), ("Critical", "0.80 or greater"),
])
p("The probability describes the synthetic training target: whether at least one defined degradation condition occurs during the next 60 seconds. It is not a probability that a named cloud provider will fail, and it is not an SLA guarantee.")
h2("Measured holdout performance")
table(["Metric", "Test value", "How to interpret it"], [
    ("Precision", "0.955927", "Of positive predictions, this share matched the generated target."),
    ("Recall", "0.929099", "Of generated positive targets, this share were detected."),
    ("F1", "0.942322", "Harmonic mean of precision and recall at the selected threshold."),
    ("Accuracy", "0.963542", "Overall fraction of test classifications correct."),
    ("ROC-AUC / PR-AUC", "0.954807 / 0.952371", "Ranking quality across thresholds; PR-AUC is useful with imbalance."),
    ("False-positive rate", "0.020209", "False alarms divided by all negative test rows."),
    ("Brier score", "0.036484", "Mean squared probability error; lower is better."),
    ("Confusion matrix", "[[1406, 29], [48, 629]]", "Rows are actual negative/positive; columns are predicted negative/positive."),
])
h2("Feature importance and interpretation")
p("The recorded gain-based XGBoost importance ranks latency highest (0.6066), followed by error rate (0.0865), six-sample latency lag (0.0748), CPU (0.0498) and error-rate trend (0.0309). These numbers describe how the fitted tree ensemble used features when splitting; they are not causal effects and they are tied to this synthetic dataset.")

# 7
section("7  Model C: CPU and memory forecasting")
p("Two separate XGBoost regressors estimate CPU and memory utilization 12 samples ahead. With five-second input cadence, the target is +60 seconds. Each model has 130 depth-four trees and squared-error objective. Predictions are clipped to the physical display range from 0% to 100%.")
h2("Empirical uncertainty range")
p("On the validation partition, the trainer calculates absolute forecast residuals and takes their 90th percentile. Inference displays a symmetric range around the point estimate using that radius, clipped at 0 and 100. The interval radius is learned without using the test partition. The application then measures how often the final test values fall inside the range. This empirical interval is useful context, but it has no guaranteed coverage for a changing time series or a new environment.")
table(["Target", "Test MAE", "Validation radius", "Observed test coverage"], [
    ("CPU at +60 s", "6.5612 percentage points", "±12.9913 points", "87.31%"),
    ("Memory at +60 s", "2.3166 percentage points", "±4.6592 points", "91.57%"),
])
p("CPU coverage is below the nominal 90% validation residual quantile on the held-out test sequence. The report and UI preserve the measured value rather than claiming that a nominal quantile guarantees test coverage. The forecast chart connects the latest observed value to the one supported future point; it does not fabricate samples between now and +60 seconds.")
h2("Operational use")
p("Forecasting can help an operator see whether resource pressure is trending upward, but it should be read with the telemetry history and uncertainty range. It is not a capacity planner, autoscaler or guaranteed early warning. A production version would need richer signals, workload-specific validation, drift monitoring and evaluation across separate deployments.")

# 8
section("8  Explainability and model management")
h2("TreeSHAP contribution values")
p("The XGBoost booster computes native exact TreeSHAP contributions at inference using `pred_contribs=True`. For the classifier, each feature receives a contribution and there is a bias term. The sum of all contributions plus the bias equals the classifier's raw, uncalibrated margin. The UI ranks the largest absolute contributions to show which input values pushed that raw margin up or down for the observation.")
callout("SHAP values here are in raw log-odds units. They do not sum to the Platt-calibrated probability, and they do not prove that changing a feature would cause the outcome to change.", bg=colors.HexColor("#FFF5DF"), accent=GOLD)
p("The SHAP Python package is installed for offline analysis. Runtime attribution uses XGBoost's native TreeSHAP implementation, avoiding another runtime explainer initialization. A test checks the contribution-summation identity.")
h2("Model management lifecycle")
for item in [
    "Train offline with the reproducible command and persist artifacts in a local model directory or Docker named volume.",
    "Record version, training timestamp, dataset label, seed, features, thresholds, split ranges and measured metrics in the manifest.",
    "At process startup, validate the artifact path and SHA-256 checksum before loading the trusted Joblib bundle.",
    "Inspect version and evaluation results in Model Management. An administrator may explicitly reload a trusted local bundle after retraining.",
    "Persist model version with predictions so historical scores remain traceable to the artifact that produced them.",
]: bullet(item)
p("There is no automated drift retraining, registry server, model promotion workflow or arbitrary model-upload endpoint. Those are deliberate future lifecycle capabilities, not present features.")

# 9
section("9  Root-cause analysis")
p("The RCA engine is a transparent set of rules rather than a language model or causal inference model. It gathers recent service telemetry, anomaly and risk signals, relevant service logs, dependency relationships and prior incident records. It then creates a ranked probable cause, supporting evidence, affected service context, uncertainty and recommended checks.")
h2("How a hypothesis is built")
table(["Evidence source", "Example interpretation"], [
    ("Metrics", "Latency climbs while error rate and CPU remain stable: inspect dependency or downstream response time."),
    ("Logs", "Repeated timeout or connection errors strengthen a network or dependency hypothesis."),
    ("Dependencies", "A degraded upstream service can explain symptoms in a dependent service."),
    ("History", "A matching prior incident can suggest a familiar investigation path."),
    ("Combined signal", "The system ranks the best supported hypothesis and lists the records behind it."),
])
p("The result is phrased as a probable cause with evidence and uncertainty. Correlated changes do not establish causality: a shared upstream event may explain both, the true cause may be outside collected signals, or evidence may be incomplete. The human investigator should validate the hypothesis before acting.")
h2("Where it appears")
p("A user can inspect RCA from the dedicated page or from incident detail. The incident stores an evidence snapshot at creation, while the RCA view can compute against current records. This distinction helps the investigator compare the original alert context with what changed afterward.")

# 10
section("10  AI operations assistant and retrieval")
h2("Local retrieval-augmented response")
p("The assistant answers questions by first collecting relevant local application records. Its retrieval corpus includes service descriptions, recent telemetry, incident history and technical runbooks. A lightweight TF-IDF vectorizer turns text into sparse word-weight vectors. Cosine similarity ranks records against the user's question. The selected source records are returned alongside the answer so a reader can inspect what informed it.")
h2("Fallback and optional provider")
for item in [
    "With no API key, a deterministic local assistant summarizes the retrieved records and uses simple operational response templates. It labels its engine as the fallback.",
    "An optional OpenAI-compatible chat-completions endpoint can be configured through backend environment variables for base URL, key and model.",
    "The backend sends the question and retrieved context to the configured provider. Credentials remain on the backend and are not returned to the browser.",
    "If the provider fails, the request falls back locally and the response identifies which engine produced it.",
]: bullet(item)
callout("This implementation does not use FAISS, sentence-transformer embeddings or a locally hosted large language model. Retrieval is TF-IDF/cosine based. The assistant reads and summarizes records; it cannot approve remediation or mutate infrastructure.")
h2("Example questions")
for item in [
    "Why is the payment service experiencing high latency?",
    "Which service has the highest estimated failure risk?",
    "Explain the latest critical incident and show its evidence.",
    "Summarize infrastructure health over the last hour.",
]: bullet(item)

# 11
section("11  Incident management workflow")
p("An incident turns an operational signal into tracked work. The simulator/API can create an incident when a service is unavailable, its error rate reaches at least 8%, or its model risk probability reaches the configured critical trigger of 0.80, provided the service does not already have an unresolved incident. Operators can also create one manually.")
story.append(FlowDiagram(["Signal crosses rule", "Capture evidence", "Assign + investigate", "Review RCA", "Resolve with notes"]))
h2("Incident record and lifecycle")
table(["Element", "Purpose"], [
    ("Severity and status", "Set urgency and track the incident through its lifecycle."),
    ("Affected service", "Link incident to one of the monitored services."),
    ("Evidence snapshot", "Preserve metric context at creation, with model outputs and source details."),
    ("Assignment", "Connect an operator to investigation responsibility."),
    ("Event timeline", "Append actor-attributed status changes, investigation notes and actions."),
    ("Resolution notes", "Require a non-empty explanation when marking resolved."),
])
p("Incident filters include severity, status, service and date range, with paginated results. The detail view contains the timeline, evidence and current RCA view. Unresolved incident deduplication is per service; this prevents an alert storm of identical open incidents but does not replace sophisticated event correlation.")
h2("Typical operator path")
for item in [
    "Notice the new incident badge or risk signal on Overview.",
    "Open the incident, inspect the captured metrics and assign an operator.",
    "Review the timeline, logs and RCA evidence; ask the assistant to summarize relevant records.",
    "If appropriate, request a simulated remediation and follow its approval workflow.",
    "Add resolution notes and resolve the incident; the event history remains available.",
]: bullet(item)

# 12
section("12  Human-approved simulated remediation")
p("Remediation demonstrates a safety-controlled response workflow without connecting to real infrastructure. Supported simulated operations are restart, scale replicas, clear cache and roll back a simulated deployment. These change only the application's simulator state and produce later synthetic observations; no cloud or host operation runs.")
h2("Two-step execution")
table(["Stage", "What happens"], [
    ("1. Request", "An operator selects the service and action. The backend creates a pending record and captures current state."),
    ("2. Review", "The UI describes the action and displays a unique approval phrase."),
    ("3. Approve", "An authorized operator submits the exact `APPROVE <id>` confirmation."),
    ("4. Execute", "The server atomically claims the pending item, validates permission and applies the simulator-only change."),
    ("5. Audit", "The system records requester, approver, previous state, result, timestamps and audit history."),
])
p("The atomic state transition prevents duplicate approvals from executing the same action twice. An action can be cancelled before approval. Success and failure are recorded; the UI gives rollback guidance where relevant. Real remediation would require a separate infrastructure adapter, least-privilege cloud identity, richer policy checks and integration tests against a non-production environment. None of that is present here.")

# 13
section("13  The web application and its pages")
p("The React application has eleven routed pages, a persistent sidebar, environment context, global search, notifications, system health, profile controls and theme selection. TanStack Query owns API request state and invalidation; the REST response remains the source for each visible value. The layout is desktop-first but responsive, with mobile navigation and table sizing behavior covered in browser workflows.")
table(["Page", "What a user does there"], [
    ("Overview", "Scan aggregate health, active incidents, service status, recent trends and predictive signals."),
    ("Infrastructure", "Inspect services and configuration; select and apply an approved demo fault scenario."),
    ("Live Monitoring", "Follow time-series telemetry and service changes as new five-second observations arrive."),
    ("AI Predictions", "Compare latest per-service probability, risk band, forecast and explanation."),
    ("Anomaly Detection", "Find observations beyond the learned normal boundary and inspect deviation evidence."),
    ("Incident Management", "Filter, create, assign, investigate, update and resolve incidents."),
    ("Root Cause Analysis", "Review rule-based hypotheses, supporting evidence, uncertainty and service context."),
    ("AI Assistant", "Ask a question; inspect answer engine and retrieved source records."),
    ("ML Model Management", "Review model versions, provenance and actual evaluation results; administrators reload artifacts."),
    ("Analytics", "Explore health, utilization, incidents and model history; export bounded telemetry CSV."),
    ("Settings", "Review runtime configuration and manage user roles subject to permissions."),
])
h2("UI states and interaction behavior")
p("Pages use loading and error states, real empty states when records are absent, filters tied to API query parameters, and visible mutation errors. The incident workflow and remediation approval are tested in a real browser. The interface has a dark default theme and a light theme. It does not display a percentage simply to fill a card; data availability and simulation provenance are part of the product context.")

# 14
section("14  Backend, API and data model")
h2("Backend module responsibilities")
table(["Module area", "Responsibility"], [
    ("auth", "Registration, login, Argon2 password verification, JWT sessions, role dependencies and logout revocation."),
    ("telemetry", "Synthetic and ingestion providers, validation, persistence, logs and bounded retention."),
    ("ml", "Dataset generation, offline training, artifact integrity and CPU inference."),
    ("incidents", "Incident state, assignment, timeline, evidence and resolution rules."),
    ("rca / assistant", "Explainable evidence correlation and local retrieval with optional external completion."),
    ("remediation", "Permission checked request, approval, state transition, simulator action and audit history."),
    ("api", "Validated route layer, pagination, filters, health and Prometheus exposition."),
])
h2("Core database tables")
p("The schema contains users and revocable authentication sessions; services; timestamped telemetry and service logs; incidents and incident events; remediation requests; and audit logs. Foreign keys preserve relationships between operators, services and operational records. Indexes support service/time telemetry access, incident filtering, session expiry and event histories. UTC timestamps and documented metric units are used throughout.")
p("Alembic migrations are applied explicitly; API startup fails if the schema is not current. The initial revision uses a frozen schema snapshot. Docker Compose persists PostgreSQL in a named volume and model files in a separate volume. SQLite is the native development and test adapter using the same SQLAlchemy models.")
h2("Key API groups")
table(["API group", "Representative actions"], [
    ("Authentication", "Register, login, profile, logout"),
    ("Operations data", "Overview, services, telemetry, logs, predictions, models, analytics, CSV export"),
    ("Investigation", "Incident list/detail/create/update, RCA, assistant"),
    ("Controlled changes", "Set demo fault, request/approve/cancel simulated remediation"),
    ("Administration", "Reload trusted model artifact, user role updates, audit log, settings"),
    ("Operations plumbing", "Health, authenticated WebSocket notices, token-protected Prometheus metrics"),
])
p("OpenAPI is served at `/openapi.json`; interactive API docs are at `/docs`. Lists and exports have bounded sizes, inputs are validated, and unexpected errors return generic client messages while detailed exception information stays in server logs.")

# 15
section("15  Security, observability and deployment")
h2("Security controls implemented")
for item in [
    "Passwords are hashed using Argon2; plaintext passwords are not stored.",
    "JWTs identify a server-side session with a revocation record, so logout invalidates the session rather than only deleting a browser token.",
    "Viewer, operator and administrator roles gate write actions and model reloads. New user registration can be limited to a configured bootstrap administrator email.",
    "Rate limits cover sensitive public endpoints; request schemas enforce bounds; allowed origins are checked for WebSockets; WebSocket tokens are sent in the first frame, not in the URL.",
    "Secrets belong in the ignored environment file. The frontend receives no provider API key. The dedicated `/metrics` endpoint requires a separate bearer token.",
    "Remediation requires explicit approval, permissions and audit trail; real infrastructure commands are not implemented.",
]: bullet(item)
h2("Local deployment options")
table(["Mode", "Services and purpose"], [
    ("Core Compose profile", "Frontend served by unprivileged Nginx, one FastAPI process and PostgreSQL. This is the intended primary deployment."),
    ("Monitoring profile", "Prometheus and Grafana provisioning; optional OpenTelemetry collector. Start only when needed."),
    ("Optional profile", "Redis extension point, unused by core behavior and not required for startup."),
    ("Native Windows", "Python API and Vite dev server with local SQLite, useful for development without Docker."),
    ("Kubernetes / Minikube", "Optional manifests and setup guide; not part of the required local path."),
])
p("Core container resource limits total about 2.9 GB; monitoring adds about 1 GB. PostgreSQL and model artifacts use named volumes. The generated `.env` contains random secrets and is ignored by Git. AWS is optional future documentation only; no cloud credentials are needed for the core product.")
h2("Prometheus, Grafana and OpenTelemetry")
p("The API exports process/application Prometheus metrics. The provided configuration scrapes the protected endpoint and provisions a Grafana dashboard. Optional OpenTelemetry instrumentation exports HTTP spans to a collector whose bounded debug exporter writes traces to collector logs. Persistent trace search is not included. Redis is present only as an optional extension point, not a queue, cache or runtime dependency.")

# 16
section("16  Verification and measured evidence")
p("The following results are recorded in the project verification log for the Windows development environment on 22 November 2026. They are actual local command and workflow outcomes, not estimates.")
table(["Check", "Recorded result"], [
    ("Python dependency consistency", "pip check reported no broken requirements."),
    ("Backend tests", "22 passed; 89% statement coverage; 14.99 seconds in recorded run."),
    ("Frontend tests", "6 passed; no skipped tests."),
    ("Production frontend build", "TypeScript and Vite build passed; 2,128 modules transformed."),
    ("Browser workflows", "2 Playwright tests passed, 0 skipped; Edge; no JS page errors in all-page workflow."),
    ("Migrations and training", "Alembic migration passed on SQLite; CPU training generated versioned artifacts and evaluation."),
    ("Live application smoke", "Seven API checks passed: health, registration, authenticated dashboard, inference, local assistant, analytics and logout."),
    ("Native start and stop", "Migration applied; API and UI returned HTTP 200; owned server processes stopped and ports stopped serving."),
    ("Other checks", "Authenticated Prometheus metric verified; 10 deployment YAML files parsed; 23 PostgreSQL schema/index statements compiled."),
])
h2("What has not been verified")
table(["Area", "Status"], [
    ("Docker Compose runtime", "Not run: Docker Desktop/CLI unavailable on the development machine."),
    ("PostgreSQL runtime", "Not run: no PostgreSQL server available; SQL compilation is not a connectivity test."),
    ("Kubernetes / Minikube", "Not run: kubectl and Minikube unavailable."),
    ("Monitoring containers", "Prometheus, Grafana and collector config are present; container startup was not tested."),
    ("External LLM success path", "No provider credentials configured; local retrieval and provider-failure fallback tested."),
    ("CI remote workflow", "GitHub Actions configuration exists; no remote workflow result is claimed."),
])
p("Two non-fatal warnings were observed in the backend suite: a deprecated Starlette/AnyIO alias and a scikit-learn/SciPy solver option warning. No recorded test failed because of them.")

# 17
section("17  Limits, risks and the next engineering steps")
h2("Important limits")
for item in [
    "Synthetic inputs: the demo signal generator is not a substitute for production metrics, traces, logs or incident labels.",
    "Synthetic holdout: training and testing use the same family of generator rules; transfer to other services or organizations is unknown.",
    "Target semantics: labels include ongoing degradation as well as emerging degradation, and sudden crashes may have little warning.",
    "No causal inference: RCA ranks correlations and evidence, but cannot establish the underlying cause by itself.",
    "No real remediation: all actions change simulated state only; no Docker host, Kubernetes cluster or cloud account is modified.",
    "Single process: the built-in simulator means the API should run with one worker and one replica until collection is separated.",
    "Operational maturity: no production paging, SLO policy, multi-tenant isolation, archival pipeline, drift monitoring or formal penetration test is included.",
]: bullet(item)
h2("A sensible path toward real operations")
table(["Stage", "Work required before relying on results"], [
    ("1. Instrument", "Add a real OpenTelemetry or Prometheus collector adapter; normalize units, service IDs and timestamps."),
    ("2. Label", "Collect incident windows and confirmed failure onset labels with operator review."),
    ("3. Validate", "Hold out deployments and fault families; compare with persistence and threshold baselines; measure lead time and alert volume."),
    ("4. Observe", "Run predictions in shadow mode, track drift and calibration, and review false positives with service owners."),
    ("5. Govern", "Define model version promotion, retention, access, audit, backup and incident response policies."),
    ("6. Automate carefully", "Only after separate safety review, add least-privilege provider adapters, dry runs, scoped approvals and rollback tests."),
])

# 18
section("18  Demonstration walkthrough and project explanation")
h2("A five-minute live walkthrough")
table(["Step", "What to show", "What to say"], [
    ("1. Start", "Open Overview and point to current four-service state.", "These are persisted observations from a local simulator, not a static screenshot."),
    ("2. Trigger", "Infrastructure > Payments > apply a latency fault.", "I can reproduce a fault so the end-to-end pipeline is observable."),
    ("3. Observe", "Live Monitoring, Predictions and Anomalies.", "Metrics are sampled every five seconds; models score them on the backend."),
    ("4. Investigate", "Open incident and RCA evidence; ask assistant about payment latency.", "The RCA is transparent evidence correlation; the assistant cites retrieved records."),
    ("5. Respond", "Request restart, show approval phrase, approve as operator.", "The action is simulator-only and cannot run until an authorized human approves it."),
    ("6. Evaluate", "Model Management metrics and provenance.", "These are measured synthetic holdout results, not claims of production outage accuracy."),
])
h2("A clear one-minute explanation")
callout("PulseOps AI is a local-first observability and incident workflow prototype. It generates or accepts service telemetry, stores it, and uses three CPU machine-learning models to flag unusual points, estimate a narrowly defined 60-second degradation risk, and forecast CPU and memory. It combines those signals with logs and service relationships into explainable incident evidence. A retrieval-based assistant helps summarize the records, while simulated remediation still requires an authorized operator to approve it. The system is tested end to end locally, but its current data and model evaluation are synthetic, so it demonstrates an engineering pipeline rather than proven production failure prediction.", bg=colors.HexColor("#E3F5F1"), accent=TEAL)
h2("Useful questions to expect")
table(["Question", "Accurate answer"], [
    ("Is the AI really trained?", "Yes. Offline Isolation Forest and XGBoost estimators are trained and persisted; inference uses those artifacts. Evaluation is on generated data."),
    ("Is the failure score a real-world guarantee?", "No. It estimates a synthetic next-60-second threshold target; real deployment data and validation are needed."),
    ("Does the assistant call an LLM?", "Not by default. Local TF-IDF retrieval and deterministic fallback work without credentials; an external compatible provider is optional."),
    ("Can it restart a cloud service?", "No. The approval lifecycle operates only on simulated service state."),
    ("Why Docker Compose?", "It gives a reproducible local frontend/API/PostgreSQL stack without requiring AWS or a GPU."),
])

# Appendix
section("Appendix A  Glossary and exact local commands")
table(["Term", "Meaning in this project"], [
    ("Telemetry", "Time-stamped measurements about service behavior and resource use."),
    ("Anomaly score", "A detector score indicating how unusual an observation is relative to a baseline; not a probability."),
    ("Failure risk", "Calibrated probability for the next-window synthetic degradation label."),
    ("Horizon", "The future offset being predicted; 12 samples at five seconds equals 60 seconds."),
    ("Precision / recall", "Positive prediction correctness / fraction of positives detected."),
    ("ROC-AUC / PR-AUC", "Threshold-independent ranking summaries; PR-AUC emphasizes positive-class retrieval."),
    ("Brier score", "Mean squared difference between predicted probability and binary outcome."),
    ("TreeSHAP", "Additive feature contributions for a tree model's raw output under a background/reference definition."),
    ("RAG", "Retrieve relevant records first, then use those records as response context."),
    ("Platt scaling", "Logistic transformation fitted on held-out model margins to improve probability calibration."),
])
h2("Primary local startup")
p("From the repository root in PowerShell, create the ignored environment file and then start the core stack:")
table(["Action", "Command"], [
    ("Prepare configuration", "powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1 -AdminEmail \"you@example.com\""),
    ("Start core Compose", "docker compose --profile core up -d --build --wait --wait-timeout 240"),
    ("Application", "http://localhost:8080"),
    ("API health / docs", "http://localhost:8000/health  |  http://localhost:8000/docs"),
    ("Optional monitoring", "docker compose --profile core --profile monitoring up -d --wait"),
])
p("For native development, follow the README setup steps: install Python and Node dependencies, train the offline models once, apply Alembic migrations, run Uvicorn on port 8000 and Vite on port 5173. Native mode uses SQLite. Docker Desktop, PostgreSQL, kubectl and Minikube startup checks remain unverified in the recorded environment.")
h2("Primary implementation references")
for item in [
    "README.md: setup, demonstration workflow and local operations.",
    "docs/ARCHITECTURE.md: component boundaries, telemetry flow, memory limits and runtime assumptions.",
    "docs/ML_METHODOLOGY.md: target definition, temporal split, algorithms, metrics and model limitations.",
    "docs/DATABASE.md and docs/API.md: schema, migrations, endpoint contracts and units.",
    "docs/VERIFICATION.md and backend/artifacts/evaluation.json: recorded test results and measured model evaluation.",
]: bullet(item)


class NumberedCanvas:
    """Not used; page numbering is intentionally simple and stable."""


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = ReportDoc(str(OUT), pagesize=A4, title="PulseOps AI Project Report",
                    author="PulseOps AI Project", subject="Workflow, architecture, models and verification")
    doc.multiBuild(story)
    print(f"Wrote {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
