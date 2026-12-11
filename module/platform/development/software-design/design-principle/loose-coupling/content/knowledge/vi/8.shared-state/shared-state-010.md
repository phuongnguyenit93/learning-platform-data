# Nhận diện phụ thuộc ẩn vào cấu hình toàn cục và môi trường

**Chương:** Trạng thái dùng chung  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Một thành phần có thể không nhận dependency nào qua constructor hoặc tham số mà vẫn phụ thuộc vào nhiều yếu tố bên ngoài: biến môi trường, cấu hình toàn cục, singleton, thư mục làm việc hiện tại, múi giờ của tiến trình hoặc một registry dùng chung. Những yếu tố này tạo ra **phụ thuộc ẩn** vì chữ ký API không cho biết thành phần cần gì để hoạt động đúng.

Phụ thuộc ẩn thường làm cho code khó đọc, khó kiểm thử và khó tái sử dụng. Một hàm có cùng tham số có thể trả kết quả khác nhau tùy máy chạy, cấu hình triển khai hoặc test đã thực thi trước đó. Khi một module thay đổi cấu hình toàn cục, các module khác có thể bị ảnh hưởng mà không có quan hệ gọi trực tiếp.

Trong thiết kế liên kết lỏng, dependency cần được thể hiện rõ ở ranh giới phù hợp. Cấu hình của ứng dụng nên được đọc, phân tích và kiểm tra tại điểm khởi tạo; các thành phần nhận đúng những giá trị hoặc chính sách mà chúng cần. Bài học này giúp nhận diện phụ thuộc ẩn, đánh giá tác động của chúng và tổ chức cấu hình, trạng thái môi trường cùng kiểm thử theo cách có thể kiểm soát.

## 1. Phụ thuộc ẩn là gì?

Một dependency là ẩn khi hành vi của thành phần phụ thuộc vào một nguồn bên ngoài nhưng mối quan hệ đó không được thể hiện trong API hoặc hợp đồng cộng tác.

Ví dụ, hàm sau chỉ nhận một số tiền:

```python
import os


def calculate_total(subtotal):
    tax_rate = float(os.environ.get("TAX_RATE", "0.1"))
    return subtotal * (1 + tax_rate)
```

Người gọi có thể nghĩ rằng kết quả chỉ phụ thuộc vào `subtotal`. Thực tế, kết quả còn phụ thuộc vào `TAX_RATE` trong môi trường của tiến trình. Hai lời gọi với cùng một tham số có thể cho kết quả khác nhau nếu môi trường thay đổi.

Một phiên bản thể hiện dependency rõ ràng hơn:

```python
from decimal import Decimal


def calculate_total(subtotal: Decimal, tax_rate: Decimal) -> Decimal:
    return subtotal * (Decimal("1") + tax_rate)
```

Caller biết rằng phép tính cần cả số tiền và thuế suất. Có thể thay đổi cấu hình, viết test với giá trị cụ thể hoặc sử dụng hàm trong một ngữ cảnh khác mà không cần thay đổi môi trường của tiến trình.

Phụ thuộc ẩn không chỉ nằm trong biến môi trường. Nó có thể đến từ:

- biến hoặc object toàn cục có thể thay đổi;
- singleton, service locator hoặc registry được nhiều module truy cập;
- cấu hình được tải ở thời điểm import module;
- thư mục làm việc hiện tại và đường dẫn tương đối;
- múi giờ, locale, encoding hoặc đồng hồ hệ thống;
- thông tin tenant, người dùng hoặc request được lưu trong trạng thái dùng chung;
- feature flag, cache hoặc connection pool có vòng đời toàn ứng dụng;
- quyền hệ điều hành, biến PATH, chứng thư hoặc cấu hình mạng của môi trường chạy.

