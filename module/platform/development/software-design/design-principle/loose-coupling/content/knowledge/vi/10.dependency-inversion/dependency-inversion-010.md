# Liên hệ dependency inversion với kiến trúc port và adapter

**Chương:** Đảo ngược phụ thuộc  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Dependency Inversion Principle (DIP) và kiến trúc port và adapter (*Ports and Adapters*, còn gọi là kiến trúc lục giác) cùng hướng tới một mục tiêu: giữ logic cốt lõi ít phụ thuộc vào chi tiết triển khai bên ngoài. DIP định hướng cách các module phụ thuộc vào abstraction; port và adapter cung cấp một cách tổ chức ranh giới để áp dụng nguyên tắc đó trong toàn ứng dụng.

Trong cách tổ chức này, ứng dụng hoặc miền nghiệp vụ xác định những khả năng mà nó cần thông qua các **port**. Thành phần ở biên như HTTP controller, database repository, message consumer hoặc cổng thanh toán cung cấp **adapter** để chuyển đổi giao tiếp bên ngoài sang hợp đồng của ứng dụng. Nhờ đó, ứng dụng có thể thay cách nhận yêu cầu hoặc cách kết nối hệ thống ngoài mà không phải thay đổi quy tắc nghiệp vụ.

Bài học này giải thích mối liên hệ giữa DIP và port/adapter, phân biệt port vào và port ra, minh họa hướng phụ thuộc ở mã nguồn và luồng điều khiển lúc chạy, đồng thời trình bày cách nối dependency và kiểm thử ranh giới. Trọng tâm là hiểu vì sao hợp đồng nên thuộc về phía cần hành vi, còn adapter chịu trách nhiệm chuyển đổi giữa hợp đồng đó với công nghệ cụ thể.

## 1. DIP đặt hướng phụ thuộc về phía abstraction

DIP thường được diễn đạt qua hai ý:

1. Module cấp cao không nên phụ thuộc trực tiếp vào module cấp thấp; cả hai nên phụ thuộc vào abstraction.
2. Abstraction không nên phụ thuộc vào chi tiết; chi tiết nên triển khai và phụ thuộc vào abstraction.

Ví dụ, một use case xác nhận đơn hàng cần lưu đơn hàng và thu tiền. Nếu use case trực tiếp tạo `PostgresOrderRepository` và `StripeClient`, logic nghiệp vụ phụ thuộc vào hai chi tiết cụ thể. Khi thay database hoặc nhà cung cấp thanh toán, use case có thể phải sửa.

DIP gợi ý rằng use case nên phụ thuộc vào các hợp đồng thể hiện nhu cầu của nó, chẳng hạn `OrderRepository` và `PaymentGateway`. Adapter cụ thể triển khai các hợp đồng này.

Điểm quan trọng là abstraction phải diễn đạt nhu cầu của phía sử dụng. Nếu interface chỉ sao chép toàn bộ API của SDK bên ngoài, nó có thể vẫn khiến ứng dụng phụ thuộc vào cách nhà cung cấp tổ chức khái niệm và thao tác. Hợp đồng tốt sử dụng ngôn ngữ và ngữ nghĩa của ứng dụng.

## 2. Port và adapter là gì?

Trong kiến trúc port và adapter, ứng dụng cốt lõi được xem như một vùng có thể hoạt động độc lập với cách giao tiếp bên ngoài. Port là điểm giao tiếp được công bố; adapter kết nối một công nghệ hoặc giao thức cụ thể với port đó.

### 2.1. Port: hợp đồng ở ranh giới ứng dụng

Port mô tả một khả năng mà ứng dụng cung cấp hoặc một dịch vụ mà ứng dụng cần. Nó thường được biểu diễn bằng interface, protocol, kiểu dữ liệu hoặc một schema thông điệp.

Port cần được định nghĩa theo mục đích sử dụng:

- thao tác nào được hỗ trợ;
- dữ liệu đầu vào và kết quả có ý nghĩa gì;
- lỗi nào có thể xảy ra;
- các điều kiện về thời gian, transaction hoặc tính lặp an toàn nếu caller cần biết.

Port không nên yêu cầu caller biết framework, tên bảng hoặc kiểu response riêng của nhà cung cấp. Những chi tiết đó thuộc adapter.

### 2.2. Adapter: chuyển đổi giữa công nghệ và hợp đồng

