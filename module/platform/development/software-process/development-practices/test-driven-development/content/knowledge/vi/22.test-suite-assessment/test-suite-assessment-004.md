# Kiểm thử đột biến (mutation testing) và cách đọc biến thể còn sống

Một bộ test có thể chạy xanh và có độ bao phủ dòng lệnh cao nhưng vẫn bỏ sót lỗi quan trọng. Ví dụ, test có thể gọi một nhánh tính giảm giá nhưng chỉ kiểm tra kết quả không âm; nếu thuật toán trả về sai số tiền, test vẫn đạt. Để đánh giá test có thật sự phát hiện được những thay đổi sai trong mã hay không, ta có thể dùng **kiểm thử đột biến (mutation testing)**.

Mutation testing tạo các phiên bản thay đổi nhỏ của mã sản phẩm, gọi là **mutant** (biến thể đột biến), rồi chạy bộ test để xem test có phát hiện thay đổi đó không. Nếu test thất bại vì mutant làm sai hành vi, mutant bị **killed** (bị tiêu diệt). Nếu các test liên quan vẫn đạt, mutant **survived** (còn sống), báo hiệu cần xem xét độ mạnh của test hoặc tính tương đương của thay đổi.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, chương **Đánh giá bộ kiểm thử**. Mô-đun hướng dẫn thực hành Test-Driven Development theo chu trình Red–Green–Refactor, dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh, thay đổi mã an toàn. Mutation testing là một cách đánh giá chất lượng bộ test sau khi đã có các test mô tả hành vi.

## 1. Mutation testing hoạt động như thế nào?

Một công cụ mutation testing thường thực hiện các bước sau:

1. Chọn các lớp và test mục tiêu theo cấu hình.
2. Phân tích mã hoặc bytecode để tìm vị trí có thể áp dụng mutation operator.
3. Tạo một mutant bằng cách thay đổi một biểu thức, toán tử, điều kiện hoặc giá trị trả về.
4. Chạy các test có liên quan đến đoạn mã bị thay đổi.
5. Ghi nhận mutant bị killed, survived hoặc rơi vào trạng thái khác như không có test bao phủ hay timeout.
6. Tạo báo cáo để người phát triển xem vị trí thay đổi, test đã chạy và trạng thái của từng mutant.

Ví dụ, mã sản phẩm có điều kiện:

```java
if (subtotal < minimumSubtotal) {
    return 0;
}
```

Một mutation operator có thể đổi `<` thành `<=`:

```java
if (subtotal <= minimumSubtotal) {
    return 0;
}
```

Hai phiên bản chỉ khác nhau tại đúng ngưỡng `minimumSubtotal`. Nếu test có trường hợp tổng tiền bằng ngưỡng và xác nhận kết quả đúng, test sẽ thất bại khi chạy mutant. Nếu bộ test chỉ kiểm tra giá trị thấp hơn hoặc cao hơn ngưỡng, thay đổi này có thể không bị phát hiện.

Mutation testing vì thế đặt một câu hỏi thực tế: **Nếu mã bị thay đổi theo cách có khả năng tạo lỗi, bộ test hiện tại có nhận ra không?**

## 2. Mutation operator là gì?

Mutation operator là quy tắc tạo một thay đổi nhỏ có chủ đích trong mã. Mỗi lần áp dụng tại một vị trí tạo ra một mutant. Những thay đổi thường gặp gồm:

| Nhóm thay đổi | Ví dụ minh họa | Lỗi mà test nên phát hiện |
|---|---|---|
| Ranh giới điều kiện | `<` đổi thành `<=`, `>` đổi thành `>=` | Xử lý sai giá trị đúng tại ngưỡng |
| Điều kiện logic | `&&` đổi thành `||`, phủ định điều kiện | Chấp nhận hoặc từ chối sai một nhánh |
| Toán tử số học | `+` đổi thành `-`, `*` đổi thành `/` | Tính sai kết quả |
| Giá trị trả về | Trả `true` thay `false`, trả `0` thay kết quả tính | Kết quả không đúng hợp đồng |
| Hằng số | Thay đổi một hằng số hoặc giá trị biên | Dùng sai ngưỡng, thời hạn hoặc giới hạn |
| Lời gọi phương thức | Bỏ hoặc thay đổi một lời gọi có tác dụng phụ | Thiếu một hành động bắt buộc |
| Điều kiện vòng lặp | Thay đổi điều kiện tiếp tục hoặc dừng | Bỏ sót phần tử hoặc lặp sai số lần |

Không phải công cụ nào cũng hỗ trợ mọi loại mutation operator, và tên operator khác nhau giữa các công cụ. PIT (PITest) cho Java tạo mutant trên bytecode và cung cấp các nhóm mutator như thay đổi điều kiện, toán tử số học, giá trị trả về và lời gọi phương thức. Cấu hình mặc định của công cụ chọn một tập mutator phổ biến; có thể mở rộng hoặc thu hẹp tập này theo mục tiêu và chi phí chạy.

Mutant không phải lỗi được tìm thấy trong production. Nó là một thay đổi giả lập dùng để đánh giá liệu test có phân biệt được hành vi gốc với hành vi đã bị thay đổi hay không.

## 3. Killed, survived và các trạng thái cần phân biệt

Khi đọc báo cáo, đừng gom tất cả mutant không bị killed thành “survived”. Công cụ có thể ghi nhận nhiều trạng thái khác nhau:

| Trạng thái | Ý nghĩa | Cách diễn giải |
|---|---|---|
| KILLED | Một test thất bại hoặc phát hiện mutant | Có test phân biệt được thay đổi này với hành vi gốc |
| SURVIVED | Các test được chạy đều đạt dù mutant tồn tại | Cần xem test có assertion đủ mạnh hay mutant có tương đương không |
| NO_COVERAGE | Không có test được chọn bao phủ vị trí mutant | Có thể thiếu test cho nhánh hoặc cấu hình target chưa đúng |
| TIMED_OUT | Test chạy với mutant vượt quá giới hạn thời gian | Có thể là vòng lặp bất thường, test chậm hoặc timeout được cấu hình quá thấp |
| NON_VIABLE | Mutant không thể được tạo/chạy hợp lệ, ví dụ biến đổi làm bytecode không hợp lệ | Không xem là bằng chứng test đã phát hiện lỗi |
| MEMORY_ERROR hoặc lỗi chạy công cụ | Quá trình mutation gặp sự cố tài nguyên hoặc hạ tầng | Cần điều tra môi trường và chạy lại phù hợp |

Tên và cách phân loại trạng thái cụ thể phụ thuộc phiên bản công cụ. Hãy đọc phần chú giải của báo cáo thay vì suy diễn từ màu sắc hoặc biểu tượng. `NO_COVERAGE` khác `SURVIVED`: trường hợp đầu chưa có test chạy qua vị trí đó; trường hợp sau đã có test được chạy nhưng không phát hiện mutant.

