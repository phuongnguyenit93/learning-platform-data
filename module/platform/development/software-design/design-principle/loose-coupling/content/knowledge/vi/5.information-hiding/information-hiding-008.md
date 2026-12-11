# Thiết kế thao tác có ý nghĩa thay vì trả toàn bộ cấu trúc bên trong

Trong thiết kế hướng đối tượng và thiết kế module, một thành phần nên công khai **những thao tác thể hiện điều bên sử dụng muốn thực hiện**, đồng thời giữ cách tổ chức dữ liệu và quy tắc xử lý bên trong. Điều này thuộc nguyên tắc **che giấu thông tin** (*information hiding*): mỗi thành phần bảo vệ các quyết định thiết kế có khả năng thay đổi và chỉ cung cấp một hợp đồng cộng tác vừa đủ.

Một dấu hiệu của ranh giới yếu là thành phần trả toàn bộ cấu trúc nội bộ để bên gọi tự đọc, tự quyết định và tự thay đổi trạng thái. Khi đó, bên gọi phải hiểu cách dữ liệu được tổ chức, các trường có quan hệ với nhau ra sao và cần gọi những phương thức nào theo thứ tự nào. Những hiểu biết này tạo ra phụ thuộc chặt và khiến thay đổi bên trong lan sang nhiều nơi.

Thay vì công khai cấu trúc, hãy thiết kế thao tác có ý nghĩa như `reserveStock(quantity)`, `withdraw(amount)`, `confirmOrder()` hoặc `calculateShippingQuote(destination)`. Thành phần nhận yêu cầu sẽ tự áp dụng quy tắc và bảo vệ trạng thái của nó. Khi bên sử dụng cần đọc thông tin, hãy cung cấp truy vấn hoặc kết quả được chọn lọc theo nhu cầu, không để lộ toàn bộ cấu trúc nội bộ.

## 1. Che giấu thông tin bảo vệ quyết định thiết kế

Một thành phần thường có các quyết định nội bộ như:

- Dữ liệu được lưu bằng trường, danh sách, bản đồ, cây hay cấu trúc khác.
- Những trạng thái nào được phép chuyển đổi và điều kiện chuyển đổi là gì.
- Các bước nào phải được thực hiện cùng nhau để bảo đảm tính nhất quán.
- Thuật toán nào được dùng để tính toán hoặc tìm kiếm.
- Chi tiết kỹ thuật nào dùng để lưu trữ, cache hoặc giao tiếp với hệ thống khác.

Nếu bên gọi phụ thuộc trực tiếp vào các quyết định đó, thành phần sẽ khó thay đổi. Ví dụ, khi chuyển từ một danh sách sang một bản đồ để tra cứu nhanh hơn, mọi nơi đang truy cập danh sách có thể phải sửa.

Che giấu thông tin tạo ra ranh giới: bên gọi biết **thành phần có thể làm gì và cam kết điều gì**, nhưng không cần biết **thành phần làm việc đó bằng cách nào**.

```mermaid
flowchart LR
    C[Thành phần sử dụng] -->|Thao tác có ý nghĩa| API[Hợp đồng công khai]
    API --> I[Logic và trạng thái nội bộ]
    I --> D[(Cấu trúc dữ liệu / chi tiết triển khai)]
```

Hợp đồng công khai là nơi thể hiện khả năng của thành phần. Trạng thái và cấu trúc bên trong được giữ sau ranh giới đó, giúp bên triển khai có thể thay đổi cách thực hiện mà không buộc bên sử dụng thay đổi theo.

## 2. Vì sao trả toàn bộ cấu trúc nội bộ làm tăng liên kết?

Giả sử một module quản lý tồn kho giữ số lượng hàng và các lượng hàng đã được giữ cho đơn đặt trước. Một thiết kế yếu có thể trả về đối tượng trạng thái với tất cả trường:

```java
class InventoryState {
    public int onHand;
    public int reserved;
    public Map<String, Integer> reservations;
}

class InventoryService {
    InventoryState getState(String sku) {
        // Trả trực tiếp trạng thái đang được module quản lý
        return states.get(sku);
    }
}
```

