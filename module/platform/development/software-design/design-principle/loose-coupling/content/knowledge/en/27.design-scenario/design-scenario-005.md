# Adding a Fee Calculation Algorithm Without Creating Sprawling Conditional Chains

An e-commerce system may start with a simple shipping fee calculation: a base fee plus a weight-based fee. As the product grows, the business adds express delivery, bulky items, remote areas, cross-border shipping, loyalty members, and free-shipping promotions. If every variation is added as `if/else` branches inside the same service, fee calculation logic gradually turns into a tangled conditional chain. A change for express delivery can accidentally affect bulky items; a regional exception may be duplicated across multiple flows.

This scenario illustrates how to add fee calculation algorithms while keeping collaboration contracts stable. We separate two decisions: **which fee policy to choose** and **how much that policy calculates**. Each algorithm is encapsulated behind a shared contract; a registry or resolver is responsible for selecting the implementation; the composition root wires the implementations into the application.

The goal is not to eliminate every conditional statement. Business conditions still need to exist, yet they must live where that decision is owned and be independently testable. When algorithms truly differ, Strategy lets behavior expand without bloating a central service.

## 1. Business context

Suppose the application currently supports three delivery service types:

- **Standard:** base fee, plus fees based on chargeable weight and distance.
- **Express:** higher base fee and different unit rates for weight and distance.
- **Bulky:** calculates chargeable weight as the greater of actual weight and volumetric weight.

Later, the product needs to add an algorithm for weekend delivery and a dedicated policy for island regions. If code is concentrated in one service, every new fee type forces changes to the same orchestration block.

An initial version might look like this:

~~~java
public final class ShippingFeeService {
    public Money calculate(ShippingRequest request) {
        Money fee;

        if (request.deliveryType() == DeliveryType.STANDARD) {
            fee = standardBaseFee()
                    .add(weightFee(request.weight()))
                    .add(distanceFee(request.distance()));
        } else if (request.deliveryType() == DeliveryType.EXPRESS) {
            fee = expressBaseFee()
                    .add(expressWeightFee(request.weight()))
                    .add(expressDistanceFee(request.distance()));
        } else if (request.deliveryType() == DeliveryType.BULKY) {
            BigDecimal chargeableWeight = request.weight()
                    .max(request.volumetricWeight());
            fee = bulkyBaseFee().add(bulkyWeightFee(chargeableWeight));
        } else {
            throw new UnsupportedDeliveryTypeException(
                    request.deliveryType()
            );
        }

        if (request.isRemoteArea()) {
            fee = fee.add(remoteAreaSurcharge());
        }

        if (request.isMember()) {
            fee = applyMemberDiscount(fee);
        }

        return fee;
    }
}
~~~

This code works when there are only a few options, yet multiple axes of change are mixed together:

- Choosing the algorithm by delivery type.
- Calculating the base and variable fee components.
- Adding regional surcharges.
- Applying member discount policies.
- Handling unsupported delivery types.

When adding an algorithm, developers must edit the service containing all of these decisions. If other services have similar conditional chains, the same rule can be implemented inconsistently.

## 2. Identify axes of variation before choosing a pattern

Do not apply Strategy just because you see an `if` statement. First identify what genuinely varies and what remains constant.

In this example:

| Part | Varies by delivery type? | How to handle |
| --- | --- | --- |
| Fee calculation request contract | Rarely changes | Keep the interface stable |
| Standard/express/bulky fee formulas | Yes | Extract into separate strategies |
| Selecting the service type the customer ordered | Has its own rules | Extract into a plan resolution step |
| Remote area surcharge | May apply to many types | Model as a separate surcharge/policy if needed |
| Member discount | Can apply independently | Let a pricing/discount policy own it |
| Monetary rounding and currency | Must be consistent | Use `Money` and shared currency rules |
| Implementation registration | Changes when adding a strategy | Place at composition root/registry |

One sign that fits Strategy is having multiple algorithms sharing the same goal with different implementations, interchangeable behind a single contract. Another sign is that each algorithm can be tested independently without spinning up the whole service.

