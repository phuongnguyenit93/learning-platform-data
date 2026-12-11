# Nhận diện liên kết ngữ nghĩa vẫn còn sau khi áp dụng dependency injection

**Chương:** Tiêm phụ thuộc  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Dependency Injection (DI) giúp một thành phần nhận dependency từ bên ngoài thay vì tự tạo hoặc tự tìm implementation. Nhờ đó, việc khởi tạo được tập trung hơn, caller có thể thay implementation và unit test có thể truyền fake. Tuy nhiên, DI chỉ thay đổi cách cung cấp đối tượng. Nó không tự bảo đảm hai thành phần hiểu giống nhau về ý nghĩa dữ liệu, trạng thái, lỗi hoặc tác dụng của một thao tác.

Một service có thể nhận `PaymentGateway` qua constructor và không import SDK của nhà cung cấp, nhưng vẫn phụ thuộc vào giả định rằng `amount` luôn là đơn vị đồng, `SUCCESS` có nghĩa là tiền đã được ghi nhận, timeout đồng nghĩa giao dịch thất bại, hoặc gọi `charge()` hai lần không tạo hai lần thu tiền. Những giả định này tạo ra **liên kết ngữ nghĩa** (*semantic coupling*). Chúng tồn tại trong cách hai phía diễn giải hợp đồng, ngay cả khi dependency đã được inject qua interface.

Bài học này giúp nhận diện phần liên kết ngữ nghĩa còn lại sau DI, phân biệt hợp đồng về hình dạng với hợp đồng về ý nghĩa, thiết kế kiểu dữ liệu và trạng thái rõ ràng, chuyển đổi ngữ nghĩa của hệ thống ngoài tại adapter và kiểm chứng khả năng thay thế bằng contract test.

## 1. DI thay đổi cách cung cấp dependency, không tự định nghĩa ý nghĩa

Xét service sau:

```python
class PaymentService:
    def __init__(self, gateway):
        self._gateway = gateway

    def pay(self, order_id, amount):
        result = self._gateway.charge(order_id, amount)
        if result["status"] == "SUCCESS":
            return "paid"
        return "failed"
```

`PaymentService` không tự tạo client cụ thể. Có thể truyền một gateway thật hoặc fake vào constructor. Đây là lợi ích của DI.

Nhưng service vẫn dựa vào nhiều giả định chưa được thể hiện rõ:

- `amount` là đơn vị tiền nào và được biểu diễn theo kiểu gì;
- `SUCCESS` là trạng thái do ứng dụng định nghĩa hay tên trạng thái riêng của nhà cung cấp;
- các trạng thái khác đều có nghĩa là thất bại hay có thể đang xử lý;
- lỗi timeout có nghĩa giao dịch chưa xảy ra hay kết quả chưa xác định;
- gọi lại `charge()` có tạo giao dịch mới hay được nhận diện là cùng một yêu cầu;
- `order_id` có đủ để nhận diện duy nhất một lần thanh toán hay cần khóa idempotency riêng.

Hai implementation có thể cùng có phương thức `charge(order_id, amount)` và cùng trả dictionary, nhưng diễn giải khác nhau. Một gateway trả `SUCCESS` sau khi nhà cung cấp đã xác nhận thu tiền; gateway khác trả `SUCCESS` ngay khi yêu cầu được tiếp nhận vào hàng đợi. Nếu service coi cả hai là đã thanh toán, thay implementation có thể làm sai nghiệp vụ.

Vì vậy, cần phân biệt hai câu hỏi:

1. **Dependency được cung cấp như thế nào?** Đây là vấn đề DI.
2. **Các bên cam kết và hiểu thao tác đó có nghĩa gì?** Đây là vấn đề hợp đồng ngữ nghĩa.

DI giúp làm rõ quan hệ khởi tạo. Hợp đồng ngữ nghĩa giúp làm rõ cách cộng tác.

## 2. Liên kết ngữ nghĩa thường ẩn ở đâu?

Liên kết ngữ nghĩa xuất hiện khi một phía dựa vào cách phía kia diễn giải dữ liệu hoặc hành vi. Những dạng phổ biến gồm:

| Dạng phụ thuộc | Ví dụ giả định | Rủi ro khi thay implementation |
|---|---|---|
| Đơn vị và quy ước dữ liệu | `amount=100` có thể là 100 đồng hoặc 100 xu | Tính sai tiền, thời gian, kích thước hoặc tỷ lệ |
| Trạng thái | `SUCCESS` có nghĩa đã hoàn tất ở một provider nhưng chỉ mới tiếp nhận ở provider khác | Chuyển trạng thái nghiệp vụ quá sớm |
| Giá trị mặc định | Thiếu `currency` được hiểu là VND ở một nơi, USD ở nơi khác | Dữ liệu hợp lệ về kiểu nhưng sai nghiệp vụ |
| Null và giá trị rỗng | `None` nghĩa là chưa biết, không tồn tại hoặc không áp dụng | Caller xử lý sai trường hợp thiếu dữ liệu |
| Lỗi và khả năng thử lại | Timeout được xem là thất bại chắc chắn | Gửi lặp thao tác có tác dụng phụ |
| Thứ tự và thời điểm | `save()` trả về sau khi commit ở implementation A, nhưng chỉ ghi vào unit of work ở B | Caller đọc dữ liệu trước khi nó được lưu bền vững |
| Tính lặp an toàn | Cùng một lệnh được gửi hai lần tạo một kết quả hay hai kết quả | Tạo đơn, thu tiền hoặc phát sự kiện trùng |
| Tính nhất quán | Dữ liệu trả về đã cập nhật ngay hay chỉ nhất quán sau một khoảng trễ | Báo cáo hoặc quyết định dựa trên dữ liệu cũ |
| Thứ tự kết quả | Danh sách được sắp xếp theo thời gian hay theo thứ tự không xác định | Giao diện hoặc thuật toán phụ thuộc vào thứ tự tình cờ |

Chữ ký interface thường thể hiện tên phương thức và kiểu dữ liệu cơ bản. Những cam kết về ý nghĩa cần được mô tả thêm bằng kiểu miền, tài liệu, ví dụ sử dụng, điều kiện trước/sau và kiểm thử.

## 3. Hợp đồng hình dạng và hợp đồng ngữ nghĩa

Hợp đồng hình dạng (*structural contract*) cho biết một thành phần có thao tác nào, tham số nào và kiểu trả về nào. Hợp đồng ngữ nghĩa (*semantic contract*) giải thích các giá trị đó đại diện cho điều gì và caller được phép dựa vào hành vi nào.

Ví dụ, hai implementation cùng thỏa chữ ký:

```python
class PaymentGateway(Protocol):
    def charge(self, order_id: str, amount: int) -> dict:
        ...
```

Chữ ký chưa trả lời:

- `amount` tính theo đơn vị nhỏ nhất của tiền tệ hay đơn vị hiển thị;
- `dict["status"]` có thể nhận những giá trị nào;
- khi nào giao dịch được xem là đã hoàn tất;
- exception nào có thể được ném;
- timeout có để lại kết quả chưa xác định hay không;
- cùng `order_id` được gọi lại có an toàn hay không.

Một hợp đồng ngữ nghĩa tốt không nhất thiết phải dài. Nó cần ghi rõ những điểm có ảnh hưởng đến quyết định của caller. Những chi tiết thuần nội bộ như cách SDK tạo chữ ký request có thể để adapter quản lý.

### 3.1. Điều kiện trước và điều kiện sau

Với mỗi thao tác, hãy xác định:

- **Điều kiện trước:** đầu vào phải hợp lệ ra sao, caller cần quyền gì và trạng thái nào cho phép thao tác.
- **Kết quả thành công:** điều gì đã thực sự xảy ra khi phương thức trả về.
- **Kết quả chưa hoàn tất:** thao tác đang xử lý hoặc chưa xác định được kết quả được biểu diễn thế nào.
- **Điều kiện lỗi:** lỗi nào là lỗi nghiệp vụ, lỗi hạ tầng hoặc lỗi hợp đồng.
- **Tác dụng phụ:** dữ liệu, tài nguyên hoặc sự kiện nào có thể đã thay đổi.
- **Khả năng gọi lặp:** gửi lại cùng yêu cầu có tạo thêm tác dụng phụ hay trả về cùng kết quả.

