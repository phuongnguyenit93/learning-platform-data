# Restricting Access Using Packages and Java Access Levels

An important part of loosely coupled design is controlling what a component is allowed to see and use. If every class, constructor, field, and method is made public, external components can depend on implementation details. When that happens, an internal change easily becomes a contract change, forcing many callers to update along with it.

Java provides the access levels public, protected, package-private (no modifier written), and private. Combining these levels with package organization helps limit the API surface, keep helpers internal, and expose only the capabilities consumers need. A package is therefore not just a namespace for class names; it is also a design boundary for grouping related components and controlling how they collaborate.

In the loose coupling module, use packages and access modifiers to protect implementation decisions. Consumers should depend on a small, stable API; supporting classes, state, and internal algorithms should have the narrowest access scope that meets the need.

## 1. Why Does Access Scope Affect Coupling?

Suppose an order management application has the following classes:

- OrderService coordinates the use case.
- OrderRules validates internal rules.
- OrderRepository saves and reads orders.
- OrderMapper converts between domain objects and ORM entities.
- OrderController receives HTTP requests.

If all classes are public, any package can call OrderRules directly, instantiate OrderMapper, or access details that the team never intended to support as a contract. Over time, many callers may depend on these classes. When you want to replace the ORM, change validation algorithms, or consolidate processing steps, the scope of change expands.

If only OrderService and the data types genuinely needed by consumers are exposed, while OrderRules and helpers are kept package-private, callers can only use the chosen API. The rest of the implementation can be refactored within the package without causing other packages to depend on it directly.

A useful rule of thumb is: **the wider the access level, the more callers can depend on it**. Only widen scope when a consumer genuinely needs it and the contract has been designed to support them.

## 2. Packages as Organizational and Collaboration Boundaries

Packages group related types under a namespace. For example:

~~~text
com.acme.orders
  OrderService.java
  Order.java
  OrderRules.java
  OrderFactory.java

com.acme.orders.web
  OrderController.java

com.acme.orders.persistence
  JpaOrderRepository.java
  OrderMapper.java
~~~

Package names help express responsibilities and avoid class name collisions. However, there is an important rule: **a subpackage is not the same package as its parent package**. com.acme.orders.web and com.acme.orders are two different packages. Package-private members in com.acme.orders are not automatically accessible from com.acme.orders.web.

Packages should be designed around meaningful groups of responsibilities. Within a business module, tightly collaborating classes can be grouped into the same package so they can use package-private components. The public API is placed deliberately. Avoid creating too many tiny packages just so each class has its own folder, or putting the entire application into one giant package where boundaries become unclear.

### Package by Feature vs. Package by Layer

A layered structure might look like this:

~~~text
com.acme.controller
com.acme.service
com.acme.repository
com.acme.mapper
~~~

In that setup, a change in the orders feature may touch multiple shared packages; classes from other features can also access each other's implementations broadly.

A feature-based structure can be clearer:

~~~text
com.acme.orders
  OrderService.java
  Order.java
  OrderRules.java
  OrderRepository.java

com.acme.payments
  PaymentService.java
  Payment.java
  PaymentRules.java
  PaymentRepository.java
~~~

Each package can keep internal collaborators package-private and expose a small API to other features. The exact organization depends on the architecture; what matters is that packages reflect change boundaries and responsibility ownership.

## 3. Java's Four Access Levels

Java has four access levels for class members and constructors:

| Modifier | Same class | Same package | Subclass in another package | Unrelated class in another package |
| --- | --- | --- | --- | --- |
| private | Yes | Not directly | Not directly | No |
| package-private (no modifier) | Yes | Yes | No if different package | No |
| protected | Yes | Yes | Yes, per protected access rules | No |
| public | Yes | Yes | Yes | Yes, if package/module permits access |

This table describes access permissions at the Java language level. For applications using the Java Platform Module System (JPMS), the package must also be exported by the module under the corresponding rules for other modules to access public types.

