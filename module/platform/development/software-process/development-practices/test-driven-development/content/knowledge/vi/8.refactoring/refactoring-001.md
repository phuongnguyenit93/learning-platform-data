# Phân biệt thay đổi cấu trúc bên trong với bổ sung hoặc sửa hành vi

Trong Test-Driven Development (TDD), bước **Refactor** là lúc cải thiện cách tổ chức mã sau khi hành vi đã được kiểm thử bảo vệ. Một lần refactor thay đổi cấu trúc bên trong để mã dễ đọc, dễ hiểu, dễ kiểm thử và dễ mở rộng hơn, trong khi giữ nguyên hành vi có thể quan sát từ bên ngoài. Bổ sung tính năng hoặc sửa lỗi lại làm thay đổi kết quả mà người dùng hay thành phần gọi nhận được. Phân biệt đúng ba loại thay đổi này giúp nhóm biết khi nào cần viết kiểm thử mới, khi nào cần giữ nguyên bộ kiểm thử hiện tại và cách xem xét một thay đổi an toàn.

Ví dụ, đổi tên biến `x` thành `subtotal`, tách một biểu thức tính phí thành phương thức có tên rõ nghĩa hoặc chuyển một phương thức private sang lớp phù hợp có thể là refactor nếu kết quả và hợp đồng bên ngoài không đổi. Thêm quy tắc miễn phí giao hàng cho đơn hàng từ 500.000 đồng là bổ sung hành vi. Sửa điều kiện đang tính phí sai tại đúng ngưỡng là sửa lỗi hành vi. Những thay đổi này có thể cùng xuất hiện trong một yêu cầu công việc, nhưng cần được nhận diện riêng để kiểm soát rủi ro.

## Hành vi bên ngoài và cấu trúc bên trong

**Hành vi bên ngoài** là những gì người dùng, API client, thành phần gọi hoặc hệ thống tích hợp có thể quan sát và dựa vào. Nó có thể bao gồm:

- Giá trị trả về, trạng thái và ngoại lệ.
- Thay đổi dữ liệu được lưu, giao dịch hoặc tác dụng phụ có ý nghĩa.
- Thông điệp, sự kiện hoặc yêu cầu gửi đến hệ thống khác.
- Quyền truy cập, thứ tự xử lý và các cam kết về tính nhất quán.
- Định dạng API, schema, giao thức hoặc hợp đồng dữ liệu.
- Giới hạn thời gian và hiệu năng nếu chúng là một phần của yêu cầu đã cam kết.

**Cấu trúc bên trong** là cách mã thực hiện hành vi đó: tên biến, cách chia phương thức, lớp, interface, quan hệ phụ thuộc, cách tổ chức điều kiện, thuật toán nội bộ và vị trí đặt trách nhiệm. Refactor cải thiện cấu trúc này mà không cố ý đổi kết quả được cam kết.

| Loại thay đổi | Mục tiêu | Tín hiệu cần có trong kiểm thử |
|---|---|---|
| Refactor | Làm mã rõ ràng hoặc dễ thay đổi hơn. | Các kiểm thử hành vi hiện có tiếp tục đạt; expected và hợp đồng không đổi. |
| Bổ sung hành vi | Hỗ trợ một tình huống hoặc quy tắc mới. | Có kiểm thử mới mô tả hành vi mới, ban đầu thất bại đúng dự kiến. |
| Sửa lỗi | Thay đổi kết quả sai thành kết quả đúng theo yêu cầu. | Có kiểm thử tái hiện lỗi trước khi sửa; sau sửa kiểm thử đạt. |
| Thay đổi hợp đồng | Điều chỉnh API, dữ liệu, giao thức hoặc cam kết với bên gọi. | Có kiểm thử và kế hoạch tương thích cho bên sử dụng hợp đồng. |

Một thay đổi cấu trúc có thể vô tình làm đổi hành vi. Chẳng hạn, khi tách phương thức, lập trình viên có thể đổi thứ tự gọi dịch vụ, thay điều kiện biên hoặc làm thay đổi thời điểm ghi dữ liệu. Vì vậy, “tôi chỉ refactor” là mô tả ý định; cần kiểm thử và xem xét diff để xác nhận kết quả thực tế.

## Vì sao cần phân biệt trong TDD?

Chu trình Red–Green–Refactor phân chia ba loại công việc:

1. **Red:** viết kiểm thử thể hiện hành vi mong muốn và xác nhận nó thất bại vì hành vi chưa có hoặc đang sai.
2. **Green:** thay đổi mã vừa đủ để kiểm thử mới đạt.
3. **Refactor:** cải thiện cấu trúc trong khi giữ các kiểm thử đạt và giữ nguyên hành vi đã xác nhận.

Nếu trộn bổ sung tính năng vào bước refactor, một lần thay đổi có thể vừa thêm quy tắc mới vừa đổi cấu trúc. Khi kiểm thử thất bại, khó xác định nguyên nhân nằm ở hành vi mới hay ở việc tổ chức lại mã. Nếu gọi một sửa lỗi là refactor, nhóm có thể bỏ qua kiểm thử tái hiện lỗi và vô tình thay đổi các trường hợp khác.

Tách các mục tiêu giúp phản hồi có ý nghĩa hơn. Kiểm thử mới trước tiên chứng minh hành vi cần thêm hoặc sửa. Khi bộ kiểm thử đã đạt, refactor từng bước nhỏ và chạy lại kiểm thử để biết cấu trúc mới vẫn bảo toàn hành vi.

## Ví dụ: tính tổng hóa đơn

Giả sử một ứng dụng có quy tắc:

- Tổng trước giảm giá là tổng `đơn giá × số lượng` của tất cả dòng hàng.
- Thành viên được giảm 10% khi subtotal từ 200.000 đồng trở lên.
- Khách không phải thành viên không được giảm.

Một triển khai ban đầu có thể viết tất cả trong một phương thức:

```java
import java.util.List;

record LineItem(int unitPrice, int quantity) {}

final class InvoiceCalculator {
    int total(List<LineItem> items, boolean member) {
        int subtotal = 0;
        for (LineItem item : items) {
            subtotal += item.unitPrice() * item.quantity();
        }

        if (member && subtotal >= 200_000) {
            return subtotal - subtotal / 10;
        }
        return subtotal;
    }
}
```

Trước khi refactor, cần có kiểm thử thể hiện hành vi quan trọng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class InvoiceCalculatorTest {
    private final InvoiceCalculator calculator = new InvoiceCalculator();

    @Test
    void appliesMemberDiscountAtMinimumSubtotal() {
        List<LineItem> items = List.of(new LineItem(100_000, 2));

        assertEquals(180_000, calculator.total(items, true));
    }

    @Test
    void doesNotDiscountNonMember() {
        List<LineItem> items = List.of(new LineItem(100_000, 2));

        assertEquals(200_000, calculator.total(items, false));
    }

    @Test
    void doesNotDiscountMemberBelowMinimumSubtotal() {
        List<LineItem> items = List.of(new LineItem(199_999, 1));

        assertEquals(199_999, calculator.total(items, true));
    }
}
```

Giả sử cả ba kiểm thử đều đạt. Bây giờ mục tiêu là làm phương thức dễ đọc hơn, không thay đổi quy tắc tính tiền. Ta có thể tách phần tính subtotal và phần áp dụng giảm giá thành các phương thức có tên thể hiện ý nghĩa:

```java
import java.util.List;

record LineItem(int unitPrice, int quantity) {}

final class InvoiceCalculator {
    int total(List<LineItem> items, boolean member) {
        int subtotal = subtotalOf(items);
        return applyMemberDiscount(subtotal, member);
    }

    private int subtotalOf(List<LineItem> items) {
        int subtotal = 0;
        for (LineItem item : items) {
            subtotal += item.unitPrice() * item.quantity();
        }
        return subtotal;
    }