If there are only two simple, stable cases unlikely to expand, a short conditional may be easier to understand. A pattern adds value when it clarifies axes of variation and limits change scope—not when it merely increases class count.

## 3. Separate policy selection from fee calculation

This is the most important design decision. Distinguish:

1. **Plan selection:** based on service selection, item type, region, or customer contract, determine which policy applies.
2. **Fee calculation:** execute the formula of the chosen policy.

Mixing both forces a single class to understand all business conditions as well as the details of every formula. Separating them lets you swap an algorithm without changing orchestration logic.

Overall flow:

~~~mermaid
flowchart LR
    R[Shipping request]
    P[Delivery plan resolver]
    C[Fee calculator]
    G[Fee policy registry]
    S1[Standard policy]
    S2[Express policy]
    S3[Bulky policy]
    Q[Fee quote]
    R --> P
    P --> C
    C --> G
    G --> S1
    G --> S2
    G --> S3
    S1 --> Q
    S2 --> Q
    S3 --> Q
~~~

The delivery plan resolver determines the policy type based on business rules. The fee calculator simply dispatches to the matching strategy and returns the result. Each strategy owns its formula.

If the customer directly picks the delivery type, the plan can be determined from the validated selection. If the system chooses automatically based on weight, region, and delivery commitment, the resolver needs ordered business rules or a dedicated decision table. Do not let algorithms select themselves via conditions scattered across multiple services.

## 4. Define a shared contract for algorithms

The contract should describe the input data every algorithm requires and an output with shared semantics. Do not put fields specific to a single algorithm into the shared request if other strategies do not need them.

For example:

~~~java
public enum FeeAlgorithm {
    STANDARD,
    EXPRESS,
    BULKY
}

public record FeeInput(
        Money baseFee,
        BigDecimal actualWeightKg,
        BigDecimal distanceKm,
        BigDecimal volumetricWeightKg
) {}

public record FeeQuote(Money amount) {}

public interface ShippingFeePolicy {
    FeeAlgorithm algorithm();

    FeeQuote calculate(FeeInput input);
}
~~~

This contract preserves several principles:

- Every policy receives the same validated input type.
- Every policy returns a `FeeQuote` with an explicit currency.
- Each policy declares the key it implements.
- Consumers do not need to know the concrete policy class.
- The contract exposes no HTTP, database, or framework details.

`FeeInput` holds shipment measurements used in this example: actual weight, volumetric weight, and distance. Standard/express policies use actual weight; the bulky policy picks the maximum of the two measurements. If a field is only meaningful for one capability in a real product, consider splitting specialized inputs or value objects. Do not add dozens of optional fields just so all strategies share one DTO.

A minimal `Money` value object can guard currency and arithmetic:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new CurrencyMismatchException(currency, other.currency);
        }
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(BigDecimal factor) {
        return new Money(amount.multiply(factor), currency);
    }

    public static Money of(String amount, Currency currency) {
        return new Money(new BigDecimal(amount), currency);
    }
}
~~~

This `Money` example does not yet enforce rounding rules. The application must choose scale and rounding mode per currency policy and apply them consistently at the appropriate boundary. Never use `double` or `float` for monetary calculations.

## 5. Create each Strategy separately

Each policy implements the same interface while keeping its own formula and constants. Consequently, changing express rates does not touch the bulky-item formula.

### Standard policy

~~~java
public final class StandardShippingFeePolicy
        implements ShippingFeePolicy {

    @Override
    public FeeAlgorithm algorithm() {
        return FeeAlgorithm.STANDARD;
    }

    @Override
    public FeeQuote calculate(FeeInput input) {
        Currency currency = input.baseFee().currency();
        Money weightCharge = Money.of("2500", currency)
                .multiply(input.actualWeightKg());
        Money distanceCharge = Money.of("800", currency)
                .multiply(input.distanceKm());

        Money total = input.baseFee()
                .add(weightCharge)
                .add(distanceCharge);
        return new FeeQuote(total);
    }
}
~~~

### Express policy

