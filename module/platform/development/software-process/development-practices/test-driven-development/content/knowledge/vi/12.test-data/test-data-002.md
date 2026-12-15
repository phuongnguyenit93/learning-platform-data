# Áp dụng phân lớp tương đương và giá trị biên vào danh sách kiểm thử

Khi kiểm thử một chức năng, số lượng đầu vào có thể rất lớn. Thử mọi giá trị thường tốn thời gian mà vẫn dễ bỏ sót những điểm dễ phát sinh lỗi. Phân lớp tương đương và phân tích giá trị biên giúp chọn một tập dữ liệu nhỏ hơn nhưng có chủ đích: mỗi trường hợp đại diện cho một nhóm đầu vào có hành vi giống nhau, còn các giá trị ở sát ranh giới giúp phát hiện lỗi như dùng nhầm `>` thay vì `>=`.

Hai kỹ thuật này bổ trợ nhau. Phân lớp tương đương trả lời câu hỏi “những nhóm đầu vào nào cần được kiểm tra?”, còn phân tích giá trị biên trả lời “ở vị trí nào trong các nhóm đó lỗi có khả năng xuất hiện?”. Khi kết hợp chúng, danh sách kiểm thử có thể bao phủ dữ liệu hợp lệ, dữ liệu không hợp lệ và các ranh giới quan trọng mà không phải liệt kê mọi giá trị có thể.

## 1. Phân lớp tương đương là gì?

Phân lớp tương đương (Equivalence Partitioning) chia miền đầu vào thành các nhóm sao cho các giá trị trong cùng một nhóm được kỳ vọng xử lý theo cùng một quy tắc. Thay vì kiểm tra từng giá trị, người kiểm thử chọn một hoặc một vài giá trị đại diện cho mỗi nhóm.

Ví dụ, một hệ thống chấp nhận phần trăm giảm giá từ 0 đến 100, bao gồm cả hai đầu mút. Có thể chia đầu vào thành ba lớp:

| Lớp | Miền giá trị | Kết quả mong đợi |
|---|---|---|
| Không hợp lệ phía dưới | Nhỏ hơn 0 | Từ chối |
| Hợp lệ | Từ 0 đến 100 | Chấp nhận |
| Không hợp lệ phía trên | Lớn hơn 100 | Từ chối |

Nếu hàm nhận `Integer`, giá trị `null` có thể là một lớp riêng vì nó không thuộc miền số và có thể có quy tắc xử lý riêng. Nếu đầu vào là chuỗi, chuỗi rỗng, chỉ chứa khoảng trắng và chuỗi không biểu diễn được số cũng có thể thuộc các lớp khác nhau, tùy hợp đồng của chức năng.

Một lớp tương đương tốt phải dựa trên quy tắc nghiệp vụ hoặc hợp đồng đầu vào. Không chia lớp chỉ vì các giá trị trông khác nhau. Ngược lại, nếu hai nhóm có kết quả, thông báo lỗi hoặc tác động khác nhau thì không nên gộp chúng thành một lớp.

## 2. Phân tích giá trị biên là gì?

Phân tích giá trị biên (Boundary Value Analysis) tập trung vào các giá trị nằm tại ranh giới giữa hai lớp. Lỗi thường xuất hiện ở đó vì điều kiện so sánh bị viết sai, giới hạn bị tính nhầm hoặc đơn vị đo không nhất quán.

Với một miền số nguyên hợp lệ từ `0` đến `100`, các điểm biên đáng chú ý gồm:

- Ngay dưới biên dưới: `-1`.
- Tại biên dưới: `0`.
- Ngay trên biên dưới: `1`.
- Ngay dưới biên trên: `99`.
- Tại biên trên: `100`.
- Ngay trên biên trên: `101`.

Đây là cách chọn ba giá trị quanh mỗi biên: `b - 1`, `b`, `b + 1` cho miền số nguyên. Với miền liên tục, cần xác định độ chính xác và đơn vị nhỏ nhất có ý nghĩa. Ví dụ, nếu tiền được lưu bằng đồng nguyên, đơn vị kế tiếp là một đồng; nếu dùng số thập phân, hãy xác định độ chính xác nghiệp vụ và cách làm tròn trước khi chọn giá trị sát biên.

