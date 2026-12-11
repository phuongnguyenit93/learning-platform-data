# Giữ quy tắc nghiệp vụ tránh phụ thuộc chi tiết công nghệ

Một hệ thống có thể thay cơ sở dữ liệu, framework web, thư viện gửi thông báo hoặc nhà cung cấp thanh toán mà vẫn giữ nguyên cách tính giá, điều kiện xác nhận đơn và chính sách hoàn tiền. Điều đó chỉ khả thi khi quy tắc nghiệp vụ không bị buộc phải biết những chi tiết công nghệ đang thực hiện chúng.

Quy tắc nghiệp vụ mô tả điều tổ chức cần bảo đảm: đơn hàng nào được xác nhận, khoản giảm giá được áp dụng ra sao, ai được phép hoàn tiền, thời hạn giữ chỗ là bao lâu. Chi tiết công nghệ mô tả cách hệ thống thực hiện: dùng ORM nào, gọi API bằng thư viện nào, lưu dữ liệu trong PostgreSQL hay MongoDB, chạy trên framework nào hoặc gửi sự kiện qua message broker nào.

Khi mã nghiệp vụ import trực tiếp framework, khởi tạo SDK, tạo câu SQL hoặc xử lý exception riêng của nhà cung cấp, một thay đổi kỹ thuật có thể lan vào chính sách nghiệp vụ. Hệ thống trở nên khó kiểm thử và khó thay đổi từng phần.

Bài học này tập trung vào hướng phụ thuộc: giữ chính sách nghiệp vụ ở trung tâm, để các chi tiết công nghệ phụ thuộc vào những hợp đồng mà chính sách cần. Ta sẽ nhận diện phụ thuộc sai chiều, thiết kế port và adapter, lắp ráp bằng Dependency Injection, kiểm soát ranh giới module và kiểm thử để quy tắc nghiệp vụ có thể tồn tại độc lập với công nghệ.

## 1. Phân biệt quy tắc nghiệp vụ với chi tiết công nghệ

Quy tắc nghiệp vụ là điều kiện, quyết định và hành vi phản ánh mục tiêu hoặc chính sách của miền. Chúng thường có giá trị ngay cả khi thay giao diện người dùng, cơ sở dữ liệu hay nền tảng triển khai.

Ví dụ trong hệ thống bán hàng:

- Chỉ xác nhận đơn khi các điều kiện đặt hàng được đáp ứng.
- Không giữ số lượng hàng lớn hơn lượng có thể bán.
- Mã giảm giá hết hạn không được áp dụng.
- Chỉ hoàn tiền trong phạm vi số tiền đã thu và theo chính sách cho phép.
- Đơn hàng đã giao không thể bị hủy theo quy trình hủy trước giao hàng.

Chi tiết công nghệ là phương tiện hỗ trợ thực hiện các quy tắc:

- framework HTTP phân tích request và gọi handler;
- ORM ánh xạ dữ liệu sang bảng;
- driver kết nối cơ sở dữ liệu;
- SDK gọi nhà cung cấp thanh toán;
- message broker chuyển sự kiện;
- thư viện logging ghi thông tin vận hành;
- bộ lập lịch hoặc hệ thống cloud kích hoạt công việc định kỳ.

| Câu hỏi | Thường thuộc về |
|---|---|
| Khi nào đơn hàng được xác nhận? | Quy tắc nghiệp vụ |
| Mức giảm tối đa của một chương trình là bao nhiêu? | Quy tắc nghiệp vụ |
| Giao dịch thanh toán cần được ủy quyền trước khi thu tiền không? | Quy tắc nghiệp vụ |
| Dữ liệu được lưu bằng ORM nào? | Chi tiết công nghệ |
| HTTP request được ánh xạ vào handler bằng framework nào? | Chi tiết công nghệ |
| Kết nối tới nhà cung cấp dùng SDK nào? | Chi tiết công nghệ |
| Sự kiện được gửi qua Kafka hay một broker khác? | Chi tiết công nghệ |

Ranh giới không phải lúc nào cũng tuyệt đối. Ví dụ, quy tắc nghiệp vụ có thể yêu cầu thời gian hiện tại, mã định danh duy nhất hoặc khả năng lưu trữ. Nhưng chính sách nên phụ thuộc vào ý nghĩa và bảo đảm của những khả năng đó, không phụ thuộc vào lớp đồng hồ của framework, kiểu session của ORM hoặc API cụ thể của broker.

## 2. Hướng phụ thuộc quyết định khả năng thay đổi

Một module phụ thuộc vào module khác khi mã nguồn của nó cần biết tên, kiểu, interface hoặc cấu trúc của module kia.

Trong thiết kế dễ thay đổi, mã nguồn của chính sách nghiệp vụ nên phụ thuộc vào các hợp đồng ổn định mô tả nhu cầu của chính sách. Mã nguồn triển khai công nghệ sẽ thực hiện những hợp đồng đó.

### 2.1. Phụ thuộc sai chiều

Ví dụ, lớp nghiệp vụ trực tiếp sử dụng ORM:

~~~python
from sqlalchemy.orm import Session
from sqlalchemy import select

class PricingService:
    def __init__(self, session: Session):
        self._session = session

    def calculate_price(self, product_id, customer_id):
        product = self._session.execute(
            select(ProductRow).where(ProductRow.id == product_id)
        ).scalar_one()
        customer = self._session.execute(
            select(CustomerRow).where(CustomerRow.id == customer_id)
        ).scalar_one()

        if customer.membership == "gold":
            return product.price * 0.9
        return product.price