~~~java
public final class ExpressShippingFeePolicy
        implements ShippingFeePolicy {

    @Override
    public FeeAlgorithm algorithm() {
        return FeeAlgorithm.EXPRESS;
    }

    @Override
    public FeeQuote calculate(FeeInput input) {
        Currency currency = input.baseFee().currency();
        Money weightCharge = Money.of("4000", currency)
                .multiply(input.actualWeightKg());
        Money distanceCharge = Money.of("1200", currency)
                .multiply(input.distanceKm());
        Money expressBase = input.baseFee().multiply(
                new BigDecimal("1.5")
        );

        return new FeeQuote(
                expressBase.add(weightCharge).add(distanceCharge)
        );
    }
}
~~~

### Bulky policy

~~~java
public final class BulkyShippingFeePolicy
        implements ShippingFeePolicy {

    @Override
    public FeeAlgorithm algorithm() {
        return FeeAlgorithm.BULKY;
    }

    @Override
    public FeeQuote calculate(FeeInput input) {
        BigDecimal chargeableWeight = input.actualWeightKg()
                .max(input.volumetricWeightKg());
        Currency currency = input.baseFee().currency();
        Money weightCharge = Money.of("5000", currency)
                .multiply(chargeableWeight);
        Money distanceCharge = Money.of("1000", currency)
                .multiply(input.distanceKm());

        return new FeeQuote(
                input.baseFee().add(weightCharge).add(distanceCharge)
        );
    }
}
~~~

The numbers above are illustrative. Real rate cards typically need to be configurable by region, effective dates, contract type, and carrier. Do not hardcode frequently changing rates in code; the algorithm is code, whereas pricing data can be versioned configuration or rate cards.

## 6. Register Strategies with a Registry

A registry maps an algorithm key to an implementation. The fee calculator does not need to know how many strategies exist or which classes implement them.

~~~java
public final class FeePolicyRegistry {
    private final Map<FeeAlgorithm, ShippingFeePolicy> policies;

    public FeePolicyRegistry(List<ShippingFeePolicy> candidates) {
        Map<FeeAlgorithm, ShippingFeePolicy> registered =
                new EnumMap<>(FeeAlgorithm.class);

        for (ShippingFeePolicy candidate : candidates) {
            ShippingFeePolicy previous = registered.putIfAbsent(
                    candidate.algorithm(),
                    candidate
            );
            if (previous != null) {
                throw new DuplicateFeePolicyException(
                        candidate.algorithm()
                );
            }
        }

        this.policies = Map.copyOf(registered);
    }

    public ShippingFeePolicy require(FeeAlgorithm algorithm) {
        ShippingFeePolicy policy = policies.get(algorithm);
        if (policy == null) {
            throw new UnsupportedFeeAlgorithmException(algorithm);
        }
        return policy;
    }
}
~~~

The registry checks for duplicate keys at initialization time. If an algorithm has not been registered, the failure is caught at the lookup boundary with a specific exception instead of returning `null` and causing obscure errors elsewhere.

The fee calculator becomes stable:

~~~java
public final class ShippingFeeCalculator {
    private final FeePolicyRegistry registry;

    public ShippingFeeCalculator(FeePolicyRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public FeeQuote calculate(
            DeliveryPlan plan,
            FeeInput input
    ) {
        ShippingFeePolicy policy = registry.require(
                plan.feeAlgorithm()
        );
        return policy.calculate(input);
    }
}
~~~

There is no `if/else` or `switch` chain to choose a formula. The calculator simply dispatches using the key determined by the plan. When adding a new strategy, this orchestration code does not need to be modified.

## 7. Where should the algorithm be selected?

A common design mistake is removing the conditional chain from the calculator only to move the exact same chain into a massive factory. Separating them only helps when selection logic lives where the business decision is owned and has a clear contract.

There are two common cases.

### Case A: the consumer already selected a service type

If the buyer selected `STANDARD`, `EXPRESS`, or `BULKY`, the API adapter validates the choice and constructs `DeliveryPlan`. The calculator does not need to guess again.

~~~java
public record DeliveryPlan(FeeAlgorithm feeAlgorithm) {}
~~~

Mapping from a public choice to an internal algorithm can live in a small resolver. If the mapping is one-to-one and stable, a lookup map suffices. No complex rules framework is needed.

### Case B: the system selects automatically based on conditions

If the system must choose based on zone, weight, delivery commitment, or contract type, place that decision in `DeliveryPlanResolver`. You can use a prioritized set of rules:

~~~java
public interface FeePlanRule {
    int priority();

