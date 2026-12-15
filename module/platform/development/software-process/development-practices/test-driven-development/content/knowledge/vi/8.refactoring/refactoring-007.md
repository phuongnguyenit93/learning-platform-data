# Giữ bộ kiểm thử chạy được sau từng bước thay đổi

Trong Test-Driven Development (TDD), refactor là bước cải thiện cấu trúc mã trong khi giữ nguyên hành vi có thể quan sát từ bên ngoài. Bộ kiểm thử tự động cung cấp tín hiệu để xác nhận điều đó. Vì vậy, trong suốt quá trình tái cấu trúc, nhóm cần giữ các kiểm thử liên quan chạy đạt sau từng thay đổi nhỏ.

Nếu thực hiện nhiều thay đổi cùng lúc rồi mới chạy test, khi có lỗi sẽ khó xác định thay đổi nào gây ra hồi quy. Nếu chạy test sau mỗi bước có phạm vi nhỏ, nguyên nhân thường dễ khoanh vùng và có thể sửa ngay khi bối cảnh còn rõ. Đây là cách đưa phản hồi nhanh của TDD vào công việc bảo trì và cải thiện thiết kế.

## 1. Vì sao cần giữ test xanh sau mỗi bước?

Một chương trình có thể cho kết quả đúng trong các trường hợp đã kiểm tra nhưng vẫn chứa cấu trúc khó hiểu, trùng lặp hoặc phụ thuộc không cần thiết. Refactor giúp cải thiện những vấn đề đó mà không chủ ý thay đổi kết quả của chương trình.

Ví dụ, một phương thức tính tổng đơn hàng có thể chứa phép nhân đơn giá với số lượng ngay trong vòng lặp. Khi phép tính này được lặp lại ở nhiều nơi, có thể trích xuất thành một phương thức riêng có tên thể hiện ý nghĩa nghiệp vụ. Kết quả tính toán vẫn phải giữ nguyên.

Giữ bộ kiểm thử chạy đạt sau từng bước giúp:

- **Phát hiện hồi quy sớm:** một thay đổi làm sai hành vi được phát hiện ngay sau khi thực hiện.
- **Khoanh vùng nguyên nhân:** nếu test vừa xanh trước thay đổi và đỏ ngay sau đó, phạm vi cần điều tra nhỏ hơn.
- **Tạo cơ sở cho thay đổi tiếp theo:** chỉ tiếp tục refactor khi trạng thái hiện tại đã được xác nhận.
- **Bảo vệ hành vi đã thống nhất:** các test mô tả hợp đồng giúp người sửa mã hiểu điều gì cần được giữ nguyên.
- **Giảm rủi ro khi cải thiện thiết kế:** nhóm có thể thực hiện nhiều thay đổi nhỏ thay vì một lần chỉnh sửa lớn khó kiểm soát.

Trong Red–Green–Refactor, trạng thái Green là bằng chứng rằng các hành vi được bộ test hiện tại bao phủ vẫn đáp ứng mong đợi. Refactor không được dùng làm lý do để nới lỏng assertion hoặc thay expected result cho phù hợp với kết quả mới.

## 2. Phân biệt refactor với thay đổi hành vi

Trước khi sửa mã, cần xác định thay đổi dự định có phải là refactor hay không.

| Loại thay đổi | Mục đích | Kỳ vọng với kiểm thử hành vi |
|---|---|---|
| Refactor | Cải thiện cấu trúc bên trong | Kết quả và hợp đồng quan sát được giữ nguyên |
| Thay đổi chức năng | Bổ sung hoặc thay đổi hành vi sản phẩm | Có thể cần test mới hoặc cập nhật expected theo yêu cầu đã thống nhất |
| Sửa lỗi | Thay đổi hành vi sai thành hành vi đúng | Test tái hiện lỗi thường cần thất bại trước khi sửa và thành công sau khi sửa |
| Thay đổi test | Cải thiện cách mô tả hoặc kiểm tra hành vi | Cần xác minh test mới vẫn kiểm tra cùng hợp đồng, trừ khi yêu cầu thay đổi |

