# Phân biệt độ bao phủ dòng, nhánh và mức bao phủ yêu cầu

Khi đánh giá một bộ kiểm thử, con số “coverage” thường được dùng để nói về mức độ mã hoặc yêu cầu đã được kiểm tra. Tuy nhiên, độ bao phủ dòng, độ bao phủ nhánh và mức bao phủ yêu cầu đo những khía cạnh khác nhau. Một bộ test có thể chạy qua mọi dòng mã nhưng vẫn bỏ sót nhánh điều kiện; cũng có thể đạt độ bao phủ dòng và nhánh cao nhưng chưa kiểm tra một quy tắc nghiệp vụ quan trọng.

Muốn đánh giá chất lượng test suite, cần biết mỗi chỉ số trả lời câu hỏi nào, mẫu số được tính ra sao và những điều gì nó không chứng minh. Các chỉ số nên được dùng cùng nhau với việc rà soát assertion, dữ liệu biên, truy vết yêu cầu và phân tích rủi ro. Không nên coi một tỷ lệ coverage đơn lẻ là bằng chứng rằng phần mềm không còn lỗi.

## 1. Ba loại coverage trả lời ba câu hỏi khác nhau

| Loại bao phủ | Câu hỏi chính | Đơn vị được đo | Điều nó không tự chứng minh |
|---|---|---|---|
| **Line coverage – Bao phủ dòng** | Những dòng mã thực thi nào đã được chạy ít nhất một lần? | Dòng mã thực thi | Mọi nhánh, mọi giá trị đầu vào hoặc kết quả đều đã được kiểm tra đúng |
| **Branch coverage – Bao phủ nhánh** | Những hướng đi ra từ các điểm quyết định nào đã được thực thi? | Nhánh của điều kiện hoặc cấu trúc rẽ nhánh | Mọi tổ hợp điều kiện, dữ liệu biên hoặc yêu cầu nghiệp vụ đều đã được xác minh |
| **Requirements coverage – Bao phủ yêu cầu** | Những yêu cầu hoặc tiêu chí chấp nhận nào có test liên kết? | Yêu cầu, use case hoặc acceptance criterion | Mọi dòng/nhánh mã liên quan đều đã chạy, hoặc test liên kết đã kiểm tra đủ sâu |

Line và branch coverage thường được công cụ thu thập khi chạy test trên mã. Requirements coverage cần có danh sách yêu cầu được định danh và liên kết với test case, test suite hoặc bằng chứng kiểm thử. Nó phụ thuộc vào chất lượng quản lý yêu cầu và cách nhóm định nghĩa trạng thái “được bao phủ”.

## 2. Độ bao phủ dòng (Line coverage)

Line coverage đo tỷ lệ các dòng mã thực thi đã được chạy ít nhất một lần trong các test được đo. Một cách biểu diễn phổ biến là:

\[
\text{Line coverage} =
\frac{\text{Số dòng thực thi đã chạy}}{\text{Tổng số dòng thực thi được đo}}\times 100\%
\]

Ví dụ, nếu báo cáo ghi nhận 80 trong 100 dòng thực thi đã được chạy, line coverage là 80%. Một số công cụ dựa trên bytecode hoặc định nghĩa riêng về dòng thực thi, vì vậy không nên so sánh tỷ lệ từ hai công cụ hay hai cấu hình khác nhau mà chưa hiểu cách chúng tính mẫu số.

Line coverage hữu ích để tìm phần mã chưa có test đi qua. Nó đặc biệt hữu ích khi đánh giá một thay đổi mới: dòng nào được thêm nhưng không được chạy có thể là dấu hiệu thiếu test hoặc mã không còn cần thiết.

Tuy nhiên, chạy qua một dòng không đồng nghĩa đã kiểm tra đúng hành vi. Ví dụ, test có thể gọi một phương thức và chạy qua dòng `return total >= threshold`, nhưng không assertion kết quả, hoặc chỉ dùng giá trị khiến điều kiện trả về `true`. Dòng đã được thực thi, nhưng nhánh `false` vẫn có thể chưa được kiểm tra.

