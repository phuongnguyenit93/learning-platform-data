# Kiểm chứng khả năng thay đổi nội bộ mà bên sử dụng không phải sửa

**Chương:** Che giấu thông tin  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Che giấu thông tin (*information hiding*) là nguyên tắc thiết kế trong đó một thành phần giữ các quyết định triển khai bên trong ranh giới của nó và chỉ công bố hợp đồng mà bên sử dụng cần biết. Giá trị của nguyên tắc này thể hiện rõ khi cách triển khai thay đổi: nếu hợp đồng và hành vi quan sát được vẫn giữ nguyên, các caller tiếp tục hoạt động mà không phải sửa mã nguồn.

Tuy nhiên, việc một thay đổi nội bộ biên dịch thành công hoặc không làm thay đổi chữ ký phương thức chưa đủ chứng minh rằng ranh giới đã được thiết kế tốt. Caller có thể đang phụ thuộc vào thứ tự dữ liệu, định dạng lỗi, thời điểm hoàn tất, tác dụng phụ hoặc một chi tiết vô tình bị lộ ra. Muốn kiểm chứng khả năng thay đổi độc lập, cần xác định chính xác điều gì thuộc hợp đồng, thử thay đổi một quyết định nội bộ và kiểm tra hành vi từ phía bên sử dụng.

Bài học này trình bày cách xác định hợp đồng quan sát được, thiết kế kiểm thử hợp đồng, thay thế một triển khai bằng triển khai khác và đánh giá bằng chứng rằng caller không cần thay đổi. Trọng tâm là khả năng bảo trì của thành phần liên kết lỏng: giảm tác động dây chuyền nhưng vẫn giữ sự cộng tác rõ ràng.

## 1. Thế nào là một thay đổi nội bộ không ảnh hưởng caller?

Một thành phần thường có ba phần cần phân biệt:

- **Hợp đồng công khai:** các thao tác, dữ liệu đầu vào, kết quả, lỗi, quy tắc sử dụng và cam kết mà caller được phép dựa vào.
- **Chi tiết triển khai:** cấu trúc dữ liệu, thuật toán, thư viện, cách tổ chức lớp, cách lưu trữ hoặc chiến lược tối ưu bên trong.
- **Hành vi quan sát được:** điều caller thực sự có thể nhận biết qua hợp đồng, bao gồm kết quả, lỗi đã cam kết, tác dụng phụ và các ràng buộc thời gian hoặc tài nguyên có ý nghĩa.

Một thay đổi được xem là nội bộ khi nó chỉ điều chỉnh phần triển khai mà không làm thay đổi hợp đồng hoặc hành vi mà caller được quyền dựa vào. Ví dụ, một bộ tra cứu sản phẩm chuyển từ duyệt danh sách sang dùng bảng băm có thể vẫn trả cùng kết quả, áp dụng cùng quy tắc chuẩn hóa mã sản phẩm và báo cùng loại lỗi cho mã không tồn tại.

Ngược lại, nếu thay đổi khiến kết quả được sắp xếp khác đi trong khi hợp đồng cam kết thứ tự, đổi lỗi nghiệp vụ thành lỗi kỹ thuật, hoặc làm thao tác vốn đồng bộ trở thành bất đồng bộ, caller có thể phải sửa. Khi đó, thay đổi đã vượt khỏi ranh giới nội bộ.

Điểm cần nhớ là **không sửa caller là một kết quả cần kiểm chứng, không phải giả định xuất phát từ việc giữ nguyên tên phương thức**. Một API có thể giữ nguyên chữ ký nhưng thay đổi ý nghĩa. Che giấu thông tin tốt phải bảo vệ cả ngữ nghĩa mà caller dựa vào.

## 2. Xác định hợp đồng trước khi thay đổi

Không thể chứng minh hai cách triển khai tương đương nếu chưa nói rõ chúng phải tương đương ở điểm nào. Trước khi chỉnh sửa, hãy mô tả hợp đồng ở mức caller cần biết.

### 2.1. Những gì cần có trong hợp đồng

Một hợp đồng hữu ích thường làm rõ:

1. **Khả năng được cung cấp:** thành phần cho phép caller thực hiện những thao tác nào và thao tác nào nằm ngoài phạm vi.
2. **Đầu vào hợp lệ:** kiểu dữ liệu, miền giá trị, đơn vị đo, quy tắc chuẩn hóa và cách xử lý dữ liệu thiếu.
3. **Kết quả:** giá trị trả về, ý nghĩa của từng trường, thứ tự nếu có cam kết và cách biểu diễn trạng thái không có kết quả.
4. **Lỗi:** điều kiện gây lỗi, loại lỗi công khai và caller có thể phục hồi theo cách nào.
5. **Tác dụng phụ:** dữ liệu nào bị thay đổi, sự kiện nào được phát, tài nguyên nào được tạo hoặc giải phóng.
6. **Điều kiện thời gian và đồng thời:** thao tác có đồng bộ hay bất đồng bộ, có bảo đảm thứ tự không, có an toàn khi gọi đồng thời hay không.
7. **Giới hạn vận hành:** timeout, mức độ sẵn sàng, giới hạn kích thước hoặc cam kết hiệu năng nếu caller thực sự phụ thuộc vào chúng.

Không phải hợp đồng nào cũng cần ghi tất cả chi tiết trên. Chỉ công bố điều có ý nghĩa đối với bên sử dụng. Nếu đưa cấu trúc nội bộ hoặc chi tiết không ổn định vào hợp đồng, ta vô tình biến chúng thành cam kết phải duy trì.

### 2.2. Phân biệt hợp đồng với ví dụ triển khai

Giả sử tài liệu mô tả rằng `find_product(code)` trả về sản phẩm theo mã. Nếu ví dụ minh họa dùng một danh sách, điều đó không có nghĩa caller được phép phụ thuộc vào danh sách bên trong. Nếu tài liệu lại nói kết quả luôn theo thứ tự thêm vào, thứ tự đã trở thành một phần của hợp đồng và implementation mới phải giữ nó.

Một cách hữu ích để rà soát là đặt câu hỏi cho từng chi tiết:

- Caller có cần biết điều này để sử dụng đúng thành phần không?
- Nếu thay đổi chi tiết này, có caller hợp lệ nào bị ảnh hưởng không?
- Có lý do nghiệp vụ hoặc vận hành nào để cam kết duy trì nó không?

Nếu không có lý do để caller dựa vào một chi tiết, hãy giữ chi tiết đó bên trong ranh giới và tránh đưa nó vào API, kiểu trả về hoặc tài liệu công khai.

## 3. Ví dụ: thay đổi cấu trúc lưu trữ tồn kho

Giả sử ứng dụng cần kiểm tra và giữ chỗ số lượng hàng. Caller chỉ cần biết mã hàng, số lượng hiện có và kết quả giữ chỗ. Caller không cần biết dữ liệu được lưu trong danh sách hay dictionary.

Hợp đồng của ví dụ này quy định:

- Mã hàng được chuẩn hóa bằng cách bỏ khoảng trắng ở hai đầu và chuyển thành chữ hoa.
- `available(sku)` trả về số lượng hiện có; mã không tồn tại gây `ProductNotFound`.
- `reserve(sku, quantity)` chỉ chấp nhận số lượng nguyên dương.
- Nếu số lượng không đủ, thao tác gây `InsufficientStock` và không thay đổi tồn kho.
- Nếu thành công, thao tác trả về số lượng còn lại.

Đây là hợp đồng minh họa cho một implementation trong bộ nhớ, không phải cam kết rằng ví dụ đã xử lý giao dịch đồng thời cho hệ thống kho hàng thực tế.

### 3.1. Hợp đồng và các kiểu lỗi công khai

```python
from dataclasses import dataclass
from typing import Protocol


class ProductNotFound(Exception):
    pass


class InsufficientStock(Exception):
    pass


@dataclass(frozen=True)
class StockItem:
    sku: str
    quantity: int


class InventoryPort(Protocol):
    def available(self, sku: str) -> int:
        """Trả số lượng hiện có; báo ProductNotFound nếu không có mã hàng."""
        ...

    def reserve(self, sku: str, quantity: int) -> int:
        """Giữ chỗ số lượng dương; trả số lượng còn lại."""
        ...
```

`InventoryPort` diễn đạt những gì caller cần. Nó không tiết lộ cấu trúc lưu trữ, tên thuộc tính riêng, thuật toán tra cứu hoặc thư viện được dùng.

