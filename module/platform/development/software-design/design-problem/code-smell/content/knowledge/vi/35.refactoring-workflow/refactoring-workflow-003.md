# Chọn kỹ thuật phù hợp giả thuyết về trách nhiệm hoặc phụ thuộc

Một nhóm phát hiện OrderService vừa tính tổng tiền, áp dụng ưu đãi, kiểm tra quyền hủy, cập nhật trạng thái, ghi database và gửi email. Có người đề xuất Extract Class vì class có quá nhiều method; người khác muốn thêm interface cho mọi dependency; một người nữa muốn chuyển toàn bộ logic sang domain entity. Cả ba đều là kỹ thuật refactoring có thể hữu ích, nhưng chưa có bằng chứng cho thấy kỹ thuật nào giải quyết đúng vấn đề đang gặp.

Refactoring hiệu quả bắt đầu bằng một **giả thuyết về trách nhiệm hoặc phụ thuộc**. Ví dụ: “Quy tắc giảm giá thay đổi độc lập với quy tắc vận chuyển và đang khiến cùng một class phải sửa vì nhiều lý do”; hoặc “OrderService đọc sâu dữ liệu PaymentAttempt để tự quyết định khả năng hoàn tiền, trong khi invariant đó thuộc Billing”. Sau đó ta tìm bằng chứng, thử một thay đổi nhỏ và kiểm tra xem cấu trúc mới có làm thay đổi lan truyền theo cách dự đoán hay không.

Bài học thuộc chương **Quy trình tái cấu trúc** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Học phần giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; người học kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc. Trọng tâm bài này là **chọn kỹ thuật dựa trên giả thuyết có thể kiểm chứng về trách nhiệm hoặc phụ thuộc**, thay vì chọn theo tên smell hoặc sở thích cá nhân.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu giả thuyết rõ ràng về trách nhiệm, quyền sở hữu dữ liệu, luồng thay đổi hoặc hướng phụ thuộc.
2. Phân biệt dấu hiệu code smell với nguyên nhân thiết kế cần giải quyết.
3. Thu thập bằng chứng từ caller, dữ liệu, lịch sử thay đổi, test và dependency graph.
4. Chọn Extract Method, Move Method, Extract Class, Encapsulate Collection, Introduce Parameter Object hoặc các kỹ thuật khác theo vấn đề thực tế.
5. Phân biệt việc tách trách nhiệm với việc chỉ tạo thêm lớp trung gian.
6. Chọn giải pháp cho phụ thuộc vào chi tiết triển khai bằng interface/port, dependency inversion hoặc module boundary khi có lý do.
7. Kiểm tra giả thuyết bằng test trước/sau và đánh giá tác động phụ.
8. Biết khi nào không nên refactor hoặc cần đổi giả thuyết khi bằng chứng không ủng hộ.

## 2. Từ code smell đến giả thuyết thiết kế

Code smell là tín hiệu để đặt câu hỏi. Nó không phải chẩn đoán hoàn chỉnh và càng không phải lệnh gọi một refactoring cụ thể.

Ví dụ:

- Long Method có thể do nhiều bước thuộc các trách nhiệm khác nhau, hoặc do một thuật toán thống nhất nhưng phức tạp.
- Large Class có thể gộp nhiều lý do thay đổi, hoặc chỉ là một aggregate có nhiều invariant liên quan.
- Duplicate Code có thể là một quy tắc bị sao chép, hoặc là hai chính sách khác nhau tình cờ có cú pháp giống nhau.
- Feature Envy có thể là vấn đề trách nhiệm vì hành vi nằm sai nơi, hoặc là application service hợp lý đang phối hợp dữ liệu từ nhiều module.
- Shotgun Surgery có thể do một quy tắc bị phân tán, hoặc do một public contract thực sự cần nhiều consumer cập nhật.

### 2.1. Viết giả thuyết theo cấu trúc có thể kiểm tra

Một giả thuyết tốt có bốn phần:

1. **Quan sát:** điều gì đang xảy ra trong code hoặc lịch sử thay đổi?
2. **Nguyên nhân nghi ngờ:** trách nhiệm hoặc phụ thuộc nào có thể đang đặt sai?
3. **Dự đoán:** nếu giả thuyết đúng, điều gì sẽ thay đổi sau refactor?
4. **Bằng chứng bác bỏ:** điều gì cho thấy giả thuyết không đúng?

Ví dụ:

> Quan sát: mỗi lần marketing đổi mã giảm giá, CheckoutCalculator phải sửa cùng với lần đổi biểu phí vận chuyển.
>
> Giả thuyết: class đang sở hữu hai policy có lý do thay đổi độc lập.
>
> Dự đoán: sau khi tách DiscountPolicy và ShippingPolicy, thay đổi discount không cần sửa shipping policy hoặc test của nó.
>
> Bằng chứng bác bỏ: hai quy tắc luôn được thay đổi cùng nhau vì cùng một chính sách hợp đồng, và việc tách chỉ tạo thêm lớp chuyển tiếp.

### 2.2. Tránh giả thuyết không thể kiểm chứng

Các câu như “class này xấu”, “code cần clean hơn” hoặc “nên dùng pattern Strategy” không nêu được nguyên nhân và kết quả mong đợi. Hãy viết điều có thể quan sát: “Ba caller tự tính cùng một mức phí; lần đổi ngưỡng gần nhất chỉ cập nhật hai caller và tạo kết quả lệch”.

