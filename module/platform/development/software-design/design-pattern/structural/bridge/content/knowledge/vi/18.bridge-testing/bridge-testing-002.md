# Kiểm tra kết quả nghiệp vụ thay vì phụ thuộc quá mức vào thứ tự lời gọi nội bộ

## Kiểm thử Bridge nên bảo vệ điều gì?

Trong Bridge, Abstraction nhận một yêu cầu ở mức nghiệp vụ rồi ủy quyền cho Implementor thực hiện các thao tác cụ thể. Một thao tác cấp cao có thể gọi nhiều phương thức của Implementor, nhưng client thường quan tâm đến **kết quả cuối cùng**: báo cáo có đúng dữ liệu, thiết bị có đạt trạng thái mong muốn, tài liệu có được tạo đúng định dạng hay không.

Kiểm thử quá sát thứ tự lời gọi nội bộ dễ làm bộ kiểm thử trở nên mong manh. Chẳng hạn, một kiểm thử có thể thất bại chỉ vì `SalesReport` đổi cách gom dữ liệu trước khi gọi renderer, dù báo cáo xuất ra vẫn đúng. Khi đó, test đang bảo vệ một cách cài đặt cụ thể thay vì hợp đồng mà client cần.

Điều này không có nghĩa là thứ tự lời gọi luôn không quan trọng. Nếu thứ tự là một phần của hợp đồng quan sát được — ví dụ mở giao dịch trước khi ghi, xác thực trước khi trừ tiền, hoặc đóng tài nguyên sau khi dùng — cần kiểm tra nó. Nguyên tắc là chỉ khóa chặt thứ tự khi nó ảnh hưởng đến kết quả hoặc tính đúng đắn mà hệ thống cam kết.

## Phân biệt kết quả nghiệp vụ và tương tác nội bộ

Giả sử `SalesReport` sử dụng `ReportRenderer` để tạo báo cáo doanh thu. Abstraction có thể gọi `begin()`, `defineColumns()`, `addRow()` nhiều lần và `finish()`. Client quan tâm đến tiêu đề, cột, dữ liệu từng dòng và tổng doanh thu.

| Nên kiểm tra | Chỉ kiểm tra khi đó là hợp đồng cần bảo vệ |
|---|---|
| Tiêu đề báo cáo đúng. | `begin()` phải là lời gọi đầu tiên nếu renderer công bố giao thức vòng đời bắt buộc. |
| Các cột có tên và ý nghĩa đúng. | `defineColumns()` phải xảy ra trước `addRow()` nếu thứ tự đó là tiền điều kiện của Implementor. |
| Các dòng chứa đúng dữ liệu và tổng chính xác. | Số lần `addRow()` nội bộ nếu client không quan sát số lần gọi và kết quả đã đúng. |
| Thứ tự dòng đúng với quy tắc nghiệp vụ, ví dụ theo thời gian. | Một chuỗi lời gọi private cụ thể trong Abstraction. |
| Kết quả đầu ra có định dạng hợp lệ và dùng được. | Một phương thức helper được gọi trước hay sau một helper khác nếu không làm đổi kết quả. |
| Lỗi được báo theo hợp đồng khi dữ liệu hoặc backend không hợp lệ. | Tên lớp fake, tên biến hoặc số lượng đối tượng trung gian. |

Một kiểm thử tốt đặt câu hỏi: *Nếu thay Concrete Implementor hoặc viết lại cách Abstraction điều phối mà client vẫn nhận đúng kết quả, test có tiếp tục xanh không?* Nếu câu trả lời là không chỉ vì thứ tự gọi nội bộ đổi, test có thể đang phụ thuộc quá mức vào cách cài đặt.

## Ví dụ Bridge: tạo báo cáo với nhiều renderer

Ta dùng hai chiều biến thể:

- Phía Abstraction: các loại báo cáo, ví dụ `SalesReport`.
- Phía Implementor: cách trình bày, ví dụ CSV và HTML.

`SalesReport` chịu trách nhiệm chọn dữ liệu, tạo các dòng và tính tổng. `ReportRenderer` chịu trách nhiệm chuyển cấu trúc báo cáo thành đầu ra. Client không cần biết renderer đã nhận bao nhiêu lời gọi nội bộ; client cần một artifact chứa dữ liệu đúng và nội dung có thể sử dụng.

