# Biểu diễn trường hợp rỗng, thiếu, trùng và không hợp lệ theo hợp đồng

Trong Test-Driven Development (TDD), dữ liệu kiểm thử cần diễn đạt chính xác những tình huống mà thành phần phải xử lý. Các trường hợp thông thường thường dễ nhận ra, nhưng lỗi thường xuất hiện ở ranh giới dữ liệu: một trường bị bỏ qua, giá trị `null`, chuỗi chỉ có khoảng trắng, danh sách rỗng, phần tử trùng hoặc giá trị nằm ngoài miền hợp lệ.

Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, người học dùng JUnit để mô tả các trường hợp này trước khi triển khai, sau đó viết mã tối thiểu và cải thiện thiết kế. Khi hợp đồng đầu vào được xác định rõ, kiểm thử giúp phát hiện sớm lỗi xác thực, lỗi dữ liệu và những giả định không thống nhất giữa các thành phần.

## Bắt đầu từ hợp đồng dữ liệu

Trước khi viết test, hãy xác định ý nghĩa của từng trường dữ liệu. Không có một cách xử lý chung đúng cho mọi hệ thống: một danh sách rỗng có thể hợp lệ với bộ lọc tìm kiếm, nhưng không hợp lệ với yêu cầu tạo đơn hàng. Một giá trị trùng có thể phải bị từ chối trong danh sách mã định danh duy nhất, nhưng có thể được cộng gộp trong giỏ hàng nếu nghiệp vụ cho phép.

Với một yêu cầu tạo đơn hàng, giả sử hợp đồng quy định:

- `customerId` là bắt buộc và phải chứa ký tự khác khoảng trắng.
- `lines` là bắt buộc và phải có ít nhất một dòng hàng.
- Mỗi dòng phải có `productId` không rỗng và `quantity` là số nguyên dương.
- Mỗi `productId` chỉ xuất hiện một lần trong yêu cầu. Nếu khách hàng muốn tăng số lượng của một sản phẩm, họ phải gửi một dòng với số lượng tổng.
- Khoảng trắng ở đầu và cuối mã định danh được loại bỏ trước khi kiểm tra trùng.

Hợp đồng này tạo ra các tình huống cần kiểm thử:

| Tình huống | Dữ liệu ví dụ | Kết quả theo hợp đồng |
| --- | --- | --- |
| Trường bị thiếu | Không gửi `lines` | Từ chối vì trường bắt buộc |
| Giá trị null | `"lines": null` | Từ chối vì trường bắt buộc |
| Danh sách rỗng | `"lines": []` | Từ chối vì đơn hàng phải có ít nhất một dòng |
| Phần tử null | `"lines": [null]` | Từ chối vì dòng hàng không hợp lệ |
| Chuỗi rỗng hoặc chỉ có khoảng trắng | `"productId": "   "` | Từ chối vì mã sản phẩm không có nội dung |
| Giá trị không hợp lệ | `"quantity": 0` hoặc số âm | Từ chối vì số lượng phải dương |
| Phần tử trùng | Hai dòng cùng `productId` sau khi chuẩn hóa | Từ chối vì mã sản phẩm bị lặp |
| Dữ liệu hợp lệ | Mã sản phẩm duy nhất, số lượng dương | Chấp nhận và chuẩn hóa khoảng trắng ở mã |

Đừng bắt đầu bằng cách tạo nhiều test ngẫu nhiên. Trước tiên hãy viết ra hợp đồng, sau đó chọn ít nhất một ví dụ đại diện cho mỗi lớp dữ liệu quan trọng và các giá trị nằm sát ranh giới.

## Phân biệt thiếu, null và rỗng

Ba trường hợp này thường bị nhầm lẫn nhưng có ý nghĩa khác nhau:

- **Thiếu (missing):** trường không xuất hiện trong dữ liệu đầu vào.
- **Null:** trường có xuất hiện nhưng giá trị được gửi rõ ràng là `null`.
- **Rỗng (empty):** trường có giá trị nhưng không chứa phần tử hoặc nội dung, chẳng hạn `[]` hoặc `""`.

Với JSON, các payload sau không giống nhau:

```json
{}
{"lines": null}
{"lines": []}
{"lines": [{"productId": "SKU-1", "quantity": 1}]}
```

Trong một DTO Java thông thường, bộ giải mã JSON có thể ánh xạ cả trường bị thiếu và trường có giá trị `null` thành cùng một giá trị Java `null`. Nếu hợp đồng xem hai trường hợp này giống nhau, cách biểu diễn đó là đủ. Nếu cần phân biệt — ví dụ API cập nhật hồ sơ dùng trường bị thiếu để giữ nguyên giá trị cũ và `null` để xóa giá trị — mô hình đầu vào phải giữ thêm thông tin về việc trường có được gửi hay không. Có thể dùng một kiểu bao bọc có cờ `present`, hoặc kiểu `JsonNullable` do thư viện phù hợp cung cấp.

Với chuỗi, cần xác định `""` và `"   "` có được xem như nhau không. Với danh sách, cần xác định `[]` có nghĩa là “không chọn phần tử nào” hay là dữ liệu không hợp lệ. Hãy thể hiện quyết định đó trong hợp đồng và test thay vì dựa vào hành vi ngầm của framework.

## Phân biệt dữ liệu không hợp lệ và dữ liệu hợp lệ nhưng không có kết quả

Không tìm thấy kết quả không đồng nghĩa dữ liệu đầu vào sai. Ví dụ, một truy vấn tìm kiếm với từ khóa hợp lệ có thể trả về danh sách rỗng; điều đó thường là kết quả hợp lệ. Ngược lại, thiếu từ khóa bắt buộc hoặc số trang âm có thể là dữ liệu không hợp lệ.

| Loại | Ví dụ | Cách diễn giải thường gặp |
| --- | --- | --- |
| Đầu vào hợp lệ, không có kết quả | Tìm sản phẩm với từ khóa hợp lệ nhưng không khớp | Trả về danh sách rỗng |
| Đầu vào thiếu | Không gửi trường bắt buộc | Trả lỗi xác thực hoặc yêu cầu bổ sung |
| Đầu vào rỗng không được phép | Gửi danh sách dòng hàng rỗng khi tạo đơn | Từ chối theo hợp đồng |
| Đầu vào sai định dạng | Ngày không hợp lệ hoặc mã không đúng mẫu | Trả lỗi định dạng |
| Đầu vào đúng định dạng nhưng vi phạm nghiệp vụ | Số lượng âm hoặc trạng thái chuyển đổi không được phép | Từ chối theo quy tắc nghiệp vụ |

Phân biệt các loại này giúp API có phản hồi nhất quán và giúp kiểm thử không gán nhầm ý nghĩa cho một kết quả. Ví dụ, test tìm kiếm không có kết quả nên xác nhận danh sách rỗng, còn test thiếu từ khóa nên xác nhận lỗi đầu vào.

## Biểu diễn dữ liệu trùng theo quy tắc nghiệp vụ

Trùng lặp cũng phụ thuộc vào hợp đồng. Trước khi viết test, hãy xác định:

1. Trường nào cần duy nhất: email, mã sản phẩm, mã giao dịch hay khóa idempotency?
2. So sánh có phân biệt chữ hoa/chữ thường không?
3. Có chuẩn hóa khoảng trắng, Unicode hoặc định dạng trước khi so sánh không?
4. Khi gặp phần tử trùng, hệ thống từ chối, bỏ qua, giữ phần tử đầu/cuối hay gộp dữ liệu?
5. Việc kiểm tra trùng diễn ra trong phạm vi một yêu cầu hay trên toàn bộ dữ liệu đã lưu?

Ví dụ, danh sách dòng hàng trong yêu cầu tạo đơn được quy định mỗi mã sản phẩm chỉ xuất hiện một lần. Nếu cùng mã xuất hiện hai lần, validator từ chối yêu cầu. Nếu nghiệp vụ khác cho phép gộp, kiểm thử cần xác nhận tổng số lượng sau khi gộp và cách xử lý trường hợp tổng bị tràn hoặc vượt giới hạn.

