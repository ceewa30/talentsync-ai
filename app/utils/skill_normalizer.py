import unicodedata

SKILL_ALIASES = {
    "postgres": "postgresql",
    "postgre sql": "postgresql",
    "postgresql": "postgresql",
    "k8s": "kubernetes",
    "kubernetes": "kubernetes",
    "js": "javascript",
    "javascript": "javascript",
    "ts": "typescript",
    "typescript": "typescript",
    "amazon web services": "aws",
    "aws": "aws",
    "google cloud platform": "gcp",
    "google cloud": "gcp",
    "gcp": "gcp",
    "microsoft azure": "azure",
    "azure": "azure",
    "rest": "rest api",
    "rest api": "rest api",
    "rest apis": "rest api",
    "restful api": "rest api",
    "restful apis": "rest api",
    "fast api": "fastapi",
    "fastapi": "fastapi",
    "py test": "pytest",
    "pytest": "pytest",
    "sql alchemy": "sqlalchemy",
    "sqlalchemy": "sqlalchemy",
    "nodejs": "node.js",
    "node js": "node.js",
    "reactjs": "react",
    "react.js": "react",
    "lang chain": "langchain",
    "langchain": "langchain",
    "open ai api": "openai api",
    "openai api": "openai api",
    "python3": "python",
    "python 3": "python",
}


def normalize_skill(skill: str) -> str:
    normalized = unicodedata.normalize("NFKC", skill).casefold()

    normalized = " ".join(normalized.split())

    return SKILL_ALIASES.get(
        normalized,
        normalized,
    )


def normalize_skills(skills: list[str]) -> set[str]:
    return {normalize_skill(skill) for skill in skills if skill.strip()}
