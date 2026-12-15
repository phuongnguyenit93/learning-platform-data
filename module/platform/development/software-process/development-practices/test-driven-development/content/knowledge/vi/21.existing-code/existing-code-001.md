# Khó khăn khi áp dụng TDD cho mã chưa có kiểm thử

Trong chương **Mã nguồn có sẵn** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, áp dụng Test-Driven Development (TDD) cho một hệ thống chưa có kiểm thử khó hơn phát triển tính năng mới. Mã hiện tại có thể đã phục vụ người dùng nhiều năm, nhưng hành vi thực tế chưa được ghi lại đầy đủ. Một thay đổi nhỏ có thể ảnh hưởng đến luồng khác, còn việc viết test ngay có thể buộc người phát triển phải hiểu một khối mã lớn, nhiều phụ thuộc và nhiều tác dụng phụ.

Cách tiếp cận an toàn là tạo một vùng có thể kiểm tra quanh phần cần thay đổi, ghi nhận hành vi hiện tại bằng characterization tests, rồi tiến từng lát nhỏ theo Red–Green–Refactor. Không cần viết test cho toàn bộ hệ thống trước khi sửa. Hãy ưu tiên hành vi đang được thay đổi, các ranh giới có rủi ro và những quy tắc có thể được xác nhận bằng ví dụ rõ ràng.

## Vì sao mã chưa có kiểm thử khó áp dụng TDD?

Trong mã mới, người phát triển thường có thể thiết kế API và phụ thuộc sao cho dễ kiểm tra. Trong mã cũ, thiết kế đã được định hình bởi lịch sử phát triển, yêu cầu thay đổi, giới hạn hạ tầng và các quyết định trước đây. Một số khó khăn thường gặp:

- **Không biết đầy đủ hành vi hiện tại:** tài liệu có thể cũ, quy tắc nằm rải rác trong điều kiện và người hiểu hệ thống không còn tham gia.
- **Phụ thuộc bị ẩn:** phương thức tự mở kết nối, đọc đồng hồ hệ thống, truy cập biến static hoặc gọi dịch vụ bên ngoài.
- **Trách nhiệm trộn lẫn:** một phương thức vừa đọc dữ liệu, tính toán, ghi database, gửi email và xử lý lỗi.
- **Thiếu điểm thay thế phụ thuộc:** không thể truyền fake hoặc stub vào vì mã tạo dependency trực tiếp.
- **Trạng thái toàn cục:** singleton, cache static hoặc dữ liệu dùng chung làm kết quả phụ thuộc thứ tự chạy.
- **Tác dụng phụ khó hoàn tác:** thao tác có thể gửi thông điệp, tạo giao dịch hoặc cập nhật nhiều bảng.
- **Thời gian chạy và môi trường phức tạp:** phải khởi động nhiều dịch vụ mới thực hiện được một kiểm thử.
- **Hợp đồng không rõ:** người gọi có thể đang dựa vào một hành vi tình cờ mà không ai ghi thành yêu cầu.

Những vấn đề này không có nghĩa là phải viết lại hệ thống. Viết lại toàn bộ thường tạo ra một khoảng thời gian dài không có bảo vệ kiểm thử và có thể làm mất các hành vi chưa được hiểu hết. Nên bắt đầu từ một thay đổi cụ thể và tạo đủ khả năng kiểm tra quanh vùng đó.

## Phân biệt characterization test với kiểm thử yêu cầu mới

Khi chưa hiểu rõ mã cũ, cần phân biệt hai loại kiểm thử.

**Characterization test** ghi nhận điều chương trình hiện đang làm với một đầu vào cụ thể. Mục tiêu ban đầu là mô tả hành vi quan sát được, kể cả khi hành vi đó chưa được tài liệu hóa.

**Acceptance hoặc regression test cho yêu cầu** xác nhận hành vi mà sản phẩm cần có. Expected được xác định từ yêu cầu nghiệp vụ đã thống nhất, không phải chỉ từ kết quả hiện tại của mã.

Hai loại có thể trùng nhau khi hành vi hiện tại đúng với hợp đồng. Nhưng nếu mã hiện tại có lỗi, không nên biến lỗi đó thành quy tắc mong muốn chỉ vì characterization test đang xanh.

