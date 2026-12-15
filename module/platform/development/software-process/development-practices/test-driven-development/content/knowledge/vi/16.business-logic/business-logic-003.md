# Dẫn dắt điều kiện hợp lệ và thông báo lỗi từ hợp đồng nghiệp vụ

Trong Test-Driven Development (TDD), test cần bắt nguồn từ hành vi mà sản phẩm cam kết với người dùng và các thành phần khác. Hợp đồng nghiệp vụ mô tả điều kiện để một hành động được chấp nhận, những trạng thái hệ thống phải luôn giữ đúng và kết quả mà người gọi có thể mong đợi. Khi chuyển hợp đồng đó thành test, các điều kiện hợp lệ và thông báo lỗi sẽ có căn cứ rõ ràng, thay vì được thêm tùy hứng sau khi mã đã viết xong.

Ví dụ, khi khách hàng đặt hàng, hệ thống có thể yêu cầu mã khách hàng hợp lệ, đơn phải có ít nhất một mặt hàng, số lượng mỗi mặt hàng phải dương và tồn kho phải đủ. Nếu một điều kiện không được đáp ứng, hệ thống cần từ chối yêu cầu theo cách nhất quán để người gọi biết vấn đề nằm ở đâu và có thể sửa gì.

Bài học này hướng dẫn cách đọc hợp đồng nghiệp vụ, phân biệt điều kiện đầu vào với bất biến và quy tắc nghiệp vụ, thiết kế lỗi có mã ổn định, rồi dùng JUnit 5 để dẫn dắt việc triển khai theo Red–Green–Refactor.

## 1. Hợp đồng nghiệp vụ mô tả điều gì?

Hợp đồng nghiệp vụ là tập hợp các cam kết về điều kiện, hành vi và kết quả của một thao tác trong một miền nghiệp vụ. Một hợp đồng thường có ba phần:

| Phần | Ý nghĩa | Ví dụ khi đặt hàng |
|---|---|---|
| Tiền điều kiện (precondition) | Điều kiện phải đúng trước khi thao tác được thực hiện | Yêu cầu có mã khách hàng và ít nhất một mặt hàng |
| Bất biến (invariant) | Điều kiện phải luôn đúng đối với trạng thái hợp lệ của miền | Số lượng mỗi mặt hàng phải lớn hơn 0; tổng tiền không âm |
| Hậu điều kiện (postcondition) | Điều phải đúng sau khi thao tác hoàn tất thành công | Đơn được tạo ở trạng thái chờ xác nhận và tồn kho được giữ chỗ tương ứng |

Hợp đồng không chỉ là danh sách kiểm tra dữ liệu. Nó mô tả ý nghĩa nghiệp vụ của hành động. Chẳng hạn, một yêu cầu có đủ trường bắt buộc vẫn có thể bị từ chối vì khách hàng vượt hạn mức tín dụng hoặc mặt hàng đã hết hàng. Những điều kiện này phụ thuộc vào trạng thái nghiệp vụ hiện tại.

### Ví dụ hợp đồng cho thao tác đặt hàng

Giả sử hệ thống có các quy tắc:

- Mã khách hàng không được để trống.
- Đơn hàng phải có ít nhất một dòng mặt hàng.
- Mã SKU của từng dòng phải có giá trị.
- Số lượng mỗi dòng phải là số nguyên dương.
- Đơn giá không được âm.
- Chỉ được xác nhận đơn khi tồn kho có thể đáp ứng toàn bộ số lượng.
- Nếu một dòng không đủ hàng, thao tác đặt hàng bị từ chối và không được giữ chỗ một phần.

Có thể chuyển chúng thành hợp đồng kiểm thử:

| Điều kiện | Dữ liệu kiểm tra | Kết quả mong đợi |
|---|---|---|
| Mã khách hàng bắt buộc | Mã rỗng hoặc chỉ có khoảng trắng | Từ chối với lỗi CUSTOMER_ID_REQUIRED |
| Đơn phải có mặt hàng | Danh sách dòng rỗng | Từ chối với lỗi ORDER_LINES_REQUIRED |
| SKU bắt buộc | Một dòng không có SKU | Từ chối với lỗi SKU_REQUIRED |
| Số lượng phải dương | Số lượng bằng 0 hoặc âm | Từ chối với lỗi QUANTITY_MUST_BE_POSITIVE |
| Đơn giá không âm | Đơn giá âm | Từ chối với lỗi UNIT_PRICE_INVALID |
| Tồn kho phải đủ | Số lượng yêu cầu vượt tồn kho | Từ chối với lỗi INSUFFICIENT_STOCK |
| Thành công | Dữ liệu hợp lệ và tồn kho đủ | Tạo đơn và giữ chỗ đúng số lượng |

