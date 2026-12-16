# Using a Factory to Centralize Backend Selection Logic

In Bridge, the abstraction needs an implementation to carry out concrete work. When a system has multiple backends, selecting and instantiating a backend should be placed at a clear assembly point. A Factory centralizes mapping from application configuration or requests to a concrete implementor, while the abstraction receives only the common interface.

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE** module, a Factory supports the wiring (object assembly) step: it creates the appropriate implementation, and the composition root passes that implementation into the abstraction via constructor. This organization keeps business code free from checking configuration, instantiating concrete classes, or containing branches for each backend.

## Problem: Multiple Report Export Formats

Suppose a system has two report types:

- **Sales report** summarizing monthly revenue.
- **Inventory report** summarizing product quantities.

Users can export each report type to CSV, HTML, or JSON. These are two dimensions of variation:

| Dimension | Bridge role | Variants |
|---|---|---|
| Business content | Abstraction / Refined Abstraction | **BaoCao**, **BaoCaoDoanhThu**, **BaoCaoTonKho** |
| Output format | Implementor / Concrete Implementor | **BoKetXuat**, **KetXuatCsv**, **KetXuatHtml**, **KetXuatJson** |

If each report class instantiates its own backend, business code becomes directly coupled to format classes. When adding a new format, multiple report classes might have to be edited. A Factory gathers backend selection into one place and returns the **BoKetXuat** type.

## Desired Dependency Structure

~~~mermaid
classDiagram
    class BaoCao {
        -BoKetXuat boKetXuat
        +xuat() String
        #taoDuLieu() DuLieuBaoCao
    }
    class BaoCaoDoanhThu
    class BaoCaoTonKho
    class BoKetXuat {
        <<interface>>
        +ketXuat(duLieu) String
    }
    class KetXuatCsv
    class KetXuatHtml
    class KetXuatJson
    class BoKetXuatFactory {
        +tao(dinhDang) BoKetXuat
    }
    BaoCao <|-- BaoCaoDoanhThu
    BaoCao <|-- BaoCaoTonKho
    BaoCao o--> BoKetXuat : composition
    BoKetXuat <|.. KetXuatCsv
    BoKetXuat <|.. KetXuatHtml
    BoKetXuat <|.. KetXuatJson
    BoKetXuatFactory ..> BoKetXuat : creates
    BoKetXuatFactory ..> KetXuatCsv
    BoKetXuatFactory ..> KetXuatHtml
    BoKetXuatFactory ..> KetXuatJson
~~~

The Factory knows the concrete implementors because its job is to create them. The Abstraction knows only the **BoKetXuat** interface. The client or composition root knows the Factory and configuration, then pairs the report object with the selected backend.

## Defining the Data Model and Backend Contract

First, create an intermediate model holding the report content. This model contains no CSV, HTML, or JSON commands:

~~~java
import java.util.List;
import java.util.Objects;

record DuLieuBaoCao(
        String tieuDe,
        List<String> cot,
        List<List<String>> dong) {

    DuLieuBaoCao {
        tieuDe = Objects.requireNonNull(tieuDe);
        cot = List.copyOf(Objects.requireNonNull(cot));
        dong = Objects.requireNonNull(dong).stream()
                .map(List::copyOf)
                .toList();
    }
}
~~~

The **BoKetXuat** interface defines the operation every backend must implement:

~~~java
interface BoKetXuat {
    String ketXuat(DuLieuBaoCao duLieu);
}
~~~

Concrete implementors receive the same data type and produce output in their respective formats. This contract frees the report from knowing backend library or protocol details.

## Implementing the Concrete Implementors

The CSV example produces comma-separated lines. The escape helper handles commas, double quotes, and newlines inside values:

~~~java
import java.util.List;

final class KetXuatCsv implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder out = new StringBuilder();
        out.append(escape(duLieu.tieuDe())).append('\n');
        out.append(String.join(",", duLieu.cot().stream()
                .map(KetXuatCsv::escape)
                .toList())).append('\n');

        for (List<String> dong : duLieu.dong()) {
            out.append(String.join(",", dong.stream()
                    .map(KetXuatCsv::escape)
                    .toList())).append('\n');
        }
        return out.toString();
    }

    private static String escape(String value) {
        String escaped = value.replace("\"", "\"\"");
        if (escaped.contains(",") || escaped.contains("\"")
                || escaped.contains("\n") || escaped.contains("\r")) {
            return "\"" + escaped + "\"";
        }
        return escaped;
    }
}
~~~

