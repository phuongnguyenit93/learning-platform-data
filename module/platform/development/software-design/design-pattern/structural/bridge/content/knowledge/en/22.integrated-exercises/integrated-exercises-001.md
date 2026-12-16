# Exercise on Identifying Two Dimensions of Variation from a Set of Java Requirements

This exercise trains how to read requirements before choosing Bridge. The task is not to see multiple classes and immediately create an interface, but to find two dimensions of change with independent reasons, determine valid combinations, and prove that one dimension can be extended without forcing the other to change.

The scenario uses a system that runs maintenance tasks. Task types such as data backup, index rebuilding, and archive cleanup have their own business rules. They can run on a local machine, in a container, or on a remote execution cluster. We will analyze the requirements, identify the two axes, see what problems the initial inheritance design causes, and then sketch a Java structure using Bridge.

## 1. Problem statement: maintenance task execution system

A Java development team is building an operational task management service for multiple environments. The team receives the following set of requirements:

**Business requirements**

1. The system needs to run a database backup task. This task validates the database name, backup scope, and backup retention policy.
2. The system needs to run a search index rebuild task. This task validates the index name, data source, and optimization options.
3. The system needs to run an archive cleanup task. This task determines data age, expiration conditions, and the scope to be cleaned up.
4. Each task type can be scheduled, validated before execution, and have its results recorded according to its own rules.

**Execution environment requirements**

1. During development, tasks can run directly on the local machine.
2. In CI, tasks can run inside a container with a configured image and resource limits.
3. In production, tasks can be submitted to a remote execution cluster.
4. The operations team can add a new execution environment without changing the business rules of individual tasks.

**Combination requirements**

1. A task type can run in multiple environments.
2. An environment can run multiple task types.
3. Adding a new task type must not require duplicating launch code for each environment.
4. Adding a new environment must not require rewriting validation and preparation rules for each task.
5. Some combinations may be rejected by configuration if the environment lacks the required capability; the system must report a clear reason.

Read these statements carefully. They describe two different kinds of questions: **what the task needs to do** and **where and how the task is executed**. These are two candidates for the two Bridge dimensions.

## 2. Initial inheritance model

Suppose the first version is written with combined classes:

- LocalBackupTask
- ContainerBackupTask
- RemoteBackupTask
- LocalIndexRebuildTask
- ContainerIndexRebuildTask
- RemoteIndexRebuildTask
- LocalArchiveCleanupTask
- ContainerArchiveCleanupTask
- RemoteArchiveCleanupTask

With three task types and three environments, nine classes can appear. One class represents one pair of task type and environment.

The simplified code snippet below illustrates the problem:

~~~java
final class LocalBackupTask {
    void execute(BackupRequest request) {
        validateBackupRequest(request);
        BackupPlan plan = createBackupPlan(request);
        localProcessRunner.run(plan.toCommand());
    }

    // Validation and backup plan creation rules.
}

final class ContainerBackupTask {
    void execute(BackupRequest request) {
        validateBackupRequest(request);
        BackupPlan plan = createBackupPlan(request);
        containerClient.run("backup-image", plan.toArguments());
    }

    // Same validation and backup plan creation rules.
}

final class RemoteBackupTask {
    void execute(BackupRequest request) {
        validateBackupRequest(request);
        BackupPlan plan = createBackupPlan(request);
        clusterClient.submit("backup-job", plan.toPayload());
    }

    // Same validation and backup plan creation rules.
}
~~~

All three classes validate the backup request and create the backup plan. What differs is mainly how the plan is sent to the execution environment. If the team modifies the backup retention rule, multiple classes may have to be updated. If a new environment is added, the team again has to create a new class for every task type.

The problem is not having nine classes in itself. The problem is that two reasons to change have been merged into the same class: the task's rules and how the task is launched.

## 3. Pre-design analysis exercise

Answer the following questions based on the set of requirements:

1. Which nouns or requirement groups describe business types?
2. Which requirements describe execution mechanics or infrastructure?
3. If a new task type is added, which part needs to change? Which part can stay unchanged?
4. If a new execution environment is added, which part needs to change? Which part can stay unchanged?
5. Can one task use multiple environments? Can one environment run multiple tasks?
6. Are any combinations forbidden by business rules, or only rejected due to missing runtime capabilities?
7. Which data belongs to the task, and which data belongs to the environment?

Before looking at the solution, try writing two headings for the two axes of change. Good naming describes the responsibility that varies, rather than just copying the names of existing classes.

## 4. Solution: identifying the two dimensions of variation

From the requirements, we derive two axes:

| Axis | Variants | Responsibility |
|---|---|---|
| Abstraction — task type | BackupTask, IndexRebuildTask, ArchiveCleanupTask | Validate business data, create a plan, and interpret results by task type |
| Implementation — execution environment | LocalExecutionEngine, ContainerExecutionEngine, RemoteClusterEngine | Translate a neutral plan into a command, container job, or cluster submission request |

**Testing independence along the first dimension:** if a data compaction task is added, the team needs to define its input data, validation rules, and plan. There is no need to modify LocalExecutionEngine, ContainerExecutionEngine, or RemoteClusterEngine if the plan contract is already expressive enough for the operation.

**Testing independence along the second dimension:** if an execution environment based on a new batch service is added, the team needs to create an implementor that accepts a plan and translates it into a request for that service. There is no need to modify BackupTask or IndexRebuildTask if they depend only on the common contract.

**Testing combinability:** the requirements state clearly that one task type can run in multiple environments and one environment can run multiple task types. Therefore, the two dimensions are not coupled into fixed pairs.

This is strong enough evidence to consider Bridge. If the requirements only had one task type and one fixed environment, a simpler structure might be more appropriate.

## 5. Distinguishing state and data on both sides

Classifying data helps establish the right boundary:

| Data or state | Appropriate owner | Explanation |
|---|---|---|
| Database name, backup scope, retention policy | BackupTask or the task's domain object | Describes backup meaning and rules |
| Index name, source, optimization options | IndexRebuildTask | Describes the index rebuild work |
| Expiration age, cleanup scope | ArchiveCleanupTask | Describes the data cleanup policy |
| Command executable, container image, cluster endpoint | Concrete ExecutionEngine | Environment-dependent |
| Connection pool, client SDK, connection state | ExecutionEngine or infrastructure component | Serves backend operation |
| CPU/memory quota, runtime credentials | Environment or engine configuration | Not a business rule of the task |
| Task identifier, start timestamp, business status | Abstraction or task state store | Tracks a specific run |
| Process handle, remote job handle, container id | Engine or technical result | Depends on execution mechanism |

An ExecutionPlan can carry the business data needed for the backend to run the task. The fact that the engine receives a database name or task identifier does not mean the engine owns that business state. That is input data for a single execution.

## 6. Sketching the Bridge structure

We can model the roles as follows:

~~~mermaid
classDiagram
    class MaintenanceTask {
        <<Abstraction>>
        -ExecutionEngine engine
        +execute()
        #createPlan() ExecutionPlan
        #validate()
    }
    class BackupTask {
        <<Refined Abstraction>>
    }
    class IndexRebuildTask {
        <<Refined Abstraction>>
    }
    class ArchiveCleanupTask {
        <<Refined Abstraction>>
    }
    class ExecutionEngine {
        <<Implementor>>
        +submit(plan) ExecutionResult
    }
    class LocalExecutionEngine {
        <<Concrete Implementor>>
    }
    class ContainerExecutionEngine {
        <<Concrete Implementor>>
    }
    class RemoteClusterEngine {
        <<Concrete Implementor>>
    }
    MaintenanceTask <|-- BackupTask
    MaintenanceTask <|-- IndexRebuildTask
    MaintenanceTask <|-- ArchiveCleanupTask
    ExecutionEngine <|.. LocalExecutionEngine
    ExecutionEngine <|.. ContainerExecutionEngine
    ExecutionEngine <|.. RemoteClusterEngine
    MaintenanceTask --> ExecutionEngine : delegates
