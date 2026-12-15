# Chạy các kiểm thử liên quan và xử lý lỗi hồi quy

Trong bước Xanh (Green) của Test-Driven Development (TDD), lập trình viên viết lượng mã tối thiểu để kiểm thử mới chuyển sang thành công. Tuy nhiên, một kiểm thử mới chạy xanh chưa đủ chứng minh thay đổi an toàn. Mã vừa sửa có thể ảnh hưởng đến hành vi cũ trong cùng lớp, thành phần phụ thuộc hoặc luồng nghiệp vụ liên quan.

Vì vậy, sau khi kiểm thử mới thành công, cần chạy lại các kiểm thử liên quan và xử lý mọi lỗi hồi quy được phát hiện. Lỗi hồi quy (regression) là lỗi xuất hiện khi một thay đổi làm hỏng hành vi đã hoạt động trước đó. Bộ kiểm thử hiện có đóng vai trò ghi nhớ những hành vi đã được xác nhận; chạy lại chúng giúp phát hiện tác động ngoài dự kiến trước khi tiếp tục Refactor hoặc tích hợp thay đổi.

## 1. Vì sao phải chạy kiểm thử liên quan sau khi đạt Green?

Một thay đổi thường tác động đến nhiều hành vi hơn trường hợp mới đang được phát triển. Ví dụ, khi thêm cách tính giảm giá 10%, lập trình viên có thể vô tình làm sai trường hợp giảm giá 0%, giảm giá 100% hoặc cách xử lý số tiền âm.

Kiểm thử mới chỉ xác nhận quy tắc vừa bổ sung. Các kiểm thử cũ xác nhận những hành vi mà hệ thống đã hỗ trợ. Chạy cả hai nhóm giúp trả lời hai câu hỏi:

- Chức năng mới có đáp ứng yêu cầu không?
- Những hành vi đã được xác nhận trước đó có còn hoạt động không?

Nếu chỉ chạy test mới, thay đổi có thể được xem là hoàn thành dù một luồng cũ đã bị hỏng. Nếu chạy toàn bộ kiểm thử sau mỗi thay đổi nhỏ mà không có thứ tự phù hợp, phản hồi có thể chậm và khó xác định nguyên nhân. Cần mở rộng phạm vi chạy theo từng bước.

## 2. Chạy kiểm thử từ phạm vi hẹp đến rộng

Một trình tự thực hành cân bằng giữa tốc độ phản hồi và độ bao phủ là:

1. **Chạy test mới:** xác nhận test được JUnit phát hiện và chuyển sang trạng thái thành công sau khi triển khai.
2. **Chạy các test cùng lớp:** kiểm tra những hành vi khác của thành phần vừa thay đổi.
3. **Chạy nhóm test của thành phần hoặc module liên quan:** phát hiện ảnh hưởng đến các caller, repository, adapter hoặc dịch vụ sử dụng thành phần đó.
4. **Chạy kiểm thử tích hợp phù hợp:** xác nhận các ranh giới như cơ sở dữ liệu, message broker hoặc API được kết nối đúng.
5. **Chạy bộ kiểm thử rộng hơn trong CI:** xác nhận thay đổi trong bối cảnh của ứng dụng và các module được tích hợp.

Không phải mọi thay đổi đều cần chạy mọi loại kiểm thử ở mỗi vòng lặp. Hãy xác định phạm vi dựa trên các thành phần bị ảnh hưởng và rủi ro của thay đổi. Một thay đổi thuần túy trong hàm tính toán có thể cần test đơn vị và nhóm test của module; thay đổi cách ghi dữ liệu cần thêm kiểm thử tích hợp cơ sở dữ liệu.

| Phạm vi | Mục đích | Khi nào nên chạy |
|---|---|---|
| Test mới | Xác nhận hành vi vừa thêm hoặc sửa | Ngay sau khi viết mã |
| Cùng lớp | Phát hiện ảnh hưởng đến hành vi lân cận | Sau mỗi thay đổi trong lớp |
| Thành phần/module | Kiểm tra caller và phụ thuộc gần | Khi thay đổi API, logic hoặc trạng thái dùng chung |
| Tích hợp | Kiểm tra tương tác qua ranh giới thật | Khi thay đổi persistence, cấu hình hoặc adapter |
| Suite rộng/CI | Kiểm tra tác động trên toàn hệ thống | Trước khi hợp nhất hoặc phát hành theo quy trình nhóm |

Nếu bộ kiểm thử có thể phân loại bằng JUnit `@Tag`, nhóm có thể chạy riêng test đơn vị, tích hợp hoặc nhóm chậm theo cấu hình build. Việc gắn tag cần nhất quán và được cấu hình trong dự án; đừng tự giả định một tag hay lệnh chạy cụ thể khi dự án chưa quy định.