Một mutant `SURVIVED` thường cần được xem xét kỹ hơn. Nó có thể cho thấy test thiếu trường hợp biên, assertion quá yếu, expected result sai hoặc hành vi thay đổi không ảnh hưởng kết quả quan sát được trong miền đầu vào hợp lệ. Không nên tự động thêm assertion chỉ để tăng điểm số.

## 4. Ví dụ: đánh giá test cho chính sách giảm giá

Giả sử quy tắc nghiệp vụ đã được xác nhận như sau:

- Tổng tiền hàng không được âm.
- Dưới 500.000 đồng thì không giảm giá.
- Từ 500.000 đồng trở lên thì giảm 10%.
- Mức giảm tối đa là 100.000 đồng.
- Kết quả được tính theo đồng nguyên; phần lẻ được làm tròn xuống.

Một implementation minh họa:

```java
public final class DiscountPolicy {
    private static final long MINIMUM_SUBTOTAL = 500_000;
    private static final long MAXIMUM_DISCOUNT = 100_000;

    public long discountFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
        if (subtotal < MINIMUM_SUBTOTAL) {
            return 0;
        }

        long percentageDiscount = subtotal / 10;
        return Math.min(percentageDiscount, MAXIMUM_DISCOUNT);
    }
}
```

Một bộ test có thể kiểm tra các giá trị dưới ngưỡng, tại ngưỡng, trên ngưỡng và tại mức trần:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest(name = "subtotal={0}, expected discount={1}")
    @CsvSource({
        "499999, 0",
        "500000, 50000",
        "500001, 50000",
        "1000000, 100000",
        "1500000, 100000"
    })
    void calculatesDiscountFromApprovedRules(long subtotal, long expectedDiscount) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
```

Các expected value trong test phải được suy ra độc lập từ quy tắc đã duyệt, không được lấy bằng cách gọi `policy.discountFor`. Test bổ sung cho dữ liệu âm:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountPolicyValidationTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.discountFor(-1));
    }
}
```

Giả sử công cụ tạo mutant đổi `< MINIMUM_SUBTOTAL` thành `<= MINIMUM_SUBTOTAL`. Với `subtotal = 500000`, implementation gốc trả 50.000 nhưng mutant trả 0. Test tại ngưỡng sẽ thất bại và mutant bị killed. Nếu không có trường hợp bằng ngưỡng, mutant có thể sống sót.

Một thay đổi khác có thể làm mất giới hạn giảm tối đa. Trường hợp `subtotal = 1500000` mong đợi 100.000 đồng; nếu mutant trả 150.000 đồng, assertion chính xác sẽ phát hiện. Nếu test chỉ kiểm tra `discount >= 0`, mutant có thể vẫn đạt dù số tiền sai rõ ràng.

## 5. Cấu hình PIT với JUnit 5 và Maven

PIT là một công cụ mutation testing phổ biến cho Java. Với Maven, thêm plugin vào `pom.xml`. Ví dụ dưới đây giới hạn phạm vi vào package chính sách giá và các test tương ứng:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.pitest</groupId>
      <artifactId>pitest-maven</artifactId>
      <version>1.17.4</version>
      <dependencies>
        <dependency>
          <groupId>org.pitest</groupId>
          <artifactId>pitest-junit5-plugin</artifactId>
          <version>1.2.2</version>
        </dependency>
      </dependencies>
      <configuration>
        <targetClasses>
          <param>com.example.pricing.*</param>
        </targetClasses>
        <targetTests>
          <param>com.example.pricing.*Test</param>
        </targetTests>
        <mutators>
          <mutator>DEFAULTS</mutator>
        </mutators>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Các phiên bản trong ví dụ là phiên bản được ghim để minh họa cấu hình; dự án cần chọn phiên bản PIT và plugin JUnit 5 tương thích với JDK, Maven và JUnit đang dùng. Thay `com.example.pricing` bằng package thực tế. Không đặt `targetClasses` quá rộng ở lần chạy đầu vì số mutant và thời gian chạy có thể tăng nhanh.

Chạy bộ test thông thường trước:

```bash
mvn test
```

Sau khi test xanh, chạy mutation coverage:

```bash
mvn org.pitest:pitest-maven:mutationCoverage
```

PIT thường tạo báo cáo HTML dưới `target/pit-reports/`. Mở `index.html` trong thư mục báo cáo tương ứng để xem tổng quan, lớp, dòng mã, mutant và trạng thái. Nếu dùng JUnit 5, cần bảo đảm plugin hỗ trợ JUnit Jupiter được nạp đúng; nếu PIT không khám phá test, kết quả mutation không có ý nghĩa.

## 6. Cách đọc báo cáo mutation

Hãy đọc báo cáo từ tổng quan đến từng mutant:

1. **Xem phạm vi:** xác nhận đúng package, lớp và test đã được chọn.
2. **Xem trạng thái tổng:** số mutant được tạo, killed, survived, không có coverage, timeout hoặc không khả thi.
3. **Mở lớp có survivor:** xác định dòng và biểu thức bị thay đổi.
4. **Đọc mutation:** xem chính xác toán tử hoặc giá trị nào đã bị đổi.
5. **Xem test được chọn:** kiểm tra test nào đã chạy với mutant và test có đi qua nhánh đó không.
6. **Đối chiếu assertion:** xác định kết quả mong đợi nào sẽ thay đổi nếu mutant là lỗi thật.
7. **Quyết định xử lý:** thêm test, làm assertion rõ hơn, sửa cấu hình, xác nhận mutant tương đương hoặc ghi nhận lý do loại trừ.

Ví dụ một dòng báo cáo có thể cho biết mutant đổi `<=` thành `<` tại điều kiện kiểm tra giới hạn, trạng thái `SURVIVED`. Điều đó chưa đủ để kết luận phải thêm test. Trước tiên hãy xác định miền đầu vào hợp lệ và quy tắc tại đúng ngưỡng. Nếu hai biểu thức cho kết quả khác nhau tại một đầu vào hợp lệ, bộ test nên có trường hợp đó và expected cụ thể.

Nếu báo cáo cho thấy `NO_COVERAGE`, hãy kiểm tra test có được chọn đúng không, lớp có nằm trong target không và nhánh đó có được thực thi trong bộ test hiện tại không. Đừng sửa assertion trước khi có test thực sự chạy qua đoạn mã.

## 7. Phân tích mutant còn sống theo nguyên nhân

Một mutant sống sót không có một cách xử lý duy nhất. Hãy phân loại nguyên nhân trước khi thay đổi test hoặc mã sản phẩm.

### Thiếu trường hợp đầu vào hoặc nhánh điều kiện

Mutant thay đổi kết quả tại một giá trị mà test chưa thử. Đây là dấu hiệu phổ biến ở ranh giới:

- Test có giá trị nhỏ hơn ngưỡng nhưng thiếu giá trị đúng tại ngưỡng.
- Test có danh sách nhiều phần tử nhưng thiếu danh sách rỗng hoặc chỉ có một phần tử.
- Test có thời hạn còn xa nhưng thiếu thời điểm đúng bằng hạn hoặc ngay sau hạn.
- Test có trạng thái thành công nhưng thiếu trạng thái từ chối hoặc trạng thái trung gian.

Cách xử lý là bổ sung trường hợp có ý nghĩa theo hợp đồng. Với ngưỡng `N`, thường xem xét `N - 1`, `N` và `N + 1` nếu miền dữ liệu cho phép và các giá trị đó phân biệt được quy tắc.

### Test chạy qua nhưng assertion quá yếu

Test có thể thực thi dòng mã nhưng chỉ kiểm tra một điều kiện tổng quát. Ví dụ:

```java
assertTrue(policy.discountFor(1_000_000) >= 0);
```

Assertion này không xác nhận số tiền giảm. Nếu mutant trả 0, 50.000 hoặc 1.000.000, test vẫn có thể đạt. Nếu yêu cầu quy định expected là 100.000, hãy kiểm tra chính xác:

```java
assertEquals(100_000, policy.discountFor(1_000_000));
```

Đừng thêm assertion chỉ để giết mutant nếu assertion đó không phản ánh hành vi cần bảo vệ. Hãy quay lại tiêu chí chấp nhận và xác định kết quả quan sát được.

### Expected result không độc lập hoặc sai

Nếu expected được tính bằng cùng thuật toán với actual, cả hai có thể mắc cùng một lỗi. Khi mutant sống sót, kiểm tra xem dữ liệu tham chiếu có được lấy từ quy tắc đã xác nhận, ví dụ được duyệt hoặc phép tính độc lập không. Sửa oracle sai quan trọng hơn việc tăng số assertion.

### Thiếu kiểm tra tác dụng phụ thuộc hợp đồng

Một mutant có thể bỏ lời gọi lưu dữ liệu, phát sự kiện hoặc gửi yêu cầu bên ngoài nhưng test chỉ kiểm tra giá trị trả về. Nếu tác dụng phụ đó là một phần của hợp đồng, hãy kiểm tra trạng thái đã lưu hoặc tương tác ở ranh giới bằng fake, spy hay mock phù hợp.

Ví dụ, nếu hợp đồng quy định khi đơn hợp lệ thì phải lưu đơn đúng một lần, test có thể kiểm tra repository fake có một đơn được lưu. Tránh xác minh các lời gọi nội bộ không thuộc hợp đồng chỉ để tăng mutation score.

### Test không chạy đúng phạm vi

Một survivor có thể xuất hiện vì cấu hình chọn sai test, test filter quá hẹp, test bị disable hoặc test không bao phủ đúng package. Hãy xác nhận báo cáo liệt kê test dự kiến và chạy một test liên quan độc lập trước khi kết luận về chất lượng assertion.

### Mutant tương đương (equivalent mutant)

Mutant tương đương là thay đổi mã nhưng không làm thay đổi hành vi quan sát được trong miền đầu vào và điều kiện được đặc tả. Ví dụ, một biểu thức được thay đổi nhưng nhánh đó không thể được thực thi với dữ liệu hợp lệ do một bất biến đã được bảo đảm ở ranh giới trước đó.

Không thể kết luận mutant tương đương chỉ vì khó viết test để giết nó. Cần chứng minh bằng hợp đồng, bất biến, miền đầu vào hoặc phân tích logic rằng thay đổi không tạo ra kết quả quan sát khác. Nếu mutant chỉ tương đương vì một điều kiện hiện tại của test fixture, nó vẫn có thể chỉ ra một lỗ hổng của bộ test.

Khi đã xác nhận tương đương:

- Ghi rõ lý do và bằng chứng.
- Nếu công cụ hỗ trợ, loại trừ đúng mutant hoặc vị trí đó với phạm vi hẹp.
- Tránh thêm điều kiện loại trừ rộng cho cả lớp hoặc package.
- Xem lại khi hợp đồng hoặc miền đầu vào thay đổi.

### Mutant timeout hoặc không khả thi

Mutant `TIMED_OUT` không đồng nghĩa test đã phát hiện lỗi. Có thể mutant tạo vòng lặp dài, test chậm hoặc giới hạn timeout không phù hợp. `NON_VIABLE` cũng không phải killed. Hãy xem stack trace, thời gian chạy, cấu hình timeout và khả năng tái tạo. Chỉ phân loại sau khi có bằng chứng.

## 8. Quy trình xử lý một survivor

Khi gặp một mutant còn sống, hãy xử lý theo trình tự:

1. **Mở mutant:** ghi lại lớp, phương thức, dòng và thay đổi cụ thể.
2. **Kiểm tra coverage:** xác định test có thực thi vị trí mutant không. Nếu không, đây là vấn đề phạm vi/coverage trước khi đánh giá assertion.
3. **Xác định đầu vào phân biệt:** tìm giá trị hợp lệ khiến mã gốc và mutant cho kết quả khác nhau.
4. **Đối chiếu yêu cầu:** xác nhận đầu vào và kết quả thuộc hợp đồng đã được duyệt.
5. **Kiểm tra expected:** tính expected độc lập và ghi rõ nguồn.
6. **Bổ sung hoặc cải thiện test:** tạo test tập trung hoặc assertion chính xác cho hành vi bị bỏ sót.
7. **Chạy lại test thường:** xác nhận test mới xanh với mã gốc và các test hồi quy vẫn đạt.
8. **Chạy lại mutation:** xác nhận mutant bị killed hoặc được phân loại tương đương với lý do cụ thể.
9. **Ghi nhận kết quả:** cập nhật issue hoặc ghi chú review để nhóm biết lỗ hổng test đã được xử lý thế nào.

Không sửa mã sản phẩm chỉ để làm mutant biến mất nếu thay đổi đó không thuộc yêu cầu. Mutation testing đánh giá khả năng phát hiện lỗi của test; nó không phải chỉ thị làm cho implementation giống một biến thể nào đó.

## 9. Mutation score và giới hạn của chỉ số

Mutation score tóm tắt tỷ lệ mutant bị test phát hiện. Để tự tính một tỷ lệ đơn giản trên các mutant hợp lệ đã được thực thi, có thể dùng:

\[
\text{Mutation score} = \frac{K}{K + S} \times 100\%
\]

Trong đó:

- `K` là số mutant bị killed.
- `S` là số mutant survived.

Các trạng thái như `NO_COVERAGE`, `TIMED_OUT` hoặc `NON_VIABLE` cần được báo cáo riêng và không nên âm thầm đưa vào hoặc bỏ khỏi mẫu số. Công cụ có thể định nghĩa mutation coverage, test strength hoặc mutation score theo quy ước riêng; khi so sánh số liệu, hãy dùng đúng định nghĩa của công cụ và cùng một phạm vi.

