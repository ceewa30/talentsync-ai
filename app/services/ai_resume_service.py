
from app.ai.llm import get_llm
from app.ai.prompts import RESUME_PARSING_PROMPT
from app.schemas.parsed_resume import ParsedResume


def parse_resume_with_ai(
    resume_text: str,
) -> ParsedResume:
    """
    Convert raw resume text into structured data
    using OpenAI and LangChain.
    """

    if not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        ParsedResume,
        method="json_schema",
        strict=True,
    )

    chain = RESUME_PARSING_PROMPT | structured_llm

    result = chain.invoke(
        {"resume_text": resume_text}
    )

    if not isinstance(result, ParsedResume):
        raise ValueError(
            "AI did not return a valid parsed resume."
        )

    return result