## 3. Hai nhóm giả thuyết chính: trách nhiệm và phụ thuộc

### 3.1. Giả thuyết về trách nhiệm

Nhóm này hỏi **ai nên sở hữu hành vi và lý do thay đổi nào thuộc về một thành phần**:

- Một method có nhiều bước có thể tách thành các hành vi có tên.
- Một class có nhiều lý do thay đổi có thể cần tách thành các class/policy.
- Một hành vi có thể đang nằm xa dữ liệu/invariant mà nó sử dụng.
- Một quy tắc bị lặp có thể cần một owner duy nhất.
- Một class dữ liệu có thể chỉ nên công bố state, hoặc cần thêm hành vi bảo vệ invariant.

### 3.2. Giả thuyết về phụ thuộc

Nhóm này hỏi **thành phần nào biết hoặc kiểm soát chi tiết của thành phần nào**:

- Application policy phụ thuộc trực tiếp SDK/database.
- Module ngoài đọc entity hoặc bảng nội bộ của module khác.
- Một class phụ thuộc quá nhiều collaborator cụ thể.
- Hai module tham chiếu vòng hoặc cần triển khai cùng lúc.
- Một abstraction quá rộng khiến mọi consumer phải biết nhiều chi tiết không cần thiết.

### 3.3. Một smell có thể liên quan cả hai nhóm

Feature Envy có thể là vấn đề trách nhiệm vì hành vi nằm sai nơi, đồng thời là vấn đề phụ thuộc vì class đọc quá nhiều dữ liệu của owner khác. Khi đó có thể cần Move Method hoặc công bố một domain query, nhưng lựa chọn phụ thuộc vào quyền sở hữu và transaction boundary.

## 4. Thu thập bằng chứng trước khi chọn kỹ thuật

Không chọn refactoring chỉ từ một lần nhìn vào file. Hãy xem:

| Nguồn bằng chứng | Câu hỏi |
| --- | --- |
| Caller và call graph | Ai gọi hành vi? Có bao nhiêu nơi phụ thuộc vào nó? |
| Dữ liệu được đọc/ghi | Hành vi đang thao tác dữ liệu của owner nào? |
| Lịch sử commit/PR | Các phần code có thay đổi cùng nhau hay vì lý do độc lập? |
| Test hiện có | Hành vi nào đang được bảo vệ? Test có phải mock sâu implementation? |
| Dependency graph | Có phụ thuộc vòng, hướng phụ thuộc ngược hoặc coupling vào SDK/schema? |
| Domain language | Ai sở hữu khái niệm và quyết định nghiệp vụ? |
| Runtime/incident | Có lỗi hoặc side effect do ranh giới hiện tại gây ra? |
| Yêu cầu sắp tới | Công việc nào sẽ chạm vào vùng code này? |

### 4.1. Lịch sử thay đổi giúp phân biệt responsibility

Nếu một class thay đổi vì nhiều lý do độc lập, đó là bằng chứng cho Divergent Change. Nếu một thay đổi nghiệp vụ buộc sửa nhiều class chứa cùng quy tắc, đó là bằng chứng cho Shotgun Surgery. Đừng nhầm với một PR cập nhật public API có chủ đích.

### 4.2. Caller cho biết phạm vi phụ thuộc

Một method private chỉ có một caller có thể được Extract Method để đặt tên cho bước xử lý. Một method public có nhiều caller cần xem xét contract và tương thích trước khi Move Method hoặc đổi chữ ký.

### 4.3. Test cho biết hành vi cần giữ

Trước refactor, xác định behavior nào là hợp đồng: kết quả, lỗi, side effect, thứ tự, transaction hoặc event. Test không nên chỉ khóa vị trí class hay tên method nếu đó là chi tiết implementation.

## 5. Bản đồ lựa chọn kỹ thuật

Bảng dưới là gợi ý ban đầu. Mỗi kỹ thuật chỉ phù hợp khi giả thuyết tương ứng được xác nhận.

| Giả thuyết | Bằng chứng thường gặp | Kỹ thuật có thể phù hợp | Kết quả mong đợi |
| --- | --- | --- | --- |
| Một method chứa nhiều bước có thể đặt tên độc lập | Nhiều đoạn xử lý có ý nghĩa riêng, luồng khó đọc | Extract Method | Mỗi bước có tên và phạm vi rõ |
| Hành vi đặt xa dữ liệu/invariant mà nó sử dụng | Một class đọc nhiều field của object khác | Move Method | Hành vi gần owner phù hợp |
| Một class có nhiều lý do thay đổi | Các nhóm policy đổi độc lập | Extract Class | Trách nhiệm có owner riêng |
| Nhiều caller tự sửa cùng collection | Invariant bị bypass, caller biết cấu trúc nội bộ | Encapsulate Collection | Owner kiểm soát thay đổi |
| Nhiều tham số luôn đi cùng nhau | Các giá trị tạo thành một khái niệm | Introduce Parameter Object | Contract gọn và có ngữ nghĩa |
| Nhiều nhánh theo loại/biến thể tăng liên tục | Mỗi nhánh chứa behavior riêng | Replace Conditional with Polymorphism | Behavior gắn với variant |
| Policy phụ thuộc SDK/database cụ thể | Domain logic import adapter/SDK | Introduce Port / Dependency Inversion | Policy phụ thuộc abstraction do nó cần |
| Module ngoài truy cập entity/schema nội bộ | Import ORM, query bảng private | Module Facade / Public DTO / Query Port | Consumer chỉ biết contract công bố |
| Hai class có dependency vòng | Thay đổi một bên kéo bên kia | Extract Interface / Move Responsibility / Event | Dependency có hướng rõ |
| Một abstraction chỉ forward mà không thêm giá trị | Facade/wrapper không có policy hoặc contract riêng | Inline Class / Remove Middle Man | Giảm tầng chuyển tiếp |

