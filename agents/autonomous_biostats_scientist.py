import io
import math
import re
import zipfile
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
from docx import Document
from plotly.graph_objects import Figure
from scipy import stats

from core.config import bounded
from core.hybrid_rag import HybridRAG
from core.lakehouse import Lakehouse


def sample(n: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "arm": [" Control " if i % 2 else "TREATMENT" for i in range(n)],
            "age": ["48 yrs", "N/A", "230"][:n]
            + list(rng.integers(22, 80, max(n - 3, 0))),
            "BP": ["142/90"] + list(f"{a}/80" for a in rng.integers(100, 145, n - 1)),
            "response": rng.normal(50, 6, n) + np.arange(n) % 2 * 3,
        }
    )


def read(data: bytes, name: str) -> pd.DataFrame:
    f = io.BytesIO(bounded(data))
    if name.lower().endswith(".xlsx"):
        with zipfile.ZipFile(f) as z:
            if sum(i.file_size for i in z.infolist()) > 60000000:
                raise ValueError("Workbook expands beyond limit")
    if name.lower().endswith((".xls", ".xlsx")):
        df = pd.read_excel(f, keep_default_na=False)
    else:
        df = pd.read_csv(f, encoding="utf-8-sig", keep_default_na=False)
    if df.empty or df.size > 1000000:
        raise ValueError("Need 1 to 1 million cells")
    return df


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    out = pd.DataFrame(index=df.index)
    log = []
    for col in df:
        original = df[col]
        raw = original.astype("string").str.strip()
        s = raw.mask(raw.str.lower().isin(["", "n/a", "na", "null", "-", "unknown"]))
        bp = s.str.extract(r"^(\d{2,3})\s*/\s*(\d{2,3})$")
        if bp[0].notna().any() and bp[0].count() >= 0.7 * s.count():
            for i, suffix in enumerate(["_sys", "_dia"]):
                out[str(col) + suffix] = pd.to_numeric(bp[i]).astype(float)
            for idx, val in original.items():
                log.append(
                    (
                        idx,
                        col,
                        str(val),
                        "split BP" if pd.notna(bp.loc[idx, 0]) else "invalid BP",
                    )
                )
            continue
        parsed = s.str.extract(
            r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)\s*([a-zA-Z%/µ²]*)$"
        )
        nums = pd.to_numeric(parsed[0], errors="coerce").astype(float)
        units = set(parsed[1].dropna().str.lower()) - {""}
        numeric = (
            nums.count() > 0
            and nums.count() >= 0.7 * s.count()
            and not re.search(r"(^id$|_id$|phone|pin.?code)", str(col), re.I)
        )
        if numeric and len(units) > 1:
            raise ValueError(f"Standardise mixed units in {col} first")
        out[col] = nums if numeric else s.str.casefold()
        if numeric:
            q1, q3 = nums.quantile([0.25, 0.75])
            flagged = (nums < q1 - 1.5 * (q3 - q1)) | (nums > q3 + 1.5 * (q3 - q1))
        for i, v in original.items():
            value = out.at[i, col]
            if pd.isna(value) or str(v) != str(value):
                log.append(
                    (
                        i,
                        col,
                        str(v),
                        "missing or invalid" if pd.isna(value) else str(value),
                    )
                )
            if numeric and flagged.at[i]:
                log.append((i, col, str(v), "IQR outlier retained"))
    return out, pd.DataFrame(log, columns=["row", "column", "original", "change"])


def cochran(
    prevalence: float,
    margin: float,
    attrition: float = 0,
    power: float = 0.8,
    alternative: float | None = None,
) -> dict[str, int]:
    if not (
        0 < prevalence < 1 and 0 < margin < 1 and 0 <= attrition < 1 and 0.5 < power < 1
    ):
        raise ValueError("Invalid fractions")
    p = prevalence
    n = stats.norm.ppf(0.975) ** 2 * p * (1 - p) / margin**2
    result = {"precision_n": math.ceil(n / (1 - attrition))}
    if alternative is not None:
        a = alternative
        if not 0 < a < 1 or a == p:
            raise ValueError("Invalid alternative")
        result["one_proportion_power_n"] = math.ceil(
            (
                (
                    stats.norm.ppf(0.975) * math.sqrt(p * (1 - p))
                    + stats.norm.ppf(power) * math.sqrt(a * (1 - a))
                )
                / (a - p)
            )
            ** 2
            / (1 - attrition)
        )
    return result


