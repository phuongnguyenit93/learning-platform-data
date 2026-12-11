# Thể hiện rõ quyền sở hữu và khả năng sửa đổi dữ liệu

Trong một hệ thống có nhiều thành phần cộng tác, câu hỏi quan trọng không chỉ là dữ liệu đang nằm ở đâu mà còn là **ai chịu trách nhiệm về ý nghĩa, tính hợp lệ và việc thay đổi dữ liệu đó**. Nếu nhiều module cùng ghi một bản ghi hoặc tự áp dụng quy tắc riêng, trạng thái có thể mâu thuẫn và một thay đổi nhỏ dễ lan đến nhiều nơi.

Thiết kế liên kết lỏng cần ranh giới dữ liệu rõ ràng. Thành phần sở hữu dữ liệu phải kiểm soát các quy tắc và thao tác làm thay đổi dữ liệu; các thành phần khác sử dụng hợp đồng được công bố để đọc hoặc yêu cầu thay đổi. Hợp đồng cần cho biết ai sở hữu dữ liệu, bên sử dụng được đọc gì, được yêu cầu sửa gì, điều kiện nào phải thỏa mãn và cách xử lý khi dữ liệu thay đổi đồng thời.

Bài học này giải thích cách thể hiện quyền sở hữu dữ liệu và khả năng sửa đổi trong API, cách bảo vệ bất biến, chọn thao tác đọc/ghi, xử lý cập nhật một phần và xung đột đồng thời, cũng như kiểm thử để các thành phần không vô tình giành quyền sở hữu dữ liệu của nhau.

## 1. Quyền sở hữu dữ liệu là gì?

Quyền sở hữu dữ liệu (data ownership) là trách nhiệm xác định và duy trì ý nghĩa, tính hợp lệ, vòng đời và các quy tắc thay đổi của một nhóm dữ liệu. Thành phần sở hữu chịu trách nhiệm:

- xác định dữ liệu biểu diễn khái niệm gì và có ý nghĩa ra sao;
- đặt ra các điều kiện hợp lệ và bất biến phải luôn được giữ;
- quyết định thao tác nào được phép tạo, sửa, xóa hoặc chuyển trạng thái;
- kiểm soát cách ghi dữ liệu và phối hợp các thay đổi liên quan;
- công bố cách các thành phần khác truy cập dữ liệu;
- xử lý các trường hợp xung đột, dữ liệu không hợp lệ và thay đổi hợp đồng;
- quản lý lịch sử, kiểm toán, lưu trữ và vòng đời khi các yêu cầu đó thuộc trách nhiệm của miền.

Quyền sở hữu không chỉ là quyền tạo bảng hoặc quyền truy cập một cơ sở dữ liệu. Một module có thể sở hữu quy tắc của dữ liệu dù nhiều module dùng chung một database vật lý. Ngược lại, việc một module có thể chạy câu SQL lên bảng của module khác không có nghĩa nó có quyền sở hữu dữ liệu đó.

### 1.1. Chủ sở hữu và bên tiêu thụ

Trong một ranh giới cộng tác, hãy phân biệt:

- **Chủ sở hữu (owner):** định nghĩa ý nghĩa, kiểm tra tính hợp lệ và quyết định cách thay đổi dữ liệu.
- **Bên tiêu thụ (consumer):** đọc dữ liệu hoặc gửi yêu cầu thay đổi theo hợp đồng của chủ sở hữu.
- **Bản chiếu (projection/read model):** bản dữ liệu được sao chép hoặc biến đổi để phục vụ truy vấn của bên tiêu thụ; bản này không thay thế nguồn có thẩm quyền.

Ví dụ, Inventory sở hữu số lượng tồn kho và các lượt giữ chỗ. Checkout cần biết một SKU có thể được giữ chỗ hay không. Checkout có thể lưu mã giữ chỗ hoặc một bản tóm tắt để phục vụ quy trình đơn hàng, nhưng không vì thế mà trở thành chủ sở hữu số lượng tồn kho.

Một thành phần có thể sở hữu dữ liệu riêng của mình và đồng thời tiêu thụ dữ liệu của nhiều thành phần khác. Quyền sở hữu được xác định theo từng khái niệm hoặc nhóm dữ liệu, không theo toàn bộ ứng dụng.

### 1.2. Nguồn dữ liệu có thẩm quyền

Với mỗi sự kiện hoặc sự thật nghiệp vụ, cần biết nơi nào là nguồn có thẩm quyền (authoritative source). Ví dụ:

| Khái niệm | Chủ sở hữu có thẩm quyền | Thành phần khác có thể giữ |
|---|---|---|
| Số lượng có thể bán | Inventory | Bản chiếu để hiển thị hoặc tìm kiếm |
| Trạng thái đơn hàng | Order/Checkout | Bản tóm tắt cho báo cáo |
| Kết quả thu tiền | Payment | Thông tin thanh toán liên quan trong đơn hàng |
| Địa chỉ giao hàng đã xác nhận | Order hoặc Shipping theo mô hình nghiệp vụ | Bản sao phục vụ vận chuyển |

Nếu cùng một sự thật có nhiều nơi được phép sửa độc lập, hệ thống cần quy tắc giải quyết xung đột và xác định phiên bản nào có thẩm quyền. Nếu không, người đọc khó biết dữ liệu nào đúng.