Các mã lỗi trong bảng là ví dụ về hợp đồng. Dự án cần thống nhất tên mã, trường dữ liệu và cách ánh xạ lỗi trước khi xem chúng là giao diện ổn định.

## 2. Phân biệt lỗi dữ liệu với vi phạm quy tắc nghiệp vụ

Không phải mọi trường hợp từ chối đều cùng một loại. Việc phân loại giúp đặt kiểm tra đúng tầng và trả về thông tin phù hợp.

| Loại vấn đề | Ví dụ | Nơi thường kiểm tra | Cách phản hồi |
|---|---|---|---|
| Dữ liệu đầu vào không hợp lệ | Thiếu mã khách hàng, số lượng bằng 0 | Biên tiếp nhận yêu cầu hoặc đối tượng giá trị | Mã lỗi xác định trường và điều kiện sai |
| Vi phạm bất biến miền | Đối tượng đơn hàng được tạo với dòng hàng không hợp lệ | Constructor, factory hoặc aggregate | Từ chối tạo trạng thái không hợp lệ |
| Quy tắc nghiệp vụ không được đáp ứng | Tồn kho không đủ, khách hàng vượt hạn mức | Domain service, policy hoặc aggregate | Kết quả từ chối theo mã nghiệp vụ |
| Không được phép thực hiện | Người gọi không có quyền đặt hàng thay khách hàng | Tầng xác thực và phân quyền | Phản hồi quyền truy cập |
| Lỗi kỹ thuật | Cơ sở dữ liệu mất kết nối, dịch vụ ngoài timeout | Adapter hoặc hạ tầng | Lỗi vận hành có thể thử lại hoặc cần điều tra |

Ví dụ, số lượng bằng 0 là dữ liệu không hợp lệ vì nó không mô tả một yêu cầu giữ chỗ có ý nghĩa. Tồn kho không đủ là một kết quả nghiệp vụ: yêu cầu có cấu trúc hợp lệ nhưng hệ thống hiện không thể đáp ứng. Cơ sở dữ liệu không truy cập được là lỗi kỹ thuật, không phải lỗi người dùng cần sửa số lượng.

Tránh biến mọi lỗi thành một thông báo chung như “Yêu cầu không hợp lệ”. Người gọi cần phân biệt trường nào sai, quy tắc nào không được đáp ứng và khi nào nên thử lại.

## 3. Đưa quy tắc thành các điều kiện có thể kiểm thử

Một câu mô tả nghiệp vụ thường chứa nhiều điều kiện. Hãy tách thành các quy tắc nhỏ, mỗi quy tắc có đầu vào, điều kiện chấp nhận và kết quả từ chối rõ ràng.

Ví dụ câu “đơn hàng phải hợp lệ” quá rộng. Có thể viết lại thành:

1. Mã khách hàng sau khi loại bỏ khoảng trắng không được rỗng.
2. Danh sách dòng hàng phải tồn tại và có ít nhất một phần tử.
3. Mỗi dòng hàng phải có SKU.
4. Số lượng mỗi dòng phải lớn hơn 0.
5. Đơn giá tính bằng đơn vị tiền nhỏ nhất phải không âm.
6. Khi kiểm tra tồn kho, tổng nhu cầu theo SKU phải không vượt số lượng có thể bán.

Mỗi quy tắc có thể được chuyển thành một hoặc nhiều test. Các trường hợp biên cần được xác định từ chính điều kiện:

| Quy tắc | Giá trị biên cần xem xét |
|---|---|
| Mã không được rỗng | null, chuỗi rỗng, chỉ khoảng trắng, một ký tự hợp lệ |
| Danh sách phải có ít nhất một dòng | null, rỗng, một dòng |
| Số lượng phải lớn hơn 0 | -1, 0, 1 |
| Đơn giá không âm | -1, 0, 1 đơn vị tiền nhỏ nhất |
| Tồn kho phải đủ | tồn kho ít hơn 1, vừa đủ, nhiều hơn nhu cầu |

