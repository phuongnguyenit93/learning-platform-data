# Đặt Bridge trong kiến trúc phân lớp và đánh giá ranh giới với Ports and Adapters

Bridge là một mẫu thiết kế ở cấp đối tượng: nó tách hai chiều biến thể, **abstraction** và **implementation**, rồi kết nối chúng bằng composition qua một hợp đồng. Ports and Adapters (còn gọi là Hexagonal Architecture) là cách tổ chức kiến trúc ứng dụng: nó đặt các cổng giao tiếp ở ranh giới ứng dụng và để adapter bên ngoài chuyển đổi giữa cổng đó với công nghệ hoặc giao thức cụ thể.

Hai ý tưởng có thể được dùng cùng nhau, nhưng chúng giải quyết hai câu hỏi khác nhau. Bridge hỏi: “Làm sao để hai hệ phân cấp thay đổi độc lập?”. Ports and Adapters hỏi: “Làm sao để lõi ứng dụng không phụ thuộc vào framework, cơ sở dữ liệu, thiết bị hoặc dịch vụ bên ngoài?”. Một interface có thể đồng thời đóng vai trò `Implementor` của Bridge và outbound port của kiến trúc, nhưng chỉ khi cấu trúc và trách nhiệm thực sự phù hợp với cả hai mục tiêu.

## Đặt Bridge trong các lớp của ứng dụng

Trong kiến trúc phân lớp, có thể gặp các lớp như Presentation, Application, Domain và Infrastructure. Tên và số lớp có thể khác nhau giữa các dự án, nhưng một cách phân chia trách nhiệm phổ biến là:

| Lớp | Trách nhiệm | Ví dụ trong hệ thống báo cáo |
|---|---|---|
| **Presentation** | Nhận yêu cầu từ HTTP, giao diện hoặc CLI; chuyển yêu cầu thành lời gọi ứng dụng. | `ReportController` nhận yêu cầu tải báo cáo. |
| **Application** | Điều phối use case, chọn loại báo cáo và gọi các capability cần thiết qua hợp đồng. | `GenerateReport`, `SalesReport`, `AuditReport`, `ReportRenderer` port. |
| **Domain** | Giữ quy tắc và mô hình nghiệp vụ cốt lõi. | `SalesSummary`, `AuditEvent`, phép tính doanh thu. |
| **Infrastructure** | Kết nối framework, thư viện, file system, dịch vụ và thiết bị cụ thể. | `HtmlReportRenderer`, `MarkdownReportRenderer`, thư viện xuất tài liệu. |
| **Bootstrap / Composition root** | Tạo lớp cụ thể, cấu hình và tiêm dependency vào các lớp cần dùng. | `ReportConfiguration` lắp ghép report với renderer. |

Bridge thường nằm trong phần mô hình hóa hành vi của Application hoặc một thành phần phù hợp ở Presentation. Abstraction mô tả hành vi mức cao mà client cần; Implementor contract mô tả thao tác nền tảng mà abstraction ủy quyền. Concrete Implementor được đặt ở nơi phù hợp với chi tiết kỹ thuật của nó, thường là Infrastructure.

Trong ví dụ báo cáo, hai chiều biến thể là:

- **Loại báo cáo:** `SalesReport`, `AuditReport` quyết định nội dung và quy tắc tạo tài liệu.
- **Cách kết xuất:** `HtmlReportRenderer`, `MarkdownReportRenderer` quyết định cách chuyển tài liệu trung lập thành đầu ra.

Nếu tạo lớp cho mọi cặp, ta có thể có `SalesHtmlReport`, `SalesMarkdownReport`, `AuditHtmlReport` và `AuditMarkdownReport`. Bridge cho phép mỗi loại báo cáo kết hợp với một renderer qua interface mà không cần lớp kết hợp riêng.

```mermaid
flowchart TB
    UI[Presentation: ReportController]
    subgraph APP[Application core]
        R[ReportView / SalesReport / AuditReport]
        P[ReportRenderer interface<br/>Implementor / outbound port]
        R -->|ủy quyền| P
    end
    subgraph INFRA[Infrastructure]
        H[HtmlReportRenderer]
        M[MarkdownReportRenderer]
        H -. implements .-> P
        M -. implements .-> P
    end
    BOOT[Bootstrap / Composition root]
    UI --> R
    BOOT -->|tạo và tiêm dependency| R
    BOOT --> H
    BOOT --> M
```