class AnalysisResult(dict[str, Any]):
    """Keep source rows out of the JSON shown by Streamlit."""

    def __init__(self, values: dict[str, Any], frame: pd.DataFrame) -> None:
        super().__init__(values)
        self.frame = frame


def demographics(df: pd.DataFrame) -> list[str]:
    return [
        c
        for c in df
        if re.fullmatch(
            r"age(?:[ _](?:years|yrs))?|sex|gender|bmi|height|weight|BP_sys|BP_dia|smoking|residence|occupation|ethnicity",
            str(c),
            re.I,
        )
    ]


def baseline(doc: Any, df: pd.DataFrame, columns: list[str], group: str | None) -> None:
    doc.add_heading("Table 1. Baseline demographics and characteristics", 1)
    doc.add_paragraph(
        "Full cohort. Numeric values are mean (SD). Percentages use observed responses within each stratum. Missing values are listed separately."
    )
    table = doc.add_table(rows=0, cols=4)
    table.style = "Light Shading Accent 1"

    def row(*values: str) -> None:
        for cell, v in zip(table.add_row().cells, values):
            cell.text = v

    row("Stratum", "Variable", "n / missing", "Summary")
    strata = [("All", df)]
    if group:
        strata.extend(
            (str(k), part) for k, part in df.groupby(group, dropna=False, observed=True)
        )
    for name, data in strata:
        row(name, "Participants", str(len(data)), "—")
        for col in columns:
            if col == group:
                continue
            a = data[col].dropna()
            if a.empty:
                summary = "No observations"
            elif pd.api.types.is_numeric_dtype(a):
                summary = (
                    f"{a.mean():.2f} ({a.std():.2f})"
                    if len(a) > 1
                    else f"{a.iloc[0]:.2f} (SD unavailable)"
                )
            elif a.nunique() <= 20:
                summary = "; ".join(
                    f"{k} {n} ({100 * n / len(a):.1f}%)"
                    for k, n in a.value_counts().items()
                )
            else:
                summary = "Omitted · over 20 categories"
            row(name, str(col), f"{len(a)} / {len(data) - len(a)}", summary)
    if not columns:
        doc.add_paragraph(
            "No baseline fields selected. Demographics cannot be inferred."
        )


def figures(doc: Any, d: pd.DataFrame, x: str, y: str) -> None:
    from docx.shared import Inches
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure as PrintFigure
    from matplotlib.ticker import PercentFormatter

    def canvas() -> tuple[PrintFigure, Any]:
        fig = PrintFigure(figsize=(7, 4.2), layout="constrained")
        FigureCanvasAgg(fig)
        ax = fig.subplots()
        ax.grid(axis="y", alpha=0.18)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        return fig, ax

    def embed(fig: PrintFigure, caption: str) -> None:
        stream = io.BytesIO()
        fig.savefig(stream, format="png", dpi=320)
        stream.seek(0)
        doc.add_picture(stream, width=Inches(6.1))
        doc.add_paragraph(caption, style="Caption")
        fig.clear()

    fig, ax = canvas()
    numeric = d.select_dtypes("number").columns
    if len(numeric) == 2:
        ax.scatter(d[x], d[y], color="#036880", s=14, alpha=0.5)
        ax.set(xlabel=x, ylabel=y)
        embed(fig, "Figure 1. Paired observations for complete records.")
    elif len(numeric) == 1:
        groups = list(d.groupby(x, observed=True))
        labels = [str(k) for k, _ in groups]
        samples = [part[y].to_numpy() for _, part in groups]
        ax.boxplot(
            samples,
            tick_labels=labels,
            patch_artist=True,
            boxprops={"facecolor": "#9be5dc"},
            medianprops={"color": "#152244"},
        )
        ax.set(xlabel=x, ylabel=y)
        ax.tick_params(axis="x", labelrotation=30)
        embed(
            fig,
            "Figure 1. Medians and quartiles. Whiskers extend to observations within 1.5 times the interquartile range.",
        )
        fig, ax = canvas()
        ax.bar(
            range(len(samples)),
            [a.mean() for a in samples],
            tick_label=labels,
            yerr=[stats.t.ppf(0.975, len(a) - 1) * stats.sem(a) for a in samples],
            color="#036880",
            capsize=5,
        )
        ax.set(xlabel=x, ylabel=y)
        ax.tick_params(axis="x", labelrotation=30)
        embed(
            fig,
            "Figure 2. Means with descriptive 95% Student t confidence intervals. These intervals do not test rank differences.",
        )
    else:
        counts = pd.crosstab(d[x], d[y])
        n = counts.sum(axis=1).to_numpy()
        z = stats.norm.ppf(0.975)
        width = 0.8 / len(counts.columns)
        for i, c in enumerate(counts):
            p = counts[c].to_numpy() / n
            mid = (p + z * z / (2 * n)) / (1 + z * z / n)
            half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
            ax.bar(
                np.arange(len(n)) + width * (i - (len(counts.columns) - 1) / 2),
                p,
                width,
                label=str(c),
                yerr=np.maximum(0, [p - mid + half, mid + half - p]),
                capsize=2,
            )
        ax.set_xticks(range(len(n)), counts.index.astype(str), rotation=30)
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.legend(title=y, fontsize=7)
        ax.set(xlabel=x, ylabel="Within-group percentage")
        embed(
            fig, "Figure 1. Within-group proportions and marginal 95% Wilson intervals."
        )


