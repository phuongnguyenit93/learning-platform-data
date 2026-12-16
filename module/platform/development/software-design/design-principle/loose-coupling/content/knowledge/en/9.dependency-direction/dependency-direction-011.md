# Managing Architectural Exceptions with Clear Justification and Scope

**Chapter:** Dependency Direction  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Dependency direction rules help components preserve stable boundaries. For example, business logic can define policies and contracts; external integration layers implement those contracts. As a result, changes in frameworks, databases, or vendors rarely force the business domain to change along with them.

In practice, certain technical constraints or transitional phases can require a dependency that goes against an architectural rule. For instance, a framework may require a class to inherit a framework base type, a legacy module may not be migratable right away, or a composition root needs to know both external implementations and internal abstractions to wire components together.

An exception is acceptable when it has a concrete justification, a small scope, an accountable owner, and controls. Simply adding a broad exemption line to architectural checks allows special dependencies to spread across many modules and gradually become the default structure. This lesson presents how to distinguish intentional exceptions from arbitrary violations, document decisions, bound scope, and preserve the ability to remove or review exceptions over time.

## 1. Architectural Rules and Architectural Exceptions

An architectural rule describes which dependencies are permitted to exist in a system. For example:

- the business domain does not import web frameworks or ORMs;
- the Application module orchestrates use cases and depends on contracts it needs;
- Infrastructure implements repositories, gateways, and adapters for external systems;
- modules of one domain do not directly access internal tables of another domain;
- modules at the same layer do not form circular dependencies.

These rules protect independent changeability. When a business module directly imports a payment SDK, SDK changes can leak into business logic. When two modules have circular dependencies, testing, deployment, and changing their responsibilities become difficult.

An **architectural exception** is a specific dependency permitted even though it does not conform to the general rule. An exception does not mean abandoning the rule for an entire layer or package. It is a bounded decision with an explanation and monitoring mechanisms.

For example, if a persistence class must inherit an ORM base class, only that persistence module may be allowed to depend on the ORM. That does not mean every business entity is allowed to import the ORM. Another option is creating a separate persistence model and mapping it to the domain model so no exception is needed in the business domain.

## 2. Why Does a System Need Some Exceptions?

Exceptions usually arise from situations with practical constraints:

### 2.1. Framework or Platform Constraints

Frameworks may require a specific entry point, annotation, base class, or interface. For example, controller classes discovered by framework convention, migration classes inheriting a database tool API, or adapters implementing platform-invoked callbacks.

Typically, framework details should stay in adapters or the composition root. If a framework forces a class elsewhere to depend on it, confine the exception to that integration class and provide a model translation to internal contracts.

### 2.2. Legacy System Integration

A legacy system may lack stable APIs, or legacy data may only be accessible through a specialized library. During migration, a new module may need to call a compatibility adapter or read a legacy structure.

An exception in this case should be tied to a migration roadmap: which part depends on it, which step will replace it, and what conditions permit removing the exception. Without a review milestone, transitional workarounds can survive indefinitely.

### 2.3. Composition Root and Dependency Wiring Points

Application initialization needs to know concrete implementations to bind them to the abstractions use cases use. For example, `main` can instantiate `PostgresOrderRepository`, pass it to `OrderService`, and start an HTTP server.

This is an intentional dependency at the application boundary. The composition root is allowed to know classes across multiple layers because its job is assembling the system. Keep this privilege in a few startup points rather than letting every business module instantiate concrete adapters.

### 2.4. Shared Contracts with Clear Ownership

Some published data types or schemas are used across multiple modules, such as `Money`, identifiers, or an `OrderConfirmed` event. Depending on a stable contract can be reasonable if it does not pull in internal implementations.

If a shared package starts containing business logic from multiple domains, accessing databases, or importing frameworks, it can become a giant coupling point. Exceptions for shared contracts must restrict contents and ownership.

### 2.5. Incremental Architectural Migration

It is not always possible to change the entire dependency graph in a single release. A legacy module may temporarily call another module directly while the team builds a new facade or port.

In that scenario, the exception should name the specific module, behavior to replace, responsible owner, and completion criteria. Where possible, place an adapter or facade at the boundary to stop new dependencies from appearing in other callers.

## 3. Distinguishing Justified Exceptions from Arbitrary Violations

A dependency that goes against a rule is not automatically a valid exception. Evaluate it against these criteria:

| Criterion | Acceptable Exception | Sign of Arbitrary Violation |
|---|---|---|
| Justification | Specific technical constraint or migration goal | Purely for convenience, speed, or avoiding contract design |
| Scope | Defined package, adapter, class, or dependency edge | Exempting an entire layer or all modules |
| Ownership | Accountable team or individual | Nobody tracks it after adding |
| Impact | Clear understanding of what is constrained and resulting risks | No assessment of impact on tests, releases, and changes |
| Controls | Tests, reviews, or adapters limiting blast radius | Disabling rule checks or ignoring all errors |
| Lifecycle | Expiration date or review cycle | No condition for re-evaluation |

