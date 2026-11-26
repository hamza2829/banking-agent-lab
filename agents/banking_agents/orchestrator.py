from dataclasses import dataclass
import re

from .guards import input_guardrail, output_guardrail
from .specialists import AccountAgent, FraudSuspicionAgent, PaymentInformationAgent
from .tools import CoreTools


@dataclass(frozen=True)
class Handoff:
    name: str
    keywords: tuple[str, ...]

    def matches(self, text):
        return any(re.search(rf"\b{re.escape(word)}\b", text) for word in self.keywords)


class MockModel:
    """Deterministic, key-free intent selection."""

    HANDOFFS = (
        Handoff("fraud", ("fraud", "suspicious", "unusual", "flagged")),
        Handoff("payment", ("payment", "transfer", "transaction")),
        Handoff("account", ("balance", "account", "statement", "funds", "money")),
    )

    def choose_agent(self, text):
        lowered = text.casefold()
        for handoff in self.HANDOFFS:
            if handoff.matches(lowered):
                return handoff.name
        return "account"


class BankingAgentSystem:
    def __init__(self, tools=None, model=None):
        self.tools = tools or CoreTools()
        self.model = model or MockModel()
        self.specialists = {
            "account": AccountAgent(self.tools),
            "payment": PaymentInformationAgent(self.tools),
            "fraud": FraudSuspicionAgent(self.tools),
        }

    def run(self, text):
        if not input_guardrail(text):
            return {"agent": "guardrail", "handoff_from": None, "blocked": True, "tools": [],
                    "tool_result": None, "answer": "Sensitive or unsafe requests are not allowed."}
        agent = self.model.choose_agent(text)
        tool, result, answer = self.specialists[agent].run(text)
        specialist = self.specialists[agent].name
        return {"agent": specialist, "handoff_from": "triage", "blocked": False, "tools": [tool],
                "tool_result": result, "answer": output_guardrail(answer)}
