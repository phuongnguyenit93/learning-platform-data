# Vai trò của TDD và giới hạn đối với việc tạo ra thiết kế tốt

Test-Driven Development (TDD) giúp thiết kế phần mềm thông qua một vòng phản hồi ngắn: viết kiểm thử cho hành vi mong đợi, triển khai vừa đủ để kiểm thử đạt rồi cải thiện cấu trúc mã. Khi một thành phần phải được gọi từ kiểm thử, giao diện của nó cần đủ rõ để sử dụng; khi cần thay thế một phụ thuộc, ranh giới giữa các thành phần trở nên dễ nhìn thấy hơn. Những áp lực này thường khuyến khích thiết kế có tính đóng gói, trách nhiệm rõ ràng và phụ thuộc có thể kiểm soát.

Tuy vậy, **TDD không tự động tạo ra thiết kế tốt**. Kiểm thử có thể mô tả sai yêu cầu, chỉ bao phủ một phần hành vi hoặc bị gắn chặt với chi tiết triển khai. Một bộ kiểm thử xanh không chứng minh kiến trúc có khả năng mở rộng, hiệu năng đạt yêu cầu, hệ thống an toàn hay mô hình miền nghiệp vụ hợp lý. TDD cung cấp phản hồi và công cụ để cải thiện thiết kế; chất lượng cuối cùng vẫn phụ thuộc vào cách nhóm phân tích yêu cầu, đánh giá trade-off và thực hiện refactor.

## 1. TDD tác động đến thiết kế như thế nào?

Trong TDD, kiểm thử được viết trước mã sản phẩm. Vì kiểm thử là một người sử dụng đầu tiên của mã, nó tạo ra một góc nhìn bên ngoài về API: người viết kiểm thử cần biết cách tạo đối tượng, gọi hành vi và quan sát kết quả. Nếu việc sử dụng quá phức tạp, đó có thể là tín hiệu thiết kế đang khó dùng.

Chu trình Red–Green–Refactor tạo ra ba dạng phản hồi:

1. **Red:** Kiểm thử thể hiện một hành vi cụ thể và cho thấy hành vi đó chưa được đáp ứng. Việc phải diễn đạt đầu vào, điều kiện và kết quả giúp làm rõ hợp đồng của thành phần.
2. **Green:** Mã được bổ sung vừa đủ để đáp ứng hành vi. Nhóm có thể trì hoãn các quyết định tổng quát chưa có bằng chứng.
3. **Refactor:** Khi kiểm thử vẫn bảo vệ hành vi, nhóm cải thiện tên gọi, ranh giới, cấu trúc và cách tổ chức phụ thuộc.

Vòng lặp nhỏ làm giảm khoảng cách giữa quyết định thiết kế và phản hồi. Một thay đổi nhỏ thường dễ hiểu và dễ khoanh vùng lỗi hơn một thay đổi lớn được thực hiện trước khi có kiểm thử.

## 2. Những đóng góp thường thấy của TDD đối với thiết kế

### 2.1. Làm rõ giao diện và hợp đồng hành vi

Khi viết kiểm thử trước, người phát triển phải sử dụng thành phần như một người gọi thực sự. Kiểm thử cần biết phương thức nào tồn tại, tham số có ý nghĩa gì và kết quả được quan sát ra sao. Điều này thường khuyến khích API nhỏ, tên gọi mô tả hành vi và hợp đồng rõ ràng.

