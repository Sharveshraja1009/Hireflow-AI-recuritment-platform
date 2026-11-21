"""Generate synthetic resume documents (PDF via PyMuPDF, DOCX via python-docx).

All people below are fictional. Emails use the reserved example.com domain.
"""
from pathlib import Path

import fitz
from docx import Document
from docx.shared import Pt

CANDIDATES = [
    # name, location, job_key, fmt, summary, skills, roles[(title, company, start, end, bullets)], education, projects, certs, achievements
    dict(name="Aarav Menon", loc="Bengaluru", job="fullstack", fmt="pdf",
         summary="Full-stack engineer with 7 years building SaaS products end to end.",
         skills="React, TypeScript, Node.js, PostgreSQL, REST APIs, Docker, AWS, GraphQL, Git, Testing",
         roles=[("Senior Software Engineer", "CloudNest Labs", "Jan 2021", "Present", ["Led a team of 4 building a React + TypeScript analytics dashboard", "Designed REST APIs in Node.js serving 2M requests/day", "Migrated services to Docker on AWS ECS"]),
                ("Software Engineer", "Brightpath Systems", "Jun 2018", "Dec 2020", ["Built PostgreSQL-backed billing service", "Introduced GraphQL gateway"])],
         edu="B.Tech Computer Science | National Institute of Engineering | 2018",
         projects=["OpenBoard: Real-time collaborative whiteboard using React and WebSockets"],
         certs=["AWS Certified Developer - Associate"], ach=["Hackathon winner, CloudNest internal hack week 2022"]),
    dict(name="Meera Iyer", loc="Chennai", job="fullstack", fmt="docx",
         summary="Frontend-leaning full-stack developer focused on accessible interfaces.",
         skills="React, TypeScript, JavaScript, HTML, CSS, Tailwind CSS, Node.js, Figma, Jest",
         roles=[("Frontend Engineer", "PixelForge Studio", "Mar 2020", "Present", ["Built a component library in React and Tailwind CSS", "Improved Lighthouse accessibility score to 98", "Wrote Node.js BFF for the mobile web app"]),
                ("Web Developer", "Kite Digital", "Jul 2018", "Feb 2020", ["Delivered 20+ marketing sites in JavaScript and CSS"])],
         edu="B.E. Information Technology | Coastal Institute of Technology | 2018",
         projects=["A11y Lint: Browser extension that flags accessibility issues"], certs=[], ach=["Speaker at a regional frontend meetup"]),
    dict(name="Rohan Kapoor", loc="Pune", job="fullstack", fmt="pdf",
         summary="Backend engineer with Java and Spring Boot experience moving into full-stack work.",
         skills="Java, Spring Boot, MySQL, REST APIs, Microservices, Docker, Kubernetes, React",
         roles=[("Backend Engineer", "Ledgerly Fintech", "Aug 2019", "Present", ["Built Spring Boot microservices for payments", "Owned MySQL schema design and performance tuning", "Contributed React screens to the admin portal"])],
         edu="B.Tech Electronics | Western Engineering College | 2019",
         projects=["PayFlow: Microservice reference architecture on Kubernetes"], certs=["Oracle Certified Professional Java SE"], ach=[]),
    dict(name="Sneha Kulkarni", loc="Hyderabad", job="fullstack", fmt="docx",
         summary="Junior developer with strong fundamentals in JavaScript and React.",
         skills="JavaScript, React, HTML, CSS, Node.js, Express, MongoDB, Git",
         roles=[("Associate Software Developer", "Tranquil Apps", "Jul 2023", "Present", ["Built React features for a booking platform", "Wrote Express endpoints backed by MongoDB"])],
         edu="B.Sc Computer Science | Lakeside University | 2023",
         projects=["StudyBuddy: MERN stack app for organizing study groups"], certs=[], ach=["University coding contest - 2nd place"]),
    dict(name="Vikram Das", loc="Remote", job="fullstack", fmt="pdf",
         summary="Product-minded engineer; 9 years across startups, strong in TypeScript and system design.",
         skills="TypeScript, React, Node.js, PostgreSQL, Redis, GraphQL, AWS, Terraform, System Design, Leadership, CI/CD",
         roles=[("Engineering Lead", "Orbitly", "Feb 2020", "Present", ["Lead for 8 engineers on a TypeScript monorepo", "Designed event-driven system on AWS with PostgreSQL and Redis"]),
                ("Full Stack Developer", "Quickcart", "May 2015", "Jan 2020", ["Built React storefront and Node.js order services", "Set up CI/CD pipelines"])],
         edu="M.Tech Software Engineering | Central Institute of Technology | 2015",
         projects=["Edge Cache: Open-source GraphQL caching layer"], certs=["AWS Solutions Architect - Associate"], ach=["Grew platform to 1M monthly users"]),
    dict(name="Ananya Rao", loc="Bengaluru", job="ml", fmt="pdf",
         summary="Machine learning engineer specialising in NLP and LLM applications.",
         skills="Python, Machine Learning, Deep Learning, PyTorch, NLP, LLMs, LangChain, SQL, Docker, AWS, Pandas, NumPy",
         roles=[("Machine Learning Engineer", "Insightful AI", "Apr 2021", "Present", ["Fine-tuned transformer models in PyTorch for document classification", "Built retrieval-augmented LLM pipeline with LangChain", "Deployed models with Docker on AWS"]),
                ("Data Scientist", "Metricore", "Jul 2019", "Mar 2021", ["Built churn models with scikit-learn and Pandas"])],
         edu="M.Tech Artificial Intelligence | Institute of Advanced Computing | 2019",
         projects=["ResumeLens: NLP pipeline for structured information extraction"], certs=["TensorFlow Developer Certificate"], ach=["Published paper at a national NLP workshop"]),
    dict(name="Karthik Subramanian", loc="Coimbatore", job="ml", fmt="docx",
         summary="Computer vision engineer with production deployment experience.",
         skills="Python, Computer Vision, Deep Learning, TensorFlow, PyTorch, Docker, Linux, NumPy",
         roles=[("Computer Vision Engineer", "VisionWorks", "Jan 2020", "Present", ["Built defect detection models in TensorFlow", "Optimised PyTorch inference on edge devices running Linux"])],
         edu="B.E. Electronics and Communication | Southern College of Engineering | 2019",
         projects=["ShelfScan: Retail shelf monitoring with object detection"], certs=[], ach=[]),
    dict(name="Fatima Sheikh", loc="Mumbai", job="ml", fmt="pdf",
         summary="Data scientist transitioning into ML engineering, strong statistics background.",
         skills="Python, Machine Learning, scikit-learn, Pandas, SQL, Spark, Tableau, Data Analysis",
         roles=[("Data Scientist", "RetailMind Analytics", "Jun 2021", "Present", ["Built demand forecasting models with scikit-learn", "Processed 500GB datasets with Spark"])],
         edu="M.Sc Statistics | Metropolitan University | 2021",
         projects=["PriceSense: Dynamic pricing simulation in Python"], certs=["Databricks Certified Associate Developer for Apache Spark"], ach=[]),
    dict(name="Arjun Nair", loc="Kochi", job="ml", fmt="docx",
         summary="Recent graduate passionate about machine learning research.",
         skills="Python, Machine Learning, PyTorch, NumPy, Pandas, Git",
         roles=[("ML Research Intern", "Coastal AI Lab", "Jan 2024", "Jun 2024", ["Implemented baseline models in PyTorch", "Ran ablation studies"])],
         edu="B.Tech Computer Science | Kerala Technical Institute | 2024",
         projects=["Sentiment Shift: Tracking sentiment in product reviews"], certs=[], ach=["Best final-year project award"]),
    dict(name="Divya Joshi", loc="Delhi", job="data", fmt="pdf",
         summary="Data analyst with 4 years of experience turning data into business decisions.",
         skills="SQL, Excel, Power BI, Python, Pandas, Data Analysis, Tableau, Communication",
         roles=[("Senior Data Analyst", "UrbanKart", "Feb 2022", "Present", ["Built Power BI dashboards used by 40 managers", "Automated reporting with Python and SQL"]),
                ("Data Analyst", "FinEdge", "Jan 2020", "Jan 2022", ["Excel and SQL analysis for loan portfolio"])],
         edu="B.Com | Northern Commerce College | 2019",
         projects=["Sales Pulse: Executive KPI dashboard"], certs=["Microsoft Certified: Power BI Data Analyst Associate"], ach=[]),
    dict(name="Rahul Verma", loc="Jaipur", job="data", fmt="docx",
         summary="Business analyst skilled in Excel modelling and stakeholder communication.",
         skills="Excel, SQL, Tableau, Communication, Agile, Jira",
         roles=[("Business Analyst", "Desert Logistics", "Jul 2021", "Present", ["Built Excel cost models", "Ran SQL queries for weekly operations reviews"])],
         edu="BBA | Rajasthan Management College | 2021", projects=[], certs=[], ach=[]),
    dict(name="Priyanka Sen", loc="Kolkata", job="data", fmt="pdf",
         summary="Analytics professional with Python automation experience.",
         skills="Python, Pandas, NumPy, SQL, PostgreSQL, Excel, Power BI, Data Analysis, Airflow",
         roles=[("Analytics Engineer", "HealthGrid", "Aug 2022", "Present", ["Built Airflow pipelines into PostgreSQL", "Power BI reporting for hospital operations"]),
                ("Junior Analyst", "Eastline Media", "Jun 2021", "Jul 2022", ["Excel reporting and data cleaning in Pandas"])],
         edu="B.Sc Mathematics | Eastern University | 2021",
         projects=["Bed Tracker: Hospital occupancy analytics"], certs=["Google Data Analytics Certificate"], ach=[]),
    dict(name="Siddharth Malhotra", loc="Gurugram", job="devops", fmt="pdf",
         summary="DevOps engineer automating cloud infrastructure for 6 years.",
         skills="AWS, Docker, Kubernetes, Terraform, CI/CD, Linux, Python, Git, Go",
         roles=[("Senior DevOps Engineer", "ScaleGrid Cloud", "Mar 2021", "Present", ["Managed 40 Kubernetes clusters on AWS", "Wrote Terraform modules for all environments", "Built CI/CD with GitHub Actions"]),
                ("Systems Engineer", "NetSphere", "Jun 2018", "Feb 2021", ["Linux administration and Docker adoption"])],
         edu="B.Tech Information Technology | Capital Engineering University | 2018",
         projects=["kube-cost: Cluster cost reporting tool written in Golang"], certs=["Certified Kubernetes Administrator (CKA)", "HashiCorp Certified: Terraform Associate"], ach=[]),
    dict(name="Neha Gupta", loc="Noida", job="devops", fmt="docx",
         summary="Cloud engineer with Azure and Docker experience.",
         skills="Azure, Docker, Linux, CI/CD, Python, Git",
         roles=[("Cloud Engineer", "BlueOrbit IT", "Sep 2022", "Present", ["Containerised legacy apps with Docker", "Maintained Azure DevOps CI/CD pipelines"])],
         edu="B.Tech Computer Science | Doab Institute of Technology | 2022", projects=[], certs=["Microsoft Certified: Azure Fundamentals"], ach=[]),
    dict(name="Imran Qureshi", loc="Lucknow", job="devops", fmt="pdf",
         summary="Site reliability engineer focused on observability and incident response.",
         skills="Linux, Kubernetes, Docker, AWS, Python, CI/CD, Terraform, GCP",
         roles=[("Site Reliability Engineer", "StreamFlix", "Jan 2020", "Present", ["Ran Kubernetes on AWS and GCP", "Reduced incident MTTR by 45%", "Terraform for networking"])],
         edu="B.E. Computer Engineering | Gomti Engineering College | 2019",
         projects=["PagerLite: Lightweight on-call scheduler"], certs=["AWS Certified SysOps Administrator"], ach=[]),
    dict(name="Lakshmi Pillai", loc="Thiruvananthapuram", job="fullstack", fmt="docx",
         summary="Python web developer with Django and React experience.",
         skills="Python, Django, React, PostgreSQL, REST APIs, Docker, Git",
         roles=[("Software Developer", "GreenLeaf Solutions", "Oct 2020", "Present", ["Built Django REST APIs and React frontends", "PostgreSQL optimisation"])],
         edu="MCA | Southern Institute of Computer Applications | 2020",
         projects=["FarmLink: Marketplace connecting farmers and buyers"], certs=[], ach=[]),
]

