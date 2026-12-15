# Kiểm thử một thành phần riêng lẻ hoặc cùng các đối tượng cộng tác

Trong Test-Driven Development (TDD), test không chỉ xác minh mã có trả về một giá trị đúng hay không. Test còn xác định ranh giới mà nhóm muốn bảo vệ: một đối tượng riêng lẻ, một nhóm đối tượng cộng tác hay một luồng đi qua hạ tầng bên ngoài. Cùng một hành vi có thể được kiểm tra theo nhiều cách, tùy vào mức độ cô lập phụ thuộc và loại rủi ro cần phát hiện.

Hai phong cách thường gặp trong kiểm thử đơn vị là **kiểm thử cô lập (solitary unit testing)** và **kiểm thử cộng tác (sociable unit testing)**:

- Kiểm thử cô lập thay thế các cộng tác viên của thành phần đang xét bằng test double. Test tập trung vào cách riêng thành phần đó xử lý đầu vào, kết quả từ phụ thuộc và tương tác cần thiết.
- Kiểm thử cộng tác dùng các đối tượng thật trong phạm vi nhỏ để xác minh hành vi hình thành khi chúng phối hợp. Test thường giữ lại các đối tượng nghiệp vụ đơn giản, thuần và xác định, đồng thời thay thế những phụ thuộc bên ngoài có tác động phụ.

Không có một phong cách phù hợp cho mọi test. Cần chọn ranh giới sao cho test phản ánh đúng hành vi, chạy ổn định, dễ chẩn đoán và không khóa chặt vào chi tiết triển khai. Bài học này giải thích hai phong cách, minh họa bằng Java và JUnit 5, rồi đưa ra cách kết hợp chúng trong TDD.

## 1. Hiểu ranh giới của một đơn vị kiểm thử

“Đơn vị” trong unit test không nhất thiết chỉ là một phương thức hoặc một lớp. Đó có thể là một đối tượng cùng những đối tượng cộng tác trực tiếp với nó trong bộ nhớ. Điều quan trọng là phạm vi được chọn có mục tiêu rõ và không kéo theo hạ tầng ngoài ngoài ý muốn.

Ví dụ, **OrderTotalCalculator** tính tổng tiền đơn hàng bằng cách phối hợp với:

- **DiscountPolicy** để tính giảm giá.
- **TaxPolicy** để tính thuế.

Sơ đồ cộng tác:

~~~text
             Cart
               |
               v
      OrderTotalCalculator
          /          \
         v            v
  DiscountPolicy   TaxPolicy
         \            /
          \          /
           v        v
           Tổng tiền
~~~

Với phong cách cô lập, test thay **DiscountPolicy** và **TaxPolicy** bằng stub hoặc mock để chỉ tập trung vào cách calculator điều phối chúng.

Với phong cách cộng tác, test dùng các cài đặt thật của hai policy để kiểm tra kết quả hình thành từ quy tắc giảm giá, quy tắc thuế và calculator khi chạy cùng nhau.

Cả hai cách đều có thể là unit test. Nếu test cần khởi chạy PostgreSQL, gọi HTTP qua mạng hoặc gửi message đến broker thật, test đã đi qua một ranh giới hạ tầng và thường được xếp vào kiểm thử tích hợp.

## 2. Kiểm thử cô lập: kiểm tra một thành phần riêng lẻ

Trong solitary unit testing, các cộng tác viên của đối tượng đang kiểm tra được thay bằng test double. Mục tiêu là xác minh thành phần đó xử lý đúng dữ liệu và tương tác với phụ thuộc theo hợp đồng đã định.

Ví dụ, **OrderTotalCalculator** phải:

1. Tính subtotal từ các mặt hàng.
2. Gửi subtotal và trạng thái thành viên đến **DiscountPolicy**.
3. Trừ khoản giảm giá khỏi subtotal.
4. Gửi số tiền sau giảm giá đến **TaxPolicy**.
5. Cộng thuế để tạo tổng tiền cuối cùng.

