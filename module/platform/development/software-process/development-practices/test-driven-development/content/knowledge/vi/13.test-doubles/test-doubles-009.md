# Kiểm tra tính tương thích giữa đối tượng thay thế với thành phần thật

Test double là đối tượng được dùng trong test để thay thế một phụ thuộc thật. Stub cung cấp phản hồi đã định trước, fake mô phỏng một phần hành vi bằng cách triển khai đơn giản, mock ghi nhận tương tác cần xác minh và dummy chỉ lấp vị trí tham số không được sử dụng. Những đối tượng này giúp test chạy nhanh và ổn định, nhưng chỉ có ích khi chúng phản ánh đúng hợp đồng mà thành phần thật cung cấp.

Nếu fake cho phép giữ hàng vượt tồn kho trong khi adapter cơ sở dữ liệu từ chối, unit test có thể xanh nhưng ứng dụng thật vẫn lỗi. Nếu stub của một dịch vụ ngoài trả cấu trúc phản hồi khác với API thực tế, test của caller có thể không phát hiện thay đổi tương thích. Vì vậy, cần kiểm tra rằng test double và thành phần thật có cùng hành vi tại ranh giới được công bố.

Trong TDD, hợp đồng của ranh giới nên được mô tả bằng test có thể chạy với nhiều triển khai: fake trong unit test, adapter thật trong integration test hoặc provider của một dịch vụ bên ngoài. Cách này giúp test double cung cấp phản hồi nhanh mà vẫn giữ liên hệ với hành vi thực tế.

## 1. Tương thích nghĩa là cùng tuân thủ một hợp đồng

Hai đối tượng tương thích khi caller có thể sử dụng chúng qua cùng một giao diện và nhận được hành vi đã cam kết. Chỉ có cùng tên phương thức hoặc cùng kiểu trả về là chưa đủ. Hợp đồng còn bao gồm ý nghĩa của dữ liệu, kết quả, lỗi, trạng thái và các tác động phụ.

Ví dụ, một cổng lưu trữ tồn kho có thể công bố các hành vi:

- Truy vấn mã hàng chưa tồn tại trả về kết quả rỗng.
- Giữ số lượng dương khi còn đủ hàng thành công và giảm lượng có thể bán đúng số lượng.
- Giữ vượt lượng có sẵn trả về thất bại và không thay đổi tồn kho.
- Số lượng bằng 0 hoặc âm bị từ chối bằng lỗi đầu vào.
- Một thao tác giữ hàng phải bảo vệ bất biến tồn kho khi có nhiều yêu cầu cạnh tranh.

Fake và adapter JDBC có thể dùng các cấu trúc dữ liệu rất khác nhau, nhưng caller cần quan sát cùng hành vi theo hợp đồng. Fake có thể dùng `Map` trong bộ nhớ; adapter thật có thể dùng SQL transaction và cập nhật có điều kiện.

Tính tương thích thường cần được xem xét ở nhiều khía cạnh:

| Khía cạnh | Điều cần thống nhất | Câu hỏi kiểm tra |
|---|---|---|
| Giao diện | Phương thức, kiểu dữ liệu và ý nghĩa tham số | Caller có thể thay implementation mà không đổi cách gọi không? |
| Kết quả | Giá trị trả về và trạng thái sau thao tác | Cùng đầu vào có tạo kết quả quan sát được như nhau không? |
| Lỗi | Loại lỗi, mã lỗi hoặc kết quả từ chối | Dữ liệu không hợp lệ và sự cố được phân biệt thế nào? |
| Trạng thái | Bất biến trước và sau thao tác | Thất bại có để lại thay đổi một phần không? |
| Tác động phụ | Ghi dữ liệu, gửi thông điệp, thanh toán | Có thực hiện đúng số lần và đúng điều kiện không? |
| Thời gian và đồng thời | Timeout, retry, thứ tự và cạnh tranh | Hành vi có ổn định khi yêu cầu đến đồng thời không? |
| Định dạng | JSON, schema, header hoặc message | Dữ liệu có tương thích với caller và provider không? |

Không phải mọi test double đều cần mô phỏng mọi đặc tính của thành phần thật. Fake trong bộ nhớ có thể không mô phỏng khóa hàng hoặc độ trễ mạng. Điều quan trọng là xác định rõ phần hợp đồng mà fake hỗ trợ, phần nào phải được kiểm tra ở integration test hoặc contract test.

