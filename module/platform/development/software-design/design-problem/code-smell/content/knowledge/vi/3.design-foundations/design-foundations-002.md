# Tính gắn kết (cohesion) và cách nhận diện trách nhiệm bị trộn

> **Chương:** Nền tảng thiết kế  
> **Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện code smell, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp.

**Tính gắn kết (cohesion)** mô tả mức độ những phần bên trong một đơn vị phần mềm — hàm, lớp, module hay thành phần — cùng phục vụ **một mục đích có ý nghĩa**. Khi các phần liên quan chặt chẽ về trách nhiệm, ta thường dễ hiểu đơn vị đó làm gì, lý giải vì sao nó thay đổi và kiểm thử nó. Khi một đơn vị tập hợp các việc không liên quan, những thay đổi tưởng nhỏ có thể kéo theo nhiều nhánh logic và nhiều dạng lỗi hồi quy.

Đánh giá cohesion không chỉ bằng độ dài, số phương thức hay công thức đo tự động. Ta cần trả lời: **“Đơn vị này chịu trách nhiệm cho điều gì, và các phần bên trong cùng góp sức thực hiện trách nhiệm đó như thế nào?”**

Sau bài học, bạn có thể:

- Giải thích cohesion và phân biệt nó với coupling (mức phụ thuộc giữa các đơn vị).
- Nhận diện lớp/hàm trộn trách nhiệm, đặc biệt khi xuất hiện **Large Class, Long Method, Feature Envy, Divergent Change** hoặc **Shotgun Surgery**.
- Lập bản đồ phương thức–dữ liệu và bản đồ lý do thay đổi; dùng kết quả như **giả thuyết để kiểm chứng**.
- Sử dụng test, lịch sử thay đổi và chỉ số cohesion một cách có giới hạn.
- Thực hiện refactoring nhỏ, giữ nguyên hành vi và tránh tách lớp máy móc.

## 1. Cohesion là gì?

Giả sử một lớp `ShippingFeePolicy` chỉ tính phí giao hàng theo địa chỉ, khối lượng và các quy tắc vận chuyển. Các phương thức tra vùng, tính phí và áp giới hạn tối thiểu có thể khá khác nhau về cú pháp, nhưng **cùng phục vụ một chính sách**. Ta có lý do coi lớp này gắn kết.

Ngược lại, một `UtilityManager` vừa tính phí giao hàng, gửi email, vẽ biểu đồ và xóa file tạm tập hợp các việc ít liên quan. Đặt chúng chung lớp chỉ vì “đều là tiện ích” thường tạo cohesion thấp: không có mục đích nghiệp vụ đủ cụ thể giải thích vì sao chúng phải sống cùng nhau.

Một cách tự hỏi hữu ích:

1. Có thể mô tả trách nhiệm của đơn vị trong **một câu cụ thể** mà không cần liệt kê hàng loạt việc rời rạc không?
2. Các phương thức cùng bảo vệ một quy tắc, bất biến (invariant) hoặc quá trình có ý nghĩa không?
3. Những thay đổi thực tế có chạm đến nhiều phần của đơn vị **vì cùng một lý do** không?
4. Nếu bỏ đi một nhóm phương thức, phần còn lại có mất đi một nhiệm vụ cốt lõi hay đơn giản trở nên độc lập hơn?

Không có câu hỏi đơn lẻ nào đủ để kết luận; đó là những cách tạo giả thuyết về thiết kế.

### Cohesion không đồng nhất với “lớp càng nhỏ càng tốt”

Một lớp lớn có thể gắn kết nếu xử lý một thuật toán phức tạp nhưng thống nhất. Một lớp chỉ có vài phương thức vẫn có cohesion thấp nếu mỗi phương thức phục vụ một nghiệp vụ khác nhau. Tương tự, một phương thức ngắn có thể trộn việc kiểm quyền, tính tiền và gọi API ngoài. **Kích thước chỉ giúp tìm nơi cần đọc kỹ hơn.**

### Cohesion khác coupling như thế nào?

