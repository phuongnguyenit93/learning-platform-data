# Phân tích chi phí I/O và tuần tự hóa khi implementation gọi dịch vụ từ xa

## Bridge không làm cho lời gọi từ xa trở thành lời gọi cục bộ

Trong Bridge, Abstraction gọi Implementor qua một interface. Concrete Implementor có thể chạy trong cùng tiến trình, dùng thư viện hệ điều hành hoặc gửi yêu cầu đến một dịch vụ từ xa. Khi implementation nằm sau ranh giới mạng, một lời gọi phương thức có thể bao gồm nhiều công việc: tạo request, tuần tự hóa dữ liệu, chờ mạng, xử lý ở máy chủ, nhận response và giải tuần tự hóa.

Vì vậy, một interface Java trông đơn giản như `renderer.render(report)` không có nghĩa thao tác đó có chi phí tương đương một lời gọi đối tượng thông thường. Bridge giúp tách abstraction khỏi cách thực hiện; nó không xóa độ trễ mạng, chi phí CPU, cấp phát bộ nhớ hay khả năng lỗi của hệ thống phân tán.

Bài này tập trung vào tình huống một Concrete Implementor gọi dịch vụ từ xa. Mục tiêu là nhận diện các thành phần chi phí, thiết kế ranh giới API phù hợp và đo đạc trước khi tối ưu.

## Các thành phần tạo nên chi phí

Một request từ client đến dịch vụ thường có các thành phần sau:

1. **Chuẩn bị dữ liệu:** chuyển dữ liệu nghiệp vụ thành DTO hoặc cấu trúc request có thể truyền đi.
2. **Tuần tự hóa (serialization):** mã hóa object thành byte hoặc văn bản theo định dạng giao thức.
3. **I/O mạng:** thiết lập hoặc tái sử dụng kết nối, gửi byte, chờ server và nhận response.
4. **Xử lý phía server:** xác thực, giải tuần tự hóa, thực thi nghiệp vụ, truy cập tài nguyên và tạo kết quả.
5. **Giải tuần tự hóa (deserialization):** chuyển response thành kiểu dữ liệu mà client sử dụng.
6. **Hậu xử lý:** kiểm tra kết quả, chuyển lỗi giao thức thành lỗi ứng dụng và cập nhật trạng thái ở Abstraction.

Các thành phần có thể chồng lấp khi dùng streaming hoặc xử lý bất đồng bộ. Tuy nhiên, mô hình sau hữu ích để ước lượng ban đầu:

\[
T_{total} \approx N \times RTT + T_{encode} + T_{transfer} + T_{server} + T_{decode} + T_{queue}
\]

Trong đó:

- `N` là số lần gọi mạng tuần tự trong một thao tác nghiệp vụ.
- `RTT` là thời gian khứ hồi mạng của một request/response.
- `T_encode` và `T_decode` là thời gian tuần tự hóa và giải tuần tự hóa ở client.
- `T_transfer` phụ thuộc kích thước payload, băng thông và tình trạng mạng.
- `T_server` gồm thời gian xử lý và I/O phía dịch vụ.
- `T_queue` là thời gian chờ ở client, gateway, load balancer hoặc server.

Đây là mô hình gần đúng cho các lời gọi tuần tự. Nếu các request độc lập chạy song song, không thể đơn giản cộng toàn bộ RTT; khi đó cần đo latency thực tế và thời gian hoàn tất của cả nhóm.

## Nhiều lời gọi nhỏ có thể đắt hơn một lời gọi có dữ liệu lớn

Giả sử một báo cáo có 100 dòng và Implementor từ xa cung cấp giao thức gồm `begin()`, `defineColumns()`, `addRow()` và `finish()`. Nếu mỗi phương thức phát sinh một request mạng, một báo cáo có thể cần hơn 100 lần round trip.

```mermaid
sequenceDiagram
    participant A as Abstraction
    participant I as Remote Implementor
    participant S as Report Service
    A->>I: begin(title)
    I->>S: request 1
    S-->>I: response 1
    A->>I: defineColumns(columns)
    I->>S: request 2
    S-->>I: response 2
    loop Mỗi dòng báo cáo
        A->>I: addRow(cells)
        I->>S: request
        S-->>I: response
    end
    A->>I: finish()
    I->>S: request cuối
    S-->>I: artifact
    I-->>A: kết quả
```

