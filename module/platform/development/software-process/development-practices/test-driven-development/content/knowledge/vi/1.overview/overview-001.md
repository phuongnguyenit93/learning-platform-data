# Phát triển hướng kiểm thử (TDD) là gì và giải quyết vấn đề nào

Phát triển hướng kiểm thử (*Test-Driven Development*, viết tắt là TDD) là cách phát triển phần mềm trong đó lập trình viên viết một kiểm thử tự động cho hành vi mong muốn trước khi viết mã sản phẩm để tạo ra hành vi đó. Mỗi thay đổi nhỏ đi qua chu trình **Red–Green–Refactor**: tạo một kiểm thử thất bại, viết lượng mã tối thiểu để kiểm thử thành công, rồi cải thiện thiết kế trong khi giữ toàn bộ kiểm thử ở trạng thái đạt.

TDD biến yêu cầu thành những ví dụ có thể chạy được. Thay vì chỉ dựa vào mô tả như “đơn hàng đủ giá trị thì được miễn phí giao hàng”, nhóm xác định rõ giá trị nào được miễn phí, giá trị nào phải trả phí và dữ liệu không hợp lệ được xử lý ra sao. Các ví dụ đó vừa định hướng cách triển khai, vừa trở thành hàng rào bảo vệ khi mã được thay đổi về sau.

TDD là một thực hành cốt lõi trong phát triển phần mềm hướng kiểm thử. Khi kết hợp với JUnit, test double, kiểm thử trường hợp biên và cách quản lý phụ thuộc phù hợp, TDD giúp tạo phản hồi nhanh, làm rõ hành vi và giảm rủi ro hồi quy khi cải tiến mã.

## Chu trình Red–Green–Refactor

```mermaid
flowchart LR
    A[Chọn một hành vi nhỏ] --> B[RED: viết kiểm thử thất bại]
    B --> C[GREEN: viết mã tối thiểu]
    C --> D[REFACTOR: cải thiện thiết kế]
    D --> E[Chạy lại bộ kiểm thử]
    E --> A
```

### Red: mô tả hành vi bằng kiểm thử thất bại

Chọn một quy tắc nhỏ, viết kiểm thử thể hiện kết quả mong đợi và chạy nó. Kiểm thử phải thất bại vì hành vi chưa được triển khai hoặc chưa đúng. Đây là bước xác nhận rằng kiểm thử thực sự phát hiện được thiếu sót đang cần xử lý.

Một lần chạy có thể thất bại vì mã chưa biên dịch, nhưng sau khi tạo bộ khung tối thiểu để kiểm thử chạy được, nên quan sát một lỗi khẳng định rõ ràng, chẳng hạn giá trị thực tế khác giá trị mong đợi. Nếu kiểm thử mới vừa viết đã thành công ngay, hãy kiểm tra xem nó có đang kiểm tra đúng hành vi mới hay chỉ lặp lại một trường hợp đã được bao phủ.

### Green: viết lượng mã vừa đủ

Sửa mã sản phẩm với giải pháp đơn giản nhất có thể làm kiểm thử hiện tại thành công. Chưa cần xây dựng các khả năng chưa được yêu cầu, tạo lớp trừu tượng dự phòng hoặc tối ưu hóa quá sớm. Sau khi kiểm thử mục tiêu đạt, chạy lại các kiểm thử liên quan để phát hiện hồi quy.

### Refactor: cải thiện thiết kế khi hành vi đã được bảo vệ

Khi bộ kiểm thử đang đạt, có thể đổi tên, tách hàm, loại bỏ lặp mã, làm rõ trách nhiệm hoặc điều chỉnh cấu trúc phụ thuộc. Refactor phải giữ nguyên hành vi quan sát được. Chạy lại kiểm thử sau mỗi thay đổi có ý nghĩa để biết ngay nếu một chỉnh sửa vô tình làm sai kết quả.

