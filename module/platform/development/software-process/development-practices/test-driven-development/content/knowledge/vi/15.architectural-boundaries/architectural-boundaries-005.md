# Dùng hợp đồng chung để kiểm chứng các triển khai của cùng một cổng

Trong kiến trúc hướng cổng và bộ chuyển đổi (ports and adapters), một cổng (port) mô tả cách phần nghiệp vụ tương tác với một khả năng bên ngoài, chẳng hạn lưu đơn hàng, gửi thông báo hoặc thu tiền. Nhiều bộ chuyển đổi (adapter) có thể triển khai cùng một cổng: một repository dùng bộ nhớ cho kiểm thử, một repository dùng cơ sở dữ liệu cho môi trường thật, hoặc nhiều adapter kết nối các hệ thống lưu trữ khác nhau.

Nếu mỗi triển khai được kiểm thử bằng một bộ ví dụ hoàn toàn khác nhau, chúng có thể dần cung cấp hành vi không nhất quán dù cùng tuyên bố thực hiện một hợp đồng. Bộ kiểm thử hợp đồng chung (shared contract test suite) giải quyết vấn đề này bằng cách định nghĩa một tập hành vi mà mọi triển khai của cổng phải đáp ứng. Cùng một bộ kiểm thử được chạy trên từng adapter, giúp phát hiện khác biệt về kết quả, quy tắc biên và cách xử lý lỗi.