### private: Open Only Inside the Owning Type

private restricts a field, constructor, method, or nested type to the declaring class according to Java's private access rules. A nested class and its enclosing class can access each other's private members within the same class structure per language rules.

Use private for state and details that are not part of the class contract:

~~~java
public final class Order {
    private final OrderId id;
    private OrderStatus status;

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    private void ensureCanShip() {
        if (status != OrderStatus.PAID) {
            throw new IllegalStateException("Order is not paid");
        }
    }
}

final class OrderRules {
    static void validateLines(List<OrderLine> lines) {
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain a line");
        }
    }
}
~~~

Callers can query status via public methods, but cannot directly assign status or call ensureCanShip(). The class controls how state changes and can add invariants without letting callers arbitrarily break them.

### Package-private: Internal Collaboration Within the Same Package

When no modifier is written, a member has package-private visibility. This is the default access level in Java:

~~~java
package com.acme.orders;

final class OrderRules {
    static void validateCanPlace(PlaceOrderCommand command) {
        if (command.lines().isEmpty()) {
            throw new IllegalArgumentException("Order must contain a line");
        }
    }
}
~~~

OrderRules is only usable from types in the com.acme.orders package. An OrderService in the same package can call it:

~~~java
package com.acme.orders;

public final class OrderService {
    public OrderResult place(PlaceOrderCommand command) {
        OrderRules.validateCanPlace(command);
        // Coordinate the rest of the use case
        return OrderResult.accepted();
    }
}
~~~

A controller in com.acme.orders.web cannot call OrderRules directly. It calls the OrderService API. Thus, package-private creates a collaboration boundary inside the package without forcing helpers to be published as an application-wide API.

Package-private is especially useful for implementation classes, internal factories, validators, helpers, and data types used only within a group of collaborating classes.

### protected: For Same Package and Subclasses

protected allows access from the same package. Outside the package, it allows subclasses to access the protected member through Java's inheritance rules.

Parent class example:

~~~java
package com.acme.library;

public class BaseParser {
    protected void beforeParse() {
        // Extension hook for subclasses
    }
}
~~~

A subclass in another package can call its own protected hook:

~~~java
package com.acme.application;

import com.acme.library.BaseParser;

public final class CsvParser extends BaseParser {
    public void parse() {
        beforeParse();
        // Parse CSV content
    }
}
~~~

The protected rule outside a package has an important restriction: inside subclass code, access through a reference must match the subclass type or one of its subtypes. You cannot treat protected as public just because the caller is in a subclass. For example, a subclass in another package cannot arbitrarily access a protected member of an arbitrary BaseParser object through a variable typed as BaseParser.

~~~java
package com.acme.application;

import com.acme.library.BaseParser;

public final class CsvParser extends BaseParser {
    void inspect(CsvParser other, BaseParser base) {
        other.beforeParse(); // Allowed: reference is typed as CsvParser
        // base.beforeParse(); // Not allowed in another package
    }
}
~~~

Only use protected when designing an extension point for subclasses with a clear contract on how to override it. If inheritance is not intentionally supported, the class can be final and methods can be private or package-private. Overly broad protected access easily binds the parent class to external subclasses and makes internal changes difficult.

### public: API Usable by External Callers

public opens a member or type to callers that have access according to package and module rules:

~~~java
package com.acme.orders;

public final class OrderService {
    public OrderResult place(PlaceOrderCommand command) {
        // Public use case
        return OrderResult.accepted();
    }
}
~~~

OrderService is part of the API that other packages can use. Keep public methods focused on meaningful behavior, stable parameter types, and clear results. Avoid making fields or methods that merely serve an internal implementation step public.

## 4. Access Levels of Top-Level Types

A top-level class or interface in Java can only be public or package-private. A top-level class cannot be declared private or protected.

~~~java
package com.acme.orders;

