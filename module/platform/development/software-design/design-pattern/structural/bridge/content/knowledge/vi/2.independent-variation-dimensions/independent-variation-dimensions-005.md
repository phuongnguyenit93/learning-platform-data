# Ước lượng số lớp và mã phối hợp khi chuyển sang hai hệ phân cấp riêng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định hai chiều biến thể trong một thiết kế và đếm số biến thể của từng chiều.
- Ước lượng số lớp khi biểu diễn mọi tổ hợp bằng kế thừa và khi tách thành hai hệ phân cấp theo Bridge.
- Phân biệt số lớp cần viết với số tổ hợp cần cấu hình và kiểm thử.
- Ước lượng phần mã phối hợp cần thiết để ghép abstraction với implementation.
- Nhận biết trường hợp Bridge giúp giảm chi phí thay đổi và trường hợp chi phí của mẫu lớn hơn lợi ích.

## Bắt đầu bằng cách đếm hai chiều biến thể

Bridge hữu ích khi một phần của hệ thống có hai chiều thay đổi tương đối độc lập. Ví dụ, một hệ thống báo cáo có thể thay đổi theo loại báo cáo và định dạng xuất:

- Chiều loại báo cáo: báo cáo doanh thu, báo cáo tồn kho, báo cáo kiểm toán.
- Chiều định dạng: PDF, CSV, HTML, Markdown.

Gọi:

- `M` là số biến thể cụ thể ở chiều abstraction, chẳng hạn số loại báo cáo.
- `N` là số biến thể cụ thể ở chiều implementation, chẳng hạn số bộ xuất.
- `K` là số cặp kết hợp thực sự được nghiệp vụ cho phép.

Nếu mọi loại báo cáo đều có thể dùng với mọi định dạng, số cặp kết hợp là:

\[
K = M \times N
\]

Nếu có ràng buộc, chẳng hạn báo cáo kiểm toán chỉ được xuất PDF hoặc CSV, thì `K` nhỏ hơn `M × N`. Việc xác định `K` rất quan trọng: số lớp và mã phối hợp cần thiết phụ thuộc vào những tổ hợp hệ thống thực sự phải hỗ trợ, không chỉ vào số biến thể được liệt kê.

## Ước lượng khi dùng một hệ kế thừa kết hợp

Một cách thiết kế trực tiếp là tạo một lớp cho mỗi cặp loại báo cáo và định dạng. Với `M` loại báo cáo và `N` định dạng, nếu tất cả các cặp đều hợp lệ, số lớp kết hợp cần tạo là:

\[
C_{\text{ke-thua}} = M \times N
\]

Với ví dụ có 3 loại báo cáo và 4 định dạng, ta cần 12 lớp:

| Loại báo cáo | PDF | CSV | HTML | Markdown |
|---|---|---|---|---|
| Doanh thu | SalesPdfReport | SalesCsvReport | SalesHtmlReport | SalesMarkdownReport |
| Tồn kho | InventoryPdfReport | InventoryCsvReport | InventoryHtmlReport | InventoryMarkdownReport |
| Kiểm toán | AuditPdfReport | AuditCsvReport | AuditHtmlReport | AuditMarkdownReport |

Mỗi lớp phải thể hiện cả nội dung nghiệp vụ của báo cáo lẫn cách xuất dữ liệu. Các lớp cùng một hàng có thể lặp lại phần xây dựng nội dung báo cáo; các lớp cùng một cột có thể lặp lại phần định dạng hoặc ghi dữ liệu. Khi thêm loại báo cáo mới, ta phải xem xét tạo lớp cho từng định dạng được hỗ trợ. Khi thêm định dạng mới, ta phải xem xét tạo lớp cho từng loại báo cáo.

Nếu chỉ có một số cặp được hỗ trợ, số lớp kết hợp có thể giảm xuống còn `K`. Tuy vậy, các lớp vẫn gắn hai chiều vào cùng một đơn vị mã. Mỗi thay đổi ở một chiều có nguy cơ buộc ta sửa hoặc tạo nhiều lớp thuộc chiều kia.

## Ước lượng khi tách thành hai hệ phân cấp bằng Bridge

Bridge tổ chức các biến thể thành hai hệ riêng:

- Hệ abstraction chứa `M` biến thể nghiệp vụ, chẳng hạn `SalesReport`, `InventoryReport` và `AuditReport`.
- Hệ implementation chứa `N` biến thể thực hiện, chẳng hạn `PdfExporter`, `CsvExporter`, `HtmlExporter` và `MarkdownExporter`.