Ba bước này tạo thành vòng lặp ngắn. Mỗi vòng chỉ nên giải quyết một quy tắc hoặc một phần nhỏ của quy tắc. Những vòng lặp nhỏ giúp xác định nguyên nhân lỗi dễ hơn và hạn chế thời gian phải giữ nhiều thay đổi chưa được kiểm chứng trong đầu.

## TDD giải quyết những vấn đề nào?

**Yêu cầu mơ hồ hoặc dễ bị hiểu khác nhau.** Một kiểm thử buộc nhóm đưa ra đầu vào, kết quả và điều kiện cụ thể. Ví dụ, “đơn hàng từ 500.000 đồng được miễn phí giao hàng” cần làm rõ rằng đơn hàng đúng 500.000 đồng có được miễn hay không. Khi quy tắc được thể hiện bằng kiểm thử, người viết mã và người xem xét có một ví dụ chung để thảo luận.

**Lỗi hồi quy khi sửa mã.** Một thay đổi có thể làm hỏng hành vi ở nơi khác dù chức năng mới vẫn hoạt động. Bộ kiểm thử tự động lưu lại những hành vi đã thống nhất; sau khi refactor hoặc bổ sung quy tắc, nhóm có thể chạy lại chúng để phát hiện lỗi sớm.

**Thiết kế quá chặt và khó kiểm thử.** Nếu một lớp tự tạo kết nối cơ sở dữ liệu, đọc đồng hồ hệ thống và gọi dịch vụ bên ngoài ngay bên trong hàm nghiệp vụ, việc kiểm thử trở nên chậm và phụ thuộc môi trường. Viết kiểm thử trước thường làm lộ những điểm ghép nối như vậy: để kiểm thử dễ, ta cần truyền các phụ thuộc vào từ bên ngoài và tách quy tắc nghiệp vụ khỏi hạ tầng.

**Bỏ sót trường hợp biên.** Khi phải viết ví dụ trước khi triển khai, lập trình viên có cơ hội xác định giá trị sát ngưỡng, dữ liệu rỗng, số âm, giá trị lớn nhất hoặc trường hợp không tìm thấy dữ liệu. Điều này giúp kiểm thử bao phủ hành vi quan trọng thay vì chỉ chứng minh trường hợp thông thường hoạt động.

**Phản hồi quá chậm.** Một kiểm thử đơn vị được thiết kế tốt thường chạy nhanh và chỉ kiểm tra một phần nhỏ của hệ thống. Lập trình viên nhận ra lỗi ngay trong lúc thay đổi còn nhỏ, thay vì đợi đến khi chạy kiểm thử thủ công hoặc kiểm thử toàn hệ thống.

TDD không bảo đảm phần mềm không còn lỗi. Kiểm thử chỉ xác nhận những hành vi và điều kiện đã được mô tả; yêu cầu sai, dữ liệu thực tế khác dự kiến hoặc lỗi ở môi trường tích hợp vẫn có thể lọt qua. Chất lượng phụ thuộc vào việc chọn đúng hành vi, thiết kế kiểm thử tốt và kết hợp các cấp kiểm thử phù hợp.

## Ví dụ: xây dựng bộ tính phí giao hàng bằng Java và JUnit 5

Giả sử quy tắc của một cửa hàng là:

- Đơn hàng có tổng tiền nhỏ hơn 500.000 đồng phải trả phí giao hàng 30.000 đồng.
- Đơn hàng có tổng tiền từ 500.000 đồng trở lên được miễn phí giao hàng.
- Tổng tiền âm là dữ liệu không hợp lệ và phải bị từ chối.

Ta có thể thực hiện TDD bằng cách thêm từng hành vi một.

### Vòng đầu tiên: đơn hàng dưới ngưỡng phải trả phí

