# Quản lý enum, mã trạng thái và giá trị đặc biệt qua hợp đồng

Khi các thành phần trao đổi dữ liệu, những giá trị như enum, mã trạng thái và giá trị đặc biệt thường mang ý nghĩa lớn hơn kiểu dữ liệu biểu diễn chúng. Một chuỗi `"PAID"`, số nguyên `3` hoặc giá trị `null` có thể quyết định cách một dịch vụ xử lý đơn hàng, hiển thị kết quả hoặc tiếp tục một quy trình. Nếu bên gửi và bên nhận hiểu những giá trị đó khác nhau, hợp đồng cộng tác sẽ không còn rõ ràng và lỗi có thể lan qua nhiều thành phần.

Thiết kế liên kết lỏng đòi hỏi các giá trị được trao đổi phải có ý nghĩa ổn định, được định nghĩa tại ranh giới và có quy tắc xử lý khi gặp giá trị chưa biết. Bên nhận cần hiểu hợp đồng công khai, không phải dựa vào thứ tự khai báo enum, hằng số riêng hoặc quy ước ngầm của bên gửi.

Bài học này tập trung vào cách biểu diễn, truyền, kiểm tra và tiến hóa enum, mã trạng thái và giá trị đặc biệt để các thành phần có thể thay đổi độc lập mà vẫn hiểu cùng một dữ liệu.

## 1. Giá trị dữ liệu là một phần của hợp đồng

Một hợp đồng dữ liệu không chỉ định nghĩa tên trường và kiểu dữ liệu. Nó còn phải định nghĩa miền giá trị và ý nghĩa của từng giá trị.

Ví dụ, một API trả về:

```json
{
  "orderId": "ORD-1001",
  "status": "PAID"
}
```

Bên nhận cần biết:

- `PAID` biểu thị trạng thái nghiệp vụ nào.
- Những trạng thái nào khác có thể xuất hiện.
- Trạng thái có phân biệt chữ hoa và chữ thường không.
- Khi gặp một giá trị mới chưa được biết, bên nhận phải xử lý ra sao.
- Giá trị này là trạng thái hiện tại, kết quả của một thao tác hay mã lỗi.

Nếu những quy tắc trên chỉ tồn tại trong mã nguồn của một dịch vụ, các thành phần khác phải suy đoán hoặc sao chép quy ước. Khi đó, một thay đổi ở bên gửi có thể làm hỏng bên nhận dù cấu trúc JSON không đổi.

Một hợp đồng tốt công bố ý nghĩa của giá trị, quy tắc kiểm tra và cách xử lý trường hợp chưa biết. Mỗi thành phần có thể dùng kiểu nội bộ riêng, nhưng khi trao đổi qua ranh giới, chúng cần tuân theo cùng một biểu diễn đã công bố.

## 2. Dùng enum để biểu diễn tập giá trị có ý nghĩa

Enum phù hợp khi một trường chỉ nhận một tập lựa chọn có tên và ý nghĩa xác định. Ví dụ:

```java
enum OrderStatus {
    PENDING,
    CONFIRMED,
    PAID,
    SHIPPED,
    CANCELLED
}
```

So với chuỗi tùy ý, enum giúp mã nguồn dễ đọc và hạn chế lỗi đánh máy. Trình biên dịch cũng có thể hỗ trợ kiểm tra các nhánh xử lý.

Tuy nhiên, enum trong một chương trình và giá trị được truyền qua API là hai việc khác nhau. Không nên mặc định rằng thứ tự khai báo enum hoặc tên nội bộ của enum là định dạng giao tiếp ổn định.

### Không dùng ordinal làm mã giao tiếp

Một số ngôn ngữ cho phép lấy vị trí của phần tử enum, chẳng hạn Java `ordinal()`. Cách này tạo ra phụ thuộc vào thứ tự khai báo:

```java
enum OrderStatus {
    PENDING,    // ordinal = 0
    PAID,       // ordinal = 1
    SHIPPED     // ordinal = 2
}
```

