# Nhận diện lớp quá lớn (Large Class) qua trách nhiệm và lý do thay đổi

Một lớp có 1.000 dòng mã chưa chắc mắc *Large Class*. Ngược lại, một lớp chỉ 150 dòng nhưng đồng thời quyết định chính sách giá, gọi cổng thanh toán, định dạng email và tạo báo cáo doanh thu vẫn có thể là vấn đề nghiêm trọng. Điều cần chẩn đoán không đơn thuần là **kích thước lớp**, mà là: **lớp đang gánh bao nhiêu trách nhiệm có thể thay đổi độc lập và việc kết hợp chúng gây ra rủi ro bảo trì nào?**

Trong chương **Lớp quá lớn** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, bài học này hướng dẫn cách nhận diện **Large Class** bằng ngữ cảnh nghiệp vụ, luồng sử dụng, lịch sử thay đổi và các chỉ số hỗ trợ. Cách nhìn này cũng giúp phân biệt Large Class với các dấu hiệu liên quan như **Long Method, Duplicate Code, Feature Envy và Shotgun Surgery**; từ đó chọn refactoring có căn cứ thay vì tách lớp chỉ vì số dòng vượt một ngưỡng tùy ý.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Giải thích Large Class là một **dấu hiệu thiết kế cần điều tra**, không phải lỗi có thể kết luận chỉ bằng kích thước.
- Nhìn vào phương thức, dữ liệu và dependency để nhận diện những **cụm trách nhiệm khác nhau** trong cùng một lớp.
- Phân tích **lý do thay đổi**: ai yêu cầu thay đổi, quy tắc nào đổi, phần nào của lớp buộc sửa và phần nào chịu nguy cơ ảnh hưởng ngoài ý muốn.
- Phân biệt một lớp quá tải với một **đối tượng điều phối use case**, **aggregate có bất biến chung**, hoặc lớp được sinh tự động có kích thước lớn nhưng có mục đích rõ.
- Thu thập bằng chứng từ caller, test, lịch sử Git, change coupling, số dependency, LCOM và độ phức tạp; hiểu giới hạn của từng chỉ số.
- Đề xuất các bước `Extract Class`, `Move Function/Method`, `Extract Function` hoặc chia theo policy/use case với test bảo vệ hành vi, giao dịch và hợp đồng hiện có.

## 2. Large Class là gì?

**Large Class** là tên một code smell khi một lớp đã tích lũy quá nhiều dữ liệu, phương thức hoặc hành vi, thường khiến nó trở nên khó hiểu, khó kiểm thử, có nhiều lý do thay đổi hoặc tạo coupling không cần thiết. “Lớn” có thể xuất hiện ở nhiều chiều:

| Chiều quan sát | Dấu hiệu ban đầu | Câu hỏi quan trọng hơn |
| --- | --- | --- |
| **Kích thước** | Nhiều dòng, nhiều phương thức, nhiều thuộc tính | Những phần đó có phục vụ cùng một trách nhiệm không? |
| **Độ bao phủ nghiệp vụ** | Một lớp xử lý giá, thanh toán, kho và email | Những quy tắc ấy có thay đổi vì các yêu cầu độc lập không? |
| **Dữ liệu sử dụng** | Nhóm phương thức A chỉ dùng thuộc tính A; nhóm B chỉ dùng thuộc tính B | Các nhóm có quan hệ bất biến nào buộc chúng ở cùng lớp không? |
| **Phụ thuộc bên ngoài** | Import nhiều gateway, repository, client | Dependency là cộng tác cần thiết hay chi tiết triển khai đang rò rỉ? |
| **Tác động khi sửa** | Một thay đổi nhỏ khiến nhiều test không liên quan phải dựng lại | Có cách làm rõ ranh giới trách nhiệm và vùng ảnh hưởng không? |
| **Độ khó nhận thức** | Đọc một use case phải lướt qua nhiều chức năng khác | Có thể giải thích vai trò lớp bằng một ý rõ ràng không? |

Một lớp có thể lớn vì có nhiều dữ liệu hợp lệ, vì chứa một thuật toán phức tạp nhưng gắn kết, hoặc vì code sinh tự động. Những trường hợp đó cần đánh giá riêng. Không có quy tắc phổ quát “trên N dòng hoặc M phương thức thì phải tách”.

### 2.1. Trách nhiệm không đồng nghĩa với phương thức

Một trách nhiệm là **một vai trò hoặc lý do nghiệp vụ khiến thành phần cần thay đổi**. Nhiều phương thức có thể cùng phục vụ một trách nhiệm: ví dụ một đối tượng `ShoppingCart` có `addItem`, `removeItem`, `changeQuantity` và `calculateSubtotal` để duy trì hành vi và bất biến của giỏ hàng.

Ngược lại, một phương thức `processOrder` duy nhất có thể chứa nhiều trách nhiệm không liên quan: tính khuyến mãi, truy cập kho, xử lý thanh toán, xuất PDF và gửi chiến dịch marketing.

Vì thế:

- **Nhiều phương thức ≠ nhiều trách nhiệm.**
- **Ít phương thức ≠ một trách nhiệm.**
- **Một lớp có nhiều dependency ≠ tự động là Large Class.**

### 2.2. Single Responsibility Principle và “lý do thay đổi”

Nguyên tắc trách nhiệm đơn nhất (Single Responsibility Principle, SRP) thường được diễn giải là một module/lớp nên có **một lý do thay đổi**. Cách áp dụng hữu ích là hỏi: *“Những nhóm người dùng nghiệp vụ hoặc quy tắc độc lập nào yêu cầu lớp này thay đổi?”*

Ví dụ, chính sách giảm giá do nhóm kinh doanh cập nhật, thời điểm giữ tồn kho do vận hành kho quyết định, giao thức cổng thanh toán do đối tác thay đổi, nội dung email do bộ phận chăm sóc khách hàng quyết định. Nếu mọi thay đổi đó đều đòi sửa trực tiếp cùng một lớp vì lớp chứa chi tiết của tất cả, đây là bằng chứng mạnh hơn số dòng.

Tuy nhiên, không nên hiểu SRP là “mỗi nhóm người dùng phải có một lớp” hoặc “mỗi phương thức tách thành một lớp”. Ranh giới cần phản ánh **khái niệm và bất biến thật trong miền nghiệp vụ**.

## 3. Tình huống xuyên suốt: OrderService tích lũy nhiều công việc

Giả sử trong hệ thống thương mại điện tử, lớp `OrderService` ban đầu chỉ nhận lệnh đặt đơn. Qua nhiều lần phát triển, nhóm thêm tính tổng tiền, gửi email hóa đơn và tạo báo cáo doanh thu ngay trong lớp đó.

