# Kiểm tra hợp đồng bằng ví dụ sử dụng và trường hợp lỗi

**Chương:** Hợp đồng và API  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Một hợp đồng cộng tác chỉ hữu ích khi bên cung cấp và bên sử dụng hiểu giống nhau về cách gọi, kết quả và những tình huống có thể thất bại. Chữ ký phương thức hoặc tài liệu mô tả API chưa đủ chứng minh hai phía đang tuân thủ cùng một ý nghĩa. Cần kiểm tra hợp đồng bằng các ví dụ sử dụng cụ thể, bao gồm cả trường hợp hợp lệ, dữ liệu biên và lỗi có thể quan sát được.

Kiểm thử hợp đồng (*contract testing*) biến những cam kết đó thành các ví dụ có thể chạy và đánh giá tự động. Bên sử dụng có thể kiểm tra rằng một implementation đáp ứng đúng những gì nó cần. Bên cung cấp có thể kiểm tra rằng API, adapter hoặc dịch vụ của mình trả kết quả và lỗi theo cam kết. Khi có nhiều implementation, cùng một bộ kiểm thử hợp đồng giúp xác nhận chúng có thể thay thế nhau trong phạm vi hành vi đã định nghĩa.

Bài học này trình bày cách viết ví dụ sử dụng làm đặc tả thực thi, xác định trường hợp lỗi, kiểm tra việc chuyển đổi lỗi ở adapter và chọn phạm vi kiểm thử phù hợp. Mục tiêu là giữ hợp đồng rõ ràng để các thành phần có thể thay đổi độc lập mà không làm caller phải đoán hành vi.

## 1. Hợp đồng cần được kiểm tra ở mức hành vi

Hợp đồng mô tả những điều bên sử dụng được phép dựa vào khi cộng tác với một thành phần. Tùy loại API, hợp đồng có thể bao gồm:

- thao tác công khai và điều kiện đầu vào;
- ý nghĩa của kết quả, trạng thái rỗng và thứ tự nếu có cam kết;
- lỗi được công bố và điều kiện phát sinh;
- tác dụng phụ và trạng thái sau thao tác;
- điều kiện về thời gian, timeout, retry và khả năng gọi lặp;
- định dạng dữ liệu, giao thức và quy tắc tương thích phiên bản.

Kiểm thử hợp đồng tập trung vào những điều có thể quan sát qua ranh giới. Ví dụ, caller có thể dựa vào việc một mã quốc gia hợp lệ nhưng chưa được hỗ trợ sẽ gây `DestinationUnsupported`. Caller không cần biết adapter gọi thư viện HTTP nào hoặc lưu cấu hình ở đâu.

Một kiểm thử chỉ xác nhận rằng phương thức tồn tại hoặc trả về đúng kiểu dữ liệu là chưa đủ. Hai implementation có thể cùng trả về một object `Quote`, nhưng một implementation làm tròn giá trước khi tính thuế, implementation khác làm tròn sau khi tính thuế. Chữ ký giống nhau nhưng ý nghĩa khác nhau.

## 2. Chuyển hợp đồng thành các ví dụ sử dụng

Ví dụ tốt cho biết bối cảnh, đầu vào, thao tác và kết quả mong đợi. Chúng nên được viết theo góc nhìn của caller để người đọc hiểu cách dùng API mà không cần mở mã nguồn nội bộ.

Một ví dụ sử dụng nên trả lời được bốn câu hỏi:

1. Caller đang muốn hoàn thành việc gì?
2. Caller cần cung cấp dữ liệu nào và dữ liệu đó phải thỏa điều kiện gì?
3. Kết quả thành công có ý nghĩa gì?
4. Nếu điều kiện không thỏa mãn hoặc dependency gặp sự cố, caller nhận được điều gì và nên xử lý ra sao?

Có thể lập bảng tình huống trước khi viết test:

| Nhóm | Ví dụ | Điều cần xác nhận |
|---|---|---|
| Thành công cơ bản | Yêu cầu báo giá cho điểm đến được hỗ trợ | Kết quả có đúng giá trị và đơn vị tiền tệ |
| Chuẩn hóa đầu vào | Mã quốc gia có khoảng trắng hoặc chữ thường | Quy tắc chuẩn hóa được áp dụng nhất quán |
| Giá trị biên | Trọng lượng bằng 0, âm hoặc vượt giới hạn | API từ chối theo lỗi đầu vào đã công bố |
| Không hỗ trợ | Mã quốc gia hợp lệ nhưng không có tuyến vận chuyển | Caller nhận lỗi nghiệp vụ có thể hiểu được |
| Lỗi tạm thời | Nhà cung cấp bên ngoài timeout | Caller nhận lỗi hạ tầng ổn định để quyết định thử lại |
| Phản hồi sai định dạng | Nhà cung cấp trả giá hoặc tiền tệ không hợp lệ | Adapter không đưa dữ liệu sai vào miền nghiệp vụ |

Không nên biến mọi chi tiết triển khai thành một ví dụ. Hãy chọn các tình huống đại diện cho cam kết thực sự và các rủi ro có thể làm caller xử lý sai.

## 3. Ví dụ hợp đồng: dịch vụ báo giá vận chuyển

Giả sử ứng dụng cần lấy giá vận chuyển theo quốc gia nhận hàng và trọng lượng kiện hàng. Ứng dụng có thể dùng bảng giá nội bộ hoặc một nhà cung cấp bên ngoài. Caller cần một hợp đồng thống nhất để không phải biết cách lấy giá.

Hợp đồng của ví dụ quy định:

- Mã quốc gia là mã hai chữ cái; khoảng trắng ở hai đầu được bỏ và chữ cái được chuyển thành chữ hoa.
- Trọng lượng phải là số thập phân lớn hơn 0 và không vượt quá 30 kg.
- Điểm đến hợp lệ nhưng chưa được hỗ trợ gây `DestinationUnsupported`.
- Giá trả về là số tiền không âm, dùng mã tiền tệ ba chữ cái viết hoa.
- Lỗi tạm thời của nhà cung cấp bên ngoài được chuyển thành `QuoteServiceUnavailable`.
- Thao tác báo giá chỉ đọc dữ liệu giá và không tạo đơn giao hàng hay giữ chỗ vận chuyển.

Các giới hạn và loại lỗi trên là một phần hợp đồng minh họa. Trong hệ thống thực tế, chúng cần được xác nhận với quy tắc nghiệp vụ và cam kết của nhà cung cấp.

### 3.1. Khai báo hợp đồng công khai

```python
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Protocol


class InvalidShipment(ValueError):
    """Dữ liệu yêu cầu báo giá không hợp lệ."""


class DestinationUnsupported(Exception):
    """Điểm đến hợp lệ nhưng không có dịch vụ vận chuyển."""


class QuoteServiceUnavailable(Exception):
    """Không thể lấy báo giá do lỗi tạm thời hoặc phản hồi không hợp lệ."""


@dataclass(frozen=True)
class Quote:
    amount: Decimal
    currency: str


class ShippingQuotePort(Protocol):
    def quote(self, destination: str, weight_kg: Decimal) -> Quote:
        """Trả báo giá theo hợp đồng vận chuyển."""
        ...
```

Các kiểu lỗi công khai giúp caller phân biệt dữ liệu đầu vào sai, điểm đến không được hỗ trợ và lỗi dịch vụ tạm thời. Caller không cần phụ thuộc vào `TimeoutError`, mã lỗi HTTP hoặc exception của thư viện bên ngoài.

### 3.2. Quy tắc kiểm tra đầu vào dùng chung

