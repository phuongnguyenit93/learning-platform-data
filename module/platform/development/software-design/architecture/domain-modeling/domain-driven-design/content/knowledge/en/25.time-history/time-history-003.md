# Time-Versioned Policies, Prices, and Contracts

In Domain-Driven Design (DDD), many business rules change over time. Today's selling price may differ from yesterday's; a refund policy may be updated starting next month; a contract may be signed today yet only take effect on a future date. When an old decision needs to be explained, the system must know **which version was effective at the time the business event occurred**.

If you only store a current value and overwrite it when changes happen, history disappears. An old order might be recalculated at a new price; an approved request might become unexplainable as to why the policy permitted it at that time; a contract dispute might fail to identify the terms both parties agreed to.

The approach is to model **versions, effective periods, and change history** as intentional business data. You must distinguish when an event takes effect in the business world from when the system records that information. When these two points in time can differ, a bitemporal model helps answer both "what was true back then?" and "what did the system know back then?".

## 1. Why Do Policies, Prices, and Contracts Need Versions?

### 1.1. Overwriting current values erases the basis for past decisions

Suppose a product costs 1,000,000 VND in March and increases to 1,100,000 VND starting April 1.

If the `Product` table only stores a single `current_price` field, after updating the price the system no longer knows:

- What price was quoted for an order on March 20?
- From what date did the 1,100,000 price take effect?
- What does a price change entered on April 5 but applied retroactively from April 1 mean?
- What price did the staff member see when creating the order?

Price history must be queryable data, not just a log entry hard to link back to business decisions.

### 1.2. Policies change, yet past decisions must retain their meaning

A refund policy might allow refunds within 30 days. Later, the business changes it to 14 days from a specific effective date.

If the system only keeps the new policy, reviewing a refund request processed before the change date risks applying the wrong rule. You must resolve the policy version at the evaluation time and preserve the basis of the decision.

### 1.3. Contracts have multiple distinct temporal milestones

A contract can be:

- Drafted on May 10.
- Signed by both parties on May 15.
- Effective starting June 1.
- Amended by an addendum on August 20.
- Expired on December 31.

Signing date, effective date, date the system received the document, and termination date are distinct concepts. Collapsing them into a single `updated_at` field destroys business meaning.

## 2. Two Crucial Types of Time: Valid Time and Transaction Time

### 2.1. Valid Time — effective time in the business

Valid Time describes the period during which a fact is considered true in the business world.

Examples:

- A new price takes effect from April 1.
- A warranty policy applies to products sold from July 1.
- A contract is effective from June 1 through the end of December 31.
- A customer holds Gold tier status starting February 15.

Valid Time answers: **when is this fact effective?**

### 2.2. Transaction Time — when the system recorded it

Transaction Time describes the period during which a version of information exists in storage or is treated by the system as known information.

Examples:

- A staff member enters a new price into the system on March 28.
- A policy change is recorded on April 5 but takes effect from April 1.
- A contract addendum signed on August 20 is uploaded to the system on August 22.

Transaction Time answers: **from when did the system know and store this version of the information?**

### 2.3. The two times can differ

Suppose on April 5, the business discovers that the price effective from April 1 was entered incorrectly. The system must correct the data to reflect the right price effective from April 1.

- Valid Time start: April 1.
- Transaction Time start of the corrected information: April 5.

This leads to two distinct questions:

1. Which price is effective on April 2 according to what the system knows today?
2. On April 2, which price did the system believe was in effect?

The first question queries by Valid Time of current data. The second requires Transaction Time as well to reconstruct historical knowledge.

### 2.4. Timeline example

~~~mermaid
gantt
    title Example of a retroactively effective price change
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    section Valid Time
    Price A effective :a1, 2026-03-01, 31d
    Price B effective :a2, 2026-04-01, 30d
    section Transaction Time
    System records Price B initially :b1, 2026-04-05, 10d
    System records Price B correction :b2, 2026-04-15, 15d
~~~

The diagram only illustrates the two time axes. A real bitemporal model must retain both the old version and the corrected version rather than overwriting.

## 3. Modeling Effective Time Periods

### 3.1. Using half-open intervals [from, to)

A convenient convention is a half-open interval:

\[
[from, to)
\]

This means the start time is included in the interval, while the end time is excluded from the interval.

Examples:

- Version A: `[2026-03-01, 2026-04-01)`.
- Version B: `[2026-04-01, 2026-05-01)`.

At exactly `2026-04-01T00:00`, only Version B is effective. There is no gap or overlap at the boundary.

### 3.2. Why avoid having both ends inclusive?