Đoạn TypeScript sau **minh họa hình dạng và trách nhiệm**, các interface ngoài như `OrderRepository`, `PaymentGateway` hay `DraftOrder` là hợp đồng giả định của ứng dụng:

~~~typescript
class OrderService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory: InventoryGateway,
    private readonly payments: PaymentGateway,
    private readonly email: EmailGateway,
    private readonly reports: RevenueDataSource
  ) {}

  calculatePayableTotalVnd(draft: DraftOrder): number {
    // Chính sách giảm giá, phí vận chuyển và thuế.
    return draft.itemsSubtotalVnd
      - draft.discountVnd
      + draft.shippingFeeVnd
      + draft.taxVnd;
  }

  async placeOrder(draft: DraftOrder): Promise<OrderId> {
    // Kiểm tra và chốt số tiền của đơn.
    // Giữ tồn kho, thu tiền, lưu đơn; có xử lý lỗi và retry.
    // Phần triển khai chi tiết được lược bỏ trong ví dụ.
    throw new Error("Illustrative method only");
  }

  async emailReceipt(orderId: OrderId): Promise<void> {
    // Chọn mẫu email, dịch nội dung và gửi thông báo.
    throw new Error("Illustrative method only");
  }

  async exportMonthlyRevenue(month: YearMonth): Promise<CsvFile> {
    // Đọc dữ liệu báo cáo và chuyển thành CSV.
    throw new Error("Illustrative method only");
  }
}
~~~

Các `throw` chỉ đánh dấu phần code được lược bỏ, không phải cách triển khai sản xuất. Bài học tập trung vào phân tích trách nhiệm. Ngay cả khi viết đầy đủ, vấn đề cốt lõi không nằm ở số dòng mà ở việc **những thay đổi không cùng lý do đều được thực hiện bên trong `OrderService`**.

### 3.1. Phân tích theo yêu cầu thay đổi

Giả sử nhóm có các yêu cầu sau:

| Ticket / tác nhân yêu cầu | Lý do thay đổi | Vùng thực sự liên quan trong `OrderService` |
| --- | --- | --- |
| Kinh doanh điều chỉnh ngưỡng miễn phí ship | Chính sách tính tiền | `calculatePayableTotalVnd` và luồng chốt giá |
| Vận hành thay thời hạn giữ tồn kho | Quy trình cấp phát kho | Một phần `placeOrder` |
| Đối tác thanh toán bổ sung mã lỗi và quy trình retry | Tích hợp và xử lý thanh toán | Một phần `placeOrder` |
| Chăm sóc khách hàng đổi mẫu email | Nội dung thông báo | `emailReceipt` |
| Tài chính đổi cách nhóm doanh thu trong báo cáo | Quy tắc báo cáo | `exportMonthlyRevenue` |

Nếu các nhóm thay đổi này thường xuyên chạm đến những phương thức và dependency **tách biệt**, ta có giả thuyết: `OrderService` đang trở thành nơi chứa nhiều vai trò độc lập.

Nhưng hãy nhận ra một khác biệt quan trọng: `placeOrder` có thể cần gọi giá, kho, thanh toán và lưu dữ liệu để **điều phối một use case duy nhất**. Việc nó cộng tác với bốn thành phần không đủ để kết luận rằng nó phải bị tách thành bốn service nhỏ. Cần điều tra phần **quyết định chính sách nằm bên trong** mỗi bước và trách nhiệm **điều phối** của lớp.

### 3.2. Sơ đồ nhóm trách nhiệm

~~~mermaid
flowchart TB
    O["OrderService hiện tại"]
    O --> P["Quy tắc báo giá"]
    O --> W["Điều phối đặt đơn"]
    O --> E["Nội dung và gửi email"]
    O --> R["Báo cáo doanh thu"]
    P -. "Kinh doanh đổi chính sách" .-> CP["Yêu cầu A"]
    W -. "Kho / thanh toán đổi hợp đồng" .-> CW["Yêu cầu B"]
    E -. "CSKH đổi mẫu" .-> CE["Yêu cầu C"]
    R -. "Tài chính đổi báo cáo" .-> CR["Yêu cầu D"]
~~~

Sơ đồ cho thấy bốn trục thay đổi khác nhau. **Chưa nên coi đây là kết luận chắc chắn** nếu chưa xem caller, dữ liệu được chia sẻ và các bất biến nghiệp vụ. Đó là bản đồ để đặt câu hỏi.

## 4. Bằng chứng số một: nhiều lý do thay đổi độc lập

Một cách chẩn đoán thực tiễn là lập **ma trận thay đổi – trách nhiệm**. Mỗi cột là một cụm phương thức/hành vi; mỗi hàng là một loại yêu cầu hợp lệ.

| Loại yêu cầu | Báo giá | Đặt đơn | Email | Báo cáo |
| --- | :---: | :---: | :---: | :---: |
| Đổi quy tắc phí | **Sửa** | Kiểm chứng đầu ra | — | Có thể kiểm chứng |
| Đổi quy trình giữ kho | — | **Sửa** | — | — |
| Đổi giao thức thanh toán | — | **Sửa** | — | — |
| Đổi mẫu email | — | — | **Sửa** | — |
| Đổi cách tính báo cáo | — | — | — | **Sửa** |

**Sửa** chỉ những nơi cần chỉnh logic theo yêu cầu; **Kiểm chứng** chỉ các luồng cần test để bảo vệ hành vi. Không đánh đồng “phải chạy test” với “phải sửa mã”.

Nhìn vào ma trận:

- Cụm email và báo cáo gần như có lý do thay đổi độc lập với đặt đơn.
- Quy tắc báo giá và chốt giá có quan hệ nghiệp vụ, nên việc dùng chung chính sách có thể là chủ đích.
- Luồng đặt đơn có thể là nơi orchestration đúng; vấn đề chủ yếu là **nó có tự sở hữu logic kho/thanh toán hay chỉ gọi hợp đồng của chúng**.

### 4.1. “Ai yêu cầu đổi?” là đầu mối, không phải quy tắc tuyệt đối

Nói “một lớp chỉ được thay vì một actor” là cách nghĩ dễ nhớ nhưng có thể bị áp dụng máy móc. Ví dụ, cùng nhóm kinh doanh có thể yêu cầu đổi hai chính sách độc lập. Ngược lại, nhiều nhóm vận hành có thể cùng thay một **bất biến đặt đơn**.

Hãy hỏi chính xác hơn:

> “Nếu quy tắc X thay đổi mà quy tắc Y giữ nguyên, lớp có cần sửa ở vùng hoàn toàn không liên quan đến X không? Nếu có, sự phụ thuộc đó có lý do nghiệp vụ thật hay chỉ xuất phát từ cách gom code?”

