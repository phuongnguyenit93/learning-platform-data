# Đối chiếu dữ liệu được đọc với lớp đang sở hữu hành vi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện dấu hiệu **Misplaced Behavior (hành vi đặt sai chỗ)**, đặc biệt khi một phương thức thường xuyên đọc dữ liệu của đối tượng khác để thực hiện một quyết định mà đối tượng đó có thể sở hữu.
- Lập **bản đồ dữ liệu được đọc** cho từng hành vi: dữ liệu nội bộ, dữ liệu từ đối tượng khác, dữ liệu từ policy, cấu hình và hệ thống bên ngoài.
- Phân biệt **Feature Envy** với việc đọc dữ liệu hợp lệ của một **application service, domain policy, DTO, presenter hoặc adapter**.
- Đề xuất nơi sở hữu hành vi dựa trên **bất biến, tính gắn kết, ranh giới phụ thuộc, lý do thay đổi và khả năng kiểm thử**, thay vì chỉ đếm số getter được gọi.
- Thực hành **Move Method, Extract Method, Extract Class, Introduce Policy/Value Object** theo ngữ cảnh; hiểu khi nào nên giữ nguyên.
- Kiểm chứng tính tương đương bằng **test, caller, lịch sử thay đổi và chỉ số**, tránh biến việc dời mã thành thay đổi nghiệp vụ không được kiểm soát.

## 1. Hành vi đặt sai chỗ là gì?

Trong thiết kế hướng đối tượng, một hành vi thường dễ bảo trì hơn khi được đặt gần **dữ liệu và quy tắc mà nó có trách nhiệm bảo vệ**. Nếu một lớp liên tục truy cập getter của lớp khác để tính toán hoặc ra quyết định thay cho lớp ấy, ta có thể đặt câu hỏi: **hành vi đang ở đúng chủ sở hữu chưa?**

Đây là một tín hiệu thường liên quan đến **Feature Envy**: một phương thức có vẻ “quan tâm” đến dữ liệu của đối tượng khác nhiều hơn dữ liệu của đối tượng chứa nó.

Ví dụ minh họa:

```java
long subtotalVnd(Order order) {
    long result = 0L;
    for (OrderLine line : order.lines()) {
        result = Math.addExact(
            result,
            Math.multiplyExact(line.unitPriceVnd(), (long) line.quantity())
        );
    }
    return result;
}
```

Nếu phương thức này nằm trong `CheckoutService`, nhưng toàn bộ phép tính chỉ đọc **các dòng hàng của `Order`**, có thể `Order.subtotalVnd()` mới là nơi dễ hiểu hơn.

Tuy nhiên, nhận định “đọc nhiều dữ liệu của đối tượng khác là sai” **không phải quy tắc tuyệt đối**. Một formatter cần đọc dữ liệu để hiển thị; một policy xét dữ liệu của nhiều đối tượng để đưa ra quyết định; một application service phối hợp các thành phần. Chuyển tất cả các hành vi ấy vào entity có thể làm entity phụ thuộc API, database, mạng hoặc các chính sách không thuộc vòng đời của nó.

> **Câu hỏi trung tâm:** Hành vi này đang sử dụng dữ liệu của ai để thực thi **bất biến hoặc quyết định nào**, và thành phần nào có quyền cũng như đủ ngữ cảnh để bảo vệ quyết định ấy?

**Code smell là giả thuyết cần kiểm chứng**, không phải lỗi được xác nhận chỉ vì xuất hiện một chuỗi getter.

## 2. Phân biệt “đọc dữ liệu của ai” với “ai sở hữu quyết định”

Hai câu hỏi này liên quan nhưng không đồng nhất:

- **Dữ liệu được đọc**: phương thức lấy giá trị từ đối tượng nào, bao nhiêu lần, qua những đường nào?
- **Chủ sở hữu hành vi**: nơi nào có trách nhiệm duy trì quy tắc, bất biến và lý do thay đổi của hành vi?

Ví dụ, `ShippingFeePolicy` có thể đọc `ShippingRegion`, `DeliveryOption` và tổng tiền đơn để tính phí. Điều đó không có nghĩa nên chuyển chính sách phí vào `ShippingRegion` hoặc `Order` chỉ vì chúng cung cấp dữ liệu.

Ngược lại, việc cộng các dòng hàng thành tổng tiền có thể là một **truy vấn nội tại của `Order`** vì nó chỉ phụ thuộc nội dung đơn, không cần dữ liệu từ một dịch vụ ngoài.

### Ma trận định hướng

| Loại hành vi | Dữ liệu được đọc | Chủ sở hữu có thể phù hợp | Cần xác minh |
| --- | --- | --- | --- |
| Tính tổng tiền các dòng hàng | `Order.lines` và giá/số lượng của `OrderLine` | `Order` kết hợp `OrderLine` | Tổng tiền có thực sự là phép tính nội tại, không phụ thuộc chính sách bên ngoài? |
| Kiểm tra chuyển trạng thái đơn | Trạng thái hiện tại và bất biến của `Order` | `Order` hoặc aggregate tương ứng | Có cần dữ liệu giao dịch/hệ thống ngoài trước khi cho chuyển trạng thái? |
| Tính ưu đãi hội viên | Thông tin khách, chính sách hiện hành, tiền đơn | `LoyaltyDiscountPolicy` hoặc domain service | Quy tắc thuộc khách hay thuộc chương trình khuyến mãi có vòng đời riêng? |
| Tính phí giao hàng | Loại giao, vùng, trọng lượng, chính sách | `ShippingFeePolicy` | Có phụ thuộc đối tác ngoài và thời điểm áp dụng không? |
| Tạo JSON/API response | Các trường của DTO/domain model | Presenter/mapper/adapter | Đây là định dạng tầng giao diện hay hành vi nghiệp vụ? |
| Gửi xác nhận sau thanh toán | Order, payment, email gateway | Application service/orchestrator | Thứ tự tác dụng phụ, retry, idempotency và transaction được giữ ở đâu? |
| Xác thực một value object | Các thành phần của value object | Constructor/factory/method của value object | Bất biến có cần đúng từ lúc tạo không? |

**Đếm getter** giúp tìm ứng viên, nhưng **chủ sở hữu được quyết định bởi trách nhiệm và hợp đồng**, không bởi phép đếm.

## 3. Dấu hiệu đáng điều tra trong mã

### 3.1. Phương thức liên tục “đào sâu” dữ liệu đối tượng khác

```java
String zone = order.customer()
    .address()
    .shippingZone()
    .code();
```

Chuỗi truy cập này có thể khiến một service biết quá nhiều về cấu trúc nội bộ của `Customer`, `Address` và `ShippingZone`.

Cần hỏi:

- Service chỉ cần **mã vùng** để gọi đối tác giao hàng, hay thực sự đang thực thi một quy tắc thuộc `Customer`?
- Cách đi qua các object có ổn định và công khai theo hợp đồng không?
- Có nên để `ShippingAddress` cung cấp một giá trị `ShippingZone` có nghĩa không?
- Có phải đây chỉ là mapper đọc dữ liệu để xuất API, nơi đọc sâu có thể chấp nhận được?

Đừng thêm một phương thức `order.customerAddressShippingZoneCode()` chỉ để che chuỗi truy cập. Nếu không xác định đúng trách nhiệm, ta có thể tạo **Middle Man** thay vì cải thiện thiết kế.

### 3.2. Service ra quyết định chỉ từ field của entity khác

```java
boolean canShip(Order order) {
    return order.paid()
        && !order.cancelled()
        && order.lines().stream().allMatch(line -> line.quantity() > 0);
}
```

Nếu đây thực sự là **bất biến nội tại** của một đơn hàng và mọi dữ liệu cần thiết đều thuộc đơn, cân nhắc đưa hành vi có tên vào `Order`.

Nhưng nếu `canShip` còn yêu cầu kiểm tra hàng còn tồn trong hệ thống kho, quyền thực hiện của nhân viên hoặc hợp đồng hãng vận chuyển, **không nên đưa các dependency hạ tầng ấy vào Order một cách máy móc**.

