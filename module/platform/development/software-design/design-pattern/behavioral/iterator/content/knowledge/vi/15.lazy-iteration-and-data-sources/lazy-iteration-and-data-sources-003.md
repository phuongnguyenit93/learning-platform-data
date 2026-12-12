# Phân biệt trang rỗng, trang cuối và lỗi tải dữ liệu

*Chương: Duyệt lười và tích hợp nguồn dữ liệu thực tế*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator giúp mã sử dụng duyệt tuần tự dữ liệu mà không cần biết dữ liệu được lưu trong bộ nhớ hay được tải dần từ một nguồn bên ngoài. Khi tích hợp API phân trang, cơ sở dữ liệu hoặc dịch vụ từ xa, iterator thường phải tải từng trang khi client cần phần tử tiếp theo.

Một lỗi thiết kế phổ biến là coi trang không có phần tử, trang cuối và lỗi tải dữ liệu là cùng một trạng thái “không còn dữ liệu”. Ba tình huống này có ý nghĩa khác nhau:

- **Trang rỗng (empty page):** một yêu cầu tải thành công nhưng trang hiện tại không có phần tử. Nguồn vẫn có thể cung cấp trang tiếp theo.
- **Trang cuối (last page):** nguồn xác nhận không còn trang tiếp theo. Trang cuối có thể có phần tử hoặc cũng có thể rỗng.
- **Lỗi tải dữ liệu (load failure):** không nhận được một trang hợp lệ do timeout, mất kết nối, lỗi xác thực, giới hạn tốc độ hoặc lỗi máy chủ. Đây không phải tín hiệu kết thúc dữ liệu.

Iterator phân trang cần biểu diễn riêng trạng thái dữ liệu và trạng thái tải. Nếu dùng `items.isEmpty()` làm điều kiện kết thúc, một trang rỗng ở giữa luồng có thể khiến chương trình bỏ qua các trang sau. Nếu coi lỗi tải như trang cuối, ứng dụng có thể âm thầm trả về kết quả thiếu.

## 1. Ba tình huống có ngữ nghĩa khác nhau

Hãy xem một nguồn dữ liệu trả về trang gồm danh sách phần tử và cursor tiếp theo:

```text
Trang 1: items = [A, B], nextCursor = "p2"
Trang 2: items = [],    nextCursor = "p3"
Trang 3: items = [C],   nextCursor = "p4"
Trang 4: items = [D],   nextCursor = không có
```

Trang 2 rỗng nhưng không phải trang cuối vì `nextCursor` vẫn tồn tại. Iterator phải tiếp tục tải trang 3. Trang 4 là trang cuối vì nguồn không cung cấp cursor tiếp theo; iterator vẫn phải trả phần tử `D` trước khi báo hết.

Một nguồn cũng có thể trả trang đầu rỗng và không có cursor tiếp theo. Khi đó tập kết quả thực sự rỗng. Hoặc nó có thể trả một trang cuối rỗng sau một số trang trước đó, ví dụ do cách API xác định ranh giới trang. Cả hai đều là kết thúc bình thường, nhưng không thể suy ra chỉ từ `items.isEmpty()`.

Lỗi tải khác hoàn toàn:

```text
Yêu cầu trang tiếp theo
        |
        +-- Thành công, có items --------> xử lý các phần tử
        |
        +-- Thành công, items rỗng -------> kiểm tra cursor tiếp theo
        |
        +-- Thành công, không cursor -----> đánh dấu đã hết sau khi đọc xong trang
        |
        +-- Thất bại ----------------------> báo lỗi; không coi là hết dữ liệu
```

## 2. Đừng dùng danh sách rỗng để biểu diễn mọi trạng thái

Một API nguồn dữ liệu nên trả đủ thông tin để client phân biệt nội dung trang với trạng thái tiếp tục. Ví dụ một kiểu `Page<T>` có thể chứa:

- `items`: các phần tử của trang hiện tại.
- `nextCursor`: token mờ (opaque token) dùng để yêu cầu trang kế tiếp; không có token nghĩa là nguồn xác nhận đã hết.

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public record Page<T>(List<T> items, Optional<String> nextCursor) {
    public Page {
        Objects.requireNonNull(items, "items");
        Objects.requireNonNull(nextCursor, "nextCursor");
        items = List.copyOf(items);
    }
}
```

Ví dụ dùng Java 17 vì có `record`; `List.copyOf` yêu cầu Java 10 trở lên. `List.copyOf` tạo danh sách không sửa đổi và không chấp nhận phần tử `null`. Nếu hợp đồng nguồn cho phép `null`, cần chọn cách sao chép khác và mô tả rõ điều đó.

Trong dự án, đặt `Page<T>` và `PageSource<T>` ở các file riêng (hoặc dùng kiểu lồng nhau nếu phù hợp). Các đoạn mã bên dưới là những phần của cùng một ví dụ; chúng dùng chung hai kiểu này.

Với mô hình này:

| `items` | `nextCursor` | Diễn giải |
|---|---|---|
| Có phần tử | Có cursor | Trang có dữ liệu và còn trang sau |
| Rỗng | Có cursor | Trang rỗng trung gian; tiếp tục tải |
| Có phần tử | Không có cursor | Trang cuối có dữ liệu; trả hết phần tử rồi kết thúc |
| Rỗng | Không có cursor | Nguồn xác nhận không còn dữ liệu; kết thúc bình thường |
| Không có `Page` hợp lệ do lỗi | Không áp dụng | Tải thất bại; báo lỗi, không đánh dấu kết thúc |

`nextCursor` là thông tin điều khiển phân trang, không phải số phần tử. Một số API dùng `nextLink`, `hasMore`, `pageNumber` hoặc `continuationToken`; nguyên tắc vẫn giống nhau: dùng trường điều khiển do hợp đồng API quy định để xác định có trang tiếp theo hay không.

## 3. Trang rỗng có thể vẫn còn dữ liệu phía sau

Trang rỗng trung gian có thể xuất hiện trong nhiều tình huống:

- API lọc dữ liệu sau khi xác định phạm vi trang, nên một đoạn dữ liệu không có phần tử thỏa bộ lọc nhưng cursor vẫn tiến đến đoạn tiếp theo.
- Một dịch vụ phân tán đọc từng phân vùng (partition); phân vùng hiện tại không có bản ghi phù hợp, nhưng các phân vùng khác vẫn có dữ liệu.
- Quyền truy cập hoặc điều kiện truy vấn khiến trang hiện tại không trả bản ghi, trong khi continuation token vẫn hợp lệ.
- Nguồn dùng cursor theo thời gian hoặc theo phạm vi khóa, và phạm vi hiện tại không có bản ghi.

Ví dụ, API trả:

```json
{
  "items": [],
  "nextCursor": "cursor-02"
}
```

Phản hồi này là một lần tải thành công. Iterator phải cập nhật cursor sang `cursor-02` và tiếp tục lấy trang kế tiếp. Nếu dừng chỉ vì danh sách `items` rỗng, chương trình sẽ bỏ qua dữ liệu có ở những trang sau.

Ngược lại, nếu API trả:

```json
{
  "items": [],
  "nextCursor": null
}
```

và hợp đồng API định nghĩa `null` là không còn trang sau, đây là kết thúc bình thường. Hãy luôn dựa vào hợp đồng thực tế của API; không tự giả định `null`, chuỗi rỗng hay trường bị thiếu có cùng ý nghĩa nếu tài liệu nguồn không quy định như vậy.

## 4. Trang cuối vẫn có thể chứa phần tử

Một trang cuối thường là trang có dữ liệu nhưng không có cursor tiếp theo. Iterator phải trả hết các phần tử của trang này trước khi `hasNext()` trả `false`.

Ví dụ:

```text
Trang hiện tại: [D, E]
nextCursor: không có
```

Trạng thái iterator cần là “đã tải trang cuối nhưng còn phần tử chưa đọc”. Chỉ sau khi đã trả cả `D` và `E`, iterator mới ở trạng thái hết dữ liệu.

Đây là lý do nên phân biệt hai cờ:

- Trang hiện tại còn phần tử để đọc hay không.
- Nguồn còn trang tiếp theo hay không.

Nếu dùng một biến `done` và đặt `done = true` ngay khi nhận trang không có cursor, rồi để `hasNext()` trả `false` ngay lập tức, các phần tử của trang cuối sẽ bị mất.

## 5. Lỗi tải không phải kết thúc bình thường

Lỗi tải nghĩa là iterator chưa biết trang tiếp theo có dữ liệu hay không. Ví dụ:

- Timeout hoặc mất kết nối.
- HTTP 429 do vượt giới hạn tốc độ.
- HTTP 5xx do máy chủ tạm thời không hoạt động.
- Token hết hạn hoặc thông tin xác thực không hợp lệ.
- Phản hồi không đúng định dạng hoặc thiếu trường bắt buộc.
- Lỗi giải mã hoặc lỗi truy cập cơ sở dữ liệu.

Không nên xử lý các lỗi này bằng cách trả về danh sách rỗng hoặc đặt cờ `finished = true`. Làm vậy khiến client hiểu rằng dữ liệu đã được đọc đầy đủ dù thực tế chưa tải xong.

Hãy dùng các loại kết quả hoặc ngoại lệ tách biệt, ví dụ:

| Kết quả tải | Ý nghĩa | Hành động iterator |
|---|---|---|
| `Page` hợp lệ có phần tử | Tải thành công | Đưa phần tử vào lượt duyệt |
| `Page` hợp lệ rỗng, còn cursor | Tải thành công, còn trang | Tiếp tục tải trang sau |
| `Page` hợp lệ không còn cursor | Đã hết nguồn | Đọc hết trang hiện tại rồi kết thúc |
| Lỗi tạm thời | Chưa lấy được trang | Giữ nguyên cursor, báo lỗi hoặc retry theo chính sách |
| Lỗi không thể khắc phục | Không thể tiếp tục với yêu cầu hiện tại | Ném lỗi rõ ràng, không giả làm kết thúc |
| Phản hồi không hợp lệ | Nguồn vi phạm hợp đồng | Báo lỗi dữ liệu/protocol |

`NoSuchElementException` chỉ nên biểu thị iterator đã hết dữ liệu bình thường khi client gọi `next()`. Lỗi mạng hoặc lỗi parse không phải `NoSuchElementException`.

## 6. Thiết kế PageSource và PagedIterator

Một nguồn phân trang có thể được mô hình hóa bằng giao diện trả về `Page<T>` và nhận cursor hiện tại:

```java
import java.io.IOException;
import java.util.Optional;