~~~

PricingService đang chứa quy tắc giảm giá, nhưng nó cũng biết SQLAlchemy, câu truy vấn, kiểu bản ghi và cấu trúc bảng. Nếu thay ORM hoặc cách lưu trữ, mã tính giá có thể phải sửa dù chính sách thành viên không đổi.

### 2.2. Hướng phụ thuộc phù hợp hơn

Hãy để chính sách nghiệp vụ định nghĩa khả năng mà nó cần:

~~~python
from typing import Protocol
from dataclasses import dataclass
from decimal import Decimal

@dataclass(frozen=True)
class Product:
    product_id: str
    price: Decimal

@dataclass(frozen=True)
class Customer:
    customer_id: str
    membership: str

class ProductCatalog(Protocol):
    def get_product(self, product_id: str) -> Product:
        ...

class CustomerDirectory(Protocol):
    def get_customer(self, customer_id: str) -> Customer:
        ...

class PricingService:
    def __init__(
        self,
        products: ProductCatalog,
        customers: CustomerDirectory,
    ):
        self._products = products
        self._customers = customers

    def calculate_price(self, product_id, customer_id):
        product = self._products.get_product(product_id)
        customer = self._customers.get_customer(customer_id)

        discount = (
            Decimal("0.10")
            if customer.membership == "gold"
            else Decimal("0")
        )
        return product.price * (Decimal("1") - discount)
~~~

PricingService vẫn cần dữ liệu sản phẩm và khách hàng. Đó là phụ thuộc thiết yếu của chính sách tính giá. Nhưng nó chỉ biết ProductCatalog và CustomerDirectory, tức các hợp đồng diễn đạt khả năng cần dùng. Nó không cần biết dữ liệu đến từ SQL, API bên ngoài hay một nguồn khác.

Một adapter có thể thực hiện ProductCatalog bằng ORM; adapter khác có thể đọc từ API catalog. Cả hai đều có thể được thay thế mà không sửa quy tắc giảm giá, miễn là thực hiện đúng hợp đồng.

### 2.3. Sơ đồ hướng phụ thuộc

~~~mermaid
flowchart TB
    subgraph Core["Phần lõi nghiệp vụ"]
        P["PricingService"]
        I["ProductCatalog / CustomerDirectory"]
        P --> I
    end
    A["SQL adapter"] --> I
    B["HTTP catalog adapter"] --> I
    C["Fake adapter cho kiểm thử"] --> I
    A --> DB[("Database")]
    B --> API["External Catalog API"]
~~~

Các adapter phụ thuộc vào hợp đồng mà phần lõi công bố. Phần lõi không import adapter hoặc công nghệ lưu trữ. Cách tổ chức này thường được gọi là Dependency Inversion: hướng phụ thuộc mã nguồn được đảo để các chi tiết thực hiện dựa vào chính sách và hợp đồng cần thiết.

## 3. Dependency Inversion Principle

Dependency Inversion Principle (DIP) là một trong các nguyên tắc SOLID. Có thể diễn đạt ngắn gọn:

1. Module cấp cao chứa chính sách quan trọng không nên phụ thuộc trực tiếp vào module cấp thấp chứa chi tiết triển khai. Cả hai nên phụ thuộc vào abstraction phù hợp.
2. Abstraction không nên phụ thuộc vào chi tiết; chi tiết nên phụ thuộc vào abstraction.

### 3.1. Module cấp cao và cấp thấp

Trong một ứng dụng đặt hàng:

- Checkout điều phối chính sách đặt hàng và xác nhận đơn.
- Inventory adapter kết nối hệ thống kho.
- Payment adapter kết nối nhà cung cấp thanh toán.
- Database adapter lưu dữ liệu.

Checkout là cấp cao vì nó điều phối một quy trình nghiệp vụ. Adapter và driver là cấp thấp vì chúng cung cấp cơ chế kỹ thuật cụ thể.

Nếu Checkout gọi trực tiếp một lớp SDK, nó phụ thuộc vào chi tiết cấp thấp. Nếu Checkout định nghĩa hợp đồng cần thiết như ReserveStock và PaymentAuthorization, adapter thực hiện hợp đồng đó.

### 3.2. Abstraction phải phản ánh nhu cầu của chính sách

Không nên tạo một interface chỉ để sao chép nguyên vẹn API của SDK:

~~~python
class StripeClientPort(Protocol):
    def payment_intents_create(self, **kwargs):
        ...

    def payment_intents_capture(self, payment_intent_id, **kwargs):
        ...

    def payment_intents_cancel(self, payment_intent_id, **kwargs):
        ...
~~~

Tên và tham số vẫn phản ánh nhà cung cấp. Caller vẫn phải biết cách SDK tổ chức thao tác.

Một hợp đồng theo nhu cầu nghiệp vụ rõ hơn:

~~~python
class PaymentPort(Protocol):
    def authorize(self, payment_request):
        ...

    def capture(self, authorization_id, amount):
        ...

    def void(self, authorization_id):
        ...
~~~

Hợp đồng này vẫn cần mô tả ý nghĩa của authorize, capture và void, các trạng thái có thể trả về và điều kiện lỗi. Nhưng nó không buộc bên sử dụng biết tên resource hay kiểu dữ liệu riêng của SDK.

### 3.3. Không phải mọi abstraction đều có ích

