# Phân biệt đóng gói dữ liệu với che giấu cách thực hiện

Đóng gói dữ liệu (*data encapsulation*) và che giấu thông tin (*information hiding*) thường được nhắc cùng nhau, nhưng chúng giải quyết hai vấn đề khác nhau. Đóng gói kiểm soát cách trạng thái bên trong được truy cập và thay đổi. Che giấu thông tin xác định những quyết định thiết kế nào cần được giữ bên trong một thành phần để phần còn lại của hệ thống không phụ thuộc vào chúng.

Đóng gói là một cơ chế quan trọng để thực hiện che giấu thông tin, nhưng chỉ đặt trường thành `private` chưa đủ để tạo ra ranh giới liên kết lỏng. Một API vẫn có thể để lộ cấu trúc dữ liệu, kiểu của thư viện bên thứ ba, thuật toán hoặc quy tắc nội bộ. Muốn giảm tác động dây chuyền khi thay đổi triển khai, cần thiết kế hợp đồng công khai theo nhu cầu của bên sử dụng và giữ các quyết định dễ thay đổi ở bên trong.

Sau bài học, người học có thể phân biệt hai khái niệm, nhận diện trường hợp đóng gói nhưng vẫn làm lộ chi tiết triển khai, và thiết kế một ranh giới cộng tác ổn định bằng encapsulation, abstraction, Dependency Inversion, Dependency Injection và kiểm thử hợp đồng.

## 1. Đóng gói dữ liệu là gì?

Đóng gói dữ liệu là cách tổ chức trạng thái cùng các thao tác hợp lệ trên trạng thái đó, đồng thời kiểm soát quyền truy cập từ bên ngoài. Một đối tượng thường giữ dữ liệu ở phạm vi riêng và cung cấp phương thức để đọc hoặc thay đổi dữ liệu theo quy tắc của nó.

Ví dụ, tài khoản ngân hàng có số dư. Nếu cho phép mọi thành phần ghi trực tiếp vào trường `balance`, một module có thể vô tình đặt số dư thành giá trị âm. Đóng gói yêu cầu đối tượng tài khoản kiểm soát các thao tác như nạp và rút tiền:

```java
import java.math.BigDecimal;

class Account {
    private BigDecimal balance;

    Account(BigDecimal openingBalance) {
        if (openingBalance == null || openingBalance.signum() < 0) {
            throw new IllegalArgumentException("Số dư ban đầu không hợp lệ");
        }
        this.balance = openingBalance;
    }

    BigDecimal balance() {
        return balance;
    }

    void deposit(BigDecimal amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    void withdraw(BigDecimal amount) {
        requirePositive(amount);
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Không đủ số dư");
        }
        balance = balance.subtract(amount);
    }

    private void requirePositive(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Số tiền phải dương");
        }
    }
}
```

Trường `balance` không thể bị sửa trực tiếp từ bên ngoài. Các phương thức `deposit` và `withdraw` bảo vệ quy tắc số tiền phải dương và số dư không được âm. Đối tượng kiểm soát trạng thái của chính nó.

Đóng gói không có nghĩa là cấm mọi truy cập. Bên ngoài vẫn có thể yêu cầu hành vi và đọc thông tin cần thiết qua phương thức công khai. Điều quan trọng là quyền thay đổi trạng thái được giới hạn ở những thao tác có ý nghĩa và bảo vệ được các bất biến.

### 1.1. Getter và setter không tự động tạo ra đóng gói tốt

Một lớp có trường `private` nhưng cung cấp setter tùy ý vẫn có thể để bên ngoài phá vỡ bất biến:

```java
class Account {
    private BigDecimal balance;

    public void setBalance(BigDecimal balance) {
        this.balance = balance;
    }
}
```

Trường đã được ẩn ở mức truy cập ngôn ngữ, nhưng quy tắc thay đổi trạng thái vẫn không được bảo vệ. API công khai nên thể hiện hành vi hợp lệ, chẳng hạn `deposit` hoặc `withdraw`, thay vì cung cấp một lệnh ghi giá trị tùy ý.

Đóng gói cũng cần chú ý dữ liệu có thể thay đổi. Nếu một lớp trả về trực tiếp collection nội bộ, bên gọi có thể sửa collection dù trường tham chiếu được khai báo `private`:

```java
import java.util.ArrayList;
import java.util.List;

class Playlist {
    private final List<String> tracks = new ArrayList<>();

    public List<String> tracks() {
        return tracks; // Làm lộ collection có thể thay đổi.
    }
}
```

Có thể trả về bản sao không thể sửa hoặc cung cấp các thao tác cụ thể:

```java
class Playlist {
    private final List<String> tracks = new ArrayList<>();

    public List<String> tracks() {
        return List.copyOf(tracks);
    }

    public void addTrack(String track) {
        if (track == null || track.isBlank()) {
            throw new IllegalArgumentException("Tên bài hát không hợp lệ");
        }
        tracks.add(track);
    }
}
```

Như vậy, đóng gói bảo vệ cả dữ liệu bên trong lẫn những đường truy cập có thể làm thay đổi dữ liệu đó.

## 2. Che giấu thông tin là gì?

Che giấu thông tin là nguyên tắc thiết kế trong đó một thành phần giữ kín những quyết định và chi tiết có khả năng thay đổi, chỉ công bố hợp đồng cần thiết cho thành phần khác sử dụng. Bên sử dụng biết **cần yêu cầu điều gì** và **nhận kết quả ra sao**, nhưng không cần biết thành phần cung cấp thực hiện bằng thuật toán, cấu trúc dữ liệu hay công nghệ nào.

Những thông tin thường nên được che giấu gồm:

- Cấu trúc lưu trữ nội bộ: `Map`, danh sách, cây, bảng dữ liệu hoặc cache.
- Thuật toán và chiến lược xử lý: cách tính giá, cách sắp xếp, cách phân bổ tài nguyên.
- Công nghệ hạ tầng: thư viện bên thứ ba, loại cơ sở dữ liệu, HTTP client hoặc message broker.
- Chi tiết giao tiếp: định dạng request nội bộ, cách retry, timeout hoặc chuyển đổi dữ liệu của nhà cung cấp.
- Quy tắc có thể thay đổi: chính sách làm tròn, cách áp dụng khuyến mãi, ngưỡng phân loại hoặc thứ tự xử lý.

Che giấu thông tin không nhằm giữ bí mật dữ liệu nhạy cảm theo nghĩa bảo mật. Trong bài học này, “thông tin” là quyết định thiết kế và chi tiết triển khai mà các thành phần khác không cần phụ thuộc vào. Quyền truy cập và bảo mật dữ liệu vẫn cần được xử lý bằng các cơ chế phù hợp riêng.

## 3. Khác biệt giữa hai khái niệm

| Khía cạnh | Đóng gói dữ liệu | Che giấu thông tin |
|---|---|---|
| Câu hỏi chính | Ai được đọc hoặc thay đổi trạng thái, qua thao tác nào? | Bên ngoài cần biết quyết định thiết kế nào để cộng tác? |
| Trọng tâm | Quyền truy cập và tính hợp lệ của trạng thái | Ranh giới hợp đồng và các quyết định dễ thay đổi |
| Phạm vi thường gặp | Trường, collection, đối tượng và bất biến | API, module, dịch vụ, adapter và kiến trúc |
| Cơ chế thường dùng | `private`, phương thức hành vi, immutable value, defensive copy | Interface, abstraction, adapter, facade, hợp đồng ổn định |
| Lợi ích | Bảo vệ trạng thái và tập trung quy tắc cập nhật | Giảm phụ thuộc vào chi tiết triển khai và hạn chế tác động dây chuyền |

Hai khái niệm hỗ trợ lẫn nhau. Đóng gói có thể giữ trạng thái nội bộ an toàn; che giấu thông tin giúp chọn những gì nên xuất hiện trên bề mặt hợp đồng. Một thành phần có thể đóng gói tốt dữ liệu nhưng vẫn che giấu thông tin kém nếu API công khai của nó buộc bên gọi hiểu cấu trúc nội bộ.

## 4. Ví dụ: đóng gói tốt nhưng vẫn làm lộ cách thực hiện

Giả sử hệ thống bán hàng cần tính giá đơn hàng. Lớp sau đây đóng gói danh sách quy tắc giảm giá bằng trường `private`, nhưng API vẫn yêu cầu bên gọi truyền và hiểu kiểu của thư viện khuyến mãi cụ thể:

```java
class PricingService {
    private final VendorPromotionEngine engine;

    PricingService(VendorPromotionEngine engine) {
        this.engine = engine;
    }

    VendorPromotionResult calculate(
        VendorPromotionRequest request
    ) {
        return engine.evaluate(request);
    }
}
```

Trường `engine` được đóng gói, nhưng kiểu `VendorPromotionRequest` và `VendorPromotionResult` xuất hiện trong API. Bên sử dụng phải biết mô hình dữ liệu của nhà cung cấp. Nếu thay thư viện khuyến mãi, nhiều consumer có thể phải sửa theo.

Đây là trường hợp đóng gói dữ liệu ở mức lớp nhưng che giấu thông tin chưa tốt. Ranh giới công khai vẫn để lộ quyết định sử dụng một engine cụ thể.

## 5. Che giấu cách thực hiện sau một hợp đồng ổn định

Có thể định nghĩa hợp đồng theo ngôn ngữ nghiệp vụ của hệ thống:

```java
import java.math.BigDecimal;

record PromotionInput(String customerId, BigDecimal subtotal) {}
record PromotionOutcome(BigDecimal discount, String campaignCode) {}

interface PromotionPolicy {
    PromotionOutcome evaluate(PromotionInput input);
}
```

`PricingService` chỉ phụ thuộc vào hợp đồng này:

```java
class PricingService {
    private final PromotionPolicy promotionPolicy;

    PricingService(PromotionPolicy promotionPolicy) {
        this.promotionPolicy = promotionPolicy;
    }

    PromotionOutcome promotionFor(
        String customerId,
        BigDecimal subtotal
    ) {
        return promotionPolicy.evaluate(
            new PromotionInput(customerId, subtotal)
        );
    }
}
```

Một adapter chuyển đổi giữa hợp đồng nội bộ và thư viện của nhà cung cấp:

```java
class VendorPromotionAdapter implements PromotionPolicy {
    private final VendorPromotionEngine engine;

    VendorPromotionAdapter(VendorPromotionEngine engine) {
        this.engine = engine;
    }

    @Override
    public PromotionOutcome evaluate(PromotionInput input) {
        VendorPromotionRequest request = new VendorPromotionRequest(
            input.customerId(), input.subtotal()
        );
        VendorPromotionResult result = engine.evaluate(request);

        return new PromotionOutcome(
            result.discountAmount(), result.campaignReference()
        );
    }
}
```

Nếu nhà cung cấp thay đổi tên lớp, định dạng request hoặc thuật toán bên trong, adapter có thể được cập nhật để tiếp tục thực hiện `PromotionPolicy`. `PricingService` và các consumer của nó vẫn sử dụng hợp đồng nghiệp vụ ổn định.

Hợp đồng không nên chỉ là bản sao đổi tên của API bên ngoài. Nó cần phản ánh điều hệ thống thực sự cần, có kiểu dữ liệu vừa đủ và mô tả rõ kết quả, lỗi cùng các bảo đảm quan trọng.

## 6. Mức độ che giấu phù hợp: công khai điều cần thiết

Che giấu thông tin không có nghĩa là làm mọi thứ thành `private` hoặc tạo interface cho tất cả lớp. Nếu một thành phần không cung cấp đủ thông tin hoặc thao tác để bên ngoài sử dụng đúng, người dùng sẽ phải truy cập nội bộ bằng cách khác hoặc lặp lại logic.

Một hợp đồng tốt cần:

1. **Phản ánh nhu cầu của consumer.** Tên thao tác và dữ liệu đầu vào diễn đạt điều bên gọi muốn thực hiện.
2. **Giữ chi tiết dễ thay đổi ở bên trong.** Không yêu cầu consumer biết cấu trúc collection, bảng dữ liệu hoặc lớp SDK.
3. **Mô tả hành vi có thể dựa vào.** Nêu rõ kết quả, lỗi, điều kiện và bảo đảm như tính nguyên tử hoặc thứ tự xử lý khi có liên quan.
4. **Giới hạn bề mặt công khai.** Chỉ công bố thao tác có ý nghĩa; tránh đưa ra API dư thừa khiến consumer phụ thuộc vào những chi tiết không cần thiết.
5. **Cho phép thay implementation.** Các implementation khác nhau có thể đáp ứng cùng hợp đồng mà không làm consumer thay đổi.