Ví dụ, trong 80 mutant đã được thực thi hợp lệ, có 68 mutant bị killed và 12 mutant survived:

\[
\frac{68}{68 + 12} \times 100\% = 85\%
\]

Con số 85% không có nghĩa bộ test bảo đảm 85% yêu cầu đúng. Nó chỉ phản ánh tỷ lệ các thay đổi giả lập trong tập mutant được xét mà test đã phát hiện. Kết quả phụ thuộc vào tập mutation operator, phạm vi lớp, dữ liệu test và khả năng của công cụ.

Mutation score cao vẫn có thể bỏ sót:

- Một yêu cầu chưa được chuyển thành test.
- Một lỗi tích hợp với dịch vụ thật mà mock không mô phỏng.
- Một lỗi bảo mật hoặc dữ liệu không nằm trong tập mutation operator.
- Một oracle sai nhưng nhất quán với implementation.
- Một lỗi concurrency hoặc timing không được tạo ra bởi các mutant hiện có.

Không nên đặt mục tiêu 100% bằng mọi giá. Mục tiêu là hiểu các mutant còn sống có ý nghĩa, cải thiện test cho rủi ro thực tế và ghi nhận các ngoại lệ có bằng chứng. Một điểm số cao nhờ loại trừ nhiều mutant hoặc giới hạn target quá hẹp không thể hiện chất lượng tốt hơn một bộ test có phạm vi phù hợp và survivor được phân tích minh bạch.

## 10. Tích hợp mutation testing vào quy trình TDD và CI

Mutation testing thường tốn thời gian hơn chạy unit test thông thường vì công cụ phải tạo nhiều mutant và thực thi test nhiều lần. Hãy chọn thời điểm và phạm vi phù hợp:

- Trong vòng phát triển hằng ngày, chạy unit test nhanh sau mỗi thay đổi.
- Khi hoàn thành một nhóm hành vi hoặc thay đổi logic quan trọng, chạy mutation testing trên package liên quan.
- Trong CI, có thể chạy mutation testing theo lịch, theo nhánh chính hoặc cho các module rủi ro cao thay vì chạy toàn bộ ở mọi commit.
- Khi có survivor mới ở logic quan trọng, tạo test phù hợp và lưu kết quả phân tích trong review.
- Theo dõi xu hướng theo thời gian trên cùng phạm vi và cấu hình để phát hiện chất lượng test suy giảm.

Một quy trình CI nên phân biệt rõ test suite thất bại với mutation run lỗi. Nếu unit test cơ bản chưa xanh, không nên tiếp tục diễn giải mutation score như kết quả đánh giá đáng tin cậy. Nếu mutation run bị timeout hoặc thiếu tài nguyên, báo trạng thái đó riêng thay vì xem là pass.

Để giảm thời gian chạy, có thể giới hạn `targetClasses`, chỉ chọn test liên quan, dùng lịch chạy phù hợp và tránh tạo mutant cho mã sinh tự động hoặc mã ngoài phạm vi. Mọi exclusion cần có lý do và phạm vi cụ thể để không che giấu lỗ hổng.

## 11. Những lỗi thường gặp khi đọc mutation report

| Cách hiểu hoặc xử lý sai | Vì sao không đúng | Cách làm tốt hơn |
|---|---|---|
| Coi mọi survivor là thiếu test | Có mutant tương đương hoặc trạng thái không thực thi | Phân loại coverage, trạng thái chạy và tính tương đương |
| Coi `NO_COVERAGE` là `SURVIVED` | Không có test chạy qua vị trí đó | Xem lại test selection và phạm vi target |
| Thêm assertion tùy tiện để giết mutant | Có thể kiểm tra chi tiết không thuộc hợp đồng | Đối chiếu yêu cầu và kết quả quan sát được |
| Chỉ nhìn mutation score tổng | Điểm số che khuất package hoặc mutant rủi ro cao | Mở survivor theo lớp và ưu tiên theo tác động |
| Loại trừ mutant khó hiểu | Có thể che giấu một lỗ hổng test thật | Chứng minh tương đương và loại trừ hẹp |
| Chạy mutation khi unit test đang đỏ | Kết quả khó phân biệt với lỗi nền | Đảm bảo baseline test xanh trước |
| Mở target quá rộng ngay từ đầu | Thời gian chạy lớn và báo cáo nhiều nhiễu | Bắt đầu từ package quan trọng, mở rộng dần |
| Coi mutation testing thay thế integration test | Không xác minh dịch vụ và hạ tầng thật | Kết hợp unit, contract và integration test |
| Chỉ chạy mutation một lần | Không thấy xu hướng khi mã thay đổi | Theo dõi định kỳ trên phạm vi nhất quán |

## 12. Checklist phân tích mutant còn sống

- [ ] Unit test thông thường đang xanh trước khi chạy mutation.
- [ ] Phạm vi lớp và test trong báo cáo đúng với mục tiêu đánh giá.
- [ ] Đã xác định mutant thay đổi biểu thức, điều kiện hoặc lời gọi nào.
- [ ] Đã phân biệt `SURVIVED` với `NO_COVERAGE`, `TIMED_OUT` và `NON_VIABLE`.
- [ ] Đã kiểm tra test có thực thi vị trí mutant không.
- [ ] Đã tìm đầu vào hợp lệ làm hành vi gốc và mutant khác nhau.
- [ ] Expected result được xác định độc lập từ yêu cầu hoặc nguồn đáng tin cậy.
- [ ] Assertion kiểm tra kết quả hoặc tương tác thuộc hợp đồng, đủ cụ thể để phát hiện sai lệch.
- [ ] Nếu mutant tương đương, có bằng chứng và lý do loại trừ hẹp.
- [ ] Đã chạy lại test thường và mutation sau khi cải thiện.
- [ ] Đã ghi nhận survivor quan trọng và quyết định xử lý để review có thể truy vết.

Mutation testing giúp đánh giá liệu bộ test có đủ nhạy để phát hiện những thay đổi sai có chủ đích. Khi đọc mutant còn sống, hãy xác định test có chạy qua vị trí đó hay không, tìm đầu vào phân biệt, kiểm tra expected độc lập và phân loại mutant tương đương bằng bằng chứng. Kết hợp JUnit, TDD và mutation testing giúp nhóm nhìn thấy khoảng trống trong test, ưu tiên cải thiện những hành vi rủi ro cao và duy trì một bộ kiểm thử đáng tin cậy hơn.
# Kiểm thử đột biến (mutation testing) và cách đọc biến thể còn sống

Mutation testing đánh giá bộ kiểm thử bằng cách tạo những thay đổi nhỏ, có chủ đích trong mã nguồn rồi chạy lại các kiểm thử liên quan. Mỗi thay đổi tạo ra một *mutant* (biến thể đột biến). Nếu một kiểm thử thất bại vì mutant làm sai hành vi, mutant bị *killed*. Nếu các kiểm thử vẫn xanh, mutant *survived* (còn sống). Một mutant còn sống là tín hiệu để điều tra: bộ kiểm thử có thể chưa thực thi nhánh đó, chưa có dữ liệu phân biệt hành vi đúng và sai, hoặc assertion chưa kiểm tra kết quả quan trọng.

