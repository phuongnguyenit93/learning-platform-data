# Giới hạn việc dùng chung dữ liệu thiết lập giữa các ca

Trong chương **Cấu trúc kiểm thử** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, mỗi ca kiểm thử cần có thể chạy độc lập và cho cùng kết quả dù được chạy riêng, chạy cùng cả bộ hay chạy theo thứ tự khác. Dữ liệu thiết lập (test fixture) giúp tạo trạng thái ban đầu cho kiểm thử, nhưng việc chia sẻ fixture có trạng thái thay đổi giữa nhiều ca có thể tạo ra phụ thuộc ẩn, khiến kiểm thử lúc thành công lúc thất bại.

Nguyên tắc quan trọng là chia sẻ dữ liệu bất biến khi điều đó giúp đơn giản hóa kiểm thử, còn dữ liệu có thể thay đổi nên được tạo riêng cho từng ca hoặc được khôi phục về trạng thái xác định trước mỗi lần chạy. Trong JUnit 5, cần hiểu vòng đời của test instance, cách dùng `@BeforeEach` và `@BeforeAll`, cũng như ảnh hưởng của tài nguyên bên ngoài như cơ sở dữ liệu, tệp và biến môi trường.

## Dữ liệu thiết lập và tính độc lập của kiểm thử

Fixture là dữ liệu và đối tượng cần chuẩn bị để thực hiện một kiểm thử. Chẳng hạn, khi kiểm tra chức năng giỏ hàng, fixture có thể gồm một khách hàng, hai sản phẩm và một giỏ hàng đã được tạo.

Một ca kiểm thử độc lập cần tự xác định trạng thái đầu vào và kiểm tra kết quả của chính nó. Nó không nên phụ thuộc vào việc một ca khác đã chạy trước, đã thêm dữ liệu hay đã khôi phục trạng thái hay chưa.

Ví dụ, hai kiểm thử sau cùng sử dụng một danh sách sản phẩm:

~~~java
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductCatalogTest {
    private static List<String> products;

    @BeforeAll
    static void setUpCatalog() {
        products = new ArrayList<>(List.of("Notebook", "Pen"));
    }

    @Test
    void startsWithTwoProducts() {
        assertEquals(2, products.size());
    }

    @Test
    void removesPenFromCatalog() {
        products.remove("Pen");

        assertEquals(1, products.size());
    }
}
~~~

Danh sách được tạo một lần trong `@BeforeAll` và dùng chung cho cả lớp. Nếu `removesPenFromCatalog` chạy trước, `startsWithTwoProducts` sẽ thất bại vì danh sách chỉ còn một phần tử. Nếu thứ tự chạy thay đổi, kết quả có thể đổi theo. Kiểm thử đầu tiên đã phụ thuộc vào trạng thái do kiểm thử thứ hai thay đổi.

Đây là dấu hiệu của chia sẻ trạng thái có thể thay đổi. Lỗi không nằm ở assertion mà ở cách chuẩn bị dữ liệu: fixture tồn tại lâu hơn phạm vi cần thiết và một ca có thể làm thay đổi đầu vào của ca khác.

## Chia sẻ dữ liệu bất biến, tạo riêng dữ liệu có thể thay đổi

Không phải mọi dữ liệu dùng chung đều nguy hiểm. Có thể chia sẻ hằng số, cấu hình hoặc đối tượng bất biến nếu không ca nào có thể sửa chúng.

Ví dụ, danh sách tên sản phẩm chỉ dùng làm dữ liệu tham chiếu có thể khai báo:

~~~java
private static final List<String> DEFAULT_PRODUCT_NAMES =
    List.of("Notebook", "Pen");
~~~

`List.of` tạo danh sách không thể thêm hoặc xóa phần tử. Chia sẻ một danh sách bất biến như vậy không tạo ra thay đổi trạng thái giữa các ca.

Tuy nhiên, cần phân biệt bất biến nông và bất biến sâu. Một danh sách không thể thay đổi cấu trúc vẫn có thể chứa các đối tượng có thể thay đổi. Nếu một phần tử có setter hoặc trạng thái nội bộ thay đổi được, ca kiểm thử vẫn có thể làm ảnh hưởng đến ca khác thông qua phần tử đó.

