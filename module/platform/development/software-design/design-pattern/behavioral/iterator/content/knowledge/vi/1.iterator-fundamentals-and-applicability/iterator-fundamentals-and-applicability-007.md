# Chi phí tạo đối tượng, quản lý trạng thái và mở rộng giao diện

Mẫu Iterator tách thao tác duyệt khỏi cấu trúc lưu trữ của tập hợp. Mã sử dụng chỉ cần yêu cầu phần tử kế tiếp, vì vậy có thể duyệt tuần tự một danh sách, cây, luồng dữ liệu hoặc nguồn dữ liệu tùy biến mà không phải biết cách các phần tử được tổ chức bên trong. Sự tách biệt này có giá trị về thiết kế, nhưng cũng tạo ra những quyết định kỹ thuật: mỗi lượt duyệt cần trạng thái ở đâu, iterator tốn bao nhiêu tài nguyên, và giao diện nên cung cấp những khả năng nào.

Bài học này tập trung vào ba quyết định đó trong Java. Ta sẽ xem xét chi phí tạo iterator, cách giữ trạng thái độc lập giữa các lượt duyệt, sự khác nhau giữa **Iterator**, **Iterable** và **ListIterator**, cùng ảnh hưởng của việc thay đổi collection trong khi đang duyệt.

## 1. Iterator thêm một đối tượng điều khiển cho mỗi lượt duyệt

Một collection thường đóng vai trò nguồn dữ liệu. Khi client gọi **iterator()**, nguồn dữ liệu trả về một đối tượng iterator đại diện cho một lượt duyệt cụ thể. Iterator giữ vị trí hiện tại và cung cấp các thao tác để kiểm tra hoặc lấy phần tử tiếp theo.

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu<br/>Iterable&lt;T&gt;"] -->|"iterator()"| B["Iterator thứ nhất<br/>cursor = 0"]
    A -->|"iterator()"| C["Iterator thứ hai<br/>cursor = 0"]
    B -->|"hasNext() / next()"| D["Các phần tử"]
    C -->|"hasNext() / next()"| D
~~~

Hai iterator có thể cùng tham chiếu một nguồn dữ liệu nhưng giữ hai vị trí duyệt khác nhau. Đây là lý do trạng thái duyệt thường thuộc về iterator, thay vì được đặt thành một con trỏ duy nhất bên trong collection.

Trong Java:

- **Iterable<T>** mô tả một nguồn có thể cung cấp iterator thông qua **iterator()**.
- **Iterator<T>** mô tả một lượt duyệt, chủ yếu bằng **hasNext()** và **next()**.
- **ListIterator<T>** mở rộng **Iterator<T>** cho danh sách, bổ sung khả năng đi lùi và một số thao tác chỉnh sửa.

Vòng lặp **for-each** trên một đối tượng **Iterable** sử dụng iterator ở phía dưới. Vì vậy, mỗi lần bắt đầu một vòng **for-each** trên một collection thông thường sẽ bắt đầu một lượt duyệt mới. Mảng Java là trường hợp riêng: cú pháp **for-each** trên mảng được biên dịch thành cách truy cập theo chỉ số, vì mảng không triển khai **Iterable**.

## 2. Chi phí tạo đối tượng và chi phí duyệt

### 2.1. Một iterator thường nhỏ, nhưng không miễn phí

Với nhiều collection trong thư viện Java, tạo iterator có chi phí thời gian và bộ nhớ phụ trợ hằng số. Đối tượng iterator thường giữ một số trạng thái như:

- Tham chiếu đến nguồn dữ liệu hoặc nút hiện tại.
- Vị trí phần tử kế tiếp cần trả về.
- Phần tử vừa trả về, nếu hỗ trợ **remove()** hoặc **set()**.
- Thông tin kiểm tra thay đổi cấu trúc, nếu implementation có cơ chế fail-fast.

Ví dụ, iterator của **ArrayList** cần biết chỉ số tiếp theo. Iterator của danh sách liên kết cần giữ tham chiếu đến nút tiếp theo. Iterator của một nguồn dữ liệu lười có thể giữ trạng thái để tính phần tử tiếp theo khi client yêu cầu.

Chi phí thực tế phụ thuộc implementation. Không nên suy ra rằng mọi lời gọi **iterator()** đều chỉ cấp phát một đối tượng nhỏ hoặc luôn chạy trong O(1). Một iterator tùy biến có thể sao chép dữ liệu, mở tài nguyên hoặc chuẩn bị một snapshot; những việc đó có thể tốn O(n) thời gian và bộ nhớ.

