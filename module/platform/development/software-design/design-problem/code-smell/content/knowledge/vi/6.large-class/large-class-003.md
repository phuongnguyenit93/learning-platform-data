# Nhận diện lớp trung tâm xử lý quá nhiều nghiệp vụ hoặc chi tiết kỹ thuật

Trong một hệ thống bán hàng, lớp `CommerceManager` có thể là nơi mọi thay đổi đều đi qua: đổi quy tắc giảm giá phải sửa nó, đổi mẫu email cũng sửa nó, thêm định dạng báo cáo lại sửa nó, và đổi cơ chế lưu dữ liệu vẫn sửa nó. Dần dần, lớp này trở thành nơi rất nhiều nhóm dự án phải cùng chạm vào, dù mỗi nhóm đang làm một công việc khác nhau. Đó là một biểu hiện đáng điều tra của **Large Class** (lớp quá lớn), đôi khi được gọi là **God Class/God Object**.

Bài học thuộc chương **Lớp quá lớn** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**; đánh giá rủi ro về trách nhiệm và khả năng bảo trì bằng ngữ cảnh, test, chỉ số; từ đó chọn refactoring phù hợp. Bài này tập trung vào cách nhận biết một **lớp trung tâm đang nắm quá nhiều quyết định nghiệp vụ hoặc chi tiết kỹ thuật**, đồng thời tránh nhầm nó với một thành phần điều phối có trách nhiệm rõ ràng.

Sau bài này, bạn có thể:

1. Phân biệt **lớp có nhiều dòng** với **lớp có nhiều lý do thay đổi độc lập**.
2. Phát hiện dấu hiệu lớp vừa quyết định giá, quyền, tồn kho, báo cáo, vừa xử lý database, định dạng và thông báo.
3. Thu thập bằng chứng từ **nhóm phương thức, dependency, lịch sử thay đổi và chi phí kiểm thử**.
4. Xem xét khi nào một **application service, facade hoặc orchestrator** có nhiều cộng tác viên mà vẫn hợp lý.
5. Lập giả thuyết phân chia trách nhiệm và lựa chọn **Extract Class, Move Method, Extract Function** một cách có kiểm chứng.

## 1. Lớp quá lớn: vấn đề là trách nhiệm, không chỉ số dòng

**Large Class** là một code smell xuất hiện khi một lớp ôm nhiều dữ liệu, phương thức hoặc **trách nhiệm không gắn kết**, khiến người đọc khó hiểu và mỗi thay đổi dễ gây tác động ngoài dự kiến. Kích thước lớn là một **tín hiệu**; nguyên nhân quan trọng hơn thường là thiếu **cohesion** (độ gắn kết giữa các hành vi cùng phục vụ một mục đích) và phụ thuộc quá nhiều hướng (**coupling**).

Ví dụ:

- Lớp `Invoice` có 300 dòng đều mô tả một mô hình hóa đơn, các bất biến và hành vi liên quan chặt chẽ. Lớp này **chưa chắc** mắc Large Class.
- Lớp `CommonService` chỉ 120 dòng nhưng vừa kiểm tra phân quyền, tính giảm giá, xuất CSV và gửi thông báo. Nó có **nhiều lý do thay đổi độc lập** và đáng điều tra.
- Lớp `CheckoutCoordinator` gọi các thành phần giá, tồn kho, lưu đơn và gửi biên nhận để hoàn thành **một use case checkout**. Số dependency có thể cao nhưng hành vi điều phối có một mục đích rõ; không tự động là Large Class.

Không có ngưỡng phổ quát kiểu “hơn 500 dòng là God Class” hoặc “có sáu dependency là sai”. Hãy hỏi:

> Khi yêu cầu nghiệp vụ hoặc kỹ thuật thay đổi, **những phần nào trong lớp phải sửa và vì sao**? Các lý do ấy có thuộc cùng một trách nhiệm được mô tả rõ ràng không?

### 1.1. Từ Large Class đến God Class

`God Class` là tên gọi thường dùng cho trường hợp một lớp **biết và điều khiển quá nhiều phần của hệ thống**, là điểm tập trung logic, trạng thái hoặc quyết định mà lẽ ra nên được phân bổ theo các ranh giới hợp lý. Không phải mọi Large Class đều là God Class, và cũng không có bộ tiêu chí đo tuyệt đối cho hai tên gọi.

Một lớp có thể rất lớn vì chứa bảng ánh xạ cố định, thuật toán chuyên biệt hoặc mã được sinh ra tự động. Những lớp này không nhất thiết là vấn đề phân chia trách nhiệm. Ngược lại, lớp trung tâm nhỏ nhưng liên tục đọc/ghi trạng thái của nhiều subsystem và tự đưa ra những quyết định không thuộc nó có thể đáng lo hơn.

### 1.2. Hai dạng “ôm quá nhiều” thường gặp

| Dạng tập trung | Biểu hiện | Vì sao đáng điều tra? |
| --- | --- | --- |
| **Nhiều nghiệp vụ** | Một lớp tự tính giá, xác định quyền, quản lý khuyến mãi, cập nhật tồn kho, tổng hợp doanh thu | Các quy tắc thay đổi theo những người sở hữu và chu kỳ khác nhau |
| **Nhiều chi tiết kỹ thuật** | Cùng lớp tự viết SQL, định dạng CSV/HTML, gọi API, retry, dựng đường dẫn file, cấu hình SMTP | Thay driver, định dạng xuất hoặc cơ chế gửi có thể buộc sửa logic nghiệp vụ |
| **Trộn nghiệp vụ với kỹ thuật** | Phương thức checkout vừa quyết định chiết khấu vừa dựng câu SQL và HTML email | Test một quy tắc phải chuẩn bị nhiều dependency; dễ làm hỏng thứ không liên quan |

