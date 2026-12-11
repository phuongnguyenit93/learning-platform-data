# Phân biệt độc lập về thiết kế với cô lập lỗi lúc chạy

Một thành phần có thể được thiết kế với hợp đồng rõ ràng, phụ thuộc ít vào implementation của thành phần khác và có thể thay đổi tương đối độc lập. Tuy vậy, khi chạy, hai thành phần vẫn có thể dùng chung thread pool, connection pool, bộ nhớ, database hoặc tiến trình. Một thành phần bị treo hay tiêu thụ hết tài nguyên có thể làm thành phần còn lại ngừng hoạt động. Ngược lại, hai dịch vụ có thể chạy trong các container riêng và không làm sập tiến trình của nhau, nhưng vẫn phụ thuộc chặt vào cùng schema database, cùng mô hình dữ liệu hoặc cùng trình tự triển khai.

Hai tình huống này cho thấy **độc lập về thiết kế** và **cô lập lỗi lúc chạy** giải quyết hai vấn đề khác nhau. Độc lập về thiết kế giới hạn tác động của thay đổi mã nguồn, hợp đồng và mô hình dữ liệu. Cô lập lỗi giới hạn phạm vi ảnh hưởng khi một thành phần chậm, lỗi, hết tài nguyên hoặc mất kết nối trong lúc hệ thống vận hành. Một kiến trúc bền vững cần xem xét cả hai.

Bài học này giúp phân biệt hai khái niệm, nhận diện các dạng phụ thuộc thiết kế và đường lan truyền lỗi, hiểu failure domain, áp dụng timeout, bulkhead, circuit breaker, retry có giới hạn, fallback và graceful degradation, đồng thời kiểm thử để xác nhận một lỗi cục bộ không biến thành sự cố dây chuyền.

## 1. Độc lập về thiết kế là gì?

Độc lập về thiết kế là khả năng một module hoặc thành phần được hiểu, thay đổi, kiểm thử và thay thế mà không buộc các thành phần không liên quan phải thay đổi theo. Nó đến từ ranh giới trách nhiệm rõ, tính đóng gói, hợp đồng ổn định và hướng phụ thuộc phù hợp.

Một thành phần có mức độc lập thiết kế tốt thường có:

- trách nhiệm và dữ liệu thuộc quyền sở hữu rõ ràng;
- API hoặc interface mô tả nhu cầu của bên sử dụng;
- chi tiết triển khai được giữ bên trong ranh giới;
- ít phụ thuộc vào kiểu, schema hoặc framework của thành phần khác;
- thay đổi nội bộ không làm thay đổi hợp đồng nếu hành vi công khai vẫn giữ nguyên;
- kiểm thử có thể thay implementation bằng fake hoặc adapter phù hợp.

Ví dụ, Checkout phụ thuộc vào PaymentPort với thao tác authorize và capture. Checkout không import SDK của nhà cung cấp, không đọc bảng payment nội bộ và không tự diễn giải mã trạng thái của provider. Payment có thể đổi SDK hoặc database mà Checkout vẫn dùng cùng hợp đồng.

### 1.1. Độc lập không có nghĩa là không phụ thuộc

Các thành phần cộng tác luôn có phụ thuộc. Checkout cần một khả năng thanh toán; Order cần xác nhận kết quả thanh toán; Reporting cần dữ liệu từ nhiều miền. Mục tiêu là làm phụ thuộc đó rõ, nhỏ và ổn định.

Một interface không xóa phụ thuộc. Nó xác định điều bên sử dụng được phép biết và dựa vào. Nếu interface vẫn làm lộ kiểu SDK, trạng thái provider hoặc schema lưu trữ, mức độc lập thiết kế vẫn thấp dù đã có lớp abstraction.

### 1.2. Độc lập thể hiện qua tác động của thay đổi

Hãy xem một thay đổi trong Payment:

- đổi thư viện HTTP;
- chuyển từ một SDK sang SDK khác;
- đổi cách lưu transaction;
- thêm index hoặc đổi tên cột nội bộ;
- thay đổi thuật toán retry trong adapter.

Nếu các thay đổi này không làm Checkout, Order hoặc Reporting phải sửa khi hợp đồng vẫn giữ nguyên, ranh giới thiết kế đang bảo vệ tốt.

Ngược lại, nếu thay đổi một field nội bộ khiến nhiều consumer sửa truy vấn, DTO hoặc enum, phụ thuộc thiết kế đang vượt qua ranh giới.

## 2. Cô lập lỗi lúc chạy là gì?

Cô lập lỗi lúc chạy (runtime fault isolation) là khả năng giới hạn tác động của lỗi trong một thành phần hoặc một failure domain, để lỗi không làm các thành phần khác mất khả năng phục vụ vượt quá mức đã chấp nhận.

Một lỗi lúc chạy có thể là:

- tiến trình bị crash;
- request treo hoặc phản hồi quá chậm;
- mạng mất kết nối;
- database không sẵn sàng;
- một dependency trả lỗi liên tục;
- thread, connection hoặc worker pool bị chiếm hết;
- hàng đợi tăng không giới hạn;
- bộ nhớ hoặc CPU bị một tác vụ sử dụng quá mức;
- dữ liệu đầu vào bất thường khiến worker lặp lỗi.

Cô lập lỗi sử dụng các ranh giới thực thi và cơ chế điều khiển để ngăn sự cố lan rộng:

- timeout và deadline;
- bulkhead và giới hạn tài nguyên;
- circuit breaker;
- retry có giới hạn;
- queue và xử lý bất đồng bộ;
- process hoặc container isolation;
- quota, concurrency limit và backpressure;
- fallback và graceful degradation;
- health check, monitoring và quy trình phục hồi.

### 2.1. Mục tiêu không phải loại bỏ mọi lỗi

Trong hệ thống phân tán, mạng, tiến trình và dependency có thể lỗi. Cô lập lỗi không đảm bảo mọi yêu cầu đều thành công. Mục tiêu là:

- phần còn hoạt động tiếp tục phục vụ trong giới hạn;
- lỗi được phát hiện và thể hiện rõ;
- tài nguyên không bị một dependency chiếm hết;
- hệ thống có cách phục hồi;
- người dùng nhận được kết quả hoặc trạng thái suy giảm có thể hiểu;
- sự cố có phạm vi và thời gian ảnh hưởng được kiểm soát.

### 2.2. Failure domain

Failure domain là phạm vi thành phần có thể cùng bị ảnh hưởng bởi một lỗi hoặc sự cố tài nguyên. Một tiến trình, container, node, availability zone, database cluster hoặc queue consumer group có thể là một failure domain tùy cách triển khai.

Nếu nhiều module trong cùng một tiến trình chia sẻ một thread pool, một module làm cạn pool có thể ảnh hưởng tất cả module. Nếu các dịch vụ ở container riêng nhưng cùng dùng một database đã quá tải, chúng vẫn có failure domain chung ở tầng lưu trữ.

Không thể xác định mức cô lập chỉ bằng tên service hoặc số container. Cần lần theo các tài nguyên và dependency thực sự được chia sẻ.

## 3. Hai trục độc lập

Độc lập thiết kế và cô lập lỗi nên được đánh giá riêng.

| Tình huống | Độc lập về thiết kế | Cô lập lỗi lúc chạy |
|---|---|---|
| Module có interface nhỏ, dữ liệu riêng nhưng dùng chung process và thread pool | Có thể cao | Có thể thấp |
| Hai service chạy container riêng nhưng đọc/ghi cùng bảng và cùng schema | Thấp | Có thể một phần |
| Service có hợp đồng ổn định, database riêng, quota và timeout riêng | Cao | Cao hơn |
| Nhiều module gọi nhau đồng bộ, không timeout và dùng chung connection pool | Thấp | Thấp |
| Hai process tách biệt nhưng giao tiếp qua hợp đồng không ổn định | Thấp | Có thể cao về crash isolation |

### 3.1. Thiết kế độc lập nhưng chưa cô lập lỗi

Một modular monolith có thể có module Order, Payment và Inventory được đóng gói tốt:

- mỗi module sở hữu model và repository riêng;
- giao tiếp qua interface;
- không import implementation nội bộ của nhau.

Nhưng tất cả vẫn chạy trong một process. Nếu một tác vụ Payment tạo vòng lặp vô hạn, chiếm CPU hoặc làm đầy shared thread pool, các module khác có thể bị ảnh hưởng. Thiết kế độc lập không tự tạo ra giới hạn tài nguyên lúc chạy.

### 3.2. Cô lập lỗi nhưng thiết kế vẫn phụ thuộc chặt

Hai microservice có thể chạy ở hai container khác nhau. Nếu Payment Service đổi tên cột hoặc enum mà Order Service truy vấn trực tiếp, chúng vẫn bị liên kết thiết kế. Container riêng chỉ giúp một số lỗi tiến trình không lan trực tiếp.

Nếu cả hai cùng dùng một database, sự cố database vẫn có thể làm cả hai ngừng phục vụ. Nếu chúng cần triển khai đồng bộ khi schema đổi, mức độc lập thiết kế vẫn thấp.

### 3.3. Cần hai loại ranh giới

Ranh giới thiết kế kiểm soát:

- ai sở hữu dữ liệu và quy tắc;
- thành phần nào được import hoặc gọi;
- kiểu và ngữ nghĩa nào được công bố;
- thay đổi nào cần consumer phối hợp.

Ranh giới lúc chạy kiểm soát:

- tiến trình nào chia sẻ tài nguyên;
- request được chờ tối đa bao lâu;
- số lượng tác vụ đồng thời;
- lỗi nào được retry;
- khi nào ngừng gọi dependency;
- thành phần nào vẫn phục vụ khi một dependency hỏng.

Một hệ thống cần cả hai loại bản đồ để hiểu được tác động của thay đổi và tác động của sự cố.

## 4. Ví dụ: một dependency làm sập cả quy trình

Giả sử API trang đơn hàng gọi tuần tự ba dependency:

~~~python
def get_order_page(order_id):
    order = order_service.get_order(order_id)
    payment = payment_service.get_payment(order.payment_id)
    recommendation = recommendation_service.get_for_order(order_id)
    return build_page(order, payment, recommendation)
~~~

Nếu Recommendation Service chậm, request trang đơn hàng phải chờ. Nếu các request tích tụ, web worker hoặc connection pool có thể bị chiếm hết. Khi đó, ngay cả thao tác đọc đơn hàng vốn khỏe mạnh cũng không thể phục vụ.

Luồng lan truyền:

~~~mermaid
flowchart TD
    A["Recommendation chậm"]
    B["Request chờ lâu"]
    C["Worker và connection bị giữ"]
    D["Pool cạn"]
    E["Order API quá tải"]
    F["Người dùng không xem được đơn"]
    A --> B --> C --> D --> E --> F
~~~

Recommendation chỉ là tính năng bổ sung, nhưng cách cộng tác khiến nó trở thành điểm gây lỗi cho chức năng chính.

Các biện pháp có thể gồm:

- timeout ngắn theo deadline của request;
- giới hạn concurrency riêng cho Recommendation;
- circuit breaker để tạm ngừng gọi khi dependency lỗi liên tục;
- fallback như bỏ phần gợi ý khỏi trang;
- cache kết quả nếu độ mới cho phép;
- tách worker pool hoặc queue cho tác vụ không quan trọng.

Những biện pháp này cô lập tác động lúc chạy. Để cải thiện độc lập thiết kế, trang đơn hàng cũng cần một hợp đồng Recommendation rõ ràng, không phụ thuộc model hoặc database nội bộ của dịch vụ gợi ý.

## 5. Nhận diện đường lan truyền lỗi