## 2. Vì sao test double có thể lệch khỏi thành phần thật?

Test double thường được viết để đơn giản hóa test. Sự đơn giản này tạo ra một số rủi ro:

- **Logic bị sao chép:** fake tự cài đặt lại quy tắc nghiệp vụ và có thể mắc lỗi khác với production adapter.
- **Hành vi giả định quá dễ:** mock trả thành công cho mọi lời gọi dù dịch vụ thật có thể từ chối dữ liệu hoặc timeout.
- **Thiếu trường hợp biên:** fake không xử lý mã không tồn tại, số lượng âm, dữ liệu trùng hoặc lỗi lưu trữ.
- **Sai ngữ nghĩa:** fake trả `null` trong khi adapter thật trả `Optional.empty()`, hoặc dùng `false` cho cả lỗi đầu vào và thiếu tài nguyên.
- **Khác biệt trạng thái:** fake cập nhật bộ nhớ ngay lập tức, trong khi adapter thật có transaction, rollback hoặc ràng buộc duy nhất.
- **Khác biệt thời gian:** stub trả lời ngay, trong khi dịch vụ thật có timeout, retry hoặc kết quả bất đồng bộ.
- **Khác biệt giao thức:** WireMock stub chấp nhận một request đơn giản nhưng provider thật yêu cầu header, schema hoặc xác thực khác.

Khi test double không theo kịp hợp đồng, test có thể tạo cảm giác an toàn giả. Một bộ test unit xanh chỉ chứng minh hành vi của thành phần trong môi trường được mô phỏng; nó không tự động chứng minh adapter thật hoặc dịch vụ bên ngoài hoạt động tương thích.

## 3. Định nghĩa hợp đồng tại ranh giới trước khi viết fake

Hãy mô tả hành vi từ góc nhìn caller. Tránh bắt đầu bằng cách xem fake hiện tại làm gì rồi coi đó là chuẩn. Hợp đồng cần dựa trên yêu cầu sản phẩm, giao diện được công bố và quyết định kiến trúc.

Ví dụ, định nghĩa một cổng tồn kho:

```java
import java.util.Optional;

public interface InventoryPort {
    Optional<Integer> availableQuantity(String sku);

    /**
     * Giữ số lượng dương nếu đủ hàng.
     * Trả false nếu SKU không tồn tại hoặc không đủ hàng.
     * Ném IllegalArgumentException nếu quantity không dương.
     */
    boolean reserve(String sku, int quantity);
}
```

Javadoc làm rõ ý nghĩa mà mọi implementation phải tuân thủ. Với hệ thống thật, có thể cần thêm quy tắc về mã SKU rỗng, đơn vị đo, idempotency key, transaction hoặc lỗi hạ tầng. Những điều đó nên được đưa vào hợp đồng khi caller cần dựa vào chúng.

Một interface chỉ mô tả chữ ký phương thức. Hợp đồng hành vi cần được thể hiện bằng test, tài liệu và có thể cả schema hoặc giao thức. Test không nên chỉ xác nhận phương thức tồn tại; nó cần xác nhận các trường hợp thành công, từ chối và trạng thái sau thao tác.

## 4. Dùng cùng một bộ contract test cho fake và implementation thật

Một cách hiệu quả để phát hiện lệch hành vi là viết một bộ test hợp đồng dùng chung. Trong JUnit 5, có thể đặt các test chung trong lớp abstract và để mỗi implementation cung cấp đối tượng cần kiểm tra cùng cách chuẩn bị dữ liệu.

Ví dụ lớp contract test:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

abstract class InventoryPortContractTest {
    protected InventoryPort port;

    protected abstract InventoryPort createPort();

    protected abstract void resetStore();

    protected abstract void seedStock(String sku, int quantity);

    @BeforeEach
    void createFreshPort() {
        port = createPort();
        resetStore();
    }

    @Test
    void returnsEmptyForUnknownSku() {
        assertTrue(port.availableQuantity("UNKNOWN").isEmpty());
    }

    @Test
    void reservesAvailableQuantityAndReducesStock() {
        seedStock("SKU-01", 5);

        assertTrue(port.reserve("SKU-01", 2));

        assertEquals(3, port.availableQuantity("SKU-01").orElseThrow());
    }

