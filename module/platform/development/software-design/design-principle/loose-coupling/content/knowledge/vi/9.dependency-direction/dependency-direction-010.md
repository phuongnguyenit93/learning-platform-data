# Đánh giá hướng phụ thuộc khi thêm lớp trừu tượng

## Mục tiêu bài học

Thêm interface, port hoặc abstract class không tự động làm một thiết kế liên kết lỏng hơn. Nếu module nghiệp vụ vẫn phải import package hạ tầng, hợp đồng vẫn chứa kiểu của nhà cung cấp hoặc abstraction chỉ chuyển tiếp nguyên vẹn API của implementation, phụ thuộc cũ vẫn còn. Lớp trừu tượng chỉ có ích khi nó tạo ra một ranh giới phù hợp và hướng phụ thuộc mã nguồn về phía ổn định hơn.

Trong module Loose Coupling, người học cần biết cách đánh giá phụ thuộc trước và sau khi thêm abstraction, xác định nơi sở hữu hợp đồng và kiểm tra chi phí của lớp mới. Sau bài học, bạn có thể:

- Xác định vấn đề cụ thể mà abstraction cần giải quyết.
- Đọc chiều phụ thuộc mã nguồn và nhận diện module cấp cao đang phụ thuộc vào chi tiết cấp thấp.
- Chọn vị trí hợp lý cho interface/port dựa trên nhu cầu của bên sử dụng và quyền sở hữu hợp đồng.
- Đánh giá độ nhỏ, ổn định và mức độ rò rỉ chi tiết của hợp đồng.
- So sánh lợi ích thay thế, kiểm thử và cô lập thay đổi với chi phí duy trì abstraction.
- Kiểm chứng hướng phụ thuộc bằng đồ thị, architecture test và một kịch bản thay đổi thực tế.

## 1. Abstraction giải quyết vấn đề gì?

Abstraction (lớp trừu tượng) mô tả hành vi hoặc hợp đồng cần thiết mà không buộc bên sử dụng biết cách hành vi đó được thực hiện. Interface, abstract class, port, function type hoặc một giao thức dữ liệu đều có thể đóng vai trò abstraction.

Ví dụ, use case thanh toán cần khả năng yêu cầu xử lý một khoản thanh toán. Nó không nhất thiết cần biết nhà cung cấp là Stripe, Adyen hay hệ thống nội bộ. Hợp đồng có thể mô tả nhu cầu nghiệp vụ:

```typescript
import type { PaymentRequest, PaymentResult } from "../payment-types";

export interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}
```

`PaymentGateway` cho biết bên sử dụng có thể yêu cầu điều gì và nhận kết quả nào. Nó không mô tả cách tạo SDK client, ký request HTTP hoặc diễn giải mã phản hồi riêng của nhà cung cấp.

**Mục tiêu không phải tăng số interface.** Mục tiêu là giảm lượng chi tiết mà một module cần biết, giới hạn nơi phải sửa khi có thay đổi và giữ hợp đồng cộng tác rõ ràng.

### 1.1. Ba loại thay đổi abstraction có thể cô lập

Một abstraction có giá trị khi nó giúp cô lập một hoặc nhiều loại thay đổi:

- **Thay đổi triển khai:** đổi MySQL sang PostgreSQL, đổi SDK email hoặc thay thư viện tạo PDF.
- **Thay đổi chính sách:** đổi quy tắc thanh toán, tính phí hoặc chọn nhà cung cấp theo khu vực.
- **Thay đổi môi trường:** dùng fake/in-memory trong unit test, adapter sandbox trong staging và adapter thật trong production.

Nếu thay đổi ở một chi tiết vẫn buộc nhiều module không liên quan phải sửa, abstraction có thể chưa đặt đúng ranh giới.

## 2. Bắt đầu bằng vấn đề và kịch bản thay đổi

Trước khi tạo interface, hãy nêu rõ điều gì đang gây khó khăn. Ví dụ:

> `CheckoutService` đang tạo trực tiếp `StripePaymentClient`. Khi thay nhà cung cấp hoặc kiểm thử luồng checkout, module nghiệp vụ phải biết cấu hình và kiểu dữ liệu riêng của Stripe.