Ví dụ, hệ thống cũ tính phí giao hàng. Một characterization test có thể ghi nhận kết quả hiện tại cho một số địa chỉ và trọng lượng. Sau khi xác minh với chủ sản phẩm, nhóm có thể phát hiện rằng một nhóm mã bưu chính đang bị tính sai. Khi đó:

- Giữ test mô tả hành vi hợp lệ cần được bảo toàn.
- Viết test yêu cầu mới cho cách tính đúng.
- Ghi nhận rõ test nào đang mô tả hiện trạng và test nào đang bảo vệ hành vi đích.
- Sửa mã để đạt hợp đồng đã thống nhất.

Không nên thay đổi expected chỉ để làm test xanh khi chưa hiểu vì sao kết quả cũ khác kết quả mong muốn.

## Bắt đầu bằng một vùng thay đổi nhỏ

Đừng bắt đầu bằng mục tiêu “bao phủ toàn bộ hệ thống”. Chọn một thay đổi có phạm vi rõ, chẳng hạn:

- Sửa cách tính chiết khấu cho một loại khách hàng.
- Bổ sung kiểm tra dữ liệu trước khi lưu.
- Thay đổi quy tắc chuyển trạng thái đơn hàng.
- Sửa cách xử lý phản hồi từ payment gateway.
- Thêm trường vào kết quả API.
- Sửa lỗi xử lý một trường hợp biên đã được tái hiện.

Ưu tiên vùng mã có giá trị nghiệp vụ cao, thường xuyên thay đổi hoặc có rủi ro khi sửa. Xác định đầu vào, kết quả, trạng thái và tác dụng phụ có liên quan. Sau đó tìm điểm gọi công khai gần nhất mà có thể quan sát hành vi.

Một phương thức nội bộ lớn có thể khó kiểm tra trực tiếp. Nhưng nếu nó được gọi qua service, API hoặc command handler, hãy bắt đầu từ ranh giới đó. Kiểm thử ở ranh giới giúp ghi lại hành vi mà caller thực sự sử dụng và cho phép refactor phần bên trong sau này.

## Ghi nhận hành vi hiện tại bằng characterization test

Giả sử hệ thống có một dịch vụ tính tổng đơn hàng. Mã cũ có thể đọc khách hàng từ một lớp database static, lấy ngày hiện tại trực tiếp và tính giảm giá trong cùng phương thức:

~~~java
final class LegacyOrderService {
    long totalFor(String customerId, List<OrderLine> lines) {
        Customer customer = LegacyDatabase.findCustomer(customerId);

        long subtotal = lines.stream()
            .mapToLong(line -> line.unitPrice() * line.quantity())
            .sum();

        if (customer.isVip()
                && LocalDate.now().isBefore(customer.vipUntil())) {
            subtotal = subtotal * 90 / 100;
        }

        return subtotal;
    }
}
~~~

Đây là ví dụ minh họa một dạng mã khó kiểm tra: phương thức tự truy cập database và tự đọc ngày hệ thống. Trước khi thay đổi cấu trúc, hãy tìm hiểu cách tạo dữ liệu khách hàng và gọi dịch vụ trong môi trường hiện tại.

Một characterization test có thể dùng fixture database thử nghiệm để ghi nhận một hành vi đang tồn tại:

~~~java
@Test
void recordsCurrentTotalForVipCustomer() {
    TestDatabase.insertCustomer(
        "C-101",
        true,
        LocalDate.MAX
    );

    LegacyOrderService service = new LegacyOrderService();

    long total = service.totalFor(
        "C-101",
        List.of(new OrderLine(100_000, 2))
    );

    assertEquals(180_000, total);
}
~~~

Ví dụ giả định ngày chạy nằm trước ngày hết hạn và quy tắc VIP đang áp dụng giảm 10%. Trong test thực tế, cần cố định thời gian hoặc chọn fixture ngày phù hợp để tránh phụ thuộc ngày chạy. Nếu chưa thể kiểm soát đồng hồ, hãy ghi nhận giới hạn này và tạo seam thời gian ở bước kế tiếp.

Test đầu tiên có thể chậm vì phải khởi tạo database. Dù vậy, nó cung cấp một điểm quan sát cho hành vi hiện tại. Sau khi có test bảo vệ, có thể tách phần tính toán ra khỏi database để tạo vòng kiểm thử nhanh hơn.