Không cần thử mọi số nguyên. Chọn các giá trị đại diện cho từng nhóm hành vi và các điểm chuyển giữa chấp nhận với từ chối.

### Tách điều kiện độc lập

Khi test một quy tắc, giữ các điều kiện khác ở trạng thái hợp lệ. Ví dụ, để kiểm tra số lượng bằng 0, hãy dùng khách hàng hợp lệ, SKU hợp lệ, đơn giá hợp lệ và tồn kho đủ. Như vậy, nếu test thất bại, nguyên nhân liên quan đến số lượng sẽ dễ nhận biết.

Sau đó, có thể viết một test tổng hợp để kiểm tra hệ thống báo nhiều lỗi đầu vào cùng lúc, nếu hợp đồng yêu cầu điều đó. Test cho một lỗi riêng và test cho nhiều lỗi cùng lúc phục vụ hai mục tiêu khác nhau.

## 4. Thiết kế mã lỗi ổn định và thông báo hữu ích

Thông báo lỗi có hai đối tượng sử dụng:

- Máy hoặc thành phần gọi cần một mã ổn định để phân nhánh và xử lý.
- Người dùng cần một câu ngắn, dễ hiểu, chỉ ra điều kiện cần sửa.

Vì vậy, nên tách **mã lỗi** khỏi **thông báo hiển thị**:

| Trường | Mục đích | Ví dụ |
|---|---|---|
| code | Định danh lỗi ổn định cho máy | QUANTITY_MUST_BE_POSITIVE |
| path | Chỉ vị trí dữ liệu bị lỗi | lines[0].quantity |
| message | Giải thích cho người dùng hoặc log | Số lượng phải lớn hơn 0. |
| details (nếu cần) | Giá trị hoặc giới hạn an toàn để hỗ trợ sửa lỗi | minimum: 1 |

Mã lỗi nên ổn định qua các lần sửa câu chữ hoặc dịch ngôn ngữ. Thông báo có thể được bản địa hóa, thay đổi theo giao diện hoặc lấy từ bộ tài nguyên ngôn ngữ. Không dùng nguyên văn message làm khóa logic vì câu chữ có thể thay đổi.

Một kiểu dữ liệu đơn giản:

~~~java
public record BusinessViolation(
    String code,
    String path,
    String message
) {}
~~~

Ví dụ một lỗi cho dòng hàng đầu tiên:

~~~java
new BusinessViolation(
    "QUANTITY_MUST_BE_POSITIVE",
    "lines[0].quantity",
    "Số lượng phải lớn hơn 0."
);
~~~

Thông báo tốt nên:

- Nói rõ điều kiện chưa đáp ứng.
- Chỉ ra trường hoặc đối tượng liên quan khi có thể.
- Gợi ý hành động sửa được, ví dụ “Nhập số lượng từ 1 trở lên”.
- Không tiết lộ thông tin bí mật, dữ liệu của người khác hoặc chi tiết hạ tầng.
- Không đổ lỗi cho người dùng bằng câu chữ mơ hồ hoặc mang tính phán xét.

Ví dụ, thay vì “Lỗi xử lý đơn hàng”, hãy trả về “Số lượng của mặt hàng P-1 phải từ 1 trở lên.” Tuy nhiên, nếu mã SKU nhạy cảm hoặc không nên lộ cho người gọi, chỉ hiển thị vị trí dòng hàng và điều kiện cần sửa.

## 5. Kiểm tra đầu vào ở biên và bảo vệ bất biến trong miền

Tầng tiếp nhận yêu cầu thường xử lý dữ liệu có thể thiếu hoặc sai định dạng. Nó có thể kiểm tra trường bắt buộc, kiểu dữ liệu, giới hạn kích thước và chuyển đổi thành kiểu miền.

Sau khi dữ liệu được chuyển thành đối tượng miền, bất biến cần được bảo vệ tại nơi tạo hoặc thay đổi đối tượng. Không nên dựa vào một form web hoặc một API duy nhất để giữ trạng thái hợp lệ, vì cùng một miền có thể được gọi từ nhiều kênh: REST API, message consumer, batch job hoặc tác vụ nội bộ.

Ví dụ, một dòng hàng hợp lệ có thể được biểu diễn bằng kiểu miền:

~~~java
public record OrderLine(String sku, int quantity, long unitPriceCents) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPriceCents < 0) {
            throw new IllegalArgumentException("unit price must not be negative");
        }
    }
}
~~~

Đây là ví dụ về bất biến của kiểu miền. Khi một OrderLine đã được tạo, các trường của nó không thể biểu diễn số lượng bằng 0 hoặc đơn giá âm. Tầng tiếp nhận yêu cầu vẫn có thể kiểm tra trước và chuyển các điều kiện này thành lỗi có path rõ ràng cho giao diện.

Tránh kiểm tra cùng một quy tắc ở quá nhiều nơi với các cách diễn giải khác nhau. Hãy xác định một nguồn chân lý cho quy tắc miền, sau đó các tầng ngoài có thể gọi lại hoặc ánh xạ kết quả của nó.

## 6. Ví dụ JUnit 5: kiểm thử hợp đồng của bộ xác thực

Giả sử API tiếp nhận một bản nháp đơn hàng. Ta muốn bộ xác thực trả về danh sách vi phạm có mã và đường dẫn xác định.

Các kiểu dữ liệu minh họa:

~~~java
import java.util.List;

public record OrderDraft(String customerId, List<OrderLineDraft> lines) {}

public record OrderLineDraft(String sku, int quantity, long unitPriceCents) {}
~~~

Một bộ xác thực có thể kiểm tra dữ liệu đầu vào trước khi tạo đối tượng miền:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class OrderDraftValidator {
    public List<BusinessViolation> validate(OrderDraft draft) {
        List<BusinessViolation> violations = new ArrayList<>();

        if (draft == null) {
            violations.add(new BusinessViolation(
                "ORDER_REQUIRED", "order", "Thông tin đơn hàng là bắt buộc."
            ));
            return List.copyOf(violations);
        }

        if (draft.customerId() == null || draft.customerId().isBlank()) {
            violations.add(new BusinessViolation(
                "CUSTOMER_ID_REQUIRED",
                "customerId",
                "Mã khách hàng là bắt buộc."
            ));
        }

        if (draft.lines() == null || draft.lines().isEmpty()) {
            violations.add(new BusinessViolation(
                "ORDER_LINES_REQUIRED",
                "lines",
                "Đơn hàng phải có ít nhất một mặt hàng."
            ));
            return List.copyOf(violations);
        }

        for (int index = 0; index < draft.lines().size(); index++) {
            OrderLineDraft line = draft.lines().get(index);
            String prefix = "lines[" + index + "]";

            if (line == null) {
                violations.add(new BusinessViolation(
                    "ORDER_LINE_REQUIRED",
                    prefix,
                    "Dòng mặt hàng không được để trống."
                ));
                continue;
            }

            if (line.sku() == null || line.sku().isBlank()) {
                violations.add(new BusinessViolation(
                    "SKU_REQUIRED",
                    prefix + ".sku",
                    "Mã mặt hàng là bắt buộc."
                ));
            }
            if (line.quantity() <= 0) {
                violations.add(new BusinessViolation(
                    "QUANTITY_MUST_BE_POSITIVE",
                    prefix + ".quantity",
                    "Số lượng phải lớn hơn 0."
                ));
            }
            if (line.unitPriceCents() < 0) {
                violations.add(new BusinessViolation(
                    "UNIT_PRICE_INVALID",
                    prefix + ".unitPriceCents",
                    "Đơn giá không được âm."
                ));
            }
        }

        return List.copyOf(violations);
    }
}
~~~

Trong ví dụ này, thứ tự lỗi được xác định: lỗi ở đơn hàng trước, sau đó đến từng dòng theo thứ tự đầu vào và các trường theo thứ tự SKU, số lượng, đơn giá. Nếu thứ tự là một phần của hợp đồng API, cần giữ quy tắc này ổn định và kiểm tra bằng test. Nếu thứ tự không quan trọng, test nên so sánh tập mã lỗi thay vì phụ thuộc vào thứ tự danh sách.

