# Tránh dữ liệu không có kiểu rõ ràng che giấu ràng buộc lúc chạy

Một thành phần có thể nhận một đối tượng JSON, dictionary hoặc map và xử lý dữ liệu mà không cần khai báo kiểu cụ thể. Cách làm này linh hoạt, nhưng cũng dễ che giấu những điều kiện mà chương trình thực sự cần: trường nào bắt buộc, giá trị thuộc kiểu gì, đơn vị nào được dùng, trạng thái nào hợp lệ và quan hệ nào phải đúng giữa các trường.

Khi những điều kiện đó chỉ nằm rải rác trong các câu lệnh điều kiện, phép ép kiểu hoặc giả định của người viết, chúng trở thành **ràng buộc lúc chạy bị ẩn**. Một thành phần gửi chuỗi "12", thành phần khác nghĩ đó là số nguyên; một nơi coi trường thiếu là giá trị mặc định, nơi khác coi nó là yêu cầu xóa dữ liệu. Mã nguồn có thể biên dịch và API vẫn nhận dữ liệu, nhưng lỗi chỉ xuất hiện ở một nhánh chạy cụ thể hoặc sau khi dữ liệu đã được lưu.

Thiết kế liên kết lỏng cần hợp đồng dữ liệu rõ ràng. Bên gửi và bên nhận phải thống nhất cấu trúc, kiểu, ý nghĩa và điều kiện hợp lệ. Bài học này giải thích cách nhận diện dữ liệu thiếu kiểu rõ ràng, làm lộ ràng buộc qua kiểu dữ liệu và schema, xác thực tại ranh giới, bảo vệ bất biến bên trong miền nghiệp vụ và kiểm thử để dữ liệu không hợp lệ không lan sâu vào hệ thống.

## 1. Dữ liệu không có kiểu rõ ràng che giấu điều gì?

Một cấu trúc dữ liệu linh hoạt như dictionary có thể chứa bất kỳ cặp khóa và giá trị nào:

~~~python
def reserve_stock(payload):
    sku = payload["sku"]
    quantity = payload["quantity"]
    ...
~~~

Đoạn mã không cho biết payload phải có hình dạng nào. Người đọc phải suy luận từ các lần truy cập khóa và phép toán phía sau. Những giả định thường bị che giấu gồm:

- **Cấu trúc:** trường nào bắt buộc, trường nào tùy chọn, có được phép thêm trường khác không?
- **Kiểu:** quantity là số nguyên, số thập phân hay chuỗi? active là boolean thật hay chuỗi "true"?
- **Giá trị hợp lệ:** số lượng có được bằng không hoặc âm không? Chuỗi có được rỗng không?
- **Ngữ nghĩa:** số tiền tính theo đơn vị tiền nào? thời gian là UTC hay giờ địa phương? số lượng tính theo hộp hay từng món?
- **Quan hệ giữa trường:** end_at có phải sau start_at? trạng thái paid có bắt buộc có transaction_id không?
- **Trạng thái và vòng đời:** trường bị thiếu, có giá trị null, giá trị rỗng và giá trị mặc định khác nhau như thế nào?
- **Phiên bản:** dữ liệu đến từ phiên bản schema nào và bên nhận có hiểu được phiên bản đó không?
- **Quyền sở hữu:** thành phần nào được phép tạo hoặc thay đổi trường này?

Nếu không có hợp đồng, mỗi bên có thể tự đặt ra cách hiểu riêng. Đó là một nguồn liên kết ngữ nghĩa: các thành phần phụ thuộc vào giả định không được thể hiện trong API.

### 1.1. Ví dụ một giá trị có nhiều cách hiểu

~~~json
{
  "quantity": "12",
  "active": "false",
  "discount": 15,
  "created_at": "11/12/26"
}
~~~

Nhìn vào dữ liệu, ta chưa biết:

- quantity là chuỗi vì định dạng truyền tải hay vì nghiệp vụ thực sự dùng chuỗi?
- active là chuỗi "false" hay boolean false?
- discount là 15 phần trăm, 15 điểm cơ bản hay 15 đơn vị tiền?
- created_at là ngày 11 tháng 12 hay ngày 12 tháng 11? Có múi giờ hay không?

Nếu các bên tự ép kiểu hoặc diễn giải, kết quả có thể khác nhau mà không có lỗi cú pháp. Hợp đồng cần xác định rõ cách biểu diễn và ý nghĩa của từng trường.

### 1.2. Ràng buộc bị ẩn trong cách sử dụng

Xem ví dụ:

~~~python
def calculate_total(order):
    return order["unit_price"] * order["quantity"]
~~~

Để hàm này chạy đúng, nó đang giả định:

- order có hai khóa unit_price và quantity;
- cả hai là số có thể nhân;
- chúng dùng đơn vị tương thích;
- giá không âm và số lượng hợp lệ;
- kết quả có quy tắc làm tròn phù hợp với tiền tệ.

Không điều kiện nào được thể hiện trong chữ ký hàm. Một caller truyền chuỗi, số âm hoặc giá theo một loại tiền khác có thể làm hàm lỗi hoặc tính sai.