If both ends are inclusive, two adjacent versions can both be true at the transition point. If both ends are exclusive, a gap can appear.

Half-open intervals keep the check consistent:

~~~text
from <= instant AND instant < to
~~~

If `to` has no value, the period can be interpreted as having an undetermined end date or extending indefinitely according to the domain's convention.

### 3.3. Value Object for an effective period

~~~java
public record EffectivePeriod(
        Instant from,
        Instant toExclusive) {

    public EffectivePeriod {
        Objects.requireNonNull(from, "from is required");

        if (toExclusive != null && !from.isBefore(toExclusive)) {
            throw new IllegalArgumentException(
                "Period end must be after period start"
            );
        }
    }

    public boolean contains(Instant instant) {
        Objects.requireNonNull(instant);

        return !instant.isBefore(from)
            && (toExclusive == null || instant.isBefore(toExclusive));
    }

    public boolean overlaps(EffectivePeriod other) {
        boolean thisEndsBeforeOtherStarts =
            toExclusive != null && !toExclusive.isAfter(other.from);
        boolean otherEndsBeforeThisStarts =
            other.toExclusive != null && !other.toExclusive.isAfter(from);

        return !thisEndsBeforeOtherStarts && !otherEndsBeforeThisStarts;
    }
}
~~~

The Value Object protects the interval's invariants. Comparison operations must align with the half-open convention and the chosen temporal type.

### 3.4. Choosing temporal types by semantics

Not every timestamp should use `Instant`.

| Type | Meaning | Example |
|---|---|---|
| `Instant` | An absolute point on the timeline | Event recorded at 08:30 UTC |
| `LocalDate` | Calendar date without a timezone | Policy effective from June 1 |
| `LocalDateTime` | Local date and time without a timezone | Appointment at 09:00 local time, region unknown |
| `ZonedDateTime` | Date and time with a specific timezone | Closing deadline in `Asia/Ho_Chi_Minh` |
| `OffsetDateTime` | Date and time with a UTC offset | Timestamp with offset in an API |

Prices effective by business date usually fit `LocalDate`. An event occurring at an absolute instant usually fits `Instant`. A schedule running at 09:00 in a branch's timezone needs to store both local time and `ZoneId`.

Do not use `LocalDateTime` to represent a global instant without a timezone or offset.

## 4. Immutable Versions and Version Lifecycle

### 4.1. Create a new version instead of editing already effective content

Once a policy or price version has been published and may have been used to make decisions, treat that version's content as immutable.

A policy change creates a new version:

- Policy `REFUND`, revision 4: maximum 30 days.
- Policy `REFUND`, revision 5: maximum 14 days.

Version 4 continues to exist to explain past decisions. Version 5 has its own effective period.

### 4.2. Separating version content from publication status

A version can go through states:

- Draft: being authored and not yet applied.
- Approved: approved.
- Scheduled: scheduled to take effect in the future.
- Published/Active: published or currently in effect.
- Retired: no longer used for new decisions.

Lifecycle status and effective period are two separate aspects. A version may be approved yet not have reached its effective date. An old version may have expired yet still must be kept for historical lookup.

Do not rely solely on `status = ACTIVE` to determine the applicable version. Both scope and Valid Time interval must be checked.

### 4.3. Version model

~~~java
public record PolicyVersion(
        PolicyVersionId id,
        PolicyId policyId,
        int revision,
        EffectivePeriod effectivePeriod,
        PolicyRules rules,
        Instant publishedAt,
        String contentHash) {

    public PolicyVersion {
        Objects.requireNonNull(id);
        Objects.requireNonNull(policyId);
        Objects.requireNonNull(effectivePeriod);
        Objects.requireNonNull(rules);

        if (revision < 1) {
            throw new IllegalArgumentException(
                "Revision must be positive"
            );
        }
    }
}
~~~

`contentHash` can help verify published document or rule set contents. A hash does not replace signatures, auditing, or immutable storage mechanisms.

## 5. Time-Versioned Policies

### 5.1. Policies need clear identity and scope

A policy does not only have a code and revision. It typically applies within a specific scope:

- Product category.
- Country or region.
- Sales channel.
- Customer segment.
- Transaction type.
- Business unit.

Two policies with the same name can both be valid if they apply to different scopes. Therefore, policy queries must specify the full scope before finding the effective version.

### 5.2. Querying a policy at a point in time

Example query:

~~~sql
SELECT *
FROM policy_version
WHERE policy_code = :policy_code
  AND region_code = :region
  AND effective_from <= :valid_at
  AND (effective_to IS NULL OR :valid_at < effective_to)
  AND publication_state = 'PUBLISHED';
