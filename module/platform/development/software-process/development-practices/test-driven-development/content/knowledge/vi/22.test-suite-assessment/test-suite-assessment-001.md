# Đánh giá khả năng phát hiện sai lệch hành vi thay vì chỉ đếm số ca

Một bộ kiểm thử có nhiều ca hoặc đạt độ bao phủ dòng lệnh cao chưa chắc phát hiện được lỗi quan trọng. Kiểm thử chỉ có giá trị khi nó phân biệt được hành vi đúng với hành vi sai mà người dùng hoặc thành phần gọi có thể quan sát. Nếu mã bị thay đổi theo cách làm sai quy tắc nghiệp vụ nhưng toàn bộ kiểm thử vẫn xanh, bộ kiểm thử đang bỏ sót một sai lệch, dù số lượng ca và tỷ lệ coverage có thể rất ấn tượng.

Đánh giá bộ kiểm thử vì vậy cần đặt câu hỏi: **nếu hành vi của sản phẩm bị thay đổi theo một cách có ý nghĩa, bộ kiểm thử có thất bại đúng chỗ không?** Mutation testing (kiểm thử đột biến) giúp trả lời câu hỏi này bằng cách tạo các biến thể nhỏ của mã nguồn rồi chạy lại bộ kiểm thử. Một biến thể bị kiểm thử làm thất bại cho thấy bộ kiểm thử đã phát hiện thay đổi đó; biến thể vẫn xanh cho thấy cần xem xét liệu đang thiếu dữ liệu, assertion hoặc một kịch bản kiểm thử.

Trong mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, việc đánh giá bộ kiểm thử gắn trực tiếp với Red–Green–Refactor: ví dụ phải mô tả hành vi, assertion phải quan sát được kết quả có ý nghĩa và bộ kiểm thử cần bảo vệ các quy tắc khi mã được thay đổi. Mục tiêu là đánh giá năng lực phát hiện sai lệch theo rủi ro, không chạy đua theo số lượng ca hay một con số coverage duy nhất.

## Vì sao số lượng kiểm thử không nói lên hiệu quả?

Hãy so sánh hai bộ kiểm thử:

- Bộ A có 200 ca nhưng phần lớn chỉ gọi phương thức và xác nhận kết quả khác `null`.
- Bộ B có 35 ca, tập trung vào quy tắc nghiệp vụ, giá trị biên, lỗi đầu vào và các trạng thái quan trọng.

Nếu một điều kiện nghiệp vụ bị đảo từ `>=` thành `>`, bộ A có thể vẫn xanh nếu không có ca nào kiểm tra đúng tại ngưỡng. Bộ B có thể phát hiện ngay nhờ một ví dụ ở ranh giới. Số lượng ca không cho biết bộ nào nhạy với sai lệch đó.

Các chỉ số thường gặp có ích trong những vai trò khác nhau:

| Chỉ số | Cho biết điều gì | Không chứng minh được điều gì |
|---|---|---|
| Số lượng test | Quy mô bộ kiểm thử | Mỗi ca có assertion hữu ích hay không |
| Line coverage | Dòng mã nào đã được thực thi | Kết quả sai có bị phát hiện hay không |
| Branch coverage | Nhánh điều kiện nào đã được đi qua | Assertion có phân biệt kết quả đúng và sai hay không |
| Test pass rate | Tỷ lệ kiểm thử đang xanh trong lần chạy | Bộ kiểm thử có thể phát hiện các lỗi chưa xuất hiện hay không |
| Mutation score | Tỷ lệ biến thể có ý nghĩa bị kiểm thử làm thất bại theo quy ước đo | Chất lượng tổng thể của sản phẩm hoặc mức bao phủ mọi loại lỗi |
| Defect escape rate | Lỗi đã lọt tới môi trường sau kiểm thử | Mọi nguyên nhân của lỗi lọt đều do thiếu test |