Kiểu dữ liệu rõ ràng giúp đưa một phần giả định vào hợp đồng. Kiểm tra ở thời điểm chạy bảo đảm dữ liệu thực tế tuân thủ hợp đồng trước khi đi vào xử lý.

## 2. Phân biệt kiểu dữ liệu, schema và ràng buộc nghiệp vụ

Ba khái niệm này liên quan nhưng không thay thế nhau.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Kiểu dữ liệu | Giá trị thuộc loại nào? | quantity là số nguyên |
| Schema | Dữ liệu có cấu trúc nào và trường nào được phép xuất hiện? | sku và quantity bắt buộc; note tùy chọn |
| Ràng buộc nghiệp vụ | Giá trị và tổ hợp giá trị nào có ý nghĩa hợp lệ? | quantity phải lớn hơn 0; SKU phải được phép bán |

Schema có thể xác định quantity là integer, nhưng không nhất thiết biết số lượng đó phải dương. Kiểu int có thể ngăn truyền một chuỗi trong một số ngôn ngữ, nhưng không tự bảo đảm SKU tồn tại hoặc số lượng không vượt tồn kho.

Một hợp đồng dữ liệu hoàn chỉnh thường cần cả ba:

1. Kiểu và cấu trúc để hai phía thống nhất cách biểu diễn.
2. Quy tắc kiểm tra dữ liệu để phát hiện giá trị sai ngay tại ranh giới.
3. Quy tắc nghiệp vụ để bảo vệ bất biến khi trạng thái hệ thống thay đổi.

Không nên đẩy mọi kiểm tra vào schema hoặc mọi kiểm tra vào caller. Kiểm tra hình dạng và định dạng thường thuộc ranh giới nhận dữ liệu; quy tắc nghiệp vụ và bất biến thuộc thành phần sở hữu khái niệm đó.

## 3. Dấu hiệu dữ liệu thiếu kiểu rõ ràng

Khi review mã nguồn hoặc API, hãy tìm các dấu hiệu sau:

- Hàm nhận một tham số tổng quát như dict, map, object, Any hoặc Record<string, any> dù cấu trúc dữ liệu đã biết.
- Nhiều nơi truy cập cùng một tập khóa bằng chuỗi viết tay.
- Caller phải đọc tài liệu ngoài mã nguồn để biết trường nào bắt buộc.
- Có nhiều phép ép kiểu như int(value), str(value) hoặc bool(value) rải rác ở các tầng.
- Mã kiểm tra giá trị đặc biệt như 0, -1, chuỗi rỗng, null hoặc "unknown" mà không có quy ước chung.
- Cùng một trường có kiểu hoặc đơn vị khác nhau ở các module.
- Dữ liệu đi qua API, queue hoặc file mà không có schema hay phiên bản.
- Một lỗi chỉ xuất hiện khi chạy đến nhánh truy cập trường hoặc thực hiện phép toán cụ thể.
- Các trường có quan hệ với nhau nhưng được kiểm tra riêng rẽ hoặc không được kiểm tra.

Ví dụ:

~~~python
def process_payment(data):
    amount = float(data.get("amount", 0))
    currency = data.get("currency", "USD")
    if data.get("status") == "2":
        ...
~~~

Hàm đang tự quyết định giá trị mặc định, kiểu số, loại tiền và cách biểu diễn trạng thái. Nếu module khác hiểu status là số nguyên hoặc mặc định tiền tệ khác, các bên có thể xử lý cùng dữ liệu theo cách khác nhau.

Không phải mọi dictionary đều xấu. Dictionary phù hợp với dữ liệu thực sự linh hoạt, chẳng hạn tập thuộc tính mở rộng do người dùng định nghĩa. Nhưng ngay cả khi phần dữ liệu mở là tùy ý, envelope bên ngoài vẫn nên có kiểu, schema và quy tắc rõ ràng.

## 4. Làm rõ kiểu dữ liệu trong hợp đồng

### 4.1. Dùng kiểu cụ thể thay cho kiểu tổng quát

Nếu hàm luôn cần mã SKU và số lượng nguyên dương, hãy thể hiện chúng bằng một kiểu command:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class ReserveStockCommand:
    sku: str
    quantity: int
    request_id: str

def reserve_stock(command: ReserveStockCommand):
    ...
~~~

Tên kiểu cho biết mục đích của dữ liệu. IDE và công cụ phân tích tĩnh có thể hỗ trợ phát hiện việc truyền sai cấu trúc hoặc truy cập thuộc tính không tồn tại.

Tuy nhiên, type annotation trong Python không tự kiểm tra dữ liệu lúc chạy. Caller vẫn có thể tạo đối tượng với giá trị sai nếu constructor không kiểm tra. Dữ liệu đến từ JSON, database, queue hoặc người dùng cần được xác thực khi chuyển từ dạng chưa tin cậy sang kiểu nội bộ.

### 4.2. TypedDict và giới hạn của kiểu tĩnh

Trong Python, TypedDict mô tả cấu trúc dictionary để công cụ phân tích tĩnh kiểm tra:

~~~python
from typing import TypedDict

class ReserveStockPayload(TypedDict):
    sku: str
    quantity: int
    request_id: str