def analyze(df: pd.DataFrame, x: str, y: str) -> tuple[dict[str, Any], Figure]:
    if x == y:
        raise ValueError("Select distinct variables")
    d = df[[x, y]].dropna()
    if len(d) < 4 or d.nunique().min() < 2:
        raise ValueError("Insufficient variation or complete observations")
    numeric = d.select_dtypes("number").columns
    info: dict[str, Any] = {
        "variables": [x, y],
        "n": len(d),
        "excluded": len(df) - len(d),
    }

    def normal(arr: np.ndarray, label: str) -> bool:
        if len(arr) < 3 or np.ptp(arr) == 0:
            raise ValueError("Need three varied observations per group")
        w, p = map(float, stats.shapiro(arr))
        info.setdefault("Shapiro–Wilk", []).append(
            {"sample": label, "n": len(arr), "W": w, "p": p}
        )
        info.setdefault("Shapiro p", []).append(p)
        return p > 0.05

    if len(numeric) == 2:
        param = all([normal(d[c].to_numpy(), str(c)) for c in (x, y)])
        name, fn = (
            ("Pearson", stats.pearsonr) if param else ("Spearman", stats.spearmanr)
        )
        res = fn(d[x], d[y])
        fig = px.scatter(d.iloc[:5000], x=x, y=y)
    elif len(numeric) == 0:
        if int(d[x].nunique()) * int(d[y].nunique()) > 400:
            raise ValueError("Too many categories")
        table = pd.crosstab(d[x], d[y])
        if table.size > 400:
            raise ValueError("Too many categories")
        if stats.contingency.expected_freq(table).min() < 5:
            if table.shape == (2, 2):
                name = "Fisher exact"
                res = stats.fisher_exact(table)
            else:
                name = "Fisher Monte Carlo"
                res = stats.fisher_exact(
                    table, method=stats.MonteCarloMethod(rng=np.random.default_rng(4))
                )
        else:
            name = "Chi-square"
            res = stats.chi2_contingency(table, correction=False)
        fig = px.bar(table, barmode="group")
    else:
        y = numeric[0]
        x = next(c for c in d if c != y)
        if not 2 <= d[x].nunique() <= 20:
            raise ValueError("Choose 2–20 independent groups")
        groups = {str(k): v[y].to_numpy() for k, v in d.groupby(x, observed=True)}
        info["Group descriptives"] = [
            (
                label,
                len(a),
                float(a.mean()),
                float(np.std(a, ddof=1)),
                float(np.median(a)),
            )
            for label, a in groups.items()
            if len(a) > 1
        ]
        arrays = list(groups.values())
        param = all([normal(a, k) for k, a in groups.items()])
        equal = info["Levene p"] = float(stats.levene(*arrays).pvalue)
        if len(groups) == 2:
            name, res = (
                ("Welch t", stats.ttest_ind(*arrays, equal_var=False))
                if param
                else ("Mann-Whitney U", stats.mannwhitneyu(*arrays))
            )
        elif param and equal > 0.05:
            name, res = "One-way ANOVA", stats.f_oneway(*arrays)
        else:
            name, res = "Kruskal-Wallis", stats.kruskal(*arrays)
        if len(groups) > 2 and res.pvalue < 0.05:
            pairs = list(combinations(groups, 2))
            post = stats.tukey_hsd(*arrays) if name == "One-way ANOVA" else None
            labels = list(groups)
            info["Tukey HSD" if post else "Mann-Whitney Bonferroni"] = {
                f"{a} vs {b}": float(
                    post.pvalue[labels.index(a), labels.index(b)]
                    if post
                    else min(
                        1, stats.mannwhitneyu(groups[a], groups[b]).pvalue * len(pairs)
                    )
                )
                for a, b in pairs
            }
        fig = px.box(d.iloc[:5000], x=x, y=y)
    for c in numeric:
        a = d[c].to_numpy()
        info[f"{c} mean (95% t CI)"] = [
            float(a.mean()),
            *map(
                float,
                stats.t.interval(0.95, len(a) - 1, loc=a.mean(), scale=stats.sem(a)),
            ),
        ]
    if hasattr(res, "confidence_interval"):
        info["Effect 95% CI"] = list(map(float, res.confidence_interval()))
    if not math.isfinite(res.pvalue):
        raise ValueError("Undefined result")
    values = dict(info, test=name, statistic=float(res.statistic), p=float(res.pvalue))
    return AnalysisResult(values, df.copy(deep=True)), fig