HTML requires encoding special characters before inserting data into markup:

~~~java
import java.util.List;

final class KetXuatHtml implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder out = new StringBuilder("<h1>");
        out.append(escape(duLieu.tieuDe())).append("</h1><table><thead><tr>");
        for (String cot : duLieu.cot()) {
            out.append("<th>").append(escape(cot)).append("</th>");
        }
        out.append("</tr></thead><tbody>");

        for (List<String> dong : duLieu.dong()) {
            out.append("<tr>");
            for (String o : dong) {
                out.append("<td>").append(escape(o)).append("</td>");
            }
            out.append("</tr>");
        }
        return out.append("</tbody></table>").toString();
    }

    private static String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}
~~~

JSON represents the title, columns, and each row as data fields. The abbreviated example below illustrates the structure; in real applications, use a JSON library to handle all control characters and data types completely:

~~~java
import java.util.List;

final class KetXuatJson implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder out = new StringBuilder("{");
        out.append("\"title\":\"").append(escape(duLieu.tieuDe())).append("\",");
        out.append("\"columns\":").append(array(duLieu.cot())).append(",");
        out.append("\"rows\":[");

        for (int i = 0; i < duLieu.dong().size(); i++) {
            if (i > 0) out.append(",");
            out.append(array(duLieu.dong().get(i)));
        }
        return out.append("]}").toString();
    }

    private static String array(List<String> values) {
        return values.stream()
                .map(value -> "\"" + escape(value) + "\"")
                .collect(java.util.stream.Collectors.joining(",", "[", "]"));
    }

    private static String escape(String value) {
        return value.replace("\\", "\\\\")
                .replace("\"", "\\\"")
                .replace("\n", "\\n")
                .replace("\r", "\\r")
                .replace("\t", "\\t");
    }
}
~~~

The classes above merely illustrate output generation and can be placed in separate files. What matters for Bridge is that they all implement **BoKetXuat** and do not depend on **BaoCaoDoanhThu** or **BaoCaoTonKho**.

## Building a Factory to Select the Backend

The Factory centralizes turning format configuration into a concrete implementor. Using an enum restricts valid choices:

~~~java
enum DinhDangBaoCao {
    CSV,
    HTML,
    JSON
}
~~~

The Factory accepts a configuration string, normalizes letter casing, validates the value, and returns the **BoKetXuat** interface:

~~~java
import java.util.Locale;

final class BoKetXuatFactory {
    private BoKetXuatFactory() {
    }

    static BoKetXuat tao(String cauHinh) {
        if (cauHinh == null || cauHinh.isBlank()) {
            throw new IllegalArgumentException(
                    "Report format must be specified: CSV, HTML, or JSON.");
        }

        final DinhDangBaoCao dinhDang;
        try {
            dinhDang = DinhDangBaoCao.valueOf(
                    cauHinh.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Unsupported format: " + cauHinh, ex);
        }

        return switch (dinhDang) {
            case CSV -> new KetXuatCsv();
            case HTML -> new KetXuatHtml();
            case JSON -> new KetXuatJson();
        };
    }
}
~~~

The Factory returns **BoKetXuat**, not concrete types like **KetXuatCsv** or **KetXuatHtml**. Consequently, callers of the Factory can work with the result via the shared contract. When adding a format, you add an enum constant, a concrete implementor, and the corresponding creation branch; report classes do not need to know the new class name.

This is a **Simple Factory**: one class centralizes deciding and instantiating objects based on input. It works well for examples with a finite set of backends. If multiple interchangeable factory families via inheritance are needed, consider Factory Method; if backends are provided by plugins or independent modules, a registry or dependency injection mechanism may be more appropriate.

## Keeping the Abstraction Independent of Backends

The **BaoCao** class receives its backend via constructor. The **xuat()** method retrieves business data and delegates formatting:

~~~java
import java.util.Objects;

abstract class BaoCao {
    private final BoKetXuat boKetXuat;

    protected BaoCao(BoKetXuat boKetXuat) {
        this.boKetXuat = Objects.requireNonNull(boKetXuat);
    }

    protected abstract DuLieuBaoCao taoDuLieu();

    public final String xuat() {
        return boKetXuat.ketXuat(taoDuLieu());
    }
}
~~~

The two refined abstractions contain only the rules for producing business data:

~~~java
import java.util.List;

final class BaoCaoDoanhThu extends BaoCao {
    BaoCaoDoanhThu(BoKetXuat boKetXuat) {
        super(boKetXuat);
    }

