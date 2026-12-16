# Limiting Independent Extension Commitments When Both Dimensions Have Business Constraints

Bridge separates **Abstraction** from **Implementor** so two dimensions of variation can evolve independently across a stable contract. However, that does not mean every Abstraction can be paired with every ConcreteImplementor. In real systems, a pair can be invalid due to missing technical capabilities, business rule violations, wrong data regions, or unmet resource lifecycle requirements.

Therefore, understand Bridge's commitment accurately: the pattern reduces coupling between two dimensions and allows each side to extend; it does not automatically create compatibility for every combination. The design must explicitly specify supported pairs, check pairing conditions at the appropriate place, and reject invalid configurations early.

## 1. Independent dimensions do not mean every combination is valid

Suppose a document export system has two dimensions of variation:

- **Export type:** public edition and confidential edition.
- **Storage backend:** local storage and secure archive.

Bridge allows each export type to work through the `ExportBackend` interface, while each backend is responsible for storing the content. However, confidential editions must be encrypted at rest and comply with retention policies. A simple local backend might not meet those requirements.

The compatibility matrix might look like this:

| Export type | Local backend | Secure archive backend |
|---|---|---|
| Public document | Permitted | Permitted |
| Confidential document | Invalid: lacks encryption and retention control | Permitted if compliant with policy |

This is a subset of valid pairs, not the full Cartesian product of both hierarchies. When adding a new backend, identify which requirements it satisfies. When adding a new export type, declare its requirements and identify which backends can fulfill them.

If you force every backend to simulate every feature, the Implementor contract bloats and may contain methods meaningless to some implementations. If you ignore constraints and allow arbitrary pairings, errors can surface too late—for instance, after confidential data has already been transferred to an unsuitable storage location.

## 2. Classifying constraints between the two dimensions

Constraints do not come solely from whether a class implements an interface. Before deciding how to wire pairs, distinguish these groups of conditions:

| Constraint category | Question to answer | Example |
|---|---|---|
| Technical contract | Does the backend implement mandatory operations? | Can it write and read content? |
| Capabilities | Does the backend have features required by the abstraction type? | Encryption at rest, retention control, transaction support |
| Business and compliance | Is this pair permitted by policy? | Confidential documents may only be stored in approved regions |
| Data and format | Is the data compatible with backend limits? | Maximum size, encoding, file format |
| Lifecycle and resources | Does the backend match the usage duration and scope? | A renderer bound to a canvas, a session bound to a request |
| Operational | Does the backend meet deployment requirements? | Timeout, throughput, availability, or geographic location |

A pair can implement the right interface yet still violate business rules. Conversely, a backend may have full technical capability yet be disallowed for a specific tenant or region. Hence, Java type checking is only one part of compatibility checking.

## 3. Keeping the Implementor contract small and meaningful

The shared contract should contain core operations every valid ConcreteImplementor can perform. Do not add dozens of optional methods just to cover every backend-specific feature.

For instance, `ExportBackend` can provide an operation to store an artifact and describe the capabilities the backend supports:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

enum ExportCapability {
    WRITE,
    ENCRYPTION_AT_REST,
    RETENTION_CONTROL
}

enum DataClassification {
    PUBLIC,
    CONFIDENTIAL
}

final class ExportArtifact {
    private final String title;
    private final String content;
    private final DataClassification classification;

    ExportArtifact(String title, String content,
                   DataClassification classification) {
        this.title = Objects.requireNonNull(title, "title");
        this.content = Objects.requireNonNull(content, "content");
        this.classification = Objects.requireNonNull(
                classification, "classification");
    }

    String title() {
        return title;
    }

    String content() {
        return content;
    }

    DataClassification classification() {
        return classification;
    }
}

interface ExportBackend {
    Set<ExportCapability> capabilities();

