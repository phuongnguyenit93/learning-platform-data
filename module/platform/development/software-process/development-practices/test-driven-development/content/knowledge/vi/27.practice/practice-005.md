# Tái hiện một lỗi, sửa bằng TDD và giữ lại kiểm thử hồi quy

Một lỗi chỉ được sửa an toàn khi nhóm có thể tái hiện nó bằng một kịch bản rõ ràng và giữ kịch bản đó thành test. Nếu chỉ sửa mã theo phỏng đoán rồi kiểm tra thủ công một lần, lỗi có thể quay lại trong lần refactor hoặc thay đổi tiếp theo.

Trong Test-Driven Development (TDD), ta chuyển báo cáo lỗi thành một test có thể chạy lặp lại. Test cần thể hiện kết quả đúng theo yêu cầu, thất bại trên phiên bản đang có lỗi, rồi chuyển xanh sau thay đổi nhỏ nhất. Test đó được giữ lại như **kiểm thử hồi quy (regression test)** để cảnh báo nếu cùng lỗi xuất hiện lần nữa.

Bài thực hành này dùng Java và JUnit 5 để xử lý một lỗi biên trong chính sách giảm giá theo số lượng. Quy tắc đã xác nhận là đơn có từ năm sản phẩm trở lên được giảm 5% subtotal. Mã hiện tại chỉ áp dụng giảm giá khi có hơn năm sản phẩm, vì vậy đơn có đúng năm sản phẩm bị tính sai.

## 1. Bắt đầu từ báo cáo lỗi có thể kiểm chứng

Giả sử nhóm hỗ trợ nhận được báo cáo:

> Đơn có đúng năm sản phẩm không được áp dụng giảm giá theo số lượng, dù chính sách bán hàng quy định từ năm sản phẩm trở lên được giảm 5%.

Không nên bắt đầu bằng cách đổi ngay toán tử trong mã. Trước tiên, hãy xác định các dữ kiện để phân biệt lỗi thật với dữ liệu hoặc môi trường không đúng:

| Dữ kiện | Giá trị của kịch bản |
|---|---|
| Hành vi cần kiểm tra | Giảm giá theo số lượng sản phẩm |
| Điều kiện nghiệp vụ | Từ 5 sản phẩm trở lên được giảm 5% |
| Subtotal | 10.000 đồng |
| Số lượng sản phẩm | 5 |
| Kết quả đúng | Giảm 500 đồng |
| Kết quả quan sát ở phiên bản lỗi | Giảm 0 đồng |
| Thành phần liên quan | VolumeDiscountPolicy |

Yêu cầu “từ năm sản phẩm trở lên” bao gồm chính giá trị 5. Đây là điểm biên cần kiểm tra. Nếu yêu cầu chỉ nói “nhiều hơn năm”, expected sẽ khác; vì vậy phải xác nhận cách diễn đạt với chủ sở hữu quy tắc trước khi viết test.

Một báo cáo lỗi tốt còn ghi nhận phiên bản ứng dụng, môi trường, dữ liệu đầu vào và đường đi của thao tác. Với ví dụ tính toán thuần này, không cần mạng, database hoặc thời gian thực nên có thể tạo kịch bản tái lập hoàn toàn trong bộ nhớ.

## 2. Xác định kết quả đúng trước khi xem cách sửa

Chuyển yêu cầu thành ví dụ số học:

\[
\text{discount} = 10.000 \times 5\% = 500 \text{ đồng}
\]

Expected phải đến từ quy tắc nghiệp vụ đã xác nhận. Không lấy kết quả hiện tại của chương trình làm expected. Nếu mã đang trả 0 đồng, việc viết assertEquals(0, actual) chỉ ghi lại lỗi thay vì phát hiện nó.

Trước khi viết test, hãy ghi lại hợp đồng nhỏ:

- Đầu vào: subtotal không âm và số lượng sản phẩm đã được xác thực.
- Điều kiện: số lượng từ 5 trở lên.
- Kết quả: giảm 5% subtotal.
- Dưới 5 sản phẩm: không áp dụng khoản giảm này.
- Đơn vị tiền: số nguyên biểu diễn đồng hoặc đơn vị tiền nhỏ nhất của hệ thống.

