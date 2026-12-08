# Liên hệ dấu hiệu với nguyên tắc SOLID theo vấn đề cụ thể

## Mục tiêu bài học

Trong chương **Nền tảng thiết kế**, năm nguyên tắc **SOLID** giúp ta lý giải vì sao một thiết kế khó hiểu, khó thay đổi hoặc dễ gây lỗi khi sửa. Nhưng SOLID không phải bộ luật để gán nhãn tự động: cứ thấy **Long Method** là vi phạm SRP, cứ có `if` là vi phạm OCP, hay cứ có `new` là vi phạm DIP. **Code smell là tín hiệu điều tra; SOLID là các góc nhìn để đặt câu hỏi về trách nhiệm, hợp đồng và sự phụ thuộc.**

Bài học này thuộc chủ đề nhận diện **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy** và **Shotgun Surgery** nhằm phát hiện rủi ro bảo trì. Trọng tâm là **liên hệ dấu hiệu với nguyên tắc SOLID theo một vấn đề thay đổi cụ thể**, kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn refactoring.

Sau khi học, bạn có thể:

- Giải thích SRP, OCP, LSP, ISP, DIP bằng **vấn đề thiết kế mà mỗi nguyên tắc giải quyết**, không chỉ bằng tên viết tắt.
- Liên hệ một code smell với **một hoặc nhiều giả thuyết thiết kế**; biết khi nào dấu hiệu không nói lên vi phạm SOLID nào.
- Chẩn đoán ranh giới trách nhiệm, khả năng mở rộng, tính thay thế, hợp đồng giao tiếp và hướng phụ thuộc qua ví dụ cụ thể.
- Chọn refactoring có điều kiện và thiết lập phép kiểm chứng để giữ hành vi.
- Tránh “áp dụng SOLID bằng mọi giá”, dẫn đến lớp trung gian, interface và hệ phân cấp không cần thiết.

## 1. Bắt đầu bằng thay đổi gây khó khăn, rồi mới chọn nguyên tắc

Giả sử một nhóm phải sửa quy tắc chiết khấu tại ba nơi: API checkout, job lập hóa đơn và batch xuất báo cáo. Nhiều khối code giống nhau có thể gợi ý **Duplicate Code** hoặc **Shotgun Surgery**. Tuy vậy, chưa đủ dữ liệu để kết luận cần áp dụng OCP, SRP hay trích xuất một `DiscountService` dùng chung.

Hãy hỏi lần lượt:

1. **Thay đổi cụ thể là gì?** Ví dụ: khách hàng hạng GOLD được giảm thêm 5% cho đơn mới kể từ một ngày hiệu lực.
2. **Phần nào đang buộc phải sửa cùng nhau?** Công thức giá, kiểm tra quyền hưởng ưu đãi, thời điểm áp dụng hay định dạng hóa đơn?
3. **Vì sao phải sửa nhiều nơi?** Logic nghiệp vụ trùng thật hay các hệ thống cố ý sử dụng phiên bản chính sách khác nhau?
4. **Hành vi nào cần giữ?** Số tiền đã chốt trên hóa đơn cũ, mã lỗi API, kết quả làm tròn và tương thích sự kiện.
5. **Ai sở hữu quyết định?** Policy chiết khấu, đối tượng đơn hàng, adapter thanh toán hay lớp điều phối?
6. **Có bằng chứng nào hỗ trợ?** Call sites, test, thay đổi trong lịch sử, sự cố, tài liệu nghiệp vụ và trace.

Quy trình suy luận nên đi theo chiều:

```mermaid
flowchart LR
    A["Dấu hiệu code smell"] --> B["Vấn đề khi thay đổi thật"]
    B --> C["Giả thuyết về trách nhiệm hoặc hợp đồng"]
    C --> D["Nguyên tắc SOLID liên quan"]
    D --> E["Refactoring nhỏ, có điều kiện"]
    E --> F["Test và quan sát lại"]
```

**Không có quan hệ một-một giữa code smell và SOLID.** Một triệu chứng có thể đến từ nhiều nguyên nhân; ngược lại, một thiết kế vi phạm hợp đồng có thể nằm trong một hàm rất ngắn và không có smell rõ ràng.

## 2. Năm nguyên tắc SOLID dưới góc nhìn chẩn đoán

| Nguyên tắc | Câu hỏi cốt lõi | Bằng chứng nên tìm | Không nên suy diễn |
| --- | --- | --- | --- |
| **S — Single Responsibility Principle (SRP)** | Thành phần có những **lý do thay đổi độc lập** nào, xuất phát từ những nhu cầu/chủ thể khác nhau? | Nhóm quy tắc thay đổi riêng, quyền sở hữu bất biến, lịch sử file sửa cùng nhau | “Một lớp chỉ được có một method” |
| **O — Open/Closed Principle (OCP)** | Một biến thể dự kiến có thể được bổ sung mà ít phải sửa phần lõi ổn định hay không? | Các nhánh biến thể lặp lại, tần suất thêm chính sách, hợp đồng policy | “Mọi `if/else` đều sai” |
| **L — Liskov Substitution Principle (LSP)** | Implementation/thể hiện con có giữ hợp đồng mà client mong đợi khi thay thế không? | Tiền điều kiện, hậu điều kiện, bất biến, exception, side effect, contract test | “Cùng interface thì chắc chắn thay thế được” |
| **I — Interface Segregation Principle (ISP)** | Client có bị buộc phụ thuộc vào phương thức mà nó không cần không? | Interface cồng kềnh, mock nhiều method vô dụng, implementation phải ném `UnsupportedOperation` | “Phải tách mỗi method thành một interface” |
| **D — Dependency Inversion Principle (DIP)** | Chính sách cấp cao có phụ thuộc trực tiếp vào chi tiết dễ thay đổi hay cả hai phụ thuộc vào hợp đồng ổn định? | Import tầng hạ tầng trong nghiệp vụ, chi tiết vendor lan rộng, test khó cô lập | “Bất cứ class nào dùng `new` cũng vi phạm DIP” |

