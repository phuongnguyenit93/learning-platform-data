# Measuring Transitive Dependencies and Change Propagation

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Coupling Metrics** chapter. The module guides the design of loosely coupled components to reduce cascading impact when implementations change, while maintaining clear collaboration contracts. Learners identify tight coupling, apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson focuses on how to read dependency graphs, measure direct and transitive dependencies, determine the scope of components that may be affected when a module changes, and combine source-code metrics with change history to evaluate change propagation.

## 1. Why Measure Transitive Dependencies?

A module usually depends directly on several other modules. Those modules, however, can in turn depend on other components. Therefore, a change in a component deep in the graph can affect many modules that the first component does not directly call or import.

For example, `Checkout` depends on `Pricing` and `Inventory`; `Pricing` depends on `Catalog` and `Tax`; both `Catalog` and `Tax` use `Currency`:

```mermaid
flowchart TD
    Checkout --> Pricing
    Checkout --> Inventory
    Pricing --> Catalog
    Pricing --> Tax
    Inventory --> Catalog
    Catalog --> Currency
    Tax --> Currency
```

`Checkout` has only two direct dependencies, yet it has five unique transitive dependencies: `Pricing`, `Inventory`, `Catalog`, `Tax`, and `Currency`. If `Currency` changes its contract or semantics, the impact can travel back up the graph through `Catalog`, `Tax`, `Pricing`, and `Inventory` to `Checkout`.

Counting direct dependencies helps you understand how many components a module must collaborate with. Counting transitive dependencies lets you see the breadth and depth of the network a module depends on. Analyzing in the reverse direction helps identify which components could be affected when a module changes.

## 2. Defining Edge Direction in Dependency Graphs

Before measuring, you must standardize how the graph is represented. In this lesson, an edge `A → B` means **A depends on B**. The arrow points from the using side to the used side.

For a graph \(G = (V, E)\):

- \(V\) is the set of modules, packages, services, or components being analyzed.
- \(E\) is the set of directed dependency edges.
- An edge \((A, B)\) indicates A needs B to compile, run, read data, or fulfill a contract.

This edge direction separates two questions:

- **Who does A depend on?** Follow outgoing edges from A and find reachable nodes.
- **Who could be affected if B changes?** Traverse incoming edges in reverse starting from B and find nodes that depend directly or transitively on B.

Do not mix these two directions when reporting metrics. A module with many dependencies does not necessarily have many consumers; a module with few dependencies can still be a foundation used by many other modules.

## 3. Distinguishing Direct and Transitive Dependencies

A **direct dependency** occurs when module A directly declares or uses module B. For example, A imports B's package, calls B's API, declares B in its build file, or sends requests to service B.

A **transitive dependency** is a dependency reachable through one or more intermediate modules. If A depends on B and B depends on C, A has a transitive dependency path to C, even if A does not directly import or call C.

| Concept | Example | Question Answered |
| --- | --- | --- |
| Direct dependency | `Checkout → Pricing` | Which components does Checkout directly need? |
| Transitive dependency | `Checkout → Pricing → Tax` | What dependency network does Checkout sit in? |
| Direct dependent | `Pricing → Checkout` in reverse dependency direction | Which modules directly use Pricing? |
| Transitive dependent | `Currency → Catalog → Pricing → Checkout` | If Currency changes, who might be affected? |

A transitive dependency does not automatically mean A depends on all of C's implementation. The degree of coupling also depends on whether B hides C or exposes C's data types, semantics, or protocols through its public contract.

## 4. Basic Dependency Graph Metrics

Several useful metrics:

| Metric | Meaning | What to Observe |
| --- | --- | --- |
| Direct fan-out | Number of direct dependencies a module uses | How many components the module must coordinate with |
| Direct fan-in | Number of modules directly depending on that module | How many direct consumers exist |
| Transitive dependency count | Number of unique nodes reachable from the module | Breadth of the module's dependency network |
| Transitive dependent count | Number of unique nodes that can reach the module in reverse | Potential consumer scope when the module changes |
| Dependency depth | Maximum number of edges on a path from the module to a dependency | Depth of the dependency chain |
| Path count | Number of paths between two nodes | How many dependency routes connect two components |
| Cycle count / cycle membership | Components participating in dependency cycles | Whether module boundaries form loops |

