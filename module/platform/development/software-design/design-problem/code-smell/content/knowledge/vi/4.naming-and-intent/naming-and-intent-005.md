# Thống nhất thuật ngữ khi cùng khái niệm xuất hiện ở nhiều nơi

> **Chương:** Tên gọi và ý định  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện code smell, kiểm chứng tác động lên trách nhiệm và khả năng bảo trì, chọn refactoring theo ngữ cảnh.

Một nghiệp vụ thường đi qua nhiều nơi: màn hình nhập liệu, API, dịch vụ ứng dụng, domain model, cơ sở dữ liệu, message queue và báo cáo. Nếu **cùng một khái niệm** lần lượt mang tên `finalTotal`, `payable`, `chargeValue`, `netAmount`, người đọc phải liên tục đoán chúng có thật sự tương đương hay không. Khi đổi quy tắc, nhóm có thể sửa thiếu một chỗ, viết hai bộ kiểm tra lệch nhau hoặc xây thêm những lớp chuyển đổi không cần thiết.

Tuy vậy, việc ép mọi tên giống hệt nhau cũng nguy hiểm: **số tiền phải thanh toán**, **số tiền đã thu** và **số dư còn nợ** có thể bằng nhau ở một thời điểm nhưng là ba khái niệm khác nhau. Muốn thống nhất thuật ngữ, trước hết phải thống nhất **ý nghĩa**.

Bài này hướng dẫn xây dựng từ vựng chung trong cùng ngữ cảnh nghiệp vụ, nhận ra các dấu hiệu đặt tên gây hiểu nhầm, kiểm chứng bằng code, test, lịch sử thay đổi và chọn cách đổi tên/refactoring an toàn. Đây là một phần của việc phòng tránh **Duplicate Code, Feature Envy, Large Class và Shotgun Surgery** trong thiết kế phần mềm.

Sau khi học, bạn có thể:

- Phân biệt **cùng khái niệm nhiều tên** và **một tên bị dùng cho nhiều khái niệm**.
- Xác định ranh giới mà một thuật ngữ phải nhất quán, kể cả khi các hệ thống bên ngoài dùng từ khác.
- Lập bảng thuật ngữ có định nghĩa, đơn vị, thời điểm, quy tắc và ví dụ phản chứng.
- Lần theo nơi dùng tên qua code, API, schema và test để tìm rủi ro thực tế.
- Đổi tên, gom quy tắc hoặc tạo adapter khi thích hợp mà không tự ý đổi hành vi hay phá hợp đồng tích hợp.

## 1. Tại sao tên gọi lại ảnh hưởng đến thiết kế?

Tên của biến, hàm, lớp và trường dữ liệu là **một phần của mô hình nghiệp vụ mà code truyền đạt cho người đọc**. Một tên tốt giúp người gọi suy ra việc cần làm và các giới hạn; một tên mơ hồ buộc họ mở thêm nhiều file hoặc dựa vào kiến thức truyền miệng.

Ví dụ, khi đặt hàng, cần phân biệt:

| Thuật ngữ | Ý nghĩa minh họa | Không nên đánh đồng với |
| --- | --- | --- |
| `itemsSubtotalCents` | Tổng giá các dòng hàng **trước** giảm giá và phí vận chuyển | `amountDueCents` |
| `discountCents` | Khoản giảm giá được áp dụng, theo hợp đồng ví dụ | Tổng số tiền phải thanh toán |
| `shippingFeeCents` | Phí vận chuyển của đơn | Phí xử lý thanh toán nếu hệ thống có tính |
| `amountDueCents` | Số tiền khách **cần thanh toán** theo báo giá hiện tại | Số đã thu |
| `amountChargedCents` | Số tiền giao dịch thanh toán thực tế đã ghi nhận theo hợp đồng sự kiện | Số tiền dự kiến thu |
| `balanceDueCents` | Phần còn cần thanh toán sau các khoản được ghi nhận | Tổng giá ban đầu |

Giả sử đơn hàng có `itemsSubtotalCents = 12000`, `discountCents = 2000`, `shippingFeeCents = 500`. Khi đó, trong **quy tắc minh họa không có thuế hoặc khoản điều chỉnh khác**, `amountDueCents = 10500`. Nếu khách mới trả `4000`, `balanceDueCents` có thể là `6500`. Những trường này không được đổi tên thành cùng một `total` chỉ vì đôi khi trùng giá trị.

**Nguyên tắc:** sử dụng một tên nhất quán cho *cùng một ý nghĩa trong cùng ngữ cảnh*; sử dụng tên khác nhau có chủ ý khi **ý nghĩa, vòng đời hoặc trách nhiệm** khác nhau.

