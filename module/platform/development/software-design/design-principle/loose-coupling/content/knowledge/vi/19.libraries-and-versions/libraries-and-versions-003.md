# Bọc SDK bên thứ ba tại ranh giới có trách nhiệm rõ ràng

Một ứng dụng có thể dùng SDK của nhà cung cấp thanh toán, gửi email, lưu trữ tệp, phân tích hành vi hoặc tìm kiếm. SDK giúp tích hợp nhanh, nhưng API của nó được thiết kế theo mô hình, kiểu dữ liệu, cách xử lý lỗi và vòng đời riêng của nhà cung cấp. Nếu các kiểu và lời gọi SDK lan khắp mã nghiệp vụ, ứng dụng sẽ phụ thuộc vào chi tiết bên ngoài ở nhiều nơi.

Khi nhà cung cấp đổi phiên bản, thay tên phương thức, cấu trúc response hoặc cách biểu diễn lỗi, nhiều module có thể phải sửa cùng lúc. Việc thay SDK bằng nhà cung cấp khác cũng trở nên tốn kém vì mã nghiệp vụ đã sử dụng trực tiếp các khái niệm riêng của SDK.

**Bọc SDK tại ranh giới có trách nhiệm rõ ràng** nghĩa là đặt một adapter hoặc gateway ở nơi ứng dụng tiếp xúc với SDK, công bố một hợp đồng nhỏ dựa trên nhu cầu của ứng dụng và chuyển đổi giữa mô hình nội bộ với mô hình nhà cung cấp. Adapter sở hữu việc gọi SDK, ánh xạ dữ liệu, phân loại lỗi và áp dụng chính sách tích hợp. Mã nghiệp vụ chỉ phụ thuộc vào hợp đồng mà ứng dụng kiểm soát.

Mục tiêu là cô lập sự thay đổi của thư viện và nhà cung cấp, giữ dependency direction rõ ràng và làm cho hành vi tích hợp có thể kiểm thử. Một lớp wrapper không tự động tạo ra liên kết lỏng: nếu nó chỉ chuyển tiếp mọi phương thức và kiểu SDK, ranh giới vẫn bị rò rỉ.

## 1. Vấn đề khi SDK lan vào mã nghiệp vụ

Giả sử ứng dụng cần thu tiền cho một đơn hàng. SDK của nhà cung cấp thanh toán có kiểu và API riêng:

~~~ts
import { VendorPayClient, VendorPayError } from "vendor-pay-sdk";

class CheckoutService {
  constructor(private readonly client: VendorPayClient) {}

  async pay(order: Order): Promise<void> {
    const response = await this.client.charges.create({
      amount: order.totalMinor,
      currency: order.currency.toLowerCase(),
      source_token: order.paymentToken,
      capture: true
    });

    if (response.status === "declined") {
      throw new VendorPayError("payment declined");
    }
  }
}
~~~

Ví dụ này có một số vấn đề:

- CheckoutService biết cấu trúc request và response của nhà cung cấp.
- Kiểu lỗi VendorPayError đi vào lớp nghiệp vụ.
- Quy tắc chuyển currency, capture và token được đặt cùng logic checkout.
- Nếu một module khác cũng cần thanh toán, nó có thể tự gọi SDK theo cách khác.
- Khi SDK đổi tên field hoặc kiểu dữ liệu, các consumer phải sửa.
- Khi muốn dùng nhà cung cấp khác, logic nghiệp vụ phải hiểu cả hai API.

Việc tiêm VendorPayClient qua constructor có ích cho kiểm thử, nhưng chưa đủ để đảo chiều phụ thuộc. CheckoutService vẫn phụ thuộc trực tiếp vào abstraction của bên thứ ba. Dependency injection chỉ quyết định cách cung cấp object; nó không tự quyết định abstraction nào thuộc quyền kiểm soát của ứng dụng.

## 2. Đặt hợp đồng theo nhu cầu của ứng dụng

Hãy bắt đầu từ câu hỏi: nghiệp vụ cần khả năng nào? Trong ví dụ thanh toán, Checkout cần yêu cầu authorize hoặc capture một khoản tiền và nhận kết quả có ý nghĩa nghiệp vụ.

