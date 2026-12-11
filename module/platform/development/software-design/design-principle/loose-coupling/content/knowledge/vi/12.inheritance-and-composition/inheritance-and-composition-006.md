# Giữ hành vi thay thế phù hợp với hợp đồng đã cam kết

Một thành phần được thiết kế để có thể thay thế bằng implementation khác chỉ thực sự liên kết lỏng khi implementation thay thế vẫn giữ những cam kết mà bên sử dụng đang dựa vào. Cùng có một interface hoặc cùng kế thừa một class chưa đủ để chứng minh hai implementation có thể thay thế cho nhau. Nếu implementation mới từ chối đầu vào mà implementation cũ chấp nhận, trả kết quả yếu hơn, làm hỏng bất biến hoặc tạo tác dụng phụ ngoài hợp đồng, caller vẫn phải biết implementation cụ thể để sử dụng an toàn.

Nguyên lý thay thế Liskov (Liskov Substitution Principle, LSP) diễn đạt yêu cầu này: đối tượng của kiểu con hoặc implementation thay thế phải có thể được dùng ở nơi mong đợi kiểu cơ sở mà không làm sai hành vi mà hợp đồng đã cam kết. Điều này áp dụng cho kế thừa class và cả các implementation của interface/port. Trong thiết kế loose coupling, giữ khả năng thay thế giúp caller phụ thuộc vào hợp đồng ổn định thay vì phải phụ thuộc vào từng biến thể triển khai.

Sau bài học này, bạn có thể:

- Giải thích tính thay thế về mặt hành vi và mối liên hệ với LSP.
- Kiểm tra tiền điều kiện, hậu điều kiện và bất biến khi thay implementation.
- Nhận diện implementation tăng điều kiện đầu vào, làm yếu cam kết đầu ra hoặc tạo tác dụng phụ không tương thích.
- Thiết kế hợp đồng có thể được nhiều implementation đáp ứng.
- Viết contract test để kiểm chứng các implementation thay thế lẫn nhau.
- Chọn composition hoặc tách interface khi quan hệ kế thừa không phản ánh đúng hành vi.

## 1. Cùng kiểu chưa chắc cùng hành vi

Giả sử một ứng dụng sử dụng `DocumentStore` để lưu và đọc tài liệu. Hợp đồng của nó quy định:

- `save(key, content)` chấp nhận mọi khóa không rỗng và nội dung hợp lệ theo định dạng đã công bố.
- Khi `save` trả về thành công, nội dung đã được lưu bền vững theo cam kết của store.
- `get(key)` trả về nội dung của lần lưu thành công gần nhất hoặc `Optional.empty()` nếu chưa có tài liệu.
- Lưu lại cùng khóa sẽ thay thế nội dung trước đó.

Ứng dụng có thể dùng `InMemoryDocumentStore` trong kiểm thử và `SqlDocumentStore` trong môi trường sản xuất. Cả hai cùng triển khai interface, nhưng phải cùng đáp ứng những cam kết trên.

```java
interface DocumentStore {
    void save(String key, String content);
    Optional<String> get(String key);
}
```

Một implementation có thể biên dịch đúng nhưng vi phạm hợp đồng:

```java
final class ReadOnlyDocumentStore implements DocumentStore {
    public void save(String key, String content) {
        throw new UnsupportedOperationException("Read only");
    }

    public Optional<String> get(String key) {
        return loadFromArchive(key);
    }
}
```

Nếu caller được phép gọi `save` theo hợp đồng `DocumentStore`, implementation chỉ đọc không thể thay thế an toàn. Nó có cùng chữ ký nhưng từ chối một hành vi mà hợp đồng đã hứa. Vấn đề nằm ở thiết kế abstraction: `DocumentStore` gộp khả năng đọc và ghi trong khi một implementation chỉ hỗ trợ đọc.

Có thể tách hợp đồng theo nhu cầu:

```java
interface DocumentReader {
    Optional<String> get(String key);
}

interface DocumentWriter {
    void save(String key, String content);
}

interface DocumentStore extends DocumentReader, DocumentWriter {}
```