Coverage vẫn hữu ích để tìm vùng mã chưa được thực thi. Nhưng một dòng có thể được chạy mà không có assertion nào kiểm tra kết quả. Một nhánh có thể được đi qua nhưng kiểm thử vẫn chấp nhận giá trị sai. Vì vậy, coverage là tín hiệu về phạm vi thực thi; đánh giá khả năng phát hiện lỗi cần xem xét cả oracle và phản ứng của bộ kiểm thử trước thay đổi hành vi.

## Xác định sai lệch hành vi cần phát hiện

Trước khi đánh giá, hãy mô tả hợp đồng của thành phần bằng các hành vi có thể quan sát. Một sai lệch hành vi (behavioral deviation) là khác biệt so với hợp đồng đã thống nhất, chẳng hạn:

- Kết quả trả về sai hoặc trạng thái sau hành động không đúng.
- Điều kiện biên bị xử lý nhầm, ví dụ giá trị đúng bằng ngưỡng bị xếp vào nhánh sai.
- Dữ liệu không hợp lệ được chấp nhận hoặc dữ liệu hợp lệ bị từ chối.
- Một tác dụng phụ bắt buộc không xảy ra hoặc xảy ra nhiều lần.
- Ngoại lệ sai loại được ném ra, hoặc lỗi bị nuốt mà không báo cho bên gọi.
- Thứ tự, tính duy nhất, quyền truy cập hoặc tính idempotent bị vi phạm.
- Retry không dừng ở giới hạn, thời gian hết hạn bị tính sai hoặc một chuyển trạng thái không hợp lệ vẫn được phép.

Không phải mọi thay đổi nội bộ đều là sai lệch hành vi. Đổi tên biến, tách phương thức hoặc thay cấu trúc dữ liệu mà không làm thay đổi hợp đồng không nên khiến kiểm thử thất bại. Một bộ kiểm thử tốt nhạy với hành vi cần bảo vệ nhưng ít phụ thuộc vào chi tiết triển khai không thuộc hợp đồng.

Hãy bắt đầu bằng một danh sách rủi ro hoặc quy tắc quan trọng. Với mỗi quy tắc, ghi rõ đầu vào, hành động, kết quả mong đợi và loại lỗi có thể xảy ra. Danh sách này sẽ định hướng việc chọn ví dụ, assertion và biến thể đột biến.

## Mutation testing hoạt động như thế nào?

Mutation testing tạo các biến thể nhỏ của mã nguồn, gọi là *mutants* (đột biến). Mỗi mutant thay đổi một biểu thức hoặc hành vi theo một cách có chủ đích, sau đó công cụ chạy bộ kiểm thử trên biến thể đó.

Ví dụ, mã gốc kiểm tra ngưỡng miễn phí vận chuyển:

```java
return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
```

Một mutant có thể thay `>=` bằng `>`:

```java
return eligibleSubtotalVnd > 500_000L ? 0L : 30_000L;
```

Hai phiên bản khác nhau ở đúng giá trị 500.000 đồng. Nếu bộ kiểm thử có ca tại ngưỡng và xác nhận phí bằng 0, mutant sẽ làm ca đó thất bại. Nếu không có ca tại ngưỡng, mutant có thể sống sót và cho thấy một khoảng trống trong bộ kiểm thử.

Quy trình tổng quát:

1. Công cụ tạo một hoặc nhiều biến thể nhỏ từ mã nguồn.
2. Bộ kiểm thử được chạy trên từng biến thể.
3. Nếu có kiểm thử thất bại vì biến thể làm đổi hành vi, mutant bị *killed*.
4. Nếu tất cả kiểm thử vẫn xanh, mutant *survived*.
5. Nhóm xem xét các mutant sống sót, không được thực thi, không biên dịch hoặc tương đương để quyết định có cần thêm kiểm thử hay không.

Mutation testing đánh giá chính bộ kiểm thử. Nó không tự động chứng minh mã sản phẩm đúng; nó cho biết bộ kiểm thử có phát hiện được những thay đổi cụ thể mà công cụ tạo ra hay không.

## Các trạng thái thường gặp của mutant

Tên trạng thái có thể khác nhau giữa công cụ, nhưng các khái niệm thường gặp gồm:

| Trạng thái | Ý nghĩa | Cách xem xét |
|---|---|---|
| Killed | Ít nhất một kiểm thử thất bại khi mutant được chạy | Xem kiểm thử nào phát hiện và có thất bại đúng hành vi không |
| Survived | Các kiểm thử chạy liên quan vẫn xanh | Kiểm tra thiếu dữ liệu, assertion hoặc kịch bản |
| No coverage | Không có kiểm thử nào thực thi vùng mã bị thay đổi | Xem xét bổ sung kiểm thử cho vùng mã có rủi ro |
| Timed out | Lần chạy mutant vượt thời hạn của công cụ | Phân biệt vòng lặp do mutant với kiểm thử vốn chậm hoặc môi trường quá tải |
| Non-viable | Biến thể không thể biên dịch hoặc không thể chạy | Thường không phải bằng chứng bộ kiểm thử phát hiện sai lệch hành vi |
| Equivalent | Biến thể không tạo khác biệt quan sát được trong miền đầu vào hợp lệ | Xác minh và loại khỏi mẫu số theo quy ước đo |

Một mutant không được thực thi không nên được xem như đã bị kiểm thử phát hiện. Mutant tương đương cũng không thể bị giết bằng một kiểm thử đúng vì nó không làm thay đổi hành vi có thể quan sát. Hãy phân biệt rõ các trạng thái khi báo cáo; không gộp mọi biến thể không sống sót thành “test tốt”.

## Ví dụ JUnit 5: bộ kiểm thử có phát hiện lỗi ngưỡng không?

Giả sử chính sách giảm giá quy định đơn hàng có tổng tiền đủ điều kiện từ 500.000 đồng trở lên được giảm 5%; dưới ngưỡng không được giảm. Đây là quy tắc minh họa; dự án thực tế cần dùng chính sách đã được xác nhận.

Mã sản phẩm:

```java
public final class DiscountPolicy {
    public int rateFor(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        return eligibleSubtotalVnd >= 500_000L ? 5 : 0;
    }
}
```