public final class OrderService {
    // Accessible from other packages if the module permits.
}

final class OrderRules {
    // Used only within package com.acme.orders.
}
~~~

Typically, each .java file has at most one public top-level type, and the file name matches that public type's name. Other package-private top-level types may reside in the same file if it improves readability, though splitting files should be considered for convenient management and searching.

A nested class, nested interface, nested enum, or nested record declared inside another type can use appropriate access levels such as private, protected, package-private, or public. If a nested type is merely an internal detail, it should usually be private static when it does not need to hold a reference to the enclosing instance.

## 5. Constructors Are Also Part of the API

A constructor's access level determines who can create instances. A public class with a package-private constructor can only be instantiated from its package or through a public factory.

For example, restricting Order creation to force all orders through a factory:

~~~java
package com.acme.orders;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;

    Order(OrderId id, List<OrderLine> lines) {
        this.id = id;
        this.lines = List.copyOf(lines);
    }

    public static Order create(OrderId id, List<OrderLine> lines) {
        OrderRules.validateLines(lines);
        return new Order(id, lines);
    }
}
~~~

Because the constructor is not public, callers outside the package cannot create an arbitrary Order using new. They must call Order.create, which can validate data and protect invariants. If the factory needs to be called from other packages, the factory method is declared public.

Constructors can be private to enforce factories, singletons, or utility classes. For abstract classes, protected or package-private constructors can limit subclass scope or where subclasses can be created. Choose based on the instantiation contract, not merely habit.

## 6. Design a Small API and Keep Implementations Internal

A package can expose a public facade while keeping execution steps package-private:

~~~java
package com.acme.orders;

public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderResult place(PlaceOrderCommand command) {
        OrderRules.validateCanPlace(command);
        Order order = OrderFactory.create(command);
        repository.save(order);
        return OrderResult.from(order);
    }
}

final class OrderRules {
    static void validateCanPlace(PlaceOrderCommand command) {
        if (command.lines().isEmpty()) {
            throw new IllegalArgumentException("Order must contain a line");
        }
    }
}

final class OrderFactory {
    static Order create(PlaceOrderCommand command) {
        return Order.from(command);
    }
}
~~~

External classes only see OrderService and published data types. OrderRules and OrderFactory can change or be merged without forcing callers outside the package to change.

This is a form of package-level encapsulation. It reduces the number of points other packages can depend on and helps the package own its internal decisions.

### Do Not Confuse package-private with Subpackages

If OrderRules is moved to com.acme.orders.internal, it is no longer package-private accessible from com.acme.orders. They are two different packages even though their names share a prefix. When splitting packages, choose one of these approaches:

- Place helpers in the same package as the classes that need to collaborate.
- Publish a small interface/API if cross-package communication is genuinely needed.
- Use module boundaries so internal packages are not exported outside the module.

Do not turn every helper into public just to solve a package organization issue.

## 7. Restricting Access and the Java Platform Module System

In projects using the Java Platform Module System (JPMS), the module descriptor module-info.java adds a layer of control at the module level. A public type in an unexported package does not automatically become an API that other modules can use.

For example:

~~~java
module com.acme.orders {
    exports com.acme.orders;
}
~~~

The module exports only the com.acme.orders package to other modules. Unexported implementation packages can keep public types for internal collaboration within the module without opening that API to external modules under normal access rules.

Two common directives:

- exports: exposes public types in the package for other modules to use.
- opens: permits deep reflection into the package within the declared scope; often needed for serialization, dependency injection, or ORM frameworks.

opens does not replace exports. A package opened for reflection does not mean any module can import and call that package's public API in the normal way.

For example:

~~~java
module com.acme.orders {
    exports com.acme.orders;
    opens com.acme.orders.persistence to org.hibernate.orm.core;
}
~~~

In this example, the API is exported to consumers; the persistence package is opened only to the specified ORM module for reflection. This is a way to reduce the access surface at the module level.

