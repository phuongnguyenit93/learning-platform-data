# Lợi ích, chi phí, điều kiện áp dụng và lộ trình học

Test-Driven Development (TDD) là cách phát triển phần mềm trong đó lập trình viên viết kiểm thử trước khi viết phần mã thực hiện hành vi. Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, mục tiêu là dùng kiểm thử tự động để mô tả hành vi, nhận phản hồi nhanh, rồi cải thiện thiết kế từng bước. JUnit, test double, kiểm thử trường hợp biên và cách xử lý phụ thuộc là những kỹ năng hỗ trợ quá trình đó.

TDD tạo ra giá trị rõ nhất khi phần mềm có hành vi cần được duy trì và thay đổi theo thời gian. Tuy nhiên, TDD cũng cần thời gian thiết kế và bảo trì kiểm thử. Vì vậy, quyết định áp dụng nên dựa trên rủi ro của hành vi, tốc độ phản hồi của bộ kiểm thử, khả năng kiểm soát phụ thuộc và kinh nghiệm của nhóm.

## TDD vận hành như thế nào?

Một vòng TDD gồm ba bước lặp ngắn:

1. **Red – viết kiểm thử thất bại.** Chọn một hành vi nhỏ, diễn đạt kết quả mong đợi bằng kiểm thử và chạy kiểm thử để xác nhận nó thất bại vì hành vi chưa được triển khai. Một lỗi biên dịch hoặc lỗi cấu hình không chứng minh được yêu cầu đã được kiểm thử.
2. **Green – viết mã tối thiểu để kiểm thử thành công.** Chỉ bổ sung phần xử lý cần thiết cho ví dụ đang thất bại. Tránh xây dựng trước các khả năng chưa có yêu cầu hoặc chưa có kiểm thử dẫn dắt.
3. **Refactor – cải thiện cấu trúc.** Khi các kiểm thử đã xanh, chỉnh tên, tách hàm, giảm trùng lặp hoặc làm rõ ranh giới trách nhiệm. Chạy lại kiểm thử sau mỗi thay đổi để bảo đảm hành vi vẫn đúng.

Chu trình này được lặp lại cho từng quy tắc nhỏ. Một kiểm thử tốt mô tả điều người dùng hoặc thành phần khác có thể quan sát được, thay vì phụ thuộc vào tên hàm nội bộ hay cách triển khai hiện tại.

Ví dụ, một cửa hàng tính phí giao hàng 30.000 đồng cho đơn dưới 500.000 đồng và miễn phí khi đơn đạt ngưỡng. Trước tiên, kiểm thử có thể diễn đạt quy tắc miễn phí:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ShippingFeeTest {
    @Test
    void waivesFeeWhenSubtotalReachesFreeShippingThreshold() {
        assertEquals(0, ShippingFee.calculate(500_000));
    }
}
```

Nếu `ShippingFee.calculate` chưa tồn tại, nhóm tạo cấu trúc tối thiểu để biên dịch rồi chạy kiểm thử. Khi kiểm thử thất bại đúng như dự kiến, cài đặt nhỏ nhất có thể là:

```java
final class ShippingFee {
    static int calculate(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        return subtotal >= 500_000 ? 0 : 30_000;
    }
}
```

Tiếp theo, thêm kiểm thử cho đơn ngay dưới ngưỡng và giá trị không hợp lệ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class ShippingFeeTest {
    @Test
    void chargesFeeBelowFreeShippingThreshold() {
        assertEquals(30_000, ShippingFee.calculate(499_999));
    }

    @Test
    void waivesFeeAtFreeShippingThreshold() {
        assertEquals(0, ShippingFee.calculate(500_000));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFee.calculate(-1));
    }
}
```

Ví dụ minh họa các trạng thái kiểm thử sau khi phát triển; trong thực hành TDD, hãy thêm từng trường hợp theo vòng Red–Green–Refactor và chạy lại bộ kiểm thử sau mỗi bước. Hai giá trị `499_999` và `500_000` nằm sát hai phía của ngưỡng nên giúp phát hiện lỗi dùng nhầm toán tử `>` thay vì `>=`.

