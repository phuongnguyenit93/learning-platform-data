# Chọn thời điểm khái quát hóa từ các ví dụ đã có

Trong Test-Driven Development (TDD), nhóm thường bắt đầu bằng một ví dụ cụ thể: một quy tắc, một đầu vào và một kết quả mong đợi. Khi các ví dụ mới xuất hiện, có thể thấy một số đoạn mã lặp lại. Câu hỏi lúc đó là: **đã đủ hiểu để tạo một khái niệm chung chưa, hay sự giống nhau hiện tại chỉ là trùng hợp về cú pháp?**

Khái quát hóa (generalization) là tạo ra một cấu trúc hoặc quy tắc chung để biểu diễn nhiều trường hợp cụ thể. Đây là một quyết định thiết kế trong Refactor. Làm quá sớm có thể tạo abstraction dựa trên giả định chưa được kiểm chứng; làm quá muộn có thể khiến cùng một quy tắc nghiệp vụ bị sao chép và thay đổi không đồng bộ. Mục tiêu là chọn thời điểm mà các ví dụ đã cho thấy phần nào thực sự ổn định và phần nào cần thay đổi.

## 1. Khái quát hóa trong TDD có nghĩa là gì?

Giả sử hệ thống có ba chính sách giảm giá cho ba nhóm khách hàng. Ban đầu, mỗi chính sách có thể được triển khai trực tiếp theo yêu cầu cụ thể. Sau khi có thêm ví dụ, nhóm nhận ra cả ba đều tuân theo cùng một quy tắc: nếu tổng tiền đạt ngưỡng thì giảm một tỷ lệ phần trăm trên toàn bộ tổng tiền; nếu chưa đạt ngưỡng thì không giảm.

Khái quát hóa có thể biểu diễn quy tắc chung bằng một thành phần nhận ngưỡng và tỷ lệ làm tham số. Những khác biệt giữa khách hàng được thể hiện bằng dữ liệu cấu hình, còn hành vi chung chỉ được viết một lần.

Một abstraction tốt cần làm rõ:

- **Khái niệm chung:** Quy tắc nghiệp vụ nào thực sự được chia sẻ?
- **Điểm biến đổi:** Những giá trị hoặc chính sách nào khác nhau giữa các ví dụ?
- **Điều kiện áp dụng:** Các trường hợp có cùng ý nghĩa và cùng quy tắc biên không?
- **Hợp đồng:** Mọi trường hợp dùng abstraction có thể chấp nhận cùng cách xử lý đầu vào, đầu ra và lỗi không?

Khái quát hóa không đơn thuần là thay nhiều đoạn mã giống nhau bằng một hàm có nhiều tham số. Nó cần phản ánh một khái niệm có ý nghĩa trong miền nghiệp vụ hoặc trong thiết kế kỹ thuật.

## 2. Vì sao không nên khái quát hóa quá sớm?

Một ví dụ đầu tiên chỉ chứng minh một trường hợp cụ thể cần hoạt động. Nó thường chưa cho thấy ranh giới của quy tắc, những trường hợp ngoại lệ hoặc các chiều biến đổi trong tương lai.

Nếu trừu tượng hóa ngay từ ví dụ đầu tiên, nhóm có thể:

- Thêm tham số và cờ cấu hình cho những trường hợp chưa tồn tại.
- Đặt tên abstraction theo một giả định chung chưa được xác nhận.
- Tạo interface, factory, hierarchy hoặc framework nhỏ chỉ để hỗ trợ một cách triển khai.
- Khó hiểu mã hơn vì người đọc phải lần theo nhiều lớp để tìm một quy tắc đơn giản.
- Làm cho yêu cầu mới khó đáp ứng vì abstraction ban đầu đã khóa nhóm vào một mô hình sai.