## 3. Độ bao phủ nhánh (Branch coverage)

Branch coverage đo tỷ lệ các nhánh tại điểm quyết định đã được thực thi. Với một câu lệnh `if`, thường có ít nhất hai hướng: điều kiện đúng và điều kiện sai. Với `switch`, các nhánh tương ứng với những trường hợp được công cụ ghi nhận. Biểu thức điều kiện phức hợp hoặc toán tử ba ngôi cũng có thể tạo ra các nhánh theo cách công cụ đo lường.

\[
\text{Branch coverage} =
\frac{\text{Số nhánh đã thực thi}}{\text{Tổng số nhánh được đo}}\times 100\%
\]

Ví dụ, một `if` chỉ được test với điều kiện đúng thì dòng trong nhánh đúng đã chạy, nhưng nhánh sai chưa được kiểm tra. Branch coverage làm lộ khoảng trống đó ngay cả khi line coverage có vẻ cao.

Branch coverage thường giúp tìm test còn thiếu cho:

- Cả hai hướng đúng/sai của điều kiện.
- Các trường hợp trong `switch` và nhánh mặc định.
- Nhánh xử lý thành công và lỗi.
- Điều kiện cho phép hoặc từ chối một hành động.
- Các nhánh liên quan đến quyền, trạng thái, giới hạn và dữ liệu không hợp lệ.

Branch coverage cũng có giới hạn. Nếu điều kiện gồm nhiều phần như `isMember && isDomestic`, test có thể đi qua cả kết quả đúng và sai của quyết định tổng thể nhưng chưa thử mọi tổ hợp của từng điều kiện. Một số tiêu chuẩn kiểm thử nghiêm ngặt hơn, như condition coverage hoặc Modified Condition/Decision Coverage (MC/DC), được dùng khi cần chứng minh ảnh hưởng độc lập của từng điều kiện. Branch coverage 100% không đồng nghĩa MC/DC 100%.

## 4. Ví dụ: line coverage có thể cao trong khi branch coverage còn thiếu

Giả sử chính sách vận chuyển miễn phí có quy tắc: đơn hàng trong nước của thành viên được miễn phí từ 300.000 đồng; khách vãng lai cần từ 500.000 đồng; đơn quốc tế không được miễn phí.

```java
enum CustomerType {
    MEMBER,
    GUEST
}

final class ShippingPolicy {
    private static final long MEMBER_THRESHOLD = 300_000L;
    private static final long GUEST_THRESHOLD = 500_000L;

    boolean hasFreeShipping(
            CustomerType customerType,
            boolean domestic,
            long total) {
        if (!domestic) {
            return false;
        }

        long threshold = customerType == CustomerType.MEMBER
                ? MEMBER_THRESHOLD
                : GUEST_THRESHOLD;

        return total >= threshold;
    }
}
```

Một bộ test ban đầu có thể gồm hai tình huống:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @Test
    void grantsFreeShippingToDomesticMemberAtThreshold() {
        assertTrue(policy.hasFreeShipping(CustomerType.MEMBER, true, 300_000));
    }

    @Test
    void rejectsInternationalOrder() {
        assertFalse(policy.hasFreeShipping(CustomerType.GUEST, false, 600_000));
    }
}
```

Hai test này đi qua các dòng thực thi trong phương thức: điều kiện điểm đến, nhánh trả về `false`, chọn ngưỡng, và kết quả so sánh. Tuy vậy, chúng chưa đi vào nhánh chọn ngưỡng cho khách vãng lai (`GUEST_THRESHOLD`), cũng chưa kiểm tra trường hợp tổng tiền thấp hơn ngưỡng. Vì vậy, line coverage có thể đạt 100% trong khi branch coverage chưa đạt 100%.

Điểm cần chú ý là test `rejectsInternationalOrder` dừng ở điều kiện `!domestic`; nó không kiểm tra logic ngưỡng của khách vãng lai. Việc một test có dữ liệu `GUEST` không có nghĩa nhánh `GUEST` đã chạy. Dữ liệu đầu vào chỉ ảnh hưởng đến nhánh được thực thi nếu chương trình thực sự đi tới điểm quyết định đó.

### Bổ sung test để kiểm tra các nhánh còn thiếu

Có thể dùng test tham số hóa để thể hiện rõ loại khách hàng, điểm đến, tổng tiền và kết quả mong đợi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingPolicyBranchTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @ParameterizedTest
    @CsvSource({
            "MEMBER, true, 300000, true",
            "MEMBER, true, 299999, false",
            "GUEST, true, 500000, true",
            "GUEST, true, 499999, false",
            "GUEST, false, 600000, false"
    })
    void evaluatesEachRelevantPolicyPath(
            CustomerType customerType,
            boolean domestic,
            long total,
            boolean expected) {
        assertEquals(
                expected,
                policy.hasFreeShipping(customerType, domestic, total));
    }
}
```

