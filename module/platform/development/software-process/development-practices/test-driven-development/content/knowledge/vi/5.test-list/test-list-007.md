# Theo dõi hành vi đã có và hành vi còn thiếu

Trong Test-Driven Development (TDD), nhóm cần biết phần mềm đang được kỳ vọng làm gì, hành vi nào đã có kiểm thử bảo vệ và hành vi nào vẫn chưa được xác nhận. Một **danh sách kiểm thử** (*test list*) giúp biến yêu cầu thành những hành vi cụ thể có thể theo dõi. Danh sách này hỗ trợ chọn kiểm thử tiếp theo trong chu trình Red–Green–Refactor, nhận ra khoảng trống và trao đổi rõ ràng về mức độ tin cậy của một thay đổi.

Danh sách kiểm thử không chỉ là tập hợp tên phương thức `@Test`. Nó bắt đầu từ hành vi mà người dùng, nghiệp vụ hoặc thành phần gọi có thể quan sát. Mỗi hành vi quan trọng được liên kết với một hoặc nhiều kiểm thử, kết quả chạy và bằng chứng phù hợp. Cách theo dõi này giúp phân biệt “chức năng đã được triển khai”, “đã có kiểm thử”, “kiểm thử đang đạt” và “hành vi đã được xác nhận ở đúng cấp cần thiết”. Những trạng thái đó liên quan nhưng không đồng nghĩa.

## Vì sao cần theo dõi hành vi?

Khi một chức năng phát triển qua nhiều vòng TDD, các kiểm thử được thêm dần. Nếu chỉ nhìn vào số lượng kiểm thử hoặc tỷ lệ bao phủ dòng lệnh, nhóm khó trả lời những câu hỏi thực tế:

- Quy tắc nghiệp vụ nào đã có kiểm thử và quy tắc nào chưa được xem xét?
- Trường hợp đúng tại ngưỡng, dữ liệu sai hoặc phụ thuộc thất bại đã được kiểm tra chưa?
- Một kiểm thử hiện có đang xác nhận hành vi nào? Nó có thực sự kiểm tra kết quả quan trọng hay chỉ chạy qua mã?
- Kiểm thử nào thất bại sau thay đổi và hành vi nào bị ảnh hưởng?
- Có phần nào chỉ được kiểm tra thủ công hoặc mới có ví dụ từ người dùng mà chưa có kiểm thử tự động?
- Khi yêu cầu thay đổi, những kiểm thử và luồng nghiệp vụ nào cần được xem xét lại?

Danh sách có cấu trúc giúp nhóm nhìn thấy khoảng trống trước khi phát hành, ưu tiên kiểm thử theo rủi ro và tránh bỏ sót hành vi khi refactor. Nó cũng làm cho phạm vi kiểm thử dễ xem xét trong code review và dễ bàn giao cho thành viên khác.

## Theo dõi hành vi, không chỉ theo dõi dòng mã

Một yêu cầu thường chứa nhiều hành vi. Ví dụ, “người dùng có thể áp dụng mã giảm giá” có thể bao gồm mã hợp lệ, mã hết hạn, mã không tồn tại, đơn hàng chưa đạt giá trị tối thiểu, mã không áp dụng cho sản phẩm trong giỏ và lỗi khi dịch vụ mã giảm giá không sẵn sàng. Một kiểm thử duy nhất cho mã hợp lệ không xác nhận tất cả các trường hợp còn lại.

Nên phân rã yêu cầu thành các quy tắc có đầu vào, điều kiện và kết quả quan sát được. Mỗi mục trong danh sách mô tả một hành vi đủ nhỏ để có thể quyết định đã được kiểm tra hay chưa.

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Hành vi thông thường | Luồng chính hoạt động thế nào? | Mã hợp lệ làm giảm tổng tiền đúng quy tắc. |
| Ranh giới | Kết quả đổi tại giá trị nào? | Đơn hàng đúng giá trị tối thiểu có được áp dụng mã không? |
| Đầu vào không hợp lệ | Dữ liệu sai được xử lý ra sao? | Mã rỗng bị từ chối. |
| Trạng thái nghiệp vụ | Hành vi phụ thuộc trạng thái nào? | Mã đã hết hạn không được áp dụng. |
| Phụ thuộc | Khi dịch vụ ngoài lỗi thì chuyện gì xảy ra? | Timeout được báo là lỗi dịch vụ, không phải mã không hợp lệ. |
| Tương tác | Các quy tắc kết hợp với nhau thế nào? | Không áp dụng đồng thời hai mã không được phép cộng dồn. |
| Bảo mật và quyền | Ai được thực hiện hành vi? | Người chưa đăng nhập không thể dùng mã dành riêng cho thành viên. |
| Tính ổn định | Hành vi có đúng khi chạy lặp hoặc đồng thời? | Hai yêu cầu không cùng sử dụng vượt số lượt mã còn lại. |

