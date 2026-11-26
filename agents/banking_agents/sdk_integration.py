"""SDK integration point: use @function_tool wrappers around CoreTools and
create Account Agent, Payment Information Agent and Fraud Suspicion Agent.
A triage Agent hands off to those specialists with the OpenAI Agents SDK.
Attach SDK input/output guardrails. Keep card blocking outside autonomous
tools and require a human approval event. CI uses orchestrator.py's
deterministic local mock; configure a real model in the SDK Runner only when
an API credential is deliberately supplied in a separate environment.
"""
try:
 from agents import Agent, Runner, function_tool
 SDK_AVAILABLE=True
except ImportError:
 Agent=Runner=function_tool=None
 SDK_AVAILABLE=False