Nếu RTT trung bình là 40 ms và có 103 request tuần tự, riêng thời gian chờ khứ hồi đã xấp xỉ 4,12 giây, chưa tính mã hóa, truyền dữ liệu và xử lý server. Một implementation cục bộ có thể chịu được API nhiều thao tác nhỏ; một implementation từ xa thường không nên ánh xạ mỗi thao tác nhỏ thành một request độc lập.

Không phải cứ ít request hơn là tốt hơn trong mọi tình huống. Payload khổng lồ có thể làm tăng thời gian truyền, bộ nhớ đệm và áp lực GC. Cần cân bằng giữa số round trip, kích thước request, khả năng streaming và nhu cầu xử lý từng phần.

## Chọn hợp đồng Implementor theo đơn vị công việc có ý nghĩa

Khi backend từ xa là một lựa chọn hợp lệ, hãy cân nhắc thiết kế interface ở mức thao tác nghiệp vụ đủ lớn. Thay vì gửi từng dòng, Abstraction có thể tạo một `ReportDocument` hoàn chỉnh rồi gọi `render(document)` một lần.

```mermaid
classDiagram
    class SalesReport {
        -ReportRenderer renderer
        +export(sales) RenderedReport
    }
    class ReportRenderer {
        <<interface>>
        +render(document) RenderedReport
    }
    class LocalHtmlRenderer
    class RemotePdfRenderer
    class ReportDocument
    class RenderedReport

    SalesReport --> ReportRenderer : composition
    ReportRenderer <|.. LocalHtmlRenderer
    ReportRenderer <|.. RemotePdfRenderer
    SalesReport ..> ReportDocument : tạo dữ liệu nghiệp vụ
    ReportRenderer ..> RenderedReport : trả kết quả
```

Interface này vẫn là Implementor của Bridge. `LocalHtmlRenderer` có thể kết xuất trong tiến trình; `RemotePdfRenderer` có thể mã hóa tài liệu và gửi đến dịch vụ PDF. Abstraction không cần biết nơi thực hiện hay giao thức mạng.

### Ví dụ Java: DTO và Implementor từ xa

Các lớp dưới đây minh họa ranh giới API. Phần vận chuyển HTTP/gRPC cụ thể được trừu tượng hóa qua `RemoteReportClient` để ví dụ không phụ thuộc thư viện mạng.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

final class ReportDocument {
    private final String title;
    private final List<String> columns;
    private final List<List<String>> rows;

    ReportDocument(String title, List<String> columns, List<List<String>> rows) {
        this.title = Objects.requireNonNull(title, "title");
        this.columns = Collections.unmodifiableList(new ArrayList<>(columns));

        List<List<String>> copy = new ArrayList<>();
        for (List<String> row : rows) {
            copy.add(Collections.unmodifiableList(new ArrayList<>(row)));
        }
        this.rows = Collections.unmodifiableList(copy);
    }

    String title() { return title; }
    List<String> columns() { return columns; }
    List<List<String>> rows() { return rows; }
}

final class RenderedReport {
    private final String mediaType;
    private final byte[] content;

    RenderedReport(String mediaType, byte[] content) {
        this.mediaType = Objects.requireNonNull(mediaType, "mediaType");
        this.content = Objects.requireNonNull(content, "content").clone();
    }

    String mediaType() { return mediaType; }
    byte[] content() { return content.clone(); }
}

interface ReportRenderer {
    RenderedReport render(ReportDocument document);
}

interface ReportCodec {
    byte[] encode(ReportDocument document);
    RenderedReport decode(byte[] response);
}

interface RemoteReportClient {
    byte[] render(byte[] requestBytes, int timeoutMillis);
}

final class RemotePdfRenderer implements ReportRenderer {
    private final ReportCodec codec;
    private final RemoteReportClient client;
    private final int timeoutMillis;

    RemotePdfRenderer(ReportCodec codec, RemoteReportClient client,
                      int timeoutMillis) {
        this.codec = Objects.requireNonNull(codec, "codec");
        this.client = Objects.requireNonNull(client, "client");
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException("timeoutMillis must be positive");
        }
        this.timeoutMillis = timeoutMillis;
    }

    @Override
    public RenderedReport render(ReportDocument document) {
        Objects.requireNonNull(document, "document");
        byte[] request = codec.encode(document);
        byte[] response = client.render(request, timeoutMillis);
        return codec.decode(response);
    }
}

final class SalesReport {
    private final ReportRenderer renderer;