    @Test
    void rejectsReservationAboveAvailableStockWithoutChangingIt() {
        seedStock("SKU-01", 5);

        assertFalse(port.reserve("SKU-01", 6));

        assertEquals(5, port.availableQuantity("SKU-01").orElseThrow());
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -1})
    void rejectsNonPositiveQuantityWithoutChangingStock(int quantity) {
        seedStock("SKU-01", 5);

        assertThrows(
            IllegalArgumentException.class,
            () -> port.reserve("SKU-01", quantity)
        );

        assertEquals(5, port.availableQuantity("SKU-01").orElseThrow());
    }
}
```

Lớp abstract mô tả những điều mọi implementation phải làm. Mỗi test tạo một instance mới, chuẩn bị dữ liệu và kiểm tra kết quả qua `InventoryPort`. JUnit Jupiter hỗ trợ kế thừa các phương thức `@Test` từ lớp cha, nên lớp con cụ thể sẽ chạy cùng bộ kiểm tra.

### Chạy contract test với fake

Fake có thể lưu số lượng trong `Map`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeInventoryPort implements InventoryPort {
    private final Map<String, Integer> stock = new HashMap<>();

    void putStock(String sku, int quantity) {
        stock.put(sku, quantity);
    }

    void clear() {
        stock.clear();
    }

    @Override
    public Optional<Integer> availableQuantity(String sku) {
        return Optional.ofNullable(stock.get(sku));
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        Integer available = stock.get(sku);
        if (available == null || available < quantity) {
            return false;
        }

        stock.put(sku, available - quantity);
        return true;
    }
}
```

Lớp test cụ thể:

```java
class FakeInventoryPortContractTest extends InventoryPortContractTest {
    private FakeInventoryPort fake;

    @Override
    protected InventoryPort createPort() {
        fake = new FakeInventoryPort();
        return fake;
    }

    @Override
    protected void resetStore() {
        fake.clear();
    }

    @Override
    protected void seedStock(String sku, int quantity) {
        fake.putStock(sku, quantity);
    }
}
```

Contract test kiểm tra fake có đáp ứng đúng các quy tắc đã công bố hay không. Nếu fake vô tình cho phép giữ số lượng 0, test chung sẽ phát hiện lỗi ngay trong unit test.

### Chạy cùng contract test với adapter JDBC

Adapter thật dùng cơ sở dữ liệu có thể triển khai cùng interface. Một thao tác giữ hàng cần cập nhật có điều kiện để tránh đọc số lượng rồi ghi đè dựa trên dữ liệu đã cũ:

```sql
UPDATE inventory
SET available_quantity = available_quantity - ?
WHERE sku = ? AND available_quantity >= ?
```

Nếu số dòng được cập nhật là 1, thao tác giữ hàng thành công; nếu là 0, SKU không tồn tại hoặc lượng hàng không đủ. Adapter vẫn cần xác thực số lượng dương trước khi chạy câu lệnh. Việc cập nhật có điều kiện được thực thi nguyên tử ở database giúp bảo vệ khỏi hai transaction cùng đọc một lượng tồn rồi cùng ghi giảm.

Lớp contract test cho adapter JDBC có thể kế thừa bộ test chung:

```java
class JdbcInventoryPortContractTest extends InventoryPortContractTest {
    private final DataSource dataSource = TestDatabase.dataSource();

    @Override
    protected InventoryPort createPort() {
        return new JdbcInventoryPort(dataSource);
    }

    @Override
    protected void resetStore() {
        JdbcInventoryTestData.clear(dataSource);
    }

    @Override
    protected void seedStock(String sku, int quantity) {
        JdbcInventoryTestData.insert(dataSource, sku, quantity);
    }
}
```

`TestDatabase` và `JdbcInventoryTestData` là fixture tích hợp của dự án, có trách nhiệm tạo schema, dọn dữ liệu và chèn bản ghi thử nghiệm. Trong pipeline, lớp JDBC contract test cần chạy với database thử nghiệm thực tế hoặc container phù hợp. Không thay nó bằng fake rồi kết luận adapter JDBC đã tương thích.

Khi cả `FakeInventoryPortContractTest` và `JdbcInventoryPortContractTest` chạy cùng các test, chúng được kiểm tra trên một tập hành vi chung. Nếu một implementation xử lý khác, test sẽ chỉ ra điểm lệch.

## 5. Những điều contract test chung có thể và không thể chứng minh

