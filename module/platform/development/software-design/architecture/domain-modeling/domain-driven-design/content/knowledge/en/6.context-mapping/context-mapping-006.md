# Conformist: Accepting the Upstream Context's Model

In a system with multiple bounded contexts, two teams cannot always co-design integration contracts tailored to both sides' needs. Sometimes a team depends on data or services provided by another team yet lacks sufficient bargaining power to request model changes. In that case, the consuming team may choose **Conformist**: accepting the upstream context's model and language, and structuring its own software around that representation.

In Domain-Driven Design (DDD), Conformist is a relationship pattern between bounded contexts represented on a context map. It describes model dependency and influence between parties. The downstream team reduces translation costs and can integrate quickly, yet must accept concepts, structures, and changes decided by upstream.

For example, a business uses a third-party shipping platform. The provider defines statuses `CREATED`, `PICKED_UP`, `IN_TRANSIT`, `DELIVERED`, and `EXCEPTION`. The business's operations team might use those exact statuses in its delivery tracking model because it cannot ask the provider to change the API. This is a Conformist choice if the external model is adopted directly within the consuming context.

Conformist is not the default choice for every integration. Teams must understand short-term benefits, long-term dependency costs, and the conditions under which accepting an external model makes sense.

## After This Lesson

You will be able to:

- Explain Conformist and the roles of upstream and downstream in a context map.
- Distinguish Conformist from Customer-Supplier, Partnership, and Anti-Corruption Layer.
- Recognize when a downstream team has practical reasons to accept upstream's model.
- Analyze benefits, risks, and dependency costs of a Conformist relationship.
- Organize source code, contracts, and tests to control upstream impact.
- Build a roadmap when upstream's model changes or when downstream needs to regain autonomy.

## 1. What Is Conformist?

**Conformist** is a relationship in which the downstream bounded context accepts the model, language, and contract provided by the upstream bounded context. Downstream does not maintain an independent domain model fully shielded from upstream's influence; it adapts its representations to align with the provider.

Two roles in the relationship:

- **Upstream:** the context providing data, capabilities, or services that another context depends on. Upstream controls the model and typically decides how it changes.
- **Downstream:** the context consuming data or services from upstream. Downstream bears the impact when upstream's model, contract, or operations change.

Conceptual diagram:

```mermaid
flowchart LR
    U[Upstream context<br/>Model and contract controlled by upstream]
    D[Downstream context<br/>Accepts upstream model]
    U -->|Data / API / events| D
    D -.->|Little or no influence on model| U
```

The core point is not whether two systems call APIs or share libraries. What matters is that downstream accepts how upstream defines concepts and lacks a domain translation layer to shield its own model from upstream's language.

### Why Does a Team Choose Conformist?

Common situations include:

- Upstream is a SaaS vendor or third-party service that does not allow customers to customize its model.
- Upstream is a legacy system managed by another organization or department; downstream lacks authority to request changes.
- Upstream is a shared enterprise platform that has become the standard data source.
- The cost of building and maintaining a separate translation model exceeds the benefit of keeping an independent model.
- Downstream's business domain is close enough to upstream's model that accepting it does not distort important rules.
- The team needs fast integration and accepts a manageable level of dependency.

Conformist can be a pragmatic decision. However, that decision should be made after assessing how well upstream's model fits, the domain's strategic importance, and the likelihood of changing vendors or source systems.

## 2. How Does Conformist Differ from Customer-Supplier?

Conformist and Customer-Supplier both involve upstream and downstream, yet differ in how much influence the consuming party has.

In a **Customer-Supplier** relationship, downstream is upstream's customer in an organizational sense: downstream can state needs, negotiate priorities, or help agree on change plans. Upstream still provides the capability, yet has coordination mechanisms to weigh downstream needs.

In a **Conformist** relationship, downstream accepts upstream's model because it has little ability to influence it. Upstream lacks incentive or obligation to adjust its model to suit downstream's specific needs.

