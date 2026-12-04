import os
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

def set_cell_margins(cell, top=100, bottom=100, left=120, right=120):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/><w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/></w:tcMar>')
    tcPr.append(tcMar)

def set_table_borders(table, color="000000", sz="4", val="single"):
    tblPr = table._element.xpath('w:tblPr')
    if tblPr:
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'</w:tblBorders>'
        )
        tblPr[0].append(borders)

def generate_weekly_planning_sheet():
    doc = Document()

    # Set page margins
    for s in doc.sections:
        s.top_margin = Inches(0.6)
        s.bottom_margin = Inches(0.6)
        s.left_margin = Inches(0.65)
        s.right_margin = Inches(0.65)

    # Department Header
    p_header = doc.add_paragraph()
    p_header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_header.paragraph_format.space_after = Pt(2)
    p_header.paragraph_format.line_spacing = 1.15

    lines = [
        ("D. Y. Patil College of Engineering, Akurdi, Pune-44", 13, True),
        ("Department of Information Technology", 12, True),
        ("(Academic Year 2026-27)", 11, False),
        ("Semester - I", 11, True),
        ("Weekly Planning Sheet", 12, True),
        ("Academic Year 2026-27", 10.5, False)
    ]

    for text, size, is_bold in lines:
        run = p_header.add_run(text + "\n")
        run.font.name = 'Times New Roman'
        run.font.size = Pt(size)
        run.font.bold = is_bold
        run.font.color.rgb = RGBColor(0, 0, 0)

    # Project Information Block (clean, no unnecessary boxes)
    p_info = doc.add_paragraph()
    p_info.paragraph_format.space_before = Pt(4)
    p_info.paragraph_format.space_after = Pt(6)
    p_info.paragraph_format.line_spacing = 1.2

    info_items = [
        ("Group No.: ", "16\n"),
        ("Project Title: ", "An Interpretable AI framework for Integrated Dynamic Pricing & Promotion Optimization in Retail\n"),
        ("Project Guide: ", "Mrs. Poonam Bhawke\n"),
        ("Team Members: ", "1. Eshika Wadhwani (BEIT2526A037)    2. Nehal Tiwari (BEIT2526A052)    3. Varsha Matta (BEIT2526A057)")
    ]

    for label, val in info_items:
        r_lbl = p_info.add_run(label)
        r_lbl.font.name = 'Times New Roman'
        r_lbl.font.size = Pt(10)
        r_lbl.font.bold = True
        r_lbl.font.color.rgb = RGBColor(0, 0, 0)

        r_val = p_info.add_run(val)
        r_val.font.name = 'Times New Roman'
        r_val.font.size = Pt(10)
        r_val.font.bold = False
        r_val.font.color.rgb = RGBColor(0, 0, 0)

    # Table: 5 Columns
    headers = ["Week No", "Activity Planned", "Activity Completed Status", "Student Signature", "Guide Signature"]
    table = doc.add_table(rows=13, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table, color="000000", sz="4")

    col_widths = [Inches(0.75), Inches(2.6), Inches(2.6), Inches(0.75), Inches(0.75)]

    # Header Row
    hdr_cells = table.rows[0].cells
    for i, title in enumerate(headers):
        hdr_cells[i].text = title
        hdr_cells[i].width = col_widths[i]
        set_cell_margins(hdr_cells[i], top=100, bottom=100, left=80, right=80)
        p = hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in p.runs:
            run.font.name = 'Times New Roman'
            run.font.size = Pt(10)
            run.font.bold = True
            run.font.color.rgb = RGBColor(0, 0, 0)

    # 12 Weeks tailored to: An Interpretable AI framework for Integrated Dynamic Pricing & Promotion Optimization in Retail
    weeks_data = [
        ("Week 1",
         "Literature review on retail pricing systems and problem formulation on interpretable AI for dynamic pricing and promotions in retail.",
         "Completed: Finalized problem statement: 'An Interpretable AI framework for Integrated Dynamic Pricing & Promotion Optimization in Retail' and defined project scope."),

        ("Week 2",
         "Literature survey on price elasticity of demand, promotion modeling, interpretable machine learning, and constraint satisfaction in retail.",
         "Completed: Reviewed 10-12 IEEE/UGC papers and identified research gaps in black-box dynamic pricing models."),

        ("Week 3",
         "Feasibility study and requirement analysis for retail constraints (Cost, MRP, Max Discount %, Min Margin %, Stock).",
         "Completed: Feasibility study completed; finalized technology stack (React, FastAPI, SQLite, Pandas, Scikit-learn)."),

        ("Week 4",
         "Preparation of Project Synopsis, objectives, scope, and Level 0/1 Data Flow Diagrams (DFD) as per SPPU syllabus.",
         "Completed: Synopsis document prepared and presentation slides ready for Review 1."),

        ("Week 5",
         "Presentation for Project Review 1 (Synopsis Presentation) before departmental review committee.",
         "Completed: Successfully presented Review 1; committee feedback recorded regarding model interpretability and constraint validation."),

        ("Week 6",
         "Requirement elicitation and identification of user roles, functional requirements (auth, CSV ingestion, constraint rules), and non-functional requirements.",
         "Completed: Defined system requirements, user workflows, and data security criteria (JWT authentication, data isolation)."),

        ("Week 7",
         "System design, UML modeling (Class, Sequence diagrams), ER modeling, and mathematical formulation of price and margin bounds.",
         "Completed: UML/ER diagrams completed and mathematical bounds derived for feasible price ranges."),

        ("Week 8",
         "Module 1 & 2 implementation: User authentication (JWT, bcrypt), shop management, CSV upload and Pandas cleaning pipeline.",
         "Completed: 30-40% coding completed; user auth, multi-shop support, and CSV data cleaning pipeline working."),

        ("Week 9",
         "Presentation for Project Review 2 (System Design & Architecture Specification) with live prototype demonstration.",
         "Completed: Successfully delivered Review 2; demonstrated system architecture, database schema, and working prototype of Auth & CSV modules."),

        ("Week 10",
         "Implementation of Constraint Engine core logic, data sufficiency checks, and unit testing using Pytest.",
         "Completed: Constraint evaluator implemented; verified with unit tests for boundary, discount, and margin conflict conditions."),

        ("Week 11",
         "Study of conference paper writing guidelines, researching relevant IEEE/Scopus conferences, understanding submission criteria and two-column formatting.",
         "Completed: Identified target conference tracks, reviewed IEEE paper structure (Abstract, Intro, Related Work, Architecture), and collected author guidelines."),

        ("Week 12",
         "Literature survey compilation and structuring initial outline for conference paper on interpretable dynamic pricing and promotion optimization.",
         "In Progress: Collated reference papers, prepared paper outline, and initiated drafting the introductory sections and proposed framework.")
    ]

    for idx, (w_no, w_plan, w_status) in enumerate(weeks_data):
        row_cells = table.rows[idx + 1].cells
        for c_i in range(5):
            row_cells[c_i].width = col_widths[c_i]
            set_cell_margins(row_cells[c_i], top=70, bottom=70, left=70, right=70)

        # Week No
        p0 = row_cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r0 = p0.add_run(w_no)
        r0.font.name = 'Times New Roman'
        r0.font.size = Pt(9.5)
        r0.font.bold = True

        # Activity Planned
        p1 = row_cells[1].paragraphs[0]
        p1.paragraph_format.line_spacing = 1.05
        p1.paragraph_format.space_after = Pt(0)
        r1 = p1.add_run(w_plan)
        r1.font.name = 'Times New Roman'
        r1.font.size = Pt(9)

        # Activity Completed Status
        p2 = row_cells[2].paragraphs[0]
        p2.paragraph_format.line_spacing = 1.05
        p2.paragraph_format.space_after = Pt(0)
        r2 = p2.add_run(w_status)
        r2.font.name = 'Times New Roman'
        r2.font.size = Pt(9)

        # Student & Guide signatures empty for signing
        row_cells[3].paragraphs[0].text = ""
        row_cells[4].paragraphs[0].text = ""

    out_dir = "/Users/vineethmatta/Desktop/pricewise-app/docs"
    os.makedirs(out_dir, exist_ok=True)
    out_file1 = os.path.join(out_dir, "Weekly_Planning_Sheet.docx")
    out_file2 = os.path.join(out_dir, "PriceWise_Weekly_Planning_Sheet.docx")
    doc.save(out_file1)
    doc.save(out_file2)
    print("Saved:", out_file1)
    print("Saved:", out_file2)

if __name__ == "__main__":
    generate_weekly_planning_sheet()
