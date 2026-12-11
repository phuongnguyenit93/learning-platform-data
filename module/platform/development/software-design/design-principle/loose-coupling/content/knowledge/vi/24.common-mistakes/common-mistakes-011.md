# Mock toàn bộ phụ thuộc và bỏ qua kiểm thử hợp đồng thực

Mock giúp kiểm soát một collaborator trong unit test, nhưng mock toàn bộ dependency không chứng minh các thành phần thật sự có thể cộng tác đúng. Một test có thể pass vì mock trả đúng dữ liệu mà test mong đợi, trong khi adapter thật gửi sai HTTP path, serialize sai field, diễn giải nhầm lỗi, dùng sai transaction boundary hoặc không tương thích với provider.

Trong thiết kế liên kết lỏng, các thành phần cộng tác qua hợp đồng rõ ràng. Hợp đồng đó bao gồm cấu trúc dữ liệu, ý nghĩa nghiệp vụ, điều kiện lỗi, thứ tự và thời điểm tương tác, cùng các cam kết như idempotency hoặc consistency nếu có. Unit test với mock kiểm tra cách một thành phần sử dụng hợp đồng; contract test và integration test kiểm tra implementation ở hai phía có thực sự tuân thủ hợp đồng đó hay không.

Sai lầm cần tránh là dùng mock như bằng chứng duy nhất cho mọi ranh giới. Cần chọn đúng loại test: test logic thuần không cần mock, unit test có thể thay thế dependency để kiểm tra nhánh hành vi, contract test xác minh producer/consumer cùng hiểu một contract, còn integration test kiểm tra adapter và hạ tầng thật. Mỗi lớp test trả lời một câu hỏi khác nhau.

Bài học này giải thích giới hạn của mock-only testing, cách xác định hợp đồng cộng tác, cách thiết kế consumer/provider contract test, kiểm thử adapter với dependency thật phù hợp và xây một chiến lược test cân bằng để giảm coupling mà vẫn phát hiện lỗi tích hợp.

## 1. Mock-only testing tạo ra cảm giác an toàn giả

### 1.1. Mock xác nhận kỳ vọng của test, không xác nhận implementation thật

Giả sử Checkout gọi một port:

~~~ts
interface PaymentGateway {
  authorize(input: {
    orderId: string;
    amountMinorUnits: number;
    idempotencyKey: string;
  }): Promise<{
    transactionId: string;
    status: "AUTHORIZED" | "DECLINED";
  }>;
}
~~~

Unit test có thể mock port và trả về kết quả thành công:

~~~ts
const payment: PaymentGateway = {
  authorize: vi.fn().mockResolvedValue({
    transactionId: "txn-42",
    status: "AUTHORIZED",
  }),
};

const result = await checkout.execute(order);

expect(result.status).toBe("CONFIRMED");
~~~

Test này có thể chứng minh Checkout xử lý đúng một kết quả AUTHORIZED. Nó không chứng minh PaymentAdapter:

- Gửi đúng endpoint và HTTP method.
- Đặt amount theo đơn vị minor units.
- Truyền idempotency key vào đúng header.
- Parse đúng response field.
- Ánh xạ trạng thái provider sang trạng thái nội bộ.
- Phân loại timeout, rate limit và decline chính xác.
- Có thể hoạt động với phiên bản API provider đang dùng.

Nếu adapter gửi amount thay vì amount_minor, mock của Checkout vẫn pass vì adapter không tham gia test.

### 1.2. Mock có thể tái tạo chính giả định sai

Khi test và production code cùng dựa vào một giả định sai, test có thể xanh nhưng hệ thống vẫn lỗi.

Ví dụ:

- Production code mong response có transaction_id.
- Mock cũng trả transaction_id.
- Provider thật trả id.
- Adapter không có contract test để phát hiện mapping sai.

Mock không độc lập với giả định của người viết test. Nếu test double được viết theo cùng cách hiểu sai như implementation, hai bên có thể cùng nhất quán nhưng không tương thích với hệ thống thật.

### 1.3. Mock tất cả dependency làm mất bằng chứng về ranh giới

Một test tạo mock cho repository, HTTP client, serializer, message publisher và database transaction có thể kiểm tra luồng điều phối, nhưng không xác nhận bất kỳ adapter nào thực hiện đúng giao thức.

