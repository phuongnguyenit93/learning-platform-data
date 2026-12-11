# Phân biệt dependency inversion với việc chỉ thêm interface

Một lớp nghiệp vụ có thể gọi một interface thay vì gọi trực tiếp một lớp cụ thể, nhưng hệ thống vẫn chưa chắc đã áp dụng **Dependency Inversion Principle (DIP)**. Nếu interface được đặt trong module hạ tầng và module nghiệp vụ phải import nó, hướng phụ thuộc mã nguồn vẫn đi từ chính sách nghiệp vụ đến chi tiết kỹ thuật. Hình thức lời gọi đã trừu tượng hơn, nhưng quyền định nghĩa hợp đồng và hướng phụ thuộc chưa thay đổi.

DIP yêu cầu các chính sách cấp cao không phụ thuộc vào chi tiết cấp thấp; cả hai cùng phụ thuộc vào abstraction phù hợp. Abstraction thể hiện nhu cầu ổn định của chính sách, còn chi tiết triển khai phụ thuộc vào abstraction đó. Vì vậy, để phân biệt DIP với việc chỉ thêm interface, cần xem **ai định nghĩa hợp đồng, module nào import module nào, và chi tiết triển khai có phải tuân theo nhu cầu của chính sách hay không**.

Trong thiết kế liên kết lỏng, hướng phụ thuộc có ý nghĩa vì nó quyết định thay đổi nào có thể lan sang phần nào. Khi nghiệp vụ phụ thuộc vào abstraction do chính sách sở hữu, việc thay cơ sở dữ liệu, cổng thanh toán hoặc thư viện bên ngoài có thể được xử lý ở adapter mà không buộc chính sách thay đổi theo.

## 1. DIP nói về hướng phụ thuộc

Dependency Inversion là một nguyên tắc thiết kế trong nhóm SOLID. Có thể diễn đạt bằng hai ý:

1. Module cấp cao chứa chính sách hoặc quy tắc nghiệp vụ không nên phụ thuộc trực tiếp vào module cấp thấp chứa chi tiết kỹ thuật. Cả hai nên phụ thuộc vào abstraction.
2. Abstraction không nên phụ thuộc vào chi tiết; chi tiết nên triển khai và phụ thuộc vào abstraction.

**Module cấp cao** là phần quyết định hệ thống cần làm gì và theo quy tắc nào. Ví dụ: xác nhận đơn hàng, áp dụng chính sách hoàn tiền hoặc quyết định một yêu cầu có đủ điều kiện được chấp nhận.

**Module cấp thấp** là phần thực hiện các chi tiết phục vụ chính sách đó. Ví dụ: truy cập SQL, gọi HTTP, ghi tệp, gửi email hoặc dùng SDK của nhà cung cấp.

**Abstraction** mô tả năng lực mà module cấp cao cần từ bên ngoài. Nó có thể là interface, abstract class, function type, protocol hoặc hợp đồng thông điệp. Điều quan trọng là abstraction được thiết kế quanh nhu cầu của bên sử dụng và không buộc chính sách nghiệp vụ hiểu chi tiết kỹ thuật.

DIP không yêu cầu xóa mọi phụ thuộc. Một use case vẫn cần lưu dữ liệu hoặc gửi thanh toán. Nguyên tắc này tổ chức phụ thuộc sao cho chính sách không bị ràng buộc vào cách các năng lực đó được thực hiện.

## 2. Interface và DIP giải quyết hai câu hỏi khác nhau

Interface là một công cụ ngôn ngữ để mô tả một hình dạng giao tiếp. DIP là nguyên tắc tổ chức các module và hướng phụ thuộc. Thêm interface có thể giúp giảm phụ thuộc vào lớp cụ thể, nhưng chỉ riêng hành động đó không chứng minh rằng hướng phụ thuộc đã được đảo ngược.

