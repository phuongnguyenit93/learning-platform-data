# Benefits in Extensibility, Replaceability, and Testability

Bridge is a structural design pattern that separates an **abstraction** (the part describing behavior at the business level) from its **implementation** (the part carrying out that behavior). The two parts are linked through composition: the abstraction holds a reference to an implementation interface and delegates the appropriate work to the injected object.

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE` module, the goal of this organization is to let two dimensions of variation evolve independently. When both the business type and the execution mechanism have multiple choices, Bridge avoids creating a subclass for every inheritance combination while making replacing the implementation and testing the abstraction simpler.

## The Problem: Two Dimensions of Variation Cause Class Counts to Grow Rapidly

Suppose a notification system has three notification types: regular, urgent, and acknowledged. The system also needs to deliver via four channels: email, SMS, webhook, and mobile app.

If inheritance is used to represent each combination, we might have to create classes such as `ThongBaoThuongQuaEmail`, `ThongBaoThuongQuaSms`, `ThongBaoKhanCapQuaEmail`, `ThongBaoKhanCapQuaSms`, etc. With (n) notification types and (m) delivery channels, the number of combined classes can approach (n \times m). Whenever a notification type is added, we have to revisit every channel; whenever a channel is added, we have to create variants for every notification type.

Bridge separates the two dimensions into two smaller hierarchies:

- The abstraction side represents the notification types and their business rules.
- The implementation side represents the delivery channels and how they carry out the sending operation.

Instead of encoding every combination via subclasses, the client pairs an abstraction with an implementation through composition. The core class count is usually close to (n + m), plus necessary supporting classes. This is a way to reduce coupling between dimensions of variation, not a guarantee that every system has that exact number of classes.

## Bridge Structure

The example below uses the following roles:

| Role | Responsibility in Example |
|---|---|
| Abstraction | `ThongBao` holds shared behavior and a reference to `KenhGui`. |
| Refined Abstraction | `ThongBaoThuong` and `ThongBaoKhanCap` add rules for each notification type. |
| Implementor | `KenhGui` defines the notification delivery contract. |
| Concrete Implementor | `KenhEmail`, `KenhSms` realize the contract using specific channels. |

```mermaid
classDiagram
    direction LR
    class ThongBao {
        -KenhGui kenh
        +gui(nguoiNhan, noiDung)
    }
    class ThongBaoThuong
    class ThongBaoKhanCap
    class KenhGui {
        <<interface>>
        +gui(nguoiNhan, tieuDe, noiDung)
    }
    class KenhEmail
    class KenhSms
    ThongBao <|-- ThongBaoThuong
    ThongBao <|-- ThongBaoKhanCap
    ThongBao o--> KenhGui : composition
    KenhGui <|.. KenhEmail
    KenhGui <|.. KenhSms
```

The key point is that `ThongBao` knows the `KenhGui` contract, without needing to know whether delivery happens via email or SMS. Conversely, `KenhEmail` and `KenhSms` only need to fulfill the contract; they do not need to know what rules make a notification urgent.

## Java Example: Separating Notification Type from Delivery Channel

First, define the interface on the implementation side and the abstraction holding a reference to that interface:

```java
import java.util.Objects;

interface KenhGui {
    void gui(String nguoiNhan, String tieuDe, String noiDung);
}

abstract class ThongBao {
    private final KenhGui kenh;

    protected ThongBao(KenhGui kenh) {
        this.kenh = Objects.requireNonNull(kenh);
    }

    public abstract void gui(String nguoiNhan, String noiDung);

    protected final void guiQuaKenh(
            String nguoiNhan, String tieuDe, String noiDung) {
        kenh.gui(nguoiNhan, tieuDe, noiDung);
    }
}
```

`ThongBao` contains the shared business-level processing flow and provides the delegation point `guiQuaKenh`. The two notification types can apply different rules without depending on the delivery channel:

```java
final class ThongBaoThuong extends ThongBao {
    ThongBaoThuong(KenhGui kenh) {
        super(kenh);
    }

    @Override
    public void gui(String nguoiNhan, String noiDung) {
        guiQuaKenh(nguoiNhan, "Notification", noiDung);
    }
}

final class ThongBaoKhanCap extends ThongBao {
    ThongBaoKhanCap(KenhGui kenh) {
        super(kenh);
    }

