# Kiểm thử hợp đồng giữa bên cung cấp và bên sử dụng

## Mục tiêu

Trong kiến trúc có nhiều thành phần, một consumer sử dụng khả năng do provider cung cấp thông qua API, message hoặc event. Hai bên có thể được phát triển và triển khai riêng, nhưng vẫn phải thống nhất về những gì được gửi, những gì được trả về, ý nghĩa của dữ liệu và cách xử lý lỗi. Một thay đổi tưởng như nhỏ ở provider có thể làm consumer hỏng nếu hợp đồng cộng tác không được kiểm tra.

Contract testing (kiểm thử hợp đồng) xác minh rằng provider đáp ứng những kỳ vọng mà consumer thực sự dựa vào. Consumer mô tả cách nó sử dụng hợp đồng; provider chạy kiểm thử để xác nhận mình vẫn đáp ứng các kỳ vọng đó. Nhờ vậy, nhóm có thể phát hiện thay đổi không tương thích trước khi triển khai, mà không cần dựng toàn bộ hệ thống trong mọi lần kiểm tra.

Contract test tập trung vào ranh giới giữa hai thành phần. Nó giúp giữ API và schema ổn định theo nhu cầu sử dụng, giảm phụ thuộc vào chi tiết triển khai và hỗ trợ các dịch vụ phát hành độc lập. Tuy nhiên, nó không chứng minh toàn bộ nghiệp vụ đúng, hệ thống chạy tốt dưới tải lớn hay mọi dịch vụ tích hợp thành công trong production.

Sau bài học, bạn có thể:

- Giải thích hợp đồng giữa provider và consumer gồm những gì.
- Phân biệt contract testing với unit test, integration test và end-to-end test.
- Xác định kỳ vọng tối thiểu mà consumer thực sự cần.
- Xây dựng contract cho API đồng bộ và thông điệp bất đồng bộ.
- Xác minh provider đáp ứng contract bằng provider states và dữ liệu kiểm thử.
- Tích hợp contract verification vào CI và quản lý tương thích phiên bản.
- Xử lý thay đổi phá vỡ, deprecation và nhiều consumer cùng sử dụng một provider.
- Nhận diện giới hạn của contract testing và bổ sung loại kiểm thử phù hợp.

## 1. Hợp đồng là ranh giới cộng tác

Một hợp đồng cộng tác mô tả những điều hai thành phần cam kết với nhau. Với API HTTP, hợp đồng có thể bao gồm:

- Phương thức và đường dẫn request.
- Header, query parameter và kiểu dữ liệu body.
- Trạng thái HTTP có thể trả về.
- Cấu trúc response và ý nghĩa các trường.
- Quy tắc xác thực, phân quyền và lỗi.
- Ngữ nghĩa như đơn vị tiền tệ, múi giờ, tính nullable và thứ tự.
- Giới hạn tương thích giữa các phiên bản.

Với message hoặc event, hợp đồng còn mô tả event type, schema, metadata, delivery semantics, partition key, thứ tự và cách consumer xử lý message trùng.

Ví dụ, Reporting Service là consumer của Order Service:

~~~mermaid
flowchart LR
    C[Reporting consumer] -->|GET /orders/{id}| P[Order provider]
    P -->|Order response| C
    C -. publishes expectations .-> K[Contract]
    P -. verifies .-> K
~~~

Consumer cần biết thông tin đơn hàng để hiển thị báo cáo. Nó không cần biết provider dùng JPA, PostgreSQL, cache hay framework nào. Contract test nên kiểm tra những gì consumer quan sát được qua ranh giới, không kiểm tra lớp repository nội bộ của provider.

Một hợp đồng tốt diễn đạt rõ phần nào là cam kết và phần nào có thể thay đổi. Ví dụ, consumer có thể phụ thuộc vào trường orderId và total, nhưng không phụ thuộc vào thứ tự các trường JSON hoặc một thuộc tính debug không được công bố.

## 2. Phân biệt contract testing với các loại kiểm thử khác

Các loại kiểm thử có mục tiêu khác nhau và bổ sung cho nhau:

| Loại kiểm thử | Phạm vi | Câu hỏi chính |
|---|---|---|
| Unit test | Một hàm hoặc lớp | Logic riêng có đúng không? |
| Integration test | Một thành phần cùng hạ tầng thật hoặc giả lập gần thật | Adapter có giao tiếp đúng với database, broker hoặc framework không? |
| Contract test | Ranh giới provider-consumer | Provider có đáp ứng kỳ vọng consumer không? |
| End-to-end test | Nhiều thành phần trong luồng thực tế | Một hành trình người dùng có hoàn thành không? |
| Schema compatibility test | Các phiên bản schema | Schema mới có tương thích với consumer hoặc dữ liệu cũ không? |

Contract test thường nhanh hơn và ổn định hơn một end-to-end test lớn vì nó chỉ kiểm tra một hợp đồng tại một ranh giới. Nhưng nó không thay thế end-to-end test cho các luồng nghiệp vụ quan trọng.

Ví dụ, contract test có thể xác nhận Order Service trả response đúng cấu trúc. Nó không chứng minh rằng thao tác đặt hàng đã trừ tồn kho, thu tiền và ghi sổ đúng thứ tự. Những quy tắc đó cần unit, integration hoặc end-to-end test phù hợp.

## 3. Consumer mô tả kỳ vọng thực sự sử dụng

Trong consumer-driven contract testing, consumer tạo contract từ những request và response mà nó cần. Kỳ vọng nên tối thiểu và có chủ đích.

Giả sử Reporting Service gọi API:

~~~http
GET /orders/O-1042
Accept: application/json
~~~

Consumer chỉ dùng mã đơn, trạng thái và tổng tiền:

~~~json
{
  "orderId": "O-1042",
  "status": "PLACED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
~~~

Một contract phù hợp xác nhận:

- Request dùng GET và đúng đường dẫn.
- Provider trả trạng thái 200 cho một đơn tồn tại.
- Response có orderId, status và total.
- total.amount là số và total.currency là chuỗi theo schema đã công bố.
- Các giá trị có ý nghĩa theo ngữ nghĩa đã thống nhất.

Không nên đưa mọi trường provider có thể trả vào contract nếu consumer không sử dụng chúng. Nếu contract yêu cầu cả trường nội bộ không liên quan, provider sẽ bị khóa vào cấu trúc hiện tại mà không có lợi ích cho consumer.

Ngược lại, không nên kiểm tra quá lỏng. Nếu consumer cần currency để diễn giải total, chỉ xác nhận total là một object bất kỳ sẽ bỏ sót một phần quan trọng của hợp đồng.

### 3.1. Kỳ vọng cụ thể và matcher

Một contract có thể dùng giá trị mẫu cố định hoặc matcher theo kiểu dữ liệu và định dạng.

- Giá trị cố định hữu ích khi giá trị có ngữ nghĩa quan trọng, ví dụ status phải là PLACED.
- Matcher kiểu dữ liệu hữu ích khi ID có thể thay đổi nhưng luôn là chuỗi.
- Matcher định dạng hữu ích khi timestamp cần theo ISO-8601.
- Matcher tập hợp hữu ích khi consumer chỉ cần một phần tử thỏa điều kiện, thay vì phụ thuộc toàn bộ thứ tự.

Chỉ dùng matcher rộng khi consumer thực sự chấp nhận mọi giá trị thuộc kiểu đó. Nếu consumer chỉ hỗ trợ một tập trạng thái nhất định, contract nên thể hiện tập trạng thái hợp lệ.

## 4. Consumer test tạo contract từ cách sử dụng

Một quy trình consumer test thường có các bước:

1. Tạo một ví dụ request mà consumer thực sự gửi.
2. Khai báo response tối thiểu mà consumer cần.
3. Chạy consumer adapter hoặc client với mock provider do công cụ contract tạo.
4. Xác nhận consumer xử lý response và lỗi theo kỳ vọng.
5. Xuất contract artifact để provider xác minh.

Ví dụ minh họa bằng Java, lược giản theo phong cách contract DSL:

~~~java
@Pact(consumer = "reporting-service", provider = "order-service")
RequestResponsePact orderDetails(PactDslWithProvider builder) {
    return builder
        .given("an order with id O-1042 exists")
        .uponReceiving("a request for order details")
        .path("/orders/O-1042")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(newJsonBody(o -> {
            o.stringType("orderId", "O-1042");
            o.stringValue("status", "PLACED");
            o.object("total", total -> {
                total.numberType("amount", 250000);
                total.stringValue("currency", "VND");
            });
        }))
        .toPact();
}
~~~

Đây là ví dụ khái niệm; cú pháp chính xác tùy thư viện và phiên bản. Điều quan trọng là contract phản ánh request/response của consumer và không ràng buộc provider vào implementation nội bộ.

Consumer test cũng nên xác nhận client ánh xạ dữ liệu đúng vào kiểu của consumer. Nếu contract pass nhưng consumer parser vẫn lỗi do mapping sai, kiểm thử phía consumer sẽ giúp phát hiện.

## 5. Provider verification xác nhận khả năng đáp ứng contract

Provider verification chạy contract đã được consumer công bố đối với provider thật ở mức ứng dụng hoặc adapter. Công cụ thường khởi động provider trong test mode, thiết lập dữ liệu cần thiết và gửi request được mô tả trong contract.

Provider cần kiểm tra:

- Endpoint và phương thức có tồn tại.
- Response status và header đúng.
- Body đáp ứng schema và matcher.
- Các trường bắt buộc có mặt.
- Ngữ nghĩa của giá trị đúng trong trạng thái dữ liệu được thiết lập.
- Lỗi được trả theo hợp đồng khi điều kiện tương ứng xảy ra.

Ví dụ, provider verification có thể gọi endpoint Order Service sau khi tạo fixture cho đơn hàng O-1042. Test xác nhận response có trạng thái PLACED và total đúng theo dữ liệu đã tạo.

Không nên chỉ mock controller hoặc repository đến mức test không đi qua phần ứng dụng cần xác minh. Provider verification phải thực thi đủ đường đi để xác nhận hợp đồng công khai, nhưng không nhất thiết khởi động mọi dịch vụ production.

## 6. Provider states chuẩn bị điều kiện kiểm thử

Một contract thường mô tả các tình huống như:

- Đơn hàng có tồn tại.
- Đơn hàng không tồn tại.
- Người gọi không có quyền truy cập.
- Đơn hàng đã bị hủy.
- Một sản phẩm không còn khả dụng.

Provider state là cách thiết lập điều kiện để xác minh mỗi tương tác. Nó không nên được hiểu là API production mới.

Ví dụ minh họa:

~~~java
@State("an order with id O-1042 exists")
void orderExists() {
    repository.save(samplePlacedOrder("O-1042"));
}

@State("an order with id O-4040 does not exist")
void orderDoesNotExist() {
    repository.deleteById("O-4040");
}
~~~

Mỗi provider state cần:

- Tạo dữ liệu xác định và cô lập.
- Không phụ thuộc thứ tự chạy test.
- Có thể chạy lặp lại.
- Dọn dữ liệu hoặc dùng database riêng cho test.
- Thiết lập điều kiện nghiệp vụ thực sự cần thiết.

Tránh dùng dữ liệu production hoặc môi trường chia sẻ không kiểm soát. Test sẽ trở nên flaky nếu state còn sót từ lần chạy trước hoặc một test khác sửa cùng dữ liệu.

## 7. Kiểm tra cả response lỗi và điều kiện biên

Consumer thường chỉ kiểm tra đường thành công, nhưng lỗi cũng là một phần của contract. Ví dụ:

| Tình huống | Kết quả cần thống nhất |
|---|---|
| Đơn hàng tồn tại | 200 với representation đã công bố |
| Đơn hàng không tồn tại | 404 theo quy ước API |
| Thiếu xác thực | 401 |
| Không đủ quyền | 403 |
| Request sai định dạng | 400 hoặc 422 theo quy ước |
| Provider tạm thời không sẵn sàng | 5xx hoặc lỗi transport theo hợp đồng |

Consumer cần biết nó nên phản ứng thế nào khi nhận mỗi kết quả. Provider cần duy trì ngữ nghĩa ổn định, không đổi 404 thành 200 với body rỗng nếu consumer đang dựa vào 404 để phân biệt không tồn tại.

Không nhất thiết đưa mọi mã lỗi kỹ thuật vào contract của mọi consumer. Chỉ mô tả các trường hợp consumer cần xử lý. Nhưng những lỗi ảnh hưởng đến luồng nghiệp vụ hoặc retry nên được xác định rõ.

## 8. Contract cho API bất đồng bộ và event

Contract testing không chỉ dành cho HTTP. Với message hoặc event, contract có thể xác định:

- Event type và schema version.
- Tên và kiểu dữ liệu trường.
- Trường bắt buộc, tùy chọn và giá trị mặc định.
- Metadata như eventId, occurredAt, aggregateVersion.
- Partition key hoặc khóa định tuyến nếu thứ tự quan trọng.
- Quy tắc tương thích và cách xử lý trường chưa biết.

Ví dụ event:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "evt-901",
  "occurredAt": "2026-12-11T10:00:00Z",
  "payload": {
    "orderId": "O-1042",
    "total": {
      "amount": 250000,
      "currency": "VND"
    }
  }
}
~~~

