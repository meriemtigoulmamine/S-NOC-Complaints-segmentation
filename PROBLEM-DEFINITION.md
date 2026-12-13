# Problem Definition: DSIP4 UC5 — AI Agent for SNOC Support Automation

> **Status:** Updated with mentor/PO answers
> **Last updated:** 2026-06-28
> **Method:** Product Discovery (The Mom Test, SVPG Four Risks)
> **Delivery update:** The solution is being delivered to **Djezzy**, which already runs the real infrastructure: Active Directory, corporate email platform, PostgreSQL, the real SNOC platform, and AI servers. The agent integrates with Djezzy by swapping the mock tool layer (CSV AD, Gmail, mock SNOC backend) and configuration only — the LangGraph workflow logic is unchanged. See `architecture.md` → **Djezzy Integration**.

---

## 1. The Core Problem

### What breaks
Requests for SNOC support actions (account creation, account unlocking, OTP update, password reset) arrive by email to `digitaltechnicalsupport@djezzy.dz`. When these requests arrive **outside working hours** (5 PM–8 AM, weekends, holidays), they sit unanswered until the next business day.

During that waiting period:
- The **POS cannot operate** — the account is locked, password doesn't work, OTP can't be received
- The **company loses revenue** — the POS can't process transactions
- The **supervisors are on call on personal phones** — frustrated, tired, prone to mistakes

Additionally, there's an **11 AM peak** where daytime volume overwhelms the team.

### Scope
| Aspect | Detail |
|--------|--------|
| Target coverage | **All traffic** (not just after-hours) |
| Escalation | Only true edge cases go to humans (API errors, suspicious patterns) |
| Success target | ≥90% autonomous resolution |
| Peak pain time | ~11 AM (busiest) |
| Gap times | 5 PM–8 AM + weekends + holidays (>70% of the week currently unstaffed) |
| Time remaining | ~1 month (DSIP program end) |

### The gap
| | Current state | Desired state |
|---|---|---|
| Availability | Business hours only + on-call burnout | 24/7 automated |
| Response time | Hours to next day (or stressful after-hours) | Seconds to real-time |
| Human effort | Manual for every request | Automated for routine, humans handle edge cases |

### Previous attempt
- Supervisors built an **n8n workflow automation** solution
- Hit ~75% success rate (measured via flow result logs & n8n flow success rate)
- Called a **failure** by the builders themselves
- **Root cause of failure:** sandbox environment not powerful enough + insufficient performance time (NOT classification errors)
- Supervisors **want a better solution** — they're not threatened, they're asking for it

---

## 2. The 4 Operations — Exactly Defined

| # | Operation | What it does | Server(s) | Required Parameters | Clarification |
|---|-----------|-------------|-----------|-------------------|---------------|
| 1 | **Account Creation (VPN Access)** | Creates an Active Directory account so the user can authenticate | AD | `pos_code` (8 digits), `pos_name`, `tel`, `region` | VPN access = AD account creation. Same thing. |
| 2 | **Account Unlocking** | Checks both SNOC & AD to see if locked, then unlocks if the org is active | SNOC + AD | `pos_code` (8 digits) | Locked ≠ inactive. Do not confuse with deactivated accounts. |
| 3 | **OTP Number Update** | Updates the phone number where OTP codes are sent | SNOC + AD | `pos_code` (8 digits), `tel` (9 digits, Djezzy number, with or without leading 0) | New number must be Djezzy. Agent should accept `0` prefix or not. |
| 4 | **Password Reset** | Updates the POS password | AD | `pos_code` (8 digits) | |

### Code format rules
| Code | Format | Notes |
|------|--------|-------|
| POS code (PDV) | 8 digits | Unique identifier for the point of sale |
| Tel / OTP / Token | 9 digits server-side | Djezzy phone number. Agent should accept with or without leading zero. |

---

## 3. The Actors & Request Flow (Updated)

### Request flow
```
POS (blocked) → calls → Animateur (in the field, on phone)
                    → writes email → sends to → digitaltechnicalsupport@djezzy.dz
                                                  ↓
                                        [CENTRAL MAILBOX]
                                                  ↓
                                        Supervisor reads & resolves
                                              (or Help Desk via phone)
```

### Email intake: CLARIFIED
- **Where emails go:** `digitaltechnicalsupport@djezzy.dz` (central mailbox)
- **Where supervisors read:** from the field or phone calls (they pull from this central inbox or get calls)
- **Help Desk role:** can unlock accounts and reset passwords. Receives calls from POS, animateurs, and supervisors. Can also receive emails.
- **Relationship:** Yes, there is a relationship between Help Desk and animateurs/supervisors

