# Facade for Providing a Simple and Stable Entry Point

**Chapter:** Supporting Design Patterns  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

A subsystem often consists of multiple collaborating components: repositories, authorization checkers, data converters, integration services, and orchestration rules. If every caller must know each component, call order, and error-handling details, the subsystem's internal structure spreads throughout the application. When the subsystem changes, many callers may need to change as well.

A Facade provides a unified, easy-to-use entry point to a subsystem. Callers invoke a few operations expressed at the level of their intent; the facade coordinates internal components and hides steps unnecessary for the caller. Consequently, the subsystem can change its internal organization while keeping its public contract stable.

Facade supports loose coupling by limiting the knowledge a caller needs. However, simply adding a facade class is not enough to create a good boundary. A facade must have a clear scope of responsibility, a contract that accurately expresses caller needs, and must not leak unnecessary internal data types or errors.

## 1. What Is a Facade?

A Facade is an object or module that provides a simpler interface to a complex group of components or subsystem. It serves as a convenient entry point for common operations and can coordinate multiple internal calls into a single operation meaningful to the caller.

Suppose a document export subsystem has these components:

- `DocumentRepository` loads content and metadata;
- `AccessPolicy` checks export permissions;
- `ConverterRegistry` selects a converter by format;
- `ExportStorage` saves the generated file;
- `AuditLog` records the activity.

If every caller had to invoke these five components directly, the caller would need to know the sequence, data types, error conditions, and resource cleanup responsibilities. A `DocumentExportFacade` can provide a high-level operation such as `export_document(document_id, actor_id, format)` and manage the internal steps.

A facade does not necessarily replace subsystem components. It provides a more stable surface for callers that do not need direct access to every detail.

## 2. How Does a Facade Reduce Coupling?

### 2.1. Reduce the Details Callers Must Know

Without a facade, a caller might need to know how to:

1. Load document and metadata from the repository.
2. Check the requester's permissions.
3. Select the converter matching the target format.
4. Convert the content to the new format.
5. Save the result and write an audit log.
6. Translate errors from multiple components into outcomes the caller can handle.

With a facade, the caller only needs to know the export operation, its inputs, and its published result. The remaining steps belong to the subsystem.

### 2.2. Isolate Implementation Changes

Suppose the subsystem switches from one PDF library to another, changes how files are stored, or splits a repository across multiple data sources. If the facade keeps the same contract and semantics, callers still invoke the same operation.

This does not mean every change becomes completely invisible. If a change alters the output format, access permissions, completion timing, or error types callers are allowed to rely on, that may be a contract change that needs to be managed. A facade only isolates internal details; it does not eliminate the need for API compatibility.

### 2.3. Centralize Orchestration at the Right Boundary

The facade can handle calling components in sequence, building shared context, converting results, and standardizing errors. When the workflow is adjusted, the team has a single place to update.

If orchestration logic contains important business rules, place those rules in an appropriate application service or domain service. A facade should be the entry point to a subsystem; it should not become the container for every rule in the entire system.

## 3. Example: Exporting Documents Through a Facade

### 3.1. When a Caller Depends Directly on Multiple Components

Suppose a caller performs the entire workflow itself:

```python
def download_document(document_id, actor_id, target_format, services):
    metadata = services.repository.get_metadata(document_id)
    if metadata is None:
        raise DocumentNotFound(document_id)

    if not services.access_policy.can_export(actor_id, metadata):
        raise ExportForbidden(document_id)

    converter = services.converters.for_format(target_format)
    if converter is None:
        raise UnsupportedExportFormat(target_format)

    content = services.repository.get_content(document_id)
    content = converter.convert(content)
    artifact = services.storage.save(
        document_id=document_id,
        format=target_format,
        content=content,
    )
    services.audit_log.record_export(actor_id, document_id, target_format)
    return artifact
```

This code exposes many subsystem details. The caller must know every service name, document structure, how converters are chosen, and how artifacts are saved. If a step is added or changed, every caller implementing a similar flow risks having to change.

### 3.2. Defining the Facade's Public Contract

The facade should return a result type expressing what the caller needs:

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ExportReceipt:
    artifact_id: str
    download_url: str
    media_type: str