Không phải chức năng nào cũng cần mọi góc nhìn trên. Hãy chọn những góc nhìn phù hợp với hợp đồng và rủi ro thực tế. Danh sách tốt mô tả các hành vi cần bảo vệ, không tạo thêm mục hình thức chỉ để làm bảng dài hơn.

## Phân biệt các trạng thái theo dõi

Để tránh hiểu nhầm, hãy tách trạng thái của hành vi, kiểm thử và lần chạy. Một mô hình đơn giản có thể dùng các trạng thái sau:

| Trạng thái | Ý nghĩa | Điều chưa thể kết luận |
|---|---|---|
| Cần làm rõ | Yêu cầu chưa đủ rõ để xác định kết quả mong đợi. | Chưa thể viết oracle đáng tin cậy. |
| Chưa có kiểm thử | Hành vi đã được xác định nhưng chưa có kiểm thử tương ứng. | Không có nghĩa mã chắc chắn sai; hành vi chưa được xác nhận tự động. |
| Đã có kiểm thử | Đã viết kiểm thử thể hiện hành vi. | Chưa có nghĩa kiểm thử đã chạy đạt. |
| Đang thất bại | Lần chạy gần nhất cho thấy kiểm thử không đạt. | Cần xác định lỗi ở mã, oracle, thiết lập hay môi trường. |
| Đang đạt | Lần chạy được ghi nhận gần nhất đạt. | Không bảo đảm mọi đầu vào hoặc mọi môi trường đều đúng. |
| Chỉ kiểm tra thủ công | Có bước kiểm tra thủ công được ghi nhận. | Chưa có bảo vệ tự động cho những lần thay đổi tiếp theo. |
| Không áp dụng | Hành vi không thuộc phạm vi hoặc không được hỗ trợ theo quyết định đã xác nhận. | Cần ghi rõ lý do và người/quy trình xác nhận nếu quyết định quan trọng. |

Trạng thái có thể được đơn giản hóa trong dự án nhỏ. Điều quan trọng là không gộp “đã có kiểm thử” với “kiểm thử đã đạt”, hoặc gộp “chưa có kiểm thử” với “không áp dụng”. Nếu một kiểm thử đã từng đạt nhưng hiện không chạy được, danh sách cần phản ánh kết quả hiện tại và thời điểm/bản build tương ứng.

## Tạo danh sách kiểm thử từ yêu cầu

Hãy bắt đầu từ nguồn yêu cầu có thẩm quyền như tiêu chí chấp nhận, đặc tả API, quy tắc nghiệp vụ hoặc ví dụ đã được chủ sở hữu sản phẩm xác nhận. Đừng suy ra hành vi mong đợi chỉ từ cách mã hiện tại đang hoạt động.

Một quy trình có thể thực hiện như sau:

1. **Chọn một chức năng hoặc thay đổi.** Giới hạn phạm vi để danh sách có thể được xem xét trong một buổi làm việc hoặc một thay đổi.
2. **Ghi lại các quy tắc đã thống nhất.** Với mỗi quy tắc, xác định đầu vào, điều kiện, kết quả và nguồn xác nhận.
3. **Phân rã theo tình huống.** Bắt đầu với luồng chính, sau đó xem xét ranh giới, dữ liệu không hợp lệ, trạng thái đặc biệt, phụ thuộc và tương tác có rủi ro.
4. **Tìm kiểm thử hiện có.** Liên kết từng hành vi với tên lớp/phương thức, test ID hoặc đường dẫn kiểm thử có thể tìm được.
5. **Đánh giá bằng chứng.** Xác định kiểm thử đã chạy ở cấp nào, lần chạy gần nhất đạt hay thất bại, và có cần kiểm thử tích hợp hoặc thủ công bổ sung không.
6. **Đánh dấu khoảng trống và ưu tiên.** Ghi những hành vi chưa có kiểm thử, chưa rõ oracle hoặc chỉ được kiểm tra thủ công.
7. **Cập nhật sau mỗi thay đổi.** Khi thêm, sửa hoặc bỏ kiểm thử, cập nhật liên kết và trạng thái để danh sách phản ánh mã hiện tại.

