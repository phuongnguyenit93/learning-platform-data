# Viết đúng một ca kiểm thử cho hành vi chưa có

Trong bước Đỏ (Red) của Test-Driven Development (TDD), hãy viết một ca kiểm thử mô tả một hành vi cụ thể mà phần mềm chưa hỗ trợ, sau đó chạy kiểm thử để quan sát nó thất bại vì hành vi đó chưa được triển khai. Kết quả thất bại xác nhận rằng kiểm thử thực sự phát hiện được phần việc còn thiếu và tạo điểm xuất phát rõ ràng cho bước Xanh (Green).

Yêu cầu “một ca kiểm thử” có ý nghĩa thực hành: chọn một hành vi nhỏ, một tình huống cụ thể và một kết quả quan sát được. Đừng bắt đầu bằng cách mô tả cả tính năng lớn trong một phương thức kiểm thử. Một vòng TDD nên đủ nhỏ để người viết hiểu vì sao kiểm thử đỏ, biết cần thay đổi điều gì để chuyển xanh và có thể refactor ngay sau đó.

Trong mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, thực hành này là bước mở đầu cho chu trình Red–Green–Refactor. JUnit giúp biểu diễn hành vi thành kiểm thử tự động; việc chọn một ca kiểm thử vừa đủ giúp nhóm nhận phản hồi nhanh và tiến dần từ yêu cầu đến thiết kế có thể kiểm chứng.

## Xác định hành vi trước khi viết kiểm thử

Trước khi mở trình soạn thảo, hãy diễn đạt hành vi bằng một câu ngắn. Câu đó nên nói rõ điều kiện hoặc đầu vào, hành động được thực hiện và kết quả mà bên sử dụng có thể quan sát.

Ví dụ, một chính sách giảm giá có quy tắc: đơn hàng có tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên được áp dụng mức giảm 5%. Có thể chọn một tình huống cụ thể:

> Khi tổng tiền hàng đủ điều kiện là 500.000 đồng, chính sách trả về mức giảm 5%.

Đây là một ca kiểm thử có phạm vi rõ ràng:

- **Đầu vào:** `500_000L`.
- **Hành động:** gọi `rateFor` trên chính sách giảm giá.
- **Kết quả mong đợi:** số phần trăm giảm giá là `5`.

Ca này kiểm tra hành vi tại đúng ngưỡng. Nó chưa khẳng định các trường hợp dưới ngưỡng, trên ngưỡng, đơn hàng âm hay các loại giảm giá khác. Những hành vi đó có thể trở thành các vòng TDD tiếp theo sau khi vòng hiện tại hoàn tất.

Trước khi viết, cần làm rõ những từ hoặc điều kiện có thể có nhiều cách hiểu. Chẳng hạn “từ 500.000 đồng” thường được hiểu là bao gồm giá trị bằng ngưỡng, nhưng nếu chính sách chưa được xác nhận thì cần hỏi người phụ trách nghiệp vụ. Không nên biến một giả định chưa thống nhất thành kết quả mong đợi của kiểm thử.

## Viết một kiểm thử JUnit 5