~~~

Nó giúp người đọc biết dictionary cần các khóa nào. Nhưng TypedDict không tự xác thực JSON nhận từ mạng ở runtime. Một payload có quantity là chuỗi "12" vẫn có thể đi vào chương trình nếu không có bước kiểm tra.

Tương tự, interface TypeScript được xóa khi biên dịch JavaScript. Nó giúp kiểm tra mã TypeScript trong quá trình phát triển, nhưng không tự xác thực JSON nhận từ HTTP hoặc thông điệp được đọc từ queue. Dữ liệu bên ngoài vẫn cần schema validator hoặc hàm parse tại runtime.

Hãy chọn công cụ theo ngôn ngữ, nhưng giữ nguyên nguyên tắc: **kiểu tĩnh hỗ trợ người viết; xác thực runtime bảo vệ ranh giới nhận dữ liệu.**

### 4.3. Value Object cho khái niệm có quy tắc riêng

Kiểu nguyên thủy thường không đủ để biểu đạt ý nghĩa. str có thể là email, SKU, mã tiền tệ hoặc định danh; int có thể là số lượng, tuổi, mili giây hoặc phần trăm.

Với khái niệm có quy tắc riêng, có thể tạo value object:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class PositiveQuantity:
    value: int

    def __post_init__(self):
        if type(self.value) is not int:
            raise TypeError("quantity must be an integer")
        if self.value <= 0:
            raise ValueError("quantity must be greater than zero")
~~~

Sau khi được tạo thành công, PositiveQuantity bảo đảm giá trị là số nguyên dương. Các hàm nhận kiểu này không cần lặp lại cùng một kiểm tra cơ bản ở mọi nơi.

Không nên tạo một lớp riêng cho mọi biến. Value object có ích khi khái niệm có đơn vị, phạm vi, quy tắc hoặc ý nghĩa dễ bị nhầm lẫn và việc bảo vệ chúng đem lại giá trị thực tế.

### 4.4. Phân biệt kiểu gần giống nhau

Hai giá trị có cùng kiểu nguyên thủy nhưng không thể thay thế cho nhau:

- CustomerId và OrderId;
- Money và Percentage;
- Seconds và Milliseconds;
- LocalDate và UtcTimestamp;
- OnHandQuantity và AvailableToSellQuantity.

Có thể dùng kiểu riêng hoặc tên trường cụ thể để tránh truyền nhầm. Trong Python, NewType giúp phân biệt ở thời điểm phân tích tĩnh nhưng không tạo kiểm tra runtime:

~~~python
from typing import NewType

CustomerId = NewType("CustomerId", str)
OrderId = NewType("OrderId", str)
~~~

Nếu cần bảo vệ dữ liệu tại runtime, dùng value object có constructor kiểm tra hoặc hàm parse trả về kiểu miền. Đừng cho rằng NewType tự xác thực định dạng hoặc tính hợp lệ của chuỗi.

## 5. Xác thực dữ liệu tại ranh giới

Dữ liệu từ bên ngoài chưa nên được coi là dữ liệu miền hợp lệ. Nó có thể đến từ:

- HTTP request hoặc RPC;
- message broker và event;
- file CSV, JSON hoặc cấu hình;
- database cũ hoặc bản ghi được nhập từ hệ thống khác;
- plugin, SDK hoặc dịch vụ đối tác;
- biểu mẫu và dữ liệu do người dùng nhập.

Mỗi nguồn có thể sai kiểu, thiếu trường, dùng đơn vị khác hoặc mang phiên bản schema cũ. Hãy xác thực khi dữ liệu đi qua ranh giới vào ứng dụng.

### 5.1. Chuyển dữ liệu thô thành kiểu đã xác thực

Ví dụ một parser Python:

~~~python
from dataclasses import dataclass

class InvalidPayloadError(ValueError):
    pass

@dataclass(frozen=True)
class ReserveStockCommand:
    sku: str
    quantity: int
    request_id: str

def parse_reserve_stock(payload: object) -> ReserveStockCommand:
    if not isinstance(payload, dict):
        raise InvalidPayloadError("payload must be an object")

    required = {"sku", "quantity", "request_id"}
    missing = required - payload.keys()
    if missing:
        raise InvalidPayloadError(
            f"missing required fields: {sorted(missing)}"
        )

    sku = payload["sku"]
    quantity = payload["quantity"]
    request_id = payload["request_id"]

    if not isinstance(sku, str) or not sku.strip():
        raise InvalidPayloadError("sku must be a non-empty string")
    if type(quantity) is not int or quantity <= 0:
        raise InvalidPayloadError(
            "quantity must be a positive integer"
        )
    if not isinstance(request_id, str) or not request_id.strip():
        raise InvalidPayloadError(
            "request_id must be a non-empty string"
        )

    return ReserveStockCommand(
        sku=sku.strip(),
        quantity=quantity,
        request_id=request_id.strip(),
    )
~~~

Parser này làm rõ cấu trúc và các ràng buộc định dạng cơ bản. Dùng type(quantity) is int có chủ đích vì trong Python, bool là lớp con của int; isinstance(True, int) trả về True. Nếu API yêu cầu số nguyên JSON, boolean không nên được chấp nhận như số lượng.

