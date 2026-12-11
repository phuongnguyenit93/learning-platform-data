# Liên kết nội dung khi can thiệp vào chi tiết triển khai của phần khác

Trong thiết kế phần mềm, các thành phần cần cộng tác để hoàn thành một chức năng. Vấn đề xuất hiện khi một thành phần phải biết hoặc can thiệp vào cách thành phần khác lưu trữ dữ liệu, duy trì trạng thái hay thực hiện công việc bên trong. Kiểu phụ thuộc này được gọi là **liên kết nội dung** (*content coupling*).

Liên kết nội dung làm cho thay đổi ở một thành phần dễ lan sang những thành phần đang dựa vào chi tiết nội bộ của nó. Để thiết kế liên kết lỏng, ta cần giữ ranh giới đóng gói, xác định hợp đồng cộng tác rõ ràng, đảo ngược phụ thuộc vào các chi tiết phù hợp và kiểm thử tại ranh giới đó.

Sau bài học, người học có thể nhận diện việc truy cập trực tiếp vào nội bộ của thành phần khác, giải thích rủi ro của cách làm này và đề xuất cách thay thế bằng hành vi công khai cùng một hợp đồng ổn định.

## 1. Liên kết nội dung là gì?

Hai thành phần có liên kết nội dung khi thành phần này phụ thuộc trực tiếp vào **cấu trúc hoặc luồng xử lý bên trong** thành phần kia, thay vì chỉ cộng tác qua hợp đồng mà thành phần kia công bố. Sự phụ thuộc có thể xuất hiện khi một thành phần:

- Đọc hoặc sửa trực tiếp trường dữ liệu, collection hay cấu trúc nội bộ do thành phần khác sở hữu.
- Dựa vào cách thành phần khác biểu diễn trạng thái, chẳng hạn giả định tồn kho luôn được lưu bằng một `Map` với một kiểu khóa cụ thể.
- Can thiệp vào bảng cơ sở dữ liệu, tệp, cache hoặc hàng đợi thuộc quyền sở hữu của thành phần khác để thay đổi trạng thái của nó.
- Phụ thuộc vào một bước xử lý nội bộ, thứ tự gọi hàm hoặc quy tắc ngầm mà hợp đồng công khai không cam kết.
- Sao chép hoặc điều khiển một phần thuật toán nội bộ của thành phần khác để né qua thao tác chính thức của nó.

Điểm cốt lõi không nằm ở việc hai thành phần có gọi nhau hay không. Gọi một phương thức công khai như `inventory.reserve(...)` là cộng tác bình thường. Liên kết nội dung xuất hiện khi bên gọi phải biết `Inventory` lưu số lượng trong collection nào, cập nhật collection đó ra sao hoặc cần thực hiện những bước nội bộ nào để trạng thái hợp lệ.

## 2. Ví dụ: dịch vụ thanh toán sửa trực tiếp dữ liệu tồn kho

Giả sử hệ thống bán hàng có `CheckoutService` xử lý đơn hàng và `Inventory` quản lý số lượng sản phẩm. `Inventory` công khai collection đang dùng để lưu số lượng:

```java
import java.util.HashMap;
import java.util.Map;

class Inventory {
    // Chi tiết biểu diễn trạng thái bị công khai cho thành phần khác.
    public final Map<String, Integer> available = new HashMap<>();

    public boolean reserve(String sku, int quantity) {
        int current = available.getOrDefault(sku, 0);
        if (quantity <= 0 || current < quantity) {
            return false;
        }

        available.put(sku, current - quantity);
        return true;
    }
}

class CheckoutService {
    private final Inventory inventory;

    CheckoutService(Inventory inventory) {
        this.inventory = inventory;
    }

    void checkout(String sku, int quantity) {
        // Bỏ qua hành vi reserve và sửa thẳng cấu trúc nội bộ.
        int current = inventory.available.getOrDefault(sku, 0);
        inventory.available.put(sku, current - quantity);
    }
}
```

`CheckoutService` biết rằng tồn kho được biểu diễn bằng `Map<String, Integer>` và tự tính cách cập nhật số lượng. Nó cũng bỏ qua việc kiểm tra số lượng hợp lệ trong `reserve`. Vì vậy, đơn hàng có thể làm tồn kho âm hoặc bỏ qua những quy tắc mà `Inventory` cần thực thi.

