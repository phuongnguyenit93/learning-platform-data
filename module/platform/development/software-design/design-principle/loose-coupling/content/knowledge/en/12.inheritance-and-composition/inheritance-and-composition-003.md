# Evaluating `protected` and Internal State Interference

In object-oriented design, the `protected` keyword is commonly used to allow subclasses to access members of a parent class. This extension approach can be helpful when inheritance is an intentional part of the design. However, if data fields or internal methods are marked `protected` too broadly, subclasses can depend on how the parent class stores state and mutate that state themselves.

When many subclasses rely on internal details, the parent class struggles to change its implementation without breaking inheriting classes. More importantly, subclasses can bypass rules that the parent class uses to protect invariants. Therefore, `protected` must be evaluated in terms of access scope, intended extensibility, and the ability to interfere with state.

In the software design module on loose coupling, the goal is to keep collaboration contracts clear, reduce cascading impacts when implementations change, and use encapsulation to protect state. After this lesson, learners can explain the access scope of `protected`, identify risks when subclasses mutate internal state, choose safe extension points, and consider composition when inheritance creates overly tight coupling.

## 1. What Access Does `protected` Grant?

`protected` is an access level between `private` and `public`, though exact rules depend on the language. In Java, a `protected` member can be accessed:

- From any class in the same package, including classes that do not inherit from the declaring class.
- From subclasses in another package, subject to subclass access restrictions.

This means `protected` is not simply "`private` for subclasses." Within the same package, other classes can also access `protected` members. In another package, a subclass is allowed to access inherited members within its scope; for instance members, access also depends on the type of the reference expression. A subclass in another package can use `this.balance`, but cannot arbitrarily access `someAccount.balance` if `someAccount` only has the parent class type.

### 1.1. Comparing Access Levels in Java

| Access Level | Same Class | Same Package | Subclass in Another Package | Any Class in Another Package |
|---|---:|---:|---:|---:|
| `private` | Yes | No | No | No |
| No modifier (package-private) | Yes | Yes | No | No |
| `protected` | Yes | Yes | Yes, per subclass rules | No |
| `public` | Yes | Yes | Yes | Yes |

This table describes class members in Java. Other languages may define `protected` differently; when applying design principles, check the access rules of the language in use.

## 2. Why Can `protected` Expose Internal State?

When a data field is declared `protected`, subclasses can read and write that field directly within the limits allowed by the language. Subclasses therefore know how the parent class represents state and can themselves perform changes that the parent originally intended to control.

For example, a bank account holds a balance and provides a withdrawal operation:

```java
import java.math.BigDecimal;

public class Account {
    protected BigDecimal balance;

    public Account(BigDecimal openingBalance) {
        if (openingBalance == null || openingBalance.signum() < 0) {
            throw new IllegalArgumentException("Invalid opening balance");
        }
        this.balance = openingBalance;
    }

    public void withdraw(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Insufficient balance");
        }
        balance = balance.subtract(amount);
    }
}
```

A subclass might deduct a fee directly without calling `withdraw`:

```java
import java.math.BigDecimal;

public class PremiumAccount extends Account {
    public PremiumAccount(BigDecimal openingBalance) {
        super(openingBalance);
    }

    public void chargeMonthlyFee(BigDecimal fee) {
        // Directly interferes with state managed by the parent class.
        balance = balance.subtract(fee);
    }
}
```

If `fee` exceeds the balance, the subclass can make the balance negative. The parent class already had validation rules in `withdraw`, but the subclass bypassed them by writing directly to the `protected` field. An invariant of `Account` is no longer protected in a single place.

The risk is not limited to balance errors. When a subclass has permission to mutate internal fields, it can bypass history logging, limit checks, event emission, version updates, or synchronization of related data. The parent class struggles to guarantee that all changes follow the same workflow.

## 3. `protected` Creates an Implicit Contract with Subclasses

When a member is exposed as `protected`, subclasses can start relying on it. Even if documentation does not declare it a stable API, actual usage turns that member into part of the inheritance contract.

Subclasses can depend on:

- The name and type of the data field.
- How the parent class represents state.
- The order in which methods are called within a workflow.
- When the field is initialized or updated.
- Assumptions about null values, defaults, or intermediate states.
- The behavior of overridable methods.

For example, a subclass assumes `balance` is always updated immediately after every operation. If the parent class changes to storing the balance inside a `BalanceSnapshot` object, or delegates updates to a repository, subclasses directly accessing the old field will have to be updated accordingly.

This is a form of tight coupling between the parent class and its subclasses. The parent class is no longer free to change its implementation because subclasses depend on details that should have been hidden.

## 4. A Subtlety in Java's Access Rules

Suppose `Account` is in package `com.example.account`, while `PremiumAccount` is in package `com.example.premium`.

```java
// package com.example.account;
public class Account {
    protected BigDecimal balance;
}
```

```java
// package com.example.premium;
import com.example.account.Account;

public class PremiumAccount extends Account {
    void adjustOwnBalance(BigDecimal amount) {
        this.balance = this.balance.add(amount); // Allowed via this.
    }

    void inspectOtherAccount(Account other) {
        // other.balance; // Not allowed in a subclass in a different package.
    }
}
```

In another package, a subclass can access an inherited `protected` member through itself or a reference whose type is appropriately the subclass. It cannot freely access that member on arbitrary instances of the parent class. This rule limits access scope, but does not eliminate the design issue: the subclass can still directly interfere with its own state.

Another point to remember: within the same package, non-inheriting classes can also access `protected` members. Thus, using `protected` is not a way to restrict access solely to subclasses.

## 5. Impact on Encapsulation and Invariants

Encapsulation requires the component owning the state to control how that state is read and modified. `protected` fields weaken this principle by letting subclasses change state without going through controlled behavior.

Consider commonly affected invariants:

| Invariant | What Direct Interference Can Cause |
|---|---|
| Balance is non-negative | Subclass deducts funds without checking balance |
| Order status only transitions along valid flows | Subclass assigns status bypassing validation |
| Counter is not less than zero | Subclass decrements counter past limit |
| Collection contains no duplicates | Subclass inserts directly into internal list |
| Every change is audited | Subclass edits field without recording audit |
| Cache must stay synced with data source | Subclass changes data without invalidating cache |

If multiple subclasses can mutate state, each may implement rules slightly differently. When policy changes, the team must locate and update all subclasses while checking for any that may have skipped a safeguard.

## 6. `protected` Fields and `protected` Methods Carry Different Risk Levels

Not all `protected` members have the same impact.

- **`protected` fields:** generally high risk because they allow subclasses to depend directly on data representation and write arbitrarily.
- **Read-only `protected` methods:** can expose information needed by subclasses without allowing state mutation, though they still create a contract to maintain.
- **State-mutating `protected` methods:** can serve as a controlled extension point if they preserve invariants and their purpose is clearly documented.
- **Overridable `protected` methods:** allow subclasses to alter behavior within the parent class's workflow; preconditions/postconditions and invariants to preserve must be clearly specified.
- **`protected final` methods:** allow subclasses to call behavior without overriding it. This can be useful for controlled operations if the contract and scope are genuinely needed.

Thus, the question is not merely "should `protected` be used?" but also "what permissions do subclasses need, for what purpose, and do those permissions expose internal decisions?"

## 7. Reducing Interference with `private` State

If the parent class must protect its own state, keep fields `private` and expose business-meaningful behavior:

```java
import java.math.BigDecimal;

public class Account {
    private BigDecimal balance;

    public Account(BigDecimal openingBalance) {
        if (openingBalance == null || openingBalance.signum() < 0) {
            throw new IllegalArgumentException("Invalid opening balance");
        }
        this.balance = openingBalance;
    }

    public BigDecimal balance() {
        return balance;
    }

    public void deposit(BigDecimal amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    public void withdraw(BigDecimal amount) {
        requirePositive(amount);
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Insufficient balance");
        }
        balance = balance.subtract(amount);
    }

    private void requirePositive(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}
```

