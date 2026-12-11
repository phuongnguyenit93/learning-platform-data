# Liên kết với định dạng, giao thức và quy ước bên ngoài

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận diện cách định dạng dữ liệu, giao thức truyền thông và quy ước của hệ thống bên ngoài tạo ra phụ thuộc trong phần mềm.
- Phân biệt mô hình dữ liệu nội bộ với DTO và cấu trúc thông điệp của đối tác.
- Thiết kế adapter và lớp chuyển đổi để giới hạn tác động khi nhà cung cấp thay đổi hợp đồng.
- Lựa chọn chiến lược tương thích phiên bản và kiểm thử hợp đồng ở ranh giới tích hợp.

## 1. Phụ thuộc bên ngoài cũng là coupling

Một ứng dụng hiếm khi hoạt động độc lập. Nó có thể trao đổi dữ liệu với cổng thanh toán, gọi API của đối tác, nhận webhook, gửi thông điệp qua message broker hoặc nhập tệp do hệ thống khác tạo ra. Mỗi bên có cách biểu diễn dữ liệu và quy tắc giao tiếp riêng.

Khi mã nghiệp vụ phụ thuộc trực tiếp vào những chi tiết đó, hệ thống hình thành **coupling với định dạng, giao thức và quy ước bên ngoài**. Phụ thuộc có thể xuất hiện ở nhiều mức:

- **Định dạng dữ liệu:** tên trường JSON, cấu trúc XML, kiểu dữ liệu, cách biểu diễn ngày giờ, tiền tệ, mã trạng thái, giá trị rỗng và quy tắc mã hóa ký tự.
- **Giao thức:** HTTP, webhook, hàng đợi thông điệp, truyền tệp, cách thiết lập kết nối, xác thực, timeout, retry và cách xác nhận đã nhận dữ liệu.
- **Quy ước tích hợp:** tên header, quy tắc phân trang, cách sắp xếp, quy ước đặt tên, định dạng lỗi, idempotency key, phiên bản API và ý nghĩa của từng trạng thái.

Ví dụ, một hệ thống bán hàng có thể dùng trạng thái nội bộ `paid`, `cancelled` và `refunded`. Cổng thanh toán lại gửi `CAPTURED`, `VOIDED` và `RETURNED`. Nếu nhiều lớp nghiệp vụ trực tiếp kiểm tra các chuỗi do nhà cung cấp định nghĩa, một thay đổi nhỏ trong API có thể lan ra toàn hệ thống.

Liên kết lỏng ở ranh giới tích hợp có nghĩa là ứng dụng hiểu hợp đồng bên ngoài tại một khu vực được kiểm soát, sau đó chuyển dữ liệu và hành vi ấy sang mô hình mà phần mềm sở hữu. Khi đối tác đổi tên trường, chuyển giao thức hoặc thêm một trạng thái, thay đổi chủ yếu được xử lý tại khu vực tích hợp.

## 2. Ba dạng phụ thuộc thường gặp

### 2.1. Phụ thuộc vào định dạng và cấu trúc dữ liệu

Định dạng mô tả cách dữ liệu được tổ chức và biểu diễn. Hai hệ thống cùng trao đổi JSON vẫn có thể không tương thích nếu chúng khác nhau về tên trường, kiểu dữ liệu hoặc ý nghĩa.

Ví dụ, một bên gửi:

```json
{
  "order_no": "A-1042",
  "paid_at": "2026-12-11T08:30:00Z",
  "total": {
    "amount": "125.50",
    "currency": "USD"
  }
}
```

Hệ thống nhận có thể đang dùng `orderId`, `paidAt` và `Money`. Nếu lớp nghiệp vụ trực tiếp đọc `order_no`, `paid_at` hoặc giả định `amount` luôn là số dấu phẩy động, cấu trúc của đối tác đã rò rỉ vào mô hình nội bộ.

Những thay đổi thường gây lỗi gồm:

- Đổi tên hoặc di chuyển trường, ví dụ từ `customer.id` sang `customer.customer_id`.
- Đổi kiểu dữ liệu, ví dụ số thành chuỗi, một giá trị thành danh sách hoặc một trường bắt buộc thành tùy chọn.
- Thay đổi ý nghĩa của `null`, chuỗi rỗng, trường bị thiếu hoặc giá trị mặc định.
- Thay định dạng thời gian, múi giờ, đơn vị đo hoặc cách biểu diễn số tiền.
- Thêm một giá trị enum mà mã cũ không biết cách xử lý.

Không nên xem JSON, XML hay một schema là hợp đồng đầy đủ nếu chưa xác định ý nghĩa của dữ liệu. Chẳng hạn, chuỗi `2026-12-11T08:30:00Z` thể hiện một thời điểm UTC; chuỗi `2026-12-11 08:30` không cho biết múi giờ. Hai chuỗi có hình thức gần nhau nhưng có thể mang ý nghĩa khác nhau.

### 2.2. Phụ thuộc vào giao thức truyền thông

Giao thức quy định cách hai hệ thống trao đổi thông tin. Với HTTP, điều đó bao gồm method, URL, header, mã trạng thái, body, xác thực và thời gian chờ. Với message broker, nó có thể bao gồm tên topic, key phân vùng, định dạng envelope, cơ chế xác nhận, thứ tự và chính sách giao nhận.

Một thành phần nghiệp vụ sẽ khó thay đổi nếu nó tự quản lý chi tiết kết nối HTTP, tạo header xác thực, đọc mã trạng thái hoặc gọi trực tiếp SDK của broker. Khi chuyển từ REST sang messaging, hoặc từ nhà cung cấp này sang nhà cung cấp khác, mã nghiệp vụ có thể phải thay đổi dù quy tắc nghiệp vụ không đổi.

Giao thức còn mang theo các đặc tính vận hành. Ví dụ, một yêu cầu HTTP có thể timeout sau khi máy chủ đã xử lý xong nhưng phản hồi chưa tới nơi. Gửi lại yêu cầu mà không có cơ chế idempotency có thể tạo giao dịch trùng lặp. Với thông điệp, hệ thống có thể nhận cùng một sự kiện nhiều lần hoặc nhận sự kiện không theo thứ tự. Những đặc tính này cần được thể hiện rõ trong hợp đồng tích hợp.

### 2.3. Phụ thuộc vào quy ước của nhà cung cấp

Nhiều phụ thuộc không nằm trong schema hay giao thức mà nằm trong quy ước. Ví dụ:

- API dùng `page` và `page_size`, trong khi ứng dụng nội bộ dùng cursor.
- Một nhà cung cấp trả lỗi nghiệp vụ trong HTTP 200 với trường `success: false`.
- Header `X-Request-Id` được dùng để đối chiếu log, còn `Idempotency-Key` dùng để chống tạo thao tác trùng.
- Mã trạng thái `PENDING` có nghĩa đã tiếp nhận, nhưng chưa có nghĩa là giao dịch đã hoàn tất.
- Webhook phải được xác minh chữ ký trên đúng chuỗi byte của request body trước khi giải mã và xử lý.

Nếu quy ước này bị sao chép vào nhiều nơi, đội phát triển phải tìm và sửa nhiều vị trí mỗi khi đối tác thay đổi tài liệu hoặc cách vận hành. Tập trung việc diễn giải quy ước vào một adapter giúp giảm phạm vi ảnh hưởng và tạo một nơi rõ ràng để kiểm tra.

## 3. Tách hợp đồng bên ngoài khỏi mô hình nội bộ

Một cách hiệu quả để giảm coupling là dùng **DTO (Data Transfer Object)** ở ranh giới tích hợp. DTO mô tả dữ liệu được nhận hoặc gửi theo hợp đồng của hệ thống bên ngoài. Mô hình miền (domain model) thể hiện khái niệm và quy tắc mà ứng dụng sở hữu.