Ví dụ, `save(order)` có thể có hai nghĩa khác nhau: ghi thay đổi vào bộ nhớ của ORM để chờ transaction commit, hoặc commit ngay xuống database. Nếu caller phụ thuộc vào tính bền vững ngay khi phương thức trả về, hai implementation đó không thể thay thế nhau nếu hợp đồng không làm rõ.

### 3.2. Hợp đồng không nên phụ thuộc vào thuật ngữ của nhà cung cấp

Nếu port công khai các trạng thái `AUTHORIZED`, `CAPTURED`, `SETTLED` của một SDK cụ thể, caller sẽ phải hiểu mô hình của nhà cung cấp. Khi chuyển sang provider khác, có thể không có ánh xạ tương đương một-một.

Hợp đồng nên dùng khái niệm mà ứng dụng cần, ví dụ `PaymentStatus.CAPTURED`, `AUTHORIZED`, `DECLINED`, `PENDING` hoặc `UNKNOWN`. Adapter chịu trách nhiệm ánh xạ thuật ngữ bên ngoài sang ngữ nghĩa nội bộ, đồng thời xử lý trường hợp không thể ánh xạ an toàn.

## 4. Ví dụ: inject payment gateway nhưng vẫn phụ thuộc ngữ nghĩa

Giả sử hệ thống bán hàng inject một gateway vào `CheckoutService`:

```python
class CheckoutService:
    def __init__(self, payment_gateway):
        self._payment_gateway = payment_gateway

    def checkout(self, order):
        response = self._payment_gateway.charge(
            order.id,
            int(order.total * 100),
        )
        if response["status"] == "SUCCESS":
            order.mark_paid(response["transaction_id"])
        else:
            order.mark_payment_failed()
```

Service được inject dependency nhưng vẫn gắn với quy ước riêng của gateway:

1. Nhân số tiền với 100 giả định mọi loại tiền đều có hai chữ số thập phân.
2. Giá trị `SUCCESS` được xem là đã thu tiền hoàn tất.
3. Mọi trạng thái khác đều bị xem là thất bại, kể cả `PENDING`.
4. Không có khóa idempotency nên retry có thể tạo giao dịch thứ hai.
5. `transaction_id` được giả định luôn có mặt khi thành công.

Đây là liên kết ngữ nghĩa còn lại. Đổi SDK hoặc inject fake khác không giải quyết được nếu hợp đồng vẫn mang những giả định này.

## 5. Thiết kế port theo ngữ nghĩa của ứng dụng

Thay vì chuyển tiếp dictionary và số nguyên không có đơn vị, hãy biểu diễn khái niệm nghiệp vụ bằng kiểu rõ ràng.

### 5.1. Định nghĩa kiểu miền

```python
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Protocol


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str

    def __post_init__(self):
        if not isinstance(self.amount, Decimal):
            raise TypeError("amount must be Decimal")
        if not self.amount.is_finite() or self.amount < 0:
            raise ValueError("amount must be finite and non-negative")
        if (
            len(self.currency) != 3
            or not self.currency.isascii()
            or not self.currency.isalpha()
            or self.currency != self.currency.upper()
        ):
            raise ValueError("currency must be an uppercase three-letter code")


class PaymentStatus(Enum):
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    DECLINED = "declined"
    PENDING = "pending"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class PaymentRequest:
    order_id: str
    amount: Money
    idempotency_key: str


@dataclass(frozen=True)
class PaymentOutcome:
    status: PaymentStatus
    transaction_id: str | None = None


class PaymentGateway(Protocol):
    def charge(self, request: PaymentRequest) -> PaymentOutcome:
        """Thực hiện hoặc tiếp nhận một yêu cầu thanh toán theo hợp đồng ứng dụng."""
        ...
```

Các kiểu này làm rõ đơn vị tiền qua `Money`, trạng thái qua `PaymentStatus` và khả năng chống gửi trùng qua `idempotency_key`. `UNKNOWN` biểu diễn trường hợp chưa thể xác định kết quả; nó không đồng nghĩa với `DECLINED`.

Trong hệ thống thực tế, cần xác định quy tắc số chữ số thập phân theo từng loại tiền, cách làm tròn và phạm vi duy nhất của idempotency key. Ví dụ trên chỉ kiểm tra cấu trúc cơ bản; việc xác thực mã tiền tệ cần dựa trên danh mục tiền tệ mà ứng dụng hỗ trợ.

