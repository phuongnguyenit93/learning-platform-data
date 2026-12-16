# The Subclass Explosion Problem When Combining Multiple Dimensions of Change with Inheritance

## Why Can Inheritance Cause the Number of Classes to Grow Rapidly?

Inheritance is useful when we want to represent an *is-a-kind-of* relationship and share behavior among types of the same nature. However, if inheritance is used to represent multiple independently changing dimensions at the same time, the number of subclasses can grow exponentially.

Consider a notification delivery system. The business domain has two dimensions of change:

- **Notification type:** regular notification and urgent notification.
- **Delivery channel:** email, SMS, and push notification.

If we create a class for every combination, we end up with classes such as `ThongBaoThuongQuaEmail`, `ThongBaoThuongQuaSMS`, `ThongBaoThuongQuaPush`, `ThongBaoKhanQuaEmail`, `ThongBaoKhanQuaSMS`, and `ThongBaoKhanQuaPush`.

| Notification Type | Email | SMS | Push |
|---|---|---|---|
| Regular | `ThongBaoThuongQuaEmail` | `ThongBaoThuongQuaSMS` | `ThongBaoThuongQuaPush` |
| Urgent | `ThongBaoKhanQuaEmail` | `ThongBaoKhanQuaSMS` | `ThongBaoKhanQuaPush` |

With 2 notification types and 3 delivery channels, this approach produces 2 × 3 = 6 concrete classes. Whenever a notification type or delivery channel is added, we have to consider creating classes for each related combination. If there are `m` variants in the first dimension and `n` variants in the second, the number of combinations can reach `m × n`. With three or more dimensions, the class count grows even faster.

The problem is not just the number of files. Each combined class typically mixes two responsibilities: the business rules of the notification type and the delivery details for a specific channel. Therefore:

- Adding a new channel may force modifying or creating classes for every notification type.
- Changing how urgent notifications are formatted may have to be repeated across multiple delivery classes.
- A new combination may copy nearly all the code from an old combination and change only a small part.
- Maintainers must locate the exact class representing each pair of variants before editing behavior.

Inheritance is being used to describe two axes of variation simultaneously, even though they can change independently. This is a sign to consider the Bridge pattern.

## How Does Bridge Separate the Two Dimensions of Change?

Bridge separates the **abstraction** (business-level abstraction) from the **implementation** (how the work is carried out), then connects them using composition. Each side can have its own hierarchy. The abstraction holds a reference to an implementor interface and delegates the corresponding work to that object.

In the notification example:

- The abstraction side describes regular notifications, urgent notifications, and subject-handling rules.
- The implementation side describes how to send via email, SMS, or push.
- A notification object contains a delivery channel object. We can pair any notification type with any channel compatible with the interface.

```mermaid
classDiagram
    class ThongBao {
        -KenhGuiThongBao kenh
        +gui(nguoiNhan, tieuDe, noiDung)
        #tieuDeHienThi(tieuDe)
    }
    class ThongBaoThuong
    class ThongBaoKhanCap
    class KenhGuiThongBao {
        <<interface>>
        +gui(nguoiNhan, tieuDe, noiDung)
    }
    class KenhEmail
    class KenhSMS
    class KenhPush

    ThongBao <|-- ThongBaoThuong
    ThongBao <|-- ThongBaoKhanCap
    KenhGuiThongBao <|.. KenhEmail
    KenhGuiThongBao <|.. KenhSMS
    KenhGuiThongBao <|.. KenhPush
    ThongBao o--> KenhGuiThongBao : delegation
```

The key relationship is that `ThongBao` **has a** `KenhGuiThongBao`. `ThongBao` does not need to know whether the concrete object is email, SMS, or push; it simply invokes the contract provided by the interface.

| Bridge Component | Role in Example |
|---|---|
| Abstraction | `ThongBao`: holds a reference to the delivery channel and provides shared business operations. |
| Refined Abstraction | `ThongBaoThuong`, `ThongBaoKhanCap`: extends or adjusts the rules of the notification type. |
| Implementor | `KenhGuiThongBao`: shared contract for the sending operation. |
| Concrete Implementor | `KenhEmail`, `KenhSMS`, `KenhPush`: implements the sending operation per channel. |

