# Cân bằng tự chủ của thành phần với khả năng hiểu toàn bộ luồng xử lý

Một hệ thống được chia thành nhiều thành phần để mỗi phần có thể phát triển và thay đổi trong phạm vi trách nhiệm của mình. Tuy nhiên, người dùng không trải nghiệm từng thành phần riêng lẻ. Họ trải nghiệm một kết quả xuyên suốt: đặt hàng thành công, nhận được thanh toán, tra cứu được trạng thái hoặc hoàn tất một quy trình nghiệp vụ.

Vì vậy, thiết kế liên kết lỏng cần cân bằng hai khả năng:

- **Tự chủ của thành phần:** một thành phần sở hữu trách nhiệm và dữ liệu của mình, có thể thay đổi cách triển khai trong giới hạn hợp đồng ổn định, và không buộc các thành phần không liên quan phải thay đổi theo.
- **Khả năng hiểu toàn bộ luồng xử lý:** nhóm phát triển và vận hành có thể giải thích một yêu cầu đi qua những bước nào, dữ liệu và trạng thái thay đổi ra sao, lỗi được xử lý thế nào và kết quả cuối cùng được tạo ra bởi những thành phần nào.

Tự chủ quá ít khiến thay đổi lan rộng và các thành phần phụ thuộc vào chi tiết nội bộ của nhau. Tự chủ thiếu sự phối hợp khiến luồng nghiệp vụ bị phân mảnh, khó theo dõi và khó khôi phục khi có lỗi. Bài học này trình bày cách thiết kế ranh giới, hợp đồng, điều phối và khả năng quan sát để giữ được cả hai khả năng.

## 1. Hiểu đúng hai mục tiêu

### 1.1. Tự chủ của thành phần có nghĩa gì?

Một thành phần có mức tự chủ phù hợp thường có các đặc điểm:

- **Trách nhiệm rõ:** có thể mô tả kết quả nghiệp vụ mà thành phần chịu trách nhiệm.
- **Quyền sở hữu dữ liệu:** thành phần bảo vệ dữ liệu và các bất biến thuộc phạm vi của nó.
- **Hợp đồng ổn định:** thành phần khác sử dụng API, interface hoặc sự kiện đã được công bố.
- **Ẩn chi tiết triển khai:** bên sử dụng không cần biết thành phần dùng thư viện, cấu trúc dữ liệu hoặc công nghệ lưu trữ nào.
- **Thay đổi có giới hạn:** thay đổi nội bộ ít làm phát sinh thay đổi ở bên sử dụng nếu hợp đồng vẫn giữ nguyên.
- **Khả năng kiểm thử riêng:** hành vi của thành phần có thể được kiểm tra qua hợp đồng và các phụ thuộc được kiểm soát.

Trong hệ thống phân tán, tự chủ còn có thể bao gồm khả năng triển khai, mở rộng và phục hồi độc lập. Tuy nhiên, một module trong cùng ứng dụng cũng có thể tự chủ về mặt thiết kế dù vẫn được đóng gói và phát hành cùng ứng dụng.

Tự chủ không có nghĩa là thành phần tự quyết mọi quy tắc xuyên suốt quy trình. Một dịch vụ Kho có quyền quyết định cách giữ hàng và bảo vệ tồn kho; nó không nên tự quyết định toàn bộ quy trình thanh toán, xác nhận đơn và gửi thông báo.

### 1.2. Hiểu toàn bộ luồng xử lý có nghĩa gì?

Hiểu toàn bộ luồng không đòi hỏi mọi người phải biết từng dòng mã nội bộ. Nhóm cần nắm được:

1. Yêu cầu nghiệp vụ bắt đầu ở đâu và điều kiện nào kích hoạt nó.
2. Những thành phần nào tham gia và trách nhiệm của từng thành phần.
3. Các hợp đồng hoặc thông điệp được trao đổi giữa chúng.
4. Dữ liệu và trạng thái thay đổi tại những bước nào.
5. Điều gì xảy ra khi một bước thất bại, bị timeout hoặc được thử lại.
6. Khi nào quy trình được xem là hoàn tất và người dùng nhận kết quả bằng cách nào.

Khả năng hiểu toàn bộ luồng là hiểu mối quan hệ giữa các thành phần ở mức nghiệp vụ và vận hành. Mỗi thành phần vẫn có thể ẩn cách thực hiện nội bộ.

### 1.3. Hai mục tiêu bổ sung cho nhau

