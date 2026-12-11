# Nhận diện API bắt buộc gọi các bước theo một thứ tự ngầm

Một API có thể trông đơn giản vì nó cung cấp nhiều phương thức nhỏ, nhưng bên sử dụng chỉ gọi đúng được khi biết phải gọi chúng theo một thứ tự nhất định. Ví dụ, phải cấu hình trước khi khởi tạo, phải mở kết nối trước khi truy vấn, phải bắt đầu giao dịch trước khi ghi và phải đóng tài nguyên sau khi hoàn tất. Nếu thứ tự này chỉ tồn tại trong giả định của người viết API mà không được thể hiện trong hợp đồng, bên sử dụng rất dễ gọi sai.

Hiện tượng một thành phần phụ thuộc vào thứ tự thời gian của các lời gọi khác nhau được gọi là **liên kết thời gian** (*temporal coupling*). Liên kết thời gian không phải lúc nào cũng sai: nhiều quy trình có thứ tự nghiệp vụ hoặc vòng đời tài nguyên bắt buộc. Vấn đề xuất hiện khi thứ tự cần thiết bị ẩn, không được kiểm soát hoặc không được diễn đạt trong API. Khi đó, bên sử dụng phải ghi nhớ trình tự, lỗi chỉ xuất hiện lúc chạy và việc thay đổi một bước có thể làm hỏng các bước còn lại.

Trong thiết kế liên kết lỏng, hợp đồng cộng tác nên làm cho trình tự quan trọng trở nên rõ ràng, được kiểm tra hoặc được đóng gói trong một thao tác có ý nghĩa. Bài học này giúp nhận diện API có thứ tự gọi ngầm, hiểu rủi ro và cải thiện chúng bằng thao tác nguyên tử, trạng thái tường minh, phạm vi tài nguyên và kiểm thử ranh giới.

## 1. Liên kết thời gian là gì?

Giả sử một API xuất báo cáo cung cấp ba phương thức:

~~~java
ReportExporter exporter = new ReportExporter();

exporter.setOutputPath(Path.of("reports/monthly.csv"));
exporter.setFormat(ReportFormat.CSV);
exporter.initialize();
exporter.write(report);
exporter.close();
~~~

Đoạn mã có vẻ dễ đọc, nhưng nó chứa nhiều giả định về thứ tự:

- Phải đặt đường dẫn trước khi khởi tạo.
- Phải chọn định dạng trước khi ghi.
- Phải gọi `initialize()` trước `write()`.
- Không được gọi `write()` sau `close()`.
- Có thể phải gọi `close()` dù ghi thành công hay thất bại.

Nếu bên sử dụng bỏ qua `initialize()`, gọi `close()` quá sớm hoặc thay đổi định dạng sau khi đã ghi, API có thể lỗi hoặc tạo kết quả không đúng. Những quy tắc này là một phần của hợp đồng, dù chữ ký phương thức chưa thể hiện chúng.

Một API có liên kết thời gian ngầm thường có đặc điểm: mỗi lời gọi riêng lẻ trông hợp lệ, nhưng ý nghĩa và tính hợp lệ của lời gọi tiếp theo phụ thuộc vào lịch sử các lời gọi trước đó.

Ví dụ khác:

~~~java
connection.open();
connection.authenticate(credentials);
connection.beginTransaction();
connection.update(record);
connection.commit();
connection.close();
~~~

Nếu `update()` chỉ hợp lệ sau `beginTransaction()`, hoặc `commit()` chỉ hợp lệ khi transaction đang mở, đối tượng đang duy trì một máy trạng thái. Bên sử dụng phải biết trạng thái hiện tại và thứ tự chuyển trạng thái.

## 2. Dấu hiệu nhận diện API có thứ tự gọi ngầm

Khi đọc một API hoặc một đoạn code sử dụng API, hãy tìm các dấu hiệu sau:

- **Phương thức khởi tạo trạng thái:** tên như `initialize()`, `start()`, `open()`, `connect()` hoặc `configure()` phải được gọi trước các thao tác khác.
- **Phương thức chỉ hợp lệ sau một bước:** `write()` chỉ chạy sau `begin()`, `send()` chỉ chạy sau `prepare()`.
- **Phương thức kết thúc vòng đời:** `close()`, `finish()`, `commit()` hoặc `dispose()` làm các thao tác tiếp theo không còn hợp lệ.
- **Setter ảnh hưởng hành vi của lời gọi sau:** cấu hình được lưu trong object mutable và các phương thức khác đọc ngầm cấu hình đó.
- **Lỗi phụ thuộc lịch sử gọi:** cùng một lời gọi có thể thành công hoặc thất bại tùy vào phương thức đã được gọi trước đó.
- **Comment phải nhắc trình tự:** tài liệu có những câu như "nhớ gọi A trước B" hoặc "sau khi gọi C không được gọi D".
- **Test luôn phải chuẩn bị nhiều bước:** để kiểm tra một thao tác đơn giản, test phải khởi tạo context, cấu hình, mở tài nguyên và thiết lập trạng thái trước đó.
- **Lời gọi rải rác ở nhiều lớp:** một thành phần gọi `prepare()`, thành phần khác gọi `execute()`, thành phần thứ ba chịu trách nhiệm `close()`, nhưng không có nơi nào sở hữu toàn bộ quy trình.

Một cách rà soát thực tế là tìm những API có nhiều phương thức làm thay đổi trạng thái. Hãy hỏi: "Nếu người gọi bỏ qua bước trước, gọi sai thứ tự hoặc gọi lặp lại, hợp đồng quy định điều gì?" Nếu không có câu trả lời rõ ràng, API có thể đang dựa vào một giả định thời gian bị ẩn.

## 3. Vì sao thứ tự gọi ngầm làm tăng liên kết?

### Bên sử dụng phải biết trạng thái nội bộ

Caller phải hiểu object đang ở trạng thái nào để quyết định phương thức tiếp theo. Điều đó khiến caller phụ thuộc vào vòng đời và các chuyển trạng thái nội bộ của bên cung cấp.

### Lỗi chỉ xuất hiện khi chạy

Trình biên dịch có thể chấp nhận `write()` dù `initialize()` chưa được gọi. Sai thứ tự chỉ bị phát hiện khi chạy, có thể sau khi đã nhận request hoặc thay đổi dữ liệu.

### Quy trình bị phân tán

Nếu nhiều lớp chịu trách nhiệm cho các bước khác nhau, khó xác định nơi nào bảo đảm bước mở, commit hoặc đóng luôn được thực hiện. Một nhánh lỗi có thể quên cleanup hoặc rollback.

### Thay đổi một bước ảnh hưởng nhiều caller

Nếu nhà cung cấp thêm bước `validate()` trước `initialize()`, mọi nơi sử dụng API có thể phải cập nhật. Nếu thứ tự cũ chưa được ghi nhận trong hợp đồng và test, việc thay đổi càng rủi ro.

### Khó kiểm thử và tái sử dụng

Test phải tạo đúng lịch sử gọi để đưa object vào trạng thái cần thiết. Một thành phần muốn dùng một thao tác nhỏ có thể phải phụ thuộc vào toàn bộ quy trình khởi tạo.

Liên kết thời gian vì vậy làm tăng chi phí hiểu, kiểm thử và thay đổi. Nó cũng thường đi cùng shared mutable state: object lưu trạng thái giữa các lời gọi và nhiều caller có thể vô tình tác động đến nhau.

## 4. Phân biệt thứ tự nghiệp vụ cần thiết và thứ tự kỹ thuật bị ẩn

Không phải mọi thứ tự đều cần loại bỏ. Một đơn hàng phải được xác nhận trước khi giao; một giao dịch phải được bắt đầu trước khi commit; một stream phải được mở trước khi đọc. Đây là những ràng buộc thật của quy trình.

Điều cần thiết là làm rõ ràng buộc đó ở đúng nơi sở hữu nó:

| Tình huống | Thứ tự có hợp lý không? | Cách làm rõ |
|---|---|---|
| Xác nhận đơn hàng trước khi giao | Có, theo nghiệp vụ | Mô hình trạng thái và thao tác `ship()` kiểm tra điều kiện |
| Gọi `initialize()` trước `write()` nhưng quy tắc chỉ nằm trong comment | Thứ tự đang bị ẩn | API một lần gọi hoặc trạng thái được kiểm tra |
| Mở file trước khi ghi | Có, theo vòng đời tài nguyên | Trả về handle chỉ dùng trong phạm vi `try-with-resources` |
| Gọi `setFormat()` trước `export()` | Có thể tránh được | Truyền format trong request bất biến |
| Bắt đầu transaction rồi commit/rollback | Có, theo giao dịch | Đóng gói transaction trong một boundary quản lý toàn bộ vòng đời |
| Gọi `prepare()` rồi `execute()` nhưng caller không biết trạng thái nào hợp lệ | Rủi ro | Một thao tác cấp cao hoặc kiểu trạng thái rõ ràng |

