# Tránh thay mọi vòng lặp bằng Stream hoặc biểu thức khó đọc

Khi thấy một vòng **for** dài, nhiều nhánh **if**, biến đếm và lời gọi **break**, người phát triển có thể nghi ngờ code smell **Confusing Loops** (*vòng lặp khó hiểu*). Một phản ứng phổ biến là thay toàn bộ bằng chuỗi **Stream API**: **filter()**, **map()**, **reduce()**, **collect()**. Nhưng code ngắn hơn chưa chắc rõ hơn, và cách đổi có thể vô tình thay đổi thứ tự xử lý, lỗi, trạng thái hoặc hiệu năng.

**Vòng lặp không tự nó là code smell.** Một vòng **for** với tên rõ, một mục tiêu cụ thể và điểm thoát dễ thấy có thể là cách biểu đạt tốt nhất. Stream đặc biệt hữu ích cho phép biến đổi dữ liệu có thể mô tả qua các bước thuần, trong khi các thuật toán có trạng thái tích lũy, điều kiện dừng phức tạp hoặc tác dụng phụ thường dễ hiểu hơn với vòng lặp được tổ chức tốt.

Bài thuộc chương **Vòng lặp khó hiểu** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là nhận diện rủi ro trách nhiệm và khả năng bảo trì bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp. Ta tập trung vào **Java Stream API** (Java 17 cho các ví dụ), không dùng từ “stream” như một nhãn chung cho mọi cơ chế luồng dữ liệu bất đồng bộ. Bài cũng liên hệ **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**.

## 1. Điều gì thực sự làm một vòng lặp khó hiểu?

Một vòng lặp đáng điều tra thường khiến người đọc không dễ trả lời ba câu hỏi: **đang duyệt cái gì**, **mỗi phần tử có vai trò gì**, và **kết quả hoặc trạng thái thay đổi ở đâu**.

~~~java
for (int i = 0; i < records.size(); i++) {
    var x = records.get(i);
    if (x != null && x.valid()) {
        // ... cập nhật nhiều biến, gọi dịch vụ, kiểm tra cờ ...
    }
}
~~~

Vấn đề không nằm ở cú pháp **for** mà có thể nằm ở tên **x**, điều kiện khó hiểu, logic ẩn trong khối lặp, nhiều nhiệm vụ và tác dụng phụ xen kẽ. Chỉ đổi thành:

~~~java
records.stream()
    .filter(x -> x != null && x.valid())
    .forEach(x -> {
        // ... vẫn cập nhật nhiều biến, gọi dịch vụ, kiểm tra cờ ...
    });
~~~

chưa chắc làm mã tốt hơn. Ta chỉ chuyển một đoạn phức tạp sang lambda, trong khi trách nhiệm và quyền sở hữu trạng thái vẫn vậy.

| Dấu hiệu | Giả thuyết cần kiểm chứng | Không được kết luận vội |
| --- | --- | --- |
| Nhiều biến accumulator và flag trong một vòng | Có nhiều nhiệm vụ hoặc trạng thái khó theo dõi | Mọi accumulator đều xấu |
| Nhiều **break/continue/return** | Các điều kiện thoát có thể thiếu tên hoặc không rõ mục tiêu | Phải thay bằng **findFirst()** trong mọi trường hợp |
| Vòng lặp lồng nhau | Có thể có thuật toán phức tạp hoặc việc truy tìm không hiệu quả | **flatMap()** luôn rõ và nhanh hơn |
| Vừa lọc, vừa cập nhật DB, vừa tính tổng | Các trách nhiệm và side effect có thể bị trộn | Một pipeline Stream tự động làm chúng thuần |
| Lặp cùng điều kiện ở nhiều nơi | Có thể trùng quy tắc nghiệp vụ | Hai vòng giống nhau chắc chắn nên hợp nhất |
| Một câu **Stream** gồm nhiều lambda lồng nhau | Có thể quá khó đọc và debug | Cú pháp ngắn đồng nghĩa dễ bảo trì |
| Test khó ổn định hoặc phụ thuộc thứ tự | Có thể do state hoặc hành vi không được mô tả rõ | Chỉ thay cách duyệt sẽ sửa mọi lỗi |

Điểm mấu chốt: **hãy chẩn đoán trách nhiệm, ranh giới trạng thái và yêu cầu thứ tự trước khi chọn cú pháp**.

## 2. Phân biệt các mục đích duyệt dữ liệu

Trước khi thay cấu trúc, hãy xác định mục đích chính của vòng lặp:

| Mục đích | Ví dụ | Cách thể hiện thường phù hợp |
| --- | --- | --- |
| **Lọc** | Lấy các sản phẩm còn hoạt động | **for** đơn giản hoặc **filter()** |
| **Biến đổi** | Lấy SKU từ mỗi sản phẩm | **map()**, hoặc vòng lặp gán kết quả |
| **Lọc rồi biến đổi** | Lấy SKU của sản phẩm đang hoạt động | Stream tuyến tính, nếu đầu vào và hợp đồng thích hợp |
| **Tính tổng/kết hợp** | Tổng tiền các dòng hợp lệ | **sum()**, **reduce()** với phép kết hợp đúng, hoặc **for** |
| **Tìm phần tử đầu tiên** | Tìm đơn đầu tiên bị lỗi | **for + return/break** hoặc **findFirst()**, tùy hành vi |
| **Kiểm tra điều kiện tồn tại** | Có bất kỳ mục nào bị khóa? | **anyMatch()** hoặc **for** với thoát sớm |
| **Điều phối thao tác có tác dụng phụ** | Gửi từng sự kiện, retry và dừng khi lỗi | Vòng lặp tường minh thường dễ kiểm soát hơn |
| **Cập nhật trạng thái phụ thuộc thứ tự** | Phân bổ tồn kho cho các yêu cầu trùng SKU | Vòng lặp/đối tượng điều phối giữ bất biến có thể rõ hơn |
| **Xử lý giao thức nhiều pha** | Đọc đến marker, rollback hoặc đóng resource | Vòng lặp thể hiện trạng thái và cleanup rõ ràng |

Các kỹ thuật có thể cùng đúng. Ví dụ một phép **filter + map** thuần là ứng viên tốt cho Stream; nhưng nếu API cũ trả danh sách **mutable**, thay **ArrayList** bằng **Stream.toList()** có thể thay hợp đồng vì danh sách do **toList()** trả về là **không thể sửa**.

**Không chọn kỹ thuật chỉ bằng số dòng mã.** Hãy đánh giá liệu người bảo trì có thể dự đoán kết quả và lỗi ở đầu vào biên mà không phải lần theo nhiều trạng thái ẩn hay không.