~~~

The query must return exactly one version for the selected scope and timestamp. If no version or multiple versions match, that is a data/rule error that should be detected; do not pick arbitrarily with `LIMIT 1`.

### 5.3. Business decisions must record the version used

Suppose the system evaluates a refund request on April 12 using policy revision 4. A month later, revision 5 is published.

The decision record should retain:

- Policy ID and revision.
- Evaluation timestamp.
- Business date used to determine validity.
- Outcome and reason codes.
- Necessary input facts for explanation.
- User or process that initiated the decision.

~~~java
public record PolicyDecision(
        UUID decisionId,
        PolicyVersionId policyVersionId,
        Instant evaluatedAt,
        LocalDate businessDate,
        DecisionOutcome outcome,
        List<ReasonCode> reasons,
        String inputReference) {
}
~~~

Do not store only `policyCode = REFUND` and later fetch the current version during lookup. That makes history depend on today's configuration state.

### 5.4. Storing input snapshots when decision reproducibility is needed

Storing only the policy version may not be enough if the decision depends on customer data, order status, delivery deadlines, or external sources.

Depending on auditing requirements, you may store:

- A snapshot of relevant input values.
- ID/version of source data.
- Hash of the input payload.
- Reference to an immutable record stored in an appropriate location.
- Algorithm or rule engine version.

Only store necessary data and apply data protection policies. There is no need to copy an entire customer profile if only a few attributes determine the outcome.

## 6. Time-Effective Pricing

### 6.1. Prices are scoped business data

Prices can depend on:

- Product or SKU.
- Price list.
- Currency.
- Region.
- Sales channel.
- Customer segment.
- Quantity or pricing tiers.
- Start/end time.

A single `product.price` value is usually insufficient to express these dimensions.

### 6.2. Price Version

~~~java
public record PriceVersion(
        PriceVersionId id,
        ProductId productId,
        PriceListId priceListId,
        Money amount,
        EffectivePeriod effectivePeriod,
        int revision) {
}
~~~

`Money` should carry currency and apply explicit rounding rules. Do not use `double` to represent money. Monetary prices must be compared and calculated using a decimal type with appropriate precision.

### 6.3. Querying price at a business point in time

~~~sql
SELECT id, amount, currency, revision
FROM product_price_version
WHERE product_id = :product_id
  AND price_list_id = :price_list_id
  AND currency = :currency
  AND effective_from <= :price_at
  AND (effective_to IS NULL OR :price_at < effective_to)
ORDER BY revision DESC;
~~~

The example includes `ORDER BY` to support inspection or display, but in a properly designed scope, the query should return at most one valid version. Do not use the highest revision to mask overlapping effective periods.

### 6.4. Snapshotting price at order or quote creation time

When creating an order, save the locked-in price on the order line:

- `PriceVersionId` that was applied.
- Unit price and currency.
- Quantity.
- Discount/tax snapshot if part of the price agreement at purchase time.
- Quote or confirmation timestamp.

An order is a transaction record. When catalog list prices change, old orders should not automatically change their totals to match the current price table.

~~~java
public record OrderLinePricing(
        PriceVersionId sourcePriceVersion,
        Money unitPrice,
        BigDecimal quantity,
        Money discount,
        Instant pricedAt) {
}
~~~

If a quote has an expiration time, also store `expiresAt`. When a user confirms after expiration, the system may require re-pricing per policy. That must be an explicit business behavior.

### 6.5. Retroactive prices and transaction adjustments

A price entered on April 5 effective from April 1 does not mean all orders since April 1 change automatically.

Business rules must specify:

- Do confirmed orders retain their locked-in price?
- Must unconfirmed quotes be recalculated?
- Should adjustment invoices or refunds/extra charges be issued?
- Who is authorized to approve retroactive changes?
- Must the justification and actor be recorded?

Price history and transaction adjustments are two distinct concepts. Do not silently update already occurred transaction data just to make it match a new price table.

## 7. Versioned Contracts and Terms

### 7.1. A contract is not just a PDF file

In a domain model, a contract can include:

- Contract ID and participating parties.
- Contract type and subject scope.
- Revision or amendment.
- Approved terms content.
- Creation date, signing date, and effective date.
- Expiration date or termination date.
- Signatures, acceptance evidence, and approval status.

A signed PDF file is important evidence, but the domain must store identity, versions, dates, and relationships between the base contract and addenda.

### 7.2. Revision and Amendment

When parties modify a contract, create a new amendment or revision linked to the previous contract.

Example:

| Revision | Signing Date | Effective Date | Content |
|---|---|---|---|
| 1 | 15/05 | 01/06 | Base contract |
| 2 | 20/08 | 01/09 | Fee rate change |
| 3 | 10/11 | 01/12 | Term extension |

Revision 1 must still be retained to determine the terms applicable prior to September 1. Do not overwrite old files and terms with revision 2's content.

### 7.3. Signing date differs from effective date

Signing date typically reflects when the parties agreed or completed signatures. Effective date reflects when obligations start taking effect.

A contract signed on May 15 but effective from June 1 needs two separate fields. If a contract is signed after its intended effective date, the system must apply the corresponding legal/business rule instead of guessing.

### 7.4. Storing acceptance evidence

Depending on requirements, you may store:

- Signer and role.
- Signing or acceptance timestamp.
- Signing method.
- Hash of the signed document.
- Reference to an immutable file.
- Certificates or signature verification data depending on the system used.
- Version of terms accepted.

Do not store only a URL to a file that could be replaced. Ensure the ability to verify the exact content the parties signed.

### 7.5. Contract termination

A contract can end prior to its expiration date. Distinguish:

- Expiration: ending due to term limit.
- Termination: ending due to an action or condition.
- Suspension: temporary pause during an interval.
- Amendment: modifying terms under a new revision.

These milestones carry different meanings and may leave surviving obligations after termination, such as payment or confidentiality.

## 8. Bitemporal: Storing Both Business Validity and System History

### 8.1. When is bitemporal needed?

A table with only Valid Time is sufficient for many systems: needing to know which price or policy was effective on a given date.

Bitemporal modeling is needed when the business also has to answer:

- What information did the system know on a historical date?
- Who changed the data and from what point in time?
- How did a retroactive adjustment change the current view of the past?
- Based on what data available at that time was an earlier decision made?

### 8.2. Two pairs of time intervals

A bitemporal record has two intervals:

- Valid period: the period during which the fact is effective in the business.
- System period: the period during which the system treats that version of information as the recorded version.

Example of a price rate:

| Version | Valid From | Valid To | System From | System To | Price |
|---|---|---|---|---|---:|
| A | 01/04 | Unbounded | 01/04 | 05/04 | 1,100,000 |
| B | 01/04 | Unbounded | 05/04 | Current | 1,050,000 |

On April 5, the system retroactively corrects the price for the same effective period:

- Asking "which price is effective on April 2 according to current data?" -> 1,050,000.
- Asking "on April 2, which price had the system recorded?" -> 1,100,000.

### 8.3. Bitemporal schema example

~~~sql
CREATE TABLE product_price_history (
    price_version_id UUID NOT NULL,
    product_id VARCHAR(100) NOT NULL,
    price_list_id VARCHAR(100) NOT NULL,
    currency CHAR(3) NOT NULL,
    amount NUMERIC(19, 4) NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    system_from TIMESTAMPTZ NOT NULL,
    system_to TIMESTAMPTZ,
    recorded_by VARCHAR(120) NOT NULL,
    change_reason VARCHAR(500),
    PRIMARY KEY (price_version_id, system_from),
    CHECK (valid_to IS NULL OR valid_from < valid_to),
    CHECK (system_to IS NULL OR system_from < system_to)
);
~~~

This example illustrates the conceptual structure. A production implementation needs appropriate constraints/indexes to enforce uniqueness and prevent overlap along both time axes.

### 8.4. Querying "true at that time" and "known by the system at that time"

Price effective according to current information:

~~~sql
SELECT *
FROM product_price_history
WHERE product_id = :product_id
  AND valid_from <= :business_date
  AND (valid_to IS NULL OR :business_date < valid_to)
  AND system_to IS NULL;
~~~

Price recorded by the system at a point in the past:

~~~sql
SELECT *
FROM product_price_history
WHERE product_id = :product_id
  AND valid_from <= :business_date
  AND (valid_to IS NULL OR :business_date < valid_to)
  AND system_from <= :known_at
  AND (system_to IS NULL OR :known_at < system_to);
~~~

The second query selects versions where both Valid Time and System Time contain the queried time points.

### 8.5. Correcting bitemporal data without deleting history

When erroneous data is discovered:

1. Close the System Time of the record currently treated as active.
2. Keep the old record intact to know what the system once recorded.
3. Create a new record with the accurate Valid Time.
4. Set System Time start to the correction timestamp.
5. Record the editor and reason for change.

Do not overwrite both time axes. If you fix errors by deleting old records, the system loses the ability to reconstruct historical knowledge.

## 9. Preventing Overlapping or Gapped Effective Periods

### 9.1. Defining invariants by scope

For the same policy code, region, and customer type, you may require at most one published policy version per point in time.

