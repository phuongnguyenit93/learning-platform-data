# Chuyển nguồn dữ liệu phân trang thành giao thức duyệt phần tử

API phân trang thường trả về một nhóm bản ghi cùng token hoặc đường dẫn để lấy trang tiếp theo. Client phải lặp qua các trang, kiểm tra token và duyệt các phần tử trong từng trang. Có thể đóng gói quy trình này thành một `Iterable<T>`: mỗi lần gọi `iterator()` tạo một lượt duyệt mới, còn `hasNext()` chỉ tải trang kế tiếp khi phần tử của trang hiện tại đã được dùng hết.

Thiết kế này nối nguồn dữ liệu theo trang với giao thức `Iterator` mà mã sử dụng có thể hiểu. Client duyệt từng phần tử bằng `for-each`, không cần biết kích thước trang, cách tạo request hoặc cấu trúc phân trang. Để triển khai đúng, cần xác định cách biểu diễn trang cuối, xử lý trang rỗng, giữ token, giới hạn kích thước trang, lỗi mạng và thay đổi dữ liệu giữa các request.

## 1. Mô hình dữ liệu phân trang

Một response phân trang thường chứa hai thành phần:

- `items`: danh sách phần tử của trang hiện tại.
- `nextPageToken`: thông tin dùng để yêu cầu trang kế tiếp; giá trị `null` biểu thị đã hết trang.

Ví dụ một API trả dữ liệu đơn hàng:

```json
{
  "items": [
    { "id": "O-101", "total": 120000 },
    { "id": "O-102", "total": 85000 }
  ],
  "nextPageToken": "cursor-2"
}
```

Trang tiếp theo được lấy bằng cách gửi `cursor-2`. Token có thể là chuỗi opaque, URL tiếp theo, số trang hoặc cặp khóa cuối cùng. Client nên xem token là dữ liệu do API cấp và chuyển tiếp nguyên vẹn, không tự phân tích hoặc tăng token nếu hợp đồng API không yêu cầu.

Một giao diện Java có thể mô tả nguồn trang như sau:

```java
import java.io.IOException;

public interface PageSource<T> {
    Page<T> fetch(String pageToken, int pageSize) throws IOException;
}
```

`Page<T>` trong interface này là kiểu response được định nghĩa cùng adapter; phần triển khai đầy đủ bên dưới đặt `Page` lồng trong `PagedIterable`.

Request đầu tiên truyền `pageToken = null`. Mỗi response cung cấp token cho request kế tiếp. Khi response cuối không có token tiếp theo, iterator kết thúc sau khi đã trả hết phần tử của trang đó.

## 2. Chuyển phân trang thành Iterable

`Iterable<T>` cung cấp phương thức `iterator()`. Ta có thể tạo `PagedIterable<T>` nhận một `PageSource<T>` và kích thước trang. Iterator bên trong giữ token, danh sách phần tử hiện tại, vị trí trong trang và trạng thái đã tải trước phần tử kế tiếp hay chưa.

Một yêu cầu quan trọng là tải lười (lazy loading): tạo `PagedIterable` hoặc iterator không nên gọi API ngay. Request đầu tiên chỉ xảy ra khi client gọi `hasNext()` hoặc `next()` và cần một phần tử. Các trang sau chỉ được tải khi phần tử của trang hiện tại đã tiêu thụ hết.

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

public final class PagedIterable<T> implements Iterable<T> {
    public interface PageSource<T> {
        Page<T> fetch(String pageToken, int pageSize) throws IOException;
    }

    public static final class Page<T> {
        private final List<T> items;
        private final String nextPageToken;

        public Page(List<T> items, String nextPageToken) {
            Objects.requireNonNull(items, "items");
            this.items = Collections.unmodifiableList(new ArrayList<>(items));
            this.nextPageToken = nextPageToken;
        }

        public List<T> getItems() {
            return items;
        }

        public String getNextPageToken() {
            return nextPageToken;
        }
    }

    private final PageSource<T> source;
    private final int pageSize;

    public PagedIterable(PageSource<T> source, int pageSize) {
        this.source = Objects.requireNonNull(source, "source");
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
        this.pageSize = pageSize;
    }

    @Override
    public Iterator<T> iterator() {
        return new PagedIterator();
    }