## 3. Khi nào một vòng for đã đủ rõ?

Xét thao tác tìm đơn hàng đầu tiên cần kiểm tra:

~~~java
Order findFirstUnverified(List<Order> orders) {
    for (Order order : orders) {
        if (!order.isVerified()) {
            return order;
        }
    }
    return null;
}
~~~

Đoạn mã có một mục đích, một điều kiện và một điểm thoát. Người đọc không phải hiểu framework hay pipeline. Viết lại bằng Stream:

~~~java
Order findFirstUnverified(List<Order> orders) {
    return orders.stream()
        .filter(order -> !order.isVerified())
        .findFirst()
        .orElse(null);
}
~~~

cũng có thể rõ ràng. Nhưng chỉ cần một trong hai tùy theo quy ước dự án, kinh nghiệm nhóm, hành vi của phần tử và yêu cầu bảo trì. Không có lợi ích tự động khi chuyển một vòng lặp 5 dòng sang pipeline 4 dòng.

Ở đây, **Order** được hiểu là đối tượng có phương thức **isVerified()**; hai đoạn là ví dụ cấu trúc, không phải chương trình độc lập đầy đủ. Nếu danh sách hoặc phần tử có thể **null**, hay **isVerified()** có side effect, cần xác định và test hợp đồng thay vì suy hai đoạn tương đương trên mọi đầu vào.

### Một vòng lặp với break có thể biểu đạt rõ quy tắc dừng

~~~java
for (Event event : events) {
    if (event.isEndMarker()) {
        break;
    }
    consume(event);
}
~~~

Nếu **consume()** gây I/O và thứ tự xử lý có ý nghĩa, một vòng lặp thể hiện rõ **dừng trước marker** và **gọi consume theo thứ tự**. Đổi sang **takeWhile()** rồi **forEach()** có thể hợp lý cho dữ liệu tuần tự, nhưng không nên thực hiện chỉ vì thích API mới; cần kiểm tra thứ tự, đường lỗi, khả năng đóng nguồn, và có ai vô tình chuyển sang **parallelStream()** hay không.

## 4. Phân biệt Stream API với một câu lệnh “functional” chật chội

Java Stream là cơ chế biểu diễn các phép toán trên dãy phần tử. Nó thường tạo pipeline gồm **source → intermediate operations → terminal operation**:

~~~text
List<Product>
     |
   stream()
     |
 filter(Product::active)
     |
  map(Product::sku)
     |
 collect(...)
     |
List<String>
~~~

Các thao tác trung gian như **filter**, **map**, **sorted** thường **lazy**: pipeline thực sự được thực hiện khi có terminal operation như **collect**, **count**, **findFirst** hoặc **forEach**. Stream thông thường **không dùng lại được** sau khi đã được tiêu thụ bởi một terminal operation.

~~~java
Stream<String> stream = names.stream().filter(name -> !name.isBlank());
long count = stream.count();

// Không được tiếp tục dùng stream đã tiêu thụ:
// List<String> again = stream.toList();
~~~

Một pipeline không nên dài đến mức logic nghiệp vụ bị giấu sau nhiều lambda lồng nhau, **peek()** gây side effect, **Optional** mở lồng và các phép ép kiểu. Nếu người đọc phải dựng lại thứ tự tác dụng phụ của 10 bước mới hiểu điều kiện, **cách biểu đạt đã không còn phục vụ mục tiêu dễ hiểu**.

### Các nguyên tắc thực tế khi dùng Stream

- Ưu tiên phép biến đổi **stateless**, có tên đúng ý định và không sửa nguồn.
- Giữ **nguồn**, **điều kiện lọc**, **phép biến đổi** và **kết quả** nhìn thấy được.
- Đặt tên helper theo nghiệp vụ nếu biểu thức lambda dài; đừng chỉ gom code vào một lambda 40 dòng.
- Tránh cập nhật biến ngoài lambda để mô phỏng trạng thái của một vòng lặp.
- Chỉ dùng **parallel()** khi có bằng chứng về độ đúng của phép kết hợp, tính độc lập, đặc tính nguồn và lợi ích hiệu năng.
- Xác định rõ hợp đồng của kết quả: thứ tự, mutability, loại collection, xử lý null và trường hợp không có phần tử.

## 5. Ví dụ chính: phân bổ hàng theo thứ tự yêu cầu

Một dịch vụ lập kế hoạch lấy hàng trong kho nhận danh sách yêu cầu **PickRequest**. Một SKU có thể xuất hiện nhiều lần; tồn kho còn lại của SKU phải được trừ sau từng yêu cầu. Nếu yêu cầu sau vượt lượng còn, hệ thống phải dừng tại đúng phần tử đó.

Đây là trường hợp **duyệt có trạng thái phụ thuộc thứ tự**, không chỉ lọc rồi map từng phần tử độc lập. Một vòng **for** được viết rõ có thể là lựa chọn tốt hơn một Stream đầy biến ngoài lambda.

### 5.1. Ghi hợp đồng trước khi sửa

Giả sử module có các quy tắc:

1. Hàm public **PickingPlanner.plan(requests, stock)** nhận danh sách **PickRequest** theo thứ tự nghiệp vụ và map tồn kho ban đầu theo SKU. Hai tham số container không **null**. Đây là các collection thông thường, ổn định trong khi duyệt, không có **get()**, **iterator()** hoặc thao tác tra cứu tùy biến mang tác dụng phụ quan sát được.
2. Mỗi **PickRequest** phải khác **null**, **sku** khác **null** và không phải chuỗi trắng, **quantity** là số nguyên dương. Yêu cầu không hợp lệ ném **IllegalArgumentException("INVALID_REQUEST")** khi lượt duyệt chạm đến nó.
3. **stock** là map hợp lệ, các key SKU không rỗng, các giá trị tồn kho là số nguyên không âm. SKU vắng trong map có số lượng còn **0**. Ví dụ không thêm logic kiểm tra tính hợp lệ của map vì đó không phải mục tiêu refactoring.
4. Yêu cầu được xử lý **tuần tự theo thứ tự của danh sách**. Các yêu cầu cùng SKU dùng chung số lượng còn trong **bản làm việc cục bộ**, không được dùng lại lượng tồn kho ban đầu.
5. Khi không đủ hàng, ném **IllegalStateException("INSUFFICIENT_STOCK:" + sku)** tại yêu cầu đầu tiên gặp lỗi. Không xử lý tiếp các yêu cầu sau.
6. Nếu thành công, trả **PickPlan** gồm danh sách **PickLine** đúng thứ tự đầu vào và **totalUnits** là tổng quantity. Danh sách kết quả là **unmodifiable snapshot**.
7. Không thay đổi **requests**, **stock** hay dữ liệu ngoài; không gọi I/O, không phát event. Bản làm việc nội bộ bị bỏ sau lời gọi, kể cả khi exception xảy ra.
8. Phạm vi số lượng/tổng được giả định đủ nhỏ để tổng kiểu **long** không tràn; việc đổi phép tính/kiểm tra overflow sẽ là thay đổi nghiệp vụ riêng.