| Loại dữ liệu | Cách dùng chung | Lưu ý |
|---|---|---|
| Hằng số chuỗi, số hoặc enum | Có thể chia sẻ | Không có trạng thái thay đổi |
| Danh sách bất biến chứa giá trị bất biến | Thường an toàn | Các phần tử cũng cần bất biến |
| Record chỉ chứa giá trị bất biến | Có thể chia sẻ | Record không tự làm sâu các đối tượng mutable bên trong trở nên bất biến |
| Đối tượng có setter hoặc collection mutable | Nên tạo riêng cho mỗi ca | Một ca có thể làm thay đổi trạng thái của ca khác |
| Kết nối, transaction hoặc tài nguyên ngoài | Phải quản lý vòng đời rõ ràng | Cần đóng, rollback hoặc tạo namespace riêng |

Nếu cần thay đổi một danh sách trong kiểm thử, hãy tạo bản sao mutable riêng cho từng ca:

~~~java
private List<String> products;

@BeforeEach
void setUp() {
    products = new ArrayList<>(DEFAULT_PRODUCT_NAMES);
}
~~~

Mỗi lần chạy kiểm thử, `products` là một danh sách mới. Việc thêm, xóa hoặc sắp xếp lại phần tử trong một ca không ảnh hưởng đến dữ liệu gốc hoặc ca khác.

## Hiểu vòng đời test instance trong JUnit 5

JUnit 5 mặc định dùng vòng đời `PER_METHOD`: mỗi phương thức kiểm thử được chạy trên một instance mới của lớp kiểm thử. Vì vậy, các trường instance được khởi tạo lại theo instance mới. Tuy nhiên, trường static, tài nguyên ngoài và các đối tượng được lưu trong vùng dùng chung vẫn có thể tồn tại qua nhiều ca.

Ví dụ:

~~~java
class CartTest {
    private final List<String> items = new ArrayList<>();

    @Test
    void addsItem() {
        items.add("Notebook");
        assertEquals(1, items.size());
    }

    @Test
    void startsEmpty() {
        assertEquals(0, items.size());
    }
}
~~~

Với vòng đời mặc định của JUnit 5, mỗi phương thức chạy trên một instance mới, nên danh sách instance `items` được tạo mới. Hai kiểm thử không dùng chung danh sách này.

Nếu lớp được cấu hình thành `PER_CLASS`, JUnit dùng một instance cho các phương thức kiểm thử trong lớp. Khi đó, trường instance có thể giữ trạng thái qua các ca:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

import java.util.ArrayList;
import java.util.List;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedInstanceCartTest {
    private final List<String> items = new ArrayList<>();

    @Test
    void addsItem() {
        items.add("Notebook");
    }

    @Test
    void expectsEmptyCart() {
        // Kết quả phụ thuộc vào việc addsItem đã chạy hay chưa.
    }
}
~~~

Với `PER_CLASS`, cần chủ động khôi phục fixture trước mỗi ca hoặc thiết kế lớp kiểm thử sao cho không giữ trạng thái mutable dùng chung. Không nên dựa vào thứ tự chạy để làm sạch dữ liệu.

## Dùng `@BeforeEach` cho fixture riêng của từng ca

`@BeforeEach` chạy trước mỗi phương thức kiểm thử. Đây thường là nơi phù hợp để tạo các đối tượng mutable cần trạng thái ban đầu giống nhau.

Sửa ví dụ danh mục sản phẩm:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductCatalogTest {
    private List<String> products;

    @BeforeEach
    void setUp() {
        products = new ArrayList<>(List.of("Notebook", "Pen"));
    }

    @Test
    void startsWithTwoProducts() {
        assertEquals(2, products.size());
    }

    @Test
    void removesPenFromCatalog() {
        products.remove("Pen");

        assertEquals(1, products.size());
    }
}
~~~

Mỗi ca bắt đầu với hai sản phẩm, bất kể ca khác đã thay đổi danh sách của nó ra sao. Phần thiết lập nằm gần lớp kiểm thử và thể hiện rõ trạng thái ban đầu.

Có thể đặt việc tạo fixture trong phương thức trợ giúp khi nhiều kiểm thử cần cùng một cấu trúc dữ liệu. Hãy bảo đảm phương thức trợ giúp tạo đối tượng mới ở mỗi lần gọi, thay vì trả về một đối tượng mutable được lưu trong trường static.

## Khi nào nên dùng `@BeforeAll`?

`@BeforeAll` chạy một lần trước các kiểm thử trong lớp. Nó phù hợp với việc khởi tạo đắt đỏ nhưng không bị thay đổi giữa các ca, chẳng hạn tải một tập dữ liệu bất biến hoặc khởi động một dịch vụ dùng chung có vòng đời được quản lý rõ ràng.