```mermaid
flowchart TD
    A[Đọc yêu cầu đã xác nhận] --> B[Liệt kê hành vi quan sát được]
    B --> C[Liên kết kiểm thử hiện có]
    C --> D{Đã có bằng chứng phù hợp?}
    D -->|Chưa| E[Đánh dấu khoảng trống và ưu tiên]
    D -->|Có| F[Ghi cấp kiểm thử và kết quả gần nhất]
    E --> G[Chọn hành vi tiếp theo cho TDD]
    F --> H[Theo dõi thay đổi và hồi quy]
    G --> I[Viết test thất bại]
    I --> J[Green rồi Refactor]
    J --> C
    H --> C
```

## Ví dụ: danh sách kiểm thử cho mã giảm giá

Giả sử một cửa hàng có hợp đồng sau:

- Mã `SAVE10` giảm 10% giá trị sản phẩm đủ điều kiện.
- Đơn hàng phải đạt tối thiểu 200.000 đồng trước giảm giá.
- Mã có ngày hết hạn; tại thời điểm hết hạn, mã không còn hiệu lực.
- Mỗi đơn hàng chỉ được áp dụng một mã.
- Nếu dịch vụ mã giảm giá không phản hồi, hệ thống báo lỗi tạm thời và không tự coi mã là không hợp lệ.

Từ các quy tắc này, có thể tạo danh sách ban đầu:

| ID | Hành vi cần xác nhận | Kiểm thử liên kết | Cấp | Trạng thái ví dụ |
|---|---|---|---|---|
| DISC-01 | Mã hợp lệ giảm đúng 10% trên giá trị đủ điều kiện. | `appliesTenPercentDiscountToEligibleSubtotal` | Đơn vị | Đã có kiểm thử / Đang đạt |
| DISC-02 | Đơn hàng dưới 200.000 đồng không được áp dụng mã. | `doesNotApplyDiscountBelowMinimumSubtotal` | Đơn vị | Đã có kiểm thử / Đang đạt |
| DISC-03 | Đơn hàng đúng 200.000 đồng được áp dụng mã. | Chưa có | Đơn vị | Chưa có kiểm thử |
| DISC-04 | Mã hết hạn tại đúng thời điểm hết hạn không còn hiệu lực. | `rejectsCodeAtExpiryInstant` | Đơn vị | Đang thất bại |
| DISC-05 | Không thể áp dụng hai mã cho cùng đơn hàng. | Chưa có | Đơn vị | Chưa có kiểm thử |
| DISC-06 | Timeout từ dịch vụ mã giảm giá được báo là lỗi tạm thời. | `reportsUnavailablePromotionService` | Đơn vị | Đã có kiểm thử / Đang đạt |
| DISC-07 | Hai yêu cầu đồng thời không vượt số lượt sử dụng còn lại. | Chưa có | Tích hợp | Chưa có kiểm thử |

Các trạng thái trong bảng chỉ là ví dụ minh họa cách ghi nhận. Khi dùng trong dự án thật, thay bằng kết quả chạy và đường dẫn kiểm thử thực tế. Một mục có thể liên kết đến nhiều kiểm thử, chẳng hạn kiểm thử đơn vị cho quy tắc tính toán và kiểm thử tích hợp cho việc cập nhật số lượt dùng trong cơ sở dữ liệu.

Ví dụ cho thấy việc có kiểm thử ở luồng chính chưa đủ để kết luận toàn bộ hành vi đã được bảo vệ. Trường hợp đúng ngưỡng, thời điểm hết hạn, kết hợp nhiều mã và truy cập đồng thời đều là những hành vi riêng có thể gây lỗi nếu bị bỏ qua.

## Liên kết hành vi với kiểm thử JUnit

Tên kiểm thử nên mô tả điều kiện và kết quả, giúp người đọc liên kết phương thức kiểm thử với mục trong danh sách. Ví dụ với quy tắc giá trị đơn hàng tối thiểu:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void appliesDiscountAtMinimumSubtotal() {
        assertEquals(20_000, policy.discountFor(200_000));
    }

    @Test
    void doesNotApplyDiscountBelowMinimumSubtotal() {
        assertEquals(0, policy.discountFor(199_999));
    }
}
```

Hai kiểm thử này liên kết với hai hành vi khác nhau: đúng tại ngưỡng và ngay dưới ngưỡng. Nếu chỉ có kiểm thử thứ hai, lỗi dùng `>` thay vì `>=` vẫn có thể lọt qua. Tên kiểm thử rõ ràng giúp bảng theo dõi không phải dựa vào phỏng đoán khi tìm kiếm mã nguồn.

Với nhiều giá trị cùng kiểm tra một quy tắc, JUnit 5 hỗ trợ kiểm thử tham số:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
            "199999, 0",
            "200000, 20000",
            "200001, 20000"
    })
    void calculatesDiscountAtAndAroundMinimum(
            int subtotal,
            int expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
```