Điều cần làm khi đọc báo cáo không phải là thêm assertion một cách máy móc để tăng điểm. Hãy xác định chính xác thay đổi mà mutant tạo ra, tìm đầu vào khiến mã gốc và mutant cho kết quả khác nhau, rồi đối chiếu khác biệt đó với hợp đồng nghiệp vụ. Nếu khác biệt là sai lệch có ý nghĩa, viết một kiểm thử thể hiện hành vi. Nếu mutant tương đương trong miền đầu vào hợp lệ hoặc thay đổi điều không thuộc hợp đồng, ghi nhận lý do thay vì tạo kiểm thử mong manh.

Trong mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, kỹ năng đọc mutant còn sống giúp đánh giá bộ kiểm thử theo khả năng phát hiện sai lệch hành vi. Nó nối trực tiếp với Red–Green–Refactor: một mutant có thể chỉ ra ví dụ còn thiếu; ví dụ mới cần đỏ trên biến thể sai, xanh trên mã đúng, rồi tiếp tục bảo vệ hành vi khi refactor.

## Mutant còn sống cho biết điều gì?

Giả sử mã áp dụng miễn phí vận chuyển khi tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên:

```java
public long shippingFee(long eligibleSubtotalVnd) {
    return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
}
```

Một mutant thay `>=` thành `>`:

```java
return eligibleSubtotalVnd > 500_000L ? 0L : 30_000L;
```

Hai phiên bản chỉ khác nhau tại đúng 500.000 đồng. Nếu bộ kiểm thử chỉ dùng 450.000 và 600.000 đồng, cả mã gốc lẫn mutant đều trả về cùng kết quả. Mutant còn sống không nhất thiết vì công cụ hỏng; bộ dữ liệu hiện tại đơn giản là chưa phân biệt được hai hành vi.

Mutant còn sống thường gợi ý một trong các tình huống:

- Không có kiểm thử nào đi tới đoạn mã bị thay đổi.
- Có kiểm thử đi qua đoạn mã nhưng không kiểm tra kết quả chịu ảnh hưởng.
- Dữ liệu kiểm thử không nằm ở vùng làm thay đổi kết quả giữa mã gốc và mutant.
- Assertion kiểm tra quá yếu, ví dụ chỉ xác nhận kết quả khác `null`.
- Kỳ vọng được tính bằng cùng logic đang kiểm thử nên cùng sai theo một cách.
- Hành vi bị thay đổi không thuộc hợp đồng hoặc mutant không tạo khác biệt quan sát được trong miền hợp lệ.
- Công cụ không chạy được kiểm thử liên quan như dự kiến, hoặc kết quả bị ảnh hưởng bởi test không ổn định.

Vì vậy, trạng thái `survived` là điểm bắt đầu của phân tích, không phải kết luận tự động rằng cần thêm một test.

## Đọc các trạng thái trong báo cáo

Tên trạng thái và cách hiển thị phụ thuộc công cụ. Các khái niệm dưới đây thường gặp trong báo cáo mutation testing:

| Trạng thái | Ý nghĩa thực tế | Hành động đầu tiên |
|---|---|---|
| Killed | Ít nhất một test thất bại khi mutant được chạy | Mở test thất bại và xác nhận nó phát hiện đúng sai lệch do mutant tạo ra |
| Survived | Các test liên quan vẫn xanh | Đọc thay đổi, tìm đầu vào phân biệt và kiểm tra assertion |
| No coverage | Không có test nào được ghi nhận là thực thi vị trí bị đột biến | Tìm hoặc bổ sung kịch bản đi qua vùng mã nếu vùng đó cần được bảo vệ |
| Timed out | Lần chạy mutant vượt thời hạn | Kiểm tra vòng lặp, độ phức tạp, test vốn chậm và tải môi trường |
| Non-viable / compile error | Mutant không tạo được chương trình có thể chạy | Không coi đây là bằng chứng test đã phát hiện sai lệch hành vi |
| Equivalent | Thay đổi không làm khác hành vi quan sát được trong miền đang xét | Xác minh bằng phân tích và ghi nhận lý do loại khỏi đánh giá |

Một số công cụ không tự nhận diện được mutant tương đương. Trạng thái này thường cần người phát triển xem xét. Cũng cần phân biệt `No coverage` với `Survived`: trường hợp đầu cho thấy thiếu đường chạy; trường hợp sau cho thấy có test được chọn chạy nhưng không làm mutant thất bại. Tùy công cụ, báo cáo có thể cung cấp thêm trạng thái hoặc chi tiết về test được chọn.

Không gộp timeout, lỗi biên dịch hoặc mutant tương đương vào số mutant bị killed chỉ để làm điểm số đẹp hơn. Hãy sử dụng đúng quy ước của công cụ và công bố rõ các trạng thái được tính trong báo cáo.

## Quy trình đọc một mutant còn sống

Khi mở một mutant `Survived`, hãy phân tích theo trình tự sau:

1. **Xác định vị trí:** ghi lại lớp, phương thức, dòng và biểu thức bị thay đổi.
2. **Đọc mô tả mutation:** xem toán tử, hằng số, giá trị trả về hoặc lời gọi nào đã bị thay.
3. **So sánh ngữ nghĩa:** viết rõ mã gốc làm gì và mutant làm gì, đặc biệt ở giá trị biên.
4. **Tìm đầu vào phân biệt:** chọn một đầu vào hợp lệ khiến kết quả của hai phiên bản khác nhau.
5. **Đối chiếu hợp đồng:** xác nhận kết quả nào được nghiệp vụ yêu cầu.
6. **Kiểm tra phạm vi test:** xem có test nào thực thi vị trí đó và assertion nào quan sát kết quả.
7. **Phân loại nguyên nhân:** thiếu đường chạy, thiếu dữ liệu, assertion yếu, oracle sai, mutant tương đương hoặc rủi ro không thuộc phạm vi.
8. **Quyết định:** thêm test, sửa test hiện có, sửa mã nếu phát hiện lỗi thật, hoặc ghi nhận lý do không cần test mới.
9. **Xác minh:** chạy test mới trên mã gốc và mutant; test phải xanh trên mã gốc và thất bại đúng nguyên nhân trên mutant.

Không bắt đầu bằng việc đọc toàn bộ báo cáo hoặc thêm nhiều ca ngẫu nhiên. Một mutant thường chỉ cần một ví dụ nhỏ để làm rõ khác biệt. Giữ phân tích gần với hợp đồng giúp kiểm thử mới dễ đọc và ít phụ thuộc chi tiết triển khai.

## Chẩn đoán: không có test nào bao phủ vị trí đột biến