Hai dạng đầu có thể cùng xuất hiện trong **cùng một lớp**. Khi đó, nên ghi nhiều bằng chứng cụ thể thay vì kết luận chung “lớp này quá to”.

## 2. Dấu hiệu nhận diện khi đọc một lớp trung tâm

### 2.1. Tên lớp mơ hồ đi kèm trách nhiệm rộng

Những tên như `EverythingManager`, `CoreService`, `DataHelper`, `SystemProcessor` có thể là dấu hiệu lớp không có phạm vi rõ. Tuy nhiên, chỉ nhìn tên không đủ để kết luận; `PaymentService` hoặc `OrderFacade` là tên hợp lý nếu dự án có quy ước rõ về trách nhiệm của chúng.

Hãy đọc **public methods**, kiểu dữ liệu mà lớp giữ và các dependency nó nhận:

~~~text
CommerceManager
  calculateDiscount()
  checkout()
  renderReceiptHtml()
  exportRevenueCsv()
  sendPromotionEmail()
  migrateLegacyOrders()
~~~

Các phương thức này có thể đang thuộc các nhu cầu khác nhau: định giá, xử lý đơn, trình bày biên nhận, báo cáo, chiến dịch marketing và chuyển đổi dữ liệu. Nếu tất cả thật sự nằm trong một lớp, cần đặt câu hỏi vì sao các chức năng này phải sống chung.

### 2.2. Một thay đổi nhỏ đụng nhiều vùng trong lớp

Khi sửa quy tắc chiết khấu, developer phải xem cả phần báo cáo doanh thu và gửi email vì tất cả chia sẻ các biến trạng thái hoặc helper khó tách biệt. Khi đổi mẫu email, test giá lại thất bại do phụ thuộc chung. Đây là dấu hiệu các trách nhiệm **đang dính nhau hơn mức cần thiết**.

Việc một lớp thay đổi nhiều lần **không tự chứng minh** nó quá lớn. Đối tượng miền quan trọng có thể thay đổi thường xuyên một cách hợp lý. Cần phân loại các lần sửa theo **lý do**, không chỉ tổng số commit.

### 2.3. Cấu trúc phương thức–dữ liệu chia thành các cụm

Ví dụ lớp giữ `discountRules`, `invoiceTemplate`, `databaseConnection`, `csvColumnMappings`. Một nhóm method chỉ dùng `discountRules`, nhóm khác chỉ dùng `invoiceTemplate` và nhóm khác nữa chỉ dùng `csvColumnMappings`. Những **cụm sử dụng field gần như tách biệt** có thể là ứng viên phân chia trách nhiệm.

Ngược lại, trong một lớp mô hình hóa đơn, hầu hết method cùng bảo vệ các bất biến `lines`, `currency`, `taxPolicy`. Việc chúng dùng chung nhiều field có thể cho thấy cohesion tốt dù số phương thức lớn.

### 2.4. Test phải dựng cả thế giới

Một test đơn giản cho công thức tính giá mà vẫn phải mock email gateway, cấu hình database, storage, queue và HTTP client là dấu hiệu phần tính giá có thể bị buộc vào lớp hoặc constructor quá rộng. Xem xét liệu có thể test phép tính bằng dữ liệu vào/ra, tách khỏi IO hay không.

Nhưng **nhiều mock không tự chứng minh Large Class**. Một test tích hợp của use case checkout có lý do chính đáng để tạo hoặc thay thế nhiều cộng tác viên. Cần xem *đang test chính sách giá hay đang test cả quy trình checkout*.

### 2.5. Mức độ phụ thuộc và hiệu ứng lan truyền

Một lớp trung tâm có thể import hàng chục thành phần từ nhiều khu vực; sửa hợp đồng của lớp khiến nhiều nơi gọi phải đổi. Số dependency cao là tín hiệu cần xem thêm:

- **Fan-out:** lớp trực tiếp phụ thuộc bao nhiêu loại hệ thống hoặc module?
- **Fan-in:** bao nhiêu thành phần phải đi qua lớp để thực hiện tác vụ?
- **Coupling về thay đổi:** các thành phần nào thường phải sửa cùng một yêu cầu?
- **Cohesion về trách nhiệm:** các method có cùng phục vụ một mục tiêu rõ không?

Những chỉ số này hữu ích để **tìm điểm nóng**, không phải để tự động ra quyết định tách lớp.

## 3. Ví dụ: một CommerceManager giữ nhiều trách nhiệm

Xét một ví dụ TypeScript rút gọn. Hệ thống cần tra cứu khách hàng, tính tiền, giữ tồn kho, lưu đơn, gửi biên nhận và xuất báo cáo doanh thu. Các interface sau là hợp đồng giả định; chúng giúp tập trung vào **thiết kế lớp**, chưa phải một hệ thống thương mại hoàn chỉnh.

~~~typescript
type OrderLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

type Customer = {
  id: string;
  email: string;
  active: boolean;
  tier: "STANDARD" | "GOLD";
};

type CheckoutInput = {
  customerId: string;
  lines: OrderLine[];
  deliveryZone: "LOCAL" | "REMOTE";
};

type RevenueRow = { day: string; amountVnd: number };

interface Database {
  findCustomer(id: string): Promise<Customer | null>;
  saveOrder(order: {
    customerId: string;
    totalVnd: number;
  }): Promise<string>;
  getRevenueRows(month: string): Promise<RevenueRow[]>;
}

interface Inventory {
  reserve(lines: OrderLine[]): Promise<void>;
}

interface Mailer {
  send(to: string, subject: string, html: string): Promise<void>;
}
~~~

### 3.1. Bản thiết kế cần xem xét

~~~typescript
class CommerceManager {
  constructor(
    private readonly db: Database,
    private readonly inventory: Inventory,
    private readonly mailer: Mailer
  ) {}