Ranh giới quan trọng nhất thường là nơi hai implementation độc lập phải hiểu cùng một contract:

- Application và persistence adapter.
- Consumer và HTTP provider.
- Producer và message consumer.
- Application và payment/email/cloud provider.
- Module này và public API của module khác.

Nếu test chỉ thay thế cả hai phía bằng mock, contract thực tế chưa được kiểm tra.

### 1.4. Dấu hiệu chiến lược test đang quá phụ thuộc mock

| Dấu hiệu | Rủi ro |
|---|---|
| Mọi test đều mock repository và client | Không có bằng chứng mapping hoặc truy vấn thật hoạt động |
| Adapter chỉ được test bằng mock HTTP client | Request/response thực tế có thể sai |
| Consumer mock producer nội bộ | Không kiểm tra contract giữa hai service |
| Test chỉ xác minh số lần gọi method | Có thể bỏ sót semantics và payload sai |
| Mock trả object giống domain model, không giống wire format | Lỗi serialization bị che giấu |
| Không có test chạy với database/broker thực hoặc test container | Transaction, schema và delivery semantics chưa được xác minh |
| Provider đổi schema nhưng consumer test vẫn pass | Contract verification không được tích hợp vào quy trình |
| Test phải cập nhật mock mỗi khi implementation đổi | Test có thể đang khóa vào chi tiết nội bộ |

Mock nhiều không tự động là sai. Câu hỏi là test có bằng chứng ở đúng ranh giới mà nó tuyên bố bảo vệ hay không.

## 2. Phân biệt các loại kiểm thử

### 2.1. Unit test

Unit test kiểm tra một đơn vị logic trong phạm vi nhỏ, thường cô lập các dependency có thể thay thế.

Phù hợp để kiểm tra:

- Quy tắc nghiệp vụ.
- Validation và state transition.
- Cách use case phản ứng với kết quả thành công hoặc lỗi.
- Quyết định retry/fallback ở application boundary.
- Các nhánh hiếm khó tái hiện với hệ thống thật.

Unit test không nên cố chứng minh database, HTTP provider hoặc broker thật hoạt động nếu các dependency đó đã bị thay bằng mock.

### 2.2. Integration test

Integration test kiểm tra nhiều thành phần thật cùng hoạt động tại một ranh giới:

- Repository với database.
- HTTP adapter với test server.
- Message publisher/consumer với broker.
- Serializer với schema và payload.
- Application với adapter được cấu hình trong composition root.

Integration test có thể dùng test container hoặc dịch vụ test cô lập. Mục tiêu là kiểm tra kết nối, mapping, transaction, serialization và semantics thực tế của integration.

### 2.3. Contract test

Contract test xác minh hai phía tuân thủ một hợp đồng đã công bố.

Một contract có thể mô tả:

- Request method, path, headers và body.
- Response status, schema và semantics.
- Message topic, envelope, key và payload.
- Field bắt buộc, optional và quy tắc tương thích.
- Error code và cách phân loại lỗi.
- Idempotency, ordering hoặc acknowledgement semantics nếu có.

Contract test không nhất thiết phải khởi động toàn bộ hệ thống. Nó tập trung vào hợp đồng giữa consumer và provider, hoặc giữa adapter và giao thức mà adapter triển khai.

### 2.4. End-to-end test

End-to-end test kiểm tra một luồng người dùng hoặc nghiệp vụ xuyên qua nhiều lớp của hệ thống đã tích hợp.

Nó hữu ích cho một số luồng quan trọng, nhưng thường chậm và khó chẩn đoán hơn unit, contract và integration test. Không nên dùng E2E để thay mọi test ở tầng thấp.

### 2.5. Bảng chọn loại test theo câu hỏi

| Câu hỏi cần trả lời | Loại test phù hợp |
|---|---|
| Quy tắc tính tổng có đúng không? | Unit test, thường không cần mock |
| Use case xử lý payment decline thế nào? | Unit test với stub/mock cho port |
| Adapter tạo HTTP request đúng không? | Adapter contract/integration test |
| Consumer có gửi request mà provider hỗ trợ không? | Consumer-driven contract test |
| Provider có còn đáp ứng contract consumer đang dùng không? | Provider contract verification |
| SQL, transaction và mapping có đúng không? | Integration test với database |
| Message có được serialize và nhận đúng schema không? | Contract test và broker integration test |
| Luồng đặt hàng chính có hoạt động xuyên hệ thống không? | Một số E2E test có chọn lọc |