### 3.2. Triển khai thứ nhất: lưu bằng danh sách

```python
def normalize_sku(sku: str) -> str:
    if not isinstance(sku, str) or not sku.strip():
        raise ValueError("sku must be a non-empty string")
    return sku.strip().upper()


def validate_quantity(quantity: int) -> None:
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("quantity must be a positive integer")


def initial_quantities(items):
    result = {}
    for item in items:
        sku = normalize_sku(item.sku)
        if item.quantity < 0:
            raise ValueError("initial quantity cannot be negative")
        if sku in result:
            raise ValueError(f"duplicate sku: {sku}")
        result[sku] = item.quantity
    return result


class ListInventory:
    def __init__(self, items):
        self._quantities = list(initial_quantities(items).items())

    def _find_index(self, sku):
        for index, (stored_sku, _) in enumerate(self._quantities):
            if stored_sku == sku:
                return index
        raise ProductNotFound(sku)

    def available(self, sku: str) -> int:
        normalized = normalize_sku(sku)
        index = self._find_index(normalized)
        return self._quantities[index][1]

    def reserve(self, sku: str, quantity: int) -> int:
        normalized = normalize_sku(sku)
        validate_quantity(quantity)
        index = self._find_index(normalized)
        stored_sku, current = self._quantities[index]
        if current < quantity:
            raise InsufficientStock(normalized)
        remaining = current - quantity
        self._quantities[index] = (stored_sku, remaining)
        return remaining
```

Implementation dùng danh sách các cặp mã hàng và số lượng. Phép tra cứu phải duyệt lần lượt các phần tử. Đây là quyết định nội bộ của `ListInventory`.

### 3.3. Triển khai thứ hai: lưu bằng dictionary

Khi số lượng mặt hàng tăng, nhóm phát triển có thể muốn tra cứu nhanh hơn. Họ thay cấu trúc lưu trữ bằng dictionary:

```python
class DictInventory:
    def __init__(self, items):
        self._quantities = initial_quantities(items)

    def available(self, sku: str) -> int:
        normalized = normalize_sku(sku)
        try:
            return self._quantities[normalized]
        except KeyError:
            raise ProductNotFound(normalized) from None

    def reserve(self, sku: str, quantity: int) -> int:
        normalized = normalize_sku(sku)
        validate_quantity(quantity)
        current = self.available(normalized)
        if current < quantity:
            raise InsufficientStock(normalized)
        remaining = current - quantity
        self._quantities[normalized] = remaining
        return remaining
```

`ListInventory` và `DictInventory` có cấu trúc nội bộ khác nhau, nhưng cùng cung cấp `available()` và `reserve()` với ngữ nghĩa đã xác định. Caller có thể tiếp tục sử dụng `InventoryPort` mà không cần biết implementation nào được nối vào.

### 3.4. Caller chỉ sử dụng hợp đồng

```python
def checkout(inventory: InventoryPort, sku: str, quantity: int) -> int:
    return inventory.reserve(sku, quantity)
```

Hàm `checkout()` không truy cập `_quantities`, không kiểm tra kiểu cụ thể của kho và không tự chuẩn hóa mã hàng. Những quyết định đó thuộc về ranh giới `InventoryPort`. Khi đổi implementation, dòng gọi `checkout(inventory, "bk-01", 2)` vẫn giữ nguyên.

## 4. Kiểm thử hợp đồng trên nhiều implementation

Một cách kiểm chứng trực tiếp là viết một bộ kiểm thử mô tả hành vi công khai, rồi chạy cùng bộ kiểm thử đó với từng implementation. Nhờ vậy, thay đổi cấu trúc bên trong không buộc ta viết lại các kỳ vọng nghiệp vụ cho mỗi lớp.

Ví dụ dùng `pytest`:

```python
import pytest


@pytest.mark.parametrize("inventory_type", [ListInventory, DictInventory])
def test_inventory_contract(inventory_type):
    inventory = inventory_type([StockItem("BK-01", 5)])

    # Chuẩn hóa mã hàng là một phần của hợp đồng.
    assert inventory.available(" bk-01 ") == 5

    # Giữ chỗ thành công trả số lượng còn lại.
    assert inventory.reserve("bk-01", 2) == 3
    assert inventory.available("BK-01") == 3

    # Thất bại không được làm thay đổi tồn kho.
    with pytest.raises(InsufficientStock):
        inventory.reserve("BK-01", 4)
    assert inventory.available("BK-01") == 3

    # Các điều kiện lỗi công khai phải nhất quán.
    with pytest.raises(ProductNotFound):
        inventory.available("UNKNOWN")

    with pytest.raises(ValueError):
        inventory.reserve("BK-01", 0)
```