Sao chép dữ liệu không tự động là sai. Bản sao có thể giúp truy vấn nhanh, giảm phụ thuộc đồng bộ hoặc hỗ trợ báo cáo. Điều cần rõ là bản sao đó được cập nhật bằng cách nào, có thể trễ bao lâu và ai được phép thay đổi nguồn gốc.

## 2. Quyền đọc và quyền sửa là hai hợp đồng khác nhau

Một API đọc dữ liệu và một API thay đổi dữ liệu có mục đích cùng rủi ro khác nhau. Không nên suy ra rằng một thành phần có thể đọc dữ liệu thì nó cũng được phép sửa mọi trường.

### 2.1. Quyền đọc

Bên tiêu thụ thường cần một phần dữ liệu để thực hiện công việc. API đọc nên cung cấp mô hình phù hợp với nhu cầu đó, chẳng hạn:

~~~http
GET /v1/inventory/items/BOOK-01/availability
~~~

Phản hồi có thể là:

~~~json
{
  "sku": "BOOK-01",
  "available_to_sell": 12,
  "unit": "item",
  "as_of": "2026-12-11T09:30:00Z"
}
~~~

Hợp đồng nên định nghĩa:

- ý nghĩa của available_to_sell và đơn vị đo;
- thời điểm dữ liệu được tính hoặc cập nhật;
- dữ liệu có thể trễ hay không;
- trường nào có thể vắng mặt và cách hiểu giá trị thiếu;
- phạm vi dữ liệu mà caller được phép xem;
- cách phân trang, lọc và sắp xếp nếu API trả tập dữ liệu.

Nếu dữ liệu là bản chiếu hoặc được cập nhật bất đồng bộ, phản hồi nên giúp caller hiểu độ mới của dữ liệu. Một con số khả dụng tại thời điểm đọc không nhất thiết bảo đảm rằng hàng vẫn còn khi caller gửi yêu cầu giữ chỗ.

### 2.2. Quyền sửa

Thay đổi dữ liệu nên được biểu đạt bằng thao tác có ý nghĩa và do chủ sở hữu thực hiện. Ví dụ:

~~~http
POST /v1/inventory/reservations
Content-Type: application/json

{
  "sku": "BOOK-01",
  "quantity": 2,
  "request_id": "checkout-739"
}
~~~

Inventory tự kiểm tra lượng khả dụng, tạo giữ chỗ và trả kết quả:

~~~json
{
  "status": "reserved",
  "reservation_id": "res-581",
  "expires_at": "2026-12-11T09:45:00Z"
}
~~~

Checkout yêu cầu một hành vi; nó không tự đọc rồi ghi trực tiếp các trường tồn kho. Inventory giữ quyền kiểm soát bất biến như số lượng không âm, không giữ vượt lượng khả dụng và một yêu cầu không tạo ra nhiều lượt giữ chỗ ngoài ý muốn.

### 2.3. Không công bố quyền ghi rộng hơn nhu cầu

Một API kiểu:

~~~http
PUT /v1/inventory/items/BOOK-01
~~~

với payload cho phép sửa mọi trường có thể vô tình trao quyền quá rộng:

~~~json
{
  "sku": "BOOK-01",
  "on_hand_quantity": 1000,
  "reserved_quantity": 0,
  "available_to_sell": 1000,
  "warehouse_id": "WH-9",
  "status": "active"
}
~~~

Một bên tiêu thụ có thể vô tình ghi đè trường mà nó không sở hữu hoặc không hiểu quy tắc. Thay vì nhận một bản ghi lưu trữ đầy đủ, API nên cung cấp các thao tác có mục đích rõ, chẳng hạn nhận hàng, điều chỉnh tồn kho theo quyền được cấp, giữ chỗ và giải phóng giữ chỗ.

Hợp đồng càng rõ về quyền sửa, càng dễ bảo vệ các bất biến và đánh giá tác động của thay đổi.

## 3. Biểu đạt thay đổi bằng thao tác nghiệp vụ

API có thể cho phép caller gửi dữ liệu mới, nhưng không phải mọi thay đổi đều nên được biểu diễn như việc ghi đè một bản ghi.

### 3.1. Command mô tả ý định

Một command thể hiện điều caller muốn hệ thống thực hiện:

- ReserveStock;
- ReleaseReservation;
- ReceiveStock;
- AdjustInventory;
- ConfirmOrder;
- CancelOrder.

Command mô tả ý định và các dữ liệu cần để chủ sở hữu quyết định có thể thực hiện hay không. Chủ sở hữu kiểm tra điều kiện hiện tại và áp dụng thay đổi.

Ví dụ:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class ReserveStock:
    sku: str
    quantity: int
    request_id: str

class InventoryService:
    def reserve(self, command: ReserveStock):
        if command.quantity <= 0:
            raise InvalidQuantityError()

        available = self._stock.get_available(command.sku)
        if available < command.quantity:
            return ReservationRejected("insufficient_stock")

        return self._stock.create_reservation(
            sku=command.sku,
            quantity=command.quantity,
            request_id=command.request_id,
        )
~~~

Ví dụ chỉ minh họa vị trí kiểm tra và điều phối; việc đọc, kiểm tra và tạo giữ chỗ trong môi trường đồng thời phải được thực hiện nguyên tử hoặc có cơ chế bảo vệ tương đương. Không thể dựa vào một lần đọc trước đó để bảo đảm rằng dữ liệu vẫn còn nguyên khi ghi.

### 3.2. Query chỉ đọc

Query yêu cầu dữ liệu mà không có ý định thay đổi trạng thái nghiệp vụ:

~~~python
@dataclass(frozen=True)
class GetAvailability:
    sku: str