Nếu báo cáo cho biết `No coverage`, trước hết xác minh vùng mã đó có thuộc hành vi cần bảo vệ không. Có thể đây là nhánh lỗi quan trọng chưa được kiểm thử; cũng có thể là mã không còn được sử dụng, mã sinh tự động hoặc nhánh không thể đạt tới trong miền đầu vào hợp lệ.

Ví dụ:

```java
public int discountRate(long subtotal) {
    if (subtotal < 0) {
        throw new IllegalArgumentException("subtotal must be non-negative");
    }
    return subtotal >= 500_000L ? 5 : 0;
}
```

Nếu không có test nào truyền tổng tiền âm, nhánh validation có thể không được bao phủ. Nếu hợp đồng yêu cầu từ chối số âm, cần thêm ví dụ:

```java
@Test
void rejectsNegativeSubtotal() {
    DiscountPolicy policy = new DiscountPolicy();

    assertThrows(
        IllegalArgumentException.class,
        () -> policy.discountRate(-1L)
    );
}
```

Nếu vị trí không được bao phủ là một nhánh không thể xảy ra theo kiểu dữ liệu hoặc invariant đã được bảo vệ ở ranh giới trước đó, hãy xác minh điều đó. Không tạo dữ liệu không hợp lệ bằng reflection hoặc phá invariant chỉ để làm công cụ báo coverage cao hơn, trừ khi mục tiêu riêng của test là kiểm tra khả năng phòng vệ trước trạng thái sai.

## Chẩn đoán: test đã chạy nhưng mutant vẫn sống

Đây là tình huống cần xem kỹ assertion và dữ liệu. Mã có thể đã được thực thi, nhưng test không quan sát được khác biệt.

Ví dụ, test chỉ kiểm tra kết quả không null:

```java
@Test
void calculatesDiscount() {
    DiscountPolicy policy = new DiscountPolicy();

    Integer rate = policy.discountRate(500_000L);

    assertNotNull(rate);
}
```

Nếu mutant trả về `0` thay vì `5`, test vẫn xanh. Assertion phù hợp hơn là xác nhận kết quả nghiệp vụ:

```java
@Test
void appliesFivePercentAtMinimumEligibleSubtotal() {
    DiscountPolicy policy = new DiscountPolicy();

    assertEquals(5, policy.discountRate(500_000L));
}
```

Đừng thay tất cả `assertNotNull` bằng một giá trị cố định một cách máy móc. Hãy xác định chính xác hợp đồng cần bảo vệ. Với một API trả về đối tượng tùy chọn, `assertNotNull` có thể là một phần kiểm tra, nhưng thường cần xác nhận thêm nội dung hoặc trạng thái có ý nghĩa.

## Đọc mutant thay đổi toán tử điều kiện

Mutant thay toán tử so sánh thường làm lộ thiếu sót ở giá trị biên. Hãy lập bảng giá trị mà mã gốc và mutant xử lý khác nhau trước khi viết test.

Ví dụ, quy tắc cho phép tối đa ba lần thử:

```java
boolean canRetry(int attempts, int maxAttempts) {
    return attempts < maxAttempts;
}
```

Mutant có thể đổi `<` thành `<=`. Khi `attempts` bằng `maxAttempts`, mã gốc trả về `false`, còn mutant trả về `true`.

| attempts | maxAttempts | Mã gốc `<` | Mutant `<=` |
|---:|---:|---|---|
| 1 | 3 | true | true |
| 2 | 3 | true | true |
| 3 | 3 | false | true |
| 4 | 3 | false | false |

Một test ở giá trị 1 hoặc 2 không phân biệt hai phiên bản. Test ở đúng giới hạn mới phát hiện sai lệch:

```java
@Test
void doesNotRetryWhenMaximumAttemptsHaveBeenReached() {
    assertFalse(policy.canRetry(3, 3));
}
```

Kỹ thuật tương tự áp dụng cho `>=`/`>`, `<=`/`<`, điều kiện `&&`/`||` và các nhánh kiểm tra rỗng. Hãy chọn dữ liệu dựa trên nơi hai biểu thức cho kết quả khác nhau, không chỉ tăng số ca quanh vùng mã.

## Đọc mutant thay đổi giá trị trả về

Một mutant có thể thay giá trị trả về bằng hằng số hoặc một giá trị mặc định. Hãy xem kết quả đó có thể bị phân biệt bởi assertion hiện tại không.

Ví dụ:

```java
public int retryLimitFor(Plan plan) {
    return plan == Plan.PREMIUM ? 5 : 2;
}
```

Nếu test chỉ kiểm tra gói Premium, mutant có thể thay kết quả nhánh Basic mà vẫn sống. Hãy kiểm tra cả các nhánh có ý nghĩa:

```java
@ParameterizedTest
@CsvSource({
    "PREMIUM, 5",
    "BASIC, 2"
})
void returnsRetryLimitForEachPlan(Plan plan, int expectedLimit) {
    assertEquals(expectedLimit, policy.retryLimitFor(plan));
}
```

Nếu một mutant thay `return 5` thành `return 4`, test cần so sánh với giá trị mong đợi được xác định độc lập. Tránh tính kỳ vọng bằng cách gọi lại cùng phương thức sản phẩm hoặc dùng cùng biểu thức logic; nếu hai phía cùng mắc một lỗi, test có thể không phát hiện.

## Đọc mutant xóa lời gọi hoặc tác dụng phụ

Một số mutation operator xóa lời gọi phương thức hoặc thay đổi hành vi có tác dụng phụ. Những mutant này có thể sống nếu test chỉ xác nhận kết quả trả về mà không kiểm tra tác dụng phụ thuộc hợp đồng.

Ví dụ, khi đơn hàng được xác nhận, hệ thống phải lưu trạng thái mới:

```java
public void confirm(Order order) {
    order.confirm();
    repository.save(order);
}
```

Nếu mutant xóa `repository.save(order)`, một test chỉ kiểm tra `order.status()` có thể vẫn xanh vì đối tượng trong bộ nhớ đã chuyển trạng thái. Nếu hợp đồng của service yêu cầu trạng thái được lưu bền vững, test cần quan sát qua ranh giới repository hoặc kiểm thử tích hợp:

```java
service.confirm(orderId);

Order saved = repository.findById(orderId).orElseThrow();
assertEquals(OrderStatus.CONFIRMED, saved.status());
```

Với unit test, repository có thể là fake lưu trong bộ nhớ. Với integration test, cần kiểm tra database thật nếu mục tiêu là xác minh SQL và transaction. Chọn lớp kiểm thử theo rủi ro; đừng mock mọi lời gọi nội bộ nếu kết quả trạng thái công khai đã đủ để bảo vệ hợp đồng.

## Phân biệt mutant sống sót với mutant tương đương