## 3. Xác định hợp đồng cần kiểm thử

### 3.1. Contract không chỉ là kiểu dữ liệu

Hai phía có thể cùng dùng một TypeScript interface nhưng vẫn không tương thích khi chạy thực tế. Interface compile-time không quy định toàn bộ giao thức.

Một HTTP contract cần xem xét:

- Method và path.
- Query parameter và header.
- Authentication scope.
- Request/response body.
- Status code.
- Content type và encoding.
- Timeout và retry semantics.
- Error response.
- Pagination, sorting và filtering.
- Versioning và backward compatibility.

Một event contract cần xem xét:

- Event name/type và version.
- Event ID và correlation/causation ID.
- Producer identity.
- Payload schema và field semantics.
- Partition key hoặc ordering assumptions.
- Delivery/acknowledgement semantics.
- Duplicate handling và idempotency.
- Retry, dead-letter và replay behavior.

### 3.2. Kiểm thử semantics, không chỉ schema

Hai response có thể cùng schema nhưng khác ý nghĩa.

Ví dụ, status: ACCEPTED có thể nghĩa là:

- Provider đã nhận request.
- Giao dịch đã được authorize.
- Giao dịch đã được capture.
- Công việc đã được xếp vào queue.

Nếu consumer hiểu ACCEPTED là COMPLETED trong khi provider chỉ xác nhận tiếp nhận, hợp đồng đã bị hiểu sai dù schema hợp lệ.

Contract cần định nghĩa ý nghĩa trạng thái và thời điểm nào consumer có thể coi một thao tác hoàn tất.

### 3.3. Phân loại lỗi là một phần của contract

Ví dụ với payment:

| Provider result | Ý nghĩa nội bộ có thể dùng | Hành vi |
|---|---|---|
| Approved | Đã authorize | Tiếp tục workflow |
| Declined | Bị từ chối nghiệp vụ | Không retry tự động như lỗi mạng |
| Timeout | Chưa biết provider đã xử lý chưa | Đối soát hoặc retry idempotent |
| Rate limited | Bị giới hạn tạm thời | Backoff theo policy |
| Unauthorized | Credential hoặc quyền không hợp lệ | Báo lỗi cấu hình/bảo mật |
| Invalid request | Request vi phạm contract | Sửa mapping/input, không retry mù |

Mock có thể tạo từng lỗi để kiểm tra application behavior. Contract/integration test cần xác minh adapter ánh xạ response thật hoặc fixture chính thức sang đúng loại lỗi nội bộ.

### 3.4. Xác định owner của contract

Contract cần có owner:

- Producer sở hữu schema hoặc API mà nó công bố.
- Consumer sở hữu nhu cầu và cách sử dụng.
- Adapter owner chịu trách nhiệm ánh xạ giao thức bên ngoài sang port nội bộ.
- Platform/API governance có thể quản lý quy tắc versioning chung.

Không để contract chỉ tồn tại trong mock của một test mà không có nguồn sự thật được review và version hóa.

## 4. Consumer-driven contract testing

### 4.1. Consumer mô tả cách nó sử dụng provider

Consumer-driven contract testing bắt đầu từ nhu cầu thực tế của consumer. Consumer ghi lại các request và response mà nó cần, rồi provider xác minh rằng implementation hiện tại đáp ứng các tương tác đó.

Ví dụ, Checkout chỉ cần lấy trạng thái authorization:

~~~ts
type AuthorizationResponse = {
  transactionId: string;
  status: "AUTHORIZED" | "DECLINED";
};

interface PaymentProviderClient {
  getAuthorization(
    transactionId: string,
  ): Promise<AuthorizationResponse>;
}
~~~

Contract nên mô tả request cụ thể và response tối thiểu mà Checkout cần. Không cần yêu cầu provider trả toàn bộ object nội bộ nếu consumer chỉ sử dụng hai field.

### 4.2. Ví dụ contract dạng request/response

Một mô tả contract đơn giản có thể trông như sau:

~~~json
{
  "consumer": "checkout-service",
  "provider": "payment-service",
  "interaction": {
    "description": "Read authorization status",
    "request": {
      "method": "GET",
      "path": "/authorizations/txn-42"
    },
    "response": {
      "status": 200,
      "body": {
        "transactionId": "txn-42",
        "status": "AUTHORIZED"
      }
    }
  }
}
~~~

