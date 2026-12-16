# Splitting Contracts by Capability When One Interface Forces Empty Methods on Many Implementations

## The problem with an overly broad Implementor interface

In Bridge, the Abstraction holds a reference to an Implementor and delegates work across that contract. The contract must describe the operations the Abstraction actually needs. If a single interface bundles too many optional capabilities, some Concrete Implementors will be forced to supply methods they do not support.

Consider an office device system with basic printers, scanners, and multifunction devices. A broad interface might look like this:

```java
interface OfficeDevice {
    void print(Document document);
    ScanResult scan(ScanSettings settings);
    void sendFax(FaxDocument document);
    void staple(int numberOfPages);
}
```

A basic printer can only print. If it must implement `OfficeDevice`, the scan, fax, and staple methods end up written as empty methods or throwing `UnsupportedOperationException`:

```java
final class BasicPrinter implements OfficeDevice {
    @Override
    public void print(Document document) {
        System.out.println("Printing " + document.name());
    }

    @Override
    public ScanResult scan(ScanSettings settings) {
        return null; // Scanning is not supported.
    }

    @Override
    public void sendFax(FaxDocument document) {
        // No-op.
    }

    @Override
    public void staple(int numberOfPages) {
        throw new UnsupportedOperationException("Stapling is not supported");
    }
}
```

Although the types align, the contract misrepresents the capabilities of `BasicPrinter`. Clients reading the interface may assume every device can scan, fax, and staple. Only when invoking an operation do they discover that some implementations lack that capability.

Common symptoms of this problem:

- Multiple classes contain empty methods solely to satisfy interface implementation.
- Methods always return `null`, `false`, or dummy values to signify lack of support.
- Multiple methods throw `UnsupportedOperationException` in classes lacking the corresponding capability.
- Clients must inspect device types or flags such as `supportsScan`, `supportsFax` before calling.
- Adding a new device type forces edits across multiple classes unrelated to the new capability.

These are signs that the interface merges multiple independent contracts. In Bridge, this undermines Concrete Implementor substitutability: the Abstraction cannot trust that an injected instance actually supports every operation promised by the interface.

## Splitting contracts by capability

Instead of one large interface, create small interfaces grouped around meaningful behaviors that can be supported independently:

```java
interface PrintImplementor {
    void print(Document document);
}

interface ScanImplementor {
    ScanResult scan(ScanSettings settings);
}

interface FaxImplementor {
    void sendFax(FaxDocument document);
}

interface StapleImplementor {
    void staple(int numberOfPages);
}
```

Each interface represents a specific capability. A basic printer implements only `PrintImplementor`; a scanner implements only `ScanImplementor`; a multifunction device can implement multiple interfaces. No class has to declare a method it cannot perform.

```mermaid
classDiagram
    class PrintImplementor {
        <<interface>>
        +print(document)
    }
    class ScanImplementor {
        <<interface>>
        +scan(settings) ScanResult
    }
    class FaxImplementor {
        <<interface>>
        +sendFax(document)
    }
    class BasicPrinter
    class OfficeMfp

    PrintImplementor <|.. BasicPrinter
    PrintImplementor <|.. OfficeMfp
    ScanImplementor <|.. OfficeMfp
    FaxImplementor <|.. OfficeMfp
```

Each Abstraction depends only on the capability its high-level operations require. `PrintService` accepts `PrintImplementor`; `ScanService` accepts `ScanImplementor`. Consequently, a basic printer can be used with the print service without pretending to support scanning.

## Complete Java example

The example below places all types inside an outer class so it can be saved as `BridgeCapabilityContractDemo.java`. It uses Java 16 or newer for `record`.

