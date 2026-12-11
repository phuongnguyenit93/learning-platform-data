# Phân biệt ranh giới logic với cấu trúc thư mục

Khi mở một dự án phần mềm, ta thường nhìn thấy các thư mục như **controllers**, **services**, **repositories**, **models** hoặc **utils**. Cách sắp xếp này giúp tìm tệp nhanh hơn, nhưng không tự cho biết hệ thống được chia thành những thành phần logic nào, thành phần nào sở hữu quy tắc nghiệp vụ, hay một thay đổi có thể lan đến đâu.

**Ranh giới logic** mô tả cách trách nhiệm, dữ liệu, quy tắc và quyền phụ thuộc được phân chia giữa các thành phần. **Cấu trúc thư mục** mô tả cách tệp được đặt trên hệ thống lưu trữ. Hai thứ có thể hỗ trợ nhau, nhưng không đồng nhất. Một nhóm tệp nằm cùng thư mục có thể thuộc nhiều ranh giới logic; ngược lại, một thành phần logic có thể được triển khai bằng nhiều thư mục hoặc package.

Trong thiết kế liên kết lỏng, ranh giới logic quan trọng vì nó xác định phần nào được biết điều gì, ai sở hữu một quy tắc và nơi cần thay đổi khi triển khai đổi khác. Cấu trúc thư mục có ích khi phản ánh những ranh giới đó một cách nhất quán, nhưng chỉ đổi tên hoặc di chuyển thư mục không tự tạo ra sự phân tách trách nhiệm.

Bài học này giúp nhận diện ranh giới logic, phân biệt nó với cách tổ chức tệp, đánh giá một cấu trúc thư mục có đang phản ánh kiến trúc hay không, và chọn cách tổ chức mã nguồn để bảo vệ tính gắn kết cùng khả năng thay đổi độc lập.

## 1. Hai khái niệm khác nhau

### 1.1. Ranh giới logic

Ranh giới logic là đường phân chia có ý nghĩa trong thiết kế. Nó xác định:

- một thành phần chịu trách nhiệm về hành vi hoặc năng lực nào;
- dữ liệu và quy tắc nào thuộc quyền sở hữu của thành phần;
- thao tác nào được công bố cho bên khác sử dụng;
- những chi tiết nào phải được giữ bên trong;
- các thành phần được phép phụ thuộc vào nhau theo hướng nào;
- điều kiện và hợp đồng nào phải được giữ đúng khi triển khai thay đổi.

Ví dụ, trong một ứng dụng bán hàng, Inventory sở hữu số lượng hàng, quy tắc giữ chỗ và việc giải phóng hàng đã giữ. Checkout sở hữu quy trình đặt hàng và cần yêu cầu Inventory giữ chỗ trước khi xác nhận đơn. Đây là hai trách nhiệm logic khác nhau, dù cả hai có thể nằm trong cùng một ứng dụng và được triển khai trong cùng một tiến trình.

Ranh giới logic không nhất thiết phải tương ứng với một máy chủ, một tiến trình, một repository hay một thư mục. Nó có thể được thể hiện bằng module, package, namespace, lớp, API hoặc quy tắc kiến trúc trong mã nguồn.

### 1.2. Cấu trúc thư mục

Cấu trúc thư mục là cách nhóm và đặt tên các tệp trên hệ thống tệp. Nó giúp con người và công cụ:

- tìm mã nguồn theo một quy ước quen thuộc;
- phân loại tệp theo loại, chức năng, tầng hoặc miền;
- quản lý tài nguyên, cấu hình và mã kiểm thử;
- giới hạn phạm vi build, đóng gói hoặc phân phối nếu công cụ build hỗ trợ;
- điều hướng dự án và giảm xung đột khi nhiều người cùng làm việc.

Ví dụ:

~~~text
src/
    controllers/
    services/
    repositories/
    models/
    utils/
~~~

Nhìn vào cây thư mục này, ta biết dự án đang nhóm mã theo loại kỹ thuật. Nhưng chưa thể kết luận:

- Service nào sở hữu quy tắc tồn kho?
- Controller có thể gọi trực tiếp Repository của miền khác không?
- Repository có thể đọc và ghi bảng của mọi miền không?
- Thành phần thanh toán có phụ thuộc ngược vào Checkout không?
- Có thể thay đổi Inventory mà không ảnh hưởng đến các miền khác không?

Những câu hỏi đó liên quan đến ranh giới logic và hướng phụ thuộc. Tên thư mục chỉ cung cấp một phần thông tin về cách tổ chức.