### Test cho một quy tắc cụ thể

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderDraftValidatorTest {
    private final OrderDraftValidator validator = new OrderDraftValidator();

    @Test
    void rejectsZeroQuantityWithFieldPathAndStableCode() {
        OrderDraft draft = new OrderDraft(
            "customer-7",
            List.of(new OrderLineDraft("P-1", 0, 10_000L))
        );

        List<BusinessViolation> violations = validator.validate(draft);

        assertEquals(
            List.of(new BusinessViolation(
                "QUANTITY_MUST_BE_POSITIVE",
                "lines[0].quantity",
                "Số lượng phải lớn hơn 0."
            )),
            violations
        );
    }
}
~~~

Test xác minh đồng thời mã lỗi, đường dẫn và thông báo. Ba trường này cùng mô tả một vi phạm hợp đồng: số lượng của dòng đầu tiên không hợp lệ.

### Test các giá trị biên bằng parameterized test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class OrderQuantityValidationTest {
    private final OrderDraftValidator validator = new OrderDraftValidator();

    @ParameterizedTest
    @ValueSource(ints = {0, -1, -10})
    void rejectsNonPositiveQuantity(int quantity) {
        OrderDraft draft = new OrderDraft(
            "customer-7",
            List.of(new OrderLineDraft("P-1", quantity, 10_000L))
        );

        List<BusinessViolation> violations = validator.validate(draft);

        assertEquals(
            "QUANTITY_MUST_BE_POSITIVE",
            violations.get(0).code()
        );
        assertEquals("lines[0].quantity", violations.get(0).path());
    }
}
~~~

Nên bổ sung một test cho số lượng 1 để xác minh giá trị hợp lệ nhỏ nhất được chấp nhận:

~~~java
@Test
void acceptsMinimumPositiveQuantity() {
    OrderDraft draft = new OrderDraft(
        "customer-7",
        List.of(new OrderLineDraft("P-1", 1, 10_000L))
    );

    assertEquals(List.of(), validator.validate(draft));
}
~~~

Các test này bảo vệ cả phía từ chối lẫn phía chấp nhận của ranh giới.

## 7. Kiểm thử nhiều vi phạm cùng lúc

Một hợp đồng có thể yêu cầu trả về tất cả lỗi dữ liệu trong một lần gửi, để người dùng sửa nhiều trường cùng lúc. Nếu đó là hành vi được yêu cầu, hãy viết test cho nó một cách rõ ràng:

~~~java
@Test
void reportsIndependentErrorsForCustomerAndOrderLine() {
    OrderDraft draft = new OrderDraft(
        " ",
        List.of(new OrderLineDraft("", 0, -1L))
    );

    List<String> codes = validator.validate(draft).stream()
        .map(BusinessViolation::code)
        .toList();

    assertEquals(
        List.of(
            "CUSTOMER_ID_REQUIRED",
            "SKU_REQUIRED",
            "QUANTITY_MUST_BE_POSITIVE",
            "UNIT_PRICE_INVALID"
        ),
        codes
    );
}
~~~

Test này chỉ phù hợp nếu hợp đồng yêu cầu thu thập các lỗi độc lập cùng lúc và quy định thứ tự. Nếu API chỉ cam kết trả về một lỗi đầu tiên, hãy kiểm tra đúng quy tắc đó thay vì tự ý thay đổi hành vi.

Không nên tiếp tục kiểm tra những trường phụ thuộc vào một đối tượng không tồn tại. Ví dụ, nếu danh sách dòng hàng rỗng, không thể có lỗi số lượng của một dòng. Bộ xác thực ở trên dừng sau lỗi ORDER_LINES_REQUIRED vì không có dòng để kiểm tra.

## 8. TDD dẫn dắt hợp đồng và thông báo lỗi

Hãy phát triển từng quy tắc theo chu trình:

### Red — viết test từ câu hợp đồng

Chọn một điều kiện cụ thể, ví dụ: “Số lượng phải lớn hơn 0”. Viết test cho số lượng bằng 0 và kỳ vọng mã lỗi QUANTITY_MUST_BE_POSITIVE tại lines[0].quantity. Chạy test để quan sát thất bại.

Test cần xác minh điều mà người gọi có thể dựa vào: mã lỗi và đường dẫn. Nếu message là một phần của hợp đồng hiển thị đã được thống nhất, kiểm tra cả message.

### Green — triển khai đủ để đáp ứng quy tắc

Thêm điều kiện kiểm tra số lượng và tạo vi phạm tương ứng. Không cần xây dựng một framework validation tổng quát nếu mới chỉ có một quy tắc và một bộ xác thực nhỏ.