    private int applyMemberDiscount(int subtotal, boolean member) {
        if (member && subtotal >= 200_000) {
            return subtotal - subtotal / 10;
        }
        return subtotal;
    }
}
```

Đây là refactor vì các đầu vào trong phạm vi đã kiểm tra vẫn tạo ra cùng kết quả, còn cấu trúc nội bộ dễ đọc hơn. Ta không thay expected, không thêm điều kiện giảm giá mới và không thay hợp đồng của `total`. Chạy lại toàn bộ `InvoiceCalculatorTest` sau khi tách phương thức. Nếu một kiểm thử thất bại, hãy xem lại thay đổi cấu trúc trước khi tiếp tục.

### Khi nào cùng khu vực mã là sửa lỗi hoặc thêm tính năng?

Giả sử yêu cầu mới quy định thành viên được giảm tối đa 30.000 đồng. Đây là hành vi mới vì một số đầu vào trước đây tạo ra kết quả khác. Hãy thêm kiểm thử mô tả giới hạn giảm giá và xác nhận Red trước khi triển khai:

```java
@Test
void capsMemberDiscountAtThirtyThousand() {
    List<LineItem> items = List.of(new LineItem(500_000, 1));

    assertEquals(470_000, calculator.total(items, true));
}
```

Sau đó thay đổi logic theo quy tắc mới, ví dụ tính `Math.min(subtotal / 10, 30_000)`. Đây là bổ sung hành vi. Nó không nên được ghi nhận là refactor vì kết quả đầu ra của một số trường hợp đã thay đổi.

Ngược lại, nếu yêu cầu ban đầu đã quy định mức giảm tối đa 30.000 đồng nhưng mã hiện tại giảm 50.000 đồng cho đơn hàng 500.000 đồng, việc sửa kết quả là sửa lỗi. Cần viết kiểm thử tái hiện kết quả sai, xác nhận kiểm thử thất bại, rồi sửa mã. Sau đó mới refactor nếu cấu trúc còn cần cải thiện.

## Những thay đổi thường là refactor

Các thao tác sau thường được xem là refactor khi chúng giữ nguyên hợp đồng và kết quả quan sát được:

- Đổi tên biến, phương thức hoặc lớp để diễn đạt ý nghĩa rõ hơn.
- Trích xuất biểu thức hoặc đoạn mã thành phương thức có trách nhiệm cụ thể (*Extract Method*).
- Gộp các đoạn mã trùng lặp thành một hàm dùng chung (*Extract/Consolidate Duplicate Code*).
- Chia một lớp có quá nhiều trách nhiệm thành các lớp nhỏ hơn.
- Chuyển phương thức hoặc trường đến lớp sở hữu dữ liệu/trách nhiệm phù hợp (*Move Method/Field*).
- Thay số hoặc chuỗi cố định bằng hằng số có tên.
- Thay biểu thức điều kiện lồng nhau bằng guard clause hoặc cấu trúc rõ nghĩa hơn.
- Đóng gói trường dữ liệu và kiểm soát quyền truy cập nội bộ.
- Thay cách triển khai collection hoặc thuật toán khi đầu ra và đặc tính được cam kết không đổi.
- Đưa phụ thuộc vào qua constructor hoặc interface để dễ kiểm soát trong kiểm thử, miễn là hành vi bên ngoài giữ nguyên.

Không phải cứ đổi tên hay tách lớp là an toàn. Ví dụ, chuyển một phương thức sang lớp khác có thể làm thay đổi thời điểm gọi, transaction hoặc quyền truy cập nếu phụ thuộc và phạm vi giao dịch được cấu hình khác. Cần xem xét tác động của thao tác cụ thể trong kiến trúc thực tế.

## Những thay đổi thường làm đổi hành vi

Các tình huống sau thường là bổ sung tính năng, sửa lỗi hoặc thay đổi hợp đồng:

- Thêm nhánh điều kiện cho một loại đầu vào mới.
- Thay ngưỡng, công thức, cách làm tròn hoặc quy tắc nghiệp vụ.
- Thay đổi loại ngoại lệ, mã trạng thái, thông điệp hoặc định dạng API mà bên gọi có thể quan sát.
- Thay đổi thứ tự gửi sự kiện, ghi dữ liệu hoặc gọi dịch vụ khi thứ tự đó có ý nghĩa.
- Thay đổi quyền truy cập hoặc quy tắc xác thực.
- Thêm, bỏ hoặc thay đổi tác dụng phụ như gửi email, tạo hóa đơn hay cập nhật tồn kho.
- Thay đổi cách xử lý dữ liệu không tồn tại, timeout hoặc lỗi phụ thuộc.
- Thay đổi schema, cấu trúc sự kiện hoặc định dạng lưu trữ mà thành phần khác sử dụng.
- Thay đổi hiệu năng khi thời gian đáp ứng hoặc mức tài nguyên là cam kết được yêu cầu.

Một số thay đổi có thể được coi là nội bộ ở một hệ thống nhưng lại là thay đổi hợp đồng ở hệ thống khác. Ví dụ, đổi tên một trường private thường không ảnh hưởng bên gọi; đổi tên trường JSON trong API công khai có thể phá vỡ client. Cần xác định ranh giới quan sát theo người sử dụng thực tế của thành phần.

## Quy trình refactor an toàn trong TDD

1. **Xác định hành vi cần giữ.** Đọc yêu cầu và các kiểm thử liên quan. Biết rõ đầu vào, kết quả, ngoại lệ và tác dụng phụ nào thuộc hợp đồng.
2. **Đảm bảo có bộ kiểm thử bảo vệ.** Chạy kiểm thử liên quan trước khi sửa. Nếu có hành vi quan trọng chưa được kiểm thử, bổ sung kiểm thử trước khi refactor hoặc ghi nhận giới hạn bằng chứng.
3. **Chọn một thay đổi cấu trúc nhỏ.** Ví dụ đổi tên một phương thức, trích xuất một hàm hoặc chuyển một trách nhiệm. Mỗi lần chỉ thay đổi một ý tưởng chính.
4. **Thực hiện refactor mà không đổi oracle.** Không sửa expected để phù hợp với kết quả mới. Giữ nguyên dữ liệu và assertion đang bảo vệ hành vi.
5. **Chạy lại kiểm thử nhanh.** Nếu kiểm thử thất bại, đọc expected/actual và stack trace, rồi khôi phục hoặc sửa thay đổi cấu trúc.
6. **Xem xét diff.** Kiểm tra xem thay đổi có vô tình sửa điều kiện, thay đổi thứ tự tác dụng phụ, đổi API hoặc thêm hành vi hay không.
7. **Lặp lại với bước tiếp theo.** Khi bộ kiểm thử đạt và diff đúng mục tiêu, tiếp tục refactor từng phần nhỏ.
8. **Chạy kiểm thử rộng hơn.** Trước khi hoàn tất, chạy các kiểm thử tích hợp hoặc đầu cuối liên quan đến ranh giới bị ảnh hưởng.

```mermaid
flowchart TD
    A[Kiểm thử hành vi đang đạt] --> B[Chọn một cải tiến cấu trúc nhỏ]
    B --> C[Refactor mã]
    C --> D[Chạy lại kiểm thử]
    D --> E{Hành vi còn giữ nguyên?}
    E -->|Có| F[Xem xét diff và tiếp tục]
    F --> B
    E -->|Không| G[Điều tra hoặc hoàn tác thay đổi cấu trúc]
    G --> C
    F --> H[Chạy kiểm thử tích hợp liên quan]
