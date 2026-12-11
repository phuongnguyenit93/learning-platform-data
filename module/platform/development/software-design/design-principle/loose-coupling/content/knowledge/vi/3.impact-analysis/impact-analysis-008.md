# Phân biệt phụ thuộc thiết yếu với phụ thuộc do cách triển khai

Một thành phần phần mềm không thể hoạt động nếu không dựa vào một số thành phần, dữ liệu hoặc quy tắc khác. Checkout cần biết liệu hàng hóa có thể được giữ chỗ; báo cáo cần nhận dữ liệu; một thao tác lưu cần một nơi lưu trữ. Những mối quan hệ đó là một phần tự nhiên của hệ thống.

Khó khăn xuất hiện khi thành phần phải biết cả những chi tiết không thuộc trách nhiệm của nó: lớp SDK cụ thể, tên bảng, cấu trúc thư mục, framework, cách mã hóa dữ liệu hoặc cách một nhà cung cấp triển khai giao thức. Khi các chi tiết này thay đổi, nhiều thành phần không liên quan trực tiếp đến thay đổi cũng phải sửa theo.

Để thiết kế liên kết lỏng, cần phân biệt **phụ thuộc thiết yếu** với **phụ thuộc do cách triển khai**. Phụ thuộc thiết yếu thể hiện nhu cầu, quy tắc hoặc hợp đồng mà thành phần thực sự cần để hoàn thành trách nhiệm. Phụ thuộc do cách triển khai xuất hiện khi thành phần bị buộc phải biết một lựa chọn kỹ thuật có thể thay đổi mà không làm thay đổi trách nhiệm của nó.

Bài học này giải thích cách nhận diện hai loại phụ thuộc, phân tích tác động của thay đổi, bảo vệ ranh giới bằng encapsulation và Dependency Inversion, cung cấp phụ thuộc qua Dependency Injection, đồng thời kiểm thử để xác nhận các thành phần chỉ dựa vào những hợp đồng cần thiết.

## 1. Phụ thuộc là điều bình thường

Một phụ thuộc là mối quan hệ trong đó thành phần A cần một khả năng, dữ liệu, quy tắc hoặc bảo đảm do thành phần B cung cấp. Chẳng hạn:

- Checkout cần khả năng kiểm tra và giữ chỗ hàng tồn kho.
- Báo cáo cần dữ liệu đơn hàng trong một khoảng thời gian.
- Thành phần gửi thông báo cần một kênh chuyển thông điệp.
- Ứng dụng cần xác thực danh tính trước khi cho phép một thao tác.

Nếu loại bỏ mọi phụ thuộc, hệ thống không thể cộng tác. Mục tiêu của thiết kế liên kết lỏng là làm cho phụ thuộc có chủ đích, giới hạn phạm vi hiểu biết của mỗi thành phần và giảm số nơi phải thay đổi khi một chi tiết triển khai đổi khác.

Hãy phân biệt hai câu hỏi:

1. **Thành phần cần điều gì để hoàn thành trách nhiệm?** Đây là nhu cầu hoặc hợp đồng mà nó phải dựa vào.
2. **Thành phần đang dựa vào chi tiết nào để có được điều đó?** Đây có thể là một lựa chọn triển khai cụ thể và có thể được che giấu sau ranh giới.

Ví dụ, Checkout cần giữ chỗ hàng trước khi xác nhận đơn. Nhu cầu giữ chỗ là thiết yếu đối với quy trình đặt hàng. Checkout gọi trực tiếp một SDK của nhà cung cấp kho, biết URL của hệ thống kho và tự tạo câu lệnh SQL để trừ tồn là những phụ thuộc triển khai có thể tránh được.

Một quy tắc quan trọng: **phụ thuộc thiết yếu vẫn là phụ thuộc**. Việc thay lớp cụ thể bằng interface không xóa nhu cầu nghiệp vụ. Nó làm cho nhu cầu đó được biểu đạt qua một hợp đồng ổn định hơn, để chi tiết triển khai có thể thay đổi ở phía thực hiện hợp đồng.

## 2. Phụ thuộc thiết yếu là gì?

Phụ thuộc thiết yếu (essential dependency) là mối quan hệ xuất phát từ bản chất trách nhiệm, quy tắc nghiệp vụ, dữ liệu hoặc điều kiện cộng tác mà thành phần phải tôn trọng. Nếu bỏ mối quan hệ đó, thành phần không thể thực hiện đúng công việc.

Ví dụ:

- Checkout cần biết một yêu cầu giữ chỗ có được chấp nhận hay không để quyết định bước tiếp theo.
- Hệ thống tính hóa đơn cần biết đơn giá, số lượng và quy tắc thuế áp dụng.
- Thành phần phân quyền cần biết người dùng có quyền thực hiện hành động hay không.
- Bộ lập lịch cần biết thời điểm và múi giờ có ý nghĩa đối với lịch hẹn.
- Một bộ xử lý đơn hàng cần tuân thủ quy tắc không xác nhận đơn khi thanh toán chưa đạt trạng thái được chấp nhận.

Những phụ thuộc này không thể tùy tiện loại bỏ bằng cách thêm một lớp trung gian. Chúng cần được thể hiện rõ trong mô hình hoặc hợp đồng của hệ thống.

### 2.1. Dấu hiệu nhận biết phụ thuộc thiết yếu

Một phụ thuộc có khả năng là thiết yếu nếu:

- Nó phản ánh một quy tắc nghiệp vụ hoặc một bất biến mà thành phần phải bảo vệ.
- Nó mô tả khả năng mà thành phần cần, thay vì tên một công nghệ cung cấp khả năng đó.
- Nếu thay công nghệ hoặc nhà cung cấp nhưng giữ nguyên hợp đồng, trách nhiệm của thành phần vẫn không đổi.
- Bên sử dụng cần hiểu kết quả và điều kiện của hợp đồng để đưa ra quyết định đúng.
- Phụ thuộc đó có chủ sở hữu rõ ràng, và thay đổi ý nghĩa của nó phải được xem là thay đổi nghiệp vụ hoặc thay đổi hợp đồng.

Ví dụ, Checkout cần phân biệt ba kết quả: giữ chỗ thành công, không đủ hàng và mã hàng không tồn tại. Nó cần biết các kết quả này vì mỗi trường hợp dẫn đến cách xử lý khác nhau. Tên lớp của cơ sở dữ liệu hoặc SDK mà Inventory dùng để tính tồn kho không phải là một phần của quyết định đó.

### 2.2. Phụ thuộc thiết yếu có thể nằm ở nhiều cấp

Phụ thuộc thiết yếu không chỉ xuất hiện trong mô hình nghiệp vụ:

| Cấp | Ví dụ phụ thuộc thiết yếu |
|---|---|
| Hàm | Hàm tính phí cần trọng lượng và mức giá đã được xác định theo chính sách |
| Đối tượng | Checkout cần khả năng giữ chỗ hàng và kết quả của thao tác |
| Mô-đun | Báo cáo cần API công khai cung cấp dữ liệu đơn hàng theo hợp đồng |
| Dịch vụ | Checkout và Inventory cần thống nhất ý nghĩa của yêu cầu giữ chỗ và kết quả trả về |

Ở mỗi cấp, hợp đồng có thể khác nhau, nhưng nhu cầu mà hợp đồng phục vụ bắt nguồn từ trách nhiệm thực tế của thành phần.

## 3. Phụ thuộc do cách triển khai là gì?

Phụ thuộc do cách triển khai (implementation-induced dependency) xuất hiện khi một thành phần phải biết hoặc dựa vào chi tiết kỹ thuật của thành phần khác dù chi tiết đó không cần thiết cho trách nhiệm của nó.

Ví dụ:

- Lớp nghiệp vụ trực tiếp khởi tạo một SDK cụ thể.
- Một mô-đun import các lớp nội bộ hoặc đọc trực tiếp bảng dữ liệu do mô-đun khác sở hữu.
- Hàm nghiệp vụ đọc biến cấu hình toàn cục hoặc gọi một địa chỉ dịch vụ được viết cố định.
- Thành phần tiêu thụ phải biết cấu trúc JSON nội bộ của nhà cung cấp để trích dữ liệu.
- Một dịch vụ phải triển khai cùng lúc với dịch vụ khác vì cả hai dùng chung bảng hoặc thư viện triển khai không có hợp đồng tương thích.
- Kiểm thử phải dựng framework, cơ sở dữ liệu hoặc mạng chỉ để xác nhận một quy tắc nghiệp vụ đơn giản.

Các chi tiết này có thể thay đổi vì lý do hiệu năng, chi phí, bảo mật, vận hành hoặc lựa chọn công nghệ. Nếu chúng rò rỉ qua ranh giới, thay đổi triển khai sẽ lan đến những thành phần vốn không cần quan tâm.

### 3.1. Dấu hiệu nhận biết