Subclasses can call `deposit` and `withdraw`, but cannot directly assign `balance`. Validation rules reside where state is owned. The getter only provides a readable value; it does not return a mutable reference allowing external mutation of state.

Changing `protected` to `private` may break subclasses currently accessing that field. When refactoring, identify usage sites and replace them with public behavior or a controlled extension point. Do not keep a field `protected` just to avoid editing subclasses if doing so continues exposing state.

## 8. When Is a `protected` Method a Reasonable Extension Point?

Inheritance can be used to let subclasses customize a specific step without accessing internal state. For example, a report exporter can control the overall workflow while letting subclasses define how content is produced:

```java
public abstract class ReportExporter {
    public final byte[] export(Report report) {
        validate(report);
        byte[] content = render(report);
        return addStandardHeader(content);
    }

    protected abstract byte[] render(Report report);

    private void validate(Report report) {
        if (report == null) {
            throw new IllegalArgumentException("Invalid report");
        }
    }

    private byte[] addStandardHeader(byte[] content) {
        // Add standard header...
        return content;
    }
}
```

Here, `render` is an intentional extension point. Subclasses receive needed data through parameters and return a result. They cannot directly mutate the exporter's internal state or skip validation and header addition controlled by the parent class.

A good extension point needs a clear contract:

- Describe its purpose and when the method is called.
- Define expected input data and output format.
- State preconditions, postconditions, possible errors, and invariants to preserve.
- Do not require subclasses to rely on the update order of internal fields.
- Expose only customization points that are genuinely necessary.

Do not call overridable methods from a parent class constructor if subclass behavior may depend on uninitialized state. Dispatching to a subclass before its constructor completes can create hard-to-detect bugs.

## 9. When to Choose Composition Over `protected`?

If the goal is to vary a policy or algorithm, composition usually establishes clearer boundaries than letting subclasses access parent state.

For example, instead of creating `PremiumAccount` to override or directly edit fee calculation inside `Account`, extract the fee policy:

```java
import java.math.BigDecimal;

interface WithdrawalFeePolicy {
    BigDecimal feeFor(BigDecimal amount);
}

class StandardWithdrawalFee implements WithdrawalFeePolicy {
    @Override
    public BigDecimal feeFor(BigDecimal amount) {
        return new BigDecimal("2.00");
    }
}

class NoWithdrawalFee implements WithdrawalFeePolicy {
    @Override
    public BigDecimal feeFor(BigDecimal amount) {
        return BigDecimal.ZERO;
    }
}

class WithdrawalService {
    private final WithdrawalFeePolicy feePolicy;

    WithdrawalService(WithdrawalFeePolicy feePolicy) {
        this.feePolicy = feePolicy;
    }

    void withdraw(Account account, BigDecimal amount) {
        BigDecimal fee = feePolicy.feeFor(amount);
        account.withdraw(amount.add(fee));
    }
}
```

`Account` continues protecting its balance via `withdraw`. `WithdrawalService` composes the account with a fee policy supplied through an abstraction. Policies can be swapped without needing subclasses to access the `balance` field.

This is also how **Dependency Inversion** is applied: `WithdrawalService` depends on the `WithdrawalFeePolicy` contract, while concrete policies implement that contract. **Dependency Injection** supplies `StandardWithdrawalFee`, `NoWithdrawalFee`, or another policy via constructor. In tests, a fake policy can be passed in to verify the withdrawal flow without creating a subclass just to alter fee calculation.

Composition fits when a variant is an independently replaceable behavior, when subclasses differ only in a few policies, or when inheritance forces subclasses to know too much about the parent's internal structure. Inheritance can still make sense when the "is-a" relationship is genuine and the parent contract is designed for extension.

## 10. Evaluating a Design Using `protected`

When reviewing a `protected` field or method, evaluate it against these questions:

| Question | If the Answer Is "Yes" |
|---|---|
| Can subclasses write directly to state? | Consider making the field `private` and providing controlled behavior. |
| Does the state participate in a business invariant? | The owner must control all mutation paths. |
| Do subclasses need to know internal data types? | Representation may be leaking and creating dependencies on change. |
| Can an overridable method affect the core workflow? | Define the extension contract and protect mandatory steps. |
| Do multiple subclasses use the same undocumented detail? | That detail has become an implicit contract that is hard to change. |
| Can the variant be replaced by a policy or collaborator? | Composition can reduce coupling and simplify testing. |

Do not merely count `protected` members. A class with one critical `protected` field like `balance` can still pose greater risk than a class with several well-designed, clearly documented `protected` hooks.

## 11. Testing to Protect State and Inheritance Contracts

Tests should cover both parent class invariants and behaviors that subclasses are permitted to extend.

1. **Unit tests for the parent class:** verify public operations always uphold invariants, including invalid inputs and boundary values.
2. **Tests for subclasses:** verify subclasses do not create invalid states and comply with the parent contract.
3. **Contract tests for the hierarchy:** if multiple implementations inherit from the same parent, run a shared behavioral test suite to verify guarantees hold.
4. **Extension point tests:** verify hooks are called at the right time, receive proper inputs, and cannot bypass mandatory workflow steps.
5. **Composition policy tests:** swap policies with fakes to verify behavior without needing subclasses to access internal state.

Do not test by directly reading `protected` fields just to assert an implementation detail. Verify state through public behavior or observable outcomes promised by the contract.

## 12. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Making all fields `protected` for subclass convenience | Subclasses can mutate state and depend on internal representation | Default to `private`; expose only necessary API |
| Thinking `protected` grants access only to subclasses | In Java, same-package classes can also access it | Consider both package scope and subclass scope |
| Returning mutable collections from getters | Subclasses can modify data through the reference | Return a copy/read-only view or provide specific behavior |
| Allowing overrides of invariant-protecting methods | Subclasses can alter core rules | Use non-overridable methods for mandatory steps and separately contracted hooks |
| Calling overridable hooks in constructors | Subclass code runs before state is fully initialized | Do not call overridable methods in constructors |
| Using inheritance just to swap an algorithm | Subclasses become bound to parent structure | Consider composition and policy/interface |

## 13. Review and Refactoring Process

When you discover `protected` allows interference with internal state, follow these steps:

1. **Identify exposed members.** Note fields, methods, packages, and subclasses using them.
2. **Identify related invariants.** Clarify which conditions could be broken if subclasses write directly.
3. **Find all read/write paths.** Distinguish read-only access from state mutation and overridden behavior.
4. **Choose the required contract.** Determine what operations or information subclasses genuinely need to extend.
5. **Encapsulate state.** Move fields to `private`; provide business-meaningful methods or narrow, documented hooks.
6. **Consider composition.** If subclasses only vary a policy, extract the policy or collaborator via an interface.
7. **Test the hierarchy and consumers.** Verify invariants, subclass behavior, and the ability to change implementation without breaking consumers.

Do not remove `protected` mechanically if it is an intentionally designed extension point with valid consumers. Narrow access to match actual needs and keep the contract clear.

## 14. Self-Assessment Checklist

- Does the `protected` field genuinely need to be accessed by subclasses?
- Is the member exposing state representation?
- Do classes in the same package have unintended access?
- Can subclasses bypass validation, auditing, or related updates?
- Does the `protected` method have a clear extension contract?
- Are invariant-protecting steps kept non-overridable when needed?
- Are calls to overridable hooks from constructors avoided?
- Could composition or a policy replace an overly tight inheritance relationship?
- Do tests verify behavior rather than internal field details?

## Conclusion

`protected` can support extension through inheritance, but it also widens the dependency surface and allows subclasses to interfere with state that the parent class must protect. `protected` fields are especially risky when data participates in invariants; `protected` methods also need clear contracts if subclasses are allowed to call or override them. Prefer `private` state, expose controlled behavior, open only genuinely needed hooks, and use composition when variations can be expressed through policies or collaborators. Combining invariant tests with inheritance contract tests helps reduce tight coupling, preserve state ownership, and improve maintainability.
