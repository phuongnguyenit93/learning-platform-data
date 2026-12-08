# Kiểm chứng trường hợp mặc định, dữ liệu không hợp lệ và thứ tự đánh giá

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **Repeated Conditionals (điều kiện lặp lại)** là tín hiệu một quyết định nghiệp vụ có thể bị cài đặt ở nhiều nơi, nhưng **không phải mọi nhánh `if` hoặc `switch` giống nhau đều cần hợp nhất**.
- Phân biệt ba loại tình huống quan trọng trước khi refactor: **trường hợp mặc định hợp lệ**, **dữ liệu không hợp lệ hoặc chưa biết**, và **nhánh có thứ tự ưu tiên**.
- Thiết kế **bảng quyết định**, xác định trường hợp chồng lấn và kiểm tra **short-circuit, thứ tự kiểm tra tiền điều kiện, ngoại lệ và tác dụng phụ**.
- Áp dụng các kỹ thuật như **Extract Method, Decompose Conditional, Replace Magic String with Enum, Move Method, Introduce Policy, Replace Conditional with Polymorphism** theo trách nhiệm và bằng chứng thực tế.
- Viết test JUnit bảo vệ đường đi bình thường, dữ liệu biên, fallback và những điều kiện có thể đồng thời đúng.
- Đọc caller, lịch sử sửa lỗi và chỉ số để giảm **Duplicate Code, Long Method, Large Class, Feature Envy và Shotgun Surgery** mà không thay đổi hành vi máy móc.

## 1. Điều kiện lặp lại đáng nghi ở điểm nào?

Một đoạn điều kiện có thể xuất hiện trong controller, service, nơi tạo báo cáo, email hoặc nhiều luồng xử lý:

```java
if (order.fraudHold()) {
    return "HOLD";
}
if (!order.paymentConfirmed()) {
    return "WAITING_PAYMENT";
}
if ("EXPRESS".equals(order.shippingMode())) {
    return "EXPRESS";
}
return "STANDARD";
```

Nếu **cùng một quyết định** về cách xử lý đơn được lặp ở nhiều nơi, thay đổi quy tắc có thể buộc nhóm nhớ cập nhật tất cả bản sao. Một nơi được cập nhật, nơi khác bị bỏ sót tạo ra kết quả mâu thuẫn.

Đây là một dạng **Repeated Conditionals**: nhiều biểu thức điều kiện tương tự hoặc cùng cây nhánh được viết lặp. Nó thường liên quan đến **Duplicate Code ở mức tri thức nghiệp vụ** và có thể dẫn đến **Shotgun Surgery**.

Tuy nhiên, trước khi chọn một hàm dùng chung, phải trả lời:

1. Các nhánh có diễn đạt **cùng một quy tắc** hay chỉ tình cờ có cùng điều kiện?
2. Có phải **nhánh đầu tiên đúng sẽ thắng** không?
3. **`else` hoặc nhánh cuối** đang đại diện một trường hợp nghiệp vụ hợp lệ hay đang vô tình nhận cả dữ liệu sai?
4. Dữ liệu thiếu, lỗi định dạng, mã lạ hoặc trạng thái chưa được hỗ trợ phải xử lý thế nào?
5. Các phép kiểm tra có tác dụng phụ, đọc đồng hồ, database hoặc đối tác ngoài khiến **thứ tự đánh giá** quan trọng không?

**Quy tắc cốt lõi:** đừng gom điều kiện bằng cách chỉ nhìn các nhánh giống chữ; hãy xác nhận **hợp đồng đầu vào, thứ tự ưu tiên, hành vi khi không khớp và nơi sở hữu quyết định**.

## 2. Ba chiều phải kiểm chứng trước khi thay đổi cấu trúc

### 2.1. Trường hợp mặc định (*default/fallback*)

Một nhánh mặc định có thể là:

- Một **trường hợp hợp lệ**: đơn đã thanh toán, giao tiêu chuẩn và không được miễn phí → `PAID_STANDARD`.
- Một **chính sách thay thế có chủ đích**: khi dịch vụ phụ trợ tạm lỗi, dùng một nhà cung cấp dự phòng đã được phê duyệt.
- Một **cách che lỗi**: bất kỳ chuỗi phương thức giao hàng không nhận diện được đều bị coi là `STANDARD`.
- Một **đường phòng vệ**: fail fast vì dữ liệu lạ hoặc trạng thái không nên xảy ra.

Bốn ý nghĩa này **khác nhau**. Chuyển một chuỗi `if/else` sang `switch` hoặc Strategy mà không kiểm tra default có thể làm thay đổi hợp đồng.

### 2.2. Dữ liệu không hợp lệ (*invalid/unknown input*)

Các ví dụ gồm:

- `null`, chuỗi trống hoặc chỉ có khoảng trắng.
- Mã giao hàng `"DRONE"` chưa được hỗ trợ.
- Tổng tiền âm, vượt giới hạn, sai đơn vị.
- Tổ hợp dữ liệu mâu thuẫn, chẳng hạn trạng thái đã giao nhưng chưa từng xác nhận.
- Giá trị mới do đối tác gửi mà phiên bản ứng dụng chưa nhận diện.

Dữ liệu **không hợp lệ theo hợp đồng** và dữ liệu **hợp lệ nhưng chưa được phiên bản hiện tại hỗ trợ** đôi khi cần chính sách khác nhau. Ví dụ một hệ thống tích hợp có thể lưu giá trị lạ để xử lý về sau, trong khi hệ thống thanh toán phải từ chối thực thi.

Không có một cách fallback chung an toàn cho mọi bài toán.

### 2.3. Thứ tự đánh giá (*evaluation/branch precedence*)

Khi nhiều điều kiện cùng đúng, điều kiện được kiểm tra **trước** quyết định kết quả trong một chuỗi `if/else if` hoặc các nhánh `if` kết thúc bằng `return`.

Ví dụ:

- Đơn đang bị giữ vì nghi ngờ gian lận, đồng thời đã thanh toán và chọn giao nhanh.
- Nếu điều kiện **giữ đơn** có ưu tiên cao nhất thì kết quả phải là `HOLD`.
- Nếu đổi vị trí nhánh giao nhanh lên trước, đơn có thể được đưa vào hàng giao nhanh dù phải giữ.

Ngoài ưu tiên nghiệp vụ, Java còn có **short-circuit**: toán tử `&&` và `||` có thể bỏ qua vế sau. Việc đảo biểu thức có thể tạo `NullPointerException`, gọi dịch vụ ngoài nhiều lần hoặc thay đổi tác dụng phụ.

## 3. Ví dụ xuyên suốt: phân loại tuyến xử lý đơn hàng

Giả sử một hệ thống thương mại có một **quy tắc phân loại tuyến thực hiện đơn** (*fulfillment route*) theo các dữ liệu:

- Phương thức giao: `STANDARD`, `EXPRESS` hoặc `PICKUP`.
- Cờ giữ đơn vì nghi ngờ gian lận: `fraudHold`.
- Thanh toán đã được xác nhận hay chưa: `paymentConfirmed`.
- Tổng tiền đủ điều kiện theo VND: `eligibleSubtotalVnd`.

Chính sách minh họa:

1. Dữ liệu đầu vào phải hợp lệ trước khi hệ thống ra quyết định.
2. Nếu đơn bị giữ vì gian lận → `HOLD`, **bất kể trạng thái khác**.
3. Nếu không bị giữ nhưng chưa xác nhận thanh toán → `WAITING_PAYMENT`.
4. Nếu đã thanh toán và chọn nhận tại cửa hàng → `PICKUP`.
5. Nếu đã thanh toán và chọn giao nhanh → `EXPRESS`.
6. Nếu đã thanh toán và chọn giao tiêu chuẩn với tổng đủ điều kiện **từ 500.000đ** → `FREE_STANDARD`.
7. Các đơn tiêu chuẩn đã thanh toán **dưới ngưỡng** → `PAID_STANDARD`.

Đây là **đặc tả minh họa**, không phải quy trình bắt buộc cho mọi hệ thống bán hàng. Trong thực tế, thanh toán khi nhận hàng, giao một phần, vận chuyển miễn phí, kiểm soát gian lận hoặc khách lấy hàng tại cửa hàng có thể có quy tắc khác. Phải sử dụng đặc tả được chủ sở hữu nghiệp vụ xác nhận.

### 3.1. Hai nơi đang sao chép cùng điều kiện

Một thành phần chọn tuyến xử lý:

```java
final class DispatchPlanner {
    String routeCode(
            String shippingMode,
            boolean fraudHold,
            boolean paymentConfirmed,
            long eligibleSubtotalVnd
    ) {
        if (fraudHold) return "HOLD";
        if (!paymentConfirmed) return "WAITING_PAYMENT";
        if ("PICKUP".equals(shippingMode)) return "PICKUP";
        if ("EXPRESS".equals(shippingMode)) return "EXPRESS";
        if (eligibleSubtotalVnd >= 500_000L) return "FREE_STANDARD";
        return "PAID_STANDARD";
    }
}
```

Một thành phần tạo nhãn cho giao diện hoặc email:

```java
final class FulfillmentLabeler {
    String label(
            String shippingMode,
            boolean fraudHold,
            boolean paymentConfirmed,
            long eligibleSubtotalVnd
    ) {
        if (fraudHold) return "Đang giữ để kiểm tra";
        if (!paymentConfirmed) return "Chờ xác nhận thanh toán";
        if ("PICKUP".equals(shippingMode)) return "Nhận tại cửa hàng";
        if ("EXPRESS".equals(shippingMode)) return "Giao nhanh";
        if (eligibleSubtotalVnd >= 500_000L) {
            return "Giao tiêu chuẩn miễn phí";
        }
        return "Giao tiêu chuẩn có phí";
    }
}
```

Các phương thức thực hiện **hai hành động khác nhau** (chọn mã tuyến và tạo nhãn), nhưng đều tự xác định **cùng một loại kết quả nghiệp vụ** bằng các điều kiện lặp.

Nếu chính sách đổi, ví dụ “đơn gian lận đã xác nhận vẫn luôn phải giữ”, nhóm phải bảo đảm hai nơi nhất quán. Một nơi có thể vô tình đổi thứ tự nhánh hoặc quên trường hợp mới.

**Nhưng còn lỗi ẩn:** mã hiện tại không kiểm tra `shippingMode` và `eligibleSubtotalVnd` trước khi phân loại. Mã lạ, chuỗi trống hoặc tổng âm đều có thể rơi vào nhánh mặc định. Đặc biệt, `fraudHold=true` có thể bỏ qua toàn bộ kiểm tra khác.

Đây là lúc cần phân biệt **refactoring giữ hành vi hiện có** với **sửa lỗi xác thực theo yêu cầu được xác nhận**.

## 4. Bảng quyết định: đặt ưu tiên và default thành dữ liệu có thể kiểm tra

Không nên tranh luận “nhánh nào nhìn dễ đọc hơn” khi chưa có bảng trường hợp.

| Dữ liệu hợp lệ? | fraudHold | Đã thanh toán? | Phương thức | Tổng đủ điều kiện | Tuyến mong đợi |
| --- | --- | --- | --- | --- | --- |
| Không | Bất kỳ | Bất kỳ | Thiếu hoặc không hỗ trợ | Bất kỳ | **Từ chối hoặc xử lý dữ liệu sai theo hợp đồng**, không tự đưa vào tuyến |
| Không | Bất kỳ | Bất kỳ | Bất kỳ | Âm | **Từ chối dữ liệu sai theo hợp đồng** |
| Có | Có | Có hoặc không | Bất kỳ hợp lệ | Bất kỳ hợp lệ | `HOLD` |
| Có | Không | Không | Bất kỳ hợp lệ | Bất kỳ hợp lệ | `WAITING_PAYMENT` |
| Có | Không | Có | `PICKUP` | Bất kỳ hợp lệ | `PICKUP` |
| Có | Không | Có | `EXPRESS` | Bất kỳ hợp lệ | `EXPRESS` |
| Có | Không | Có | `STANDARD` | Từ 500.000đ | `FREE_STANDARD` |
| Có | Không | Có | `STANDARD` | Dưới 500.000đ | `PAID_STANDARD` |

**Cách đọc quan trọng:** hàng `HOLD` có ưu tiên cao nhất **trong miền dữ liệu hợp lệ**. Không có nghĩa là một input thiếu phương thức giao vẫn được chấp nhận chỉ vì cờ giữ đơn là `true`.

Bảng cũng cho thấy hai trường hợp rất khác nhau:

- `PAID_STANDARD` là **một kết quả nghiệp vụ hợp lệ** của phương thức `STANDARD` dưới ngưỡng.
- `shippingMode="DRONE"` là **giá trị không được hỗ trợ** theo đặc tả hiện tại, không phải một phiên bản khác của `STANDARD`.

### 4.1. Bảng chồng lấn ưu tiên

| Tình huống đồng thời đúng | Nhánh phải thắng theo giả định | Lỗi nếu đảo thứ tự |
| --- | --- | --- |
| `fraudHold=true`, `paymentConfirmed=false` | `HOLD` | Có thể chuyển thành chờ thanh toán, bỏ mất cảnh báo giữ |
| `fraudHold=true`, `paymentConfirmed=true`, `EXPRESS` | `HOLD` | Có thể đưa đơn vào luồng giao nhanh |
| `paymentConfirmed=false`, `PICKUP` | `WAITING_PAYMENT` | Có thể cho nhận hàng khi chưa thanh toán |
| `paymentConfirmed=true`, `EXPRESS`, tổng 900.000đ | `EXPRESS` | Có thể nhầm thành miễn phí giao tiêu chuẩn |
| `paymentConfirmed=true`, `STANDARD`, tổng đúng 500.000đ | `FREE_STANDARD` | Sai dấu so sánh `>` / `>=` làm tính phí |

Các trường hợp chồng lấn quan trọng hơn test chỉ có đúng một điều kiện `true`, vì chúng chứng minh **thứ tự ưu tiên** là một phần của hợp đồng.

## 5. Refactoring đúng nơi: tách quyết định nghiệp vụ khỏi hành động

Nếu hai thành phần thực sự chia sẻ **cùng một cách phân loại**, có thể để một policy sở hữu quyết định và mỗi consumer xử lý **kết quả đã được phân loại**.

### 5.1. Bước đầu: dùng enum cho tập lựa chọn hữu hạn

Một enum thể hiện các phương thức đã được ứng dụng hỗ trợ:

```java
import java.util.Locale;

enum ShippingMode {
    STANDARD,
    EXPRESS,
    PICKUP;

    static ShippingMode parse(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing shipping mode");
        }

        String canonical = raw.trim().toUpperCase(Locale.ROOT);
        if (canonical.isEmpty()) {
            throw new IllegalArgumentException("Blank shipping mode");
        }

        return switch (canonical) {
            case "STANDARD" -> STANDARD;
            case "EXPRESS" -> EXPRESS;
            case "PICKUP" -> PICKUP;
            default -> throw new IllegalArgumentException(
                "Unsupported shipping mode: " + raw
            );
        };
    }
}
```

**Lưu ý về tương thích:** ví dụ này chủ động chấp nhận khoảng trắng thừa và chữ thường/chữ hoa bằng cách chuẩn hóa. Nếu hợp đồng cũ **chỉ chấp nhận chuỗi chính xác**, đây là một thay đổi hành vi. Khi refactor hệ thống đang chạy, cần xác nhận và test cách parse hiện hành trước khi bổ sung chuẩn hóa.

Điều tích cực của đoạn trên là **không chuyển giá trị lạ thành `STANDARD`**. Nhánh `default` của quá trình parse chỉ có nhiệm vụ thông báo dữ liệu không được hỗ trợ.

### 5.2. Xác thực dữ liệu trước khi phân loại

```java
record FulfillmentInput(
    ShippingMode mode,
    boolean fraudHold,
    boolean paymentConfirmed,
    long eligibleSubtotalVnd
) {
    FulfillmentInput {
        if (mode == null) {
            throw new IllegalArgumentException("Missing shipping mode");
        }
        if (eligibleSubtotalVnd < 0L) {
            throw new IllegalArgumentException("Negative eligible subtotal");
        }
    }

    static FulfillmentInput fromRaw(
            String shippingMode,
            boolean fraudHold,
            boolean paymentConfirmed,
            long eligibleSubtotalVnd
    ) {
        return new FulfillmentInput(
            ShippingMode.parse(shippingMode),
            fraudHold,
            paymentConfirmed,
            eligibleSubtotalVnd
        );
    }
}
```

Bất biến của input được xác định trước khi policy quyết định nhánh. Không có caller nào cần nhớ rằng “nếu đang giữ vì gian lận thì được phép bỏ qua kiểm tra mode”.