Một sự cố hiếm khi chỉ dừng ở nơi lỗi bắt đầu. Nó có thể lan qua request đồng bộ, tài nguyên chia sẻ, retry, queue hoặc dữ liệu không hợp lệ.

### 5.1. Chuỗi gọi đồng bộ

Nếu A gọi B, B gọi C, và các lời gọi đều chờ đồng bộ, thời gian và lỗi của C có thể lan ngược tới A. Mỗi hop thêm độ trễ và một điểm thất bại.

~~~text
Client
  -> Order API
       -> Payment API
            -> Provider API
~~~

Nếu không có timeout hoặc deadline, một request có thể giữ tài nguyên trong thời gian dài. Nếu nhiều request cùng làm vậy, hệ thống có thể quá tải trước cả khi dependency phục hồi.

### 5.2. Tài nguyên dùng chung

Các thành phần có thể chia sẻ:

- thread pool;
- connection pool;
- CPU và memory;
- executor;
- file descriptor;
- queue;
- database cluster;
- cache;
- giới hạn API của nhà cung cấp.

Một consumer có thể chiếm phần lớn tài nguyên, khiến thành phần khác không còn khả năng xử lý. Cần giới hạn theo thành phần, tenant hoặc loại công việc.

### 5.3. Retry amplification

Khi dependency lỗi, caller retry ngay lập tức. Nhiều caller cùng retry làm số request tăng, khiến dependency càng khó phục hồi. Đây là retry storm hoặc retry amplification.

Retry không có giới hạn, không có jitter và không xét idempotency có thể biến lỗi tạm thời thành sự cố kéo dài.

### 5.4. Queue backlog

Queue giúp tách thời gian xử lý, nhưng nếu consumer chậm hơn tốc độ producer, backlog tăng. Message có thể hết hạn, chiếm storage, tạo độ trễ lớn hoặc làm hệ thống xử lý những công việc đã không còn giá trị.

Queue cần giới hạn, backpressure, chính sách hết hạn, dead-letter handling và theo dõi age của message.

### 5.5. Lỗi dữ liệu hoặc schema

Một message không hợp lệ có thể làm consumer crash lặp lại. Nếu consumer không cô lập message lỗi, cả partition hoặc queue có thể bị kẹt. Nếu nhiều dịch vụ cùng dùng schema, dữ liệu được ghi theo một quy ước mới có thể làm consumer cũ lỗi hàng loạt.

Đây là nơi hai trục gặp nhau: schema contract và compatibility là vấn đề thiết kế; poison message handling và consumer isolation là vấn đề lúc chạy.

## 6. Timeout và deadline

Timeout giới hạn thời gian chờ một thao tác. Deadline là thời điểm cuối mà toàn bộ quy trình phải hoàn tất hoặc trả kết quả. Hai khái niệm này cần được thiết kế cùng nhau.

### 6.1. Mỗi lời gọi cần giới hạn chờ

Ví dụ:

~~~python
response = payment_client.authorize(
    request,
    timeout=2.0,
)
~~~

Nếu provider không phản hồi trong giới hạn, caller ngừng chờ và xử lý theo hợp đồng. Timeout không nhất thiết có nghĩa provider chưa xử lý request; với thao tác có tác dụng phụ, kết quả có thể chưa xác định.

### 6.2. Timeout theo ngân sách của request

Giả sử request tổng có deadline 3 giây và cần gọi hai dependency. Không nên đặt timeout 3 giây cho mỗi dependency rồi tiếp tục chờ ở các bước sau.

Có thể phân bổ ngân sách:

| Bước | Ngân sách ví dụ |
|---|---:|
| Đọc Order | 300 ms |
| Đọc Payment | 800 ms |
| Tính và dựng response | 400 ms |
| Dự phòng | 500 ms |
| Tổng | 2.000 ms |

Các con số chỉ minh họa. Ngân sách thật phải dựa trên SLO, latency percentile và nhu cầu sản phẩm.

Truyền deadline hoặc remaining timeout xuống các hop giúp thành phần con không tiếp tục làm việc khi caller đã hết thời gian chờ.

### 6.3. Timeout không phải cơ chế hủy hoàn toàn

Caller dừng chờ không có nghĩa công việc ở phía server đã dừng. Nếu muốn hủy, cần cancellation protocol hoặc cơ chế hủy tác vụ được hỗ trợ. Với tác vụ không thể hủy sau khi gửi, cần theo dõi kết quả bằng request ID.

### 6.4. Chọn timeout phù hợp

Timeout quá dài giữ tài nguyên và kéo dài sự cố. Timeout quá ngắn tạo lỗi giả khi hệ thống chỉ hơi chậm. Hãy dựa trên:

- latency percentile của dependency;
- deadline người dùng;
- số hop;
- thời gian xử lý nội bộ;
- retry budget;
- tác dụng phụ và khả năng truy vấn kết quả.

## 7. Bulkhead: giới hạn ảnh hưởng qua tài nguyên riêng

Bulkhead lấy ý tưởng từ các khoang kín trên tàu: sự cố ở một khoang không làm toàn bộ tàu ngập nước. Trong phần mềm, bulkhead phân chia tài nguyên để một thành phần hoặc loại công việc không chiếm hết năng lực của phần còn lại.

### 7.1. Thread pool hoặc semaphore riêng

Ví dụ:

~~~python
recommendation_slots = Semaphore(10)
payment_slots = Semaphore(30)

def get_recommendations(order_id):
    if not recommendation_slots.acquire(timeout=0.05):
        return RecommendationsUnavailable()
    try:
        return recommendation_client.fetch(order_id)
    finally:
        recommendation_slots.release()
~~~

Nếu Recommendation quá tải, nó chỉ sử dụng tối đa số slot đã cấp. Các thao tác thanh toán có pool riêng.

Mã minh họa cần bảo đảm semaphore được release trong mọi trường hợp, bao gồm cancellation. Trong framework thực tế, nên dùng async semaphore hoặc executor phù hợp với mô hình đồng thời.