## Tạo seam để kiểm soát phụ thuộc

Seam là một điểm trong thiết kế cho phép thay đổi cách một phần mã được gọi hoặc phụ thuộc mà không phải viết lại toàn bộ hệ thống. Có thể tạo seam bằng constructor injection, interface, function parameter, wrapper hoặc tách phương thức.

Mục tiêu không phải thêm abstraction ở mọi nơi. Hãy tạo seam đúng tại phụ thuộc đang cản trở việc kiểm tra hành vi.

Các loại seam thường gặp:

| Loại seam | Cách tạo | Khi hữu ích |
|---|---|---|
| Object seam | Tiêm interface hoặc collaborator qua constructor | Database, gateway, repository, clock |
| Function seam | Truyền hàm hoặc callback | Đọc thời gian, sinh ID, tính toán có thể thay thế |
| Wrapper seam | Bọc API static hoặc thư viện bên ngoài bằng lớp nhỏ | Mã cũ gọi static API khó mock |
| Branch seam | Chuyển dần lời gọi cũ sang abstraction mới | Thay adapter hoặc triển khai mà không đổi caller cùng lúc |
| Data seam | Tạo dữ liệu vào/ra rõ ràng qua DTO hoặc value object | Tách logic thuần khỏi I/O |

Một seam tốt có hợp đồng nhỏ, tên rõ ràng và chỉ bao bọc phần cần kiểm soát. Tránh tạo interface cho mọi lớp chỉ vì muốn mock; đối tượng thuần, nhanh và xác định thường nên dùng thật.

## Tiêm Clock và repository mà không đổi hành vi

Tiếp tục ví dụ trên. Tách database và thời gian thành hai phụ thuộc có thể truyền vào. Giữ constructor mặc định để các caller hiện tại vẫn hoạt động trong giai đoạn chuyển đổi:

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.util.List;

interface CustomerReader {
    Customer findById(String customerId);
}

final class LegacyOrderService {
    private final CustomerReader customers;
    private final Clock clock;

    LegacyOrderService() {
        this(LegacyDatabase::findCustomer, Clock.systemDefaultZone());
    }

    LegacyOrderService(CustomerReader customers, Clock clock) {
        this.customers = customers;
        this.clock = clock;
    }

    long totalFor(String customerId, List<OrderLine> lines) {
        Customer customer = customers.findById(customerId);

        long subtotal = lines.stream()
            .mapToLong(line -> line.unitPrice() * line.quantity())
            .sum();

        LocalDate today = LocalDate.now(clock);

        if (customer.isVip() && today.isBefore(customer.vipUntil())) {
            subtotal = subtotal * 90 / 100;
        }

        return subtotal;
    }
}
~~~

Constructor mặc định giữ cách tạo service cũ cho ứng dụng. Constructor thứ hai cho phép test cung cấp CustomerReader và Clock điều khiển được.

Kiểm thử đơn vị có thể dùng fake reader và Clock.fixed:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyOrderServiceUnitTest {
    @Test
    void appliesVipDiscountBeforeExpiry() {
        CustomerReader customers = id -> new Customer(
            id,
            true,
            LocalDate.of(2026, 12, 31)
        );
        Clock clock = Clock.fixed(
            Instant.parse("2026-06-01T00:00:00Z"),
            ZoneOffset.UTC
        );
        LegacyOrderService service =
            new LegacyOrderService(customers, clock);

        long total = service.totalFor(
            "C-101",
            List.of(new OrderLine(100_000, 2))
        );

        assertEquals(180_000, total);
    }
}
~~~

Giờ đây quy tắc tính toán có thể được kiểm tra nhanh trong bộ nhớ. Test database ban đầu vẫn có giá trị để xác nhận constructor mặc định và adapter thật. Hai loại kiểm thử cung cấp bằng chứng khác nhau.

Khi thêm seam, không nên thay đổi đồng thời công thức nghiệp vụ, cấu trúc database và API. Trước tiên chỉ chuyển cách lấy phụ thuộc, chạy lại characterization test, rồi mới tiếp tục thay đổi hành vi.

## Tách logic thuần khỏi I/O

Một phương thức cũ có thể trộn nhiều việc:

1. Đọc dữ liệu từ database.
2. Kiểm tra trạng thái.
3. Tính toán.
4. Ghi dữ liệu.
5. Gửi thông điệp hoặc email.

