# Implementing the Order Placement Use Case in Java with a Repository Port

The order placement use case is a great exercise for connecting the core concepts of Domain-Driven Design (DDD). A buyer submits a request; the application retrieves product details and pricing; the domain model constructs a valid Order; a repository persists the Aggregate; after the transaction commits, the `OrderPlaced` event can be forwarded to interested contexts.

This practice implements that flow in Java using a layered/hexagonal architecture. The focus is on the Repository Port: the domain defines the contract for storing and restoring Aggregates, while infrastructure supplies a JPA-based adapter. The Application Service orchestrates the use case and depends on ports, never on database tables or persistence frameworks.

The example uses a modular monolith with Sales and Catalog as two modules within the same application. Catalog provides product snapshots via a query port. Sales owns the Order Aggregate and its repository. Tax, inventory, payment, and shipping policies are kept outside the core scope so the exercise stays focused on order placement and persisting the Aggregate. In a real system, these policies should be added according to rules confirmed with domain experts.

## 1. Use Case Goals and Scope

The use case must achieve the following behavior:

1. The buyer submits a list of products and desired quantities.
2. The application fetches selling-info snapshots for each product from Catalog.
3. The system rejects the request if any product does not exist or is not allowed for sale.
4. The domain creates an `Order` with valid lines and a total calculated from price snapshots.
5. The `Order` is saved via `OrderRepository`.
6. The `OrderPlaced` event is written to the outbox within the same transaction as `Order`.
7. The application returns the `OrderId` and recorded total amount.

Business assumptions for this example:

- An `Order` must have at least one line item.
- Each line has a `ProductId`, product name at placement time, positive quantity, and non-negative unit price.
- All lines in an `Order` must use the same currency.
- Unit price is snapshotted at order placement time; subsequent Catalog price changes do not alter created orders.
- A new `Order` is created in the `PLACED` status.
- Sales owns `Order` and decides order creation.
- Catalog owns `Product` and the policy on whether a product may be sold.

These are assumptions to implement the lesson, not universal rules for every commerce system. Confirm them before using in a production product.

## 2. Defining Boundaries and Responsibilities

DDD does not begin by creating an `Order` class. We need to know who owns each concept and decision.

| Component | Responsibility | Owner |
|---|---|---|
| Product | Product details and sellability | Catalog |
| Product selling snapshot | Product data needed at placement time | Published by Catalog via query port |
| Order | Recorded purchase commitment | Sales |
| OrderLine | A line item belonging to an Order | Sales Order Aggregate |
| Money | Monetary amount and currency | Sales domain |
| OrderRepository | Store/restore Order Aggregate | Sales domain |
| OrderPlaced | Fact that an Order was created | Sales domain |
| Outbox | Stores messages to publish after commit | Sales infrastructure |

~~~mermaid
flowchart LR
    Buyer[Buyer] --> Sales[Sales Context]
    Sales -->|Product query port| Catalog[Catalog Context]
    Sales -->|OrderRepository port| SalesDB[(Sales database)]
    Sales -->|Outbox port| Outbox[(Outbox table)]
    Outbox --> Publisher[Outbox publisher]
    Publisher --> Consumers[Related contexts]
~~~

Catalog does not return a `Product` Aggregate for Sales to edit directly. It returns the minimal snapshot needed for the transaction. Sales does not save directly to Catalog tables. The repository works only with the Aggregate owned by Sales.

## 3. Proposed Package Structure

A modular package structure can look like this:

~~~text
com.example.shop
├── catalog
│   └── api
│       ├── ProductCatalog.java
│       └── ProductForSale.java
└── sales
    ├── domain
    │   ├── model
    │   │   ├── Order.java
    │   │   ├── OrderLine.java
    │   │   ├── OrderId.java
    │   │   ├── CustomerId.java
    │   │   ├── ProductId.java
    │   │   ├── Money.java
    │   │   ├── OrderStatus.java
    │   │   └── OrderPlaced.java
    │   └── port
    │       └── OrderRepository.java
    ├── application
    │   ├── PlaceOrderCommand.java
    │   ├── PlaceOrderHandler.java
    │   ├── PlaceOrderResult.java
    │   └── port
    │       └── OutboxPort.java
    └── infrastructure
        ├── persistence
        │   ├── JpaOrderRepository.java
        │   ├── SpringDataOrderRepository.java
        │   ├── OrderJpaEntity.java
        │   ├── OrderLineJpaEntity.java
        │   └── OrderMapper.java
        └── messaging
            ├── JpaOutboxAdapter.java
            └── OutboxJpaEntity.java
~~~

Dependency direction:

~~~text
sales.application ------> sales.domain
sales.infrastructure --> sales.application / sales.domain
catalog.api -----------> contract used by Sales

sales.domain -X-> JPA / Spring / database
sales.application -X-> sales.infrastructure
~~~