Trong dự án thực tế, quy tắc dưới ngưỡng có thể trả kết quả `0`, hoặc phát sinh lỗi nghiệp vụ tùy hợp đồng. Ví dụ cần điều chỉnh cho đúng lựa chọn đã được xác nhận. Nếu các dòng dữ liệu có ý nghĩa nghiệp vụ khác nhau, có thể dùng các phương thức riêng để báo cáo dễ đọc hơn.

## Chọn mức ưu tiên cho hành vi còn thiếu

Không phải mọi khoảng trống đều có cùng mức độ rủi ro. Ưu tiên kiểm thử dựa trên hậu quả nếu hành vi sai, khả năng xảy ra, phạm vi ảnh hưởng và mức độ khó phát hiện.

| Mức ưu tiên | Dấu hiệu | Ví dụ |
|---|---|---|
| Cao | Có thể gây mất dữ liệu, tính tiền sai, vượt quyền, vi phạm hợp đồng hoặc làm hỏng luồng quan trọng. | Tính sai số tiền thanh toán; lỗi phân quyền; cập nhật tồn kho đồng thời. |
| Trung bình | Ảnh hưởng một nhóm người dùng hoặc một nhánh nghiệp vụ có thể khôi phục. | Mã giảm giá hết hạn xử lý sai; lọc kết quả không chính xác. |
| Thấp | Ảnh hưởng nhỏ, có cách phát hiện và khắc phục dễ dàng. | Nội dung trợ giúp ít quan trọng hoặc định dạng phụ không ảnh hưởng nghiệp vụ. |

Có thể dùng điểm rủi ro đơn giản để hỗ trợ thảo luận, nhưng không nên để điểm số thay thế đánh giá chuyên môn. Nếu một hành vi có hậu quả nghiêm trọng dù xác suất thấp, nó vẫn có thể cần ưu tiên cao. Ghi lý do ưu tiên giúp nhóm hiểu tại sao một mục được xử lý trước.

Một danh sách hữu ích cũng phân biệt **chưa có kiểm thử** với **chưa có quyết định nghiệp vụ**. Với mục chưa rõ oracle, bước tiếp theo có thể là hỏi chủ sở hữu yêu cầu hoặc ghi nhận quyết định, chứ chưa phải viết assertion dựa trên phỏng đoán.

## Dùng danh sách kiểm thử trong chu trình Red–Green–Refactor

Danh sách kiểm thử giúp chọn hành vi nhỏ tiếp theo và theo dõi việc hoàn thành:

1. **Chọn mục chưa được bảo vệ có ưu tiên phù hợp.** Xem xét rủi ro, thay đổi gần đây và phản hồi từ lỗi đã gặp.
2. **Làm rõ oracle.** Xác định kết quả mong đợi từ đặc tả, quy tắc nghiệp vụ hoặc ví dụ đã được xác nhận.
3. **Viết một kiểm thử nhỏ.** Tạo kiểm thử cho đúng hành vi đó và chạy để xác nhận Red. Nếu kiểm thử không biên dịch hoặc không được phát hiện, sửa thiết lập trước khi coi đây là Red có ý nghĩa.
4. **Viết mã tối thiểu.** Làm cho kiểm thử đạt và chạy lại các kiểm thử liên quan.
5. **Refactor.** Cải thiện thiết kế, tên gọi và cấu trúc trong khi giữ hành vi đã xác nhận.
6. **Cập nhật danh sách.** Ghi liên kết kiểm thử, cấp kiểm thử, kết quả chạy và khoảng trống còn lại.
7. **Mở rộng xác nhận.** Chạy kiểm thử tích hợp hoặc đầu cuối khi hành vi đi qua ranh giới nhiều thành phần.

Ví dụ, nếu `DISC-03` chưa có kiểm thử và được xác định là ưu tiên cao, lập trình viên có thể viết `appliesDiscountAtMinimumSubtotal` trước. Khi kiểm thử thất bại vì mã hiện tại từ chối đơn hàng đúng ngưỡng, bước Green sửa điều kiện. Sau khi chạy đạt và refactor, cập nhật mục `DISC-03` cùng bằng chứng của lần chạy. Nếu phát hiện một hành vi khác còn thiếu trong lúc làm, thêm mục riêng thay vì đánh dấu chung rằng “mã giảm giá đã xong”.