Hai mô hình có thể chứa thông tin tương tự nhưng phục vụ mục đích khác nhau:

| Khía cạnh | DTO bên ngoài | Mô hình nội bộ |
| --- | --- | --- |
| Mục đích | Tuân thủ schema và quy ước của đối tác. | Biểu diễn khái niệm và quy tắc của ứng dụng. |
| Tên và cấu trúc | Theo hợp đồng API hoặc thông điệp. | Theo ngôn ngữ nghiệp vụ nội bộ. |
| Vòng đời | Có thể thay đổi theo phiên bản nhà cung cấp. | Thay đổi theo quyết định thiết kế và nhu cầu nghiệp vụ. |
| Kiểu dữ liệu | Có thể là chuỗi, số hoặc trường tùy chọn theo schema. | Nên thể hiện rõ ý nghĩa và bất biến cần bảo vệ. |

Không nhất thiết phải tạo một bản sao DTO cho mọi lời gọi. Hãy tách mô hình khi dữ liệu bên ngoài có khả năng thay đổi độc lập, có quy tắc chuyển đổi đáng kể hoặc không phù hợp với khái niệm nội bộ. Với một tích hợp nhỏ và ổn định, một kiểu dữ liệu đơn giản có thể là đủ.

## 4. Dùng adapter và lớp chuyển đổi tại ranh giới

Trong kiến trúc ports and adapters (hexagonal architecture), phần nghiệp vụ định nghĩa khả năng mà nó cần thông qua một port. Adapter bên ngoài thực hiện port đó bằng cách giao tiếp với API, giao thức hoặc định dạng cụ thể.

Ví dụ, hệ thống nhận webhook thanh toán. Nhà cung cấp gửi payload theo schema riêng, nhưng nghiệp vụ chỉ cần biết một đơn hàng đã được thanh toán với số tiền và thời điểm nào.

### 4.1. Mô hình dữ liệu từ nhà cung cấp

```ts
type ProviderPaymentWebhook = {
  event_type: "PAYMENT_CAPTURED" | "PAYMENT_REVERSED";
  occurred_at: string;
  data: {
    order_no: string;
    payment_ref: string;
    amount: {
      value: string;
      currency: string;
    };
  };
};

type Money = {
  minorUnits: bigint;
  currency: string;
};

type PaymentCaptured = {
  kind: "payment-captured";
  orderId: string;
  paymentId: string;
  occurredAt: Date;
  amount: Money;
};
```

`ProviderPaymentWebhook` phản ánh cách nhà cung cấp đặt tên và tổ chức payload. `PaymentCaptured` diễn đạt sự kiện theo ngôn ngữ của ứng dụng. Mô hình nội bộ không cần mang theo tên trường `order_no` hay mã `PAYMENT_CAPTURED`.

### 4.2. Chuyển đổi và xác thực

Adapter chịu trách nhiệm xác thực payload, kiểm tra những giả định cần thiết và chuyển đổi nó thành kiểu nội bộ. Ví dụ dưới đây minh họa phần ánh xạ; trong hệ thống thật, bước xác minh chữ ký webhook và kiểm tra schema phải được thực hiện trước khi tin cậy dữ liệu.

```ts
function parseProviderPayment(
  payload: ProviderPaymentWebhook,
): PaymentCaptured {
  if (payload.event_type !== "PAYMENT_CAPTURED") {
    throw new Error("Unsupported payment event");
  }

  const occurredAt = new Date(payload.occurred_at);
  if (Number.isNaN(occurredAt.getTime())) {
    throw new Error("Invalid event timestamp");
  }

  const amountText = payload.data.amount.value;
  if (!/^\d+(\.\d{1,2})?$/.test(amountText)) {
    throw new Error("Invalid payment amount");
  }

  const [whole, fraction = ""] = amountText.split(".");
  const minorUnits = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0"));

  return {
    kind: "payment-captured",
    orderId: payload.data.order_no,
    paymentId: payload.data.payment_ref,
    occurredAt,
    amount: {
      minorUnits,
      currency: payload.data.amount.currency,
    },
  };
}
```