Nguyên tắc **YAGNI (You Aren't Gonna Need It)** nhắc nhóm chỉ xây dựng khả năng khi có nhu cầu thực tế. Trong TDD, hãy để ví dụ và kiểm thử dẫn dắt thiết kế. Điều đó không có nghĩa là phải chờ đến khi mã lặp lại rất nhiều; nó có nghĩa là cần bằng chứng đủ rõ trước khi chọn cấu trúc chung.

### Quy tắc ba lần (Rule of Three)

Một heuristic thường dùng là:

1. **Lần thứ nhất:** Viết giải pháp đơn giản cho trường hợp cụ thể. Chưa cần tìm abstraction tổng quát.
2. **Lần thứ hai:** Khi gặp trường hợp tương tự, so sánh với trường hợp đầu. Có thể chấp nhận một ít lặp lại để hiểu rõ điểm giống và khác.
3. **Lần thứ ba:** Khi gặp thêm một trường hợp cùng dạng, xem xét trích xuất quy tắc chung vì đã có nhiều ví dụ để đối chiếu.

Rule of Three là gợi ý để trì hoãn quyết định, không phải luật bắt buộc phải chờ đúng ba lần. Nếu hai ví dụ đã chứng minh rõ một quy tắc chung có cùng ý nghĩa và việc sao chép gây rủi ro, có thể khái quát hóa sớm hơn. Ngược lại, ba đoạn mã giống nhau về hình thức vẫn có thể biểu diễn ba khái niệm khác nhau.

## 3. Ví dụ: phát triển chính sách giảm giá từ các trường hợp cụ thể

Giả sử yêu cầu đã xác nhận ba chính sách:

| Nhóm khách hàng | Điều kiện | Mức giảm |
|---|---|---:|
| GOLD | Đơn hàng từ 1.000.000 đồng | 10% tổng tiền |
| SILVER | Đơn hàng từ 2.000.000 đồng | 5% tổng tiền |
| PARTNER | Đơn hàng từ 500.000 đồng | 8% tổng tiền |

Trong ví dụ này, mọi chính sách đều dùng cùng một cơ sở tính là tổng tiền đơn hàng, cùng cách so sánh ngưỡng là lớn hơn hoặc bằng, cùng quy tắc từ chối tổng tiền âm và cùng cách làm tròn xuống đơn vị tiền nguyên nhỏ nhất. Các điều kiện đó là giả định nghiệp vụ đã được xác nhận cho bài học.

### Ví dụ thứ nhất: triển khai đúng một chính sách

Với chính sách GOLD, một triển khai trực tiếp có thể là:

```java
public final class GoldDiscount {
    public long calculate(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        if (orderTotal < 1_000_000L) {
            return 0L;
        }
        return orderTotal / 10;
    }
}
```

Đây là cách làm dễ đọc cho một quy tắc đơn giản. Viết kiểm thử cho các trường hợp dưới ngưỡng, đúng ngưỡng và trên ngưỡng. Không cần tạo `DiscountStrategy`, `DiscountFactory` hay cấu trúc cấu hình tổng quát khi chưa có trường hợp thứ hai chứng minh nhu cầu.

### Ví dụ thứ hai: nhận diện phần giống và phần khác

Khi có chính sách SILVER, có thể triển khai riêng:

```java
public final class SilverDiscount {
    public long calculate(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        if (orderTotal < 2_000_000L) {
            return 0L;
        }
        return orderTotal / 20;
    }
}
```

Hai lớp có cùng cấu trúc nhưng khác ngưỡng và tỷ lệ. Đây là tín hiệu cần xem xét, chưa phải bằng chứng đủ để trừu tượng hóa mọi chính sách giảm giá. Hãy so sánh ý nghĩa của từng phần:

- Cả hai đều từ chối tổng tiền âm.
- Cả hai đều dùng ngưỡng bao gồm giá trị đúng bằng ngưỡng.
- Cả hai đều tính tỷ lệ trên toàn bộ tổng tiền.
- Cả hai đều làm tròn xuống theo đơn vị tiền nguyên nhỏ nhất.
- Chỉ ngưỡng và tỷ lệ thay đổi.

Nếu các điểm này đúng theo yêu cầu, ta đã xác định được một quy tắc chung rõ hơn: “giảm một tỷ lệ cố định khi tổng tiền đạt ngưỡng”. Nếu một chính sách khác tính giảm trên phần vượt ngưỡng, có mức giảm tối đa hoặc kết hợp nhiều điều kiện, nó không còn cùng hợp đồng dù mã nhìn qua có vẻ tương tự.

### Ví dụ thứ ba: kiểm tra quy tắc chung bằng một trường hợp nữa

Chính sách PARTNER bổ sung một ví dụ thứ ba. Nếu nó cũng tuân theo đúng quy tắc đã nêu, ta có thêm bằng chứng rằng ngưỡng và tỷ lệ là các tham số của cùng một khái niệm. Lúc này có thể trích xuất abstraction.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class ThresholdPercentageDiscount {
    private final long minimumOrderTotal;
    private final int percentage;

    public ThresholdPercentageDiscount(long minimumOrderTotal, int percentage) {
        if (minimumOrderTotal < 0) {
            throw new IllegalArgumentException("Threshold cannot be negative");
        }
        if (percentage < 0 || percentage > 100) {
            throw new IllegalArgumentException("Percentage must be from 0 to 100");
        }
        this.minimumOrderTotal = minimumOrderTotal;
        this.percentage = percentage;
    }

    public long calculate(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        if (orderTotal < minimumOrderTotal) {
            return 0L;
        }

        return BigDecimal.valueOf(orderTotal)
            .multiply(BigDecimal.valueOf(percentage))
            .divide(BigDecimal.valueOf(100), 0, RoundingMode.DOWN)
            .longValueExact();
    }
}
```

Có thể tạo các chính sách cụ thể bằng tham số:

```java
var gold = new ThresholdPercentageDiscount(1_000_000L, 10);
var silver = new ThresholdPercentageDiscount(2_000_000L, 5);
var partner = new ThresholdPercentageDiscount(500_000L, 8);
```

Abstraction này diễn đạt rõ phần chung và đưa điểm biến đổi vào constructor. Việc kiểm tra tham số ở constructor bảo vệ hợp đồng của chính abstraction; việc kiểm tra tổng tiền trong `calculate` bảo vệ đầu vào của từng lần sử dụng.

Ví dụ dùng `BigDecimal` và `RoundingMode.DOWN` để làm rõ quy tắc làm tròn xuống trên đơn vị tiền nguyên nhỏ nhất. Trong một hệ thống thật, phải dùng chính sách làm tròn được nghiệp vụ phê duyệt; nếu tiền được biểu diễn bằng đơn vị khác hoặc có quy tắc thuế, phí và giới hạn giảm, hợp đồng cần được mở rộng dựa trên yêu cầu thực tế.

### Giữ kiểm thử trước và sau khi trích xuất

Trước khi refactor, các kiểm thử cho GOLD và SILVER đã mô tả hành vi của hai lớp riêng. Khi thêm PARTNER, hãy viết kiểm thử cho ví dụ mới trước. Sau khi trích xuất abstraction, giữ nguyên các expected đã được xác nhận và chạy lại toàn bộ kiểm thử liên quan.

Một kiểm thử tham số có thể xác nhận các trường hợp dùng chung:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ThresholdPercentageDiscountTest {
    @ParameterizedTest
    @CsvSource({
        "1000000, 10, 999999, 0",
        "1000000, 10, 1000000, 100000",
        "1000000, 10, 1000010, 100001",
        "2000000, 5, 1999999, 0",
        "2000000, 5, 2000000, 100000",
        "500000, 8, 500000, 40000"
    })
    void calculatesDiscountForEachConfirmedPolicy(
        long threshold,
        int percentage,
        long orderTotal,
        long expectedDiscount
    ) {
        var policy = new ThresholdPercentageDiscount(threshold, percentage);

        assertEquals(expectedDiscount, policy.calculate(orderTotal));
    }
}
```

Các kiểm thử này bảo vệ ngưỡng, tỷ lệ và trường hợp biên cho từng cấu hình. Bổ sung kiểm thử riêng cho tổng tiền âm, ngưỡng âm, tỷ lệ ngoài khoảng cho phép và quy tắc làm tròn nếu các trường hợp đó thuộc hợp đồng. Không nên chỉ kiểm tra một cấu hình đại diện rồi mặc định mọi chính sách khác đều đúng.

## 4. Phân biệt trùng lặp thực sự với giống nhau tình cờ

Hai đoạn mã giống nhau về hình thức chưa chắc cùng một quy tắc. Trước khi trích xuất, hãy hỏi: **nếu một quy tắc thay đổi, các đoạn mã này có cần thay đổi cùng nhau vì cùng một lý do nghiệp vụ không?**

Ví dụ, một chính sách giảm giá theo tỷ lệ và một khoản phí phạt theo số ngày trễ có thể đều chứa phép nhân và điều kiện `if`. Nhưng chúng có ý nghĩa, điều kiện biên và lý do thay đổi khác nhau. Gom chúng vào một `Calculator` tổng quát có thể tạo abstraction mơ hồ và khiến người dùng phải truyền nhiều cờ để chọn hành vi.

Ngược lại, nếu cùng một quy tắc xác thực địa chỉ được sao chép ở nhiều nơi và mọi nơi phải tuân theo cùng một tiêu chuẩn, đó có thể là trùng lặp kiến thức. Việc thay đổi quy tắc ở một nơi nhưng quên nơi khác sẽ tạo lỗi. Trường hợp này có thể cần trích xuất sớm hơn heuristic ba lần.

| Dấu hiệu | Trùng lặp có thể khái quát hóa | Giống nhau tình cờ |
|---|---|---|
| Ý nghĩa | Cùng một quy tắc hoặc khái niệm | Các khái niệm khác nhau |
| Lý do thay đổi | Thường thay đổi cùng nhau | Thay đổi theo yêu cầu riêng |
| Điều kiện biên | Có cùng cách hiểu | Có thể khác đáng kể |
| Điểm biến đổi | Một số tham số ổn định | Khác biệt làm thay đổi bản chất hành vi |
| Abstraction | Có tên rõ và hợp đồng chung | Dễ dẫn đến nhiều cờ, nhánh và ngoại lệ |

Đừng dùng số dòng trùng lặp làm tiêu chí duy nhất. Một dòng quy tắc nghiệp vụ bị sao chép ở nhiều nơi có thể nguy hiểm hơn một đoạn xử lý dài nhưng độc lập.

## 5. Những dấu hiệu cho thấy đã đến lúc khái quát hóa

Có thể cân nhắc trích xuất khi nhiều điều sau cùng xuất hiện:

1. **Đã có nhiều ví dụ thực tế:** Nhóm đã quan sát đủ trường hợp để hiểu quy tắc chung và ngoại lệ.
2. **Ý nghĩa giống nhau:** Các đoạn mã thực hiện cùng một hành vi nghiệp vụ, không chỉ có cấu trúc cú pháp tương tự.
3. **Điểm biến đổi đã rõ:** Khác biệt có thể diễn đạt bằng một số tham số hoặc chính sách nhỏ, ổn định.
4. **Có cùng lý do thay đổi:** Một thay đổi trong quy tắc chung cần được áp dụng nhất quán cho các trường hợp.
5. **Tên abstraction dễ đặt:** Có thể đặt tên theo khái niệm miền nghiệp vụ mà người đọc hiểu ngay.
6. **Kiểm thử mô tả được hợp đồng:** Các ví dụ hiện có và trường hợp biên có thể xác nhận hành vi chung.
7. **Độ phức tạp giảm:** Sau khi trích xuất, người đọc phải hiểu ít khái niệm và ít nhánh đặc biệt hơn.

Nếu abstraction cần nhiều boolean như `isGold`, `hasCap`, `useNetTotal`, `includeTax` hoặc một chuỗi `if` để phân biệt từng khách hàng, có thể nhóm đang gom các chính sách không cùng hợp đồng. Hãy xem xét giữ các triển khai riêng hoặc dùng các chiến lược có tên rõ ràng.

## 6. Khi nào nên tiếp tục giữ các trường hợp riêng?

Không phải mọi lặp lại đều cần xóa. Giữ các trường hợp riêng có thể tốt hơn khi:

- Mỗi trường hợp có quy tắc riêng và dự kiến sẽ thay đổi độc lập.
- Mã riêng ngắn, dễ đọc và không tạo rủi ro đồng bộ đáng kể.
- Chưa hiểu đủ yêu cầu để xác định điểm biến đổi ổn định.
- Abstraction buộc phải nhận quá nhiều tham số hoặc phụ thuộc vào trạng thái đặc biệt.
- Người đọc hiểu tên cụ thể nhanh hơn tên tổng quát.

Ví dụ, một chính sách giảm giá theo ngưỡng và một chính sách “mua ba tặng một” đều liên quan đến giảm giá, nhưng phép tính và dữ liệu cần thiết khác nhau. Không nên ép cả hai vào một lớp chỉ vì cùng trả về số tiền giảm. Có thể giữ hai chính sách có tên riêng và chỉ chia sẻ một thành phần nhỏ nếu sau này xuất hiện quy tắc thực sự chung, chẳng hạn kiểm tra tổng tiền hợp lệ.

## 7. Chọn hình thức abstraction phù hợp

Khi đã có bằng chứng để khái quát hóa, chọn cấu trúc đơn giản nhất biểu đạt đúng khái niệm.

| Hình thức | Phù hợp khi | Ví dụ |
|---|---|---|
| Hàm dùng chung | Quy tắc chung nhỏ, ít trạng thái và không cần đa hình | Hàm tính phần trăm từ tổng tiền và tỷ lệ. |
| Lớp tham số hóa | Các trường hợp cùng một thuật toán, khác nhau ở dữ liệu cấu hình | `ThresholdPercentageDiscount` nhận ngưỡng và tỷ lệ. |
| Interface/Strategy | Có nhiều thuật toán khác nhau nhưng cùng một hợp đồng gọi | `DiscountPolicy` với các cách tính giảm giá riêng. |
| Composition | Một hành vi được tạo từ các quy tắc nhỏ kết hợp | Chính sách gồm điều kiện đủ tư cách, phép tính và giới hạn mức giảm. |
| Value object | Một giá trị có quy tắc hợp lệ và hành vi riêng | `Percentage`, `Money` hoặc `DiscountThreshold`. |

Không cần dùng inheritance chỉ vì các lớp có chung một vài phương thức. Nếu sự khác nhau nằm ở thuật toán, Strategy có thể phù hợp hơn một lớp cơ sở nhiều hook. Nếu sự khác nhau chỉ là dữ liệu, một lớp tham số hóa thường đơn giản hơn.

## 8. Quy trình khái quát hóa an toàn trong TDD

Có thể thực hiện việc trích xuất theo các bước sau:

1. **Bảo vệ các ví dụ hiện tại:** Viết kiểm thử cho hành vi quan sát được của từng trường hợp, gồm giá trị biên và lỗi quan trọng.
2. **Thêm ví dụ mới:** Khi yêu cầu mới xuất hiện, viết kiểm thử cho nó trước khi thay đổi thiết kế.
3. **So sánh hợp đồng:** Liệt kê phần chung, phần khác và lý do khác biệt. Xác nhận các điều kiện biên, đơn vị dữ liệu và ngoại lệ có cùng ý nghĩa.
4. **Đặt tên khái niệm:** Chọn tên phản ánh quy tắc chung, không phải tên kỹ thuật mơ hồ như `GenericHelper` hoặc `CommonProcessor`.
5. **Trích xuất từng bước:** Di chuyển logic chung vào hàm hoặc lớp mới, đưa điểm biến đổi thành tham số hoặc chiến lược.
6. **Chạy lại kiểm thử:** Giữ nguyên expected; xác nhận tất cả ví dụ cũ và mới vẫn đạt.
7. **Xem lại độ phức tạp:** Kiểm tra abstraction có giảm lặp lại kiến thức và giúp thay đổi dễ hơn không. Nếu nó tạo nhiều cờ, nhánh hoặc lớp trung gian, hãy đơn giản hóa hoặc quay lại các trường hợp riêng.

Trong TDD, các kiểm thử bảo vệ hành vi trong quá trình refactor. Chúng không chứng minh abstraction mới là thiết kế tốt chỉ vì tất cả đều xanh. Sau khi kiểm thử đạt, vẫn cần đọc lại tên, ranh giới, phụ thuộc và cách người gọi sử dụng thành phần chung.

## 9. Các lỗi khái quát hóa thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Tạo framework từ ví dụ đầu tiên | Thiết kế dựa trên giả định và khó thay đổi | Bắt đầu bằng giải pháp cụ thể, thu thập thêm ví dụ. |
| Áp dụng Rule of Three như luật cứng | Trì hoãn trích xuất dù quy tắc chung đã rõ, hoặc trích xuất máy móc ở ví dụ thứ ba | Dùng nó như heuristic; quyết định theo ý nghĩa và rủi ro. |
| Gom mã chỉ vì giống cú pháp | Trộn các khái niệm có lý do thay đổi khác nhau | So sánh quy tắc nghiệp vụ, điều kiện biên và hợp đồng. |
| Tạo lớp tổng quát với nhiều cờ | Người gọi phải biết chi tiết nội bộ và nhiều nhánh khó kiểm tra | Dùng abstraction nhỏ theo một hợp đồng rõ hoặc giữ chiến lược riêng. |
| Thay expected để khớp sau refactor | Có thể che thay đổi hành vi ngoài ý muốn | Giữ expected theo yêu cầu; chỉ đổi khi chính sách nghiệp vụ được cập nhật. |
| Chỉ kiểm thử một cấu hình chung | Bỏ sót sai sót ở các tham số và trường hợp biên khác | Kiểm thử tất cả ví dụ đã dùng để suy ra abstraction. |
| Đo chất lượng bằng số dòng giảm | Mã ngắn hơn nhưng có thể khó hiểu hơn | Đánh giá theo độ rõ, số khái niệm, khả năng thay đổi và rủi ro đồng bộ. |

## 10. Checklist quyết định thời điểm khái quát hóa

Trước khi trích xuất, hãy tự hỏi:

- [ ] Có ít nhất hai hoặc ba ví dụ cụ thể để đối chiếu, hoặc có lý do rõ ràng cần chia sẻ quy tắc sớm hơn.
- [ ] Các ví dụ biểu diễn cùng một khái niệm hoặc cùng một lý do thay đổi.
- [ ] Phần giống nhau là quy tắc nghiệp vụ ổn định, không chỉ là cú pháp giống nhau.
- [ ] Các điểm khác nhau có thể diễn đạt bằng tham số hoặc chiến lược có ý nghĩa.
- [ ] Điều kiện biên, cách làm tròn, lỗi và tiền/hậu điều kiện đã được làm rõ.
- [ ] Có kiểm thử cho từng ví dụ hiện tại và các trường hợp quan trọng.
- [ ] Tên abstraction mô tả đúng khái niệm và giúp người đọc hiểu nhanh hơn.
- [ ] Cấu trúc mới giảm độ phức tạp tổng thể, không tạo thêm nhiều cờ hoặc nhánh đặc biệt.

Nếu chưa thể trả lời các câu hỏi về ý nghĩa hoặc điểm biến đổi, hãy giữ cách triển khai cụ thể và thu thập thêm bằng chứng từ yêu cầu tiếp theo.

## 11. Bài tập thực hành

Một hệ thống có ba chính sách:

- Khách hàng GOLD được giảm 10% khi đơn hàng từ 1.000.000 đồng.
- Khách hàng SILVER được giảm 5% khi đơn hàng từ 2.000.000 đồng.
- Nhân viên được giảm 15% nhưng tối đa 300.000 đồng, không phụ thuộc ngưỡng đơn hàng.

Hãy thực hiện:

1. Viết các ví dụ và kiểm thử cho từng chính sách, bao gồm giá trị ngay dưới và đúng ngưỡng.
2. So sánh điều kiện, cơ sở tính, giới hạn mức giảm và cách làm tròn của ba chính sách.
3. Xác định phần nào có thể dùng chung giữa GOLD và SILVER; giải thích vì sao chính sách nhân viên có thể cần một chiến lược riêng.
4. Tạo abstraction cho GOLD và SILVER nếu các giả định chung được xác nhận. Giữ kiểm thử cũ và chạy lại sau refactor.
5. Đánh giá liệu có nên thêm một abstraction tổng quát cho cả ba chính sách hay không. Nêu chi phí của các tham số và nhánh đặc biệt nếu cố gộp.

Mục tiêu của bài tập là giải thích được quyết định dựa trên bằng chứng từ các ví dụ, không phải đạt một số lượng lớp hoặc mức giảm mã nhất định.

## Kết luận

Hãy bắt đầu bằng các ví dụ cụ thể và để chúng làm lộ ra phần quy tắc thực sự chung. Khi đã hiểu điểm giống, điểm khác, điều kiện biên và lý do thay đổi, nhóm có thể khái quát hóa bằng một abstraction có tên và hợp đồng rõ ràng. Rule of Three và YAGNI giúp trì hoãn quyết định khi bằng chứng còn ít; bộ kiểm thử TDD giữ hành vi ổn định trong lúc trích xuất và cải thiện thiết kế.