Lịch sử commit giúp tìm dấu hiệu, nhưng chưa thay cho phân tích hợp đồng và dữ liệu.

### 4.2. Những câu hỏi không thể trả lời chỉ từ mã tĩnh

- Quy tắc giảm giá và phí vận chuyển có phải **cùng một chính sách chốt giá** không?
- Email xác nhận có phải là bước bắt buộc để đặt đơn thành công, hay chỉ là tác động phụ bất đồng bộ?
- Báo cáo doanh thu có truy cập dữ liệu đơn hiện tại hay cần snapshot tại thời điểm thanh toán?
- Khi thanh toán thành công nhưng lưu đơn thất bại, ai chịu trách nhiệm hồi phục?
- Những vùng code trông độc lập có cùng giữ một bất biến quan trọng không?

Trả lời các câu này giúp tránh tách lớp làm hỏng tính nhất quán của hệ thống.

## 5. Bằng chứng số hai: các cụm phương thức và dữ liệu ít liên quan

Một lớp thường đáng điều tra khi các phương thức của nó sử dụng các **nhóm trạng thái hoặc dependency khác nhau**.

Ví dụ, tưởng tượng lớp có những thành viên:

~~~text
OrderService
├── pricingRules, taxRules
│   ├── calculatePayableTotalVnd()
│   └── previewQuote()
├── orders, inventory, payments
│   ├── placeOrder()
│   └── cancelOrder()
├── email, templates
│   ├── emailReceipt()
│   └── sendDeliveryNotice()
└── reports, reportFormatter
    ├── exportMonthlyRevenue()
    └── summarizeRevenueByChannel()
~~~

Nếu nhóm giá không dùng dữ liệu email, nhóm email không tham gia bất biến của đặt đơn, và nhóm báo cáo chỉ đọc dữ liệu đã ghi, có thể hình thành **những cụm trách nhiệm** tương đối rõ.

### 5.1. Đọc độ gắn kết (cohesion) thay vì chỉ đếm phương thức

**Cohesion** mô tả mức liên hệ giữa dữ liệu và hành vi trong cùng một thành phần. Để đánh giá thực tế:

1. Liệt kê các phương thức public và trách nhiệm mà caller kỳ vọng.
2. Liệt kê thuộc tính, gateway, repository và trạng thái dùng chung.
3. Đánh dấu phương thức nào thực sự đọc/ghi phần dữ liệu nào.
4. Tìm các nhóm phương thức có chung bất biến và thường thay đổi cùng một lý do.
5. Kiểm tra có mối quan hệ nghiệp vụ bắt buộc giữa các nhóm tưởng như tách biệt hay không.

Ví dụ ma trận đơn giản:

| Phương thức | Pricing rules | Inventory/payment | Email/templates | Reporting |
| --- | :---: | :---: | :---: | :---: |
| `previewQuote` | ✓ | | | |
| `placeOrder` | ✓ | ✓ | | |
| `emailReceipt` | | | ✓ | |
| `exportMonthlyRevenue` | | | | ✓ |

Ma trận này gợi ý email và báo cáo có thể tách khỏi lớp. `placeOrder` giao với pricing và inventory/payment vì nó điều phối một hành động nghiệp vụ liên quan. Đây là **cạnh nối cần phân tích**, không tự động là bằng chứng phải tách.

### 5.2. Đừng tách các phần cùng giữ bất biến

Một đối tượng `ShoppingCart` có thể chứa nhiều phép kiểm tra:

- Không chấp nhận số lượng âm.
- Tổng tiền phản ánh đúng các dòng hàng hiện tại.
- Chỉ áp dụng voucher đủ điều kiện.
- Sản phẩm không được nhân bản trái quy định.

Những phương thức quản lý bất biến này có thể có quan hệ chặt. Nếu tách riêng từng setter, validator và calculator thành nhiều service chỉ để giảm số dòng, hệ thống có thể mất điểm kiểm soát nhất quán. Đánh giá **mối quan hệ bất biến** trước khi tách theo nhóm thuộc tính.

## 6. Bằng chứng số ba: chi phí thay đổi, kiểm thử và phối hợp

Sự tồn tại của nhiều vai trò trong một lớp có thể gây chi phí ở nhiều khâu:

### 6.1. Đọc và chỉnh sửa

Lập trình viên muốn đổi email phải hiểu constructor có cả payment/inventory; người sửa giá phải tránh chạm báo cáo. Những vùng không liên quan gây nhiễu trong lúc đọc và review.

### 6.2. Kiểm thử

Một unit test cho phép tính thuần có thể phải dựng `OrderService` cần database, payment gateway, email client dù test không sử dụng chúng. Nếu buộc mock toàn bộ dependency để gọi một phương thức nhỏ, đó là dấu hiệu **ranh giới kiểm thử chưa phù hợp**.

Tuy nhiên, nhiều dependency trong test của **use case điều phối** có thể hoàn toàn bình thường. Vấn đề là dependency không liên quan xuất hiện trong test của một trách nhiệm khác.

### 6.3. Lịch sử thay đổi và xung đột

Nếu người làm báo cáo và người làm thanh toán thường xuyên sửa cùng lớp, dễ có xung đột merge hoặc review phải kiểm tra vùng mã xa nhau. Một vài xung đột không chứng minh smell, nhưng xu hướng lặp lại có thể tăng độ ưu tiên điều tra.

### 6.4. Rủi ro tác động phụ

Một thay đổi tưởng chỉ sửa mẫu email có thể đụng vào chung trạng thái mutable, chu trình khởi tạo, transaction hoặc exception handling của đặt đơn. Tác động bị khuếch đại nếu ranh giới trách nhiệm không rõ.

### 6.5. Coupling và phụ thuộc triển khai

Một lớp chứa nhiều gateway có thể kéo chi tiết API đối tác vào phần quyết định nghiệp vụ. Khi một đối tác đổi schema, nhiều chức năng khác có thể buộc sửa hoặc bị ảnh hưởng build. Cần phân biệt **phụ thuộc cần thiết để điều phối** với **phụ thuộc sâu vào chi tiết triển khai**.

## 7. Quy trình chẩn đoán từ một yêu cầu thay đổi thực tế

Giả sử ticket nêu:

> “Bộ phận tài chính muốn đổi cách phân loại doanh thu theo kênh bán hàng. Việc này không được thay đổi logic đặt đơn hay số tiền thu từ khách.”

Đây là yêu cầu thuận lợi để chẩn đoán Large Class vì nêu rõ phần phải đổi và phần phải giữ.

### Bước 1: Xác định hành vi và phạm vi