## 6. Chọn Extract Method khi vấn đề là cấu trúc bên trong một hành vi

Extract Method phù hợp khi một đoạn code:

- Có thể mô tả bằng một tên nghiệp vụ/kỹ thuật rõ.
- Có đầu vào và đầu ra tương đối xác định.
- Có thể tách mà không thay đổi thứ tự side effect.
- Làm method gốc dễ đọc hơn.

### 6.1. Trước: một method khó theo dõi

~~~ts
function calculateInvoiceTotal(
  lines: readonly { priceCents: number; quantity: number }[],
  discountPercent: number,
  taxBasisPoints: number
): number {
  let subtotal = 0;
  for (const line of lines) {
    subtotal += line.priceCents * line.quantity;
  }

  const discount = Math.floor(subtotal * discountPercent / 100);
  const taxable = subtotal - discount;
  const tax = Math.floor(taxable * taxBasisPoints / 10_000);
  return taxable + tax;
}
~~~

Nếu subtotal, discount và tax là các bước riêng trong cùng một phép tính invoice, có thể đặt tên:

~~~ts
function calculateSubtotal(
  lines: readonly { priceCents: number; quantity: number }[]
): number {
  return lines.reduce(
    (sum, line) => sum + line.priceCents * line.quantity,
    0
  );
}

function calculateDiscount(subtotal: number, percent: number): number {
  return Math.floor(subtotal * percent / 100);
}

function calculateTax(taxable: number, rateBasisPoints: number): number {
  return Math.floor(taxable * rateBasisPoints / 10_000);
}
~~~

### 6.2. Khi không nên dừng ở Extract Method

Nếu mỗi bước có policy owner và lý do thay đổi độc lập, chỉ Extract Method trong cùng class có thể làm method ngắn hơn nhưng giữ nguyên Divergent Change. Khi đó hãy xem xét Extract Class hoặc policy object. Nếu toàn bộ method là một thuật toán cohesive, chia nhỏ quá mức có thể làm luồng khó theo dõi hơn.

## 7. Chọn Move Method khi giả thuyết là hành vi đặt sai owner

Move Method phù hợp khi hành vi chủ yếu sử dụng dữ liệu hoặc invariant của một class khác, và class đó là owner nghiệp vụ đúng.

### 7.1. Trước: RefundService tự đọc sâu Payment

~~~ts
type Payment = {
  capturedCents: number;
  refundedCents: number;
  nonRefundableFeeCents: number;
  status: "authorized" | "captured" | "failed";
};

class RefundService {
  refundableAmount(payment: Payment): number {
    if (payment.status !== "captured") return 0;
    return Math.max(
      0,
      payment.capturedCents -
        payment.refundedCents -
        payment.nonRefundableFeeCents
    );
  }
}
~~~

Nếu Payment aggregate sở hữu số tiền đã capture, số tiền đã hoàn và điều kiện hoàn, hành vi có thể chuyển về đó:

~~~ts
class PaymentAggregate {
  constructor(private readonly state: Payment) {}

  refundableAmount(): number {
    if (this.state.status !== "captured") return 0;
    return Math.max(
      0,
      this.state.capturedCents -
        this.state.refundedCents -
        this.state.nonRefundableFeeCents
    );
  }
}
~~~

### 7.2. Kiểm tra ownership trước khi Move Method

Không phải mọi logic đọc nhiều field của một object đều phải chuyển vào object đó. Nếu RefundService là application service điều phối nhiều payment và gọi provider, việc đọc một read model có thể hợp lý. Nếu Payment và Refund có transaction boundary hoặc owner khác nhau, chuyển method có thể tạo coupling ngược.

Hãy hỏi:

- Ai sở hữu invariant?
- Ai có quyền thay đổi trạng thái?
- Hành vi có cần transaction của aggregate đó không?
- Các caller khác có cần cùng hành vi không?
- Có làm module phụ thuộc vòng không?

## 8. Chọn Extract Class khi một class có nhiều lý do thay đổi

Extract Class phù hợp khi một nhóm dữ liệu và hành vi tạo thành một trách nhiệm có tên, có thể thay đổi độc lập.

### 8.1. Trước: CheckoutCalculator ôm nhiều policy

~~~ts
class CheckoutCalculator {
  calculateDiscount(subtotal: number, code: string | null): number {
    if (code === "WELCOME10") return Math.floor(subtotal * 0.1);
    return 0;
  }

  calculateShipping(subtotal: number, remote: boolean): number {
    if (subtotal >= 500_000) return 0;
    return remote ? 40_000 : 20_000;
  }