Đối với email, có thể cần chuẩn hóa khoảng trắng và quy tắc so sánh trước khi kiểm tra duy nhất. Không nên tự động chuyển mọi chuỗi sang chữ thường hoặc loại bỏ dấu chấm nếu quy tắc của hệ thống nhận dạng địa chỉ không cho phép. Cách chuẩn hóa phải phù hợp với miền dữ liệu và được kiểm thử riêng.

## Ví dụ Java: xác thực yêu cầu tạo đơn hàng

Ví dụ sau dùng Java records để biểu diễn dữ liệu đầu vào và kết quả đã xác thực. Các kiểu dữ liệu là bất biến; validator tạo danh sách mới sau khi xác nhận hợp đồng.

```java
import java.util.List;

record OrderLineInput(String productId, int quantity) {}

record CreateOrderRequest(String customerId, List<OrderLineInput> lines) {}

record OrderLine(String productId, int quantity) {}

record ValidatedOrder(String customerId, List<OrderLine> lines) {
    ValidatedOrder {
        lines = List.copyOf(lines);
    }
}
```

Validator xử lý từng lớp dữ liệu theo thứ tự rõ ràng:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class CreateOrderRequestValidator {
    ValidatedOrder validate(CreateOrderRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("request is required");
        }

        String customerId = requireText(
                request.customerId(), "customerId is required");

        if (request.lines() == null) {
            throw new IllegalArgumentException("lines is required");
        }
        if (request.lines().isEmpty()) {
            throw new IllegalArgumentException("at least one line is required");
        }

        Set<String> seenProductIds = new HashSet<>();
        List<OrderLine> validatedLines = new ArrayList<>();

        for (OrderLineInput line : request.lines()) {
            if (line == null) {
                throw new IllegalArgumentException("line must not be null");
            }

            String productId = requireText(
                    line.productId(), "productId is required");
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
            if (!seenProductIds.add(productId)) {
                throw new IllegalArgumentException("duplicate productId: " + productId);
            }

            validatedLines.add(new OrderLine(productId, line.quantity()));
        }

        return new ValidatedOrder(customerId, validatedLines);
    }

    private String requireText(String value, String message) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(message);
        }
        return value.strip();
    }
}
```

Validator loại bỏ khoảng trắng ở đầu và cuối `customerId` và `productId`, rồi mới kiểm tra mã sản phẩm trùng. Việc so sánh mã sản phẩm trong ví dụ phân biệt chữ hoa và chữ thường; nếu hệ thống coi `sku-1` và `SKU-1` là cùng một mã, cần chuẩn hóa theo quy tắc đó trước khi thêm vào `seenProductIds`.

Thứ tự xác thực cũng có ý nghĩa. Validator kiểm tra trường bắt buộc, cấu trúc danh sách, từng phần tử, số lượng và tính duy nhất. Nhờ vậy, lỗi đầu tiên được trả về theo một thứ tự xác định. Nếu API cần trả nhiều lỗi cùng lúc, có thể thay cách ném ngoại lệ đầu tiên bằng một danh sách lỗi có mã trường và mã lỗi; khi đó test cần xác nhận tập lỗi và thứ tự chỉ khi thứ tự là một phần hợp đồng.

## Viết JUnit 5 cho từng lớp dữ liệu

Một test nên có tên mô tả chính xác tình huống. Các test dưới đây dùng validator ở trên và kiểm tra cả kết quả hợp lệ lẫn các đầu vào cần từ chối.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class CreateOrderRequestValidatorTest {
    private final CreateOrderRequestValidator validator =
            new CreateOrderRequestValidator();

    @Test
    void rejectsMissingLines() {
        var request = new CreateOrderRequest("C-42", null);

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("lines is required", error.getMessage());
    }

    @Test
    void rejectsEmptyLines() {
        var request = new CreateOrderRequest("C-42", List.of());

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("at least one line is required", error.getMessage());
    }

    @Test
    void rejectsNullLine() {
        var request = new CreateOrderRequest("C-42",
                Collections.singletonList(null));

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("line must not be null", error.getMessage());
    }

    @Test
    void rejectsBlankProductId() {
        var request = new CreateOrderRequest("C-42", List.of(
                new OrderLineInput("   ", 1)
        ));

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("productId is required", error.getMessage());
    }

    @Test
    void rejectsDuplicateProductIdsAfterTrimmingWhitespace() {
        var request = new CreateOrderRequest("C-42", List.of(
                new OrderLineInput("SKU-1", 1),
                new OrderLineInput(" SKU-1 ", 2)
        ));

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("duplicate productId: SKU-1", error.getMessage());
    }

    @Test
    void rejectsZeroQuantity() {
        var request = new CreateOrderRequest("C-42", List.of(
                new OrderLineInput("SKU-1", 0)
        ));

        assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));
    }

    @Test
    void trimsIdentifiersAndReturnsValidatedLines() {
        var request = new CreateOrderRequest(" C-42 ", List.of(
                new OrderLineInput(" SKU-1 ", 2)
        ));

        var result = validator.validate(request);

        assertEquals("C-42", result.customerId());
        assertEquals(List.of(new OrderLine("SKU-1", 2)), result.lines());
    }
}
```