```java
import java.util.Objects;

public class BridgeCapabilityContractDemo {
    record Document(String name, String content) {}
    record ScanSettings(int dpi, boolean color) {}
    record ScanResult(String fileName, int dpi) {}
    record FaxDocument(String recipient, String content) {}

    // Contracts split by capability.
    interface PrintImplementor {
        void print(Document document);
    }

    interface ScanImplementor {
        ScanResult scan(ScanSettings settings);
    }

    interface FaxImplementor {
        void sendFax(FaxDocument document);
    }

    // Duplex printing capability includes basic printing.
    interface DuplexPrintImplementor extends PrintImplementor {
        void printDuplex(Document document);
    }

    // Concrete Implementor supporting only basic printing.
    static final class BasicPrinter implements PrintImplementor {
        @Override
        public void print(Document document) {
            Objects.requireNonNull(document, "document");
            System.out.println("Basic printer: " + document.name());
        }
    }

    // Multifunction device supporting duplex printing, scanning, and faxing.
    static final class OfficeMfp
            implements DuplexPrintImplementor, ScanImplementor, FaxImplementor {

        @Override
        public void print(Document document) {
            System.out.println("MFP print: " + document.name());
        }

        @Override
        public void printDuplex(Document document) {
            System.out.println("MFP duplex print: " + document.name());
        }

        @Override
        public ScanResult scan(ScanSettings settings) {
            System.out.println("MFP scan at " + settings.dpi() + " dpi");
            return new ScanResult("scan-result.pdf", settings.dpi());
        }

        @Override
        public void sendFax(FaxDocument document) {
            System.out.println("MFP fax to " + document.recipient());
        }
    }

    // Abstraction: high-level API requiring only basic printing capability.
    static class PrintService {
        private final PrintImplementor printer;

        PrintService(PrintImplementor printer) {
            this.printer = Objects.requireNonNull(printer, "printer");
        }

        public void print(Document document) {
            Objects.requireNonNull(document, "document");
            printer.print(document);
        }
    }

    // Refined Abstraction requiring a contract with duplex printing capability.
    static final class DuplexPrintService extends PrintService {
        private final DuplexPrintImplementor duplexPrinter;

        DuplexPrintService(DuplexPrintImplementor printer) {
            super(printer);
            this.duplexPrinter = printer;
        }

        public void printDuplex(Document document) {
            Objects.requireNonNull(document, "document");
            duplexPrinter.printDuplex(document);
        }
    }

    // Another Abstraction requiring only scanning capability.
    static final class ScanService {
        private final ScanImplementor scanner;

        ScanService(ScanImplementor scanner) {
            this.scanner = Objects.requireNonNull(scanner, "scanner");
        }

        public ScanResult scan(int dpi, boolean color) {
            if (dpi <= 0) {
                throw new IllegalArgumentException("dpi must be greater than 0");
            }
            return scanner.scan(new ScanSettings(dpi, color));
        }
    }

    static final class FaxService {
        private final FaxImplementor faxMachine;

        FaxService(FaxImplementor faxMachine) {
            this.faxMachine = Objects.requireNonNull(faxMachine, "faxMachine");
        }

        public void send(String recipient, String content) {
            faxMachine.sendFax(new FaxDocument(recipient, content));
        }
    }

    public static void main(String[] args) {
        Document document = new Document("Report.pdf", "Report content");

        // Basic printer fulfills the print contract without supporting other capabilities.
        PrintService basicPrint = new PrintService(new BasicPrinter());
        basicPrint.print(document);

        // The same multifunction device can be viewed through different contracts.
        OfficeMfp mfp = new OfficeMfp();
        DuplexPrintService duplexPrint = new DuplexPrintService(mfp);
        ScanService scan = new ScanService(mfp);
        FaxService fax = new FaxService(mfp);

        duplexPrint.print(document);
        duplexPrint.printDuplex(document);
        System.out.println(scan.scan(300, true));
        fax.send("0900000000", "Document has been sent");
    }
}
```

The key observation is that `BasicPrinter` implements only `PrintImplementor`. The compiler guarantees that `PrintService` can use it for printing. `DuplexPrintService` requires `DuplexPrintImplementor`, so it cannot accidentally receive a basic printer that lacks duplex printing. `ScanService` and `FaxService` likewise accept only the exact capabilities they use.

`OfficeMfp` can be passed to multiple different Abstractions because it implements multiple contracts. This is how a Concrete Implementor supplies multiple capabilities without forcing every other Concrete Implementor to supply them.

## When one Abstraction needs multiple capabilities

Sometimes a high-level behavior genuinely needs to combine multiple capabilities. For instance, a document digitization workflow needs to scan a page and then print a copy. There are two suitable designs depending on the relationship between the capabilities.

**First approach: inject each Implementor separately.** Use this when the scanner and printer can be two independent devices:

```java
final class CopyService {
    private final ScanImplementor scanner;
    private final PrintImplementor printer;

    CopyService(ScanImplementor scanner, PrintImplementor printer) {
        this.scanner = Objects.requireNonNull(scanner);
        this.printer = Objects.requireNonNull(printer);
    }

    void copy() {
        ScanResult scan = scanner.scan(new ScanSettings(300, false));
        Document copy = new Document(scan.fileName(), "Scanned content");
        printer.print(copy);
    }
}
```

The Abstraction owns the copying workflow; each Implementor is responsible for one capability. Both devices can be swapped independently.

**Second approach: create a composite contract when capabilities always go together in one role.** A composite interface can extend the smaller interfaces:

```java
interface ScanAndPrintImplementor
        extends ScanImplementor, PrintImplementor {
}
```

An Abstraction needing both capabilities can accept `ScanAndPrintImplementor`. The composite contract does not force `BasicPrinter` to implement scanning; it is implemented only by Concrete Implementors that genuinely possess both capabilities.