Mục tiêu không phải làm cho mọi phương thức có thể được gọi theo mọi thứ tự. Mục tiêu là để thứ tự bắt buộc được biểu diễn bằng hợp đồng, được kiểm soát ở một nơi và có lỗi rõ ràng khi vi phạm.

## 5. Thiết kế thao tác cấp cao thay cho chuỗi lời gọi bắt buộc

Nếu một quy trình thường luôn gồm các bước cố định, hãy cân nhắc cung cấp một thao tác cấp cao thực hiện toàn bộ quy trình.

API nhiều bước:

~~~java
reportExporter.setOutputPath(path);
reportExporter.setFormat(format);
reportExporter.initialize();
reportExporter.write(report);
reportExporter.close();
~~~

API diễn đạt ý định:

~~~java
reportExporter.export(
        new ExportRequest(report, path, format));
~~~

Request bất biến gom các đầu vào cần thiết tại thời điểm gọi:

~~~java
record ExportRequest(
        Report report,
        Path outputPath,
        ReportFormat format) {
}
~~~

Implementation chịu trách nhiệm xác thực đầu vào, mở tài nguyên, ghi dữ liệu và đóng tài nguyên:

~~~java
class ReportExporter {
    void export(ExportRequest request) {
        validate(request);

        try (BufferedWriter writer =
                     Files.newBufferedWriter(request.outputPath())) {
            String content = format(
                    request.report(),
                    request.format());

            writer.write(content);
        } catch (IOException ex) {
            throw new ReportExportException(ex);
        }
    }
}
~~~

Bên gọi chỉ diễn đạt điều cần thực hiện. Các bước kỹ thuật và thứ tự của chúng được đóng gói trong một nơi. Khi cần thay đổi cách mở file, buffer hoặc formatter, caller không cần biết.

Cách này phù hợp khi quy trình là một đơn vị công việc có đầu vào và kết quả rõ ràng. Nếu quy trình thực sự cần tương tác nhiều lần hoặc kéo dài qua nhiều request, không nên ép nó thành một phương thức đồng bộ duy nhất; khi đó cần một hợp đồng trạng thái tường minh.

## 6. Khi vòng đời nhiều bước là cần thiết, hãy biểu diễn trạng thái

Một số API cần nhiều bước vì tài nguyên phải được mở, sử dụng và đóng. Trong trường hợp này, có thể giữ nhiều thao tác nhưng phải xác định trạng thái hợp lệ và cách chuyển trạng thái.

Ví dụ, một writer có ba trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Open: open()
    Open --> Open: write()
    Open --> Closed: close()
    Created --> Closed: close()
    Closed --> [*]
~~~

Hợp đồng cần nói rõ:

- `open()` chỉ được gọi một lần từ trạng thái `Created`.
- `write()` chỉ hợp lệ ở trạng thái `Open`.
- `close()` giải phóng tài nguyên và chuyển sang `Closed`.
- Sau `Closed`, thao tác ghi hoặc mở lại bị từ chối, trừ khi API công khai hỗ trợ tái sử dụng.
- Khi mở hoặc ghi thất bại, trạng thái và trách nhiệm cleanup phải được xác định.

Có thể triển khai bằng một state enum và kiểm tra điều kiện:

~~~java
enum WriterState {
    CREATED,
    OPEN,
    CLOSED
}

final class ReportWriter implements AutoCloseable {
    private WriterState state = WriterState.CREATED;
    private BufferedWriter writer;

    public void open(Path path) throws IOException {
        requireState(WriterState.CREATED);
        writer = Files.newBufferedWriter(path);
        state = WriterState.OPEN;
    }

    public void write(String content) throws IOException {
        requireState(WriterState.OPEN);
        writer.write(content);
    }

    @Override
    public void close() throws IOException {
        if (state == WriterState.CLOSED) {
            return;
        }

        if (writer != null) {
            writer.close();
        }

        state = WriterState.CLOSED;
    }