  calculateTax(taxable: number, basisPoints: number): number {
    return Math.floor(taxable * basisPoints / 10_000);
  }
}
~~~

Nếu discount, shipping và tax thay đổi theo các policy độc lập, có thể tách:

~~~ts
class DiscountPolicy {
  calculate(subtotal: number, code: string | null): number {
    if (code === "WELCOME10") return Math.floor(subtotal * 0.1);
    return 0;
  }
}

class ShippingPolicy {
  calculate(subtotal: number, remote: boolean): number {
    if (subtotal >= 500_000) return 0;
    return remote ? 40_000 : 20_000;
  }
}

class TaxPolicy {
  calculate(taxable: number, basisPoints: number): number {
    return Math.floor(taxable * basisPoints / 10_000);
  }
}
~~~

### 8.2. Extract Class không phải chia đều số method

Không cần tách một class thành nhiều class chỉ để mỗi class có dưới năm method. Một policy có thể là pure function thay vì class; một aggregate có thể chứa nhiều method cùng bảo vệ một invariant. Chỉ tách khi có cohesion và lý do thay đổi riêng.

### 8.3. Kiểm tra chi phí abstraction

Sau khi tách, nếu CheckoutCalculator chỉ còn forward từng lời gọi qua ba wrapper rỗng, có thể thay bằng một application service điều phối trực tiếp. Đừng giữ facade chỉ vì refactor vừa tạo ra nó; abstraction phải có contract hoặc vai trò thật.

## 9. Chọn Encapsulate Collection khi caller sửa dữ liệu nội bộ

Giả thuyết: nhiều caller lấy collection nội bộ rồi tự thêm/xóa phần tử, khiến owner không bảo vệ được invariant.

### 9.1. Trước: collection bị lộ

~~~ts
class ShoppingCart {
  readonly lines: { sku: string; quantity: number }[] = [];
}

const cart = new ShoppingCart();
cart.lines.push({ sku: "SKU-1", quantity: -3 });
~~~

Caller có thể thêm số lượng âm, sửa SKU hoặc bỏ qua kiểm tra trùng dòng. Encapsulate Collection bằng API có ý nghĩa:

~~~ts
class ShoppingCart {
  private readonly lines: { sku: string; quantity: number }[] = [];

  add(sku: string, quantity: number): void {
    if (!sku.trim()) throw new Error("SKU_REQUIRED");
    if (!Number.isInteger(quantity) || quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }

    const existing = this.lines.find(line => line.sku === sku);
    if (existing) existing.quantity += quantity;
    else this.lines.push({ sku, quantity });
  }

  snapshot(): readonly Readonly<{ sku: string; quantity: number }>[] {
    return this.lines.map(line => ({ ...line }));
  }
}
~~~

### 9.2. Không che collection nếu nó chỉ là DTO

Một response DTO bất biến dùng để truyền dữ liệu không nhất thiết cần method add/remove. Encapsulation có ý nghĩa khi collection chứa invariant hoặc state mà owner cần kiểm soát.

## 10. Chọn Introduce Parameter Object khi tham số tạo thành một khái niệm

Nếu nhiều hàm nhận cùng một nhóm giá trị luôn đi cùng nhau, chúng có thể biểu diễn một khái niệm có tên.

### 10.1. Trước: nhiều tham số rời

~~~ts
function quoteShipping(
  subtotalCents: number,
  destinationZone: string,
  weightGrams: number,
  customerTier: string
): number {
  // ...
  return 0;
}
~~~

### 10.2. Sau: input có ngữ nghĩa

~~~ts
type ShippingQuoteInput = Readonly<{
  subtotalCents: number;
  destinationZone: "local" | "remote";
  weightGrams: number;
  customerTier: "regular" | "premium";
}>;

function quoteShipping(input: ShippingQuoteInput): number {
  // ...
  return 0;
}
~~~

Parameter object giúp nhóm field và validation. Nhưng không gom các tham số chỉ vì chúng cùng kiểu hoặc tình cờ xuất hiện trong một method. Một object chứa 25 field optional có thể làm contract mơ hồ hơn.

## 11. Chọn Replace Conditional with Polymorphism khi biến thể sở hữu behavior khác nhau

Một switch theo loại payment có thể tăng liên tục và mỗi nhánh chứa cách authorize/void riêng. Nếu mỗi loại là một biến thể có contract ổn định, polymorphism có thể làm behavior nằm cạnh variant.

### 11.1. Trước: conditional tăng dần

~~~ts
type PaymentMethod = "card" | "bank_transfer";

function authorizationInstructions(method: PaymentMethod): string {
  switch (method) {
    case "card":
      return "authorize-card";
    case "bank_transfer":
      return "verify-bank-transfer";
  }
}
~~~

### 11.2. Sau: interface theo capability

~~~ts
interface PaymentMethodHandler {
  authorizationInstructions(): string;
}

class CardPaymentHandler implements PaymentMethodHandler {
  authorizationInstructions(): string {
    return "authorize-card";
  }
}

class BankTransferHandler implements PaymentMethodHandler {
  authorizationInstructions(): string {
    return "verify-bank-transfer";
  }
}
~~~

### 11.3. Khi conditional vẫn là lựa chọn tốt