Not every Java project uses JPMS. If an application runs on the classpath or does not yet have module-info.java, access modifiers and packages still take effect at the language level, though there is no module encapsulation layer as in the example above.

## 8. public Does Not Mean a Stable API

A public member may be used by many callers, but that does not mean it should become a long-term supported contract. If a type is made public solely for the convenience of a test or an internal class in another package, the API is widened without an architectural reason.

Before making a type or method public, ask:

- Does any consumer genuinely need to access it from another package?
- Is this behavior the module intends to support?
- Do parameter and return types leak frameworks or internal entities?
- Can the implementation be kept package-private behind a smaller facade?
- If the signature changes in the future, how many callers will be affected?

A public API should reflect consumer needs, not internal class structure. If a class is public only because a framework needs to instantiate it, consider bean registration, factories, or suitable adapters before widening the business API.

## 9. Combining Packages with Dependency Inversion and Dependency Injection

Access modifiers help restrict who can call a component; Dependency Inversion helps determine which component depends on which contract; Dependency Injection helps supply the implementation at the initialization boundary. These three mechanisms complement one another.

For example, the business package exposes a port:

~~~java
package com.acme.orders;

public interface OrderRepository {
    void save(Order order);
}
~~~

The database implementation lives in an infrastructure package:

~~~java
package com.acme.orders.persistence;

public final class JpaOrderRepository implements OrderRepository {
    // Use ORM to persist data.
}
~~~

The application service depends on the port:

~~~java
package com.acme.orders;

public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

The composition root creates JpaOrderRepository and passes it into OrderService. If the module uses JPMS, it can export the package containing the port while not exporting the persistence package. Thus, consumers can use the contract while the implementation remains inside the module.

Note: the example above makes OrderRepository public because the adapter in another package needs to implement it and the composition root needs to reference it. If you want to keep the interface package-private, the adapter must live in the same package or the module architecture must be organized so the contract remains legally accessible. Package-private cannot be shared between two packages simply because they share a prefix.

## 10. Avoid Overusing protected and Inheritance

protected is often added "just in case" for extensibility, but every protected method or field can become a point external subclasses depend on. When the call order of methods, state, or invariants of the parent class changes, subclasses can break.

For example:

~~~java
public class BaseOrderProcessor {
    protected Order currentOrder;

    protected void validate() {
        // Default rule
    }

    public void process(Order order) {
        this.currentOrder = order;
        validate();
        save();
    }

    protected void save() {
        // Default save
    }
}
~~~

Subclasses may depend on the currentOrder field and the order of validate() followed by save(). An internal change in the parent class can break subclasses without changing the public API.

If the point of variation is a substitutable strategy, composition is usually clearer:

~~~java
public interface OrderValidationPolicy {
    void validate(Order order);
}

public final class OrderProcessor {
    private final OrderValidationPolicy validation;

    public OrderProcessor(OrderValidationPolicy validation) {
        this.validation = validation;
    }

    public void process(Order order) {
        validation.validate(order);
        // Perform subsequent steps
    }
}
~~~

The main class does not need to expose fields or hooks to subclasses. Varying behavior is provided via a contract and can be tested independently.

Not every use of protected is wrong. It is appropriate when a class is intentionally designed for inheritance, has a clear hook contract, and subclasses can adhere to that contract. If there is no identified extension need, start with a narrower scope.

## 11. Packages and Access Modifiers Are Not Security Mechanisms

Access modifiers are language-level access control and API design mechanisms. They help prevent ordinary code from depending directly on internal details, but they do not replace security controls, user authorization, secret protection, or sandboxing.

Do not use private assuming data cannot be read by debugging tools, authorized reflection, or code running in the same process. Do not use package-private as a substitute for authorization on endpoints or sensitive data.

Use access modifiers to clarify contracts and encapsulation. Use proper security mechanisms at system, data, and process boundaries.

