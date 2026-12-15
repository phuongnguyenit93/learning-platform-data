# Kiểm chứng hợp đồng để giảm sai lệch giữa giả lập và dịch vụ thật

Một ứng dụng thường giao tiếp với hệ thống bên ngoài qua HTTP API, message broker, webhook hoặc SDK. Khi viết unit test, lập trình viên thường thay dịch vụ bên ngoài bằng stub hoặc mock để kiểm soát phản hồi và giữ test chạy nhanh. Cách làm này hữu ích, nhưng có một rủi ro: test double có thể mô phỏng một hợp đồng do chính nhóm tiêu thụ tự giả định, trong khi dịch vụ thật đã thay đổi hoặc vốn hoạt động khác với giả định đó.

Kiểm thử hợp đồng (contract testing) giúp giảm khoảng cách này. Hợp đồng mô tả những gì hai phía thống nhất tại ranh giới giao tiếp: request, response, schema, status code, header, lỗi và các quy tắc tương tác có ý nghĩa. Bên tiêu thụ (consumer) kiểm tra cách nó sử dụng hợp đồng; bên cung cấp (provider) xác minh dịch vụ của mình vẫn đáp ứng hợp đồng đó. Các test vẫn có thể chạy nhanh với dịch vụ giả lập, đồng thời có một bước xác minh riêng để bảo đảm giả lập và dịch vụ thật không đi lệch nhau.

## 1. Vì sao mock có thể tạo cảm giác an toàn giả?

Giả sử ứng dụng đặt hàng gọi dịch vụ kho để kiểm tra số lượng tồn. Nhóm viết mock trả về:

```json
{
  "available": true,
  "quantity": 12
}
```

Client được kiểm thử với phản hồi này và test chạy xanh. Nhưng dịch vụ thật có thể trả `stockAvailable` thay cho `available`, dùng status `204` khi không có nội dung, yêu cầu một header phiên bản hoặc biểu diễn lỗi theo cấu trúc khác. Unit test vẫn xanh vì mock được viết cùng giả định với client.

Sai lệch này thường xuất hiện khi:

- Stub được tạo thủ công từ trí nhớ hoặc từ ví dụ cũ.
- Schema phản hồi thay đổi nhưng fixture không được cập nhật.
- Mock chỉ mô phỏng trường hợp thành công, bỏ qua lỗi, timeout hoặc giới hạn tốc độ.
- Test xác nhận phương thức nội bộ được gọi thay vì request thực tế được gửi.
- Dịch vụ provider triển khai một quy tắc khác với tài liệu hoặc hợp đồng mà consumer đang dùng.
- Môi trường kiểm thử dùng phiên bản API khác với môi trường triển khai.

Mock vẫn hữu ích để cô lập logic, nhưng bản thân một mock không chứng minh provider thật tuân thủ hợp đồng. Cần xác định rõ test nào kiểm tra hành vi của consumer, test nào kiểm tra provider và test nào kiểm tra kết nối thực tế.

## 2. Hợp đồng giao tiếp gồm những gì?

Hợp đồng không chỉ là danh sách tên trường JSON. Tùy giao thức và nghiệp vụ, hợp đồng có thể bao gồm:

| Thành phần | Điều cần thống nhất | Ví dụ |
|---|---|---|
| Địa chỉ và phương thức | Endpoint, HTTP method hoặc tên message | `GET /inventory/{sku}` |
| Request | Path, query, header và body | `sku=SKU-10`, `Accept: application/json` |
| Response | Status code, header, content type và body | `200`, `application/json`, `available` |
| Schema | Kiểu dữ liệu, trường bắt buộc, nullable, enum và cấu trúc lồng nhau | `quantity` là số nguyên không âm |
| Quy tắc ngữ nghĩa | Ý nghĩa của trường và quan hệ giữa chúng | `available=false` thì không được đặt số lượng khả dụng dương |
| Lỗi | Mã lỗi, cấu trúc lỗi và trường hợp được retry | `404` là SKU không tồn tại; `429` có thể retry sau thời gian chờ |
| Xác thực | Cách gửi credential và quyền cần có | Bearer token với scope đọc tồn kho |
| Tính lặp an toàn | Hành vi khi request được gửi lại | Cùng idempotency key không tạo giao dịch trùng |
| Phiên bản và tương thích | Cách thêm, bỏ hoặc thay đổi trường | Consumer cũ vẫn đọc được response mới |
| Vận hành | Timeout, retry, rate limit và giới hạn payload | Client không retry vô hạn khi provider lỗi |