Đây là ví dụ minh họa cấu trúc contract, không phải định dạng bắt buộc của mọi framework. Contract thật cần quy định matcher phù hợp cho giá trị động, field optional và dữ liệu không liên quan.

### 4.3. Provider verification

Provider chạy contract verification với implementation của chính nó. Test cần xác nhận:

- Request được định tuyến đúng.
- Response status và schema đáp ứng contract.
- Field có đúng semantics.
- Provider state hoặc dữ liệu fixture được chuẩn bị đúng.
- Error interaction được hỗ trợ như đã công bố.

Provider verification không nên chỉ chạy trên một mock provider được tạo từ chính contract mà không kiểm tra implementation thật. Nếu cả consumer và provider test đều dùng cùng một stub, hai phía có thể cùng pass mà server thật vẫn sai.

### 4.4. Quản lý nhiều consumer

Một provider có thể phục vụ nhiều consumer với nhu cầu khác nhau. Contract repository hoặc broker có thể lưu nhiều consumer contract và version.

Provider cần biết:

- Consumer nào đang sử dụng contract.
- Phiên bản consumer đang chạy hoặc được hỗ trợ.
- Contract nào là current và contract nào đã deprecated.
- Thay đổi nào có thể phá consumer cũ.
- Khi nào có thể bỏ contract cũ.

Không nên giữ contract cũ vô thời hạn nếu không còn consumer, nhưng cũng không xóa chỉ vì consumer mới đã được deploy ở một môi trường.

### 4.5. Khi nào consumer-driven contract phù hợp?

Phù hợp khi:

- Nhiều team phát triển producer và consumer độc lập.
- API/event contract được thay đổi thường xuyên.
- Consumer chỉ dùng một phần của provider API.
- Cần xác minh backward compatibility trước release.
- E2E test toàn bộ hệ thống quá chậm hoặc không ổn định.

Không thay thế integration test cho behavior nội bộ của provider hoặc các semantics cần database/broker thật.

## 5. Provider-owned contract và schema-first testing

### 5.1. Provider công bố schema hoặc API specification

Một số hệ thống dùng OpenAPI cho HTTP API, AsyncAPI hoặc schema registry cho message/event. Provider công bố contract và consumer sinh client, validate payload hoặc chạy compatibility check.

Ví dụ một phần OpenAPI schema:

~~~yaml
paths:
  /authorizations/{transactionId}:
    get:
      operationId: getAuthorization
      parameters:
        - name: transactionId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Authorization status
          content:
            application/json:
              schema:
                type: object
                required:
                  - transactionId
                  - status
                properties:
                  transactionId:
                    type: string
                  status:
                    type: string
                    enum:
                      - AUTHORIZED
                      - DECLINED
~~~

Schema-first giúp provider có nguồn contract được review và consumer có thể kiểm tra request/response. Tuy nhiên, schema không mô tả đầy đủ mọi business semantics, timeout, idempotency hoặc consistency guarantee. Cần tài liệu hóa và test thêm những phần đó.

### 5.2. Compatibility check

Khi schema thay đổi, kiểm tra:

- Có field bắt buộc mới khiến consumer cũ không gửi được không?
- Có field bị xóa hoặc đổi kiểu không?
- Có enum value mới mà consumer cũ không xử lý không?
- Có status code mới hoặc thay đổi error semantics không?
- Có đổi default, unit hoặc timezone không?
- Có đổi pagination hoặc ordering không?

Một thay đổi có thể tương thích về cấu trúc nhưng phá hành vi. Ví dụ, field amount vẫn là number nhưng đổi đơn vị từ minor units sang major units là breaking semantic change.

### 5.3. Tương thích theo hướng tiến và lùi

Trong giai đoạn rollout, có thể tồn tại:

- Producer mới với consumer cũ.
- Producer cũ với consumer mới.
- Hai phiên bản producer/consumer chạy song song.
- Consumer rollback sau khi producer đã nâng cấp.

Cần xác định tổ hợp nào được hỗ trợ trong compatibility window. Không giả định producer và consumer luôn được deploy cùng lúc.

## 6. Kiểm thử adapter thay vì mock implementation của adapter

### 6.1. Test HTTP adapter với test server