DIP không có nghĩa mọi lớp đều phải có interface riêng. Một abstraction có ích khi:

- có ranh giới thay đổi độc lập;
- có nhiều cách triển khai hoặc khả năng thay đổi công nghệ đáng kể;
- chính sách cần được kiểm thử mà không dựng hạ tầng;
- bên sử dụng cần một hợp đồng nhỏ và ổn định;
- việc tách hợp đồng giúp kiểm soát hướng phụ thuộc.

Nếu một hàm thuần, nhỏ và ổn định chỉ được dùng trong cùng module, thêm interface và factory có thể làm mã khó đọc hơn mà không giảm tác động thay đổi.

Hãy thiết kế abstraction dựa trên điều bên sử dụng cần, không dựa trên mong muốn tạo thêm lớp hoặc tuân theo một mẫu kiến trúc máy móc.

## 4. Giữ phần lõi nghiệp vụ độc lập với framework

Framework có thể giúp định tuyến request, quản lý transaction, tiêm phụ thuộc, xác thực và nhiều việc khác. Nhưng framework nên phục vụ ứng dụng; quy tắc nghiệp vụ không nên phải thay đổi chỉ vì framework thay phiên bản hoặc được thay thế.

### 4.1. Không để framework quyết định cấu trúc miền

Một ví dụ dễ tạo liên kết:

~~~python
from django.db import models

class Order(models.Model):
    status = models.CharField(max_length=30)
    total = models.DecimalField(max_digits=12, decimal_places=2)

    def confirm(self):
        if self.status != "paid":
            raise ValueError("Order is not paid")
        self.status = "confirmed"
~~~

Ví dụ này không nhất thiết sai với một ứng dụng Django nhỏ. Nhưng nếu mô hình nghiệp vụ được dùng như hợp đồng giữa nhiều module hoặc cần kiểm thử độc lập, việc kế thừa Model khiến lớp miền phụ thuộc framework. Các quy tắc cũng có thể bị trộn với cơ chế lưu trữ.

Có thể tách mô hình miền:

~~~python
from dataclasses import dataclass
from enum import Enum
from decimal import Decimal

class OrderStatus(Enum):
    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    CONFIRMED = "confirmed"

@dataclass
class Order:
    order_id: str
    total: Decimal
    status: OrderStatus

    def confirm(self):
        if self.status is not OrderStatus.PAID:
            raise OrderCannotBeConfirmed()
        self.status = OrderStatus.CONFIRMED
~~~

ORM model có thể ánh xạ dữ liệu sang Order và ngược lại ở adapter. Framework vẫn điều khiển HTTP hoặc lưu trữ, còn quy tắc xác nhận đơn nằm trong mô hình không phụ thuộc framework.

Không cần tách mọi model framework khỏi domain trong mọi ứng dụng. Hãy cân nhắc ranh giới khi quy tắc có giá trị độc lập, cần tái sử dụng, cần kiểm thử nhanh hoặc đang bị kéo theo nhiều chi tiết framework.

### 4.2. Controller và handler chỉ nên điều phối

Controller có thể nhận HTTP request, xác thực định dạng, tạo command và gọi ca sử dụng:

~~~python
def confirm_order_endpoint(request, confirm_order):
    command = ConfirmOrderCommand(
        order_id=request.json["order_id"]
    )
    result = confirm_order.execute(command)
    return to_http_response(result)
~~~

Controller chịu trách nhiệm chuyển đổi giao thức HTTP sang ngôn ngữ ứng dụng. Nó không nên chứa toàn bộ chính sách như kiểm tra thanh toán, tính phí hoặc xác định trạng thái hợp lệ.

Nếu framework thay đổi, controller hoặc adapter HTTP có thể thay. Ca sử dụng và quy tắc miền vẫn giữ nguyên khi hợp đồng ứng dụng không đổi.

### 4.3. Đặt cấu hình và khởi tạo ở rìa

Đọc biến môi trường, lấy secret, tạo connection pool và khởi tạo SDK là công việc của phần lắp ráp ứng dụng. Đừng để một quy tắc nghiệp vụ tự đọc biến môi trường hoặc tạo kết nối.

Ví dụ, PricingService không nên tự đọc URL của catalog:

~~~python
class PricingService:
    def calculate(self, product_id):
        client = HttpClient(os.environ["CATALOG_URL"])
        product = client.get(f"/products/{product_id}")
        ...
~~~

Thay vào đó, nơi khởi động ứng dụng tạo adapter và cung cấp cho PricingService. Cấu hình và bí mật được xử lý ở rìa; chính sách chỉ nhận khả năng đã được lắp ráp.

## 5. Ports and Adapters: nối công nghệ với hợp đồng nghiệp vụ

Ports and Adapters, còn gọi là Hexagonal Architecture, là một cách tổ chức hệ thống quanh phần lõi nghiệp vụ và các ranh giới cộng tác.

- **Port** là hợp đồng mô tả một khả năng mà phần lõi cần hoặc cung cấp.
- **Adapter** là thành phần chuyển đổi giữa hợp đồng đó và một công nghệ, giao thức hoặc hệ thống cụ thể.

### 5.1. Port đầu vào và port đầu ra

Port đầu vào cho phép bên ngoài yêu cầu ứng dụng thực hiện một ca sử dụng:

- REST controller gọi CreateOrder;
- giao diện dòng lệnh gọi ImportProducts;
- bộ lập lịch gọi ExpireReservations.