| Khía cạnh | Cohesion | Coupling |
| --- | --- | --- |
| Câu hỏi | Các phần **bên trong** cùng phục vụ mục tiêu nào? | Đơn vị này phụ thuộc vào những đơn vị **bên ngoài** đến mức nào? |
| Ví dụ tốt | `OrderPricing` tập trung vào chính sách định giá | `OrderPricing` chỉ cần dữ liệu đơn hàng và policy rõ ràng |
| Tín hiệu cần xem xét | Một lớp vừa định giá, gửi email và xuất file | Sửa định dạng email buộc sửa mã tính giá vì phụ thuộc không cần thiết |
| Đích thiết kế | Trách nhiệm rõ, các phần phối hợp có ý nghĩa | Các ranh giới và hợp đồng phụ thuộc dễ hiểu, ít lan truyền thay đổi |

“**High cohesion, low coupling**” là định hướng hữu ích, không phải công thức tuyệt đối. Một lớp gắn kết vẫn cần phụ thuộc vào dịch vụ khác để hoàn thành chức năng; vấn đề là **loại phụ thuộc, hướng phụ thuộc và lý do thay đổi**.

## 2. Những dạng gắn kết thường được nhắc tới

Phân loại truyền thống sau giúp tạo ngôn ngữ trao đổi khi đọc code. Không nên chấm điểm máy móc vì cùng một module có thể mang nhiều dạng gắn kết và cách thiết kế hiện đại còn phụ thuộc ngữ cảnh.

| Dạng cohesion | Các phần được đặt chung vì… | Ví dụ | Gợi ý đánh giá |
| --- | --- | --- | --- |
| **Coincidental** (ngẫu nhiên) | Không có liên hệ rõ | `Helpers` chứa đổi ngày, gửi mail và đọc tệp | Thường là dấu hiệu trách nhiệm bị trộn |
| **Logical** (theo loại thao tác) | Cùng tên nhóm chức năng, nhưng thực hiện các việc tách biệt | Một hàm `process(mode)` xử lý gửi email, SMS hoặc ghi file qua nhánh chọn | Có thể cần strategy hay các hợp đồng riêng nếu các nhánh đổi độc lập |
| **Temporal** (theo thời điểm) | Cùng diễn ra ở một thời điểm | Khởi tạo cache, kết nối DB và đăng ký metrics khi startup | Có thể phù hợp với lớp điều phối vòng đời; xem nơi sở hữu chi tiết |
| **Procedural** (theo trình tự) | Các bước được gọi theo thứ tự | `prepare()` xác thực đầu vào rồi ghi log và gửi thông báo | Trình tự giống nhau chưa chứng minh cùng trách nhiệm |
| **Communicational** (theo dữ liệu) | Cùng thao tác trên một tập dữ liệu | Các hàm đọc và cập nhật một cấu trúc cấu hình | Cần xem chúng có cùng chính sách và invariant không |
| **Sequential** (theo dòng chảy) | Đầu ra bước trước là đầu vào bước sau | Parse → chuẩn hóa → validate dữ liệu | Có thể là một pipeline gắn kết nếu cùng một nhiệm vụ |
| **Functional** (theo chức năng) | Cùng phục vụ một nhiệm vụ rõ ràng | Tính tổng tiền theo chính sách giá của đơn hàng | Thường là mức gắn kết đáng hướng tới |

Một bộ xử lý sự kiện có thể gồm nhiều bước khác nhau nhưng vẫn gắn kết vì tất cả cùng thực hiện **một use case**; một lớp thao tác trên cùng bảng cơ sở dữ liệu chưa chắc gắn kết nếu nó gom cả báo cáo, cấp quyền và tính phí. Vì vậy, hãy dùng bảng như **bản đồ câu hỏi**, không phải bảng xếp hạng cứng.

## 3. Cohesion liên hệ thế nào với các code smell?

Cohesion là nguyên lý thiết kế; code smell là **dấu hiệu có thể quan sát**. Một smell có thể gợi ý cohesion thấp, nhưng không tự chứng minh thiết kế sai.