### 2.2. So sánh một số implementation phổ biến

Các đặc tính dưới đây mô tả cách triển khai thường gặp trong Java Collections Framework; chúng không phải cam kết về độ phức tạp cho mọi lớp triển khai **Iterable**.

| Nguồn dữ liệu | Tạo iterator | Duyệt tuần tự | Điểm cần lưu ý |
|---|---:|---:|---|
| **ArrayList** | O(1) | O(n) | Iterator theo dõi vị trí trong mảng và phát hiện một số thay đổi cấu trúc. |
| **LinkedList** | O(1) | O(n) | Iterator đi từ nút này sang nút kế tiếp; không phải tìm lại nút từ đầu cho mỗi phần tử. |
| **CopyOnWriteArrayList** | O(1) | O(n) | Iterator giữ snapshot mảng tại thời điểm tạo; thao tác ghi phải sao chép mảng. |
| Iterator tự tạo snapshot | Có thể O(n) | O(n) | Việc chuẩn bị snapshot có thể tốn bộ nhớ và thời gian trước khi trả phần tử đầu tiên. |

Với **LinkedList**, dùng vòng lặp chỉ số gọi **get(i)** liên tục có thể khiến tổng chi phí tăng lên O(n²), vì mỗi lần tìm một vị trí phải đi qua các nút. Dùng iterator thường duyệt toàn danh sách trong O(n). Với **ArrayList**, truy cập theo chỉ số là O(1), nên vòng lặp chỉ số thường vẫn có tổng chi phí O(n). Hãy chọn cách duyệt phù hợp với cấu trúc thực tế thay vì giả định mọi **List** có cùng chi phí truy cập.

### 2.3. Tách chi phí tạo iterator khỏi chi phí tạo phần tử

Đối tượng iterator và các phần tử được trả về là hai loại chi phí khác nhau. Ví dụ dưới đây tạo một iterator mới cho mỗi lượt duyệt, nhưng không tạo sẵn một collection chứa toàn bộ các số trong khoảng.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntRange implements Iterable<Integer> {
    private final int fromInclusive;
    private final int toExclusive;

    IntRange(int fromInclusive, int toExclusive) {
        if (toExclusive < fromInclusive) {
            throw new IllegalArgumentException("End must not be before start");
        }
        this.fromInclusive = fromInclusive;
        this.toExclusive = toExclusive;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = fromInclusive;

            @Override
            public boolean hasNext() {
                return current < toExclusive;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return current++;
            }
        };
    }
}
~~~

Mỗi lời gọi **iterator()** tạo một đối tượng iterator với biến **current** riêng. Giá trị **Integer** được trả về có thể phát sinh chi phí boxing; đó là chi phí biểu diễn phần tử, không phải chi phí tạo iterator. Trong một đường chạy số học rất nóng, có thể cân nhắc API chuyên cho kiểu nguyên thủy như **PrimitiveIterator.OfInt** hoặc **IntStream**, nhưng chỉ nên làm vậy khi đo đạc cho thấy boxing là vấn đề thực tế.

### 2.4. Khi nào chi phí cấp phát đáng quan tâm?

Iterator thường là đối tượng ngắn hạn, nhỏ và được tạo một lần cho mỗi lượt duyệt. Trong phần lớn ứng dụng, chi phí này nhỏ hơn công việc xử lý phần tử. JVM cũng có thể tối ưu một số cấp phát thông qua JIT và escape analysis, tùy ngữ cảnh chạy; không nên dựa vào việc tối ưu đó như một bảo đảm của API.

Hãy quan tâm đến cấp phát iterator khi profiler cho thấy một vòng lặp cực nóng tạo ra lượng lớn đối tượng ngắn hạn, hoặc khi iterator giữ buffer/snapshot lớn. Đo bằng công cụ benchmark phù hợp như JMH và dùng profiler để xác định nguồn cấp phát. Tránh kết luận từ một phép đo **System.nanoTime()** đơn giản quanh một vòng lặp nhỏ, vì JIT, warm-up, boxing và tối ưu hóa dead-code có thể làm kết quả sai lệch.