Nếu một giá trị mới được chèn vào giữa, các ordinal phía sau thay đổi. Dữ liệu đã lưu hoặc client cũ có thể diễn giải sai mã số.

Không dùng vị trí phần tử enum làm mã trong API, cơ sở dữ liệu, message queue hoặc tệp trao đổi. Hãy định nghĩa mã tường minh, ổn định và độc lập với thứ tự trong mã nguồn.

### Dùng mã biểu diễn tường minh

```java
enum OrderStatus {
    PENDING("PENDING"),
    CONFIRMED("CONFIRMED"),
    PAID("PAID"),
    SHIPPED("SHIPPED"),
    CANCELLED("CANCELLED");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

Khi serialize, hệ thống sử dụng `code()` làm giá trị hợp đồng. Nếu cần đổi tên hằng số nội bộ từ `PAID` thành `PAYMENT_COMPLETED`, mã giao tiếp vẫn có thể giữ là `PAID` để không làm thay đổi client hiện tại.

Mã công khai cần được xem như một phần API: không tái sử dụng mã cũ cho ý nghĩa mới, không đổi chữ hoa/thường tùy tiện và không phụ thuộc vào cách đặt tên class hoặc biến trong implementation.

## 3. Xử lý enum khi xuất hiện giá trị chưa biết

Một vấn đề quan trọng khi hợp đồng tiến hóa là bên gửi có thể phát hành giá trị mới trước khi mọi bên nhận được nâng cấp.

Ví dụ, phiên bản đầu của dịch vụ giao hàng chỉ trả về:

```text
CREATED
IN_TRANSIT
DELIVERED
CANCELLED
```

Sau đó, bên cung cấp bổ sung trạng thái:

```text
RETURNED
```

Một client cũ dùng enum đóng có thể không phân tích được `RETURNED`, hoặc có thể lỗi khi gặp nhánh chưa được xử lý. Vì vậy, hợp đồng cần định nghĩa cách client xử lý giá trị chưa biết.

Có hai cách tiếp cận thường gặp:

- **Từ chối giá trị chưa biết:** phù hợp khi miền giá trị phải được kiểm soát nghiêm ngặt và việc không hiểu giá trị khiến xử lý tiếp theo không an toàn. Bên nhận trả lỗi rõ ràng hoặc cách ly message theo chính sách.
- **Chấp nhận và giữ lại giá trị chưa biết:** phù hợp khi client có thể tiếp tục xử lý an toàn, chẳng hạn hiển thị trạng thái chung hoặc chuyển tiếp message mà không thay đổi nội dung.

Không nên ánh xạ mọi giá trị mới thành một trạng thái nghiệp vụ đã biết như `PENDING`. Điều đó làm mất ý nghĩa và có thể khiến hệ thống đưa ra quyết định sai. Nếu cần một nhánh dự phòng, hãy phân biệt rõ `UNKNOWN` với các trạng thái thực sự trong nghiệp vụ.

### Giữ mã gốc để không làm mất thông tin

Một cách triển khai an toàn là giữ nguyên chuỗi nhận được, đồng thời cung cấp cách kiểm tra xem mã đó có thuộc tập enum hiện tại hay không:

```java
enum KnownOrderStatus {
    PENDING("PENDING"),
    CONFIRMED("CONFIRMED"),
    PAID("PAID"),
    SHIPPED("SHIPPED"),
    CANCELLED("CANCELLED");

    private final String code;

    KnownOrderStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static Optional<KnownOrderStatus> fromCode(String code) {
        return Arrays.stream(values())
                .filter(status -> status.code.equals(code))
                .findFirst();
    }
}