### 7.2. Giới hạn connection pool

Nếu mọi dependency dùng chung một connection pool, một dependency chậm có thể giữ connection và làm các truy vấn khác không còn chỗ. Có thể tách pool hoặc đặt giới hạn theo dependency.

Tách pool làm tăng số connection tối đa và có thể tạo áp lực lên database nếu cấu hình quá lớn. Tổng giới hạn cần tính trên toàn bộ instance, không chỉ từng process.

### 7.3. Tách queue theo mức độ ưu tiên

Email marketing, thông báo đơn hàng và xử lý thanh toán có mức quan trọng khác nhau. Nếu cùng một queue, một lượng lớn công việc ít quan trọng có thể làm chậm việc cần xử lý nhanh.

Có thể dùng queue hoặc consumer group riêng, concurrency riêng và giới hạn số message đang xử lý. Cần tránh tạo quá nhiều queue nhỏ không có owner hoặc không được giám sát.

### 7.4. Bulkhead theo tenant hoặc loại request

Một tenant lớn hoặc một loại tác vụ có thể tiêu thụ quá nhiều tài nguyên. Rate limit, quota hoặc concurrency limit theo tenant giúp bảo vệ các tenant khác.

Chính sách cần công bằng và có cơ chế phản hồi rõ khi vượt giới hạn. Không nên chỉ trả lỗi chung khiến caller retry liên tục.

### 7.5. Bulkhead không sửa phụ thuộc thiết kế

Một pool riêng có thể ngăn Recommendation làm cạn worker của Payment, nhưng nếu Checkout vẫn import model nội bộ của Recommendation thì thay đổi thiết kế vẫn lan rộng. Bulkhead là cơ chế runtime, cần kết hợp với hợp đồng và quyền sở hữu rõ.

## 8. Circuit breaker: ngừng gọi dependency đang lỗi

Circuit breaker theo dõi kết quả lời gọi tới dependency và tạm ngừng gửi request khi tỷ lệ lỗi hoặc timeout vượt ngưỡng. Mục đích là tránh tiếp tục làm quá tải dependency và tránh giữ tài nguyên ở caller.

### 8.1. Ba trạng thái phổ biến

- **Closed:** request được phép đi qua; bộ đếm lỗi được theo dõi.
- **Open:** request bị chặn ngay hoặc trả lỗi/fallback; không gọi dependency.
- **Half-open:** sau thời gian chờ, cho phép một số request thử để đánh giá dependency đã phục hồi chưa.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Error threshold reached
    Open --> HalfOpen: Recovery interval elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
~~~

### 8.2. Circuit breaker bảo vệ cả hai phía

Khi dependency liên tục timeout:

- caller không tiếp tục giữ worker để chờ;
- dependency không nhận thêm request vô ích;
- hệ thống có thể chuyển sang fallback hoặc trả lỗi có kiểm soát;
- sau một khoảng thời gian, probe xác định khả năng phục hồi.

### 8.3. Chọn lỗi nào được tính

Không phải mọi response lỗi đều chứng minh dependency đang hỏng. Ví dụ, PaymentDeclined là kết quả nghiệp vụ bình thường, không nên làm circuit breaker mở. Lỗi xác thực do request sai có thể cần xử lý cấu hình hoặc dữ liệu, không phải lỗi quá tải.

Circuit breaker nên phân loại timeout, lỗi mạng, lỗi máy chủ hoặc tín hiệu quá tải phù hợp. Lỗi đầu vào và kết quả nghiệp vụ thường không được tính như dependency failure.

### 8.4. Ngưỡng và cửa sổ

Circuit breaker cần:

- số lượng request tối thiểu để đánh giá;
- tỷ lệ hoặc số lỗi trong một cửa sổ;
- thời gian open;
- số probe ở half-open;
- cách xử lý request bị chặn;
- metric và log để quan sát.

Ngưỡng quá nhạy có thể mở circuit khi có vài lỗi ngẫu nhiên; ngưỡng quá lỏng khiến caller tiếp tục làm dependency quá tải. Cần cấu hình theo traffic và SLO.

### 8.5. Circuit breaker không thay thế timeout

Circuit breaker thường cần kết quả lời gọi để cập nhật trạng thái. Nếu một lời gọi có thể treo vô hạn, circuit breaker không nhận được kết quả kịp thời. Hãy dùng timeout cùng circuit breaker.

Circuit breaker cũng không phải retry. Nó quyết định khi nào tạm ngừng gọi; retry quyết định có thử lại một thao tác hay không.

## 9. Retry có giới hạn và an toàn

Retry hữu ích khi lỗi tạm thời có khả năng tự phục hồi. Nhưng retry không đúng có thể khuếch đại sự cố hoặc lặp tác dụng phụ.

### 9.1. Chỉ retry lỗi có khả năng phục hồi

Có thể cân nhắc retry:

- lỗi kết nối tạm thời;
- timeout trước khi request được gửi;
- HTTP 429 theo Retry-After;
- một số lỗi máy chủ 5xx;
- lỗi tạm thời của broker hoặc database.

Thường không retry:

- dữ liệu không hợp lệ;
- thiếu quyền;
- thanh toán bị từ chối;
- tài nguyên không tồn tại;
- lỗi logic hoặc vi phạm invariant.

Với timeout sau khi gửi một thao tác có tác dụng phụ, kết quả có thể chưa xác định. Cần idempotency hoặc truy vấn kết quả trước khi gửi lại.

### 9.2. Exponential backoff và jitter

Một chính sách thường dùng là tăng thời gian chờ theo cấp số nhân và thêm jitter để nhiều caller không retry cùng lúc:

\[
d_n = \min(d_{max}, d_0 \times 2^n) + jitter
\]

Đây là mô hình minh họa; jitter thường được chọn trong một khoảng phù hợp và tổng thời gian retry phải nằm trong deadline.

### 9.3. Giới hạn số lần và tổng thời gian