```

Trong một số trường hợp, kiểm thử có thể chưa bao phủ đầy đủ hành vi. Khi đó, bộ kiểm thử xanh chỉ là bằng chứng trong phạm vi đã kiểm tra, không phải chứng minh toán học rằng mọi hành vi đều giữ nguyên. Cần kết hợp review, kiểm thử đặc tả, kiểm thử tích hợp và hiểu biết về hợp đồng để đánh giá rủi ro.

## Refactor mã kiểm thử cũng cần giữ ý nghĩa

Mã kiểm thử cũng có thể được tái cấu trúc để dễ đọc và giảm lặp. Có thể trích xuất fixture, tạo builder cho dữ liệu phức tạp, đổi tên test method hoặc gom các giá trị dùng chung. Tuy nhiên, refactor test phải giữ nguyên điều kiện được kiểm tra và sức mạnh của assertion.

Ví dụ, đoạn kiểm thử lặp dữ liệu có thể được làm rõ bằng một hàm tạo fixture:

```java
private List<LineItem> orderAtMinimum() {
    return List.of(new LineItem(100_000, 2));
}

@Test
void appliesMemberDiscountAtMinimumSubtotal() {
    assertEquals(180_000, calculator.total(orderAtMinimum(), true));
}
```

Việc trích xuất `orderAtMinimum()` là refactor test nếu nó tạo đúng dữ liệu cũ và assertion vẫn kiểm tra đúng kết quả cũ. Nếu trong quá trình này đổi expected từ `180_000` thành `200_000`, hoặc xóa assertion về giảm giá, ta đã thay đổi nội dung kiểm tra. Điều đó cần lý do nghiệp vụ riêng và không nên được gộp vào một lần dọn dẹp test.

Tránh tạo quá nhiều helper khiến người đọc phải nhảy qua nhiều lớp trừu tượng mới biết dữ liệu kiểm thử là gì. Fixture nên giúp ý định rõ hơn, không che giấu điều kiện quan trọng. Một test tốt cho biết bối cảnh, hành động và kết quả mong đợi một cách dễ đọc.

## Khi chưa có kiểm thử đủ tin cậy

Mã cũ có thể chưa có bộ kiểm thử tốt. Trước khi refactor, hãy tạo **characterization tests** (kiểm thử ghi nhận hành vi hiện tại) tại ranh giới cần thay đổi. Các kiểm thử này ghi lại kết quả thực tế của một số đầu vào đã chọn để giúp phát hiện thay đổi ngoài ý muốn.

Tuy nhiên, characterization test không tự khẳng định hành vi hiện tại là đúng theo yêu cầu. Nếu phát hiện mã đang sai, hãy phân biệt rõ:

- Hành vi hiện tại cần được giữ trong quá trình refactor.
- Hành vi hiện tại là lỗi cần sửa theo yêu cầu.
- Hành vi chưa rõ cần được chủ sở hữu nghiệp vụ xác nhận.

Nếu vừa cần refactor vừa cần sửa lỗi, có thể chia thành các bước riêng: trước tiên ghi nhận và bảo vệ phần hành vi cần giữ; tiếp theo viết kiểm thử mới thể hiện kết quả đúng; sửa lỗi cho kiểm thử đạt; cuối cùng refactor cấu trúc nếu cần. Cách chia này giúp lịch sử thay đổi và kết quả kiểm thử dễ hiểu hơn.

Với thay đổi lớn, có thể dùng kỹ thuật *Branch by Abstraction*: tạo một ranh giới trừu tượng ổn định, chuyển dần các thành phần sang cách triển khai mới và giữ các kiểm thử hợp đồng để xác nhận hành vi. Đây là kỹ thuật chuyển đổi kiến trúc theo từng bước; mỗi bước cần giữ hợp đồng đã cam kết.

## Kiểm thử nào giúp bảo vệ refactor?

Không có một loại kiểm thử duy nhất đủ cho mọi thay đổi. Chọn kiểm thử dựa trên ranh giới và rủi ro:

| Loại kiểm thử | Vai trò khi refactor |
|---|---|
| Unit test | Bảo vệ quy tắc và kết quả của một thành phần khi tổ chức lại phương thức/lớp. |
| Integration test | Phát hiện thay đổi ở truy vấn, transaction, serialization, cấu hình hoặc hợp đồng giữa thành phần. |
| Contract test | Xác nhận API hoặc giao thức mà thành phần khác dựa vào vẫn tuân thủ hợp đồng. |
| Acceptance/end-to-end test | Xác nhận các luồng nghiệp vụ quan trọng vẫn hoạt động từ góc nhìn người dùng. |
| Characterization test | Ghi lại hành vi hiện tại của mã cũ khi chưa có đặc tả hoặc bộ kiểm thử đầy đủ. |
| Performance test/benchmark | Theo dõi thời gian và tài nguyên nếu hiệu năng là yêu cầu cần giữ. |

Ví dụ, tách một hàm tính toán thuần thường được bảo vệ tốt bằng unit test. Di chuyển mã truy vấn sang repository mới cần thêm integration test để xác nhận SQL, mapping và transaction. Đổi cấu trúc một API công khai có thể cần contract test với client hoặc consumer. Chọn đúng cấp kiểm thử giúp tránh cả hai thái cực: kiểm thử đơn vị quá cô lập không kiểm tra ranh giới thật, hoặc chạy toàn bộ luồng đầu cuối cho mọi chỉnh sửa nhỏ.

## Những dấu hiệu một lần refactor đã vô tình đổi hành vi

Hãy xem xét kỹ nếu diff có một trong các dấu hiệu sau:

- Giá trị expected hoặc dữ liệu đầu vào của kiểm thử bị thay đổi mà không có lý do riêng.
- Điều kiện `>`, `>=`, `<` hoặc `<=` thay đổi.
- Thứ tự gọi phương thức có tác dụng phụ thay đổi.
- Một ngoại lệ bị bắt rồi bỏ qua, đổi loại hoặc chuyển thành kết quả rỗng.
- Một lời gọi dịch vụ hoặc thao tác ghi được thêm, bỏ hoặc chuyển vị trí.
- Phạm vi transaction, khóa hoặc xử lý đồng thời thay đổi.
- Tên trường, kiểu dữ liệu hoặc định dạng trao đổi thay đổi ở ranh giới công khai.
- Kiểm thử bị xóa, vô hiệu hóa hoặc giảm assertion trong cùng thay đổi.
- Kết quả kiểm thử chỉ đạt khi bỏ qua một nhóm test trước đó.

Những dấu hiệu này không tự động chứng minh có lỗi, nhưng cho thấy thay đổi có thể vượt khỏi phạm vi cấu trúc. Cần giải thích rõ tác động và bổ sung kiểm thử nếu hành vi thực sự thay đổi.

## Những sai lầm thường gặp

- **Gọi mọi thay đổi là refactor:** thêm quy tắc hoặc sửa kết quả sai là thay đổi hành vi. Ghi đúng loại thay đổi để có kiểm thử tương ứng.
- **Vừa refactor vừa thêm tính năng lớn:** khi lỗi xuất hiện, khó tách nguyên nhân. Chia thành các bước nhỏ có mục tiêu rõ.
- **Sửa expected để bộ kiểm thử xanh:** expected chỉ đổi khi hợp đồng thay đổi và được xác nhận. Refactor giữ nguyên expected.
- **Refactor khi bộ kiểm thử đang đỏ:** không có đường cơ sở ổn định để biết thay đổi cấu trúc gây lỗi hay lỗi đã tồn tại. Xác định nguyên nhân của trạng thái đỏ trước.
- **Tin rằng kiểm thử xanh chứng minh mọi thứ:** kiểm thử chỉ bao phủ những hành vi được mô tả. Xem xét khoảng trống và ranh giới bị ảnh hưởng.
- **Chỉ nhìn vào mã mà bỏ qua tác dụng phụ:** thứ tự gửi sự kiện, ghi dữ liệu, transaction hoặc gọi API có thể là hành vi công khai.
- **Tách lớp quá mức:** nhiều lớp nhỏ nhưng trách nhiệm không rõ có thể làm mã khó theo dõi hơn. Refactor nên cải thiện khả năng hiểu và thay đổi.
- **Xóa kiểm thử trùng mà không xem xét ý nghĩa:** hai kiểm thử trông giống nhau có thể bảo vệ hai điều kiện khác nhau. Xác định hành vi trước khi gộp.
- **Không kiểm tra hợp đồng tích hợp:** unit test đạt không chứng minh adapter, API hoặc schema vẫn tương thích. Chạy kiểm thử phù hợp với ranh giới.

## Checklist phân loại một thay đổi

Trước khi bắt đầu, hãy tự hỏi:

- [ ] Thay đổi này có làm đầu vào hợp lệ nào tạo ra kết quả khác trước không?
- [ ] Nó có thay đổi ngoại lệ, trạng thái, tác dụng phụ, định dạng hoặc thứ tự xử lý mà bên khác quan sát được không?
- [ ] Nếu có, đây là hành vi mới, sửa lỗi hay thay đổi hợp đồng đã được xác nhận?
- [ ] Nếu mục tiêu chỉ là refactor, các kiểm thử hành vi hiện tại có đang đạt làm đường cơ sở không?
- [ ] Tôi có thể mô tả cải tiến cấu trúc trong một câu mà không nhắc đến kết quả nghiệp vụ mới không?
- [ ] Diff có giữ nguyên expected, dữ liệu và assertion của kiểm thử hành vi không?
- [ ] Tôi đã chạy lại kiểm thử đơn vị và các kiểm thử tích hợp liên quan chưa?
- [ ] Nếu bộ kiểm thử chưa đủ, tôi đã ghi rõ giới hạn bằng chứng hoặc bổ sung characterization test chưa?

Phân biệt refactor với bổ sung hoặc sửa hành vi giúp chu trình TDD giữ được nhịp rõ ràng: kiểm thử định nghĩa thay đổi hành vi, mã tối thiểu làm kiểm thử đạt, và refactor cải thiện cấu trúc với sự bảo vệ của các kiểm thử hiện có. Khi mỗi thay đổi có mục tiêu riêng, nhóm dễ đọc diff, điều tra lỗi và cải tiến thiết kế mà vẫn giữ được những cam kết phần mềm đang cung cấp.