The domain defines the repository port. Infrastructure implements that port. This is Dependency Inversion: business policies do not depend on storage details.

## 4. Designing Value Objects

### 4.1. OrderId, CustomerId, and ProductId

Dedicated ID types prevent passing a `String` or `UUID` for the wrong concept.

~~~java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "value");
    }

    public static OrderId newId() {
        return new OrderId(UUID.randomUUID());
    }
}

public record CustomerId(String value) {
    public CustomerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("CustomerId is required");
        }
    }
}

public record ProductId(String value) {
    public ProductId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ProductId is required");
        }
    }
}
~~~

These records are immutable and compared by value. If the system is multi-tenant, determine whether IDs are globally unique or unique only per tenant; do not leave identifier scope as an implicit assumption.

### 4.2. Money

Do not scatter raw `BigDecimal` values everywhere when money is a rule-governed concept. `Money` pairs amount with currency and guards addition across currencies.

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        return new Money(
            amount.multiply(BigDecimal.valueOf(quantity)),
            currency
        );
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
~~~

This example does not yet apply rounding because rounding policies depend on currency, tax, discounts, and accounting rules. A real system should define scale and rounding mode in one place with clear ownership.

### 4.3. OrderLine

`OrderLine` is a component of the Order Aggregate. This lesson uses an immutable record to store the product and price snapshot at placement time.

~~~java
public record OrderLine(
    ProductId productId,
    String productName,
    int quantity,
    Money unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(productName, "productName");
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (productName.isBlank()) {
            throw new IllegalArgumentException("Product name is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    public Money lineTotal() {
        return unitPrice.multiply(quantity);
    }
}
~~~

Snapshots ensure `Order` retains transaction facts. If Catalog changes a product's name or price the next day, invoices and order history can still accurately reflect the original transaction.

## 5. Designing Domain Events

`OrderPlaced` is a fact: an Order was created in Sales. It is not a command telling another module to create an Order.

~~~java
public interface DomainEvent {
    UUID eventId();
    Instant occurredAt();
}

public record OrderPlaced(
    UUID eventId,
    OrderId orderId,
    CustomerId customerId,
    Money total,
    Instant occurredAt
) implements DomainEvent {
    public OrderPlaced {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(total);
        Objects.requireNonNull(occurredAt);
    }
}
~~~

Events have their own ID to support deduplication when sent externally. Domain Events can contain internal domain types; before publishing to other contexts, the integration layer should convert them into versioned integration contracts with suitable payloads.

## 6. Building the Order Aggregate Root

`Order` is the Aggregate Root because it protects the invariants of the entire order. Outsiders must not add lines directly to an internal collection or modify the total directly.

~~~java
public enum OrderStatus {
    PLACED
}
~~~

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private final Money total;
    private final OrderStatus status;
    private final Instant placedAt;
    private final List<DomainEvent> domainEvents;

    private Order(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        Money total,
        OrderStatus status,
        Instant placedAt,
        List<DomainEvent> domainEvents
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.lines = List.copyOf(lines);
        this.total = Objects.requireNonNull(total);
        this.status = Objects.requireNonNull(status);
        this.placedAt = Objects.requireNonNull(placedAt);
        this.domainEvents = new ArrayList<>(domainEvents);
    }

    public static Order place(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        Instant now
    ) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("An order must have at least one line");
        }

        Money total = lines.get(0).lineTotal();
        for (int i = 1; i < lines.size(); i++) {
            total = total.add(lines.get(i).lineTotal());
        }

        OrderPlaced event = new OrderPlaced(
            UUID.randomUUID(),
            id,
            customerId,
            total,
            now
        );

        return new Order(
            id,
            customerId,
            lines,
            total,
            OrderStatus.PLACED,
            now,
            List.of(event)
        );
    }

    public static Order reconstitute(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        Money storedTotal,
        OrderStatus status,
        Instant placedAt
    ) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Persisted order has no lines");
        }

        Money calculated = lines.get(0).lineTotal();
        for (int i = 1; i < lines.size(); i++) {
            calculated = calculated.add(lines.get(i).lineTotal());
        }

        if (!calculated.currency().equals(storedTotal.currency())
            || calculated.amount().compareTo(storedTotal.amount()) != 0) {
            throw new IllegalArgumentException("Persisted order total is inconsistent");
        }

        return new Order(
            id,
            customerId,
            lines,
            storedTotal,
            status,
            placedAt,
            List.of()
        );
    }

    public OrderId id() { return id; }
    public CustomerId customerId() { return customerId; }
    public List<OrderLine> lines() { return lines; }
    public Money total() { return total; }
    public OrderStatus status() { return status; }
    public Instant placedAt() { return placedAt; }
    public List<DomainEvent> domainEvents() {
        return List.copyOf(domainEvents);
    }
}
~~~

