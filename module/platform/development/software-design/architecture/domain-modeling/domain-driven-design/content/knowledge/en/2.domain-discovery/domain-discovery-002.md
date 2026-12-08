# Interviewing Experts Using Concrete Business Scenarios and Examples

In Domain-Driven Design (DDD), the domain model must reflect how the business actually operates. To build such a model, the development team needs to understand how domain experts view the work, what decisions they make, the rules governing those decisions, and the exact meaning of the terms they use.

Interviewing experts is a **domain discovery** activity, not merely gathering a list of requirements. A general question usually receives only an abstract answer such as "the order is checked, paid for, and delivered to the customer." When walking through a specific order with an expert, the development team can uncover critical details: when an order is considered valid, who has the authority to reserve stock, what happens when inventory discrepancies occur, when partial delivery is allowed, and when the business must issue a refund.

An effective interview technique is to start from a real scenario, reconstruct the sequence over time, probe deeply into each decision, and then vary one or two conditions to clarify the rules. The desired outcome is a verifiable understanding of the business, together with a language clear enough for experts and developers to continue domain modeling.

## 1. Why Interview Using Concrete Scenarios?

Domain knowledge often resides in experience and work habits. Experts may know very well how to solve a problem yet find it hard to articulate the entire process as a complete description. They may also skip steps they consider obvious, or use a term familiar to their department that carries a different meaning in another department.

Abstract questions tend to elicit idealized process answers:

- "How does the order processing workflow work?"
- "When is an order considered complete?"
- "If stock is short, what does the system need to do?"

These questions are useful as openers, but insufficient for understanding the business. Answers may omit decision-makers, data examined, applicable conditions, exceptions, and cross-department responsibilities.

They can be turned into questions anchored to a specific case:

| General Question | Scenario-Based Question |
|---|---|
| How does order processing work? | Pick a recent order and walk through it from when the customer submitted the order until it was finished. |
| When is an order considered complete? | For this order, who confirmed completion, at what time, and based on what evidence? |
| How are stock shortages handled? | The last time the warehouse found actual stock was lower than the order quantity, what did everyone do next? |
| Who has authority to cancel an order? | In this specific case, who requested cancellation, who approved it, and what condition made the request acceptable? |

Concrete scenarios help interviewees recall actual actions and decisions. They also allow the interviewer to test answers by asking follow-ups: "What happened right after that?", "Why did you choose this approach?", and "If a condition changed, would the outcome differ?"

A single scenario does not represent the entire business. It is a starting point to uncover rules, which then need to be compared with other cases.

## 2. Preparing Before the Interview

### 2.1. Define What Needs to Be Discovered

Do not start with a goal as broad as "understand the entire sales process." Choose a trackable scope, such as:

- How the business receives and confirms orders.
- How stock is reserved and inventory discrepancies are handled.
- Conditions allowing order modification or cancellation.
- How a transaction is determined to be paid.
- How post-delivery complaints are handled.

A clear goal helps the interviewer know which decisions to probe deeply and avoids letting the conversation drift into unrelated topics.

### 2.2. Select the Right People and Roles

One expert may deeply understand part of a process while not knowing every decision in other departments. When a workflow spans multiple roles, interview the people who directly perform the work, the people accountable for decisions, and the people receiving results at the next step.

For example, to understand short-shipped orders, you may need to talk with warehouse staff, customer care, and the person authorized to decide the resolution. Each person can offer a different perspective on the same event.

Do not assume the person with the highest title best understands day-to-day situations. People handling work directly often know exceptions that process documentation never mentions.

### 2.3. Prepare Artifacts and Memory Aids

Where permitted, ask the expert to pick a processed record or an example with sensitive data redacted. Items such as processing tickets, forms, order statuses, notifications, reports, or transaction histories help both sides look at the exact same occurrence.

Agree on how to protect customer data and internal information. Use only the data necessary for domain discovery; ask permission before recording or saving restricted documents.

### 2.4. Make Hypotheses Explicit

Interviewers often bring assumptions from prior experience, for example:

- Orders are only confirmed after payment.
- Stock is always reserved as soon as the customer places the order.
- Every order can be delivered in multiple shipments.

Write these down as hypotheses to verify. Do not turn them into facts simply because they fit how systems are typically designed.

A good question to test a hypothesis is: "Are there cases where an order is confirmed before payment?" or "Is stock ever reserved before the order is confirmed?"

## 3. Scenario-Based Interview Workflow