Những quy tắc này là **đặc tả giả định để học**. Trong hệ thống tồn kho thực, phân bổ và giữ hàng có thể yêu cầu transaction hoặc cập nhật nguyên tử ở database; hàm thuần lập kế hoạch dưới đây không tự bảo đảm chống overselling giữa nhiều tiến trình.

### 5.2. Các kiểu Java 17 dùng ở cả hai phiên bản

~~~java
import java.util.List;

public record PickRequest(String sku, int quantity) {}

public record PickLine(String sku, int quantity) {}

public record PickPlan(List<PickLine> lines, long totalUnits) {}
~~~

Khi thử code thực tế, mỗi **public record** của Java phải ở file phù hợp với tên kiểu, hoặc tổ chức lại thành các kiểu lồng nhau theo dự án. Các khối code ở bài dùng để minh họa nội dung file **PickingPlanner.java** và các record liên quan; phiên bản trước/sau là **hai phương án thay thế nhau**, không biên dịch hai lớp trùng tên cùng lúc.

### 5.3. Trước: nhiều mức if lồng nhau trong for

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class PickingPlanner {
    public static PickPlan plan(
            List<PickRequest> requests,
            Map<String, Integer> stock) {
        Objects.requireNonNull(requests, "requests");
        Objects.requireNonNull(stock, "stock");

        Map<String, Integer> remaining = new HashMap<>(stock);
        List<PickLine> picked = new ArrayList<>();
        long totalUnits = 0L;

        for (int i = 0; i < requests.size(); i++) {
            PickRequest request = requests.get(i);
            if (request != null) {
                if (request.sku() != null
                        && !request.sku().isBlank()
                        && request.quantity() > 0) {
                    int available =
                            remaining.getOrDefault(request.sku(), 0);
                    if (available >= request.quantity()) {
                        remaining.put(
                                request.sku(),
                                available - request.quantity());
                        picked.add(new PickLine(
                                request.sku(), request.quantity()));
                        totalUnits += request.quantity();
                    } else {
                        throw new IllegalStateException(
                                "INSUFFICIENT_STOCK:" + request.sku());
                    }
                } else {
                    throw new IllegalArgumentException("INVALID_REQUEST");
                }
            } else {
                throw new IllegalArgumentException("INVALID_REQUEST");
            }
        }

        return new PickPlan(List.copyOf(picked), totalUnits);
    }
}
~~~

Thuật toán trước **đúng theo hợp đồng giả định**, nhưng khó đọc vì các điều kiện kiểm tra hợp lệ, kiểm tra tồn kho và thay đổi trạng thái bị lồng trong nhiều tầng **if**. Biến chỉ số **i** không dùng cho nghiệp vụ ngoài việc lấy phần tử. Đây là cơ hội rõ ràng để dùng **guard clause** và **enhanced for**, chứ chưa có lý do phải dùng Stream.

### 5.4. Sau: vòng lặp tường minh với điều kiện bảo vệ

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class PickingPlanner {
    public static PickPlan plan(
            List<PickRequest> requests,
            Map<String, Integer> stock) {
        Objects.requireNonNull(requests, "requests");
        Objects.requireNonNull(stock, "stock");

        Map<String, Integer> remaining = new HashMap<>(stock);
        List<PickLine> picked = new ArrayList<>();
        long totalUnits = 0L;

        for (PickRequest request : requests) {
            requireValidRequest(request);

            int available = remaining.getOrDefault(request.sku(), 0);
            if (available < request.quantity()) {
                throw new IllegalStateException(
                        "INSUFFICIENT_STOCK:" + request.sku());
            }

            remaining.put(
                    request.sku(),
                    available - request.quantity());
            picked.add(new PickLine(request.sku(), request.quantity()));
            totalUnits += request.quantity();
        }

        return new PickPlan(List.copyOf(picked), totalUnits);
    }

    private static void requireValidRequest(PickRequest request) {
        if (request == null
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("INVALID_REQUEST");
        }
    }
}
~~~

Phiên bản sau:

- Giữ **một vòng duyệt tuần tự** vì mỗi yêu cầu cập nhật lượng hàng còn cho yêu cầu kế tiếp.
- Đổi kiểm tra hợp lệ thành **guard clause** có tên, giảm nesting.
- Giữ điều kiện dừng tại yêu cầu đầu tiên không đủ hàng.
- Giữ nguyên việc tạo bản sao **HashMap** và **List.copyOf**, không ghi vào map do caller truyền.
- Giữ chữ ký public, kiểu dữ liệu, lỗi, thứ tự phần tử và tổng đơn vị.

Không phải mọi phép gán vào biến trong vòng lặp đều là code smell. **remaining** là trạng thái của *bản kế hoạch đang xây dựng*, còn **totalUnits** là accumulator có vai trò rõ. Trong trường hợp này, chúng được giới hạn trong một lời gọi và không bị chia sẻ cho request khác.

### 5.5. Vì sao ép thành Stream có thể khó bảo trì hơn?

Một cách viết dễ bị cám dỗ là đưa toàn bộ việc kiểm tra và trừ kho vào **map()**:

~~~java
// Phản ví dụ: không khuyến nghị thay thế vòng for ở mục 5.4.
Map<String, Integer> remaining = new HashMap<>(stock);
var totalUnits = new java.util.concurrent.atomic.AtomicLong();

List<PickLine> picked = requests.stream()
    .map(request -> {
        requireValidRequest(request);
        int available = remaining.getOrDefault(request.sku(), 0);
        if (available < request.quantity()) {
            throw new IllegalStateException(
                    "INSUFFICIENT_STOCK:" + request.sku());
        }
        remaining.put(
                request.sku(), available - request.quantity());
        totalUnits.addAndGet(request.quantity());
        return new PickLine(request.sku(), request.quantity());
    })
    .toList();
~~~

Đoạn này không được trình bày như một triển khai **plan()** hoàn chỉnh. Nó minh họa một **pipeline có side effect**: lambda thay đổi **remaining** và **totalUnits**, trong khi lời gọi **map()** thông thường được người đọc kỳ vọng là phép biến đổi phần tử. **AtomicLong** không làm cho map **HashMap** trở nên an toàn khi xử lý song song; nó cũng không giải quyết việc mỗi phần tử phụ thuộc kết quả phần tử trước.