Hợp đồng nên sử dụng kiểu dữ liệu do ứng dụng định nghĩa:

~~~ts
type Money = Readonly<{
  amountMinor: number;
  currency: string;
}>;

type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
  paymentMethodToken: string;
  idempotencyKey: string;
}>;

type PaymentResult =
  | Readonly<{
      status: "authorized";
      paymentId: string;
    }>
  | Readonly<{
      status: "declined";
      reason: "insufficient-funds" | "invalid-method" | "not-permitted";
    }>
  | Readonly<{
      status: "pending";
      paymentId: string;
    }>
  | Readonly<{
      status: "unknown";
      reference: string;
    }>;

interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}
~~~

Checkout phụ thuộc vào PaymentGateway:

~~~ts
class CheckoutService {
  constructor(private readonly payments: PaymentGateway) {}

  async checkout(order: Order, paymentMethodToken: string): Promise<void> {
    const result = await this.payments.authorize({
      orderId: order.id,
      amount: {
        amountMinor: order.totalMinor,
        currency: order.currency
      },
      paymentMethodToken,
      idempotencyKey: "order:" + order.id + ":authorize"
    });

    if (result.status === "declined") {
      throw new PaymentDeclinedError(result.reason);
    }

    if (result.status === "pending" || result.status === "unknown") {
      const reference =
        result.status === "pending" ? result.paymentId : result.reference;
      await order.markPaymentPending(reference);
      return;
    }

    await order.markPaymentAuthorized(result.paymentId);
  }
}
~~~

PaymentGateway mô tả năng lực mà ứng dụng cần, không sao chép nguyên API của VendorPay. Hợp đồng cũng không nhất thiết phải hỗ trợ mọi chức năng mà SDK có. Chỉ đưa vào những thao tác có consumer và ý nghĩa rõ ràng.

Nếu nghiệp vụ cần capture, refund hoặc truy vấn trạng thái, hãy thêm những khả năng đó theo nhu cầu thực tế. Tránh tạo một interface khổng lồ chỉ vì SDK cung cấp hàng trăm phương thức.

## 3. Adapter chuyển đổi giữa hai mô hình

Adapter triển khai PaymentGateway bằng SDK cụ thể. Đây là nơi duy nhất trong luồng nghiệp vụ cần biết kiểu VendorPayClient.

~~~ts
import { VendorPayClient } from "vendor-pay-sdk";

type VendorPayChargeRequest = {
  amount: number;
  currency: string;
  source_token: string;
  capture: boolean;
  metadata: { order_id: string };
  idempotency_key: string;
};

type VendorPayChargeResponse = {
  id: string;
  status: "authorized" | "declined" | "pending";
  decline_code?: string;
};

interface VendorPaySdkPort {
  charges: {
    create(
      request: VendorPayChargeRequest
    ): Promise<VendorPayChargeResponse>;
  };
}

class VendorPayAdapter implements PaymentGateway {
  constructor(private readonly client: VendorPaySdkPort) {}

  async authorize(request: PaymentRequest): Promise<PaymentResult> {
    try {
      const response = await this.client.charges.create({
        amount: request.amount.amountMinor,
        currency: request.amount.currency.toLowerCase(),
        source_token: request.paymentMethodToken,
        capture: false,
        metadata: { order_id: request.orderId },
        idempotency_key: request.idempotencyKey
      });

      if (response.status === "authorized") {
        return {
          status: "authorized",
          paymentId: response.id
        };
      }

      if (response.status === "declined") {
        return {
          status: "declined",
          reason: mapDeclineReason(response.decline_code)
        };
      }

      if (response.status === "pending") {
        return {
          status: "pending",
          paymentId: response.id
        };
      }

      throw new PaymentProviderProtocolError(
        "Provider returned an unsupported payment status"
      );
    } catch (error) {
      if (isVendorTimeoutError(error)) {
        return {
          status: "unknown",
          reference: request.idempotencyKey
        };
      }

      throw mapProviderError(error);
    }
  }
}
~~~

Adapter chịu trách nhiệm:

- Chuyển đổi tên field và định dạng dữ liệu.
- Ánh xạ đơn vị tiền, mã tiền tệ và quy tắc làm tròn.
- Chuyển response SDK thành kết quả của ứng dụng.
- Chuyển exception của SDK thành lỗi tích hợp có ý nghĩa.
- Áp dụng timeout, idempotency, telemetry hoặc retry theo chính sách.
- Cô lập chi tiết cấu hình và xác thực của nhà cung cấp.

Adapter không nên quyết định nghiệp vụ như đơn hàng nào được phép thanh toán, khách hàng có đủ điều kiện nhận ưu đãi hay đơn hàng nên chuyển trạng thái nào. Các quyết định đó thuộc application/domain service. Adapter chỉ thực hiện giao tiếp theo hợp đồng.

## 4. Giữ kiểu SDK ở phía ngoài ranh giới

Một dấu hiệu ranh giới bị rò rỉ là kiểu của SDK xuất hiện trong public API của module nghiệp vụ.

Ví dụ không nên:

~~~ts
interface PaymentGateway {
  authorize(
    request: VendorPayChargeRequest
  ): Promise<VendorPayChargeResponse>;
}
~~~

Dù có interface riêng, consumer vẫn phải import kiểu từ SDK. Khi thay nhà cung cấp, hợp đồng nội bộ cũng phải đổi.

Nên định nghĩa kiểu nội bộ:

~~~ts
interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}
~~~

Các kiểu sau nên ở lại bên ngoài ranh giới:
- Request/response class do SDK sinh ra.
- Exception class của nhà cung cấp.
- Enum trạng thái nội bộ của SDK.
- Pagination cursor hoặc callback payload riêng của SDK.
- Client, session, builder hoặc resource handle của SDK.

Không phải mọi kiểu thư viện đều cần được bọc. Các kiểu chuẩn, ổn định và không mang ngữ nghĩa riêng của nhà cung cấp như string, number, Date hoặc AbortSignal có thể dùng trực tiếp khi phù hợp. Điều cần tránh là để hợp đồng nghiệp vụ bị ràng buộc vào mô hình nội bộ của SDK.

## 5. Ánh xạ lỗi theo ý nghĩa mà ứng dụng cần

SDK thường có nhiều exception: lỗi xác thực, giới hạn tốc độ, lỗi mạng, lỗi đầu vào, lỗi từ chối nghiệp vụ, lỗi server hoặc lỗi giao thức. Nếu consumer phải bắt VendorPayError, VendorPayRateLimitError và VendorPayConnectionError, dependency đã vượt qua ranh giới.

Adapter nên chuyển chúng thành loại lỗi hoặc kết quả do ứng dụng định nghĩa:

~~~ts
class PaymentProviderUnavailableError extends Error {}
class PaymentProviderAuthenticationError extends Error {}
class PaymentProviderProtocolError extends Error {}

function mapProviderError(error: unknown): Error {
  if (isVendorAuthenticationError(error)) {
    return new PaymentProviderAuthenticationError(
      "Payment provider authentication failed"
    );
  }

  if (isVendorRateLimitError(error) || isVendorNetworkError(error)) {
    return new PaymentProviderUnavailableError(
      "Payment provider is temporarily unavailable"
    );
  }

  if (isVendorApiError(error)) {
    return new PaymentProviderProtocolError(
      "Payment provider returned an unexpected error"
    );
  }

  return new PaymentProviderProtocolError(
    "Unexpected payment integration failure"
  );
}
~~~

Các hàm isVendor... đại diện cho cách nhận diện lỗi cụ thể của SDK. Adapter cần dùng đúng API của phiên bản SDK đang cài đặt.

Ánh xạ lỗi cần giữ được thông tin phục vụ xử lý và chẩn đoán mà không làm lộ chi tiết nội bộ cho consumer. Có thể lưu nguyên nhân gốc trong cause hoặc metadata nội bộ, nhưng không đưa message chứa token, thông tin thẻ hoặc dữ liệu nhạy cảm vào response cho người dùng.