Bộ kiểm thử trên xác nhận các hành vi mà caller được phép dựa vào. Nếu một implementation trả lỗi khác, trừ tồn kho khi thao tác thất bại hoặc chuẩn hóa mã khác đi, nó không đáp ứng hợp đồng dù chữ ký phương thức giống hệt.

Trong dự án thực tế, nên tách các test contract thành module riêng và có fixture hoặc factory tạo từng implementation. Khi thêm implementation mới, chỉ cần đăng ký nó vào danh sách chạy cùng contract suite. Điều này giúp duy trì một chuẩn hành vi chung qua nhiều lần thay đổi.

Lưu ý: ví dụ `reserve()` trên bộ nhớ chưa bảo đảm an toàn khi nhiều luồng hoặc nhiều tiến trình cùng giữ chỗ. Nếu nghiệp vụ yêu cầu cập nhật nguyên tử, hợp đồng cần nêu rõ tính nhất quán và implementation phải dùng lock hoặc giao dịch cơ sở dữ liệu phù hợp. Không nên suy ra bảo đảm đồng thời từ các test tuần tự ở trên.

## 5. Bằng chứng cần thu thập khi thay đổi implementation

Kiểm thử hợp đồng là nền tảng, nhưng một thay đổi nội bộ thực tế thường cần nhiều lớp bằng chứng. Có thể xem xét các nhóm sau.

### 5.1. Kiểm thử hành vi từ góc nhìn caller

Kiểm tra các tình huống thành công, dữ liệu biên, lỗi được cam kết, tác dụng phụ và quy tắc thời gian. Với mỗi tình huống, xác định đầu vào, kết quả quan sát được và trạng thái sau thao tác. Những test này cần gọi qua API công khai.

Tránh viết test chỉ kiểm tra thuộc tính private, số lần gọi helper nội bộ hoặc tên lớp cụ thể nếu các chi tiết đó không thuộc hợp đồng. Nếu test thất bại chỉ vì danh sách được thay bằng dictionary trong khi caller vẫn nhận hành vi đúng, test đang khóa implementation quá chặt.

### 5.2. Kiểm thử tích hợp với caller thực tế

Unit test của thành phần xác nhận logic cục bộ. Kiểm thử tích hợp xác nhận thành phần vẫn hoạt động trong cách ứng dụng thực sự nối nó: dependency injection, cấu hình, serialization, transaction hoặc giao tiếp với hệ thống ngoài.

Chạy các kiểm thử của những module tiêu thụ trực tiếp. Nếu có nhiều loại caller, chọn các luồng đại diện có khả năng phụ thuộc vào hợp đồng. Đối với thư viện dùng chung, nên kiểm tra các phiên bản caller được hỗ trợ hoặc một tập consumer quan trọng.

### 5.3. Kiểm tra bề mặt API và phụ thuộc

So sánh API công khai trước và sau thay đổi: tên và chữ ký thao tác, kiểu dữ liệu công khai, exception, export, endpoint hoặc schema được cam kết. Công cụ kiểm tra API có thể phát hiện một số thay đổi cấu trúc, nhưng không phát hiện đầy đủ thay đổi ngữ nghĩa.

Rà soát xem caller có đang import module nội bộ, truy cập trường private, phụ thuộc vào ORM hoặc dùng kiểu của nhà cung cấp bên ngoài hay không. Nếu các chi tiết đó xuất hiện ở caller, ranh giới có thể đang bị rò rỉ và việc đổi implementation sẽ khó hơn dự kiến.

### 5.4. Kiểm tra dữ liệu và tương thích

Nếu implementation mới thay cách lưu trữ, cần kiểm tra dữ liệu cũ có được đọc đúng không, migration có giữ nguyên ý nghĩa không và rollback có khả thi không. Với API hoặc message schema, kiểm tra tương thích ngược và cách xử lý trường mới, trường thiếu hoặc phiên bản cũ.