    void store(ExportArtifact artifact);
}
```

`ExportBackend` knows nothing about `PublicExport` or `ConfidentialExport`. It only advertises capabilities and provides the store operation. `ExportArtifact` is application-neutral data, not a request or response tied to one storage vendor.

The capability list must reflect actual behavior. A backend declaring `ENCRYPTION_AT_REST` must actually encrypt data at rest; merely adding the capability name to the set provides no security guarantee. Contract tests and configuration tests must confirm the implementation fulfills what it advertises.

### When should a capability interface be used?

A `capabilities()` set works well when checking configuration or displaying backend capabilities. If a client needs to invoke a specific operation directly, such as opening a transaction or applying a retention lock, consider a dedicated capability interface such as `TransactionalBackend` or `RetentionControlledBackend`.

Do not turn capabilities into an endless list of flags without clear semantics. A capability should represent a testable commitment. If two backends declare the same capability yet implement it with different levels of assurance, clarify the contract or split into distinct capability levels.

## 4. Checking compatibility when creating the Abstraction

Required capabilities can be checked in the base abstraction's constructor. When a pair is invalid, object construction fails immediately at the wiring point, before the export operation is called.

```java
abstract class DocumentExport {
    private final ExportBackend backend;

    protected DocumentExport(
            ExportBackend backend,
            Set<ExportCapability> requiredCapabilities) {
        this.backend = Objects.requireNonNull(backend, "backend");

        Set<ExportCapability> missing =
                EnumSet.noneOf(ExportCapability.class);
        missing.addAll(requiredCapabilities);
        missing.removeAll(backend.capabilities());

        if (!missing.isEmpty()) {
            throw new IllegalArgumentException(
                    "Backend is missing required capabilities: " + missing);
        }
    }

    protected abstract ExportArtifact createArtifact(
            String title, String content);

    public final void export(String title, String content) {
        backend.store(createArtifact(title, content));
    }
}

final class PublicExport extends DocumentExport {
    PublicExport(ExportBackend backend) {
        super(backend, EnumSet.of(ExportCapability.WRITE));
    }

    @Override
    protected ExportArtifact createArtifact(String title, String content) {
        return new ExportArtifact(
                title, content, DataClassification.PUBLIC);
    }
}

final class ConfidentialExport extends DocumentExport {
    ConfidentialExport(ExportBackend backend) {
        super(backend, EnumSet.of(
                ExportCapability.WRITE,
                ExportCapability.ENCRYPTION_AT_REST,
                ExportCapability.RETENTION_CONTROL));
    }

    @Override
    protected ExportArtifact createArtifact(String title, String content) {
        return new ExportArtifact(
                title, content, DataClassification.CONFIDENTIAL);
    }
}
```

`PublicExport` requires only write capability. `ConfidentialExport` additionally requires encryption at rest and retention control. The Abstraction checks only through the `ExportBackend` interface; it does not need to know any concrete class name or type.

Constructor validation has the advantage that it is impossible to accidentally construct a confidential export object with a backend lacking capabilities through these public constructors. However, if rules depend on tenant, region, contract type, or specific content, a static capability set may not be enough. In that case, add a contextual policy at the orchestration layer.

## 5. Two ConcreteImplementors and valid wiring

For example, suppose there is a local storage backend supporting only basic writes and a secure archive backend supporting all three capabilities:

```java
final class LocalFileBackend implements ExportBackend {
    @Override
    public Set<ExportCapability> capabilities() {
        return Collections.unmodifiableSet(
                EnumSet.of(ExportCapability.WRITE));
    }

    @Override
    public void store(ExportArtifact artifact) {
        System.out.println("Stored locally: " + artifact.title());
    }
}

final class SecureArchiveBackend implements ExportBackend {
    @Override
    public Set<ExportCapability> capabilities() {
        return Collections.unmodifiableSet(EnumSet.of(
                ExportCapability.WRITE,
                ExportCapability.ENCRYPTION_AT_REST,
                ExportCapability.RETENTION_CONTROL));
    }

    @Override
    public void store(ExportArtifact artifact) {
        System.out.println("Stored in secure archive: " + artifact.title());
        // Real implementation must encrypt and apply retention policy.
    }
}
```

Wiring the supported pairs:

```java
ExportBackend local = new LocalFileBackend();
ExportBackend secureArchive = new SecureArchiveBackend();

