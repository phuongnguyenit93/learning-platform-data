# Kiểm thử trước giúp làm rõ giao diện sử dụng như thế nào

Trong Test-Driven Development (TDD), viết test trước khi cài đặt không chỉ giúp phát hiện lỗi sớm. Test còn là nơi người phát triển thử sử dụng giao diện của thành phần từ góc nhìn của bên gọi. Khi viết test, ta phải quyết định cần tạo đối tượng nào, truyền dữ liệu ra sao, phụ thuộc nào cần cung cấp và kết quả nào có thể quan sát. Những quyết định đó làm lộ ra giao diện khó dùng, trách nhiệm chưa rõ hoặc sự phụ thuộc bị che giấu trước khi chúng trở thành một phần của mã sản phẩm.

Vì vậy, một test tốt vừa kiểm tra hành vi vừa đóng vai trò ví dụ sử dụng cho API. Nếu test phải thực hiện nhiều bước không liên quan, truy cập trạng thái nội bộ hoặc tạo các đối tượng phức tạp chỉ để gọi một chức năng đơn giản, có thể giao diện đang thiết kế chưa phù hợp. TDD giúp ta thử nghiệm và điều chỉnh giao diện qua những vòng nhỏ: viết test mô tả cách muốn sử dụng, chạy để thấy test thất bại, triển khai phần tối thiểu rồi refactor cả mã sản phẩm lẫn mã test khi cần.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, chương **Thiết kế qua kiểm thử**. Mô-đun hướng dẫn thực hành Red–Green–Refactor, dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh và thay đổi mã an toàn.

## 1. Giao diện sử dụng là gì?

Trong bài này, “giao diện” (interface) có nghĩa rộng: cách một thành phần cung cấp chức năng cho bên sử dụng nó. Nó có thể là public method của một lớp, constructor, interface Java, API HTTP, sự kiện hoặc hợp đồng với một dịch vụ khác. Giao diện trả lời những câu hỏi như:

- Bên gọi cần biết những thông tin nào để sử dụng chức năng?
- Cần tạo hoặc cấu hình đối tượng ra sao?
- Hành động nào được gọi và theo thứ tự nào?
- Kết quả được trả về hoặc trạng thái nào thay đổi?
- Lỗi và trường hợp không hợp lệ được thể hiện thế nào?
- Những phụ thuộc nào do bên gọi cung cấp, và những phụ thuộc nào được quản lý bên trong?

Ví dụ, một lớp tính phí vận chuyển có thể được sử dụng theo hai cách:

```java
// Cách sử dụng A: bên gọi phải tự chuẩn bị nhiều chi tiết
ShippingFeeCalculator calculator = new ShippingFeeCalculator();
calculator.setRateTable(rateTable);
calculator.setHolidayCalendar(holidayCalendar);
calculator.setCurrency("VND");
calculator.initialize();
int fee = calculator.calculate(order);
```

```java
// Cách sử dụng B: hợp đồng cần thiết được thể hiện ngay khi tạo
ShippingFeeCalculator calculator = new ShippingFeeCalculator(rateTable);
int fee = calculator.calculate(order);
```

Cách nào phù hợp phụ thuộc vào vòng đời và trách nhiệm thực tế của lớp. Nhưng việc viết test trước buộc ta thử sử dụng API, từ đó nhận ra cấu hình nào là bắt buộc, trạng thái nào dễ bị bỏ quên và liệu bên gọi có phải biết quá nhiều chi tiết hay không.

Giao diện công khai không chỉ là chữ ký phương thức. Tên kiểu, tên tham số, kiểu trả về, ngoại lệ, tính bất biến, thứ tự thao tác và yêu cầu về trạng thái ban đầu đều góp phần tạo nên hợp đồng sử dụng.

## 2. Test là ví dụ sử dụng của thành phần

Hãy xem test như một đoạn mã khách hàng (client code) sử dụng thành phần. Người viết test nên gọi API gần giống cách một thành phần khác trong ứng dụng sẽ gọi. Khi đọc test, người bảo trì có thể hiểu:

- Cần cung cấp đầu vào gì.
- Thành phần chịu trách nhiệm xử lý phần nào.
- Bên gọi cần quan tâm đến kết quả nào.
- Hành vi nào được bảo đảm trong điều kiện bình thường và điều kiện lỗi.

Một test dễ đọc thường có cấu trúc Arrange–Act–Assert:

1. **Arrange:** chuẩn bị SUT, dữ liệu và các phụ thuộc cần thiết.
2. **Act:** gọi hành động qua giao diện công khai.
3. **Assert:** kiểm tra kết quả quan sát được.

Ví dụ, nếu yêu cầu là tính phí dựa trên khối lượng và lựa chọn giao nhanh, test có thể được viết như sau:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorUsageTest {
    @Test
    void addsExpressSurcharge_whenExpressDeliveryIsSelected() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        int fee = calculator.calculate(1000, DeliverySpeed.EXPRESS);

        assertEquals(35_000, fee);
    }
}
```

Test này cho thấy bên gọi chỉ cần biết khối lượng, lựa chọn giao hàng và kết quả là phí vận chuyển. Nếu để gọi `calculate`, test phải tự đọc nhiều biến toàn cục, thay đổi cấu hình dùng chung hoặc khởi tạo một hệ thống lớn, đó là tín hiệu để xem xét lại ranh giới và cách cung cấp phụ thuộc.

Test không cần phản ánh mọi chi tiết triển khai. Nó nên dùng hợp đồng công khai và kiểm tra hành vi có ý nghĩa với bên gọi. Nhờ vậy, có thể thay đổi thuật toán hoặc cấu trúc nội bộ mà không phải sửa test khi cách sử dụng và kết quả được cam kết vẫn giữ nguyên.

## 3. Viết test trước để thử thiết kế API

Khi bắt đầu một thành phần mới, hãy viết một ví dụ sử dụng ngắn trước khi quyết định chữ ký cuối cùng. Cách làm này tạo ra một cuộc kiểm tra thiết kế rất cụ thể:

- Tên phương thức có diễn đạt được mục đích không?
- Tham số có đủ rõ về ý nghĩa và đơn vị không?
- Có phải truyền những dữ liệu mà thành phần có thể tự quản lý hợp lý không?
- Kiểu trả về có giúp bên gọi xử lý kết quả tự nhiên không?
- Lỗi được thể hiện rõ ràng hay buộc bên gọi đoán trạng thái?
- Có cần cung cấp phụ thuộc qua constructor hoặc interface không?

### Ví dụ: thiết kế một bộ tính phí

Giả sử quy tắc đã xác nhận là: phí cơ bản phụ thuộc khối lượng; giao nhanh cộng thêm phụ phí. Có thể bắt đầu bằng test mô tả cách bên gọi muốn sử dụng:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @Test
    void returnsStandardFee_whenWeightIsAtMost1000Grams() {
        assertEquals(20_000,
                calculator.calculate(1000, DeliverySpeed.STANDARD));
    }

    @Test
    void addsExpressSurcharge_whenExpressDeliveryIsSelected() {
        assertEquals(35_000,
                calculator.calculate(1000, DeliverySpeed.EXPRESS));
    }

    @Test
    void rejectsNonPositiveWeight() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(0, DeliverySpeed.STANDARD));
    }

    @Test
    void rejectsMissingDeliverySpeed() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(1000, null));
    }
}
```

Ngay trong test, ta đã đưa ra một số quyết định giao diện:

- Phương thức tên `calculate` và nhận khối lượng cùng lựa chọn giao hàng.
- `DeliverySpeed` là kiểu mô tả lựa chọn, tránh truyền một chuỗi tùy ý như `"fast"` hoặc một boolean khó hiểu.
- Kết quả là số tiền theo đồng trong ví dụ; hệ thống thật cần chọn kiểu tiền tệ phù hợp và biểu diễn đơn vị rõ ràng.
- Dữ liệu khối lượng không hợp lệ được báo bằng `IllegalArgumentException`.

