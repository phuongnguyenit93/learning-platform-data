# Tránh thêm hành vi hoặc lớp trừu tượng chưa có nhu cầu

Trong Test-Driven Development (TDD), bước **Green** yêu cầu viết lượng mã vừa đủ để kiểm thử đang đỏ chuyển sang xanh. “Vừa đủ” nghĩa là cài đặt đầy đủ hành vi đã được xác định, giữ các hành vi cũ vẫn đúng và giải quyết được trường hợp mà test đang mô tả. Nó không phải lời mời xây trước những tính năng có thể cần trong tương lai, tạo framework tổng quát hoặc thêm nhiều lớp chỉ để mã trông có vẻ linh hoạt.

Giữ phạm vi Green nhỏ giúp vòng phản hồi nhanh và làm rõ quan hệ giữa yêu cầu với mã được viết. Khi chỉ thêm những gì có bằng chứng từ test hoặc hợp đồng hiện tại, nhóm dễ hiểu vì sao mỗi nhánh tồn tại, dễ phát hiện sai sót và có thể trì hoãn quyết định kiến trúc cho đến khi có thêm thông tin.

Tuy vậy, mã tối thiểu không có nghĩa là mã chắp vá. Một hằng số trả về cố định có thể làm một test đơn lẻ xanh nhưng không đáp ứng các hành vi đã biết khác. Mục tiêu là **giải pháp đơn giản nhất vẫn đúng với toàn bộ yêu cầu hiện tại**, không phải giải pháp ngắn nhất bằng mọi giá.

## 1. Green cần đạt điều gì?

Sau khi test Red đã được xác nhận, hãy cài đặt hành vi theo các tiêu chí sau:

- Test mới chuyển xanh vì kết quả nghiệp vụ đã đúng.
- Các test cũ liên quan vẫn xanh; thay đổi không phá vỡ hợp đồng đã có.
- Mã chỉ xử lý những quy tắc thuộc phạm vi đã xác định.
- Cấu trúc đủ rõ để người khác đọc và sửa, không thêm tầng trung gian khi chưa có lý do.
- Không bỏ qua lỗi, làm yếu assertion hoặc thay đổi test chỉ để che giấu hành vi chưa đúng.

Green thường là bước triển khai ngắn. Sau khi test đạt, bước Refactor mới là nơi cải thiện cách tổ chức, tên gọi và cấu trúc mà vẫn giữ hành vi. Nếu thấy một cơ hội thiết kế tốt hơn trong lúc viết mã, hãy ghi nhận và đánh giá sau khi bộ test xanh; đừng trộn nhiều thay đổi không cần thiết vào cùng một bước.

## 2. Ví dụ: thêm quy tắc miễn phí vận chuyển

Giả sử hệ thống hiện tính phí vận chuyển tiêu chuẩn 30.000 đồng cho mọi đơn hàng. Yêu cầu mới được xác nhận là đơn hàng có tổng tiền từ 500.000 đồng trở lên được miễn phí. Test Red đã được viết cho giá trị đúng tại ngưỡng:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {

    @Test
    void waivesShippingAtFreeShippingThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(0L, calculator.calculate(500_000L));
    }
}
```

Mã hiện tại:

```java
final class ShippingFeeCalculator {
    long calculate(long subtotal) {
        return 30_000L;
    }
}
```

Một thay đổi nhỏ đáp ứng quy tắc mới là thêm điều kiện tại ngưỡng:

```java
final class ShippingFeeCalculator {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    long calculate(long subtotal) {
        if (subtotal >= FREE_SHIPPING_THRESHOLD) {
            return 0L;
        }