Không phải mọi trạng thái dùng chung đều sai. Một connection pool dùng chung có thể là lựa chọn đúng nếu vòng đời, giới hạn truy cập và tính an toàn đồng thời được xác định. Vấn đề là dependency có bị che giấu, thay đổi tùy tiện hoặc không có chủ sở hữu rõ ràng hay không.

## 2. Cấu hình toàn cục tạo ra liên kết như thế nào?

### 2.1. Biến môi trường được đọc ở sâu trong mã nghiệp vụ

Biến môi trường thường được dùng để truyền cấu hình khi triển khai ứng dụng. Tuy nhiên, nếu mọi module tự đọc `os.environ` hoặc `os.getenv()`, cấu hình trở thành một giao diện ngầm mà nhiều thành phần cùng phụ thuộc.

Ví dụ:

```python
import os


class PaymentService:
    def charge(self, amount):
        gateway_url = os.environ["PAYMENT_GATEWAY_URL"]
        timeout = float(os.getenv("PAYMENT_TIMEOUT", "3"))
        gateway = HttpGateway(gateway_url, timeout=timeout)
        return gateway.charge(amount)
```

`PaymentService` vừa thực hiện nghiệp vụ vừa biết tên biến môi trường, cách phân tích timeout và cách tạo gateway. Khi đổi tên biến, đổi nguồn cấu hình hoặc muốn kiểm thử bằng gateway giả, service phải biết các chi tiết triển khai.

Một module khác có thể tự đọc cùng biến nhưng dùng default khác hoặc parse theo cách khác. Khi đó, ứng dụng có nhiều nơi định nghĩa ý nghĩa của một cấu hình.

### 2.2. Cấu hình được đọc khi import module

Một dạng khó nhận diện hơn là tải cấu hình ở cấp module:

```python
import os

API_URL = os.environ.get("API_URL", "https://api.example.test")
TIMEOUT = float(os.environ.get("API_TIMEOUT", "5"))
```

Các giá trị này được tính khi module được import. Nếu test hoặc ứng dụng thay đổi môi trường sau khi import, module vẫn giữ giá trị cũ. Kết quả phụ thuộc vào thứ tự import và thời điểm cấu hình được thiết lập.

Điều này còn gây khó khăn khi chạy nhiều ứng dụng hoặc nhiều cấu hình trong cùng một tiến trình, ví dụ test nhiều tenant, tạo hai client tới hai endpoint hoặc khởi tạo worker với các chính sách khác nhau.

### 2.3. Singleton và service locator che giấu dependency

Một registry toàn cục có thể làm cho bất kỳ module nào lấy được service:

```python
services = {}


def register(name, service):
    services[name] = service


def resolve(name):
    return services[name]


class InvoiceService:
    def create(self, order):
        repository = resolve("invoice_repository")
        notifier = resolve("notifier")
        # Tạo hóa đơn và gửi thông báo.
```

Constructor của `InvoiceService` không cho biết nó cần repository và notifier. Người đọc phải tìm nơi đăng ký service, thứ tự khởi tạo và trạng thái của registry. Test cũng phải cấu hình registry đúng cách trước khi gọi.

Service locator có thể hữu ích ở một số điểm tích hợp hoặc framework, nhưng khi được gọi tùy ý bên trong logic nghiệp vụ, nó làm dependency trở nên vô hình. Constructor injection hoặc truyền tham số rõ ràng thường giúp quan hệ cộng tác dễ hiểu hơn.

### 2.4. Trạng thái toàn cục có thể thay đổi trong khi ứng dụng chạy

Một object cấu hình dùng chung có thể được sửa bởi nhiều module:

```python
class Settings:
    default_currency = "VND"
    tax_rate = 0.08


settings = Settings()
```

Nếu một tác vụ thay `settings.tax_rate` trong lúc tác vụ khác đang tính hóa đơn, hai hóa đơn được xử lý cùng lúc có thể dùng hai mức thuế khác nhau. Nếu một request đổi `default_currency` cho tenant của mình, request khác có thể vô tình sử dụng giá trị đó.