## 2. Vì sao không nên đồng nhất thư mục với ranh giới logic?

Một thư mục có thể là nơi chứa tệp, nhưng không bảo đảm các tệp bên trong cùng sở hữu một trách nhiệm. Tương tự, việc đặt hai thành phần ở hai thư mục khác nhau không ngăn chúng phụ thuộc chặt vào nhau.

### 2.1. Cùng thư mục nhưng khác trách nhiệm

Giả sử thư mục **services** chứa:

~~~text
services/
    checkout_service.py
    inventory_service.py
    payment_service.py
    email_service.py
~~~

Các tệp cùng nằm trong một thư mục vì chúng đều có tên kết thúc bằng service. Tuy nhiên, chúng có thể đại diện cho các năng lực khác nhau, sở hữu dữ liệu khác nhau và có các lý do thay đổi khác nhau. Cùng thư mục không có nghĩa là cùng một thành phần logic hoặc được phép truy cập mọi chi tiết của nhau.

Nếu Checkout cần giữ chỗ hàng, nó nên sử dụng hợp đồng của Inventory. Việc hai tệp cùng nằm trong **services** không cho phép Checkout tự sửa trạng thái nội bộ của Inventory.

### 2.2. Khác thư mục nhưng vẫn liên kết chặt

Ngược lại, một dự án có thể tách tệp rất rõ:

~~~text
checkout/
    service.py
inventory/
    service.py
~~~

Nhưng Checkout vẫn import trực tiếp lớp nội bộ của Inventory, đọc bảng dữ liệu của Inventory và tự hiểu các mã trạng thái do Inventory sử dụng. Hai thư mục riêng không tạo ra một hợp đồng cộng tác. Thay đổi trong Inventory vẫn có thể buộc Checkout sửa theo.

### 2.3. Một ranh giới logic có thể trải qua nhiều thư mục

Một năng lực có thể cần mã nghiệp vụ, adapter, cấu hình, migration và kiểm thử:

~~~text
src/
    inventory/
        domain/
        application/
        adapters/
    platform/
        database/
        messaging/
tests/
    inventory/
        unit/
        integration/
~~~

Các phần này nằm ở nhiều vị trí vật lý nhưng có thể cùng phục vụ ranh giới Inventory. Chúng không nhất thiết có cùng quyền truy cập hoặc cùng hướng phụ thuộc: domain không nên phụ thuộc vào adapter cơ sở dữ liệu, trong khi adapter có thể phụ thuộc vào hợp đồng domain.

### 2.4. Di chuyển thư mục không tự thay đổi kiến trúc

