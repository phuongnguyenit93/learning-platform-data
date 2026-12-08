# Nhận diện các hệ thống phân cấp phải mở rộng cùng nhau (Parallel Inheritance Hierarchies)

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **Parallel Inheritance Hierarchies** là gì: khi thêm một lớp con ở một hệ phân cấp, nhóm thường phải thêm một lớp con tương ứng ở hệ phân cấp khác để chức năng hoạt động.
- Phát hiện các **cặp kiểu, cặp factory, tên lớp tương ứng, kiểm tra `instanceof`, ép kiểu, chuyển đổi một-một** và các thay đổi đồng thời có tính lặp.
- Phân biệt **hai hệ phân cấp phụ thuộc không cần thiết** với những cặp thành phần được tách có chủ đích vì ranh giới domain, framework, tích hợp hoặc hợp đồng mở rộng.
- Lập **bản đồ phụ thuộc và ma trận thay đổi** để kiểm chứng bằng mã, test, lịch sử commit/PR và dữ liệu lỗi thay vì chỉ dựa trên tên class giống nhau.
- Chọn cách cải thiện phù hợp: **Move Method, Collapse Hierarchy, Extract Policy/Strategy, Replace Inheritance with Delegation/Composition, Adapter hoặc giữ nguyên**.
- Thực hành với ví dụ Java 17/JUnit 5: chuyển hai hệ phân cấp theo định dạng báo cáo thành **một mô hình dữ liệu và một nhóm renderer được kết hợp vào service**.
- Nhận diện rủi ro của refactoring: thay đổi định dạng đầu ra, ngoại lệ, API public, cách tạo đối tượng, trạng thái mutable và **Premature Generalization**.

## 1. Parallel Inheritance Hierarchies là gì?

Một **hệ phân cấp kế thừa** gồm kiểu cha và các kiểu con. Ví dụ:

```java
abstract class ReportDocument {}
final class TextReportDocument extends ReportDocument {}
final class TsvReportDocument extends ReportDocument {}
```

Bản thân việc có một hệ phân cấp không có nghĩa thiết kế sai. Dấu hiệu đáng điều tra xuất hiện khi **mỗi lớp con mới ở hệ thứ nhất lại kéo theo một lớp con mới ở hệ thứ hai**:

```java
abstract class ReportExporter {}
final class TextReportExporter extends ReportExporter {}
final class TsvReportExporter extends ReportExporter {}
```

Khi bổ sung định dạng `MARKDOWN`, nhóm phải tạo đồng thời `MarkdownReportDocument` và `MarkdownReportExporter`, cập nhật nơi ghép hai lớp, rồi kiểm tra chúng có tương ứng đúng không.

**Parallel Inheritance Hierarchies** là code smell khi hai hệ phân cấp phải **phát triển theo từng cặp** mà sự ghép cặp đó không phản ánh hai trách nhiệm độc lập có giá trị.

Câu hỏi quan trọng:

> **Nếu thêm một subtype ở hệ A mà gần như luôn phải thêm subtype cùng tên ở hệ B, đây có phải hai chiều biến thể thật sự độc lập, hay cùng một khái niệm đang bị biểu diễn hai lần?**

Điểm mấu chốt không phải *cùng có kế thừa*, mà là **mối phụ thuộc khi mở rộng** và **chi phí đồng bộ hai cấu trúc**.

### Một sơ đồ điển hình

```mermaid
flowchart TB
    subgraph H1["Hệ phân cấp 1: Dữ liệu theo định dạng"]
        D["ReportDocument"] --> DT["TextReportDocument"]
        D --> DV["TsvReportDocument"]
        D --> DM["MarkdownReportDocument"]
    end
    subgraph H2["Hệ phân cấp 2: Bộ xuất theo định dạng"]
        E["ReportExporter"] --> ET["TextReportExporter"]
        E --> EV["TsvReportExporter"]
        E --> EM["MarkdownReportExporter"]
    end
    DT -. "phải đi cặp" .-> ET
    DV -. "phải đi cặp" .-> EV
    DM -. "phải đi cặp" .-> EM
```

Sơ đồ minh họa một **cặp hệ phân cấp khả nghi**. Trước khi gọi đây là smell, cần xem các lớp có thực sự gắn một-một trong code/caller và mỗi khi thêm loại mới có buộc sửa đồng thời không.

## 2. Vì sao dễ hình thành các hệ phân cấp song song?

Một số con đường thường gặp:

1. **Bắt đầu từ một kiểu dữ liệu và một thao tác.** Khi có định dạng thứ hai, nhóm tạo hai subclass để tránh `if/else`.
2. **Tái sử dụng code bằng inheritance.** Lớp con chỉ khác một chuỗi kiểu hoặc cách tạo exporter, nhưng vẫn cần cả một lớp.
3. **Mở rộng theo mẫu cũ.** Developer thấy `TextReportDocument` và `TextReportExporter` nên copy-paste thành cặp TSV, Markdown.
4. **Mỗi factory duy trì một tập type code.** Factory tạo document và factory tạo exporter đều phải cập nhật khi thêm định dạng.
5. **Ghép cặp bằng tên hoặc ép kiểu.** Exporter kỳ vọng một subtype đúng định dạng; chỉ khác tên nhưng runtime vẫn có thể ghép sai.
6. **Không có nơi sở hữu biến thể rõ ràng.** “Định dạng” bị đặt đồng thời vào kiểu dữ liệu và thuật toán xuất.

Một thay đổi tưởng nhỏ có thể thành:

```text
Thêm định dạng MARKDOWN
  -> Tạo MarkdownReportDocument
  -> Tạo MarkdownReportExporter
  -> Sửa DocumentFactory
  -> Sửa ExporterFactory
  -> Sửa điều kiện chọn cặp
  -> Thêm test ghép cặp + test định dạng
```

**Không phải số file thay đổi tự nó là lỗi.** Một tính năng mới hoàn toàn có thể cần API, UI, test và tài liệu được cập nhật đồng bộ. Smell nằm ở **hai biểu diễn kế thừa phải bắt kịp nhau** và ở khả năng một bên thay đổi thiếu bên kia.

## 3. Cách nhận diện: nhìn quan hệ mở rộng, không chỉ tên lớp

### 3.1. Tên subclass có quy luật một-một

Một nhóm có:

| Hệ dữ liệu | Hệ xử lý | Sự tương ứng |
| --- | --- | --- |
| `TextReportDocument` | `TextReportExporter` | TEXT |
| `TsvReportDocument` | `TsvReportExporter` | TSV |
| `MarkdownReportDocument` | `MarkdownReportExporter` | MARKDOWN |

Đây là **tín hiệu khởi đầu**. Một hệ thống có thể chủ đích có các cặp như `CreateOrderCommand`–`CreateOrderHandler` hoặc `ApiOrderDto`–`OrderMapper` vì mỗi bên thuộc ranh giới riêng. Không được kết luận chỉ từ tên giống nhau.

### 3.2. Factory chọn hai kiểu theo cùng một nhánh

```java
// Hai nơi cần hiểu cùng một tập định dạng.
ReportDocument document = documentFactory.create("TEXT", data);
ReportExporter exporter = exporterFactory.forFormat("TEXT");
```

Nếu luôn phải giữ hai factory đồng bộ, một loại mới có thể tạo document thành công nhưng không tìm được exporter.

Tìm **điều kiện lặp**, **type code** và nơi caller phải truyền cùng thông tin định dạng nhiều lần.

### 3.3. Ép kiểu và `instanceof` để kiểm tra “đúng cặp”

```java
String export(ReportDocument document) {
    if (!(document instanceof TextReportDocument)) {
        throw new IllegalArgumentException("Wrong report subtype");
    }
    // ...
}
```

Nếu mỗi exporter làm điều tương tự với subtype riêng, kiểu cha `ReportDocument` đã không đủ để diễn đạt hợp đồng thật. Caller có thể ghép `TsvReportDocument` với `TextReportExporter`, chỉ bị lỗi ở runtime.

### 3.4. Dữ liệu lặp lại nhưng subclass không có bất biến riêng

`TextReportDocument` và `TsvReportDocument` đều chỉ chứa **cùng các dòng bán hàng**, không có field hay quy tắc riêng, nhưng mỗi kiểu dùng tên class để nói “xuất theo định dạng nào”.

Có thể **định dạng là một lựa chọn về thuật toán xuất**, không phải subtype của nội dung báo cáo.

### 3.5. Những thay đổi phải luôn đi theo cặp

Khi đổi một loại dữ liệu, nhiều commit có thể phải sửa lớp xử lý mang tên tương ứng. Khi thêm subtype, thường phát sinh hai lớp và hai nhánh factory. Đây là dấu hiệu có thể kiểm chứng bằng lịch sử thay đổi, nhưng không tự chứng minh hai nơi trùng trách nhiệm: cần đọc **vì sao** chúng thay đổi.