```mermaid
classDiagram
    class SalesReport {
        -ReportRenderer renderer
        +export(sales) ReportArtifact
    }
    class ReportRenderer {
        <<interface>>
        +begin(title)
        +defineColumns(columns)
        +addRow(cells)
        +finish() ReportArtifact
    }
    class CsvRenderer
    class HtmlRenderer
    class ReportArtifact

    SalesReport --> ReportRenderer : composition và ủy quyền
    ReportRenderer <|.. CsvRenderer
    ReportRenderer <|.. HtmlRenderer
    SalesReport --> ReportArtifact : trả kết quả nghiệp vụ
```

## Xây dựng mô hình kết quả có thể kiểm tra

Để kiểm thử độc lập với định dạng, kết quả xuất có thể giữ cả mô hình dữ liệu chuẩn và nội dung đã kết xuất. Mô hình chuẩn cho phép test kiểm tra ý nghĩa báo cáo; nội dung cho phép test riêng từng renderer.

Ví dụ Java dưới đây dùng các lớp lồng nhau để giữ một ví dụ thống nhất trong một tệp. Mã tương thích Java 8.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeOutcomeTestingDemo {
    static final class SaleLine {
        final String date;
        final String product;
        final long amount;

        SaleLine(String date, String product, long amount) {
            this.date = Objects.requireNonNull(date, "date");
            this.product = Objects.requireNonNull(product, "product");
            if (amount < 0) {
                throw new IllegalArgumentException("amount must be non-negative");
            }
            this.amount = amount;
        }
    }

    static final class ReportArtifact {
        final String title;
        final List<String> columns;
        final List<List<String>> rows;
        final String format;
        final String content;

        ReportArtifact(String title, List<String> columns,
                       List<List<String>> rows, String format, String content) {
            this.title = title;
            this.columns = Collections.unmodifiableList(new ArrayList<>(columns));

            List<List<String>> rowCopies = new ArrayList<>();
            for (List<String> row : rows) {
                rowCopies.add(Collections.unmodifiableList(new ArrayList<>(row)));
            }
            this.rows = Collections.unmodifiableList(rowCopies);
            this.format = format;
            this.content = content;
        }
    }

    // Implementor: các thao tác trình bày nguyên thủy.
    interface ReportRenderer {
        void begin(String title);
        void defineColumns(List<String> columns);
        void addRow(List<String> cells);
        ReportArtifact finish();
    }

    // Lớp cơ sở gom dữ liệu chuẩn; renderer con chỉ quyết định định dạng.
    abstract static class CollectingRenderer implements ReportRenderer {
        private String title;
        private final List<String> columns = new ArrayList<>();
        private final List<List<String>> rows = new ArrayList<>();

        @Override
        public void begin(String title) {
            this.title = Objects.requireNonNull(title, "title");
            columns.clear();
            rows.clear();
        }

        @Override
        public void defineColumns(List<String> columns) {
            this.columns.clear();
            this.columns.addAll(columns);
        }

        @Override
        public void addRow(List<String> cells) {
            if (cells.size() != columns.size()) {
                throw new IllegalArgumentException("row must match column count");
            }
            rows.add(new ArrayList<>(cells));
        }

        @Override
        public ReportArtifact finish() {
            return new ReportArtifact(title, columns, rows,
                    formatName(), renderContent(title, columns, rows));
        }

        abstract String formatName();
        abstract String renderContent(String title, List<String> columns,
                                      List<List<String>> rows);
    }

    static final class CsvRenderer extends CollectingRenderer {
        @Override
        String formatName() { return "CSV"; }

        @Override
        String renderContent(String title, List<String> columns,
                             List<List<String>> rows) {
            StringBuilder out = new StringBuilder();
            out.append("# ").append(title).append('\n');
            appendCsvRow(out, columns);
            for (List<String> row : rows) {
                appendCsvRow(out, row);
            }
            return out.toString();
        }

        private void appendCsvRow(StringBuilder out, List<String> cells) {
            for (int i = 0; i < cells.size(); i++) {
                if (i > 0) out.append(',');
                String cell = cells.get(i);
                if (cell.contains(",") || cell.contains("\"")
                        || cell.contains("\n")) {
                    out.append('"').append(cell.replace("\"", "\"\""))
                            .append('"');
                } else {
                    out.append(cell);
                }
            }
            out.append('\n');
        }
    }

    static final class HtmlRenderer extends CollectingRenderer {
        @Override
        String formatName() { return "HTML"; }

        @Override
        String renderContent(String title, List<String> columns,
                             List<List<String>> rows) {
            StringBuilder out = new StringBuilder();
            out.append("<h1>").append(escape(title)).append("</h1><table><thead><tr>");
            for (String column : columns) {
                out.append("<th>").append(escape(column)).append("</th>");
            }
            out.append("</tr></thead><tbody>");
            for (List<String> row : rows) {
                out.append("<tr>");
                for (String cell : row) {
                    out.append("<td>").append(escape(cell)).append("</td>");
                }
                out.append("</tr>");
            }
            return out.append("</tbody></table>").toString();
        }

        private String escape(String value) {
            return value.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace("\"", "&quot;");
        }
    }

    // Abstraction: quyết định dữ liệu và ý nghĩa của báo cáo.
    static final class SalesReport {
        private final ReportRenderer renderer;

        SalesReport(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        ReportArtifact export(List<SaleLine> sales) {
            Objects.requireNonNull(sales, "sales");
            renderer.begin("Revenue report");
            renderer.defineColumns(java.util.Arrays.asList(
                    "Date", "Product", "Amount"));

            long total = 0;
            for (SaleLine sale : sales) {
                renderer.addRow(java.util.Arrays.asList(
                        sale.date, sale.product, Long.toString(sale.amount)));
                total += sale.amount;
            }

            renderer.addRow(java.util.Arrays.asList(
                    "", "Total", Long.toString(total)));
            return renderer.finish();
        }
    }
}
```

`SalesReport` gọi nhiều thao tác Implementor, nhưng client chỉ nhận một `ReportArtifact`. Các renderer khác nhau giữ chung mô hình tiêu đề, cột và dòng; phần `content` khác nhau theo định dạng. Nhờ vậy, kiểm thử có thể xác nhận dữ liệu nghiệp vụ độc lập với HTML hay CSV.

## Dùng fake Implementor để kiểm tra kết quả

Fake trong kiểm thử có thể kế thừa `CollectingRenderer` và trả về mô hình dữ liệu mà nó thu thập. Nó không cần giả lập cách HTML hoặc CSV hoạt động. Mục tiêu là kiểm tra Abstraction đã tạo đúng báo cáo. Đặt `ModelRenderer` như một lớp `static` lồng bên trong `BridgeOutcomeTestingDemo`; phần kiểm thử JUnit đặt ở tệp test cùng package.

```java
// Đặt lớp này bên trong BridgeOutcomeTestingDemo.
static final class ModelRenderer
        extends BridgeOutcomeTestingDemo.CollectingRenderer {
    @Override
    String formatName() { return "MODEL"; }

    @Override
    String renderContent(String title, List<String> columns,
                         List<List<String>> rows) {
        return ""; // Test nghiệp vụ đọc các trường cấu trúc của artifact.
    }
}
```

Ví dụ kiểm thử JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class SalesReportOutcomeTest {
    @Test
    void exportProducesCorrectBusinessData() {
        List<BridgeOutcomeTestingDemo.SaleLine> sales = Arrays.asList(
                new BridgeOutcomeTestingDemo.SaleLine("2026-12-01", "Book", 120),
                new BridgeOutcomeTestingDemo.SaleLine("2026-12-02", "Pen", 30));

        BridgeOutcomeTestingDemo.ReportArtifact result =
                new BridgeOutcomeTestingDemo.SalesReport(
                        new BridgeOutcomeTestingDemo.ModelRenderer()).export(sales);

        assertEquals("Revenue report", result.title);
        assertEquals(Arrays.asList("Date", "Product", "Amount"), result.columns);
        assertEquals(3, result.rows.size());
        assertEquals(Arrays.asList("2026-12-01", "Book", "120"), result.rows.get(0));
        assertEquals(Arrays.asList("2026-12-02", "Pen", "30"), result.rows.get(1));
        assertEquals(Arrays.asList("", "Total", "150"), result.rows.get(2));
    }

    @Test
    void emptyInputStillProducesAZeroTotal() {
        BridgeOutcomeTestingDemo.ReportArtifact result =
                new BridgeOutcomeTestingDemo.SalesReport(
                        new BridgeOutcomeTestingDemo.ModelRenderer())
                        .export(java.util.Collections.emptyList());

        assertEquals(1, result.rows.size());
        assertEquals(Arrays.asList("", "Total", "0"), result.rows.get(0));
    }
}
```

Hai test kiểm tra tiêu đề, cột, nội dung dòng, tổng và trường hợp không có dữ liệu. Chúng không kiểm tra `begin()` phải được gọi đúng một lần, `addRow()` phải được gọi ba lần hay `finish()` phải là lời gọi cuối bằng một danh sách interaction. Nếu sau này Abstraction tính tổng trước rồi mới gửi các dòng, kết quả vẫn giống nhau và test vẫn xanh.

Ở đây, thứ tự các dòng trong artifact vẫn được kiểm tra vì báo cáo cam kết giữ thứ tự dữ liệu đầu vào và đặt dòng tổng ở cuối. Đó là thứ tự của **kết quả nghiệp vụ**, khác với thứ tự chính xác của từng lời gọi nội bộ.

## Kiểm tra nhiều Concrete Implementor bằng cùng một kỳ vọng

Sau khi xác nhận Abstraction tạo đúng mô hình báo cáo, kiểm tra các renderer cụ thể riêng. Có thể dùng cùng dữ liệu đầu vào và xác nhận mỗi định dạng thể hiện cùng nội dung nghiệp vụ.

```java
@Test
void csvRendererPreservesReportValues() {
    BridgeOutcomeTestingDemo.ReportArtifact result =
            new BridgeOutcomeTestingDemo.SalesReport(
                    new BridgeOutcomeTestingDemo.CsvRenderer())
                    .export(Arrays.asList(
                            new BridgeOutcomeTestingDemo.SaleLine(
                                    "2026-12-01", "Book", 120)));

    assertEquals("CSV", result.format);
    assertTrue(result.content.contains("2026-12-01,Book,120"));
    assertTrue(result.content.contains("Total,120"));
}

@Test
void htmlRendererPreservesReportValues() {
    BridgeOutcomeTestingDemo.ReportArtifact result =
            new BridgeOutcomeTestingDemo.SalesReport(
                    new BridgeOutcomeTestingDemo.HtmlRenderer())
                    .export(Arrays.asList(
                            new BridgeOutcomeTestingDemo.SaleLine(
                                    "2026-12-01", "Book", 120)));

    assertEquals("HTML", result.format);
    assertTrue(result.content.contains("<th>Date</th>"));
    assertTrue(result.content.contains("<td>Book</td>"));
    assertTrue(result.content.contains("<td>120</td>"));
}
```

Các test này có kiểm tra chi tiết định dạng vì chúng là kiểm thử riêng cho Concrete Implementor. Chúng vẫn tập trung vào nội dung có ý nghĩa — ngày, sản phẩm, số tiền và tổng — thay vì so sánh toàn bộ chuỗi HTML hoặc CSV theo từng ký tự nếu khoảng trắng hay cách xuống dòng không phải cam kết của sản phẩm.

Nếu định dạng là một API công khai, ví dụ CSV được hệ thống khác nhập tự động, khi đó cần kiểm tra chặt hơn: dấu phân cách, quy tắc quote, encoding, header và newline đều có thể là một phần của hợp đồng.

## Khi nào thứ tự lời gọi thực sự phải được kiểm tra?

Có những Implementor có giao thức trạng thái. Ví dụ, một renderer dạng streaming yêu cầu `begin()` trước khi ghi và `finish()` đúng một lần. Một transaction gateway yêu cầu `beginTransaction()` trước `commit()`. Một thiết bị cần bật nguồn trước khi điều chỉnh cấu hình.

Trong các trường hợp đó, thứ tự là điều kiện đúng đắn, không chỉ là chi tiết nội bộ. Hãy kiểm tra **ràng buộc cần thiết** thay vì sao chép toàn bộ trace của một lần chạy.

| Tình huống | Cách kiểm tra phù hợp |
|---|---|
| Kết quả không phụ thuộc thứ tự các bước tính toán nội bộ | Kiểm tra đầu ra cuối cùng và trạng thái nghiệp vụ. |
| Các dòng báo cáo phải giữ thứ tự theo thời gian | Kiểm tra thứ tự dòng trong artifact. |
| `finish()` không được gọi trước khi bắt đầu | Kiểm tra protocol hoặc dùng fake từ chối trạng thái không hợp lệ. |
| Tiền phải được xác thực trước khi ghi nợ | Kiểm tra thứ tự hai tác dụng phụ có ý nghĩa với tính an toàn. |
| Một helper được gọi trước hay sau helper khác nhưng không đổi kết quả | Không cần khóa thứ tự helper. |

Một test giao thức có thể dùng state machine nhỏ. Đặt enum và lớp renderer dưới đây như các kiểu `static` lồng bên trong `BridgeOutcomeTestingDemo` để chúng dùng chung hợp đồng `ReportRenderer` và `ReportArtifact` đã khai báo ở ví dụ trước:

```java
// Các kiểu này nằm bên trong BridgeOutcomeTestingDemo.
enum RendererState { NEW, STARTED, FINISHED }

static final class ProtocolCheckingRenderer
        implements BridgeOutcomeTestingDemo.ReportRenderer {
    private RendererState state = RendererState.NEW;

    @Override
    public void begin(String title) {
        if (state != RendererState.NEW) {
            throw new IllegalStateException("begin is only valid once");
        }
        state = RendererState.STARTED;
    }

    @Override
    public void defineColumns(List<String> columns) {
        requireStarted();
    }

    @Override
    public void addRow(List<String> cells) {
        requireStarted();
    }

    @Override
    public BridgeOutcomeTestingDemo.ReportArtifact finish() {
        requireStarted();
        state = RendererState.FINISHED;
        return new BridgeOutcomeTestingDemo.ReportArtifact("",
                Collections.emptyList(), Collections.emptyList(), "PROTOCOL", "");
    }

    private void requireStarted() {
        if (state != RendererState.STARTED) {
            throw new IllegalStateException("renderer has not started or is finished");
        }
    }
}
```

Fake này bảo vệ hợp đồng vòng đời của Implementor. Nó không bắt buộc test phải khẳng định mọi lời gọi xảy ra theo một trace cố định; nó chỉ từ chối những chuyển trạng thái không hợp lệ. Nếu có nhiều thứ tự hợp lệ, state machine nên cho phép tất cả các thứ tự đó.

## Tránh các kiểu kiểm thử tương tác quá mong manh

Một số test dùng mock có thể xác minh chính xác chuỗi lời gọi:

```java
// Ví dụ tương tác quá chặt: minh họa điều nên cân nhắc lại.
// verify(renderer).begin("Revenue report");
// InOrder order = inOrder(renderer);
// order.verify(renderer).defineColumns(...);
// order.verify(renderer).addRow(...);
// order.verify(renderer).addRow(...);
// order.verify(renderer).finish();
```

Kiểu kiểm thử này có thể hữu ích khi đang kiểm tra một protocol bắt buộc. Nhưng nếu mục tiêu là bảo đảm báo cáo đúng, nó khóa test vào số lượng dòng và thứ tự lời gọi cụ thể. Khi Abstraction chuyển sang gom dữ liệu trong một collection rồi gửi theo batch, test sẽ thất bại dù kết quả không đổi.

Hãy ưu tiên:

- Fake có thể tạo kết quả hoặc trạng thái quan sát được.
- Assertion trên giá trị trả về, nội dung, trạng thái hoặc sự kiện nghiệp vụ.
- Contract tests chạy cùng kỳ vọng trên nhiều Concrete Implementor.
- Một số interaction tests hẹp chỉ dành cho giao thức có thứ tự bắt buộc.

Không cần loại bỏ mock hoặc verify. Hãy dùng chúng khi tương tác là kết quả cần bảo vệ, chẳng hạn không được gửi thanh toán hai lần hoặc phải giải phóng tài nguyên khi lỗi. Tránh dùng verify để tái tạo từng bước triển khai nếu client không phụ thuộc vào chúng.

## Kiểm thử lỗi và tác dụng phụ ở ranh giới

Kiểm thử kết quả thành công chưa đủ. Bridge thường ủy quyền đến một Implementor có thể truy cập mạng, hệ thống tệp, thiết bị hoặc thư viện bên thứ ba. Hãy kiểm tra những lỗi có ý nghĩa đối với client:

- Backend không khả dụng: Abstraction báo lỗi theo hợp đồng, không trả artifact thành công giả.
- Dữ liệu không hợp lệ: lỗi được phát hiện ở ranh giới phù hợp trước khi tạo tác dụng phụ không thể đảo ngược.
- Gửi hoặc ghi thất bại giữa chừng: trạng thái kết quả không được đánh dấu hoàn tất nếu công việc chưa hoàn tất.
- Retry: chỉ retry khi thao tác có thể lặp an toàn hoặc có khóa chống trùng.
- Dọn dẹp: tài nguyên đã mở được đóng hoặc giải phóng khi xảy ra lỗi.

Nếu một quy trình gồm nhiều Implementor, hãy kiểm tra trạng thái cuối và tác dụng bù trừ khi một bước thất bại. Đừng kiểm tra thứ tự mọi lời gọi chỉ để bắt chước code hiện tại; hãy kiểm tra các điều kiện cần để bảo vệ dữ liệu và tính nhất quán.

## Một chiến lược kiểm thử nhiều lớp

| Lớp kiểm thử | Đối tượng được kiểm tra | Assertion chính |
|---|---|---|
| Unit test Abstraction | `SalesReport` với `ModelRenderer` fake | Tiêu đề, cột, dòng, tổng và quy tắc dữ liệu. |
| Contract test Implementor | Mỗi renderer hoặc fake tuân theo interface | Cùng ngữ nghĩa đầu vào, kết quả, lỗi và protocol. |
| Unit test Concrete Implementor | `CsvRenderer`, `HtmlRenderer` | Định dạng, escaping, encoding và nội dung được biểu diễn. |
| Integration test | Renderer với thư viện hoặc hệ thống thật | Kết nối, ghi tệp, render thực tế và xử lý lỗi môi trường. |
| End-to-end test | Client gọi API Abstraction hoàn chỉnh | Người dùng nhận được báo cáo đúng và có thể sử dụng. |

Mỗi lớp trả lời một câu hỏi khác nhau. Unit test Abstraction không cần biết HTML có thẻ `<table>`; unit test HTML renderer không cần tính lại tổng doanh thu; integration test mới xác nhận backend thật có hoạt động trong môi trường đích.

## Quy trình viết test khi refactor sang Bridge

1. Xác định kết quả mà client quan sát được từ API hiện tại.
2. Tách các quy tắc nghiệp vụ khỏi chi tiết gọi thư viện hoặc backend.
3. Tạo fake Implementor trả về hoặc ghi nhận một kết quả có ý nghĩa.
4. Viết test cho kết quả, trạng thái, dữ liệu và lỗi; không khóa thứ tự nội bộ nếu không cần.
5. Viết contract tests để chạy cùng kỳ vọng trên mọi Concrete Implementor.
6. Bổ sung test protocol chỉ cho các thứ tự thực sự là tiền điều kiện hoặc hậu điều kiện của hợp đồng.
7. Refactor từng bước và chạy lại test sau mỗi thay đổi cấu trúc.
8. Nếu test thất bại, xác định đó là hồi quy hành vi hay test đang phụ thuộc vào chi tiết triển khai trước khi sửa code hoặc kỳ vọng.

## Những lỗi thiết kế thường gặp

- **Assert toàn bộ trace mock cho một kết quả đơn giản:** thay đổi nội bộ nhỏ làm test đỏ dù đầu ra không đổi.
- **Bỏ qua thứ tự có ý nghĩa nghiệp vụ:** kiểm thử chỉ xem tổng cuối mà không phát hiện thứ tự trừ tiền hoặc xác nhận sai.
- **Dùng một fake quá thông minh:** fake tự thực hiện lại logic của Abstraction, khiến test xác nhận chính bản sao của lỗi.
- **Kiểm tra chuỗi định dạng ở mọi lớp:** test Abstraction bị buộc vào HTML hoặc CSV dù nó chỉ cần dữ liệu nghiệp vụ.
- **Chỉ test một Concrete Implementor:** backend còn lại có thể vi phạm hợp đồng mà không được phát hiện.
- **Không kiểm tra lỗi và trạng thái dở dang:** test xanh ở đường thành công nhưng tài nguyên hoặc dữ liệu bị bỏ lại khi lỗi.
- **Dùng test để ép một cách cài đặt:** khi đổi thuật toán nội bộ hợp lệ, test phải tiếp tục xanh nếu hợp đồng không đổi.

## Ghi nhớ

Kiểm thử Bridge nên tập trung vào kết quả mà Abstraction hứa với client: dữ liệu, trạng thái, đầu ra và lỗi. Dùng fake Implementor để kiểm tra nghiệp vụ mà không phụ thuộc backend; dùng contract tests để xác nhận các Concrete Implementor giữ cùng ngữ nghĩa; kiểm tra định dạng ở lớp renderer tương ứng. Chỉ xác minh thứ tự lời gọi khi thứ tự đó là một phần của giao thức hoặc bảo đảm nghiệp vụ. Nhờ vậy, test bảo vệ hợp đồng trong khi vẫn cho phép thay đổi cấu trúc và cách điều phối bên trong.