Sau đó chọn một kịch bản để đánh giá kết quả mong muốn:

- Thay Stripe bằng một cổng thanh toán khác.
- Kiểm thử `CheckoutService` mà không gọi mạng.
- Thay cách cấu hình hoặc xác thực của SDK mà không sửa quy tắc checkout.

Kịch bản cần cụ thể để có thể kiểm chứng. Câu “muốn code sạch hơn” chưa đủ để quyết định có nên thêm abstraction.

### 2.1. Đánh giá mức độ biến động

Hãy xem thành phần được phụ thuộc có khả năng thay đổi đến đâu:

| Câu hỏi | Dấu hiệu abstraction có thể hữu ích |
|---|---|
| Công nghệ có dễ thay đổi không? | Nhà cung cấp, framework hoặc thư viện có nhiều lựa chọn hoặc lịch sử thay đổi. |
| Có nhiều consumer không? | Một thay đổi ở implementation đang tác động nhiều module. |
| Consumer có cần biết nhiều chi tiết không? | Bên gọi phải biết cấu hình, lỗi, object model hoặc vòng đời của implementation. |
| Có cần kiểm thử độc lập không? | Unit test phải khởi tạo database, mạng hoặc SDK thật chỉ để kiểm tra quy tắc nghiệp vụ. |
| Hợp đồng có thể ổn định độc lập không? | Nhu cầu nghiệp vụ của consumer ổn định hơn cách provider thực hiện. |

Không nên kết luận chỉ từ số lượng consumer. Một thư viện dùng chung có thể rất ổn định và rẻ để thay đổi; một adapter chỉ có một consumer vẫn đáng tách nếu nó là ranh giới hạ tầng quan trọng hoặc cần được thay thế trong kiểm thử.

## 3. Đọc hướng phụ thuộc trước khi thêm abstraction

Trong bài này, dùng quy ước cho đồ thị phụ thuộc mã nguồn:

> **A → B nghĩa là mã nguồn của A cần tham chiếu đến định nghĩa hoặc hợp đồng do B cung cấp.**

Giả sử service tạo và gọi một SDK cụ thể:

```typescript
import { StripeClient } from "stripe-sdk";

export class CheckoutService {
  private readonly stripe = new StripeClient(process.env.STRIPE_KEY!);

  async checkout(command: CheckoutCommand): Promise<void> {
    await this.stripe.paymentIntents.create({
      amount: command.amount,
      currency: command.currency,
    });
  }
}
```

Đồ thị hiện tại:

```mermaid
flowchart LR
    C[CheckoutService] -->|imports / creates| S[Stripe SDK]
```

`CheckoutService` vừa chứa chính sách use case vừa biết cách tạo client và định dạng request của Stripe. Nếu SDK đổi hoặc cần một adapter khác, mã nghiệp vụ có thể phải sửa.

Trước khi thêm abstraction, hãy ghi lại:

- module nào đang import implementation;
- module nào tạo đối tượng và quản lý vòng đời;
- consumer cần hành vi nào;
- kiểu dữ liệu nào đang đi qua ranh giới;
- những test nào đang phụ thuộc vào hạ tầng.

Đây là đường cơ sở để so sánh sau refactor. Nếu không biết cạnh phụ thuộc hiện tại, khó xác nhận abstraction có cải thiện thiết kế hay chỉ thêm một lớp chuyển tiếp.

## 4. Chọn nơi sở hữu abstraction

Vị trí của abstraction ảnh hưởng trực tiếp đến hướng phụ thuộc. Một nguyên tắc thường hữu ích là đặt port ở phía module có nhu cầu sử dụng hành vi, để hợp đồng diễn đạt nhu cầu của consumer. Tuy nhiên, không phải mọi hợp đồng đều phải nằm trong module consumer; API công khai hoặc schema được quản trị độc lập có thể thuộc một contract package trung lập. Điều quan trọng là tránh để chính sách cấp cao phải phụ thuộc vào chi tiết cấp thấp.

### 4.1. Port thuộc phía ứng dụng sử dụng

Với một use case nội bộ, `CheckoutService` có thể định nghĩa port trong application layer:

```text
application/
  checkout-service.ts
  ports/
    payment-gateway.ts
infrastructure/
  stripe/
    stripe-payment-adapter.ts
```