Làm rõ:

- Báo cáo doanh thu đọc dữ liệu đã chốt hay phải tính lại?
- Ngày phân loại là ngày đặt hàng, thanh toán hay hoàn tiền?
- Có cần đổi schema, phép nhóm, quyền truy cập hoặc file xuất?
- Dòng thanh toán và dữ liệu đơn hàng hiện tại phải giữ nguyên thế nào?

### Bước 2: Lần từ điểm vào đến lớp

Theo dấu đường chạy: hành động xuất báo cáo → API/controller → `OrderService.exportMonthlyRevenue` → truy vấn/format CSV. Sau đó kiểm tra các phương thức khác dùng chung state hoặc helper với báo cáo.

### Bước 3: Tìm các lý do thay đổi khác

Lập bảng thay đổi gần đây của `OrderService`: thay chính sách phí, thay API thanh toán, thay email và thay báo cáo. Đừng vội gọi tất cả là “nhiều actor”; hãy xác định **những quy tắc có thể đổi độc lập**.

### Bước 4: Ghi bằng chứng và giả thuyết

| Mục | Ví dụ |
| --- | --- |
| Lớp nghi vấn | `OrderService` |
| Yêu cầu đang xét | Đổi nhóm doanh thu theo kênh |
| Chức năng cần sửa | `exportMonthlyRevenue` |
| Chức năng phải bảo vệ | `placeOrder`, giá thanh toán và dữ liệu đơn |
| Dấu hiệu nhóm trách nhiệm | Phương thức báo cáo dùng `RevenueDataSource`, không dùng kho/thanh toán |
| Bằng chứng cần xác minh | Caller báo cáo; test; lịch sử PR; schema dữ liệu |
| Giả thuyết | Trách nhiệm báo cáo có thể tách khỏi điều phối đặt đơn |
| Giới hạn kết luận | Chưa biết có quy tắc đối soát liên quan đến giao dịch đơn không |

### Bước 5: Quyết định hướng thay đổi

Nếu báo cáo thực sự chỉ đọc snapshot đã chốt và các quy tắc tổng hợp độc lập, tách một `RevenueReportQuery` có thể giảm rủi ro ảnh hưởng luồng đặt hàng. Nếu báo cáo cần dùng logic tính lại tiền đang nằm trong `OrderService`, phải xác định liệu dữ liệu đó có nên là **chính sách giá dùng chung**, **snapshot lịch sử**, hay **quy tắc kế toán khác** trước khi chuyển mã.

### Bước 6: Thử nghiệm và xác minh

Tạo test xác nhận đầu ra báo cáo trước khi di chuyển; test đặt đơn giữ nguyên hành vi; so sánh schema API và test tích hợp. Trong một thao tác `Extract Class` thuần túy, tránh đồng thời sửa quy tắc tính doanh thu nếu không có yêu cầu và test riêng.

## 8. Các chỉ số giúp ưu tiên điều tra

Chỉ số hỗ trợ tìm vùng đáng đọc, không thay thế bằng chứng từ lý do thay đổi.

| Chỉ số / tín hiệu | Có thể gợi ý điều gì? | Giới hạn khi kết luận |
| --- | --- | --- |
| **Lines of Code (LOC)** | Lớp có nhiều nội dung cần đọc | Lớp sinh tự động hoặc aggregate có thể hợp lý |
| **Số phương thức / thuộc tính** | Có thể đã tích lũy nhiều hành vi và trạng thái | Nhiều phương thức cùng phục vụ một trách nhiệm |
| **Số phương thức public** | Bề mặt hợp đồng rộng, khó diễn đạt một vai trò | Một facade có thể cung cấp nhiều điểm vào có chủ đích |
| **Số dependency / fan-out** | Lớp biết nhiều thành phần bên ngoài | Use-case orchestrator có thể cần nhiều dependency |
| **LCOM (Lack of Cohesion of Methods)** | Các phương thức ít chia sẻ dữ liệu | Có nhiều biến thể công thức; không có ngưỡng thống nhất |
| **Cyclomatic/cognitive complexity** | Nhánh khó đọc, khó bảo trì | Thường đo rõ ở cấp phương thức; không trực tiếp chứng minh nhiều trách nhiệm |
| **Churn / commit frequency** | Lớp thường xuyên phải sửa | Có thể vì đúng vai trò trung tâm của nghiệp vụ |
| **Change coupling** | Lớp và các file khác thường đổi cùng nhau | Commit lớn, format và rename có thể tạo nhiễu |
| **Số test/mock cần dựng** | Khả năng kiểm thử cô lập khó | Phụ thuộc mục tiêu test và kiến trúc hệ thống |

### 8.1. LCOM cần được hiểu cẩn thận

LCOM là họ chỉ số cố gắng đo **mức thiếu gắn kết giữa các phương thức**, thường dựa trên việc chúng cùng sử dụng trạng thái instance. Có nhiều biến thể (ví dụ LCOM1, LCOM4), giá trị và cách diễn giải không hoàn toàn tương đương.

Nếu `emailReceipt` chỉ dùng `email` và `templates`, còn `exportMonthlyRevenue` chỉ dùng `reports`, phép đo có thể phát hiện hai nhóm rời nhau. Tuy nhiên, các lớp **stateless**, lớp điều phối qua dependency hoặc service dùng nhiều hàm thuần có thể có LCOM trông xấu dù trách nhiệm rõ. Vì vậy cần kiểm tra hợp đồng, use case và lý do thay đổi.

### 8.2. Lịch sử thay đổi là bằng chứng theo thời gian

Các bước dùng lịch sử Git một cách có chọn lọc:

1. Nhóm các ticket/PR theo **loại thay đổi nghiệp vụ**.
2. Xem mỗi loại thay đổi chạm phương thức hoặc vùng dữ liệu nào.
3. Phân biệt sửa logic bắt buộc với test, rename, format và cập nhật hàng loạt.
4. Ghi lại những nhóm phương thức thường đổi vì các lý do **độc lập**.
5. Đối chiếu với cấu trúc hiện tại, vì lịch sử cũ có thể không phản ánh code đang chạy.

Ví dụ: nếu năm yêu cầu báo cáo gần đây chỉ chạm nhóm `exportRevenue...` và không liên quan `placeOrder`, đây là bằng chứng hữu ích rằng báo cáo có hướng thay đổi riêng. Không nên áp một ngưỡng “churn trên X commit là Large Class”.

### 8.3. Độ ưu tiên dựa vào rủi ro thực

Một lớp lớn, ít được sửa và có test tốt có thể chưa phải ưu tiên. Một lớp vừa phải nhưng thường xuyên gây lỗi khi sửa giá và báo cáo có thể đáng xử lý sớm hơn.