| Cách tổ chức | Điều đã thay đổi | Điều cần xem xét |
|---|---|---|
| Gọi trực tiếp lớp cụ thể | Module sử dụng phụ thuộc vào triển khai cụ thể | Thay triển khai thường kéo theo sửa module sử dụng |
| Thêm interface trong module hạ tầng, nghiệp vụ import interface đó | Lời gọi dựa vào một kiểu trừu tượng | Module nghiệp vụ vẫn phụ thuộc vào package hạ tầng sở hữu interface |
| Đặt port tại ranh giới chính sách, adapter hạ tầng triển khai port | Chi tiết phụ thuộc vào hợp đồng do chính sách cần | Đây là hướng phụ thuộc phù hợp với DIP nếu hợp đồng và ranh giới thực sự phản ánh nhu cầu nghiệp vụ |

Ví dụ, tạo **IStripePaymentService** không tự làm hệ thống độc lập với Stripe. Nếu use case phải import kiểu đó, phải truyền các đối tượng request/response riêng của Stripe hoặc hiểu mã lỗi riêng của SDK, chính sách vẫn bị định hình bởi chi tiết nhà cung cấp.

Một interface có tên chung như **IPaymentGateway** cũng chưa đủ. Nếu nó chỉ sao chép nguyên vẹn API của một SDK cụ thể, chứa các kiểu dữ liệu riêng của SDK hoặc được đặt trong package hạ tầng mà application phải phụ thuộc vào, abstraction đó chưa thực sự bảo vệ chính sách.

## 3. Trường hợp 1: phụ thuộc trực tiếp vào chi tiết kỹ thuật

Giả sử use case đặt hàng cần thu tiền. Phiên bản đầu tự khởi tạo SDK của một nhà cung cấp:

~~~ts
class PlaceOrderService {
  private readonly payment = new StripeClient(process.env.STRIPE_KEY!);

  async execute(order: Order): Promise<void> {
    await this.payment.charges.create({
      amount: order.totalMinor,
      currency: order.currency,
      metadata: { orderId: order.id }
    });

    order.markPaid();
  }
}
~~~

**PlaceOrderService** đang làm nhiều việc cùng lúc:

- Điều phối quy trình đặt hàng.
- Chọn nhà cung cấp thanh toán.
- Khởi tạo SDK và đọc cấu hình riêng của nhà cung cấp.
- Chuyển đổi mô hình Order sang request của SDK.
- Diễn giải kết quả thanh toán.

Khi đổi nhà cung cấp, thay SDK hoặc cách xác thực, lớp nghiệp vụ có thể phải sửa. Khi kiểm thử, nó cũng dễ phụ thuộc vào cấu hình và môi trường của dịch vụ thật.

Đây là phụ thuộc trực tiếp từ chính sách cấp cao đến chi tiết cấp thấp. Đổi tên lớp hoặc bọc SDK trong một helper không giải quyết triệt để nếu use case vẫn biết và phụ thuộc vào chi tiết đó.

## 4. Trường hợp 2: thêm interface nhưng chưa đảo ngược hướng phụ thuộc

Có thể tạo interface trong package hạ tầng:

~~~ts
// infrastructure/payment/stripe-payment.ts
export interface PaymentGateway {
  charge(request: StripeChargeRequest): Promise<StripeChargeResponse>;
}

export class StripePaymentGateway implements PaymentGateway {
  async charge(
    request: StripeChargeRequest
  ): Promise<StripeChargeResponse> {
    // Gọi Stripe SDK.
    return stripeClient.charges.create(request);
  }
}
~~~

Sau đó application import interface này:

~~~ts
// application/place-order.ts
import type { PaymentGateway } from "../infrastructure/payment/stripe-payment";

class PlaceOrderService {
  constructor(private readonly payment: PaymentGateway) {}

  async execute(order: Order): Promise<void> {
    await this.payment.charge({
      amount: order.totalMinor,
      currency: order.currency,
      metadata: { orderId: order.id }
    });

    order.markPaid();
  }
}
~~~

Lớp nghiệp vụ không còn khởi tạo **StripePaymentGateway**, và có thể nhận một object khác khi chạy. Đây là cải thiện về khả năng thay thế triển khai và có thể là bước trung gian hữu ích.

Tuy nhiên, dependency graph ở thời điểm biên dịch vẫn có hướng:

~~~text
Application / PlaceOrderService
              |
              | import
              v