Các mũi tên phụ thuộc mã nguồn cần hướng vào hợp đồng ở phía lõi: Application định nghĩa interface mà nó cần; Infrastructure hiện thực interface đó. Composition root được phép biết cả lớp abstraction lẫn lớp concrete để lắp ghép chúng.

## Bridge và Ports and Adapters không phải cùng một khái niệm

Ports and Adapters mô tả ranh giới kiến trúc:

- **Inbound port** là điểm vào use case mà actor bên ngoài có thể gọi. Nó có thể là interface của ứng dụng hoặc API use case được công bố.
- **Inbound adapter** chuyển một giao thức bên ngoài thành lời gọi inbound port. Ví dụ: REST controller, CLI handler hoặc message consumer.
- **Outbound port** là hợp đồng do ứng dụng định nghĩa cho một khả năng bên ngoài mà ứng dụng cần. Ví dụ: lưu tài liệu, gửi email, đọc đồng hồ hoặc kết xuất báo cáo.
- **Outbound adapter** hiện thực outbound port bằng công nghệ cụ thể. Ví dụ: adapter cho PostgreSQL, dịch vụ email hoặc thư viện PDF.

Bridge lại là cấu trúc đối tượng:

- Abstraction cung cấp hành vi mức cao.
- Refined Abstraction mở rộng hành vi đó.
- Implementor định nghĩa các thao tác nền tảng.
- Concrete Implementor thực hiện các thao tác nền tảng theo từng cơ chế.

Vì vậy, một outbound port có thể là Implementor contract của Bridge, và các outbound adapter có thể là Concrete Implementor. Tuy nhiên, điều này không tự động đúng với mọi port. Nếu một use case chỉ gọi một cổng lưu trữ để lưu dữ liệu, có thể cần Ports and Adapters để bảo vệ ranh giới hạ tầng nhưng không có hai hệ phân cấp biến thể cần Bridge.

| Câu hỏi thiết kế | Bridge | Ports and Adapters |
|---|---|---|
| Phạm vi | Mẫu thiết kế ở cấp lớp/đối tượng. | Kiến trúc của ứng dụng hoặc hệ thống. |
| Vấn đề chính | Tách hai chiều biến thể để chúng mở rộng độc lập. | Cô lập lõi ứng dụng khỏi giao thức và công nghệ bên ngoài. |
| Thành phần trung tâm | Abstraction giữ Implementor qua composition. | Application core định nghĩa ports; adapters chuyển đổi giao tiếp ở ranh giới. |
| Có cần hai hệ phân cấp không? | Thường có hai phía biến thể độc lập, dù mỗi phía có thể chỉ có một lớp lúc đầu. | Không. Một port và một adapter vẫn có thể tạo thành ranh giới hữu ích. |
| Có thể thay implementation lúc chạy không? | Có thể, nhưng không bắt buộc. | Có thể thông qua composition/configuration, nhưng không phải mục tiêu định nghĩa kiến trúc. |
| Ví dụ | `SalesReport` dùng `HtmlReportRenderer` hoặc `MarkdownReportRenderer`. | `GenerateReport` gọi `ReportRenderer` port; adapter dùng thư viện HTML hoặc Markdown. |

## Ví dụ Java: Bridge bên trong ranh giới Application/Infrastructure

Trong ví dụ này, `ReportView` là Abstraction. `SalesReport` và `AuditReport` là Refined Abstraction. `ReportRenderer` là Implementor contract đồng thời là outbound port do Application sở hữu. Hai renderer cụ thể ở Infrastructure hiện thực port đó.

### Hợp đồng và mô hình dữ liệu trung lập ở Application

`ReportDocument` biểu diễn nội dung đã được tạo theo quy tắc nghiệp vụ. Nó không chứa HTML tag, Markdown marker hoặc kiểu của thư viện kết xuất.

```java
package app.report;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class ReportDocument {
    private final String title;
    private final List<String> lines;

    public ReportDocument(String title, List<String> lines) {
        this.title = Objects.requireNonNull(title, "title");
        Objects.requireNonNull(lines, "lines");
        this.lines = Collections.unmodifiableList(
                new ArrayList<String>(lines));
    }

    public String title() {
        return title;
    }

    public List<String> lines() {
        return lines;
    }
}
```

```java
package app.report;

// Implementor contract của Bridge và outbound port của Application.
public interface ReportRenderer {
    byte[] render(ReportDocument document);
}
```