An interview can follow seven steps. This sequence creates a natural storytelling flow while helping the interviewer move from observable events to the underlying business rules.

### Step 1: Introduce Purpose and Scope

Make it clear that the goal is to understand how the work happens, not to evaluate individual performance or ask the expert to design software. Agree on the scope and how notes will be recorded.

You can open with:

> I want to understand how the team handles orders with inventory issues. Could you pick a recent case and walk me through what happened?

This opening invites the expert to talk about real work instead of asking them to recite an idealized process.

### Step 2: Pick a Real Case

Prioritize a recent case with a clear sequence of events within the discovery scope. You can start with a normal case to understand the main flow, then choose an exception case to uncover rules.

Prompting questions:

- What recent order or transaction do you recall that clearly illustrates this process?
- What made that case notable?
- Who participated in handling it?
- What was the final outcome?

If the expert slips into describing a general process, gently bring the conversation back to the chosen case: "In the order you just mentioned, how did that happen specifically?"

### Step 3: Reconstruct the Timeline

Ask the expert to narrate from when the event started, step by step through each action and outcome. Do not rush into technical solutions.

For each step, clarify:

1. What just happened?
2. Who performed it or was accountable?
3. What information did that person receive?
4. What did they do or decide?
5. What outcome appeared after that action?
6. Who took over the next step?

For instance, instead of writing "warehouse processes the order," find out when warehouse staff receive the picking list, where they check quantities, how they handle discrepancies, and which department they notify.

You can sketch a simple timeline during the conversation:

~~~text
Customer submits order
    |
    v
Order received
    |
    v
Check availability
    |
    +---- Sufficient stock --> Continue processing
    |
    +---- Stock shortage ----> Choose option by rule
                                  |
                                  v
                            Notify outcome
~~~

The diagram is only an initial capture frame. Steps, names, and processing branches must be confirmed with the expert.

### Step 4: Probe Deeply into Each Decision

Describing an action does not explain why that action happened. Focus on points involving human choice or judgment.

Useful questions:

- Why did you choose that option?
- What other options existed?
- What condition made this option acceptable?
- Who has authority to make the decision?
- Are there cases requiring approval?
- What happens if there isn't enough information?
- Can the decision be changed later?

Pay special attention to words like "must," "only when," "unless," "normally," "allowed," and "not allowed." They often point directly to business rules or exception conditions.

### Step 5: Vary One Condition to Find Rule Boundaries

After understanding one case, ask about a variant close to the original case. Change only one factor at a time to identify what alters the outcome.

Examples:

- What if the order has enough stock, but payment fails?
- What if the warehouse discovers a shortage after the order has been confirmed?
- What if the customer requests cancellation after the warehouse has packed the goods?
- If two orders request the last unit of stock, who gets priority?
- If the customer agrees to receive goods in multiple shipments, does the process differ?

Avoid asking only far-fetched hypothetical scenarios. Prioritize cases that have actually occurred, then ask about unseen possibilities to clarify rule boundaries.

### Step 6: Clarify Domain Terms

When the expert uses a key word, ask what it means in the situation just described.

Examples:

- Does "order received" mean the business logged the request, accepted the order, or committed to delivery?
- Does "reserve stock" mean noting an expected quantity, locking quantity for one order, or moving items to a separate area?
- Does "delivered" mean goods left the warehouse, the carrier picked them up, or the customer received them?
- Does "refunded" mean a refund request was created or money actually returned to the customer's account?

Do not replace the expert's terminology with terms familiar to developers. If both sides use the same word with different meanings, the model will easily misrepresent the business.

### Step 7: Summarize and Confirm

At the end of the session, retell the sequence in your own words and ask the expert to confirm:

- Are the steps in the right order?
- Were any decisions missed?
- Which rules hold only under certain conditions?
- Are there exceptions needing further discussion?
- Which terms need sharper definitions?

If the expert corrects your interpretation, record the correction. A confirmed summary is more valuable than notes reflecting only the interviewer's understanding.

## 4. Practical Example: Discovering Rules for Short-Stock Orders

This section uses a hypothetical retail scenario to illustrate how to ask questions. The options below are not default rules for every business; the interviewer must ask experts to determine actual policies.

### 4.1. Starting from the Incident

Suppose a customer orders three items. At the preparation step, warehouse staff discover only two items are available. Prior inventory information showed three items were available.

Instead of asking immediately "how should the system handle this?", ask the expert to recount a similar case that actually happened.

The interviewer needs to clarify:

- When was the order created and received?
- At which step was inventory checked?
- Was stock already reserved for the order?
- Who detected the discrepancy?
- How was the actual quantity verified?
- Which department was notified?
- Who decided the final option?
- When was the customer notified?
- How was payment handled?

### 4.2. Exploring Business Options

When confirming a stock shortage, a business may have multiple policies. For example:

| Possible Option | What to Ask the Expert |
|---|---|
| Ship available items | Is partial delivery allowed? Who confirms with the customer? How do shipping costs change? |
| Wait for restock | How long is the wait window? Does the order hold the missing items? What happens on timeout? |
| Propose substitute items | Who selects substitutes? Under what condition must the customer agree? How is price recalculated? |
| Cancel entire order | Who has authority to cancel? Is customer confirmation required? How is payment handled? |
| Partial cancellation | Does the rest of the order proceed? How are amounts and related fees recalculated? |

Do not put all options into the model as if they all exist. The table's purpose is to help the interviewer ask systematically and determine which options the business actually applies.

### 4.3. Comparing Scenarios

Vary the conditions and ask the expert whether the outcome changes:

| Scenario | Points to Explore |
|---|---|
| Shortage before order confirmation | Is the order accepted? Can the customer adjust quantity? |
| Shortage after stock reservation | Is reservation treated as a commitment? Who handles the discrepancy? |
| Shortage after payment | How are funds held, refunded, or adjusted? |
| Customer agrees to partial delivery | Is the remaining part still tracked under the same order? |
| Customer does not respond to proposal | Until when does the order wait? Who decides the next step? |

From these answers, the development team can identify conditions that alter the business flow. For instance, the timing of shortage detection may matter because accountability and payment handling differ before and after order confirmation.

### 4.4. Identifying Events, Actions, and Rules

In DDD, distinguish what someone requests to be done from what actually happened.

- **Command:** intent requesting an action, e.g., request order cancellation or confirm partial delivery.
- **Domain event:** a business-meaningful occurrence that has happened, e.g., order was canceled or stock was reserved.
- **Business rule:** a condition governing an action or decision, e.g., partial delivery is only allowed when the customer has agreed.
- **Policy:** a regulation specifying how the business reacts when an event or condition occurs, e.g., when the warehouse reports a shortage, ask customer care to contact the customer.

For example, "request order cancellation" does not mean "order was canceled." The request may require approval or may be rejected. Similarly, "request refund" does not prove money was successfully refunded.

These concepts are aids for analyzing the story, not labels to attach mechanically to every sentence. Identify a domain event only when experts confirm it is something that happened and matters to the business.

## 5. Question Categories to Uncover Hidden Rules

A normal processing flow rarely reveals the full domain model. Interviewers should explore the following scenario categories.

### 5.1. Normal Cases

Understand the most common flow, participating roles, required inputs, and expected outcomes.

- Where does this case typically start?
- What are the minimum preconditions to begin?
- Who is accountable at each step?
- What outcome indicates the work is complete?

### 5.2. Boundary Cases

Boundary cases help locate the edges of rules.

- If quantity equals exact minimum stock level, how is it handled?
- If a transaction occurs at the exact expiration moment, how is it treated?
- Does a value equal to the approval threshold require higher-level sign-off?
- When a required piece of information is missing, where does the process stop?

### 5.3. Exceptions and Failures

Do not just ask "what happens when there is an error?". Ask who detects the error, when, and how the business handles the aftermath.

- What if payment fails after the order is already created?
- Who monitors when an external system stops responding?
- If data between two departments mismatches, which source is used for confirmation?
- Can it be retried? If retried multiple times, what prevents duplicate processing?

### 5.4. Changed-Decision Cases

The business may allow reversing or altering a prior decision.

- When can customers edit or cancel a request?
- Which decisions are irreversible?
- Once handed over to another department, who has authority to make changes?
- When editing information, which steps must be re-executed?

### 5.5. Concurrency and Conflict Cases

A rule may hold when there is only one transaction but fail when multiple transactions occur simultaneously.

- If two customers buy the last unit at the same time, who gets priority?
- What if two staff members process the same request simultaneously?
- Is locking resources or re-checking before committing required?
- Who is responsible for resolving cases where two departments record conflicting outcomes?

### 5.6. Manual Intervention Cases

Manual actions often reveal authority and rules that are not explicitly documented.

- Who is allowed to override an automated outcome?
- Is a reason or approval required?
- Is an audit trail saved for changes?
- Can the next handler see why the change was made?