### 5.2. Use case dựa vào ý nghĩa đã định nghĩa

```python
class CheckoutService:
    def __init__(self, payment_gateway: PaymentGateway):
        self._payment_gateway = payment_gateway

    def checkout(self, order):
        request = PaymentRequest(
            order_id=order.id,
            amount=Money(order.total, order.currency),
            idempotency_key=f"checkout:{order.id}",
        )
        outcome = self._payment_gateway.charge(request)

        if outcome.status is PaymentStatus.CAPTURED:
            order.mark_paid(outcome.transaction_id)
        elif outcome.status is PaymentStatus.AUTHORIZED:
            order.mark_payment_authorized(outcome.transaction_id)
        elif outcome.status is PaymentStatus.DECLINED:
            order.mark_payment_declined()
        elif outcome.status is PaymentStatus.PENDING:
            order.mark_payment_pending()
        else:
            order.mark_payment_unknown()
```

Use case không biết provider dùng số tiền theo đơn vị nhỏ nhất, trạng thái `captured` hay `authorized`, hoặc exception nào của SDK biểu diễn timeout. Nó quyết định dựa trên trạng thái nghiệp vụ được hợp đồng công bố.

`PENDING` và `UNKNOWN` được giữ riêng vì ý nghĩa khác nhau. `PENDING` cho biết yêu cầu đã được tiếp nhận nhưng chưa hoàn tất theo hợp đồng. `UNKNOWN` cho biết caller chưa có đủ bằng chứng để kết luận yêu cầu có được thực hiện hay không. Trong cả hai trường hợp, không nên đánh dấu đơn là đã thanh toán hoặc thất bại chắc chắn.

## 6. Adapter chuyển đổi ngữ nghĩa của provider

Adapter là nơi phù hợp để chuyển đổi đơn vị, tên trường, trạng thái và lỗi riêng của nhà cung cấp sang hợp đồng ứng dụng.

Ví dụ, giả sử provider trả về:

- `captured`: tiền đã được thu;
- `authorized`: tiền mới được ủy quyền;
- `processing`: yêu cầu đang xử lý;
- `rejected`: yêu cầu bị từ chối.

Ứng dụng trong ví dụ ánh xạ `captured` thành `CAPTURED` và `authorized` thành `AUTHORIZED`. Hai trạng thái này được giữ riêng vì ủy quyền chưa có nghĩa là tiền đã được thu.

```python
class ProviderPaymentAdapter:
    def __init__(self, client):
        self._client = client

    def charge(self, request: PaymentRequest) -> PaymentOutcome:
        try:
            response = self._client.create_charge(
                reference=request.order_id,
                amount_minor_units=to_minor_units(request.amount),
                currency=request.amount.currency,
                idempotency_key=request.idempotency_key,
            )
        except TimeoutError:
            # Không biết provider đã xử lý hay chưa; caller cần đối soát.
            return PaymentOutcome(status=PaymentStatus.UNKNOWN)

        status_map = {
            "captured": PaymentStatus.CAPTURED,
            "authorized": PaymentStatus.AUTHORIZED,
            "rejected": PaymentStatus.DECLINED,
            "processing": PaymentStatus.PENDING,
        }

        try:
            status = status_map[response["status"]]
            transaction_id = response.get("transaction_id")
        except (KeyError, TypeError) as exc:
            raise PaymentProviderContractError("invalid payment response") from exc

        if status in {PaymentStatus.CAPTURED, PaymentStatus.AUTHORIZED} and not transaction_id:
            raise PaymentProviderContractError(
                "completed or authorized payment must include transaction_id"
            )

        return PaymentOutcome(
            status=status,
            transaction_id=transaction_id,
        )
```

`to_minor_units()` phải sử dụng quy tắc tiền tệ được xác định rõ, không mặc định nhân 100 cho mọi currency. Adapter cũng cần xử lý các trạng thái mới hoặc không được nhận diện theo chính sách đã công bố. Không nên âm thầm chuyển trạng thái lạ thành `DECLINED`, vì có thể khiến caller đưa ra quyết định nghiệp vụ sai.