Không nên gom mọi lỗi thành một lỗi chung không phân biệt. Consumer có thể cần phân biệt:
- Từ chối nghiệp vụ: không retry tự động.
- Provider tạm thời không sẵn sàng: có thể retry theo chính sách.
- Cấu hình hoặc xác thực sai: cần cảnh báo và sửa cấu hình.
- Request không hợp lệ: cần sửa dữ liệu hoặc logic gọi.
- Kết quả chưa xác định: cần tra cứu trạng thái trước khi gửi lại.

## 6. Phân định lỗi provider và lỗi nghiệp vụ

Một response từ chối thanh toán không giống lỗi mạng. Từ chối là kết quả nghiệp vụ đã được provider trả về; lỗi mạng có thể khiến ứng dụng không biết provider đã xử lý yêu cầu hay chưa.

Ví dụ:

| Tình huống | Ý nghĩa | Xử lý điển hình |
|---|---|---|
| Thẻ bị từ chối | Provider đã đưa ra kết quả từ chối | Trả kết quả declined, không retry mù |
| Token không hợp lệ | Dữ liệu hoặc trạng thái payment method không hợp lệ | Yêu cầu nguồn hợp lệ |
| HTTP 429 | Provider giới hạn tốc độ | Tôn trọng Retry-After hoặc backoff có giới hạn |
| Timeout sau khi gửi request | Kết quả có thể chưa xác định | Tra cứu theo idempotency key hoặc payment reference |
| HTTP 5xx | Provider có thể gặp lỗi tạm thời | Retry chỉ khi thao tác và hợp đồng cho phép |
| Credential hết hạn | Cấu hình xác thực không hợp lệ | Cảnh báo vận hành, không retry vô hạn |

Adapter không nên biến timeout thành declined. Nếu ứng dụng đánh dấu đơn hàng thất bại trong khi provider đã capture tiền, trạng thái hai hệ thống sẽ không nhất quán. Hợp đồng cần có cách biểu đạt pending hoặc unknown khi không thể xác định kết quả.

## 7. Đặt cấu hình, credential và khởi tạo SDK ở composition root

Mã nghiệp vụ không nên tự tạo SDK client hoặc đọc secret từ environment. Composition root là nơi lắp ráp implementation cụ thể:

~~~ts
const vendorClient = new VendorPayClient({
  apiKey: config.paymentApiKey,
  timeoutMs: config.paymentTimeoutMs
});

const paymentGateway: PaymentGateway =
  new VendorPayAdapter(vendorClient);

const checkout = new CheckoutService(paymentGateway);
~~~

Trong ví dụ, VendorPayClient cần đáp ứng hình dạng hẹp của VendorPaySdkPort. Nếu kiểu hoặc chữ ký SDK thực tế không tương thích trực tiếp, composition root có thể tạo một façade rất mỏng để chuyển lời gọi sang port này. Tránh ép kiểu SDK sang any hoặc phân tán type cast qua các consumer.

Composition root có trách nhiệm:
- Đọc và xác thực cấu hình.
- Lấy credential từ secret manager hoặc cấu hình runtime phù hợp.
- Khởi tạo client đúng phiên bản và endpoint.
- Chọn adapter theo môi trường hoặc nhà cung cấp.
- Cung cấp dependency cho application service.
- Quản lý vòng đời client nếu SDK có connection pool, worker hoặc background task.

Không truyền secret qua domain object hoặc log. Không để mỗi use case tự tạo một client với timeout, retry và credential khác nhau nếu chính sách cần thống nhất.

Nếu SDK có phương thức close hoặc dispose, composition root cần sở hữu vòng đời client và gọi cleanup khi ứng dụng shutdown. Một request handler thường không nên đóng client dùng chung sau mỗi request.

## 8. Giữ adapter nhỏ và có cohesion

Một adapter có trách nhiệm rõ ràng thường đại diện cho một capability hoặc một ranh giới tích hợp. Ví dụ:
- PaymentGateway cho authorize, capture và refund.
- EmailSender cho gửi thông báo theo template hoặc nội dung ứng dụng.
- ObjectStorage cho upload, download và xóa object.
- SearchIndex cho lập chỉ mục và truy vấn theo hợp đồng tìm kiếm.

