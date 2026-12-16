# Preserving Business Invariants When Adding a New Abstraction

Bridge allows adding abstraction variants without creating a subclass for each implementation. However, every new abstraction must still uphold the business rules that clients depend on. If a subclass bypasses input validation, drops required information, or changes an operation's meaning, the design may be structurally extensible yet no longer behaviorally correct.

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE** module, the abstraction holds business-level policy and collaborates with the implementation via composition. When adding a refined abstraction, you must keep shared invariants in the base abstraction, validate invariants specific to the new variant, and ensure the concrete implementor receives a valid request with complete semantics.

## What Is a Business Invariant?

An invariant is a condition that must always hold at boundaries specified by the design—such as after an object is constructed and before or after a public operation completes. Invariants protect state and business meaning throughout the object's lifecycle.

For a notification-sending system, some shared invariants might be:

- The recipient must have a value and not consist solely of whitespace.
- The notification content must have a value and not consist solely of whitespace.
- Every message must have a valid priority.
- Metadata must be valid and must not be mutated unexpectedly after sending.
- Every delivery channel must preserve the meaning of the recipient, content, and priority according to the contract.

A refined abstraction can add its own invariants. For example, a security notification must carry an incident code for the recipient to look up. That specific condition is validated when constructing the security notification object; it must not weaken or drop the shared invariants of all notifications.

## Distinguishing Three Layers of Responsibility

When designing Bridge, distinguish:

| Where to place the rule | Example | Reason |
|---|---|---|
| Base abstraction | Recipient and content cannot be empty; priority is always valid. | Every business variant must obey these. |
| Refined abstraction | Security notifications must have an incident code; urgent notifications have high priority. | These rules apply only to a specific business variant. |
| Concrete implementor | Email maps priority to a header; SMS represents priority using a prefix or metadata per channel convention. | This is how each infrastructure channel executes while preserving contract semantics. |

Do not place shared business rules inside each delivery channel, because when a new channel is added you may forget to repeat a critical check. Likewise, do not put email or SMS SDK details into the abstraction, because changing providers would force business logic to change as well.

## Bridge Structure Protecting Invariants

The example uses the ThongBao abstraction, two refined abstractions ThongBaoThuong and ThongBaoKhanCap, and KenhGui as the implementor. A new variant is ThongBaoBaoMat, which adds an incident-code requirement.

~~~mermaid
classDiagram
    class ThongBao {
        -KenhGui kenh
        +gui(nguoiNhan, noiDung)
        #mucUuTien()
        #metadata()
    }
    class ThongBaoThuong
    class ThongBaoKhanCap
    class ThongBaoBaoMat {
        -String maSuCo
    }
    class KenhGui {
        <<interface>>
        +gui(ThongDiep)
    }
    class KenhEmail
    class KenhSms
    class ThongDiep {
        +String nguoiNhan
        +String noiDung
        +MucUuTien uuTien
        +Map metadata
    }
    ThongBao <|-- ThongBaoThuong
    ThongBao <|-- ThongBaoKhanCap
    ThongBao <|-- ThongBaoBaoMat
    ThongBao o--> KenhGui
    KenhGui <|.. KenhEmail
    KenhGui <|.. KenhSms
    ThongBao ..> ThongDiep : creates valid message
~~~

The abstraction holds a reference to KenhGui and owns the shared sending workflow. Subclasses only supply business differences such as priority or extra metadata. Concrete implementors convert the already-valid message into the representation suited to their channel.

## Placing Shared Invariants in an Immutable Data Object

One way to protect data is to create an intermediate data type whose constructor validates all required conditions. The example below uses a Java 16+ record:

~~~java
import java.util.Map;
import java.util.Objects;

enum MucUuTien {
    THONG_THUONG,
    CAO,
    KHAN_CAP
}