Infrastructure / PaymentGateway
              ^
              | implements
              |
Infrastructure / StripePaymentGateway
~~~

Application vẫn cần biết package infrastructure để tìm hợp đồng. Hơn nữa, kiểu **StripeChargeRequest** và **StripeChargeResponse** làm abstraction mang ngôn ngữ của nhà cung cấp. Khi đổi SDK, hợp đồng có thể phải đổi theo.

Có interface nhưng quyền định nghĩa hợp đồng vẫn nằm ở chi tiết hạ tầng. Đây là lý do cần xem vị trí và nội dung của abstraction, chứ không chỉ đếm số interface trong codebase.

## 5. Trường hợp 3: đảo ngược phụ thuộc bằng port do chính sách sở hữu

Hãy bắt đầu từ nhu cầu của use case: nó cần yêu cầu thu một khoản tiền cho một đơn hàng và nhận kết quả có ý nghĩa nghiệp vụ. Application định nghĩa một **port** tại ranh giới của chính sách:

~~~ts
// application/ports/payment-gateway.ts
export type ChargeRequest = Readonly<{
  orderId: string;
  amountMinor: number;
  currency: string;
}>;

export type ChargeResult =
  | Readonly<{ status: "accepted"; transactionId: string }>
  | Readonly<{ status: "declined"; reason: string }>
  | Readonly<{ status: "pending"; referenceId: string }>;

export interface PaymentGateway {
  charge(request: ChargeRequest): Promise<ChargeResult>;
}
~~~

Use case phụ thuộc vào port này:

~~~ts
// application/place-order.ts
import type {
  PaymentGateway,
  ChargeResult
} from "./ports/payment-gateway";

class PlaceOrderService {
  constructor(private readonly payment: PaymentGateway) {}

  async execute(order: Order): Promise<void> {
    const result: ChargeResult = await this.payment.charge({
      orderId: order.id,
      amountMinor: order.totalMinor,
      currency: order.currency
    });

    if (result.status === "declined") {
      order.rejectPayment(result.reason);
      return;
    }

    if (result.status === "pending") {
      order.markPaymentPending(result.referenceId);
      return;
    }

    order.markPaid(result.transactionId);
  }
}
~~~

Adapter ở hạ tầng phụ thuộc vào port và chuyển đổi giữa hợp đồng nội bộ với SDK bên ngoài:

~~~ts
// infrastructure/payment/stripe-payment-adapter.ts
import type {
  PaymentGateway,
  ChargeRequest,
  ChargeResult
} from "../../application/ports/payment-gateway";

export class StripePaymentAdapter implements PaymentGateway {
  constructor(private readonly client: StripeClient) {}

  async charge(request: ChargeRequest): Promise<ChargeResult> {
    const response = await this.client.charges.create({
      amount: request.amountMinor,
      currency: request.currency,
      metadata: { orderId: request.orderId }
    });

    if (response.status === "succeeded") {
      return {
        status: "accepted",
        transactionId: response.id
      };
    }

    if (response.status === "pending") {
      return {
        status: "pending",
        referenceId: response.id
      };
    }

    return {
      status: "declined",
      reason: response.failureCode ?? "payment-declined"
    };
  }
}
~~~

Hướng phụ thuộc mã nguồn giờ là:

~~~text
Application / PlaceOrderService
              |
              | định nghĩa và sử dụng
              v
Application / PaymentGateway port
              ^
              | implements, imports
              |
Infrastructure / StripePaymentAdapter
              |
              | gọi
              v
External Stripe SDK
~~~

Cả use case và adapter đều gắn với port, nhưng theo vai trò khác nhau:

- Application định nghĩa năng lực cần thiết và sử dụng hợp đồng.
- Adapter phụ thuộc vào hợp đồng để cung cấp năng lực đó.
- Adapter chuyển đổi kiểu dữ liệu và ngữ nghĩa giữa mô hình nội bộ với SDK.
- SDK không cần được import vào module nghiệp vụ.

Đây là sự đảo ngược hướng phụ thuộc ở cấp module. Luồng gọi lúc chạy vẫn có thể đi từ use case đến adapter, nhưng dependency của mã nguồn hướng vào abstraction do application sở hữu. Hướng gọi runtime và hướng phụ thuộc mã nguồn là hai góc nhìn khác nhau.

