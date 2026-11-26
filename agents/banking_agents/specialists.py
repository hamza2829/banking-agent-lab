class AccountAgent:
    name = "account"

    def __init__(self, tools):
        self.tools = tools

    def run(self, text):
        if any(word in text.casefold() for word in ("statement", "activity", "transactions")):
            result = self.tools.statement("SYN-A-0001")
            return "statement", result, f"Found {len(result)} simulated transactions."
        result = self.tools.balance("SYN-A-0001")
        return "balance", result, f"Your simulated balance is {result['balance']} {result['currency']}."


class PaymentInformationAgent:
    name = "payment"

    def __init__(self, tools):
        self.tools = tools

    def run(self, _text):
        result = self.tools.payment_status("SYN-TXN-0001")
        return "payment_status", result, f"The simulated payment is {result['status']}."


class FraudSuspicionAgent:
    name = "fraud"

    def __init__(self, tools):
        self.tools = tools

    def run(self, _text):
        flags = self.tools.fraud_queue()
        return "fraud_queue", flags, f"{len(flags)} simulated fraud flags await human review."
