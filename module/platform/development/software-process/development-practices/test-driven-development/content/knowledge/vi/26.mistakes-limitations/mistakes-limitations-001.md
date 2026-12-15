# Viết sẵn toàn bộ kiểm thử hoặc toàn bộ triển khai rồi mới quay lại chu trình

Test-Driven Development (TDD) dựa trên một vòng phản hồi ngắn: viết một kiểm thử cho hành vi cần có, quan sát kiểm thử thất bại, triển khai vừa đủ để kiểm thử đạt rồi cải thiện cấu trúc. Một sai lầm phổ biến là giữ tên gọi “test-first” nhưng viết trước cả một bộ kiểm thử lớn rồi mới bắt đầu triển khai. Sai lầm đối lập là viết gần như toàn bộ chức năng trước, sau đó mới quay lại tạo kiểm thử. Cả hai cách đều trì hoãn phản hồi quan trọng mà TDD cần có.

Việc làm rõ yêu cầu và phác thảo các ví dụ trước khi lập trình vẫn cần thiết. Điều cần tránh là biến việc chuẩn bị thành một đợt viết toàn bộ test hoặc toàn bộ production code tách rời khỏi phản hồi chạy thực tế. Trong TDD, hãy phát triển theo lát cắt hành vi nhỏ, giữ cho mỗi bước có thể giải thích được và chạy kiểm thử thường xuyên.

## 1. TDD cần phản hồi liên tục

Chu trình Red–Green–Refactor có ba bước liên kết:

1. **Red:** Viết một kiểm thử thể hiện một hành vi cụ thể chưa được đáp ứng. Chạy nó và xác nhận thất bại vì đúng lý do dự kiến.
2. **Green:** Viết lượng mã sản phẩm nhỏ nhất để đáp ứng hành vi đó. Chạy lại kiểm thử và xác nhận nó đạt.
3. **Refactor:** Cải thiện tên gọi, cấu trúc và thiết kế trong khi kiểm thử vẫn bảo vệ hành vi.

Sau đó chọn ví dụ tiếp theo và lặp lại. Phản hồi xuất hiện ở từng bước giúp người phát triển biết liệu yêu cầu, cách hiểu, API và giải pháp hiện tại có phù hợp không.

TDD không yêu cầu chỉ viết một test method hoặc một assertion trong mỗi vòng. Một hành vi có thể cần nhiều assertion liên quan, hoặc một nhóm test tham số. Điều cốt lõi là phạm vi thay đổi đủ nhỏ để kết quả Red/Green có ý nghĩa và có thể xác định nguyên nhân khi thất bại.

## 2. Sai lầm thứ nhất: viết toàn bộ kiểm thử trước khi triển khai

Trong cách làm “big-bang test-first”, nhóm đọc yêu cầu, viết hàng chục hoặc hàng trăm test cho toàn bộ chức năng, rồi mới bắt đầu viết production code. Tất cả test ban đầu cùng đỏ, và người phát triển phải triển khai một khối lớn trước khi có bất kỳ phần nào chuyển xanh.

Cách làm này thường xuất phát từ mong muốn hoàn tất đặc tả trước, hoặc từ cách hiểu rằng test-first có nghĩa là phải hoàn thành mọi kiểm thử trước dòng mã sản phẩm đầu tiên. Nhưng TDD không phải một giai đoạn viết test độc lập nối tiếp một giai đoạn viết code độc lập.

### Vì sao cách làm này gây khó khăn?

- **Mất thông tin phản hồi theo từng hành vi:** Nhiều test đỏ cùng lúc không cho biết thay đổi nhỏ vừa thực hiện đã giải quyết đúng vấn đề nào.
- **Giả định chưa được kiểm chứng tích tụ:** Nhóm có thể viết test dựa trên cách hiểu API, dữ liệu hoặc quy tắc chưa phù hợp với cấu trúc thực tế.
- **Khó chọn thứ tự triển khai:** Một lượng lớn test đỏ khiến người phát triển phải đoán nên bắt đầu từ đâu và phụ thuộc nào cần xử lý trước.
- **Thiết kế bị khóa quá sớm:** Test có thể giả định một API hoặc cấu trúc lớp cụ thể trước khi có ví dụ thực tế cho thấy cấu trúc đó hợp lý.
- **Chi phí sửa đổi tăng:** Khi phát hiện một yêu cầu bị hiểu sai, nhiều test đã viết có thể phải sửa đồng loạt.
- **Red mất ý nghĩa:** Một test có thể đỏ vì lớp chưa tồn tại, test fixture chưa hoàn chỉnh hoặc nhiều hành vi chưa được triển khai; khó phân biệt lỗi mong đợi với lỗi thiết lập.