### 3.3. Caller phải tự bảo vệ bất biến của object khác

```java
// Caller đọc trạng thái của đơn rồi tự quyết định cách thay đổi.
if (order.status() == OrderStatus.CREATED) {
    order.setStatus(OrderStatus.PAID);
}
```

Nếu nhiều caller đều phải nhớ cùng điều kiện, có thể `Order.markPaid()` với transition guard mới là API phù hợp:

```java
order.markPaid();
```

Trong trường hợp này, vấn đề không chỉ là nơi **đọc** dữ liệu mà còn là nơi **có quyền sửa** để bảo toàn trạng thái hợp lệ.

### 3.4. Cùng một quy tắc bị viết lại ở nhiều consumer

Nếu controller, email và báo cáo đều tự cộng dòng hàng bằng cùng công thức, các nơi ấy có thể đang giữ **bản sao quyết định** về tổng đơn. Khi cách tính đổi hoặc có lỗi tràn số, dễ bỏ sót một bản sao.

Tuy nhiên, **giá trị đã chốt trong hóa đơn lịch sử** không luôn được phép tính lại từ dòng hàng và chính sách hiện tại. Cần phân biệt **phép tính nội tại của một đơn đang tạo** với **thông tin giao dịch đã chốt** trước khi gom.

### 3.5. Test của lớp A chủ yếu dựng trạng thái B

Một test cho `OrderCalculationService` có thể phải dựng nhiều `OrderLine`, `Order`, rồi gọi một method chỉ đọc các field ấy. Đây là dấu hiệu nên hỏi: **chính sách tính tổng thuộc service hay Order?**

Nhưng test một application service vẫn có thể cần dữ liệu domain để kiểm tra quá trình phối hợp; **test fixture lớn chưa đủ kết luận sai nơi sở hữu**.

## 4. Phương pháp lập “bản đồ dữ liệu được đọc”

Trước khi chọn `Move Method`, đừng chỉ đọc tên class. Hãy khảo sát **một hành vi cụ thể**, bước theo luồng dữ liệu từ đầu vào đến kết quả.

### Bước 1 — Xác định quyết định hoặc kết quả

Ví dụ: “Tính tổng tiền hàng trước giảm giá của một đơn.”

Tránh mô tả quá chung như “xử lý order”, vì một service điều phối có thể có nhiều bước hoàn toàn khác nhau.

### Bước 2 — Liệt kê dữ liệu và nguồn

| Dữ liệu được đọc | Nguồn | Vai trò trong phép tính |
| --- | --- | --- |
| Danh sách dòng hàng | `Order` | Tập phần tử cần cộng |
| Số lượng của từng dòng | `OrderLine` | Hệ số nhân |
| Đơn giá từng dòng | `OrderLine` | Giá trị được nhân |
| Tỷ lệ ưu đãi | Chính sách khuyến mãi | **Không cần** cho tổng tiền *trước giảm* |
| Phí giao hàng | Shipping policy | **Không cần** cho tổng tiền hàng |
| HTTP request và database | Tầng giao diện/hạ tầng | **Không cần** cho phép tính thuần |

Bảng này giúp ngăn **mở rộng trách nhiệm ngoài mục tiêu**: việc chuyển phép cộng vào `Order` không có nghĩa phải chuyển cả giảm giá và phí giao hàng vào đó.

### Bước 3 — Xác định ai giữ bất biến

Ví dụ bất biến `OrderLine.quantity > 0`, `unitPriceVnd >= 0` có thể được kiểm tra tại lúc tạo dòng hàng. Phép tính tổng chỉ cần dùng các giá trị đã hợp lệ và xử lý tràn số theo hợp đồng.

### Bước 4 — Xem lý do thay đổi

- Nếu cách tính tổng một dòng thay đổi, `OrderLine` có phải nơi hợp lý?
- Nếu cần tính tổng các dòng đơn, `Order` có là chủ thể đủ dữ liệu?
- Nếu chương trình khuyến mãi đổi, có nên sửa `Order` hay policy?
- Nếu API phản hồi đổi nhãn, có nên sửa `Order` hay presenter?

Đây là cách đối chiếu **dữ liệu được đọc** với **nơi sở hữu kiến thức nghiệp vụ**.

### Bước 5 — Tìm phản chứng

Một phép tính tổng có thể phụ thuộc **giá hiện hành** được lấy từ pricing service, tỷ giá giao dịch hoặc quy tắc phân bổ thuế. Nếu vậy, toàn bộ phép tính không còn là một truy vấn thuần chỉ từ `OrderLine`. Có thể phải tách:

- Giá trị đã lưu trên mỗi dòng tại thời điểm xác nhận.
- Chính sách lấy giá hoặc định giá.
- Hành vi tính tổng của một snapshot đã đủ thông tin.

**Không chuyển code chỉ vì số lượng getter của Order nhiều.**

## 5. Ví dụ trước refactoring: service đọc sâu dữ liệu của đơn

Giả sử ứng dụng báo giá đơn hàng có các quy tắc **minh họa**:

- Tổng tiền hàng = tổng `đơn giá × số lượng` của từng dòng.
- Khách hàng đang hoạt động, hạng GOLD được giảm 10% tổng tiền hàng; làm tròn xuống VND.
- Phí STANDARD là 30.000đ, miễn phí khi tổng **sau giảm** từ 500.000đ.
- Phí EXPRESS cố định 60.000đ, không miễn theo ngưỡng.
- Số tiền phải trả = tổng tiền hàng − tiền giảm + phí giao hàng.
- Đầu vào số tiền không âm và số lượng dương.

Các giá trị chỉ phục vụ bài học. Hệ thống thực cần xác nhận giá được chốt khi nào, chiết khấu tính trên khoản nào, thuế, phí và quy tắc làm tròn.

### 5.1. Mô hình dữ liệu

Ví dụ sử dụng Java 17:

```java
import java.util.List;
import java.util.Objects;

enum ShippingMode {
    STANDARD, EXPRESS
}

enum Tier {
    BASIC, GOLD
}

record Customer(boolean active, Tier tier) {
    Customer {
        Objects.requireNonNull(tier, "tier");
    }
}

record OrderLine(String sku, long unitPriceVnd, int quantity) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("Blank SKU");
        }
        if (unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}

final class Order {
    private final List<OrderLine> lines;
    private final ShippingMode shippingMode;

    Order(List<OrderLine> lines, ShippingMode shippingMode) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty order");
        }
        this.lines = List.copyOf(lines);
        this.shippingMode =
            Objects.requireNonNull(shippingMode, "shippingMode");
    }

    List<OrderLine> lines() {
        return lines;
    }

    ShippingMode shippingMode() {
        return shippingMode;
    }
}
```

Trong đoạn này, `Order` **sở hữu danh sách dòng hàng**, nhưng chưa có phương thức tính tổng. `List.copyOf` tạo snapshot collection không thể sửa qua API list; `OrderLine` là record chỉ chứa kiểu bất biến hoặc primitive nên từng dòng cũng không bị sửa sau khi tạo. Đây là lựa chọn minh họa nhằm tránh alias mutable khi thảo luận nơi sở hữu hành vi.

### 5.2. Hành vi đang nằm tại service

```java
final class CheckoutQuoteService {
    long subtotalVnd(Order order) {
        long subtotal = 0L;
        for (OrderLine line : order.lines()) {
            long lineTotal = Math.multiplyExact(
                line.unitPriceVnd(), (long) line.quantity()
            );
            subtotal = Math.addExact(subtotal, lineTotal);
        }
        return subtotal;
    }
}
```

Phương thức này:

- Không đọc state riêng của `CheckoutQuoteService`.
- Chỉ đọc `Order.lines()` và dữ liệu của `OrderLine`.
- Không cần `Customer`, chính sách ưu đãi, phí vận chuyển hay HTTP.
- Tính một giá trị mô tả chính **nội dung của Order**.

Đây là ứng viên rõ để cân nhắc đưa hành vi về **Order và OrderLine**. Nhưng kết luận phải được đối chiếu với call site: ở hệ thống thật, giá line có luôn là giá đã chốt hay phải lấy từ price catalog?