## 4. Ba mức độ bằng chứng

| Mức bằng chứng | Ví dụ quan sát | Ý nghĩa |
| --- | --- | --- |
| **Gợi ý** | Hai hệ class có tên cùng tiền tố, cùng hậu tố | Nên xem xét, chưa kết luận |
| **Mạnh hơn** | Exporter ép kiểu về subclass tương ứng; hai factory dùng cùng type code | Có sự ghép cặp về cấu trúc |
| **Có tác động** | Thêm một loại buộc sửa cả hai hierarchy; từng có lỗi ghép sai hoặc thiếu một nhánh | Có chi phí/rủi ro bảo trì thực tế |

Một chẩn đoán tốt cần ghi cả **phản chứng**:

- Hai nhóm có hợp đồng tách biệt không?
- Có ranh giới bảo mật, persistence hoặc wire protocol không?
- Việc mở rộng đồng thời có phải yêu cầu hợp lệ của một kiến trúc plugin?
- Một hierarchy có được sinh tự động từ schema không?
- Caller ngoài có phụ thuộc vào subtype hay constructor không?
- Nếu gộp, rủi ro về trách nhiệm và khả năng thay thế có tăng không?

**Không có ngưỡng “ba cặp lớp là smell”.** Có thể một cặp đã gây lỗi, hoặc nhiều cặp vẫn hợp lý khi phục vụ hai hợp đồng độc lập.

## 5. Ví dụ xuyên suốt: dữ liệu báo cáo bán hàng và bộ xuất báo cáo

Giả sử ứng dụng tạo báo cáo bán hàng đơn giản:

- Mỗi dòng có `sku`, `quantity`, `unitPriceVnd`.
- `sku` chỉ gồm chữ in hoa, số hoặc dấu gạch nối trong ví dụ.
- Số lượng phải dương, đơn giá VND không âm.
- Tiền một dòng = số lượng × đơn giá; tổng báo cáo là tổng các dòng.
- Sử dụng phép toán kiểm tra overflow.
- Định dạng `TEXT` hiển thị dòng dễ đọc cho người dùng.
- Định dạng `TSV` hiển thị các cột cách nhau bằng tab theo hợp đồng minh họa.
- Thứ tự dòng giữ nguyên như đầu vào; dấu xuống dòng được chuẩn hóa thành LF (`\n`).

Đặc tả này phục vụ bài học, không đại diện hợp đồng báo cáo thương mại thực. Hệ thống thật có thể cần tiền tệ đa loại, thuế, hàng bị trả, chiết khấu, escape CSV/TSV, locale và phiên bản định dạng.

### 5.1. Kiểu dữ liệu chung cho một dòng

Java 17:

```java
import java.util.Objects;

record SalesLine(String sku, int quantity, long unitPriceVnd) {
    SalesLine {
        Objects.requireNonNull(sku, "sku");

        if (!sku.matches("[A-Z0-9-]+")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (unitPriceVnd < 0L) {
            throw new IllegalArgumentException(
                "Negative unit price"
            );
        }
    }

    long totalVnd() {
        return Math.multiplyExact(
            unitPriceVnd, (long) quantity
        );
    }
}
```

Việc giới hạn `sku` giúp ví dụ TSV có thể sử dụng trực tiếp mã sản phẩm mà không gặp tab hoặc dòng mới trong dữ liệu. **Không nên áp quy tắc SKU này cho mọi hệ thống thực**; nếu hỗ trợ dữ liệu từ người dùng, phải có escape/encoding phù hợp và kiểm tra nguy cơ công thức spreadsheet.

### 5.2. Kết quả định dạng cần giữ trước và sau refactoring

Với hai dòng:

| SKU | Số lượng | Đơn giá | Thành tiền |
| --- | ---: | ---: | ---: |
| BOOK | 2 | 120.000đ | 240.000đ |
| PEN | 1 | 50.000đ | 50.000đ |
| **Tổng** | | | **290.000đ** |

TEXT mong đợi:

```text
BOOK: 2 x 120000 VND = 240000
PEN: 1 x 50000 VND = 50000
TOTAL: 290000 VND
```

TSV mong đợi (ký hiệu `\t` ở phần mô tả biểu thị **một ký tự tab thực**):

```text
sku\tqty\tunitPriceVnd\tlineTotalVnd
BOOK\t2\t120000\t240000
PEN\t1\t50000\t50000
TOTAL\t\t\t290000
```

Trong file đầu ra thật, các chuỗi `\t` sẽ là tab, không phải hai ký tự backslash và `t`. Test Java sẽ so sánh chính xác chuỗi chứa ký tự điều khiển.

## 6. Trước refactoring: hai hierarchy theo cùng một định dạng

Đầu tiên, một lớp cha cho báo cáo và hai subtype chỉ khác tên định dạng:

```java
import java.util.List;
import java.util.Objects;

abstract class LegacySalesReport {
    private final List<SalesLine> lines;

    LegacySalesReport(List<SalesLine> lines) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty report");
        }
        this.lines = List.copyOf(lines);
    }

    List<SalesLine> lines() {
        return lines;
    }

    long totalVnd() {
        long total = 0L;
        for (SalesLine line : lines) {
            total = Math.addExact(total, line.totalVnd());
        }
        return total;
    }
}

final class TextSalesReport extends LegacySalesReport {
    TextSalesReport(List<SalesLine> lines) {
        super(lines);
    }
}

final class TsvSalesReport extends LegacySalesReport {
    TsvSalesReport(List<SalesLine> lines) {
        super(lines);
    }
}
```

Quan sát:

- Cả hai subtype **dùng cùng dữ liệu và công thức**.
- Không có bất biến nội tại nào khiến `TextSalesReport` và `TsvSalesReport` phải là hai loại dữ liệu khác nhau.
- Khác biệt nằm ở **cách xuất chuỗi**, một trách nhiệm thuộc tầng trình bày/đầu ra.

Tiếp theo, hierarchy thứ hai gồm exporter:

```java
abstract class LegacyReportExporter {
    abstract String export(LegacySalesReport report);
}

final class TextSalesExporter extends LegacyReportExporter {
    @Override
    String export(LegacySalesReport report) {
        if (!(report instanceof TextSalesReport textReport)) {
            throw new IllegalArgumentException(
                "TEXT exporter requires TextSalesReport"
            );
        }

        StringBuilder out = new StringBuilder();
        for (SalesLine line : textReport.lines()) {
            out.append(line.sku()).append(": ")
                .append(line.quantity()).append(" x ")
                .append(line.unitPriceVnd())
                .append(" VND = ")
                .append(line.totalVnd()).append('\n');
        }
        return out.append("TOTAL: ")
            .append(textReport.totalVnd())
            .append(" VND\n").toString();
    }
}

final class TsvSalesExporter extends LegacyReportExporter {
    @Override
    String export(LegacySalesReport report) {
        if (!(report instanceof TsvSalesReport tsvReport)) {
            throw new IllegalArgumentException(
                "TSV exporter requires TsvSalesReport"
            );
        }

        StringBuilder out = new StringBuilder(
            "sku\tqty\tunitPriceVnd\tlineTotalVnd\n"
        );
        for (SalesLine line : tsvReport.lines()) {
            out.append(line.sku()).append('\t')
                .append(line.quantity()).append('\t')
                .append(line.unitPriceVnd()).append('\t')
                .append(line.totalVnd()).append('\n');
        }
        return out.append("TOTAL\t\t\t")
            .append(tsvReport.totalVnd())
            .append('\n').toString();
    }
}
```

Hai exporter phải biết **subtype tương ứng** của hierarchy đầu. Đây chính là sự phụ thuộc cần điều tra.

### 6.1. Một factory ghép cặp theo subtype

```java
final class LegacyExportFactory {
    LegacyReportExporter forReport(LegacySalesReport report) {
        if (report instanceof TextSalesReport) {
            return new TextSalesExporter();
        }
        if (report instanceof TsvSalesReport) {
            return new TsvSalesExporter();
        }
        throw new IllegalArgumentException(
            "Unsupported report subtype"
        );
    }
}
```

Caller:

```java
LegacySalesReport report = new TextSalesReport(lines);
LegacyReportExporter exporter =
    new LegacyExportFactory().forReport(report);

String text = exporter.export(report);
```

**Điểm bất tiện:** việc chọn TEXT đã nằm trong **kiểu `TextSalesReport`**, nhưng factory vẫn phải nhận diện để chọn `TextSalesExporter`.

Một lỗi ghép cặp như:

```java
new TsvSalesExporter().export(
    new TextSalesReport(lines)
);
```

sẽ ném ngoại lệ ở runtime dù cả hai đều có kiểu cha hợp lệ. Hai hệ kế thừa tạo cảm giác có thể thay thế nhưng **hợp đồng thực tế chỉ cho phép các cặp tương ứng**.