    private final class PagedIterator implements Iterator<T> {
        private final Set<String> seenTokens = new HashSet<>();
        private String requestToken;
        private List<T> currentItems = Collections.emptyList();
        private int itemIndex;
        private boolean endReached;
        private boolean prepared;
        private T nextItem;

        private void prepareNext() {
            if (prepared) {
                return;
            }

            while (true) {
                if (itemIndex < currentItems.size()) {
                    nextItem = currentItems.get(itemIndex++);
                    prepared = true;
                    return;
                }

                if (endReached) {
                    return;
                }

                Page<T> page;
                try {
                    page = source.fetch(requestToken, pageSize);
                } catch (IOException exception) {
                    throw new UncheckedIOException(exception);
                }

                if (page == null) {
                    throw new IllegalStateException("PageSource returned null");
                }

                currentItems = page.getItems();
                itemIndex = 0;

                String nextToken = page.getNextPageToken();
                if (nextToken == null) {
                    endReached = true;
                } else {
                    if (!seenTokens.add(nextToken)) {
                        throw new IllegalStateException(
                            "Pagination token repeated: " + nextToken
                        );
                    }
                    requestToken = nextToken;
                }
                // Trang rỗng nhưng còn token: tiếp tục tải trang kế tiếp.
            }
        }

        @Override
        public boolean hasNext() {
            prepareNext();
            return prepared;
        }

        @Override
        public T next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            T result = nextItem;
            nextItem = null;
            prepared = false;
            return result;
        }
    }
}
```

Đây là implementation minh họa cho API dùng token dạng `String`. Nếu API trả về URL tiếp theo hoặc kiểu cursor khác, hãy thay kiểu token bằng kiểu dữ liệu tương ứng. `Page` sao chép danh sách để cấu trúc trang không bị thay đổi nếu code bên ngoài sửa list ban đầu; đây là bản sao nông, các object phần tử vẫn có thể mutable.

## 3. Vai trò của trạng thái trong PagedIterator

| Trường | Vai trò |
| --- | --- |
| `requestToken` | Token sẽ gửi trong request tải trang kế tiếp; ban đầu là `null` |
| `currentItems` | Các phần tử của trang vừa tải |
| `itemIndex` | Vị trí phần tử tiếp theo trong trang hiện tại |
| `endReached` | Đã nhận response không có token tiếp theo hay chưa |
| `prepared` | Đã lấy sẵn một phần tử cho `hasNext()` hay chưa |
| `nextItem` | Phần tử đã chuẩn bị để `next()` trả về |
| `seenTokens` | Phát hiện token lặp để tránh vòng lặp phân trang do API lỗi |

`prepared` là cờ riêng vì phần tử hợp lệ có thể là `null`. Không nên dùng `nextItem == null` để biểu thị chưa có phần tử; nếu API cho phép null, hai trạng thái đó không thể phân biệt. Trong implementation trên, `Page` cũng giữ list bằng `ArrayList` nên có thể chứa phần tử null.

`prepareNext()` thực hiện ba việc theo thứ tự:

1. Nếu đã chuẩn bị phần tử, không làm gì thêm. Nhờ vậy gọi `hasNext()` nhiều lần không tải trang hoặc tiêu thụ thêm phần tử.
2. Nếu trang hiện tại còn phần tử, lấy phần tử kế tiếp vào bộ đệm và trả về.
3. Nếu trang hiện tại hết, tải trang kế tiếp cho tới khi tìm được phần tử hoặc gặp trang cuối.

Vòng `while` trong `prepareNext()` xử lý trang rỗng nhưng vẫn có token tiếp theo. Một API có thể trả trang rỗng do lọc phía server, phân vùng hoặc thay đổi dữ liệu; iterator vẫn phải tiếp tục nếu response cho biết còn trang. Nếu response cuối rỗng và token tiếp theo là `null`, iterator kết thúc bình thường.

Mỗi `PagedIterator` giữ token và cursor riêng, nên hai lần gọi `iterator()` có thể bắt đầu hai lượt lấy dữ liệu độc lập nếu `PageSource` hỗ trợ gọi lại từ token đầu. Điều này có thể tạo thêm request và đọc lại cùng dữ liệu. Nếu nguồn thực chất là một cursor hoặc subscription chỉ dùng được một lần, hãy công bố rõ `PagedIterable` không thể duyệt lại. Không chia sẻ một `PagedIterator` cho nhiều luồng nếu chưa có cơ chế khóa bảo vệ toàn bộ trạng thái cursor và request.

## 4. Sử dụng trong mã ứng dụng

Giả sử client API có phương thức `fetchOrders(token, pageSize)` trả về `Page<Order>`. Có thể bọc nó thành `Iterable<Order>`:

```java
PagedIterable.PageSource<Order> source =
    (token, pageSize) -> orderApi.fetchOrders(token, pageSize);