```python
def normalize_destination(destination: str) -> str:
    if not isinstance(destination, str):
        raise InvalidShipment("destination must be a country code")

    normalized = destination.strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", normalized):
        raise InvalidShipment("destination must be a two-letter country code")
    return normalized


def validate_weight(weight_kg: Decimal) -> None:
    if not isinstance(weight_kg, Decimal):
        raise InvalidShipment("weight_kg must be Decimal")
    if not weight_kg.is_finite() or weight_kg <= 0 or weight_kg > Decimal("30"):
        raise InvalidShipment("weight_kg must be greater than 0 and at most 30")
```

Việc chuẩn hóa và kiểm tra đầu vào được thực hiện tại ranh giới API. Nhờ đó, caller không phải lặp lại quy tắc viết hoa mã quốc gia hoặc tự quyết định giá trị trọng lượng nào được chấp nhận.

### 3.3. Implementation thứ nhất: bảng giá trong bộ nhớ

```python
class MemoryShippingQuote:
    def __init__(self, rates_per_kg: dict[str, Decimal]):
        self._rates = {}
        for country, rate in rates_per_kg.items():
            normalized = normalize_destination(country)
            if normalized in self._rates:
                raise ValueError(f"duplicate destination: {normalized}")
            if not isinstance(rate, Decimal) or not rate.is_finite() or rate < 0:
                raise ValueError("rates must be finite, non-negative Decimal values")
            self._rates[normalized] = rate

    def quote(self, destination: str, weight_kg: Decimal) -> Quote:
        country = normalize_destination(destination)
        validate_weight(weight_kg)

        try:
            rate = self._rates[country]
        except KeyError:
            raise DestinationUnsupported(country) from None

        amount = (rate * weight_kg).quantize(Decimal("0.01"))
        return Quote(amount=amount, currency="USD")
```

Implementation này lấy đơn giá từ dictionary. Cấu trúc đó là chi tiết nội bộ; caller chỉ thấy thao tác `quote()` và kiểu kết quả `Quote`.

### 3.4. Implementation thứ hai: adapter cho nhà cung cấp bên ngoài

Adapter chuyển đổi hợp đồng nội bộ sang API của nhà cung cấp. Trong ví dụ, client được truyền vào và có phương thức `get_quote()` trả về dictionary hoặc `None` nếu tuyến không được hỗ trợ.

```python
class HttpShippingQuoteAdapter:
    def __init__(self, client):
        self._client = client

    def quote(self, destination: str, weight_kg: Decimal) -> Quote:
        country = normalize_destination(destination)
        validate_weight(weight_kg)

        try:
            payload = self._client.get_quote(
                destination=country,
                weight_kg=str(weight_kg),
            )
        except TimeoutError as exc:
            raise QuoteServiceUnavailable("shipping provider timed out") from exc

        if payload is None:
            raise DestinationUnsupported(country)

        try:
            amount = Decimal(payload["amount"])
            currency = payload["currency"]
        except (KeyError, TypeError, InvalidOperation) as exc:
            raise QuoteServiceUnavailable("invalid provider response") from exc

        if (
            not amount.is_finite()
            or amount < 0
            or not isinstance(currency, str)
            or not re.fullmatch(r"[A-Z]{3}", currency)
        ):
            raise QuoteServiceUnavailable("invalid provider response")

        return Quote(amount=amount.quantize(Decimal("0.01")), currency=currency)
```

Adapter kiểm tra phản hồi bên ngoài và chuyển lỗi kỹ thuật thành lỗi thuộc hợp đồng. Nếu caller phải bắt trực tiếp exception của thư viện HTTP hoặc đọc trường JSON của nhà cung cấp, chi tiết tích hợp đã rò rỉ qua ranh giới.

Trong ứng dụng thực tế, client HTTP còn cần timeout kết nối và đọc, xác thực, giới hạn retry và log có kiểm soát. Những trách nhiệm đó thuộc adapter hoặc thành phần hạ tầng sở hữu giao tiếp, tùy cách tổ chức hệ thống.

