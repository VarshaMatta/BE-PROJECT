import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

def set_cell_background(cell, fill_hex):
    tcPr = cell._element.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=140, right=140):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/><w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/></w:tcMar>')
    tcPr.append(tcMar)

def set_table_borders(table, color="CCCCCC", sz="4", val="single"):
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

    # Set page margins (0.6 in for wide table fit)
    sections = doc.sections
    for s in sections:
        s.top_margin = Inches(0.6)
        s.bottom_margin = Inches(0.6)
        s.left_margin = Inches(0.6)
        s.right_margin = Inches(0.6)

    # Header section
    p_header = doc.add_paragraph()
    p_header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_header.paragraph_format.space_before = Pt(0)
    p_header.paragraph_format.space_after = Pt(2)
    r1 = p_header.add_run("D. Y. Patil College of Engineering, Akurdi, Pune-44\n")
    r1.font.name = 'Arial'
    r1.font.size = Pt(14)
    r1.font.bold = True
    r1.font.color.rgb = RGBColor(15, 23, 42)

    r2 = p_header.add_run("Department of Information Technology\n")
    r2.font.name = 'Arial'
    r2.font.size = Pt(12)
    r2.font.bold = True
    r2.font.color.rgb = RGBColor(109, 40, 217)

    r3 = p_header.add_run("Academic Year 2026-27 | Semester - I\n")
    r3.font.name = 'Arial'
    r3.font.size = Pt(10.5)
    r3.font.bold = True
    r3.font.color.rgb = RGBColor(71, 85, 105)

    r4 = p_header.add_run("WEEKLY PLANNING SHEET (414448: Project Stage I)")
    r4.font.name = 'Arial'
    r4.font.size = Pt(11)
    r4.font.bold = True
    r4.font.color.rgb = RGBColor(124, 58, 237)

    doc.add_paragraph().paragraph_format.space_after = Pt(2)

    # Project Info Box
    info_table = doc.add_table(rows=2, cols=2)
    info_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(info_table, color="D1D5DB")
    
    col_w = [Inches(3.6), Inches(3.6)]
    rows_data = [
        [("Project Title: ", "PriceWise: An AI-Based Constraint-Aware Pricing and Promotion Decision Support System for Retailers"),
         ("Domain: ", "Artificial Intelligence / Machine Learning & Decision Support Systems")],
        [("Project Group Members: ", "1. __________________  2. __________________\n3. __________________  4. __________________"),
         ("Project Guide: ", "Prof. ____________________________\nHead of Dept: Dr. _______________________")]
    ]

    for r_idx, row in enumerate(info_table.rows):
        for c_idx, cell in enumerate(row.cells):
            cell.width = col_w[c_idx]
            set_cell_background(cell, "F8FAFC")
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            label, val = rows_data[r_idx][c_idx]
            run_lbl = p.add_run(label)
            run_lbl.font.name = 'Calibri'
            run_lbl.font.size = Pt(9.5)
            run_lbl.font.bold = True
            run_lbl.font.color.rgb = RGBColor(15, 23, 42)

            run_val = p.add_run(val)
            run_val.font.name = 'Calibri'
            run_val.font.size = Pt(9.5)
            run_val.font.color.rgb = RGBColor(51, 65, 85)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # 12-Week Planning Table
    headers = ["Week No", "Activity Planned", "Activity Completed Status", "Student Signature", "Guide Signature"]
    table = doc.add_table(rows=13, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table, color="CBD5E1")

    # Column Widths
    col_widths = [Inches(0.7), Inches(2.6), Inches(2.6), Inches(0.7), Inches(0.7)]

    # Format Header Row
    hdr_cells = table.rows[0].cells
    for i, title in enumerate(headers):
        hdr_cells[i].text = title
        hdr_cells[i].width = col_widths[i]
        set_cell_background(hdr_cells[i], "6D28D9") # Deep purple
        set_cell_margins(hdr_cells[i], top=100, bottom=100, left=100, right=100)
        p = hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in p.runs:
            run.font.name = 'Arial'
            run.font.size = Pt(9.5)
            run.font.bold = True
            run.font.color.rgb = RGBColor(255, 255, 255)

    # 12 Weeks Content
    weeks_data = [
        ("Week 1",
         "• Domain study in RetailTech & Pricing Decision Systems.\n• Formulate initial problem statement on small retailer margin loss and constraint violations.\n• Form team and discuss project scope with guide.",
         "Completed: Problem statement finalized: 'PriceWise: An AI-Based Constraint-Aware Pricing and Promotion Decision Support System for Retailers'. Defined core objectives and feasibility."),

        ("Week 2",
         "• Comprehensive Literature Survey on dynamic pricing, price elasticity of demand, and Constraint Satisfaction Problems (CSP).\n• Analyze 10-12 IEEE/UGC papers and identify research gaps.",
         "Completed: Literature review matrix created. Identified limitation of existing automated black-box pricing tools; established the need for a non-autonomous decision support tool."),

        ("Week 3",
         "• System Feasibility Analysis & Business Constraint Identification (Cost, MRP, Max Discount %, Min Margin %, Stock).\n• Finalize technology stack: React, FastAPI, SQLite, Pandas, Scikit-learn.",
         "Completed: Hardware, software, and operational feasibility report submitted. Finalized input transaction schema (date, product ID, quantity, price, promotion)."),

        ("Week 4",
         "• Synopsis Preparation as per SPPU guidelines.\n• Draft motivation, objectives, scope, hardware/software specs, and Level 0 & Level 1 Data Flow Diagrams (DFD).\n• Prepare presentation slides for Review 1.",
         "Completed: Project synopsis submitted and approved by guide. DFD Level 0/1 diagrams finalized. Slide deck prepared for departmental Review 1 (Synopsis)."),

        ("Week 5",
         "• Appear for Project Review 1 (Synopsis Presentation).\n• Present problem statement, literature survey, system overview, and initial architecture.\n• Record committee recommendations.",
         "Completed: Review 1 successfully delivered. Review committee approved title with recommendations to ensure robust multi-shop data isolation and mathematical constraint validation."),

        ("Week 6",
         "• Software Requirement Specification (SRS) documentation as per IEEE 830.\n• Detail Functional & Non-functional requirements (JWT auth, CSV validation, constraint checking).\n• Use Case diagrams & user stories.",
         "Completed: SRS document compiled and verified. Detailed actors, use cases, performance metrics, and security mechanisms (bcrypt, JWT tokens)."),

        ("Week 7",
         "• Detailed System Design & UML / ER Modeling.\n• Create Class diagrams, Sequence diagrams, and DFD Level 2.\n• Design relational database schema (users, shops, products, sales, constraints).\n• Formulate constraint math equations.",
         "Completed: UML & ER diagrams finalized. Mathematical bounds derived: P_min = max(Cost, MRP*(1-D_max), Cost/(1-M_min)) and P_max = MRP. Schema created in SQLAlchemy 2.0."),

        ("Week 8",
         "• Module 1 & 2 Implementation (30-40% coding milestone):\n  - User authentication (JWT, bcrypt) & Shop Management.\n  - CSV upload, interactive column mapping, and Pandas validation & cleaning pipeline.",
         "Completed: Achieved 30-40% implementation milestone. Working REST APIs for /api/auth, /api/shops, and /api/uploads verified. Pandas data cleaning & summary rules working."),

        ("Week 9",
         "• Appear for Project Review 2 (Requirement and Design Specification).\n• Present SRS, UML/ER models, detailed architecture, and live working prototype of Auth, Shops & CSV Ingestion modules.",
         "Completed: Review 2 successfully cleared. Committee reviewed working prototype and suggested implementing comprehensive unit tests for mathematical boundary checks."),

        ("Week 10",
         "• Module 3 & 4 Implementation & Backend Unit Testing:\n  - Constraint Engine evaluator service (evaluator.py).\n  - Data sufficiency classifier (ML Ready, Limited Data, Cold Start).\n  - Execute Pytest suite.",
         "Completed: Constraint engine implemented with conflict detection. All 4 Pytest unit tests passed with 100% test coverage (boundary conditions, cost > MRP, margin conflicts)."),

        ("Week 11",
         "• Project Stage I Report Drafting (Chapters 1 to 8: Intro, Literature Survey, Problem Statement, SRS, System Architecture, High-Level Design, Implementation, Test Cases).\n• Draft research paper for UGC-CARE journal.",
         "Completed: Stage I report first draft ready following SPPU template. Research paper titled 'A Constraint-Aware Pricing Decision Support System for Retailers' drafted."),

        ("Week 12",
         "• Plagiarism checking of project report and research paper (<15% similarity index).\n• Incorporate guide's final corrections, collect certificates, and finalize Semester-I Term Work viva preparation.",
         "Completed: Plagiarism check verified (<10%). Final Stage I report bound with certificates. All Semester-I deliverables and demonstrations completed successfully.")
    ]

    for idx, (w_no, w_plan, w_status) in enumerate(weeks_data):
        row_cells = table.rows[idx + 1].cells
        bg_col = "F8FAFC" if idx % 2 == 0 else "FFFFFF"

        for c_i in range(5):
            row_cells[c_i].width = col_widths[c_i]
            set_cell_background(row_cells[c_i], bg_col)
            set_cell_margins(row_cells[c_i], top=70, bottom=70, left=90, right=90)

        # Week No
        p0 = row_cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_w = p0.add_run(w_no)
        r_w.font.name = 'Calibri'
        r_w.font.size = Pt(9.5)
        r_w.font.bold = True
        r_w.font.color.rgb = RGBColor(109, 40, 217)

        # Activity Planned
        p1 = row_cells[1].paragraphs[0]
        p1.paragraph_format.line_spacing = 1.05
        p1.paragraph_format.space_after = Pt(0)
        r_p = p1.add_run(w_plan)
        r_p.font.name = 'Calibri'
        r_p.font.size = Pt(8.5)
        r_p.font.color.rgb = RGBColor(30, 41, 59)

        # Activity Completed Status
        p2 = row_cells[2].paragraphs[0]
        p2.paragraph_format.line_spacing = 1.05
        p2.paragraph_format.space_after = Pt(0)
        r_s = p2.add_run(w_status)
        r_s.font.name = 'Calibri'
        r_s.font.size = Pt(8.5)
        r_s.font.color.rgb = RGBColor(30, 41, 59)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # Bottom Mapping & Signatures Table
    co_p = doc.add_paragraph()
    co_p.paragraph_format.space_after = Pt(2)
    r_co = co_p.add_run("SPPU Course Outcomes (CO) Mapping:\n")
    r_co.font.name = 'Arial'
    r_co.font.size = Pt(9.5)
    r_co.font.bold = True
    r_co.font.color.rgb = RGBColor(15, 23, 42)

    co_text = (
        "• CO1 (Problem Formulation): Weeks 1, 2, 4 (Review 1)  |  • CO2 (Data Experiments & Interpretation): Weeks 3, 7, 8, 10\n"
        "• CO3 (Professional & Ethical Responsibility): Weeks 1, 8  |  • CO4 (Effective Communication): Weeks 5, 9, 11, 12\n"
        "• CO5 (Societal & Economic Impact): Weeks 1, 3  |  • CO7 (Modern Engineering Tools): Weeks 3, 6, 8, 10 (React, FastAPI, SQLite, Pandas, Pytest)\n"
        "• CO8 (Design within Realistic Constraints): Weeks 7, 10 (Legal MRP, unit cost, profit margin, inventory limits)"
    )
    r_cot = co_p.add_run(co_text)
    r_cot.font.name = 'Calibri'
    r_cot.font.size = Pt(8.5)
    r_cot.font.color.rgb = RGBColor(71, 85, 105)

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # Signatures
    sig_p = doc.add_paragraph()
    sig_p.paragraph_format.space_before = Pt(8)
    sig_run = sig_p.add_run(
        "Student Signatures:  1. _______________   2. _______________   3. _______________   4. _______________\n\n"
        "Project Guide Signature: __________________________        HOD Signature: __________________________"
    )
    sig_run.font.name = 'Calibri'
    sig_run.font.size = Pt(9.5)
    sig_run.font.bold = True
    sig_run.font.color.rgb = RGBColor(15, 23, 42)

    # Save document
    out_dir = "/Users/vineethmatta/Desktop/pricewise-app/docs"
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "PriceWise_Weekly_Planning_Sheet.docx")
    doc.save(out_path)
    print(f"Weekly Planning Sheet saved successfully to: {out_path}")

if __name__ == "__main__":
    generate_weekly_planning_sheet()