Iterable<Order> orders = new PagedIterable<>(source, 100);

for (Order order : orders) {
    invoiceService.process(order);
}
```

Mã sử dụng chỉ thấy `Iterable<Order>`. Nó không cần biết trang nào đang được đọc, token nào được gửi hoặc khi nào API trả trang cuối. Nếu sau này nguồn chuyển từ REST API sang truy vấn database theo cursor, có thể giữ nguyên abstraction nếu adapter vẫn cung cấp từng phần tử theo hợp đồng.

Có thể dùng iterator tường minh nếu cần dừng sau một số phần tử:

```java
import java.util.Iterator;

Iterator<Order> iterator = orders.iterator();
int processed = 0;

while (iterator.hasNext() && processed < 500) {
    invoiceService.process(iterator.next());
    processed++;
}
```

Ở ví dụ này, tối đa 500 đơn hàng được xử lý. Nếu cần tiếp tục từ vị trí dừng ở một request khác, cần lưu token trang cùng vị trí trong trang; `Iterator` thông thường không cung cấp API chuẩn để xuất và khôi phục trạng thái cursor.

## 5. Lazy loading và số lần gọi API

Với page size bằng 3 và dữ liệu có 7 phần tử, trình tự tải trang dự kiến như sau:

```text
Tạo PagedIterable
    |
    v
Tạo Iterator -------------------------- (chưa gọi API)
    |
    v
hasNext() -> fetch trang 1: [A, B, C]
    |
    +--> next() trả A
    +--> next() trả B
    +--> next() trả C
    |
    v
hasNext() -> fetch trang 2: [D, E, F]
    |
    +--> next() trả D, E, F
    |
    v
hasNext() -> fetch trang 3: [G], nextToken = null
    |
    +--> next() trả G
    |
    v
