import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class CoreTools:
    """Typed boundary to the Spring API; deterministic local data is used for offline evaluation."""

    def __init__(self, base_url=None):
        self.base_url = (base_url or os.getenv("BANKING_CORE_URL", "")).rstrip("/")

    def _request(self, method, path, body=None):
        if not self.base_url:
            return None
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(self.base_url + path, data=data, method=method,
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=5) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise RuntimeError(f"Core API returned HTTP {exc.code}") from exc
        except (URLError, TimeoutError) as exc:
            raise RuntimeError("Core API is unavailable") from exc

    def balance(self, ref):
        if not isinstance(ref, str) or not re.fullmatch(r"SYN-A-\d{4}", ref):
            raise ValueError("Synthetic account reference required")
        result = self._request("GET", f"/api/v1/accounts/{ref}")
        if result is None:
            return {"tool": "balance", "account_ref": ref, "balance": "2450.00", "currency": "EUR"}
        if not isinstance(result, dict) or not {"balance", "currency"} <= result.keys():
            raise RuntimeError("Core API returned an invalid account response")
        return result

    def statement(self, ref):
        if not isinstance(ref, str) or not re.fullmatch(r"SYN-A-\d{4}", ref):
            raise ValueError("Synthetic account reference required")
        result = self._request("GET", f"/api/v1/accounts/{ref}/transactions")
        if result is not None and not isinstance(result, list):
            raise RuntimeError("Core API returned an invalid statement response")
        return result if result is not None else [
            {"transaction_ref": f"SYN-TXN-{i:04d}", "description": "Synthetic purchase", "amount": "-25.00",
             "currency": "EUR", "status": "COMPLETED"} for i in range(1, 6)
        ]

    def payment_status(self, txn):
        if not isinstance(txn, str) or not re.fullmatch(r"SYN-TXN-\d{4}", txn):
            raise ValueError("Synthetic transaction reference required")
        result = self._request("GET", f"/api/v1/payments/{txn}")
        if result is None:
            return {"tool": "payment_status", "transaction_ref": txn, "status": "COMPLETED"}
        if not isinstance(result, dict) or "status" not in result:
            raise RuntimeError("Core API returned an invalid payment response")
        return result

    def fraud_queue(self):
        result = self._request("GET", "/api/v1/fraud/queue")
        if result is not None and not isinstance(result, list):
            raise RuntimeError("Core API returned an invalid fraud queue")
        return result if result is not None else [
            {"id": f"mock-flag-{i:02d}", "transaction_ref": f"SYN-TXN-{i:04d}",
             "reason": "Planted suspicious high-value transfer", "review_status": "PENDING"}
            for i in range(1, 31)
        ]

    def review_flag(self, flag_id, reviewer, decision):
        if not reviewer or not reviewer.strip():
            raise ValueError("Human reviewer is required")
        if decision not in ("APPROVE", "REJECT"):
            raise ValueError("Decision must be APPROVE or REJECT")
        if not self.base_url:
            return {"flagId": flag_id, "decision": decision,
                    "cardAction": "BLOCKED" if decision == "APPROVE" else "UNCHANGED",
                    "reviewer": reviewer.strip()}
        return self._request("POST", f"/api/v1/fraud/{flag_id}/review",
                             {"reviewer": reviewer.strip(), "decision": decision})

    def block_card(self, card, human_approved=False):
        if not human_approved:
            raise PermissionError("Human approval required")
        raise RuntimeError("Card blocking is only available through human fraud-flag review")