Trạng thái toàn cục có thể tạo ra lỗi phụ thuộc thời điểm, thứ tự thực thi và mức đồng thời. Đây là một dạng liên kết thời gian và dữ liệu dùng chung, dù không có lời gọi trực tiếp giữa hai module.

## 3. Môi trường chạy cũng là một dependency

Môi trường không chỉ là tập biến môi trường. Một chương trình có thể phụ thuộc vào những điều kiện của tiến trình hoặc máy chủ mà API không thể hiện.

| Yếu tố môi trường | Phụ thuộc ẩn thường gặp | Hệ quả khi thay đổi |
|---|---|---|
| Thư mục làm việc hiện tại | Mở `config.json` hoặc lưu file bằng đường dẫn tương đối | Chạy từ IDE, service manager và container cho kết quả khác nhau |
| Múi giờ | Chuyển timestamp bằng múi giờ mặc định của máy | Ngày nghiệp vụ lệch giữa máy chủ hoặc môi trường |
| Locale | Định dạng số, ngày tháng hoặc sắp xếp chuỗi theo locale mặc định | Parse và hiển thị khác nhau giữa máy |
| Encoding | Đọc/ghi file không chỉ định encoding | Ký tự bị lỗi khi chuyển hệ điều hành hoặc locale |
| PATH và executable | Gọi chương trình ngoài bằng tên lệnh | Lệnh được tìm thấy ở máy này nhưng không có ở máy khác |
| Đồng hồ hệ thống | Đọc thời gian hiện tại trực tiếp | Test khó xác định, logic hết hạn và retry khó kiểm soát |
| Quyền và danh tính tiến trình | Giả định có quyền đọc thư mục hoặc truy cập socket | Ứng dụng chạy được ở máy phát triển nhưng thất bại khi triển khai |
| Cấu hình mạng và chứng thư | Dựa vào DNS, proxy hoặc certificate store mặc định | Kết nối có hành vi khác nhau giữa môi trường |

Các yếu tố này có thể là dependency hợp lệ của ứng dụng. Điều cần làm là nhận diện, kiểm tra và đưa chúng vào ranh giới tích hợp thích hợp thay vì để logic nghiệp vụ tự dựa vào mặc định của máy.

### 3.1. Đường dẫn tương đối và thư mục làm việc

Đoạn mã sau phụ thuộc vào current working directory:

```python
from pathlib import Path


def load_template(name):
    return Path("templates", name).read_text()
```

Khi chạy từ thư mục dự án, đường dẫn có thể đúng. Khi service manager khởi động ứng dụng từ thư mục khác, file không còn được tìm thấy.

Nếu file là tài nguyên thuộc package, hãy xác định nó theo vị trí package hoặc truyền một đường dẫn đã được cấu hình rõ ràng. Nếu file là dữ liệu do người triển khai cung cấp, hãy nhận đường dẫn qua cấu hình và kiểm tra nó ở điểm khởi tạo.

```python
from pathlib import Path


class TemplateStore:
    def __init__(self, template_dir: Path):
        self._template_dir = template_dir.resolve()

    def load(self, name: str) -> str:
        return (self._template_dir / name).read_text(encoding="utf-8")
```

`TemplateStore` công khai dependency là thư mục template. Caller hoặc composition root quyết định thư mục nào được dùng. Trong ứng dụng thật, cần xác thực tên file và giới hạn đường dẫn để tránh truy cập ra ngoài thư mục được phép.

### 3.2. Múi giờ và đồng hồ hệ thống

Logic nghiệp vụ thường cần biết thời điểm hiện tại hoặc so sánh thời hạn. Nếu mọi thành phần tự gọi `datetime.now()` mà không xác định múi giờ, kết quả có thể phụ thuộc vào cấu hình máy chủ.