Không nên tái sử dụng một iterator có trạng thái giữa các lượt duyệt chỉ để tránh cấp phát. Làm như vậy có thể khiến hai client ghi đè vị trí của nhau, làm hỏng vòng lặp lồng nhau hoặc khiến một lượt duyệt bắt đầu ở vị trí cũ. Nếu nguồn dữ liệu cần hỗ trợ duyệt lặp lại, hãy để mỗi lần gọi **iterator()** tạo trạng thái mới, trừ trường hợp đặc biệt có hợp đồng rõ ràng cho iterator bất biến hoặc đã cạn.

## 3. Quản lý trạng thái của iterator

### 3.1. Trạng thái thuộc về lượt duyệt

Một iterator thường là một máy trạng thái nhỏ. Với iterator tiến một chiều, trạng thái tối thiểu có thể là vị trí phần tử kế tiếp. Khi hỗ trợ xóa hoặc thay thế phần tử, implementation còn cần biết phần tử nào vừa được trả về và thao tác nào hợp lệ tiếp theo.

Hợp đồng cơ bản của **Iterator** cần được giữ nhất quán:

1. **hasNext()** trả lời liệu còn phần tử để lấy hay không. Gọi lặp lại **hasNext()** không được tự làm tiến vị trí duyệt.
2. **next()** trả về phần tử kế tiếp và tiến trạng thái đúng một lần.
3. Nếu đã hết phần tử, **next()** phải ném **NoSuchElementException**.
4. **remove()** là thao tác tùy chọn. Nếu implementation không hỗ trợ, lời gọi phải ném **UnsupportedOperationException**.

Với iterator có hỗ trợ **remove()**, client chỉ được gọi thao tác này sau một lần **next()** thành công và chỉ được gọi một lần cho phần tử vừa trả về. Gọi **remove()** trước **next()** hoặc gọi lặp lại mà chưa có lần **next()** mới sẽ dẫn đến **IllegalStateException**.

Trong ví dụ **IntRange**, **current** là trạng thái riêng của iterator. **IntRange** chỉ giữ hai giới hạn bất biến. Vì vậy, hai client có thể xen kẽ thao tác mà không làm thay đổi vị trí của nhau:

~~~java
Iterable<Integer> values = new IntRange(1, 4);

Iterator<Integer> first = values.iterator();
Iterator<Integer> second = values.iterator();

System.out.println(first.next());  // 1
System.out.println(first.next());  // 2
System.out.println(second.next()); // 1
~~~

Nếu đặt một biến **currentIndex** dùng chung trong đối tượng nguồn dữ liệu, lượt duyệt thứ hai sẽ tiếp tục hoặc làm thay đổi lượt duyệt thứ nhất. Điều đó phá vỡ tính độc lập mong đợi khi API cung cấp nhiều iterator.

### 3.2. Không làm thay đổi trạng thái trong hasNext()

Một lỗi thường gặp là viết **hasNext()** để vừa kiểm tra vừa tăng vị trí. Client có thể gọi **hasNext()** nhiều lần trước **next()**, khiến một số phần tử bị bỏ qua. Quy tắc an toàn là **hasNext()** chỉ kiểm tra trạng thái hiện tại; thao tác tiêu thụ phần tử và cập nhật vị trí nằm trong **next()**.

Với nguồn dữ liệu cần đọc trước một phần tử để xác định xem còn dữ liệu hay không, iterator có thể dùng bộ đệm một phần tử. Khi đó, **hasNext()** có thể nạp dữ liệu vào bộ đệm nhưng phải ghi nhớ kết quả để các lần gọi tiếp theo không đọc mất phần tử. **next()** lấy phần tử từ bộ đệm rồi xóa trạng thái đã nạp. Đây vẫn là một trạng thái được quản lý tường minh, không phải lý do để mỗi lần **hasNext()** đọc thêm một phần tử mới.

### 3.3. Thay đổi collection trong khi duyệt

Collection có thể thay đổi trong lúc iterator đang hoạt động. Cần phân biệt thay đổi thông qua chính iterator với thay đổi trực tiếp trên collection:

- Nếu iterator hỗ trợ **remove()**, dùng thao tác đó để xóa phần tử vừa trả về. Implementation có thể cập nhật vị trí và trạng thái kiểm tra thay đổi tương ứng.
- Nếu code gọi **add()**, **remove()** hoặc một thao tác làm thay đổi cấu trúc trực tiếp trên collection trong lúc iterator đang duyệt, hành vi phụ thuộc hợp đồng của collection.
- Với nhiều collection như **ArrayList**, thay đổi cấu trúc từ bên ngoài iterator thường làm iterator fail-fast và có thể ném **ConcurrentModificationException**.