Với vòng đời mặc định `PER_METHOD`, phương thức `@BeforeAll` thường phải là static. Nếu dùng `@TestInstance(PER_CLASS)`, phương thức này có thể là instance method.

Không nên đặt dữ liệu mutable của từng ca vào `@BeforeAll` chỉ để tiết kiệm vài dòng thiết lập. Nếu một ca thay đổi dữ liệu đó, các ca khác có thể nhận trạng thái khác với dự kiến. Khi thật sự cần dùng chung tài nguyên đắt đỏ, hãy chia sẻ phần tài nguyên nền và tạo dữ liệu hoặc transaction riêng cho từng ca.

Ví dụ, có thể chia sẻ một đối tượng cấu hình bất biến:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PricingServiceTest {
    private PricingRules rules;

    @BeforeAll
    void loadRules() {
        rules = PricingRules.standard();
    }
}
~~~

Nếu `PricingRules` là bất biến, các kiểm thử có thể cùng đọc. Nếu nó có thể thay đổi, cần tạo bản sao hoặc khôi phục trạng thái trước từng ca.

## Dùng factory hoặc builder để tạo dữ liệu mới

Khi fixture phức tạp, việc lặp lại nhiều dòng khởi tạo làm kiểm thử khó đọc. Có thể dùng factory hoặc test data builder để tạo dữ liệu nhất quán mà vẫn cấp phát đối tượng mới.

Ví dụ:

~~~java
final class OrderMother {
    static Order standardOrder() {
        return new Order(
            "ORDER-100",
            new ArrayList<>(List.of(
                new OrderLine("Notebook", 2),
                new OrderLine("Pen", 1)
            ))
        );
    }
}
~~~

Mỗi lần gọi `standardOrder()` tạo một Order mới và một danh sách dòng hàng mới. Kiểm thử có thể sửa danh sách của đơn hàng mà không làm thay đổi đơn hàng trong ca khác.

~~~java
class OrderTest {
    @Test
    void canRemoveLineFromOrder() {
        Order order = OrderMother.standardOrder();

        order.removeLine("Pen");

        assertEquals(1, order.lines().size());
    }

    @Test
    void standardOrderContainsTwoLines() {
        Order order = OrderMother.standardOrder();

        assertEquals(2, order.lines().size());
    }
}
~~~

Tên factory nên diễn đạt trạng thái nghiệp vụ, chẳng hạn `standardOrder`, `orderWithTwoItems` hoặc `customerWithActiveMembership`. Tránh một factory quá tổng quát với nhiều tham số boolean như `createOrder(true, false, true)`; lời gọi như vậy khó hiểu và dễ tạo tổ hợp dữ liệu không hợp lệ.

Với test data builder, có thể cung cấp các giá trị mặc định hợp lệ và cho phép ghi đè những thuộc tính liên quan đến hành vi đang kiểm tra. Builder vẫn nên tạo một đối tượng mới cho mỗi lần `build()`.

## Chỉ chia sẻ phần thiết lập thật sự chung

Một lớp kiểm thử có thể có dữ liệu chung nhưng không phải mọi ca đều cần toàn bộ dữ liệu đó. Nếu `@BeforeEach` tạo nhiều đối tượng, gọi nhiều dịch vụ hoặc chuẩn bị một đồ thị dữ liệu lớn cho mọi ca, thời gian chạy sẽ tăng và mục đích từng kiểm thử trở nên khó thấy.

Hãy chia fixture theo nhu cầu:

- Dùng phương thức factory nhỏ cho các đối tượng thường gặp.
- Tạo dữ liệu đặc biệt ngay trong ca cần nó.
- Tách các nhóm kiểm thử có setup rất khác nhau thành lớp riêng khi điều đó làm rõ phạm vi.
- Không tạo sẵn nhiều đối tượng mà kiểm thử không sử dụng.
- Không đưa logic nghiệp vụ phức tạp vào setup; nếu cần kiểm tra hành vi, hãy gọi API công khai hoặc factory của sản phẩm.

Ví dụ, kiểm thử giá đơn hàng không cần tạo tài khoản, địa chỉ giao hàng và lịch sử thanh toán nếu những dữ liệu đó không ảnh hưởng đến phép tính. Fixture càng nhỏ, nguyên nhân thất bại càng dễ tìm.

## Quản lý dữ liệu và tài nguyên bên ngoài

Cô lập kiểm thử không chỉ liên quan đến trường trong lớp kiểm thử. Cơ sở dữ liệu, hệ thống tệp, hàng đợi, biến môi trường, cổng mạng và dịch vụ bên ngoài đều có thể tạo trạng thái dùng chung.