record OrderStatusValue(String rawCode) {
    public Optional<KnownOrderStatus> knownStatus() {
        return KnownOrderStatus.fromCode(rawCode);
    }
}
```

Khi nhận `RETURNED`, `OrderStatusValue` vẫn giữ nguyên chuỗi `"RETURNED"`, còn `knownStatus()` cho biết client hiện tại chưa hiểu mã đó. Nếu thành phần chỉ cần hiển thị, có thể hiển thị nhãn chung kèm mã gốc. Nếu cần quyết định tài chính hoặc chuyển trạng thái, nó phải áp dụng chính sách an toàn thay vì đoán ý nghĩa.

Giữ lại mã gốc đặc biệt hữu ích với gateway, proxy hoặc consumer chuyển tiếp message. Một thành phần trung gian có thể không hiểu giá trị mới nhưng vẫn chuyển tiếp nó nguyên vẹn cho thành phần khác có khả năng xử lý.

## 4. Phân biệt trạng thái, kết quả thao tác và mã lỗi

Các giá trị có vẻ giống nhau về hình thức nhưng có vai trò khác nhau. Không nên dùng chung một enum cho tất cả chỉ vì chúng đều là chuỗi hoặc mã số.

| Loại giá trị | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Trạng thái nghiệp vụ | Đối tượng hiện đang ở trạng thái nào? | `PAID`, `SHIPPED`, `CANCELLED` |
| Kết quả thao tác | Yêu cầu vừa thực hiện có kết quả gì? | `ACCEPTED`, `REJECTED`, `RETRY_LATER` |
| Mã lỗi | Vì sao yêu cầu không hoàn thành? | `PAYMENT_DECLINED`, `INSUFFICIENT_STOCK` |
| Mã giao thức | Giao thức hoặc tầng vận chuyển biểu diễn kết quả thế nào? | Mã HTTP hoặc mã phản hồi của message broker |

Ví dụ, `PAYMENT_DECLINED` là lý do thanh toán thất bại, còn `PENDING` có thể là trạng thái hiện tại của đơn hàng. Không nên thay trạng thái đơn hàng bằng mã lỗi hoặc xem mọi kết quả từ chối là một trạng thái cuối cùng.

Một response có thể tách riêng các khía cạnh:

```json
{
  "orderId": "ORD-1001",
  "status": "PENDING",
  "operation": {
    "result": "REJECTED",
    "errorCode": "PAYMENT_DECLINED"
  }
}
```

Trong ví dụ, đơn hàng vẫn ở trạng thái `PENDING`, thao tác thanh toán vừa bị từ chối và mã lỗi giải thích nguyên nhân. Cấu trúc tách biệt giúp bên nhận xử lý từng khía cạnh đúng vai trò.

Mã lỗi công khai cần ổn định và có tài liệu mô tả. Không nên để client phụ thuộc vào nội dung thông báo lỗi tự do, tên exception nội bộ hoặc stack trace. Những chi tiết đó có thể thay đổi theo ngôn ngữ và implementation.

## 5. Quản lý chuyển trạng thái bằng hợp đồng

Enum trạng thái chỉ có ý nghĩa đầy đủ khi hợp đồng xác định các chuyển đổi hợp lệ. Nếu mỗi thành phần tự suy đoán trạng thái nào có thể đi đến trạng thái nào, quy tắc nghiệp vụ sẽ bị phân tán.

Ví dụ, một đơn hàng có thể có luồng:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED
    PENDING --> CANCELLED
    CONFIRMED --> PAID
    CONFIRMED --> CANCELLED
    PAID --> SHIPPED
    SHIPPED --> DELIVERED
```

Sơ đồ chỉ minh họa một quy trình đơn giản; hệ thống thực tế cần định nghĩa rõ các trạng thái trung gian, hoàn tiền, giao thất bại và hoàn trả nếu nghiệp vụ có hỗ trợ.

Hợp đồng chuyển trạng thái nên làm rõ:

- Trạng thái hiện tại nào cho phép thực hiện thao tác.
- Thao tác nào tạo ra trạng thái kế tiếp.
- Trường hợp nào bị từ chối và mã lỗi tương ứng.
- Thao tác có lặp lại an toàn hay không.
- Sự kiện hoặc tác động phụ nào được phát ra sau khi chuyển trạng thái thành công.

Ví dụ, thay vì cho phép bên gọi đặt trực tiếp `status = "SHIPPED"`, hãy cung cấp thao tác `ship()` hoặc `markShipped(shipmentId)`. Thành phần sở hữu đơn hàng tự kiểm tra đơn đã được thanh toán chưa và có đủ điều kiện giao hay không.

