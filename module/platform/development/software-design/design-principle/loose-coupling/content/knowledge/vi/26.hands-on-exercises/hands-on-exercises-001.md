# Phân tích ứng dụng có logic nghiệp vụ tạo trực tiếp phụ thuộc kỹ thuật

## Mục tiêu thực hành

Trong bài thực hành này, bạn sẽ phân tích một ứng dụng xử lý thanh toán đơn hàng. Logic nghiệp vụ tự tạo kết nối cơ sở dữ liệu, cổng thanh toán và bộ gửi email ngay bên trong phương thức xử lý. Nhiệm vụ của bạn là tìm ra các phụ thuộc đang bị gắn chặt, xác định hợp đồng hành vi cần bảo toàn và đề xuất cách chuyển dần sang thiết kế liên kết lỏng.

Sau khi hoàn thành, bạn có thể:

- Phân biệt chính sách nghiệp vụ với chi tiết hạ tầng.
- Lần theo đồ thị phụ thuộc từ logic nghiệp vụ đến các lớp kỹ thuật cụ thể.
- Chỉ ra tác động của việc khởi tạo phụ thuộc trực tiếp đối với kiểm thử, thay thế implementation và bảo trì.
- Ghi nhận hành vi quan sát được trước khi thay đổi cấu trúc.
- Đề xuất các abstraction hẹp theo nhu cầu của bên gọi.
- Thiết kế cách tiêm phụ thuộc và vị trí lắp ghép implementation.
- Viết kiểm thử dùng fake để xác nhận kết quả và thứ tự tác động phụ.

## 1. Bối cảnh

Một cửa hàng trực tuyến có chức năng thanh toán đơn hàng. Khi khách hàng xác nhận thanh toán, ứng dụng cần:

1. Tìm đơn hàng trong cơ sở dữ liệu.
2. Kiểm tra đơn hàng tồn tại và đang ở trạng thái có thể thanh toán.
3. Gửi yêu cầu thu tiền đến nhà cung cấp thanh toán.
4. Lưu mã giao dịch và chuyển đơn hàng sang trạng thái đã thanh toán.
5. Gửi email xác nhận cho khách hàng.
6. Trả kết quả cho bên gọi.

Đoạn mã dưới đây là phiên bản hiện tại. Các lớp adapter như **PostgresOrderRepository**, **StripePaymentGateway** và **SmtpReceiptSender** đại diện cho phần tích hợp kỹ thuật đã có trong hệ thống.

~~~python
import os
import psycopg


class OrderNotFound(Exception):
    pass


class OrderCannotBePaid(Exception):
    pass


class CheckoutService:
    def checkout(self, order_id):
        # Logic nghiệp vụ tự tạo kết nối và repository cụ thể.
        connection = psycopg.connect(os.environ["DATABASE_URL"])
        orders = PostgresOrderRepository(connection)

        order = orders.get(order_id)
        if order is None:
            connection.close()
            raise OrderNotFound(order_id)

        if order.status != "PENDING":
            connection.close()
            raise OrderCannotBePaid(order_id)

        # Logic nghiệp vụ tự tạo cổng thanh toán cụ thể.
        payments = StripePaymentGateway(
            api_key=os.environ["STRIPE_SECRET_KEY"]
        )
        receipt = payments.charge(
            amount=order.total,
            currency=order.currency,
            idempotency_key=order.id,
        )

        orders.mark_paid(
            order_id=order.id,
            transaction_id=receipt.transaction_id,
        )
        connection.close()

        # Logic nghiệp vụ tự tạo bộ gửi email cụ thể.
        sender = SmtpReceiptSender(
            host=os.environ["SMTP_HOST"],
            username=os.environ["SMTP_USERNAME"],
            password=os.environ["SMTP_PASSWORD"],
        )
        sender.send_payment_confirmation(
            to=order.customer_email,
            order_id=order.id,
            amount=order.total,
            currency=order.currency,
        )

        return {
            "order_id": order.id,
            "status": "PAID",
            "transaction_id": receipt.transaction_id,
        }