Viết kiểm thử trước:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new ShippingFeeCalculator();

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        assertEquals(30_000, calculator.calculate(499_999));
    }
}
```

Nếu lớp hoặc phương thức chưa tồn tại, trước hết tạo bộ khung để mã kiểm thử biên dịch được. Có thể tạm cho phương thức trả về `0`; khi đó kiểm thử chạy nhưng thất bại vì kết quả thực tế không bằng `30_000`. Sau khi xác nhận lỗi này, triển khai đơn giản để trả về `30_000`. Kiểm thử chuyển sang trạng thái đạt.

### Vòng tiếp theo: miễn phí tại đúng ngưỡng

Thêm một kiểm thử cho giá trị đúng bằng ngưỡng:

```java
@Test
void waivesFeeAtFreeShippingThreshold() {
    assertEquals(0, calculator.calculate(500_000));
}
```

Phiên bản chỉ trả về `30_000` sẽ thất bại với kiểm thử mới. Cập nhật cách tính để phân biệt hai miền giá trị:

```java
public int calculate(int subtotal) {
    return subtotal >= 500_000 ? 0 : 30_000;
}
```

Chạy lại cả hai kiểm thử. Một kiểm thử xác nhận trường hợp dưới ngưỡng, kiểm thử còn lại xác nhận ngưỡng được tính vào nhóm miễn phí.

### Vòng tiếp theo: từ chối tổng tiền âm

Thêm kiểm thử cho dữ liệu không hợp lệ:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    assertThrows(
            IllegalArgumentException.class,
            () -> calculator.calculate(-1)
    );
}
```

Triển khai hiện tại vẫn trả về phí giao hàng cho số âm nên kiểm thử thất bại. Bổ sung kiểm tra đầu vào trước khi tính phí. Sau đó có thể refactor các giá trị cố định thành hằng số để tên gọi thể hiện ý nghĩa của quy tắc.

### Kết quả sau các vòng lặp

Bộ kiểm thử hoàn chỉnh có thể dùng kiểm thử tham số để kiểm tra nhiều giá trị quanh ngưỡng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
            "0, 30000",
            "499999, 30000",
            "500000, 0",
            "500001, 0"
    })
    void calculatesFeeAtAndAroundThreshold(int subtotal, int expectedFee) {
        assertEquals(expectedFee, calculator.calculate(subtotal));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(-1)
        );
    }
}
```

Mã sản phẩm sau refactor:

```java
public final class ShippingFeeCalculator {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;
    private static final int STANDARD_SHIPPING_FEE = 30_000;

    public int calculate(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException(
                    "Subtotal must not be negative"
            );
        }