Ví dụ trên là mô hình minh họa. Một adapter thật cần ánh xạ đầy đủ lỗi, timeout, kết quả chưa xác định, idempotency và các cam kết khác trong hợp đồng; không nên coi mọi response không thành công đều có cùng ngữ nghĩa từ chối.

## 6. Abstraction nên được thiết kế từ nhu cầu của bên sử dụng

Một port tốt mô tả năng lực mà chính sách cần, không phải toàn bộ API mà nhà cung cấp đang có.

Ví dụ, use case đặt hàng chỉ cần charge, nhưng SDK thanh toán có hàng chục thao tác như quản lý khách hàng, phương thức thanh toán, dispute, webhook, báo cáo và cấu hình tài khoản. Không nên đưa toàn bộ SDK vào interface chung chỉ để “trừu tượng hóa”.

Một abstraction phù hợp thường có các đặc điểm:

- **Ngôn ngữ của nghiệp vụ:** tên thao tác và kiểu dữ liệu thể hiện điều use case cần.
- **Phạm vi nhỏ:** chỉ chứa các thao tác mà consumer đó sử dụng.
- **Ngữ nghĩa rõ:** mô tả kết quả, lỗi, thời điểm và tác dụng phụ quan trọng.
- **Ổn định tương đối:** không đổi chỉ vì thư viện hoặc schema nội bộ của adapter đổi.
- **Không rò rỉ chi tiết:** tránh kiểu request, exception, enum hoặc object thuộc SDK bên ngoài.
- **Có thể thay thế:** các adapter khác nhau có thể đáp ứng cùng hợp đồng.

Ví dụ, nếu use case chỉ cần gửi thông báo xác nhận đơn, port có thể là:

~~~ts
export interface OrderNotifier {
  sendOrderConfirmation(
    message: OrderConfirmation
  ): Promise<NotificationResult>;
}
~~~

Port không cần phơi bày việc adapter dùng SMTP, dịch vụ email đám mây hay hàng đợi. Các lựa chọn kỹ thuật đó thuộc về adapter và điểm lắp ráp ứng dụng.

Không phải mọi interface đều cần đặt trong domain. Có thể đặt port trong application layer nếu nó phục vụ use case; một abstraction thuộc domain khi nó thực sự biểu đạt khái niệm hoặc chính sách miền. Vị trí nên phản ánh quyền sở hữu và vai trò, không theo quy tắc máy móc rằng mọi interface đều phải nằm trong một thư mục interfaces.

## 7. Phân biệt DIP với Dependency Injection

Hai khái niệm này thường được dùng cùng nhau nhưng không đồng nghĩa.

**Dependency Inversion Principle** là nguyên tắc thiết kế: module cấp cao và module cấp thấp cùng phụ thuộc vào abstraction, còn chi tiết phụ thuộc vào abstraction.

**Dependency Injection (DI)** là kỹ thuật cung cấp dependency từ bên ngoài cho một thành phần thay vì để nó tự tạo hoặc tự tìm dependency đó. DI có thể thực hiện bằng constructor, setter, tham số hàm hoặc container.

Ví dụ constructor injection:

~~~ts
class PlaceOrderService {
  constructor(private readonly payment: PaymentGateway) {}
}
~~~

DI làm rõ rằng **PlaceOrderService** cần một **PaymentGateway** và cho phép bên khởi tạo chọn implementation. Nhưng nếu **PaymentGateway** là interface của hạ tầng và application vẫn import nó, DI đã được dùng mà DIP chưa được tổ chức đúng.

Ngược lại, một ứng dụng có thể áp dụng DIP mà không dùng DI container. Điểm lắp ráp có thể khởi tạo thủ công:

~~~ts
const stripeClient = new StripeClient(config);
const paymentAdapter = new StripePaymentAdapter(stripeClient);
const placeOrder = new PlaceOrderService(paymentAdapter);
~~~

Việc wiring thủ công vẫn là cung cấp dependency từ bên ngoài. Không cần container phức tạp để có DIP hoặc DI.