Ví dụ, yêu cầu “đơn hàng từ 500.000 đồng được miễn phí vận chuyển” có thể được mô tả qua một hành vi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void chargesStandardFeeBelowThreshold() {
        var policy = new ShippingFeePolicy();

        assertEquals(30_000L, policy.feeFor(499_999L));
    }

    @Test
    void waivesFeeAtThreshold() {
        var policy = new ShippingFeePolicy();

        assertEquals(0L, policy.feeFor(500_000L));
    }
}
```

Hai kiểm thử giúp xác định giao diện `feeFor` và hai kết quả quan sát được. Chúng cũng đặt ra câu hỏi về giá trị âm, đơn hàng bằng 0 và trường hợp ngay trên ngưỡng. Từ những ví dụ này, nhóm có thể triển khai một chính sách nhỏ, dễ đọc và bổ sung các trường hợp biên khi yêu cầu được làm rõ.

### 2.2. Khuyến khích trách nhiệm rõ và tính kết dính cao

Khi một lớp khó kiểm thử vì nó vừa tính toán, truy cập cơ sở dữ liệu, gửi email và đọc đồng hồ hệ thống, kiểm thử thường phải dựng nhiều điều kiện phụ trợ. Điều đó có thể chỉ ra rằng lớp đang đảm nhận nhiều lý do thay đổi khác nhau.

TDD tạo cơ hội nhận ra các nhóm hành vi có thể tách riêng:

- Quy tắc nghiệp vụ thuần túy có thể được kiểm tra trực tiếp bằng đầu vào và đầu ra.
- Truy cập dữ liệu có thể nằm sau một repository hoặc gateway.
- Gửi thông báo có thể được giao cho một thành phần riêng.
- Thời gian hiện tại có thể được cung cấp qua một clock để kiểm thử có thể kiểm soát.

Việc tách này có thể tăng tính kết dính bên trong từng thành phần và làm rõ trách nhiệm. Tuy nhiên, không nên tách lớp chỉ để mỗi lớp có một phương thức hoặc để làm cho kiểm thử dễ viết hơn. Ranh giới cần phản ánh khái niệm và lý do thay đổi có ý nghĩa.

### 2.3. Làm lộ phụ thuộc và tạo điểm thay thế

Một thành phần có thể được kiểm thử độc lập khi các phụ thuộc của nó được truyền vào hoặc được kiểm soát. Constructor injection là một cách phổ biến để thể hiện phụ thuộc rõ ràng:

```java
final class Order {
    // Mô hình miền đơn giản, các thuộc tính được lược giản trong ví dụ.
}

interface InventoryGateway {
    boolean hasStock(String sku, int quantity);
}

interface OrderRepository {
    void save(Order order);
}

final class OrderService {
    private final InventoryGateway inventory;
    private final OrderRepository orders;