Consumer chỉ đọc phụ thuộc vào `DocumentReader`; consumer cần cả đọc và ghi phụ thuộc vào `DocumentStore` hoặc hai capability phù hợp. `ReadOnlyDocumentStore` có thể triển khai `DocumentReader` mà không giả vờ hỗ trợ thao tác ghi.

## 2. LSP nói về hợp đồng hành vi

LSP không chỉ yêu cầu kiểu con có đủ phương thức của kiểu cha. Nó yêu cầu kiểu thay thế giữ được các cam kết mà caller hợp lý có thể dựa vào.

Có thể xem hợp đồng qua ba nhóm điều kiện:

| Thành phần hợp đồng | Yêu cầu với implementation thay thế |
|---|---|
| Tiền điều kiện (precondition) | Không được yêu cầu caller đáp ứng điều kiện mạnh hơn hợp đồng gốc |
| Hậu điều kiện (postcondition) | Phải bảo đảm ít nhất những kết quả mà hợp đồng gốc đã cam kết |
| Bất biến (invariant) | Phải duy trì các quy tắc trạng thái mà abstraction công bố |

Ví dụ, nếu hợp đồng cho phép lưu mọi khóa không rỗng, implementation thay thế không thể tự đặt thêm điều kiện “khóa phải dài ít nhất 8 ký tự” mà không thay đổi hợp đồng. Đó là tăng tiền điều kiện.

Nếu hợp đồng nói rằng khi `save` trả về thành công, dữ liệu đã được lưu bền vững, implementation thay thế không thể chỉ đặt dữ liệu vào một buffer trong bộ nhớ rồi trả về như thể đã lưu xong. Đó là làm yếu hậu điều kiện.

Nếu hợp đồng bảo đảm mỗi khóa ánh xạ tới tối đa một tài liệu hiện hành, implementation không được để trạng thái công khai có hai giá trị xung đột cho cùng khóa. Đó là vi phạm bất biến.

## 3. Không tăng tiền điều kiện

Caller viết mã dựa trên miền đầu vào được hợp đồng chấp nhận. Implementation thay thế không được thu hẹp miền đó mà không có thay đổi hợp đồng có chủ đích.

Giả sử hợp đồng `ShippingRateProvider` chấp nhận mọi địa chỉ giao hàng hợp lệ trong các quốc gia mà ứng dụng hỗ trợ. Một adapter mới chỉ hỗ trợ địa chỉ có mã bưu chính, trong khi một số quốc gia không sử dụng mã bưu chính. Nếu adapter từ chối những request hợp lệ theo hợp đồng, caller phải biết implementation cụ thể để tránh lỗi.

```java
interface ShippingRateProvider {
    ShippingQuote quote(ShippingAddress address, Parcel parcel);
}
```

Implementation thay thế có thể chấp nhận nhiều trường hợp hơn, nhưng không nên yêu cầu caller cung cấp thêm thông tin bắt buộc mà hợp đồng chung không quy định.

Trong thực tế, có thể biểu diễn quan hệ này như sau: tiền điều kiện của implementation thay thế phải bằng hoặc yếu hơn (ít hạn chế hơn) tiền điều kiện của hợp đồng gốc. Nếu cần một điều kiện bổ sung thực sự, hãy cân nhắc một capability hoặc hợp đồng riêng, hoặc thay đổi hợp đồng chung và cập nhật tất cả consumer một cách có kiểm soát.

## 4. Không làm yếu hậu điều kiện

Hậu điều kiện là kết quả mà caller được quyền tin tưởng khi thao tác hoàn tất. Implementation thay thế phải duy trì kết quả đó.

Với `DocumentStore`, nếu `save` trả về thành công có nghĩa dữ liệu đã bền vững, implementation mới phải bảo đảm điều này theo đúng mức cam kết. Nó có thể dùng transaction SQL, ghi file an toàn hoặc một hệ thống lưu trữ khác. Cách làm khác nhau không quan trọng nếu kết quả quan sát được vẫn đúng.

Một implementation ghi bất đồng bộ có thể hợp lệ nếu hợp đồng chỉ cam kết “đã nhận vào hàng đợi”. Nhưng nếu hợp đồng đã cam kết “đã lưu bền vững”, việc trả về trước khi dữ liệu được bảo đảm ghi là vi phạm.