~~~

Đây là mã để phân tích, không phải hướng dẫn triển khai thanh toán thật. Các adapter, cấu hình môi trường và kiểu dữ liệu của đơn hàng được giả định là đã tồn tại. Hãy tập trung vào cách **CheckoutService** lựa chọn và tạo các thành phần kỹ thuật.

## 2. Nhiệm vụ A — Lần theo phụ thuộc

Đọc mã và lập danh sách mọi phụ thuộc mà **CheckoutService** sử dụng. Với mỗi phụ thuộc, ghi rõ nó phục vụ chính sách nghiệp vụ hay một chi tiết kỹ thuật.

Hãy trả lời các câu hỏi:

1. Có những đối tượng hoặc API cụ thể nào được tạo bên trong phương thức checkout()?
2. Những cấu hình nào được đọc trực tiếp từ biến môi trường?
3. Phần nào quyết định đơn hàng có được thanh toán hay không?
4. Phần nào giao tiếp với cơ sở dữ liệu, nhà cung cấp thanh toán và máy chủ email?
5. Nếu thay PostgreSQL bằng một kho dữ liệu khác, cần sửa những phần nào?
6. Nếu muốn kiểm thử mà không kết nối mạng hoặc cơ sở dữ liệu thật, cần thay thế những thành phần nào?

Gợi ý: đừng chỉ tìm từ khóa khởi tạo đối tượng. Một lời gọi như psycopg.connect(...), thao tác đọc biến môi trường hay truy cập API cụ thể cũng tạo ra sự phụ thuộc vào hạ tầng.

### Bảng phân tích mẫu

| Thành phần hoặc quyết định | Vai trò | Loại |
|---|---|---|
| Kiểm tra đơn hàng có tồn tại | Quy tắc xử lý thanh toán | Nghiệp vụ |
| Kiểm tra trạng thái PENDING | Điều kiện nghiệp vụ | Nghiệp vụ |
| psycopg.connect | Mở kết nối PostgreSQL | Kỹ thuật |
| PostgresOrderRepository | Đọc và cập nhật dữ liệu qua PostgreSQL | Kỹ thuật |
| StripePaymentGateway | Gọi nhà cung cấp thanh toán | Kỹ thuật |
| SmtpReceiptSender | Gửi email qua SMTP | Kỹ thuật |
| DATABASE_URL, STRIPE_SECRET_KEY, cấu hình SMTP | Cấu hình hạ tầng | Kỹ thuật |

Hoàn thành bảng bằng cách bổ sung các phương thức và dữ liệu cụ thể mà từng thành phần sử dụng.

## 3. Nhiệm vụ B — Vẽ đồ thị phụ thuộc và xác định tác động

Hãy biểu diễn các quan hệ tạo lập và sử dụng phụ thuộc hiện tại. Sơ đồ dưới đây tóm tắt cấu trúc có thể suy ra từ đoạn mã:

~~~mermaid
flowchart TD
    Caller[Bên gọi] --> Service[CheckoutService]
    Service --> Driver[psycopg.connect]
    Service --> Repo[PostgresOrderRepository]
    Service --> Pay[StripePaymentGateway]
    Service --> Mail[SmtpReceiptSender]
    Repo --> DB[(PostgreSQL)]
    Pay --> Provider[Nhà cung cấp thanh toán]
    Mail --> SMTP[Máy chủ SMTP]
~~~

Sau đó, phân tích tác động của thiết kế hiện tại:

- **Khả năng kiểm thử:** vì sao kiểm thử đơn vị có thể vô tình mở kết nối hoặc gọi dịch vụ thật? Cần kiểm soát những gì để kiểm thử an toàn và lặp lại được?
- **Khả năng thay thế:** nếu chuyển sang nhà cung cấp thanh toán khác, logic nghiệp vụ phải biết những chi tiết nào?
- **Khả năng bảo trì:** khi cách cấu hình SMTP thay đổi, tại sao một phương thức nghiệp vụ lại có thể cần sửa?
- **Vòng đời tài nguyên:** ai chịu trách nhiệm đóng kết nối nếu truy vấn, thu tiền hoặc cập nhật đơn hàng phát sinh lỗi?
- **Khả năng mở rộng:** nếu một luồng khác cũng cần gửi email, liệu nó có thể dùng chung hợp đồng gửi thông báo hay phải biết về SMTP?