## 12. Testing and Maintaining Package Boundaries

When access is properly restricted, tests also need to be organized appropriately:

- Unit tests for a package can be placed in the same package to test package-private collaborators when needed.
- Test the public API from a different package to verify that consumers can only use the published contract.
- Test adapters through interfaces or contract tests rather than accessing internal fields.
- Avoid promoting a method from private/package-private to public solely to test implementation details directly.
- Use deliberate module tests or test fixtures if package boundaries need verification.

If tests are forced to access many private details, check whether the class has too many responsibilities. You can extract a collaborator that has a genuinely needed contract, but you should not open an API merely for testing convenience.

A useful review technique is to look for unnecessary public/protected members:

- Are there public fields that can be made private and replaced with behavior instead of arbitrary setters?
- Are there public classes used only within a single package?
- Are there public constructors that allow creating invalid states?
- Are there protected hooks with no actual subclass using them?
- Is any subpackage being mistaken for the same package?
- Are framework or ORM types leaking through the public API?

## 13. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Making every class and method public | Large API surface; callers depend on implementation | Use the narrowest access level required |
| Thinking a subpackage accesses parent package-private members | Compilation errors and incorrect dependency structure | Remember each package is a separate access namespace |
| Treating protected like public | Widens inheritance surface and constrains subclasses | Only open hooks with explicit contracts |
| Exposing constructors for convenience of object creation | Callers can create invalid state | Use factory methods or restricted constructors |
| Putting helpers in another package and making them public just to call them | Internal details become API | Group collaborators in the right package or create a real port |
| Creating too many tiny packages | Hard to follow collaboration and increases configuration | Group by responsibility and reason to change |
| Treating access modifiers as security | Creates a false sense of safety | Use separate authorization and security boundaries |
| Exporting every package in a module | Module loses encapsulation | Only exports API packages; opens only as needed for reflection |
| Changing private to public for testing | Tests couple to implementation details | Test via behavior or place tests in the appropriate package |

## 14. Process for Designing Packages and Access Scopes

When creating or refactoring a package, you can follow these steps:

1. **Identify consumers.** Which packages or modules does this package serve?
2. **Choose the public contract.** List the use cases, ports, and data types consumers actually need.
3. **Keep implementations internal.** Use package-private for collaborators in the same package; use private for class state and details.
4. **Evaluate inheritance needs.** Only use protected when subclassing is a supported extension point.
5. **Restrict instantiation.** Use constructors or factories with appropriate visibility to protect invariants.
6. **Check package boundaries.** Do not rely on the notion that a subpackage is the parent package; consider feature-based structure.
7. **Review module descriptors.** If using JPMS, only exports API packages and opens packages needing reflection.
8. **Test from both sides.** Verify internal collaboration and confirm external callers only use the public contract.
9. **Review API against change.** Before widening access, determine the number of new callers and compatibility commitments to maintain.

Review checklist:

- Does each public type have a consumer that genuinely needs it from another package?
- Are mutable fields kept private?
- Can internal helpers be package-private?
- Do constructors enforce creating valid state?
- Do protected members have an extension contract and subclass tests?
- Does the package group classes collaborating on the same responsibility?
- Is any subpackage being mistaken for the same package?
- Does the public API leak ORM entities, SDKs, or implementation details?
- Does the module export the right packages and open reflection to the minimal scope?

## 15. Conclusion

Packages and access modifiers are fundamental tools for controlling the collaboration surface in Java. private protects class state and details; package-private enables classes in the same package to coordinate; protected provides controlled extension for subclasses; public publishes contracts to external callers. For top-level types, Java only allows public or package-private.

Organize packages by responsibility, keep APIs small, and expose only what consumers genuinely need. Combining access modifiers with Dependency Inversion, Dependency Injection, and module boundaries where appropriate reduces the number of components depending on implementations, limits the ripple effects of internal changes, and keeps collaboration contracts clear.