| Góc nhìn | Tự chủ của thành phần | Hiểu toàn bộ luồng |
|---|---|---|
| Trách nhiệm | Ranh giới trách nhiệm của từng phần | Cách các trách nhiệm phối hợp tạo ra kết quả |
| Dữ liệu | Quyền sở hữu và bất biến cục bộ | Dữ liệu được chuyển đổi hoặc đồng bộ qua các bước |
| Giao tiếp | Hợp đồng nhỏ và ổn định | Trình tự, điều kiện và ý nghĩa của giao tiếp |
| Thay đổi | Giới hạn tác động trong thành phần | Nhận biết phần nào của quy trình có thể bị ảnh hưởng |
| Lỗi | Cô lập và xử lý lỗi tại ranh giới | Hiểu lỗi lan truyền và cách quy trình phục hồi |
| Kiểm thử | Kiểm thử riêng và contract test | Kiểm thử luồng nghiệp vụ xuyên các ranh giới |

Một bản đồ thành phần chỉ mô tả từng hộp sẽ không đủ để hiểu luồng. Một sơ đồ chỉ mô tả một chuỗi lời gọi mà không thể hiện quyền sở hữu cũng không đủ để đánh giá tự chủ. Cần kết hợp cả hai góc nhìn.

## 2. Chọn ranh giới theo trách nhiệm nghiệp vụ

### 2.1. Bắt đầu từ năng lực và quy tắc nghiệp vụ

Ranh giới thành phần nên được hình thành từ nhóm trách nhiệm có liên quan và những quy tắc cần được bảo vệ cùng nhau. Ví dụ trong một hệ thống bán hàng:

- **Đơn hàng:** tiếp nhận yêu cầu, quản lý trạng thái đơn và thông tin dòng hàng.
- **Kho:** xác nhận số lượng khả dụng, giữ hàng, giải phóng hoặc xuất hàng.
- **Thanh toán:** tạo yêu cầu thanh toán, nhận kết quả và quản lý trạng thái giao dịch.
- **Thông báo:** chuyển sự kiện nghiệp vụ thành thông báo qua kênh phù hợp.

Mỗi phần có dữ liệu và quy tắc riêng. Quy trình tạo đơn phối hợp chúng để đạt kết quả chung.

Không nên tách thành phần chỉ vì hai nhóm mã nằm ở hai thư mục, dùng hai framework hoặc có hai bảng dữ liệu. Cũng không nên gom mọi bước vào một dịch vụ duy nhất chỉ để việc điều phối dễ nhìn. Hãy tìm ranh giới nơi trách nhiệm, dữ liệu sở hữu và lý do thay đổi có tính gắn kết.

### 2.2. Tách quyền quyết định cục bộ khỏi quyết định xuyên quy trình

Có hai loại quyết định thường cần phân biệt:

- **Quyết định cục bộ:** thuộc quy tắc của một thành phần. Ví dụ, Kho quyết định có thể giữ hàng hay không dựa trên tồn kho và chính sách giữ hàng.
- **Quyết định xuyên quy trình:** quyết định bước tiếp theo của một hành trình nghiệp vụ. Ví dụ, chỉ xác nhận đơn sau khi đã giữ hàng và được thanh toán chấp thuận.

Thành phần sở hữu quy tắc cục bộ phải giữ quyền thực thi quy tắc đó. Một bộ điều phối quy trình có thể quyết định gọi bước nào tiếp theo, nhưng không nên truy cập trực tiếp dữ liệu nội bộ để tự thực hiện quy tắc của Kho hoặc Thanh toán.

### 2.3. Tránh ranh giới giả

Một thành phần có tên riêng nhưng mọi quyết định đều được thực hiện ở nơi khác chưa chắc có quyền sở hữu thực sự. Những dấu hiệu cần xem xét:

- Một service chỉ chuyển tiếp dữ liệu và không bảo vệ bất kỳ hợp đồng hay quy tắc nào.
- Nhiều thành phần cùng sửa một bảng để hoàn thành một nghiệp vụ.
- Một thành phần điều phối phải hiểu các trường nội bộ của tất cả dịch vụ.
- Bên sử dụng phải biết thứ tự gọi nội bộ hoặc cấu trúc dữ liệu riêng của bên cung cấp.
- Một thay đổi trong quy tắc của Kho buộc API, Thanh toán và Thông báo sửa mã dù hợp đồng không thay đổi.

