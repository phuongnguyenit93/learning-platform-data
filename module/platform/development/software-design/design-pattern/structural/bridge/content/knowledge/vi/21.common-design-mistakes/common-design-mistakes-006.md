# Giữ logic nghiệp vụ trùng lặp trong từng ConcreteImplementor

Trong mẫu thiết kế **Bridge**, abstraction mô tả thao tác cấp cao mà client cần, còn implementor thực hiện thao tác đó bằng một công nghệ hoặc backend cụ thể. Một lỗi thường gặp là đặt cả **quy tắc nghiệp vụ** bên trong từng ConcreteImplementor. Khi có nhiều backend như HTML, PDF hoặc thiết bị từ xa, mỗi lớp triển khai lại tự kiểm tra điều kiện, tính tiền, áp dụng giảm giá hoặc quyết định dữ liệu nào được phép xuất.

Ban đầu, cách làm này có vẻ thuận tiện vì renderer đã có sẵn dữ liệu để tạo đầu ra. Nhưng khi quy tắc thay đổi, nhóm phải sửa nhiều ConcreteImplementor. Các bản triển khai có thể dần cho kết quả khác nhau dù đang xử lý cùng một nghiệp vụ. Bridge giúp tách hai chiều biến thể; muốn giữ lợi ích đó, hãy để **quyết định nghiệp vụ được thực hiện một lần ở phía abstraction hoặc domain service**, rồi chuyển kết quả đã được chuẩn hóa cho implementor.

Bài học dùng ví dụ báo cáo hóa đơn. **SalesInvoiceReport** chuẩn bị nội dung theo quy tắc bán hàng; **HtmlInvoiceRenderer** và **PdfInvoiceRenderer** chỉ biểu diễn cùng một mô hình hóa đơn theo định dạng riêng. Cách tổ chức này giữ quy tắc tính toán độc lập với công nghệ xuất tài liệu.

## 1. Nhận diện lỗi: mỗi ConcreteImplementor tự quyết định nghiệp vụ

Giả sử ứng dụng cần xuất hóa đơn ra HTML và PDF. Cả hai renderer đều nhận một hóa đơn thô và tự làm các việc sau:

- Kiểm tra hóa đơn có dòng hàng hay không.
- Xác định khách hàng có được hưởng chiết khấu không.
- Tính tổng tiền hàng.
- Tính chiết khấu và thuế.
- Quyết định dòng dữ liệu nào cần ẩn.
- Sau đó mới chuyển kết quả thành HTML hoặc PDF.

Những bước đầu là quy tắc nghiệp vụ. Chúng không phụ thuộc vào cách tài liệu được biểu diễn. Nếu **HtmlInvoiceRenderer** và **PdfInvoiceRenderer** đều chứa các bước đó, logic nghiệp vụ đã bị nhân đôi theo chiều triển khai.

Ví dụ, quy tắc giảm giá đổi từ 5% thành 7% cho khách hàng đủ điều kiện. Nhóm phải tìm và sửa mọi renderer. Nếu bỏ sót một lớp, khách hàng có thể thấy tổng tiền khác nhau khi xuất cùng hóa đơn sang hai định dạng.

| Dấu hiệu trong ConcreteImplementor | Vì sao đáng lo |
|---|---|
| Tính tổng tiền, thuế hoặc chiết khấu | Renderer đang quyết định kết quả nghiệp vụ |
| Kiểm tra quyền xem hoặc điều kiện được hoàn tiền | Chính sách truy cập/nghiệp vụ bị gắn với định dạng |
| Tự quyết định trạng thái đơn hàng hoặc hóa đơn | Backend biểu diễn đang làm thay domain |
| Lặp cùng một validation trong HTML, PDF và CSV | Một quy tắc có nhiều nguồn sự thật |
| Mỗi renderer cho kết quả khác nhau với cùng dữ liệu | Quy tắc đã trôi lệch giữa các implementor |
| Thay đổi chính sách buộc sửa tất cả renderer | Hai chiều biến thể chưa độc lập |

Không phải mọi đoạn mã lặp trong renderer đều là lỗi nghiệp vụ. Việc escape ký tự HTML, chọn font PDF, chia trang hoặc đổi đơn vị tọa độ có thể là chi tiết triển khai của từng backend. Cần phân biệt **quyết định điều gì đúng theo nghiệp vụ** với **cách biểu diễn kết quả đó**.