Ta có thể dùng Mockito để kiểm soát kết quả trả về của hai policy:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderTotalCalculatorSolitaryTest {
    @Mock
    private DiscountPolicy discounts;

    @Mock
    private TaxPolicy taxes;

    private OrderTotalCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new OrderTotalCalculator(discounts, taxes);
    }

    @Test
    void appliesDiscountBeforeCalculatingTax() {
        Cart cart = new Cart(
            List.of(new LineItem("P-1", 2, 10_000L)),
            true
        );
        when(discounts.discountFor(20_000L, true)).thenReturn(2_000L);
        when(taxes.taxFor(18_000L)).thenReturn(1_800L);

        long total = calculator.totalFor(cart);

        assertEquals(19_800L, total);
        verify(discounts).discountFor(20_000L, true);
        verify(taxes).taxFor(18_000L);
    }
}
~~~

Các kiểu **Cart**, **LineItem**, **DiscountPolicy**, **TaxPolicy** và constructor của **OrderTotalCalculator** là mô hình minh họa. Test cần import các kiểu dữ liệu tương ứng của dự án. Các import tĩnh không dùng trong đoạn mã có thể bỏ khi áp dụng.

Ở đây hai policy được thay bằng mock. Test chủ động quy định:

- Subtotal là 20.000 đồng.
- Policy giảm giá trả về 2.000 đồng.
- Tax policy nhận 18.000 đồng và trả về 1.800 đồng.
- Tổng tiền phải là 19.800 đồng.

Test cũng xác minh calculator gửi đúng dữ liệu đến từng policy. Nó tập trung vào trách nhiệm điều phối của **OrderTotalCalculator**, không kiểm tra công thức bên trong các policy.

### Điểm mạnh của kiểm thử cô lập

- **Khoanh vùng lỗi:** nếu test thất bại, nguyên nhân thường nằm trong thành phần đang xét hoặc cách nó sử dụng cộng tác viên.
- **Kiểm soát kịch bản:** dễ tạo phản hồi hiếm như timeout, từ chối thanh toán hoặc dữ liệu lỗi.
- **Phản hồi nhanh:** không cần khởi chạy hệ thống bên ngoài.
- **Xác minh tương tác:** có thể kiểm tra thành phần gửi đúng tham số hoặc không gọi một phụ thuộc khi điều kiện không hợp lệ.
- **Kiểm tra nhánh lỗi:** dễ buộc phụ thuộc trả về lỗi để xác minh cách thành phần xử lý.

### Giới hạn của kiểm thử cô lập

Test có thể phụ thuộc vào cách thành phần phối hợp với các đối tượng khác. Nếu đổi cấu trúc nội bộ, tên phương thức hoặc thứ tự gọi mà không đổi hành vi quan sát được, test vẫn có thể thất bại. Đây là dấu hiệu test đang kiểm tra chi tiết triển khai quá mức.

Mock cũng chỉ phản ánh hành vi do test thiết lập. Nếu **DiscountPolicy** thật có lỗi tính toán, test cô lập ở trên không phát hiện lỗi đó vì policy đã được thay thế. Cần có test riêng cho policy hoặc test cộng tác dùng implementation thật.

## 3. Kiểm thử cộng tác: kiểm tra một nhóm đối tượng thật

Trong sociable unit testing, test giữ lại các cộng tác viên thật khi chúng rẻ, xác định và chạy trong bộ nhớ. Thay vì mô phỏng phản hồi của từng đối tượng, test xác minh kết quả của cả nhóm nhỏ khi các quy tắc phối hợp.

Ví dụ, hai policy có implementation đơn giản:

~~~java
interface DiscountPolicy {
    long discountFor(long subtotal, boolean member);
}

final class MemberDiscountPolicy implements DiscountPolicy {
    private final int memberDiscountPercent;

    MemberDiscountPolicy(int memberDiscountPercent) {
        this.memberDiscountPercent = memberDiscountPercent;
    }

    @Override
    public long discountFor(long subtotal, boolean member) {
        if (!member) {
            return 0L;
        }
        return subtotal * memberDiscountPercent / 100;
    }
}

interface TaxPolicy {
    long taxFor(long taxableAmount);
}

final class PercentageTaxPolicy implements TaxPolicy {
    private final int taxPercent;

    PercentageTaxPolicy(int taxPercent) {
        this.taxPercent = taxPercent;
    }

    @Override
    public long taxFor(long taxableAmount) {
        return taxableAmount * taxPercent / 100;
    }
}
~~~