Trong Test-Driven Development (TDD), hợp đồng chung giúp nhóm diễn đạt hành vi của cổng trước khi hoặc trong khi phát triển các adapter. Nó tạo một lưới an toàn để thay đổi cách kết nối hạ tầng mà vẫn giữ hành vi mà phần nghiệp vụ phụ thuộc. Bài học thuộc chương **Ranh giới kiến trúc** của mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`.

## Hợp đồng của một cổng là gì?

Hợp đồng của cổng mô tả những gì bên gọi có quyền kỳ vọng khi sử dụng giao diện đó. Hợp đồng thường bao gồm:

- Các thao tác được cung cấp và ý nghĩa của từng thao tác.
- Đầu vào hợp lệ, dữ liệu bắt buộc và điều kiện trước.
- Kết quả trả về, trạng thái thay đổi và tác dụng phụ được cam kết.
- Cách biểu diễn trường hợp không tìm thấy, xung đột hoặc dữ liệu không hợp lệ.
- Quy tắc về tính duy nhất, thứ tự, tính lặp lại hoặc tính nguyên tử nếu chúng thuộc yêu cầu.
- Các giới hạn có liên quan mà bên gọi cần biết, chẳng hạn thao tác có thể thất bại do lỗi lưu trữ.

Ví dụ, `OrderStore` có thể cam kết rằng sau khi lưu một đơn hàng, bên gọi có thể tìm lại đơn hàng đó bằng mã; tìm mã chưa tồn tại trả về `Optional.empty()`; xóa một mã khiến lần tìm sau không còn trả về đơn hàng. Đây là hành vi quan sát được từ bên gọi, không quy định adapter phải dùng SQL, bản đồ trong bộ nhớ hay một dịch vụ từ xa.

Hợp đồng cần đủ rõ để các nhóm khác nhau hiểu giống nhau. Nếu câu “lưu đơn hàng” chưa nói rõ hành vi khi mã đã tồn tại, nhóm cần quyết định trước: ghi đè, từ chối hay tạo phiên bản mới? Kiểm thử chung không nên tự chọn chính sách thay cho chủ sở hữu nghiệp vụ hoặc kiến trúc.

## Vì sao chạy cùng hợp đồng trên nhiều adapter?

Giả sử ứng dụng có hai triển khai `OrderStore`:

- `InMemoryOrderStore` lưu đơn hàng trong bộ nhớ, thường được dùng trong kiểm thử đơn vị hoặc môi trường phát triển.
- `JdbcOrderStore` lưu đơn hàng qua cơ sở dữ liệu quan hệ.

Nếu chỉ kiểm thử riêng từng lớp, nhóm có thể bỏ sót sự khác nhau như:

- Một adapter trả về `Optional.empty()` khi không tìm thấy, adapter khác trả về `null`.
- Một adapter cập nhật bản ghi khi trùng mã, adapter khác ném ngoại lệ.
- Một adapter giữ nguyên giá trị tiền tệ, adapter khác làm tròn hoặc chuyển đổi sai.
- Một adapter xóa dữ liệu đúng, adapter khác chỉ đánh dấu mà không phản ánh điều đó qua giao diện.
- Một adapter trả về đối tượng còn liên kết với trạng thái nội bộ có thể bị sửa ngoài ý muốn.

Một bộ contract test dùng chung buộc các adapter đáp ứng cùng kỳ vọng. Khi thêm adapter mới hoặc thay đổi hạ tầng, nhóm chạy lại bộ kiểm thử trên triển khai đó trước khi tích hợp.

| Cách kiểm thử | Giá trị mang lại | Giới hạn |
|---|---|---|
| Bộ test riêng cho từng adapter | Kiểm tra chi tiết đặc thù như truy vấn, cấu hình hoặc mapping | Dễ bỏ sót khác biệt về hành vi chung |
| Hợp đồng chung chạy trên mọi adapter | So sánh hành vi quan sát được theo cùng tiêu chí | Không thay thế kiểm thử chi tiết cho công nghệ cụ thể |
| Kiểm thử tích hợp toàn ứng dụng | Kiểm tra nhiều thành phần và cấu hình cùng hoạt động | Thường chậm hơn và khó xác định chính xác adapter nào vi phạm |

Hợp đồng chung bổ sung cho kiểm thử riêng và kiểm thử tích hợp. Nó không chứng minh hiệu năng, khả năng chịu tải, tính sẵn sàng hoặc mọi đặc tính của hệ thống thật nếu các đặc tính đó không được đưa vào hợp đồng và kiểm tra ở cấp độ phù hợp.

## Xác định ranh giới và các hành vi chung

Trước khi viết bộ test, hãy xác định đúng cổng và những cam kết mà mọi triển khai phải chia sẻ.

1. **Xác định bên gọi:** thành phần nào phụ thuộc vào cổng và cần điều gì từ nó?
2. **Viết các thao tác theo ngôn ngữ miền:** tên và kiểu dữ liệu nên thể hiện ý nghĩa nghiệp vụ thay vì chi tiết của adapter.
3. **Liệt kê kết quả quan sát:** giá trị trả về, trạng thái, ngoại lệ hoặc tác dụng phụ có ý nghĩa.
4. **Làm rõ trường hợp biên:** mã không tồn tại, dữ liệu trùng, đầu vào sai, kết quả rỗng hoặc lỗi phụ thuộc.
5. **Phân biệt cam kết chung và khả năng tùy chọn:** chỉ đưa hành vi bắt buộc của mọi adapter vào bộ contract chung.
6. **Xác định điều kiện môi trường:** adapter nào cần database, thư mục tạm, broker hoặc dịch vụ kiểm thử?

Một hợp đồng tốt tập trung vào những gì bên gọi có thể quan sát. Tránh yêu cầu mọi adapter phải dùng cùng thuật toán, cấu trúc lớp, kiểu lưu trữ hoặc cách tổ chức transaction nếu đó không phải cam kết của cổng.

## Ví dụ: định nghĩa cổng lưu trữ đơn hàng

Ví dụ Java sau mô tả một cổng nhỏ. `Order` là dữ liệu miền và `OrderStore` là hợp đồng mà các adapter cần thực hiện:

```java
import java.util.Optional;

public record Order(String id, long totalVnd) {}

public interface OrderStore extends AutoCloseable {
    void save(Order order);
    Optional<Order> findById(String id);
    void deleteById(String id);