Hai hệ được nối qua hai hợp đồng chung: một abstraction cơ sở và một interface implementor. Vì vậy, nếu đếm cả hai hợp đồng, số khai báo kiểu cơ bản có thể ước lượng là:

\[
C_{\text{Bridge}} = M + N + 2
\]

Trong đó `M` và `N` là các lớp biến thể cụ thể; số 2 là hai kiểu dùng chung cho vai trò Abstraction và Implementor. Nếu chỉ so sánh số lớp biến thể cụ thể, phép tính tương ứng là `M + N`. Tùy ngôn ngữ và cách cài đặt, Implementor thường là interface hoặc abstract class, còn Abstraction thường là abstract class.

Với 3 loại báo cáo và 4 định dạng, Bridge cần 3 lớp báo cáo, 4 lớp xuất, một lớp Abstraction cơ sở và một interface Implementor: tổng cộng 9 khai báo kiểu. Các tổ hợp được tạo bằng cách ghép đối tượng, không phải bằng cách viết thêm lớp cho từng cặp.

| Quy mô | Kế thừa kết hợp | Bridge, gồm hai hợp đồng | Số lớp biến thể trong Bridge |
|---|---:|---:|---:|
| 3 loại × 4 định dạng | 12 | 9 | 7 |
| 5 loại × 6 định dạng | 30 | 13 | 11 |
| 8 loại × 10 định dạng | 80 | 20 | 18 |

Đây là ước lượng số khai báo kiểu thuộc cấu trúc Bridge, không phải cam kết về tổng số dòng mã. Lớp `BridgeEstimateDemo` trong ví dụ là điểm vào minh họa và không được tính vào cấu trúc mẫu. Bridge cần thêm hợp đồng, constructor, kiểm tra đầu vào và nơi ghép các đối tượng. Với số biến thể nhỏ, phần cấu trúc bổ sung có thể khiến tổng số kiểu không giảm. Giá trị lớn hơn xuất hiện khi hai chiều tiếp tục được mở rộng độc lập trong suốt vòng đời hệ thống.

## Mã phối hợp vẫn cần được tính

Tách hai hệ phân cấp không tự động quyết định mỗi loại báo cáo phải dùng định dạng nào. Ứng dụng vẫn cần tạo đúng cặp đối tượng. Phần mã này thường nằm trong composition root, factory, cấu hình dependency injection hoặc lớp điều phối.

Ví dụ, các lựa chọn dưới đây chỉ cần ghép một lớp báo cáo với một bộ xuất:

```java
Report salesAsPdf = new SalesReport(new PdfExporter());
Report salesAsCsv = new SalesReport(new CsvExporter());
Report auditAsHtml = new AuditReport(new HtmlExporter());
```

Ba dòng trên biểu diễn ba cấu hình khác nhau. Không cần tạo các lớp `SalesPdfReport`, `SalesCsvReport` hoặc `AuditHtmlReport`. Nếu ứng dụng cho phép người dùng chọn định dạng, factory có thể nhận lựa chọn và trả về đối tượng phù hợp. Factory vẫn phải chứa quy tắc ghép cặp, nhưng quy tắc đó được tập trung tại một nơi thay vì phân tán trong nhiều lớp con.

Có thể mô hình hóa phần ước lượng như sau:

\[
\text{Chi phí Bridge} \approx (M + N + 2)\text{ khai báo kiểu} + K\text{ cấu hình ghép cặp}
\]

Đây là mô hình đếm để lập kế hoạch, không phải công thức đo chính xác công sức. Một cấu hình có thể chỉ là một dòng trong bảng hoặc một mục trong file cấu hình; cấu hình khác có thể cần logic kiểm tra phức tạp. Cần xem xét độ phức tạp thực tế của từng cặp.

## Ví dụ Java: tách loại báo cáo khỏi định dạng xuất

Hợp đồng `ReportExporter` mô tả thao tác xuất chung. `Report` giữ một tham chiếu đến hợp đồng này và ủy quyền công việc xuất sau khi lớp con cung cấp tiêu đề và nội dung.

