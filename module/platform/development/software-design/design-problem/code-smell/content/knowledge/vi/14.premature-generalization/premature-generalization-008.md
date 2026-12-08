# Kiểm chứng khả năng mở rộng lại sau khi loại bỏ phần tổng quát thừa

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **Premature Generalization / Speculative Generality** (tổng quát hóa sớm) và phân biệt cấu trúc có bằng chứng sử dụng với abstraction được dựng chỉ vì một khả năng tương lai.
- Mô tả chính xác **khả năng mở rộng lại**: đáp ứng một yêu cầu mới với phạm vi thay đổi, rủi ro và chi phí chấp nhận được, chứ không phải duy trì sẵn mọi interface hay điểm cắm.
- Thiết kế phép thử **trước – sau – khi xuất hiện biến thể thật** để kiểm tra rằng việc tinh giản không biến code thành cấu trúc cứng nhắc.
- Dùng **đặc tả, caller, test hồi quy, lịch sử thay đổi và chỉ số** để quyết định giữ, loại bỏ hoặc khôi phục một điểm mở rộng.
- Chọn kỹ thuật refactoring theo ngữ cảnh: **Inline Class, Collapse Hierarchy, Inline Method, Remove Parameter, Extract Method/Policy, Introduce Strategy** hoặc giữ cấu trúc hiện tại khi nó có giá trị thật.

## 1. Tổng quát hóa sớm là vấn đề gì?

Một thiết kế thường cần cân bằng hai mục tiêu: giải quyết **nhu cầu hiện tại** cho rõ ràng và tạo điều kiện đáp ứng **nhu cầu mới** về sau.

**Tổng quát hóa sớm** xuất hiện khi hệ thống đưa vào các tầng, tham số, interface, cấu hình, registry hoặc cơ chế plugin để phục vụ những biến thể **chưa được xác nhận**, khiến phần đang hoạt động trở nên khó đọc và khó bảo trì hơn.

Ví dụ, một ứng dụng **chỉ có một mức phí vận chuyển tiêu chuẩn** nhưng đã tạo:

- Một interface cho nhiều thuật toán tính phí tương lai.
- Một registry chọn thuật toán bằng tên hoặc enum.
- Một đối tượng ngữ cảnh chứa thêm trường dành cho ngày lễ, cấp hội viên, thị trường, chiến dịch chưa dùng.
- Nhiều điểm cấu hình, factory và adapter để hỗ trợ các lựa chọn chưa có.
- Một nhóm test chủ yếu xác nhận các tầng chuyển tiếp hoạt động.

Không phải các kỹ thuật ấy vốn sai. Chúng có thể rất hữu ích trong hệ thống có nhiều biến thể **thực sự tồn tại**, một giao diện tích hợp phải ổn định hoặc một yêu cầu plugin đã được cam kết. Smell nằm ở chỗ **chi phí cho tính tổng quát đang phát sinh ngay, còn giá trị chỉ là phỏng đoán**.

Có thể hình dung hai nguy cơ đối xứng:

| Cực đoan | Hệ quả có thể xảy ra |
| --- | --- |
| **Tổng quát hóa quá sớm** | Người đọc phải theo dõi nhiều tầng và khả năng chưa dùng; test, cấu hình, phụ thuộc trở nên nặng nề |
| **Đơn giản hóa thiếu kiểm chứng** | Xóa ranh giới có giá trị, gắn chặt chính sách vào nhiều caller; một biến thể thật sau này đòi sửa lan rộng |
| **Thiết kế vừa đủ, có thể tiến hóa** | Chỉ giữ các khái niệm và hợp đồng có cơ sở; khi yêu cầu mới được xác nhận, mở rộng đúng điểm sở hữu với test bảo vệ |

Mục tiêu của bài này là kiểm chứng **cực thứ ba**, không phải chỉ “xóa thật nhiều class”.

### YAGNI và khả năng thay đổi không mâu thuẫn