        return STANDARD_FEE;
    }
}
```

Giải pháp này thể hiện đúng hai nhánh cần thiết: đủ ngưỡng thì miễn phí, dưới ngưỡng giữ phí tiêu chuẩn. Nó không cần một `ShippingPolicyEngine`, interface cho từng loại phí, factory tạo chiến lược hay hệ thống cấu hình nếu sản phẩm hiện chỉ có một quy tắc như vậy.

Để bảo vệ hành vi cũ, hãy giữ thêm test dưới ngưỡng:

```java
@Test
void chargesStandardFeeBelowFreeShippingThreshold() {
    ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    assertEquals(30_000L, calculator.calculate(499_999L));
}
```

Hai test cùng xác định ranh giới của quy tắc. Nếu chỉ có test miễn phí tại ngưỡng, một cài đặt trả `0` cho mọi đơn hàng cũng có thể làm test đó xanh. Test dưới ngưỡng ngăn cách hiểu sai này. Nếu yêu cầu đã quy định rõ dữ liệu âm phải bị từ chối, cần có test và xử lý tương ứng; nếu yêu cầu chưa đề cập, hãy làm rõ trước khi tự mở rộng hợp đồng.

## 3. Đơn giản nhất không đồng nghĩa với hard-code sai

Trong TDD, có thể bắt đầu bằng một kết quả hằng để chứng minh test có khả năng phát hiện hành vi. Sau đó, khi thêm test thứ hai với điều kiện khác, mã được tổng quát hóa vừa đủ để đáp ứng cả hai. Đây là cách dùng test để dẫn dắt việc hình thành quy tắc.

Ví dụ, nếu test đầu tiên chỉ yêu cầu miễn phí tại 500.000 đồng, trả `0` có thể làm test xanh. Nhưng nếu test dưới ngưỡng đã tồn tại hoặc là một phần của yêu cầu, trả `0` cho mọi đầu vào là sai. Green phải xét toàn bộ hành vi hiện tại, không chỉ một assertion vừa được thêm.

Hãy phân biệt ba tình huống:

| Cách cài đặt | Đánh giá | Lý do |
|---|---|---|
| Trả `0` cho mọi đơn hàng dù yêu cầu chỉ miễn phí từ ngưỡng | Không đạt | Làm sai hành vi cũ dưới ngưỡng. |
| Thêm điều kiện `subtotal >= threshold` và giữ phí cũ ở nhánh còn lại | Đạt nếu phù hợp toàn bộ yêu cầu đã biết | Giải quyết đúng hai trường hợp cần thiết. |
| Xây bộ máy nhiều chính sách, cấu hình theo vùng, khách hàng và chiến dịch dù chưa có yêu cầu | Quá phạm vi | Tạo hành vi và cấu trúc chưa có căn cứ. |

Một triển khai Green tốt phải vừa đủ tổng quát để đúng với các trường hợp đã được xác định, nhưng không tự đoán thêm các biến thể chưa được yêu cầu.

## 4. Không tự thêm quy tắc nghiệp vụ

Trong lúc viết mã, ta có thể nghĩ ra nhiều tình huống có vẻ hợp lý: đơn hàng âm, khách VIP được miễn phí ở ngưỡng thấp hơn, phí thay đổi theo tỉnh, miễn phí vào cuối tuần hoặc giới hạn số lần sử dụng ưu đãi. Những khả năng này có thể là yêu cầu tương lai, nhưng không tự động trở thành hành vi của chức năng hiện tại.

Trước khi thêm một nhánh, hãy hỏi:

1. Có yêu cầu, quyết định nghiệp vụ hoặc test nào xác nhận quy tắc này không?
2. Có caller hoặc luồng hiện tại nào cần hành vi này không?
3. Nếu không thêm, có vi phạm hợp đồng hoặc làm một tình huống đã biết sai không?
4. Nếu thêm, có tạo thay đổi mà người dùng hoặc hệ thống khác phải xử lý không?

Nếu chưa có căn cứ, ghi nhận ý tưởng ở backlog hoặc trao đổi với chủ sở hữu yêu cầu. Không tự biến giả định thành hành vi sản phẩm bằng cách thêm một nhánh chưa được kiểm chứng.

Ví dụ, yêu cầu “đơn hàng từ 500.000 đồng được miễn phí vận chuyển” chưa xác định cách xử lý đơn hàng có tổng tiền âm. Không nên tự thêm nhiều quy tắc, mã lỗi và loại ngoại lệ chỉ vì nghĩ rằng mọi giá trị âm đều cần bị từ chối. Hãy kiểm tra quy tắc xác thực đầu vào hiện có hoặc làm rõ với người phụ trách nghiệp vụ. Khi đã thống nhất, viết test cho hành vi đó rồi mới triển khai.

## 5. Tránh tạo lớp trừu tượng trước khi có nhu cầu

Lớp trừu tượng, interface, factory, strategy và framework nội bộ đều có chi phí: người đọc phải hiểu thêm khái niệm, đường đi dữ liệu dài hơn và việc gỡ lỗi có thể khó hơn. Chúng có giá trị khi giải quyết một vấn đề thực tế như nhiều cách triển khai cần thay thế, ranh giới phụ thuộc cần cô lập hoặc một quy tắc lặp lại có ý nghĩa ổn định.

Với một quy tắc phí vận chuyển đơn giản, lớp sau có thể là quá mức:

```java
interface ShippingFeeStrategy {
    long calculate(long subtotal);
}