        return subtotal >= FREE_SHIPPING_THRESHOLD
                ? 0
                : STANDARD_SHIPPING_FEE;
    }
}
```

Ví dụ dùng số nguyên đồng Việt Nam để tập trung vào quy tắc ngưỡng. Với hệ thống hỗ trợ nhiều loại tiền hoặc phép tính có phần thập phân, nên dùng một kiểu biểu diễn tiền tệ phù hợp như `BigDecimal` kết hợp mã tiền tệ, đồng thời quy định rõ cách làm tròn. TDD giúp những quy tắc đó được nêu thành kiểm thử trước khi triển khai.

JUnit 5 cung cấp các thành phần thường dùng trong ví dụ:

| Thành phần | Công dụng |
|---|---|
| `@Test` | Đánh dấu một phương thức kiểm thử. |
| `assertEquals(expected, actual)` | So sánh kết quả thực tế với kết quả mong đợi. |
| `assertThrows(Type.class, executable)` | Xác nhận một thao tác phát sinh ngoại lệ thuộc kiểu mong đợi. |
| `@ParameterizedTest` và `@CsvSource` | Chạy cùng một hành vi với nhiều bộ dữ liệu đầu vào. |

Tên kiểm thử nên mô tả điều kiện và kết quả, chẳng hạn `waivesFeeAtFreeShippingThreshold`. Khi kiểm thử thất bại, tên này giúp người đọc hiểu nhanh quy tắc đang bị vi phạm.

## Kiểm thử trường hợp biên có chủ đích

Trường hợp biên thường tập trung quanh điểm mà kết quả thay đổi. Với một ngưỡng miễn phí giao hàng, các giá trị ngay dưới, đúng bằng và ngay trên ngưỡng có ý nghĩa hơn nhiều giá trị ngẫu nhiên ở giữa miền. Một bảng ví dụ giúp nhóm nhìn thấy phạm vi đã xác nhận:

| Đầu vào | Kết quả mong đợi | Ý nghĩa |
|---:|---:|---|
| `-1` | Từ chối | Dữ liệu không hợp lệ. |
| `0` | `30.000` | Giá trị hợp lệ nhỏ nhất. |
| `499.999` | `30.000` | Ngay dưới ngưỡng. |
| `500.000` | `0` | Đúng tại ngưỡng. |
| `500.001` | `0` | Ngay trên ngưỡng. |

Không phải mọi hàm đều có một ngưỡng số. Tùy nghiệp vụ, hãy xem xét các nhóm tương đương và tình huống đặc biệt như chuỗi rỗng, giá trị `null`, danh sách không có phần tử, mã không tồn tại, bản ghi trùng, ngày chuyển tháng hoặc múi giờ khác nhau. Chọn các trường hợp dựa trên quy tắc và rủi ro thực tế; không cần thêm dữ liệu chỉ để làm số lượng kiểm thử tăng lên.

Với nhiều đầu vào cùng kiểm tra một quy tắc, kiểm thử tham số của JUnit giúp tránh lặp mã. Tuy nhiên, mỗi dòng dữ liệu cần có ý nghĩa rõ ràng. Khi một trường hợp thất bại, thông tin đầu vào phải đủ để xác định hàng dữ liệu gây lỗi.

## Quản lý phụ thuộc và sử dụng test double

Một kiểm thử đơn vị nên tập trung vào hành vi của thành phần đang kiểm tra. Nếu thành phần đó gọi cơ sở dữ liệu, API, hệ thống thanh toán hoặc đồng hồ hệ thống, kết quả kiểm thử có thể chậm, khó lặp lại hoặc phụ thuộc vào môi trường. Có thể giảm vấn đề bằng cách đưa phụ thuộc vào qua constructor hoặc tham số, thường thông qua một interface nhỏ thể hiện điều mà nghiệp vụ cần.

Ví dụ, dịch vụ đặt hàng cần biết một mã hàng còn tồn kho hay không:

```java
interface StockGateway {
    boolean hasStock(String sku);
}

final class OrderService {
    private final StockGateway stock;

    OrderService(StockGateway stock) {
        this.stock = stock;
    }