  // Quy tắc nghiệp vụ về giá.
  calculateTotalVnd(
    lines: OrderLine[],
    tier: Customer["tier"],
    zone: CheckoutInput["deliveryZone"]
  ): number {
    const subtotalVnd = lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    const discountedVnd =
      tier === "GOLD" ? Math.round(subtotalVnd * 0.9) : subtotalVnd;
    return discountedVnd + (zone === "REMOTE" ? 50_000 : 0);
  }

  // Điều phối đơn hàng, đồng thời tự tạo HTML biên nhận.
  async checkout(input: CheckoutInput) {
    const customer = await this.db.findCustomer(input.customerId);
    if (!customer || !customer.active) {
      throw new Error("Customer unavailable");
    }
    if (input.lines.length === 0) {
      throw new Error("Cart is empty");
    }
    const totalVnd = this.calculateTotalVnd(
      input.lines, customer.tier, input.deliveryZone
    );

    await this.inventory.reserve(input.lines);
    const orderId = await this.db.saveOrder({
      customerId: customer.id,
      totalVnd
    });

    const receiptHtml = "<p>Total: " + totalVnd + " VND</p>";
    await this.mailer.send(
      customer.email, "Order receipt", receiptHtml
    );
    return { orderId, totalVnd };
  }

  // Một yêu cầu khác: truy xuất và định dạng báo cáo CSV.
  async exportRevenueCsv(month: string): Promise<string> {
    const rows = await this.db.getRevenueRows(month);
    return [
      "day,amountVnd",
      ...rows.map(row => row.day + "," + row.amountVnd)
    ].join("\n");
  }
}
~~~

Lớp chỉ có ba public methods trong đoạn mã, nhưng đã đan xen nhiều loại công việc:

| Vùng code | Loại trách nhiệm | Loại yêu cầu làm nó thay đổi |
| --- | --- | --- |
| `calculateTotalVnd()` | Chính sách tính giá: ưu đãi GOLD, phí vùng xa | Đổi chiết khấu, thêm mã giảm, sửa biểu phí |
| `checkout()` | Điều phối use case đặt hàng | Đổi luồng checkout, xử lý thất bại, chính sách giữ kho |
| Chuỗi `receiptHtml` trong checkout | Định dạng nội dung biên nhận | Đổi mẫu email, đa ngôn ngữ, thiết kế HTML |
| `exportRevenueCsv()` | Truy vấn và trình bày báo cáo | Đổi cột CSV, quy tắc xuất file, nguồn dữ liệu báo cáo |

**Dấu hiệu đáng chú ý:** nhu cầu xuất báo cáo tháng và thay mẫu email có thể hoàn toàn độc lập với chính sách giá của đơn hàng. Khi chúng cùng ở `CommerceManager`, lớp có **nhiều lý do thay đổi** và tên `CommerceManager` không cho biết ranh giới rõ ràng.

**Điều chưa được chứng minh:** ví dụ chưa có dữ liệu lịch sử commit, tần suất thay đổi hoặc rủi ro thực tế khi nhiều người cùng sửa lớp. Đây là **ứng viên Large Class có cơ sở thiết kế**; chưa đủ để khẳng định mọi dự án có cấu trúc tương tự đều gặp vấn đề nghiêm trọng.

Vì bài tập tập trung vào trách nhiệm, ví dụ cố ý đơn giản hóa transaction, nguồn giá sản phẩm và việc gửi email. Trong hệ thống thật cần xác thực dữ liệu, kiểm soát quyền, đảm bảo tồn kho và có chiến lược lỗi/khôi phục riêng. Việc refactor Large Class **không tự khắc phục** những vấn đề đó.

## 4. Phân biệt lớp trung tâm hợp lý với lớp ôm đồm

Cùng một chức năng checkout có thể phải liên hệ giá, tồn kho, dữ liệu đơn và email. Việc có nhiều dependency **không đồng nghĩa** một lớp đang sở hữu quá nhiều trách nhiệm. Câu hỏi quan trọng là **lớp điều phối hay tự ra các quyết định thuộc về nhiều khu vực khác nhau?**

### 4.1. Khi lớp trung tâm là orchestrator có mục đích

Một `CheckoutService` có thể có trách nhiệm duy nhất: **hoàn thành use case checkout theo đúng trình tự và hợp đồng**. Nó gọi `PricingPolicy`, `Inventory`, `OrderRepository` và `ReceiptSender`; mỗi cộng tác viên sở hữu chi tiết của mình. Chẳng hạn:

~~~typescript
class CheckoutService {
  constructor(
    private readonly pricing: PricingPolicy,
    private readonly inventory: Inventory,
    private readonly orders: OrderRepository,
    private readonly receipts: ReceiptSender
  ) {}

  async checkout(input: CheckoutCommand): Promise<CheckoutResult> {
    const totalVnd = this.pricing.quoteTotalVnd(input);
    await this.inventory.reserve(input.lines);
    const orderId = await this.orders.save(input, totalVnd);
    await this.receipts.send(orderId, totalVnd);
    return { orderId, totalVnd };
  }
}
~~~

Đây là **phác thảo kiến trúc** với các kiểu `PricingPolicy`, `OrderRepository`, `ReceiptSender`, `CheckoutCommand` và `CheckoutResult` đóng vai trò hợp đồng giả định. Nó không phải phần ghép có thể biên dịch trực tiếp với ví dụ ở mục 3. Trong hệ thống thật, xác thực khách hàng và các bước nghiệp vụ khác vẫn phải hiện diện ở một ranh giới phù hợp; không nên bỏ chúng chỉ để hàm ngắn hơn.

Điều làm `CheckoutService` có khả năng gắn kết là **một lý do thay đổi chính**: trình tự xử lý checkout. Thêm một hình thức khuyến mãi lý tưởng chỉ làm thay đổi `PricingPolicy`, đổi HTML chỉ làm thay đổi `ReceiptSender` hoặc renderer tương ứng. Luồng điều phối chỉ thay đổi nếu hợp đồng checkout cũng thay đổi.

