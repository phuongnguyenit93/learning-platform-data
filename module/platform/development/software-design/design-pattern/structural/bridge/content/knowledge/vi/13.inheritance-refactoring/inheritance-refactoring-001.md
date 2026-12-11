# Nhận diện cây kế thừa đang mã hóa đồng thời hai chiều biến thể

Một cây kế thừa có thể bắt đầu đơn giản nhưng dần trở nên khó mở rộng khi mỗi lớp con đại diện cho **một tổ hợp của hai lựa chọn độc lập**. Ví dụ, hệ thống báo cáo có nhiều loại báo cáo như tổng hợp và kiểm toán, đồng thời có nhiều định dạng như HTML và Markdown. Nếu mỗi tổ hợp được mã hóa thành một lớp con riêng, cây kế thừa đang gộp hai chiều biến thể vào cùng một hệ phân cấp.

Đây là dấu hiệu để xem xét mẫu thiết kế **Bridge**. Bridge tách phần chức năng cấp cao khỏi phần triển khai thành hai hệ kiểu riêng, rồi kết nối chúng bằng composition. Trước khi refactor, cần nhận diện đúng hai chiều, các lớp đang đại diện cho tổ hợp và những chỗ mã nguồn bị lặp hoặc phụ thuộc chéo.

## 1. Nhìn tên lớp để tìm các tổ hợp

Hãy bắt đầu từ các lớp lá trong cây kế thừa. Tên lớp thường chứa hai phần có ý nghĩa khác nhau:

- Một phần mô tả **chức năng hoặc khái niệm nghiệp vụ**: Summary, Audit, Invoice, Notification.
- Một phần mô tả **công nghệ hoặc cách thực hiện**: Html, Markdown, Pdf, Email, Sms.

Ví dụ, các lớp sau có thể là dấu hiệu của hai chiều biến thể:

| Lớp | Chiều chức năng | Chiều triển khai |
|---|---|---|
| SummaryHtmlReport | Báo cáo tổng hợp | HTML |
| SummaryMarkdownReport | Báo cáo tổng hợp | Markdown |
| AuditHtmlReport | Báo cáo kiểm toán | HTML |
| AuditMarkdownReport | Báo cáo kiểm toán | Markdown |

Tên lớp kết hợp hai khái niệm không tự động chứng minh thiết kế có vấn đề. Điều cần xác minh là hai phần đó có thể thay đổi tương đối độc lập hay không. Nếu thêm loại báo cáo mới đồng nghĩa phải viết lại quy tắc nghiệp vụ của từng renderer, hoặc thêm renderer mới buộc phải tạo lớp báo cáo cho mọi loại hiện có, cây lớp có thể đang mã hóa hai chiều.

## 2. Nhận diện qua ma trận tổ hợp

Viết các biến thể thành hai danh sách riêng rồi đặt chúng vào ma trận. Với ví dụ báo cáo:

| Loại báo cáo | HTML | Markdown |
|---|---|---|
| Tổng hợp | SummaryHtmlReport | SummaryMarkdownReport |
| Kiểm toán | AuditHtmlReport | AuditMarkdownReport |

Mỗi ô là một lớp kết hợp. Nếu có 3 loại báo cáo và 4 định dạng, cách thiết kế này có thể cần tới:

\[
3 \times 4 = 12 \text{ lớp kết hợp}
\]

Khi thêm một loại báo cáo, ta phải xem xét thêm một lớp cho mỗi định dạng. Khi thêm một định dạng, ta phải xem xét thêm một lớp cho mỗi loại báo cáo. Số lớp tăng theo tích của số biến thể trong hai chiều.

Ma trận cũng giúp nhận ra các tổ hợp không được hỗ trợ. Bridge không buộc ứng dụng phải cho phép mọi ô. Nếu một loại báo cáo không thể xuất bằng một định dạng nhất định, factory hoặc quy tắc nghiệp vụ có thể từ chối tổ hợp đó. Điều cần tránh là dùng một lớp riêng cho từng ô chỉ vì hai chiều đang bị gộp vào kế thừa.