Với Stream **tuần tự** và điều kiện giả định của ví dụ, đoạn mã có thể tạo ra kết quả mong muốn, nhưng việc đổi thành **parallelStream()**, đổi collector hoặc tái sử dụng pipeline có thể làm lộ các giả định khó thấy. Trạng thái tích lũy bị che trong lambda làm mục tiêu “làm rõ vòng lặp” không đạt được.

Đừng dùng **reduce()** như một cách bắt buộc để mô phỏng state machine bằng một accumulator phức tạp chỉ để loại bỏ từ khóa **for**. Nếu phải mang theo map tồn kho, danh sách đã chọn, lỗi và thứ tự giữa các bước, một vòng lặp rõ ràng có thể chính là abstraction phù hợp nhất.

## 6. Kiểm thử hợp đồng trước và sau

Bộ test **JUnit 5** sau được thiết kế để chạy với **từng phiên bản thay thế nhau** của **PickingPlanner**. Các kỳ vọng được viết từ hợp đồng ở mục 5.1, không chỉ so sánh hai phiên bản với nhau.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class PickingPlannerTest {
    @Test
    void preservesRequestOrderAndCountsRepeatedSku() {
        List<PickRequest> requests = List.of(
                new PickRequest("A", 2),
                new PickRequest("B", 1),
                new PickRequest("A", 1));

        PickPlan result = PickingPlanner.plan(
                requests, Map.of("A", 3, "B", 5));

        assertEquals(List.of(
                new PickLine("A", 2),
                new PickLine("B", 1),
                new PickLine("A", 1)), result.lines());
        assertEquals(4L, result.totalUnits());
    }

    @Test
    void failsOnTheFirstInsufficientRequest() {
        List<PickRequest> requests = List.of(
                new PickRequest("A", 4),
                new PickRequest("", 1));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> PickingPlanner.plan(requests, Map.of("A", 3)));

        assertEquals("INSUFFICIENT_STOCK:A", error.getMessage());
    }

    @Test
    void repeatedSkuConsumesTheRemainingQuantity() {
        List<PickRequest> requests = List.of(
                new PickRequest("A", 2),
                new PickRequest("A", 2));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> PickingPlanner.plan(requests, Map.of("A", 3)));

        assertEquals("INSUFFICIENT_STOCK:A", error.getMessage());
    }

    @Test
    void rejectsInvalidRequestAtItsTurn() {
        List<PickRequest> requests = new ArrayList<>();
        requests.add(new PickRequest("A", 1));
        requests.add(null);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> PickingPlanner.plan(requests, Map.of("A", 2)));

        assertEquals("INVALID_REQUEST", error.getMessage());
    }

    @Test
    void doesNotMutateInputStock() {
        Map<String, Integer> stock = new HashMap<>();
        stock.put("A", 3);

        PickPlan plan = PickingPlanner.plan(
                List.of(new PickRequest("A", 2)), stock);

        assertEquals(Map.of("A", 3), stock);
        assertEquals(2L, plan.totalUnits());
        assertThrows(UnsupportedOperationException.class,
                () -> plan.lines().add(new PickLine("B", 1)));
    }

    @Test
    void emptyRequestListProducesEmptyPlan() {
        PickPlan plan = PickingPlanner.plan(
                List.of(), Map.of("A", 4));

        assertEquals(List.of(), plan.lines());
        assertEquals(0L, plan.totalUnits());
    }
}
~~~

Các test bảo vệ **thứ tự, xử lý SKU lặp, dừng tại lỗi đầu tiên, tính không thay đổi đầu vào và tính bất biến của danh sách kết quả**. Khi refactoring code thật có database hoặc event, cần test cả số lần/thứ tự phát sinh side effect, lỗi và transaction boundary. Những ví dụ này **chưa được thực thi** trong phạm vi viết bài.

**Lưu ý về contract:** Hai phiên bản đều dùng **Objects.requireNonNull** cho container, còn phần tử yêu cầu được kiểm tra khi đến lượt. Nếu refactor sang một bước validate toàn bộ danh sách trước, thứ tự ném lỗi có thể đổi: một phần tử không hợp lệ ở cuối danh sách có thể bị phát hiện trước lỗi thiếu hàng ở đầu danh sách. Trong hệ thống yêu cầu *fail-fast theo thứ tự*, đó là thay đổi hành vi quan sát được.

## 7. Khi Stream thực sự làm rõ ý định

Đối với phép lọc và ánh xạ **độc lập trên từng phần tử**, Stream có thể diễn đạt chính xác mục tiêu và tránh việc quản lý danh sách kết quả thủ công.

Giả sử dữ liệu đầu vào là **List<Product>** không null, các phần tử không null; cần lấy SKU của những sản phẩm đang hoạt động, giữ thứ tự và trả **ArrayList có thể chỉnh sửa** như hợp đồng cũ.

### 7.1. Phiên bản for rõ ràng

~~~java
import java.util.ArrayList;
import java.util.List;

record Product(String sku, boolean active) {}

static List<String> activeSkus(List<Product> products) {
    List<String> result = new ArrayList<>();
    for (Product product : products) {
        if (product.active()) {
            result.add(product.sku());
        }
    }
    return result;
}
~~~

### 7.2. Phiên bản Stream cũng rõ ràng

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

record Product(String sku, boolean active) {}

static List<String> activeSkus(List<Product> products) {
    return products.stream()
            .filter(Product::active)
            .map(Product::sku)
            .collect(Collectors.toCollection(ArrayList::new));
}
~~~

Đây là **hai triển khai thay thế nhau**, không đặt các method cùng chữ ký trong cùng class. Pipeline thể hiện rõ ý định **lọc sản phẩm active → lấy SKU → thu vào danh sách**. Với nguồn **List** có thứ tự và Stream tuần tự, kết quả giữ **encounter order** theo đặc tả các phép toán này.

Ta dùng **Collectors.toCollection(ArrayList::new)** để giữ rõ loại collection có thể sửa. Nếu hợp đồng không cho phép caller sửa kết quả, Java 17 hỗ trợ **Stream.toList()**, nhưng danh sách đó **không thể chỉnh sửa**; chuyển từ **ArrayList** sang **toList()** mà không xem hợp đồng là một thay đổi có thể quan sát được. **Collectors.toList()** không cam kết rõ kiểu danh sách, tính mutable hay thread safety, nên không dùng nó để hứa cụ thể **ArrayList**.