DocumentExport publicLocal = new PublicExport(local);
DocumentExport publicArchive = new PublicExport(secureArchive);
DocumentExport confidentialArchive =
        new ConfidentialExport(secureArchive);

publicLocal.export("Notice", "Public content");
publicArchive.export("Notice", "Public archive copy");
confidentialArchive.export("Record", "Confidential content");
```

If you construct `new ConfidentialExport(local)`, the constructor throws `IllegalArgumentException` because the backend does not advertise the two required capabilities. The invalid pair is blocked when building the object graph, rather than waiting until data is saved.

## 6. Placing complex business rules in a policy or factory

Capabilities describe relatively stable backend abilities. Conditions such as permitted data regions, tenant permissions, capacity quotas, or license status often depend on context and can change per request. Do not cram all of them into `ExportBackend.capabilities()` or add `instanceof` branches into the Abstraction.

You can separate a compatibility policy in the orchestration layer:

```java
interface ExportCompatibilityPolicy {
    void validate(
            DataClassification classification,
            ExportBackend backend,
            String tenantRegion);
}

final class ExportComposition {
    private final ExportCompatibilityPolicy compatibilityPolicy;

    ExportComposition(ExportCompatibilityPolicy compatibilityPolicy) {
        this.compatibilityPolicy = Objects.requireNonNull(
                compatibilityPolicy, "compatibilityPolicy");
    }

    DocumentExport createConfidentialExport(
            ExportBackend backend, String tenantRegion) {
        compatibilityPolicy.validate(
                DataClassification.CONFIDENTIAL, backend, tenantRegion);
        return new ConfidentialExport(backend);
    }
}
```

The policy can check whether the backend has sufficient capabilities, whether the tenant is permitted to use that storage region, and whether the current configuration complies with the contract. `ExportComposition` invokes the policy before creating the abstraction. In a real system, the policy can accept a strongly typed context object instead of a raw `tenantRegion` string.

Place each rule where sufficient information exists to decide:

- Stable technical capabilities belong in the Implementor's contract or metadata.
- Context-dependent business rules belong in an application policy or domain service.
- Selecting implementations and building the object graph belong in the factory or composition root.
- Executing the storage operation belongs in the ConcreteImplementor.

If a compatibility rule is repeated across many callers, centralize it into a policy or factory. If there is only one simple, fixed rule, constructor validation may suffice; do not add extra abstraction layers just to move a few lines of validation.

## 7. Extending one dimension while keeping the compatibility matrix clear

When adding a new backend, first identify the capabilities it actually provides. For example, `EncryptedCloudBackend` may support `WRITE` and `ENCRYPTION_AT_REST`, while not yet supporting `RETENTION_CONTROL`. That backend works with `PublicExport`, yet is not eligible for `ConfidentialExport` under the current contract.

When adding a new export type, identify its requirements before selecting a backend. For example, `LegalHoldExport` may require `WRITE`, `ENCRYPTION_AT_REST`, and `RETENTION_CONTROL`, plus a policy confirming the record retention duration is not shorter than the legal period. There is no need to create a class `EncryptedCloudLegalHoldExport`; simply add the new abstraction and validate pairing conditions.

| Change | What to do | What not to assume |
|---|---|---|
| Add ConcreteImplementor | Implement the shared contract, declare capabilities, and test commitments | New backend is automatically compatible with every abstraction |
| Add RefinedAbstraction | Declare capability requirements and business rules | Every existing implementation satisfies them |
| Add capability | Define semantics, update implementations, and add contract tests | Adding an enum value alone provides the behavior |
| Change compatibility rules | Update policy and test permitted matrix | Old configurations always remain valid |

Independence here means each dimension can evolve without multiplying classes from the other dimension. When adding a variant, the system still must verify which pairs that variant may participate in.

## 8. Avoiding fragile compatibility checks

| Approach | Problem | Solution |
|---|---|---|
| `if (backend instanceof SecureArchiveBackend)` | Policy depends on class names and is hard to extend | Check capabilities or policy through contracts |
| Having every backend implement unsupported methods and throw `UnsupportedOperationException` | Contract promises too much and is not truly substitutable | Slim down the interface or extract capability interfaces |
| Checking only that the interface is implemented | Misses business and configuration limits | Check capabilities together with contextual policy |
| Scattering `if/else` matrices across callers | Different call sites may make inconsistent decisions | Centralize validation in a factory or compatibility policy |
| Ignoring configuration errors and checking only when the operation runs | Failure surfaces late, possibly after data has been processed | Fail fast on initialization or before side-effecting operations |
| Treating advertised capabilities as proof of security | Metadata may be wrong or the implementation buggy | Test and enforce safeguards directly inside the backend |

Do not turn the compatibility table into a concrete-class list that must be edited whenever a new backend arrives. Describe conditions using meaningful capabilities and rules. If a relationship is genuinely special-case, place it in a clearly named, testable dedicated policy.

## 9. Testing the compatibility matrix

Testing must cover both valid pairs and rejected pairs. Checking only that each backend can store data is insufficient; you must verify that an abstraction type cannot be paired with a backend lacking capabilities.

A test suite should verify:

1. `PublicExport` can be used with `LocalFileBackend`.
2. `PublicExport` can be used with `SecureArchiveBackend`.
3. `ConfidentialExport` can be used with `SecureArchiveBackend`.
4. `ConfidentialExport` rejects `LocalFileBackend` immediately at initialization.
5. Each backend actually fulfills the capabilities it advertises.
6. The policy rejects unauthorized regions or tenants, even when the backend has full technical capabilities.

Example of testing an invalid pair with JUnit:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class ExportCompatibilityTest {
    @Test
    void confidentialExportRejectsLocalBackend() {
        ExportBackend local = new LocalFileBackend();

        assertThrows(IllegalArgumentException.class,
                () -> new ConfidentialExport(local));
    }
}
```