Port đầu ra mô tả khả năng mà ứng dụng cần từ bên ngoài:

- lưu đơn hàng;
- giữ chỗ tồn kho;
- ủy quyền thanh toán;
- phát sự kiện;
- lấy thời gian hiện tại.

Một ứng dụng có thể có nhiều adapter cho cùng một port. Ví dụ, một port lấy giá sản phẩm có thể có adapter đọc database trong production và fake trong unit test.

### 5.2. Ví dụ một ca sử dụng

Giả sử ca sử dụng xác nhận đơn cần tải đơn hàng, kiểm tra điều kiện và lưu trạng thái mới:

~~~python
from typing import Protocol

class OrderRepository(Protocol):
    def get(self, order_id: str):
        ...

    def save(self, order):
        ...

class ConfirmOrder:
    def __init__(self, orders: OrderRepository):
        self._orders = orders

    def execute(self, order_id: str):
        order = self._orders.get(order_id)
        if order is None:
            raise OrderNotFound()

        order.confirm()
        self._orders.save(order)
        return order
~~~

ConfirmOrder biết hợp đồng OrderRepository và mô hình Order. Nó không biết database, ORM, transaction API hoặc đường dẫn tệp.

Adapter PostgreSQL có thể thực hiện OrderRepository:

~~~python
class PostgresOrderRepository:
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def get(self, order_id):
        with self._session_factory() as session:
            row = session.get(OrderRow, order_id)
            if row is None:
                return None
            return map_row_to_order(row)

    def save(self, order):
        with self._session_factory() as session:
            row = session.get(OrderRow, order.order_id)
            map_order_to_row(order, row)
            session.commit()
~~~

Adapter chịu trách nhiệm ánh xạ giữa ORM row và mô hình miền. Ví dụ rút gọn này chưa thể hiện đầy đủ transaction boundary, xử lý optimistic concurrency hoặc trường hợp lỗi khi lưu; những bảo đảm đó phải được thiết kế trong adapter và hợp đồng lưu trữ.

### 5.3. Adapter không được quyết định thay chính sách

Adapter có thể chuyển đổi dữ liệu và lỗi, nhưng không nên âm thầm thay đổi quy tắc nghiệp vụ.

Ví dụ, nếu adapter thanh toán nhận lỗi timeout, nó có thể chuyển lỗi SDK thành PaymentProviderUnavailable. Nó không nên tự quyết định rằng đơn hàng được xem là đã thanh toán.

Nếu nhà cung cấp có trạng thái đặc thù, adapter ánh xạ trạng thái đó sang mô hình công khai. Nếu trạng thái không thể ánh xạ an toàn, adapter phải trả lỗi hoặc trạng thái chưa xác định phù hợp để chính sách xử lý, không tự giả định thành công.

## 6. Dependency Injection và composition root

Dependency Injection (DI) là cách cung cấp đối tượng cộng tác từ bên ngoài cho một thành phần. Nó giúp thực hiện hướng phụ thuộc đã được thiết kế.

DI thường được thực hiện bằng:

- constructor injection;
- tham số hàm;
- factory;
- container quản lý vòng đời phụ thuộc.

Ví dụ composition root:

~~~python
def build_application(config):
    session_factory = build_database(config.database_url)
    order_repository = PostgresOrderRepository(session_factory)
    payment_provider = build_payment_provider(config.payment_key)
    payment = PaymentAdapter(payment_provider)

    confirm_order = ConfirmOrder(order_repository)
    checkout = Checkout(
        orders=order_repository,
        payments=payment,
    )

    return Application(
        confirm_order=confirm_order,
        checkout=checkout,
    )
~~~

Composition root là nơi biết các lớp cụ thể để lắp ráp ứng dụng. Nó có thể phụ thuộc vào cả phần lõi và adapter. Các module nghiệp vụ không cần tự tìm implementation qua service locator hoặc đọc cấu hình toàn cục.

### 6.1. Vì sao constructor injection hữu ích?

Constructor injection làm phụ thuộc bắt buộc xuất hiện ngay tại điểm tạo đối tượng. Người đọc có thể nhìn chữ ký để biết một ca sử dụng cần những khả năng nào.

~~~python
class RefundOrder:
    def __init__(self, orders, payments, clock):
        self._orders = orders
        self._payments = payments
        self._clock = clock
~~~

Ví dụ này cho biết RefundOrder cần truy cập đơn hàng, khả năng hoàn tiền và thời gian. Các phụ thuộc có thể được thay bằng fake khi kiểm thử.

### 6.2. DI không tự động tạo liên kết lỏng

Nếu constructor nhận một lớp cụ thể có hàng trăm phương thức và kiểu dữ liệu riêng của nhà cung cấp, việc tiêm nó không làm hợp đồng trở nên tốt hơn. DI chỉ quyết định cách cung cấp phụ thuộc; abstraction và hướng phụ thuộc cần được thiết kế trước.

Tương tự, service locator toàn cục có thể che giấu phụ thuộc:

~~~python
class ConfirmOrder:
    def execute(self, order_id):
        orders = GlobalContainer.resolve("orders")
        ...
~~~

Chữ ký không thể hiện ca sử dụng cần gì. Việc tìm phụ thuộc diễn ra ở bên trong, làm kiểm thử và đọc mã khó hơn. Constructor injection hoặc tham số tường minh thường dễ hiểu hơn.

## 7. Giữ quy tắc nghiệp vụ độc lập với cơ sở dữ liệu

