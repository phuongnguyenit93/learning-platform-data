# Chọn biểu diễn trạng thái và dữ liệu giúp duy trì quy tắc bất biến

Trong chương **Thiết kế qua kiểm thử** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, Test-Driven Development (TDD) giúp khám phá thiết kế thông qua những ví dụ hành vi cụ thể. Cách biểu diễn trạng thái và dữ liệu ảnh hưởng trực tiếp đến việc hệ thống có thể duy trì các quy tắc nghiệp vụ hay không. Một biểu diễn tốt làm cho trạng thái hợp lệ dễ tạo ra, trạng thái không hợp lệ khó xuất hiện và các chuyển đổi có thể kiểm tra được.

Quy tắc bất biến (invariant) là điều kiện phải luôn đúng đối với một đối tượng hoặc một phần dữ liệu trong suốt vòng đời của nó. Ví dụ, số lượng hàng đã giữ chỗ không thể âm và không thể vượt quá sức chứa. Khi thiết kế qua kiểm thử, ta viết ví dụ thể hiện những điều kiện đó, quan sát nơi cách biểu diễn hiện tại cho phép trạng thái sai xuất hiện, rồi chọn kiểu dữ liệu và ranh giới trách nhiệm phù hợp để bảo vệ invariant.

## Quy tắc bất biến là gì?

Invariant mô tả những điều luôn phải đúng, kể cả trước và sau khi một thao tác thay đổi trạng thái. Nó khác với một kết quả riêng lẻ của một phương thức: invariant áp dụng cho mọi trạng thái hợp lệ trong phạm vi của đối tượng.

Một số ví dụ thường gặp:

- Số lượng tồn kho không được âm.
- Số lượng đã đặt không được lớn hơn số lượng có thể cung cấp.
- Số dư tài khoản không được âm nếu sản phẩm không hỗ trợ thấu chi.
- Mã định danh của một đơn hàng phải duy nhất trong phạm vi được quy định.
- Một đơn hàng đã hủy không thể chuyển thẳng sang trạng thái đã giao.
- Tổng tiền phải bằng tổng các dòng hàng và các khoản điều chỉnh theo quy tắc nghiệp vụ.

Invariant cần được diễn đạt cụ thể để có thể kiểm tra. “Dữ liệu phải hợp lệ” quá mơ hồ. “Số lượng đã giữ chỗ luôn nằm trong khoảng từ 0 đến sức chứa” có thể được chuyển thành các kiểm thử rõ ràng.

Cần xác định phạm vi của invariant. Một điều kiện có thể thuộc về một giá trị, một đối tượng, một aggregate trong miền nghiệp vụ hoặc toàn bộ hệ thống. Ví dụ, một đối tượng Stock có thể bảo đảm số lượng giữ chỗ không vượt sức chứa của chính nó; việc tổng hợp sức chứa của nhiều kho có thể thuộc trách nhiệm của một dịch vụ cấp cao hơn.

## Bắt đầu từ hành vi, không bắt đầu từ cấu trúc lớp

Giả sử một kho hàng quản lý sức chứa và số lượng đang được giữ chỗ. Yêu cầu đã thống nhất:

- Sức chứa là số nguyên không âm.
- Số lượng giữ chỗ luôn từ 0 đến sức chứa.
- Chỉ được giữ một số lượng dương.
- Không thể giữ nhiều hơn số lượng còn khả dụng.
- Chỉ có thể giải phóng số lượng đang được giữ.
- Khi thao tác bị từ chối, trạng thái kho phải giữ nguyên.

Ta có thể viết invariant như sau:

\[
0 \leq reserved \leq capacity
\]

Số lượng còn khả dụng được suy ra từ hai giá trị này:

\[
available = capacity - reserved
\]

Các ví dụ hành vi ban đầu có thể là:

| Hành vi | Trạng thái ban đầu | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| Tạo kho có sức chứa 5 | Chưa có kho | Khởi tạo với 5 | Khả dụng 5, giữ chỗ 0 |
| Giữ 2 trong kho có sức chứa 5 | Khả dụng 5 | Giữ 2 | Giữ chỗ 2, khả dụng 3 |
| Giữ đúng số lượng còn lại | Khả dụng 3 | Giữ 3 | Giữ chỗ bằng sức chứa, khả dụng 0 |
| Giữ quá số lượng còn lại | Khả dụng 2 | Giữ 3 | Từ chối, trạng thái không đổi |
| Giữ số lượng 0 hoặc âm | Bất kỳ trạng thái hợp lệ | Giữ 0 hoặc -1 | Từ chối, trạng thái không đổi |
| Giải phóng nhiều hơn số đang giữ | Đang giữ 2 | Giải phóng 3 | Từ chối, trạng thái không đổi |

Những ví dụ này mô tả hợp đồng của kho hàng mà chưa quyết định phải có bao nhiêu lớp, trường dữ liệu nào là public hay phương thức được đặt tên ra sao. Thiết kế sẽ dần xuất hiện khi ta tìm cách làm cho các hành vi đó đúng và dễ duy trì.

## Chọn kiểu dữ liệu phù hợp với miền nghiệp vụ

Kiểu dữ liệu nên thể hiện bản chất của thông tin và giới hạn hợp lệ của nó. Chọn kiểu quá rộng hoặc không phù hợp có thể làm xuất hiện trạng thái không hợp lệ hoặc phép tính sai.

### Số lượng và giá trị đếm

Với số lượng hàng hóa là số nguyên, dùng kiểu số nguyên thay vì số thực. Số thực dấu phẩy động có thể biểu diễn các giá trị gần đúng và tạo ra sai số không mong muốn khi so sánh.

Trong ví dụ kho hàng, int phù hợp nếu giới hạn sức chứa nằm trong phạm vi của kiểu này. Nếu miền nghiệp vụ có thể vượt giới hạn đó, cần chọn kiểu rộng hơn và xác định quy tắc giới hạn rõ ràng. Không nên chọn long chỉ theo thói quen nếu miền dữ liệu không cần đến nó.

### Tiền tệ

Không nên dùng float hoặc double để biểu diễn số tiền cần độ chính xác thập phân. Trong Java, BigDecimal phù hợp với phép tính tiền tệ khi kết hợp quy tắc scale và làm tròn được xác định rõ. Cần lưu ý đơn vị tiền tệ vì số chữ số thập phân có thể khác nhau giữa các loại tiền.

Nếu hệ thống xử lý nhiều loại tiền, một giá trị tiền nên mang theo cả số tiền và đơn vị tiền tệ. Khi cộng hoặc so sánh, phải xác nhận hai giá trị có cùng loại tiền hoặc có quy tắc chuyển đổi tỷ giá rõ ràng. Một con số đơn lẻ không đủ diễn đạt đầy đủ ý nghĩa của tiền tệ.

### Thời gian và ngày tháng

Dùng kiểu thể hiện đúng ý nghĩa nghiệp vụ. Instant phù hợp với một thời điểm trên dòng thời gian; LocalDate phù hợp với ngày lịch không gắn múi giờ; LocalDateTime không tự xác định được một thời điểm toàn cầu nếu thiếu múi giờ. Chọn sai kiểu có thể tạo lỗi ở ranh giới ngày, giờ mùa hè hoặc khi dữ liệu đi qua nhiều múi giờ.

### Trạng thái và loại dữ liệu hữu hạn

Nếu trạng thái chỉ có một tập giá trị đã biết, dùng enum hoặc kiểu dữ liệu giới hạn thay vì chuỗi tùy ý. Ví dụ:

~~~java
enum OrderStatus {
    DRAFT,
    PAID,
    CANCELLED,
    SHIPPED
}
~~~

Enum ngăn các giá trị sai chính tả như PAIDD hoặc CANCELED xuất hiện như một trạng thái mới. Tuy nhiên, enum chỉ giới hạn tập giá trị; nó chưa tự bảo đảm chuyển đổi trạng thái hợp lệ. Các phương thức nghiệp vụ vẫn cần kiểm tra trạng thái hiện tại trước khi cho phép chuyển đổi.

## Đóng gói trạng thái để bảo vệ invariant

Nếu bất kỳ caller nào cũng có thể thay đổi trực tiếp các trường dữ liệu, invariant phụ thuộc vào việc tất cả caller nhớ kiểm tra đúng quy tắc. Chỉ cần một đường gọi quên xác thực là đối tượng có thể rơi vào trạng thái sai.