Việc viết trước tiêu chí chấp nhận, ví dụ nghiệp vụ hoặc danh sách tình huống ở mức khái quát vẫn có ích. Những tài liệu đó giúp xác định phạm vi và trường hợp biên. Nhưng hãy chuyển từng ví dụ thành kiểm thử thực thi ngay trước khi triển khai hành vi tương ứng, thay vì viết tất cả test rồi để chúng đỏ trong thời gian dài.

## 3. Sai lầm thứ hai: viết toàn bộ triển khai trước rồi mới thêm kiểm thử

Ở cách làm “big-bang test-last”, người phát triển triển khai toàn bộ chức năng dựa trên tài liệu hoặc suy đoán, sau đó mới viết test để kiểm tra mã đã có. Đây là cách phát triển thông thường có thể tạo ra một số kiểm thử hữu ích, nhưng không phải TDD.

### Vì sao cách làm này làm giảm chất lượng phản hồi?

- **Test dễ xác nhận cách code đang hoạt động:** Người viết đã quen với triển khai và có xu hướng viết expected dựa trên actual thay vì yêu cầu độc lập.
- **Lỗi thiết kế bị phát hiện muộn:** API khó sử dụng, phụ thuộc khó thay thế hoặc trách nhiệm bị trộn có thể đã lan rộng qua nhiều lớp.
- **Khó khoanh vùng nguyên nhân:** Khi một test thất bại, nhiều thay đổi đã được thực hiện kể từ lần kiểm tra cuối.
- **Trường hợp biên dễ bị bỏ qua:** Triển khai thường được xây quanh luồng thành công trước; test viết sau có thể chỉ bao phủ những ví dụ người phát triển đã nghĩ đến.
- **Refactor trở nên rủi ro:** Nếu chưa có kiểm thử đáng tin cậy, việc tách lớp hoặc thay cấu trúc có thể vô tình đổi hành vi.

Test-last không tự động có nghĩa là test kém. Một nhóm vẫn có thể viết characterization tests cho hệ thống cũ, kiểm thử hồi quy hoặc kiểm thử tích hợp sau khi triển khai. Điểm khác biệt là những kiểm thử đó không dẫn dắt từng bước phát triển ban đầu. Nếu mục tiêu là thực hành TDD, cần đưa kiểm thử vào trước từng hành vi mới và dùng kết quả chạy test để quyết định bước triển khai tiếp theo.

## 4. So sánh hai cách làm lệch khỏi chu trình

| Cách làm | Điều xảy ra | Hệ quả thường gặp | Cách điều chỉnh |
|---|---|---|---|
| Viết toàn bộ test trước | Một lượng lớn test đỏ trước khi có triển khai | Giả định tích tụ, khó khoanh vùng và phản hồi chậm | Chọn một hành vi nhỏ, viết test, chạy, triển khai, rồi tiếp tục. |
| Viết toàn bộ code trước | Chức năng được triển khai trước khi có test dẫn dắt | Test phản ánh triển khai, lỗi và thiết kế kém được phát hiện muộn | Viết test cho hành vi tiếp theo trước khi sửa production code. |
| Viết test và code cùng lúc nhưng không chạy | Không biết test có thực sự thất bại/đạt vì lý do dự kiến | Có thể tồn tại test sai, test không được phát hiện hoặc lỗi biên dịch | Chạy test ở từng mốc Red và Green. |
| Viết một test rất lớn cho nhiều quy tắc | Một lần chạy kiểm tra nhiều hành vi cùng lúc | Thông báo lỗi khó định vị, triển khai phải xử lý nhiều việc | Chia theo hành vi có ý nghĩa và phụ thuộc nhỏ. |

## 5. Ví dụ: phát triển chính sách giảm giá theo từng vòng

Giả sử yêu cầu đã xác nhận:

- Đơn hàng từ 1.000.000 đồng được giảm 10% trên toàn bộ tổng tiền.
- Đơn hàng dưới ngưỡng không được giảm.
- Tổng tiền âm không hợp lệ.
- Ví dụ dùng đơn vị tiền nguyên nhỏ nhất và các giá trị chia hết cho 10 để không cần xử lý làm tròn.