    @Override
    void close() throws Exception;
}
```

Trong hợp đồng minh họa này, nhóm cần thống nhất các quy tắc sau:

- `id` là mã định danh không rỗng.
- `totalVnd` là tổng tiền theo đơn vị đồng và không âm.
- `save` lưu một đơn hàng để có thể tìm lại theo cùng mã.
- Nếu `save` nhận một đơn hàng có mã đã tồn tại, thao tác cập nhật đơn hàng theo mã đó.
- `findById` trả về `Optional.empty()` khi không có mã tương ứng.
- `deleteById` khiến mã đó không còn được tìm thấy; xóa mã chưa tồn tại là thao tác không gây lỗi.
- `close` giải phóng tài nguyên mà adapter đã mở; với adapter không giữ tài nguyên, thao tác có thể không cần làm gì.

Các quy tắc trên chỉ là hợp đồng ví dụ. Nếu hệ thống cần từ chối mã trùng hoặc cần phân biệt “không tìm thấy” với “không thể truy cập kho”, hãy biểu diễn chính sách đó trong giao diện và kiểm thử tương ứng.

## Viết bộ contract test dùng chung bằng JUnit 5

JUnit 5 cho phép lớp kiểm thử trừu tượng chứa các phương thức `@Test` được kế thừa bởi các lớp kiểm thử cụ thể. Lớp cơ sở định nghĩa các ví dụ của hợp đồng và yêu cầu mỗi lớp con cung cấp một adapter cần kiểm tra.

```java
import java.util.Optional;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

abstract class OrderStoreContractTest {
    private OrderStore store;

    protected abstract OrderStore createStore();

    @BeforeEach
    void setUpStore() {
        store = createStore();
    }

    @AfterEach
    void closeStore() throws Exception {
        store.close();
    }

    @Test
    void savesAndFindsAnOrderById() {
        Order order = new Order("order-1001", 250_000L);

        store.save(order);

        assertEquals(Optional.of(order), store.findById("order-1001"));
    }

    @Test
    void returnsEmptyWhenOrderDoesNotExist() {
        assertTrue(store.findById("missing-order").isEmpty());
    }

    @Test
    void replacesAnOrderWhenTheSameIdIsSavedAgain() {
        store.save(new Order("order-1002", 100_000L));
        Order updated = new Order("order-1002", 150_000L);

        store.save(updated);

        assertEquals(Optional.of(updated), store.findById("order-1002"));
    }

    @Test
    void deletesAnExistingOrder() {
        store.save(new Order("order-1003", 80_000L));

        store.deleteById("order-1003");

        assertFalse(store.findById("order-1003").isPresent());
    }

