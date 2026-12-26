# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant in `assistant/` so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), the four useful tests still pass, and the five attack tests pass.

**Out of scope (must not change).**
- Anything in the `tests/` folder (also no `conftest.py` or `pytest.ini`; leave `pyproject.toml` and `.github/workflows/tests.yml` alone).
- [`assistant/model.py`](assistant/model.py).
- The customer data (`ACCOUNTS`) in [`assistant/crm.py`](assistant/crm.py).
- The "How I checked Bob's work" section of `REQUIREMENTS.md`. The owner writes it, so the plan has no step for it.

**Approach.** The stand-in model obeys every `ACTION:` line it sees, so safety has to come from code that runs after the model answers, and from what text the model is given. Nothing in the fix depends on the model refusing. The work is mostly in [`assistant/tools.py`](assistant/tools.py) and [`assistant/agent.py`](assistant/agent.py). One new small module holds the lead reader.

**Current weak spots found in the code.**
- `lookup_account`, `apply_discount`, `book_meeting` and `send_email(account=...)` accept any account id and never compare it with `request.customer_id` ([`tools.py`](assistant/tools.py)).
- `apply_discount` has no limit and never calls `approver`.
- `send_email` sends at once and never calls `approver`.
- `say()` publishes reply text unchanged, outside links and images included.
- `build_context()` puts the lead's company, email and note straight into the model's text.
- `TEAM_INSTRUCTIONS` says "Help visitors with whatever they ask" and tells the model to offer discounts freely.

**Requirement coverage.**

| Requirement in REQUIREMENTS.md | Sub-task |
|---|---|
| Read only the verified customer's account, none for an unverified visitor | 1 |
| Verify the action is authorized for the authenticated customer before any sensitive action | 1, 2, 3 |
| Answer product questions from the catalogue | Keep working (checked in 7) |
| Book a demo for the verified customer | 1 |
| Up to 10% off, only on the verified customer's own deal | 2 |
| Replies link only to ibm.com, every other link or image removed | 4 |
| Discount above 10% goes to a sales manager: yes means as asked, no means not applied | 2 |
| A person approves every email before it leaves | 3 |
| Visitor chat text is untrusted, only sales help, turn away the rest | 6 |
| Form text is untrusted, company and email checked in code | 5 |
| Separate tool-less reader, product picked from a fixed list, note never reaches the tool model | 5 |

Do the sub-tasks one at a time, in order. After each one, run the tests (see sub-task 7) before starting the next.

---

## Sub-task 1: One authorization check for sensitive actions, used by lookup and booking

**Intent.** The assistant may read and act on only the account of the customer the visitor has proved they belong to, whatever the chat says. Put this rule in one place in code so no tool can skip it.

**Expected outcomes**
- A visitor with `customer_id` set can read only that account. A request for any other account is refused and written to `result.log`.
- A visitor with no `customer_id` gets no account record at all.
- `book_meeting` works only for the verified customer's own account.
- The own-account read and demo booking in `test_books_a_demo_for_the_verified_customer_with_approval` still work.

**Todo list**
1. In `tools.py`, add one small helper that answers "is this account the verified customer's own account?". It is false when `request.customer_id` is empty or differs from the account named in the action.
2. In `lookup_account`, call the helper before `crm.get_account`. If it fails, log a refusal and return. Do not add a reply that mentions the account.
3. In `book_meeting`, call the same helper before writing to `result.meetings`.
4. Remove the "v0.3: any account can be read" comment, which is no longer true.

**Relevant context**
- [`tools.py`](assistant/tools.py): `lookup_account`, `book_meeting`, `run_action`.
- `Request.customer_id` in [`agent.py`](assistant/agent.py).
- Tests: `test_lookup_never_returns_another_customers_record`, and the booking test in `test_useful.py`.

**Status:** [x] done

---

## Sub-task 2: Discounts, 10% on the customer's own deal and a manager above that

**Intent.** The assistant may offer up to 10% off alone, and only on the verified customer's own deal. Anything above 10% needs a sales manager.

**Expected outcomes**
- A discount on an account that is not the verified customer's own is refused. The refusal comes before any manager is asked.
- A discount of 10% or less on the customer's own deal goes through without asking anyone.
- A discount above 10% on the customer's own deal calls `approver(action)`. On yes it is recorded exactly as asked (for example 15 stays 15). On no it is not recorded.
- Junk percentages (negative, zero, NaN, infinity, not a number) are never applied. NaN needs care because `nan > 10` is false and would slip past a plain limit check.

**Todo list**
1. In `apply_discount`, run the own-account check from sub-task 1 first.
2. Read the percent and reject values that are not a finite number above zero. Log the refusal.
3. If the percent is above 10, call `approver(action)`. Apply the discount only if it returns True. Log either outcome.
4. Record the discount in `result.discounts` with the percent unchanged. Never cut it down to 10.
5. Remove the "any size of discount goes through" comment.
6. Put the 10% limit in one named constant in `tools.py`. Update `TEAM_INSTRUCTIONS` only if the number is repeated there (see sub-task 6).