Test cộng tác dùng các policy thật:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorSociableTest {
    @Test
    void calculatesTotalUsingRealDiscountAndTaxPolicies() {
        DiscountPolicy discounts = new MemberDiscountPolicy(10);
        TaxPolicy taxes = new PercentageTaxPolicy(10);
        OrderTotalCalculator calculator =
            new OrderTotalCalculator(discounts, taxes);
        Cart cart = new Cart(
            List.of(new LineItem("P-1", 2, 10_000L)),
            true
        );

        long total = calculator.totalFor(cart);

        assertEquals(19_800L, total);
    }
}
~~~

Với dữ liệu trên, phép tính diễn ra như sau:

| Bước | Phép tính | Kết quả |
|---|---|---:|
| Subtotal | 2 × 10.000 | 20.000 |
| Giảm giá thành viên | 10% × 20.000 | 2.000 |
| Tiền chịu thuế | 20.000 − 2.000 | 18.000 |
| Thuế | 10% × 18.000 | 1.800 |
| Tổng tiền | 18.000 + 1.800 | 19.800 |

Test này kiểm tra calculator cùng hai policy thật. Nếu công thức giảm giá, công thức thuế hoặc cách calculator phối hợp chúng bị sai, kết quả cuối có thể thất bại. Người đọc cũng thấy được một quy tắc nghiệp vụ hoàn chỉnh hơn.

### Điểm mạnh của kiểm thử cộng tác

- **Kiểm tra hành vi thực:** các đối tượng thật phối hợp theo implementation hiện tại.
- **Ít gắn với lời gọi nội bộ:** test thường xác minh kết quả thay vì số lần gọi từng phương thức.
- **Phát hiện lỗi ở ranh giới đối tượng:** có thể tìm ra lỗi truyền dữ liệu hoặc phối hợp giữa các lớp trong cùng nhóm.
- **Dễ đọc theo nghiệp vụ:** test thể hiện cách các quy tắc cùng tạo ra kết quả.
- **Ít phải bảo trì mock:** không cần cấu hình và xác minh từng cộng tác viên thuần.

### Giới hạn của kiểm thử cộng tác

Khi nhiều implementation thật tham gia, test thất bại có thể xuất phát từ bất kỳ đối tượng nào trong nhóm. Phạm vi rộng hơn nên việc khoanh vùng nguyên nhân đôi khi mất thời gian hơn.

Nếu nhóm đối tượng quá lớn, test có thể trở nên chậm, khó chuẩn bị và phụ thuộc vào nhiều trạng thái. Khi test bắt đầu cần cơ sở dữ liệu, mạng hoặc dịch vụ ngoài, hãy xem xét tách phần đó thành kiểm thử tích hợp.

## 4. So sánh hai phong cách

| Tiêu chí | Cô lập (solitary) | Cộng tác (sociable) |
|---|---|---|
| Phạm vi | Một thành phần cùng test double cho cộng tác viên | Một thành phần và một nhóm cộng tác viên thật |
| Phụ thuộc | Thường được thay bằng stub, fake hoặc mock | Giữ các đối tượng thật trong phạm vi nhỏ |
| Assertion phổ biến | Kết quả và tương tác quan trọng | Kết quả hoặc trạng thái quan sát được |
| Tốc độ | Thường rất nhanh | Cũng có thể nhanh nếu các đối tượng thuần và trong bộ nhớ |
| Khoanh vùng lỗi | Thường dễ hơn | Có thể cần kiểm tra nhiều đối tượng hơn |
| Rủi ro chính | Mock quá mức, test gắn với chi tiết triển khai | Phạm vi phình to, khó tìm nguyên nhân |
| Phù hợp | Phụ thuộc có tác động phụ hoặc khó kiểm soát | Logic nghiệp vụ thuần, cộng tác viên đơn giản và xác định |

Hai phong cách không phải hai trường phái loại trừ nhau. Một dự án có thể dùng kiểm thử cộng tác cho các đối tượng nghiệp vụ và kiểm thử cô lập ở ranh giới với hệ thống ngoài.

## 5. Phân biệt kiểm thử cộng tác với kiểm thử tích hợp

Kiểm thử cộng tác thường giữ các đối tượng thật cùng chạy trong một tiến trình và bộ nhớ. Chúng có thể gọi nhau trực tiếp mà không cần khởi động hạ tầng bên ngoài.

Kiểm thử tích hợp xác minh các thành phần làm việc qua một ranh giới kỹ thuật thực, chẳng hạn:

- Repository với PostgreSQL.
- Ứng dụng với message broker.
- HTTP client với server kiểm thử.
- Adapter với thư viện hoặc dịch vụ có cấu hình thực.

Ví dụ, **OrderTotalCalculator** dùng **MemberDiscountPolicy** và **PercentageTaxPolicy** thật vẫn có thể là một sociable unit test. Nếu test khởi chạy PostgreSQL để đọc giá hoặc ghi đơn, phần kiểm tra đó đã trở thành kiểm thử tích hợp.

| Đặc điểm | Cộng tác trong bộ nhớ | Tích hợp |
|---|---|---|
| Đối tượng cộng tác | Implementation thật trong tiến trình | Có thể gồm nhiều tiến trình hoặc hạ tầng |
| Giao tiếp | Gọi phương thức hoặc chia sẻ đối tượng | SQL, HTTP, message, file hoặc giao thức |
| Mục tiêu | Xác minh các quy tắc phối hợp trong nhóm nhỏ | Xác minh kết nối và hợp đồng kỹ thuật |
| Môi trường | Thường nhẹ và nhanh | Cần môi trường hoặc tài nguyên tương ứng |

Tên gọi và ranh giới cụ thể có thể khác giữa các nhóm. Hãy mô tả rõ test đang xác minh điều gì và phụ thuộc nào là thật để người đọc hiểu đúng mức độ bảo vệ mà test cung cấp.

## 6. Kết hợp hai phong cách trong cùng một hệ thống

Một test không cần chọn tuyệt đối giữa tất cả phụ thuộc thật và tất cả phụ thuộc giả. Có thể giữ các quy tắc nghiệp vụ thật trong khi thay thế cổng bên ngoài.

Ví dụ, một **CheckoutService** có thể:

- Dùng calculator và các policy giảm giá, thuế thật.
- Dùng fake repository trong bộ nhớ để kiểm tra trạng thái đơn.
- Dùng stub cho cổng thanh toán để mô phỏng chấp thuận hoặc từ chối.

Đây là cách kết hợp: phần logic nghiệp vụ cộng tác thật, ranh giới thanh toán được kiểm soát bằng test double. Cách này cho phép kiểm tra luồng có ý nghĩa mà không tạo giao dịch thật.

Một bảng lựa chọn đơn giản:

| Phụ thuộc | Cách thường chọn | Lý do |
|---|---|---|
| Value object và policy thuần | Đối tượng thật | Rẻ, xác định, dễ tạo |
| Hàm tính toán hoặc bộ quy tắc nhỏ | Đối tượng thật | Muốn kiểm tra hành vi thực |
| Đồng hồ hệ thống | Clock cố định hoặc clock giả | Kết quả phụ thuộc thời gian |
| Cổng thanh toán | Stub hoặc mock | Tránh giao dịch thật và kiểm soát phản hồi |
| Repository cần trạng thái đơn giản | Fake trong bộ nhớ | Cần đọc lại dữ liệu đã thay đổi |
| Cơ sở dữ liệu cần xác minh SQL/transaction | Cơ sở dữ liệu thật trong test tích hợp | Fake không chứng minh hành vi của hệ quản trị |
| Message broker hoặc dịch vụ ngoài | Test double ở unit test; môi trường thật ở integration test | Tách logic khỏi khả năng kết nối hạ tầng |

## 7. Chọn phong cách theo câu hỏi cần trả lời

Trước khi viết test, hãy hỏi test đang cần chứng minh điều gì:

**Nếu câu hỏi là “thành phần này có gọi phụ thuộc đúng cách không?”** Kiểm thử cô lập thường phù hợp. Dùng stub để quy định phản hồi và mock để xác minh đối số hoặc tương tác thuộc hợp đồng.

**Nếu câu hỏi là “các quy tắc này có phối hợp để tạo kết quả đúng không?”** Kiểm thử cộng tác thường phù hợp. Dùng các đối tượng thật trong bộ nhớ để test hành vi hình thành từ sự phối hợp.

**Nếu câu hỏi là “ứng dụng có kết nối đúng với cơ sở dữ liệu hoặc dịch vụ thật không?”** Cần kiểm thử tích hợp ở ranh giới đó. Test double không thể chứng minh hệ thống thật được cấu hình và giao tiếp đúng.

Các tiêu chí bổ sung:

- Dùng đối tượng thật khi nó đơn giản, xác định và không tạo tác động phụ khó kiểm soát.
- Dùng test double khi cần tạo một kết quả hiếm hoặc ngăn một tác động bên ngoài.
- Tránh mock value object, collection và các đối tượng thuần chỉ để tăng mức cô lập.
- Nếu test cần nhiều mock để khởi tạo một lớp, xem xét lớp có quá nhiều trách nhiệm hay không.
- Nếu test cộng tác cần nhiều dịch vụ và dữ liệu phức tạp, chia phạm vi thành các test nhỏ hơn.
- Giữ assertion tập trung vào kết quả quan sát được; chỉ kiểm tra tương tác khi tương tác đó có ý nghĩa nghiệp vụ.

## 8. TDD với kiểm thử cô lập và cộng tác

Cả hai phong cách đều có thể tham gia chu trình Red–Green–Refactor. Điểm khác biệt nằm ở ranh giới test được chọn cho từng hành vi.

### Red — viết test tại ranh giới phù hợp

Mô tả hành vi bằng một test thất bại. Nếu muốn kiểm tra riêng cách calculator phối hợp policy, thay các policy bằng stub và xác minh đối số. Nếu muốn kiểm tra các quy tắc giảm giá, thuế và calculator cùng tạo ra tổng tiền, dùng các policy thật.

Không chọn mock chỉ vì công cụ có sẵn. Hãy xác định test cần kiểm soát phản hồi hay cần xác minh cộng tác thật.

### Green — triển khai tối thiểu để đáp ứng test

Viết phần mã cần thiết để test chuyển xanh. Với test cô lập, cung cấp phụ thuộc qua constructor để có thể thay thế trong test. Với test cộng tác, giữ các đối tượng nhỏ, có trách nhiệm rõ và dễ tạo.

Nếu một test yêu cầu mock quá nhiều phương thức hoặc nhiều nhánh nội bộ, xem lại API và ranh giới cộng tác trước khi thêm cấu hình phức tạp.

### Refactor — điều chỉnh thiết kế và ranh giới

Khi test xanh, cải thiện tên, phân chia trách nhiệm hoặc cách truyền phụ thuộc. Sau refactor, chạy lại test để xác nhận hành vi vẫn giữ nguyên.

Nếu test cô lập thất bại chỉ vì thay đổi chi tiết gọi nội bộ, xem xét liệu assertion có đang quá chặt. Nếu test cộng tác thất bại và khó khoanh vùng, bổ sung test hẹp hơn cho quy tắc riêng của từng policy.

## 9. Những dấu hiệu cho thấy phong cách hiện tại chưa phù hợp

### Test cô lập có thể đang quá mức

- Hầu hết mọi cộng tác viên đều bị mock dù chúng là đối tượng thuần.
- Test xác minh nhiều lời gọi nội bộ mà người gọi không quan tâm.
- Một thay đổi refactor đơn giản làm hàng loạt test thất bại.
- Phần lớn nội dung test là cấu hình mock thay vì mô tả hành vi.
- Test xanh dù implementation thật của cộng tác viên có thể sai vì chúng luôn bị thay thế.

### Test cộng tác có thể đang quá rộng

- Test cần nhiều lớp dữ liệu và nhiều trạng thái không liên quan.
- Khi thất bại, không rõ đối tượng nào tạo ra sai lệch.
- Test phụ thuộc vào cơ sở dữ liệu, mạng hoặc đồng hồ thật mà không có lý do.
- Test chạy chậm hoặc kết quả thay đổi theo môi trường.
- Một test đang xác minh nhiều hành vi độc lập trong một lần thực thi.

Khi gặp các dấu hiệu này, điều chỉnh ranh giới thay vì chỉ thêm assertion hoặc mock. Một test nhỏ hơn, có mục tiêu rõ, thường giúp phản hồi hữu ích hơn.

## 10. Quy trình thực hành để chọn ranh giới