Trong ví dụ này, giả định dữ liệu đầu vào đã qua kiểm tra hợp lệ ở tầng trước. Bài chỉ tập trung vào ranh giới số lượng; xử lý số lượng âm, làm tròn và giới hạn giá trị cần có hợp đồng riêng nếu sản phẩm yêu cầu.

## 3. Đọc implementation hiện tại để hiểu đường đi của lỗi

Giả sử mã hiện tại là:

~~~java
public final class VolumeDiscountPolicy {
    public long discountInCents(long subtotalInCents, int itemCount) {
        if (itemCount <= 5) {
            return 0L;
        }

        return subtotalInCents * 5 / 100;
    }
}
~~~

Điều kiện itemCount <= 5 khiến số lượng đúng bằng 5 đi vào nhánh trả về 0. Số lượng 6 mới được giảm. Đây là giả thuyết nguyên nhân dựa trên mã; test tiếp theo sẽ xác nhận rằng đường đi này tạo ra sai lệch quan sát được.

Đừng thay <= thành < ngay ở bước này. Nếu sửa trước khi viết test, ta sẽ mất cơ hội chứng minh test có thể tái hiện lỗi trên phiên bản cũ.

## 4. Red — viết test hồi quy tối thiểu

Viết test cho đúng dữ liệu trong báo cáo. Test cần gọi implementation thật của VolumeDiscountPolicy và kiểm tra kết quả công khai:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class VolumeDiscountPolicyTest {
    private final VolumeDiscountPolicy policy =
        new VolumeDiscountPolicy();

    @Test
    void grantsDiscountAtMinimumEligibleItemCount() {
        long discount = policy.discountInCents(10_000L, 5);

        assertEquals(500L, discount);
    }
}
~~~

Chạy riêng test này trước khi sửa production code. Ví dụ với Maven Wrapper:

~~~bash
./mvnw -Dtest=VolumeDiscountPolicyTest test
~~~

Hoặc với Gradle Wrapper:

~~~bash
./gradlew test --tests "*VolumeDiscountPolicyTest"
~~~

Chọn lệnh tương ứng với build tool của dự án. Trên phiên bản đang có lỗi, kết quả mong đợi của lần chạy Red là:

~~~text
expected: <500>
 but was: <0>
~~~

Đây là thất bại có ý nghĩa vì:

1. JUnit đã tìm thấy và thực thi test.
2. Test gọi đúng phương thức discountInCents.
3. Đầu vào khớp với báo cáo lỗi.
4. Assertion so sánh actual với expected tính từ quy tắc.
5. Sai lệch nằm ở kết quả giảm giá, không phải ở setup hoặc môi trường.

Nếu test không được tìm thấy, bị skipped, không biên dịch hoặc dừng ở lỗi khởi tạo, chưa thể kết luận đã có Red đúng. Hãy xử lý nguyên nhân đó trước khi thay đổi logic nghiệp vụ.

## 5. Phân biệt lỗi được tái hiện với lỗi của test

Khi chạy Red, đọc báo cáo và stack trace thay vì chỉ nhìn build màu đỏ:

| Kết quả | Có tái hiện lỗi nghiệp vụ không? | Việc cần làm |
|---|---|---|
| Assertion báo expected 500, actual 0 | Có, nếu đầu vào và yêu cầu đúng | Tiếp tục Green |
| No tests found hoặc test count bằng 0 | Chưa | Kiểm tra discovery, source set và bộ lọc |
| Compilation error | Chưa | Kiểm tra package, import, chữ ký và dependency |
| NullPointerException trong Arrange/setup | Chưa | Sửa fixture để test đi đến hành vi cần kiểm tra |
| Timeout hoặc lỗi kết nối không liên quan | Chưa | Cô lập phụ thuộc hoặc sửa môi trường test |
| Test xanh ngay trên implementation lỗi | Chưa có bằng chứng | Kiểm tra SUT, assertion, dữ liệu và nhánh thực thi |

Một test đỏ do sai expected cũng không phải bằng chứng lỗi sản phẩm. Nếu chưa xác nhận quy tắc “từ năm sản phẩm trở lên”, expected 500 có thể không đúng. Vì vậy, bằng chứng nghiệp vụ và bằng chứng thực thi cần được kiểm tra riêng.