Một đối tượng nên kiểm soát cách trạng thái được tạo và thay đổi:

- Trường dữ liệu được để private.
- Constructor hoặc factory kiểm tra điều kiện khởi tạo.
- Phương thức nghiệp vụ xác thực thao tác trước khi thay đổi trạng thái.
- Không cung cấp setter tổng quát nếu nó cho phép bỏ qua quy tắc.
- Chỉ công bố các thao tác và dữ liệu cần thiết cho caller.

Trong ví dụ kho hàng, caller không được gán trực tiếp số lượng đã giữ. Nó phải gọi reserve hoặc release. Hai phương thức này là ranh giới nơi invariant được bảo vệ.

### Một triển khai duy trì invariant

~~~java
final class Stock {
    private final int capacity;
    private int reserved;

    Stock(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException(
                "capacity must be non-negative"
            );
        }

        this.capacity = capacity;
        this.reserved = 0;
    }

    int capacity() {
        return capacity;
    }

    int reserved() {
        return reserved;
    }

    int available() {
        return capacity - reserved;
    }

    void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        if (quantity > available()) {
            throw new IllegalStateException(
                "not enough available stock"
            );
        }

        reserved += quantity;
    }

    void release(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        if (quantity > reserved) {
            throw new IllegalStateException(
                "cannot release more than reserved"
            );
        }

        reserved -= quantity;
    }
}
~~~

Lớp chỉ lưu hai giá trị: capacity và reserved. Cả hai được kiểm soát bởi lớp. Giá trị available được tính từ hai giá trị đó thay vì lưu thêm một trường riêng. Vì reserve chỉ tăng reserved khi còn đủ chỗ và release chỉ giảm khi số lượng đang giữ đủ lớn, invariant được duy trì sau mỗi thao tác hợp lệ.

Constructor bảo đảm trạng thái ban đầu hợp lệ. Phương thức reserve và release bảo đảm các chuyển đổi hợp lệ. Khi một thao tác không hợp lệ, ngoại lệ được ném trước khi trạng thái thay đổi.

Trong ví dụ, IllegalArgumentException biểu thị tham số không hợp lệ, chẳng hạn số lượng bằng 0 hoặc âm. IllegalStateException biểu thị thao tác không thể thực hiện trên trạng thái hiện tại, chẳng hạn kho không còn đủ chỗ hoặc không có đủ số lượng đang giữ để giải phóng. Cần dùng quy ước lỗi nhất quán với hợp đồng của ứng dụng.

## Dùng kiểm thử để dẫn dắt biểu diễn trạng thái

Viết kiểm thử JUnit 5 từ hành vi đã thống nhất:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class StockTest {
    @Test
    void startsWithAllCapacityAvailable() {
        Stock stock = new Stock(5);

        assertEquals(5, stock.capacity());
        assertEquals(0, stock.reserved());
        assertEquals(5, stock.available());
    }

    @Test
    void reservingQuantityReducesAvailableStock() {
        Stock stock = new Stock(5);

        stock.reserve(2);

        assertEquals(2, stock.reserved());
        assertEquals(3, stock.available());
    }

    @Test
    void canReserveExactlyTheRemainingCapacity() {
        Stock stock = new Stock(5);

        stock.reserve(2);
        stock.reserve(3);

        assertEquals(5, stock.reserved());
        assertEquals(0, stock.available());
    }

    @Test
    void rejectsReservationBeyondCapacityWithoutChangingState() {
        Stock stock = new Stock(5);
        stock.reserve(3);

        assertThrows(
            IllegalStateException.class,
            () -> stock.reserve(3)
        );

        assertEquals(3, stock.reserved());
        assertEquals(2, stock.available());
    }

    @Test
    void rejectsZeroOrNegativeReservation() {
        Stock stock = new Stock(5);

        assertThrows(
            IllegalArgumentException.class,
            () -> stock.reserve(0)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> stock.reserve(-1)
        );

        assertEquals(0, stock.reserved());
        assertEquals(5, stock.available());
    }

    @Test
    void rejectsReleaseBeyondReservedQuantityWithoutChangingState() {
        Stock stock = new Stock(5);
        stock.reserve(2);

        assertThrows(
            IllegalStateException.class,
            () -> stock.release(3)
        );

        assertEquals(2, stock.reserved());
        assertEquals(3, stock.available());
    }

    @Test
    void releasingReservationRestoresAvailableStock() {
        Stock stock = new Stock(5);
        stock.reserve(2);

        stock.release(1);

        assertEquals(1, stock.reserved());
        assertEquals(4, stock.available());
    }

    @Test
    void rejectsNegativeCapacity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Stock(-1)
        );
    }
}
~~~