SOLID hướng đến **đơn giản hóa thay đổi trong một bối cảnh**, không chứng minh rằng kiến trúc càng nhiều lớp thì càng tốt.

### 2.1. SRP: “Một lý do thay đổi” phải có nghĩa nghiệp vụ

Một `OrderService` điều phối lấy đơn hàng, kiểm tra, lưu DB và phát sự kiện chưa tự động là vi phạm SRP: *điều phối quá trình xác nhận đơn* có thể chính là trách nhiệm của service đó. Dấu hiệu đáng điều tra xuất hiện khi cùng một lớp **sở hữu thêm các quyết định thay đổi độc lập**, chẳng hạn chính sách giá do nhóm Pricing kiểm soát và mẫu email do nhóm Marketing thay đổi.

Các câu hỏi kiểm chứng SRP:

- Có hai quy tắc nào thường thay đổi vì **hai yêu cầu không liên quan**, khiến cùng một file phải sửa?
- Nhóm method nào cần cùng một tập dữ liệu và bảo vệ cùng một bất biến?
- Khi đổi chính sách giá, code thanh toán hoặc thông báo có cần mở lại dù không thay hành vi?
- Tách lớp sẽ **giảm trách nhiệm bị trộn** hay chỉ đổi nơi lưu code rồi tăng gọi qua lại?

Một lớp lớn nhưng thực sự bảo vệ một tập bất biến gắn chặt có thể vẫn là một ranh giới hợp lý. SRP nói về **sự gắn kết của lý do thay đổi**, không áp đặt giới hạn dòng hay số method.

### 2.2. OCP: Chọn đúng trục biến thể

OCP có ích khi hệ thống phải bổ sung nhiều biến thể theo một **hợp đồng ổn định**, ví dụ thêm chiến lược tính phí vận chuyển cho các khu vực. Khi đó, một `ShippingPolicy` có thể giúp bổ sung chính sách mà không liên tục sửa thuật toán điều phối checkout.

Nhưng nếu sản phẩm chỉ có hai trường hợp đơn giản, quy tắc ít thay đổi và không có nhu cầu mở rộng rõ ràng, một `if/else` dễ hiểu có thể tốt hơn hệ thống factory, registry, nhiều interface và lớp con.

**OCP không có nghĩa không bao giờ sửa code cũ.** Thay đổi hợp đồng nghiệp vụ hoặc sửa bug vẫn cần sửa những phần đang có. Câu hỏi đúng là: *biến thể nào đã hoặc sẽ thay đổi thường xuyên đến mức đáng tạo điểm mở rộng có kiểm soát?*

### 2.3. LSP: Hợp đồng hành vi quyết định tính thay thế

Một lớp con triển khai đủ method chưa chắc tuân LSP. Client thường dựa vào những điều sâu hơn kiểu dữ liệu: đầu vào nào hợp lệ, kết quả nằm trong khoảng nào, exception nào có thể xuất hiện và liệu lời gọi có làm thay đổi trạng thái ngoài dự kiến không.

Ví dụ, mọi `DiscountPolicy` cam kết kết quả chiết khấu không âm, không vượt tổng tiền và nhận được đơn có tổng tiền bằng 0. Implementation trả số âm hoặc ném lỗi cho tổng tiền 0, trong khi hợp đồng cho phép, sẽ làm client không thể thay thế implementation một cách an toàn.

LSP liên quan mạnh nhất khi đã có **kế thừa, đa hình, adapter hoặc các implementation cùng hợp đồng**; không nên viện dẫn LSP chỉ vì nhìn thấy hàm dài.

### 2.4. ISP: Interface phải phục vụ nhu cầu thực tế của client

Nếu job xuất hóa đơn chỉ cần `exportInvoices()` nhưng bị phụ thuộc vào một interface chứa cả `chargeCard()`, `sendEmail()` và `cancelOrder()`, hãy kiểm tra nguy cơ phụ thuộc thừa. Một interface nhỏ theo nhu cầu của client có thể giúp job ít biết những chức năng không liên quan.

Tuy nhiên, một API đơn giản cho một client duy nhất không nhất thiết cần tách thành nhiều interface. ISP được dùng để giải quyết **sự phụ thuộc không cần thiết**, không dùng số method làm thước đo duy nhất.

### 2.5. DIP: Hợp đồng phải thuộc về nhu cầu của chính sách