Giả sử sau này `Inventory` chuyển sang lưu dữ liệu trong cơ sở dữ liệu, dùng một kiểu `StockItem`, hoặc cần ghi lịch sử giữ hàng. `CheckoutService` sẽ phải thay đổi theo cách lưu trữ và xử lý mới, dù mục tiêu nghiệp vụ của nó vẫn chỉ là yêu cầu giữ hàng. Một thay đổi triển khai đã lan qua ranh giới thành phần.

## 3. Nhận diện dấu hiệu trong mã nguồn

Khi xem xét một quan hệ phụ thuộc, hãy kiểm tra những câu hỏi sau:

| Dấu hiệu | Ví dụ | Điều cần xem xét |
|---|---|---|
| Bên gọi truy cập trạng thái nội bộ | `service.cache.put(...)` hoặc `inventory.available.remove(...)` | Thành phần nào sở hữu trạng thái và các quy tắc bảo vệ nó? |
| Bên gọi tự cập nhật dữ liệu do phần khác quản lý | Một module tự trừ số lượng trong bảng tồn kho | Có đang bỏ qua thao tác nghiệp vụ chính thức không? |
| Bên gọi dựa vào cách lưu trữ cụ thể | Giả định dữ liệu luôn là `Map`, JSON với một cấu trúc cố định hoặc một schema nội bộ | Có thể thay cách lưu trữ mà không sửa bên gọi không? |
| Bên gọi dựa vào trình tự nội bộ | Phải gọi `load`, rồi sửa một trường, rồi gọi `flush` theo thứ tự không được công bố | Hợp đồng có mô tả đầy đủ thao tác cần thiết không? |
| Bên gọi lặp lại thuật toán của bên được gọi | Tự kiểm tra và cập nhật tồn kho thay cho `reserve` | Quy tắc nghiệp vụ có bị phân tán ở nhiều nơi không? |

Một thành phần sử dụng dữ liệu được truyền qua tham số hoặc kết quả trả về chưa đủ để kết luận là liên kết nội dung. Cần xem bên gọi có phụ thuộc vào **cách bên kia thực hiện** hay không. Nếu bên gọi chỉ dùng dữ liệu theo hợp đồng đã công bố, đó thường là dạng cộng tác ít ràng buộc hơn.

### Phân biệt với một số dạng liên kết khác

| Dạng liên kết | Quan hệ phụ thuộc | Ví dụ |
|---|---|---|
| Liên kết dữ liệu (*data coupling*) | Hai thành phần trao đổi đúng những dữ liệu cần thiết qua tham số hoặc kết quả | `reserve(sku, quantity)` nhận mã hàng và số lượng |
| Liên kết cấu trúc (*stamp coupling*) | Một thành phần nhận cả cấu trúc dữ liệu lớn dù chỉ dùng một phần của nó | Hàm nhận toàn bộ `Order` nhưng chỉ đọc `order.id` |
| Liên kết chung (*common coupling*) | Nhiều thành phần cùng truy cập trạng thái dùng chung | Nhiều module cùng sửa một biến toàn cục |
| Liên kết nội dung (*content coupling*) | Một thành phần truy cập hoặc can thiệp vào chi tiết nội bộ của thành phần khác | `CheckoutService` tự sửa collection tồn kho của `Inventory` |

Trong hệ thống thực tế, một cách triển khai có thể mang nhiều đặc điểm cùng lúc. Ví dụ, nhiều module cùng ghi trực tiếp vào bảng dữ liệu do một module nghiệp vụ sở hữu vừa tạo trạng thái dùng chung, vừa làm lộ chi tiết triển khai qua ranh giới. Hãy tập trung xác định ai sở hữu trạng thái, hợp đồng nào được sử dụng và bên gọi đang phụ thuộc đến mức nào.

## 4. Vì sao liên kết nội dung làm hệ thống khó bảo trì?

**Thay đổi gây tác động dây chuyền.** Khi cấu trúc nội bộ thay đổi, mọi thành phần truy cập cấu trúc đó có thể phải sửa theo. Một thay đổi vốn chỉ thuộc phạm vi một module trở thành công việc phối hợp trên nhiều module.

