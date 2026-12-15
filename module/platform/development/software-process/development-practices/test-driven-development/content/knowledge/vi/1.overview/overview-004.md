# Phân biệt TDD, viết kiểm thử trước và viết kiểm thử sau

Khi phát triển phần mềm, nhóm có thể viết bài kiểm thử trước khi viết mã sản phẩm, hoặc viết mã trước rồi mới bổ sung kiểm thử. Test-Driven Development (TDD) cũng bắt đầu bằng kiểm thử, nhưng còn quy định một nhịp làm việc ngắn và lặp lại: **Red – Green – Refactor**. Phân biệt ba cách làm này giúp chọn đúng quy trình cho từng thay đổi và hiểu vì sao TDD dùng kiểm thử để định hướng thiết kế, chứ không chỉ để xác nhận mã đã viết.

## 1. Ba cách tiếp cận

### Test-Driven Development (TDD)

TDD là phương pháp phát triển trong đó một bài kiểm thử tự động mô tả hành vi cần có trước khi viết phần mã sản phẩm tương ứng. Người phát triển làm việc theo từng lát nhỏ:

1. **Red – Đỏ:** viết một kiểm thử cho hành vi tiếp theo và chạy nó. Kiểm thử phải thất bại vì hành vi chưa được triển khai hoặc chưa đúng.
2. **Green – Xanh:** viết lượng mã sản phẩm tối thiểu để kiểm thử chuyển sang thành công. Mục tiêu ở bước này là đáp ứng hành vi vừa nêu.
3. **Refactor – Tái cấu trúc:** cải thiện tên, cấu trúc hoặc cách tổ chức mã trong khi giữ nguyên hành vi. Chạy lại kiểm thử để xác nhận thay đổi không làm hỏng chức năng.

Sau đó, lặp lại chu trình với hành vi nhỏ tiếp theo. Vì vậy, TDD không có nghĩa là viết toàn bộ bộ kiểm thử cho một tính năng rồi mới bắt đầu lập trình. Điểm cốt lõi là vòng phản hồi ngắn, liên tục và có bước tái cấu trúc sau khi mã đã chạy đúng.

### Viết kiểm thử trước (test-first)

Test-first là cách tổ chức công việc trong đó người phát triển viết kiểm thử trước mã sản phẩm. Kiểm thử có thể mô tả hợp đồng của một hàm, một API hoặc một yêu cầu nghiệp vụ. Cách làm này giúp làm rõ kỳ vọng trước khi quyết định cách cài đặt.

TDD là một hình thức test-first có kỷ luật cụ thể: viết một kiểm thử nhỏ, quan sát nó thất bại, làm cho nó thành công bằng thay đổi tối thiểu, rồi tái cấu trúc trước khi chuyển sang hành vi tiếp theo. Một nhóm cũng có thể viết trước nhiều kiểm thử cho cả tính năng rồi mới triển khai tất cả trong một lượt. Đó vẫn là test-first theo nghĩa rộng, nhưng chưa chắc là TDD nếu nhóm không duy trì chu trình Red–Green–Refactor.

### Viết kiểm thử sau (test-after)

Với test-after, người phát triển viết mã sản phẩm trước, sau đó mới tạo kiểm thử để xác nhận hành vi hiện có. Cách này thường gặp khi bổ sung kiểm thử cho hệ thống cũ, kiểm tra một phần mã đã hoàn thành hoặc tạo lưới bảo vệ trước khi sửa đổi.

Test-after vẫn có thể phát hiện lỗi và ngăn lỗi tái xuất hiện. Tuy nhiên, nếu chỉ quan sát cách mã đang hoạt động rồi viết kiểm thử theo đó, người viết dễ vô tình kiểm tra lại chính giả định hoặc lỗi trong phần cài đặt. Vì vậy, cần đối chiếu hành vi với yêu cầu, quy tắc nghiệp vụ hoặc hợp đồng đã thống nhất.

## 2. So sánh trực tiếp

| Khía cạnh | TDD | Test-first nói chung | Test-after |
|---|---|---|---|
| Thời điểm viết kiểm thử | Trước từng thay đổi nhỏ trong mã sản phẩm | Trước mã sản phẩm; có thể viết theo từng bước hoặc theo nhóm | Sau khi đã có mã sản phẩm |
| Nhịp làm việc | Red → Green → Refactor, lặp liên tục | Không bắt buộc một chu trình cố định | Mã → kiểm thử → sửa lỗi nếu phát hiện |
| Mục đích chính | Dùng hành vi mong đợi để dẫn dắt triển khai và thiết kế | Làm rõ kỳ vọng trước khi cài đặt | Xác minh, ghi nhận hoặc bảo vệ hành vi của mã đã tồn tại |
| Phản hồi | Thường rất nhanh vì mỗi vòng chỉ xử lý một thay đổi nhỏ | Phụ thuộc vào cách chia nhỏ công việc và thời điểm chạy kiểm thử | Có thể đến muộn hơn, sau khi đã viết nhiều mã |
| Cơ hội định hướng thiết kế | Cao: kiểm thử buộc người viết suy nghĩ về cách sử dụng trước khi cài đặt | Có, nhưng phụ thuộc mức độ kiểm thử được dùng để định hướng từng bước | Thấp hơn: thiết kế ban đầu đã hình thành trước khi có kiểm thử |
| Tình huống thường gặp | Quy tắc nghiệp vụ, logic miền, xử lý dữ liệu và mã thường xuyên được chỉnh sửa | Xác định hợp đồng API hoặc chuẩn bị bộ kiểm thử cho một phạm vi triển khai | Hệ thống cũ, kiểm thử đặc tả hành vi hiện hữu, kiểm tra mã đã có |