Khi gặp các dấu hiệu này, hãy xác định lại quyền sở hữu và thu hẹp hợp đồng giữa các thành phần.

## 3. Làm cho luồng nghiệp vụ dễ hiểu

### 3.1. Dùng mô hình luồng ở mức nghiệp vụ

Một sơ đồ luồng nên thể hiện các bước quan trọng, quyết định và kết quả có ý nghĩa với người dùng. Không cần đưa mọi hàm hoặc lớp vào sơ đồ.

Ví dụ, quy trình tạo đơn có thể được mô tả:

~~~mermaid
flowchart TD
    A[Khách hàng gửi yêu cầu đặt hàng] --> B[Kiểm tra yêu cầu]
    B --> C[Giữ hàng]
    C --> D{Giữ hàng thành công?}
    D -->|Không| E[Từ chối đơn]
    D -->|Có| F[Ủy quyền thanh toán]
    F --> G{Thanh toán được chấp thuận?}
    G -->|Không| H[Giải phóng hàng]
    H --> I[Đánh dấu đơn thất bại]
    G -->|Có| J[Xác nhận đơn]
    J --> K[Phát sự kiện OrderConfirmed]
    K --> L[Gửi thông báo]
~~~

Sơ đồ này cho biết hành trình nghiệp vụ, nhưng chưa mô tả chính xác giao thức hay chi tiết lưu trữ. Những chi tiết đó thuộc sơ đồ thành phần, hợp đồng hoặc tài liệu triển khai.

### 3.2. Ghi trạng thái và chuyển trạng thái

Với quy trình nhiều bước, trạng thái giúp nhóm hiểu hệ thống đang ở đâu và bước nào còn phải thực hiện. Ví dụ:

| Trạng thái | Ý nghĩa | Chuyển tiếp có thể xảy ra |
|---|---|---|
| RECEIVED | Đã nhận yêu cầu | VALIDATING |
| VALIDATING | Đang kiểm tra dữ liệu và điều kiện | RESERVING hoặc REJECTED |
| RESERVING | Đang yêu cầu giữ hàng | RESERVED hoặc REJECTED |
| RESERVED | Hàng đã được giữ | AUTHORIZING_PAYMENT |
| AUTHORIZING_PAYMENT | Đang chờ kết quả thanh toán | CONFIRMED hoặc COMPENSATING |
| COMPENSATING | Đang thực hiện thao tác bù | FAILED hoặc MANUAL_REVIEW |
| CONFIRMED | Đơn được xác nhận | Hoàn tất luồng tạo đơn |
| FAILED | Quy trình thất bại | Có thể cho phép khởi tạo yêu cầu mới theo chính sách |

Tên trạng thái và chuyển tiếp phải phản ánh nghiệp vụ thực tế. Không nên dùng một trường boolean duy nhất nếu nó làm mất thông tin về bước đang xử lý, lỗi hoặc thao tác bù.

Đối với quy trình bất đồng bộ, trạng thái còn giúp xử lý trường hợp một bước đã gửi yêu cầu nhưng chưa nhận được phản hồi. Timeout không luôn có nghĩa là thao tác thất bại: dịch vụ nhận yêu cầu có thể đã hoàn tất nhưng phản hồi bị mất. Vì vậy, cần có cách tra cứu kết quả, idempotency hoặc cơ chế đối soát.

### 3.3. Duy trì một nguồn thông tin về quy trình

Thông tin luồng có thể được mô tả ở nhiều nơi: tài liệu nghiệp vụ, workflow definition, mã điều phối, event schema, dashboard và runbook. Nếu các mô tả mâu thuẫn, nhóm khó hiểu hành vi thật.

Hãy xác định nguồn có thẩm quyền cho từng loại thông tin:

- Quy tắc nghiệp vụ được sở hữu bởi domain component.
- Thứ tự và trạng thái quy trình được mô tả trong workflow hoặc process manager.
- Cấu trúc giao tiếp được định nghĩa trong API hoặc event contract.
- Quan hệ triển khai được mô tả trong cấu hình triển khai.
- Hành vi vận hành và phục hồi được ghi trong runbook.

Có thể có nhiều tài liệu, nhưng mỗi loại thông tin cần một nơi chịu trách nhiệm cập nhật.

## 4. Chọn cách phối hợp giữa các thành phần

Hai cách phối hợp thường gặp là điều phối tập trung ở mức quy trình và phối hợp qua sự kiện. Chúng có thể kết hợp trong cùng một hệ thống.