Ta không cần viết toàn bộ test cho mọi trường hợp rồi mới triển khai. Hãy bắt đầu bằng một ví dụ quan trọng nhất.

### Vòng 1 — Red: một ví dụ đủ điều kiện

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    @Test
    void appliesTenPercentAtTheMinimumThreshold() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(100_000L, policy.discountFor(1_000_000L));
    }
}
```

Expected `100_000` được tính từ yêu cầu đã xác nhận, không lấy từ kết quả chương trình. Chạy test trước khi triển khai và xác nhận nó thất bại vì hành vi giảm giá chưa được đáp ứng. Nếu test không biên dịch vì lớp hoặc phương thức chưa tồn tại, đó là bước thiết lập ban đầu; hãy tạo cấu trúc tối thiểu để test có thể chạy và thất bại tại assertion.

Ví dụ, có thể tạo một skeleton tạm trả về 0 để test biên dịch và thất bại tại `assertEquals`:

```java
public final class DiscountPolicy {
    public long discountFor(long orderTotal) {
        return 0L;
    }
}
```

### Vòng 1 — Green: triển khai vừa đủ

```java
public final class DiscountPolicy {
    public long discountFor(long orderTotal) {
        return orderTotal / 10;
    }
}
```

Chạy lại test. Nó đạt cho ví dụ tại ngưỡng. Triển khai này chưa xử lý trường hợp dưới ngưỡng hoặc dữ liệu âm, nhưng chưa cần thêm những giả định chưa được kiểm tra trong vòng đầu tiên. Mục tiêu Green là đáp ứng ví dụ hiện tại bằng giải pháp đơn giản nhất có thể.

### Vòng 1 — Refactor: chỉ cải thiện khi có lý do

Ở thời điểm này, có thể đặt tên hằng số nếu điều đó làm quy tắc rõ hơn. Không cần thêm interface, factory hoặc cấu hình tổng quát khi chỉ có một quy tắc và chưa có nhu cầu thực tế.

### Vòng 2 — Thêm ví dụ dưới ngưỡng

```java
@Test
void givesNoDiscountBelowTheThreshold() {
    DiscountPolicy policy = new DiscountPolicy();

    assertEquals(0L, policy.discountFor(999_999L));
}
```

Chạy test mới. Nó thất bại vì triển khai hiện tại luôn lấy 10% tổng tiền. Đây là Red có ý nghĩa: test mới làm lộ hành vi còn thiếu, còn test trước tiếp tục bảo vệ trường hợp tại ngưỡng.

### Vòng 2 — Green: sửa mã tối thiểu

```java
public final class DiscountPolicy {
    private static final long MINIMUM_ORDER_TOTAL = 1_000_000L;

    public long discountFor(long orderTotal) {
        if (orderTotal < MINIMUM_ORDER_TOTAL) {
            return 0L;
        }
        return orderTotal / 10;
    }
}
```

Chạy cả hai test. Cả hai phải đạt. Nếu test cũ chuyển đỏ, thay đổi mới đã phá hành vi trước đó và cần được điều tra trước khi tiếp tục.

### Vòng 3 — Thêm trường hợp dữ liệu không hợp lệ

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeOrderTotal() {
    DiscountPolicy policy = new DiscountPolicy();

    assertThrows(
        IllegalArgumentException.class,
        () -> policy.discountFor(-1L)
    );
}
```

Test mới đỏ vì mã hiện tại trả về `0` cho số âm thay vì ném `IllegalArgumentException`. Triển khai tối thiểu để đạt:

```java
public final class DiscountPolicy {
    private static final long MINIMUM_ORDER_TOTAL = 1_000_000L;

    public long discountFor(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        if (orderTotal < MINIMUM_ORDER_TOTAL) {
            return 0L;
        }
        return orderTotal / 10;
    }
}
```

Chạy toàn bộ test liên quan. Mỗi vòng đã bổ sung một hành vi và kiểm tra ngay tác động của thay đổi. Nhóm có thể tiếp tục với giá trị đúng ngưỡng, ngay trên ngưỡng, trường hợp tràn số hoặc quy tắc làm tròn nếu chúng thuộc yêu cầu.

## 6. Vì sao không nên triển khai quá nhiều trước khi chạy test?

Ngay cả khi đã có một test đỏ, người mới thực hành đôi khi tiếp tục viết cả lớp hoặc nhiều lớp trước khi chạy lại. Điều này làm mất lợi ích của Green nhỏ.