### 5.3. Bản đồ đọc trước refactor

```mermaid
flowchart LR
    A["CheckoutQuoteService.subtotalVnd"] -->|"lấy danh sách"| B["Order.lines"]
    A -->|"đọc đơn giá"| C["OrderLine.unitPriceVnd"]
    A -->|"đọc số lượng"| D["OrderLine.quantity"]
    A -->|"tính tổng"| E["subtotalVnd"]
```

Không có quy tắc nào về checkout trong phép cộng. Tên lớp chứa hành vi không khớp với dữ liệu và trách nhiệm thực tế của nó.

## 6. Sau refactoring: đưa phép tính về đúng chủ thể dữ liệu

Ta có thể chuyển phần tính tổng của **một dòng** về `OrderLine` và phép cộng **các dòng của đơn** về `Order`.

### 6.1. Hành vi của một dòng hàng

```java
record OrderLine(String sku, long unitPriceVnd, int quantity) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("Blank SKU");
        }
        if (unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }

    long totalVnd() {
        return Math.multiplyExact(unitPriceVnd, (long) quantity);
    }
}
```

`OrderLine.totalVnd()` chỉ dùng dữ liệu của chính dòng hàng. Nếu cách biểu diễn đơn giá hoặc kiểm tra số lượng thay đổi, nơi cần đọc rất rõ.

### 6.2. Hành vi của đơn hàng

```java
final class Order {
    private final List<OrderLine> lines;
    private final ShippingMode shippingMode;

    Order(List<OrderLine> lines, ShippingMode shippingMode) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty order");
        }
        this.lines = List.copyOf(lines);
        this.shippingMode =
            Objects.requireNonNull(shippingMode, "shippingMode");
    }

    long subtotalVnd() {
        long subtotal = 0L;
        for (OrderLine line : lines) {
            subtotal = Math.addExact(subtotal, line.totalVnd());
        }
        return subtotal;
    }

    ShippingMode shippingMode() {
        return shippingMode;
    }
}
```

**Đây là hai phiên bản thay thế cho kiểu `OrderLine` và `Order` ở mục 5, không phải khai báo đồng thời trong cùng một file.** Khi áp dụng vào codebase, sửa định nghĩa cũ theo từng bước và chạy test; không tạo hai class trùng tên trong cùng package.

Sau thay đổi:

- `OrderLine` sở hữu phép tính từ **đơn giá và số lượng của dòng**.
- `Order` sở hữu phép cộng **các dòng thuộc đơn**.
- `CheckoutQuoteService` có thể gọi `order.subtotalVnd()` thay vì đi sâu vào cấu trúc dòng hàng.
- Các phép kiểm tra tràn `Math.multiplyExact` và `Math.addExact` được giữ; không âm thầm đổi hành vi số học.
- Nếu một caller cần xem chi tiết dòng hàng để hiển thị, một read-only projection có thể vẫn hợp lý. **Không cần xóa mọi getter chỉ để “đóng gói tuyệt đối”.**

### 6.3. Luồng phụ thuộc mới

```mermaid
flowchart LR
    A["CheckoutQuoteService"] -->|"gọi subtotalVnd()"| B["Order"]
    B -->|"cộng totalVnd()"| C["OrderLine"]
    C -->|"dùng dữ liệu nội bộ"| D["unitPriceVnd + quantity"]
```

Điểm cải thiện không chỉ là **ít getter hơn**. Bây giờ người đọc muốn hiểu **tổng tiền hàng của đơn** có thể tìm đúng nơi mang khái niệm ấy.

## 7. Không chuyển mọi hành vi báo giá vào Order

Sau khi chuyển `subtotalVnd()`, vẫn có các quyết định liên quan **nhiều đối tượng hoặc chính sách**.

Một chương trình ưu đãi có thể thay đổi theo lịch khuyến mãi. Phí giao hàng có thể thay đổi theo đối tác, vùng hoặc thời điểm. Những quyết định ấy không tự trở thành **bất biến nội tại của Order** chỉ vì cần đọc tổng tiền.

### 7.1. Chính sách khuyến mãi có nơi sở hữu riêng

```java
import java.util.Objects;

final class LoyaltyDiscountPolicy {
    long discountVnd(Customer customer, long subtotalVnd) {
        Objects.requireNonNull(customer, "customer");
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return customer.active() && customer.tier() == Tier.GOLD
            ? subtotalVnd / 10L
            : 0L;
    }
}
```

Hàm này đọc dữ liệu của `Customer` và một tổng tiền. Nhưng nếu ưu đãi là **chương trình nghiệp vụ có vòng đời riêng**, `LoyaltyDiscountPolicy` có thể là chủ sở hữu phù hợp hơn `Customer` hoặc `Order`.

Đừng suy từ việc đọc `customer.active()` và `customer.tier()` rằng mọi kiểm tra khuyến mãi phải chuyển vào `Customer`. Nếu quy tắc hạng thay đổi độc lập với mô hình khách, việc chuyển có thể làm `Customer` phình to hoặc chịu nhiều lý do sửa không liên quan.

### 7.2. Chính sách phí vận chuyển có nơi sở hữu riêng

```java
import java.util.Objects;

final class ShippingFeePolicy {
    long feeVnd(ShippingMode mode, long discountedSubtotalVnd) {
        Objects.requireNonNull(mode, "mode");
        if (discountedSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (mode == ShippingMode.EXPRESS) {
            return 60_000L;
        }
        return discountedSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

Ở đây `ShippingFeePolicy` chịu trách nhiệm về **cách tính phí**, còn `Order` chỉ biết phương thức giao đã chọn. Nếu hệ thống hỗ trợ nhiều vùng giao, trọng lượng, hãng vận chuyển hoặc hiệu lực chính sách, policy có thể có thêm dữ liệu và hợp đồng riêng.

### 7.3. Application service chỉ phối hợp

```java
import java.util.Objects;

record PriceQuote(
    long subtotalVnd,
    long discountVnd,
    long shippingFeeVnd,
    long payableVnd
) {}

final class CheckoutQuoteService {
    private final LoyaltyDiscountPolicy discountPolicy;
    private final ShippingFeePolicy shippingFeePolicy;

    CheckoutQuoteService(
        LoyaltyDiscountPolicy discountPolicy,
        ShippingFeePolicy shippingFeePolicy
    ) {
        this.discountPolicy =
            Objects.requireNonNull(discountPolicy, "discountPolicy");
        this.shippingFeePolicy =
            Objects.requireNonNull(shippingFeePolicy, "shippingFeePolicy");
    }

    PriceQuote quote(Order order, Customer customer) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(customer, "customer");

        long subtotalVnd = order.subtotalVnd();
        long discountVnd =
            discountPolicy.discountVnd(customer, subtotalVnd);
        long discountedSubtotalVnd =
            Math.subtractExact(subtotalVnd, discountVnd);

        long shippingFeeVnd = shippingFeePolicy.feeVnd(
            order.shippingMode(),
            discountedSubtotalVnd
        );

        long payableVnd =
            Math.addExact(discountedSubtotalVnd, shippingFeeVnd);