Một HTTP adapter nên được kiểm thử qua request thực tế đến một test server hoặc mock server ở network boundary. Test cần quan sát request đã gửi và trả response theo giao thức.

Ví dụ với một test server giả lập:

~~~ts
it("maps authorization request and response", async () => {
  const server = createTestHttpServer({
    method: "POST",
    path: "/v1/authorizations",
    expectedHeaders: {
      "Idempotency-Key": "order-42",
    },
    response: {
      status: 200,
      body: {
        id: "txn-42",
        state: "approved",
      },
    },
  });

  const adapter = new HttpPaymentAdapter(server.baseUrl);

  const result = await adapter.authorize({
    orderId: "order-42",
    amountMinorUnits: 12500,
    idempotencyKey: "order-42",
  });

  expect(server.lastRequest.body).toEqual({
    order_id: "order-42",
    amount_minor: 12500,
  });

  expect(result).toEqual({
    transactionId: "txn-42",
    status: "AUTHORIZED",
  });
});
~~~

createTestHttpServer ở đây là helper minh họa. Trong dự án, dùng HTTP test server hoặc mock server phù hợp với framework. Điểm quan trọng là adapter thật được thực thi; test không mock chính method authorize mà nó muốn kiểm tra.

### 6.2. Kiểm tra error mapping

Thêm test cho các phản hồi quan trọng:

- 400/422: request hoặc validation error.
- 401/403: credential hoặc permission.
- 404: resource không tồn tại.
- 409: conflict hoặc idempotency conflict.
- 429: rate limit.
- 5xx: provider failure.
- Timeout hoặc connection reset.
- Response body thiếu field hoặc sai kiểu.

Không cần test mọi mã HTTP riêng lẻ nếu chúng có cùng semantics, nhưng phải kiểm tra từng nhóm lỗi mà application behavior phụ thuộc vào.

### 6.3. Test serialization và deserialization

Adapter cần xác minh mapping cả hai chiều:

- Internal model sang wire format.
- Wire response sang internal result.
- Null/absent/empty có ý nghĩa khác nhau thế nào.
- Timestamp, timezone và numeric precision.
- Enum không nhận diện.
- Field mới không được consumer dùng.
- Encoding và content type.

Test chỉ kiểm tra object trước khi serialize không phát hiện lỗi JSON naming hoặc serializer configuration.

### 6.4. Không mock HTTP client rồi tuyên bố adapter đã được kiểm thử

Mock HTTP client có thể hữu ích cho unit test nhánh retry hoặc timeout của wrapper. Nhưng nếu mọi test của adapter đều mock client.post() và trả internal response object, request serialization và HTTP protocol không được xác minh.

Cần ít nhất một nhóm adapter test chạy code adapter thật qua test server hoặc provider contract.

## 7. Integration test với database và message broker

### 7.1. Repository cần được kiểm tra với database thật phù hợp

Mock repository có thể kiểm tra use case gọi save, nhưng không chứng minh:

- SQL hoặc ORM mapping đúng.
- Constraint và index hoạt động.
- Transaction rollback đúng.
- Lock/concurrency semantics đúng.
- Migration tương thích.
- Query pagination và sorting đúng.

Integration test có thể dùng database ephemeral hoặc Testcontainers để tạo môi trường cô lập, chạy migration và xác minh hành vi quan trọng.

Không nhất thiết mọi unit test phải chạy database. Hãy dành integration test cho những semantics phụ thuộc vào database.

### 7.2. Transaction boundary phải được xác minh

Nếu application lưu Order và Outbox Event trong cùng transaction, mock hai repository riêng lẻ không chứng minh chúng thực sự commit/rollback cùng nhau.

Integration test cần xác minh:

- Cả hai ghi cùng commit khi thành công.
- Nếu ghi outbox thất bại thì order transaction rollback theo hợp đồng.
- Không phát event trước khi transaction commit.
- Retry không tạo event trùng nếu có idempotency key.
- Consumer có thể xử lý event đã lưu sau khi process restart.

### 7.3. Message contract và broker semantics

Một event publisher mock có thể xác nhận publish(event) được gọi. Nó không chứng minh message được serialize đúng, routing key đúng hoặc consumer nhận payload như mong đợi.

Kiểm thử cần bao gồm:

- Topic/exchange/queue đúng.
- Schema và content type.
- Partition/routing key.
- Ack/nack behavior.
- Duplicate delivery.
- Retry và dead-letter.
- Ordering assumptions.
- Consumer idempotency.
- Replay hoặc schema evolution.

Có thể dùng broker test instance hoặc test container để xác minh integration. Contract test riêng xác minh producer/consumer cùng hiểu schema.

## 8. Chọn đúng mức test double

### 8.1. Stub và fake cho unit test

Stub trả kết quả được định trước; fake cung cấp implementation đơn giản có thể hoạt động. Ví dụ in-memory repository có thể phù hợp để kiểm tra use case lưu và đọc state.

Dùng fake khi semantics của fake đủ gần với hợp đồng cần test. Nếu transaction isolation hoặc uniqueness quan trọng, fake không thay thế database integration test.

### 8.2. Mock ở port để kiểm tra quyết định của caller

Mock phù hợp để kiểm tra caller gửi đúng command hoặc không gọi dependency trong trường hợp bị từ chối.

Ví dụ:

~~~ts
const authorize = vi.fn();

const payment: PaymentGateway = { authorize };

await expect(
  checkout.execute(invalidOrder),
).rejects.toThrow("Order is invalid");

expect(authorize).not.toHaveBeenCalled();
~~~

Test này bảo vệ một quyết định: đơn không hợp lệ không được gửi sang payment. Nó không thay thế test adapter.

### 8.3. Không mock private class chỉ để kiểm tra cấu trúc nội bộ

Nếu một class chỉ được dùng bên trong module và không đại diện cho boundary, hãy cân nhắc dùng implementation thật trong unit test của module. Mock private helper thường khiến test bị gắn vào cấu trúc nội bộ.

Một abstraction riêng chỉ nên được tạo khi nó thể hiện capability hoặc ranh giới thay đổi có ý nghĩa, không chỉ vì framework cần một điểm mock.

### 8.4. Dùng test data builder có kiểm soát

Builder giúp tạo dữ liệu hợp lệ mà không cần mock nhiều object graph. Tuy nhiên, builder phải tạo object theo contract hiện hành và không che giấu field bắt buộc.

Nên có factory cho domain fixture và fixture riêng cho wire payload. Không dùng cùng một object làm cả domain entity và JSON response nếu mapping giữa chúng là điều cần kiểm thử.

## 9. Chiến lược test cân bằng theo ranh giới

Một chiến lược hợp lý có nhiều tầng:

~~~mermaid
flowchart TD
    UNIT[Unit tests: domain và use case] --> CONTRACT[Contract tests: producer/consumer]
    CONTRACT --> INTEGRATION[Integration tests: adapter và hạ tầng]
    INTEGRATION --> E2E[Selected end-to-end flows]
~~~

### 9.1. Domain unit test

- Không cần mock cho logic thuần.
- Kiểm tra invariant và state transition.
- Dùng input/output rõ ràng.
- Không phụ thuộc database, HTTP hoặc framework.

### 9.2. Application use case test

- Dùng fake cho collaborator nội bộ đơn giản.
- Mock port outbound khi cần kiểm tra tương tác hoặc lỗi.
- Kiểm tra kết quả nghiệp vụ và thứ tự bước có ý nghĩa.
- Không mock mọi private class và helper.

### 9.3. Contract test

- Kiểm tra consumer request và response expectations.
- Provider verify contract với implementation thật.
- Kiểm tra schema compatibility và error semantics.
- Chạy trong CI trước khi phát hành contract mới.

### 9.4. Integration test

- Chạy adapter thật với database, broker hoặc test server.
- Xác minh serialization, transaction, routing và connection.
- Dùng môi trường ephemeral để tránh phụ thuộc trạng thái developer.
- Tạo và dọn test data có kiểm soát.

### 9.5. E2E test có chọn lọc

- Chọn luồng nghiệp vụ có giá trị cao.
- Dùng dữ liệu test riêng và môi trường ổn định.
- Giữ số lượng đủ nhỏ để chẩn đoán lỗi.
- Không dùng E2E để kiểm tra mọi nhánh lỗi nhỏ đã được unit/contract test bao phủ.

## 10. Làm test tích hợp đáng tin cậy

### 10.1. Môi trường test phải tái lập được

Một integration test đáng tin cần:

- Khởi tạo dependency theo phiên bản đã xác định.
- Chạy migration hoặc schema setup.
- Dùng credential test có quyền tối thiểu.
- Không phụ thuộc dữ liệu từ test trước.
- Có cleanup hoặc namespace riêng.
- Có timeout và log đủ để chẩn đoán.
- Không gọi production endpoint hoặc dùng production secret.

### 10.2. Tránh test phụ thuộc thứ tự

Mỗi test nên tự tạo dữ liệu hoặc dùng fixture được quản lý. Không giả định một test khác đã tạo customer, order hoặc topic.

Nếu cần seed data chung, seed phải idempotent và có version rõ. Không để test chạy pass chỉ khi thực hiện theo một thứ tự cụ thể.

### 10.3. Kiểm soát external provider

Không phải lúc nào cũng có thể gọi sandbox của bên thứ ba trong mọi pull request. Có thể kết hợp:

- Contract test với provider specification.
- Adapter integration test với mock server mô phỏng giao thức.
- Scheduled smoke test với sandbox thật.
- Một số manual/approval test trước release lớn.

Mock server phải dựa trên contract được quản lý, không tự phát triển thành một implementation khác biệt mà không được đối chiếu với provider.

### 10.4. Test flaky cần được xử lý như lỗi thiết kế test

Test phụ thuộc network, thời gian, random hoặc shared state có thể flaky. Không chỉ tăng retry để che giấu.

Hãy xác định nguyên nhân:

- Race condition.
- Test data dùng chung.
- Clock không được kiểm soát.
- Eventual consistency chưa được chờ theo điều kiện.
- Cleanup thiếu.
- Dependency bên ngoài không ổn định.
- Timeout quá ngắn hoặc không có deadline tổng.

Dùng clock abstraction trong unit test và điều kiện chờ có deadline trong integration test. Tránh sleep cố định dài nếu có thể chờ trạng thái cụ thể.

## 11. Kiểm thử backward compatibility và thay đổi contract

### 11.1. Thay đổi additive

Thêm field optional hoặc endpoint mới thường có thể tương thích nếu consumer cũ bỏ qua dữ liệu không biết và producer cũ không bắt buộc consumer gửi field mới.

Cần test:

- Consumer cũ với provider mới.
- Consumer mới với provider cũ nếu compatibility window yêu cầu.
- Serializer/deserializer bỏ qua hoặc giữ field không biết theo quy định.
- Default và semantics của field mới.

### 11.2. Thay đổi breaking

Các thay đổi có thể phá contract:

- Xóa hoặc đổi tên field bắt buộc.
- Đổi kiểu dữ liệu.
- Đổi đơn vị đo.
- Đổi enum hoặc status semantics.
- Thay endpoint, authentication scope hoặc error code.
- Đổi ordering hoặc idempotency behavior.
- Đổi event key hoặc partition strategy.

Dùng versioning, deprecation window hoặc expand-and-contract. Provider nên verify các contract consumer còn được hỗ trợ trước khi loại API cũ.

### 11.3. Consumer-driven contract không thay thế governance

Contract test có thể xác minh consumer hiện tại, nhưng không tự quyết định policy tương thích toàn hệ thống. Cần owner, versioning policy, deprecation process và thông báo thay đổi.

Nếu consumer không đăng ký contract hoặc test không chạy trong CI, provider có thể phá một consumer không được kiểm soát.

## 12. Quy trình chuyển từ mock-only sang kiểm thử hợp đồng thực

Khi một module có nhiều mock và thiếu test boundary, có thể cải thiện theo từng bước:

1. **Liệt kê ranh giới:** xác định HTTP, database, broker, file system và API module khác.
2. **Đọc mock hiện tại:** xem mock nào đại diện cho dependency thật và mock nào chỉ là chi tiết nội bộ.
3. **Chọn rủi ro:** ưu tiên adapter có mapping, transaction hoặc semantics quan trọng.
4. **Viết contract:** mô tả request/response, event schema, error và compatibility.
5. **Tạo test provider/consumer:** dùng contract test hoặc schema validation phù hợp.
6. **Kiểm tra adapter thật:** chạy adapter qua test server, database hoặc broker test.
7. **Giữ unit test gọn:** tiếp tục dùng mock cho nhánh nghiệp vụ và lỗi khó tái hiện.
8. **Thêm CI gate:** chạy contract verification và integration tests khi thay đổi boundary.
9. **Kiểm tra version pair:** xác minh producer/consumer trong compatibility window.
10. **Quan sát sau deploy:** theo dõi lỗi contract, serialization, timeout và consumer lag.
11. **Loại mock dư thừa:** bỏ test chỉ xác minh implementation detail sau khi có test boundary phù hợp.
12. **Đo lại độ tin cậy:** theo dõi defect thoát ra production, test flakiness và thời gian chẩn đoán.