Ban đầu test có thể chưa biên dịch vì `ShippingFeeCalculator` hoặc `DeliverySpeed` chưa được tạo; đó là dấu hiệu API còn thiếu. Hãy tạo bộ khung tối thiểu để test biên dịch, rồi chạy test và quan sát assertion thất bại vì hành vi chưa được triển khai. Lỗi import sai hoặc cấu hình JUnit hỏng không phải bằng chứng rằng thiết kế API đã được kiểm tra.

Ví dụ triển khai tối thiểu:

```java
enum DeliverySpeed {
    STANDARD,
    EXPRESS
}

final class ShippingFeeCalculator {
    public int calculate(int weightGrams, DeliverySpeed speed) {
        if (weightGrams <= 0) {
            throw new IllegalArgumentException("Weight must be positive");
        }
        if (speed == null) {
            throw new IllegalArgumentException("Delivery speed is required");
        }

        int baseFee;
        if (weightGrams <= 1000) {
            baseFee = 20_000;
        } else if (weightGrams <= 5000) {
            baseFee = 35_000;
        } else {
            baseFee = 50_000;
        }

        return speed == DeliverySpeed.EXPRESS ? baseFee + 15_000 : baseFee;
    }
}
```

Mã này chỉ minh họa hợp đồng trong ví dụ. Khi có nhiều loại dịch vụ hoặc quy tắc phức tạp hơn, có thể thay cách tính bên trong mà vẫn giữ giao diện ổn định nếu bên gọi không cần biết chi tiết mới.

## 4. Nhận biết giao diện khó sử dụng qua test

Một test thường bộc lộ vấn đề thiết kế khi phần chuẩn bị dài hơn nhiều so với hành động đang kiểm tra, hoặc khi test phải biết cấu trúc bên trong của SUT. Các dấu hiệu phổ biến gồm:

### Quá nhiều tham số không có ý nghĩa rõ

Lời gọi như `createOrder(user, cart, true, false, 3, null)` khó đọc vì người gọi phải nhớ ý nghĩa và thứ tự từng giá trị. Có thể thay boolean và số nguyên mơ hồ bằng enum hoặc kiểu dữ liệu mô tả mục đích, ví dụ `PaymentMode.CARD` hoặc `ShippingOption.EXPRESS`. Một object tham số (parameter object) cũng có thể gom các giá trị liên quan thành một khái niệm có tên.

Không nên tạo kiểu dữ liệu mới cho mọi tham số. Chỉ dùng kiểu chuyên biệt khi nó làm rõ khái niệm miền nghiệp vụ, đơn vị, tính hợp lệ hoặc nhóm dữ liệu thường đi cùng nhau.

### Bên gọi phải thực hiện quá nhiều bước theo đúng thứ tự

Nếu test luôn phải gọi `setCustomer`, `setAddress`, `setItems`, `validate`, `initialize` rồi mới được gọi `submit`, API có thể đang để lộ một quy trình dễ bị dùng sai. Có thể cân nhắc constructor nhận dữ liệu bắt buộc, factory có tên rõ hoặc một phương thức thực hiện hành động theo hợp đồng đầy đủ.

Tuy nhiên, một quy trình nhiều bước có thể là chủ đích nếu thành phần thật sự có vòng đời hoặc trạng thái nhiều giai đoạn. Khi đó, giao diện nên làm rõ trạng thái hợp lệ và cách chuyển tiếp; test cần bao phủ cả việc gọi đúng và gọi sai thứ tự.

### Test phải truy cập trạng thái nội bộ

Nếu test cần đọc một field riêng tư, phản chiếu (reflection) vào cấu trúc nội bộ hoặc kiểm tra tên biến để biết hành vi, có thể đang kiểm tra quá sâu. Hãy tìm kết quả quan sát được qua API công khai: giá trị trả về, trạng thái nghiệp vụ, dữ liệu được lưu qua repository hoặc tương tác ở ranh giới.

Không phải mọi trạng thái nội bộ đều cần phơi bày. Chỉ thêm phương thức truy vấn công khai khi bên sử dụng thực sự cần khả năng đó; tránh tạo getter chỉ để làm test truy cập implementation detail.

### Kết quả và lỗi không thể phân biệt

