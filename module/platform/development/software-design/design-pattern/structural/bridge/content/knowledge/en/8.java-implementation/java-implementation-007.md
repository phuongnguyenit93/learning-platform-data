# Running combinations using client code against a shared abstraction API

One way to verify a Bridge design in Java is to write a client snippet that accepts only the abstraction type, then run that code against multiple abstraction and implementation combinations. If the client can execute the same scenario without knowing the specific remote class or specific device class, the two dimensions of variation have been connected through a stable contract.

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE** module, the abstraction describes high-level behavior and holds a reference to an implementor via composition. Refined abstractions extend domain functionality; concrete implementors perform operations specific to a platform or device. This lesson focuses on assembling and running those combinations in Java, as well as keeping client code using the shared API.

## Example goal

Build a remote control system with two dimensions of variation:

- **Control type:** basic remote and advanced remote.
- **Device:** TV and Bluetooth speaker.

Each control type can combine with each device. If inheritance were used to create a class for each combination, we might have to create **DieuKhienCoBanTivi**, **DieuKhienCoBanLoa**, **DieuKhienNangCaoTivi**, **DieuKhienNangCaoLoa**, and keep creating new classes whenever another device or control type is added.

With Bridge, we build two separate hierarchies:

| Dimension | Abstraction / Implementor | Variants |
|---|---|---|
| Control | **DieuKhien** | **DieuKhienCoBan**, **DieuKhienNangCao** |
| Device | **ThietBi** | **Tivi**, **LoaBluetooth** |

Client code uses **DieuKhien** to perform common operations. The object assembly point instantiates the concrete classes and passes the device into the control's constructor.

## Define the implementor contract

The **ThietBi** interface declares the operations every device must support:

~~~java
interface ThietBi {
    String tenThietBi();
    void bat();
    void tat();
    int layAmLuong();
    void datAmLuong(int muc);
}
~~~

This contract preserves common semantics for TVs and speakers. The abstraction does not need to know which library a device uses or how it stores state.

## Implement two concrete implementors

TV and speaker can have different initial volume levels, yet both fulfill the same contract:

~~~java
final class Tivi implements ThietBi {
    private final String ten;
    private boolean dangBat;
    private int amLuong = 20;

    Tivi(String ten) {
        this.ten = ten;
    }

    @Override
    public String tenThietBi() {
        return ten;
    }

    @Override
    public void bat() {
        dangBat = true;
        System.out.println("TV [" + ten + "]: on");
    }

    @Override
    public void tat() {
        dangBat = false;
        System.out.println("TV [" + ten + "]: off");
    }

    @Override
    public int layAmLuong() {
        return amLuong;
    }

    @Override
    public void datAmLuong(int muc) {
        amLuong = Math.max(0, Math.min(100, muc));
        System.out.println("TV [" + ten + "]: volume = " + amLuong);
    }
}

final class LoaBluetooth implements ThietBi {
    private final String ten;
    private boolean dangBat;
    private int amLuong = 30;

    LoaBluetooth(String ten) {
        this.ten = ten;
    }

    @Override
    public String tenThietBi() {
        return ten;
    }

    @Override
    public void bat() {
        dangBat = true;
        System.out.println("Speaker [" + ten + "]: on");
    }

    @Override
    public void tat() {
        dangBat = false;
        System.out.println("Speaker [" + ten + "]: off");
    }

    @Override
    public int layAmLuong() {
        return amLuong;
    }

    @Override
    public void datAmLuong(int muc) {
        amLuong = Math.max(0, Math.min(100, muc));
        System.out.println("Speaker [" + ten + "]: volume = " + amLuong);
    }
}
~~~

The two classes have their own state and display output. They do not know whether a basic or advanced remote is using them.

## Build the abstraction and refined abstractions

The **DieuKhien** class holds a **ThietBi** reference. Common operations are implemented by delegating through the interface:

~~~java
import java.util.Objects;

abstract class DieuKhien {
    private final ThietBi thietBi;

    protected DieuKhien(ThietBi thietBi) {
        this.thietBi = Objects.requireNonNull(thietBi);
    }

    public final void batThietBi() {
        thietBi.bat();
    }

    public final void tatThietBi() {
        thietBi.tat();
    }

    public final void tangAmLuong() {
        thietBi.datAmLuong(thietBi.layAmLuong() + 10);
    }

    public final String tenThietBi() {
        return thietBi.tenThietBi();
    }

    public abstract String tenDieuKhien();

    protected final ThietBi thietBi() {
        return thietBi;
    }
}
~~~

**DieuKhienCoBan** uses the common operations. **DieuKhienNangCao** adds a mute feature:

~~~java
final class DieuKhienCoBan extends DieuKhien {
    DieuKhienCoBan(ThietBi thietBi) {
        super(thietBi);
    }

    @Override
    public String tenDieuKhien() {
        return "Basic";
    }
}

final class DieuKhienNangCao extends DieuKhien {
    DieuKhienNangCao(ThietBi thietBi) {
        super(thietBi);
    }

    @Override
    public String tenDieuKhien() {
        return "Advanced";
    }

    public void tatTieng() {
        thietBi().datAmLuong(0);
    }
}
~~~

The essential part lies in the **private final ThietBi thietBi** field. Each control instance is paired with a device at initialization. Common methods only invoke the interface; Java selects the method of **Tivi** or **LoaBluetooth** according to the runtime object.

## Assemble combinations at the composition root

The composition root is where concrete objects are created and connected. This responsibility can be placed in a dedicated method:

~~~java
import java.util.List;

final class CauHinhUngDung {
    private CauHinhUngDung() {
    }

    static List<DieuKhien> taoCacToHop() {
        return List.of(
                new DieuKhienCoBan(new Tivi("Living room TV")),
                new DieuKhienCoBan(new LoaBluetooth("Bedroom speaker")),
                new DieuKhienNangCao(new Tivi("Meeting room TV")),
                new DieuKhienNangCao(new LoaBluetooth("Garden speaker"))
        );
    }
}
~~~

Each element in the list has declared type **DieuKhien**, while the actual instance may be **DieuKhienCoBan** or **DieuKhienNangCao**. Inside each control, the **ThietBi** reference points to the corresponding TV or speaker.

## Write a client depending only on the shared abstraction API

The following method accepts a **DieuKhien**, not **Tivi**, **LoaBluetooth**, or a concrete control class:

~~~java
static void chayKichBan(String ten, DieuKhien dieuKhien) {
    System.out.println();
    System.out.println("-- " + ten + " --");
    System.out.println(
            "Remote: " + dieuKhien.tenDieuKhien()
            + " | Device: " + dieuKhien.tenThietBi());

    dieuKhien.batThietBi();
    dieuKhien.tangAmLuong();
    dieuKhien.tatThietBi();
}
~~~

The client knows only the common operations of the abstraction. It does not need to:

- Check objects using **instanceof**.
- Cast to **DieuKhienCoBan** or **DieuKhienNangCao**.
- Instantiate **Tivi** or **LoaBluetooth** directly.
- Write separate branches for each control-and-device combination.

This is a key sign that the two dimensions of variation are properly separated: the client calls a stable API, while the composition root is responsible for selecting combinations.

## Run all combinations with the same client

The main runner file can use the list of **DieuKhien** to execute the same scenario across all combinations:

~~~java
public class BridgeJavaDemo {
    public static void main(String[] args) {
        List<DieuKhien> cacToHop = CauHinhUngDung.taoCacToHop();

        int stt = 1;
        for (DieuKhien dieuKhien : cacToHop) {
            chayKichBan("Combination " + stt, dieuKhien);
            stt++;
        }

        DieuKhienNangCao dieuKhienNangCao =
                new DieuKhienNangCao(new Tivi("Demo TV"));
        chayTinhNangNangCao(dieuKhienNangCao);
    }

    private static void chayKichBan(
            String ten, DieuKhien dieuKhien) {
        System.out.println();
        System.out.println("-- " + ten + " --");
        System.out.println(
                "Remote: " + dieuKhien.tenDieuKhien()
                + " | Device: " + dieuKhien.tenThietBi());

        dieuKhien.batThietBi();
        dieuKhien.tangAmLuong();
        dieuKhien.tatThietBi();
    }

    private static void chayTinhNangNangCao(
            DieuKhienNangCao dieuKhien) {
        System.out.println();
        System.out.println("-- Advanced remote-specific feature --");
        dieuKhien.batThietBi();
        dieuKhien.tatTieng();
        dieuKhien.tatThietBi();
    }
}
~~~

To compile as a standalone Java file, place the declarations for **ThietBi**, **Tivi**, **LoaBluetooth**, **DieuKhien**, both remote classes, and **CauHinhUngDung** in the same **BridgeJavaDemo.java** file. Only **BridgeJavaDemo** is public; the remaining types can stay package-private as shown. Put the two imports **java.util.List** and **java.util.Objects** at the top of the file, declaring each import only once.

## Expected output

With initial volume set to 20 for TV and 30 for speaker, the common scenario increases volume by 10:

~~~text
-- Combination 1 --
Remote: Basic | Device: Living room TV
TV [Living room TV]: on
TV [Living room TV]: volume = 30
TV [Living room TV]: off

