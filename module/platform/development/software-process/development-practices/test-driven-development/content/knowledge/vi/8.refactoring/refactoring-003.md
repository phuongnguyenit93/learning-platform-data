# Nhận diện lặp mã, tên khó hiểu và trách nhiệm bị trộn lẫn

Refactor là quá trình cải thiện cấu trúc bên trong của mã nguồn mà không làm thay đổi hành vi quan sát được của phần mềm. Trước khi refactor, lập trình viên cần nhận ra những dấu hiệu cho thấy mã đang khó đọc, khó kiểm tra hoặc khó thay đổi. Ba dấu hiệu thường gặp là lặp mã, tên biến hoặc phương thức không diễn đạt đúng ý nghĩa, và một lớp hay phương thức đang gánh nhiều trách nhiệm khác nhau.

Trong Test-Driven Development (TDD), bộ kiểm thử tự động cung cấp lưới an toàn để thực hiện những thay đổi cấu trúc nhỏ. Khi các kiểm thử liên quan đang xanh, nhóm có thể xử lý một code smell, chạy lại kiểm thử và tiếp tục. Nếu việc cải thiện cấu trúc làm thay đổi hành vi, đó không còn là refactor thuần túy; cần mô tả hành vi mới bằng kiểm thử và xử lý như một thay đổi chức năng.

Bài học thuộc phần **Tái cấu trúc** của mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Mục tiêu là nhận diện ba nhóm vấn đề trong mã, hiểu tác động của chúng và chọn bước refactor phù hợp để duy trì phản hồi nhanh, thay đổi mã an toàn.

## Code smell là gì?

Code smell là dấu hiệu cho thấy một đoạn mã có thể đang có vấn đề về cấu trúc hoặc khả năng bảo trì. Một smell không nhất thiết là lỗi thực thi. Phần mềm vẫn có thể cho kết quả đúng, nhưng người đọc mất nhiều thời gian để hiểu, một thay đổi nhỏ phải sửa ở nhiều nơi, hoặc kiểm thử một hành vi buộc phải khởi tạo quá nhiều thành phần.

Code smell nên được xem là tín hiệu để điều tra, không phải quy tắc cứng rằng mọi đoạn mã trông giống nhau đều phải viết lại. Ví dụ, hai đoạn lặp có thể đại diện cho hai chính sách nghiệp vụ khác nhau và cố gắng hợp nhất chúng sẽ tạo ra một abstraction khó hiểu. Ngược lại, cùng một quy tắc tính phí được sao chép ở nhiều nơi có nguy cơ lệch nhau khi yêu cầu thay đổi.

Khi phát hiện một smell, hãy hỏi:

- Nó gây khó khăn cụ thể nào khi đọc, kiểm thử hoặc thay đổi mã?
- Có phải các đoạn mã đang thể hiện cùng một quy tắc nghiệp vụ?
- Những thành phần nào cần thay đổi cùng nhau, và những thành phần nào có lý do thay đổi khác nhau?
- Có kiểm thử nào đủ tin cậy để bảo vệ hành vi trước khi chỉnh sửa không?
- Thay đổi cấu trúc nhỏ nhất nào có thể giảm vấn đề mà vẫn giữ mã dễ hiểu?

## Nhận diện lặp mã

Lặp mã (code duplication) xuất hiện khi cùng một quy tắc, phép tính hoặc chuỗi xử lý được viết ở nhiều nơi. Lặp có thể là sao chép nguyên văn hoặc là các đoạn gần giống nhau nhưng khác một vài giá trị hay điều kiện.

Ví dụ, hai phương thức cùng tự xác định đơn hàng có đủ điều kiện miễn phí vận chuyển:

```java
class CheckoutService {
    long shippingFeeFor(Order order) {
        if (order.eligibleSubtotal() >= 500_000L) {
            return 0L;
        }
        return 30_000L;
    }

    String shippingMessageFor(Order order) {
        if (order.eligibleSubtotal() >= 500_000L) {
            return "Miễn phí vận chuyển";
        }
        return "Phí vận chuyển: 30.000 đồng";
    }
}
```

Điều kiện `eligibleSubtotal() >= 500_000L` đang được lặp lại. Nếu ngưỡng thay đổi, cả hai nơi phải được cập nhật. Nếu chỉ sửa một nơi, số tiền và thông báo có thể mâu thuẫn. Đây là dấu hiệu cho thấy một quy tắc đang có nhiều bản sao.