Vì vậy, hãy diễn đạt hậu điều kiện chính xác. Những từ như “đã lưu”, “đã gửi”, “đã xử lý” có thể mang nhiều mức ý nghĩa. Hợp đồng cần nói rõ caller được phép giả định điều gì sau khi nhận kết quả.

## 5. Bảo vệ bất biến và quy tắc trạng thái

Một implementation thay thế cần duy trì các bất biến công khai của abstraction. Nếu caller tin rằng một thao tác giữ chỗ không thể giữ cùng một ghế cho hai đơn hàng, mọi implementation của `SeatReservation` phải bảo đảm điều đó, kể cả khi có yêu cầu đồng thời.

Ví dụ hợp đồng:

- Một ghế chỉ có tối đa một reservation đang hiệu lực tại một thời điểm.
- Nếu `reserve` trả về thành công, các ghế trong kết quả đã được giữ cho reservation đó.
- Nếu không thể giữ đủ số lượng yêu cầu và hợp đồng quy định thao tác nguyên tử, không có ghế nào bị giữ một phần.

Implementation dùng khóa trong bộ nhớ có thể đáp ứng hợp đồng trong một tiến trình; implementation dùng transaction hoặc cơ chế khóa phân tán có thể đáp ứng trong nhiều instance. Cả hai phải giữ cùng invariant ở phạm vi triển khai mà hợp đồng cam kết.

Không nên cho implementation tự định nghĩa lại ý nghĩa trạng thái như `RESERVED`, `CONFIRMED` hoặc `EXPIRED`. Nếu caller phải hiểu những biến thể riêng để sử dụng đúng, abstraction chưa thống nhất ngữ nghĩa.

## 6. Lịch sử hành vi cũng là một phần của hợp đồng

Một implementation có thể trả kết quả đúng trong một lần gọi nhưng vẫn vi phạm hợp đồng khi xét chuỗi thao tác. LSP vì thế còn liên quan đến các quy tắc trạng thái theo thời gian, đôi khi được gọi là *history constraints*.

Ví dụ, một `Account` có hợp đồng cho phép nạp và rút tiền, với bất biến số dư không âm. Một kiểu con `FrozenAccount` kế thừa `Account` nhưng từ chối mọi lần rút tiền, kể cả khi số dư đủ. Nếu caller dựa vào hợp đồng rằng tài khoản đang hoạt động cho phép rút tiền hợp lệ, kiểu con này không thể thay thế mà không làm thay đổi hành vi.

Một ví dụ kinh điển khác là `MutableRectangle` có `setWidth` và `setHeight`, với cam kết mỗi setter chỉ thay đổi một chiều. Nếu `Square` kế thừa và buộc chiều rộng bằng chiều cao, lời gọi `setWidth(5)` cũng làm thay đổi chiều cao. Kiểu con vi phạm cam kết hành vi mà caller mong đợi từ hình chữ nhật mutable.

```java
class MutableRectangle {
    void setWidth(int width) { ... }
    void setHeight(int height) { ... }
    int width() { ... }
    int height() { ... }
}

final class Square extends MutableRectangle {
    @Override
    void setWidth(int width) {
        super.setWidth(width);
        super.setHeight(width);
    }
}
```

Nếu caller viết `rectangle.setWidth(5)` rồi dựa vào chiều cao không đổi, `Square` phá vỡ kỳ vọng. Một mô hình hình học có thể biểu diễn hình vuông như một loại hình chữ nhật về mặt toán học, nhưng quan hệ kế thừa giữa hai class mutable không nhất thiết giữ được hợp đồng hành vi.

Giải pháp có thể là dùng abstraction chung cho hình có diện tích, hoặc dùng composition để chia sẻ phép tính mà không ép quan hệ thay thế không đúng.

## 7. Ngoại lệ và lỗi phải tương thích với hợp đồng

Implementation thay thế không nên bất ngờ phát sinh loại lỗi mới cho một đầu vào hợp lệ theo hợp đồng, hoặc làm thay đổi cách caller phải xử lý thất bại.