**YAGNI** (*You Aren't Gonna Need It*) nhắc ta không cài đặt trước tính năng chưa cần. Điều đó không có nghĩa bỏ qua cấu trúc tốt: tên miền rõ, trách nhiệm hợp lý, test có ý nghĩa và phụ thuộc đúng chiều **đang giúp việc thay đổi dễ hơn ở hiện tại**.

Một codebase chưa có interface cho `ShippingFeePolicy` vẫn có thể dễ mở rộng nếu logic tính phí tập trung trong một lớp rõ tên. Ngược lại, một hệ thống có hàng chục interface vẫn có thể khó mở rộng nếu phải sửa nhiều enum, factory, cấu hình và caller cho mỗi biến thể.

## 2. “Mở rộng lại” nghĩa là gì?

Ở đây **khả năng mở rộng lại** là năng lực bổ sung một yêu cầu được xác nhận **sau khi đã loại phần tổng quát dư thừa**, mà không buộc nhóm viết lại phần lõi hoặc làm thay đổi hành vi không liên quan.

Đánh giá dựa trên những câu hỏi có thể kiểm tra:

1. **Tìm đúng nơi:** người phát triển có xác định được thành phần sở hữu quy tắc cần đổi không?
2. **Phạm vi sửa:** một biến thể mới có yêu cầu sửa nhiều nơi không liên quan hay chỉ một số vị trí có lý do rõ?
3. **Giữ hành vi cũ:** test của tính năng cũ có tiếp tục đạt mà không phải thay expected value ngoài phạm vi?
4. **Giữ hợp đồng:** API, dữ liệu lịch sử, cấu hình và consumer có bị thay đổi bất ngờ không?
5. **Tái cấu trúc cục bộ:** nếu thực sự cần interface/strategy, có thể tạo nó quanh nơi sở hữu quy tắc hay phải kéo logic về từ nhiều caller?
6. **Chi phí đáng chấp nhận:** abstraction mới có ít tầng, kiểu dữ liệu và điều kiện hơn so với lợi ích đã chứng minh?

**Không thể chứng minh một thiết kế sẽ đáp ứng mọi yêu cầu tương lai.** Ta chỉ có thể kiểm chứng đối với **những kịch bản có cơ sở**, sau đó ghi rõ giới hạn kết luận.

### “Dễ mở rộng” không đồng nghĩa “không phải sửa mã cũ”

Nguyên tắc Open–Closed thường được hiểu là tránh thay đổi không cần thiết trong logic ổn định khi thêm biến thể. Nhưng không phải mọi thay đổi ở một phương thức cũ đều xấu. Một `switch` có hai lựa chọn rõ ràng có thể dễ hiểu và an toàn hơn cả một registry động cho một hệ thống nhỏ.

Câu hỏi thích hợp hơn là: **đường thay đổi có tập trung, rõ hợp đồng và có test hay không?**

## 3. Ví dụ xuyên suốt: tính phí vận chuyển chỉ có một chính sách

Giả sử ứng dụng bán hàng hiện chỉ hỗ trợ **giao hàng tiêu chuẩn** với quy tắc minh họa:

- Tổng tiền hàng **đủ điều kiện** từ **500.000đ trở lên** được miễn phí vận chuyển.
- Các đơn hợp lệ dưới ngưỡng chịu phí cố định **30.000đ**.
- Tổng tiền đầu vào là số nguyên VND không âm.
- Chưa có chức năng giao nhanh, đổi vùng tính phí hoặc chính sách theo hội viên.

Đây là **giả định phục vụ bài học**, không phải chính sách chung cho các hệ thống thương mại. Một dự án thật cần xác nhận tổng tính phí trước/sau giảm giá, thời điểm áp dụng, khoản phí đã chốt và giới hạn tài chính.

### 3.1. Thiết kế bị tổng quát hóa khi biến thể chưa tồn tại

Ví dụ mã Java rút gọn:

```java
record FeeContext(
    long eligibleSubtotalVnd,
    String regionCode,
    String membershipTier,
    boolean holiday
) {}

interface FeeRule {
    long calculate(FeeContext context);
}

final class StandardFeeRule implements FeeRule {
    @Override
    public long calculate(FeeContext context) {
        long total = context.eligibleSubtotalVnd();

        if (total < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return total >= 500_000L ? 0L : 30_000L;
    }
}

enum FeeMode {
    STANDARD
}

final class FeeRuleEngine {
    private final java.util.Map<FeeMode, FeeRule> rules;

    FeeRuleEngine(java.util.Map<FeeMode, FeeRule> rules) {
        this.rules = java.util.Map.copyOf(rules);
    }

    long feeVnd(FeeMode mode, FeeContext context) {
        FeeRule rule = rules.get(mode);
        if (rule == null) {
            throw new IllegalArgumentException("Unsupported fee mode");
        }
        return rule.calculate(context);
    }
}
```

Lời gọi của code này còn phải dựng registry và dữ liệu không dùng:

```java
FeeRuleEngine engine = new FeeRuleEngine(
    java.util.Map.of(FeeMode.STANDARD, new StandardFeeRule())
);

long fee = engine.feeVnd(
    FeeMode.STANDARD,
    new FeeContext(450_000L, "P1", "BASIC", false)
);
// fee == 30_000L
```

Các phần `regionCode`, `membershipTier` và `holiday` **chưa tham gia phép tính**. Registry có đúng một mode, còn `FeeRuleEngine` chủ yếu chọn một implementation rồi gọi tiếp.

**Giả thuyết code smell:** hệ thống đang trả chi phí cho nhiều biến thể chưa có yêu cầu, trong khi một chính sách đơn giản có thể diễn đạt trực tiếp.

Chưa nên xóa ngay nếu những phần đó đang bảo vệ **API đã công bố, hợp đồng plugin, hướng phụ thuộc hoặc cấu hình được hệ thống ngoài sử dụng**. Ví dụ giả định này chỉ mô tả một module nội bộ không có các ràng buộc ấy; quyết định thật phải có bằng chứng.

### 3.2. Nhìn rõ chi phí ở caller và test

Trong ví dụ, để tính một khoản phí, caller phải biết:

- Lựa chọn `FeeMode.STANDARD`, dù không có lựa chọn thứ hai.
- Cấu trúc `FeeContext` với ba trường không liên quan.
- Cách registry ánh xạ mode sang rule.
- Cơ chế xử lý mode chưa được đăng ký.

Những thành phần này không tự làm hệ thống dễ đổi ngưỡng từ 500.000đ sang 700.000đ; trong ví dụ, quyết định thật vẫn nằm ở một dòng của `StandardFeeRule`.

Nếu test tập trung vào việc registry trả đúng instance thay vì các trường hợp nghiệp vụ **dưới/đúng/trên ngưỡng**, chi phí kiểm thử còn tăng mà mức bảo vệ hành vi không tương xứng.

## 4. Sau khi loại tổng quát thừa: thiết kế tối thiểu có trách nhiệm rõ

Với đúng yêu cầu hiện tại, có thể dùng một chính sách cụ thể:

```java
final class StandardShippingFeePolicy {
    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

Caller:

```java
StandardShippingFeePolicy policy = new StandardShippingFeePolicy();

long fee = policy.feeVnd(450_000L);
// fee == 30_000L
```

Điều gì đã **được bỏ**?

- Enum chế độ khi chỉ có một lựa chọn.
- Registry và tầng chuyển tiếp không cung cấp hợp đồng riêng.
- Context chứa thông tin chưa dùng.
- Interface dành riêng cho các chiến lược chỉ đang được giả định.

Điều gì **được giữ**?

- **Một nơi sở hữu** quy tắc phí.
- Tên phương thức và đơn vị tiền tệ rõ ràng.
- Kiểm tra đầu vào hợp lệ.
- Ranh giới giữa **tính phí** và những tác dụng phụ khác như thanh toán, lưu đơn hoặc gửi email.

Chính các điểm được giữ khiến việc mở rộng sau này không đòi **đi tìm và gom logic từ nhiều nơi**.

### Hai sơ đồ cấu trúc

```mermaid
flowchart TB
    subgraph Before["Trước: tổng quát hóa cho biến thể chưa có"]
        A["Checkout / caller"] --> B["FeeMode + FeeContext"]
        B --> C["FeeRuleEngine / registry"]
        C --> D["FeeRule interface"]
        D --> E["StandardFeeRule"]
    end
    subgraph After["Sau: đúng một chính sách hiện tại"]
        F["Checkout / caller"] --> G["StandardShippingFeePolicy"]
    end
```

**Lưu ý:** sơ đồ đơn giản hơn không tự chứng minh hệ thống tốt hơn. Phải đo xem các hợp đồng và test có được bảo toàn, đồng thời còn khả năng sửa khi xuất hiện biến thể thật không.

## 5. Bảo vệ hành vi trước khi tinh giản

Trước khi gỡ một điểm mở rộng, cần định nghĩa **hành vi bên ngoài cần giữ**. Với chính sách ví dụ, bảng sau là hợp đồng đơn giản:

| Tổng tiền đủ điều kiện | Phí mong đợi | Vì sao cần kiểm tra? |
| ---: | ---: | --- |
| -1đ | Ném `IllegalArgumentException` | Đầu vào không hợp lệ |
| 0đ | 30.000đ | Trường hợp nhỏ nhất hợp lệ |
| 499.999đ | 30.000đ | Sát dưới ngưỡng |
| 500.000đ | 0đ | **Đúng ngưỡng** |
| 500.001đ | 0đ | Sát trên ngưỡng |
| 900.000đ | 0đ | Trường hợp trên ngưỡng |

Một số test JUnit 5 cho thiết kế sau khi đơn giản hóa:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class StandardShippingFeePolicyTest {
    private final StandardShippingFeePolicy policy =
        new StandardShippingFeePolicy();

    @Test
    void chargesBelowThreshold() {
        assertEquals(30_000L, policy.feeVnd(499_999L));
    }

    @Test
    void waivesFeeExactlyAtThreshold() {
        assertEquals(0L, policy.feeVnd(500_000L));
    }

    @Test
    void waivesFeeAboveThreshold() {
        assertEquals(0L, policy.feeVnd(500_001L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeVnd(-1L)
        );
    }
}
```

**Bằng chứng có thể rút ra:** các trường hợp được test vẫn đúng sau refactoring. **Chưa thể rút ra:** toàn bộ tích hợp và các consumer không bị ảnh hưởng; muốn xác nhận cần đọc caller, cấu hình, API công khai và chạy test tương ứng.

Một bản refactor thực tế cần so sánh **trước và sau**, không chỉ viết test mới khớp implementation mới. Nếu hành vi cũ sai so với yêu cầu, cần tách **sửa bug** khỏi **thay cấu trúc** để dễ xác minh nguyên nhân.

## 6. Yêu cầu mới thật sự xuất hiện: lúc này cần kiểm chứng điều gì?

Một thời gian sau, bộ phận kinh doanh xác nhận sẽ cung cấp **giao hàng nhanh (EXPRESS)**.

Giả định nghiệp vụ mới:

- **STANDARD** giữ quy tắc cũ: phí 30.000đ hoặc miễn phí từ 500.000đ.
- **EXPRESS** có phí cố định **60.000đ**, không áp dụng miễn phí theo ngưỡng tiêu chuẩn.
- Hai phương thức dùng cùng định nghĩa `eligibleSubtotalVnd` và yêu cầu đầu vào không âm.
- Mỗi phương thức được chọn **trước khi tạo báo giá**.
- Khi đã chốt đơn, hệ thống lưu phí và phương thức đã chọn; hóa đơn lịch sử **không tự tính lại** từ chính sách mới.

Câu hỏi chính của bài học:

> **Sau khi xóa registry và context trước đây, chúng ta có thể thêm EXPRESS rõ ràng, giữ STANDARD đúng và không tạo sửa lan rộng không?**

Nếu câu trả lời là có với mức công sức hợp lý, việc bỏ tổng quát thừa **không đồng nghĩa đã “khóa chặt” thiết kế**.

### 6.1. Chọn kịch bản kiểm chứng có ý nghĩa

Đừng kiểm chứng bằng yêu cầu mơ hồ như “có thể thêm một loại phí bất kỳ”. Hãy viết một yêu cầu cụ thể:

| Thuộc tính | STANDARD hiện tại | EXPRESS mới |
| --- | --- | --- |
| Phí dưới 500.000đ | 30.000đ | 60.000đ |
| Phí đúng 500.000đ | 0đ | 60.000đ |
| Phí trên 500.000đ | 0đ | 60.000đ |
| Kiểu đầu vào | Tổng VND không âm | Tổng VND không âm |
| Tác dụng phụ | Hàm tính phí thuần | Hàm tính phí thuần |
| Nơi tiêu thụ | Luồng báo giá | Luồng báo giá và lưu lựa chọn giao hàng |

Bảng cho thấy yêu cầu EXPRESS **đã được xác nhận**, không còn là một giả định vô danh.

### 6.2. Mở rộng tối thiểu: enum và một điểm chọn có tên

Nếu chỉ có hai lựa chọn ổn định, có thể giữ hai công thức rõ ràng và chọn qua một phương thức điều phối:

```java
enum DeliveryOption {
    STANDARD,
    EXPRESS
}

final class ExpressShippingFeePolicy {
    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return 60_000L;
    }
}

final class ShippingFeeService {
    private final StandardShippingFeePolicy standard =
        new StandardShippingFeePolicy();
    private final ExpressShippingFeePolicy express =
        new ExpressShippingFeePolicy();

    long feeVnd(DeliveryOption option, long eligibleSubtotalVnd) {
        if (option == null) {
            throw new IllegalArgumentException("Missing delivery option");
        }

        return switch (option) {
            case STANDARD -> standard.feeVnd(eligibleSubtotalVnd);
            case EXPRESS -> express.feeVnd(eligibleSubtotalVnd);
        };
    }
}
```

Ở giai đoạn này:

- Chính sách STANDARD đã có vẫn được sử dụng, **không bị sao chép**.
- EXPRESS có trách nhiệm riêng và có thể test độc lập.
- Một tầng điều phối chọn loại giao hàng **theo yêu cầu thật**.
- Không cần tạo registry động, classloader hoặc nhiều trường cấu hình dự phòng nếu hệ thống không có nhu cầu ấy.

Một `switch` chứa hai nhánh tại đúng nơi sở hữu lựa chọn có thể là thiết kế **đủ tốt**. Không phải cứ xuất hiện lựa chọn thứ hai là bắt buộc tạo Strategy.

### 6.3. Test phần mở rộng và hồi quy

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeeServiceTest {
    private final ShippingFeeService service =
        new ShippingFeeService();

    @Test
    void standardRemainsUnchangedBelowThreshold() {
        assertEquals(
            30_000L,
            service.feeVnd(DeliveryOption.STANDARD, 499_999L)
        );
    }

    @Test
    void standardRemainsFreeAtThreshold() {
        assertEquals(
            0L,
            service.feeVnd(DeliveryOption.STANDARD, 500_000L)
        );
    }

    @Test
    void expressHasFixedFeeOnBothSidesOfThreshold() {
        assertEquals(
            60_000L,
            service.feeVnd(DeliveryOption.EXPRESS, 499_999L)
        );
        assertEquals(
            60_000L,
            service.feeVnd(DeliveryOption.EXPRESS, 500_000L)
        );
        assertEquals(
            60_000L,
            service.feeVnd(DeliveryOption.EXPRESS, 800_000L)
        );
    }

    @Test
    void invalidInputsAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.feeVnd(DeliveryOption.EXPRESS, -1L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> service.feeVnd(null, 100_000L)
        );
    }
}
```

Các test diễn đạt hai điều độc lập: **hành vi STANDARD không đổi** và **EXPRESS đáp ứng đặc tả mới**. Đây là bằng chứng thiết kế mới có thể tiếp nhận biến thể trong phạm vi ví dụ, không phải chứng minh mọi tính năng tương lai đều dễ thêm.

### 6.4. Kiểm tra cả đường đi của dữ liệu đã chốt

Một ứng dụng thật không chỉ tính phí. Phương thức giao hàng và số tiền thường đi vào đơn hàng, hóa đơn, thông báo và báo cáo.

Hãy xác nhận:

1. Loại giao hàng được chọn và phí tính ra có cùng **thời điểm hiệu lực**.
2. Giá trị đã chốt được lưu đầy đủ; khi xem đơn cũ không cần tính lại theo chính sách mới.
3. API và dữ liệu lịch sử xử lý được trường hợp đơn trước đây chỉ có STANDARD.
4. Việc lỗi tích hợp giao hàng hoặc thanh toán không dẫn đến thu phí sai, retry trùng hoặc thay đổi trạng thái ngoài ý muốn.

Nếu nhóm phải sửa các tầng API, lưu trữ, giao diện và test vì bổ sung một lựa chọn mới, đó có thể là công việc **hợp lệ xuyên các tầng**; không mặc định là **Shotgun Surgery**. Smell được củng cố khi **cùng một quyết định tính phí** bị cài đặt lặp ở nhiều nơi.

## 7. Khi nào tái xuất hiện interface hoặc Strategy là hợp lý?

Nếu sau này có thêm các phương thức giao hàng:

- Có đối tác và nguồn tính phí riêng.
- Có thay đổi thuật toán độc lập.
- Có chính sách vùng và lịch áp dụng khác nhau.
- Có nhu cầu thay thế implementation qua DI hoặc plugin đã được cam kết.

Khi đó việc tạo một hợp đồng chung **không còn là tổng quát hóa thiếu bằng chứng**.

Một lựa chọn:

```java
interface ShippingFeePolicy {
    long feeVnd(long eligibleSubtotalVnd);
}