| Criterion | Customer-Supplier | Conformist |
| --- | --- | --- |
| Downstream influence | Can state needs and negotiate priorities | Very limited or none |
| Model decisions | Controlled by upstream, with downstream coordination | Primarily decided by upstream |
| Handling differences | Both sides can adjust contracts through discussion | Downstream adapts to upstream's model |
| Main cost | Coordination, planning, and contract maintenance | Dependency, adaptation, and handling upstream changes |
| Example | Two internal teams align on an API for mutual needs | An application must use a fixed schema from an external vendor |

Do not call a relationship Customer-Supplier merely because there is a request/response API or a service contract. Check whether downstream can influence upstream's priorities and how capabilities are delivered.

## 3. How Does Conformist Differ from Anti-Corruption Layer?

An **Anti-Corruption Layer (ACL)** is a translation layer that protects downstream's model from upstream's model. An ACL translates external language, structures, and rules into an internal model suitable for the downstream bounded context.

Conformist takes the opposite direction: downstream accepts upstream's model and uses it within its own context. Thus, the two options represent two different levels of autonomy.

| Aspect | Conformist | ACL |
| --- | --- | --- |
| Downstream model | Accepts and uses upstream's model | Keeps its own internal model |
| Role of translation | Little or no domain semantic translation | Explicit translation at the integration boundary |
| Dependency level | Higher on upstream naming, structure, and changes | Reduces semantic dependency; still depends on external technical contract |
| Initial cost | Typically lower | Higher due to designing and maintaining mappings |
| Ability to keep own language | Limited | Better |
| Suitable when | Upstream's model fits well enough and dependency cost is acceptable | Upstream's model differs, is unsuitable, or risks distorting downstream's domain |

For example, a shipping provider uses the status `IN_TRANSIT`. If the business also uses `IN_TRANSIT` and accepts its exact meaning, downstream can follow Conformist. If the business needs to distinguish "left warehouse", "in transit hub", and "out for delivery to recipient", yet the provider lumps them all into `IN_TRANSIT`, an ACL can translate the generic status into internal concepts based on supplementary data or local rules.

A technical adapter is not automatically an ACL. An adapter may merely convert HTTP responses into objects, reformat dates, or handle authentication while keeping upstream's meaning and model intact. When the translation layer begins protecting domain language by mapping upstream concepts to distinct internal concepts, the design moves toward an ACL.

## 4. Benefits of Conformist

### Fast Integration and Low Translation Overhead

Downstream does not need to design an alternative domain model, maintain large mapping tables, or resolve every terminology difference. The team can directly use schemas, enums, and rules published by upstream.

This is especially useful when integrating commodity services, domains that are not core competitive differentiators, or narrow-scope functions. For example, an internal application can accept the authentication model of a shared identity platform instead of building its own identity management domain.

### Reduced Risk of Misinterpretation from Unnecessary Translation

If upstream's model already fits downstream's business domain, adding a translation layer might only increase concept count and mapping bugs. Accepting a common model lets both sides communicate directly using identical terms.

### Leveraging Existing Capabilities and Processes

Downstream can rely on upstream's rules, reference data, and operations, provided that source's responsibilities and limits are clearly understood.

### Fewer Models to Maintain

When semantic differences are negligible, a commonly accepted model can simplify code, documentation, and testing. Teams gain time to focus on business areas that create distinct value.

## 5. Risks and Costs of Conformist

Initial benefits often come alongside long-term dependencies. Before choosing Conformist, teams need to clearly see the following risks.

### Upstream's Model Can Distort Downstream's Language

Upstream is designed for its own goals. A field or status that fits upstream may not accurately express downstream's business. If downstream uses that model verbatim, internal rules can become hard to understand or distorted.

For instance, a provider uses `CANCELLED` for both customer cancellation and carrier pickup refusal. The business needs to distinguish the two causes because refund policies differ. If downstream uses a single `CANCELLED` status without preserving the cause, the model loses vital information.

### Upstream Changes Can Ripple Across the System

If upstream enum names, fields, or statuses appear directly in domain models, internal APIs, databases, and tests, a small change from upstream can trigger a massive wave of modifications.

### Downstream Is Constrained by Upstream Decisions

Upstream may remove a field, change a rule, or deprecate a version. Downstream must adapt to upstream's deadlines and roadmap. This reduces autonomy and can impact the team's release plans.

### Dependent Model Can Spread Beyond Integration Boundaries