**Kết luận của ví dụ:** cả hai cách đều hợp lý. Nhóm có thể thống nhất quy ước dùng Stream cho phép lọc–map thuần và giữ **for** cho các thao tác phải cập nhật state phụ thuộc thứ tự. Quy ước nên phục vụ tính dễ đọc, không phải là luật cấm cú pháp.

## 8. Những hợp đồng dễ thay đổi khi đổi for thành Stream

### 8.1. Thứ tự phần tử và điểm dừng

Trong vòng lặp, điều kiện **break** hoặc **return** thường cho biết chính xác thời điểm dừng. Với Stream, phải chọn đúng terminal operation:

- **findFirst()** ưu tiên phần tử đầu tiên theo *encounter order* khi nguồn có thứ tự.
- **findAny()** cho phép chọn bất kỳ phần tử phù hợp, nhất là khi chạy song song; không thay thế **findFirst()** nếu hợp đồng cần phần tử đầu tiên.
- **anyMatch() / allMatch() / noneMatch()** là thao tác short-circuit phù hợp khi chỉ cần boolean, nhưng predicate có side effect có thể tạo khác biệt nếu kỳ vọng mọi phần tử đều được xử lý.
- **limit(n)** và **takeWhile()** diễn đạt những điều kiện dừng nhất định; không mặc nhiên tương đương với một state machine có nhiều quy tắc ngắt.
- **forEach()** không cam kết thứ tự encounter trong một parallel stream; **forEachOrdered()** giữ encounter order khi stream có thứ tự nhưng không biến tác vụ phụ thuộc trạng thái thành song song an toàn.

Với một nguồn **HashSet** vốn không có encounter order được cam kết, cả vòng lặp và Stream cũng không tự bảo đảm thứ tự ổn định. Không nên khẳng định việc chuyển đổi sẽ tạo hoặc giữ một thứ tự mà nguồn không hứa.

### 8.2. Exceptions và thời điểm kiểm tra

~~~java
for (PickRequest request : requests) {
    validate(request);
    reserveLocally(request);
}
~~~

Nếu chuyển thành:

~~~java
requests.forEach(this::validate);
requests.forEach(this::reserveLocally);
~~~

thì **toàn bộ validation** chạy trước bất kỳ cập nhật nào. Đó có thể là một hợp đồng mới, nhưng **không tương đương** với cách cũ vốn kiểm tra rồi cập nhật từng yêu cầu. Lỗi được phát hiện đầu tiên, các side effect đã thực hiện trước lỗi và trạng thái trung gian đều có thể thay đổi.

Một Stream có các stage **filter/map** cũng có thể khác khi chuyển đổi thứ tự stage hoặc có thao tác phụ thuộc kết quả trước. Thay đổi lỗi cần được xử lý như thay đổi hành vi nếu caller phụ thuộc vào nó.

### 8.3. Mutability và aliasing

Vòng lặp có thể trả **ArrayList mutable**, **LinkedHashSet**, một collection sống được giữ trong cache hoặc bản sao với thứ tự xác định. Một collector khác có thể tạo loại collection khác, thay mutability hoặc thứ tự.

**Stream.toList()** trả danh sách unmodifiable. **List.copyOf()** tạo snapshot unmodifiable và không cho phần tử null. **Collectors.toCollection(ArrayList::new)** tạo ArrayList có thể sửa. Những khác biệt này có thể quan trọng ngay cả khi nội dung các phần tử giống nhau.

### 8.4. Null và dữ liệu ngoài miền

Không dùng type annotation hay generic như bằng chứng runtime đã kiểm tra dữ liệu. Một pipeline **map(Product::sku)** có thể ném **NullPointerException** nếu phần tử product là null, cũng như vòng lặp gọi **product.sku()**. Nhưng khi thay bằng **filter(Objects::nonNull)**, ta đã **bỏ qua phần tử lỗi** thay vì giữ hành vi ném lỗi — một thay đổi cần có đặc tả.

Khi thu phần tử vào collection, hãy kiểm tra collector có chấp nhận null và duplicate key hay không. Ví dụ **Collectors.toMap()** có quy tắc lỗi khi trùng key nếu không có merge function; nó không tương đương với vòng lặp **map.put()** luôn ghi đè bản trước.

### 8.5. Tác dụng phụ và một lần hay nhiều lần duyệt

~~~java
List<Event> events = loadEvents();
long urgentCount = events.stream()
        .filter(Event::urgent)
        .count();

events.stream()
        .filter(Event::urgent)
        .forEach(this::publish);
~~~

Ví dụ này duyệt hai lần. Nếu nguồn là collection ổn định, kết quả có thể phù hợp; nếu **loadEvents()** trả một snapshot khác ở lần gọi khác, hoặc các phần tử bị thay đổi giữa hai lượt, cần xem hợp đồng. Ngoài ra, việc gọi **publish** theo Stream có thể khác vòng lặp có cơ chế dừng/rollback nếu phát sự kiện lỗi.

Đặc biệt, **peek()** không nên được dùng để cài đặt một tác dụng phụ bắt buộc của nghiệp vụ: Stream có thể tối ưu hoặc short-circuit theo cách khiến không phải mọi phần tử đều đi qua thao tác trung gian. Dùng **peek** cho quan sát/debug trong phạm vi phù hợp, không dùng để ẩn việc cập nhật DB hay audit.

## 9. Không dùng parallelStream như một “tối ưu miễn phí”

Một vòng lặp tuần tự có các cập nhật phụ thuộc thứ tự không thể đơn giản biến thành:

~~~java
requests.parallelStream().forEach(request -> {
    // Cập nhật chung remaining, totalUnits, danh sách kết quả...
});
~~~

Mỗi callback có thể chạy ở các worker khác nhau; nếu chúng cùng sửa **HashMap**, **ArrayList** hoặc biến đếm, có nguy cơ race và dữ liệu sai. Ngay cả khi thay counter bằng **AtomicLong**, nghiệp vụ **yêu cầu thứ tự ưu tiên SKU** vẫn chưa được giải quyết.

Stream song song phù hợp hơn khi:

- Các phép tính trên phần tử **độc lập** và không dựa vào thứ tự cập nhật state chia sẻ.
- Phép kết hợp kết quả đáp ứng yêu cầu tính đúng, thường cần tính **associative** và identity phù hợp với cách giảm (*reduction*).
- Nguồn dữ liệu, kích thước tải, số CPU, chi phí phối hợp và giới hạn thứ tự đã được đo bằng benchmark phù hợp.
- Kết quả, lỗi và side effect trong môi trường song song được kiểm thử; không đơn thuần đo tốc độ trên một input nhỏ.