| Tình huống | Có DI? | Có DIP? |
|---|---:|---:|
| Lớp tự tạo StripeClient bên trong | Không | Không |
| Constructor nhận StripePaymentGateway cụ thể | Có thể có | Chưa chắc; chính sách vẫn phụ thuộc chi tiết |
| Constructor nhận interface đặt trong package hạ tầng | Có | Chưa chắc; cần xem hướng import và quyền sở hữu abstraction |
| Application định nghĩa port, adapter hạ tầng triển khai, composition root wiring | Có thể có | Có, nếu ranh giới và hợp đồng đúng |
| Container DI cung cấp implementation nhưng application import kiểu của hạ tầng | Có | Chưa chắc; container không tự đảo ngược dependency |

## 8. Composition root: nơi lắp ráp các thành phần

Khi application chỉ biết abstraction, hệ thống vẫn cần chọn adapter cụ thể để chạy. Việc lựa chọn nên tập trung tại **composition root** — điểm lắp ráp ứng dụng, thường là startup, bootstrap hoặc cấu hình dependency injection.

~~~ts
const database = new PostgresClient(config.database);
const stripeClient = new StripeClient(config.stripe);

const orderRepository = new PostgresOrderRepository(database);
const paymentGateway = new StripePaymentAdapter(stripeClient);

const placeOrder = new PlaceOrderService(
  orderRepository,
  paymentGateway
);
~~~

Composition root có thể import cả application lẫn infrastructure vì nó là nơi kết nối các phần. Việc có một điểm biết các implementation cụ thể là bình thường; mục tiêu là giữ kiến thức đó ngoài chính sách nghiệp vụ.

Không nên để mọi module tự truy cập service locator hoặc container toàn cục. Nếu use case gọi container.resolve("payment") bên trong, dependency không còn hiện rõ trong constructor và việc kiểm thử có thể khó hơn. Điểm lắp ráp nên biết cách tạo object; các thành phần nghiệp vụ nên khai báo rõ chúng cần gì.

## 9. Khi nào chỉ thêm interface là đủ?

Không phải mọi thay đổi đều cần tái cấu trúc lớn. Một interface có thể đã đủ nếu:

- Phần sử dụng và phần triển khai có cùng một vòng đời, thay đổi cùng nhau có chủ đích.
- Interface là hợp đồng ổn định và được sở hữu ở đúng ranh giới.
- Không có chính sách cấp cao nào phải import hoặc hiểu chi tiết triển khai.
- Việc thay thế implementation không phải mục tiêu hoặc nhu cầu hiện tại rất nhỏ.
- Abstraction không làm rò rỉ kiểu dữ liệu, lỗi hoặc hành vi riêng của công nghệ.

Ví dụ, một lớp nội bộ nhỏ có thể dùng interface để hỗ trợ hai implementation trong cùng module. Điều đó vẫn có thể là thiết kế hợp lý, dù chưa nhất thiết là một ví dụ quan trọng của DIP ở cấp kiến trúc.

Cần tránh biến DIP thành yêu cầu tạo interface cho mọi lớp. Nếu một helper thuần, ổn định và không tạo ranh giới phụ thuộc đáng kể chỉ có một implementation, thêm interface có thể làm tăng số khái niệm mà không giảm coupling.

## 10. Dấu hiệu interface chỉ là lớp vỏ

Khi review một thiết kế, hãy tìm các dấu hiệu sau:

- Interface được đặt trong package hạ tầng nhưng application phải import nó.
- Tên và phương thức phản chiếu nguyên vẹn API của một thư viện cụ thể.
- Tham số hoặc kết quả chứa kiểu SDK, ORM, HTTP framework hay database driver.
- Consumer phải hiểu mã lỗi hoặc trạng thái riêng của nhà cung cấp.
- Mọi consumer bị buộc phụ thuộc vào một interface lớn dù chỉ dùng một phần nhỏ.
- Thay adapter vẫn yêu cầu sửa chính sách nghiệp vụ.
- Interface được tạo chỉ để mock test, trong khi dependency graph và quyền sở hữu không đổi.
- Adapter chỉ chuyển tiếp lời gọi mà không bảo vệ ranh giới hoặc chuyển đổi ngữ nghĩa.

