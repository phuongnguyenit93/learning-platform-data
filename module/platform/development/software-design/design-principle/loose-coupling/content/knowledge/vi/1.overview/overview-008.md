# Phân biệt liên kết ở cấp hàm, đối tượng, mô-đun và dịch vụ

Trong một hệ thống phần mềm, các phần không hoạt động riêng lẻ. Hàm gọi hàm khác, đối tượng cộng tác với đối tượng, mô-đun sử dụng API của mô-đun khác và dịch vụ trao đổi dữ liệu qua mạng. Những mối quan hệ đó tạo nên **liên kết (coupling)**.

Liên kết là điều bình thường và cần thiết. Vấn đề xuất hiện khi một thành phần phụ thuộc quá nhiều vào chi tiết triển khai, cấu trúc dữ liệu, thứ tự thực hiện hoặc vòng đời của thành phần khác. Khi đó, một thay đổi nhỏ có thể buộc nhiều nơi phải thay đổi theo, làm tăng chi phí bảo trì và kiểm thử.

Bài học này phân biệt liên kết ở bốn cấp: hàm, đối tượng, mô-đun và dịch vụ. Ở mỗi cấp, ta sẽ xem thành phần phụ thuộc vào điều gì, dấu hiệu liên kết chặt, cách làm rõ hợp đồng cộng tác và cách kiểm tra ranh giới. Mục tiêu là giảm tác động dây chuyền khi thay đổi mà vẫn giữ các phụ thuộc cần thiết, dễ hiểu.

## 1. Hiểu đúng về liên kết

Hai thành phần có liên kết khi một thành phần cần biết hoặc dựa vào điều gì đó thuộc về thành phần kia để hoàn thành công việc. Mức độ liên kết không chỉ phụ thuộc vào số lượng lời gọi. Một hàm có thể gọi nhiều hàm nhỏ qua hợp đồng ổn định mà vẫn dễ thay đổi; ngược lại, chỉ một lời gọi cũng có thể tạo liên kết chặt nếu bên gọi phải biết cấu trúc nội bộ hoặc trạng thái riêng của bên được gọi.

Hãy xem xét năm câu hỏi:

- **Phụ thuộc vào điều gì?** Tên hàm, kiểu dữ liệu, lớp cụ thể, cấu trúc bảng, định dạng thông điệp hay quy tắc nghiệp vụ?
- **Phụ thuộc sâu đến đâu?** Chỉ cần biết một thao tác công khai hay phải truy cập nhiều chi tiết bên trong?
- **Phụ thuộc vào thời điểm nào?** Chỉ cần kết quả hay còn phải gọi theo đúng thứ tự, trong một khoảng thời gian nhất định?
- **Thay đổi lan đến đâu?** Khi một chi tiết thay đổi, có bao nhiêu thành phần phải sửa hoặc triển khai lại?
- **Có thể kiểm tra riêng không?** Ta có thể thay thế thành phần cộng tác bằng một bản giả lập tuân thủ hợp đồng để kiểm thử không?

Không nên đồng nhất liên kết với tính gắn kết (cohesion). **Liên kết** nói về quan hệ giữa các thành phần; **gắn kết** nói về mức độ các trách nhiệm bên trong một thành phần cùng phục vụ một mục đích. Thiết kế tốt thường hướng tới gắn kết cao trong từng thành phần và liên kết vừa đủ, có hợp đồng rõ ràng giữa các thành phần.

Bốn cấp dưới đây mô tả nơi mối quan hệ được hình thành. Chúng không phải thang điểm tuyệt đối từ xấu đến tốt: một hàm có thể được thiết kế tốt hoặc kém; một dịch vụ riêng biệt vẫn có thể liên kết rất chặt với dịch vụ khác.

## 2. Liên kết ở cấp hàm

Ở cấp hàm, liên kết hình thành qua **chữ ký hàm và cách hàm được gọi**: tham số đầu vào, kiểu trả về, ngoại lệ, tác dụng phụ và các giả định về thứ tự thực hiện.