## 3. Quan sát cây kế thừa, không chỉ tên lớp

Hai chiều có thể bị trộn theo nhiều hình dạng cây khác nhau.

### Cây phẳng: mỗi lớp lá đại diện cho một tổ hợp

~~~mermaid
classDiagram
    class Report
    class SummaryHtmlReport
    class SummaryMarkdownReport
    class AuditHtmlReport
    class AuditMarkdownReport

    Report <|-- SummaryHtmlReport
    Report <|-- SummaryMarkdownReport
    Report <|-- AuditHtmlReport
    Report <|-- AuditMarkdownReport
~~~

Ở cây phẳng, các lớp lá thường lặp lại cấu trúc tên theo một mẫu. Khi xuất hiện một loại báo cáo hoặc định dạng mới, số lớp lá cần thêm tăng theo chiều còn lại.

### Cây nhiều tầng: một chiều nằm ở lớp trung gian

~~~mermaid
classDiagram
    class Report
    class HtmlReport
    class MarkdownReport
    class HtmlSummaryReport
    class HtmlAuditReport
    class MarkdownSummaryReport
    class MarkdownAuditReport

    Report <|-- HtmlReport
    Report <|-- MarkdownReport
    HtmlReport <|-- HtmlSummaryReport
    HtmlReport <|-- HtmlAuditReport
    MarkdownReport <|-- MarkdownSummaryReport
    MarkdownReport <|-- MarkdownAuditReport
~~~

Trong cây nhiều tầng, HtmlReport và MarkdownReport mã hóa chiều định dạng ở lớp trung gian; các lớp con bên dưới lại mã hóa loại báo cáo. Nếu đổi thứ tự, loại báo cáo có thể nằm ở lớp trung gian và định dạng nằm ở lớp lá. Dù sắp xếp theo cách nào, khi thêm biến thể ở chiều thứ hai, ta vẫn phải mở rộng dưới từng nhánh của chiều thứ nhất.

Đừng chỉ đếm số tầng kế thừa. Hãy hỏi mỗi tầng đang mô tả một lý do thay đổi nào. Nếu một lớp vừa phải hiểu quy tắc nội dung nghiệp vụ vừa phải tạo cú pháp của một định dạng cụ thể, hai trách nhiệm có thể đang nằm chung trong một nhánh.

## 4. Tìm dấu hiệu lặp mã và phụ thuộc chéo

Tên lớp và sơ đồ chỉ là điểm bắt đầu. Hãy mở các lớp lá và so sánh phần thân phương thức. Những dấu hiệu sau thường cho thấy hai chiều đang bị trộn:

- Các lớp SummaryHtmlReport và AuditHtmlReport có cùng mã tạo thẻ HTML, chỉ khác dữ liệu hoặc nội dung.
- Các lớp SummaryHtmlReport và SummaryMarkdownReport lặp lại cách lấy dữ liệu báo cáo, nhưng khác phần biểu diễn đầu ra.
- Một lớp chứa cả quy tắc nghiệp vụ của báo cáo lẫn lệnh gọi thư viện HTML/PDF.
- Khi thêm định dạng, phải sửa nhiều lớp báo cáo hiện có.
- Khi thêm loại báo cáo, phải sao chép mã định dạng từ các lớp khác.
- Client hoặc factory phải kiểm tra tên lớp cụ thể để quyết định cách xuất.

Ví dụ, nếu mọi lớp HTML đều chứa đoạn mã tạo h1 và p, phần biểu diễn HTML có thể thuộc một renderer dùng chung. Nếu mỗi định dạng lại tự tính doanh thu, lọc giao dịch hoặc áp dụng quy tắc kiểm toán, phần nghiệp vụ đang bị lặp ở phía triển khai.

Một phép kiểm tra thực tế là so sánh hai thay đổi:

1. Thêm ComplianceReport. Những lớp nào phải được tạo hoặc sửa?
2. Thêm JsonRenderer. Những lớp nào phải được tạo hoặc sửa?

Nếu cả hai thay đổi đều đòi hỏi tạo lớp kết hợp cho mọi biến thể ở chiều còn lại, cây kế thừa đang phản ánh tích của hai chiều.