final class StandardPolicy implements ShippingFeePolicy {
    @Override
    public long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}

final class ExpressPolicy implements ShippingFeePolicy {
    @Override
    public long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return 60_000L;
    }
}
```

Đây là một **phương án tiến hóa tiếp**, không phải lớp cần bổ sung đồng thời với thiết kế ở mục 6. Khi chuyển đổi thực tế, nên dùng **Extract Interface / Introduce Strategy** và cho các implementation **hiện có** tuân theo interface, thay vì tạo hai bộ chính sách cạnh tranh như các ví dụ đặt tên khác nhau.

### Dùng điểm mở rộng mới theo nhu cầu thật

Một thành phần chọn chính sách có thể giữ mapping cho các lựa chọn đã xác nhận:

```java
final class ShippingFeeService {
    private final java.util.Map<DeliveryOption, ShippingFeePolicy> policies;

    ShippingFeeService(
        java.util.Map<DeliveryOption, ShippingFeePolicy> policies
    ) {
        this.policies = java.util.Map.copyOf(policies);
    }

    long feeVnd(DeliveryOption option, long subtotalVnd) {
        ShippingFeePolicy policy = policies.get(option);
        if (policy == null) {
            throw new IllegalArgumentException("Unsupported delivery option");
        }
        return policy.feeVnd(subtotalVnd);
    }
}
```

Cấu hình có thể được khởi tạo rõ ràng bằng các implementation đang được hỗ trợ:

```java
ShippingFeeService service = new ShippingFeeService(
    java.util.Map.of(
        DeliveryOption.STANDARD, new StandardPolicy(),
        DeliveryOption.EXPRESS, new ExpressPolicy()
    )
);
```

**Điểm khác với thiết kế ban đầu:** interface và mapping xuất hiện **sau khi có nhiều chính sách thật và một nhu cầu lựa chọn được xác minh**. Chúng phục vụ bài toán đang có thay vì một tập khả năng “sẽ có thể xảy ra”.

Nhưng ngay cả lúc này, registry cũng không tự động là lựa chọn tốt hơn một `switch` rõ ràng. Cần xem **tần suất thêm biến thể, ranh giới triển khai, quyền sở hữu và chi phí cấu hình**.

### Nguy cơ tái tạo chính vấn đề cũ

Khi “mở rộng lại”, đừng mang trở lại toàn bộ `FeeContext` gồm thông tin hội viên, ngày lễ và chiến dịch **nếu các chính sách mới không cần**.

Nếu một số phương thức giao hàng thật sự cần `ShippingRegion` hoặc `ShipmentWeight`, hãy định nghĩa **đầu vào có ý nghĩa** theo yêu cầu đã xác nhận. Một kiểu ngữ cảnh có nhiều trường nullable và cờ dự phòng vẫn có thể gây Primitive Obsession, Data Clumps hoặc Long Parameter List trá hình.

## 8. Phương pháp kiểm chứng bằng kịch bản thay đổi

**Change scenario / change probe** là một bài thử thiết kế: cho một yêu cầu cụ thể và xem nhóm cần sửa gì. Không nhất thiết phải đưa code thử nghiệm vào sản phẩm; mục tiêu là kiểm tra khả năng tiến hóa.

### 8.1. Ba kịch bản cần thử

| Kịch bản | Điều cần chứng minh | Rủi ro bộc lộ |
| --- | --- | --- |
| **A. Đổi ngưỡng STANDARD** từ 500.000đ lên 700.000đ | Có một nơi sở hữu ngưỡng, test STANDARD điều chỉnh đúng, EXPRESS không bị ảnh hưởng | Duplicate Code, Shotgun Surgery ở mức quy tắc |
| **B. Thêm EXPRESS** có phí cố định | Thêm biến thể rõ, giữ STANDARD không đổi | Thiết kế quá cứng hoặc trừu tượng thừa |
| **C. Thêm đối tác giao nhận cần dữ liệu vùng** | Có thể đưa dữ liệu và policy về đúng ranh giới mà không buộc mọi caller phụ thuộc vào adapter | Feature Envy, Large Class, context quá rộng |

Bài này tập trung vào **khả năng mở rộng lại**, nhưng **không nên dùng một kịch bản tự tưởng tượng vô hạn** để biện minh cho việc giữ framework phức tạp từ đầu. Chọn kịch bản dựa trên roadmap, yêu cầu được thảo luận, lịch sử thay đổi hoặc rủi ro hợp đồng có thật.

### 8.2. Đọc phạm vi sửa, không chỉ đếm file

Trong một bài diễn tập thiết kế (hoặc nhánh thử nghiệm có thể loại bỏ), ghi:

- Những nơi phải sửa để thêm hành vi mới.
- Những nơi phải sửa **vì cùng một quyết định bị lặp**.
- Những thay đổi hợp lệ do đi qua các tầng: API, DB, UI, test, event schema.
- Những test của hành vi cũ cần chạy lại.
- Bất kỳ hợp đồng hoặc dữ liệu lịch sử nào có thể bị đổi ngoài ý muốn.
- Số tầng/trường/cờ mới phải thêm để triển khai thay đổi.

**Không có ngưỡng cố định** như “thêm tính năng chỉ được sửa tối đa hai file”. Một thay đổi có yêu cầu thực sự ở API, dữ liệu, giao diện và test có thể cần nhiều file; quan trọng là **mỗi file có lý do rõ**.

### 8.3. Ghi kết quả bằng một bảng

| Tiêu chí | Thiết kế nhiều tầng ban đầu | Sau tinh giản | Khi thêm biến thể thật |
| --- | --- | --- | --- |
| Nơi tính phí STANDARD | StandardFeeRule | StandardShippingFeePolicy | Giữ một chính sách STANDARD |
| Cách chọn loại | Registry với một mode | Chưa cần chọn | `switch` hoặc registry có lý do |
| Trường dữ liệu chưa sử dụng | Có trong `FeeContext` | Không | Chỉ thêm dữ liệu đã có yêu cầu |
| Test biên | Cần test trực tiếp rule/hợp đồng | Test policy trực tiếp | Hồi quy STANDARD + test EXPRESS |
| Nơi có thể đổi chính sách | Một nơi (dù nhiều tầng) | Một nơi | Mỗi policy một nơi |
| Chi phí hiểu luồng | Có nhiều đường chuyển tiếp | Ít hơn | Tăng vừa phải vì có nhu cầu thật |

Bảng trên mô tả **ví dụ bài học**, không phải số đo của một repository thực. Trong hệ thống của bạn, cần điền các quan sát và kết quả test có thật.

## 9. Kiểm chứng qua ngữ cảnh, test và lịch sử thay đổi

### 9.1. Từ mã nguồn: trách nhiệm nằm ở đâu?

Đọc **caller, policy, factory và dữ liệu đầu vào**:

1. Có bao nhiêu implementation thực sự tồn tại và được dùng?
2. Interface có phải ranh giới domain–infrastructure hoặc public API được cam kết không?
3. Các trường trong context có được những policy hiện tại sử dụng không?
4. Registry có bổ sung quyết định hợp lệ, vòng đời hoặc khả năng thay thế thật không?
5. Một biến thể mới có thể được đặt cạnh policy hiện tại hay phải đi qua nhiều lớp trung gian vô nghĩa?
6. Một quy tắc có bị nhân bản trong controller, hóa đơn, email hoặc báo cáo không?
7. Có code nạp động, cấu hình ngoài repository, plugin hoặc reflection dựa trên tên class đang bị xóa không?

**Đặc biệt:** lớp có một implementation và vài dòng **không tự động là Speculative Generality**. Nếu interface là cổng tích hợp để domain không phụ thuộc SDK thanh toán, giữ nó có thể là lựa chọn tốt ngay bây giờ.

### 9.2. Từ test: bảo toàn và thay đổi có chủ đích

Khi loại phần tổng quát, test cần phân biệt:

- **Refactoring:** hành vi của STANDARD hiện tại không đổi với đầu vào hợp lệ và trường hợp lỗi.
- **Tính năng mới:** EXPRESS có hợp đồng mới, được test riêng.
- **Thay đổi nghiệp vụ:** đổi ngưỡng STANDARD là thay đổi expected value được phê duyệt, không phải tác dụng phụ của việc xóa registry.
- **Tương thích:** các consumer, dữ liệu đã chốt và cách cấu hình được hỗ trợ còn hoạt động.

Test coverage cao không đủ chứng minh thiết kế dễ mở rộng; nó chỉ phản ánh các đường mã đã chạy. Với một yêu cầu mới, cần cả **test hồi quy** và **test chấp nhận** cho nghiệp vụ mới.

### 9.3. Từ lịch sử thay đổi

Đọc các commit/PR liên quan và tìm bằng chứng:

- Vì sao interface/registry ban đầu được thêm? Có requirement được triển khai không?
- Các biến thể tương lai được dự đoán đã từng xuất hiện chưa?
- Khi thêm một lựa chọn trước đây, nhóm phải sửa bao nhiêu điểm đăng ký/enum/factory?
- Có bug do một policy bị sao chép hoặc một cấu hình bị bỏ sót không?
- Có nhiều lần thay đổi vì một quy tắc nhưng phải chỉnh nhiều nơi không liên quan?
- Một abstraction được coi là thừa hiện có đang giữ **hợp đồng bên ngoài** nào không?

Lịch sử ít hoặc các commit bị squash có thể không trả lời được mọi câu hỏi. **Không suy từ “chưa thấy biến thể” ra “sẽ không bao giờ có biến thể”.** Kết luận đúng hơn là: trong phạm vi và bằng chứng hiện tại, phần tổng quát ấy **chưa có lợi ích đủ rõ**.

### 9.4. Các chỉ số hỗ trợ quyết định

| Tín hiệu | Có thể gợi ý | Không chứng minh |
| --- | --- | --- |
| Số interface và implementation thực sự | Có thể có tầng dự phòng ít dùng | Một implementation không đồng nghĩa interface vô ích |
| Số tham số/context field chưa dùng | Dữ liệu và khả năng dự phòng gây chi phí | Một trường ít dùng vẫn có thể cần cho hợp đồng |
| Số tầng chuyển tiếp một lời gọi | Khó điều hướng hoặc Middle Man/Lazy Class | Adapter/port đôi khi chuyển tiếp có chủ đích |
| Tần suất sửa policy và registry cùng nhau | Mỗi thay đổi có thể đòi cập nhật nhiều nơi | Các tầng hợp lệ có thể cùng thay đổi do một hợp đồng |
| Số nơi chứa cùng quyết định phí | Nguy cơ Duplicate Code/Shotgun Surgery | Phải xác nhận cùng chính sách và thời điểm |
| LOC/cyclomatic/cognitive complexity | Tín hiệu cần đọc và test thêm | Không tự đo đúng nơi sở hữu trách nhiệm |
| Số test phải dựng context giả | Có thể phản ánh API quá rộng | Một số test use case cần toàn bộ context hợp lệ |
| Thời gian/chi phí thêm biến thể qua diễn tập | Bằng chứng thực nghiệm về khả năng tiến hóa | Phụ thuộc kỹ năng nhóm, dữ liệu và độ khó yêu cầu |

Không dùng chỉ số để tự động quyết định “bỏ hết interface” hoặc “phải có Strategy khi thêm biến thể thứ hai”.

## 10. Ranh giới nào nên giữ từ đầu?

Loại tổng quát thừa **không đồng nghĩa xóa mọi abstraction**. Một số ranh giới có **giá trị hiện tại** ngay cả khi chưa có biến thể.

### 10.1. Value object bảo vệ ngữ nghĩa và bất biến

Một kiểu `Money` có thể bảo vệ đơn vị tiền, phép cộng khác tiền tệ và điều kiện hợp lệ. Một `OrderId` tách khỏi `CustomerId` có thể chặn truyền nhầm. Không nên xóa chúng vì “chưa có biến thể thứ hai”: **giá trị nằm ở an toàn kiểu hiện tại**, không phải tương lai.

### 10.2. Port/adapter ngăn phụ thuộc sai chiều

Một interface như `PaymentGateway` có thể giúp domain không biết SDK của nhà cung cấp thanh toán. Một implementation có thể đủ để chứng minh **vai trò kiến trúc hiện tại**.

Cần phân biệt **điểm mở rộng được dựng vì nhu cầu thay thế giả định** với **ranh giới cô lập phụ thuộc đang cần ngay lúc này**.

### 10.3. Hợp đồng công khai hoặc plugin đã phát hành

Nếu hệ thống đã cho consumer ngoài dùng một interface/registry, xóa nó có thể là **thay đổi hợp đồng**, không còn là refactoring cục bộ.

Cần kiểm tra API, phiên bản thư viện, phản chiếu, DI, SPI/ServiceLoader, tên class trong cấu hình và khả năng tương thích trước khi gỡ.

### 10.4. Dữ liệu lịch sử và phiên bản chính sách

Một policy đơn giản có thể thay đổi, nhưng hóa đơn đã phát hành cần giữ **kết quả giao dịch đã chốt**. Không nên “tinh giản” bằng cách cho mọi màn hình gọi lại chính sách hiện tại. Đây là một **bất biến nghiệp vụ**, không phải tính tổng quát thừa.

### 10.5. Test bảo vệ hành vi cũ

Bỏ framework không có nghĩa bỏ bộ test có giá trị. Test mô tả ngưỡng phí, đầu vào không hợp lệ và kết quả đã chốt vẫn là **tài sản để mở rộng về sau**.

## 11. Những kỹ thuật refactoring phù hợp

| Điều tra cho thấy | Kỹ thuật cân nhắc | Kiểm chứng sau thay đổi |
| --- | --- | --- |
| Class chỉ chuyển tiếp, không có hợp đồng riêng | **Inline Class / Remove Middle Man** | Caller rõ hơn, không mất boundary/runtime behavior |
| Method chỉ bọc một lời gọi mà không thêm ý định | **Inline Method** | Không phá API công khai, test và điều hướng rõ |
| Tầng kế thừa cho biến thể chưa xuất hiện | **Collapse Hierarchy** | Không có subtype contract/annotation/serialization còn cần |
| Tham số hoặc field chỉ dành cho tính năng chưa dùng | **Remove Parameter / Remove Field** | Caller, dữ liệu và tương thích được kiểm tra |
| Registry/map cho đúng một implementation nội bộ | **Đơn giản hóa lựa chọn**, dùng implementation trực tiếp | Chính sách vẫn có một nơi sở hữu, cấu hình/DI không bị phá |
| Logic một policy bị nhân bản sau khi xóa tầng chung | **Extract Method / Extract Class / tạo policy chung có nghĩa** | Giảm bản sao của **cùng quy tắc nghiệp vụ** |
| Biến thể thật có vòng đời và thuật toán độc lập | **Extract Interface / Introduce Strategy** khi đủ nhu cầu | Thêm biến thể mới không làm sai biến thể cũ |
| Phần tổng quát thực sự bảo vệ hợp đồng và phụ thuộc | **Giữ nguyên**, làm rõ lý do | Bằng chứng vai trò được ghi nhận, test contract phù hợp |

**Không nên trộn nhiều mục tiêu**: nếu đang bỏ registry, giữ nguyên chính sách phí. Nếu đang thêm EXPRESS, viết test cho thay đổi hành vi mới. Nếu đang đổi ngưỡng phí, cập nhật đặc tả và test của nghiệp vụ một cách riêng biệt.

## 12. Tránh hồi quy khi mở rộng lần thứ hai

Một nguy cơ thực tế là bản đơn giản hóa mới khiến người phát triển vô tình thêm tính năng bằng cách **sao chép logic** ra từng caller. Khi đó việc gỡ tổng quát thừa sẽ dẫn tới **Duplicate Code** và có thể **Shotgun Surgery**.

Ví dụ không nên để checkout, email và hóa đơn tự triển khai công thức:

```java
// Checkout:
long fee = total >= 500_000L ? 0L : 30_000L;

