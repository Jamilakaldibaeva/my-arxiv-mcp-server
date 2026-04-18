import asyncio
import logging
import sys

import anthropic
import arxiv

from fastmcp import FastMCP

# All logging goes to stderr so stdout stays clean for the MCP JSON-RPC stream.
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger("arxiv-mcp-server")

mcp = FastMCP("arxiv-mcp-server")

_arxiv_client = arxiv.Client()
_anthropic_client = anthropic.AsyncAnthropic()  # reads ANTHROPIC_API_KEY from env

MAX_RESULTS_CAP = 50

# System prompt is static across every analyze_paper call, so mark it for
# prompt caching to avoid re-tokenising it on every request.
_ANALYZE_SYSTEM = """\
You are a research assistant that analyzes academic paper abstracts.

Given an abstract and a research topic, produce a structured analysis using \
exactly these four sections, in this order, with these exact headings:

SUMMARY
2-3 sentences describing what the paper does in plain language.

RESEARCH GOAL
The specific problem or question the paper sets out to address. One sentence.

METHODOLOGY
The core technique, model, dataset, or experimental approach used. One or two sentences.

RELEVANCE
Start with HIGH, MEDIUM, or LOW (all caps). Then one sentence explaining why the \
paper is or is not relevant to the given topic.

Rules:
- Use the exact headings above (no numbering, no extra markdown).
- Do not add extra sections, commentary, or a closing line.
- Be concise and precise."""


# ---------------------------------------------------------------------------
# Private helper shared by get_paper and analyze_paper
# ---------------------------------------------------------------------------

async def _fetch_paper_record(arxiv_id: str) -> arxiv.Result | None:
    """Fetch a single ArXiv paper record. Returns None if not found.

    Normalises the ID so callers can pass bare IDs, versioned IDs, or full URLs.
    """
    arxiv_id = arxiv_id.strip().split("/")[-1]
    search = arxiv.Search(id_list=[arxiv_id])
    results = await asyncio.to_thread(
        lambda: list(_arxiv_client.results(search))
    )
    return results[0] if results else None


# ---------------------------------------------------------------------------
# Tool 1 — search_papers
# ---------------------------------------------------------------------------

@mcp.tool()
async def search_papers(query: str, max_results: int = 10) -> str:
    """Search ArXiv for papers matching a query string.

    Args:
        query: The search query. Supports plain text (e.g. 'diffusion models')
               or fielded terms (e.g. 'au:LeCun', 'ti:attention', 'cat:cs.LG').
        max_results: Number of results to return. Capped at 50. Defaults to 10.

    Returns:
        A formatted list of matching papers, each showing the ArXiv ID,
        title, authors, and a short excerpt of the abstract.
    """
    max_results = min(max_results, MAX_RESULTS_CAP)
    logger.info("search_papers called | query=%r max_results=%d", query, max_results)

    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.Relevance,
    )

    # arxiv.Client.results() is a synchronous generator; run it in a thread
    # so we don't block the event loop.
    results = await asyncio.to_thread(
        lambda: list(_arxiv_client.results(search))
    )

    logger.info("search_papers returned %d results for query=%r", len(results), query)

    if not results:
        return f"No papers found for query: {query!r}"

    lines: list[str] = []
    for i, paper in enumerate(results, start=1):
        arxiv_id = paper.entry_id.split("/")[-1]   # e.g. "2301.07041v2"
        authors = ", ".join(a.name for a in paper.authors[:3])
        if len(paper.authors) > 3:
            authors += f" +{len(paper.authors) - 3} more"
        abstract_snippet = paper.summary.replace("\n", " ")[:200].rstrip() + "…"

        lines.append(
            f"[{i}] {paper.title}\n"
            f"    ID      : {arxiv_id}\n"
            f"    Authors : {authors}\n"
            f"    Abstract: {abstract_snippet}\n"
        )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Tool 2 — get_paper
# ---------------------------------------------------------------------------