Ví dụ, hàm tính phí giao hàng có thể nhận khối lượng và mức giá đã tra theo khu vực:

~~~python
from decimal import Decimal

def calculate_shipping_fee(
    weight_kg: Decimal,
    zone_rate: Decimal,
) -> Decimal:
    return weight_kg * zone_rate
~~~

Hàm nhận dữ liệu tường minh và trả về kết quả. Người gọi chịu trách nhiệm lấy cấu hình hoặc bảng giá rồi truyền vào. Có thể kiểm thử hàm bằng các giá trị đầu vào mà không cần khởi tạo cơ sở dữ liệu, gọi mạng hay thay đổi trạng thái toàn cục.

Ngược lại, hàm sau có nhiều phụ thuộc ẩn:

~~~python
def calculate_shipping_fee(order):
    zone = application_settings.DEFAULT_ZONE
    rate = legacy_shipping_sdk.get_rate(
        order.destination,
        zone,
    )
    audit_log.write("shipping fee calculated")
    return rate * order.weight
~~~

Muốn hiểu hoặc kiểm thử hàm này, người đọc phải biết cấu hình toàn cục, SDK cụ thể, cấu trúc của đối tượng order và cơ chế ghi log. Thay đổi cách lấy cấu hình hoặc thay SDK có thể buộc phải sửa hàm, dù quy tắc tính phí không đổi.

### Dấu hiệu và cách giảm liên kết ở cấp hàm

- **Tham số không liên quan hoặc quá nhiều cờ điều khiển:** một hàm nhận nhiều tham số tùy chọn như is_member, use_new_rate, skip_validation có thể đang gánh nhiều nhánh trách nhiệm. Hãy nhóm dữ liệu có ý nghĩa, tách các chính sách khác nhau hoặc tạo các hàm chuyên biệt khi hành vi thực sự khác nhau.
- **Trạng thái toàn cục và tác dụng phụ ẩn:** đọc biến toàn cục, ghi tệp, truy cập cơ sở dữ liệu hoặc gọi mạng khiến kết quả phụ thuộc vào môi trường. Hãy truyền dữ liệu hoặc một cổng thao tác cần thiết qua tham số; đặt tác dụng phụ ở lớp điều phối phù hợp.
- **Hợp đồng đầu vào/đầu ra mơ hồ:** trả về giá trị có nhiều ý nghĩa hoặc để lỗi phát sinh không có quy ước khiến bên gọi phải đoán. Hãy dùng kiểu dữ liệu, kết quả hoặc ngoại lệ có ý nghĩa và mô tả rõ điều kiện thất bại.
- **Phụ thuộc vào thứ tự gọi không được thể hiện:** hàm B chỉ chạy đúng sau hàm A nhưng hợp đồng không nói điều đó. Hãy gộp quy trình vào một thao tác điều phối hoặc biểu diễn trạng thái cần thiết một cách tường minh.

Không cần biến mọi hàm thành hàm thuần. Hàm ghi dữ liệu hoặc gửi thông điệp vẫn có thể có hợp đồng rõ ràng. Điều quan trọng là làm cho đầu vào, kết quả và tác dụng phụ có thể nhận biết được từ ranh giới hàm.

## 3. Liên kết ở cấp đối tượng

Ở cấp đối tượng, liên kết hình thành qua **tham chiếu, phương thức, trạng thái và vòng đời của các đối tượng cộng tác**. Một đối tượng có thể giữ tham chiếu đến đối tượng khác, gọi phương thức của nó, kế thừa lớp của nó hoặc dựa vào trạng thái mà đối tượng kia quản lý.

Ví dụ, một đối tượng Checkout có thể trực tiếp tạo và sử dụng lớp cụ thể của nhà cung cấp kho:

~~~python
class Checkout:
    def __init__(self):
        self.inventory = LegacyWarehouseClient("warehouse-a")

    def place_order(self, sku, quantity):
        return self.inventory.reserve_stock(sku, quantity)