```java
import java.util.Objects;

interface ReportExporter {
    void export(String title, String content);
}

abstract class Report {
    private final ReportExporter exporter;

    protected Report(ReportExporter exporter) {
        this.exporter = Objects.requireNonNull(exporter);
    }

    protected abstract String title();
    protected abstract String content();

    public final void export() {
        exporter.export(title(), content());
    }
}

final class SalesReport extends Report {
    SalesReport(ReportExporter exporter) {
        super(exporter);
    }

    @Override
    protected String title() {
        return "Báo cáo doanh thu";
    }

    @Override
    protected String content() {
        return "Doanh thu kỳ này: 125000";
    }
}

final class InventoryReport extends Report {
    InventoryReport(ReportExporter exporter) {
        super(exporter);
    }

    @Override
    protected String title() {
        return "Báo cáo tồn kho";
    }

    @Override
    protected String content() {
        return "Số mặt hàng còn tồn: 420";
    }
}

final class AuditReport extends Report {
    AuditReport(ReportExporter exporter) {
        super(exporter);
    }

    @Override
    protected String title() {
        return "Báo cáo kiểm toán";
    }

    @Override
    protected String content() {
        return "Kết quả đối soát: đạt";
    }
}

final class PdfExporter implements ReportExporter {
    @Override
    public void export(String title, String content) {
        System.out.println("PDF | " + title + " | " + content);
    }
}

final class CsvExporter implements ReportExporter {
    @Override
    public void export(String title, String content) {
        System.out.println("CSV | " + title + "," + content);
    }
}

final class HtmlExporter implements ReportExporter {
    @Override
    public void export(String title, String content) {
        System.out.println("<h1>" + title + "</h1><p>" + content + "</p>");
    }
}

final class MarkdownExporter implements ReportExporter {
    @Override
    public void export(String title, String content) {
        System.out.println("# " + title + "\n\n" + content);
    }
}

public class BridgeEstimateDemo {
    public static void main(String[] args) {
        Report first = new SalesReport(new PdfExporter());
        Report second = new SalesReport(new CsvExporter());
        Report third = new AuditReport(new HtmlExporter());

        first.export();
        second.export();
        third.export();
    }
}
```

Trong ví dụ:

- `Report` là Abstraction, giữ `ReportExporter` bằng composition.
- `SalesReport`, `InventoryReport` và `AuditReport` là ba Refined Abstraction.
- `ReportExporter` là Implementor.
- Bốn lớp exporter là Concrete Implementor.
- `main` là nơi phối hợp các biến thể. Nó quyết định cặp nào được tạo và có thể được thay bằng factory hoặc dependency injection khi ứng dụng lớn hơn.

Để thêm một định dạng mới, chẳng hạn JSON, ta tạo một `JsonExporter` cài đặt `ReportExporter`. Các lớp báo cáo hiện có không phải thay đổi nếu hợp đồng đã đủ cho định dạng mới. Để thêm một loại báo cáo mới, ta tạo một lớp con của `Report` và có thể ghép nó với các exporter tương thích.

## Lập bảng phối hợp trước khi refactor

Không nên mặc định mọi cặp đều hợp lệ. Hãy lập ma trận tương thích trước khi quyết định số cấu hình và cách tổ chức factory.

Ví dụ, giả sử báo cáo doanh thu và tồn kho hỗ trợ cả bốn định dạng, còn báo cáo kiểm toán chỉ hỗ trợ PDF và CSV:

| Loại báo cáo | PDF | CSV | HTML | Markdown |
|---|---|---|---|---|
| Doanh thu | Có | Có | Có | Có |
| Tồn kho | Có | Có | Có | Có |
| Kiểm toán | Có | Có | Không | Không |

Khi đó `M = 3`, `N = 4`, nhưng `K = 10`, không phải 12. Với cách kế thừa kết hợp, ta có thể cần 10 lớp cặp. Với Bridge, vẫn có 3 lớp báo cáo và 4 lớp exporter; factory hoặc cấu hình chỉ cho phép 10 cặp đã được duyệt. Không cần tạo hai lớp kết hợp cho các cặp bị cấm.

Ma trận này cũng giúp phát hiện hợp đồng Implementor có phù hợp hay không. Nếu một loại báo cáo đòi hỏi thao tác mà các exporter khác không thể thực hiện, cần xem lại ranh giới abstraction, chia nhỏ hợp đồng hoặc mô hình hóa rõ giới hạn tương thích. Không nên ép mọi lớp vào một interface quá rộng rồi kiểm tra loại cụ thể bằng nhiều nhánh `if`.

## Ước lượng chi phí kiểm thử và thay đổi