        return new PriceQuote(
            subtotalVnd, discountVnd, shippingFeeVnd, payableVnd
        );
    }
}
```

Đây là thiết kế **sau refactor** cho ví dụ, với các kiểu từ mục 5–7 được đặt trong các file phù hợp của cùng package. `CheckoutQuoteService` vẫn đọc `order.shippingMode()`, nhưng làm vậy để **phối hợp chính sách và tạo báo giá**, không phải để trực tiếp tính toán những bất biến bên trong Order.

**Đây là ranh giới quan trọng:**

- `OrderLine` biết phép tính của một dòng.
- `Order` biết phép tính tổng các dòng.
- `LoyaltyDiscountPolicy` biết điều kiện ưu đãi.
- `ShippingFeePolicy` biết cách tính phí.
- `CheckoutQuoteService` biết **trình tự phối hợp** và dạng kết quả cần trả.

Không có nguyên tắc nào nói một service không được đọc getter của entity. Cần đọc **getter đó để làm gì**, không chỉ đếm chúng.

## 8. Kiểm chứng bằng test: kết quả và bất biến vẫn đúng

Khi chuyển vị trí hành vi, mục tiêu refactoring là **giữ hành vi đã được xác nhận**, không tự thay chính sách giảm giá hoặc phí.

### 8.1. Bảng quyết định cho ví dụ

| Tình huống | Tổng hàng | Giảm giá | Phí giao | Phải trả |
| --- | ---: | ---: | ---: | ---: |
| Khách BASIC, STANDARD: 2 × 120.000đ + 50.000đ | 290.000đ | 0đ | 30.000đ | 320.000đ |
| Khách GOLD đang hoạt động, cùng đơn STANDARD | 290.000đ | 29.000đ | 30.000đ | 291.000đ |
| Khách GOLD không hoạt động, cùng đơn STANDARD | 290.000đ | 0đ | 30.000đ | 320.000đ |
| Khách BASIC, EXPRESS: 900.000đ | 900.000đ | 0đ | 60.000đ | 960.000đ |
| Khách GOLD đang hoạt động, STANDARD: 555.555đ | 555.555đ | 55.555đ | 0đ | 500.000đ |

Trường hợp cuối minh họa ngưỡng miễn phí **sau giảm giá**, làm tròn xuống VND theo chia nguyên.

### 8.2. Test nơi sở hữu phép tính

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderSubtotalTest {
    @Test
    void sumsItsOwnLines() {
        Order order = new Order(
            List.of(
                new OrderLine("BOOK", 120_000L, 2),
                new OrderLine("PEN", 50_000L, 1)
            ),
            ShippingMode.STANDARD
        );

        assertEquals(290_000L, order.subtotalVnd());
    }

    @Test
    void rejectsInvalidOrderLine() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine("BOOK", -1L, 1)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine("BOOK", 1_000L, 0)
        );
    }

    @Test
    void rejectsOverflowRatherThanWrapping() {
        Order order = new Order(
            List.of(
                new OrderLine("BIG", Long.MAX_VALUE, 1),
                new OrderLine("EXTRA", 1L, 1)
            ),
            ShippingMode.STANDARD
        );

        assertThrows(ArithmeticException.class, order::subtotalVnd);
    }
}
```

Các test này bảo vệ phép tính **thuộc Order và OrderLine**. Chúng không thay thế test use case tính giá đầy đủ.

### 8.3. Test luồng phối hợp sau khi dời hành vi

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutQuoteServiceTest {
    private final CheckoutQuoteService service =
        new CheckoutQuoteService(
            new LoyaltyDiscountPolicy(),
            new ShippingFeePolicy()
        );

    private Order order(
            ShippingMode mode,
            OrderLine... lines
    ) {
        return new Order(List.of(lines), mode);
    }

    @Test
    void goldCustomerReceivesDiscountButStillPaysShipping() {
        Order order = order(
            ShippingMode.STANDARD,
            new OrderLine("BOOK", 120_000L, 2),
            new OrderLine("PEN", 50_000L, 1)
        );

        PriceQuote quote = service.quote(
            order, new Customer(true, Tier.GOLD)
        );

        assertEquals(290_000L, quote.subtotalVnd());
        assertEquals(29_000L, quote.discountVnd());
        assertEquals(30_000L, quote.shippingFeeVnd());
        assertEquals(291_000L, quote.payableVnd());
    }

    @Test
    void standardShippingBecomesFreeAtDiscountedBoundary() {
        Order order = order(
            ShippingMode.STANDARD,
            new OrderLine("BOOK", 555_555L, 1)
        );

        PriceQuote quote = service.quote(
            order, new Customer(true, Tier.GOLD)
        );

        assertEquals(55_555L, quote.discountVnd());
        assertEquals(0L, quote.shippingFeeVnd());
        assertEquals(500_000L, quote.payableVnd());
    }

    @Test
    void expressShippingUsesItsOwnPolicy() {
        Order order = order(
            ShippingMode.EXPRESS,
            new OrderLine("BOOK", 900_000L, 1)
        );

        PriceQuote quote = service.quote(
            order, new Customer(true, Tier.BASIC)
        );

        assertEquals(60_000L, quote.shippingFeeVnd());
        assertEquals(960_000L, quote.payableVnd());
    }

    @Test
    void inactiveGoldCustomerDoesNotReceiveDiscount() {
        Order order = order(
            ShippingMode.STANDARD,
            new OrderLine("BOOK", 290_000L, 1)
        );

        PriceQuote quote = service.quote(
            order, new Customer(false, Tier.GOLD)
        );

        assertEquals(0L, quote.discountVnd());
        assertEquals(320_000L, quote.payableVnd());
    }
}
```

**Điều test cho thấy:** các trường hợp ví dụ được tính đúng theo đặc tả và phân chia trách nhiệm mới. **Điều test chưa chứng minh:** mọi caller của phương thức cũ đã được chuyển, API ngoài còn tương thích, transaction thật vẫn đúng hoặc luồng cập nhật giá có hiệu lực theo thời điểm.

Không ghi “test đã chạy” nếu chỉ mới **soạn mã test**. Khi thực hành trên dự án thực, cần chạy bộ test hiện có và kiểm tra kết quả.

### 8.4. Test ở cấp nào sau khi Move Method?

Một cách chia test có ý nghĩa:

- **OrderLineTest:** quy tắc của một dòng và xử lý dữ liệu không hợp lệ.
- **OrderTest:** phép tính của cả đơn, danh sách, overflow.
- **LoyaltyDiscountPolicyTest:** điều kiện hội viên và cách tính giảm.
- **ShippingFeePolicyTest:** ngưỡng miễn phí, loại giao và đầu vào.
- **CheckoutQuoteServiceTest:** thứ tự phối hợp và kết quả tổng.
- **Integration/contract test nếu cần:** API, persistence, dữ liệu đã chốt, interaction với dịch vụ ngoài.

Không cần lặp nguyên mọi tổ hợp ở mọi lớp. Nhưng cũng không nên chỉ test `Order.subtotalVnd()` rồi bỏ qua việc tính giảm giá và phí trong use case.

## 9. Tell, Don't Ask — hữu ích nhưng không phải luật cấm getter

Nguyên tắc **“Tell, Don't Ask”** gợi ý thay vì lấy toàn bộ trạng thái của object rồi tự điều khiển nó từ bên ngoài, hãy yêu cầu object thực hiện **hành động phù hợp với trách nhiệm**.

Ví dụ chưa tốt nếu caller có quyền sửa tùy ý:

```java
if (order.status() == OrderStatus.CREATED) {
    order.setStatus(OrderStatus.PAID);
}
```

Một API có tên và bảo vệ transition rõ hơn:

```java
order.markPaid();
```

Với cách thứ hai, nếu `Order` là chủ sở hữu vòng đời đơn, nó có thể kiểm tra `status == CREATED` trước khi đổi sang `PAID`.

**Nhưng có ba giới hạn quan trọng:**

1. **Đọc để hiển thị** không nhất thiết là Feature Envy. Mapper chuyển `Order` thành JSON hoặc nhãn hóa đơn có thể cần getter.
2. **Đọc để ra quyết định liên đối tượng** có thể thuộc policy. Nếu quyết định cần `Customer`, `Order`, tỷ giá, hạn mức và nguồn dữ liệu ngoài, không nên đẩy hết vào một entity.
3. **Hành động liên quan ngoại hệ thống** không nên chuyển vào entity chỉ vì nó đọc nhiều field entity. Gửi HTTP, phát event, ghi database và xử lý transaction thường thuộc application service/adapter hoặc owner thích hợp.

Câu hỏi là **đúng ranh giới**, không phải “getter luôn xấu”.

## 10. Đọc dữ liệu sâu có thể là vấn đề giao diện chứ không phải vị trí method

Quan sát:

```java
String zone = order.customer()
    .address()
    .shippingZone()
    .code();