Adapter là thành phần ở biên, triển khai port hoặc gọi port để chuyển đổi giao tiếp. Ví dụ:

- HTTP controller chuyển request/response thành lời gọi use case;
- CLI adapter chuyển tham số dòng lệnh thành lệnh ứng dụng;
- repository adapter chuyển thao tác lưu/đọc thành SQL hoặc ORM;
- payment adapter chuyển yêu cầu nội bộ thành API của nhà cung cấp thanh toán;
- message adapter chuyển message broker thành lệnh ứng dụng và chuyển kết quả thành acknowledgement.

Adapter có thể kiểm tra định dạng, ánh xạ dữ liệu, xác thực giao thức, chuyển đổi lỗi và quản lý chi tiết kỹ thuật. Nó không nên tự quyết định các quy tắc nghiệp vụ mà ứng dụng cốt lõi sở hữu.

## 3. Port vào và port ra

Port thường được chia theo hướng tương tác với ứng dụng.

### 3.1. Inbound port: cách bên ngoài yêu cầu ứng dụng làm việc

Inbound port (port vào) mô tả một khả năng mà ứng dụng cung cấp cho bên ngoài. Ví dụ: tạo đơn hàng, xác nhận đăng ký, tính báo giá hoặc hủy đặt chỗ.

Một inbound port thường là use case hoặc application service. HTTP controller, giao diện dòng lệnh, scheduler hoặc message consumer có thể là inbound adapter gọi cùng port.

Điều này cho phép cùng một quy tắc nghiệp vụ được sử dụng từ nhiều cách giao tiếp. Nếu ứng dụng hỗ trợ cả REST API và tác vụ nền, cả hai adapter có thể gọi cùng `PlaceOrder` thay vì sao chép quy tắc tạo đơn hàng.

### 3.2. Outbound port: điều ứng dụng cần từ bên ngoài

Outbound port (port ra) mô tả một khả năng mà ứng dụng cần từ hệ thống ngoài. Ví dụ: lưu đơn hàng, thu tiền, gửi email, lấy thời gian hiện tại hoặc phát sự kiện.

Ứng dụng định nghĩa hợp đồng theo nhu cầu nghiệp vụ; adapter ở ngoài triển khai hợp đồng bằng database, SDK, message broker hoặc dịch vụ khác.

Ví dụ, use case có thể cần `PaymentGateway.charge(order_id, amount)`. Nó không cần biết nhà cung cấp dùng REST, ký request thế nào hoặc trả về JSON ra sao. Payment adapter chịu trách nhiệm chuyển đổi.

### 3.3. Bảng phân biệt

| Thành phần | Hướng tương tác | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|---|
| Inbound port | Bên ngoài gọi vào ứng dụng | Ứng dụng cung cấp khả năng nào? | `PlaceOrder`, `CancelSubscription` |
| Inbound adapter | Chuyển giao tiếp ngoài thành lời gọi ứng dụng | Request HTTP/message/CLI được ánh xạ thế nào? | REST controller, message consumer |
| Outbound port | Ứng dụng gọi ra ngoài qua hợp đồng | Ứng dụng cần khả năng nào? | `OrderRepository`, `PaymentGateway` |
| Outbound adapter | Triển khai port bằng công nghệ cụ thể | Hợp đồng được thực hiện bằng SQL/HTTP/SDK ra sao? | `SqlOrderRepository`, `StripePaymentAdapter` |

Tên gọi “vào” và “ra” được xác định theo ranh giới ứng dụng, không phải theo chiều dữ liệu của một request HTTP. Một HTTP response đi ra ngoài vẫn có thể là kết quả của inbound adapter.

## 4. Hướng phụ thuộc trong mã nguồn và luồng điều khiển lúc chạy

Một điểm dễ gây nhầm lẫn là hướng phụ thuộc mã nguồn khác với hướng điều khiển lúc chạy.

Ví dụ, use case gọi `PaymentGateway.charge()`. Lúc chạy, lời gọi đi từ ứng dụng ra payment adapter rồi tới nhà cung cấp. Tuy nhiên, trong mã nguồn, payment adapter phụ thuộc vào port `PaymentGateway` do ứng dụng định nghĩa. Dependency source code hướng về hợp đồng bên trong, trong khi control flow hướng ra ngoài.