Ưu tiên điều tra dựa trên tổ hợp: **tần suất thay đổi × chi phí sửa × ảnh hưởng lỗi × mức khó kiểm thử**, đồng thời xem xét chi phí và rủi ro khi refactor.

## 9. Phân biệt Large Class với các hiện tượng dễ nhầm

### 9.1. Lớp điều phối nhiều bước của một use case

~~~typescript
class PlaceOrderUseCase {
  constructor(
    private readonly pricing: OrderPricingPolicy,
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly orders: OrderRepository
  ) {}

  async execute(command: PlaceOrderCommand): Promise<PlaceOrderResult> {
    // Điều phối giá, kho, thanh toán và lưu đơn theo hợp đồng.
    // Cần xử lý giao dịch, idempotency và phục hồi lỗi riêng.
    throw new Error("Illustrative method only");
  }
}
~~~

Bốn dependency ở đây phục vụ **một nghiệp vụ đặt đơn**. Điều đáng kiểm tra là phương thức có lén triển khai toàn bộ bảng giá, công thức thuế và protocol thanh toán hay không. Nếu nó chỉ điều phối các bước qua hợp đồng rõ, số dependency cao chưa đủ để gọi Large Class.

### 9.2. Aggregate giàu hành vi và bất biến

Một đối tượng domain như `Order` có thể chứa nhiều trạng thái và phương thức `addItem`, `applyDiscount`, `confirm`, `cancel` nhằm duy trì bất biến của **cùng một đơn hàng**. Nếu tách quá mức, những ràng buộc vốn được bảo vệ tại một nơi có thể phân tán, khiến lỗi trạng thái khó kiểm soát.

Điều cần hỏi: các phương thức cùng bảo vệ một vòng đời và những invariant liên quan không? Nếu có, một lớp tương đối lớn vẫn có thể hợp lý.

### 9.3. Lớp được sinh tự động hoặc mapping cơ học

Code sinh từ schema, protobuf, ORM hoặc compiler có thể nhiều dòng, nhiều field. Vấn đề bảo trì chính có thể nằm ở schema và generator, không phải việc tách thủ công file sinh ra. Đừng dùng chỉ số LOC để bắt buộc refactor code generated.

### 9.4. Facade công khai

Một facade có thể cố ý gom nhiều lệnh để đơn giản hóa sử dụng, trong khi **triển khai chi tiết được ủy quyền** cho các thành phần riêng. Facade nhiều method chưa chắc là Large Class. Nếu nó bắt đầu tự sở hữu các quy tắc độc lập, mùi thiết kế mới rõ hơn.

### 9.5. Data Class và God Object

**Data Class** chủ yếu giữ dữ liệu và accessor, thiếu hành vi có ý nghĩa; nó khác Large Class nhưng có thể cùng xuất hiện. **God Object** thường ám chỉ một đối tượng biết hoặc kiểm soát quá nhiều bộ phận; đây có thể là biểu hiện nghiêm trọng của việc gom trách nhiệm. Các nhãn này hỗ trợ thảo luận, không thay cho mô tả bằng chứng thực.

## 10. Large Class liên hệ với các code smell khác ra sao?

| Code smell | Quan hệ với Large Class | Phân biệt khi chẩn đoán |
| --- | --- | --- |
| **Long Method** | Một lớp lớn có thể chứa nhiều phương thức dài | Long Method là vấn đề ở một phương thức; Large Class chú trọng ranh giới trách nhiệm toàn lớp |
| **Duplicate Code** | Quy tắc trùng lặp có thể nằm trong các phương thức của lớp hoặc nhiều lớp | Xác minh các bản sao cùng ngữ nghĩa và cần đổi cùng nhau trước khi gom |
| **Feature Envy** | Một phần lớp đọc sâu dữ liệu thuộc đối tượng khác | Có thể nên chuyển riêng phần hành vi đó, chưa cần tách toàn bộ lớp |
| **Shotgun Surgery** | Một thay đổi nhỏ phải sửa nhiều vùng hoặc nhiều lớp do logic phân tán | Large Class cũng có thể gặp **Divergent Change**: một lớp bị sửa vì nhiều lý do độc lập |
| **Large Class** | Lớp gánh nhiều vai trò hoặc có phạm vi khó kiểm soát | Cần bằng chứng về ranh giới trách nhiệm, không chỉ số dòng |

### 10.1. Divergent Change và Shotgun Surgery

Hai khái niệm này giúp nhìn vấn đề theo hai hướng:

- **Divergent Change**: *một lớp* bị sửa vì **nhiều loại yêu cầu khác nhau**. Ví dụ `OrderService` sửa vì báo giá, email và báo cáo. Đây là bằng chứng rất liên quan tới Large Class.
- **Shotgun Surgery**: *một loại yêu cầu* buộc sửa **nhiều lớp/địa điểm**. Ví dụ sửa chính sách phí tại `QuoteService`, `CheckoutService`, `SupportService` và nhiều worker vì mỗi nơi có bản sao của quy tắc.

Một thiết kế có thể có cả hai. Nhưng **số file đổi khi rename**, hay nhiều test cập nhật theo một contract, chưa đủ để kết luận Shotgun Surgery.

### 10.2. Vì sao đổi tên hoặc chia nhỏ phương thức chưa đủ?

Đổi `OrderService` thành `BusinessManager` không thay trách nhiệm. `Extract Function` có thể làm một phương thức dễ đọc hơn nhưng vẫn giữ mọi chính sách trong cùng lớp. Nếu nguyên nhân là nhiều loại yêu cầu độc lập, cần xem **quyền sở hữu trách nhiệm**, không chỉ cách trình bày mã.

## 11. Đề xuất ranh giới tách lớp từ bằng chứng

Với `OrderService` ở ví dụ, một thiết kế ứng viên là:

~~~mermaid
flowchart TD
    P["OrderPricingPolicy<br/>Quy tắc báo giá"] --> O["PlaceOrderUseCase<br/>Điều phối đặt đơn"]
    I["InventoryPort"] --> O
    G["PaymentPort"] --> O
    R["OrderRepository"] --> O
    N["ReceiptNotificationService<br/>Nội dung và gửi thông báo"]
    Q["RevenueReportQuery<br/>Báo cáo đã chốt"]
    O -. "Sự kiện đơn đã hoàn tất" .-> N
    R --> Q
~~~

Sơ đồ chỉ là **ứng viên ranh giới trách nhiệm**. Mũi tên sự kiện là một lựa chọn nếu hệ thống đã có hạ tầng và hợp đồng phù hợp; không có yêu cầu bắt buộc phải chuyển gửi email thành bất đồng bộ.