Contract test chung giúp kiểm tra các quy tắc có thể quan sát qua interface, nhưng không chứng minh mọi đặc tính của implementation.

| Có thể kiểm tra trong bộ contract chung | Cần test bổ sung ở tầng phù hợp |
|---|---|
| Kết quả truy vấn với SKU tồn tại hoặc không tồn tại. | Kế hoạch truy vấn, index hoặc hiệu năng database. |
| Giữ hàng thành công và giảm số lượng đúng. | Cạnh tranh giữa nhiều transaction đồng thời. |
| Giữ vượt tồn kho bị từ chối và trạng thái không đổi. | Khóa hàng, isolation level và hành vi deadlock. |
| Số lượng không hợp lệ bị từ chối. | Ràng buộc schema và dữ liệu lịch sử trong quá trình migration. |
| Kiểu lỗi miền hoặc kết quả được công bố. | Timeout, mất kết nối, retry và phục hồi sau sự cố. |
| Fake và adapter trả cùng ý nghĩa kết quả. | Độ trễ, giới hạn kết nối và khả năng chịu tải. |

Fake trong bộ nhớ thường không thể chứng minh tính nguyên tử khi nhiều luồng cùng sửa trạng thái. Một `synchronized` trong fake có thể khiến test đồng thời xanh nhưng database thật lại có lỗi race condition. Vì vậy, test cho đồng thời phải chạy trên adapter và hạ tầng có đặc tính tương ứng.

## 6. Kiểm tra các giới hạn mà fake thường bỏ sót

Hãy lập danh sách các điểm mà fake có thể đơn giản hóa quá mức:

- **Không tìm thấy dữ liệu:** fake có thể trả `null`, trong khi adapter thật ném lỗi hoặc ngược lại.
- **Dữ liệu trùng:** `Map` tự ghi đè key, còn database có thể từ chối unique constraint.
- **Transaction:** fake cập nhật trực tiếp, trong khi database có thể rollback toàn bộ thao tác.
- **Thứ tự:** collection trong fake có thể giữ thứ tự chèn, còn query database không có `ORDER BY` không đảm bảo thứ tự.
- **Phân biệt chữ hoa/thường:** so sánh chuỗi trong Java có thể khác collation của database.
- **Null và giá trị mặc định:** Java object có thể chứa null, còn schema có `NOT NULL` hoặc default.
- **Độ chính xác số:** kiểu số trong fake có thể giữ nhiều chữ số hơn cột decimal trong database.
- **Thời gian:** fake có thể giữ `Instant`, trong khi database lưu timestamp theo độ chính xác hoặc múi giờ khác.
- **Giới hạn độ dài:** fake chấp nhận chuỗi dài, còn cột dữ liệu có giới hạn.

Mỗi khác biệt chỉ cần được kiểm tra khi nó có liên quan đến hợp đồng hoặc rủi ro của hệ thống. Không cần biến fake thành bản sao của database. Hãy giữ fake đơn giản và bổ sung integration test cho các đặc tính mà fake không thể đại diện.

## 7. Kiểm tra tương thích của API HTTP

Với dịch vụ HTTP, test double thường là stub server hoặc mock web server. Caller gửi request tới stub và nhận response được cấu hình trước. Điều này hữu ích để kiểm tra logic xử lý thành công, lỗi và timeout, nhưng stub không tự chứng minh provider thật trả đúng hợp đồng.

Ví dụ, client gọi dịch vụ khách hàng:

```java
record CustomerProfile(String id, String displayName) {}

interface CustomerDirectory {
    CustomerProfile findCustomer(String customerId);
}
```

Một stub HTTP có thể trả JSON:

```json
{
  "id": "customer-42",
  "displayName": "Nguyen An"
}
```

Client test có thể xác nhận JSON được ánh xạ đúng thành `CustomerProfile`. Tuy nhiên, nếu provider đổi tên `displayName` thành `name`, stub vẫn trả JSON cũ và client test vẫn xanh. Cần một contract test kết nối kỳ vọng của consumer với khả năng đáp ứng của provider.

### Consumer-driven contract

Consumer-driven contract test ghi lại request mà consumer gửi và response mà consumer cần để hoạt động. Provider sau đó xác minh rằng phiên bản API của mình vẫn đáp ứng các tương tác đó.

Một hợp đồng HTTP thường cần xác định:

- Method và path.
- Query parameter, header và thông tin xác thực liên quan.
- Content type và schema request/response.
- Status code cho thành công và các loại lỗi.
- Trường bắt buộc, trường tùy chọn và cách xử lý trường chưa biết.
- Ý nghĩa của null, trường bị thiếu và giá trị mặc định.
- Quy tắc tương thích phiên bản và thay đổi phá vỡ hợp đồng.

Pact là một công cụ phổ biến cho consumer-driven contract testing. Consumer tạo contract từ các tương tác cần thiết; provider chạy verification để chứng minh implementation đáp ứng contract. Có thể dùng công cụ khác hoặc schema test nếu kiến trúc đã có chuẩn riêng.

Stub server vẫn có vai trò trong unit test client. Contract verification bổ sung bằng chứng rằng provider thật tương thích. Integration hoặc end-to-end test có thể tiếp tục xác nhận cấu hình triển khai, xác thực và luồng xuyên hệ thống.

## 8. Kiểm tra tương thích của message và event

Với hệ thống bất đồng bộ, test double có thể giả lập message broker hoặc consumer. Hợp đồng message cần bao gồm nhiều thông tin hơn tên event:

- Tên event và phiên bản schema.
- Trường bắt buộc, kiểu dữ liệu và ý nghĩa từng trường.
- Event ID, aggregate ID và thời điểm phát sinh.
- Quy tắc xử lý message trùng lặp.
- Thứ tự event nếu consumer dựa vào thứ tự.
- Hành vi khi gặp trường mới hoặc phiên bản chưa hỗ trợ.
- Retry, dead-letter và xử lý message lỗi.

Ví dụ, event `OrderConfirmed` có thể chứa `orderId`, `customerId`, `total` và `currency`. Fake publisher có thể lưu các event đã phát để unit test kiểm tra nội dung. Nhưng để chứng minh producer và consumer tương thích, cần kiểm tra schema hoặc contract giữa hai phía.

Không nên chỉ so sánh JSON string vì thứ tự field không nhất thiết có ý nghĩa và một số field có thể được serialize theo cách tương đương. Hãy xác thực cấu trúc và ngữ nghĩa theo schema. Với Avro, Protobuf hoặc JSON Schema, kiểm tra tương thích phiên bản theo quy tắc của định dạng đang dùng.

## 9. Dùng contract test cho các implementation thay thế

Mẫu abstract contract test không chỉ dành cho repository. Có thể dùng nó cho nhiều implementation cùng một interface:

- Fake repository và adapter SQL.
- In-memory event store và event store dùng database.
- Local file storage và object storage trên cloud.
- Fake clock và clock adapter lấy thời gian hệ thống.
- Bộ mã hóa giả lập và implementation dùng thư viện thật.

Ví dụ, một `DocumentStore` có thể có các implementation lưu trong bộ nhớ và lưu trên object storage. Bộ contract chung kiểm tra `put`, `get`, `delete`, hành vi khi không tìm thấy và tính toàn vẹn nội dung. Implementation cloud cần integration test riêng cho quyền truy cập, metadata, timeout và xử lý lỗi mạng.

Không ép mọi implementation phải có cùng khả năng nếu chúng không cùng hợp đồng. Nếu một backend không hỗ trợ thao tác xóa hoặc chỉ hỗ trợ đọc tuần tự, hãy tách interface theo khả năng hoặc định nghĩa rõ kết quả không hỗ trợ. Một fake không nên giả vờ hỗ trợ tính năng mà implementation thật không thể cung cấp.

## 10. Giữ test double đơn giản nhưng trung thực

Fake không cần sao chép cách implementation thật hoạt động. Nó cần mô phỏng đúng hành vi quan sát được ở phạm vi mà test dựa vào.

Một fake tốt thường có các đặc điểm:

- Dùng cấu trúc dữ liệu nhỏ, dễ hiểu.
- Triển khai các quy tắc của hợp đồng, đặc biệt là kết quả và trạng thái sau thao tác.
- Có dữ liệu ban đầu và cách reset rõ ràng.
- Không tự thêm quy tắc khác với production.
- Không giả lập các đặc tính mà nó không hỗ trợ như transaction phân tán hoặc khóa database.
- Được chạy cùng bộ contract test với implementation thật khi có thể.

