"""
report_generator.py — PDF and Excel report generation
"""
import csv, json
from pathlib import Path
from datetime import datetime
from typing import List

class ReportGenerator:
    """Generate professional PDF/Excel evaluation reports."""

    def generate_excel_report(self, results: List[dict], output_path: str):
        """Multi-sheet Excel report: Summary + Per-student + Question Analysis."""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()

        # ── Sheet 1: Summary ──────────────────────────────────────────────────
        ws1 = wb.active; ws1.title = "Summary"
        headers = ["Name","Roll No","USN","Total Marks","Max Marks",
                   "Percentage","Grade","Evaluated At"]
        hdr_fill = PatternFill("solid", fgColor="1F4E79")
        hdr_font = Font(color="FFFFFF", bold=True, size=11)
        for ci, h in enumerate(headers, 1):
            cell = ws1.cell(1, ci, h)
            cell.fill = hdr_fill; cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center")

        grade_colors = {"A+":"2ECC71","A":"27AE60","B":"F39C12",
                        "C":"E67E22","F":"E74C3C"}
        for ri, r in enumerate(results, 2):
            s = r.get("student", {})
            row = [s.get("name",""), s.get("roll_no",""), s.get("usn",""),
                   r.get("total_marks",0), r.get("max_total",0),
                   r.get("percentage",0), r.get("grade","F"),
                   r.get("evaluated_at","")]
            for ci, val in enumerate(row, 1):
                cell = ws1.cell(ri, ci, val)
                if ci == 7:  # Grade
                    clr = grade_colors.get(str(val), "CCCCCC")
                    cell.fill = PatternFill("solid", fgColor=clr)
                    cell.font = Font(bold=True)

        for i, col in enumerate(ws1.columns, 1):
            ws1.column_dimensions[get_column_letter(i)].width = 18

        # ── Sheet 2: Question Analysis ─────────────────────────────────────────
        ws2 = wb.create_sheet("Question Analysis")
        q_headers = ["Q No","Max Marks","Avg Marks","Avg %","Min Marks","Max Got"]
        for ci, h in enumerate(q_headers, 1):
            cell = ws2.cell(1, ci, h)
            cell.fill = hdr_fill; cell.font = hdr_font

        if results and results[0].get("answers"):
            num_q = len(results[0]["answers"])
            for qi in range(num_q):
                scores = [r["answers"][qi]["marks_awarded"]
                          for r in results if r.get("answers")]
                mm = results[0]["answers"][qi]["max_marks"]
                avg = round(sum(scores)/len(scores), 2) if scores else 0
                row = [qi+1, mm, avg, round(avg/mm*100,1) if mm else 0,
                       min(scores) if scores else 0, max(scores) if scores else 0]
                for ci, val in enumerate(row, 1):
                    ws2.cell(qi+2, ci, val)

        # ── Sheet 3: Detailed Scores ───────────────────────────────────────────
        ws3 = wb.create_sheet("Detailed Scores")
        d_headers = ["Name","Q No","Max","Marks","Pct %","Method","Feedback"]
        for ci, h in enumerate(d_headers, 1):
            cell = ws3.cell(1, ci, h)
            cell.fill = hdr_fill; cell.font = hdr_font
        row_num = 2
        for r in results:
            for ans in r.get("answers", []):
                name = r.get("student", {}).get("name", "")
                row = [name, ans["question_no"], ans["max_marks"],
                       ans["marks_awarded"],
                       round(ans["marks_awarded"]/ans["max_marks"]*100,1),
                       ans.get("method",""), ans.get("llm_feedback","")]
                for ci, val in enumerate(row, 1):
                    ws3.cell(row_num, ci, val)
                row_num += 1

        wb.save(output_path)
        return output_path

    def generate_pdf_report(self, result: dict, output_path: str):
        """Individual student PDF report using ReportLab."""
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                        Paragraph, Spacer)
        from reportlab.lib.units import cm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        doc = SimpleDocTemplate(output_path, pagesize=A4,
                                topMargin=1.5*cm, bottomMargin=1.5*cm)
        styles = getSampleStyleSheet()
        story  = []
        bold   = styles["Heading1"]
        normal = styles["Normal"]

        s = result.get("student", {})
        story.append(Paragraph("Kannada Answer Sheet Evaluation Report", bold))
        story.append(Spacer(1, 0.3*cm))

        # Student info table
        info = [["Name", s.get("name","—")], ["USN", s.get("usn","—")],
                ["Roll No", s.get("roll_no","—")],
                ["Total Marks", f"{result.get('total_marks',0)}/{result.get('max_total',0)}"],
                ["Percentage", f"{result.get('percentage',0)}%"],
                ["Grade", result.get("grade","—")]]
        t = Table(info, colWidths=[5*cm, 10*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,-1),colors.lightblue),
            ("TEXTCOLOR",(0,0),(-1,-1),colors.black),
            ("FONTNAME",(0,0),(0,-1),"Helvetica-Bold"),
            ("GRID",(0,0),(-1,-1),0.5,colors.grey),
            ("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.white,colors.lightgrey])
        ]))
        story.append(t); story.append(Spacer(1, 0.5*cm))

        # Answer breakdown table
        story.append(Paragraph("Answer Breakdown", styles["Heading2"]))
        adata = [["Q","Max","Marks","Pct%","Method","Feedback"]]
        for ans in result.get("answers", []):
            adata.append([
                str(ans["question_no"]), str(ans["max_marks"]),
                str(ans["marks_awarded"]),
                f"{round(ans['marks_awarded']/ans['max_marks']*100,0)}%",
                ans.get("method","—")[:15],
                (ans.get("llm_feedback","")[:50] + "...")
                  if len(ans.get("llm_feedback","")) > 50
                  else ans.get("llm_feedback","—")
            ])
        at = Table(adata, colWidths=[1*cm,1.5*cm,1.5*cm,1.5*cm,3*cm,7*cm])
        at.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#1F4E79")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
            ("GRID",(0,0),(-1,-1),0.3,colors.grey),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.lightgrey]),
            ("FONTSIZE",(0,0),(-1,-1),8),
        ]))
        story.append(at)
        doc.build(story)
        return output_path