## Theo dõi kết quả và bằng chứng

Trạng thái “đang đạt” cần gắn với một lần chạy có thể truy vết. Tùy quy mô dự án, bằng chứng có thể gồm:

- Tên kiểm thử hoặc ID kiểm thử liên kết với hành vi.
- Cấp kiểm thử: đơn vị, tích hợp, chấp nhận hoặc kiểm tra thủ công.
- Lệnh chạy, task hoặc job CI.
- Kết quả đạt/thất bại và thời điểm hoặc mã build.
- Ghi chú về điều kiện môi trường nếu kết quả phụ thuộc môi trường.
- Người xác nhận hoặc liên kết tới tiêu chí chấp nhận khi hành vi cần phê duyệt nghiệp vụ.

Không nhất thiết ghi mọi chi tiết vào bảng chính. Với danh sách lớn, có thể lưu thông tin chạy trong báo cáo CI và chỉ giữ đường dẫn hoặc mã build trong danh sách. Mục tiêu là để người khác có thể tìm lại bằng chứng mà không cần đoán lần chạy nào được nói đến.

Khi một kiểm thử thất bại, cập nhật trạng thái và phân loại nguyên nhân: mã sản phẩm, assertion/oracle, dữ liệu kiểm thử, thiết lập, phụ thuộc hoặc môi trường. Khi kiểm thử được bỏ qua hoặc bị vô hiệu hóa, không giữ trạng thái “đang đạt” như thể nó vẫn được thực thi. Nếu kiểm thử bị xóa, xem xét hành vi mà nó từng bảo vệ có được một kiểm thử khác thay thế hay không.

## Phân biệt danh sách kiểm thử với độ bao phủ mã

Độ bao phủ mã cho biết những phần mã nào được thực thi trong một lần chạy, ví dụ tỷ lệ dòng, nhánh hoặc lệnh được đi qua. Danh sách hành vi cho biết những quy tắc nào có kiểm thử và bằng chứng nào xác nhận kết quả mong đợi. Hai góc nhìn bổ sung cho nhau:

| Độ bao phủ mã | Danh sách hành vi |
|---|---|
| Tập trung vào dòng, nhánh, phương thức được thực thi. | Tập trung vào kết quả người dùng/nghiệp vụ cần được bảo vệ. |
| Có thể cao dù assertion yếu hoặc sai. | Có thể chỉ ra một quy tắc chưa có kiểm thử dù dòng mã liên quan đã được chạy. |
| Hữu ích để tìm mã chưa được thực thi. | Hữu ích để tìm hành vi chưa được xác nhận. |
| Không tự xác nhận kết quả đúng. | Cần oracle đáng tin và assertion đủ mạnh. |

Ví dụ, một kiểm thử có thể gọi `calculateDiscount` và thực thi cả nhánh điều kiện, nhưng chỉ khẳng định kết quả không âm. Độ bao phủ có thể ghi nhận nhánh đã chạy trong khi hành vi “đúng 200.000 đồng được giảm 10%” vẫn chưa được xác nhận. Vì vậy, không dùng một tỷ lệ bao phủ duy nhất làm đại diện cho chất lượng kiểm thử.

## Duy trì danh sách khi phần mềm thay đổi

Danh sách kiểm thử chỉ hữu ích nếu được giữ đồng bộ với yêu cầu và mã nguồn. Khi thay đổi hành vi, hãy rà soát các mục liên quan:

- **Thêm hành vi:** thêm mục mới và xác định kiểm thử tương ứng.
- **Thay đổi quy tắc:** cập nhật oracle, expected và các mục liên quan; xác nhận người có thẩm quyền đã duyệt thay đổi.
- **Xóa hành vi:** đánh dấu không còn áp dụng với lý do hoặc gỡ mục theo quy ước của nhóm. Xem xét kiểm thử nào trở nên lỗi thời.
- **Tách hoặc gộp kiểm thử:** cập nhật liên kết để một hành vi không trỏ đến phương thức đã xóa hoặc không còn đúng phạm vi.
- **Thay đổi kiến trúc:** kiểm tra cấp kiểm thử cần thiết. Một hành vi trước đây được xác nhận bằng unit test có thể cần thêm integration test khi ranh giới dữ liệu thay đổi.
- **Phát hiện lỗi từ production:** bổ sung hành vi và kiểm thử hồi quy có thể tái hiện lỗi, sau đó liên kết với mục tương ứng.