    @Override
    protected DuLieuBaoCao taoDuLieu() {
        return new DuLieuBaoCao(
                "Sales Report",
                List.of("Month", "Revenue"),
                List.of(
                        List.of("01/2026", "120000000"),
                        List.of("02/2026", "135000000")));
    }
}

final class BaoCaoTonKho extends BaoCao {
    BaoCaoTonKho(BoKetXuat boKetXuat) {
        super(boKetXuat);
    }

    @Override
    protected DuLieuBaoCao taoDuLieu() {
        return new DuLieuBaoCao(
                "Inventory Report",
                List.of("Item Code", "Quantity"),
                List.of(
                        List.of("SP-01", "35"),
                        List.of("SP-02", "18")));
    }
}
~~~

No report class calls **new KetXuatCsv()** or checks formats. It only accepts **BoKetXuat** and calls the contract. That keeps the two axes of change independent.

## Composition Root Using the Factory for Wiring

The composition root reads configuration, asks the Factory to create a backend, and passes the backend into the abstraction:

~~~java
import java.util.List;

public class BaoCaoDemo {
    public static void main(String[] args) {
        String dinhDang = System.getProperty("baoCao.dinhDang", "CSV");

        BoKetXuat boKetXuat = BoKetXuatFactory.tao(dinhDang);

        List<BaoCao> cacBaoCao = List.of(
                new BaoCaoDoanhThu(boKetXuat),
                new BaoCaoTonKho(boKetXuat));

        for (BaoCao baoCao : cacBaoCao) {
            System.out.println(baoCao.xuat());
        }
    }
}
~~~

Run the program with different configurations:

~~~bash
javac *.java
java -DbaoCao.dinhDang=CSV BaoCaoDemo
java -DbaoCao.dinhDang=HTML BaoCaoDemo
java -DbaoCao.dinhDang=JSON BaoCaoDemo
~~~

On each run, the Factory creates a backend according to configuration. The same **BaoCaoDoanhThu** and **BaoCaoTonKho** abstraction objects are used to produce data; the output changes according to the injected concrete implementor. If no system property is passed, the program defaults to CSV. If configuration is invalid, the Factory fails early rather than silently picking another backend.

## Tracing Object Creation and Usage

~~~mermaid
sequenceDiagram
    participant C as Client / Composition Root
    participant F as BoKetXuatFactory
    participant A as BaoCaoDoanhThu
    participant I as BoKetXuat
    C->>F: tao("JSON")
    F->>F: parse configuration
    F-->>C: KetXuatJson via BoKetXuat
    C->>A: new BaoCaoDoanhThu(boKetXuat)
    C->>A: xuat()
    A->>A: taoDuLieu()
    A->>I: ketXuat(duLieu)
    Note over I: Runtime object is KetXuatJson
    I-->>A: JSON string
    A-->>C: exported result
~~~

The Factory only participates during backend creation and wiring. When **xuat()** is called, the abstraction communicates directly with the injected implementor. There is no Factory call inside **BaoCao.xuat()**, because backend selection is a configuration and composition root responsibility, not per-report business logic.

## Replacing Backends Without Modifying Report Classes

With **boKetXuat** as a **final** field, each report object retains its selected backend for its entire lifetime. To generate a report using another backend, the composition root can ask the Factory for a new implementation and instantiate a new abstraction:

~~~java
BoKetXuat csv = BoKetXuatFactory.tao("CSV");
BoKetXuat json = BoKetXuatFactory.tao("JSON");

BaoCao baoCaoCsv = new BaoCaoDoanhThu(csv);
BaoCao baoCaoJson = new BaoCaoDoanhThu(json);

System.out.println(baoCaoCsv.xuat());
System.out.println(baoCaoJson.xuat());
~~~

The two report objects share the same business rules while producing output via different backends. If an application needs to switch backends on the same running object, that replaceability must be explicitly designed, such as a controlled **setBoKetXuat(...)** method or a provider returning an implementor per call. In that case, consistency, thread synchronization, and configuration change timing must be considered. The Factory itself does not alter a reference already stored in an object.

## Testing the Factory and Combinations

The Factory should have tests for every valid choice and invalid configuration:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BoKetXuatFactoryTest {
    @Test
    void taoDungBackendTheoCauHinh() {
        assertInstanceOf(KetXuatCsv.class, BoKetXuatFactory.tao("csv"));
        assertInstanceOf(KetXuatHtml.class, BoKetXuatFactory.tao("HTML"));
        assertInstanceOf(KetXuatJson.class, BoKetXuatFactory.tao(" json "));
    }

    @Test
    void tuChoiCauHinhKhongHopLe() {
        assertThrows(
                IllegalArgumentException.class,
                () -> BoKetXuatFactory.tao("XML"));
    }

    @Test
    void tuChoiCauHinhRong() {
        assertThrows(
                IllegalArgumentException.class,
                () -> BoKetXuatFactory.tao("  "));
    }
}
~~~

All abstraction/backend combinations can be verified with a simple contract test:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class BaoCaoBackendContractTest {
    @Test
    void moiBackendDeXuatDuocMoiLoaiBaoCao() {
        for (String format : List.of("CSV", "HTML", "JSON")) {
            BoKetXuat backend = BoKetXuatFactory.tao(format);
            List<BaoCao> reports = List.of(
                    new BaoCaoDoanhThu(backend),
                    new BaoCaoTonKho(backend));

            for (BaoCao report : reports) {
                String output = report.xuat();
                assertNotNull(output);
                assertFalse(output.isBlank());
            }
        }
    }
}
~~~

The contract test confirms that every backend can handle data from both report types. In addition, there should be format-specific tests for CSV, HTML, and JSON, as well as escaping tests for data containing commas, quotes, HTML characters, or JSON control characters.

## Common Mistakes When Wiring with a Factory

| Mistake | Consequence | Fix |
|---|---|---|
| Calling the Factory inside every business method of the abstraction | Backend selection mixes with report logic and may repeatedly instantiate backends. | Select the backend in the composition root and inject it via constructor. |
| Factory returns a concrete type to clients | Clients depend on individual backend classes again. | Return the **BoKetXuat** interface. |
| Each report class has its own format-selection switch | Selection rules are duplicated and prone to inconsistency. | Consolidate configuration mapping into one Factory. |
| Invalid configuration silently falls back to a default backend | Configuration errors are masked and output can be wrong. | Fail with a clear error or define an intentional fallback. |
| Factory also contains business data queries | Factory exceeds its responsibility of creating implementors. | Let refined abstractions build data; the Factory only creates backends. |
| Assuming calling the Factory again replaces the backend in an existing object | A **final** reference still holds the initial implementation. | Create a new abstraction or design a controlled replacement API. |

## When to Use a Factory vs. Other Mechanisms

A Simple Factory fits when the number of backends is finite and selection rules are relatively stable. It clarifies a single object creation point and prevents clients from depending on concrete classes.

If backends are extended by external plugins, the list of backends changes at runtime, or complex environment-specific configuration is needed, a registry, Service Provider Interface, or dependency injection container can be used. Those mechanisms should still return the implementor interface so the abstraction keeps its Bridge boundary intact.

Factory and Bridge solve two related yet distinct problems:

- **Bridge** structures the relationship between abstraction and implementation so both dimensions of variation can evolve independently.
- **Factory** decides and instantiates the appropriate concrete implementation at assembly time.

Having a Factory does not automatically create a Bridge. If the abstraction still calls backend classes directly or contains formatting logic, centralized object creation has not separated the two dimensions of responsibility.

## Wiring Review Checklist

Before finalizing wiring, confirm:

1. The Factory accepts explicit configuration and rejects invalid values.
2. The Factory returns the implementor interface without leaking concrete types to business clients.
3. Only the composition root or configuration layer is responsible for calling the Factory.
4. The Abstraction receives the implementor via constructor or an intentional injection mechanism.
5. Refined abstractions do not instantiate or select backends themselves.
6. Backend configuration can be changed without modifying report classes.
7. All backends pass contract tests for existing report types.
8. Runtime backend replacement policies are designed separately if the application genuinely needs them.

When a Factory centralizes backend creation and the composition root performs object assembly, Bridge preserves its boundary: the abstraction focuses on business logic, the implementor focuses on execution, and concrete implementation selection lives where the application is configured.

For examples using **record**, **switch expression**, and **Stream.toList()**, use JDK 17 or higher. Types in the same package can be placed in separate files: **DuLieuBaoCao.java**, **BoKetXuat.java**, **DinhDangBaoCao.java**, **KetXuatCsv.java**, **KetXuatHtml.java**, **KetXuatJson.java**, **BoKetXuatFactory.java**, **BaoCao.java**, **BaoCaoDoanhThu.java**, **BaoCaoTonKho.java**, and **BaoCaoDemo.java**. Imports in each code block belong to their respective files; do not duplicate imports when combining multiple blocks into one file. Place JUnit tests in a separate test source root.