Sau bước parse, lớp ứng dụng có thể nhận ReserveStockCommand thay vì dictionary tùy ý. Parser không thể tự xác nhận SKU có tồn tại hay còn hàng; đó là quy tắc cần được Inventory kiểm tra với trạng thái hiện tại.

### 5.2. Phân biệt lỗi định dạng với lỗi nghiệp vụ

Hai loại lỗi xảy ra ở các thời điểm khác nhau:

| Loại lỗi | Ví dụ | Nơi kiểm tra phù hợp |
|---|---|---|
| Định dạng/cấu trúc | Thiếu sku, quantity là chuỗi, timestamp sai định dạng | Parser hoặc API boundary |
| Giá trị miền | Quantity âm, tiền tệ không được hỗ trợ | Value object hoặc domain model |
| Quy tắc theo trạng thái | SKU không tồn tại, đơn hàng đã hủy, không đủ hàng | Thành phần sở hữu dữ liệu và quy tắc |
| Xung đột đồng thời | Version đã cũ, tài nguyên vừa được sửa | Chủ sở hữu khi ghi, transaction hoặc concurrency control |
| Hạ tầng | Database timeout, dịch vụ ngoài không sẵn sàng | Adapter và lớp xử lý lỗi phù hợp |

Không nên trả lỗi "dữ liệu không hợp lệ" cho mọi tình huống. Bên gọi có thể cần sửa payload, yêu cầu người dùng chọn lại, thử lại sau hoặc truy vấn trạng thái hiện tại. Phân loại lỗi rõ giúp caller không phải suy đoán.

### 5.3. Xác thực một lần ở ranh giới, bảo vệ bất biến trong miền

Không cần kiểm tra lại mọi trường ở từng hàm nếu dữ liệu đã được chuyển thành kiểu hợp lệ và không thể bị thay đổi tùy tiện. Tuy nhiên, domain vẫn phải bảo vệ các bất biến của nó khi thực hiện hành vi.

Ví dụ:

- parser kiểm tra JSON có SKU là chuỗi và quantity là số nguyên dương;
- Inventory xác nhận SKU tồn tại và còn đủ lượng khả dụng;
- thao tác ghi bảo đảm kiểm tra và cập nhật được thực hiện nguyên tử.

Đó là ba lớp bảo vệ khác nhau. Kiểm tra parser không thay thế quy tắc nghiệp vụ; kiểm tra nghiệp vụ trước khi ghi không thay thế concurrency control.

## 6. Ràng buộc giữa nhiều trường

Một trường có thể đúng kiểu và đúng phạm vi riêng nhưng toàn bộ đối tượng vẫn không hợp lệ.

### 6.1. Ràng buộc quan hệ

Ví dụ về lịch hẹn:

~~~json
{
  "start_at": "2026-12-11T10:00:00Z",
  "end_at": "2026-12-11T09:30:00Z"
}
~~~

Cả hai trường đều có thể là timestamp hợp lệ, nhưng end_at lại sớm hơn start_at. Hợp đồng cần ràng buộc:

\[
end\_at > start\_at
\]

Ví dụ value object:

~~~python
from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen=True)
class TimeRange:
    start_at: datetime
    end_at: datetime

    def __post_init__(self):
        if self.start_at.tzinfo is None or self.end_at.tzinfo is None:
            raise ValueError("timestamps must include a timezone")
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
~~~

Điều kiện giữa hai trường được đặt gần khái niệm mà nó bảo vệ, thay vì để mỗi caller tự so sánh.

### 6.2. Ràng buộc phụ thuộc trạng thái

Ví dụ, một payment có thể có các trạng thái:

- PENDING: đang chờ xử lý;
- CAPTURED: đã thu tiền và phải có transaction ID;
- DECLINED: bị từ chối và có thể có mã lý do;
- CANCELLED: đã hủy và không được tiếp tục thu tiền.

Một cấu trúc tổng quát với nhiều trường nullable có thể biểu diễn tổ hợp vô nghĩa:

~~~json
{
  "status": "captured",
  "transaction_id": null,
  "decline_reason": "insufficient_funds"
}
~~~

Schema cần ràng buộc quan hệ giữa status và các trường liên quan. Có thể dùng kiểu phân biệt theo trạng thái (discriminated union) để biểu diễn các trường hợp hợp lệ:

~~~typescript
type PaymentResult =
  | {
      status: "captured";
      transactionId: string;
    }
  | {
      status: "declined";
      reasonCode: string;
    }
  | {
      status: "pending";
      retryAfterSeconds?: number;
    }
  | {
      status: "cancelled";
    };
~~~

Kiểu này giúp công cụ TypeScript phát hiện một số tổ hợp không hợp lệ khi viết mã. Dữ liệu JSON nhận từ mạng vẫn cần runtime validation để xác nhận đúng một nhánh và các trường tương ứng.

### 6.3. Null, trường thiếu và giá trị rỗng

Ba trạng thái sau có thể mang ý nghĩa khác nhau:

- **Trường thiếu:** caller không cung cấp giá trị hoặc không yêu cầu thay đổi trường.
- **null:** caller tường minh cho biết không có giá trị hoặc muốn xóa giá trị, tùy hợp đồng.
- **Giá trị rỗng:** caller gửi một giá trị có mặt nhưng rỗng, chẳng hạn chuỗi "" hoặc danh sách [].

Với PATCH, cần mô tả rõ sự khác nhau:

| Payload | Cách hiểu ví dụ |
|---|---|
| {} | Không thay đổi trường nào |
| {"nickname": null} | Xóa nickname nếu hợp đồng cho phép |
| {"nickname": ""} | Gán chuỗi rỗng nếu chuỗi rỗng hợp lệ; nếu không thì từ chối |
| {"nickname": "An"} | Đặt nickname thành An |

Nếu parser tự dùng payload.get("nickname"), nó có thể không phân biệt trường thiếu với trường có giá trị null. Hãy dùng kiểm tra sự hiện diện của khóa hoặc một kiểu biểu diễn riêng cho thao tác cập nhật.

## 7. Dùng schema để công bố hợp đồng dữ liệu

Khi dữ liệu đi qua ranh giới module hoặc dịch vụ, schema giúp các bên thống nhất cấu trúc và điều kiện cơ bản.

### 7.1. Schema cho JSON

Một JSON Schema minh họa:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["sku", "quantity", "request_id"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "request_id": {
      "type": "string",
      "minLength": 1
    }
  }
}
~~~

Schema trên mô tả trường bắt buộc, kiểu, giới hạn và chính sách không nhận trường ngoài. additionalProperties: false có thể hữu ích khi muốn từ chối payload sai chính tả hoặc trường không được hỗ trợ. Tuy nhiên, với API cần tiến hóa theo hướng tương thích, chính sách trường lạ phải được chọn có chủ đích; từ chối mọi trường mới có thể làm client cũ khó tương tác với server mới.

JSON Schema có thể xác thực cấu trúc và một số ràng buộc. Các quy tắc cần truy vấn trạng thái hệ thống, phân quyền hoặc phối hợp nhiều bản ghi vẫn phải được kiểm tra trong thành phần sở hữu.

### 7.2. Schema trong OpenAPI và thông điệp

OpenAPI có thể mô tả request, response, kiểu dữ liệu, trường bắt buộc và mã phản hồi của HTTP API. Schema của message broker có thể mô tả event, phiên bản và quy tắc tương thích.

Schema nên là hợp đồng được quản lý và kiểm tra trong quy trình phát triển. Nếu tài liệu nói quantity là integer nhưng code chấp nhận chuỗi tùy tiện, hợp đồng và triển khai đã lệch nhau. Contract test giúp phát hiện khác biệt này.

### 7.3. Kiểu tĩnh không thay thế xác thực runtime

Các công cụ có thể giúp kiểm tra kiểu ở thời điểm phát triển:

- TypeScript compiler;
- Python type checker như mypy hoặc pyright;
- compiler của Java, C# hoặc Kotlin;
- schema code generation.

Nhưng dữ liệu từ mạng, file hoặc database có thể không tuân thủ kiểu mà mã nguồn mong đợi. TypeScript interface bị xóa khi chạy; Python annotation không tự xác thực; code được generate từ schema cũng cần kiểm tra dữ liệu thực tế tại ranh giới.

Hãy xem type checker và runtime validator là hai lớp bổ trợ: một lớp giúp phát hiện lỗi trong mã nguồn, lớp còn lại kiểm tra dữ liệu thực sự đi vào chương trình.

## 8. Tránh ép kiểu và giá trị mặc định làm mất lỗi

Một số cách viết khiến dữ liệu sai trông có vẻ hợp lệ.

### 8.1. Ép kiểu im lặng

~~~python
quantity = int(payload.get("quantity", 0))
~~~

Cách này có thể che giấu:

- trường bị thiếu được biến thành 0;
- chuỗi "12" được chấp nhận dù hợp đồng yêu cầu JSON integer;
- số thực 12.8 bị cắt phần thập phân;
- boolean có thể bị xem như số nguyên trong một số phép kiểm tra;
- chuỗi không hợp lệ làm phát sinh lỗi không được phân loại.

Hãy kiểm tra kiểu trước khi chuyển đổi và chỉ chuyển đổi khi hợp đồng cho phép. Nếu API chấp nhận chuỗi số, tài liệu cần nói rõ định dạng và cách xử lý khoảng trắng, dấu thập phân, dấu âm và giới hạn.

### 8.2. Mặc định che giấu trường bắt buộc

~~~python
currency = payload.get("currency", "USD")
~~~

Nếu currency là trường bắt buộc, giá trị mặc định có thể khiến dữ liệu thiếu bị hiểu nhầm thành USD. Nếu mặc định thực sự là một phần của hợp đồng, cần công bố rõ và áp dụng thống nhất. Nếu không, hãy từ chối dữ liệu thiếu.

### 8.3. Boolean từ chuỗi

Trong Python:

~~~python
bool("false")  # True
~~~

Ép kiểu trực tiếp có thể đảo ngược ý nghĩa của dữ liệu. Hãy yêu cầu boolean thật hoặc dùng parser có quy tắc chặt chẽ và được tài liệu hóa cho định dạng đầu vào.