```

Có ít nhất ba cách hiểu:

**Trường hợp A — Sai nơi sở hữu.** Một method tính quy tắc địa chỉ đang nằm ở Order nhưng chỉ phụ thuộc `Address`. Có thể hành vi nên thuộc `Address` hoặc `ShippingZone`.

**Trường hợp B — Dữ liệu đi qua nhiều tầng.** Một application service cần zone để yêu cầu báo giá từ shipping gateway. Dời cả hành vi sang `Order` sẽ làm entity biết quá nhiều về hạ tầng. Có thể cần một value object `ShippingAddress` hoặc `ShippingZone` để truyền đúng dữ liệu tới policy/gateway.

**Trường hợp C — Mapper hợp lệ.** Một adapter chuyển dữ liệu sang hợp đồng bên ngoài cần truy cập cấu trúc để serialize; việc đọc sâu có thể chấp nhận được nếu trách nhiệm mapper rõ.

### Không chỉ làm ngắn chuỗi gọi

Một thay đổi kiểu:

```java
order.getShippingZoneCode();
```

có thể khiến caller dễ đọc hơn, nhưng nếu `Order` chỉ chuyển tiếp tới `Customer.address.shippingZone.code`, ta vừa thêm một **Middle Man**. Nếu đó là API công khai có chủ đích, facade có thể hợp lý; còn nếu không, cần xem lại kiểu dữ liệu nào nên là đầu vào của behavior.

**Mục tiêu là giảm coupling tới cấu trúc nội bộ không cần thiết**, không phải luôn giảm số dấu chấm trong một dòng Java.

## 11. Lớp nào sở hữu một chính sách liên đối tượng?

Giả sử có quy tắc:

> Khách GOLD đang hoạt động được giảm 10% tiền hàng của đơn, nhưng phải kiểm tra hiệu lực chương trình khuyến mãi và giới hạn ngân sách chiến dịch.

Quy tắc này có thể cần:

- `Customer.active` và `Customer.tier`.
- Tổng tiền đã được Order tính.
- `Promotion` hoặc campaign với thời gian hiệu lực.
- Ngân sách/usage được quản lý bởi một dịch vụ hoặc transaction.
- Chính sách làm tròn và thứ tự áp dụng ưu đãi.

Nếu nhìn phép đếm getter rồi chuyển `discountVnd()` vào `Customer`, entity khách hàng có thể phải biết `Order`, `PromotionRepository`, `Clock` hoặc `BudgetService`. Điều này tăng coupling và số lý do sửa của Customer.

Một **domain policy/service** có thể có trách nhiệm rõ hơn:

```java
final class PromotionEligibilityPolicy {
    boolean qualifies(
            Customer customer,
            long orderSubtotalVnd,
            CampaignTerms terms
    ) {
        // Xem xét các dữ liệu đã được caller cung cấp.
        // Không nên tự truy cập database hoặc hệ thống ngoài
        // nếu mục đích là một quy tắc thuần.
        throw new UnsupportedOperationException("Ví dụ cấu trúc");
    }
}
```

Đây là **ví dụ chữ ký** để minh họa nơi sở hữu; `CampaignTerms` được xem là một value object có hợp đồng riêng, chưa được định nghĩa chi tiết trong bài.

**Đặt policy đúng tầng không có nghĩa mọi policy đều cần interface, factory hay registry.** Một class cụ thể có tên, ít dependency và test riêng có thể đủ. Chỉ thêm Strategy khi có biến thể hoặc boundary thật.

## 12. Các dấu hiệu cho thấy không nên Move Method

| Tình huống | Vì sao việc đọc dữ liệu ngoài có thể đúng? | Điều nên kiểm tra |
| --- | --- | --- |
| **Presenter/mapper** đọc nhiều getter | Nhiệm vụ là chuyển dữ liệu sang API, UI, báo cáo | Có tự áp chính sách nghiệp vụ ngoài trách nhiệm trình bày không? |
| **Application service** gọi nhiều entity/policy | Chịu trách nhiệm điều phối use case | Có đang tự tính lại bất biến nội bộ thay vì gọi owner không? |
| **Domain policy** cần nhiều dữ liệu | Quy tắc liên đối tượng không thuộc một entity riêng | Có ranh giới nghiệp vụ và nơi sở hữu chính sách rõ không? |
| **Read-only analytics** tổng hợp nhiều nguồn | Có mục tiêu đọc và phân tích xuyên entity | Có làm thay đổi trạng thái hoặc gán lại kết quả lịch sử không? |
| **Adapter/gateway** ánh xạ DTO | Cần đọc dữ liệu để gọi giao thức bên ngoài | Có phụ thuộc ngược từ domain sang SDK hoặc schema ngoài không? |
| **Query service/CQRS read model** | Mô hình đọc tối ưu cho truy vấn hoặc projection | Có nhầm read model với nguồn được quyền sửa state không? |
| **Migration/serialization** | Phải đọc dữ liệu cũ theo hợp đồng định dạng | Có thay đổi schema và tương thích khi dời method không? |
| **Thuật toán so sánh hai object** | Không thể tự nhiên đặt toàn bộ quyết định vào một bên | Có một policy/comparator thuần rõ nghĩa không? |

**Một class có nhiều getter không tự là Data Class cần refactor.** DTO và read model có thể chủ yếu chứa dữ liệu vì đó chính là hợp đồng của chúng. Đừng chuyển logic nghiệp vụ vào DTO của tầng vận chuyển dữ liệu nếu sẽ tạo phụ thuộc sai.

## 13. Điều gì có thể mất khi dời hành vi?

Ngay cả một Move Method trông đơn giản cũng có rủi ro.

### 13.1. Hành vi số học và ngoại lệ

Nếu trước refactor code dùng `Math.multiplyExact`, sau refactor phải giữ cơ chế kiểm tra tràn số trừ khi có thay đổi yêu cầu rõ. Thay bằng `unitPrice * quantity` có thể âm thầm overflow.

Tương tự, nếu trước có xử lý `null` hoặc lỗi dữ liệu, cần giữ **thứ tự xác thực và loại lỗi theo hợp đồng**. Đưa validation vào constructor có thể biến lỗi lúc tính thành lỗi lúc tạo object — đôi khi đúng hơn, nhưng **không phải hành vi tương đương**.

### 13.2. Thời điểm lấy dữ liệu

Nếu phép tính ban đầu lấy **giá hiện hành từ price service**, nhưng sau Move Method dùng giá lưu sẵn trên `OrderLine`, kết quả có thể thay đổi. Phải xác định nghiệp vụ cần **giá chốt tại thời điểm đặt hàng** hay giá mới tại thời điểm báo giá.

Một snapshot bất biến giúp phép tính nhất quán **trong phạm vi snapshot**, nhưng không thay thế transaction hoặc cách xử lý cập nhật đồng thời.

### 13.3. Thứ tự tác dụng phụ

Một phương thức đang thực hiện:

1. Kiểm tra quyền.
2. Đọc trạng thái Order.
3. Trừ tồn kho.
4. Ghi thanh toán.
5. Gửi email.

Không thể tự động Move cả chuỗi vào `Order` chỉ vì đọc nhiều field của Order. Việc chuyển có thể thay đổi **ranh giới transaction**, lỗi, retry hoặc idempotency.

Hành vi thuần về dữ liệu nội tại có thể dời vào entity; trình tự phối hợp dịch vụ ngoài cần được giữ đúng owner.

### 13.4. Phụ thuộc ngược tầng

Một entity domain gọi thẳng `HttpShippingGateway` hoặc `JpaRepository` có thể làm domain phụ thuộc vào hạ tầng. Nếu method cần những dependency ấy, hãy cân nhắc tách thành:

- Một truy vấn thuần của entity, ví dụ `order.subtotalVnd()`.
- Một policy dùng dữ liệu đầu vào đã xác nhận.
- Một application service điều phối I/O.

### 13.5. API và serialization

Nếu phương thức cũ là public API được caller bên ngoài dùng, dời nó có thể là **breaking change**. Có thể cần giữ một adapter/deprecated method trong giai đoạn chuyển đổi, rồi xóa theo chính sách phiên bản.

Một lớp hoặc method dùng bởi reflection, DI, serializer, plugin hay framework có thể không xuất hiện trong static usage. Trước khi gỡ phương thức cũ, phải kiểm chứng các đường kích hoạt thực tế.

## 14. Đọc dữ liệu và thay đổi dữ liệu là hai mức trách nhiệm khác nhau

Một service có thể **đọc** từ Order để tính phí nhưng không được **ghi** trạng thái Order tùy ý.

Ví dụ không nên để caller làm:

```java
order.setStatus(OrderStatus.SHIPPED);
```

nếu điều kiện giao hàng thuộc vòng đời của Order. Một phương thức như `order.markShipped()` có thể bảo vệ transition:

```java
enum OrderStatus {
    CREATED, PAID, SHIPPED
}