Abstraction giữ interface `ReportRenderer`, không giữ `HtmlReportRenderer` hay `MarkdownReportRenderer`:

```java
package app.report;

import java.util.Objects;

public abstract class ReportView {
    private final ReportRenderer renderer;

    protected ReportView(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final byte[] generate() {
        ReportDocument document = createDocument();
        return renderer.render(document);
    }

    protected abstract ReportDocument createDocument();
}
```

Các refined abstraction tạo nội dung theo quy tắc riêng:

```java
package app.report;

import java.util.Arrays;

public final class SalesReport extends ReportView {
    private final long revenue;
    private final int orderCount;

    public SalesReport(ReportRenderer renderer,
                       long revenue, int orderCount) {
        super(renderer);
        if (revenue < 0 || orderCount < 0) {
            throw new IllegalArgumentException("values must be non-negative");
        }
        this.revenue = revenue;
        this.orderCount = orderCount;
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Sales summary", Arrays.asList(
                "Revenue: " + revenue,
                "Orders: " + orderCount));
    }
}
```

```java
package app.report;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class AuditReport extends ReportView {
    private final List<String> events;

    public AuditReport(ReportRenderer renderer, List<String> events) {
        super(renderer);
        this.events = Collections.unmodifiableList(
                new ArrayList<String>(events));
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Audit log", events);
    }
}
```

Application quyết định dữ liệu và thứ tự nội dung. Nó không biết cách mã hóa HTML hoặc cú pháp Markdown.

### Concrete Implementor và outbound adapters ở Infrastructure

Các lớp dưới đây hiện thực `ReportRenderer`. Trong một ứng dụng dùng Ports and Adapters, chúng cũng là outbound adapters. Chúng có thể gọi thư viện kết xuất thực tế; ví dụ dùng chuỗi để làm rõ ranh giới.

```java
package infrastructure.render;

import app.report.ReportDocument;
import app.report.ReportRenderer;
import java.nio.charset.StandardCharsets;

public final class MarkdownReportRenderer implements ReportRenderer {
    @Override
    public byte[] render(ReportDocument document) {
        StringBuilder output = new StringBuilder();
        output.append("# ").append(document.title());
        for (String line : document.lines()) {
            output.append("\n- ").append(line);
        }
        return output.toString().getBytes(StandardCharsets.UTF_8);
    }
}
```

```java
package infrastructure.render;

import app.report.ReportDocument;
import app.report.ReportRenderer;
import java.nio.charset.StandardCharsets;

public final class HtmlReportRenderer implements ReportRenderer {
    @Override
    public byte[] render(ReportDocument document) {
        StringBuilder output = new StringBuilder("<h1>");
        output.append(escape(document.title())).append("</h1><ul>");
        for (String line : document.lines()) {
            output.append("<li>").append(escape(line)).append("</li>");
        }
        output.append("</ul>");
        return output.toString().getBytes(StandardCharsets.UTF_8);
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}
```

Lưu ý hướng phụ thuộc: các lớp `infrastructure.render` import `app.report.ReportRenderer` và `ReportDocument`; Application không import Infrastructure. Điều này giữ dependency hướng vào lõi. Việc renderer là Concrete Implementor của Bridge không làm thay đổi nguyên tắc phụ thuộc của kiến trúc.

### Composition root kết nối hai phía

Composition root nằm ở bootstrap hoặc cấu hình ứng dụng. Nó được phép biết lớp concrete để tạo đúng tổ hợp:

```java
package bootstrap;

import app.report.ReportView;
import app.report.SalesReport;
import infrastructure.render.HtmlReportRenderer;
import infrastructure.render.MarkdownReportRenderer;

public final class ReportConfiguration {
    public ReportView createSalesHtmlReport() {
        return new SalesReport(new HtmlReportRenderer(), 125000, 320);
    }

    public ReportView createSalesMarkdownReport() {
        return new SalesReport(new MarkdownReportRenderer(), 125000, 320);
    }
}
```

Client ở Presentation chỉ cần nhận abstraction:

```java
package presentation;

import app.report.ReportView;

public final class ReportController {
    private final ReportView report;

    public ReportController(ReportView report) {
        this.report = report;
    }

    public byte[] download() {
        return report.generate();
    }
}
```

Khi cần đổi định dạng, bootstrap tạo một renderer khác. `SalesReport` và `ReportController` không cần biết thư viện kết xuất nào đang được dùng. Khi thêm `InventoryReport`, lớp mới có thể sử dụng các renderer hiện có. Đây là lợi ích Bridge; việc renderer được đặt ở Infrastructure và được tiêm qua outbound port là lợi ích Ports and Adapters.