Các thông báo lỗi được kiểm tra chính xác trong một số test vì ví dụ này coi chúng là phản hồi ổn định. Trong API thực tế, nên cân nhắc mã lỗi có cấu trúc như `LINES_REQUIRED` hoặc `DUPLICATE_PRODUCT_ID`; giao diện có thể dịch thông báo mà không làm thay đổi hợp đồng máy đọc được. Khi đó, test ưu tiên kiểm tra mã lỗi và trường bị lỗi thay vì phụ thuộc câu chữ hiển thị.

## Kiểm thử tham số hóa cho giá trị biên

Khi nhiều giá trị cùng kiểm tra một quy tắc, `@ParameterizedTest` giúp tránh lặp cấu trúc. Ví dụ, mọi số lượng nhỏ hơn hoặc bằng không đều bị từ chối:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class QuantityValidationTest {
    private final CreateOrderRequestValidator validator =
            new CreateOrderRequestValidator();

    @ParameterizedTest
    @ValueSource(ints = {0, -1, -10})
    void rejectsNonPositiveQuantity(int quantity) {
        var request = new CreateOrderRequest("C-42", List.of(
                new OrderLineInput("SKU-1", quantity)
        ));

        assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));
    }
}
```

Đối với một giới hạn tối đa, hãy kiểm tra giá trị ngay dưới giới hạn, đúng giới hạn và ngay trên giới hạn. Với chuỗi, có thể kiểm tra `null`, chuỗi rỗng, chuỗi chỉ có khoảng trắng và chuỗi hợp lệ. Với danh sách, kiểm tra `null`, rỗng, một phần tử, nhiều phần tử và phần tử trùng. Không cần liệt kê mọi giá trị có thể có; hãy chọn đại diện cho các lớp tương đương và các điểm biên có rủi ro.

## Xác định cách xử lý phần tử trùng

Nếu nghiệp vụ cho phép gộp dòng hàng trùng, hợp đồng sẽ khác ví dụ từ chối ở trên. Khi đó, hãy viết test trước để diễn đạt chính sách. Ví dụ:

| Dữ liệu đầu vào | Chính sách gộp | Kết quả mong đợi |
| --- | --- | --- |
| `SKU-1 x 1`, `SKU-1 x 2` | Cộng số lượng | `SKU-1 x 3` |
| `SKU-1 x 1`, `SKU-2 x 1` | Giữ cả hai mã | Hai dòng riêng |
| Cùng mã nhưng tổng số lượng vượt giới hạn | Từ chối | Lỗi vượt giới hạn |
| Mã khác nhau chỉ bởi khoảng trắng đầu/cuối | Chuẩn hóa rồi so sánh | Gộp hoặc từ chối theo quy tắc mã định danh |

Không nên tự chọn giữa từ chối và gộp chỉ để test dễ viết. Quyết định phải đến từ nghiệp vụ. Với dữ liệu lưu trữ, cần kiểm tra trùng trong phạm vi giao dịch phù hợp để tránh hai yêu cầu đồng thời cùng vượt qua kiểm tra trước khi ghi. Unit test validator không thay thế ràng buộc duy nhất ở cơ sở dữ liệu hoặc kiểm thử tích hợp cho cạnh tranh đồng thời.

## Dữ liệu không hợp lệ cần được kiểm soát

Một số loại dữ liệu thường cần kiểm tra riêng:

- **Kiểu và định dạng:** số thay cho chuỗi, ngày không hợp lệ, mã sai mẫu hoặc enum không được hỗ trợ.
- **Miền giá trị:** số âm, số vượt giới hạn, tỷ lệ ngoài khoảng cho phép hoặc chuỗi quá dài.
- **Ràng buộc quan hệ:** ngày kết thúc trước ngày bắt đầu, số lượng dòng vượt giới hạn, hoặc trường bắt buộc phụ thuộc vào một lựa chọn khác.
- **Tính nhất quán:** hai trường mâu thuẫn, tổng không khớp chi tiết hoặc trạng thái không cho phép chuyển đổi.
- **Ranh giới hệ thống:** mã tham chiếu không tồn tại, bản ghi đã bị xóa hoặc dữ liệu thay đổi giữa lúc đọc và ghi.

Phân biệt xác thực cú pháp với kiểm tra nghiệp vụ. Bộ giải mã có thể xác nhận một trường là số nguyên, nhưng chỉ quy tắc nghiệp vụ mới quyết định số đó có dương và nằm trong giới hạn được phép hay không. Kiểm tra tham chiếu tồn tại có thể cần truy cập repository; hãy kiểm thử quy tắc đó với fake hoặc integration test phù hợp.

## Dữ liệu kiểm thử ổn định, dễ đọc và an toàn

Chất lượng dữ liệu kiểm thử ảnh hưởng trực tiếp đến độ tin cậy của bộ test:

- Dùng dữ liệu giả lập có ý nghĩa như `C-42`, `SKU-1` và `buyer@example.test`; không đưa dữ liệu cá nhân thật hoặc bí mật vào repository.
- Giữ dữ liệu xác định. Không tạo ngày, số ngẫu nhiên hoặc mã định danh ngẫu nhiên nếu test không kiểm soát chúng.
- Đặt tên hằng số hoặc phương thức factory khi một giá trị có ý nghĩa nghiệp vụ và được dùng lặp lại.
- Tạo fixture riêng cho mỗi test khi trạng thái có thể thay đổi; tránh dùng chung danh sách hoặc đối tượng mutable giữa các test.
- Kiểm tra cả dữ liệu hợp lệ lẫn dữ liệu cần từ chối để tránh validator chỉ có khả năng chặn lỗi mà không bảo vệ đường đi thành công.
- Không tạo quá nhiều test trùng lặp chỉ khác một giá trị không ảnh hưởng đến quy tắc đang xét.

Khi một test thất bại, dữ liệu nên giúp người đọc nhận ra ngay nguyên nhân. Nếu fixture có nhiều trường, hãy đặt tên mô tả hoặc dùng builder có các phương thức rõ ràng. Không giấu giá trị quyết định hành vi sau nhiều lớp helper.

## Tránh những lỗi thường gặp khi kiểm thử dữ liệu

### Gộp missing, null và empty thành một trường hợp mà không có quyết định

Một test chỉ gửi `null` không chứng minh hệ thống xử lý đúng trường bị thiếu hoặc danh sách rỗng. Hãy xác định trường hợp nào tương đương trong hợp đồng và kiểm thử riêng khi cách xử lý khác nhau.

### Kiểm tra trùng trước khi chuẩn hóa

Nếu hợp đồng xem `"SKU-1"` và `" SKU-1 "` là cùng mã, kiểm tra trùng trước khi loại bỏ khoảng trắng sẽ bỏ lọt dữ liệu trùng. Thứ tự chuẩn hóa và xác thực phải được mô tả rõ và có test.

### Dùng một assertion quá rộng

Chỉ kiểm tra “có ngoại lệ” có thể bỏ sót việc validator từ chối vì sai lý do. Khi hợp đồng phân biệt lỗi thiếu trường với lỗi rỗng, hãy kiểm tra mã lỗi hoặc thông tin lỗi tương ứng.

### Dữ liệu trùng nhưng chưa xác định chính sách

Test không nên tự giả định hệ thống sẽ xóa, gộp hoặc từ chối dữ liệu trùng. Hãy xác nhận quy tắc nghiệp vụ trước và viết các trường hợp cho cả kết quả hợp lệ lẫn giới hạn.

### Chỉ kiểm thử validator mà bỏ qua ranh giới lưu trữ

Hai yêu cầu đồng thời có thể cùng vượt qua kiểm tra duy nhất ở tầng ứng dụng. Nếu tính duy nhất phải được bảo đảm khi lưu, cần ràng buộc ở cơ sở dữ liệu và kiểm thử tích hợp cho lỗi xung đột phù hợp.

### Sử dụng dữ liệu ngẫu nhiên không kiểm soát

Test có thể thất bại không ổn định khi dữ liệu ngẫu nhiên tình cờ rơi vào một trường hợp đặc biệt. Dùng seed cố định hoặc dữ liệu được chỉ định rõ; nếu kiểm thử thuộc tính cần sinh dữ liệu, báo cáo phải cho phép tái tạo trường hợp lỗi.

## Quy trình Red–Green–Refactor cho hợp đồng dữ liệu

Áp dụng chu trình TDD cho từng lớp dữ liệu theo trình tự:

1. **Red:** chọn một tình huống cụ thể, chẳng hạn `lines` bị thiếu, rồi viết test thể hiện kết quả mong đợi. Chạy test và xác nhận nó thất bại vì validator chưa xử lý trường hợp đó.
2. **Green:** thêm logic tối thiểu để test thành công. Không vội xử lý mọi loại dữ liệu khi mới có một yêu cầu cụ thể.
3. **Refactor:** gom logic chuẩn hóa hoặc kiểm tra dùng chung khi nó làm mã rõ hơn. Chạy lại các test hiện có để bảo đảm hành vi đã mô tả vẫn giữ nguyên.
4. **Lặp lại:** thêm test cho danh sách rỗng, phần tử null, giá trị không hợp lệ và dữ liệu trùng theo hợp đồng.
5. **Mở rộng ranh giới:** nếu quy tắc cần repository hoặc dịch vụ bên ngoài, đưa phụ thuộc qua constructor và dùng test double cho unit test; thêm integration test khi cần xác nhận ranh giới thật.

Sau mỗi vòng, kiểm tra cả đường đi thành công. Một validator chỉ từ chối dữ liệu sai nhưng vô tình từ chối cả dữ liệu hợp lệ vẫn là triển khai sai. Hãy giữ test cho dữ liệu bình thường cùng với test trường hợp biên.

## Lộ trình thực hành

| Giai đoạn | Bài tập | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Phân loại đầu vào | Viết bảng cho missing, null, empty, blank và valid | Giải thích được ý nghĩa từng trạng thái theo hợp đồng |
| 2. Xác thực trường đơn | Kiểm thử chuỗi bắt buộc, số lượng dương và giới hạn | Có test hợp lệ, không hợp lệ và giá trị biên |
| 3. Xác thực tập hợp | Kiểm thử danh sách rỗng, phần tử null và dữ liệu trùng | Chính sách trùng được xác định và thực thi nhất quán |
| 4. Chuẩn hóa dữ liệu | Kiểm thử khoảng trắng, chữ hoa/thường và định dạng | Chuẩn hóa diễn ra trước các phép so sánh liên quan |
| 5. Kiểm tra nghiệp vụ | Kiểm thử ràng buộc liên trường và tham chiếu | Phân biệt được lỗi định dạng với vi phạm nghiệp vụ |
| 6. Kiểm thử tích hợp | Kiểm tra ràng buộc duy nhất và xung đột khi lưu | Bộ kiểm thử bao phủ đúng ranh giới nơi tính duy nhất được bảo đảm |

Khi dữ liệu kiểm thử phản ánh đúng hợp đồng, mỗi test trở thành một ví dụ rõ ràng về điều hệ thống chấp nhận và từ chối. Điều đó giúp nhóm phát hiện sớm các giả định sai về dữ liệu, giữ phản hồi TDD đáng tin cậy và thay đổi quy tắc xác thực mà vẫn biết những hành vi nào cần được bảo vệ.