final class FreeShippingStrategy implements ShippingFeeStrategy {
    public long calculate(long subtotal) {
        return 0L;
    }
}

final class StandardShippingStrategy implements ShippingFeeStrategy {
    public long calculate(long subtotal) {
        return 30_000L;
    }
}

final class ShippingFeeStrategyFactory {
    ShippingFeeStrategy forSubtotal(long subtotal) {
        return subtotal >= 500_000L
            ? new FreeShippingStrategy()
            : new StandardShippingStrategy();
    }
}
```

Nếu chỉ có hai nhánh cố định và một nơi sử dụng, việc thêm nhiều lớp khiến người đọc phải chuyển qua nhiều file để hiểu một điều kiện đơn giản. Một phương thức có điều kiện rõ ràng thường dễ đọc và dễ sửa hơn.

Khi nào abstraction bắt đầu có ích?

- Có nhiều triển khai thực sự được chọn theo cấu hình hoặc môi trường.
- Nhiều thành phần cần dùng cùng một hợp đồng và việc thay thế triển khai là yêu cầu thực tế.
- Một quy tắc lặp lại đã ổn định về ý nghĩa và việc thay đổi nó cần được thực hiện nhất quán.
- Cần cô lập một phụ thuộc bên ngoài để test logic mà không gọi hệ thống thật.
- Sự khác biệt giữa các biến thể đã rõ và được kiểm tra, không phải chỉ là dự đoán.

Không có con số cố định về số lần lặp lại trước khi trừu tượng hóa. Hai đoạn mã giống nhau có thể chỉ là trùng hợp; hai đoạn mã khác nhau đôi chút có thể vẫn thuộc cùng một khái niệm. Hãy trừu tượng hóa theo ý nghĩa và lý do thay đổi, không chỉ theo số dòng giống nhau.

## 6. Đừng tạo interface chỉ để mock mọi thứ

Một hiểu lầm thường gặp là mọi lớp đều cần interface để unit test. Nếu một đối tượng là logic thuần, không có tác động phụ và dễ khởi tạo, có thể dùng trực tiếp trong test. Interface có ý nghĩa khi tạo ranh giới cho một phụ thuộc có thể thay thế, chẳng hạn repository, cổng thanh toán, dịch vụ thời gian hoặc hệ thống gửi thông báo.

Ví dụ, dịch vụ đặt hàng cần gọi cổng thanh toán bên ngoài. Đây là một ranh giới hợp lý:

```java
interface PaymentGateway {
    PaymentReceipt charge(String customerId, long amountVnd);
}

final class OrderService {
    private final PaymentGateway payments;

    OrderService(PaymentGateway payments) {
        this.payments = payments;
    }