record ThongDiep(
        String nguoiNhan,
        String noiDung,
        MucUuTien uuTien,
        Map<String, String> metadata) {

    ThongDiep {
        nguoiNhan = Objects.requireNonNull(
                nguoiNhan, "Recipient must not be null").strip();
        if (nguoiNhan.isBlank()) {
            throw new IllegalArgumentException(
                    "Recipient must not be blank.");
        }

        noiDung = Objects.requireNonNull(
                noiDung, "Content must not be null").strip();
        if (noiDung.isBlank()) {
            throw new IllegalArgumentException(
                    "Content must not be blank.");
        }

        Objects.requireNonNull(uuTien, "Priority must not be null");
        metadata = Map.copyOf(
                Objects.requireNonNull(metadata, "Metadata must not be null"));
    }
}
~~~

The constructor of ThongDiep normalizes whitespace in both text fields, rejects blank values, and creates an immutable copy of metadata. Consequently, every successfully constructed ThongDiep satisfies these invariants. Concrete implementors receive a validated object instead of loose parameters that might be inconsistent.

An immutable data object also prevents a delivery channel from mutating shared metadata after the abstraction constructs the message. If the content needs to change, create a new ThongDiep and re-validate invariants through its constructor.

## Keeping the Shared Sending Flow in the Base Abstraction

The implementation interface needs to describe the send operation and contract errors:

~~~java
import java.util.Objects;

enum KenhGuiErrorCode {
    UNAVAILABLE,
    TIMEOUT,
    RECIPIENT_REJECTED,
    UNSUPPORTED_FEATURE
}

final class KenhGuiException extends Exception {
    private final KenhGuiErrorCode code;

    KenhGuiException(
            KenhGuiErrorCode code,
            String message,
            Throwable cause) {
        super(message, cause);
        this.code = Objects.requireNonNull(code);
    }

    public KenhGuiErrorCode code() {
        return code;
    }
}

interface KenhGui {
    void gui(ThongDiep thongDiep) throws KenhGuiException;
}
~~~

The abstraction can use a template method to keep the processing order stable. The public method is marked final, so subclasses cannot override it and bypass constructing a valid message:

~~~java
import java.util.Map;
import java.util.Objects;

abstract class ThongBao {
    private final KenhGui kenh;

    protected ThongBao(KenhGui kenh) {
        this.kenh = Objects.requireNonNull(kenh);
    }

    public final void gui(String nguoiNhan, String noiDung)
            throws KenhGuiException {
        ThongDiep thongDiep = new ThongDiep(
                nguoiNhan,
                noiDung,
                mucUuTien(),
                metadata());
        kenh.gui(thongDiep);
    }

    protected abstract MucUuTien mucUuTien();

    protected Map<String, String> metadata() {
        return Map.of();
    }
}
~~~

The shared flow always executes in the same order:

1. Obtain the priority defined by the refined abstraction.
2. Obtain additional metadata of the variant (if any).
3. Construct ThongDiep; the constructor validates the shared invariants.
4. Only when message construction succeeds does the abstraction call KenhGui.gui(...).

If the recipient or content is invalid, an exception is thrown before the delivery channel is ever invoked. This gives all variants the same input rules and prevents side effects in the implementation with invalid data.

## Adding a Refined Abstraction Without Breaking Shared Invariants

The two basic variants can supply different priority levels:

~~~java
final class ThongBaoThuong extends ThongBao {
    ThongBaoThuong(KenhGui kenh) {
        super(kenh);
    }

    @Override
    protected MucUuTien mucUuTien() {
        return MucUuTien.THONG_THUONG;
    }
}

final class ThongBaoKhanCap extends ThongBao {
    ThongBaoKhanCap(KenhGui kenh) {
        super(kenh);
    }

    @Override
    protected MucUuTien mucUuTien() {
        return MucUuTien.KHAN_CAP;
    }
}
~~~

Suppose we need to add a security notification type. This variant must have a non-blank incident code. It validates its own condition in its constructor and provides metadata to the shared sending workflow:

~~~java
final class ThongBaoBaoMat extends ThongBao {
    private final String maSuCo;

    ThongBaoBaoMat(KenhGui kenh, String maSuCo) {
        super(kenh);
        this.maSuCo = Objects.requireNonNull(
                maSuCo, "Incident code must not be null").strip();
        if (this.maSuCo.isBlank()) {
            throw new IllegalArgumentException(
                    "Security notification must have an incident code.");
        }
    }

