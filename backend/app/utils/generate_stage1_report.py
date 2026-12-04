import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

TEMPLATE_PATH = "/Users/vineethmatta/.gemini/antigravity/brain/1768ce6e-0b3e-4d27-942b-5657915ab241/.user_uploaded/media_1796361284114_609dc48d.docx"
SCREENSHOT_M3 = "/Users/vineethmatta/.gemini/antigravity/brain/1768ce6e-0b3e-4d27-942b-5657915ab241/browser_evidence/acbf5a06-fef6-467a-9ab9-5fc20ebffbae/final_step_28.png"
SCREENSHOT_M4 = "/Users/vineethmatta/.gemini/antigravity/brain/1768ce6e-0b3e-4d27-942b-5657915ab241/browser_evidence/acbf5a06-fef6-467a-9ab9-5fc20ebffbae/final_step_71.png"
OUT_PATH = "/Users/vineethmatta/Desktop/pricewise-app/docs/PriceWise_Stage1_Project_Report.docx"

PROJECT_TITLE = "An Interpretable AI Framework for Integrated Dynamic Pricing and Promotion Optimization in Retail (PriceWise)"
GUIDE_NAME = "Mrs. Poonam Bhawke"
STUDENTS = [
    ("BEIT2526A037", "Eshika Wadhwani"),
    ("BEIT2526A052", "Nehal Tiwari"),
    ("BEIT2526A057", "Varsha Matta"),
]


def set_table_borders(table, color="000000", sz="4"):
    tblPr = table._element.xpath("w:tblPr")
    if tblPr:
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'</w:tblBorders>'
        )
        tblPr[0].append(borders)


def set_cell_bg(cell, hex_color):
    tcPr = cell._element.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=100, right=100):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def remove_row(table, row_idx):
    tr = table.rows[row_idx]._tr
    table._tbl.remove(tr)


def replace_paragraph_text_preserve(p, new_text, bold=None, size_pt=None, align=None):
    if align is not None:
        p.alignment = align
    if p.runs:
        first = p.runs[0]
        b = first.bold if bold is None else bold
        sz = first.font.size if size_pt is None else Pt(size_pt)
        fn = first.font.name or "Times New Roman"
        for r in list(p.runs):
            r._r.getparent().remove(r._r)
        run = p.add_run(new_text)
        run.bold = b
        run.font.size = sz
        run.font.name = fn
    else:
        run = p.add_run(new_text)
        run.font.name = "Times New Roman"
        if bold is not None:
            run.bold = bold
        if size_pt is not None:
            run.font.size = Pt(size_pt)


def insert_sub_heading(anchor_p, text):
    p = anchor_p.insert_paragraph_before()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(13)
    r.font.bold = True
    return p


def insert_body(anchor_p, text, bold_prefix="", space_after=6, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = anchor_p.insert_paragraph_before()
    p.alignment = align
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_after = Pt(space_after)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(12)
        rb.font.bold = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    return p


def insert_bullet(anchor_p, bold_prefix, text):
    p = anchor_p.insert_paragraph_before()
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(3)
    rb = p.add_run("• " + bold_prefix)
    rb.font.name = "Times New Roman"
    rb.font.size = Pt(11.5)
    rb.font.bold = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)
    return p


def insert_code_box(anchor_p, text):
    p = anchor_p.insert_paragraph_before()
    p.paragraph_format.left_indent = Inches(0.2)
    p.paragraph_format.right_indent = Inches(0.2)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.15
    pPr = p._p.get_or_add_pPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="F1F5F9"/>')
    bdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="4" w:color="94A3B8"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="4" w:color="94A3B8"/>'
        f'<w:left w:val="single" w:sz="12" w:space="6" w:color="475569"/>'
        f'<w:right w:val="single" w:sz="4" w:space="4" w:color="94A3B8"/>'
        f'</w:pBdr>'
    )
    pPr.append(shd)
    pPr.append(bdr)
    r = p.add_run(text)
    r.font.name = "Courier New"
    r.font.size = Pt(9.5)
    return p


def insert_table_before(doc, anchor_p, headers, rows, col_widths=None):
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, color="475569", sz="4")

    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        if col_widths:
            cell.width = Inches(col_widths[i])
        set_cell_bg(cell, "E2E8F0")
        set_cell_margins(cell, top=80, bottom=80, left=80, right=80)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True

    for r_i, row_vals in enumerate(rows):
        for c_i, val in enumerate(row_vals):
            cell = tbl.rows[r_i + 1].cells[c_i]
            if col_widths:
                cell.width = Inches(col_widths[c_i])
            set_cell_margins(cell, top=60, bottom=60, left=80, right=80)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.1
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)

    # Move table directly before anchor_p
    anchor_p._p.addprevious(tbl._tbl)
    spacer = anchor_p.insert_paragraph_before("")
    spacer.paragraph_format.space_after = Pt(4)
    return tbl