Hợp đồng cần mô tả đúng những gì consumer thực sự phụ thuộc. Không nên khóa chặt mọi trường provider có thể trả về nếu consumer không sử dụng chúng. Ngược lại, các trường bắt buộc, status code hoặc quy tắc lỗi mà consumer dựa vào phải được kiểm chứng.

## 3. Phân biệt các loại kiểm thử ở ranh giới dịch vụ

Các loại test dưới đây bổ sung cho nhau:

| Loại test | Câu hỏi được trả lời | Dùng hệ thống nào? |
|---|---|---|
| Unit test với stub/mock | Logic consumer phản ứng đúng với kết quả đã kiểm soát không? | Test double trong bộ nhớ |
| Consumer contract test | Consumer gửi request và kỳ vọng response theo hợp đồng nào? | Contract mock/server hoặc framework contract |
| Provider contract verification | Provider hiện tại có đáp ứng các tương tác đã công bố không? | Provider chạy trong test harness hoặc môi trường xác minh |
| Integration test | Adapter, serialization, authentication và cấu hình kết nối có phối hợp đúng không? | Adapter thật với server thử nghiệm hoặc sandbox |
| End-to-end/smoke test | Luồng quan trọng có hoạt động qua các hệ thống đã kết nối không? | Môi trường tích hợp hoặc staging |

Consumer contract test không thay thế provider verification. Provider verification cũng không thay thế test logic nội bộ của consumer. Mỗi lớp kiểm tra một ranh giới khác nhau.

## 4. Consumer-driven contract testing

Trong kiểm thử hợp đồng hướng consumer (consumer-driven contract testing), nhóm tiêu thụ ghi lại những tương tác mà ứng dụng thực sự cần từ provider. Hợp đồng không cố mô tả mọi khả năng của provider; nó mô tả những request và response consumer phụ thuộc.

Một quy trình phổ biến:

1. Consumer viết test cho một tương tác cần thiết, ví dụ tra cứu tồn kho theo SKU.
2. Test định nghĩa request và response kỳ vọng.
3. Công cụ contract testing lưu tương tác thành một hợp đồng có phiên bản.
4. Provider chạy xác minh để chứng minh nó có thể đáp ứng các tương tác đó.
5. Kết quả xác minh được công bố để pipeline triển khai biết phiên bản consumer/provider nào tương thích.

Các công cụ như Pact hỗ trợ mô hình consumer/provider và chia sẻ kết quả hợp đồng qua Pact Broker hoặc cơ chế lưu trữ tương đương. Công cụ cụ thể không quan trọng bằng việc hợp đồng được tạo từ nhu cầu thực của consumer và được provider xác minh tự động.

### Ví dụ hợp đồng ở mức tương tác

Giả sử consumer cần lấy tồn kho cho một SKU:

```text
Consumer request
GET /inventory/SKU-10
Accept: application/json

Provider response
HTTP 200
Content-Type: application/json

{
  "sku": "SKU-10",
  "available": true,
  "quantity": 12
}
```

Hợp đồng nên chỉ yêu cầu các trường consumer thực sự sử dụng. Nếu consumer chỉ kiểm tra `available`, không nhất thiết phải khẳng định mọi trường metadata không liên quan. Tuy nhiên, nếu logic cần hiển thị số lượng, `quantity` trở thành một phần hợp đồng và cần được xác minh.

### Pseudocode cho consumer contract

Ví dụ sau minh họa ý tưởng, không phải mã Pact hoàn chỉnh. Cú pháp cụ thể phụ thuộc phiên bản thư viện và ngôn ngữ của dự án:

```text
Given: SKU-10 tồn tại và có hàng
Upon: GET /inventory/SKU-10
Expect:
  status = 200
  Content-Type = application/json
  body.sku = "SKU-10"
  body.available = true
  body.quantity is a non-negative integer
```

Trong Pact, consumer test định nghĩa interaction và provider verification phát lại request tương ứng tới provider. Dùng matcher cho kiểu hoặc giá trị biến đổi khi hợp đồng chỉ cần ràng buộc kiểu dữ liệu; dùng giá trị cụ thể khi giá trị đó có ý nghĩa đối với hành vi consumer.

## 5. Dùng WireMock để kiểm thử adapter HTTP thực tế của consumer