// Email:
long fee = total >= 500_000L ? 0L : 30_000L;

// Invoice:
long fee = total >= 500_000L ? 0L : 30_000L;
```

Dù bỏ registry thừa, **quy tắc phải còn một nơi chịu trách nhiệm**. Các thành phần tiêu thụ một đơn đã chốt nên dùng **phí đã lưu** khi nghiệp vụ yêu cầu, không tự tính lại theo chính sách mới.

Một khi EXPRESS xuất hiện, hãy hỏi:

- Loại dịch vụ giao hàng được chọn tại tầng nào?
- Tầng nào sở hữu cách **tính** phí?
- Phí được **chốt** lúc nào và các thành phần khác lấy nó từ đâu?
- Những nơi nào cần biết có thêm EXPRESS vì trách nhiệm thật, thay vì chỉ vì lựa chọn bị lan truyền qua nhiều hàm?
- Một lần thêm phương thức mới có buộc sửa nhiều bảng điều kiện và chuỗi literal ở các tầng không liên quan không?

Đây là cách kiểm chứng **khả năng mở rộng về mặt thiết kế**, không chỉ khả năng chạy đúng một hàm đơn lẻ.

## 13. Khi nào kết luận có thể mở rộng lại là đáng tin?

Một kết luận tốt cần nêu **bằng chứng, giới hạn và chi phí còn lại**.

### Tiêu chí có thể chấp nhận

- **Hành vi cũ có test**: dưới/đúng/trên ngưỡng, đầu vào lỗi và tình huống tích hợp quan trọng.
- **Hành vi mới có hợp đồng rõ**: EXPRESS dùng phí 60.000đ cố định theo ví dụ.
- **Nơi sở hữu chính sách rõ**: không nhân bản công thức trong các caller.
- **Phạm vi thay đổi có lý do**: logic phí tập trung; các tầng đổi vì API/dữ liệu/test hợp lệ được ghi nhận riêng.
- **Rủi ro tương thích được kiểm tra**: consumer, cấu hình, dữ liệu lịch sử và serialization được khảo sát nếu liên quan.
- **Abstraction mới có mục đích**: chỉ tạo interface/strategy khi thực sự cần thêm biến thể, hoán đổi hoặc ranh giới.
- **Không tăng độ khó hiểu vô lý**: người phát triển có thể lần theo yêu cầu từ caller tới nơi ra quyết định.

Không bắt buộc mỗi tiêu chí đều được “đo bằng một con số”. Chất lượng của quyết định nằm ở **lý do và cách kiểm chứng**.

### Tiêu chí nên xem lại thiết kế

- Thêm EXPRESS làm phải sửa cùng điều kiện ở checkout, hóa đơn và email.
- Chỉ thêm một biến thể mà phải cập nhật hàng loạt factory, registry, mapping và flag không có giá trị riêng.
- Caller không biết chính sách nào đang được áp dụng hoặc dùng cấu hình khác nhau ngoài ý muốn.
- Test nghiệp vụ không thể chạy nếu không dựng toàn bộ database/HTTP cho một phép tính thuần.
- Xóa ranh giới làm domain phụ thuộc SDK hoặc dữ liệu ngoài vốn đã được tách đúng trước đó.
- Việc thêm một phiên bản phí mới khiến kết quả hóa đơn lịch sử thay đổi bất ngờ.

Nếu những hiện tượng này xuất hiện, cần chẩn đoán **nguyên nhân**, không tự động quay lại toàn bộ framework tổng quát ban đầu.

## 14. Ghi hồ sơ quyết định và điều kiện xem lại

Một bản ghi ngắn giúp tránh hai cực đoan “xóa sạch vì YAGNI” và “giữ mọi abstraction để phòng tương lai”.

```text
Ứng viên:
  FeeRuleEngine + FeeContext + FeeRule cho một policy STANDARD.