If vendor data types are used across every module, switching vendors or upgrading versions becomes hard. Business code ends up knowing too much about external schemas, errors, and technical conventions.

### Difficult to Replace Upstream

Once upstream's model becomes the internal language, switching to another provider can be costly. The team does not just swap endpoints—it must migrate data, statuses, reports, tests, and how operations staff understand the system.

### Data Quality and Availability Depend on Upstream

Downstream may have to tolerate missing data, latency, error codes, or unsuitable handling. Without defensive rules, upstream errors can break downstream workflows.

## 6. End-to-End Example: Business Adopting a Shipping Provider's Model

Suppose an online retail business uses an external shipping service. The provider manages parcel statuses and publishes an API:

| Upstream Status Code | Meaning Described by Provider |
| --- | --- |
| `CREATED` | Shipping request created |
| `PICKED_UP` | Carrier has picked up parcel |
| `IN_TRANSIT` | Parcel is moving within shipping network |
| `OUT_FOR_DELIVERY` | Parcel is being delivered to recipient |
| `DELIVERED` | Delivered successfully |
| `EXCEPTION` | Incident occurred requiring handling |

The business team determines these statuses fit delivery tracking adequately. The business does not need to manage a complex proprietary shipping workflow and cannot ask the provider to alter its schema. The team chooses Conformist and adopts these statuses in its tracking model.

Conceptual context map:

```mermaid
flowchart LR
    subgraph Carrier[Upstream: Shipping Provider]
        API[Tracking API / Tracking Events]
        Status[CREATED, PICKED_UP, IN_TRANSIT, OUT_FOR_DELIVERY, DELIVERED, EXCEPTION]
        API --> Status
    end
    subgraph Commerce[Downstream: Business Delivery Context]
        Shipment[Shipment Tracking]
        UI[Order status lookup]
        Shipment --> UI
    end
    Status -->|Accepts upstream model| Shipment
```

### Downstream Model and Source Code

Because downstream chose Conformist, its internal enum can use the same values and meanings as upstream:

```java
public enum CarrierTrackingStatus {
    CREATED,
    PICKED_UP,
    IN_TRANSIT,
    OUT_FOR_DELIVERY,
    DELIVERED,
    EXCEPTION
}

public record CarrierTrackingUpdate(
    String trackingNumber,
    CarrierTrackingStatus status,
    Instant occurredAt,
    String exceptionCode
) {}
```

The application can receive webhooks or call APIs and update status per the accepted model. Status names and meanings are used across code, tests, and operational docs. If the provider documents a specific definition for `EXCEPTION`, downstream must adhere to that definition and not assume it means "delivery failed" in every case.

Concise processing example:

```java
public final class ShipmentTracking {
    private CarrierTrackingStatus status;

    public void apply(CarrierTrackingUpdate update) {
        this.status = update.status();
    }

    public CarrierTrackingStatus status() {
        return status;
    }
}
```

This only illustrates using upstream's model. A real system also needs to verify which shipment a tracking number belongs to, authenticate webhooks, check event ordering, handle duplicate messages, record received and occurred timestamps, and decide how to handle unrecognized statuses.

### What Happens When the Provider Adds a Status?

Suppose upstream adds `RETURNING_TO_SENDER`. Downstream needs to:

1. Read the definition and applicability of the new status.
2. Identify which API or webhook version can emit that status.
3. Update enums, handlers, UI, tests, and operational guides.
4. Check whether older application versions might receive the new value.
5. Decide how to handle it if the status arrives before downstream is upgraded.

If the system directly deserializes a Java enum and encounters a nonexistent value, processing may fail. A boundary DTO with a string status field can be used, then validated and converted to the accepted internal type. This is a technical fault-tolerance measure; it is not yet an ACL if downstream still uses the provider's exact semantics.

Example:

```java
public record CarrierWebhookPayload(
    String trackingNumber,
    String status,
    String occurredAt
) {}

public CarrierTrackingStatus parseStatus(String rawStatus) {
    try {
        return CarrierTrackingStatus.valueOf(rawStatus);
    } catch (IllegalArgumentException ex) {
        throw new UnsupportedCarrierStatusException(rawStatus, ex);
    }
}
```