### 4.2. Bảng phân biệt

| Tiêu chí | Điều phối có trách nhiệm rõ | Lớp trung tâm ôm đồm |
| --- | --- | --- |
| **Mục đích** | Hoàn thành một use case hoặc cung cấp một giao diện facade nhất quán | “Làm mọi việc liên quan đến commerce” |
| **Quyết định nghiệp vụ** | Gọi chủ sở hữu quy tắc; chỉ chứa logic điều phối cần thiết | Tự giữ nhiều chính sách độc lập |
| **Chi tiết kỹ thuật** | Giao việc cho các adapter/repository/renderer có hợp đồng | Tự thao tác SQL, template HTML, định dạng CSV, transport |
| **Lý do thay đổi** | Chủ yếu khi quy trình điều phối đổi | Khi giá, báo cáo, email, lưu trữ và nhiều chủ đề khác đổi |
| **Kiểm thử** | Test thứ tự và kết quả cộng tác; chính sách test riêng | Test một quy tắc phải dựng nhiều dependency không liên quan |
| **Cấu trúc code** | Luồng chính rõ, các bước có tên | Nhiều method/field thuộc các cụm riêng biệt |

Một facade có thể cố ý cung cấp API thống nhất cho người dùng, và một composition root có thể cố ý biết nhiều thành phần để **khởi tạo dependency**. Cần đánh giá theo **vai trò kiến trúc**: thành phần ấy có phải **chủ sở hữu mọi quy tắc** không, hay chỉ là điểm kết nối các phần?

## 5. Chẩn đoán Large Class bằng “lý do thay đổi”

Một kỹ thuật đơn giản là lập **bản đồ trách nhiệm**. Với từng public method hoặc cụm hành vi, ghi: nó xử lý tri thức nào, phụ thuộc gì, ai yêu cầu thay đổi, và test nào phải chạy. Không cần hiểu toàn bộ hệ thống ngay lần đầu; bắt đầu bằng các luồng thay đổi thường gặp.

### 5.1. Bản đồ thay đổi cho CommerceManager

| Thay đổi giả định | Vùng code đang phải chạm | Chủ sở hữu tri thức hợp lý | Rủi ro nếu để tập trung |
| --- | --- | --- | --- |
| GOLD giảm 8% thay vì 10% | `calculateTotalVnd` | Chính sách định giá/khuyến mãi | Khi sửa giá dễ va vào thay đổi checkout và biên nhận |
| Đổi phí giao REMOTE | `calculateTotalVnd` | Chính sách vận chuyển hoặc định giá | Quy tắc giá và phí bị gắn chặt |
| Biên nhận hỗ trợ hai ngôn ngữ | `checkout` tạo `receiptHtml` | Bộ dựng nội dung biên nhận | Sửa giao diện thông báo trong luồng giao dịch |
| Báo cáo doanh thu thêm cột | `exportRevenueCsv` | Báo cáo và xuất dữ liệu | Thay định dạng báo cáo buộc sửa cùng lớp checkout |
| Cần gửi biên nhận bất đồng bộ | `checkout` và cơ chế gửi | Quy trình checkout + hệ thống thông báo | Rủi ro thay đổi retry, thứ tự và tính nhất quán |

**Đây là các giả định để phân tích**, không phải lịch sử thật của repository. Với hệ thống thật, hãy lấy vài PR đại diện cho từng loại thay đổi và xác nhận **ai sửa chỗ nào, tại sao, điều gì bị ảnh hưởng**.

### 5.2. Nhìn method–field affinity

Có thể tạo ma trận sơ bộ: hàng là phương thức, cột là dữ liệu hoặc dependency. Đánh dấu nơi dùng:

| Phương thức | DB khách hàng/đơn | Tồn kho | Mailer | Quy tắc giá | Định dạng CSV |
| --- | :---: | :---: | :---: | :---: | :---: |
| `calculateTotalVnd` |  |  |  | ✓ |  |
| `checkout` | ✓ | ✓ | ✓ | ✓ |  |
| `exportRevenueCsv` | ✓ |  |  |  | ✓ |

Ma trận cho thấy `checkout` giao tiếp với nhiều phần để hoàn tất use case, trong khi `calculateTotalVnd` và `exportRevenueCsv` theo đuổi hai mục tiêu khác nhau. Nếu một lớp còn chứa nhiều nhóm method tương tự nhưng rất ít chia sẻ **bất biến nghiệp vụ**, đó là gợi ý để điều tra cohesion.

Tuy nhiên, **ít field dùng chung chưa chắc là thiếu cohesion** trong lớp có thiết kế stateless, và **nhiều field dùng chung chưa chắc là gắn kết tốt** nếu mọi method cùng truy cập một `context` khổng lồ. Ma trận này là công cụ đặt câu hỏi, không phải định lý.

### 5.3. Lần theo một yêu cầu thay đổi thực tế

Hãy lấy một thay đổi gần đây, chẳng hạn “đổi định dạng biên nhận”. Kiểm tra:

1. Những phần nào của `CommerceManager` đã sửa?
2. Test cho định giá hoặc báo cáo có bị sửa/bị lỗi vì ranh giới chung không?
3. Vì sao renderer phải nằm trong checkout, hay chỉ vì tiện viết lúc đầu?
4. Cách tách renderer sẽ giảm **phần code phải đọc, hiểu, review** ở các lần thay đổi sau như thế nào?

Lặp lại với thay đổi giá và thay đổi báo cáo. Nếu ba yêu cầu độc lập luôn cùng đi vào một file/lớp và khó cô lập kiểm thử, bằng chứng về **nhiều lý do thay đổi** sẽ mạnh hơn nhiều so với chỉ đếm dòng.