## Khi nào Implementor contract cũng là outbound port?

Một interface có thể đồng thời đảm nhiệm hai vai trò nếu thỏa các điều kiện:

1. Nó mô tả capability mà lớp Application cần, không để lộ API của thư viện cụ thể.
2. Abstraction giữ và ủy quyền qua interface đó để tách một chiều implementation khỏi chiều abstraction.
3. Concrete implementation nằm ở phía ngoài và phụ thuộc vào hợp đồng do lõi sở hữu.
4. Các thao tác và dữ liệu trao đổi có ngữ nghĩa ổn định, phù hợp với mọi implementor được phép kết nối.

Ví dụ `ReportRenderer` đáp ứng các điều kiện này: Application cần khả năng kết xuất một `ReportDocument`; nhiều renderer có thể thực hiện nó; nhiều loại báo cáo có thể sử dụng từng renderer.

Ngược lại, một `OrderRepository` port chỉ có một adapter PostgreSQL và được dùng bởi một use case có thể vẫn rất hữu ích dù không có Bridge. Port này bảo vệ Application khỏi cơ sở dữ liệu. Nếu không có một chiều abstraction độc lập cần kết hợp với nhiều implementation, không cần gọi cấu trúc đó là Bridge.

## Không nhầm Bridge với Adapter trong Ports and Adapters

Trong Ports and Adapters, từ “adapter” chỉ thành phần chuyển đổi giữa giao thức bên ngoài và port của ứng dụng. Trong Design Patterns, Adapter là mẫu cấu trúc chuyển một interface hiện có thành interface mà client mong đợi. Một outbound adapter có thể dùng Adapter pattern bên trong, nhưng hai thuật ngữ không đồng nghĩa trong mọi trường hợp.

Ví dụ, nếu thư viện HTML cũ có API `LegacyHtmlEngine.convert(String)`, một lớp `LegacyHtmlRendererAdapter implements ReportRenderer` có thể chuyển `ReportDocument` thành chuỗi rồi gọi thư viện cũ. Lớp này là outbound adapter ở cấp kiến trúc và sử dụng Adapter pattern ở cấp đối tượng. Bridge vẫn là quan hệ giữa `ReportView` và `ReportRenderer` để các loại báo cáo và renderer phát triển độc lập.

## Quyết định đặt code và package

Một cách tổ chức package có thể là:

```text
reporting/
  presentation/
    ReportController.java
  application/
    report/
      ReportView.java
      SalesReport.java
      AuditReport.java
      ReportDocument.java
    port/
      ReportRenderer.java
  infrastructure/
    render/
      HtmlReportRenderer.java
      MarkdownReportRenderer.java
      LegacyHtmlRendererAdapter.java
  bootstrap/
    ReportConfiguration.java
```

Tên package không quan trọng bằng quy tắc phụ thuộc:

- Presentation gọi API Application và không tự tạo renderer cụ thể.
- Application sở hữu abstraction, dữ liệu trao đổi và port cần thiết.
- Infrastructure hiện thực port và được phép phụ thuộc thư viện kỹ thuật.
- Bootstrap lắp ghép các lớp cụ thể và cung cấp dependency cho Presentation/Application.
- Application không import Infrastructure; Concrete Implementor không import `SalesReport` hoặc `AuditReport`.

Không đặt mọi interface vào một package `common` chỉ vì chúng đều là interface. Hãy đặt hợp đồng gần phía sở hữu nhu cầu. `ReportRenderer` thuộc Application vì Application cần khả năng kết xuất; `HtmlReportRenderer` thuộc Infrastructure vì nó chứa chi tiết HTML.

## Khi nào không nên thêm Bridge?

Ports and Adapters đã cung cấp một port và adapter không có nghĩa hệ thống cần Bridge. Bridge có ích khi hai chiều biến thể có lý do thay đổi độc lập và dự kiến sẽ mở rộng riêng. Nếu chỉ có một loại abstraction, một implementation ổn định và không có nhu cầu mở rộng theo hai trục, một port đơn giản có thể đủ.

Tránh thêm một hệ phân cấp abstraction chỉ để làm cho sơ đồ giống GoF. Mỗi lớp, interface và tầng ủy quyền đều có chi phí đọc hiểu và bảo trì. Hãy thêm Bridge khi nó loại bỏ sự kết hợp cứng giữa các chiều biến thể thực sự.

