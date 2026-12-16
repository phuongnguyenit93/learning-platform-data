# Bridge and Facade: Distinguishing a Simplified API from a Two-Dimensional Variation Structure

Bridge and Facade can both use composition, hold references to other objects, and delegate calls. However, the two patterns solve different problems. **Bridge** separates an abstraction from its implementation so that two dimensions of variation can evolve independently. **Facade** provides a simplified entry point to a subsystem with many components or complex workflows.

Therefore, having a class hold an object and call its methods is not enough to conclude that a design is Bridge. Identify the intent: does the system need to decouple two axes of change, simplify how clients use a subsystem, or both? A Facade can sit in front of a subsystem organized with Bridge, but Facade itself does not create two hierarchies of variation.

## 1. Two Different Design Problems

Bridge arises when there are two independent dimensions of change. For example, a reporting system has multiple report types and multiple storage destinations:

- Abstraction side: sales reports, audit reports, and other report types.
- Implementation side: local storage, cloud storage, or a new backend.

If each pair is represented by a separate class, the number of classes can grow as the product of the two dimensions. Bridge maintains a `ReportStore` contract and lets `Report<T>` use that contract via composition. Concrete report types extend `Report<T>`, while storage backends implement `ReportStore`.

Facade arises when a client must coordinate multiple components or know too many steps to complete a task. For example, to publish a monthly report, a client might have to load data, build the report, choose a storage location, write logs, and send a notification. `ReportingFacade` combines that workflow into a high-level operation such as `publishMonthlySales()`.

| Question | Bridge | Facade |
|---|---|---|
| Primary problem | Two dimensions of variation are tightly coupled | Client has to understand or call too many subsystem components |
| Goal | Allow abstraction and implementation to vary independently | Provide a high-level, easy-to-use API for a group of capabilities |
| Core relationship | Abstraction holds Implementor | Facade coordinates or delegates to subsystem components |
| What is decoupled or hidden | Two variation hierarchies | Coordination details and internal structure of the subsystem |
| When adding a variant | Add an abstraction or implementor without duplicating every combination | Facade may not need changes if the high-level API remains appropriate |
| Are two dimensions of variation required? | Yes, that is the central intent | No |

## 2. Identifying Bridge Through Two Axes of Change

In the reporting example, the implementation contract can be very small:

```java
interface ReportStore {
    void save(String fileName, String content);
}
```

The abstraction holds this contract:

```java
import java.util.Objects;

abstract class Report<T> {
    private final ReportStore store;

    protected Report(ReportStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    protected abstract String fileName(T data);

    protected abstract String render(T data);

    public final void publish(T data) {
        Objects.requireNonNull(data, "data");
        store.save(fileName(data), render(data));
    }
}
```

Report types are RefinedAbstractions. For instance, `SalesReport` formats sales data, while `AuditReport` formats an audit event. Backends such as `LocalReportStore` and `CloudReportStore` are ConcreteImplementors. A `SalesReport` can work with either a local or cloud backend without needing a `LocalSalesReport` or `CloudSalesReport` class.

```mermaid
classDiagram
    class Report~T~ {
        -ReportStore store
        +publish(data)
        #fileName(data) String
        #render(data) String
    }
    class SalesReport
    class AuditReport
    class ReportStore {
        <<interface>>
        +save(fileName, content)
    }
    class LocalReportStore
    class CloudReportStore

    Report <|-- SalesReport
    Report <|-- AuditReport
    Report --> ReportStore : composition
    ReportStore <|.. LocalReportStore
    ReportStore <|.. CloudReportStore
```

The deciding factor here is not that `Report` has an interface field. The deciding factor is that the design has two separate dimensions of variation: report type and storage destination. Each dimension can be extended without creating a class for every combination.

## 3. Identifying Facade Through a High-Level API

Suppose that to publish a monthly report, a client needs to coordinate several components:

1. Retrieve monthly figures from a data source.
2. Ask the abstraction to generate and save the report.
3. Send a notification to the recipient after saving succeeds.

If every client has to perform these steps itself, the sequence can be duplicated and the client must know too much about the subsystem. Facade provides a single high-level operation, such as `publishMonthlySales(month, recipient)`, and orchestrates the internal components.

```mermaid
flowchart TD
    Client --> Facade[ReportingFacade]
    Facade --> Source[SalesDataSource]
    Facade --> Bridge[Report abstraction]
    Bridge --> Store[ReportStore Implementor]
    Facade --> Notify[NotificationService]
    Store -. implemented by .-> Local[LocalReportStore]
    Store -. implemented by .-> Cloud[CloudReportStore]
```

`ReportingFacade` does not need to perform storage itself, nor does it need to know the details of `LocalReportStore` or `CloudReportStore`. It uses the `Report<SalesSummary>` abstraction, which is already configured with an appropriate `ReportStore`. Facade simplifies the workflow for the client; Bridge internally continues to decouple report types from storage backends.

## 4. Java Example Combining Bridge and Facade