The two factory methods serve two distinct purposes:

- `place` creates a new `Order` from business behavior and records a Domain Event.
- `reconstitute` restores an existing `Order` from persistence without re-emitting historical events.

This is a critical point when using a Repository. Loading a saved Aggregate must not generate a new `OrderPlaced` event.

In a real application, a dedicated Result type or domain exception can be used instead of `IllegalArgumentException`. For example, whether an empty order is a command validation error or a domain invariant violation should be agreed upon in the design.

## 7. Domain-Owned Repository Port

A Repository is an abstraction for saving and retrieving Aggregate Roots. It is not a generic mirror of Spring Data's `JpaRepository`.

~~~java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId orderId);
}
~~~

This contract carries business meaning: Sales can save or restore an `Order`. It leaks no table names, JPA Entity types, SQL queries, or database technologies.

Some principles:

- Repositories are generally defined per Aggregate Root.
- Do not create separate repositories for Value Objects or child Entities that lack independent lifecycles.
- Consumers cannot mutate internal collections of an Aggregate directly.
- Repository implementations live in infrastructure.
- Interfaces should express domain/application needs, not copy an ORM's entire CRUD API.

## 8. Distinguishing Repository Port and Product Query Port

The order placement use case needs two different kinds of data:

1. Saving an `Order` owned by Sales.
2. Reading product details owned by Catalog.

`OrderRepository` is the repository port for the Sales Aggregate. `ProductCatalog` is a query port for the Sales application to request snapshots from Catalog.

~~~java
public record ProductForSale(
    String productId,
    String name,
    BigDecimal unitPrice,
    String currencyCode
) {
}

public interface ProductCatalog {
    Map<String, ProductForSale> findForSale(Set<String> productIds);
}
~~~

This port belongs to Catalog's public API or an application boundary agreed between both modules. The contract uses neutral types, without importing Sales's internal `ProductId` or `Money`. Upon receiving snapshots, Sales converts that data into Value Objects of its own model. Catalog also does not return Catalog JPA Entities.

If a product does not exist or is not allowed for sale, Catalog may omit it from the returned results. Sales must check the result set and reject the request if any product is missing.

## 9. Defining Command and Use Case Result

Commands represent the caller's request. They are not domain entities.