Sau đó thêm test cho số lượng âm, số lượng dương nhỏ nhất và các trường liên quan. Khi test mới xuất hiện, mở rộng mã theo hợp đồng đã mô tả.

### Refactor — gom quy tắc và làm rõ thông báo

Khi test xanh, có thể trích xuất hàm tạo vi phạm, đặt tên mã lỗi thành hằng số hoặc tách validator theo nhóm trách nhiệm nếu cần. Chạy lại test sau mỗi thay đổi để xác nhận mã lỗi, đường dẫn và hành vi chấp nhận/từ chối không đổi.

Không refactor bằng cách gom mọi lỗi vào một mã chung hoặc thay thông báo cụ thể thành một câu mơ hồ. Thiết kế tốt phải giúp người gọi phân biệt được các trường hợp mà hợp đồng nghiệp vụ phân biệt.

## 9. Ánh xạ lỗi nghiệp vụ ra API

Miền nghiệp vụ không nên phụ thuộc trực tiếp vào HTTP status hoặc cấu trúc JSON của một framework. Domain có thể trả về mã lỗi và thông tin liên quan; tầng API quyết định cách trình bày chúng cho client.

Ví dụ ánh xạ:

| Mã miền | Ý nghĩa | Phản hồi HTTP thường dùng |
|---|---|---|
| CUSTOMER_ID_REQUIRED | Thiếu mã khách hàng | 400 Bad Request |
| QUANTITY_MUST_BE_POSITIVE | Số lượng không hợp lệ | 400 Bad Request |
| INSUFFICIENT_STOCK | Tồn kho hiện không đủ | 409 Conflict |
| CREDIT_LIMIT_EXCEEDED | Vượt hạn mức tín dụng | 409 Conflict hoặc mã theo hợp đồng API |
| FORBIDDEN_OPERATION | Không có quyền thực hiện | 403 Forbidden |
| DEPENDENCY_UNAVAILABLE | Dịch vụ phụ thuộc tạm thời không sẵn sàng | 503 Service Unavailable |

Đây là ánh xạ tham khảo; API của sản phẩm cần định nghĩa nhất quán theo giao thức và yêu cầu tích hợp. Điều quan trọng là không biến mã HTTP thành mã nghiệp vụ bên trong domain.

Một response lỗi có thể có dạng:

~~~json
{
  "code": "QUANTITY_MUST_BE_POSITIVE",
  "message": "Số lượng phải lớn hơn 0.",
  "path": "lines[0].quantity"
}
~~~

Client có thể dùng code để chọn cách xử lý và dùng message để hiển thị. Nếu hỗ trợ nhiều ngôn ngữ, API có thể trả mã và tham số để client tra thông báo đã bản địa hóa.

## 10. Thứ tự kiểm tra và tính nhất quán của lỗi

Khi một yêu cầu có nhiều lỗi, thứ tự và số lượng lỗi trả về có thể ảnh hưởng đến trải nghiệm người dùng và tính tương thích của API. Hãy xác định rõ:

- Trả lỗi đầu tiên hay tất cả lỗi độc lập?
- Có bỏ qua kiểm tra trường con khi đối tượng cha thiếu không?
- Thứ tự lỗi có ổn định không?
- Một lỗi có thể chứa nhiều đường dẫn hay mỗi lỗi chỉ gắn một đường dẫn?
- Message được tạo ở domain, application hay presentation layer?

Ví dụ, nếu customerId rỗng và lines rỗng, bộ xác thực có thể trả hai lỗi độc lập. Nếu toàn bộ request là null, chỉ trả ORDER_REQUIRED vì không có trường con để kiểm tra.

Không nên để thứ tự lỗi phụ thuộc vào HashMap hoặc thứ tự duyệt không được đảm bảo nếu client dựa vào thứ tự đó. Nếu thứ tự không có ý nghĩa, tài liệu API cần nói rõ và test nên so sánh tập mã lỗi.

## 11. Tránh những sai lầm thường gặp

**Đặt quy tắc chỉ ở giao diện.** API, message consumer hoặc batch job có thể bỏ qua giao diện. Bất biến miền cần được bảo vệ tại nơi tạo hoặc thay đổi đối tượng miền.