The following example uses a generic report abstraction, two report types, and two backends. `ReportingFacade` coordinates the data source, sales report, and notification service. The classes print messages to the console to illustrate the call flow; in a real application, they could call a database, object storage, or a notification service.

```java
import java.util.Objects;

interface ReportStore {
    void save(String fileName, String content);
}

final class LocalReportStore implements ReportStore {
    @Override
    public void save(String fileName, String content) {
        System.out.println("Local save: " + fileName);
        System.out.println(content);
    }
}

final class CloudReportStore implements ReportStore {
    @Override
    public void save(String fileName, String content) {
        System.out.println("Cloud save: " + fileName);
        System.out.println(content);
    }
}

abstract class Report<T> {
    private final ReportStore store;

    protected Report(ReportStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    protected abstract String fileName(T data);

    protected abstract String render(T data);

    public final void publish(T data) {
        Objects.requireNonNull(data, "data");
        store.save(fileName(data), render(data));
    }
}

final class SalesSummary {
    private final String month;
    private final long revenue;
    private final int orderCount;

    SalesSummary(String month, long revenue, int orderCount) {
        this.month = Objects.requireNonNull(month, "month");
        this.revenue = revenue;
        this.orderCount = orderCount;
    }

    String month() {
        return month;
    }

    long revenue() {
        return revenue;
    }

    int orderCount() {
        return orderCount;
    }
}

final class AuditEntry {
    private final String event;
    private final String actor;

    AuditEntry(String event, String actor) {
        this.event = Objects.requireNonNull(event, "event");
        this.actor = Objects.requireNonNull(actor, "actor");
    }

    String event() {
        return event;
    }

    String actor() {
        return actor;
    }
}

final class SalesReport extends Report<SalesSummary> {
    SalesReport(ReportStore store) {
        super(store);
    }

    @Override
    protected String fileName(SalesSummary data) {
        return "sales-" + data.month() + ".txt";
    }

    @Override
    protected String render(SalesSummary data) {
        return "Month: " + data.month()
                + ", revenue: " + data.revenue()
                + ", orders: " + data.orderCount();
    }
}

final class AuditReport extends Report<AuditEntry> {
    AuditReport(ReportStore store) {
        super(store);
    }

    @Override
    protected String fileName(AuditEntry data) {
        return "audit-report.txt";
    }

    @Override
    protected String render(AuditEntry data) {
        return "Event: " + data.event() + ", actor: " + data.actor();
    }
}

interface SalesDataSource {
    SalesSummary loadForMonth(String month);
}

final class DemoSalesDataSource implements SalesDataSource {
    @Override
    public SalesSummary loadForMonth(String month) {
        return new SalesSummary(month, 125000000L, 340);
    }
}

interface NotificationService {
    void send(String recipient, String message);
}

final class ConsoleNotificationService implements NotificationService {
    @Override
    public void send(String recipient, String message) {
        System.out.println("Notification to " + recipient + ": " + message);
    }
}

final class ReportingFacade {
    private final SalesDataSource dataSource;
    private final Report<SalesSummary> salesReport;
    private final NotificationService notifications;

    ReportingFacade(
            SalesDataSource dataSource,
            Report<SalesSummary> salesReport,
            NotificationService notifications) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.salesReport = Objects.requireNonNull(salesReport);
        this.notifications = Objects.requireNonNull(notifications);
    }

    public void publishMonthlySales(String month, String recipient) {
        SalesSummary summary = dataSource.loadForMonth(month);
        salesReport.publish(summary);
        notifications.send(recipient, "Report for month " + month + " has been saved.");
    }
}

public class BridgeFacadeDemo {
    public static void main(String[] args) {
        ReportStore cloudStore = new CloudReportStore();
        Report<SalesSummary> salesReport = new SalesReport(cloudStore);

        ReportingFacade facade = new ReportingFacade(
                new DemoSalesDataSource(),
                salesReport,
                new ConsoleNotificationService());

        facade.publishMonthlySales("2026-11", "ops@example.com");

        // The same report type can use a different backend.
        Report<SalesSummary> localSalesReport =
                new SalesReport(new LocalReportStore());
        localSalesReport.publish(
                new DemoSalesDataSource().loadForMonth("2026-10"));

        // Another refined abstraction can also use the cloud store.
        Report<AuditEntry> auditReport = new AuditReport(cloudStore);
        auditReport.publish(new AuditEntry("REPORT_PUBLISHED", "system"));
    }
}
```

In this example, the Bridge part is represented by `Report<T>`, `ReportStore`, the concrete report classes, and the storage backends. `SalesReport` can be paired with `LocalReportStore` or `CloudReportStore`; `AuditReport` can also use either of those backends. These are the two dimensions of variation of Bridge.

The Facade part is represented by `ReportingFacade`. The client only calls `publishMonthlySales()`, without having to call `SalesDataSource`, `Report.publish()`, and then `NotificationService.send()` itself. Facade holds the coordination sequence and provides a business-task-oriented API.