    void place(String sku) {
        if (!stock.hasStock(sku)) {
            throw new IllegalStateException("Out of stock");
        }
        // Tiếp tục xử lý đơn hàng.
    }
}
```

Trong kiểm thử trường hợp hết hàng, truyền một đối tượng thay thế luôn trả về `false`:

```java
@Test
void rejectsOrderWhenStockIsUnavailable() {
    OrderService service = new OrderService(sku -> false);

    assertThrows(
            IllegalStateException.class,
            () -> service.place("SKU-1")
    );
}
```

Đối tượng thay thế trong ví dụ là một *stub*: nó trả về câu trả lời đã định trước để kiểm thử tập trung vào quyết định của `OrderService`. Các loại test double thường gặp gồm:

| Loại | Vai trò | Ví dụ sử dụng |
|---|---|---|
| Stub | Trả về dữ liệu hoặc kết quả đã định trước. | Kho hàng luôn báo hết hàng. |
| Fake | Có triển khai đơn giản nhưng hoạt động được. | Repository lưu dữ liệu trong bộ nhớ. |
| Mock | Ghi nhận và xác minh lời gọi hoặc tương tác. | Xác nhận dịch vụ gửi yêu cầu thu tiền theo hợp đồng. |
| Spy | Bọc hoặc quan sát một đối tượng thật để theo dõi một số lời gọi. | Quan sát số lần một collaborator được gọi khi cần thiết. |

JUnit 5 cung cấp khung chạy kiểm thử và assertion; nó không tự cung cấp đầy đủ chức năng tạo mock. Có thể viết stub hoặc fake nhỏ bằng Java, hoặc dùng thư viện như Mockito khi việc xác minh tương tác thực sự cần thiết. Ưu tiên kiểm tra kết quả và trạng thái quan sát được. Chỉ xác minh lời gọi khi tương tác đó là một phần của hợp đồng, chẳng hạn không được gửi yêu cầu thu tiền khi đơn hàng không hợp lệ. Mock quá nhiều chi tiết nội bộ có thể làm kiểm thử dễ hỏng mỗi khi cấu trúc lớp thay đổi.

Với phụ thuộc thay đổi theo thời gian, hãy truyền một nguồn thời gian có thể kiểm soát, chẳng hạn `Clock` trong Java, để kiểm thử ngày giờ cố định. Với dữ liệu ngẫu nhiên, truyền nguồn sinh số hoặc seed có thể tái lập. Tránh để kiểm thử phụ thuộc vào thời gian thực, dịch vụ Internet hoặc dữ liệu dùng chung không được kiểm soát.

## Tổ chức các cấp kiểm thử

TDD thường bắt đầu với kiểm thử đơn vị vì vòng phản hồi cần nhanh. Tuy nhiên, một hệ thống vẫn cần nhiều cấp kiểm thử:

| Cấp kiểm thử | Phạm vi | Khi nào dùng |
|---|---|---|
| Đơn vị | Một hàm hoặc một thành phần với phụ thuộc được kiểm soát. | Kiểm tra quy tắc nghiệp vụ, nhánh điều kiện và trường hợp biên trong vòng lặp TDD. |
| Tích hợp | Hai hay nhiều thành phần làm việc cùng nhau, ví dụ repository với cơ sở dữ liệu thử nghiệm. | Xác nhận cấu hình, truy vấn, ánh xạ dữ liệu và hợp đồng giữa các thành phần. |
| Chấp nhận hoặc đầu cuối | Một luồng nghiệp vụ qua nhiều phần của hệ thống. | Xác nhận các hành trình quan trọng từ góc nhìn người dùng hoặc nghiệp vụ. |

Không nên thay mọi kiểm thử tích hợp bằng mock. Mock có thể xác nhận rằng một thành phần gọi đúng interface, nhưng không chứng minh adapter thật kết nối đúng cơ sở dữ liệu hoặc gửi đúng định dạng đến dịch vụ ngoài. Hãy giữ một số kiểm thử tích hợp phù hợp để xác nhận các ranh giới đó. Các kiểm thử đầu cuối thường tốn thời gian hơn nên tập trung vào những luồng có giá trị cao.

## Cách thực hành TDD trong công việc hằng ngày

1. **Làm rõ một quy tắc.** Viết lại yêu cầu thành điều kiện và kết quả có thể quan sát. Nếu có điểm chưa rõ, hỏi người phụ trách nghiệp vụ trước khi tự chọn cách hiểu.
2. **Chọn ví dụ nhỏ nhất có ích.** Bắt đầu với trường hợp thông thường hoặc quy tắc quan trọng nhất, rồi bổ sung các giá trị biên và dữ liệu không hợp lệ.
3. **Viết kiểm thử và xác nhận Red.** Chạy đúng kiểm thử mới, đọc nguyên nhân thất bại và chắc chắn nó thất bại vì hành vi đang thiếu.
4. **Triển khai vừa đủ để Green.** Chạy lại kiểm thử mới và các kiểm thử liên quan. Tránh thêm hành vi chưa có yêu cầu hoặc chưa có kiểm thử định hướng.
5. **Refactor từng bước.** Cải thiện tên gọi, cấu trúc và cách quản lý phụ thuộc. Sau mỗi thay đổi, chạy lại bộ kiểm thử phù hợp.
6. **Mở rộng phạm vi xác nhận.** Chạy kiểm thử tích hợp hoặc các kiểm thử rộng hơn khi thay đổi chạm đến cơ sở dữ liệu, API, cấu hình hay luồng nghiệp vụ liên thành phần.
7. **Đưa kiểm thử vào quy trình chung.** Chạy bộ kiểm thử nhanh trong lúc phát triển và để CI chạy các kiểm thử cần thiết trước khi hợp nhất thay đổi.

Khi làm việc với mã cũ chưa có kiểm thử, có thể bắt đầu bằng kiểm thử đặc tả (*characterization test*) ghi lại hành vi hiện tại ở ranh giới cần thay đổi. Sau đó thực hiện thay đổi nhỏ theo chu trình TDD. Nếu phát hiện hành vi hiện tại trái với yêu cầu, cần thống nhất rõ hành vi đích trước khi sửa kiểm thử; không nên âm thầm đổi kết quả mong đợi chỉ để làm cho mã mới vượt qua kiểm thử.

## Dấu hiệu TDD đang được áp dụng chưa tốt

- **Kiểm thử luôn xanh ngay từ lần đầu:** có thể kiểm thử chưa bao phủ hành vi mới hoặc đang kiểm tra một kết quả không liên quan. Hãy xác nhận kiểm thử có thể phát hiện lỗi dự kiến.
- **Viết một kiểm thử quá lớn:** khi kiểm thử thất bại, khó biết quy tắc nào gây lỗi. Chia hành vi thành các ví dụ nhỏ hơn.
- **Mock mọi phụ thuộc:** kiểm thử có thể chỉ xác nhận cách các lớp đang gọi nhau và không còn kiểm tra hành vi thực. Dùng fake hoặc kiểm thử tích hợp ở nơi phù hợp.
- **Bỏ qua refactor:** mã và kiểm thử có thể tiếp tục phình to, lặp lại hoặc khó đọc. Dành một bước riêng để cải thiện thiết kế khi bộ kiểm thử đang đạt.
- **Kiểm tra chi tiết nội bộ:** kiểm thử gắn chặt với tên phương thức private hoặc thứ tự gọi không thuộc hợp đồng sẽ dễ hỏng khi triển khai được tổ chức lại. Kiểm tra qua hành vi công khai có ý nghĩa.
- **Đồng nhất độ bao phủ với chất lượng:** tỷ lệ dòng được chạy không cho biết assertion có đúng hay trường hợp rủi ro đã được kiểm tra hay chưa. Đọc nội dung và giá trị của từng kiểm thử.
- **Để kiểm thử phụ thuộc môi trường:** kiểm thử dùng dữ liệu dùng chung, đồng hồ thật hoặc dịch vụ ngoài có thể thất thường. Kiểm soát phụ thuộc và tách kiểm thử tích hợp khỏi vòng lặp đơn vị nhanh.

TDD đặc biệt hữu ích với quy tắc nghiệp vụ có thể mô tả bằng ví dụ, thuật toán có nhiều nhánh, xử lý dữ liệu và mã thường xuyên được refactor. Với phần việc còn quá nhiều ẩn số, nhóm có thể cần một bước thử nghiệm ngắn để tìm hiểu công nghệ hoặc xác nhận tính khả thi, sau đó viết kiểm thử cho hành vi đã hiểu rõ. Điều quan trọng là dùng kiểm thử để làm rõ quyết định và giữ hành vi đã thống nhất, thay vì coi số lượng kiểm thử là mục tiêu tự thân.

## Kết luận

TDD là một nhịp phát triển lặp lại: viết kiểm thử thất bại để diễn đạt hành vi, viết mã tối thiểu để kiểm thử đạt, rồi refactor với sự bảo vệ của bộ kiểm thử. Cách làm này giúp phát hiện hiểu sai và lỗi hồi quy sớm, khuyến khích quản lý phụ thuộc có thể kiểm soát, đồng thời đưa trường hợp biên vào thiết kế ngay từ đầu. Khi kết hợp JUnit, test double được dùng đúng mức và kiểm thử tích hợp tại các ranh giới cần thiết, TDD tạo phản hồi nhanh và giúp nhóm thay đổi phần mềm an toàn hơn.