def get_availability(query: GetAvailability):
    return inventory_read_model.find_availability(query.sku)
~~~

Tách ý định đọc và ghi giúp hợp đồng rõ hơn, dễ phân quyền và dễ kiểm thử. Một query có thể dùng read model tối ưu cho tìm kiếm; command phải đi qua chủ sở hữu có thẩm quyền để thay đổi dữ liệu.

### 3.3. Vì sao không nên để caller tự sửa trạng thái?

Giả sử Checkout thực hiện:

~~~python
stock = inventory_repository.get(sku)
stock.available_to_sell -= quantity
inventory_repository.save(stock)
~~~

Checkout đã nhận trách nhiệm áp dụng quy tắc tồn kho. Nếu một luồng khác cũng làm tương tự, hai nơi có thể:

- dùng cách tính khác nhau;
- quên kiểm tra số lượng âm;
- bỏ qua quy tắc giữ chỗ hết hạn;
- không ghi nhận lịch sử điều chỉnh;
- ghi đè thay đổi đồng thời;
- thay đổi schema khiến nhiều caller phải sửa.

Hãy để Inventory cung cấp thao tác có ý nghĩa:

~~~python
inventory.reserve(sku, quantity, request_id)
~~~

API thao tác nghiệp vụ bảo vệ quyền sở hữu và giữ quy tắc tại một nơi. Caller không cần biết các bước lưu trữ nội bộ.

## 4. Bảo vệ dữ liệu bằng encapsulation và bất biến

Encapsulation (đóng gói) giữ trạng thái bên trong thành phần sở hữu và chỉ cho phép thay đổi qua các thao tác được kiểm soát. Bất biến (invariant) là điều kiện phải luôn đúng đối với trạng thái hợp lệ.

Ví dụ về bất biến tồn kho:

- số lượng vật lý không âm;
- số lượng đã giữ không vượt số lượng có thể giữ;
- một reservation chỉ được giải phóng hoặc xác nhận theo trạng thái hợp lệ;
- một request_id không tạo nhiều lượt giữ chỗ cho cùng một ý định;
- một điều chỉnh tồn kho phải có lý do hoặc quyền phù hợp nếu nghiệp vụ yêu cầu.

Một mô hình miền có thể đóng gói trạng thái:

~~~python
class Stock:
    def __init__(self, sku, on_hand, reserved):
        if on_hand < 0 or reserved < 0 or reserved > on_hand:
            raise InvalidStockState()
        self._sku = sku
        self._on_hand = on_hand
        self._reserved = reserved

    @property
    def available_to_sell(self):
        return self._on_hand - self._reserved

    def reserve(self, quantity):
        if quantity <= 0:
            raise InvalidQuantityError()
        if quantity > self.available_to_sell:
            raise InsufficientStockError()
        self._reserved += quantity
~~~

Caller yêu cầu đối tượng thực hiện reserve thay vì sửa trực tiếp _reserved. Quy tắc kiểm tra được giữ gần trạng thái mà nó bảo vệ.

Đóng gói trong một đối tượng là chưa đủ nếu các caller vẫn có thể cập nhật trực tiếp bảng lưu trữ hoặc gọi một endpoint ghi rộng. Ranh giới dữ liệu cần được bảo vệ ở cả API, quyền truy cập và hạ tầng.

### 4.1. Aggregate và ranh giới nhất quán

Trong Domain-Driven Design, aggregate là một nhóm đối tượng miền được quản lý qua một aggregate root. Root kiểm soát các thay đổi để bảo vệ bất biến bên trong ranh giới nhất quán.

Ví dụ, Order có thể quản lý các dòng hàng và trạng thái đơn. Caller yêu cầu Order thêm dòng hàng hoặc xác nhận đơn qua root; caller không tự sửa từng trường bên trong rồi mong các quy tắc tự được giữ.

Aggregate không đồng nghĩa với một bảng hoặc một thư mục. Nó xác định phạm vi mà các bất biến cần được bảo vệ nhất quán. Ranh giới aggregate quá lớn có thể làm cập nhật nặng và cạnh tranh cao; quá nhỏ có thể khiến quy tắc liên quan bị phân tán.

Không phải mọi hệ thống cần áp dụng đầy đủ DDD. Tuy nhiên, ý tưởng xác định ai được phép thay đổi một nhóm trạng thái và nơi bảo vệ bất biến rất hữu ích cho mọi API cộng tác.

## 5. Thể hiện rõ trường nào được phép sửa

Một hợp đồng sửa dữ liệu cần nêu rõ phạm vi thay đổi. Đừng dựa vào việc caller “biết” trường nào nên được gửi.

### 5.1. Tách trường được quản lý và trường chỉ đọc

Một tài nguyên có thể chứa:

| Trường | Chủ sở hữu | Khả năng sửa của caller thông thường |
|---|---|---|
| sku | Catalog hoặc Inventory | Không đổi sau khi tạo |
| on_hand_quantity | Inventory | Chỉ qua thao tác nhận hoặc điều chỉnh hàng |
| reserved_quantity | Inventory | Chỉ qua giữ chỗ hoặc giải phóng |
| available_to_sell | Inventory | Chỉ đọc, được tính từ trạng thái sở hữu |
| display_name | Catalog | Qua API cập nhật thông tin catalog |
| created_at | Thành phần tạo tài nguyên | Chỉ đọc |
| version | Chủ sở hữu tài nguyên | Chỉ đọc, dùng kiểm soát đồng thời |