Ví dụ trên giả định số tiền có hai chữ số thập phân. Ứng dụng thực tế phải dùng quy tắc thập phân phù hợp với từng loại tiền tệ và hợp đồng nhà cung cấp; không thể mặc định mọi loại tiền đều có hai chữ số lẻ. Việc chuyển tiền sang số nguyên đơn vị nhỏ nhất giúp tránh sai số dấu phẩy động, nhưng quy tắc quy đổi vẫn phải được xác định rõ.

Một port ở phía ứng dụng có thể nhận sự kiện đã chuẩn hóa:

```ts
interface PaymentEventHandler {
  handle(event: PaymentCaptured): Promise<void>;
}

class ProviderWebhookAdapter {
  constructor(private readonly handler: PaymentEventHandler) {}

  async receive(payload: ProviderPaymentWebhook): Promise<void> {
    const event = parseProviderPayment(payload);
    await this.handler.handle(event);
  }
}
```

Luồng xử lý có thể biểu diễn như sau:

```mermaid
flowchart LR
    P[Nhà cung cấp thanh toán] -->|Webhook JSON| A[ProviderWebhookAdapter]
    A --> V[Xác minh và kiểm tra schema]
    V --> M[Ánh xạ DTO sang sự kiện nội bộ]
    M --> H[PaymentEventHandler]
    H --> D[Quy tắc nghiệp vụ]
```

Nếu nhà cung cấp đổi `order_no` thành `order_id`, adapter và kiểm thử ánh xạ là nơi cần xem xét đầu tiên. Quy tắc xử lý thanh toán vẫn làm việc với `orderId` và `PaymentCaptured`.

## 5. Cô lập cả giao thức, không chỉ dữ liệu

Tách DTO khỏi domain model chưa đủ nếu logic nghiệp vụ vẫn tự gọi HTTP client hoặc phụ thuộc trực tiếp vào SDK của đối tác. Hãy đặt thao tác giao tiếp sau một port do ứng dụng định nghĩa.

Ví dụ, nghiệp vụ cần tra cứu trạng thái thanh toán:

```ts
type PaymentStatus = "pending" | "paid" | "failed";

interface PaymentStatusReader {
  getStatus(paymentId: string): Promise<PaymentStatus>;
}
```

Một `HttpPaymentStatusAdapter` có thể thực hiện port này bằng REST. Adapter chịu trách nhiệm tạo URL, gắn thông tin xác thực, gửi request, xử lý timeout, chuyển mã trạng thái HTTP và ánh xạ response. Một adapter khác có thể đọc trạng thái từ message store hoặc API của nhà cung cấp mới.

Mã nghiệp vụ chỉ gọi `getStatus(paymentId)` và xử lý ba trạng thái nội bộ đã thống nhất. Nếu phải thay REST bằng một giao thức khác, nhóm có thể thay adapter và cấu hình lắp ghép. Việc thay thế vẫn cần xác minh rằng adapter mới đáp ứng cùng ngữ nghĩa, độ tin cậy và yêu cầu vận hành.

Một adapter giao thức cần xử lý rõ các tình huống sau:

- **Timeout:** thời gian chờ tối đa là bao lâu và bên gọi nhận kết quả gì khi hết thời gian?
- **Retry:** lỗi nào được thử lại, giới hạn số lần và khoảng chờ ra sao? Không retry mù quáng các thao tác có tác dụng phụ.
- **Idempotency:** cùng một yêu cầu được gửi nhiều lần có tạo nhiều giao dịch không? Khóa idempotency được lưu và kiểm tra ở đâu?
- **Xác thực và chữ ký:** token hoặc chữ ký được kiểm tra ở ranh giới nào, cách xoay vòng bí mật ra sao?
- **Mã lỗi:** lỗi mạng, lỗi xác thực, lỗi giới hạn tốc độ và lỗi nghiệp vụ được phân loại như thế nào?
- **Quan sát vận hành:** request ID, correlation ID và thông tin chẩn đoán được ghi nhận mà không làm lộ dữ liệu nhạy cảm.