Bên gọi có thể tự tính lượng còn lại và tự sửa dữ liệu:

```java
InventoryState state = inventoryService.getState("SKU-01");

if (state.onHand - state.reserved >= quantity) {
    state.reserved += quantity;
    state.reservations.put(orderId, quantity);
}
```

Cách làm này tạo ra nhiều vấn đề:

1. **Lộ cấu trúc nội bộ:** bên gọi biết module sử dụng `onHand`, `reserved` và một `Map` để quản lý đặt trước.
2. **Phân tán quy tắc nghiệp vụ:** điều kiện đủ hàng và cách cập nhật trạng thái nằm ở bên gọi. Những nơi khác có thể áp dụng quy tắc khác nhau.
3. **Có thể phá vỡ bất biến:** bên gọi sửa một trường mà quên cập nhật trường liên quan, khiến dữ liệu không còn nhất quán.
4. **Tăng phạm vi ảnh hưởng khi thay đổi:** đổi cách lưu đặt trước hoặc cách tính số lượng còn lại có thể buộc nhiều bên sử dụng phải sửa.
5. **Khó kiểm thử và truy vết:** hành vi thay đổi trạng thái diễn ra ở nhiều nơi thay vì tập trung tại module sở hữu dữ liệu.

Ngay cả khi trả về một bản sao hoặc một đối tượng chỉ đọc, việc công khai mọi trường vẫn có thể khiến bên gọi phụ thuộc vào cấu trúc và ý nghĩa nội bộ. Bảo vệ quyền ghi là cần thiết, nhưng che giấu quyết định thiết kế còn đòi hỏi hợp đồng không làm lộ những chi tiết mà bên sử dụng không cần biết.

## 3. Công khai thao tác diễn đạt ý định

Module tồn kho nên nhận yêu cầu giữ hàng và tự quyết định yêu cầu đó có hợp lệ hay không. Bên gọi diễn đạt **ý định nghiệp vụ**, còn module sở hữu trạng thái chịu trách nhiệm bảo vệ quy tắc.

Ví dụ:

```java
enum ReservationStatus {
    ACCEPTED,
    INSUFFICIENT_STOCK
}

class InventoryItem {
    private final String sku;
    private final String displayName;
    private int onHand;
    private int reserved;

    InventoryItem(String sku, String displayName, int initialQuantity) {
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("Số lượng ban đầu không hợp lệ");
        }
        this.sku = sku;
        this.displayName = displayName;
        this.onHand = initialQuantity;
        this.reserved = 0;
    }

    public String sku() {
        return sku;
    }

    public String displayName() {
        return displayName;
    }

    public ReservationStatus reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        }

        int available = onHand - reserved;
        if (quantity > available) {
            return ReservationStatus.INSUFFICIENT_STOCK;
        }

        reserved += quantity;
        return ReservationStatus.ACCEPTED;
    }

    public void receive(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng nhập phải lớn hơn 0");
        }

        onHand += quantity;
    }

    public int availableQuantity() {
        return onHand - reserved;
    }
}
```

Ở đây:

- `reserve(quantity)` là thao tác nghiệp vụ: nó kiểm tra số lượng và cập nhật trạng thái trong cùng một nơi.
- `receive(quantity)` diễn đạt việc nhập thêm hàng và bảo vệ điều kiện đầu vào.
- `availableQuantity()` là truy vấn trả về một giá trị cụ thể cần thiết cho việc hiển thị hoặc báo cáo.
- Các trường `onHand` và `reserved` vẫn là chi tiết riêng của đối tượng.

Bên gọi chỉ cần sử dụng hợp đồng:

```java
ReservationStatus status = inventoryItem.reserve(orderLine.quantity());

if (status == ReservationStatus.ACCEPTED) {
    order.markInventoryReserved();
} else {
    order.markWaitingForStock();
}
```