Với lỗi tính toán thuần này, không cần mock policy đang kiểm tra. Nếu mock VolumeDiscountPolicy rồi cấu hình mock trả 500, test chỉ xác minh cấu hình mock chứ không tái hiện lỗi trong implementation thật.

## 6. Green — sửa ít nhất để test chuyển xanh

Sau khi có Red đúng, thay điều kiện để chỉ các số lượng nhỏ hơn 5 bị loại khỏi ưu đãi:

~~~java
public final class VolumeDiscountPolicy {
    public long discountInCents(long subtotalInCents, int itemCount) {
        if (itemCount < 5) {
            return 0L;
        }

        return subtotalInCents * 5 / 100;
    }
}
~~~

Khác biệt nằm ở toán tử:

| Điều kiện | Số lượng 4 | Số lượng 5 | Số lượng 6 |
|---|---:|---:|---:|
| Trước sửa: itemCount <= 5 trả 0 | 0 | 0 | 500 |
| Sau sửa: itemCount < 5 trả 0 | 0 | 500 | 500 |

Chạy lại VolumeDiscountPolicyTest. Test phải chuyển xanh. Nếu không, kiểm tra xem có đang chạy đúng module, đúng source set và đúng phiên bản mã vừa sửa không.

Không thêm abstraction hoặc refactor lớn trong cùng bước Green. Mục tiêu là sửa đúng điều kiện gây lỗi để reviewer có thể nhìn thấy quan hệ giữa test đỏ và thay đổi mã.

## 7. Bổ sung trường hợp lân cận để bảo vệ ranh giới

Test hồi quy ban đầu bảo vệ chính trường hợp trong báo cáo: đúng năm sản phẩm. Có thể bổ sung các trường hợp ngay dưới và ngay trên ngưỡng để mô tả đầy đủ ranh giới:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class VolumeDiscountBoundaryTest {
    private final VolumeDiscountPolicy policy =
        new VolumeDiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "4, 0",
        "6, 500"
    })
    void handlesCountsAroundMinimumThreshold(
        int itemCount,
        long expectedDiscount
    ) {
        assertEquals(
            expectedDiscount,
            policy.discountInCents(10_000L, itemCount)
        );
    }
}
~~~

Test hồi quy tại đúng ngưỡng vẫn nằm trong VolumeDiscountPolicyTest; test tham số bổ sung kiểm tra phía dưới và phía trên. Có thể gộp các trường hợp thành một parameterized test nếu dự án muốn ít test method hơn, miễn là dữ liệu tại ngưỡng 5 vẫn được giữ lại.

Không cần thêm hàng loạt giá trị ngẫu nhiên nếu chúng không tăng khả năng phát hiện lỗi. Chọn dữ liệu đại diện cho từng nhánh và từng điểm chuyển:

- 4: ngay dưới ngưỡng, không giảm.
- 5: tại ngưỡng, phải giảm.
- 6: ngay trên ngưỡng, vẫn giảm.

Nếu quy tắc có nhiều ngưỡng, hãy kiểm tra mỗi ngưỡng với giá trị ngay dưới, đúng tại và ngay trên nó.

## 8. Refactor — giữ hành vi trong khi cải thiện thiết kế

Sau khi test xanh, xem xét liệu mã có thể rõ hơn mà không đổi hợp đồng hay không. Với ví dụ nhỏ này, implementation đã đủ đơn giản; không cần tạo factory, strategy hoặc framework chính sách giảm giá chỉ để có thêm cấu trúc.

Nếu sau này chính sách có nhiều mức, có thể đặt ngưỡng và tỷ lệ thành hằng số:

~~~java
public final class VolumeDiscountPolicy {
    private static final int MINIMUM_ITEM_COUNT = 5;
    private static final int DISCOUNT_PERCENT = 5;

    public long discountInCents(long subtotalInCents, int itemCount) {
        if (itemCount < MINIMUM_ITEM_COUNT) {
            return 0L;
        }

        return subtotalInCents * DISCOUNT_PERCENT / 100;
    }
}
~~~