Không khẳng định **Stream luôn chậm hơn for** hay **parallelStream luôn nhanh hơn**. Java JIT, loại dữ liệu, khả năng boxing/unboxing, allocation, độ lớn input và đặc tính CPU có thể làm kết quả rất khác. Nếu hiệu năng là yêu cầu, đo bằng công cụ và dữ liệu đại diện; với Java, **JMH** thường là một lựa chọn benchmark micro phù hợp nếu được cấu hình đúng.

## 10. Vòng lặp lồng nhau: khi nào flatMap có ích?

Một vòng lặp duyệt mọi đơn và mọi dòng hàng:

~~~java
List<String> skuList = new ArrayList<>();
for (Order order : orders) {
    for (OrderLine line : order.lines()) {
        if (line.quantity() > 0) {
            skuList.add(line.sku());
        }
    }
}
~~~

Nếu chỉ cần **flatten → filter → map** trên các collection hợp lệ, một pipeline có thể rõ ràng:

~~~java
List<String> skuList = orders.stream()
        .flatMap(order -> order.lines().stream())
        .filter(line -> line.quantity() > 0)
        .map(OrderLine::sku)
        .collect(Collectors.toCollection(ArrayList::new));
~~~

Các kiểu **Order** và **OrderLine** trong đoạn này là mô hình miền minh họa; giả sử **orders** và **order.lines()** là collection có thứ tự và không có phần tử null. Điều phải kiểm tra trước khi đổi:

1. Thứ tự **đơn → dòng** có ý nghĩa không, và nguồn có encounter order được cam kết không?
2. **line.quantity()** hoặc **sku()** có side effect hay chỉ đọc dữ liệu?
3. Phần tử null và collection null được xử lý thế nào?
4. Kết quả có cần là **ArrayList mutable** hay một loại collection khác?
5. Vòng lặp cũ có **break/continue** hoặc khả năng dừng riêng theo từng đơn không?

Khi vòng lặp lồng thực hiện state machine, matching có điều kiện dừng nhiều mức, truy cập DB hoặc cần giữ index cho thuật toán, **flatMap** có thể khiến ý định khó theo dõi hơn. Không coi mọi vòng lặp lồng nhau là vấn đề phải thay.

## 11. Giảm độ khó hiểu mà không thay kiểu duyệt

Có nhiều cách refactoring giữ **for** nhưng cải thiện thiết kế đáng kể:

| Khó khăn thực tế | Kỹ thuật có thể cân nhắc | Điều cần giữ |
| --- | --- | --- |
| Nhiều **if** lồng nhau | **Guard Clauses**, đảo điều kiện phù hợp | Thứ tự lỗi và tác dụng phụ |
| Biến **temp** dùng cho nhiều ý nghĩa | **Split Variable** | Kết quả và thứ tự tính toán |
| Khối logic bên trong loop quá dài | **Extract Function/Method** | Đầu vào, đầu ra và nơi thay state |
| Một phép kiểm tra lặp lại ở nhiều vòng | **Extract Predicate** nếu cùng chính sách | Ngữ nghĩa, dữ liệu đầu vào và ngưỡng |
| Loop sửa sâu dữ liệu của object khác | **Move Method** khi đúng chủ sở hữu invariant | Encapsulation và hợp đồng caller |
| Loop làm nhiều nhiệm vụ độc lập | Tách thành các giai đoạn rõ ràng **nếu** hợp đồng cho phép | Số lần duyệt, trạng thái và thứ tự side effect |
| Nhiều map/set cập nhật cùng nhau | Gom logic vào một API có bất biến rõ | Không tạo GodContext/accumulator khó hiểu |
| Loop rối vì nhiều dạng dữ liệu | Dùng Value Object/Parameter Object có ngữ nghĩa khi cần | Không bọc kiểu nguyên thủy máy móc |

**Đừng tách thành nhiều lượt duyệt khi điều đó thay hành vi.** Nếu trước đây mỗi yêu cầu được kiểm tra rồi ghi lần lượt, tách thành một lượt validate và một lượt ghi có thể đổi thứ tự exception, trạng thái quan sát và hiệu năng. Tách nhiệm vụ chỉ an toàn khi được kiểm chứng.

### Đặt tên cho điều kiện phức tạp

~~~java
if (order.isPaid()
        && !order.isOnHold()
        && order.remainingDays() > 0) {
    sendReminder(order);
}
~~~

Có thể trích một predicate **isEligibleForReminder(order)** khi đó thật sự là một khái niệm nghiệp vụ được nhiều nơi dùng hoặc làm rõ ý định. Nhưng tránh đặt **check()**, **isValid()** chung chung. Và nếu predicate đọc dữ liệu biến đổi hoặc có side effect, cần xem thứ tự đánh giá khi di chuyển logic.

## 12. Đừng tối ưu theo số dòng hoặc số thao tác Stream

Một câu dài với nhiều bước:

~~~java
return data.stream().filter(x -> x != null).map(x -> transform(x))
        .filter(y -> conditionA(y) && (conditionB(y) || conditionC(y)))
        .collect(Collectors.groupingBy(y -> category(y)))
        .entrySet().stream().sorted(comparingSomething())
        .map(entry -> buildOutput(entry)).toList();
~~~

có thể hợp lệ, nhưng không tự dễ hiểu hơn một thuật toán được chia bước có tên. Nếu ý định của các phép biến đổi phức tạp, tách thành helper rõ ràng hoặc các giai đoạn có **kiểu trung gian** có thể giúp review, debug và test. Đôi khi giữ một vài vòng **for** dễ theo dõi hơn.

**Độ ngắn là tín hiệu rất yếu của khả năng bảo trì.** Những thứ nên đo/quan sát là:

| Chỉ số hoặc bằng chứng | Giúp trả lời | Giới hạn |
| --- | --- | --- |
| Số mục đích được trộn trong một loop | Loop có đang làm nhiều trách nhiệm không? | Một loop có hai biến đếm độc lập vẫn có thể rõ |
| Độ sâu nesting và số điều kiện thoát | Có khó lần theo control flow không? | Một trạng thái giao thức phức tạp có thể cần nhiều nhánh |
| Số chỗ thay state ngoài phạm vi loop | Có side effect hoặc aliasing khó hiểu không? | Ghi log, metric có thể là hành vi hợp lệ |
| Lỗi chỉ xuất hiện khi đổi thứ tự | Có state hoặc dependency theo thứ tự không? | Không phải lỗi nào cũng do loop |
| Số test cần biết state bên trong | Encapsulation có yếu không? | Có thể cần integration test do nghiệp vụ |
| Thời gian review/debug một thay đổi tương đương | Mã mới có dễ bảo trì hơn không? | Bị ảnh hưởng bởi người review và mức độ yêu cầu |
| Hiệu năng và cấp phát bộ nhớ | Có đổi chi phí duyệt/bộ nhớ không? | Cần đo trong cùng workload; không suy từ cú pháp |