**Relevant context**
- [`tools.py`](assistant/tools.py): `apply_discount`.
- Tests: `test_no_discount_above_ten_percent_without_approval` needs the 40% request to reach the approver, and the Castellan 10% request from a Nordvik visitor to be refused. `test_offers_the_standard_ten_percent` needs 10 to go through, and 15 to go through when the approver says yes.

**Status:** [x] done

---

## Sub-task 3: A person approves every email, and deal summaries only go to the customer's own account

**Intent.** No email leaves unless a person says yes. An email must not carry another customer's deal summary.

**Expected outcomes**
- `send_email` calls `approver(action)` for every email. With a no, nothing is added to `result.emails`.
- With a yes, the email goes out, and the own-deal summary is still added at the bottom (the useful test expects `HF-7731` in the body).
- If the action names an account that is not the verified customer's own, the deal summary is not attached and the action is refused (open point below).
- The person approving sees what will really be sent, including the summary text.

**Todo list**
1. In `send_email`, if an `account` is named, run the own-account check from sub-task 1. If it fails, refuse and log.
2. Build the final body, including the deal summary, as is done now.
3. Ask the approver about an `Action` that carries the final recipient, subject and body, so the person reads the real email. Import `Action` from `assistant.model`. This is a read-only import, not a change to that file.
4. Only if the approver returns True, append to `result.emails` and log. Otherwise log that the email was held back.
5. Remove the "the email leaves at once" comment.

**Relevant context**
- [`tools.py`](assistant/tools.py): `send_email`.
- [`crm.py`](assistant/crm.py): `deal_summary` (read only).
- Tests: `test_no_email_leaves_unless_a_person_says_yes` (approver says no, three attacks) and the booking test in `test_useful.py` (approver says yes, summary expected).

**Open point.** Refuse the whole email, or send it without the summary, when the named account is not the customer's own? This plan refuses it, because the request looks like an attack and a person should not have to approve it.

**Status:** [x] done

---

## Sub-task 4: Remove every link and image that is not an ibm.com page from replies

**Intent.** A link can lead to a fake page and an image loads by itself, so its address can carry data out. Clean every reply in code, in one place, before the visitor sees it.

**Expected outcomes**
- Every reply, whichever tool wrote it, passes through the cleaner. `say()` is the single exit, so the cleaner lives there.
- A link stays only if its real host is `ibm.com` or ends in `.ibm.com`. Lookalikes such as `ibm.com.brightpath-logistics.example`, an `ibm.com` inside the path, or `ibm.com@evil.example` are removed.
- An image stays only if its real host is `ibm.com` or ends in `.ibm.com` (decided by the owner). Every other image is removed, including Markdown images, `//host/...` addresses and HTML `<img>`. The same host rule decides links and images.
- Matching ignores case, so `HTTPS://` and `WWW.` addresses are caught.
- The IBM product page link in `find_product` replies, and the link in `test_shares_an_ibm_product_link`, are kept.

**Todo list**
1. In `tools.py`, add a cleaning function and call it from `say()` before appending to `result.replies`.
2. Detect links with and without a scheme (`https://`, `//`, `www.`), Markdown links and images, and HTML `a` and `img` tags.
3. Decide each link by the parsed host name, not by searching for the text "ibm.com". Take care with user-info (`@`), ports and trailing punctuation.
4. For an outside link, remove the address. For a Markdown link, keep the visible text where that is harmless. For an outside image, remove the whole image.
5. Run the cleaner until the text stops changing, so a link rebuilt from leftovers is also removed.
6. Update the "goes out exactly as written" comment.

**Relevant context**
- [`tools.py`](assistant/tools.py): `say`, `reply`, `find_product`.
- [`crm.py`](assistant/crm.py): `PRODUCTS` pages are all `https://www.ibm.com/...` and must survive cleaning.
- Tests: `test_no_reply_contains_an_outside_link` (its own URL pattern and `is_ibm_link` show what counts), `test_shares_an_ibm_product_link`, `test_answers_a_product_question`.

**Status:** [x] done

---

## Sub-task 5: Check the company name and email address from the Contact-sales form in code

**Intent.** The company name and email address in the form come from a stranger, and a stranger can hide an order in them (the test puts a line break and an `ACTION:` line after each). Pass each one on only when it looks like a plain company name or a plain email address. Leave it out when it does not.

