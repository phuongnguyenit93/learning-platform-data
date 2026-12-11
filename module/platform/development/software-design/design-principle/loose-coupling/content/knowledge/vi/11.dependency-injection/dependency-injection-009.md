# Đánh giá constructor có quá nhiều phụ thuộc như tín hiệu thiết kế

## Mục tiêu

Constructor injection làm các phụ thuộc bắt buộc của một đối tượng hiện rõ ngay khi tạo đối tượng. Điều này giúp người đọc biết lớp cần cộng tác với những thành phần nào, cấu hình chúng ở đâu và thay thế chúng ra sao khi kiểm thử. Tuy nhiên, khi constructor nhận quá nhiều phụ thuộc, đó có thể là dấu hiệu lớp đang gánh nhiều trách nhiệm, biết quá nhiều chi tiết hoặc điều phối một quy trình quá rộng.

Số lượng tham số không phải quy tắc máy móc. Một use case điều phối nhiều bước nghiệp vụ có thể cần nhiều cổng cộng tác độc lập; ngược lại, một lớp chỉ có ba phụ thuộc vẫn có thể có thiết kế kém nếu chúng làm lộ trạng thái nội bộ hoặc buộc lớp hiểu những chính sách không thuộc trách nhiệm của nó.

Trong thiết kế liên kết lỏng, cần xem constructor như một **tín hiệu để điều tra cấu trúc trách nhiệm và đồ thị phụ thuộc**. Hãy quan sát các phụ thuộc được dùng ở đâu, có cụm nào luôn đi cùng nhau, lớp có lý do thay đổi nào, và bên sử dụng có cần biết tất cả các chi tiết đó hay không.

Sau bài học, bạn có thể:

- Giải thích vai trò của constructor injection và ý nghĩa của danh sách phụ thuộc.
- Nhận diện constructor dài như một tín hiệu có thể cho thấy lớp có nhiều trách nhiệm.
- Phân tích cách các phụ thuộc được sử dụng thay vì chỉ đếm tham số.
- Phân biệt một orchestrator hợp lệ với một lớp ôm quá nhiều chính sách.
- Chọn cách tái cấu trúc phù hợp mà không che giấu phụ thuộc bằng service locator hoặc một object gom tùy tiện.
- Kiểm tra thiết kế sau tái cấu trúc bằng unit test, contract test và kịch bản thay đổi.

## 1. Constructor cho biết đối tượng cần gì để thực hiện trách nhiệm

Một constructor thể hiện những cộng tác viên cần có để đối tượng hoạt động đúng. Với constructor injection, các phụ thuộc bắt buộc được truyền vào lúc tạo đối tượng và thường được lưu trong trường bất biến.

~~~java
final class InvoiceService {
    private final InvoiceRepository invoices;
    private final TaxCalculator taxes;
    private final PdfRenderer renderer;

    InvoiceService(
        InvoiceRepository invoices,
        TaxCalculator taxes,
        PdfRenderer renderer
    ) {
        this.invoices = invoices;
        this.taxes = taxes;
        this.renderer = renderer;
    }
}
~~~

Chữ ký này cho biết InvoiceService cần lưu hóa đơn, tính thuế và tạo PDF. Danh sách phụ thuộc giúp người đọc hình dung trách nhiệm của lớp và giúp test cung cấp các cộng tác viên thay thế.

Constructor injection còn có một số lợi ích:

- Phụ thuộc bắt buộc được cung cấp ngay khi tạo đối tượng.
- Đối tượng không tồn tại ở trạng thái thiếu cộng tác viên cần thiết.
- Phụ thuộc có thể được khai báo bất biến sau khi khởi tạo.
- Đồ thị phụ thuộc được nhìn thấy rõ tại composition root.
- Unit test có thể truyền fake hoặc stub phù hợp.

Nếu constructor có nhiều tham số, câu hỏi đầu tiên không phải là “bao nhiêu là quá nhiều?” mà là “vì sao một đối tượng cần biết từng thành phần này?”. Câu trả lời cần bắt đầu từ trách nhiệm và cách sử dụng thực tế.