### Actors

| Persona | Role | How they interact | Pain | Success looks like |
|---------|------|------------------|------|-------------------|
| **POS owner** | Ultimate beneficiary — can't sell when blocked | Via animateur | Lost revenue, frustrated customers | Never blocked, or unblocked instantly |
| **Animateur de zone** | Composes the email (on phone, in the field). Covers tens of POS. | Emails `digitaltechnicalsupport@djezzy.dz` | Has to stop what they're doing to write an email for every block | Request handled without them having to chase |
| **Supervisor** | Receives the email and resolves the action | Reads from central mailbox + phone calls | Manual, repetitive, 24/7 on-call on personal phones → **frustrated and tired** | Fewer routine requests, focus on exceptions |
| **Help Desk** | Can unlock and reset passwords. Receives calls from POS, animateurs, and supervisors. | Phone calls (primary), also emails | High volume of repetitive queries, coordination with supervisors | Clear escalation path, automated triage |
| **Digital Technical Support team** | ❓ Role still being clarified — exists but exact function in new model unknown | ❓ | ❓ | ❓ |
| **IT team** | Integrates & maintains systems | Technical backend | Unknown | Reliable, auditable system |

---

## 4. The Previous Solution — What We Now Know

| Question | Answer |
|----------|--------|
| **What type of system?** | n8n workflow automation |
| **How was 75% measured?** | Flow result logs & n8n flow success rate |
| **What caused the 25% failure?** | Sandbox environment not powerful enough + not enough performance time |
| **Who built it?** | The supervisors themselves |
| **Do they want a new one?** | Yes — they called their own work a failure and want better |

**Key insight:** The failure was **infrastructure/performance**, not logic or classification. This means the problem wasn't "the AI wasn't smart enough" — it was "the system couldn't keep up." This is a very different starting point for the new solution.

---

## 5. The AI Agent's Decision Boundaries (as defined by mentor)

### What the agent handles autonomously
All 4 operations (account creation, unlocking, OTP update, password reset) — assuming:
- The request is clear and complete
- The required fields are present and valid
- The APIs are reachable and responding