Không nên tạo một ThirdPartySdkWrapper chứa mọi phương thức của SDK rồi đưa cho toàn bộ ứng dụng. Kiểu wrapper đó thường chỉ đổi tên client, nhưng vẫn để consumer phụ thuộc vào cách nhà cung cấp tổ chức API.

Cũng không nên chia adapter thành quá nhiều lớp một phương thức nếu chúng không tạo ra ranh giới hoặc chính sách riêng. Hãy nhóm các thao tác có cùng owner, vòng đời và lý do thay đổi.

Một cách tổ chức có thể là:

~~~text
application/
  checkout/
    CheckoutService.ts
    PaymentGateway.ts

infrastructure/
  payment/
    VendorPayAdapter.ts
    VendorPayErrorMapper.ts
    VendorPayConfiguration.ts

composition/
  createApplication.ts
~~~

Application định nghĩa port. Infrastructure triển khai port bằng SDK. Composition root kết nối hai phía. Domain và application không import module vendor SDK.

## 9. Tránh biến adapter thành nơi chứa nghiệp vụ

Adapter có thể cần chuyển đổi và áp dụng chính sách giao tiếp, nhưng không nên chứa quyết định nghiệp vụ của ứng dụng.

Ví dụ, adapter không nên:
- Tự quyết định đơn hàng nào đủ điều kiện thanh toán.
- Tự tính giá cuối cùng hoặc áp dụng coupon.
- Tự chuyển đơn sang trạng thái fulfilled.
- Tự quyết định hoàn tiền dựa trên chính sách chăm sóc khách hàng.
- Gọi thêm nhiều service nghiệp vụ mà không có hợp đồng điều phối rõ.

Các quyết định này thuộc application service hoặc domain service. Adapter chỉ dịch yêu cầu đã được quyết định sang giao thức của provider và trả kết quả về.

Nếu adapter phải biết quá nhiều về đơn hàng, khách hàng, khuyến mãi và vận chuyển, có thể ranh giới đang đặt sai hoặc một use case đang bị nhồi vào lớp tích hợp.

## 10. Xử lý retry, timeout và idempotency tại ranh giới

SDK có thể cung cấp retry mặc định. Nếu ứng dụng cũng retry ở HTTP client, adapter và application service, số lần thử có thể nhân lên ngoài dự kiến.

Ví dụ, ba tầng mỗi tầng thử lại ba lần có thể tạo nhiều lần gọi hơn mong đợi. Với thao tác có tác dụng phụ như thanh toán, retry không có idempotency còn có thể tạo giao dịch trùng.

Hãy xác định một nơi sở hữu chính sách retry cho từng loại thao tác:
- Timeout được tính từ đâu và giới hạn tổng thời gian bao lâu?
- Những mã lỗi nào được retry?
- Có tôn trọng Retry-After không?
- Backoff và jitter được áp dụng thế nào?
- Idempotency key được tạo ở đâu và giữ ổn định qua các lần retry ra sao?
- Khi kết quả chưa xác định, làm thế nào tra cứu trạng thái trước khi gửi lại?

Ví dụ hợp đồng yêu cầu idempotency key:

~~~ts
type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
  paymentMethodToken: string;
  idempotencyKey: string;
}>;
~~~

Key nên được tạo từ định danh nghiệp vụ ổn định, không tạo giá trị ngẫu nhiên mới cho mỗi lần retry. Provider cần bảo đảm semantics idempotency theo tài liệu của họ; adapter không thể tự tạo bảo đảm đó nếu provider không hỗ trợ.

## 11. Quản lý pagination, streaming và callback của SDK

SDK có thể trả về cursor, async iterator, stream hoặc callback. Không nên để mọi consumer phải hiểu chi tiết đó nếu ứng dụng chỉ cần một hợp đồng khác.

Ví dụ SDK dùng cursor riêng:

~~~ts
const page = await vendorClient.events.list({
  after: cursor,
  limit: 100
});
~~~

Adapter có thể ánh xạ sang kiểu ứng dụng:

~~~ts
type Page<T> = Readonly<{
  items: readonly T[];
  nextCursor: string | null;
}>;

interface PaymentHistoryQueries {
  listPayments(
    customerId: string,
    cursor: string | null,
    pageSize: number
  ): Promise<Page<PaymentSummary>>;
}
~~~

Nếu cursor chỉ có ý nghĩa với provider hiện tại, cần coi nó là token opaque. Consumer không được tự phân tích hoặc tạo cursor. Khi thay provider, adapter có thể dùng một mapping hoặc token riêng mà không đổi hợp đồng.

Với webhook hoặc callback:
- Xác thực chữ ký tại biên tích hợp.
- Chuyển payload SDK/provider thành event nội bộ.
- Kiểm tra event ID và idempotency.
- Không đưa nguyên object provider vào domain event.
- Giữ metadata cần thiết để truy vết và xử lý sự kiện đến trễ.

Nếu ứng dụng cần stream liên tục, hãy công bố abstraction có semantics rõ về cancellation, backpressure và ownership của stream. Việc chỉ bọc tên hàm mà không quy định vòng đời stream chưa đủ.

## 12. Kiểm thử adapter ở đúng ranh giới

Có nhiều loại kiểm thử khác nhau:

**Unit test của application service:** dùng fake PaymentGateway để kiểm tra logic nghiệp vụ mà không cần SDK hoặc mạng.

~~~ts
class FakePaymentGateway implements PaymentGateway {
  async authorize(request: PaymentRequest): Promise<PaymentResult> {
    return {
      status: "authorized",
      paymentId: "pay-test-1"
    };
  }
}
~~~

**Unit test của adapter:** dùng fake hoặc mock SDK client để kiểm tra ánh xạ request, response, exception và chính sách timeout. Những test này xác nhận adapter dịch đúng giữa hai mô hình.

**Contract test:** xác nhận adapter đáp ứng hợp đồng PaymentGateway mà consumer mong đợi, bao gồm kết quả từ chối, lỗi provider và trạng thái chưa xác định.

**Integration test với sandbox:** kiểm tra cấu hình, credential, serialization, webhook và hành vi thật của phiên bản SDK/provider. Chạy có kiểm soát vì sandbox có thể giới hạn tốc độ hoặc có dữ liệu thử nghiệm riêng.

**Compatibility test khi nâng SDK:** xác nhận adapter vẫn biên dịch và hành xử đúng khi nâng phiên bản thư viện. Nên đọc release notes và kiểm tra các thay đổi API, error model, timeout, retry và default configuration.

Không cần test mọi chi tiết nội bộ của SDK. Hãy tập trung vào những cam kết mà adapter sử dụng và chuyển tiếp.

## 13. Ví dụ test ánh xạ request và lỗi

Một fake client có thể ghi nhận request đã gửi:

~~~ts
class FakeVendorClient implements VendorPaySdkPort {
  lastRequest?: Record<string, unknown>;

  charges = {
    create: async (request: VendorPayChargeRequest): Promise<VendorPayChargeResponse> => {
      this.lastRequest = request;
      return {
        id: "charge-123",
        status: "authorized"
      };
    }
  };
}
~~~

Adapter test:

~~~ts
it("maps the application payment request to provider fields", async () => {
  const client = new FakeVendorClient();
  const adapter = new VendorPayAdapter(client);

  const result = await adapter.authorize({
    orderId: "order-42",
    amount: { amountMinor: 2500, currency: "USD" },
    paymentMethodToken: "token-test",
    idempotencyKey: "order:42:authorize"
  });

  expect(client.lastRequest).toMatchObject({
    amount: 2500,
    currency: "usd",
    source_token: "token-test",
    capture: false
  });

  expect(result).toEqual({
    status: "authorized",
    paymentId: "charge-123"
  });
});
~~~

Trong dự án thực tế, nên định nghĩa một port nhỏ cho phần SDK được adapter sử dụng để tránh ép kiểu. Test cần xác nhận cả mapping lỗi: lỗi rate limit thành provider unavailable, lỗi xác thực thành authentication failure và lỗi từ chối thành kết quả nghiệp vụ declined nếu provider trả một kết quả từ chối hợp lệ.