Cơ sở dữ liệu là một chi tiết lưu trữ. Chính sách nghiệp vụ có thể cần lưu và truy xuất dữ liệu, nhưng không nên bị gắn với schema, SQL hoặc ORM cụ thể.

### 7.1. Không để domain tự truy vấn

Thiết kế có liên kết:

~~~python
class Order:
    def confirm(self, session):
        payment = session.execute(
            "SELECT status FROM payments WHERE order_id = :id",
            {"id": self.order_id},
        ).one()
        if payment.status != "captured":
            raise PaymentNotCaptured()
        self.status = "confirmed"
~~~

Mô hình Order biết SQL và bảng payments. Quy tắc xác nhận bị buộc vào cấu trúc lưu trữ.

Một cách tách trách nhiệm:

~~~python
class Order:
    def confirm(self, payment_status):
        if payment_status != PaymentStatus.CAPTURED:
            raise PaymentNotCaptured()
        self.status = OrderStatus.CONFIRMED
~~~

Ca sử dụng lấy dữ liệu qua port, sau đó truyền thông tin cần thiết vào hành vi miền. Domain chỉ quyết định dựa trên ý nghĩa payment_status.

### 7.2. Repository là hợp đồng, không phải nơi chứa mọi quy tắc

Repository có thể cung cấp thao tác lưu và tải aggregate. Nhưng không nên chuyển toàn bộ quy tắc nghiệp vụ vào repository chỉ vì nó có thể truy cập database.

Ví dụ, repository có thể tìm đơn hàng và lưu thay đổi; Order hoặc ca sử dụng quyết định điều kiện xác nhận. Repository chịu trách nhiệm lưu trữ và truy vấn theo hợp đồng.

### 7.3. Transaction boundary cần được thiết kế rõ

Một quy tắc có thể yêu cầu nhiều thay đổi phải được lưu cùng nhau. Transaction là khả năng hạ tầng, nhưng yêu cầu nhất quán thuộc về nghiệp vụ.

Có thể công bố một abstraction transaction hoặc unit of work nếu ứng dụng thực sự cần điều phối nhiều thao tác lưu trong cùng một đơn vị nhất quán. Adapter thực hiện bằng transaction API của database.

Không nên để domain import transaction class của ORM. Cũng không nên tạo một abstraction quá chung nếu chỉ có một thao tác lưu đơn giản. Hãy giữ hợp đồng đủ nhỏ và rõ để phản ánh yêu cầu nhất quán.

## 8. Giữ quy tắc nghiệp vụ độc lập với dịch vụ bên ngoài

Thanh toán, vận chuyển, gửi email, xác thực và tìm kiếm thường được cung cấp bởi dịch vụ hoặc SDK bên ngoài. Các nhà cung cấp có thể thay đổi API, trạng thái, cách xác thực và chính sách lỗi.

### 8.1. Định nghĩa hợp đồng theo ngôn ngữ nghiệp vụ

Ví dụ, chính sách hoàn tiền cần khả năng hoàn một khoản tiền:

~~~python
class RefundPort(Protocol):
    def refund(self, payment_reference, amount):
        ...
~~~

RefundOrder không cần biết SDK của nhà cung cấp. Adapter chuyển yêu cầu sang API cụ thể và ánh xạ phản hồi về kết quả mà chính sách hiểu.

Hợp đồng cần định nghĩa:

- đơn vị và loại tiền của amount;
- refund có thể thực hiện nhiều lần hay không;
- kết quả thành công, đang chờ hoặc bị từ chối;
- cách nhận diện một yêu cầu lặp;
- timeout có thể để lại trạng thái chưa xác định ra sao;
- lỗi nào có thể thử lại.

### 8.2. Chuyển đổi lỗi tại adapter

Không để exception của SDK thoát đến mã nghiệp vụ:

~~~python
class PaymentUnavailable(Exception):
    pass

class ProviderPaymentAdapter:
    def __init__(self, sdk):
        self._sdk = sdk

    def refund(self, payment_reference, amount):
        try:
            response = self._sdk.refunds.create(
                payment_intent=payment_reference,
                amount=to_minor_units(amount),
            )
        except ProviderTimeout as exc:
            raise PaymentUnavailable() from exc

        return map_refund_response(response)
~~~

Adapter biết kiểu lỗi và đơn vị mà SDK yêu cầu. Chính sách nghiệp vụ biết PaymentUnavailable và kết quả refund theo hợp đồng ứng dụng.

Không nên làm mất các khác biệt quan trọng. Nếu caller cần phân biệt bị từ chối với đang chờ, adapter phải ánh xạ chính xác hai trường hợp đó.

### 8.3. Anti-corruption layer

Khi hệ thống bên ngoài dùng mô hình hoặc ngôn ngữ khác, adapter có thể đóng vai trò lớp chống ăn mòn (anti-corruption layer). Lớp này chuyển đổi khái niệm, kiểu, đơn vị và lỗi của hệ thống bên ngoài sang mô hình nội bộ.

Ví dụ, nhà cung cấp vận chuyển dùng trạng thái "label_created", "manifested" và "in_transit". Mô hình Shipping của ứng dụng có thể dùng các trạng thái nghiệp vụ khác. Adapter chịu trách nhiệm ánh xạ và xử lý trạng thái chưa biết theo hợp đồng.

Không nên đưa trực tiếp enum của nhà cung cấp vào domain vì khi nhà cung cấp thêm hoặc đổi trạng thái, quy tắc nội bộ có thể bị ảnh hưởng ngoài dự kiến.