## 5. Ví dụ Java: lớp con đang gộp loại báo cáo và định dạng

Đoạn mã sau minh họa thiết kế cũ. Mỗi lớp vừa quyết định nội dung nghiệp vụ, vừa định dạng nội dung thành HTML hoặc Markdown.

~~~java
abstract class Report {
    public abstract String export();
}

final class SummaryHtmlReport extends Report {
    @Override
    public String export() {
        String title = "Báo cáo tổng hợp";
        String content = "Doanh thu tăng 8%.";
        return "<h1>" + title + "</h1><p>" + content + "</p>";
    }
}

final class AuditHtmlReport extends Report {
    @Override
    public String export() {
        String title = "Báo cáo kiểm toán";
        String content = "Có 3 giao dịch cần rà soát.";
        return "<h1>" + title + "</h1><p>" + content + "</p>";
    }
}

final class SummaryMarkdownReport extends Report {
    @Override
    public String export() {
        String title = "Báo cáo tổng hợp";
        String content = "Doanh thu tăng 8%.";
        return "# " + title + "\n\n" + content;
    }
}

final class AuditMarkdownReport extends Report {
    @Override
    public String export() {
        String title = "Báo cáo kiểm toán";
        String content = "Có 3 giao dịch cần rà soát.";
        return "# " + title + "\n\n" + content;
    }
}
~~~

Hãy đọc các lớp theo cả hàng và cột của ma trận:

- Theo hàng: hai lớp báo cáo tổng hợp có cùng tiêu đề và nội dung, nhưng khác cách biểu diễn.
- Theo cột: hai lớp HTML dùng cùng cấu trúc thẻ, nhưng nội dung đến từ hai loại báo cáo khác nhau.
- Mỗi lớp lá chứa cả dữ liệu nghiệp vụ lẫn mã định dạng. Thay đổi ở một chiều có thể lan sang các lớp thuộc chiều còn lại.

Đây không phải vấn đề chỉ nằm ở số lượng lớp. Mỗi lớp đang có hai lý do thay đổi: quy tắc báo cáo thay đổi theo nghiệp vụ và cách xuất thay đổi theo định dạng. Khi hai lý do đó được đặt chung trong một cây kế thừa, việc mở rộng thường kéo theo sửa mã không liên quan.

## 6. Phân biệt cây kế thừa hợp lý với cây đang gộp hai chiều

Không phải mọi cây có nhiều lớp con đều cần Bridge. Kế thừa vẫn phù hợp khi các lớp con chỉ biểu diễn biến thể của cùng một chiều và có quan hệ thay thế rõ ràng.

| Dấu hiệu | Một chiều biến thể | Hai chiều bị gộp |
|---|---|---|
| Ý nghĩa lớp con | Mỗi lớp là một loại chuyên biệt của cùng khái niệm | Mỗi lớp là tổ hợp của hai lựa chọn |
| Lý do thay đổi | Chủ yếu một nhóm yêu cầu | Hai nhóm yêu cầu độc lập |
| Thêm biến thể | Thêm một lớp trong cùng cây | Phải thêm lớp kết hợp cho từng biến thể của chiều kia |
| Mã trùng lặp | Có thể nằm ở một vài lớp con | Thường lặp theo hàng hoặc cột của ma trận |
| Phụ thuộc công nghệ | Abstraction có thể không cần biết công nghệ cụ thể | Lớp nghiệp vụ thường chứa mã của từng công nghệ |

Ví dụ, SavingsAccount và CheckingAccount có thể là các subtype hợp lý của Account nếu chúng chỉ biểu diễn các loại tài khoản với hành vi thay thế được. Nhưng nếu ứng dụng tạo SavingsAccountSql, SavingsAccountInMemory, CheckingAccountSql và CheckingAccountInMemory, tên lớp cho thấy có thể tồn tại hai chiều: loại tài khoản và cách lưu trữ. Cần kiểm tra lý do thay đổi và khả năng kết hợp trước khi quyết định dùng Bridge.

## 7. Dùng hai phép thử để xác nhận tính độc lập