Ví dụ xóa an toàn qua iterator khi implementation hỗ trợ:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}
~~~

Fail-fast chỉ là cơ chế phát hiện lỗi trong quá trình phát triển và sử dụng thông thường. Tài liệu Java mô tả đây là hành vi best-effort; chương trình không được dựa vào **ConcurrentModificationException** để bảo đảm tính đúng đắn. Việc không có exception cũng không chứng minh rằng truy cập đồng thời là an toàn.

### 3.4. Duyệt đồng thời

**Iterator** thông thường không tự trở thành thread-safe. Chia sẻ cùng một iterator cho nhiều thread có thể khiến các thread tranh chấp và làm sai thứ tự hoặc trạng thái duyệt. Ngay cả khi mỗi thread có iterator riêng, việc các thread cùng sửa collection vẫn phải tuân theo hợp đồng đồng bộ của collection đó.

Một số lựa chọn thường gặp:

- Dùng khóa hoặc cơ chế đồng bộ bên ngoài nếu cần bảo vệ một collection không hỗ trợ truy cập đồng thời.
- Dùng collection concurrent khi cần phối hợp đọc và ghi từ nhiều thread. Iterator của các lớp này có thể có hợp đồng weakly consistent, nghĩa là lượt duyệt có thể phản ánh một phần thay đổi xảy ra trong lúc duyệt mà không nhất thiết là snapshot nhất quán.
- Dùng **CopyOnWriteArrayList** khi số lần đọc nhiều, số lần ghi ít và chấp nhận chi phí sao chép mảng khi ghi. Iterator của nó duyệt snapshot tại thời điểm iterator được tạo và không phản ánh các thay đổi sau thời điểm đó.

Chọn collection theo ngữ nghĩa nhất quán mà ứng dụng cần, không chỉ theo việc iterator có ném exception hay không.

## 4. Mở rộng giao diện mà không làm hợp đồng trở nên cồng kềnh

### 4.1. Chọn đúng mức trừu tượng

Ba giao diện chính phục vụ ba nhu cầu khác nhau:

| Giao diện | Vai trò | Khi nên dùng |
|---|---|---|
| **Iterator<T>** | Một con trỏ duyệt tiến một chiều | Client cần điều khiển một lượt duyệt cụ thể. |
| **Iterable<T>** | Nguồn có thể cung cấp iterator | API muốn cho phép client dùng **for-each** hoặc tự lấy iterator. |
| **ListIterator<T>** | Iterator chuyên cho **List**, có thể đi lùi và chỉnh sửa | Client thực sự cần duyệt hai chiều, chỉ số hoặc thao tác cập nhật tại vị trí hiện tại. |

Nếu API chỉ cần cho phép đọc tuần tự, **Iterable<T>** thường là hợp đồng đủ dùng. Nếu API trả về **Iterator<T>**, client nhận ngay một lượt duyệt cụ thể và không thể tự yêu cầu một lượt mới từ đối tượng đó. Nếu API trả về **List<T>**, client còn nhận các khả năng như truy cập theo chỉ số và chỉnh sửa danh sách; đừng mở rộng hợp đồng đến mức đó nếu người gọi không cần.

Một **Iterable** cũng không tự động bảo đảm nguồn dữ liệu có thể duyệt lại vô hạn hoặc có cùng kết quả ở mọi lượt. Với nguồn dữ liệu một lần như cursor bên ngoài hoặc luồng sự kiện, hãy ghi rõ trong tài liệu rằng chỉ hỗ trợ một lượt duyệt. Nếu API hứa cho phép nhiều lượt độc lập, mỗi lần gọi **iterator()** phải cấp trạng thái riêng và phải mô tả cách dữ liệu nguồn thay đổi giữa các lượt.

### 4.2. Giữ giao diện nhỏ và tách khả năng tùy chọn

Không phải iterator nào cũng có thể xóa phần tử. **Iterator.remove()** là thao tác tùy chọn; implementation mặc định ném **UnsupportedOperationException**. Cách thiết kế này cho phép các nguồn chỉ đọc vẫn cung cấp iterator mà không phải giả vờ hỗ trợ chỉnh sửa.

**ListIterator** là ví dụ về giao diện chuyên biệt cho nhu cầu rộng hơn. Nó bổ sung **hasPrevious()**, **previous()**, **nextIndex()**, **previousIndex()**, **add()** và **set()**. Các thao tác này phù hợp với danh sách, nhưng không có ý nghĩa chung cho mọi cấu trúc dữ liệu. Đưa chúng vào một giao diện iterator tổng quát sẽ buộc các implementation khác phải cung cấp thao tác không phù hợp hoặc ném exception ở quá nhiều nơi.