Phân loại trường giúp tránh mass assignment, tức việc ánh xạ toàn bộ payload vào đối tượng hoặc entity mà không kiểm soát trường được phép sửa.

Ví dụ không an toàn:

~~~python
def update_stock(payload):
    stock = repository.get(payload["sku"])
    for field, value in payload.items():
        setattr(stock, field, value)
    repository.save(stock)
~~~

Caller có thể gửi thêm trường như reserved, status hoặc version để sửa dữ liệu không được phép. Hãy chọn trường được chấp nhận rõ ràng và thực hiện kiểm tra quyền tại chủ sở hữu.

### 5.2. Command chuyên biệt cho từng ý định

Thay vì một endpoint update cho mọi trường:

~~~http
PATCH /v1/inventory/items/BOOK-01
~~~

có thể dùng các thao tác:

~~~http
POST /v1/inventory/items/BOOK-01/receipts
POST /v1/inventory/items/BOOK-01/adjustments
POST /v1/inventory/reservations
POST /v1/inventory/reservations/res-581/releases
~~~

Mỗi thao tác có thể yêu cầu dữ liệu và quyền khác nhau. Ví dụ, nhận hàng có thể cần số chứng từ, số lượng và kho; điều chỉnh có thể cần lý do, người thực hiện và quyền đặc biệt; giữ chỗ cần request_id và số lượng dương.

API chuyên biệt giúp thể hiện ý nghĩa và kiểm tra quyền rõ hơn. Nếu một endpoint PATCH vẫn phù hợp cho cập nhật hồ sơ đơn giản, cần định nghĩa chính xác các trường được phép sửa và tác động của từng trường.

### 5.3. Phân biệt PUT và PATCH

Trong HTTP, PUT thường được dùng để thay thế biểu diễn của tài nguyên theo hợp đồng; PATCH dùng để áp dụng một phần thay đổi. Cách dùng cụ thể cần được mô tả nhất quán:

- PUT phải làm rõ caller gửi toàn bộ biểu diễn nào và trường thiếu có ý nghĩa gì.
- PATCH phải làm rõ cách biểu diễn thao tác, trường được phép thay đổi và sự khác nhau giữa bỏ qua trường, đặt trường thành null và đặt giá trị rỗng.
- Cả hai phải kiểm tra quyền, bất biến và phiên bản nếu có kiểm soát đồng thời.

Ví dụ PATCH:

~~~json
{
  "display_name": "Nguyen An"
}
~~~

Nếu trường email bị bỏ qua, hợp đồng có thể quy định email giữ nguyên. Nếu trường email được gửi với null, hợp đồng phải nói rõ đó là xóa email hay không hợp lệ. Nếu caller gửi một trường không được phép sửa, API nên từ chối hoặc xử lý theo quy tắc đã công bố, không âm thầm ghi nó vào entity.

## 6. Kiểm soát thay đổi đồng thời

Khi nhiều caller cùng đọc và sửa một tài nguyên, quyền sở hữu dữ liệu vẫn cần một chính sách để xử lý xung đột. Nếu không, một cập nhật có thể ghi đè cập nhật khác.

### 6.1. Vấn đề lost update

Giả sử số lượng tồn kho là 10:

1. Caller A đọc giá trị 10.
2. Caller B cũng đọc giá trị 10.
3. A nhận thêm 3 và ghi 13.
4. B nhận thêm 2 nhưng ghi 12 dựa trên giá trị cũ.

Kết quả cuối cùng là 12, trong khi đúng ra phải là 15. Cập nhật của A đã bị mất.

Việc đọc rồi ghi toàn bộ đối tượng là rủi ro nếu không có transaction, khóa hoặc cơ chế kiểm soát phiên bản. Chủ sở hữu dữ liệu cần chọn cách bảo vệ phù hợp.

### 6.2. Optimistic concurrency với version

Một cách phổ biến là lưu số phiên bản tăng sau mỗi lần cập nhật. Caller đọc tài nguyên kèm version:

~~~json
{
  "sku": "BOOK-01",
  "available_to_sell": 12,
  "version": 8
}
~~~

Khi gửi thay đổi, caller cung cấp phiên bản đã đọc:

~~~http
PATCH /v1/catalog/items/BOOK-01
If-Match: "8"
Content-Type: application/json

{
  "display_name": "Software Design"
}
~~~

Chủ sở hữu chỉ cập nhật nếu phiên bản hiện tại vẫn là 8. Nếu một caller khác đã cập nhật lên phiên bản 9, yêu cầu cũ bị từ chối với phản hồi xung đột phù hợp, chẳng hạn HTTP 412 khi dùng điều kiện If-Match.

Trong cơ sở dữ liệu, việc kiểm tra version và cập nhật phải nằm trong một thao tác nguyên tử:

~~~sql
UPDATE catalog_item
SET display_name = :name,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version;
~~~

Nếu số dòng được cập nhật bằng 0, dữ liệu có thể đã bị thay đổi hoặc không còn tồn tại; API cần xác định cách phân biệt và phản hồi theo hợp đồng.

### 6.3. Pessimistic locking và transaction

Với thao tác cần bảo đảm nhất quán mạnh trong một vùng dữ liệu, có thể dùng transaction và khóa phù hợp. Ví dụ, thao tác giữ chỗ cần kiểm tra lượng khả dụng và tăng số lượng đã giữ trong cùng một transaction hoặc một cơ chế nguyên tử tương đương.