    @Override
    protected MucUuTien mucUuTien() {
        return MucUuTien.KHAN_CAP;
    }

    @Override
    protected Map<String, String> metadata() {
        return Map.of("maSuCo", maSuCo);
    }
}
~~~

ThongBaoBaoMat adds its own invariant while still using the exact same final gui(...) method on the base class. Thus, a security notification must have an incident code, and at the same time must still have a valid recipient, valid content, and valid priority. There is no need to create a separate class for every combination of notification type and delivery channel.

## Concrete Implementors Must Preserve Message Semantics

The delivery channel is responsible for translating ThongDiep to a specific protocol or SDK. The contract should stipulate that implementations must preserve the meaning of recipient, content, priority, and metadata:

- KenhEmail may map priority to a provider header or priority field.
- KenhSms may use a prefix or metadata according to the receiving system's convention.
- Both must preserve the security notification's incident code so the receiving system can look it up.
- If a channel cannot represent a required attribute, it must report a contract error such as UNSUPPORTED_FEATURE; it must not silently drop the attribute or downgrade the priority.

Illustrative implementation skeleton:

~~~java
final class KenhEmail implements KenhGui {
    @Override
    public void gui(ThongDiep thongDiep) throws KenhGuiException {
        // Translate recipient, content, priority, and metadata
        // into the email provider's request.
        // Convert SDK exceptions into KenhGuiException.
    }
}

final class KenhSms implements KenhGui {
    @Override
    public void gui(ThongDiep thongDiep) throws KenhGuiException {
        // Translate the message into SMS format per contract.
        // Do not arbitrarily drop incident code or priority meaning.
    }
}
~~~

The classes above are illustrative skeletons; network communication depends on the actual SDK. The point to preserve is that the concrete implementor handles protocol details and error mapping, while the abstraction does not need to know provider class names or exceptions.

## Verifying a New Variant Through the Collaboration Flow

The client can pair any refined abstraction with any compatible concrete implementor:

~~~java
KenhGui kenhEmail = new KenhEmail();
ThongBao thongBaoBaoMat =
        new ThongBaoBaoMat(kenhEmail, "INC-2026-042");

thongBaoBaoMat.gui(
        "security@example.com",
        "Unusual login detected.");
~~~

Collaboration sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as ThongBaoBaoMat
    participant E as kenh: KenhGui
    Note over E: Runtime object is KenhEmail
    C->>A: new ThongBaoBaoMat(kenhEmail, maSuCo)
    Note over A: Validate incident code
    C->>A: gui(nguoiNhan, noiDung)
    activate A
    A->>A: mucUuTien() and metadata()
    A->>A: new ThongDiep(...)
    Note over A: Constructor validates shared invariants
    A->>E: gui(thongDiep)
    E-->>A: Complete or KenhGuiException
    A-->>C: Complete or exception
    deactivate A
~~~

In the diagram, KenhGui is the type of the reference held by the abstraction; the runtime object is KenhEmail. The subclass neither calls the email SDK directly nor bypasses ThongDiep's validating constructor. When swapped for KenhSms, the business flow in the abstraction remains identical; only the concrete implementor receiving the call changes.

## Substitution Principle: Preserving the Base Class Contract

When adding a refined abstraction, you must obey the Liskov Substitution Principle:

- A subclass must not impose stricter input conditions on inherited public operations.
- A subclass must uphold the outcomes and guarantees published by the base class.
- A subclass must not weaken postconditions, such as accepting a valid request but silently dropping content or altering priority.
- A subclass may add its own invariants, but must ensure the shared invariants of the base abstraction still hold.

In the example, ThongBaoBaoMat may require an additional incident code in its constructor because that is mandatory data specific to constructing this variant. Yet once the object is created, gui(nguoiNhan, noiDung) still accepts the same valid inputs as other notifications and still obeys the shared contract.

If a notification type requires an entirely different delivery mechanism—such as a digital signature or two-phase confirmation that the current KenhGui cannot express—do not force it into the contract by skipping steps. Intentionally extend the contract or separate another capability/interface to accurately describe that capability.

## Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Each subclass validates recipient and content on its own | Shared rules are duplicated and easily drift out of sync. | Keep shared validation in the base abstraction or an immutable data type. |
| A subclass overrides the shared send method and skips validation | One variant can produce invalid data. | Use a final template method and clearly scoped hooks. |
| Putting urgency rules into each email/SMS channel | Adding a new channel may omit applying the business rule. | Let the refined abstraction determine priority; the channel only maps its representation. |
| Implementation silently ignores unrecognized metadata | Critical business information is lost. | Specify required metadata in the contract and report UNSUPPORTED_FEATURE if unable to fulfill it. |
| Allowing the message object to be mutated after sending | One party can alter data another party is using. | Use immutable types and defensive copies for collections. |
| Putting every variant-specific condition into the base abstraction | The base class becomes a set of subtype-branching conditionals. | Place variant-specific invariants in the corresponding refined abstraction. |

## Testing Invariants and Substitutability

Shared invariants should be verified with a reusable test suite across all refined abstractions. Example using JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;

final class KenhGuiGiaLap implements KenhGui {
    ThongDiep daNhan;

    @Override
    public void gui(ThongDiep thongDiep) {
        daNhan = thongDiep;
    }
}

class ThongBaoTest {
    @Test
    void moiBienTheDeuTuChoiNguoiNhanRong() throws Exception {
        KenhGuiGiaLap kenh = new KenhGuiGiaLap();
        ThongBao[] cacLoai = {
            new ThongBaoThuong(kenh),
            new ThongBaoKhanCap(kenh),
            new ThongBaoBaoMat(kenh, "INC-42")
        };

        for (ThongBao thongBao : cacLoai) {
            assertThrows(
                    IllegalArgumentException.class,
                    () -> thongBao.gui("   ", "Valid content"));
        }

        assertNull(kenh.daNhan);
    }

    @Test
    void thongBaoBaoMatPhaiCoMaSuCo() {
        KenhGuiGiaLap kenh = new KenhGuiGiaLap();

        assertThrows(
                IllegalArgumentException.class,
                () -> new ThongBaoBaoMat(kenh, "  "));
    }

    @Test
    void thongBaoBaoMatGuiDuocMaSuCoVaMucUuTien() throws Exception {
        KenhGuiGiaLap kenh = new KenhGuiGiaLap();
        ThongBao thongBao = new ThongBaoBaoMat(kenh, "INC-42");

        thongBao.gui("security@example.com", "Needs inspection.");

        assertEquals(MucUuTien.KHAN_CAP, kenh.daNhan.uuTien());
        assertEquals("INC-42", kenh.daNhan.metadata().get("maSuCo"));
    }

    @Test
    void metadataKhongTheBiSuaSauKhiTaoThongDiep() {
        ThongDiep thongDiep = new ThongDiep(
                "ops@example.com",
                "Needs inspection.",
                MucUuTien.CAO,
                Map.of("maSuCo", "INC-42"));

        assertThrows(
                UnsupportedOperationException.class,
                () -> thongDiep.metadata().put("maSuCo", "INC-99"));
    }
}
~~~

This test suite confirms three things: all variants preserve shared input invariants; the security variant enforces its own condition; and data passed to the implementor preserves priority and metadata. In addition, a separate contract test is needed for KenhGui to verify that every concrete implementor preserves message semantics and maps errors per contract.

## Checklist Before Adding a Refined Abstraction

Before introducing a new variant into the system, check:

1. Which invariants apply to every abstraction?
2. Which invariants belong only to the new variant, and in which constructor or method are they validated?
3. Is the shared public flow protected so subclasses cannot bypass required validation?
4. Is the data passed through the implementor immutable and unmodifiable after creation?
5. Does the concrete implementor preserve the business semantics of the message?
6. Does the subclass preserve the input conditions and output guarantees of the base class?
7. Can the same invariant test suite be run across all refined abstractions and implementors?

A well-designed new abstraction extends business behavior while preserving shared commitments. Placing shared invariants at a stable boundary, variant-specific invariants in the refined abstraction, and protocol details in the concrete implementor keeps Bridge both easy to extend and business-correct.