**Tuy nhiên:** nếu hệ thống cũ đã có hành vi cho phép `fraudHold=true` với dữ liệu thiếu, chuyển sang xác thực trước là **thay đổi có thể quan sát được**. Cần làm rõ đó là bug cần sửa hay hợp đồng có chủ đích, thay vì gọi đó là refactoring thuần túy.

### 5.3. Định nghĩa một kết quả nghiệp vụ có tên

```java
enum FulfillmentRoute {
    HOLD,
    WAITING_PAYMENT,
    PICKUP,
    EXPRESS,
    FREE_STANDARD,
    PAID_STANDARD
}
```

Đây là **kết quả của một quyết định**, không nhất thiết là trạng thái lưu trữ của một đơn hàng. Một đơn có thể có trạng thái riêng (đã tạo, đã thanh toán, đang giao), còn route là **cách xử lý được suy ra** từ các điều kiện hiện tại.

### 5.4. Chuyển cây điều kiện về đúng policy

```java
import java.util.Objects;

final class FulfillmentPolicy {
    private static final long FREE_STANDARD_FROM_VND = 500_000L;

    FulfillmentRoute decide(FulfillmentInput input) {
        Objects.requireNonNull(input, "input");

        if (input.fraudHold()) {
            return FulfillmentRoute.HOLD;
        }

        if (!input.paymentConfirmed()) {
            return FulfillmentRoute.WAITING_PAYMENT;
        }

        return switch (input.mode()) {
            case PICKUP -> FulfillmentRoute.PICKUP;
            case EXPRESS -> FulfillmentRoute.EXPRESS;
            case STANDARD -> {
                boolean freeStandard =
                    input.eligibleSubtotalVnd() >= FREE_STANDARD_FROM_VND;

                yield freeStandard
                    ? FulfillmentRoute.FREE_STANDARD
                    : FulfillmentRoute.PAID_STANDARD;
            }
        };
    }
}
```

Trong code trên:

1. Đầu vào đã được kiểm tra về mode và tổng tiền.
2. Điều kiện giữ gian lận được ưu tiên trước trạng thái thanh toán.
3. Thanh toán được kiểm tra trước việc chọn cách giao.
4. Phân nhánh theo mode chỉ còn xử lý **ba giá trị đã biết**.
5. Nhánh miễn phí chỉ có ý nghĩa với **STANDARD**, không áp dụng cho EXPRESS/PICKUP.
6. Ngưỡng miễn phí có **một nơi sở hữu trong chính sách minh họa**.

Cú pháp `switch` expression được minh họa theo Java 17. Vì enum có ba giá trị và cả ba đều được liệt kê, mã không cần một nhánh `default` nuốt giá trị lạ. Nếu sau này thêm một hằng enum mới, code phải được xem lại để quyết định đường xử lý thích hợp.

**Không ngộ nhận:** enum và switch không tự bảo vệ mọi tiền điều kiện. Giá trị `null` hoặc enum nhận từ nguồn ngoài vẫn cần parse/validate theo hợp đồng.

### 5.5. Các consumer xử lý kết quả theo trách nhiệm riêng

Ví dụ chọn queue và tạo nhãn:

```java
final class DispatchQueueSelector {
    String queueFor(FulfillmentRoute route) {
        return switch (route) {
            case HOLD -> "manual-review";
            case WAITING_PAYMENT -> "pending-payment";
            case PICKUP -> "store-pickup";
            case EXPRESS -> "express";
            case FREE_STANDARD, PAID_STANDARD -> "standard";
        };
    }
}

final class FulfillmentMessage {
    String labelFor(FulfillmentRoute route) {
        return switch (route) {
            case HOLD -> "Đang giữ để kiểm tra";
            case WAITING_PAYMENT -> "Chờ xác nhận thanh toán";
            case PICKUP -> "Nhận tại cửa hàng";
            case EXPRESS -> "Giao nhanh";
            case FREE_STANDARD -> "Giao tiêu chuẩn miễn phí";
            case PAID_STANDARD -> "Giao tiêu chuẩn có phí";
        };
    }
}
```

Hai consumer có các nhánh `switch` theo **kết quả đã phân loại**, nhưng **không tự lặp quyết định** về gian lận, thanh toán, phương thức giao và ngưỡng miễn phí.

Đây là điểm quan trọng: **không phải cứ còn hai `switch` là refactoring thất bại**. Chúng thực hiện những trách nhiệm khác nhau (chọn queue và trình bày nhãn). Nếu từng trách nhiệm có lý do thay đổi độc lập, các mapping đó có thể nên tồn tại riêng.

## 6. Sơ đồ trước và sau

```mermaid
flowchart TD
    subgraph Before["Trước: nhiều nơi tự quyết định"]
        A["Dữ liệu thô"] --> B["DispatchPlanner: if/else riêng"]
        A --> C["FulfillmentLabeler: if/else riêng"]
        B --> D["Mã tuyến"]
        C --> E["Nhãn hiển thị"]
    end
    subgraph After["Sau: một nơi phân loại"]
        F["Dữ liệu thô"] --> G["Parse + validate"]
        G --> H["FulfillmentPolicy.decide"]
        H --> I["FulfillmentRoute"]
        I --> J["Queue selector"]
        I --> K["Message presenter"]
    end
```

Sơ đồ thể hiện **nguồn sở hữu quyết định**. Nó không nói rằng mọi service phải dùng cùng cách xử lý lỗi hoặc phải gọi qua một lớp trung gian lớn.

Nếu hai cây điều kiện chỉ **giống cú pháp nhưng đại diện hai chính sách độc lập**, việc dùng chung `FulfillmentPolicy` sẽ tạo phụ thuộc giả. Cần xác nhận trước khi trích.

## 7. Trường hợp mặc định: không được trộn “bình thường” với “không biết”

Nhánh cuối thường là nơi ẩn nhiều thay đổi hành vi nhất.

### 7.1. Default nghiệp vụ hợp lệ

Trong policy trên, kết quả `PAID_STANDARD` là lựa chọn hợp lệ khi:

- Input đã được xác nhận.
- Không bị giữ gian lận.
- Đã xác nhận thanh toán.
- Phương thức giao chính xác là `STANDARD`.
- Tổng đủ điều kiện dưới 500.000đ.

Đây là **đường “còn lại” của một miền đầu vào đã được ràng buộc**, không phải fallback cho mọi dữ liệu tùy ý.

### 7.2. Default che dữ liệu không hợp lệ

Mã đáng nghi:

```java
String routeFor(String rawMode) {
    if ("EXPRESS".equals(rawMode)) {
        return "express";
    }
    if ("PICKUP".equals(rawMode)) {
        return "pickup";
    }
    return "standard";
}
```

Các giá trị `null`, `"DRONE"`, `""` và `"EXPRES"` đều bị gán vào tuyến standard. Nếu dữ liệu này đến từ API thanh toán hoặc vận chuyển, việc **đoán ý định** có thể che lỗi và dẫn đến xử lý sai dịch vụ.

Một cách phù hợp hơn nếu hợp đồng là danh mục đóng:

```java
ShippingMode mode = ShippingMode.parse(rawMode);

return switch (mode) {
    case STANDARD -> "standard";
    case EXPRESS -> "express";
    case PICKUP -> "pickup";
};
```

Đoạn này phân biệt rõ “STANDARD là một giá trị hợp lệ” và “giá trị ngoài danh mục là lỗi”.

### 7.3. Khi fallback cho mã chưa biết lại là yêu cầu hợp lệ

Một hệ thống đọc dữ liệu từ đối tác có thể cần **không làm hỏng toàn bộ pipeline** khi xuất hiện một mã mới. Khi đó, thay vì đồng nhất mã lạ với một giá trị hợp lệ, có thể mô hình hóa:

- `KNOWN_STANDARD`, `KNOWN_EXPRESS`, `KNOWN_PICKUP`.
- Một loại kết quả `UNKNOWN(rawValue)` giữ lại dữ liệu gốc để chẩn đoán.
- Một chính sách riêng quyết định có từ chối, đưa vào hàng chờ kiểm tra, bỏ qua hay hiển thị “Chưa hỗ trợ”.

Đây là lựa chọn **tolerant reader** có chủ đích và phải phù hợp mức độ an toàn của nghiệp vụ. Một pipeline báo cáo có thể tiếp tục xử lý có kiểm soát; một hệ thống giao hàng thật không nên tự chuyển `UNKNOWN` thành `STANDARD` nếu có thể giao sai phương thức.

### 7.4. Thiếu trường khác với sai trường