In the contract test for `SecureArchiveBackend`, verify that confidential content is truly encrypted and retention policy is applied. A test checking only that `capabilities()` returns the corresponding enum does not prove security behavior works.

When the matrix grows large, express supported pairs in structured test data or table-driven policy tests. Whenever adding a new abstraction type or backend, update the list of valid pairs and the cases that must be rejected.

## 10. Process for designing the compatibility matrix

1. **Enumerate the two dimensions of variation.** Identify what varies in high-level behavior and what varies in underlying execution.
2. **Record valid pairs.** Do not assume every combination is supported; document reasons for forbidden pairs.
3. **Separate capabilities from business rules.** Capabilities describe what a backend can do; policies describe what the application is allowed to do in a given context.
4. **Keep the shared contract just sufficient.** Include only operations every implementation must provide in Implementor.
5. **Choose where to validate.** Use constructors for simple object invariants; use factories or policies for rules needing broader context.
6. **Reject early.** Validate before executing side-effecting operations or transferring data to the backend.
7. **Test both sides of the matrix.** Confirm valid pairs work and invalid pairs are blocked with meaningful errors.
8. **Review when extending.** Each new backend declares capabilities; each new abstraction declares requirements; policy decides permitted combinations.

## 11. Review checklist

- [ ] The design does not assume every Abstraction can pair with every ConcreteImplementor.
- [ ] Supported and rejected pairs are clearly documented.
- [ ] Implementor keeps the core contract small and stable.
- [ ] Capabilities represent concrete, testable commitments.
- [ ] Business rules depending on tenant, region, or context are validated by an appropriate policy.
- [ ] `instanceof` or concrete class names are not used to scatter compatibility logic.
- [ ] Invalid pairs are rejected before performing side effects.
- [ ] Contract tests confirm backends fulfill their advertised capabilities.
- [ ] Whenever a dimension of variation is added, the compatibility matrix and tests are updated.

Bridge lets two dimensions of variation evolve independently at the structural and contract levels. Business constraints still govern which pairs may be combined. When capabilities, policies, and wiring points are modeled explicitly, the system can extend without duplicating classes per combination and without accepting rule-breaking pairings.