    OrderService(InventoryGateway inventory, OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    // Các hành vi đặt hàng được bổ sung theo yêu cầu và kiểm thử.
}
```

Nhìn vào constructor, người đọc biết `OrderService` cần kiểm tra tồn kho và lưu đơn hàng. Trong kiểm thử đơn vị, có thể truyền fake hoặc stub thay cho hệ thống kho và repository thật. Trong ứng dụng, có thể truyền adapter kết nối dịch vụ và cơ sở dữ liệu.

Điểm thay thế này hữu ích khi phụ thuộc chậm, không ổn định hoặc nằm ngoài phạm vi kiểm thử hiện tại. Nhưng abstraction chỉ nên được tạo khi nó diễn đạt một ranh giới có ý nghĩa. Tạo interface cho mọi lớp chỉ để có thể mock có thể làm hệ thống nhiều lớp trung gian và khó lần theo luồng gọi.

### 2.4. Hỗ trợ thay đổi cấu trúc an toàn

Khi bộ kiểm thử bảo vệ hành vi quan trọng, nhóm có thể đổi tên, di chuyển phương thức, tách lớp hoặc thay cấu trúc dữ liệu và chạy lại kiểm thử để phát hiện thay đổi ngoài ý muốn.

Điều này đặc biệt hữu ích khi:

- Trích xuất quy tắc nghiệp vụ khỏi một service lớn.
- Đổi một hàm dài thành các bước có tên rõ ràng.
- Thay cấu trúc dữ liệu nội bộ nhưng giữ nguyên API quan sát được.
- Thay cách tạo phụ thuộc hoặc cách tổ chức adapter.
- Loại bỏ trùng lặp sau khi có đủ ví dụ để hiểu quy tắc chung.

Kiểm thử giúp refactor có phản hồi nhanh, nhưng không tự xác nhận rằng cấu trúc mới tốt hơn. Sau khi kiểm thử đạt, vẫn cần đánh giá độ rõ, độ phức tạp, ranh giới và chi phí bảo trì.

## 3. Từ kiểm thử đến thiết kế: một ví dụ tiến triển

Giả sử `CheckoutService` đang xử lý toàn bộ luồng thanh toán và có một đoạn tính phí vận chuyển nằm giữa nhiều bước khác. Khi thêm chính sách miễn phí vận chuyển, nhóm có thể bắt đầu bằng các ví dụ cụ thể cho quy tắc phí.

**Bước đầu:** Viết kiểm thử cho mức phí dưới ngưỡng và miễn phí tại ngưỡng. Những kiểm thử này cho thấy quy tắc có thể được biểu diễn bằng một hàm nhận tổng tiền và trả về phí.

**Bước tiếp theo:** Bổ sung kiểm thử cho tổng tiền âm và giá trị ngay trên ngưỡng. Khi các ví dụ xác nhận một quy tắc độc lập, nhóm có thể trích xuất `ShippingFeePolicy` khỏi `CheckoutService`.

**Sau đó:** `CheckoutService` sử dụng chính sách để tính phí. Nếu chính sách chỉ cần dữ liệu đầu vào và không có phụ thuộc bên ngoài, không nhất thiết phải tạo interface. Nếu nhiều cách tính phí khác nhau thực sự được lựa chọn theo cấu hình hoặc theo vùng giao hàng, lúc đó một hợp đồng chung có thể hữu ích.

Ví dụ triển khai đơn giản sau khi các kiểm thử đã xác định hợp đồng:

```java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        return orderTotal >= FREE_SHIPPING_THRESHOLD ? 0L : STANDARD_FEE;
    }
}
```

TDD không bắt buộc nhóm phải tạo ra đúng lớp này. Nếu dự án chỉ có một chỗ dùng và quy tắc quá nhỏ, một phương thức riêng trong lớp hiện tại có thể vẫn phù hợp. Giá trị của TDD nằm ở việc đưa ra ví dụ, phản hồi và cơ hội đánh giá thiết kế ở từng bước.

## 4. TDD không bảo đảm thiết kế tốt

### 4.1. Kiểm thử có thể mã hóa yêu cầu sai

TDD chỉ có thể bảo vệ điều được diễn đạt trong kiểm thử. Nếu người viết hiểu sai chính sách, thiếu ví dụ hoặc tự đặt expected, mã có thể được phát triển rất đúng theo một yêu cầu sai.

Ví dụ, nếu nhóm hiểu ngưỡng miễn phí vận chuyển là “lớn hơn 500.000” thay vì “từ 500.000 trở lên”, kiểm thử có thể củng cố sai khác ở đúng giá trị biên. Cần xác nhận tiêu chí chấp nhận và ví dụ với người hiểu nghiệp vụ. Khi yêu cầu thay đổi, cập nhật kiểm thử dựa trên quyết định mới.

### 4.2. Bộ kiểm thử có thể chỉ bao phủ một phần hành vi

Kiểm thử xanh chỉ nói rằng các trường hợp đã chạy đều đạt. Nó không chứng minh mọi đầu vào, mọi trạng thái hay mọi tương tác đều đúng. Một bộ kiểm thử có thể bỏ sót:

- Giá trị biên, dữ liệu bất thường và trạng thái không hợp lệ.
- Lỗi mạng, timeout, mất kết nối hoặc phản hồi không đúng định dạng.
- Tình huống đồng thời, tranh chấp cập nhật và thứ tự sự kiện.
- Hành vi khôi phục sau lỗi hoặc retry.
- Các yêu cầu hiệu năng, bảo mật, khả năng truy cập và vận hành.

Hãy kết hợp kiểm thử đơn vị với kiểm thử tích hợp, kiểm thử hệ thống, kiểm thử chấp nhận và các phương pháp kiểm tra phù hợp với rủi ro.

### 4.3. Kiểm thử có thể bị gắn chặt với chi tiết triển khai

Nếu kiểm thử xác minh thứ tự gọi phương thức nội bộ, tên lớp riêng tư hoặc số lần một helper được gọi dù những điều đó không thuộc hợp đồng, refactor có thể làm kiểm thử thất bại trong khi người dùng vẫn quan sát cùng hành vi.

Ví dụ, nếu yêu cầu chỉ nói “đơn hàng hợp lệ được lưu”, kiểm thử nên xác nhận kết quả lưu qua ranh giới phù hợp. Nó không nhất thiết cần khẳng định `validate`, `calculateTotal` và `normalize` phải được gọi theo một thứ tự nội bộ cụ thể.

Hãy ưu tiên kiểm thử qua API công khai và kết quả có ý nghĩa. Xác minh tương tác khi tương tác đó là một phần của hợp đồng, chẳng hạn bảo đảm không gửi lệnh giao hàng khi thanh toán thất bại.

### 4.4. Mock quá mức có thể tạo thiết kế méo mó

Mock giúp cô lập phụ thuộc, nhưng lạm dụng có thể làm kiểm thử phản ánh cách mã được viết thay vì hành vi. Một lớp có quá nhiều phụ thuộc và cần nhiều mock để khởi tạo có thể đang có trách nhiệm quá rộng. Ngược lại, tạo nhiều interface chỉ để mock có thể làm kiến trúc phức tạp mà không mang lại ranh giới hữu ích.

Hãy cân nhắc loại test double phù hợp:

- **Stub:** Cung cấp câu trả lời cố định để kiểm tra một nhánh xử lý.
- **Fake:** Cung cấp triển khai đơn giản có thể hoạt động, chẳng hạn repository trong bộ nhớ.
- **Mock:** Ghi nhận tương tác để xác nhận lời gọi có ý nghĩa đối với hợp đồng.

Không cần thay thế mọi đối tượng. Dùng đối tượng thật cho các value object hoặc logic thuần túy khi điều đó làm kiểm thử rõ hơn. Khi cần xác minh tích hợp thật, viết kiểm thử tích hợp thay vì dựa vào mock để kết luận rằng kết nối hoạt động.

### 4.5. TDD không tự chọn được kiến trúc phù hợp

TDD giúp phát triển từng hành vi, nhưng không tự quyết định hệ thống nên dùng modular monolith, microservices, event-driven architecture hay một cấu trúc khác. Những quyết định đó phụ thuộc vào quy mô, ranh giới tổ chức, dữ liệu, vận hành, độ trễ, khả năng chịu lỗi và nhiều ràng buộc khác.

Một nhóm có thể viết rất nhiều kiểm thử đơn vị xanh cho từng service nhưng vẫn gặp lỗi ở giao tiếp giữa service, tính nhất quán dữ liệu hoặc triển khai. Cần kiểm thử hợp đồng, kiểm thử tích hợp, thử nghiệm tải và đánh giá kiến trúc để kiểm tra những thuộc tính nằm ngoài phạm vi của unit tests.

### 4.6. Tối ưu cho kiểm thử có thể làm yếu yêu cầu khác

Thiết kế dễ kiểm thử không đồng nghĩa với thiết kế tốt trong mọi khía cạnh. Ví dụ, thay một thao tác nguyên tử bằng nhiều bước công khai để dễ mock có thể làm lộ trạng thái trung gian hoặc tạo lỗi đồng thời. Tách một phương thức nhỏ thành nhiều lớp chỉ để mỗi lớp có thể kiểm thử riêng cũng có thể làm luồng nghiệp vụ khó hiểu.

Hãy xem testability là một thuộc tính thiết kế quan trọng, cùng với tính đúng đắn, hiệu năng, bảo mật, độ tin cậy, khả năng quan sát và khả năng vận hành. Không hy sinh một yêu cầu quan trọng khác chỉ để kiểm thử đơn vị dễ viết hơn.

## 5. Các kiểu thiết kế kém vẫn có thể có bộ kiểm thử xanh

| Vấn đề thiết kế | Vì sao TDD không tự loại bỏ được | Cách đánh giá bổ sung |
|---|---|---|
| God object hoặc lớp quá lớn | Kiểm thử có thể chỉ xác nhận các hành vi đã được triển khai trong lớp đó | Xem xét trách nhiệm, lý do thay đổi và độ kết dính. |
| Abstraction quá sớm | Các kiểm thử ban đầu có thể được viết quanh abstraction chưa có đủ ví dụ | So sánh nhiều trường hợp thực tế; áp dụng YAGNI và Rule of Three như heuristic. |
| Abstraction sai khái niệm | Kiểm thử có thể xác nhận một API chung nhưng không phát hiện tên hoặc ranh giới miền sai | Đánh giá mô hình miền cùng chuyên gia nghiệp vụ. |
| Coupling cao qua mock | Test có thể đạt nhưng phụ thuộc chặt vào tương tác nội bộ | Xem lại số lượng phụ thuộc và kiểm thử ở ranh giới thật. |
| Logic trùng lặp | Mỗi bản sao có thể có kiểm thử riêng và đều xanh | Tìm quy tắc phải thay đổi cùng nhau; quyết định có nên trích xuất. |
| Hiệu năng kém | Kiểm thử chức năng thường không đo thời gian hoặc mức sử dụng tài nguyên | Benchmark, profiling và kiểm thử tải. |
| Lỗi đồng thời | Kiểm thử tuần tự không tái hiện mọi lịch thực thi | Kiểm thử concurrency, stress và phân tích đồng bộ. |
| Rủi ro bảo mật | Kiểm thử thông thường có thể không mô hình hóa tác nhân tấn công | Threat modeling, kiểm thử bảo mật và review quyền truy cập. |

## 6. Kết hợp TDD với các hoạt động thiết kế khác

Để có thiết kế tốt, hãy đặt TDD trong một quy trình kỹ thuật rộng hơn.

### Phân tích miền và làm rõ yêu cầu

Trước hoặc trong khi viết kiểm thử, làm rõ thuật ngữ, quy tắc bất biến, trạng thái, trường hợp biên và tiêu chí chấp nhận. Ví dụ cụ thể giúp người liên quan phát hiện cách hiểu khác nhau trước khi giả định đó trở thành mã.

### Refactoring có chủ đích

Sau khi kiểm thử đạt, đánh giá tên gọi, ranh giới, độ kết dính, coupling, trùng lặp và độ phức tạp. Chọn một thay đổi nhỏ, chạy lại kiểm thử và đọc mã sau thay đổi. Không coi số lượng dòng giảm hoặc số lớp tăng là thước đo chất lượng.

### Kiểm thử ở nhiều cấp độ

| Cấp độ | Điều được xác minh | Ví dụ |
|---|---|---|
| Unit | Quy tắc nhỏ và hành vi của một đơn vị trong điều kiện kiểm soát | Tính phí vận chuyển theo ngưỡng. |
| Integration | Sự phối hợp giữa các thành phần hoặc với hạ tầng | Repository ghi và đọc đơn hàng từ cơ sở dữ liệu kiểm thử. |
| System | Luồng ứng dụng đã tích hợp | Tạo đơn hàng qua API và kiểm tra phản hồi cùng dữ liệu đã lưu. |
| Acceptance | Hành vi đáp ứng tiêu chí nghiệp vụ của người dùng | Khách hàng thấy phí vận chuyển bằng 0 khi đủ điều kiện. |

TDD thường tạo phản hồi nhanh nhất ở cấp độ đơn vị, nhưng tư duy test-first có thể áp dụng ở các cấp độ rộng hơn. Hãy giữ số lượng kiểm thử hệ thống phù hợp với rủi ro và chi phí chạy.

### Review thiết kế và kiến trúc

Code review có thể đánh giá liệu abstraction có đúng khái niệm, phụ thuộc có hợp lý và thay đổi có phù hợp với kiến trúc. Với quyết định lớn, cần ghi nhận trade-off và kiểm chứng bằng prototype, đo đạc hoặc thử nghiệm. Bộ kiểm thử xanh không thay thế việc đánh giá này.

### Đánh giá thuộc tính phi chức năng

Xác định yêu cầu về độ trễ, thông lượng, bảo mật, độ sẵn sàng, khả năng phục hồi, khả năng quan sát và khả năng mở rộng. Dùng benchmark, load test, security review, chaos testing hoặc các phương pháp phù hợp. Những yêu cầu này cần tiêu chí đo được riêng.

## 7. Cách đánh giá TDD có đang giúp thiết kế tốt hơn không

Không nên chỉ đánh giá bằng số lượng test hoặc code coverage. Có thể quan sát các tín hiệu sau qua nhiều vòng phát triển:

- Một hành vi mới có thể được thêm vào mà không phải sửa nhiều thành phần không liên quan.
- Tên lớp, phương thức và abstraction có diễn đạt đúng khái niệm nghiệp vụ không.
- Các phụ thuộc quan trọng có được thể hiện rõ và có ranh giới hợp lý không.
- Kiểm thử có chạy nhanh, độc lập và báo lỗi dễ hiểu không.
- Refactor có thể thực hiện từng bước với rủi ro được kiểm soát không.
- Thay đổi ở một quy tắc có buộc phải cập nhật nhiều bản sao không.
- Các kiểm thử tích hợp và hệ thống có bao phủ những ranh giới rủi ro cao không.
- Hiệu năng, bảo mật và độ tin cậy có được đo bằng phương pháp tương ứng không.

Coverage cao chỉ cho biết nhiều dòng hoặc nhánh được thực thi theo cách đo cụ thể. Nó không chứng minh assertion có ý nghĩa, expected đúng hoặc các tình huống rủi ro đã được mô hình hóa. Hãy xem coverage như một tín hiệu để tìm vùng chưa được kiểm tra, không phải mục tiêu chất lượng độc lập.

## 8. Những tình huống TDD cần được điều chỉnh

TDD có thể khó áp dụng trực tiếp khi:

- Yêu cầu đang khám phá và chưa có tiêu chí kết quả ổn định.
- Hệ thống phụ thuộc phần cứng, giao diện người dùng hoặc dịch vụ bên ngoài khó mô phỏng.
- Cần thử nghiệm công nghệ hoặc thuật toán chưa biết trước đầu ra.
- Mã cũ có ranh giới phụ thuộc chặt và chưa có kiểm thử hồi quy.
- Tạo prototype để trả lời một câu hỏi kỹ thuật trước khi chốt thiết kế.

Trong các trường hợp này, có thể dùng spike hoặc prototype có phạm vi và thời hạn rõ ràng để học hỏi. Sau khi hiểu vấn đề, chuyển kiến thức thành ví dụ có thể kiểm tra, bổ sung characterization tests cho hành vi hiện tại khi cần, rồi áp dụng TDD cho những thay đổi tiếp theo. Không cần giả vờ rằng mọi quyết định khám phá đều có expected chính xác ngay từ đầu.

## 9. Quy trình thực hành cân bằng

1. **Làm rõ hành vi:** Thu thập ví dụ, tiêu chí chấp nhận, bất biến và trường hợp biên.
2. **Chọn phạm vi nhỏ:** Xác định hành vi có giá trị và cấp độ kiểm thử phù hợp.
3. **Viết kiểm thử trước:** Dùng API như người gọi thực sự; quan sát Red đúng nguyên nhân.
4. **Triển khai tối thiểu:** Làm kiểm thử đạt mà chưa thêm abstraction không cần thiết.
5. **Refactor:** Cải thiện tên, trách nhiệm, coupling và cấu trúc khi kiểm thử vẫn đạt.
6. **Đánh giá ranh giới:** Bổ sung kiểm thử tích hợp hoặc hợp đồng cho phụ thuộc thật.
7. **Đánh giá yêu cầu ngoài chức năng:** Đo hiệu năng, kiểm tra bảo mật và khả năng phục hồi theo rủi ro.
8. **Review thiết kế:** Xác nhận cấu trúc mới dễ hiểu, đáp ứng khái niệm miền và có chi phí thay đổi hợp lý.

Quy trình này kết hợp phản hồi của TDD với phân tích, review và đo đạc. Không một kỹ thuật riêng lẻ nào đủ để bảo đảm mọi khía cạnh của chất lượng phần mềm.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| TDD bảo đảm mã có thiết kế tốt. | TDD tạo phản hồi để thiết kế tiến hóa; kết quả phụ thuộc vào chất lượng yêu cầu, kiểm thử và refactor. |
| Bộ kiểm thử xanh chứng minh hệ thống không có lỗi. | Nó chỉ xác nhận các trường hợp đã chạy và assertion đã kiểm tra. |
| Muốn test dễ thì phải tạo interface cho mọi lớp. | Chỉ tạo abstraction khi nó thể hiện một ranh giới có ý nghĩa. |
| Mock càng nhiều thì thiết kế càng tốt. | Mock quá mức có thể làm test phụ thuộc chi tiết nội bộ và che thiếu sót tích hợp. |
| Unit test đủ để xác nhận hệ thống. | Cần thêm kiểm thử tích hợp, hệ thống, chấp nhận và kiểm tra phi chức năng. |
| Coverage cao đồng nghĩa kiểm thử chất lượng cao. | Coverage không đo được tính đúng của expected hay chất lượng assertion. |
| Refactor là làm mã ngắn hơn. | Refactor cải thiện cấu trúc mà giữ nguyên hành vi quan sát được. |

## 11. Bài tập thực hành

Một `OrderService` có nhiệm vụ tạo đơn hàng, kiểm tra tồn kho, lưu đơn và gửi thông báo. Hãy thực hiện:

1. Viết một kiểm thử cho hành vi từ chối đơn hàng rỗng và một kiểm thử cho đơn hàng hợp lệ.
2. Quan sát API mà kiểm thử cần sử dụng. Đề xuất các trách nhiệm nên nằm trong `OrderService` và các phụ thuộc nên được truyền vào.
3. Dùng fake cho kho hàng và repository để kiểm tra logic đơn vị. Chỉ dùng mock khi cần xác minh tương tác có ý nghĩa, chẳng hạn không gửi thông báo khi đơn hàng không hợp lệ.
4. Viết một kiểm thử tích hợp cho việc lưu đơn hàng với cơ sở dữ liệu kiểm thử. Giải thích vì sao fake repository không chứng minh được ánh xạ và truy vấn thật hoạt động.
5. Đề xuất cách kiểm tra trường hợp hai yêu cầu đặt cùng một sản phẩm trong khi tồn kho chỉ còn một đơn vị.
6. Nêu ít nhất hai thuộc tính thiết kế mà bộ kiểm thử hiện tại chưa thể chứng minh, ví dụ hiệu năng khi tải cao hoặc khả năng phục hồi khi dịch vụ thông báo timeout.
7. Refactor một phần mã sau khi các kiểm thử đạt và giải thích cấu trúc mới cải thiện điều gì, đồng thời nêu trade-off còn lại.

Kết quả cần thể hiện rằng TDD giúp khám phá API và ranh giới, trong khi các quyết định kiến trúc và thuộc tính hệ thống vẫn cần được đánh giá bằng phương pháp phù hợp.

## Kết luận

TDD có giá trị lớn trong việc làm rõ hợp đồng, tạo phản hồi nhanh, bộc lộ phụ thuộc và hỗ trợ refactor an toàn. Nó có thể thúc đẩy thiết kế dễ sử dụng, có trách nhiệm rõ ràng và ít coupling hơn khi được thực hành với kiểm thử có ý nghĩa. Nhưng TDD không tự xác định yêu cầu đúng, không bao phủ mọi rủi ro và không bảo đảm kiến trúc tốt. Hãy kết hợp Red–Green–Refactor với phân tích miền, kiểm thử nhiều cấp độ, review thiết kế và đo đạc các thuộc tính phi chức năng để xây dựng phần mềm vừa đúng hành vi vừa phù hợp với mục tiêu dài hạn.