### 4.1. Điều phối qua một process manager

Một process manager hoặc workflow coordinator theo dõi tiến trình nghiệp vụ và gọi các hợp đồng cần thiết theo thứ tự. Nó thường phù hợp khi:

- Quy trình có nhiều bước tuần tự hoặc có nhánh quyết định.
- Cần theo dõi trạng thái dài hạn.
- Có thao tác bù khi một bước sau thất bại.
- Nhóm cần một nơi rõ ràng để giải thích tiến trình tổng thể.

Ví dụ, process manager biết rằng phải giữ hàng trước khi yêu cầu thanh toán và phải giải phóng hàng nếu thanh toán bị từ chối.

Process manager nên điều phối qua hợp đồng. Quy tắc giữ hàng vẫn do Kho sở hữu; quy tắc ủy quyền thanh toán vẫn do thành phần Thanh toán sở hữu. Nếu process manager bắt đầu đọc bảng nội bộ, tự tính tồn kho hoặc tự tạo giao dịch thanh toán, nó đang hấp thụ trách nhiệm của các thành phần khác.

### 4.2. Phối hợp qua sự kiện (choreography)

Trong choreography, thành phần phát sự kiện sau khi hoàn thành một hành động; thành phần khác đăng ký nhận và phản ứng với sự kiện đó.

Ví dụ:

- Đơn hàng phát **OrderConfirmed**.
- Notification Worker nhận sự kiện và gửi email.
- Analytics Consumer nhận cùng sự kiện để cập nhật số liệu.
- Một hệ thống khác nhận sự kiện để đồng bộ dữ liệu cần thiết.

Cách này phù hợp khi các phản ứng độc lập và không cần một thành phần điều khiển toàn bộ từng bước. Nó giúp producer không cần biết danh sách consumer cụ thể.

Tuy nhiên, khi nhiều consumer phát ra sự kiện mới và kích hoạt các bước tiếp theo, toàn bộ quy trình có thể khó hình dung. Cần có event catalog, sơ đồ sự kiện, correlation ID, trạng thái nghiệp vụ và trace xuyên suốt để biết điều gì đã xảy ra.

### 4.3. So sánh và chọn cách phù hợp

| Tiêu chí | Process manager | Choreography |
|---|---|---|
| Thể hiện thứ tự quy trình | Tập trung ở một nơi | Phân tán trong các phản ứng sự kiện |
| Phù hợp | Luồng nhiều bước, có nhánh và thao tác bù | Các phản ứng độc lập, ít phụ thuộc thứ tự |
| Khả năng nhìn toàn bộ luồng | Dễ thấy trạng thái và bước tiếp theo tại process manager | Cần sơ đồ sự kiện và observability tốt |
| Mức phụ thuộc | Coordinator phụ thuộc vào hợp đồng các bước | Consumer phụ thuộc vào event contract |
| Rủi ro thiết kế | Coordinator phình to và biết quá nhiều quy tắc | Luồng phân tán, vòng lặp sự kiện hoặc khó truy vết |

Không có một lựa chọn luôn đúng. Một quy trình có thể dùng process manager cho các bước bắt buộc và phát sự kiện sau khi hoàn tất để các consumer độc lập xử lý thông báo, phân tích hoặc đồng bộ.

## 5. Giữ tự chủ bằng hợp đồng rõ ràng

### 5.1. Thiết kế hợp đồng theo ý nghĩa nghiệp vụ

Hợp đồng nên mô tả thao tác hoặc sự kiện có ý nghĩa, không phơi bày cấu trúc lưu trữ nội bộ.

Ví dụ, hợp đồng Kho có thể cung cấp:

~~~ts
export interface Inventory {
  reserve(input: {
    orderId: string;
    sku: string;
    quantity: number;
    requestId: string;
  }): Promise<{
    reservationId: string;
    status: "RESERVED" | "REJECTED";
  }>;

  release(input: {
    reservationId: string;
    requestId: string;
  }): Promise<void>;
}
~~~

Bên gọi cần biết kết quả giữ hàng và mã reservation để tiếp tục quy trình. Nó không cần biết Kho lưu số lượng trong bảng nào, dùng khóa nào hoặc cache ra sao.

Một hợp đồng tốt cũng cần làm rõ:

- Đầu vào hợp lệ và lỗi có thể trả về.
- Ý nghĩa của kết quả và trạng thái.
- Timeout và khả năng thử lại.
- Tính idempotent của thao tác khi có thể.
- Quy tắc versioning và tương thích.
- Các điều kiện bảo mật và quyền truy cập.

### 5.2. Truyền ngữ cảnh cần thiết một cách tường minh

Để theo dõi toàn bộ luồng, các hợp đồng có thể truyền ngữ cảnh như:

- **correlationId** hoặc **traceparent** để nối các hoạt động thuộc cùng một yêu cầu.
- **orderId** hoặc **processId** để liên kết với quy trình nghiệp vụ.
- **requestId** hoặc idempotency key để nhận diện lần thực hiện logic.
- Metadata về phiên bản hợp đồng hoặc tenant khi nghiệp vụ yêu cầu.

Chỉ truyền thông tin thực sự cần thiết. Không dùng một đối tượng context toàn cục chứa mọi dữ liệu ứng dụng khiến thành phần phụ thuộc vào cấu trúc không liên quan. Với dữ liệu nhạy cảm, cần giới hạn quyền và tránh ghi giá trị bí mật vào log hoặc trace.

### 5.3. Quản lý thay đổi hợp đồng

Khi hợp đồng thay đổi, hãy xem xét các consumer và producer liên quan:

- Thay đổi nào tương thích ngược?
- Consumer cũ có thể đọc dữ liệu mới không?
- Có cần thêm trường tùy chọn hoặc phiên bản schema không?
- Thời gian chuyển đổi giữa producer và consumer là bao lâu?
- Có thể triển khai theo kiểu mở rộng trước, thu hẹp sau không?

Một hợp đồng ổn định giúp thành phần tự chủ hơn. Versioning chỉ hữu ích khi có quy tắc tương thích và kế hoạch loại bỏ phiên bản cũ rõ ràng.

## 6. Theo dõi luồng từ đầu đến cuối

### 6.1. Kết hợp tài liệu và observability

Sơ đồ và tài liệu cho biết luồng dự kiến. Observability cho biết luồng thực tế trong một lần chạy. Cần cả hai:

- **Distributed tracing:** liên kết các span qua API, service, database và broker.
- **Structured logging:** ghi sự kiện có cấu trúc cùng trace ID, process ID hoặc order ID phù hợp.
- **Metrics:** theo dõi tỷ lệ thành công, thời gian xử lý, retry, timeout và số quy trình bị kẹt.
- **Business events:** ghi các chuyển trạng thái quan trọng như OrderReceived, StockReserved, PaymentAuthorized và OrderConfirmed.
- **Dashboard và alert:** cho biết bước nào đang chậm, lỗi hoặc tồn đọng.

Ví dụ một trace của quy trình đặt hàng:

~~~text
trace_id: tr-8f21
process_id: order-1042

Order API
  -> PlaceOrder
      -> Inventory.reserve
          -> Inventory Database
      <- RESERVED
      -> Payment.authorize
          -> Payment Provider
      <- AUTHORIZED
      -> OrderRepository.save
      -> EventPublisher.publish(OrderConfirmed)
  -> HTTP response
~~~

Notification Worker có thể xử lý sự kiện sau khi request HTTP đã kết thúc. Trace hoặc correlation metadata của message giúp nối hoạt động đó với quy trình ban đầu. Không nên giả định mọi hoạt động bất đồng bộ sẽ tự động nằm trong cùng một trace nếu hệ thống chưa truyền trace context qua message.

### 6.2. Phân biệt trace kỹ thuật và trạng thái nghiệp vụ

Trace cho biết các lời gọi kỹ thuật đã xảy ra và mất bao lâu. Trạng thái nghiệp vụ cho biết đơn hàng hoặc quy trình đang ở bước nào. Hai thứ bổ sung cho nhau:

- Trace có thể kết thúc vì request timeout trong khi thao tác giữ hàng đã thành công.
- Trạng thái quy trình có thể cho biết đang chờ kết quả thanh toán.
- Event log có thể cho biết sự kiện đã được phát nhưng consumer chưa xử lý.
- Metrics có thể cho thấy số quy trình chờ thanh toán tăng bất thường.

Với quy trình kéo dài, hãy lưu trạng thái nghiệp vụ đủ để tiếp tục, đối soát hoặc phục hồi sau khi tiến trình khởi động lại. Không dựa hoàn toàn vào bộ nhớ của một process manager đang chạy.