Có API cho phép **bỏ qua trường phương thức giao** và theo hợp đồng mặc định thành STANDARD. Trong tình huống ấy, cần phân biệt:

- Trường **vắng mặt**: có thể áp dụng giá trị mặc định được tài liệu API quy định.
- Trường có giá trị `null`: tùy hợp đồng, có thể tương đương vắng mặt hoặc là lỗi.
- Trường chứa `"DRONE"` hoặc `"???"`: không được tự xem là vắng mặt.
- Trường trống: phải có quy tắc rõ, không tự suy diễn.

Khi refactoring một API đang tồn tại, những khác biệt này liên quan đến **tính tương thích**, test serialize/deserialize và dữ liệu lịch sử.

## 8. Dữ liệu không hợp lệ: xác thực trước hay sau nhánh ưu tiên?

Giả sử mã cũ xử lý như sau:

```java
String decideLegacy(
        String rawMode,
        boolean fraudHold,
        long subtotalVnd
) {
    if (fraudHold) {
        return "HOLD";
    }
    if (subtotalVnd < 0) {
        throw new IllegalArgumentException("Negative subtotal");
    }
    if ("EXPRESS".equals(rawMode)) {
        return "EXPRESS";
    }
    return "STANDARD";
}
```

Với đầu vào `rawMode=null, fraudHold=true, subtotalVnd=-1`, code trả `HOLD` mà không báo dữ liệu sai.

Nếu bản refactor đưa validation lên trước:

```java
FulfillmentInput input = FulfillmentInput.fromRaw(
    rawMode,
    fraudHold,
    true,
    subtotalVnd
);
return new FulfillmentPolicy().decide(input);
```

thì input đó bị từ chối. Theo đặc tả minh họa ở mục 3, cách mới **có lý do nghiệp vụ**: mọi quyết định cần dựa trên input hợp lệ.

Nhưng **đó không còn là refactoring giữ nguyên hành vi 100%** đối với dữ liệu sai. Cần xác định:

1. Mã cũ chấp nhận input sai là **bug** hay là một chính sách “giữ đơn dù dữ liệu chưa đầy đủ”?
2. Có caller hiện đang dựa vào hành vi đó không?
3. API trả lỗi gì, ở tầng nào và có hậu quả vận hành nào?
4. Phải tách **thay đổi validation** ra khỏi **hợp nhất cây điều kiện** không?
5. Test nào phải là **characterization test** của hành vi cũ, test nào là **acceptance test** cho hợp đồng mới?

### 8.1. Phân biệt hai mục tiêu khi có hành vi cũ đáng nghi

**Refactor an toàn:** ghi nhận hành vi hiện tại, tập trung cây điều kiện về một nơi mà chưa tự thay đổi các trường hợp đã có hợp đồng.

**Sửa lỗi nghiệp vụ:** làm rõ yêu cầu rằng dữ liệu sai phải bị từ chối, cập nhật contract và test; triển khai thay đổi hành vi này như một quyết định riêng.

Có thể triển khai hai mục tiêu trong cùng một kế hoạch có kiểm soát, nhưng không nên mô tả cả hai chỉ là “dọn code” hoặc cho test mới âm thầm thay thế expected result cũ.

### 8.2. Thứ tự xác thực cũng có thể là một phần hợp đồng

Nếu vừa `rawMode` sai vừa `subtotalVnd` âm, parser và validator có thể ném **loại hoặc thông điệp lỗi khác nhau tùy thứ tự**.

Nếu hệ thống có yêu cầu trả *tất cả lỗi đầu vào*, có thể cần kết quả validation tổng hợp, không phải dừng ở lỗi đầu tiên. Nếu hệ thống chỉ cần fail fast, phải quyết định lỗi nào ưu tiên khi nhiều vấn đề cùng xảy ra.

Đừng tự xem **thứ tự ngoại lệ** là chi tiết không quan trọng; nó có thể ảnh hưởng API, log và hành vi downstream.

## 9. Thứ tự nhánh: các điều kiện có thể chồng lấn

Nhìn hai phương thức:

```java
FulfillmentRoute routeA(FulfillmentInput input) {
    if (input.fraudHold()) return FulfillmentRoute.HOLD;
    if (!input.paymentConfirmed()) {
        return FulfillmentRoute.WAITING_PAYMENT;
    }
    return FulfillmentRoute.PAID_STANDARD;
}

FulfillmentRoute routeB(FulfillmentInput input) {
    if (!input.paymentConfirmed()) {
        return FulfillmentRoute.WAITING_PAYMENT;
    }
    if (input.fraudHold()) return FulfillmentRoute.HOLD;
    return FulfillmentRoute.PAID_STANDARD;
}
```

Với một đơn **vừa fraudHold=true vừa paymentConfirmed=false**:

- `routeA` trả `HOLD`.
- `routeB` trả `WAITING_PAYMENT`.

Hai hàm có cùng phép kiểm tra nhưng **không cùng quyết định** vì **thứ tự khác**.

**Kỹ thuật kiểm chứng:** với mỗi cặp điều kiện có thể cùng đúng, viết ít nhất một trường hợp giao nhau để xác định điều kiện nào phải thắng. Nếu không có quy tắc ưu tiên rõ, phải hỏi người sở hữu nghiệp vụ.

### 9.1. Nhánh cụ thể cần đặt trước nhánh tổng quát

Ví dụ:

```java
if (paymentConfirmed) {
    return "PAID";
}
if (paymentConfirmed && express) {
    return "EXPRESS_PAID";
}
```

Nhánh thứ hai **không bao giờ đến được** vì mọi trường hợp `paymentConfirmed && express` đều đã thỏa nhánh đầu. Đây là một vấn đề **unreachable branch** do thứ tự.

Sắp xếp lại có thể đúng:

```java
if (paymentConfirmed && express) {
    return "EXPRESS_PAID";
}
if (paymentConfirmed) {
    return "PAID";
}
```

Nhưng cần kiểm chứng nghiệp vụ rằng “EXPRESS_PAID” là trường hợp riêng có ưu tiên hơn “PAID” chứ không suy từ tên biến.

### 9.2. Không gom điều kiện làm mất precedence

Biểu thức Java:

```java
boolean eligible = isActive && isGold || isPlatinum;
```

được hiểu là:

```java
boolean eligible = (isActive && isGold) || isPlatinum;
```

Vì `&&` có độ ưu tiên cao hơn `||`.

Nếu yêu cầu là “khách phải hoạt động và thuộc GOLD hoặc PLATINUM”, biểu thức phải là:

```java
boolean eligible = isActive && (isGold || isPlatinum);
```

Hai biểu thức khác nhau khi `isActive=false, isPlatinum=true`. Đây không chỉ là vấn đề phong cách đặt ngoặc; nó có thể làm thay đổi điều kiện nghiệp vụ.

**Trước khi Extract Method hoặc Consolidate Conditional Expression**, hãy làm rõ bảng chân trị của các trường hợp dễ nhầm.

## 10. Short-circuit: thứ tự đánh giá có thể ngăn lỗi hoặc tác dụng phụ

Trong Java, `&&` và `||` đánh giá từ trái sang phải và có **short-circuit**:

- Với `A && B`: nếu `A=false` thì `B` **không được đánh giá**.
- Với `A || B`: nếu `A=true` thì `B` **không được đánh giá**.

### 10.1. Null guard là một phụ thuộc thứ tự rõ ràng

An toàn:

```java
if (customer != null && customer.active()) {
    // Chỉ truy cập customer khi khác null.
}
```

Không tương đương:

```java
if (customer.active() && customer != null) {
    // Có thể ném NullPointerException trước khi kiểm tra null.
}
```

Một công cụ tự động “sắp xếp điều kiện cho dễ đọc” không được đảo các vế chỉ vì chúng đều là boolean.

### 10.2. Phép kiểm tra có side effect

Giả sử:

```java
if (account.isVerified() && fraudService.reserveReviewSlot()) {
    // Tiếp tục quy trình.
}
```

Trong biểu thức trên, `reserveReviewSlot()` chỉ được gọi nếu tài khoản đã xác thực. Nếu đổi thứ tự:

```java
if (fraudService.reserveReviewSlot() && account.isVerified()) {
    // ...
}
```

thì hệ thống có thể giữ một vị trí kiểm tra gian lận **trước khi xác thực**, dù kết quả boolean cuối cùng ở một số trường hợp vẫn giống.

Tác dụng phụ có thể bao gồm:

- Gọi HTTP, tăng bộ đếm, ghi database hoặc phát sự kiện.
- Ghi log hoặc ghi nhận metric.
- Đặt lock, giữ chỗ, trừ hạn mức.
- Đọc thời gian hiện tại hoặc trạng thái thay đổi đồng thời.
- Ném ngoại lệ trước/sau một điều kiện khác.

**Không tự coi biểu thức boolean là phép toán giao hoán** khi toán hạng có side effect hoặc có thể ném lỗi.

### 10.3. Khi thay `if/else` bằng lựa chọn eager

Ví dụ Java:

```java
String value = optionalValue.orElse(loadDefaultFromDatabase());
```

`Optional.orElse(...)` **đánh giá đối số trước khi được gọi**, nên `loadDefaultFromDatabase()` vẫn có thể chạy dù `optionalValue` đã có giá trị.

Nếu mục tiêu là chỉ tải fallback khi thật sự cần, dùng:

```java
String value = optionalValue.orElseGet(
    () -> loadDefaultFromDatabase()
);
```

Điều này không chỉ ảnh hưởng hiệu năng: nếu fallback có tác dụng phụ hoặc có thể lỗi, **thời điểm đánh giá** là một phần của hành vi.

Tương tự, khi thay nhánh bằng Map/Strategy, tránh tính trước **mọi kết quả của mọi nhánh** rồi mới chọn một kết quả. Hãy giữ đánh giá có điều kiện khi đó là yêu cầu.

### 10.4. Đọc giá trị biến thiên một lần khi cần nhất quán

Một điều kiện có thể đọc `Instant.now()` hoặc trạng thái từ service ngoài nhiều lần:

```java
if (clock.instant().isBefore(start)) {
    return "NOT_STARTED";
}
if (!clock.instant().isBefore(endExclusive)) {
    return "FINISHED";
}
return "ACTIVE";
```

Nếu hai lần đọc xảy ra quanh ranh giới, phép tính có thể dùng **hai thời điểm khác nhau**. Khi yêu cầu là phân loại tại một thời điểm cố định, có thể lấy snapshot:

```java
java.time.Instant now = clock.instant();

if (now.isBefore(start)) return "NOT_STARTED";
if (!now.isBefore(endExclusive)) return "FINISHED";
return "ACTIVE";
```

Đây là một thay đổi có **ý nghĩa thiết kế và có thể thay đổi hành vi ở ranh giới thời gian**. Cần xác nhận hợp đồng trước khi refactor, không mặc định đọc một lần luôn tốt cho mọi bài toán.

## 11. Thiết kế test cho ba loại rủi ro

Một bộ test tốt không chỉ kiểm tra “có đi được từng dòng hay không”. Cần bảo vệ:

1. **Kết quả mặc định hợp lệ**.
2. **Dữ liệu thiếu, sai hoặc chưa biết**.
3. **Thứ tự ưu tiên và short-circuit**.

### 11.1. Test phân loại bằng JUnit 5

Các test sau dùng các kiểu `ShippingMode`, `FulfillmentInput`, `FulfillmentPolicy` và `FulfillmentRoute` đã định nghĩa ở mục 5.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FulfillmentPolicyTest {
    private final FulfillmentPolicy policy = new FulfillmentPolicy();

    private FulfillmentRoute decide(
            String rawMode,
            boolean hold,
            boolean paid,
            long subtotalVnd
    ) {
        FulfillmentInput input =
            FulfillmentInput.fromRaw(rawMode, hold, paid, subtotalVnd);

        return policy.decide(input);
    }

    @Test
    void defaultsToPaidStandardOnlyForValidStandardMode() {
        assertEquals(
            FulfillmentRoute.PAID_STANDARD,
            decide("STANDARD", false, true, 499_999L)
        );
    }

    @Test
    void standardBecomesFreeExactlyAtThreshold() {
        assertEquals(
            FulfillmentRoute.FREE_STANDARD,
            decide("STANDARD", false, true, 500_000L)
        );
    }

    @Test
    void expressNeverFallsThroughToFreeStandard() {
        assertEquals(
            FulfillmentRoute.EXPRESS,
            decide("EXPRESS", false, true, 900_000L)
        );
    }

    @Test
    void pickupWinsForPaidOrders() {
        assertEquals(
            FulfillmentRoute.PICKUP,
            decide("PICKUP", false, true, 900_000L)
        );
    }

    @Test
    void holdWinsOverUnpaidAndExpress() {
        assertEquals(
            FulfillmentRoute.HOLD,
            decide("EXPRESS", true, false, 900_000L)
        );
    }

    @Test
    void unpaidWinsOverPickup() {
        assertEquals(
            FulfillmentRoute.WAITING_PAYMENT,
            decide("PICKUP", false, false, 900_000L)
        );
    }

    @Test
    void rejectsUnknownModeInsteadOfUsingStandardFallback() {
        assertThrows(
            IllegalArgumentException.class,
            () -> decide("DRONE", false, true, 100_000L)
        );
    }

    @Test
    void rejectsMissingModeEvenWhenOrderIsOnHold() {
        assertThrows(
            IllegalArgumentException.class,
            () -> decide(null, true, false, 100_000L)
        );
    }

    @Test
    void rejectsNegativeSubtotalEvenWhenOrderIsOnHold() {
        assertThrows(
            IllegalArgumentException.class,
            () -> decide("STANDARD", true, false, -1L)
        );
    }

    @Test
    void parserAcceptsDocumentedCaseAndWhitespaceConvention() {
        assertEquals(
            ShippingMode.EXPRESS,
            ShippingMode.parse(" express ")
        );
    }
}
```

Test `rejectsMissingModeEvenWhenOrderIsOnHold` minh họa chính sách **xác thực trước khi phân loại**. Nếu hệ thống có hợp đồng khác, cần sửa test theo đặc tả, không copy máy móc.

### 11.2. Test theo bảng quyết định

Có thể viết `@ParameterizedTest` để bao quát nhiều tổ hợp:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class FulfillmentDecisionTableTest {
    private final FulfillmentPolicy policy = new FulfillmentPolicy();

    @ParameterizedTest
    @CsvSource({
        "STANDARD, false, true, 499999, PAID_STANDARD",
        "STANDARD, false, true, 500000, FREE_STANDARD",
        "STANDARD, false, true, 500001, FREE_STANDARD",
        "EXPRESS, false, true, 999999, EXPRESS",
        "PICKUP, false, true, 999999, PICKUP",
        "PICKUP, false, false, 999999, WAITING_PAYMENT",
        "EXPRESS, true, true, 999999, HOLD",
        "STANDARD, true, false, 0, HOLD"
    })
    void followsBusinessPrecedence(
            String rawMode,
            boolean hold,
            boolean paid,
            long subtotalVnd,
            String expected
    ) {
        FulfillmentInput input =
            FulfillmentInput.fromRaw(rawMode, hold, paid, subtotalVnd);

        assertEquals(
            FulfillmentRoute.valueOf(expected),
            policy.decide(input)
        );
    }
}
```

Nếu dự án dùng JUnit 5, cần module `junit-jupiter-params` để chạy đoạn test tham số hóa; nó là ví dụ code, **không phải báo cáo rằng test đã được chạy trong repository**.

### 11.3. Test sự độc lập của consumer