## 2. Phân biệt quy tắc nghiệp vụ với quy tắc trình bày

Một phép thử hữu ích là hỏi: nếu đổi từ HTML sang PDF, kết quả quyết định này có được phép thay đổi không?

| Quyết định hoặc thao tác | Thuộc trách nhiệm nào? | Lý do |
|---|---|---|
| Khách hàng có đủ điều kiện giảm giá không? | Domain/business policy | Không phụ thuộc định dạng |
| Thuế được tính trên cơ sở nào? | Domain/business policy | Phải nhất quán giữa các kênh |
| Dòng hóa đơn có hợp lệ không? | Domain validation | Là bất biến dữ liệu |
| Người dùng có quyền xem trường nhạy cảm không? | Authorization/application policy | Không nên dựa vào renderer |
| Tổng tiền sau thuế là bao nhiêu? | Domain calculation | Mọi đầu ra phải dùng cùng kết quả |
| Tiêu đề HTML dùng thẻ nào? | HTML renderer | Cú pháp riêng của định dạng |
| PDF cần font nào và ngắt trang ở đâu? | PDF renderer | Chi tiết trình bày của backend |
| Màu được mã hóa thành CSS hay mã màu PDF? | ConcreteImplementor | Khác biệt kỹ thuật |
| Dữ liệu được ghi ra stream hoặc tệp thế nào? | ConcreteImplementor | Cách thực hiện đầu ra |

Một renderer có thể có logic trình bày phức tạp. Ví dụ, PDF cần tính vị trí xuống dòng hoặc chia nội dung qua nhiều trang; HTML cần tạo bảng thích ứng với màn hình. Đó là logic định dạng. Nhưng renderer không nên tự quyết định khách hàng có được giảm giá hoặc giao dịch nào được phép xuất.

Nếu một quy tắc có ảnh hưởng đến số tiền, quyền lợi, trạng thái hoặc tính hợp lệ của nghiệp vụ, hãy đặt nó trong domain model, domain service hoặc policy tương ứng. Nếu quy tắc chỉ quyết định vị trí, font, cú pháp hoặc cách mã hóa đầu ra, nó có thể thuộc ConcreteImplementor.

## 3. Bridge cần giữ hai chiều thay đổi riêng

Trong ví dụ:

- **Abstraction:** **InvoiceReport** cung cấp thao tác **export()**.
- **Refined Abstraction:** **SalesInvoiceReport** chuẩn bị mô hình báo cáo bán hàng theo quy tắc nghiệp vụ.
- **Implementor:** **InvoiceRenderer** định nghĩa hợp đồng biểu diễn một **InvoiceView**.
- **ConcreteImplementor:** **HtmlInvoiceRenderer** và **PdfInvoiceRenderer** chuyển cùng mô hình đó thành các định dạng khác nhau.
- **Domain service:** **SalesInvoicePolicy** kiểm tra dữ liệu và tính các giá trị nghiệp vụ.

**InvoiceReport** giữ tham chiếu đến **InvoiceRenderer** bằng composition. Quy tắc nghiệp vụ được thực hiện trước khi gọi renderer. Do đó, thêm một renderer không cần sao chép phép tính; thay đổi chính sách tính tiền không cần sửa từng renderer.

~~~mermaid
classDiagram
    class InvoiceReport {
        <<Abstraction>>
        -InvoiceRenderer renderer
        +export(invoice) String
        #prepareView(invoice) InvoiceView
    }
    class SalesInvoiceReport {
        <<Refined Abstraction>>
        -SalesInvoicePolicy policy
        #prepareView(invoice) InvoiceView
    }
    class InvoiceRenderer {
        <<Implementor>>
        +render(view) String
    }
    class HtmlInvoiceRenderer
    class PdfInvoiceRenderer
    class SalesInvoicePolicy {
        <<Domain Service>>
        +prepare(invoice) InvoiceView
    }
    class InvoiceView {
        +customer
        +rows
        +subtotal
        +discount
        +tax
        +total
    }

    InvoiceReport <|-- SalesInvoiceReport
    InvoiceRenderer <|.. HtmlInvoiceRenderer
    InvoiceRenderer <|.. PdfInvoiceRenderer
    InvoiceReport --> InvoiceRenderer : composition
    SalesInvoiceReport --> SalesInvoicePolicy : business rules
    SalesInvoicePolicy ..> InvoiceView : prepares
    InvoiceRenderer ..> InvoiceView : formats
