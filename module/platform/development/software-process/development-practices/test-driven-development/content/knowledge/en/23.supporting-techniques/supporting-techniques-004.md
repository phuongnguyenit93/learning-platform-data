# Using Metamorphic Testing When Direct Expected Results Are Hard to Determine

For some programs, we know the inputs but find it hard to compute the exact expected output in advance. This is common in optimization algorithms, big data processing, simulations, text analysis, image processing, machine learning models, or multi-step computational systems. If we only write tests that call the program and check that the result is not `null`, the test suite verifies almost nothing about result quality.

**Metamorphic testing** partially solves this difficulty by checking relationships between the outputs of multiple related inputs. Instead of needing to know the exact output for every individual input, we define an input transformation under which, by contract, the output must remain unchanged or change according to a known rule.

For example, when testing a shortest-path algorithm, it may be impractical to list the optimal path in advance for every graph. However, we know that adding an edge connecting two vertices completely disconnected from the current graph must not alter the shortest distance between the two vertices under consideration. We can verify this relationship without knowing the exact distance beforehand.

In Test-Driven Development (TDD), metamorphic testing provides a relationship-based oracle (a standard for determining expected results). It complements example-based testing: concrete examples protect known outcomes, while metamorphic relations check broader rules when exact outputs are difficult to determine.

## The Oracle Problem and the Idea Behind Metamorphic Testing

A typical test requires:

- A concrete input.
- An independently determined expected result.
- An assertion comparing the actual result with the expected result.

Difficulty arises when there is no simple or reliable way to compute the expected result. For instance, a work-schedule optimizer may evaluate thousands of constraints. We might know the output schedule must be valid and low-cost, yet writing a second algorithm to compute the optimal schedule ourselves could be expensive and prone to repeating the same bugs.

Metamorphic testing does not require knowing every exact output. It needs a **metamorphic relation** that must hold between the source input, the transformed input, and their corresponding outputs.

A metamorphic process consists of four parts:

1. **Source input** (x): the data fed into the system.
2. **Transformation** (T): creates a new input (T(x)) having a known relationship to (x).
3. **Corresponding outputs**: run the same function on (x) and (T(x)), yielding (f(x)) and (f(T(x))).
4. **Expected relation** (R): specifies that the two outputs must be equal, symmetric, proportional, monotonic, or satisfy another condition.

<escape>R(f(x), f(T(x))) = true</escape>

This is a relational oracle. It does not claim that any output is valid on its own; it states that if the system handles two inputs with a defined relationship correctly, the outputs must obey that rule.

## Terms to Distinguish

| Term | Meaning | Example |
|---|---|---|
| Source input | Initial data used to run the system. | A graph with routes between A, B, C, and D. |
| Follow-up input | Input created from the source input via a transformation. | The original graph with a disconnected component added. |
| Transformation | Rule for generating the follow-up input. | Adding an edge not connected to the vertices under test. |
| Metamorphic relation | Condition that must hold between the outputs. | The shortest distance from A to D remains unchanged. |
| Relational oracle | Assertion verifying the relation between outputs. | `assertEquals(distanceBefore, distanceAfter)`. |
| Counterexample | Input that causes the expected relation to be violated. | Adding a disconnected edge changes the A–D distance. |

A transformation is meaningful only when it preserves the conditions on which the relation relies. If changing the input alters the nature of the problem, the relation may no longer hold. Therefore, state the assumptions and applicability domain of each relation clearly.

## Common Types of Metamorphic Relations

### Invariance Relations

A transformation changes the representation without changing the business meaning, so the output must remain the same.

Examples:

- Reversing the order of edges in a graph does not change the shortest-path distance.
- Permuting order lines does not change the order total if the calculation does not depend on order.
- Adding extra whitespace to a query does not change search results if the contract specifies whitespace normalization.
- Changing property order in JSON does not change the parsed object.

### Symmetry Relations

Swapping two inputs in a symmetric operation must preserve the result or invert it according to a known rule.

For example, for distance in an undirected graph:

[
d(A,B) = d(B,A)
]

This relation does not apply to directed graphs, routes with one-way rules, or direction-dependent costs.

### Scaling Relations

Transforming inputs by a known factor causes the output to change by the same factor or a deterministic formula.