@mcp.tool()
async def get_paper(arxiv_id: str) -> str:
    """Fetch full metadata for a single ArXiv paper by its ID.

    Args:
        arxiv_id: The ArXiv identifier, with or without a version suffix
                  (e.g. '2301.07041' or '2301.07041v2').

    Returns:
        A formatted record containing the title, all authors, published date,
        full abstract, and a direct link to the PDF.
    """
    # Normalise: strip URL prefixes if the user pastes a full ArXiv link.
    arxiv_id = arxiv_id.strip().split("/")[-1]
    logger.info("get_paper called | arxiv_id=%r", arxiv_id)

    search = arxiv.Search(id_list=[arxiv_id])

    results = await asyncio.to_thread(
        lambda: list(_arxiv_client.results(search))
    )

    if not results:
        logger.info("get_paper found no record for arxiv_id=%r", arxiv_id)
        return f"No paper found for ArXiv ID: {arxiv_id!r}"

    paper = results[0]

    all_authors = ", ".join(a.name for a in paper.authors)
    published = paper.published.strftime("%Y-%m-%d") if paper.published else "Unknown"
    abstract = paper.summary.replace("\n", " ")
    pdf_url = next(
        (str(link.href) for link in paper.links if link.title == "pdf"),
        f"https://arxiv.org/pdf/{arxiv_id}",   # reliable fallback
    )

    logger.info("get_paper succeeded | title=%r", paper.title)

    return (
        f"Title    : {paper.title}\n"
        f"Authors  : {all_authors}\n"
        f"Published: {published}\n"
        f"PDF      : {pdf_url}\n"
        f"\nAbstract:\n{abstract}"
    )


# ---------------------------------------------------------------------------
# Tool 3 — analyze_paper
# ---------------------------------------------------------------------------

@mcp.tool()
async def analyze_paper(arxiv_id: str, topic: str) -> str:
    """Fetch a paper from ArXiv and use Claude to analyze its abstract.

    Args:
        arxiv_id: The ArXiv identifier (e.g. '2301.07041' or '2301.07041v2').
                  Full ArXiv URLs are also accepted.
        topic: The research topic to evaluate relevance against
               (e.g. 'continual learning in robotics').

    Returns:
        A structured analysis containing a plain-language summary, the research
        goal, the methodology, and a relevance rating for the given topic.
    """
    normalized_id = arxiv_id.strip().split("/")[-1]
    logger.info("analyze_paper called | arxiv_id=%r topic=%r", normalized_id, topic)

    # Step 1: fetch the paper record via the shared helper.
    paper = await _fetch_paper_record(normalized_id)

    if paper is None:
        logger.info("analyze_paper found no record for arxiv_id=%r", normalized_id)
        return f"No paper found for ArXiv ID: {normalized_id!r}. Please check the ID and try again."

    abstract = paper.summary.replace("\n", " ")
    logger.info("analyze_paper fetched paper | title=%r", paper.title)

    # Step 2: ask Claude to analyze the abstract.
    user_message = (
        f"Abstract:\n{abstract}\n\n"
        f"Topic: {topic}"
    )

    try:
        response = await _anthropic_client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=512,
            system=[
                {
                    "type": "text",
                    "text": _ANALYZE_SYSTEM,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": user_message}],
        )
        analysis = response.content[0].text.strip()
        logger.info("analyze_paper completed analysis | arxiv_id=%r", normalized_id)
    except Exception as exc:
        logger.error("analyze_paper Claude call failed | arxiv_id=%r error=%r", normalized_id, str(exc))
        return (
            f"The paper was found but the analysis could not be completed.\n"
            f"Title: {paper.title}\n"
            f"Reason: {exc}"
        )

    # Step 3: assemble the final output.
    published = paper.published.strftime("%Y-%m-%d") if paper.published else "Unknown"
    return (
        f"Title    : {paper.title}\n"
        f"Published: {published}\n"
        f"ArXiv ID : {normalized_id}\n"
        f"\n{analysis}"
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    logger.info("arxiv-mcp-server starting up")
    mcp.run()


if __name__ == "__main__":
    main()