Hợp đồng được viết theo nhu cầu của checkout. Adapter Stripe phụ thuộc vào port để triển khai.

```typescript
// application/ports/payment-gateway.ts
import type { PaymentRequest, PaymentResult } from "../payment-types";

export interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}

// application/checkout-service.ts
import type { PaymentGateway } from "./ports/payment-gateway";
import type { CheckoutCommand, PaymentResult } from "./payment-types";

export class CheckoutService {
  constructor(private readonly payments: PaymentGateway) {}

  async checkout(command: CheckoutCommand): Promise<PaymentResult> {
    return this.payments.authorize({
      orderId: command.orderId,
      amount: command.amount,
      currency: command.currency,
    });
  }
}

// infrastructure/stripe/stripe-payment-adapter.ts
import { StripeClient } from "stripe-sdk";
import type { PaymentGateway } from "../../application/ports/payment-gateway";
import type { PaymentRequest, PaymentResult } from "../../application/payment-types";

export class StripePaymentAdapter implements PaymentGateway {
  constructor(private readonly client: StripeClient) {}

  async authorize(request: PaymentRequest): Promise<PaymentResult> {
    const response = await this.client.paymentIntents.create({
      amount: request.amount,
      currency: request.currency,
      metadata: { orderId: request.orderId },
    });

    return {
      reference: response.id,
      status: mapStripeStatus(response.status),
    };
  }
}
```

Đồ thị phụ thuộc sau khi đảo chiều:

```mermaid
flowchart TB
    C[CheckoutService] --> P[PaymentGateway port]
    S[StripePaymentAdapter] --> P
    R[Composition Root] --> C
    R --> S
```

`CheckoutService` phụ thuộc vào `PaymentGateway`; adapter Stripe cũng phụ thuộc vào port đó để triển khai. Composition root biết cả service và adapter cụ thể để lắp ghép. Không có cạnh mã nguồn từ `CheckoutService` đến `StripePaymentAdapter`.

### 4.2. Khi nào hợp đồng nên nằm trong package riêng?

Một contract package riêng có thể phù hợp khi:

- nhiều service độc lập cùng tiêu thụ một API hoặc event schema;
- hợp đồng được quản trị và version như một sản phẩm riêng;
- producer và consumer triển khai, phát hành theo lịch khác nhau;
- cần sinh client hoặc schema cho nhiều ngôn ngữ.

Package chung nên chứa kiểu trao đổi và ngữ nghĩa được công bố, không nên trở thành nơi gom mọi entity nội bộ hoặc tiện ích dùng chung. Nếu contract package import ORM model hoặc SDK của producer, nó có thể truyền sự phụ thuộc cấp thấp sang tất cả consumer.

### 4.3. Dấu hiệu abstraction đặt sai phía

Ví dụ interface nằm trong package hạ tầng:

```text
infrastructure/
  repositories/
    IOrderRepository.ts
    MySqlOrderRepository.ts
application/
  checkout-service.ts
```

Nếu `CheckoutService` import `IOrderRepository` từ `infrastructure`, source dependency vẫn là:

```mermaid
flowchart LR
    A[CheckoutService] --> I[IOrderRepository in infrastructure]
    M[MySqlOrderRepository] --> I
```

Đã có interface, nhưng module nghiệp vụ vẫn biết package hạ tầng. Việc đổi cấu trúc package hoặc công nghệ hạ tầng có thể lan đến application. Hãy chuyển hợp đồng về phía application hoặc một contract package trung lập phù hợp với quyền sở hữu thực tế.

## 5. Đánh giá chất lượng hợp đồng

Một abstraction tốt phải mô tả hành vi cần thiết bằng ngôn ngữ phù hợp với bên sử dụng. Chỉ đổi tên class cụ thể thành interface là chưa đủ.

### 5.1. Hợp đồng nhỏ và theo vai trò

Nếu consumer chỉ cần authorize payment, đừng buộc nó phụ thuộc vào toàn bộ API quản lý refund, dispute, customer, subscription và webhook của một SDK.

```typescript
export interface PaymentAuthorizer {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}
```

Nếu một use case khác cần hoàn tiền, có thể định nghĩa một port theo vai trò:

```typescript
export interface PaymentRefunder {
  refund(request: RefundRequest): Promise<RefundResult>;
}
```

Một implementation có thể triển khai cả hai interface nếu phù hợp. Cách chia theo nhu cầu giúp consumer không bị kéo theo phương thức hoặc thay đổi không liên quan, phù hợp với Interface Segregation Principle.

### 5.2. Hợp đồng không rò rỉ chi tiết triển khai

Hợp đồng nên tránh:

- kiểu request/response riêng của SDK nhà cung cấp;
- ORM entity hoặc database transaction object;
- exception class riêng của framework;
- cấu hình kết nối, credential hoặc client nội bộ;
- tên field phản ánh schema lưu trữ thay vì ý nghĩa nghiệp vụ.

Ví dụ hợp đồng rò rỉ:

```typescript
interface PaymentGateway {
  createPayment(
    request: Stripe.PaymentIntentCreateParams,
  ): Promise<Stripe.Response<Stripe.PaymentIntent>>;
}
```

Consumer vẫn phải biết Stripe SDK dù tên interface là `PaymentGateway`. Một adapter có thể chuyển đổi giữa kiểu nội bộ và kiểu provider:

```typescript
type PaymentRequest = Readonly<{
  orderId: string;
  amount: number;
  currency: string;
}>;

type PaymentResult = Readonly<{
  reference: string;
  status: "AUTHORIZED" | "DECLINED";
}>;
```

### 5.3. Hợp đồng phải nêu rõ ngữ nghĩa

Kiểu dữ liệu không diễn đạt đầy đủ hành vi. Cần xác định:

- thao tác thành công có ý nghĩa gì;
- lỗi nghiệp vụ và lỗi kỹ thuật được biểu diễn ra sao;
- thao tác có thể retry hay không;
- request có idempotent không;
- timeout và hủy thao tác được xử lý thế nào nếu liên quan;
- trạng thái nào được bảo đảm sau khi phương thức trả về.

Ví dụ, `authorize()` trả về `AUTHORIZED` không nhất thiết có nghĩa tiền đã được capture hoặc settlement. Nếu hợp đồng không phân biệt các trạng thái thanh toán, consumer có thể đưa ra quyết định sai.

### 5.4. Tránh abstraction quá tổng quát

Một interface như `GenericRepository<T, ID>` có thể hữu ích trong một số trường hợp, nhưng nếu mọi use case phải dùng một abstraction tổng quát với nhiều tùy chọn, query specification và kiểu framework, nó có thể che giấu nhiều hơn là làm rõ.

Ưu tiên hợp đồng phản ánh nhu cầu thực:

```typescript
interface OrderRepository {
  findPendingById(id: OrderId): Promise<PendingOrder | null>;
  save(order: Order): Promise<void>;
}
```

Thao tác theo ngôn ngữ nghiệp vụ giúp consumer hiểu điều gì được hỗ trợ và adapter có trách nhiệm thực hiện điều gì.

## 6. Đánh giá abstraction có thực sự đảo chiều phụ thuộc không

Sau khi thiết kế hợp đồng, hãy vẽ lại source dependency graph. Dùng các câu hỏi sau:

1. Module cấp cao import những package nào?
2. Có package hạ tầng, SDK hoặc framework nào đi vào domain/application không?
3. Abstraction nằm ở đâu và module nào sở hữu nó?
4. Implementation có phụ thuộc vào abstraction để triển khai không?
5. Hợp đồng có import kiểu của implementation không?
6. Composition root có phải nơi duy nhất biết các lớp cụ thể không, hay dependency bị tạo rải rác?

### 6.1. So sánh trước và sau

| Tiêu chí | Trước abstraction | Sau abstraction có chất lượng |
|---|---|---|
| Module nghiệp vụ tham chiếu | SDK hoặc class hạ tầng cụ thể | Port/hợp đồng thuộc phía ứng dụng hoặc contract package trung lập |
| Tạo đối tượng | Service tự `new` implementation | Composition root chọn và inject implementation |
| Kiểu dữ liệu | Kiểu provider/ORM có thể rò vào use case | Kiểu nghiệp vụ hoặc DTO công bố riêng |
| Thay implementation | Có thể phải sửa service | Chủ yếu thay binding/adapter nếu hợp đồng giữ nguyên |
| Kiểm thử use case | Có thể cần hạ tầng thật | Có thể inject fake cho unit test |
| Chi phí | Ít lớp ban đầu nhưng coupling cao | Thêm port, adapter và wiring cần được duy trì |