Đặt danh sách gần mã nguồn hoặc trong nơi nhóm thường xem xét thay đổi sẽ giúp việc cập nhật diễn ra tự nhiên. Tránh duy trì hai bản danh sách giống nhau ở nhiều nơi mà không có chủ sở hữu, vì chúng dễ lệch nhau. Nếu công cụ quản lý test tự động tạo được báo cáo, có thể liên kết báo cáo với danh sách hành vi để giảm cập nhật thủ công.

## Những sai lầm thường gặp

- **Chỉ liệt kê tên test method:** không biết mỗi kiểm thử bảo vệ quy tắc nào. Bắt đầu từ hành vi, sau đó liên kết tới test.
- **Đánh dấu hoàn thành khi mới viết test:** kiểm thử có thể chưa từng chạy hoặc đang thất bại. Ghi riêng trạng thái có test và kết quả chạy.
- **Gộp nhiều hành vi vào một mục:** khó nhận ra trường hợp nào còn thiếu. Chia theo điều kiện và kết quả có thể quan sát.
- **Coi độ bao phủ mã là bằng chứng đầy đủ:** mã được chạy không đồng nghĩa assertion xác nhận đúng hành vi. Kiểm tra nội dung assertion và oracle.
- **Không ghi hành vi chưa rõ:** nhóm có thể vô tình tự chọn một kết quả nghiệp vụ. Đánh dấu cần làm rõ và tìm người xác nhận.
- **Dùng trạng thái “không áp dụng” để bỏ qua mục khó:** ghi lý do, phạm vi và quyết định đã xác nhận; nếu không, giữ mục ở trạng thái cần xử lý.
- **Không cập nhật sau khi yêu cầu đổi:** danh sách sẽ trỏ tới hành vi cũ và gây hiểu nhầm về mức độ bảo vệ. Rà soát liên kết trong cùng thay đổi.
- **Tạo quá nhiều mục vụn:** danh sách trở nên khó duy trì. Chọn mức phân rã đủ để xác định độc lập việc đã có kiểm thử hay chưa.
- **Chỉ kiểm tra luồng thành công:** lỗi thường xuất hiện ở ranh giới, dữ liệu sai, quyền, thời gian hoặc phụ thuộc. Bổ sung trường hợp theo rủi ro.

## Mẫu ghi nhận tối thiểu

Một bảng theo dõi nhỏ có thể dùng các cột sau:

| Trường | Nội dung cần ghi |
|---|---|
| ID | Mã ổn định của hành vi, ví dụ `DISC-03`. |
| Hành vi | Điều kiện và kết quả quan sát được. |
| Nguồn yêu cầu | Đặc tả, tiêu chí chấp nhận hoặc quyết định nghiệp vụ. |
| Ưu tiên | Cao, trung bình hoặc thấp kèm lý do nếu cần. |
| Kiểm thử liên kết | Lớp/phương thức, test ID hoặc liên kết tới kiểm thử. |
| Cấp kiểm thử | Đơn vị, tích hợp, chấp nhận hoặc thủ công. |
| Trạng thái | Cần làm rõ, chưa có test, đã có test, đang đạt, đang thất bại, chỉ thủ công hoặc không áp dụng. |
| Bằng chứng | Mã build, job CI, báo cáo hoặc người xác nhận. |
| Ghi chú | Khoảng trống, giả định, lý do không áp dụng hoặc việc tiếp theo. |

Với nhóm nhỏ, có thể bắt đầu bằng ID, hành vi, kiểm thử liên kết và trạng thái; bổ sung các cột khác khi cần truy vết. Đừng để việc cập nhật bảng trở thành công việc tách rời khỏi phát triển. Hãy cập nhật khi viết test, sửa hành vi, review hoặc xử lý lỗi.

Theo dõi hành vi đã có và hành vi còn thiếu giúp TDD hướng vào những quy tắc thực sự cần được bảo vệ. Khi danh sách bắt đầu từ yêu cầu, phân rã thành tình huống rõ ràng, liên kết với kiểm thử và lưu bằng chứng chạy, nhóm biết điều gì đã được xác nhận, điều gì còn rủi ro và bước Red tiếp theo nên nhắm vào đâu. Nhờ đó, kiểm thử trở thành một phần có thể quan sát và duy trì của quá trình thay đổi phần mềm.