Đối với thời điểm kỹ thuật, thường nên lưu và truyền timestamp có timezone, thống nhất UTC ở ranh giới lưu trữ và giao tiếp. Đối với quy tắc nghiệp vụ theo ngày địa phương, hãy truyền múi giờ nghiệp vụ rõ ràng, ví dụ múi giờ của cửa hàng hoặc khu vực giao hàng.

Đồng hồ cũng có thể được trừu tượng hóa để test:

```python
from datetime import datetime, timezone
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime:
        ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class SubscriptionService:
    def __init__(self, clock: Clock):
        self._clock = clock

    def is_expired(self, expires_at: datetime) -> bool:
        return self._clock.now() >= expires_at
```

Trong test, có thể truyền `FixedClock` để xác định chính xác thời điểm. Thành phần nghiệp vụ không cần biết đồng hồ hệ thống hay cách test tạo thời gian.

### 3.3. Locale và encoding

Không nên dựa vào locale mặc định để parse dữ liệu giao tiếp. Ví dụ chuỗi `1,234` có thể được hiểu là một nghìn hai trăm ba mươi bốn hoặc một phẩy hai ba bốn tùy quy ước. API nên quy định định dạng số và ngày tháng; dữ liệu máy đọc nên dùng định dạng ổn định, có schema và encoding xác định.

Khi đọc/ghi file văn bản, chỉ định encoding rõ ràng như UTF-8 nếu đó là định dạng của file. Khi hiển thị cho người dùng, locale có thể là một dependency hợp lệ nhưng nên được cung cấp theo ngữ cảnh người dùng hoặc request, không thay đổi tùy tiện ở cấp tiến trình.

## 4. Phân biệt cấu hình, trạng thái ứng dụng và trạng thái theo request

Ba loại dữ liệu này có vòng đời khác nhau và không nên dùng chung một cơ chế toàn cục.

| Loại | Ví dụ | Vòng đời phù hợp |
|---|---|---|
| Cấu hình triển khai | URL database, timeout mặc định, chế độ bật tính năng | Đọc và kiểm tra khi khởi tạo; có thể reload qua cơ chế được thiết kế rõ |
| Trạng thái ứng dụng dùng chung | Connection pool, cache, bộ giới hạn tốc độ | Có chủ sở hữu, đồng bộ truy cập, giới hạn và quy tắc giải phóng |
| Trạng thái theo request/người dùng | Tenant hiện tại, ngôn ngữ hiển thị, correlation ID | Truyền tường minh theo request hoặc dùng context có phạm vi và cleanup |

Một lỗi thường gặp là lưu tenant hiện tại hoặc người dùng hiện tại trong biến toàn cục. Khi hai request chạy đồng thời, dữ liệu của request này có thể bị request kia ghi đè. Trạng thái theo request cần được truyền qua call chain hoặc quản lý bằng cơ chế context có phạm vi rõ ràng. Với tác vụ bất đồng bộ, cần bảo đảm context được truyền và đặt lại đúng cách; không mặc định một biến global có thể đại diện cho request hiện tại.

Trạng thái ứng dụng dùng chung cũng không nên bị nhầm với cấu hình. Cache có thể thay đổi theo hoạt động; cấu hình thường cần một snapshot nhất quán để một thao tác không đọc các giá trị thuộc hai phiên bản khác nhau.

## 5. Đưa cấu hình về ranh giới khởi tạo

Một cách tổ chức hữu ích là đọc nguồn cấu hình tại composition root, chuyển nó thành object có kiểu, xác thực một lần và truyền các dependency cần thiết vào thành phần sử dụng.

### 5.1. Đọc và kiểm tra cấu hình tập trung

Ví dụ dùng Python:

```python
import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from collections.abc import Mapping


@dataclass(frozen=True)
class PricingSettings:
    tax_rate: Decimal
    default_currency: str

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> "PricingSettings":
        raw_rate = environ.get("PRICING_TAX_RATE", "0.08")
        try:
            tax_rate = Decimal(raw_rate)
        except InvalidOperation as exc:
            raise ValueError("PRICING_TAX_RATE must be a decimal") from exc

        if not tax_rate.is_finite() or not Decimal("0") <= tax_rate <= Decimal("1"):
            raise ValueError("PRICING_TAX_RATE must be between 0 and 1")

        currency = environ.get("DEFAULT_CURRENCY", "VND").strip().upper()
        if len(currency) != 3 or not currency.isalpha() or not currency.isascii():
            raise ValueError("DEFAULT_CURRENCY must be a three-letter code")

        return cls(tax_rate=tax_rate, default_currency=currency)

```

Hàm `from_env()` nhận một mapping nên có thể được kiểm thử bằng dictionary thường. Chỉ composition root đọc `os.environ`; các module nghiệp vụ không cần biết tên biến môi trường.

`frozen=True` giúp object cấu hình không bị sửa nhầm sau khi tạo. Điều này tạo một snapshot rõ ràng cho những thành phần được khởi tạo từ nó. Nếu ứng dụng cần reload cấu hình, hãy thiết kế cơ chế reload riêng thay vì âm thầm sửa từng thuộc tính toàn cục.

### 5.2. Truyền đúng cấu hình mà thành phần cần

```python
class PricingService:
    def __init__(self, settings: PricingSettings):
        self._settings = settings

    def total(self, subtotal: Decimal) -> Decimal:
        return (subtotal * (Decimal("1") + self._settings.tax_rate)).quantize(
            Decimal("0.01")
        )

    @property
    def default_currency(self) -> str:
        return self._settings.default_currency


pricing_settings = PricingSettings(
    tax_rate=Decimal("0.08"),
    default_currency="VND",
)
pricing_service = PricingService(pricing_settings)
```

`PricingService` nhận một object cấu hình nhỏ thuộc chính sách định giá. Nếu có nhiều thiết lập luôn thay đổi cùng nhau và cùng thuộc trách nhiệm của một thành phần, có thể nhóm chúng trong một object có tên và kiểu rõ ràng. Tránh truyền toàn bộ `AppSettings` vào mọi lớp chỉ để thuận tiện, vì như vậy mọi lớp có thể truy cập các cấu hình không thuộc trách nhiệm của mình.

### 5.3. Khởi tạo dependency tại composition root

Điểm khởi tạo nối các implementation cụ thể:

```python
def build_application(environ):
    pricing_settings = PricingSettings.from_env(environ)
    pricing = PricingService(pricing_settings)
    return Application(pricing_service=pricing)


application = build_application(os.environ)
```

Khi cấu hình sai hoặc thiếu, ứng dụng có thể thất bại ngay lúc khởi động với lỗi cụ thể. Điều đó dễ xử lý hơn việc để một request bất kỳ gặp `KeyError` hoặc parse lỗi sâu trong luồng nghiệp vụ.

Không phải mọi biến môi trường đều phải được đọc vào một object khổng lồ. Có thể chia thành các nhóm cấu hình nhỏ theo ranh giới, chẳng hạn `DatabaseSettings`, `EmailSettings` và `PricingSettings`. Điều quan trọng là mỗi nhóm có chủ sở hữu, kiểu dữ liệu và quy tắc xác thực rõ ràng.

## 6. Cấu hình tĩnh và cấu hình động

Không phải mọi cấu hình đều có cùng yêu cầu thay đổi.

**Cấu hình tĩnh hoặc theo lần khởi động** thường gồm URL kết nối, cổng lắng nghe, đường dẫn tài nguyên và giới hạn mặc định. Ứng dụng đọc, kiểm tra rồi dùng một snapshot trong suốt vòng đời tiến trình. Khi thay đổi, nền tảng triển khai có thể cần khởi động lại tiến trình hoặc dùng một quy trình reload được hỗ trợ.