## 3. Ví dụ: test mới xanh nhưng test cũ phát hiện hồi quy

Giả sử `DiscountCalculator` đã có quy tắc giữ nguyên số tiền khi tỷ lệ giảm giá bằng 0. Nhóm bổ sung hành vi giảm giá theo phần trăm.

Các kiểm thử JUnit 5 có thể mô tả cả hành vi mới và hành vi đã tồn tại:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void keepsAmountWhenDiscountIsZero() {
        assertEquals(1000, calculator.apply(1000, 0));
    }

    @Test
    void appliesTenPercentDiscount() {
        assertEquals(900, calculator.apply(1000, 10));
    }

    @Test
    void removesFullAmountWhenDiscountIsOneHundredPercent() {
        assertEquals(0, calculator.apply(1000, 100));
    }
}
```

Một triển khai đơn giản có thể là:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        if (amount < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid discount input");
        }

        return amount - amount * percent / 100;
    }
}
```

Nếu lập trình viên viết nhầm `amount * percent / 100` thành giá trị trả về, test giảm giá 10% có thể nhận `100` thay vì `900`, còn test 0% có thể vẫn xanh. Ngược lại, nếu công thức sai theo cách làm thay đổi trường hợp 0%, kiểm thử cũ sẽ phát hiện lỗi. Vì vậy, test mới và test cũ bổ sung bằng chứng cho những phần khác nhau của hợp đồng.

Các giá trị trong ví dụ dùng số nguyên để tập trung vào kiểm thử hồi quy. Với nghiệp vụ tiền tệ thật, cần xác định đơn vị lưu trữ, quy tắc làm tròn và kiểu số phù hợp trước khi viết assertion.

## 4. Đọc kết quả thất bại và phân loại nguyên nhân

Khi một kiểm thử thất bại, đừng vội sửa dòng assertion hoặc thay đổi mã theo phỏng đoán. Trước hết, đọc thông tin JUnit cung cấp:

- Tên lớp và phương thức test thất bại.
- Assertion nào không thỏa mãn.
- Giá trị mong đợi (expected) và giá trị thực tế (actual), nếu có.
- Stack trace và dòng mã nơi lỗi phát sinh.
- Test thất bại ổn định hay chỉ xuất hiện trong một số lần chạy.

Sau đó phân loại lỗi. Những nhóm thường gặp gồm:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Expected khác actual | Logic mới làm thay đổi hành vi cũ | Kiểm tra công thức, điều kiện và dữ liệu đầu vào |
| Ngoại lệ xuất hiện ngoài dự kiến | Thay đổi luồng xử lý hoặc điều kiện null/biên | Đọc stack trace và kiểm tra hợp đồng lỗi |
| Không tìm thấy test hoặc test không biên dịch | Cấu hình, import, tên test hoặc chữ ký API | Xác nhận test được phát hiện và biên dịch đúng |
| Test chỉ thất bại khi chạy cùng nhóm | Trạng thái dùng chung hoặc phụ thuộc thứ tự | Chạy riêng, kiểm tra fixture và cleanup |
| Test lúc xanh lúc đỏ | Thời gian, mạng, đồng thời hoặc dữ liệu không ổn định | Tìm nguồn không xác định và cô lập phụ thuộc |
| Kiểm thử tích hợp thất bại | Cấu hình, schema, hợp đồng hoặc adapter | Kiểm tra log và ranh giới tích hợp |

Không phải mọi lỗi xuất hiện sau commit đều là lỗi hồi quy do thay đổi mã. Môi trường kiểm thử có thể không sẵn sàng, dữ liệu có thể bị chia sẻ hoặc một dịch vụ bên ngoài có thể gián đoạn. Cần có bằng chứng trước khi kết luận.

## 5. Quy trình điều tra một lỗi hồi quy

Khi một test cũ thất bại sau thay đổi, hãy xử lý theo trình tự sau:

1. **Giữ lại bằng chứng:** ghi nhận test, expected, actual, stack trace và commit hoặc thay đổi liên quan.
2. **Tái hiện lỗi:** chạy test thất bại riêng để xem lỗi có xuất hiện ổn định không.
3. **Chạy lại cùng nhóm:** xác định lỗi chỉ xuất hiện riêng lẻ hay chỉ khi chạy cùng các test khác.
4. **Thu hẹp thay đổi:** xem những dòng mã, điều kiện, API hoặc phụ thuộc đã thay đổi gần đây.
5. **Tạo tình huống tối thiểu:** giảm dữ liệu và bước thực thi xuống mức đủ tái hiện lỗi.
6. **Xác định hợp đồng:** kiểm tra hành vi mong đợi có còn đúng theo yêu cầu hiện tại không.
7. **Sửa nguyên nhân:** điều chỉnh mã, fixture, cấu hình hoặc test tùy theo nguyên nhân đã xác nhận.
8. **Chạy lại kiểm thử:** chạy test tái hiện, các test liên quan và phạm vi rộng hơn cần thiết.