Di chuyển một tệp từ **services/** sang **inventory/** có thể làm mã dễ tìm hơn. Tuy nhiên, nếu import, quyền truy cập, dữ liệu dùng chung và hợp đồng vẫn như cũ, kiến trúc logic gần như không đổi.

Ngược lại, một thay đổi kiến trúc có thể cần sửa chữ ký API, quyền truy cập, hướng phụ thuộc, vị trí sở hữu dữ liệu và kiểm thử. Nó có thể đồng thời dẫn đến việc sắp xếp lại thư mục, nhưng di chuyển tệp chỉ là một phần của thay đổi.

## 3. Ranh giới logic được xác định bằng điều gì?

Để nhận diện một ranh giới, hãy xem xét nhiều yếu tố cùng lúc thay vì chỉ nhìn tên package hoặc vị trí tệp.

### 3.1. Trách nhiệm và mục đích

Một thành phần logic nên có mục đích dễ diễn đạt. Ví dụ:

- Checkout điều phối việc đặt hàng.
- Inventory quản lý tồn kho và giữ chỗ.
- Payment quản lý việc ủy quyền và thu tiền.
- Notification chuyển thông báo qua các kênh.

Nếu một thành phần vừa quản lý tồn kho, vừa tính tiền, vừa gửi email và vừa định dạng trang hiển thị, nó có thể đang tập hợp nhiều trách nhiệm không cùng một lý do thay đổi.

Một câu mô tả hữu ích là: “Thành phần này sở hữu quy tắc nào và bảo đảm điều gì cho người sử dụng?” Nếu câu trả lời chỉ là “nó chứa các lớp service” hoặc “nó nằm trong thư mục chung”, ranh giới logic chưa được xác định rõ.

### 3.2. Quyền sở hữu dữ liệu và bất biến

Ranh giới thường gắn với dữ liệu mà một thành phần chịu trách nhiệm duy trì. Chủ sở hữu dữ liệu cần bảo vệ các bất biến, kiểm soát cách dữ liệu được thay đổi và công bố các thao tác hợp lệ.

Ví dụ, Inventory sở hữu số lượng khả dụng và quy tắc giữ chỗ. Checkout có thể yêu cầu giữ chỗ, nhưng không nên tự đọc nhiều bảng nội bộ rồi tự trừ số lượng. Nếu nhiều thành phần cùng ghi dữ liệu tồn kho, chúng có thể thực hiện quy tắc khác nhau và làm hỏng tính nhất quán.

Quyền sở hữu không nhất thiết đồng nghĩa với quyền sở hữu một bảng cơ sở dữ liệu riêng. Trong một ứng dụng đơn khối, nhiều thành phần logic có thể dùng chung một cơ sở dữ liệu vật lý. Điều quan trọng là quyền ghi, quy tắc và cách truy cập được kiểm soát theo ranh giới.

### 3.3. Hợp đồng công khai

Một ranh giới logic cần có cách cộng tác được xác định. Hợp đồng có thể là:

- một interface hoặc tập phương thức;
- một API mô-đun;
- một kiểu dữ liệu hoặc sự kiện được công bố;
- một giao thức dịch vụ;
- một tập thao tác nghiệp vụ và kết quả có ý nghĩa.

Hợp đồng nên thể hiện nhu cầu của bên sử dụng và bảo đảm của bên cung cấp. Nó không nên buộc bên sử dụng biết cấu trúc nội bộ, tên bảng hoặc cách một thư viện cụ thể hoạt động.

Ví dụ, Checkout cần khả năng giữ chỗ:

~~~python
class InventoryPort:
    def reserve(self, sku: str, quantity: int):
        """Giữ chỗ số lượng hàng theo hợp đồng Inventory."""
        raise NotImplementedError
~~~

Checkout chỉ cần biết thao tác giữ chỗ và kết quả nghiệp vụ. Cách Inventory tính tồn kho, lưu dữ liệu hoặc giao tiếp với nhà cung cấp được giữ phía sau ranh giới.

### 3.4. Hướng phụ thuộc

Ranh giới logic cũng thể hiện thành phần nào được phép biết thành phần nào. Nếu mã nghiệp vụ phụ thuộc vào framework, SDK hoặc adapter cụ thể, chi tiết triển khai có thể lan vào phần có lý do thay đổi khác.

Một hướng phụ thuộc thường phù hợp là:

~~~text
Chính sách nghiệp vụ
        |
        v
Hợp đồng cần thiết
        ^
        |
Adapter / chi tiết hạ tầng
~~~

Mũi tên biểu diễn quan hệ phụ thuộc mã nguồn: chính sách và adapter cùng biết hợp đồng; chính sách không cần biết adapter cụ thể. Việc lắp ráp các thành phần diễn ra ở một điểm phù hợp của ứng dụng.

Hướng phụ thuộc cần được xác nhận bằng import, module reference, package visibility hoặc quy tắc kiến trúc. Tách thư mục mà không kiểm soát hướng phụ thuộc chỉ tạo ra ranh giới trực quan.

### 3.5. Lý do thay đổi và khả năng kiểm thử

Các phần có cùng lý do thay đổi thường có thể thuộc một ranh giới logic. Ví dụ, quy tắc giữ chỗ thay đổi theo chính sách tồn kho; cách kết nối cơ sở dữ liệu thay đổi theo hạ tầng. Hai loại thay đổi này không nhất thiết nên buộc cùng một nhóm mã phải sửa.

Một ranh giới tốt cũng cho phép kiểm thử trách nhiệm của nó tương đối độc lập. Có thể kiểm thử quy tắc Checkout bằng fake InventoryPort; kiểm thử adapter Inventory bằng contract test hoặc integration test với hệ thống kho.

Nếu muốn kiểm thử một quy tắc đơn giản mà phải khởi tạo toàn bộ ứng dụng, cơ sở dữ liệu, SDK và mạng, cần xem lại những phụ thuộc đang đi qua ranh giới đó.

## 4. Hai cách tổ chức thư mục phổ biến

Không có một cách sắp xếp thư mục phù hợp cho mọi dự án. Hai kiểu thường gặp là nhóm theo loại kỹ thuật và nhóm theo miền hoặc tính năng. Chúng có ưu điểm và giới hạn riêng.

### 4.1. Nhóm theo loại kỹ thuật

~~~text
src/
    controllers/
        checkout_controller.py
        inventory_controller.py
    services/
        checkout_service.py
        inventory_service.py
    repositories/
        checkout_repository.py
        inventory_repository.py
    models/
        order.py
        stock.py
~~~

Ưu điểm:

- Người quen với kiến trúc phân tầng có thể tìm nhanh loại tệp.
- Các quy ước chung cho controller, service hoặc repository dễ được áp dụng.
- Phù hợp với ứng dụng nhỏ, ít miền nghiệp vụ và cấu trúc tương đối đồng nhất.

Giới hạn:

- Mã của một năng lực bị phân tán qua nhiều thư mục.
- Khi thay đổi một ca sử dụng, người phát triển phải lần theo nhiều tầng và nhiều nơi.
- Thư mục chung có thể trở thành nơi chứa các lớp không liên quan.
- Tên tầng không thể hiện quyền sở hữu dữ liệu và hợp đồng giữa các miền.
- Một controller có thể dễ dàng gọi repository của miền khác nếu không có quy tắc bảo vệ.

Kiểu tổ chức này không sai. Nó chỉ cần các quy tắc kiến trúc bổ sung để làm rõ trách nhiệm và hướng phụ thuộc. Khi dự án lớn dần, các nhóm mã theo miền có thể được tách thành package hoặc module rõ hơn.

### 4.2. Nhóm theo miền hoặc tính năng

~~~text
src/
    checkout/
        api/
        application/
        domain/
        adapters/
    inventory/
        api/
        application/
        domain/
        adapters/
    payment/
        api/
        application/
        domain/
        adapters/
    shared/
        observability/
        time/
~~~

Ưu điểm:

- Mã liên quan đến một năng lực nằm gần nhau.
- Quy tắc và mô hình của từng miền dễ được nhận diện.
- Thay đổi trong một miền thường có phạm vi tìm kiếm rõ hơn.
- Có thể tiến tới kiểm soát quyền truy cập và build theo module.
- Dễ giao quyền sở hữu cho nhóm phụ trách một năng lực.

Giới hạn:

- Có thể lặp lại một số cấu trúc thư mục trong từng miền.
- Thư mục **shared** dễ trở thành nơi gom mọi thứ không biết đặt ở đâu.
- Việc nhóm theo miền không tự động bảo đảm các miền không import chi tiết nội bộ của nhau.
- Một miền có thể bị tách quá nhỏ dù không có lý do thay đổi độc lập.

Tổ chức theo miền thường hữu ích khi dự án có nhiều năng lực nghiệp vụ và mỗi năng lực có mô hình, quy tắc hoặc nhịp thay đổi riêng. Tuy nhiên, cần kiểm soát API công khai và phụ thuộc giữa các miền để tránh tạo ra một mạng import tùy tiện.

### 4.3. So sánh nhanh

| Tiêu chí | Nhóm theo loại kỹ thuật | Nhóm theo miền hoặc tính năng |
|---|---|---|
| Điểm nhóm chính | Controller, service, repository, model | Checkout, Inventory, Payment |
| Tìm toàn bộ mã của một năng lực | Thường phải đi qua nhiều thư mục | Thường tập trung trong một khu vực |
| Nhìn thấy quyền sở hữu nghiệp vụ | Có thể khó nhận ra | Thường rõ hơn |
| Tái sử dụng hạ tầng chung | Có thể thuận tiện | Có thể đặt ở module hạ tầng có chủ đích |
| Nguy cơ phổ biến | Thư mục tầng kỹ thuật quá rộng | Shared phình to hoặc các miền phụ thuộc tùy tiện |
| Phù hợp khi | Ứng dụng nhỏ, cấu trúc đồng nhất | Nhiều miền, trách nhiệm và nhịp thay đổi khác nhau |

Có thể kết hợp hai cách: nhóm cấp cao theo miền, bên trong mỗi miền chia các tầng kỹ thuật cần thiết. Mức độ chia nhỏ nên dựa vào nhu cầu thực tế, không phải số lượng thư mục mong muốn.

## 5. Ví dụ: cùng một cây thư mục, hai kiến trúc khác nhau

Hãy xem hai dự án cùng có cấu trúc:

~~~text
src/
    checkout/
        service.py
    inventory/
        service.py
    infrastructure/
        database.py
~~~

Tên thư mục giống nhau nhưng cách phụ thuộc có thể rất khác.

**Trường hợp A: ranh giới chỉ tồn tại trên tên thư mục**

~~~python
# checkout/service.py
from inventory.service import InventoryService
from infrastructure.database import connection

class CheckoutService:
    def place_order(self, sku, quantity):
        inventory = InventoryService(connection)
        stock = inventory.read_stock_row(sku)
        if stock["available_count"] < quantity:
            return "out_of_stock"
        connection.execute(
            "UPDATE stock SET available_count = available_count - ?",
            [quantity],
        )
        return "confirmed"
~~~

Checkout biết lớp nội bộ của Inventory, cấu trúc dòng dữ liệu và kết nối cơ sở dữ liệu. Nó còn tự thực hiện cập nhật tồn kho. Dù các tệp nằm trong thư mục riêng, quyền sở hữu và bất biến của Inventory bị phá vỡ.

**Trường hợp B: ranh giới logic được bảo vệ**

~~~python
# checkout/service.py
class CheckoutService:
    def __init__(self, inventory):
        self._inventory = inventory

    def place_order(self, sku, quantity):
        result = self._inventory.reserve(sku, quantity)
        if result.is_reserved:
            return "confirmed"
        return "out_of_stock"

# inventory/api.py
class Inventory:
    def reserve(self, sku, quantity):
        # Kiểm tra và cập nhật tồn kho bên trong Inventory.
        ...
~~~

Trong trường hợp B, Checkout chỉ gọi thao tác công khai. Inventory giữ quyền kiểm soát quy tắc tồn kho. Adapter cơ sở dữ liệu có thể thay đổi cách lưu trữ miễn là hợp đồng được duy trì.

Hai ví dụ có thể dùng cùng tên thư mục. Điều tạo nên khác biệt kiến trúc là trách nhiệm, quyền sở hữu dữ liệu, hợp đồng và hướng phụ thuộc.

## 6. Cấu trúc thư mục có thể hỗ trợ ranh giới logic như thế nào?

Sau khi xác định ranh giới logic, ta có thể tổ chức thư mục để người đọc nhìn thấy và duy trì nó.

### 6.1. Đặt mã theo chủ sở hữu

Đưa mô hình, quy tắc và thao tác công khai về gần thành phần sở hữu chúng. Ví dụ, logic giữ chỗ và kiểu kết quả của Inventory nên nằm trong phạm vi Inventory, thay vì rải ở một thư mục **common** hoặc trong Checkout.

Một bố cục minh họa:

~~~text
src/
    inventory/
        domain/
            stock.py
            reservation.py
        application/
            reserve_stock.py
        ports/
            stock_repository.py
        adapters/
            postgres_stock_repository.py
        public_api.py
    checkout/
        domain/
        application/
        ports/
        adapters/
~~~

Trong đó:

- **domain/** chứa mô hình và quy tắc thuộc miền;
- **application/** điều phối ca sử dụng;
- **ports/** mô tả khả năng cộng tác cần hoặc được cung cấp;
- **adapters/** kết nối với công nghệ và hệ thống bên ngoài;
- **public_api.py** xác định điểm vào công khai nếu dự án chọn cách xuất API qua một module.

Đây là một ví dụ tổ chức, không phải cấu trúc bắt buộc. Có dự án đặt port trong application, có dự án dùng interface của ngôn ngữ hoặc module declaration để công bố API. Điều quan trọng là người sử dụng biết đâu là hợp đồng được hỗ trợ và đâu là chi tiết nội bộ.

### 6.2. Giới hạn phần được công bố

Một thư mục **internal/** hoặc **private/** có thể giúp người đọc nhận biết mã không dành cho bên ngoài, nhưng tên gọi không đủ để cưỡng chế quyền truy cập. Hãy tận dụng cơ chế của ngôn ngữ và công cụ build:

- package-private hoặc visibility modifier;
- module export và module descriptor;
- package entry point công khai;
- quy tắc import hoặc dependency rule;
- kiểm tra kiến trúc trong CI.

Nếu ngôn ngữ không hỗ trợ đóng gói ở cấp thư mục, có thể dùng API façade, quy ước package và kiểm thử kiến trúc để bảo vệ ranh giới. Cần hiểu giới hạn của cơ chế được chọn: một quy ước đặt tên có thể giúp con người nhưng không ngăn mã nguồn vi phạm.

### 6.3. Không để thư mục shared trở thành nơi sở hữu mơ hồ

Thư mục **shared**, **common** hoặc **utils** thường bắt đầu với các hàm thực sự dùng chung. Theo thời gian, nó có thể chứa:

- quy tắc nghiệp vụ của nhiều miền;
- mô hình dữ liệu dùng chung chỉ vì tiện import;
- helper chỉ có một người sử dụng;
- adapter hạ tầng;
- các lớp phụ thuộc vòng vào module nghiệp vụ.

Khi đó, shared trở thành một miền không có chủ sở hữu rõ ràng. Một thay đổi nhỏ có thể ảnh hưởng đến nhiều thành phần và khó xác định ai chịu trách nhiệm.

Trước khi đưa mã vào shared, hãy hỏi:

- Có nhiều bên thực sự cần cùng một khái niệm hay chỉ có vài dòng mã giống nhau?
- Ai sở hữu ý nghĩa và quy tắc của khái niệm đó?
- Các bên có cùng lý do thay đổi và cùng vòng đời không?
- Việc chia sẻ có làm các miền phụ thuộc vào mô hình của nhau không?

Nếu hai miền chỉ có cấu trúc dữ liệu trông giống nhau nhưng ý nghĩa khác nhau, chúng nên có mô hình riêng và chuyển đổi tại ranh giới. Tránh ép chúng dùng chung một kiểu chỉ để giảm số tệp.

### 6.4. Tách cấu hình và thành phần lắp ráp

Việc tạo đối tượng cụ thể, đọc cấu hình và nối adapter thường phù hợp với composition root hoặc module khởi động ứng dụng:

~~~text
src/
    bootstrap/
        application.py
    checkout/
    inventory/
    infrastructure/
~~~

Module khởi động có thể biết cả Checkout, adapter Inventory, cấu hình và SDK. Đây là nơi cần biết các chi tiết để lắp ráp hệ thống. Các chính sách nghiệp vụ không cần tự đọc cấu hình hoặc tạo adapter cụ thể.

Đặt mã lắp ráp vào một vị trí có chủ đích giúp cấu trúc thư mục thể hiện được vai trò của nó. Tuy nhiên, composition root không nên trở thành nơi chứa quy tắc nghiệp vụ.

## 7. Khi nào cần module hoặc package thực sự?

Thư mục chỉ là nhóm vật lý. Một module hoặc package có thể tạo ra ranh giới kỹ thuật mạnh hơn nếu ngôn ngữ và hệ thống build hỗ trợ kiểm soát API, quyền truy cập và phụ thuộc.

### 7.1. Module trong cùng một ứng dụng

Một module có thể công bố API nhỏ và giữ phần còn lại ở phạm vi nội bộ. Bên sử dụng import module công khai; module không công khai không được xem là hợp đồng ổn định.

Ví dụ, module Inventory có thể công bố:

~~~python
# inventory/public_api.py
from inventory.application.reserve_stock import reserve_stock
from inventory.domain.reservation import ReservationResult

__all__ = ["reserve_stock", "ReservationResult"]
~~~

Bên sử dụng gọi:

~~~python
from inventory.public_api import reserve_stock
~~~

Việc dùng **__all__** trong ví dụ Python hỗ trợ chỉ ra các tên dự kiến được xuất khi dùng import dạng sao; nó không phải cơ chế bảo mật hoặc giới hạn import tuyệt đối. Muốn bảo vệ ranh giới thật sự, cần kết hợp quy ước package, kiểm tra kiến trúc và cấu trúc module phù hợp.

### 7.2. Module build độc lập

Trong một số hệ sinh thái, module build có thể có:

- dependency được khai báo riêng;
- API công khai và phần triển khai nội bộ;
- quy tắc biên dịch hoặc đóng gói;
- kiểm thử và tài nguyên riêng;
- phiên bản hoặc quy trình phát hành riêng nếu cần.

Đây là một mức tách biệt kỹ thuật mạnh hơn thư mục thông thường. Tuy vậy, hai module build độc lập vẫn có thể liên kết chặt qua hợp đồng không ổn định hoặc yêu cầu triển khai đồng thời. Việc tách build không thay thế việc thiết kế hợp đồng.

### 7.3. Ranh giới dịch vụ

Nếu một năng lực cần triển khai và vận hành độc lập, ranh giới logic có thể được hiện thực thành dịch vụ riêng. Khi đó, hợp đồng chuyển từ API trong tiến trình sang giao tiếp qua mạng hoặc thông điệp.

Ranh giới dịch vụ cần xác định quyền sở hữu dữ liệu, schema, ngữ nghĩa, xác thực, timeout, thử lại và cách xử lý sự kiện trùng hoặc trễ. Chỉ tạo một thư mục riêng hoặc deploy thành hai tiến trình không đủ để hình thành một ranh giới dịch vụ tốt.

Không nên tách dịch vụ chỉ vì muốn có một thư mục hoặc một repository riêng. Tách dịch vụ làm tăng chi phí vận hành, giao tiếp phân tán và xử lý lỗi. Chỉ chọn mức này khi có lý do về quyền sở hữu, quy mô, bảo mật hoặc nhịp phát triển độc lập.

## 8. Những sai lầm thường gặp

### 8.1. Tin rằng mỗi thư mục là một module độc lập

Một thư mục có thể chứa nhiều trách nhiệm, và các tệp trong đó có thể import lẫn nhau không giới hạn. Hãy xác định API, quyền sở hữu và hướng phụ thuộc trước khi coi thư mục là ranh giới logic.

### 8.2. Tách thư mục theo danh từ mà không xác định trách nhiệm

Các thư mục **manager**, **helper**, **handler** hoặc **utils** thường quá chung. Chúng gom mã theo tên gọi hoặc vai trò kỹ thuật nhưng không làm rõ ai sở hữu quy tắc. Hãy đặt thành phần theo năng lực hoặc trách nhiệm mà nó thực sự thực hiện.

### 8.3. Tạo một thư mục cho mọi lớp

Chia nhỏ quá mức làm cây thư mục sâu, nhiều tệp cấu hình và khó lần theo một ca sử dụng. Ranh giới cần có lý do về trách nhiệm hoặc thay đổi độc lập; không cần tạo thư mục riêng cho mọi lớp.

### 8.4. Dùng shared để giải quyết mọi phụ thuộc

Di chuyển kiểu dữ liệu hoặc helper sang shared có thể làm lỗi import biến mất nhưng tạo ra một điểm phụ thuộc rộng hơn. Hãy xác định khái niệm có thực sự chung và ai sở hữu ngữ nghĩa của nó.

### 8.5. Dựa vào tên thư mục để kiểm soát kiến trúc

Tên **internal** không ngăn module khác import vào; tên **domain** không đảm bảo không phụ thuộc framework. Cần cơ chế kiểm tra phù hợp với ngôn ngữ, build system hoặc CI.

### 8.6. Đổi cấu trúc thư mục nhưng giữ nguyên phụ thuộc sai

Di chuyển tệp không làm thay đổi quyền truy cập dữ liệu, hợp đồng hoặc hướng phụ thuộc. Nếu mục tiêu là giảm liên kết, phải sửa cả mối quan hệ logic và kiểm thử để bảo vệ nó.

## 9. Kiểm thử ranh giới logic

Ranh giới logic cần được bảo vệ bằng kiểm thử ở nhiều mức.

| Kiểm thử | Điều cần xác nhận | Ví dụ |
|---|---|---|
| Unit test | Quy tắc bên trong một thành phần | Inventory không giữ chỗ số lượng âm |
| Test với fake | Thành phần chỉ cần hợp đồng công khai | Checkout xử lý đúng kết quả từ InventoryPort |
| Contract test | Hai phía hiểu cùng hợp đồng | Adapter chuyển phản hồi nhà cung cấp thành ReservationResult đúng |
| Architecture test | Hướng phụ thuộc được tuân thủ | Checkout không import lớp nội bộ hoặc SDK của Inventory |
| Integration test | Các adapter hoạt động với hạ tầng thật | Repository lưu và đọc lại dữ liệu theo quy tắc Inventory |

Một số quy tắc kiến trúc có thể được tự động hóa:

- Domain không import framework web hoặc package database.
- Checkout chỉ truy cập API công khai của Inventory.
- Adapter có thể phụ thuộc vào port, nhưng domain không phụ thuộc ngược vào adapter.
- Không có phụ thuộc vòng giữa các module nghiệp vụ.
- Chỉ module bootstrap được phép tạo các adapter cụ thể.

Ví dụ minh họa một quy tắc import bằng Python:

~~~python
# Pseudocode cho một architecture test
def test_checkout_does_not_import_inventory_internals():
    imports = collect_imports("src/checkout")

    forbidden = [
        "inventory.adapters",
        "inventory.infrastructure",
        "inventory.repositories.internal",
    ]

    assert not any(
        import_name.startswith(prefix)
        for import_name in imports
        for prefix in forbidden
    )
~~~

Đây là mã giả mô tả ý tưởng; dự án thực tế cần dùng parser hoặc công cụ phân tích import phù hợp. Danh sách cấm nên dựa trên ranh giới đã thống nhất, không cấm tùy tiện mọi import giữa các miền.

Kiểm thử kiến trúc có thể phát hiện vi phạm khi mã nguồn phát triển. Tuy nhiên, nó không thay thế review thiết kế: một module có thể chỉ import API công khai nhưng API đó vẫn quá rộng hoặc chứa ý nghĩa không rõ ràng.

## 10. Quy trình thiết kế ranh giới trước khi sắp xếp thư mục

Khi bắt đầu một module mới hoặc tái cấu trúc dự án, hãy thực hiện theo trình tự:

1. **Xác định năng lực:** thành phần cần cung cấp khả năng gì cho người sử dụng?
2. **Xác định chủ sở hữu:** dữ liệu, bất biến và quy tắc nào thuộc về thành phần?
3. **Xác định hợp đồng:** bên ngoài được yêu cầu thao tác gì và nhận kết quả nào?
4. **Xác định phần nội bộ:** thuật toán, lưu trữ, framework và adapter nào cần được che giấu?
5. **Xác định hướng phụ thuộc:** thành phần nào được phép biết hợp đồng hoặc chi tiết của thành phần khác?
6. **Chọn cơ chế bảo vệ:** module visibility, API công khai, dependency rule hoặc architecture test nào có thể thực thi quy tắc?
7. **Tổ chức thư mục:** đặt các tệp sao cho người phát triển dễ tìm chủ sở hữu, API và phần triển khai.
8. **Kiểm thử:** xác nhận hành vi, hợp đồng và các giới hạn phụ thuộc.

Trình tự này giúp cấu trúc thư mục phục vụ kiến trúc đã xác định. Nếu dự án đã có cấu trúc thư mục, ta vẫn có thể dùng các bước trên để đánh giá và cải thiện dần, không cần tái cấu trúc toàn bộ cùng lúc.

## 11. Checklist review

Khi review một thay đổi liên quan đến cấu trúc mã nguồn, hãy hỏi:

- Ranh giới logic của thành phần được mô tả bằng trách nhiệm nào?
- Ai sở hữu dữ liệu và bất biến?
- API nào là công khai, phần nào là nội bộ?
- Bên sử dụng có đang import chi tiết triển khai hoặc truy cập dữ liệu nội bộ không?
- Hướng phụ thuộc có phù hợp với chính sách nghiệp vụ không?
- Cấu trúc thư mục có giúp nhận ra chủ sở hữu và nơi đặt adapter không?
- Thư mục shared có chứa quy tắc không rõ chủ sở hữu không?
- Có kiểm thử nào ngăn import hoặc phụ thuộc vòng ngoài ý muốn không?
- Nếu chỉ di chuyển một thư mục, kiến trúc logic có thực sự thay đổi không?
- Nếu thay một công nghệ bên dưới, những module nào cần sửa và vì sao?

Checklist này giúp review dựa trên quan hệ thực tế trong mã nguồn, thay vì đánh giá một cấu trúc chỉ vì nó giống một mẫu thư mục quen thuộc.

## 12. Ghi nhớ

- Ranh giới logic xác định trách nhiệm, quyền sở hữu dữ liệu, hợp đồng công khai và hướng phụ thuộc.
- Cấu trúc thư mục chỉ tổ chức vị trí vật lý của tệp; tên thư mục không tự tạo ra ranh giới kiến trúc.
- Các tệp cùng thư mục vẫn có thể thuộc nhiều trách nhiệm; một thành phần logic cũng có thể trải qua nhiều thư mục.
- Tổ chức theo loại kỹ thuật và theo miền đều có thể phù hợp, tùy quy mô, trách nhiệm và nhịp thay đổi của dự án.
- Encapsulation, API công khai, module visibility và quy tắc phụ thuộc giúp bảo vệ ranh giới.
- Architecture test có thể ngăn import nội bộ, phụ thuộc vòng và hướng phụ thuộc sai.
- Hãy xác định ranh giới logic trước, sau đó chọn cấu trúc thư mục giúp người phát triển nhìn thấy và duy trì ranh giới đó.

Một cấu trúc thư mục tốt giúp ta tìm mã nhanh hơn. Một ranh giới logic tốt giúp ta biết mã nào nên thay đổi, mã nào cần được bảo vệ và các thành phần nên cộng tác với nhau qua hợp đồng nào.