def chapter(
    info: dict[str, Any],
    audit: pd.DataFrame,
    rag: HybridRAG,
    lake: Lakehouse,
    topic: str = "",
    baseline_columns: list[str] | None = None,
) -> bytes:
    if not isinstance(info, AnalysisResult):
        raise ValueError("Pass the original result from analyze()")
    df = info.frame
    x, y = info["variables"]
    if "Group descriptives" in info and pd.api.types.is_numeric_dtype(df[x]):
        x, y = y, x
    doc = Document()
    doc.add_heading("Methods and results", 0)
    doc.add_heading("Statistical methods", 1)
    doc.add_paragraph(
        f"Exploratory independent-observation analysis using {info['test']}. Complete cases only. Two-sided where applicable, α = .05. Shapiro–Wilk screens full numeric samples. Its p-value is approximate and may be inaccurate above 5,000 observations. Levene screens multi-group variance equality. Sparse contingency tables use Fisher inference. Cleaning log entries: {len(audit)}. IQR flags retained."
    )
    selected = demographics(df) if baseline_columns is None else baseline_columns
    baseline(
        doc,
        df,
        [c for c in selected if c != y],
        x if "Group descriptives" in info else None,
    )
    doc.add_heading("Results", 1)
    relation = (
        "a difference across groups"
        if "Group descriptives" in info
        else "an association"
    )
    evidence = "provided evidence for" if info["p"] < 0.05 else "did not establish"
    ptext = f"P = {info['p']:.6g}" if info["p"] else "P below machine precision"
    details = ""
    if "Group descriptives" in info:
        rows = info["Group descriptives"]
        if info["test"] in ("Mann-Whitney U", "Kruskal-Wallis"):
            details = (
                f" Median {y} by group was "
                + ", ".join(
                    f"{median:.3g} in {g} (n = {n})" for g, n, mean, sd, median in rows
                )
                + "."
            )
        else:
            details = (
                f" Mean (SD) {y} was "
                + ", ".join(
                    f"{mean:.3g} ({sd:.3g}) in {g} (n = {n})"
                    for g, n, mean, sd, median in rows
                )
                + "."
            )
    if "Effect 95% CI" in info:
        low, high = info["Effect 95% CI"]
        measure = (
            "mean difference (first minus second group)"
            if info["test"] == "Welch t"
            else "correlation coefficient"
        )
        details += f" The 95% confidence interval for the {measure} was {low:.4g} to {high:.4g}."
    doc.add_paragraph(
        f"Of {len(df)} records, {info['n']} were available for analysis of {y} and {x} ({info['excluded']} excluded for missing values).{details} The {info['test']} test {evidence} {relation} (statistic = {info['statistic']:.5g}, {ptext}). Baseline characteristics are summarized in Table 1."
    )
    if info.get("Shapiro–Wilk"):
        doc.add_heading("Shapiro–Wilk normality", 2)
        normal_table = doc.add_table(rows=0, cols=4)
        normal_table.style = "Light Shading Accent 1"
        for row in [
            ("Sample", "n", "W", "P"),
            *(entry.values() for entry in info["Shapiro–Wilk"]),
        ]:
            for cell, value in zip(normal_table.add_row().cells, row):
                cell.text = str(value)
    else:
        doc.add_paragraph("Categorical analysis. Normality testing does not apply.")
    figures(doc, df[[x, y]].dropna(), x, y)
    if "Group descriptives" in info:
        doc.add_heading("Summary by group", 1)
        summary = doc.add_table(rows=0, cols=5)
        summary.style = "Light Shading Accent 1"
        for row in [
            ("Group", "n", "Mean", "SD", "Median"),
            *info["Group descriptives"],
        ]:
            for cell, val in zip(summary.add_row().cells, row):
                cell.text = f"{val:.3f}" if isinstance(val, float) else str(val)
    doc.add_heading("Table 2. Analysis and diagnostics", 1)
    t = doc.add_table(rows=0, cols=2)
    t.style = "Light Shading Accent 1"
    for k, v in [("Measure", "Estimate"), *info.items()]:
        if k in ("Group descriptives", "Shapiro p", "Shapiro–Wilk"):
            continue
        a, b = t.add_row().cells
        a.text = str(k)
        b.text = str(v)
    doc.add_paragraph(
        f"At the prespecified .05 threshold the test {'rejects' if info['p'] < 0.05 else 'does not reject'} the null hypothesis. Check independence, coding, linearity, missingness and multiplicity before interpretation. Mean intervals are descriptive approximations."
    )
    doc.add_heading("Related PubMed records for verification", 1)
    refs = [
        c
        for c, lex, _ in rag.ranks(
            topic or " ".join(info["variables"]), domain="PubMed"
        )
        if lex and c.source_id.startswith("https://pubmed.ncbi.nlm.nih.gov/")
    ][:3]
    if not refs:
        doc.add_paragraph("No indexed records matched.")
    if refs:
        citations = ", ".join(str(i) for i in range(1, len(refs) + 1))
        doc.add_paragraph(
            f"Background records identified by keyword search [{citations}]. These records do not validate the cohort results."
        )
    for i, r in enumerate(refs, 1):
        doc.add_paragraph(f"{i}. {r.excerpt.splitlines()[0][:200]}. {r.source_id}")
    buf = io.BytesIO()
    doc.save(buf)
    lake.add(
        "clinical_audits", info["test"], f"n={info['n']}, log entries={len(audit)}"
    )
    return buf.getvalue()