~~~

Mối nối Bridge vẫn là **InvoiceReport → InvoiceRenderer**. **SalesInvoicePolicy** là collaborator xử lý nghiệp vụ; nó không thay thế implementor và không phải một backend xuất tài liệu.

## 4. Ví dụ sai: cùng một quy tắc được chép vào từng renderer

Đoạn mã rút gọn sau minh họa lỗi. Cả hai renderer tự áp dụng cùng chính sách chiết khấu:

~~~java
final class HtmlInvoiceRenderer {
    String render(Invoice invoice) {
        BigDecimal subtotal = calculateSubtotal(invoice);
        BigDecimal discount = invoice.isEligibleForDiscount()
                ? subtotal.multiply(new BigDecimal("0.05"))
                : BigDecimal.ZERO;
        BigDecimal total = subtotal.subtract(discount);
        return "<p>Total: " + total + "</p>";
    }
}

final class PdfInvoiceRenderer {
    String render(Invoice invoice) {
        BigDecimal subtotal = calculateSubtotal(invoice);
        BigDecimal discount = invoice.isEligibleForDiscount()
                ? subtotal.multiply(new BigDecimal("0.05"))
                : BigDecimal.ZERO;
        BigDecimal total = subtotal.subtract(discount);
        return "PDF TOTAL: " + total;
    }
}
~~~

Hai lớp có thể cho kết quả giống nhau hôm nay. Nhưng quy tắc đã được sao chép. Nếu một nhóm sửa HTML thành 7% còn PDF vẫn 5%, cùng một hóa đơn có hai kết quả. Nếu thêm **CsvInvoiceRenderer**, nhóm lại phải chép validation và tính toán lần thứ ba.

Việc trích xuất một phương thức **calculateSubtotal()** riêng trong mỗi renderer không giải quyết được vấn đề. Cần đưa quy tắc ra khỏi chiều triển khai, tạo một kết quả nghiệp vụ chung và truyền kết quả đó qua implementor contract.

## 5. Refactor: chuẩn bị mô hình nghiệp vụ trước khi render

Thiết kế sau chia công việc thành ba phần:

1. **Invoice** giữ dữ liệu đầu vào.
2. **SalesInvoicePolicy** kiểm tra và tính toán theo quy tắc bán hàng, tạo **InvoiceView** đã chuẩn hóa.
3. **InvoiceRenderer** nhận **InvoiceView** và chỉ biểu diễn nó thành đầu ra.

**InvoiceView** là mô hình dành cho việc xuất tài liệu. Nó đã chứa số tiền được tính, các dòng cần hiển thị và tiêu đề. Renderer không cần tự tính lại hoặc quyết định lại.

### Ví dụ Java hoàn chỉnh