~~~java
public record PlaceOrderItem(
    String productId,
    int quantity
) {
    public PlaceOrderItem {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("productId is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}

public record PlaceOrderCommand(
    String customerId,
    List<PlaceOrderItem> items
) {
    public PlaceOrderCommand {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        items = List.copyOf(items);
        if (items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }
    }
}

public record PlaceOrderResult(
    String orderId,
    String status,
    BigDecimal total,
    String currency
) {
}
~~~

Commands validate basic input structure. Aggregates must still protect their own invariants, because not every caller enters through the same HTTP controller.

## 10. Outbox Port

If `OrderPlaced` must be delivered to other contexts, saving the `Order` and then directly publishing the event creates a failure gap:

- Database commit succeeds, but the broker never receives the event.
- Broker receives the event, but the Order-saving transaction rolls back.

Transactional Outbox records both the `Order` and messages to be emitted within the same database transaction.

~~~java
public interface OutboxPort {
    void append(List<DomainEvent> events);
}
~~~

This port sits at Sales's application boundary. An infrastructure adapter converts Domain Events into outbox records. A publisher reads unsent records and publishes them as integration events after commit.

Not every application needs an outbox from version one. If events are only used in-process within the same transaction and have no asynchronous consumers, you can start simpler. When guaranteed message delivery is needed, an outbox is a strong option.

## 11. Implementing PlaceOrderHandler

The Application Service orchestrates the use case. It does not recalculate invariants outside the Aggregate and does not know whether Orders are stored via JPA or JDBC.

~~~java
public final class PlaceOrderHandler {
    private final ProductCatalog productCatalog;
    private final OrderRepository orderRepository;
    private final OutboxPort outbox;
    private final Clock clock;

    public PlaceOrderHandler(
        ProductCatalog productCatalog,
        OrderRepository orderRepository,
        OutboxPort outbox,
        Clock clock
    ) {
        this.productCatalog = productCatalog;
        this.orderRepository = orderRepository;
        this.outbox = outbox;
        this.clock = clock;
    }

    public PlaceOrderResult handle(PlaceOrderCommand command) {
        CustomerId customerId = new CustomerId(command.customerId());

        Set<String> requestedIds = command.items().stream()
            .map(PlaceOrderItem::productId)
            .collect(Collectors.toSet());

        Map<String, ProductForSale> products =
            productCatalog.findForSale(requestedIds);

        if (!products.keySet().containsAll(requestedIds)) {
            throw new ProductNotAvailableException(
                "One or more products are unavailable"
            );
        }

        List<OrderLine> lines = command.items().stream()
            .map(item -> {
                ProductForSale product = products.get(item.productId());

                return new OrderLine(
                    new ProductId(product.productId()),
                    product.name(),
                    item.quantity(),
                    new Money(
                        product.unitPrice(),
                        Currency.getInstance(product.currencyCode())
                    )
                );
            })
            .toList();

        Order order = Order.place(
            OrderId.newId(),
            customerId,
            lines,
            clock.instant()
        );

        orderRepository.save(order);
        outbox.append(order.domainEvents());

        return new PlaceOrderResult(
            order.id().value().toString(),
            order.status().name(),
            order.total().amount(),
            order.total().currency().getCurrencyCode()
        );
    }
}
~~~

The handler properly fulfills its orchestration role:

1. Convert IDs from the command into Value Objects.
2. Fetch product snapshots from Catalog.
3. Verify products are allowed for sale.
4. Build `OrderLine`s from snapshots.
5. Invoke `Order`'s business factory.
6. Persist the Aggregate via the repository port.
7. Append Domain Events to the outbox port.
8. Return the result to the caller.

If a product does not exist, the handler stops before creating and saving `Order`. Never create a partial `Order` and discover missing products afterward.

## 12. Placing Transactions at the Application Boundary

`Order` and outbox should be written in the same transaction if the system guarantees that every successfully saved `Order` has a corresponding outbox message.

The pure-Java use case above does not depend on Spring. An adapter or decorator can open the transaction:

~~~java
@Service
public class TransactionalPlaceOrder {
    private final PlaceOrderHandler handler;

    public TransactionalPlaceOrder(PlaceOrderHandler handler) {
        this.handler = handler;
    }

    @Transactional
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        return handler.handle(command);
    }
}
~~~

An unsellable product is a business outcome of the use case. For instance, it can be represented by a dedicated exception so inbound adapters map it to an appropriate response:

~~~java
public final class ProductNotAvailableException extends RuntimeException {
    public ProductNotAvailableException(String message) {
        super(message);
    }
}
~~~

Both `OrderRepository` adapter and Outbox adapter must participate in the same transaction manager/database transaction. If they write to two independent databases, a simple `@Transactional` annotation cannot guarantee atomicity on its own.

If `ProductCatalog` calls an external service over the network, do not keep a database transaction open across the network call. Fetch the quote/snapshot first, then open the transaction to create `Order` and outbox; or use a stateful business workflow if prices/availability need to be held.

## 13. Building the Persistence Adapter with JPA

### 13.1. Spring Data Repository Is an Infrastructure Detail

~~~java
public interface SpringDataOrderRepository
    extends JpaRepository<OrderJpaEntity, UUID> {
}
~~~

This interface is not the domain repository port. It is strictly an infrastructure tool to manipulate persistence entities.

### 13.2. Persistence Entities

~~~java
@Entity
@Table(name = "sales_orders")
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Column(nullable = false)
    private String customerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false, precision = 19, scale = 4)
    private BigDecimal totalAmount;

    @Column(nullable = false, length = 3)
    private String currencyCode;

    @Column(nullable = false)
    private Instant placedAt;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLineJpaEntity> lines = new ArrayList<>();

    protected OrderJpaEntity() {
    }

    public OrderJpaEntity(
        UUID id,
        String customerId,
        OrderStatus status,
        BigDecimal totalAmount,
        String currencyCode,
        Instant placedAt
    ) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.totalAmount = totalAmount;
        this.currencyCode = currencyCode;
        this.placedAt = placedAt;
    }

    public void addLine(OrderLineJpaEntity line) {
        lines.add(line);
        line.setOrder(this);
    }

    public UUID getId() { return id; }
    public String getCustomerId() { return customerId; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public String getCurrencyCode() { return currencyCode; }
    public Instant getPlacedAt() { return placedAt; }
    public List<OrderLineJpaEntity> getLines() { return lines; }
}
~~~

~~~java
@Entity
@Table(name = "sales_order_lines")
public class OrderLineJpaEntity {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private OrderJpaEntity order;

    @Column(nullable = false)
    private String productId;

    @Column(nullable = false)
    private String productName;

    @Column(nullable = false)
    private int quantity;

    @Column(nullable = false, precision = 19, scale = 4)
    private BigDecimal unitPriceAmount;

    @Column(nullable = false, length = 3)
    private String currencyCode;

    protected OrderLineJpaEntity() {
    }

    public OrderLineJpaEntity(
        String productId,
        String productName,
        int quantity,
        BigDecimal unitPriceAmount,
        String currencyCode
    ) {
        this.productId = productId;
        this.productName = productName;
        this.quantity = quantity;
        this.unitPriceAmount = unitPriceAmount;
        this.currencyCode = currencyCode;
    }

    void setOrder(OrderJpaEntity order) {
        this.order = order;
    }