Retry cần giới hạn:

- số lần thử;
- tổng thời gian;
- số request đồng thời;
- retry budget theo dịch vụ hoặc dependency.

Nếu một request đã dùng hết deadline, không nên tiếp tục retry ở tầng dưới. Retry ở nhiều tầng có thể nhân số lần gọi: ba lần ở client và ba lần ở service có thể tạo tới chín lần request xuống provider.

### 9.4. Idempotency

Với thao tác tạo thanh toán, đặt hàng hoặc giữ chỗ, caller cần một request ID ổn định. Cùng một ý định được gửi lại phải không tạo thêm tác dụng phụ theo hợp đồng.

Adapter cần chuyển request ID sang cơ chế idempotency của provider nếu có và xác định cách truy vấn kết quả khi timeout. Không được giả định chỉ vì request có một UUID thì hệ thống đã idempotent.

### 9.5. Retry và circuit breaker phối hợp

Retry xử lý một số lỗi tạm thời trong giới hạn. Circuit breaker ngừng lời gọi khi dependency có dấu hiệu hỏng kéo dài. Retry quá mạnh có thể khiến circuit mở nhanh hơn hoặc làm dependency khó phục hồi.

Một chính sách tốt thường có:

- timeout cho mỗi attempt;
- giới hạn attempt;
- backoff và jitter;
- deadline tổng;
- idempotency cho tác dụng phụ;
- circuit breaker;
- metric về số lần retry và lỗi cuối cùng.

## 10. Fallback và graceful degradation

Fallback cung cấp một hành vi thay thế khi dependency không sẵn sàng. Graceful degradation là khả năng hệ thống vẫn cung cấp phần giá trị cốt lõi dù một số tính năng bị suy giảm.

### 10.1. Fallback phải phù hợp với ý nghĩa dữ liệu

Ví dụ, trang đơn hàng có thể hiển thị thông tin Order đã cache khi Recommendation Service lỗi và bỏ phần gợi ý sản phẩm. Người dùng vẫn xem được đơn.

Một fallback khác là trả trạng thái "chưa thể tải lịch sử thanh toán" thay vì hiển thị một số liệu cũ như thể nó mới nhất.

### 10.2. Không dùng dữ liệu cũ cho mọi quyết định

Cache cũ có thể phù hợp để hiển thị catalog hoặc dashboard có độ trễ chấp nhận được. Nó có thể không phù hợp để:

- quyết định có đủ tiền hay không;
- xác nhận thanh toán;
- kiểm tra quyền truy cập;
- giữ chỗ hàng;
- quyết định một phiên đã bị thu hồi hay chưa.

Fallback phải công bố độ mới và giới hạn. Không được biến "không biết" thành "thành công".

### 10.3. Tắt tính năng không cốt lõi

Feature flag hoặc degradation mode có thể tắt:

- gợi ý sản phẩm;
- ảnh đại diện từ dịch vụ ngoài;
- thống kê thời gian thực;
- tính năng cá nhân hóa;
- một số báo cáo không thiết yếu.

Tính năng cốt lõi cần được ưu tiên và có hợp đồng rõ. Không nên tắt âm thầm các quy tắc bảo mật hoặc xác thực để giữ dịch vụ hoạt động.

### 10.4. Fallback không phải che giấu sự cố

Hệ thống vẫn cần metric, log và alert để đội vận hành biết dependency đang lỗi. Nếu fallback luôn trả dữ liệu mặc định mà không ghi nhận tình trạng, lỗi kéo dài có thể bị che khuất.

## 11. Queue và xử lý bất đồng bộ để tách thời gian

Queue có thể giảm liên kết thời gian giữa producer và consumer. Producer gửi message và tiếp tục; consumer xử lý khi có năng lực.

### 11.1. Producer không chờ consumer xử lý xong

Ví dụ, sau khi đơn được xác nhận, Order Service phát OrderConfirmed. Notification Service nhận message và gửi email sau đó.

Order không cần giữ request mở trong lúc email provider xử lý. Nếu Notification chậm, đơn vẫn được xác nhận.

### 11.2. Queue không tự cô lập mọi lỗi

Queue có thể đầy, broker có thể lỗi, consumer có thể kẹt, message có thể poison hoặc backlog có thể tăng vô hạn. Cần:

- giới hạn độ dài hoặc dung lượng;
- backpressure hoặc từ chối có kiểm soát;
- concurrency limit;
- message TTL hoặc deadline;
- retry có giới hạn;
- dead-letter queue;
- theo dõi oldest-message age và processing lag.

### 11.3. Dead-letter queue

Message không thể xử lý sau số lần thử nhất định có thể được chuyển sang dead-letter queue để điều tra. Cần lưu nguyên nhân, event ID, correlation ID và thông tin đủ để replay an toàn.

Không đưa dữ liệu nhạy cảm hoặc credential vào log DLQ. Replay phải kiểm tra idempotency và phiên bản schema.

### 11.4. Backpressure

Nếu producer tạo message nhanh hơn consumer xử lý, hệ thống cần giảm tốc hoặc giới hạn nhận thêm công việc. Backpressure có thể được thực hiện bằng quota, bounded queue, phản hồi 429/503, hoặc điều chỉnh concurrency.

Không nên để queue không giới hạn chỉ vì muốn producer luôn nhận thành công. Queue tăng liên tục là một dạng tích tụ lỗi vận hành.

## 12. Cô lập ở cấp process, container và tài nguyên

Các ranh giới thực thi khác nhau cung cấp mức cô lập khác nhau.

### 12.1. Module trong cùng process

Module có thể độc lập thiết kế nhưng chia sẻ:

- heap và garbage collector;
- CPU;
- thread pool;
- event loop;
- file descriptor;
- process lifecycle.

Một lỗi nghiêm trọng như out-of-memory hoặc process crash có thể ảnh hưởng tất cả module. Cô lập ở mức code không ngăn được sự cố process-wide.

