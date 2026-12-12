# Iterator và Spliterator: phạm vi phân tách phục vụ xử lý song song

Trong mẫu thiết kế Iterator, đối tượng duyệt cung cấp một cách truy cập tuần tự mà không để mã khách hàng phụ thuộc vào cấu trúc lưu trữ bên trong. Với Java, `Iterator` đáp ứng tốt việc lấy từng phần tử theo thứ tự. Khi cần chia một nguồn dữ liệu thành các phần độc lập để xử lý song song, API `Spliterator` bổ sung khả năng phân tách cùng thông tin mô tả nguồn dữ liệu.

Bài học này thuộc phạm vi `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`: áp dụng Iterator để duyệt tuần tự, đồng thời hiểu cách `Iterable`, `Iterator`, `ListIterator` và `Spliterator` hỗ trợ các kiểu duyệt khác nhau. Trọng tâm ở đây là xác định phần dữ liệu mà mỗi bộ duyệt phụ trách, cách chia phần đó, và các điều kiện để việc duyệt song song vẫn đúng.

Sau bài học, người học có thể:

- Phân biệt mục đích của `Iterator` và `Spliterator`.
- Giải thích ý nghĩa của `trySplit()`, `estimateSize()` và các characteristic.
- Viết một `Spliterator` có thể chia một miền số thành các đoạn không chồng lấn.
- Chọn cách duyệt phù hợp với nguồn dữ liệu và đánh giá các rủi ro khi collection bị thay đổi trong lúc duyệt.

## 1. Từ duyệt tuần tự đến phân tách dữ liệu

Một `Iterator<T>` thường cung cấp hai thao tác cốt lõi:

- `hasNext()` cho biết còn phần tử để đọc hay không.
- `next()` trả về phần tử kế tiếp và tiến trạng thái duyệt.

Mã sử dụng không cần biết phần tử nằm trong mảng, danh sách liên kết hay một cấu trúc tùy chỉnh. Nó chỉ cần làm việc với hợp đồng duyệt. Đây chính là lợi ích của mẫu Iterator: tách thuật toán duyệt khỏi cách tổ chức dữ liệu.

Tuy nhiên, một iterator đơn lẻ biểu diễn một luồng duyệt tuần tự. Nếu muốn chia công việc cho nhiều tác vụ, hệ thống cần biết cách tách nguồn thành những vùng dữ liệu riêng. `Spliterator<T>` (splittable iterator) được bổ sung từ Java 8 để đáp ứng nhu cầu đó. Nó vừa duyệt phần tử, vừa có thể tách phần còn lại thành một spliterator khác.

| Khía cạnh | `Iterator<T>` | `Spliterator<T>` |
|---|---|---|
| Mục đích chính | Duyệt tuần tự | Duyệt và phân tách nguồn |
| Đọc phần tử | `hasNext()`, `next()` | `tryAdvance()`, `forEachRemaining()` |
| Chia dữ liệu | Không có thao tác chia chuẩn | `trySplit()` |
| Kích thước | Không cung cấp | `estimateSize()`, characteristic `SIZED` |
| Xử lý song song | Phải tự tổ chức việc chia và đồng bộ | Là cơ chế nền cho parallel stream |
| Thay đổi phần tử | Một số iterator hỗ trợ `remove()`; `ListIterator` còn có `add()`, `set()` | Không cung cấp thao tác sửa nguồn |

`Iterable<T>` cung cấp `iterator()` và từ Java 8 còn có `spliterator()`. Các collection chuẩn thường cung cấp spliterator phù hợp với cấu trúc lưu trữ của chúng. Vì vậy, khi dùng `list.parallelStream()`, ứng dụng thường không cần tự viết spliterator.

## 2. Hợp đồng phân tách của Spliterator

Các phương thức quan trọng nhất của `Spliterator<T>` là:

- `boolean tryAdvance(Consumer<? super T> action)`: xử lý tối đa một phần tử tiếp theo. Trả về `true` nếu đã xử lý một phần tử, `false` nếu phần duyệt đã hết.
- `void forEachRemaining(Consumer<? super T> action)`: xử lý tất cả phần tử còn lại.
- `Spliterator<T> trySplit()`: thử tách phần dữ liệu còn lại thành hai vùng không chồng lấn. Trả về spliterator mới cho một vùng, hoặc `null` nếu không thể tách thêm.
- `long estimateSize()`: ước lượng số phần tử còn lại. Nếu có characteristic `SIZED` và nguồn không bị can thiệp làm thay đổi kích thước, giá trị này là chính xác.
- `int characteristics()`: trả về tập cờ mô tả thứ tự, kích thước và các thuộc tính của nguồn.

Với nguồn có thứ tự (`ORDERED`), spliterator được trả về bởi `trySplit()` bao phủ phần tử đứng trước phần mà spliterator hiện tại tiếp tục quản lý. Ví dụ, một spliterator quản lý đoạn `[0, 8)` có thể tách thành:

- Spliterator mới quản lý đoạn `[0, 4)`.
- Spliterator ban đầu tiếp tục quản lý đoạn `[4, 8)`.

Hai đoạn rời nhau, hợp của chúng bằng đoạn ban đầu và thứ tự phần tử được giữ nguyên nếu nguồn có thứ tự. Hợp đồng không yêu cầu mọi lần tách đều chia đôi chính xác. Một nguồn có thể chia theo kích thước gần bằng nhau, theo các nút của cây, theo phân vùng hoặc theo một chiến lược khác. Nếu không còn cách tách hữu ích, `trySplit()` trả về `null`.

Một lần tách tốt thường tạo ra các phần có khối lượng công việc tương đối cân bằng với chi phí tách thấp. Mảng và miền chỉ số thường chia nhanh bằng cách tính điểm giữa. Danh sách liên kết có thể tốn nhiều công sức để tìm điểm chia, nên việc có `trySplit()` không tự động đồng nghĩa với khả năng song song hiệu quả.

## 3. Các characteristic cần khai báo chính xác

Characteristic là lời mô tả về nguồn dữ liệu mà stream và các thuật toán duyệt có thể dùng để tối ưu. Chỉ khai báo cờ khi hợp đồng của nguồn thực sự bảo đảm điều đó.

| Characteristic | Ý nghĩa và hệ quả |
|---|---|
| `ORDERED` | Phần tử có encounter order xác định. Với nguồn có thứ tự, phần được tách ra đứng trước phần còn lại. |
| `DISTINCT` | Không có hai phần tử trùng nhau theo định nghĩa bằng nhau của nguồn. |
| `SORTED` | Encounter order tuân theo thứ tự sắp xếp; `getComparator()` mô tả comparator, hoặc trả về `null` cho thứ tự tự nhiên. |
| `SIZED` | Kích thước còn lại có thể biết chính xác bằng `estimateSize()`, miễn là không có can thiệp làm thay đổi nguồn. |
| `SUBSIZED` | Các spliterator được tạo từ những lần `trySplit()` tiếp theo cũng có `SIZED` và `SUBSIZED`. |
| `NONNULL` | Nguồn bảo đảm không trả về phần tử `null`. |
| `IMMUTABLE` | Cấu trúc nguồn không thể bị thay đổi trong lúc duyệt. |
| `CONCURRENT` | Nguồn cho phép cập nhật đồng thời theo hợp đồng của chính nguồn mà không cần khóa ngoài để bảo vệ thao tác duyệt. |

Hai cờ `SIZED` và `SUBSIZED` đặc biệt hữu ích khi chia việc. Nếu mỗi phần đều biết chính xác số phần tử của mình, framework có thêm thông tin để lập kế hoạch và kết hợp kết quả. Không nên khai báo `SUBSIZED` chỉ vì spliterator ban đầu có `SIZED`; mọi phần được tách ra cũng phải thỏa điều kiện đó.

`ORDERED` mô tả thứ tự gặp phần tử, không có nghĩa các tác vụ song song sẽ chạy theo thứ tự đó. Với parallel stream, `forEach()` có thể thực thi hành động theo thứ tự bất kỳ. Nếu kết quả cần được phát ra theo encounter order, có thể dùng `forEachOrdered()`, nhưng yêu cầu giữ thứ tự có thể làm giảm mức độ song song.