Ví dụ, sau khi viết test cho giảm giá, người phát triển đồng thời thêm cấu hình khách hàng, database, cache, REST controller và hệ thống coupon rồi mới chạy test. Nếu test thất bại, có nhiều thay đổi có thể gây lỗi. Nếu test đạt, cũng khó biết phần nào thực sự cần thiết.

Giữ thay đổi nhỏ giúp:

- Biết chính xác test nào vừa được làm xanh.
- Phát hiện lỗi biên dịch hoặc API sớm.
- Tránh thêm abstraction chưa có ví dụ hỗ trợ.
- Giảm lượng mã phải xem xét khi test thất bại.
- Giữ các bước refactor trong phạm vi có thể kiểm soát.

Điều này không có nghĩa production code phải luôn là một dòng. Một hành vi phức tạp có thể cần nhiều lớp hoặc một thay đổi có phạm vi tương đối lớn. Nhưng nên chia quá trình thành những mốc kiểm thử có ý nghĩa và chạy test sau mỗi mốc, thay vì gom tất cả vào một đợt dài.

## 7. Chuẩn bị yêu cầu trước không phải là viết toàn bộ test trước

TDD không cấm phân tích hoặc lập kế hoạch. Trước khi bắt đầu, nhóm có thể:

- Đọc tiêu chí chấp nhận và làm rõ thuật ngữ nghiệp vụ.
- Liệt kê các ví dụ thành công, thất bại và giá trị biên.
- Xác định các ràng buộc phi chức năng và rủi ro tích hợp.
- Phác thảo một danh sách test ở mức tên hoặc tình huống.
- Chọn lát cắt đầu tiên có giá trị và ít phụ thuộc.

Những hoạt động này tạo định hướng. Khi bắt đầu triển khai, hãy chuyển một tình huống thành test thực thi, chạy nó, rồi phát triển hành vi đó. Danh sách test có thể thay đổi khi các ví dụ mới làm rõ yêu cầu hoặc phát hiện giả định chưa đúng.

Một cách thực hành hữu ích là giữ danh sách ví dụ chưa thực hiện ở dạng backlog nhỏ. Sau mỗi vòng Green/Refactor, chọn ví dụ tiếp theo theo giá trị và rủi ro. Không cần biến toàn bộ backlog thành các test đỏ cùng lúc.

## 8. Khi nào viết nhiều test trong một lượt là hợp lý?

Không phải mọi nhóm test có nhiều trường hợp đều trái với TDD. Có những tình huống hợp lý để viết một nhóm test cùng lúc:

- Một bảng dữ liệu tham số mô tả nhiều giá trị của cùng một quy tắc đã hiểu rõ.
- Một bộ contract tests cần chạy trên nhiều implementation của cùng interface.
- Characterization tests ghi nhận nhiều đầu vào/đầu ra của mã cũ trước khi refactor.
- Một bộ kiểm thử hồi quy cho các lỗi đã được xác nhận.
- Kiểm thử tích hợp hoặc acceptance tests bao phủ một tập tiêu chí đã thống nhất.

Điều quan trọng là không để tất cả các test mới cùng đỏ trong thời gian dài trong khi production code được triển khai một cách mù quáng. Nếu có nhiều ví dụ tương đương, có thể viết `@ParameterizedTest`, nhưng hãy chạy chúng và phát triển theo từng nhóm hành vi nhỏ. Nếu một test mới thất bại, xác định nguyên nhân trước khi mở rộng thêm.

## 9. Làm gì khi lỡ viết toàn bộ test trước?

Nếu đã có một bộ test lớn cùng đỏ, không cần xóa chúng. Hãy đưa công việc trở lại nhịp phản hồi nhỏ:

1. Chạy toàn bộ test và phân loại lỗi: biên dịch, fixture, cấu hình, assertion hay môi trường.
2. Chọn một test thể hiện hành vi nền tảng và có thể triển khai độc lập.
3. Làm cho test đó chạy được và xác nhận Red đúng nguyên nhân.
4. Triển khai phần nhỏ nhất để test đạt.
5. Chạy lại test đã đạt và các test nền liên quan.
6. Chọn test tiếp theo có thể được đáp ứng mà không cần triển khai một khối lớn.
7. Nếu test đang giả định API không hợp lý, xem lại yêu cầu và thiết kế; chỉ sửa expected khi có căn cứ nghiệp vụ.