Một phương thức trả `null` cho nhiều tình huống khác nhau buộc bên gọi đoán nguyên nhân. Có thể dùng kiểu kết quả có cấu trúc, ngoại lệ phù hợp hoặc kiểu biểu diễn thành công/thất bại để hợp đồng rõ hơn. Lựa chọn phụ thuộc vào việc tình huống đó là kết quả bình thường hay lỗi bất thường trong miền nghiệp vụ.

### Phụ thuộc bị ẩn

Nếu test không thể tạo SUT mà không kết nối cơ sở dữ liệu, gọi mạng hoặc chờ đồng hồ thật, thành phần có thể đang tự tạo phụ thuộc bên trong. Truyền phụ thuộc qua constructor hoặc một điểm cấu hình rõ ràng giúp test kiểm soát chúng và giúp ứng dụng thay thế chúng khi cần.

## 5. Thiết kế phụ thuộc để test dễ và client dễ hiểu

Dependency injection (DI) là cách cung cấp phụ thuộc từ bên ngoài thay vì để một lớp tự tạo mọi thành phần mà nó cần. DI có thể được thực hiện qua constructor, setter hoặc tham số phương thức. Với các phụ thuộc bắt buộc, constructor injection thường làm hợp đồng rõ ràng ngay lúc tạo đối tượng.

Ví dụ, một dịch vụ đặt hàng cần kiểm tra tồn kho:

```java
interface InventoryGateway {
    int availableQuantity(String sku);
}

final class OrderService {
    private final InventoryGateway inventory;

    OrderService(InventoryGateway inventory) {
        this.inventory = inventory;
    }

    OrderResult placeOrder(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (inventory.availableQuantity(sku) < quantity) {
            return OrderResult.rejected("INSUFFICIENT_STOCK");
        }
        return OrderResult.accepted(sku, quantity);
    }
}

record OrderResult(boolean accepted, String errorCode, String sku, int quantity) {
    static OrderResult rejected(String code) {
        return new OrderResult(false, code, null, 0);
    }

    static OrderResult accepted(String sku, int quantity) {
        return new OrderResult(true, null, sku, quantity);
    }

    boolean isRejected() {
        return !accepted;
    }
}
```

Test có thể cung cấp stub đơn giản:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    @Test
    void rejectsOrder_whenInventoryIsInsufficient() {
        InventoryGateway inventory = sku -> 2;
        OrderService service = new OrderService(inventory);

        OrderResult result = service.placeOrder("SKU-001", 3);

        assertTrue(result.isRejected());
        assertEquals("INSUFFICIENT_STOCK", result.errorCode());
    }
}
```

Test chỉ cần một phụ thuộc có hành vi xác định. Bên gọi trong production có thể truyền implementation truy cập hệ thống tồn kho thật; test truyền stub. Cả hai dùng cùng hợp đồng `InventoryGateway`.

Test double là tên gọi chung cho các đối tượng thay thế phụ thuộc trong test. Stub trả dữ liệu định trước; fake có cài đặt đơn giản có thể chạy được; mock cho phép xác minh tương tác. Chọn dạng phù hợp với mục tiêu. Không nên mock mọi đối tượng hoặc mọi lời gọi nội bộ, vì như vậy test có thể bị khóa vào cấu trúc cài đặt và làm refactor khó khăn.

## 6. Dùng test để đánh giá cách diễn đạt dữ liệu

Giao diện tốt giúp bên gọi truyền đúng khái niệm. Ví dụ, `calculate(1000, true)` không cho biết `true` nghĩa là giao nhanh hay có bảo hiểm. Thay bằng enum:

```java
calculator.calculate(1000, DeliverySpeed.EXPRESS);
```

Hoặc nếu dữ liệu có đơn vị quan trọng, có thể tạo kiểu giá trị:

```java
record Weight(int grams) {
    Weight {
        if (grams <= 0) {
            throw new IllegalArgumentException("Weight must be positive");
        }
    }
}