`CONCURRENT` và `IMMUTABLE` cũng không thể hoán đổi cho nhau. Một nguồn bất biến không thay đổi cấu trúc trong lúc duyệt. Một nguồn concurrent có thể cho phép cập nhật đồng thời và định nghĩa cách traversal quan sát những cập nhật đó. Cờ này không khẳng định các đối tượng phần tử bên trong đều thread-safe.

## 4. Ví dụ: Spliterator cho một miền số nguyên

Miền số nguyên từ `from` đến `toExclusive` là nguồn dễ chia: mỗi phần tử được xác định bởi chỉ số, không cần dò qua các phần tử trước đó. Ví dụ sau triển khai `Spliterator<Integer>` cho miền không âm. Mỗi lần chia, spliterator mới nhận nửa đầu của đoạn còn lại; đối tượng hiện tại giữ nửa sau.

```java
import java.util.Objects;
import java.util.Spliterator;
import java.util.function.Consumer;
import java.util.stream.StreamSupport;

public final class RangeParallelSum {
    static final class IntRangeSpliterator
            implements Spliterator<Integer> {
        private int current;
        private final int fence;

        IntRangeSpliterator(int from, int toExclusive) {
            if (from < 0 || toExclusive < from) {
                throw new IllegalArgumentException("Invalid range");
            }
            this.current = from;
            this.fence = toExclusive;
        }

        @Override
        public boolean tryAdvance(Consumer<? super Integer> action) {
            Objects.requireNonNull(action);
            if (current >= fence) {
                return false;
            }

            int value = current++;
            action.accept(value);
            return true;
        }

        @Override
        public Spliterator<Integer> trySplit() {
            int remaining = fence - current;
            if (remaining < 2) {
                return null;
            }

            int middle = current + remaining / 2;
            IntRangeSpliterator prefix =
                    new IntRangeSpliterator(current, middle);
            current = middle;
            return prefix;
        }

        @Override
        public long estimateSize() {
            return (long) fence - current;
        }

        @Override
        public int characteristics() {
            return Spliterator.ORDERED
                    | Spliterator.SIZED
                    | Spliterator.SUBSIZED
                    | Spliterator.NONNULL
                    | Spliterator.IMMUTABLE;
        }
    }

    public static void main(String[] args) {
        long sum = StreamSupport
                .stream(new IntRangeSpliterator(0, 1_000_000), true)
                .mapToLong(Integer::longValue)
                .sum();

        System.out.println(sum); // 499999500000
    }
}
```

Các quyết định trong ví dụ có ý nghĩa cụ thể:

1. Constructor chỉ chấp nhận miền không âm và có điểm cuối không nhỏ hơn điểm đầu. Điều này cũng giúp phép tính `fence - current` không bị tràn số trong phạm vi lớp này.
2. `tryAdvance()` tăng `current` đúng một lần sau khi chuyển phần tử cho action. Khi `current == fence`, không còn phần tử.
3. `trySplit()` trả về `null` khi còn ít hơn hai phần tử. Nếu có thể chia, nó tạo đoạn đầu `[current, middle)` rồi cập nhật `current` để đối tượng cũ quản lý `[middle, fence)`.
4. `estimateSize()` luôn trả về chính xác số phần tử còn lại. Mọi phần được tạo ra đều dùng cùng quy tắc này, vì thế `SIZED` và `SUBSIZED` là hợp lệ.
5. `NONNULL` hợp lệ vì mỗi phần tử là một giá trị `int` được boxing thành `Integer`. `IMMUTABLE` hợp lệ vì miền số không phụ thuộc vào collection có thể bị sửa trong lúc duyệt.

Tham số `true` trong `StreamSupport.stream(..., true)` yêu cầu tạo parallel stream. Framework có thể gọi `trySplit()` nhiều lần để tạo các phần công việc. Kết quả `sum()` được kết hợp từ các phần đó. Parallel stream không bảo đảm luôn chạy nhanh hơn: với dữ liệu nhỏ, chi phí chia việc và kết hợp kết quả có thể lớn hơn lợi ích xử lý đồng thời.

## 5. Dùng Spliterator với collection và parallel stream

Với collection có sẵn, ưu tiên spliterator do collection cung cấp vì nó hiểu cấu trúc dữ liệu. Ví dụ:

```java
import java.util.Arrays;
import java.util.List;

public class ParallelExample {
    public static void main(String[] args) {
        List<Integer> values = Arrays.asList(1, 2, 3, 4, 5, 6);

        long total = values.parallelStream()
                .mapToLong(Integer::longValue)
                .sum();

        System.out.println(total); // 21
    }
}
```

Đối với một collection lớn, framework có thể chia vùng dữ liệu dựa trên spliterator của collection. Một số điểm cần nhớ khi viết pipeline:

- Các hàm truyền vào `map`, `filter`, `reduce` nên không can thiệp vào nguồn và nên tránh trạng thái dùng chung có thể bị nhiều luồng cập nhật đồng thời.
- Phép kết hợp trong `reduce` phải có tính kết hợp để kết quả không phụ thuộc cách chia nhóm. Nếu cần thu thập kết quả, dùng các collector phù hợp thay vì tự cập nhật một collection dùng chung.
- `forEach()` không bảo đảm thứ tự trong parallel stream. Dùng `forEachOrdered()` khi thứ tự đầu ra là yêu cầu nghiệp vụ.
- Chọn xử lý song song khi công việc đủ lớn và chi phí tính toán đủ đáng kể. Cần đo trên dữ liệu và môi trường thực tế.

## 6. Thay đổi collection trong lúc duyệt

Khả năng phân tách không tự tạo ra tính an toàn khi collection bị thay đổi. Cần phân biệt ba tình huống:

**Nguồn không cho phép cập nhật đồng thời.** Với các collection thông thường như `ArrayList`, iterator và spliterator thường có cơ chế fail-fast để phát hiện một số thay đổi cấu trúc ngoài quy trình duyệt. Ứng dụng có thể gặp `ConcurrentModificationException`, nhưng đây là cơ chế phát hiện lỗi với tính chất best-effort, không phải khóa đồng bộ và không phải bảo đảm phát hiện mọi cuộc đua dữ liệu. Không dựa vào exception này để bảo vệ tính đúng đắn.

**Nguồn cho phép cập nhật đồng thời.** Ví dụ, các iterator và spliterator của `ConcurrentHashMap` có tính weakly consistent và spliterator khai báo `CONCURRENT`. Việc duyệt không yêu cầu khóa ngoài theo hợp đồng của collection và không phát sinh fail-fast chỉ vì có cập nhật đồng thời. Kết quả duyệt có thể quan sát một số cập nhật xảy ra trong quá trình duyệt; nó không phải snapshot nhất quán tại một thời điểm duy nhất.

**Pipeline tự sửa nguồn đang được duyệt.** Tránh thêm, xóa hoặc thay đổi cấu trúc nguồn ngay trong các thao tác của stream. Với nguồn không có hợp đồng `CONCURRENT`, việc đó vi phạm yêu cầu non-interference của stream và có thể tạo kết quả sai hoặc lỗi khi chạy. Ngay cả khi nguồn là concurrent, chỉ dựa vào hành vi được tài liệu của collection bảo đảm. `CONCURRENT` cũng không làm cho trường dữ liệu mutable bên trong từng phần tử tự động an toàn giữa nhiều luồng.

Nếu cần sửa collection theo điều kiện, hãy cân nhắc thao tác riêng như `removeIf()`, tạo collection kết quả mới, hoặc dùng iterator có hỗ trợ `remove()` trong một vòng duyệt tuần tự. Với `ListIterator`, có thể dùng `add()`, `set()` và `remove()` theo hợp đồng của nó. `Spliterator` tập trung vào traversal và splitting, không cung cấp API cập nhật phần tử.

## 7. Chọn Iterator hay Spliterator?

Chọn `Iterator` khi thuật toán cần kiểm soát tuần tự từng bước, cần dừng sớm theo trạng thái, hoặc cần xóa phần tử qua `Iterator.remove()` nếu implementation hỗ trợ. Chọn `ListIterator` khi cần duyệt hai chiều hoặc cập nhật vị trí hiện tại theo hợp đồng của danh sách.