Có thể đưa quyết định đủ điều kiện vào một phương thức có tên diễn đạt ý nghĩa:

```java
class ShippingPolicy {
    boolean qualifiesForFreeShipping(Order order) {
        return order.eligibleSubtotal() >= 500_000L;
    }

    long feeFor(Order order) {
        return qualifiesForFreeShipping(order) ? 0L : 30_000L;
    }

    String messageFor(Order order) {
        return qualifiesForFreeShipping(order)
            ? "Miễn phí vận chuyển"
            : "Phí vận chuyển: 30.000 đồng";
    }
}
```

Quy tắc được đặt tại một nơi, và các kết quả khác nhau cùng sử dụng quyết định đó. Trong ứng dụng thực tế, chính sách vận chuyển có thể là một thành phần riêng được truyền vào dịch vụ sử dụng nó.

### Không phải mọi đoạn giống nhau đều là lặp cần loại bỏ

Hai đoạn mã có cú pháp giống nhau nhưng biểu diễn hai quy tắc độc lập có thể cần được giữ riêng. Ví dụ, giới hạn rút tiền và giới hạn chuyển khoản đều so sánh số tiền với một ngưỡng, nhưng có thể có chủ sở hữu nghiệp vụ, thời hạn hoặc ngoại lệ khác nhau. Hợp nhất chúng thành một hàm chung với nhiều cờ boolean có thể làm ý nghĩa khó hiểu hơn.

Hãy ưu tiên loại bỏ sự lặp lại của **kiến thức hoặc quy tắc cần thay đổi cùng nhau**, thay vì chỉ tìm các dòng ký tự giống nhau. Một số câu hỏi giúp xác định điều đó:

- Khi quy tắc thay đổi, các vị trí này có cần được cập nhật cùng một cách không?
- Các đoạn mã có cùng ý nghĩa nghiệp vụ hay chỉ tình cờ có cấu trúc tương tự?
- Một thay đổi ở một nơi có thể khiến nơi khác trở nên sai hoặc lỗi thời không?
- Việc trích xuất có tạo ra tên và abstraction dễ hiểu hơn không?

### Dấu hiệu thường gặp

- Cùng một điều kiện nghiệp vụ được sao chép trong nhiều phương thức.
- Cùng phép chuyển đổi hoặc định dạng dữ liệu xuất hiện ở nhiều nơi.
- Nhiều phương thức có cùng chuỗi bước xử lý nhưng mỗi nơi sửa một phiên bản.
- Một lỗi đã được sửa ở một nhánh nhưng vẫn tồn tại ở nhánh sao chép.
- Một thay đổi yêu cầu phải tìm kiếm và sửa nhiều vị trí tương tự.

Các công cụ tìm kiếm trong IDE, tìm kiếm văn bản hoặc phân tích tĩnh có thể giúp tìm đoạn lặp. Tuy nhiên, cần đọc ngữ cảnh để xác định chúng có cùng ý nghĩa hay không trước khi hợp nhất.

## Nhận diện tên khó hiểu hoặc gây hiểu nhầm

Tên là một phần của giao diện mà lập trình viên dùng để hiểu mã. Tên tốt giúp người đọc biết dữ liệu đại diện cho điều gì, phương thức thực hiện hành động nào và kết quả có ý nghĩa gì. Tên khó hiểu buộc người đọc phải lần theo nhiều dòng triển khai để giải mã ý định.

Ví dụ:

```java
long x = order.eligibleSubtotal();
int r = discountPolicy.rateFor(x);
long v = x - (x * r / 100);
```

Các tên `x`, `r` và `v` không cho biết đó là tổng tiền đủ điều kiện, tỷ lệ giảm hay số tiền sau giảm. Có thể đổi tên:

```java
long eligibleSubtotal = order.eligibleSubtotal();
int discountPercent = discountPolicy.rateFor(eligibleSubtotal);
long payableSubtotal = eligibleSubtotal
    - (eligibleSubtotal * discountPercent / 100);
```

Tên mới làm rõ mục đích của từng giá trị. Người đọc không cần suy luận từ kiểu dữ liệu hoặc phép tính để hiểu ý nghĩa.

### Dấu hiệu tên cần cải thiện

