# Thu hẹp phạm vi và xác định chủ sở hữu của trạng thái

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **Mutable Data (dữ liệu khả biến)** là một code smell đáng điều tra khi nhiều nơi có thể sửa cùng trạng thái mà không rõ ai chịu trách nhiệm bảo vệ tính đúng đắn.
- Xác định **phạm vi tồn tại, phạm vi chia sẻ và chủ sở hữu trạng thái** ở các mức biến cục bộ, đối tượng, domain aggregate, request, transaction và hệ thống phân tán.
- Nhận diện rủi ro **aliasing (nhiều tham chiếu đến cùng đối tượng), trạng thái trung gian không hợp lệ, dữ liệu dẫn xuất bị lệch, side effect ẩn và cập nhật đồng thời**.
- Cân nhắc **Encapsulate Variable, Split Variable, Change Reference to Value, Remove Setting Method, Move Method** và sử dụng snapshot hoặc immutable value object theo ngữ cảnh.
- Kiểm chứng quyết định bằng **đọc caller, test bất biến, lịch sử thay đổi, chỉ số và điều kiện vận hành**, thay vì biến mọi đối tượng thành bất biến một cách máy móc.

## 1. Mutable Data là gì và khi nào trở thành vấn đề?

Một giá trị **khả biến (mutable)** có thể thay đổi sau khi được tạo. Ví dụ:

```java
int retryCount = 0;
retryCount++;

List<String> items = new ArrayList<>();
items.add("SKU-01");
```

Những thao tác này không tự động xấu. Biến cục bộ `retryCount` được dùng trong một vòng lặp rõ ràng, hoặc một danh sách chỉ do một hàm tạo và sửa, thường rất dễ hiểu.

Vấn đề xuất hiện khi **một trạng thái có thể bị sửa từ nhiều nơi**, trong khi người đọc không biết:

- **Ai được phép sửa?** Controller, service, đối tượng miền, repository hay một thành phần khác?
- **Khi nào được sửa?** Trước thanh toán, sau khi chốt đơn, trong transaction, hay sau khi phát hành sự kiện?
- **Điều gì phải luôn đúng?** Tổng tiền khớp các dòng hàng, tồn kho không âm, trạng thái thanh toán tuân theo chuyển trạng thái hợp lệ.
- **Ai quan sát thay đổi?** Những đối tượng đang giữ tham chiếu cũ, cache, màn hình, webhook và các dịch vụ khác.
- **Sự thay đổi có cần đồng bộ không?** Một request đơn luồng khác với nhiều worker cùng ghi database.

Ví dụ sau làm lộ trạng thái trực tiếp:

```java
final class MutableOrder {
    public final List<OrderLine> lines = new ArrayList<>();
    public long totalVnd;
}
```

Caller có thể thêm hoặc xóa dòng hàng qua `order.lines`, trong khi `order.totalVnd` không đổi. Một caller khác có thể gán `totalVnd = -1` mà không cần giải thích. Nếu cả hai trường đều là nguồn dữ liệu được tin cậy, đơn hàng có thể rơi vào **trạng thái mâu thuẫn**.

**Cốt lõi của bài:** không phải “cấm mutation”, mà là **thu hẹp quyền thay đổi vào nơi biết và bảo vệ các bất biến**.

## 2. Ba câu hỏi về một trạng thái

Để chẩn đoán Mutable Data có hệ thống, hãy tách ba khái niệm thường bị trộn.

### 2.1. Phạm vi (scope): dữ liệu sống và được nhìn thấy ở đâu?

- **Biến cục bộ:** chỉ tồn tại trong một hàm hay khối, thường ít nơi có thể sửa.
- **Trường của một đối tượng:** nhiều phương thức có thể truy cập, tùy khả năng đóng gói.
- **Đối tượng chia sẻ trong request:** các bước xử lý của một request có thể cùng giữ tham chiếu.
- **Singleton / static / cache:** nhiều request hoặc worker trong cùng tiến trình có thể cùng truy cập.
- **Database / distributed cache:** nhiều tiến trình, dịch vụ hoặc phiên bản ứng dụng có thể ghi cùng dữ liệu.
- **Sự kiện và bản sao ở nhiều dịch vụ:** một trạng thái có thể được nhân bản để đọc; không phải mọi nơi giữ bản sao đều có quyền ra quyết định cập nhật.

Phạm vi càng rộng, việc suy luận và đồng bộ thường càng khó. Tuy nhiên, **phạm vi lớn không tự động là smell**: một kho dữ liệu dùng chung có thể là yêu cầu của hệ thống.

### 2.2. Chủ sở hữu (owner): ai quyết định trạng thái hợp lệ?

Chủ sở hữu không nhất thiết là **lớp chứa field**. Đó là thành phần hoặc ranh giới **có trách nhiệm thực thi quy tắc thay đổi**.

Ví dụ:

- `ShoppingCart` có thể sở hữu thao tác thêm, bớt và đổi số lượng mặt hàng.
- `Payment` hoặc một payment aggregate có thể sở hữu chuyển trạng thái `PENDING → AUTHORIZED → CAPTURED`.
- Inventory service và cơ sở dữ liệu có thể là nơi quyết định **tồn kho còn có thể giữ chỗ**.
- Hóa đơn đã phát hành có thể giữ **snapshot số tiền đã chốt**, không lấy lại số tiền từ giỏ hàng hiện tại.

Nếu một `OrderController` tự sửa mọi field của cart, và một `DiscountService` tự sửa tổng tiền, hệ thống chưa phân định rõ nơi giữ bất biến.

### 2.3. Quyền thay đổi (mutation authority): ai có thể thực hiện lệnh ghi?

Quyền thay đổi được thể hiện qua API và cả điều kiện vận hành:

- `private` field, không trả trực tiếp một collection mutable ra ngoài.
- Phương thức có ý nghĩa như `changeQuantity()` hoặc `markPaid()`, thay cho `setAnything()`.
- Transaction, optimistic locking, phân quyền, điều kiện trạng thái và idempotency khi cần.
- Kiểm soát nguồn sự thật: service khác có thể nhận **event/snapshot** nhưng không tùy tiện ghi vào kho dữ liệu của chủ sở hữu.

**Quan trọng:** việc đặt field là `private` **chưa đủ** nếu getter vẫn trả về chính danh sách có thể chỉnh sửa hoặc nếu người khác dùng API tùy ý bỏ qua bất biến.

## 3. Dấu hiệu cần đọc kỹ trong mã