    private void requireState(WriterState expected) {
        if (state != expected) {
            throw new IllegalStateException(
                    "Expected " + expected + " but was " + state);
        }
    }
}
~~~

Đây là minh họa đơn giản. Implementation thực tế cần xử lý trường hợp `open()` thất bại, `close()` ném lỗi và đảm bảo trạng thái phản ánh đúng việc tài nguyên đã được giải phóng hay chưa.

Trạng thái tường minh giúp lỗi sai thứ tự trở nên dễ hiểu hơn. Tuy nhiên, caller vẫn phải biết trình tự. Nếu có thể, hãy dùng scope tài nguyên hoặc API cấp cao để giảm phần trình tự mà caller phải quản lý.

## 7. Dùng phạm vi tài nguyên để bảo đảm bước kết thúc

Với tài nguyên như file, socket hoặc transaction, lỗi thường xảy ra khi caller quên bước kết thúc hoặc không gọi nó trong nhánh exception. Cấu trúc quản lý phạm vi giúp bảo đảm cleanup.

Ví dụ Java với `try-with-resources`:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(inputPath)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

Khi rời khỏi block, Java tự gọi `close()`, kể cả khi thân block phát sinh exception. Caller không phải tự nhớ gọi `close()` ở mọi nhánh.

Với transaction, có thể đóng gói thứ tự begin/commit/rollback trong một abstraction:

~~~java
interface TransactionRunner {
    <T> T execute(TransactionWork<T> work);
}

@FunctionalInterface
interface TransactionWork<T> {
    T run();
}
~~~

Caller chỉ truyền công việc cần chạy:

~~~java
Order result = transactionRunner.execute(() -> {
    orders.save(order);
    inventory.reserve(order.lines());
    return order;
});
~~~

`TransactionRunner` chịu trách nhiệm bắt đầu transaction, commit nếu công việc thành công và rollback khi có lỗi theo chính sách. Caller không cần tự điều phối `begin()`, `commit()` và `rollback()`.

Cần xác định rõ hành vi với exception, checked exception, nested transaction và kết quả không thành công. Một abstraction transaction tốt phải giữ nguyên cam kết về tính nguyên tử và lỗi của hệ thống lưu trữ.

## 8. Dùng kiểu dữ liệu để giới hạn thứ tự hợp lệ

Với một số API, có thể dùng type system để khiến lời gọi sai thứ tự khó biểu diễn hơn. Một builder có các giai đoạn khác nhau là ví dụ: trước khi build, caller phải cung cấp nguồn; sau đó mới chọn định dạng và tạo request.

Một thiết kế khái quát:

~~~java
interface NeedsSource {
    NeedsFormat source(Path path);
}

interface NeedsFormat {
    ReadyToBuild format(ReportFormat format);
}

interface ReadyToBuild {
    ExportRequest build();
}
~~~

Mỗi phương thức trả về một kiểu biểu diễn giai đoạn tiếp theo. Caller không thể gọi `build()` trên `NeedsSource` vì kiểu đó chưa cung cấp phương thức `build()`.

Cách này thường được gọi là *typestate* hoặc staged builder. Nó hữu ích khi thứ tự là một phần ổn định của hợp đồng và có thể kiểm tra ở thời điểm biên dịch.

Tuy nhiên, không nên dùng typestate cho mọi quy trình. Nó có thể làm tăng số lượng kiểu và độ phức tạp của API, đặc biệt khi có nhiều nhánh tùy chọn. Với quy trình đơn giản, một request bất biến được xác thực một lần thường dễ hiểu hơn.

## 9. API fluent không tự động loại bỏ liên kết thời gian

Một API fluent cho phép nối nhiều lời gọi:

~~~java
client.configure(options)
      .authenticate(credentials)
      .connect()
      .send(message);
~~~

Cú pháp nối chuỗi có thể làm trình tự dễ đọc, nhưng không tự bảo đảm hợp đồng được kiểm soát. Nếu mỗi lời gọi trả về cùng một object mutable và caller vẫn có thể gọi sai thứ tự, liên kết thời gian vẫn còn.

API fluent chỉ thực sự giúp giới hạn trình tự khi kiểu trả về hoặc trạng thái của từng bước làm rõ thao tác tiếp theo hợp lệ. Nếu không, nó chỉ thay đổi cách viết cú pháp.

