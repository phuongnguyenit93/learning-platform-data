# Choosing Between an Abstract Class, Interface, or Concrete Class Based on Behavior-Sharing Needs

## The Design Decision on the Abstraction Side

In the **Bridge** pattern, the abstraction side describes the behaviors that the client uses and holds a reference to the implementation side. When designing this side in Java, we usually weigh three options: `interface`, `abstract class`, or a `concrete class`. Each option serves a different need for contract, state, and shared behavior.

There is no rule that every Bridge must use an `abstract class`. The classic structure typically illustrates `Abstraction` as an abstract class because that class holds the `Implementor` reference and provides shared behavior. In another design, an interface may fit better if the abstraction only needs to define a contract. If there is only one stable kind of abstraction, a concrete class may be enough without creating a hierarchy just to make the diagram look like the pattern.

What must be preserved is the boundary between the two dimensions of variation: the abstraction decides behavior at the business level; the implementation carries out the underlying operation. The choice of Java type must help maintain that boundary rather than coupling the two sides to each other's concrete classes.

After this lesson, you will be able to:

- Distinguish contract, state, and shared behavior within an abstraction.
- Choose an interface when a flexible contract is needed, an abstract class when state or execution code needs to be shared, and a concrete class when no variant hierarchy is required.
- Combine an interface with an abstract class when you want a stable public API and an optional base class.
- Evaluate the impact of single inheritance, composition, extensibility, and testability.
- Avoid creating abstract classes or interfaces that add no design value.

## Three Questions Before Choosing a Type

Analyze the requirements using three questions in order:

1. **What does the client need to know?** If the client only needs to invoke a stable set of operations, an interface usually expresses the contract cleanly.
2. **What state or common workflow do the abstractions share?** If multiple variants need to hold the same `Implementor` reference, perform identical input validation, or execute the same portion of an algorithm, an abstract class can centralize the shared part.
3. **Are multiple abstraction variants truly needed?** If there is only one stable behavior type and no reason to extend along this dimension, a concrete class may be simpler and easier to understand.

Do not choose a type solely by the number of methods. An interface can have many methods and still only describe a contract; an abstract class can have just one abstract method and still be necessary because it manages shared state and protects invariants.

## Interface: Prefer a Contract When Shared State Is Not Needed

An `interface` fits well when abstractions may have different inheritance origins yet need to provide the same capability to the client. An interface describes **what an object can do**; it does not hold per-instance state and has no constructor.

In Bridge, an interface can be used as the abstraction when:

- The client only needs a contract such as `draw()`, `render()`, or `send()`.
- Implementing classes do not need to share fields or initialization logic.
- Abstraction classes already extend another class, and Java does not allow them to extend an additional abstract class.
- Multiple object types need to participate in the same contract without forcing them into one inheritance tree.

For example, the `Drawable` abstraction can be an interface. Each shape class holds a `Renderer` and delegates `draw()` to its corresponding implementor:

```java
interface Renderer {
    String renderCircle(int radius);
    String renderRectangle(int width, int height);
}

interface Drawable {
    String draw();
}

final class Circle implements Drawable {
    private final Renderer renderer;
    private final int radius;

    Circle(Renderer renderer, int radius) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer.renderCircle(radius);
    }
}

final class Rectangle implements Drawable {
    private final Renderer renderer;
    private final int width;
    private final int height;

    Rectangle(Renderer renderer, int width, int height) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer.renderRectangle(width, height);
    }
}
```

`Circle` and `Rectangle` both implement `Drawable`, without being forced to inherit from the same base class. They connect to the implementation via composition. The client can work with `Drawable` without knowing which shape or renderer is being used.

The trade-off is that each class holds `Renderer`, checks for null, and enforces common rules on its own. If those parts start repeating across many abstractions, an abstract class can help centralize them.

An interface can have `default` methods to provide default behavior that does not depend on instance state. However, default methods should not be used mechanically as a replacement for an abstract class when fields, constructors, invariants, or template methods are needed. An interface cannot store a per-instance `Renderer` reference.

## Abstract Class: Share State and Common Workflows

An `abstract class` fits when abstraction variants genuinely share part of their implementation. The base class can hold `Implementor`, validate inputs, provide helper methods, or define a standard workflow that subclasses complete at designated steps.

In Bridge, this is often the natural choice when:

- Every abstraction needs to hold the same reference to `Implementor`.
- There are shared initialization rules or invariants, such as disallowing a `null` bridge reference.
- There is shared logic that should be implemented once, such as state checks or coordinating steps before and after calling the implementor.
- You want to use `final` to protect the shared algorithm, allowing subclasses to extend only the intended points.

For example, `Shape` holds `Renderer` and provides a protected accessor method. `Circle` and `Rectangle` only need to supply their own data and call the right renderer operation:

```java
import java.util.Objects;

interface Renderer {
    String renderCircle(int radius);
    String renderRectangle(int width, int height);
}

interface Drawable {
    String draw();
}

abstract class Shape implements Drawable {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected final Renderer renderer() {
        return renderer;
    }
}

final class Circle extends Shape {
    private final int radius;

    Circle(Renderer renderer, int radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer().renderCircle(radius);
    }
}

final class Rectangle extends Shape {
    private final int width;
    private final int height;

    Rectangle(Renderer renderer, int width, int height) {
        super(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer().renderRectangle(width, height);
    }
}
```

Here `Shape` is the `Abstraction`; `Circle` and `Rectangle` are the `RefinedAbstraction` classes. `Renderer` is the `Implementor`; classes such as `SvgRenderer` and `AsciiRenderer` are `ConcreteImplementor` classes. The `Renderer` reference is declared `private final`, so every shape receives its implementation through the constructor and cannot end up in an unwired state.

Do not turn an abstract class into a catch-all container. If some abstractions have different rules, leave those parts in the subclasses. If a piece of shared behavior is not genuinely stable, do not force it into the base class just to avoid a few duplicated lines. An oversized base class creates a centralized point of change and forces subclasses to depend on details they do not need.

## Concrete Class: Use When There Is No Abstraction Hierarchy to Extend

A concrete class is a sensible choice when current requirements have only one kind of abstraction and no variant behavior that needs to be extended via inheritance. The class can still hold an `Implementor` interface via composition; using Bridge does not mandate creating an abstract class just to have a box named `Abstraction` in the diagram.

For example, suppose the application only has one kind of circular badge. It needs to output the badge across multiple renderers, but there are no other badge types:

```java
import java.util.Objects;

final class CircleBadge {
    private final Renderer renderer;
    private final int radius;

    CircleBadge(Renderer renderer, int radius) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.radius = radius;
    }

    String draw() {
        return renderer.renderCircle(radius);
    }
}
```

The client can construct `CircleBadge` with `SvgRenderer` or `AsciiRenderer`. The implementation varies independently of the badge class, yet because there are no abstraction variants, a concrete class is sufficient. If `RectangleBadge`, `StarBadge`, and other badge types that share common behavior appear later, an interface or abstract class can be extracted once that need becomes clear.

Distinguish a concrete class for a single abstraction from combined classes for each pair. `CircleBadgeWithSvg` and `CircleBadgeWithAscii` are signs that the implementation dimension is being pulled into the abstraction's class name and structure. That approach causes the number of classes to grow combinatorially and eliminates the benefit of Bridge.

## Comparing and Choosing Based on Sharing Needs

| Criterion | Interface | Abstract class | Concrete class |
| --- | --- | --- | --- |
| Primary purpose | Publish a contract or capability | Share state and execution code across variants | Provide a single, complete, specific behavior |
| Instance fields | No regular instance fields | Can hold state and `Implementor` reference | Can hold state and `Implementor` reference |
| Constructor | No constructor | Has constructor to guard initialization | Has constructor |
| Java inheritance | A class can implement multiple interfaces | A class can extend only one class | A class can extend only one class |
| Shared code | Constants and default/static methods fitting the contract | Fields, helpers, template methods, and shared logic | Only the class's own logic |
| Fits Bridge when | Abstraction only needs a contract or must fit another inheritance tree | Multiple refined abstractions share bridge reference and workflow | Only one stable abstraction exists or no hierarchy is needed |
| Main risk | Cramming default logic into interfaces or duplicating state across classes | Bloated base class, rigid inheritance, and high coupling | Harder to extend if multiple variants with shared behavior appear soon |

Short decision matrix:

| Actual need | Starting choice |
| --- | --- |
| Only need to unify how the client calls; no shared state or logic | `interface` |
| Multiple abstractions must hold the same `Implementor` and share rules | `abstract class` |
| Single abstraction, stable behavior, no hierarchy needed | `concrete class` |
| Need a broad interface API while offering optional shared code | `interface` combined with an abstract base class |