# Extra resumes NOT pre-loaded - for live upload during a presentation.
UPLOAD_SAMPLES = [
    dict(name="Tara Fernandes", loc="Goa", job="fullstack", fmt="pdf",
         summary="Full-stack engineer with 6 years building React and Node.js platforms.",
         skills="React, TypeScript, Node.js, PostgreSQL, REST APIs, Docker, AWS, Testing",
         roles=[("Senior Full Stack Engineer", "WaveCommerce", "Apr 2021", "Present", ["Owned React + TypeScript checkout", "Node.js services on AWS with PostgreSQL"]),
                ("Software Engineer", "Seaside Apps", "Jul 2018", "Mar 2021", ["REST APIs and Docker-based deployment"])],
         edu="B.E. Computer Engineering | Konkan College of Engineering | 2018",
         projects=["ShipIt: Deployment dashboard"], certs=["AWS Certified Cloud Practitioner"], ach=[]),
    dict(name="Dev Bhatia", loc="Chandigarh", job="ml", fmt="docx",
         summary="ML engineer building recommendation systems.",
         skills="Python, Machine Learning, PyTorch, SQL, Docker, Spark, AWS",
         roles=[("Machine Learning Engineer", "TuneStream", "Jan 2021", "Present", ["Recommendation models in PyTorch", "Spark feature pipelines", "Docker deployment on AWS"])],
         edu="B.Tech Computer Science | Northern Technical University | 2020",
         projects=["Playlist Genie: Music recommender"], certs=[], ach=[]),
    dict(name="Zoya Khan", loc="Bhopal", job="data", fmt="pdf",
         summary="Data analyst with Excel and Power BI experience.",
         skills="SQL, Excel, Power BI, Python, Data Analysis",
         roles=[("Data Analyst", "Central Retail Co", "Jun 2022", "Present", ["Power BI dashboards", "SQL reporting"])],
         edu="B.Sc Statistics | Central India University | 2022", projects=[], certs=[], ach=[]),
]