## 2. Hai vấn đề đối xứng: nhiều tên một nghĩa, một tên nhiều nghĩa

### 2.1. Cùng khái niệm nhưng nhiều tên

Ví dụ trong cùng luồng xác nhận đơn hàng:

| Nơi sử dụng | Tên hiện tại | Hành vi được mô tả |
| --- | --- | --- |
| Checkout | `getFinalTotal()` | Trả số phải thanh toán theo báo giá |
| Biên nhận tạm | `payableValue` | Hiển thị đúng số phải thanh toán đó |
| Tác vụ gửi thông báo | `orderNetAmount` | Đọc số phải thanh toán vừa tính |
| Test | `expectedCharge` | So sánh số cần thanh toán trước khi gọi cổng thanh toán |

Nếu bằng chứng xác nhận cả bốn **cùng chỉ một đại lượng ở cùng thời điểm và cùng đơn vị**, việc dùng bốn tên tạo ra “nhiễu dịch nghĩa”. Khi quy tắc thay đổi, người sửa không chắc chỗ nào chịu ảnh hưởng.

### 2.2. Cùng một tên nhưng nhiều nghĩa

Trường `status` trong Order có thể là `PLACED | CANCELLED`, trong Payment là `AUTHORIZED | CAPTURED`, còn trong Delivery là `SHIPPED | DELIVERED`. Chúng là ba trạng thái khác nhau, dù đều mang tên `status`.

Không nên tạo một `GlobalStatus` dùng chung vì trùng tên trường. Khi truyền dữ liệu qua ranh giới, các tên rõ hơn như `orderStatus`, `paymentStatus`, `deliveryStatus` giúp tránh nhầm. Bên trong một đối tượng `Payment`, `payment.status` vẫn có thể hoàn toàn rõ nghĩa nhờ ngữ cảnh.

### Bảng chẩn đoán nhanh

| Quan sát | Giả thuyết | Câu hỏi xác minh |
| --- | --- | --- |
| Hai tên khác nhau nhưng cùng kết quả ở vài test | Có thể là từ đồng nghĩa | Các trường hợp biên, thời điểm và quy tắc tính có giống nhau không? |
| Một tên xuất hiện ở nhiều dịch vụ | Có thể bị dùng với các nghĩa khác nhau | Dịch vụ nào sở hữu định nghĩa? Có khác vòng đời/trạng thái không? |
| Nhiều hàm `getTotal` | Tên quá chung | Tổng của gì, trước/sau khoản nào, đơn vị nào, tại thời điểm nào? |
| Nhiều bước chuyển `a -> b -> c` chỉ để đổi tên | Có thể là translation thừa | Có khác biệt thực sự về hợp đồng hoặc bounded context không? |
| Muốn đổi thuật ngữ phải sửa hàng chục file | Có thể có Shotgun Surgery | Đó là một quy tắc bị rải rác, hay là nhiều điểm tích hợp bắt buộc? |

## 3. Kiểm chứng hai tên có thực sự đồng nghĩa

**Không kết luận dựa trên cách viết hoặc vài giá trị mẫu.** Với mỗi ứng viên, hãy kiểm tra ít nhất các khía cạnh sau:

| Khía cạnh | Câu hỏi xác minh | Ví dụ cần phân biệt |
| --- | --- | --- |
| **Đối tượng** | Tên mô tả đơn hàng, hóa đơn, khoản phải thu hay giao dịch? | Tổng của Order khác tổng của Invoice |
| **Công thức/chính sách** | Có cùng thuế, phí, giảm giá, refund, credit không? | `subtotal` khác `amountDue` |
| **Đơn vị/tiền tệ** | Số nguyên đơn vị nhỏ nhất, số thập phân hay nhiều loại tiền? | `amountCents` khác `amountDollars` |
| **Thời điểm** | Giá tại checkout, lúc chốt đơn hay lúc thanh toán? | Báo giá hiện tại khác snapshot đã chốt |
| **Trạng thái/vòng đời** | Dự kiến, được phê duyệt, đã ghi nhận hay hoàn tất? | `authorizedAmount` khác `capturedAmount` |
| **Điều kiện biên** | Có cho âm, đơn rỗng, hủy/hoàn tiền, chưa có dữ liệu không? | `null` khác `0` |
| **Người sở hữu quy tắc** | Bên nào có quyền đổi định nghĩa? | Chính sách giá khác sổ cái kế toán |
| **Ngữ cảnh** | Hai nơi có cùng mục đích nghiệp vụ và cùng cam kết với người dùng không? | “Khách hàng” của bán hàng khác “bên thanh toán” của hóa đơn |