## 6. Chỉ số hỗ trợ tìm lớp đáng điều tra

Chỉ số nên được xem dưới dạng **tập hợp dấu hiệu** và đối chiếu với một mốc phù hợp của dự án. Chúng không tự kết luận thiết kế đúng hay sai.

| Chỉ số/quan sát | Câu hỏi nó giúp trả lời | Điểm dễ diễn giải sai |
| --- | --- | --- |
| LOC, số phương thức và thuộc tính | Lớp có lớn bất thường so với các lớp cùng vai trò không? | Lớp ánh xạ dữ liệu hoặc code sinh tự động có thể dài hợp lý |
| LCOM và các thước đo cohesion | Các nhóm method có ít liên hệ về dữ liệu không? | Biến thể LCOM khác nhau; lớp stateless có thể bị đo khó diễn giải |
| Fan-out và số loại dependency | Lớp phải biết bao nhiêu subsystem? | Orchestrator/composition root có thể cần biết nhiều cộng tác viên |
| Fan-in, số call site | Bao nhiêu nơi đang phụ thuộc vào lớp? | API facade được dùng rộng có thể là chủ ý tốt |
| Cyclomatic/cognitive complexity của methods | Có các phương thức khó theo dõi bên trong lớp không? | Long Method và Large Class là hai câu hỏi khác nhau |
| Change frequency, code churn | Lớp có thường xuyên thay đổi, dễ xảy ra xung đột không? | Code quan trọng được phát triển tích cực thường có churn cao |
| Co-change theo PR và chủ đề | Nhiều nhóm trách nhiệm có bị kéo vào các thay đổi cùng lúc không? | PR đổi API hoặc migration có thể sửa nhiều file chính đáng |
| Chi phí setup test, số mock không liên quan | Test một quy tắc có bị lệ thuộc quá nhiều cơ sở hạ tầng không? | Integration test cố ý kiểm tra nhiều thành phần |

**Cách dùng tốt:** dùng các chỉ số để chọn nơi đọc, rồi tìm bằng chứng từ trách nhiệm và nhu cầu thay đổi. **Cách dùng kém:** áp ngưỡng `LOC > N` rồi tự động trích xuất mỗi vài phương thức thành một lớp mới.

Có thể ghi “đường cơ sở” cho một điểm nóng: số nhóm trách nhiệm độc lập, số nơi cần sửa trong hai lần thay đổi gần nhất, số mock không liên quan trong test chính sách và số lớp phụ thuộc trực tiếp. Sau refactor, so sánh xem khả năng cô lập thay đổi/test có cải thiện thực sự không.

## 7. Ví dụ ranh giới trách nhiệm sau khi phân tích

Nếu xác nhận giá, xuất báo cáo và dựng biên nhận có vòng đời thay đổi riêng, một phương án là tổ chức lại như sau:

~~~mermaid
flowchart TD
  UI["API / Use case caller"] --> CHECKOUT["CheckoutService: điều phối đơn"]
  CHECKOUT --> PRICE["PricingPolicy: tính giá"]
  CHECKOUT --> INV["Inventory: giữ hàng"]
  CHECKOUT --> ORD["OrderRepository: lưu đơn"]
  CHECKOUT --> REC["ReceiptSender: gửi biên nhận"]
  REC --> RENDER["ReceiptRenderer: nội dung"]
  REPORT["RevenueReportService"] --> QUERY["RevenueQuery: dữ liệu báo cáo"]
  REPORT --> CSV["RevenueCsvFormatter: định dạng CSV"]
~~~

Đây là **sơ đồ ứng viên**, không phải lệnh phải tạo bảy class. Nếu `PricingPolicy` không có state, có thể dùng hàm thuần. Nếu biên nhận chỉ là chuỗi cố định, một hàm renderer đơn giản có thể đủ. Lựa chọn phụ thuộc độ phức tạp, vòng đời thay đổi và khả năng kiểm thử.

### 7.1. Tách chính sách tính giá

Với kiểu dữ liệu ở mục 3, phép tính giá có thể tách thành hàm thuần:

~~~typescript
function calculateQuotedTotalVnd(
  lines: OrderLine[],
  tier: Customer["tier"],
  zone: CheckoutInput["deliveryZone"]
): number {
  const subtotalVnd = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  const discountedVnd =
    tier === "GOLD" ? Math.round(subtotalVnd * 0.9) : subtotalVnd;
  return discountedVnd + (zone === "REMOTE" ? 50_000 : 0);
}
~~~

Hàm trên **giữ nguyên công thức** trong ví dụ đầu. Việc đặt tên `QuotedTotal` cần đúng với hợp đồng của hệ thống; nếu đây là giá thanh toán đã chốt, tên phải phản ánh điều đó. Khi logic giá được chia sẻ ở nhiều chỗ, cần xác nhận các nơi thực sự dùng **cùng một chính sách và thời điểm định giá**.

### 7.2. Tách định dạng khỏi điều phối checkout

~~~typescript
function renderReceiptHtml(totalVnd: number): string {
  return "<p>Total: " + totalVnd + " VND</p>";
}

class CheckoutService {
  constructor(
    private readonly db: Database,
    private readonly inventory: Inventory,
    private readonly mailer: Mailer
  ) {}

  async checkout(input: CheckoutInput) {
    const customer = await this.db.findCustomer(input.customerId);
    if (!customer || !customer.active) {
      throw new Error("Customer unavailable");
    }
    if (input.lines.length === 0) {
      throw new Error("Cart is empty");
    }

    const totalVnd = calculateQuotedTotalVnd(
      input.lines, customer.tier, input.deliveryZone
    );
    await this.inventory.reserve(input.lines);
    const orderId = await this.db.saveOrder({
      customerId: customer.id,
      totalVnd
    });
    await this.mailer.send(
      customer.email,
      "Order receipt",
      renderReceiptHtml(totalVnd)
    );
    return { orderId, totalVnd };
  }
}
~~~