| Tín hiệu | Rủi ro có thể có | Cần xác nhận điều gì? |
| --- | --- | --- |
| Public mutable field hoặc setter cho mọi thuộc tính | Caller phá bất biến hoặc đổi trạng thái ngoài quy trình | Trường có thật sự cần cập nhật tùy ý không? |
| Getter trả về `List`/`Map` mutable nội bộ | Caller sửa “lén” qua tham chiếu | Có defensive copy hoặc read-only view phù hợp chưa? |
| Hai hoặc nhiều trường có thể sửa độc lập nhưng phải đồng bộ | Giá trị dẫn xuất bị lệch | Có thể tính lại từ một nguồn sự thật không? |
| Phương thức thay đổi object được truyền vào mà tên không nói rõ | Side effect ẩn, test khó dự đoán | Có thể chuyển thành hàm trả kết quả hoặc API có tên mutation không? |
| Dùng nhiều `static` mutable field | Trạng thái giữa request/test ảnh hưởng lẫn nhau | Phạm vi tiến trình có cần chia sẻ không? |
| Có nhiều alias tới cùng object | Một người sửa, nơi khác quan sát bất ngờ | Tham chiếu có vượt qua ranh giới trách nhiệm không? |
| Nhiều nhánh cùng sửa một biến cho các ý nghĩa khác nhau | Khó theo dõi vòng đời và mục đích biến | Có nên **Split Variable** hoặc tách phép tính? |
| Một trạng thái thay đổi bởi nhiều job/process | Lost update, double charge, bất nhất | DB transaction, version, lock, idempotency được bảo vệ ở đâu? |

Không kết luận chỉ từ một setter. Một entity có lifecycle và thay đổi có chủ đích **phải có khả năng thay đổi**; thiết kế đúng là giới hạn **cách thay đổi**, không phải loại bỏ mọi mutation.

## 4. Ví dụ xuyên suốt: giỏ hàng bị chia sẻ và sửa từ nhiều nơi

Xét hệ thống giỏ hàng có các giả định:

- Mỗi dòng hàng gồm mã SKU, đơn giá VND không âm và số lượng nguyên dương.
- Trong phạm vi ví dụ, một giỏ hàng không có hai dòng cùng SKU.
- **Tổng tiền hàng** bằng tổng `đơn giá × số lượng` và chưa tính thuế, giảm giá hoặc vận chuyển.
- Các ví dụ Java sử dụng `long` cho VND và kiểm tra tràn số để minh họa; hệ thống thật có thể dùng kiểu `Money` với đơn vị và quy tắc làm tròn rõ ràng.

### 4.1. Trước: nhiều nơi có thể sửa cùng dữ liệu

```java
final class MutableCart {
    final List<CartLine> lines = new ArrayList<>();
    long subtotalVnd;
}

final class CartLine {
    String sku;
    long unitPriceVnd;
    int quantity;

    CartLine(String sku, long unitPriceVnd, int quantity) {
        this.sku = sku;
        this.unitPriceVnd = unitPriceVnd;
        this.quantity = quantity;
    }
}
```

Một nơi thêm dòng hàng:

```java
cart.lines.add(new CartLine("BOOK", 100_000L, 2));
cart.subtotalVnd += 200_000L;
```

Một nơi khác thay đổi số lượng:

```java
cart.lines.get(0).quantity = 3;
// Quên cập nhật subtotalVnd.
```

Nơi thứ ba chỉ tin `subtotalVnd` để tạo báo giá:

```java
long payableVnd = cart.subtotalVnd;
```

Kết quả có thể lệch: hai dòng thao tác trên danh sách phản ánh **300.000đ**, trong khi số tiền đã lưu ở biến `subtotalVnd` vẫn là **200.000đ**.

Đây là ví dụ **mâu thuẫn giữa dữ liệu gốc và dữ liệu dẫn xuất**. Tách logic thêm hàng thành các helper nhỏ chưa chắc giải quyết vấn đề nếu mọi caller vẫn có quyền viết vào `lines` và `subtotalVnd`.

### 4.2. Alias khiến thay đổi trở nên bất ngờ

Ngay cả khi field không public, một getter có thể làm lộ tham chiếu:

```java
final class CartWithLeakyGetter {
    private final List<CartLine> lines = new ArrayList<>();

    List<CartLine> lines() {
        return lines; // Trả chính collection mutable nội bộ.
    }
}
```

Caller có thể thực hiện:

```java
List<CartLine> exposed = cart.lines();
exposed.clear();
```

Mặc dù `lines` được khai báo `private`, dữ liệu vẫn bị xóa trực tiếp từ bên ngoài. Đây là **aliasing**: `exposed` và `cart.lines` trỏ đến **cùng collection**.

Nếu `CartLine` cũng mutable, việc trả danh sách **không cho phép thêm/xóa** vẫn chưa đủ: caller có thể sửa trực tiếp thuộc tính của từng phần tử.

## 5. Bước refactoring 1: xác định ai sở hữu trạng thái giỏ hàng

Giả thuyết thiết kế:

> **ShoppingCart là nơi duy nhất thay đổi danh sách mặt hàng và bảo vệ những quy tắc liên quan đến danh sách ấy.** Caller có thể yêu cầu thêm hoặc đổi số lượng, nhưng không tự sửa collection.

Một phiên bản dùng Java 17 có thể tổ chức như sau:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record CartLine(String sku, long unitPriceVnd, int quantity) {
    CartLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        if (unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid cart line");
        }
    }

    long lineTotalVnd() {
        return Math.multiplyExact(unitPriceVnd, (long) quantity);
    }
}

record CartSnapshot(List<CartLine> lines) {
    CartSnapshot {
        lines = List.copyOf(lines);
    }

    long subtotalVnd() {
        long total = 0L;
        for (CartLine line : lines) {
            total = Math.addExact(total, line.lineTotalVnd());
        }
        return total;
    }
}

final class ShoppingCart {
    private final List<CartLine> lines = new ArrayList<>();

    void addLine(CartLine line) {
        Objects.requireNonNull(line, "line");
        boolean duplicateSku = lines.stream()
            .anyMatch(existing -> existing.sku().equals(line.sku()));

        if (duplicateSku) {
            throw new IllegalArgumentException("Duplicate SKU");
        }

        lines.add(line);
    }