~~~

Checkout tự chọn nhà cung cấp và tự tạo client. Khi đổi nhà cung cấp, thay cách xác thực hoặc muốn kiểm thử trường hợp kho hết hàng, ta phải can thiệp vào Checkout. Lớp nghiệp vụ đang biết chi tiết triển khai của hệ thống kho.

Có thể làm rõ hợp đồng cộng tác bằng một giao diện nhỏ và tiêm phụ thuộc từ bên ngoài:

~~~python
from typing import Protocol

class InventoryPort(Protocol):
    def reserve(self, sku: str, quantity: int) -> bool:
        ...

class Checkout:
    def __init__(self, inventory: InventoryPort):
        self._inventory = inventory

    def place_order(self, sku: str, quantity: int) -> bool:
        return self._inventory.reserve(sku, quantity)
~~~

Một adapter cho hệ thống kho thật và một đối tượng giả lập trong kiểm thử đều có thể thực hiện InventoryPort. Checkout chỉ cần biết thao tác reserve cùng ý nghĩa của kết quả; nó không cần biết thư viện, giao thức hoặc cách tạo kết nối của kho.

### Encapsulation, Dependency Inversion và Dependency Injection

Ba kỹ thuật thường phối hợp để giảm liên kết ở cấp đối tượng:

1. **Encapsulation (đóng gói):** giữ trạng thái và chi tiết triển khai bên trong đối tượng; cung cấp một tập phương thức công khai có ý nghĩa. Bên ngoài yêu cầu đối tượng thực hiện một hành vi thay vì tự sửa các trường nội bộ của nó. Đóng gói tốt giúp thay đổi cấu trúc bên trong mà không làm thay đổi người sử dụng.
2. **Dependency Inversion (đảo ngược phụ thuộc):** chính sách nghiệp vụ cấp cao không nên phụ thuộc trực tiếp vào chi tiết hạ tầng cấp thấp. Cả hai cùng phụ thuộc vào một hợp đồng trừu tượng phù hợp với nhu cầu của chính sách. Ví dụ, Checkout cần khả năng giữ chỗ hàng tồn kho; nó không cần phụ thuộc vào lớp SDK của một nhà cung cấp cụ thể.
3. **Dependency Injection (tiêm phụ thuộc):** cung cấp đối tượng cộng tác từ bên ngoài, thường tại nơi khởi tạo hoặc composition root của ứng dụng. Đây là cách lắp ráp phụ thuộc trong lúc chạy. Tiêm phụ thuộc giúp thay adapter thật bằng adapter giả lập, nhưng tự nó không đảm bảo thiết kế tốt: nếu hợp đồng bị rò rỉ chi tiết triển khai thì liên kết vẫn chặt.

Đóng gói trả lời câu hỏi “chi tiết nào được ẩn?”, Dependency Inversion trả lời “chính sách phụ thuộc vào hợp đồng nào?”, còn Dependency Injection trả lời “đối tượng cộng tác được cung cấp ở đâu?”. Không nhất thiết phải tạo interface cho mọi lớp. Chỉ nên tạo ranh giới trừu tượng khi có biến thể triển khai, ranh giới thay đổi, nhu cầu kiểm thử hoặc một lý do kiến trúc rõ ràng.

### Dấu hiệu và cách giảm liên kết ở cấp đối tượng

- Một đối tượng truy cập trực tiếp nhiều trường nội bộ của đối tượng khác. Hãy chuyển trách nhiệm xử lý trạng thái về đối tượng sở hữu trạng thái đó và cung cấp thao tác có ý nghĩa.
- Lớp nghiệp vụ tự khởi tạo SDK, client mạng hoặc adapter cụ thể. Hãy đưa việc tạo và lắp ráp các đối tượng ra ngoài lớp nghiệp vụ.
- Kế thừa được dùng chỉ để tái sử dụng vài dòng mã nhưng lại buộc lớp con phụ thuộc vào chi tiết hoặc vòng đời của lớp cha. Hãy cân nhắc composition và cộng tác qua hợp đồng nhỏ.
- Một đối tượng biết quá nhiều đối tượng trung gian để hoàn thành một việc. Hãy để đối tượng sở hữu dữ liệu hoặc trách nhiệm thực hiện thao tác, thay vì yêu cầu bên gọi điều khiển từng bước nội bộ.