Đánh dấu từng vấn đề theo mức độ ảnh hưởng: cao, trung bình hoặc thấp. Nêu một tình huống thay đổi cụ thể để giải thích cho mỗi đánh giá.

## 4. Nhiệm vụ C — Ghi nhận hành vi cần bảo toàn

Trước khi refactor, hãy xác định hợp đồng hiện tại của phương thức checkout(). Với mã mẫu, luồng thành công có thứ tự tác động phụ như sau:

1. Đọc đơn hàng.
2. Gửi yêu cầu thu tiền với số tiền, loại tiền và khóa idempotency của đơn hàng.
3. Lưu mã giao dịch và đánh dấu đơn hàng đã thanh toán.
4. Gửi email xác nhận.
5. Trả về mã đơn hàng, trạng thái PAID và mã giao dịch.

Ghi nhận cả các trường hợp lỗi:

| Tình huống | Hành vi cần xác minh |
|---|---|
| Không tìm thấy đơn hàng | Phát sinh OrderNotFound; không gọi cổng thanh toán hoặc gửi email |
| Đơn hàng không ở trạng thái PENDING | Phát sinh OrderCannotBePaid; không thu tiền |
| Cổng thanh toán thất bại | Lỗi thanh toán truyền ra; không đánh dấu đã thanh toán và không gửi email |
| Lưu trạng thái đã thanh toán thất bại sau khi thu tiền | Ghi nhận lỗi lưu dữ liệu và xác định mã idempotency được dùng khi thử lại |
| Gửi email thất bại sau khi lưu thanh toán | Lỗi gửi email truyền ra theo mã hiện tại; đơn hàng đã được lưu là đã thanh toán |

Trong một hệ thống thực tế, một số hành vi có thể là lỗi thiết kế hoặc cần thay đổi nghiệp vụ. Ở bài tập này, trước tiên hãy ghi lại điều mã hiện tại thể hiện. Nếu đề xuất thay đổi như dùng transactional outbox để gửi email đáng tin cậy hơn, hãy ghi rõ đó là một thay đổi hành vi hoặc kiến trúc cần được đánh giá riêng.

**Câu hỏi quan trọng:** nếu chuyển lời gọi gửi email lên trước thao tác lưu thanh toán, điều gì có thể xảy ra khi thao tác lưu thất bại? Nếu chuyển thao tác thu tiền xuống sau khi lưu, điều gì có thể xảy ra khi cổng thanh toán từ chối? Dùng thứ tự tác động phụ để giải thích.

## 5. Nhiệm vụ D — Đề xuất các hợp đồng cộng tác

Thiết kế abstraction dựa trên nhu cầu của **CheckoutService**. Không đưa chi tiết PostgreSQL, Stripe hoặc SMTP vào hợp đồng nghiệp vụ.

Một hướng thiết kế phù hợp là ba cổng (port):

| Hợp đồng | Trách nhiệm mà nghiệp vụ cần |
|---|---|
| OrderRepository | Tìm đơn hàng và đánh dấu đơn hàng đã thanh toán |
| PaymentGateway | Thu tiền và trả về biên nhận giao dịch |
| ReceiptSender | Gửi thông tin xác nhận thanh toán |

Hãy viết chữ ký phương thức cho từng hợp đồng. Xem xét:

- Dữ liệu đầu vào có đủ để adapter thực hiện công việc không?
- Kiểu kết quả có che giấu kiểu dữ liệu riêng của nhà cung cấp không?
- Lỗi nào cần được chuẩn hóa để nghiệp vụ xử lý?
- Có cần truyền khóa idempotency khi thu tiền không? Vì sao?
- Hợp đồng có chứa cấu hình kết nối, API key hoặc đối tượng connection không? Nếu có, hãy giải thích vì sao đó có thể là dấu hiệu ranh giới chưa đúng.