Các trường hợp mới đi qua nhánh khách vãng lai và cả hai kết quả của phép so sánh ngưỡng. Chúng cũng kiểm tra giá trị đúng tại ngưỡng và ngay dưới ngưỡng. Khi đánh giá branch coverage thực tế, hãy xem báo cáo của công cụ đang dùng vì cách đếm nhánh có thể phụ thuộc bytecode và cấu trúc điều kiện.

## 5. Mức bao phủ yêu cầu (Requirements coverage)

Requirements coverage đo mức độ các yêu cầu đã được liên kết với test hoặc bằng chứng xác minh. Đơn vị không phải dòng mã hay nhánh điều kiện, mà là yêu cầu, use case, quy tắc nghiệp vụ hoặc tiêu chí chấp nhận.

Một cách tính đơn giản:

\[
\text{Requirements coverage} =
\frac{\text{Số yêu cầu có test liên kết theo tiêu chí đã định}}{\text{Tổng số yêu cầu trong phạm vi}}\times 100\%
\]

Nhóm cần định nghĩa rõ “có test liên kết” nghĩa là gì. Có thể phân biệt các trạng thái:

- **Mapped:** đã có ít nhất một test case liên kết với yêu cầu.
- **Implemented:** test đã được triển khai trong test suite.
- **Executed:** test đã được chạy trong một lần kiểm thử xác định.
- **Passed:** test đã chạy và đạt kết quả mong đợi.
- **Failed/Blocked:** test đã chạy nhưng thất bại hoặc chưa thể chạy do phụ thuộc.

Nếu chỉ tính yêu cầu có liên kết, tỷ lệ cao cho thấy khả năng truy vết tốt nhưng chưa chứng minh test đã chạy hoặc đã pass. Nếu báo cáo tính yêu cầu đã có test pass, cần nêu rõ thời điểm chạy, môi trường và phiên bản phần mềm được xác minh.

### Ví dụ truy vết yêu cầu sang test

Với chính sách vận chuyển ở ví dụ trước, nhóm có thể định danh yêu cầu:

| ID yêu cầu | Nội dung | Test liên kết minh họa | Trạng thái ví dụ |
|---|---|---|---|
| SHIP-01 | Đơn trong nước của thành viên từ 300.000 đồng được miễn phí | `grantsFreeShippingToDomesticMemberAtThreshold` | Mapped; cần chạy để xác nhận |
| SHIP-02 | Đơn trong nước của thành viên dưới 300.000 đồng không được miễn phí | `rejectsMemberOrderBelowThreshold` | Mapped; cần chạy để xác nhận |
| SHIP-03 | Đơn trong nước của khách vãng lai từ 500.000 đồng được miễn phí | `grantsFreeShippingToGuestAtThreshold` | Mapped; cần chạy để xác nhận |
| SHIP-04 | Đơn trong nước của khách vãng lai dưới 500.000 đồng không được miễn phí | `rejectsGuestOrderBelowThreshold` | Mapped; cần chạy để xác nhận |
| SHIP-05 | Đơn quốc tế không được miễn phí bất kể tổng tiền | `rejectsInternationalOrder` | Mapped; cần chạy để xác nhận |