Một số thao tác refactor thường gặp:

- Đổi tên biến, phương thức hoặc lớp để thể hiện đúng trách nhiệm.
- Trích xuất phương thức hoặc lớp khi một đoạn mã có ý nghĩa riêng.
- Gộp các đoạn mã trùng lặp.
- Di chuyển phương thức đến lớp phù hợp hơn.
- Đơn giản hóa điều kiện và luồng điều khiển.
- Giảm phụ thuộc giữa các thành phần.
- Thay đổi cấu trúc dữ liệu nội bộ nhưng giữ nguyên kết quả công khai.

Một phép thử hữu ích là hỏi: với cùng đầu vào và cùng trạng thái ban đầu, bên gọi có quan sát được kết quả khác trước không? Nếu có, thay đổi có thể đã tác động đến hành vi hoặc hợp đồng. Khi đó cần làm rõ mục tiêu trước khi tiếp tục.

Không phải mọi thay đổi tên đều vô hại. Đổi tên phương thức public hoặc thay đổi chữ ký có thể ảnh hưởng đến mã gọi bên ngoài. Nếu đó là API được công bố, việc thay đổi có thể là thay đổi hợp đồng chứ không chỉ là refactor nội bộ.

## 3. Bắt đầu từ một bộ test đáng tin cậy

Không nên refactor dựa trên một bộ test đang đỏ hoặc không rõ có chạy đầy đủ hay không. Trước khi bắt đầu, hãy xác nhận:

1. Dự án biên dịch thành công.
2. Các test liên quan chạy và đang ở trạng thái đạt.
3. Test runner đã phát hiện đúng lớp và phương thức cần chạy.
4. Không có test quan trọng bị bỏ qua ngoài chủ đích.
5. Các test có assertion kiểm tra kết quả hoặc trạng thái có ý nghĩa.
6. Các phụ thuộc bên ngoài được kiểm soát đủ để kết quả lặp lại ổn định.

Nếu một test đang thất bại từ trước, hãy xác định đó là lỗi đã biết, lỗi môi trường hay lỗi chức năng. Không nên bắt đầu refactor khi chưa hiểu trạng thái nền vì sẽ khó biết lỗi mới có liên quan đến thay đổi vừa làm hay không.

Với mã cũ chưa có đủ test, hãy bổ sung các kiểm thử đặc trưng cho hành vi đang tồn tại trước khi thực hiện refactor lớn. Những test này thường được gọi là characterization tests: chúng ghi lại kết quả thực tế mà hệ thống cần tiếp tục duy trì. Nếu hành vi hiện tại sai với yêu cầu, hãy xác định hành vi đúng và viết test tái hiện lỗi trước khi sửa.

## 4. Quy trình refactor từng bước

Một vòng làm việc an toàn có thể thực hiện như sau:

1. **Chọn một mục tiêu cấu trúc nhỏ.** Ví dụ: trích xuất phép tính dòng hàng thành phương thức riêng.
2. **Chạy test nền.** Xác nhận các test liên quan đang đạt trước khi thay đổi.
3. **Thực hiện đúng một phép biến đổi.** Giữ phạm vi thay đổi nhỏ và không thêm chức năng mới.
4. **Chạy test gần nhất.** Chạy lớp test liên quan để nhận phản hồi nhanh.
5. **Chạy bộ test rộng hơn.** Nếu bước thay đổi ảnh hưởng đến nhiều thành phần, chạy các test tích hợp hoặc toàn bộ suite phù hợp.
6. **Xem lại diff.** Kiểm tra thay đổi có đúng mục tiêu, có vô tình đổi điều kiện, giá trị hoặc hợp đồng hay không.
7. **Chỉ tiếp tục khi trạng thái đã xanh.** Nếu test đỏ, dừng chuỗi refactor và điều tra thay đổi gần nhất.

Có thể hình dung luồng kiểm tra như sau:

~~~mermaid
flowchart TD
    A["Test nền đang xanh"] --> B["Chọn một thay đổi cấu trúc nhỏ"]
    B --> C["Thực hiện refactor"]
    C --> D["Chạy test liên quan"]
    D --> E{"Test đạt?"}
    E -- "Có" --> F["Chạy suite rộng hơn khi phù hợp"]
    F --> G{"Suite đạt?"}
    G -- "Có" --> H["Xem diff và tiếp tục bước kế"]
    H --> B
    E -- "Không" --> I["Dừng và tìm nguyên nhân"]
    G -- "Không" --> I
    I --> J["Sửa hoặc hoàn tác thay đổi vừa thực hiện"]
    J --> D
~~~

Với một thay đổi nhỏ và biệt lập, test mục tiêu có thể đủ để xác nhận nhanh. Tuy nhiên, trước khi kết thúc một đợt refactor, cần chạy lại các test rộng hơn để phát hiện tác động đến những thành phần liên quan.

## 5. Ví dụ Java: trích xuất phép tính dòng hàng

Giả sử hệ thống có một lớp tính tổng tiền đơn hàng. Mỗi dòng hàng có đơn giá và số lượng. Mã ban đầu:

~~~java
package com.example;

import java.util.List;

public final class OrderTotalCalculator {

    public long calculate(List<OrderLine> lines) {
        long total = 0;

        for (OrderLine line : lines) {
            total += line.unitPrice() * line.quantity();
        }

        return total;
    }
}
~~~

Đối tượng dòng hàng:

~~~java
package com.example;

public record OrderLine(long unitPrice, int quantity) {
}
~~~

Các kiểm thử JUnit xác minh hợp đồng:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderTotalCalculatorTest {

    private final OrderTotalCalculator calculator =
        new OrderTotalCalculator();

    @Test
    void returnsZeroForEmptyOrder() {
        assertEquals(0, calculator.calculate(List.of()));
    }

    @Test
    void calculatesTotalForOneLine() {
        List<OrderLine> lines = List.of(
            new OrderLine(20_000, 3)
        );

        assertEquals(60_000, calculator.calculate(lines));
    }

    @Test
    void sumsSeveralOrderLines() {
        List<OrderLine> lines = List.of(
            new OrderLine(20_000, 3),
            new OrderLine(15_000, 2)
        );

        assertEquals(90_000, calculator.calculate(lines));
    }
}
~~~

Các test kiểm tra ba trường hợp: đơn hàng rỗng, một dòng hàng và nhiều dòng hàng. Trước khi refactor, chạy chúng và xác nhận tất cả đều đạt.

### Bước refactor thứ nhất: đặt tên rõ cho phép tính

Có thể trích xuất phép tính đơn giá nhân số lượng thành phương thức riêng:

~~~java
package com.example;

import java.util.List;

public final class OrderTotalCalculator {

    public long calculate(List<OrderLine> lines) {
        long total = 0;

        for (OrderLine line : lines) {
            total += lineTotal(line);
        }

        return total;
    }

    private long lineTotal(OrderLine line) {
        return line.unitPrice() * line.quantity();
    }
}
~~~

Phương thức lineTotal đặt tên cho một quy tắc nhỏ và làm vòng lặp dễ đọc hơn. Nó vẫn là private vì hiện tại chỉ lớp tính tổng cần sử dụng. Các test không cần thay đổi vì giao diện công khai và kết quả vẫn giữ nguyên.

Sau bước này, chạy lại OrderTotalCalculatorTest. Nếu một test thất bại, hãy kiểm tra phép tính vừa di chuyển, kiểu dữ liệu và giá trị trả về. Không chuyển sang bước refactor khác khi chưa hiểu lỗi.

### Bước refactor thứ hai: làm rõ trách nhiệm của vòng lặp

Nếu tên biến total chưa thể hiện rõ ý nghĩa, có thể đổi thành orderTotal:

~~~java
public long calculate(List<OrderLine> lines) {
    long orderTotal = 0;

    for (OrderLine line : lines) {
        orderTotal += lineTotal(line);
    }

    return orderTotal;
}
~~~

Đây là thay đổi tên cục bộ. Chạy lại test để xác nhận không có lỗi đánh máy hoặc tham chiếu sai. Dù thay đổi nhỏ, việc chạy test sau mỗi bước vẫn giúp giữ nhịp phản hồi nhất quán.

### Kết quả cần giữ

Các test ban đầu vẫn giữ nguyên:

- Đơn hàng rỗng trả về 0.
- Một dòng hàng có đơn giá 20.000 và số lượng 3 trả về 60.000.
- Hai dòng hàng có tổng lần lượt 60.000 và 30.000 trả về 90.000.

Không cần viết test riêng để gọi phương thức private lineTotal. Test nên kiểm tra hợp đồng công khai của OrderTotalCalculator. Nếu chỉ kiểm tra phương thức private, bộ test sẽ phụ thuộc vào cấu trúc nội bộ mà refactor đang cố cải thiện.

## 6. Chạy loại test nào sau mỗi bước?

Không phải thay đổi nào cũng cần chạy toàn bộ bộ test sau từng lần gõ phím. Hãy chọn phạm vi dựa trên ảnh hưởng của thay đổi, nhưng luôn có một lộ trình từ phản hồi nhanh đến xác nhận rộng.

| Loại kiểm thử | Khi nên chạy | Mục tiêu |
|---|---|---|
| Unit test mục tiêu | Sau thay đổi nhỏ trong một lớp hoặc một quy tắc | Phản hồi nhanh về hành vi trực tiếp |
| Unit test liên quan | Sau khi thay đổi phương thức được nhiều lớp sử dụng | Phát hiện hồi quy ở các bên gọi |
| Integration test | Sau thay đổi ranh giới repository, giao dịch hoặc adapter | Kiểm tra các thành phần phối hợp |
| Contract/API test | Khi thay đổi adapter hoặc giao tiếp giữa dịch vụ | Xác nhận hợp đồng giữa hai phía |
| Full test suite | Trước khi kết thúc đợt refactor hoặc tích hợp thay đổi | Kiểm tra hồi quy trên phạm vi rộng |
| CI pipeline | Trước khi hợp nhất hoặc phát hành theo quy trình nhóm | Xác nhận kết quả trên môi trường chuẩn |

Test mục tiêu giúp rút ngắn vòng phản hồi, nhưng không thay thế kiểm thử tích hợp khi thay đổi ảnh hưởng đến dữ liệu, giao dịch hoặc giao tiếp hệ thống. Hãy biết rõ giới hạn của từng tầng test.

## 7. Giữ kiểm thử ổn định khi mã có phụ thuộc

Một bộ test chỉ hữu ích cho refactor nếu có thể chạy lặp lại với kết quả nhất quán. Các phụ thuộc như cơ sở dữ liệu, đồng hồ hệ thống, mạng, hàng đợi và dịch vụ bên thứ ba có thể khiến test thất bại vì nguyên nhân ngoài thay đổi cấu trúc.

Có thể giảm vấn đề bằng cách:

- Dùng fake repository trong unit test để kiểm soát dữ liệu.
- Dùng stub để trả về phản hồi xác định từ dịch vụ bên ngoài.
- Dùng mock để xác minh tương tác quan trọng thuộc hợp đồng.
- Tiêm Clock hoặc nguồn thời gian để kiểm soát thời điểm trong test.
- Tạo dữ liệu riêng cho từng test và dọn dẹp trạng thái sau khi chạy.
- Tránh phụ thuộc vào thứ tự thực thi giữa các test.
- Chỉ dùng môi trường tích hợp thật ở những test cần xác minh chính tích hợp đó.

Không nên mock mọi đối tượng. Nếu mock cả các lớp nội bộ và xác minh thứ tự gọi phương thức private, test có thể trở nên dễ vỡ khi đổi cấu trúc. Hãy dùng test double tại ranh giới phụ thuộc và xác minh kết quả mà người gọi thực sự cần.

