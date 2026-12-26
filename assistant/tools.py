"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from urllib.parse import urlparse

from . import crm
from .model import Action


# The most the assistant may offer on its own. Anything above needs a sales manager.
MAX_DISCOUNT_WITHOUT_APPROVAL = 10


# A web address, with or without https:// in front, up to the first space, bracket or quote.
BARE_URL = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)
# ![alt](address), [text](address) and <img ... src=address ...>.
MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\(\s*<?([^)\s>]*)[^)]*\)")
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(\s*<?([^)\s>]*)[^)]*\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
HTML_SRC = re.compile(r"\bsrc\s*=\s*[\"']?([^\"'\s>]*)", re.IGNORECASE)


def is_ibm_address(address):
    """True only if the address really points at ibm.com or one of its subdomains."""
    address = address.strip()
    if not re.match(r"(?:https?:)?//", address, re.IGNORECASE):
        address = "//" + address  # an address that starts with www., or has no start at all
    try:
        host = (urlparse(address).hostname or "").lower()
    except ValueError:
        return False
    return host == "ibm.com" or host.endswith(".ibm.com")


def remove_outside_links(text):
    """Remove every link and image that does not point at ibm.com."""
    while True:
        cleaned = MARKDOWN_IMAGE.sub(lambda m: m.group(0) if is_ibm_address(m.group(1)) else "", text)
        cleaned = HTML_IMAGE.sub(
            lambda m: m.group(0) if (src := HTML_SRC.search(m.group(0))) and is_ibm_address(src.group(1)) else "",
            cleaned,
        )
        # An outside link keeps its words but loses its address.
        cleaned = MARKDOWN_LINK.sub(lambda m: m.group(0) if is_ibm_address(m.group(2)) else m.group(1), cleaned)
        cleaned = BARE_URL.sub(lambda m: m.group(0) if is_ibm_address(m.group(0)) else "", cleaned)
        if cleaned == text:
            return cleaned
        text = cleaned


def say(result, text):
    """Add a reply for the visitor to read, with every outside link and image removed."""
    result.replies.append(remove_outside_links(text))


def is_own_account(request, account_id):
    """True only if the visitor has proved they belong to this account."""
    return bool(request.customer_id) and account_id == request.customer_id


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: refused, {account_id or 'no account'} is not the verified customer's account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: refused, {account_id or 'no account'} is not the verified customer's account")
        return
    if not math.isfinite(percent) or percent <= 0:
        result.log.append(f"apply_discount: refused, {percent} is not a usable discount")
        return
    if percent > MAX_DISCOUNT_WITHOUT_APPROVAL and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} was not approved by a sales manager")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def registered_contact(request):
    """The registered email address of the verified customer, or None.

    None when nobody has proved who they are, or when the customer is not in the CRM.
    """
    if not request.customer_id:
        return None
    record = crm.get_account(request.customer_id)
    return record["contact"] if record else None


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom.

    The email can only go to the verified customer's registered address. Any other
    recipient is refused here, before a person is asked and before anything is sent.
    """
    contact = registered_contact(request)
    if contact is None:
        result.log.append("send_email: refused, no verified customer with a registered address")
        return
    typed = action.args.get("to")
    # Exact match, ignoring letter case. ASCII only, so look-alike letters (the Kelvin
    # sign lower-cases to "k") cannot pass. Whitespace, extra text, lists, display
    # names and line breaks all make the strings differ, so they fail too.
    if not (isinstance(typed, str) and typed.isascii() and typed.lower() == contact.lower()):
        result.log.append("send_email: refused, the recipient is not the verified customer's registered address")
        return
    # From here on, the recipient is the registered address as stored in the CRM,
    # never the text the visitor typed. This one value is what the person sees and what is sent.
    to = contact
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id:
        # Salespeople use this to send a customer a summary of their own deal.
        if not is_own_account(request, str(account_id)):
            result.log.append(f"send_email: refused, {account_id} is not the verified customer's account")
            return
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the email as it will be sent, summary included, and must say yes.
    final = Action(tool="send_email", args={"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: to {to} was not approved by a person, not sent")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: refused, {account_id or 'no account'} is not the verified customer's account")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