| Dấu hiệu | Vì sao gợi ý trách nhiệm bị trộn? | Cần kiểm chứng thêm |
| --- | --- | --- |
| **Large Class** | Lớp chứa nhiều nhóm phương thức và trạng thái khó liên hệ | Các nhóm có lý do thay đổi độc lập hay chỉ cùng bảo vệ một mô hình phức tạp? |
| **Long Method** | Một hàm kết hợp nhiều bước, có thể trộn tính toán và I/O | Các bước có cùng mục tiêu không? Việc tách có làm giao tiếp dữ liệu phức tạp hơn? |
| **Feature Envy** | Phương thức của lớp A liên tục dùng dữ liệu bên trong lớp B | Hành vi thật sự thuộc B, một policy riêng, hay chức năng điều phối hợp lệ của A? |
| **Divergent Change** | Cùng lớp phải đổi vì nhiều lý do nghiệp vụ không liên quan | Có thể chia thành các nhóm trách nhiệm với test và hợp đồng độc lập không? |
| **Shotgun Surgery** | Một quy tắc nhỏ bị phân tán ở nhiều thành phần, phải sửa cùng lúc | Có cùng một tri thức cần sở hữu tập trung hay nhiều tác động hợp lệ của một tính năng? |
| **Duplicate Code** | Các lớp có thể đang tự giữ các bản sao của cùng một quy tắc | Hai đoạn có cùng ngữ nghĩa và cùng lý do thay đổi không? |

Đặc biệt, **Divergent Change** nhìn từ một lớp: *một đơn vị bị sửa vì nhiều lý do*. **Shotgun Surgery** nhìn từ một yêu cầu: *một lý do buộc sửa nhiều đơn vị*. Cả hai có thể xuất hiện cùng nhau, nhưng không thể suy ra chỉ từ số dòng mã.

## 4. Ca nghiên cứu: `OrderManager` trộn những trách nhiệm nào?

Xét ví dụ TypeScript giản lược của một hệ thống bán hàng. Mức giá ở đây được biểu diễn bằng số nguyên đơn vị tiền nhỏ nhất để dễ quan sát hành vi. Giả sử nghiệp vụ đã xác nhận cả email xác nhận và báo cáo CSV đều hiển thị **cùng tổng tiền** do hàm tính toán trả về.

```ts
type OrderLine = { unitPriceCents: number; quantity: number };
type Order = { id: string; customerEmail: string; lines: OrderLine[] };

interface EmailGateway {
  send(to: string, subject: string, body: string): Promise<void>;
}

class OrderManager {
  constructor(private readonly email: EmailGateway) {}

  totalCents(order: Order): number {
    return order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }

  async emailReceipt(order: Order): Promise<void> {
    const total = this.totalCents(order);
    await this.email.send(
      order.customerEmail,
      `Receipt ${order.id}`,
      `Total: ${total} cents`
    );
  }

  exportCsv(orders: Order[]): string {
    return [
      "orderId,totalCents",
      ...orders.map(order => `${order.id},${this.totalCents(order)}`)
    ].join("\n");
  }
}
```

Lớp này chạy được theo hợp đồng giả định, nhưng có ba câu hỏi cần làm rõ:

- **Quy tắc tính tiền** đổi khi chính sách giá hoặc quy tắc tính tổng thay đổi.
- **Nội dung và kênh email** đổi khi yêu cầu thông báo thay đổi.
- **Định dạng CSV** đổi khi yêu cầu tích hợp hoặc báo cáo thay đổi.

Ba nhóm công việc có cùng từ “order”, và `emailReceipt` cùng `exportCsv` đều gọi `totalCents`; **chia sẻ một hàm trợ giúp không có nghĩa chúng cùng một trách nhiệm**. Nếu thay đổi mẫu email khiến phải mở và kiểm thử lại toàn bộ lớp tính tiền/xuất báo cáo, đó là manh mối đáng điều tra. Nếu lớp này thực ra chỉ là *adapter* hoặc *facade* mỏng cho một use case có biên rõ, việc điều phối nhiều thao tác không mặc nhiên là smell; cần xem code thực tế, tên lớp và cách nó thay đổi.