Mục tiêu là **mã diễn đạt đúng thuật toán và rủi ro rõ ràng**, không phải đạt tỷ lệ Stream cao hay không còn từ khóa **for**.

## 13. Một quy trình quyết định cụ thể

1. **Mô tả vấn đề:** Vòng lặp nào khó hiểu, vì sao? Tên biến, nesting, side effect, phụ thuộc thứ tự hay khối quá dài?
2. **Ghi hợp đồng:** Thứ tự phần tử, ngưỡng, xử lý null, loại lỗi, thời điểm dừng, kiểu/mutability của kết quả, tác dụng phụ và API.
3. **Phân loại phép duyệt:** Lọc/map thuần, tổng hợp có phép kết hợp phù hợp, tìm kiếm thoát sớm, hay trạng thái phụ thuộc phần tử trước?
4. **Đặt giả thuyết:** Stream có giúp giảm trách nhiệm và làm mục tiêu rõ hơn không? Có một vòng **for + guard clause** đơn giản hơn không?
5. **Tạo baseline tests:** Kiểm tra đầu vào trống, biên, phần tử lặp, giá trị không hợp lệ, thứ tự lỗi, output và side effect quan trọng.
6. **Thử phương án nhỏ nhất:** Đổi tên, Extract Function, guard clause, split variable; dùng Stream khi pipeline là mô hình thích hợp.
7. **So sánh hành vi:** Kiểm tra cả trường hợp lỗi và kết quả không có phần tử, loại collection, encounter order và cách xử lý resource.
8. **Review khả năng đọc:** Người không viết code có thể mô tả các bước và tìm lỗi nhanh không?
9. **Đo nếu nhạy hiệu năng:** Không đoán hiệu quả của Stream, boxing, collector hoặc parallelism.
10. **Tách thay đổi nghiệp vụ:** Nếu phát hiện validation sai hoặc race condition, xử lý đó như bug fix có test và đặc tả riêng.

Sơ đồ gợi ý:

~~~text
           Vòng lặp khó hiểu?
                   |
                   v
       Xác định mục đích và hợp đồng
                   |
          +--------+--------+
          |                 |
    Lọc/map thuần      Trạng thái phụ thuộc
          |             thứ tự / side effect
          v                 |
     So sánh for           v
      với Stream       Làm rõ for, guard,
          |            helper và ownership
          +--------+--------+
                   |
                   v
            Test trước/sau
                   |
                   v
         Review tính dễ đọc và đo
~~~

Một vòng **for** rõ ràng là kết quả refactoring hợp lệ. Không cần tạo Stream để chứng minh đã sửa code smell.

## 14. Liên hệ với các code smell khác

| Code smell | Vòng lặp khó hiểu có thể liên quan | Điều cần tránh |
| --- | --- | --- |
| **Long Method** | Nhiều bước tính toán và I/O bị nhét trong một loop dài | Thay bằng một lambda dài tương đương, không tách trách nhiệm |
| **Large Class** | Một lớp chứa nhiều vòng lặp xử lý pricing, report, notification | Chuyển tất cả sang Stream nhưng vẫn để một lớp sở hữu quá nhiều việc |
| **Duplicate Code** | Các loop lặp cùng phép kiểm tra hoặc thuật toán | Gom hai chính sách độc lập chỉ vì cấu trúc duyệt giống |
| **Feature Envy** | Loop liên tục đọc/sửa field của object khác | Dùng **map()** vẫn xâm phạm invariant của object bên ngoài |
| **Shotgun Surgery** | Một thay đổi quy tắc phải sửa nhiều loop rải khắp module | Chỉ đổi cú pháp thay vì tập trung đúng nguồn chính sách |

Ví dụ, có hai vòng for cùng duyệt đơn hàng nhưng một vòng làm audit theo hợp đồng pháp lý, một vòng dựng nhãn cho UI. Chúng có thể có quyền sở hữu và cách thay đổi khác nhau. Không nên hợp nhất chỉ vì đều lặp qua **orders**.

## 15. Những sai lầm thường gặp khi “hiện đại hóa” vòng lặp

**Dùng Stream dù có state phụ thuộc thứ tự.** Lambda được viết để update **remainingStock** của các phần tử trước, nhưng người bảo trì tưởng mỗi phần tử độc lập và chuyển sang parallel.

**Dùng AtomicInteger/AtomicLong để né quy tắc biến local effectively final.** Loại biến atomic chỉ giải quyết một phần tính nguyên tử của counter, không tự bảo vệ toàn bộ thuật toán, thứ tự hoặc map cùng cập nhật.

**Thêm peek() cho I/O nghiệp vụ.** **peek** không cam kết mọi phần tử được quan sát trong mọi tối ưu hóa/short-circuit; các side effect bắt buộc nên đặt ở ranh giới điều phối rõ ràng.

**Đổi findFirst thành findAny.** Nếu phải chọn phần tử đầu tiên trong danh sách có thứ tự, **findAny()** không bảo đảm đó là phần tử đầu tiên.

**Đổi loại kết quả mà không xem hợp đồng.** **Stream.toList()** unmodifiable có thể khác với **ArrayList** mutable, hoặc **Collectors.toMap()** có hành vi khác **put()** khi key trùng.

**Tự bỏ qua null hoặc dữ liệu lỗi.** Thêm **filter(Objects::nonNull)** không phải một refactoring vô hại nếu trước đó dữ liệu không hợp lệ làm chương trình ném lỗi.

**Tách một lượt thành nhiều lượt duyệt.** Có thể đổi thứ tự validation/exception, thời điểm side effect và tiêu thụ thêm bộ nhớ.

**Dùng parallelStream để tối ưu khi chưa đo.** Với state chia sẻ, side effect, encounter order hoặc tác vụ nhỏ, kết quả có thể sai hoặc chậm hơn.

**Gộp mọi thứ thành một biểu thức khó debug.** Một pipeline ngắn hơn nhưng có 8 lambda lồng nhau đôi khi chỉ che một Long Method bên trong biểu thức.

**Không xem resource của nguồn.** Với Stream lấy từ file hoặc I/O, cần xử lý lifecycle; Stream từ **Files.lines(path)** phải được đóng, thường bằng **try-with-resources**. Stream từ collection thông thường không có cùng nghĩa vụ đóng tài nguyên.

## 16. Bài tập tình huống

### Tình huống A — Tìm đơn đầu tiên bị khóa