Ví dụ, hợp đồng `PaymentGateway` công bố các kết quả `Accepted`, `Declined` và lỗi `PaymentUnavailable`. Một adapter mới không nên để `VendorSpecificAuthenticationException` lọt thẳng vào module nghiệp vụ nếu caller không được yêu cầu biết SDK đó. Adapter nên ánh xạ lỗi kỹ thuật sang lỗi thuộc hợp đồng, giữ thông tin nguyên nhân cần thiết cho log và xử lý vận hành.

Hợp đồng cũng cần quy định điều gì xảy ra khi timeout. Có thể nhà cung cấp đã nhận giao dịch nhưng response bị mất. Nếu caller retry ngay mà không có idempotency key, giao dịch có thể bị tính hai lần. Implementation mới phải tuân thủ cam kết về trạng thái không xác định, retry và idempotency đã công bố.

Với Java, kiểu checked exception của method override bị ràng buộc bởi chữ ký kiểu cha, nhưng điều đó không tự bảo đảm tính tương thích hành vi. Runtime exception, lỗi miền và tác dụng phụ vẫn cần được xem xét trong hợp đồng.

## 8. Tác dụng phụ và đặc tính phi chức năng có thể là cam kết

Hợp đồng không chỉ mô tả giá trị trả về. Caller có thể dựa vào tác dụng phụ hoặc đặc tính vận hành đã được công bố, chẳng hạn:

- Thao tác có nguyên tử hay có thể cập nhật một phần.
- Có phát sự kiện sau khi lưu thành công không.
- Thao tác có idempotent khi gửi lại cùng request không.
- Dữ liệu có được đọc theo read-your-writes hay eventual consistency.
- Kết quả có thứ tự hay không.
- Có giới hạn kích thước request hoặc thời gian xử lý được cam kết không.

Không phải mọi đặc tính hiệu năng đều cần đưa vào interface. Chỉ những cam kết có ý nghĩa với caller hoặc hệ thống vận hành mới cần được mô tả. Nhưng một khi đã công bố, implementation thay thế phải đáp ứng hoặc thông báo rõ rằng nó không phù hợp với hợp đồng đó.

## 9. Ví dụ: nhiều implementation của một cổng thanh toán

Ứng dụng định nghĩa hợp đồng:

```java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

Hợp đồng có thể quy định:

- `request` không null, số tiền dương và loại tiền thuộc tập được hỗ trợ.
- `Accepted` chỉ được trả về khi nhà cung cấp đã chấp nhận giao dịch và có mã tham chiếu.
- `Declined` biểu thị giao dịch bị từ chối; không được báo thành công.
- Lỗi không xác định trạng thái phải được biểu diễn riêng để caller không retry mù quáng.
- Adapter không được tự thay đổi số tiền hoặc loại tiền của request.

Hai implementation có thể là:

```java
final class PrimaryPaymentAdapter implements PaymentGateway {
    public PaymentResult charge(PaymentRequest request) {
        // Gọi nhà cung cấp chính và ánh xạ response.
        return ...;
    }
}