    public String getProductId() { return productId; }
    public String getProductName() { return productName; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPriceAmount() { return unitPriceAmount; }
    public String getCurrencyCode() { return currencyCode; }
}
~~~

JPA Entities serve mapping and persistence. They must never be returned from the `OrderRepository` port. In a real application, consider enum mapping, precision, indexes, constraints, and schema versioning.

### 13.3. Mapper Converting Between the Two Models

~~~java
@Component
public class OrderMapper {
    public OrderJpaEntity toEntity(Order order) {
        OrderJpaEntity entity = new OrderJpaEntity(
            order.id().value(),
            order.customerId().value(),
            order.status(),
            order.total().amount(),
            order.total().currency().getCurrencyCode(),
            order.placedAt()
        );

        for (OrderLine line : order.lines()) {
            entity.addLine(new OrderLineJpaEntity(
                line.productId().value(),
                line.productName(),
                line.quantity(),
                line.unitPrice().amount(),
                line.unitPrice().currency().getCurrencyCode()
            ));
        }

        return entity;
    }

    public Order toDomain(OrderJpaEntity entity) {
        List<OrderLine> lines = entity.getLines().stream()
            .map(line -> new OrderLine(
                new ProductId(line.getProductId()),
                line.getProductName(),
                line.getQuantity(),
                new Money(
                    line.getUnitPriceAmount(),
                    Currency.getInstance(line.getCurrencyCode())
                )
            ))
            .toList();

        Money total = new Money(
            entity.getTotalAmount(),
            Currency.getInstance(entity.getCurrencyCode())
        );

        return Order.reconstitute(
            new OrderId(entity.getId()),
            new CustomerId(entity.getCustomerId()),
            lines,
            total,
            entity.getStatus(),
            entity.getPlacedAt()
        );
    }
}
~~~

The mapper translates between the domain model and the persistence model. Do not put JPA annotations directly onto the Aggregate just to save one mapping layer if doing so couples the domain to a framework or forces the model to conform to table structures.

### 13.4. Adapter Implementing the Repository Port

~~~java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository repository;
    private final OrderMapper mapper;

    public JpaOrderRepository(
        SpringDataOrderRepository repository,
        OrderMapper mapper
    ) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }

    @Override
    public Optional<Order> findById(OrderId orderId) {
        return repository.findById(orderId.value())
            .map(mapper::toDomain);
    }
}
~~~

Dependency direction is inverted: application calls `OrderRepository`, and `JpaOrderRepository` implements that contract. If later migrating to JDBC or another database, the domain and use case do not need to change simply because storage technology changed.

## 14. Saving to the Outbox in the Same Transaction

The Outbox Entity is an infrastructure detail. It can contain event ID, event type, schema version, JSON payload, occurred timestamp, published timestamp, and retry metadata.

~~~java
@Entity
@Table(
    name = "sales_outbox",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_sales_outbox_event_id",
        columnNames = "event_id"
    )
)
public class OutboxJpaEntity {
    @Id
    private UUID eventId;

    @Column(nullable = false)
    private String eventType;

    @Column(nullable = false)
    private int schemaVersion;

    @Column(nullable = false, columnDefinition = "text")
    private String payload;

    @Column(nullable = false)
    private Instant occurredAt;

    private Instant publishedAt;

    protected OutboxJpaEntity() {
    }

    // Constructor and accessors omitted.
}
~~~

The adapter serializes each Domain Event into a payload. A publisher runs separately, reads unpublished records, dispatches messages, and marks them published. Since the publisher may resend when encountering an error where broker receipt is uncertain, consumers must be idempotent.

Never mark an event published before broker acknowledgment. For high-throughput systems, batching, lock/claim strategies, retry backoff, and dead-letter handling are needed.

## 15. Wiring Dependencies in the Composition Root

The composition root instantiates adapters and passes them into application handlers. Spring can handle the wiring:

~~~java
@Configuration
public class SalesConfiguration {
    @Bean
    PlaceOrderHandler placeOrderHandler(
        ProductCatalog productCatalog,
        OrderRepository orderRepository,
        OutboxPort outboxPort,
        Clock clock
    ) {
        return new PlaceOrderHandler(
            productCatalog,
            orderRepository,
            outboxPort,
            clock
        );
    }

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
~~~

Spring discovers the implementations of `OrderRepository` and `OutboxPort` in infrastructure. Application does not instantiate `JpaOrderRepository` itself or know concrete bean names.

Injecting `Clock` enables deterministic time testing and avoids calling `Instant.now()` directly across domain/application code.

## 16. HTTP Adapter Invoking the Use Case

The controller is an inbound adapter. It converts HTTP requests into commands, invokes the use case, and transforms outcomes into responses.

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final TransactionalPlaceOrder placeOrder;