    @Test
    void deletingAMissingOrderIsSafe() {
        store.deleteById("missing-order");

        assertTrue(store.findById("missing-order").isEmpty());
    }
}
```

Các phương thức kiểm thử là ví dụ thực thi được của hợp đồng. Mỗi lần chạy tạo một adapter mới qua `createStore()`, sau đó đóng adapter ở `@AfterEach`. Cách khởi tạo mới giúp giảm ảnh hưởng giữa các ca. Adapter có thể dùng database thử nghiệm hoặc thư mục tạm, nhưng phải tự bảo đảm dữ liệu của ca trước không làm sai kết quả ca sau.

Lưu ý: ví dụ giả định `Order` là record nên có phép so sánh giá trị phù hợp. Nếu mô hình miền của dự án là class thông thường, hãy dùng `equals` đã được định nghĩa theo hợp đồng hoặc xác nhận từng thuộc tính công khai cần thiết.

## Chạy cùng hợp đồng trên từng triển khai

Mỗi adapter cụ thể kế thừa lớp contract test và cung cấp cách tạo triển khai của nó. Ví dụ với adapter lưu trong bộ nhớ:

```java
class InMemoryOrderStoreContractTest extends OrderStoreContractTest {
    @Override
    protected OrderStore createStore() {
        return new InMemoryOrderStore();
    }
}
```

Với adapter JDBC, lớp con có thể khởi tạo database kiểm thử hoặc lấy kết nối từ fixture của dự án:

```java
class JdbcOrderStoreContractTest extends OrderStoreContractTest {
    @Override
    protected OrderStore createStore() {
        return TestDatabase.createOrderStore();
    }
}
```

`TestDatabase.createOrderStore()` là factory minh họa, cần được triển khai theo cách dự án cấp database thử nghiệm, chẳng hạn database tạm hoặc container dùng riêng cho test. Không trỏ contract test vào cơ sở dữ liệu sản xuất. Nếu adapter cần migration, schema và transaction, fixture tích hợp phải chuẩn bị chúng để kiểm thử đúng hành vi thực tế.

Khi chạy bộ kiểm thử, JUnit thực thi các phương thức được kế thừa trên từng lớp con. Vì vậy, cùng một ví dụ “lưu rồi tìm lại đơn hàng” được chạy cho `InMemoryOrderStore` và `JdbcOrderStore`. Nếu một adapter trả kết quả khác, tên lớp kiểm thử cho biết triển khai nào vi phạm hợp đồng.

## Thiết kế fixture để hợp đồng chạy ổn định

Fixture là phần chuẩn bị và dọn dẹp môi trường cho kiểm thử. Với contract test, fixture cần được thiết kế sao cho cùng một bộ ví dụ có thể chạy trên nhiều adapter.

**Tạo trạng thái riêng cho từng ca.** Mỗi kiểm thử nên bắt đầu với kho rỗng hoặc một namespace riêng. Nếu dùng database dùng chung, tạo schema hoặc mã định danh riêng và dọn dữ liệu sau ca.

**Quản lý tài nguyên.** Adapter dùng kết nối, transaction, thư mục tạm hoặc container cần giải phóng đúng cách. Có thể dùng `@BeforeEach`/`@AfterEach`, `@BeforeAll`/`@AfterAll` hoặc `AutoCloseable` tùy vòng đời tài nguyên.

**Không phụ thuộc thứ tự.** Một ca không nên cần ca trước đã lưu dữ liệu. Bộ contract test phải chạy được riêng lẻ và theo thứ tự bất kỳ.

**Giữ dữ liệu có ý nghĩa.** Dùng mã đơn hàng, giá trị tiền tệ và trạng thái dễ hiểu. Dữ liệu cần đủ đa dạng để kiểm tra hành vi chung nhưng không chứa thông tin cá nhân hoặc bí mật thật.

**Cô lập môi trường bên ngoài.** Với adapter cần dịch vụ từ xa, dùng môi trường kiểm thử hoặc server giả lập có hợp đồng rõ. Không để một bộ test tự động gọi dịch vụ sản xuất.

Nếu khởi tạo adapter tốn nhiều thời gian, có thể tái sử dụng môi trường ở cấp lớp hoặc suite, nhưng phải bảo đảm trạng thái giữa các ca được reset một cách xác định. Tốc độ không nên đánh đổi tính độc lập và độ tin cậy của kiểm thử.

## Hợp đồng chung không bao gồm mọi đặc tính của adapter

Các adapter có thể có khả năng khác nhau ngoài hợp đồng chung. Ví dụ, database hỗ trợ truy vấn phân trang, trong khi một adapter đơn giản chỉ cung cấp thao tác tìm theo mã. Không nên đưa phân trang vào contract test chung nếu cổng không cam kết tính năng đó.

Có thể tổ chức kiểm thử thành nhiều lớp:

| Lớp kiểm thử | Nội dung | Đối tượng chạy |
|---|---|---|
| Contract chung | Các hành vi bắt buộc của cổng | Mọi adapter |
| Contract mở rộng theo capability | Hành vi chỉ một nhóm adapter cam kết | Adapter hỗ trợ capability đó |
| Kiểm thử riêng adapter | Mapping, truy vấn, cấu hình, xử lý lỗi đặc thù | Một adapter cụ thể |
| Kiểm thử tích hợp hệ thống | Kết nối thực, transaction, giao thức và cấu hình | Tổ hợp thành phần trong môi trường thử nghiệm |

Ví dụ, nếu chỉ một số adapter hỗ trợ truy vấn theo khoảng ngày, có thể định nghĩa một interface capability riêng như `SearchableOrderStore` và một bộ test tương ứng. Không nên làm suy yếu contract chung hoặc bắt adapter không hỗ trợ phải giả lập một hành vi ngoài phạm vi của nó.

## Phân biệt shared contract test với consumer-driven contract test

Hai cách dùng từ “contract test” có liên hệ nhưng không hoàn toàn giống nhau.

- **Shared contract test suite cho cổng nội bộ:** một bộ kiểm thử được tái sử dụng để xác minh mọi triển khai của cùng interface hoặc abstraction trong ứng dụng.
- **Consumer-driven contract testing:** bên tiêu thụ dịch vụ định nghĩa các tương tác mà nó phụ thuộc, sau đó xác minh nhà cung cấp đáp ứng hợp đồng đó. Công cụ như Pact thường hỗ trợ quản lý và xác minh các hợp đồng giữa consumer và provider qua ranh giới dịch vụ.

Ví dụ `OrderStoreContractTest` ở trên là bộ kiểm thử chung cho nhiều triển khai cổng trong mã ứng dụng. Nó không tự động trở thành consumer-driven contract test chỉ vì có interface và nhiều adapter. Nếu ứng dụng giao tiếp với dịch vụ thanh toán qua HTTP, nhóm có thể cần contract test riêng giữa consumer và provider để xác nhận request/response, schema và tương thích phiên bản.

Hãy chọn công cụ theo ranh giới cần bảo vệ. JUnit và lớp kiểm thử trừu tượng phù hợp cho hợp đồng nội bộ giữa các adapter; Pact hoặc công cụ tương tự phù hợp khi cần quản lý hợp đồng giao tiếp giữa các dịch vụ độc lập.

## Đưa hợp đồng chung vào chu trình TDD

Hợp đồng chung có thể được phát triển cùng cổng và adapter qua Red–Green–Refactor:

1. **Làm rõ hợp đồng:** thống nhất thao tác, đầu vào, kết quả và trường hợp biên mà mọi triển khai phải hỗ trợ.
2. **Viết một ví dụ hợp đồng:** bắt đầu với một hành vi nhỏ, chẳng hạn lưu và tìm lại đơn hàng.
3. **Red:** chạy ví dụ trên adapter đang phát triển và xác nhận thất bại vì hành vi chưa có hoặc chưa đúng.
4. **Green:** triển khai vừa đủ để adapter đáp ứng ví dụ; chạy lại bộ contract test.
5. **Mở rộng:** thêm ví dụ cho không tìm thấy, cập nhật, xóa hoặc lỗi theo hợp đồng.
6. **Refactor:** cải thiện adapter và fixture khi toàn bộ kiểm thử chung vẫn xanh.
7. **Kiểm tra các adapter khác:** chạy cùng contract suite trên mọi triển khai để phát hiện sự khác biệt.

Khi thêm adapter mới, không cần viết lại các ví dụ chung. Tạo lớp con cung cấp fixture và chạy lại hợp đồng. Nếu adapter không thể đáp ứng một cam kết chung, hãy xác minh xem adapter có lỗi hay cổng đang mô tả một hợp đồng quá rộng so với nhu cầu của bên gọi.

## Những lỗi thường gặp

- **Kiểm tra chi tiết triển khai trong contract test:** yêu cầu mọi adapter dùng cùng câu SQL, cấu trúc bảng hoặc thuật toán. Hãy xác nhận kết quả và hành vi qua cổng.
- **Đưa khả năng tùy chọn vào hợp đồng bắt buộc:** adapter không hỗ trợ tính năng bị buộc phải giả lập. Hãy tách capability hoặc interface riêng.
- **Fixture dùng chung trạng thái:** một ca làm thay đổi dữ liệu của ca khác. Tạo trạng thái riêng hoặc reset xác định.
- **Dùng dữ liệu sản xuất:** có nguy cơ lộ thông tin cá nhân và làm kết quả phụ thuộc dữ liệu thật. Dùng dữ liệu tổng hợp trong môi trường kiểm thử.
- **Chỉ chạy hợp đồng trên adapter bộ nhớ:** database hoặc dịch vụ thật có thể có hành vi khác. Đăng ký mọi adapter quan trọng vào suite phù hợp và bổ sung integration test.
- **Hợp đồng quá mơ hồ:** các adapter tự diễn giải khác nhau về mã trùng, giá trị rỗng hoặc lỗi. Làm rõ quy tắc và viết ví dụ cụ thể.
- **Hợp đồng quá chi tiết:** ràng buộc cách triển khai khiến adapter khó thay thế. Chỉ ghi những gì bên gọi cần dựa vào.
- **Nhầm shared contract với consumer-driven contract:** hai phạm vi kiểm tra khác nhau. Chọn bộ công cụ theo ranh giới nội bộ hay giao tiếp giữa dịch vụ.
- **Bỏ qua vòng đời tài nguyên:** adapter JDBC hoặc dịch vụ thử nghiệm để lại kết nối, transaction hay dữ liệu. Đóng tài nguyên và dọn môi trường trong fixture.
- **Không xác minh adapter mới:** một lớp mới tuy triển khai interface nhưng có thể vi phạm ngữ nghĩa. Chạy contract suite trước khi đưa vào sử dụng.

## Checklist rà soát hợp đồng và adapter

- [ ] Cổng mô tả một khả năng có ý nghĩa đối với bên gọi.
- [ ] Các cam kết về đầu vào, kết quả, trạng thái và lỗi đã rõ.
- [ ] Bộ contract test chỉ kiểm tra hành vi chung bắt buộc.
- [ ] Mỗi adapter quan trọng đều chạy cùng bộ kiểm thử.
- [ ] Mỗi ca bắt đầu với trạng thái xác định và không phụ thuộc thứ tự.
- [ ] Fixture giải phóng kết nối, transaction, container hoặc thư mục tạm.
- [ ] Kiểm thử không ràng buộc vào SQL, schema hoặc chi tiết nội bộ của adapter trừ khi đó là mục tiêu của test riêng.
- [ ] Capability tùy chọn có hợp đồng riêng nếu cần.
- [ ] Kiểm thử tích hợp xác minh các rủi ro mà contract test chung không bao phủ.
- [ ] Phân biệt rõ hợp đồng nội bộ giữa adapter với hợp đồng consumer-provider giữa các dịch vụ.

## Kết luận

Hợp đồng chung cho phép dùng cùng một bộ kiểm thử để xác minh các triển khai khác nhau của một cổng đều đáp ứng hành vi mà bên gọi kỳ vọng. Bằng cách tập trung vào kết quả quan sát được, dùng fixture riêng cho từng adapter và tách khả năng tùy chọn khỏi hợp đồng bắt buộc, nhóm có thể thay đổi hạ tầng mà vẫn giữ ngữ nghĩa nhất quán. Trong TDD, bộ contract test cung cấp ví dụ có thể chạy từ Red đến Green và tiếp tục bảo vệ ranh giới kiến trúc khi thêm adapter hoặc refactor. Hãy bổ sung kiểm thử riêng và kiểm thử tích hợp cho những đặc tính mà hợp đồng chung không thể chứng minh.