Ví dụ trên minh họa nguyên tắc ánh xạ; adapter thực tế cần phân biệt lỗi xác thực, lỗi từ chối nghiệp vụ, lỗi tạm thời và phản hồi không hợp lệ theo tài liệu của provider. Nếu timeout xảy ra, idempotency key cần được giữ lại để truy vấn hoặc gửi lại theo hợp đồng của nhà cung cấp.

## 7. Các dạng liên kết ngữ nghĩa thường gặp sau DI

### 7.1. Đơn vị đo và cách biểu diễn

Một port nhận `int amount` vẫn mơ hồ nếu không biết đó là đồng, xu hay đơn vị nhỏ nhất của currency. Tương tự, `duration=30` có thể là giây hoặc phút; `weight=5` có thể là kilogram hoặc pound.

Giảm mơ hồ bằng value object có tên đơn vị, ví dụ `Money`, `DurationSeconds`, `WeightKg` hoặc kiểu riêng cho mã định danh. Nếu không cần tạo lớp riêng, tên tham số và tài liệu vẫn phải nêu đơn vị.

### 7.2. Trạng thái và chuyển trạng thái

Một chuỗi như `completed` có thể có nghĩa khác nhau giữa các module. Đơn hàng hoàn tất, khoản thanh toán hoàn tất và giao hàng hoàn tất là ba trạng thái khác nhau. Không nên dùng một chuỗi chung rồi để mỗi caller tự diễn giải.

Hãy dùng enum hoặc kiểu trạng thái theo miền, định nghĩa chuyển trạng thái hợp lệ và quy định ai có quyền thay đổi trạng thái. Nếu hai miền có vòng đời khác nhau, giữ mô hình trạng thái riêng và ánh xạ ở ranh giới.

### 7.3. Null, thiếu dữ liệu và giá trị mặc định

`None`, trường không xuất hiện và chuỗi rỗng có thể mang ý nghĩa khác nhau:

- chưa biết giá trị;
- người dùng chưa cung cấp;
- không áp dụng;
- bản ghi không tồn tại;
- giá trị đã được xóa.

Nếu một implementation trả `None` cho “không tìm thấy”, implementation khác trả object rỗng, caller sẽ phải biết chi tiết từng implementation. Hợp đồng cần quy định rõ dùng kiểu kết quả tùy chọn, lỗi `NotFound` hay một trạng thái miền cụ thể.

### 7.4. Lỗi và khả năng phục hồi

Một exception tổng quát như `RuntimeError` không cho biết caller nên sửa dữ liệu, thử lại hay đối soát. DI không làm các exception của SDK trở thành hợp đồng ổn định.

Adapter nên chuyển lỗi công nghệ thành nhóm lỗi nội bộ có ý nghĩa: lỗi đầu vào, từ chối nghiệp vụ, lỗi tạm thời và kết quả chưa xác định. Chỉ retry khi hợp đồng xác nhận thao tác an toàn hoặc có cơ chế idempotency.

### 7.5. Thứ tự, tính nhất quán và thời điểm hoàn tất

Một repository được inject có thể trả dữ liệu đã commit hoặc chỉ ghi vào transaction đang mở. Một message publisher có thể trả về sau khi message được xếp hàng hoặc sau khi broker xác nhận lưu bền vững. Một cache có thể trả dữ liệu cũ trong khoảng thời gian được phép.

Caller cần biết mức bảo đảm có ý nghĩa với nghiệp vụ: khi nào dữ liệu được xem là đã lưu, sự kiện có thể được nhận lặp không, kết quả đọc có thể trễ bao lâu và thứ tự nào được đảm bảo. Nếu không, hai implementation cùng chữ ký vẫn có thể không thay thế được cho nhau.

## 8. Kiểm chứng ngữ nghĩa bằng contract test

Contract test nên kiểm tra những gì caller được quyền dựa vào, không chỉ kiểm tra tên phương thức hoặc kiểu trả về. Với payment port, các ví dụ quan trọng gồm:

1. Số tiền và currency được truyền đúng ngữ nghĩa.
2. `CAPTURED` chỉ được trả khi tiền đã được thu theo hợp đồng; `AUTHORIZED` vẫn là trạng thái riêng.
3. `DECLINED`, `PENDING` và `UNKNOWN` không bị gộp thành một trạng thái.
4. Kết quả thành công có transaction reference nếu hợp đồng yêu cầu.
5. Cùng idempotency key không tạo hai giao dịch độc lập.
6. Timeout không bị diễn giải thành thất bại chắc chắn nếu provider có thể đã xử lý yêu cầu.
7. Trạng thái hoặc response không nhận diện được được xử lý theo chính sách lỗi hợp đồng.