Consumer Analytics có thể chỉ dùng orderId và total. Consumer Notification có thể cần orderId và customerContact. Nếu mỗi consumer có nhu cầu khác nhau, contract nên thể hiện đúng các trường mà từng consumer dựa vào hoặc một schema event công bố chung với quy tắc tương thích rõ ràng.

Với event, cần kiểm tra cả producer serialization và consumer deserialization. Schema registry có thể hỗ trợ kiểm tra tương thích schema, nhưng không tự xác nhận ngữ nghĩa nghiệp vụ hoặc logic xử lý của consumer.

## 9. Quản lý nhiều consumer của cùng một provider

Một provider có thể phục vụ nhiều consumer với các kỳ vọng khác nhau. Thay đổi an toàn cho consumer A chưa chắc an toàn cho consumer B.

Ví dụ:

| Consumer | Trường sử dụng | Mục đích |
|---|---|---|
| Reporting | orderId, status, total | Báo cáo đơn hàng |
| Notification | orderId, customerContact | Gửi xác nhận |
| Analytics | total, currency, occurredAt | Tổng hợp doanh thu |
| Fulfillment | orderId, deliveryAddress, lines | Chuẩn bị giao hàng |

Provider cần biết những contract đang được hỗ trợ. Mỗi consumer chỉ nên công bố kỳ vọng cần thiết. Khi provider thay đổi, CI có thể chạy toàn bộ contract đang hoạt động để phát hiện consumer bị ảnh hưởng.

Cần quản lý vòng đời contract:

- Ai sở hữu contract và consumer?
- Contract nào còn được triển khai?
- Phiên bản consumer nào đang chạy?
- Khi nào contract cũ có thể được retire?
- Provider hỗ trợ các phiên bản song song trong bao lâu?

Contract không còn được dùng nên được loại bỏ có kiểm soát. Nếu giữ mãi contract của consumer đã ngừng hoạt động, provider bị ràng buộc bởi lịch sử không còn giá trị.

## 10. Đưa contract verification vào CI/CD

Contract test có giá trị lớn khi chạy tự động trước khi thay đổi được triển khai.

Một pipeline điển hình:

~~~mermaid
flowchart TD
    A[Consumer change] --> B[Consumer contract test]
    B --> C[Publish contract artifact]
    C --> D[Provider verification]
    D --> E{All active contracts pass?}
    E -->|Yes| F[Allow compatible deployment]
    E -->|No| G[Block or investigate change]
~~~

Có thể tổ chức pipeline theo các bước:

1. Consumer chạy test và tạo contract artifact.
2. Artifact được version hóa và lưu ở nơi provider truy cập được.
3. Provider build chạy verification với các contract đang hoạt động.
4. CI tổng hợp kết quả theo provider version, consumer version và môi trường.
5. Deployment gate kiểm tra những tổ hợp phiên bản cần cùng tồn tại.
6. Khi contract thay đổi, nhóm review tác động và kế hoạch rollout.