Hãy xác định phần nào là quy tắc thuần có thể nhận dữ liệu qua tham số và trả kết quả. Phần đó thường dễ kiểm tra nhất.

Ví dụ, tách phép tính giá thành một policy:

~~~java
final class OrderPricing {
    long total(Customer customer, List<OrderLine> lines, LocalDate today) {
        long subtotal = lines.stream()
            .mapToLong(line -> line.unitPrice() * line.quantity())
            .sum();

        if (customer.isVip() && today.isBefore(customer.vipUntil())) {
            return subtotal * 90 / 100;
        }

        return subtotal;
    }
}
~~~

Service điều phối I/O và gọi policy:

~~~java
final class OrderService {
    private final CustomerReader customers;
    private final Clock clock;
    private final OrderPricing pricing;

    OrderService(
        CustomerReader customers,
        Clock clock,
        OrderPricing pricing
    ) {
        this.customers = customers;
        this.clock = clock;
        this.pricing = pricing;
    }

    long totalFor(String customerId, List<OrderLine> lines) {
        Customer customer = customers.findById(customerId);
        LocalDate today = LocalDate.now(clock);

        return pricing.total(customer, lines, today);
    }
}
~~~

Có thể kiểm tra OrderPricing bằng đối tượng thật, không cần mock:

~~~java
@Test
void doesNotApplyVipDiscountOnExpiryDate() {
    Customer customer = new Customer(
        "C-101",
        true,
        LocalDate.of(2026, 6, 1)
    );
    OrderPricing pricing = new OrderPricing();

    long total = pricing.total(
        customer,
        List.of(new OrderLine(100_000, 2)),
        LocalDate.of(2026, 6, 1)
    );

    assertEquals(200_000, total);
}
~~~

Việc tách logic không tự động bảo đảm mã đúng. Characterization test bảo vệ hành vi cũ trong khi extraction diễn ra; các test mới xác nhận quy tắc sau khi đã làm rõ hợp đồng.

## Khi không thể kiểm tra toàn bộ luồng

Một số hệ thống chỉ có thể chạy qua giao diện người dùng, batch job hoặc môi trường tích hợp nặng. Nếu chưa thể tạo unit test, hãy tìm cách kiểm tra một lát nhỏ hơn:

- Gọi một phương thức public với dữ liệu thử nghiệm đã cô lập.
- Tách một phép tính hoặc mapper ra thành lớp nhỏ.
- Bọc một dependency tĩnh bằng adapter.
- Tạo một test harness hoặc command dành riêng cho môi trường thử nghiệm.
- Ghi nhận output của một đầu vào ổn định bằng characterization test.
- Dùng dữ liệu fixture nhỏ thay cho bản sao toàn bộ production.

Nếu không thể tạo seam ngay, một kiểm thử tích hợp chậm vẫn có thể là bước đầu. Sau khi nó bảo vệ được hành vi, hãy cải thiện khả năng kiểm tra trong những thay đổi tiếp theo. Đừng để việc thiếu unit test trở thành lý do trì hoãn mọi kiểm thử.

## Golden master và snapshot test: dùng có chủ đích

Với hệ thống tạo output lớn hoặc phức tạp, có thể khó viết expected thủ công. Golden master (hay approval/snapshot test trong một số công cụ) lưu lại output hiện tại để so sánh với lần chạy sau.

Ví dụ, một báo cáo CSV có hàng trăm cột có thể được tạo từ fixture ổn định và so sánh với file expected đã được xem xét. Cách này hữu ích khi cần phát hiện thay đổi không mong muốn trong output.

Tuy nhiên, golden master có rủi ro:

- Nó ghi lại cả lỗi hiện tại nếu không kiểm tra nội dung trước khi chấp nhận.
- Một thay đổi nhỏ không liên quan có thể tạo diff lớn.
- Snapshot có thể che khuất ý nghĩa nghiệp vụ nếu chỉ nhìn file mà không có assertion cụ thể.
- Nếu dữ liệu chứa thời gian, ID ngẫu nhiên hoặc thứ tự không ổn định, snapshot sẽ chập chờn.

Để sử dụng có trách nhiệm:

1. Tạo fixture nhỏ và xác định.
2. Chuẩn hóa dữ liệu không ổn định như timestamp hoặc ID sinh tự động.
3. Xem xét snapshot ban đầu với người hiểu hợp đồng.
4. Bổ sung assertion cụ thể cho các quy tắc quan trọng.
5. Chỉ cập nhật golden master khi thay đổi output đã được xác nhận là có chủ đích.

Snapshot là công cụ ghi nhận thay đổi, không phải nguồn chân lý tự động về yêu cầu.

## Kiểm soát thời gian, ngẫu nhiên và trạng thái toàn cục

Mã cũ thường gọi trực tiếp các nguồn không xác định:

- **LocalDate.now()** hoặc **Instant.now()**.
- **UUID.randomUUID()** hoặc random generator dùng chung.
- Biến môi trường và system properties.
- Singleton mutable hoặc static cache.
- Thread, executor và callback bất đồng bộ.
- File path hoặc cổng mạng cố định.

Các nguồn này khiến kiểm thử phụ thuộc máy, thời điểm và thứ tự chạy. Hãy tạo seam để truyền dữ liệu hoặc adapter có thể điều khiển:

- Tiêm **Clock** để kiểm tra hạn dùng và ngày nghiệp vụ.
- Tiêm ID generator hoặc dùng ID fixture ổn định.
- Truyền cấu hình qua constructor thay vì đọc global ở giữa logic.
- Tạo instance riêng hoặc reset state giữa các ca.
- Dùng fake scheduler hoặc chờ điều kiện với timeout thay cho sleep cố định.
- Dùng thư mục tạm và cổng được cấp riêng khi kiểm tra I/O.

Không nên xóa bỏ hành vi ngẫu nhiên của sản phẩm chỉ để test dễ hơn. Hãy kiểm tra cách ứng dụng sử dụng nguồn ngẫu nhiên và kiểm soát nguồn đó ở ranh giới.

## Xử lý database và transaction trong mã cũ

Database thường là phụ thuộc khó nhất vì một service cũ có thể tự mở connection, commit và ghi nhiều bảng. Một test bao quanh service không thể rollback nếu service dùng connection riêng và tự commit.

Có thể tiến dần:

1. Tạo database thử nghiệm hoặc schema riêng.
2. Ghi characterization test cho một hành vi ghi/đọc quan trọng.
3. Đưa thao tác truy cập database qua repository hoặc gateway có hợp đồng nhỏ.
4. Cho phép truyền connection hoặc transaction từ bên ngoài nếu kiến trúc cho phép.
5. Dùng fake repository cho unit test của logic điều phối.
6. Giữ integration test với database thật để kiểm tra SQL, constraint và transaction.
7. Xác nhận cleanup chỉ xóa dữ liệu do test tạo.

Đừng giả định transaction test bao quanh sẽ rollback được mọi thao tác. Cần xác minh code đang dùng cùng connection và không tự commit. Nếu không thể đảm bảo, dùng ID duy nhất hoặc schema riêng để cô lập.

## Thêm kiểm thử mà không đóng băng lỗi cũ

Một hệ thống lâu năm có thể có hành vi sai nhưng đã được người dùng thích nghi hoặc một hệ thống khác đang dựa vào. Khi ghi characterization test, hãy đánh dấu rõ các hành vi cần giữ và các hành vi đang được điều tra.

Có thể lập bảng quyết định:

| Hành vi quan sát được | Đã được xác nhận là hợp đồng? | Cách xử lý |
|---|---|---|
| Kết quả đúng theo yêu cầu hiện tại | Có | Bảo vệ bằng regression test |
| Hành vi tình cờ nhưng caller đang phụ thuộc | Chưa rõ | Điều tra caller và xác nhận trước khi thay đổi |
| Lỗi đã được xác nhận | Không | Viết test yêu cầu đúng, rồi sửa hành vi |
| Output cũ không có tài liệu | Chưa rõ | Dùng characterization test tạm thời và rà soát expected |
| Hành vi không còn được sử dụng | Không | Có thể loại bỏ sau khi xác nhận không còn caller |

Đừng xem một test xanh là bằng chứng rằng hành vi đó đúng về nghiệp vụ. Test chỉ xác nhận rằng mã đang tạo ra kết quả được viết trong expected. Chất lượng expected phụ thuộc vào việc hiểu yêu cầu và người dùng.

## Khi cần thay đổi API hoặc cấu trúc lớn

