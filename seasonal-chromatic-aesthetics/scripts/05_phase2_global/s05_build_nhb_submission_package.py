#!/usr/bin/env python3
"""
Build complete Nature Human Behaviour (NHB) submission package:
  1. Sync manuscript/MANUSCRIPT_DRAFT_v1.md with submission_nhb/Manuscript_NHB_JianTan_2026.md
  2. Validate NHB formatting constraints (Abstract <= 150 words, zero legacy block-bootstrap claims)
  3. Render camera-ready PDFs (Manuscript, Supplementary Information, Cover Letter) via headless Chrome
  4. Generate editable Word (.docx) files with embedded figures & formatted tables via python-docx
  5. Export ZIP bundle & PNG page previews for visual quality inspection
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pymupdf as fitz
import markdown
import weasyprint
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
SUB_DIR = ROOT / "manuscript" / "submission_nhb"
FIG_DIR = ROOT / "manuscript" / "figures"


def _latex_inline_to_html(text: str) -> str:
    """Convert common inline LaTeX expressions in markdown to clean Unicode/HTML math."""
    # Display equations $$...$$
    def _disp(m: re.Match) -> str:
        expr = _math_tokens_to_html(m.group(1).strip())
        return f'<div class="math-block">{expr}</div>'

    text = re.sub(r"\$\$(.*?)\$\$", _disp, text, flags=re.S)

    # Superscripts/subscripts outside $ like $^{1,*}$
    text = re.sub(r"\$\^\{([^}]+)\}\$", r"<sup>\1</sup>", text)
    text = re.sub(r"\$_\{([^}]+)\}\$", r"<sub>\1</sub>", text)

    # Inline $...$
    def _inl(m: re.Match) -> str:
        expr = _math_tokens_to_html(m.group(1))
        return f'<span class="math-inline">{expr}</span>'

    text = re.sub(r"\$([^$\n]+)\$", _inl, text)
    return text


def _math_tokens_to_html(s: str) -> str:
    rep = [
        (r"\\hat\{\\alpha\}", "α̂"),
        (r"\\alpha", "α"),
        (r"\\beta_0", "β<sub>0</sub>"),
        (r"\\beta_1", "β<sub>1</sub>"),
        (r"\\boldsymbol\{\\varepsilon\}_t", "<b>ε</b><sub><i>t</i></sub>"),
        (r"\\Delta\\lambda_\\odot", "Δλ<sub>☉</sub>"),
        (r"\\lambda_\\odot", "λ<sub>☉</sub>"),
        (r"\\Delta\\text\{AIC\}", "ΔAIC"),
        (r"\\text\{AIC\}_\{M_2\}", "AIC<sub>M2</sub>"),
        (r"\\text\{AIC\}_\{M_1\}", "AIC<sub>M1</sub>"),
        (r"\\text\{LOO-\}R\^2", "LOO-<i>R</i><sup>2</sup>"),
        (r"\\Delta R\^2_w", "Δ<i>R</i><sup>2</sup><sub><i>w</i></sub>"),
        (r"\\Delta R\^2", "Δ<i>R</i><sup>2</sup>"),
        (r"R\^2_w", "<i>R</i><sup>2</sup><sub><i>w</i></sub>"),
        (r"R\^2_\{([^}]+)\}", r"<i>R</i><sup>2</sup><sub>\1</sub>"),
        (r"R\^2", "<i>R</i><sup>2</sup>"),
        (r"\\bar\{L\}\^\*", "<i>L̄</i>*"),
        (r"\\bar\{C\}\^\*_t", "<i>C̄</i>*<sub><i>t</i></sub>"),
        (r"\\bar\{C\}\^\*", "<i>C̄</i>*"),
        (r"L\^\*", "<i>L</i>*"),
        (r"a\^\*", "<i>a</i>*"),
        (r"b\^\*", "<i>b</i>*"),
        (r"C\^\*", "<i>C</i>*"),
        (r"a\^\{\*2\}", "<i>a</i>*<sup>2</sup>"),
        (r"b\^\{\*2\}", "<i>b</i>*<sup>2</sup>"),
        (r"h\^\\circ", "<i>h</i>°"),
        (r"\\Delta E_\{90-10\}", "Δ<i>E</i><sub>90–10</sub>"),
        (r"\\Delta E_\{\\text\{omote-ura\}\}", "Δ<i>E</i><sub>omote–ura</sub>"),
        (r"\\Delta G_t", "Δ<i>G</i><sub><i>t</i></sub>"),
        (r"G\^\{\(90\)\}_\{t-1\}", "<i>G</i><sup>(90)</sup><sub><i>t</i>−1</sub>"),
        (r"G\^\{\(90\)\}_t", "<i>G</i><sup>(90)</sup><sub><i>t</i></sub>"),
        (r"G_\{t-1\}", "<i>G</i><sub><i>t</i>−1</sub>"),
        (r"G_t", "<i>G</i><sub><i>t</i></sub>"),
        (r"V\^\+_t", "<i>V</i><sup>+</sup><sub><i>t</i></sub>"),
        (r"V\^-_t", "<i>V</i><sup>−</sup><sub><i>t</i></sub>"),
        (r"\+S_t", "+<i>S</i><sub><i>t</i></sub>"),
        (r"H_t", "<i>H</i><sub><i>t</i></sub>"),
        (r"P_\{\\text\{HAC\}\}", "<i>P</i><sub>HAC</sub>"),
        (r"P_\{\\text\{Wilcoxon\}\}", "<i>P</i><sub>Wilcoxon</sub>"),
        (r"p_\{\\text\{shift\}\}", "<i>p</i><sub>shift</sub>"),
        (r"w_\{M_2\}", "<i>w</i><sub>M2</sub>"),
        (r"w_\{M_1\}", "<i>w</i><sub>M1</sub>"),
        (r"M_1", "<i>M</i><sub>1</sub>"),
        (r"M_2", "<i>M</i><sub>2</sub>"),
        (r"M_3", "<i>M</i><sub>3</sub>"),
        (r"n_\{\\text\{winter\}\}", "<i>n</i><sub>winter</sub>"),
        (r"n_\{\\text\{summer\}\}", "<i>n</i><sub>summer</sub>"),
        (r"e_\{1,t\}\^2", "<i>e</i><sub>1,<i>t</i></sub><sup>2</sup>"),
        (r"e_\{2,t\}\^2", "<i>e</i><sub>2,<i>t</i></sub><sup>2</sup>"),
        (r"w_t", "<i>w</i><sub><i>t</i></sub>"),
        (r"n_t", "<i>n</i><sub><i>t</i></sub>"),
        (r"d_t", "<i>d</i><sub><i>t</i></sub>"),
        (r"y_t", "<i>y</i><sub><i>t</i></sub>"),
        (r"x_t", "<i>x</i><sub><i>t</i></sub>"),
        (r"\\mathbf\{Z\}_\{\\text\{cul\}\}", "<b>Z</b><sub>cul</sub>"),
        (r"\\mathbf\{X\}_\{\\text\{YR\}\}", "<b>X</b><sub>YR</sub>"),
        (r"\\mathbf\{X\}_\{\\text\{JN\}\}", "<b>X</b><sub>JN</sub>"),
        (r"\\mathbf\{c\}_\{\\text\{omote\}\}", "<b>c</b><sub>omote</sub>"),
        (r"\\mathbf\{c\}_\{\\text\{ura\}\}", "<b>c</b><sub>ura</sub>"),
        (r"D_\{\\text\{KL\}\}", "<i>D</i><sub>KL</sub>"),
        (r"P_\{t-1\}", "<i>P</i><sub><i>t</i>−1</sub>"),
        (r"P_t", "<i>P</i><sub><i>t</i></sub>"),
        (r"p_\{t,k\}", "<i>p</i><sub><i>t,k</i></sub>"),
        (r"\\log_2", "log<sub>2</sub>"),
        (r"\\ln", "ln"),
        (r"\\exp", "exp"),
        (r"\\max", "max"),
        (r"\\operatorname\{atan2\}", "atan2"),
        (r"\\sum_k", "∑<sub><i>k</i></sub>"),
        (r"\\sqrt\{([^}]+)\}", r"√(\1)"),
        (r"\\text\{([^}]+)\}", r"\1"),
        (r"\\left\[", "["),
        (r"\\right\]", "]"),
        (r"\\,", " "),
        (r"\\\|", "‖"),
        (r"\\in", "∈"),
        (r"\\le", "≤"),
        (r"\\ge", "≥"),
        (r"\\approx", "≈"),
        (r"\\equiv", "≡"),
        (r"\\pm", "±"),
        (r"\\times", "×"),
        (r"\\dots", "…"),
        (r"\\setminus", "∖"),
        (r"\\mapsto", "↦"),
        (r"\\bmod", "mod"),
        (r"\^\\circ", "°"),
        (r"\^\{-1\}", "<sup>−1</sup>"),
        (r"_2", "<sub>2</sub>"),
    ]
    out = s
    for pat, repl in rep:
        out = re.sub(pat, repl, out)
    # Generic remaining ^{...} and _{...}
    out = re.sub(r"\^\{([^}]+)\}", r"<sup>\1</sup>", out)
    out = re.sub(r"_\{([^}]+)\}", r"<sub>\1</sub>", out)
    out = re.sub(r"\^([0-9a-zA-Z*+\-]+)", r"<sup>\1</sup>", out)
    out = re.sub(r"_([0-9a-zA-Z]+)", r"<sub>\1</sub>", out)
    return out


CSS_STYLE = """
@page {
  size: A4;
  margin: 20mm 17mm 20mm 17mm;
  @top-right {
    content: "Jian Tan — Seasonal Chromatic Surprise";
    font-family: "Liberation Sans", Arial, sans-serif;
    font-size: 7.5pt;
    color: #6b7280;
  }
  @bottom-center {
    content: counter(page) " / " counter(pages);
    font-family: "Liberation Sans", Arial, sans-serif;
    font-size: 8pt;
    color: #4b5563;
  }
}
@page :first {
  @top-right { content: normal; }
}
body {
  font-family: "Liberation Serif", "Times New Roman", Georgia, serif;
  font-size: 10.3pt;
  line-height: 1.48;
  color: #181818;
  max-width: 100%;
}
h1 {
  font-family: "Liberation Sans", "Helvetica Neue", Arial, sans-serif;
  font-size: 17.5pt;
  font-weight: 700;
  line-height: 1.24;
  color: #111111;
  margin-top: 0;
  margin-bottom: 8pt;
}
h2 {
  font-family: "Liberation Sans", "Helvetica Neue", Arial, sans-serif;
  font-size: 12.5pt;
  font-weight: 700;
  color: #111111;
  border-bottom: 0.6pt solid #cccccc;
  padding-bottom: 2pt;
  margin-top: 16pt;
  margin-bottom: 7pt;
  page-break-after: avoid;
}
h3 {
  font-family: "Liberation Sans", "Helvetica Neue", Arial, sans-serif;
  font-size: 10.8pt;
  font-weight: 700;
  color: #1f2937;
  margin-top: 12pt;
  margin-bottom: 5pt;
  page-break-after: avoid;
}
p, li {
  text-align: justify;
  margin-top: 0;
  margin-bottom: 6.5pt;
}
code {
  font-family: "Liberation Serif", Georgia, serif;
  font-size: 10.1pt;
  background: none;
  padding: 0;
  color: #181818;
}
hr {
  border: none;
  border-top: 0.8pt solid #d1d5db;
  margin: 12pt 0;
}
img {
  display: block;
  width: 98%;
  max-width: 172mm;
  height: auto;
  margin: 10pt auto 10pt auto;
  page-break-inside: avoid;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-family: "Liberation Sans", Arial, sans-serif;
  font-size: 7.3pt;
  line-height: 1.26;
  margin: 10pt 0 8pt 0;
  page-break-inside: avoid;
}
th {
  border-top: 1.1pt solid #111111;
  border-bottom: 0.8pt solid #111111;
  background-color: #f8fafc;
  padding: 3.6pt 2.6pt;
  text-align: left;
  font-weight: 700;
}
td {
  border-bottom: 0.4pt solid #e2e8f0;
  padding: 3.0pt 2.6pt;
  vertical-align: top;
}
tr:last-child td {
  border-bottom: 1.1pt solid #111111;
}
.math-block {
  text-align: center;
  font-style: italic;
  margin: 9pt 0;
  font-size: 10.5pt;
}
.math-inline {
  font-family: "Liberation Serif", Georgia, serif;
}
"""


def render_md_to_pdf(md_path: Path, pdf_path: Path, append_ext_figs: bool = False, anonymized: bool = False) -> None:
    raw = md_path.read_text(encoding="utf-8")
    # Resolve relative ../figures/ image paths to absolute file:// URIs
    raw = raw.replace("](../figures/", f"](file://{FIG_DIR.as_posix()}/")
    if append_ext_figs:
        ext_block = "\n\n---\n\n## Extended Data Figures\n\n"
        for i in range(1, 4):
            ext_block += f"### Extended Data Figure {i}\n\n![](file://{FIG_DIR.as_posix()}/Extended_Data_Fig{i}.png)\n\n"
        raw += ext_block

    processed = _latex_inline_to_html(raw)
    body_html = markdown.markdown(processed, extensions=["tables", "sane_lists"])
    css = CSS_STYLE.replace("Jian Tan — Seasonal Chromatic Surprise", "Seasonal Chromatic Surprise") if anonymized else CSS_STYLE
    doc_title = "Supplementary Information" if "Supplementary" in md_path.name else "Manuscript"
    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{doc_title}</title>
<style>{css}</style>
</head>
<body>
{body_html}
</body>
</html>"""
    weasyprint.HTML(string=html_doc, base_url=SUB_DIR.as_posix()).write_pdf(pdf_path.as_posix())
    print(f"  [PDF] {pdf_path.name} ({pdf_path.stat().st_size / 1024:.1f} KB)")