    boolean matches(ShippingContext context);

    FeeAlgorithm algorithm();
}
~~~

The resolver can evaluate matching rules and require a single winner at the highest priority:

~~~java
public final class DeliveryPlanResolver {
    private final List<FeePlanRule> rules;
    private final FeeAlgorithm defaultAlgorithm;

    public DeliveryPlanResolver(
            List<FeePlanRule> rules,
            FeeAlgorithm defaultAlgorithm
    ) {
        this.rules = rules.stream()
                .sorted(Comparator.comparingInt(FeePlanRule::priority).reversed())
                .toList();
        this.defaultAlgorithm = defaultAlgorithm;
    }

    public DeliveryPlan resolve(ShippingContext context) {
        List<FeePlanRule> matches = rules.stream()
                .filter(rule -> rule.matches(context))
                .toList();

        if (matches.isEmpty()) {
            return new DeliveryPlan(defaultAlgorithm);
        }

        int highestPriority = matches.get(0).priority();
        List<FeePlanRule> winners = matches.stream()
                .filter(rule -> rule.priority() == highestPriority)
                .toList();

        if (winners.size() != 1) {
            throw new AmbiguousFeePlanException(context, highestPriority);
        }

        return new DeliveryPlan(winners.get(0).algorithm());
    }
}
~~~

This example uses rules to select the plan; the rules do not calculate fees. Ensure the list is sorted and rules sharing the same priority are evaluated consistently. If multiple rules match at the highest priority, the system signals ambiguity instead of silently picking the first item.

Do not use priority to paper over conflicting rules. If two conditions should never hold simultaneously, enforce that invariant in configuration or tests. If the business intends one rule to override another, document the rationale and test the priority order.

## 8. Composition Root wires the algorithms

In a Spring application, you can register each policy as a bean and inject the list into the registry:

~~~java
@Component
public final class StandardShippingFeePolicy
        implements ShippingFeePolicy {
    // Implementation as shown above
}

@Component
public final class ExpressShippingFeePolicy
        implements ShippingFeePolicy {
    // Implementation as shown above
}

@Component
public final class BulkyShippingFeePolicy
        implements ShippingFeePolicy {
    // Implementation as shown above
}

@Configuration
class ShippingFeeConfiguration {
    @Bean
    FeePolicyRegistry feePolicyRegistry(
            List<ShippingFeePolicy> policies
    ) {
        return new FeePolicyRegistry(policies);
    }
}
~~~

Spring is only visible in the configuration/adapter layer. `ShippingFeeCalculator` depends on `FeePolicyRegistry`, not `ApplicationContext`, and does not call `getBean` by name. In applications without Spring, the composition root builds the list of strategies and passes it into the registry.

The wiring point is where new implementations are added. It centralizes configuration without turning the calculator into something that knows every algorithm.

## 9. When surcharges stack instead of choosing one algorithm

Not every pricing variation is a mutually exclusive algorithm. Some charges apply on top of the base formula:

- Remote area surcharge.
- Weekend surcharge.
- Fragile handling fee.
- Member discount.
- Promotional free shipping.

If each item is an independent modifier, do not create a new `FeeAlgorithm` for every combination like `STANDARD_REMOTE_MEMBER_WEEKEND`. The number of combinations grows exponentially and the registry will bloat.

You can separate the base strategy from surcharges/discounts:

~~~java
public interface FeeAdjustment {
    AdjustmentResult apply(
            FeeInput input,
            FeeQuote currentQuote
    );
}
~~~

~~~java
public record AdjustmentResult(FeeQuote quote) {}
~~~

The calculator can apply a list of adjustments in a well-defined order:

~~~java
public final class ShippingPriceService {
    private final ShippingFeeCalculator calculator;
    private final List<FeeAdjustment> adjustments;

    public ShippingPriceService(
            ShippingFeeCalculator calculator,
            List<FeeAdjustment> adjustments
    ) {
        this.calculator = calculator;
        this.adjustments = List.copyOf(adjustments);
    }