### 11.1. Tách chính sách tính giá thành hàm thuần dễ kiểm chứng

Ví dụ code đầy đủ của một trách nhiệm hẹp:

~~~typescript
type DraftOrder = {
  itemsSubtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
};

type OrderQuote = {
  payableTotalVnd: number;
};

class OrderPricingPolicy {
  quote(draft: DraftOrder): OrderQuote {
    const total = draft.itemsSubtotalVnd
      - draft.discountVnd
      + draft.shippingFeeVnd
      + draft.taxVnd;

    return { payableTotalVnd: Math.max(0, total) };
  }
}
~~~

Công thức đơn giản chỉ để minh họa vị trí của một quyết định thuần; quy tắc thuế, giảm giá, làm tròn và số tiền âm của sản phẩm thật phải được xác nhận qua yêu cầu và test. Việc tách chính sách ra khỏi `OrderService` giúp xem trước báo giá và chốt giá có thể gọi **cùng một cách tính**, nếu thực sự dùng cùng ngữ nghĩa và phiên bản chính sách.

### 11.2. Giữ trách nhiệm điều phối ở nơi thích hợp

Một use case đặt đơn có thể nhận `OrderPricingPolicy`, `InventoryPort`, `PaymentPort` và `OrderRepository`. Trách nhiệm của nó là điều phối bước nghiệp vụ và quản lý kết quả, không phải tự chứa toàn bộ thuật toán khuyến mãi hay giao thức thanh toán.

Không nên đưa lỗi giao dịch ra khỏi tầm nhìn chỉ vì muốn class ngắn. Với quy trình giữ kho → thu tiền → lưu đơn, cần kiểm tra thứ tự, tính idempotent, ranh giới transaction và cơ chế xử lý khi một bước thành công nhưng bước sau thất bại. Chuyển code sang nhiều lớp mà bỏ qua vấn đề này có thể khiến hệ thống dễ lỗi hơn.

### 11.3. Tách báo cáo đọc dữ liệu đã chốt

Nếu báo cáo chỉ truy vấn dữ liệu đơn đã được lưu, `RevenueReportQuery` có thể phục vụ người dùng tài chính mà không cần phụ thuộc vào gateway thanh toán hoặc kho. Cần kiểm tra cách báo cáo xử lý hoàn tiền, thay đổi lịch sử và thời điểm ghi nhận doanh thu. Đây là **quy tắc báo cáo** riêng, không tự động giống quy tắc tính giá khi checkout.

### 11.4. Tách thông báo theo hợp đồng nghiệp vụ

Nếu email cần gửi sau khi đơn hoàn tất, tạo `ReceiptNotificationService` với template và email gateway. Lựa chọn gọi đồng bộ hay qua event phụ thuộc yêu cầu độ tin cậy. Nếu dùng event, phải thiết kế idempotency và cách xử lý thất bại để không gửi trùng hoặc thất lạc thông báo.

## 12. Refactoring từng bước để giảm rủi ro

Tách một lớp đã tồn tại lâu thường chạm nhiều caller. Thay đổi nhỏ, có đọc lại và test, giúp phát hiện lỗi sớm hơn.

### Bước 1 — Chọn một lý do thay đổi cụ thể

Ví dụ ticket chỉ sửa báo cáo doanh thu. Ưu tiên xác minh và di chuyển vùng báo cáo nếu tách rời rõ, thay vì đồng thời thiết kế lại toàn bộ thanh toán và kho.

### Bước 2 — Ghi lại hành vi bên ngoài

Viết test đặc trưng (*characterization tests*) cho kết quả đang chạy, kể cả trường hợp biên và dữ liệu cũ. Nếu ticket yêu cầu đổi hành vi, đánh dấu rõ test nào giữ hành vi cũ và test nào mô tả hành vi mới.

### Bước 3 — Đoạn tách đầu tiên có ranh giới rõ

Thực hiện `Extract Class` cho `RevenueReportQuery` hoặc `OrderPricingPolicy`; chuyển dependency cần thiết sang thành phần mới. Không chuyển cả object khổng lồ `SystemContext` nếu thành phần mới chỉ cần một repository.

### Bước 4 — Giữ tương thích cho caller khi cần

Nếu `OrderService` là API đã được nhiều nơi sử dụng, có thể giữ một hàm ủy quyền trong thời gian chuyển đổi:

~~~typescript
class OrderService {
  constructor(
    private readonly revenueReports: RevenueReportQuery
  ) {}

  /** @deprecated Use RevenueReportQuery directly. */
  exportMonthlyRevenue(month: YearMonth): Promise<CsvFile> {
    return this.revenueReports.exportMonthlyRevenue(month);
  }
}
~~~

Đoạn ví dụ giả định `RevenueReportQuery` có đúng hợp đồng tương đương với hàm cũ. Hàm ủy quyền chỉ nên tồn tại khi phục vụ kế hoạch tương thích; cần cập nhật caller và xóa đường cũ theo chính sách của dự án. Tránh để hai đường thực thi với logic khác nhau cùng tồn tại.

### Bước 5 — Kiểm tra giao dịch, dữ liệu và side effect

Chú ý những trường hợp refactoring có thể vô tình làm thay hành vi:

- Quy tắc giá dùng lúc preview khác thời điểm chốt đơn.
- Transaction bị tách giữa lưu đơn và cập nhật tồn kho.
- Email bị gửi trước khi giao dịch chắc chắn thành công.
- Retry thu tiền tạo giao dịch trùng.
- Báo cáo lấy dữ liệu hiện tại thay vì snapshot đã chốt.
- Exception chuyển sang lớp mới nhưng không được xử lý ở caller.

### Bước 6 — Test và đọc diff theo phạm vi

Chạy kiểm thử phù hợp cho phần vừa di chuyển và các luồng có khả năng chịu tác động. Kiểm tra lớp cũ có giảm **lý do phải sửa** hay chỉ giảm số dòng. Sau đó mới cân nhắc tách phần khác nếu đã có bằng chứng.

## 13. Thiết kế test cho một Large Class trước và sau tách

### 13.1. Unit test cho chính sách giá độc lập

Ví dụ sử dụng Jest:

~~~typescript
describe("OrderPricingPolicy", () => {
  const policy = new OrderPricingPolicy();

  it.each([
    [
      "không giảm giá",
      {
        itemsSubtotalVnd: 100_000,
        discountVnd: 0,
        shippingFeeVnd: 25_000,
        taxVnd: 0
      },
      125_000
    ],
    [
      "có giảm giá",
      {
        itemsSubtotalVnd: 500_000,
        discountVnd: 50_000,
        shippingFeeVnd: 25_000,
        taxVnd: 0
      },
      475_000
    ],
    [
      "giới hạn giá trị theo công thức ví dụ",
      {
        itemsSubtotalVnd: 100_000,
        discountVnd: 200_000,
        shippingFeeVnd: 0,
        taxVnd: 0
      },
      0
    ]
  ] as const)("%s", (_name, draft, expected) => {
    expect(policy.quote(draft)).toEqual({
      payableTotalVnd: expected
    });
  });
});
~~~