    PaymentReceipt pay(String customerId, long amountVnd) {
        return payments.charge(customerId, amountVnd);
    }
}
```

Trong unit test, có thể truyền một stub hoặc fake để kiểm soát phản hồi. Interface tồn tại vì hệ thống có một phụ thuộc bên ngoài cần được thay thế và kiểm soát. Ngược lại, tạo `ShippingFeeCalculator` interface chỉ để mock một phép tính đơn giản có thể không mang lại lợi ích.

Dependency injection cũng nên phản ánh phụ thuộc thật. Không cần constructor có mười tham số chỉ để mọi thứ đều có thể thay thế trong test. Hãy đưa vào những cộng tác viên mà thành phần thực sự cần, với ranh giới có ý nghĩa.

## 7. Không xây cấu hình cho những lựa chọn chưa tồn tại

Một thay đổi nhỏ có thể bị mở rộng thành hệ thống cấu hình tổng quát:

- Thêm file YAML để lưu ngưỡng miễn phí dù chỉ có một ngưỡng cố định.
- Thêm enum cho nhiều loại chính sách chưa được sản phẩm hỗ trợ.
- Thêm cờ bật/tắt tính năng không có caller cần điều khiển.
- Thêm builder hoặc factory cho một đối tượng chỉ có một cách tạo hợp lệ.
- Thêm plugin registry để nạp các chiến lược chưa có.

Những cơ chế này làm tăng số trạng thái và cách cấu hình cần kiểm tra. Chúng cũng tạo thêm câu hỏi vận hành: giá trị mặc định là gì, cấu hình sai được xử lý ra sao, ai có quyền thay đổi và cách tương thích phiên bản thế nào.

Nếu yêu cầu hiện tại có một ngưỡng cố định, hằng số có tên rõ ràng là đủ. Nếu sản phẩm đã yêu cầu ngưỡng thay đổi theo thị trường và cấu hình được quản trị, khi đó mới thiết kế cách truyền cấu hình, xác thực giá trị và kiểm thử các biến thể. Hãy để nhu cầu thực tế dẫn dắt độ linh hoạt.

## 8. Tránh thêm xử lý phòng vệ trùng lặp

Mã Green cần bảo vệ hợp đồng ở ranh giới thích hợp, nhưng không nên lặp lại mọi kiểm tra ở tất cả các tầng. Nếu `PlaceOrderRequest` đã bảo đảm mã giỏ hàng không rỗng khi được tạo, một thành phần nội bộ nhận đúng kiểu request đó có thể dựa vào bất biến đã thiết lập, trừ khi nó có ranh giới tin cậy khác.

Ví dụ, nếu mọi caller phải tạo request qua constructor đã xác thực, việc kiểm tra lại cùng điều kiện ở từng phương thức con có thể làm mã dài và khiến quy tắc bị phân tán. Ngược lại, dữ liệu đến từ HTTP, message queue hoặc file bên ngoài vẫn cần được xác thực tại biên tiếp nhận vì đó là nơi dữ liệu chưa đáng tin cậy.

Hãy đặt kiểm tra ở nơi chịu trách nhiệm bảo vệ bất biến:

- Kiểm tra cú pháp và trường bắt buộc ở biên nhận dữ liệu.
- Kiểm tra quy tắc miền ở thành phần sở hữu quy tắc đó.
- Dùng ràng buộc cơ sở dữ liệu cho bất biến cần được bảo vệ trước cạnh tranh hoặc nhiều tiến trình.
- Không dựa vào validation của giao diện người dùng để bảo vệ dữ liệu phía máy chủ.

Đừng bỏ kiểm tra cần thiết chỉ để mã ngắn hơn. Cũng đừng nhân bản kiểm tra ở mọi tầng mà không xác định thêm được rủi ro nào.

## 9. Dùng test để mở rộng giải pháp theo từng bước

Khi một hành vi mới được phát hiện, hãy thêm test thể hiện nhu cầu mới trước khi mở rộng mã. Nếu test mới buộc logic trở nên phức tạp, lúc đó mới đánh giá abstraction hoặc cấu trúc phù hợp.

Ví dụ, ban đầu phí vận chuyển có một ngưỡng cố định. Sau đó, sản phẩm có yêu cầu được xác nhận: khách hàng thành viên được miễn phí từ 300.000 đồng, còn khách thông thường từ 500.000 đồng. Hãy thêm test cho hai loại khách hàng và các giá trị ranh giới. Khi nhiều quy tắc cùng xuất hiện, có thể cần một đối tượng chính sách hoặc cấu hình được truyền vào.

Một hướng phát triển có kiểm soát:

1. Test cho khách thông thường ở ngưỡng hiện tại.
2. Test cho khách thành viên với ngưỡng mới đã được xác nhận.
3. Test dưới và tại ngưỡng của từng loại khách hàng.
4. Triển khai điều kiện nhỏ nhất đáp ứng các test.
5. Nếu các nhánh bắt đầu lặp hoặc cần thay đổi độc lập, refactor thành abstraction có tên theo chính sách nghiệp vụ.

Không cần xây trước mô hình khách hàng, hệ thống cấp bậc thành viên, bộ luật ưu đãi hoặc engine chiến dịch nếu yêu cầu chỉ có hai ngưỡng. Có thể bắt đầu bằng một cấu trúc nhỏ, rồi refactor khi biến thể thật sự xuất hiện.

## 10. Refactor sau Green mà không đổi hành vi

Khi các test liên quan đều xanh, hãy xem xét cải thiện mã. Refactor có thể gồm:

- Đặt tên hằng số và biến theo ý nghĩa nghiệp vụ.
- Loại bỏ lặp khi cùng một quy tắc được thực hiện nhiều lần.
- Chia phương thức khi có nhiều trách nhiệm độc lập.
- Gom dữ liệu có ý nghĩa chung vào một kiểu phù hợp.
- Tạo abstraction khi có nhiều triển khai thực tế hoặc một ranh giới phụ thuộc rõ.
- Loại bỏ nhánh, interface hoặc tham số đã trở nên không cần thiết.

Sau mỗi thay đổi cấu trúc, chạy lại test để xác nhận hành vi không đổi. Nếu refactor đòi hỏi thay đổi kết quả nghiệp vụ, đó không còn là refactor thuần; hãy viết hoặc cập nhật test để mô tả thay đổi hành vi trước.

Đừng cố refactor mọi thứ ngay sau một test. Nếu mã đã rõ, có ít nhánh và không có sự lặp đáng kể, giữ nguyên cấu trúc cũng là một quyết định hợp lý. Refactor nhằm giảm chi phí hiểu và thay đổi, không phải để tăng số lượng pattern.

## 11. Dấu hiệu đang làm quá mức ở bước Green

Hãy xem lại phạm vi nếu thấy một trong những dấu hiệu sau:

- Một yêu cầu đơn giản tạo ra nhiều interface, factory, builder và lớp chỉ chuyển tiếp lời gọi.
- Mã hỗ trợ nhiều chế độ, chiến lược hoặc cấu hình chưa có caller nào sử dụng.
- Có nhiều nhánh xử lý cho giả định chưa được xác nhận.
- Test mới buộc phải chuẩn bị quá nhiều đối tượng chỉ để gọi một hành vi nhỏ.
- Một thay đổi nhỏ kéo theo cập nhật nhiều file không liên quan đến hợp đồng.
- Tên lớp và abstraction mô tả kỹ thuật chung chung thay vì khái niệm nghiệp vụ.
- Mã kiểm tra cùng một điều kiện ở nhiều tầng nhưng không bảo vệ thêm ranh giới nào.

Các dấu hiệu này không tự động chứng minh thiết kế sai. Hãy hỏi mỗi lớp hoặc nhánh đang bảo vệ hành vi nào, ai cần dùng nó và test nào chứng minh nó cần thiết. Nếu không có câu trả lời cụ thể, có thể phần đó chưa nên được thêm vào Green hiện tại.

## 12. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu phù hợp |
|---|---|
| Green nghĩa là viết ít dòng nhất có thể. | Green nghĩa là giải pháp đơn giản nhất đáp ứng đầy đủ các hành vi đã xác định. |
| Chỉ cần làm test mới xanh. | Phải giữ các test cũ và hợp đồng hiện có vẫn đúng. |
| Có thể hard-code bất kỳ kết quả nào nếu test hiện tại xanh. | Cần xét tất cả test và yêu cầu hiện tại; test phải đủ để phân biệt các hành vi liên quan. |
| Mọi lớp đều cần interface để mock. | Chỉ tạo ranh giới thay thế khi có phụ thuộc hoặc nhu cầu thực tế. |
| Abstraction càng tổng quát càng tốt. | Abstraction nên mô tả một khái niệm ổn định và giảm chi phí thay đổi. |
| Không được thêm validation trong Green. | Thêm validation khi hợp đồng hoặc test yêu cầu; tránh tự mở rộng quy tắc và lặp kiểm tra không cần thiết. |
| Refactor phải diễn ra sau mọi test. | Refactor khi cấu trúc có vấn đề đáng giải quyết; mã rõ ràng có thể giữ nguyên. |

## 13. Checklist giữ Green vừa đủ

Trước khi chuyển sang Refactor hoặc hoàn tất thay đổi, hãy tự hỏi:

- [ ] Mã mới đáp ứng đúng hành vi của test đang đỏ chưa?
- [ ] Các test hiện có liên quan vẫn xanh và bảo vệ hành vi cũ chưa?
- [ ] Có nhánh hoặc quy tắc nào được thêm mà chưa có yêu cầu hay test xác nhận không?
- [ ] Có interface, factory, builder hoặc framework nào chỉ được tạo để dự đoán nhu cầu tương lai không?
- [ ] Các phụ thuộc được đưa vào có phải là cộng tác viên hoặc ranh giới thật sự cần thiết không?
- [ ] Validation nằm ở đúng ranh giới và không bị lặp vô ích không?
- [ ] Mã có đủ rõ để người khác hiểu mà không cần thêm tầng trừu tượng không?
- [ ] Nếu cần mở rộng về sau, có thể thêm test mới rồi refactor dựa trên bằng chứng không?

Trong TDD, Green là lời cam kết rằng mã đã đáp ứng các hành vi được yêu cầu với cấu trúc đơn giản và dễ hiểu. Tránh thêm tính năng hoặc abstraction chưa có nhu cầu giúp nhóm giữ thay đổi nhỏ, giảm số trạng thái phải kiểm thử và trì hoãn quyết định chưa đủ thông tin. Khi yêu cầu mới xuất hiện, một test mới sẽ cung cấp căn cứ để mở rộng mã một cách có kiểm soát.