Bộ kiểm thử xác nhận cả trạng thái ban đầu, chuyển đổi hợp lệ, giới hạn và việc giữ nguyên trạng thái khi thao tác bị từ chối. Nó không cần biết lớp dùng trường nào hoặc tên biến nội bộ là gì. Kiểm thử quan sát thông qua các phương thức công khai để bảo vệ hợp đồng của Stock.

### Từ Red đến Green

Khi bắt đầu, có thể viết một kiểm thử đơn giản như startsWithAllCapacityAvailable. Nếu lớp Stock chưa tồn tại, dự án chưa biên dịch. Sau khi tạo lớp và chữ ký phương thức tối thiểu, chạy lại kiểm thử để có phản hồi thực tế.

Tiếp theo, thêm kiểm thử reserve một số lượng nhỏ. Khi chỉ có một ví dụ, một triển khai có thể trả về một giá trị cố định hoặc cập nhật sai các trường nhưng vẫn vượt qua. Thêm ví dụ giữ đúng sức chứa và ví dụ vượt sức chứa để làm rõ quy tắc.

Mỗi ví dụ mới cần kiểm tra một điều kiện khác nhau. Khi kiểm thử vượt sức chứa thất bại vì số lượng giữ chỗ vượt giới hạn, bổ sung kiểm tra trước khi cập nhật. Khi kiểm thử giải phóng quá nhiều thất bại, thêm điều kiện giới hạn tương ứng. Sau mỗi thay đổi, chạy lại các kiểm thử trước đó để bảo đảm invariant tiếp tục đúng.

## Tránh lưu trữ dữ liệu dư thừa có thể mâu thuẫn

Trong Stock, có thể nghĩ đến việc lưu cả capacity, reserved và available. Nhưng available luôn bằng capacity trừ reserved. Nếu lưu cả ba, mỗi thao tác phải cập nhật hai trường và có thể quên một trường.

Ví dụ, sau khi giữ 2 chỗ trong kho có sức chứa 5:

- capacity = 5
- reserved = 2
- available = 3

Nếu mã cập nhật reserved thành 2 nhưng quên giảm available, trạng thái trở thành mâu thuẫn: available vẫn là 5. Invariant quan hệ giữa ba trường bị phá vỡ.

Nếu một giá trị có thể tính nhanh và chính xác từ các giá trị khác, thường nên suy ra nó thay vì lưu riêng. Chỉ lưu giá trị dẫn xuất khi có lý do hiệu năng hoặc lịch sử rõ ràng, và khi đó phải có một cơ chế nhất quán được kiểm thử.

Cùng nguyên tắc này áp dụng cho tổng tiền đơn hàng, số lượng còn lại, tuổi tính từ ngày sinh và các trạng thái có thể suy ra từ dữ liệu gốc. Tránh để cùng một sự thật được lưu ở nhiều nơi mà không có một nguồn dữ liệu chính.

## Dùng value object để gom dữ liệu và quy tắc liên quan

Một số giá trị có điều kiện hợp lệ riêng. Nếu một số lượng dương được dùng ở nhiều nơi, có thể tạo kiểu Quantity để bảo vệ điều kiện ngay khi giá trị được tạo.

~~~java
record PositiveQuantity(int value) {
    PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}
~~~

Sau đó, các phương thức có thể nhận PositiveQuantity thay vì int và không phải lặp lại kiểm tra số lượng dương ở mọi nơi. Đây là value object: nó biểu diễn một khái niệm trong miền nghiệp vụ và giữ quy tắc hợp lệ của khái niệm đó.

Không phải mọi primitive đều cần bọc trong một lớp riêng. Hãy cân nhắc khi giá trị có quy tắc riêng, được sử dụng nhiều lần, dễ bị nhầm với một loại dữ liệu khác hoặc cần các phép toán có ý nghĩa. Một kiểu mới nên làm rõ mô hình, không tạo thêm lớp chỉ để thay đổi cú pháp.