### 6.2. Nếu thêm định dạng MARKDOWN

Trong thiết kế hiện tại cần xét ít nhất:

- Một `MarkdownSalesReport extends LegacySalesReport`.
- Một `MarkdownSalesExporter extends LegacyReportExporter`.
- Nhánh mới của factory.
- Đường tạo đúng subclass mới ở caller/factory tạo báo cáo.
- Test kết quả và test ghép cặp.

Điều đáng chú ý: **nội dung bán hàng không đổi** khi thêm định dạng MARKDOWN. Vậy việc tạo thêm subtype cho dữ liệu có thể không mang giá trị.

## 7. Xác định trách nhiệm: dữ liệu và định dạng là hai việc khác nhau

Hãy so sánh:

| Thành phần | Câu hỏi nó nên trả lời | Có cần biết? |
| --- | --- | --- |
| Dữ liệu báo cáo | Có những dòng bán hàng nào? Tổng tiền là bao nhiêu? | SKU, số lượng, đơn giá, thứ tự |
| Bộ kết xuất TEXT | Dữ liệu được viết thành chuỗi dễ đọc thế nào? | Quy tắc TEXT, không cần subtype dữ liệu |
| Bộ kết xuất TSV | Dữ liệu thành tab/column thế nào? | Quy tắc TSV, không cần subclass dữ liệu |
| Service điều phối | Caller yêu cầu định dạng nào? Dùng renderer nào? | Chọn implementation, xử lý unsupported format |
| File/HTTP adapter | Ghi chuỗi ra file hoặc trả response ra sao? | Encoding, headers, I/O và lỗi hạ tầng |

Trong ví dụ, định dạng không phải thuộc tính bất biến của **nội dung bán hàng**. Nó là một **chiều biến thể đầu ra**.

Nếu mô hình hóa đúng, ta có thể giữ:

- **Một kiểu dữ liệu `SalesReport`** cho nội dung.
- **Một hợp đồng `ReportRenderer`** cho các cách chuyển nội dung thành chuỗi.
- **Một bước lựa chọn renderer** theo định dạng.

Không còn yêu cầu “thêm `XReport` thì phải thêm `XExporter`”.

### Sơ đồ hướng cải thiện

```mermaid
flowchart LR
    A["SalesReport (dữ liệu chung)"] --> S["SalesReportExportService"]
    B["ExportFormat.TEXT / TSV"] --> S
    S --> I["ReportRenderer"]
    I --> T["TextReportRenderer"]
    I --> V["TsvReportRenderer"]
    T --> R["Chuỗi TEXT"]
    V --> U["Chuỗi TSV"]
```

Mỗi lần gọi export, service chọn **một** renderer phù hợp, không cần tạo report subtype theo định dạng.

## 8. Sau refactoring: một mô hình dữ liệu bất biến

```java
import java.util.List;
import java.util.Objects;

record SalesReport(List<SalesLine> lines) {
    SalesReport {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty report");
        }
        lines = List.copyOf(lines);
    }

    long totalVnd() {
        long total = 0L;
        for (SalesLine line : lines) {
            total = Math.addExact(
                total,
                line.totalVnd()
            );
        }
        return total;
    }
}
```

`SalesReport` chỉ giữ nội dung và quy tắc tính tổng. Nó không biết có TEXT, TSV hay một định dạng mới.

**Tại sao `List.copyOf` quan trọng?**

Nó tạo một snapshot danh sách không sửa được bằng các method của List; cùng với record `SalesLine` có dữ liệu chỉ gồm primitive/chuỗi, ví dụ không có phần tử mutable để bị sửa sau khi tạo.

Dù vậy, `List.copyOf` **không tự deep-copy mọi object**. Với phần tử mutable trong hệ thống thật, phải xem ownership và cách snapshot. Không dùng từ “bất biến” chỉ vì một field được khai báo `final`.

**Không tự đổi thời điểm lỗi:** thiết kế mới từ chối danh sách rỗng ở constructor giống mã trước. Nếu mã trước cho phép tạo report rỗng rồi điền dần, chuyển sang record bất biến có thể thay đổi hợp đồng và cần kế hoạch riêng.

## 9. Sau refactoring: định dạng thuộc renderer, không thuộc subtype báo cáo

### 9.1. Tập định dạng được hỗ trợ

```java
enum ReportFormat {
    TEXT,
    TSV
}
```

Enum này là một **lựa chọn về xuất dữ liệu**. Nó không khiến `SalesReport` phải thay thành `TextSalesReport` hoặc `TsvSalesReport`.

### 9.2. Một hợp đồng nhỏ cho thuật toán kết xuất

```java
interface ReportRenderer {
    String render(SalesReport report);
}
```

Ở đây, renderer tạo **chuỗi thuần**; thao tác ghi file, stream, mạng hoặc response HTTP có thể thuộc adapter khác. Tách này giúp không trộn lỗi định dạng với lỗi I/O.

### 9.3. TEXT renderer

```java
import java.util.Objects;

final class TextReportRenderer implements ReportRenderer {
    @Override
    public String render(SalesReport report) {
        Objects.requireNonNull(report, "report");

        StringBuilder out = new StringBuilder();
        for (SalesLine line : report.lines()) {
            out.append(line.sku()).append(": ")
                .append(line.quantity()).append(" x ")
                .append(line.unitPriceVnd())
                .append(" VND = ")
                .append(line.totalVnd()).append('\n');
        }

        return out.append("TOTAL: ")
            .append(report.totalVnd())
            .append(" VND\n").toString();
    }
}
```

### 9.4. TSV renderer

```java
import java.util.Objects;

final class TsvReportRenderer implements ReportRenderer {
    @Override
    public String render(SalesReport report) {
        Objects.requireNonNull(report, "report");

        StringBuilder out = new StringBuilder(
            "sku\tqty\tunitPriceVnd\tlineTotalVnd\n"
        );
        for (SalesLine line : report.lines()) {
            out.append(line.sku()).append('\t')
                .append(line.quantity()).append('\t')
                .append(line.unitPriceVnd()).append('\t')
                .append(line.totalVnd()).append('\n');
        }

        return out.append("TOTAL\t\t\t")
            .append(report.totalVnd())
            .append('\n').toString();
    }
}
```

Hai renderer có cùng hợp đồng với một kiểu dữ liệu **không chứa thông tin định dạng**. Không cần ép kiểu `TextSalesReport` hoặc `TsvSalesReport`.

### 9.5. Service kết hợp dữ liệu và renderer

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;
import java.util.Objects;

final class SalesReportExportService {
    private final Map<ReportFormat, ReportRenderer> renderers;

    SalesReportExportService(
            Map<ReportFormat, ReportRenderer> configured
    ) {
        Objects.requireNonNull(configured, "configured");

        EnumMap<ReportFormat, ReportRenderer> copy =
            new EnumMap<>(ReportFormat.class);

        for (var entry : configured.entrySet()) {
            ReportFormat format =
                Objects.requireNonNull(entry.getKey(), "format");
            ReportRenderer renderer =
                Objects.requireNonNull(entry.getValue(), "renderer");
            copy.put(format, renderer);
        }

        this.renderers = Collections.unmodifiableMap(copy);
    }

    String export(SalesReport report, ReportFormat format) {
        Objects.requireNonNull(report, "report");
        Objects.requireNonNull(format, "format");

        ReportRenderer renderer = renderers.get(format);
        if (renderer == null) {
            throw new IllegalArgumentException(
                "Unsupported report format: " + format
            );
        }
        return renderer.render(report);
    }
}
```

Đây là một ví dụ **composition**:

- Service **có các renderer**, không kế thừa renderer.
- Khả năng chọn định dạng nằm ở chỗ lắp ráp dependency.
- Không cho caller ghép một subclass report với subclass exporter không phù hợp.
- Nếu một định dạng chưa được cấu hình, service **báo lỗi tường minh**, không tự chọn TEXT.
- Cấu hình renderer được chụp bằng một `EnumMap` riêng và bọc không cho sửa qua reference gốc. Điều đó **không chứng minh mỗi renderer là thread-safe**; còn phụ thuộc implementation.

Lắp ráp:

```java
import java.util.List;
import java.util.Map;

SalesReport report = new SalesReport(
    List.of(
        new SalesLine("BOOK", 2, 120_000L),
        new SalesLine("PEN", 1, 50_000L)
    )
);

SalesReportExportService exporter =
    new SalesReportExportService(
        Map.of(
            ReportFormat.TEXT, new TextReportRenderer(),
            ReportFormat.TSV, new TsvReportRenderer()
        )
    );