### 8.4. Giá trị đặc biệt thay cho trạng thái rõ ràng

Không nên dùng -1 để biểu diễn không tìm thấy, 0 để biểu diễn không xác định và chuỗi rỗng để biểu diễn chưa có dữ liệu nếu những giá trị đó cũng hợp lệ trong miền.

Hãy dùng kiểu kết quả, enum hoặc trường trạng thái riêng để phân biệt:

~~~python
from dataclasses import dataclass
from enum import Enum

class LookupStatus(Enum):
    FOUND = "found"
    NOT_FOUND = "not_found"

@dataclass(frozen=True)
class StockLookup:
    status: LookupStatus
    quantity: int | None
~~~

Hợp đồng cần xác định khi nào quantity có giá trị và khi nào nó phải là None. Việc biểu diễn trạng thái rõ ràng giúp caller không phải đoán từ giá trị sentinel.

## 9. Kiểu dữ liệu phải thể hiện đơn vị và ý nghĩa

Một kiểu int không nói rằng giá trị là số lượng, số giây hay mã trạng thái. Một kiểu float không nói đó là tiền, phần trăm hay tỷ lệ.

### 9.1. Tiền tệ

Không nên chỉ truyền một số tiền:

~~~json
{
  "amount": 100
}
~~~

Hợp đồng cần xác định loại tiền và quy tắc độ chính xác:

~~~json
{
  "amount": "100.00",
  "currency": "USD"
}
~~~

Việc dùng chuỗi thập phân trong JSON có thể tránh mất chính xác khi một số runtime biểu diễn số thực nhị phân. Hợp đồng cần định nghĩa định dạng, số chữ số thập phân, cách làm tròn và mã tiền tệ hợp lệ. Không nên giả định mọi loại tiền có cùng số chữ số thập phân.

### 9.2. Thời gian

Chuỗi 11/12/26 mơ hồ giữa định dạng ngày/tháng và tháng/ngày. Dữ liệu thời gian nên dùng định dạng được thống nhất, có múi giờ khi biểu diễn một thời điểm:

~~~json
{
  "created_at": "2026-12-11T09:30:00Z"
}
~~~

Hợp đồng cũng cần phân biệt ngày lịch, thời điểm tuyệt đối và giờ địa phương. Một ngày sinh không phải timestamp; một lịch hẹn lúc 9 giờ địa phương cần biết múi giờ. Kiểu dữ liệu rõ giúp tránh chuyển đổi ngầm sai lệch.

### 9.3. Đơn vị đo

Đặt đơn vị trong tên hoặc kiểu dữ liệu:

- timeout_ms;
- distance_km;
- weight_kg;
- discount_percent;
- quantity_in_items.

Nếu nhiều đơn vị có thể xuất hiện, hãy truyền đơn vị như một phần của kiểu giá trị và kiểm tra việc chuyển đổi. Đừng để mỗi bên tự đoán.

## 10. Phiên bản và khả năng tương thích dữ liệu

Khi schema thay đổi, bên gửi và bên nhận có thể được triển khai ở các thời điểm khác nhau. Hợp đồng cần xác định cách dữ liệu cũ và mới được xử lý.

### 10.1. Thêm trường và trường không biết

Thêm một trường tùy chọn thường ít rủi ro hơn đổi ý nghĩa trường cũ, nhưng vẫn cần biết client có bỏ qua trường không biết hay từ chối payload không.

Với dữ liệu đầu vào:

- từ chối trường lạ giúp phát hiện lỗi chính tả và payload sai;
- bỏ qua trường lạ có thể giúp client cũ tương thích với server mới;
- giữ trường lạ có thể cần thiết với gateway hoặc công cụ chuyển tiếp dữ liệu.

Không có chính sách chung cho mọi hệ thống. Hãy chọn theo vai trò của bên nhận và ghi rõ trong hợp đồng.

### 10.2. Đổi kiểu hoặc ý nghĩa trường

Đổi quantity từ integer sang string, đổi đơn vị từ item sang box hoặc đổi status từ tập enum nhỏ sang giá trị tùy ý đều có thể phá caller.

Thay đổi ngữ nghĩa nguy hiểm ngay cả khi kiểu không đổi. Nếu available_quantity trước đây là số lượng sau khi trừ reservation nhưng nay là tổng số lượng vật lý, các bên tiêu thụ có thể tính sai mà không có lỗi kiểu.

Khi thay đổi không tương thích:

1. Công bố schema hoặc phiên bản mới.
2. Xác định các bên tiêu thụ và cách họ sử dụng trường cũ.
3. Hỗ trợ chuyển đổi trong một khoảng thời gian nếu cần.
4. Chuyển caller và kiểm thử theo hợp đồng mới.
5. Ngừng hỗ trợ phiên bản cũ theo lộ trình đã thông báo.

### 10.3. Phiên bản event

Thông điệp trong queue có thể tồn tại lâu hơn phiên bản triển khai của producer. Consumer cần biết cách xử lý schema cũ, schema mới và trường không biết. Có thể dùng trường schema_version, subject/version của schema registry hoặc tên event có phiên bản theo quy ước của hệ thống.