Các ví dụ khác:

- EmailAddress kiểm tra và chuẩn hóa địa chỉ theo quy tắc của ứng dụng.
- Percentage giới hạn giá trị trong miền cho phép.
- Money kết hợp số tiền với loại tiền và quy tắc làm tròn.
- DateRange bảo đảm ngày bắt đầu không sau ngày kết thúc.

Kiểm thử value object tập trung vào điều kiện khởi tạo và các phép toán được phép. Khi value object bất biến, sau khi được tạo hợp lệ, nó không thể bị caller sửa thành trạng thái không hợp lệ.

## Chọn cấu trúc dữ liệu phản ánh quy tắc

Cấu trúc dữ liệu cũng có thể giúp duy trì invariant:

| Nhu cầu nghiệp vụ | Biểu diễn phù hợp | Lý do |
|---|---|---|
| Danh sách cần giữ thứ tự | List | Thứ tự phần tử là một phần của hành vi |
| Tập phần tử không trùng | Set | Cấu trúc dữ liệu thể hiện tính duy nhất |
| Tra cứu theo mã định danh | Map | Khóa dùng để truy cập phần tử |
| Tập trạng thái hữu hạn | Enum hoặc kiểu giới hạn | Hạn chế giá trị ngoài miền |
| Giá trị không thay đổi sau khi tạo | Record hoặc lớp bất biến | Ngăn thay đổi ngoài ý muốn |
| Giá trị dẫn xuất từ dữ liệu gốc | Phương thức tính toán | Tránh trạng thái dư thừa và mâu thuẫn |

Ví dụ, nếu một đơn hàng không được có hai dòng hàng cùng mã sản phẩm, có thể dùng Map keyed by product ID hoặc xác thực tính duy nhất khi tạo danh sách. Nếu thứ tự dòng hàng có ý nghĩa trên hóa đơn, không nên dùng cấu trúc không bảo đảm thứ tự như một tập hợp không có thứ tự.

Cần nhớ rằng chọn Set không tự động giải quyết mọi quy tắc duy nhất: phải xác định tiêu chí bằng nhau của phần tử. Với đối tượng tùy chỉnh, equals và hashCode cần phản ánh đúng định danh nghiệp vụ. Tương tự, Map cần xác định cách xử lý khi khóa đã tồn tại.

## Bảo vệ invariant qua ranh giới và chuyển đổi trạng thái

Invariant có thể bị phá vỡ khi dữ liệu đi vào từ API, tệp, cơ sở dữ liệu hoặc thông điệp bên ngoài. Không nên tin rằng dữ liệu luôn hợp lệ chỉ vì mã nội bộ đã kiểm tra nó.

Hãy xác thực ở ranh giới nhận dữ liệu và tiếp tục bảo vệ invariant trong đối tượng sở hữu trạng thái. Nếu một API nhận số lượng dưới dạng chuỗi, lớp chuyển đổi cần xử lý chuỗi rỗng, ký tự không phải số và giá trị vượt miền kiểu số. Sau khi chuyển đổi thành kiểu miền hợp lệ, đối tượng Stock vẫn phải bảo vệ điều kiện của nó.

Với hệ thống có nhiều luồng hoặc nhiều tiến trình, việc kiểm tra rồi cập nhật phải được thực hiện theo cách nguyên tử ở phạm vi cần thiết. Ví dụ, hai yêu cầu cùng đọc thấy còn một chỗ có thể cùng cố giữ chỗ đó. Kiểm thử đơn vị tuần tự không đủ chứng minh hệ thống đồng thời không vượt sức chứa. Cần kiểm thử tích hợp và cơ chế giao dịch, khóa hoặc cập nhật có điều kiện phù hợp với kho dữ liệu.

Invariant trong bộ nhớ của một đối tượng và invariant được chia sẻ qua nhiều tiến trình có phạm vi khác nhau. Hãy đặt trách nhiệm bảo vệ tại nơi có thể kiểm soát thao tác thay đổi trạng thái.

## Kiểm thử invariant qua nhiều thao tác