def abg(
    ph: float,
    co2: float,
    hco3: float,
    na: float | None = None,
    cl: float | None = None,
    albumin: float | None = None,
) -> dict[str, Any]:
    if not (6 < ph < 8 and 0 < co2 < 300 and 0 < hco3 < 100):
        raise ValueError("Check ABG units")
    result: dict[str, Any] = {
        "Use": "Educational arithmetic only. Verify independently.",
        "1 pH": "acidemia"
        if ph < 7.35
        else "alkalemia"
        if ph > 7.45
        else "within range",
    }
    result["2 contributors"] = [
        label
        for rule, label in [
            (co2 > 45, "respiratory acidifying"),
            (co2 < 35, "respiratory alkalinizing"),
            (hco3 < 22, "metabolic acidifying"),
            (hco3 > 26, "metabolic alkalinizing"),
        ]
        if rule
    ]
    result["3 compensation"] = "Winter applies only in primary metabolic acidosis"
    if hco3 < 22:
        low = 1.5 * hco3 + 6
        result["Winter expected PaCO2 mmHg if primary metabolic acidosis"] = [
            low,
            low + 4,
        ]
        result["observed"] = (
            "below" if co2 < low else "above" if co2 > low + 4 else "within"
        )
    if None not in (na, cl, albumin):
        if not (0 < na < 250 and 0 < cl < 200 and 0 < albumin < 10):
            raise ValueError("Check electrolytes or albumin")
        result["corrected AG"] = na - cl - hco3 + 2.5 * (4 - albumin)
    return result


def pump(dose_mcg_kg_min: float, kg: float, mg: float, final_ml: float) -> float:
    if not all(math.isfinite(v) and v > 0 for v in (dose_mcg_kg_min, kg, mg, final_ml)):
        raise ValueError("Positive finite inputs required")
    return dose_mcg_kg_min * kg * 60 * final_ml / (mg * 1000)