Nếu một lớp có nhiều caller, sửa trực tiếp chữ ký có thể gây thay đổi diện rộng. Có thể dùng kỹ thuật chuyển đổi từng bước:

- Thêm constructor hoặc overload mới nhận dependency.
- Giữ API cũ và chuyển nó sang gọi implementation mới.
- Chuyển một nhóm caller sang API mới.
- Thêm test cho cả đường đi cũ và mới trong giai đoạn chuyển tiếp nếu cần.
- Khi không còn caller dùng API cũ, mới xem xét loại bỏ.

Với thay adapter hoặc hệ thống lưu trữ, Branch by Abstraction có thể giúp chuyển đổi: tạo interface ổn định, đưa triển khai cũ và mới phía sau interface, chuyển caller từng phần, rồi bỏ triển khai cũ khi đã xác nhận.

Không nên duy trì hai đường xử lý lâu hơn cần thiết. Ghi rõ điều kiện hoàn tất việc chuyển đổi để lớp tương thích tạm thời không trở thành kiến trúc vĩnh viễn.

## Chiến lược từng lát nhỏ cho mã chưa có test

Một kế hoạch thực tế có thể theo trình tự sau:

1. **Chọn thay đổi cụ thể:** xác định hành vi hoặc lỗi cần xử lý.
2. **Tìm entry point:** xác định caller và luồng có thể quan sát từ bên ngoài.
3. **Chạy baseline:** xác nhận cách build và kiểm thử hiện tại hoạt động, ghi lại các lỗi nền đã biết.
4. **Tạo fixture tối thiểu:** chuẩn bị dữ liệu tái tạo được.
5. **Viết characterization test:** ghi lại một hoặc vài hành vi hiện tại liên quan trực tiếp đến vùng sửa.
6. **Tạo seam nhỏ:** kiểm soát dependency đang cản trở test.
7. **Chạy lại test cũ:** bảo đảm refactor tạo seam không đổi hành vi.
8. **Viết test yêu cầu mới:** mô tả thay đổi mong muốn và quan sát Red.
9. **Triển khai vừa đủ:** đạt Green với thay đổi nhỏ.
10. **Refactor:** làm rõ trách nhiệm, tên và ranh giới trong khi test vẫn xanh.
11. **Chạy kiểm thử liên quan:** unit, integration và các luồng regression quan trọng.
12. **Mở rộng có chọn lọc:** thêm test khi thay đổi tiếp theo chạm vào vùng mã chưa được bảo vệ.

Không cần thực hiện một đợt bao phủ toàn bộ trước khi giao thay đổi đầu tiên. Mỗi lần sửa mã có thể để lại vùng đó an toàn hơn bằng một test có giá trị.

## Ví dụ trình tự Red–Green–Refactor trong mã cũ

Giả sử yêu cầu mới là: khách hàng VIP chỉ được hưởng giảm giá khi ngày hiện tại còn trước ngày hết hạn ưu đãi. Mã cũ đã có phép tính nhưng không có kiểm thử.

**Bước 1 — Ghi nhận hiện trạng.** Tạo characterization test cho khách VIP trước hạn và khách thường. Chạy test trong môi trường có fixture ổn định để hiểu kết quả hiện tại.

**Bước 2 — Tạo seam thời gian.** Tiêm **Clock** và dùng **Clock.fixed** để test tại ngày trước hạn, đúng hạn và sau hạn. Giữ constructor cũ cho caller hiện hữu.

**Bước 3 — Viết test cho yêu cầu mới.** Ví dụ tại đúng ngày hết hạn, khách không còn được giảm. Chạy test và xác nhận nó thất bại vì điều kiện cũ chưa xử lý đúng ranh giới.

**Bước 4 — Sửa nhỏ.** Điều chỉnh điều kiện so sánh ngày để đạt Green. Chạy lại characterization tests nhằm bảo đảm các hành vi hợp lệ khác vẫn giữ nguyên.

**Bước 5 — Refactor.** Nếu phương thức vẫn trộn truy vấn khách hàng và phép tính, tách policy thuần ra khỏi service. Giữ unit test cho policy và integration test cho repository.

**Bước 6 — Xác nhận luồng.** Chạy kiểm thử ở cấp service hoặc API nếu thay đổi có thể ảnh hưởng đến caller và trạng thái đơn hàng.