Khi cả năm yêu cầu trong phạm vi đều có test liên kết, mapped requirements coverage là 100%. Chỉ sau khi các test thực sự chạy và pass mới có thể báo cáo passed requirements coverage là 100%. Dù vậy, kết quả đó không chứng minh mọi dòng và nhánh trong phần triển khai đã chạy. Một yêu cầu có thể được kiểm tra bằng test ở cấp API hoặc acceptance test, trong khi một số dòng xử lý lỗi nội bộ vẫn chưa được thực thi.

Ngược lại, line coverage và branch coverage cao không đảm bảo mọi yêu cầu được kiểm tra. Mã có thể được thực thi qua test kỹ thuật nhưng chưa có assertion xác minh một quy tắc nghiệp vụ quan trọng, hoặc yêu cầu chưa được đưa vào test suite.

## 6. Lập ma trận truy vết yêu cầu (Requirements Traceability Matrix)

Ma trận truy vết liên kết yêu cầu với test case, loại kiểm thử và kết quả. Nó giúp nhóm phát hiện yêu cầu chưa có test, test không còn liên quan hoặc thay đổi yêu cầu chưa được phản ánh trong suite.

Một ma trận hữu ích thường có các cột:

- **Requirement ID:** mã yêu cầu ổn định.
- **Mô tả/tiêu chí chấp nhận:** hành vi có thể xác minh.
- **Test ID:** một hoặc nhiều test case liên kết.
- **Test level:** unit, integration, contract, API hoặc acceptance.
- **Kết quả gần nhất:** chưa chạy, pass, fail hoặc blocked.
- **Phiên bản/môi trường:** bản build và môi trường nơi test được thực hiện.
- **Chủ sở hữu/ghi chú:** người phụ trách hoặc lý do chưa bao phủ.

Ví dụ một yêu cầu có thể cần nhiều test: một test kiểm tra giá trị đúng tại ngưỡng, test khác kiểm tra ngay dưới ngưỡng, và integration test xác nhận dữ liệu cấu hình ngưỡng được nạp đúng. Một test cũng có thể xác minh nhiều yêu cầu nếu các tiêu chí có liên quan, nhưng liên kết phải đủ rõ để người rà soát biết assertion nào cung cấp bằng chứng cho tiêu chí nào.

Không nên gắn một test vào hàng loạt requirement chỉ để làm tỷ lệ tăng. Mỗi liên kết cần có bằng chứng cụ thể trong dữ liệu đầu vào, hành động hoặc assertion của test.

## 7. Vì sao cần cả ba loại coverage?

Ba chỉ số bổ sung cho nhau vì chúng nhìn vào ba lớp khác nhau:

| Tình huống | Line coverage | Branch coverage | Requirements coverage |
|---|---|---|---|
| Test chạy qua dòng tính ngưỡng nhưng chỉ thử thành viên | Có thể cao | Nhánh khách vãng lai còn thiếu | Có thể thiếu yêu cầu dành cho khách vãng lai |
| Test chạy cả hai hướng `if`, nhưng assertion không kiểm tra kết quả nghiệp vụ | Có thể cao | Có thể cao | Chưa chắc yêu cầu được xác minh |
| Acceptance test kiểm tra yêu cầu qua API nhưng không đi qua một nhánh xử lý lỗi hiếm | Có thể chưa cao | Có thể chưa cao | Yêu cầu chính có thể đã được bao phủ |
| Mã cũ chưa có test liên kết với yêu cầu hiện hành | Có thể cao do test kỹ thuật khác chạy qua | Có thể cao | Thấp hoặc không truy vết được |

Khi xem báo cáo, hãy đặt câu hỏi:

1. Có dòng mã quan trọng nào chưa được chạy không?
2. Có nhánh thành công, từ chối hoặc lỗi nào chưa được thực thi không?
3. Có yêu cầu hoặc tiêu chí chấp nhận nào chưa có test không?
4. Test liên kết có assertion thực sự chứng minh hành vi hay chỉ gọi mã?
5. Test đã chạy trên phiên bản và môi trường nào?

## 8. Coverage cao không đồng nghĩa test tốt