Nghi vấn:
  Tổng quát hóa sớm; registry chỉ có một mode,
  các trường region/tier/holiday chưa có hành vi thực.

Ngữ cảnh:
  Tính phí STANDARD đã được xác nhận.
  Chưa có nhu cầu plugin, cấu hình động hoặc API ngoài.

Bằng chứng từ mã/caller:
  Một implementation đang dùng.
  Quy tắc thực tế tập trung tại StandardFeeRule.
  Cần kiểm tra DI, reflection, cấu hình và public contract trước khi xóa.

Bằng chứng từ test:
  Bảo vệ đầu vào âm, dưới/đúng/trên ngưỡng.
  Kiểm chứng các luồng báo giá, lưu phí và đọc giao dịch đã chốt.

Refactor dự kiến:
  Tạo StandardShippingFeePolicy cụ thể.
  Loại registry/context/enum không còn mang giá trị.
  Không đổi ngưỡng hay cách tính.

Kịch bản mở rộng kiểm chứng:
  Thêm EXPRESS với phí cố định 60.000đ.
  Giữ test STANDARD và bổ sung test EXPRESS.
  Xác nhận kết quả chốt của đơn hàng không đổi.

Bằng chứng phản bác:
  Nếu registry là public SPI hoặc có consumer/plugin thật,
  cần kế hoạch tương thích thay vì xóa trực tiếp.