Sau mỗi refactor, chạy lại test hồi quy và test ranh giới. Nếu một thay đổi chỉ đổi tên biến hoặc trích xuất hằng số nhưng làm test hành vi thất bại, hãy kiểm tra xem có vô tình đổi điều kiện hay phép tính không.

Không viết lại expected để test xanh sau refactor. Expected đại diện cho hợp đồng và chỉ thay đổi khi quy tắc nghiệp vụ được thay đổi có chủ đích.

## 9. Kiểm tra test có thực sự bắt được lỗi đã sửa

Sau khi test xanh, có thể thử một thay đổi sai có kiểm soát để xác nhận test nhạy với lỗi:

1. Tạm đổi điều kiện đúng itemCount < 5 thành itemCount <= 5.
2. Chạy lại test hồi quy tại ngưỡng 5.
3. Xác nhận test thất bại với expected 500 và actual 0.
4. Khôi phục điều kiện đúng itemCount < 5.
5. Chạy lại và xác nhận test xanh.

Đây là một phép thử mutation thủ công. Nó kiểm tra xem test có phát hiện đúng lỗi biên đã được sửa hay không. Không commit hoặc để lại implementation mutant.

Nếu test vẫn xanh khi điều kiện bị đổi sai, kiểm tra:

- Test có thực sự được thực thi không?
- Test có gọi instance thật của VolumeDiscountPolicy không?
- Expected có phải là 500 không?
- Có đang chạy nhầm class hoặc module không?
- Có cấu hình test nào bỏ qua test này không?

Một lần chạy xanh sau khi khôi phục mã xác nhận test và implementation đúng đang đồng bộ trong môi trường hiện tại. Nó không thay thế việc chạy bộ test liên quan trong CI.

## 10. Giữ test hồi quy trong bộ kiểm thử

Khi lỗi đã sửa, không xóa test chỉ vì nó từng được tạo để điều tra một báo cáo cụ thể. Test hồi quy cần được giữ cùng các test khác và chạy tự động trong pipeline.

Tên test nên mô tả điều kiện và kết quả, ví dụ:

- grantsDiscountAtMinimumEligibleItemCount
- doesNotGrantDiscountBelowMinimumItemCount
- continuesGrantingDiscountAboveMinimumItemCount

Tên như testBug123 hoặc testFix không cho người đọc biết hành vi nào được bảo vệ. Có thể ghi mã ticket trong phần mô tả test hoặc commit, nhưng tên test vẫn nên nêu quy tắc.

Khi một yêu cầu mới thay đổi chính sách, hãy cập nhật test theo quyết định đã xác nhận. Đừng xóa test hồi quy âm thầm; lịch sử thay đổi cần cho biết quy tắc cũ đã được thay thế bởi quy tắc nào.

## 11. Nếu lỗi chỉ xuất hiện trong một luồng lớn

Không phải lỗi nào cũng tái hiện được bằng cách gọi trực tiếp một phương thức. Có thể lỗi chỉ xuất hiện khi một số thành phần phối hợp, dữ liệu được lưu hoặc request đi qua nhiều tầng.

Hãy thu hẹp từ đường đi thực tế:

1. Ghi lại request hoặc dữ liệu đầu vào gây lỗi.
2. Xác định use case, service và các phụ thuộc được gọi.
3. Tìm điểm nhỏ nhất vẫn tái hiện sai lệch.
4. Thay thế các hệ thống ngoài không thuộc phạm vi bằng fake hoặc stub có dữ liệu cố định.
5. Giữ lại test ở tầng thấp nhất có thể tái hiện lỗi và thêm integration test nếu lỗi nằm ở ranh giới giữa các thành phần.

Ví dụ, nếu API trả tổng tiền sai do policy giảm giá, unit test cho policy là nơi tốt để bảo vệ điều kiện ngưỡng. Nếu lỗi chỉ xảy ra vì API chuyển số lượng sản phẩm thành sai giá trị, cần thêm test ở tầng chuyển đổi request hoặc integration test cho luồng đó.

Không ép mọi lỗi thành unit test nếu nguyên nhân nằm ở serialization, transaction hoặc cấu hình tích hợp. Chọn tầng test theo nơi hợp đồng bị vi phạm.

## 12. Những sai lầm thường gặp khi sửa lỗi bằng TDD