Ví dụ, hợp đồng thanh toán nên nói về ý định thu tiền và dữ liệu nghiệp vụ cần thiết. Nó không nên yêu cầu **CheckoutService** tạo HTTP client hoặc truyền URL endpoint của Stripe.

## 6. Nhiệm vụ E — Refactor theo từng bước

Hãy đề xuất một chuỗi thay đổi nhỏ. Sau mỗi bước, chạy lại các kiểm thử đặc tả hành vi đã viết ở nhiệm vụ C.

### Bước 1: Tạo điểm thay thế cho việc khởi tạo

Nếu việc thay đổi toàn bộ call site cùng lúc quá rủi ro, trước tiên hãy gom thao tác tạo repository, cổng thanh toán và bộ gửi email vào các factory hoặc phương thức riêng. Mục tiêu là tạo một điểm chuyển tiếp để kiểm thử có thể thay thế việc tạo đối tượng.

Đây chỉ là bước đệm. Nếu **CheckoutService** vẫn tự chọn lớp kỹ thuật cụ thể và đọc cấu hình hạ tầng, phụ thuộc vẫn nằm trong logic nghiệp vụ.

### Bước 2: Định nghĩa hợp đồng

Tạo các giao diện hoặc protocol cho **OrderRepository**, **PaymentGateway** và **ReceiptSender**. Hãy đặt hợp đồng ở phía ứng dụng hoặc miền nghiệp vụ, nơi xác định nhu cầu cộng tác.

### Bước 3: Tiêm phụ thuộc qua constructor

Chuyển **CheckoutService** để nhận các hợp đồng từ bên ngoài. Phiên bản đích có thể có cấu trúc như sau:

~~~python
class CheckoutService:
    def __init__(self, orders, payments, receipt_sender):
        self._orders = orders
        self._payments = payments
        self._receipt_sender = receipt_sender

    def checkout(self, order_id):
        order = self._orders.get(order_id)
        if order is None:
            raise OrderNotFound(order_id)

        if order.status != "PENDING":
            raise OrderCannotBePaid(order_id)

        receipt = self._payments.charge(
            amount=order.total,
            currency=order.currency,
            idempotency_key=order.id,
        )

        self._orders.mark_paid(
            order_id=order.id,
            transaction_id=receipt.transaction_id,
        )

        self._receipt_sender.send_payment_confirmation(
            to=order.customer_email,
            order_id=order.id,
            amount=order.total,
            currency=order.currency,
        )

        return {
            "order_id": order.id,
            "status": "PAID",
            "transaction_id": receipt.transaction_id,
        }
~~~

Đây là khung minh họa cho cấu trúc phụ thuộc. Hãy điều chỉnh tên kiểu và chữ ký theo hợp đồng bạn đã thiết kế. Điều cần kiểm tra là **CheckoutService** không còn tự tạo adapter, mở kết nối hoặc đọc cấu hình kỹ thuật; thứ tự nghiệp vụ và dữ liệu trả về vẫn được giữ.

### Bước 4: Lắp ghép implementation tại composition root

Composition root là nơi khởi tạo và kết nối các implementation cụ thể. Ví dụ:

~~~python
def build_checkout_service(connection_pool, settings):
    orders = PostgresOrderRepository(connection_pool)
    payments = StripePaymentGateway(
        api_key=settings.stripe_secret_key
    )
    receipt_sender = SmtpReceiptSender(
        host=settings.smtp_host,
        username=settings.smtp_username,
        password=settings.smtp_password,
    )

    return CheckoutService(
        orders=orders,
        payments=payments,
        receipt_sender=receipt_sender,
    )
~~~

Trong ví dụ này, **connection_pool** và **settings** được cung cấp ở tầng khởi động ứng dụng. Các adapter quản lý chi tiết kết nối và giao tiếp với nhà cung cấp. Hãy xác định phạm vi vòng đời phù hợp cho connection pool, HTTP client và mail client; không tạo một kết nối dùng chung lâu dài nếu thư viện yêu cầu vòng đời khác.

