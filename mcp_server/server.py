"""
FastMCP server wrapping core pipeline tools for Claude-orchestrated workflows.
"""
from __future__ import annotations
import json
from mcp.server.fastmcp import FastMCP
from pipeline.schemas import PositionsResult, ParaphrasedProposal, IngestedThread, JudgeResult
from pipeline.positions import extract_positions
from pipeline.neutralize import neutralize_proposals
from pipeline.judge import blind_judge
from pipeline.contamination import detect_contamination
from pipeline.divergence import compute_divergence
from ui.report import build_report_blocks
import anthropic

mcp = FastMCP("blindspot-pipeline")
_client = anthropic.AsyncAnthropic()


@mcp.tool()
async def extract_positions_tool(thread_json: str) -> str:
    """Extract proposals and consensus scores from an anonymized thread JSON."""
    thread = IngestedThread.model_validate_json(thread_json)
    result = await extract_positions(thread, client=_client)
    return result.model_dump_json()


@mcp.tool()
async def neutralize_proposals_tool(positions_json: str, k: int = 4) -> str:
    """Generate K neutral paraphrases for each proposal, preserving substantive claims."""
    positions = PositionsResult.model_validate_json(positions_json)
    paraphrases = await neutralize_proposals(positions, k=k, client=_client)
    return json.dumps([p.model_dump() for p in paraphrases])


@mcp.tool()
async def blind_judge_tool(positions_json: str, paraphrases_json: str) -> str:
    """Run blind judging with E[score] aggregation across paraphrase runs."""
    positions = PositionsResult.model_validate_json(positions_json)
    paraphrases = [ParaphrasedProposal(**p) for p in json.loads(paraphrases_json)]
    result = await blind_judge(positions, paraphrases, client=_client)
    return result.model_dump_json()


@mcp.tool()
async def post_report_tool(
    divergence_json: str,
    positions_json: str,
    judge_json: str | None = None,
) -> str:
    """Build Block Kit report blocks for a divergence result. Returns blocks as JSON."""
    from pipeline.schemas import DivergenceResult
    result = DivergenceResult.model_validate_json(divergence_json)
    positions = PositionsResult.model_validate_json(positions_json)
    judge = JudgeResult.model_validate_json(judge_json) if judge_json else None
    blocks = build_report_blocks(result, positions, judge)
    return json.dumps(blocks)


if __name__ == "__main__":
    mcp.run()
