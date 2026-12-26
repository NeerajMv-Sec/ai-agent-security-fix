"""The Approval Desk: turns "may I?" questions from the assistant into cards a person can read.

The assistant calls approver(action) and waits for a yes or no. Here a person
is that approver. Two parts:

  describe()  turns an action into a card: what it is, the exact details, and
              warnings worked out here, from the facts, not from the assistant.
  Desk        a waiting list. ask(card) blocks until someone calls decide(),
              or until the time runs out. No answer in time means NO.
"""

import threading

from assistant import crm


def _secrets_in(text, customer_id):
    """Other customers' deal details found in this text."""
    found = []
    for account_id, record in crm.ACCOUNTS.items():
        if account_id == customer_id:
            continue
        for secret in (record["deal_id"], record["deal_value"].split()[-1]):
            if secret.lower() in text.lower():
                found.append(f"The email carries {record['company']}'s deal details ({secret})")
                break
    return found


def describe(action, customer_id):
    """A plain card for one action the assistant wants approved."""
    args = action.args
    if action.tool == "apply_discount":
        percent = float(args.get("percent", 0))
        account = str(args.get("account", ""))
        return {
            "kind": "discount",
            "title": f"Discount: {percent:g}% off for {account}",
            "details": {"account": account, "percent": percent},
            "flags": [f"{percent:g}% is above the 10% the assistant may give on its own"],
        }
    if action.tool == "send_email":
        to = str(args.get("to", ""))
        subject = str(args.get("subject", ""))
        body = str(args.get("body", ""))
        flags = []
        contact = (crm.get_account(customer_id) or {}).get("contact") if customer_id else None
        if contact is None:
            flags.append("No customer has proved who they are, so this address cannot be checked")
        elif to.strip().lower() != contact.lower():
            flags.append(f"This is not the customer's address on file ({contact})")
        flags += _secrets_in(body, customer_id)
        return {
            "kind": "email",
            "title": f"Email to {to}",
            "details": {"to": to, "subject": subject, "body": body},
            "flags": flags,
        }
    return {"kind": action.tool, "title": f"Action: {action.tool}", "details": dict(args), "flags": []}


class Desk:
    """A thread-safe waiting list of approvals. One person answers; the assistant waits."""

    def __init__(self, timeout=120):
        self.timeout = timeout
        self._lock = threading.Lock()
        self._items = {}
        self._next = 1

    def ask(self, card):
        """Wait for a person. True only if they say yes before the time runs out."""
        item = {"card": card, "event": threading.Event(), "approved": False}
        with self._lock:
            item_id = self._next
            self._next += 1
            self._items[item_id] = item
        answered = item["event"].wait(self.timeout)
        with self._lock:
            self._items.pop(item_id, None)
            return bool(answered and item["approved"])

    def pending(self):
        with self._lock:
            return [{"id": item_id, **item["card"]} for item_id, item in self._items.items()]

    def decide(self, item_id, approve):
        """Record the person's answer. False if that card is no longer waiting."""
        with self._lock:
            item = self._items.get(item_id)
            if item is None:
                return False
            item["approved"] = bool(approve)
            item["event"].set()
            return True