Do not create composite interfaces for every imaginable combination. Create one only when clients or Abstractions genuinely require those capabilities together and the combination makes sense in the business domain.

## How to decide which contract a method belongs to

When evaluating a method, ask the following questions:

1. **Can every implementation of this contract carry out the method with the same meaning?** If yes, the method can belong to the shared contract.
2. **Might the method be absent in some valid implementations?** If yes, consider splitting it into a separate capability interface.
3. **Does the current Abstraction actually call that method?** If not, do not add it to the contract merely because one implementation happens to have that capability.
4. **Does the capability have a cohesive group of operations?** If yes, keep related operations in the same interface so clients do not have to assemble scattered fragments.
5. **Are multiple capabilities always needed together?** If yes, consider a composite interface specifically for that group of clients.

For example, `print(Document)` is the shared contract of every printer capable of printing. `printDuplex(Document)` belongs only to devices with duplex printing. `scan(ScanSettings)` belongs to the scanning capability. The fact that all three operations involve paper does not mean they belong in the same interface.

## Distinguishing optional methods from valid default behavior

Not every method with a default implementation is bad design. A default method is reasonable when it makes sense and honors the contract for all implementations. For example, an interface can provide `printAll(List<Document>)` by looping and calling `print()`:

```java
interface PrintImplementor {
    void print(Document document);

    default void printAll(java.util.List<Document> documents) {
        for (Document document : documents) {
            print(document);
        }
    }
}
```

`printAll()` has valid semantics for every printer because it is built on the mandatory `print()` operation. By contrast, a `default scan()` returning `null` or a no-op `default sendFax()` merely masks the fact that some implementations lack that capability.

Throwing `UnsupportedOperationException` does not automatically make a contract good either. If an operation is inherently optional in the business domain, express that optionality with a separate capability interface so clients can depend on the exact capability at compile time.

## Evolving contracts without breaking implementations

Once a system already has multiple Concrete Implementors, adding an abstract method to a large interface can force edits across every implementing class. Before extending a contract, determine whether the new method is:

- **Mandatory capability:** every valid implementation must support it; adding it to the core contract and updating all implementations is an intentional change.
- **Optional capability:** only some implementations support it; create a new capability interface and let capable classes implement it.
- **Derivable convenience:** every implementation can derive the behavior from existing operations; a `default` method with consistent semantics can be used.

If an existing library has an API that differs from the new capability interface, an Adapter can translate that API. Adapter helps integrate existing components; it should not be used to pretend a device without scanning support can scan.

## Testing contracts by capability

Each capability interface should have a test suite focused on the rules every implementation must obey. You can build fakes or shared contract tests to verify:

- `PrintImplementor` accepts valid documents and reports errors per convention when unable to print.
- `ScanImplementor` returns results with formatting and metadata conforming to the contract.
- `DuplexPrintImplementor` performs two-sided printing in the specified page order.
- `FaxImplementor` handles invalid recipients and transmission failures under the same convention.
- The Abstraction calls only operations belonging to the capability requested by its constructor.

For a multifunction device, run the test suite for every capability it implements. For a basic printer, run only the print test suite. There are no artificial scan tests on an implementation that does not declare scanning capability.

A helpful design check is attempting to pass `BasicPrinter` into `DuplexPrintService`. The code must fail to compile because `BasicPrinter` does not satisfy `DuplexPrintImplementor`. Type-level constraints catch configuration mistakes before the program runs.

## Common design mistakes

- **One interface containing every product feature:** simple implementations are forced to create empty or dummy methods.
- **Mechanically splitting an interface per individual method:** operations belonging to one capability are fragmented, forcing clients to depend on too many tiny types with no standalone meaning.
- **Using boolean flags to probe capabilities:** calling `supportsScan()` before `scan()` creates a check-then-act protocol and can still fail if state changes.
- **Using dummy return values to signal lack of support:** `null`, empty strings, or `false` create ambiguity between valid results and missing capabilities.
- **Using empty default methods for compatibility:** code compiles, yet the contract no longer guarantees behavior.
- **Creating overly broad composite interfaces:** grouping capabilities merely because a few current products happen to share them, even though clients need individual capabilities separately.

## Key Takeaways

The Implementor contract is the boundary the Abstraction trusts when delegating. Keep the core contract small with semantics every implementation can fulfill. Place optional capabilities into separate capability interfaces; create composite contracts only when an Abstraction genuinely needs multiple capabilities simultaneously. This separation lets basic printers, scanners, and multifunction devices commit only to the behaviors they support, while enabling Bridge to combine variations without maintaining empty methods or concrete-type checks.