```mermaid
flowchart TB
    subgraph Outside["Các adapter ở biên"]
        HTTP["HTTP controller"]
        DB["SQL repository"]
        PAY["Payment adapter"]
    end
    subgraph Core["Ứng dụng cốt lõi"]
        IN["Inbound port / use case"]
        DOMAIN["Quy tắc nghiệp vụ"]
        OUT["Outbound ports"]
    end
    HTTP -->|"gọi"| IN
    IN --> DOMAIN
    DOMAIN --> OUT
    DB -.->|"triển khai"| OUT
    PAY -.->|"triển khai"| OUT
```

Trong sơ đồ, mũi tên liền mô tả luồng gọi ở mức khái quát; mũi tên nét đứt mô tả quan hệ triển khai hợp đồng. Chi tiết thực tế có thể khác theo cách tổ chức package, nhưng nguyên tắc là phần cốt lõi không cần import adapter cụ thể.

Một cách nhớ hữu ích:

- **DIP** nói abstraction thuộc về phía nào và hướng phụ thuộc nên đi đâu.
- **Port/adapter** tổ chức các hợp đồng và bộ chuyển đổi quanh ranh giới ứng dụng.
- **Dependency Injection** là kỹ thuật cung cấp implementation cho nơi cần sử dụng.

Ba khái niệm liên quan nhưng không đồng nghĩa. Có thể dùng DI mà không áp dụng DIP tốt, ví dụ inject một SDK cụ thể vào use case. Có thể định nghĩa interface nhưng vẫn vi phạm DIP nếu interface nằm trong package chi tiết và module cấp cao phải phụ thuộc vào package đó.

## 5. Ví dụ: use case đặt hàng với payment port

Giả sử khách hàng tạo đơn hàng. Ứng dụng cần kiểm tra dữ liệu đơn hàng, tính tổng tiền, lưu đơn và yêu cầu thanh toán. Ta sẽ để ứng dụng sở hữu các port, còn adapter cụ thể ở biên.

### 5.1. Kiểu dữ liệu và outbound ports

```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class OrderRequest:
    customer_id: str
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class Order:
    order_id: str
    customer_id: str
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class PaymentResult:
    transaction_id: str
    approved: bool


class OrderRepository(Protocol):
    def save(self, order: Order) -> None:
        ...


class PaymentGateway(Protocol):
    def charge(
        self,
        order_id: str,
        amount: Decimal,
        currency: str,
    ) -> PaymentResult:
        ...
```

Hai port này thuộc ngôn ngữ của ứng dụng. `OrderRepository` nói về việc lưu đơn hàng; `PaymentGateway` nói về việc thu tiền. Chúng không công khai SQL, HTTP method, endpoint hoặc kiểu dữ liệu của SDK.

### 5.2. Use case phụ thuộc vào port

```python
class PlaceOrder:
    def __init__(
        self,
        orders: OrderRepository,
        payments: PaymentGateway,
    ):
        self._orders = orders
        self._payments = payments

    def execute(self, request: OrderRequest) -> Order:
        if request.amount <= 0:
            raise ValueError("amount must be positive")
        if len(request.currency) != 3:
            raise ValueError("currency must be a three-letter code")

        order = Order(
            order_id=create_order_id(),
            customer_id=request.customer_id,
            amount=request.amount,
            currency=request.currency.upper(),
        )

        self._orders.save(order)
        payment = self._payments.charge(
            order_id=order.order_id,
            amount=order.amount,
            currency=order.currency,
        )

        if not payment.approved:
            raise PaymentDeclined(order.order_id)

        return order
```

Use case biết nó cần lưu đơn và yêu cầu thanh toán. Nó không tạo repository hoặc payment client cụ thể. Hàm `create_order_id()` và các exception trong ví dụ là thành phần ứng dụng được định nghĩa ở nơi phù hợp.

Trong hệ thống thực tế, thứ tự lưu đơn và thu tiền cần được thiết kế cùng quy tắc phục hồi. Nếu thanh toán thất bại sau khi đơn đã lưu, ứng dụng cần trạng thái `payment_pending` hoặc `payment_failed`, transaction/outbox hoặc một quy trình bù trừ. Port không tự giải quyết tính nguyên tử giữa database và nhà cung cấp thanh toán; hợp đồng cần mô tả trạng thái và cách xử lý lỗi.

### 5.3. Outbound adapters