Bridge giảm số lớp kết hợp, nhưng không làm biến mất mọi tổ hợp ở mức hành vi. Nếu cả `M × N` cặp đều được hỗ trợ và mỗi cặp có thể tạo ra lỗi riêng, ta vẫn cần kiểm thử các cặp đó ở mức tích hợp. Nếu chỉ có `K` cặp hợp lệ, phạm vi kiểm thử tích hợp nên bám theo `K`.

Một kế hoạch kiểm thử hợp lý thường có ba lớp:

1. **Kiểm thử từng biến thể abstraction.** Xác minh nội dung và quy tắc nghiệp vụ của từng loại báo cáo.
2. **Kiểm thử từng implementor.** Xác minh mỗi exporter xử lý đúng dữ liệu đầu vào, mã hóa và định dạng đầu ra.
3. **Kiểm thử các cặp tương thích.** Xác minh việc ghép một báo cáo với một exporter cho kết quả đúng, đồng thời kiểm tra những cặp không được phép bị từ chối ở nơi điều phối.

Khi thêm một exporter mới, cần kiểm thử exporter đó và các cặp báo cáo được phép dùng nó. Khi thêm một loại báo cáo mới, cần kiểm thử lớp báo cáo và các exporter tương thích. Phạm vi kiểm thử phụ thuộc ma trận tương thích, không phụ thuộc riêng số lớp đã giảm được.

Khi ước lượng công sức refactor, hãy tính thêm các câu hỏi sau:

- Ai chịu trách nhiệm tạo và quản lý vòng đời của đối tượng implementor?
- Các cặp nào được phép, và quy tắc đó nằm ở factory, cấu hình hay tầng nghiệp vụ?
- Có cần thay implementation trong lúc chạy không? Nếu có, trạng thái hiện tại được giữ hoặc chuyển giao như thế nào?
- Hợp đồng implementor có đủ ổn định và đủ nhỏ để các biến thể cùng cài đặt không?
- Những lớp cũ nào đang chứa cả nghiệp vụ lẫn mã định dạng và cần được tách ra?

Nếu thay implementation chỉ diễn ra lúc khởi tạo, truyền dependency qua constructor thường đơn giản và dễ kiểm thử. Nếu thay đổi lúc chạy, cần xác định rõ tính nhất quán của trạng thái và hành vi khi chuyển đổi; chỉ thay tham chiếu không đảm bảo trạng thái của đối tượng cũ được chuyển sang đối tượng mới.

## Quy trình ước lượng trước khi chọn Bridge

Có thể dùng trình tự sau để đưa ra quyết định có căn cứ:

1. Liệt kê hai chiều thay đổi và đếm số biến thể cụ thể `M`, `N`.
2. Lập ma trận tương thích và đếm số cặp hợp lệ `K`.
3. Ước lượng số lớp kết hợp hiện tại hoặc dự kiến: `K`, tối đa là `M × N`.
4. Ước lượng số kiểu của Bridge: `M + N + 2`, sau đó tính riêng số cấu hình ghép cặp và factory cần có.
5. So sánh phần mã lặp lại, số điểm cần sửa khi thêm một biến thể và phạm vi kiểm thử tích hợp.
6. Chỉ refactor khi lợi ích của việc tách hai chiều đủ lớn so với chi phí thêm hợp đồng và mã phối hợp.

Không nên chọn Bridge chỉ vì phép tính cho thấy ít lớp hơn. Nếu một chiều chỉ có một biến thể và ít khả năng thay đổi, hoặc nếu cả hai chiều luôn phát triển cùng nhau, một thiết kế đơn giản hơn có thể dễ hiểu và dễ bảo trì hơn. Bridge phù hợp nhất khi hai chiều thực sự có lý do tồn tại độc lập và dự kiến được mở rộng riêng.

## Ghi nhớ

Với `M` biến thể abstraction và `N` biến thể implementation, cách kế thừa kết hợp có thể cần đến `M × N` lớp nếu mọi cặp đều được hỗ trợ. Bridge tách chúng thành khoảng `M + N` lớp biến thể cùng hai hợp đồng chung; mã phối hợp vẫn phải biểu diễn `K` cặp được phép. Mẫu này giảm sự nhân đôi lớp và cô lập thay đổi, nhưng không xóa bỏ nhu cầu cấu hình, kiểm thử hay quản lý tương thích giữa các cặp đối tượng.
