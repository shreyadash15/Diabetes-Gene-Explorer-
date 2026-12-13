"""Accessible, source-attributed PDF reports for Diabetes Gene Explorer."""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)
from reportlab.graphics.shapes import Drawing, Line, Rect, String

NAVY = colors.HexColor("#10243A")
TEAL = colors.HexColor("#168B8C")
PALE = colors.HexColor("#EEF4F6")
INK = colors.HexColor("#263746")
MUTED = colors.HexColor("#60717D")


def _ascii(value: Any) -> str:
    """Normalize database text for dependable use with built-in PDF fonts."""

    text = str(value)
    replacements = {
        "–": "-", "—": "-", "‑": "-", "−": "-", "β": "beta", "α": "alpha",
        "γ": "gamma", "µ": "u", "×": "x", "≥": ">=", "≤": "<=", "’": "'", "“": '"', "”": '"',
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text.encode("ascii", "replace").decode("ascii")


def _display(value: Any) -> str:
    if value is None or value == "":
        return "Unavailable"
    if isinstance(value, float):
        return f"{value:.5g}"
    if isinstance(value, (list, tuple)):
        return "; ".join(_display(item) for item in value)
    return _ascii(value)


def _paragraph(value: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(_display(value)).replace("\n", "<br/>").replace("; ", "; "), style)


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("DGETitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=23, leading=28, textColor=NAVY, spaceAfter=8),
        "subtitle": ParagraphStyle("DGESubtitle", parent=base["Normal"], fontSize=10, leading=14, textColor=MUTED, spaceAfter=14),
        "heading": ParagraphStyle("DGEHeading", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=NAVY, spaceBefore=12, spaceAfter=7, keepWithNext=True),
        "body": ParagraphStyle("DGEBody", parent=base["BodyText"], fontSize=9, leading=13, textColor=INK, spaceAfter=5, splitLongWords=True),
        "small": ParagraphStyle("DGESmall", parent=base["BodyText"], fontSize=7.5, leading=10, textColor=INK, splitLongWords=True),
        "table_header": ParagraphStyle("DGETableHeader", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=7.5, leading=9, textColor=colors.white),
        "table_cell": ParagraphStyle("DGETableCell", parent=base["BodyText"], fontSize=7.2, leading=9, textColor=INK, splitLongWords=True),
        "callout": ParagraphStyle("DGECallout", parent=base["BodyText"], fontSize=8.5, leading=12, textColor=NAVY, backColor=PALE, borderColor=TEAL, borderWidth=0.5, borderPadding=7, spaceBefore=5, spaceAfter=9),
    }


def _header_footer(canvas, document) -> None:
    canvas.saveState()
    width, height = canvas._pagesize
    canvas.setStrokeColor(TEAL)
    canvas.setLineWidth(1.2)
    canvas.line(document.leftMargin, height - 0.48 * inch, width - document.rightMargin, height - 0.48 * inch)
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(NAVY)
    canvas.drawString(document.leftMargin, height - 0.38 * inch, "DIABETES GENE EXPLORER")
    canvas.setStrokeColor(colors.HexColor("#D5DEE3"))
    canvas.setLineWidth(0.5)
    canvas.line(document.leftMargin, 0.55 * inch, width - document.rightMargin, 0.55 * inch)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(document.leftMargin, 0.38 * inch, "Research and education only - not a diagnostic or personal risk report")
    canvas.drawRightString(width - document.rightMargin, 0.38 * inch, f"Page {document.page}")
    canvas.restoreState()


def _document(story: list[Flowable], *, pagesize=letter) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=pagesize, rightMargin=0.65 * inch, leftMargin=0.65 * inch,
        topMargin=0.72 * inch, bottomMargin=0.72 * inch,
        title="Diabetes Gene Explorer Report", author="Diabetes Gene Explorer",
        subject="Educational bioinformatics report with source-attributed evidence",
    )
    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return buffer.getvalue()