Bài test này minh họa rằng chính sách có thể kiểm chứng **không cần dựng kho, thanh toán, email hay báo cáo**. Một hệ thống thật còn phải kiểm thử tính hợp lệ của đầu vào, quy tắc làm tròn, điều kiện thuế và snapshot giá đã chốt. Không được lấy công thức minh họa làm chính sách giá chung.

### 13.2. Test use case tại ranh giới

Test `PlaceOrderUseCase` nên xác nhận:

- Chính sách giá được sử dụng nhất quán với dữ liệu chốt đơn.
- Giữ kho và thu tiền tuân thủ đúng điều kiện, thứ tự hoặc cơ chế phối hợp đã thỏa thuận.
- Khi thanh toán thất bại, kết quả và side effect phù hợp hợp đồng.
- Khi request được retry, không tạo đơn hoặc thu tiền trùng nếu use case yêu cầu idempotency.
- Không phát thông báo thành công cho đơn chưa được xác nhận.
- Không vô tình tính lại giá của đơn lịch sử bằng chính sách mới.

Những điều này thuộc test use case/tích hợp, không nên nhồi vào unit test của `OrderPricingPolicy`.

### 13.3. Test cho phần báo cáo tách ra

Test `RevenueReportQuery` với dữ liệu gồm đơn đã thanh toán, đơn hoàn tiền, đơn đã hủy và dữ liệu lịch sử nếu nghiệp vụ liên quan. Xác minh báo cáo sau refactoring giống kết quả cũ đối với trường hợp không nằm trong phạm vi thay đổi. Nếu ticket đổi **định nghĩa doanh thu**, test mới phải thể hiện thay đổi có chủ đích.

### 13.4. Từ test khó đến bằng chứng kiến trúc

Nếu trước đây để kiểm tra công thức giá phải khởi tạo bốn gateway không liên quan, còn sau tách chỉ cần tạo `OrderPricingPolicy` và truyền dữ liệu, đây là tín hiệu tốt về ranh giới. Tuy nhiên, đừng đánh giá thành công chỉ bằng số mock giảm; cần chắc chắn test vẫn bảo vệ các đường sử dụng thực.

## 14. Cân nhắc trade-off trước khi tách

| Lợi ích kỳ vọng | Chi phí/rủi ro có thể phát sinh | Câu hỏi quyết định |
| --- | --- | --- |
| Rõ chủ sở hữu quy tắc | Thêm interface, tên lớp và điều hướng code | Người đọc tìm đúng nơi sửa nhanh hơn không? |
| Test độc lập | Cần thêm wiring hoặc cấu hình DI | Test có giảm dependency không liên quan không? |
| Phạm vi sửa hẹp hơn | Có thể phải thay nhiều caller | Các lý do thay đổi độc lập đã được tách thật chưa? |
| Giảm rò rỉ chi tiết triển khai | Có thể tăng chuyển tiếp/ủy quyền | Contract mới có ổn định và có ý nghĩa domain không? |
| Dễ review và phân công | Có thể tạo nhiều lớp “vỏ” rất mỏng | Việc tách có phản ánh ranh giới trách nhiệm không? |
| Bảo vệ bất biến tốt hơn nếu đặt đúng nơi | Nguy cơ phá bất biến khi phân tán state | Có thao tác nào phải giữ nguyên tử trong cùng đối tượng/giao dịch? |

Nếu chi phí refactoring lớn nhưng lớp ít thay đổi, có hành vi ổn định và rủi ro thấp, kết luận **chưa cần tách** có thể hợp lý. Điều quan trọng là trình bày lý do, bằng chứng và điều kiện cần xem lại sau này.

## 15. Những sai lầm thường gặp khi xử lý Large Class

### Sai lầm 1: “Lớp quá N dòng là sai”

Số dòng chỉ là dấu hiệu để ưu tiên đọc. Một thuật toán có nhiều trường hợp nhưng cùng một trách nhiệm có thể dài; một lớp ngắn vẫn có thể vi phạm ranh giới. Không lấy ngưỡng tĩnh làm quyết định kiến trúc.

### Sai lầm 2: “Mỗi phương thức nên là một service”

Cách này làm tăng số lượng thành phần, phụ thuộc và bước điều hướng. Nhiều phương thức có thể cùng giữ bất biến nghiệp vụ; tách máy móc khiến khó đảm bảo nhất quán.

### Sai lầm 3: Chuyển mọi dữ liệu sang DTO chung

Một đối tượng `OrderContext` chứa giá, kho, thanh toán, email và báo cáo được truyền cho mọi lớp mới khiến coupling ngữ nghĩa còn nguyên. Thành phần chỉ cần gì thì hợp đồng nên cung cấp phần đó.

### Sai lầm 4: Chỉ tách constructor cho đẹp

Đổi một constructor 12 dependency thành một `Dependencies` object chứa 12 trường không làm trách nhiệm rõ hơn. Cần xác định nhóm nào thuộc use case, nhóm nào là chi tiết cần cô lập.

### Sai lầm 5: Dùng tên mới để che vấn đề cũ

Đổi `OrderService` thành `CommerceOrchestrator` mà lớp vẫn tự tính giá, ghi dữ liệu báo cáo và định dạng email chỉ thay nhãn. Tên có giá trị khi phản ánh trách nhiệm đã xác nhận.

### Sai lầm 6: Tách transaction mà không xét lỗi

Đưa giữ kho, thu tiền và lưu đơn vào nhiều lớp có thể đúng, nhưng không được bỏ qua giao dịch phân tán, retry, idempotency, bù trừ và khôi phục. Ranh giới lớp không tự trở thành ranh giới giao dịch an toàn.

### Sai lầm 7: Nhầm số test thay đổi với phạm vi logic

Refactoring có thể khiến nhiều test phải đổi cách dựng đối tượng. Điều cần kiểm tra là **assertion về hành vi có bị đổi sai hay không**, thay vì coi nhiều file test thay đổi là chứng cứ tự động của Shotgun Surgery.

### Sai lầm 8: Tách nhiều vai trò trong cùng một PR không liên quan

Một ticket đổi báo cáo không nhất thiết là thời điểm thích hợp để viết lại thanh toán. Nên làm ranh giới có bằng chứng rõ trước, giữ phần khác trong trạng thái có thể kiểm chứng.