### Cơ sở dữ liệu

Nếu nhiều kiểm thử dùng chung một cơ sở dữ liệu, chúng có thể đọc hoặc ghi cùng bản ghi. Một kiểm thử xóa dữ liệu có thể làm ca khác thất bại.

Các cách cô lập thường dùng:

- Tạo dữ liệu riêng với mã định danh duy nhất cho từng ca.
- Chạy mỗi ca trong transaction và rollback sau khi hoàn tất nếu cách ứng dụng và bộ kiểm thử hỗ trợ.
- Dùng schema hoặc database riêng cho từng worker hoặc nhóm kiểm thử.
- Dọn dữ liệu do chính ca tạo ra trong bước teardown.
- Tránh phụ thuộc vào thứ tự hoặc số lượng bản ghi có sẵn từ lần chạy trước.

Rollback transaction không phải lúc nào cũng cô lập được mọi tác dụng phụ. Một số thao tác gửi thông điệp, gọi dịch vụ khác hoặc chạy qua kết nối riêng có thể không nằm trong transaction đang rollback. Hãy hiểu ranh giới transaction thực tế.

### Hệ thống tệp

Dùng thư mục tạm riêng cho mỗi ca và xóa sau khi hoàn tất. Trong JUnit 5, `@TempDir` có thể cấp thư mục tạm cho kiểm thử:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ReportWriterTest {
    @TempDir
    Path tempDir;

    @Test
    void writesReportToTemporaryDirectory() throws Exception {
        Path report = tempDir.resolve("report.txt");

        new ReportWriter().write(report, "completed");

        assertTrue(report.toFile().exists());
    }
}
~~~

Không nên ghi vào cùng một tệp cố định trong thư mục dự án cho nhiều ca. Nếu hai kiểm thử chạy song song, chúng có thể ghi đè hoặc xóa tệp của nhau.

### Dịch vụ bên ngoài

Với kiểm thử đơn vị, dùng stub, fake hoặc mock để điều khiển phản hồi của dịch vụ bên ngoài. Mỗi ca nên có test double riêng nếu nó lưu lời gọi hoặc trạng thái. Không chia sẻ một mock mutable giữa các ca vì lịch sử tương tác của ca trước có thể ảnh hưởng đến assertion của ca sau.

Nếu cần kiểm tra kết nối thật, dùng kiểm thử tích hợp với tài nguyên được quản lý rõ ràng và dữ liệu cô lập. Đóng kết nối, dừng container hoặc xóa tài nguyên trong teardown phù hợp.

## Thiết lập và dọn dẹp phải đối xứng

Mỗi ca cần có trạng thái bắt đầu rõ ràng và cách giải phóng tài nguyên mà nó tạo ra. Trong JUnit 5, `@BeforeEach` thường tạo fixture, còn `@AfterEach` có thể đóng hoặc xóa tài nguyên sau ca.

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ConnectionTest {
    private TestConnection connection;

    @BeforeEach
    void setUp() {
        connection = TestConnection.open();
    }

    @AfterEach
    void tearDown() {
        if (connection != null) {
            connection.close();
        }
    }

    @Test
    void canReadFromConnection() {
        // Thực hiện và xác nhận hành vi.
    }
}
~~~

Ưu tiên dùng try-with-resources khi tài nguyên triển khai `AutoCloseable`, vì phạm vi đóng được thể hiện ngay tại nơi sử dụng:

~~~java
@Test
void readsFromTemporaryConnection() throws Exception {
    try (TestConnection connection = TestConnection.open()) {
        // Thực hiện và xác nhận hành vi.
    }
}
~~~

Không nên dùng một phương thức teardown chung để xóa mọi dữ liệu trong một môi trường dùng chung. Nó có thể xóa dữ liệu của kiểm thử khác hoặc của người đang làm việc. Dọn đúng tài nguyên do ca hiện tại tạo ra.

## Kiểm thử chạy song song và trạng thái toàn cục

Khi bộ kiểm thử chạy song song, các lỗi do chia sẻ mutable state thường xuất hiện rõ hơn. Hai ca có thể cùng sửa một biến static, cùng ghi một tệp hoặc cùng cập nhật một bản ghi.

Giải pháp ưu tiên là cô lập dữ liệu và tài nguyên theo ca:

- Mỗi ca tạo đối tượng mutable riêng.
- Mỗi ca dùng khóa hoặc thư mục tạm riêng khi thao tác với tài nguyên ngoài.
- Không dùng biến static mutable để lưu kết quả trung gian của kiểm thử.
- Không dựa vào thứ tự chạy hoặc thời gian chờ tùy ý.
- Dùng cơ chế khóa tài nguyên của JUnit chỉ khi tài nguyên toàn cục thực sự không thể cô lập và cần điều phối truy cập.

Một khóa có thể ngăn hai ca truy cập cùng tài nguyên đồng thời, nhưng không tự làm cho fixture sạch giữa các lần chạy. Nếu trạng thái không được reset, kết quả vẫn có thể phụ thuộc vào ca đã chạy trước đó.

## Nhận diện dấu hiệu chia sẻ dữ liệu quá mức

Một số dấu hiệu cho thấy các ca đang phụ thuộc vào fixture chung:

- Một kiểm thử chạy riêng thì xanh nhưng chạy cùng cả lớp lại đỏ.
- Kết quả thay đổi khi bật hoặc tắt chạy song song.
- Phải chạy một ca “khởi tạo dữ liệu” trước một ca khác.
- Có nhiều trường static mutable trong lớp kiểm thử.
- Các kiểm thử gọi chung một đối tượng có setter hoặc collection mutable.
- Thêm một kiểm thử mới khiến các kiểm thử cũ thất bại dù mã sản phẩm không đổi.
- Setup hoặc teardown xóa dữ liệu mà ca khác cũng sử dụng.

Khi gặp lỗi không ổn định, hãy chạy riêng từng ca, chạy cả lớp theo thứ tự khác nhau nếu công cụ hỗ trợ, rồi kiểm tra fixture và tài nguyên bên ngoài. Đừng vội thêm thời gian chờ hoặc đổi thứ tự chạy để che triệu chứng. Hãy tìm trạng thái nào đang được chia sẻ và ai có quyền thay đổi nó.

## Những lỗi thường gặp khi tổ chức fixture

- **Đưa mọi dữ liệu vào `@BeforeAll`:** fixture mutable sống quá lâu và dễ bị thay đổi bởi nhiều ca.
- **Dùng chung đối tượng để tiết kiệm khởi tạo:** các ca làm thay đổi trạng thái của nhau.
- **Nhầm `final` với bất biến:** tham chiếu không đổi nhưng đối tượng được tham chiếu vẫn có thể mutable.
- **Factory trả về cùng một instance:** tên factory gợi ý tạo mới nhưng thực tế lại trả về đối tượng dùng chung.
- **Setup quá lớn:** mọi ca đều phải chuẩn bị tài nguyên không liên quan.
- **Teardown xóa quá rộng:** có thể ảnh hưởng đến kiểm thử khác hoặc dữ liệu ngoài phạm vi ca hiện tại.
- **Dựa vào thứ tự chạy:** che giấu sự phụ thuộc thay vì loại bỏ nó.
- **Chia sẻ mock hoặc fake có trạng thái:** lịch sử lời gọi hoặc dữ liệu của ca trước còn tồn tại.

## Danh sách rà soát cho mỗi lớp kiểm thử

- Mỗi ca có thể chạy độc lập và cho kết quả ổn định.
- Fixture mutable được tạo mới hoặc reset trước từng ca.
- Dữ liệu dùng chung thực sự bất biến, kể cả các phần tử bên trong.
- `@BeforeAll` chỉ chứa phần khởi tạo dùng chung có vòng đời phù hợp.
- `@BeforeEach` tạo trạng thái ban đầu cho từng ca.
- Factory hoặc builder trả về đối tượng mới, với giá trị mặc định hợp lệ.
- Tài nguyên ngoài được cô lập, đóng hoặc rollback đúng phạm vi.
- Teardown chỉ dọn dữ liệu do ca hiện tại tạo ra.
- Kiểm thử không phụ thuộc thứ tự và có thể chạy song song nếu cấu hình cho phép.
- Khi một ca thất bại, có thể tái hiện lỗi mà không cần chạy một ca khác trước.

Giới hạn việc dùng chung dữ liệu thiết lập giúp mỗi kiểm thử trở thành một ví dụ đáng tin cậy về hành vi. Hãy chia sẻ những giá trị bất biến, tạo mới dữ liệu có thể thay đổi, quản lý vòng đời fixture bằng các hook phù hợp và cô lập tài nguyên bên ngoài. Khi một ca không thể làm thay đổi đầu vào của ca khác, bộ kiểm thử sẽ ổn định hơn, dễ chạy song song và cung cấp phản hồi TDD nhanh, rõ ràng.