class DocumentExportPort(Protocol):
    def export_document(
        self,
        document_id: str,
        actor_id: str,
        target_format: str,
    ) -> ExportReceipt:
        """Export a document if the user has permission and the format is supported."""
        ...
```

The public contract defines the operation, inputs, and result. Errors meaningful to callers must also be defined, such as `DocumentNotFound`, `ExportForbidden`, `UnsupportedExportFormat`, and `ExportTemporarilyUnavailable`. Callers should not have to catch exceptions specific to the conversion library or storage.

### 3.3. Implementing the Facade by Coordinating the Subsystem

```python
class DocumentExportFacade:
    def __init__(
        self,
        repository,
        access_policy,
        converters,
        storage,
        audit_log,
    ):
        self._repository = repository
        self._access_policy = access_policy
        self._converters = converters
        self._storage = storage
        self._audit_log = audit_log

    def export_document(self, document_id, actor_id, target_format):
        metadata = self._repository.get_metadata(document_id)
        if metadata is None:
            raise DocumentNotFound(document_id)

        if not self._access_policy.can_export(actor_id, metadata):
            raise ExportForbidden(document_id)

        converter = self._converters.for_format(target_format)
        if converter is None:
            raise UnsupportedExportFormat(target_format)

        try:
            content = self._repository.get_content(document_id)
            content = converter.convert(content)
            artifact = self._storage.save(
                document_id=document_id,
                format=target_format,
                content=content,
            )
        except (ConverterUnavailable, StorageUnavailable) as exc:
            raise ExportTemporarilyUnavailable() from exc

        self._audit_log.record_export(actor_id, document_id, target_format)
        return ExportReceipt(
            artifact_id=artifact.id,
            download_url=artifact.download_url,
            media_type=artifact.media_type,
        )
