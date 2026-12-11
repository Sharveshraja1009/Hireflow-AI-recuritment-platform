"""Skill taxonomy + normalization used by deterministic extraction and matching."""
import re

# canonical name -> aliases (lowercase)
SKILL_ALIASES: dict[str, list[str]] = {
    "Python": ["python", "python3"],
    "Java": ["java"],
    "JavaScript": ["javascript", "js", "es6"],
    "TypeScript": ["typescript", "ts"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp"],
    "Go": ["golang", "go lang"],
    "Rust": ["rust"],
    "SQL": ["sql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "React": ["react", "react.js", "reactjs"],
    "Angular": ["angular"],
    "Vue": ["vue", "vue.js", "vuejs"],
    "Node.js": ["node.js", "nodejs", "node"],
    "Express": ["express", "express.js"],
    "Django": ["django"],
    "Flask": ["flask"],
    "FastAPI": ["fastapi"],
    "Spring Boot": ["spring boot", "spring"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "Tailwind CSS": ["tailwind", "tailwind css"],
    "REST APIs": ["rest", "rest api", "rest apis", "restful"],
    "GraphQL": ["graphql"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure"],
    "GCP": ["gcp", "google cloud"],
    "Terraform": ["terraform"],
    "CI/CD": ["ci/cd", "cicd", "github actions", "jenkins"],
    "Git": ["git", "github", "gitlab"],
    "Linux": ["linux"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"],
    "Computer Vision": ["computer vision", "opencv"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "scikit-learn": ["scikit-learn", "sklearn"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "LLMs": ["llm", "llms", "large language models", "generative ai", "genai"],
    "LangChain": ["langchain", "langgraph"],
    "Data Analysis": ["data analysis", "data analytics"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Excel": ["excel"],
    "Spark": ["spark", "pyspark"],
    "Airflow": ["airflow"],
    "Figma": ["figma"],
    "UI/UX Design": ["ui/ux", "ux design", "ui design", "user experience"],
    "Agile": ["agile", "scrum"],
    "Jira": ["jira"],
    "Testing": ["unit testing", "pytest", "jest", "selenium", "test automation"],
    "Microservices": ["microservices", "microservice"],
    "System Design": ["system design", "distributed systems"],
    "Communication": ["communication", "stakeholder management"],
    "Leadership": ["leadership", "team lead", "mentoring"],
}

_PATTERNS: list[tuple[str, re.Pattern]] = []
for canonical, aliases in SKILL_ALIASES.items():
    for alias in sorted(set(aliases + [canonical.lower()]), key=len, reverse=True):
        _PATTERNS.append((canonical, re.compile(r"(?<![\w+#.])" + re.escape(alias) + r"(?![\w+#])", re.IGNORECASE)))

_ALIAS_TO_CANON = {a: c for c, al in SKILL_ALIASES.items() for a in al + [c.lower()]}

# "Go" as a word is too ambiguous in prose; only accept explicit "golang" or list context
_AMBIGUOUS = {"Go"}


def normalize_skill(name: str) -> str:
    key = name.strip().lower()
    return _ALIAS_TO_CANON.get(key, name.strip())


def find_skills(text: str) -> list[str]:
    found: list[str] = []
    for canonical, pat in _PATTERNS:
        if canonical in found or canonical in _AMBIGUOUS:
            continue
        if pat.search(text):
            found.append(canonical)
    return found


def skill_in_text(skill: str, text: str) -> str | None:
    """Return a short evidence snippet where the skill (or alias) appears."""
    canon = normalize_skill(skill)
    aliases = SKILL_ALIASES.get(canon, [skill.lower()]) + [canon.lower()]
    for alias in sorted(set(aliases), key=len, reverse=True):
        m = re.search(r"(?<![\w+#.])" + re.escape(alias) + r"(?![\w+#])", text, re.IGNORECASE)
        if m:
            start = text.rfind("\n", 0, m.start()) + 1
            end = text.find("\n", m.end())
            line = text[start : end if end != -1 else len(text)].strip()
            return line[:220]
    return None