**Quy tắc nghiệp vụ bị phân tán.** Nếu nhiều nơi tự sửa trạng thái tồn kho, mỗi nơi có thể áp dụng kiểm tra khác nhau. Hệ thống khó bảo đảm các bất biến như số lượng không âm, một yêu cầu chỉ được giữ hàng một lần hoặc mọi thay đổi đều được ghi nhận.

**Đóng gói mất tác dụng.** Thành phần không còn tự kiểm soát trạng thái và cách thực hiện của mình. Việc đổi thuật toán, cấu trúc dữ liệu hoặc công nghệ lưu trữ trở nên rủi ro hơn.

**Kiểm thử trở nên mong manh.** Kiểm thử của bên gọi có thể phải dựng đúng cấu trúc nội bộ của bên được gọi. Một thay đổi triển khai không làm thay đổi hành vi công khai vẫn có thể khiến nhiều kiểm thử bị hỏng.

**Khó thay thế và mở rộng.** Một triển khai mới khó được đưa vào nếu các bên gọi đang phụ thuộc vào kiểu cụ thể, trường nội bộ hoặc cách truy cập tài nguyên của triển khai cũ.

## 5. Giảm liên kết nội dung bằng hợp đồng cộng tác

Mục tiêu là để bên gọi diễn đạt **nó cần thành phần kia làm gì**, còn thành phần sở hữu nghiệp vụ tự quyết định **thực hiện việc đó như thế nào**.

### Bước 1: Xác định chủ sở hữu dữ liệu và bất biến

Xác định thành phần chịu trách nhiệm cho trạng thái và quy tắc nghiệp vụ. Trong ví dụ trên, `Inventory` sở hữu số lượng còn lại và quy tắc giữ hàng. `CheckoutService` sở hữu quy trình thanh toán, không sở hữu cấu trúc lưu tồn kho.

### Bước 2: Đóng gói trạng thái, công khai hành vi

Ẩn collection hoặc cấu trúc lưu trữ bên trong. Cung cấp thao tác có ý nghĩa nghiệp vụ, chẳng hạn `reserve(sku, quantity)`. Thao tác này chịu trách nhiệm kiểm tra đầu vào, bảo vệ bất biến và cập nhật trạng thái nhất quán.

### Bước 3: Định nghĩa hợp đồng tại ranh giới

Hợp đồng nên nói rõ thao tác hỗ trợ, dữ liệu đầu vào, kết quả, lỗi có thể xảy ra và những bảo đảm quan trọng. Với thao tác giữ hàng, bên gọi cần biết kết quả cho biết giữ hàng thành công hay thất bại; nó không cần biết dữ liệu được lưu trong bộ nhớ hay cơ sở dữ liệu.

### Bước 4: Dùng Dependency Inversion và Dependency Injection khi phù hợp

Khi cần tách chính sách nghiệp vụ khỏi công nghệ triển khai, định nghĩa một abstraction tại ranh giới, ví dụ `InventoryPort`. `CheckoutService` phụ thuộc vào hợp đồng này. Một adapter có thể triển khai hợp đồng bằng bộ nhớ, cơ sở dữ liệu hoặc dịch vụ từ xa.

Dependency Inversion là nguyên tắc tổ chức phụ thuộc: module cấp cao và module cấp thấp đều phụ thuộc vào abstraction; chi tiết triển khai phụ thuộc vào abstraction, còn abstraction không phụ thuộc vào chi tiết. Dependency Injection là cách cung cấp implementation cho thành phần cần dùng, thường qua constructor. Chỉ đưa một đối tượng cụ thể vào constructor chưa tự động tạo ra liên kết lỏng; abstraction và hợp đồng phải thực sự che giấu chi tiết mà bên gọi không cần biết.

## 6. Ví dụ sau khi refactor