- Tên quá chung chung như `data`, `value`, `result`, `temp`, `manager` hoặc `process` trong ngữ cảnh cần độ chính xác cao.
- Tên viết tắt chỉ người viết mới hiểu, chẳng hạn `custAmt` hoặc `calcVal`.
- Tên không phản ánh đơn vị hoặc phạm vi, ví dụ `time` có thể là mili giây, giây hoặc phút.
- Tên phương thức không nói rõ hành động, ví dụ `handle()`, `doWork()` hoặc `process()`.
- Tên hứa hẹn một hành vi nhưng mã thực hiện việc khác.
- Tên không phân biệt được giá trị trước và sau khi chuyển đổi, tính thuế hoặc giảm giá.

### Chọn tên theo ý nghĩa và hợp đồng

Tên biến nên thể hiện danh từ hoặc khái niệm mà giá trị đại diện. Tên phương thức nên thể hiện hành động hoặc câu hỏi mà phương thức trả lời. Ví dụ:

| Tên mơ hồ | Tên rõ nghĩa hơn | Lý do |
|---|---|---|
| `x` | `eligibleSubtotal` | Nêu rõ giá trị tiền hàng được xét |
| `calc()` | `calculateShippingFee()` | Nêu hành động và kết quả |
| `flag` | `isEligibleForFreeShipping` | Diễn đạt điều kiện boolean |
| `time` | `requestTimeoutMillis` | Nêu rõ ý nghĩa và đơn vị |
| `getData()` | `findOrderById()` | Nêu loại dữ liệu và điều kiện tìm |

Tên phải phù hợp với quy ước của ngôn ngữ và dự án. Không cần tạo tên dài chỉ để mô tả mọi chi tiết. Mục tiêu là đủ rõ trong ngữ cảnh sử dụng. Với một tên viết tắt phổ biến trong lĩnh vực, có thể giữ lại nếu nhóm hiểu thống nhất.

Đặc biệt, không dùng tiền tố `get` cho phương thức có tác dụng phụ nếu quy ước của dự án hiểu `get` là truy xuất dữ liệu. Tương tự, tên `is...` hoặc `has...` thường phù hợp với phương thức trả lời một câu hỏi boolean. Tên nên phản ánh đúng hợp đồng, không che giấu việc ghi dữ liệu, gửi thông báo hoặc thay đổi trạng thái.

## Nhận diện trách nhiệm bị trộn lẫn

Một lớp hoặc phương thức có trách nhiệm bị trộn lẫn khi nó xử lý nhiều mối quan tâm khác nhau và phải thay đổi vì những lý do độc lập. Điều này thường khiến mã khó kiểm thử, khó tái sử dụng và dễ phát sinh tác dụng phụ không mong muốn.

Ví dụ, một lớp xử lý đơn hàng có thể cùng lúc:

1. Kiểm tra dữ liệu đầu vào.
2. Tính tiền hàng và giảm giá.
3. Tính phí vận chuyển.
4. Ghi đơn hàng vào cơ sở dữ liệu.
5. Gửi email xác nhận.

Các công việc này liên quan đến cùng một luồng nghiệp vụ, nhưng có quy tắc và phụ thuộc khác nhau. Thay đổi cách gửi email không nên buộc phải sửa logic tính tiền. Thay đổi cơ sở dữ liệu không nên làm thay đổi chính sách giảm giá.

Một dấu hiệu thường gặp là phương thức quá dài, chứa nhiều nhánh điều kiện không cùng mục tiêu hoặc trộn logic nghiệp vụ với thao tác I/O. Một dấu hiệu khác là lớp có nhiều phụ thuộc không liên quan, chẳng hạn vừa cần repository, HTTP client, bộ định dạng PDF và bộ gửi email.

### Ví dụ về trách nhiệm bị trộn lẫn

```java
class OrderService {
    private final OrderRepository repository;
    private final EmailSender emailSender;

    void checkout(Order order) {
        if (order.items().isEmpty()) {
            throw new IllegalArgumentException("Order is empty");
        }

        long subtotal = order.eligibleSubtotal();
        int discountPercent = subtotal >= 500_000L ? 5 : 0;
        long discount = subtotal * discountPercent / 100;
        long payable = subtotal - discount;

        Order saved = order.withPayableAmount(payable);
        repository.save(saved);
        emailSender.sendConfirmation(saved);
    }
}
```

Phương thức `checkout` vừa kiểm tra hợp lệ, vừa quyết định chính sách giảm giá, tính số tiền, lưu trữ và gửi email. Nếu thay đổi chính sách giảm giá hoặc cách gửi email, phương thức này đều phải chỉnh sửa. Nó cũng khó kiểm thử đơn vị vì cần điều khiển cả repository lẫn email sender.