## Kiểm thử các ranh giới

Có thể kiểm thử riêng từng trách nhiệm:

- **Application/Bridge test:** dùng `FakeReportRenderer` ghi lại `ReportDocument`, rồi xác nhận `SalesReport` tạo đúng tiêu đề, giá trị và thứ tự mục.
- **Contract test:** chạy cùng bộ kiểm thử trên `HtmlReportRenderer` và `MarkdownReportRenderer` để xác nhận cả hai chấp nhận cùng mô hình dữ liệu và xử lý lỗi theo hợp đồng.
- **Adapter test:** nếu bọc thư viện cũ, xác nhận chuyển đổi từ `ReportDocument` sang API legacy đúng và không làm mất dữ liệu.
- **Composition test:** xác nhận cấu hình ghép đúng loại báo cáo với renderer tương ứng.
- **Inbound adapter test:** kiểm tra controller chuyển request thành lời gọi use case và trả kết quả theo giao thức HTTP/CLI.

Không cần kiểm thử mọi tổ hợp bằng dịch vụ bên ngoài thật. Hãy kiểm thử hợp đồng của từng concrete implementor, các cặp được hỗ trợ và điểm lắp ghép. Khi ma trận tương thích không đầy đủ, factory hoặc composition root cần từ chối cặp không hợp lệ trước khi use case chạy.

## Các lỗi thiết kế thường gặp

- **Đồng nhất mọi port với Bridge.** Port bảo vệ ranh giới ứng dụng; chỉ khi nó tham gia tách hai chiều biến thể độc lập mới có ý nghĩa Bridge.
- **Đồng nhất mọi outbound adapter với Concrete Implementor.** Một adapter có thể chỉ chuyển đổi giao thức cho một use case, không nhất thiết là một nhánh trong hệ phân cấp implementor của Bridge.
- **Để Application import lớp Infrastructure.** Khi đó dependency hướng ra ngoài và việc thay thư viện sẽ lan vào lõi.
- **Để Concrete Implementor biết Refined Abstraction.** Renderer không nên nhận `SalesReport` hoặc `AuditReport`; nó nên nhận `ReportDocument` trung lập.
- **Đưa quy tắc nghiệp vụ vào renderer.** Renderer chỉ chuyển mô hình tài liệu sang định dạng; tính doanh thu hoặc lọc sự kiện thuộc về logic nghiệp vụ.
- **Lắp ghép ở nhiều nơi.** Nếu controller, domain service và use case đều tự tạo renderer, cấu hình có thể không nhất quán. Hãy tập trung wiring tại composition root.
- **Thêm Bridge chỉ để có thể thay implementation lúc runtime.** Khả năng thay dependency không đủ chứng minh cần Bridge; phải có hai chiều biến thể độc lập.

## Câu hỏi đánh giá ranh giới

Trước khi chấp nhận thiết kế, hãy kiểm tra:

1. Abstraction và implementation có thực sự là hai chiều thay đổi độc lập không?
2. Implementor contract có được định nghĩa ở phía cần capability đó không?
3. Concrete Implementor có phụ thuộc vào hợp đồng và công nghệ của nó, nhưng không phụ thuộc vào client hoặc refined abstraction không?
4. Port này có bảo vệ Application khỏi một hệ thống bên ngoài không, hay chỉ là interface nội bộ giữa hai biến thể? Nó có thể đảm nhiệm cả hai vai trò không?
5. Adapter đang chuyển đổi giao thức/interface hay đang được dùng như tên gọi chung cho mọi concrete implementation?
6. Composition root có phải nơi duy nhất chọn và kết nối các lớp cụ thể không?
7. Nếu bỏ Bridge, có xuất hiện lớp kết hợp cho từng cặp biến thể hoặc phụ thuộc concrete type không?

Bridge và Ports and Adapters bổ sung cho nhau khi mỗi ý tưởng được dùng đúng cấp độ. Ports and Adapters giữ lõi ứng dụng độc lập với hạ tầng; Bridge giữ hai chiều biến thể trong một cấu trúc đối tượng độc lập. Một interface có thể đóng vai trò Implementor và outbound port cùng lúc, nhưng quyết định đó phải xuất phát từ trách nhiệm thực tế của nó, không chỉ vì cả hai đều được khai báo bằng `interface` trong Java.