def resume_text(c: dict, idx: int) -> list[tuple[str, str]]:
    """Return list of (style, text) lines. style: name|contact|h|p|b"""
    email = c["name"].lower().replace(" ", ".") + "@example.com"
    phone = f"+91 98{idx:03d} {10000 + idx * 37:05d}"[:17]
    lines = [("name", c["name"]),
             ("contact", f"{email} | {phone} | Location: {c['loc']}"),
             ("h", "Summary"), ("p", c["summary"]),
             ("h", "Skills"), ("p", c["skills"]),
             ("h", "Experience")]
    for title, company, start, end, bullets in c["roles"]:
        lines.append(("role", f"{title} | {company} | {start} - {end}"))
        lines += [("b", b) for b in bullets]
    lines += [("h", "Education"), ("p", c["edu"])]
    if c["projects"]:
        lines.append(("h", "Projects"))
        lines += [("p", p) for p in c["projects"]]
    if c["certs"]:
        lines.append(("h", "Certifications"))
        lines += [("b", x) for x in c["certs"]]
    if c["ach"]:
        lines.append(("h", "Achievements"))
        lines += [("b", x) for x in c["ach"]]
    return lines


def write_pdf(lines, path: Path):
    doc = fitz.open()
    page = doc.new_page()
    y = 56
    sizes = {"name": 20, "contact": 9.5, "h": 12.5, "role": 10.5, "p": 10, "b": 10}
    for style, text in lines:
        size = sizes[style]
        if style == "h":
            y += 10
        prefix = "- " if style == "b" else ""
        font = "helv" if style not in ("name", "h", "role") else "hebo"
        color = (0.12, 0.2, 0.45) if style in ("name", "h") else (0.15, 0.15, 0.15)
        rect = fitz.Rect(56, y, 540, y + 200)
        rc = page.insert_textbox(rect, prefix + text, fontsize=size, fontname=font, color=color)
        used = 200 - rc if rc >= 0 else size * 1.6
        y += max(size * 1.5, used + 2)
        if style == "h":
            page.draw_line((56, y - 3), (540, y - 3), color=(0.75, 0.8, 0.9), width=0.6)
        if y > 780:
            page = doc.new_page()
            y = 56
    doc.save(str(path))
    doc.close()


def write_docx(lines, path: Path):
    d = Document()
    for style, text in lines:
        if style == "name":
            d.add_heading(text, level=0)
        elif style == "h":
            d.add_heading(text, level=1)
        elif style == "b":
            d.add_paragraph(text, style="List Bullet")
        else:
            p = d.add_paragraph()
            run = p.add_run(text)
            run.bold = style == "role"
            run.font.size = Pt(10.5)
    d.save(str(path))


def generate(c: dict, idx: int, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{c['name'].replace(' ', '_')}_Resume.{c['fmt']}"
    lines = resume_text(c, idx)
    (write_pdf if c["fmt"] == "pdf" else write_docx)(lines, path)
    return path