Nếu provider verification chỉ chạy với contract mới nhất, nó có thể bỏ sót consumer cũ vẫn đang chạy production. Nên xác định tập phiên bản consumer được hỗ trợ và kiểm tra provider với tập đó.

Với nhiều dịch vụ, một contract broker hoặc kho artifact có thể giúp quản lý phiên bản và truy vấn khả năng tương thích. Dù dùng công cụ nào, cần có owner và chính sách retire contract.

## 11. Kiểm tra ma trận tương thích phiên bản

Trong quá trình rolling deployment, phiên bản cũ và mới của provider/consumer có thể cùng tồn tại. Chỉ kiểm tra cặp phiên bản mới nhất là chưa đủ.

Ví dụ ma trận:

| Provider | Consumer | Kỳ vọng |
|---|---|---|
| Provider v1 | Consumer v1 | Đang hoạt động |
| Provider v2 | Consumer v1 | Phải tiếp tục tương thích trong rollout |
| Provider v2 | Consumer v2 | Tương tác mới hoạt động |
| Provider v3 | Consumer v1 | Có thể không còn hỗ trợ sau thời hạn deprecation |
| Provider v3 | Consumer v2 | Phải tương thích nếu còn trong phạm vi hỗ trợ |

Ma trận thực tế phụ thuộc chiến lược triển khai và thời gian hỗ trợ phiên bản. Mục tiêu là biết chính xác những tổ hợp nào được phép chạy cùng lúc.

Một thay đổi phá vỡ nên có kế hoạch:

1. Công bố contract mới hoặc version mới.
2. Triển khai provider có thể phục vụ cả contract cũ và mới.
3. Nâng cấp consumer theo từng nhóm.
4. Quan sát mức sử dụng contract cũ.
5. Ngừng hỗ trợ contract cũ sau khi xác nhận consumer đã chuyển.
6. Xóa code tương thích trong một thay đổi riêng.

Không xóa contract cũ chỉ vì consumer mới đã pass ở staging. Cần có bằng chứng các consumer được hỗ trợ trong production đã chuyển.

## 12. Contract test nên kiểm tra điều gì và không kiểm tra điều gì?

Một contract test tốt tập trung vào hành vi quan sát được tại ranh giới:

Nên kiểm tra:

- Request/response shape và kiểu dữ liệu.
- Header, status và lỗi có ý nghĩa.
- Trường bắt buộc và ngữ nghĩa consumer sử dụng.
- Serialization/deserialization.
- Quy tắc tương thích schema.
- Các provider state quan trọng.
- Quy tắc version và deprecation nếu có.

Không nên dùng contract test để kiểm tra:

- Cấu trúc bảng hoặc repository nội bộ nếu không phải hợp đồng công khai.
- Từng lời gọi hàm bên trong provider.
- Thuật toán nghiệp vụ phức tạp không thuộc phạm vi hợp đồng.
- Hiệu năng dưới tải lớn.
- Độ sẵn sàng thực tế của production.
- Toàn bộ hành trình qua mọi dịch vụ.

Một contract quá chặt sẽ làm provider khó refactor. Một contract quá lỏng không bảo vệ consumer. Hãy bắt đầu từ câu hỏi: consumer cần điều gì để hoạt động đúng và provider cam kết điều gì?

## 13. Phân biệt contract test với mock test thông thường

Một unit test dùng mock có thể xác nhận consumer gọi interface theo kỳ vọng, nhưng mock do nhóm consumer tự định nghĩa không chứng minh provider thật đáp ứng interface đó.

Ví dụ, consumer mock có thể trả trường currency dù provider đã xóa trường này. Unit test vẫn pass vì mock không được đồng bộ với provider.

Contract testing kết nối kỳ vọng consumer với verification của provider bằng một artifact được chia sẻ. Nhờ đó, hai phía có bằng chứng về cùng một hợp đồng.

Mock vẫn hữu ích cho unit test. Contract test bổ sung một kiểm tra độc lập giữa hai thành phần. Integration test lại xác nhận adapter hoạt động với công nghệ thật. Mỗi loại giải quyết một rủi ro khác nhau.