Một tiêu chí thực hành: nếu hai tên thực sự thay thế được nhau, **thay tên A bằng B trong tài liệu yêu cầu và trong các test hợp đồng** sẽ không làm sai nghĩa. Phép thử này phải đi cùng kiểm chứng code và người hiểu nghiệp vụ; nó không thay thế phân tích các trường hợp biên.

### “Cùng dữ liệu” chưa đủ để là “cùng khái niệm”

Hai hệ thống có thể cùng lưu `userId` dạng chuỗi UUID nhưng một trường chỉ **người đặt hàng**, trường kia chỉ **người nhận hàng**. Có đơn tự mua nên hai giá trị bằng nhau; vẫn không được hợp nhất thành một vai trò.

Tương tự, hai hàm dùng cùng `Order` và trả về cùng `10500` trong một test không chứng minh chúng có cùng quy tắc. Test thêm đơn có mã giảm giá, đơn thanh toán một phần, thay đổi tỷ giá hoặc tính phí theo thời điểm có thể bác bỏ giả thuyết ban đầu.

## 4. Xây dựng từ vựng chung (ubiquitous language)

Trong Domain-Driven Design, **ubiquitous language** là bộ thuật ngữ mà người làm nghiệp vụ và người xây hệ thống cùng sử dụng để diễn đạt mô hình. Đây là một thực hành hữu ích cả khi dự án không áp dụng đầy đủ DDD.

Một **bảng thuật ngữ sống** có thể đơn giản như sau:

| Thuật ngữ chuẩn trong ngữ cảnh Checkout | Định nghĩa kiểm chứng được | Tên dễ nhầm | Người xác nhận |
| --- | --- | --- | --- |
| Số tiền hàng trước điều chỉnh — `itemsSubtotalCents` | Tổng `unitPriceCents × quantity` của các dòng hàng | `total`, `netPrice` | Chủ sở hữu chính sách giá |
| Tiền giảm giá — `discountCents` | Khoản giảm trừ đã được chính sách chấp nhận | `couponValue` (có thể chỉ là giá trị mã ưu đãi) | Chủ sở hữu khuyến mãi |
| Số phải thanh toán — `amountDueCents` | `itemsSubtotalCents - discountCents + shippingFeeCents` trong ví dụ này | `amountPaid`, `finalTotal` | Chủ sở hữu Checkout |
| Tiền đã thu — `amountCapturedCents` | Tổng tiền gateway đã xác nhận capture | `amountDueCents` | Chủ sở hữu Payment |

Mỗi mục từ nên có **định nghĩa, phạm vi, đơn vị, thời điểm hiệu lực, ví dụ, phản ví dụ, nguồn nghiệp vụ** và khi cần, chính sách làm tròn. Từ điển không cần dài; điều quan trọng là người triển khai có thể trả lời các câu hỏi phát sinh mà không phải suy đoán.

Những quy ước nên thống nhất theo nhóm:

- **Danh từ** biểu thị thực thể/giá trị: `amountDueCents`, `shippingFeeCents`, `paymentStatus` thay vì `data`, `info`, `value` nếu không có ngữ cảnh.
- **Động từ** mô tả hành vi: `calculateAmountDueCents` cho phép tính thuần, `capturePayment` cho tác dụng phụ thật, `loadOrder` cho đọc dữ liệu. Không đặt `getAmount` cho hàm thực hiện thanh toán.
- **Đơn vị và dạng dữ liệu** hiện rõ khi dễ nhầm: `durationMs`, `sizeBytes`, `amountCents`. Với nhiều tiền tệ, nên dùng một kiểu Money mang cả `currency` và `minorUnits` thay vì mặc định mọi đồng tiền có “cents”.
- **Thời điểm và trạng thái** hiện rõ nếu quyết định nghiệp vụ cần phân biệt: `quotedAmountDue`, `finalizedAmountDue`, `capturedAmount`.
- **Ngữ cảnh đặt tên** vừa đủ: `order.status` đã rõ bên trong `Order`; ở một event tổng hợp nhiều đối tượng cần `orderStatus` và `paymentStatus`.

Thống nhất **ý định**, không bắt mọi nơi dùng cùng một cách đặt chữ hoa/chữ thường: `amountDueCents` trong TypeScript có thể đi ra JSON dưới tên `amount_due_cents` nếu chuẩn API yêu cầu, miễn mapping được xác định và test rõ ràng.

## 5. Một ví dụ từ code có tên không nhất quán

Giả sử trong ngữ cảnh Checkout, quy tắc tính số phải thanh toán đã được xác nhận là:

`số phải thanh toán = tổng tiền hàng - giảm giá đã chấp nhận + phí vận chuyển`.

Ví dụ sử dụng USD và lưu số nguyên **cents**. Mã ban đầu có hai phép tính giống nhau nhưng gọi khác tên:

```ts
type OrderLine = { unitPriceCents: number; quantity: number };

type CheckoutQuote = {
  lines: OrderLine[];
  discountCents: number;
  shippingFeeCents: number;
};

function checkoutFinalTotal(quote: CheckoutQuote): number {
  const raw = quote.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  return raw - quote.discountCents + quote.shippingFeeCents;
}

function receiptNetValue(quote: CheckoutQuote): number {
  const base = quote.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  return base - quote.discountCents + quote.shippingFeeCents;
}
```

Trong **ví dụ giả định này**, hai hàm có cùng đầu vào, cùng quy tắc, cùng thời điểm và cùng hợp đồng trả về. Hai tên `checkoutFinalTotal` và `receiptNetValue` có thể khiến người đọc tưởng chúng khác nhau; hai bản sao công thức tạo thêm nguy cơ sửa lệch khi chính sách thay đổi.

Sau khi kiểm chứng bằng yêu cầu nghiệp vụ và test, có thể đặt một tên miền thống nhất và một nơi sở hữu phép tính:

```ts
function calculateAmountDueCents(quote: CheckoutQuote): number {
  const itemsSubtotalCents = quote.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  return itemsSubtotalCents
    - quote.discountCents
    + quote.shippingFeeCents;
}

function amountDueForCheckout(quote: CheckoutQuote): number {
  return calculateAmountDueCents(quote);
}

function amountDueForReceiptPreview(quote: CheckoutQuote): number {
  return calculateAmountDueCents(quote);
}
```

Hai hàm wrapper trên chỉ còn hữu ích nếu chúng là **điểm tích hợp có hợp đồng riêng** hoặc hỗ trợ chuyển đổi dần caller; trong code nội bộ đã sẵn sàng, các caller có thể gọi trực tiếp `calculateAmountDueCents`. Nếu bỏ wrapper, vẫn phải xem xét public API và các phép đo/ghi log đang phụ thuộc vào tên cũ.

**Tác dụng của thay đổi:** tên `amountDueCents` nêu rõ điều đang tính; công thức nằm tại một nơi; luồng checkout và bản xem trước biên nhận cùng sử dụng định nghĩa đã xác nhận. Mục tiêu không chỉ là “ít dòng hơn” mà là **giảm số nguồn sự thật cần đồng bộ**.

### Tên nội bộ và hợp đồng bên ngoài có thể khác nhau

Cổng thanh toán có thể yêu cầu request với trường `amount`:

```ts
interface PaymentGateway {
  capture(input: { amount: number; currency: "USD" }): Promise<void>;
}

async function captureQuotedAmount(
  quote: CheckoutQuote,
  gateway: PaymentGateway
): Promise<void> {
  const amountDueCents = calculateAmountDueCents(quote);
  await gateway.capture({
    amount: amountDueCents,
    currency: "USD"
  });
}
```

`amount` là tên do **hợp đồng bên ngoài** quy định. Adapter ở ranh giới biến đổi **giá trị `amountDueCents`** thành trường `amount` của gateway và chịu trách nhiệm kiểm chứng đơn vị gateway yêu cầu. Nếu gateway nhận đơn vị tiền chính thay vì cents, code phải chuyển đổi chính xác theo hợp đồng; ví dụ này giả định gateway nhận cents. Không đổi trường public chỉ để tên trông đồng nhất với mã nội bộ.

Ở luồng thanh toán thực tế, cần xét snapshot báo giá, voucher, thuế, làm tròn, tiền tệ, thanh toán một phần, idempotency và thời điểm capture. `amountDueCents` **không tự động** tương đương `amountCapturedCents`; chỉ dùng chung một quy tắc khi nghiệp vụ xác nhận.

## 6. Thống nhất thuật ngữ trong nhiều tầng nhưng không xóa ranh giới

Một khái niệm có thể đi qua các tầng:

```mermaid
flowchart LR
    U["UI: Số phải thanh toán"] --> API["API: amount_due_cents"]
    API --> APP["Application: amountDueCents"]
    APP --> DOMAIN["Domain: calculateAmountDueCents"]
    APP --> ADAPTER["Payment adapter"]
    ADAPTER --> EXT["Gateway: amount"]
```