Khóa có thể làm giảm khả năng xử lý đồng thời và tăng nguy cơ deadlock nếu giữ quá lâu. Chỉ nên khóa phạm vi cần thiết, theo thứ tự nhất quán và với thời gian ngắn.

### 6.4. Chọn chính sách theo loại dữ liệu

Không phải mọi dữ liệu đều cần cùng một chiến lược:

| Dữ liệu hoặc thao tác | Chính sách có thể phù hợp |
|---|---|
| Hồ sơ có nhiều người cùng chỉnh sửa | Version/ETag và phản hồi xung đột |
| Giữ chỗ tồn kho | Transaction hoặc cập nhật nguyên tử để bảo vệ số lượng |
| Bản nháp chỉ có một người sửa | Có thể dùng last-write-wins nếu nghiệp vụ chấp nhận |
| Bộ đếm sự kiện | Phép tăng nguyên tử hoặc bộ xử lý tuần tự |
| Read model cập nhật từ sự kiện | Chấp nhận eventual consistency và theo dõi độ trễ |

Last-write-wins không phải giải pháp mặc định. Chỉ dùng khi mất một cập nhật cũ là chấp nhận được theo nghiệp vụ. Với dữ liệu tài chính, tồn kho hoặc trạng thái quan trọng, cần chính sách rõ hơn.

## 7. Quyền sửa và bảo mật dữ liệu

Quyền sở hữu trong kiến trúc và quyền truy cập của người dùng liên quan nhưng không giống nhau. Chủ sở hữu dữ liệu xác định quy tắc hệ thống; chính sách authorization xác định chủ thể nào được thực hiện thao tác nào trên dữ liệu cụ thể.

API sửa dữ liệu nên kiểm tra:

- người gọi có danh tính hợp lệ không;
- người gọi có quyền thực hiện thao tác này không;
- người gọi có quyền trên đúng tài nguyên hoặc tenant không;
- các trường được gửi có nằm trong phạm vi được phép sửa không;
- dữ liệu có đáp ứng quy tắc nghiệp vụ và bất biến không;
- thao tác có cần audit trail hoặc lý do thay đổi không.

Không nên tin một trường như owner_id, tenant_id, role hoặc approved do client gửi lên nếu đó là dữ liệu do hệ thống quản lý. Giá trị cần được lấy từ danh tính đã xác thực hoặc xác minh theo chính sách của chủ sở hữu.

Ví dụ, một API cập nhật hồ sơ không nên cho phép caller tự đặt:

~~~json
{
  "display_name": "An",
  "role": "administrator",
  "tenant_id": "another-company",
  "email_verified": true
}
~~~

Chủ sở hữu cần tách các thao tác thay đổi hồ sơ thông thường khỏi các thao tác quản trị hoặc xác minh. Việc dùng DTO riêng cho từng command giúp giới hạn trường hợp lệ và tránh mass assignment.

## 8. Khi cần chia sẻ dữ liệu giữa nhiều thành phần

Một hệ thống thường cần cùng một thông tin cho nhiều mục đích. Điều này không có nghĩa các thành phần phải cùng sửa một bản ghi.

### 8.1. Đọc qua API của chủ sở hữu

Cách đơn giản là bên tiêu thụ gọi API đọc do chủ sở hữu công bố. Cách này có thể cung cấp dữ liệu mới nhất theo bảo đảm của API, nhưng tạo phụ thuộc về thời gian và khả năng sẵn sàng nếu gọi đồng bộ.

Phù hợp khi:

- cần dữ liệu mới tại thời điểm thao tác;
- số lượng lời gọi và độ trễ chấp nhận được;
- bên tiêu thụ cần kết quả có thẩm quyền trước khi quyết định.

### 8.2. Dùng sự kiện và read model

Chủ sở hữu có thể phát sự kiện sau khi thay đổi thành công:

~~~json
{
  "event_id": "evt-882",
  "event_type": "InventoryReservationCreated",
  "occurred_at": "2026-12-11T09:32:00Z",
  "reservation_id": "res-581",
  "sku": "BOOK-01",
  "quantity": 2
}
~~~

Bên tiêu thụ cập nhật bản chiếu riêng để phục vụ tìm kiếm, báo cáo hoặc hiển thị. Bản chiếu có thể trễ so với nguồn có thẩm quyền; nó không nên được dùng để tự quyết định thao tác cần xác nhận đồng thời như giữ chỗ hàng.

Hợp đồng sự kiện cần làm rõ:

- sự kiện biểu thị điều gì đã xảy ra;
- ai phát và ai sở hữu schema;
- định danh và thứ tự sự kiện;
- phiên bản schema;
- khả năng giao trùng, giao trễ hoặc sai thứ tự;
- cách bên tiêu thụ xử lý khi không nhận được hoặc xử lý thất bại.

### 8.3. Bản sao không trở thành nguồn có thẩm quyền thứ hai

Một báo cáo có thể lưu bản sao dữ liệu đơn hàng để tổng hợp. Nhưng nếu người dùng sửa bản sao trong báo cáo, thay đổi đó cần được gửi về thành phần sở hữu đơn hàng qua command hoặc API. Báo cáo không nên tự ghi ngược vào database của Checkout.

Nếu một thành phần cần duy trì dữ liệu riêng cho mục đích của mình, hãy phân biệt dữ liệu gốc với dữ liệu dẫn xuất. Ví dụ, Payment có thể lưu mã đơn hàng để liên kết giao dịch, nhưng trạng thái đơn hàng có thẩm quyền vẫn thuộc Order.