**Sửa mã trước khi có test tái hiện.** Nhóm không biết test có thể phát hiện lỗi cũ hay không. Hãy chạy test trên phiên bản lỗi trước.

**Viết expected theo actual.** Test sẽ hợp thức hóa lỗi. Expected phải dựa trên yêu cầu đã xác nhận.

**Chỉ kiểm tra một đầu vào xa ranh giới.** Test với 10 sản phẩm không phát hiện được lỗi chỉ xảy ra ở đúng 5. Hãy kiểm tra giá trị biên.

**Mock thành phần đang được kiểm tra.** Test không chạy logic thật và không thể tái hiện lỗi trong implementation.

**Nhầm lỗi setup với Red.** NullPointerException, lỗi compile hoặc test không được tìm thấy chưa chứng minh quy tắc nghiệp vụ sai.

**Sửa nhiều thứ cùng lúc.** Khi test chuyển xanh, khó xác định thay đổi nào đã giải quyết lỗi. Hãy ưu tiên thay đổi tối thiểu.

**Xóa regression test sau khi sửa.** Lỗi cũ có thể quay lại mà pipeline không phát hiện.

**Bỏ qua test sau refactor.** Một test xanh trước refactor không chứng minh thay đổi cấu trúc vẫn giữ hành vi.

**Chỉ kiểm tra trên máy cá nhân.** Test cần nằm trong suite và được chạy ở pipeline phù hợp để bảo vệ các lần thay đổi sau.

## 13. Quy trình thực hành có thể lặp lại

Với mỗi báo cáo lỗi, áp dụng chuỗi thao tác sau:

1. Ghi lại đầu vào, kết quả sai, phiên bản và môi trường.
2. Xác nhận yêu cầu đúng với người sở hữu quy tắc nếu còn mơ hồ.
3. Tìm đường đi của dữ liệu và thành phần tạo ra kết quả sai.
4. Tạo test nhỏ nhất tái hiện lỗi trên phiên bản hiện tại.
5. Chạy test và xác nhận Red đến từ assertion expected/actual.
6. Sửa phần mã tối thiểu để đạt Green.
7. Bổ sung các trường hợp biên gần điều kiện gây lỗi.
8. Refactor nếu có giá trị và chạy lại test sau mỗi bước.
9. Thử mutation có chủ đích để xác nhận regression test bắt được lỗi đại diện.
10. Khôi phục implementation đúng, chạy test liên quan và đưa regression test vào pipeline.
11. Ghi lại quyết định và liên kết test với báo cáo lỗi để người bảo trì hiểu lý do tồn tại của nó.

## 14. Danh sách tự kiểm tra

- [ ] Báo cáo lỗi có đầu vào và kết quả sai cụ thể.
- [ ] Quy tắc đúng đã được xác nhận, đặc biệt tại giá trị biên.
- [ ] Expected được tính từ yêu cầu, không sao chép actual.
- [ ] Test chạy trên phiên bản có lỗi và thất bại tại assertion mong đợi.
- [ ] Test không bị skipped và không dừng ở lỗi setup hoặc môi trường.
- [ ] Test gọi implementation thật của thành phần đang kiểm tra.
- [ ] Thay đổi production code là nhỏ và trực tiếp giải quyết nguyên nhân.
- [ ] Test chuyển xanh sau khi sửa.
- [ ] Các trường hợp ngay dưới, tại và ngay trên ngưỡng được bảo vệ.
- [ ] Mutation có chủ đích làm test hồi quy thất bại.
- [ ] Implementation đúng được khôi phục và test chạy xanh lần nữa.
- [ ] Regression test được giữ trong suite và pipeline.
- [ ] Test được đặt ở tầng phù hợp với nơi hợp đồng bị vi phạm.

Một lỗi được sửa bằng TDD khi nhóm có thể chỉ ra test nào tái hiện nó, vì sao test đỏ, thay đổi nào làm test xanh và test nào sẽ phát hiện nếu lỗi quay lại. Giữ lại kịch bản đó trong bộ kiểm thử giúp báo cáo lỗi trở thành một phần của tri thức có thể chạy của dự án, hỗ trợ các lần sửa và refactor tiếp theo an toàn hơn.