Không cần thay toàn bộ mock cùng lúc. Bắt đầu với một boundary có rủi ro cao và bổ sung bằng chứng thực trước khi chuyển sang boundary tiếp theo.

## 13. Những sai lầm thường gặp

### 13.1. Coi unit test pass là bằng chứng tích hợp đúng

Unit test chỉ xác minh phạm vi đã chạy. Nếu adapter bị mock, nó không xác minh giao thức hoặc hạ tầng.

### 13.2. Mock provider bằng dữ liệu nội bộ

Fixture nên phản ánh wire format thực tế. Đừng trả domain object trực tiếp nếu production phải parse JSON hoặc message schema khác.

### 13.3. Viết contract test nhưng không chạy provider verification

Consumer contract không có giá trị bảo vệ đầy đủ nếu provider không xác minh implementation của mình với contract đó.

### 13.4. Contract chỉ kiểm tra field, bỏ qua semantics

Schema đúng nhưng amount đổi đơn vị, status đổi ý nghĩa hoặc acknowledgement được hiểu sai vẫn có thể gây lỗi nghiêm trọng.

### 13.5. Dùng E2E cho mọi trường hợp

E2E nhiều làm pipeline chậm và lỗi khó chẩn đoán. Phân bổ kiểm thử theo boundary và rủi ro.

### 13.6. Dùng test container nhưng không kiểm tra cấu hình production

Test database/broker có thể khác version hoặc config production. Ghi rõ phiên bản và kiểm tra các setting có ảnh hưởng semantics.

### 13.7. Chỉ test happy path

Contract cần bao gồm error response, timeout, duplicate, invalid payload và compatibility. Happy path không đủ cho boundary dễ lỗi.

### 13.8. Duy trì mock server không đồng bộ với provider

Mock server tự viết có thể lệch dần khỏi API thật. Quản lý fixture theo contract, xác minh provider và chạy smoke test phù hợp.

## 14. Checklist kiểm thử hợp đồng và ranh giới

- [ ] Test đang kiểm tra behavior hay chỉ lặp lại giả định trong mock?
- [ ] Các dependency thật sự quan trọng đã được xác định theo boundary chưa?
- [ ] Port nội bộ có hợp đồng rõ về input, output và lỗi không?
- [ ] Adapter có test chạy implementation thật qua test server hoặc hạ tầng phù hợp không?
- [ ] Request path, method, header, payload và serialization đã được kiểm tra chưa?
- [ ] Response mapping, status, null/absent và error semantics đã được kiểm tra chưa?
- [ ] Producer và consumer có contract test hoặc schema compatibility test không?
- [ ] Provider verification có chạy với implementation thật không?
- [ ] Có kiểm tra version pair và compatibility window không?
- [ ] Database test có xác minh mapping, transaction, constraint và migration không?
- [ ] Broker test có xác minh routing, acknowledgement, duplicate và retry không?
- [ ] Có test timeout, rate limit, invalid payload và provider unavailable không?
- [ ] Test data, environment và cleanup có tái lập được không?
- [ ] CI chạy các test boundary phù hợp trước release không?
- [ ] Mock chỉ được giữ ở nơi cần cô lập behavior, không thay thế toàn bộ bằng chứng tích hợp không?

**Kết luận:** Mock toàn bộ dependency có thể làm unit test nhanh và dễ điều khiển, nhưng không chứng minh các implementation thật tương thích. Hãy xác định contract ở từng boundary, dùng unit test cho logic và quyết định của caller, contract test cho producer/consumer, integration test cho adapter và hạ tầng, cùng một số E2E flow quan trọng. Mock vẫn có vai trò ở port outbound và các nhánh lỗi cần kiểm soát; điều cần tránh là dùng mock làm bằng chứng duy nhất cho một hệ thống cộng tác qua API, database hoặc message broker. Khi hợp đồng được kiểm tra ở cả hai phía, các module có thể thay đổi implementation độc lập mà vẫn giữ được khả năng cộng tác.