Một interface có thể rất hữu ích cho test double nhưng vẫn không đại diện cho abstraction kiến trúc tốt. Hãy đánh giá nó theo mục đích: kiểm soát một điểm thay thế cục bộ hay đảo ngược dependency giữa chính sách và hạ tầng?

## 11. Những lỗi thiết kế khi áp dụng DIP

### Interface sao chép API của nhà cung cấp

Nếu port chứa StripeChargeRequest, AxiosResponse hoặc SqlTransaction, chính sách vẫn phụ thuộc vào chi tiết. Hãy định nghĩa kiểu nội bộ theo nhu cầu nghiệp vụ rồi để adapter chuyển đổi.

### Abstraction quá rộng

Một IInfrastructureService chứa database, email, file, cache và HTTP khiến mọi consumer phụ thuộc vào một hợp đồng lớn. Nên chia port theo năng lực và nhu cầu của từng consumer.

### Tạo abstraction không có lý do thay đổi

Thêm interface cho mọi class có thể làm codebase khó điều hướng và khiến người đọc phải theo nhiều lớp chuyển tiếp. Chỉ tạo abstraction khi nó bảo vệ một ranh giới, biểu đạt một năng lực hoặc tạo điểm thay thế có giá trị.

### Đặt logic nghiệp vụ trong adapter

Adapter nên chuyển đổi giao thức, dữ liệu và lỗi. Nếu adapter tự quyết định chính sách hoàn tiền hoặc điều kiện xác nhận đơn, quy tắc nghiệp vụ đã bị đặt vào chi tiết hạ tầng. Hãy để use case hoặc domain sở hữu quyết định đó.

### Dùng DI container như service locator

Container toàn cục được gọi ở khắp nơi che giấu dependency và tạo coupling runtime với cơ chế phân giải. Khai báo dependency qua constructor hoặc tham số giúp hợp đồng sử dụng rõ hơn.

### Nhầm hướng gọi với hướng phụ thuộc

Use case gọi adapter lúc chạy không có nghĩa mã nguồn application phải import adapter. Cần phân biệt luồng thực thi với hướng import/compile-time dependency.

## 12. Kiểm thử khi đảo ngược phụ thuộc

DIP giúp thay implementation dễ hơn, nhưng cần kiểm thử để xác nhận abstraction thực sự bảo vệ được consumer.

**Kiểm thử đơn vị của chính sách:** truyền fake hoặc stub cho port và kiểm tra use case đưa ra quyết định đúng với các kết quả được định nghĩa.

~~~ts
const calls: ChargeRequest[] = [];

const fakePayment: PaymentGateway = {
  async charge(request) {
    calls.push(request);
    return {
      status: "accepted",
      transactionId: "tx-test-1"
    };
  }
};

const service = new PlaceOrderService(fakePayment);
await service.execute(sampleOrder);

expect(calls).toHaveLength(1);
~~~

Kiểm thử này xác nhận use case sử dụng port theo cách mong đợi mà không cần SDK hoặc mạng. Nó không chứng minh adapter thật giao dịch đúng.

**Kiểm thử adapter:** xác nhận adapter chuyển đổi request, response, lỗi và trạng thái từ công nghệ bên ngoài sang hợp đồng nội bộ. Có thể dùng sandbox hoặc môi trường tích hợp thích hợp.

**Kiểm thử hợp đồng:** xác nhận các implementation thay thế đáp ứng cùng cam kết mà application dựa vào. Ví dụ, adapter thật và fake có cùng cách biểu diễn accepted, declined và pending theo hợp đồng.

**Kiểm thử tích hợp:** xác nhận composition root wiring đúng adapter, cấu hình và vòng đời dependency.

Đừng chỉ kiểm tra rằng interface tồn tại hoặc mock được tạo thành công. Hãy kiểm tra các hành vi quan sát được ở ranh giới: thành công, lỗi, timeout, retry, tính lặp và thời điểm hiệu lực khi những điều đó thuộc hợp đồng.