For example, if all edge weights of a graph are multiplied by a positive integer (k), the shortest-path distance must also be multiplied by (k), provided there is no overflow and every weight is scaled consistently.

### Monotonicity Relations

Changing the input in a particular direction must not cause the result to move in the opposite direction.

Examples:

- Adding a constraint to an optimization problem cannot expand the feasible solution space.
- Increasing the maximum cost limit cannot shrink the set of accepted solutions if other conditions stay constant.
- Adding an edge to a graph with non-negative weights cannot increase the shortest distance between two vertices.

### Idempotence Relations

Applying the same normalization a second time does not alter the first result:

[
N(N(x)) = N(x)
]

Examples include string normalization, identifier normalization, or sorting data by a deterministic rule. Use this relation only when the contract actually requires normalized output to be in canonical form.

### Round-Trip Relations

A conversion operation and its inverse must restore the original data or an equivalent canonical form:

[
decode(encode(x)) = x
]

This relation suits serializers/deserializers, encoders/decoders, or lossless format conversions within the supported domain. If the conversion performs normalization, compare against the specified canonical form rather than demanding verbatim recovery.

## End-to-End Example: Testing a Shortest-Path Algorithm

Suppose an application needs to find the shortest distance between two locations in a road network. The graph is undirected and every edge has a positive weight. The algorithm might be Dijkstra's or another implementation; the test does not need to know the internal algorithm.

The source graph has the edges:

| Edge | Cost |
|---|---:|
| A–B | 4 |
| B–D | 6 |
| A–C | 3 |
| C–D | 9 |

Path A–B–D has cost 10, while A–C–D has cost 12. For this small example, we know the result is 10. However, for a large graph with thousands of vertices and many edges, manually computing expected results for every case would be very hard.

We can define the following relations:

| Graph Transformation | Expected Relation for A–D Distance |
|---|---|
| Add an edge between two new vertices X and Y, disconnected from the source graph. | Unchanged. |
| Add a direct edge A–D with cost greater than the current distance. | Unchanged. |
| Multiply all weights by 3. | Distance is also multiplied by 3. |
| Reverse the edge list order. | Unchanged. |
| Swap source and destination in an undirected graph. | Unchanged. |

These relations let us test many variants of the same problem without manually computing the optimal path for every graph.

## Data Model and API in Java

The examples use Java 17 and JUnit 5. `RoutePlanner` is the production component under test. The graph types below describe test data and input transformations.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.OptionalLong;

record WeightedEdge(String from, String to, long cost) {
    WeightedEdge {
        if (from == null || to == null || from.equals(to) || cost <= 0) {
            throw new IllegalArgumentException("Invalid edge");
        }
    }
}

record WeightedGraph(List<WeightedEdge> edges) {
    WeightedGraph {
        edges = List.copyOf(edges);
    }

    WeightedGraph withEdge(WeightedEdge edge) {
        List<WeightedEdge> changed = new ArrayList<>(edges);
        changed.add(edge);
        return new WeightedGraph(changed);
    }

    WeightedGraph withAllCostsMultipliedBy(long factor) {
        if (factor <= 0) {
            throw new IllegalArgumentException("Factor must be positive");
        }
        return new WeightedGraph(edges.stream()
                .map(edge -> new WeightedEdge(
                        edge.from(), edge.to(), Math.multiplyExact(edge.cost(), factor)
                ))
                .toList());
    }

    WeightedGraph withReversedEdgeOrder() {
        List<WeightedEdge> changed = new ArrayList<>(edges);
        Collections.reverse(changed);
        return new WeightedGraph(changed);
    }
}

interface RoutePlanner {
    OptionalLong shortestDistance(
            WeightedGraph graph,
            String source,
            String destination
    );
}
```

The example contract assumes an undirected graph, positive weights, and the minimum distance as the result. `OptionalLong.empty()` can represent no path. In a real product, data types and policies for non-existent vertices should be defined in the API.

## Writing an Example-Based Anchor Test

Before testing relations, keep a small example with a known expected result. It confirms that the fixture and API work on an easy-to-understand case:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class RoutePlannerMetamorphicTest {
    private final RoutePlanner planner = new DijkstraRoutePlanner();

    private WeightedGraph baseGraph() {
        return new WeightedGraph(List.of(
                new WeightedEdge("A", "B", 4),
                new WeightedEdge("B", "D", 6),
                new WeightedEdge("A", "C", 3),
                new WeightedEdge("C", "D", 9)
        ));
    }

    @Test
    void findsKnownShortestDistanceForSmallGraph() {
        assertEquals(
                10L,
                planner.shortestDistance(baseGraph(), "A", "D").orElseThrow()
        );
    }
}
```