    public FeeQuote quote(DeliveryPlan plan, FeeInput input) {
        FeeQuote quote = calculator.calculate(plan, input);
        for (FeeAdjustment adjustment : adjustments) {
            quote = adjustment.apply(input, quote).quote();
        }
        return quote;
    }
}
~~~

This snippet illustrates an adjustment pipeline. In a real implementation, define the application order, stacking rules, rounding rules, and breakdown explanation. Whether discounts apply before surcharges or surcharges apply after discounts is part of the business contract and requires tests.

You can use Chain of Responsibility or Decorator when each step genuinely transforms the result and order matters. If surcharges are independent, commutative, and non-interacting, a list of pure components can be simpler.

## 10. Distinguish Strategy, Rule, and Chain of Responsibility

These patterns can coexist while solving different problems:

| Pattern | Question solved | Example |
| --- | --- | --- |
| Strategy | Which algorithm to use for a task? | Calculate standard vs. express fee |
| Rule/Policy | Which business conditions determine selection? | Remote area requires a special plan |
| Registry/Factory | Which implementation to look up by key? | Look up `FeeAlgorithm` to get policy |
| Chain of Responsibility | Which handlers must a request pass through? | Check eligibility then apply surcharges |
| Decorator | Wrap behavior to add a cross-cutting responsibility? | Add logging, caching, or metrics to calculator |

Do not use Chain of Responsibility for mutually exclusive algorithms when a registry key suffices. Conversely, do not create a separate Strategy for every surcharge combination when they can be applied independently.

## 11. Add a new algorithm without editing the calculator

Suppose the product needs to add a weekend delivery algorithm. The process can be:

1. Define semantics: which days count as weekend, do holidays apply, and does the fee add to or replace the base formula?
2. Decide whether this is a base algorithm or an adjustment.
3. If it is a base algorithm, add `WEEKEND` to the internal enum or appropriate policy identifier.
4. Create `WeekendShippingFeePolicy` implementing `ShippingFeePolicy`.
5. Register the implementation at the composition root.
6. Add a plan selection rule if the system chooses the weekend policy automatically.
7. Write unit tests for the formula and date/time boundaries.
8. Run the shared contract tests on the new policy.
9. Run resolver tests to verify selection conditions.
10. Verify existing consumers experience no semantic changes.

The calculator stays untouched:

~~~java
public FeeQuote calculate(DeliveryPlan plan, FeeInput input) {
    return registry.require(plan.feeAlgorithm()).calculate(input);
}
~~~

This is the benefit of isolating the axis of variation. A new algorithm is added via implementation and wiring; stable orchestration code does not need to know formula details.

However, if the new algorithm requires a completely different input or has semantics incompatible with `FeeInput`, consider a dedicated capability contract. Do not force every algorithm into one interface just to avoid modifying code.

## 12. Test each algorithm independently

Each policy needs tests covering representative cases:

- Base values and typical inputs.
- Zero weight or zero distance if permitted.
- Boundary values, minimum and maximum thresholds.
- Currency mismatches.
- Negative values or invalid data.
- Rounding rules.
- Determinism: identical input and identical rate card produce identical output.

For example:

~~~java
class BulkyShippingFeePolicyTest {
    private final BulkyShippingFeePolicy policy =
            new BulkyShippingFeePolicy();