Khi quyết định phân loại đã tập trung, test của nơi hiển thị chỉ cần tập trung vào mapping:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FulfillmentMessageTest {
    @Test
    void rendersHoldWithoutReimplementingFraudRule() {
        FulfillmentMessage message = new FulfillmentMessage();

        assertEquals(
            "Đang giữ để kiểm tra",
            message.labelFor(FulfillmentRoute.HOLD)
        );
    }

    @Test
    void rendersDifferentStandardOutcomes() {
        FulfillmentMessage message = new FulfillmentMessage();

        assertEquals(
            "Giao tiêu chuẩn miễn phí",
            message.labelFor(FulfillmentRoute.FREE_STANDARD)
        );
        assertEquals(
            "Giao tiêu chuẩn có phí",
            message.labelFor(FulfillmentRoute.PAID_STANDARD)
        );
    }
}
```

Test này không lặp lại mọi đầu vào gian lận, thanh toán và ngưỡng. **Một nơi kiểm tra phân loại, nơi khác kiểm tra cách sử dụng kết quả** giúp hạn chế duplicate tests có cùng trách nhiệm, nhưng vẫn cần test tích hợp đại diện cho luồng đơn thật.

### 11.4. Chưa thể kết luận gì chỉ từ test xanh?

- Không chứng minh policy phản ánh đúng quy định nghiệp vụ nếu test viết theo mã cũ mà không có đặc tả.
- Không chứng minh mọi consumer đã được chuyển sang cùng quyết định.
- Không chứng minh các lời gọi HTTP, event, transaction và log giữ nguyên thứ tự.
- Không chứng minh API hoặc đối tác ngoài chấp nhận cách parse mới.
- Không chứng minh hệ thống hỗ trợ mọi trạng thái tương lai.

Test là bằng chứng có phạm vi; cần kết hợp kiểm tra hợp đồng, runtime và lịch sử.

## 12. Characterization test khi code cũ đang mâu thuẫn

Trong quá trình hợp nhất, ta có thể phát hiện hai nơi cho kết quả khác:

- `DispatchPlanner` ưu tiên giữ gian lận trước giao nhanh.
- `FulfillmentLabeler` ưu tiên giao nhanh trước giữ gian lận.

Không nên “chọn một bản sao làm chuẩn” vì nó có vẻ ngắn hơn.

### Quy trình kiểm chứng

1. **Chụp hành vi hiện tại** của từng nơi bằng characterization test, kể cả trường hợp chồng lấn và dữ liệu sai.
2. **Ghi rõ sự khác biệt**: với input nào, hệ thống A và B hiện trả gì?
3. **Tìm nguồn đặc tả đúng**: người sở hữu quy trình, kiểm soát rủi ro, tài liệu API, quyết định nghiệp vụ và lịch sử lỗi.
4. **Phân biệt lỗi với khác biệt có chủ đích**: nhãn hiển thị có thể cần cách truyền đạt khác, nhưng không nhất thiết được phép phân loại khác.
5. **Đưa ra hợp đồng chung khi xác nhận**; nếu hai quy tắc độc lập, giữ hai nơi sở hữu.
6. **Cập nhật test theo yêu cầu** và ghi đây là thay đổi nghiệp vụ nếu đã sửa hành vi so với trước.
7. **Chuyển caller dần**, quan sát lỗi hoặc chênh lệch theo phạm vi triển khai.

### Một bảng so sánh giúp review

| Input | Dispatch cũ | Label cũ (quy đổi ý nghĩa) | Hợp đồng đã xác nhận | Hành động |
| --- | --- | --- | --- | --- |
| Hold + EXPRESS + đã thanh toán | HOLD | EXPRESS | HOLD | Sửa nhánh label theo quyết định đã duyệt |
| STANDARD + 499.999đ | PAID_STANDARD | PAID_STANDARD | PAID_STANDARD | Giữ |
| STANDARD + 500.000đ | FREE_STANDARD | FREE_STANDARD | FREE_STANDARD | Giữ |
| Mode lạ + đã thanh toán | PAID_STANDARD | PAID_STANDARD | Từ chối | Tách thay đổi validation khỏi refactor |
| `null` mode + hold | HOLD | HOLD | Từ chối hoặc quyết định đặc biệt | Cần owner xác nhận nếu chưa rõ |

Đây là **bảng giả định để luyện chẩn đoán**, không phải kết quả thu thập từ hệ thống thật. Nó nhấn mạnh cách mô tả **khác biệt trước khi loại bỏ**.

## 13. Tác dụng phụ và việc gọi lại điều kiện nhiều nơi

Repeated Conditionals có thể không chỉ lặp **điều kiện thuần**, mà lặp lời gọi tới một service có tác dụng phụ.

Ví dụ đáng nghi:

```java
if (paymentGateway.fetchStatus(orderId).isConfirmed()) {
    sendReceipt(orderId);
}

if (paymentGateway.fetchStatus(orderId).isConfirmed()) {
    notifyWarehouse(orderId);
}
```

Ở đây:

- Có thể gọi hệ thống ngoài **hai lần**.
- Trạng thái có thể đổi giữa hai lần đọc.
- Có thể phát sinh chi phí, timeout hoặc exception khác nhau.
- Nếu `fetchStatus` không phải thao tác chỉ đọc, tác dụng phụ còn nghiêm trọng hơn.

Một hướng cải thiện **nếu hợp đồng yêu cầu dùng một snapshot**:

```java
PaymentStatus status = paymentGateway.fetchStatus(orderId);