## 9. Thể hiện quyền sở hữu trong hợp đồng API

Một hợp đồng API về dữ liệu nên trả lời các câu hỏi sau:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Chủ sở hữu | Thành phần nào là nguồn có thẩm quyền của dữ liệu? |
| Phạm vi | Tài nguyên hoặc khái niệm nào thuộc hợp đồng? |
| Quyền đọc | Ai được đọc trường nào, theo điều kiện nào? |
| Quyền sửa | Ai được yêu cầu thay đổi và thao tác nào được phép? |
| Bất biến | Điều kiện nào phải đúng trước và sau thao tác? |
| Trường được quản lý | Trường nào chỉ đọc, trường nào caller có thể cập nhật? |
| Đồng thời | Version, ETag, transaction hoặc chính sách xung đột nào được dùng? |
| Kết quả | Thành công, từ chối, xung đột và lỗi tạm thời được biểu đạt ra sao? |
| Tác dụng phụ | Có sự kiện, thông báo hoặc cập nhật liên quan nào được phát không? |
| Độ mới | Dữ liệu trả về là nguồn hiện tại hay read model có độ trễ? |
| Kiểm toán | Có cần ghi ai thay đổi, khi nào và vì lý do gì không? |
| Tương thích | Trường và thao tác sẽ được thay đổi theo lộ trình nào? |

Ví dụ mô tả hợp đồng giữ chỗ:

~~~text
Chủ sở hữu:
    Inventory là nguồn có thẩm quyền của số lượng và reservation.

Thao tác:
    reserve(sku, quantity, request_id)

Quyền:
    Checkout được yêu cầu giữ chỗ qua API.
    Checkout không được ghi trực tiếp dữ liệu stock hoặc reservation.

Điều kiện:
    quantity là số nguyên dương.
    SKU phải tồn tại và còn đủ lượng khả dụng.

Bảo đảm:
    Việc kiểm tra và giữ chỗ được thực hiện nguyên tử.
    Cùng request_id và cùng nội dung không tạo thêm lượt giữ chỗ.
    Mọi thay đổi thành công đều được phản ánh vào trạng thái Inventory.

Kết quả:
    RESERVED, INSUFFICIENT_STOCK hoặc UNKNOWN_SKU.
    Khi RESERVED, trả reservation_id và thời điểm hết hạn.

Đồng thời:
    Timeout không khẳng định yêu cầu thất bại.
    Caller truy vấn theo request_id trước khi gửi một ý định mới.
~~~

Hợp đồng này cho cả bên sử dụng và bên cung cấp biết ai có quyền thay đổi, điều gì được bảo đảm và cách xử lý khi kết quả chưa rõ.

## 10. Quản lý thay đổi schema và hợp đồng dữ liệu

Quyền sở hữu dữ liệu bao gồm trách nhiệm quản lý thay đổi. Khi schema hoặc ý nghĩa trường thay đổi, cần đánh giá tác động đến tất cả bên tiêu thụ.

### 10.1. Thêm trường

Thêm một trường tùy chọn thường có thể tương thích nếu:

- bên tiêu thụ cũ bỏ qua trường chưa biết;
- trường mới có ý nghĩa rõ và không làm thay đổi cách hiểu trường cũ;
- không yêu cầu caller cũ phải gửi trường mới để thao tác cũ hoạt động;
- mặc định và trường hợp thiếu được định nghĩa.

Không nên giả định mọi client đều bỏ qua trường lạ; cần biết quy tắc của giao thức và bộ giải mã đang dùng.

### 10.2. Đổi tên hoặc xóa trường

Đổi tên hoặc xóa trường có thể phá vỡ caller. Có thể chuyển đổi theo từng bước:

1. Bổ sung trường mới và công bố ý nghĩa.
2. Tạm thời hỗ trợ trường cũ trong giai đoạn chuyển đổi.
3. Chuyển các caller sang trường mới.
4. Theo dõi việc sử dụng trường cũ nếu có thể.
5. Ngừng hỗ trợ trường cũ sau khi hoàn tất lộ trình đã thông báo.

### 10.3. Đổi ý nghĩa nhưng giữ nguyên kiểu

Đây là thay đổi đặc biệt nguy hiểm. Ví dụ, trường available_quantity trước đây đã trừ hàng giữ chỗ, sau đó lại trả tổng số lượng vật lý. Schema và kiểu số vẫn giữ nguyên nhưng bên tiêu thụ có thể quyết định sai.

Thay đổi ngữ nghĩa phải được coi là thay đổi hợp đồng. Hãy dùng tên hoặc phiên bản mới, tài liệu rõ và kiểm thử tương thích. Không âm thầm thay ý nghĩa dữ liệu đang được caller sử dụng.

### 10.4. Migration dữ liệu thuộc trách nhiệm của chủ sở hữu

Nếu chủ sở hữu thay schema nội bộ, nó chịu trách nhiệm migration, chuyển đổi dữ liệu và bảo đảm API tiếp tục đáp ứng hợp đồng. Caller không nên tự sửa bảng của chủ sở hữu để thích ứng với migration.

Trong giai đoạn chuyển đổi, có thể cần hỗ trợ đọc cả định dạng cũ và mới, ghi theo một định dạng chuẩn, hoặc dùng migration theo từng bước. Cách thực hiện phụ thuộc vào công nghệ, nhưng quyền quyết định schema thuộc về chủ sở hữu dữ liệu.

## 11. Kiểm thử quyền sở hữu và khả năng sửa đổi