Ví dụ test cho use case:

```python
class FakePaymentGateway:
    def __init__(self, outcome):
        self.outcome = outcome
        self.requests = []

    def charge(self, request):
        self.requests.append(request)
        return self.outcome


def test_checkout_preserves_payment_semantics(order):
    gateway = FakePaymentGateway(
        PaymentOutcome(
            status=PaymentStatus.PENDING,
            transaction_id="txn-123",
        )
    )
    service = CheckoutService(gateway)

    service.checkout(order)

    assert order.payment_status is PaymentStatus.PENDING
    assert gateway.requests[0].amount.currency == order.currency
    assert gateway.requests[0].idempotency_key == f"checkout:{order.id}"
```

Test này xác nhận use case hiểu `PENDING` là đang chờ, không đánh dấu đã thanh toán. Một test khác nên xác nhận `UNKNOWN` kích hoạt quy trình đối soát thay vì retry tùy tiện.

### 8.1. Chạy cùng contract suite trên nhiều adapter

Nếu có hai payment adapter, ví dụ provider A và provider B, hãy chạy cùng các ví dụ hợp đồng trên cả hai. Các adapter có thể dùng API khác nhau nhưng phải đáp ứng cùng ngữ nghĩa mà ứng dụng cần.

Một bộ test có thể được tổ chức thành factory:

```python
@pytest.fixture(params=["provider_a", "provider_b"])
def payment_gateway(request):
    if request.param == "provider_a":
        return build_provider_a_adapter(test_config_a())
    return build_provider_b_adapter(test_config_b())


def test_captured_payment_contract(payment_gateway, valid_payment_request):
    outcome = payment_gateway.charge(valid_payment_request)

    assert outcome.status is PaymentStatus.CAPTURED
    assert outcome.transaction_id
```

Trong thực tế, test tích hợp cần dùng sandbox hoặc môi trường giả lập đáng tin cậy của từng provider. Không phải mọi test phải gọi mạng: unit test adapter có thể dùng fake client để kiểm tra mapping, còn một tập integration test nhỏ xác nhận giao tiếp thực.

### 8.2. Consumer-driven contract và ví dụ sử dụng

Consumer-driven contract ghi lại các request, response và lỗi mà một consumer thực sự sử dụng. Provider hoặc adapter được kiểm tra để bảo đảm các kỳ vọng đó được đáp ứng.

Với API nội bộ, ví dụ sử dụng có thể là tài liệu thực thi. Với API HTTP hoặc message, schema kiểm tra cấu trúc payload nhưng cần thêm test ngữ nghĩa cho đơn vị, trạng thái, thời điểm và khả năng retry. Schema hợp lệ không chứng minh rằng `status="accepted"` có nghĩa là tiền đã thu.

## 9. Những cách giảm liên kết ngữ nghĩa

Một số thực hành có thể áp dụng theo mức độ phù hợp:

1. **Dùng ngôn ngữ của miền nghiệp vụ.** Đặt tên port và trạng thái theo điều ứng dụng cần, không sao chép tên từ SDK.
2. **Dùng kiểu dữ liệu giàu ngữ nghĩa.** Biểu diễn tiền tệ, đơn vị, mã định danh, trạng thái và kết quả bằng kiểu có ý nghĩa.
3. **Quy định lỗi và trạng thái chưa xác định.** Không gộp timeout, từ chối và lỗi dữ liệu thành một kết quả chung.
4. **Làm rõ tác dụng phụ.** Nêu thao tác đã commit, đã xếp hàng hay chỉ được tiếp nhận.
5. **Quy định idempotency và thứ tự.** Xác định khi nào caller được retry, message có thể lặp hay kết quả có thứ tự ổn định.
6. **Ánh xạ tại adapter.** Chuyển đơn vị, trạng thái, response và exception của hệ thống ngoài sang hợp đồng nội bộ.
7. **Kiểm thử hợp đồng trên mọi implementation.** Cùng một bộ ví dụ phải xác nhận các adapter giữ cùng ngữ nghĩa.
8. **Quản lý thay đổi hợp đồng.** Khi ý nghĩa thay đổi, đánh giá consumer, phiên bản API và lộ trình chuyển tiếp.