Throwing exceptions, storing unprocessed messages, and enum update workflows must be decided per operational requirements. Never automatically map unknown statuses to `DELIVERED` or a default success status.

## 7. Organizing Source Code to Control Dependencies

Choosing Conformist does not mean letting every technical detail of upstream leak everywhere in the system. Teams can accept upstream's domain model while still isolating dependencies on protocols, SDKs, and authentication.

A module structure might look like:

```text
shipping/
  application/
    UpdateShipmentTracking.java
  domain/
    ShipmentTracking.java
    CarrierTrackingStatus.java
  infrastructure/
    carrier/
      CarrierClient.java
      CarrierWebhookController.java
      CarrierPayload.java
```

In this example:

- `CarrierPayload` represents the structure received from the API or webhook.
- `CarrierClient` and the controller handle communication, authentication, retries, and technical format conversion.
- `CarrierTrackingStatus` directly accepts the provider's status language per the Conformist decision.
- The application service coordinates updating the shipment.

The infrastructure boundary limits dependencies on SDKs and protocols. However, because the domain still uses upstream's statuses, when upstream business meaning changes, downstream must still evaluate and adapt.

If the team later decides to switch to an ACL, they can introduce a distinct internal model, such as `DeliveryProgress`, and map the provider's `IN_TRANSIT` into one or more internal statuses. That is a strategic change in the relationship between two contexts, not merely moving a class.

## 8. Controlling Changes from Upstream

Conformist requires a disciplined change intake process because downstream does not control the source of changes.

### Monitoring Contracts and Versions

Teams must know which versions upstream publishes, support durations, deprecation policies, and compatibility rules. For APIs, track schemas, enums, error codes, auth rules, and rate limits. For events, track schemas, ordering, duplicate delivery possibility, and retention policies.

Do not rely solely on release notes. Use contract tests or schema validation to catch changes before reaching production. These tests should rely on official contracts or examples confirmed by upstream.

### Handling New Fields and Statuses

A new field may be optional, required, or appear only in a specific version. A new enum may represent an intermediate state or exception. Downstream needs clear rules for:

- Which values are accepted?
- Are unknown values stored, quarantined, or rejected?
- Can partial processing continue or must updates wait?
- Who receives alerts and who decides how to adapt?

Do not silently ignore unknown values if doing so can corrupt business state. Nor should the entire flow crash if messages can be safely quarantined for later processing.

### Controlling Breaking Changes

If upstream renames or deletes a field, downstream needs a migration plan. A common process:

1. Assess the change and identify affected code, data, reports, and consumers.
2. Update clients or DTOs to support the new version.
3. Test in parallel against the current version if upstream permits.
4. Deploy on schedule and monitor integration errors.
5. Retire the old version before upstream's announced deadline.

If upstream provides no compatibility window, prepare upgrade schedules, rollback plans, and handling for data generated during transition.

### Operational Observability

Track API error rates, webhook latency, counts of unrecognized statuses, quarantined messages, retry counts, and last sync timestamps. These metrics help detect when upstream's model shifts or upstream stops meeting the agreed contract.

## 9. When to Choose or Avoid Conformist

Conformist typically fits when:

- Upstream's model reflects downstream's business domain well enough.
- Downstream lacks ability to negotiate or change upstream.
- The integration domain is not a key source of competitive advantage.
- The cost of an ACL and maintaining two models outweighs the benefit of independence.
- Upstream has a relatively stable contract, good documentation, and trackable change schedules.
- Dependency scope can be bounded and changes handled at acceptable cost.

Consider an ACL or changing the relationship when:

- Upstream's model does not accurately express downstream's core concepts.
- Upstream statuses or rules collapse distinctions critical to internal business logic.
- Downstream needs to evolve quickly and independently in a strategically valuable domain.
- Upstream changes frequently or has poor contract quality.
- Replacing the vendor in the future is a likely requirement.
- Upstream naming and data types have spread into too many parts of the domain model.

Do not automatically erect an ACL for every integration. If upstream's model fits, a complex translation layer adds cost without protecting meaningful value. Conversely, if the model does not fit, accepting it just to save a few lines of mapping can result in far greater remediation costs later.