Ba cách tiếp cận không bảo đảm chất lượng chỉ nhờ thứ tự viết kiểm thử. Chất lượng còn phụ thuộc vào việc kiểm thử có phản ánh đúng yêu cầu, có kiểm tra các trường hợp quan trọng và có đủ độc lập với chi tiết cài đặt hay không.

## 3. Cùng một yêu cầu dưới ba cách làm

Giả sử cửa hàng miễn phí vận chuyển cho đơn hàng có tổng tiền từ 500.000 đồng trở lên. Điều kiện tại đúng ngưỡng là quan trọng: đơn hàng 500.000 đồng được miễn phí, còn đơn hàng 499.999 đồng thì không.

### Theo TDD: kiểm thử dẫn đường cho mã

Trước tiên, viết kiểm thử mô tả hai phía của ngưỡng bằng JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    void qualifiesAtTheFreeShippingThreshold() {
        assertTrue(ShippingPolicy.hasFreeShipping(500_000));
    }

    @Test
    void doesNotQualifyBelowTheThreshold() {
        assertFalse(ShippingPolicy.hasFreeShipping(499_999));
    }
}
```

Ở bước Red, có thể tạo khung triển khai tối thiểu để mã biên dịch nhưng hành vi chưa đúng:

```java
final class ShippingPolicy {
    static boolean hasFreeShipping(long orderTotal) {
        return false;
    }
}
```

Chạy kiểm thử: trường hợp tại ngưỡng thất bại vì phương thức trả về `false`. Đây là tín hiệu mong đợi của bước Red; nếu kiểm thử thất bại do cấu hình JUnit hoặc lỗi khởi tạo môi trường, đó chưa phải bằng chứng rằng yêu cầu nghiệp vụ đã được kiểm tra.

Ở bước Green, thay đổi tối thiểu để đáp ứng điều kiện:

```java
final class ShippingPolicy {
    static boolean hasFreeShipping(long orderTotal) {
        return orderTotal >= 500_000;
    }
}
```

Chạy lại toàn bộ kiểm thử liên quan. Khi cả hai trường hợp đều thành công, có thể Refactor, chẳng hạn đặt ngưỡng vào một hằng số có tên rõ ràng:

```java
final class ShippingPolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;

    static boolean hasFreeShipping(long orderTotal) {
        return orderTotal >= FREE_SHIPPING_THRESHOLD;
    }
}
```

Việc tách hằng số không làm thay đổi quy tắc nghiệp vụ. Chạy lại kiểm thử sau tái cấu trúc để xác nhận hành vi vẫn được giữ nguyên. Vòng tiếp theo có thể bổ sung một hành vi khác, ví dụ cách xử lý tổng tiền bằng không hoặc dữ liệu đầu vào không hợp lệ, nếu những trường hợp đó thuộc yêu cầu của hệ thống.

### Theo test-first nhưng không nhất thiết là TDD

Người phát triển có thể soạn trước một danh sách kiểm thử cho mọi trường hợp của chính sách vận chuyển, ví dụ tại ngưỡng, thấp hơn ngưỡng, cao hơn ngưỡng và dữ liệu không hợp lệ. Sau đó, họ triển khai toàn bộ logic rồi mới chạy và điều chỉnh cả nhóm kiểm thử.

Kiểm thử vẫn được viết trước mã sản phẩm, nên đây là test-first. Tuy nhiên, nếu nhóm không dùng từng lần thất bại để dẫn dắt một thay đổi nhỏ, không xác nhận lại sau mỗi bước và bỏ qua nhịp Refactor, quy trình đó không thể hiện đầy đủ TDD.

### Theo test-after

Người phát triển có thể viết `ShippingPolicy.hasFreeShipping` trước, dựa trên yêu cầu hoặc cách hiểu ban đầu về quy tắc. Sau đó họ mới tạo hai kiểm thử JUnit như ví dụ trên để xác nhận kết quả tại 500.000 và 499.999 đồng.

Hai kiểm thử này vẫn hữu ích và có thể phát hiện lỗi, chẳng hạn dùng phép so sánh `>` thay vì `>=`. Khác biệt là phản hồi từ kiểm thử chỉ xuất hiện sau khi phần triển khai đã được viết. Nếu yêu cầu về ngưỡng chưa được làm rõ từ đầu, người viết test-after có thể chỉ xác nhận lại cách hiểu đã được mã hóa mà không phát hiện quy tắc thực sự cần áp dụng.

## 4. Chọn cách làm theo hoàn cảnh

- **Ưu tiên TDD** khi logic có quy tắc rõ ràng, nhiều trường hợp biên hoặc thường xuyên được thay đổi. Chu trình nhỏ giúp phát hiện sai lệch sớm và khuyến khích mã có giao diện dễ kiểm thử.
- **Dùng test-first theo nghĩa rộng** khi cần thống nhất hợp đồng trước khi nhiều người hoặc nhiều thành phần cùng triển khai. Sau khi thống nhất, vẫn nên chia công việc thành các lát nhỏ để nhận phản hồi sớm.
- **Dùng test-after** khi cần bổ sung kiểm thử cho mã cũ, ghi nhận hành vi đang được hệ thống sử dụng hoặc kiểm tra một phần triển khai đã tồn tại. Trước khi cố định hành vi, hãy xác nhận nó đúng với yêu cầu và không phải là lỗi cần sửa.
- **Kết hợp linh hoạt** khi phù hợp. Ví dụ, có thể viết kiểm thử đặc tả cho một API trước khi triển khai, dùng TDD cho phần logic nghiệp vụ bên trong, rồi bổ sung kiểm thử tích hợp sau khi kết nối các thành phần.

Khi sửa lỗi, một cách hiệu quả là tạo kiểm thử tái hiện lỗi trước khi sửa mã. Kiểm thử ban đầu phải thất bại vì lỗi cần xử lý; sau khi sửa, nó thành công và tiếp tục ngăn lỗi quay lại. Dù hệ thống được phát triển ban đầu theo test-after, bước sửa lỗi này vẫn có thể áp dụng nhịp test-first hoặc TDD.

## 5. Những điểm cần kiểm tra để tránh hiểu sai

1. **Kiểm thử phải thất bại vì đúng lý do.** Ở bước Red, xác nhận lỗi phản ánh hành vi còn thiếu. Lỗi biên dịch ngoài dự kiến, cấu hình sai hoặc phụ thuộc chưa khởi tạo không chứng minh yêu cầu đã được kiểm tra.
2. **Mỗi vòng nên đủ nhỏ.** Một kiểm thử tập trung vào một hành vi giúp xác định nguyên nhân khi có lỗi và giữ thời gian phản hồi ngắn.
3. **Kiểm tra cả ranh giới và trường hợp biên.** Với điều kiện so sánh, hãy kiểm tra giá trị ngay dưới ngưỡng, tại ngưỡng và ngay trên ngưỡng khi chúng thuộc yêu cầu.
4. **Kiểm thử hành vi quan sát được.** Ưu tiên kết quả hoặc hợp đồng mà người gọi quan tâm; tránh phụ thuộc quá mức vào tên biến, phương thức riêng hoặc cấu trúc nội bộ có thể thay đổi khi Refactor.
5. **Refactor khi kiểm thử đang xanh.** Thay đổi cấu trúc sau khi đã có một mốc hành vi an toàn, rồi chạy lại kiểm thử để phát hiện hồi quy.
6. **Quản lý phụ thuộc có chủ đích.** Khi một đơn vị mã phụ thuộc vào dịch vụ bên ngoài, đồng hồ hoặc hệ thống lưu trữ, có thể dùng test double để kiểm soát phản hồi và làm kiểm thử ổn định. Chỉ thay thế phụ thuộc khi điều đó giúp kiểm tra hành vi cần thiết; không để mock che khuất lỗi tích hợp.
7. **Không đồng nhất TDD với kiểm thử đầy đủ.** TDD không tự chứng minh yêu cầu đúng, không thay thế kiểm thử tích hợp, kiểm thử đầu cuối hoặc kiểm thử thăm dò, và độ bao phủ cao không đồng nghĩa mọi hành vi quan trọng đã được xác minh.

## 6. Tự kiểm tra trước khi chọn quy trình

Trước một thay đổi, hãy tự hỏi:

- Hành vi mong đợi có thể diễn đạt thành một kiểm thử nhỏ và quan sát được không?
- Có trường hợp biên nào dễ bị bỏ sót, như giá trị đúng bằng ngưỡng không?
- Kiểm thử có thể chạy nhanh và độc lập với dịch vụ bên ngoài không?
- Nếu mã đã tồn tại, hành vi hiện tại có đúng với yêu cầu hay chỉ là hành vi lịch sử cần ghi nhận?
- Sau khi kiểm thử thành công, có thể cải thiện cấu trúc mà không đổi hành vi không?

Nếu có thể mô tả hành vi rõ ràng và muốn nhận phản hồi ở từng bước, hãy bắt đầu bằng TDD. Nếu mục tiêu trước mắt là thống nhất hợp đồng, test-first là lựa chọn phù hợp; nếu cần bảo vệ hoặc tìm hiểu mã hiện hữu, test-after có thể là bước khởi đầu thực tế. Dù chọn cách nào, kiểm thử tốt cần phản ánh yêu cầu độc lập với cách cài đặt và được chạy lại thường xuyên.