    SalesReport(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    RenderedReport export(List<List<String>> salesRows) {
        ReportDocument document = new ReportDocument(
                "Revenue report",
                java.util.Arrays.asList("Date", "Product", "Amount"),
                salesRows);
        return renderer.render(document);
    }
}
```

`RemotePdfRenderer` mã hóa một DTO và thực hiện một thao tác request/response. `SalesReport` vẫn chỉ gọi hợp đồng `ReportRenderer`. Một `LocalHtmlRenderer` có thể triển khai cùng interface nhưng không cần mạng.

DTO cần có schema ổn định và dữ liệu có thể tuần tự hóa. Tránh gửi trực tiếp object domain phức tạp chứa lazy proxy, kết nối cơ sở dữ liệu, callback, thread hoặc tham chiếu vòng. Một DTO nhỏ, bất biến và có phiên bản rõ ràng giúp kiểm soát payload, tương thích và kiểm thử.

## Chi phí tuần tự hóa không chỉ là thời gian CPU

Serialization có thể tiêu tốn nhiều tài nguyên hơn thời gian encode/decode được đo bằng profiler:

- **CPU:** chuyển object thành byte, parse JSON, xác thực schema, nén và mã hóa.
- **Bộ nhớ:** tạo buffer, chuỗi trung gian, object sau decode và bản sao payload.
- **Garbage collection:** nhiều object ngắn hạn và buffer lớn làm tăng allocation rate và áp lực GC.
- **Kích thước payload:** field lặp lại, tên thuộc tính dài hoặc dữ liệu dư thừa làm tăng byte truyền.
- **Tính tương thích:** schema thay đổi có thể yêu cầu chuyển đổi dữ liệu hoặc giữ nhiều phiên bản decoder.

Không nên chọn JSON, Protocol Buffers, Avro hay một định dạng khác chỉ dựa trên một benchmark tổng quát. Hãy đo bằng dữ liệu thực tế, kích thước payload điển hình và cực đại, ngôn ngữ hai đầu, yêu cầu debug, khả năng tiến hóa schema và giới hạn vận hành.

### Ước lượng payload và thời gian

Nếu request có kích thước `S` byte và thông lượng hữu dụng là `B` byte/giây, thời gian truyền lý tưởng có cận dưới gần:

\[
T_{transfer} \geq \frac{S}{B}
\]

Thời gian thực tế còn chịu ảnh hưởng của TLS, TCP congestion, packet loss, proxy, framing và các lần copy buffer. Với request nhỏ, RTT thường lấn át thời gian truyền. Với request lớn, truyền dữ liệu, encode/decode và bộ nhớ có thể trở thành nút thắt.

Hãy đo riêng:

| Chỉ số | Điều nó giúp xác định |
|---|---|
| Số request cho một thao tác nghiệp vụ | API có quá chatty hay không. |
| Kích thước request/response p50, p95, p99 | Payload có phình to hoặc có đuôi phân phối lớn không. |
| Thời gian encode/decode | Serialization có chiếm đáng kể CPU không. |
| RTT và server processing time | Độ trễ đến từ mạng hay xử lý dịch vụ. |
| Allocation rate và GC pause | Buffer/object trung gian có gây áp lực bộ nhớ không. |
| Timeout, retry và lỗi theo loại | Tối ưu hiệu năng có làm tăng lỗi hoặc request trùng không. |

## Batching: giảm round trip nhưng cần giữ giới hạn payload

Nếu một nghiệp vụ tạo nhiều mục dữ liệu, batching có thể gom chúng thành một request hoặc một số batch có kích thước giới hạn. Thay vì `addRow()` qua mạng cho từng dòng, Abstraction xây dựng `ReportDocument` rồi gửi một lần.

Lợi ích:

- Giảm số RTT tuần tự.
- Giảm overhead header, framing và xác thực lặp lại.
- Cho phép server tối ưu xử lý theo lô.
- Có thể nén một payload tổng thể hiệu quả hơn nhiều payload rất nhỏ.

Đánh đổi:

- Request lớn hơn cần nhiều bộ nhớ để xây dựng, encode và decode.
- Lỗi một batch có thể làm thất bại nhiều mục cùng lúc.
- Retry toàn bộ batch có thể lặp lại tác dụng phụ nếu thao tác không idempotent.
- Thời gian hoàn tất từng mục có thể tăng vì phải chờ batch đầy hoặc được flush.

Không nên gom mọi thứ thành một payload vô hạn. Đặt giới hạn số dòng, byte tối đa và thời gian chờ flush. Với dữ liệu rất lớn, streaming hoặc chunking có thể phù hợp hơn; khi đó giao thức phải định nghĩa cách đánh số chunk, hoàn tất, hủy và phục hồi khi kết nối đứt.

## Connection pooling và tái sử dụng kết nối

Mở một kết nối mới cho từng thao tác có thể tốn thời gian DNS, TCP handshake, TLS handshake và tài nguyên phía server. Client từ xa nên dùng connection pool hoặc cơ chế tái sử dụng kết nối phù hợp với giao thức và thư viện.

Một pool cần có giới hạn:

- Số kết nối tối đa để tránh làm quá tải dịch vụ.
- Thời gian chờ lấy kết nối để request không xếp hàng vô hạn.
- Chính sách idle timeout và kiểm tra kết nối đã bị đóng.
- Giới hạn thời gian request và đóng tài nguyên đúng cách.
- Cách xử lý backpressure khi pool cạn.

Pool quá nhỏ làm tăng thời gian chờ; pool quá lớn có thể tăng số socket, context switching và tải lên server. Hãy theo dõi thời gian chờ lấy connection cùng với RTT để phân biệt nghẽn ở pool với nghẽn mạng.

## Timeout, retry và kết quả không chắc chắn

Một lời gọi từ xa có thể timeout dù server đã thực hiện xong thao tác. Client không thể luôn suy ra rằng timeout có nghĩa là server chưa nhận request. Đây là khác biệt quan trọng so với lời gọi local.

Ví dụ, dịch vụ render đã tạo xong file PDF nhưng response bị mất. Nếu client retry mà server tạo một artifact mới hoặc ghi đè một tài nguyên khác, có thể phát sinh tác dụng phụ trùng lặp.

Các biện pháp cần cân nhắc:

- **Timeout rõ ràng:** giới hạn thời gian kết nối, chờ response và toàn bộ deadline của nghiệp vụ. Không đặt timeout vô hạn.
- **Idempotency key:** gửi một định danh ổn định cho một yêu cầu nghiệp vụ; server dùng nó để nhận diện retry của cùng thao tác.
- **Retry có chọn lọc:** chỉ retry lỗi tạm thời phù hợp, giới hạn số lần và dùng exponential backoff có jitter.
- **Không retry mù quáng:** lỗi xác thực, dữ liệu không hợp lệ hoặc lỗi nghiệp vụ thường không tự hết khi gửi lại.
- **Giữ ngữ nghĩa lỗi:** chuyển lỗi transport thành loại lỗi mà Abstraction có thể xử lý, đồng thời giữ nguyên nguyên nhân để quan sát và chẩn đoán.

Interface Implementor nên công bố cách timeout và lỗi được biểu diễn. Không nên biến timeout thành kết quả rỗng hoặc một artifact giả vì điều đó khiến Abstraction báo thành công sai.

## Compression và streaming: chọn theo đặc điểm dữ liệu

Nén có thể giảm số byte truyền nhưng tiêu tốn CPU và bộ nhớ. Nó thường có ích khi payload lớn và có thể nén tốt; có thể làm tăng latency với payload nhỏ hoặc dữ liệu vốn đã nén. Hãy đo tổng thời gian encode, nén, truyền, giải nén và decode, không chỉ đo kích thước sau nén.

Streaming giúp xử lý dữ liệu theo từng phần mà không cần giữ toàn bộ request hoặc response trong bộ nhớ. Nó phù hợp với báo cáo lớn, tệp media hoặc tập dữ liệu liên tục. Đổi lại, streaming làm giao thức phức tạp hơn:

- Cần định nghĩa thời điểm bắt đầu và kết thúc stream.
- Cần xử lý lỗi giữa stream và giải phóng tài nguyên.
- Cần quyết định client có thể tiêu thụ từng phần trước khi toàn bộ kết quả hoàn tất hay không.
- Cần xác định cách hủy và backpressure khi consumer chậm.

Nếu client chỉ cần một artifact nhỏ, request/response thông thường có thể dễ vận hành hơn. Không nên thêm streaming chỉ vì nó có vẻ nhanh hơn trong một tình huống chưa đo.

## Cache ở đâu và cache điều gì?

Cache có thể giảm số lần gọi dịch vụ từ xa, nhưng phải phân biệt cache kết quả với cache dữ liệu đầu vào. Ví dụ, PDF render từ một báo cáo bất biến có thể được cache theo report ID và phiên bản dữ liệu; một báo cáo lấy dữ liệu live cần chính sách freshness khác.

Trước khi cache, xác định:

- Khóa cache có chứa mọi yếu tố ảnh hưởng đến kết quả không, ví dụ template version, locale, renderer version và dữ liệu đầu vào.
- TTL hoặc quy tắc invalidation là gì.
- Có chấp nhận dữ liệu cũ hay không.
- Hai client có thể nhìn thấy kết quả khác nhau do quyền truy cập hay cấu hình cá nhân không.
- Cache miss đồng thời có tạo nhiều request giống nhau hay không.

Không cache lỗi tạm thời như thể đó là kết quả hợp lệ. Không bỏ qua kiểm tra quyền truy cập chỉ vì artifact đã có trong cache. Cache là một tối ưu có ngữ nghĩa nhất quán rõ ràng, không phải cách thay thế hợp đồng của Implementor.

## Giữ Abstraction độc lập với chi tiết vận chuyển

`SalesReport` không nên biết URL, HTTP header, JSON library, TLS certificate hay mã trạng thái HTTP. Những chi tiết đó thuộc Concrete Implementor hoặc một transport client mà nó sử dụng.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as SalesReport (Abstraction)
    participant I as RemotePdfRenderer
    participant T as RemoteReportClient
    participant S as PDF Service
    C->>A: export(sales)
    A->>A: tạo ReportDocument
    A->>I: render(document)
    I->>I: encode DTO
    I->>T: render(requestBytes, deadline)
    T->>S: gửi request qua mạng
    S->>S: decode, xử lý, encode response
    S-->>T: response bytes
    T-->>I: response bytes
    I->>I: decode artifact
    I-->>A: RenderedReport
    A-->>C: RenderedReport
```

Nhờ ranh giới này, có thể thay `RemotePdfRenderer` bằng `LocalHtmlRenderer` hoặc một renderer từ xa khác mà không sửa logic tạo báo cáo. Đồng thời, có thể kiểm thử `SalesReport` bằng fake renderer không thực hiện I/O.

## Đo đạc trước khi tối ưu

Tối ưu một hệ thống từ xa mà không đo có thể chỉ chuyển chi phí từ nơi này sang nơi khác. Hãy tạo một phép đo có thể lặp lại với dữ liệu đại diện và tách từng thành phần.

Quy trình gợi ý:

1. **Xác định workload:** số dòng, kích thước field, số client đồng thời, tần suất gọi và kích thước response.
2. **Ghi baseline:** latency p50/p95/p99, throughput, error rate, số request mỗi nghiệp vụ và kích thước payload.
3. **Tách thời gian:** đo encode/decode ở client, thời gian chờ connection, RTT, thời gian server và hậu xử lý.
4. **Kiểm tra tải đồng thời:** quan sát queue, connection pool, CPU, heap và GC khi tăng concurrency.
5. **Thay một yếu tố:** thử batching, payload schema nhỏ hơn, pooling, compression hoặc cache riêng rẽ.
6. **So sánh cả hiệu năng và độ đúng:** xác nhận kết quả, lỗi, timeout, retry và tính nhất quán vẫn theo hợp đồng.
7. **Đặt ngưỡng vận hành:** deadline, payload tối đa, số retry và giới hạn concurrency cần được công bố và giám sát.

Một bảng kết quả benchmark nên giữ lại môi trường, phiên bản dịch vụ, kích thước payload, số lần lặp và mức đồng thời. Nếu chỉ ghi một con số trung bình, tail latency và các lần timeout có thể bị che khuất.

## Ví dụ so sánh hai thiết kế

Giả sử cùng một báo cáo có 200 dòng:

| Thuộc tính | API chatty | API theo lô |
|---|---|---|
| Hợp đồng | `begin`, `addRow` lặp lại, `finish` | `render(ReportDocument)` |
| Số request tuần tự | Khoảng 203 | 1 |
| RTT với 30 ms mỗi request | Khoảng 6,09 giây chỉ tính RTT | Khoảng 30 ms chỉ tính RTT |
| Payload | Nhiều request nhỏ | Một request lớn hơn |
| Bộ nhớ client | Ít dữ liệu giữ trong mỗi lần gọi, nhưng nhiều overhead | Cần tạo/giữ DTO và buffer batch |
| Phục hồi khi lỗi | Biết từng bước đã gửi nhưng phải quản lý trạng thái dở dang | Một request thất bại có thể cần gửi lại cả công việc; cần idempotency |
| Phù hợp | Streaming hoặc giao thức thật sự cần tương tác từng phần | Công việc có thể biểu diễn thành một đơn vị request/response |

Con số trên chỉ minh họa ảnh hưởng của round trip; chưa tính thời gian truyền, encode/decode, xử lý server hoặc việc các request có thể được gom/đồng thời hóa. Kết quả thực tế phải được benchmark trong môi trường mục tiêu.

## Các đánh đổi cần ghi nhận

| Tối ưu | Lợi ích có thể có | Chi phí hoặc rủi ro |
|---|---|---|
| Gộp nhiều thao tác thành một request | Giảm RTT và overhead giao thức. | Payload lớn, lỗi ảnh hưởng nhiều mục, cần giới hạn batch. |
| Dùng định dạng nhị phân | Có thể giảm kích thước và CPU parse ở một số workload. | Khó debug trực tiếp, cần quản lý schema và phiên bản. |
| Compression | Giảm byte truyền. | Tăng CPU, bộ nhớ và latency với dữ liệu nhỏ hoặc khó nén. |
| Connection pooling | Giảm chi phí thiết lập kết nối. | Cần giới hạn pool, xử lý stale connection và backpressure. |
| Cache kết quả | Giảm request lặp và thời gian phản hồi. | Dữ liệu cũ, invalidation và nguy cơ rò rỉ theo quyền truy cập. |
| Async/parallel calls | Tăng throughput hoặc giảm thời gian chờ tổng khi tác vụ độc lập. | Điều phối lỗi, hủy, thứ tự kết quả và giới hạn concurrency phức tạp hơn. |
| Streaming | Giảm bộ nhớ đỉnh và cho phép xử lý sớm. | Giao thức vòng đời, retry và cleanup phức tạp hơn. |

Không có một tối ưu phù hợp với mọi Concrete Implementor. Hãy giữ hợp đồng Abstraction ổn định, lựa chọn chiến lược trong Concrete Implementor và kiểm tra lại ngữ nghĩa sau mỗi tối ưu.

## Những lỗi thiết kế thường gặp

- **Xem lời gọi remote như lời gọi local:** tạo interface quá mịn khiến một thao tác nghiệp vụ phát sinh hàng trăm RTT.
- **Gửi object domain trực tiếp:** payload kéo theo trạng thái không cần thiết, proxy hoặc cấu trúc khó tương thích.
- **Không giới hạn payload:** batch tăng vô hạn gây áp lực heap, network và server.
- **Retry mọi exception:** có thể nhân đôi tác dụng phụ hoặc kéo dài sự cố.
- **Timeout không rõ ràng:** thread chờ vô hạn hoặc các tầng dùng deadline mâu thuẫn.
- **Tối ưu serialization bằng cảm tính:** định dạng mới có thể giảm byte nhưng tăng CPU hoặc làm schema khó tiến hóa.
- **Chỉ đo latency trung bình:** p95/p99, timeout và lỗi có thể xấu đi dù trung bình cải thiện.
- **Để Abstraction biết HTTP/JSON:** làm mất khả năng thay implementation và kéo chi tiết vận chuyển lên tầng nghiệp vụ.
- **Cache không có quy tắc freshness:** client nhận kết quả cũ mà không biết.
- **Không kiểm thử lỗi giữa chừng:** dữ liệu hoặc tài nguyên có thể ở trạng thái không nhất quán sau timeout.

## Ghi nhớ

Khi Concrete Implementor gọi dịch vụ từ xa, chi phí của một thao tác gồm RTT, truyền dữ liệu, serialization/deserialization, xử lý server, queue và bộ nhớ trung gian. Thiết kế hợp đồng theo đơn vị công việc có ý nghĩa để tránh API chatty; dùng DTO có schema rõ, giới hạn payload, deadline và retry an toàn. Batching, pooling, compression, cache và streaming đều có lợi ích kèm đánh đổi. Hãy đo latency phân vị, số request, payload, CPU và GC trên workload đại diện trước khi chọn tối ưu. Bridge giữ Abstraction độc lập với backend, còn Concrete Implementor chịu trách nhiệm quản lý các chi tiết I/O từ xa.