## 9. Đồng hồ, ngẫu nhiên và các nguồn phụ thuộc ẩn

Không chỉ database và SDK mới là chi tiết công nghệ. Những nguồn phụ thuộc tưởng như đơn giản cũng có thể làm quy tắc khó kiểm thử.

### 9.1. Thời gian hiện tại

Một chính sách hết hạn có thể gọi trực tiếp đồng hồ hệ thống:

~~~python
from datetime import datetime, timezone

class Reservation:
    def is_expired(self):
        return datetime.now(timezone.utc) >= self.expires_at
~~~

Unit test khó kiểm soát thời điểm chính xác và có thể trở nên không ổn định. Có thể đưa khả năng lấy thời gian vào qua một abstraction nhỏ:

~~~python
class Clock(Protocol):
    def now(self):
        ...

class ReservationPolicy:
    def __init__(self, clock: Clock):
        self._clock = clock

    def is_expired(self, reservation):
        return self._clock.now() >= reservation.expires_at
~~~

Trong production, adapter dùng đồng hồ hệ thống. Trong test, fake clock trả về một thời điểm cố định. Quy tắc vẫn chỉ quan tâm thời điểm hiện tại có ý nghĩa gì.

Không cần tạo Clock cho mọi đoạn mã dùng timestamp. Hãy tách khi thời gian là một yếu tố của chính sách, cần kiểm soát trong kiểm thử hoặc cần quy ước nhất quán.

### 9.2. Sinh định danh và số ngẫu nhiên

Nếu quy tắc cần mã duy nhất hoặc giá trị ngẫu nhiên, hãy xem xét khả năng thay thế nguồn sinh. Một port IDGenerator hoặc RandomSource có thể hữu ích khi kết quả ảnh hưởng đến kiểm thử hoặc chính sách. Adapter sử dụng thư viện hoặc bộ sinh của nền tảng.

Không nên để một quy tắc nghiệp vụ phụ thuộc trực tiếp vào một global random generator nếu cần kiểm thử lặp lại hoặc bảo đảm tính duy nhất theo một cơ chế cụ thể.

### 9.3. Logging và telemetry

Quy tắc nghiệp vụ có thể phát ra sự kiện hoặc kết quả để hệ thống ghi nhận. Tuy nhiên, không nên để domain phụ thuộc vào logger của framework hoặc tự định dạng log theo nền tảng.

Có thể ghi log ở application layer hoặc adapter. Nếu một hành động nghiệp vụ cần được công bố như sự kiện có ý nghĩa, hãy biểu diễn sự kiện đó trong hợp đồng và để adapter chuyển nó đến broker hoặc hệ thống telemetry.

## 10. Kiểm soát hướng phụ thuộc ở cấp module

Thiết kế đúng ở cấp lớp vẫn có thể bị phá vỡ nếu module nghiệp vụ import trực tiếp các package công nghệ.

Một cấu trúc minh họa:

~~~text
src/
    domain/
        order.py
        pricing.py
        policies.py
    application/
        confirm_order.py
        refund_order.py
        ports.py
    adapters/
        persistence/
            postgres_orders.py
        payments/
            provider_payment.py
        web/
            http_controller.py
    bootstrap/
        application.py
~~~

Trong cấu trúc này:

- domain chứa quy tắc và mô hình nghiệp vụ;
- application điều phối ca sử dụng và định nghĩa các port cần thiết;
- adapters kết nối công nghệ;
- bootstrap tạo và nối các implementation.

Tên thư mục chỉ là gợi ý tổ chức. Để ranh giới có hiệu lực, cần quy tắc import và cơ chế kiểm tra.

### 10.1. Quy tắc phụ thuộc một chiều

Một quy tắc thường hữu ích:

- domain không import application framework, ORM hoặc SDK;
- application phụ thuộc domain và các abstraction cần thiết;
- adapter phụ thuộc application/domain để thực hiện port;
- bootstrap được phép biết cả implementation và hợp đồng để lắp ráp.

Nếu domain import một lớp từ adapters, hướng phụ thuộc đã bị đảo ngược. Nếu adapter import domain để chuyển đổi mô hình, điều đó thường phù hợp.

### 10.2. Ngăn phụ thuộc vòng

Giả sử application import infrastructure để tạo repository, trong khi infrastructure lại import application để biết interface. Điều này có thể tạo vòng phụ thuộc hoặc khiến build khó kiểm soát.

Hãy đặt hợp đồng tại phía có nhu cầu sử dụng hoặc tại một module API ổn định. Adapter thực hiện hợp đồng đó. Việc lắp ráp hai phía diễn ra ở composition root.

Không nên giải quyết mọi vòng phụ thuộc bằng cách chuyển interface vào một module common không rõ chủ sở hữu. Hãy xác định ai cần hợp đồng và ai có trách nhiệm thực hiện nó.

### 10.3. Architecture test

Có thể kiểm tra hướng import tự động:

~~~python
def test_domain_does_not_depend_on_infrastructure():
    imports = collect_imports("src/domain")

    forbidden = (
        "sqlalchemy",
        "django",
        "stripe",
        "adapters",
        "infrastructure",
    )

    assert not any(
        name.startswith(prefix)
        for name in imports
        for prefix in forbidden
    )
~~~