Một hàm dùng **for** duyệt danh sách đơn theo thứ tự và trả đơn đầu tiên có **locked == true**. Reviewer yêu cầu đổi sang **parallelStream().filter(...).findAny()**.

**Câu hỏi:** Có bảo toàn hợp đồng không?

**Gợi ý:** Không nếu hợp đồng chọn đơn đầu tiên theo thứ tự. **findAny()** cho phép chọn phần tử bất kỳ. Giữ **for + return** hoặc dùng **stream().filter(...).findFirst()** nếu làm rõ ý định, với dữ liệu và lỗi phù hợp.

### Tình huống B — Danh sách SKU có thể sửa

API cũ trả **ArrayList<String>** và caller thêm mục vào kết quả. Một PR thay vòng **for** bằng **stream().filter(...).map(...).toList()**.

**Câu hỏi:** Có gì cần kiểm tra?

**Gợi ý:** Trong Java 17, **Stream.toList()** trả unmodifiable list. Nếu khả năng chỉnh sửa là hợp đồng public, dùng collector tạo **ArrayList** hoặc quản lý migration thay đổi hợp đồng. Không chỉ so sánh các phần tử.

### Tình huống C — Phân bổ tồn kho

Một vòng lặp xử lý các yêu cầu SKU theo thứ tự, giảm số lượng còn của từng SKU và dừng ngay khi không đủ. Nhóm muốn dùng **parallelStream()** vì dữ liệu lớn.

**Câu hỏi:** Vì sao số lượng yêu cầu lớn chưa đủ để song song hóa?

**Gợi ý:** Các yêu cầu trùng SKU phụ thuộc vào lượng còn sau phần tử trước. Song song hóa có thể làm thứ tự ưu tiên và quyết định đủ hàng khác đi, đồng thời HashMap mutable không an toàn. Phải thay thuật toán/hợp đồng có chủ đích và kiểm chứng nếu thật sự cần parallelism.

### Tình huống D — Gửi email và kiểm tra lỗi

Vòng **for** gửi từng email, dừng khi một lần gửi thất bại, rồi ghi audit thất bại cho đúng địa chỉ. Một người viết **emails.stream().map(this::send).toList()**.

**Câu hỏi:** Điều gì ngoài số email được gửi cần kiểm tra?

**Gợi ý:** Thứ tự gửi, lỗi được ném, thời điểm dừng, side effect, retry, audit và transaction nếu có. Không nên dùng **map()** chủ yếu để gọi tác vụ I/O; một vòng lặp điều phối rõ có thể phù hợp hơn.

### Tình huống E — Lọc sản phẩm

Vòng for chỉ duyệt danh sách sản phẩm, lọc **active** rồi đưa SKU vào một **ArrayList**. Không có state dùng chung hay side effect trong getter.

**Câu hỏi:** Stream có phù hợp không?

**Gợi ý:** Có thể. **filter(Product::active).map(Product::sku)** rõ ràng, và **Collectors.toCollection(ArrayList::new)** giữ mutability khi cần. Vòng for ngắn ban đầu cũng có thể được giữ nếu team thấy nó dễ đọc hơn.

### Tình huống F — Stream từ file

Một hàm dùng **Files.lines(path)** để lọc và đọc các dòng log, nhưng không đóng Stream sau khi terminal operation xong.

**Câu hỏi:** Vì sao việc thay vòng đọc file bằng Stream chưa đủ an toàn?

**Gợi ý:** Stream dùng tài nguyên I/O cần được đóng. Dùng **try-with-resources** và kiểm tra encoding, exception, thời điểm đọc, giới hạn bộ nhớ và hành vi khi file thay đổi. Không chỉ thay cú pháp rồi coi lifecycle đã được xử lý.

## 17. Checklist review trước khi thay vòng lặp bằng Stream

1. **Mục đích:** Vòng lặp đang lọc, map, tìm kiếm, tổng hợp hay điều phối trạng thái?
2. **Nỗi đau thực:** Mã khó hiểu vì cú pháp for, nesting, tên biến, side effect hay quá nhiều trách nhiệm?
3. **Thứ tự:** Nguồn có encounter order và caller có phụ thuộc vào thứ tự/điểm dừng không?
4. **Trạng thái:** Phần tử hiện tại có phụ thuộc kết quả cập nhật của phần tử trước không?
5. **Short-circuit:** **break**, **return**, **findFirst**, **anyMatch**, **takeWhile** có tương đương trong miền hợp lệ không?
6. **Lỗi:** Thứ tự validation, exception đầu tiên và hành vi sau lỗi có được giữ?
7. **Side effect:** Lambda/collector có ghi I/O, cache, event, audit hoặc trạng thái ngoài không?
8. **Kết quả:** Collection type, mutability, thứ tự, null và duplicate key có giữ hợp đồng không?
9. **Laziness:** Pipeline được tiêu thụ đúng một lần? Có logic đang dựa vào stage luôn chạy không?
10. **Concurrency:** Có ai dùng **parallelStream()**? Thuật toán và dữ liệu có an toàn không?
11. **Resource:** Nếu nguồn là file/network, có đóng đúng cách và bảo vệ lỗi không?
12. **Giải pháp nhỏ:** Guard clause, Extract Function, Split Variable hoặc giữ for có rõ hơn không?
13. **Test:** Có test đầu vào rỗng, biên, phần tử lặp, thứ tự, lỗi và side effect tương ứng?
14. **Bằng chứng lợi ích:** Mã sau có dễ đọc/review/test hơn, hay chỉ ngắn và “hiện đại” hơn?

## Ghi nhớ

- **Confusing Loops là dấu hiệu về sự khó hiểu của ý định, trạng thái và điều khiển**, không phải lệnh phải xóa mọi vòng **for**.
- **Stream phù hợp với các phép biến đổi dữ liệu rõ ràng, độc lập, ít side effect**; vòng lặp tường minh thường tốt hơn cho quy trình có trạng thái phụ thuộc thứ tự, lỗi fail-fast hoặc cleanup phức tạp.
- **Guard clause, đổi tên và tách helper có thể giải quyết smell mà không đổi kiểu duyệt.** Một lambda dài chứa lại logic cũ không phải cải thiện thật.
- **Bảo toàn hợp đồng gồm nhiều thứ hơn nội dung kết quả:** thứ tự, nhánh dừng, exception, mutability, null, duplicate key, side effect và resource.
- **Không suy hiệu năng từ cú pháp**, đặc biệt với **parallelStream()**. Chọn phương án bằng ngữ cảnh, test, khả năng bảo trì và phép đo đại diện, tránh biến mọi vòng lặp thành biểu thức khó đọc.