Sau khi cập nhật các nơi khởi tạo **CheckoutService**, loại bỏ factory chuyển tiếp và tham số mặc định cũ. Tìm mọi call site để bảo đảm không còn đường khởi tạo âm thầm dùng adapter cụ thể bên trong logic nghiệp vụ.

## 7. Nhiệm vụ F — Viết kiểm thử bằng fake

Tạo các fake thực hiện đúng hợp đồng cộng tác và ghi lại sự kiện. Ví dụ dưới đây minh họa cách kiểm tra thứ tự:

~~~python
class FakeOrderRepository:
    def __init__(self, order, events):
        self.order = order
        self.events = events
        self.marked = []

    def get(self, order_id):
        self.events.append("get_order")
        if self.order is None or self.order.id != order_id:
            return None
        return self.order

    def mark_paid(self, order_id, transaction_id):
        self.events.append("mark_paid")
        self.marked.append((order_id, transaction_id))


class FakePaymentGateway:
    def __init__(self, events):
        self.events = events
        self.calls = []

    def charge(self, amount, currency, idempotency_key):
        self.events.append("charge")
        self.calls.append((amount, currency, idempotency_key))
        return PaymentReceipt(transaction_id="TX-100")


class FakeReceiptSender:
    def __init__(self, events):
        self.events = events
        self.sent = []

    def send_payment_confirmation(
        self, to, order_id, amount, currency
    ):
        self.events.append("send_receipt")
        self.sent.append((to, order_id, amount, currency))
~~~

Viết kiểm thử cho ít nhất các trường hợp sau:

1. Thanh toán thành công: kết quả đúng, khóa idempotency bằng mã đơn hàng và chuỗi sự kiện là get_order, charge, mark_paid, send_receipt.
2. Không tìm thấy đơn hàng: phát sinh đúng lỗi; không có sự kiện charge, mark_paid hoặc send_receipt.
3. Đơn hàng không ở trạng thái PENDING: không thu tiền và không gửi email.
4. Cổng thanh toán thất bại: không đánh dấu đơn hàng đã thanh toán và không gửi email.
5. Gửi email thất bại: xác minh đơn hàng đã được đánh dấu thanh toán trước khi lỗi gửi email truyền ra.

Để kiểm tra trường hợp lỗi, hãy tạo fake có thể được cấu hình để phát sinh ngoại lệ. Không cần mock psycopg, SMTP hoặc thư viện của nhà cung cấp trong kiểm thử đơn vị của **CheckoutService**, vì các chi tiết đó thuộc trách nhiệm của adapter.

Ngoài kiểm thử nghiệp vụ, hãy đề xuất kiểm thử hợp đồng hoặc tích hợp riêng cho từng adapter:

- **PostgresOrderRepository:** ánh xạ đúng dữ liệu đơn hàng và cập nhật trạng thái cùng mã giao dịch.
- **StripePaymentGateway:** gửi đúng số tiền, loại tiền và idempotency key; chuyển đổi lỗi nhà cung cấp thành lỗi thuộc hợp đồng ứng dụng.
- **SmtpReceiptSender:** ánh xạ đúng người nhận và nội dung; xử lý lỗi kết nối theo hợp đồng đã công bố.

## 8. Câu hỏi thảo luận và mở rộng