String text = exporter.export(report, ReportFormat.TEXT);
String tsv = exporter.export(report, ReportFormat.TSV);
```

Hai lời gọi dùng **cùng một report** và nhận hai cách trình bày khác nhau. Không cần nhân đôi dữ liệu hoặc hệ phân cấp của report.

## 10. Điều gì thật sự được giảm sau khi refactor?

| Câu hỏi | Trước | Sau |
| --- | --- | --- |
| Thêm định dạng MARKDOWN | Tạo subclass dữ liệu và exporter tương ứng | Thêm renderer, giá trị định dạng và wiring thích hợp |
| Nội dung report có biết định dạng? | Có, thông qua subtype | Không |
| Exporter có ép kiểu report? | Có | Không |
| Có thể ghép sai hai subtype? | Có, lỗi runtime | Không còn kiểu cặp tương ứng |
| Công thức tổng tiền đặt ở đâu? | Lớp cha dữ liệu | `SalesReport` |
| Xử lý định dạng thuộc về ai? | Các exporter, nhưng gắn subtype | Các renderer |
| Chọn renderer thuộc về ai? | Factory theo subtype report | Export service theo `ReportFormat` |
| Tính tương thích API cũ | Cần kiểm tra trước khi đổi | Vẫn cần migration nếu public API đã dùng |
| Số lượng class | Có thể nhiều | Có thể ít hơn, không phải tiêu chí duy nhất |

**Sau refactor vẫn có thể phải sửa enum, đăng ký renderer, test và tài liệu khi thêm một định dạng.** Đây là các thay đổi hợp lý để bổ sung tính năng mới. Khác biệt là không còn **hai hierarchy subclass được tạo thành từng cặp** chỉ vì một biến thể về định dạng.

## 11. Kiểm chứng kết quả bằng JUnit 5

Trước khi di chuyển cấu trúc, cần có **characterization test** cho đầu ra cũ, sau đó **contract test** cho đầu ra mới.

### 11.1. Test đúng các dòng và số tiền

Các test sau dùng Java 17/JUnit 5 và các class đã khai báo ở mục trước.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class SalesReportExportServiceTest {
    private final SalesReportExportService exporter =
        new SalesReportExportService(
            Map.of(
                ReportFormat.TEXT, new TextReportRenderer(),
                ReportFormat.TSV, new TsvReportRenderer()
            )
        );

    private SalesReport sample() {
        return new SalesReport(
            List.of(
                new SalesLine("BOOK", 2, 120_000L),
                new SalesLine("PEN", 1, 50_000L)
            )
        );
    }

    @Test
    void textOutputHasExpectedLinesAndTotal() {
        String expected =
            "BOOK: 2 x 120000 VND = 240000\n"
            + "PEN: 1 x 50000 VND = 50000\n"
            + "TOTAL: 290000 VND\n";

        assertEquals(
            expected,
            exporter.export(sample(), ReportFormat.TEXT)
        );
    }

    @Test
    void tsvOutputHasCorrectColumnsAndTotal() {
        String expected =
            "sku\tqty\tunitPriceVnd\tlineTotalVnd\n"
            + "BOOK\t2\t120000\t240000\n"
            + "PEN\t1\t50000\t50000\n"
            + "TOTAL\t\t\t290000\n";

        assertEquals(
            expected,
            exporter.export(sample(), ReportFormat.TSV)
        );
    }

    @Test
    void oneReportSupportsDifferentRenderers() {
        SalesReport report = sample();

        assertEquals(290_000L, report.totalVnd());
        assertTrue(
            exporter.export(report, ReportFormat.TEXT)
                .contains("TOTAL: 290000 VND")
        );
        assertTrue(
            exporter.export(report, ReportFormat.TSV)
                .contains("TOTAL\t\t\t290000")
        );
    }

    @Test
    void missingRendererIsAnExplicitError() {
        SalesReportExportService onlyText =
            new SalesReportExportService(
                Map.of(
                    ReportFormat.TEXT,
                    new TextReportRenderer()
                )
            );

        assertThrows(
            IllegalArgumentException.class,
            () -> onlyText.export(
                sample(), ReportFormat.TSV
            )
        );
    }
}
```