```

The caller only invokes the facade:

```python
receipt = document_export.export_document(
    document_id="DOC-1042",
    actor_id="USER-18",
    target_format="pdf",
)
```

The caller does not need to know which converter was selected, which storage technology is used, or where audit records are written. The facade centralizes the sequence and translates certain infrastructure errors into errors meaningful to the contract's consumer.

In this example, `actor_id` must come from the application's trusted authentication context or be verified at the inbound adapter; an arbitrary user identifier sent by a client should not be trusted. The facade also loads the document content only after checking permissions against metadata.

This is a simplified example. A real system needs to define the audit policy when an export fails, at what point permissions are checked, whether URLs expire, and how temporary files are cleaned up if conversion or storage fails. If saving the artifact succeeds but audit logging fails, the contract must specify how to handle that partial state; independent systems should not be assumed to participate automatically in the same transaction.

## 4. A Facade Needs a Stable Contract

A facade reduces what callers know about a subsystem, but the facade's public surface becomes the new contract. Keeping that contract stable requires intentional design.

### 4.1. Expose Operations Based on Caller Intent

Operation names should express the outcome the caller wants to achieve, such as `export_document()` or `generate_monthly_statement()`. Avoid exposing a series of methods mirroring every internal step like `load_converter()`, `prepare_storage()`, or `initialize_audit_writer()` if callers do not need to control those steps.

A good facade lets callers express intent in a single call. If callers still have to call five methods in a specific order, the facade has not truly simplified the workflow.

### 4.2. Keep Public Data Types Independent of the Subsystem

Do not directly return ORM entities, SDK responses, or internal converter objects if callers do not need them. Create small DTOs or value objects with stable meaning.

For example, `ExportReceipt` only exposes the artifact ID, download URL, and media type. If callers receive a `StorageObject` from a specific cloud library, switching storage providers could force callers to change.

### 4.3. Specify Errors and Statuses

A facade should expose errors that callers can meaningfully handle. For example:

| Public Error | Meaning | Action the Caller Can Take |
|---|---|---|
| `DocumentNotFound` | The requested document does not exist | Report that the document was not found |
| `ExportForbidden` | The requester lacks export permission | Reject the operation or request appropriate permissions |
| `UnsupportedExportFormat` | The format is not supported | Display supported formats |
| `ExportTemporarilyUnavailable` | A dependency is temporarily unavailable | Retry according to an appropriate policy and limit |

Do not catch every exception and return a generic result like `False`. That loses information callers need to make decisions. Conversely, do not let all internal exceptions leak through the facade, as callers will become coupled to specific technologies.

### 4.4. Keep Commitments on Timing and Side Effects

If the facade returns `ExportReceipt`, callers need to know whether the artifact has been durably stored or only queued. If the operation is asynchronous, the contract can return an `ExportJobId` and provide a status-lookup operation.

Similarly, clarify whether repeated calls create multiple artifacts, whether audit events can be recorded multiple times, and whether URLs expire. These commitments are part of a stable contract even as internal implementation changes.

## 5. Facade and Related Design Patterns

Facade is often used alongside other patterns, though their roles differ.

| Pattern | Primary Goal | Difference from Facade |
|---|---|---|
| Adapter | Convert one interface or model into another | Adapter focuses on compatibility; facade focuses on a simple entry point to a subsystem |
| Proxy | Control access to an object, such as lazy loading, caching, or remote access | Proxy usually keeps a contract close to the represented object; facade can combine multiple operations |
| Decorator | Add behavior to an object without changing its main interface | Decorator wraps one object to add a responsibility; facade groups multiple components into one convenient API |
| Dependency Injection | Provide dependencies from the outside | DI decides how implementations are wired; facade defines the surface for using a subsystem |
| Application Service | Orchestrate a use case or business workflow | May be implemented inside a facade; application services focus on application rules and flow |

For example, a `PaymentProviderAdapter` translates an internal `PaymentRequest` into a provider request. A `PaymentOperationsFacade` may expose higher-level operations such as creating payments, checking status, and issuing refunds across multiple components. The composition root uses DI to wire the facade with concrete adapters.

There is no need to use all these patterns at once. Choose a pattern based on the problem being solved: interface compatibility, access control, behavior extension, providing dependencies, or simplifying usage.

## 6. A Facade Is Not a Dumping Ground for Every Responsibility

A common risk is that a facade grows into a *God Object*: a class that knows every subsystem, holds every rule, and serves every caller. When that happens, the facade becomes a central dependency point, and changes in one feature can affect unrelated features.

### 6.1. Scope by Subsystem or Capability

If a system has independent capabilities such as document management, payments, and notifications, you can create separate facades for each subsystem or related group of operations. Do not create a massive `ApplicationFacade` just because it is convenient to inject everywhere.

### 6.2. Keep Business Rules Where They Belong

A facade may coordinate steps, but invariants such as refund eligibility, tax calculation, or order state transitions should belong to the appropriate domain model or application service.

For instance, `RefundFacade.refund()` might call `OrderRepository`, `RefundPolicy`, and `PaymentGateway`. The rule determining whether an order qualifies for a refund should live in `RefundPolicy` or the use case, not hidden inside long `if` chains of a shared multi-feature facade.

### 6.3. Do Not Create a Facade Just to Rename a Call

If a facade only accepts parameters and forwards them verbatim to a single service—hiding no details, creating no useful contract, and centralizing no orchestration—it may simply add an extra hop.

Before adding a facade, identify which details callers currently have to know and which details the facade will eliminate or stabilize. If there is no concrete answer, a new class may not be needed yet.

## 7. Testing a Facade Through Its Public Contract

A facade is the boundary callers use, so tests should verify behavior through its public API rather than inspecting its internal structure.

### 7.1. Unit Tests with Fake Dependencies

You can pass fake repositories, policies, converters, storage, and audit logs to verify key scenarios:

```python
def test_export_document_returns_receipt(
    document_export_facade,
    sample_document,
):
    receipt = document_export_facade.export_document(
        document_id=sample_document.id,
        actor_id="USER-18",
        target_format="pdf",
    )

    assert receipt.artifact_id == "ART-1"
    assert receipt.media_type == "application/pdf"


def test_export_rejects_unauthorized_actor(
    document_export_facade_with_denied_policy,
):
    with pytest.raises(ExportForbidden):
        document_export_facade_with_denied_policy.export_document(
            document_id="DOC-1042",
            actor_id="USER-18",
            target_format="pdf",
        )