Đây là mã giả minh họa. Dự án thực tế cần dùng parser hoặc công cụ architecture testing phù hợp. Danh sách cấm phải phản ánh kiến trúc đã thống nhất, tránh cấm các thư viện chuẩn hoặc abstraction hợp lệ.

## 11. Kiểm thử quy tắc nghiệp vụ mà không cần công nghệ thật

Một lợi ích rõ ràng của hướng phụ thuộc đúng là có thể kiểm thử chính sách mà không phải dựng database, HTTP server hoặc tài khoản nhà cung cấp.

### 11.1. Fake thay cho adapter thật

Ví dụ fake repository:

~~~python
class InMemoryOrderRepository:
    def __init__(self, orders=None):
        self._orders = {
            order.order_id: order
            for order in (orders or [])
        }

    def get(self, order_id):
        return self._orders.get(order_id)

    def save(self, order):
        self._orders[order.order_id] = order
~~~

Unit test có thể dùng fake:

~~~python
def test_confirm_paid_order():
    order = Order(
        order_id="ORD-1",
        total=Decimal("120.00"),
        status=OrderStatus.PAID,
    )
    repository = InMemoryOrderRepository([order])
    use_case = ConfirmOrder(repository)

    result = use_case.execute("ORD-1")

    assert result.status is OrderStatus.CONFIRMED
~~~

Test tập trung vào quy tắc xác nhận đơn. Nó không cần khởi tạo ORM hoặc database. Các chi tiết lưu trữ được kiểm thử riêng trong adapter test hoặc integration test.

### 11.2. Kiểm thử các trường hợp từ chối

~~~python
def test_unpaid_order_cannot_be_confirmed():
    order = Order(
        order_id="ORD-2",
        total=Decimal("50.00"),
        status=OrderStatus.PENDING_PAYMENT,
    )
    repository = InMemoryOrderRepository([order])
    use_case = ConfirmOrder(repository)

    with pytest.raises(OrderCannotBeConfirmed):
        use_case.execute("ORD-2")
~~~

Test này xác nhận quy tắc nghiệp vụ không phụ thuộc vào cách database biểu diễn trạng thái. Nếu ORM đổi tên cột hoặc framework đổi cách quản lý model, quy tắc vẫn được kiểm tra như cũ.

### 11.3. Kiểm thử adapter riêng

Adapter cần kiểm thử rằng:

- dữ liệu được ánh xạ đúng giữa kiểu miền và kiểu công nghệ;
- lỗi của SDK hoặc driver được chuyển thành lỗi hợp đồng;
- transaction và concurrency control đáp ứng bảo đảm;
- request gửi đến nhà cung cấp có đúng đơn vị và trường;
- response được chuyển thành trạng thái nghiệp vụ đúng.

Integration test cần xác nhận adapter hoạt động với công nghệ thực tế. Không nên bỏ kiểm thử tích hợp chỉ vì unit test của domain đã chạy tốt. Hai lớp kiểm thử trả lời các câu hỏi khác nhau.

## 12. Những dấu hiệu quy tắc nghiệp vụ đang phụ thuộc công nghệ

Khi review, hãy chú ý:

- Domain import package của framework, ORM, SDK hoặc web runtime.
- Một phương thức nghiệp vụ nhận HttpRequest, ORM Session, database connection hoặc SDK client.
- Quy tắc nghiệp vụ tự tạo client, đọc biến môi trường hoặc lấy secret.
- Entity miền kế thừa lớp framework chỉ để có thể lưu trữ hoặc serialize.
- Mã nghiệp vụ bắt exception riêng của database hoặc nhà cung cấp.
- Logic tính toán nằm trong controller, model ORM hoặc callback của framework.
- Kiểm thử một quy tắc đơn giản phải dựng toàn bộ hạ tầng.
- Thay ORM, SDK hoặc framework làm nhiều file nghiệp vụ phải sửa.
- Có import vòng giữa domain và infrastructure.
- Một interface chỉ phản chiếu API công nghệ thay vì nhu cầu của chính sách.

Không phải cứ nhìn thấy thư viện trong dự án là có vi phạm. Hãy kiểm tra thư viện được dùng ở đâu và nó có vượt qua ranh giới mà không cần thiết hay không. Adapter và bootstrap đương nhiên cần biết công nghệ mà chúng đang tích hợp.

## 13. Những sai lầm thường gặp

### 13.1. Tạo interface cho mọi lớp

Việc thêm abstraction không có lý do có thể tạo nhiều file và indirection. Hãy ưu tiên những phụ thuộc có khả năng thay đổi, ranh giới cần kiểm thử hoặc chính sách cần được bảo vệ.

### 13.2. Đặt interface theo tên nhà cung cấp

Interface như StripeRepository hoặc SqlAlchemyOrderStore vẫn làm lộ công nghệ. Đặt tên theo khả năng hoặc nhu cầu của bên sử dụng, chẳng hạn PaymentPort hoặc OrderRepository.

### 13.3. Đưa quy tắc nghiệp vụ vào adapter

Adapter có thể chuyển đổi mã trạng thái, kiểu dữ liệu và lỗi. Nó không nên quyết định một đơn hàng có đủ điều kiện hoàn tiền hay không nếu đó là chính sách của miền Order.

### 13.4. Dùng domain model như một bản sao của database row

Nếu domain model có tên trường, quan hệ và trạng thái chỉ để phù hợp với ORM, nó có thể bị ràng buộc vào schema lưu trữ. Hãy để mô hình phản ánh ngôn ngữ và bất biến của nghiệp vụ.