### 6.3. Quan sát mà không làm lộ chi tiết nội bộ

Log và trace cần giúp hiểu luồng mà không buộc mọi thành phần xuất toàn bộ dữ liệu nội bộ. Ghi tên hành động, trạng thái, mã tham chiếu và thời lượng cần thiết. Tránh đưa mật khẩu, token, thông tin thanh toán hoặc dữ liệu cá nhân không cần thiết vào telemetry.

Đặt tên span và event theo ý nghĩa nhất quán. Ví dụ, **inventory.reserve** và **payment.authorize** dễ hiểu hơn tên hàm nội bộ thay đổi theo từng phiên bản.

## 7. Xử lý lỗi xuyên ranh giới

Tự chủ của thành phần thể hiện rõ khi một thành phần gặp lỗi. Thành phần cần bảo vệ dữ liệu của mình và trả kết quả theo hợp đồng; quy trình cần biết cách tiếp tục, thử lại, bù trừ hoặc chuyển sang xử lý thủ công.

### 7.1. Timeout không đồng nghĩa thao tác chưa xảy ra

Giả sử PlaceOrder gọi Inventory để giữ hàng. Kho đã ghi reservation thành công nhưng phản hồi bị mất. PlaceOrder nhận timeout và không biết thao tác đã hoàn tất hay chưa.

Nếu gửi lại mà không có idempotency key, hệ thống có thể giữ hàng hai lần. Hợp đồng nên xác định cách nhận diện thao tác và cách tra cứu kết quả khi phản hồi không rõ.

### 7.2. Retry và idempotency

Retry phù hợp với lỗi tạm thời, nhưng phải có giới hạn, backoff và điều kiện dừng. Các thao tác có tác động đến dữ liệu nên có khả năng xử lý yêu cầu lặp an toàn hoặc có cơ chế phát hiện trùng.

Cần phân biệt:

- Lỗi tạm thời có thể thử lại.
- Lỗi nghiệp vụ không nên thử lại như thiếu hàng hoặc thanh toán bị từ chối.
- Kết quả không xác định do timeout, cần tra cứu trước khi quyết định thử lại.
- Lỗi kéo dài cần circuit breaker hoặc chuyển sang trạng thái chờ xử lý.

### 7.3. Saga và thao tác bù

Khi một quy trình gồm nhiều tài nguyên hoặc dịch vụ độc lập, không nên giả định có một transaction duy nhất bao trùm tất cả. Có thể dùng saga với các bước và thao tác bù.

Ví dụ:

| Bước đã thực hiện | Khi bước sau thất bại | Hành động bù có thể dùng |
|---|---|---|
| Giữ hàng | Thanh toán bị từ chối | Giải phóng reservation |
| Ủy quyền thanh toán | Không thể xác nhận đơn | Hủy authorization nếu chính sách cho phép |
| Xác nhận đơn | Gửi thông báo lỗi | Giữ đơn đã xác nhận và retry thông báo |

Thao tác bù không phải lúc nào cũng đảo ngược hoàn toàn hành động trước đó. Ví dụ, hủy authorization có thể có độ trễ hoặc bị nhà cung cấp từ chối. Quy trình cần trạng thái rõ ràng như COMPENSATING hoặc MANUAL_REVIEW để người vận hành hiểu tình huống.

## 8. Ví dụ thiết kế: coordinator hiểu luồng, domain component giữ quyền sở hữu

Một process manager có thể điều phối qua các hợp đồng. Ví dụ dưới đây chỉ minh họa trách nhiệm và thứ tự; triển khai thực tế cần lưu trạng thái quy trình, idempotency và cơ chế phục hồi.

~~~ts
interface Inventory {
  reserve(input: {
    orderId: string;
    requestId: string;
  }): Promise<{ reservationId: string }>;

  release(input: {
    reservationId: string;
    requestId: string;
  }): Promise<void>;
}

interface Payment {
  authorize(input: {
    orderId: string;
    requestId: string;
  }): Promise<{ authorizationId: string }>;

  void(input: {
    authorizationId: string;
    requestId: string;
  }): Promise<void>;
}

interface Orders {
  confirm(input: {
    orderId: string;
    reservationId: string;
    authorizationId: string;
  }): Promise<void>;
}

class PlaceOrderProcess {
  constructor(
    private readonly inventory: Inventory,
    private readonly payment: Payment,
    private readonly orders: Orders,
  ) {}