1. Trong phiên bản ban đầu, **CheckoutService** vừa điều phối quy trình nghiệp vụ vừa quyết định cách kết nối với ba hệ thống kỹ thuật. Sau refactor, trách nhiệm nào thuộc về service, trách nhiệm nào thuộc về adapter và composition root?
2. Việc tiêm phụ thuộc có tự động bảo đảm thiết kế liên kết lỏng không? Hãy nêu ví dụ về một interface quá rộng hoặc phản chiếu nguyên xi API của Stripe khiến liên kết vẫn chặt.
3. Nếu ứng dụng có thêm một nhà cung cấp thanh toán, cần thay đổi thành phần nào? Có cần sửa **CheckoutService** không?
4. Nếu gửi email thất bại sau khi đơn hàng đã thanh toán, làm sao để thử gửi lại mà không thu tiền lần nữa? Hãy thảo luận về transactional outbox, retry và idempotency như một cải tiến kiến trúc riêng.
5. Nếu **CheckoutService** được tạo một lần cho toàn ứng dụng, những phụ thuộc nào có thể dùng chung an toàn? Những tài nguyên nào cần phạm vi theo request hoặc tác vụ?
6. Nếu một kiểm thử thất bại sau refactor, làm sao phân biệt lỗi do thay đổi cấu trúc với thay đổi hợp đồng hành vi?

## 9. Sản phẩm cần nộp

Hoàn thành bài thực hành bằng cách chuẩn bị:

- Bảng liệt kê phụ thuộc ban đầu, phân loại nghiệp vụ/kỹ thuật và giải thích tác động.
- Sơ đồ phụ thuộc trước và sau refactor.
- Danh sách hành vi quan sát được và các trường hợp lỗi cần giữ.
- Đề xuất hợp đồng cho repository, payment gateway và receipt sender.
- Bản refactor hoặc mã giả thể hiện constructor injection và composition root.
- Bộ kiểm thử fake xác nhận luồng thành công, các trường hợp từ chối và thứ tự tác động phụ.
- Một đoạn giải thích các thay đổi hành vi hoặc rủi ro còn lại cần được xử lý bằng quyết định riêng.

## 10. Tiêu chí tự đánh giá

| Tiêu chí | Đạt | Cần bổ sung |
|---|---|---|
| Nhận diện phụ thuộc | Chỉ ra đầy đủ kết nối, adapter và cấu hình hạ tầng được tạo hoặc đọc trong logic nghiệp vụ | Bỏ sót một phụ thuộc hoặc nhầm chi tiết kỹ thuật với chính sách nghiệp vụ |
| Hợp đồng hành vi | Ghi nhận kết quả, ngoại lệ và thứ tự tác động phụ | Chỉ kiểm tra kết quả thành công |
| Thiết kế abstraction | Hợp đồng nhỏ, diễn đạt nhu cầu của ứng dụng | Hợp đồng phụ thuộc kiểu hoặc API riêng của nhà cung cấp |
| Dependency injection | Service nhận phụ thuộc qua constructor | Service vẫn tự tạo implementation cụ thể |
| Composition root | Implementation cụ thể được lắp ghép ở tầng khởi động phù hợp | Cấu hình và khởi tạo vẫn nằm trong logic nghiệp vụ |
| Kiểm thử ranh giới | Fake xác nhận cả thành công, lỗi và thứ tự cộng tác | Kiểm thử vẫn cần dịch vụ thật hoặc chỉ kiểm tra chi tiết nội bộ |
| Bảo toàn hành vi | Các thay đổi cấu trúc không âm thầm đổi hợp đồng hiện tại | Đổi thứ tự tác động, ngoại lệ hoặc dữ liệu trả về mà không có quyết định rõ ràng |

## 11. Kết luận thực hành

Khi logic nghiệp vụ tự tạo các phụ thuộc kỹ thuật, nó đồng thời nắm giữ chính sách nghiệp vụ và quyết định triển khai hạ tầng. Điều này làm tăng số lý do khiến thành phần phải thay đổi, khiến kiểm thử khó cô lập và khiến việc thay nhà cung cấp có thể lan vào quy tắc nghiệp vụ.

Phân tích phụ thuộc, ghi nhận hành vi hiện tại, xác định hợp đồng cộng tác, tiêm implementation từ bên ngoài và kiểm thử ở ranh giới tạo thành một lộ trình refactor có thể kiểm chứng. Kết quả mong đợi là **CheckoutService** điều phối quy trình thanh toán theo chính sách đã định, còn adapter và composition root chịu trách nhiệm về cách ứng dụng giao tiếp với các hệ thống kỹ thuật.