Liên kết ở cấp đối tượng không biến mất sau khi dùng interface. Checkout vẫn phụ thuộc vào ý nghĩa của InventoryPort, chẳng hạn reserve thành công có nghĩa là gì và khi nào có thể thất bại. Đây là phụ thuộc cần thiết; mục tiêu là ổn định hóa hợp đồng và giới hạn phần thay đổi có thể lan truyền.

## 4. Liên kết ở cấp mô-đun

Ở cấp mô-đun, liên kết hình thành qua **ranh giới mã nguồn và hợp đồng công khai**: import, package, API nội bộ, kiểu dữ liệu được chia sẻ, cấu hình build và các quan hệ phụ thuộc giữa các phần của hệ thống.

Giả sử mô-đun checkout cần giữ chỗ hàng trong mô-đun inventory. Nếu checkout import trực tiếp nhiều lớp triển khai nội bộ của inventory, thay đổi cách tổ chức hoặc đổi tên các lớp đó có thể làm hỏng bên sử dụng dù chức năng công khai không đổi.

Một mô-đun có ranh giới rõ thường chỉ công bố những gì người dùng bên ngoài thực sự cần:

~~~text
checkout/
    public_api.py       # Lệnh và thao tác công khai
    application.py     # Điều phối ca sử dụng
    domain.py          # Quy tắc và mô hình nghiệp vụ
    adapters/
        inventory.py   # Adapter kết nối hệ thống kho
~~~

Mô-đun khác sử dụng điểm vào công khai:

~~~python
from checkout.public_api import PlaceOrder, place_order

command = PlaceOrder(sku="BOOK-01", quantity=2)
order_id = place_order(command)
~~~

Người gọi không cần import lớp nội bộ trong adapters hoặc biết cấu trúc triển khai của application. Nhóm phát triển có thể tổ chức lại các tệp nội bộ miễn là giữ hợp đồng công khai tương thích.

### Các dạng liên kết thường gặp giữa mô-đun

- **Liên kết qua API:** mô-đun A gọi hàm hoặc lớp công khai của mô-đun B. API quá rộng, không ổn định hoặc làm lộ kiểu nội bộ sẽ khiến thay đổi lan rộng.
- **Liên kết qua dữ liệu:** nhiều mô-đun cùng đọc, ghi hoặc dựa vào cấu trúc dữ liệu chung. Nếu một mô-đun đổi cách biểu diễn dữ liệu, các mô-đun khác có thể phải sửa theo.
- **Liên kết qua cấu trúc:** A import tệp triển khai riêng tư của B, hoặc B phụ thuộc ngược lại A. Quan hệ vòng làm khó việc hiểu, kiểm thử, build và thay đổi từng phần.
- **Liên kết qua quy trình build và phát hành:** một thay đổi nhỏ trong mô-đun dùng chung buộc nhiều mô-đun phải biên dịch hoặc phát hành lại vì chúng phụ thuộc vào chi tiết không cần thiết.

### Cách giảm liên kết ở cấp mô-đun

**Định nghĩa API công khai có chủ đích.** Chỉ xuất các thao tác, kiểu dữ liệu và sự kiện cần thiết cho người dùng mô-đun. Giữ lớp trợ giúp, cấu trúc lưu trữ và adapter ở phạm vi nội bộ. Một API nhỏ, ổn định thường dễ duy trì hơn một API xuất toàn bộ lớp trong mô-đun.