Coverage là chỉ số về phạm vi được thực thi hoặc truy vết, không trực tiếp đo chất lượng assertion. Một test có thể chạy qua nhiều dòng nhưng chỉ kiểm tra rằng phương thức không ném exception. Nếu kết quả trả về sai mà test không phát hiện, tỷ lệ line coverage vẫn có thể cao.

Ví dụ:

```java
@Test
void calculatesShippingPolicy() {
    policy.hasFreeShipping(CustomerType.MEMBER, true, 300_000);
}
```

Test gọi phương thức và thực thi mã, nhưng không kiểm tra kết quả. Một test có assertion rõ ràng hơn:

```java
@Test
void grantsFreeShippingAtMemberThreshold() {
    assertTrue(policy.hasFreeShipping(CustomerType.MEMBER, true, 300_000));
}
```

Ngay cả assertion đúng cũng chỉ bảo vệ một tình huống. Cần thêm test cho các lớp và biên khác theo yêu cầu. Có thể dùng mutation testing để đánh giá liệu test có phát hiện những thay đổi sai có chủ đích, chẳng hạn đổi `>=` thành `>` hoặc bỏ một điều kiện. Mutation score cũng có giới hạn, nhưng có thể bổ sung bằng chứng về khả năng phát hiện lỗi của assertion.

## 9. Các mức coverage nâng cao và tổ hợp điều kiện

Khi một quyết định có nhiều điều kiện, branch coverage tổng thể có thể chưa đủ. Xét:

```java
if (isMember && isDomestic && total >= threshold) {
    grantFreeShipping();
}
```

Branch coverage tập trung vào kết quả của quyết định tổng thể. Test có thể làm điều kiện tổng thể đúng một lần và sai một lần, nhưng không nhất thiết chứng minh từng điều kiện con có thể độc lập làm thay đổi kết quả.

Các khái niệm liên quan:

- **Condition coverage:** mỗi điều kiện con nhận cả giá trị đúng và sai ít nhất một lần.
- **Condition/Decision coverage:** kiểm tra cả kết quả quyết định tổng thể và giá trị đúng/sai của từng điều kiện con.
- **MC/DC:** chứng minh mỗi điều kiện con có thể độc lập ảnh hưởng đến kết quả quyết định trong khi các điều kiện khác được giữ phù hợp.
- **Path coverage:** kiểm tra các đường đi thực thi qua tổ hợp nhánh; số đường đi có thể tăng rất lớn, đặc biệt khi có vòng lặp.

Không phải mọi dự án đều cần MC/DC hoặc path coverage đầy đủ. Các kỹ thuật này phù hợp khi rủi ro cao hoặc tiêu chuẩn ngành yêu cầu. Với phần mềm nghiệp vụ thông thường, branch coverage kết hợp test biên, bảng quyết định và truy vết yêu cầu thường là cơ sở thực tế; lựa chọn cuối cùng cần dựa trên rủi ro và tiêu chuẩn của dự án.

## 10. Cách cải thiện test suite dựa trên báo cáo coverage

Một quy trình hữu ích là:

1. **Xác định phạm vi đo.** Chọn module, package hoặc phần mã thay đổi; loại trừ mã sinh tự động hoặc mã không thuộc phạm vi nếu có lý do rõ ràng.
2. **Chạy test và tạo báo cáo.** Dùng cùng công cụ, phiên bản và cấu hình giữa các lần so sánh.
3. **Tìm dòng chưa được chạy.** Xác định mã mới, nhánh lỗi hoặc đoạn mã chết; quyết định cần test hay cần loại bỏ mã không dùng.
4. **Tìm nhánh chưa được chạy.** Bổ sung trường hợp đúng/sai, thành công/thất bại, hợp lệ/không hợp lệ và các điều kiện biên.
5. **Đối chiếu yêu cầu.** Kiểm tra mỗi acceptance criterion có test liên kết và assertion tương ứng chưa.
6. **Đánh giá chất lượng assertion.** Xem test có thất bại khi thay đổi sai có ý nghĩa hay không; cân nhắc mutation testing cho phần rủi ro cao.
7. **Ưu tiên theo rủi ro.** Xử lý trước logic thanh toán, quyền truy cập, dữ liệu, giới hạn và các nhánh có tác động lớn.
8. **Đo lại sau thay đổi.** Chạy lại suite và xem cả ba góc độ, không chỉ nhìn phần trăm tổng.