Một switch nhỏ, ổn định và dễ đọc có thể tốt hơn một hierarchy. Nếu chỉ có hai giá trị và không có behavior riêng, polymorphism có thể tạo nhiều class không cần thiết. Chọn theo tốc độ thay đổi, số biến thể, ownership và khả năng mở rộng thực tế.

## 12. Chọn Dependency Inversion khi policy phụ thuộc chi tiết triển khai

Giả thuyết: domain/application policy phụ thuộc trực tiếp SDK, ORM hoặc HTTP client cụ thể, khiến thay adapter hoặc test behavior khó khăn.

### 12.1. Trước: use case import SDK

~~~ts
import { StripeClient } from "payment-sdk";

class CapturePaymentUseCase {
  constructor(private readonly stripe: StripeClient) {}

  async execute(paymentId: string, amountCents: number): Promise<void> {
    await this.stripe.capture(paymentId, amountCents);
  }
}
~~~

Use case biết một SDK cụ thể. Định nghĩa port theo nhu cầu của policy:

~~~ts
interface PaymentCapturePort {
  capture(
    paymentId: string,
    amountCents: number,
    idempotencyKey: string
  ): Promise<void>;
}

class CapturePaymentUseCase {
  constructor(private readonly payments: PaymentCapturePort) {}

  async execute(
    paymentId: string,
    amountCents: number,
    idempotencyKey: string
  ): Promise<void> {
    await this.payments.capture(paymentId, amountCents, idempotencyKey);
  }
}
~~~

Adapter cụ thể implement port bằng SDK. Unit/component test có thể dùng fake; integration test kiểm tra adapter với provider sandbox hoặc contract test.

### 12.2. Interface phải thuộc về nhu cầu của caller

Đừng tạo một interface khổng lồ phản chiếu toàn bộ SDK. Port nên mô tả capability mà use case cần. Nếu port có 40 method nhưng use case chỉ dùng một, abstraction chưa đúng ranh giới.

### 12.3. Không cần interface cho mọi class

Một function thuần hoặc value object không cần interface chỉ để mock. Abstraction hữu ích khi có boundary, biến thể, side effect hoặc lý do thay thế implementation.

## 13. Chọn Module Facade hoặc Public DTO khi module khác biết quá nhiều chi tiết nội bộ

Nếu Billing import ORM entity của Orders, query bảng private hoặc sửa trạng thái trực tiếp, giả thuyết là ranh giới module bị rò rỉ. Có thể công bố query/command có ngữ nghĩa rõ:

~~~ts
type OrderPaymentSummary = Readonly<{
  orderId: string;
  paymentEligibility: "ready" | "not_ready" | "settled";
  amountDueCents: number;
  currency: "VND" | "USD";
}>;

interface OrderQueries {
  paymentSummary(orderId: string): Promise<OrderPaymentSummary | null>;
}

interface OrderCommands {
  recordShipment(orderId: string, trackingNumber: string): Promise<void>;
}
~~~

Consumer dùng public contract thay vì biết tên cột, enum nội bộ hoặc ORM relationship. Owner vẫn kiểm tra invariant khi thực hiện command.

### 13.1. Facade không được chỉ đổi tên implementation

Nếu OrderFacade.getOrder() trả nguyên ORM entity với mọi field private, ranh giới chưa được cải thiện. Contract cần giới hạn dữ liệu và mô tả semantics, quyền, lỗi, version và freshness.

### 13.2. Không ép mọi tương tác thành HTTP

Trong modular monolith, interface trong process hoặc public module API có thể đủ. Thêm network boundary chỉ khi có nhu cầu triển khai/vận hành độc lập hoặc contract phân tán.

## 14. Chọn Extract Interface khi cần đảo chiều phụ thuộc hoặc tách contract

Extract Interface phù hợp khi:

- Một consumer cần một tập capability nhỏ hơn implementation hiện tại.
- Có nhiều implementation hợp lệ.
- Consumer cần kiểm thử hoặc triển khai độc lập với chi tiết cụ thể.
- Interface có owner và semantics rõ.

Không nên tạo interface chỉ để mọi class đều có chữ I hoặc để tăng số file. Nếu chỉ có một implementation ổn định, không có boundary quan trọng và việc thay thế không phải nhu cầu, concrete dependency có thể đơn giản hơn.

### 14.1. Interface Segregation

Nếu một interface có nhiều method mà consumer chỉ cần một phần, tách capability theo nhu cầu. Ví dụ PaymentReadPort và PaymentCapturePort có thể hợp lý nếu quyền và vòng đời khác nhau. Đừng chia interface thành từng method đơn lẻ nếu chúng không có consumer hoặc contract riêng.

## 15. Chọn Inline Class hoặc Remove Middle Man khi abstraction không có trách nhiệm

Refactoring không phải lúc nào cũng thêm abstraction. Một wrapper chỉ forward:

~~~ts
class ShippingFeeProvider {
  constructor(private readonly policy: ShippingPolicy) {}

  calculate(input: ShippingQuoteInput): number {
    return this.policy.calculate(input);
  }
}
~~~

Nếu ShippingFeeProvider không thêm validation, caching, authorization, mapping hay contract khác, nó có thể chỉ là Middle Man. Inline caller trực tiếp vào ShippingPolicy có thể giảm tầng không cần thiết.

Trước khi xóa, kiểm tra:

- Wrapper có phải public API được consumer dùng?
- Nó có chứa telemetry, authorization hoặc transaction boundary?
- Nó có thể trở thành adapter thực sự trong roadmap gần?
- Xóa nó có làm consumer phụ thuộc vào implementation không mong muốn?

## 16. Kết hợp kỹ thuật theo từng bước, không làm một lần

Một vấn đề có thể cần nhiều kỹ thuật nhưng nên thực hiện theo trình tự nhỏ:

1. Characterization test bảo vệ behavior hiện tại.
2. Extract Method để đặt tên các bước.
3. Xác định nhóm policy có lý do thay đổi riêng.
4. Extract Class hoặc Move Method để chuyển ownership.
5. Introduce Port nếu policy vẫn phụ thuộc adapter cụ thể.
6. Chuyển caller và xóa đường phụ thuộc cũ.
7. Đo lại phạm vi thay đổi và chi phí test.

Không phải bài toán nào cũng cần cả bảy bước. Nếu Extract Method giải quyết đủ vấn đề, hãy dừng ở đó.

## 17. Ví dụ quyết định từ giả thuyết đến kỹ thuật

| Quan sát | Giả thuyết | Bằng chứng cần tìm | Kỹ thuật có thể chọn |
| --- | --- | --- | --- |
| Method có nhiều đoạn validation, tính giá và ghi dữ liệu | Một method đang gộp nhiều bước | Caller, side effect, test cho từng bước | Extract Method, sau đó cân nhắc Extract Class |
| Class bị sửa bởi marketing và logistics độc lập | Nhiều policy có owner khác nhau | Lịch sử PR, owner, thay đổi độc lập | Extract Class/Policy |
| Service đọc nhiều field Payment để tính refund | Behavior thuộc Payment owner | Invariant, transaction, caller | Move Method hoặc query contract |
| Nhiều caller tự sửa cart.lines | Collection invariant không được bảo vệ | Caller ghi, bug quantity âm | Encapsulate Collection |
| Nhiều hàm nhận cùng nhóm tham số | Nhóm dữ liệu có khái niệm chung | Field luôn đi cùng, validation chung | Introduce Parameter Object |
| Policy import SDK cụ thể | Policy phụ thuộc chi tiết hạ tầng | Dependency graph, test khó thay adapter | Dependency Inversion/Port |
| Module import ORM entity khác | Boundary bị rò rỉ | Import, query private schema, migration history | Public DTO/Facade/Query Port |
| Wrapper chỉ chuyển tiếp | Abstraction không có trách nhiệm | Không thêm policy/contract/side effect | Inline Class/Remove Middle Man |

## 18. Kiểm chứng giả thuyết bằng test trước và sau

### 18.1. Characterization test

Trước refactor, ghi lại kết quả hiện tại với input đại diện. Test này bảo vệ behavior đang tồn tại để refactor không vô tình đổi logic. Nếu phát hiện behavior hiện tại là bug, tách việc sửa bug khỏi việc thay cấu trúc khi có thể.

### 18.2. Test theo policy

Sau khi tách DiscountPolicy, test trực tiếp:

- Mã giảm giá hợp lệ.
- Mã không tồn tại.
- Mã hết hạn.
- Khách không đủ điều kiện.
- Giới hạn giảm tối đa.
- Số tiền biên và làm tròn.

Test policy không cần database hoặc HTTP. Nếu policy phụ thuộc clock, truyền clock hoặc instant để test ổn định.

### 18.3. Test orchestration

Application service cần test:

- Gọi đúng port theo thứ tự contract.
- Không gọi payment khi inventory reserve thất bại.
- Compensation được gọi nếu bước sau thất bại.
- Idempotency key ổn định qua retry.
- Không phát event trước commit.

### 18.4. Contract và integration test

Nếu thay public interface, cần contract test với consumer. Nếu chuyển repository hoặc transaction boundary, cần integration test với adapter thật. Một fake không chứng minh database transaction hoặc provider semantics.

### 18.5. Test không nên khóa vị trí code

Không nên assert rằng method phải nằm trong PaymentAggregate hoặc class phải có tên DiscountPolicy nếu đó không phải contract. Test behavior, invariant, side effect và hướng dependency bằng architecture test khi cần.

## 19. Dùng dependency graph và lịch sử thay đổi để đánh giá kết quả

Sau refactor, kiểm tra xem dự đoán ban đầu có đúng:

- Một policy change có còn buộc sửa module không liên quan?
- Caller có còn import entity hoặc SDK nội bộ?
- Dependency có hướng từ policy tới port và từ adapter tới port không?
- Có tạo dependency vòng mới không?
- Số bản sao quy tắc có giảm mà semantics vẫn đúng?
- Test có bớt mock sâu nhưng vẫn kiểm tra side effect?
- Class mới có cohesion hay chỉ chuyển method sang nơi khác?

### 19.1. Các chỉ số hữu ích