Repository adapter chuyển port thành thao tác database:

```python
class SqlOrderRepository:
    def __init__(self, session):
        self._session = session

    def save(self, order: Order) -> None:
        record = OrderRecord(
            id=order.order_id,
            customer_id=order.customer_id,
            amount=order.amount,
            currency=order.currency,
        )
        self._session.add(record)
        self._session.commit()
```

Payment adapter chuyển hợp đồng nội bộ sang SDK của nhà cung cấp:

```python
class ProviderPaymentAdapter:
    def __init__(self, provider_client):
        self._client = provider_client

    def charge(self, order_id, amount, currency) -> PaymentResult:
        response = self._client.create_charge(
            reference=order_id,
            amount_minor_units=to_minor_units(amount, currency),
            currency_code=currency,
        )
        return PaymentResult(
            transaction_id=response["id"],
            approved=response["status"] == "approved",
        )
```

Adapter ánh xạ đơn vị tiền, tên trường và response riêng của nhà cung cấp sang kiểu nội bộ. Nếu nhà cung cấp đổi `create_charge()` thành API khác, thay đổi chủ yếu nằm trong adapter.

Các đoạn mã trên minh họa cấu trúc và cần được hoàn thiện theo ORM, SDK và chính sách giao dịch thực tế. Đặc biệt, `commit()` trực tiếp trong repository có thể không phù hợp nếu ứng dụng cần một transaction bao trùm nhiều thao tác; khi đó cần thêm port hoặc unit-of-work abstraction có ngữ nghĩa rõ.

## 6. Inbound adapter cũng phụ thuộc vào port của ứng dụng

HTTP controller nhận request bên ngoài và gọi inbound port. Nó không nên tự chứa quy tắc nghiệp vụ của use case.

```python
class PlaceOrderPort(Protocol):
    def execute(self, request: OrderRequest) -> Order:
        ...


class PlaceOrderController:
    def __init__(self, place_order: PlaceOrderPort):
        self._place_order = place_order

    def post(self, body: dict) -> dict:
        request = OrderRequest(
            customer_id=body["customer_id"],
            amount=Decimal(body["amount"]),
            currency=body["currency"],
        )
        order = self._place_order.execute(request)
        return {"order_id": order.order_id, "status": "created"}
```

Controller chuyển JSON thành kiểu ứng dụng và chuyển kết quả thành response. Nó có thể xử lý xác thực request, HTTP status code và định dạng lỗi, nhưng không nên quyết định chính sách giá hoặc quy tắc xác nhận đơn hàng.

Một CLI adapter hoặc message consumer có thể gọi cùng `PlaceOrderPort`. Điều này giúp một use case có nhiều cách vào mà không sao chép logic.

## 7. Composition root nối các port với adapter

Port mô tả hợp đồng; adapter cung cấp implementation. Cần một nơi chọn implementation và nối chúng. Nơi đó thường được gọi là **composition root**.

```python
def build_application(config):
    session = create_database_session(config.database_url)
    provider_client = create_payment_client(
        api_key=config.payment_api_key,
        timeout=config.payment_timeout,
    )

    order_repository = SqlOrderRepository(session)
    payment_gateway = ProviderPaymentAdapter(provider_client)

    place_order = PlaceOrder(
        orders=order_repository,
        payments=payment_gateway,
    )
    controller = PlaceOrderController(place_order)
    return Application(controller=controller)
```

Composition root biết cả port lẫn adapter cụ thể. Đây là nơi phù hợp để đọc cấu hình, tạo connection pool, khởi tạo SDK và truyền dependency. Use case không cần biết cấu hình database hoặc API key.

Trong kiểm thử, composition root có thể nối fake repository và fake payment gateway. Trong production, nó nối adapter thật. Không nên để mỗi use case tự tìm implementation qua một global service locator, vì như vậy điểm nối dependency bị phân tán và khó kiểm soát.

## 8. Kiểm thử các port và adapter

Kiến trúc port/adapter tạo ra các ranh giới rõ để kiểm thử ở nhiều mức.

### 8.1. Unit test use case bằng fake adapter