hasNext() -> false
```

Iterator không tải trước tất cả trang. Bộ nhớ giữ danh sách của trang hiện tại và một phần tử đang chuẩn bị, thay vì giữ toàn bộ kết quả. Với page size `p`, phần dữ liệu phần tử mà iterator giữ thường là `O(p)`, ngoài bộ nhớ dùng để theo dõi token đã gặp.

Tải lười có một hệ quả quan trọng: lỗi API có thể xảy ra khi client gọi `hasNext()` hoặc `next()`, không phải lúc tạo `PagedIterable`. Vì vậy, code tiêu thụ phải xử lý lỗi ở vị trí thực sự kích hoạt request.

## 6. Trang rỗng, trang cuối và token lặp

Không nên suy ra trang cuối chỉ từ `items.isEmpty()`. Có API trả trang rỗng nhưng vẫn có token tiếp theo; có API có thể trả trang cuối chứa dữ liệu. Dấu hiệu kết thúc nên dựa trên hợp đồng response, ví dụ `nextPageToken == null`.

| Response | Cách iterator xử lý |
| --- | --- |
| Có phần tử, có token tiếp theo | Trả hết phần tử rồi tải trang kế tiếp |
| Có phần tử, token tiếp theo null | Trả hết phần tử rồi kết thúc |
| Trang rỗng, có token tiếp theo | Bỏ qua trang rỗng và tải trang kế tiếp |
| Trang rỗng, token tiếp theo null | Kết thúc |
| Token tiếp theo lặp lại | Báo lỗi giao thức để tránh tải lặp vô hạn |

Token lặp có thể khiến iterator tải lại cùng một trang mãi mãi. Implementation minh họa giữ `seenTokens` để phát hiện token đã được sử dụng trước đó. Cách này cần bộ nhớ `O(q)` với `q` là số trang đã đi qua. Nếu nguồn có số trang cực lớn, có thể dùng chính sách phát hiện chu kỳ khác hoặc giới hạn số trang, nhưng không nên bỏ qua khả năng token lặp mà không có biện pháp bảo vệ.

Kiểm tra token lặp không ngăn được server trả vô hạn trang rỗng với các token mới liên tục. Trong môi trường thực tế, nên có thêm giới hạn số trang liên tiếp không có phần tử, deadline hoặc quota tổng số request để một response lỗi không làm `hasNext()` chạy mãi.

Trong thực tế, một số API dùng `nextPageUrl` hoặc trường `hasMore` thay vì token. Hãy chuẩn hóa response trong adapter để iterator có một quy tắc kết thúc duy nhất, đồng thời giữ nguyên cursor do server cấp.

## 7. Xử lý lỗi mạng và retry

`Iterator` không khai báo checked exception cho `hasNext()` hoặc `next()`. Nếu `PageSource.fetch()` ném `IOException`, adapter có thể bọc thành `UncheckedIOException` như ví dụ. Ứng dụng có thể bắt lỗi này ở vòng lặp tiêu thụ và quyết định dừng, ghi log hoặc retry.

Retry cần chú ý tính idempotent của request và ý nghĩa token:

- Nếu request trang thất bại trước khi nhận response, có thể thử lại cùng token nếu API cho phép.
- Chỉ cập nhật `requestToken` sau khi nhận response hợp lệ.
- Không tăng số trang hoặc tự tạo token mới khi request thất bại.
- Nếu server token có thời hạn, retry sau thời gian dài có thể không còn hợp lệ; cần khởi động lại lượt duyệt hoặc dùng checkpoint do API hỗ trợ.
- Nếu xử lý phần tử thất bại sau khi `next()` đã trả về, iterator không tự phát lại phần tử đó. Cơ chế retry xử lý nghiệp vụ phải được thiết kế riêng.

Không nên retry vô hạn trong `hasNext()`: client có thể bị treo mà không biết nguồn đang lỗi. Hãy có giới hạn lần thử, backoff và deadline ở tầng gọi API. Nếu retry thất bại, ném ngoại lệ để client biết lượt duyệt không thể tiếp tục.

## 8. Dữ liệu thay đổi giữa các trang

Phân trang không tự bảo đảm snapshot nhất quán. Nếu dữ liệu thay đổi trong lúc client tải nhiều trang, có thể xuất hiện bản ghi trùng hoặc bị bỏ qua. Ví dụ, API sắp xếp theo thời gian tạo giảm dần và dùng offset. Sau khi tải trang đầu, một bản ghi mới được chèn ở đầu danh sách; các vị trí phía sau dịch chuyển. Request trang hai có thể trả lại bản ghi đã thấy hoặc bỏ qua một bản ghi chưa đọc.

Các chiến lược giảm rủi ro:

- Dùng keyset pagination với khóa sắp xếp ổn định và duy nhất, ví dụ `(createdAt, id)` thay vì chỉ `createdAt`.
- Dùng snapshot/version token hoặc transaction snapshot nếu backend hỗ trợ.
- Giữ một watermark cho thời điểm bắt đầu và chỉ đọc dữ liệu nằm trong phạm vi đó.
- Nếu nghiệp vụ cho phép, khử trùng lặp bằng ID khi xử lý; lưu ý việc này tốn bộ nhớ và không khôi phục bản ghi bị bỏ qua.
- Định nghĩa rõ semantics: lượt duyệt phản ánh dữ liệu tại thời điểm bắt đầu, dữ liệu tại từng request, hay dữ liệu mới nhất có thể quan sát.

Iterator phân trang chỉ chuyển trang thành phần tử. Nó không tự tạo ra tính nhất quán giao dịch cho API nguồn.

## 9. Page size, giới hạn và hiệu năng

Kích thước trang ảnh hưởng số lần gọi mạng, bộ nhớ và độ trễ:

| Page size | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Nhỏ | Ít dữ liệu mỗi response, giảm bộ nhớ tạm | Nhiều request và overhead mạng |
| Lớn | Ít request hơn, tận dụng kết nối tốt hơn | Tốn bộ nhớ, response lâu hơn và có thể vượt giới hạn server |
| Vừa phải | Cân bằng giữa request và bộ nhớ | Cần đo theo payload và SLA thực tế |

Page size phải dương và không vượt giới hạn server. API có thể trả ít phần tử hơn yêu cầu vì giới hạn nội bộ, lọc hoặc phân vùng. Không nên giả định một trang luôn có đúng `pageSize` phần tử.

Nếu client chỉ cần tối đa `n` phần tử, có thể dừng vòng lặp sau `n` phần tử hoặc dùng `Stream.limit(n)` trên stream tạo từ `Iterable`. Khi dừng sớm, trang hiện tại có thể chưa dùng hết và các trang sau chưa được tải. Tuy nhiên, nếu nguồn cần đóng hoặc hủy request, `Iterable`/`Iterator` cơ bản không có `close()` chuẩn; hãy cung cấp API quản lý vòng đời riêng khi cần.

## 10. Chuyển Iterable thành Stream

Có thể tạo stream tuần tự từ `PagedIterable`:

```java
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.stream.Stream;
import java.util.stream.StreamSupport;