Mũi tên thể hiện **mapping có chủ đích**. Các tên có thể tuân theo chuẩn ngôn ngữ/tích hợp khác nhau trong khi giữ một định nghĩa miền nhất quán. Nếu dữ liệu đi qua một event hoặc bảng lưu trữ, cần mô tả thêm **thời điểm chốt số tiền**: `quotedAmountDue` tại checkout có thể không phải `finalizedAmountDue` trong đơn đã tạo.

### Ranh giới bounded context

Một thuật ngữ không nhất thiết có cùng định nghĩa trên toàn công ty. Trong **Sales**, “customer” có thể là người đặt hàng; trong **Billing**, “bill-to party” là tổ chức chịu trách nhiệm thanh toán. Một entity `Customer` dùng toàn hệ thống có thể che mất sự khác biệt đó.

| Ngữ cảnh | Thuật ngữ phù hợp | Ý nghĩa |
| --- | --- | --- |
| Checkout | `amountDueCents` | Số khách cần thanh toán theo báo giá trong phạm vi Checkout |
| Payment | `captureAmountCents` | Số tiền được yêu cầu capture cho một giao dịch |
| Accounting | `outstandingBalanceCents` | Khoản còn phải thu sau ghi nhận bút toán |

Nơi kết nối các ngữ cảnh nên có **adapter/translation layer** hoặc hợp đồng chuyển đổi được đặt tên rõ. Không ép các mô hình dùng một tên chuẩn toàn cục nếu chúng thực sự biểu diễn các nghiệp vụ khác nhau. Đây là lý do cần **thống nhất trong phạm vi ý nghĩa**, thay vì chỉ chạy công cụ rename khắp repository.

## 7. Nhận diện code smell từ việc tên gọi lệch nhau

Tên gọi không nhất quán là một **manh mối thiết kế**, chưa đủ để kết luận phải refactor. Hãy kết hợp các dấu hiệu:

| Biểu hiện | Code smell liên quan | Giả thuyết cần kiểm chứng |
| --- | --- | --- |
| Cùng công thức tồn tại dưới tên `net`, `total`, `final` | **Duplicate Code** | Có một quy tắc cùng lý do thay đổi bị sao chép? |
| Đổi một tên nghiệp vụ buộc sửa nhiều mapper và biểu thức điều kiện | **Shotgun Surgery** | Có quy tắc hay mapping bị phân tán, hoặc đây là các tích hợp hợp lệ? |
| Lớp `OrderManager` vừa tính số phải trả, gửi email và xuất CSV | **Large Class / Divergent Change** | Lớp có quá nhiều lý do thay đổi độc lập? |
| `ReceiptService` đọc sâu vào `Order.discount.rules` để tự suy tính | **Feature Envy** | Quy tắc nên thuộc PricePolicy/Order hay domain service khác? |
| Hàm `processOrder` có tên chung, chứa các nhánh tính phí/gửi email/lưu kho | **Long Method** | Có các bước trách nhiệm và tác dụng phụ cần đặt tên riêng? |

Không nên giải thích mọi smell bằng lỗi đặt tên. Đôi khi **thiết kế sai làm tên trở nên mơ hồ**, và chỉ đổi tên sẽ che triệu chứng mà không giải quyết việc quy tắc nằm ở sai chỗ. Ngược lại, có trường hợp chính tên mơ hồ là nguyên nhân chính khiến người sửa hiểu nhầm; một refactor Rename Method/Variable đủ tạo cải thiện đáng kể.

## 8. Quy trình đổi thuật ngữ an toàn

```mermaid
flowchart TD
    A["1. Xác định khái niệm và tình huống thay đổi"] --> B["2. Liệt kê tên hiện có và người sử dụng"]
    B --> C["3. Đối chiếu định nghĩa, đơn vị, thời điểm"]
    C --> D{"Thật sự cùng một khái niệm?"}
    D -- "Không" --> E["Giữ tên phân biệt; ghi rõ mapping"]
    D -- "Có" --> F["4. Chọn tên chuẩn trong ngữ cảnh"]
    F --> G["5. Khóa hợp đồng bằng test"]
    G --> H["6. Rename/refactor từng ranh giới"]
    H --> I["7. Kiểm tra tương thích và hành vi"]
    I --> J["Cập nhật glossary và loại bỏ alias đã hết sử dụng"]
```

### Bước 1 — Gắn việc đặt tên với một thay đổi cụ thể

Ví dụ: “Khi đổi quy tắc tính số phải thanh toán, nhóm không biết phải sửa `finalTotal`, `netValue` hay `amountDue`”. Xác định tác động thật: lỗi lệch số tiền, thời gian review, hoặc những test đứt gãy vì tên thiếu rõ ràng.

### Bước 2 — Lần theo các chỗ sử dụng