Các chi tiết này là một phần của hợp đồng tích hợp. Chuyển chúng vào adapter giúp quy tắc nghiệp vụ không phải biết header, mã HTTP hay cơ chế retry cụ thể.

## 6. Quản lý thay đổi và tương thích phiên bản

Hợp đồng bên ngoài có thể thay đổi vì nhà cung cấp phát hành API mới, thêm trường hoặc ngừng hỗ trợ phiên bản cũ. Một thay đổi có thể tương thích với bên nhận này nhưng phá vỡ bên nhận khác.

Một số dạng thay đổi thường gặp:

| Thay đổi | Rủi ro tương thích | Cách xử lý thường dùng |
| --- | --- | --- |
| Thêm trường tùy chọn | Thấp nếu bên nhận bỏ qua trường chưa biết. | Kiểm tra schema và duy trì khả năng bỏ qua trường mở rộng khi phù hợp. |
| Thêm giá trị enum | Có thể cao nếu mã cũ giả định chỉ có các giá trị đã biết. | Có nhánh xử lý trạng thái chưa hỗ trợ và cảnh báo rõ ràng. |
| Đổi tên hoặc xóa trường | Cao vì bên nhận cũ có thể không đọc được dữ liệu. | Dùng phiên bản mới, hỗ trợ giai đoạn chuyển tiếp hoặc adapter ánh xạ cả hai dạng. |
| Đổi kiểu hoặc ý nghĩa trường | Cao vì dữ liệu có thể được diễn giải sai. | Xác định hợp đồng mới và kiểm thử chuyển đổi cụ thể. |
| Thay giao thức hoặc cơ chế xác thực | Có thể ảnh hưởng cả kết nối và vận hành. | Cô lập ở adapter, triển khai song song khi cần và kiểm thử môi trường tích hợp. |

Một số nguyên tắc hữu ích:

1. **Ưu tiên thay đổi cộng thêm khi có thể:** thêm trường tùy chọn thường dễ tương thích hơn đổi nghĩa hoặc xóa trường hiện tại.
2. **Không giả định enum luôn đóng:** nếu nhà cung cấp có thể thêm trạng thái, mã xử lý nên có nhánh cho giá trị chưa biết. Chỉ bỏ qua khi việc bỏ qua không làm mất một quyết định nghiệp vụ quan trọng.
3. **Phiên bản hóa có chủ đích:** xác định phiên bản trong URL, header, schema hoặc envelope theo hợp đồng thực tế. Tránh để mã nội bộ rải rác các điều kiện kiểm tra phiên bản.
4. **Duy trì giai đoạn chuyển tiếp:** khi có thể, adapter đọc cả cấu trúc cũ và mới trong khoảng thời gian đã thống nhất, sau đó loại bỏ đường cũ khi không còn người dùng.
5. **Ghi nhận thay đổi:** theo dõi tài liệu, changelog và thông báo ngừng hỗ trợ của nhà cung cấp; chuẩn bị kiểm thử trước ngày chuyển đổi.

Không có một quy tắc tương thích phù hợp cho mọi API. Ví dụ, một bên nhận có thể bỏ qua trường JSON chưa biết, nhưng một hệ thống xử lý thanh toán không thể tùy tiện bỏ qua trạng thái mới nếu trạng thái ấy ảnh hưởng đến số dư hoặc quyết định giao hàng.

## 7. Kiểm thử hợp đồng tại ranh giới

Kiểm thử đơn vị của lớp nghiệp vụ không thể chứng minh rằng adapter giao tiếp đúng với đối tác. Ngược lại, một kiểm thử end-to-end duy nhất cũng khó xác định chính xác phần nào đã sai. Nên chọn nhiều mức kiểm thử phù hợp với ranh giới:

### Kiểm thử ánh xạ và xác thực