Đừng chỉ thêm version mà không định nghĩa chính sách tương thích. Hợp đồng phải nói consumer nào hỗ trợ phiên bản nào, trường nào bắt buộc và cách xử lý dữ liệu chưa hiểu.

## 11. Kiểm thử ràng buộc dữ liệu

Kiểm thử cần xác nhận cả dữ liệu hợp lệ và dữ liệu không hợp lệ. Chỉ kiểm thử một payload đúng không chứng minh ranh giới được bảo vệ.

| Loại kiểm thử | Điều cần xác nhận | Ví dụ |
|---|---|---|
| Parser/schema test | Cấu trúc, kiểu và trường bắt buộc | Từ chối thiếu SKU hoặc quantity là chuỗi |
| Value object test | Ràng buộc giá trị | PositiveQuantity từ chối 0 và số âm |
| Domain test | Bất biến phụ thuộc trạng thái | Không giữ hàng vượt lượng khả dụng |
| Contract test | Producer và consumer hiểu cùng schema | Event có đúng kiểu, phiên bản và ngữ nghĩa |
| Compatibility test | Dữ liệu phiên bản cũ được xử lý theo chính sách | Consumer đọc được event v1 trong giai đoạn chuyển đổi |
| Property-based test | Nhiều giá trị và tổ hợp biên | Với mọi quantity hợp lệ, không tạo reservation âm |
| Fuzz/robustness test | Dữ liệu bất thường không làm hệ thống hỏng ngoài dự kiến | Payload sai kiểu, trường lạ hoặc chuỗi quá dài |

Ví dụ kiểm thử parser:

~~~python
import pytest

def test_reserve_payload_rejects_string_quantity():
    payload = {
        "sku": "BOOK-01",
        "quantity": "12",
        "request_id": "req-1",
    }

    with pytest.raises(InvalidPayloadError):
        parse_reserve_stock(payload)

def test_reserve_payload_rejects_boolean_quantity():
    payload = {
        "sku": "BOOK-01",
        "quantity": True,
        "request_id": "req-1",
    }

    with pytest.raises(InvalidPayloadError):
        parse_reserve_stock(payload)
~~~

Ví dụ này xác nhận parser không âm thầm chấp nhận chuỗi số hoặc boolean như số lượng. Trong dự án thực tế, hãy kiểm thử cả trường thiếu, null, giá trị biên, trường lạ và dữ liệu phiên bản cũ.

### 11.1. Kiểm thử quan hệ giữa trường

Với một kiểu như TimeRange, kiểm thử cần bao gồm:

- thời điểm bắt đầu trước thời điểm kết thúc;
- hai thời điểm bằng nhau;
- thời điểm kết thúc sớm hơn;
- thiếu múi giờ;
- hai giá trị có múi giờ khác nhau nhưng biểu diễn cùng một thời điểm.

Kiểm thử quan hệ giúp phát hiện các tổ hợp dữ liệu mà kiểm tra từng trường riêng rẽ không bắt được.

### 11.2. Kiểm thử hợp đồng giữa các bên

Nếu Inventory công bố schema ReserveStockCommand, Checkout nên có kiểm thử xác nhận payload nó gửi phù hợp schema. Inventory cũng cần kiểm thử rằng parser và triển khai tuân thủ schema công bố.

Contract test đặc biệt hữu ích khi hai thành phần được phát triển hoặc triển khai độc lập. Nó phát hiện sự lệch nhau giữa tài liệu, producer và consumer trước khi lỗi xuất hiện trong môi trường chạy.

## 12. Tránh lạm dụng kiểu và schema

Làm rõ kiểu dữ liệu không có nghĩa tạo một lớp cho mọi dictionary hoặc kiểm tra lại mọi trường ở mọi tầng.

### 12.1. Khi dictionary vẫn phù hợp

Dictionary hoặc map có thể phù hợp khi:

- tập khóa thực sự mở và do người dùng định nghĩa;
- dữ liệu là metadata hoặc extension không ảnh hưởng đến bất biến lõi;
- chương trình đang thao tác một cấu trúc tạm thời nội bộ;
- schema thay đổi linh hoạt theo một hợp đồng plugin đã được xác định.

Ngay cả khi phần nội dung linh hoạt, hãy giữ envelope có kiểu rõ:

~~~python
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class PluginEvent:
    event_type: str
    schema_version: int
    plugin_id: str
    attributes: dict[str, Any]
~~~

Trong ví dụ này, attributes có thể mở rộng, nhưng event_type, schema_version và plugin_id vẫn có hợp đồng cụ thể. Mỗi loại event cần parser hoặc schema riêng nếu attributes có cấu trúc đã biết.

### 12.2. Tránh lặp kiểm tra không cần thiết

Nếu parser đã tạo một kiểu bất biến và constructor bảo vệ các ràng buộc cơ bản, không cần lặp lại cùng kiểm tra ở mọi hàm. Hãy đặt kiểm tra gần ranh giới hoặc trạng thái mà nó bảo vệ.