Giả sử dự án sử dụng JUnit Jupiter. Tạo một phương thức kiểm thử diễn đạt đúng hành vi đã chọn:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentAtMinimumEligibleSubtotal() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(5, policy.rateFor(500_000L));
    }
}
```

Tên `appliesFivePercentAtMinimumEligibleSubtotal` mô tả hành vi cần xác minh. Phương thức tạo đối tượng, gọi hành động công khai và so sánh kết quả thực tế với kết quả mong đợi. Đây là cấu trúc Arrange–Act–Assert:

1. **Arrange:** chuẩn bị đối tượng và dữ liệu cần thiết.
2. **Act:** gọi hành động đang được kiểm tra.
3. **Assert:** xác nhận kết quả quan sát được.

Với ví dụ đơn giản, ba phần có thể chỉ chiếm vài dòng. Không cần tạo nhiều lớp hỗ trợ, mock hoặc dữ liệu phức tạp nếu hành vi đang kiểm tra không cần chúng.

Kiểm thử nên sử dụng giao diện công khai mà bên gọi sẽ dùng. Nếu kiểm thử phải truy cập trường riêng, gọi phương thức riêng hoặc biết cấu trúc nội bộ của lớp để xác nhận hành vi, hãy xem lại API. Kiểm thử ở bước Red nên giúp làm rõ cách sử dụng thành phần, đồng thời để lại không gian cho thiết kế được cải thiện sau này.

## Chuẩn bị mã tối thiểu để kiểm thử có thể chạy

Nếu `DiscountPolicy` hoặc phương thức `rateFor` chưa tồn tại, dự án có thể chưa biên dịch được. Hãy tạo khung tối thiểu để kiểm thử được biên dịch và chạy:

```java
public final class DiscountPolicy {
    public int rateFor(long subtotal) {
        return 0;
    }
}
```

Phần triển khai tạm thời trả về `0`, nên kiểm thử sẽ nhận được `0` thay vì `5`. Mục đích của khung này chỉ là cung cấp chữ ký cần thiết để kiểm thử thực thi và chỉ ra hành vi còn thiếu. Không nên viết sẵn thuật toán đầy đủ trước khi chạy kiểm thử đầu tiên.

Nếu phương thức đã tồn tại, không cần tạo lại lớp. Hãy viết kiểm thử cho hành vi mới hoặc hành vi đang thiếu bằng cách sử dụng API hiện tại. Nếu API hiện tại không thể diễn đạt hành vi một cách hợp lý, chính kiểm thử có thể giúp nhóm nhận ra cần thiết kế lại giao diện.

## Chạy kiểm thử và xác nhận trạng thái Đỏ

Chạy đúng phương thức hoặc lớp kiểm thử vừa tạo trong IDE hay bằng công cụ xây dựng của dự án. Với Gradle, tác vụ phổ biến là `./gradlew test`; với Maven là `mvn test`. Tùy cấu hình dự án, có thể lọc theo tên lớp hoặc phương thức để phản hồi nhanh hơn.

Một trạng thái Đỏ có ý nghĩa cần thỏa mãn các điều kiện:

- JUnit đã phát hiện và thực thi đúng phương thức kiểm thử.
- Kiểm thử thất bại tại phần xác nhận vì kết quả thực tế chưa đáp ứng hành vi mong đợi.
- Thông báo lỗi cho thấy sự khác biệt có thể hiểu được, ví dụ mong đợi `5` nhưng nhận được `0`.
- Không có lỗi cấu hình, lỗi biên dịch ngoài dự kiến hoặc lỗi môi trường làm sai lệch kết quả.

Với ví dụ trên, kết quả mong đợi là `5`, còn phương thức khung trả về `0`. Kiểm thử đỏ vì chính sách chưa áp dụng mức giảm tại ngưỡng. Đây là phản hồi cần thiết để chuyển sang Green.

Không phải mọi dấu hiệu thất bại đều là trạng thái Đỏ hữu ích:

| Hiện tượng | Ý nghĩa | Cách xử lý |
|---|---|---|
| Không tìm thấy kiểm thử | JUnit chưa phát hiện phương thức | Kiểm tra annotation, source set và cấu hình chạy |
| Không biên dịch được do thiếu API | Chưa có chữ ký tối thiểu để chạy kiểm thử | Tạo khung nhỏ cho lớp hoặc phương thức cần gọi |
| Thiếu thư viện JUnit | Môi trường kiểm thử chưa được cấu hình | Kiểm tra dependency và cấu hình JUnit Platform |
| Lỗi kết nối hoặc phụ thuộc ngoài | Kiểm thử bị ảnh hưởng bởi môi trường | Cô lập phụ thuộc hoặc thiết lập test double phù hợp |
| Assertion thất bại đúng giá trị | Hành vi được kiểm tra chưa có hoặc chưa đúng | Ghi nhận trạng thái Đỏ và triển khai vừa đủ ở bước Green |

Nếu kiểm thử thất bại vì lỗi cấu hình hoặc lỗi môi trường, hãy sửa nguyên nhân đó trước. Một kiểm thử không được chạy không thể chứng minh hành vi còn thiếu.

## Vì sao nên bắt đầu bằng đúng một ca?

Một ca kiểm thử tập trung giúp phản hồi dễ đọc và giảm số giả định trong mỗi vòng phát triển.

**Biết chính xác điều gì đang thiếu.** Khi chỉ kiểm tra một tình huống, kết quả thất bại chỉ ra hành vi cần bổ sung. Nếu một phương thức kiểm thử kiểm tra nhiều quy tắc cùng lúc, một lỗi có thể làm nhiều xác nhận thất bại và khiến nguyên nhân khó xác định.

**Giữ bước Green nhỏ.** Một hành vi thường chỉ cần thay đổi mã giới hạn để đạt kiểm thử. Nhờ đó, lập trình viên ít có xu hướng xây dựng trước những khả năng chưa được yêu cầu.

**Khám phá API từng bước.** Kiểm thử đầu tiên cho thấy thành phần được sử dụng ra sao. Khi có ví dụ tiếp theo, nhóm mới biết cần mở rộng API hay thay đổi thiết kế.

**Tạo lịch sử tiến triển dễ hiểu.** Mỗi vòng có thể trả lời một câu hỏi cụ thể: hệ thống xử lý ngưỡng này thế nào, từ chối dữ liệu âm ra sao, hoặc phản ứng thế nào khi phụ thuộc lỗi.

**Giảm công sức chẩn đoán.** Nếu một kiểm thử nhỏ chuyển từ xanh sang đỏ sau thay đổi, phạm vi cần điều tra thường hẹp hơn.

“Một ca” không có nghĩa là chỉ được dùng một assertion trong mọi trường hợp. Một kiểm thử có thể cần nhiều xác nhận để chứng minh cùng một hành vi, nhưng nếu các xác nhận kiểm tra những quy tắc độc lập thì nên tách chúng thành các ca riêng. Tiêu chí là một mục tiêu hành vi rõ ràng, không phải một con số assertion cứng nhắc.

## Từ ca kiểm thử đầu tiên đến vòng TDD tiếp theo

Sau khi kiểm thử đầu tiên đã đỏ đúng nguyên nhân, bước tiếp theo là viết mã ít nhất để nó chuyển xanh. Với chính sách giảm giá, có thể triển khai:

```java
public final class DiscountPolicy {
    public int rateFor(long subtotal) {
        return subtotal >= 500_000L ? 5 : 0;
    }
}
```

Chạy lại cùng kiểm thử. Nếu kết quả là `5`, kiểm thử chuyển xanh. Khi đó có thể refactor nếu cấu trúc cần cải thiện, rồi chạy lại để xác nhận hành vi không đổi.

Sau khi hoàn tất vòng này, chọn một hành vi tiếp theo từ yêu cầu hoặc danh sách ý tưởng kiểm thử. Ví dụ, “đơn hàng dưới 500.000 đồng không được giảm” là một ca mới, có đầu vào và kết quả mong đợi riêng. Viết và chạy nó theo một vòng Red–Green–Refactor mới. Không gộp trước nhiều tình huống vào kiểm thử đầu tiên chỉ để giảm số lần chạy.

Trình tự phát triển có thể được hình dung như sau:

```mermaid
flowchart TD
    A[Chọn một hành vi chưa có] --> B[Viết một ca kiểm thử]
    B --> C[Chạy kiểm thử]
    C --> D{Thất bại đúng vì hành vi thiếu?}
    D -- Không --> E[Sửa cấu hình hoặc kiểm thử]
    E --> C
    D -- Có --> F[Viết mã tối thiểu]
    F --> G[Chạy lại: Green]
    G --> H[Refactor khi cần]
    H --> I[Chọn hành vi tiếp theo]