Metrics counting unique nodes and metrics counting paths measure two different things. If `Checkout` reaches `Catalog` through both `Pricing` and `Inventory`, `Catalog` is counted only once in the transitive dependency count, yet there are two dependency paths. Counting paths is useful for understanding the number of connecting routes; it should not be confused with the number of impacted modules.

## 5. Fan-in, Fan-out, and Relative Instability

In module architecture analysis, two commonly used metrics are:

- \(C_a\) (afferent coupling): number of external modules depending on the module under review.
- \(C_e\) (efferent coupling): number of external modules that the module under review depends on.

A common instability metric is calculated as:

\[
I = \frac{C_e}{C_a + C_e}
\]

Values of I range from 0 to 1 when the denominator is non-zero:

- I near 0: the module has more consumers than dependencies; changes to the module may impact many places, so its contract needs to be stable.
- I near 1: the module depends on many other components and has few consumers; it is relatively susceptible to external changes.
- I in the middle: incoming and outgoing dependencies are more balanced.

If \(C_a + C_e = 0\), the metric is undefined; report `N/A` instead of assigning an arbitrary value.

Instability is not defect probability, a quality score, or a conclusion that a module is well or poorly designed. A core module with low I may need a very stable contract because of many consumers. An edge adapter module with high I can tolerate frequent changes if it isolates external technology well.

## 6. Measuring Change Propagation in the Reverse Direction

When module B changes, the modules that have a dependency path to B form the **potential impact set** — the set of components that likely need inspection. Under the edge convention `A → B` meaning A depends on B, this set is found by traversing edges in reverse starting from B.

```mermaid
flowchart BT
    Currency --> Catalog
    Currency --> Tax
    Catalog --> Pricing
    Tax --> Pricing
    Catalog --> Inventory
    Pricing --> Checkout
    Inventory --> Checkout
```

If `Currency` changes its representation type or semantics, the set that may need inspection includes `Catalog`, `Tax`, `Pricing`, `Inventory`, and `Checkout`. This is the initial investigation scope, not an assertion that every module must be edited. If `Catalog` completely hides `Currency` and keeps its contract unchanged, the impact may stop at `Catalog`.

Therefore, you should report all three:

1. **Potential blast radius:** all modules potentially affected according to the dependency graph.
2. **Observed change propagation:** the modules that actually had to change in previous modifications.
3. **Contract exposure:** the modules that see the changing data types or semantics.

These three pieces of information help avoid treating a static graph as a certain prediction for every change.

## 7. Counting Transitive Nodes Without Double Counting

Given a source module, you can use graph traversal such as BFS or DFS with a `visited` set to count each dependency exactly once. A visited set is required because a node can be reached via multiple paths or the graph may contain cycles.

TypeScript example:

```ts
type DependencyGraph = Map<string, string[]>;

function reachableDependencies(
  graph: DependencyGraph,
  source: string,
): Set<string> {
  const visited = new Set<string>();
  const pending = [...(graph.get(source) ?? [])];

  while (pending.length > 0) {
    const current = pending.pop()!;
    if (current === source || visited.has(current)) {
      continue;
    }

    visited.add(current);
    pending.push(...(graph.get(current) ?? []));
  }

  return visited;
}

const dependencies: DependencyGraph = new Map([
  ["Checkout", ["Pricing", "Inventory"]],
  ["Pricing", ["Catalog", "Tax"]],
  ["Inventory", ["Catalog"]],
  ["Catalog", ["Currency"]],
  ["Tax", ["Currency"]],
  ["Currency", []],
]);

const transitive = reachableDependencies(dependencies, "Checkout");
console.log(transitive.size); // 5
console.log([...transitive].sort());
```

The algorithm has time complexity \(O(V + E)\) in the subgraph reachable from the source, assuming each node and edge is visited at most a constant number of times. It handles shared nodes across paths and cycles thanks to `visited`.