```java
class Order {
    private OrderStatus status;

    public void ship(String shipmentId) {
        if (status != OrderStatus.PAID) {
            throw new InvalidOrderTransitionException(
                    "Only paid orders can be shipped");
        }

        if (shipmentId == null || shipmentId.isBlank()) {
            throw new IllegalArgumentException("Shipment ID is required");
        }

        status = OrderStatus.SHIPPED;
    }
}
```

Bên gọi yêu cầu một hành động nghiệp vụ; đối tượng kiểm soát chuyển trạng thái và bảo vệ bất biến. Khi quy tắc thay đổi, chỉ thành phần sở hữu trạng thái và hợp đồng liên quan cần được xem xét.

## 6. Giá trị đặc biệt phải có ý nghĩa tường minh

Trong nhiều hệ thống, một số giá trị được dùng để biểu diễn tình huống đặc biệt:

- `null`: không có giá trị, chưa được cung cấp hoặc không xác định.
- Chuỗi rỗng `""`: có chuỗi nhưng không có ký tự.
- Số `0`: giá trị bằng không, có thể hoàn toàn hợp lệ.
- Số `-1`: đôi khi được dùng làm dấu hiệu lỗi hoặc không tìm thấy.
- Chuỗi `"UNKNOWN"`: giá trị không xác định hoặc chưa được phân loại.
- Chuỗi `"N/A"`: không áp dụng trong ngữ cảnh hiện tại.

Những cách biểu diễn này không thể thay thế lẫn nhau. Nếu hợp đồng không định nghĩa rõ, bên gửi và bên nhận có thể diễn giải khác nhau.

### Không dùng sentinel tùy tiện

Giả sử hàm tìm số lượng trả về `-1` khi không tìm thấy hàng:

```java
int quantity = inventory.findQuantity(sku);

if (quantity == -1) {
    // Không tìm thấy
}
```

Cách này có thể gây lỗi nếu một thành phần khác không biết quy ước và coi `-1` là số lượng hợp lệ, hoặc nếu miền dữ liệu sau này cho phép giá trị đó. Nó cũng buộc mọi caller phải nhớ một quy tắc ngầm.

Hãy biểu diễn sự vắng mặt bằng kiểu kết quả rõ ràng:

```java
Optional<Integer> quantity = inventory.findQuantity(sku);

if (quantity.isPresent()) {
    display(quantity.get());
} else {
    showNotFound();
}
```

Nếu cần phân biệt nhiều tình huống, chẳng hạn không tìm thấy, không có quyền truy cập và dữ liệu chưa sẵn sàng, hãy dùng kiểu kết quả có các trường hợp được đặt tên thay vì dồn tất cả vào một sentinel.

### Phân biệt thiếu, rỗng và không xác định

Với một trường chuỗi, hợp đồng có thể cần phân biệt:

| Biểu diễn | Ý nghĩa cần định nghĩa |
|---|---|
| Không có trường | Client không cung cấp giá trị hoặc không biết trường này |
| `null` | Giá trị được gửi rõ ràng là null, nếu giao thức cho phép |
| `""` | Chuỗi rỗng |
| `"UNKNOWN"` | Một mã công khai có nghĩa là chưa xác định |
| `"N/A"` | Trường không áp dụng trong ngữ cảnh này |

Nếu nghiệp vụ cần phân biệt những trường hợp đó, hãy mô hình hóa chúng tường minh. Không nên âm thầm chuyển mọi trường hợp thành chuỗi rỗng hoặc `null`.

Ví dụ, một trạng thái phê duyệt có thể được biểu diễn bằng các trường hợp:

```java
sealed interface ApprovalDecision {
    record Approved(String approverId) implements ApprovalDecision {}
    record Rejected(String reasonCode) implements ApprovalDecision {}
    record Pending() implements ApprovalDecision {}
    record NotApplicable() implements ApprovalDecision {}
}
```