    @Override
    public void gui(String nguoiNhan, String noiDung) {
        guiQuaKenh(
                nguoiNhan,
                "[URGENT] Immediate action required",
                noiDung + "\nPlease prioritize handling.");
    }
}
```

Implementations handle the delivery details of each channel. The simplified example uses `System.out` for illustration; in a real application, each class can call the corresponding SDK or service:

```java
final class KenhEmail implements KenhGui {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf(
                "[EMAIL] To: %s | %s | %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}

final class KenhSms implements KenhGui {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf(
                "[SMS] To: %s | %s: %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}
```

Clients can pair the same notification type with different channels:

```java
ThongBao thongBaoEmail = new ThongBaoKhanCap(new KenhEmail());
thongBaoEmail.gui("ops@example.com", "Server is experiencing an issue.");

ThongBao thongBaoSms = new ThongBaoKhanCap(new KenhSms());
thongBaoSms.gui("0900000000", "Server is experiencing an issue.");
```

Urgency marking rules are written only in `ThongBaoKhanCap`. Sending via email or SMS is decided by the passed-in implementation. If the channel needs to be changed during configuration startup, simply provide a different implementation; the abstraction does not need code changes. If changing the channel on the same object at runtime is required, design an explicit channel-swapping API and consider thread safety when the object is shared across multiple threads.

## Extensibility Benefits

Bridge is most useful when the two dimensions change relatively independently. With the example above:

| New Requirement | Part to Add | Part Usually Unchanged |
|---|---|---|
| Add `ThongBaoCoXacNhan` type | A new refined abstraction containing acknowledgment rules. | Existing email and SMS channels, if the delivery contract still meets requirements. |
| Add `KenhWebhook` | A new concrete implementor of `KenhGui`. | Existing notification types. |
| Change email provider | Email implementation or configuration constructing the implementation. | Business rules in `ThongBaoThuong` and `ThongBaoKhanCap`. |

As a result, changes are localized to the appropriate dimension of variation. The team developing notification types can focus on business policies; the integration team can focus on communicating with delivery services. Both sides still need to agree on the `KenhGui` contract.

Extensibility does not mean every change leaves existing code untouched. If a new requirement cannot be expressed by the `KenhGui` contract yet, the interface and related implementations may need to be updated. Therefore, design the contract clearly enough for stable responsibilities, and avoid leaking provider-specific details into the shared abstraction.

## Implementation Replaceability Benefits

Because the abstraction depends only on `KenhGui`, the implementation can be swapped at the object assembly point (composition root), via configuration, or via a factory. This is useful when:

- Switching from one email provider to another.
- Choosing SMS or webhook based on deployment environment.
- Using a fake implementation in development and testing environments.
- Preserving business rules while changing integration libraries or infrastructure.

Safe replacement relies on the contract: every `KenhGui` must adhere to the same semantics for parameters, errors, and delivery results. If an implementation silently ignores errors or interprets parameters differently, replaceability exists only on paper.

## Testability Benefits

Composition allows testing the abstraction without network connections or initializing real email/SMS services. In unit tests, pass a fake implementation to capture calls and verify business rules:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

final class KenhGuiGiaLap implements KenhGui {
    String nguoiNhan;
    String tieuDe;
    String noiDung;

    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        this.nguoiNhan = nguoiNhan;
        this.tieuDe = tieuDe;
        this.noiDung = noiDung;
    }
}

class ThongBaoKhanCapTest {
    @Test
    void themTieuDeVaNoiDungUuTienTruocKhiUyThac() {
        KenhGuiGiaLap kenhGiaLap = new KenhGuiGiaLap();
        ThongBao thongBao = new ThongBaoKhanCap(kenhGiaLap);

        thongBao.gui("ops@example.com", "Server stopped responding.");

        assertEquals("ops@example.com", kenhGiaLap.nguoiNhan);
        assertEquals("[URGENT] Immediate action required", kenhGiaLap.tieuDe);
        assertEquals(
                "Server stopped responding.\nPlease prioritize handling.",
                kenhGiaLap.noiDung);
    }
}
```

The test above verifies that `ThongBaoKhanCap` formats the information and delegates the right data to the contract. It does not prove that an email or SMS is actually delivered successfully. Each concrete implementor still needs to be tested separately, such as contract tests with a fake SDK or integration tests in an appropriate environment.

Testing should be split into layers of responsibility:

1. **Abstraction unit tests:** use fakes to verify business rules, subjects, bodies, and delegation.
2. **Implementation unit tests:** verify how concrete implementors translate data to the channel's SDK or client.
3. **Integration tests:** confirm configuration, authentication, and communication with external services when needed.

This separation helps isolate failures faster. When an abstraction unit test fails, we can focus on business rules; when an integration test fails, we can focus on configuration or external services.

## Distinguishing Bridge from Adapter and Strategy

These three patterns can all use composition and interfaces, yet they solve different problems:

| Pattern | Core Problem | Design Intent |
|---|---|---|
| **Bridge** | Two dimensions of variation need to evolve independently. | Separate abstraction from implementation via a contract designed so both sides can expand separately. |
| **Adapter** | Client and an existing class/service have incompatible interfaces. | Convert an existing interface into the interface the client expects. |
| **Strategy** | An object needs to choose among multiple algorithms for the same task. | Encapsulate interchangeable algorithms and allow selecting the appropriate algorithm. |

For example, `KenhGui` in Bridge is a long-lived implementation axis of the notification system. If an existing messaging library has a `sendMessage(...)` method that does not match `KenhGui.gui(...)`, we can place an Adapter in front of that library to translate calls. On the other hand, if the system needs to choose an express or economy shipping fee algorithm for the same order, Strategy is the more direct choice.

The boundary between patterns sometimes depends on design intent. A structure using interfaces and composition is not by itself enough to conclude it is Bridge; look at whether the system is separating two dimensions of variation, adapting an incompatible interface, or swapping an algorithm.

## When to Use Bridge and What to Consider

Consider Bridge when:

- There are at least two dimensions of variation likely to change independently.
- Using inheritance to represent every combination would cause the number of subclasses to grow rapidly.
- You want to replace implementations without modifying business logic.
- You need to test the abstraction independently of external infrastructure.

Bridge adds an interface, a delegated object, and a layer of indirection to the structure. For a simple behavior with only one stable dimension of variation, this cost may outweigh the benefit. Do not create a Bridge just to have another interface; use it when independence between abstraction and implementation solves a real pressure of change.

When applying it, clearly identify the two dimensions of variation, place the contract at an appropriate boundary, inject the implementation via constructor or factory, and verify that each side can evolve without knowing internal details of the other. That is the basis for Bridge to improve extensibility, replaceability, and testability over the long term.
