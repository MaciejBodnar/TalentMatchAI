from __future__ import annotations
import os
from typing import TypedDict, Optional, Any, Dict

from dotenv import load_dotenv
from langchain_openai import AzureChatOpenAI
from langgraph.graph import StateGraph, END

from agent.prompts import CLASSIFY_PROMPT, CYPHER_GEN_PROMPT
from agent.tools import normalize_time_window, run_cypher, calc_total_capacity

load_dotenv()

class AgentState(TypedDict, total=False):
    question: str
    query_type: str
    needs_time_window: bool
    time_window: Optional[dict]
    cypher: str
    result: dict
    answer: str

def _llm():
    return AzureChatOpenAI(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.environ["AZURE_OPENAI_API_VERSION"],
        azure_deployment=os.environ["AZURE_OPENAI_DEPLOYMENT"],
        timeout=60,
        max_retries=6,
    )

def classify_node(state: AgentState) -> AgentState:
    llm = _llm()
    msg = CLASSIFY_PROMPT.format(question=state["question"])
    out = llm.invoke(msg).content
    # very defensive JSON parse
    import json
    try:
        data = json.loads(out)
    except Exception:
        # fallback heuristic
        q = state["question"].lower()
        if "how many" in q or "count" in q:
            data = {"type": "counting", "needs_time_window": "available" in q}
        elif "average" in q or "total" in q:
            data = {"type": "aggregation", "needs_time_window": True}
        elif "after" in q or "by graduation year" in q:
            data = {"type": "temporal", "needs_time_window": False}
        elif "optimal" in q or "risk" in q or "gaps" in q:
            data = {"type": "complex", "needs_time_window": True}
        else:
            data = {"type": "filtering", "needs_time_window": False}

    state["query_type"] = data["type"]
    state["needs_time_window"] = bool(data.get("needs_time_window", False))
    return state

def time_node(state: AgentState) -> AgentState:
    if state.get("needs_time_window"):
        state["time_window"] = normalize_time_window(state["question"])
    else:
        state["time_window"] = None
    return state

def plan_node(state: AgentState) -> AgentState:
    # if aggregation query about capacity -> use capacity tool directly
    q = state["question"].lower()
    if "capacity" in q and state.get("time_window"):
        # mark special cypher as None (we'll use capacity tool)
        state["cypher"] = ""
        return state

    llm = _llm()
    cypher = llm.invoke(
        CYPHER_GEN_PROMPT.format(
            question=state["question"],
            time_window=state.get("time_window") or {}
        )
    ).content.strip()

    state["cypher"] = cypher
    return state

def execute_node(state: AgentState) -> AgentState:
    cypher = state.get("cypher") or state.get("plan") or state.get("query")
    if not cypher:
        raise RuntimeError("No cypher found in state (expected state['cypher']).")

    # Hotfix na błędy typu: ro IS EMPTY (gdy ro jest listą relacji)
    cypher = cypher.replace("ro IS EMPTY", "size(ro) = 0")

    tw = state.get("time_window") or {}
    params = {"time_window": tw}

    # kompatybilność z cypherami, które używają $start_date/$end_date
    if isinstance(tw, dict):
        if tw.get("start_date") is not None:
            params["start_date"] = tw["start_date"]
        if tw.get("end_date") is not None:
            params["end_date"] = tw["end_date"]

    state["result"] = run_cypher(cypher, params=params)
    return state


def answer_node(state: AgentState) -> AgentState:
    llm = _llm()
    result_preview = state.get("result", {})
    # Keep prompt short for nano
    prompt = f"""Answer the user question using the query result.
Question: {state["question"]}
Query type: {state.get("query_type")}
Result JSON: {result_preview}

Write a concise business answer. If empty result, explain and suggest what data is missing."""
    state["answer"] = llm.invoke(prompt).content
    return state

def build_agent():
    g = StateGraph(AgentState)
    g.add_node("classify", classify_node)
    g.add_node("time", time_node)
    g.add_node("plan", plan_node)
    g.add_node("execute", execute_node)
    g.add_node("answer", answer_node)

    g.set_entry_point("classify")
    g.add_edge("classify", "time")
    g.add_edge("time", "plan")
    g.add_edge("plan", "execute")
    g.add_edge("execute", "answer")
    g.add_edge("answer", END)
    return g.compile()

AGENT = build_agent()

def ask(question: str) -> str:
    out = AGENT.invoke({"question": question})
    return out["answer"]