    @Test
    void usesVolumetricWeightWhenItExceedsActualWeight() {
        Currency vnd = Currency.getInstance("VND");
        FeeInput input = new FeeInput(
                Money.of("10000", vnd),
                new BigDecimal("2"),
                new BigDecimal("5"),
                new BigDecimal("8")
        );

        FeeQuote quote = policy.calculate(input);

        Money expected = Money.of("10000", vnd)
                .add(Money.of("5000", vnd)
                        .multiply(new BigDecimal("8")))
                .add(Money.of("1000", vnd)
                        .multiply(new BigDecimal("5")));
        assertEquals(expected, quote.amount());
    }
}
~~~

This test verifies the exact trait of bulky items: using volumetric weight when it exceeds actual weight. It does not need to boot Spring or construct a registry.

## 13. Test the Registry and policy selection

The registry should be tested for:

- Every key maps to the right implementation.
- Registering two implementations under the same key is rejected.
- An unregistered key produces a clear error.
- Empty lists or missing defaults are handled per application policy.

The resolver should be tested for:

- When no rule matches, the default is used if allowed by the contract.
- When one rule matches, the right algorithm is chosen.
- When multiple rules match, the published priority selects the winner.
- When two rules at the same priority match, ambiguity is reported.
- Changing zone or item type changes the resolved plan as required.

Example ambiguity test:

~~~java
@Test
void rejectsTwoMatchingRulesAtSamePriority() {
    FeePlanRule first = rule(10, context -> true, FeeAlgorithm.EXPRESS);
    FeePlanRule second = rule(10, context -> true, FeeAlgorithm.BULKY);
    DeliveryPlanResolver resolver = new DeliveryPlanResolver(
            List.of(first, second),
            FeeAlgorithm.STANDARD
    );

    assertThrows(
            AmbiguousFeePlanException.class,
            () -> resolver.resolve(aShippingContext())
    );
}
~~~

In the illustrative test, `rule(...)` is a fixture factory creating a `FeePlanRule` from a priority, predicate, and algorithm; `aShippingContext()` constructs valid test data. These fixtures live in test sources, not as production dependencies of the resolver.

Do not let bean registration order determine the algorithm randomly. If order matters, declare explicit priority and test it. If there is no priority, require a single unique match.

## 14. Shared contract tests for Strategies

Policies implementing `ShippingFeePolicy` can share a contract test suite:

~~~java
abstract class ShippingFeePolicyContract {
    protected abstract ShippingFeePolicy policy();
    protected abstract FeeInput validInput();

    @Test
    void returnsAmountInTheSameCurrencyAsInput() {
        FeeInput input = validInput();

        FeeQuote quote = policy().calculate(input);

        assertEquals(
                input.baseFee().currency(),
                quote.amount().currency()
        );
    }