Bộ kiểm thử JUnit 5:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void returnsZeroBelowMinimumEligibleSubtotal() {
        assertEquals(0, policy.rateFor(499_999L));
    }

    @Test
    void appliesFivePercentAtMinimumEligibleSubtotal() {
        assertEquals(5, policy.rateFor(500_000L));
    }

    @Test
    void appliesFivePercentAboveMinimumEligibleSubtotal() {
        assertEquals(5, policy.rateFor(500_001L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.rateFor(-1L)
        );
    }
}
```

Xét các mutant sau:

| Mutant | Sai lệch được tạo | Ca có khả năng giết mutant |
|---|---|---|
| Đổi `>=` thành `>` | Giá trị đúng bằng ngưỡng bị xử lý như dưới ngưỡng | `appliesFivePercentAtMinimumEligibleSubtotal` |
| Trả về `5` cho mọi giá trị không âm | Đơn hàng dưới ngưỡng cũng được giảm | `returnsZeroBelowMinimumEligibleSubtotal` |
| Trả về `0` cho mọi giá trị | Đơn hàng đạt ngưỡng không được giảm | Ca tại hoặc trên ngưỡng |
| Bỏ kiểm tra số âm | Đầu vào âm được chấp nhận | `rejectsNegativeSubtotal` |

Ví dụ cho thấy ba ca ở dưới, đúng tại và trên ngưỡng cùng một ca đầu vào không hợp lệ có thể phát hiện các sai lệch khác nhau. Nếu bỏ ca đúng tại ngưỡng, mutant `>=` thành `>` có thể sống sót dù line coverage vẫn đạt 100%.

## Đọc mutation score đúng cách

Một cách tính phổ biến là:

\[
\text{Mutation Score} =
\frac{\text{Killed Mutants}}
{\text{Killed Mutants} + \text{Survived Mutants}}
\times 100\%
\]

Ví dụ, trong 80 mutant có thể đánh giá, 68 mutant bị killed và 12 mutant survived:

\[
\frac{68}{68 + 12} \times 100\% = 85\%
\]

Mẫu số trong công thức này không bao gồm mutant tương đương, không được thực thi hoặc không thể chạy. Một số công cụ hoặc báo cáo có quy ước khác với timeout và trạng thái lỗi; hãy công bố cách tính mà nhóm sử dụng, thay vì so sánh trực tiếp các điểm số không cùng định nghĩa.

Mutation score là chỉ số hỗ trợ phân tích, không phải chứng nhận chất lượng. Điểm số cao có thể đến từ các mutant dễ bị phát hiện nhưng bỏ sót lỗi kiến trúc hoặc lỗi tích hợp quan trọng. Điểm số thấp có thể bị ảnh hưởng bởi nhiều mutant tương đương hoặc các vùng mã ít rủi ro. Quan trọng hơn một ngưỡng tuyệt đối là hiểu mutant nào sống sót, chúng đại diện cho rủi ro gì và có cần bổ sung kiểm thử hay không.

Không nên đặt mục tiêu 100% bằng mọi giá. Việc loại bỏ mutant tương đương có thể tốn nhiều thời gian; một số biến thể không phản ánh lỗi có ý nghĩa; và kiểm thử quá chi tiết để giết mọi mutant có thể khóa thiết kế vào cách triển khai. Hãy ưu tiên sai lệch có thể gây hậu quả thực tế.

## Các kiểu đột biến thường giúp phát hiện khoảng trống

Mutation operator là quy tắc mà công cụ dùng để tạo biến thể. Những kiểu thường gặp gồm:

| Kiểu đột biến | Ví dụ thay đổi | Rủi ro cần kiểm tra |
|---|---|---|
| Đổi toán tử điều kiện | `>=` thành `>` hoặc `<=` thành `<` | Lỗi tại giá trị biên |
| Đổi toán tử logic | `&&` thành `||` | Điều kiện kết hợp bị nới lỏng hoặc siết sai |
| Đảo điều kiện | `if (valid)` thành `if (!valid)` | Nhánh đúng/sai bị đảo |
| Thay hằng số | `5` thành `0` hoặc thay giới hạn | Mức phí, tỷ lệ, giới hạn bị sai |
| Thay giá trị trả về | Trả về `null`, `0`, `true` hoặc một hằng số khác | Kết quả sai nhưng vẫn hợp lệ về kiểu |
| Xóa lời gọi | Bỏ cập nhật trạng thái hoặc phát sự kiện | Tác dụng phụ bắt buộc không xảy ra |
| Thay phép toán số học | `+` thành `-`, `*` thành `/` | Tổng tiền hoặc số lượng bị tính sai |
| Thay đổi xử lý ngoại lệ | Bỏ ném hoặc bắt rồi nuốt lỗi | Lỗi không được truyền đúng tới bên gọi |
| Thay đổi điều kiện vòng lặp | `i < size` thành `i <= size` | Bỏ sót hoặc xử lý thừa phần tử |

Không phải công cụ nào cũng tạo mọi kiểu đột biến trên. Bộ operator phụ thuộc ngôn ngữ, framework và cấu hình. Hãy chọn operator phù hợp với công nghệ và rủi ro của dự án; đừng mặc định mọi lỗi thực tế đều có thể được mô phỏng bằng một phép thay token nhỏ.

## Phân tích mutant sống sót

Khi mutant sống sót, đừng vội thêm assertion chỉ để làm điểm số tăng. Hãy điều tra theo trình tự:

1. **Xem mã thay đổi:** mutant đã thay biểu thức hoặc hành vi nào?
2. **Xác định đầu vào làm lộ khác biệt:** có giá trị biên, trạng thái hoặc dữ liệu nào khiến bản gốc và mutant cho kết quả khác nhau?
3. **Kiểm tra vùng mã có được chạy không:** nếu không, đây có thể là khoảng trống coverage; nếu có, vấn đề có thể nằm ở oracle hoặc assertion.
4. **Xem hợp đồng:** khác biệt đó có thực sự vi phạm yêu cầu không? Nếu không, mutant có thể tương đương trong miền hợp lệ.
5. **Thiết kế ví dụ tối thiểu:** chọn một đầu vào và kết quả quan sát rõ ràng để phân biệt hành vi đúng với mutant.
6. **Thêm kiểm thử ở đúng lớp:** unit test cho quy tắc thuần, contract test cho adapter, integration test cho tương tác hạ tầng.
7. **Chạy lại kiểm thử gốc và mutant:** test mới phải xanh trên mã đúng và làm mutant thất bại.

Một mutant sống sót không luôn có nghĩa phải thêm test. Có thể hành vi không thuộc hợp đồng, mutant tương đương, hoặc kiểm thử ở lớp khác phù hợp hơn. Ghi lại lý do khi loại mutant khỏi đánh giá để nhóm hiểu quyết định.

## Từ mutant sống sót đến một kiểm thử tốt

Giả sử mutant `>=` thành `>` sống sót. Phân tích cho thấy bộ test chỉ có dữ liệu 450.000 và 600.000 đồng. Cả hai giá trị đều cho cùng kết quả ở bản gốc và mutant. Thiếu ví dụ đúng tại ngưỡng.

Một kiểm thử mới nên thể hiện hành vi chứ không kiểm tra toán tử:

```java
@Test
void appliesDiscountWhenSubtotalEqualsMinimumThreshold() {
    assertEquals(5, policy.rateFor(500_000L));
}
```

Kiểm thử này không nói “phải dùng `>=`”; nó nói rằng đơn hàng có tổng đủ điều kiện đúng bằng ngưỡng được giảm. Nếu nhóm refactor biểu thức nhưng giữ hợp đồng, kiểm thử vẫn đúng. Đây là khác biệt giữa bảo vệ hành vi và khóa vào chi tiết triển khai.

Trong TDD, có thể thêm ví dụ này trước khi sửa mã. Chạy nó trên phiên bản đang có để quan sát Red, triển khai hoặc sửa điều kiện để đạt Green, rồi refactor và chạy lại cả bộ kiểm thử. Mutation testing sau đó kiểm tra xem ví dụ mới có thật sự phân biệt được sai lệch đã phát hiện hay không.

## Kết hợp mutation testing với coverage

Coverage và mutation testing trả lời hai câu hỏi bổ sung:

- Coverage: kiểm thử có đi qua dòng hoặc nhánh mã này không?
- Mutation: khi hành vi ở vùng mã đó bị thay đổi, kiểm thử có phát hiện không?

Một vùng có coverage thấp thường cần xem xét có thiếu tình huống hay không. Một vùng coverage cao nhưng mutant sống sót có thể đã được thực thi mà không có assertion đủ mạnh. Một mutant `No coverage` chỉ ra vùng mã chưa được bộ kiểm thử chạm tới; một mutant `Survived` chỉ ra bộ kiểm thử không phân biệt được hành vi gốc và biến thể trong lần chạy đó.

Hãy dùng hai chỉ số cùng với hiểu biết nghiệp vụ. Không cần cố làm mọi dòng đều có assertion riêng; có những dòng chỉ là chuyển tiếp hoặc mã sinh tự động. Ưu tiên đường đi có rủi ro, điều kiện quyết định, xử lý lỗi và tác dụng phụ.

## Các kỹ thuật bổ sung để đánh giá khả năng phát hiện

Mutation testing hữu ích nhưng không bao phủ mọi loại sai lệch. Có thể kết hợp với:

**Kiểm thử giá trị biên.** Chọn ngay dưới, đúng tại và ngay trên ngưỡng; kiểm tra giá trị rỗng, nhỏ nhất, lớn nhất và giới hạn số lần.

**Property-based testing.** Mô tả thuộc tính phải luôn đúng trên nhiều đầu vào được sinh tự động, ví dụ tổng tiền không âm hoặc phép cộng tiền có tính giao hoán trong miền hợp lệ. Khi tìm thấy lỗi, công cụ có thể thu nhỏ đầu vào để tạo ví dụ tái hiện.

**Metamorphic testing.** Khi khó biết kết quả chính xác cho mọi đầu vào, kiểm tra quan hệ giữa các lần chạy. Ví dụ, thêm một dòng hàng có giá trị dương không nên làm tổng tiền giảm.

**Contract testing.** Chạy cùng một bộ hợp đồng trên nhiều adapter hoặc xác minh tương tác giữa consumer và provider.

**Fault injection.** Chủ động tạo timeout, mất kết nối, lỗi lưu trữ hoặc phản hồi sai để xác minh hệ thống xử lý sự cố.

**Regression testing.** Khi lỗi thực tế được phát hiện, thêm một ca tái hiện trước khi sửa để bảo đảm lỗi không quay lại.

Các kỹ thuật này bổ sung cho nhau. Mutation testing tạo thay đổi ở mã để đánh giá test; fault injection tạo sự cố ở môi trường hoặc phụ thuộc; property-based testing khám phá nhiều đầu vào; regression test giữ lại bằng chứng từ lỗi đã từng xảy ra.

## Ưu tiên đánh giá theo rủi ro

Chạy mutation testing trên toàn bộ repository có thể tốn thời gian. Hãy bắt đầu từ phần quan trọng:

- Tính toán tiền, phí, thuế, chiết khấu và số dư.
- Xác thực quyền truy cập và điều kiện chuyển trạng thái.
- Xử lý thanh toán, đơn hàng và thao tác có tác dụng phụ.
- Retry, timeout, giới hạn số lần, idempotency và xử lý bất đồng bộ.
- Phân tích dữ liệu đầu vào, kiểm tra biên và xử lý lỗi.
- Adapter persistence, mapping và transaction.

Một cách ưu tiên đơn giản là đánh giá theo ba yếu tố: mức độ nghiêm trọng nếu sai, khả năng xảy ra và mức độ khó phát hiện sau khi triển khai. Những vùng có hậu quả lớn nên có ví dụ hành vi và assertion mạnh, kể cả khi mutation score trung bình của toàn dự án đã cao.

Không nên chỉ chọn vùng có nhiều mutant dễ giết. Hãy cân nhắc phần nào có thể gây mất tiền, lộ dữ liệu, xử lý trùng hoặc làm gián đoạn dịch vụ. Mutation testing có giá trị nhất khi phục vụ quyết định giảm rủi ro.

## Dùng công cụ mutation testing trong dự án Java

Với Java, PIT (Pitest) là một công cụ mutation testing phổ biến. Nó tích hợp với hệ thống build, tạo mutant theo các operator được hỗ trợ, chạy kiểm thử liên quan và sinh báo cáo để nhóm xem trạng thái từng mutant.

Khi đưa công cụ vào dự án:

1. Khóa phiên bản plugin và dependency theo quy ước quản lý phiên bản của repository.
2. Cấu hình phạm vi package hoặc lớp cần đánh giá.
3. Đảm bảo unit test có thể chạy độc lập và không phụ thuộc dữ liệu ngoài không ổn định.
4. Bắt đầu với một package có rủi ro cao để kiểm tra thời gian và chất lượng báo cáo.
5. Xem chi tiết mutant sống sót và liên kết tới kiểm thử liên quan.
6. Lưu báo cáo trong CI hoặc làm cơ sở so sánh giữa các thay đổi.

Lệnh chạy cụ thể phụ thuộc plugin Gradle/Maven và cấu hình dự án. Không nên sao chép một phiên bản plugin hoặc một ngưỡng mutation score cố định từ dự án khác mà không kiểm tra tính tương thích và operator đang bật.

Mutation testing có thể tốn kém vì phải chạy lại kiểm thử nhiều lần. Các công cụ thường tối ưu bằng cách chỉ chạy những test liên quan đến dòng bị đột biến, dừng sớm khi mutant bị killed hoặc chạy song song. Hãy theo dõi thời gian thực thi và giới hạn phạm vi để giữ phản hồi đủ nhanh.

## Đặt ngưỡng và theo dõi xu hướng

Một nhóm có thể đặt ngưỡng mutation score cho một package hoặc một nhóm mã quan trọng, nhưng ngưỡng cần được hiểu trong bối cảnh:

- Bộ operator nào đang được bật?
- Mutant tương đương được xử lý ra sao?
- No coverage và timeout có được báo riêng không?
- Phần mã nào nằm ngoài phạm vi mutation?
- Những vùng rủi ro cao có được đánh giá sâu hơn không?
- Thời gian chạy có phù hợp với pipeline không?

Theo dõi xu hướng qua các lần thay đổi thường hữu ích hơn chỉ nhìn một con số. Nếu điểm số giảm, hãy xác định package hoặc loại mutant nào làm giảm. Nếu điểm số tăng nhưng kiểm thử trở nên phụ thuộc chi tiết triển khai hoặc chậm hơn nhiều, cần cân nhắc lợi ích và chi phí.

Tránh biến mutation score thành mục tiêu cá nhân hoặc điều kiện thưởng phạt. Khi nhóm chỉ chạy theo điểm, có thể xuất hiện assertion dư thừa, kiểm tra chi tiết nội bộ hoặc loại mutant khó mà không xem xét rủi ro. Hãy dùng số liệu như tín hiệu để đặt câu hỏi và cải thiện thiết kế kiểm thử.

## Những dấu hiệu của một bộ kiểm thử có khả năng phát hiện tốt

- Các quy tắc nghiệp vụ quan trọng có ví dụ ở giá trị thông thường và ranh giới.
- Assertion kiểm tra kết quả, trạng thái hoặc tác dụng phụ thuộc hợp đồng.
- Kiểm thử thất bại khi tạo một sai lệch có ý nghĩa, không chỉ khi mã không biên dịch.
- Dữ liệu kiểm thử rõ ràng, có ý nghĩa và có thể tái lập.
- Kiểm thử độc lập, không phụ thuộc thứ tự chạy hoặc trạng thái bên ngoài không được kiểm soát.
- Mutant sống sót được xem xét và có lý do rõ ràng nếu không cần bổ sung test.
- Các lỗi thực tế đã lọt qua được chuyển thành kiểm thử hồi quy.
- Kiểm thử tập trung vào hành vi công khai, cho phép refactor nội bộ an toàn.
- Thời gian chạy phù hợp với nhịp phản hồi của nhóm.

Không có một chỉ số đơn lẻ nào thay thế được việc đọc kiểm thử và hiểu hợp đồng. Một bộ kiểm thử tốt vừa phát hiện được sai lệch quan trọng, vừa cho biết hành vi nào bị phá vỡ khi thất bại.

## Những lỗi thường gặp khi đánh giá bộ kiểm thử

- **Đồng nhất nhiều test với chất lượng cao:** số lượng lớn có thể lặp lại cùng một tình huống. Đánh giá theo các quy tắc và rủi ro được bảo vệ.
- **Xem coverage là bằng chứng phát hiện lỗi:** mã được thực thi nhưng assertion có thể yếu. Kết hợp coverage với mutation testing và rà soát assertion.
- **Chạy theo mutation score 100%:** có thể tạo kiểm thử mong manh hoặc tốn công xử lý mutant tương đương. Ưu tiên mutant đại diện cho sai lệch thực tế.
- **Thêm assertion mà không hiểu mutant:** assertion có thể chỉ kiểm tra chi tiết nội bộ. Xác định đầu vào và kết quả quan sát cần phân biệt.
- **Không phân biệt survived với no coverage:** một trường hợp thiếu assertion khác với vùng mã chưa được chạy. Điều tra theo trạng thái.
- **Coi mọi mutant timeout là killed:** timeout có thể do môi trường hoặc kiểm thử chậm. Kiểm tra nguyên nhân trước khi đưa vào mẫu số.
- **Bỏ qua mutant tương đương:** một biến thể không đổi hành vi có thể làm điểm số thấp giả tạo. Ghi nhận và loại theo quy ước minh bạch.
- **Để kiểm thử phụ thuộc implementation:** thay đổi cấu trúc làm test thất bại dù hành vi không đổi. Xác nhận qua hợp đồng công khai.
- **Không cập nhật test sau lỗi production:** cùng lỗi có thể tái xuất hiện. Thêm regression test thể hiện lỗi trước khi sửa.
- **Chỉ đánh giá unit test:** lỗi tích hợp, migration, cấu hình và giao tiếp không được phát hiện. Bổ sung contract và integration test phù hợp.

## Quy trình đánh giá bộ kiểm thử trong TDD

Có thể áp dụng trình tự sau trong một vòng cải thiện:

1. **Xác định hành vi và rủi ro:** ghi lại quy tắc, đầu vào, kết quả và hậu quả nếu sai.
2. **Rà soát bộ test hiện tại:** xem tên test, dữ liệu, assertion, tính độc lập và phạm vi thực thi.
3. **Chạy kiểm thử và coverage:** xác nhận bộ test ổn định, tìm vùng quan trọng chưa được thực thi.
4. **Chạy mutation testing:** tạo biến thể trong phạm vi đã chọn và phân loại kết quả.
5. **Phân tích mutant sống sót:** xác định khác biệt quan sát được và liệu nó vi phạm hợp đồng.
6. **Viết test mới theo hành vi:** chọn ví dụ nhỏ làm mutant thất bại nhưng mã đúng vẫn xanh.
7. **Chạy lại test gốc và mutant:** xác nhận kiểm thử mới thực sự phát hiện sai lệch.
8. **Refactor:** cải thiện fixture, tên, assertion hoặc thiết kế test mà vẫn bảo vệ hành vi.
9. **Ghi nhận kết quả:** lưu điểm số cùng quy ước, mutant tương đương, vùng được đánh giá và rủi ro còn lại.

Trong TDD, không cần chạy mutation testing sau từng dòng mã. Có thể dùng nó định kỳ, trước thay đổi quan trọng hoặc trên package có rủi ro cao. Khi phát hiện khoảng trống, hãy quay lại nhịp Red–Green–Refactor cho ví dụ cụ thể.

## Checklist rà soát

- [ ] Các hành vi quan trọng được mô tả bằng hợp đồng và ví dụ rõ ràng.
- [ ] Dữ liệu bao gồm các giá trị biên và nhánh có rủi ro.
- [ ] Assertion xác nhận kết quả quan sát được, không chỉ kiểm tra `not null` hoặc lời gọi nội bộ không cần thiết.
- [ ] Coverage được dùng để tìm vùng chưa chạy, không được coi là bằng chứng duy nhất về chất lượng.
- [ ] Mutation testing chạy trên phạm vi có ý nghĩa và dùng quy ước tính điểm rõ ràng.
- [ ] Mutant killed, survived, no coverage, timeout và equivalent được phân biệt.
- [ ] Mutant sống sót được phân tích theo hợp đồng và rủi ro trước khi thêm test.
- [ ] Test mới xanh trên mã đúng và làm mutant mục tiêu thất bại.
- [ ] Kiểm thử độc lập, ổn định và không phụ thuộc thời gian hoặc môi trường ngoài không kiểm soát.
- [ ] Lỗi thực tế đã lọt qua được chuyển thành regression test.
- [ ] Báo cáo mutation score đi kèm phạm vi, operator và các giới hạn của phép đo.
- [ ] Mục tiêu đánh giá tập trung vào phát hiện sai lệch có ý nghĩa, không chạy theo số lượng hoặc điểm số đơn lẻ.

## Kết luận

Đánh giá bộ kiểm thử cần tập trung vào khả năng phát hiện sai lệch hành vi. Số lượng test và coverage cho biết quy mô hoặc phạm vi thực thi, nhưng không chứng minh assertion có thể phân biệt hành vi đúng với sai. Mutation testing tạo các biến thể có chủ đích để kiểm tra phản ứng của bộ test; các mutant sống sót giúp tìm khoảng trống trong dữ liệu, oracle hoặc assertion. Kết hợp phân tích theo rủi ro, kiểm thử giá trị biên, property-based testing và regression test giúp nhóm cải thiện bộ kiểm thử có mục tiêu. Trong TDD, mỗi ví dụ nên bảo vệ một hành vi quan sát được, phát hiện được sai lệch quan trọng và vẫn cho phép refactor mà không khóa vào chi tiết triển khai.