final class SandboxPaymentAdapter implements PaymentGateway {
    public PaymentResult charge(PaymentRequest request) {
        // Mô phỏng cùng ngữ nghĩa hợp đồng trong môi trường thử nghiệm.
        return ...;
    }
}
```

`SandboxPaymentAdapter` không nhất thiết có cùng cơ chế bảo mật hoặc độ bền như adapter sản xuất. Nó cần được dùng trong đúng phạm vi đã công bố. Nếu test dựa vào một hành vi mà sandbox không mô phỏng, chẳng hạn xử lý timeout không xác định hoặc tranh chấp đồng thời, cần có integration test bổ sung với môi trường thích hợp.

Điểm quan trọng là cả hai implementation phải giữ các cam kết mà caller được phép dựa vào trong phạm vi sử dụng của chúng. Một fake quá đơn giản có thể giúp unit test nhanh nhưng không thay thế được contract test và integration test.

## 10. Cách thiết kế hợp đồng để có thể thay thế

Khi định nghĩa interface hoặc base class, hãy mô tả rõ:

1. **Miền đầu vào:** dữ liệu nào hợp lệ, điều kiện nào bắt buộc và giới hạn nào được áp dụng.
2. **Kết quả:** trạng thái thành công có ý nghĩa gì, dữ liệu trả về có những bảo đảm nào.
3. **Lỗi:** loại lỗi nào có thể xảy ra, trạng thái sau lỗi ra sao và caller nên xử lý thế nào.
4. **Bất biến:** quy tắc trạng thái nào phải luôn đúng.
5. **Tác dụng phụ:** thao tác có ghi dữ liệu, phát sự kiện, tiêu thụ tài nguyên hoặc thay đổi input không.
6. **Thứ tự và tính lặp:** có cam kết thứ tự, idempotency, tính nguyên tử hoặc consistency không.
7. **Vòng đời:** implementation có giữ tham chiếu hoặc tài nguyên sau lời gọi không; ai chịu trách nhiệm đóng tài nguyên.

Hợp đồng nên dùng kiểu dữ liệu và ngôn ngữ nghiệp vụ ổn định. Tránh đưa kiểu riêng của SDK, bảng dữ liệu hoặc thuật toán nội bộ vào chữ ký nếu caller không cần biết.

## 11. Khi kế thừa không bảo đảm thay thế: ưu tiên composition

Kế thừa phù hợp khi kiểu con thực sự là một biến thể của kiểu cha và giữ được hợp đồng hành vi. Nếu kiểu con phải vô hiệu hóa phương thức, ném `UnsupportedOperationException` cho thao tác hợp lệ hoặc thay đổi ý nghĩa của trạng thái, quan hệ thay thế có thể không đúng.

Trong trường hợp đó, có thể:

- Tách interface nhỏ theo capability mà consumer cần.
- Dùng composition để tái sử dụng hành vi mà không thừa kế toàn bộ hợp đồng.
- Tạo abstraction chung mô tả đúng hành vi mà các biến thể thực sự chia sẻ.
- Đặt chính sách biến thể trong collaborator được inject thay vì tạo subtype ép buộc.

Ví dụ, thay vì `ReadOnlyDocumentStore` kế thừa `DocumentStore` rồi ném lỗi ở `save`, hãy cho nó triển khai `DocumentReader`. Consumer ghi dữ liệu yêu cầu `DocumentWriter` hoặc `DocumentStore`. Kiểu dữ liệu và hợp đồng khiến việc sử dụng sai trở nên khó xảy ra hơn.

## 12. Kiểm thử hợp đồng cho mọi implementation

Một bộ contract test dùng chung giúp kiểm tra các implementation có giữ cùng hành vi hay không. Bộ test nên tập trung vào kết quả quan sát được, không khóa cách cài đặt bên trong.

| Nhóm kiểm thử | Điều cần xác minh | Ví dụ với `DocumentStore` |
|---|---|---|
| Tiền điều kiện | Các implementation chấp nhận cùng miền đầu vào | Mọi khóa không rỗng đều có thể lưu |
| Hậu điều kiện | Kết quả thành công giữ cam kết | Sau `save`, `get` trả về nội dung mới nhất |
| Bất biến | Trạng thái không vi phạm quy tắc | Một khóa có một nội dung hiện hành |
| Trường hợp lỗi | Lỗi không để lại trạng thái ngoài hợp đồng | Lưu thất bại không báo thành công giả |
| Tính lặp | Gọi lại cùng thao tác có hành vi đã định | Lưu cùng nội dung không tạo bản ghi xung đột |
| Tính nhất quán | Mức nhất quán được công bố được giữ | Đọc sau ghi trả kết quả theo cam kết |

Ví dụ bộ test có thể được chạy với từng implementation:

```java
abstract class DocumentStoreContractTest {
    protected abstract DocumentStore createStore();

    @Test
    void savedDocumentCanBeReadBack() {
        DocumentStore store = createStore();

        store.save("doc-1", "Nội dung A");

        assertEquals("Nội dung A", store.get("doc-1").orElseThrow());
    }