Cho adapter các payload hợp lệ và không hợp lệ để xác minh việc chuyển đổi. Bao gồm trường bị thiếu, kiểu sai, ngày giờ không hợp lệ, tiền tệ không hỗ trợ và giá trị enum chưa biết. Kiểm tra cả ý nghĩa sau ánh xạ, không chỉ việc hàm không phát sinh lỗi.

### Contract test

Contract test xác minh bên cung cấp và bên sử dụng hiểu cùng một hợp đồng. Có thể kiểm tra:

- Request được gửi có đúng method, đường dẫn, header và cấu trúc body không?
- Adapter có xử lý đúng các response, mã lỗi và trường tùy chọn đã cam kết không?
- Payload webhook có được xác minh và ánh xạ theo schema đã công bố không?
- Adapter có tuân thủ quy tắc timeout, retry và idempotency đã thỏa thuận không?

Nếu nhà cung cấp cung cấp sandbox hoặc bộ ví dụ hợp đồng, hãy dùng chúng để đối chiếu. Với hệ thống do nhiều nhóm cùng phát triển, consumer-driven contract test có thể giúp bên sử dụng công bố các giả định cần thiết để bên cung cấp xác minh trước khi phát hành.

### Integration test

Integration test kiểm tra kết nối với sandbox hoặc môi trường tương thích của đối tác. Tập trung vào cấu hình xác thực, chứng chỉ, chữ ký, giao thức, encoding và các hành vi mà mock không thể chứng minh. Giới hạn số lượng kiểm thử gọi hệ thống thật để bộ kiểm thử vẫn ổn định và có chi phí hợp lý.

### Kiểm thử tương thích với dữ liệu mẫu

Lưu các payload đã được ẩn dữ liệu nhạy cảm làm fixture để phát hiện thay đổi schema. Fixture nên có phiên bản hoặc nguồn gốc rõ ràng; dữ liệu mẫu cũ không tự động chứng minh hợp đồng hiện tại vẫn đúng.

## 8. Các lỗi thiết kế thường gặp

**Để DTO của nhà cung cấp đi sâu vào domain.** Khi nhiều lớp nội bộ nhận trực tiếp kiểu `ProviderPaymentWebhook`, đổi schema sẽ buộc sửa nhiều nơi. Hãy ánh xạ ở ranh giới và truyền kiểu nội bộ qua các lớp nghiệp vụ.

**Dùng một mô hình chung cho mọi đối tác.** Các nhà cung cấp có thể dùng cùng một từ nhưng ý nghĩa khác nhau. Ép tất cả vào một cấu trúc tổng quát dễ làm mất ngữ nghĩa và tạo nhiều trường tùy chọn. Chỉ tạo mô hình chung khi các khái niệm thực sự tương đương; nếu không, giữ adapter và mô hình riêng rồi chuyển về khái niệm nghiệp vụ cần thiết.

**Tạo lớp trừu tượng chỉ để đổi tên lời gọi.** Một interface có cùng phương thức và kiểu dữ liệu với SDK bên ngoài nhưng không che giấu khác biệt quan trọng có thể chỉ chuyển coupling sang một nơi khác. Ranh giới tốt cần thể hiện nhu cầu của ứng dụng, xử lý khác biệt về lỗi, dữ liệu và vòng đời khi cần.

**Bỏ qua trạng thái hoặc trường chưa biết.** Cách này có thể làm hệ thống tiếp tục chạy nhưng âm thầm đưa ra quyết định sai. Hãy xác định trường nào có thể bỏ qua, trường nào cần từ chối hoặc đưa vào hàng chờ xử lý thủ công.

**Giả định retry luôn an toàn.** Một timeout không cho biết thao tác phía đối tác đã thất bại. Trước khi retry thao tác tạo giao dịch, cần hiểu cơ chế idempotency và cách truy vấn kết quả đã xử lý.