Ví dụ, `Inventory.reserve(sku, quantity)` diễn đạt nhu cầu giữ hàng. Consumer không cần biết kho sử dụng `HashMap`, câu SQL hay một dịch vụ từ xa. Tuy nhiên, hợp đồng cần nói rõ kết quả khi không đủ hàng và bảo đảm về việc giữ hàng đồng thời nếu nghiệp vụ cần.

## 7. Đóng gói và che giấu thông tin ở các cấp khác nhau

Hai khái niệm có thể áp dụng ở nhiều cấp:

| Cấp | Đóng gói | Che giấu thông tin |
|---|---|---|
| Đối tượng | Giữ trường riêng và kiểm soát thay đổi qua hành vi | Không để consumer phụ thuộc vào cách biểu diễn trạng thái |
| Module | Giới hạn truy cập vào phần nội bộ của module | Chỉ công khai API module cần thiết |
| Dịch vụ | Quản lý trạng thái và thao tác nội bộ qua service boundary | Công bố giao thức nghiệp vụ, giữ kín database, queue và thuật toán nội bộ |
| Adapter | Đóng gói client và chuyển đổi dữ liệu của nhà cung cấp | Che giấu SDK, schema ngoài và chi tiết giao tiếp sau port nội bộ |

Ở cấp đối tượng, access modifier như `private` hỗ trợ đóng gói. Ở cấp module hoặc dịch vụ, interface, module export, API contract và adapter giúp che giấu quyết định triển khai. Không có một từ khóa ngôn ngữ nào tự động bảo đảm toàn bộ nguyên tắc che giấu thông tin; đó là quyết định về kiến trúc và hợp đồng.

## 8. Dependency Inversion và Dependency Injection hỗ trợ che giấu thông tin

**Dependency Inversion** hướng các module cấp cao và cấp thấp vào abstraction phù hợp. Trong ví dụ khuyến mãi, `PricingService` phụ thuộc vào `PromotionPolicy`, còn adapter phụ thuộc vào thư viện của nhà cung cấp để triển khai hợp đồng. Logic nghiệp vụ không cần import kiểu dữ liệu riêng của SDK.

**Dependency Injection** cung cấp implementation cho thành phần cần dùng. Cấu hình ứng dụng có thể truyền `VendorPromotionAdapter` vào `PricingService`; trong kiểm thử, có thể truyền fake `PromotionPolicy`.

Hai kỹ thuật này chỉ hỗ trợ che giấu thông tin khi abstraction được đặt đúng ranh giới. Nếu interface công khai `VendorPromotionRequest`, `VendorPromotionResult` hoặc mọi exception riêng của SDK, consumer vẫn phụ thuộc vào nhà cung cấp dù đã dùng interface.

## 9. Kiểm thử để bảo vệ ranh giới công khai

Kiểm thử nên tập trung vào hành vi mà hợp đồng công khai cam kết, đồng thời kiểm tra implementation thực hiện đúng hợp đồng đó.

### 9.1. Kiểm thử hành vi của consumer

Dùng fake `PromotionPolicy` để kiểm tra `PricingService` xử lý đúng kết quả giảm giá, không cần khởi tạo SDK thật. Bài kiểm thử xác nhận consumer dùng hợp đồng nội bộ đúng cách.

### 9.2. Kiểm thử hợp đồng của adapter

Kiểm tra `VendorPromotionAdapter` chuyển đổi đúng dữ liệu đầu vào, kết quả và lỗi từ SDK sang hợp đồng nội bộ. Nếu có nhiều implementation của `PromotionPolicy`, có thể chạy cùng một bộ kiểm thử hợp đồng trên từng implementation.

### 9.3. Kiểm thử tích hợp khi phụ thuộc hạ tầng

Kiểm thử với sandbox hoặc môi trường tích hợp để xác nhận hành vi thực tế của SDK, timeout, retry và các lỗi mạng. Những chi tiết này thuộc adapter và không nên buộc mọi consumer phải kiểm thử trực tiếp.

### 9.4. Kiểm thử tính đóng gói