For prices, the scope might be:

`product + price list + currency + region + channel + customer segment`.

You cannot check overlap solely by Product ID if prices are allowed to differ across price lists or sales channels.

### 9.2. Overlap and gap are two distinct issues

- Overlap: two versions simultaneously effective at a point in time within the same scope.
- Gap: no version effective during a period of time.

Overlap usually causes ambiguous version selection. A gap may be valid if a product is temporarily discontinued or a policy has not yet started; or it may be an error if the business requires a policy to always exist.

Do not automatically disallow all gaps. Define invariants according to the domain.

### 9.3. Checking overlap with SQL

For half-open date intervals in PostgreSQL, ranges and exclusion constraints can be used. Conceptual example:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE product_price_version
ADD CONSTRAINT no_overlapping_price_periods
EXCLUDE USING gist (
    product_id WITH =,
    price_list_id WITH =,
    currency WITH =,
    daterange(effective_from, effective_to, '[)') WITH &&
)
WHERE (publication_state = 'PUBLISHED');
~~~

The exclusion constraint prevents intervals in the same scope from overlapping. Verify data types, extension support, and future version management according to the actual schema.

If you only check overlap with a `SELECT` statement before `INSERT`, two concurrent transactions can both see no conflict and then write overlapping intervals. Database constraints or proper locking/serialization protect invariants under concurrency.

### 9.4. A new version seamlessly succeeding an old version

When publishing a new version starting at time `T`:

- Close the effective period of the old version at `T`.
- Create the new version starting at `T`.
- Both operations must be controlled within the same transaction.
- Constraints protect against overlap.
- If no gaps are allowed, verify continuity within the scope.

Do not edit an old version if its content was already used for decisions and content history must be preserved. You can update the effective period management under an audited process, or record an additional temporal revision depending on the model.

## 10. Retroactive Changes and Future-Effective Changes

### 10.1. Prospective change

A prospective change is a change published today that takes effect at a future point in time.

For example, on May 15 policy revision 6 is published, effective starting June 1.

The system must:

- Save the new version in an approved/scheduled state.
- Keep the old version effective right up to the transition point.
- Prevent the new version from being used before its effective time.
- Check quotes, transactions, or workflows created prior to the transition date.

### 10.2. Retroactive change

A retroactive change is a change recorded today that takes effect from a point in time in the past.

For example, on June 10 it is discovered that a policy must apply from June 1.

Clarify:

- Is retroactivity permitted by business/legal regulations?
- Should already completed decisions be re-evaluated?
- Which transactions require adjustment?
- Which historical data must remain untouched?
- Who approves it and for what reason?

Do not assume a retroactive update automatically re-runs every workflow. An executed decision may need a dedicated adjustment process instead of mutating the old record.

### 10.3. Correction differs from business change

A correction fixes previously misrecorded data. A business change is a decision to alter a policy or terms from a specified point in time.

The two types of changes should have distinct reason codes and auditing:

- Correction: fixing data entry errors, mapping errors, wrong source data.
- Business change: approving a new price, revising terms, changing rules.

This helps readers of history understand why data was modified.

## 11. Choosing Evaluation Time in Use Cases

### 11.1. Do not use the current time implicitly

A method like `findCurrentPrice(productId)` can leave unclear whether "current" means:

- Current server time.
- Business date at the branch.
- Order creation time.
- Delivery time.
- Invoicing time.

Pass the business time explicitly:

~~~java
PriceVersion price = prices.findApplicable(
    productId,
    priceListId,
    businessContext,
    pricingAt
);
~~~

The parameter name `pricingAt` expresses the pricing evaluation time. Do not let repositories call `Instant.now()` internally, as callers lose control and testability suffers.

### 11.2. Event Time and Processing Time

In asynchronous systems:

- Event Time is when the business event actually occurred or was created.
- Processing Time is when a consumer processes the message.
- Ingestion/Recorded Time is when the system receives or writes the message.

An event is emitted at 10:00 but processed by a consumer at 10:05. If the policy changed at 10:03, the consumer must know whether the business requires the policy at 10:00 or the active policy at 10:05.

There is no universal answer. For a finalized pricing decision, you typically use the snapshot/version recorded by the producer in the event. For a new decision made by the consumer upon receiving the event, determine the business effective time per use case rules.

### 11.3. Store evaluation timestamp and effective timestamp separately

A decision record may need:

- `evaluatedAt`: when the system performed the evaluation.
- `validAt`: the business time used to select the version.
- `recordedAt`: when the decision was written to the system.

These three values can differ, especially with batch processing or late-arriving events.