Với **ListIterator**, **next()** lấy phần tử tại vị trí con trỏ rồi tiến con trỏ; **previous()** lấy phần tử ngay trước con trỏ rồi lùi con trỏ. **add(e)** chèn phần tử ngay trước phần tử mà **next()** sẽ trả về tiếp theo. **set(e)** thay thế phần tử được trả về gần nhất bởi **next()** hoặc **previous()**. Các quy tắc này giúp client chỉnh sửa danh sách tại vị trí đang duyệt mà không phải tự tính lại chỉ số.

Khi cần mở rộng API, cân nhắc theo thứ tự:

1. Giữ giao diện cơ sở chỉ chứa những thao tác mà mọi implementation có thể thực hiện đúng.
2. Tách khả năng đặc biệt thành giao diện con hoặc một API chuyên biệt, như cách **ListIterator** mở rộng **Iterator**.
3. Dùng default method khi có một cách triển khai mặc định đúng về ngữ nghĩa cho mọi implementation hiện có.
4. Ghi rõ thao tác nào tùy chọn, điều kiện gọi hợp lệ và exception có thể phát sinh.

Thêm một phương thức trừu tượng vào public interface có thể buộc các lớp triển khai hiện có phải cập nhật. Default method từ Java 8 có thể giúp bổ sung hành vi mà không yêu cầu mọi implementation viết lại ngay, nhưng chỉ an toàn khi hành vi mặc định thật sự phù hợp với hợp đồng. Một default method không thể suy đoán hợp lệ cách xóa phần tử khỏi mọi loại nguồn dữ liệu.

### 4.3. Tránh làm rò rỉ chi tiết lưu trữ

Client nên phụ thuộc vào hành vi duyệt được công bố, không phụ thuộc vào việc nguồn dữ liệu dùng mảng, danh sách liên kết hay cây. Nếu trả về kiểu triển khai cụ thể, client có thể bắt đầu dựa vào phương thức riêng của lớp đó và làm cho việc thay đổi cấu trúc lưu trữ về sau khó khăn hơn.

Ví dụ, một API chỉ cho phép đọc tuần tự có thể công bố **Iterable<Task>**:

~~~java
public interface TaskCatalog {
    Iterable<Task> tasks();
}
~~~

Implementation có thể dùng **ArrayList**, một cấu trúc cây hoặc một nguồn dữ liệu được tính lười. Client chỉ phụ thuộc vào hợp đồng duyệt:

~~~java
for (Task task : catalog.tasks()) {
    process(task);
}
~~~

Nếu cần bảo đảm snapshot, thứ tự ổn định, khả năng duyệt lại hoặc khả năng xóa, những đặc tính đó phải được mô tả rõ trong hợp đồng. Chỉ công bố kiểu **Iterable** không tự truyền đạt tất cả các bảo đảm này.

Một lưu ý khác: **Iterator** không có phương thức **close()**. Nếu mỗi lượt duyệt sở hữu tài nguyên như file hoặc kết nối, cần thiết kế vòng đời tài nguyên rõ ràng, chẳng hạn dùng **Stream** có thể đóng bằng try-with-resources hoặc một giao diện chuyên biệt kết hợp **Iterator** và **AutoCloseable**. Không nên để client phải đoán khi nào tài nguyên được giải phóng.

## 5. Kiểm thử trạng thái và trường hợp biên

Kiểm thử iterator cần xác minh cả dữ liệu trả về lẫn quy tắc chuyển trạng thái. Với **IntRange** ở trên, các trường hợp quan trọng gồm:

- Khoảng rỗng: **hasNext()** trả về **false** ngay từ đầu.
- Khoảng có một phần tử: trả đúng phần tử đó rồi hết.
- Gọi **hasNext()** nhiều lần: không làm bỏ qua phần tử.
- Tạo hai iterator: trạng thái của chúng độc lập.
- Gọi **next()** sau khi hết phần tử: ném **NoSuchElementException**.
- Khoảng đầu vào không hợp lệ: constructor từ chối giới hạn kết thúc nhỏ hơn giới hạn bắt đầu.