Kiểm tra rằng consumer không thể thay đổi collection hoặc trạng thái nội bộ qua API công khai. Với dữ liệu collection, xác minh kết quả trả về không cho phép thay đổi trạng thái bên trong nếu hợp đồng yêu cầu tính bất biến.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều chỉnh cách hiểu |
|---|---|
| Trường `private` đồng nghĩa đã che giấu thông tin | `private` giới hạn truy cập trường; API vẫn có thể làm lộ kiểu hoặc quyết định triển khai. |
| Có getter/setter là đã đóng gói tốt | Setter tùy ý có thể phá bất biến; getter có thể trả về tham chiếu mutable. |
| Che giấu thông tin là giấu mọi thứ | Thành phần cần công khai hợp đồng đủ rõ để consumer sử dụng đúng. |
| Mọi lớp đều cần interface | Abstraction có ích khi tạo ranh giới thay đổi hoặc thay thế thực sự; thêm interface vô nghĩa làm tăng độ phức tạp. |
| Dùng Dependency Injection là tự động liên kết lỏng | Nếu dependency vẫn là lớp cụ thể hoặc interface làm lộ SDK, phụ thuộc triển khai vẫn còn. |
| Che giấu thông tin là biện pháp bảo mật | Đây là nguyên tắc thiết kế; kiểm soát quyền truy cập dữ liệu nhạy cảm cần cơ chế bảo mật riêng. |

## 11. Quy trình xem xét một thành phần

Khi thiết kế mới hoặc refactor, hãy thực hiện lần lượt:

1. **Xác định trạng thái và bất biến.** Ghi rõ dữ liệu nào cần bảo vệ và điều kiện nào phải luôn đúng.
2. **Chọn chủ sở hữu trạng thái.** Đưa dữ liệu và hành vi cập nhật hợp lệ vào đối tượng hoặc module có trách nhiệm nghiệp vụ phù hợp.
3. **Liệt kê quyết định dễ thay đổi.** Tìm cấu trúc dữ liệu, thuật toán, SDK, database, giao thức hoặc chính sách có thể thay đổi độc lập.
4. **Thiết kế hợp đồng công khai.** Chỉ đưa vào thao tác, kiểu dữ liệu và bảo đảm consumer thực sự cần.
5. **Đặt adapter hoặc implementation phía sau abstraction.** Chuyển đổi các kiểu và lỗi riêng của hạ tầng tại ranh giới.
6. **Cung cấp implementation bằng DI.** Chọn implementation ở composition root hoặc cấu hình phù hợp.
7. **Kiểm thử hai mặt của ranh giới.** Kiểm thử consumer dựa trên hợp đồng và kiểm thử adapter thực hiện đúng hợp đồng.
8. **Thử thay đổi implementation.** Đổi cấu trúc dữ liệu hoặc adapter trong phạm vi kiểm thử để xác nhận consumer không cần sửa.

## 12. Checklist tự đánh giá

- Trạng thái có được bảo vệ qua các hành vi có ý nghĩa nghiệp vụ không?
- API có để lộ collection mutable, setter tùy ý hoặc kiểu dữ liệu nội bộ không?
- Consumer có phụ thuộc vào SDK, schema hoặc thuật toán mà nó không sở hữu không?
- Hợp đồng có mô tả đủ kết quả, lỗi và bảo đảm cần thiết không?
- Có thể thay implementation mà không sửa logic consumer không?
- Dependency Inversion và Dependency Injection có được đặt quanh một abstraction hữu ích không?
- Kiểm thử có xác minh hành vi công khai thay vì chi tiết nội bộ không?

Nếu một thành phần đã đóng gói trạng thái nhưng vẫn khiến consumer biết cấu trúc hoặc công nghệ triển khai, hãy xem lại hợp đồng công khai. Nếu hợp đồng đã che giấu implementation nhưng trạng thái vẫn có nhiều đường ghi tùy ý, hãy cải thiện đóng gói và quyền sở hữu dữ liệu.

## Kết luận

Đóng gói dữ liệu kiểm soát cách trạng thái được truy cập và thay đổi; che giấu thông tin giữ các quyết định triển khai phía sau hợp đồng mà consumer cần. Đóng gói giúp bảo vệ bất biến, còn che giấu thông tin giảm phụ thuộc vào cấu trúc dữ liệu, thuật toán và công nghệ có thể thay đổi. Kết hợp hai nguyên tắc với abstraction, Dependency Inversion, Dependency Injection và kiểm thử ranh giới giúp thành phần có thể thay đổi cách thực hiện mà không buộc các bên cộng tác phải thay đổi theo.
