import os
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

def set_cell_margins(cell, top=100, bottom=100, left=120, right=120):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/><w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/></w:tcMar>')
    tcPr.append(tcMar)

def set_cell_background(cell, fill_hex):
    tcPr = cell._element.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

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

def add_dept_header(doc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    r1 = p.add_run("D. Y. Patil College of Engineering, Akurdi, Pune\n")
    r1.font.name = 'Times New Roman'
    r1.font.size = Pt(13)
    r1.font.bold = True
    r2 = p.add_run("Department of Information Technology\n")
    r2.font.name = 'Times New Roman'
    r2.font.size = Pt(12)
    r2.font.bold = True
    r3 = p.add_run("Project Workbook\n")
    r3.font.name = 'Times New Roman'
    r3.font.size = Pt(11)
    
    # Add a thin horizontal separator line
    p_line = doc.add_paragraph()
    p_line.paragraph_format.space_before = Pt(0)
    p_line.paragraph_format.space_after = Pt(6)
    pPr = p_line._element.get_or_add_pPr()
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="1" w:color="000000"/></w:pBdr>')
    pPr.append(pBdr)

def add_footer_info(doc, page_roman=""):
    # Footers are generally section-based in docx, but we can set section footer
    footer = doc.sections[-1].footer
    p = footer.paragraphs[0]
    p.text = "BE Dept. of Information Technology, DYPCOE, Akurdi                  A. Y.: 2026-27"

def build_full_workbook():
    doc = Document()
    
    # Page setup (A4 standard: 8.27 x 11.69 inches)
    section = doc.sections[0]
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)
    
    footer = section.footer
    f_p = footer.paragraphs[0]
    f_p.text = "BE Dept. of Information Technology, DYPCOE, Akurdi                  A. Y.: 2026-27"
    f_p.runs[0].font.name = 'Times New Roman'
    f_p.runs[0].font.size = Pt(9.5)

    # =========================================================================
    # PAGE 1: COVER PAGE
    # =========================================================================
    add_dept_header(doc)
    
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run("414448 & 414456: Project Work Book\n(Guidelines and Log)")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(18)
    r.font.bold = True
    
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run("2019 Course\n\nFourth Year of Information Technology\n\nYear 2026-2027")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(14)
    r.font.bold = True

    # Group/Project ID Box
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(8)
    r_lbl = p.add_run("Group/Project ID:   ")
    r_lbl.font.name = 'Times New Roman'
    r_lbl.font.size = Pt(12)
    r_lbl.font.bold = True

    # Create box table for ID: 16
    tbl_id = doc.add_table(rows=1, cols=4)
    tbl_id.alignment = WD_TABLE_ALIGNMENT.LEFT
    set_table_borders(tbl_id, color="000000", sz="6")
    id_vals = ["", "", "1", "6"]
    for i, val in enumerate(id_vals):
        c = tbl_id.rows[0].cells[i]
        c.width = Inches(0.4)
        set_cell_margins(c, top=60, bottom=60, left=60, right=60)
        cp = c.paragraphs[0]
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c_run = cp.add_run(val)
        c_run.font.name = 'Times New Roman'
        c_run.font.size = Pt(12)
        c_run.font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    # Details: Team Members, Title, Guide, Area
    p_details = doc.add_paragraph()
    p_details.paragraph_format.line_spacing = 1.3
    p_details.paragraph_format.space_after = Pt(14)

    def add_field(label, val, bold_val=False):
        r_l = p_details.add_run(label)
        r_l.font.name = 'Times New Roman'
        r_l.font.size = Pt(11.5)
        r_l.font.bold = True
        r_v = p_details.add_run(val + "\n")
        r_v.font.name = 'Times New Roman'
        r_v.font.size = Pt(11.5)
        r_v.font.bold = bold_val

    add_field("Team Members:\t", "1. Eshika Wadhwani  (BEIT2526A037)")
    add_field("\t\t", "2. Nehal Tiwari    (BEIT2526A052)")
    add_field("\t\t", "3. Varsha Matta    (BEIT2526A057)")
    add_field("\t\t", "4. ---------------------------------")
    p_details.add_run("\n")
    add_field("Project Title\t: ", "An Interpretable AI framework for Integrated Dynamic Pricing & Promotion Optimization in Retail", bold_val=True)
    p_details.add_run("\n")
    add_field("Project Guide\t: ", "Mrs. Poonam Bhawke")
    p_details.add_run("\n")
    add_field("Area of the Project\t: ", "Artificial Intelligence / Machine Learning / Retail Analytics")

    p_bottom = doc.add_paragraph()
    p_bottom.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_bottom.paragraph_format.space_before = Pt(28)
    p_bottom.paragraph_format.line_spacing = 1.2
    rb1 = p_bottom.add_run("Department of Information Technology\n")
    rb1.font.name = 'Times New Roman'
    rb1.font.size = Pt(12)
    rb1.font.bold = True
    rb2 = p_bottom.add_run("D. Y. Patil College of Engineering, Akurdi, Pune.\n")
    rb2.font.name = 'Times New Roman'
    rb2.font.size = Pt(13)
    rb2.font.bold = True
    rb3 = p_bottom.add_run("Affiliated to Savitribai Phule Pune University, Pune")
    rb3.font.name = 'Times New Roman'
    rb3.font.size = Pt(11)

    doc.add_page_break()

    # =========================================================================
    # PAGE 2: PREAMBLE
    # =========================================================================
    add_dept_header(doc)
    p_pr = doc.add_paragraph()
    p_pr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_pr.paragraph_format.space_before = Pt(8)
    p_pr.paragraph_format.space_after = Pt(12)
    run = p_pr.add_run("Preamble")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.underline = True

    preamble_text = (
        "Project work is one of the most important components of the curriculum for the Engineering Graduate. "
        "From conceiving the idea to the materialization of it is a journey that has to be systematized, well defined "
        "and well documented to enjoy the full benefits of the efforts undertaken.\n\n"
        "Every activity of the project development has its own importance and typical activities are like: Team formation, "
        "conceiving the idea, preparing the hypothesis, reporting the progress/development to the guide/mentor, Interactions, "
        "suggestions and improvements, relevant documentations in proper format, schedule plans and visit logs.\n\n"
        "Every institute is following their own best methods and techniques as per the guidelines and curriculum at the "
        "affiliated university. To bring the uniformity and standardization for the project work there is a need to come "
        "together and prepare the comprehensive guidelines regarding it.\n\n"
        "This work book for the project work will serve the purpose and facilitate the job of students, guide and project coordinator. "
        "This document will reflect accountability, punctuality, technical writing ability and work flow of the work undertaken.\n\n"
        "This document will definitely support the work undertaken."
    )
    p_pt = doc.add_paragraph()
    p_pt.paragraph_format.line_spacing = 1.25
    r = p_pt.add_run(preamble_text)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)

    doc.add_page_break()

    # =========================================================================
    # PAGE 3: GENERAL INSTRUCTIONS
    # =========================================================================
    add_dept_header(doc)
    p_gi = doc.add_paragraph()
    p_gi.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_gi.paragraph_format.space_before = Pt(8)
    p_gi.paragraph_format.space_after = Pt(14)
    run = p_gi.add_run("General Instructions")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.underline = True

    instructions = [
        "1. Students should enter the correct information in the work book.",
        "2. Get all entries verified by respective project guide. No changes are to be made without project guide's permission.",
        "3. Students should report to their respective guides as per the schedule and its log is to be maintained in the work book.",
        "4. Follow all deadlines and submit all documents strictly as per prescribed formats.",
        "5. The work book should be produced at the time of all discussions, presentations and examinations.",
        "6. The work book must be submitted to project coordinator/ guide/ department / College after successful examination at the end of year.",
        "7. Submit hard as well as soft copy. Maintain one copy with each member."
    ]
    for inst in instructions:
        p_in = doc.add_paragraph()
        p_in.paragraph_format.line_spacing = 1.3
        p_in.paragraph_format.space_after = Pt(8)
        r = p_in.add_run(inst)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(11)

    doc.add_page_break()

    # =========================================================================
    # PAGE 4: REVIEW COMMITTEE
    # =========================================================================
    add_dept_header(doc)
    p_rc = doc.add_paragraph()
    p_rc.paragraph_format.line_spacing = 1.2
    p_rc.paragraph_format.space_after = Pt(10)
    r = p_rc.add_run(
        "This booklet is supportive document to rules and a regulation provided by affiliated university curriculum "
        "providing recommendations, guidelines and is record of all related activities associated with project. "
        "This booklet is provided with the genuine intent to bring uniformity and to systematize the project work and to "
        "keep the audit of the work undergone by team members."
    )
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)

    p_rct = doc.add_paragraph()
    p_rct.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_rct.paragraph_format.space_before = Pt(8)
    p_rct.paragraph_format.space_after = Pt(10)
    run = p_rct.add_run("Review Committee")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.underline = True

    rc_table = doc.add_table(rows=6, cols=2)
    rc_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(rc_table, color="000000", sz="4")
    rc_data = [
        ("Project Institution", "D. Y. Patil College of Engineering, Akurdi, Pune"),
        ("Support & Guidance", "Mrs. Poonam Bhawke"),
        ("Concept and Design", "Mrs. Poonam Bhawke"),
        ("Project Coordinator", "Dr Rajendra Babar\nMrs Sarita G. Kalokhe"),
        ("Technical Committee Members", "1. ___________________________________\n2. ___________________________________"),
        ("Date", "")
    ]
    for i, (fld, val) in enumerate(rc_data):
        row = rc_table.rows[i]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width, c1.width = Inches(2.5), Inches(4.5)
        set_cell_margins(c0, top=90, bottom=90, left=90, right=90)
        set_cell_margins(c1, top=90, bottom=90, left=90, right=90)
        r0 = c0.paragraphs[0].add_run(fld)
        r0.font.name = 'Times New Roman'
        r0.font.size = Pt(10.5)
        r0.font.bold = True
        r1 = c1.paragraphs[0].add_run(val)
        r1.font.name = 'Times New Roman'
        r1.font.size = Pt(10.5)

    doc.add_page_break()

    # =========================================================================
    # PAGE 5: TABLE OF CONTENTS
    # =========================================================================
    add_dept_header(doc)
    p_toc = doc.add_paragraph()
    p_toc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc.paragraph_format.space_after = Pt(8)
    run = p_toc.add_run("Table of Contents")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.underline = True

    toc_items = [
        ("Sr. No.", "Description", "Page No."),
        ("", "Preamble", "I"),
        ("", "General Instructions", "II"),
        ("", "Review Committee", "III"),
        ("", "Information Technology PEO, PO and PSO", "IV"),
        ("1.", "About Project work (Objectives and Outcomes, Mapping of Course Outcomes (CO) of Project Work and Program Outcomes (PO), Guidelines for Selection of Project Work and Evaluation, Project Titles Finalization )", "1"),
        ("2.", "University Syllabus", "7"),
        ("3.", "Undertaking by Students", "11"),
        ("4.", "Instruction Regarding Project Proposal and Finalization", "12"),
        ("5.", "Schedule of Project Work", "13"),
        ("6.", "Copy of Project Proposal / Synopsis", "14"),
        ("7.", "Log Record Semester I", "14"),
        ("8.", "Review for Semester I", "16"),
        ("9.", "Log Record Semester II", "17"),
        ("10.", "Review for Semester II", "19"),
        ("11.", "Publications/ Contests Participation / IPR and Similar Event Record", "22"),
        ("12.", "Rubrics", "23"),
        ("", "Annexure I: Formats for Final Synopsis", "25"),
        ("", "Annexure II: Formats for Partial Project Report (Semester I)", "26"),
        ("", "Annexure III: Formats for Project Report (Semester II)", "28"),
        ("", "Annexure IV: Formats for Project Report Formatting guidelines", "30"),
        ("", "Annexure V: Formats for Project Report Cover Page", "32"),
        ("", "Annexure VI: Formats for Report Documentation Page", "33")
    ]
    t_toc = doc.add_table(rows=len(toc_items), cols=3)
    t_toc.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_toc, color="000000", sz="4")
    col_w_toc = [Inches(0.6), Inches(5.6), Inches(0.8)]
    for r_idx, (c0, c1, c2) in enumerate(toc_items):
        row = t_toc.rows[r_idx]
        for c_i, text in enumerate([c0, c1, c2]):
            cell = row.cells[c_i]
            cell.width = col_w_toc[c_i]
            set_cell_margins(cell, top=60, bottom=60, left=60, right=60)
            p = cell.paragraphs[0]
            if c_i != 1:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(text)
            run.font.name = 'Times New Roman'
            run.font.size = Pt(9.5)
            if r_idx == 0:
                run.font.bold = True

    doc.add_page_break()

    # =========================================================================
    # PAGE 16 / 11: 3. UNDERTAKING BY STUDENTS
    # =========================================================================
    add_dept_header(doc)
    p_u_title = doc.add_paragraph()
    p_u_title.paragraph_format.space_before = Pt(10)
    p_u_title.paragraph_format.space_after = Pt(8)
    run = p_u_title.add_run("3. Undertaking by Students")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.underline = True

    p_u_col = doc.add_paragraph()
    p_u_col.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_u_col.paragraph_format.space_after = Pt(14)
    run = p_u_col.add_run("D. Y. Patil College of Engineering, Akurdi, Pune\n\nUNDERTAKING BY STUDENT")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.underline = True

    p_u_body = doc.add_paragraph()
    p_u_body.paragraph_format.line_spacing = 1.3
    p_u_body.paragraph_format.space_after = Pt(14)
    run = p_u_body.add_run(
        "We, the students of B.E. Information Technology hereby assure that we will follow all the rules and "
        "regulations related to project activity for the Academic Year 2026-2027. The Project entitled:\n\n"
    )
    run.font.name = 'Times New Roman'
    run.font.size = Pt(11)

    r_title_u = p_u_body.add_run("“An Interpretable AI framework for Integrated Dynamic Pricing & Promotion Optimization in Retail”\n\n")
    r_title_u.font.name = 'Times New Roman'
    r_title_u.font.size = Pt(12)
    r_title_u.font.bold = True

    run2 = p_u_body.add_run("will be fully designed/ developed by us and every part of the project will be original work and will not be copied/ purchased from any source.")
    run2.font.name = 'Times New Roman'
    run2.font.size = Pt(11)

    t_under = doc.add_table(rows=5, cols=2)
    t_under.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_under, color="FFFFFF") # no borders for clean layout
    t_under_data = [
        ("Name of the student", "Signature"),
        ("1. Eshika Wadhwani (BEIT2526A037)", "________________________"),
        ("2. Nehal Tiwari   (BEIT2526A052)", "________________________"),
        ("3. Varsha Matta   (BEIT2526A057)", "________________________"),
        ("4. ---------------------------------", "________________________")
    ]
    for i, (n, s) in enumerate(t_under_data):
        row = t_under.rows[i]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width, c1.width = Inches(4.5), Inches(2.5)
        set_cell_margins(c0, top=80, bottom=80, left=60, right=60)
        set_cell_margins(c1, top=80, bottom=80, left=60, right=60)
        r0 = c0.paragraphs[0].add_run(n)
        r0.font.name = 'Times New Roman'
        r0.font.size = Pt(11)
        r1 = c1.paragraphs[0].add_run(s)
        r1.font.name = 'Times New Roman'
        r1.font.size = Pt(11)
        if i == 0:
            r0.font.bold = True
            r1.font.bold = True

    doc.add_page_break()

    # =========================================================================
    # PAGE 18 / 13: 5. SCHEDULE OF PROJECT WORK
    # =========================================================================
    add_dept_header(doc)
    p_sch = doc.add_paragraph()
    p_sch.paragraph_format.space_before = Pt(6)
    p_sch.paragraph_format.space_after = Pt(8)
    run = p_sch.add_run("5. Schedule of Project Work")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.underline = True

    # Sem I Schedule
    p_s1 = doc.add_paragraph()
    p_s1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_s1.paragraph_format.space_after = Pt(6)
    run = p_s1.add_run("Semester I")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(12)
    run.font.bold = True

    t_s1 = doc.add_table(rows=9, cols=3)
    t_s1.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_s1, color="000000", sz="4")
    s1_data = [
        ("Sr. No.", "Activity Scheduled", "Date"),
        ("1.", "Registration of Project groups", "First week of July"),
        ("2.", "Project Domain/Topic Submission", "Second week of July"),
        ("3.", "Finalization of projects & allotment of guide", "Third week of July"),
        ("4.", "Submission of final synopsis", "Last week of July"),
        ("5.", "First presentation about progress of project work (Review I)", "First Week of August"),
        ("6.", "Second presentation about progress of project work (Review II)", "First Week of September"),
        ("7.", "External Audit (Industrial Person)", "Last Week of September"),
        ("8.", "Project work Examination", "As per SPPU Notification")
    ]
    col_w_s = [Inches(0.8), Inches(4.4), Inches(2.0)]
    for r_idx, row_vals in enumerate(s1_data):
        row = t_s1.rows[r_idx]
        for c_i, val in enumerate(row_vals):
            cell = row.cells[c_i]
            cell.width = col_w_s[c_i]
            set_cell_margins(cell, top=70, bottom=70, left=70, right=70)
            p = cell.paragraphs[0]
            if c_i != 1:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(val)
            run.font.name = 'Times New Roman'
            run.font.size = Pt(10)
            if r_idx == 0:
                run.font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(8)

    # Sem II Schedule
    p_s2 = doc.add_paragraph()
    p_s2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_s2.paragraph_format.space_after = Pt(6)
    run = p_s2.add_run("Semester II")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(12)
    run.font.bold = True

    t_s2 = doc.add_table(rows=6, cols=3)
    t_s2.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_s2, color="000000", sz="4")
    s2_data = [
        ("Sr. No.", "Activity Scheduled", "Date"),
        ("1.", "Third presentation about progress of project work", "Second week of January"),
        ("2.", "Fourth presentation about progress of project work", "Second week of February"),
        ("3.", "Fifth presentation about progress of project work", "Last week of March"),
        ("4.", "Submission of final project report and Project Work book to the project Coordinator", "First week of April"),
        ("5.", "Project Examination", "As per SPPU Notification")
    ]
    for r_idx, row_vals in enumerate(s2_data):
        row = t_s2.rows[r_idx]
        for c_i, val in enumerate(row_vals):
            cell = row.cells[c_i]
            cell.width = col_w_s[c_i]
            set_cell_margins(cell, top=70, bottom=70, left=70, right=70)
            p = cell.paragraphs[0]
            if c_i != 1:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(val)
            run.font.name = 'Times New Roman'
            run.font.size = Pt(10)
            if r_idx == 0:
                run.font.bold = True

    doc.add_page_break()

    # =========================================================================
    # PAGE 19-20 / 14-15: 7. LOG RECORD SEMESTER-I
    # =========================================================================
    add_dept_header(doc)
    p_lr = doc.add_paragraph()
    p_lr.paragraph_format.space_before = Pt(4)
    p_lr.paragraph_format.space_after = Pt(6)
    r = p_lr.add_run("6. Copy of Proposal / Synopsis as per format (Annexure I)\n\n7. Log Record Semester-I")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(12)
    r.font.bold = True

    p_lr_hdr = doc.add_paragraph()
    p_lr_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_lr_hdr.paragraph_format.space_after = Pt(4)
    r = p_lr_hdr.add_run("Time Recording Log / Phase Semester I")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)
    r.font.bold = True

    # Phase box
    t_phase = doc.add_table(rows=3, cols=4)
    t_phase.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_phase, color="000000", sz="4")
    phase_data = [
        ("Project Start Date: First week of July 2026", "1. Requirement Analysis", "3. Project Planning", "6. Design Review"),
        ("Project Due Date : Second week of Oct 2026", "2. Design & Estimation", "4. Risk Analysis", "7. Modeling"),
        ("Group No: 16", "", "5. Detailed Design", "8. Modeling Reviews")
    ]
    for r_idx, r_vals in enumerate(phase_data):
        row = t_phase.rows[r_idx]
        for c_idx, val in enumerate(r_vals):
            cell = row.cells[c_idx]
            cell.width = Inches(1.8)
            set_cell_margins(cell, top=50, bottom=50, left=50, right=50)
            p = cell.paragraphs[0]
            run = p.add_run(val)
            run.font.name = 'Times New Roman'
            run.font.size = Pt(8.5)
            if c_idx == 0:
                run.font.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # Log Entries Table (Filled with realistic progress matching new title, conference prep, no report/plagiarism claims, no SRS)
    headers_log = ["Sr. No.", "Date", "Phase", "Interrupts / Progress", "Comments & Grade (To Be Filled by Guide)"]
    t_log = doc.add_table(rows=11, cols=5)
    t_log.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_log, color="000000", sz="4")
    col_w_log = [Inches(0.6), Inches(1.1), Inches(1.5), Inches(2.8), Inches(1.2)]

    for c_i, title in enumerate(headers_log):
        c = t_log.rows[0].cells[c_i]
        c.width = col_w_log[c_i]
        set_cell_margins(c, top=60, bottom=60, left=50, right=50)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(title)
        run.font.name = 'Times New Roman'
        run.font.size = Pt(9)
        run.font.bold = True

    log_entries = [
        ("1", "08/07/2026", "Requirement Analysis", "Literature survey on dynamic pricing & promotion optimization; formulated problem statement for Group 16.", ""),
        ("2", "15/07/2026", "Requirement Analysis", "Reviewed 10-12 research papers on price elasticity and interpretable AI; identified research gaps.", ""),
        ("3", "22/07/2026", "Project Planning", "Conducted feasibility study; evaluated retailer business constraints (Cost, MRP, Margin %, Discount, Stock).", ""),
        ("4", "29/07/2026", "Project Planning", "Drafted project synopsis, defined objectives, scope, and high-level DFD Level 0/1.", ""),
        ("5", "06/08/2026", "Design Review", "Appeared for Review 1 (Synopsis Presentation); addressed review committee suggestions regarding model interpretability.", ""),
        ("6", "13/08/2026", "Modeling", "Requirement elicitation: defined functional/non-functional requirements, user roles, and security criteria.", ""),
        ("7", "20/08/2026", "Detailed Design", "System design & modeling: created UML diagrams, relational ER schema, and constraint mathematical formulas.", ""),
        ("8", "28/08/2026", "Detailed Design", "Implemented Module 1 & 2: User auth (JWT, bcrypt), shop management, and CSV ingestion with Pandas validation.", ""),
        ("9", "08/09/2026", "Design Review", "Delivered Review 2 (System Design & Architecture Specification) with live prototype demonstration of Auth & CSV upload.", ""),
        ("10", "18/09/2026", "Modeling Reviews", "Constraint engine core logic implementation and testing; studied IEEE/Scopus conference paper guidelines & initiated outline.", "")
    ]

    for r_idx, r_vals in enumerate(log_entries):
        row = t_log.rows[r_idx + 1]
        for c_i, val in enumerate(r_vals):
            c = row.cells[c_i]
            c.width = col_w_log[c_i]
            set_cell_margins(c, top=60, bottom=60, left=50, right=50)
            p = c.paragraphs[0]
            if c_i in [0, 1]:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(val)
            run.font.name = 'Times New Roman'
            run.font.size = Pt(8.5)

    doc.add_page_break()

    # =========================================================================
    # PAGE 21 / 16: 8. REVIEW FOR (SEMESTER I) - REVIEW 1: SYNOPSIS
    # =========================================================================
    add_dept_header(doc)
    p_r1_h = doc.add_paragraph()
    p_r1_h.paragraph_format.space_before = Pt(4)
    p_r1_h.paragraph_format.space_after = Pt(4)
    r = p_r1_h.add_run("8. Review for (Semester I)\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.underline = True
    r2 = p_r1_h.add_run("The group members are expected to present their work undertaken during the semester. Journey of development has to be rationally presented with thorough literature survey.")
    r2.font.name = 'Times New Roman'
    r2.font.size = Pt(10)

    p_r1_title = doc.add_paragraph()
    p_r1_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_r1_title.paragraph_format.space_after = Pt(6)
    r = p_r1_title.add_run("Internal Evaluation Sheet (Semester I)\nReview 1: Synopsis")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r.font.bold = True

    t_rev1 = doc.add_table(rows=5, cols=8)
    t_rev1.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_rev1, color="000000", sz="4")
    r1_cols = [Inches(0.9), Inches(1.3), Inches(1.8), Inches(0.65), Inches(0.65), Inches(0.7), Inches(0.6), Inches(0.6)]
    r1_hdrs = [
        "Roll. No", "Name of Students", "Title of Project",
        "Originality of Problem Statement (5)",
        "Depth of Understanding Problem Statement (5)",
        "Concrete Literature Survey with gaps (5)",
        "Presentation Skill (5)",
        "Total Marks (20)"
    ]
    for c_i, title in enumerate(r1_hdrs):
        c = t_rev1.rows[0].cells[c_i]
        c.width = r1_cols[c_i]
        set_cell_margins(c, top=60, bottom=60, left=40, right=40)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(title)
        run.font.name = 'Times New Roman'
        run.font.size = Pt(8)
        run.font.bold = True

    students = [
        ("BEIT2526A037", "Eshika Wadhwani"),
        ("BEIT2526A052", "Nehal Tiwari"),
        ("BEIT2526A057", "Varsha Matta"),
        ("-", "-")
    ]
    proj_title_short = "An Interpretable AI framework for Integrated Dynamic Pricing & Promotion Optimization in Retail (Group 16)"
    for idx, (roll, name) in enumerate(students):
        row = t_rev1.rows[idx + 1]
        for c_i in range(8):
            c = row.cells[c_i]
            c.width = r1_cols[c_i]
            set_cell_margins(c, top=50, bottom=50, left=40, right=40)
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if c_i == 0:
                p.text = roll
            elif c_i == 1:
                p.text = name
            elif c_i == 2:
                if idx == 0:
                    p.text = proj_title_short
            for run in p.runs:
                run.font.name = 'Times New Roman'
                run.font.size = Pt(8.5)

    p_f1 = doc.add_paragraph()
    p_f1.paragraph_format.space_before = Pt(8)
    p_f1.paragraph_format.space_after = Pt(20)
    rf = p_f1.add_run("Feedback and Suggestions:\n\n_________________________________________________________________________________\n\n")
    rf.font.name = 'Times New Roman'
    rf.font.size = Pt(10)
    rf.font.bold = True

    p_sig1 = doc.add_paragraph()
    p_sig1.paragraph_format.space_after = Pt(6)
    rs = p_sig1.add_run("Name & Signature of Guide: Mrs. Poonam Bhawke        Reviewer 1: ______________        Reviewer 2: ______________")
    rs.font.name = 'Times New Roman'
    rs.font.size = Pt(9.5)
    rs.font.bold = True

    doc.add_page_break()

    # =========================================================================
    # PAGE 22 / 17: REVIEW 2: REQUIREMENT AND DESIGN SPECIFICATION
    # =========================================================================
    add_dept_header(doc)
    p_r2_title = doc.add_paragraph()
    p_r2_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_r2_title.paragraph_format.space_before = Pt(6)
    p_r2_title.paragraph_format.space_after = Pt(8)
    r = p_r2_title.add_run("Review 2: Requirement and Design specification")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.underline = True

    t_rev2 = doc.add_table(rows=5, cols=7)
    t_rev2.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_rev2, color="000000", sz="4")
    r2_cols = [Inches(1.0), Inches(1.4), Inches(2.0), Inches(0.9), Inches(0.8), Inches(0.8), Inches(0.6)]
    r2_hdrs = [
        "Roll. No", "Name of Students", "Title of Project",
        "Design & Analysis of Model/ Architecture (20)",
        "Representation of results using tools (5)",
        "Report preparation & Paper publication (5)",
        "Total Marks (30)"
    ]
    for c_i, title in enumerate(r2_hdrs):
        c = t_rev2.rows[0].cells[c_i]
        c.width = r2_cols[c_i]
        set_cell_margins(c, top=60, bottom=60, left=40, right=40)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(title)
        run.font.name = 'Times New Roman'
        run.font.size = Pt(8)
        run.font.bold = True

    for idx, (roll, name) in enumerate(students):
        row = t_rev2.rows[idx + 1]
        for c_i in range(7):
            c = row.cells[c_i]
            c.width = r2_cols[c_i]
            set_cell_margins(c, top=50, bottom=50, left=40, right=40)
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if c_i == 0:
                p.text = roll
            elif c_i == 1:
                p.text = name
            elif c_i == 2:
                if idx == 0:
                    p.text = proj_title_short
            for run in p.runs:
                run.font.name = 'Times New Roman'
                run.font.size = Pt(8.5)

    p_f2 = doc.add_paragraph()
    p_f2.paragraph_format.space_before = Pt(8)
    p_f2.paragraph_format.space_after = Pt(20)
    rf2 = p_f2.add_run("Feedback and Suggestions:\n\n_________________________________________________________________________________\n\n")
    rf2.font.name = 'Times New Roman'
    rf2.font.size = Pt(10)
    rf2.font.bold = True

    p_sig2 = doc.add_paragraph()
    p_sig2.paragraph_format.space_after = Pt(6)
    rs2 = p_sig2.add_run("Name & Signature of Guide: Mrs. Poonam Bhawke        Reviewer 1: ______________        Reviewer 2: ______________")
    rs2.font.name = 'Times New Roman'
    rs2.font.size = Pt(9.5)
    rs2.font.bold = True

    doc.add_page_break()

    # =========================================================================
    # PAGE 30 / 25: ANNEXURE I: FINAL SYNOPSIS
    # =========================================================================
    add_dept_header(doc)
    p_a1 = doc.add_paragraph()
    p_a1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_a1.paragraph_format.space_before = Pt(6)
    p_a1.paragraph_format.space_after = Pt(10)
    run = p_a1.add_run("Annexure I:\nFinal Synopsis (after approval of the project work)")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.underline = True

    p_a1_b = doc.add_paragraph()
    p_a1_b.paragraph_format.line_spacing = 1.3
    
    def add_syn_item(label, val):
        r_l = p_a1_b.add_run(label)
        r_l.font.name = 'Times New Roman'
        r_l.font.size = Pt(10.5)
        r_l.font.bold = True
        r_v = p_a1_b.add_run(val + "\n")
        r_v.font.name = 'Times New Roman'
        r_v.font.size = Pt(10.5)

    r_tp = p_a1_b.add_run("Title Page Details:\n")
    r_tp.font.name = 'Times New Roman'
    r_tp.font.size = Pt(11)
    r_tp.font.bold = True
    r_tp.font.underline = True

    add_syn_item("• Project Group ID: ", "16")
    add_syn_item("• Title of the Project: ", "An Interpretable AI framework for Integrated Dynamic Pricing & Promotion Optimization in Retail")
    add_syn_item("• Domain: ", "Artificial Intelligence / Machine Learning / Retail Analytics")
    add_syn_item("• Team Members: ", "1. Eshika Wadhwani (BEIT2526A037)  2. Nehal Tiwari (BEIT2526A052)  3. Varsha Matta (BEIT2526A057)")
    add_syn_item("• Sponsorship Details: ", "Non-Sponsored / In-house Academic Project")
    add_syn_item("• Internal Guide: ", "Mrs. Poonam Bhawke")

    p_a1_in = doc.add_paragraph()
    p_a1_in.paragraph_format.line_spacing = 1.2
    r_in = p_a1_in.add_run("Inner Pages Outline:\n")
    r_in.font.name = 'Times New Roman'
    r_in.font.size = Pt(11)
    r_in.font.bold = True
    r_in.font.underline = True

    syn_inner = [
        "• Relevance and Introduction",
        "• Literature review & Gap Analysis",
        "• Motivation & Problem Statement",
        "• Objectives & Scope of Project",
        "• Hardware & Software Requirements (React, FastAPI, SQLite, Pandas, Scikit-learn)",
        "• Proposed System Architecture & Expected Outcomes",
        "• Architecture and initial phase of design (DFD Level 0 & 1)",
        "• References & Base Papers (IEEE / Reputed Conferences)"
    ]
    for s_i in syn_inner:
        p_si = doc.add_paragraph()
        p_si.paragraph_format.line_spacing = 1.15
        p_si.paragraph_format.space_after = Pt(2)
        r = p_si.add_run(s_i)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(10)

    doc.add_page_break()

    # =========================================================================
    # PAGE 37 / 32: ANNEXURE V: PROJECT REPORT COVER PAGE
    # =========================================================================
    add_dept_header(doc)
    p_a5 = doc.add_paragraph()
    p_a5.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_a5.paragraph_format.space_before = Pt(6)
    p_a5.paragraph_format.space_after = Pt(14)
    run = p_a5.add_run("Annexure V:\nProject Report Cover page/ Title page")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.underline = True

    p_rep = doc.add_paragraph()
    p_rep.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_rep.paragraph_format.line_spacing = 1.3
    
    def add_rep_line(txt, sz=12, bold=False, italic=False):
        r = p_rep.add_run(txt + "\n")
        r.font.name = 'Times New Roman'
        r.font.size = Pt(sz)
        r.font.bold = bold
        r.font.italic = italic

    add_rep_line("(Partial) Project Report On", sz=12, bold=True)
    add_rep_line("“An Interpretable AI framework for Integrated Dynamic Pricing & Promotion Optimization in Retail”", sz=14, bold=True)
    add_rep_line("Group No.: 16", sz=11, bold=True)
    add_rep_line("by", sz=11, italic=True)
    add_rep_line("Eshika Wadhwani (Exam No / Roll: BEIT2526A037)", sz=11)
    add_rep_line("Nehal Tiwari    (Exam No / Roll: BEIT2526A052)", sz=11)
    add_rep_line("Varsha Matta    (Exam No / Roll: BEIT2526A057)", sz=11)
    add_rep_line("\nUnder the guidance of", sz=11, italic=True)
    add_rep_line("Mrs. Poonam Bhawke", sz=13, bold=True)
    add_rep_line("\nDepartment of Information Technology", sz=12, bold=True)
    add_rep_line("D. Y. Patil College of Engineering, Akurdi, Pune", sz=13, bold=True)
    add_rep_line("SAVITRIBAI PHULE PUNE UNIVERSITY", sz=11, bold=True)
    add_rep_line("2026-27", sz=11, bold=True)

    doc.add_page_break()

    # =========================================================================
    # PAGE 38 / 33: ANNEXURE VI: REPORT DOCUMENTATION
    # =========================================================================
    add_dept_header(doc)
    p_a6 = doc.add_paragraph()
    p_a6.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_a6.paragraph_format.space_before = Pt(4)
    p_a6.paragraph_format.space_after = Pt(8)
    run = p_a6.add_run("Annexure VI:\nReport Documentation")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.underline = True

    t_rep = doc.add_table(rows=8, cols=4)
    t_rep.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_rep, color="000000", sz="4")
    col_w_rep = [Inches(1.8), Inches(1.8), Inches(1.8), Inches(1.8)]

    def set_row_cells(row_idx, vals, merge_to=None):
        r = t_rep.rows[row_idx]
        if merge_to:
            r.cells[0].merge(r.cells[merge_to])
        for i, v in enumerate(vals):
            c = r.cells[i]
            set_cell_margins(c, top=50, bottom=50, left=50, right=50)
            p = c.paragraphs[0]
            p.text = v
            for run in p.runs:
                run.font.name = 'Times New Roman'
                run.font.size = Pt(8.5)

    set_row_cells(0, ["Report Code: IT-BE-Project 2026-27", "", "Report Number: Group-16", ""], merge_to=1)
    set_row_cells(1, ["Report Title: An Interpretable AI framework for Integrated Dynamic Pricing & Promotion Optimization in Retail", "", "", ""], merge_to=3)
    set_row_cells(2, ["Address (Details):\nD. Y. Patil College of Engineering, Akurdi, Pune", "", "", ""], merge_to=3)
    set_row_cells(3, [
        "Author 1:\nEshika Wadhwani\nRoll: BEIT2526A037\nDept. of IT",
        "Author 2:\nNehal Tiwari\nRoll: BEIT2526A052\nDept. of IT",
        "Author 3:\nVarsha Matta\nRoll: BEIT2526A057\nDept. of IT",
        "Author 4:\n--\nRoll: --\nDept. of IT"
    ])
    set_row_cells(4, ["Year: 2026-27\nBranch: Information Technology", "", "Key Words: Dynamic Pricing, Promotion Optimization, Interpretable AI, Constraint Engine, Retail Decision Support", ""], merge_to=1)
    set_row_cells(5, ["Type of Report: STAGE I", "Report Checked By:", "Report Checked Date:", "Guide's Complete Name: Mrs. Poonam Bhawke"])
    set_row_cells(6, ["Abstract: Small retailers often struggle with setting optimal prices and promotional discounts without violating operational and economic boundaries. This project presents an interpretable AI-based decision support system for retail pricing and promotion optimization. The framework integrates historical transaction ingestion, data sufficiency classification, business constraint validation (Cost, MRP, Margin %, Discount %, and Stock), and regression-based demand estimation to recommend ranked, feasible pricing scenarios while preserving full decision authority for the retailer.", "", "", ""], merge_to=3)
    set_row_cells(7, ["NOTE: This table should not go beyond this page. Take guide's Signature in 'Report Checked By' Cell.", "", "", ""], merge_to=3)

    out_dir = "/Users/vineethmatta/Desktop/pricewise-app/docs"
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, "Project_Workbook.docx")
    doc.save(out_file)
    print("Project Workbook saved successfully:", out_file)

if __name__ == "__main__":
    build_full_workbook()