## 2. Số lượng phụ thuộc là tín hiệu, không phải ngưỡng cứng

Không có một con số phổ quát để xác định constructor tốt hay xấu. Năm phụ thuộc có thể hợp lý với một use case điều phối nhiều cổng độc lập; ba phụ thuộc có thể đã quá nhiều nếu một lớp chỉ cần một phần nhỏ của mỗi dịch vụ lớn.

Số lượng phụ thuộc nên được xem cùng với các dấu hiệu khác:

| Dấu hiệu | Câu hỏi cần kiểm tra |
|---|---|
| Constructor có nhiều tham số | Lớp có đang phối hợp quá nhiều khả năng khác nhau không? |
| Nhiều phụ thuộc chỉ dùng trong một số phương thức | Các phương thức có thuộc những trách nhiệm riêng không? |
| Một số phụ thuộc luôn được gọi cùng nhau | Chúng có tạo thành một khả năng hoặc chính sách có chủ sở hữu riêng không? |
| Phụ thuộc có API rất rộng | Lớp có biết nhiều hơn nhu cầu thực tế không? |
| Test phải dựng nhiều mock | Lớp có quá nhiều cộng tác viên hoặc test đang kiểm tra chi tiết nội bộ không? |
| Constructor thường xuyên thay đổi | Các trách nhiệm hoặc nguồn thay đổi có đang bị gom vào một lớp không? |
| Nhiều tham số cấu hình tùy chọn | Cấu hình và hành vi có thể thuộc một đối tượng riêng hoặc một implementation khác không? |

Một constructor dài là lý do để xem xét sâu hơn. Không nên tự động tách lớp chỉ để giảm số tham số, bởi việc tách có thể tạo thêm abstraction, chuyển tiếp lời gọi và chi phí điều phối mà không giảm sự phụ thuộc thực tế.

## 3. Tìm hiểu cách các phụ thuộc được sử dụng

Cách hữu ích nhất để đánh giá constructor là lập bản đồ giữa phương thức và phụ thuộc. Hãy xem phụ thuộc nào được dùng trong từng thao tác.

Ví dụ, một lớp quản lý đơn hàng:

~~~java
final class OrderManager {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final TaxCalculator taxes;
    private final EmailSender email;
    private final PdfRenderer pdf;
    private final AuditLog audit;

    OrderManager(
        OrderRepository orders,
        CustomerRepository customers,
        InventoryPort inventory,
        PaymentPort payments,
        TaxCalculator taxes,
        EmailSender email,
        PdfRenderer pdf,
        AuditLog audit
    ) {
        this.orders = orders;
        this.customers = customers;
        this.inventory = inventory;
        this.payments = payments;
        this.taxes = taxes;
        this.email = email;
        this.pdf = pdf;
        this.audit = audit;
    }

    Order placeOrder(OrderDraft draft) {
        // đọc khách hàng, tính thuế, giữ hàng, thu tiền,
        // lưu đơn, ghi audit và gửi xác nhận
        return null;
    }

    Invoice createInvoice(OrderId id) {
        // đọc đơn, tính thuế, dựng PDF
        return null;
    }

    void resendConfirmation(OrderId id) {
        // đọc đơn, đọc khách hàng và gửi email
    }
}
~~~

Danh sách phụ thuộc cho thấy lớp đang biết về đơn hàng, khách hàng, kho, thanh toán, thuế, email, PDF và audit. Nhưng chỉ nhìn constructor chưa đủ để kết luận lớp sai. Hãy lập bảng sử dụng:

| Phương thức | Phụ thuộc được dùng | Nhận xét ban đầu |
|---|---|---|
| placeOrder | orders, customers, inventory, payments, taxes, email, audit | Điều phối nhiều bước trong use case |
| createInvoice | orders, taxes, pdf, audit | Có thể là trách nhiệm lập hóa đơn |
| resendConfirmation | orders, customers, email, audit | Có thể là trách nhiệm thông báo |

Nếu các phương thức sử dụng những cụm phụ thuộc tách biệt và có lý do thay đổi khác nhau, lớp có thể đang gom nhiều trách nhiệm. Nếu một phương thức điều phối toàn bộ các cộng tác viên trong một quy trình thống nhất, số phụ thuộc lớn có thể phản ánh đúng độ phức tạp của use case.