final class OrderLifecycle {
    private OrderStatus status = OrderStatus.CREATED;

    void markPaid() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException("Cannot mark paid");
        }
        status = OrderStatus.PAID;
    }

    void markShipped() {
        if (status != OrderStatus.PAID) {
            throw new IllegalStateException("Cannot ship before payment");
        }
        status = OrderStatus.SHIPPED;
    }

    OrderStatus status() {
        return status;
    }
}
```

Mã này là **state machine tối giản**, không phản ánh mọi trường hợp hoàn tiền, hủy đơn hoặc giao một phần. Việc sửa quyền ghi cần tách khỏi việc dời phép tính tổng nếu muốn kiểm chứng từng thay đổi rõ ràng.

### Ownership không chỉ nằm ở một class

Trong hệ thống nhiều tiến trình, quyền thay đổi trạng thái có thể thuộc:

- **Aggregate** bảo vệ bất biến nội tại.
- **Application service** điều phối quyền, transaction và lời gọi hạ tầng.
- **Database** bảo đảm ràng buộc và chống lost update.
- **Authoritative service** quyết định dữ liệu giữa nhiều dịch vụ.
- **Event/projection** chỉ phản ánh trạng thái đã xác nhận, không có quyền thay đổi nguồn chính.

**Move Method không thay thế transaction, lock, optimistic versioning hoặc idempotency.**

## 15. Từ bản đồ đọc đến đề xuất Move Method

Một cách lập luận có thể được reviewer kiểm tra:

### Nghi vấn

> “`CheckoutQuoteService.subtotalVnd()` không dùng trạng thái của service; nó chỉ đọc dòng hàng của `Order` và tính tổng. Tôi nghi vấn phép tính này thuộc `Order`/`OrderLine` hơn là checkout service.”

### Bằng chứng từ mã

- Phép tính có thể thực hiện từ dữ liệu đã nằm trong `Order`.
- Không cần HTTP, database, payment gateway hay cấu hình chương trình ưu đãi.
- Dữ liệu thành phần có bất biến rõ.
- Nhiều caller khác có thể cần tổng hàng mà không cần khởi tạo checkout service.
- Có test bảo vệ kết quả và overflow.

### Phản chứng cần tìm

- Tổng tiền có cần truy vấn giá hoặc tỷ giá hiện hành?
- Có phiên bản giá hoặc chính sách tính tổng theo thời điểm?
- Caller bên ngoài có dùng API cũ?
- Có cache/performance requirement khiến tính tổng nhiều lần không phù hợp?
- Có nguy cơ sửa `Order` làm tăng coupling với tầng khác không?

### Đề xuất

Chuyển phép nhân về `OrderLine.totalVnd()`, phép cộng về `Order.subtotalVnd()`, giữ điều phối giảm giá/phí tại service và policy.

### Điều kiện dừng

- Phép tính có một owner rõ.
- Các caller dùng API mới dễ hiểu hơn.
- Test hồi quy và hợp đồng liên quan đạt.
- Không xuất hiện policy hoặc I/O sai chỗ trong entity.
- Không thêm nhiều helper chỉ chuyển tiếp mà không mang ý nghĩa.

## 16. Bằng chứng từ mã, test, lịch sử và chỉ số

Đối chiếu dữ liệu chỉ thực sự thuyết phục khi kết hợp nhiều loại bằng chứng.

### 16.1. Bằng chứng từ mã nguồn và caller

Khảo sát **tất cả nơi gọi phương thức nghi vấn**, không chỉ lớp chứa nó:

1. Method đọc **field của chính nó** hay chủ yếu lấy getter của object khác?
2. Những getter đó thuộc **một đối tượng/aggregate** hay nhiều bounded context?
3. Hành vi là **truy vấn thuần**, **quyết định nghiệp vụ** hay **điều phối I/O**?
4. Có dữ liệu của caller hoặc policy khác ảnh hưởng kết quả không?
5. Có bất biến của object bị caller tự kiểm tra trước khi sửa không?
6. Có duplicated rule ở các consumer khác không?
7. Dời hành vi có tạo phụ thuộc ngược tầng hoặc circular dependency không?
8. Có đường dùng động qua DI, serialization, reflection hoặc public API không?

**Lưu ý:** đọc getters không luôn là bằng chứng trách nhiệm sai. Một phép tính policy **cố ý** chỉ nhận dữ liệu từ các value object và không có field riêng để tránh mutable state.

### 16.2. Bằng chứng từ test

Test nên bảo vệ:

- Kết quả trước và sau với đầu vào hợp lệ.
- Biên số học, dữ liệu null, quantity không hợp lệ và overflow.
- Định nghĩa nguồn giá và thời điểm chốt.
- Trường hợp nhiều chính sách tương tác theo thứ tự.
- Tác dụng phụ và lỗi trong application service nếu việc refactor chạm đến quy trình.
- Tương thích caller và API khi đổi chữ ký.

Nếu refactor chỉ chuyển phép tính tổng vào Order, tránh đồng thời đổi ngưỡng phí hoặc điều kiện GOLD — đó là những **thay đổi nghiệp vụ độc lập**.

### 16.3. Lịch sử thay đổi

Đọc commit/PR hoặc bug có thể giúp biết:

- Một lần đổi cấu trúc Order có buộc sửa calculator ngoài không?
- Có từng bug vì hai nơi tính tổng khác nhau?
- Quy tắc giảm giá thuộc nhóm/feature nào, và thay đổi cùng những thành phần nào?
- Có quyết định kiến trúc giữ policy ngoài entity vì phụ thuộc nhiều domain khác nhau không?
- Một phép tính được chuyển ra ngoài do hạn chế ORM, performance hoặc tích hợp nào?
- API cũ đã có consumer nào được cam kết hỗ trợ?

Lịch sử có thể thiếu thông tin vì squash, copy file hoặc code chưa có test. Không suy từ một commit đổi nhiều file rằng chắc chắn có **Shotgun Surgery**: cập nhật API, UI và test đồng thời có thể hợp lý.

### 16.4. Chỉ số để tìm ứng viên, không tự chọn owner

| Tín hiệu/chỉ số | Gợi ý | Giới hạn |
| --- | --- | --- |
| Số lần truy cập field/getter của object khác | Phương thức có thể “envy” dữ liệu ngoài | Policy, presenter và mapper có thể đọc nhiều dữ liệu ngoài hợp lệ |
| Tỷ lệ tham chiếu ngoài/nội bộ | Điểm khởi đầu để chọn method cần xem | Không đo **ý nghĩa nghiệp vụ** của các truy cập |
| Độ sâu chuỗi getter | Coupling tới cấu trúc đối tượng khác | DTO/adapter có thể cần đọc sâu theo contract |
| Số nơi lặp cùng công thức | Có thể thiếu owner chung | Công thức giống nhau có thể thuộc chính sách khác nhau |
| Cyclomatic/cognitive complexity | Logic khó hiểu, nhiều nhánh | Không tự chứng minh method đặt sai lớp |
| Lịch sử co-change của method và dữ liệu | Gợi ý trách nhiệm có cùng lý do thay đổi | Co-change bị ảnh hưởng bởi commit và cấu trúc repo |
| Số thay đổi lan qua nhiều caller | Có thể có Shotgun Surgery | Nhiều tầng cập nhật hợp đồng có thể là đúng |
| Số test cần dựng nhiều đối tượng | Có thể cho thấy method nhận dữ liệu rộng | Test use case liên đối tượng vẫn cần fixture phức tạp |
| Số dependency mới sau Move Method | Gợi ý coupling thay đổi | Ít dependency không đủ nếu trách nhiệm vẫn sai |

Không có ngưỡng cố định như “đọc 5 getter thì phải Move Method”. **Định lượng để định vị; định tính để kết luận.**

## 17. Chọn kỹ thuật refactoring theo nguyên nhân

| Nguyên nhân đã kiểm chứng | Kỹ thuật phù hợp | Điều không nên làm |
| --- | --- | --- |
| Phép tính thuộc dữ liệu của một object | **Move Method** | Đưa cả I/O và policy ngoài vào object |
| Một biểu thức phức tạp ẩn trong service | **Extract Method / Decompose Conditional** | Tạo helper không có tên miền rõ |
| Nhiều thuộc tính tạo một khái niệm có bất biến | **Extract Class / Value Object** | Gộp các dữ liệu tình cờ xuất hiện cùng nhau |
| Một policy dùng dữ liệu của nhiều entity | **Extract Policy / Domain Service** | Ép policy vào entity chỉ vì nó đọc nhiều getter |
| Một entity cho phép mọi caller gán trạng thái | **Remove Setting Method / domain transition** | Đổi tên setter nhưng không bảo vệ bất biến |
| Controller vừa đọc data vừa quyết định nghiệp vụ | **Move Method/Policy**, giữ controller điều phối | Đưa toàn bộ xử lý request vào domain |
| Cùng quyết định bị viết ở nhiều nơi | Tập trung **cùng quy tắc** tại owner thật | Gộp các quy tắc độc lập vì trùng cú pháp |
| Chuỗi getter chỉ phục vụ trình bày | Giữ mapper hoặc dùng projection phù hợp | Ép entity biết JSON, UI hoặc schema ngoài |
| Một hành vi hợp lệ dù đọc nhiều object | **Giữ nguyên**, làm rõ dependency và test | Refactor chỉ để giảm số dấu chấm |
| Có nhiều biến thể thuật toán có vòng đời riêng | Cân nhắc **Strategy/Polymorphism** | Tạo hierarchy cho biến thể chưa tồn tại |

### Move Method không có nghĩa xóa class nguồn bằng mọi giá

Một `CheckoutQuoteService` có thể vẫn rất có giá trị sau khi chuyển phép cộng vào Order: nó tổ chức lời gọi policy và tạo một kết quả use case. Dịch chuyển một hành vi chỉ làm trách nhiệm rõ hơn, **không bắt buộc xóa lớp điều phối**.

### Khi Move Field có hợp lý không?

Nếu một field luôn được dùng cùng nhóm hành vi của một đối tượng khác, có thể cân nhắc **Move Field**. Nhưng phải kiểm tra vòng đời và danh tính của dữ liệu. Không nên chuyển tỷ giá hiện hành vào `Order` chỉ vì `Order` cần nó lúc báo giá: tỷ giá có owner và thời điểm hiệu lực riêng.

## 18. Quy trình kiểm chứng từng bước

Một lộ trình an toàn có thể gồm:

1. **Khoanh một hành vi cụ thể.** Nêu rõ kết quả, hợp đồng và những caller liên quan.
2. **Vẽ bản đồ đọc.** Ghi nguồn dữ liệu, tần suất truy cập, nơi tính và nơi thay đổi.
3. **Xác định owner đề xuất.** Dùng bất biến, ranh giới nghiệp vụ và lý do thay đổi, không chỉ số getter.
4. **Tìm phản chứng.** Đọc nơi gọi, policy phụ thuộc, tương thích API và kỹ thuật triển khai.
5. **Bổ sung characterization test.** Ghi nhận hành vi đã có, kể cả lỗi/biên và ngoại lệ.
6. **Dời hành vi nhỏ nhất.** Ví dụ phép tính một dòng về OrderLine, tổng hàng về Order; giữ policy ngoài.
7. **Chuyển caller có kiểm soát.** Xem nơi nào dùng API cũ và có cần adapter tạm không.
8. **Chạy test và kiểm chứng runtime.** Theo phạm vi ảnh hưởng: unit, integration, transaction, serialization, compatibility.
9. **Đọc lại kiến trúc.** Domain có bớt phụ thuộc ngoài? Có tạo Middle Man, Large Class hay Long Parameter List không?
10. **Dừng đúng lúc.** Khi hành vi dễ tìm, hợp đồng rõ và việc dời thêm không mang lại lợi ích đủ lớn.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Phương thức đọc nhiều dữ liệu của object khác"] --> B{"Đó là quyết định/bất biến nội tại của một object?"}
    B -->|"Có"| C["Xem xét Move Method gần owner dữ liệu"]
    B -->|"Không"| D{"Quy tắc cần nhiều entity/policy?"}
    D -->|"Có"| E["Giữ/tạo policy hoặc domain service"]
    D -->|"Không"| F{"Là mapping, query hay điều phối?"}
    F -->|"Có"| G["Giữ tại adapter / presenter / application service"]
    F -->|"Chưa rõ"| H["Đọc caller, lịch sử, test, contract"]
    H --> B
    C --> I["Kiểm chứng API, hành vi, bất biến, phụ thuộc"]
    E --> I
    G --> I
    I --> J{"Hành vi đúng và trách nhiệm rõ hơn?"}
    J -->|"Có"| K["Dừng; ghi rủi ro và điểm mở rộng"]
    J -->|"Không"| L["Xem lại owner, điều chỉnh hoặc hoàn tác"]
```