Có thể tách các trách nhiệm thành những thành phần có hợp đồng rõ ràng:

```java
class OrderValidator {
    void validate(Order order) {
        if (order.items().isEmpty()) {
            throw new IllegalArgumentException("Order is empty");
        }
    }
}

class DiscountPolicy {
    int rateFor(long eligibleSubtotal) {
        return eligibleSubtotal >= 500_000L ? 5 : 0;
    }
}

class OrderService {
    private final OrderValidator validator;
    private final DiscountPolicy discountPolicy;
    private final OrderRepository repository;
    private final EmailSender emailSender;

    void checkout(Order order) {
        validator.validate(order);
        long subtotal = order.eligibleSubtotal();
        int rate = discountPolicy.rateFor(subtotal);
        long payable = subtotal - (subtotal * rate / 100);
        Order saved = order.withPayableAmount(payable);
        repository.save(saved);
        emailSender.sendConfirmation(saved);
    }
}
```

Ví dụ minh họa cách phân chia trách nhiệm, không phải công thức bắt buộc để tạo một lớp cho mọi thao tác. `OrderService` vẫn điều phối luồng checkout; các quy tắc xác thực và giảm giá được đặt trong thành phần riêng. Trong một hệ thống nhỏ, validator có thể là phương thức của đối tượng `Order`, hoặc chính sách giảm giá có thể được triển khai bằng một hàm đơn giản. Chỉ tách khi ranh giới làm mã dễ hiểu và thay đổi hơn.

### Dấu hiệu một thành phần đang gánh quá nhiều trách nhiệm

- Lớp có nhiều lý do độc lập khiến nó phải thay đổi.
- Một phương thức vừa tính toán vừa truy cập mạng, cơ sở dữ liệu hoặc hệ thống tệp.
- Nhiều nhánh điều kiện xử lý các nhóm nghiệp vụ khác nhau.
- Một thay đổi nhỏ cần chỉnh sửa nhiều phần không liên quan trong cùng lớp.
- Kiểm thử một quy tắc buộc phải khởi tạo nhiều phụ thuộc không cần thiết.
- Tên lớp hoặc phương thức quá rộng, ví dụ `Manager`, `Handler` hoặc `Processor`, nhưng không thể giải thích rõ phạm vi.

## Mối liên hệ giữa ba dấu hiệu

Lặp mã, tên khó hiểu và trách nhiệm bị trộn lẫn thường xuất hiện cùng nhau. Khi một lớp làm quá nhiều việc, logic nghiệp vụ có thể bị sao chép ở nhiều phương thức. Tên chung chung khiến người bảo trì khó nhận ra rằng hai đoạn mã đang cùng thực hiện một quy tắc. Khi trích xuất một chính sách dùng chung, việc đặt tên rõ ràng lại giúp ranh giới trách nhiệm dễ nhận biết.

Ví dụ, nếu nhiều lớp cùng chứa điều kiện `subtotal >= 500_000L`, tên biến `subtotal` không cho biết có phải tổng tiền đủ điều kiện hay tổng thanh toán, và lớp checkout vừa tính tiền vừa gửi email, nhóm có thể cần xem xét cả ba khía cạnh:

- Đưa quyết định miễn phí vận chuyển vào một chính sách dùng chung nếu đó là cùng một quy tắc.
- Đổi tên biến để làm rõ cơ sở tính ngưỡng.
- Tách chính sách khỏi phần điều phối lưu trữ và thông báo nếu chúng có lý do thay đổi độc lập.

Không nên thực hiện cả ba thay đổi lớn trong một lần. Hãy chọn một bước nhỏ, chạy kiểm thử và đánh giá cấu trúc sau mỗi bước.

## Quy trình nhận diện và refactor an toàn trong TDD

Một quy trình thực hành có thể gồm các bước sau:

1. **Quan sát mã:** tìm đoạn lặp, tên khó hiểu, phương thức dài, nhiều nhánh hoặc nhiều phụ thuộc.
2. **Xác định tác động:** mô tả vấn đề cụ thể mà smell gây ra, ví dụ cùng quy tắc giảm giá có hai bản sao.
3. **Xác nhận hành vi hiện tại:** kiểm tra bộ kiểm thử hiện có. Nếu mã cũ chưa có kiểm thử, cân nhắc viết characterization test để ghi lại hành vi đang được sử dụng.
4. **Chọn một thay đổi cấu trúc nhỏ:** đổi tên, trích xuất phương thức, gom quy tắc hoặc tách trách nhiệm.
5. **Thực hiện refactor:** giữ nguyên đầu vào, đầu ra và tác dụng phụ có ý nghĩa.
6. **Chạy lại kiểm thử:** xác nhận hành vi không đổi. Nếu kiểm thử đỏ, tìm thay đổi gây ra sai khác và sửa ngay.
7. **Đánh giá lại:** xem smell đã giảm chưa, tên và ranh giới mới có rõ hơn không, rồi mới chọn bước tiếp theo.