Ví dụ sử dụng **BigDecimal** cho tiền tệ và Java 11 trở lên. PDF renderer trả về chuỗi lệnh minh họa thay vì tạo tệp PDF nhị phân; trong ứng dụng thật, phần thân có thể gọi thư viện PDF.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeBusinessLogicDemo {
    enum CustomerTier {
        STANDARD,
        GOLD
    }

    static final class InvoiceLine {
        final String description;
        final BigDecimal quantity;
        final BigDecimal unitPrice;

        InvoiceLine(
                String description,
                BigDecimal quantity,
                BigDecimal unitPrice) {
            this.description = Objects.requireNonNull(
                    description, "description");
            this.quantity = Objects.requireNonNull(quantity, "quantity");
            this.unitPrice = Objects.requireNonNull(unitPrice, "unitPrice");
        }
    }

    static final class Invoice {
        final String customerName;
        final CustomerTier customerTier;
        final List<InvoiceLine> lines;
        final BigDecimal taxRate;

        Invoice(
                String customerName,
                CustomerTier customerTier,
                List<InvoiceLine> lines,
                BigDecimal taxRate) {
            this.customerName = Objects.requireNonNull(
                    customerName, "customerName");
            this.customerTier = Objects.requireNonNull(
                    customerTier, "customerTier");
            this.lines = Collections.unmodifiableList(
                    new ArrayList<>(lines));
            this.taxRate = Objects.requireNonNull(taxRate, "taxRate");
        }
    }

    static final class InvoiceRow {
        final String description;
        final BigDecimal quantity;
        final BigDecimal unitPrice;
        final BigDecimal lineTotal;

        InvoiceRow(
                String description,
                BigDecimal quantity,
                BigDecimal unitPrice,
                BigDecimal lineTotal) {
            this.description = description;
            this.quantity = quantity;
            this.unitPrice = unitPrice;
            this.lineTotal = lineTotal;
        }
    }

    // Dữ liệu đã được kiểm tra và tính toán theo chính sách nghiệp vụ.
    static final class InvoiceView {
        final String title;
        final String customerName;
        final List<InvoiceRow> rows;
        final BigDecimal subtotal;
        final BigDecimal discount;
        final BigDecimal tax;
        final BigDecimal total;

        InvoiceView(
                String title,
                String customerName,
                List<InvoiceRow> rows,
                BigDecimal subtotal,
                BigDecimal discount,
                BigDecimal tax,
                BigDecimal total) {
            this.title = title;
            this.customerName = customerName;
            this.rows = Collections.unmodifiableList(
                    new ArrayList<>(rows));
            this.subtotal = subtotal;
            this.discount = discount;
            this.tax = tax;
            this.total = total;
        }
    }

    // Domain service: nguồn sự thật duy nhất cho quy tắc hóa đơn bán hàng.
    static final class SalesInvoicePolicy {
        private static final BigDecimal DISCOUNT_RATE =
                new BigDecimal("0.05");
        private static final BigDecimal ONE = BigDecimal.ONE;
        private static final BigDecimal ZERO = BigDecimal.ZERO;

        InvoiceView prepare(Invoice invoice) {
            Objects.requireNonNull(invoice, "invoice");
            if (invoice.lines.isEmpty()) {
                throw new IllegalArgumentException(
                        "Invoice must contain at least one line");
            }
            if (invoice.taxRate.compareTo(ZERO) < 0
                    || invoice.taxRate.compareTo(ONE) > 0) {
                throw new IllegalArgumentException(
                        "taxRate must be between 0 and 1");
            }

            List<InvoiceRow> rows = new ArrayList<>();
            BigDecimal subtotal = ZERO;

            for (InvoiceLine line : invoice.lines) {
                if (line.quantity.compareTo(ZERO) <= 0) {
                    throw new IllegalArgumentException(
                            "quantity must be positive");
                }
                if (line.unitPrice.compareTo(ZERO) < 0) {
                    throw new IllegalArgumentException(
                            "unitPrice cannot be negative");
                }

                BigDecimal lineTotal = line.quantity
                        .multiply(line.unitPrice)
                        .setScale(2, RoundingMode.HALF_UP);
                subtotal = subtotal.add(lineTotal);
                rows.add(new InvoiceRow(
                        line.description,
                        line.quantity,
                        line.unitPrice,
                        lineTotal));
            }

            boolean discountEligible =
                    invoice.customerTier == CustomerTier.GOLD;
            BigDecimal discount = discountEligible
                    ? subtotal.multiply(DISCOUNT_RATE)
                            .setScale(2, RoundingMode.HALF_UP)
                    : ZERO.setScale(2);
            BigDecimal taxableAmount = subtotal.subtract(discount);
            BigDecimal tax = taxableAmount.multiply(invoice.taxRate)
                    .setScale(2, RoundingMode.HALF_UP);
            BigDecimal total = taxableAmount.add(tax);

            return new InvoiceView(
                    "Sales invoice",
                    invoice.customerName,
                    rows,
                    subtotal.setScale(2, RoundingMode.HALF_UP),
                    discount,
                    tax,
                    total.setScale(2, RoundingMode.HALF_UP));
        }
    }

    // Implementor contract: chỉ nhận mô hình đã được chuẩn bị.
    interface InvoiceRenderer {
        String render(InvoiceView view);
    }

    // ConcreteImplementor: quy tắc HTML và escaping thuộc định dạng.
    static final class HtmlInvoiceRenderer implements InvoiceRenderer {
        @Override
        public String render(InvoiceView view) {
            StringBuilder html = new StringBuilder();
            html.append("<article><h1>")
                    .append(escape(view.title))
                    .append("</h1><p>")
                    .append(escape(view.customerName))
                    .append("</p><table>");

            for (InvoiceRow row : view.rows) {
                html.append("<tr><td>")
                        .append(escape(row.description))
                        .append("</td><td>")
                        .append(row.quantity.toPlainString())
                        .append("</td><td>")
                        .append(row.lineTotal.toPlainString())
                        .append("</td></tr>");
            }

            html.append("</table><p>Subtotal: ")
                    .append(view.subtotal.toPlainString())
                    .append("</p><p>Discount: ")
                    .append(view.discount.toPlainString())
                    .append("</p><p>Tax: ")
                    .append(view.tax.toPlainString())
                    .append("</p><strong>Total: ")
                    .append(view.total.toPlainString())
                    .append("</strong></article>");
            return html.toString();
        }

        private String escape(String value) {
            return value.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace("\"", "&quot;")
                    .replace("'", "&#39;");
        }
    }

    // ConcreteImplementor: cách bố trí và lệnh PDF riêng của backend.
    static final class PdfInvoiceRenderer implements InvoiceRenderer {
        @Override
        public String render(InvoiceView view) {
            StringBuilder commands = new StringBuilder();
            commands.append("PDF TITLE: ").append(view.title).append("\n");
            commands.append("CUSTOMER: ").append(view.customerName).append("\n");

            for (InvoiceRow row : view.rows) {
                commands.append("ROW: ")
                        .append(row.description).append(" | ")
                        .append(row.quantity.toPlainString()).append(" | ")
                        .append(row.lineTotal.toPlainString()).append("\n");
            }

            commands.append("SUBTOTAL: ")
                    .append(view.subtotal.toPlainString()).append("\n");
            commands.append("DISCOUNT: ")
                    .append(view.discount.toPlainString()).append("\n");
            commands.append("TAX: ")
                    .append(view.tax.toPlainString()).append("\n");
            commands.append("TOTAL: ")
                    .append(view.total.toPlainString());
            return commands.toString();
        }
    }

    // Abstraction: phối hợp policy và ủy quyền phần biểu diễn cho Renderer.
    abstract static class InvoiceReport {
        protected final InvoiceRenderer renderer;

        InvoiceReport(InvoiceRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected abstract InvoiceView prepareView(Invoice invoice);

        public final String export(Invoice invoice) {
            InvoiceView view = prepareView(invoice);
            return renderer.render(view);
        }
    }

    // Refined Abstraction: áp dụng chính sách hóa đơn bán hàng.
    static final class SalesInvoiceReport extends InvoiceReport {
        private final SalesInvoicePolicy policy;

        SalesInvoiceReport(
                InvoiceRenderer renderer,
                SalesInvoicePolicy policy) {
            super(renderer);
            this.policy = Objects.requireNonNull(policy, "policy");
        }

        @Override
        protected InvoiceView prepareView(Invoice invoice) {
            return policy.prepare(invoice);
        }
    }

    public static void main(String[] args) {
        Invoice invoice = new Invoice(
                "Công ty Minh An",
                CustomerTier.GOLD,
                List.of(
                        new InvoiceLine(
                                "Bàn làm việc",
                                new BigDecimal("2"),
                                new BigDecimal("1500000")),
                        new InvoiceLine(
                                "Ghế văn phòng",
                                new BigDecimal("4"),
                                new BigDecimal("750000"))),
                new BigDecimal("0.10"));

        SalesInvoicePolicy policy = new SalesInvoicePolicy();

        InvoiceReport htmlReport = new SalesInvoiceReport(
                new HtmlInvoiceRenderer(), policy);
        InvoiceReport pdfReport = new SalesInvoiceReport(
                new PdfInvoiceRenderer(), policy);

        System.out.println(htmlReport.export(invoice));
        System.out.println(pdfReport.export(invoice));
    }
}
~~~

Trong ứng dụng thực tế, **SalesInvoicePolicy** nên là domain service hoặc policy được quản lý bởi tầng nghiệp vụ. Ví dụ đặt nó cạnh lớp report để minh họa luồng gọi; điều đó không có nghĩa renderer được phép sở hữu nó.

## 6. Điều gì đã thay đổi sau refactor?

Hai renderer nhận cùng một kiểu **InvoiceView**. Họ không còn nhận dữ liệu thô rồi tự quyết định mức giảm giá, thuế hoặc tính hợp lệ.

| Trước refactor | Sau refactor |
|---|---|
| HTML tự tính subtotal, discount và tax | **SalesInvoicePolicy** tính một lần |
| PDF tự tính lại các giá trị đó | PDF nhận các giá trị đã chuẩn hóa |
| Mỗi renderer tự kiểm tra điều kiện khách hàng | Chính sách nghiệp vụ quyết định điều kiện |
| Thêm CSV phải sao chép logic tính toán | CSV chỉ cần thực hiện **InvoiceRenderer** |
| Sửa chính sách phải tìm mọi backend | Sửa domain policy tại một nguồn |
| Có thể xuất cùng hóa đơn với kết quả khác nhau | Mọi renderer dùng cùng **InvoiceView** |

Renderer vẫn có thể định dạng tiền theo locale, chọn font, căn lề, chia trang hoặc escape chuỗi theo quy tắc của định dạng. Nhưng renderer không tự tính lại số tiền hoặc quyết định khách hàng có được giảm giá.

## 7. Quy tắc nào nên nằm ở Abstraction, quy tắc nào nên nằm ở Domain Service?

Không phải mọi quy tắc nghiệp vụ đều phải được viết trực tiếp trong lớp abstraction. Bridge xác định mối nối giữa abstraction và implementor; nó không yêu cầu abstraction chứa toàn bộ domain model.

Có thể dùng các cách sau:

- **Abstraction** điều phối thao tác cấp cao và quyết định thời điểm gọi implementor.
- **Refined Abstraction** chuyên biệt hóa quy trình của một loại nghiệp vụ.
- **Domain entity/value object** bảo vệ bất biến thuộc chính dữ liệu đó.
- **Domain service hoặc policy** thực hiện quy tắc nghiệp vụ cần phối hợp nhiều đối tượng.
- **Implementor** chuyển kết quả đã được quyết định sang công nghệ cụ thể.

Trong ví dụ, **SalesInvoiceReport** điều phối **SalesInvoicePolicy** rồi gọi **InvoiceRenderer**. Nếu quy tắc tính tiền thuộc domain của hóa đơn, có thể chuyển policy vào domain package và để report chỉ gọi nó. Điều quan trọng là không sao chép quy tắc ấy vào từng renderer.

## 8. Trường hợp nào logic trong ConcreteImplementor là hợp lý?

Không phải mọi điều kiện trong ConcreteImplementor đều là business logic. Một số logic cần nằm ở đó vì chỉ backend mới hiểu:

- Chọn font có sẵn trong môi trường PDF.
- Chuyển màu RGB sang mã màu của thư viện đồ họa.
- Chia nội dung thành trang theo kích thước giấy.
- Escape ký tự đặc biệt trong HTML.
- Mã hóa ảnh hoặc nén dữ liệu theo định dạng.
- Gom lệnh thành batch để giảm round trip.
- Chuyển exception của SDK sang lỗi thuộc implementor contract.

Một số tình huống nằm ở ranh giới và cần phân tích. Ví dụ, quy định pháp lý yêu cầu một dòng thuế phải xuất hiện trên hóa đơn là quy tắc nghiệp vụ. Việc dòng thuế đó nằm ở trang đầu hay cuối là quy tắc trình bày. Nếu một định dạng không hỗ trợ trường bắt buộc, renderer cần báo lỗi khả năng; không được âm thầm bỏ trường để tạo đầu ra sai nghiệp vụ.

Một phép thử hữu ích:

1. Nếu thay backend mà quyết định này phải giữ nguyên, nó thường thuộc domain hoặc abstraction.
2. Nếu quyết định chỉ tồn tại vì API, định dạng hoặc giới hạn kỹ thuật của backend, nó thường thuộc ConcreteImplementor.
3. Nếu cả hai yếu tố ảnh hưởng, tách phần quyết định nghiệp vụ khỏi phần chuyển đổi kỹ thuật và biểu diễn.

## 9. Hậu quả khi giữ business logic trong từng ConcreteImplementor

### Quy tắc bị trôi lệch

Mỗi renderer có thể dùng phiên bản quy tắc khác nhau. Sự khác biệt đôi khi không xuất hiện ngay mà chỉ lộ ra với một nhóm khách hàng, một loại dữ liệu hoặc một trường hợp biên.

### Khó kiểm thử

Để kiểm tra quy tắc giảm giá, nhóm phải tạo renderer HTML hoặc PDF và đọc kết quả định dạng. Một test nghiệp vụ bị phụ thuộc vào chi tiết đầu ra. Sau khi tách policy, có thể kiểm tra phép tính trực tiếp bằng dữ liệu đầu vào và **InvoiceView**.

### Thêm backend làm tăng chi phí

Thêm CSV, XML hoặc API JSON không chỉ cần một lớp biểu diễn mới; nó còn kéo theo sao chép mọi quy tắc nghiệp vụ đã nằm trong renderer cũ.

### Thay đổi nghiệp vụ gây sửa hàng loạt

Một yêu cầu về thuế hoặc quyền truy cập có thể buộc sửa nhiều lớp backend, làm tăng nguy cơ bỏ sót và xung đột khi nhiều nhóm phát triển các renderer khác nhau.

### Khó thay implementor an toàn

Bridge cho phép thay renderer. Nhưng nếu mỗi renderer tự quyết định nghiệp vụ, việc thay backend có thể làm thay đổi kết quả của cùng một yêu cầu. Khi đó, hợp đồng implementor chưa thật sự giữ được cùng ý nghĩa giữa các concrete implementation.

## 10. Kiểm thử để ngăn logic nghiệp vụ quay lại renderer

Nên chia kiểm thử theo trách nhiệm:

| Nhóm kiểm thử | Kiểm tra gì? | Ví dụ |
|---|---|---|
| Domain policy test | Quy tắc và bất biến nghiệp vụ | Khách đủ điều kiện được giảm đúng tỷ lệ; thuế được làm tròn đúng |
| Renderer test | Cách biểu diễn mô hình đã chuẩn hóa | HTML escape ký tự; PDF tạo đúng bố cục |
| Bridge contract test | Các renderer cùng tuân thủ implementor contract | Mỗi renderer nhận **InvoiceView** và trả kết quả hợp lệ |
| Integration test | Luồng từ report qua policy đến renderer | Cùng hóa đơn được xuất bằng HTML và PDF |

Một kiểm tra hữu ích là chuẩn bị một **InvoiceView** cố định rồi truyền nó cho mọi renderer. Sau đó xác minh dữ liệu nghiệp vụ trong đầu ra giữ nguyên: subtotal, discount, tax và total không bị renderer tính lại hoặc sửa đổi.

Có thể bổ sung test đảm bảo renderer không nhận **Invoice** thô. Đây là một cách dùng kiểu dữ liệu để làm rõ ranh giới: implementor chỉ nhận mô hình đã được chuẩn bị. Tuy nhiên, kiểu dữ liệu không thay thế việc review logic; renderer vẫn có thể tự tính lại nếu người viết cố tình làm vậy.

## 11. Quy trình refactor khi phát hiện business logic trùng lặp

1. **Tìm logic trùng:** so sánh các ConcreteImplementor và đánh dấu các đoạn validation, phép tính, quyền truy cập hoặc quyết định nghiệp vụ giống nhau.
2. **Phân loại:** tách quy tắc nghiệp vụ khỏi mã chuyển đổi định dạng, bố cục và API backend.
3. **Chọn nơi sở hữu quy tắc:** domain entity, domain service, policy hoặc refined abstraction tùy phạm vi nghiệp vụ.
4. **Tạo mô hình kết quả trung lập:** định nghĩa DTO hoặc view model bất biến chứa các quyết định đã được áp dụng.
5. **Thu hẹp implementor contract:** yêu cầu ConcreteImplementor nhận mô hình đã chuẩn hóa thay vì dữ liệu thô nếu đó là ranh giới phù hợp.
6. **Chuyển từng renderer:** bỏ phần tính toán và validation nghiệp vụ, giữ lại logic biểu diễn của backend.
7. **So sánh kết quả:** dùng cùng dữ liệu đầu vào để xác minh HTML, PDF và các backend khác giữ cùng ý nghĩa nghiệp vụ.
8. **Thêm test bảo vệ:** kiểm thử policy một lần và kiểm thử cách biểu diễn riêng cho từng renderer.

Không nên di chuyển một khối mã lớn sang một lớp **CommonHelper** chung mà không xác định rõ trách nhiệm. Một helper không có ngữ nghĩa domain rõ ràng có thể chỉ chuyển sự trùng lặp sang nơi khác. Hãy đặt tên và API theo quy tắc thực tế, ví dụ **SalesInvoicePolicy**, **TaxCalculator** hoặc **AccessPolicy**.

## 12. Các lỗi liên quan thường gặp

- **Đưa toàn bộ domain vào một BaseRenderer.** Việc này có thể giảm trùng lặp nhưng vẫn đặt business logic trong hệ triển khai. Tách domain service khỏi renderer.
- **Tạo một helper chung quá tổng quát.** **CommonUtil.calculate()** không nói rõ quy tắc nào được áp dụng và ai sở hữu nó. Dùng tên phản ánh nghiệp vụ.
- **Để renderer lọc dữ liệu theo quyền.** Một backend có thể quên lọc và làm lộ trường nhạy cảm. Hãy áp dụng authorization trước khi tạo view model.
- **Tính lại giá trị trong renderer để “đảm bảo an toàn”.** Việc tính lại tạo hai nguồn sự thật. Hãy kiểm tra dữ liệu đã chuẩn hóa ở ranh giới phù hợp.
- **Để mỗi renderer tự chọn quy tắc làm tròn.** Quy tắc tiền tệ thuộc nghiệp vụ; định dạng số và dấu phân cách thuộc trình bày.
- **Đưa chi tiết định dạng vào domain policy.** Policy không nên trả về thẻ HTML hoặc lệnh PDF. Nó nên tạo dữ liệu trung lập.
- **Giả định mọi renderer có cùng khả năng.** Nếu một backend không hỗ trợ trường bắt buộc, hãy biểu diễn capability hoặc báo lỗi rõ ràng; không âm thầm thay đổi nghiệp vụ.

## 13. Tự kiểm tra

**Tình huống A:** **HtmlInvoiceRenderer** và **PdfInvoiceRenderer** đều tính thuế 10% trước khi tạo đầu ra. Khi thuế đổi thành 12%, nên sửa ở đâu?

**Gợi ý:** Quy tắc thuế nên nằm trong domain policy hoặc domain service. Renderer nhận số thuế đã tính và chỉ định dạng nó.

**Tình huống B:** PDF cần chia hóa đơn thành nhiều trang, còn HTML hiển thị trên một trang cuộn. Có phải logic chia trang phải chuyển ra domain service không?

**Gợi ý:** Không. Chia trang theo kích thước giấy là chi tiết trình bày của PDF. Domain service chỉ cần cung cấp dữ liệu nghiệp vụ đầy đủ và nhất quán.

**Tình huống C:** Người dùng không có quyền xem giá vốn. HTML ẩn cột đó nhưng PDF vẫn hiển thị. Lỗi thuộc đâu?

**Gợi ý:** Đây là lỗi authorization hoặc chuẩn bị dữ liệu nghiệp vụ, không nên để từng renderer tự quyết định. Hãy lọc hoặc tạo view model theo quyền trước khi gọi implementor.

**Tình huống D:** Thêm **CsvInvoiceRenderer** buộc nhóm sao chép hàm tính chiết khấu từ PDF. Dấu hiệu thiết kế nào đang xuất hiện?

**Gợi ý:** Business logic đang bị giữ trong ConcreteImplementor. Tách chính sách chiết khấu thành một nguồn dùng chung và để CSV chỉ chuyển **InvoiceView** thành CSV.

**Tình huống E:** PDF renderer cần đổi màu hex sang mã màu riêng của thư viện. Có nên chuyển việc này vào domain policy không?

**Gợi ý:** Không. Đây là chuyển đổi kỹ thuật phụ thuộc backend, nên thuộc PdfRenderer hoặc adapter của thư viện PDF.

Khi dùng Bridge, hãy giữ cho mỗi ConcreteImplementor thực hiện cùng một ý nghĩa hợp đồng bằng cách riêng của backend. Các quyết định về quyền, điều kiện, tính toán và trạng thái nghiệp vụ cần được thực hiện ở domain hoặc phía abstraction trước khi ủy quyền. Khi mọi renderer nhận cùng một mô hình kết quả đã chuẩn hóa, thêm hoặc thay backend sẽ không làm thay đổi quy tắc nghiệp vụ.