```python
class InMemoryOrderRepository:
    def __init__(self):
        self.orders = []

    def save(self, order):
        self.orders.append(order)


class ApprovedPaymentGateway:
    def charge(self, order_id, amount, currency):
        return PaymentResult(transaction_id="txn-test", approved=True)


def test_place_order_uses_ports():
    orders = InMemoryOrderRepository()
    payments = ApprovedPaymentGateway()
    use_case = PlaceOrder(orders, payments)

    result = use_case.execute(
        OrderRequest(
            customer_id="customer-1",
            amount=Decimal("120.00"),
            currency="vnd",
        )
    )

    assert result.currency == "VND"
    assert orders.orders == [result]
```

Test xác nhận use case làm việc qua port. Nó không cần database, network hoặc tài khoản nhà cung cấp thật.

### 8.2. Contract test cho từng implementation

Nếu có nhiều repository hoặc payment adapter, có thể chạy cùng contract test trên từng implementation. Ví dụ, mọi `OrderRepository` phải lưu được đơn và trả lại cùng dữ liệu qua thao tác đọc nếu hợp đồng có `get()`.

Fake không thay thế hoàn toàn integration test. Một fake có thể bỏ qua transaction, constraint, timeout hoặc semantics của nhà cung cấp. Vì vậy, cần kiểm thử adapter với database hoặc sandbox tương thích cho những cam kết quan trọng.

### 8.3. Adapter integration test

Adapter cần được kiểm tra rằng nó chuyển đổi đúng ở hai chiều:

- request nội bộ được ánh xạ thành request của công nghệ ngoài;
- response và lỗi ngoài được ánh xạ thành kiểu và lỗi của hợp đồng nội bộ.

Ví dụ, payment adapter cần kiểm tra đơn vị tiền được chuyển đúng, mã trạng thái được ánh xạ đúng và timeout của SDK trở thành lỗi tạm thời mà use case có thể hiểu. Repository adapter cần kiểm tra mapping domain model với persistence model, transaction và constraint.

### 8.4. Kiểm tra kiến trúc hướng phụ thuộc

Ngoài test hành vi, có thể dùng công cụ phân tích import hoặc architecture test để kiểm tra:

- package domain không import framework hoặc adapter;
- application chỉ phụ thuộc vào port và domain;
- adapter được phép phụ thuộc vào port, framework và SDK liên quan;
- không có dependency cycle giữa các module;
- kiểu dữ liệu của nhà cung cấp không xuất hiện trong hợp đồng công khai của ứng dụng.

Kiểm thử kiến trúc giúp bảo vệ hướng phụ thuộc theo thời gian, nhất là khi nhiều nhóm cùng phát triển codebase.

## 9. Khi nào port/adapter giúp giảm liên kết và khi nào trở thành gánh nặng?

Không phải mọi lớp đều cần một port riêng. Một port có ích khi nó đánh dấu ranh giới thay đổi, cô lập công nghệ ngoài, thể hiện khả năng mà ứng dụng cần hoặc giúp kiểm thử độc lập.

| Tình huống | Quyết định hợp lý |
|---|---|
| Logic nghiệp vụ gọi trực tiếp SDK thanh toán | Tạo payment port theo nhu cầu nghiệp vụ và adapter cho SDK |
| Một module cần thay repository giữa database thật và fake test | Tạo repository port nếu nó thể hiện hợp đồng lưu trữ có ý nghĩa |
| Một helper thuần chỉ được dùng nội bộ và không có ranh giới biến động | Có thể dùng hàm trực tiếp, không cần port |
| Interface chỉ sao chép từng method của một lớp cụ thể mà không che giấu gì | Xem lại abstraction; nó có thể chỉ thêm điều hướng |
| Mọi object đều có interface dù không có nhu cầu thay thế hoặc kiểm thử qua ranh giới | Đơn giản hóa để tránh tăng số lớp và hợp đồng phải duy trì |
| Một port chứa nhiều khả năng không liên quan | Tách theo nhu cầu của consumer để giảm phụ thuộc không cần thiết |

Port quá rộng khiến consumer phụ thuộc vào các thao tác nó không dùng. Port quá nhỏ hoặc quá nhiều có thể làm việc điều hướng phức tạp. Hãy thiết kế theo khả năng mà ứng dụng thực sự cần, không theo số lượng method của implementation.

## 10. Những nhầm lẫn thường gặp

### 10.1. Cho rằng port luôn là interface trong một thư mục riêng

Port là hợp đồng, không phải một loại file bắt buộc. Nó có thể là Protocol, interface, function type, message schema hoặc một API công khai. Điều quan trọng là hợp đồng do phía ứng dụng cần nó sở hữu và có ngữ nghĩa rõ.