Kiểm thử nên xác nhận không chỉ dữ liệu có đúng hình dạng mà còn đúng chủ sở hữu, đúng quyền và đúng quy tắc thay đổi.

| Loại kiểm thử | Điều cần xác nhận | Ví dụ |
|---|---|---|
| Unit test miền | Bất biến được giữ | Không thể giữ số lượng âm hoặc vượt lượng khả dụng |
| API contract test | Trường được đọc và sửa đúng như hợp đồng | Caller không thể gửi reserved_quantity trong API cập nhật thông tin mặt hàng |
| Authorization test | Chủ thể chỉ sửa dữ liệu được phép | Người dùng của tenant A không thể sửa tài nguyên tenant B |
| Concurrency test | Xung đột được phát hiện hoặc xử lý đúng | Version cũ không ghi đè cập nhật mới |
| Idempotency test | Gửi lại cùng ý định không tạo tác dụng phụ trùng | Cùng request_id chỉ tạo một reservation |
| Integration test | Transaction và lưu trữ bảo vệ bất biến | Hai yêu cầu giữ chỗ đồng thời không làm số lượng âm |
| Architecture test | Bên tiêu thụ không ghi trực tiếp dữ liệu của owner | Checkout không import repository nội bộ của Inventory |
| Event contract test | Bản sao được cập nhật theo hợp đồng sự kiện | Consumer xử lý sự kiện trùng mà không tạo bản ghi trùng |

Ví dụ kiểm thử optimistic concurrency:

~~~python
def test_stale_version_cannot_overwrite_newer_data(api):
    original = api.get_item("BOOK-01")
    api.update_item(
        "BOOK-01",
        expected_version=original.version,
        display_name="Design Basics",
    )

    stale_result = api.update_item(
        "BOOK-01",
        expected_version=original.version,
        display_name="Old Name",
    )

    assert stale_result.status == "conflict"
    assert api.get_item("BOOK-01").display_name == "Design Basics"
~~~

Đây là ví dụ kiểm thử hợp đồng; implementation phải thực hiện kiểm tra version và cập nhật nguyên tử. Một kiểm thử tuần tự đơn giản không thay thế kiểm thử cạnh tranh thực tế nếu hệ thống có nhiều yêu cầu đồng thời.

## 12. Ví dụ tổng hợp: Catalog, Inventory và Checkout

Giả sử hệ thống bán sách có ba thành phần:

- Catalog quản lý tên, mô tả và thông tin hiển thị của sách.
- Inventory quản lý số lượng, kho và giữ chỗ.
- Checkout quản lý đơn hàng và quy trình đặt hàng.

Quyền sở hữu có thể được mô tả:

| Dữ liệu | Chủ sở hữu | Bên khác được làm gì |
|---|---|---|
| Tên và mô tả sách | Catalog | Đọc để hiển thị; yêu cầu sửa qua API Catalog nếu có quyền |
| Số lượng vật lý | Inventory | Đọc qua API; yêu cầu nhận hoặc điều chỉnh hàng theo quyền |
| Lượt giữ chỗ | Inventory | Yêu cầu tạo hoặc giải phóng qua thao tác được công bố |
| Đơn hàng và trạng thái đơn | Checkout | Đọc hoặc yêu cầu chuyển trạng thái qua API Checkout |
| Tóm tắt đơn hàng cho báo cáo | Reporting | Tạo bản chiếu từ dữ liệu hoặc sự kiện, không sửa nguồn gốc |

Luồng đặt hàng:

1. Checkout nhận yêu cầu đặt sách.
2. Checkout yêu cầu Inventory giữ chỗ.
3. Inventory kiểm tra và tạo reservation nếu hợp lệ.
4. Checkout tạo hoặc cập nhật đơn theo kết quả giữ chỗ và quy tắc nghiệp vụ.
5. Các thành phần cần hiển thị hoặc báo cáo nhận dữ liệu qua API hoặc sự kiện được công bố.

Nếu Checkout trực tiếp giảm số lượng trong bảng Inventory, quyền sở hữu đã bị phá vỡ. Nếu Reporting cập nhật trạng thái đơn bằng cách ghi thẳng vào bảng Checkout, một bản chiếu đã trở thành nguồn ghi thứ hai. Nếu Catalog sửa trường tồn kho vì tiện sử dụng cùng một form, hai trách nhiệm bị trộn lẫn.

Ranh giới rõ cho phép mỗi thành phần thay đổi schema và cách triển khai bên trong, miễn là hợp đồng mà bên tiêu thụ dựa vào vẫn được duy trì.

## 13. Những sai lầm thường gặp

### 13.1. Cho rằng dùng chung database nghĩa là dùng chung quyền sở hữu

Nhiều module có thể cùng dùng một database vật lý. Điều đó không có nghĩa module nào cũng được ghi vào mọi bảng. Hãy kiểm soát quyền ghi theo chủ sở hữu và công bố API hoặc command cho thay đổi.

### 13.2. Cho phép caller gửi toàn bộ bản ghi

Payload đầy đủ có thể làm lộ trường nội bộ và cho phép sửa ngoài ý muốn. Dùng command hoặc DTO giới hạn trường được phép thay đổi.

### 13.3. Để read model quyết định thay đổi có thẩm quyền

Bản chiếu có thể trễ hoặc chưa phản ánh thay đổi mới nhất. Dùng nó cho truy vấn phù hợp; thao tác cần bảo đảm phải được xác nhận bởi chủ sở hữu.