## 14. Nâng phiên bản SDK mà không lan thay đổi

Khi nâng SDK, hãy coi adapter là điểm tập trung kiểm tra:

1. Đọc release notes và danh sách thay đổi phá vỡ.
2. Cập nhật package và lockfile theo quy trình dependency của dự án.
3. Sửa riêng adapter nếu tên phương thức, request hoặc response thay đổi.
4. Xem lại ánh xạ lỗi và default behavior.
5. Chạy adapter tests, contract tests và integration tests cần thiết.
6. Kiểm tra timeout, retry, TLS, webhook và cấu hình xác thực.
7. Phát hành ứng dụng theo quy trình bình thường.

Nếu kiểu SDK chỉ xuất hiện trong adapter, phạm vi thay đổi thường nhỏ. Nếu kiểu đó xuất hiện trong controller, domain model, repository và test nghiệp vụ, thay đổi SDK sẽ lan ra nhiều nơi.

Không nên giữ một adapter quá cũ chỉ để tránh nâng version. SDK cũ có thể thiếu sửa lỗi, hỗ trợ runtime hoặc cập nhật bảo mật. Ranh giới tốt giúp nâng cấp có kiểm soát, không phải trì hoãn vô hạn.

## 15. Khi nào không cần bọc SDK?

Không phải thư viện nào cũng cần một lớp adapter riêng. Một abstraction không tạo giá trị có thể làm code dài hơn mà không giảm coupling.

Có thể không cần bọc khi:
- Thư viện là dependency nền tảng rất ổn định và không mang mô hình nhà cung cấp.
- Chỉ một module nhỏ sử dụng và không có nhu cầu thay thế hoặc cô lập.
- API thư viện đã chính là abstraction phù hợp với ứng dụng.
- Một wrapper chỉ chuyển tiếp từng phương thức mà không ánh xạ, kiểm soát hoặc tạo hợp đồng có ý nghĩa.

Nên cân nhắc bọc khi:
- SDK thuộc một nhà cung cấp cụ thể và có khả năng thay thế.
- Nhiều module cùng sử dụng SDK.
- SDK có kiểu dữ liệu hoặc exception lan vào domain/application.
- Có quy tắc chuyển đổi, retry, timeout, credential hoặc observability cần thống nhất.
- SDK có vòng đời tài nguyên phức tạp.
- Việc nâng phiên bản thường xuyên gây thay đổi diện rộng.
- Cần fake dependency để kiểm thử nghiệp vụ độc lập.

Quyết định nên dựa trên chi phí thay đổi và trách nhiệm thực tế. Đừng tạo interface chỉ vì muốn mọi class đều có interface; hãy tạo hợp đồng khi nó bảo vệ một ranh giới hoặc thể hiện một nhu cầu cộng tác ổn định.

## 16. Những dấu hiệu wrapper đang thất bại

Một wrapper có thể tồn tại nhưng vẫn không giảm coupling.

| Dấu hiệu | Vì sao là vấn đề | Cách cải thiện |
|---|---|---|
| Trả nguyên response SDK | Consumer phụ thuộc schema provider | Map sang DTO nội bộ |
| Ném nguyên exception SDK | Consumer phải import và bắt kiểu vendor | Ánh xạ lỗi theo semantics |
| Public interface có kiểu SDK | Dependency đã lọt qua port | Định nghĩa kiểu theo nhu cầu ứng dụng |
| Wrapper có mọi phương thức của SDK | Chỉ đổi tên client, không có cohesion | Chia theo capability/use case |
| Adapter chứa quy tắc nghiệp vụ | Trộn dịch giao thức với quyết định domain | Chuyển quyết định về application/domain |
| Mỗi module tự khởi tạo client | Cấu hình và lifecycle không nhất quán | Khởi tạo tại composition root |
| Retry ở nhiều tầng | Gọi lặp ngoài dự kiến | Chỉ định owner của retry policy |
| Test chỉ mock adapter | Không kiểm tra mapping SDK | Test adapter và integration tại biên |
| Wrapper che giấu lỗi quan trọng | Consumer không thể quyết định đúng | Công bố kết quả và lỗi có ý nghĩa |
| Consumer phân tích cursor/token provider | Chi tiết provider vẫn rò ra ngoài | Xem token là opaque |