Đừng thêm mọi chi tiết của hệ thống thật vào fake. Nếu fake phải có transaction manager, connection pool, retry policy và lock manager để bắt chước production, có thể nên dùng adapter thật trong integration test thay vì biến fake thành một hệ thống thứ hai.

## 11. Không để contract test lặp lại cùng lỗi trong implementation

Một bộ test chung có thể bị sai nếu người viết lấy hành vi của fake làm chuẩn rồi viết test để xác nhận chính hành vi đó. Khi cả fake và adapter cùng chạy test, chúng có thể cùng xanh nhưng vẫn vi phạm yêu cầu.

Để giảm rủi ro:

1. Viết hợp đồng từ yêu cầu, tài liệu API hoặc quyết định nghiệp vụ đã xác nhận.
2. Dùng ví dụ cụ thể và tính kết quả mong đợi độc lập với implementation.
3. Thêm trường hợp biên và lỗi đã từng xảy ra.
4. Review test như review mã sản phẩm; test cũng có thể sai.
5. Bổ sung kiểm tra ở tầng khác khi có đặc tính không thể quan sát qua interface.
6. Không để fake tự cung cấp kết quả mong đợi cho assertion của chính nó.

Ví dụ, nếu test gọi `reserve` rồi kiểm tra `availableQuantity` nhưng cả hai phương thức của fake cùng dùng một hàm sai, test có thể xanh vì lỗi tự nhất quán. Hãy thêm các ví dụ có kết quả đã tính trước, chẳng hạn tồn kho ban đầu 5, giữ 2 thì còn 3, và giữ 6 thì vẫn còn 5.

## 12. Kiểm tra lỗi và trạng thái sau thất bại

Một phần quan trọng của tương thích là cách implementation xử lý thất bại. Hai implementation có thể cùng trả `false` nhưng khác nhau ở trạng thái sau thao tác: một implementation không thay đổi gì, implementation khác đã giảm tồn kho rồi mới báo lỗi.

Contract test nên xác nhận cả kết quả và trạng thái:

```java
@Test
void failedReservationDoesNotChangeAvailableStock() {
    seedStock("SKU-01", 5);

    boolean reserved = port.reserve("SKU-01", 6);

    assertFalse(reserved);
    assertEquals(5, port.availableQuantity("SKU-01").orElseThrow());
}
```

Với thao tác nhiều bước, cần xác định hợp đồng về tính nguyên tử. Nếu thất bại giữa chừng, trạng thái có được rollback, retry hay bù trừ? Fake đơn giản có thể mô phỏng một số kết quả, nhưng integration test cần xác nhận transaction thật hoặc cơ chế phục hồi thực hiện đúng.

Đừng chỉ xác nhận loại ngoại lệ. Nếu caller cần phân biệt không tìm thấy, không đủ hàng và database không khả dụng, hãy giữ những trường hợp đó tách biệt trong hợp đồng. Một fake luôn ném `RuntimeException` cho mọi lỗi có thể khiến test của caller không bao phủ cách xử lý thực tế.

## 13. Kiểm tra khả năng thay thế trong dependency injection

Một mục tiêu của interface là cho phép caller sử dụng nhiều implementation mà không cần biết lớp cụ thể. Hãy kiểm tra ở cấp wiring rằng ứng dụng có thể cấu hình adapter đúng trong môi trường tương ứng.

Ví dụ, unit test tạo dịch vụ với fake:

```java
InventoryService service = new InventoryService(fakeInventoryPort);
```

Trong ứng dụng, dependency injection container có thể cung cấp `JdbcInventoryPort`. Cần có integration test cấu hình application context hoặc module wiring để xác nhận đúng bean/adapter được chọn. Nếu test chỉ tạo `InventoryService` trực tiếp, nó không chứng minh cấu hình production không vô tình inject một fake hoặc một implementation sai.

Tách test thành các trách nhiệm:

- Unit test kiểm tra logic caller với fake hoặc stub.
- Contract test kiểm tra từng implementation tuân thủ interface.
- Integration test kiểm tra adapter và wiring với hạ tầng thật.
- Contract/provider test kiểm tra hai dịch vụ độc lập tương thích giao thức.
- End-to-end test kiểm tra một số luồng quan trọng xuyên toàn hệ thống.

Không cần chạy toàn bộ end-to-end suite cho mọi thay đổi nhỏ. Chọn tầng kiểm thử dựa trên rủi ro và nơi hợp đồng có thể bị phá vỡ.