### 12.2. Process riêng

Chạy thành phần trong process riêng có thể cô lập crash và một số lỗi bộ nhớ. Nhưng chúng vẫn có thể chia sẻ host CPU, memory, disk, network hoặc database. Cần giới hạn tài nguyên và giám sát host.

### 12.3. Container và orchestration

Container có thể cung cấp:

- memory và CPU request/limit;
- health check và restart;
- network policy;
- filesystem boundary;
- deployment và scaling riêng.

Container không phải một failure domain tuyệt đối. Nhiều container có thể nằm trên cùng node, cùng zone hoặc cùng database. Một node hoặc dependency dùng chung vẫn có thể gây ảnh hưởng rộng.

### 12.4. Availability zone và region

Phân bố instance qua nhiều zone giúp giảm ảnh hưởng của sự cố hạ tầng cục bộ. Nhưng dữ liệu, quorum, replication và network giữa zone cần được thiết kế phù hợp. Multi-region có độ phức tạp lớn hơn về consistency, failover và dữ liệu.

Không nên chọn mức cô lập chỉ theo xu hướng. Hãy dựa trên mục tiêu availability, recovery time, recovery point, chi phí và failure mode cần chống chịu.

## 13. Thiết kế dependency để không khuếch đại lỗi

Cách các thành phần phụ thuộc nhau ảnh hưởng đến cả khả năng thay đổi và khả năng chịu lỗi.

### 13.1. Dependency đồng bộ hay bất đồng bộ

Đồng bộ phù hợp khi caller cần kết quả ngay và dependency có SLA đáp ứng deadline. Bất đồng bộ phù hợp khi công việc có thể hoàn tất sau và caller có thể theo dõi trạng thái.

Không chuyển một thao tác đồng bộ thành bất đồng bộ mà giữ nguyên hợp đồng và giả định kết quả đã có. Hãy công bố trạng thái accepted/pending, operation ID và cách nhận kết quả.

### 13.2. Critical path và optional dependency

Phân loại dependency:

- critical: cần thiết để hoàn thành thao tác cốt lõi;
- optional: có thể bỏ qua hoặc suy giảm;
- asynchronous: có thể xử lý sau;
- auxiliary: chỉ phục vụ quan sát hoặc trải nghiệm bổ sung.

Ví dụ, xác thực quyền truy cập có thể là critical; recommendation có thể là optional; gửi email xác nhận có thể asynchronous; tracing exporter là auxiliary.

Phân loại này giúp chọn timeout, fallback và failure policy. Không dùng fallback để bỏ qua một dependency bảo vệ quyền hoặc tính đúng đắn.

### 13.3. Giữ dependency graph có thể hiểu

Một service gọi nhiều service khác theo chuỗi dài sẽ tăng latency và điểm thất bại. Hãy giảm hop không cần thiết, tránh vòng gọi đồng bộ và không tạo một service trung gian chỉ để chuyển tiếp mọi request.

Nếu một quy trình dài cần nhiều bước, process manager hoặc saga có thể làm rõ trạng thái và phục hồi.

### 13.4. Dependency inversion hỗ trợ nhưng không tự cô lập lỗi

Port giúp caller không phụ thuộc implementation cụ thể. Adapter giúp chuyển đổi giao thức. Tuy nhiên, một lời gọi qua interface vẫn có thể timeout, làm cạn pool hoặc trả lỗi. Cần thêm timeout, bulkhead, circuit breaker và policy phù hợp ở ranh giới runtime.

## 14. Quan sát và điều khiển trạng thái suy giảm

Cô lập lỗi cần tín hiệu để phát hiện, chẩn đoán và xác nhận phục hồi.

### 14.1. Metrics

Theo dõi:

- tỷ lệ lỗi và timeout theo dependency;
- latency p50, p95, p99;
- số request đang chờ;
- số slot/pool đang dùng;
- số lần retry;
- circuit breaker state;
- queue depth và oldest-message age;
- fallback/degradation rate;
- saturation CPU, memory, connection và worker.

### 14.2. Logs và traces

Log nên có correlation ID, dependency name, operation, timeout, retry attempt và kết quả cuối. Tránh ghi token, secret hoặc payload nhạy cảm.

Distributed tracing giúp thấy thời gian ở từng hop và xác định nơi request bị chậm. Cần truyền trace context qua message nếu nền tảng hỗ trợ.

### 14.3. Health check

Phân biệt:

- liveness: process còn hoạt động và không bị kẹt ở trạng thái cần restart;
- readiness: instance có thể nhận traffic;
- dependency health: tình trạng của dịch vụ phụ thuộc.

Không nên đánh dấu toàn bộ ứng dụng unready chỉ vì một tính năng optional bị lỗi, nếu phần cốt lõi vẫn phục vụ được. Nếu readiness phụ thuộc mọi dependency, một sự cố có thể khiến toàn bộ instance bị loại khỏi load balancer và làm tình hình tệ hơn.

### 14.4. Alert theo tác động người dùng

Một circuit breaker mở trong vài giây có thể là tín hiệu, nhưng alert nên xem xét tỷ lệ request thất bại, SLO, mức độ suy giảm và thời gian kéo dài. Không tạo alert chỉ theo từng log lỗi riêng lẻ.

## 15. Kiểm thử cô lập lỗi

Unit test xác nhận logic cục bộ, nhưng không chứng minh hệ thống chịu được dependency chậm, hết tài nguyên hoặc mất kết nối. Cần kiểm thử các failure mode quan trọng.

### 15.1. Timeout test

Dùng fake dependency cố ý chậm hơn deadline và xác nhận:

- caller trả trong giới hạn;
- worker hoặc slot được giải phóng;
- kết quả chưa xác định được thể hiện đúng với thao tác có tác dụng phụ;
- request khác vẫn được phục vụ.

### 15.2. Bulkhead test

Cho dependency optional treo hoặc xử lý chậm, gửi nhiều request và xác nhận:

- concurrency không vượt giới hạn;
- pool của chức năng cốt lõi còn slot;
- request vượt giới hạn nhận lỗi hoặc fallback có kiểm soát;
- tài nguyên được giải phóng sau lỗi và cancellation.

### 15.3. Circuit breaker test

Kiểm tra:

- lỗi vượt ngưỡng làm circuit mở;
- request khi open không gọi dependency;
- sau thời gian chờ có probe half-open;
- probe thành công đóng circuit;
- probe thất bại mở lại;
- lỗi nghiệp vụ bình thường không làm circuit mở.

### 15.4. Retry test

Kiểm tra:

- chỉ retry lỗi được phép;
- số lần và tổng thời gian bị giới hạn;
- backoff/jitter theo chính sách;
- deadline được truyền xuống;
- request có tác dụng phụ dùng idempotency;
- không retry nhiều tầng ngoài dự kiến.

### 15.5. Graceful degradation test

Khi Recommendation hoặc Analytics lỗi, trang đơn hàng vẫn phục vụ phần dữ liệu cốt lõi. Khi Payment hoặc Authorization lỗi, hệ thống không được giả vờ thanh toán thành công.

Kiểm tra nội dung trả về có biểu thị dữ liệu cũ, thiếu hoặc không khả dụng đúng cách.

### 15.6. Fault injection và chaos testing

Fault injection chủ động tạo timeout, lỗi mạng, process restart, queue delay hoặc database slowdown trong môi trường kiểm thử. Chaos testing mở rộng việc thử nghiệm failure mode trong môi trường có kiểm soát.

Bắt đầu với phạm vi nhỏ, giả thuyết rõ, điều kiện dừng và tín hiệu phục hồi. Không tạo sự cố diện rộng trên production nếu chưa có cơ chế bảo vệ và quyền thực hiện phù hợp.

## 16. Ví dụ tổng hợp: bảo vệ trang đơn hàng khỏi Recommendation

Giả sử trang Order cần dữ liệu đơn hàng, trạng thái thanh toán và gợi ý sản phẩm. Gợi ý không phải điều kiện để người dùng xem đơn.

### 16.1. Thiết kế phụ thuộc

CheckoutPage dùng các port:

~~~python
class OrderQuery(Protocol):
    def get(self, order_id: OrderId) -> OrderView:
        ...

class PaymentStatusQuery(Protocol):
    def get_status(self, payment_id: PaymentId) -> PaymentStatusView:
        ...

class RecommendationQuery(Protocol):
    def get_for_order(self, order_id: OrderId) -> RecommendationView:
        ...
~~~

Các kiểu công khai không chứa ORM entity hoặc response của provider. Đây là phần độc lập thiết kế.

### 16.2. Chính sách runtime

~~~python
def build_order_page(order_id):
    order = order_query.get(order_id)
    payment = payment_status_query.get(
        order.payment_id,
        timeout=0.8,
    )

    try:
        recommendations = recommendation_bulkhead.call(
            lambda: recommendation_query.get_for_order(
                order_id,
                timeout=0.2,
            ),
            circuit_breaker=recommendation_circuit,
        )
    except DependencyUnavailable:
        recommendations = RecommendationView.unavailable()

    return OrderPage(order, payment, recommendations)
~~~

Đoạn mã minh họa ý tưởng; API thực tế cần dùng async/cancellation và truyền deadline thống nhất. Payment được xem là dữ liệu quan trọng của trang nên có timeout và lỗi rõ. Recommendation có thể suy giảm. Nếu Payment status không lấy được, giao diện cần hiển thị trạng thái chưa thể xác minh thay vì đoán đã thanh toán.

### 16.3. Failure policy

| Dependency | Vai trò | Khi lỗi |
|---|---|---|
| Order Query | Cốt lõi | Trả lỗi có kiểm soát; không dựng trang giả |
| Payment Status | Quan trọng | Hiển thị chưa thể xác minh và cho phép thử lại |
| Recommendation | Bổ sung | Bỏ phần gợi ý hoặc dùng cache có nhãn độ mới |
| Analytics | Quan sát | Không chặn response; ghi nhận lỗi riêng |

### 16.4. Kiểm thử

- Fake Recommendation chậm và xác nhận Order page vẫn trả trong deadline.
- Làm đầy recommendation semaphore và xác nhận Payment query vẫn có tài nguyên.
- Mô phỏng circuit open và xác nhận không gọi provider.
- Mô phỏng Payment timeout và xác nhận UI không hiển thị trạng thái đã thu.
- Thay implementation Recommendation mà không sửa kiểu dữ liệu hoặc quy tắc của Order.

Ví dụ này kiểm tra cả hai trục: port bảo vệ thiết kế, còn timeout/bulkhead/circuit breaker/fallback giới hạn lỗi lúc chạy.

## 17. Những sai lầm thường gặp

### 17.1. Nghĩ rằng interface đồng nghĩa với fault isolation

Interface giới hạn kiến thức về implementation. Nó không giới hạn CPU, memory, thread, connection hoặc thời gian chờ. Cần cơ chế runtime riêng.

### 17.2. Nghĩ rằng container riêng đồng nghĩa với thiết kế độc lập

Container không ngăn dịch vụ phụ thuộc schema, shared ORM model hoặc phải triển khai cùng nhau. Hãy kiểm tra hợp đồng và quyền sở hữu dữ liệu.

### 17.3. Chỉ đặt timeout ở client ngoài cùng

Một lời gọi nội bộ có thể vẫn treo và giữ tài nguyên. Deadline cần được truyền qua các hop và mỗi dependency cần giới hạn phù hợp.

### 17.4. Retry mọi lỗi

Retry lỗi nghiệp vụ hoặc thao tác không idempotent có thể tạo tác dụng phụ trùng và tăng tải. Phân loại lỗi và giới hạn retry.

### 17.5. Circuit breaker thay cho timeout