```java
import java.util.HashMap;
import java.util.Map;

interface InventoryPort {
    boolean reserve(String sku, int quantity);
}

class CheckoutService {
    private final InventoryPort inventory;

    // Implementation được cung cấp từ bên ngoài.
    CheckoutService(InventoryPort inventory) {
        this.inventory = inventory;
    }

    void checkout(String sku, int quantity) {
        if (!inventory.reserve(sku, quantity)) {
            throw new IllegalStateException("Không thể giữ đủ hàng");
        }

        // Tiếp tục quy trình thanh toán sau khi giữ hàng thành công.
    }
}

class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> available = new HashMap<>();

    InMemoryInventory(Map<String, Integer> initialStock) {
        available.putAll(initialStock);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            return false;
        }

        int current = available.getOrDefault(sku, 0);
        if (current < quantity) {
            return false;
        }

        available.put(sku, current - quantity);
        return true;
    }
}
```

Sau refactor, `CheckoutService` chỉ biết `InventoryPort.reserve`. Nó không thể truy cập collection riêng của `InMemoryInventory` qua hợp đồng này. Nếu hệ thống chuyển sang `SqlInventoryAdapter`, lớp thanh toán vẫn có thể giữ nguyên miễn là adapter thực hiện đúng hợp đồng.

Trong ứng dụng thực tế, thao tác giữ hàng cần bảo đảm tính nguyên tử khi có nhiều yêu cầu đồng thời. Adapter cơ sở dữ liệu có thể dùng transaction hoặc câu lệnh cập nhật có điều kiện để không giữ vượt quá số lượng còn lại. Chi tiết đó thuộc implementation của adapter; hợp đồng cần mô tả đủ bảo đảm mà bên gọi được phép dựa vào.

## 7. Kiểm thử tại ranh giới

Kiểm thử nên tập trung vào hành vi được hợp đồng cam kết:

1. **Kiểm thử `CheckoutService` bằng fake hoặc stub `InventoryPort`.** Xác minh quy trình thanh toán tiếp tục khi giữ hàng thành công và xử lý phù hợp khi giữ hàng thất bại. Bài kiểm thử không cần tạo `Map` nội bộ của kho.
2. **Kiểm thử hợp đồng của từng adapter.** Với cùng một bộ trường hợp, xác minh mọi implementation đều xử lý đúng số lượng hợp lệ, số lượng không đủ, mã hàng không tồn tại và các kết quả đã cam kết.
3. **Kiểm thử tích hợp cho bảo đảm của hạ tầng.** Nếu có nhiều yêu cầu đồng thời, kiểm tra transaction hoặc cơ chế cập nhật nguyên tử thực sự giữ được bất biến tồn kho.

Không nên kiểm thử bằng cách yêu cầu bên gọi biết adapter dùng collection, câu SQL hoặc tên bảng nào. Những chi tiết đó có thể thay đổi mà không làm thay đổi hợp đồng.

## 8. Cách tự đánh giá một ranh giới thành phần

Trước khi chấp nhận một quan hệ phụ thuộc, hãy tự hỏi:

- Bên gọi có thể mô tả nhu cầu bằng một thao tác nghiệp vụ rõ ràng không?
- Thành phần sở hữu trạng thái có tự bảo vệ các bất biến của nó không?
- Có thể đổi cấu trúc dữ liệu hoặc công nghệ triển khai mà không sửa bên gọi không?
- Hợp đồng có mô tả kết quả, lỗi và bảo đảm mà bên gọi cần dựa vào không?
- Kiểm thử bên gọi có thể dùng fake của abstraction thay vì dựng nội bộ của implementation không?

Nếu câu trả lời cho nhiều câu hỏi là không, hãy xem lại ranh giới đóng gói và mức độ phụ thuộc. Ưu tiên một hợp đồng nhỏ, diễn đạt đúng nhu cầu của bên gọi; tránh tạo abstraction chỉ để đổi tên một lớp cụ thể mà vẫn để lộ toàn bộ chi tiết triển khai.

## Kết luận

Liên kết nội dung xuất hiện khi một thành phần đi xuyên qua ranh giới và phụ thuộc vào cấu trúc hoặc cách xử lý bên trong thành phần khác. Cách giảm kiểu phụ thuộc này là để mỗi thành phần sở hữu trạng thái và quy tắc của mình, cung cấp hành vi qua hợp đồng rõ ràng, dùng abstraction cùng Dependency Inversion và Dependency Injection khi cần, rồi kiểm thử đúng tại ranh giới. Nhờ đó, thay đổi triển khai có thể được giữ trong phạm vi thành phần sở hữu nó, giúp hệ thống dễ bảo trì hơn.