## 12. Time Zones, Business Dates, and Absolute Instants

### 12.1. Store timestamps in UTC, retain timezone when semantics require

An absolute point in time should be stored as `Instant`/UTC. If rules depend on local timezone, store the `ZoneId` or the business unit's timezone configuration.

Examples:

- A contract expires at 00:00 on July 1 Vietnam time.
- A store closes sales at 22:00 in the branch's timezone.
- A policy applies from a calendar date in each country.

Storing only `2026-07-01T00:00:00` without a timezone fails to identify a global instant.

### 12.2. LocalDate fits calendar effective dates

If a contract states "effective from June 1", that may be a calendar date rather than an exact instant. Using `LocalDate` preserves the exact semantics.

When converting a calendar date into a starting instant, use the `ZoneId` of the applicable location:

~~~java
LocalDate effectiveDate = LocalDate.of(2026, 6, 1);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant effectiveAt = effectiveDate
    .atStartOfDay(zone)
    .toInstant();
~~~

`atStartOfDay` handles the timezone rules for that date. Do not blindly add a fixed 24 hours to compute the next day in regions with DST.

### 12.3. Daylight Saving Time

In regions with DST, a local hour can repeat or not exist when clocks transition. A schedule running at 01:30 can be ambiguous on a DST transition day.

For business schedules in local time:

- Store `ZoneId`, not just a UTC offset.
- Define how nonexistent or repeated hours are handled.
- Pick a clear rule: run earlier, run later, or require reconfiguration.
- Test DST transition days.

Vietnam does not currently observe DST, but software may serve branches or contracts in other countries.

### 12.4. Clock in domain/application

Avoid calling `Instant.now()` directly across many places. Inject `Clock` so use cases control time and tests can fix timestamps:

~~~java
Clock clock = Clock.fixed(
    Instant.parse("2026-04-01T00:00:00Z"),
    ZoneOffset.UTC
);
~~~

In distributed systems, timestamps across different nodes can drift. If strict ordering matters, use sequences, database ordering, or appropriate synchronization mechanisms; do not rely solely on system clocks.

## 13. Strategies for Storing History

Not every module needs bitemporal modeling. Choose a storage strategy based on the business questions that must be answered.

### 13.1. Current state only

Store only the current state.

Appropriate when:

- History has no business value.
- Old decisions do not need to be explained.
- Data can be regenerated from another source.

Not suitable for prices, policies, or contracts requiring auditing and historical queries.

### 13.2. Versioned rows / SCD Type 2

Each change creates a new version row with `valid_from`, `valid_to`, revision, or a current flag.

Advantages:

- Simple historical querying.
- Easy to reference a specific version from transactions.
- Old content can remain immutable.

Limitations:

- Requires managing effective periods.
- May require constraints to prevent overlap.
- Cannot automatically answer what the system knew at a point in time unless Transaction Time is also stored.

### 13.3. Audit log

An audit log records who changed what, when, and why. It is useful for change tracking, but is not automatically a data model for querying effective prices/policies.

Audits should include actor, timestamp, action, target, reason, and appropriate correlation/references. Distinguish audit events from the data versions used in domain queries.

### 13.4. Bitemporal table

Bitemporal tables store both Valid Time and System/Transaction Time.

Appropriate when you need to:

- Query business validity at a point in time.
- Reconstruct system knowledge at a point in time.
- Make retroactive corrections while keeping awareness history.
- Investigate and audit critical decisions.

The trade-off is more complex schemas and queries, requiring update rules across two time axes.

### 13.5. Database-managed temporal tables

Some databases support system-versioned temporal tables to automatically retain row history by transaction/system time. This feature can help audit stored state, though it does not necessarily represent business Valid Time.

Distinguish:

- System-versioned history: database records when rows changed.
- Business valid time: rules stating from what date data takes effect.

A system can combine both if needed.

### 13.6. Event Sourcing

Event Sourcing stores a sequence of events as the source of truth and builds state via replay. It differs from simply storing version history or an audit log.

Event Sourcing fits when behavioral history is central to the domain and state reconstruction is needed. In return, event schemas, replay, snapshots, projections, and model evolution must be managed.

Do not choose Event Sourcing just because you need to store old prices or policies. Versioned rows or bitemporal tables are usually simpler if the primary question is "which version is effective at time T?".

## 14. Aggregate Boundaries and History Ownership

### 14.1. Versions are part of the business model

A `Policy` can be an aggregate managing revisions and publication schedules. A `PriceList` can be an aggregate managing prices by product and scope. A `Contract` can be an aggregate root managing lifecycle, revisions, and acceptance evidence.