Có thể tạm nhóm hoặc đánh dấu các test chưa đến lượt triển khai trong danh sách công việc, nhưng không nên dùng `@Disabled` hàng loạt để tạo cảm giác suite xanh. Cần giữ khả năng nhìn thấy phần việc chưa hoàn thành.

## 10. Làm gì khi đã viết toàn bộ code trước?

Nếu chức năng đã được triển khai mà chưa có test, hãy tạo một lộ trình đưa nó về trạng thái có thể kiểm thử:

1. Xác định hành vi công khai và yêu cầu đã được xác nhận.
2. Viết characterization tests cho các luồng quan trọng đang tồn tại.
3. Chạy test để ghi nhận baseline và kiểm tra môi trường.
4. Tách phụ thuộc ẩn như database, clock, random, file và dịch vụ ngoài qua seam phù hợp.
5. Rút logic thuần và quy tắc nghiệp vụ ra thành thành phần có thể kiểm thử độc lập.
6. Bổ sung test cho các hành vi mới trước khi thay đổi tiếp theo.
7. Refactor từng bước và chạy lại regression tests.

Không viết test bằng cách sao chép kết quả actual mà không đối chiếu yêu cầu. Nếu phát hiện hành vi hiện tại sai, tách rõ test ghi nhận baseline và test thể hiện bug cần sửa.

## 11. Tổ chức phạm vi mỗi vòng kiểm thử

Một vòng TDD tốt có thể được mô tả bằng một lát cắt dọc nhỏ: từ một đầu vào đến một kết quả có ý nghĩa. Tránh chia công việc theo kiểu viết tất cả model, rồi tất cả repository, rồi tất cả service, rồi cuối cùng mới viết test. Thay vào đó, chọn một hành vi có thể quan sát xuyên qua các thành phần cần thiết.

Ví dụ với chức năng đăng ký thành viên:

| Vòng | Hành vi | Kiểm thử mong đợi |
|---|---|---|
| 1 | Đăng ký email hợp lệ | Thành viên mới được tạo với trạng thái `ACTIVE`. |
| 2 | Email trùng | Trả lỗi nghiệp vụ và không tạo bản ghi thứ hai. |
| 3 | Email rỗng | Từ chối đầu vào trước khi lưu. |
| 4 | Lưu trữ thất bại | Lỗi được truyền hoặc ánh xạ theo hợp đồng. |
| 5 | Gửi thông báo sau đăng ký | Gửi đúng thông điệp theo chính sách đã xác nhận. |

Mỗi vòng có thể cần một thay đổi ở domain, application hoặc adapter. Không nhất thiết phải hoàn thiện toàn bộ kiến trúc trước khi test đầu tiên chạy. Hãy giữ ranh giới đủ rõ để hành vi đầu tiên có thể được kiểm tra, rồi cho thiết kế tiến hóa theo ví dụ.

## 12. Phân biệt TDD với các hoạt động kiểm thử khác

TDD là cách phát triển trong đó test dẫn dắt từng bước thay đổi. Nó có thể phối hợp với các hoạt động khác nhưng không thay thế chúng:

| Hoạt động | Mục tiêu | Quan hệ với TDD |
|---|---|---|
| Acceptance criteria | Thống nhất hành vi và điều kiện chấp nhận | Cung cấp nguồn để chọn ví dụ test-first. |
| Test planning | Lập phạm vi, rủi ro và cấp độ kiểm thử | Có thể làm trước; không yêu cầu viết mọi test trước production code. |
| Characterization testing | Ghi lại hành vi hệ thống hiện tại | Hữu ích khi đưa mã cũ vào trạng thái có thể refactor. |
| Regression testing | Ngăn lỗi cũ tái xuất hiện | Test được giữ lại sau mỗi thay đổi và chạy thường xuyên. |
| Integration testing | Xác minh các thành phần/hạ tầng phối hợp | Bổ sung cho unit-level TDD, đặc biệt ở ranh giới ngoài. |
| Exploratory testing | Khám phá hành vi và rủi ro chưa được mô tả | Có thể tìm ra ví dụ mới để đưa vào bộ test tự động. |

Một nhóm có thể lên kế hoạch kiểm thử ở mức hệ thống trước khi lập trình, nhưng vẫn dùng TDD để phát triển từng quy tắc và thành phần nhỏ.