**Cấu hình động** có thể gồm feature flag, giới hạn theo tenant hoặc chính sách được cập nhật trong lúc chạy. Với loại này, việc đọc lại từ một nguồn toàn cục ở bất kỳ đâu dễ gây kết quả không nhất quán. Nên cung cấp một abstraction rõ ràng:

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CheckoutPolicy:
    allow_express_delivery: bool
    max_items_per_order: int


class CheckoutPolicyProvider(Protocol):
    def current_policy(self, tenant_id: str) -> CheckoutPolicy:
        ...


class CheckoutService:
    def __init__(self, policies: CheckoutPolicyProvider):
        self._policies = policies

    def validate(self, tenant_id: str, item_count: int) -> None:
        policy = self._policies.current_policy(tenant_id)
        if item_count > policy.max_items_per_order:
            raise ValueError("order contains too many items")
```

Caller truyền `tenant_id` rõ ràng; service lấy một policy snapshot và dùng nó cho quyết định. Nếu một thao tác có nhiều bước phải nhất quán theo cùng phiên bản chính sách, hãy lấy snapshot một lần ở đầu thao tác và truyền snapshot đó qua các bước liên quan.

Provider có thể lấy cấu hình từ file, database hoặc feature-flag service. Hợp đồng cho biết cách yêu cầu policy, nhưng không làm lộ nơi lưu trữ. Cần quy định cache, thời hạn, hành vi khi nguồn cấu hình không sẵn sàng và cách xử lý phiên bản cũ.

Không nên dùng một biến global có thể bị sửa từ nhiều nơi để triển khai reload. Nếu cần cập nhật động, hãy tạo snapshot mới đã được xác thực rồi thay thế theo cơ chế đồng bộ được runtime hỗ trợ. Mỗi thao tác nên làm việc với một snapshot nhất quán.

## 7. Kiểm thử để phát hiện phụ thuộc ẩn

Kiểm thử tốt cần chứng minh thành phần hoạt động dựa trên dependency được cung cấp, không vô tình dựa vào trạng thái của máy hoặc test trước đó.

### 7.1. Kiểm thử cấu hình bằng dữ liệu đầu vào tường minh

Vì `PricingSettings.from_env()` nhận một mapping, ta có thể kiểm tra các trường hợp mà không thay đổi môi trường thật:

```python
import pytest
from decimal import Decimal


def test_pricing_settings_defaults():
    settings = PricingSettings.from_env({})

    assert settings.tax_rate == Decimal("0.08")
    assert settings.default_currency == "VND"


def test_pricing_settings_parse_values():
    settings = PricingSettings.from_env({
        "PRICING_TAX_RATE": "0.10",
        "DEFAULT_CURRENCY": "usd",
    })

    assert settings.tax_rate == Decimal("0.10")
    assert settings.default_currency == "USD"


def test_invalid_tax_rate_fails_fast():
    with pytest.raises(ValueError, match="PRICING_TAX_RATE"):
        PricingSettings.from_env({"PRICING_TAX_RATE": "not-a-number"})
```

Các test này kiểm tra quy tắc parse và validate. Chúng không cần truy cập `os.environ` hoặc phụ thuộc vào máy đang chạy.

### 7.2. Khi cần kiểm tra tích hợp với biến môi trường

Nếu cần xác nhận composition root thực sự đọc biến môi trường, dùng fixture quản lý thay đổi và tự khôi phục trạng thái:

```python
def test_application_reads_environment(monkeypatch):
    monkeypatch.setenv("PRICING_TAX_RATE", "0.12")
    monkeypatch.setenv("DEFAULT_CURRENCY", "EUR")

    application = build_application(os.environ)

    assert application.pricing_service.total(Decimal("100")) == Decimal("112.00")