Tuy nhiên, dữ liệu lấy từ database cũ hoặc cache có thể đã được ghi trước khi quy tắc mới xuất hiện. Khi đọc dữ liệu lưu trữ, cần cân nhắc validation hoặc migration để không giả định mọi bản ghi đều hợp lệ chỉ vì chúng nằm trong database.

### 12.3. Không dùng kiểu tĩnh để giả vờ dữ liệu đã hợp lệ

Ép một giá trị sang kiểu bằng cast hoặc annotation không xác thực nó. Ví dụ, cast(ReserveStockCommand, payload) trong Python chỉ hướng dẫn type checker; nó không tạo đối tượng hoặc kiểm tra trường.

Hãy dùng parser thực sự để chuyển dữ liệu thô thành kiểu miền. Việc chuyển đổi phải có thể thất bại rõ ràng khi dữ liệu không hợp lệ.

## 13. Quy trình thiết kế hợp đồng dữ liệu có kiểu rõ ràng

Khi tạo API hoặc thay đổi dữ liệu giữa các thành phần, hãy thực hiện:

1. **Liệt kê dữ liệu:** xác định trường, kiểu, đơn vị, ý nghĩa và nguồn gửi.
2. **Phân biệt trạng thái:** trường bắt buộc, tùy chọn, nullable, mặc định và trường chỉ đọc.
3. **Xác định ràng buộc:** giới hạn giá trị, định dạng, quan hệ giữa trường và điều kiện theo trạng thái.
4. **Chọn biểu diễn:** kiểu cụ thể, command, DTO, value object, enum hoặc schema.
5. **Xác thực ranh giới:** parse dữ liệu chưa tin cậy trước khi chuyển vào logic miền.
6. **Bảo vệ bất biến:** thành phần sở hữu kiểm tra các quy tắc phụ thuộc trạng thái và dữ liệu hiện tại.
7. **Định nghĩa lỗi:** phân biệt dữ liệu sai, vi phạm nghiệp vụ, xung đột và lỗi hạ tầng.
8. **Quản lý phiên bản:** quy định trường lạ, trường mới và thay đổi không tương thích.
9. **Kiểm thử:** kiểm tra payload hợp lệ, không hợp lệ, giá trị biên và tương tác giữa producer/consumer.

Không phải ràng buộc nào cũng nên nằm trong một schema duy nhất. Schema mô tả cấu trúc và định dạng; domain bảo vệ ý nghĩa và bất biến; lớp lưu trữ bảo vệ tính nhất quán khi ghi. Hãy đặt mỗi quy tắc ở nơi có đủ thông tin và quyền để thực thi nó.

## 14. Checklist review

Trước khi chấp nhận một API hoặc luồng dữ liệu, hãy hỏi:

- [ ] Cấu trúc dữ liệu có được mô tả bằng kiểu hoặc schema rõ ràng không?
- [ ] Trường bắt buộc, tùy chọn, nullable và mặc định có phân biệt không?
- [ ] Kiểu dữ liệu có phản ánh đúng ý nghĩa và đơn vị không?
- [ ] Giá trị đặc biệt và trạng thái có được biểu diễn tường minh không?
- [ ] Ràng buộc giữa nhiều trường có được kiểm tra không?
- [ ] Dữ liệu bên ngoài có được xác thực ở ranh giới runtime không?
- [ ] Kiểu tĩnh có bị nhầm với xác thực runtime không?
- [ ] Caller có đang ép kiểu hoặc tự diễn giải payload theo cách riêng không?
- [ ] Thành phần sở hữu có bảo vệ bất biến phụ thuộc trạng thái không?
- [ ] Schema và phiên bản có chính sách tương thích rõ ràng không?
- [ ] Kiểm thử có bao gồm dữ liệu sai kiểu, thiếu trường và giá trị biên không?
- [ ] Producer và consumer có kiểm thử hợp đồng chung không?

## 15. Ghi nhớ

- Dữ liệu không có kiểu rõ ràng thường che giấu cấu trúc, kiểu, đơn vị, trạng thái và quan hệ giữa các trường.
- Kiểu dữ liệu, schema và ràng buộc nghiệp vụ là các lớp khác nhau của hợp đồng.
- Type annotation và interface tĩnh hỗ trợ phát triển nhưng không tự xác thực dữ liệu nhận lúc chạy.
- Parser tại ranh giới chuyển dữ liệu thô thành kiểu đã xác thực; thành phần sở hữu tiếp tục bảo vệ bất biến nghiệp vụ.
- Value Object, enum, command và kiểu phân biệt theo trạng thái giúp hạn chế các tổ hợp dữ liệu mơ hồ.
- Phân biệt trường thiếu, null và giá trị rỗng; không dùng ép kiểu hoặc mặc định để che giấu dữ liệu sai.
- Schema version và contract test giúp producer, consumer tiến hóa mà vẫn hiểu dữ liệu theo cùng một hợp đồng.

Khi ràng buộc dữ liệu được thể hiện rõ và kiểm tra ở đúng ranh giới, các thành phần có thể cộng tác dựa trên một hợp đồng đáng tin cậy. Thay đổi cấu trúc hoặc cách triển khai khi đó ít có khả năng tạo ra lỗi chỉ xuất hiện ở thời điểm chạy.