### 10.2. Cho rằng adapter chỉ là wrapper mỏng

Adapter có thể chứa logic chuyển đổi định dạng, xác thực giao thức, ánh xạ lỗi và quản lý chi tiết tích hợp. Tuy nhiên, nó không nên trở thành nơi chứa quy tắc nghiệp vụ cốt lõi hoặc sao chép logic của use case.

### 10.3. Cho rằng DIP yêu cầu mọi phụ thuộc phải đi qua interface

DIP không yêu cầu tạo interface cho mọi lớp. Các module ổn định có thể phụ thuộc trực tiếp nếu không tạo rủi ro thay đổi đáng kể. Hãy ưu tiên abstraction ở ranh giới nơi chi tiết có khả năng biến động hoặc nơi cần tách biệt để kiểm thử.

### 10.4. Cho rằng DI đồng nghĩa với DIP

DI chỉ là cách cung cấp dependency từ bên ngoài. Nếu use case nhận một implementation cụ thể như `StripeClient`, nó vẫn phụ thuộc vào chi tiết. Để áp dụng DIP, hãy xác định hợp đồng thuộc phía ứng dụng và inject adapter triển khai hợp đồng đó.

### 10.5. Cho rằng kiến trúc lục giác bắt buộc phải chia thành nhiều service

Port/adapter là cách tổ chức ranh giới trong ứng dụng. Nó có thể được triển khai trong một tiến trình, một package hoặc một ứng dụng đơn khối. Tách thành microservice là quyết định triển khai riêng, đi kèm chi phí mạng, vận hành và nhất quán dữ liệu.

## 11. Quy trình áp dụng DIP với port và adapter

Khi một module đang phụ thuộc trực tiếp vào công nghệ bên ngoài, có thể đi theo các bước:

1. **Xác định logic cốt lõi.** Tìm use case hoặc quy tắc nghiệp vụ cần được bảo vệ khỏi thay đổi kỹ thuật.
2. **Liệt kê nhu cầu cộng tác.** Xác định ứng dụng cần lưu dữ liệu, thanh toán, gửi thông báo, đọc thời gian hoặc giao tiếp với hệ thống nào.
3. **Định nghĩa port theo ngôn ngữ ứng dụng.** Chọn thao tác, dữ liệu, kết quả và lỗi tối thiểu mà use case cần.
4. **Đặt port ở phía sở hữu nhu cầu.** Tránh để hợp đồng cấp cao phụ thuộc vào package của adapter hoặc SDK.
5. **Viết adapter chuyển đổi.** Giữ SQL, HTTP, SDK, serialization và lỗi công nghệ trong vùng tích hợp.
6. **Nối dependency ở composition root.** Chọn implementation theo cấu hình và truyền vào use case.
7. **Kiểm thử theo ranh giới.** Dùng fake cho unit test, contract test cho implementation và integration test cho adapter.
8. **Bảo vệ hướng phụ thuộc.** Thêm kiểm tra import hoặc architecture test để adapter không bị kéo ngược vào core.

Khi review, hãy hỏi: port này mô tả nhu cầu của ai, ai sở hữu nó, adapter đang chuyển đổi chi tiết nào và có caller nào vẫn phải biết công nghệ bên ngoài không? Những câu trả lời đó cho biết ranh giới đã thực sự giảm phụ thuộc hay chỉ thêm lớp trung gian.

## 12. Kết luận

DIP xác định hướng phụ thuộc nên hướng về abstraction do phía cần hành vi sở hữu. Kiến trúc port và adapter áp dụng ý tưởng đó bằng cách đặt các hợp đồng ở ranh giới ứng dụng, dùng inbound adapter để chuyển yêu cầu bên ngoài thành lời gọi use case và outbound adapter để triển khai những khả năng mà ứng dụng cần.

Hãy giữ logic cốt lõi phụ thuộc vào port có ngữ nghĩa ổn định, để adapter chịu trách nhiệm với framework, database và nhà cung cấp, rồi nối chúng tại composition root. Kết hợp unit test, contract test, integration test và kiểm tra hướng import để bảo vệ ranh giới. Khi đó, có thể thay cách giao tiếp hoặc công nghệ triển khai với tác động nhỏ hơn tới các thành phần còn lại.