- Tên lớp, package, bảng, endpoint hoặc thư viện của bên cung cấp xuất hiện trong mã nghiệp vụ của bên sử dụng.
- Bên sử dụng truy cập trực tiếp trường nội bộ, bảng lưu trữ hoặc cấu trúc phản hồi chưa được công bố.
- Một thay đổi về framework hoặc nhà cung cấp buộc phải sửa nhiều quy tắc nghiệp vụ.
- Thành phần tự tạo phụ thuộc hạ tầng thay vì nhận khả năng cộng tác từ bên ngoài.
- Có phụ thuộc vòng hoặc nhiều lớp trung gian chỉ chuyển tiếp dữ liệu và làm lộ chi tiết của nhau.
- Không thể thay thế một thành phần bằng fake hoặc adapter khác mà không sửa mã của bên sử dụng.

Không phải mọi phụ thuộc vào công nghệ đều sai. Một adapter cơ sở dữ liệu đương nhiên phụ thuộc vào driver cơ sở dữ liệu; một thành phần giao tiếp HTTP phải phụ thuộc vào thư viện hoặc giao thức phù hợp. Câu hỏi là **phụ thuộc đó có nằm ở đúng nơi chịu trách nhiệm về nó hay đã lan sang phần không cần biết?**

## 4. So sánh hai loại phụ thuộc

| Tiêu chí | Phụ thuộc thiết yếu | Phụ thuộc do cách triển khai |
|---|---|---|
| Nguồn gốc | Nhu cầu, quy tắc, dữ liệu hoặc hợp đồng cần thiết | Lựa chọn kỹ thuật hoặc chi tiết nội bộ |
| Điều bên sử dụng cần biết | Khả năng, ý nghĩa đầu vào/đầu ra, bảo đảm và điều kiện lỗi | Tên lớp cụ thể, schema nội bộ, thư viện, cách lưu trữ hoặc cấu hình |
| Khi thay công nghệ | Thường có thể giữ nguyên hợp đồng và trách nhiệm | Có thể buộc bên sử dụng sửa dù nhu cầu không đổi |
| Vị trí phù hợp | Mô hình nghiệp vụ và hợp đồng công khai | Adapter, hạ tầng, composition root hoặc chi tiết nội bộ |
| Cách kiểm thử | Kiểm tra quy tắc và hợp đồng | Kiểm tra adapter với công nghệ thực tế tại ranh giới |

Phân loại phụ thuộc theo **ngữ cảnh của bên sử dụng**, không chỉ theo tên của thành phần. Một lớp PostgreSQL là chi tiết triển khai đối với Checkout, nhưng lại là phụ thuộc trực tiếp và hợp lý đối với adapter chịu trách nhiệm lưu dữ liệu bằng PostgreSQL.

Một API công khai cũng không tự động là phụ thuộc thiết yếu. Nếu API phơi bày quá nhiều chi tiết hoặc buộc bên gọi phải làm theo một quy trình nội bộ không liên quan đến nhu cầu của nó, hợp đồng đó vẫn tạo ra phụ thuộc triển khai.

## 5. Ví dụ: Checkout phụ thuộc vào hệ thống kho

### 5.1. Thiết kế để chi tiết triển khai lan vào nghiệp vụ

~~~python
class Checkout:
    def __init__(self):
        self.warehouse = LegacyWarehouseSdk(
            endpoint="https://warehouse.internal/api",
            api_version="v2",
        )

    def place_order(self, sku, quantity):
        response = self.warehouse.post(
            "/stock/reserve",
            json={
                "product_code": sku,
                "reserve_count": quantity,
            },
        )

        if response["result_code"] == 0:
            return "confirmed"
        if response["result_code"] == 17:
            return "out_of_stock"
        raise RuntimeError(response["message"])
~~~

Checkout đang gánh nhiều hiểu biết:

- SDK và phiên bản của nhà cung cấp kho;
- địa chỉ dịch vụ và đường dẫn endpoint;
- tên trường mà API bên ngoài yêu cầu;
- mã số biểu diễn các kết quả;
- cách đọc thông báo lỗi của nhà cung cấp.

Trong khi đó, trách nhiệm của Checkout chỉ cần biết có thể giữ chỗ hay không và phải xử lý kết quả nghiệp vụ thế nào. Nếu đổi SDK, endpoint hoặc định dạng phản hồi, lớp Checkout phải thay đổi dù quy trình đặt hàng không đổi.

### 5.2. Biểu đạt phụ thuộc thiết yếu qua hợp đồng

Ta có thể định nghĩa một cổng (port) nhỏ theo nhu cầu của Checkout:

~~~python
from typing import Protocol
from enum import Enum
from dataclasses import dataclass