**Đảo chiều hướng phụ thuộc khi cần.** Nếu mô-đun nghiệp vụ cấp cao phải dùng hạ tầng, đặt hợp đồng mà nghiệp vụ cần ở phía phù hợp với chính sách đó; mô-đun hạ tầng cung cấp phần thực thi hợp đồng. Tránh để quy tắc nghiệp vụ bị kéo vào một package kỹ thuật chỉ vì package đó được tạo trước.

**Tránh phụ thuộc vòng.** Nếu A cần B và B cũng cần A, hãy xem hai trách nhiệm có đang đặt sai ranh giới không. Có thể tách hợp đồng dùng chung có ý nghĩa, chuyển điều phối lên mô-đun cấp cao hơn hoặc gộp các phần vốn không có lý do độc lập. Không nên tạo một mô-đun common tùy tiện chỉ để che một vòng phụ thuộc.

**Sở hữu dữ liệu theo trách nhiệm.** Hạn chế để nhiều mô-đun cùng sửa trực tiếp một cấu trúc dữ liệu hoặc bảng lưu trữ. Mô-đun sở hữu dữ liệu nên cung cấp thao tác có ý nghĩa, qua đó kiểm soát quy tắc và tính hợp lệ của dữ liệu.

Một interface ở cấp đối tượng có thể giúp hai lớp cộng tác, nhưng ranh giới mô-đun còn đòi hỏi kiểm soát import và quyền truy cập. Nếu mọi mô-đun vẫn có thể import mọi chi tiết nội bộ, hợp đồng trừu tượng ở một vài lớp chưa đủ để tạo kiến trúc mô-đun dễ thay đổi.

## 5. Liên kết ở cấp dịch vụ

Ở cấp dịch vụ, các thành phần thường chạy trong tiến trình hoặc môi trường triển khai độc lập và trao đổi qua mạng. Liên kết hình thành qua **hợp đồng giao tiếp và hành vi phân tán**: API HTTP, RPC, sự kiện, schema thông điệp, giao thức xác thực, ngữ nghĩa dữ liệu và các giả định về thời gian.

Ví dụ, dịch vụ checkout cần giữ chỗ hàng tồn kho qua một API:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "sku": "BOOK-01",
  "quantity": 2,
  "requestId": "order-739-reservation"
}
~~~

Hợp đồng cần mô tả cấu trúc yêu cầu, kết quả, mã lỗi, xác thực và ý nghĩa nghiệp vụ của thao tác giữ chỗ. Nếu checkout chỉ hiểu một phản hồi là thành công khi trường status có giá trị reserved, dịch vụ inventory cần duy trì ngữ nghĩa đó hoặc công bố thay đổi tương thích. Chỉ giữ nguyên đường dẫn URL mà thay đổi ý nghĩa dữ liệu vẫn có thể phá vỡ bên gọi.

Liên kết dịch vụ có một số chiều riêng:

- **Liên kết hợp đồng:** hai bên phải thống nhất endpoint, tên trường, kiểu dữ liệu, phiên bản, mã lỗi và ngữ nghĩa của các trạng thái.
- **Liên kết dữ liệu:** bên gọi dựa vào schema, mã định danh hoặc cách biểu diễn dữ liệu của bên cung cấp. Chia sẻ trực tiếp cơ sở dữ liệu giữa các dịch vụ thường làm mờ quyền sở hữu và khiến thay đổi schema lan rộng.
- **Liên kết thời gian:** bên gọi giả định bên kia phản hồi ngay, luôn sẵn sàng hoặc xử lý xong trước khi một bước tiếp theo bắt đầu.
- **Liên kết vận hành:** hai dịch vụ phải triển khai đồng thời, dùng chung cấu hình hoặc có cùng lịch phát hành mới hoạt động đúng.
- **Liên kết ngữ nghĩa:** hai bên hiểu khác nhau về một từ hoặc trạng thái, chẳng hạn “đã đặt hàng” là đã nhận yêu cầu hay đã xác nhận thanh toán.