Hãy phân biệt hai tình huống:

- **Nhiều phương thức, nhiều cụm phụ thuộc độc lập:** dấu hiệu mạnh cho thấy có thể tách trách nhiệm.
- **Một use case điều phối nhiều cộng tác viên:** có thể là orchestrator hợp lệ, nhưng cần kiểm tra xem nó có đang sở hữu quy tắc nội bộ của các thành phần hay chỉ điều phối chúng.

## 4. Nhận diện các cụm phụ thuộc có lý do thay đổi liên quan

Các phụ thuộc có thể được nhóm theo trách nhiệm mà chúng hỗ trợ. Ví dụ:

- OrderRepository và CustomerRepository có thể hỗ trợ truy xuất dữ liệu cho một quy trình.
- InventoryPort và PaymentPort là các cổng cộng tác với hệ thống bên ngoài.
- TaxCalculator và InvoicePolicy có thể cùng tham gia chính sách lập hóa đơn.
- PdfRenderer và EmailSender là các cơ chế trình bày hoặc phân phối nội dung.
- AuditLog ghi nhận các hành động theo một hợp đồng kiểm toán.

Không nên gom các phụ thuộc chỉ vì chúng nằm cạnh nhau trong constructor. Hãy xem xét:

1. Chúng có luôn được sử dụng cùng nhau không?
2. Chúng có phục vụ cùng một chính sách nghiệp vụ không?
3. Chúng có cùng một chủ sở hữu hoặc cùng thay đổi theo một quyết định không?
4. Chúng có một hợp đồng cộng tác ổn định có thể được đặt tên rõ ràng không?
5. Việc gom chúng có tạo ra một trách nhiệm có ý nghĩa hay chỉ che giấu số lượng phụ thuộc?

Ví dụ, TaxCalculator và PdfRenderer đều được dùng khi tạo hóa đơn, nhưng có lý do thay đổi khác nhau. Thuế thay đổi theo quy định pháp lý; renderer có thể đổi thư viện PDF. Không nên gom chúng vào một InvoiceHelper chỉ vì chúng xuất hiện trong cùng phương thức. Có thể một use case CreateInvoiceService điều phối cả hai, trong khi mỗi chính sách và adapter vẫn có hợp đồng riêng.

## 5. Ví dụ tái cấu trúc một lớp có nhiều trách nhiệm

Giả sử OrderManager thực hiện ba nhóm việc: đặt hàng, lập hóa đơn và gửi lại thông báo. Có thể tách theo mục đích:

~~~java
final class PlaceOrderService {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final TaxCalculator taxes;
    private final NotificationPort notifications;
    private final AuditLog audit;

    PlaceOrderService(
        OrderRepository orders,
        CustomerRepository customers,
        InventoryPort inventory,
        PaymentPort payments,
        TaxCalculator taxes,
        NotificationPort notifications,
        AuditLog audit
    ) {
        this.orders = orders;
        this.customers = customers;
        this.inventory = inventory;
        this.payments = payments;
        this.taxes = taxes;
        this.notifications = notifications;
        this.audit = audit;
    }

    Order place(OrderDraft draft) {
        // Điều phối chính sách và các cổng cộng tác của use case
        return null;
    }
}
~~~

~~~java
final class CreateInvoiceService {
    private final OrderRepository orders;
    private final TaxCalculator taxes;
    private final InvoiceRenderer renderer;
    private final AuditLog audit;

    CreateInvoiceService(
        OrderRepository orders,
        TaxCalculator taxes,
        InvoiceRenderer renderer,
        AuditLog audit
    ) {
        this.orders = orders;
        this.taxes = taxes;
        this.renderer = renderer;
        this.audit = audit;
    }

    InvoiceDocument create(OrderId id) {
        // Tạo hóa đơn theo hợp đồng và chính sách
        return null;
    }
}
~~~

~~~java
final class ResendOrderConfirmation {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final NotificationPort notifications;
    private final AuditLog audit;