## Lợi ích của TDD

### Làm rõ yêu cầu trước khi triển khai

Viết kiểm thử buộc nhóm chuyển mô tả chung thành ví dụ có đầu vào và kết quả quan sát được. Những câu hỏi như “đúng ngưỡng được miễn phí hay phải lớn hơn ngưỡng?”, “đầu vào âm được xử lý thế nào?” được phát hiện sớm. Kiểm thử trở thành ví dụ thực thi được về hợp đồng của thành phần.

### Phát hiện hồi quy nhanh

Sau khi một hành vi được ghi lại bằng kiểm thử, những thay đổi về sau có thể chạy lại các ví dụ đó. Nếu sửa cách tính phí làm hỏng quy tắc miễn phí, bộ kiểm thử báo lỗi ngay trong quá trình phát triển hoặc trên CI. Phản hồi sớm thường giúp khoanh vùng nguyên nhân dễ hơn so với việc chỉ phát hiện lỗi ở môi trường tích hợp hoặc sau khi phát hành.

### Hỗ trợ cải thiện thiết kế

Một thành phần khó kiểm thử thường có dấu hiệu phụ thuộc quá nhiều, trách nhiệm chưa rõ hoặc cần khởi tạo môi trường phức tạp. Khi viết kiểm thử trước, lập trình viên có động lực tạo API nhỏ, tách quy tắc nghiệp vụ khỏi I/O và đưa phụ thuộc qua constructor hoặc tham số. Thiết kế dễ kiểm thử thường cũng dễ thay thế, đọc hiểu và bảo trì hơn.

### Tạo nền tảng cho refactor an toàn

Khi bộ kiểm thử mô tả được các hành vi quan trọng, nhóm có thể đổi cấu trúc bên trong mà vẫn kiểm tra được kết quả bên ngoài. Điều này hữu ích khi tách lớp, đổi thuật toán, loại bỏ mã trùng lặp hoặc nâng cấp thư viện. Kiểm thử không loại bỏ mọi rủi ro, nhưng cung cấp bằng chứng nhanh rằng các trường hợp đã mô tả vẫn hoạt động.

### Cải thiện trao đổi trong nhóm

Tên kiểm thử và dữ liệu ví dụ giúp người đọc hiểu quy tắc mà không cần suy luận toàn bộ từ mã nguồn. Product owner, lập trình viên và người kiểm thử có thể cùng xem xét các trường hợp bình thường, trường hợp biên và hành vi khi có lỗi trước khi thống nhất cách triển khai.

## Chi phí và giới hạn cần tính đến

TDD không làm cho việc phát triển tự động nhanh hơn trong mọi tình huống. Nhóm cần đầu tư thời gian để chọn ví dụ, viết assertion, chuẩn bị dữ liệu, duy trì test fixture và xử lý lỗi kiểm thử. Trong giai đoạn đầu, tốc độ hoàn thành một thay đổi có thể chậm hơn vì thành viên đang học cách chia nhỏ hành vi và thiết kế kiểm thử.

Các chi phí thường gặp gồm:

- **Chi phí tạo và bảo trì kiểm thử:** mỗi thay đổi yêu cầu có thể kéo theo việc cập nhật ví dụ và dữ liệu kiểm thử. Nếu kiểm thử mô tả chi tiết cấu trúc nội bộ, một refactor vô hại cũng có thể làm nhiều kiểm thử hỏng.
- **Chi phí chạy bộ kiểm thử:** unit test thường nhanh, nhưng bộ kiểm thử tích hợp hoặc end-to-end có thể cần cơ sở dữ liệu, dịch vụ và môi trường riêng. Nếu mọi vòng lặp đều phải chờ một bộ kiểm thử chậm, lợi ích phản hồi nhanh sẽ giảm.
- **Chi phí xử lý phụ thuộc:** mã kết nối mạng, thời gian, hệ thống tệp hoặc dịch vụ bên ngoài khó kiểm thử ổn định nếu gọi trực tiếp. Nhóm cần thiết kế ranh giới và có thể phải tạo fake, stub hoặc mock.
- **Rủi ro kiểm thử dễ vỡ:** mock quá nhiều lời gọi nội bộ hoặc kiểm tra thứ tự tương tác không phải hợp đồng có thể khiến kiểm thử gắn chặt với cách cài đặt.
- **Cảm giác an toàn giả:** kiểm thử chỉ xác nhận các trường hợp đã được viết. Một bộ kiểm thử xanh không chứng minh phần mềm không có lỗi, cũng không thay thế đánh giá bảo mật, hiệu năng, khả năng sử dụng hay kiểm thử chấp nhận.