Kiểu dữ liệu này thể hiện các tình huống khác nhau bằng những trường hợp có tên. Nó giúp người đọc và trình biên dịch nhận diện các nhánh xử lý thay vì phải suy luận từ một chuỗi hoặc số đặc biệt.

## 7. Thiết kế hợp đồng cho giá trị chưa được cung cấp

Với request có trường tùy chọn, cần định nghĩa sự khác biệt giữa không gửi trường, gửi `null`, gửi giá trị mặc định và gửi giá trị không hợp lệ.

Ví dụ, API cập nhật địa chỉ có trường `phoneNumber`. Có thể có các ngữ nghĩa:

- Trường không xuất hiện: giữ nguyên số điện thoại hiện tại.
- Trường xuất hiện với `null`: xóa số điện thoại nếu hợp đồng cho phép.
- Trường xuất hiện với chuỗi hợp lệ: cập nhật số điện thoại.
- Trường xuất hiện với chuỗi rỗng: từ chối hoặc chuẩn hóa theo quy tắc được công bố.

Đây là ví dụ về hợp đồng cập nhật kiểu PATCH. Với API khác, ngữ nghĩa có thể khác; điều cần thiết là phải công bố rõ.

Không nên dùng một kiểu Java đơn giản có giá trị `null` nếu tầng deserialize đã làm mất thông tin về việc trường bị thiếu hay được gửi rõ ràng là null. Khi hai tình huống cần ý nghĩa khác nhau, hãy dùng kiểu biểu diễn có presence hoặc một cấu trúc request hỗ trợ phân biệt chúng.

Với dữ liệu số, không dùng `0` để thay cho "chưa biết" nếu số không có là một trạng thái khác với số bằng không. Với ngày giờ, không dùng một ngày giả như `1970-01-01` làm dấu hiệu "chưa có ngày" trừ khi đó thực sự là quy ước nghiệp vụ được định nghĩa và bảo vệ trong hợp đồng.

## 8. Chuẩn hóa mã công khai và tránh rò rỉ chi tiết nội bộ

Một thành phần có thể dùng enum, exception hoặc mã số nội bộ riêng. Khi trao đổi với thành phần khác, nên ánh xạ chúng sang mã hợp đồng ổn định.

Ví dụ, adapter thanh toán có thể nhận nhiều mã từ nhà cung cấp:

```text
DECLINED
INSUFFICIENT_FUNDS
CARD_EXPIRED
TEMPORARY_UNAVAILABLE
```

Logic nghiệp vụ không nên phụ thuộc trực tiếp vào chuỗi riêng của một nhà cung cấp. Adapter có thể ánh xạ sang mã nội bộ ổn định:

| Mã nhà cung cấp | Mã nghiệp vụ công khai |
|---|---|
| `DECLINED` | `PAYMENT_DECLINED` |
| `INSUFFICIENT_FUNDS` | `PAYMENT_INSUFFICIENT_FUNDS` |
| `CARD_EXPIRED` | `PAYMENT_METHOD_EXPIRED` |
| `TEMPORARY_UNAVAILABLE` | `PAYMENT_PROVIDER_UNAVAILABLE` |

Khi nhà cung cấp thay đổi cách đặt tên mã, chỉ adapter cần điều chỉnh nếu ý nghĩa nghiệp vụ không đổi. Các thành phần khác vẫn nhận mã đã công bố.

Không nên chuyển nguyên exception nội bộ hoặc thông báo lỗi của nhà cung cấp ra API nếu nó chứa chi tiết không ổn định hoặc thông tin kỹ thuật không dành cho client. Hợp đồng nên cung cấp mã có ý nghĩa, mô tả an toàn và thông tin đủ để bên gọi quyết định bước tiếp theo.

## 9. Tiến hóa enum và mã trạng thái an toàn

Tập giá trị có thể thay đổi theo thời gian. Khi thêm giá trị mới, hãy đánh giá tác động đến cả producer, consumer, dữ liệu đã lưu và công cụ sinh mã.

Một số nguyên tắc:

1. **Dùng mã tường minh và ổn định:** không dựa vào ordinal, vị trí phần tử hoặc tên class nội bộ.
2. **Không tái sử dụng mã:** mã đã công bố cần giữ nguyên ý nghĩa trong suốt vòng đời hợp đồng.
3. **Định nghĩa cách xử lý giá trị chưa biết:** từ chối an toàn, lưu mã gốc hoặc dùng nhánh dự phòng phù hợp.
4. **Thiết kế consumer có khả năng mở rộng:** tránh giả định tập enum sẽ không bao giờ có thêm giá trị nếu producer có thể tiến hóa độc lập.
5. **Giữ khả năng đọc dữ liệu cũ:** consumer mới cần xử lý giá trị hoặc trường có thể xuất hiện trong dữ liệu lịch sử.
6. **Không đổi ý nghĩa mặc định âm thầm:** trường vắng mặt hoặc mã cũ phải tiếp tục được hiểu như hợp đồng đã cam kết.
7. **Công bố thay đổi phá vỡ tương thích:** nếu giá trị cũ bị loại bỏ hoặc đổi nghĩa, cần có phiên bản hay lộ trình di chuyển.

Với hệ thống lưu enum vào cơ sở dữ liệu, cần xem xét cả dữ liệu đang tồn tại. Đổi tên hằng số trong mã nguồn có thể an toàn nếu mã lưu trữ độc lập và không đổi. Nhưng nếu cơ chế ORM lưu trực tiếp tên enum, đổi tên có thể làm dữ liệu cũ không đọc được. Tương tự, lưu ordinal làm cho việc chèn hoặc sắp xếp lại enum có thể thay đổi ý nghĩa dữ liệu.

## 10. Kiểm thử hợp đồng cho enum và giá trị đặc biệt

Kiểm thử cần xác minh cả giá trị đã biết lẫn tình huống biên. Với một trường trạng thái, có thể kiểm tra:

- Mỗi mã công khai được ánh xạ sang đúng ý nghĩa nội bộ.
- Mã có khác biệt về chữ hoa/thường hoặc khoảng trắng được xử lý đúng theo quy tắc chuẩn hóa đã công bố.
- Giá trị chưa biết không làm ứng dụng lỗi ngoài dự kiến.
- Mã gốc được giữ lại nếu thành phần cần chuyển tiếp dữ liệu chưa biết.
- Giá trị vắng mặt, null, rỗng và giá trị mặc định được phân biệt đúng.
- Mã lỗi công khai không phụ thuộc vào tên exception nội bộ.
- Chuyển trạng thái không hợp lệ bị từ chối theo hợp đồng.
- Việc thêm enum mới không khiến consumer cũ đưa ra quyết định nghiệp vụ sai.

Ví dụ kiểm thử mã enum:

```java
@Test
void knownCodeMapsToExpectedStatus() {
    assertEquals(
            Optional.of(KnownOrderStatus.PAID),
            KnownOrderStatus.fromCode("PAID"));
}

@Test
void unknownCodeIsPreserved() {
    OrderStatusValue value = new OrderStatusValue("RETURNED");

    assertTrue(value.knownStatus().isEmpty());
    assertEquals("RETURNED", value.rawCode());
}
```

Kiểm thử này xác minh mã đã biết được ánh xạ đúng và mã chưa biết vẫn được giữ lại. Nếu ứng dụng chọn chính sách từ chối, test cần xác minh lỗi được trả về đúng loại và không làm thay đổi trạng thái nghiệp vụ.

Với API và message, nên bổ sung contract test cho payload cũ, payload mới, trường bị thiếu và giá trị enum chưa biết. Điều đó giúp phát hiện khác biệt giữa cách serialize của provider và cách deserialize của consumer.

## 11. Những sai lầm thường gặp