### Giao tiếp đồng bộ và bất đồng bộ

Với giao tiếp **đồng bộ**, bên gọi chờ phản hồi trước khi tiếp tục. Cách này dễ mô tả cho thao tác cần kết quả ngay, nhưng tạo liên kết về thời gian và tính sẵn sàng. Nếu checkout gọi lần lượt inventory, payment và shipping, một dịch vụ chậm có thể kéo dài toàn bộ yêu cầu; một dịch vụ ngừng hoạt động có thể làm cả quy trình thất bại.

Với giao tiếp **bất đồng bộ**, bên gửi phát sự kiện hoặc thông điệp và tiếp tục theo quy trình đã thiết kế. Ví dụ, checkout phát sự kiện OrderPlaced để các thành phần quan tâm xử lý. Bên gửi không cần biết tất cả người nhận cụ thể, nhưng hệ thống phải xử lý các vấn đề như giao trễ, giao lặp, thứ tự sự kiện, thử lại và tính nhất quán cuối cùng.

Không có kiểu giao tiếp nào luôn tốt hơn. Chọn theo nhu cầu nghiệp vụ và mức độ chấp nhận độ trễ. Dù dùng kiểu nào, hợp đồng phải nêu rõ điều gì được bảo đảm và điều gì có thể xảy ra khi lỗi.

### Cách giảm liên kết ở cấp dịch vụ

1. **Giữ quyền sở hữu dữ liệu rõ ràng.** Mỗi dịch vụ nên kiểm soát dữ liệu và quy tắc thuộc trách nhiệm của mình. Dịch vụ khác truy cập qua API hoặc sự kiện đã công bố, thay vì ghi trực tiếp vào cơ sở dữ liệu nội bộ.
2. **Thiết kế hợp đồng ổn định và tương thích.** Dùng phiên bản khi cần, bổ sung trường theo cách bên tiêu thụ cũ có thể bỏ qua, và có kế hoạch chuyển đổi khi phải loại bỏ hoặc đổi nghĩa một trường.
3. **Giảm giả định về thời gian và khả năng sẵn sàng.** Đặt timeout phù hợp; thử lại có giới hạn và có cân nhắc; dùng circuit breaker khi thích hợp. Với thao tác có thể gửi lặp, thiết kế idempotency bằng mã yêu cầu hoặc khóa nghiệp vụ.
4. **Làm rõ ngữ nghĩa sự kiện.** Tên sự kiện nên biểu đạt sự kiện nghiệp vụ đã xảy ra, payload cần có định danh và phiên bản phù hợp, và người nhận phải biết cách xử lý sự kiện trùng hoặc đến muộn.
5. **Kiểm soát chuỗi phụ thuộc đồng bộ.** Một yêu cầu đi qua quá nhiều dịch vụ có thể tạo thành distributed monolith: các dịch vụ tách tiến trình nhưng vẫn phải cùng hoạt động, cùng triển khai hoặc phản hồi đúng thứ tự. Hãy xem lại ranh giới trách nhiệm, giảm lời gọi nối tiếp và dùng quy trình bất đồng bộ khi nghiệp vụ cho phép.

Tách một thành phần thành dịch vụ không tự động làm liên kết lỏng hơn. Mạng tạo thêm lỗi, độ trễ, bất đồng bộ và nhu cầu vận hành. Chỉ nên tạo ranh giới dịch vụ khi quyền sở hữu nghiệp vụ, dữ liệu hoặc nhịp phát triển độc lập đủ rõ để bù lại chi phí phân tán.

## 6. So sánh bốn cấp liên kết