Bên gọi không tự đọc rồi ghi các trường tồn kho. Module tồn kho kiểm soát phép chuyển trạng thái và trả kết quả có ý nghĩa. Nếu sau này module thay hai trường số nguyên bằng một đối tượng `StockLedger`, hợp đồng `reserve` vẫn có thể được giữ nguyên.

Ví dụ trên minh họa ranh giới của một đối tượng trong bộ nhớ. Ứng dụng thực tế còn phải xử lý đồng thời, giao dịch và lưu trữ bền vững phù hợp với yêu cầu. Những chi tiết đó cần được quản lý bên trong implementation của module hoặc lớp hạ tầng tương ứng; bên gọi vẫn nên tương tác qua hợp đồng nghiệp vụ.

## 4. Thao tác có ý nghĩa khác với getter tổng quát

Không phải mọi phương thức đọc dữ liệu đều làm suy yếu encapsulation. Một truy vấn trả về một giá trị cụ thể có thể là một phần hợp đồng tốt nếu bên sử dụng thực sự cần thông tin đó.

Ví dụ:

- `availableQuantity()` trả về số lượng có thể bán.
- `isEligibleForDiscount()` trả về kết quả của một quy tắc.
- `currentStatus()` trả về trạng thái công khai của quy trình.
- `estimatedDeliveryDate(destination)` trả về ngày giao hàng dự kiến.

Những truy vấn này diễn đạt thông tin có ý nghĩa. Chúng không yêu cầu bên gọi biết cấu trúc lưu trữ nội bộ để tự tính toán.

Cần thận trọng với các phương thức tổng quát như:

- `getInternalState()`
- `getAllFields()`
- `getReservationsMap()`
- `getMutableTransactions()`

Các phương thức như vậy dễ biến chi tiết triển khai thành hợp đồng công khai. Nếu bên gọi cần một phần thông tin, hãy cung cấp truy vấn cụ thể hoặc một mô hình đọc được thiết kế cho mục đích đó.

| Thiết kế | Điều bên gọi phải biết | Đánh giá |
|---|---|---|
| `reserve(quantity)` | Ý nghĩa của yêu cầu giữ hàng và kết quả | Hợp đồng nghiệp vụ rõ |
| `availableQuantity()` | Ý nghĩa của số lượng có thể bán | Truy vấn hẹp, phù hợp khi cần đọc |
| `getState()` trả toàn bộ trường | Cấu trúc và quan hệ giữa các trường nội bộ | Dễ tạo phụ thuộc vào implementation |
| `getReservationsMap()` trả bản đồ có thể sửa | Cấu trúc lưu đặt trước và cách cập nhật nó | Có nguy cơ làm lộ và phá vỡ trạng thái nội bộ |

Nguyên tắc thực hành là: **đọc thông tin qua truy vấn có ý nghĩa, thay đổi trạng thái qua thao tác có ý nghĩa**. Không cần loại bỏ getter một cách máy móc; hãy đánh giá xem dữ liệu được trả về có phải là một phần hợp đồng mà bên sử dụng thực sự cần hay chỉ là chi tiết nội bộ được mở ra cho tiện.

## 5. Thiết kế kết quả công khai vừa đủ

Có trường hợp bên gọi cần nhiều thông tin để tiếp tục công việc. Khi đó, có thể trả về một kết quả hoặc DTO (*Data Transfer Object*) được thiết kế riêng cho nhu cầu đó.

Ví dụ, màn hình quản lý kho cần mã hàng, tên hiển thị, số lượng có thể bán và trạng thái cảnh báo. Không cần trả về toàn bộ đối tượng nội bộ chứa lịch sử thay đổi, cấu trúc đặt trước, cấu hình cache và các tham chiếu đến repository.

```java
record InventorySummary(
        String sku,
        String displayName,
        int availableQuantity,
        boolean lowStock) {
}

class InventoryQueryService {
    public InventorySummary getSummary(InventoryItem item) {
        int available = item.availableQuantity();

        return new InventorySummary(
                item.sku(),
                item.displayName(),
                available,
                available < 10);
    }
}
```