def _table(rows: list[list[Any]], styles: dict, *, widths: list[float] | None = None) -> LongTable:
    if not rows:
        rows = [["No records returned"]]
    cooked = []
    for row_index, row in enumerate(rows):
        style = styles["table_header"] if row_index == 0 else styles["table_cell"]
        cooked.append([value if isinstance(value, Flowable) else _paragraph(value, style) for value in row])
    table = LongTable(cooked, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D4DEE3")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def _section(title: str, styles: dict, story: list[Flowable]) -> None:
    story.append(Paragraph(escape(_ascii(title)), styles["heading"]))


def _source_story(sources: dict[str, dict[str, Any]], errors: dict[str, str], styles: dict, story: list[Flowable]) -> None:
    _section("Sources and retrieval", styles, story)
    source_rows: list[list[Any]] = [["Database", "Record", "Retrieved at"]]
    for label, source in sources.items():
        url = source.get("url")
        if url:
            link = Paragraph(f'<link href="{escape(_ascii(url), quote=True)}">{escape(_ascii(label))} record</link><br/><font size="6">{escape(_ascii(url))}</font>', styles["small"])
        else:
            link = "Unavailable"
        source_rows.append([label, link, source.get("retrieved_at")])
    if len(source_rows) == 1:
        source_rows.append(["No source records", "Unavailable", "Unavailable"])
    story.append(_table(source_rows, styles, widths=[1.25 * inch, 3.8 * inch, 1.35 * inch]))
    if errors:
        story.append(Paragraph("<b>Unavailable source results</b>", styles["body"]))
        for source, message in errors.items():
            story.append(_paragraph(f"{source}: {message}", styles["small"]))


def _bar_chart(title: str, labels: list[str], values: list[Any], axis_label: str) -> Drawing | None:
    points = [(str(label), float(value)) for label, value in zip(labels, values) if isinstance(value, (int, float))]
    if not points:
        return None
    width, height = 640, 205
    drawing = Drawing(width, height)
    drawing.add(String(7, height - 16, _ascii(title), fontName="Helvetica-Bold", fontSize=10, fillColor=NAVY))
    left, bottom, top = 56, 43, height - 37
    plot_height = top - bottom
    scale_min = min(0.0, min(value for _, value in points))
    scale_max = max(0.0, max(value for _, value in points))
    span = scale_max - scale_min
    if span == 0:
        scale_max, span = 1.0, 1.0
    else:
        scale_max += span * 0.12
        scale_min -= span * 0.04 if scale_min < 0 else 0.0
        span = scale_max - scale_min
    y_zero = bottom + (0.0 - scale_min) / span * plot_height
    drawing.add(Line(left, y_zero, width - 12, y_zero, strokeColor=MUTED, strokeWidth=0.8))
    drawing.add(String(4, height / 2 - 10, _ascii(axis_label), fontName="Helvetica", fontSize=7, fillColor=MUTED, angle=90))
    for tick in range(5):
        y = bottom + plot_height * tick / 4
        val = scale_min + span * tick / 4
        drawing.add(Line(left, y, width - 12, y, strokeColor=colors.HexColor("#DDE5E9"), strokeWidth=0.35))
        drawing.add(String(left - 5, y - 2, f"{val:.3g}", fontName="Helvetica", fontSize=6.5, fillColor=MUTED, textAnchor="end"))
    slot = (width - left - 20) / len(points)
    bar_width = min(38, slot * 0.56)
    for index, (label, value) in enumerate(points):
        x = left + index * slot + (slot - bar_width) / 2
        y_value = bottom + (value - scale_min) / span * plot_height
        bar_y = min(y_zero, y_value)
        bar_height = abs(y_value - y_zero)
        drawing.add(Rect(x, bar_y, bar_width, bar_height, fillColor=TEAL, strokeColor=None))
        drawing.add(String(x + bar_width / 2, bottom - 12, _ascii(label), fontName="Helvetica", fontSize=7, fillColor=INK, textAnchor="middle"))
        label_y = y_value + 3 if value >= 0 else y_value - 10
        drawing.add(String(x + bar_width / 2, label_y, f"{value:.4g}", fontName="Helvetica", fontSize=6.5, fillColor=NAVY, textAnchor="middle"))
    return drawing


def build_gene_report_pdf(data: dict[str, Any]) -> bytes:
    """Build a readable individual gene report without embedding raw sequences."""

    styles = _styles()
    symbol = _ascii(data.get("symbol", "Gene"))
    generated = _ascii(data.get("generated_at") or datetime.now(timezone.utc).isoformat())
    story: list[Flowable] = [
        Spacer(1, 0.16 * inch),
        Paragraph(f"{escape(symbol)} - Individual Gene Report", styles["title"]),
        Paragraph(f"Generated {escape(generated)} | Organism: Homo sapiens | Project: Diabetes Gene Explorer", styles["subtitle"]),
        Paragraph("Educational and research use only. This report does not diagnose diabetes or estimate an individual's disease risk. Gene-level associations do not establish causation.", styles["callout"]),
    ]
    sources = data.get("sources", {})
    ncbi = (data.get("gene_record") or {})
    ensemb = data.get("ensembl_gene") or {}
    _section("Gene overview", styles, story)
    overview = [
        ["Field", "Retrieved value"],
        ["Official symbol", ncbi.get("symbol") or symbol],
        ["Full name", ncbi.get("full_name")],
        ["NCBI Gene ID", ncbi.get("gene_id")],
        ["Ensembl Gene ID", ensemb.get("gene_id")],
        ["Organism", ncbi.get("organism") or ensemb.get("organism") or "Homo sapiens"],
        ["Chromosome", ensemb.get("chromosome") or ncbi.get("chromosome")],
        ["Genomic coordinates", f"{ensemb.get('start', 'Unavailable')} - {ensemb.get('end', 'Unavailable')}"],
        ["Description", ncbi.get("description") or ensemb.get("biotype")],
    ]
    story.append(_table(overview, styles, widths=[1.65 * inch, 4.75 * inch]))

    context = data.get("context") or {}
    _section("Curated biological context", styles, story)
    story.append(Paragraph("The following explanation is curated locally and is kept separate from retrieved association evidence.", styles["small"]))
    for label, key in (("Function", "function"), ("Diabetes relationship", "relationship"), ("Relevant pathway", "pathway"), ("Evidence note", "evidence_note"), ("Limitation", "limitation")):
        story.append(_paragraph(f"{label}: {context.get(key)}", styles["body"]))

    dna = data.get("dna_analysis") or {}
    dna_meta = data.get("dna_metadata") or {}
    _section("DNA sequence and analysis", styles, story)
    dna_rows = [
        ["Measurement", "Value"],
        ["Sequence type", dna_meta.get("sequence_type", "CDS")],
        ["Transcript / feature ID", dna_meta.get("stable_id")],
        ["Sequence length (nt)", dna.get("sequence_length")],
        ["A / T / G / C counts", "/".join(str((dna.get("nucleotide_counts") or {}).get(base, 0)) for base in ("A", "T", "G", "C")) if dna else None],
        ["GC content (%)", dna.get("gc_percent")],
        ["AT content (%)", dna.get("at_percent")],
        ["A / T / G / C (%)", "/".join(_display((dna.get("nucleotide_percentages") or {}).get(base)) for base in ("A", "T", "G", "C")) if dna else None],
        ["Ambiguous nucleotide count", dna.get("ambiguous_nucleotide_count")],
    ]
    story.append(_table(dna_rows, styles, widths=[2.4 * inch, 4.0 * inch]))
    if dna.get("translation"):
        translation = dna["translation"]
        story.append(_paragraph(f"CDS translation: {translation.get('amino_acid_count_excluding_stop')} amino acids excluding {translation.get('stop_codon_count')} stop codon(s); frame {translation.get('reading_frame')}; table {translation.get('translation_table')}.", styles["body"]))
    for note in dna.get("limitations", []):
        story.append(_paragraph(f"Sequence limitation: {note}", styles["small"]))

    protein = data.get("protein_analysis") or {}
    protein_meta = data.get("protein_metadata") or {}
    _section("Protein record and analysis", styles, story)
    protein_rows = [
        ["Measurement", "Value"],
        ["Protein name", protein_meta.get("protein_name")],
        ["UniProt accession", protein_meta.get("accession")],
        ["Entry type", protein_meta.get("entry_type")],
        ["Organism", protein_meta.get("organism")],
        ["Length (aa)", protein.get("sequence_length")],
        ["Molecular weight (Da)", protein.get("molecular_weight_da")],
        ["Theoretical pI", protein.get("theoretical_isoelectric_point")],
        ["GRAVY", protein.get("gravy")],
        ["Instability index", protein.get("instability_index")],
    ]
    story.append(_table(protein_rows, styles, widths=[2.4 * inch, 4.0 * inch]))
    story.append(_paragraph("Protein properties are computed estimates from the retrieved amino acid sequence, not experimentally measured values.", styles["small"]))
    composition = protein.get("amino_acid_counts") or {}
    composition_percentages = protein.get("amino_acid_percentages") or {}
    nonstandard = protein.get("nonstandard_residue_counts") or {}
    nonstandard_percentages = protein.get("nonstandard_residue_percentages") or {}
    residue_names = list(composition) + list(nonstandard)
    if residue_names:
        comp_rows = [["Residue", "Count", "%", "Residue", "Count", "%"]]
        midpoint = (len(residue_names) + 1) // 2
        left_residues, right_residues = residue_names[:midpoint], residue_names[midpoint:]
        for index in range(midpoint):
            left = left_residues[index]
            right = right_residues[index] if index < len(right_residues) else ""
            comp_rows.append([
                left, composition.get(left, nonstandard.get(left, 0)), _display(composition_percentages.get(left, nonstandard_percentages.get(left))),
                right, composition.get(right, nonstandard.get(right, 0)) if right else "",
                _display(composition_percentages.get(right, nonstandard_percentages.get(right))) if right else "",
            ])
        _section("Amino acid composition", styles, story)
        story.append(_table(comp_rows, styles, widths=[0.8 * inch, 0.85 * inch, 0.85 * inch, 0.8 * inch, 0.85 * inch, 0.85 * inch]))
    for comment in protein_meta.get("function_comments", []):
        story.append(_paragraph(f"UniProt function annotation: {comment}", styles["small"]))
    for note in protein.get("limitations", []):
        story.append(_paragraph(f"Protein limitation: {note}", styles["small"]))

    gwas_rows = data.get("gwas_associations", [])
    _section("GWAS Catalog evidence", styles, story)
    if gwas_rows:
        table_rows = [["Trait and subtype", "P-value", "Effect estimate", "Sample size", "Ancestry", "Study / PMID"]]
        for row in gwas_rows:
            study_ref = "/".join(str(value) for value in (row.get("study_accession"), row.get("pubmed_id")) if value) or "Unavailable"
            effect = "; ".join(f"{label}: {_display(row.get(key))}" for label, key in (("OR", "odds_ratio"), ("Beta", "beta")) if row.get(key) not in (None, "")) or "Unavailable"
            table_rows.append([f"{row.get('trait')} / {row.get('subtype')}", row.get("p_value"), effect, row.get("sample_size"), row.get("ancestry"), study_ref])
        story.append(_table(table_rows, styles, widths=[1.6 * inch, 0.68 * inch, 1.15 * inch, 1.05 * inch, 1.05 * inch, 1.0 * inch]))
    else:
        story.append(Paragraph("No diabetes-related GWAS rows were available in the retrieved Catalog page.", styles["body"]))

    ot_rows = data.get("opentarget_associations", [])
    _section("Open Targets evidence", styles, story)
    if ot_rows:
        rows = [["Disease / trait", "Subtype", "Platform score", "Evidence sources"]]
        rows.extend([[row.get("trait"), row.get("subtype"), row.get("association_score"), row.get("supporting_sources")] for row in ot_rows])
        story.append(_table(rows, styles, widths=[2.0 * inch, 1.4 * inch, 1.1 * inch, 2.05 * inch]))
        story.append(_paragraph("Open Targets association scores are platform evidence summaries, not individual disease probabilities.", styles["small"]))
    else:
        story.append(Paragraph("No diabetes-related Open Targets rows were available in the retrieved page.", styles["body"]))

    clinvar_rows = data.get("clinvar_variants", [])
    _section("ClinVar variant records", styles, story)
    if clinvar_rows:
        rows = [["Variant", "Condition", "Significance", "Review status", "Protein change"]]
        rows.extend([[row.get("variant"), row.get("conditions"), row.get("clinical_significance"), row.get("review_status"), row.get("protein_change")] for row in clinvar_rows])
        story.append(_table(rows, styles, widths=[1.65 * inch, 1.55 * inch, 1.1 * inch, 1.4 * inch, 0.85 * inch]))
        story.append(_paragraph("ClinVar classifications are variant-level. They do not classify every variant in the gene.", styles["small"]))
    else:
        story.append(Paragraph("No diabetes-related ClinVar records were available in the retrieved page.", styles["body"]))

    literature = data.get("literature", [])
    _section("Related PubMed literature", styles, story)
    if literature:
        rows = [["Publication", "Journal / date", "PMID"]]
        rows.extend([[paper.get("title"), f"{paper.get('journal') or 'Unavailable'} / {paper.get('publication_date') or 'Unavailable'}", paper.get("pubmed_id")] for paper in literature])
        story.append(_table(rows, styles, widths=[3.7 * inch, 1.9 * inch, 0.8 * inch]))
        story.append(_paragraph("These are search matches for the gene symbol and diabetes in PubMed; assess each paper before treating it as support for a particular interpretation.", styles["small"]))
    else:
        story.append(Paragraph("No PubMed search matches were retrieved.", styles["body"]))

    _source_story(sources, data.get("errors", {}), styles, story)
    story.append(Spacer(1, 0.12 * inch))
    story.append(Paragraph("Scientific limitations", styles["heading"]))
    story.append(Paragraph("Database coverage changes over time. Association does not by itself demonstrate causation. Missing values are not inferred. This report is for educational and research use, not clinical interpretation.", styles["callout"]))
    return _document(story)


def build_comparative_report_pdf(data: dict[str, Any]) -> bytes:
    """Build a comparative report from a same-sequence-type comparison bundle."""

    styles = _styles()
    generated = _ascii(data.get("retrieved_at") or datetime.now(timezone.utc).isoformat())
    symbols = data.get("genes", [])
    story: list[Flowable] = [
        Spacer(1, 0.16 * inch),
        Paragraph("Comparative Gene Report", styles["title"]),
        Paragraph(f"Generated {escape(generated)} | Genes: {escape(', '.join(map(_ascii, symbols)))}", styles["subtitle"]),
        Paragraph("Educational and research use only. This report does not diagnose diabetes or estimate individual risk. No genes are ranked.", styles["callout"]),
    ]
    story.append(Paragraph(f"DNA measurements use the same sequence type: {escape(_ascii(data.get('sequence_type', 'Unavailable')).upper())}.", styles["body"]))
    measurements = data.get("measurements", [])
    if measurements:
        rows = [["Gene", "DNA length (nt)", "GC (%)", "AT (%)", "A/T/G/C (%)", "Protein accession", "Protein length (aa)", "MW (Da)", "pI", "GRAVY", "Instability"]]
        for row in measurements:
            nucleotide = " / ".join(f"{base}: {_display(row.get(f'{base} (%)'))}" for base in ("A", "T", "G", "C"))
            rows.append([
                row.get("Gene"), row.get("DNA length (nt)"), row.get("GC (%)"), row.get("AT (%)"), nucleotide,
                row.get("Protein accession"), row.get("Protein length (aa)"), row.get("Molecular weight (Da)"),
                row.get("Theoretical pI"), row.get("GRAVY"), row.get("Instability index"),
            ])
        story.append(_table(rows, styles, widths=[0.65 * inch, 0.95 * inch, 0.65 * inch, 0.65 * inch, 1.35 * inch, 1.05 * inch, 0.9 * inch, 1.15 * inch, 0.65 * inch, 0.65 * inch, 0.9 * inch]))
        story.append(_paragraph("Molecular weight, pI, GRAVY, and instability index are sequence-derived estimates. Protein accessions are included because entries can represent different protein sequences.", styles["small"]))
        _section("Comparative charts", styles, story)
        chart_specs = (
            ("DNA length by selected sequence type", "DNA length (nt)", "Nucleotides"),
            ("GC content", "GC (%)", "Percent"),
            ("UniProt protein length", "Protein length (aa)", "Amino acids"),
            ("Estimated protein molecular weight", "Molecular weight (Da)", "Daltons"),
            ("Theoretical isoelectric point", "Theoretical pI", "pH"),
            ("Grand average of hydropathicity", "GRAVY", "GRAVY"),
            ("Instability index estimate", "Instability index", "Index"),
        )
        for title, key, axis in chart_specs:
            chart = _bar_chart(title, [str(row.get("Gene", "")) for row in measurements], [row.get(key) for row in measurements], axis)
            if chart:
                story.append(chart)
                story.append(Spacer(1, 0.08 * inch))

    evidence = data.get("association_evidence", [])
    _section("Diabetes-related association evidence", styles, story)
    if evidence:
        rows = [["Gene", "Source", "Trait", "Subtype", "P-value", "OR", "Beta / score", "Study / PMID"]]
        for item in evidence:
            effect = item.get("Beta") or item.get("Association score (source scale)")
            study = "/".join(str(value) for value in (item.get("Study"), item.get("Publication ID")) if value) or "Unavailable"
            rows.append([item.get("Gene"), item.get("Evidence source"), item.get("Trait"), item.get("Diabetes subtype"), item.get("P-value"), item.get("Odds ratio"), effect, study])
        story.append(_table(rows, styles, widths=[0.8 * inch, 1.2 * inch, 1.9 * inch, 1.4 * inch, 0.75 * inch, 0.75 * inch, 1.1 * inch, 1.5 * inch]))
    else:
        story.append(Paragraph("No diabetes-related association rows were available for the selected genes and active subtype filter.", styles["body"]))

    _section("Curated biological summaries", styles, story)
    for row in measurements:
        story.append(KeepTogether([
            Paragraph(escape(_ascii(row.get("Gene", "Gene"))), styles["body"]),
            _paragraph(f"Function: {row.get('Function')}", styles["small"]),
            _paragraph(f"Diabetes relationship: {row.get('Diabetes relationship')}", styles["small"]),
        ]))
    sources: dict[str, dict[str, Any]] = {}
    for symbol, source in (data.get("source_provenance") or {}).items():
        for key, label in (("gene_source", "Ensembl"), ("dna_source", "Ensembl sequence"), ("protein_source", "UniProtKB"), ("gwas_source", "GWAS Catalog"), ("opentarget_source", "Open Targets")):
            if source.get(key):
                sources[f"{symbol} - {label}"] = {"url": source.get(key), "retrieved_at": source.get(key.replace("_source", "_retrieved_at"))}
    for index, item in enumerate(data.get("association_evidence", []), start=1):
        url = item.get("Source record")
        if url:
            sources[f"{item.get('Gene', 'Gene')} - {item.get('Evidence source', 'Association')} {index}"] = {"url": url, "retrieved_at": item.get("Retrieved at")}
    _source_story(sources, data.get("errors", {}), styles, story)
    story.append(Paragraph("Interpretation and limitations", styles["heading"]))
    story.append(Paragraph("Trait evidence remains associated with its source and gene. These records are not directly comparable across database scoring systems. No combined score or gene ranking is calculated. Missing evidence does not mean no biological relationship exists.", styles["callout"]))
    return _document(story, pagesize=landscape(letter))