When recording answers, distinguish formal rules from workarounds caused by limitations in current tools or processes.

## 6. Discovering the Domain's Shared Language

DDD uses Ubiquitous Language so domain experts and developers communicate using terms with consistent meaning within a model boundary.

Interviews are an opportunity to spot language issues:

**One word, multiple meanings.** For example, "order received" may be understood by sales as request logged, while the warehouse understands it as an instruction to prepare goods.

**Multiple words, same concept.** One department calls it "holding stock" while another calls it "locking inventory," yet both may describe the same action. Verify before treating them as synonyms.

**Familiar words missing conditions.** "Valid customer," "successful delivery," or "completed order" sound clear but usually require specific conditions.

For each important term, record:

| Component | Content to Clarify |
|---|---|
| Term | The word experts actually use |
| Definition | Meaning within the domain being explored |
| Example | A scenario accurately demonstrating the concept |
| Counter-example | An easily confused scenario that does not belong to the concept |
| Using role | Department or role using the term |
| Scope | Where this definition is valid |
| Open questions | Points not yet agreed upon or needing verification |

Do not force departments to share one word if they are genuinely talking about two different concepts. Language differences may reflect differences in responsibilities, rules, or boundaries between bounded contexts.

## 7. From Interview Notes to Evidence for the Domain Model

After an interview, turn the story into reviewable and verifiable information. Do not immediately turn every noun into an entity or every verb into a domain event.

Signs to watch for:

| Signal in the Story | Follow-Up Analysis Question |
|---|---|
| An object with a lifecycle that needs distinction from others | Does the object have its own identity tracked over time? Possible Entity candidate. |
| A value defined by its attributes | Are two values with identical attributes considered equivalent? Possible Value Object candidate. |
| A requested action | Is this an intent to process or an event that already happened? Possible Command. |
| A completed occurrence | What business significance does it have, and which departments need to know? Possible Domain Event. |
| A condition that must always hold | Who enforces that condition? When violated, how does the business react? Possible Invariant. |
| An event triggering a subsequent action | Which rule or Policy decides the reaction? |

For example, the expert says "staff confirm stock reservation." Ask what commitment that confirmation creates, whether it has a deadline, which order the quantity is reserved for, and what happens upon expiration. Only after understanding the business meaning should you consider what objects, states, and rules belong in the model.

Also distinguish **state** from **event**. "Awaiting delivery" may be an order's current state; "order handed over to carrier" describes something that happened. One state may be formed from multiple events, and one event may cause multiple related objects to change.

### 7.1. Record the Origin of Each Conclusion

For every rule or definition, note where it came from:

- Expert recounted a case that occurred.
- Practitioner described daily operations.
- Authorized person explained policy.
- An illustrative form or record.
- An unverified hypothesis.

This recording style helps developers separate facts from inference. If two experts give different answers, do not pick the one that sounds more logical. Record the role, conditions, and scope each person refers to, then investigate whether there is a difference in policy or bounded context.

### 7.2. Do Not Equate the Business with Current Implementation

Experts may describe an operation by screen name, button label, or step in the current software. Ask for the business purpose of that action.

For example, "clicking the change status button" does not tell you what the business is confirming. It could mean confirming goods are packed, confirming handover, or just updating internal progress. These meanings differ even if the current UI uses a single button.

Understand business commitments and outcomes before deciding how to represent them in software.

## 8. Confirming Understanding After the Interview

A good interview produces initial hypotheses and evidence. To avoid building a model based on one individual's interpretation, perform these verification steps:

1. **Reconstruct the timeline.** Write steps in order, noting roles, decisions, and outcomes.
2. **Separate rules from examples.** Clearly note what is general policy and what only applied to the narrated case.
3. **Cross-check with other cases.** Ask another expert or operator about similar cases and conditions that change outcomes.
4. **Verify terminology.** Review definitions and examples to spot polysemy or differing terms.
5. **Flag unclear points.** Record unanswered questions, who can confirm them, and what evidence is needed.
6. **Send results back to the expert for review.** Ask them to fix misinterpretations before using the notes as a modeling basis.

If contradictions appear, find the cause before merging answers. Two people may be talking about two transaction types, two points in time, or two scopes of responsibility. In DDD, such differences can signal a bounded context boundary to explore.

## 9. Common Interview Mistakes

### Asking Only About the Ideal Process

An ideal process fails to show what staff must do when data is missing, customers change requests, or external systems fail. Ask for a real case and ask about an exceptional scenario as well.

### Embedding Solutions in Questions