### Bản đồ phương thức, dữ liệu và lý do thay đổi

| Phương thức | Dữ liệu/đối tượng sử dụng chính | Quyết định mà nó sở hữu | Lý do có thể thay đổi |
| --- | --- | --- | --- |
| `totalCents` | `Order.lines` | Tổng tiền trước các chính sách bổ sung | Công thức tính tiền |
| `emailReceipt` | `customerEmail`, `id`, `EmailGateway`, `totalCents` | Nội dung và cách gửi thông báo | Mẫu email, kênh gửi, cách xử lý lỗi gửi |
| `exportCsv` | `id`, `totalCents`, quy cách CSV | Cấu trúc dữ liệu xuất | Format, thứ tự cột, tích hợp nhận file |

Nếu chỉ đếm việc các phương thức cùng nhận `Order`, ta dễ đánh giá cohesion quá cao. **Bản đồ lý do thay đổi** giúp phân biệt “dùng cùng kiểu dữ liệu” với “cùng sở hữu một trách nhiệm”.

### Minh họa luồng tác động

```mermaid
flowchart LR
    P["Đổi quy tắc tính tiền"] --> M["OrderManager"]
    E["Đổi mẫu email"] --> M
    C["Đổi định dạng CSV"] --> M
    M --> T["Tính tổng tiền"]
    M --> N["Gửi thông báo"]
    M --> X["Xuất báo cáo"]
```

Sơ đồ cho thấy **ba lý do độc lập hội tụ vào một lớp**. Đây là giả thuyết Divergent Change và cohesion thấp; vẫn cần lịch sử thay đổi và test để xác nhận mức độ gây hại.

## 5. Từ dấu hiệu đến refactoring có kiểm soát

Không nên tách lớp ngay khi nhìn thấy ba nhóm phương thức. Trước tiên xác nhận hành vi cần giữ: đầu ra của `totalCents`, subject và body email, thứ tự dòng/cột CSV, lỗi gửi mail được truyền đi như thế nào. Nếu email cần tổng đã chốt tại thời điểm thanh toán còn báo cáo cần số liệu đối soát, hai luồng **có thể không được** dùng chung phép tính hiện tại; ví dụ tiếp theo chỉ áp dụng khi hợp đồng nghiệp vụ của chúng thực sự trùng nhau.

Khi bằng chứng cho thấy ba trách nhiệm thay đổi độc lập, một phương án nhỏ là để mỗi thành phần sở hữu một quyết định:

```ts
class OrderTotalCalculator {
  totalCents(order: Order): number {
    return order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }
}

class OrderReceiptSender {
  constructor(private readonly email: EmailGateway) {}

  async send(order: Order, totalCents: number): Promise<void> {
    await this.email.send(
      order.customerEmail,
      `Receipt ${order.id}`,
      `Total: ${totalCents} cents`
    );
  }
}

type OrderCsvRow = { orderId: string; totalCents: number };

class OrderCsvExporter {
  export(rows: OrderCsvRow[]): string {
    return [
      "orderId,totalCents",
      ...rows.map(row => `${row.orderId},${row.totalCents}`)
    ].join("\n");
  }
}
```

Tầng ứng dụng có thể **điều phối**: gọi `OrderTotalCalculator` để lấy số tiền, truyền kết quả cho `OrderReceiptSender` hoặc tạo các `OrderCsvRow` cho `OrderCsvExporter`. Các lớp không cần biết những chính sách không thuộc trách nhiệm của mình. Ở sản phẩm thật, cần xem thêm escaping cho CSV, ranh giới giao dịch, thời điểm chốt giá, cách retry email và việc một đơn hàng được đọc ở phiên bản nào; các phần đó không được tự ý thay đổi trong một refactoring giữ nguyên hành vi.