Mutant tương đương là biến thể không làm thay đổi hành vi có thể quan sát trong miền đầu vào hợp lệ đang xét. Ví dụ, thay một biểu thức bằng biểu thức khác có cùng kết quả cho mọi giá trị hợp lệ có thể tạo mutant tương đương. Không có kiểm thử đúng nào có thể làm nó thất bại nếu không thay đổi hợp đồng hoặc đưa đầu vào ngoài miền hợp lệ.

Để đánh giá một mutant có thể tương đương hay không:

- Xác định điều kiện đầu vào và invariant của miền.
- So sánh ngữ nghĩa hai phiên bản trên toàn bộ miền hợp lệ, không chỉ một vài ví dụ.
- Kiểm tra khác biệt có thể quan sát ở giá trị trả về, trạng thái, ngoại lệ hoặc tác dụng phụ.
- Xác định khác biệt có thuộc hợp đồng hay chỉ xuất hiện với đầu vào bị cấm.
- Ghi lại lý do cùng bằng chứng khi đánh dấu mutant là tương đương theo quy trình nhóm.

Không được gọi một mutant là tương đương chỉ vì khó viết test hoặc vì test hiện tại không giết được nó. Nếu tồn tại một đầu vào hợp lệ làm hai phiên bản khác nhau, mutant không tương đương; đó là cơ hội tìm một ví dụ có giá trị.

## Phân biệt mutant sống sót với lỗi trong bộ kiểm thử

Đôi khi mutant sống sót không phải do thiếu assertion mà vì test không được chạy hoặc không chạy đúng cách. Trước khi thay đổi test, xác minh:

- Test có được công cụ chọn chạy cho mutant đó không?
- Test có bị vô hiệu hóa, lọc bởi tag hoặc loại khỏi task mutation không?
- Test có phụ thuộc dữ liệu bên ngoài, thời gian, thứ tự chạy hoặc trạng thái dùng chung không?
- Test có bị bỏ qua do điều kiện môi trường không?
- Mã mutant có được biên dịch và nạp đúng không?
- Báo cáo có cũ so với source hiện tại không?

Nếu một test thất bại trên mã gốc, kết quả mutation không đáng tin cậy cho tới khi suite ổn định. Nếu test thất bại vì lỗi môi trường khi chạy mutant, đừng xem đó là mutant bị killed. Hãy phân biệt lỗi assertion do hành vi sai với lỗi khởi tạo database, timeout mạng hoặc cấu hình runtime.

## Đọc báo cáo theo thứ tự ưu tiên

Khi có nhiều mutant sống sót, hãy ưu tiên theo tác động thay vì xử lý theo thứ tự hiển thị. Một cách đọc thực tế:

1. Bắt đầu với các mutant trong logic nghiệp vụ quan trọng như tiền, quyền, trạng thái, giới hạn và dữ liệu.
2. Ưu tiên mutant làm thay đổi kết quả công khai hoặc bỏ một tác dụng phụ bắt buộc.
3. Xem mutant ở điều kiện biên trước các mutant thay đổi biểu thức ít ảnh hưởng.
4. Xem vùng không có coverage để xác định hành vi chưa có ví dụ.
5. Nhóm các mutant tương tự cùng một nguyên nhân, chẳng hạn nhiều điều kiện ngưỡng thiếu ca đúng tại biên.
6. Ghi nhận mutant tương đương, không khả thi hoặc ngoài phạm vi bằng lý do rõ ràng.

Một mutant ở code chuyển đổi dữ liệu quan trọng có thể đáng ưu tiên hơn nhiều mutant trong getter đơn giản. Đánh giá theo rủi ro giúp nhóm dùng thời gian phân tích đúng chỗ.

## Ví dụ đọc một báo cáo giả lập

Giả sử báo cáo cho một lớp `ShippingPolicy` có các kết quả sau:

| Vị trí | Mutation | Trạng thái | Nhận định ban đầu |
|---|---|---|---|
| Dòng 18 | `>=` thành `>` | Survived | Có thể thiếu test đúng tại ngưỡng |
| Dòng 24 | `return 30_000` thành `return 0` | Killed | Mở test thất bại để xác nhận test kiểm tra phí dưới ngưỡng |
| Dòng 31 | Xóa lời gọi `repository.save` | Survived | Có thể test chỉ kiểm tra đối tượng trong bộ nhớ |
| Dòng 42 | Thay đổi nhánh kiểm tra đầu vào âm | No coverage | Chưa có test thực thi nhánh hoặc test không được chọn |
| Dòng 50 | Thay một biểu thức trong nhánh không thể đạt theo invariant | Survived | Cần kiểm tra miền hợp lệ và khả năng tương đương |

Không nên đọc bảng như một danh sách công việc tự động. Với dòng 18, thêm ví dụ đúng ngưỡng nếu hợp đồng yêu cầu. Với dòng 31, xác định service cam kết lưu bền vững hay chỉ cập nhật đối tượng; chọn fake hoặc database integration test phù hợp. Với dòng 42, kiểm tra đầu vào âm có được phép tới lớp này không. Với dòng 50, chỉ loại mutant sau khi có phân tích ngữ nghĩa và xác nhận invariant.

Một ghi chú điều tra tốt có thể ghi: “Mutant đổi `>=` thành `>` còn sống vì test chỉ có 499.999 và 500.001. Quy tắc nghiệp vụ bao gồm giá trị đúng 500.000. Thêm test tại ngưỡng, xác nhận xanh trên mã gốc và killed trên mutant.” Ghi chú này giúp reviewer hiểu cả nguyên nhân lẫn quyết định.

## Dùng PIT để điều tra mutant trong Java

PIT (Pitest) là công cụ mutation testing phổ biến trong hệ sinh thái Java. Tùy cấu hình Gradle hoặc Maven và phiên bản plugin, báo cáo thường cho phép mở lớp, phương thức, dòng mã, mutation operator, trạng thái mutant và test liên quan.

Khi dùng PIT, có thể thực hiện các bước:

1. Chạy bộ kiểm thử thông thường trước và bảo đảm toàn bộ suite xanh.
2. Chạy task mutation cho package hoặc lớp đang đánh giá.
3. Mở báo cáo HTML hoặc đầu ra tương ứng của phiên bản plugin.
4. Lọc các mutant `SURVIVED` và `NO_COVERAGE`.
5. Mở vị trí source và đọc mô tả mutation.
6. Xem test nào được PIT chọn chạy hoặc báo cáo liên quan nếu có.
7. Chạy test mục tiêu riêng trên mã gốc để xác nhận test ổn định.
8. Tạo hoặc xác nhận test phân biệt hành vi rồi chạy mutation lại.

Tên task, đường dẫn báo cáo và chi tiết trạng thái phụ thuộc plugin và cấu hình dự án. Hãy dùng task đã khai báo trong build hiện tại và tài liệu của phiên bản PIT đang dùng; không giả định mọi dự án Gradle đều có cùng tên task.