### 13.4. Dùng last-write-wins cho mọi loại dữ liệu

Chính sách này có thể làm mất cập nhật. Hãy xác định dữ liệu nào chấp nhận ghi đè và dữ liệu nào cần version, transaction hoặc xử lý xung đột.

### 13.5. Công bố version nhưng không kiểm tra nguyên tử

Một trường version không bảo vệ dữ liệu nếu ứng dụng chỉ đọc version rồi cập nhật ở hai thao tác tách rời. Điều kiện version và ghi dữ liệu phải được thực hiện nguyên tử.

### 13.6. Xem bản sao dữ liệu là bản gốc

Sao chép phục vụ hiệu năng hoặc báo cáo không chuyển quyền sở hữu. Cần biết bản sao cập nhật từ đâu, trễ bao lâu và cách yêu cầu sửa nguồn gốc.

### 13.7. Chỉ dựa vào authorization ở giao diện

Ẩn nút sửa không bảo vệ dữ liệu. Chủ sở hữu phải kiểm tra quyền ở API hoặc lớp xử lý command, bao gồm phạm vi tài nguyên và trường được phép sửa.

## 14. Quy trình thiết kế hợp đồng dữ liệu

Khi tạo hoặc thay đổi API liên quan đến dữ liệu, hãy thực hiện:

1. **Xác định khái niệm:** dữ liệu đại diện cho sự thật nghiệp vụ nào?
2. **Chọn chủ sở hữu:** thành phần nào là nguồn có thẩm quyền và chịu trách nhiệm về bất biến?
3. **Phân biệt đọc và ghi:** bên tiêu thụ cần truy vấn gì và cần yêu cầu hành vi nào?
4. **Giới hạn trường sửa:** trường nào chỉ đọc, trường nào được cập nhật và ai có quyền?
5. **Thiết kế thao tác:** command hoặc endpoint nào thể hiện ý định và điều kiện hợp lệ?
6. **Định nghĩa đồng thời:** dùng version, ETag, transaction, khóa hoặc chính sách xung đột nào?
7. **Định nghĩa kết quả:** thành công, từ chối, không tìm thấy, xung đột và lỗi tạm thời được biểu đạt ra sao?
8. **Định nghĩa chia sẻ:** API đọc, sự kiện hay read model nào phục vụ bên tiêu thụ?
9. **Quản lý thay đổi:** schema và ngữ nghĩa được nâng cấp tương thích như thế nào?
10. **Kiểm thử:** xác nhận quyền sở hữu, authorization, bất biến, đồng thời và hợp đồng.

Không cần tài liệu hóa mọi trường theo cùng một mức độ. Hãy tập trung vào dữ liệu có nhiều bên sử dụng, dữ liệu nhạy cảm, dữ liệu thay đổi đồng thời hoặc dữ liệu có bất biến quan trọng.

## 15. Checklist review

Trước khi chấp nhận một API hoặc thay đổi dữ liệu, hãy hỏi:

- Thành phần nào là nguồn có thẩm quyền của dữ liệu?
- Ai chịu trách nhiệm về ý nghĩa và bất biến?
- Caller được đọc những trường nào và dữ liệu có thể trễ không?
- Caller được yêu cầu thay đổi trường nào hoặc thực hiện thao tác nào?
- Có trường nội bộ hoặc trường chỉ đọc nào đang bị cho phép sửa không?
- API có dùng command theo ý định hay để caller tự cập nhật trạng thái?
- Kiểm tra quyền có được thực hiện tại chủ sở hữu không?
- Cập nhật đồng thời có thể làm mất dữ liệu không?
- Có version, ETag, transaction hoặc idempotency phù hợp không?
- Bản sao/read model có bị nhầm với nguồn dữ liệu gốc không?
- Sự kiện và schema có mô tả rõ ý nghĩa cùng khả năng tương thích không?
- Kiểm thử có ngăn bên tiêu thụ ghi trực tiếp dữ liệu của chủ sở hữu không?

## 16. Ghi nhớ

- Quyền sở hữu dữ liệu là trách nhiệm về ý nghĩa, tính hợp lệ, bất biến và vòng đời của dữ liệu.
- Một nguồn có thẩm quyền nên được xác định rõ cho mỗi sự thật nghiệp vụ; bản sao hoặc read model không tự trở thành nguồn ghi thứ hai.
- Quyền đọc và quyền sửa là hai hợp đồng khác nhau. Bên tiêu thụ chỉ nên sửa dữ liệu qua thao tác được chủ sở hữu công bố.
- Command thể hiện ý định nghiệp vụ; query phục vụ đọc. API không nên trao quyền ghi rộng hơn nhu cầu.
- Encapsulation và aggregate giúp giữ bất biến tại nơi sở hữu trạng thái.
- Version, ETag, transaction và idempotency bảo vệ dữ liệu trước cập nhật đồng thời và yêu cầu lặp.
- API sự kiện hoặc read model có thể chia sẻ dữ liệu mà vẫn giữ quyền sở hữu tại thành phần gốc.
- Kiểm thử cần xác nhận quyền, trường được sửa, tính nhất quán, xung đột và khả năng tương thích của hợp đồng.

Khi mỗi thành phần biết dữ liệu nào thuộc trách nhiệm của mình và các bên khác chỉ thay đổi dữ liệu qua hợp đồng rõ ràng, hệ thống có thể tiến hóa từng phần mà không làm quyền sở hữu và tính nhất quán trở nên mơ hồ.