## 17. Quy trình đưa SDK vào một ranh giới có trách nhiệm

Khi tích hợp một SDK mới hoặc refactor tích hợp hiện tại, hãy làm theo trình tự:

1. **Xác định capability:** ứng dụng thực sự cần gửi email, lưu tệp, thanh toán hay tìm kiếm bằng thao tác nào?
2. **Xác định consumer:** module nào cần năng lực và những kết quả nào ảnh hưởng quyết định của họ?
3. **Thiết kế port nội bộ:** đặt interface và DTO trong application/domain theo ngôn ngữ của ứng dụng.
4. **Xác định ownership:** adapter sở hữu client, credential, timeout và vòng đời SDK đến đâu?
5. **Viết mapping:** chuyển request, response, lỗi, pagination và callback.
6. **Chọn chính sách tích hợp:** timeout, retry, idempotency, rate limit và telemetry.
7. **Lắp ráp tại composition root:** inject adapter vào application service.
8. **Kiểm thử:** fake port cho nghiệp vụ, test adapter mapping, contract test và sandbox integration.
9. **Kiểm tra dependency direction:** domain/application không import package SDK.
10. **Quản lý nâng cấp:** theo dõi version, release notes và compatibility tests.

Khi thay nhà cung cấp, triển khai adapter mới cho cùng port, chạy contract suite và chuyển cấu hình ở composition root. Consumer có thể giữ nguyên nếu semantics của hợp đồng thực sự tương đương. Nếu nhà cung cấp mới không hỗ trợ một capability hoặc có semantics khác, cần xử lý khác biệt đó một cách rõ ràng thay vì giả vờ hai API giống nhau.

## 18. Checklist review

Trước khi chấp nhận một tích hợp SDK, hãy hỏi:

- [ ] Hợp đồng có mô tả capability mà ứng dụng cần bằng kiểu nội bộ không?
- [ ] Public API có tránh kiểu request/response/exception của SDK không?
- [ ] Adapter có chịu trách nhiệm mapping dữ liệu và lỗi không?
- [ ] Consumer có phụ thuộc vào tên field, enum hoặc pagination token của provider không?
- [ ] Quyết định nghiệp vụ có nằm ngoài adapter không?
- [ ] Client, credential và lifecycle được khởi tạo tại một composition root rõ ràng không?
- [ ] Timeout, retry, idempotency và rate limit có một owner chính sách không?
- [ ] Kết quả chưa xác định và lỗi provider có được phân biệt không?
- [ ] Callback/webhook có xác thực, idempotency và mapping sang event nội bộ không?
- [ ] Adapter có test cho request mapping, response mapping và error mapping không?
- [ ] Có contract hoặc integration test với sandbox khi cần không?
- [ ] Nâng SDK có thể giới hạn thay đổi ở adapter và composition root không?
- [ ] Wrapper có thực sự bảo vệ ranh giới hay chỉ chuyển tiếp mọi phương thức của SDK?

## Kết luận

Bọc SDK bên thứ ba hiệu quả khi ứng dụng định nghĩa một port nhỏ theo nhu cầu của mình, còn adapter chịu trách nhiệm chuyển đổi giao thức, dữ liệu, lỗi và chính sách tích hợp. Kiểu SDK, exception, cursor và client không nên lan vào domain hoặc application. Composition root sở hữu việc khởi tạo, cấu hình và vòng đời client; application service sở hữu quyết định nghiệp vụ; adapter sở hữu chi tiết giao tiếp với provider. Kiểm thử cả consumer contract và mapping ở adapter giúp phát hiện thay đổi khi nâng SDK. Một wrapper chỉ chuyển tiếp API không tạo ra ranh giới hữu ích: hãy giữ hợp đồng có cohesion, ngữ nghĩa rõ và đúng phạm vi trách nhiệm để thay đổi nhà cung cấp hoặc phiên bản không kéo theo sửa đổi dây chuyền.