class ReservationStatus(Enum):
    RESERVED = "reserved"
    INSUFFICIENT_STOCK = "insufficient_stock"
    UNKNOWN_SKU = "unknown_sku"

@dataclass(frozen=True)
class ReservationResult:
    status: ReservationStatus
    reservation_id: str | None = None

class InventoryPort(Protocol):
    def reserve(
        self,
        sku: str,
        quantity: int,
    ) -> ReservationResult:
        ...

class Checkout:
    def __init__(self, inventory: InventoryPort):
        self._inventory = inventory

    def place_order(self, sku: str, quantity: int):
        result = self._inventory.reserve(sku, quantity)

        if result.status is ReservationStatus.RESERVED:
            return "confirmed"
        if result.status is ReservationStatus.INSUFFICIENT_STOCK:
            return "out_of_stock"
        if result.status is ReservationStatus.UNKNOWN_SKU:
            return "invalid_product"

        raise ValueError("Unsupported reservation result")
~~~

Checkout vẫn phụ thuộc vào InventoryPort, ReservationResult và ý nghĩa của ba trạng thái. Đó là phần phụ thuộc thiết yếu: quy trình cần biết thao tác giữ chỗ có thành công hay không. Checkout không còn cần biết SDK, URL, mã phản hồi hoặc cấu trúc dữ liệu riêng của nhà cung cấp.

Hợp đồng cũng cần định nghĩa rõ quantity là số nguyên dương theo đơn vị bán của SKU, kết quả RESERVED có nghĩa là hàng đã được giữ chỗ, và trạng thái nào có thể được thử lại. Ví dụ trên minh họa ranh giới kiểu dữ liệu; các quy tắc bổ sung phải được mô tả và kiểm tra ở nơi sở hữu hợp đồng.

### 5.3. Adapter chịu trách nhiệm về chi tiết

Adapter chuyển đổi giữa hợp đồng mà Checkout cần và API cụ thể của nhà cung cấp:

~~~python
class LegacyWarehouseAdapter:
    def __init__(self, sdk):
        self._sdk = sdk

    def reserve(self, sku, quantity):
        response = self._sdk.post(
            "/stock/reserve",
            json={
                "product_code": sku,
                "reserve_count": quantity,
            },
        )

        code = response["result_code"]

        if code == 0:
            return ReservationResult(
                status=ReservationStatus.RESERVED,
                reservation_id=response["reservation_ref"],
            )
        if code == 17:
            return ReservationResult(
                status=ReservationStatus.INSUFFICIENT_STOCK,
            )
        if code == 21:
            return ReservationResult(
                status=ReservationStatus.UNKNOWN_SKU,
            )

        raise WarehouseUnavailableError(response["message"])
~~~

Khi nhà cung cấp đổi tên trường hoặc mã kết quả, adapter được cập nhật để tiếp tục thực hiện hợp đồng InventoryPort. Nếu chuyển sang một hệ thống kho khác, có thể tạo adapter mới mà không phải viết lại quy tắc đặt hàng.

Sơ đồ phụ thuộc:

~~~mermaid
flowchart LR
    A[Checkout - chính sách đặt hàng] --> P[InventoryPort - hợp đồng cần thiết]
    B[Legacy Warehouse Adapter] --> P
    B --> C[SDK và API nhà cung cấp]
    D[New Warehouse Adapter] --> P
    D --> E[API nhà cung cấp mới]
~~~

Hướng phụ thuộc được tổ chức quanh hợp đồng mà chính sách nghiệp vụ cần. Adapter biết chi tiết bên ngoài và chuyển đổi chúng sang ngôn ngữ của ứng dụng.

## 6. Giảm phụ thuộc triển khai bằng các nguyên tắc thiết kế

### 6.1. Encapsulation: che giấu chi tiết bên trong

Đóng gói (encapsulation) bảo vệ trạng thái và chi tiết triển khai bên trong một thành phần, chỉ công bố thao tác mà bên ngoài cần sử dụng.

Ví dụ, thay vì để Checkout tự đọc các trường tồn kho, trừ số lượng và ghi lại nhiều bảng, Inventory cung cấp thao tác giữ chỗ. Inventory kiểm soát cách tính lượng khả dụng, quy tắc giữ chỗ và cập nhật trạng thái. Bên gọi chỉ cần nhận kết quả theo hợp đồng.

Đóng gói có ích khi:

- trạng thái có quy tắc nhất quán cần được bảo vệ;
- cấu trúc dữ liệu nội bộ có thể thay đổi;
- nhiều bên đang thao tác trực tiếp lên dữ liệu của cùng một thành phần;
- bên sử dụng đang phải biết trình tự các bước nội bộ để thực hiện một hành vi.

Một lớp chỉ có getter và setter cho mọi trường chưa chắc đã đóng gói tốt. Nếu bên gọi vẫn phải tự phối hợp nhiều trường để duy trì bất biến, trách nhiệm nội bộ đã bị đẩy ra ngoài. API nên biểu đạt hành vi có ý nghĩa thay vì phơi toàn bộ trạng thái.

### 6.2. Dependency Inversion: phụ thuộc vào hợp đồng phù hợp

Dependency Inversion Principle (DIP) nói rằng chính sách cấp cao không nên phụ thuộc trực tiếp vào chi tiết cấp thấp; cả hai nên phụ thuộc vào sự trừu tượng phù hợp. Sự trừu tượng không phải một interface được tạo tùy tiện. Nó phải diễn đạt điều mà chính sách thực sự cần.

Trong ví dụ trên:

- Checkout là chính sách cấp cao: điều phối quy trình đặt hàng.
- SDK kho là chi tiết cấp thấp: thực hiện giao tiếp với một nhà cung cấp cụ thể.
- InventoryPort là hợp đồng: khả năng giữ chỗ theo ngôn ngữ của nghiệp vụ.
- Adapter thực hiện hợp đồng và chuyển đổi dữ liệu của nhà cung cấp.

Hợp đồng nên thuộc về phía có nhu cầu sử dụng nó. Nếu Checkout cần một thao tác reserve với kết quả nghiệp vụ rõ ràng, hợp đồng nên mô tả thao tác đó. Không nên buộc Checkout phụ thuộc vào một interface phản chiếu nguyên xi mọi endpoint và trường của SDK.

DIP không có nghĩa mọi lớp đều phải phụ thuộc vào interface. Nếu một hàm nhỏ, ổn định và nội bộ không có biến thể triển khai đáng kể, gọi trực tiếp có thể đơn giản và dễ hiểu hơn. Trừu tượng hóa có giá trị khi nó tạo ra ranh giới bảo vệ một chính sách khỏi những chi tiết có khả năng thay đổi.

### 6.3. Dependency Injection: cung cấp phụ thuộc từ bên ngoài

Dependency Injection (DI) là cách cung cấp đối tượng cộng tác cho một thành phần từ bên ngoài, thay vì để thành phần tự tìm hoặc tự tạo một triển khai cụ thể.

Ví dụ, nơi lắp ráp ứng dụng tạo SDK, adapter và Checkout:

~~~python
sdk = LegacyWarehouseSdk(
    endpoint=configuration.warehouse_endpoint,
    api_key=secrets.warehouse_api_key,
)

inventory = LegacyWarehouseAdapter(sdk)
checkout = Checkout(inventory)
~~~

Đoạn lắp ráp này thường nằm tại composition root: điểm tập trung tạo và nối các thành phần của ứng dụng. Checkout nhận InventoryPort thông qua constructor nên có thể dùng adapter thật trong môi trường chạy và fake trong kiểm thử.

DI có thể được thực hiện qua constructor, tham số hàm, factory hoặc container. Constructor injection thường dễ quan sát vì phụ thuộc bắt buộc xuất hiện ngay trong chữ ký khởi tạo.

DI không tự làm một thiết kế trở nên liên kết lỏng. Nếu Checkout nhận một interface vẫn để lộ tên bảng, kiểu phản hồi của SDK hoặc các mã lỗi riêng của nhà cung cấp, phụ thuộc triển khai vẫn tồn tại. Hợp đồng phải đúng mức trừu tượng trước khi tiêm nó.

### 6.4. Ports and Adapters: đặt chuyển đổi ở ranh giới

Kiến trúc Ports and Adapters (còn gọi là Hexagonal Architecture) đặt chính sách ứng dụng ở trung tâm, mô tả các khả năng cần qua port và dùng adapter để kết nối với công nghệ hoặc hệ thống bên ngoài.

Một ứng dụng có thể có:

- port đầu vào cho lệnh hoặc truy vấn mà giao diện người dùng, API hoặc bộ lập lịch gọi;
- port đầu ra cho khả năng lưu dữ liệu, thanh toán, gửi thông báo hoặc giữ chỗ;
- adapter cho HTTP, cơ sở dữ liệu, message broker hoặc SDK của nhà cung cấp.