| Chỉ số | Giúp kiểm tra giả thuyết nào? | Cẩn trọng |
| --- | --- | --- |
| Số lý do/nhóm yêu cầu làm class thay đổi | Divergent Change | Cần phân loại lý do nghiệp vụ |
| Số module sửa cho một policy change | Shotgun Surgery | Loại trừ public contract update hợp lý |
| Fan-in/fan-out và dependency cycle | Coupling | Nhiều consumer không tự động là xấu |
| Số caller đọc field nội bộ | Feature Envy/Inappropriate Intimacy | Xem ngữ nghĩa, không chỉ đếm field |
| Số bản sao cùng rule | Duplicate Code | Xác minh cùng semantics và version |
| Thời gian test feedback | Testability | Phân biệt unit và integration suite |
| Số mock sâu trong test | Boundary/test coupling | Mock ít không tự động đồng nghĩa test tốt |
| Tần suất regression ở vùng vừa sửa | Risk | Cần điều tra nguyên nhân |

Không có ngưỡng số học chung cho một class tốt hoặc dependency tốt. Chỉ số giúp quan sát xu hướng và kiểm tra dự đoán, không thay thế việc đọc code và hiểu domain.

## 20. Khi nào giả thuyết sai hoặc cần đổi kỹ thuật?

### 20.1. Extract Class nhưng hai class luôn thay đổi cùng nhau

Nếu class mới và class cũ luôn được sửa trong cùng một commit vì cùng một quy tắc, có thể boundary không có lý do tồn tại. Hãy xem xét inline hoặc thiết kế lại nhóm trách nhiệm.

### 20.2. Move Method tạo dependency vòng

Nếu chuyển method sang Payment khiến Payment phải gọi ngược RefundService để hoàn tất quy trình, ownership có thể chưa được hiểu đúng. Có thể giữ orchestration ở application service và đưa policy thuần vào domain object/port phù hợp.

### 20.3. Dependency Inversion tạo interface quá rộng

Nếu port phản chiếu toàn bộ SDK, consumer vẫn bị coupling. Thu hẹp port theo capability thực sự cần hoặc giữ concrete dependency nếu abstraction không đem lại lợi ích.

### 20.4. Replace Conditional with Polymorphism tạo quá nhiều class

Nếu các nhánh ít thay đổi, không có behavior riêng và chỉ trả một hằng số, switch có thể đơn giản hơn. Không tạo hierarchy để theo đuổi một pattern.

### 20.5. Introduce Parameter Object chỉ gom các biến

Nếu object mới không có semantics, validation hay cohesion, nó chỉ chuyển một danh sách tham số thành một danh sách field. Đặt tên theo khái niệm domain và kiểm tra các field thực sự đi cùng nhau.

### 20.6. Extract Method nhưng method gốc vẫn có nhiều lý do thay đổi

Đặt tên đoạn code cải thiện khả năng đọc nhưng không nhất thiết thay đổi ownership. Nếu giả thuyết là nhiều policy độc lập, cần tiếp tục xem xét Extract Class hoặc module boundary.

## 21. Những nguyên tắc tránh refactoring máy móc

1. **Không chọn kỹ thuật trước khi viết giả thuyết.** Pattern không thay thế chẩn đoán.
2. **Không di chuyển behavior chỉ vì nó đọc nhiều field.** Xác định owner của invariant và transaction.
3. **Không gom code chỉ vì giống cú pháp.** So sánh semantics, version, thời điểm và policy owner.
4. **Không tạo interface cho mọi class.** Chỉ trừu tượng hóa boundary hoặc capability có giá trị.
5. **Không tách class theo số method hoặc số dòng.** Cohesion và lý do thay đổi quan trọng hơn kích thước.
6. **Không tạo facade rỗng.** Một lớp trung gian phải có contract hoặc trách nhiệm.
7. **Không thay đổi behavior ngoài ý muốn.** Dùng characterization test và tách refactor khỏi behavior change khi có thể.
8. **Không refactor toàn hệ thống trong một PR.** Chia nhỏ theo boundary và có thể rollback.
9. **Không giữ abstraction sai chỉ vì đã đầu tư.** Bằng chứng mới có thể yêu cầu đảo ngược refactor.
10. **Dừng khi giả thuyết được giải quyết.** Không cần tiếp tục thêm pattern nếu kết quả đã đạt mục tiêu.

## 22. Bài tập tình huống và gợi ý lời giải

### Bài 1. Long Method có một thuật toán thống nhất

Một method 90 dòng tính lịch trả góp, gồm nhiều bước làm tròn phụ thuộc chặt chẽ vào nhau. Nó chỉ thay đổi khi chính sách tính trả góp thay đổi và đã có test biên tốt.

**Gợi ý:** Không tự động Extract Class. Có thể Extract Method để đặt tên các bước nếu giúp đọc rõ hơn, nhưng giữ thuật toán cùng owner nếu các bước thay đổi cùng nhau và dùng chung invariant.

### Bài 2. Một class bị sửa vì hai policy độc lập

PricingService thay đổi khi marketing cập nhật coupon và khi logistics đổi biểu phí.

**Gợi ý:** Thu thập lịch sử thay đổi và owner. Nếu hai policy độc lập, Extract Class/Policy để tách trách nhiệm. Kiểm tra rằng thay đổi coupon không cần sửa shipping policy.

### Bài 3. Feature Envy trong RefundService

RefundService đọc nhiều field của Payment để tính số tiền có thể hoàn. Payment aggregate sở hữu invariant capture/refund.

**Gợi ý:** Move Method hoặc công bố method/query từ Payment nếu transaction và ownership phù hợp. Giữ orchestration/provider call ở application service nếu đó là trách nhiệm riêng.

