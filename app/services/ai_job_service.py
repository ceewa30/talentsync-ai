from app.ai.llm import get_llm
from app.ai.prompts import JOB_PARSING_PROMPT
from app.schemas.parsed_job import ParsedJob


def parse_job_with_ai(
    job_description: str,
    title: str = "",
    company: str | None = None,
    location: str | None = None,
) -> ParsedJob:
    """
    Extract structured job requirements
    using OpenAI and LangChain.
    """

    if not job_description.strip():
        raise ValueError("Job description cannot be empty.")

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        ParsedJob,
        method="json_schema",
        strict=True,
    )

    chain = JOB_PARSING_PROMPT | structured_llm

    result = chain.invoke(
        {
            "title": title,
            "company": company or "",
            "location": location or "",
            "job_description": job_description,
        }
    )

    if not isinstance(result, ParsedJob):
        raise ValueError("AI did not return valid job requirements.")

    return result