To find modules that may be affected when a dependency changes, build the reversed graph and run the same algorithm from the changed node.

## 8. Finding the Set of Affected Modules When a Node Changes

The reversed graph flips each edge `A → B` into `B → A`. Given the original dependency graph, B's adjacency list in the reversed graph is the list of modules directly depending on B.

```ts
function reverseGraph(graph: DependencyGraph): DependencyGraph {
  const reversed: DependencyGraph = new Map();

  for (const node of graph.keys()) {
    reversed.set(node, []);
  }

  for (const [consumer, dependencies] of graph) {
    for (const dependency of dependencies) {
      if (!reversed.has(dependency)) {
        reversed.set(dependency, []);
      }
      const consumers = reversed.get(dependency)!;
      consumers.push(consumer);
      reversed.set(dependency, consumers);
    }
  }

  return reversed;
}

const dependents = reverseGraph(dependencies);
const potentiallyAffected = reachableDependencies(dependents, "Currency");
console.log([...potentiallyAffected].sort());
// Catalog, Checkout, Inventory, Pricing, Tax
```

The result is the set of unique transitive consumers. In a real report, also retain the shortest path or representative paths so reviewers know why a module was included in the list. When multiple paths exist, record multiple routes when they matter for contract analysis.

## 9. Depth and Path Count

Transitive dependency count does not tell you how long the dependency chain is. Dependency depth measures the number of edges on the longest path from the source module to a reachable dependency. Deeper chains often make tracing root causes and understanding impact harder, though high depth does not always equate to strong coupling.

Path count measures the number of paths between two nodes. In the example, `Checkout` has two paths to `Catalog`:

- `Checkout → Pricing → Catalog`
- `Checkout → Inventory → Catalog`

If `Catalog` changes its contract, both routes may need inspection. Yet the blast radius by module count still counts `Catalog` only once. Path counts can grow very quickly in dense graphs and may be infinite if counting walks with cycles; when needed, count simple paths on a bounded graph or use an approximate metric.

For directed acyclic graphs (DAGs), depth can be computed using topological order. If cycles exist, analyze strongly connected components (SCCs) first; nodes in the same SCC form a circular dependency group that must be handled as a cluster.

## 10. How Do Cycles Distort Boundaries?

If A depends on B and B depends on A, the two modules cannot change completely independently. A contract change in A can force edits in B, and changing B can in turn affect A.

Larger cycles can cause:

- Inability to identify which module owns a rule.
- Tests needing to initialize multiple modules simultaneously.
- Builds or deployments having to move as a group rather than per module.
- Small changes in one package triggering a broad wave of edits.
- Difficulty extracting new modules due to reverse dependencies.

You can use SCCs to collapse nodes participating in cycles into larger components of the condensed graph. If an SCC contains multiple modules, determine whether they are genuinely one deployment unit or contain unintended reverse dependencies.

Do not count only simple cycles because the number of cycles can explode with graph structure. More actionable metrics include the number of multi-node SCCs, the size of the largest SCC, and the number of modules participating in cycles.

## 11. Not All Dependency Edges Carry the Same Meaning

A graph with only one edge type is usually insufficient to evaluate change propagation. Distinguish relationship types:

| Edge Type | Example | Risk When Changed |
| --- | --- | --- |
| Compile-time | Type import, library link, build dependency | Can cause compile breaks or force version upgrades |
| Runtime call | REST/gRPC call, method call via interface | Protocol, timeout, or behavior changes affect consumers |
| Data/schema | Reading/writing the same table, event schema, or file format | Field/meaning changes affect producers and consumers |
| Configuration | Shared key, environment variable, or feature flag | Renaming/changing values misconfigures consumers |
| Deployment/operational | Shared database, queue, cluster, or quota | Incidents and capacity changes propagate through shared resources |

Record edge type and contract exposure level in your dependency inventory. For example, two services might not call each other directly yet read the same database table; a call graph will not detect coupling through schema.

## 12. Measuring Contract Exposure Instead of Only Counting Dependencies