    public OrderController(TransactionalPlaceOrder placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<PlaceOrderResponse> place(
        @RequestBody PlaceOrderRequest request
    ) {
        PlaceOrderCommand command = new PlaceOrderCommand(
            request.customerId(),
            request.items().stream()
                .map(item -> new PlaceOrderItem(
                    item.productId(),
                    item.quantity()
                ))
                .toList()
        );

        PlaceOrderResult result = placeOrder.handle(command);

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new PlaceOrderResponse(
                result.orderId(),
                result.status(),
                result.total(),
                result.currency()
            ));
    }
}
~~~

In a real application, an exception handler should map validation errors, unavailable product errors, and conflicts to suitable HTTP responses. Never return stack traces or database details to the client.

## 17. Testing the Domain Model

Domain tests should be fast, without starting Spring or requiring a database.

~~~java
class OrderTest {
    private final Currency vnd = Currency.getInstance("VND");
    private final Instant now = Instant.parse("2026-11-18T09:00:00Z");

    @Test
    void places_order_and_calculates_total_from_lines() {
        Order order = Order.place(
            OrderId.newId(),
            new CustomerId("CUS-1"),
            List.of(
                new OrderLine(
                    new ProductId("P-1"),
                    "Keyboard",
                    2,
                    new Money(new BigDecimal("100000"), vnd)
                ),
                new OrderLine(
                    new ProductId("P-2"),
                    "Mouse",
                    1,
                    new Money(new BigDecimal("50000"), vnd)
                )
            ),
            now
        );

        assertEquals(OrderStatus.PLACED, order.status());
        assertEquals(0, new BigDecimal("250000").compareTo(order.total().amount()));
        assertEquals(2, order.lines().size());
        assertEquals(1, order.domainEvents().size());
        assertInstanceOf(OrderPlaced.class, order.domainEvents().get(0));
    }

    @Test
    void rejects_order_without_lines() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Order.place(
                OrderId.newId(),
                new CustomerId("CUS-1"),
                List.of(),
                now
            )
        );
    }

    @Test
    void rejects_lines_with_different_currencies() {
        OrderLine vndLine = new OrderLine(
            new ProductId("P-1"),
            "Keyboard",
            1,
            new Money(new BigDecimal("100000"), Currency.getInstance("VND"))
        );
        OrderLine usdLine = new OrderLine(
            new ProductId("P-2"),
            "Mouse",
            1,
            new Money(new BigDecimal("10"), Currency.getInstance("USD"))
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> Order.place(
                OrderId.newId(),
                new CustomerId("CUS-1"),
                List.of(vndLine, usdLine),
                now
            )
        );
    }
}
~~~

These tests protect Aggregate invariants and behaviors. Comparing `BigDecimal` with `compareTo` prevents failures caused by differing scales such as `250000` and `250000.00`.

## 18. Testing the Application Use Case with Fake Ports

Application tests do not need JPA. Use fakes to test orchestration across `ProductCatalog`, `OrderRepository`, and `OutboxPort`.

~~~java
class PlaceOrderHandlerTest {
    private final InMemoryOrderRepository orders = new InMemoryOrderRepository();
    private final RecordingOutbox outbox = new RecordingOutbox();
    private final ProductCatalog catalog = ids -> Map.of(
        "P-1",
        new ProductForSale(
            "P-1",
            "Keyboard",
            new BigDecimal("100000"),
            "VND"
        )
    );

    @Test
    void saves_order_and_records_event() {
        PlaceOrderHandler handler = new PlaceOrderHandler(
            catalog,
            orders,
            outbox,
            Clock.fixed(
                Instant.parse("2026-11-18T09:00:00Z"),
                ZoneOffset.UTC
            )
        );

        PlaceOrderResult result = handler.handle(
            new PlaceOrderCommand(
                "CUS-1",
                List.of(new PlaceOrderItem("P-1", 2))
            )
        );

        assertEquals("PLACED", result.status());
        assertEquals(0, new BigDecimal("200000").compareTo(result.total()));
        assertEquals(1, orders.savedOrders().size());
        assertEquals(1, outbox.events().size());
    }

    @Test
    void does_not_save_order_when_product_is_missing() {
        ProductCatalog emptyCatalog = ids -> Map.of();
        PlaceOrderHandler handler = new PlaceOrderHandler(
            emptyCatalog,
            orders,
            outbox,
            Clock.systemUTC()
        );

        assertThrows(
            ProductNotAvailableException.class,
            () -> handler.handle(
                new PlaceOrderCommand(
                    "CUS-1",
                    List.of(new PlaceOrderItem("P-404", 1))
                )
            )
        );

        assertTrue(orders.savedOrders().isEmpty());
        assertTrue(outbox.events().isEmpty());
    }
}
~~~