## 11. Dùng coverage trong quy trình TDD

Trong TDD, test được viết trước để mô tả một hành vi nhỏ. Coverage có thể hỗ trợ đánh giá sau mỗi vòng nhưng không thay thế việc xác định hành vi:

1. **Red:** viết test cho một yêu cầu hoặc nhánh chưa được hỗ trợ và xác nhận test thất bại đúng lý do.
2. **Green:** triển khai tối thiểu để test thành công; chạy test liên quan.
3. **Refactor:** cải thiện cấu trúc mà không đổi hành vi; chạy lại test để xác nhận.
4. **Đánh giá coverage:** xem dòng và nhánh nào được thực thi, đồng thời cập nhật liên kết test với yêu cầu.
5. **Bổ sung test có chủ đích:** thêm trường hợp biên, nhánh lỗi hoặc acceptance criterion còn thiếu dựa trên rủi ro.

Không nên viết test chỉ để tô xanh dòng chưa được chạy. Trước tiên hãy hỏi dòng đó đại diện cho hành vi nào, có cần tồn tại không và test nào chứng minh hành vi đó. Nếu mã không thể được gọi qua giao diện hợp lý, có thể cần xem lại thiết kế hoặc loại bỏ mã chết.

## 12. Thiết lập ngưỡng coverage có trách nhiệm

Một nhóm có thể đặt ngưỡng line hoặc branch coverage trong CI để ngăn chất lượng test suy giảm. Khi thiết lập, cần:

- Chọn ngưỡng theo mức rủi ro, lịch sử chất lượng và loại mã; không áp một con số duy nhất cho mọi module.
- Theo dõi coverage của phần mã mới hoặc phần thay đổi để tránh mã cũ có tỷ lệ thấp kéo lùi hoặc che khuất chất lượng thay đổi mới.
- Không khuyến khích test rỗng hoặc assertion yếu chỉ để đạt tỷ lệ.
- Xem xét mã sinh tự động, adapter mỏng và mã khó kiểm thử theo chính sách minh bạch.
- Kết hợp báo cáo requirements coverage và review test case để biết yêu cầu nào chưa có bằng chứng.
- Theo dõi xu hướng và lý do ngoại lệ thay vì chỉ nhìn một lần đo.

Ngưỡng coverage là một hàng rào cảnh báo, không phải mục tiêu tối ưu hóa độc lập. Một suite có tỷ lệ thấp hơn nhưng tập trung vào các quy tắc rủi ro cao có thể hữu ích hơn suite đạt 100% bằng nhiều test không có assertion ý nghĩa.

## 13. Checklist đánh giá bộ kiểm thử

- Line coverage có cho thấy các phần mã quan trọng chưa được thực thi không?
- Branch coverage có bao gồm các hướng thành công, từ chối và lỗi không?
- Điều kiện phức hợp có cần condition coverage hoặc MC/DC không?
- Mỗi yêu cầu và tiêu chí chấp nhận có ID và test liên kết không?
- Định nghĩa requirements coverage có phân biệt mapped, executed và passed không?
- Các test liên kết có assertion cụ thể và dữ liệu đại diện/biên không?
- Có dùng mutation testing hoặc review để đánh giá sức mạnh assertion ở phần rủi ro cao không?
- Báo cáo được tạo từ cùng công cụ, cấu hình và phiên bản phù hợp để so sánh không?
- Ngưỡng coverage có thúc đẩy test có ý nghĩa thay vì chạy mã cho đủ phần trăm không?

Line coverage cho biết mã nào đã chạy; branch coverage cho biết những hướng quyết định nào đã được thực thi; requirements coverage cho biết yêu cầu nào có bằng chứng kiểm thử được liên kết. Kết hợp ba góc nhìn với assertion chất lượng, test biên và đánh giá rủi ro giúp nhóm hiểu bộ test đang bảo vệ điều gì và còn thiếu bằng chứng ở đâu.