This test is a concrete oracle. It is not enough to verify every graph, yet it establishes an independent and easy-to-diagnose anchor check. Subsequent metamorphic tests add general relations.

## Testing Invariance When Adding a Disconnected Component

If we add two new vertices connected only to each other, they create no new path between A and D. The distance must stay unchanged:

```java
@Test
void addingDisconnectedComponentDoesNotChangeExistingDistance() {
    WeightedGraph original = baseGraph();
    WeightedGraph transformed = original.withEdge(
            new WeightedEdge("X", "Y", 2)
    );

    long before = planner.shortestDistance(original, "A", "D").orElseThrow();
    long after = planner.shortestDistance(transformed, "A", "D").orElseThrow();

    assertEquals(before, after);
}
```

The test does not need to hard-code the distance 10 again. It checks the relationship between two runs. If the algorithm accidentally depends on vertex ordering, edge count, or data structure layout, the transformation can expose the bug.

An important assumption is that X and Y are completely new and have no edges connecting them to vertices in the source graph. If the transformation accidentally connects X to B, it is no longer a disconnected component and this invariance relation does not apply.

## Testing the Relation When Adding an Edge Worse Than the Existing Path

If we add a direct edge A–D with a cost higher than the current shortest distance, the new edge cannot improve the result. The optimal distance must remain unchanged:

```java
@Test
void addingMoreExpensiveDirectEdgeDoesNotChangeShortestDistance() {
    WeightedGraph original = baseGraph();
    long before = planner.shortestDistance(original, "A", "D").orElseThrow();

    WeightedGraph transformed = original.withEdge(
            new WeightedEdge("A", "D", before + 5)
    );
    long after = planner.shortestDistance(transformed, "A", "D").orElseThrow();

    assertEquals(before, after);
}
```

This relation verifies that the algorithm does not pick a more expensive path than the one already available. If the new edge had a lower cost, the result could decrease and this invariance test would no longer hold. Therefore, the edge cost is derived from the original distance rather than using an arbitrary constant that might be lower than the existing path.

## Testing Scaling Relations

When every weight is multiplied by the same positive factor, the relative ordering of path costs does not change. The optimal path remains optimal, and its total cost is multiplied by that factor:

```java
@Test
void multiplyingEveryEdgeCostScalesShortestDistance() {
    WeightedGraph original = baseGraph();
    long factor = 3;
    WeightedGraph transformed = original.withAllCostsMultipliedBy(factor);

    long before = planner.shortestDistance(original, "A", "D").orElseThrow();
    long after = planner.shortestDistance(transformed, "A", "D").orElseThrow();

    assertEquals(Math.multiplyExact(before, factor), after);
}
```

The transformation uses `Math.multiplyExact` to avoid silently overflowing in the fixture. With floating-point types, define an absolute or relative tolerance appropriate to numerical precision error. Never use a delta so large that it masks algorithmic bugs.

## Testing Invariance to Data Ordering

If the edge list is merely a graph representation and declaration order carries no meaning, reversing the edge order must not alter the distance:

```java
@Test
void reversingEdgeInsertionOrderDoesNotChangeDistance() {
    WeightedGraph original = baseGraph();
    WeightedGraph transformed = original.withReversedEdgeOrder();

    long before = planner.shortestDistance(original, "A", "D").orElseThrow();
    long after = planner.shortestDistance(transformed, "A", "D").orElseThrow();

    assertEquals(before, after);
}
```

If the implementation yields a different result merely because edges were declared in another order, the algorithm may depend on representation details rather than graph structure. However, for a problem where input order represents a real business priority, this relation does not hold and should not be applied.

## Testing Symmetry in Undirected Graphs