Một kiểm thử đơn lẻ xác nhận một đường đi. Để tăng độ tin cậy, hãy kiểm tra chuỗi thao tác khác nhau và xác nhận invariant vẫn đúng sau mỗi bước.

Ví dụ:

1. Tạo kho có sức chứa 8.
2. Giữ 3 chỗ, còn 5.
3. Giữ tiếp 2 chỗ, còn 3.
4. Giải phóng 1 chỗ, còn 4.
5. Thử giữ 5 chỗ, thao tác bị từ chối và trạng thái vẫn còn 4 chỗ khả dụng.

Với miền dữ liệu rộng, có thể dùng kiểm thử tham số hoặc property-based testing để tạo nhiều chuỗi thao tác. Một thuộc tính cần giữ là reserved luôn không âm và không vượt capacity. Dữ liệu sinh ra phải có thể tái hiện khi phát hiện lỗi; lưu seed hoặc ví dụ thu gọn giúp điều tra dễ hơn.

Không nên chỉ kiểm tra rằng phương thức ném ngoại lệ. Hãy xác nhận trạng thái không bị thay đổi sau thao tác bị từ chối. Điều này đặc biệt quan trọng khi thao tác có nhiều bước cập nhật hoặc phụ thuộc bên ngoài.

## Những lỗi thiết kế thường gặp

- **Trường dữ liệu public hoặc setter tổng quát:** caller có thể bỏ qua quy tắc nghiệp vụ.
- **Lưu nhiều giá trị có thể suy ra:** các trường dễ mất đồng bộ sau một thao tác.
- **Dùng kiểu quá rộng:** chuỗi tùy ý cho trạng thái hoặc số thực cho số lượng nguyên cho phép dữ liệu ngoài miền.
- **Dùng null để biểu diễn nhiều ý nghĩa:** không phân biệt được chưa có, không biết, không áp dụng hoặc lỗi.
- **Chỉ kiểm tra ở giao diện:** dữ liệu từ API hoặc tác vụ nền có thể đi qua đường khác.
- **Chỉ kiểm thử trạng thái cuối:** bỏ sót việc trạng thái tạm thời hoặc trạng thái sau lỗi đã bị thay đổi.
- **Để nhiều lớp cùng sửa một trạng thái:** trách nhiệm bảo vệ invariant không còn rõ ràng.

Khi gặp những dấu hiệu này, hãy dùng kiểm thử để mô tả điều kiện cần duy trì. Sau đó chọn biểu diễn dữ liệu và ranh giới thay đổi giúp điều kiện đó được bảo vệ ở một nơi có trách nhiệm rõ ràng.

## Danh sách rà soát khi thiết kế trạng thái

- Invariant được diễn đạt thành điều kiện cụ thể và có thể kiểm thử.
- Kiểu dữ liệu phản ánh đúng miền giá trị và độ chính xác cần thiết.
- Constructor hoặc factory chỉ tạo trạng thái hợp lệ.
- Các trường có thể thay đổi được đóng gói.
- Mọi thao tác thay đổi trạng thái đều kiểm tra điều kiện trước khi cập nhật.
- Giá trị có thể suy ra không bị lưu dư thừa nếu không có lý do rõ ràng.
- Value object được dùng cho khái niệm có quy tắc riêng, không tạo abstraction không cần thiết.
- Cấu trúc collection phản ánh thứ tự, tính duy nhất và cách tra cứu của nghiệp vụ.
- Kiểm thử bao gồm trạng thái ban đầu, chuyển đổi hợp lệ, biên và thao tác bị từ chối.
- Sau thao tác thất bại, trạng thái vẫn thỏa invariant.
- Các rủi ro đồng thời và dữ liệu từ hệ thống ngoài được kiểm tra ở đúng cấp độ.

Thiết kế trạng thái tốt giúp những trạng thái sai khó được tạo ra và dễ bị phát hiện khi có thay đổi. Trong TDD, ta bắt đầu từ các ví dụ hành vi, dùng ca kiểm thử mới để làm lộ giả định chưa đúng, rồi chọn kiểu dữ liệu, value object, collection và ranh giới đóng gói phù hợp. Khi invariant được bảo vệ ngay tại nơi sở hữu trạng thái, mã trở nên dễ hiểu, dễ kiểm thử và an toàn hơn khi mở rộng.