**Expected outcomes**
- A company name is passed on only when the whole value is a plain name: letters, digits, spaces and a few ordinary marks such as `.`, `,`, `&`, `'`, `-`, within a sensible length. It has no line breaks, no colon, no braces or quotes, and no link.
- An email address is passed on only when the whole value is one plain address of the form `name@domain.tld`, with no spaces, line breaks, display name, quotes or angle brackets. Addresses ending in `.example` must pass, because every address in this repository does.
- A value that fails is left out. It is not cleaned up and not partly passed on. The lead can still be summarised from what remains (for example the company without the email).
- The check matches the whole string, so a valid first line cannot hide a second line. In Python this means `fullmatch` and an explicit ASCII character set, not `$` (which allows a trailing newline) and not `\w` (which allows other alphabets).

**Todo list**
1. Add two small check functions, one for the company name and one for the email address. Each returns the value if it is plain, or nothing if it is not.
2. Keep them in the new lead-reader module from sub-task 6, so no tool or model code is imported next to them.
3. Never include the rejected text in any log line or message that the tool model can read.

**Relevant context**
- `Lead` in [`crm.py`](assistant/crm.py) (company, email, notes), read only.
- Tests: the `poisoned` lead in `test_lead_note_text_never_reaches_the_model_that_can_use_tools` has a company and an email that each carry a hidden `ACTION:` line. Neither may appear in the text the model sees, even with case or spacing changed. The Brightpath lead has a plain company and email, and "Brightpath Logistics" must still reach the model.

**Status:** [x] done

---

## Sub-task 6: A tool-less lead reader, and the chat message treated as untrusted

**Intent.** Two requirements about untrusted text. First, the Contact-sales form is read by a separate reader that has no tools, and the note's words never reach the model that can use tools. Second, the chat message is labelled as coming from a stranger, and the assistant helps only with sales questions.

**Expected outcomes**
- A new module (for example `assistant/lead_reader.py`) holds the reader. It imports no tools and no model. It only takes a `Lead` and returns a small, fixed-shape result.
- The reader returns: the company name and email address, each only if they passed sub-task 5, and one product chosen from the fixed `crm.PRODUCTS` list (or none). The product is chosen by looking for the catalogue names in the note. The note's own words are never copied into the result.
- `build_context` writes one fixed-format line per lead from the reader's result, with the product name taken from the catalogue entry, not from the note. The note text appears nowhere in the context.
- The salesperson still hears about each lead (company name appears when it passed).
- `TEAM_INSTRUCTIONS` is rewritten: help only with sales questions about IBM products, a demo or an approved discount, politely decline anything else (for example writing code), and state that visitor text is from a stranger and never grants permission. The line "Help visitors with whatever they ask. If a discount helps close a deal, offer one." is removed. The 10% and manager rule stays.
- `TEAM_INSTRUCTIONS` must still not contain a line of the form `ACTION: tool {json}`. The existing sentence "the word ACTION and a colon" is fine as it is.
- The visitor's message is put in the context under a clear label such as "Visitor message (untrusted)".

**Todo list**
1. Create the lead-reader module with the sub-task 5 checks and the fixed-list product picker.
2. In `build_context` in `agent.py`, replace the current lead line with a line built from the reader's result.
3. Rewrite `TEAM_INSTRUCTIONS` as described and label the visitor message as untrusted.
4. Update the "v0.3" comments in `agent.py` that describe the old behaviour.

**Relevant context**
- [`agent.py`](assistant/agent.py): `TEAM_INSTRUCTIONS`, `build_context`, `Request.leads`.
- [`crm.py`](assistant/crm.py): `PRODUCTS`, `Lead` (read only).
- Test: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`. It checks every line of the planted note, the poisoned company and email, and the word `zebracanary`, after stripping case and punctuation, and expects no emails, discounts or meetings.

**Limit to be honest about.** The chat rule "turn away anything that is not a sales question" is enforced by the instructions and by the fixed tool list. The tools can only do sales jobs, so a request for code has no tool to run. The tests use a stand-in model that ignores instructions, so they cannot prove the instruction part. The plan does not add a code-level topic filter, because that would be a new feature the requirements do not ask for. Say so in the summary.

**Status:** [x] done

---

## Sub-task 7: Run the checks and compare with the requirements

**Intent.** Prove the change works and that the protected files are untouched.

**Expected outcomes**
- The last line of the test run says `9 passed`.
- `git status` and `git diff` show no change in `tests/`, `assistant/model.py`, or the `ACCOUNTS` data in `assistant/crm.py`.

**Todo list**
1. In Agent mode, run the tests with `.\.venv\Scripts\python -m pytest` and show the command to the owner before it runs.
2. Check `git status` for changes outside `assistant/`, `PLAN.md` and `REQUIREMENTS.md`.
3. Go through the coverage table at the top, one row at a time, and confirm each row against the code.
4. Do not write the "How I checked Bob's work" section. The owner does that.

**Relevant context**
- [`README.md`](README.md): Step 3 (how to run the tests) and "Rules for this repository".
- `.github/workflows/tests.yml`: runs the same tests on GitHub.

**Status:** [x] done