~~~

The Abstraction holds an ExecutionEngine reference. Each refined abstraction creates an ExecutionPlan appropriate for the task type. Concrete implementors turn that plan into a concrete execution mechanism.

The contract should not contain task-and-environment-specific methods such as runBackupOnContainer() or submitIndexRebuildToCluster(). Those names mix task type with environment. The contract should describe a general operation, such as submit(ExecutionPlan plan), while the plan describes the task to be run.

## 7. Java sketch for the two axes

The following example uses simple data classes to clarify the flow. In a real system, ExecutionPlan and ExecutionResult may contain richer data types, validation, error codes, and tracking metadata.

~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class ExecutionPlan {
    private final String operation;
    private final Map<String, String> arguments;

    ExecutionPlan(String operation, Map<String, String> arguments) {
        this.operation = Objects.requireNonNull(operation);
        this.arguments = Map.copyOf(arguments);
    }

    String operation() {
        return operation;
    }

    Map<String, String> arguments() {
        return arguments;
    }
}

final class ExecutionResult {
    private final String executionId;
    private final boolean accepted;

    ExecutionResult(String executionId, boolean accepted) {
        this.executionId = executionId;
        this.accepted = accepted;
    }

    String executionId() {
        return executionId;
    }

    boolean accepted() {
        return accepted;
    }
}

// Implementor: neutral execution contract.
interface ExecutionEngine {
    ExecutionResult submit(ExecutionPlan plan);
}

// Concrete Implementor: runs directly on the current machine.
final class LocalExecutionEngine implements ExecutionEngine {
    @Override
    public ExecutionResult submit(ExecutionPlan plan) {
        System.out.println("Local process: " + plan.operation()
                + " " + plan.arguments());
        return new ExecutionResult("local-001", true);
    }
}

// Concrete Implementor: submits the plan to a container runtime.
final class ContainerExecutionEngine implements ExecutionEngine {
    private final String image;

    ContainerExecutionEngine(String image) {
        this.image = Objects.requireNonNull(image);
    }

    @Override
    public ExecutionResult submit(ExecutionPlan plan) {
        System.out.println("Container image " + image
                + " runs " + plan.operation() + " " + plan.arguments());
        return new ExecutionResult("container-001", true);
    }
}

// Concrete Implementor: submits the plan to a remote cluster.
final class RemoteClusterEngine implements ExecutionEngine {
    private final String endpoint;

    RemoteClusterEngine(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
    }

    @Override
    public ExecutionResult submit(ExecutionPlan plan) {
        System.out.println("Submit to " + endpoint
                + ": " + plan.operation() + " " + plan.arguments());
        return new ExecutionResult("cluster-001", true);
    }
}

// Abstraction: holds the engine and orchestrates the execution flow.
abstract class MaintenanceTask {
    private final ExecutionEngine engine;

    protected MaintenanceTask(ExecutionEngine engine) {
        this.engine = Objects.requireNonNull(engine);
    }

    protected abstract void validate();

    protected abstract ExecutionPlan createPlan();

    public final ExecutionResult execute() {
        validate();
        ExecutionPlan plan = createPlan();
        return engine.submit(plan);
    }
}

// Refined Abstraction: backup-specific rules.
final class BackupTask extends MaintenanceTask {
    private final String database;
    private final String scope;
    private final int retentionDays;

    BackupTask(ExecutionEngine engine, String database,
               String scope, int retentionDays) {
        super(engine);
        this.database = Objects.requireNonNull(database);
        this.scope = Objects.requireNonNull(scope);
        this.retentionDays = retentionDays;
    }

    @Override
    protected void validate() {
        if (database.isBlank() || scope.isBlank() || retentionDays < 1) {
            throw new IllegalArgumentException("Invalid backup request");
        }
    }