int fee = calculator.calculate(new Weight(1000), DeliverySpeed.EXPRESS);
```

Kiểu `Weight` làm đơn vị rõ ràng và gom quy tắc hợp lệ vào một nơi. Nhưng nó cũng thêm một kiểu và thêm thao tác tạo đối tượng. Nếu dự án nhỏ và đơn vị đã được thể hiện rõ trong tên tham số, kiểu nguyên thủy có thể đủ. Test giúp thử độ dễ đọc của cách sử dụng trước khi quyết định có cần kiểu chuyên biệt hay không.

Một tiêu chí hữu ích là đọc riêng phần gọi API trong test. Người chưa biết implementation có hiểu ý nghĩa các đối số không? Có thể nhận ra đơn vị, trạng thái và kết quả không? Nếu câu trả lời là không, hãy xem xét đổi tên, dùng enum hoặc tạo kiểu miền nghiệp vụ.

## 7. Tên phương thức và kiểu trả về cũng là thiết kế

Tên phương thức nên mô tả hành động hoặc câu hỏi mà bên gọi muốn thực hiện. So sánh:

| Tên khó hiểu | Tên rõ hơn | Lý do |
|---|---|---|
| `process(data)` | `calculateShippingFee(order)` | Nêu hành động và đối tượng được xử lý |
| `check(user)` | `isEligibleForDiscount(customer)` | Nêu câu hỏi nghiệp vụ |
| `doPayment(order)` | `requestPayment(order)` | Nêu chính xác hành động ở ranh giới |
| `getResult()` | `paymentStatus()` | Nêu dữ liệu mà bên gọi nhận |
| `save(x)` | `saveOrder(order)` | Nêu loại dữ liệu được lưu |

Kiểu trả về nên giúp bên gọi sử dụng kết quả mà không cần đoán. Nếu phương thức tính phí trả `int`, cần thống nhất rõ đó là đồng, xu hay đơn vị nhỏ nhất. Nếu có thể thất bại theo cách bình thường của nghiệp vụ, kiểu kết quả có thể biểu diễn mã lỗi hoặc trạng thái. Nếu đầu vào vi phạm hợp đồng lập trình, ngoại lệ như `IllegalArgumentException` có thể phù hợp.

Đừng đổi kiểu trả về hoặc thêm phương thức chỉ vì một test cần assertion tiện hơn. Hãy xem bên sử dụng thật sự cần biết điều gì và liệu thông tin đó có thuộc hợp đồng công khai hay không.

## 8. Kiểm thử trường hợp biên để hoàn thiện hợp đồng

Khi test đầu tiên đã làm rõ cách gọi API trong trường hợp bình thường, hãy thêm test cho giá trị biên và dữ liệu không hợp lệ. Những test này thường giúp xác định giới hạn của giao diện:

- Khối lượng bằng không hoặc âm có được chấp nhận không?
- Giá trị đúng tại ngưỡng thuộc nhóm phí nào?
- Enum có thể nhận `null` không, và nếu không thì lỗi được thể hiện thế nào?
- Danh sách rỗng có ý nghĩa gì?
- Nếu phụ thuộc trả về dữ liệu thiếu hoặc lỗi, SUT xử lý ra sao?
- Gọi cùng một hành động hai lần có tạo tác dụng phụ trùng lặp không?

Ví dụ JUnit tham số hóa có thể kiểm tra các giá trị không hợp lệ bằng cùng một hợp đồng:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeeCalculatorBoundaryTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest
    @ValueSource(ints = {0, -1, -100})
    void rejectsNonPositiveWeight(int weightGrams) {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(weightGrams, DeliverySpeed.STANDARD));
    }
}
```

Không cần đưa mọi tổ hợp đầu vào vào test. Chọn phân vùng tương đương, giá trị sát biên và các tình huống có ý nghĩa nghiệp vụ hoặc rủi ro cao. Mỗi test cần có expected result dựa trên yêu cầu đã xác nhận.

## 9. Từ test đầu tiên đến giao diện ổn định

Một quy trình thực hành có thể diễn ra như sau:

1. **Mô tả cách sử dụng mong muốn:** viết một đoạn test ngắn gọi API như một client thực tế.
2. **Đọc lại lời gọi:** kiểm tra tên, tham số, kiểu dữ liệu, kết quả và các phụ thuộc có rõ ràng không.
3. **Red:** chạy test và xác nhận thất bại vì API hoặc hành vi chưa có.
4. **Green:** tạo giao diện và cài đặt tối thiểu để test đạt.
5. **Thử thêm một tình huống:** thêm test cho một nhánh hoặc trường hợp biên có ý nghĩa để xem giao diện có còn dễ dùng không.
6. **Refactor:** cải thiện tên, kiểu dữ liệu, ranh giới và cách cung cấp phụ thuộc; giữ nguyên hành vi đã được xác nhận.
7. **Chạy lại bộ test:** kiểm tra test mới và test cũ để bảo đảm thay đổi thiết kế không làm đổi hợp đồng.

Nếu sau vài vòng, mọi test đều phải tạo một cấu trúc phức tạp hoặc lặp lại nhiều thao tác cấu hình, hãy xem xét lại giao diện chung. Có thể cần một builder cho dữ liệu test, factory cho object phức tạp hoặc một API công khai đơn giản hơn. Builder và factory nên giải quyết sự phức tạp thực sự, không tạo thêm lớp trừu tượng chỉ để làm test trông ngắn.

## 10. Những sai lầm thường gặp khi thiết kế qua kiểm thử

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Thiết kế API chỉ để làm test dễ viết | Giao diện có thể không phù hợp với client thật | Viết test theo cách một bên gọi thực tế sẽ sử dụng |
| Kiểm tra field hoặc phương thức riêng tư | Test phụ thuộc implementation và cản trở refactor | Kiểm tra hành vi qua hợp đồng công khai |
| Thêm getter chỉ để test đọc trạng thái nội bộ | Công khai dữ liệu không cần thiết | Xác định kết quả quan sát thực sự cần cho client |
| Dùng boolean hoặc số nguyên không có ý nghĩa | Lời gọi khó đọc và dễ truyền nhầm | Dùng enum hoặc kiểu miền nghiệp vụ khi có lợi |
| Để lớp tự tạo phụ thuộc bên ngoài | Test chậm, khó lặp lại và khó cô lập | Truyền phụ thuộc qua constructor hoặc interface |
| Mock mọi lời gọi | Test giòn và gắn chặt với thứ tự nội bộ | Chỉ thay thế phụ thuộc ở ranh giới cần kiểm soát |
| Đổi API theo từng test mà không xem xét toàn cục | Giao diện thiếu nhất quán | Đọc các test như một nhóm ví dụ sử dụng và refactor cùng nhau |
| Đưa giả định chưa xác nhận vào test | API và hành vi có thể bảo vệ quy tắc sai | Làm rõ yêu cầu và ghi nhận câu hỏi còn mở |

## 11. Checklist đánh giá giao diện qua test

- [ ] Test thể hiện cách một client thực tế tạo và sử dụng thành phần.
- [ ] Tên phương thức diễn đạt hành động hoặc câu hỏi rõ ràng.
- [ ] Tham số có ý nghĩa, đơn vị và kiểu dữ liệu phù hợp.
- [ ] Bên gọi biết kết quả thành công và cách xử lý trường hợp lỗi.
- [ ] Phụ thuộc cần thiết được cung cấp qua ranh giới có thể kiểm soát.
- [ ] Test kiểm tra hành vi quan sát được thay vì chi tiết triển khai riêng tư.
- [ ] Trường hợp biên và dữ liệu không hợp lệ được mô tả theo hợp đồng.
- [ ] Test double được dùng có chủ đích để cô lập phụ thuộc.
- [ ] Nhiều test cùng cho thấy giao diện nhất quán và dễ học.
- [ ] Sau refactor, toàn bộ test liên quan vẫn đạt và hợp đồng sử dụng không đổi ngoài ý muốn.

Kiểm thử trước giúp làm rõ giao diện vì nó buộc ta trải nghiệm cách sử dụng thành phần trước khi hoàn thiện implementation. Những tên khó hiểu, tham số mơ hồ, phụ thuộc bị ẩn và kết quả không rõ sẽ xuất hiện ngay trong đoạn mã test. Khi liên tục điều chỉnh API qua các vòng Red–Green–Refactor, ta tạo được giao diện dễ dùng, có hợp đồng kiểm chứng được và thuận lợi cho việc thay đổi thiết kế về sau.