Two modules with the same transitive dependency count can still have different coupling levels. Module A might receive only a stable DTO from B; module C might directly use multiple internal classes of B, rely on an unpublished schema, or depend on unguaranteed semantics.

When reviewing an edge, ask:

- Does the consumer use the public API or internal details?
- Do exchanged data types belong to the public contract?
- Is an entity/ORM model or database schema shared?
- Does the consumer depend on call order, timing, retries, or side effects?
- Can the provider be replaced with a fake or alternative implementation in tests?
- Does the provider commit to backward compatibility and a versioning policy?

You can classify edges by exposure level such as `public-contract`, `shared-schema`, `internal-leak`, or `operational-shared-resource`. This classification generally prioritizes refactoring better than a single aggregate number.

## 13. Measuring Change Propagation from Version History

Static dependency graphs show potential impact based on declared relationships. Change history shows which modules actually tend to change together.

Metrics based on Git history or change management systems:

- **Co-change count:** how many times two modules appear together in the same change set.
- **Propagation ratio:** the proportion of changes in a source module that entail changes in at least one consumer.
- **Average change set radius:** average number of downstream modules modified alongside a source change.
- **Downstream breakage rate:** proportion of provider changes that fail consumer tests/builds.
- **Repair effort:** time or number of commits required to finish fixing affected consumers.

For example, across 20 changes to `Catalog`'s public contract, 12 required updating at least one consumer. The observed propagation ratio is 60% in that classified set of changes. This number does not prove every future change will have the same probability; it prompts you to ask whether the contract is exposing too many details.

For the metric to be meaningful, separate provider-driven changes from unrelated changes bundled into a large pull request. Co-change is correlation, not automatic proof of causality.

## 14. Distinguishing Internal Changes from Contract Changes

Not every commit in a provider has propagation potential. Changes to private methods, internal algorithms, or cache implementations may not affect consumers if the public contract remains intact.

When analyzing history, classify changes:

1. **Internal-only change:** does not alter API, schema, or observable behavior.
2. **Compatible contract change:** adds optional fields, endpoints, or capabilities that older consumers can ignore.
3. **Breaking contract change:** removes/renames fields, changes types, alters semantics, or drops an operation currently in use.
4. **Operational change:** alters timeouts, quotas, deployment topology, credentials, or dependency availability.

Comparing propagation ratios across categories reveals which changes actually create work for consumers. Lumping all commits into one metric introduces noise from internal refactorings and documentation edits.

## 15. Building a Weighted Blast Radius Metric

Counting every impacted module equally can be misleading. A minor internal module and a service processing critical transactions do not carry the same impact.

You can construct a qualitative or semi-quantitative priority score:

\[
R(c) = \sum_{m \in A(c)} w_m \times e_{m,c} \times q_{m,c}
\]

Where:

- \(A(c)\) is the set of modules potentially impacted by a change in component \(c\).
- \(w_m\) is the importance weight of module m, based on criticality or business impact.
- \(e_{m,c}\) represents the contract exposure level between m and c.
- \(q_{m,c}\) represents how much of the changed contract the consumer actually uses.

Weights must be defined consistently across the organization and treated as a review-supporting heuristic, not an exact mathematical probability. If data quality is insufficient, use `low/medium/high` buckets instead of fabricating multi-decimal scores.

A simpler approach is categorizing blast radius:

- **Local:** only the module owning the change and internal tests.
- **Bounded:** a few direct consumers with clear contracts.
- **Broad:** many transitive consumers or multiple contract types affected together.
- **Systemic:** changes touching schemas, protocols, or foundational components shared across many critical flows.

## 16. Example Change Impact Analysis for the Currency Module

Suppose `Currency` changes from a string currency code to a value object with normalization rules. The graph shows transitive consumers including `Catalog`, `Tax`, `Pricing`, `Inventory`, and `Checkout`.

Do not immediately edit all five modules. Inspect each boundary:

| Consumer | Which Part of Currency Is Used? | Needs Change? | Reason |
| --- | --- | --- | --- |
| Catalog | Uses only ISO code via a stable DTO | Likely no | Adapter can convert internally |
| Tax | Uses code and rounding rules | Yes | Tax calculation semantics changed |
| Pricing | Receives `Money` from Tax and Catalog | Likely yes | Depends on types/semantics at two ports |
| Inventory | Does not use currency; only depends on Catalog | Not necessarily | Transitive dependency path does not expose Currency contract |
| Checkout | Receives order total from Pricing | Likely no | If Pricing preserves its existing output contract |

The graph indicates the scope to inspect. Contract exposure and actual usage indicate which modules need edits. If `Catalog` absorbs the data type change and preserves its output contract, propagation can stop there.

## 17. Automating Dependency Graph Collection

Data sources depend on architecture style:

- Build graph: Maven/Gradle module dependencies, package references, dependency manifests.
- Static code graph: imports, symbol references, call graphs, type usage.
- Runtime graph: distributed tracing, service mesh telemetry, API gateway logs.
- Data graph: schema registry, database access inventory, event producer/consumer registry.
- Operational graph: deployment manifests, secret/config references, shared resource inventory.
- Change graph: Git history, pull request metadata, test failure and incident records.

No single tool sees every relationship. Static analysis can detect imports while missing dynamically configured service names. Distributed tracing sees runtime calls while missing consumers that did not run during the measurement window. Git co-change shows items changing together without guaranteeing a dependency.

Publish the data source, snapshot timestamp, repository/service scope, and collection limitations when exporting reports. A graph missing nodes or edges can make the blast radius look smaller than reality.

## 18. Process for Computing and Reading Metrics

A practical process may include:

1. **Choose the analysis unit:** package, module, service, bounded context, or deployable unit.
2. **Collect edges:** build/import, runtime, schema, event, configuration, and operational dependencies.
3. **Normalize nodes:** avoid counting the same service multiple times due to aliases, packages, or differently named repositories.
4. **Define edge direction:** explicitly state `consumer → dependency` and keep the convention across all reports.
5. **Compute direct metrics:** fan-in, fan-out, dependency count, and dependent count.
6. **Compute reachability:** BFS/DFS to count unique transitive dependencies and transitive dependents.
7. **Analyze structure:** depth, SCC/cycles, and representative paths.
8. **Tag contract exposure:** distinguish public API, shared schema, internal leak, and shared resource.
9. **Cross-reference history:** co-change, propagation ratio, downstream breakage, and repair effort.
10. **Verify manually:** review several recent changes to check whether metrics reflect real causes.
11. **Prioritize actions:** focus on critical dependencies, fragile contracts, and high-criticality consumers.

Save snapshots over time to observe trends. A single point-in-time number does not show whether coupling is increasing or decreasing.

## 19. Turning Metrics into Design Decisions

Metrics are only useful when they lead to concrete actions. Some interpretations:

| Signal | Question to Investigate | Actions to Consider |
| --- | --- | --- |
| High direct fan-out | Is the module coordinating too many responsibilities? | Split use case, facade, or module by ownership |
| Rising transitive dependencies | Is the module leaking implementations across layers? | Encapsulation, ports, or adapters |
| High transitive dependents | Do many consumers rely on a volatile contract? | Stabilize/version API, compatibility tests |
| Large dependency depth | Do intermediate chains make tracing hard? | Shorten hops, clarify ownership or boundaries |
| Large SCC | Are there circular dependencies among modules? | Invert dependencies, extract contracts, or align bounded contexts |
| High co-change and breakage | Does the contract change often or do consumers depend too deeply? | Contract review, consumer-driven tests, information hiding |
| High blast radius on critical module | Can failures propagate to critical flows? | Reduce shared resources, bulkheads, or fallbacks |

Do not refactor merely to reduce a number. For example, adding an interface for every edge can increase the number of modules and abstractions without reducing contract exposure. Choose changes that reduce reasons to modify components simultaneously.

## 20. Tracking Trends Instead of Chasing Absolute Thresholds

A module with 12 transitive dependencies is not necessarily worse than one with 5 dependencies. Scale, role, and contract stability differ. Trends are generally more useful than a one-size-fits-all threshold.

Track over time:

- Whether transitive dependency count rises or falls after each refactoring round.
- Whether the number of transitive consumers of a public contract grows rapidly.
- Whether the number of modules in large SCCs decreases.
- Whether the rate of provider changes forcing consumer edits drops.
- Whether downstream build/test failures after contract changes decline.
- Whether time to complete cross-module changes shortens.

Compare within the same scope and collection method. If you change analysis tools or node units, note it because trends may shift due to measurement changes rather than architecture.

## 21. Common Limitations and Biases

A dependency graph is a model, not a perfect replica of system behavior:

- Reflection, dynamic dependency injection, plugins, service discovery, and runtime configuration can hide edges.
- Shared databases or file schemas can create coupling without a call edge.
- Optional dependencies do not carry the same risk as mandatory dependencies.
- A consumer may use only a small slice of a public API; counting nodes does not show which slice is used.
- Generated code or framework wiring can make the graph larger than its design significance.
- Co-change can stem from a large feature, migration, or shared refactoring rather than a direct dependency.
- A stable, well-encapsulated dependency can be low risk even if it sits deep in the closure.

To avoid false conclusions, combine multiple sources, mark confidence for each edge, and verify via code review or tracing. Do not use transitive counts as a sole yardstick to rank teams or architectural quality.

## 22. Anti-Patterns When Using Coupling Metrics

**Treating all transitive dependencies equally:** an internal data type and a public API do not have the same exposure level. Classify edges and contracts.

**Confusing transitive dependency with transitive impact:** a module may sit in the closure without using the changing part of the contract. Verify actual usage and semantics.

**Counting paths instead of consumers:** a module having multiple routes to the same consumer does not mean it has multiple distinct consumers. Report node counts and path counts separately.

**Ignoring edge direction:** without agreeing on what `A → B` means, fan-in/fan-out and impact sets can be inverted.

**Ignoring cycles:** reachability algorithms can loop or depth becomes meaningless without handling SCCs/`visited`.

**Treating co-change as causality:** two modules edited together may be driven by one large feature. Combine dependency graphs with history reviews.

**Optimizing metrics instead of reducing real coupling:** adding abstractions or moving code purely to lower fan-out can complicate the architecture. Focus on contract exposure and cost of change.

**Omitting data source and timestamp:** stale graphs or missing runtime edges make reports untrustworthy. Record provenance, snapshot, and coverage.

## 23. Self-Assessment Checklist

When measuring transitive dependencies and change propagation, confirm:

- [ ] Analysis unit and repository/service scope are defined.
- [ ] Edge direction `consumer → dependency` is explicitly stated.
- [ ] Direct dependencies and transitive dependencies are reported separately.
- [ ] Nodes are counted only once in reachability sets.
- [ ] Transitive dependents are computed using the reversed graph.
- [ ] Fan-in, fan-out, depth, and cycles/SCCs are interpreted properly.
- [ ] Path count is not confused with the number of impacted modules.
- [ ] Compile-time, runtime, data/schema, and operational edges are distinguished.
- [ ] Contract exposure and actual usage are examined.
- [ ] Co-change history is used as supporting evidence, not treated as causality.
- [ ] Potential blast radius is distinguished from observed change propagation.
- [ ] Critical modules and business impact are weighed when prioritizing.
- [ ] Data sources, snapshot, and coverage limitations are documented.
- [ ] Metrics lead to verifiable design or testing decisions.
- [ ] Trends are compared over time using the same measurement method.

## 24. Conclusion

Transitive dependencies reveal how broad a dependency network a module sits in; reverse-direction analysis reveals which modules may be affected when a component changes. Fan-in, fan-out, reachability, depth, cycles, and instability offer different angles. No single metric accurately predicts where a change will propagate.

To evaluate change propagation, combine static graphs with contract exposure, runtime data, and co-change history. Distinguish the scope that could potentially be affected from the modules that actually need edits; examine the criticality and semantics of each edge. Use the findings to stabilize public contracts, strengthen encapsulation, eliminate circular dependencies, and improve boundary testing. The goal is to reduce the number of changes requiring simultaneous coordination and make impact radii more predictable.