Tìm tên trong khai báo, caller, test, tài liệu API, JSON/event schema, DTO, database, dashboard và log. Chú ý cả những nơi giá trị được **tính lại với tên khác**. Các tìm kiếm `total`, `due`, `net`, `charge`, `balance` chỉ là bước tìm ứng viên; mỗi kết quả phải đọc ngữ cảnh.

Ghi một bảng nhỏ:

| Vị trí | Tên hiện tại | Đơn vị/thời điểm | Người tiêu thụ | Kết luận tạm |
| --- | --- | --- | --- | --- |
| `CheckoutService` | `finalTotal` | cents, lúc báo giá | UI | Ứng viên của `amountDueCents` |
| `ReceiptPreview` | `netValue` | cents, cùng báo giá | Màn hình xem trước | Kiểm chứng có cùng quy tắc |
| `PaymentEvent` | `capturedAmount` | cents, lúc capture | Sổ cái | Khác khái niệm, giữ riêng |

### Bước 3 — Xác nhận ngữ nghĩa cùng người hiểu nghiệp vụ

Đối chiếu công thức, loại tiền, cách làm tròn, trường hợp lỗi, thời điểm chốt và ai có quyền thay đổi quy tắc. Trả lời được câu “Nếu hai tên cùng tồn tại với **hai giá trị khác nhau**, đó là lỗi hay tình huống hợp lệ?” Nếu có tình huống hợp lệ, chúng không phải từ đồng nghĩa hoàn toàn.

### Bước 4 — Chọn tên chuẩn và hợp đồng

Ưu tiên **thuật ngữ miền đang được người sử dụng và người làm nghiệp vụ hiểu nhất**, sau đó chọn tên code rõ loại giá trị, trạng thái và đơn vị. Thống nhất quy tắc viết tên theo ngôn ngữ và layer, nhưng tránh đổi tên với quy mô vượt quá phạm vi cần sửa. Ghi tên cũ → tên mới → nghĩa → ranh giới ngoại lệ vào tài liệu ngắn để người review đối chiếu.

### Bước 5 — Viết test trước khi đổi

Khóa các hành vi quan sát được: số tiền trong ví dụ, payload API, nội dung event, lỗi trả về, log quan trọng, câu truy vấn còn dùng field cũ. Với thay đổi chỉ rename nội bộ, test build/type-check và unit test liên quan thường đủ; nếu liên quan tích hợp, cần thêm contract/integration test tương ứng.

### Bước 6 — Đổi từng bước và giữ tương thích cần thiết

1. Dùng công cụ rename có hiểu tham chiếu cho symbol nội bộ để giảm bỏ sót caller.
2. Nếu tên được xuất ra ngoài qua JSON/API/event, đặt **adapter hoặc alias có thời hạn** khi cần tương thích; cập nhật producer và consumer theo kế hoạch triển khai.
3. Nếu đổi schema dữ liệu đã lưu, cân nhắc triển khai theo kiểu **expand → migrate → contract**: hỗ trợ dạng cũ/mới, chuyển dữ liệu/consumer, rồi mới bỏ dạng cũ khi có bằng chứng không còn phụ thuộc.
4. Chỉ gom các hàm/công thức vào một nguồn sau khi chứng minh chúng thật sự cùng quy tắc. Đừng thay logic cùng lúc với rename nếu có thể tách hai thay đổi để kiểm chứng.
5. Xóa alias cũ khi đã xác nhận không còn caller và hợp đồng không cần giữ; alias tồn tại vĩnh viễn khiến từ vựng lại phân mảnh.

Chiến lược cụ thể tùy phiên bản API, loại cơ sở dữ liệu, thứ tự triển khai và khả năng nâng cấp client; **không mặc định mọi hệ thống đều cần migration** khi chỉ đổi tên biến cục bộ.

### Bước 7 — Đánh giá hiệu quả bằng bằng chứng

Chạy test phù hợp, kiểm tra các điểm gọi, so sánh các payload/công thức trước và sau. Hỏi người review: “Khi thay đổi cùng một quy tắc vào lần tới, họ biết nên sửa ở đâu chưa?”. Cần kiểm chứng cả nguy cơ tăng coupling khi tạo một lớp “tên chuẩn toàn hệ thống”.

## 9. Test giúp bảo vệ **ý nghĩa**, không chỉ cách viết

Với `calculateAmountDueCents` của ví dụ, các test sau là **hợp đồng nghiệp vụ giả định**. Không tự áp chúng vào sản phẩm thật nếu quy tắc thanh toán khác:

| Trường hợp | Đầu vào | Kết quả theo ví dụ |
| --- | --- | --- |
| Không giảm giá/phí | 1 dòng `1000 × 2`, giảm 0, phí 0 | `2000` cents |
| Có giảm và phí | Dòng `1000 × 2`, giảm `300`, phí `100` | `1800` cents |
| Giỏ rỗng | Không dòng hàng, giảm 0, phí 0 | `0` cents |
| Hai caller của cùng báo giá | Checkout và preview nhận cùng dữ liệu, cùng policy | Giá trị bằng nhau |
| Đã thanh toán một phần | `amountDueCents = 1800`, thu `500` | `amountDueCents` vẫn `1800` theo báo giá; số dư có thể `1300` nếu hợp đồng cho phép |

Ví dụ dùng Vitest để thể hiện cách kiểm tra:

```ts
import { describe, expect, it } from "vitest";

describe("calculateAmountDueCents", () => {
  it("tính cùng quy tắc cho mọi nơi dùng báo giá", () => {
    const quote: CheckoutQuote = {
      lines: [{ unitPriceCents: 1000, quantity: 2 }],
      discountCents: 300,
      shippingFeeCents: 100
    };

    expect(calculateAmountDueCents(quote)).toBe(1800);
    expect(amountDueForCheckout(quote)).toBe(1800);
    expect(amountDueForReceiptPreview(quote)).toBe(1800);
  });
});
```

Test hai wrapper này chỉ kiểm tra tính nhất quán ở ví dụ. Trong hệ thống thật, cần thêm **contract test** cho API/gateway, trạng thái giao dịch, tiền tệ, lỗi và các nhánh làm tròn nếu có. Một rename đúng kỹ thuật nhưng khiến consumer không đọc được `amount` trong payload vẫn là thay đổi phá hợp đồng.

## 10. Chỉ số và bằng chứng để ưu tiên cải thiện

| Tín hiệu | Dùng để làm gì? | Giới hạn |
| --- | --- | --- |
| Số alias khác nhau cho một định nghĩa đã xác nhận | Xác định nơi giao tiếp khó hiểu và cần mapping | Số alias cao có thể hợp lệ ở nhiều ngữ cảnh/tích hợp |
| Số bản sao công thức cùng chính sách | Khoanh vùng Duplicate Code và nguy cơ sửa lệch | Giống cú pháp không đồng nghĩa cùng nghiệp vụ |
| Số điểm phải sửa trong một lần đổi quy tắc | Tìm nguy cơ Shotgun Surgery | Một thay đổi lớn hợp lệ có thể cần nhiều điểm sửa |
| Lịch sử PR/bug | Xem tên gây hiểu lầm hoặc quy tắc cập nhật thiếu ở đâu | Commit lớn không chứng minh quan hệ nhân quả |
| Contract test, trace payload, schema diff | Xác minh rename có phá client hay dữ liệu không | Test thiếu ngữ cảnh có thể bỏ sót integration |
| Thời gian review/trao đổi để làm rõ một thuật ngữ | Đo chi phí giao tiếp của mô hình tên gọi | Có nhiều nguyên nhân khác ảnh hưởng thời gian |

Không có ngưỡng thần kỳ như “có hơn ba từ đồng nghĩa thì phải refactor”. Hãy ưu tiên **khái niệm thay đổi thường xuyên, ảnh hưởng hành vi quan trọng và đã có bằng chứng gây nhầm lẫn**.

## 11. Khi nào không nên thống nhất thành một tên?

| Tình huống | Quyết định hợp lý |
| --- | --- |
| Hai giá trị bằng nhau ở một vài đơn nhưng khác thời điểm chốt | Giữ tên thể hiện snapshot/thời điểm |
| Checkout và Accounting dùng “số phải thu” theo chính sách khác nhau | Giữ mô hình từng bounded context, có adapter chuyển đổi rõ |
| API công khai yêu cầu `amount` còn nội bộ dùng `amountDueCents` | Giữ contract ngoài, mapping tại biên |
| Một công cụ tính toán có từ viết tắt chuẩn ngành được team hiểu rõ | Có thể giữ nếu định nghĩa và phạm vi rõ |
| Một số tên khác nhau chỉ để phân biệt vai trò của dữ liệu | Giữ sự phân biệt: `payerId`, `recipientId` dù đôi khi trùng |
| Đổi tên hàng loạt gây rủi ro tương thích mà chưa có bằng chứng lợi ích | Ưu tiên sửa nơi gây lỗi/nhầm; lên kế hoạch chuyển tiếp nếu cần |