In an undirected graph, any path from A to D can be traversed in reverse from D to A with the same total weight. Therefore:

```java
@Test
void shortestDistanceIsSymmetricForUndirectedGraph() {
    WeightedGraph graph = baseGraph();

    long forward = planner.shortestDistance(graph, "A", "D").orElseThrow();
    long backward = planner.shortestDistance(graph, "D", "A").orElseThrow();

    assertEquals(forward, backward);
}
```

This is another metamorphic relation because the transformation swaps source and destination. Do not apply this test to directed graphs or cases where outbound and return costs differ.

## Organizing Relations in a Test Suite

The tests above verify independent relations. A complete test class might look like:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class RoutePlannerMetamorphicTest {
    private final RoutePlanner planner = new DijkstraRoutePlanner();

    private WeightedGraph baseGraph() {
        return new WeightedGraph(List.of(
                new WeightedEdge("A", "B", 4),
                new WeightedEdge("B", "D", 6),
                new WeightedEdge("A", "C", 3),
                new WeightedEdge("C", "D", 9)
        ));
    }

    @Test
    void addingDisconnectedComponentPreservesDistance() {
        WeightedGraph graph = baseGraph();
        long expectedRelation = planner.shortestDistance(graph, "A", "D").orElseThrow();
        WeightedGraph changed = graph.withEdge(new WeightedEdge("X", "Y", 2));

        assertEquals(
                expectedRelation,
                planner.shortestDistance(changed, "A", "D").orElseThrow()
        );
    }

    @Test
    void scalingAllCostsScalesDistance() {
        WeightedGraph graph = baseGraph();
        long factor = 3;

        long original = planner.shortestDistance(graph, "A", "D").orElseThrow();
        long transformed = planner.shortestDistance(
                graph.withAllCostsMultipliedBy(factor), "A", "D"
        ).orElseThrow();

        assertEquals(original * factor, transformed);
    }

    @Test
    void edgeOrderDoesNotAffectDistance() {
        WeightedGraph graph = baseGraph();

        long original = planner.shortestDistance(graph, "A", "D").orElseThrow();
        long transformed = planner.shortestDistance(
                graph.withReversedEdgeOrder(), "A", "D"
        ).orElseThrow();

        assertEquals(original, transformed);
    }
}
```

This code illustrates relational assertions; in a project, you can group tests under shared fixtures or split them by relation category. Avoid creating one giant test with multiple chained transformations, because on failure it becomes hard to tell which relation was violated.

## Combining Metamorphic Testing with Property-Based Testing

*Property-based testing* generates many inputs. Metamorphic testing defines the relation between the source input and follow-up input. Both techniques can be combined: a generator creates a valid graph, then a defined transformation is applied and the relationship between the two results is asserted.

Conceptual example:

```java
@Property
void addingDisconnectedEdgesPreservesShortestDistance(
        @ForAll("connectedGraphs") WeightedGraph graph,
        @ForAll("positiveCosts") long extraCost
) {
    String source = "A";
    String destination = "D";

    long original = planner.shortestDistance(graph, source, destination)
            .orElseThrow();
    WeightedGraph transformed = graph.withEdge(
            new WeightedEdge("NEW-1", "NEW-2", extraCost)
    );
    long after = planner.shortestDistance(transformed, source, destination)
            .orElseThrow();

    assertEquals(original, after);
}
```

The `connectedGraphs` generator must ensure A and D exist and have a path between them; `NEW-1` and `NEW-2` must be new vertices not present in the graph. The `positiveCosts` generator produces only positive weights. If the generator fails to guarantee these conditions, the test may fail because the data falls outside the domain assumed by the relation.

Property-based testing answers "how many inputs are explored and how are they generated?". Metamorphic testing answers "when transforming the input this way, what must the relation between the outputs be?". Using both expands case coverage while maintaining a clear relational oracle.

## Metamorphic Examples in Other Domains

### Text Search

If the contract specifies case-insensitive search and whitespace normalization, queries `"red shoes"`, `"RED SHOES"`, and `"  red   shoes  "` must return the same result set and ranking order. The transformation changes casing or whitespace; the relation is an unchanged result.

Do not apply this relation if search is case-sensitive, supports whitespace-meaningful syntax, or treats punctuation as query operators. The transformation must match the search specification.

### Image Processing

An image recognition system might be required to preserve the predicted label when an image undergoes very slight brightness adjustment or compression within supported quality bounds. The relation could be that the primary label stays unchanged, or that label probability stays within a specified delta.

Do not assume every rotation, crop, color shift, or resize must preserve results. A transformation might destroy critical information, alter the object, or change image semantics. Define the data class, transformation intensity, and acceptable discrepancy clearly.

### Numerical Analysis

If a function computes an arithmetic mean, permuting element order must not change the mathematical result. In floating-point implementations, addition order can cause different rounding errors; the relation should use an appropriate tolerance or a numeric type with specified precision.

### Data Normalization and Conversion

If an address or product-code normalizer is defined as idempotent, normalizing twice must give the same result as normalizing once. If serializing and deserializing an object is lossless, the result must be equivalent to the original object across all contract fields.

### Optimization Algorithms

If an optimization problem is solved with the same constraints while adding a variable that participates in neither the objective nor any constraint, the optimal value must remain unchanged. If a constraint is added, the feasible solution set can only stay the same or shrink. Such relations require clearly assuming the new variable does not affect the solution domain or objective function.

## How to Choose the Right Metamorphic Relations

Do not invent a transformation and automatically assume the result must remain unchanged. Start from the contract and business domain laws.

A good relation has these characteristics:

- **Well-grounded:** derived from a confirmed rule, mathematical law, or property of the data domain.
- **Explicit assumptions:** describes the conditions the transformation must preserve.
- **Testable:** the relationship between outputs is expressed via concrete assertions.
- **Sufficiently sensitive:** capable of detecting significant implementation bugs.
- **Non-tautological:** does not reuse the same algorithm to compute the expected result.
- **Scoped:** does not assert more broadly than what the contract guarantees.

For instance, "adding an edge to a graph does not increase the shortest distance" holds only when the new edge is added to the graph rather than replacing or removing existing edges, and all weights are valid. If the new edge has a negative weight, the algorithm or problem definition may no longer satisfy the initial assumptions.

An overly weak relation can also let bugs slip through. If you only assert "the result is still a positive number", many wrong distances pass. Use exact relations such as "unchanged" or "scaled by factor k" whenever the contract permits.

## Limitations and Risks of Metamorphic Testing

Metamorphic testing does not automatically guarantee correctness. It shifts the problem from determining each individual expected result to defining valid relations across multiple runs. If a relation is wrong or its assumptions are not maintained, the test may report false failures or accept real bugs.

Risks to watch for:

- **Invalid relation:** e.g., applying symmetry to a directed graph.
- **Transformation breaks valid domain:** produces inputs the system has no obligation to support.
- **Overly weak relation:** many wrong results still satisfy the condition.
- **Shared bug across both runs:** the same bug produces two wrong results that still satisfy the relation.
- **Hard-to-reproduce random data:** failing to save the seed or both the source and transformed inputs.
- **Numerical error:** comparing floating-point values with exact equality can cause flaky tests.
- **Side effects between runs:** the first run mutates shared state, making the second run no longer independent.

Therefore, combine metamorphic relations with a few examples having known expected results, independent invariant checks, integration tests at key boundaries, and saving failing data. For stateful systems, create fresh fixtures or reset state between runs so relations are not affected by execution history.

## Comparison with Related Testing Techniques

| Technique | Oracle or Evaluation Method | Key Difference |
|---|---|---|
| Example-based testing | Compares output against a specific expected value. | Requires knowing the right answer for each example. |
| Property-based testing | Checks properties across many generated inputs. | Focuses on rules for individual inputs or data values. |
| Metamorphic testing | Checks relations between outputs of source and transformed inputs. | Useful when individual exact outputs are hard to determine. |
| Differential testing | Compares multiple implementations or versions on the same input. | Needs a reference implementation or multiple systems to compare. |
| Model-based testing | Compares behavior against an independent model or state machine. | Focuses on action sequences and state transitions. |

Techniques can be combined. For example, property-based testing generates graphs; metamorphic testing transforms each graph; differential testing compares two pathfinding algorithms; example-based testing retains a few small graphs with known expected results.

## TDD Workflow with Metamorphic Testing

1. **Identify behavior lacking a direct expected result.** Describe the feature and why computing expected values for every input is impractical.
2. **Find domain laws.** Identify invariance, symmetry, scaling, monotonicity, idempotence, or round-trip rules if applicable.
3. **Lock down assumptions.** Explicitly note data types, limits, conditions, and cases where the relation applies.
4. **Choose a source input.** Use a readable and reproducible fixture.
5. **Define the transformation.** Create a follow-up input changing only the targeted factor.
6. **Write relational assertions.** Compare the source output with the transformed output, using suitable tolerances or comparison rules.
7. **Run Red.** Confirm the test fails when the relation is not yet properly implemented or when introducing a simulated fault.
8. **Implement and run Green.** Make the relation hold across the valid data domain.
9. **Expand with generators.** Once the relation is clear, generate many source inputs and transformations for broader coverage.
10. **Analyze counterexamples.** Save the source input, transformed input, seed, and both outputs; determine whether the bug is in the product, transformation, or assumptions.
11. **Add regression examples.** Convert the failing case into a concrete test if it has standalone significance.
12. **Refactor and re-verify.** Preserve the relation and run both example tests and metamorphic tests.

```mermaid
flowchart TD
    A[Select feature lacking direct expected output] --> B[Identify domain laws]
    B --> C[Lock down assumptions and scope]
    C --> D[Create source input]
    D --> E[Apply transformation]
    E --> F[Run both inputs through system]
    F --> G[Check relation between both outputs]
    G --> H{Relation violated?}
    H -->|Yes| I[Save counterexample and investigate]
    I --> J[Fix product or adjust relation with justification]
    J --> G
    H -->|No| K[Expand with generators and add regression examples]
    K --> L[Refactor and rerun]