**Xem kiểm thử với mock là bằng chứng tích hợp thành công.** Mock kiểm tra cách mã gọi sử dụng một hợp đồng giả định. Nó không xác nhận endpoint, chứng chỉ, schema hay hành vi thực tế của nhà cung cấp. Cần contract test và integration test cho các rủi ro đó.

**Tạo quá nhiều lớp chuyển đổi.** Mỗi lớp mapping làm tăng công sức theo dõi dữ liệu. Chỉ thêm ranh giới khi nó cô lập một thay đổi độc lập, bảo vệ mô hình miền hoặc làm rõ trách nhiệm tích hợp.

## 9. Quy trình giảm coupling khi tích hợp một hệ thống mới

Khi bắt đầu kết nối với API, webhook, message broker hoặc định dạng tệp mới, có thể thực hiện theo trình tự sau:

1. **Đọc hợp đồng của đối tác:** xác định schema, giao thức, xác thực, ý nghĩa trường, giới hạn tốc độ, timeout, retry, lỗi và chính sách phiên bản.
2. **Xác định nhu cầu nghiệp vụ:** ghi rõ ứng dụng cần khả năng nào và những khái niệm nội bộ nào sẽ được sử dụng. Không đưa toàn bộ schema đối tác vào mô hình miền.
3. **Định nghĩa port và kiểu nội bộ:** tạo hợp đồng nhỏ phản ánh nhu cầu của ứng dụng, bao gồm ngữ nghĩa thành công, thất bại và tác dụng phụ.
4. **Tạo adapter:** đặt mã gọi SDK, HTTP, broker hoặc parser tệp tại ranh giới. Ánh xạ DTO bên ngoài sang kiểu nội bộ và ngược lại khi gửi dữ liệu.
5. **Xử lý quy tắc vận hành:** xác định timeout, retry, idempotency, xác thực chữ ký, logging và correlation ID.
6. **Kiểm thử hợp đồng:** kiểm thử mapping, dữ liệu không hợp lệ, response lỗi, phiên bản và tích hợp với môi trường phù hợp.
7. **Theo dõi thay đổi:** ghi nhận phiên bản API, ngày ngừng hỗ trợ, người phụ trách và cách triển khai chuyển tiếp.

Sau khi hoàn thành, một thay đổi ở nhà cung cấp nên bắt đầu bằng việc xem xét adapter và hợp đồng tương ứng. Nếu thay đổi đó buộc nhiều quy tắc nghiệp vụ phải sửa, hãy kiểm tra xem chi tiết bên ngoài có đang rò rỉ qua ranh giới hay không.

## 10. Checklist thiết kế ranh giới tích hợp

- DTO bên ngoài đã được phân biệt với mô hình miền ở những nơi có rủi ro thay đổi chưa?
- Tên trường, enum, đơn vị đo, múi giờ và quy tắc `null` đã được diễn giải rõ chưa?
- Mã nghiệp vụ có phụ thuộc trực tiếp vào HTTP client, SDK, topic hoặc schema của đối tác không?
- Adapter có chuyển đổi lỗi kỹ thuật và lỗi nghiệp vụ thành kết quả nội bộ có ý nghĩa không?
- Timeout, retry, idempotency và xác thực đã có chính sách cụ thể chưa?
- Trường hoặc trạng thái chưa biết được xử lý theo cách an toàn và có thể quan sát không?
- Có kiểm thử mapping, contract test và integration test cho những rủi ro phù hợp không?
- Có kế hoạch khi API đổi phiên bản hoặc ngừng hỗ trợ không?

Giảm coupling với định dạng, giao thức và quy ước bên ngoài giúp phần mềm giữ được ngôn ngữ và quy tắc riêng. Adapter và hợp đồng rõ ràng tạo một vùng kiểm soát nơi nhóm có thể xác thực, chuyển đổi và theo dõi thay đổi của đối tác. Nhờ đó, hệ thống dễ thay nhà cung cấp, nâng cấp giao thức và bảo trì các tích hợp mà ít làm xáo trộn logic nghiệp vụ.