Hãy đánh giá dựa trên các câu hỏi:

- Caller có thể bỏ qua bước bắt buộc không?
- Có thể gọi lại bước đã hoàn thành không?
- Có thể gọi thao tác sau khi đóng không?
- Lỗi của một bước có để object ở trạng thái không xác định không?
- Trình biên dịch hoặc runtime có phát hiện và báo lỗi rõ không?

## 10. Liên kết thời gian trong hệ thống bất đồng bộ và phân tán

Thứ tự không chỉ tồn tại trong lời gọi hàm. Nó còn xuất hiện giữa event, message và các service.

Ví dụ, một consumer nhận các event:

~~~text
OrderCreated
PaymentAuthorized
OrderShipped
~~~

Nếu `OrderShipped` được xử lý trước `PaymentAuthorized`, trạng thái nghiệp vụ có thể không hợp lệ. Hệ thống cần xác định thứ tự được bảo đảm ở đâu và consumer phản ứng thế nào khi message đến muộn hoặc trùng lặp.

Các cách xử lý có thể gồm:

- Gắn sequence number hoặc version vào aggregate/event.
- Dùng partition key để các event liên quan được xử lý theo thứ tự trong cùng partition.
- Kiểm tra trạng thái hiện tại trước khi áp dụng event.
- Lưu event đến sớm vào hàng đợi chờ hoặc retry theo chính sách.
- Thiết kế consumer idempotent để xử lý message trùng lặp an toàn.
- Dùng state transition có điều kiện thay vì giả định event luôn đến theo thứ tự.

Không nên giả định message broker bảo đảm thứ tự toàn cục nếu hợp đồng chỉ bảo đảm thứ tự trong một partition hoặc một nhóm khóa. Cần dựa vào semantics thực tế của hạ tầng và ghi rõ cam kết đó trong hợp đồng consumer.

## 11. Kiểm thử hợp đồng thứ tự gọi

Khi một API có trạng thái hoặc thứ tự bắt buộc, test cần xác minh cả đường đi hợp lệ và cách xử lý thứ tự không hợp lệ.

Một số nhóm test quan trọng:

1. **Happy path:** gọi đúng trình tự và xác minh kết quả.
2. **Bỏ qua bước:** gọi thao tác khi điều kiện tiên quyết chưa được đáp ứng.
3. **Gọi lặp:** gọi hai lần `initialize()`, `commit()` hoặc `close()` và xác minh hành vi đã công bố.
4. **Gọi sau khi kết thúc:** thử `write()` sau `close()`.
5. **Lỗi giữa quy trình:** tạo exception sau khi mở tài nguyên hoặc bắt đầu transaction và xác minh cleanup/rollback.
6. **Thực thi đồng thời:** kiểm tra nhiều caller không làm trạng thái của nhau bị trộn.
7. **Thứ tự message:** xử lý event trùng, đến muộn hoặc sai thứ tự theo chính sách.

Ví dụ:

~~~java
@Test
void writeBeforeOpenIsRejected() {
    ReportWriter writer = new ReportWriter();

    assertThrows(
            IllegalStateException.class,
            () -> writer.write("monthly report"));
}

@Test
void writeAfterCloseIsRejected() throws IOException {
    ReportWriter writer = new ReportWriter();
    writer.open(tempPath);
    writer.close();

    assertThrows(
            IllegalStateException.class,
            () -> writer.write("monthly report"));
}
~~~

Các test này xác minh trạng thái và hợp đồng. Nếu API được thiết kế lại thành thao tác cấp cao hoặc resource scope, test nên tập trung vào việc tài nguyên luôn được đóng và kết quả nghiệp vụ đúng, thay vì kiểm tra từng bước nội bộ.

## 12. Quy trình rà soát và refactor API có thứ tự ngầm

Khi phát hiện một API yêu cầu caller nhớ nhiều bước, hãy thực hiện theo trình tự:

1. **Liệt kê các lời gọi:** tìm các phương thức thay đổi trạng thái và các điểm gọi trong codebase.
2. **Ghi lại điều kiện tiên quyết:** xác định bước nào phải xảy ra trước, bước nào chỉ hợp lệ sau một trạng thái.
3. **Xác định chủ sở hữu quy trình:** xem thành phần nào nên điều phối toàn bộ chuỗi thay vì phân tán qua nhiều caller.
4. **Phân biệt thứ tự nghiệp vụ với chi tiết kỹ thuật:** giữ các quy tắc thực sự cần thiết, đóng gói các bước triển khai.
5. **Chọn cách làm rõ hợp đồng:** thao tác cấp cao, request bất biến, resource scope, state machine hoặc typestate.
6. **Định nghĩa lỗi và trạng thái:** quy định hành vi khi gọi sai thứ tự, lỗi giữa chừng, gọi lặp hoặc gọi sau khi kết thúc.
7. **Viết characterization test:** ghi lại kết quả và tác động mà caller hiện tại đang dựa vào.
8. **Refactor từng caller:** chuyển sang API mới, có thể giữ facade tương thích trong giai đoạn chuyển tiếp.
9. **Kiểm thử ranh giới:** xác minh happy path, invalid order, cleanup, retry và concurrency.
10. **Loại bỏ API cũ khi an toàn:** chỉ xóa khi đã xác định không còn caller phụ thuộc và lộ trình tương thích được đáp ứng.

## 13. Những sai lầm thường gặp

- **Chỉ ghi thứ tự trong comment:** caller vẫn có thể gọi sai và trình biên dịch không giúp phát hiện.
- **Dùng nhiều setter để cấu hình object mutable:** các lời gọi sau phụ thuộc vào lịch sử cấu hình.
- **Để nhiều lớp chia nhau quản lý vòng đời:** khó bảo đảm bước cleanup hoặc commit luôn được thực hiện.
- **Chỉ kiểm tra sai thứ tự bằng exception chung:** thông báo không cho biết trạng thái mong đợi và trạng thái thực tế.
- **Dùng typestate quá phức tạp:** số lượng kiểu và nhánh builder có thể làm API khó học hơn.
- **Giả định fluent chain đã an toàn:** nối chuỗi không bảo đảm thứ tự hợp lệ nếu các bước vẫn dựa vào trạng thái mutable.
- **Cố loại bỏ mọi thứ tự:** một số trình tự là quy tắc nghiệp vụ hoặc ràng buộc tài nguyên cần được giữ.
- **Không xét đến lỗi giữa chừng:** API có thể đúng trên happy path nhưng rò rỉ tài nguyên hoặc để transaction ở trạng thái không xác định khi lỗi.
- **Giả định event luôn đến đúng thứ tự:** hệ thống phân tán cần chính sách version, retry, idempotency và xử lý message đến muộn.

## 14. Checklist đánh giá API

- [ ] Các bước bắt buộc và điều kiện tiên quyết được định nghĩa rõ.
- [ ] Caller không phải suy đoán trạng thái nội bộ từ lịch sử gọi.
- [ ] Có thao tác cấp cao khi quy trình là một đơn vị công việc rõ ràng.
- [ ] Đầu vào cấu hình được truyền tường minh thay vì lưu trong object mutable dùng chung.
- [ ] Vòng đời tài nguyên có phạm vi và trách nhiệm cleanup rõ.
- [ ] Trạng thái và chuyển trạng thái hợp lệ được kiểm tra.
- [ ] Gọi lặp, gọi sai thứ tự và gọi sau khi kết thúc có hành vi được công bố.
- [ ] Lỗi giữa quy trình không làm rò rỉ tài nguyên hoặc để dữ liệu ở trạng thái không nhất quán.
- [ ] Hợp đồng bất đồng bộ quy định thứ tự, version, retry và xử lý message trùng/đến muộn khi cần.
- [ ] Test bao gồm happy path, invalid order, lỗi giữa chừng và concurrency phù hợp.

Nhận diện API bắt buộc gọi các bước theo một thứ tự ngầm giúp phát hiện một dạng phụ thuộc dễ bị bỏ qua: bên sử dụng phải biết lịch sử thao tác và trạng thái nội bộ của bên cung cấp. Khi quy trình được đóng gói thành thao tác có ý nghĩa, trạng thái được biểu diễn rõ hoặc vòng đời được giới hạn trong một scope, hợp đồng trở nên dễ hiểu và dễ kiểm thử hơn. Điều này giảm liên kết thời gian không cần thiết, đồng thời giữ những thứ tự nghiệp vụ và kỹ thuật thực sự bắt buộc ở đúng nơi chịu trách nhiệm.