## Combining an Interface and an Abstract Class

You do not strictly have to pick only one or the other. A flexible organization is to publish an interface as the type clients depend on, and then provide an abstract class as a convenience base class for refined abstractions to extend when they need to share state and behavior.

```java
interface Drawable {
    String draw();
}

abstract class AbstractShape implements Drawable {
    private final Renderer renderer;

    protected AbstractShape(Renderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    protected final Renderer renderer() {
        return renderer;
    }
}

final class Circle extends AbstractShape {
    private final int radius;

    Circle(Renderer renderer, int radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer().renderCircle(radius);
    }
}
```

The client can accept `Drawable` without depending on `AbstractShape`. If another class already extends a framework base class, it can still implement `Drawable` directly and manage its own renderer reference. This keeps the contract open and lets the abstract class be reused without turning it into a mandatory requirement for every implementation.

## Decision Process in a Bridge Design

Walk through these steps before creating a class hierarchy:

1. **Identify the behavior the client needs.** Write down the public operations and data types the client is allowed to see. These are usually candidates for an interface.
2. **Look for shared state.** Check whether abstractions all need to hold a bridge reference, configuration, state, or invariants.
3. **Look for stable logic that can be shared.** Distinguish genuinely shared logic from temporarily duplicated code. Put only logic with the same semantics into the base class.
4. **Count meaningful abstraction variants.** If there is only one type, start with a concrete class. If multiple types need the same contract without shared state, use an interface. If they share state or workflows, consider an abstract class.
5. **Check single-inheritance limits.** If abstraction classes must extend another framework class, prefer an interface and composition to avoid inheritance-tree conflicts.
6. **Check the implementation dimension.** The abstraction should depend only on `Implementor`; do not store or check concrete implementations like `SvgRenderer` in business logic.
7. **Trial-add variants.** Imagine adding one refined abstraction and one concrete implementor. If you have to create a class for each pair, re-examine the boundary.

## Signs of the Wrong Choice

| Sign | Possible issue | Corrective direction |
| --- | --- | --- |
| Creating an abstract class with only one subclass and no shared state or logic | Adds an inheritance layer without sharing responsibility | Use an interface or a concrete class if there are no variants to extend. |
| Using an interface only to simulate fields via getters/setters | Contract is turned into an indirect state holder | Use an abstract class or composition with a separate state object. |
| Abstract class contains many methods some subclasses do not need | Subclasses must implement empty methods or throw exceptions | Split interfaces by capability or break down the base class. |
| Subclasses access many `protected` fields of the base class | Invariants can be broken from subclasses; base class changes ripple outward | Prefer `private` fields and expose narrow, purposeful protected methods. |
| Client depends directly on `ConcreteAbstraction` even though it only needs the contract | Client is locked to a specific implementation type | Declare variables and parameters using the appropriate interface or base abstraction. |
| Creating a separate class for each abstraction and implementation pair | Number of classes grows as the product of the two dimensions | Hold the bridge reference in the abstraction and concrete implementors behind an interface. |

## Testing the Abstraction Choice

Testing does more than confirm drawing or sending output. It also helps protect the contract the client relies on.

- **Test through the public type:** invoke behavior through `Drawable` or the public abstraction type to verify the client does not need to know the concrete class.
- **Contract tests:** run the same test suite against every applicable refined abstraction to verify they honor preconditions, postconditions, and shared error handling.
- **Composition tests:** pass different `Renderer` instances into the same abstraction and verify behavior is delegated to the wired implementation.
- **Invariant tests:** ensure the constructor rejects `null` for the bridge reference and rejects invalid data according to domain rules.
- **Extensibility tests:** add a new abstraction or a new implementation in a test fixture to check whether existing classes require per-pair modifications.

If combining an interface with an abstract class, test both a class extending the base class and a class implementing only the interface. That way, the public API is truly independent of the convenience base class choice.

## Design Conclusion

Choose an `interface` when what needs to be shared is a contract; choose an `abstract class` when abstractions share state or a common execution workflow; choose a `concrete class` when there is only one stable abstraction and no reason yet to build a hierarchy. You can combine an interface with an abstract class to separate the public API from shared code.

In Bridge, this decision helps the abstraction side stay true to its role: representing the behavior the client needs and using the implementor through a stable contract. When sharing needs are clearly identified, the design avoids both extremes: creating unnecessary inheritance and duplicating state or logic that makes variants hard to evolve independently.