    @Test
    void savingSameKeyReplacesPreviousContent() {
        DocumentStore store = createStore();
        store.save("doc-1", "A");

        store.save("doc-1", "B");

        assertEquals("B", store.get("doc-1").orElseThrow());
    }
}
```

Các lớp test cụ thể cung cấp `InMemoryDocumentStore` hoặc `SqlDocumentStore`. Bổ sung test cho lỗi, durability và concurrency theo cam kết thực tế của hợp đồng. Không nên bắt implementation bộ nhớ giả lập chính xác mọi đặc tính của cơ sở dữ liệu nếu hợp đồng không yêu cầu điều đó.

## 13. Dùng kiểm thử dựa trên thuộc tính và chuỗi thao tác

Một số vi phạm chỉ xuất hiện với dữ liệu hoặc thứ tự gọi đặc biệt. Property-based testing có thể tạo nhiều đầu vào để kiểm tra invariant, ví dụ:

- Lưu một khóa hợp lệ rồi đọc lại luôn trả nội dung tương ứng.
- Ghi đè khóa không làm xuất hiện hai giá trị hiện hành cho cùng khóa.
- Số dư tài khoản không bao giờ âm sau bất kỳ chuỗi thao tác hợp lệ nào.
- Không có hai reservation đang hiệu lực cho cùng một ghế.

Với stateful API, hãy kiểm tra chuỗi hành động thay vì từng method riêng lẻ. Ví dụ `reserve`, `release`, `reserve` có thể bộc lộ lỗi mà test gọi `reserve` một lần không phát hiện.

Property test không thay thế hiểu biết về hợp đồng. Các thuộc tính cần được rút ra từ cam kết đã công bố; nếu không, test có thể chỉ xác minh giả định riêng của implementation.

## 14. Quy trình xác minh khả năng thay thế

Khi thêm implementation mới hoặc thay subtype, hãy làm theo các bước:

1. **Đọc hợp đồng hiện có.** Ghi rõ tiền điều kiện, hậu điều kiện, invariant, lỗi và tác dụng phụ.
2. **So sánh miền đầu vào.** Implementation mới có từ chối trường hợp hợp lệ mà implementation cũ chấp nhận không?
3. **So sánh cam kết đầu ra.** Nó có trả kết quả yếu hơn, thiếu dữ liệu hoặc báo thành công trước khi hoàn tất không?
4. **Kiểm tra trạng thái và chuỗi hành vi.** Các invariant và quy tắc chuyển trạng thái có còn đúng không?
5. **Kiểm tra lỗi và side effect.** Lỗi có bị lộ sai tầng, trạng thái có bị cập nhật một phần hoặc thao tác có bị lặp ngoài ý muốn không?
6. **Chạy contract test chung.** Dùng cùng bộ test cho mọi implementation và bổ sung integration test ở nơi cần kiểm tra hạ tầng thật.
7. **Thử thay implementation trong composition root.** Xác minh caller không cần sửa và hành vi quan sát được vẫn phù hợp.
8. **Nếu không thay thế được, sửa abstraction.** Tách capability, điều chỉnh hợp đồng có kiểm soát hoặc dùng composition thay cho quan hệ kế thừa không phù hợp.

Không nên chỉ kiểm tra rằng chương trình biên dịch sau khi đổi class. Biên dịch xác nhận tương thích kiểu ở một mức; contract test và kiểm thử hành vi mới xác minh được khả năng thay thế.

## Ghi nhớ

Khả năng thay thế là cam kết về hành vi, không chỉ là quan hệ kiểu. Implementation thay thế không được tăng tiền điều kiện, làm yếu hậu điều kiện hoặc phá vỡ invariant và quy tắc trạng thái mà caller dựa vào. Lỗi, tác dụng phụ, tính nhất quán và hành vi theo chuỗi thao tác cũng có thể thuộc hợp đồng. Hãy thiết kế abstraction theo capability thực sự, tách interface khi implementation chỉ hỗ trợ một phần hợp đồng và ưu tiên composition khi quan hệ kế thừa không đúng về hành vi. Chạy cùng contract test trên mọi implementation để xác minh caller có thể thay thế chúng mà không phải biết chi tiết triển khai.