For example: `infrastructure.persistence` importing an ORM aligns with that package's responsibility. If `domain.orders` imports the ORM just for a convenient decorator, check whether the decorator is actually needed or can live on the persistence model. If the framework mandates the decorator on entities, record that exact class and justification, while assessing impact on running domain tests independently.

Even a good exception carries a cost. A decision accepting an exception must state what benefit or constraint is important enough to justify that cost.

## 4. Example: Framework Forces Persistence Models to Depend on an ORM

Suppose an application has a rule: the business domain does not depend on the ORM. `Order` is a domain model containing order confirmation rules:

```python
from dataclasses import dataclass


@dataclass
class Order:
    order_id: str
    status: str

    def confirm(self) -> None:
        if self.status != "draft":
            raise ValueError("only draft orders can be confirmed")
        self.status = "confirmed"
```

The ORM requires storage classes to inherit from `OrmModel` and declare metadata. We can create a separate persistence model:

```python
class OrderRecord(OrmModel):
    __tablename__ = "orders"

    order_id = Column(String, primary_key=True)
    status = Column(String, nullable=False)


class SqlOrderRepository:
    def get(self, order_id: str) -> Order | None:
        record = session.get(OrderRecord, order_id)
        if record is None:
            return None
        return Order(order_id=record.order_id, status=record.status)

    def save(self, order: Order) -> None:
        record = session.get(OrderRecord, order.order_id)
        if record is None:
            record = OrderRecord(order_id=order.order_id, status=order.status)
            session.add(record)
        else:
            record.status = order.status
```

In this organization, the ORM appears only in the persistence adapter. The domain model needs no exception.

If a specific framework forces domain entities to inherit an ORM base class and a separate persistence model cannot be used in the current context, the team can record an exception for that exact entity class. Scope should not expand into ORM import permission for the entire `domain` package. Tests must confirm business logic still runs without database initialization, and integration tests must confirm ORM mapping preserves data accurately.

This example illustrates a boundary decision; ORM and session classes must be replaced by the actual APIs of the framework in use.

## 5. Recording Exceptions as Reviewable Decisions

An exception needs enough information for future reviewers to understand why it exists. An ADR (*Architecture Decision Record*) or an entry in an architecture exception register can be used.

A record should include these fields:

| Field | What to Record |
|---|---|
| ID and rule | Exception identifier and relevant architectural rule |
| Specific dependency | Source module, target module, symbol, or import to allow |
| Reason | Technical constraint or migration goal making the exception necessary |
| Alternatives considered | Why an adapter, port, or alternative design did not fit yet |
| Scope | Permitted package, file, class, or dependency edge |
| Owner | Responsible team and point of contact |
| Risk | Impact on tests, substitutability, security, and releases |
| Controls | Tests, reviews, mappings, or access restrictions |
| Expiration / review date | Expiration date or review cycle |
| Closure condition | Work required to remove the exception |

Example record:

```yaml
id: ARCH-EX-014
rule: domain-must-not-depend-on-framework
dependency:
  from: domain.orders.OrderEntity
  to: framework.orm.BaseModel
reason: Framework migration requires this entity base class temporarily.
scope:
  allowed_symbol: domain.orders.OrderEntity
  forbidden_scope_expansion: domain.**
owner: team-orders
controls:
  - domain unit tests run without database initialization
  - ORM mapping integration test
review_date: 2027-03-31
removal_condition: Move ORM metadata to a separate persistence record.
```

This illustrates record structure, not a mandatory format for every repository. Fields should be expressed in language and processes the team can maintain. Avoid vague reasons like "technical limitation"; state specifically which limitation exists and why no alternative fits yet.

## 6. Limiting Exception Scope

Scope determines whether an exception preserves architecture or weakens rules. Allow only the exact dependency needed.

### 6.1. Limit by Dependency Edge

If a rule forbids `domain` from depending on `infrastructure`, do not exempt the entire `domain` package just because one entity needs an annotation. Specify the exact symbol or import path permitted.

For modules or packages, prefer specific allowlists. Do not create wildcards like `domain.* -> infrastructure.*` when the need is a single class or adapter.

### 6.2. Limit by Direction and Dependency Type

An exception permitting reading framework metadata should not implicitly permit calling databases, creating network clients, or using global service locators. Specify the allowed dependency type: data type, annotation, base class, API call, or runtime resource.

### 6.3. Do Not Let Exceptions Leak Through Public APIs

If a class is permitted to depend on a framework, avoid letting framework types appear in contracts used by other modules. Translate in an adapter into internal types or DTOs with stable semantics.

For example, instead of returning `OrmOrderRecord` to Billing, the repository returns `PaymentOrderData` containing only order ID, amount, currency, and defined payment status. Thus, the persistence exception does not spread to callers.

### 6.4. Separate Transitional Exceptions from Long-Term Rules

Temporary exceptions should have a review date or closure condition. Long-term exceptions mandated by a framework still need an owner and periodic checks, because framework versions or architecture can change.

Do not automatically renew an exception simply because its expiration date arrived. When due, the owner must confirm the reason still holds, update risks, and decide whether to remove, narrow, or continue under a new decision.