A question like "Should the system automatically cancel orders when stock is short?" already suggests a solution. Ask "When stock is short, on what conditions does the business decide to continue or cancel the order?" to discover the rule first.

### Accepting "Normally" as an Answer

"Normally" can hide many business branches. Follow up with: "Are there cases not handled that way?", "When did the last exception happen?", and "Who decides how to handle it?"

### Interviewing Only One Role

One person may understand their own step well without knowing the prior department's commitment or the next department's conditions. Verify handoff points with related roles.

### Confusing Current Workarounds with Business Rules

A staff member might use spreadsheets or phone calls because the current system lacks a feature. Do not assume that action is a mandatory rule. Ask why it must be done and what outcome the business needs to guarantee.

### Rushing to Name Model Elements

Interview notes may contain appealing nouns and verbs, but that is not enough to conclude they are Entities, Value Objects, Aggregates, or Domain Events. First understand definitions, identity, lifecycle, and related rules.

### Failing to Re-Confirm Understanding

Interviewer notes can miss conditions or misinterpret terms. Summarize for the expert to confirm and keep record of what they correct.

## 10. Note-Taking Template for an Interview Session

You can use the following template to keep interviews consistent while remaining flexible per topic.

### Interview Information

| Item | Content |
|---|---|
| Topic | Business scope to explore |
| Participants | Relevant roles and responsibilities |
| Goal | Main questions to answer |
| Selected scenario | Short description of the real case |
| Time and context | When, where, what conditions |
| References | Permitted records or documents |

### Scenario Timeline

| Order | Event / Actor | Action or Decision | Condition / Rule | Outcome |
|---:|---|---|---|---|
| 1 | Who or what initiates? | What is the first action? | Starting condition? | What is recorded? |
| 2 | Who receives? | What do they check or decide? | Which rule applies? | What outcome appears? |
| 3 | Who handles next? | What options exist? | Condition to choose? | To whom does responsibility transfer? |

### Rules and Exceptions

| Rule to Verify | Evidence / Example | Exception | Confirming Party | Knowledge Status |
|---|---|---|---|---|
| Condition for business action to be permitted | Case that happened | Case altering outcome | Authorized role | Confirmed / Needs follow-up |

### Domain Language

| Term | Provisional Definition | Example | Easily Confused Terms | Open Questions |
|---|---|---|---|---|
| Word used by expert | Meaning within explored scope | Case showing exact meaning | Words likely interpreted similarly | Points needing verification |

### Open Questions and Confidence Level

For each unclear point, record:

- Question to answer.
- Why the answer affects the model.
- Who can confirm.
- What scenario or evidence is needed.
- Whether the current conclusion is confirmed fact, hypothesis, or inference.

The note template is not meant to create the longest document possible. It helps the development team preserve the link between real stories, discovered rules, and later modeling decisions.

## 11. Ready-to-Use Question Bank

**To start from an incident**

- Could you tell me about a recent case?
- Where did the incident start, and who was the first person involved?
- What was the final outcome of that case?

**To reconstruct the workflow**

- What happened immediately before this step?
- Who received the outcome after this step?
- What information was used to make the decision?
- Were any steps performed outside the normal workflow?

**To discover rules**

- What conditions must be true?
- Who has the authority to decide?
- Which cases are rejected?
- Are there exceptions, and who is allowed to approve an exception?
- Can this decision be changed later?

**To explore boundary and failure cases**

- What happens if a piece of information is missing?
- What happens if two requests occur at the same time?
- If the next step cannot be carried out, who handles it?
- If an outcome was recorded incorrectly, how can it be corrected?

**To clarify language**

- When you say "completed," what are you confirming?
- Are there cases called by a different name?
- Does this term have the same meaning in another department?
- What is a case that looks similar yet does not belong to this concept?

**To confirm understanding**

- Is my summary accurate so far?
- Did I miss any conditions?
- If we change this condition, does the outcome change?
- Who else should confirm this rule?

## Conclusion

Interviewing experts with concrete business scenarios and examples helps developers move from high-level descriptions to the decisions and rules actually governing business operations. Starting from a real case, reconstructing the timeline, understanding the rationale behind each decision, testing exceptions, and confirming terminology produce verifiable understanding.

In DDD, the quality of the domain model depends on the quality of domain understanding. Interview notes must preserve stories, evidence, rules, language, and remaining uncertainties. When experts and developers jointly confirm this information, they have a stronger foundation for building a model and ubiquitous language that accurately reflect the business.