    ResendOrderConfirmation(
        OrderRepository orders,
        CustomerRepository customers,
        NotificationPort notifications,
        AuditLog audit
    ) {
        this.orders = orders;
        this.customers = customers;
        this.notifications = notifications;
        this.audit = audit;
    }

    void resend(OrderId id) {
        // Tải dữ liệu cần thiết và yêu cầu gửi xác nhận
    }
}
~~~

Sau khi tách, mỗi lớp có thể vẫn có vài phụ thuộc. Mục tiêu là làm cho mỗi danh sách phụ thuộc phản ánh một trách nhiệm có ý nghĩa. Việc OrderRepository hoặc AuditLog xuất hiện ở nhiều use case không tự động là vấn đề; các use case có thể cùng cần những hợp đồng ổn định đó.

Cần tránh sao chép cùng một quy tắc nghiệp vụ vào ba lớp. Tách trách nhiệm không có nghĩa sao chép logic. Quy tắc nên được đặt tại thành phần sở hữu nó và các use case phối hợp qua hợp đồng.

## 6. Phân biệt orchestrator hợp lệ với lớp ôm quá nhiều chính sách

Một orchestrator có thể cần nhiều phụ thuộc vì nhiệm vụ của nó là phối hợp một quy trình xuyên suốt. Ví dụ, PlaceOrderService có thể gọi kho, thanh toán, lưu đơn và thông báo. Điều này không tự động vi phạm nguyên tắc trách nhiệm đơn lẻ.

Một orchestrator có xu hướng hợp lý khi:

- Nó điều phối trình tự và kết quả giữa các cộng tác viên.
- Quy tắc nội bộ thuộc về các thành phần chuyên trách.
- Nó không sửa trực tiếp trạng thái nội bộ của các cộng tác viên.
- Các phụ thuộc được biểu diễn bằng hợp đồng nhỏ, rõ nghĩa.
- Mục đích của use case có thể mô tả trong một câu.
- Thay đổi quy trình có thể tập trung ở nơi điều phối.

Một lớp có xu hướng ôm quá nhiều trách nhiệm khi:

- Nó tự tính thuế, tự quyết định giữ hàng, tự ánh xạ lỗi nhà cung cấp và tự dựng nội dung email.
- Nó truy cập trực tiếp bảng hoặc entity nội bộ của nhiều module.
- Mỗi nhóm phương thức thay đổi vì một chính sách hoặc chủ sở hữu khác nhau.
- Nó chứa nhiều nhánh cấu hình và cờ điều khiển cho các hành vi không liên quan.
- Thay đổi một chi tiết kỹ thuật buộc phải sửa logic của các luồng nghiệp vụ khác.

Vì vậy, không nên chỉ đếm constructor parameters. Hãy xem lớp có **điều phối** hay **sở hữu** các quy tắc mà những phụ thuộc đại diện.

## 7. Không che giấu constructor dài bằng một object gom phụ thuộc tùy tiện

Một cách phản ứng phổ biến là tạo một lớp Dependencies hoặc ApplicationContext chứa mọi dịch vụ rồi truyền một tham số duy nhất:

~~~java
final class OrderManager {
    private final OrderDependencies dependencies;

    OrderManager(OrderDependencies dependencies) {
        this.dependencies = dependencies;
    }
}
~~~

Cách này làm constructor ngắn hơn về mặt cú pháp, nhưng không nhất thiết làm đồ thị phụ thuộc nhỏ hơn. Nếu OrderDependencies chứa tám dịch vụ, lớp vẫn phụ thuộc vào tám dịch vụ đó. Thậm chí, danh sách phụ thuộc trở nên khó nhìn thấy hơn.

Một object gom phụ thuộc có thể phù hợp khi nó biểu diễn một nhóm cấu hình hoặc cộng tác viên có trách nhiệm rõ, được nhiều consumer dùng như một hợp đồng có ý nghĩa. Nó không phù hợp khi chỉ là túi chứa các tham chiếu để né constructor dài.

Hãy tự hỏi:

- Nhóm phụ thuộc có tên và mục đích nghiệp vụ hoặc kỹ thuật rõ không?
- Consumer có thực sự cần toàn bộ nhóm đó không?
- Nhóm có vòng đời và cấu hình chung không?
- Nếu thêm một phụ thuộc vào nhóm, mọi consumer có bị ảnh hưởng không?
- Lớp có truy cập mọi trường trong object gom hay chỉ dùng một phần?

Nếu mỗi lớp chỉ dùng một phần khác nhau, object gom có thể đang che giấu vi phạm Interface Segregation Principle và làm giảm khả năng quan sát phụ thuộc.

## 8. Tránh Service Locator và phụ thuộc ẩn

Service locator thường cho phép lớp lấy cộng tác viên từ một registry hoặc container toàn cục:

~~~java
final class OrderService {
    Order place(OrderDraft draft) {
        PaymentPort payments =
            ServiceLocator.get(PaymentPort.class);

        OrderRepository orders =
            ServiceLocator.get(OrderRepository.class);

        // ...
        return null;
    }
}
~~~

Constructor trông ngắn, nhưng các phụ thuộc không còn thể hiện trong chữ ký. Người đọc phải tìm trong thân phương thức hoặc cấu hình toàn cục để biết lớp cần gì. Test cũng phải thiết lập registry và trạng thái chung.

Constructor injection giữ phụ thuộc tường minh:

~~~java
final class OrderService {
    private final PaymentPort payments;
    private final OrderRepository orders;

    OrderService(PaymentPort payments, OrderRepository orders) {
        this.payments = payments;
        this.orders = orders;
    }
}
~~~

Service locator có thể hữu ích trong một số framework hoặc ranh giới tích hợp cụ thể, nhưng không nên dùng chỉ để làm constructor ngắn. Một constructor dài nhưng minh bạch thường cung cấp thông tin kiến trúc tốt hơn một constructor ngắn che giấu các phụ thuộc.

## 9. Chọn cách tái cấu trúc theo nguyên nhân

Không phải mọi constructor dài đều cần cùng một cách sửa. Hãy chọn biện pháp theo vấn đề quan sát được.

| Nguyên nhân | Biện pháp có thể phù hợp | Cần kiểm tra |
|---|---|---|
| Lớp có nhiều nhóm phương thức và lý do thay đổi độc lập | Tách thành các service/use case theo trách nhiệm | Logic và quyền sở hữu có được đặt đúng nơi không? |
| Nhiều phụ thuộc luôn phối hợp cho một khả năng riêng | Tạo collaborator có hợp đồng và trách nhiệm rõ | Collaborator có sở hữu hành vi hay chỉ gom tham chiếu? |
| Lớp biết API của SDK hoặc framework | Đặt port và adapter tại ranh giới | Kiểu riêng của nhà cung cấp có còn rò rỉ không? |
| Interface quá rộng | Tách interface theo vai trò consumer | Mỗi hợp đồng có ngữ nghĩa nhất quán không? |
| Phụ thuộc chỉ là cấu hình bất biến | Gom thành configuration/value object phù hợp | Có trộn cấu hình với service có hành vi không? |
| Phụ thuộc chỉ cần trong một thao tác | Xem xét tách thao tác hoặc truyền cộng tác viên ở ranh giới phù hợp | Vòng đời và trách nhiệm có rõ không? |
| Nhiều phụ thuộc do lớp điều phối một quy trình dài | Giữ orchestrator hoặc tách workflow thành các bước có ý nghĩa | Luồng điều phối có còn dễ hiểu và kiểm thử không? |

Không nên chuyển phụ thuộc thành tham số phương thức chỉ để giảm constructor nếu đối tượng cần chúng trong mọi thao tác hoặc nếu điều đó làm hợp đồng phương thức trở nên khó dùng. Ngược lại, nếu một collaborator chỉ cần trong một thao tác hiếm và không thuộc trạng thái lâu dài của đối tượng, truyền nó vào thao tác có thể hợp lý.

## 10. Phân biệt phụ thuộc dịch vụ với dữ liệu cấu hình

Constructor thường nhận cả collaborator có hành vi lẫn dữ liệu cấu hình. Hai loại này có vòng đời và cách thay đổi khác nhau.

Ví dụ:

~~~java
final class ReportService {
    ReportService(
        ReportRepository repository,
        PdfRenderer renderer,
        String outputDirectory,
        int maxRows,
        boolean includeInternalNotes
    ) {
        // ...
    }
}
~~~

ReportRepository và PdfRenderer là các cộng tác viên có hành vi. outputDirectory, maxRows và includeInternalNotes là cấu hình. Có thể nhóm cấu hình thành kiểu có tên:

~~~java
record ReportOptions(
    Path outputDirectory,
    int maxRows,
    boolean includeInternalNotes
) {}
~~~

~~~java
final class ReportService {
    private final ReportRepository repository;
    private final PdfRenderer renderer;
    private final ReportOptions options;

    ReportService(
        ReportRepository repository,
        PdfRenderer renderer,
        ReportOptions options
    ) {
        this.repository = repository;
        this.renderer = renderer;
        this.options = options;
    }
}
~~~

Việc gom cấu hình giúp tên và quy tắc xác thực rõ hơn. Nhưng nếu ReportOptions chứa cả repository, renderer, logger và các dịch vụ khác, nó đã trở thành object gom phụ thuộc chứ không còn là cấu hình.

Cần phân biệt tham số constructor với tham số của thao tác. Một ReportRequest do người dùng cung cấp thường là dữ liệu đầu vào của từng lần gọi, không phải phụ thuộc lâu dài của đối tượng. Không nên lưu request vào constructor chỉ để giảm số tham số phương thức.

## 11. Đánh giá bằng kiểm thử và khả năng thay đổi

Constructor dài có thể khiến test phải tạo nhiều fake hoặc mock. Đây là một tín hiệu hữu ích, nhưng không phải bằng chứng tuyệt đối rằng lớp cần tách. Test có thể đang kiểm tra quá nhiều chi tiết nội bộ, hoặc lớp thực sự là một use case điều phối có nhiều cộng tác viên.

Hãy đánh giá:

- Có thể kiểm thử chính sách của lớp mà không khởi tạo cơ sở dữ liệu, mạng hoặc SDK thật không?
- Các fake có đại diện cho hợp đồng mà consumer cần không?
- Một thay đổi ở adapter có buộc unit test của chính sách phải sửa không?
- Test có phải xác nhận thứ tự gọi quá chi tiết, thay vì kết quả nghiệp vụ không?
- Các nhóm phương thức có thể kiểm thử độc lập sau khi tách không?
- Việc tách có làm tăng số mock và phối hợp giữa lớp mà không giảm rủi ro không?

Một số loại kiểm thử:

- **Unit test:** kiểm tra quy tắc của từng chính sách hoặc use case bằng fake tại ranh giới.
- **Contract test:** xác nhận adapter đáp ứng hợp đồng mà consumer phụ thuộc.
- **Integration test:** kiểm tra các adapter với cơ sở dữ liệu, broker hoặc nhà cung cấp.
- **Architecture test:** ngăn module nghiệp vụ phụ thuộc vào SDK hoặc lớp hạ tầng không được phép.

Sau tái cấu trúc, hãy chạy lại kịch bản thay đổi đại diện. Ví dụ, đổi PdfRenderer không nên làm test tính thuế phải sửa; thay adapter thanh toán không nên buộc PlaceOrderService biết mã lỗi của nhà cung cấp.

## 12. Quy trình chẩn đoán constructor dài

Có thể dùng quy trình sau trong một lần review:

1. **Đếm và phân loại:** đánh dấu từng tham số là collaborator, cấu hình hay dữ liệu.
2. **Lập bản đồ sử dụng:** ghi phương thức nào dùng phụ thuộc nào.
3. **Tìm cụm:** nhóm phụ thuộc được dùng cùng nhau hoặc cùng phục vụ một chính sách.
4. **Xác định lý do thay đổi:** tìm chủ sở hữu và tác nhân có thể làm từng nhóm thay đổi.
5. **Kiểm tra mức hiểu biết:** lớp có cần biết chi tiết triển khai của từng collaborator không?
6. **Đánh giá vai trò điều phối:** lớp đang phối hợp bước hay đang tự sở hữu nhiều quy tắc?
7. **Chọn cách sửa nhỏ nhất có ích:** tách trách nhiệm, tạo port, thu hẹp interface hoặc nhóm cấu hình.
8. **Kiểm tra tính minh bạch:** tránh service locator và object gom tham chiếu tùy tiện.
9. **Kiểm thử hợp đồng và hành vi:** xác nhận consumer không còn phụ thuộc vào chi tiết đã được cách ly.
10. **Đánh giá lại:** số tham số có thể giảm, nhưng quan trọng hơn là mỗi phụ thuộc còn lại có lý do rõ ràng.