Một số tài liệu sử dụng phân tích biên hai giá trị (giá trị tại biên và giá trị ngay phía trong miền hợp lệ), hoặc ba giá trị (thêm giá trị ngay phía ngoài). Với các điều kiện quan trọng, đặc biệt là đầu vào không hợp lệ, bộ ba giá trị thường giúp kiểm tra rõ cả hai phía của ranh giới.

## 3. Quy trình lập danh sách kiểm thử

Có thể áp dụng quy trình sau cho một tham số hoặc một quy tắc nghiệp vụ:

1. **Đọc hợp đồng đầu vào.** Ghi lại kiểu dữ liệu, miền hợp lệ, giới hạn bao gồm hay loại trừ, giá trị mặc định và cách xử lý dữ liệu thiếu.
2. **Liệt kê các quy tắc làm thay đổi hành vi.** Chẳng hạn, phần trăm giảm giá phải nằm trong khoảng cho phép; mã khuyến mại phải còn hiệu lực; tài khoản phải ở trạng thái được sử dụng.
3. **Chia thành lớp tương đương.** Tạo lớp hợp lệ và từng lớp không hợp lệ có cách xử lý riêng. Tách `null`, rỗng hoặc sai định dạng khi chúng có ý nghĩa khác nhau.
4. **Chọn giá trị đại diện.** Chọn một giá trị ở giữa mỗi lớp để xác nhận hành vi chung của lớp đó.
5. **Bổ sung các giá trị biên.** Với mỗi giới hạn, chọn giá trị ngay dưới, tại và ngay trên biên nếu miền dữ liệu cho phép.
6. **Xem xét tương tác giữa các điều kiện.** Nếu kết quả phụ thuộc đồng thời vào nhiều tham số, xác định tổ hợp quan trọng hoặc dùng bảng quyết định để tránh bỏ sót tương tác.
7. **Loại trường hợp trùng lặp và ghi rõ kỳ vọng.** Mỗi test case cần nêu đầu vào, điều kiện tiền đề, kết quả mong đợi và lý do trường hợp đó có mặt trong danh sách.

Không phải mọi lớp đều cần nhiều giá trị đại diện. Mục tiêu là kiểm tra các hành vi khác nhau và các ranh giới có rủi ro, không phải tạo thật nhiều test case.

## 4. Ví dụ: kiểm tra phần trăm giảm giá từ 0 đến 100

Giả sử quy tắc là hệ thống chỉ chấp nhận phần trăm giảm giá nguyên từ 0 đến 100, bao gồm cả 0 và 100. Đầu vào `null` cũng bị từ chối.

### Xác định lớp và biên

| ID | Lớp hoặc vị trí | Giá trị | Kỳ vọng | Lý do chọn |
|---|---|---:|---|---|
| P01 | Ngoài biên dưới | -1 | Từ chối | Đại diện lớp nhỏ hơn 0 |
| P02 | Tại biên dưới | 0 | Chấp nhận | Xác minh biên dưới được bao gồm |
| P03 | Trong lớp hợp lệ, sát biên dưới | 1 | Chấp nhận | Xác minh giá trị kế tiếp sau 0 |
| P04 | Đại diện bên trong lớp hợp lệ | 50 | Chấp nhận | Xác minh một giá trị thông thường |
| P05 | Trong lớp hợp lệ, sát biên trên | 99 | Chấp nhận | Xác minh giá trị ngay trước 100 |
| P06 | Tại biên trên | 100 | Chấp nhận | Xác minh biên trên được bao gồm |
| P07 | Ngoài biên trên | 101 | Từ chối | Đại diện lớp lớn hơn 100 |
| P08 | Giá trị thiếu | `null` | Từ chối | Kiểm tra lớp đầu vào không có giá trị |

P02 và P06 là những trường hợp dễ phát hiện lỗi dùng điều kiện loại trừ nhầm đầu mút. P01 và P07 kiểm tra hai lớp không hợp lệ. P03, P04 và P05 cho thấy miền hợp lệ hoạt động cả gần biên lẫn ở bên trong.

### Biểu diễn bằng JUnit 5

`@ParameterizedTest` cho phép chạy cùng một hành vi với nhiều bộ dữ liệu. Mỗi dòng trong `@CsvSource` tương ứng một trường hợp trong danh sách kiểm thử:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.api.Test;