## 4. Viết contract test chạy trên nhiều implementation

Một bộ contract test mô tả các hành vi mà mọi implementation của cùng một hợp đồng phải đáp ứng. Thay vì viết một bộ test riêng chỉ kiểm tra cấu trúc nội bộ của từng lớp, ta chạy cùng ví dụ sử dụng trên nhiều implementation.

Để minh họa, client giả lập nhà cung cấp có thể được dùng trong unit test của adapter:

```python
class FakeRateClient:
    def __init__(self, rates_per_kg, should_timeout=False):
        self._rates = rates_per_kg
        self._should_timeout = should_timeout

    def get_quote(self, destination: str, weight_kg: str):
        if self._should_timeout:
            raise TimeoutError("simulated timeout")

        rate = self._rates.get(destination)
        if rate is None:
            return None

        amount = (rate * Decimal(weight_kg)).quantize(Decimal("0.01"))
        return {"amount": str(amount), "currency": "USD"}
```

Với `pytest`, có thể tạo cùng một fixture cho hai implementation:

```python
import pytest


@pytest.fixture(
    params=[
        pytest.param(
            lambda: MemoryShippingQuote({"VN": Decimal("2.00")}),
            id="memory",
        ),
        pytest.param(
            lambda: HttpShippingQuoteAdapter(
                FakeRateClient({"VN": Decimal("2.00")})
            ),
            id="provider-adapter",
        ),
    ]
)
def quote_port(request):
    return request.param()
```

Sau đó, các test hành vi dùng fixture này mà không cần biết implementation đang chạy:

```python
def test_quote_success_contract(quote_port):
    result = quote_port.quote(" vn ", Decimal("2.5"))

    assert result == Quote(amount=Decimal("5.00"), currency="USD")


@pytest.mark.parametrize(
    "destination, weight",
    [
        ("VNM", Decimal("1")),
        ("VN", Decimal("0")),
        ("VN", Decimal("-1")),
        ("VN", Decimal("30.01")),
    ],
)
def test_invalid_input_contract(quote_port, destination, weight):
    with pytest.raises(InvalidShipment):
        quote_port.quote(destination, weight)


def test_unsupported_destination_contract(quote_port):
    with pytest.raises(DestinationUnsupported):
        quote_port.quote("JP", Decimal("1"))
```

Các test trên xác nhận kết quả thành công, quy tắc chuẩn hóa, giới hạn đầu vào và lỗi nghiệp vụ nhất quán. Khi thêm implementation mới, hãy đưa factory của nó vào fixture để chạy cùng contract suite.

### 4.1. Kiểm tra lỗi riêng của adapter

Không phải mọi implementation đều có lỗi hạ tầng giống nhau. Bảng giá trong bộ nhớ không có timeout mạng, trong khi adapter bên ngoài có thể gặp timeout. Ta kiểm tra cách adapter ánh xạ lỗi riêng ở một bộ test bổ sung:

```python
def test_provider_timeout_is_translated():
    port = HttpShippingQuoteAdapter(
        FakeRateClient({"VN": Decimal("2.00")}, should_timeout=True)
    )

    with pytest.raises(QuoteServiceUnavailable) as error:
        port.quote("VN", Decimal("1"))

    assert isinstance(error.value.__cause__, TimeoutError)
```

Phản hồi sai định dạng cũng phải bị chặn tại adapter:

```python
class BrokenRateClient:
    def get_quote(self, destination: str, weight_kg: str):
        return {"amount": "not-a-number", "currency": "USD"}


def test_malformed_provider_response_is_translated():
    port = HttpShippingQuoteAdapter(BrokenRateClient())

    with pytest.raises(QuoteServiceUnavailable):
        port.quote("VN", Decimal("1"))
```

Test chung kiểm tra hợp đồng mà caller nhìn thấy; test riêng kiểm tra adapter chuyển lỗi của hệ thống ngoài thành hợp đồng đó. Cách phân chia này giúp không ép một implementation trong bộ nhớ giả lập timeout mạng chỉ để thỏa mãn một test không liên quan.