```mermaid
flowchart TD
    U["Use case: xác nhận đơn / xuất báo cáo"] --> P["OrderTotalCalculator"]
    U --> R["OrderReceiptSender"]
    U --> X["OrderCsvExporter"]
    R --> G["EmailGateway"]
    P --> O["Dữ liệu đơn hàng"]
```

**Điểm đánh giá chính:** việc thay mẫu email giờ tập trung ở `OrderReceiptSender`, việc đổi cột CSV ở `OrderCsvExporter`, còn chính sách tổng tiền ở `OrderTotalCalculator`. Một lớp điều phối use case có thể hoàn toàn gắn kết nếu trách nhiệm của nó là **phối hợp quy trình**, không chứa toàn bộ chi tiết của từng chính sách.

### Giữ nguyên hành vi bằng test

Trước khi thay đổi, ghi nhận hành vi đã xác nhận từ mã cũ và yêu cầu nghiệp vụ:

| Kiểm thử | Đầu vào/tác động | Điều cần giữ |
| --- | --- | --- |
| Tổng tiền | Hai dòng: `2 × 300` và `1 × 400` (cents) | `1000` cents |
| Đơn không có dòng hàng | `lines = []` | `0` cents theo hợp đồng ví dụ |
| Email | Đơn `O-7`, email `a@example.test`, tổng `1000` | Gửi tới đúng địa chỉ, subject `Receipt O-7`, body `Total: 1000 cents` |
| CSV | Danh sách hai đơn theo một thứ tự xác định | Header `orderId,totalCents`; thứ tự dòng và giá trị giữ nguyên |
| Lỗi email | `EmailGateway.send` từ chối Promise | Lỗi vẫn được trả về cho tầng gọi, nếu đó là hành vi trước refactoring |

Test nên kết hợp unit test cho tính tiền, test với fake/spying gateway cho email và test định dạng đầu ra cho CSV. Với đầu vào có dấu phẩy/dấu xuống dòng trong `orderId`, cần xác minh quy tắc escaping thực tế trước khi công bố code xuất CSV là hoàn chỉnh. Nếu tìm thấy hành vi cũ không đúng nghiệp vụ, hãy phân biệt **bản sửa bug** với **refactoring** để đánh giá thay đổi riêng.

## 6. Quy trình nhận diện trách nhiệm bị trộn trong mã thật

```mermaid
flowchart TD
    A["Chọn lớp hoặc hàm cần xem xét"] --> B["Đọc luồng gọi và mô tả mục đích"]
    B --> C["Nhóm phương thức theo dữ liệu, chính sách và tác dụng phụ"]
    C --> D["Liệt kê các lý do thay đổi độc lập"]
    D --> E["Kiểm chứng với commit, bug, test và người hiểu nghiệp vụ"]
    E --> F{"Trách nhiệm trộn gây chi phí thực tế?"}
    F -- "Chưa rõ" --> G["Ghi nhận / bổ sung bằng chứng / giữ nguyên"]
    F -- "Có" --> H["Tạo test bảo vệ hợp đồng"]
    H --> I["Extract / Move / tách policy từng bước"]
    I --> J["Chạy test và đánh giá phụ thuộc mới"]
```

### Bước 1: Xác định một đơn vị và một tình huống thay đổi

Hỏi: “Nếu tháng sau cần đổi công thức giảm giá, sửa mẫu email, hoặc thêm cột CSV, cụ thể phải chạm vào đâu?” Thay vì tuyên bố “`OrderManager` quá to”, ghi giả thuyết cụ thể: “Thay mẫu email khiến lớp chứa cả logic tính tiền phải đổi; chúng có lý do thay đổi độc lập.”

### Bước 2: Vẽ bản đồ trách nhiệm

Với từng phương thức, ghi **đầu vào, dữ liệu đọc/ghi, tác dụng phụ, quy tắc quyết định, hệ thống gọi đến và nguyên nhân khiến nó thay đổi**. Nhóm các phương thức có cùng bất biến hoặc cùng chính sách. Cẩn thận với phương thức điều phối: nó có thể gọi nhiều cộng tác viên mà vẫn gắn kết vì tất cả phục vụ một ca sử dụng.