  async execute(orderId: string, requestId: string): Promise<void> {
    const reservation = await this.inventory.reserve({
      orderId,
      requestId: requestId + ":reserve",
    });

    const authorization = await this.payment.authorize({
      orderId,
      requestId: requestId + ":authorize",
    });

    await this.orders.confirm({
      orderId,
      reservationId: reservation.reservationId,
      authorizationId: authorization.authorizationId,
    });
  }
}
~~~

Ví dụ cho thấy:

- Process manager biết thứ tự các bước và điều kiện cần phối hợp.
- Inventory sở hữu reservation và tự bảo vệ quy tắc tồn kho.
- Payment sở hữu authorization và thao tác void.
- Orders chịu trách nhiệm xác nhận và lưu đơn.
- Coordinator sử dụng hợp đồng thay vì truy cập bảng hoặc đối tượng nội bộ.

Đoạn mã minh họa đường đi thành công và cách coordinator gọi các hợp đồng; nó không phải toàn bộ implementation của saga. Trong hệ thống thực tế, process manager phải lưu kết quả sau từng bước và trạng thái quy trình bền vững. Khi một bước thất bại, nó chuyển sang COMPENSATING và phát các lệnh bù có thể retry, chẳng hạn void authorization rồi release reservation. Nếu lời gọi timeout và kết quả chưa rõ, cần tra cứu theo requestId hoặc idempotency key trước khi quyết định retry hay bù, vì thao tác ở dịch vụ đích có thể đã hoàn tất. Nếu thao tác bù tiếp tục thất bại, lưu trạng thái để retry hoặc chuyển MANUAL_REVIEW. Việc ghi trạng thái quy trình và phát sự kiện cũng cần được thiết kế để tránh mất cập nhật; transactional outbox là một lựa chọn khi lưu trạng thái và phát message cần được phối hợp trong cùng database transaction.

## 9. Dấu hiệu mất cân bằng và cách điều chỉnh

### 9.1. Thành phần quá phụ thuộc vào nhau

Dấu hiệu:

- Thay đổi chi tiết nội bộ ở một thành phần buộc nhiều thành phần sửa mã.
- Nhiều nơi truy cập trực tiếp cùng dữ liệu hoặc schema.
- Thành phần gọi nhau theo chuỗi dài và truyền đối tượng nội bộ.
- Kiểm thử một phần phải khởi động nhiều hệ thống không liên quan.
- Một service không thể thay implementation nếu không sửa các bên sử dụng.

Cách điều chỉnh:

- Xác định lại quyền sở hữu dữ liệu và quy tắc.
- Đưa giao tiếp qua interface hoặc API nghiệp vụ nhỏ.
- Dùng dependency injection tại nơi lắp ghép.
- Đóng gói truy cập dữ liệu sau repository hoặc adapter.
- Kiểm thử hợp đồng để giữ hành vi ổn định.

### 9.2. Thành phần quá độc lập, luồng bị phân mảnh

Dấu hiệu:

- Không ai giải thích được quy trình hoàn chỉnh hoặc trạng thái hiện tại của một yêu cầu.
- Sự kiện được phát và tiêu thụ qua nhiều tầng nhưng thiếu sơ đồ hoặc catalog.
- Không có correlation ID để nối log và trace.
- Các thành phần tự retry nhưng không có quy tắc phối hợp, dẫn đến thao tác trùng.
- Nhiều thành phần tự duy trì bản sao trạng thái và không có quy tắc đồng bộ.
- Khi một bước thất bại, không rõ ai chịu trách nhiệm tiếp tục hoặc bù trừ.

Cách điều chỉnh:

- Mô tả quy trình nghiệp vụ và các chuyển trạng thái.
- Chọn process manager cho các bước có thứ tự và thao tác bù rõ ràng.
- Chuẩn hóa event contract và metadata truy vết.
- Xác định thành phần sở hữu trạng thái quy trình dài hạn.
- Bổ sung dashboard, trace và runbook theo luồng.
- Định nghĩa retry, timeout, idempotency và xử lý lỗi cuối cùng.

### 9.3. Coordinator trở thành thành phần trung tâm quá lớn

Dấu hiệu:

- Coordinator chứa quy tắc nghiệp vụ của Kho, Thanh toán và Đơn hàng.
- Mọi thay đổi nhỏ của một domain đều yêu cầu sửa coordinator.
- Coordinator biết schema hoặc chi tiết lưu trữ của các thành phần.
- Các thành phần khác chỉ là lớp chuyển tiếp không sở hữu hành vi.

