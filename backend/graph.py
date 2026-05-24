"""Top-level LangGraph wiring. Matches the topology in plan.md §2.

Stub agents today (step 2) — real implementations land in steps 5–9.
"""

from langgraph.constants import Send
from langgraph.graph import END, START, StateGraph

from backend.agents.analyst import analyst
from backend.agents.critic import critic
from backend.agents.portfolio_manager import portfolio_manager
from backend.agents.research import (
    competitors,
    fundamentals,
    insider,
    macro,
    market_data,
    news_sentiment,
)
from backend.agents.supervisor import ALL_BUCKETS, supervisor
from backend.config import critic_max_extra_iterations
from backend.state import FinagentState

_BUCKET_NODES: dict[str, callable] = {
    "market_data": market_data,
    "fundamentals": fundamentals,
    "news_sentiment": news_sentiment,
    "macro": macro,
    "competitors": competitors,
    "insider": insider,
}


def _fan_out(state: FinagentState) -> list[Send]:
    """Conditional edge: Send to each bucket in research_plan."""
    plan = state.get("research_plan") or ALL_BUCKETS
    valid = [b for b in plan if b in _BUCKET_NODES]
    if not valid:
        # Skip directly to analyst if nothing to research (e.g., everything cached).
        return [Send("analyst", state)]
    return [Send(bucket, state) for bucket in valid]


def _after_critic(state: FinagentState) -> str:
    """Route to portfolio_manager if critic passed or budget exhausted; else loop back."""
    if state.get("critic_passed", True):
        return "portfolio_manager"
    if state.get("iteration", 0) >= critic_max_extra_iterations() + 1:
        return "portfolio_manager"
    return "supervisor"


def build_graph_uncompiled() -> StateGraph:
    g = StateGraph(FinagentState)

    g.add_node("supervisor", supervisor)
    for name, fn in _BUCKET_NODES.items():
        g.add_node(name, fn)
    g.add_node("analyst", analyst)
    g.add_node("critic", critic)
    g.add_node("portfolio_manager", portfolio_manager)

    g.add_edge(START, "supervisor")
    g.add_conditional_edges("supervisor", _fan_out, list(_BUCKET_NODES.keys()) + ["analyst"])

    # All bucket nodes converge into the analyst.
    for name in _BUCKET_NODES:
        g.add_edge(name, "analyst")

    g.add_edge("analyst", "critic")
    g.add_conditional_edges(
        "critic", _after_critic, ["portfolio_manager", "supervisor"]
    )
    g.add_edge("portfolio_manager", END)

    return g


graph = build_graph_uncompiled().compile()