```

Sơ đồ thể hiện một vòng nhỏ. Sau khi refactor, bộ kiểm thử hiện có tiếp tục bảo vệ các hành vi đã được xác nhận trong những vòng sau.

## Cách viết tên và cấu trúc kiểm thử dễ hiểu

Tên kiểm thử nên nói được điều kiện và kết quả, thay vì mô tả chi tiết triển khai. Ví dụ:

| Tên kém rõ | Tên diễn đạt hành vi tốt hơn |
|---|---|
| `testRate` | `appliesFivePercentAtMinimumEligibleSubtotal` |
| `test1` | `rejectsNegativeSubtotal` |
| `checkDiscountMethod` | `returnsZeroBelowMinimumThreshold` |

Một số hướng dẫn thực tế:

- Dùng tên thể hiện hành vi, điều kiện quan trọng và kết quả mong đợi.
- Mỗi kiểm thử nên độc lập, tự chuẩn bị dữ liệu và không dựa vào thứ tự chạy.
- Dùng giá trị cụ thể để người đọc hiểu vì sao tình huống đó quan trọng.
- Tránh kiểm tra chi tiết nội bộ không thuộc hợp đồng của thành phần.
- Không thêm mock hoặc test double nếu hành vi có thể được kiểm tra trực tiếp và ổn định.
- Giữ phần chuẩn bị dữ liệu nhỏ; đưa logic chuẩn bị phức tạp ra helper chỉ khi có lý do rõ ràng.

## Những lỗi thường gặp ở bước Đỏ

- **Viết nhiều hành vi trong một kiểm thử:** kết quả thất bại không chỉ ra được mục tiêu cụ thể. Hãy chọn một tình huống và một quy tắc.
- **Chọn hành vi quá rộng:** kiểm thử yêu cầu cả quy trình thanh toán, lưu trữ và gửi thông báo ngay từ vòng đầu. Hãy tìm một hành vi nhỏ có thể xác minh độc lập.
- **Tự đoán kết quả nghiệp vụ:** assertion dựa trên giả định chưa được xác nhận. Hãy làm rõ quy tắc trước khi viết kiểm thử.
- **Viết mã triển khai trước khi kiểm thử:** vòng lặp không còn bắt đầu từ hành vi chưa có và nhóm mất cơ hội dùng kiểm thử để định hình API.
- **Chấp nhận lỗi biên dịch hoặc cấu hình là Red:** kiểm thử chưa thực sự chạy nên chưa xác nhận hành vi còn thiếu.
- **Đặt tên chung chung:** tên như `testDiscount` không cho biết tình huống nào đang được xác minh. Hãy dùng tên theo hành vi.
- **Phụ thuộc vào chi tiết nội bộ:** kiểm thử dễ hỏng khi refactor dù hành vi không đổi. Hãy kiểm tra qua API công khai.
- **Thêm nhiều dữ liệu không cần thiết:** các biến và fixture không liên quan làm kiểm thử khó đọc. Chỉ chuẩn bị những gì tình huống cần.

## Danh sách kiểm tra trước khi chuyển sang Green

Trước khi bắt đầu triển khai, hãy xác nhận:

- [ ] Đã chọn một hành vi chưa được hỗ trợ hoặc chưa được xác minh.
- [ ] Hành vi có điều kiện, đầu vào và kết quả mong đợi rõ ràng.
- [ ] Kết quả mong đợi đã được xác nhận theo yêu cầu nghiệp vụ.
- [ ] Kiểm thử được viết qua giao diện mà bên sử dụng có thể gọi.
- [ ] JUnit phát hiện và thực thi đúng phương thức kiểm thử.
- [ ] Kiểm thử thất bại vì assertion phản ánh hành vi còn thiếu.
- [ ] Không có lỗi cấu hình hoặc môi trường gây ra kết quả thất bại.
- [ ] Phạm vi kiểm thử đủ nhỏ để biết cần triển khai điều gì tiếp theo.

## Kết luận

Bước Đỏ bắt đầu bằng một ca kiểm thử mô tả một hành vi chưa có, với đầu vào và kết quả mong đợi cụ thể. Khi kiểm thử được chạy và thất bại đúng vì hành vi còn thiếu, nhóm có bằng chứng để chuyển sang viết mã tối thiểu ở bước Green. Giữ mỗi vòng tập trung vào một mục tiêu giúp phản hồi nhanh, làm rõ API và giảm công sức chẩn đoán. Sau khi kiểm thử xanh và refactor, nhóm tiếp tục với hành vi kế tiếp, từng bước xây dựng bộ kiểm thử đáng tin cậy cùng phần mềm.