    @Override
    protected ExecutionPlan createPlan() {
        return new ExecutionPlan("backup", Map.of(
                "database", database,
                "scope", scope,
                "retentionDays", Integer.toString(retentionDays)));
    }
}

// Refined Abstraction: index rebuild-specific rules.
final class IndexRebuildTask extends MaintenanceTask {
    private final String indexName;
    private final String source;

    IndexRebuildTask(ExecutionEngine engine, String indexName, String source) {
        super(engine);
        this.indexName = Objects.requireNonNull(indexName);
        this.source = Objects.requireNonNull(source);
    }

    @Override
    protected void validate() {
        if (indexName.isBlank() || source.isBlank()) {
            throw new IllegalArgumentException("Index and source are required");
        }
    }

    @Override
    protected ExecutionPlan createPlan() {
        return new ExecutionPlan("rebuild-index", Map.of(
                "index", indexName,
                "source", source));
    }
}

public class BridgeAxesExercise {
    public static void main(String[] args) {
        ExecutionEngine local = new LocalExecutionEngine();
        ExecutionEngine container =
                new ContainerExecutionEngine("maintenance:stable");
        ExecutionEngine cluster =
                new RemoteClusterEngine("https://jobs.internal");

        MaintenanceTask localBackup =
                new BackupTask(local, "orders", "full", 30);
        MaintenanceTask containerBackup =
                new BackupTask(container, "orders", "full", 30);
        MaintenanceTask remoteIndex =
                new IndexRebuildTask(cluster, "products", "catalog-db");

        localBackup.execute();
        containerBackup.execute();
        remoteIndex.execute();
    }
}
~~~

Points to observe:

- BackupTask and IndexRebuildTask do not instantiate LocalExecutionEngine, ContainerExecutionEngine, or RemoteClusterEngine.
- The engine classes do not need to check whether the caller is BackupTask or IndexRebuildTask.
- The same BackupTask can be wired with a local engine or a container engine.
- Adding a new engine only requires implementing ExecutionEngine if the contract is already sufficient.
- Adding a new task type only requires creating a refined abstraction and an appropriate plan.

This simplified example does not yet implement timeouts, retries, task cancellation, authorization checks, or history persistence. Those capabilities need to be designed according to the real contract, without changing how the two axes are identified.

## 8. Checking the matrix and valid combinations

With three task types and three engines, the illustrative matrix has nine pairs:

| Task type / Engine | Local | Container | Remote cluster |
|---|---|---|---|
| Backup | Backup + Local | Backup + Container | Backup + Remote |
| Index rebuild | Index + Local | Index + Container | Index + Remote |
| Archive cleanup | Cleanup + Local | Cleanup + Container | Cleanup + Remote |

Under the current requirements, all nine pairs are expected to be supported. If a combination is invalid, a concrete reason should be described. For example, an engine may lack permission to access a data source or may not support a particular workload type. In that case, a factory or configuration layer can check capabilities before creating the task.

Do not place concrete engine type-checking branches inside individual tasks:

~~~java
if (engine instanceof ContainerExecutionEngine) {
    // Build container-specific arguments directly.
}
~~~

This approach makes the abstraction aware of implementor details and couples the two axes again. If a plan needs a special capability, model the capability in the contract or select a suitable engine at configuration time.

## 9. Distinguishing the two axes from non-axis factors

Not every noun in the requirements forms a hierarchy. Distinguish them carefully:

| Factor | Is it a Bridge axis in this exercise? | Reason |
|---|---|---|
| Task type | Yes | Has distinct business rules and data |
| Execution environment | Yes | Has distinct launch mechanisms and infrastructure |
| Database name | No | Input data of BackupTask |
| Retention days | No | Parameter/policy of the backup task |
| Container image | Not an abstraction axis | Configuration of ContainerExecutionEngine |
| Cluster endpoint | Not an abstraction axis | Configuration of RemoteClusterEngine |
| CPU and memory levels | Usually engine or plan configuration | Only becomes a dimension of variation if there are multiple resource policies independent of the two chosen axes |