### What the agent escalates to a human
The agent does NOT blindly process everything. It escalates when:
- **An API is unreachable** (infrastructure failure)
- **It hits an API error** (action can't complete)
- **Something looks suspicious** — e.g.:
  - Same person requesting multiple phone number changes
  - Repeated password resets for the same POS
  - Unusual patterns that suggest fraud or error

### Edge cases — known
- Wrong identifiers (POS code, OTP number that don't match records) → agent tries, action fails, escalate
- Unknown request types → don't match 4 known operations → escalate
- Suspicious patterns (repeated changes, same requester) → escalate

---

## 6. Answered Questions — Moved from Unanswered to Known

| Question | Answer | Source |
|----------|--------|--------|
| What are the 4 operations exactly? | Account creation (AD), unlocking (SNOC+AD), OTP update (SNOC+AD), password reset (AD) | Mentor |
| VPN access vs account creation? | Same thing — VPN access = AD account creation | Mentor |
| Locked vs inactive? | Different. Locked ≠ inactive. Agent checks both before acting. | Mentor |
| Where do animateurs send emails? | `digitaltechnicalsupport@djezzy.dz` | Mentor |
| Where do supervisors read requests? | From the field / phone calls | Mentor |
| How was 75% calculated? | n8n flow logs & success rate | Mentor |
| What caused 25% failure? | Sandbox not powerful enough + performance time insufficient | Mentor |
| Help Desk role? | Can unlock and reset passwords. Receives calls from POS, animateurs, supervisors. Also emails. | Mentor |
| Relationship Help Desk ↔ animateurs/sups? | Yes, there is a relationship | Mentor |
| POS code format? | 8 digits | Mentor |
| Phone/OTP/Token format? | 9 digits (Djezzy number), agent should handle with/without leading 0 | Mentor |
| Will we get real APIs? | No — use mock. Schema confidential but will share field naming examples. | Mentor |

---

## 7. Still Unanswered Questions (for PO/mentor)

### 7.1 Volume & patterns
- [ ] **What fraction of daily requests arrive outside working hours?** (evenings, weekends, holidays)
- [ ] **Of those after-hours requests, what proportion are each type?** (creation vs unlock vs OTP vs reset)
- [ ] **Is there seasonality or predictable spikes?** (e.g., end of month, promotion periods, Ramadan, etc.)
- [ ] **What is the current average response time** for after-hours requests vs business-hours requests?
- [ ] **Does the Help Desk operate after hours, or only supervisors?**

### 7.2 Success definition
- [ ] **What exactly counts as "90% success"?** Is it the same metric as the old n8n flow success rate? Or a new definition?
- [ ] **Does a successful action include sending a confirmation response email** back to the requester?
- [ ] **What's the expected format/language of the response?** (French? Arabic? Template? Human-sounding?)

### 7.3 The response workflow
- [ ] **After an action is taken, is a confirmation email sent back?**
- [ ] **Who sends the confirmation today** — the supervisor manually, or is it automatic?
- [ ] **What language are confirmations written in?** (French? Arabic? Both?)
- [ ] **Is the confirmation just "done" or does it include information?** (e.g., new password, new OTP number)

### 7.4 Clarification loops (how often does info need to be chased?)
- [ ] **How often does the supervisor need to reply back asking for missing info?**
- [ ] **What information is typically missing or wrong?** (POS code, phone number, region?)

### 7.5 Whitelist & authorization
- [ ] **How is the whitelist maintained?** (email domain, individual addresses, groups?)
- [ ] **Are there different authorization levels** for different action types? (e.g., only supervisors can create accounts?)
- [ ] **What happens to requests from non-whitelisted senders?** Reject? Escalate?
- [ ] **Is the whitelist the source of truth, or is there additional auth (AD groups)?**

### 7.6 Email threading & multi-request
- [ ] **What percentage of emails contain multiple POS codes in a single email?** (batch requests)
- [ ] **How should the agent handle email threads (RE:/TR:)?** Are replies new requests or follow-ups?
- [ ] **What non-request messages come in?** (confirmations, error reports, status checks)

### 7.7 Human cost on support team
- [ ] **What is the turnover rate** in the supervisor / help desk team?
- [ ] **Have mistakes been made** due to fatigue after-hours?
- [ ] **Is there a retention risk** if this isn't solved?

### 7.8 DSIP & governance
- [ ] **What specific data governance principles from Majesteye training apply to this project?** (data localization? anonymization? audit trails?)
- [ ] **How will governance implementation be rated?** (documentation, process adherence, technical implementation?)
- [ ] **Does the use of historical emails for training require any consent/anonymization?**

---

## 8. Risk Matrix (SVPG Four Risks)

| Risk Type | Current Assessment | Confidence Level | Needs More Investigation? |
|-----------|-------------------|------------------|--------------------------|
| **Value** — Will anyone use it? | **High** — problem is real, blocking, painful, and the team wants it | High | Need to hear directly from animateurs (not just supervisors/PO) |
| **Usability** — Can users interact with it? | **Medium** — email input is familiar, but agent needs to parse messy mobile-written emails in 3 languages | Medium | Need to test against real email samples |
| **Feasibility** — Can we build it? | **Medium** — operations are well-defined (AD + SNOC APIs), mock APIs available, LLM can handle parsing. But sandbox performance killed the last attempt. | Medium | Need to ensure infrastructure is adequate this time |
| **Business Viability** — Does it work for the business? | **Medium** — ROI plausible from reduced blocked-POS time and reduced supervisor burnout. But 90% target needs validation. | Low | Need financial loss data per blocked POS hour |

---

## 9. Open Decisions to Make

- [ ] **Success metric:** What exactly counts as "90% success"? Same as old n8n metric or new?
- [ ] **Response workflow:** Does the agent reply with a confirmation email after acting? In what format?
- [ ] **Suspicious pattern detection:** What specific rules define "too many changes" or "too many resets" — or does the LLM decide?
- [ ] **Batch requests:** If one email requests operations for 3 different POS, does the agent handle all 3 separately?
- [ ] **Thread handling:** Are `RE:` emails treated as new requests or context for existing ones?

---

## 10. Project Context

| Aspect | Detail |
|--------|--------|
| Program | DSIP (Digital Startup Innovation Program) — Djezzy + Majesteye |
| Company | Djezzy (Optimum Telecom Algérie) — state-owned, 17.9M+ subscribers |
| Timeframe | ~1 month remaining (hackathon-style) |
| Stakes | No penalty for failure — but team wants to ship something real |
| Personal goal | Deliver a working solution to be remembered for |
| Governance training | Being trained by Majesteye startup, rated on implementation |
| Previous attempt | n8n workflow built by supervisors — 75%, killed by sandbox performance |
| Infrastructure | Djezzy Cloud available (sovereign cloud, ARPCE-accredited) |

---

*This document is a living artifact. Last updated 2026-06-28 after mentor session. Next step: validate remaining open questions with PO and begin data preparation.*