Điểm chính là `CheckoutService` không còn tự định nghĩa quy tắc tính giá hoặc cú pháp HTML. Tuy nhiên, nó vẫn phải điều phối thao tác giữ tồn kho, lưu đơn, gửi biên nhận; đó **có thể là trách nhiệm đúng** của use case checkout.

### 7.3. Đưa việc xuất báo cáo sang ranh giới riêng

~~~typescript
function formatRevenueCsv(rows: RevenueRow[]): string {
  return [
    "day,amountVnd",
    ...rows.map(row => row.day + "," + row.amountVnd)
  ].join("\n");
}

class RevenueReportService {
  constructor(private readonly db: Database) {}

  async exportRevenueCsv(month: string): Promise<string> {
    const rows = await this.db.getRevenueRows(month);
    return formatRevenueCsv(rows);
  }
}
~~~

Giờ việc đổi thứ tự cột CSV có điểm sửa rõ, không phải mở lớp điều phối đơn hàng. Tách `RevenueReportService` có ý nghĩa nếu báo cáo là use case với đời sống riêng; nếu hệ thống rất nhỏ và chỉ xuất một báo cáo, một hàm đơn giản ở module phù hợp cũng có thể đủ.

**Giữ hành vi:** các phiên bản sau refactor giữ thứ tự checkout `findCustomer → validate → calculate → reserve → save → send`, cùng công thức tính giá, thông báo lỗi và chuỗi CSV/HTML trong ví dụ. Đừng đồng thời sửa một lỗi được phát hiện trong code cũ rồi gọi toàn bộ thay đổi đó là “refactor bảo toàn hành vi”; nên tách việc sửa lỗi theo đặc tả khi khả thi.

## 8. Test để bảo đảm phân chia trách nhiệm không làm sai nghiệp vụ

Một lần Extract Class hoặc Move Method có thể làm thay đổi **thứ tự gọi, cách ném lỗi, dữ liệu chuyển giữa các lớp và side effect**. Vì vậy, cần khóa hành vi có ý nghĩa trước khi thay cấu trúc.

### 8.1. Test quy tắc tính giá tách khỏi IO

Ví dụ với Vitest và hàm thuần ở mục 7:

~~~typescript
import { describe, expect, it } from "vitest";

describe("calculateQuotedTotalVnd", () => {
  const lines: OrderLine[] = [
    { sku: "P-01", unitPriceVnd: 100_000, quantity: 2 }
  ];

  it("giữ nguyên tiền hàng cho khách STANDARD vùng LOCAL", () => {
    expect(calculateQuotedTotalVnd(
      lines, "STANDARD", "LOCAL"
    )).toBe(200_000);
  });

  it("giảm 10% tiền hàng GOLD rồi cộng phí REMOTE", () => {
    expect(calculateQuotedTotalVnd(
      lines, "GOLD", "REMOTE"
    )).toBe(230_000);
  });
});
~~~

Ở hệ thống thật nên có test cho **làm tròn**, nguồn giá, thay đổi chính sách, đơn vị tiền, số lượng không hợp lệ và các trường hợp biên mà đặc tả yêu cầu. Các dữ kiện kiểm thử phải đến từ **hợp đồng nghiệp vụ**, không mặc nhiên cho rằng công thức hiện tại luôn đúng.

### 8.2. Test thứ tự side effect của checkout

Test minh họa có thể ghi nhận thứ tự gọi dependency:

~~~typescript
const calls: string[] = [];

const db: Database = {
  findCustomer: async () => {
    calls.push("findCustomer");
    return {
      id: "C-1",
      email: "customer@example.test",
      active: true,
      tier: "GOLD"
    };
  },
  saveOrder: async () => {
    calls.push("saveOrder");
    return "O-1";
  },
  getRevenueRows: async () => []
};

const inventory: Inventory = {
  reserve: async () => { calls.push("reserve"); }
};
const mailer: Mailer = {
  send: async () => { calls.push("send"); }
};

const service = new CheckoutService(db, inventory, mailer);
const result = await service.checkout({
  customerId: "C-1",
  lines: [{ sku: "P-01", unitPriceVnd: 100_000, quantity: 2 }],
  deliveryZone: "REMOTE"
});

expect(result).toEqual({ orderId: "O-1", totalVnd: 230_000 });
expect(calls).toEqual([
  "findCustomer", "reserve", "saveOrder", "send"
]);
~~~

Đoạn này là phần thân test minh họa, giả định đã import các kiểu, `CheckoutService` và `expect` từ môi trường kiểm thử tương ứng. Một test đầy đủ còn phải xác nhận trường hợp khách hàng không tồn tại, giỏ rỗng, lỗi reserve/save/send và dữ liệu thực sự truyền sang từng dependency.

**Lưu ý về giao dịch:** việc reserve thành công nhưng save hoặc send thất bại có thể cần cơ chế bù trừ, outbox hoặc retry trong sản phẩm thực. Đó là yêu cầu thiết kế riêng, không tự động được giải quyết khi tách Large Class. Khi mục tiêu hiện tại là refactor bảo toàn hành vi, trước hết cần ghi nhận chính xác điều hệ thống đang làm và xác minh những thay đổi ngoài phạm vi nếu có.

### 8.3. Test báo cáo độc lập

Phần xuất CSV có thể được kiểm tra không cần dựng inventory và mailer:

~~~typescript
expect(formatRevenueCsv([
  { day: "2026-12-01", amountVnd: 200_000 },
  { day: "2026-12-02", amountVnd: 300_000 }
])).toBe(
  "day,amountVnd\n" +
  "2026-12-01,200000\n" +
  "2026-12-02,300000"
);
~~~