Chọn `Spliterator` khi xây dựng nguồn cho Stream API, cần chia dữ liệu cho parallel stream, hoặc cần mô tả chính xác thứ tự, kích thước và đặc tính của nguồn. Với collection chuẩn, dùng spliterator có sẵn. Chỉ tự cài đặt khi nguồn là cấu trúc tùy chỉnh hoặc chiến lược phân tách mặc định không phù hợp.

Khi thiết kế spliterator tùy chỉnh, hãy trả lời các câu hỏi sau:

1. Mỗi phần tử thuộc chính xác một phần được tách hay có thể bị bỏ sót/lặp lại?
2. Nếu nguồn có thứ tự, các phần được tách có giữ encounter order không?
3. `trySplit()` có tạo được các phần đủ cân bằng với chi phí hợp lý không?
4. `estimateSize()` có phản ánh đúng số phần tử còn lại không?
5. Mỗi characteristic được khai báo có luôn đúng với nguồn trong suốt thời gian duyệt không?
6. Nguồn có thể bị thay đổi trong lúc duyệt không, và hợp đồng xử lý thay đổi là gì?

## 8. Kiểm thử các trường hợp biên

Một spliterator cần được kiểm thử cả khi duyệt tuần tự lẫn khi phân tách. Bộ kiểm thử nên bao gồm:

| Trường hợp | Điều cần xác minh |
|---|---|
| Miền rỗng | `tryAdvance()` trả `false`, `estimateSize()` bằng 0 và `trySplit()` trả `null`. |
| Một phần tử | Đọc được đúng một lần; không thể chia thành hai phần không rỗng. |
| Hai phần tử | Có thể chia thành hai phần; mỗi phần chứa đúng một phần tử. |
| Số phần tử lẻ | Hai phần có kích thước gần nhau; không mất phần tử ở điểm giữa. |
| Chia nhiều lần | Các phần cuối cùng không chồng lấn và hợp lại bằng toàn bộ nguồn. |
| Duyệt sau khi chia | Mỗi phần có thể được duyệt độc lập; thứ tự tổng thể được khôi phục đúng với nguồn `ORDERED`. |
| Kích thước | `estimateSize()` giảm đúng sau `tryAdvance()`; các phần con thỏa `SIZED` và `SUBSIZED` nếu đã khai báo. |
| Hết dữ liệu | Nhiều lần gọi `tryAdvance()` sau khi hết đều trả `false`. |
| Action không hợp lệ | `tryAdvance(null)` ném `NullPointerException` theo hợp đồng. |
| Cập nhật nguồn | Hành vi khớp với characteristic và hợp đồng của nguồn; không giả định mọi spliterator đều fail-fast hoặc đều concurrent. |

Một phép kiểm tra quan trọng là so sánh kết quả duyệt toàn bộ nguồn theo cách tuần tự với kết quả thu được sau khi chia đệ quy các phần. Với nguồn có thứ tự, nối các phần theo thứ tự prefix rồi remainder phải tái tạo đúng dãy ban đầu. Với phép tổng hợp, so sánh kết quả tuần tự và song song trên nhiều kích thước đầu vào, bao gồm rỗng, một phần tử và số lượng lẻ.

Khi kiểm thử `SUBSIZED`, đừng chỉ kiểm tra spliterator gốc. Hãy tiếp tục gọi `trySplit()` trên các phần con và xác minh mọi phần sinh ra vẫn có kích thước chính xác. Khi kiểm thử characteristic, xác minh cả hành vi thực tế của nguồn; khai báo sai có thể khiến framework tối ưu dựa trên giả định không đúng.

## Kết luận

`Iterator` biểu diễn cách duyệt tuần tự và che giấu cấu trúc lưu trữ. `Spliterator` mở rộng ý tưởng đó bằng khả năng phân tách nguồn, ước lượng kích thước và công bố characteristic để Stream API lập kế hoạch xử lý song song. Chất lượng của việc chia dữ liệu và tính chính xác của hợp đồng nguồn quyết định hiệu quả cũng như độ đúng của quá trình duyệt. Trước khi bật parallel stream, hãy xác minh nguồn có thể chia tốt, pipeline không can thiệp vào nguồn, và các characteristic được khai báo đúng với hành vi thực tế.