PIT tối ưu bằng cách chọn các test có khả năng liên quan tới vùng bị đột biến. Vì vậy, nếu báo cáo nói mutant sống sót, hãy kiểm tra test được chọn và phạm vi mutation. Nếu test cần thiết bị loại bởi tag, package filter hoặc cấu hình, điều chỉnh phạm vi chạy trước khi kết luận bộ kiểm thử yếu.

## Mutation score không thay thế việc đọc mutant

Mutation score tóm tắt tỷ lệ mutant bị killed trong nhóm mutant được tính theo quy ước của công cụ. Điểm số không cho biết mutant nào còn sống, sai lệch có nghiêm trọng hay không, hoặc bộ test có đang khóa vào chi tiết triển khai.

Hai package có cùng score có thể có rủi ro rất khác nhau. Một package còn sống một mutant ở điều kiện thanh toán có thể đáng quan tâm hơn package còn sống nhiều mutant trong logic định dạng không quan trọng. Vì vậy:

- Đọc từng mutant sống sót trong vùng rủi ro cao.
- Không so sánh điểm số giữa các báo cáo có operator, phạm vi hoặc quy ước khác nhau.
- Theo dõi xu hướng và nguyên nhân thay đổi thay vì chỉ đặt một ngưỡng tuyệt đối.
- Ghi lại mutant tương đương và lý do loại trừ.
- Không thêm test chỉ để tăng điểm nếu khác biệt không thuộc hợp đồng.

Mutation score là chỉ báo để chọn nơi điều tra, không phải thước đo đầy đủ chất lượng sản phẩm.

## Từ mutant còn sống đến một vòng Red–Green–Refactor

Sau khi xác định mutant đại diện cho sai lệch có ý nghĩa, hãy đưa phát hiện trở lại quy trình TDD:

1. **Red:** viết một test mô tả hành vi cần bảo vệ. Chạy trên mã hiện tại để xác nhận test xanh; chạy trên mutant để xác nhận test thất bại đúng assertion.
2. **Green:** nếu mã sản phẩm hiện tại sai, sửa mã tối thiểu để test đạt. Nếu mã gốc đã đúng và chỉ test thiếu, giữ mã sản phẩm, thêm test và xác nhận suite xanh.
3. **Refactor:** cải thiện tên, fixture hoặc cấu trúc test mà không làm mất khả năng phát hiện mutant.
4. **Đánh giá lại:** chạy test mục tiêu, suite liên quan và mutation testing trong phạm vi phù hợp.

Không phải mutant nào cũng cần sửa mã. Nếu mã gốc đúng theo hợp đồng, phần cần cải thiện thường là dữ liệu hoặc assertion. Nếu mã gốc sai, mutant chỉ giúp nhận ra một dạng sai lệch; test mới cần mô tả yêu cầu trước khi triển khai sửa chữa.

## Những lỗi thường gặp khi đọc mutant sống sót

- **Thêm test mà chưa hiểu mutation:** test mới có thể không phân biệt mã gốc và mutant. Trước tiên hãy viết ra hai kết quả khác nhau.
- **Chỉ nhìn dòng mã:** một biểu thức có thể phụ thuộc invariant ở nơi khác. Đọc hợp đồng và luồng dữ liệu liên quan trong phạm vi mã đang đánh giá.
- **Nhầm `No coverage` với `Survived`:** một trường hợp chưa đi qua khác với trường hợp đã đi qua nhưng assertion không phát hiện.
- **Coi mọi mutant sống sót là lỗi:** một số biến thể tương đương hoặc nằm ngoài hợp đồng. Cần phân tích ngữ nghĩa.
- **Coi mọi mutant bị killed là thành công:** test có thể thất bại do lỗi môi trường hoặc lỗi không liên quan. Mở kết quả và xác minh nguyên nhân.
- **Dùng dữ liệu không hợp lệ ngoài miền:** test có thể giết mutant nhưng không bảo vệ hành vi được cam kết. Xác định miền đầu vào hợp lệ trước.
- **Kiểm tra chi tiết triển khai:** assertion vào thứ tự gọi nội bộ có thể làm test mong manh. Ưu tiên kết quả công khai, trừ khi tương tác là hợp đồng.
- **Bỏ qua tác dụng phụ:** test chỉ kiểm tra đối tượng trong bộ nhớ trong khi yêu cầu cần lưu bền vững hoặc phát sự kiện. Chọn đúng ranh giới quan sát.
- **Bỏ qua test không ổn định:** flaky test có thể làm kết quả mutation thay đổi giữa các lần chạy. Làm ổn định suite trước khi đánh giá.
- **Chạy mutation trên phạm vi quá rộng ngay từ đầu:** báo cáo lớn và tốn thời gian. Bắt đầu từ package hoặc hành vi rủi ro cao.
- **Theo đuổi score bằng mọi giá:** tạo test cho mutant tương đương hoặc thay đổi không thuộc hợp đồng. Ghi nhận giới hạn và ưu tiên rủi ro thực tế.

## Checklist điều tra mutant còn sống

- [ ] Đã xác định lớp, phương thức, dòng và mutation operator.
- [ ] Đã mô tả rõ hành vi của mã gốc và mutant.
- [ ] Đã tìm đầu vào hợp lệ làm hai phiên bản khác nhau.
- [ ] Đã xác nhận khác biệt có vi phạm hợp đồng nghiệp vụ hay không.
- [ ] Đã phân biệt `Survived`, `No coverage`, `Timed out`, `Non-viable` và `Equivalent`.
- [ ] Đã kiểm tra test liên quan có thực sự được chạy và ổn định.
- [ ] Đã xác định nguyên nhân là thiếu đường chạy, dữ liệu, assertion hay oracle.
- [ ] Nếu thêm test, assertion kiểm tra kết quả quan sát được và kỳ vọng độc lập.
- [ ] Test mới xanh trên mã gốc và làm mutant mục tiêu thất bại đúng nguyên nhân.
- [ ] Không thêm test cho khác biệt ngoài hợp đồng hoặc mutant tương đương khi chưa có lý do.
- [ ] Đã ghi nhận quyết định và rủi ro còn lại để reviewer hiểu.

## Kết luận

Mutant còn sống là lời mời điều tra cách bộ kiểm thử phân biệt hành vi đúng với sai. Hãy đọc vị trí và toán tử bị thay đổi, so sánh ngữ nghĩa, tìm đầu vào hợp lệ làm hai phiên bản khác nhau rồi đối chiếu với hợp đồng. Phân biệt mutant sống sót với vùng không có coverage, timeout, lỗi biên dịch và mutant tương đương; mỗi trạng thái cần cách xử lý riêng. Khi khác biệt là sai lệch có ý nghĩa, viết một test có dữ liệu rõ và assertion quan sát được, xác nhận test xanh trên mã gốc và killed trên mutant. Cách làm này biến mutation testing thành công cụ cải thiện ví dụ Red–Green–Refactor, thay vì chỉ là cuộc chạy đua theo mutation score.