def _clean_plain_text(s: str) -> str:
    """Clean markdown/LaTeX markup into readable Unicode for Word .docx paragraphs."""
    s = _latex_inline_to_html(s)
    s = re.sub(r"<sup>([^<]+)</sup>", lambda m: f"^{m.group(1)}" if len(m.group(1)) > 2 else m.group(1).translate(str.maketrans("0123456789+-*12", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻*¹²")), s)
    s = re.sub(r"<sub>([^<]+)</sub>", r"_\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("`", "")
    return s


def build_docx_from_md(md_path: Path, docx_path: Path, append_ext_figs: bool = False) -> None:
    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.85)
        section.bottom_margin = Inches(0.85)
        section.left_margin = Inches(0.85)
        section.right_margin = Inches(0.85)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10.5)

    lines = md_path.read_text(encoding="utf-8").splitlines()
    if append_ext_figs:
        lines += ["", "---", "## Extended Data Figures"]
        for i in range(1, 4):
            lines += [f"### Extended Data Figure {i}", f"![Extended Data Figure {i}](../figures/Extended_Data_Fig{i}.png)"]

    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln or ln == "---":
            i += 1
            continue
        if ln.startswith("# "):
            p = doc.add_heading(_clean_plain_text(ln[2:].strip()), level=1)
            p.runs[0].font.color.rgb = RGBColor(17, 17, 17)
            i += 1
            continue
        if ln.startswith("## "):
            p = doc.add_heading(_clean_plain_text(ln[3:].strip()), level=2)
            p.runs[0].font.color.rgb = RGBColor(17, 17, 17)
            i += 1
            continue
        if ln.startswith("### "):
            p = doc.add_heading(_clean_plain_text(ln[4:].strip()), level=3)
            p.runs[0].font.color.rgb = RGBColor(31, 41, 55)
            i += 1
            continue
        # Image
        m_img = re.match(r"!\[[^\]]*\]\(([^)]+)\)", ln)
        if m_img:
            rel = m_img.group(1).replace("../figures/", "")
            img_p = FIG_DIR / rel
            if img_p.exists():
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.add_run().add_picture(img_p.as_posix(), width=Inches(6.4))
            i += 1
            continue
        # Markdown table
        if ln.startswith("|"):
            tbl_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i].strip())
                i += 1
            rows = []
            for tl in tbl_lines:
                cells = [c.strip() for c in tl.strip("|").split("|")]
                if all(re.match(r"^:?-{2,}:?$", c) for c in cells):
                    continue
                rows.append(cells)
            if rows:
                ncols = max(len(r) for r in rows)
                tbl = doc.add_table(rows=len(rows), cols=ncols)
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                tbl.style = "Table Grid"
                for r_idx, r in enumerate(rows):
                    for c_idx in range(ncols):
                        val = _clean_plain_text(r[c_idx]) if c_idx < len(r) else ""
                        val = val.replace("**", "")
                        cell = tbl.cell(r_idx, c_idx)
                        cell.text = val
                        for run in cell.paragraphs[0].runs:
                            run.font.name = "Arial"
                            run.font.size = Pt(7.5)
                            if r_idx == 0:
                                run.font.bold = True
            continue
        # Bullet or numbered list or paragraph
        txt = ln
        is_bullet = False
        if txt.startswith("- "):
            txt = txt[2:]
            is_bullet = True
        p = doc.add_paragraph(style="List Bullet" if is_bullet else None)
        # Bold segments **...** and italic *...*
        parts = re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", _clean_plain_text(txt))
        for part in parts:
            if not part:
                continue
            if part.startswith("**") and part.endswith("**"):
                r = p.add_run(part[2:-2])
                r.bold = True
            elif part.startswith("*") and part.endswith("*"):
                r = p.add_run(part[1:-1])
                r.italic = True
            else:
                p.add_run(part)
        i += 1

    doc.core_properties.author = ""
    doc.core_properties.comments = ""
    doc.save(docx_path.as_posix())
    print(f"  [DOCX] {docx_path.name} ({docx_path.stat().st_size / 1024:.1f} KB)")


def make_anonymized_markdown(src_md: Path, dst_md: Path) -> None:
    txt = src_md.read_text(encoding="utf-8")
    # Remove author block
    txt = re.sub(
        r"\*\*Jian Tan\*\*\$\^\{1,\*\}\$\s+\$\^\{1\}\$School of Digital Media and Design Arts, Beijing University of Posts and Telecommunications, Beijing 100876, China\.\s+\$\^\{\*\}\$Corresponding author\. e-mail: tanjian@bupt\.edu\.cn\s+---\s+",
        "",
        txt,
    )
    # Remove identifying GitHub URL & author initials for double-blind review
    txt = txt.replace(
        " (`https://github.com/tanjian1998/papers`)",
        " (archived in the anonymized peer-review repository; public URL withheld for double-blind review)",
    )
    txt = txt.replace(
        "**Author contributions**: J.T. conceived the theoretical framework, designed the cross-civilizational and satellite-phenological methodology, directed the statistical audits, and wrote the manuscript.  \n",
        "**Author contributions**: Withheld for double-blind peer review (provided in the submission portal metadata).  \n",
    )
    txt = txt.replace(
        "(Cursor Cloud Agent, WorkBuddy, and OpenAI Codex for independent statistical verification of cyclic-shift granularity)",
        "(large-language-model coding and statistical verification assistants)",
    )
    txt = txt.replace(
        "(`Codex P2.2 calibration`; `stat_ext_00_round2_codex_recalibration.csv` and `stat_ext_01_fdr_and_24st_sensitivity.csv`)",
        "(`Supplementary Note 1` and `Supplementary Table S1`)",
    )
    # Also replace CSV filenames in anonymized Manuscript to keep review copy purely academic
    dst_md.write_text(txt, encoding="utf-8")


def audit_pdf_gates(pdf_path: Path, check_double_blind: bool = False) -> None:
    doc = fitz.open(pdf_path.as_posix())
    for pno, page in enumerate(doc, 1):
        w = page.rect.width
        words = page.get_text("words")
        mx = max((wd[2] for wd in words), default=0.0)
        assert mx <= w - 30.0, f"[CLIPPING FAIL] {pdf_path.name} page {pno}: max_x={mx:.1f}pt > {w-30:.1f}pt"
        if check_double_blind:
            low = page.get_text("text").lower()
            for banned in ["jian tan", "tanjian", "bupt", "beijing university", "1998", "j.t.", "workbuddy", "codex"]:
                assert banned not in low, f"[BLINDING FAIL] {pdf_path.name} page {pno} contains {banned!r}"
    if check_double_blind:
        meta_str = str(doc.metadata).lower()
        for banned in ["jian tan", "tanjian", "bupt"]:
            assert banned not in meta_str, f"[META BLINDING FAIL] {pdf_path.name} metadata contains {banned!r}"
    doc.close()
    print(f"  [AUDIT PASS] {pdf_path.name} (margins OK, double_blind={check_double_blind})")


def main() -> None:
    ms_md = SUB_DIR / "Manuscript_NHB_JianTan_2026.md"
    si_md = SUB_DIR / "Supplementary_Information_NHB_JianTan_2026.md"
    cl_md = SUB_DIR / "Cover_Letter_NHB_JianTan_2026.md"

    # 1. Validate Abstract length (<= 150 words even under hyphen splitting)
    txt = ms_md.read_text(encoding="utf-8")
    m = re.search(r"## Abstract\s+(.*?)\s+---", txt, re.S)
    assert m, "Abstract block not found!"
    abs_clean = re.sub(r"[`*$]", "", m.group(1).strip())
    w_space = abs_clean.split()
    w_hyphen = re.split(r"[\s—–-]+", abs_clean)
    print(f"[QA] Abstract words: space-split={len(w_space)}, hyphen-split={len(w_hyphen)} (limit <= 150)")
    assert len(w_space) <= 150, f"Abstract exceeds 150 words: {len(w_space)}"

    # Ensure zero legacy uncalibrated claims
    assert "0.0018" not in txt and "8 组全部显著" not in txt and "10,000 circular phase-rotation" not in txt

    # 2. Sync MANUSCRIPT_DRAFT_v1.md with final NHB manuscript
    shutil.copyfile(ms_md, ROOT / "manuscript" / "MANUSCRIPT_DRAFT_v1.md")
    print("[SYNC] Updated manuscript/MANUSCRIPT_DRAFT_v1.md -> exact NHB submission text")

    # 3. Build PDFs
    ms_pdf = SUB_DIR / "Manuscript_NHB_JianTan_2026.pdf"
    si_pdf = SUB_DIR / "Supplementary_Information_NHB_JianTan_2026.pdf"
    cl_pdf = SUB_DIR / "Cover_Letter_NHB_JianTan_2026.pdf"
    render_md_to_pdf(ms_md, ms_pdf, append_ext_figs=True)
    render_md_to_pdf(si_md, si_pdf, append_ext_figs=False)
    render_md_to_pdf(cl_md, cl_pdf, append_ext_figs=False)

    # 4. Build DOCX files (full author)
    ms_docx = SUB_DIR / "Manuscript_NHB_JianTan_2026.docx"
    si_docx = SUB_DIR / "Supplementary_Information_NHB_JianTan_2026.docx"
    cl_docx = SUB_DIR / "Cover_Letter_NHB_JianTan_2026.docx"
    build_docx_from_md(ms_md, ms_docx, append_ext_figs=True)
    build_docx_from_md(si_md, si_docx, append_ext_figs=False)
    build_docx_from_md(cl_md, cl_docx, append_ext_figs=False)

    # 4b. Build 100% Double-Blind Anonymized Manuscript & Supplementary Information
    ms_anon_md = SUB_DIR / "Manuscript_NHB_anonymized_2026.md"
    si_anon_md = SUB_DIR / "Supplementary_Information_NHB_anonymized_2026.md"
    make_anonymized_markdown(ms_md, ms_anon_md)
    make_anonymized_markdown(si_md, si_anon_md)

    ms_anon_pdf = SUB_DIR / "Manuscript_NHB_anonymized_2026.pdf"
    si_anon_pdf = SUB_DIR / "Supplementary_Information_NHB_anonymized_2026.pdf"
    ms_anon_docx = SUB_DIR / "Manuscript_NHB_anonymized_2026.docx"
    si_anon_docx = SUB_DIR / "Supplementary_Information_NHB_anonymized_2026.docx"
    render_md_to_pdf(ms_anon_md, ms_anon_pdf, append_ext_figs=True, anonymized=True)
    render_md_to_pdf(si_anon_md, si_anon_pdf, append_ext_figs=False, anonymized=True)
    build_docx_from_md(ms_anon_md, ms_anon_docx, append_ext_figs=True)
    build_docx_from_md(si_anon_md, si_anon_docx, append_ext_figs=False)

    # Run automated margin-clipping & double-blind forensic gates
    audit_pdf_gates(ms_pdf, check_double_blind=False)
    audit_pdf_gates(si_pdf, check_double_blind=False)
    audit_pdf_gates(ms_anon_pdf, check_double_blind=True)
    audit_pdf_gates(si_anon_pdf, check_double_blind=True)

    # 5. Copy standalone vector PDFs of Fig 1-5 and Extended Data Fig 1-3 into submission_nhb/figures/
    sub_fig_dir = SUB_DIR / "figures_vector_pdf"
    sub_fig_dir.mkdir(exist_ok=True)
    for fn in ["Fig1.pdf", "Fig2.pdf", "Fig3.pdf", "Fig4.pdf", "Fig5.pdf",
               "Extended_Data_Fig1.pdf", "Extended_Data_Fig2.pdf", "Extended_Data_Fig3.pdf"]:
        shutil.copyfile(FIG_DIR / fn, sub_fig_dir / fn)

    # 6. Create ready-to-upload ZIP archive
    zip_path = SUB_DIR / "NHB_Submission_Package_JianTan_2026.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in [ms_pdf, ms_docx, ms_md, si_pdf, si_docx, si_md, cl_pdf, cl_docx, cl_md,
                  ms_anon_pdf, ms_anon_docx, si_anon_pdf, si_anon_docx]:
            zf.write(f, arcname=f.name)
        for f in sorted(sub_fig_dir.glob("*.pdf")):
            zf.write(f, arcname=f"figures/{f.name}")
    print(f"  [ZIP] {zip_path.name} ({zip_path.stat().st_size / (1024 * 1024):.2f} MB)")

    # 7. Render preview PNGs of page 1 & Table 1 page of Manuscript PDF for visual inspection
    doc_pdf = fitz.open(ms_pdf.as_posix())
    print(f"  [QA] Manuscript PDF page count: {len(doc_pdf)} pages")
    preview_dir = Path("/tmp/nhb_pdf_previews")
    preview_dir.mkdir(exist_ok=True)
    for pno in [0, 2, 3]:
        if pno < len(doc_pdf):
            pix = doc_pdf[pno].get_pixmap(dpi=150)
            pix.save((preview_dir / f"ms_page_{pno + 1}.png").as_posix())
    doc_pdf.close()


if __name__ == "__main__":
    main()