## 5. Kiểm tra ví dụ sử dụng từ phía caller

Caller nên xử lý các loại lỗi theo ý nghĩa nghiệp vụ, không dựa vào chi tiết của implementation:

```python
def show_shipping_quote(port: ShippingQuotePort, destination: str, weight: Decimal):
    try:
        quote = port.quote(destination, weight)
    except InvalidShipment:
        return "Thông tin kiện hàng không hợp lệ."
    except DestinationUnsupported:
        return "Chưa hỗ trợ vận chuyển đến điểm nhận này."
    except QuoteServiceUnavailable:
        return "Chưa lấy được báo giá. Vui lòng thử lại sau."

    return f"Phí vận chuyển: {quote.amount} {quote.currency}"
```

Một ví dụ sử dụng như trên có thể trở thành test cho caller:

```python
def test_caller_handles_unsupported_destination():
    port = MemoryShippingQuote({"VN": Decimal("2.00")})

    message = show_shipping_quote(port, "JP", Decimal("1"))

    assert message == "Chưa hỗ trợ vận chuyển đến điểm nhận này."
```

Test này kiểm tra cách caller dùng hợp đồng. Nó không cần biết `MemoryShippingQuote` tra cứu bằng dictionary hay một cấu trúc khác. Nếu caller bắt `KeyError` thay vì `DestinationUnsupported`, nó đang phụ thuộc vào chi tiết triển khai và có thể hỏng khi chuyển sang adapter khác.

Không nên bắt mọi exception rồi trả cùng một thông báo thành công hoặc lỗi chung chung nếu điều đó khiến caller không thể quyết định hành động tiếp theo. Lỗi đầu vào cần được sửa; điểm đến không hỗ trợ cần được thông báo; lỗi tạm thời có thể cho phép thử lại. Hợp đồng tốt giúp phân biệt các trường hợp có cách xử lý khác nhau.

## 6. Những nguyên tắc khi chọn trường hợp lỗi

Một danh sách test lỗi hữu ích phải xuất phát từ hợp đồng và cách caller phục hồi. Có thể phân nhóm như sau:

| Nhóm lỗi | Ví dụ | Hành vi hợp đồng cần xác nhận |
|---|---|---|
| Lỗi xác thực | Thiếu trường bắt buộc, sai định dạng, vượt giới hạn | Từ chối rõ ràng; không tạo tác dụng phụ |
| Không tìm thấy hoặc không hỗ trợ | ID không tồn tại, tính năng không khả dụng | Trả trạng thái hoặc lỗi nghiệp vụ đã công bố |
| Xung đột trạng thái | Tài nguyên đã bị cập nhật, phiên bản không khớp | Không ghi đè âm thầm; cung cấp cách xử lý xung đột |
| Lỗi tạm thời | Timeout, mất kết nối, giới hạn tốc độ | Báo lỗi có thể nhận diện; quy định retry và thời gian chờ |
| Lỗi dữ liệu từ hệ thống ngoài | Thiếu trường, sai kiểu, mã trạng thái lạ | Adapter xác thực và chuyển đổi lỗi trước khi trả về caller |
| Lỗi một phần | Đã ghi dữ liệu nhưng phát sự kiện thất bại | Nêu rõ trạng thái và cơ chế phục hồi hoặc đối soát |

Với mỗi trường hợp, nên xác nhận ít nhất ba điều: caller nhận loại lỗi nào, trạng thái hệ thống sau lỗi ra sao và thao tác có thể được thử lại an toàn hay không. Nếu lỗi có thể xảy ra sau một tác dụng phụ, cần kiểm tra cả tác dụng phụ đó.

### 6.1. Kiểm tra trạng thái sau lỗi