@FunctionalInterface
public interface PageSource<T> {
    Page<T> fetch(Optional<String> cursor) throws IOException;
}
```

`Optional.empty()` ở lần gọi đầu tiên biểu thị yêu cầu trang đầu. Sau khi nhận trang có `nextCursor`, iterator truyền cursor đó cho lần gọi kế tiếp. Nếu nguồn dùng số trang hoặc URL tiếp theo, kiểu tham số có thể được thay bằng kiểu cursor riêng.

Một iterator phân trang tối thiểu có thể được triển khai như sau:

```java
import java.io.UncheckedIOException;
import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;

public final class PagedIterator<T> implements Iterator<T> {
    private final PageSource<T> source;

    private Optional<String> cursor = Optional.empty();
    private Iterator<T> currentItems = Collections.emptyIterator();
    private boolean finished;
    private boolean prepared;
    private T nextItem;

    public PagedIterator(PageSource<T> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public boolean hasNext() {
        return prepareNext();
    }

    @Override
    public T next() {
        if (!prepareNext()) {
            throw new NoSuchElementException("No more elements");
        }

        T result = nextItem;
        nextItem = null;
        prepared = false;
        return result;
    }

    private boolean prepareNext() {
        if (prepared) {
            return true;
        }

        while (!currentItems.hasNext() && !finished) {
            final Page<T> page;
            try {
                page = Objects.requireNonNull(
                    source.fetch(cursor), "PageSource returned null"
                );
            } catch (IOException ex) {
                throw new UncheckedIOException("Unable to load the next page", ex);
            }

            currentItems = page.items().iterator();
            cursor = page.nextCursor();
            finished = cursor.isEmpty();
        }

        if (!currentItems.hasNext()) {
            return false;
        }

        nextItem = currentItems.next();
        prepared = true;
        return true;
    }
}
```

Iterator này thực hiện tải lười: constructor chưa gọi nguồn dữ liệu; lần đầu `hasNext()` hoặc `next()` mới tải trang. Nếu trang rỗng nhưng có cursor tiếp theo, vòng `while` tiếp tục tải cho đến khi tìm thấy phần tử hoặc nguồn xác nhận kết thúc.

Khi nhận trang cuối có phần tử, `finished` được đặt thành `true` nhưng `currentItems` vẫn còn phần tử. Iterator trả hết những phần tử đó rồi mới trả `false`. Đây là điểm bảo đảm trang cuối không bị bỏ qua.

Nếu `fetch` ném `IOException`, iterator bọc lỗi thành `UncheckedIOException`. Cursor và iterator trang hiện tại chưa bị cập nhật bởi lần tải thất bại, nên lần gọi sau có thể thử lại cùng cursor nếu nguồn hỗ trợ đọc lại một cách an toàn. Iterator không tự retry vô hạn; chính sách retry thuộc về caller hoặc lớp `PageSource`.

Ví dụ trên không hỗ trợ `remove()`, do đó phương thức mặc định của `Iterator` ném `UnsupportedOperationException`. Nó cũng giả định `PageSource` trả về một trang hoàn chỉnh, đã giải mã và xác thực trước khi trả cho iterator.

## 7. Trình tự trạng thái của iterator phân trang

Có thể mô hình hóa iterator bằng các trạng thái sau:

```mermaid
stateDiagram-v2
    [*] --> ChuaTai
    ChuaTai --> DangTai: hasNext() / next()
    DangTai --> CoPhanTu: trang hợp lệ có phần tử
    DangTai --> DangTai: trang rỗng và còn cursor
    DangTai --> Het: trang rỗng, không còn cursor
    DangTai --> Loi: timeout / lỗi nguồn / dữ liệu sai
    CoPhanTu --> CoPhanTu: next() và còn phần tử trong trang
    CoPhanTu --> DangTai: hết trang, còn cursor
    CoPhanTu --> Het: hết trang cuối
    Loi --> DangTai: caller retry cùng cursor
    Het --> [*]
```

Trong implementation, các trạng thái có thể được biểu diễn bằng nhiều trường như `currentItems`, `cursor`, `finished` và `prepared`. Điều quan trọng là không gộp `Loi` vào `Het`. Sau lỗi, iterator chưa có đủ thông tin để khẳng định nguồn đã hết.

## 8. Cursor phải chỉ tiến sau khi tải thành công

Cursor thường là token mờ do server tạo ra. Client không nên tự tăng, phân tích hoặc chỉnh sửa token nếu hợp đồng API không cho phép. Chỉ cập nhật cursor sau khi đã nhận và xác thực phản hồi trang hợp lệ.

Quy tắc an toàn:

1. Gửi yêu cầu bằng cursor hiện tại.
2. Nếu tải thất bại, giữ nguyên cursor để có thể retry theo chính sách.
3. Nếu phản hồi thành công, xác thực cấu trúc trang và danh sách phần tử.
4. Chỉ sau đó mới nhận `items` và `nextCursor` từ trang.
5. Nếu không có cursor tiếp theo, đánh dấu nguồn đã hết nhưng vẫn trả hết phần tử của trang hiện tại.

Nếu cập nhật cursor trước khi phản hồi được xác thực, một lỗi parse hoặc lỗi mạng giữa chừng có thể khiến chương trình bỏ qua trang. Nếu cursor được lưu để tiếp tục sau khi ứng dụng khởi động lại, cần xác định rõ checkpoint được ghi sau khi tải trang hay sau khi xử lý hết các phần tử của trang; hai thời điểm này có ngữ nghĩa phục hồi khác nhau.

## 9. Phân biệt lỗi tạm thời và lỗi không thể retry

Không phải lỗi nào cũng nên retry theo cùng cách.

| Loại lỗi | Ví dụ | Hướng xử lý thường dùng |
|---|---|---|
| Tạm thời | Timeout, mất kết nối ngắn, HTTP 502/503/504 | Retry có giới hạn, backoff tăng dần và jitter |
| Bị giới hạn tốc độ | HTTP 429 | Tôn trọng `Retry-After` nếu có; giới hạn số lần thử |
| Xác thực/quyền truy cập | HTTP 401/403 | Làm mới credential nếu có cơ chế; nếu không thì báo lỗi |
| Yêu cầu không hợp lệ | HTTP 400 hoặc tham số/cursor sai | Không retry y nguyên; sửa đầu vào hoặc báo lỗi |
| Cursor hết hạn | Token không còn hợp lệ theo API | Khởi động lại truy vấn nếu nghiệp vụ cho phép; tránh âm thầm bỏ dữ liệu |
| Phản hồi sai định dạng | Thiếu `items`, kiểu dữ liệu không đúng | Báo lỗi protocol/data; không coi là trang rỗng |

Mã HTTP và cách retry cụ thể phụ thuộc API. Ví dụ 404 có thể nghĩa là tài nguyên không tồn tại, nhưng ở một API khác có thể chỉ ra cursor đã hết hạn; hãy theo tài liệu nguồn thay vì áp dụng một bảng mã chung một cách máy móc.

Retry nên có giới hạn số lần, thời gian chờ tối đa và cơ chế hủy. Backoff tăng dần giúp giảm tải khi dịch vụ đang gặp sự cố; jitter giúp nhiều client không đồng loạt retry cùng thời điểm.

## 10. Retry và tính lặp an toàn của yêu cầu

Việc giữ nguyên cursor sau lỗi chỉ an toàn nếu yêu cầu tải trang có thể được lặp lại theo hợp đồng nguồn. Các yêu cầu đọc GET với cursor ổn định thường có thể retry, nhưng một số dịch vụ dùng token một lần hoặc thao tác có side effect. Khi đó, lớp nguồn cần quản lý retry, idempotency key hoặc cơ chế khôi phục phù hợp.

Không retry vô hạn bên trong `hasNext()`. `hasNext()` có thể thực hiện I/O và chặn luồng gọi; nếu nó tự retry không giới hạn, client không thể kiểm soát thời gian chờ hoặc hủy thao tác.

Một cách tổ chức là để `PageSource` thực hiện retry có giới hạn và chỉ trả `Page` sau khi thành công. Khi hết số lần thử, nó ném `IOException` hoặc ngoại lệ miền nghiệp vụ. `PagedIterator` chuyển lỗi thành `UncheckedIOException` để phù hợp chữ ký `Iterator` không khai báo checked exception.

Nếu ứng dụng cần xử lý lỗi checked một cách tường minh, có thể cung cấp abstraction riêng như `PageReader<T>` với phương thức `advance() throws IOException` thay vì buộc toàn bộ quy trình tải mạng vào `Iterator` tiêu chuẩn.

## 11. Không dùng NoSuchElementException để báo lỗi tải

`Iterator.next()` có một ý nghĩa rõ ràng: trả phần tử kế tiếp, hoặc ném `NoSuchElementException` nếu không còn phần tử. Nếu tải trang thất bại, đó là một lỗi vận hành khác và cần được biểu diễn bằng ngoại lệ tải dữ liệu.

| Tình huống | Kết quả phù hợp từ iterator |
|---|---|
| Có phần tử kế tiếp đã tải thành công | Trả phần tử |
| Đã tải trang cuối và đọc hết phần tử | `hasNext()` trả `false`; `next()` ném `NoSuchElementException` |
| Trang kế tiếp rỗng nhưng còn cursor | Tiếp tục tải cho đến khi có phần tử hoặc hết nguồn |
| Không tải được trang do timeout | Ném lỗi tải, ví dụ `UncheckedIOException` |
| Phản hồi không hợp lệ | Ném lỗi protocol hoặc lỗi dữ liệu |

Nếu bắt mọi ngoại lệ rồi trả `false` từ `hasNext()`, vòng lặp `while (iterator.hasNext())` sẽ kết thúc bình thường dù dữ liệu chưa được tải đầy đủ. Lỗi bị che giấu và kết quả đầu ra có vẻ hợp lệ nhưng thiếu phần tử.

## 12. Tải lười và thời điểm phát sinh lỗi

Với iterator tải lười, lỗi có thể xuất hiện muộn hơn thời điểm tạo iterator:

```java
Iterator<Order> orders = orderSource.iterator(); // chưa nhất thiết gọi mạng

while (orders.hasNext()) { // có thể tải trang và phát sinh lỗi ở đây
    Order order = orders.next();
    process(order);
}
```

Điều này ảnh hưởng đến cách xử lý lỗi. `try/catch` cần bao quanh cả `hasNext()` lẫn `next()` hoặc toàn bộ vòng lặp. Chỉ bọc lời gọi tạo iterator sẽ không bắt được lỗi xảy ra khi trang được tải sau đó.

```java
try {
    Iterator<Order> orders = orderSource.iterator();
    while (orders.hasNext()) {
        process(orders.next());
    }
} catch (UncheckedIOException ex) {
    reportLoadFailure(ex.getCause());
}
```

Nếu `process(order)` cũng có thể ném ngoại lệ, nên phân biệt lỗi xử lý phần tử với lỗi tải trang để quyết định có retry tải hay retry xử lý. Không retry toàn bộ lượt duyệt một cách mù quáng vì có thể xử lý trùng những phần tử đã thành công trước đó.

## 13. Các vấn đề dữ liệu thực tế khi phân trang

### 13.1. Offset pagination và dữ liệu thay đổi

Một API dùng `offset` và `limit` có thể trả trang 1 từ vị trí 0, trang 2 từ vị trí 20, v.v. Nếu dữ liệu được chèn hoặc xóa giữa hai lần tải, offset có thể làm trùng hoặc bỏ sót phần tử. Ví dụ, một bản ghi mới được chèn đầu danh sách sau khi tải trang đầu khiến các vị trí của trang sau dịch chuyển.

Cursor pagination thường ổn định hơn cho tập dữ liệu thay đổi vì cursor đại diện cho vị trí tiếp tục theo quy tắc của nguồn. Tuy vậy, tính nhất quán vẫn phụ thuộc API: cursor có thể dựa trên snapshot, khóa sắp xếp hoặc trạng thái phân vùng. Không tự suy ra bảo đảm snapshot chỉ vì API dùng cursor.

### 13.2. Thứ tự sắp xếp ổn định

Phân trang cần thứ tự xác định để tránh phần tử di chuyển giữa các trang. Nếu sắp xếp theo trường có giá trị trùng, thường cần thêm khóa duy nhất làm tiêu chí phụ, ví dụ `(createdAt, id)`. Nếu thứ tự không ổn định, một bản ghi có thể xuất hiện ở hai trang hoặc bị bỏ qua.

### 13.3. Trang rỗng liên tiếp

Một nguồn có thể trả nhiều trang rỗng liên tiếp nhưng vẫn cấp cursor mới. Iterator phải tuân theo hợp đồng, nhưng cũng cần bảo vệ khỏi vòng lặp vô hạn nếu server trả cursor không tiến triển hoặc lỗi cấu hình khiến trang rỗng lặp lại mãi. Có thể đặt giới hạn số trang rỗng liên tiếp, giới hạn tổng thời gian hoặc kiểm tra cursor lặp lại. Giới hạn đó phải phù hợp với đặc tính nguồn; không đặt một con số tùy tiện rồi âm thầm coi nguồn là đã hết.

## 14. Kiểm thử ba trạng thái và lỗi tải

Kiểm thử cần tạo nguồn trang giả (fake page source) để xác định chính xác thứ tự phản hồi. Không cần gọi dịch vụ mạng thật cho các quy tắc trạng thái cơ bản.

Các đoạn kiểm thử là phương thức trong lớp JUnit 5. Những import dùng chung gồm `java.io.IOException`, `java.io.UncheckedIOException`, `java.util.ArrayDeque`, `java.util.ArrayList`, `java.util.Iterator`, `java.util.List`, `java.util.NoSuchElementException`, `java.util.Optional`, `java.util.Queue`, `java.util.concurrent.atomic.AtomicInteger` và các assertion từ `org.junit.jupiter.api.Assertions`.

### 14.1. Trang rỗng trung gian rồi đến trang có dữ liệu

```java
@Test
void skipsEmptyIntermediatePageAndContinues() {
    Queue<Page<Integer>> pages = new ArrayDeque<>(List.of(
        new Page<>(List.of(), Optional.of("p2")),
        new Page<>(List.of(10, 20), Optional.empty())
    ));

    PageSource<Integer> source = cursor -> pages.remove();
    Iterator<Integer> iterator = new PagedIterator<>(source);

    assertTrue(iterator.hasNext());
    assertEquals(10, iterator.next());
    assertEquals(20, iterator.next());
    assertFalse(iterator.hasNext());
}
```

Trang đầu rỗng nhưng có cursor `p2`, nên iterator tiếp tục tải và trả các phần tử từ trang sau.

### 14.2. Trang cuối có dữ liệu vẫn phải được trả hết

```java
@Test
void returnsAllItemsFromLastPageBeforeExhaustion() {
    Queue<Page<String>> pages = new ArrayDeque<>(List.of(
        new Page<>(List.of("A", "B"), Optional.empty())
    ));

    Iterator<String> iterator = new PagedIterator<>(cursor -> pages.remove());

    assertEquals("A", iterator.next());
    assertTrue(iterator.hasNext());
    assertEquals("B", iterator.next());
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

Test này phát hiện lỗi đặt cờ kết thúc quá sớm khi nhận trang cuối có dữ liệu.

### 14.3. Nguồn thực sự rỗng

```java
@Test
void emptyTerminalPageMeansNoElements() {
    PageSource<String> source = cursor ->
        new Page<>(List.of(), Optional.empty());

    Iterator<String> iterator = new PagedIterator<>(source);

    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

### 14.4. Lỗi tải không bị chuyển thành kết thúc

```java
@Test
void loadFailureIsNotReportedAsEndOfData() {
    PageSource<String> source = cursor -> {
        throw new IOException("temporary network failure");
    };

    Iterator<String> iterator = new PagedIterator<>(source);

    assertThrows(UncheckedIOException.class, iterator::hasNext);
}
```

Test này xác minh lỗi tải được truyền ra dưới dạng lỗi, không bị biến thành `hasNext() == false`.

### 14.5. Retry cùng cursor sau lỗi tạm thời

```java
@Test
void failedFetchCanBeRetriedWithoutAdvancingCursor() {
    AtomicInteger attempts = new AtomicInteger();
    List<Optional<String>> requestedCursors = new ArrayList<>();

    PageSource<Integer> source = cursor -> {
        requestedCursors.add(cursor);
        if (attempts.getAndIncrement() == 0) {
            throw new IOException("temporary failure");
        }
        return new Page<>(List.of(42), Optional.empty());
    };

    Iterator<Integer> iterator = new PagedIterator<>(source);

    assertThrows(UncheckedIOException.class, iterator::hasNext);
    assertTrue(iterator.hasNext());
    assertEquals(42, iterator.next());
    assertEquals(Optional.empty(), requestedCursors.get(0));
    assertEquals(Optional.empty(), requestedCursors.get(1));
}
```

Ví dụ này mô phỏng một nguồn đọc có thể được gọi lại bằng cùng cursor. Với API có token một lần hoặc side effect, cần triển khai retry ở tầng nguồn thay vì giả định gọi lại luôn an toàn.

## 15. Checklist khi thiết kế iterator phân trang

- Phản hồi có trường riêng để biểu thị còn trang tiếp theo không?
- Trang rỗng có thể xuất hiện trước trang cuối không?
- Trang cuối có thể có phần tử không? Iterator có trả hết chúng trước khi kết thúc không?
- Lỗi tải được biểu diễn bằng ngoại lệ hoặc kiểu lỗi riêng không?
- Cursor chỉ được cập nhật sau khi phản hồi hợp lệ không?
- Retry có giới hạn và có an toàn với loại yêu cầu nguồn không?
- `hasNext()` có thể thực hiện I/O, chặn hoặc ném lỗi gì? Client có được hướng dẫn xử lý không?
- Có timeout, cancellation và giới hạn trang rỗng liên tiếp không?
- Thứ tự dữ liệu có ổn định giữa các trang không?
- Snapshot/checkpoint được tạo tại thời điểm tải, tiêu thụ hay xử lý xong trang?
- Test đã bao phủ trang rỗng trung gian, trang cuối có dữ liệu, tập rỗng, lỗi tạm thời và lỗi không thể retry chưa?

## Kết luận

Trang rỗng là kết quả tải thành công nhưng chưa chắc đã hết dữ liệu; trang cuối được xác định bởi hợp đồng cursor hoặc tín hiệu kết thúc của nguồn và vẫn có thể chứa phần tử cần trả; lỗi tải nghĩa là chưa biết trang tiếp theo có gì nên không được chuyển thành trạng thái hết. Iterator phân trang cần theo dõi riêng phần tử còn trong trang, cursor tiếp theo và trạng thái kết thúc. Chỉ tiến cursor sau khi nhận trang hợp lệ, giữ nguyên cursor khi tải thất bại để áp dụng retry có kiểm soát, và chỉ ném `NoSuchElementException` khi nguồn đã kết thúc bình thường. Phân biệt đúng ba trạng thái này giúp lượt duyệt lười không bỏ sót dữ liệu và không che giấu lỗi vận hành.