Trong chu trình Red–Green–Refactor, kiểm thử đỏ xác định hành vi mới, bước Green làm hành vi đó hoạt động, còn bước Refactor cải thiện cấu trúc khi kiểm thử xanh. Không nên bắt đầu một đợt refactor lớn khi các kiểm thử đang đỏ vì khó phân biệt lỗi cũ và lỗi mới.

### Một số kỹ thuật refactor thường dùng

| Dấu hiệu | Kỹ thuật thường cân nhắc | Kết quả mong muốn |
|---|---|---|
| Tên biến hoặc phương thức khó hiểu | Rename Variable / Rename Method | Tên thể hiện đúng ý nghĩa |
| Đoạn logic giống nhau trong cùng một lớp | Extract Method | Đặt tên cho một hành vi và tái sử dụng |
| Quy tắc bị sao chép giữa nhiều lớp | Extract Class hoặc tạo policy/service phù hợp | Tập trung một quy tắc có cùng ý nghĩa |
| Lớp gánh nhiều trách nhiệm | Extract Class / Move Method | Tách phần có lý do thay đổi khác nhau |
| Phương thức có quá nhiều tham số liên quan | Introduce Parameter Object | Gom nhóm dữ liệu có ý nghĩa chung |
| Điều kiện phức tạp, lặp lại | Decompose Conditional | Đặt tên cho từng điều kiện và nhánh |

Chọn kỹ thuật theo vấn đề thực tế. Không cần áp dụng một mẫu thiết kế lớn nếu đổi tên hoặc trích xuất một phương thức đã đủ làm mã dễ hiểu.

## Kiểm thử bảo vệ hành vi khi refactor

Kiểm thử giúp xác nhận rằng thay đổi cấu trúc không làm đổi hành vi mà người dùng hoặc thành phần gọi có thể quan sát. Trước khi refactor, cần có các kiểm thử phù hợp cho những nhánh quan trọng.