Ví dụ kiểm thử bằng JUnit 5:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class IntRangeTest {
    @Test
    void emptyRangeHasNoNextElement() {
        Iterator<Integer> iterator = new IntRange(5, 5).iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotAdvanceIterator() {
        Iterator<Integer> iterator = new IntRange(1, 2).iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(Integer.valueOf(1), iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void singleElementRangeReturnsExactlyOneValue() {
        Iterator<Integer> iterator = new IntRange(7, 8).iterator();

        assertTrue(iterator.hasNext());
        assertEquals(Integer.valueOf(7), iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void eachIteratorOwnsIndependentState() {
        Iterable<Integer> values = new IntRange(1, 4);
        Iterator<Integer> first = values.iterator();
        Iterator<Integer> second = values.iterator();

        assertEquals(Integer.valueOf(1), first.next());
        assertEquals(Integer.valueOf(2), first.next());
        assertEquals(Integer.valueOf(1), second.next());
    }

    @Test
    void reversedRangeIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> new IntRange(4, 1));
    }
}
~~~

Với iterator trên collection có thể thay đổi, bổ sung kiểm thử cho **remove()** nếu được hỗ trợ, thay đổi cấu trúc từ bên ngoài, và hợp đồng snapshot hoặc weakly consistent nếu collection có truy cập đồng thời. Không viết kiểm thử yêu cầu mọi iterator phải ném **ConcurrentModificationException**, vì fail-fast không phải bảo đảm đồng bộ hóa.

## 6. Hướng dẫn lựa chọn trong thiết kế thực tế

| Nhu cầu | Hướng thiết kế |
|---|---|
| Đọc tuần tự, không cần chỉnh sửa | Công bố **Iterable<T>** hoặc nhận **Iterator<T>** tùy bên nào sở hữu việc bắt đầu lượt duyệt. |
| Nhiều lượt duyệt hoặc vòng lặp lồng nhau | Mỗi lời gọi **iterator()** tạo trạng thái độc lập; ghi rõ nếu nguồn chỉ hỗ trợ một lượt. |
| Duyệt hai chiều và cập nhật tại vị trí hiện tại | Dùng **ListIterator<T>** khi nguồn thực sự là danh sách. |
| Xóa phần tử trong lúc duyệt | Dùng **Iterator.remove()** nếu implementation hỗ trợ và tuân thủ quy tắc gọi. |
| Duyệt dữ liệu lớn hoặc được tạo lười | Tránh materialize toàn bộ dữ liệu nếu không cần; kiểm soát buffer và vòng đời tài nguyên. |
| Đọc và ghi đồng thời | Chọn collection theo hợp đồng nhất quán, hoặc đồng bộ hóa truy cập; không dùng fail-fast thay cho khóa. |
| Tối ưu một vòng lặp nóng | Đo thời gian, cấp phát và GC trước khi thay iterator bằng cách duyệt chuyên biệt. |

Khi xem xét một thiết kế Iterator, hãy tự trả lời: mỗi lượt duyệt tạo những đối tượng nào; trạng thái nào thuộc nguồn dữ liệu và trạng thái nào thuộc iterator; hai lượt duyệt có thể chạy xen kẽ không; collection được phép thay đổi trong lúc duyệt ra sao; và client thực sự cần những thao tác nào. Các câu trả lời này quyết định chi phí và độ ổn định của API nhiều hơn việc cố giảm một lần cấp phát nhỏ.

## 7. Tự đánh giá

1. Vì sao trạng thái vị trí duyệt thường nên nằm trong iterator thay vì nằm trong collection?
2. Tại sao một iterator tùy biến có thể có chi phí tạo O(n), dù iterator của **ArrayList** thường được tạo trong O(1)?
3. Nếu gọi **hasNext()** ba lần trước **next()**, iterator đúng phải trả về hành vi nào?
4. Vì sao **ConcurrentModificationException** không thể được dùng làm cơ chế bảo vệ dữ liệu khi nhiều thread cùng truy cập?
5. Khi nào nên công bố **ListIterator<T>** thay vì chỉ công bố **Iterator<T>**?
6. Nếu một API cần hỗ trợ duyệt lại, cần xác định điều gì về trạng thái của mỗi lần gọi **iterator()**?

Một Iterator tốt giữ trạng thái của từng lượt duyệt độc lập, thực hiện đúng hợp đồng của **Iterator**, và chỉ công bố những khả năng mà nguồn dữ liệu có thể hỗ trợ. Thiết kế như vậy giúp client duyệt tuần tự mà không phụ thuộc cấu trúc lưu trữ, đồng thời giữ chi phí và hành vi của API có thể dự đoán được.