    void changeQuantity(String sku, int newQuantity) {
        Objects.requireNonNull(sku, "sku");
        if (newQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        for (int i = 0; i < lines.size(); i++) {
            CartLine old = lines.get(i);
            if (old.sku().equals(sku)) {
                lines.set(
                    i,
                    new CartLine(old.sku(), old.unitPriceVnd(), newQuantity)
                );
                return;
            }
        }

        throw new IllegalArgumentException("SKU not in cart");
    }

    CartSnapshot snapshot() {
        return new CartSnapshot(lines);
    }
}
```

Phiên bản này minh họa một số lựa chọn quan trọng:

1. `ShoppingCart` **sở hữu collection mutable**. Không có caller nào được nhận reference tới chính `ArrayList` nội bộ.
2. `CartLine` là **record bất biến nông** với những thành phần đều là giá trị bất biến hoặc primitive, nên caller không thể sửa `quantity` của một dòng sau khi tạo.
3. `addLine()` và `changeQuantity()` biểu diễn **hành động nghiệp vụ có tên**, cho phép kiểm tra bất biến trước khi thay đổi.
4. `CartSnapshot` giữ danh sách đã được sao chép và không thể sửa qua API danh sách được trả ra.
5. `subtotalVnd()` được **tính từ các dòng hàng**, không tồn tại một field có thể gán độc lập với dữ liệu gốc.

### 5.1. Vì sao không lưu cả `subtotalVnd` như một field?

Nếu tổng tiền chỉ là phép tính dẫn xuất từ các dòng hàng, lưu thêm một bản copy mutable tạo ra một bất biến cần duy trì:

```text
subtotalVnd == sum(line.unitPriceVnd * line.quantity)
```

Bất kỳ nơi nào quên cập nhật một trong hai phía có thể làm lệch dữ liệu. Khi tính tổng không quá tốn kém, **Replace Derived Variable with Query** — tính kết quả từ dữ liệu gốc tại thời điểm cần — thường giảm rủi ro.

Nếu hiệu năng yêu cầu cache tổng, việc lưu giá trị dẫn xuất vẫn có thể hợp lý, nhưng owner phải bảo vệ cách **cập nhật, vô hiệu hóa cache và kiểm tra nhất quán**. Không nên mặc định rằng tính lại luôn miễn phí.

### 5.2. Vì sao dùng snapshot?

Snapshot tạo **bản đọc có ý nghĩa tại một thời điểm**. Caller có thể dùng:

```java
ShoppingCart cart = new ShoppingCart();
cart.addLine(new CartLine("BOOK", 100_000L, 2));

CartSnapshot quoted = cart.snapshot();
long quoteSubtotal = quoted.subtotalVnd(); // 200.000 VND

cart.changeQuantity("BOOK", 3);

long currentSubtotal = cart.snapshot().subtotalVnd(); // 300.000 VND
// quoted vẫn diễn đạt giỏ hàng ở thời điểm lấy snapshot: 200.000 VND.
```

Điều quan trọng:

- Snapshot **không thay đổi** chỉ vì giỏ hàng gốc thay đổi sau đó.
- Snapshot không có nghĩa đơn hàng đã được **chốt giao dịch**. Việc báo giá, đặt đơn và thanh toán cần ranh giới nghiệp vụ riêng.
- `List.copyOf` tạo danh sách không thể thay đổi về cấu trúc nhưng **sao chép nông**. Ở đây `CartLine` bất biến theo thiết kế, nên phần tử không bị sửa từ bên ngoài. Nếu phần tử là đối tượng mutable, cần xem xét snapshot sâu hơn hoặc kiểu value object phù hợp.
- `ShoppingCart` trong ví dụ **không thread-safe**. Nếu nhiều luồng cùng thao tác, cần có cơ chế đồng bộ hoặc sở hữu state ở tầng phù hợp.

**Không gọi mọi DTO bất biến là “event” hoặc “transaction snapshot”.** Tên kiểu phải phản ánh ý nghĩa và thời điểm hiệu lực thật.

## 6. Kiểm chứng bằng test: ranh giới ghi có được bảo vệ?

Test nên trả lời **hai câu hỏi khác nhau**:

1. Thay đổi hợp lệ có tạo kết quả đúng theo quy tắc?
2. Caller bên ngoài có thể vượt qua chủ sở hữu để gây trạng thái không hợp lệ hay không?

### 6.1. Unit test JUnit 5 cho ví dụ

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShoppingCartTest {
    @Test
    void subtotalReflectsQuantityChange() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", 100_000L, 2));

        assertEquals(200_000L, cart.snapshot().subtotalVnd());

        cart.changeQuantity("BOOK", 3);

        assertEquals(300_000L, cart.snapshot().subtotalVnd());
    }

    @Test
    void snapshotDoesNotChangeWhenCartChanges() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", 100_000L, 2));

        CartSnapshot before = cart.snapshot();
        cart.changeQuantity("BOOK", 3);

        assertEquals(200_000L, before.subtotalVnd());
        assertEquals(300_000L, cart.snapshot().subtotalVnd());
    }

    @Test
    void callerCannotMutateSnapshotList() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", 100_000L, 1));

        List<CartLine> view = cart.snapshot().lines();

        assertThrows(
            UnsupportedOperationException.class,
            () -> view.add(new CartLine("PEN", 10_000L, 1))
        );

        assertEquals(100_000L, cart.snapshot().subtotalVnd());
    }

    @Test
    void rejectsDuplicateSkuAndInvalidQuantity() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", 100_000L, 1));

        assertThrows(
            IllegalArgumentException.class,
            () -> cart.addLine(new CartLine("BOOK", 90_000L, 1))
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> cart.changeQuantity("BOOK", 0)
        );
    }

    @Test
    void rejectsArithmeticOverflowWhenSubtotalIsQueried() {
        ShoppingCart cart = new ShoppingCart();
        cart.addLine(new CartLine("BOOK", Long.MAX_VALUE, 2));

        assertThrows(
            ArithmeticException.class,
            () -> cart.snapshot().subtotalVnd()
        );
    }
}
```

Đây là test cho **mô hình và bất biến minh họa**. Nó không chứng minh các quy tắc giảm giá, thuế, vận chuyển hay thanh toán thực tế đã đúng.

### 6.2. Test quan trọng hơn việc đếm dòng

Một lần refactor có thể biến 30 dòng setter thành 20 dòng wrapper nhưng vẫn cho caller ghi state sai. Test tốt nên bảo vệ:

- Không thể thêm dòng hàng có SKU rỗng hoặc số lượng không hợp lệ.
- Đổi số lượng làm tổng tiền tính từ dữ liệu gốc thay đổi đúng.
- Snapshot trước thay đổi không bị sửa theo giỏ hàng.
- Caller không thể chỉnh list trả về.
- Các trạng thái lỗi và tràn số được xử lý theo hợp đồng.
- Các tương tác hệ thống bên ngoài sử dụng **giá trị đã xác nhận ở đúng thời điểm**.

Nếu các test chỉ kiểm tra getter/setter hoạt động, ta chưa chứng minh **phạm vi mutation được thu hẹp có ích**.

## 7. Thu hẹp phạm vi hơn nữa: biến cục bộ và dữ liệu tạm

Không phải state nào cũng cần một domain object. Nhiều trường hợp chỉ cần giảm **vòng đời của biến**.

### 7.1. Đừng giữ trạng thái tạm trên field nếu chỉ dùng trong một phép tính

Ví dụ một service có field mutable để tính toán:

```java
final class PriceCalculator {
    private long runningTotalVnd;

    long sum(List<Long> amounts) {
        runningTotalVnd = 0L;
        for (long amount : amounts) {
            runningTotalVnd += amount;
        }
        return runningTotalVnd;
    }
}
```

Nếu một instance được dùng cho nhiều request hoặc nhiều luồng, field `runningTotalVnd` có thể bị ghi xen kẽ. Kể cả không có concurrency, nó làm phép tính phụ thuộc trạng thái trước đó của object.

Có thể đưa state về biến cục bộ:

```java
final class PriceCalculator {
    long sum(List<Long> amounts) {
        long runningTotalVnd = 0L;
        for (long amount : amounts) {
            runningTotalVnd = Math.addExact(runningTotalVnd, amount);
        }
        return runningTotalVnd;
    }
}
```

Đây là một cải thiện có điều kiện: biến tạm chỉ cần tồn tại trong lời gọi `sum()`, không cần ở phạm vi toàn đối tượng.

**Lưu ý:** ví dụ thứ hai có thêm kiểm tra tràn số qua `Math.addExact`, nên khác hành vi với phép `+=` khi tràn. Trong một refactoring nhằm giữ nguyên hành vi, nên xử lý thay đổi quy tắc tràn số **riêng biệt**, hoặc áp dụng kiểm tra cùng dạng cho cả hai phiên bản trước khi so sánh.

### 7.2. Split Variable: một biến đừng mang nhiều ý nghĩa

```java
long amount = subtotalVnd;
amount -= discountVnd;
amount += shippingFeeVnd;
return amount;
```

Đoạn này không nhất thiết sai. Tuy nhiên, nếu có nhiều nhánh và một biến được tái sử dụng cho **tổng trước giảm, tổng sau giảm và tổng phải trả**, việc xem diff và debug có thể khó.

Một phiên bản thể hiện các bước rõ hơn:

```java
long discountedSubtotalVnd = subtotalVnd - discountVnd;
long payableVnd = discountedSubtotalVnd + shippingFeeVnd;
return payableVnd;
```

Khi trạng thái cần được truy vết theo ý nghĩa nghiệp vụ, **Split Variable** có thể hữu ích hơn một comment giải thích biến đang biểu diễn gì tại từng vị trí.

Không áp dụng máy móc cho bộ đếm vòng lặp hoặc accumulator có **cùng ý nghĩa** trong suốt vòng đời.

## 8. Xác định chủ sở hữu theo ranh giới nghiệp vụ

Một state không nên được quyết định chỉ bằng cấu trúc lớp chứa nó. Đặc biệt trong domain, câu hỏi **ai được thực hiện chuyển trạng thái** quan trọng hơn vị trí field.

### 8.1. Ví dụ trạng thái đơn hàng

Giả sử đơn hàng có các trạng thái:

- `CREATED`: mới tạo, chưa được xác nhận thanh toán.
- `PAID`: đã xác nhận thanh toán.
- `SHIPPED`: đã bàn giao cho đơn vị vận chuyển.

Bản thiết kế dễ gặp vấn đề:

```java
order.setStatus(OrderStatus.SHIPPED);
```

Nếu bất kỳ caller nào cũng gán được `SHIPPED`, hệ thống có thể ghi đơn đã giao dù chưa được thanh toán.

Có thể cho aggregate sở hữu chuyển trạng thái có tên:

```java
enum OrderStatus {
    CREATED,
    PAID,
    SHIPPED
}

final class Order {
    private OrderStatus status = OrderStatus.CREATED;

    OrderStatus status() {
        return status;
    }

    void markPaid() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException("Order is not payable");
        }
        status = OrderStatus.PAID;
    }

    void markShipped() {
        if (status != OrderStatus.PAID) {
            throw new IllegalStateException("Order is not ready to ship");
        }
        status = OrderStatus.SHIPPED;
    }
}
```

Các phương thức **không cho caller chọn trạng thái tùy ý**; chúng đặt tên hành động và kiểm tra điều kiện trước khi ghi.

Đây chỉ là state machine **minh họa**. Một hệ thống thật cần xem hủy đơn, hoàn tiền, thanh toán một phần, webhook lặp, thay đổi địa chỉ và nhiều trạng thái vận hành khác.

### 8.2. Trách nhiệm được phân giữa aggregate và service như thế nào?

- Payment gateway trả về kết quả từ bên ngoài; **nó không tự có quyền ghi trực tiếp field status của Order**.
- Application service có thể gọi gateway, xác minh kết quả và yêu cầu `order.markPaid()` theo quy trình hợp lệ.
- `Order` bảo vệ **chuyển trạng thái nội tại** của đơn hàng.
- Repository hoặc transaction boundary chịu trách nhiệm lưu thay đổi một cách nhất quán theo yêu cầu.
- Listener/email có thể nhận event hoặc snapshot để đọc, **không tự đặt status trên bản ghi của Order**.

Một phương thức của aggregate không tự giải quyết tất cả vấn đề: kiểm tra quyền, đối soát thanh toán, transaction giữa hệ thống, retry và bảo vệ đồng thời vẫn có nơi sở hữu riêng.

### 8.3. Ma trận chủ sở hữu và quyền ghi

| Trạng thái | Nơi ra quyết định | Ai được yêu cầu thay đổi? | Nơi chủ yếu nên đọc |
| --- | --- | --- | --- |
| Các dòng hàng trong cart | ShoppingCart/aggregate | Use case gửi lệnh `addLine`, `changeQuantity` | Checkout, UI qua snapshot |
| Trạng thái đơn hàng | Order và quy trình ứng dụng | Lệnh nghiệp vụ sau khi xác minh điều kiện | Invoice, notification, reporting |
| Tồn kho khả dụng | Inventory owner + transaction DB | Luồng giữ chỗ/hoàn kho có kiểm soát | Báo giá và màn hình qua projection |
| Phí đã chốt của đơn | Quy trình xác nhận đơn và nguồn lưu chính thức | Chỉ thao tác được định nghĩa trong hợp đồng | Hóa đơn, email, lịch sử đơn |
| Cache hiển thị | Thành phần cache/projection | Đồng bộ từ sự kiện hoặc nguồn dữ liệu chính | Các truy vấn đọc |

Ma trận không phải quy tắc universal. Hệ thống có thể dùng event sourcing, CQRS hoặc một mô hình khác, nhưng vẫn cần trả lời **ai có thẩm quyền quyết định sự thật của trạng thái**.

## 9. Trạng thái dẫn xuất, snapshot và nguồn sự thật

Một lỗi phổ biến là duy trì **hai nguồn có quyền được xem là đúng** cho cùng một dữ kiện.

Ví dụ:

```java
cart.lines.add(...);
cart.subtotalVnd = ...;
order.totalVnd = ...;
invoice.totalVnd = ...;
```

Nếu các giá trị này đều có thể thay đổi độc lập, khó biết cái nào đúng khi có bất đồng.

Cần tách ba loại dữ liệu:

1. **Dữ liệu gốc đang thay đổi:** các dòng hàng của giỏ, số lượng hiện tại.
2. **Giá trị dẫn xuất có thể tính lại:** tổng tiền hàng của giỏ đang chỉnh sửa.
3. **Kết quả đã chốt theo thời điểm nghiệp vụ:** số tiền đơn hàng được xác nhận và lưu làm căn cứ thanh toán/hóa đơn.

### Khi nào tính lại, khi nào lưu snapshot?

**Giỏ hàng đang chỉnh sửa:** tổng tiền có thể tính lại từ các dòng hàng, miễn là chính sách và dữ liệu cần tính vẫn đúng theo hợp đồng.

**Đơn hàng đã xác nhận:** thường cần giữ tổng tiền và các thông tin tính giá tại thời điểm xác nhận. Tính lại theo khuyến mãi, giá hay phí giao hàng mới có thể làm hóa đơn lịch sử thay đổi ngoài ý muốn.

Một luồng khái niệm:

```mermaid
flowchart TD
    A["ShoppingCart: trạng thái đang chỉnh sửa"] --> B["CartSnapshot: đọc nhất quán trong phạm vi mô hình"]
    B --> C["Pricing: áp dụng chính sách đang có hiệu lực"]
    C --> D["Order: chốt số tiền và phiên bản/quy tắc nếu cần"]
    D --> E["Kho dữ liệu giao dịch"]
    E --> F["Invoice / Email / Reporting: đọc kết quả đã chốt"]
```

**Không nên hiểu snapshot object là transaction database.** Snapshot bất biến bảo vệ caller khỏi việc sửa trực tiếp dữ liệu đã nhận; còn việc chốt đơn cần cơ chế xử lý cạnh tranh, tồn kho, thanh toán và khả năng phục hồi thích hợp.

## 10. Phạm vi mutation và vấn đề đồng thời

Đưa state vào một lớp có `private` field chưa làm nó an toàn khi nhiều luồng hoặc tiến trình thao tác đồng thời.

### 10.1. Trong một tiến trình: race condition

Giả sử một singleton lưu `remainingSeats`:

```java
final class SeatCounter {
    private int remainingSeats = 1;

    boolean reserveOne() {
        if (remainingSeats > 0) {
            remainingSeats--;
            return true;
        }
        return false;
    }
}
```

Hai luồng có thể cùng quan sát còn một ghế rồi cùng giảm. Đây là một **read–check–write** không nguyên tử.

Với **một tiến trình đơn giản**, có thể cân nhắc đồng bộ:

```java
final class SeatCounter {
    private int remainingSeats = 1;

    synchronized boolean reserveOne() {
        if (remainingSeats > 0) {
            remainingSeats--;
            return true;
        }
        return false;
    }
}
```

`synchronized` bảo vệ đoạn quan trọng **trên cùng instance** nếu mọi thao tác liên quan đều tuân thủ lock đó. Nó **không bảo vệ** ghế khi hai instance ở các server khác nhau cùng ghi database.

### 10.2. Ở database: chủ sở hữu ghi và transaction

Đối với một kho tồn chung nhiều tiến trình, một cập nhật dạng điều kiện (minh họa SQL) có thể phù hợp:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
  AND version = :expectedVersion;
```

Phía ứng dụng cần kiểm tra số dòng bị ảnh hưởng:

- **1 dòng:** phép cập nhật đáp ứng điều kiện tại thời điểm database thực hiện lệnh.
- **0 dòng:** không đủ tồn, phiên bản đã đổi hoặc bản ghi không có; cần phân biệt và xử lý theo hợp đồng.

Cơ chế này minh họa **conditional update / optimistic concurrency**. Tính đúng đắn còn phụ thuộc ràng buộc dữ liệu, isolation level, transaction, loại DB và cách các đường ghi khác tương tác. Một lệnh SQL không tự bảo đảm toàn bộ quy trình giữ chỗ, thu tiền và gửi thông báo được nguyên tử.

### 10.3. Qua dịch vụ: một nguồn ghi có thẩm quyền

Nếu Inventory service sở hữu tồn kho, các dịch vụ khác nên **gửi yêu cầu giữ chỗ/giải phóng** hoặc tiêu thụ event/snapshot, chứ không trực tiếp sửa một bản copy tồn kho để rồi coi đó là dữ liệu chính thức.

Điều này giúp tập trung quy tắc nhưng tạo vấn đề riêng cần thiết kế:

- Độ trễ và eventual consistency của bản đọc.
- Idempotency khi request hoặc event được gửi lại.
- Bảo toàn thứ tự hoặc version của update.
- Phục hồi lỗi giữa các dịch vụ.
- Kiểm soát quyền ghi và cách phát hiện xung đột.

**Không áp dụng mô hình phân tán khi ứng dụng chỉ cần một trạng thái cục bộ đơn giản.** Phạm vi owner phải khớp với phạm vi trạng thái thực sự được chia sẻ.

## 11. Phân biệt state chủ động thay đổi với value object bất biến

Một **entity hoặc aggregate** thường có danh tính và vòng đời thay đổi hợp lệ; không nhất thiết nên ép toàn bộ thành immutable object.

Ngược lại, nhiều **value object** như `Money`, `DateRange`, `OrderId` hoặc `ShippingRegion` có thể phù hợp với bất biến:

- Giá trị có ngữ nghĩa rõ.
- Bất biến được kiểm tra lúc tạo.
- Khi “đổi” giá trị, tạo một đối tượng mới.
- So sánh theo giá trị thay vì danh tính.

Ví dụ:

```java
record MoneyVnd(long amount) {
    MoneyVnd {
        if (amount < 0) {
            throw new IllegalArgumentException("Amount must be non-negative");
        }
    }
}
```

Đây là minh họa một **kiểu giá trị tiền không âm cho ngữ cảnh cụ thể**. Không nên áp quy tắc không âm cho mọi giá trị tiền nếu hệ thống cần số âm khi hoàn trả hoặc điều chỉnh kế toán.

Một entity có thể giữ `MoneyVnd` là bất biến trong khi bản thân entity cho phép thay đổi bằng phương thức có hợp đồng.

### Immutable wrapper không thay thế cho ownership

Nếu caller có thể thay mọi giá trị `MoneyVnd` trong `Order` bằng một setter không điều kiện, object value bất biến cũng không bảo vệ quy tắc “không đổi số tiền sau khi đơn đã chốt”.

Do đó, **tính bất biến của thành phần** và **quyền thay đổi của thực thể sở hữu** là hai tầng bảo vệ khác nhau.

## 12. Chọn refactoring theo nguyên nhân

| Dấu hiệu đã được kiểm chứng | Hướng xử lý phù hợp | Cần tránh |
| --- | --- | --- |
| Field mutable có thể sửa từ mọi caller | **Encapsulate Variable**; private field, API ghi có tên, không lộ tham chiếu | Getter trả lại chính collection mutable hoặc setter không kiểm tra |
| Một biến tạm được dùng cho nhiều ý nghĩa | **Split Variable**, Introduce Explaining Variable | Tạo quá nhiều biến/helper khiến mạch thuật toán khó đọc |
| Derived state thường lệch dữ liệu gốc | **Replace Derived Variable with Query** hoặc cache có owner/invalidation | Xóa snapshot giao dịch đã chốt vốn cần giữ nguyên |
| Nhiều alias sửa cùng dữ liệu | **Change Reference to Value**, defensive copy, immutable element | Tưởng `Collections.unmodifiableList` làm bất biến cả các phần tử |
| Thao tác ghi đặt sai lớp trách nhiệm | **Move Method**, Extract Class/Policy, domain method có tên | Chuyển hành vi vào entity khi phải phụ thuộc hạ tầng ngoài |
| Setter cho phép trạng thái không hợp lệ | **Remove Setting Method**, thay bằng transition có điều kiện | Xóa khả năng thay đổi hợp lệ mà quy trình thực sự cần |
| Mutable state dùng chung giữa nhiều request | Thu hẹp thành local/request scope, hoặc đồng bộ theo yêu cầu | Đặt `synchronized` trong một instance rồi coi cả cluster an toàn |
| Nhiều dịch vụ cùng ghi dữ liệu chính | Xác định authoritative owner, command và transaction boundary | Tạo nhiều bản copy cùng có thẩm quyền |
| Trạng thái cục bộ gọn, chỉ một owner, dễ test | **Giữ mutation hiện tại** | Refactor máy móc thành hàng chục wrapper bất biến |

### 12.1. Đừng chỉ thay `setX()` bằng một tên khác

Nếu `updateOrderStatus(anyStatus)` vẫn cho caller chọn tùy ý trạng thái, việc đổi tên không giảm rủi ro bao nhiêu. Một API như `markPaid()` hay `cancel()` cần **thực thi các điều kiện trước/sau** được xác nhận.

### 12.2. Không nhân bản chính sách khi dời logic

Nếu cả controller và service đều kiểm tra “đơn chỉ được giao sau thanh toán”, việc dời logic phải xác định **một nơi thực thi bất biến cốt lõi**. Nhiều lớp khác có thể thực hiện kiểm tra đầu vào hoặc quyền theo mục tiêu riêng, nhưng không nên có nhiều nguồn cùng quyết định một chính sách mà thường xuyên lệch nhau.

### 12.3. Không biến mọi thay đổi thành copy toàn bộ dữ liệu

Một object mutable trong phạm vi một hàm hoặc một transaction rõ owner có thể hợp lý và hiệu quả. Copy một cấu trúc lớn sau mỗi thao tác có thể tạo overhead đáng kể. Với luồng hiệu năng nhạy cảm, cần đo thực tế, không dựa trên trực giác “immutable luôn nhanh/chậm hơn”.

## 13. Kiểm chứng bằng mã nguồn, test, lịch sử và chỉ số

Trước khi refactor, nên nêu một giả thuyết cụ thể:

> “Giỏ hàng đang cho nhiều thành phần sửa trực tiếp `lines` và `subtotalVnd`. Điều này có thể khiến tổng tiền lệch với số lượng. Tôi sẽ liệt kê tất cả nơi ghi, kiểm tra bất biến qua test và đọc các bug liên quan trước khi đưa mutation về `ShoppingCart`.”

### 13.1. Lập bản đồ đọc/ghi

Hãy đọc mã và caller, không chỉ class sở hữu field:

| Trạng thái | Ai đọc? | Ai ghi? | Bất biến cần bảo vệ |
| --- | --- | --- | --- |
| `cart.lines` | Checkout, UI, pricing | Controller, promotion, cart service? | Không có dòng hàng không hợp lệ; SKU theo quy tắc |
| `cart.subtotalVnd` | Checkout, payment | Những nơi cập nhật dòng hàng? | Khớp các dòng hàng tại thời điểm tính |
| `order.status` | Reporting, notification | Payment worker, shipping worker? | Chuyển trạng thái hợp lệ |
| `inventory.available` | Checkout, vận hành | Inventory owner và các job? | Không âm và không bán vượt chính sách |
| `settledOrder.payableVnd` | Invoice, email, audit | Quy trình chốt đơn | Không bị tính lại từ chính sách mới |

Dấu hỏi trong bảng có nghĩa **cần kiểm chứng từ dự án thực**. Đây là mẫu điều tra, không khẳng định kiến trúc đang dùng các thành phần ấy.

Để phát hiện quyền ghi bị phân tán, tìm:

- Setter, mutation collection (`add`, `remove`, `clear`, `put`), gán field và callback chỉnh object truyền vào.
- Nơi trả collection/array mutable qua getter hoặc DTO.
- Static state, cache, singleton, shared instance.
- Luồng xử lý lỗi có sửa trạng thái một phần rồi ném ngoại lệ.
- Điểm tạo snapshot, lưu transaction hoặc phát sự kiện.
- Caller của các phương thức thay đổi và hoàn cảnh chúng có thể chạy đồng thời.

### 13.2. Test theo bất biến, không chỉ giá trị tại một bước

Với giỏ hàng, test nên chứng minh:

- Dòng hàng không hợp lệ bị từ chối.
- Phép đổi số lượng bảo toàn đơn giá và SKU.
- Tổng tiền tính được từ dữ liệu hiện tại.
- Snapshot không bị thay đổi khi cart gốc đổi.
- Caller không thể sửa collection gián tiếp.

Với trạng thái đơn hàng, test thêm:

- Không thể `markShipped()` từ `CREATED`.
- Không thể `markPaid()` lặp nếu hợp đồng không cho phép.
- Nếu thanh toán thất bại, đơn không bị ghi là đã trả.
- Nếu có retry/webhook lặp, trạng thái và tác dụng phụ được xử lý theo hợp đồng.

Với dữ liệu đa tiến trình, unit test không thay thế cho **integration/concurrency test** và kiểm chứng transaction.

### 13.3. Đọc lịch sử thay đổi

Các commit/PR hoặc báo cáo lỗi có thể cho thấy:

- Một trường bị cập nhật mà quên cập nhật trường dẫn xuất.
- Người phát triển nhiều lần thêm setter “cho nhanh”.
- Một lỗi xuất hiện khi đưa object mutable vào cache/singleton.
- Đã từng có lost update hoặc double charge do hai đường ghi khác nhau.
- Một nhóm quy tắc liên quan thường được sửa ở nhiều nơi thay vì nơi sở hữu chung.

**Lịch sử không tự chứng minh nguyên nhân.** Một thay đổi nhiều file có thể hợp lý khi cập nhật API, schema, UI và test; cần xem **logic quyết định** có bị phân tán hay không.

### 13.4. Dùng chỉ số với giới hạn rõ

| Chỉ số/tín hiệu | Gợi ý điều gì? | Giới hạn |
| --- | --- | --- |
| Số nơi ghi vào một field/collection | Có thể có nhiều chủ thể thay đổi khó kiểm soát | Một owner có thể có nhiều phương thức ghi hợp lệ |
| Số alias được truyền qua ranh giới | Phạm vi ảnh hưởng của mutation có thể rộng | Truyền tham chiếu không tự gây bug nếu quyền ghi được kiểm soát |
| Số setter hoặc public mutable fields | Cơ hội xem xét encapsulation | DTO/framework có thể cần cách binding đặc thù |
| Số test phải dựng mutable context | Có thể cho thấy state khó cô lập | Test use case đầy đủ đôi khi cần context rộng |
| Lỗi hồi quy liên quan state | Bằng chứng thực tế cho vấn đề bảo trì | Cần kiểm tra nguyên nhân, không suy từ một bug |
| Số luồng/process ghi cùng dữ liệu | Nguy cơ cạnh tranh và xung đột | Còn phụ thuộc transaction/isolation và mô hình owner |
| Tần suất thay đổi/co-change | State và rule có thể đang bị phân tán | Commit bao gồm UI/test thường thay đổi hợp lệ |

**Không có ngưỡng phổ quát** như “field có hai writer là smell” hoặc “mọi List đều phải immutable”. Chỉ số giúp ưu tiên đọc; kết luận cần bối cảnh nghiệp vụ và bằng chứng hành vi.

## 14. Liên hệ với các code smell khác

Mutable Data thường tương tác với những smell về trách nhiệm trong module thiết kế phần mềm.

| Smell | Liên hệ với quyền thay đổi trạng thái |
| --- | --- |
| **Long Method** | Hàm dài vừa tính toán, sửa state, ghi DB và gửi event khiến khó kiểm soát thứ tự và trạng thái trung gian |
| **Large Class** | Một đối tượng giữ state của nhiều quy trình không liên quan có thể có quá nhiều lý do thay đổi |
| **Duplicate Code** | Nhiều caller tự kiểm tra cùng bất biến trước khi sửa state, dễ lệch khi quy tắc đổi |
| **Feature Envy** | Service thường xuyên đọc/ghi nhiều field của object khác thay cho hành vi thuộc owner |
| **Shotgun Surgery** | Đổi một quy tắc trạng thái buộc sửa nhiều setter/caller vì quyền ghi phân tán |
| **Primitive Obsession** | Tham số status/string/flag không biểu diễn trạng thái hợp lệ hoặc đơn vị rõ |
| **Data Clumps** | Nhiều giá trị phải đổi cùng nhau nhưng vẫn được sửa độc lập, thiếu khái niệm có bất biến |
| **Lazy Class / Middle Man** | Gộp wrapper thừa có thể hợp lý, nhưng đừng xóa owner/boundary chỉ vì lớp nhỏ |

Không nên gọi mọi sửa nhiều file là Shotgun Surgery, hay mọi DTO có setter là Large Class. Hãy xác định **một trách nhiệm nghiệp vụ nào đang chịu nhiều nơi ghi** và hậu quả thực tế.

## 15. Quy trình thu hẹp phạm vi và chọn owner

Một quy trình thực dụng có thể đi qua tám bước:

1. **Xác định trạng thái cụ thể.** Ghi loại dữ liệu, nơi lưu, thời điểm thay đổi và bất biến cần giữ.
2. **Liệt kê tất cả writer và reader.** Tìm cả mutation trực tiếp, alias, callback, config/runtime framework và các luồng bất đồng bộ.
3. **Xác định chủ sở hữu đúng theo nghiệp vụ.** Ai quyết định một lệnh thay đổi được phép? Ai chịu trách nhiệm phục hồi khi lỗi?
4. **Chọn phạm vi nhỏ nhất hợp lý.** Local variable, instance theo request, aggregate hoặc authoritative service/DB.
5. **Chọn API ghi có tên.** `changeQuantity`, `markPaid`, `reserveStock`; xác minh input và bất biến.
6. **Chọn cách đọc phù hợp.** Read-only API, snapshot, immutable value object, query hoặc projection; không lộ collection mutable vô tình.
7. **Bảo vệ và chuyển đổi từng bước.** Viết test trước, thay caller để gọi owner, kiểm chứng tác dụng phụ, concurrency và dữ liệu lịch sử nếu liên quan.
8. **Đánh giá kết quả và dừng.** Có giảm nơi ghi ngoài kiểm soát? Bất biến có được tập trung? Có tạo overengineering hoặc chi phí copy không cần thiết?

### Sơ đồ ra quyết định

```mermaid
flowchart TD
    A["Phát hiện trạng thái mutable"] --> B{"Ai đang có thể ghi?"}
    B -->|"Chỉ local owner"| C{"Có bất biến bị vi phạm hoặc khó hiểu?"}
    C -->|"Không"| D["Giữ mutation cục bộ nếu hợp lý"]
    C -->|"Có"| E["Cải thiện tên, Split Variable hoặc API"]
    B -->|"Nhiều alias/caller"| F["Vẽ writer-reader và bất biến"]
    F --> G{"Một owner có thể bảo vệ trạng thái?"}
    G -->|"Có"| H["Đóng gói ghi, trả snapshot/value"]
    G -->|"Nhiều process/service"| I["Xác định authoritative owner + transaction"]
    H --> J["Test hành vi và ranh giới"]
    I --> J
    E --> J
    J --> K{"Giữ bất biến và hành vi cần thiết?"}
    K -->|"Không"| L["Điều tra khác biệt, điều chỉnh"]
    K -->|"Có"| M["Đánh giá coupling, chi phí và điểm dừng"]
```

Sơ đồ chỉ giúp đặt câu hỏi. Đối với state nhiều người dùng, “một owner” có thể là **dịch vụ và transaction**, không phải một instance Java tồn tại trong một request.

## 16. Những sai lầm phổ biến

1. **“Mutation luôn là code smell.”** Biến đếm cục bộ và trạng thái entity có vòng đời rõ đều có thể cần thay đổi.
2. **“Đặt field `private` là đủ an toàn.”** Getter trả reference mutable hoặc setter rộng vẫn có thể phá bất biến.
3. **“`List.copyOf` làm cả cây object bất biến.”** Danh sách được sao chép nông; phần tử mutable vẫn có thể đổi.
4. **“Tất cả state đều nên là singleton để dùng chung.”** Phạm vi rộng làm tăng nguy cơ can thiệp giữa request và luồng.
5. **“Có domain method là tự động thread-safe.”** Một method bảo vệ bất biến cục bộ không thay thế transaction nhiều tiến trình.
6. **“Chỉ cần `synchronized` là DB không còn lost update.”** Lock trên một instance không đồng bộ được các server độc lập.
7. **“Một getter tính lại tổng tiền có thể thay mọi snapshot.”** Giao dịch đã chốt thường cần giữ số tiền theo thời điểm xác nhận.
8. **“Đổi tên setter là đã xác định owner.”** API phải bảo vệ điều kiện hợp lệ; nơi ra quyết định phải rõ.
9. **“Chuyển hết state vào một lớp lớn thì không còn phân tán.”** Có thể tạo Large Class với nhiều lý do thay đổi.
10. **“Mọi dữ liệu đọc đều cần copy sâu.”** Cần xem ngữ nghĩa, khả năng thay đổi của phần tử và chi phí thực.
11. **“Test xanh nghĩa là đã an toàn khi chạy song song.”** Race condition và xung đột transaction cần test/thiết kế riêng.
12. **“Đổi cấu trúc và đổi chính sách cùng một lượt cũng được.”** Nên tách refactoring giữ hành vi khỏi thay đổi nghiệp vụ để phân tích hồi quy rõ.
13. **“Một service khác đọc bản sao nghĩa là được quyền ghi bản sao như dữ liệu chính.”** Read model/projection có thể bất đồng bộ và cần owner rõ.

## 17. Bài tập vận dụng

### Tình huống A — Biến tạm trở thành field

Một lớp dùng chung cho nhiều request có field `currentTotal`, được reset về 0 mỗi lần bắt đầu tính tổng, rồi tăng dần trong vòng lặp.

Hãy trả lời:

1. Field này có cần sống lâu hơn một lời gọi không?
2. Nếu hai request cùng gọi method, có hiện tượng gì?
3. Khi chuyển thành biến cục bộ, cần kiểm chứng hành vi nào?
4. Nếu tổng tiền phải kiểm tra tràn số, bạn xử lý phần thay đổi hợp đồng ấy thế nào?

**Gợi ý:** thu hẹp scope về local có thể loại phụ thuộc trạng thái giữa các lời gọi, nhưng cần chú ý các quy tắc số học khi refactor.

### Tình huống B — Giỏ hàng bị lộ danh sách

Một class có `private final List<CartLine> lines`, nhưng getter trả về chính `lines`. Nhiều caller thêm/xóa phần tử trực tiếp, còn một field `subtotalVnd` được cập nhật bởi service khác.

Hãy trả lời:

1. Tại sao `private` chưa đủ bảo vệ?
2. Có bao nhiêu nguồn dữ liệu phải luôn đồng bộ?
3. Owner nào phù hợp cho thao tác `changeQuantity()`?
4. Nếu dùng `List.copyOf` nhưng `CartLine` vẫn mutable, lỗ hổng nào còn lại?
5. Test nào chứng minh một alias không thể làm thay đổi snapshot?

### Tình huống C — Trạng thái thanh toán

Một `PaymentRecord` có `setStatus(String)` công khai. Worker xử lý webhook và controller đều có thể gán `"PAID"`, `"FAILED"` hoặc `"PENDING"`.

Hãy trả lời:

1. Những chuyển trạng thái nào cần được xác nhận theo nghiệp vụ?
2. Có nên tạo enum, state machine hoặc domain methods có tên?
3. Ai có quyền ghi khi webhook bị gửi lại?
4. DB version hoặc idempotency key bảo vệ điều gì mà một setter có điều kiện trong memory chưa bảo vệ được?

### Tình huống D — Tồn kho giữa hai server

Hai server cùng đọc còn một sản phẩm và đều cố tạo đơn mua. Mỗi server có một đối tượng `InventoryCounter` chứa field mutable và method `synchronized reserveOne()`.

Hãy trả lời:

1. Vì sao lock trên từng instance chưa đủ bảo vệ một nguồn tồn kho chung?
2. Cần đặt owner và transaction ở đâu?
3. Conditional update/optimistic locking có thể giúp tránh lỗi nào?
4. Nếu việc giữ chỗ thành công nhưng thu tiền thất bại, điều gì phải được xử lý riêng?

### Bài tập tổng hợp — Hồ sơ chẩn đoán owner

Chọn một trạng thái có thể thay đổi trong ứng dụng giả định. Lập bảng:

| Nội dung | Câu trả lời cần có |
| --- | --- |
| Trạng thái | Tên field/dữ liệu, ngữ nghĩa, phạm vi tồn tại |
| Bất biến | Điều gì phải luôn đúng, điều gì được phép thay đổi |
| Writer hiện tại | Các class, job, request, service được phép ghi |
| Reader | Consumer đọc trực tiếp, snapshot hoặc projection |
| Rủi ro | Alias, state dẫn xuất lệch, race condition, sửa sai thời điểm |
| Owner đề xuất | Đối tượng, aggregate, transaction hoặc authoritative service |
| API ghi | Hành động có tên và điều kiện kiểm tra |
| API đọc | Query/snapshot/value object/read model |
| Test | Biên nghiệp vụ, side effect, lịch sử và concurrency nếu cần |
| Bằng chứng phản bác | Vì sao mutation đang có có thể hoàn toàn hợp lý |
| Điều kiện dừng | Hành vi giữ nguyên, bất biến rõ, chi phí phù hợp |

Viết kết luận **GIỮ / THU HẸP PHẠM VI / CHUYỂN OWNER / CHƯA ĐỦ BẰNG CHỨNG**. Một lựa chọn **giữ state mutable cục bộ** là đúng nếu đã chứng minh nó không làm tăng rủi ro đáng kể.

## Ghi nhớ

**Xử lý Mutable Data không phải là loại bỏ tất cả phép gán mà là xác định ai có quyền thay đổi trạng thái, trong phạm vi nào và theo những bất biến nào.** Bắt đầu từ nơi đọc/ghi thực tế, thu hẹp vòng đời của dữ liệu tạm, đóng gói trạng thái trong owner thích hợp, hạn chế alias và phân biệt dữ liệu dẫn xuất với kết quả giao dịch đã chốt. Khi trạng thái được chia sẻ qua nhiều luồng hoặc dịch vụ, cần kiểm chứng thêm transaction, phiên bản và idempotency. Chọn refactoring theo **ngữ cảnh, test, lịch sử và chi phí thay đổi**, không sửa máy móc chỉ vì thấy dữ liệu mutable.