The fake repository stores Aggregates in an in-memory collection. `RecordingOutbox` captures events passed to it. These fakes do not replace integration tests, yet they verify application orchestration without booting the entire application.

Minimal fakes can be implemented as follows:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> store = new HashMap<>();

    @Override
    public void save(Order order) {
        store.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(store.get(id));
    }

    List<Order> savedOrders() {
        return List.copyOf(store.values());
    }
}

final class RecordingOutbox implements OutboxPort {
    private final List<DomainEvent> recorded = new ArrayList<>();

    @Override
    public void append(List<DomainEvent> events) {
        recorded.addAll(events);
    }

    List<DomainEvent> events() {
        return List.copyOf(recorded);
    }
}
~~~

In the JPA adapter test in the next section, `TestOrders.validOrder()` is a shared test fixture creating a valid `Order`. Imports and test configurations are omitted to focus on behavior.

## 19. Testing the Persistence Adapter

The repository adapter should be tested against a real database or compatible test database. The goal is to confirm bidirectional mapping loses no data and the Aggregate is properly reconstituted.

Cases to cover:

- Save an `Order` with multiple line items.
- Load back by `OrderId`.
- Verify `CustomerId`, status, timestamp, and total amount.
- Verify `ProductId`, snapshot name, quantity, and unit price of each line.
- Verify `domainEvents` is empty after reconstitution.
- Verify constraints and cascades match ownership.
- Verify rollback if saving either `Order` or outbox fails.

Integration test example:

~~~java
@DataJpaTest
class JpaOrderRepositoryTest {
    @Autowired
    SpringDataOrderRepository springDataRepository;

    @Autowired
    OrderMapper mapper;

    @Test
    void saves_and_reconstitutes_order() {
        Order order = TestOrders.validOrder();

        springDataRepository.save(mapper.toEntity(order));

        OrderJpaEntity stored = springDataRepository
            .findById(order.id().value())
            .orElseThrow();

        Order restored = mapper.toDomain(stored);

        assertEquals(order.id(), restored.id());
        assertEquals(order.customerId(), restored.customerId());
        assertEquals(order.status(), restored.status());
        assertEquals(0, order.total().amount().compareTo(restored.total().amount()));
        assertEquals(order.lines().size(), restored.lines().size());
        assertTrue(restored.domainEvents().isEmpty());
    }
}
~~~

This test demonstrates the mapper and Spring Data repository. To thoroughly test the adapter, invoke `JpaOrderRepository` directly and configure appropriate transaction/database tests.

## 20. Checking Dependencies with Architecture Tests

An architecture test can enforce the principle that the domain does not depend on JPA or Spring:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class SalesArchitectureTest {
    @ArchTest
    static final ArchRule domain_must_not_depend_on_jpa =
        noClasses()
            .that().resideInAPackage("..sales.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "jakarta.persistence..",
                "org.springframework.."
            );

    @ArchTest
    static final ArchRule application_must_not_depend_on_infrastructure =
        noClasses()
            .that().resideInAPackage("..sales.application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..sales.infrastructure..");
}
~~~

If a developer adds a JPA annotation to `Order` or injects a `JpaRepository` into a handler, the architecture test detects the inverted dependency.

## 21. Complete Flow from Request to Database

~~~mermaid
sequenceDiagram
    participant Client
    participant Controller
    participant Handler as PlaceOrderHandler
    participant Catalog as ProductCatalog port
    participant Order as Order Aggregate
    participant Repo as OrderRepository port
    participant Outbox as OutboxPort
    participant DB as Database

    Client->>Controller: POST /orders
    Controller->>Handler: PlaceOrderCommand
    Handler->>Catalog: findForSale(productIds)
    Catalog-->>Handler: Product snapshots
    Handler->>Order: Order.place(...)
    Order-->>Handler: Order + OrderPlaced
    Handler->>Repo: save(order)
    Handler->>Outbox: append(domainEvents)
    Repo->>DB: INSERT order + lines
    Outbox->>DB: INSERT outbox event
    DB-->>Handler: commit
    Handler-->>Controller: PlaceOrderResult
    Controller-->>Client: 201 Created
~~~

In real implementations, repository and outbox participate in the same transaction. The publisher dispatches events after commit; consumers handle duplicates safely.

## 22. Common Mistakes When Implementing Repository Ports

### Letting the Domain Depend on Spring Data

If `Order` imports `JpaRepository` or JPA annotations, the domain depends on persistence. Keep the port interface on the domain side and the adapter in infrastructure.

### Creating a GenericRepository for Every Object Type

A generic CRUD repository often strips away business meaning and encourages saving table-by-table rather than saving Aggregate Roots. Design repositories around the Aggregates that need to be stored and retrieved.

### Placing Repository Implementations in the Domain

The domain should only define the required contract. SQL, JPA, mapping, and connections belong to infrastructure.

### Returning JPA Entities to the Application