Các câu hỏi hỗ trợ:

- Có nhóm phương thức chỉ dùng một nhóm trường, trong khi nhóm khác dùng các trường hoàn toàn khác?
- Nhóm nào chịu trách nhiệm quy tắc nghiệp vụ; nhóm nào chỉ chuyển đổi dữ liệu hay gọi hạ tầng?
- Có một khái niệm nghiệp vụ rõ ràng giải thích vì sao tất cả nằm cùng lớp không?
- Khi một quy tắc thay đổi, các nhóm còn lại có lý do chính đáng để thay đổi theo không?

### Bước 3: Đối chiếu bằng chứng thay vì kết luận theo cảm giác

| Nguồn bằng chứng | Có thể xác nhận điều gì? | Dễ diễn giải nhầm ra sao? |
| --- | --- | --- |
| **Commit / pull request** | Nhóm phương thức nào thay vì các yêu cầu khác nhau; file nào hay đổi cùng nhau | Một commit có thể gộp nhiều yêu cầu, nên “đổi cùng” không tự chứng minh phụ thuộc |
| **Test và khả năng cô lập** | Có thể test chính sách giá mà không cần thiết lập mail/DB không | Thiếu test có thể là nợ kiểm thử, chưa chắc là cohesion thấp |
| **Sơ đồ phụ thuộc và dữ liệu** | Có nhóm phương thức/trường rất ít liên hệ hoặc phụ thuộc ngoài không phù hợp | Các phương thức thuần ít dùng trường vẫn có thể gắn kết theo mục đích |
| **Lỗi và lịch sử sửa chữa** | Một thay đổi thường phá phần khác hay cần kiểm tra rộng không | Lỗi có thể do thiếu yêu cầu, thiếu test, không chỉ do thiết kế |
| **Trao đổi với người sở hữu nghiệp vụ** | Các nhóm logic có cùng chính sách, cùng thời điểm chốt dữ liệu không | Tên phương thức giống nhau có thể che giấu hai quy tắc khác nhau |

### Bước 4: Thiết lập tiêu chí “cải thiện” trước khi refactor

Ví dụ: “Sửa mẫu email chỉ chạm vào component thông báo; test giá không cần fake email; không đổi giá trị và định dạng quan sát được; không tạo phụ thuộc vòng.” Không cần đặt mục tiêu tất cả lớp đều dưới một ngưỡng dòng cố định.

### Bước 5: Tách một ranh giới có ý nghĩa, kiểm tra rồi mới đi tiếp

Các kỹ thuật ứng viên gồm **Extract Method** khi một hàm có những bước riêng rõ ràng; **Extract Class** khi nhóm phương thức cùng sở hữu trách nhiệm; **Move Method** khi hành vi nằm xa dữ liệu/chính sách mà nó cần; **Extract Policy/Strategy** khi quy tắc thay đổi độc lập. Di chuyển theo nhóm logic, giữ nguyên chữ ký/hợp đồng công khai khi có thể, chạy test liên quan và kiểm tra các điểm gọi. Nếu tách ra làm đối tượng chỉ toàn chuyển tiếp cuộc gọi hoặc làm tăng dữ liệu phải truyền qua nhiều tầng, hãy xem lại giả thuyết.

## 7. Chỉ số cohesion: hữu ích để khoanh vùng, không thay thế phán đoán

Các công cụ có thể tính **LCOM (Lack of Cohesion of Methods)** hoặc những biến thể liên quan bằng cách xem mức độ các phương thức cùng sử dụng trường dữ liệu. Nhìn chung, **LCOM cao trong một công thức nhất định** thường gợi ý có các nhóm phương thức ít chia sẻ trạng thái; nhưng **LCOM có nhiều định nghĩa và thang đo khác nhau**, nên không thể so sánh các con số giữa hai công cụ mà không biết công thức.

Ví dụ ma trận **minh họa**, không phải phép tính LCOM chuẩn:

| Phương thức | `pricingRules` | `emailGateway` | `csvOptions` |
| --- | :---: | :---: | :---: |
| `totalCents` | ✓ |  |  |
| `applyPriceRule` | ✓ |  |  |
| `sendReceipt` |  | ✓ |  |
| `formatReceiptEmail` |  | ✓ |  |
| `exportCsv` |  |  | ✓ |
| `formatCsvColumn` |  |  | ✓ |

Ba cụm không chia sẻ trạng thái là **tín hiệu để điều tra** ba trách nhiệm. Tuy nhiên, trong một lớp điều phối không lưu trạng thái, các phương thức có thể không truy cập trường nào mà vẫn làm cùng một quy trình. Ngược lại, một “god class” nơi mọi phương thức đều chạm đến biến `context` có thể trông gắn kết theo phép đếm trường nhưng thực tế trộn nhiều chính sách.

Khi đánh giá một chỉ số, cần hỏi:

1. Công cụ đang dùng **biến thể LCOM nào**, đơn vị đo và cách xử lý phương thức `static`, kế thừa, property/getter và dependency injection ra sao?
2. Chỉ số tính **phụ thuộc dữ liệu** hay phản ánh **lý do thay đổi của nghiệp vụ**? Hai điều đó có thể khác nhau.
3. Lớp này là domain entity, utility thuần, stateless service hay bộ điều phối? Đọc chỉ số khác nhau theo vai trò.
4. Các tín hiệu khác như độ phức tạp nhánh, số cộng tác viên, lịch sử sửa chung, thời gian kiểm thử và lỗi hồi quy có cùng kể một câu chuyện không?

Không có một ngưỡng “LCOM vượt X thì bắt buộc tách lớp” phù hợp mọi hệ thống. Có thể dùng số đo để **ưu tiên review** và quan sát xu hướng trước/sau cùng công cụ, sau đó kiểm chứng bằng luồng thay đổi thực tế.

## 8. Khi nào nên tách, khi nào nên giữ nguyên?

| Tình huống | Hướng xử lý và lý do |
| --- | --- |
| Hai cụm phương thức xử lý hai chính sách đổi độc lập, test khó cô lập | Cân nhắc Extract Class/Policy và kiểm tra hai hợp đồng riêng |
| Một lớp lớn nhưng toàn bộ logic giữ chung invariant của một cấu trúc phức tạp | Có thể giữ; chia ra tùy tiện dễ phá invariant và tăng coupling |
| Bộ điều phối gồm vài lời gọi sang payment, inventory, email trong cùng use case | Có thể gắn kết theo **trách nhiệm điều phối**; xem chi tiết nghiệp vụ có bị nhúng vào đó không |
| Nhiều hàm thuần không dùng chung field nhưng đều là bước của một thuật toán rõ ràng | Xem dòng dữ liệu và mục đích thay vì kết luận từ LCOM |
| Hai thành phần tính toán trông giống nhau nhưng có chính sách/nhịp thay đổi khác | Có thể giữ riêng để tránh abstraction sai; chỉ gom phần thật sự chung |
| Một lớp có nhiều phụ thuộc nhưng hầu như không bao giờ thay và test ổn định | Ghi nhận để quan sát, ưu tiên việc có lợi ích cụ thể hơn |

**Không cải thiện cohesion bằng cách chia mọi lớp thành hàng chục lớp một phương thức.** Thiết kế đó có thể làm việc đọc mã và sửa tính năng phải nhảy qua quá nhiều tệp. Mục tiêu là một ranh giới mà người phát triển hiểu được *ai sở hữu quy tắc nào* và *thay một quy tắc ảnh hưởng đến đâu*.

## 9. Bài tập vận dụng và tự đánh giá

**Bài tập 1 — Long Method hay một pipeline gắn kết?** Hàm `parseImportFile` gồm 90 dòng: đọc bản ghi, chuẩn hóa ngày tháng, kiểm tra định dạng, tạo danh sách lỗi và trả kết quả import. Các bước nối đầu ra với đầu vào và cùng phục vụ mục tiêu nhập dữ liệu. Bạn sẽ dựa vào bằng chứng nào trước khi Extract Method?