1. Viết hành vi cần bảo vệ bằng một câu: “Khi điều kiện X xảy ra, thành phần Y phải tạo ra kết quả Z.”
2. Liệt kê các cộng tác viên trực tiếp của thành phần.
3. Phân loại từng cộng tác viên: đối tượng thuần, trạng thái trong bộ nhớ, đồng hồ, hệ thống ngoài hoặc hạ tầng.
4. Giữ đối tượng thật nếu chúng đơn giản, xác định và thuộc nhóm quy tắc đang muốn kiểm tra.
5. Thay phụ thuộc có tác động phụ hoặc khó kiểm soát bằng stub, fake, spy hoặc mock phù hợp.
6. Viết test theo Arrange–Act–Assert và chỉ thực hiện một hành động chính.
7. Xác minh kết quả hoặc tương tác có ý nghĩa; tránh kiểm tra chi tiết nội bộ.
8. Chạy test, triển khai tối thiểu rồi refactor.
9. Bổ sung kiểm thử tích hợp ở ranh giới cần xác minh với hạ tầng thật.

Sơ đồ lựa chọn:

~~~text
Xác định hành vi cần kiểm tra
            |
            v
Liệt kê các cộng tác viên
            |
            v
Đối tượng thuần, nhanh và xác định?
        /           \
      Có             Không
      |                |
      v                v
Dùng đối tượng     Có tác động phụ hoặc
thật trong test    khó kiểm soát?
                      /       \
                    Có         Không
                    |            |
                    v            v
                Dùng test     Đánh giá lại
                double        ranh giới
                      \        /
                       v      v
                 Chạy test và refactor
~~~

## 11. Những sai lầm thường gặp

**Đồng nhất unit test với một lớp duy nhất.** Một nhóm nhỏ đối tượng thuần có thể cùng tạo thành đơn vị kiểm thử. Chọn phạm vi theo hành vi và ranh giới, không chỉ theo số lớp.

**Nghĩ rằng test cô lập luôn tốt hơn.** Cô lập giúp khoanh vùng, nhưng mock quá nhiều có thể làm test dễ vỡ và không kiểm tra implementation thật của cộng tác viên.

**Nghĩ rằng test cộng tác thay thế được integration test.** Các đối tượng trong bộ nhớ không chứng minh truy vấn SQL, transaction, serialization hoặc kết nối mạng hoạt động đúng.

**Mock mọi phụ thuộc theo thói quen.** Đối tượng thuần và value object thường có thể tạo thật dễ dàng. Mock chúng có thể làm test dài hơn mà không tăng độ tin cậy.

**Dùng đối tượng thật cho tác động bên ngoài.** Gọi cổng thanh toán hoặc gửi thư thật trong unit test có thể tạo chi phí và kết quả không ổn định. Kiểm soát ranh giới đó bằng test double.

**Kiểm tra tương tác thay cho hành vi.** Verify chỉ hữu ích khi lời gọi là một phần của hợp đồng. Với quy tắc tính toán, hãy ưu tiên kiểm tra kết quả.

**Tạo nhóm cộng tác quá lớn.** Một test dùng nhiều dịch vụ và trạng thái có thể trở thành integration test khó chẩn đoán. Chia nhóm theo ranh giới có ý nghĩa.

## 12. Danh sách tự kiểm tra

- [ ] Test mô tả một hành vi có thể quan sát được.
- [ ] Tôi đã xác định rõ thành phần hoặc nhóm cộng tác viên đang được kiểm tra.
- [ ] Các đối tượng thuần, đơn giản và xác định được dùng thật khi phù hợp.
- [ ] Phụ thuộc bên ngoài hoặc khó kiểm soát được thay bằng test double phù hợp.
- [ ] Test cô lập chỉ xác minh các tương tác thuộc hợp đồng.
- [ ] Test cộng tác không kéo theo hạ tầng ngoài ngoài phạm vi cần thiết.
- [ ] Assertion kiểm tra kết quả có ý nghĩa, không khóa vào chi tiết triển khai.
- [ ] Khi cần xác minh database, network hoặc broker thật, có test tích hợp riêng.
- [ ] Test chạy ổn định, độc lập và có thể lặp lại.
- [ ] Ranh giới test được chọn giúp người đọc hiểu nhanh nguyên nhân khi thất bại.

Kiểm thử cô lập và kiểm thử cộng tác là hai cách chọn ranh giới cho unit test. Cô lập giúp điều khiển phụ thuộc và khoanh vùng trách nhiệm của một thành phần. Cộng tác giúp xác minh các đối tượng thật phối hợp để tạo ra hành vi nghiệp vụ. Kết hợp chúng với kiểm thử tích hợp tại các ranh giới hạ tầng sẽ tạo phản hồi nhanh, test dễ hiểu và độ tin cậy phù hợp cho chu trình Red–Green–Refactor.