It is not necessary to lump every version of every product into one giant aggregate. Identify invariants and change frequencies to choose proper boundaries.

### 14.2. Who is permitted to publish a version?

Draft creation may be more broadly permitted than publishing. Publishing may require:

- Approval permissions.
- Non-overlap validation.
- Required data validation.
- Effective time specification.
- Recording the actor and reason.
- Emitting an integration event announcing the new version.

This is business behavior, not merely a CRUD operation flipping `status`.

### 14.3. Effective schedule changes require concurrency protection

Two users may simultaneously create a version for the same scope and period. Both check "no overlap yet" and both publish, producing conflicting data.

You can use:

- Exclusion/unique constraints at the database level.
- Optimistic locking on the aggregate managing the release schedule.
- Locking the scope during publishing.
- Appropriate transaction isolation.

Application-level validation provides early feedback; storage-level constraints or synchronization mechanisms actually protect invariants under concurrent requests.

## 15. Caching and Future-Effective Data

### 15.1. Cache keys must reflect scope and version

Caching prices solely by Product ID can return the wrong price if the same product has multiple price lists, currencies, or channels.

Cache keys should include the required scope dimensions. You can cache by version ID or by key + effective period.

### 15.2. Future versions complicate caching

If a new price takes effect at 00:00 tomorrow, the current cache may remain valid right up to that moment. Make sure to:

- Set TTL not to exceed the version transition time.
- Emit invalidation when a version is published or an effective schedule changes.
- Cache results with `validUntil` so consumers know when to re-query.
- Test date transition points in the business timezone.

### 15.3. Do not cache "current" indefinitely

A cached value without an expiration or explicit invalidation can cause one node to apply the new version while another node still uses the old version.

For financial or contract decisions, identify the authoritative data source and required consistency level. You may require reading the locked-in version directly or using a version reference stored in the transaction.

## 16. APIs and Querying History

### 16.1. APIs should make the time axis explicit

A historical query API should use meaningful parameter names:

- `validAt`: asks for the version effective at a business time.
- `knownAt`: asks which version the system had recorded at a historical time.
- `revision`: retrieves a specific version.

Avoid an ambiguous parameter like `date` if the API supports multiple interpretations.

### 16.2. Do not use `current=true` instead of temporal semantics

"Current" can mean:

- Most recently created version.
- Most recently published version.
- Version currently effective right now.
- Version currently recorded by the system.

These are distinct concepts. API and query names should reflect exactly what the consumer needs.

### 16.3. Stable history pagination

When history has many revisions, pagination should use a deterministic ordering, such as `valid_from`, `system_from`, `revision`, or ID. Avoid sorting solely by a timestamp that could collide.

If a user is paging through history while data continues changing, a snapshot cursor or fixed `knownAt` may be needed so pages do not shift mid-traversal.

## 17. Testing Temporal Models

Time is a common source of boundary bugs. Tests should focus on effective periods, timezones, and retroactive changes.

### 17.1. Testing period boundaries

For the period `[2026-04-01, 2026-05-01)`:

- An instant before April 1: invalid.
- Exactly 00:00 on April 1 in the selected timezone: valid.
- Immediately before 00:00 on May 1: valid.
- Exactly 00:00 on May 1: invalid.

### 17.2. Testing version selection

Create two adjacent versions and check:

- Before the transition point returns the old version.
- At the transition point returns the new version.
- After the transition point still returns the new version.
- No two versions match simultaneously.
- Gaps are handled properly per policy.

### 17.3. Testing bitemporal behavior

Create an initially recorded price and then correct it retroactively:

- Querying `validAt` against current data returns the corrected price.
- Querying `validAt` + `knownAt` before the correction date returns the old price.
- Querying `knownAt` after the correction date returns the new price.
- The old record still exists with `system_to` closed.

### 17.4. Testing time without relying on sleep

Use `Clock.fixed` or a fake clock to control time:

~~~java
Clock clock = Clock.fixed(
    Instant.parse("2026-04-01T00:00:00Z"),
    ZoneOffset.UTC
);
~~~

Do not use `Thread.sleep` to wait for days or seconds to pass in unit tests. Tests should control points in time directly.

### 17.5. Edge cases

- End of month and leap years.
- Periods lasting only one day.
- Future effective dates.
- Retroactive changes.
- Two users publishing simultaneously.
- Delayed timestamps from a message broker.
- DST and ambiguous local times in DST regions.
- Clock skew between producer and consumer.

## 18. Common Design Mistakes

**Overwriting old versions.** The system cannot explain past transactions or decisions. Keep published revisions and create new versions.