- **Dùng ordinal làm mã giao tiếp:** thêm hoặc sắp xếp lại enum có thể làm đổi ý nghĩa mã đã lưu.
- **Dùng tên enum nội bộ làm hợp đồng mà không chủ đích:** đổi tên class hoặc hằng số có thể làm client và dữ liệu lịch sử không tương thích.
- **Giả định enum không bao giờ có giá trị mới:** consumer cũ có thể lỗi khi gặp mã mới.
- **Ánh xạ giá trị chưa biết thành một trạng thái đã biết:** làm mất ý nghĩa và có thể gây quyết định sai.
- **Dùng `null`, chuỗi rỗng hoặc `-1` không có quy ước:** các bên diễn giải khác nhau và tạo ra nhánh lỗi khó phát hiện.
- **Trộn trạng thái với mã lỗi:** bên gọi không phân biệt được tình trạng hiện tại và lý do một thao tác thất bại.
- **Dùng mã nhà cung cấp trực tiếp trong nghiệp vụ:** thay đổi tích hợp bên ngoài lan sang các module khác.
- **Tái sử dụng mã cũ cho nghĩa mới:** dữ liệu lịch sử bị diễn giải sai.
- **Không kiểm thử trường vắng mặt và giá trị đặc biệt:** lỗi chỉ xuất hiện khi client cũ hoặc dữ liệu cũ đi qua hệ thống mới.

## 12. Quy trình thiết kế và rà soát hợp đồng giá trị

Khi một thành phần công khai enum, mã trạng thái hoặc giá trị đặc biệt, hãy thực hiện:

1. **Xác định khái niệm:** trường này mô tả trạng thái, kết quả thao tác, loại dữ liệu hay mã lỗi?
2. **Liệt kê miền giá trị:** ghi rõ từng mã, ý nghĩa và điều kiện xuất hiện.
3. **Chọn biểu diễn ổn định:** dùng chuỗi hoặc mã tường minh, tránh ordinal và quy ước ngầm.
4. **Quy định giá trị chưa biết:** xác định bên nhận sẽ từ chối, giữ mã gốc hay dùng nhánh dự phòng nào.
5. **Quy định trường đặc biệt:** phân biệt thiếu, null, rỗng, zero, unknown và not applicable khi nghiệp vụ cần.
6. **Ánh xạ ở ranh giới:** chuyển mã của nhà cung cấp hoặc hệ thống ngoài thành mã nghiệp vụ ổn định.
7. **Bảo vệ chuyển trạng thái:** để thành phần sở hữu trạng thái kiểm tra và thực hiện thao tác hợp lệ.
8. **Kiểm thử tiến hóa:** kiểm tra cả giá trị cũ, giá trị mới, dữ liệu lịch sử và consumer chưa nâng cấp.

## 13. Checklist

- [ ] Mỗi enum và mã trạng thái có ý nghĩa được định nghĩa trong hợp đồng.
- [ ] Mã giao tiếp ổn định, không phụ thuộc thứ tự khai báo hoặc ordinal.
- [ ] Mã công khai không bị tái sử dụng cho ý nghĩa khác.
- [ ] Có chính sách rõ ràng cho giá trị chưa biết.
- [ ] Có thể giữ lại mã gốc khi cần chuyển tiếp dữ liệu chưa biết.
- [ ] Trạng thái, kết quả thao tác và mã lỗi được phân biệt.
- [ ] Giá trị thiếu, null, rỗng, zero và sentinel có ngữ nghĩa tường minh.
- [ ] Mã riêng của nhà cung cấp được ánh xạ tại adapter.
- [ ] Các chuyển trạng thái hợp lệ và lỗi được kiểm soát tại thành phần sở hữu trạng thái.
- [ ] Contract test bao gồm giá trị đã biết, chưa biết và dữ liệu cũ.

Quản lý enum, mã trạng thái và giá trị đặc biệt qua hợp đồng giúp các thành phần thống nhất cách hiểu dữ liệu mà không phụ thuộc vào quy ước nội bộ của nhau. Khi mã được định nghĩa ổn định, giá trị chưa biết có chính sách xử lý, trạng thái được phân biệt với lỗi và các trường hợp đặc biệt có ý nghĩa rõ ràng, hệ thống có thể tiến hóa từng thành phần mà giảm nguy cơ lỗi dây chuyền.