```

## Common Mistakes

- **Assuming metamorphic testing needs no oracle:** a well-grounded relational oracle is still required. Write the expected rule clearly before creating the test.
- **Choosing arbitrary transformations:** a transformation may change semantics so the relation no longer holds. Define preservation conditions.
- **Mechanically checking only whether two results differ or match:** the relation must express the exact specified change, not always equality.
- **Neglecting concrete expected results:** a relation can hold even when both outputs are wrong. Keep a few examples with known results.
- **Repeating the same logic in tests:** computing expected values with a similar algorithm can replicate bugs. Use independent relations or another reference source.
- **Not recording seeds and source data:** counterexamples cannot be reproduced. Save the source input, transformed input, and both outputs.
- **Comparing floating-point numbers with absolute equality:** rounding errors can cause unnecessary failures. Choose tolerance per the contract.
- **Using relations out of scope:** symmetry does not hold for directed graphs; monotonicity may fail when fixed fees or caps exist. State assumptions explicitly.
- **Creating metamorphic tests with side effects:** the first run mutates state for the next run. Isolate fixtures or reset state.
- **Using too many obscure relations:** tests become hard to maintain. Prioritize high-value relations, clear names, and concise assertions.

## Metamorphic Testing Review Checklist

- [ ] The selected feature genuinely lacks easy direct expected results or has a large input domain.
- [ ] Metamorphic relations derive from the contract, mathematical laws, or verified domain knowledge.
- [ ] Both source and follow-up inputs belong to the valid domain.
- [ ] The transformation changes only the described factor and preserves required assumptions.
- [ ] Relationships between outputs are expressed via concrete assertions.
- [ ] The relation is tight enough to catch significant bugs rather than checking overly broad conditions.
- [ ] Some example-based tests with known expected results exist as independent anchors.
- [ ] Floating-point comparisons use appropriate tolerance where needed.
- [ ] State and resources are isolated between runs.
- [ ] Seeds, source inputs, transformed inputs, and counterexamples are saved on failure.
- [ ] Relations do not depend on internal implementation details of the system under test.
- [ ] Complementary integration or differential tests cover critical boundaries.

Metamorphic testing helps verify systems whose exact outputs are hard to determine by exploiting known relationships across multiple runs. When transformations preserve assumptions, relational oracles can uncover bugs that isolated examples miss. Combining anchor example tests, generators to broaden inputs, and well-grounded metamorphic relations enables TDD to test deeper without building a second implementation solely to compute expected values.