Một test chỉ xác nhận exception được ném có thể bỏ sót lỗi nghiêm trọng. Ví dụ, thao tác giữ chỗ có thể báo `InsufficientStock` nhưng đã trừ một phần số lượng. Hợp đồng cần quy định thất bại có để lại thay đổi hay không, rồi test phải kiểm tra trạng thái sau thao tác.

Đối với API ghi dữ liệu, hãy kiểm tra tính nguyên tử theo cam kết: hoặc toàn bộ thao tác thành công, hoặc trạng thái không thay đổi; nếu hệ thống cho phép kết quả một phần, caller phải nhận được thông tin đủ để đối soát.

### 6.2. Kiểm tra retry và tính lặp an toàn

Timeout không chứng minh rằng phía nhận chưa xử lý yêu cầu. Nếu caller gửi lại một lệnh tạo đơn hàng hoặc thanh toán mà không có cơ chế chống trùng, có thể phát sinh hai giao dịch. Hợp đồng cần nói rõ thao tác có idempotent hay không, có hỗ trợ idempotency key hay cần caller tra cứu trạng thái trước khi thử lại.

Với API chỉ đọc như báo giá, retry thường ít rủi ro hơn nhưng vẫn cần giới hạn số lần và backoff để tránh tạo tải tăng đột biến. Test nên kiểm tra chính sách retry ở lớp sở hữu chính sách đó, không lặp lại cùng một logic trong mọi caller.

## 7. Hợp đồng giữa consumer và provider

Với API hoặc dịch vụ qua mạng, hai phía có thể kiểm tra hợp đồng từ hai góc nhìn:

- **Consumer contract:** bên sử dụng ghi lại những request, response và lỗi mà nó dựa vào. Test xác nhận consumer không giả định thêm trường hoặc hành vi ngoài hợp đồng.
- **Provider contract:** bên cung cấp chạy các ví dụ tương ứng để xác nhận API thực tế đáp ứng request, response, mã trạng thái và quy tắc lỗi đã cam kết.

Trong mô hình consumer-driven contract, consumer có thể xuất bản các kỳ vọng tối thiểu mà provider phải đáp ứng. Provider chạy các kỳ vọng đó trong pipeline của mình. Điều này hữu ích khi nhiều consumer dùng chung một API và provider phát hành độc lập.

Một hợp đồng HTTP có thể kiểm tra:

| Thành phần | Ví dụ cần xác nhận |
|---|---|
| Method và path | `GET /shipping/quotes` |
| Query hoặc body | `destination` và `weight_kg` được truyền theo schema |
| Response thành công | HTTP 200, `amount` là số, `currency` là mã ba chữ cái |
| Lỗi đầu vào | HTTP 400 với mã lỗi ổn định |
| Không hỗ trợ | HTTP 404 hoặc mã nghiệp vụ được quy định rõ |
| Lỗi tạm thời | HTTP 503 hoặc phản hồi tương đương theo hợp đồng |
| Tương thích | Consumer cũ vẫn xử lý được khi provider bổ sung trường tùy chọn |

Ví dụ HTTP trên chỉ minh họa các điểm cần thống nhất; mã trạng thái cụ thể phải được chọn và ghi rõ trong API thực tế. Không nên để consumer suy luận ý nghĩa từ một mã trạng thái không được tài liệu hóa.

Contract test có thể dùng schema hoặc công cụ chuyên dụng, nhưng schema chỉ xác nhận hình dạng dữ liệu. Vẫn cần ví dụ kiểm tra ý nghĩa: số tiền là đơn giá hay tổng giá, trường thời gian là UTC hay giờ địa phương, lỗi có nghĩa là thử lại được hay không.

## 8. Tránh các kiểm thử hợp đồng yếu hoặc quá chặt

Một số cách viết test làm giảm giá trị của hợp đồng:

- **Chỉ kiểm tra happy path:** test thành công không cho biết caller nhận được gì khi đầu vào sai hoặc dependency lỗi.
- **Chỉ kiểm tra kiểu dữ liệu:** response đúng kiểu vẫn có thể mang ý nghĩa sai, sai đơn vị hoặc sai trạng thái.
- **Kiểm tra chi tiết private:** test gắn với tên helper, cấu trúc dữ liệu hoặc thứ tự gọi nội bộ khiến refactor vô hại cũng thất bại.
- **Mock toàn bộ hệ thống:** mock có thể lặp lại giả định của test và không phát hiện adapter gửi sai request hoặc ánh xạ sai response.
- **Kỳ vọng quá nhiều chi tiết không được cam kết:** test biến hành vi ngẫu nhiên hoặc thứ tự tình cờ thành ràng buộc API.
- **Bỏ qua trạng thái sau lỗi:** test thấy exception nhưng không xác nhận dữ liệu hoặc tác dụng phụ.

Nên giữ test ở mức đủ cao để phản ánh cách caller thực sự dùng API, đồng thời có một số test adapter hoặc integration test để kiểm tra việc nối với hệ thống ngoài. Không cần mock mọi lớp; hãy dùng test double ở ranh giới mà caller cần được cô lập.

## 9. Quy trình xây dựng và duy trì bộ contract test

Khi thiết kế hoặc thay đổi một hợp đồng, có thể đi theo quy trình sau:

1. **Xác định consumer và mục đích sử dụng.** Liệt kê những caller quan trọng và các quyết định họ đưa ra dựa trên API.
2. **Viết ví dụ thành công.** Dùng dữ liệu thực tế, nêu rõ kết quả, tác dụng phụ và các giá trị mặc định.
3. **Viết ví dụ lỗi.** Bao gồm xác thực, không tìm thấy, không hỗ trợ, xung đột, lỗi tạm thời và lỗi dữ liệu ngoài khi có liên quan.
4. **Quy định trạng thái sau lỗi.** Xác nhận có thay đổi dữ liệu hay không, có thể retry hay cần đối soát.
5. **Chạy cùng contract suite trên mọi implementation.** Đảm bảo adapter, fake và implementation thay thế có cùng ngữ nghĩa công khai.
6. **Kiểm tra consumer và provider.** Với API phân tán, xác nhận cả request/response mà consumer cần và hành vi thực tế provider cung cấp.
7. **Đưa test vào pipeline.** Chạy tự động khi thay đổi API, adapter hoặc implementation để phát hiện vi phạm trước khi phát hành.
8. **Quản lý thay đổi hợp đồng.** Khi cần thay đổi cam kết, cập nhật tài liệu, phiên bản và consumer theo một kế hoạch tương thích rõ ràng.

Khi review, hãy yêu cầu mỗi test quan trọng gắn với một cam kết cụ thể. Nếu không thể nói test bảo vệ điều gì trong hợp đồng, có thể test đang kiểm tra chi tiết không cần thiết.

## 10. Kết luận

Kiểm tra hợp đồng bằng ví dụ sử dụng và trường hợp lỗi giúp biến kỳ vọng cộng tác thành bằng chứng có thể chạy. Ví dụ thành công xác nhận caller dùng API đúng cách; ví dụ lỗi xác nhận hệ thống phản hồi nhất quán khi đầu vào không hợp lệ, chức năng không hỗ trợ hoặc dependency gặp sự cố. Kiểm tra trạng thái sau lỗi và khả năng retry giúp phát hiện những vấn đề mà việc chỉ xác nhận exception không thể tìm ra.

Hãy viết contract test qua bề mặt công khai, chạy cùng bộ test trên các implementation thay thế và kiểm tra cả consumer lẫn provider khi giao tiếp qua mạng. Một hợp đồng tốt mô tả rõ dữ liệu, kết quả, lỗi và ngữ nghĩa cần giữ ổn định. Nhờ đó, thành phần có thể thay đổi bên trong mà các bên cộng tác vẫn hiểu và sử dụng nó theo cùng một cách.