### Phép thử thay đổi

Hãy mô tả một yêu cầu mới cho từng chiều:

- **Chiều nghiệp vụ:** Thêm một loại báo cáo mới có quy tắc và dữ liệu riêng.
- **Chiều triển khai:** Thêm một định dạng đầu ra mới.

Sau đó xem thay đổi có thể được thực hiện trong đúng hệ kiểu của chiều đó hay không. Nếu thêm một renderer buộc phải sửa SummaryReport và AuditReport, abstraction có thể đang phụ thuộc vào công nghệ. Nếu thêm một loại báo cáo buộc phải sửa từng renderer, renderer có thể đang biết quá nhiều về nghiệp vụ.

### Phép thử kết hợp

Hãy hỏi các biến thể có thể được ghép theo nhiều cách hay không. Nếu cùng một loại báo cáo có thể xuất HTML hoặc Markdown, và cùng một renderer có thể xử lý nhiều loại báo cáo, hai chiều có khả năng kết hợp. Nếu các lựa chọn bị ràng buộc hoàn toàn bởi một quy tắc duy nhất, chúng có thể không phải hai chiều độc lập.

Hai phép thử này bổ sung cho nhau. Có thể có hai lý do thay đổi khác nhau nhưng không có nhu cầu kết hợp; cũng có thể có nhiều tổ hợp nhưng mỗi tổ hợp lại có quy tắc nghiệp vụ riêng. Đừng áp dụng Bridge chỉ vì thấy một ma trận có nhiều ô.

## 8. Hướng tổ chức lại khi đã xác nhận hai chiều

Khi cây kế thừa thực sự gộp hai chiều, hãy xác định vai trò trước khi sửa:

| Phần hiện tại | Câu hỏi cần trả lời | Hướng tổ chức trong Bridge |
|---|---|---|
| Lớp cha Report | Client cần thao tác cấp cao nào? | Giữ làm abstraction |
| Các biến thể nghiệp vụ | Nội dung hoặc quy tắc nào khác nhau? | Tạo refined abstraction như SummaryReport, AuditReport |
| Mã HTML/Markdown lặp lại | Cách biểu diễn nào thay đổi độc lập? | Đưa vào implementor contract như ReportRenderer |
| Các đoạn mã định dạng cụ thể | Mỗi công nghệ tạo đầu ra thế nào? | Tạo HtmlRenderer, MarkdownRenderer |
| Nơi tạo lớp kết hợp | Ai quyết định ghép loại báo cáo và renderer? | Đưa quyết định vào factory hoặc composition root |

Hình dạng đích có thể là:

~~~mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        +export() String
        #title() String
        #content() String
    }
    class SummaryReport
    class AuditReport
    class ReportRenderer {
        <<Implementor>>
        +render(title, content) String
    }
    class HtmlRenderer
    class MarkdownRenderer

    Report <|-- SummaryReport
    Report <|-- AuditReport
    ReportRenderer <|.. HtmlRenderer
    ReportRenderer <|.. MarkdownRenderer
    Report --> ReportRenderer : composition
~~~

Trong cấu trúc này, Report giữ một ReportRenderer và ủy quyền việc biểu diễn. SummaryReport và AuditReport tập trung vào nội dung nghiệp vụ. HtmlRenderer và MarkdownRenderer chỉ tập trung vào cách tạo đầu ra. Client hoặc factory tạo tổ hợp được phép.

## 9. Một số dấu hiệu cảnh báo khi rà soát codebase

- **Tên lớp có hai phần ghép lại.** Ví dụ PdfInvoice, HtmlInvoice, EmailAlert hoặc SmsAlert. Hãy kiểm tra phần nào là khái niệm nghiệp vụ và phần nào là công nghệ.
- **Một lớp con xuất hiện trong mọi nhánh.** Nếu thêm Json phải tạo SummaryJson, AuditJson, ComplianceJson, có thể chiều định dạng đang bị gắn vào chiều nghiệp vụ.
- **Mỗi lớp con chứa cùng một thư viện.** Nếu nhiều lớp báo cáo cùng gọi một thư viện HTML, phần đó có thể được tách thành implementor.
- **Thay đổi một chiều buộc sửa chiều kia.** Đây là dấu hiệu mạnh hơn số lượng lớp đơn thuần.
- **Có nhiều nhánh điều kiện theo loại công nghệ.** Ví dụ if (format == HTML) trong mọi lớp nghiệp vụ cho thấy abstraction đang biết concrete implementor.
- **Client tạo trực tiếp các lớp kết hợp.** Nếu nhiều nơi phải biết SummaryHtmlReport hoặc AuditMarkdownReport, quyết định wiring đang rò rỉ ra ngoài.