## 16. Bài tập tình huống

### Bài 1 — Lớp dài nhưng một lý do thay đổi?

`TaxCalculationPolicy` dài 800 dòng, có nhiều hàm cho các loại hóa đơn và được sửa khi có thay đổi luật thuế. Các phương thức dùng chung bảng quy tắc và test chặt chẽ. Có thể khẳng định là Large Class chỉ dựa vào LOC không?

**Gợi ý:** Không. Cần xem các phần có chung trách nhiệm tính thuế và bất biến hay không, khả năng đọc/test, và các thay đổi độc lập có xuất hiện không. Có thể cần tách theo nhóm quy tắc, nhưng không thể kết luận chỉ từ số dòng.

### Bài 2 — Ít dòng nhưng nhiều trách nhiệm

Một `CustomerService` 120 dòng có ba phương thức: tạo khách hàng, gửi email chiến dịch và xuất báo cáo doanh thu theo khách. Mỗi phương thức dùng dependency riêng, do ba loại ticket khác nhau tác động.

**Gợi ý:** Có dấu hiệu Large Class vì nhiều **lý do thay đổi độc lập** và cụm dependency riêng, dù LOC thấp. Cần kiểm tra phạm vi nghiệp vụ và hợp đồng trước khi tách.

### Bài 3 — Orchestrator nhiều dependency

`PlaceOrderUseCase` gọi pricing, inventory, payment, order repository và event publisher, nhưng chỉ chứa thứ tự điều phối; chính sách chi tiết đã ở các thành phần riêng.

**Gợi ý:** Chưa đủ bằng chứng Large Class. Fan-out cao là điều có thể chấp nhận ở use case điều phối. Kiểm tra việc xử lý lỗi, hợp đồng và thứ tự chứ không tách theo số dependency.

### Bài 4 — Chọn phương thức cần di chuyển

`OrderService` có `previewQuote`, `placeOrder`, `emailReceipt`, `exportMonthlyRevenue`. Ticket mới chỉ đổi mẫu email. Hãy mô tả bằng chứng cần thu thập để quyết định `Extract Class` cho thông báo.

**Gợi ý:** Xem caller, dependency template/email, khả năng tác động phụ, test gửi thông báo, đường chạy khi đơn thất bại và lịch sử thay đổi. Nếu thông báo có lý do thay đổi và dữ liệu riêng, một `ReceiptNotificationService` là ứng viên; không tự chuyển sang async nếu chưa có hợp đồng.

### Bài 5 — Hai dấu hiệu khác hướng

Khi chính sách miễn phí ship đổi, nhóm phải sửa `QuoteService`, `CheckoutService`, `SupportService`. Đồng thời `CheckoutService` cũng thường phải sửa vì thanh toán, tồn kho và email.

**Gợi ý:** Các nơi lặp quy tắc phí gợi ý **Shotgun Surgery** hoặc **Duplicate Code** cho một thay đổi; `CheckoutService` thay vì nhiều lý do có thể biểu hiện **Divergent Change** liên quan Large Class. Cần tìm nguyên nhân thật và chọn từng refactoring theo ranh giới.

### Bài 6 — Tách lớp có thể làm hỏng bất biến?

Một lớp `Wallet` chứa nhiều phương thức nạp, rút, chuyển và khóa ví; tất cả phải cùng bảo vệ số dư không âm và chống xử lý giao dịch trùng.

**Gợi ý:** Không tách theo tên phương thức trước khi hiểu bất biến và giao dịch. Có thể lớp lớn nhưng cohesive. Nếu cần tách tích hợp cổng thanh toán, hãy giữ quyền quyết định số dư ở nơi bảo vệ bất biến.

## 17. Checklist chẩn đoán Large Class

- [ ] Tôi xác định rõ **luồng sử dụng hoặc ticket** đang thúc đẩy việc đọc lớp.
- [ ] Tôi mô tả được vai trò lớp và biết các **lý do thay đổi** khác nhau của nó.
- [ ] Tôi phân biệt số phương thức/dòng mã với **số trách nhiệm thực sự**.
- [ ] Tôi đã nhóm các phương thức theo dữ liệu, dependency, bất biến và người dùng nghiệp vụ.
- [ ] Tôi kiểm tra ít nhất một ví dụ thay đổi về **chính sách, tích hợp hoặc vận hành** để xem phạm vi tác động.
- [ ] Tôi phân biệt logic cần **sửa** với các luồng chỉ cần **kiểm tra**.
- [ ] Tôi cân nhắc khả năng lớp là orchestrator, aggregate hoặc facade có chủ đích.
- [ ] Tôi dùng chỉ số như LOC, LCOM, churn và fan-out như **tín hiệu bổ sung**, không làm kết luận duy nhất.
- [ ] Tôi xem xét các smell liên quan: Long Method, Duplicate Code, Feature Envy, Shotgun Surgery.
- [ ] Tôi chọn một ranh giới refactoring có tên và chủ sở hữu nghiệp vụ rõ ràng.
- [ ] Tôi có test bảo vệ hành vi, side effect, lỗi, transaction và dữ liệu lịch sử nếu liên quan.
- [ ] Tôi kiểm tra sau refactoring: lớp cũ có giảm **lý do phải thay đổi** hay chỉ giảm số dòng?
- [ ] Tôi sẵn sàng kết luận **không tách** khi bằng chứng chưa đủ hoặc rủi ro lớn hơn lợi ích.

## 18. Kết luận

**Large Class được nhận diện tốt nhất qua những lý do khiến lớp phải đổi và những trách nhiệm nằm chung không có mối liên hệ cần thiết.** Số dòng, số phương thức, số dependency hay một giá trị LCOM có thể giúp tìm nơi điều tra, nhưng không tự trả lời câu hỏi thiết kế.

Khi một lớp vừa làm báo giá, vừa quản lý tích hợp thanh toán, vừa gửi email và tạo báo cáo theo những loại yêu cầu độc lập, việc tách theo trách nhiệm có thể giúp khoanh vùng rủi ro và làm test dễ hiểu hơn. Ngược lại, một đối tượng lớn nhưng giữ cùng bất biến hay điều phối một use case rõ ràng có thể vẫn hợp lý.

Trước khi áp dụng `Extract Class`, hãy nói rõ: **trách nhiệm nào đang đặt sai chỗ, thay đổi thực tế nào chứng minh điều đó, hành vi nào phải giữ, và cách kiểm chứng rằng refactoring làm giảm chi phí bảo trì.** Đó là khác biệt giữa chẩn đoán code smell và sửa mã chỉ vì hình thức.