Một service nghiệp vụ trực tiếp gọi SDK của nhà cung cấp thanh toán có thể làm thay đổi vendor lan vào phần quyết định nghiệp vụ. Khi cần thay thế vendor, mô phỏng lỗi thanh toán hoặc đổi cách retry, một cổng nghiệp vụ như `PaymentPort` với điều kiện rõ ràng có thể là ranh giới phù hợp.

Nhưng chỉ thêm interface mang tên `IPaymentGateway` bao quanh một SDK không đảm bảo DIP nếu method vẫn lộ loại dữ liệu và lỗi đặc thù vendor. **Trừu tượng tốt phải mô tả ý nghĩa cần thiết cho nghiệp vụ**, ví dụ khoản tiền, mã yêu cầu chống lặp và kết quả giao dịch.

## 3. Liên hệ năm code smell với SOLID theo vấn đề cụ thể

Bảng dưới đây là **các giả thuyết kiểm tra**, không phải công thức bắt buộc:

| Dấu hiệu | Vấn đề có thể gặp | Góc nhìn SOLID cần thử | Bằng chứng trước khi sửa | Refactoring có điều kiện |
| --- | --- | --- | --- | --- |
| **Long Method** | Trộn tính giá, gọi thanh toán và gửi email trong một hàm; đường lỗi khó theo dõi | **SRP** nếu các phần có lý do thay đổi độc lập; **DIP** nếu logic cấp cao bám vào SDK cụ thể | Dòng dữ liệu, side effect, thứ tự thao tác, transaction, test đường lỗi | `Extract Function` cho phần tính thuần túy; tách policy và adapter theo ranh giới đã xác nhận |
| **Large Class** | Một lớp sở hữu quy tắc giá, xuất hóa đơn và định dạng thông báo | **SRP** theo nhóm trách nhiệm; **ISP** nếu client bị buộc biết nhiều method | Ai gọi từng nhóm method, state chia sẻ, lịch sử thay đổi, bất biến | `Extract Class` và interface theo nhu cầu client khi giảm được phụ thuộc |
| **Duplicate Code** | Công thức chiết khấu lặp ở API và job | Không trực tiếp chứng minh vi phạm SOLID; thử **SRP**/**OCP** nếu cùng quy tắc bị rải và biến thể tăng | Hai nơi có thật sự cùng chính sách, mốc thời gian, làm tròn, ngoại lệ? | Trích xuất logic chung nếu hợp đồng thực sự trùng; giữ riêng nếu khác ngữ nghĩa |
| **Feature Envy** | Method đọc nhiều field của đối tượng khác để ra quyết định cho đối tượng đó | **SRP** về ai sở hữu quy tắc; **DIP** nếu chạm chi tiết hạ tầng không cần thiết | Ai sở hữu dữ liệu, bất biến, ranh giới I/O và vòng đời đối tượng | `Move Method` hoặc tạo domain operation; giữ orchestration có I/O ở service phù hợp |
| **Shotgun Surgery** | Một thay đổi quy tắc buộc sửa nhiều nơi | **SRP** nếu quyết định bị phân tán; **OCP** nếu không có điểm mở rộng ổn định; **DIP** nếu chi tiết vendor lan khắp nơi | Change coupling, đường cập nhật, caller/consumer, chính sách theo phiên bản | Tập trung quyết định nghiệp vụ, tạo policy hoặc port có điều kiện, chuyển từng caller |

**LSP** thường lộ rõ khi các lớp con hoặc implementation trong giải pháp hiện tại **không tuân một hợp đồng chung**, chẳng hạn một chính sách chiết khấu ném lỗi bất ngờ hoặc tự ý sửa đơn hàng. Nó cũng là phép kiểm tra quan trọng **sau khi** tạo abstraction để xử lý Duplicate Code hoặc OCP.

Mỗi smell có thể tồn tại mà không gây khó bảo trì đáng kể. Mục đích là tìm **một bất lợi thực tế** rồi dùng nguyên tắc giúp giải thích bất lợi đó.

## 4. Ví dụ xuyên suốt: thay đổi chính sách giá trong luồng checkout

### 4.1. Quan sát mã hiện tại

Giả sử trong một hệ thống thương mại điện tử có mã TypeScript rút gọn như sau:

```ts
type Order = {
  id: string;
  status: "PENDING" | "PAID";
  subtotalVnd: number;
  customer: { id: string; tier: "REGULAR" | "GOLD" };
};

class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly paymentSdk: VendorPaymentSdk,
    private readonly emailSdk: VendorEmailSdk
  ) {}

  async checkout(orderId: string) {
    const order = await this.orders.get(orderId);
    if (!order || order.status !== "PENDING") {
      throw new Error("ORDER_NOT_PAYABLE");
    }

    const discountVnd =
      order.customer.tier === "GOLD"
        ? Math.round(order.subtotalVnd * 0.05)
        : 0;
    const payableVnd = order.subtotalVnd - discountVnd;

    await this.paymentSdk.createCharge(order.customer.id, payableVnd);
    await this.orders.markPaid(orderId, payableVnd);
    await this.emailSdk.sendReceipt(order.customer.id, orderId);

    return { orderId, payableVnd };
  }
}
```

Mã minh họa này **chưa mô tả đầy đủ cơ chế thanh toán an toàn**: không thấy idempotency, giao dịch, cơ chế khôi phục khi gateway timeout hoặc khi cập nhật DB và gửi email thất bại. Đây là các câu hỏi cần kiểm chứng, không phải lời khẳng định hệ thống thực tế đang mắc lỗi.

Giả sử thêm hai quan sát từ codebase:

- Một job tái lập hóa đơn chứa công thức giảm 5% tương tự.
- Mỗi lần sửa chiết khấu, nhóm thường phải sửa `CheckoutService` và job ấy.

Ta có thể ghi nhận **Duplicate Code** và một nghi vấn **Shotgun Surgery**. `CheckoutService` cũng đang chứa tính toán giá và chi tiết hai SDK, gợi ý xem xét **SRP** và **DIP**. Tuy nhiên, cần phân biệt tính giá **đơn hàng mới** với việc **tái lập dữ liệu hóa đơn lịch sử** trước khi gom logic.

### 4.2. Phân tích theo đúng vấn đề thay đổi

Yêu cầu được đưa ra: “Khách GOLD được giảm 7% thay vì 5% từ ngày chính sách mới có hiệu lực”.

| Câu hỏi cần giải đáp | Nguyên tắc liên hệ | Tác động đến phương án |
| --- | --- | --- |
| Giá cho đơn mới có nên dùng chung với việc xem lại hóa đơn quá khứ? | SRP/OCP và hợp đồng nghiệp vụ | Có thể cần **phiên bản chính sách**; không mặc định tính lại hóa đơn cũ |
| Việc đổi tỷ lệ chiết khấu có phải sửa cả code thanh toán, email không? | SRP | Cân nhắc tách **quyết định giá** khỏi **điều phối checkout** |
| Hệ thống thường bổ sung nhiều quy tắc theo phân khúc/khu vực? | OCP | Chỉ tạo điểm mở rộng policy nếu trục biến thể có thật |
| SDK thanh toán được gọi từ nhiều nơi và khó kiểm thử retry? | DIP | Cân nhắc port có hợp đồng idempotency và xử lý lỗi rõ |
| Nếu thêm policy khác, mọi policy có trả tiền hợp lệ khi subtotal = 0 không? | LSP | Định nghĩa bất biến của kết quả và contract test chung |
| Job chỉ cần cách tính giá có phải phụ thuộc toàn bộ checkout API không? | ISP | Phân tách giao diện theo nhu cầu của job nếu đang bị phụ thuộc thừa |

Quyết định sẽ dựa vào **những câu trả lời đã kiểm chứng**. Không nên tạo ngay năm lớp mới chỉ vì có năm chữ cái SOLID.

## 5. Bước refactoring hợp lý: tách quyết định giá khi đã rõ hợp đồng

Nếu xác nhận quy tắc cho đơn mới là: “Đơn có `subtotalVnd` không âm, dùng số nguyên VND; GOLD được giảm 7% theo cách làm tròn đã thỏa thuận; tổng phải trả không âm”, ta có thể biểu diễn bằng một hàm thuần túy.

```ts
type CustomerTier = "REGULAR" | "GOLD";

type PriceInput = {
  subtotalVnd: number;
  customerTier: CustomerTier;
};

function calculatePayableVnd(input: PriceInput): number {
  const { subtotalVnd, customerTier } = input;
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }

  const rate = customerTier === "GOLD" ? 0.07 : 0;
  const discountVnd = Math.min(
    subtotalVnd,
    Math.round(subtotalVnd * rate)
  );

  return subtotalVnd - discountVnd;
}
```

Mã trên giả định **tiền tính bằng VND nguyên**, số tổng an toàn trong JavaScript và quy tắc làm tròn `Math.round` đã được nghiệp vụ chấp thuận. Nếu áp dụng thuế, phí vận chuyển, phiếu giảm giá hoặc tiền tệ thập phân thì phải mở rộng hợp đồng theo quy tắc thật; không lấy ví dụ này làm thuật toán production mặc định.

**Lợi ích về SRP:** việc sửa công thức giá có một vị trí chuyên trách, thuận lợi cho unit test. Không cần tạo interface cho hàm chỉ có một quy tắc đang ổn định.

Các test thiết yếu cho ví dụ:

| Đầu vào | Kết quả dự kiến |
| --- | --- |
| `subtotalVnd = 100000`, REGULAR | `100000` |
| `subtotalVnd = 100000`, GOLD | `93000` |
| `subtotalVnd = 0`, GOLD | `0` |
| `subtotalVnd = -1` | Lỗi `INVALID_SUBTOTAL` |
| `subtotalVnd` không phải số nguyên an toàn | Lỗi `INVALID_SUBTOTAL` |

Nếu job hóa đơn lịch sử cần tái hiện mức 5% theo ngày giao dịch cũ, **không được thay nó bằng hàm 7% cho đơn mới**. Có thể lưu giá tiền đã chốt hoặc tra đúng phiên bản policy đã áp dụng, tùy hợp đồng dữ liệu. Đó là ví dụ cho thấy **Duplicate Code không tự động có nghĩa nên xóa toàn bộ phần lặp**.

## 6. Khi OCP thực sự có ích: biến thể đã được xác nhận

Giả sử sản phẩm **thường xuyên thêm hoặc thay chính sách chiết khấu**, mỗi chiến dịch có điều kiện riêng, và các chính sách đều có một hợp đồng rõ. Khi ấy, thay vì gia tăng các nhánh `if` rải rác, ta cân nhắc một điểm mở rộng:

```ts
type PricingContext = {
  subtotalVnd: number;
  tier: "REGULAR" | "GOLD";
};

interface DiscountPolicy {
  // Hợp đồng: trả về VND nguyên trong [0, subtotalVnd];
  // không làm thay đổi context và không có I/O.
  discountVnd(context: Readonly<PricingContext>): number;
}

class NoDiscount implements DiscountPolicy {
  discountVnd(): number {
    return 0;
  }
}

class GoldDiscount implements DiscountPolicy {
  discountVnd(context: Readonly<PricingContext>): number {
    return context.tier === "GOLD"
      ? Math.min(context.subtotalVnd, Math.round(context.subtotalVnd * 0.07))
      : 0;
  }
}

function calculatePayableWithPolicy(
  context: Readonly<PricingContext>,
  policy: DiscountPolicy
): number {
  if (!Number.isSafeInteger(context.subtotalVnd)
      || context.subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }

  const discount = policy.discountVnd(context);
  if (!Number.isSafeInteger(discount)
      || discount < 0
      || discount > context.subtotalVnd) {
    throw new Error("INVALID_DISCOUNT");
  }

  return context.subtotalVnd - discount;
}
```

Đây là **một lựa chọn thiết kế có điều kiện**, không mặc định tốt hơn hàm đơn giản ở phần trước. Mã sử dụng `Readonly` để làm rõ ý định không sửa dữ liệu; trong TypeScript, `Readonly` chỉ giới hạn kiểm tra kiểu tại thời điểm biên dịch, không tự đóng băng mọi object khi chạy. Với dữ liệu lồng nhau, cần cân nhắc bất biến sâu nếu hợp đồng thực sự yêu cầu.

Điểm cốt lõi của **OCP** là giữ thuật toán áp dụng chính sách ổn định khi thêm một biến thể hợp lệ. Nhưng quy tắc **chọn policy** theo ngày hiệu lực, phân khúc và mục đích nghiệp vụ vẫn cần thiết kế và test. Trừu tượng hóa công thức chưa tự giải quyết phiên bản chính sách hay dữ liệu lịch sử.

### OCP đi cùng LSP: biến thể phải thay thế được

Xét một implementation không phù hợp:

```ts
class BrokenDiscount implements DiscountPolicy {
  discountVnd(context: Readonly<PricingContext>): number {
    if (context.subtotalVnd === 0) {
      throw new Error("ZERO_NOT_SUPPORTED");
    }
    return -500;
  }
}
```

Implementation có cùng chữ ký, nhưng phá hợp đồng nếu policy được yêu cầu nhận mọi subtotal hợp lệ và trả chiết khấu từ `0` đến `subtotalVnd`. Hàm áp dụng ở trên phát hiện phần trả về âm, nhưng không ngăn được exception bất ngờ. **LSP đòi hỏi tính thay thế về hành vi**, không chỉ biên dịch thành công.

Với mọi implementation `DiscountPolicy`, nên có một nhóm contract test chung:

- Nhận đầu vào hợp lệ gồm subtotal bằng 0 và các mức dương.
- Trả về số nguyên an toàn, từ 0 đến subtotal.
- Không sửa đối tượng đầu vào.
- Không gọi I/O nếu hợp đồng đã quy định tính thuần túy.
- Tuân thủ quy tắc lỗi đã công bố; không bổ sung tiền điều kiện chặt hơn tùy tiện.

Contract test không thay thế test riêng cho từng thuật toán chiết khấu, nhưng giúp phát hiện một biến thể không đáp ứng **cam kết chung**.

## 7. DIP và ISP trong cùng bài toán: tách phụ thuộc theo nhu cầu

Trong mã ban đầu, `CheckoutService` gọi trực tiếp `VendorPaymentSdk` và `VendorEmailSdk`. Nếu nhu cầu thật là thay nhà cung cấp, test các lỗi thanh toán và giữ nghiệp vụ ít biết chi tiết vendor, có thể cân nhắc DIP bằng port do tầng nghiệp vụ định nghĩa:

```ts
interface PaymentPort {
  charge(command: {
    orderId: string;
    customerId: string;
    amountVnd: number;
    idempotencyKey: string;
  }): Promise<{ transactionId: string }>;
}

interface ReceiptPort {
  sendReceipt(command: {
    orderId: string;
    customerId: string;
  }): Promise<void>;
}

interface OrderStore {
  get(orderId: string): Promise<Order | null>;
  markPaid(
    orderId: string,
    amountVnd: number,
    transactionId: string
  ): Promise<void>;
}
```

Các interface mô tả **nhu cầu của ứng dụng**, không phụ thuộc tên loại request của vendor. Adapter hạ tầng sẽ chuyển đổi sang SDK cụ thể và chuẩn hóa lỗi theo hợp đồng đã xác nhận.

Đây cũng là một góc nhìn **ISP**: một job chỉ đọc đơn hàng không cần nhận toàn bộ interface vừa đọc vừa ghi, thanh toán và gửi email. Nếu client thực tế chỉ dùng một phần, có thể tách các port nhỏ hơn theo nhu cầu:

```ts
interface OrderReader {
  get(orderId: string): Promise<Order | null>;
}

interface PaidOrderWriter {
  markPaid(
    orderId: string,
    amountVnd: number,
    transactionId: string
  ): Promise<void>;
}
```

Tuy nhiên, nếu `OrderStore` đơn giản và các client hiện tại đều dùng hai method, việc tách ngay có thể chưa đem lại lợi ích đáng kể. Quyết định ISP nên dựa trên **client bị ảnh hưởng thực tế**.

### Ranh giới không nên tự ý thay đổi

Việc tạo `PaymentPort` **không tự đảm bảo chống thu tiền trùng**. Một chuỗi “charge → markPaid → sendReceipt” vẫn cần xem xét:

- Hai yêu cầu checkout cùng xử lý một đơn.
- Cổng thanh toán đã thu nhưng lời gọi timeout, sau đó có retry.
- Cập nhật DB thất bại sau khi thanh toán thành công.
- Gửi email thất bại sau khi trạng thái đơn đã chốt.
- Event hoặc tác vụ bổ sung có được giao lặp hay đến sai thứ tự.

Các lựa chọn như idempotency key bền vững, kiểm soát đồng thời, giao dịch, outbox, retry và đối soát cần được xác nhận **theo thiết kế vận hành của hệ thống**. Chúng là ràng buộc hành vi cần bảo toàn khi refactoring, không phải phần tự động được SOLID giải quyết.

## 8. Feature Envy và SRP: phân định ai sở hữu quy tắc

Giả sử gặp mã:

```ts
function canApplyLoyaltyBenefit(customer: Customer): boolean {
  return customer.membership.active
    && customer.membership.points >= 100
    && customer.membership.expiredAt >= Date.now();
}
```

Nhiều lần truy cập dữ liệu `customer.membership` gợi ý **Feature Envy**. Có thể trách nhiệm xác định quyền lợi nằm gần `Membership`, nơi sở hữu trạng thái điểm và thời hạn. Nhưng phải hỏi:

- Quy tắc này thuộc **Membership** hay thuộc một chiến dịch độc lập?
- Có cần thời gian hiện tại, cấu hình chiến dịch hoặc dữ liệu từ dịch vụ ngoài không?
- Nếu chuyển method, đối tượng có đủ dữ liệu để bảo vệ bất biến không?
- Có caller nào dùng chính sách khác nhau tại những thời điểm khác nhau?

Khi quy tắc chỉ dựa trên trạng thái của membership và thời gian được truyền vào rõ ràng, một domain operation có thể hợp lý:

```ts
class Membership {
  constructor(
    public readonly active: boolean,
    public readonly points: number,
    public readonly expiredAtEpochMs: number
  ) {}

  eligibleAt(nowEpochMs: number): boolean {
    return this.active
      && this.points >= 100
      && nowEpochMs <= this.expiredAtEpochMs;
  }
}
```

Hàm nhận `nowEpochMs` giúp test độc lập với đồng hồ hệ thống, nhưng phương án này chỉ phù hợp **nếu** quy tắc thực sự thuộc membership. Nếu quy tắc thay đổi theo từng chiến dịch tiếp thị, có thể một `LoyaltyBenefitPolicy` riêng lại đúng trách nhiệm hơn. **Không áp dụng `Move Method` chỉ vì đếm được nhiều dấu chấm.**

## 9. Phân biệt áp dụng SOLID với overengineering

Một thiết kế quá nhiều lớp có thể khiến việc truy vết một thay đổi trở nên khó hơn. Xem xét các cảnh báo sau:

| Biểu hiện | Tại sao chưa chắc có ích | Cách cân nhắc |
| --- | --- | --- |
| Mỗi class một interface, dù chỉ có một implementation đơn giản | Tăng số file và điểm điều hướng mà chưa giảm phụ thuộc thực tế | Dùng interface khi có ranh giới cần ổn định hoặc client cần cô lập |
| Tách method rất nhỏ chỉ để hết Long Method | Có thể phá luồng đọc, khiến bất biến và thứ tự side effect khó thấy | Tách theo ý nghĩa nghiệp vụ và sự gắn kết của dữ liệu |
| Tạo Strategy/Factory cho một `if` ít thay đổi | Chi phí hiểu và mở rộng lớn hơn chi phí nhánh điều kiện | Chỉ mở điểm biến thể đã có nhu cầu hợp lý |
| Gom hai đoạn giống nhau vì “DRY” | Ngữ nghĩa, mốc thời gian hoặc policy có thể khác | Xác minh cùng hợp đồng trước khi trích xuất |
| Chuyển mọi logic sang domain entity để trị Feature Envy | Entity có thể bị kéo vào I/O, hạ tầng và vòng đời không phù hợp | Tách quy tắc thuần túy khỏi orchestration |
| Tạo subclass để thêm một biến thể | Dễ vi phạm LSP nếu subclass cần nới/siết hợp đồng | Xác định bất biến chung và dùng composition khi phù hợp |

**Chi phí của abstraction cũng là một chi phí bảo trì.** Một cấu trúc tốt cho đội có nhiều policy thay đổi hàng tuần có thể là sự phức tạp dư thừa trong dịch vụ nhỏ với quy tắc ổn định.

## 10. Dùng bằng chứng nào để quyết định đã cải thiện?

Không đánh giá refactoring chỉ bằng số dòng hoặc số class giảm. Nên chọn bằng chứng gắn với **vấn đề thay đổi ban đầu**.

| Mục tiêu | Bằng chứng trước/sau phù hợp |
| --- | --- |
| Giảm trách nhiệm bị trộn (SRP) | Thay đổi một quy tắc giá không buộc chỉnh logic thanh toán và thông báo; ranh giới dữ liệu rõ hơn |
| Bổ sung biến thể thuận lợi (OCP) | Thêm policy hợp lệ qua điểm mở rộng đã xác định, không sửa thuật toán điều phối ổn định; contract test đạt |
| Tính thay thế an toàn (LSP) | Mọi implementation chạy qua tập contract test chung, tuân cùng hậu điều kiện, ngoại lệ và bất biến |
| Giảm phụ thuộc thừa (ISP) | Client chỉ phụ thuộc method cần dùng, mock ít thành phần không liên quan hơn |
| Giảm lan truyền hạ tầng (DIP) | Thay adapter/SDK mà phần chính sách nghiệp vụ không phải biết loại dữ liệu vendor; test cô lập được lỗi tích hợp |

Các chỉ số hỗ trợ điều tra và ưu tiên:

- **Change coupling:** những file có thường phải sửa đồng thời vì một chính sách hay không?
- **Cyclomatic/cognitive complexity:** các nhánh phức tạp có giảm ở nơi gây rủi ro thực tế không?
- **Fan-in và fan-out:** đổi abstraction có làm mở rộng phạm vi người phụ thuộc không?
- **Tần suất lỗi hồi quy và lịch sử thay đổi:** điểm nóng bảo trì có thực sự dễ kiểm tra hơn?
- **Độ bao phủ tình huống quan trọng:** có test cho success, lỗi nghiệp vụ, retry, race condition và consumer liên quan không?

Một metric cải thiện **không tự chứng minh** kiến trúc tốt hơn. Nếu số method trong class giảm nhưng mỗi lần sửa policy phải lần qua mười wrapper, mục tiêu bảo trì có thể chưa đạt.

### Bộ test cần ưu tiên

Với ví dụ checkout, ít nhất cần cân nhắc:

1. **Unit test tính giá:** phân khúc REGULAR/GOLD, subtotal 0, làm tròn, đầu vào không hợp lệ.
2. **Contract test cho policy:** mọi implementation tuân bất biến về đầu vào, đầu ra và side effect.
3. **Integration test cho gateway và lưu trữ:** khoản thanh toán, idempotency, tình huống timeout, DB cập nhật thất bại.
4. **Contract test cho API/event:** mã lỗi, kết quả trả về, event schema và các consumer liên quan.
5. **Test đối với dữ liệu lịch sử:** hóa đơn đã chốt trước khi đổi chính sách giữ đúng nghĩa vụ nghiệp vụ.

Không cần giả định hệ thống hiện có đủ tất cả những test này. Chọn mức kiểm chứng phù hợp vùng ảnh hưởng và ghi lại chỗ chưa đủ bằng chứng.

## 11. Quy trình quyết định refactoring từ code smell đến SOLID

```mermaid
flowchart TD
    A["Xác định dấu hiệu"] --> B["Nêu thay đổi cụ thể đang khó"]
    B --> C["Thu thập caller, trạng thái, hợp đồng và lịch sử"]
    C --> D["Đặt giả thuyết SOLID phù hợp"]
    D --> E{"Bằng chứng ủng hộ giả thuyết?"}
    E -- "Chưa" --> F["Kiểm chứng thêm hoặc giữ thiết kế"]
    E -- "Có" --> G["Chọn ranh giới và refactoring tối thiểu"]
    G --> H["Bảo vệ hành vi bằng test phù hợp"]
    H --> I["Đổi mã theo bước nhỏ"]
    I --> J["Đo lại thay đổi thực tế và vùng ảnh hưởng"]
```

Thực hành theo các bước:

1. **Mô tả smell bằng quan sát:** “Khi đổi quy tắc GOLD, phải cập nhật `CheckoutService` và `InvoiceJob`”. Tránh viết “vi phạm SRP” khi chưa nêu bằng chứng.
2. **Viết một câu về nỗi đau:** đổi chính sách dễ bỏ sót nơi sửa, khó test ở đâu, hay phát sinh lỗi gì?
3. **Nêu giả thuyết SOLID:** trách nhiệm giá bị phân tán (SRP), trục biến thể đang nở (OCP), client bị phụ thuộc thừa (ISP) hay vendor lan vào nghiệp vụ (DIP).
4. **Kiểm chứng hợp đồng:** giá lịch sử, làm tròn, lỗi, trạng thái, các caller và consumer; có subtype thì kiểm LSP.
5. **Đặt điều kiện thành công:** cùng hành vi trước/sau cho refactoring thuần túy, hoặc thay đổi có chủ đích theo yêu cầu mới; test nào chứng minh.
6. **Chọn kỹ thuật nhỏ nhất giải quyết nỗi đau:** `Extract Function`, `Extract Class`, `Move Method`, policy, composition, port/interface hoặc thậm chí giữ cấu trúc hiện tại.
7. **Chạy phép kiểm chứng và review:** quan sát cả lợi ích lẫn chi phí abstraction; rollback hoặc điều chỉnh nếu phụ thuộc và độ phức tạp tăng vô ích.

Ghi quyết định trong PR bằng mẫu ngắn:

```text
Smell quan sát: ...
Yêu cầu thay đổi bị ảnh hưởng: ...
Hợp đồng/hành vi phải giữ: ...
Giả thuyết SOLID: ... vì ...
Bằng chứng: call sites, test, lịch sử thay đổi, quy tắc ...
Refactoring chọn: ... (lý do chọn ranh giới)
Phương án không chọn: ... (lý do thực tế)
Test/đo lường: ...
Điều chưa biết, phạm vi chưa xác minh: ...
```

## 12. Bài tập tình huống: chọn đúng nguyên tắc, tránh gán nhãn máy móc

Một ứng dụng quản lý khóa học có lớp `EnrollmentManager` dài nhiều trăm dòng. Lớp này kiểm tra quyền ghi danh, tính học phí khuyến mãi, gọi cổng thanh toán, gửi email và ghi dữ liệu. Tính khuyến mãi tương tự được viết thêm trong job xuất báo cáo. Để hỗ trợ một loại học viên mới, nhóm phải sửa ba tệp. Một đồng nghiệp đề xuất tạo `IEnrollmentManager` chứa mọi method rồi đưa toàn bộ logic vào một superclass, vì “thế là theo SOLID”.

Hãy trả lời:

1. **Code smell nào có bằng chứng sơ bộ?** Với mỗi dấu hiệu, chỉ rõ một quan sát và điều còn chưa chắc.
2. **SRP:** nhóm nào có lý do thay đổi độc lập? Ghi danh, định giá, thanh toán và thông báo có thể có trách nhiệm riêng như thế nào?
3. **OCP:** những biến thể học phí nào đã xác nhận có nhu cầu tăng? Cần policy hay một nhánh điều kiện là đủ?
4. **LSP:** nếu dùng nhiều implementation tính học phí, hợp đồng chung về giá không âm, đơn vị tiền, lỗi và thời điểm hiệu lực là gì?
5. **ISP/DIP:** interface chứa toàn bộ method có giúp các client chỉ phụ thuộc phần cần thiết không? Làm sao giới hạn SDK thanh toán ở adapter phù hợp?
6. **Thử nghiệm:** chọn các test có thể chứng minh không thay sai giá, tiền đã thu hoặc email khi chuyển code.

### Gợi ý giải quyết

- **Large Class** và **Shotgun Surgery** là những dấu hiệu có thể quan sát; **Duplicate Code** cần kiểm tra tính cùng nghĩa trước khi gom.
- Áp dụng **SRP** khi có bằng chứng các quy tắc định giá, ghi danh và thông báo thay đổi độc lập. Lớp điều phối vẫn có thể có trách nhiệm hợp lệ là xử lý quá trình ghi danh.
- Xem **OCP** nếu biến thể học phí phát triển thật; không tạo factory chỉ vì có một điều kiện hạng học viên.
- Nếu tạo nhiều policy, dùng **LSP** để bảo vệ hợp đồng chung về tiền, trạng thái và ngoại lệ.
- Một interface rất lớn không tự thỏa **ISP**; có thể khiến job xuất báo cáo phải biết method thanh toán. **DIP** hướng đến port nghiệp vụ tách khỏi SDK của vendor.
- Kiểm tra **phép tính hiện tại so với hóa đơn lịch sử**, bởi công thức giống nhau không đảm bảo chính sách cùng mốc thời gian.
- Chọn refactoring theo nỗi đau đã chứng minh; tránh superclass chứa mọi loại side effect.

## 13. Ghi nhớ

Khi gặp code smell, hãy đặt câu hỏi: **“Thay đổi nào đang khó, vì sao khó, nguyên tắc SOLID nào giải thích nguyên nhân, bằng chứng nào xác nhận và refactoring nào xử lý đúng phạm vi?”**

- **SRP** kiểm tra ranh giới lý do thay đổi.
- **OCP** kiểm tra điểm mở rộng cho biến thể thật.
- **LSP** kiểm tra tính thay thế theo hợp đồng hành vi.
- **ISP** kiểm tra client có phụ thuộc quá mức vào giao diện không.
- **DIP** kiểm tra chính sách cấp cao có bị chi tiết hạ tầng chi phối không.

Mục tiêu cuối cùng là **giữ đúng hành vi, giảm rủi ro và giúp thay đổi kế tiếp dễ hiểu hơn**. SOLID là công cụ diễn giải và lựa chọn, không phải nhãn dán tự động hay lý do để refactoring máy móc.