final class DiscountPolicy {
    boolean accepts(Integer percentage) {
        return percentage != null
                && percentage >= 0
                && percentage <= 100;
    }
}

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest(name = "percentage {0} is accepted: {1}")
    @CsvSource({
            "-1, false",
            "0, true",
            "1, true",
            "50, true",
            "99, true",
            "100, true",
            "101, false"
    })
    void acceptsOnlyPercentagesInsideTheInclusiveRange(
            Integer percentage,
            boolean expected) {
        assertEquals(expected, policy.accepts(percentage));
    }

    @Test
    void rejectsMissingPercentage() {
        assertFalse(policy.accepts(null));
    }
}
```

Các dòng dữ liệu tương ứng trực tiếp với danh sách P01–P07; test riêng cho `null` tương ứng P08. Khi chạy theo TDD, có thể thêm một dòng dữ liệu hoặc một trường hợp mới, quan sát kiểm thử thất bại vì hành vi chưa được hỗ trợ, triển khai thay đổi tối thiểu rồi chạy lại toàn bộ nhóm kiểm thử.

Có thể thay `@CsvSource` bằng `@MethodSource` khi cần tạo đối tượng phức tạp hoặc mô tả trường hợp có nhiều trường dữ liệu.

## 5. Áp dụng cho các loại dữ liệu khác

### Độ dài chuỗi

Giả sử tên hiển thị phải có từ 2 đến 30 ký tự. Các lớp có thể gồm chuỗi ngắn hơn 2, chuỗi dài từ 2 đến 30 và chuỗi dài hơn 30. Các điểm biên cần thử là độ dài `1`, `2`, `3`, `29`, `30`, `31`. Cần xác định rõ hệ thống đếm ký tự Unicode theo code point, đơn vị UTF-16 hay byte; một ký tự có dấu hoặc emoji có thể chiếm nhiều đơn vị tùy cách triển khai.

### Danh sách phần tử

Nếu một yêu cầu cho phép danh sách có từ 1 đến 10 phần tử, các lớp là danh sách rỗng, danh sách có từ 1 đến 10 phần tử và danh sách có hơn 10 phần tử. Các giá trị biên đáng chú ý là kích thước `0`, `1`, `2`, `9`, `10`, `11`. Ngoài kích thước, nếu thứ tự, phần tử trùng lặp hoặc phần tử `null` ảnh hưởng đến hành vi thì cần tạo lớp riêng cho các điều kiện đó.

### Ngày tháng

Nếu một chương trình chấp nhận ngày đặt lịch từ ngày bắt đầu đến ngày kết thúc, hãy kiểm tra ngày trước ngày bắt đầu, đúng ngày bắt đầu, ngày ngay sau đó, ngày ngay trước ngày kết thúc, đúng ngày kết thúc và ngày sau ngày kết thúc. Cần xác định múi giờ, thời điểm bắt đầu/kết thúc trong ngày và quy tắc có bao gồm hai đầu mút hay không.

### Enum và trạng thái

Với một trường trạng thái, mỗi nhóm trạng thái có cùng hành vi có thể là một lớp. Ví dụ, các trạng thái `PENDING` và `PROCESSING` có thể cho phép hủy, trong khi `COMPLETED` và `CANCELLED` không cho phép. Hãy nhóm theo quy tắc thực tế, sau đó chọn đại diện cho từng nhóm. Nếu từng trạng thái có chuyển tiếp khác nhau, cần tách lớp hoặc dùng bảng chuyển trạng thái cụ thể hơn.

## 6. Khi có nhiều tham số: tránh tổ hợp tràn lan

Một chức năng có thể phụ thuộc vào nhiều đầu vào như loại khách hàng, trạng thái tài khoản và giá trị đơn hàng. Nếu mỗi đầu vào có ba lớp, kiểm thử mọi tổ hợp sẽ tạo ra (3^3 = 27) trường hợp; với nhiều tham số, số lượng tăng rất nhanh.

Hãy bắt đầu bằng cách kiểm tra từng quy tắc độc lập: mỗi lớp của từng tham số cần có đại diện. Sau đó, bổ sung các tổ hợp có ý nghĩa nghiệp vụ, chẳng hạn tài khoản bị khóa dù đơn hàng đủ điều kiện, hoặc khách hàng ưu tiên có giới hạn riêng. Nếu kết quả phụ thuộc vào nhiều điều kiện kết hợp, bảng quyết định giúp liệt kê các tổ hợp và kết quả mong đợi một cách có hệ thống. Kỹ thuật pairwise có thể giảm số tổ hợp khi mục tiêu là bao phủ mọi cặp giá trị, nhưng không thay thế các trường hợp kết hợp quan trọng đã biết hoặc các quy tắc an toàn.

Ví dụ, nếu chính sách giảm giá yêu cầu cả tài khoản đang hoạt động và phần trăm nằm trong khoảng hợp lệ, cần kiểm tra ít nhất một trường hợp phần trăm hợp lệ với tài khoản hoạt động, và một trường hợp phần trăm hợp lệ với tài khoản bị khóa. Không nên chỉ kiểm tra từng điều kiện riêng rồi giả định tích hợp của chúng chắc chắn đúng.

## 7. Ghi danh sách kiểm thử sao cho có thể rà soát

Một danh sách kiểm thử có thể được ghi trong bảng hoặc trong nguồn dữ liệu của test tham số hóa. Dù dùng cách nào, mỗi trường hợp nên có:

- **Mã trường hợp:** định danh ổn định để thảo luận và đối chiếu.
- **Lớp hoặc biên được bao phủ:** cho biết vì sao cần trường hợp này.
- **Tiền điều kiện:** trạng thái tài khoản, dữ liệu đã tồn tại hoặc cấu hình liên quan.
- **Đầu vào:** giá trị cụ thể được truyền vào.
- **Kết quả mong đợi:** kết quả trả về, lỗi hoặc tác động quan sát được.
- **Mức ưu tiên:** ưu tiên cao cho ranh giới nghiệp vụ quan trọng, luồng thanh toán, quyền truy cập và dữ liệu có thể gây mất mát.

Khi rà soát, hãy kiểm tra xem mỗi lớp có ít nhất một trường hợp đại diện chưa, mỗi biên quan trọng có được kiểm tra ở hai phía chưa, và có lớp đầu vào đặc biệt nào như `null`, rỗng hoặc sai định dạng chưa. Loại bỏ trường hợp trùng lặp nếu chúng kiểm tra cùng một hành vi mà không bổ sung rủi ro mới.

## 8. Những giới hạn cần nhớ

- Phân lớp tương đương dựa trên hiểu biết về yêu cầu. Nếu hiểu sai quy tắc, việc chia lớp cũng sai; cần làm rõ yêu cầu trước khi kết luận dữ liệu đại diện.
- Một giá trị đại diện không chứng minh mọi giá trị trong lớp đều đúng. Cần kết hợp kiểm thử khác, rà soát logic và kiểm thử dựa trên thuộc tính khi phù hợp.
- Giá trị biên không chỉ là số nhỏ nhất và lớn nhất. Biên có thể là thời điểm đổi ngày, số lượng phần tử, độ dài chuỗi, giới hạn quyền hoặc thời điểm hết hạn.
- Với số thực, ngày giờ và chuỗi Unicode, phải xác định độ chính xác, múi giờ và cách đo trước khi chọn giá trị “ngay sát” biên.
- Kiểm thử dữ liệu không thay thế kiểm thử tích hợp. Một bộ kiểm thử đơn vị có thể xác nhận quy tắc phân lớp, nhưng vẫn cần xác nhận dữ liệu được đọc, chuyển đổi và lưu đúng qua các ranh giới hệ thống.

## 9. Kết nối với chu trình Red–Green–Refactor

Trong TDD, danh sách lớp tương đương và giá trị biên giúp chọn hành vi tiếp theo cần mô tả. Hãy chọn một trường hợp có ý nghĩa, viết test trước và xác nhận nó thất bại vì đúng lý do. Sau đó viết mã tối thiểu để test thành công. Khi các test liên quan đều xanh, refactor mã và cấu trúc dữ liệu kiểm thử để dễ đọc hơn, rồi chạy lại toàn bộ nhóm.

Không cần viết tất cả test case của một tính năng trong một lần rồi mới triển khai. Có thể xây dựng danh sách ban đầu để thấy phạm vi, sau đó thực hiện từng lát nhỏ theo Red–Green–Refactor. Khi yêu cầu thay đổi, cập nhật lớp tương đương, biên và kết quả mong đợi; danh sách kiểm thử phải phản ánh hợp đồng hiện tại.

Một danh sách tốt không phải danh sách dài nhất. Đó là danh sách mà mỗi trường hợp có lý do rõ ràng, các lớp hành vi khác nhau được đại diện, những ranh giới quan trọng được kiểm tra và người đọc có thể hiểu vì sao hệ thống phải cho kết quả ấy.
