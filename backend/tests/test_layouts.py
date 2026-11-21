"""Regression tests for real-world resume layouts (all people fictional)."""
import fitz

from app.services.documents import extract_text
from app.services.resume_parser import parse_resume


def _two_column_pdf() -> bytes:
    """Sidebar (contact, skills, languages) on the left, main column on the right; jobs have
    single years and there is no 'Experience' heading - the layout that broke the v1 parser."""
    doc = fitz.open()
    page = doc.new_page()  # 595 x 842
    sidebar = [
        "Kavya", "Team Leader", "Executive", "kavya.example@example.com", "9876501234",
        "Madurai, India", "SKILLS", "MS Office (Word, Excel)", "Customer Service", "Time Management &", "Multitasking",
        "CRM Tools", "LANGUAGES", "English", "Tamil",
    ]
    main = [
        "PROFILE",
        "Dedicated administrative and telecalling executive with experience in customer communication, lead generation and office administration.",
        "EDUCATION",
        "Lotus Arts College for Women", "2016", "BA Corporate Economics", "Madurai, Tamilnadu",
        "Team Leader & Business Development Executive", "2024", "Brightside Realty Services",
        "Managing client enquiries and lead follow-ups across both platforms.",
        "Tele Calling Voice Process", "2021", "Northwind Cable Networks - Madurai",
        "Handled inbound and outbound customer calls and email support.",
        "Admin Backend Process", "2016", "Silverline Office Solutions",
        "Managed daily office administration, documentation and record maintenance.",
    ]
    y = 60
    for line in main:
        page.insert_textbox(fitz.Rect(230, y, 565, y + 40), line, fontsize=10)
        y += 36 if len(line) > 60 else 24
    y = 60
    for line in sidebar:
        page.insert_textbox(fitz.Rect(30, y, 200, y + 30), line, fontsize=10)
        y += 24
    data = doc.tobytes()
    doc.close()
    return data


def test_two_column_resume_without_experience_heading():
    text, _ = extract_text(_two_column_pdf(), "pdf")
    p = parse_resume(text)
    assert p["full_name"] == "Kavya"
    assert p["email"] == "kavya.example@example.com"
    assert p["phone"] and "9876501234" in p["phone"].replace(" ", "")
    titles = [e["title"] for e in p["experience"]]
    assert titles == ["Team Leader & Business Development Executive", "Tele Calling Voice Process", "Admin Backend Process"]
    assert p["experience"][0]["company"] == "Brightside Realty Services"
    assert p["total_experience_years"] >= 8  # 2016 -> 2024+, estimated
    assert "employment date ranges" in p["missing_fields"]
    assert len(p["education"]) == 1
    edu = p["education"][0]
    assert edu["degree"] == "BA Corporate Economics" and edu["institution"] == "Lotus Arts College for Women"
    assert edu["year"] == "2016" and edu["level"] == 2
    assert "Excel" in p["skills"] and "Customer Service" in p["skills"]
    assert not any(s.endswith("&") or s.startswith(")") or s == "LANGUAGES" for s in p["skills"])
    assert "English" not in p["skills"]  # languages are not skills


def test_single_column_resume_still_reads_in_order():
    doc = fitz.open()
    page = doc.new_page()
    lines = ["Ravi Example", "ravi@example.com | +91 98000 11111", "Experience",
             "Developer | Acme | 2019 - 2023", "Python and SQL work across many internal services and tools", "Education",
             "B.Tech Computer Science | Example University | 2019"]
    y = 60
    for ln in lines:
        page.insert_textbox(fitz.Rect(56, y, 540, y + 30), ln, fontsize=10)
        page.insert_textbox(fitz.Rect(470, y, 540, y + 30), "", fontsize=10)
        y += 26
    text, _ = extract_text(doc.tobytes(), "pdf")
    p = parse_resume(text)
    assert p["full_name"] == "Ravi Example"
    assert p["experience"][0]["company"] == "Acme"
    assert p["total_experience_years"] == 5.0