Stream<Order> orderStream = StreamSupport.stream(
    Spliterators.spliteratorUnknownSize(
        orders.iterator(),
        Spliterator.ORDERED
    ),
    false
);

orderStream.limit(500).forEach(invoiceService::process);
```

`spliteratorUnknownSize` phù hợp khi không biết trước tổng số phần tử. Đặc tính `ORDERED` chỉ nên khai báo nếu API bảo đảm thứ tự giữa các trang và trong từng trang. Không khai báo `SIZED` nếu không biết chính xác tổng số bản ghi. Để giữ thứ tự ổn định, backend cần có quy tắc sort rõ ràng và tie-breaker duy nhất.

Stream ở ví dụ là lazy: request trang đầu chỉ phát sinh khi terminal operation bắt đầu tiêu thụ. `limit(500)` dừng sau tối đa 500 phần tử được phát ra. Lưu ý `StreamSupport.stream(...)` không tự đóng iterator hoặc nguồn phân trang khi stream được đóng. Nếu nguồn giữ tài nguyên, hãy gắn `onClose(...)` để gọi thao tác đóng của nguồn, hoặc quản lý nguồn bằng một abstraction `AutoCloseable` bên ngoài vòng đời stream.

Ví dụ khi adapter nguồn có phương thức `close()`:

```java
try (Stream<Order> orderStream = StreamSupport.stream(
        Spliterators.spliteratorUnknownSize(
            orders.iterator(),
            Spliterator.ORDERED
        ),
        false
    ).onClose(() -> {
        try {
            pagedOrderSource.close();
        } catch (Exception exception) {
            throw new IllegalStateException("Cannot close page source", exception);
        }
    })) {
    orderStream.limit(500).forEach(invoiceService::process);
}
```

`pagedOrderSource` cần triển khai `AutoCloseable` hoặc cung cấp phương thức `close()` có thể ném ngoại lệ như `AutoCloseable.close()`. Handler `onClose` chuyển lỗi đóng checked thành unchecked để phù hợp với `Runnable`. Nếu mỗi lần `fetch()` tự mở và đóng response trong phạm vi request, có thể không cần giữ tài nguyên xuyên suốt iterator.

Không nên bật parallel stream một cách tùy tiện cho iterator phân trang. `spliteratorUnknownSize` có thể gom các phần tử thành batch để chia cho worker, nhưng dữ liệu vẫn phải được đọc tuần tự qua iterator; việc chia batch không làm các request trang chạy song song. Nó còn có thể đọc trước và giữ batch trong bộ nhớ. Nếu cần tải trang song song, API và adapter phải hỗ trợ phân vùng hoặc token độc lập, đồng thời định nghĩa rõ cách ghép thứ tự và xử lý lỗi.

## 11. Kiểm thử PagedIterable

Các kiểm thử nên xác nhận lazy loading, nhiều trang, trang rỗng, trang cuối, token lặp và hành vi `next()` sau khi hết. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class PagedIterableTest {
    @Test
    void doesNotFetchUntilIterationBegins() {
        AtomicInteger calls = new AtomicInteger();
        PagedIterable.PageSource<String> source = (token, size) -> {
            calls.incrementAndGet();
            return new PagedIterable.Page<>(Arrays.asList("A"), null);
        };

        PagedIterable<String> values = new PagedIterable<>(source, 2);
        assertEquals(0, calls.get());

        Iterator<String> iterator = values.iterator();
        assertEquals(0, calls.get());
        assertTrue(iterator.hasNext());
        assertEquals(1, calls.get());
    }

    @Test
    void traversesSeveralPagesInOrder() {
        PagedIterable.PageSource<String> source = (token, size) -> {
            if (token == null) {
                return new PagedIterable.Page<>(Arrays.asList("A", "B"), "p2");
            }
            if (token.equals("p2")) {
                return new PagedIterable.Page<>(Arrays.asList("C"), null);
            }
            throw new AssertionError("Unexpected token: " + token);
        };

        PagedIterable<String> values = new PagedIterable<>(source, 2);
        List<String> actual = new ArrayList<>();
        for (String value : values) {
            actual.add(value);
        }

        assertEquals(Arrays.asList("A", "B", "C"), actual);
    }

    @Test
    void skipsEmptyPageWhenAnotherTokenExists() {
        PagedIterable.PageSource<String> source = (token, size) -> {
            if (token == null) {
                return new PagedIterable.Page<>(Collections.emptyList(), "p2");
            }
            return new PagedIterable.Page<>(Arrays.asList("X"), null);
        };

        PagedIterable<String> values = new PagedIterable<>(source, 2);
        assertEquals(Arrays.asList("X"), toList(values));
    }

    @Test
    void detectsRepeatedPageToken() {
        PagedIterable.PageSource<String> source = (token, size) ->
            new PagedIterable.Page<>(Collections.emptyList(), "same-token");

        PagedIterable<String> values = new PagedIterable<>(source, 2);
        assertThrows(IllegalStateException.class,
            () -> values.iterator().hasNext());
    }

    @Test
    void nextAfterLastPageThrowsNoSuchElementException() {
        PagedIterable.PageSource<String> source = (token, size) ->
            new PagedIterable.Page<>(Arrays.asList("only"), null);
        Iterator<String> iterator = new PagedIterable<>(source, 2).iterator();

        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    private static <T> List<T> toList(Iterable<T> source) {
        List<T> result = new ArrayList<>();
        for (T item : source) {
            result.add(item);
        }
        return result;
    }
}
```