**Trộn lỗi nghiệp vụ với lỗi kỹ thuật.** Hết tồn kho là kết quả nghiệp vụ; database timeout là lỗi kỹ thuật. Hai trường hợp có cách xử lý và khả năng thử lại khác nhau.

**Dùng message làm mã lỗi.** Câu chữ có thể đổi hoặc được dịch. Dùng mã ổn định cho logic và message cho người đọc.

**Trả thông báo quá chung chung.** “Có lỗi xảy ra” không giúp người dùng sửa dữ liệu. Cung cấp trường, điều kiện và hành động cần thiết khi an toàn.

**Tiết lộ chi tiết nội bộ.** Không đưa stack trace, tên bảng, câu SQL, token hoặc dữ liệu nhạy cảm vào thông báo cho người dùng.

**Kiểm tra quá nhiều điều kiện trong một test.** Nếu muốn xác định lỗi số lượng, giữ các trường khác hợp lệ. Dùng test riêng cho từng quy tắc và test tổng hợp khi hợp đồng yêu cầu nhiều lỗi cùng lúc.

**Bỏ qua phía hợp lệ của ranh giới.** Test từ chối số lượng 0 cần đi cùng test chấp nhận số lượng 1.

**Thay đổi hợp đồng lỗi mà không cập nhật test.** Mã lỗi, đường dẫn và cấu trúc response có thể được client sử dụng. Thay đổi chúng cần được xem như thay đổi giao diện.

## 12. Quy trình thực hành

Khi triển khai một hành vi nghiệp vụ mới:

1. Đọc yêu cầu và viết hợp đồng thành tiền điều kiện, bất biến và hậu điều kiện.
2. Tách từng quy tắc thành điều kiện chấp nhận và điều kiện từ chối.
3. Xác định tầng chịu trách nhiệm kiểm tra: biên yêu cầu, kiểu miền, aggregate, policy hay adapter.
4. Chọn dữ liệu đại diện, giá trị biên và trường hợp kết hợp.
5. Định nghĩa mã lỗi ổn định, đường dẫn và thông báo phù hợp với người nhận.
6. Viết test JUnit 5 cho một quy tắc và quan sát Red.
7. Viết mã tối thiểu để đạt Green, sau đó thêm test cho các trường hợp liên quan.
8. Refactor cách tổ chức validator và thông báo mà vẫn giữ hợp đồng.
9. Kiểm tra cách tầng API ánh xạ lỗi miền thành response.
10. Chạy các test đơn vị, tích hợp và hợp đồng liên quan theo pipeline của dự án.

## 13. Danh sách tự kiểm tra

- [ ] Quy tắc nghiệp vụ được diễn đạt thành điều kiện có thể quan sát.
- [ ] Tiền điều kiện, bất biến và hậu điều kiện được phân biệt rõ.
- [ ] Mỗi điều kiện có dữ liệu hợp lệ, không hợp lệ và giá trị biên phù hợp.
- [ ] Test cô lập từng điều kiện quan trọng khi cần chẩn đoán chính xác.
- [ ] Mã lỗi ổn định và không phụ thuộc vào câu chữ hiển thị.
- [ ] Đường dẫn lỗi trỏ đúng trường hoặc đối tượng liên quan.
- [ ] Thông báo lỗi dễ hiểu, có thể hành động và không tiết lộ thông tin nhạy cảm.
- [ ] Lỗi nghiệp vụ được phân biệt với lỗi quyền truy cập và lỗi kỹ thuật.
- [ ] Bất biến được bảo vệ trong miền, không chỉ ở giao diện.
- [ ] Test xác minh cả trường hợp bị từ chối và trường hợp hợp lệ tại ranh giới.
- [ ] Thứ tự hoặc số lượng lỗi được kiểm tra đúng theo hợp đồng.
- [ ] Tầng API ánh xạ lỗi miền theo một quy ước nhất quán.

Khi điều kiện hợp lệ và thông báo lỗi được dẫn dắt từ hợp đồng nghiệp vụ, test trở thành tài liệu có thể chạy của những cam kết mà hệ thống phải giữ. Viết test trước cho từng điều kiện, kiểm tra các ranh giới và xác minh mã lỗi ổn định giúp nhóm phát hiện sai lệch sớm, giữ trạng thái miền hợp lệ và cung cấp phản hồi rõ ràng cho người dùng cũng như các thành phần tích hợp.