Đây là **khung chẩn đoán**, không phải luật để tự động dời method theo AST hoặc tỉ lệ truy cập dữ liệu.

## 19. Khi nào nên giữ nguyên vị trí hành vi?

Có những tình huống một phương thức đọc rất nhiều dữ liệu ngoài nhưng đúng trách nhiệm.

**Định dạng dữ liệu:** một presenter đọc `Order` và `Customer` để tạo mô hình trang hoặc API. Nếu dời vào `Order`, domain phải biết về localization, JSON hoặc UI.

**Báo cáo tổng hợp:** một query service đọc nhiều aggregate để tạo dashboard; đó là nhiệm vụ liên đối tượng, không thuộc một aggregate đơn lẻ.

**Chính sách liên đối tượng:** xét điều kiện cấp tín dụng có thể cần dữ liệu khách, khoản nợ, hạn mức hiện tại và quyết định quản trị rủi ro. Không nên chuyển toàn bộ vào `Customer` rồi tạo phụ thuộc tới database.

**Tương thích dữ liệu:** một adapter bảo vệ API cũ có thể đọc nhiều getter và chuyển định dạng, nhưng đây là một hợp đồng tích hợp có giá trị.

**Thuật toán đối chiếu:** so sánh hai phiên bản dữ liệu, tính khác biệt giữa hai đối tượng hoặc xác định chuyển đổi có thể thuộc comparator/policy độc lập.

**Hiệu năng có đo lường:** một phép tính chỉ đọc projection thay vì dựng toàn bộ domain graph có thể là lựa chọn chủ đích cho truy vấn nhiều dữ liệu. Không nên làm mất hiệu năng hoặc ranh giới phân tầng chỉ để mã “hướng đối tượng hơn”.

Điểm chung là có **một lý do tồn tại được giải thích và kiểm chứng**.

## 20. Những sai lầm phổ biến