### 6.2. Kiểm tra bằng kịch bản thay thế

Thử trả lời bằng thay đổi cụ thể:

- Có thể thay `StripePaymentAdapter` bằng `InMemoryPaymentGateway` mà không sửa `CheckoutService` không?
- Có thể thay SDK Stripe mà không đổi kiểu trong application layer không?
- Unit test có thể cấp fake thực hiện đúng `PaymentGateway` không?
- Nếu hợp đồng đổi, có thể xác định rõ những consumer nào cần thay không?

Nếu câu trả lời là có, abstraction đang tạo ra một điểm thay thế hữu ích. Nếu thay implementation vẫn buộc service phải sửa, hãy tìm chi tiết provider còn rò qua chữ ký, kiểu trả về, exception hoặc logic điều kiện.

## 7. Cân nhắc lợi ích và chi phí của abstraction

Abstraction cũng có chi phí. Nó tạo thêm kiểu, file, adapter, wiring, tài liệu và một hợp đồng cần được duy trì. Không nên thêm abstraction chỉ vì một class có thể có nhiều implementation trong tương lai.

### 7.1. Khi abstraction thường đáng giá

- Có ranh giới giữa chính sách nghiệp vụ và hạ tầng biến động.
- Nhiều implementation đã tồn tại hoặc có nhu cầu thay thế rõ ràng.
- Unit test cần thay một phụ thuộc chậm, không ổn định hoặc khó khởi tạo.
- Một module đang phụ thuộc vào nhiều chi tiết của provider.
- Hợp đồng có thể diễn đạt nhỏ và ổn định theo nhu cầu consumer.
- Thay đổi ở provider hiện gây lan truyền sang nhiều module.

### 7.2. Khi nên trì hoãn

- Chỉ có một thao tác đơn giản, ổn định và không có ranh giới biến động rõ.
- Abstraction chỉ lặp lại nguyên vẹn API của class cụ thể.
- Chưa biết consumer cần hành vi nào; interface được thiết kế bằng suy đoán.
- Mỗi lần thay đổi implementation vẫn cần sửa abstraction và tất cả consumer cùng lúc.
- Lớp trung gian chỉ chuyển tiếp tham số và kết quả mà không che giấu quyết định nào.

Có thể bắt đầu với một class đơn giản, giữ API gọn và tách abstraction khi xuất hiện nhu cầu thực. Đây là lựa chọn hợp lý nếu chi phí thay đổi hiện tại thấp và chưa có lợi ích rõ ràng từ một ranh giới mới.

### 7.3. Ma trận quyết định tham khảo

| Yếu tố | Mức thấp | Mức cao |
|---|---|---|
| Biến động của implementation | Một cách triển khai ổn định, ít thay đổi | Nhiều provider hoặc công nghệ thay đổi thường xuyên |
| Phạm vi ảnh hưởng | Một consumer nhỏ | Nhiều consumer hoặc nhiều module nghiệp vụ |
| Rò rỉ chi tiết | Consumer chỉ dùng một kiểu đơn giản | Consumer biết SDK, ORM, cấu hình và lỗi provider |
| Nhu cầu kiểm thử | Có thể test đơn giản không cần thay thế | Phụ thuộc chậm/khó khởi tạo, cần fake rõ ràng |
| Chi phí abstraction | Tạo hợp đồng nhỏ, dễ duy trì | Cần nhiều adapter, mapping và quy tắc version |

Ưu tiên abstraction khi biến động, phạm vi ảnh hưởng và rò rỉ chi tiết cao, đồng thời có thể thiết kế hợp đồng nhỏ. Nếu chi phí duy trì lớn hơn lợi ích dự kiến, hãy chọn một giải pháp đơn giản hơn hoặc trì hoãn.

## 8. Ví dụ đánh giá hoàn chỉnh: chọn nơi đặt PaymentGateway