Vì vậy, không nên đánh giá TDD chỉ bằng tỷ lệ bao phủ mã nguồn. Coverage cao vẫn có thể đi cùng assertion yếu hoặc thiếu trường hợp quan trọng. Hãy xem xét liệu kiểm thử có phát hiện được thay đổi sai, có chạy ổn định, có dễ hiểu và có phản hồi đủ nhanh hay không.

## Khi nào nên áp dụng?

TDD thường phù hợp với các phần có quy tắc rõ ràng và cần thay đổi lâu dài, chẳng hạn:

- Quy tắc nghiệp vụ như tính giá, chiết khấu, thuế, phân quyền hoặc chuyển trạng thái đơn hàng.
- Thuật toán và xử lý dữ liệu có nhiều nhánh, điều kiện hoặc trường hợp biên.
- API hoặc thành phần dùng chung có nhiều nơi gọi và cần giữ ổn định hợp đồng.
- Mã đang được mở rộng thường xuyên, có lịch sử hồi quy hoặc có tác động lớn nếu xử lý sai.
- Thành phần có thể chạy trong môi trường kiểm thử nhanh, với phụ thuộc bên ngoài được kiểm soát.

TDD có thể khó áp dụng trực tiếp khi yêu cầu còn đang khám phá, giao diện thay đổi liên tục, hành vi phụ thuộc vào hệ thống bên ngoài không ổn định hoặc cần đánh giá trực quan. Với bài toán mới chưa hiểu rõ, một bản thử nghiệm ngắn có thể giúp khám phá trước; sau khi quy tắc được xác định, hãy viết kiểm thử cho phần hành vi cần giữ lại. Với giao diện, có thể dùng TDD cho quy tắc trạng thái hoặc xử lý dữ liệu và kết hợp kiểm thử giao diện ở mức phù hợp.

Đối với mã cũ chưa có kiểm thử, đừng cố viết lại toàn bộ theo TDD cùng lúc. Bắt đầu bằng kiểm thử đặc tả (characterization test) ghi nhận hành vi hiện có quanh vùng sắp sửa đổi. Nếu cần, tạo seam — một điểm tách phụ thuộc có kiểm soát — để thay thế dịch vụ thật trong kiểm thử. Sau đó áp dụng Red–Green–Refactor cho thay đổi mới và từng bước mở rộng vùng được bảo vệ.

## Điều kiện để áp dụng hiệu quả

### Yêu cầu có thể diễn đạt thành ví dụ

Nhóm cần thống nhất đầu vào, kết quả mong đợi và cách xử lý dữ liệu không hợp lệ. Với quy tắc có nhiều điều kiện, hãy chia thành các nhóm tương đương và chọn giá trị đại diện. Luôn chú ý các điểm biên như giá trị nhỏ nhất, lớn nhất, bằng ngưỡng, ngay dưới hoặc ngay trên ngưỡng, danh sách rỗng và giá trị thiếu nếu miền dữ liệu cho phép.

### Bộ kiểm thử có phản hồi nhanh và đáng tin cậy

Unit test nên chạy độc lập, không phụ thuộc thứ tự, không cần mạng hoặc dịch vụ dùng chung. Kiểm soát thời gian, số ngẫu nhiên và dữ liệu ngoài bằng cách đưa chúng thành phụ thuộc có thể thay thế. Kiểm thử thất bại phải chỉ ra nguyên nhân rõ ràng; kiểm thử chập chờn (flaky test) cần được điều tra thay vì bỏ qua.

### Phụ thuộc có ranh giới rõ