### Quick Decision Table

| Question | If Answer Is "Yes" | Suggestion |
| --- | --- | --- |
| Does upstream's model match downstream's business meaning? | Yes | Conformist may be reasonable. |
| Can downstream negotiate priorities with upstream? | Yes | Consider Customer-Supplier. |
| Do two teams jointly control a small model part? | Yes | Consider Shared Kernel. |
| Does upstream's model differ or distort the internal domain? | Yes | Consider ACL. |
| Do two business areas barely need integration? | Yes | Consider Separate Ways. |

## 10. Transitioning from Conformist to ACL When Greater Autonomy Is Needed

A Conformist relationship may fit early on yet become unsuitable as downstream's business grows. For instance, a business initially only displays carrier statuses. Later, it needs to analyze delivery failure causes, coordinate redelivery attempts, and apply custom refund policies. The carrier's status model may no longer suffice to express internal rules.

At that point, the team can gradually transition to an ACL:

1. Identify internal concepts that need distinct meanings from upstream.
2. Design downstream's domain model based on the business's own operations.
3. Build a translator at the integration boundary to map upstream statuses and data into the new model.
4. Update use cases and tests so the domain only uses the internal model.
5. Keep clients, DTOs, and protocol handling in infrastructure.
6. Monitor unmappable cases and refine rules with domain experts.

For example, upstream only has `EXCEPTION`, whereas downstream needs to distinguish `DELIVERY_ATTEMPT_FAILED`, `ADDRESS_UNREACHABLE`, and `PACKAGE_DAMAGED`. If upstream data provides sufficiently detailed reason codes, the ACL can map to internal statuses. If data is missing, do not fabricate classifications; retain an undetermined status or request supplementary info.

Switching to an ACL increases mapping and testing effort. In return, downstream protects its core language and rules, reducing impact when upstream changes representations.

## 11. Common Mistakes

- **Treating Conformist as the best integration approach in every case:** this choice only makes sense when alignment and dependency costs are acceptable.
- **Confusing Conformist with Customer-Supplier:** having an API does not mean downstream has a voice in upstream's plans and model.
- **Calling every adapter an ACL:** changing formats or making HTTP calls is not domain semantic translation.
- **Spreading upstream SDKs and DTOs across the entire domain:** pervasive protocol details make switching providers expensive.
- **Accepting new statuses without understanding their meaning:** the system may display or misprocess a business event.
- **Ignoring versions and deprecation deadlines:** downstream may be forced into rushed upgrades when upstream retires old contracts.
- **Mapping unknown values to success statuses:** uncomprehended data gets masked and produces wrong outcomes.
- **Using Conformist for a core domain despite an unsuitable upstream model:** the team trades long-term business control for lower initial integration costs.

## 12. Process for Evaluating a Conformist Relationship

Before deciding to adopt upstream's model, the team can follow these steps:

1. **Identify dependencies:** what data, APIs, events, or capabilities does upstream provide?
2. **Confirm influence:** can downstream negotiate or request changes?
3. **Evaluate semantic fit:** do upstream's terminology, statuses, and rules reflect downstream's needs?
4. **Assess domain importance:** is this a generic, supporting, or differentiating core capability?
5. **Estimate dependency cost:** if upstream changes, which modules, data, and workflows are affected?
6. **Choose organizational pattern:** Conformist, Customer-Supplier, ACL, Shared Kernel, or Separate Ways.
7. **Bound technical scope:** keep clients, DTOs, auth, and retries at appropriate boundaries.
8. **Establish controls:** contract tests, version monitoring, new-value handling, and upgrade processes.
9. **Review periodically:** when business needs or upstream change, reassess whether the current relationship still fits.

## Conclusion

Conformist is a context mapping choice where downstream accepts upstream's model and language because influence over the provider is limited or adaptation costs are lower than maintaining a separate model. This approach enables rapid integration and reduces translation effort, yet creates dependency on upstream's structures, rules, and change schedules. Teams must confirm adequate model fit, bound technical dependencies, test contracts, and track changes. When upstream's model starts distorting core business logic, downstream should consider transitioning to an ACL to protect its own language and model.