Mô hình này giúp phần lõi tập trung vào quy tắc của nó. Adapter chịu trách nhiệm chuyển đổi kiểu dữ liệu, giao thức, xác thực và lỗi kỹ thuật. Không nên đưa toàn bộ logic nghiệp vụ vào adapter chỉ vì adapter nằm gần hạ tầng.

## 7. Phân tích tác động khi một chi tiết thay đổi

Phân biệt phụ thuộc chỉ hữu ích khi ta dùng nó để dự đoán thay đổi sẽ lan đến đâu. Hãy bắt đầu từ một kịch bản cụ thể thay vì đánh giá chung chung rằng kiến trúc đang “chặt” hay “lỏng”.

### 7.1. Quy trình phân tích

1. **Mô tả thay đổi:** điều gì sẽ thay đổi — quy tắc nghiệp vụ, hợp đồng, SDK, cơ sở dữ liệu, framework hay nhà cung cấp?
2. **Xác định chủ sở hữu:** thành phần nào có quyền quyết định ý nghĩa hoặc triển khai chi tiết đó?
3. **Lần theo người tiêu thụ:** thành phần nào đang sử dụng thông tin hoặc hành vi sắp thay đổi?
4. **Phân loại hiểu biết:** mỗi bên cần biết điều gì để làm đúng việc, và đang biết thêm chi tiết nào?
5. **Ước lượng tác động:** những thành phần nào phải sửa, kiểm thử lại, triển khai lại hoặc phối hợp phát hành?
6. **Chọn ranh giới:** giữ phụ thuộc thiết yếu trong hợp đồng; chuyển phụ thuộc triển khai về adapter hoặc thành phần sở hữu chi tiết.
7. **Xác nhận bằng kiểm thử:** kiểm tra hợp đồng và những đường đi có khả năng bị ảnh hưởng.

### 7.2. Ví dụ thay nhà cung cấp kho

Giả sử tổ chức đổi từ Legacy Warehouse sang một nhà cung cấp mới. So sánh tác động:

| Thành phần | Khi Checkout gọi trực tiếp SDK | Khi Checkout dùng InventoryPort |
|---|---|---|
| Checkout | Phải đổi SDK, endpoint, payload và mã kết quả | Giữ nguyên nếu hợp đồng không đổi |
| Adapter kho | Có thể chưa có ranh giới riêng | Cập nhật hoặc thay adapter |
| Kiểm thử Checkout | Có thể phải sửa mock theo SDK mới | Fake theo InventoryPort tiếp tục dùng được |
| Cấu hình và lắp ráp | Có thể nằm rải rác trong nghiệp vụ | Cập nhật nơi tạo và nối adapter |
| Kiểm thử tích hợp | Cần xác nhận SDK và luồng gọi mới | Cần xác nhận adapter mới thực hiện đúng hợp đồng |

Hợp đồng InventoryPort vẫn có thể cần thay đổi nếu nhà cung cấp mới không hỗ trợ một bảo đảm mà nghiệp vụ yêu cầu. Ví dụ, nếu hệ thống mới không thể giữ chỗ hàng mà chỉ cung cấp số lượng gần nhất, đó là khác biệt năng lực có ý nghĩa. Không thể che giấu khác biệt này bằng một adapter giả vờ giữ chỗ thành công. Cần đánh giá lại quy trình nghiệp vụ hoặc chọn một giải pháp đáp ứng hợp đồng.

### 7.3. Ma trận phân tích tác động

Với mỗi phụ thuộc, có thể ghi nhận:

| Câu hỏi | Ví dụ trả lời |
|---|---|
| Ai sở hữu? | Inventory sở hữu quy tắc và dữ liệu tồn kho |
| Ai tiêu thụ? | Checkout cần khả năng giữ chỗ |
| Hợp đồng cần thiết? | SKU, số lượng, kết quả giữ chỗ và điều kiện lỗi |
| Chi tiết có thể đổi? | SDK, URL, tên trường của nhà cung cấp, cách xác thực |
| Chi tiết đang rò rỉ ở đâu? | Trong lớp Checkout |
| Ranh giới phù hợp? | InventoryPort và adapter kho |
| Kiểm thử nào bảo vệ? | Unit test Checkout với fake và contract test cho adapter |

Ma trận không cần trở thành tài liệu lớn cho mọi lời gọi. Hãy dùng nó cho phụ thuộc có phạm vi rộng, thay đổi thường xuyên, chi phí phát hành cao hoặc có rủi ro làm sai quy tắc nghiệp vụ.

## 8. Phụ thuộc thiết yếu ở cấp hàm, đối tượng, mô-đun và dịch vụ