1. **“Đọc nhiều getter là Feature Envy chắc chắn.”** Policy, mapper và adapter có thể đọc nhiều dữ liệu ngoài một cách hợp lệ.
2. **“Hàm phải nằm ở class có nhiều field được đọc nhất.”** Chủ sở hữu quyết định dựa trên bất biến, ranh giới và lý do thay đổi.
3. **“Tell, Don't Ask nghĩa là cấm getter.”** Query và projection cần đọc dữ liệu; điều cần tránh là caller tự thi hành bất biến của object khác.
4. **“Move Method luôn làm code ngắn hơn.”** Nó có thể làm entity phình to hoặc tăng coupling nếu chọn sai nơi.
5. **“Hành vi tính phí phải đưa vào Order vì cần subtotal.”** Phí có thể là policy riêng và phụ thuộc nhiều dữ liệu khác.
6. **“Muốn giảm dấu chấm thì tạo forwarding method trên mọi lớp.”** Có thể tạo Middle Man, che coupling thay vì loại bỏ.
7. **“Mọi Data Class đều sai.”** DTO, serialization model và read projection có thể chủ yếu chứa dữ liệu theo đúng hợp đồng.
8. **“Dời method rồi đổi luôn cách tính tiền.”** Refactoring giữ hành vi phải tách khỏi thay đổi nghiệp vụ.
9. **“Test của method mới xanh nghĩa là mọi caller đã được chuyển đúng.”** Cần kiểm tra API, integration và các đường gọi động.
10. **“Trùng công thức thì chắc chắn chia sẻ cùng chính sách.”** Hai rule độc lập có thể tình cờ cùng ngưỡng.
11. **“Một nơi đọc nhiều dữ liệu thì nên tạo class gom toàn bộ field.”** Một context mutable khổng lồ có thể sinh Data Clumps hoặc Primitive Obsession.
12. **“Move Method giải quyết luôn concurrency.”** Quyền ghi, transaction và versioning là những trách nhiệm khác.
13. **“Cứ chuyển logic vào entity để có mô hình giàu hành vi.”** Entity không nên phụ thuộc HTTP, database hoặc SDK ngoài khi không cần.
14. **“Ít thay đổi trong lịch sử thì nơi đặt method đã đúng.”** Có thể là mã ít dùng hoặc có hợp đồng ổn định; lịch sử chỉ là một loại bằng chứng.
15. **“Giảm LOC và số getter là tiêu chí thắng.”** Thành công là **hành vi dễ tìm, owner rõ, test đáng tin và thay đổi ít rủi ro hơn**.

## 21. Bài tập vận dụng

### Tình huống A — Service tính tổng đơn hàng

```java
long subtotalVnd(Order order) {
    long total = 0L;
    for (OrderLine line : order.lines()) {
        total = Math.addExact(
            total,
            Math.multiplyExact(line.unitPriceVnd(), (long) line.quantity())
        );
    }
    return total;
}
```

Câu hỏi:

1. Method này đọc dữ liệu của ai?
2. Bất biến của `OrderLine` và `Order` có liên quan thế nào?
3. Có nên chuyển phép nhân vào `OrderLine` và phép cộng vào `Order` không?
4. Nếu đơn giá được lấy từ một pricing service theo thời gian, đề xuất cần đổi thế nào?
5. Test nào cần có để bảo vệ overflow, input không hợp lệ và thời điểm giá có hiệu lực?

**Gợi ý:** dữ liệu đủ và thuần là yếu tố ủng hộ Move Method; phụ thuộc chính sách ngoài có thể khiến cần tách một policy.

### Tình huống B — Controller kiểm tra trạng thái rồi tự sửa

```java
if (order.status() == OrderStatus.CREATED) {
    order.setStatus(OrderStatus.PAID);
}
```

Câu hỏi:

1. Ai đang sở hữu điều kiện chuyển trạng thái?
2. Nếu một batch job cũng đổi trạng thái đơn, điều gì có thể bị bỏ sót?
3. `markPaid()` nên kiểm tra những bất biến nào?
4. Ai chịu trách nhiệm xác minh thực sự đã thanh toán thành công?
5. Test nào kiểm tra chuyển trạng thái hợp lệ, không hợp lệ và lời gọi lặp?

### Tình huống C — Presenter đọc nhiều getter

```java
String label(Order order, Customer customer) {
    return customer.tier() + " / "
        + order.shippingMode() + " / "
        + order.subtotalVnd();
}
```

Câu hỏi:

1. Phương thức đọc dữ liệu của hai object có chắc chắn đặt sai chỗ không?
2. Nếu đây là nhãn UI, nên đặt ở domain hay presenter?
3. Nếu cách hiển thị phụ thuộc locale/đơn vị tiền, owner nào phù hợp?
4. Có điều kiện nghiệp vụ nào đang bị lẫn vào thao tác định dạng không?

**Gợi ý:** đây có thể là mapping/presentation hợp lệ; đừng dời cả hàm vào Order chỉ vì gọi `order.subtotalVnd()`.

### Tình huống D — Chính sách giá cần nhiều nguồn

Một `PromotionService` đọc `Customer.tier`, `Order.subtotalVnd`, chiến dịch đang có hiệu lực và hạn mức đã dùng từ database.

Câu hỏi:

1. Phần nào có thể là truy vấn của từng entity/value object?
2. Phần nào là chính sách liên đối tượng?
3. Phần nào cần application service và transaction để kiểm soát I/O?
4. Nếu chuyển toàn bộ vào Customer, các phụ thuộc mới là gì?
5. Làm sao kiểm thử giá và hạn mức theo một snapshot/phiên bản hợp đồng rõ ràng?

### Tình huống E — Chuỗi getter dài

```java
String region = order.customer()
    .address()
    .shippingRegion()
    .code();
```

Câu hỏi:

1. Có nên viết `order.getShippingRegionCode()` chỉ để bớt dấu chấm?
2. Nếu là mapper cho API vận chuyển, vì sao truy cập dữ liệu có thể hợp lệ?
3. Nếu chính sách khu vực nằm trong Address, nên đặt truy vấn ở đâu?
4. Có cần một value object `ShippingRegion` hay một parameter object thay vì chuỗi `String` không?
5. Bằng chứng nào cho thấy caller đang bị coupling vào cấu trúc nội bộ dễ thay đổi?

### Bài tập tổng hợp — Hồ sơ đối chiếu dữ liệu và ownership

Chọn một method có nhiều lời gọi tới đối tượng khác và lập bảng:

| Nội dung | Bằng chứng cần ghi |
| --- | --- |
| Hành vi cần chẩn đoán | Tên method, kết quả và tác dụng phụ |
| Lớp đang chứa | Trách nhiệm chính của lớp, caller |
| Dữ liệu được đọc | Field/getter, owner, thời điểm giá trị có hiệu lực |
| Dữ liệu được ghi | Ai được phép thay đổi và bất biến liên quan |
| Quy tắc nghiệp vụ | Một entity, nhiều entity, hay tầng điều phối? |
| Phản chứng | Mapper, adapter, policy, contract ngoài, hiệu năng? |
| Lịch sử | Commit/PR/bug thể hiện lý do thay đổi |
| Test | Biên, lỗi, policy, integration, tương thích |
| Phương án | Move Method, Extract Policy, giữ nguyên hoặc chưa đủ bằng chứng |
| Rủi ro | Coupling sai tầng, đổi hành vi, mất API, tính lại dữ liệu đã chốt |
| Điều kiện dừng | Owner rõ, hành vi tương đương, test đạt, không overengineering |

Kết luận bằng một trong các lựa chọn **MOVE METHOD / EXTRACT POLICY / GIỮ NGUYÊN / CẦN THÊM BẰNG CHỨNG**, kèm hai hoặc ba lý do cụ thể. **Giữ nguyên** là kết luận hợp lệ nếu hành vi đang thực hiện trách nhiệm mapper, policy hoặc application service rõ ràng.

## Ghi nhớ

**Đối chiếu dữ liệu được đọc với lớp đang sở hữu hành vi là một kỹ thuật tìm đúng trách nhiệm, không phải bài toán đếm getter.** Khi một phương thức chỉ tính từ dữ liệu và bảo vệ quy tắc nội tại của đối tượng khác, hãy cân nhắc **Move Method** về đúng owner. Khi quyết định cần nhiều entity, chính sách hoặc hạ tầng, hãy xem xét **policy, domain service, adapter hoặc application service** thay vì ép vào một entity. Đọc caller, lập bản đồ dữ liệu, xác minh bất biến, test, lịch sử và chỉ số trước khi refactor. Mục tiêu cuối cùng là **một nơi sở hữu quyết định có ý nghĩa, hành vi đúng và thay đổi an toàn**, không phải xóa mọi lượt truy cập dữ liệu bên ngoài.