```

Trong test thực tế, nên kiểm tra hành vi qua API công khai của `Application` thay vì đọc thuộc tính private như ví dụ rút gọn này. Fixture `monkeypatch` của pytest tự khôi phục biến môi trường sau test, kể cả khi test thất bại.

Tránh tự gán `os.environ` rồi quên khôi phục. Test có thể ảnh hưởng lẫn nhau, đặc biệt khi chạy song song hoặc khi một test thất bại giữa chừng.

### 7.3. Kiểm thử thứ tự khởi tạo và import

Nếu module tải cấu hình khi import, test cần khởi động một tiến trình mới với môi trường được kiểm soát để xác nhận hành vi. Test cùng tiến trình có thể không phát hiện lỗi vì module đã nằm trong cache import.

Nên tránh side effect cấu hình ở cấp module. Nếu cần kiểm tra việc khởi động ứng dụng, test composition root với một mapping cụ thể và dependency giả. Test subprocess chỉ nên dùng khi hành vi của tiến trình mới hoặc kế thừa môi trường là điều cần kiểm tra.

### 7.4. Kiểm thử cô lập trạng thái dùng chung

Khi có cache, singleton hoặc registry, cần kiểm tra:

- trạng thái được khởi tạo một lần theo đúng vòng đời;
- test có thể tạo instance riêng hoặc reset qua API quản lý được;
- request của tenant này không làm thay đổi kết quả của tenant khác;
- hai thao tác đồng thời không ghi đè dữ liệu của nhau;
- tài nguyên được giải phóng khi ứng dụng dừng;
- thứ tự chạy test không làm thay đổi kết quả.

Nếu chỉ test chạy riêng lẻ mới qua nhưng chạy cả suite lại thất bại, hãy tìm biến môi trường, registry, cache hoặc singleton bị rò rỉ giữa các test.

## 8. Những dấu hiệu thực tế cần rà soát trong codebase

Khi review một module, có thể tìm các mẫu sau:

| Mẫu | Phụ thuộc ẩn | Câu hỏi khi review |
|---|---|---|
| `os.getenv()` hoặc `os.environ[...]` trong service nghiệp vụ | Tên và giá trị cấu hình triển khai | Có thể đọc cấu hình ở composition root rồi truyền vào không? |
| Cấu hình ở cấp module | Thời điểm import và thứ tự import | Giá trị được chốt khi nào? Có hỗ trợ nhiều cấu hình trong một tiến trình không? |
| `GlobalRegistry.get(...)` | Đăng ký service và thứ tự khởi tạo | Dependency có thể hiện qua constructor không? |
| `Path("relative/file")` | Current working directory | Đường dẫn thuộc package hay cấu hình triển khai? |
| `datetime.now()` hoặc `time.time()` trong logic nghiệp vụ | Đồng hồ và múi giờ máy | Có cần Clock hoặc timezone được cung cấp rõ không? |
| `locale.setlocale()` ở cấp tiến trình | Locale dùng chung | Có thể định dạng theo locale truyền vào mà không đổi global locale không? |
| Biến `current_user` hoặc `current_tenant` toàn cục | Trạng thái request dùng chung | Có thể rò dữ liệu giữa request đồng thời không? |
| Singleton có setter công khai | Trạng thái có thể thay đổi từ nhiều nơi | Ai sở hữu cập nhật và quy tắc đồng bộ là gì? |

Tìm kiếm văn bản chỉ giúp phát hiện điểm nghi vấn. Cần đọc caller và vòng đời để hiểu một global có thực sự là dependency ẩn hay chỉ là chi tiết được đóng gói tốt trong một thành phần sở hữu rõ ràng.

## 9. Cách giảm phụ thuộc mà không tạo thêm abstraction không cần thiết

Không phải mọi biến môi trường đều cần một interface riêng. Chọn mức tường minh phù hợp với phạm vi sử dụng:

1. **Đọc cấu hình tại biên.** Giữ thao tác đọc môi trường, file cấu hình và secret store ở composition root hoặc adapter cấu hình.
2. **Parse và validate sớm.** Chuyển chuỗi thành kiểu dữ liệu phù hợp, kiểm tra miền giá trị và báo lỗi rõ khi khởi động.
3. **Truyền dependency cần thiết.** Dùng constructor hoặc tham số cho chính sách, clock, đường dẫn, client và repository mà thành phần thực sự cần.
4. **Giữ cấu hình bất biến khi có thể.** Tạo snapshot đã kiểm tra thay vì sửa từng giá trị toàn cục trong lúc xử lý.
5. **Quản lý trạng thái theo đúng vòng đời.** Phân biệt cấu hình ứng dụng, tài nguyên dùng chung và trạng thái theo request.
6. **Đặt tên và tài liệu cho hợp đồng cấu hình.** Nêu biến nào bắt buộc, default, đơn vị, miền giá trị và thời điểm áp dụng.
7. **Kiểm thử độc lập với máy.** Dùng mapping, fake clock, thư mục tạm và fixture có cleanup thay vì phụ thuộc vào cấu hình cá nhân.

Nếu chỉ một adapter cần đọc biến môi trường để kết nối hệ thống ngoài, có thể giữ việc đọc đó bên trong adapter hoặc factory của adapter. Không cần tạo một abstraction tổng quát nếu không có nhu cầu thay thế hoặc kiểm thử độc lập đáng kể. Điều quan trọng là caller không phải biết tên biến môi trường hoặc chi tiết triển khai không thuộc hợp đồng của nó.

## 10. Checklist trước khi chấp nhận một dependency toàn cục

Trước khi dùng cấu hình hoặc trạng thái toàn cục, hãy tự hỏi:

- Dependency này có được thể hiện trong constructor hoặc API công khai không?
- Ai tạo, ai sở hữu và ai được phép thay đổi nó?
- Giá trị được đọc lúc import, lúc khởi động hay mỗi lần gọi?
- Nhiều tenant, request hoặc cấu hình có thể cùng tồn tại trong một tiến trình không?
- Một thay đổi có thể ảnh hưởng các thành phần không gọi trực tiếp nhau không?
- Nếu cấu hình thiếu hoặc sai, ứng dụng có phát hiện sớm với thông báo rõ ràng không?
- Test có thể cung cấp giá trị độc lập mà không sửa trạng thái toàn cục của tiến trình không?
- Trạng thái dùng chung có quy tắc đồng bộ, reset và giải phóng tài nguyên không?
- Môi trường triển khai có cung cấp đúng biến, quyền, đường dẫn, locale và timezone như ứng dụng mong đợi không?

Một dependency toàn cục có thể được chấp nhận nếu nó có phạm vi, chủ sở hữu và vòng đời rõ ràng. Nếu nhiều thành phần truy cập tùy ý hoặc test phải thay đổi trạng thái bên ngoài để chạy, hãy xem xét đưa dependency về ranh giới khởi tạo và truyền nó một cách tường minh.

## 11. Kết luận

Cấu hình toàn cục và môi trường chạy có thể tạo ra phụ thuộc ẩn vào giá trị, thời điểm, thứ tự khởi tạo và trạng thái dùng chung. Những phụ thuộc này làm cho hành vi khó dự đoán, khiến test dễ bị ảnh hưởng bởi nhau và làm thay đổi triển khai lan sang các module không có quan hệ gọi trực tiếp.

Hãy nhận diện nguồn phụ thuộc, xác định vòng đời và chủ sở hữu, đọc cấu hình ở ranh giới khởi tạo, kiểm tra nó thành kiểu dữ liệu rõ ràng rồi truyền đúng dependency cho thành phần sử dụng. Phân biệt cấu hình tĩnh, cấu hình động và trạng thái theo request; dùng snapshot nhất quán và test có cleanup. Nhờ vậy, thành phần cộng tác qua hợp đồng minh bạch và ít bị ràng buộc vào môi trường cụ thể.