The application becomes coupled to the persistence model and could modify data without passing through Aggregate invariants. Repositories should return domain Aggregates.

### Saving Each OrderLine Through a Separate Repository

If `OrderLine` has no independent lifecycle, save the Aggregate Root together with its components. Never let callers coordinate multiple repositories to assemble a single `Order`.

### Calculating Totals in Controllers

Controllers only convert requests into commands. Totals must be computed from `OrderLine`s inside the domain so every entry point protects the same invariant.

### Emitting Events Before Transaction Commit

Consumers might receive an event for an `Order` that has not been persisted. Use an outbox or an appropriate after-commit mechanism.

### Reconstituting an Aggregate While Re-Emitting Creation Events

Reconstitution must restore historical state without emitting `OrderPlaced` again.

### Reading Catalog Directly from Catalog Tables

That violates module ownership. Use a query port or contract published by Catalog.

## 23. Production Considerations

This practice focuses on the basic flow. Real systems must also consider:

- **Idempotency:** A client retrying a POST due to a timeout can create two Orders. Use an idempotency key and suitable unique constraints.
- **Concurrency:** Multiple requests may consume the same limited resource concurrently. Use transactions, optimistic/pessimistic locking, or constraints aligned with invariants.
- **Price quotes:** Prices may expire between reading Catalog and saving the Order. You may need quote IDs, expirations, or price confirmation.
- **Inventory:** Placing an Order does not mean stock is reserved. Reservations belong to a separate context and rule set.
- **Tax/discount:** Snapshot finalized commercial terms and rounding policies.
- **Outbox delivery:** Publishers need retries, monitoring, deduplication, and dead-letter handling.
- **Security:** `CustomerId` should not be trusted solely because a client sends it; derive identity from the security context.
- **Data retention:** Order snapshots must comply with retention and privacy policies.
- **Observability:** Logs and traces need `OrderId`, correlation ID, and use case name.

Do not add all of these mechanisms to the initial problem if they are not yet needed. Introduce them as actual requirements and risks become clear.

## 24. Extension Exercises

Implement the following additional features using the same boundaries:

1. Add a snapshotted shipping address to `Order`.
2. Add discounts and store commercial terms at placement time.
3. Add order cancellation behavior with an invariant allowing cancellation only in valid states.
4. Create the `OrderCancelled` Domain Event.
5. Add an idempotency key so retried requests do not create duplicate Orders.
6. Add optimistic locking if `Order` can be updated concurrently.
7. Write a JDBC adapter replacing JPA without modifying the domain.
8. Write an integration test verifying `Order` and `Outbox` roll back together.
9. Add a consumer creating a `FulfillmentOrder` from the integration event.
10. Define the API contract between Sales and Fulfillment.

For each change, answer: Which Aggregate owns the rule? Does the repository port need to change? Which data is snapshotted? Where is the transaction boundary? Which tests protect the behavior?

## 25. Order Placement Use Case Completion Checklist

- [ ] Sales Bounded Context and Order ownership are clear.
- [ ] Order is modeled as an Aggregate Root.
- [ ] `OrderLine` and `Money` enforce suitable invariants.
- [ ] IDs are represented by Value Objects.
- [ ] Product names and prices are snapshotted per policy.
- [ ] Order computes its own total from line items.
- [ ] Repository Port is defined in the domain layer.
- [ ] Application Handler depends on ports, not on JPA.
- [ ] Catalog is accessed via a query contract.
- [ ] JPA Entities are confined to infrastructure.
- [ ] Mapper translates between persistence model and domain model.
- [ ] Reconstitution does not re-emit domain events.
- [ ] Order and Outbox are written in the same transaction when needed.
- [ ] Controller only converts protocol requests into commands.
- [ ] Domain tests protect invariants.
- [ ] Application tests use fake ports to verify orchestration.
- [ ] Integration tests verify mapping and transactions.
- [ ] Architecture tests protect dependency direction.
- [ ] Idempotency, concurrency, and production policies have been evaluated.

## Conclusion

The order placement use case shows that the Repository Port forms the boundary between the business model and storage details. The Order Aggregate protects invariants; Value Objects clarify the meaning of IDs and money; the Application Handler orchestrates the use case; `OrderRepository` defines the persistence contract; `JpaOrderRepository` and its mapper implement the contract in infrastructure.

This organization allows swapping JPA for JDBC or changing databases without rewriting business rules. It also keeps the application from interacting directly with database tables or persistence entities. When event emission is required, the Outbox Port and transaction boundary ensure both the `Order` and its messages are recorded consistently.

The most important aspect is not the number of classes. It is that every decision has a clear owner, invariants are protected at the Aggregate, and every technical detail passes through an appropriate contract. When these boundaries are clear, a real-world use case can be implemented, tested, and evolved without coupling the domain model to storage technology.