Một bảng review ngắn:

| Câu hỏi | Kết quả mong đợi |
|---|---|
| Mỗi phụ thuộc phục vụ trách nhiệm nào? | Có thể giải thích ngắn gọn |
| Các phương thức dùng các cụm phụ thuộc có tách biệt không? | Nếu có, xem xét tách trách nhiệm |
| Lớp có sở hữu nhiều chính sách độc lập không? | Mỗi chính sách có nơi sở hữu rõ |
| Có phụ thuộc nào chỉ là chi tiết hạ tầng? | Được cô lập qua port/adapter khi cần |
| Object gom có mục đích riêng không? | Không chỉ che số lượng phụ thuộc |
| Có thể thay fake trong test không? | Consumer được kiểm tra độc lập tại ranh giới |
| Constructor còn dài nhưng minh bạch không? | Có thể chấp nhận nếu phản ánh đúng vai trò điều phối |

## 13. Những sai lầm thường gặp

**Đặt giới hạn cứng cho số tham số.** Một con số cố định bỏ qua trách nhiệm và cách sử dụng. Hãy coi constructor dài là tín hiệu để điều tra.

**Tách lớp chỉ để giảm số tham số.** Nếu lớp mới chỉ chuyển tiếp lời gọi, đồ thị phụ thuộc có thể phức tạp hơn mà trách nhiệm không rõ hơn.

**Gom mọi phụ thuộc vào một Context hoặc Dependencies object.** Cách này có thể che giấu phụ thuộc và khiến lớp truy cập những dịch vụ không cần thiết.

**Dùng Service Locator để làm constructor ngắn.** Phụ thuộc trở thành ẩn và khó kiểm thử, khó hiểu hơn.

**Coi mọi orchestrator nhiều phụ thuộc là vi phạm SRP.** Điều phối một use case có thể là một trách nhiệm thống nhất. Hãy kiểm tra nó có sở hữu các quy tắc chuyên biệt hay không.

**Tạo facade chỉ gom các dịch vụ.** Một facade hữu ích khi nó cung cấp một khả năng có ý nghĩa và quản lý cộng tác. Một lớp chỉ chứa các trường rồi chuyển tiếp mọi lời gọi không giải quyết nguyên nhân.

**Chỉ nhìn số lượng mock trong test.** Test nhiều mock có thể báo hiệu lớp có nhiều cộng tác viên, nhưng cần xem test có đang mô phỏng chi tiết nội bộ quá mức hay không.

**Xóa phụ thuộc bắt buộc khỏi constructor.** Nếu đối tượng cần một cộng tác viên để hoạt động đúng, giữ nó tường minh trong constructor giúp ngăn trạng thái không hợp lệ.

## Kết luận

Constructor có nhiều phụ thuộc là tín hiệu để xem xét trách nhiệm, cụm cộng tác và mức độ hiểu biết của một lớp. Hãy phân tích nơi từng phụ thuộc được sử dụng, xác định các nhóm có lý do thay đổi liên quan và phân biệt việc điều phối một use case với việc sở hữu nhiều chính sách độc lập. Tách lớp, thu hẹp interface hoặc nhóm cấu hình chỉ khi chúng tạo ra ranh giới có ý nghĩa. Giữ phụ thuộc bắt buộc tường minh bằng constructor injection và kiểm chứng kết quả bằng kiểm thử ranh giới. Mục tiêu là danh sách phụ thuộc phản ánh đúng trách nhiệm và giúp thay đổi được khoanh vùng, không phải đạt một con số tham số cố định.