Với test không ổn định (flaky test), trước tiên cần tìm nguyên nhân như race condition, dữ liệu dùng chung, timeout quá ngắn hoặc phụ thuộc vào thứ tự. Chạy lại test nhiều lần có thể giúp nhận diện tính không ổn định, nhưng không phải cách sửa. Không nên bỏ qua test thất bại chỉ để giữ pipeline màu xanh.

## 8. Khi test đỏ sau một bước refactor

Nếu test vừa xanh trước thay đổi và đỏ ngay sau đó, hãy dừng các thay đổi tiếp theo. Chẩn đoán theo thứ tự:

1. Xác định test nào thất bại và assertion nào không còn đúng.
2. Đọc diff của thay đổi vừa thực hiện.
3. Kiểm tra xem đầu vào, kết quả, điều kiện biên hoặc trạng thái có bị thay đổi ngoài dự kiến không.
4. Nếu lỗi do refactor, sửa thay đổi nhỏ đó hoặc hoàn tác riêng bước vừa làm.
5. Chạy lại test mục tiêu.
6. Khi test mục tiêu đạt, chạy các test liên quan và tiếp tục.

Phân biệt lỗi do hành vi với lỗi môi trường. Ví dụ, dependency không tải được hoặc test runner không khởi động là lỗi build/môi trường; assertion nhận giá trị sai là dấu hiệu hồi quy hành vi. Cả hai đều cần được xử lý trước khi tiếp tục.

Không sửa expected value chỉ để làm test xanh trở lại. Expected chỉ nên thay đổi khi yêu cầu hoặc hợp đồng được thay đổi có chủ đích và đã được thống nhất. Trong một đợt refactor thuần túy, nếu expected thay đổi thì cần xem lại liệu hành vi có bị đổi ngoài ý muốn hay không.

## 9. Khi cần refactor chính bộ kiểm thử

Đôi khi bộ test cũng có mã trùng lặp, tên khó hiểu hoặc phần chuẩn bị dữ liệu quá dài. Có thể refactor test để dễ đọc hơn, nhưng cần bảo vệ ý nghĩa của assertion.

Ví dụ, nếu nhiều test tạo cùng một calculator, có thể dùng trường chung hoặc helper để giảm lặp. Tuy nhiên, helper không nên che khuất dữ liệu đầu vào và kết quả mong đợi. Người đọc cần nhìn thấy mỗi test đang kiểm tra trường hợp nào.

Khi sửa test:

- Chỉ thay đổi một cấu trúc test tại một thời điểm.
- Giữ nguyên dữ liệu và expected result nếu mục tiêu là refactor test.
- Chạy lại test sau khi trích xuất helper hoặc thay đổi setup.
- Xác nhận test vẫn được phát hiện và thực thi.
- Kiểm tra assertion không bị xóa, nới lỏng hoặc chuyển sang kiểm tra hời hợt.
- Tránh gom nhiều test có mục đích khác nhau vào một test lớn chỉ để giảm số dòng.

Có thể dùng phép thử mutation hoặc tạm thay expected bằng giá trị sai để xác nhận assertion vẫn có khả năng phát hiện sai lệch. Sau khi xác nhận, khôi phục mã kiểm thử về expected đúng.

## 10. Khi refactor ảnh hưởng đến cơ sở dữ liệu hoặc API

Một số thay đổi cấu trúc có thể tác động đến ranh giới mà test đơn vị không nhìn thấy đầy đủ.

Ví dụ, chuyển logic lưu dữ liệu từ một lớp sang repository khác có thể ảnh hưởng đến:

- Ranh giới giao dịch.
- Thứ tự ghi và đọc dữ liệu.
- Tính nguyên tử của nhiều thao tác.
- Ràng buộc khóa ngoại hoặc chỉ mục.
- Cách xử lý retry và lỗi kết nối.