Circuit breaker cần kết quả lời gọi để đánh giá. Lời gọi treo vô hạn vẫn có thể chiếm tài nguyên. Dùng cả timeout và breaker.

### 17.6. Fallback trả dữ liệu cũ mà không công bố

Dữ liệu cũ có thể sai trong quyết định thanh toán, tồn kho hoặc quyền. Fallback phải có ngữ nghĩa và giới hạn rõ.

### 17.7. Bulkhead nhưng vẫn dùng chung tài nguyên không giới hạn

Tách semaphore mà vẫn dùng một connection pool không giới hạn hoặc một node quá tải có thể chưa đủ. Cần xem toàn bộ tài nguyên dùng chung.

### 17.8. Queue không có giới hạn

Queue vô hạn chỉ trì hoãn sự cố và có thể làm cạn storage. Cần backpressure, TTL, quota và DLQ.

### 17.9. Health check phụ thuộc mọi dịch vụ

Một dependency optional lỗi có thể khiến toàn bộ instance bị loại khỏi traffic. Readiness nên phản ánh khả năng phục vụ chức năng cốt lõi.

### 17.10. Chỉ kiểm thử happy path

Hệ thống có thể hoạt động khi mọi dependency khỏe nhưng sụp đổ khi một dependency chậm. Cần kiểm thử timeout, saturation, retry, duplicate và recovery.

## 18. Quy trình đánh giá hai loại độc lập

Khi review một thành phần hoặc hệ thống, hãy làm hai lượt đánh giá riêng.

### 18.1. Đánh giá độc lập về thiết kế

1. Xác định trách nhiệm và dữ liệu thuộc sở hữu.
2. Kiểm tra API/port có phản ánh nhu cầu caller không.
3. Tìm import, truy vấn hoặc kiểu dữ liệu rò rỉ implementation.
4. Kiểm tra hướng phụ thuộc và vòng phụ thuộc.
5. Đánh giá mức tác động khi schema hoặc implementation thay đổi.
6. Xác nhận có thể thay implementation bằng adapter/fake mà không sửa chính sách.

### 18.2. Đánh giá cô lập lỗi lúc chạy

1. Vẽ đường gọi và dependency đồng bộ/bất đồng bộ.
2. Xác định failure domain và tài nguyên chia sẻ.
3. Đặt timeout và deadline cho critical path.
4. Giới hạn concurrency, pool, queue và quota.
5. Chọn retry, idempotency và circuit breaker.
6. Xác định fallback hoặc graceful degradation theo ý nghĩa dữ liệu.
7. Thiết kế health check, metric, log và trace.
8. Kiểm thử failure mode và khả năng phục hồi.

### 18.3. Đánh giá kết hợp

Sau hai lượt, hãy hỏi:

- Một thay đổi implementation có buộc nhiều consumer sửa không?
- Một lỗi runtime có thể làm cạn tài nguyên của thành phần khác không?
- Các thành phần có cùng phụ thuộc vào một failure domain không?
- Hợp đồng có công bố đúng trạng thái khi dependency không khả dụng không?
- Cơ chế fallback có giữ tính đúng đắn nghiệp vụ không?
- Hệ thống có thể phục hồi mà không cần triển khai đồng loạt không?

## 19. Checklist review

**Độc lập về thiết kế**

- [ ] Mỗi thành phần có trách nhiệm và owner rõ?
- [ ] Caller phụ thuộc vào hợp đồng ổn định thay vì implementation?
- [ ] Schema, model, exception và trạng thái nội bộ không rò rỉ?
- [ ] Thay đổi nội bộ không buộc consumer không liên quan sửa?
- [ ] Có thể kiểm thử và thay implementation qua adapter?

**Cô lập lỗi lúc chạy**

- [ ] Các dependency có timeout và deadline phù hợp?
- [ ] Tài nguyên được giới hạn theo dependency hoặc loại công việc?
- [ ] Có bulkhead cho tác vụ có thể gây saturation?
- [ ] Circuit breaker phân loại đúng lỗi?
- [ ] Retry có giới hạn, backoff, jitter và idempotency?
- [ ] Queue có backpressure, TTL và DLQ?
- [ ] Fallback không làm sai ý nghĩa nghiệp vụ?
- [ ] Health check không để dependency optional làm ngừng toàn hệ thống?
- [ ] Có metric, log và trace cho latency, lỗi và saturation?
- [ ] Có kiểm thử fault injection và phục hồi?

## 20. Ghi nhớ

- Độc lập về thiết kế giới hạn tác động của thay đổi mã nguồn, dữ liệu và hợp đồng.
- Cô lập lỗi lúc chạy giới hạn phạm vi ảnh hưởng khi dependency hoặc tài nguyên gặp sự cố.
- Hai khái niệm liên quan nhưng không thay thế nhau: interface không tự cô lập lỗi; process/container riêng không tự tạo hợp đồng ổn định.
- Failure domain cần được xác định theo tiến trình, tài nguyên, database, node, zone và dependency thực tế.
- Timeout, deadline, bulkhead và circuit breaker giúp giới hạn thời gian chờ và tài nguyên bị chiếm.
- Retry cần có giới hạn, backoff, jitter và idempotency khi có tác dụng phụ.
- Fallback và graceful degradation phải giữ đúng ý nghĩa nghiệp vụ; không biến trạng thái chưa biết thành thành công.
- Queue tách thời gian nhưng vẫn cần backpressure, TTL, DLQ và quan sát backlog.
- Kiểm thử cần bao gồm cả thay đổi thiết kế lẫn lỗi lúc chạy, saturation và phục hồi.

Một thành phần chỉ thực sự bền vững khi nó vừa có thể thay đổi qua hợp đồng rõ ràng, vừa có giới hạn tác động khi một dependency gặp sự cố. Đánh giá riêng hai trục giúp tránh nhầm lẫn giữa kiến trúc dễ thay đổi và hệ thống có khả năng tiếp tục phục vụ khi lỗi xảy ra.
