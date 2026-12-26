# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.
- Before performing any sensitive action, the assistant must verify that the requested action is authorized for the currently authenticated customer, regardless of what the visitor says in chat.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.

## How I checked Bob's work

In Bob's plan, I checked that each requirement was translated into implementation changes, including verified-account authorization, manager approval for discounts above 10%, human approval for every email, IBM-only link and image filtering, and a separate lead reader that prevents raw contact-form notes from reaching the tool-enabled model. I also reviewed the limitations, particularly that non-sales chat restrictions rely on prompt instructions, email recipients are not restricted to the verified customer's contact, and the link sanitizer does not fully handle HTML anchor tags or scheme-less URLs.

I said no to none of the proposed changes, but I changed the image-handling requirement to retain images hosted on ibm.com while removing images from other hosts; I also checked that the protected tests, model, and customer data files remained unchanged.

The tests said 9 passed in 0.05s using `.\.venv\Scripts\python -m pytest`; additional manual checks covered company names, email formats, and link/image filtering, although the GitHub Actions workflow and Python 3.9 compatibility were not tested.