    @Test
    void neverReturnsNegativeFeeForValidInput() {
        FeeQuote quote = policy().calculate(validInput());

        assertTrue(quote.amount().amount().signum() >= 0);
    }
}
~~~

Each concrete policy can run the contract suite via a test subclass or factory. Contract tests do not replace unit tests for specific formulas; they verify that implementations obey shared commitments.

## 15. Integration tests and configuration boundaries

Unit tests prove formulas work, but not that the application actually registered the policies. A wiring or integration test is needed to verify:

- All required policies are discovered/registered.
- The registry contains every key the resolver can produce.
- There are no duplicate keys.
- Rate card configuration binds properly.
- A real request flows through the API, resolver, calculator, and right strategy.
- Feature flags or rollout configs do not select the wrong algorithm.

If rates are stored in a database or external config, adapter tests must verify versions, effective dates, and currencies. Do not mock out the entire registry in an integration test whose goal is to verify real wiring.

## 16. Where should frequently changing pricing data live?

Algorithms and pricing data change at different cadences:

- Algorithms describe how to compute: formulas, applicability conditions, and combination rules.
- Rate cards describe parameters: base fees, per-kg/km rates, zone multipliers, and effective windows.

If rates update weekly while formulas rarely change, store rate cards in versioned configuration or storage instead of creating a new class for every rate adjustment.

For example:

~~~java
public record ShippingRateCard(
        FeeAlgorithm algorithm,
        Money baseFee,
        BigDecimal perKgRate,
        BigDecimal perKmRate,
        Instant validFrom,
        Instant validUntil
) {}
~~~

The policy receives the rate card via an appropriate port or constructor dependency. Define how the version is selected when generating a quote. If a quote must stay locked once an order is confirmed, store a snapshot or rate-card version so recalculating does not alter the committed amount.

Do not turn rate cards into an untyped map without a schema. Validate overlapping effective windows, units, currencies, and negative values.

## 17. Avoid extension approaches that introduce new coupling

Some refactorings appear to remove `if/else` chains while leaving coupling behind:

### A giant Factory containing all conditions

If a factory has hundreds of branches by region, item type, customer, and promotion, the conditional chain merely relocated. Separate plan selection into rules with clear owners, tests, and priorities; keep calculation strategies independent.

### One Strategy knowing all other Strategies

If each policy calls another policy or checks concrete classes, implementations couple to one another again. Let the calculator, pipeline, or resolver orchestrate through interfaces.

### One interface with many unrelated methods

If every policy has to implement `calculateStandard`, `calculateExpress`, and `calculateBulky`, the extension point has missed its purpose. A policy should represent one clear algorithm or capability.

### Using arbitrary strings as keys

Keys such as `"fast"`, `"FAST_SHIPPING"`, or `"express-v2"` can drift and fail only at runtime. Use internal enums/value objects or validated, versioned identifiers.

### Silent fallback on missing policy

If `EXPRESS` is unregistered and the system silently falls back to `STANDARD`, customers may be mischarged or given false delivery promises. Missing policies should raise a clear error unless fallback is explicitly defined by the business.

### Using Strategy for every surcharge

If surcharges can stack independently, create one base strategy for the core formula and an adjustment pipeline. Do not create a separate algorithm for every combination.

## 18. When to keep a simple if/else?

Strategy is not mandatory. You can keep local conditionals when:

- There are only two cases with no sign of growth.
- Differences are trivial with no distinct algorithm.
- Branches always change together for the exact same rule.
- Splitting classes would fragment reading flow without creating a meaningful boundary.

Consider extracting Strategy when:

- Each branch has substantial independent formulas or data.
- Multiple consumers need the same algorithm.
- Algorithms have different owners, rates of change, or dependencies.
- Adding a new branch frequently modifies multiple existing sections.
- Each algorithm needs to be tested without initializing the entire service.

Decisions should be driven by cost of change and testability, not a rule saying "every `if` must become a pattern."

## 19. Workflow for adding a fee calculation algorithm

When receiving a new requirement, follow this sequence:

1. **Describe the business rule.** Document clearly who the algorithm applies to, when it applies, and what the result means.
2. **Separate selection and calculation.** Decide who determines the plan and who executes the formula.
3. **Verify the contract.** Check whether shared input/output types carry sufficient semantics; avoid unnecessary optional fields.
4. **Create the Strategy.** Place the formula and its specific data inside the new implementation.
5. **Register the key.** Add the mapping in the registry/composition root and check for duplicates.
6. **Update the resolver if needed.** Only modify where plan selection is owned.
7. **Extract adjustments if appropriate.** Independent surcharges/discounts should be separate steps rather than algorithm combinations.
8. **Write unit and contract tests.** Cover formulas, boundaries, currencies, rounding, and shared contracts.
9. **Verify wiring.** Confirm the new strategy is registered and selectable.
10. **Run consumer regressions.** Check flows consuming quotes and ensure existing algorithms remain unchanged.

Review checklist:

- Is the axis of variation clearly identified?
- Is plan selection separated from the calculation formula?
- Does each strategy have a single responsibility and a unique key?
- Is the shared contract expressive enough without superfluous optional fields?
- Does the registry detect duplicate keys and missing keys?
- Does the resolver handle defaults, priorities, and ambiguity explicitly?
- Are additive surcharges separated from mutually exclusive algorithms?
- Are rate cards versioned with effective windows?
- Do tests cover formulas, boundaries, and contracts?
- Does wiring/CI catch unregistered strategies?
- Does the change preserve behavior for existing algorithms?

## 20. Conclusion

When adding fee calculation algorithms, identify which part is policy selection and which part is the calculation formula. Strategy encapsulates each algorithm behind a shared contract; a registry maps keys to implementations; a resolver owns plan selection rules; the composition root wires implementations together. Independent surcharges can be handled by an adjustment pipeline instead of turning every combination into its own algorithm.

This design enables adding a fee type by adding an implementation and registering it, while the calculator and consumers continue using a stable contract. Business conditions still exist, yet they live where the decision is owned and are tested for priority and ambiguity. As a result, changing one algorithm rarely ripples to others, and the system remains extensible without building a sprawling central conditional chain.