Đây là ví dụ minh họa mô hình đọc. `InventorySummary` chỉ chứa những trường mà màn hình cần hiển thị. Nếu cấu trúc lưu trữ tồn kho thay đổi nhưng các thông tin hiển thị không đổi, hợp đồng đọc vẫn có thể được giữ nguyên.

Khi thiết kế kết quả công khai, hãy chú ý:

- Chỉ đưa vào các trường phục vụ một mục đích sử dụng cụ thể.
- Dùng tên thể hiện ý nghĩa nghiệp vụ thay vì sao chép tên trường nội bộ.
- Không trả về đối tượng có thể sửa trạng thái nội bộ của module.
- Xác định rõ đơn vị, miền giá trị, trường tùy chọn và ý nghĩa khi không có dữ liệu.
- Tránh một DTO khổng lồ dùng chung cho nhiều bên có nhu cầu khác nhau.

Một DTO không tự động làm cho thiết kế trở nên tốt. Nếu DTO chỉ sao chép toàn bộ cấu trúc entity hoặc được dùng làm hợp đồng chung cho quá nhiều mục đích, nó vẫn có thể tạo ra phụ thuộc rộng. Kích thước và ý nghĩa của kết quả nên xuất phát từ nhu cầu thực tế của bên sử dụng.

## 6. Kết hợp thao tác có ý nghĩa với Encapsulation và Information Hiding

**Encapsulation** (*đóng gói*) giữ trạng thái và hành vi liên quan trong cùng một thành phần, đồng thời kiểm soát cách bên ngoài tương tác với chúng. **Information Hiding** (*che giấu thông tin*) xác định những quyết định thiết kế nào cần được giữ sau ranh giới để có thể thay đổi độc lập.

Hai khái niệm hỗ trợ nhau:

- Đóng gói bảo vệ trạng thái và các quy tắc khỏi việc bị sửa tùy tiện.
- Che giấu thông tin hạn chế những chi tiết triển khai mà bên gọi được phép biết.
- Thao tác có ý nghĩa diễn đạt khả năng mà thành phần cam kết cung cấp.
- Kết quả có chọn lọc cho phép bên gọi tiếp tục công việc mà không cần truy cập cấu trúc nội bộ.

Một interface tốt vì vậy thường mô tả hành vi mà bên sử dụng cần:

```java
interface Inventory {
    ReservationStatus reserve(String sku, int quantity);
    void receive(String sku, int quantity);
    int availableQuantity(String sku);
}
```

Implementation có thể sử dụng cơ sở dữ liệu quan hệ, kho dữ liệu trong bộ nhớ hoặc dịch vụ tồn kho từ xa. Bên gọi chỉ phụ thuộc vào các thao tác và ý nghĩa kết quả của hợp đồng.

Nếu interface công khai các phương thức như `getInternalMap()`, `replaceBackingList()` hoặc `setReservedCounter()`, abstraction đã làm lộ cấu trúc mà nó cần che giấu. Khi đó, việc có interface chưa đủ để tạo ra liên kết lỏng.

## 7. Quan hệ với Dependency Inversion và Dependency Injection

Dependency Inversion (*đảo ngược phụ thuộc*) khuyến khích logic nghiệp vụ cấp cao phụ thuộc vào abstraction phù hợp thay vì phụ thuộc trực tiếp vào chi tiết hạ tầng. Dependency Injection (*tiêm phụ thuộc*) cung cấp implementation của abstraction cho thành phần cần sử dụng.

Hai kỹ thuật này giúp tổ chức hướng phụ thuộc, nhưng hợp đồng được công khai vẫn cần được thiết kế tốt. Nếu abstraction trả toàn bộ entity hoặc cho phép bên gọi sửa cấu trúc nội bộ, các thành phần vẫn phụ thuộc chặt vào dữ liệu.

Ví dụ, dịch vụ đặt hàng nên phụ thuộc vào hợp đồng tồn kho thể hiện thao tác nghiệp vụ:

```java
interface Inventory {
    ReservationStatus reserve(String sku, int quantity);
}

class OrderService {
    private final Inventory inventory;

    OrderService(Inventory inventory) {
        this.inventory = inventory;
    }

    void reserveLine(OrderLine line) {
        ReservationStatus result =
                inventory.reserve(line.sku(), line.quantity());

        if (result == ReservationStatus.ACCEPTED) {
            line.markReserved();
        } else {
            line.markWaitingForStock();
        }
    }
}
```

Implementation được cung cấp qua constructor. `OrderService` không cần biết tồn kho được lưu bằng các trường nào hoặc cách kiểm tra số lượng được triển khai ra sao. Hợp đồng tập trung vào yêu cầu giữ hàng và kết quả nghiệp vụ.

Khi thay implementation, cần bảo đảm ý nghĩa của thao tác, quy tắc lỗi và các cam kết quan sát được vẫn phù hợp với hợp đồng. Đây là điều giúp bên sử dụng giữ được tính ổn định khi triển khai bên trong thay đổi.

## 8. Kiểm thử hành vi qua hợp đồng

Khi thành phần công khai các thao tác có ý nghĩa, kiểm thử có thể tập trung vào hành vi quan sát được. Test không cần truy cập trường riêng hoặc phụ thuộc vào cấu trúc dữ liệu nội bộ.

Với `InventoryItem`, các trường hợp kiểm thử quan trọng gồm:

1. Khi số lượng yêu cầu hợp lệ và đủ hàng, thao tác giữ hàng trả về `ACCEPTED`.
2. Khi số lượng yêu cầu lớn hơn lượng có thể bán, thao tác trả về `INSUFFICIENT_STOCK`.
3. Sau khi giữ hàng thành công, truy vấn `availableQuantity()` phản ánh số lượng còn có thể bán.
4. Số lượng không hợp lệ được xử lý theo hợp đồng.
5. Bên sử dụng không thể thay đổi trực tiếp các trường `onHand` và `reserved`.

Ví dụ với JUnit:

```java
@Test
void reserveReducesAvailableQuantity() {
    InventoryItem item = new InventoryItem("SKU-01", "Widget", 10);

    ReservationStatus status = item.reserve(4);

    assertEquals(ReservationStatus.ACCEPTED, status);
    assertEquals(6, item.availableQuantity());
}

@Test
void reserveRejectsQuantityAboveAvailableStock() {
    InventoryItem item = new InventoryItem("SKU-02", "Gadget", 3);

    ReservationStatus status = item.reserve(5);

    assertEquals(ReservationStatus.INSUFFICIENT_STOCK, status);
    assertEquals(3, item.availableQuantity());
}
```

Các test trên kiểm tra hợp đồng thông qua thao tác và truy vấn công khai. Implementation có thể thay đổi cách biểu diễn số lượng, miễn là kết quả quan sát được vẫn đáp ứng cam kết. Với các thao tác liên quan đến cơ sở dữ liệu hoặc dịch vụ từ xa, có thể bổ sung contract test và integration test để kiểm tra adapter thực hiện đúng hợp đồng.

## 9. Những sai lầm thường gặp

- **Trả toàn bộ entity hoặc aggregate cho mọi bên sử dụng:** bên gọi dễ truy cập những trường không thuộc trách nhiệm của nó và phụ thuộc vào mô hình nội bộ.
- **Trả collection có thể sửa trực tiếp:** bên gọi có thể thêm, xóa hoặc thay đổi phần tử khiến bất biến của module bị phá vỡ.
- **Để bên gọi tự thực hiện quy tắc nghiệp vụ:** nhiều nơi tự đọc trường rồi cập nhật theo các trình tự khác nhau, dẫn đến quy tắc bị phân tán.
- **Tạo getter cho mọi trường theo thói quen:** API trở thành bản sao của cấu trúc dữ liệu thay vì thể hiện nhu cầu cộng tác.
- **Công khai thao tác quá kỹ thuật:** tên như `setReservedCounter` buộc bên gọi biết cách module quản lý trạng thái; thao tác `reserve` diễn đạt mục đích tốt hơn.
- **Che giấu quá mức:** không cung cấp thông tin cần thiết khiến bên sử dụng phải gọi nhiều thao tác hoặc tự tính toán vòng vèo. Hợp đồng phải đủ dùng và dễ hiểu.
- **Dùng một DTO cho mọi trường hợp:** các bên có nhu cầu khác nhau bị ràng buộc vào cùng một cấu trúc lớn, làm thay đổi một trường có thể ảnh hưởng nhiều nơi.