Một thuật toán mới có thể cho kết quả đúng với dữ liệu thử nghiệm nhỏ nhưng sai với dữ liệu lịch sử, giá trị null, encoding hoặc dữ liệu trùng. Dữ liệu đại diện và các trường hợp biên cần được đưa vào kiểm thử.

### 5.5. Kiểm tra các cam kết phi chức năng

Caller có thể phụ thuộc vào timeout, giới hạn bộ nhớ, thông lượng, thứ tự xử lý hoặc mức độ sẵn sàng. Nếu những thuộc tính này là một phần của yêu cầu sử dụng, cần benchmark, kiểm thử tải hoặc kiểm thử khả năng phục hồi phù hợp.

Ví dụ, thay danh sách bằng dictionary có thể cải thiện tốc độ tra cứu nhưng tiêu thụ thêm bộ nhớ. Thay đổi đó không nhất thiết làm sai hợp đồng chức năng, nhưng vẫn có thể vi phạm giới hạn tài nguyên của ứng dụng. Vì vậy, hãy phân biệt cam kết công khai với đặc tính đo được nhưng chưa từng được cam kết; đồng thời xem xét các SLO hoặc giới hạn vận hành đã được thống nhất.

## 6. Quy trình kiểm chứng trong một lần thay đổi

Một quy trình thực tế có thể tổ chức như sau:

1. **Ghi lại hợp đồng hiện tại.** Nêu thao tác công khai, đầu vào, kết quả, lỗi, tác dụng phụ và các cam kết quan trọng.
2. **Xác định phạm vi caller.** Tìm các module sử dụng API và ghi nhận luồng tích hợp chính. Không để việc tìm kiếm dừng ở một caller mẫu nếu API được dùng rộng hơn.
3. **Tạo kiểm thử làm mốc.** Viết contract test và các kiểm thử tích hợp quan trọng trước khi thay đổi. Nếu hệ thống cũ có hành vi chưa được mô tả, xác nhận hành vi nào là chủ đích trước khi biến nó thành cam kết.
4. **Thay đổi một quyết định nội bộ.** Ví dụ đổi cấu trúc dữ liệu, thư viện, thuật toán hoặc cách tổ chức lớp trong phạm vi thành phần.
5. **Chạy lại cùng contract suite.** Mọi implementation phải đáp ứng cùng các kết quả và điều kiện lỗi đã định nghĩa.
6. **Chạy kiểm thử caller và kiểm tra API.** Xác nhận các luồng tiêu thụ vẫn hoạt động và không cần thay đổi mã nguồn do chi tiết triển khai bị lộ.
7. **Kiểm tra dữ liệu và vận hành.** Chạy migration test, benchmark hoặc kiểm thử phục hồi khi các thuộc tính đó liên quan.
8. **Đánh giá phần thay đổi ngoài ranh giới.** Nếu caller phải sửa, tìm nguyên nhân: hợp đồng đã thay đổi có chủ đích, hợp đồng chưa mô tả đủ, hay implementation đã làm rò rỉ chi tiết nội bộ?

Trong review, có thể yêu cầu người thay đổi trả lời ba câu hỏi: quyết định nội bộ nào đã thay đổi, bằng chứng nào cho thấy hợp đồng vẫn giữ nguyên, và caller nào đã được kiểm thử? Câu trả lời cụ thể giúp reviewer đánh giá phạm vi ảnh hưởng dễ dàng hơn.

## 7. Dấu hiệu cho thấy ranh giới đang rò rỉ

Một số dấu hiệu cho thấy caller vẫn phụ thuộc vào chi tiết triển khai:

| Dấu hiệu | Vì sao gây khó thay đổi | Hướng xử lý |
|---|---|---|
| Caller đọc trực tiếp trường private hoặc cấu trúc lưu trữ | Thay đổi cấu trúc dữ liệu buộc caller sửa | Cung cấp thao tác công khai diễn đạt nhu cầu thay vì trả cấu trúc nội bộ |
| Caller kiểm tra kiểu implementation bằng `isinstance` để chọn hành vi | Caller phụ thuộc vào lớp cụ thể và nhánh triển khai | Đưa hành vi cần thiết vào hợp đồng hoặc một capability riêng có ý nghĩa |
| Caller tự chuẩn hóa dữ liệu giống logic bên trong | Quy tắc bị lặp và có thể lệch nhau | Đặt quy tắc chuẩn hóa tại ranh giới sở hữu dữ liệu |
| Exception nội bộ hoặc lỗi của thư viện ngoài truyền thẳng ra caller | Caller phụ thuộc vào công nghệ triển khai | Chuyển đổi lỗi sang loại lỗi thuộc hợp đồng, giữ nguyên nguyên nhân ở log hoặc exception chaining khi phù hợp |
| Caller phụ thuộc thứ tự phần tử không được cam kết | Thay cấu trúc lưu trữ có thể làm thay đổi kết quả ngoài dự kiến | Xác định rõ thứ tự có phải yêu cầu hay không; nếu có, bảo đảm nó trong hợp đồng |
| Test của caller truy cập helper hoặc thuộc tính private | Kiểm thử ngăn cản refactor dù hành vi công khai không đổi | Kiểm tra kết quả và tác dụng phụ qua API công khai |

Không phải mọi truy cập trực tiếp đều sai trong mọi bối cảnh. Một module nội bộ có thể chia sẻ kiểu dữ liệu giữa các thành phần thuộc cùng một ranh giới sở hữu. Vấn đề xuất hiện khi một chi tiết không ổn định vượt qua ranh giới và trở thành điều mà nhiều caller phải biết.

## 8. Giới hạn của việc giữ caller không đổi

Mục tiêu che giấu thông tin không phải bảo đảm mọi thay đổi đều không cần cập nhật caller. Nếu yêu cầu nghiệp vụ thay đổi, hợp đồng có thể cần thay đổi theo. Nếu caller đang dựa vào hành vi cũ chưa từng được cam kết, việc sửa caller có thể là cần thiết để làm rõ cách sử dụng đúng.

Một số thay đổi có thể giữ API nhưng vẫn ảnh hưởng người dùng:

- Kết quả đúng nhưng chậm hơn đáng kể, vi phạm SLO đã thỏa thuận.
- Lỗi được ném cùng loại nhưng xảy ra muộn hơn, sau khi một tác dụng phụ đã diễn ra.
- Thứ tự xử lý thay đổi và làm hỏng một luồng phụ thuộc vào thứ tự đó.
- Cách lưu trữ mới cần migration hoặc có định dạng dữ liệu không tương thích.
- Tài nguyên được giữ lâu hơn, làm tăng mức sử dụng bộ nhớ hoặc kết nối.

Do đó, hãy định nghĩa phạm vi tương thích theo hợp đồng thực tế. Không thể chỉ nhìn vào diff chữ ký phương thức rồi kết luận thay đổi là an toàn. Ngược lại, nếu một chi tiết chưa từng được cam kết thay đổi mà caller vẫn phụ thuộc vào nó, đó là dấu hiệu cần cải thiện ranh giới hoặc sửa caller để sử dụng đúng hợp đồng.

Khi hợp đồng công khai cần thay đổi, hãy quản lý nó như một thay đổi API: đánh giá tác động, thông báo hoặc cung cấp giai đoạn chuyển tiếp, hỗ trợ tương thích khi cần và cập nhật các consumer. Che giấu thông tin giúp giới hạn phạm vi thay đổi nội bộ; nó không xóa nhu cầu quản lý thay đổi hợp đồng.

## 9. Kết luận

Khả năng thay đổi nội bộ mà caller không phải sửa là bằng chứng quan trọng cho thấy một thành phần đã bảo vệ được ranh giới của nó. Muốn kiểm chứng điều đó, cần mô tả hợp đồng ở mức hành vi quan sát được, thay đổi một quyết định triển khai và chạy cùng bộ kiểm thử hợp đồng cùng các kiểm thử tích hợp từ phía caller.

Một thiết kế liên kết lỏng tốt giữ cho caller phụ thuộc vào khả năng và ngữ nghĩa ổn định, trong khi cấu trúc dữ liệu, thuật toán, thư viện và cách tổ chức nội bộ có thể tiến hóa. Hãy dùng kiểm thử hành vi, kiểm tra API, rà soát phụ thuộc và kiểm tra vận hành để thu thập bằng chứng. Khi một thay đổi nội bộ buộc caller sửa, hãy tìm xem hợp đồng đã thực sự thay đổi hay một chi tiết triển khai đang rò rỉ qua ranh giới.