## 7. Enforcing Exceptions with Architecture Tests

Decision docs help humans understand why; architecture tests prevent new dependencies from appearing outside the approved scope.

Suppose the dependency graph has edges between modules. A general rule forbids all edges from `domain` to `infrastructure` or `framework`. One exception allows only the specific edge `domain.orders.OrderEntity -> framework.orm.BaseModel`.

The check can be expressed as:

```python
FORBIDDEN_PREFIXES = {
    "domain": {"infrastructure", "framework"},
}

APPROVED_EXCEPTION_EDGES = {
    ("domain.orders.OrderEntity", "framework.orm.BaseModel"),
}


def validate_dependencies(dependency_edges):
    violations = []
    for source, target in dependency_edges:
        forbidden = any(
            target == prefix or target.startswith(prefix + ".")
            for prefix in FORBIDDEN_PREFIXES.get(source.split(".")[0], set())
        )
        if forbidden and (source, target) not in APPROVED_EXCEPTION_EDGES:
            violations.append((source, target))
    return violations
```

This illustrates the idea of checking a dependency graph; `dependency_edges` must come from the project's import analyzer or build graph tool. A real implementation must also define module name normalization and check the exact exempted edge.

Architecture tests should confirm at least:

1. General rules remain enforced across all modules.
2. Only recorded dependency edges are exempted.
3. A new import in the same package referencing a different symbol is still flagged.
4. Expired exceptions or those missing owners are treated as invalid.
5. When a dependency is removed, its allowlist entry and exception record are also deleted.

If a tool only supports package-level exemptions, consider creating a small adapter package so the exempted scope remains narrow. Do not relax global rules just because the current tool cannot express a single edge.

## 8. Approval and Review Process

Exception management need not become heavy bureaucracy. A short, evidence-backed process usually consists of:

1. **State the violated rule.** Identify the default dependency direction and the required dependency edge.
2. **Describe the need.** Explain the technical constraint or migration goal and consequences of disallowing it.
3. **Compare alternatives.** Consider ports, adapters, facades, events, mappings, or changing instantiation location.
4. **Assess scope.** Identify the exact package, class, symbol, and dependency type allowed.
5. **Assign owner and controls.** Name the accountable person, architecture tests, and compensating tests.
6. **Set expiration or review date.** Transitional exceptions need closure conditions; long-term exceptions need review cycles.
7. **Track alongside changes.** When frameworks, modules, or dependency graphs change, revisit the justification and removal feasibility.
8. **Close the exception.** Delete the dependency, update tests, and remove the allowlist entry and record when no longer needed.

Exceptions affecting multiple modules, critical data, or security require architecture-level review appropriate for the organization. A local exception with small impact can be confirmed by the module owner and designated reviewer under a lighter process.

## 9. Common Mistakes

| Mistake | Consequence | Better Management |
|---|---|---|
| Disabling an entire rule over one violation | Unrelated new dependencies slip past checks | Keep the rule and permit only the specific dependency edge |
| Exempting an entire package or layer | Exceptions spread across many classes | Narrow to a specific symbol or adapter |
| Writing "for convenience" as the reason | No basis to evaluate costs and alternatives | Document concrete constraints and impacts |
| Having no owner | Nobody takes responsibility for revisiting it | Assign owning team and contact person |
| Temporary exceptions without expiration | Transitional workarounds become permanent | Set review dates and removal conditions |
| Recording an ADR without automated checks | New code expands violations unnoticed | Sync records with architecture tests / allowlists |
| Automated checks without explanation | Developers do not understand why the exception exists | Link tests, exception IDs, and ADRs |
| Leaving allowlists after removing the dependency | Rules remain needlessly relaxed | Delete exemptions in the same change that removes the dependency |

## 10. Checklist for an Architectural Exception

Before approving, confirm:

- Which dependency direction rule is being violated?
- What is the specific dependency from which module, class, or symbol to where?
- What is the verifiable technical reason or migration goal?
- Were ports, adapters, facades, or mappings considered?
- Can scope be narrowed to a single package or symbol?
- Do framework types or APIs leak to other callers?
- Who owns the exception and who reviews it?
- Are there architecture tests preventing expansion beyond scope?
- Does the exception have a review date or removal condition?
- When the exception ends, how will records and allowlists be cleaned up with the change?

If core questions about justification, scope, and ownership cannot be answered, do not add the exemption to checking tools yet. First clarify the necessary dependency and look for ways to isolate it.

## 11. Conclusion

Dependency direction rules protect boundaries between business policy and implementation details. Certain framework constraints, legacy systems, or transitions may require exceptions, yet exceptions are safe only with clear justification, narrow scope, ownership, and controls.

Record exceptions as reviewable architectural decisions, constrain them to specific dependencies, enforce permitted edges automatically, and set expiration or review conditions. When the reason no longer applies, remove both the dependency and the exemption. Managing exceptions this way keeps architectural rules meaningful while still allowing systems to meet real-world constraints.