Giả sử module checkout cần authorize payment. Có hai đề xuất:

**Đề xuất A:** đặt `IPaymentGateway` trong `infrastructure/stripe` và để `CheckoutService` import từ đó.

```typescript
// infrastructure/stripe/payment-gateway.ts
export interface IPaymentGateway {
  authorize(request: Stripe.PaymentIntentCreateParams): Promise<Stripe.Response>;
}
```

Đề xuất này chưa giải quyết tốt hướng phụ thuộc:

- application phải import từ infrastructure;
- hợp đồng chứa kiểu Stripe;
- thay SDK có thể làm thay đổi chữ ký service;
- interface được đặt theo provider thay vì nhu cầu của use case.

**Đề xuất B:** đặt `PaymentGateway` trong application port và dùng kiểu nghiệp vụ:

```typescript
// application/ports/payment-gateway.ts
export interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}

// application/payment-types.ts
export type CheckoutCommand = Readonly<{
  orderId: string;
  amount: number;
  currency: string;
}>;

export type PaymentRequest = Readonly<{
  orderId: string;
  amount: number;
  currency: string;
}>;

export type PaymentResult = Readonly<{
  reference: string;
  status: "AUTHORIZED" | "DECLINED";
}>;
```

Adapter triển khai hợp đồng và chịu trách nhiệm mapping:

```typescript
import { StripeClient } from "stripe-sdk";
import type { PaymentGateway } from "../../application/ports/payment-gateway";
import type { PaymentRequest, PaymentResult } from "../../application/payment-types";

export class StripePaymentAdapter implements PaymentGateway {
  constructor(private readonly stripe: StripeClient) {}

  async authorize(request: PaymentRequest): Promise<PaymentResult> {
    try {
      const response = await this.stripe.paymentIntents.create({
        amount: request.amount,
        currency: request.currency,
        metadata: { orderId: request.orderId },
      });

      return {
        reference: response.id,
        status: mapStripeStatus(response.status),
      };
    } catch (error) {
      throw mapStripeError(error);
    }
  }
}
```

Đề xuất B tốt hơn nếu `PaymentGateway` thực sự mô tả nhu cầu của checkout. Nó giữ kiểu provider ở adapter, cho phép thay adapter và kiểm thử service độc lập. Tuy vậy, hợp đồng vẫn cần được đánh giá về ngữ nghĩa: `DECLINED` có bao quát đủ kết quả nghiệp vụ không, lỗi kỹ thuật được biểu diễn thế nào, và retry có an toàn không.

### 8.1. Lắp ghép và kiểm thử

Composition root chọn implementation:

```typescript
const paymentGateway = new StripePaymentAdapter(stripeClient);
const checkout = new CheckoutService(paymentGateway);
```

Unit test có thể dùng fake:

```typescript
const fakePayments: PaymentGateway = {
  authorize: async (request) => ({
    reference: `test-${request.orderId}`,
    status: "AUTHORIZED",
  }),
};

const checkout = new CheckoutService(fakePayments);
```

Các kiểm tra cần có:

- unit test xác nhận use case gọi port và xử lý kết quả/lỗi đúng;
- contract test xác nhận adapter Stripe chuyển đổi request/response theo hợp đồng;
- integration test xác nhận adapter kết nối sandbox hoặc môi trường thử nghiệm;
- architecture test xác nhận application không import package Stripe/infrastructure.

Nếu thay Stripe bằng adapter khác, service và unit test của service nên giữ nguyên khi hợp đồng không đổi. Adapter mới vẫn cần contract và integration test riêng.

## 9. Những lỗi thiết kế thường gặp khi thêm abstraction