### 13.5. Dùng service locator để giấu phụ thuộc

Một container toàn cục làm phụ thuộc khó thấy và khó thay trong test. Cung cấp các phụ thuộc bắt buộc qua constructor hoặc tham số rõ ràng.

### 13.6. Giấu khác biệt của nhà cung cấp bằng adapter quá đơn giản

Hai nhà cung cấp có thể có bảo đảm khác nhau. Nếu một bên hỗ trợ giữ chỗ nguyên tử còn bên kia chỉ trả số lượng gần nhất, không thể ánh xạ cả hai thành cùng một kết quả thành công mà không làm mất ý nghĩa. Hợp đồng cần thể hiện khả năng thực sự; nếu không thể đáp ứng, adapter phải báo rõ hoặc quy trình nghiệp vụ cần được điều chỉnh.

### 13.7. Coi độc lập công nghệ là mục tiêu tuyệt đối

Một hệ thống không cần có khả năng thay mọi thư viện ngay lập tức. Chi phí abstraction, chuyển đổi và bảo trì cũng là chi phí thực. Hãy tách những chi tiết có khả năng thay đổi hoặc có tác động lớn, thay vì cố loại bỏ mọi phụ thuộc.

## 14. Quy trình thiết kế hướng phụ thuộc

Khi tạo một ca sử dụng hoặc sửa một module, hãy thực hiện:

1. **Xác định chính sách:** quy tắc nghiệp vụ nào phải được bảo vệ?
2. **Liệt kê khả năng cần thiết:** dữ liệu, lưu trữ, thời gian, thanh toán hoặc thông điệp nào ca sử dụng cần?
3. **Định nghĩa hợp đồng:** chọn thao tác và kiểu dữ liệu theo ngôn ngữ của nghiệp vụ.
4. **Giữ chính sách độc lập:** không import framework, ORM, SDK hoặc adapter vào domain.
5. **Viết adapter:** chuyển đổi giữa hợp đồng và công nghệ cụ thể; ánh xạ lỗi và đơn vị rõ ràng.
6. **Lắp ráp tại rìa:** tạo implementation và tiêm vào ca sử dụng qua composition root.
7. **Kiểm thử chính sách:** dùng fake để kiểm tra quy tắc và trường hợp lỗi.
8. **Kiểm thử adapter:** xác nhận tích hợp thật, chuyển đổi và bảo đảm kỹ thuật.
9. **Kiểm tra kiến trúc:** xác nhận hướng import và không có phụ thuộc vòng.
10. **Đánh giá mức trừu tượng:** bỏ lớp trung gian không tạo ra hợp đồng hoặc ranh giới hữu ích.

Trình tự này giúp phân biệt điều hệ thống cần làm với phương tiện đang dùng để làm điều đó. Nó cũng giúp nhóm có thể thay đổi từng adapter mà không phải viết lại chính sách nghiệp vụ.

## 15. Checklist review

Trước khi chấp nhận thay đổi liên quan đến quy tắc nghiệp vụ, hãy hỏi:

- [ ] Quy tắc nghiệp vụ có nằm trong domain hoặc application phù hợp không?
- [ ] Module nghiệp vụ có import framework, ORM, SDK hoặc adapter không?
- [ ] Các phụ thuộc được thể hiện qua hợp đồng mô tả nhu cầu thực tế không?
- [ ] Hợp đồng có dùng kiểu và ngữ nghĩa thuộc ứng dụng thay vì kiểu nhà cung cấp không?
- [ ] Adapter có chịu trách nhiệm chuyển đổi dữ liệu, đơn vị và lỗi không?
- [ ] Composition root có lắp ráp các implementation cụ thể không?
- [ ] Quy tắc có thể kiểm thử bằng fake mà không dựng công nghệ thật không?
- [ ] Adapter có integration test cho các bảo đảm kỹ thuật quan trọng không?
- [ ] Có kiểm soát hướng import và phụ thuộc vòng không?
- [ ] Có abstraction nào chỉ chuyển tiếp lời gọi mà không tạo ranh giới hữu ích không?
- [ ] Khác biệt năng lực giữa các nhà cung cấp có được thể hiện trung thực không?

## 16. Ghi nhớ

- Quy tắc nghiệp vụ mô tả điều hệ thống phải bảo đảm; framework, ORM, SDK và database là phương tiện triển khai.
- Mã nguồn của chính sách cấp cao nên phụ thuộc vào hợp đồng thể hiện nhu cầu của nó.
- Dependency Inversion đảo hướng phụ thuộc mã nguồn: adapter và chi tiết công nghệ phụ thuộc vào abstraction mà phần lõi cần.
- Ports and Adapters đặt chuyển đổi công nghệ ở ranh giới; domain không cần biết API riêng của nhà cung cấp.
- Dependency Injection cung cấp implementation từ bên ngoài; composition root là nơi phù hợp để lắp ráp chúng.
- Unit test với fake kiểm tra chính sách; adapter và integration test kiểm tra việc thực hiện hợp đồng với công nghệ thật.
- Không cần trừu tượng hóa mọi lớp. Hãy tạo ranh giới khi nó bảo vệ chính sách, giảm tác động thay đổi hoặc cải thiện khả năng kiểm thử.

Khi framework hoặc nhà cung cấp thay đổi mà quy tắc nghiệp vụ vẫn được thực hiện qua cùng hợp đồng, hướng phụ thuộc đang bảo vệ đúng phần ổn định của hệ thống.