-- Combination 2 --
Remote: Basic | Device: Bedroom speaker
Speaker [Bedroom speaker]: on
Speaker [Bedroom speaker]: volume = 40
Speaker [Bedroom speaker]: off

-- Combination 3 --
Remote: Advanced | Device: Meeting room TV
TV [Meeting room TV]: on
TV [Meeting room TV]: volume = 30
TV [Meeting room TV]: off

-- Combination 4 --
Remote: Advanced | Device: Garden speaker
Speaker [Garden speaker]: on
Speaker [Garden speaker]: volume = 40
Speaker [Garden speaker]: off

-- Advanced remote-specific feature --
TV [Demo TV]: on
TV [Demo TV]: volume = 0
TV [Demo TV]: off
~~~

The output shows that the same **chayKichBan** method works with all four combinations. The client body does not change when the concrete objects change; calls are forwarded to the corresponding concrete implementor.

## When the client needs a feature specific to a refined abstraction

The shared API should contain only behaviors supported by every refined abstraction. In the example, **tatTieng()** exists only on **DieuKhienNangCao**, so **chayTinhNangNangCao** accepts that specific type.

Do not cast a **DieuKhien** variable to **DieuKhienNangCao** without checking the contract. If the client genuinely needs mute on every remote, move that behavior into the shared API and ensure every refined abstraction implements its semantics properly. If it is an optional capability, model the capability with a dedicated interface and have the assembly point provide the appropriate object.

Distinguish two cases:

- **Common scenario:** accepts **DieuKhien**, calls only operations supported by all remote types.
- **Specialized scenario:** accepts **DieuKhienNangCao** or a specific capability interface, because the requirement genuinely needs the specialized feature.

This keeps the shared API from bloating with operations supported by only a few variants.

## Add a variant without modifying the shared client

Suppose you need to add a projector. Create **MayChieu implements ThietBi** and provide power on, power off, get volume, and set volume following projector rules. Then the composition root pairs it with an existing remote:

~~~java
DieuKhien dieuKhienMayChieu =
        new DieuKhienCoBan(new MayChieu("Training room projector"));
~~~

If **MayChieu** conforms to the **ThietBi** contract, **chayKichBan(String, DieuKhien)** can run the new object immediately without modification. Similarly, adding **DieuKhienHenGio extends DieuKhien** creates another refined abstraction that can combine with TVs, speakers, or projectors.

What needs to change stays in the new class and the combination assembly point. The shared client continues depending on the abstraction. If object creation comes from configuration, a factory or dependency injection container can act as the composition root.

## Checking whether client code actually uses the shared API

During review, look for these signs:

| Check | Desired design | Warning sign to review |
|---|---|---|
| Client parameter type | **DieuKhien** | Parameter accepts **Tivi** or individual concrete remote classes even though only common behavior is needed. |
| How operations are invoked | **dieuKhien.batThietBi()** | Calling **thietBi.bat()** directly from the client. |
| Type-based branching | No branching needed for common combinations. | Multiple **instanceof** checks or **switch** statements on remote/device classes inside business logic. |
| Where concrete objects are created | Composition root or factory. | Concrete classes instantiated scattered across business methods. |
| Adding a variant | Add class and register combination. | Having to edit every client method to handle the new class. |

A few lines instantiating concrete objects in the composition root are normal. The goal is not to erase every reference to concrete classes from the entire program; the goal is to confine knowledge of concrete classes to the place responsible for assembly.

## Compile and run steps

With JDK 9 or newer for **List.of**, you can compile and run from the directory containing the file:

~~~bash
javac BridgeJavaDemo.java
java BridgeJavaDemo
~~~

If the project uses packages, place files in the matching package folders and run commands from the source root or use the project's build configuration. If splitting each class into its own file, keep the imports at the top of each file and ensure filenames match public classes.

This example uses console output to make delegated calls visible. When moving to a real application, concrete implementors can be replaced with hardware devices or SDKs, while the shared client continues invoking the abstraction API.

## Implementation completion checklist

Before considering a Bridge implementation complete, confirm:

1. There are at least two dimensions of variation with separate responsibilities and reasons to change.
2. The Abstraction holds the implementor interface via composition.
3. Common operations are provided through a stable abstraction API.
4. Concrete implementors adhere to the same interface semantics.
5. The composition root is responsible for creating and wiring concrete objects.
6. A client method accepting the abstraction can run against multiple combinations without checking concrete types.
7. Features exclusive to a refined abstraction are invoked via a specialized API or clearly defined capability.
8. A new variant can be added without modifying shared client logic.

When these conditions are met, the Java code clearly demonstrates Bridge's benefit: dimensions of variation are combined through composition, while clients continue operating through the shared abstraction API.