### Bài 4. Duplicate Code nhưng semantics khác nhau

Hai module đều có công thức amount trừ fee, nhưng một nơi dùng fee hiện tại, nơi kia dùng snapshot phí tại thời điểm phát hành hóa đơn.

**Gợi ý:** Không gom ngay. Tên field và phép toán giống nhau nhưng semantics thời gian khác nhau. Có thể chia sẻ một primitive thuần nếu thật sự giống, nhưng giữ hai policy và contract riêng.

### Bài 5. Controller cập nhật collection nội bộ

Nhiều controller gọi cart.lines.push() và có bug số lượng âm.

**Gợi ý:** Encapsulate Collection, đưa add/remove vào ShoppingCart và bảo vệ invariant. Thêm test cho quantity, duplicate SKU và giới hạn.

### Bài 6. Use case phụ thuộc SDK cụ thể

CapturePaymentUseCase import SDK của nhà cung cấp và test phải mock object SDK lớn.

**Gợi ý:** Định nghĩa port nhỏ theo capability capture, adapter implement bằng SDK. Test use case với fake và adapter bằng contract/integration test.

### Bài 7. Một switch có hai nhánh ổn định

PaymentMethod chỉ có card và bank transfer, hai nhánh trả một chuỗi chỉ dẫn và không có kế hoạch thêm loại mới.

**Gợi ý:** Switch có thể đủ. Replace Conditional with Polymorphism chưa chắc đáng chi phí tạo hierarchy.

### Bài 8. Wrapper chỉ forward

ShippingService chỉ gọi ShippingPolicy.calculate() và không thêm validation, telemetry hay contract.

**Gợi ý:** Xem xét Inline Class/Remove Middle Man. Trước khi xóa, kiểm tra public API và consumer.

### Bài 9. Move Method gây vòng phụ thuộc

Chuyển confirmRefund() vào Payment khiến Payment phải gọi ngược RefundApplicationService để ghi audit và gọi provider.

**Gợi ý:** Có thể domain behavior và orchestration đang bị trộn. Giữ workflow ở application service; chuyển invariant thuần vào Payment và dùng port/event cho side effect cần boundary.

### Bài 10. Test xanh nhưng không chứng minh giả thuyết

Sau khi Extract Class, unit test của class mới pass, nhưng lịch sử thay đổi vẫn cho thấy class mới và class cũ luôn được sửa cùng nhau.

**Gợi ý:** Test behavior không đủ chứng minh boundary có giá trị. Xem lại cohesion và change history; có thể class mới không phải trách nhiệm độc lập và nên inline hoặc đổi boundary.

## 23. Checklist chọn kỹ thuật

Trước khi refactor, hãy ghi:

1. **Giả thuyết:** vấn đề nằm ở trách nhiệm, quyền sở hữu hay hướng phụ thuộc?
2. **Quan sát:** code, caller, dữ liệu và lịch sử thay đổi cho thấy điều gì?
3. **Dự đoán:** sau refactor, loại thay đổi nào sẽ không còn lan sang thành phần nào?
4. **Bằng chứng bác bỏ:** điều gì khiến ta giữ cấu trúc hiện tại?
5. **Kỹ thuật nhỏ nhất:** Extract Method, Move Method, Extract Class, Encapsulate Collection, Parameter Object hay đổi dependency?
6. **Behavior cần giữ:** kết quả, lỗi, side effect, thứ tự và transaction nào là contract?
7. **Phạm vi consumer:** ai đang dùng API hoặc representation sẽ thay đổi?
8. **Test:** unit, component, integration, contract hoặc architecture test nào xác minh?
9. **Chi phí abstraction:** có tạo wrapper, interface hoặc class không thêm giá trị không?
10. **Tiêu chí dừng:** bằng chứng nào cho thấy giả thuyết đã được giải quyết?

## 24. Tổng kết

Chọn kỹ thuật refactoring đúng bắt đầu từ **giả thuyết về trách nhiệm hoặc phụ thuộc**, không bắt đầu từ tên smell. Nếu một method chỉ khó đọc, Extract Method có thể đủ. Nếu behavior đặt sai owner, Move Method có thể phù hợp. Nếu một class có nhiều lý do thay đổi, hãy xem xét Extract Class. Nếu caller sửa state nội bộ, Encapsulate Collection có thể bảo vệ invariant. Nếu policy phụ thuộc SDK hoặc schema cụ thể, một port nhỏ và Dependency Inversion có thể làm rõ boundary.

Mỗi lựa chọn cần được kiểm tra bằng caller, dữ liệu, lịch sử thay đổi, test và dependency graph. Kỹ thuật đúng phải tạo ra kết quả có thể dự đoán: thay đổi ít lan hơn, owner rõ hơn, test tập trung hơn hoặc dependency có hướng tốt hơn. Nếu refactor chỉ thêm lớp, interface và wrapper nhưng không cải thiện những điều đó, hãy đổi giả thuyết hoặc dừng.

Một quy trình tái cấu trúc tốt luôn có **lý do, bằng chứng, thay đổi nhỏ, kiểm chứng và tiêu chí dừng**. Nhờ vậy, refactoring cải thiện khả năng bảo trì mà không biến thành việc áp dụng pattern theo thói quen.