def insert_image_with_caption(anchor_p, img_path, caption_text, width_in=5.8):
    if not os.path.exists(img_path):
        return
    p_img = anchor_p.insert_paragraph_before()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    run = p_img.add_run()
    run.add_picture(img_path, width=Inches(width_in))

    p_cap = anchor_p.insert_paragraph_before()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(caption_text)
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(10.5)
    rc.font.bold = True
    rc.font.italic = True


def build_stage1_report():
    doc = Document(TEMPLATE_PATH)
    t0, t1, t2, t3 = doc.tables[0], doc.tables[1], doc.tables[2], doc.tables[3]

    # ------------------------------------------------------------------
    # 1. COVER PAGE, CERTIFICATE & ACKNOWLEDGEMENT PLACEHOLDERS
    # ------------------------------------------------------------------
    replace_paragraph_text_preserve(doc.paragraphs[3], PROJECT_TITLE, bold=True, size_pt=16, align=WD_ALIGN_PARAGRAPH.CENTER)
    replace_paragraph_text_preserve(doc.paragraphs[16], GUIDE_NAME, bold=True, size_pt=14, align=WD_ALIGN_PARAGRAPH.CENTER)

    # Table 0: Cover Page Student Table
    for idx, (seat, name) in enumerate(STUDENTS):
        c0 = t0.rows[idx + 1].cells[0]
        c1 = t0.rows[idx + 1].cells[1]
        replace_paragraph_text_preserve(c0.paragraphs[0], seat, bold=False, size_pt=12)
        replace_paragraph_text_preserve(c1.paragraphs[0], name, bold=False, size_pt=12)
    # Remove extra empty rows 5 and 4
    remove_row(t0, 5)
    remove_row(t0, 4)

    # P[29] Certificate Title
    replace_paragraph_text_preserve(
        doc.paragraphs[29],
        f"This is to certify that the Project Stage 1 “{PROJECT_TITLE}” being submitted by",
        bold=False,
        size_pt=12,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
    )

    # Table 1: Certificate Student Table
    for idx, (seat, name) in enumerate(STUDENTS):
        c0 = t1.rows[idx + 1].cells[0]
        c1 = t1.rows[idx + 1].cells[1]
        replace_paragraph_text_preserve(c0.paragraphs[0], seat, bold=False, size_pt=12)
        replace_paragraph_text_preserve(c1.paragraphs[0], name, bold=False, size_pt=12)
    remove_row(t1, 5)
    remove_row(t1, 4)

    # P[33] Certificate Body
    replace_paragraph_text_preserve(
        doc.paragraphs[33],
        f"is a record of bonafide work carried out by them under the supervision and guidance of {GUIDE_NAME} in partial fulfillment of the requirement for BE (Information Technology Engineering) – 2019 course of Savitribai Phule Pune University, Pune in the academic year 2026-2027.",
        bold=False,
        size_pt=12,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
    )

    # P[39] Guide Signature Line
    replace_paragraph_text_preserve(doc.paragraphs[39], f"{GUIDE_NAME}\tDr. Preeti Patil", bold=True, size_pt=12)

    # P[53] Acknowledgement Body
    replace_paragraph_text_preserve(
        doc.paragraphs[53],
        f"We express sincere and profound thanks to Project Guide {GUIDE_NAME}, and Dr. Preeti Patil, Head, Department of Information Technology, who are ready to help with the most diverse problems encountered along the way. We express sincere thanks to all staff and colleagues who have helped directly or indirectly in completing Project Stage I successfully.",
        bold=False,
        size_pt=12,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
    )

    # P[61..63] Acknowledgement Student List
    for idx, (seat, name) in enumerate(STUDENTS):
        replace_paragraph_text_preserve(doc.paragraphs[61 + idx], f"{name} – {seat}", bold=False, size_pt=12)

    # ------------------------------------------------------------------
    # 2. CAPTURE CHAPTER ANCHOR PARAGRAPHS BEFORE INSERTIONS
    # ------------------------------------------------------------------
    p_abstract = doc.paragraphs[68]
    p_intro = doc.paragraphs[71]
    p_lit = doc.paragraphs[73]
    p_prob = doc.paragraphs[79]
    p_srs = doc.paragraphs[82]
    p_flow = doc.paragraphs[83]
    p_req = doc.paragraphs[87]
    p_arch = doc.paragraphs[90]
    p_hld = doc.paragraphs[91]
    p_impl = doc.paragraphs[92]
    p_algo = doc.paragraphs[94]
    p_gui = doc.paragraphs[126]
    p_plan = doc.paragraphs[128]
    p_conc = doc.paragraphs[139]
    p_bib = doc.paragraphs[142]

    # Clean chapter headings formatting
    replace_paragraph_text_preserve(p_intro, "1. Introduction", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_lit, "2. Literature Survey", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_prob, "3. Problem Statement / Definition", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_srs, "4. Software Requirement Specification (In SRS Documentation only)", bold=True, size_pt=14)
    replace_paragraph_text_preserve(p_flow, "5. Flowchart", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_req, "6. Project Requirement Specification", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_arch, "7. Proposed System Architecture", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_hld, "8. High Level Design of the Project (DFD, UML, ER Diagrams)", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_impl, "9. System Implementation – Code Documentation", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_algo, "9.1 Algorithm Style & Detailed Methodologies", bold=True, size_pt=13)
    replace_paragraph_text_preserve(p_gui, "10. Proposed GUI / Working Modules / Experimental Results (Stage I)", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_plan, "11. Project Plan", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_conc, "12. Conclusion", bold=True, size_pt=16)
    replace_paragraph_text_preserve(p_bib, "13. Bibliography in IEEE Format", bold=True, size_pt=16)

    # ------------------------------------------------------------------
    # 3. POPULATE ABSTRACT & FRONT MATTER (ABBREVIATIONS / LISTS)
    # ------------------------------------------------------------------
    insert_body(
        p_intro,
        "Small and medium-sized retailers frequently rely on intuition or static markup rules when setting selling prices and promotional discounts. Without quantitative demand insights or systematic guardrails, manual pricing can erode profit margins, violate Maximum Retail Price (MRP) limits, or create stock mismatches. This Project Stage I report presents PriceWise, an interpretable AI-based decision-support framework for integrated dynamic pricing and promotion optimization in retail.",
    )
    insert_body(
        p_intro,
        "In Stage I, five foundational modules have been implemented and verified: (1) Retailer and Sales Data Management with JWT authentication and flexible CSV column mapping/validation; (2) Data Processing and Product Analytics with category breakdowns and rule-based data sufficiency classification (ML READY, LIMITED DATA, COLD START); (3) Demand Forecasting for a 7-day horizon comparing Seasonal Naive, Random Forest, and XGBoost on chronological splits using MAE, RMSE, and WAPE with Joblib persistence; (4) Price-Response Estimation evaluating price- and promotion-conditioned demand with uncertainty bounds and explicit observational non-causal disclaimers; and (5) Business Constraint Management enforcing Cost Price, MRP, Maximum Discount %, Minimum Margin %, Maximum Permitted Price Change %, and Available Inventory. PriceWise strictly recommends feasible pricing strategies and never alters store prices automatically.",
    )

    insert_sub_heading(p_intro, "List of Abbreviations")
    insert_table_before(
        doc,
        p_intro,
        ["Abbreviation", "Full Form"],
        [
            ["AI / XAI", "Artificial Intelligence / Explainable Artificial Intelligence"],
            ["DSS", "Decision Support System"],
            ["MRP", "Maximum Retail Price"],
            ["MAE / RMSE / WAPE", "Mean Absolute Error / Root Mean Squared Error / Weighted Absolute Percentage Error"],
            ["RF / XGBoost", "Random Forest / Extreme Gradient Boosting"],
            ["CSV", "Comma-Separated Values"],
            ["JWT", "JSON Web Token"],
            ["REST API", "Representational State Transfer Application Programming Interface"],
            ["ORM", "Object-Relational Mapping (SQLAlchemy)"],
            ["DFD / UML / ER", "Data Flow Diagram / Unified Modeling Language / Entity-Relationship"],
        ],
        col_widths=[1.8, 4.9],
    )

    # ------------------------------------------------------------------
    # 4. CHAPTER 1: INTRODUCTION (AIM & OBJECTIVES)
    # ------------------------------------------------------------------
    insert_sub_heading(p_lit, "1.1 Overview")
    insert_body(
        p_lit,
        "Pricing and promotion planning are among the highest-leverage decisions in retail operations. While large e-commerce platforms deploy automated enterprise pricing engines, independent supermarkets and small retailers face major barriers: limited historical price variation, fragmented CSV transaction exports with inconsistent column headers, and strict operational constraints such as unit cost, MRP ceilings, margin floors, and inventory limits. PriceWise bridges this gap through a web-based, interpretable decision-support platform that combines historical analytics, machine learning demand estimation, and mathematical business constraint verification.",
    )
    insert_sub_heading(p_lit, "1.2 Aim")
    insert_body(
        p_lit,
        "To design and implement an interpretable, constraint-aware AI decision-support system (PriceWise) that ingests retailer sales histories, forecasts short-term product demand, estimates price- and promotion-conditioned demand responses, and strictly enforces business and inventory constraints before recommending pricing actions.",
    )
    insert_sub_heading(p_lit, "1.3 Objectives (Stage I Implemented & Stage II Planned)")
    insert_bullet(p_lit, "Retailer & CSV Data Management (Implemented – Module 1): ", "Provide secure JWT-authenticated shop management and flexible CSV upload with interactive column mapping, Pandas validation, deduplication, and data cleaning.")
    insert_bullet(p_lit, "Product & Category Analytics (Implemented – Module 2): ", "Compute product-wise and category-wise sales metrics, price variation statistics, and transparent data sufficiency classification (ML READY, LIMITED DATA, COLD START).")
    insert_bullet(p_lit, "7-Day Demand Forecasting (Implemented – Module 3): ", "Engineer lag, rolling, calendar, and price features; chronologically train and benchmark Seasonal Naive, Random Forest, and XGBoost using MAE, RMSE, and WAPE; persist best models via Joblib.")
    insert_bullet(p_lit, "Price-Response Estimation (Implemented – Module 4): ", "Estimate demand across candidate prices and promotions (No Promotion vs. Percentage Discount) with uncertainty intervals, low-variation warnings, and observational non-causal disclaimers.")
    insert_bullet(p_lit, "Business Constraint Management (Implemented – Module 5): ", "Enforce Cost Price, MRP, Max Discount %, Min Margin %, Max Permitted Price Change %, and Available Inventory, detecting conflicting constraints mathematically.")
    insert_bullet(p_lit, "Integrated Profit Optimization & Explainability (Planned – Stage II, Modules 6–9): ", "Integrate inventory-capped gross-profit ranking, SHAP explanations, interactive What-If simulation, and recommendation approval history.")

    # ------------------------------------------------------------------
    # 5. CHAPTER 2: LITERATURE SURVEY (TABLE 2 + TABLE 3)
    # ------------------------------------------------------------------
    lit_rows = [
        ("1.", "Dynamic Pricing in the Presence of Inventory Considerations", "W. Elmaghraby, P. Keskinocak", "Management Science, Vol. 49, No. 10 (2003)", "Reviews dynamic pricing models under finite inventory constraints, highlighting the gap between theoretical unconstrained pricing and real retail stock limits."),
        ("2.", "XGBoost: A Scalable Tree Boosting System", "T. Chen, C. Guestrin", "Proc. 22nd ACM SIGKDD (2016)", "Introduces regularized gradient boosted decision trees capable of modeling non-linear tabular retail interactions with high accuracy and efficiency."),
        ("3.", "A Unified Approach to Interpreting Model Predictions", "S. M. Lundberg, S.-I. Lee", "NeurIPS, Vol. 30 (2017)", "Proposes SHAP (SHapley Additive exPlanations) for model-agnostic local and global feature attribution, enabling transparent AI explanations."),
        ("4.", "The M5 Accuracy Competition: Results, Findings, and Conclusions", "S. Makridakis et al.", "Int. Journal of Forecasting, Vol. 38, No. 4 (2022)", "Demonstrates effectiveness of tree-based ML models (gradient boosting / random forests) with lag, rolling, calendar, and price features over naive baselines on Walmart retail data."),
    ]
    for i in range(2):
        for c_i, val in enumerate(lit_rows[i]):
            replace_paragraph_text_preserve(t2.rows[i + 1].cells[c_i].paragraphs[0], val, bold=False, size_pt=9.5)
    for i in range(2):
        for c_i, val in enumerate(lit_rows[i + 2]):
            replace_paragraph_text_preserve(t3.rows[i].cells[c_i].paragraphs[0], val, bold=False, size_pt=9.5)

    insert_sub_heading(p_prob, "2.1 Research Gap Identified")
    insert_body(
        p_prob,
        "Existing literature treats demand forecasting, price-response modeling, constraint satisfaction, and explainable AI largely in isolation. Commercial dynamic pricing tools also operate as automated black boxes that ignore small-retailer constraints (MRP laws, strict minimum margins, max price jump rules, and sparse/cold-start SKU histories). PriceWise addresses this gap by integrating flexible data ingestion, sufficiency auditing, chronological ML benchmarking, price-response uncertainty warnings, and strict hard-boundary constraint enforcement in one decision-support workflow.",
    )

    # ------------------------------------------------------------------
    # 6. CHAPTER 3: PROBLEM STATEMENT / DEFINITION
    # ------------------------------------------------------------------
    insert_body(
        p_srs,
        "Design and develop 'An Interpretable AI Framework for Integrated Dynamic Pricing and Promotion Optimization in Retail (PriceWise)' — a web-based decision-support system for small and medium-sized retailers. Given historical transaction records (Date, Product_ID, Selling_Price, Units_Sold, Promotion_Type, Discount_Percentage, Cost_Price, MRP, Inventory), the system must validate and clean data, classify product data sufficiency, forecast 7-day demand, estimate demand across candidate prices and promotions, and enforce retailer-defined pricing constraints (Cost, MRP, Max Discount %, Min Margin %, Max Permitted Price Change %, Available Stock) so that only feasible, profit-aligned pricing recommendations are presented without automatically altering store prices.",
    )

    # ------------------------------------------------------------------
    # 7. CHAPTER 4: SRS REFERENCE
    # ------------------------------------------------------------------
    insert_body(
        p_flow,
        "Detailed IEEE-830 Software Requirement Specifications (actors, use-case scenarios, API data contracts, and non-functional constraints) are maintained separately in the SRS documentation as per SPPU Stage I guidelines. A concise project requirement summary is provided in Chapter 6.",
    )

    # ------------------------------------------------------------------
    # 8. CHAPTER 5: FLOWCHART
    # ------------------------------------------------------------------
    insert_body(
        p_req,
        "Figure 5.1 illustrates the end-to-end operational flow of PriceWise implemented across Modules 1–5 in Stage I, alongside the planned Stage II optimization and explainability pipeline:",
    )
    insert_code_box(
        p_req,
        "                     [START: Retailer Login / Shop Selection (Module 1)]\n"
        "                                          |\n"
        "                                          v\n"
        "                [Upload Historical CSV -> Column Mapping -> Pandas Cleaning]\n"
        "                                          |\n"
        "                                          v\n"
        "           [Product & Category Analytics + Data Sufficiency Audit (Module 2)]\n"
        "                   /                      |                      \\\n"
        "                  v                       v                       v\n"
        "            [ML READY]             [LIMITED DATA]           [COLD START]\n"
        "                  \\                       |                       /\n"
        "                   v                      v                      v\n"
        "        [Module 3: Demand Forecasting (Seasonal Naive / RF / XGBoost -> 7d)]\n"
        "                                          |\n"
        "                                          v\n"
        "        [Module 4: Price-Response Estimation (Price + Promo + Uncertainty)]\n"
        "                                          |\n"
        "                                          v\n"
        "        [Module 5: Business Constraint Engine (Cost, MRP, Disc, Margin, ΔP)]\n"
        "                                          |\n"
        "                           Is P_min_eff <= P_max_eff ?\n"
        "                            /                      \\\n"
        "                          YES                       NO\n"
        "                          /                          \\\n"
        "                         v                            v\n"
        "        [Valid Feasible Price Range]     [Constraint Conflict Alert]\n"
        "                         |\n"
        "                         v\n"
        "   [Stage II Planned: Profit Optimizer (Mod 6) -> SHAP (Mod 7) -> Dashboard]",
    )

    # ------------------------------------------------------------------
    # 9. CHAPTER 6: PROJECT REQUIREMENT SPECIFICATION
    # ------------------------------------------------------------------
    insert_sub_heading(p_arch, "6.1 Hardware & Software Requirements")
    insert_table_before(
        doc,
        p_arch,
        ["Layer / Component", "Technology / Specification Used in PriceWise", "Purpose"],
        [
            ["Development Hardware", "Multi-core CPU (Apple Silicon / x86_64), 8+ GB RAM, 500 MB free disk", "Local training, Vite bundling, FastAPI serving"],
            ["Frontend Framework", "React 18.3, Vite 6.0, Tailwind CSS 3.4, Recharts 2.15, Axios 1.7", "Dark SaaS dashboard, interactive charts, routing"],
            ["Backend & API", "Python 3.13, FastAPI 0.142, Uvicorn 0.54, Pydantic 2.13", "Async REST APIs, schema validation, OpenAPI docs"],
            ["Database & ORM", "SQLite 3 (pricewise.db), SQLAlchemy 2.1", "Relational persistence & future PostgreSQL portability"],
            ["Data & Machine Learning", "Pandas 3.0, NumPy 2.5, Scikit-learn 1.9, XGBoost 3.4, Joblib 1.6", "CSV cleaning, feature engineering, model training & storage"],
            ["Security & Testing", "python-jose (JWT), passlib + bcrypt 4.0.1, Pytest 9.1", "Password hashing, bearer auth, automated unit tests"],
        ],
        col_widths=[1.6, 2.7, 2.4],
    )
    insert_sub_heading(p_arch, "6.2 Functional & Non-Functional Requirements")
    insert_bullet(p_arch, "Functional (Stage I): ", "Authenticated single-shop onboarding; flexible CSV upload & mapping; validation summary; product/category analytics; chronological 7-day demand forecasting; price-response curve estimation; strict backend constraint verification.")
    insert_bullet(p_arch, "Non-Functional: ", "Passwords hashed with bcrypt; user-scoped data isolation via JWT dependencies; strict non-leakage chronological splits; human-in-the-loop decision support (zero autonomous price execution).")

    # ------------------------------------------------------------------
    # 10. CHAPTER 7: PROPOSED SYSTEM ARCHITECTURE
    # ------------------------------------------------------------------
    insert_body(
        p_hld,
        "PriceWise adopts a modular three-tier client–REST API–persistence architecture separating presentation, business/ML logic, and relational data storage:",
    )
    insert_code_box(
        p_hld,
        "+--------------------------------------------------------------------------+\n"
        "|                 PRESENTATION LAYER: React + Vite (Port 3000)             |\n"
        "|  Login/Shop | Upload & Mapping | Analytics | Forecasting | Price-Resp |  |\n"
        "|  AuthContext & ShopContext | Recharts Visualizations | Axios Client      |\n"
        "+--------------------------------------------------------------------------+\n"
        "                                    |  HTTP / JSON + JWT Bearer Token\n"
        "                                    v\n"
        "+--------------------------------------------------------------------------+\n"
        "|                APPLICATION LAYER: FastAPI Backend (Port 8000)            |\n"
        "|  Routers: /auth, /shops, /uploads, /products, /analytics,                |\n"
        "|           /forecasting, /price-response, /constraints                    |\n"
        "|  Services: CSVService | ProductAnalysisService | ConstraintEngine        |\n"
        "|  ML Layer: DemandForecasterPipeline (Mod 3) | PriceResponseEstimator (4) |\n"
        "+--------------------------------------------------------------------------+\n"
        "                   | SQLAlchemy ORM                       | Joblib Artifacts\n"
        "                   v                                      v\n"
        "+------------------------------------+   +---------------------------------+\n"
        "|   SQLite Database (pricewise.db)   |   |  Model Store (saved_models/)    |\n"
        "|  users, shops, products,           |   |  forecast_shop_*_prod_*.joblib  |\n"
        "|  sales_records, constraints, ...   |   |  price_response_*.joblib        |\n"
        "+------------------------------------+   +---------------------------------+",
    )

    # ------------------------------------------------------------------
    # 11. CHAPTER 8: HIGH LEVEL DESIGN (DFD, UML, ER DIAGRAMS)
    # ------------------------------------------------------------------
    insert_sub_heading(p_impl, "8.1 Data Flow Overview (DFD Level 0 & Level 1)")
    insert_body(
        p_impl,
        "At DFD Level 0, the Retailer interacts with the PriceWise System by providing Credentials, Sales CSVs, and Business Constraints, receiving Cleaned Summaries, Analytics Charts, 7-Day Demand Forecasts, Price-Response Curves, and Feasible Price Ranges. At Level 1, the system decomposes into five Stage I processes: (P1) Auth & Shop Management, (P2) CSV Ingestion & Cleaning, (P3) Product & Category Analytics, (P4) Demand Forecasting & Price-Response ML Pipeline, and (P5) Constraint Evaluation Engine.",
    )
    insert_sub_heading(p_impl, "8.2 Database Schema & Entity-Relationship (ER) Design")
    insert_body(
        p_impl,
        "The SQLite database (pricewise.db) implements 8 normalized SQLAlchemy tables with cascading foreign keys:",
    )
    insert_table_before(
        doc,
        p_impl,
        ["Table Name", "Primary Key", "Foreign Keys", "Stored Data & Purpose"],
        [
            ["users", "user_id", "-", "Retailer name, unique email, bcrypt password_hash"],
            ["shops", "shop_id", "user_id -> users", "Shop name, business type, user ownership isolation"],
            ["csv_uploads", "upload_id", "shop_id -> shops", "Filename, total/valid/duplicate/invalid row counts"],
            ["products", "product_id", "shop_id -> shops", "SKU code, product name, category, current_price, sufficiency status"],
            ["sales_records", "record_id", "product_id, upload_id", "sale_date, selling_price, quantity_sold, promotion, discount_pct, inventory"],
            ["product_constraints", "constraint_id", "product_id (unique)", "cost_price, mrp, max_discount_pct, min_margin_pct, max_price_change_pct, available_stock"],
            ["trained_models", "model_id", "product_id -> products", "task_type, model_name, is_selected, MAE, RMSE, WAPE, artifact_path"],
            ["recommendation_scenarios", "scenario_id", "product_id -> products", "Candidate price, demand, revenue, profit, rank (Stage II expansion)"],
        ],
        col_widths=[1.6, 1.0, 1.5, 2.6],
    )

    # ------------------------------------------------------------------
    # 12. CHAPTER 9: SYSTEM IMPLEMENTATION & ALGORITHM STYLE
    # ------------------------------------------------------------------
    insert_body(
        p_algo,
        "The Stage I backend is modularized under backend/app/ separating routers, Pydantic schemas, SQLAlchemy models, services, constraint_engine, and ml modules.",
    )
    insert_body(
        p_gui,
        "Algorithm 1 — Data Sufficiency Classification (ProductAnalysisService): Given historical record count N, distinct price count P_u, history span D_span (days), and non-zero sales count N_nz: classify COLD START if N=0 or N_nz=0; ML READY if N>=30, D_span>=60, P_u>=3, and N_nz>=15; otherwise LIMITED DATA.",
    )
    insert_body(
        p_gui,
        "Algorithm 2 — Chronological Demand Forecasting & 7-Day Prediction (DemandForecasterPipeline): Aggregate transactions daily; engineer shifted lags (lag_1, lag_7, lag_14), shifted rolling stats (rolling_mean_7, rolling_std_7, rolling_mean_14), calendar features (day_of_week, is_weekend, day_of_month, month, week_of_year), and price/promo indicators. Split chronologically (70/15/15 or 75/25) with zero future leakage. Train Seasonal Naive, Random Forest, and XGBoost; evaluate MAE, RMSE, and WAPE = 100 * sum(|y - y_hat|) / sum(|y|). Persist the lowest-WAPE model via joblib.dump() and iterate 7 steps forward to predict next 7-day demand.",
    )
    insert_body(
        p_gui,
        "Algorithm 3 — Price-Response Estimation (PriceResponseEstimator): Verify price variation sufficiency (distinct_prices >= 3, price_std > 0.01). Train Random Forest and XGBoost on features [selling_price, price_to_mrp_ratio, discount_pct, is_promo, baseline_rolling_7, day_of_week, is_weekend, month] using an 80/20 chronological split. Generate candidate (price, promotion) combinations and compute tree-ensemble / residual uncertainty intervals alongside an explicit observational non-causal disclaimer.",
    )
    insert_body(
        p_gui,
        "Algorithm 4 — Business Constraint Evaluation (ConstraintEngine):",
    )
    insert_code_box(
        p_gui,
        "Inputs: Cost (C), MRP (M), Max Discount (D_max %), Min Margin (R_min %),\n"
        "        Max Price Change (Delta_max %), Current Price (P_0), Stock (Q_stock)\n"
        "Lower Bounds:\n"
        "  B_cost   = C\n"
        "  B_disc   = M * (1 - D_max / 100)\n"
        "  B_margin = C / (1 - R_min / 100)       [requires R_min < 100]\n"
        "  B_chg_lo = P_0 * (1 - Delta_max / 100) [if Delta_max and P_0 set]\n"
        "Upper Bounds:\n"
        "  U_mrp    = M\n"
        "  U_chg_hi = P_0 * (1 + Delta_max / 100) [if Delta_max and P_0 set]\n"
        "Feasible Range:\n"
        "  P_min = max(B_cost, B_disc, B_margin, B_chg_lo)\n"
        "  P_max = min(U_mrp, U_chg_hi)\n"
        "  Valid iff P_min <= P_max and C <= M; else output explicit conflict diagnostics.",
    )

    # ------------------------------------------------------------------
    # 13. CHAPTER 10: WORKING MODULES & EXPERIMENTAL RESULTS
    # ------------------------------------------------------------------
    insert_body(
        p_plan,
        "All five Stage I modules are implemented as working full-stack features and verified via unit tests, API integration tests, and browser UI testing on a clearly labelled synthetic demonstration dataset (synthetic_retail_pricing_promotion.csv, 180 daily observations per ML READY SKU; synthetic observations are not represented as real retailer evidence).",
    )
    insert_sub_heading(p_plan, "10.1 Module 3 Experimental Forecasting Results (Chronological Holdout)")
    insert_table_before(
        doc,
        p_plan,
        ["Product (Sufficiency)", "Seasonal Naive WAPE", "Random Forest WAPE", "XGBoost WAPE", "Selected Model & 7d Forecast"],
        [
            ["Amul Milk 1L (ML READY)", "20.23% (MAE 7.72)", "7.33% (MAE 2.80)", "8.65% (MAE 3.30)", "XGBoost (Val WAPE 12.97%) | 232.46 units"],
            ["Whole Wheat Bread (ML READY)", "23.98% (MAE 11.72)", "7.63% (MAE 3.73)", "6.88% (MAE 3.36)", "XGBoost | 275.41 units"],
            ["Butter Biscuits 200g (ML READY)", "16.91% (MAE 14.12)", "8.56% (MAE 7.15)", "6.96% (MAE 5.81)", "XGBoost | 631.57 units"],
            ["Rolled Oats 1kg (ML READY)", "16.70% (MAE 3.48)", "7.42% (MAE 1.55)", "9.10% (MAE 1.90)", "Random Forest | 155.85 units"],
            ["Mango Juice 1L (LIMITED DATA)", "20.90% (MAE 2.80)", "23.41% (MAE 3.14)", "19.10% (MAE 2.56)", "XGBoost | 83.58 units"],
        ],
        col_widths=[1.7, 1.2, 1.2, 1.1, 1.5],
    )
    insert_sub_heading(p_plan, "10.2 Module 4 & Module 5 Verification Summary")
    insert_body(
        p_plan,
        "In Module 4 price-response chronological validation on Amul Milk 1L (5 distinct price levels, 132 promotional records), Random Forest achieved Test MAE 3.457 / RMSE 4.122 / WAPE 9.09%, compared with XGBoost Test MAE 3.663 / RMSE 4.397 / WAPE 9.63%. Automated Pytest verification (11/11 test cases passing in 2.21s) confirmed Module 5 constraint math across valid ranges, margin/MRP conflicts, max permitted price change tightening/conflicts, negative input rejection, CSV deduplication, and 7-day Joblib predictions.",
    )
    insert_image_with_caption(p_plan, SCREENSHOT_M3, "Figure 10.1: Module 3 — Demand Forecasting 7-Day Prediction & Model Comparison UI")
    insert_image_with_caption(p_plan, SCREENSHOT_M4, "Figure 10.2: Module 4 — Price-Response Curve & Chronological Validation Errors UI")

    # ------------------------------------------------------------------
    # 14. CHAPTER 11: PROJECT PLAN (STAGE I & STAGE II)
    # ------------------------------------------------------------------
    insert_table_before(
        doc,
        p_conc,
        ["Timeline", "Planned Phase & Deliverables", "Status"],
        [
            ["Month 1 (Stage I)", "Literature survey, research gap analysis, architecture, database schema, Module 1 (Auth & CSV pipeline)", "Completed"],
            ["Month 2 (Stage I)", "Module 2 (Product & Category Analytics, Data Sufficiency) & Module 3 (Demand Forecasting + Joblib)", "Completed"],
            ["Month 3 (Stage I/II)", "Module 4 (Price-Response Estimation), Module 5 (Business Constraint Engine + Unit Tests)", "Completed (Stage I)"],
            ["Month 4 (Stage II)", "Module 6 (Integrated Gross-Profit Optimizer), Module 7 (SHAP Explainability), Module 8 (What-If Simulation)", "Planned (Stage II)"],
            ["Month 5 (Stage II)", "Module 9 (Recommendation History & Approval UI), End-to-End Evaluation, Research Paper & Final Defense", "Planned (Stage II)"],
        ],
        col_widths=[1.3, 4.1, 1.3],
    )

    # ------------------------------------------------------------------
    # 15. CHAPTER 12: CONCLUSION
    # ------------------------------------------------------------------
    insert_body(
        p_bib,
        "Project Stage I successfully established the end-to-end engineering and modeling foundation of PriceWise across Modules 1–5. All core workflows—from JWT-secured CSV ingestion and rule-based sufficiency auditing to chronological 7-day demand forecasting (Seasonal Naive, Random Forest, XGBoost), price-conditioned demand estimation with non-causal disclaimers, and strict mathematical constraint validation—are implemented, verified via 11 passing Pytest cases, and live-tested in the web interface. On the synthetic demonstration benchmark, ML forecasting models reduced test WAPE from 16.70%–23.98% (Seasonal Naive) down to 6.88%–8.65%. Stage II will build directly on this foundation to add inventory-capped gross-profit optimization, SHAP explainability, interactive What-If simulation, and recommendation approval history.",
    )

    # ------------------------------------------------------------------
    # 16. CHAPTER 13: BIBLIOGRAPHY IN IEEE FORMAT
    # ------------------------------------------------------------------
    refs = [
        "[1] W. Elmaghraby and P. Keskinocak, \"Dynamic Pricing in the Presence of Inventory Considerations: Research Overview, Current Practices, and Future Directions,\" Management Science, vol. 49, no. 10, pp. 1287–1309, Oct. 2003.",
        "[2] T. Chen and C. Guestrin, \"XGBoost: A Scalable Tree Boosting System,\" in Proc. 22nd ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining (KDD), San Francisco, CA, USA, 2016, pp. 785–794.",
        "[3] S. M. Lundberg and S.-I. Lee, \"A Unified Approach to Interpreting Model Predictions,\" in Advances in Neural Information Processing Systems (NeurIPS), vol. 30, 2017, pp. 4765–4774.",
        "[4] S. Makridakis, E. Spiliotis, and V. Assimakopoulos, \"The M5 Accuracy Competition: Results, Findings, and Conclusions,\" International Journal of Forecasting, vol. 38, no. 4, pp. 1346–1364, Oct.–Dec. 2022.",
        "[5] L. Breiman, \"Random Forests,\" Machine Learning, vol. 45, no. 1, pp. 5–32, Oct. 2001.",
        "[6] R. Phillips, Pricing and Revenue Optimization, 2nd ed. Stanford, CA, USA: Stanford University Press, 2021.",
    ]
    # Insert directly at the end after p_bib
    for ref in refs:
        p_r = doc.add_paragraph()
        p_r.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_r.paragraph_format.left_indent = Inches(0.35)
        p_r.paragraph_format.first_line_indent = Inches(-0.35)
        p_r.paragraph_format.line_spacing = 1.25
        p_r.paragraph_format.space_after = Pt(5)
        rr = p_r.add_run(ref)
        rr.font.name = "Times New Roman"
        rr.font.size = Pt(11.5)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    doc.save(OUT_PATH)
    print(f"Stage 1 Report saved successfully to: {OUT_PATH}")


if __name__ == "__main__":
    build_stage1_report()