Đây là dấu hiệu tích cực: test định dạng báo cáo **không cần** biết checkout đang diễn ra thế nào. Trong hệ thống thực, phải kiểm tra thêm quy ước CSV, escaping nếu có ký tự đặc biệt, timezone và format số. Ví dụ chỉ dùng hai cột có dữ liệu đơn giản.

## 9. Phương án refactoring nên chọn theo nguyên nhân

Không có một công thức chung “mỗi trách nhiệm một lớp”. Cần chọn thay đổi có bằng chứng và lợi ích cụ thể:

| Phát hiện sau điều tra | Kỹ thuật có thể phù hợp | Điều cần xác minh |
| --- | --- | --- |
| Một cụm field và method chỉ cùng xử lý báo cáo | **Extract Class** / chuyển báo cáo sang module riêng | Cụm này có vòng đời và hợp đồng độc lập thật không? |
| Phương thức tính giá cần nhiều dữ liệu chính sách hơn dữ liệu đơn hàng | **Move Method** hoặc tách **PricingPolicy** | Ai sở hữu quy tắc giá: đơn hàng, khách hàng hay chính sách khuyến mãi? |
| Một hàm lớn trong lớp trộn nhiều mức trừu tượng | **Extract Function/Method** | Bước được tách có một ý định rõ, đầu vào/đầu ra gọn không? |
| Nhiều phương thức dùng chung cùng thuật toán phí giao | Tập trung hóa quy tắc được dùng chung | Các luồng có thật sự chia sẻ chính sách và thời điểm hiệu lực không? |
| Lớp chỉ điều phối nhiều dependency | Có thể **giữ nguyên** lớp và làm rõ tên/hợp đồng | Lớp đã có một use case gắn kết chưa? |
| Lớp phụ thuộc trực tiếp SQL/HTTP/template vì thiếu ranh giới | Tách repository/adapter/renderer hoặc xác lập port | Có giảm coupling tổng thể mà không tạo tầng trừu tượng rỗng không? |

Đặc biệt, đừng mặc định **Move Method** sang `Customer` chỉ vì một method đọc nhiều field của `Customer`: đó có thể còn là nghi vấn **Feature Envy**, cần xác định chủ sở hữu nghiệp vụ. Cũng không nên gom mọi thứ vào `CommonUtils` hoặc tạo hàng chục `Helper` có trách nhiệm không rõ; cách này chỉ di chuyển “God Class” sang nơi khác.

### 9.1. Refactoring theo bước có kiểm chứng

1. **Ghi hiện trạng:** các API công khai, hợp đồng nghiệp vụ, thứ tự side effect, hành vi lỗi và người dùng của lớp.
2. **Phân nhóm trách nhiệm:** đánh dấu các cụm pricing, order orchestration, receipt rendering, reporting, persistence… dựa trên code và lịch sử thay đổi.
3. **Chọn nhóm tách ít rủi ro:** thường bắt đầu từ phép tính hoặc formatter thuần, có thể test độc lập.
4. **Giữ hành vi:** viết test characterization khi thiếu test; chạy test liên quan và so sánh đầu vào/đầu ra trước–sau.
5. **Đổi ranh giới từng bước:** dùng Extract Function, Move Method hoặc Extract Class; chuyển call site và dependency cần thiết.
6. **Kiểm tra coupling:** tránh import vòng, dependency đi ngược tầng, context object quá rộng và public API bị thay đổi ngoài ý muốn.
7. **Đánh giá lại:** sửa một quy tắc giá còn cần mở lớp báo cáo không? Test báo cáo còn phải mock mailer không?

Nếu thay đổi liên quan public API, serialization, dependency injection, transaction hoặc concurrency, cần kế hoạch tương thích và xác minh sâu hơn. Việc tách lớp không nên vô tình đổi thứ tự xử lý hoặc tạo rủi ro dữ liệu.

## 10. Những bẫy khi chẩn đoán và tách lớp

### Bẫy A — Chỉ đo dòng hoặc số dependency

Một class 800 dòng chưa chắc là God Class. Một composition root 30 dòng có thể phụ thuộc 20 adapter do chức năng của nó là cấu hình ứng dụng. Tương tự, một class 100 dòng với năm trách nhiệm không liên quan vẫn đáng xem.

### Bẫy B — Tách mỗi method thành một class

~~~text
CommerceManager
  ├── CalculateTotalClass
  ├── SaveOrderClass
  ├── FormatCsvClass
  └── SendReceiptClass
~~~

Nếu chỉ đổi từ method sang lớp có tên chung mà không xác định quyền sở hữu dữ liệu hoặc mục tiêu thay đổi, hệ thống sẽ có nhiều class nhỏ với vòng phụ thuộc phức tạp. **Số class tăng** không đồng nghĩa **cohesion tốt hơn**.

### Bẫy C — Di chuyển toàn bộ logic vào một Facade mới

~~~text
CommerceManager → CommerceFacade → CommerceCore → CommerceHelper
~~~

Nếu tầng nào cũng chỉ chuyển tiếp lời gọi, còn mọi quyết định vẫn tập trung và phụ thuộc ngược vào nhau, rủi ro bảo trì chưa giảm. Facade hữu ích khi nó cung cấp **giao diện ổn định**, còn trách nhiệm bên dưới đã được tách hợp lý.

### Bẫy D — Xem một lớp quản lý transaction là sai

Một use case có thể phải đảm bảo thứ tự cập nhật nhiều nguồn dữ liệu. Lớp điều phối transaction không nhất thiết là God Class nếu nó không ôm chi tiết chính sách của mọi subsystem. Tách máy móc có thể phá ranh giới nhất quán dữ liệu.

### Bẫy E — Tách trước khi biết vì sao các method ở cùng nhau

Có những hành vi cần cùng bảo vệ **một bất biến**. Ví dụ các phương thức `reserve`, `release`, `availableQuantity` của mô hình tồn kho có thể nên nằm gần nhau. Di chuyển mỗi method sang một service riêng có thể khiến bất biến khó giữ và tăng giao tiếp giữa các đối tượng.