WireMock có thể tạo HTTP server giả lập để test client gửi request đúng và xử lý response đúng. Khác với mock một interface Java, test này đi qua HTTP thật trong phạm vi máy kiểm thử: URL, method, path, header, body, status và serialization đều được quan sát.

Ví dụ dưới đây minh họa adapter đọc tồn kho bằng Java `HttpClient`. WireMock chạy trên cổng động để tránh xung đột giữa các test.

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.net.URI;
import java.net.http.HttpClient;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class InventoryHttpClientTest {
    private WireMockServer server;
    private InventoryHttpClient client;

    @BeforeEach
    void setUp() {
        server = new WireMockServer(options().dynamicPort());
        server.start();
        client = new InventoryHttpClient(
            HttpClient.newHttpClient(),
            URI.create("http://localhost:" + server.port()));
    }

    @AfterEach
    void tearDown() {
        server.stop();
    }

    @Test
    void requestsInventoryUsingExpectedPathAndAcceptHeader() {
        server.stubFor(get(urlEqualTo("/inventory/SKU-10"))
            .withHeader("Accept", equalTo("application/json"))
            .willReturn(okJson("""
                {
                  "sku": "SKU-10",
                  "available": true,
                  "quantity": 12
                }
                """)));

        InventoryItem item = client.find("SKU-10");

        assertTrue(item.available());
        assertEquals(12, item.quantity());
        server.verify(getRequestedFor(urlEqualTo("/inventory/SKU-10"))
            .withHeader("Accept", equalTo("application/json")));
    }
}
```

`InventoryHttpClient` và `InventoryItem` là các lớp của ví dụ; adapter cần chuyển response JSON thành mô hình phù hợp và xử lý lỗi HTTP. Trong dự án, thêm dependency WireMock phù hợp với build tool và phiên bản JUnit đang dùng.

Test trên kiểm tra request mà consumer thực sự gửi và cách adapter diễn giải response giả lập. Nó không chứng minh dịch vụ kho thật trả đúng JSON. Để giảm sai lệch, cần một bước provider verification hoặc contract test chạy trên provider, như mô tả ở phần tiếp theo.

## 6. Xác minh hợp đồng ở phía provider

Provider verification chạy các tương tác đã công bố đối với một phiên bản provider cụ thể. Với mỗi interaction, công cụ gửi request và so sánh response thực tế với điều kiện trong hợp đồng.

Quy trình thường gồm:

1. Khởi động provider trong test harness với cấu hình kiểm thử.
2. Tạo dữ liệu fixture cần thiết, ví dụ SKU-10 có 12 sản phẩm.
3. Chạy các interaction consumer đã công bố.
4. Kiểm tra status, header và body theo matcher của hợp đồng.
5. Dọn dữ liệu và tài nguyên sau test.
6. Công bố kết quả verification gắn với phiên bản provider và môi trường.

Provider test cần kiểm tra response thật do ứng dụng provider tạo ra. Nếu chỉ chạy lại WireMock stub ở phía provider, test không kiểm tra được triển khai thực tế. Với Pact, provider verification thường lấy pact đã được publish và replay từng interaction tới provider đang chạy.

### Những gì provider cần xác minh

- Endpoint và HTTP method được hỗ trợ.
- Request path, query, header và body được chấp nhận.
- Status code đúng trong trường hợp thành công và lỗi.
- Response có content type và cấu trúc đúng.
- Trường bắt buộc có kiểu và quy tắc giá trị tương thích.
- Các trường hợp không tìm thấy, không đủ quyền hoặc dữ liệu không hợp lệ được biểu diễn đúng.
- Quy tắc tương tác quan trọng như idempotency hoặc phân trang không bị thay đổi.

Provider có thể trả thêm trường không gây ảnh hưởng nếu consumer cho phép. Một hợp đồng tốt không nhất thiết đòi response phải giống byte-for-byte fixture; nó kiểm tra các thuộc tính có ý nghĩa theo cách tương thích.

## 7. Hợp đồng schema và quy tắc ngữ nghĩa

OpenAPI, JSON Schema hoặc Protobuf có thể mô tả cấu trúc dữ liệu và một phần ràng buộc. Tuy nhiên, schema hợp lệ không tự chứng minh ngữ nghĩa nghiệp vụ đúng.

Ví dụ JSON Schema rút gọn:

```json
{
  "type": "object",
  "required": ["sku", "available", "quantity"],
  "properties": {
    "sku": { "type": "string", "minLength": 1 },
    "available": { "type": "boolean" },
    "quantity": { "type": "integer", "minimum": 0 }
  },
  "additionalProperties": true
}
```

Schema trên kiểm tra kiểu và trường bắt buộc. Một test ngữ nghĩa bổ sung có thể xác nhận rằng khi `available` là `false`, consumer không cho phép tạo đơn hàng cần hàng tồn kho. Quy tắc đó có thể thuộc consumer hoặc provider tùy hợp đồng nghiệp vụ.

Không nên đặt `additionalProperties: false` một cách máy móc. Nếu provider có thể bổ sung trường tương thích và consumer bỏ qua chúng, từ chối mọi trường mới sẽ khiến hai phía khó tiến hóa độc lập. Ngược lại, nếu consumer cần phát hiện trường không được phép vì lý do an toàn hoặc quy định, có thể cần schema nghiêm ngặt hơn.

## 8. Kiểm tra các trường hợp lỗi, không chỉ happy path

Sai lệch giữa mock và dịch vụ thật thường lộ ra ở trường hợp lỗi. Hãy lập test list cho các phản hồi mà consumer cần xử lý:

| Tình huống provider | Hợp đồng cần xác định | Hành vi consumer cần kiểm tra |
|---|---|---|
| Thành công | `200` hoặc `201`, schema và header | Chuyển response thành mô hình đúng |
| Không tìm thấy | `404` và cấu trúc lỗi | Trả kết quả không tồn tại theo API nội bộ |
| Không có quyền | `401` hoặc `403` | Không retry vô hạn; báo lỗi xác thực/phân quyền |
| Dữ liệu không hợp lệ | `400` hoặc `422` | Chuyển lỗi về thông điệp phù hợp |
| Quá nhiều request | `429`, có thể kèm `Retry-After` | Áp dụng retry có giới hạn theo chính sách |
| Provider lỗi | `5xx` | Retry có giới hạn nếu thao tác an toàn |
| Timeout hoặc mất kết nối | Không có response đáng tin cậy | Xử lý trạng thái không xác định và retry an toàn |
| Response sai schema | Trường thiếu hoặc kiểu không đúng | Không diễn giải âm thầm thành giá trị mặc định sai |
| Response rỗng | `204` hoặc body rỗng theo hợp đồng | Không cố parse JSON nếu hợp đồng không có body |

Đặc biệt, timeout không luôn có nghĩa provider chưa xử lý request. Với thao tác ghi, provider có thể đã thực hiện nhưng response bị mất. Consumer cần idempotency key hoặc cơ chế tra cứu trạng thái trước khi retry để tránh tạo tác động trùng.

## 9. Tránh kiểm thử giả lập quá rộng hoặc quá chặt

Một contract test hữu ích cân bằng giữa hai rủi ro:

- **Quá rộng:** chỉ kiểm tra status `200`, không xác nhận header, trường hoặc quy tắc mà consumer phụ thuộc. Nhiều thay đổi phá vỡ consumer vẫn lọt qua.
- **Quá chặt:** yêu cầu mọi trường, thứ tự JSON, timestamp chính xác hoặc metadata không liên quan giống fixture. Provider có thể thay đổi tương thích nhưng test vẫn thất bại.

Hãy xác định điều gì là bắt buộc đối với consumer:

- Trường cần dùng phải tồn tại và có kiểu phù hợp.
- Giá trị enum phải thuộc tập consumer hiểu được hoặc có chiến lược xử lý giá trị mới.
- Trường tùy chọn có thể vắng mặt hoặc null đúng như hợp đồng quy định.
- Header quan trọng như `Content-Type`, `Location`, `Retry-After` cần được kiểm tra khi logic phụ thuộc vào chúng.
- Các trường không được dùng nên được bỏ qua nếu hợp đồng cho phép mở rộng tương thích.

Khi dùng Pact hoặc công cụ tương tự, ưu tiên matcher theo kiểu, pattern hoặc điều kiện nghiệp vụ thay vì cố định mọi giá trị mẫu. Dữ liệu ví dụ vẫn nên cụ thể và dễ hiểu, nhưng matcher mới xác định mức linh hoạt của hợp đồng.

## 10. Quản lý phiên bản và thay đổi tương thích

Một provider có thể phục vụ nhiều consumer hoặc nhiều phiên bản consumer. Thay đổi API cần được phân loại theo tác động:

| Thay đổi | Thường có tương thích ngược không? | Lưu ý |
|---|---|---|
| Thêm trường response tùy chọn | Có, nếu consumer bỏ qua trường lạ | Kiểm tra schema và parser |
| Thêm trường request bắt buộc | Thường không | Consumer cũ không gửi trường mới |
| Xóa hoặc đổi tên trường response | Không | Consumer hiện tại có thể hỏng |
| Đổi kiểu trường | Thường không | Ví dụ số nguyên thành chuỗi |
| Thay đổi ý nghĩa trường nhưng giữ tên/kiểu | Có thể phá vỡ ngữ nghĩa | Schema test không đủ phát hiện |
| Thay status code hoặc cấu trúc lỗi | Có thể phá vỡ consumer | Kiểm tra mapping lỗi và retry |
| Thay đổi quy tắc phân trang hoặc sắp xếp | Có thể phá vỡ consumer | Cần test ngữ nghĩa và thứ tự |

Không nên chỉ dựa vào version string để đánh giá tương thích. Hãy chạy provider verification với tất cả hợp đồng consumer đang được hỗ trợ. Một thay đổi chỉ nên được triển khai khi các consumer cần thiết đã xác minh hoặc có kế hoạch nâng cấp tương ứng.

## 11. Kiểm chứng trên sandbox và môi trường thật

Contract test với provider chạy trong test harness thường nhanh và ổn định hơn gọi dịch vụ bên ngoài thật. Tuy nhiên, một số rủi ro chỉ xuất hiện trong môi trường tích hợp: credential, TLS, DNS, proxy, rate limit, cấu hình endpoint hoặc khác biệt phiên bản.

Vì vậy, có thể tổ chức nhiều lớp:

1. **Unit test:** logic consumer với stub trong bộ nhớ.
2. **Consumer contract test:** request/response mà consumer yêu cầu.
3. **Provider verification:** provider hiện tại đáp ứng các hợp đồng đã công bố.
4. **Sandbox integration test:** adapter thật gọi sandbox của nhà cung cấp, dùng credential thử nghiệm và dữ liệu giả.
5. **Smoke test staging:** kiểm tra một số luồng quan trọng sau khi triển khai.

Không chạy test phụ thuộc dịch vụ ngoài trong mọi vòng lặp TDD nếu nó làm phản hồi chậm hoặc không ổn định. Đưa test sandbox vào pipeline phù hợp, có timeout, retry có giới hạn và quản lý credential riêng. Không dùng tài khoản production hoặc dữ liệu khách hàng thật trong test.

## 12. Tích hợp contract verification vào CI/CD

Pipeline có thể thực hiện theo trình tự:

```text
Pull request của consumer
        |
        v