## 5. What Happens If There Is Only Facade Without Bridge?

A Facade may simply call several fixed services:

```java
interface DatabaseBackup {
    byte[] createSnapshot();
}

interface ArchiveClient {
    void store(byte[] snapshot);
}

final class SimpleBackupFacade {
    private final DatabaseBackup backup;
    private final ArchiveClient archive;

    SimpleBackupFacade(DatabaseBackup backup, ArchiveClient archive) {
        this.backup = backup;
        this.archive = archive;
    }

    void backupAndArchive() {
        byte[] snapshot = backup.createSnapshot();
        archive.store(snapshot);
    }
}
```

`DatabaseBackup` and `ArchiveClient` are contracts of two subsystem components configured at initialization time. This class is a Facade because it provides one simple operation to coordinate two components. It does not by itself create two hierarchies of variation. If the system only has one way to create snapshots and one fixed archive type, there is no need to introduce Bridge simply because the Facade has two dependency fields.

Conversely, if the application needs multiple backup types and multiple archive backends that can evolve independently, the archive part can be organized using Bridge and the Facade can call that abstraction. A genuine need for two dimensions of variation should exist before adding a Bridge structure.

## 6. When to Combine Bridge and Facade?

Combine both patterns when the system has both problems:

1. There are two dimensions of variation to decouple, such as report types and storage backends. This is the reason to use Bridge.
2. Clients still have to call multiple components or perform multiple steps to complete a use case. This is the reason to use Facade.

A common way to organize this:

- The domain/application layer defines the use case or subsystem abstraction.
- Bridge provides the ability to pair high-level variants with the appropriate implementation.
- Facade provides a high-level API, coordinating data sources, the Bridge abstraction, and related services.
- The composition root creates ConcreteImplementors, selects refined abstractions, and injects dependencies into the Facade.

Do not let the Facade become a giant class containing all business rules. Facade orchestrates calls; report formatting rules still belong to `SalesReport`, and storage still belongs to `ReportStore`. If the Facade starts formatting data itself, inspecting backend details, and containing branches for each implementation, responsibilities have been pulled into the wrong place.

## 7. Common Misconceptions

| Misconception | Why It Is Wrong | How to Distinguish |
|---|---|---|
| “Facade holds multiple services so it is a Bridge” | Multiple dependencies do not automatically create two dimensions of variation | Look for two hierarchies: abstraction and implementation |
| “Bridge has an orchestration class so that class is a Facade” | Bridge's abstraction delegates through the Implementor to carry out its own behavior | Facade provides a simplified API for a workflow or subsystem |
| “Facade must hide the entire subsystem” | Clients can still access the subsystem directly if the architecture permits | Facade is a convenient entry point, not necessarily the only gate |
| “Using both patterns is always better” | Every added layer has comprehension and maintenance cost | Combine only when both design needs are present |
| “Facade can replace Bridge” | Facade does not decouple two dimensions of variation | Use Bridge when abstraction and implementation must scale independently |

Facade is also not synonymous with dumping every method into one class. The Facade API should follow the tasks clients actually need, have clear names, and preserve a sensible coordination order. If a Facade merely forwards each method mechanically without reducing usage complexity, its value may be low.

## 8. Design Pattern Decision Process

When seeing a class that uses composition and delegation, check in order:

1. **Identify axes of change.** Are there two groups of variants with reasons to evolve independently, or just one workflow involving multiple services?
2. **Inspect the Implementor contract.** Is there an underlying contract designed to be used by multiple abstractions? If yes, Bridge may fit.
3. **Check client needs.** Does the client have to know many steps or components to complete a task? If yes, Facade can help simplify the API.
4. **Determine where rules live.** Business rules belong to the abstraction; execution mechanisms belong to the implementor; use-case-level orchestration order belongs to the facade.
5. **Consider combining.** If both needs exist, use Bridge inside the subsystem and Facade on the client-facing side.
6. **Keep the composition root clear.** Select backends and build the object graph at startup; avoid letting the Facade instantiate scattered concrete classes itself.

## 9. Bridge and Facade Review Checklist

- [ ] Two dimensions of variation are clearly identified if the structure is called Bridge.
- [ ] Abstraction holds an Implementor via an interface and delegates foundational behavior.
- [ ] ConcreteImplementors implement the same contract and are substitutable within compatibility bounds.
- [ ] Facade provides high-level operations so clients do not have to coordinate multiple components themselves.
- [ ] Business rules have not all been moved into the Facade.
- [ ] Facade uses the Bridge abstraction instead of unnecessarily depending on individual concrete backends.
- [ ] The composition root is responsible for selecting and wiring implementations.
- [ ] Each pattern is used for its proper design intent, not merely because composition or delegation is present.

Bridge and Facade can coexist in the same architecture, but they do not replace one another. Bridge organizes dimensions of variation so they evolve independently; Facade makes a subsystem easy to use through a high-level API. When these two goals are clearly distinguished, you can use Bridge to keep the architecture extensible and Facade so clients interact with that architecture simply.