Không cần tạo một abstraction mới cho mọi giá trị. Một kiểu dữ liệu riêng có ích khi nó ngăn nhầm lẫn hoặc bảo vệ quy tắc quan trọng. Nếu một interface chỉ đổi tên method mà vẫn để caller phải hiểu ngữ nghĩa của provider, abstraction chưa giải quyết đúng vấn đề.

## 10. Quy trình review một dependency đã được inject

Khi xem xét một thành phần nhận dependency qua constructor hoặc tham số, hãy kiểm tra theo trình tự:

1. **Xác định dependency cụ thể và hợp đồng công khai.** Liệt kê thao tác, kiểu dữ liệu, lỗi và kết quả mà caller sử dụng.
2. **Tìm giả định ngữ nghĩa trong caller.** Tìm so sánh chuỗi trạng thái, phép nhân/chia đơn vị, giá trị mặc định, xử lý `None`, retry và thứ tự gọi.
3. **Hỏi implementation khác có thể hiểu khác không.** Đối chiếu ít nhất hai cách triển khai hoặc một fake với adapter thật.
4. **Đưa ý nghĩa vào hợp đồng.** Bổ sung kiểu miền, enum, điều kiện trước/sau và quy tắc lỗi cần thiết.
5. **Chuyển đổi chi tiết ngoài vào adapter.** Không để caller phụ thuộc trực tiếp vào payload, exception hoặc thuật ngữ của provider.
6. **Viết contract test.** Bao phủ thành công, từ chối, pending, timeout, dữ liệu sai và khả năng gọi lặp theo mức độ liên quan.
7. **Kiểm tra thay thế implementation.** Chạy cùng test suite và xác nhận caller không cần đổi logic chỉ vì adapter được thay.

Một câu hỏi hữu ích khi review là: *Nếu thay implementation bằng một thành phần tuân thủ cùng chữ ký nhưng dùng quy ước khác, caller có còn hiểu đúng kết quả không?* Nếu câu trả lời là không, hãy tìm giả định ngữ nghĩa đang bị bỏ ngỏ.

## 11. Khi nào DI vẫn chưa cần abstraction riêng?

Không phải mọi dependency được inject đều cần một port mới hoặc một bộ kiểu dữ liệu phức tạp. Nếu một helper thuần, ổn định và nằm trong cùng ranh giới sở hữu, việc truyền trực tiếp có thể đơn giản hơn.

Hãy đầu tư vào hợp đồng ngữ nghĩa khi:

- có nhiều implementation hoặc khả năng thay nhà cung cấp;
- caller đưa ra quyết định nghiệp vụ dựa trên trạng thái trả về;
- dữ liệu có đơn vị, định dạng hoặc quy tắc chuyển đổi dễ nhầm;
- thao tác có tác dụng phụ, retry hoặc kết quả không xác định;
- các nhóm phát triển độc lập và cần thống nhất kỳ vọng;
- test double hiện tại không mô phỏng được hành vi quan trọng của implementation thật.

Nếu chỉ có một implementation và không có ranh giới biến động, vẫn có thể dùng một class cụ thể. Nhưng class đó cần có API và ngữ nghĩa rõ ràng; việc không dùng interface không phải lý do để bỏ qua hợp đồng.

## 12. Kết luận

Dependency Injection làm rõ cách một thành phần nhận dependency và giúp thay implementation thuận tiện hơn. Nó không tự loại bỏ liên kết ngữ nghĩa: caller vẫn có thể phụ thuộc vào đơn vị, trạng thái, lỗi, tác dụng phụ, thứ tự và mức nhất quán mà implementation ngầm cung cấp.

Muốn giảm liên kết ngữ nghĩa, hãy định nghĩa hợp đồng theo ngôn ngữ của ứng dụng, biểu diễn các khái niệm quan trọng bằng kiểu dữ liệu rõ ràng, chuyển đổi quy ước của hệ thống ngoài tại adapter và kiểm thử hành vi trên mọi implementation. Khi đó, DI không chỉ giúp thay object dễ hơn; các thành phần còn có thể cộng tác đúng nghĩa qua một hợp đồng ổn định.