## 14. Tổ chức test data và môi trường provider verification

Provider verification cần dữ liệu lặp lại được. Có thể dùng:

- Database riêng cho test.
- Fixture hoặc factory tạo dữ liệu.
- Transaction rollback khi phù hợp.
- Test container cho database hoặc broker nếu cần kiểm chứng adapter.
- Stub dependency ngoài không thuộc contract đang kiểm tra.

Không nên để provider verification phụ thuộc vào một môi trường staging đang được nhiều nhóm dùng chung mà không có cách cô lập dữ liệu. Điều đó dễ gây test flaky, khó tái hiện và vô tình kiểm tra trạng thái của nhóm khác.

Nếu provider cần gọi một dependency khác để trả response, hãy quyết định phạm vi kiểm thử. Contract của Order provider có thể mock Payment provider nếu Payment không thuộc hợp đồng đang xác minh. Nếu mục tiêu là xác minh tích hợp thực tế giữa hai provider, hãy có integration test riêng.

## 15. Quản lý thay đổi phá vỡ và deprecation

Một thay đổi có thể phá vỡ consumer ngay cả khi JSON schema vẫn hợp lệ. Ví dụ:

- total đổi từ giá sau giảm giá thành giá trước giảm giá.
- timestamp đổi từ UTC sang local time nhưng giữ kiểu chuỗi.
- trạng thái CANCELLED được dùng thay cho REFUNDED.
- 404 đổi thành 200 với body rỗng.
- API bắt đầu yêu cầu một header mới.
- Event được phát trước commit thay vì sau commit.

Đây là thay đổi ngữ nghĩa và cần được xem như thay đổi hợp đồng.

Quy trình deprecation nên gồm:

1. Công bố trường, endpoint hoặc event version sắp ngừng.
2. Thông báo consumer và thời hạn chuyển đổi.
3. Đo mức sử dụng phiên bản cũ.
4. Hỗ trợ song song trong khoảng thời gian hợp lý.
5. Xác nhận các consumer đã chuyển hoặc có ngoại lệ được phê duyệt.
6. Gỡ hợp đồng cũ và test liên quan.

Không nên dựa vào tài liệu thông báo mà thiếu telemetry. Một consumer có thể không còn được nhóm hiện tại biết đến nhưng vẫn chạy theo lịch hoặc trong một hệ thống đối tác.

## 16. Những giới hạn và rủi ro của contract testing

Contract testing có thể tạo cảm giác an toàn giả nếu phạm vi hoặc cách quản lý không đúng.

Một số giới hạn:

- Contract chỉ phản ánh những kỳ vọng đã được khai báo; consumer bỏ sót một trường quan trọng thì test không tự phát hiện.
- Provider verification có thể dùng fixture quá đơn giản, không phản ánh các điều kiện nghiệp vụ thực.
- Contract test không xác minh hiệu năng, bảo mật toàn diện hoặc khả năng chịu lỗi.
- Nhiều contract trùng lặp làm CI chậm và tăng chi phí bảo trì.
- Consumer contract quá chi tiết có thể ngăn provider thay đổi implementation.
- Không quản lý consumer cũ khiến provider phải hỗ trợ vô thời hạn.
- Test pass không chứng minh môi trường deploy, cấu hình, DNS hoặc quyền truy cập production đúng.

Hãy dùng contract test cùng unit, integration, security, performance và end-to-end test theo rủi ro. Không cần chạy toàn bộ test lớn ở mọi commit nếu pipeline có thể chia giai đoạn, nhưng các kiểm tra tương thích quan trọng phải chạy trước deployment.

## 17. Quy trình thiết kế và review một contract test

Khi một consumer bắt đầu phụ thuộc vào provider, hãy thực hiện:

1. **Xác định consumer và provider:** ghi rõ bên nào sử dụng và bên nào sở hữu hợp đồng.
2. **Mô tả use case:** consumer gọi API hoặc nhận event để làm gì?
3. **Liệt kê kỳ vọng tối thiểu:** request, response, lỗi, trường dữ liệu và ngữ nghĩa.
4. **Tạo consumer contract:** sinh artifact từ test cách consumer thực sự sử dụng.
5. **Thiết lập provider states:** tạo dữ liệu cho các trường hợp thành công, không tìm thấy và lỗi cần thiết.
6. **Chạy provider verification:** xác nhận provider đáp ứng contract trên implementation thật ở mức phù hợp.
7. **Kiểm tra tương thích phiên bản:** bao gồm các consumer version còn được hỗ trợ.
8. **Đưa vào CI:** chạy khi consumer contract hoặc provider thay đổi.
9. **Theo dõi deprecation:** biết consumer nào còn dùng hợp đồng cũ.
10. **Bổ sung test khác:** integration hoặc end-to-end cho hành vi không thể chứng minh bằng contract.

Checklist review:

| Câu hỏi | Tiêu chí tốt |
|---|---|
| Contract có đại diện cho consumer thật không? | Có owner và use case cụ thể |
| Có chỉ kiểm tra trường cần dùng không? | Không ràng buộc chi tiết thừa |
| Ngữ nghĩa dữ liệu đã rõ chưa? | Đơn vị, timezone, trạng thái và null được định nghĩa |
| Provider states có tái lập được không? | Dữ liệu cô lập, chạy lặp không phụ thuộc thứ tự |
| Có kiểm tra lỗi quan trọng không? | Consumer biết cách xử lý tình huống biên |
| CI có kiểm tra consumer còn hoạt động không? | Không chỉ chạy contract mới nhất |
| Có chính sách retire contract không? | Có telemetry, owner và thời hạn |
| Có test bổ sung cho phần contract không bao phủ không? | Unit, integration và end-to-end theo rủi ro |

## 18. Những sai lầm thường gặp

**Chỉ viết contract từ phía provider.** Provider có thể công bố nhiều trường không cần thiết và không biết consumer thực sự dựa vào điều gì. Hãy thu thập kỳ vọng từ consumer.

**Để consumer tự mock mà không verify provider.** Mock có thể lệch khỏi API thật. Chia sẻ contract artifact và chạy provider verification.

**Kiểm tra mọi trường response.** Contract trở nên quá chặt và cản trở refactor. Chỉ kiểm tra phần consumer thực sự sử dụng và ngữ nghĩa cần bảo vệ.

**Chỉ kiểm tra status 200.** Consumer có thể vẫn lỗi vì kiểu dữ liệu, trường thiếu hoặc ngữ nghĩa sai. Kiểm tra cấu trúc và giá trị có ý nghĩa.

**Bỏ qua lỗi và trường hợp biên.** Consumer có thể không xử lý được 404, 401, timeout hoặc trạng thái nghiệp vụ. Mô tả những kết quả mà consumer cần phân biệt.

**Chỉ verify với phiên bản consumer mới nhất.** Consumer cũ có thể vẫn chạy trong production. Kiểm tra các phiên bản còn được hỗ trợ.

**Coi contract test là end-to-end test.** Contract pass không chứng minh toàn bộ luồng nghiệp vụ. Dùng thêm kiểm thử ở phạm vi phù hợp.

**Không retire contract cũ.** Hợp đồng không còn dùng vẫn giữ provider trong trạng thái tương thích lâu dài. Dùng telemetry và thời hạn deprecation.

**Đưa chi tiết nội bộ vào contract.** Tên bảng, thứ tự gọi repository hoặc kiểu ORM không phải hợp đồng consumer. Kiểm tra hành vi quan sát được tại ranh giới.

## Kết luận

Contract testing xác minh provider đáp ứng những kỳ vọng mà consumer thực sự sử dụng qua một ranh giới cộng tác. Consumer test tạo contract, provider verification kiểm tra contract trên implementation của provider, và CI xác nhận các phiên bản cần cùng tồn tại vẫn tương thích. Hợp đồng nên đủ cụ thể để bảo vệ request, response, lỗi và ngữ nghĩa, nhưng không chứa chi tiết triển khai không cần thiết. Kết hợp contract test với unit, integration và end-to-end test giúp phát hiện breaking change sớm, giữ consumer và provider có thể phát triển độc lập trong phạm vi cam kết rõ ràng.