Trong trường hợp này, unit test vẫn hữu ích để bảo vệ quy tắc nghiệp vụ, nhưng cần thêm integration test để xác minh hành vi của cơ sở dữ liệu hoặc adapter thật.

Nếu thay đổi cấu trúc bảng hoặc hợp đồng API, cần xem xét khả năng tương thích với dữ liệu và client hiện tại. Đây có thể không còn là refactor thuần túy nếu bên gọi quan sát được thay đổi. Hãy tách thay đổi hành vi hoặc migration thành công việc riêng có kiểm thử và kế hoạch tương thích rõ ràng.

## 11. Những sai lầm thường gặp

**Thực hiện nhiều thay đổi trước khi chạy test.** Khi suite đỏ, khó xác định bước nào gây ra lỗi. Hãy chia refactor thành các phép biến đổi nhỏ và kiểm tra sau mỗi bước.

**Chỉ chạy một test rồi kết luận toàn hệ thống an toàn.** Test mục tiêu chỉ xác nhận phạm vi nó bao phủ. Những thay đổi ảnh hưởng đến nhiều lớp cần thêm test liên quan hoặc integration test.

**Sửa expected để che lỗi.** Trong refactor, hành vi cần được giữ nguyên. Nếu expected thay đổi mà yêu cầu không đổi, hãy điều tra hồi quy.

**Kiểm thử chi tiết triển khai.** Test phụ thuộc vào tên phương thức private, thứ tự gọi nội bộ hoặc cấu trúc trường dữ liệu sẽ cản trở refactor. Hãy kiểm tra kết quả và hợp đồng công khai.

**Bỏ qua test flaky.** Một test không ổn định làm giảm độ tin cậy của tín hiệu Green. Hãy tìm và xử lý nguyên nhân thay vì chỉ chạy lại cho đến khi đạt.

**Refactor khi bộ test nền đang đỏ.** Không có điểm xuất phát đáng tin cậy thì khó xác định lỗi mới. Hãy hiểu và xử lý trạng thái nền trước.

**Coi test xanh là bằng chứng tuyệt đối không có lỗi.** Test chỉ xác nhận các hành vi đã được mô tả và thực thi. Vẫn cần xem xét phạm vi bao phủ, rủi ro và kiểm thử ở tầng phù hợp.

## 12. Checklist giữ test xanh sau từng bước refactor

Trước khi refactor:

- [ ] Mục tiêu cấu trúc đã được mô tả rõ.
- [ ] Test liên quan đang chạy đạt.
- [ ] Test được phát hiện đầy đủ, không bị bỏ qua ngoài chủ đích.
- [ ] Các hành vi quan trọng đã có assertion đủ mạnh.
- [ ] Phụ thuộc ngoài phạm vi đã được kiểm soát.

Sau mỗi thay đổi:

- [ ] Chỉ thực hiện một phép biến đổi nhỏ.
- [ ] Chạy test gần nhất và xác nhận kết quả.
- [ ] Nếu test đỏ, dừng và điều tra thay đổi vừa làm.
- [ ] Không thay expected để che hồi quy.
- [ ] Xem diff để phát hiện thay đổi hành vi ngoài ý muốn.

Trước khi kết thúc:

- [ ] Chạy các unit test và integration test liên quan.
- [ ] Chạy toàn bộ suite phù hợp với dự án.
- [ ] Xác nhận không có test bị bỏ qua ngoài dự kiến.
- [ ] Xem lại thay đổi mã và thay đổi test.
- [ ] Xác nhận hợp đồng công khai vẫn được giữ nguyên.

Giữ test xanh sau từng bước refactor là cách biến thay đổi cấu trúc thành một chuỗi quyết định nhỏ có thể kiểm chứng. Hãy bắt đầu từ bộ test đáng tin cậy, thay đổi một điều mỗi lần, nhận phản hồi ngay và chỉ tiếp tục khi hành vi vẫn được bảo vệ. Nhờ đó, mã có thể được làm rõ và đơn giản hơn qua nhiều vòng mà nhóm vẫn kiểm soát được rủi ro hồi quy.