Cách điều chỉnh là giữ coordinator ở mức điều phối: xác định bước, trạng thái quy trình và phản ứng khi bước thành công hoặc thất bại. Đưa quy tắc và dữ liệu cục bộ trở lại thành phần sở hữu chúng. Chỉ thêm một bước điều phối khi nó có ý nghĩa trong quy trình nghiệp vụ.

## 10. Quy trình đánh giá sự cân bằng

Khi thiết kế hoặc xem xét một ranh giới, có thể làm theo trình tự:

1. **Mô tả kết quả người dùng cần:** xác định điểm bắt đầu và điều kiện hoàn tất của luồng.
2. **Liệt kê thành phần tham gia:** ghi trách nhiệm, dữ liệu sở hữu và hợp đồng của từng phần.
3. **Vẽ luồng nghiệp vụ:** mô tả các bước, nhánh, trạng thái và sự kiện quan trọng.
4. **Đánh dấu quyền quyết định:** phân biệt quy tắc cục bộ với quyết định xuyên quy trình.
5. **Chọn cách phối hợp:** dùng lời gọi đồng bộ, process manager, choreography hoặc kết hợp dựa trên đặc điểm luồng.
6. **Xác định lỗi và phục hồi:** ghi timeout, retry, idempotency, thao tác bù và trạng thái cần đối soát.
7. **Thiết kế khả năng quan sát:** truyền correlation context, log chuyển trạng thái và đo thời gian từng bước.
8. **Kiểm thử ở nhiều cấp:** unit test thành phần, contract test, integration test và kiểm thử luồng đầu cuối.
9. **Đánh giá chi phí vận hành:** xem số lần gọi, độ trễ, độ phức tạp triển khai và khả năng điều tra sự cố.
10. **Cập nhật tài liệu:** đồng bộ sơ đồ, hợp đồng, runbook và dashboard khi luồng thay đổi.

Không nhất thiết phải dùng microservices hoặc workflow engine để đạt được sự cân bằng. Một modular monolith với module có quyền sở hữu rõ, dependency injection và một use case điều phối minh bạch có thể đáp ứng tốt. Chỉ phân tán thành nhiều dịch vụ khi nhu cầu triển khai, mở rộng, cô lập lỗi hoặc quyền sở hữu nhóm thực sự cần đến.

## 11. Kiểm tra thiết kế trước khi chấp nhận

- [ ] Mỗi thành phần có trách nhiệm và dữ liệu sở hữu đủ rõ không?
- [ ] Thành phần có thể thay đổi nội bộ mà không làm lộ chi tiết cho bên sử dụng không?
- [ ] Các quy tắc nghiệp vụ cục bộ được thực thi tại đúng thành phần sở hữu không?
- [ ] Nhóm có thể mô tả điểm bắt đầu, các bước và kết quả cuối của luồng không?
- [ ] Các nhánh, trạng thái chờ, timeout và lỗi có được thể hiện không?
- [ ] Có nơi chịu trách nhiệm điều phối hoặc theo dõi quy trình nhiều bước không?
- [ ] Event và API có hợp đồng, versioning và metadata cần thiết không?
- [ ] Có thể nối log và trace của một yêu cầu qua các thành phần không?
- [ ] Retry, idempotency và thao tác bù đã được xác định cho các bước có tác động chưa?
- [ ] Có kiểm thử riêng cho từng thành phần và kiểm thử luồng xuyên ranh giới không?
- [ ] Tài liệu, dashboard và runbook phản ánh cùng một quy trình không?
- [ ] Chi phí giao tiếp và vận hành có tương xứng với lợi ích của việc tách thành phần không?

**Kết luận:** Tự chủ giúp mỗi thành phần sở hữu trách nhiệm, dữ liệu và cách triển khai của mình. Khả năng hiểu toàn bộ luồng giúp nhóm nhìn thấy cách các thành phần phối hợp để tạo ra kết quả nghiệp vụ và phục hồi khi có lỗi. Cân bằng hai mục tiêu bằng ranh giới theo trách nhiệm, hợp đồng rõ ràng, điều phối đúng mức, trạng thái quy trình và observability xuyên suốt. Nhờ vậy, các thành phần có thể thay đổi trong phạm vi kiểm soát trong khi nhóm vẫn hiểu và vận hành được toàn bộ hệ thống.