Unit tests + Consumer contract tests
        |
        v
Publish contract artifact
        |
        v
Provider verification
        |
        v
Publish verification result
        |
        v
Compatibility check giữa phiên bản consumer/provider
        |
        v
Deploy theo chính sách tương thích
```

Trong thực tế, consumer và provider có thể có pipeline riêng. Consumer publish hợp đồng; provider lấy các hợp đồng đang được hỗ trợ và xác minh trên phiên bản build hiện tại. Một broker hoặc kho hợp đồng giúp lưu phiên bản, trạng thái xác minh và quan hệ giữa các bản phát hành.

Pipeline nên:

- Gắn hợp đồng với commit, version hoặc build chính xác.
- Ghi nhận phiên bản provider đã xác minh từng hợp đồng.
- Chạy lại verification khi provider thay đổi hoặc khi có hợp đồng consumer mới.
- Không cho triển khai provider nếu làm hỏng consumer đang được hỗ trợ, trừ khi có kế hoạch phá vỡ hợp đồng được phê duyệt.
- Lưu báo cáo lỗi với interaction, request và response đã được lọc bí mật.
- Phân biệt lỗi contract với lỗi hạ tầng test như provider không khởi động hoặc database chưa sẵn sàng.

Không để credential hoặc payload nhạy cảm xuất hiện trong pact artifact, log hay báo cáo CI. Hợp đồng thường nên dùng dữ liệu tổng hợp.

## 13. Quy trình TDD cho tích hợp dịch vụ bên ngoài

Một vòng làm việc thực tế có thể diễn ra như sau:

1. **Làm rõ hợp đồng:** xác định request, response, status, header, lỗi và quy tắc ngữ nghĩa consumer phụ thuộc.
2. **Red ở phía consumer:** viết test cho cách adapter gửi request và diễn giải response; xác nhận test thất bại vì hành vi chưa được hỗ trợ.
3. **Green:** triển khai adapter tối thiểu để test với WireMock hoặc contract mock thành công.
4. **Refactor:** cải thiện mapping, timeout, error handling và cấu hình mà không đổi hợp đồng.
5. **Tạo/publish contract:** ghi lại interaction consumer thực sự cần bằng công cụ contract testing.
6. **Verify provider:** chạy hợp đồng trên provider thật trong test harness để phát hiện sai lệch.
7. **Kiểm thử sandbox khi cần:** xác nhận authentication, TLS, endpoint và hành vi vận hành mà mock không thể chứng minh.
8. **Giữ kiểm tra trong CI:** chạy consumer contract và provider verification cho mỗi thay đổi có liên quan.

Nếu provider verification thất bại, hãy phân loại: consumer mô tả sai hợp đồng, provider có regression, fixture/provider state không đúng hoặc môi trường kiểm thử sai cấu hình. Không sửa hợp đồng để khớp response sai mà chưa xác nhận quyết định thay đổi API.

## 14. Các lỗi thường gặp khi kiểm thử hợp đồng

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra mock của consumer | Không phát hiện provider thật đổi API | Thêm provider verification |
| Contract mô tả toàn bộ response không cần thiết | Provider khó mở rộng tương thích | Chỉ ràng buộc trường consumer phụ thuộc |
| Chỉ kiểm tra JSON schema | Bỏ sót thay đổi ngữ nghĩa | Thêm assertion cho quy tắc nghiệp vụ |
| Không kiểm tra status và header | Client xử lý sai lỗi hoặc phân trang | Đưa status/header quan trọng vào contract |
| Chỉ có happy path | Lỗi 401, 404, 429, 5xx không được bảo vệ | Thêm interaction lỗi theo hợp đồng |
| Contract không có version hoặc owner | Khó biết ai cần xác minh khi thay đổi | Gắn version, consumer/provider và quy trình cập nhật |
| Test gọi dịch vụ production | Rủi ro dữ liệu thật, chi phí và tác động ngoài ý muốn | Dùng provider test harness hoặc sandbox |
| Retry không có idempotency | Có thể tạo giao dịch lặp sau timeout | Xác định idempotency key và chính sách retry |
| Artifact chứa token hoặc dữ liệu nhạy cảm | Rò rỉ thông tin qua CI | Dùng dữ liệu tổng hợp và lọc log |

## 15. Checklist kiểm chứng hợp đồng

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Consumer đã mô tả request thực sự cần chưa? | Method, path, query, header và body rõ ràng |
| Response kỳ vọng có đủ chi tiết không? | Status, content type, trường bắt buộc và kiểu dữ liệu được xác nhận |
| Quy tắc ngữ nghĩa đã được kiểm tra chưa? | Không chỉ dựa vào schema hoặc status code |
| Trường hợp lỗi quan trọng đã có test chưa? | 4xx, 5xx, timeout, rate limit và response sai định dạng được xử lý |
| Test double có phản ánh hợp đồng không? | Stub được tạo từ contract, không chỉ từ giả định thủ công |
| Provider đã xác minh hợp đồng chưa? | Interaction được replay tới provider hiện tại |
| Thay đổi tương thích đã được đánh giá chưa? | Hợp đồng của các consumer đang hỗ trợ vẫn được xác minh |
| Sandbox cần thiết đã được kiểm tra chưa? | Credential, TLS và endpoint thử nghiệm hoạt động |
| CI lưu đúng bằng chứng chưa? | Kết quả gắn với version/build và không lộ bí mật |

Kiểm thử hợp đồng tạo cầu nối giữa tốc độ của test double và độ tin cậy của dịch vụ thật. Consumer test mô tả điều ứng dụng cần; provider verification xác nhận dịch vụ đang cung cấp đúng điều đó; sandbox và smoke test kiểm tra những khác biệt thuộc môi trường vận hành. Khi các lớp này được duy trì cùng chu trình Red–Green–Refactor, thay đổi ở một phía có thể được phát hiện sớm trước khi làm hỏng tích hợp của phía còn lại.