Che giấu thông tin không có nghĩa là làm cho thành phần trở thành hộp đen không thể sử dụng. Nó có nghĩa là công khai đúng khả năng, dữ liệu và cam kết cần thiết để cộng tác, trong khi giữ các quyết định có thể thay đổi ở bên trong.

## 10. Quy trình thiết kế thao tác có ý nghĩa

Khi rà soát một API hoặc module đang trả nhiều dữ liệu nội bộ, có thể thực hiện theo các bước sau:

1. **Xác định nhu cầu của bên gọi:** bên gọi muốn hoàn thành công việc gì hoặc cần biết thông tin gì?
2. **Tìm dữ liệu thực sự cần thiết:** xác định những trường cần cho quyết định hoặc kết quả đó.
3. **Đưa quy tắc về nơi sở hữu trạng thái:** nếu một thao tác thay đổi trạng thái, thành phần quản lý trạng thái nên kiểm tra điều kiện và thực hiện thay đổi.
4. **Đặt tên theo ý nghĩa nghiệp vụ:** ưu tiên `reserve`, `confirm`, `cancel`, `approve` thay cho các thao tác phơi bày cách sửa trường.
5. **Thiết kế truy vấn hẹp:** trả về giá trị hoặc DTO vừa đủ cho mục đích đọc cụ thể.
6. **Giữ chi tiết nội bộ sau ranh giới:** không trả collection có thể sửa, entity nội bộ hoặc tham chiếu đến cấu trúc triển khai nếu bên gọi không cần chúng.
7. **Xác định cam kết của hợp đồng:** quy định đầu vào, kết quả, lỗi, tác động trạng thái và các điều kiện biên.
8. **Kiểm thử qua hành vi công khai:** xác minh kết quả và bất biến mà không dựa vào cách tổ chức trường riêng.

## 11. Checklist đánh giá hợp đồng công khai

Trước khi hoàn tất một thành phần, hãy tự hỏi:

- [ ] Các thao tác công khai có diễn đạt mục đích nghiệp vụ mà bên gọi muốn thực hiện không?
- [ ] Thành phần có tự bảo vệ các điều kiện và bất biến của trạng thái mà nó sở hữu không?
- [ ] Bên gọi có phải biết cấu trúc dữ liệu hoặc thứ tự cập nhật nội bộ không?
- [ ] Truy vấn chỉ trả về thông tin mà bên sử dụng thực sự cần không?
- [ ] Kết quả trả về có tránh làm lộ entity, collection hoặc tham chiếu nội bộ không?
- [ ] Hợp đồng có mô tả rõ kết quả, lỗi và tác động của thao tác không?
- [ ] Có thể thay đổi cấu trúc lưu trữ hoặc thuật toán mà không buộc bên gọi sửa khi hành vi công khai không đổi không?
- [ ] Các test có xác minh hành vi qua hợp đồng thay vì phụ thuộc vào trường riêng không?

Thiết kế thao tác có ý nghĩa thay vì trả toàn bộ cấu trúc bên trong giúp mỗi thành phần giữ quyền kiểm soát đối với trạng thái và quy tắc của chính nó. Bên sử dụng cộng tác qua các hành vi và truy vấn vừa đủ, nhờ đó phụ thuộc vào hợp đồng ổn định thay vì phụ thuộc vào cách triển khai. Kết hợp cách thiết kế này với encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới sẽ giúp giảm tác động dây chuyền khi hệ thống cần thay đổi.