Một cách kiểm tra hữu ích là nhìn cùng một trách nhiệm ở bốn cấp:

| Cấp | Phụ thuộc thiết yếu nên thể hiện | Chi tiết triển khai nên được giới hạn |
|---|---|---|
| Hàm | Tham số có ý nghĩa, kiểu trả về, điều kiện và lỗi | Biến toàn cục, cấu hình ẩn, truy cập mạng hoặc lưu trữ không được thể hiện |
| Đối tượng | Hợp đồng cộng tác và trạng thái mà đối tượng cần | Tự tạo SDK, đọc trường riêng của đối tượng khác, phụ thuộc lớp cụ thể không cần thiết |
| Mô-đun | API công khai, mô hình và quy tắc mà mô-đun sở hữu | Import file nội bộ, dùng chung bảng hoặc phụ thuộc vòng |
| Dịch vụ | Hợp đồng API/sự kiện, ý nghĩa dữ liệu, bảo đảm và quy tắc lỗi | Cơ sở dữ liệu nội bộ, schema riêng, công nghệ và lịch phát hành của dịch vụ khác |

Ví dụ, một hàm tính thuế phải phụ thuộc vào mức thuế và quy tắc áp dụng tại khu vực. Đây là phụ thuộc thiết yếu. Hàm đó thường không cần tự truy vấn một cơ sở dữ liệu cụ thể hoặc biết thư viện kết nối được sử dụng để lấy chính sách thuế. Việc lấy chính sách có thể thuộc một thành phần khác, còn hàm nhận dữ liệu đã được xác định rõ.

Ở cấp dịch vụ, Checkout cần biết ý nghĩa của phản hồi Inventory và điều gì xảy ra khi timeout. Nó không cần biết Inventory dùng PostgreSQL, Redis hay một nền tảng lưu trữ khác. Tuy nhiên, nếu hợp đồng dịch vụ không nêu rõ tính nhất quán hoặc thời gian giữ chỗ, bên tiêu thụ vẫn có thể dựa vào giả định sai.

## 9. Kiểm thử để bảo vệ ranh giới

Kiểm thử cần bao phủ cả phụ thuộc thiết yếu lẫn adapter thực hiện phụ thuộc triển khai:

| Loại kiểm thử | Mục đích | Ví dụ |
|---|---|---|
| Unit test chính sách | Xác nhận quy tắc nghiệp vụ với hợp đồng cần thiết | Checkout không xác nhận đơn khi kết quả giữ chỗ là INSUFFICIENT_STOCK |
| Test với fake | Kiểm tra thành phần mà không cần hạ tầng thật | Fake InventoryPort trả về từng trạng thái hợp lệ |
| Contract test | Xác nhận adapter thực hiện đúng hợp đồng | Adapter chuyển mã phản hồi nhà cung cấp thành ReservationStatus chính xác |
| Integration test | Kiểm tra adapter với công nghệ hoặc dịch vụ thật | Gửi yêu cầu giữ chỗ đến môi trường thử nghiệm của nhà cung cấp |
| Architecture test | Kiểm tra hướng phụ thuộc và quyền truy cập | Mô-đun nghiệp vụ không import package SDK hoặc adapter |

Một fake tốt mô phỏng hợp đồng cần thiết, không mô phỏng mọi chi tiết của SDK. Nếu fake có cùng phương thức nhưng trả kết quả khác ý nghĩa thực tế, unit test có thể xanh trong khi hệ thống chạy sai. Vì vậy, contract test hoặc integration test cần xác nhận adapter và bên cung cấp thực sự tuân thủ cùng hợp đồng.

Kiểm thử kiến trúc có thể đặt quy tắc như: package domain không được import package database; mô-đun checkout chỉ được gọi API công khai của inventory; hoặc adapter là nơi duy nhất được phép tham chiếu SDK bên ngoài. Những quy tắc này ngăn phụ thuộc triển khai vô tình lan rộng khi mã nguồn tăng lên.

Không nên mock tất cả mọi thứ. Với một thành phần ổn định, đơn giản và nằm trong cùng ranh giới, dùng triển khai thật có thể làm kiểm thử dễ hiểu hơn. Hãy chọn điểm thay thế ở những ranh giới có khả năng thay đổi hoặc có chi phí kiểm thử cao.

## 10. Tránh trừu tượng hóa quá mức

Sau khi nhận ra phụ thuộc triển khai, phản ứng thường gặp là thêm interface, factory, wrapper hoặc service cho mọi thành phần. Cách này có thể tạo thêm nhiều lớp phải hiểu và bảo trì mà không giảm được tác động thay đổi.