Chạy lại test riêng lẻ là bước chẩn đoán, không phải cách khắc phục. Nếu một test chập chờn chỉ tình cờ xanh ở lần chạy sau, nguyên nhân thiếu ổn định vẫn còn và có thể xuất hiện lại trong CI.

## 6. Quyết định sửa mã hay sửa kiểm thử

Khi test cũ thất bại, cần xác định hợp đồng đã thay đổi hay mã vừa làm sai hành vi cũ.

**Sửa mã sản phẩm** khi yêu cầu vẫn giữ nguyên nhưng kết quả thực tế không còn đáp ứng yêu cầu. Ví dụ, quy tắc 0% giảm giá vẫn phải giữ nguyên giá trị, nhưng thuật toán mới trả về 0.

**Sửa kiểm thử** khi yêu cầu đã được thay đổi có chủ đích và test cũ đang khẳng định một hành vi không còn đúng. Khi đó, cần cập nhật đặc tả hoặc quyết định nghiệp vụ tương ứng, rồi viết assertion phản ánh hợp đồng mới. Không sửa test chỉ vì nó đang thất bại hoặc gây cản trở cho việc hoàn thành tính năng.

**Sửa fixture hoặc cấu hình kiểm thử** khi test phụ thuộc vào dữ liệu dùng chung, môi trường hoặc tài nguyên không được chuẩn bị đúng. Bảo đảm việc thay đổi fixture không che giấu một lỗi thực trong mã sản phẩm.

Không nên xóa, bỏ qua hoặc vô hiệu hóa một test hồi quy chỉ để pipeline xanh. Nếu test đã lỗi thời, hãy xác nhận lý do, cập nhật kiểm thử phù hợp và lưu lại quyết định thay đổi hợp đồng.

## 7. Dùng test list và test double để khoanh vùng lỗi

Test list giúp xác định hành vi nào bị ảnh hưởng. Khi một test thất bại, đối chiếu nó với các biến thể đã liệt kê:

- Lỗi xảy ra ở đầu vào hợp lệ, giá trị biên hay dữ liệu không hợp lệ?
- Lỗi liên quan đến trạng thái ban đầu hoặc chuyển trạng thái nào?
- Phụ thuộc nào trả về kết quả khác dự kiến?
- Có tác động phụ nào xuất hiện hoặc bị thiếu?

Với kiểm thử đơn vị, test double có thể cố định phản hồi của phụ thuộc để tái hiện một nhánh cụ thể. Ví dụ, stub cổng thanh toán có thể luôn trả về từ chối để kiểm tra hệ thống không xác nhận đơn hàng khi thanh toán thất bại. Khi đã cô lập được logic, kiểm thử tích hợp cần xác nhận adapter thật chuyển đổi kết quả từ cổng thanh toán đúng cách.

Không nên thay tất cả phụ thuộc bằng mock trong mọi test. Một số lỗi chỉ xuất hiện khi các thành phần thật phối hợp, chẳng hạn sai ánh xạ dữ liệu hoặc transaction không được commit. Chọn test double cho mục tiêu cô lập và dùng kiểm thử tích hợp cho hợp đồng tại ranh giới.

## 8. Xử lý kiểm thử chập chờn và phụ thuộc môi trường

Một kiểm thử chập chờn (flaky test) cho kết quả không ổn định dù mã và điều kiện có vẻ không thay đổi. Những nguồn phổ biến gồm:

- Dùng thời gian hệ thống thực hoặc phụ thuộc vào múi giờ.
- Dùng dữ liệu cơ sở dữ liệu chung mà test khác có thể thay đổi.
- Chờ theo thời gian cố định thay vì chờ một điều kiện xác định.
- Gọi mạng hoặc dịch vụ bên ngoài không được kiểm soát.
- Chạy song song nhưng chia sẻ tệp, cổng mạng, tài khoản hoặc biến trạng thái.
- Không dọn tài nguyên sau khi test thất bại.

Hướng xử lý:

1. Làm cho dữ liệu đầu vào và thời gian có thể kiểm soát, ví dụ truyền `Clock` cố định.
2. Cấp dữ liệu và tài nguyên riêng cho từng test hoặc từng lần chạy.
3. Dùng callback vòng đời, `@TempDir` và `try-with-resources` để quản lý tài nguyên.
4. Thay phụ thuộc ngoài bằng stub/fake khi kiểm tra logic đơn vị.
5. Với kiểm thử đồng thời, xác nhận cơ chế đồng bộ và điều kiện hoàn tất thay vì dựa vào `Thread.sleep` tùy tiện.
6. Chạy test nhiều lần và cả trong chế độ song song để xác nhận nguyên nhân đã được loại bỏ.

Nếu cần tạm thời đánh dấu một test là không ổn định để điều tra, hãy ghi rõ lý do, người phụ trách và kế hoạch xử lý theo quy trình nhóm. Việc tạm loại khỏi một nhóm CI không được xem là sửa lỗi và không nên làm mất khả năng theo dõi.

## 9. Khi nào cần thêm kiểm thử hồi quy mới?

Nếu điều tra cho thấy một lỗi không có test nào phát hiện trước đó, hãy bổ sung một kiểm thử mô tả đúng tình huống gây lỗi. Với lỗi có thể tái hiện ở mức đơn vị, viết test trước khi sửa mã:

1. Tạo dữ liệu tối thiểu để tái hiện lỗi.
2. Viết assertion về hành vi đúng theo hợp đồng.
3. Chạy test và xác nhận nó thất bại trên mã đang lỗi.
4. Sửa mã để test chuyển sang thành công.
5. Chạy các test cũ và test liên quan để xác nhận không phát sinh lỗi mới.
6. Giữ test trong bộ kiểm thử để bảo vệ hành vi về sau.

Nếu lỗi chỉ xuất hiện khi nhiều thành phần phối hợp, hãy viết kiểm thử tích hợp ở đúng ranh giới. Không cố mô phỏng toàn bộ hệ thống trong một test đơn vị nếu điều đó không tái hiện được nguyên nhân.

## 10. Đưa việc chạy kiểm thử vào quy trình CI

Tích hợp liên tục (Continuous Integration - CI) tự động chạy các kiểm thử khi có commit hoặc pull request. Một pipeline có thể chia thành các giai đoạn:

```text
Commit / Pull request
        |
        v
Biên dịch và kiểm tra tĩnh
        |
        v
Kiểm thử đơn vị
        |
        v
Kiểm thử tích hợp
        |
        v
Kiểm thử đầu cuối phù hợp
        |
        v
Tổng hợp kết quả và báo cáo
```

Nếu một giai đoạn thất bại, pipeline cần hiển thị test, log và thông tin đủ để người phát triển xác định nguyên nhân. Quy trình nhóm thường yêu cầu xử lý lỗi trước khi hợp nhất mã vào nhánh chính.

Không nên chỉ quan tâm đến trạng thái xanh/đỏ của pipeline. Hãy xem báo cáo để biết test nào chạy, test nào bị bỏ qua, test nào không được phát hiện và có lỗi chập chờn hay không. Một pipeline xanh nhưng vô tình bỏ qua nhóm kiểm thử quan trọng không cung cấp bằng chứng đầy đủ.

## 11. Checklist trước khi hoàn thành bước Green

| Câu hỏi | Tiêu chí đạt |
|---|---|
| Test mới đã chạy thành công? | JUnit phát hiện và assertion đạt |
| Test cùng lớp đã chạy lại? | Các hành vi lân cận vẫn đúng |
| Phạm vi thành phần liên quan đã được kiểm tra? | Caller và phụ thuộc gần không bị ảnh hưởng |
| Kiểm thử tích hợp cần thiết đã chạy? | Ranh giới dữ liệu hoặc dịch vụ được xác nhận |
| Mọi lỗi thất bại đã được phân loại? | Biết lỗi sản phẩm, test, fixture hay môi trường |
| Lỗi hồi quy đã được sửa tận nguyên nhân? | Test tái hiện và test cũ đều xanh |
| Có test mới cho lỗi vừa phát hiện? | Lỗi có thể được phát hiện lại trong tương lai |
| CI đã chạy đúng nhóm test? | Không bỏ qua test quan trọng hoặc che giấu lỗi |

Một bước Green hoàn chỉnh cần chứng minh mã đáp ứng kiểm thử mới và giữ được những hành vi liên quan đã có. Chạy test theo phạm vi tăng dần, đọc kỹ lỗi và sửa đúng nguyên nhân giúp nhóm duy trì phản hồi nhanh mà vẫn bảo vệ hệ thống trước các thay đổi tiếp theo. Khi các kiểm thử liên quan đều xanh, có thể chuyển sang Refactor với bằng chứng tốt hơn về tính an toàn của thay đổi.