## 13. Quy trình chuyển từ interface thông thường sang DIP

Khi phát hiện module nghiệp vụ đang phụ thuộc vào chi tiết kỹ thuật, có thể thực hiện theo trình tự:

1. **Xác định chính sách cấp cao:** tìm use case hoặc quy tắc nghiệp vụ cần một năng lực bên ngoài.
2. **Lần theo dependency graph:** kiểm tra import, package reference, kiểu dữ liệu và nơi khởi tạo dependency.
3. **Ghi nhu cầu consumer:** xác định thao tác, dữ liệu, kết quả và lỗi mà chính sách thực sự cần.
4. **Định nghĩa port tại ranh giới chính sách:** dùng tên và kiểu dữ liệu theo ngôn ngữ nghiệp vụ; giữ hợp đồng nhỏ và có ngữ nghĩa.
5. **Tạo adapter:** triển khai port bằng SDK, database hoặc giao thức cụ thể; chuyển đổi dữ liệu và lỗi ở đây.
6. **Đưa việc khởi tạo ra composition root:** wiring implementation bằng constructor injection hoặc cơ chế DI phù hợp.
7. **Loại bỏ phụ thuộc ngược:** application không còn import adapter, SDK hoặc kiểu riêng của hạ tầng.
8. **Kiểm thử hai phía:** kiểm thử use case bằng fake, kiểm thử adapter với hợp đồng và hạ tầng thật.
9. **Đánh giá khả năng thay thế:** thử thay adapter hoặc cấu hình mà không sửa chính sách nghiệp vụ.

Có thể làm từng bước và giữ tương thích trong quá trình chuyển đổi. Nếu nhiều consumer dùng một interface cũ, cần xác định ai sở hữu hợp đồng mới, tạo adapter chuyển tiếp nếu cần và chỉ loại bỏ đường cũ sau khi các consumer đã di chuyển.

## 14. Checklist phân biệt DIP với việc chỉ thêm interface

Khi review một interface hoặc đề xuất tái cấu trúc, hãy hỏi:

- [ ] Chính sách cấp cao nào đang sử dụng abstraction?
- [ ] Abstraction có diễn tả nhu cầu của consumer hay sao chép API của provider?
- [ ] Module nào sở hữu định nghĩa và ngữ nghĩa của hợp đồng?
- [ ] Application có import package, kiểu dữ liệu hoặc exception riêng của hạ tầng không?
- [ ] Adapter phụ thuộc vào abstraction hay abstraction phụ thuộc vào adapter?
- [ ] Chi tiết triển khai có thể thay mà không sửa chính sách không?
- [ ] Dependency được cung cấp từ composition root hay được tự tìm trong service locator?
- [ ] Port có nhỏ và đủ rõ cho consumer không?
- [ ] Có kiểm thử use case độc lập và kiểm thử adapter theo hợp đồng không?
- [ ] Có lý do thực tế để tạo abstraction, hay interface chỉ tăng thêm một tầng chuyển tiếp?

Nếu câu trả lời cho các câu hỏi về hướng import, quyền sở hữu hợp đồng hoặc rò rỉ chi tiết vẫn chưa rõ, chưa nên kết luận rằng thiết kế đã áp dụng DIP.

## Kết luận

Thêm interface tạo ra một hình thức giao tiếp trừu tượng, còn Dependency Inversion thay đổi hướng phụ thuộc giữa chính sách và chi tiết. DIP được thể hiện khi module cấp cao định nghĩa hoặc sử dụng abstraction phù hợp với nhu cầu của nó, còn adapter cấp thấp phụ thuộc vào abstraction đó để thực hiện năng lực. Dependency Injection có thể cung cấp implementation, nhưng không tự bảo đảm DIP; container chỉ là một cách wiring. Hãy xem vị trí hợp đồng, hướng import, ngôn ngữ của kiểu dữ liệu, quyền sở hữu và khả năng thay thế để đánh giá thiết kế. Khi abstraction thuộc đúng ranh giới và được kiểm thử theo hành vi, chi tiết hạ tầng có thể thay đổi mà chính sách nghiệp vụ ít bị tác động hơn.