```

Tests should also cover document not found, unauthorized actor, unsupported format, converter errors, and storage temporarily unavailable. For each case, verify the appropriate side effects: for instance, storage is not called when access is denied.

### 7.2. Verify Required Ordering and Side Effects

If the contract requires checking permissions before reading sensitive content, tests should verify that order. If an audit entry must be recorded for every successful export, tests should confirm the audit occurred. There is no need to assert every internal helper call; verify only the ordering and side effects guaranteed by the contract.

### 7.3. Integration Tests for Adapters and Subsystems

Unit tests with fakes do not prove that the real converter produces valid files or that real storage persists artifacts. Keep selective integration tests to verify critical adapters and how they are wired in the composition root.

If replacing an internal implementation leaves caller tests passing, that is useful evidence that the facade is hiding details. If tests fail because callers relied on internal types or unpublished state, revisit the boundary.

## 8. Keeping a Facade Stable as the Subsystem Evolves

A facade only delivers long-term value if its contract is managed like an API.

### 8.1. Add Capabilities Without Breaking Existing Callers

When adding a new export format, support can be added inside the registry while keeping `export_document()` unchanged. If a new option is needed, consider compatible defaults and clearly specify its impact.

Avoid silently changing parameter meanings, units, errors, or completion timing. If a breaking change is unavoidable, create a new contract version or a clearly communicated transition period.

### 8.2. Do Not Leak Internal Details into the Contract for Convenience

A caller requesting `ExportReceipt` should not receive the full converter or storage object just to read one field. If callers start using internal attributes, those attributes become implicit dependencies and make changing implementations harder.

### 8.3. Track Consumers and API Usage

Before removing an old facade operation, identify which consumers still use it, announce deprecation timelines, and provide a migration path. For internal APIs, codebase searches and contract tests can help; for public APIs, appropriate versioning and deprecation processes are needed.

## 9. When Should You Use or Avoid a Facade?

| Situation | Assessment |
|---|---|
| Callers must invoke multiple subsystems in the same common workflow | A facade can group the sequence into a stable operation |
| Multiple callers duplicate the same component-wiring logic | A facade eliminates duplicated orchestration logic |
| The subsystem is complex, while callers need only a small set of capabilities | A facade creates a simple surface tailored to caller needs |
| Subsystem details change frequently while the usage contract can stay stable | A facade helps isolate internal changes |
| Callers need fine-grained control or specialized operations | Specialized APIs can be provided alongside instead of forcing every case through a general facade |
| There is only one simple call to a stable service | A facade may not bring enough benefit |
| A facade would have to know too many modules and hold unrelated rules | Split by capability or move rules to the right domain/application services |

A facade should not block callers that genuinely need advanced capabilities. You can provide a simple entry point for common use cases while keeping specialized APIs where clearly justified.

## 10. Process for Designing a Facade

When a subsystem has multiple components and callers depend on internal details, follow these steps:

1. **Identify callers and usage intent.** List the common flows callers need to complete.
2. **Find exposed details.** Record internal services, call orders, data types, errors, and configuration callers currently have to know.
3. **Choose facade scope.** Identify a subsystem or capability with a cohesive responsibility.
4. **Design the public contract.** Name operations by intent, choose minimal inputs/outputs, and specify errors, side effects, and completion timing.
5. **Delegate to owning components.** The facade orchestrates; domain and application services hold business rules; adapters handle technology details.
6. **Wire dependencies at the composition root.** Use DI to supply appropriate internal components.
7. **Test through the facade API.** Cover success, errors, critical ordering, and contractually guaranteed side effects.
8. **Manage compatibility as it evolves.** Check consumers before changing or removing public operations.

During review, ask: what details does the facade let callers forget, who owns this contract, and would a specific internal change still force callers to change? Answers should tie to behavior and usage examples, not just the number of classes created.

## 11. Conclusion

A Facade provides a simple entry point to a subsystem with many collaborating components. It reduces coupling by centralizing orchestration, limiting exposed data types and errors, and hiding implementation details callers do not need to know.

To keep a facade stable, design the contract around caller intent, limit its scope of responsibility, keep business rules where they belong, and test through the public API. DI can be used to wire internal dependencies; adapters can translate technologies at the edge. When roles are clearly separated, a subsystem can reorganize internally while callers continue using a familiar and meaningful entry point.