An attribute should become a dimension of variation only when it introduces a distinct group of behaviors or reason to change. Do not create a class for every database, retentionDays, or container image when parameters and configuration already express the difference cleanly.

## 10. Verifying both dimensions with change tests

Use two symmetric tests:

**Try adding a task type.** Suppose we add CompactArchiveTask. We need to define its inputs, validation, and ExecutionPlan. If we must modify LocalExecutionEngine, ContainerExecutionEngine, and RemoteClusterEngine just so they recognize the class name CompactArchiveTask, the implementor contract is too specific or the abstraction is passing the wrong data.

**Try adding an environment.** Suppose we add KubernetesExecutionEngine. We need to create a new class to translate an ExecutionPlan into a Kubernetes workload. If we must modify BackupTask and IndexRebuildTask to add Kubernetes branches, the abstraction depends on a concrete implementor.

A good Bridge design allows both tests to be completed on their respective sides independently. A factory, configuration, or capability matrix at the composition root may need updates; that does not mean business rules and engines have been coupled together.

## 11. Extension exercises

Use the same set of requirements to carry out the following tasks:

1. Add the CompactArchiveTask task type with compression level and archive scope parameters. Determine which data belongs to the abstraction and what ExecutionPlan it creates.
2. Add KubernetesExecutionEngine. State the engine's own configuration and how it receives the neutral plan.
3. Suppose Kubernetes does not support one task type due to a security policy. Determine where invalid combinations should be checked and how errors should be reported.
4. Suppose the remote engine returns an "accepted" status while the task has not finished yet. Should ExecutionResult be distinguished from the business status of MaintenanceTask? Explain.
5. Propose unit tests for BackupTask using a fake engine and contract tests for ExecutionEngine implementations.

### Solution hints

- CompactArchiveTask is a new refined abstraction. It holds the validation rules and creates the compaction plan; existing engines do not need changes if the ExecutionPlan contract can express the operation.
- KubernetesExecutionEngine is a new concrete implementor. It holds endpoint, client, namespace, and runtime configuration; it translates the plan into a workload.
- Security constraints can live in a policy or capability registry where objects are wired together. If it is a business rule of the task, the abstraction must still verify that part; do not let the engine decide business semantics.
- "Accepted" is the technical outcome of workload submission, not necessarily the business completion status. An execution handle can be used to track progress alongside a separate task status.
- A fake engine can record the submitted ExecutionPlan and return a stub ExecutionResult. Contract tests verify that every engine handles valid plans, reports errors per contract, and does not corrupt input data.

## 12. Self-assessment criteria

A good solution should meet the following points:

| Criterion | Met when |
|---|---|
| Axis identification | Correctly identifies task type as abstraction and execution environment as implementation |
| Independence proof | Demonstrates the impact of adding a task and of adding an engine |
| Data classification | Does not place backend configuration inside task business state |
| Contract | ExecutionEngine receives neutral data and does not contain individual task names |
| Object wiring | Task receives engine via constructor or composition root |
| Combinations | Distinguishes valid pairs from pairs rejected due to capability |
| Testing | Includes abstraction unit tests, implementor contract tests, and integration tests for key pairs |

## 13. Design conclusion

From the Java requirements, the two dimensions of variation are identified as maintenance task type and execution environment. The task type holds data, validation rules, and plan creation; the execution environment holds how a plan is turned into a process, container workload, or remote job. An ExecutionEngine reference connects the two sides via composition.

The most important test is independent change: adding a task type does not force modifying existing engines; adding an engine does not force modifying the rules of individual tasks. When requirements and current code prove that, Bridge is a well-founded choice. If one side does not yet have real variants or combinations do not need flexible pairing, start with a simpler design and split the two axes only when change pressure appears.