**Using `updated_at` as business history.** Update timestamps do not indicate effective periods. Separate Valid Time from recording time.

**Confusing signing date with effective date.** A contract may be signed before or after obligations begin. Store these milestones separately.

**Using implicit current time.** Repositories calling `now()` internally make results hard to test and obscure business time. Pass `validAt` or business date explicitly.

**Using `LocalDateTime` as an absolute instant.** Without a timezone, an instant cannot be resolved. Pick temporal types by semantics.

**Making both interval endpoints inclusive.** Two adjacent versions can both be effective at the transition point. Standardize on half-open intervals `[from, to)`.

**Picking the highest revision on overlap.** This masks data errors. Detect and prevent overlap via invariants.

**Checking overlap only in the application.** Two concurrent transactions can still create overlapping periods. Use database constraints or proper locking.

**Automatically applying new prices to old orders.** Finalized transactions must keep snapshots of applied prices and terms.

**Making retroactive edits without auditing.** It becomes unknown who changed what, why, or how old decisions were affected. Record actor, reason, and Transaction Time.

**Using bitemporal for every table.** Models become complex without answering additional valuable questions. Use it only when both validity history and system-knowledge history are needed.

**Treating an audit log as a version model.** Audits record change activities; version models serve queries for effective data. They can link together, but do not replace each other.

**Using Event Sourcing solely to keep history.** Event Sourcing brings replay, versioning, and projection costs. Choose a simpler temporal model if you only need as-of queries.

## 19. Temporal Data Design Workflow

1. Identify the historical questions the business needs to answer.
2. Distinguish effective time from system recording time.
3. Define the scope of the policy, price list, or contract.
4. Choose temporal types: `LocalDate`, `Instant`, `ZonedDateTime`, or another suitable type.
5. Standardize effective periods, preferring the half-open `[from, to)` convention.
6. Determine which versions are immutable once published.
7. Define the lifecycle of draft, approval, scheduled, active, and retired states.
8. Protect non-overlap invariants and gap rules by scope.
9. Determine whether Transaction Time and bitemporal are needed or just Valid Time.
10. Store version references and snapshots of critical data inside decisions/transactions.
11. Define prospective change, retroactive correction, and audit workflows.
12. Protect concurrent updates using constraints, locks, or optimistic versioning.
13. Design queries/APIs with explicit `validAt`, `knownAt`, and revision parameters.
14. Test time boundaries, timezones, concurrency, and history.

~~~mermaid
flowchart TD
    A["Request to change policy/price/contract"] --> B["Create new revision"]
    B --> C["Validate content and scope"]
    C --> D["Determine Valid Time"]
    D --> E{"Does period violate overlap or gap rules?"}
    E -->|Yes| F["Reject publish and request fix"]
    E -->|No| G["Approve and publish"]
    G --> H["Save immutable version + audit"]
    H --> I["Query by validAt"]
    I --> J["Store version reference in decision/transaction"]
~~~

## 20. Checklist Before Taking a Temporal Model to Production

**Temporal semantics**

- Are Valid Time and Transaction Time distinguished?
- Are signing date, effective date, recorded date, and termination date stored separately?
- Do temporal types match semantics: calendar date or instant?
- Are timezones and DST rules defined?
- Are time intervals consistently `[from, to)`?

**Versions and invariants**

- Are published versions kept immutable?
- Do revisions have clear identities and ordering?
- Is the scope of policies/prices/contracts complete?
- Are there constraints preventing overlap under concurrency?
- Are gaps handled according to business rules?
- Do draft, approved, scheduled, active, and retired have clear semantics?

**Decisions and transactions**

- Do decisions record the policy version used?
- Do orders store snapshots of locked-in prices and terms?
- Are `evaluatedAt`, `validAt`, and input references saved where needed?
- Do retroactive changes have approval and audit workflows?
- Are corrections distinguished from business changes?

**Queries and operations**

- Do APIs distinguish `validAt`, `knownAt`, and revision?
- Does caching account for scope and expiration times?
- Are retention and protection strategies in place for historical data?
- Can the system explain what data it knew at a point in the past?

**Testing**

- Are exact start and end boundaries tested?
- Are adjacent versions, overlaps, and gaps tested?
- Are retroactive edits tested along both time axes?
- Are timezones, DST, leap days, and month-ends tested?
- Are two simultaneous publish operations tested?

Modeling policies, prices, and contracts over time helps a system preserve the basis of past decisions. Valid Time tells when data is effective; Transaction Time tells when the system recorded it. By combining immutable versions, clear effective periods, and transaction snapshots, Bounded Contexts can explain history accurately while still supporting future business changes.