### Bẫy F — Nhầm Large Class với bug chức năng hoặc bảo mật

Large Class mô tả rủi ro cấu trúc. Nếu checkout đang tính sai tiền, đó là **bug** cần test và sửa theo yêu cầu. Nếu thiếu kiểm tra quyền hoặc đầu vào không tin cậy đi vào thao tác nhạy cảm, đó có thể là **lỗ hổng bảo mật**; đổi tên và tách lớp không chứng minh đã khắc phục. Cùng một lớp có thể chứa nhiều loại vấn đề, và mỗi loại cần bằng chứng riêng.

## 11. Luyện chẩn đoán: lớp nào thật sự có vấn đề?

Hãy đánh giá các tình huống và ghi **bằng chứng hiện có / điều còn cần xác minh / hướng xử lý khả dĩ**.

**Tình huống A.** `OrderApplicationService` có 150 dòng, constructor nhận `PricingPort`, `InventoryPort`, `OrderRepository` và `EventPublisher`. Nó chỉ có `checkout()` và `cancel()`, chủ yếu điều phối các bước đã có tên.

**Tình huống B.** `CustomerManager` có 600 dòng: tính điều kiện ưu đãi, tạo câu truy vấn SQL, xuất CSV doanh thu, gửi email marketing. Trong ba PR gần đây, thay mẫu email hoặc thay báo cáo đều buộc mở lớp này.

**Tình huống C.** `CurrencyRateTable` chứa 900 dòng dữ liệu ánh xạ được sinh tự động, chỉ expose API truy xuất theo mã tiền.

**Tình huống D.** `SubscriptionCoordinator` có 280 dòng điều phối gia hạn. Ngoài điều phối, nó tự áp dụng công thức tính thuế ở ba phương thức và tự dựng JSON webhook. Một lần đổi thuế từng bỏ sót một chỗ.

**Tình huống E.** `Invoice` là domain entity có 30 phương thức ngắn, tất cả cùng dùng `lines`, `currency`, `status` và bảo vệ quy tắc “không sửa sau khi đã phát hành”.

### Gợi ý đáp án

| Tình huống | Đánh giá có căn cứ | Việc cần làm tiếp |
| --- | --- | --- |
| **A** | Chưa đủ chứng cứ Large Class; một orchestrator có nhiều dependency là hợp lý | Xem phạm vi use case, test, ranh giới transaction; không tách chỉ vì constructor dài |
| **B** | Ứng viên **Large Class mạnh**: nhiều nhóm trách nhiệm và lịch sử thay đổi độc lập | Lập bản đồ method–field, test chính sách và tách báo cáo/email khi ranh giới rõ |
| **C** | Số dòng cao nhưng chưa cho thấy trách nhiệm hỗn tạp | Xem cách sinh dữ liệu, hợp đồng API, chi phí thay đổi; có thể giữ nguyên |
| **D** | Có nghi vấn **Large Class**, thêm **Duplicate Code** của thuế và nguy cơ **Shotgun Surgery** | Kiểm chứng chính sách thuế chung, test các luồng gia hạn; tách công thức/serializer theo quyền sở hữu |
| **E** | Nhiều method có thể vẫn **cohesion cao** quanh một bất biến | Xem lịch sử thay đổi và mức gắn kết; tránh tách làm yếu khả năng bảo vệ bất biến |

Ở tình huống D, cùng một vị trí có thể đồng thời chứa nhiều smell. Nhưng các nhãn cần được xác minh riêng: **Duplicate Code** cần hai hoặc nhiều bản thực thi cùng quy tắc; **Shotgun Surgery** cần dấu vết những lần thay đổi bị phân tán. Đừng suy ra tất cả chỉ từ số dòng.

## 12. Checklist khi review lớp trung tâm

- [ ] Tôi có mô tả được **một mục đích ổn định** của lớp bằng một câu không?
- [ ] Các phương thức có cùng phục vụ mục đích đó, hay chia thành nhóm trách nhiệm độc lập?
- [ ] Lớp đang **điều phối** các thành phần hay **sở hữu** nhiều quyết định nghiệp vụ không liên quan?
- [ ] Lớp có tự xử lý SQL, template, định dạng, transport hoặc cấu hình dù đã có ranh giới chuyên trách?
- [ ] Những thay đổi về giá, báo cáo, thông báo và lưu trữ có thường xuyên cùng phải sửa lớp?
- [ ] Lịch sử PR, method–field affinity, coupling và chi phí test có củng cố giả thuyết không?
- [ ] Nếu là facade/composition root/application service, nhiều dependency có phải hệ quả của vai trò hợp lý?
- [ ] Nếu tách lớp, **chủ sở hữu dữ liệu và bất biến** mới là ai; dependency sẽ đi hướng nào?
- [ ] Test có bảo vệ hành vi, thứ tự side effect, thông báo lỗi và hợp đồng công khai trước/sau thay đổi không?
- [ ] Việc phân chia mới có thật sự giảm số nơi phải sửa, mock không liên quan và phạm vi review hay chỉ tăng số class?

**Điều cần ghi nhớ:** Một lớp trung tâm đáng gọi là **Large Class** khi nó **tập trung nhiều trách nhiệm, quyết định hoặc chi tiết thay đổi độc lập**, khiến bảo trì và kiểm thử khó khăn. Hãy xem **lý do thay đổi, ranh giới sở hữu nghiệp vụ và sự phụ thuộc thực tế**, dùng test và chỉ số để kiểm chứng, rồi tách đúng phần có ích. Số dòng hoặc số cộng tác viên chỉ giúp chỉ đường; quyết định refactoring phải xuất phát từ trách nhiệm của lớp trong hệ thống.