Kết luận:
  ĐỀ XUẤT TINH GIẢN / GIỮ / CHƯA ĐỦ BẰNG CHỨNG
  (điền sau khi khảo sát thực tế)

Điều kiện xem lại:
  Nhu cầu thêm nhiều policy độc lập, cấu hình động
  hoặc hợp đồng phân phối plugin được xác nhận.
```

Các kết quả trên **chỉ là mẫu phân tích**, không phải bằng chứng đã kiểm thử trong repository. Trong pull request thực, ghi rõ các test đã chạy, phạm vi khảo sát và những điểm chưa biết.

## 15. Những sai lầm thường gặp

1. **“YAGNI nghĩa là bỏ hết interface.”** Interface có thể là boundary cần thiết ngay cả khi chỉ có một implementation.
2. **“Có thể mở rộng tức là phải có registry từ ngày đầu.”** Một policy nhỏ, rõ trách nhiệm và có test cũng có thể rất dễ mở rộng sau này.
3. **“Xóa càng nhiều lớp thì càng tốt.”** Nếu làm domain phụ thuộc hạ tầng hoặc nhân bản chính sách, thiết kế có thể tệ hơn.
4. **“Muốn chứng minh dễ mở rộng thì phải dựng đủ mọi biến thể giả định.”** Việc dựng nhiều nhánh speculative lại chính là dạng vấn đề cần tránh.
5. **“Thêm EXPRESS phải không sửa bất kỳ mã cũ nào.”** Một điểm chọn hoặc hợp đồng có thể cần thay đổi hợp lệ; quan trọng là phạm vi và rủi ro.
6. **“Test xanh sau khi đổi code là đủ.”** Cần test hồi quy của STANDARD, test tính năng mới và test ranh giới dữ liệu/tích hợp thích hợp.
7. **“Hai policy giống công thức hôm nay thì nên gộp thành một.”** Nếu có vòng đời và lý do thay đổi khác nhau, gộp chính sách có thể tạo phụ thuộc giả.
8. **“Tạo Map/Strategy cho hai lựa chọn chắc chắn dễ bảo trì hơn switch.”** Phải cân nhắc tính ổn định, số lượng biến thể và chi phí cấu hình.
9. **“Xóa interface nội bộ không thể phá gì.”** Có thể còn reflection, DI, SPI, plugin, serialization hoặc consumer ngoài; phải kiểm chứng phạm vi.
10. **“Coverage cao chứng minh khả năng mở rộng.”** Coverage phản ánh thực thi test; khả năng thay đổi cần thêm bằng chứng từ caller, thiết kế và thử kịch bản.
11. **“Đổi cấu trúc và đổi chính sách nên làm cùng một lúc.”** Trộn refactoring với thay đổi nghiệp vụ làm khó xác định nguyên nhân hồi quy.
12. **“Ít thay đổi trong lịch sử là bằng chứng abstraction vô ích.”** Một boundary ổn định có thể chính là giá trị thiết kế đáng giữ.

## 16. Bài tập vận dụng

### Tình huống A — Hệ thống xuất báo cáo chỉ có PDF

Một nhóm tạo `ReportPlugin`, `ReportPluginRegistry`, `ReportContext` với hơn mười trường, nhưng ứng dụng hiện chỉ hỗ trợ PDF. Có đề xuất xóa registry và gọi `PdfReportGenerator` trực tiếp.

**Câu hỏi:**

1. Những hợp đồng nào cần kiểm tra trước khi bỏ registry (DI, plugin, consumer ngoài, file cấu hình)?
2. Nếu sau này thêm CSV theo yêu cầu được xác nhận, bạn sẽ đánh giá khả năng mở rộng lại như thế nào?
3. Khi nào chỉ cần một điểm chọn có tên, khi nào nên dùng interface/provider?
4. Bằng chứng nào khiến bạn quyết định **giữ** registry ngay ở hiện tại?

**Gợi ý:** “một implementation” chưa đủ kết luận; phân biệt registry speculative với một cơ chế plugin đã được hỗ trợ thật.

### Tình huống B — Phí vận chuyển có kịch bản mới

Hệ thống đã tinh giản từ `FeeRuleEngine` sang `StandardShippingFeePolicy`. Yêu cầu mới: giao nhanh có phí 60.000đ và không miễn phí theo ngưỡng tiêu chuẩn.

**Câu hỏi:**

1. Viết bảng test giữ hành vi STANDARD và bổ sung EXPRESS.
2. Chỉ ra lớp/method phải đổi nếu dùng một `switch`; khi nào `Strategy` đáng dùng?
3. Vì sao checkout và hóa đơn **không nên tự tính lại công thức phí**?
4. Nếu thêm EXPRESS làm đổi phí của đơn STANDARD cũ, đó là loại lỗi gì?
5. Bạn sẽ ghi phạm vi thay đổi nào là hợp lệ, phạm vi nào cho thấy Shotgun Surgery?

### Tình huống C — Chính sách xác thực chỉ có một quy tắc

Một API có interface `ValidationStrategy` với một implementation, nhưng interface đang bảo vệ domain khỏi một thư viện validation của bên thứ ba.

**Câu hỏi:**

1. Đây có chắc là tổng quát hóa sớm không?
2. Điều gì xảy ra nếu cho mọi entity gọi SDK bên ngoài trực tiếp?
3. Nếu thư viện đổi API, phạm vi thay đổi trước và sau sẽ ra sao?
4. Test và tài liệu hợp đồng nào chứng minh ranh giới có giá trị hiện tại?

**Gợi ý:** **một implementation không có nghĩa một interface thừa** nếu nó bảo vệ một phụ thuộc đang tồn tại.

### Tình huống D — Thêm biến thể khiến context phình to

Một `PricingContext` ban đầu có năm trường dự phòng. Sau khi tinh giản, nhóm thêm biến thể tính giá theo vùng, rồi đề xuất khôi phục context với mười lăm trường tùy chọn “để tương lai dễ mở rộng”.

**Câu hỏi:**

1. Biến thể mới thực sự cần những dữ liệu nào?
2. Có thể tạo value object như `ShippingRegion` và policy phù hợp thay cho context đa dụng không?
3. Những trường nào thuộc hợp đồng của tất cả policy, trường nào chỉ thuộc một biến thể?
4. Test nào sẽ phát hiện việc truyền cấu hình sai hoặc bỏ qua một bất biến?
5. Điểm dừng của việc tổng quát hóa là gì khi đã đáp ứng biến thể hiện tại?

### Bài tập tổng hợp — Hồ sơ kiểm chứng khả năng mở rộng lại

Hãy chọn một cấu trúc đang có nhiều interface, registry hoặc tham số tùy chọn nhưng chưa có nhiều biến thể được xác nhận. Lập bảng:

| Câu hỏi | Bằng chứng cần thu thập |
| --- | --- |
| Vấn đề hiện tại là gì? | Caller, nơi quyết định quy tắc, chi phí điều hướng |
| Phần nào có giá trị thật? | Boundary, hợp đồng công khai, bất biến, nhu cầu thay thế |
| Phần nào chỉ dự phòng? | Option, mode, context field, factory chưa được sử dụng |
| Hành vi cần bảo vệ? | Test đầu vào biên, lỗi, tác dụng phụ và dữ liệu lịch sử |
| Một kịch bản mở rộng có cơ sở? | Yêu cầu cụ thể, owner, điều kiện chấp nhận |
| Phạm vi sửa khi mở rộng? | Điểm sở hữu chính sách, API/DB/UI/test đổi vì lý do gì |
| Rủi ro còn lại? | Coupling, compatibility, test chưa có, consumer ngoài |
| Khi nào tạo abstraction trở lại? | Có nhiều hành vi độc lập hoặc ranh giới được chứng minh |

Cuối cùng đưa ra một kết luận **GIỮ / TINH GIẢN / CẦN THÊM BẰNG CHỨNG** kèm lý do. Có thể tinh giản hôm nay và **tạo abstraction tốt hơn sau này** khi bài toán thật rõ hơn; đó không phải thừa nhận thất bại mà là thiết kế tiến hóa có kiểm soát.

## Ghi nhớ

**Loại bỏ tổng quát hóa sớm không đồng nghĩa từ bỏ khả năng mở rộng.** Điều cần giữ là **một nơi sở hữu quy tắc, trách nhiệm rõ, hợp đồng được kiểm chứng và test bảo vệ hành vi**. Khi biến thể thật xuất hiện, hãy thử một kịch bản thay đổi cụ thể: thêm chức năng mới có tập trung không, hành vi cũ có nguyên vẹn không, có cần abstraction mới không và chi phí có xứng đáng không. Dùng ngữ cảnh, test, lịch sử và chỉ số để lựa chọn **tinh giản, mở rộng trở lại hoặc giữ ranh giới có giá trị**, thay vì tạo framework dự phòng hay xóa mọi interface một cách máy móc.