if (status.isConfirmed()) {
    sendReceipt(orderId);
    notifyWarehouse(orderId);
}
```

Tuy nhiên, không nên tự gộp hai lời gọi nếu **hành vi nghiệp vụ yêu cầu kiểm tra lại trạng thái tại thời điểm thực hiện mỗi tác vụ**. Cần xác định snapshot, thời điểm xác nhận và giới hạn nhất quán trước.

Một trường hợp khác: hai nơi có cùng biểu thức giảm giá nhưng **khác thời điểm hiệu lực** (báo giá mới và hóa đơn đã chốt). Việc gom thành một hàm luôn đọc chính sách hiện tại có thể làm sai lịch sử giao dịch.

**Cùng biểu thức không đủ; cần cùng ý nghĩa, cùng nguồn sự thật và cùng thời điểm đánh giá.**

## 14. Nơi sở hữu quyết định và các hướng refactoring

Sau khi xác định bảng quyết định và hành vi cần giữ, chọn kỹ thuật **nhỏ nhất có ích**.

| Dấu hiệu đã xác nhận | Kỹ thuật cân nhắc | Điều cần bảo vệ |
| --- | --- | --- |
| Một điều kiện dài lặp ở vài nơi, cùng quy tắc | **Extract Method / Decompose Conditional** | Cùng precedence, default và xử lý dữ liệu sai |
| Magic strings biểu diễn tập lựa chọn hữu hạn | **Replace Type Code with Enum / value type** | Parse từ API, tương thích dữ liệu và giá trị chưa biết |
| Nhiều nơi ra cùng một quyết định nghiệp vụ | **Move Method / Extract Policy** đến một owner | Không gộp các quy tắc chỉ tình cờ giống nhau |
| Nhiều nhánh lặp hành vi giống nhau | **Consolidate Conditional Expression** khi cùng hậu quả | Short-circuit, ngoại lệ, thứ tự side effect |
| Nhiều biến thể thuật toán thật, thay đổi độc lập | **Replace Conditional with Polymorphism / Strategy** | Không tạo lớp dự phòng chỉ vì có hai nhánh nhỏ |
| Nhánh đầu vào sai rơi vào default hợp lệ | **Validate at Boundary / explicit fallback policy** | Không đổi contract lén; phân biệt missing, invalid và unknown |
| Điều kiện ở nhiều class do một trạng thái đối tượng quyết định | **Move Method / State pattern** khi đúng ownership | Bất biến entity, transition và ranh giới tầng |
| Một chuỗi if ngắn chỉ có một owner và dễ test | **Giữ nguyên** | Không over-engineer, không tạo registry vô ích |

### 14.1. Khi Extract Method là đủ

```java
boolean qualifiesForFreeStandard(
        ShippingMode mode,
        long eligibleSubtotalVnd
) {
    return mode == ShippingMode.STANDARD
        && eligibleSubtotalVnd >= 500_000L;
}
```

Có thể hợp lý nếu đây là **quy tắc dùng chung có tên** và dữ liệu đã được kiểm chứng. Nhưng nếu đã có `FulfillmentPolicy.decide()` sở hữu quyết định này, việc tạo thêm helper public khắp nơi lại có thể làm quy tắc phân tán.

### 14.2. Khi enum tốt hơn Strategy

Nếu biến thể chỉ khác vài nhãn và một nhánh lựa chọn ổn định, enum và một `switch` duy nhất có thể dễ hiểu hơn cả hệ thống interface–factory–registry.

Strategy hoặc polymorphism phù hợp hơn khi:

- Mỗi biến thể có **thuật toán và nguồn dữ liệu riêng**.
- Các biến thể thay đổi bởi **những nhóm hoặc lý do độc lập**.
- Cần nạp/thay thế implementation theo hợp đồng thật.
- Một `switch` hiện tại đang phình ra thành **Long Method** với nhiều trách nhiệm.

Không có tiêu chí số lượng nhánh cố định để bắt buộc chọn Strategy.

### 14.3. Khi không được gộp

Hai chính sách cùng có biểu thức:

```java
if (amountVnd >= 500_000L) { /* ... */ }
```

nhưng một nơi là **miễn phí giao hàng**, nơi kia là **hạn mức duyệt thủ công của bộ phận rủi ro**. Hai ngưỡng trùng nhau hôm nay **không có nghĩa chia sẻ cùng một quy tắc**.

Gộp chúng vào một hằng số `COMMON_THRESHOLD` có thể tạo phụ thuộc giả. Khi bộ phận rủi ro đổi ngưỡng, phí giao hàng không nên đổi theo.

**DRY là tránh lặp tri thức cùng chủ sở hữu, không phải gom mọi dòng mã trông giống nhau.**

## 15. Kiểm chứng refactoring bằng ngữ cảnh, lịch sử và chỉ số

Một giả thuyết tốt nên có cách kiểm tra:

> “Dispatch và presentation cùng tự phân loại đơn theo hold/payment/mode/threshold. Tôi cho rằng đây là một quyết định chung bị cài đặt hai lần. Tôi sẽ kiểm tra caller, bảng trường hợp mặc định, dữ liệu sai, thứ tự ưu tiên, test và lịch sử thay đổi để quyết định có nên chuyển về một FulfillmentPolicy không.”

### 15.1. Điều tra mã nguồn và caller

Đọc các yếu tố:

1. Những hàm nào chứa cùng `if/else`, `switch` hoặc magic string?
2. Có **cùng kết quả nghiệp vụ** hay chỉ cùng dữ liệu đầu vào?
3. Nhánh `else/default` nhận những trường hợp nào? Có lẫn unknown/invalid không?
4. Có nhánh **không thể đến** vì điều kiện tổng quát đứng trước không?
5. Các điều kiện có thể cùng đúng không? Điều kiện nào phải thắng?
6. Có `&&`/`||` phụ thuộc null guard hoặc side effect không?
7. Có nơi nào tự parse khác nhau, ví dụ có trim ở service A nhưng không trim ở B?
8. Caller có đòi hỏi ngoại lệ, mã lỗi hoặc thứ tự tác vụ riêng không?
9. Quyết định này thuộc aggregate, policy hay ứng dụng điều phối?
10. Có annotation, cấu hình hoặc consumer ngoài khiến đổi signature phải có kế hoạch tương thích không?

### 15.2. Test nên bảo vệ những gì?

- **Đúng ngưỡng** và các giá trị sát biên.
- **Mọi giá trị enum hợp lệ**.
- **Null, blank, unknown, số âm và tổ hợp dữ liệu sai**.
- **Nhiều điều kiện cùng đúng**, đặc biệt các cặp có precedence.
- **Thứ tự thực thi** khi nhánh có tác dụng phụ.
- **Cách parse và serialize** dữ liệu bên ngoài.
- **Hành vi lỗi và ngoại lệ** theo hợp đồng.
- **Các luồng đã chốt**, dữ liệu lịch sử, retry hoặc callback nếu liên quan.

Test kiểm tra hết các dòng của một `switch` **không nhất thiết đã kiểm tra ưu tiên nhánh**, vì nhiều tổ hợp chồng lấn có thể chưa được chạy.

### 15.3. Lịch sử thay đổi

Khi có quyền truy cập repository phù hợp, đọc commit/PR và bug để xem:

- Một chính sách đổi có buộc sửa nhiều bản sao điều kiện không?
- Có bug do **quên thêm nhánh**, dùng sai default hoặc đảo precedence?
- Một bản sao được tạo từ version cũ và đã lệch với quy tắc chính thức chưa?
- Có lý do nghiệp vụ để hai nơi giữ logic riêng không?
- Người dùng ngoài hoặc job cũ có dựa vào fallback hiện tại không?
- Có sự cố production liên quan unknown status/mode hay thứ tự side effect không?

Đừng chỉ đếm số file đổi. Một tính năng mới có thể hợp lệ khi cần sửa API, DB, UI và test; **Shotgun Surgery** đáng lo khi **một quyết định bị phân tán không cần thiết** khiến dễ bỏ sót cập nhật.

### 15.4. Chỉ số là tín hiệu, không phải phán quyết

| Chỉ số/tín hiệu | Có thể hỗ trợ | Giới hạn |
| --- | --- | --- |
| Số lần lặp cùng điều kiện/cây nhánh | Tìm nơi có thể cùng chủ sở hữu quy tắc | Hai điều kiện giống nhau có thể thuộc chính sách độc lập |
| Số nhánh và độ phức tạp cyclomatic/cognitive | Xác định nơi khó kiểm soát đường đi | Một chính sách hợp lệ có thể có nhiều trường hợp |
| Số nhánh default được kích hoạt trong telemetry | Phát hiện giá trị chưa biết hoặc rơi vào fallback | Log có thể thiếu, sampling và phạm vi đo giới hạn |
| Số test cho trường hợp chồng lấn | Cho thấy precedence có được bảo vệ không | Số lượng test không thay thế đặc tả đúng |
| Số lần thêm enum giá trị mới phải sửa nhiều nơi | Tìm nguồn Shotgun Surgery | Mapping theo trách nhiệm có thể phải đổi hợp lệ |
| Chênh lệch kết quả giữa các consumer | Bằng chứng drift khi cùng quyết định | Cần kiểm tra khác biệt có chủ đích hay không |
| Bug liên quan unknown value/short-circuit | Chỉ ra tác động bảo trì quan sát được | Phải điều tra nguyên nhân cụ thể |
| Co-change của các cây điều kiện | Có thể cùng một quy tắc bị lặp | Commit và cách tổ chức dự án ảnh hưởng kết quả |

**Không đặt một ngưỡng máy móc** như “có ba `if` giống nhau là phải dùng Strategy”. Ưu tiên dựa trên rủi ro nghiệp vụ và chi phí thay đổi thực tế.

## 16. Quy trình refactoring an toàn cho điều kiện lặp

Một trình tự thực hành:

1. **Xác định quyết định chung.** Ghi tên nghiệp vụ, nơi sử dụng, các biến đầu vào và output của mỗi consumer.
2. **Lập bảng quyết định.** Viết toàn bộ trường hợp hợp lệ, default và tổ hợp chồng lấn; ghi điều kiện nào có ưu tiên.
3. **Lập danh mục dữ liệu sai.** Null, blank, unknown, ngoài phạm vi, số âm, enum mới, dữ liệu thiếu và trạng thái mâu thuẫn.
4. **Kiểm tra thứ tự và tác dụng phụ.** Phân biệt điều kiện thuần với điều kiện đọc I/O hoặc thay đổi state; xem short-circuit và thứ tự ngoại lệ.
5. **Viết characterization test cho mã đang chạy.** Đặc biệt quan sát điểm hai bản sao có hành vi khác nhau.
6. **Xác nhận hợp đồng với owner.** Tách phần **hợp nhất code** khỏi phần **sửa hành vi sai**; ghi rõ quyết định về fallback và precedence.
7. **Tạo một nơi sở hữu quyết định** nếu đúng cùng quy tắc. Dùng tên, enum, policy hoặc state/strategy theo nhu cầu thật.
8. **Cho consumer dùng kết quả đã phân loại.** Giữ mapping riêng nếu chúng có trách nhiệm trình bày/tích hợp khác nhau.
9. **Kiểm chứng test và ranh giới.** Chạy test biên, thứ tự, serialization, caller, dữ liệu cũ và integration theo phạm vi có liên quan.
10. **Đánh giá điểm dừng.** Ít bản sao quyết định, kết quả nhất quán, không có default che lỗi, không tạo framework tổng quát thừa.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Phát hiện các cây điều kiện giống nhau"] --> B{"Cùng một quyết định nghiệp vụ?"}
    B -->|"Không"| C["Giữ riêng, tránh coupling giả"]
    B -->|"Chưa rõ"| D["Đọc caller, owner, lịch sử, test"]
    D --> B
    B -->|"Có"| E["Lập bảng valid/default/invalid"]
    E --> F["Kiểm tra nhánh chồng lấn và evaluation order"]
    F --> G{"Có sự khác biệt hành vi hoặc contract?"}
    G -->|"Có"| H["Characterization test + quyết định nghiệp vụ"]
    H --> I["Tách refactor khỏi bugfix"]
    G -->|"Không"| J["Tập trung phân loại vào một owner"]
    I --> J
    J --> K["Consumer xử lý kết quả theo trách nhiệm"]
    K --> L["Test biên, short-circuit, tích hợp, tương thích"]
    L --> M{"Hành vi đúng và coupling giảm?"}
    M -->|"Có"| N["Dừng, ghi rủi ro còn lại"]
    M -->|"Không"| O["Xem lại ranh giới hoặc phạm vi"]
```

Sơ đồ nhấn mạnh rằng **bước xác minh hành vi đứng trước bước chọn kỹ thuật**, không phải ngược lại.

## 17. Những sai lầm thường gặp

