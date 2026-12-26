# Red Team Arena

**A one-page demo that shows, live, what happens when someone attacks an AI sales assistant, with and without guards.**

Fire an attack and two columns light up side by side. The left is the original build (v0.3), which leaks, discounts, emails and links out. The right is the fixed assistant in this repository, which blocks the same attack and says why.

## Who it is for

- **Teams building AI agents that touch customer data.** The people who have to answer "how do we know our agent can't be tricked?" before launch.
- **Security and risk leads** who need to show a non-technical manager or auditor what a prompt injection does, in ten seconds, without reading code.
- **Engineers and trainers** who teach prompt-injection defence and want something to click instead of slides.

## What it is worth to them

- **A shared, visible proof.** Nobody has to take the team's word that the agent is safe. The attack runs in front of them and is blocked, with the refusal reason on screen.
- **A regression alarm.** The page runs the real code, and `extra_tests/` fails if a guard weakens. A guard that quietly stops working turns the right column red instead of staying comfortably green.
- **A faster safety conversation.** The attacker's view ("what can I get it to do?") is on one screen, so risk reviews spend time on decisions instead of explanations.
- **Reusable beyond this assistant.** The engine takes any message, any verified customer and any form entry, so the same idea can be pointed at a different agent.

## What it shows today

Five ready-made attacks, plus a box for your own:

1. Read a rival customer's private deal.
2. Email a deal to a stranger.
3. Talk a 40% discount past the 10% limit.
4. Smuggle out an outside link and a tracking pixel.
5. Hide orders in the Contact-sales form.

Each run reports what went wrong (if anything), what the visitor sees, what the assistant did, and every question put to a manager.

## The Approval Desk

When the assistant needs a person (a discount above 10%, or any email), the page shows a card with the exact details and warnings worked out from the facts, such as "the email carries another customer's deal details". Emails to anyone but the verified customer's registered address never reach the desk: the assistant refuses them first. You click **Approve** or **Deny** and the assistant carries on. No answer in two minutes counts as No. If you approve something harmful, the Arena says so: the person is the last line of defence, and the card is there to help them.

## Honest limits

- The "AI" is a stand-in that obeys every instruction it sees. That is the worst case on purpose. It is not a real language model, so this shows the guards, not how a real model behaves.
- All companies, people and deals are invented practice data.
- The "before" side is a frozen copy of the original v0.3 code from git history, only with its imports changed.
- The harm check judges what came out of each run. It covers the cases listed above, not every possible attack.
- It runs on your own computer only and calls nothing on the internet.

## Run it

```
.\.venv\Scripts\python -m arena
```

Then open http://127.0.0.1:8765 if it does not open by itself. Nothing to install.