## 13. Dấu hiệu cho thấy nhóm đã rời khỏi nhịp TDD

- Nhiều test mới được viết nhưng chưa từng chạy.
- Một lượng lớn test đỏ tồn tại qua nhiều lần chỉnh sửa.
- Production code được viết trong thời gian dài trước khi có test đầu tiên.
- Test được thêm sau khi triển khai và expected được điều chỉnh theo actual mà không kiểm tra yêu cầu.
- Một lần commit chứa quá nhiều hành vi mới khiến không thể xác định test nào dẫn dắt thay đổi nào.
- Người phát triển không thể giải thích test đang đỏ vì hành vi thiếu hay do fixture/configuration.
- Refactor được thực hiện khi regression tests chưa chạy hoặc chưa đáng tin cậy.

Những dấu hiệu này không phải lý do để áp dụng máy móc một giới hạn số dòng hoặc số phút. Hãy dùng chúng để xem lại độ dài vòng phản hồi và chia nhỏ công việc khi cần.

## 14. Checklist duy trì chu trình nhỏ

- [ ] Yêu cầu và expected của ví dụ hiện tại đã rõ.
- [ ] Chỉ chọn một hành vi hoặc một nhóm trường hợp tương đương cho vòng hiện tại.
- [ ] Test đã chạy và thất bại vì đúng hành vi chưa được đáp ứng.
- [ ] Không có lỗi biên dịch, fixture hoặc môi trường bị nhầm là Red.
- [ ] Production code chỉ được bổ sung ở mức cần để làm xanh ví dụ hiện tại.
- [ ] Các test trước đó vẫn chạy và đạt sau thay đổi.
- [ ] Refactor giữ nguyên hành vi đã được xác nhận.
- [ ] Test tiếp theo được chọn dựa trên ví dụ, rủi ro và giá trị nghiệp vụ.
- [ ] Nếu có nhiều test được viết trước, chúng vẫn được triển khai và xác minh theo từng nhóm nhỏ.
- [ ] Nếu đang chuyển mã cũ, characterization tests và regression tests bảo vệ hành vi trước khi refactor.

## 15. Bài tập thực hành

Một chức năng tính phí giao hàng có yêu cầu:

- Đơn hàng từ 500.000 đồng được miễn phí giao hàng.
- Đơn hàng dưới ngưỡng chịu phí 30.000 đồng.
- Tổng tiền âm không hợp lệ.

Hãy thực hiện hai lượt:

1. **Thử cách big-bang test-first:** Liệt kê tất cả test bạn nghĩ cần có, viết chúng thành một nhóm, rồi quan sát khó khăn khi tất cả cùng đỏ. Không cần giữ cách làm này trong sản phẩm.
2. **Quay lại TDD:** Chọn một test tại ngưỡng, chạy Red, triển khai Green, Refactor; sau đó thêm test dưới ngưỡng và test dữ liệu âm từng bước.
3. Ghi lại mỗi lần test chuyển từ đỏ sang xanh và thay đổi production code nào làm điều đó xảy ra.
4. Thử triển khai toàn bộ logic trước rồi mới viết test; so sánh việc xác định expected và phát hiện trường hợp biên với cách test-first theo từng hành vi.
5. Viết một đoạn giải thích vì sao danh sách test có thể được lập trước nhưng không nên để toàn bộ test thực thi đỏ trong khi triển khai cả khối.

Kết quả cần thể hiện sự khác nhau giữa chuẩn bị phạm vi kiểm thử và sử dụng kiểm thử để dẫn dắt từng thay đổi.

## Kết luận

Viết toàn bộ test trước rồi mới triển khai làm phản hồi bị trì hoãn và giả định chưa được kiểm chứng tích tụ. Viết toàn bộ code trước rồi mới kiểm thử khiến test dễ chạy theo cách triển khai và phát hiện lỗi muộn. TDD giữ hai hoạt động gắn với nhau bằng những lát cắt hành vi nhỏ: Red để xác nhận thiếu sót, Green để đáp ứng ví dụ, Refactor để cải thiện cấu trúc. Có thể lập danh sách tình huống và tiêu chí chấp nhận từ đầu, nhưng hãy thực thi chúng dần theo từng bước có phản hồi. Nhờ vậy, nhóm hiểu rõ hơn điều đang xây dựng, khoanh vùng lỗi nhanh và giữ thay đổi an toàn khi hệ thống phát triển.