### 11.2. Bảo vệ dữ liệu và phép tính ở biên

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class SalesReportContractTest {
    @Test
    void rejectsInvalidLineAndEmptyReport() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new SalesLine("book", 1, 10L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new SalesLine("BOOK", 0, 10L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new SalesLine("BOOK", 1, -1L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new SalesReport(List.of())
        );
    }

    @Test
    void externalListChangesDoNotModifyReport() {
        List<SalesLine> source = new ArrayList<>();
        source.add(new SalesLine("BOOK", 2, 120_000L));

        SalesReport report = new SalesReport(source);
        source.add(new SalesLine("PEN", 1, 50_000L));

        assertEquals(240_000L, report.totalVnd());
        assertEquals(1, report.lines().size());
        assertThrows(
            UnsupportedOperationException.class,
            () -> report.lines().add(
                new SalesLine("NEW", 1, 1L)
            )
        );
    }

    @Test
    void overflowIsNotSilentlyWrapped() {
        SalesReport report = new SalesReport(
            List.of(
                new SalesLine("BIG", 1, Long.MAX_VALUE),
                new SalesLine("EXTRA", 1, 1L)
            )
        );

        assertThrows(
            ArithmeticException.class,
            report::totalVnd
        );
    }
}
```

Không dùng `int` cho tiền VND có thể lớn; nhưng dùng `long` cũng phải cân nhắc overflow, đơn vị và cách làm tròn. Trong hệ thống thật có thể cần kiểu Money có currency hoặc `BigDecimal` tùy hợp đồng.

### 11.3. Đối chiếu hành vi cũ và mới

Trong một nhánh migration có cả code cũ và code mới, có thể kiểm tra hai kiểu output trùng nhau:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class LegacyParityTest {
    @Test
    void oldAndNewTextOutputsMatchForRepresentativeInput() {
        List<SalesLine> lines = List.of(
            new SalesLine("BOOK", 2, 120_000L),
            new SalesLine("PEN", 1, 50_000L)
        );

        LegacySalesReport oldReport =
            new TextSalesReport(lines);
        String oldOutput =
            new LegacyExportFactory()
                .forReport(oldReport)
                .export(oldReport);

        SalesReportExportService newExporter =
            new SalesReportExportService(
                Map.of(
                    ReportFormat.TEXT,
                    new TextReportRenderer()
                )
            );
        String newOutput = newExporter.export(
            new SalesReport(lines),
            ReportFormat.TEXT
        );

        assertEquals(oldOutput, newOutput);
    }

    @Test
    void oldAndNewTsvOutputsMatchForRepresentativeInput() {
        List<SalesLine> lines = List.of(
            new SalesLine("BOOK", 2, 120_000L),
            new SalesLine("PEN", 1, 50_000L)
        );

        LegacySalesReport oldReport =
            new TsvSalesReport(lines);
        String oldOutput =
            new LegacyExportFactory()
                .forReport(oldReport)
                .export(oldReport);

        SalesReportExportService newExporter =
            new SalesReportExportService(
                Map.of(
                    ReportFormat.TSV,
                    new TsvReportRenderer()
                )
            );
        String newOutput = newExporter.export(
            new SalesReport(lines),
            ReportFormat.TSV
        );

        assertEquals(oldOutput, newOutput);
    }
}
```

Các test so sánh này là **ví dụ về cách kiểm chứng**, không phải báo cáo đã chạy test trong repository. Kết quả trùng nhau với **hai input đại diện** chưa chứng minh đầy đủ tương đương: còn cần xem nhiều dòng, biên overflow, dữ liệu sai, encoding, locale và mọi caller.

### 11.4. Chứng minh điều gì, và chưa chứng minh điều gì?

| Kiểm chứng | Chứng minh trong phạm vi test | Không chứng minh |
| --- | --- | --- |
| TEXT/TSV expected string | Output các ca được chọn | Mọi phiên bản/locale/đầu vào đều đúng |
| Old vs new parity | Hai implementation trùng một số hành vi | Không có breaking change ở public API |
| Missing renderer | Không dùng fallback im lặng | Việc cấu hình DI production luôn đúng |
| List snapshot | Caller không sửa được danh sách qua alias ví dụ | Mọi phần tử tùy ý đều bất biến sâu |
| Overflow | Một trường hợp cộng vượt giới hạn bị chặn | Không có mọi loại lỗi số học |
| Render hai định dạng | Cùng dữ liệu có thể dùng hai thuật toán | Renderer có I/O hoặc cache bên ngoài luôn thread-safe |

**Không nên xóa test cũ ngay khi test mới xanh.** Giữ đủ contract test trong thời gian migration và xác nhận consumer đã chuyển đúng.

## 12. Phân biệt hai hệ phân cấp thực sự độc lập

Không phải cứ có hai hierarchy tương ứng là nên hợp nhất.

Ví dụ trong một ứng dụng:

- `ApiCustomerDto` và `CustomerMapper` được thiết kế để cô lập schema API bên ngoài.
- `CreateOrderCommand` và `CreateOrderHandler` tách một **thông điệp bất biến** khỏi **hành vi thực thi có dependency**.
- Một hệ AST node và một hệ visitor có thể là lựa chọn **có chủ đích** để tập trung nhóm thao tác trên các node.
- Một nhóm entity domain và một nhóm adapter persistence bảo vệ các ranh giới khác nhau.

Ở các tình huống này, thêm một loại mới có thể hợp lý khi phải thêm cả kiểu dữ liệu và thành phần xử lý của nó. **Tương ứng một-một không tự là smell.**

### 12.1. Cần kiểm tra những điều kiện gì?

- **Có hai trách nhiệm độc lập không?** Dữ liệu có bất biến và vòng đời riêng? Handler cần dependency hoặc transaction riêng?
- **Ranh giới có giá trị không?** DTO/adapter cô lập schema ngoài? Repository tách domain khỏi persistence?
- **Hợp đồng có thể kiểm chứng riêng không?** Có test cho cả dữ liệu và hành vi?
- **Có cần nhiều implementation cho một loại dữ liệu không?** Một message có thể được xử lý khác theo môi trường/phiên bản?
- **Việc thêm cặp lớp có phải là giao thức mở rộng được chấp nhận không?** Có tài liệu và tooling hỗ trợ tạo cặp?
- **Nếu gộp vào một class, có kéo I/O, SDK, quyền hoặc transaction vào domain không?**

Ví dụ, chuyển logic của `CreateOrderHandler` vào `CreateOrderCommand` chỉ để xóa cặp lớp có thể làm command biết repository, gateway thanh toán và transaction. Thiết kế đó có thể tệ hơn.

### 12.2. Visitor: chấp nhận chi phí mở rộng có chủ đích

Trong Visitor pattern, một tập node có thể song hành với các xử lý `visitX`. Khi thêm node mới, các visitor phải xem lại. Đây là một **đánh đổi**: thêm loại node khó hơn, nhưng thêm thao tác mới trên tập node ổn định có thể thuận lợi.

Nếu hệ thống thường xuyên thêm node, Visitor có thể trở thành gánh nặng. Nếu tập node gần như ổn định và nhóm thường thêm thao tác mới, Visitor có thể có lợi.

Đánh giá theo **trục thay đổi thực tế**, không theo khẩu hiệu “Visitor tốt” hoặc “Visitor luôn tạo parallel hierarchy”.

## 13. Hai trục biến thể độc lập và bùng nổ tổ hợp

Một nguy cơ liên quan nhưng khác: **hai trục độc lập bị gộp thành cây kế thừa sản phẩm**.

Ví dụ báo cáo có:

- Loại nghiệp vụ: SALES, INVENTORY.
- Định dạng: TEXT, TSV, MARKDOWN.

Nếu tạo một class cho mỗi tổ hợp:

```text
SalesTextReport
SalesTsvReport
SalesMarkdownReport
InventoryTextReport
InventoryTsvReport
InventoryMarkdownReport
```

thì số loại có thể tăng theo **số loại nghiệp vụ × số định dạng**. Đó là *combinatorial explosion* chứ không nhất thiết là cặp hierarchy một-một, nhưng có cùng nguyên nhân thường gặp: dùng inheritance để biểu diễn các trục độc lập.

### Một hướng tách trục

- `SalesReport`, `InventoryReport`: dữ liệu/domain riêng nếu chúng có cấu trúc và bất biến thực sự khác.
- `TextRenderer`, `TsvRenderer`, `MarkdownRenderer`: định dạng hiển thị có thể dùng một read model hoặc projection thích hợp.
- Một service chọn renderer hoặc cách chuyển dữ liệu sang view model.

**Không ép mọi loại báo cáo vào một DTO khổng lồ với hàng loạt field nullable.** Nếu Sales và Inventory thật sự khác nhau, có thể cần hai mô hình domain và một hợp đồng projection/renderer có phạm vi vừa đủ.

### Đồ thị hai trục

```mermaid
flowchart LR
    S["Sales data"] --> P["ReportProjection"]
    I["Inventory data"] --> P
    P --> T["TextRenderer"]
    P --> V["TsvRenderer"]
    P --> M["MarkdownRenderer"]
```

Sơ đồ chỉ là một lựa chọn khi projection có **ngữ nghĩa chung thực sự**. Nếu định dạng Sales và Inventory khác hẳn, có thể giữ các renderer riêng thay vì một hierarchy tổng quát gây khó hiểu.

## 14. Những lựa chọn refactoring khác nhau

Không có một công thức duy nhất “hãy thay bằng Strategy”.

| Chẩn đoán thực tế | Hướng cân nhắc | Cần bảo vệ |
| --- | --- | --- |
| Hai subclass chỉ mang cùng một type code | **Collapse Hierarchy / Replace Subclass with Fields** | Bất biến và hành vi subtype có thực sự khác không? |
| Hành vi hoàn toàn thuộc dữ liệu của lớp kia | **Move Method** | Không kéo policy/I/O sai chỗ |
| Biến thể là thuật toán độc lập | **Extract Policy / Strategy + Composition** | Một nơi chọn policy, hợp đồng thuật toán rõ |
| Parent và subclass chỉ để dùng lại một công thức | **Replace Inheritance with Delegation / Extract Method** | Không tạo nhiều wrapper forwarding vô nghĩa |
| Hai hierarchy cùng chủ sở hữu và luôn dùng cặp | **Hợp nhất trách nhiệm khi hợp lý** | Không nhập chung các ranh giới độc lập |
| Một hierarchy đại diện hợp đồng SDK ngoài | **Adapter / Anti-Corruption Layer** | Tương thích và hạn chế vendor leakage |
| Có framework yêu cầu subclass/visitor | **Giữ cấu trúc và cải thiện contract/tooling** | Không phá extension point |
| Các loại mới chỉ khác một enum đơn giản | **Switch/lookup rõ ràng có thể đủ** | Không xây plugin framework sớm |
| Hai chiều thay đổi độc lập | **Composition hoặc tách trục** | Không tạo class cho mọi tổ hợp |
| Cấu trúc đã ổn định, ít lỗi, ranh giới rõ | **Giữ nguyên** | Tránh refactor không tạo giá trị |

### 14.1. Không phải lúc nào cũng cần interface

Với hai định dạng nội bộ đơn giản, một method nhận `ReportFormat` và dùng `switch` có thể dễ đọc hơn hai renderer class cộng registry:

```java
String render(SalesReport report, ReportFormat format) {
    return switch (format) {
        case TEXT -> renderText(report);
        case TSV -> renderTsv(report);
    };
}
```

Nếu hai helper ngắn, chung một owner và không cần thay implementation độc lập, thiết kế này có thể **đủ tốt**.

Nếu mỗi định dạng cần thuật toán/đơn vị sở hữu/test/plugin độc lập, `ReportRenderer` và composition trở nên có giá trị hơn.

Không đánh giá một phương án chỉ bằng số lớp được giảm hoặc số dòng code.

### 14.2. Move Method có thể triệt tiêu cả một hierarchy

Nếu mỗi `XProcessor` chỉ gọi vài phép toán từ `XEntity` mà không có dependency riêng, có thể cân nhắc **đưa hành vi về entity** và không còn cần hierarchy processor.

Nhưng nếu processor có repository, mạng, authorization hay transaction, chuyển thẳng sang entity có thể tạo **Misplaced Behavior** hoặc **Inappropriate Intimacy** mới.

### 14.3. Composition cũng có thể che một sự ghép cặp cứng

Một “giải pháp” dạng:

```java
final class TextDocument {
    private final TextExporter exporter;
}

final class TsvDocument {
    private final TsvExporter exporter;
}
```

có thể vẫn buộc tạo hai class mỗi khi thêm định dạng. **Đổi `extends` thành field chưa giải quyết nguồn phụ thuộc mở rộng**. Phải xem trục biến thể, hợp đồng và owner thực tế.

## 15. Một kịch bản thay đổi để thử thiết kế

Giả sử nhóm muốn thêm định dạng **MARKDOWN**.

### Trước: đường thay đổi có thể lan rộng

1. Thêm `MarkdownSalesReport`.
2. Thêm `MarkdownSalesExporter`.
3. Sửa factory báo cáo.
4. Sửa factory exporter.
5. Sửa các nơi biết về subtype và type code.
6. Thêm test cặp đúng, cặp sai, và output.

Nếu quên bước 4, báo cáo có thể tạo thành công nhưng không được xuất.

### Sau: một loại dữ liệu và các renderer độc lập

1. Xác nhận yêu cầu MARKDOWN, escape ký tự và format contract.
2. Thêm một giá trị `MARKDOWN` vào `ReportFormat`.
3. Viết renderer xử lý cùng `SalesReport`.
4. Đăng ký renderer ở composition root.
5. Thêm test nội dung, escaping, lựa chọn format và API compatibility nếu có.

**Vẫn phải làm nhiều việc** để hỗ trợ tính năng mới, nhưng không cần thêm subtype dữ liệu khi nội dung không đổi.

### Một thử nghiệm mạnh hơn: đổi công thức tổng tiền

Nếu nghiệp vụ thay đổi cách tính tiền dòng hàng (ví dụ có loại chiết khấu trên dòng), nơi cần sửa thuộc **mô hình dữ liệu/chính sách giá**, không thuộc mọi renderer. Nếu cả TEXT và TSV chỉ gọi `report.totalVnd()` thì không phải tự tính lại trong mỗi lớp.

Ngược lại, đổi dấu tab, header hoặc escape chỉ nên tác động renderer TSV. Đó là dấu hiệu **trục thay đổi đã được tách hợp lý**.

### Khi nào thiết kế mới thất bại?

Nếu mỗi renderer vẫn chứa bản sao của toàn bộ tính tổng hoặc của validation nghiệp vụ, hệ thống chưa thực sự làm rõ owner. Nếu thêm định dạng buộc sửa mọi kiểu báo cáo vì mã định dạng đã bị cài vào domain, sự ghép cặp vẫn còn.

**Hãy thử hai kịch bản thay đổi độc lập**, không chỉ kịch bản thêm subtype.

## 16. Chẩn đoán qua bản đồ phụ thuộc và lịch sử thay đổi

Có thể lập một hồ sơ ngắn cho hai hierarchy:

| Câu hỏi | Bằng chứng trong ví dụ |
| --- | --- |
| Hai hệ là gì? | `LegacySalesReport` và `LegacyReportExporter` |
| Cặp subtype? | Text–Text, Tsv–Tsv |
| Ai chọn cặp? | `LegacyExportFactory.forReport` |
| Có kiểm tra runtime? | `instanceof` trong từng exporter |
| Hai dữ liệu subtype khác ở đâu? | Chỉ khác type, không có field/bất biến khác |
| Một thay đổi cần sửa bao nhiêu nơi? | Thêm format cần hai class + factory/caller |
| Nếu ghép sai? | Ngoại lệ ở runtime |
| Trục thay đổi thực? | Nội dung bán hàng vs định dạng đầu ra |
| Ranh giới cần giữ? | Output và hợp đồng public nếu có |
| Đề xuất | Một `SalesReport` + renderer lựa chọn bằng format |
| Phản chứng | Consumer ngoài phụ thuộc subtype cũ hoặc framework yêu cầu hierarchy |

### 16.1. Tìm nơi phụ thuộc mà không suy diễn quá sớm

Trong repository thật, có thể dùng công cụ tìm kiếm mã để tra cứu:

- `extends LegacySalesReport` và `extends LegacyReportExporter`.
- `instanceof TextSalesReport` hoặc các phép cast sang subclass.
- Factory, DI registration, plugin metadata, annotation, reflection.
- Các constructor cụ thể trong caller.
- Method public trả subtype cụ thể thay vì kiểu cha.
- Serialization discriminator dùng tên class.

Trong nhiệm vụ biên soạn bài này, những lệnh tìm kiếm ấy chỉ là **phương pháp học**, không phải công việc đã thực hiện trên repository.

### 16.2. Lịch sử commit/PR là bằng chứng bổ sung

Một chuỗi commit có thể cho thấy:

- Mỗi lần thêm loại mới đều thêm hai subclass cùng tên.
- Một bug xảy ra vì thiếu exporter cho một report subtype.
- Hai factory từng có danh sách format không đồng nhất.
- Một thay đổi nội dung báo cáo làm nhiều exporter phải sửa dù format không đổi.
- Có lý do kiến trúc tạo hai hierarchy, chẳng hạn boundary framework hoặc contract public.

**Không khẳng định “co-change = duplication” chỉ từ thống kê.** Một PR thêm tính năng thường sửa code, test và tài liệu cùng lúc; đó là hợp lý. Cần xác định phần thay đổi nào phản ánh **hai cách biểu diễn cùng một quyết định**.

## 17. Chỉ số giúp ưu tiên nhưng không tự phán quyết

| Tín hiệu/chỉ số | Giúp phát hiện | Giới hạn |
| --- | --- | --- |
| Số cặp subclass theo tên | Khả năng hai hierarchy mở rộng cùng nhau | Tên giống nhau có thể là quy ước hợp lệ |
| Số lần thêm subtype A kéo theo subtype B | Coupling khi mở rộng | Có thể là hợp đồng cặp có chủ đích |
| Số `instanceof`/cast giữa hierarchy | Ghép cặp runtime, rủi ro kiểu | Adapter theo protocol đôi khi cần |
| Số factory/registry cùng chứa một danh sách biến thể | Tri thức type code bị lặp | Wiring ở nhiều tầng có thể hợp lệ |
| Số commit sửa hai hierarchy | Co-change | Bị ảnh hưởng bởi squash và cấu trúc PR |
| Lỗi thiếu cặp hoặc ghép sai | Tác động thực tế | Mẫu lỗi phải được điều tra cụ thể |
| LOC và độ sâu inheritance | Chi phí hiểu cấu trúc | Không phản ánh một mình trách nhiệm |
| Cyclomatic/cognitive complexity ở factory | Độ phức tạp điều phối | Switch rõ có thể tốt hơn registry phức tạp |
| Số consumer gọi subtype cụ thể | Rủi ro breaking change | Không thấy consumer ngoài qua static search |
| Thời gian thêm biến thể mới | Chi phí mở rộng thực tế | Phụ thuộc test, quy trình và kỹ năng nhóm |
| Tỷ lệ thay đổi độc lập giữa hai trục | Gợi ý có nên tách trục không | Cần đủ dữ liệu và hiểu lý do business |

Không có tiêu chuẩn kiểu **“năm cặp class là phải Collapse Hierarchy”**. Dấu hiệu có thể rất mạnh khi một lỗi sản xuất đã xảy ra do ghép sai, ngay cả lúc chỉ có hai cặp.

## 18. Rủi ro khi thay đổi cấu trúc

### 18.1. Tương thích nguồn, nhị phân và dữ liệu đã lưu

Nếu `TextSalesReport` là kiểu public trong một thư viện, xóa lớp hoặc đổi constructor có thể phá caller bên ngoài.

Nếu dữ liệu cũ được serialize với discriminator là tên subtype, chuyển sang `SalesReport + ReportFormat` có thể ảnh hưởng cách đọc bản ghi lịch sử.

Cần xác định:

- Có API Java public hoặc plugin cũ không?
- Có JSON/XML/DB lưu tên subtype không?
- Có code ngoài repo instantiate class cũ không?
- Có giao thức phân biệt format bằng class name không?
- Cần adapter/deprecation/migration theo phiên bản không?

**Refactor trong module nội bộ** khác với **breaking change của API công bố**.

### 18.2. Hành vi ngoại lệ và thời điểm lỗi

Trước refactor, ghép `TextSalesReport` với `TsvSalesExporter` bị từ chối khi gọi `export()`.

Sau refactor, định dạng chưa đăng ký bị từ chối ngay ở `SalesReportExportService.export()`. Đó là cách xử lý hợp lý trong ví dụ, nhưng **đường ném exception hoặc loại lỗi** có thể khác với API cũ.

Nếu consumer dựa vào một exception cụ thể, cần bảo vệ hợp đồng hoặc có kế hoạch đổi.

### 18.3. Encoding, locale và định dạng

Một renderer TEXT hoặc TSV có thể liên quan tới:

- Encoding UTF-8, BOM hay không.
- LF/CRLF trên từng nền tảng.
- Dấu thập phân, dấu phân cách hàng nghìn, locale.
- Thứ tự cột và header.
- Escape tab, newline, ký tự điều khiển.
- Dữ liệu có thể được phần mềm bảng tính diễn giải là công thức.

Trong ví dụ, SKU được giới hạn chặt, nhưng hệ thống thực có thể chấp nhận dữ liệu người dùng. Khi ấy cần escape và bảo vệ việc tạo file theo **format contract**, không chỉ copy cách nối chuỗi.

### 18.4. Trạng thái và concurrency

Đặt `Renderer` thành singleton chỉ an toàn khi implementation không giữ **mutable state theo mỗi lần render** hoặc có cơ chế đồng bộ phù hợp.

Bản ví dụ dùng local `StringBuilder` trong mỗi lời gọi. Nếu một renderer thực tế giữ field `currentReport`, `buffer` hoặc `currentLocale` mutable giữa các request, composition không tự loại bỏ race condition.

### 18.5. Side effects khi format không còn chỉ là chuỗi

Kết xuất PDF, upload file hoặc gửi email có thể có I/O, filesystem, network và transaction. Nếu trước đây exporter vừa render vừa lưu file, việc tách thành renderer thuần + adapter ghi file phải giữ:

- Thời điểm và số lần ghi.
- Đường dẫn/đích lưu hợp lệ, quyền truy cập.
- Tên file, idempotency và xử lý khi lỗi.
- Audit/metric và cách retry.
- Quyền kiểm soát định dạng và dữ liệu nhạy cảm.

**Không mặc định Move Method và composition giữ nguyên side effect**; cần test tích hợp theo phạm vi thực.

### 18.6. Lạm dụng generalization sau khi bỏ hierarchy

Một registry có 30 generic type parameter, reflection và tự quét plugin có thể phức tạp hơn hai `if` rõ ràng. Hãy giữ thiết kế **phù hợp số biến thể thực** và yêu cầu mở rộng đã xác nhận.

## 19. Quy trình refactoring an toàn từng bước

Một quy trình có thể áp dụng:

1. **Khoanh hai hệ phân cấp cụ thể.** Ghi class cha, subclass và nơi tạo/caller.
2. **Lập ma trận cặp.** Xác định quan hệ một-một, một-nhiều hay nhiều-nhiều; có ép kiểu/điều kiện runtime không?
3. **Xác nhận ranh giới trách nhiệm.** Dữ liệu, policy, trình bày, tích hợp hay domain có lý do thay đổi riêng?
4. **Đọc hợp đồng public/framework.** Tìm subtype được deserialize, reflection, plugin hoặc consumer ngoài sử dụng.
5. **Ghi nhận hành vi cũ.** Test output, input sai, exception, thứ tự, overflow, I/O và các trường hợp đã có.
6. **Thử một kịch bản mở rộng.** Thêm loại mới về mặt thiết kế, xem phải sửa những nơi nào.
7. **Chọn thay đổi nhỏ nhất có ích.** Có thể là bỏ subtype dữ liệu giả, trích policy, chuyển method hoặc giữ hierarchy.
8. **Chuyển từng caller.** Nếu có API cũ, dùng adapter hoặc migration plan đã được chấp thuận.
9. **Đọc lại test và cấu trúc.** Có mất ngoại lệ, thay đổi format, tạo Middle Man hoặc Data Clumps mới không?
10. **Kiểm tra hành vi runtime nếu liên quan.** Serialization, DI, plugin, I/O, transaction và performance.
11. **Đánh giá điểm dừng.** Thêm biến thể không bắt tạo lớp cặp vô nghĩa; owner rõ; hành vi và hợp đồng được bảo vệ.
12. **Chốt phạm vi.** Không tiếp tục xây framework chung nếu chưa có nhu cầu chứng minh.

### Sơ đồ ra quyết định

```mermaid
flowchart TD
    A["Thấy hai hierarchy có cặp subclass tương ứng"] --> B{"Thêm loại ở A có buộc thêm loại ở B?"}
    B -->|"Không"| C["Có thể chỉ là tên tương tự; điều tra thêm"]
    B -->|"Có"| D{"Hai hierarchy có trách nhiệm và ranh giới độc lập thật?"}
    D -->|"Có"| E["Giữ nếu hợp đồng có giá trị; cải thiện tooling/contract"]
    D -->|"Chưa rõ"| F["Xem owner, caller, test, lịch sử và is-a"]
    F --> D
    D -->|"Không"| G{"Một trục biến thể đang bị biểu diễn hai lần?"}
    G -->|"Có"| H["Thử collapse một hierarchy, composition/policy"]
    G -->|"Không"| I["Thử Move Method hoặc tách hai chiều độc lập"]
    H --> J["Test output, lỗi, API, dữ liệu cũ và runtime"]
    I --> J
    E --> J
    J --> K{"Coupling giảm, hành vi đúng, chi phí hợp lý?"}
    K -->|"Có"| L["Dừng và ghi rủi ro còn lại"]
    K -->|"Không"| M["Xem lại cấu trúc hoặc giữ thiết kế cũ"]
```

Điểm đáng nhớ: **giữ nguyên** cũng là một kết luận hợp lệ nếu hai hierarchy bảo vệ hợp đồng khác nhau và chi phí mở rộng đã được chấp nhận có chủ đích.

## 20. Liên hệ với các code smell khác

| Code smell | Quan hệ với Parallel Inheritance Hierarchies |
| --- | --- |
| **Duplicate Code** | Hai hierarchy hoặc factory cùng biểu diễn một type code/quy tắc chọn biến thể |
| **Shotgun Surgery** | Một lần thêm/sửa biến thể kéo theo sửa nhiều chỗ không thuộc trách nhiệm độc lập |
| **Feature Envy** | Exporter đọc sâu dữ liệu của report subtype và phụ thuộc internals của nó |
| **Misplaced Behavior** | Phép tính nội tại của report nằm ở exporter hoặc ngược lại |
| **Inappropriate Intimacy** | Exporter biết subclass, field hoặc lifecycle riêng của kiểu dữ liệu tương ứng |
| **Middle Man** | Một hierarchy chỉ chuyển tiếp sang hierarchy kia, không có hợp đồng riêng |
| **Large Class** | Factory/registry tổng hợp mọi biến thể và mọi loại báo cáo, phình to |
| **Long Method** | Một method chọn cặp và xử lý nhiều định dạng trong hàng trăm nhánh |
| **Long Parameter List / Data Clumps** | Nhiều dữ liệu dùng chung nhưng truyền rời rạc khi thay inheritance |
| **Primitive Obsession** | Dùng `String type` ở hai factory thay vì kiểu định dạng có ngữ nghĩa |
| **Mutable Data / Global Data** | Cặp lớp dùng chung state hoặc registry mutable làm khó thay implementation |
| **Premature Generalization** | Đổi hai hierarchy thành một plugin framework đồ sộ không có nhu cầu thật |
| **Lazy Class** | Các subclass rỗng chỉ mang một nhãn format, tạo chi phí mà ít giá trị |
| **Repeated Conditionals** | Cùng danh sách format được xử lý trong nhiều factory, controller và renderer |

Các dấu hiệu có thể xuất hiện cùng nhau, nhưng cần phân biệt **nguyên nhân** và chọn phạm vi sửa. Xóa một hierarchy mà nhân bản công thức nghiệp vụ trong mọi renderer có thể chỉ **chuyển dạng code smell**.

## 21. Những ngộ nhận thường gặp

1. **“Hai hierarchy có tên lớp giống nhau chắc chắn là smell.”** Có thể là hai boundary cần tách.
2. **“Thêm hai lớp khi có tính năng mới nghĩa là thiết kế sai.”** Một command và handler hoặc DTO và adapter có thể hợp lý.
3. **“Mọi subclass đều phải bị xóa.”** Subtyping với hợp đồng rõ và LSP vẫn có giá trị.
4. **“Đổi `extends` thành một field là đã dùng composition đúng.”** Nếu vẫn phải tạo hai class đi cặp và sửa cả hai factory, coupling có thể còn nguyên.
5. **“Đưa mọi hành vi của exporter vào report là giải pháp.”** Có thể làm domain phụ thuộc format, SDK, I/O hoặc UI.
6. **“Một enum và một switch luôn tốt hơn Strategy.”** Với thuật toán phức tạp độc lập, Strategy có thể rõ hơn.
7. **“Strategy luôn tốt hơn switch.”** Với vài nhánh ổn định, interface/registry có thể thừa.
8. **“Co-change luôn là Shotgun Surgery.”** Một yêu cầu thật có thể cần sửa nhiều thành phần hợp lệ.
9. **“Không có bug thì không cần chẩn đoán.”** Smell có thể là rủi ro bảo trì chưa phát tác, nhưng cũng có thể chưa đáng ưu tiên sửa.
10. **“Giảm LOC là mục tiêu chính.”** Owner rõ và chi phí thay đổi mới quan trọng.
11. **“Một renderer có thể nhận mọi loại dữ liệu qua `Object` rồi ép kiểu.”** Chỉ chuyển vấn đề ghép cặp sang runtime.
12. **“Tạo một DTO chung với nhiều field null là đã gộp được hai hierarchy.”** Có thể mất bất biến và ngữ nghĩa.
13. **“Registry tự tìm mọi implementation bằng reflection là luôn linh hoạt.”** Có thể tăng khó khăn debug, wiring và bảo mật.
14. **“`List.copyOf` bảo đảm deep immutability cho mọi phần tử.”** Chỉ sao chép cấu trúc danh sách, không deep-copy object mutable.
15. **“Unit test output xanh là xóa API cũ được.”** Cần kiểm tra consumer ngoài, plugin, serializer và tương thích.
16. **“Đổi biểu mẫu và đổi công thức tiền cùng lúc chỉ là refactoring.”** Đó là hai loại thay đổi cần tách.
17. **“Một format mới không bao giờ cần sửa phần dữ liệu.”** Đôi khi format yêu cầu thêm dữ liệu nghiệp vụ hợp lệ; nhưng phải chứng minh nhu cầu, không tạo subtype rỗng.
18. **“Thêm một loại format chỉ nên sửa một file.”** Enum/wiring/test/docs có thể phải đổi hợp lý; mục tiêu là bỏ phụ thuộc cặp class không cần thiết.
19. **“Visitor luôn là Parallel Inheritance Hierarchies xấu.”** Visitor có tradeoff được chọn theo trục mở rộng thật.
20. **“DTO và domain entity nên gộp nếu có cặp tương ứng.”** Có thể phá ranh giới API và domain.
21. **“Mỗi giá trị kiểu phải có một subclass.”** Nhiều sự khác biệt là dữ liệu, policy hoặc enum, không phải quan hệ is-a.
22. **“Có test ghép cặp thì cấu trúc đã ổn.”** Test giảm rủi ro nhưng không xóa chi phí đồng bộ hai hệ.
23. **“Một loại mới không cần test giá trị sai.”** Unsupported format và lỗi wiring phải được báo tường minh.
24. **“Đếm số class đủ để đưa ra quyết định refactoring.”** Cần bằng chứng về trách nhiệm, phụ thuộc và lịch sử.
25. **“Một class nhỏ chỉ chứa subtype tag là luôn có giá trị.”** Nếu chỉ biểu diễn format đã tồn tại, có thể là Lazy Class hoặc Speculative Generality.

## 22. Bài tập vận dụng

### Tình huống A — Hai hệ phân cấp báo cáo

Một codebase có:

```text
BaseReport
  ├── TextReport
  ├── TsvReport
  └── MarkdownReport

BaseExporter
  ├── TextExporter
  ├── TsvExporter
  └── MarkdownExporter
```

Mỗi exporter chỉ chấp nhận report subtype tương ứng.

**Câu hỏi:**

1. Dữ liệu report khác nhau về bất biến hay chỉ khác định dạng đầu ra?
2. Có bao nhiêu điểm ghép cặp phải cập nhật khi thêm JSON?
3. Mỗi exporter có phải ép kiểu hay kiểm tra `instanceof` không?
4. Nếu dùng chung `ReportData` và các renderer, điều gì phải kiểm chứng trước/sau?
5. Có public API hoặc dữ liệu serialize đang phụ thuộc các subtype không?

**Gợi ý:** thử tạo một report được xuất sang hai định dạng khác nhau mà không đổi nội dung.

### Tình huống B — Command và Handler

```java
record CreateInvoiceCommand(String orderId) {}
final class CreateInvoiceHandler {
    // Phối hợp repository, transaction và policy.
}
```

Khi thêm chức năng hoàn tiền, nhóm tạo `RefundCommand` và `RefundHandler`.

**Câu hỏi:**

1. Đây có phải hai hierarchy theo nghĩa kỹ thuật không, hay chỉ là quy ước cặp tên?
2. Dữ liệu command và trách nhiệm handler có độc lập không?
3. Nếu đưa handler vào command, những dependency và side effect nào bị kéo vào dữ liệu?
4. Có nên giữ cặp và làm rõ contract/DI thay vì gom?
5. Chỉ số nào có thể giúp đánh giá chi phí mở rộng thực?

### Tình huống C — AST và Visitor

Một bộ phân tích ngôn ngữ có `Expression` với các subtype `Add`, `Multiply`, `Literal` và nhiều visitor như `EvaluationVisitor`, `PrettyPrintVisitor`.

**Câu hỏi:**

1. Khi thêm một node `Divide`, cần sửa gì?
2. Nếu thường xuyên thêm visitor hơn thêm node, Visitor có thể đem lại lợi ích gì?
3. Nếu tập node thay đổi hàng tuần, chi phí duy trì visitor có lớn không?
4. Có cần sealed hierarchy, pattern matching hoặc một cách biểu diễn khác không?
5. Những contract test nào bảo vệ phép tính và cách hiển thị?

### Tình huống D — Adapter giữa API và Domain

Một nhóm có `UserCreatedEvent` và `UserCreatedEventMapper`; thêm sự kiện mới thường cần mapper mới để bảo vệ domain khỏi schema đối tác.

**Câu hỏi:**

1. Hai lớp có lý do thay đổi độc lập không?
2. Mapper có bảo vệ ranh giới schema và validation hay chỉ chuyển tiếp field?
3. Nếu gộp, domain có phụ thuộc SDK/schema ngoài không?
4. Có thể giảm phần boilerplate bằng tooling mà vẫn giữ boundary không?
5. Khi nào cặp này trở thành Middle Man hoặc Premature Generalization?

### Tình huống E — Hai trục đang tạo sản phẩm tổ hợp

Một ứng dụng có hai loại báo cáo SALES/INVENTORY và ba định dạng TEXT/TSV/MARKDOWN, tạo sáu subclass như `SalesTextReport` và `InventoryTsvReport`.

**Câu hỏi:**

1. Có bao nhiêu class nếu thêm loại báo cáo RETURNS và định dạng HTML?
2. Hai trục nào đang bị trộn?
3. Có thể tách domain data khỏi renderer bằng composition không?
4. Nếu Sales và Inventory có cấu trúc rất khác, cần projection hay interface nào có nghĩa thật?
5. Khi nào chọn switch đơn giản thay vì nhiều renderer class?

### Tình huống F — Refactor làm đổi dữ liệu xuất

Trước khi dời code, TSV xuất `sku`, `qty`, `unitPriceVnd` và `lineTotalVnd` với LF. Sau refactor, renderer mới dùng CRLF và định dạng số theo locale.

**Câu hỏi:**

1. Đây có phải refactoring thuần túy về cấu trúc không?
2. Consumer của file TSV có thể bị ảnh hưởng ra sao?
3. Những characterization test nào phải giữ định dạng cũ?
4. Nếu muốn đổi format, cần versioning hoặc hợp đồng như thế nào?
5. Tại sao test chỉ tổng tiền không đủ?

### Bài tập tổng hợp — Hồ sơ đánh giá Parallel Inheritance Hierarchies

Chọn hai hệ phân cấp nghi vấn trong một dự án giả định và hoàn thành:

| Mục điều tra | Nội dung cần ghi |
| --- | --- |
| Hệ A và hệ B | Tên lớp cha, danh sách subtype |
| Cặp tương ứng | Một-một, một-nhiều hay nhiều-nhiều? |
| Nơi tạo và ghép | Factory, registry, DI, switch, cast, reflection |
| Trách nhiệm | Dữ liệu, policy, presentation, transport, persistence |
| Bằng chứng mở rộng cùng nhau | Commit/PR, test, bug, quy tắc thêm loại |
| Phản chứng | API, plugin, Visitor, Command–Handler, DTO–Adapter |
| Rủi ro hiện tại | Type mismatch, duplicate rules, Shotgun Surgery, coupling |
| Hợp đồng cần giữ | Public API, encoding, lỗi, kết quả, I/O, data migration |
| Thử kịch bản thay đổi | Thêm subtype, sửa quy tắc nội tại, đổi output |
| Đề xuất | Giữ / Move Method / Collapse / Strategy–Composition |
| Test | Characterization, contract, biên, wiring, integration |
| Chỉ số | Co-change, số cast, số factory, bug, thời gian mở rộng |
| Điểm dừng | Owner rõ, không cần cặp thừa, hành vi đúng |

Hãy kết luận **PARALLEL HIERARCHY ĐÁNG REFACTOR / CẶP CÓ CHỦ ĐÍCH NÊN GIỮ / CẦN TÁCH HAI TRỤC / CHƯA ĐỦ BẰNG CHỨNG** và nêu một thay đổi tương lai cụ thể sẽ giúp kiểm chứng quyết định.

## Ghi nhớ

**Parallel Inheritance Hierarchies đáng nghi khi mỗi subtype mới ở một cây kế thừa lại bắt buộc có subtype tương ứng ở cây khác, dù cả hai chỉ đang biểu diễn cùng một chiều biến thể.** Hãy tìm **cặp lớp, factory song song, cast/instanceof và bằng chứng mở rộng cùng nhau**; sau đó đối chiếu trách nhiệm, caller, test và lịch sử để xác nhận đây là coupling không cần thiết hay một ranh giới có giá trị. Trong nhiều trường hợp, **một mô hình dữ liệu + policy/renderer được kết hợp** hoặc **Move Method/Collapse Hierarchy** sẽ rõ hơn, nhưng không nên xóa các cặp Command–Handler, DTO–Adapter hay Visitor chỉ vì chúng đi cùng nhau. Mục tiêu là **mỗi quyết định có owner rõ, mở rộng ít rủi ro và hành vi được bảo vệ**, không phải giảm số lớp theo công thức máy móc.