Đưa các dịch vụ như repository, HTTP client, đồng hồ hệ thống hoặc bộ sinh mã định danh qua constructor hay tham số. Phần quy tắc nghiệp vụ có thể nhận các abstraction nhỏ để kiểm thử mà không khởi tạo hạ tầng thật. Không cần tạo interface cho mọi lớp; chỉ tạo ranh giới khi nó giúp tách chính sách nghiệp vụ khỏi chi tiết bên ngoài hoặc tạo điểm thay thế có ích.

### Chọn test double theo mục đích

Test double là đối tượng thay thế được dùng trong kiểm thử để cô lập thành phần đang xét. Một số dạng phổ biến:

| Dạng | Công dụng | Ví dụ |
| --- | --- | --- |
| Stub | Trả về dữ liệu đã định trước để kiểm tra nhánh xử lý | Repository stub trả về một đơn hàng cụ thể |
| Fake | Cung cấp cài đặt đơn giản nhưng có hoạt động thực | In-memory repository lưu dữ liệu trong bộ nhớ |
| Mock | Ghi nhận hoặc xác minh tương tác được mong đợi | Xác minh dịch vụ gửi thông báo được gọi khi đơn hoàn tất |
| Spy | Bao bọc đối tượng để quan sát một phần lời gọi thực | Ghi nhận số lần gọi một adapter thật trong kiểm thử có kiểm soát |

Ưu tiên đối tượng thật khi chúng nhẹ, xác định và dễ khởi tạo. Dùng fake hoặc stub để kiểm tra kết quả và nhánh xử lý. Dùng mock khi tương tác là một phần hợp đồng cần xác minh, chẳng hạn một lệnh thanh toán cần được gửi đúng một lần. Tránh mock mọi lớp hoặc xác minh các lời gọi nội bộ không có ý nghĩa với người sử dụng thành phần.

### Có thói quen làm việc và tích hợp phù hợp

Nhóm cần chạy được một kiểm thử riêng lẻ và toàn bộ unit test bằng lệnh hoặc IDE, đọc được báo cáo lỗi, và đưa bộ kiểm thử ổn định vào CI. Khi review, hãy xem cả chất lượng ví dụ kiểm thử: tên có nêu hành vi không, assertion có kiểm tra kết quả có ý nghĩa không, và dữ liệu có bao phủ trường hợp biên không.

## Lộ trình học và thực hành

Lộ trình nên đi từ vòng lặp nhỏ, dễ quan sát đến thành phần có phụ thuộc và cuối cùng là quy trình của nhóm. Chỉ chuyển sang mức tiếp theo khi người học giải thích được vì sao kiểm thử thất bại, vì sao mã mới làm nó thành công và vì sao refactor vẫn giữ nguyên hành vi.

| Giai đoạn | Nội dung cần học | Bài tập và dấu hiệu đạt |
| --- | --- | --- |
| 1. Nền tảng kiểm thử | Cấu trúc Arrange–Act–Assert, assertion, exception và cách chạy JUnit 5 | Viết kiểm thử cho hàm thuần; chạy riêng một test và đọc được lỗi assertion |
| 2. Red–Green–Refactor | Chọn hành vi nhỏ, quan sát Red, viết mã tối thiểu cho Green rồi refactor | Triển khai bộ chuyển đổi đơn vị hoặc tính phí; có thể mô tả từng vòng bằng một thay đổi nhỏ |
| 3. Phân tích trường hợp | Phân nhóm đầu vào, giá trị biên, dữ liệu rỗng, ngoại lệ và trạng thái | Kiểm thử các giá trị ngay trước, tại và sau ngưỡng; kiểm tra cả kết quả hợp lệ và không hợp lệ |
| 4. Cô lập phụ thuộc | Constructor injection, abstraction ở ranh giới, stub, fake, mock và spy | Kiểm thử dịch vụ đặt hàng với repository fake và mock cho một tương tác bên ngoài có ý nghĩa |
| 5. Kiểm thử nhiều mức | Phân biệt unit, integration và end-to-end; chọn mức kiểm thử theo rủi ro | Giữ unit test nhanh, thêm một integration test cho đường kết nối dữ liệu hoặc API quan trọng |
| 6. Áp dụng vào mã thực tế | Characterization test, refactor mã khó kiểm thử, CI và review kiểm thử | Bảo vệ một hành vi trong mã cũ trước khi sửa; chạy bộ kiểm thử tự động trong pipeline |