- **Interface chỉ đổi tên class:** `IMySqlOrderRepository` vẫn phản ánh công nghệ cụ thể, không phải nhu cầu nghiệp vụ.
- **Đặt port ở package cấp thấp:** module cấp cao phải import abstraction từ hạ tầng nên hướng phụ thuộc chưa đảo.
- **Hợp đồng rò kiểu provider:** consumer phải biết SDK, ORM hoặc exception riêng của implementation.
- **Interface quá rộng:** consumer bị buộc phụ thuộc vào những phương thức nó không dùng.
- **Abstraction quá tổng quát:** một generic repository hoặc service framework buộc mọi use case đi theo mô hình chung khó hiểu.
- **Lớp chuyển tiếp không có trách nhiệm:** adapter chỉ đổi tên method rồi chuyển nguyên object qua lại, không cô lập chi tiết nào.
- **DI container bị dùng như Service Locator:** phụ thuộc bị ẩn trong thân class thay vì thể hiện qua constructor hoặc API.
- **Không có kịch bản kiểm chứng:** nhóm không biết abstraction giúp cô lập thay đổi nào và không thể chứng minh lợi ích.
- **Tạo abstraction cho khả năng tưởng tượng:** interface được thêm vì có thể sẽ cần nhiều implementation, nhưng không có nhu cầu hiện tại hoặc ranh giới rõ.
- **Bỏ qua chi phí hợp đồng:** thay đổi interface có thể ảnh hưởng mọi implementation và consumer; abstraction cũng cần versioning, tài liệu và kiểm thử.

## 10. Quy trình đánh giá trước khi chấp nhận abstraction

1. **Mô tả vấn đề:** ghi rõ thay đổi đang lan truyền hoặc phụ thuộc đang gây khó kiểm thử.
2. **Chọn kịch bản:** nêu một thay đổi cụ thể mà abstraction cần cô lập.
3. **Vẽ đồ thị hiện tại:** xác định module cấp cao, chi tiết cấp thấp và các cạnh import/reference.
4. **Xác định consumer:** ghi hành vi mà module sử dụng thực sự cần.
5. **Chọn nơi sở hữu hợp đồng:** ưu tiên phía consumer cho port nội bộ; dùng contract package trung lập khi hợp đồng được quản trị độc lập.
6. **Thiết kế API nhỏ:** dùng kiểu và ngữ nghĩa của miền nghiệp vụ, loại bỏ chi tiết provider không cần thiết.
7. **Vẽ đồ thị sau thay đổi:** xác nhận module cấp cao tham chiếu abstraction, implementation phụ thuộc vào abstraction và composition root nối chúng.
8. **Thử thay implementation:** kiểm tra service có phải sửa khi thay adapter không.
9. **Kiểm thử ranh giới:** thêm unit, contract, integration và architecture test phù hợp.
10. **Đánh giá chi phí:** xem số lớp, mapping, cấu hình và nghĩa vụ duy trì có tương xứng lợi ích không.

## 11. Checklist tự đánh giá

- [ ] Tôi đã nêu được vấn đề cụ thể mà abstraction giải quyết chưa?
- [ ] Có kịch bản thay đổi thực tế để kiểm chứng lợi ích không?
- [ ] Tôi đã xác định module cấp cao và chi tiết cấp thấp chưa?
- [ ] Abstraction nằm ở nơi sở hữu nhu cầu sử dụng hoặc contract package phù hợp chưa?
- [ ] Module cấp cao có còn import implementation hoặc package hạ tầng không?
- [ ] Adapter có phụ thuộc vào abstraction để triển khai không?
- [ ] Hợp đồng có nhỏ, theo vai trò và diễn đạt bằng ngôn ngữ nghiệp vụ không?
- [ ] Kiểu provider, ORM, SDK và exception nội bộ có bị rò ra ngoài không?
- [ ] Composition root có chịu trách nhiệm tạo và nối implementation không?
- [ ] Có thể thay implementation mà không sửa module nghiệp vụ không?
- [ ] Unit, contract, integration và architecture test đã kiểm tra các ranh giới cần thiết chưa?
- [ ] Lợi ích cô lập thay đổi có lớn hơn chi phí duy trì abstraction không?

Một lớp trừu tượng chỉ cải thiện liên kết khi nó tạo ra hợp đồng đúng phía, che giấu chi tiết biến động và làm hướng phụ thuộc mã nguồn rõ ràng hơn. Hãy bắt đầu từ một kịch bản thay đổi có thật, xác định nhu cầu của consumer, đặt hợp đồng ở vị trí phù hợp, rồi kiểm chứng bằng đồ thị và khả năng thay implementation. Nếu lớp mới không giảm kiến thức mà consumer cần biết hoặc không cô lập được thay đổi, hãy đơn giản hóa thiết kế.