## 14. Quy trình cập nhật test double khi hợp đồng thay đổi

Khi yêu cầu hoặc API thay đổi, hãy cập nhật theo một trình tự có kiểm soát:

1. **Xác định thay đổi hợp đồng:** trường nào mới, hành vi nào đổi, lỗi nào được thêm hoặc bỏ.
2. **Cập nhật test hợp đồng:** thêm hoặc sửa ví dụ để mô tả kết quả mới trước khi sửa các implementation.
3. **Chạy test trên fake:** xác nhận fake làm lộ hành vi chưa được cập nhật.
4. **Cập nhật fake:** triển khai đúng hợp đồng mới và giữ fake đơn giản.
5. **Chạy contract test trên implementation thật:** xác nhận adapter cũng đáp ứng hành vi mới.
6. **Cập nhật integration hoặc provider verification:** kiểm tra đặc tính phụ thuộc hạ tầng và giao thức.
7. **Cập nhật caller và stub:** bảo đảm dữ liệu test phản ánh schema hoặc phản hồi mới.
8. **Chạy lại các test liên quan:** xác nhận cả caller, fake và adapter thật cùng hiểu hợp đồng.

Nếu API thay đổi theo hướng phá vỡ tương thích, cần có chiến lược versioning, migration hoặc thời gian chuyển tiếp. Không nên chỉ sửa fake để test xanh trong khi caller production vẫn gọi API cũ.

## 15. Những lỗi thường gặp khi kiểm tra tương thích

- **Chỉ kiểm tra chữ ký interface:** cùng phương thức không bảo đảm cùng ngữ nghĩa.
- **Coi fake là chuẩn:** fake có thể phản ánh sai yêu cầu nếu không có contract độc lập.
- **Mock mọi phụ thuộc:** test chỉ xác nhận phản hồi đã cấu hình và không kiểm tra adapter thật.
- **Không chạy contract test trên implementation thật:** fake xanh nhưng production adapter có thể sai.
- **Dùng fake để kiểm tra concurrency:** fake không mô phỏng khóa hoặc transaction của database.
- **Bỏ qua trạng thái sau lỗi:** kết quả thất bại có thể để lại dữ liệu thay đổi một phần.
- **Không kiểm tra schema và lỗi HTTP:** client stub xanh dù provider đã đổi response.
- **Không kiểm tra phiên bản message:** producer và consumer có thể diễn giải schema khác nhau.
- **Để fake phức tạp như production:** tạo ra một implementation thứ hai khó bảo trì.
- **Sửa test theo implementation hiện tại:** làm mất ý nghĩa hợp đồng khi hành vi sai.

## 16. Checklist review tính tương thích

Trước khi dựa vào một test double, hãy kiểm tra:

- [ ] Hợp đồng được xác định từ yêu cầu hoặc giao diện đã thống nhất chưa?
- [ ] Test có kiểm tra cả kết quả thành công, từ chối và lỗi quan trọng không?
- [ ] Trạng thái sau thao tác thất bại có được xác nhận không?
- [ ] Fake và implementation thật có chạy cùng bộ contract test không?
- [ ] Các đặc tính fake không thể mô phỏng có integration test riêng không?
- [ ] Có kiểm tra đồng thời, transaction hoặc idempotency nếu hợp đồng yêu cầu không?
- [ ] HTTP request/response, schema và mã lỗi có được xác minh giữa consumer và provider không?
- [ ] Event/message có kiểm tra phiên bản, trường bắt buộc và quy tắc xử lý trùng không?
- [ ] Test double có giữ đúng phạm vi đơn giản, không giả vờ mô phỏng mọi thứ không?
- [ ] Khi hợp đồng thay đổi, fake, adapter, caller và stub có được cập nhật đồng bộ không?

Tính tương thích giữa test double và thành phần thật được bảo vệ tốt nhất bằng một hợp đồng hành vi rõ ràng và các test chạy trên từng implementation. Fake giúp phản hồi nhanh, còn integration và contract test xác nhận những đặc tính mà fake không thể đại diện. Khi mỗi test được đặt đúng tầng và test double được kiểm tra thường xuyên, nhóm có thể thay thế phụ thuộc trong TDD mà vẫn tin cậy rằng hành vi ở môi trường thật phù hợp với điều caller mong đợi.