| Cấp | Các thành phần kết nối qua | Dấu hiệu liên kết chặt | Cách tạo ranh giới rõ |
|---|---|---|---|
| Hàm | Tham số, kiểu trả về, ngoại lệ, tác dụng phụ và thứ tự gọi | Trạng thái ẩn, tham số mơ hồ, hàm biết chi tiết môi trường | Đầu vào/đầu ra tường minh, trách nhiệm tập trung, tác dụng phụ có chủ đích |
| Đối tượng | Tham chiếu, phương thức, trạng thái, kế thừa và vòng đời | Phụ thuộc lớp cụ thể, truy cập trạng thái nội bộ, tự tạo client hạ tầng | Đóng gói, composition, hợp đồng nhỏ, Dependency Inversion và Dependency Injection |
| Mô-đun | Import, API công khai, kiểu dữ liệu, cấu trúc package và build | Import nội bộ, API quá rộng, phụ thuộc vòng, chia sẻ dữ liệu tùy tiện | API công khai ổn định, ẩn triển khai, sở hữu dữ liệu, hướng phụ thuộc có chủ đích |
| Dịch vụ | API mạng, sự kiện, schema, giao thức và hành vi vận hành | Triển khai đồng thời, chia sẻ database, chuỗi gọi đồng bộ dài, giả định thời gian | Hợp đồng tương thích, quyền sở hữu dữ liệu, xử lý lỗi phân tán, giao tiếp phù hợp nghiệp vụ |

Có thể hình dung cùng một thay đổi — đổi nhà cung cấp kho — sẽ tác động khác nhau:

- Nếu hàm nghiệp vụ gọi thẳng SDK, thay đổi có thể lan đến hàm đó và mọi nơi dùng cùng kiểu SDK.
- Nếu đối tượng nghiệp vụ chỉ dựa vào InventoryPort, thay đổi chủ yếu nằm ở adapter thực hiện hợp đồng và nơi lắp ráp phụ thuộc.
- Nếu mô-đun checkout chỉ sử dụng API công khai của inventory, nhóm inventory có thể tổ chức lại nội bộ mà không yêu cầu checkout sửa theo, miễn là API giữ tương thích.
- Nếu inventory là dịch vụ độc lập, checkout không cần biết công nghệ nội bộ của nó; hai bên vẫn phải thống nhất hợp đồng mạng, ngữ nghĩa giữ chỗ, xác thực, timeout và cách xử lý lỗi.

Ví dụ cho thấy ranh giới càng xa thì số loại phụ thuộc có thể tăng lên. Một dịch vụ có thể tách biệt về mã nguồn nhưng vẫn liên kết chặt về schema hoặc lịch phát hành. Vì vậy, cần đánh giá **khả năng thay đổi độc lập**, không chỉ đếm số lớp, package hay dịch vụ.

## 7. Kiểm thử tại từng ranh giới

Kiểm thử nên xác nhận đúng hợp đồng mà thành phần công bố:

| Cấp | Kiểm thử phù hợp | Điều cần xác nhận |
|---|---|---|
| Hàm | Unit test | Cùng đầu vào cho kết quả mong đợi; trường hợp biên và lỗi được biểu đạt đúng; tác dụng phụ được kiểm soát |
| Đối tượng | Unit test với fake hoặc mock theo hợp đồng | Đối tượng gửi đúng yêu cầu cộng tác, xử lý kết quả và trạng thái theo quy tắc của mình |
| Mô-đun | Kiểm thử API công khai và kiểm tra phụ thuộc | Người dùng có thể sử dụng điểm vào công khai; chi tiết nội bộ không trở thành phụ thuộc ngoài ý muốn |
| Dịch vụ | Contract test, integration test và một số end-to-end test | Bên cung cấp và bên tiêu thụ hiểu cùng schema, mã lỗi, ngữ nghĩa, xác thực và hành vi khi lỗi |

Một fake hoặc mock hữu ích khi nó mô phỏng đúng hợp đồng và các tình huống có ý nghĩa. Nếu mock chỉ lặp lại cách triển khai hiện tại, kiểm thử có thể vẫn xanh dù hợp đồng thực tế đã thay đổi. Với dịch vụ, contract test giúp phát hiện sớm khác biệt giữa điều bên tiêu thụ kỳ vọng và điều bên cung cấp thực sự công bố; integration test vẫn cần thiết để xác nhận các thành phần hoạt động cùng nhau trong môi trường gần thực tế.