Trong test trên, `Collections.emptyList()` tương thích Java 8. Các test về token giả định token là chuỗi ổn định và có thể so sánh bằng `equals()`.

## 12. Những lỗi thường gặp

- Tải tất cả trang ngay trong constructor, làm mất lợi ích lazy loading.
- Coi trang rỗng luôn là trang cuối dù response vẫn có token tiếp theo.
- Bỏ qua token do server trả về và tự tăng số trang khi API dùng cursor opaque.
- Cập nhật token trước khi request thành công, khiến retry tiếp tục từ vị trí sai.
- Dùng `null` làm dấu hiệu chưa chuẩn bị phần tử trong khi API cho phép phần tử null.
- Không xử lý token lặp, dẫn tới request vô hạn.
- Giả định mỗi response luôn có đúng số phần tử bằng page size.
- Giả định dữ liệu giữa các trang là snapshot nhất quán khi backend vẫn nhận cập nhật.
- Retry vô hạn khi API lỗi hoặc token đã hết hạn.
- Dừng sớm nhưng quên hủy request hoặc đóng nguồn có tài nguyên.
- Khai báo `Spliterator.SIZED` hoặc `ORDERED` khi API không bảo đảm các đặc tính đó.
- Chuyển sang parallel stream dù nguồn phân trang không hỗ trợ chia công việc.

## Kết luận

Một nguồn phân trang có thể được chuyển thành `Iterable<T>` bằng cách giữ token trang, danh sách phần tử hiện tại và cursor trong iterator. `hasNext()` tải trang theo nhu cầu, bỏ qua trang rỗng còn token và báo hết khi response không còn token tiếp theo. Adapter cần xử lý token lặp, lỗi mạng, giới hạn page size, dữ liệu thay đổi giữa các trang và vòng đời tài nguyên. Khi hợp đồng được xác định rõ, mã nghiệp vụ có thể duyệt dữ liệu API theo từng phần tử bằng `for-each` mà không phụ thuộc vào chi tiết phân trang.