## Java Implementation Example

First, define the interface for the implementation side. This interface expresses the capability to send a notification without tying it to a specific provider or protocol.

```java
interface KenhGuiThongBao {
    void gui(String nguoiNhan, String tieuDe, String noiDung);
}

final class KenhEmail implements KenhGuiThongBao {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf("[EMAIL] To=%s | %s: %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}

final class KenhSMS implements KenhGuiThongBao {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf("[SMS] To=%s | %s: %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}

final class KenhPush implements KenhGuiThongBao {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf("[PUSH] To=%s | %s: %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}
```

Next, build the abstraction. This class receives the implementor via its constructor and delegates the sending operation to it. The `tieuDeHienThi` method serves as an extension point so notification types can adjust how the subject is displayed.

```java
import java.util.Objects;

abstract class ThongBao {
    private final KenhGuiThongBao kenh;

    protected ThongBao(KenhGuiThongBao kenh) {
        this.kenh = Objects.requireNonNull(kenh, "kenh must not be null");
    }

    public final void gui(String nguoiNhan, String tieuDe, String noiDung) {
        kenh.gui(nguoiNhan, tieuDeHienThi(tieuDe), noiDung);
    }

    protected String tieuDeHienThi(String tieuDe) {
        return tieuDe;
    }
}

final class ThongBaoThuong extends ThongBao {
    ThongBaoThuong(KenhGuiThongBao kenh) {
        super(kenh);
    }
}

final class ThongBaoKhanCap extends ThongBao {
    ThongBaoKhanCap(KenhGuiThongBao kenh) {
        super(kenh);
    }

    @Override
    protected String tieuDeHienThi(String tieuDe) {
        return "[URGENT] " + tieuDe;
    }
}
```

Finally, the client combines the two sides. The same `ThongBaoKhanCap` can use email or SMS; there is no need to create two separate classes for those two combinations.

```java
public class ViDuBridge {
    public static void main(String[] args) {
        ThongBao thongBaoThuong =
                new ThongBaoThuong(new KenhPush());
        ThongBao canhBaoQuaEmail =
                new ThongBaoKhanCap(new KenhEmail());
        ThongBao canhBaoQuaSms =
                new ThongBaoKhanCap(new KenhSMS());

        thongBaoThuong.gui("user-01", "Update", "System is ready.");
        canhBaoQuaEmail.gui("ops@example.com", "Server error", "Immediate check required.");
        canhBaoQuaSms.gui("0900000000", "Alert", "Service is currently interrupted.");
    }
}
```

In this example, `ThongBaoKhanCap` only contains rules for urgent notifications. It does not need to know how to compose an email or send an SMS. Likewise, the channel classes are only responsible for executing the sending operation for their channel; they do not need to know whether a notification is regular or urgent.

To use a different delivery method, the client passes a different implementor when creating the object, such as replacing `new KenhEmail()` with `new KenhSMS()`. Because the `kenh` reference in the example above is `final`, changing the channel creates a new notification object. If business requirements call for changing the channel on the same object at runtime, an explicit method to swap the implementor can be designed; in that case, synchronization rules and swap timing must be clearly defined, especially if the object is shared across multiple threads.

## How Does Bridge Reduce Class Count and Coupling?

With 2 notification types and 3 delivery channels, creating a class for each combination requires 6 concrete classes. With Bridge, we have 2 variant classes on the abstraction side and 3 variant classes on the implementation side; the objects are paired at runtime. When adding `KenhWebhook`, we add one new implementor. Existing notification classes can use the new channel immediately if the `KenhGuiThongBao` contract meets the needs.

| Change | Class per Combination | Using Bridge |
|---|---|---|
| Add a delivery channel | May need to add one class for every notification type. | Add one new implementor class. |
| Add a notification type | May need to add one class for every delivery channel. | Add one new refined abstraction. |
| Modify email sending logic | Risk of modifying multiple combined classes containing email logic. | Modify `KenhEmail` in one place. |
| Modify urgent notification rules | Risk of repeating edits across every channel. | Modify `ThongBaoKhanCap` in one place. |

If the two sides have `m` and `n` variants respectively, the number of concrete classes is typically close to `m + n` instead of having to create all `m × n` combinations. This is a perspective on design scale, not a guarantee that every Bridge system will always have that exact class count: special rules for specific combinations may still require dedicated handling.