Khi rà soát, hãy tìm cả tên lớp lẫn phần thân phương thức. Một dự án có thể không dùng tên ghép như SummaryHtmlReport nhưng vẫn gộp hai chiều trong các nhánh điều kiện và các trường cấu hình bên trong cùng lớp.

## 10. Khi chưa nên tách bằng Bridge

Có một số tình huống cây kế thừa kết hợp vẫn có thể là lựa chọn hợp lý:

- Hai lựa chọn thực tế không thể thay đổi độc lập vì quy tắc nghiệp vụ ràng buộc chúng.
- Chỉ có một vài tổ hợp cố định, không có kế hoạch thêm biến thể ở hai chiều.
- Các lớp kết hợp có hành vi nghiệp vụ khác nhau thực sự, không chỉ là dữ liệu và định dạng.
- Tách hai hệ kiểu sẽ tạo ra nhiều abstraction hoặc implementor khó hiểu mà không giảm được phụ thuộc.

Trong trường hợp đó, giữ các lớp rõ ràng có thể đơn giản hơn. Bridge hữu ích khi hai chiều có lý do thay đổi riêng và cần được mở rộng mà không phải tạo lại mọi tổ hợp.

## 11. Tự kiểm tra

**Tình huống A:** Codebase có PdfInvoice, HtmlInvoice, PdfReceipt và HtmlReceipt. Những chiều biến thể có thể là gì?

**Gợi ý:** Invoice và Receipt là chiều chức năng; PDF và HTML là chiều biểu diễn. Hãy kiểm tra xem nội dung hóa đơn/biên nhận có thể độc lập với định dạng hay không và các renderer có thể dùng chung cho nhiều loại tài liệu không.

**Tình huống B:** Ứng dụng có LocalFileReport, RemoteFileReport và CachedFileReport. Có đủ bằng chứng để kết luận đây là Bridge không?

**Gợi ý:** Chưa. Các tên này có thể chỉ là các cách lấy dữ liệu của cùng một loại báo cáo, tức một chiều biến thể. Cần tìm thêm một chiều độc lập khác và lý do thay đổi riêng trước khi chọn Bridge.

**Tình huống C:** Thêm JsonRenderer khiến nhóm phải tạo SummaryJsonReport, AuditJsonReport và ComplianceJsonReport. Đây là dấu hiệu gì?

**Gợi ý:** Định dạng đang được mã hóa cùng loại báo cáo trong các lớp kết hợp. Nếu các chiều thực sự độc lập, có thể tách ReportRenderer khỏi hệ phân cấp Report và ghép bằng composition.

**Tình huống D:** Một loại báo cáo kiểm toán bắt buộc phải xuất PDF vì quy định pháp lý, còn các báo cáo khác có thể xuất HTML hoặc Markdown. Có phải mọi tổ hợp đều phải được hỗ trợ sau khi dùng Bridge không?

**Gợi ý:** Không. Bridge tách các chiều để có thể phát triển riêng; factory hoặc quy tắc nghiệp vụ vẫn có thể giới hạn tổ hợp được phép.

Khi nhận diện cây kế thừa đang mã hóa đồng thời hai chiều biến thể, hãy lập danh sách các lớp lá, phân loại từng phần tên theo trách nhiệm, dựng ma trận tổ hợp và kiểm tra hai thay đổi độc lập. Chỉ khi có hai lý do thay đổi riêng và nhu cầu kết hợp hợp lý, hãy xem xét tách thành abstraction và implementor được nối bằng composition.