Kiểm thử ranh giới cũng giúp phát hiện phụ thuộc bị rò rỉ. Nếu một thay đổi nội bộ buộc phải sửa hàng loạt kiểm thử của người dùng mô-đun, hãy xem liệu kiểm thử có đang dựa vào chi tiết triển khai thay vì API công khai hay không.

## 8. Chọn mức trừu tượng phù hợp

Khi thiết kế một thành phần, hãy bắt đầu từ trách nhiệm và kiểu thay đổi có khả năng xảy ra:

1. Nếu hai bước chỉ cần trao đổi một kết quả đơn giản trong cùng quy trình, một hàm với đầu vào và đầu ra rõ ràng có thể là đủ.
2. Nếu một chính sách nghiệp vụ cần cộng tác với nhiều cách triển khai hoặc cần thay thế phụ thuộc khi kiểm thử, hãy dùng hợp đồng ở cấp đối tượng và tiêm phụ thuộc tại nơi lắp ráp.
3. Nếu một nhóm chức năng cần che giấu cấu trúc nội bộ và cung cấp khả năng sử dụng ổn định cho phần còn lại của ứng dụng, hãy thiết kế API mô-đun.
4. Nếu một năng lực có quyền sở hữu dữ liệu, vận hành hoặc nhịp phát triển độc lập và có lý do để chạy riêng, hãy cân nhắc ranh giới dịch vụ cùng chi phí giao tiếp phân tán.

Trước khi thêm một interface, package hoặc dịch vụ, hãy hỏi:

- Thành phần nào sở hữu quy tắc và dữ liệu?
- Chi tiết nào thường xuyên thay đổi và ai cần được bảo vệ khỏi thay đổi đó?
- Hợp đồng nhỏ nhất có thể đáp ứng nhu cầu cộng tác là gì?
- Bên sử dụng có thể kiểm thử mà không cần dựng toàn bộ hệ thống không?
- Khi hợp đồng thay đổi, có thể chuyển đổi theo từng bước hay mọi bên phải cập nhật cùng lúc?
- Chi phí vận hành, triển khai và xử lý lỗi có tương xứng với lợi ích của ranh giới mới không?

Không nên trừu tượng hóa chỉ để giảm số lượng lời gọi hoặc tăng số lượng interface. Một lớp trung gian không có trách nhiệm rõ ràng có thể khiến luồng điều khiển khó theo dõi hơn. Ranh giới tốt phải làm rõ quyền sở hữu, giới hạn điều bên ngoài cần biết và tạo ra một hợp đồng có ý nghĩa.

## 9. Ghi nhớ

- Liên kết xuất hiện ở nhiều cấp: chữ ký hàm, quan hệ giữa đối tượng, API mô-đun và hợp đồng dịch vụ.
- Liên kết chặt thường đến từ việc phụ thuộc vào chi tiết triển khai, trạng thái ẩn, dữ liệu dùng chung, thứ tự gọi hoặc giả định vận hành.
- Đóng gói giúp che giấu chi tiết; Dependency Inversion giúp chính sách phụ thuộc vào hợp đồng phù hợp; Dependency Injection giúp cung cấp đối tượng cộng tác từ bên ngoài.
- API mô-đun và hợp đồng dịch vụ cần ổn định, có chủ sở hữu và có cách kiểm thử tại ranh giới.
- Liên kết lỏng không có nghĩa là không phụ thuộc. Nó có nghĩa là phụ thuộc được giới hạn, thể hiện rõ và ít lan truyền khi triển khai thay đổi.

Khi xem xét một thiết kế, hãy lần theo câu hỏi: “Nếu chi tiết này thay đổi, thành phần nào phải biết và phải sửa?” Câu trả lời cho thấy ranh giới hiện tại đang bảo vệ hệ thống tốt đến đâu.
