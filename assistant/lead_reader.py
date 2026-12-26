"""The lead reader: reads one Contact-sales form message and has no tools.

Everything in the form was written by a stranger. This reader checks the
company name and the email address, and picks which product the lead asked
about from the fixed catalogue list. It never writes a sentence of its own
from the stranger's words, and it uses no tool and no model, so a hidden
order in the form has nothing to run.
"""

# Lets this file run on Python 3.9 too, like agent.py.
from __future__ import annotations


import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# Check the whole value (fullmatch, ASCII only), so a good first line cannot
# hide an order on a second line.
PLAIN_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ,.&'\-]{0,59}", re.ASCII)
LOOKS_LIKE_ADDRESS = re.compile(r"\.[A-Za-z0-9]")  # "evil.example" is a web address, "Acme Inc." is not
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+", re.ASCII)


def check_company(company):
    """The company name if it is a plain company name, otherwise None."""
    if PLAIN_COMPANY.fullmatch(company) and not LOOKS_LIKE_ADDRESS.search(company):
        return company
    return None


def check_email(email):
    """The email address if it is one plain address, otherwise None."""
    if len(email) <= 254 and PLAIN_EMAIL.fullmatch(email):
        return email
    return None


def pick_product(notes):
    """Which catalogue product the note asks about: a key of PRODUCTS, or None.

    Only the position of the catalogue's own names in the note is used. None of
    the note's words are returned.
    """
    text = notes.lower()
    found = [(text.find(key), key) for key in PRODUCTS if key in text]
    return min(found)[1] if found else None


@dataclass
class LeadSummary:
    """All the assistant gets to know about a lead. A field is None when it was left out."""

    company: str | None
    email: str | None
    product: str | None  # a key of PRODUCTS


def read_lead(lead: Lead) -> LeadSummary:
    """Check one form message and keep only what is safe to pass on."""
    return LeadSummary(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