Với chính sách giảm giá, nên cân nhắc các ví dụ tại ngưỡng và hai phía của ngưỡng:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 0",
        "500000, 5",
        "500001, 5"
    })
    void returnsDiscountRateForEligibleSubtotal(
        long subtotal,
        int expectedRate
    ) {
        assertEquals(expectedRate, policy.rateFor(subtotal));
    }
}
```

Các kiểm thử xác nhận hành vi của chính sách, không phụ thuộc tên biến hay cách tổ chức phương thức bên trong. Sau khi đổi tên hoặc di chuyển logic, chạy lại để bảo đảm kết quả vẫn như cũ.

Nếu kiểm thử chỉ xác nhận một kết quả thông thường, nó có thể không phát hiện lỗi tại ranh giới. Hãy bổ sung kiểm thử cho những trường hợp quan trọng trước khi thay đổi cấu trúc. Nếu phần mềm cũ không có bộ kiểm thử, kiểm thử đặc tả hành vi (characterization test) có thể giúp ghi lại các kết quả đang được sử dụng. Khi không thể tự động hóa một hành vi, có thể ghi lại các bước xác minh thủ công phù hợp và chạy chúng sau thay đổi.

Không nên viết kiểm thử chỉ để khẳng định chi tiết triển khai như một phương thức riêng được gọi bao nhiêu lần nếu đó không phải hợp đồng của thành phần. Kiểm thử phụ thuộc vào cấu trúc nội bộ sẽ thường xuyên hỏng khi refactor dù hành vi không đổi.

## Cách nhận diện trong code review

Khi xem xét một thay đổi, reviewer có thể đọc mã theo các câu hỏi sau:

- Có quy tắc nghiệp vụ nào đang được lặp lại ở nhiều vị trí không?
- Tên biến, phương thức và lớp có cho biết ý nghĩa mà không cần đọc toàn bộ thân hàm không?
- Một lớp có đang chịu nhiều lý do thay đổi độc lập không?
- Logic tính toán có bị trộn với thao tác I/O hoặc điều phối bên ngoài không?
- Một thay đổi yêu cầu phải chỉnh sửa nhiều bản sao của cùng quy tắc không?
- Bộ kiểm thử có bảo vệ các hành vi và trường hợp biên trước khi refactor không?
- Abstraction mới có làm ý định rõ hơn hay chỉ thêm một tầng gián tiếp?

Reviewer nên nêu tác động cụ thể thay vì chỉ nói “mã xấu” hoặc yêu cầu tách lớp theo cảm tính. Ví dụ: “Điều kiện miễn phí vận chuyển đang được sao chép trong hai phương thức; nếu ngưỡng thay đổi, thông báo và số tiền có thể lệch nhau. Có thể đưa quyết định này vào một chính sách dùng chung.” Nhận xét như vậy giúp tác giả hiểu vấn đề và chọn thay đổi vừa đủ.

## Những sai lầm thường gặp

- **Loại bỏ mọi đoạn mã giống nhau:** có thể hợp nhất các quy tắc nghiệp vụ khác nhau và tạo abstraction khó hiểu. Hãy xác nhận cùng ý nghĩa trước khi trích xuất.
- **Đặt tên quá dài hoặc quá chung:** tên dài không tự động rõ nghĩa, còn tên chung chung không thể hiện hợp đồng. Chọn tên vừa đủ trong ngữ cảnh.
- **Tách lớp chỉ vì phương thức dài:** độ dài là tín hiệu, không phải bằng chứng duy nhất. Hãy tìm trách nhiệm và lý do thay đổi độc lập.
- **Tạo quá nhiều lớp nhỏ:** mỗi lớp mới cần có vai trò rõ ràng. Tránh biến một thao tác đơn giản thành nhiều lớp chuyển tiếp không tạo thêm ý nghĩa.
- **Thay đổi hành vi trong lúc refactor:** nếu cần thay đổi kết quả nghiệp vụ, viết kiểm thử cho hành vi mới và tách thay đổi đó khỏi bước chỉnh cấu trúc.
- **Refactor khi kiểm thử đang đỏ:** không biết lỗi xuất hiện từ trước hay do thay đổi mới. Hãy khôi phục trạng thái xanh hoặc xác định rõ lỗi trước khi tiếp tục.
- **Mock mọi phụ thuộc để kiểm thử dễ hơn:** có thể khiến kiểm thử gắn chặt với cấu trúc nội bộ. Chỉ thay thế phụ thuộc tại ranh giới cần kiểm soát.
- **Dựa vào chỉ số máy móc:** số dòng, độ phức tạp hoặc cảnh báo phân tích tĩnh là tín hiệu để xem xét, không thay thế đánh giá ngữ nghĩa và bối cảnh.

## Danh sách kiểm tra trước và sau refactor

Trước khi thay đổi:

- [ ] Đã xác định smell cụ thể và tác động của nó.
- [ ] Đã xác nhận các đoạn lặp có cùng ý nghĩa nghiệp vụ.
- [ ] Tên mới dự kiến phản ánh đúng dữ liệu hoặc hành vi.
- [ ] Ranh giới trách nhiệm được xác định dựa trên lý do thay đổi.
- [ ] Có kiểm thử phù hợp cho hành vi hiện tại và các trường hợp biên quan trọng.

Sau khi thay đổi:

- [ ] Kiểm thử liên quan đều đạt.
- [ ] Hành vi quan sát được vẫn giữ nguyên.
- [ ] Mã mới giảm lặp hoặc làm rõ tên và trách nhiệm.
- [ ] Không tạo abstraction hoặc lớp mới không cần thiết.
- [ ] Các kiểm thử vẫn tập trung vào hành vi thay vì chi tiết nội bộ.

## Kết luận

Lặp mã cho thấy một quy tắc có thể đang được duy trì ở nhiều nơi; tên khó hiểu che khuất ý định; trách nhiệm bị trộn lẫn khiến một thành phần phải thay đổi vì nhiều lý do độc lập. Đây là những code smell hữu ích để định hướng refactor, nhưng cần đánh giá theo ngữ nghĩa và bối cảnh thay vì áp dụng máy móc. Trong TDD, hãy giữ kiểm thử xanh, xử lý từng smell bằng thay đổi cấu trúc nhỏ và chạy lại kiểm thử sau mỗi bước. Cách làm này giúp mã dễ đọc, giảm chi phí thay đổi và bảo toàn hành vi đã được xác nhận.