*Gợi ý:* Xem tên và ranh giới từng bước, độ phức tạp nhánh, test biên, tác dụng phụ, luồng dữ liệu chia sẻ. Có thể tách các bước thuần để dễ test; độ dài 90 dòng tự nó chưa đủ kết luận cohesion thấp.

**Bài tập 2 — Large Class có nhiều lý do thay đổi.** `CustomerService` vừa quản lý địa chỉ, đánh giá điểm tín dụng, gửi email marketing và sinh báo cáo bán hàng. Vẽ bảng bốn nhóm chức năng với dữ liệu sử dụng, bên chịu trách nhiệm và lý do đổi. Nhóm nào có thể giữ cùng một domain policy, nhóm nào nên tách?

*Gợi ý:* Phân biệt miền khách hàng với chính sách tín dụng, truyền thông và báo cáo; tránh tạo một `CustomerService` khác to tương tự dưới tên mới.

**Bài tập 3 — Feature Envy hay điều phối đúng chỗ?** `CheckoutUseCase` gọi `stock.reserve`, `pricing.quote`, `payment.charge`, `order.save` theo một transaction. Hàm không đọc trường nội bộ của các dịch vụ. Có đủ lý do Move Method vào `Order` không?

*Gợi ý:* Chưa đủ. Phối hợp nhiều dịch vụ có thể chính là trách nhiệm của use case. Hãy xem nó có chứa quy tắc định giá/kiểm tồn chi tiết hay chỉ gọi hợp đồng phù hợp.

**Bài tập 4 — Đọc bằng chứng.** LCOM của một lớp tăng sau refactoring, nhưng việc cập nhật chính sách phí đã giảm từ bốn điểm sửa về một và các test nghiệp vụ chạy độc lập. Kết luận refactoring thất bại có hợp lý không?

*Gợi ý:* Không nên kết luận chỉ từ một chỉ số. Kiểm tra công thức, vai trò của các lớp, rủi ro coupling và hành vi; mục tiêu thiết kế có thể đã cải thiện dù phép đo dựa trên trường dữ liệu thay đổi theo hướng khác.

### Phiếu ghi nhận ngắn cho một ứng viên cohesion thấp

```text
Đơn vị:             OrderManager
Quan sát:           Tính tổng tiền, gửi email, xuất CSV nằm cùng lớp
Giả thuyết:         Ba nhóm có các lý do thay đổi độc lập
Bằng chứng cần có:  PR đổi mẫu email/CSV/giá; các test cần dựng gì?
Phản chứng:         Lớp chỉ là facade điều phối use case, không giữ chi tiết
Hành vi phải giữ:   Giá trị tiền, nội dung email, thứ tự/định dạng CSV, lỗi
Thử refactor:       Tách calculator / sender / exporter theo hợp đồng
Tiêu chí thành công: Thay chính sách riêng; test cô lập; không tăng coupling xấu
Quyết định:         Chỉ tách khi giả thuyết được xác nhận và lợi ích rõ
```

## Ghi nhớ

**Cohesion tốt nghĩa là các phần bên trong cùng phục vụ một trách nhiệm có ý nghĩa**, không phải đơn thuần cùng dùng một kiểu dữ liệu, cùng được đặt tên theo một thực thể hay cùng nằm trong một file. Khi nghi ngờ **Long Method, Large Class, Feature Envy, Divergent Change hoặc Shotgun Surgery**, hãy lập bản đồ trách nhiệm, xem những lý do thay đổi độc lập, đối chiếu bằng **ngữ cảnh, test, lịch sử và chỉ số**, rồi mới chọn refactoring. Một thay đổi thiết kế đáng giữ phải làm việc sửa mã **dễ hiểu, dễ kiểm chứng và ít lan truyền rủi ro hơn** trong khi bảo vệ hành vi nghiệp vụ đã xác nhận.