Một trình tự thực hành cụ thể có thể bắt đầu với hàm tính phí giao hàng, sau đó mở rộng thành dịch vụ tạo đơn có repository và cổng thanh toán. Ở bài đầu, tập trung vào quy tắc và giá trị biên. Ở bài sau, dùng repository fake để kiểm tra quyết định nghiệp vụ, rồi dùng mock để xác minh yêu cầu gửi thanh toán được chuyển tới cổng phù hợp. Cuối cùng, thêm integration test để kiểm tra cấu hình và kết nối thực giữa các thành phần.

Trong mỗi giai đoạn, người học nên luyện tập các thao tác sau:

1. Chọn một quy tắc nhỏ và viết một kiểm thử có tên mô tả hành vi.
2. Chạy kiểm thử trước khi triển khai, xác nhận nó thất bại vì đúng lý do.
3. Viết lượng mã nhỏ nhất để kiểm thử xanh, rồi chạy lại toàn bộ kiểm thử liên quan.
4. Refactor khi có bằng chứng kiểm thử bảo vệ hành vi; giữ mỗi lần thay đổi đủ nhỏ để dễ xác định nguyên nhân khi có lỗi.
5. Bổ sung trường hợp biên và trường hợp lỗi dựa trên rủi ro của quy tắc, không thêm kiểm thử chỉ để tăng số lượng.
6. Đánh giá xem test double có cô lập đúng phụ thuộc không và kiểm thử có đang kiểm tra hợp đồng hay chi tiết cài đặt.

## Cách bắt đầu trong một nhóm phát triển

Không nhất thiết chuyển toàn bộ dự án sang TDD trong một lần. Hãy chọn một tính năng mới hoặc một quy tắc nghiệp vụ có phạm vi nhỏ, có tiêu chí chấp nhận rõ và có thể kiểm thử nhanh. Cùng thống nhất quy ước đặt tên test, cấu trúc Arrange–Act–Assert, cách chạy JUnit và nơi lưu test fixture. Khi làm việc theo cặp, một người có thể tập trung vào ví dụ kiểm thử trong khi người kia cùng xem xét hành vi và thiết kế.

Đưa unit test vào vòng phản hồi thường xuyên và CI; giữ integration test ở mức đủ kiểm tra ranh giới quan trọng. Theo dõi thời gian chạy, tỷ lệ kiểm thử chập chờn, số lỗi hồi quy được phát hiện và công sức bảo trì kiểm thử. Dùng các dữ liệu này để điều chỉnh cách tổ chức test suite, thay vì đặt mục tiêu coverage đơn lẻ.

## Tự đánh giá mức độ sẵn sàng

Trước khi mở rộng TDD sang một phần hệ thống, hãy kiểm tra các câu hỏi sau:

- Nhóm có thể mô tả hành vi bằng đầu vào và kết quả mong đợi cụ thể không?
- Có thể chạy unit test nhanh và xác định rõ vì sao một test thất bại không?
- Các phụ thuộc bên ngoài có được đưa qua ranh giới có thể thay thế không?
- Kiểm thử có bao gồm giá trị biên và các trường hợp lỗi quan trọng không?
- Test double được dùng có chủ đích và không gắn kiểm thử quá chặt với chi tiết nội bộ không?
- Nhóm có chạy lại kiểm thử sau refactor và trong CI không?

Nếu nhiều câu trả lời là “chưa”, hãy cải thiện từng điều kiện trên một phạm vi nhỏ trước. TDD phát huy tác dụng khi kiểm thử cung cấp phản hồi nhanh, đáng tin cậy và mô tả đúng hành vi cần bảo vệ. Khi đạt được những điều kiện đó, Red–Green–Refactor trở thành nhịp làm việc giúp nhóm hiểu yêu cầu sớm, phát hiện hồi quy và thay đổi thiết kế với sự tự tin có căn cứ.