Trước khi thêm một ranh giới, hãy hỏi:

- Có ít nhất hai cách triển khai thực tế, hoặc một khả năng thay đổi có xác suất và chi phí đáng kể không?
- Bên sử dụng có đang phụ thuộc vào chi tiết mà nó không cần biết không?
- Hợp đồng mới có thể diễn đạt nhu cầu bằng ngôn ngữ của bên sử dụng không?
- Ai sở hữu hợp đồng và ai chịu trách nhiệm bảo đảm hợp đồng được thực hiện?
- Có thể kiểm thử hoặc thay đổi độc lập tốt hơn sau khi tạo ranh giới không?
- Chi phí tạo thêm abstraction có thấp hơn lợi ích bảo trì và thay đổi không?

Nếu một hàm thuần nhỏ chỉ được dùng nội bộ và không có lý do thay đổi độc lập, thêm một interface chỉ để tuân theo khuôn mẫu có thể làm mã phức tạp hơn. Ngược lại, nếu quy tắc nghiệp vụ trực tiếp phụ thuộc vào SDK hoặc cơ sở dữ liệu và thay đổi đó thường xuyên gây tác động dây chuyền, ranh giới rõ ràng có thể đem lại lợi ích lớn.

Không nên che giấu một phụ thuộc thiết yếu bằng cách làm hợp đồng quá chung. Ví dụ, một giao diện **execute(command)** nhận mọi loại lệnh và trả về một đối tượng không rõ nghĩa có thể làm bên gọi khó biết khả năng nào được bảo đảm. Hợp đồng nhỏ, cụ thể và giàu ý nghĩa thường bảo vệ tốt hơn một interface tổng quát nhưng mơ hồ.

## 11. Các câu hỏi dùng khi review thiết kế

Khi review một thành phần hoặc một thay đổi, hãy lần theo các câu hỏi:

1. Thành phần này tồn tại để thực hiện trách nhiệm gì?
2. Nó thực sự cần những dữ liệu, khả năng và quy tắc nào?
3. Phụ thuộc nào phản ánh nhu cầu nghiệp vụ; phụ thuộc nào chỉ là lựa chọn triển khai hiện tại?
4. Thành phần có đang biết tên lớp, schema, bảng dữ liệu, SDK hoặc cấu hình của bên ngoài không?
5. Nếu thay công nghệ nhưng giữ nguyên hợp đồng, những phần nào đáng lẽ không cần thay đổi?
6. Thành phần sở hữu hợp đồng có bảo vệ bất biến và kiểm soát thay đổi không?
7. Có thể thay adapter thật bằng fake mà không sửa chính sách nghiệp vụ không?
8. Kiểm thử nào xác nhận cả ý nghĩa của hợp đồng và việc adapter thực hiện đúng hợp đồng?
9. Có lý do thực tế để tạo abstraction mới, hay abstraction chỉ thêm một lớp chuyển tiếp?

Các câu hỏi này giúp xác định ranh giới nên đặt ở đâu và tránh việc phân loại phụ thuộc chỉ dựa trên tên công nghệ.

## 12. Ghi nhớ

- Phụ thuộc thiết yếu thể hiện nhu cầu, quy tắc hoặc bảo đảm mà thành phần cần để hoàn thành trách nhiệm.
- Phụ thuộc do cách triển khai xuất hiện khi thành phần phải biết chi tiết kỹ thuật không thuộc trách nhiệm của nó.
- Cùng một phụ thuộc có thể thiết yếu đối với adapter nhưng chỉ là chi tiết đối với chính sách nghiệp vụ sử dụng adapter.
- Encapsulation bảo vệ chi tiết và trạng thái; Dependency Inversion hướng chính sách vào hợp đồng phù hợp; Dependency Injection cung cấp đối tượng cộng tác từ bên ngoài.
- Adapter chuyển đổi giữa hợp đồng của ứng dụng và API, dữ liệu hoặc giao thức cụ thể.
- Phân tích tác động bằng một kịch bản thay đổi cụ thể cho biết phụ thuộc nào cần giữ và chi tiết nào nên được giới hạn.
- Kiểm thử chính sách, hợp đồng, adapter và quy tắc kiến trúc giúp ngăn chi tiết triển khai rò rỉ qua ranh giới.

Khi một công nghệ thay đổi, phần chịu trách nhiệm về công nghệ đó có thể cần sửa. Những thành phần khác chỉ nên thay đổi khi nhu cầu hoặc hợp đồng mà chúng thực sự dựa vào thay đổi.