The primary benefit is that the two dimensions of change have minimal direct dependency on each other. The abstraction side depends only on the implementor interface; the implementation side does not need to depend back on concrete notification classes. The client or application configuration decides how the two sides are wired together.

## Distinguishing Bridge from Adapter and Strategy

These three patterns can all appear as composition and interfaces, but they address different intents.

| Pattern | Core Problem | Typical Usage |
|---|---|---|
| **Bridge** | Two dimensions of variation need to evolve independently, yet inheritance is forcing them into combined classes. | Split abstraction and implementor into two hierarchies; connect them with a composition reference. |
| **Adapter** | An existing class or library provides an interface incompatible with what the client expects. | Wrap the existing object and translate calls or data so the two interfaces can work together. |
| **Strategy** | A context needs to select or replace an algorithm/behavior within the same family of goals. | Put each algorithm behind a shared strategy interface and delegate to the chosen strategy. |

For example, if an existing email-sending library has an API that does not match `KenhGuiThongBao`, we can write an **Adapter** to translate that API to our system's interface. Adapter resolves the incompatibility of an existing component.

If the system only needs to choose a fee calculation algorithm such as `TinhPhiTheoKhoangCach` or `TinhPhiCoDinh`, **Strategy** is the direct expression for swapping algorithms. Strategy focuses on a family of interchangeable behaviors within a single context.

In the notification example, **Bridge** is the right choice when we proactively separate two independent dimensions: notification type and delivery channel. A Bridge implementor may behave like a Strategy because the abstraction also delegates to a selected object. The distinction lies in design goal: Bridge organizes two hierarchies so they can evolve independently; Strategy encapsulates interchangeable algorithms for a context. Pattern names are not determined solely by whether the code has an interface and a reference field.

## When Should You Consider Bridge?

Bridge is often helpful when the following signs are present:

- An abstraction has multiple business variants and its execution also has multiple separate variants.
- Both groups of variants are likely to be added or changed independently.
- Existing classes mainly differ in combinations across the two dimensions, leading to duplicated code.
- Clients need to combine many valid variants without creating a class for every pair.
- Implementation details may vary by platform, provider, device, or runtime environment.

Do not add Bridge just to have extra interfaces and classes. If there is only one simple abstraction, one stable implementation, and no sign of a second dimension of variation, a Bridge design may make the code harder to follow than the benefit it provides.

## Steps to Refactor from Inheritance to Bridge

1. **List the dimensions of change.** Separate business rules from technical details. In the example, notification type and delivery channel are two distinct dimensions.
2. **Identify shared behavior on the implementation side.** Determine the operation every channel must provide, then create an interface such as `KenhGuiThongBao`.
3. **Create the concrete implementors.** Move email, SMS, or push sending code into its corresponding class.
4. **Create the abstraction holding the implementor.** Replace direct dependencies on concrete channel classes with a reference to the interface. The abstraction orchestrates business logic and delegates technical operations.
5. **Keep business variants in refined abstractions.** Subclasses such as `ThongBaoKhanCap` only express differences belonging to the notification type.
6. **Wire the two sides at instantiation.** The client, configuration, or dependency injection selects the appropriate notification type and delivery channel.
7. **Test the supported combinations.** Verify each notification type works with each compatible channel; test error cases for each implementor separately.

When refactoring, avoid having `ThongBao` check concrete class names with `if`, `switch`, or `instanceof` to decide how to send. If the abstraction must know about `KenhEmail` or `KenhSMS`, coupling between the two sides is creeping back. Also avoid recreating classes like `ThongBaoKhanQuaEmail` just to bridge the two sides, unless a specific combination genuinely has unique rules that the two independent dimensions cannot express.

## Key Takeaways

Inheritance becomes unwieldy when it must represent the Cartesian product of multiple independently changing dimensions. Bridge solves this by separating abstraction and implementation into two hierarchies, then connecting them with composition and delegation. As a result, we can add a business variant or an implementation mechanism without creating numerous classes for every combination. When choosing Bridge, make sure those two dimensions truly have reason to evolve independently and that the interface between them reflects the right shared contract.