Đây là cách mở rộng TDD từ một vùng chưa được kiểm thử mà không phải thiết kế lại toàn bộ hệ thống.

## Khi test đầu tiên quá khó viết

Đôi khi test không thể được viết ngay vì setup đòi hỏi nhiều dịch vụ hoặc mã không có ranh giới rõ. Thay vì bỏ cuộc hoặc tạo một bộ mock khổng lồ, hãy thu nhỏ vấn đề:

- Kiểm tra một hàm thuần được gọi bởi phương thức lớn.
- Dùng dữ liệu fixture nhỏ để chạy một nhánh cụ thể.
- Bọc một dependency tĩnh hoặc khó khởi tạo.
- Tạo một characterization test ở cấp integration trước.
- Tách một phần xử lý thành method/class mới mà không đổi hành vi.
- Dùng log hoặc trace để hiểu đường đi, rồi biến quan sát thành assertion có ý nghĩa.

Nếu không thể kiểm soát một dependency ở thời điểm hiện tại, ghi nhận ranh giới đó và tránh tuyên bố rằng test đã xác nhận phần phụ thuộc ấy. Có thể kiểm tra logic cục bộ trước, rồi thêm integration test khi có môi trường phù hợp.

## Những lỗi thường gặp khi đưa TDD vào mã cũ

- **Viết lại trước khi hiểu hành vi:** làm mất các quy tắc ngầm và tạo nhiều thay đổi cùng lúc.
- **Cố bao phủ toàn bộ hệ thống trước khi sửa:** trì hoãn giá trị và tạo một dự án test lớn khó hoàn tất.
- **Mock tất cả phụ thuộc:** test chỉ xác nhận kịch bản mock, không kiểm tra logic thật.
- **Ghi lại mọi hành vi hiện tại như hợp đồng:** vô tình đóng băng cả lỗi đã tồn tại.
- **Thay cấu trúc và hành vi cùng lúc:** khi test thất bại, khó xác định nguyên nhân.
- **Tạo seam quá tổng quát:** abstraction phức tạp hơn nhu cầu và làm thiết kế khó hiểu.
- **Dùng sleep hoặc thời gian hệ thống:** test phụ thuộc thời điểm và tải máy.
- **Chỉ có unit test với fake database:** bỏ sót lỗi SQL, migration và transaction.
- **Chỉ có test E2E chậm:** vòng phản hồi quá dài để hỗ trợ phát triển thường xuyên.
- **Bỏ qua caller:** thay đổi nội bộ có thể làm hỏng một luồng khác chưa được quan sát.
- **Để compatibility path tồn tại mãi:** lớp chuyển tiếp làm tăng số đường chạy và chi phí bảo trì.

## Danh sách rà soát trước khi hoàn tất thay đổi

- Phạm vi thay đổi và hành vi cần bảo vệ được xác định rõ.
- Có test mô tả hành vi hiện tại liên quan trực tiếp đến vùng sửa.
- Expected đã được đối chiếu với hợp đồng, không chỉ sao chép kết quả cũ.
- Dependency khó kiểm soát đã có seam phù hợp.
- Test dùng dữ liệu và thời gian có thể tái tạo.
- Refactor tạo seam không làm thay đổi hành vi quan sát được.
- Test mới thể hiện yêu cầu thay đổi và đã từng thất bại vì lý do đúng.
- Triển khai mới chỉ thay đổi phần cần thiết.
- Các test cũ liên quan vẫn xanh sau thay đổi.
- Integration test xác nhận các ranh giới I/O có rủi ro.
- Dữ liệu và tài nguyên thử nghiệm được cô lập và dọn đúng phạm vi.
- Compatibility path hoặc adapter tạm có điều kiện loại bỏ rõ ràng.

Áp dụng TDD cho mã chưa có kiểm thử là quá trình xây dựng niềm tin từng bước. Bắt đầu từ một hành vi có giá trị, ghi nhận hiện trạng, xác minh expected với hợp đồng, tạo seam cho phụ thuộc và mở rộng kiểm thử quanh thay đổi. Khi mỗi lát nhỏ có bằng chứng rõ ràng, nhóm có thể sửa mã cũ an toàn hơn, giảm rủi ro hồi quy và dần cải thiện thiết kế mà không cần viết lại toàn bộ hệ thống.