1. **“Mọi `if` giống nhau phải gom.”** Có thể là hai quy tắc độc lập với lý do thay đổi khác nhau.
2. **“Nhánh `else` luôn là giá trị mặc định hợp lệ.”** Nó có thể vô tình nhận cả null, typo và mã chưa được hỗ trợ.
3. **“Dữ liệu không nhận diện được cứ cho về STANDARD để hệ thống chạy.”** Có thể tạo tác vụ sai; fallback cần hợp đồng.
4. **“Enum giải quyết hết dữ liệu sai.”** Vẫn cần parse và chính sách unknown ở ranh giới dữ liệu ngoài.
5. **“Đảo thứ tự các `if` không đổi kết quả vì điều kiện vẫn như cũ.”** Nhánh chồng lấn có thể tạo kết quả khác.
6. **“`A && B` luôn tương đương `B && A` trong code.”** Short-circuit, ngoại lệ và side effect có thể khác.
7. **“Có thể thay `if/else` bằng đánh giá tất cả kết quả rồi chọn một.”** Eager evaluation có thể thực thi nhánh vốn không được chạy.
8. **“Một test mỗi nhánh là đủ.”** Cần test trường hợp **nhiều điều kiện đồng thời đúng**.
9. **“Refactor có thể sửa luôn lỗi validation mà vẫn gọi là giữ hành vi.”** Phải phân biệt sửa bug với biến đổi cấu trúc.
10. **“Một nơi phân loại có nghĩa mọi nơi phải cùng một mapping.”** Hiển thị, queue, audit và giao tiếp ngoài có trách nhiệm riêng.
11. **“Càng nhiều Strategy class càng dễ bảo trì.”** Có thể gây Premature Generalization nếu logic đơn giản và ổn định.
12. **“Gộp giá trị magic giống nhau là DRY.”** Hai ngưỡng tình cờ bằng nhau không nhất thiết cùng một quy tắc.
13. **“Test xanh sau khi sửa mọi expected value chứng minh refactoring an toàn.”** Cần đặc tả và test hành vi cũ để phát hiện thay đổi không chủ đích.
14. **“Coverage cao chứng minh precedence đúng.”** Coverage không nói test có kiểm tra tổ hợp chồng lấn hay không.
15. **“Một commit đổi nhiều file là Shotgun Surgery.”** Có thể là các tầng hợp lệ cần cập nhật vì hợp đồng mới.
16. **“Giữ dữ liệu lịch sử thì cứ tính lại theo policy hiện tại.”** Chính sách có thể đã đổi; cần hợp đồng về thời điểm chốt.

## 18. Bài tập vận dụng

### Tình huống A — Default cho mã thanh toán lạ

```java
String statusLabel(String status) {
    if ("PAID".equals(status)) return "Đã thanh toán";
    if ("FAILED".equals(status)) return "Thất bại";
    return "Đang chờ";
}
```

Trả lời:

1. `null`, `""` và `"REVIEW_REQUIRED"` đang được hiển thị thế nào?
2. Những giá trị đó là **dữ liệu không hợp lệ** hay **trạng thái hợp lệ nhưng phiên bản cũ chưa biết**?
3. Với luồng hiển thị báo cáo và luồng thực hiện hoàn tiền, có nên dùng cùng fallback không?
4. Bạn sẽ tạo những test nào để không vô tình biến unknown thành PENDING?
5. Nếu dùng enum, cần xử lý parser và tương thích API ra sao?

**Gợi ý:** xử lý giá trị lạ có thể khác theo trách nhiệm. Điều quan trọng là **không che sai lệch bằng một nhãn hợp lệ khi điều đó làm sai sự thật nghiệp vụ**.

### Tình huống B — Nhánh ưu tiên bị đảo

```java
if (order.paymentConfirmed()) return "READY";
if (order.fraudHold()) return "HOLD";
return "WAIT";
```

Trả lời:

1. Nếu vừa thanh toán vừa bị giữ, kết quả là gì?
2. Nếu yêu cầu “fraud hold luôn thắng”, bạn thay đổi thế nào?
3. Vì sao đổi thứ tự có thể là bugfix chứ không đơn thuần refactoring?
4. Những characterization test và acceptance test nào cần có?

### Tình huống C — Toán tử và null guard

```java
if (customer.isActive() && customer != null) {
    allow();
}
```

Trả lời:

1. Dòng nào có thể ném lỗi?
2. Nếu đổi thành `customer != null && customer.isActive()`, hành vi với null thay đổi ra sao?
3. Nếu `isActive()` gọi đến dịch vụ ngoài, việc tính hai lần có thể gây rủi ro gì?
4. Những trường hợp nào cần test để bảo vệ short-circuit?

### Tình huống D — Hai chính sách cùng ngưỡng

Một hệ thống miễn phí vận chuyển từ 500.000đ và kiểm tra rủi ro cao cũng bắt đầu ở 500.000đ. Hai biểu thức giống nhau nhưng thuộc hai nhóm nghiệp vụ.

Trả lời:

1. Có nên tạo một hằng `COMMON_THRESHOLD_VND` không?
2. Nếu nhóm rủi ro đổi ngưỡng lên 800.000đ, chính sách vận chuyển có được đổi theo?
3. Bạn cần đọc tài liệu, lịch sử và owner nào để xác định cùng hay khác quy tắc?
4. Có thể dùng chung một helper toán học mà vẫn giữ chính sách độc lập không?

### Tình huống E — Gọi API trong điều kiện

```java
if (gateway.isPaid(orderId) && inventory.reserve(orderId)) {
    fulfill(orderId);
}
```

Trả lời:

1. Thứ tự đánh giá hiện tại là gì?
2. Nếu đảo hai toán hạng, có tác dụng phụ nào mới?
3. Nếu `reserve` thành công nhưng `fulfill` thất bại, đây có còn là vấn đề refactor điều kiện đơn thuần không?
4. Test nào bảo vệ thứ tự và đường lỗi?
5. Có cần một workflow/transaction hoặc cơ chế bù trừ có owner riêng không?

**Gợi ý:** khi điều kiện chứa I/O và side effect, điều cần giữ có thể là **quy trình nghiệp vụ**, không chỉ boolean trả về.

### Bài tập tổng hợp: hồ sơ chẩn đoán Repeated Conditionals

Chọn một nhóm điều kiện xuất hiện trong hai lớp khác nhau của dự án giả định và ghi:

| Nội dung | Cần xác minh |
| --- | --- |
| Các nơi lặp | Tên phương thức, caller, loại tác vụ |
| Quy tắc có thực sự chung? | Owner, lý do thay đổi, cùng thời điểm hiệu lực? |
| Trường hợp hợp lệ | Các loại đầu vào và kết quả mong đợi |
| Default | Trường hợp hợp lệ nào rơi vào default? |
| Invalid/unknown | Null, blank, typo, mã mới, dữ liệu ngoài phạm vi |
| Precedence | Những điều kiện nào có thể cùng đúng? |
| Short-circuit | Có I/O, exception, side effect hoặc null guard không? |
| Bằng chứng | Test, lịch sử sửa bug, log/metric và hạn chế quan sát |
| Đề xuất | Giữ, Extract Method, Policy, enum, Strategy... |
| Hợp đồng tương thích | API, database, consumer, dữ liệu lịch sử |
| Điều kiện dừng | Phân loại nhất quán, default đúng, không sửa lan rộng vô nghĩa |

Sau đó kết luận **GIỮ RIÊNG / GOM QUY TẮC / CẦN SỬA HỢP ĐỒNG TRƯỚC / CHƯA ĐỦ BẰNG CHỨNG**. Giải thích vì sao quyết định của bạn không chỉ dựa trên số lượng nhánh lặp.

## Ghi nhớ

**Khi xử lý Repeated Conditionals, hãy kiểm chứng trước khi gom: default có phải kết quả nghiệp vụ hợp lệ, dữ liệu sai được xử lý ra sao, và nhánh nào có quyền ưu tiên khi nhiều điều kiện cùng đúng.** Giữ nguyên short-circuit, thứ tự side effect và hợp đồng ngoại lệ trừ khi có yêu cầu thay đổi rõ ràng. Chỉ tập trung điều kiện tại một nơi khi chúng thực sự là **cùng một quyết định**; các consumer vẫn có thể có cách trình bày hoặc tích hợp riêng. Dùng bảng quyết định, test biên, characterization test, lịch sử và chỉ số để chọn kỹ thuật refactoring phù hợp, tránh hợp nhất máy móc gây lỗi ẩn.