Một nguyên tắc đi cùng việc thống nhất thuật ngữ là **không trộn những trách nhiệm khác nhau chỉ vì có cùng từ “order”, “customer” hoặc “payment” trong tên**. Một `OrderEverythingService` có thể giảm số tên nhưng tạo Large Class và coupling khó kiểm soát hơn.

## 12. Bài tập vận dụng

### Bài tập A — Tìm đồng nghĩa có bằng chứng

Trong cùng module Checkout có `cartPayable`, `orderFinalPrice` và `amountToCharge`, tất cả cho ra `2400` trong test hiện tại. Hãy liệt kê **ít nhất năm điều** cần xác minh trước khi chọn một tên chung.

**Gợi ý:** đối tượng nghiệp vụ, thời điểm chốt giá, phí/thuế/giảm giá, tiền tệ và đơn vị, trạng thái thanh toán, quy tắc refund, caller ngoài hệ thống. Một test bằng nhau chưa đủ kết luận.

### Bài tập B — Phân biệt các trạng thái

Một sự kiện `PaymentAuthorized` có `amount = 5000`, nhưng sau đó `PaymentCaptured` ghi `amount = 4700`. Có nên đổi cả hai thành `paidAmount`?

**Gợi ý:** Không nên nếu event phản ánh hai bước vòng đời khác nhau. Đặt `authorizedAmount` và `capturedAmount`, mô tả đơn vị và tình huống capture một phần. Tránh đổi tên làm mất thông tin nghiệp vụ.

### Bài tập C — Đặt tên lại hàm có tác dụng phụ

Một hàm `getReceipt()` thực tế ghi database, gửi email rồi trả mã biên nhận. Bạn sẽ chọn tên gì và có cần tách trách nhiệm không?

**Gợi ý:** Chọn tên biểu thị hành vi thực như `issueReceiptAndNotify` nếu đó là use case được xác nhận; xem xét tách các bước lưu/gửi thành cộng tác viên với tên rõ. Chỉ rename sang `calculateReceipt` là sai vì che tác dụng phụ.

### Bài tập D — Lập bản đồ tương thích

Code nội bộ muốn đổi `netValue` thành `amountDueCents`, nhưng ứng dụng mobile đã phát hành vẫn đọc JSON `net_value`. Hãy đề xuất thứ tự triển khai an toàn.

**Gợi ý:** Giữ hợp đồng cũ qua adapter hoặc version khi cần; bổ sung test cho mobile; giới thiệu field/endpoint mới theo kế hoạch; cập nhật consumer; đo việc ngừng sử dụng hợp đồng cũ; bỏ alias chỉ sau khi có chứng cứ và kế hoạch tương thích.

### Mẫu ghi chú quyết định đặt tên

```text
Ngữ cảnh:          Checkout
Khái niệm:         Số phải thanh toán theo báo giá
Định nghĩa:        Tiền hàng - giảm giá được chấp nhận + phí vận chuyển
Đơn vị:            USD cents (số nguyên), ví dụ bài học
Thời điểm:         Khi lập báo giá, trước capture
Tên chuẩn:         amountDueCents
Tên cần xem xét:   finalTotal, payableValue, receiptNetValue
Phản ví dụ:        amountCapturedCents, outstandingBalanceCents
Chủ sở hữu:        Người phụ trách quy tắc Checkout
Biên tích hợp:     Gateway dùng field amount; mapping tại adapter
Bằng chứng:        Yêu cầu, call sites, test, lịch sử PR
Thay đổi đề xuất:  Rename nội bộ, gom công thức nếu cùng ngữ nghĩa
Đảm bảo:           Unit/contract test, kiểm tra consumer/schema
Tiêu chí hoàn tất: Một định nghĩa, tên rõ ràng, hợp đồng ngoài ổn định
```

## Ghi nhớ

**Thống nhất thuật ngữ là thống nhất ý nghĩa trước khi thống nhất cách viết.** Với một khái niệm xuất hiện ở nhiều nơi, hãy xác nhận phạm vi nghiệp vụ, công thức, đơn vị, thời điểm và quyền sở hữu; chọn tên thể hiện ý định; rồi lần theo các tầng để đổi tên hoặc đặt mapping rõ ràng. Dùng **test, lịch sử thay đổi và chỉ số** để xem tên không nhất quán có tạo rủi ro Duplicate Code hay Shotgun Surgery thực tế hay không. Khi hai khái niệm chỉ *trông giống* nhau, giữ sự khác biệt bằng tên chính xác. Refactoring có giá trị khi làm người tiếp theo hiểu **mã đang nói về điều gì và nên thay đổi ở đâu**, trong khi hành vi và các hợp đồng cần giữ vẫn được bảo vệ.
