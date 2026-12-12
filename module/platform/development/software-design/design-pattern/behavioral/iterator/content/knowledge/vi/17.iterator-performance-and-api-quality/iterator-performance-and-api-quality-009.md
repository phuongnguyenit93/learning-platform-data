# Đo lường theo tình huống sử dụng trước khi tối ưu cơ chế duyệt

Iterator giúp mã xử lý lần lượt các phần tử mà không phụ thuộc vào cách collection lưu dữ liệu. Tuy nhiên, dùng Iterator không tự động làm một vòng lặp nhanh hơn. Hiệu năng phụ thuộc vào cấu trúc dữ liệu, số phần tử thực sự được đọc, thao tác bên trong vòng lặp, cách thay đổi collection và yêu cầu đồng thời của chương trình.

Khi tối ưu một cơ chế duyệt, hãy bắt đầu từ tình huống sử dụng có thật: chương trình duyệt toàn bộ hay thường dừng sớm, đọc hay xóa phần tử, collection có kích thước bao nhiêu, có bị thay đổi trong lúc duyệt hay không, và nhiều luồng có cùng truy cập dữ liệu không. Sau đó mới đo, xác định nút thắt và chọn cách triển khai phù hợp. Mục tiêu là giữ đúng ngữ nghĩa của chương trình trong khi cải thiện phần chi phí đã được chứng minh là đáng kể.

## 1. Xác định tình huống cần đo

Một phép đo chỉ có ý nghĩa khi mô phỏng đúng công việc mà ứng dụng thực hiện. Trước khi viết benchmark, hãy mô tả đường đi của dữ liệu và đặt ra câu hỏi cụ thể.

| Tình huống | Điều cần quan sát |
|---|---|
| Duyệt toàn bộ collection | Thời gian cho một lượt duyệt và chi phí tạo iterator |
| Tìm phần tử rồi dừng sớm | Vị trí thường gặp của phần tử cần tìm và số phần tử đã đọc |
| Lọc hoặc xóa phần tử | Chi phí kiểm tra điều kiện, thay đổi collection và di chuyển dữ liệu |
| Duyệt nhiều lần | Tổng chi phí qua nhiều lượt, khả năng tái sử dụng dữ liệu hoặc kết quả |
| Collection nhỏ và lớn | Chi phí cố định so với chi phí tăng theo số phần tử |
| Collection thay đổi khi đang duyệt | Hành vi khi thêm, xóa hoặc cập nhật phần tử |
| Nhiều luồng cùng truy cập | Độ đúng, tranh chấp đồng bộ và chi phí phối hợp |

Không nên chỉ đo một collection chứa vài phần tử rồi suy ra kết luận cho dữ liệu lớn. Ngược lại, một benchmark với hàng triệu phần tử cũng có thể không đại diện cho ứng dụng nếu phần lớn yêu cầu thực tế chỉ đọc vài phần tử đầu tiên.

Hãy ghi rõ đầu vào, kích thước, phân bố dữ liệu, số lượt duyệt, điều kiện dừng và kết quả mong đợi. Khi so sánh hai cách duyệt, cả hai phải thực hiện cùng một công việc và trả về kết quả tương đương. Nếu một cách bỏ qua phần tử hoặc không thực hiện điều kiện lọc, con số nhanh hơn không chứng minh được điều gì.

## 2. Tách chi phí của iterator khỏi chi phí của cấu trúc dữ liệu

Iterator cung cấp một giao diện duyệt. Cấu trúc dữ liệu quyết định cách tìm phần tử kế tiếp và chi phí của các thao tác khác. Hai vòng lặp có cú pháp gần giống nhau có thể có độ phức tạp rất khác nhau.

| Cấu trúc dữ liệu Java | Duyệt bằng iterator | Lưu ý khi chọn cách duyệt |
|---|---|---|
| `ArrayList` | Một lượt duyệt toàn bộ là O(n); `hasNext()` và `next()` có chi phí hằng số theo mô hình thông thường | Truy cập theo chỉ số cũng là O(1) mỗi lần; cả iterator và vòng lặp chỉ số đều có tổng chi phí O(n) |
| `LinkedList` | Một lượt duyệt toàn bộ là O(n), tiến từ nút hiện tại sang nút kế tiếp | Gọi `get(i)` lặp lại để duyệt theo chỉ số có thể thành O(n²) |
| `ArrayDeque` | Một lượt duyệt là O(n) | Hữu ích cho hàng đợi và ngăn xếp; iterator không biến collection thành cấu trúc an toàn cho nhiều luồng |
| `HashSet` | Duyệt toàn bộ thường phụ thuộc cả số phần tử và dung lượng bảng băm; có thể mô tả gần đúng là O(size + capacity) | Dung lượng bảng quá lớn so với số phần tử có thể làm lượt duyệt tốn thêm công |
| `TreeSet` | Duyệt theo thứ tự là O(n) cho toàn bộ lượt duyệt | Thêm, xóa và tìm kiếm có chi phí khác với `HashSet`; chọn theo yêu cầu thứ tự và truy vấn |
| Collection đồng thời | Phụ thuộc loại collection và hợp đồng iterator của nó | Phải xem iterator là snapshot, weakly consistent hay có cơ chế khác; không suy ra ngữ nghĩa chỉ từ tên giao diện |

Ví dụ, hai đoạn mã sau đều duyệt một danh sách:

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));

for (int i = 0; i < values.size(); i++) {
    process(values.get(i));
}

for (Iterator<Integer> it = values.iterator(); it.hasNext();) {
    process(it.next());
}
```

Với `ArrayList`, cả hai cách đều có tổng độ phức tạp tuyến tính. Không có cơ sở để mặc định vòng lặp chỉ số hoặc Iterator luôn nhanh hơn; kết quả thực tế còn phụ thuộc JIT, kiểu phần tử, thao tác trong `process` và môi trường chạy.

Nếu thay bằng `LinkedList`, vòng lặp chỉ số gọi `get(i)` nhiều lần. Mỗi lần truy cập có thể phải đi qua một phần danh sách, khiến tổng công việc tăng gần bậc hai. Iterator giữ vị trí hiện tại và đi tiếp sang nút kế tiếp, nên một lượt duyệt vẫn tuyến tính. Đây là khác biệt về cấu trúc dữ liệu và thuật toán, không phải ưu thế thần kỳ của cú pháp Iterator.

## 3. Hiểu chi phí của từng thao tác trong vòng lặp

Thời gian một lượt duyệt không chỉ gồm việc lấy phần tử kế tiếp. Hãy phân rã công việc thành các phần:

- **Khởi tạo:** tạo iterator, cấp phát đối tượng phụ nếu có và chuẩn bị trạng thái.
- **Điều khiển:** kiểm tra `hasNext()`, gọi `next()` và thực hiện nhánh điều kiện.
- **Xử lý phần tử:** tính toán, gọi phương thức, truy cập dữ liệu liên quan hoặc thực hiện I/O.
- **Thay đổi dữ liệu:** xóa, thêm hoặc cập nhật phần tử có thể làm phát sinh dịch chuyển, cấp phát hoặc đồng bộ.
- **Tạo kết quả:** xây dựng danh sách mới, chuỗi, tập hợp hoặc đối tượng trung gian.

Nếu phần thân vòng lặp gọi cơ sở dữ liệu hoặc thực hiện I/O, chi phí đó có thể lớn hơn nhiều so với chi phí điều khiển iterator. Thay đổi cú pháp vòng lặp khi chưa phân tích phần thân thường không cải thiện được nút thắt chính.

Cũng cần phân biệt độ phức tạp tiệm cận và thời gian đo được. O(n) mô tả xu hướng khi dữ liệu tăng; nó không cho biết một thao tác có hằng số lớn hay nhỏ, có cấp phát bộ nhớ, gây cache miss hoặc chịu tranh chấp luồng hay không. Khi kích thước dữ liệu nhỏ, chi phí cố định có thể chi phối. Khi dữ liệu lớn, thuật toán hoặc cách bố trí bộ nhớ thường trở nên quan trọng hơn.

## 4. Dùng Java Iterator, Iterable và ListIterator đúng hợp đồng

Với một collection triển khai `Iterable`, vòng lặp for-each là cách viết ngắn gọn cho việc duyệt tuần tự. Trong mã nguồn Java, có thể viết rõ Iterator khi cần điều khiển thao tác duyệt:

```java
List<String> names = new ArrayList<>(
    List.of("An", "Bình", "Chi", "Dũng")
);

for (Iterator<String> it = names.iterator(); it.hasNext();) {
    String name = it.next();

    if (name.isBlank()) {
        it.remove();
    } else {
        process(name);
    }
}
```

`hasNext()` kiểm tra còn phần tử hay không và không được làm tiến vị trí duyệt. `next()` trả về phần tử kế tiếp và tiến iterator; nếu đã hết phần tử, nó phải ném `NoSuchElementException`. `remove()` là thao tác tùy chọn: nếu được hỗ trợ, nó xóa phần tử mà lần gọi `next()` gần nhất trả về. Không được gọi `remove()` trước `next()` hoặc gọi lặp lại cho cùng một phần tử; iterator có thể ném `IllegalStateException`. Một số iterator không hỗ trợ xóa và sẽ ném `UnsupportedOperationException`.

Giao diện `Iterable` cho phép một đối tượng cung cấp iterator. Với collection có thể duyệt nhiều lần, mỗi lần gọi `iterator()` thường nên tạo một trạng thái duyệt độc lập. Nếu nguồn dữ liệu chỉ cho phép đọc một lần, chẳng hạn một luồng dữ liệu có tính tiêu thụ, API cần nêu rõ giới hạn đó thay vì khiến người gọi tưởng rằng có thể bắt đầu lại.

`ListIterator` mở rộng khả năng duyệt danh sách theo hai chiều và chỉnh sửa tại vị trí hiện tại:

```java
List<String> names = new ArrayList<>(List.of("An", "Chi"));

ListIterator<String> it = names.listIterator();
while (it.hasNext()) {
    String name = it.next();

    if (name.equals("Chi")) {
        it.set("Châu");       // Thay phần tử vừa đọc
        it.add("Dũng");       // Chèn tại vị trí iterator
    }
}
```

`ListIterator` còn cung cấp `hasPrevious()`, `previous()`, `nextIndex()` và `previousIndex()`. Dùng nó khi nghiệp vụ thực sự cần duyệt hai chiều hoặc sửa danh sách tại vị trí duyệt. Nếu chỉ cần đọc tuần tự, `Iterator` có hợp đồng đơn giản hơn.

Khi tự cài đặt iterator, cần giữ hợp đồng rõ ràng và trạng thái tối thiểu:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntRange implements Iterable<Integer> {
    private final int start;
    private final int endExclusive;

    public IntRange(int start, int endExclusive) {
        if (endExclusive < start) {
            throw new IllegalArgumentException(
                "endExclusive must be >= start"
            );
        }
        this.start = start;
        this.endExclusive = endExclusive;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = start;

            @Override
            public boolean hasNext() {
                return current < endExclusive;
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
```

Mỗi iterator của `IntRange` giữ biến `current` riêng, vì vậy hai lượt duyệt không dùng chung vị trí. `hasNext()` chỉ kiểm tra trạng thái; `next()` mới tiến vị trí. Iterator này không hỗ trợ `remove()`, phù hợp với một dãy số được xác định bởi hai giá trị bất biến. Ví dụ cũng cho thấy không cần lưu sẵn toàn bộ phần tử để cung cấp khả năng duyệt.

## 5. Đo bằng benchmark có kiểm soát

Đừng dùng một lần gọi `System.nanoTime()` quanh vòng lặp để kết luận cách nào nhanh hơn. Kết quả có thể bị nhiễu bởi JIT compilation, warm-up, garbage collection, lịch chạy của hệ điều hành, tần số CPU và các tác vụ khác. Đo thủ công vẫn có thể hữu ích để quan sát sơ bộ, nhưng không đủ tin cậy cho so sánh vi mô.

Với Java, JMH (Java Microbenchmark Harness) là công cụ phù hợp để xây dựng microbenchmark. Ví dụ dưới đây so sánh ba cách duyệt một `ArrayList` và trả về tổng để kết quả được sử dụng:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class IterationBenchmark {
    @Param({"1000", "100000"})
    int size;

    private List<Integer> values;

    @Setup(Level.Trial)
    public void setup() {
        values = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            values.add(i);
        }
    }

    @Benchmark
    public long iteratorLoop() {
        long sum = 0;
        Iterator<Integer> it = values.iterator();

        while (it.hasNext()) {
            sum += it.next();
        }
        return sum;
    }

    @Benchmark
    public long enhancedForLoop() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public long indexLoop() {
        long sum = 0;
        for (int i = 0; i < values.size(); i++) {
            sum += values.get(i);
        }
        return sum;
    }
}
```

Đây là benchmark minh họa cho `ArrayList`; nó không đại diện cho mọi collection hoặc mọi ứng dụng. Để chạy ví dụ trong dự án, cần cấu hình dependency và plugin chạy JMH theo hướng dẫn của phiên bản đang dùng. Có thể bổ sung benchmark riêng cho `LinkedList`, nhưng hãy giới hạn kích thước hợp lý nếu đo vòng lặp chỉ số vì `get(i)` lặp lại có thể rất tốn thời gian.

Một benchmark đáng tin cậy cần có các đặc điểm sau:

1. **Chuẩn bị dữ liệu ngoài vùng đo:** dùng `@Setup` để tạo collection trước khi đo lượt duyệt. Nếu ứng dụng thực sự phải tạo collection cho mỗi yêu cầu, hãy tạo một benchmark riêng đo cả quy trình đó.
2. **Có warm-up và nhiều lần đo:** JVM cần thời gian biên dịch mã nóng. Nhiều iteration và fork giúp giảm ảnh hưởng của trạng thái JVM đơn lẻ.
3. **Dùng kết quả:** trả về tổng, dùng `Blackhole` hoặc cách tương đương để tránh benchmark bị tối ưu thành công việc không cần thiết.
4. **So sánh cùng công việc:** cùng dữ liệu, cùng điều kiện lọc, cùng số phần tử được xử lý và cùng cách tính kết quả.
5. **Thử nhiều kích thước và kiểu dữ liệu:** bao gồm kích thước thường gặp trong production, trường hợp nhỏ, trường hợp lớn và phân bố dữ liệu có ý nghĩa.
6. **Ghi lại môi trường:** phiên bản JDK, cấu hình JVM, CPU, bộ nhớ, hệ điều hành và cấu hình benchmark.
7. **Đọc cả độ phân tán:** xem sai số và độ ổn định giữa các lần chạy, không chỉ chọn con số trung bình thấp nhất.

Microbenchmark trả lời câu hỏi hẹp về chi phí một đoạn mã. Sau khi tìm thấy cải thiện, hãy kiểm tra bằng benchmark cấp ứng dụng hoặc profiling trên luồng công việc gần thực tế. Một vòng lặp nhanh hơn vài phần trăm có thể không đáng kể nếu nó chỉ chiếm một phần rất nhỏ tổng thời gian xử lý.

## 6. Đánh giá thay đổi collection và duyệt đồng thời

Iterator thường được gắn với collection nguồn. Việc thay đổi collection trong lúc duyệt vì thế cần tuân theo hợp đồng của iterator.

Với các collection thông thường như `ArrayList`, iterator thường là fail-fast: nếu cấu trúc collection bị thay đổi ngoài các thao tác được iterator hỗ trợ, iterator có thể ném `ConcurrentModificationException`. Ví dụ:

```java
List<String> names = new ArrayList<>(
    List.of("An", "Bình", "Chi")
);

for (String name : names) {
    if (name.startsWith("B")) {
        names.remove(name); // Có thể gây ConcurrentModificationException
    }
}
```

Nếu cần xóa trong lúc duyệt, dùng `Iterator.remove()` khi iterator hỗ trợ:

```java
Iterator<String> it = names.iterator();
while (it.hasNext()) {
    if (it.next().startsWith("B")) {
        it.remove();
    }
}
```

Nếu mục tiêu là xóa mọi phần tử thỏa điều kiện, `removeIf(predicate)` có thể diễn đạt ý định trực tiếp và cho phép collection chọn cách triển khai phù hợp:

```java
names.removeIf(name -> name.startsWith("B"));
```

Fail-fast là cơ chế phát hiện lỗi theo hướng best-effort, không phải bảo đảm đồng bộ luồng. Không được dựa vào việc luôn nhận được `ConcurrentModificationException` để kiểm soát tính đúng đắn. Nếu nhiều luồng truy cập cùng collection, cần một chính sách đồng bộ rõ ràng hoặc một collection đồng thời phù hợp với yêu cầu.

Các collection đồng thời có hợp đồng iterator khác nhau:

- Iterator của `ConcurrentHashMap` và `ConcurrentLinkedQueue` là weakly consistent: có thể phản ánh một phần thay đổi đồng thời và không yêu cầu snapshot cố định. Chúng không hoạt động như một bản chụp bất biến tại thời điểm bắt đầu.
- Iterator của `CopyOnWriteArrayList` duyệt trên snapshot của mảng tại thời điểm iterator được tạo. Nó ổn định khi collection thay đổi sau đó, nhưng việc ghi phải tạo bản sao mảng và iterator không hỗ trợ `remove()`.
- Với wrapper đồng bộ như `Collections.synchronizedList`, tài liệu Java yêu cầu người gọi khóa trên danh sách trong toàn bộ quá trình duyệt để tránh truy cập đồng thời không được bảo vệ. Việc chỉ khóa riêng từng lần gọi `hasNext()` hoặc `next()` không bảo vệ được cả lượt duyệt.

Chọn chính sách theo kiểu tải. Nếu đọc nhiều và ghi ít, snapshot có thể hợp lý dù chi phí ghi cao. Nếu cần cập nhật đồng thời liên tục, collection weakly consistent có thể phù hợp nếu nghiệp vụ chấp nhận quan sát dữ liệu thay đổi trong khi duyệt. Nếu cần một trạng thái nhất quán tại một thời điểm, hãy xác định cơ chế snapshot hoặc đồng bộ phù hợp. Không đổi sang collection đồng thời chỉ để né ngoại lệ; trước hết phải xác định kết quả mà ứng dụng cần bảo đảm.

## 7. Tối ưu theo bằng chứng

Khi benchmark hoặc profiler chỉ ra duyệt là phần chi phí đáng kể, hãy thử thay đổi theo thứ tự có thể giải thích được:

- **Chọn cấu trúc dữ liệu phù hợp:** dùng `ArrayList` khi cần truy cập theo chỉ số và duyệt tuần tự; cân nhắc cấu trúc khác khi thao tác thêm, xóa, tìm kiếm hoặc yêu cầu thứ tự chi phối.
- **Tránh thuật toán làm tăng độ phức tạp:** chẳng hạn duyệt `LinkedList` bằng `get(i)` lặp lại hoặc lồng nhiều lượt tìm kiếm tuyến tính.
- **Dừng khi đã đủ kết quả:** nếu nghiệp vụ chỉ cần phần tử đầu tiên phù hợp, không duyệt toàn bộ collection.
- **Giảm công việc trong vòng lặp:** tránh tính lại giá trị không đổi, tạo đối tượng trung gian không cần thiết hoặc gọi thao tác I/O cho từng phần tử nếu có thể gom nhóm.
- **Chọn cách thay đổi collection rõ ràng:** dùng `Iterator.remove()`, `ListIterator`, `removeIf` hoặc collection phù hợp với ngữ nghĩa cần có.
- **Cân nhắc bộ nhớ và cấp phát:** tạo bản sao có thể đơn giản hóa việc duyệt nhưng tốn O(n) bộ nhớ và thời gian sao chép; chỉ làm khi lợi ích về ngữ nghĩa hoặc hiệu năng được đo thấy.
- **Giữ API dễ hiểu:** không tự viết iterator phức tạp chỉ để thay một vòng lặp đơn giản nếu chưa có bằng chứng và hợp đồng rõ ràng.

Sau mỗi thay đổi, chạy lại cùng benchmark, kiểm tra kết quả và đo lại luồng công việc cấp cao. Nếu cải thiện không ổn định hoặc không ảnh hưởng đáng kể đến thời gian thực tế, hãy ưu tiên phiên bản dễ đọc và dễ bảo trì hơn.

## 8. Chất lượng API iterator cũng là một phần của hiệu năng

Một API iterator tốt giúp người gọi thực hiện đúng công việc với ít giả định nhất. Chất lượng API ảnh hưởng trực tiếp đến lỗi, chi phí cấp phát và khả năng tối ưu về sau.

- **Hợp đồng nhất quán:** nêu rõ iterator có thể duyệt lại hay chỉ dùng một lần, thứ tự phần tử, hành vi khi hết dữ liệu và các thao tác có hỗ trợ hay không.
- **Trạng thái tối thiểu:** chỉ lưu vị trí và dữ liệu cần thiết để tìm phần tử kế tiếp. Tránh tạo trước toàn bộ kết quả nếu nguồn dữ liệu có thể cung cấp tuần tự.
- **Không có tác dụng phụ bất ngờ:** `hasNext()` không nên tiêu thụ phần tử hoặc làm thay đổi nguồn dữ liệu. Việc đọc dữ liệu nên xảy ra ở thao tác được mô tả rõ như `next()`.
- **Ngữ nghĩa thay đổi minh bạch:** mô tả điều gì xảy ra khi collection nguồn thay đổi; không để người gọi đoán liệu iterator là snapshot hay fail-fast.
- **Ngoại lệ đúng mục đích:** dùng `NoSuchElementException` khi gọi `next()` sau khi hết phần tử; dùng `UnsupportedOperationException` cho thao tác tùy chọn không được hỗ trợ; tránh dùng ngoại lệ làm luồng điều khiển thông thường.
- **Có thể kiểm thử độc lập:** hai iterator được tạo từ cùng một đối tượng có trạng thái độc lập nếu API hứa hỗ trợ nhiều lượt duyệt.

Không nên thêm API chuyên biệt hoặc tối ưu nội bộ vào hợp đồng công khai khi chưa có nhu cầu sử dụng. Một API nhỏ, có hành vi dự đoán được thường dễ kiểm thử và dễ thay đổi cấu trúc lưu trữ hơn.

## 9. Kiểm thử các trường hợp biên trước khi chấp nhận tối ưu

Benchmark đo tốc độ, còn kiểm thử xác nhận chương trình vẫn đúng. Một thay đổi làm vòng lặp nhanh hơn nhưng bỏ sót phần tử hoặc thay đổi thứ tự xử lý là một thay đổi sai.

Với iterator tự cài đặt hoặc mã sử dụng iterator, hãy kiểm tra ít nhất các trường hợp sau:

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Collection rỗng | `hasNext()` trả về `false`; không có phần tử nào được xử lý |
| Một phần tử | Phần tử được trả về đúng một lần |
| Gọi `hasNext()` nhiều lần | Không làm thay đổi vị trí duyệt |
| Gọi `next()` đến hết | Mỗi phần tử xuất hiện đúng theo hợp đồng; lần gọi sau ném `NoSuchElementException` |
| Hai iterator cùng nguồn | Mỗi iterator giữ trạng thái riêng nếu nguồn hỗ trợ duyệt lại |
| Gọi `remove()` sai thời điểm | Nhận đúng `IllegalStateException` hoặc `UnsupportedOperationException` theo trạng thái và hợp đồng |
| Xóa qua iterator | Phần tử được xóa đúng một lần, không bỏ qua phần tử kế tiếp |
| Collection bị sửa bên ngoài | Hành vi đúng theo hợp đồng của loại iterator; không dựa vào fail-fast như bảo đảm đồng bộ |
| Duyệt hai chiều | `ListIterator` trả về đúng phần tử và chỉ số ở cả hai hướng |
| Duyệt đồng thời | Kết quả phù hợp với hợp đồng snapshot, weakly consistent hoặc cơ chế khóa đã chọn |

Có thể viết một kiểm thử đơn giản cho iterator của `IntRange`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntRangeTest {
    @Test
    void iteratesFromStartToEndExclusive() {
        List<Integer> actual = new ArrayList<>();

        for (int value : new IntRange(2, 5)) {
            actual.add(value);
        }

        assertEquals(List.of(2, 3, 4), actual);
    }

    @Test
    void emptyRangeHasNoNextElement() {
        Iterator<Integer> it = new IntRange(4, 4).iterator();

        assertFalse(it.hasNext());
        assertThrows(NoSuchElementException.class, it::next);
    }

    @Test
    void iteratorsHaveIndependentPositions() {
        IntRange range = new IntRange(1, 3);
        Iterator<Integer> first = range.iterator();
        Iterator<Integer> second = range.iterator();

        assertEquals(1, first.next());
        assertEquals(1, second.next());
        assertEquals(2, first.next());
    }
}
```

Bộ kiểm thử này xác nhận thứ tự, cận cuối không bao gồm, hành vi khi hết phần tử và trạng thái độc lập. Với iterator có hỗ trợ xóa hoặc đọc dữ liệu có thể thay đổi, cần thêm kiểm thử tương ứng với hợp đồng cụ thể.

## 10. Quy trình ra quyết định

Có thể dùng quy trình sau cho một vấn đề hiệu năng liên quan đến Iterator:

1. **Mô tả công việc:** xác định collection, kích thước, số lượt duyệt, điều kiện dừng và thao tác trên mỗi phần tử.
2. **Xác nhận độ đúng:** viết hoặc chạy kiểm thử để cố định kết quả mong đợi và ngữ nghĩa khi collection thay đổi.
3. **Đo đường cơ sở:** dùng dữ liệu đại diện và benchmark có warm-up, nhiều lần đo; ghi lại môi trường.
4. **Tìm nguyên nhân:** xem độ phức tạp, profiler, cấp phát, truy cập bộ nhớ, I/O và tranh chấp đồng bộ.
5. **Thử một thay đổi có giả thuyết:** ví dụ đổi cấu trúc dữ liệu, tránh truy cập chỉ số lặp lại hoặc dừng duyệt sớm.
6. **Đo lại và kiểm thử lại:** so sánh cùng công việc, xác nhận cải thiện ổn định và không làm sai hợp đồng.
7. **Giữ thay đổi có giá trị:** ghi lại lý do, dữ liệu đo và giới hạn áp dụng để người bảo trì hiểu quyết định.

Một kết luận tốt không chỉ nói “Iterator nhanh hơn”. Nó nêu rõ collection nào, kích thước nào, kiểu tải nào, cách đo nào và sự khác biệt quan sát được. Ví dụ: “Với danh sách liên kết có kích thước lớn, duyệt tuần tự bằng Iterator giữ tổng chi phí tuyến tính; vòng lặp chỉ số gọi `get(i)` lặp lại làm tổng chi phí tăng mạnh. Với ArrayList trong cùng benchmark, ba cách duyệt có độ phức tạp tuyến tính và cần đo trên JDK cùng tải thực tế trước khi chọn.”

Hãy tối ưu cơ chế duyệt khi phép đo cho thấy nó ảnh hưởng đáng kể đến ứng dụng. Khi chưa có bằng chứng, ưu tiên cấu trúc dữ liệu đúng, hợp đồng iterator rõ ràng và mã dễ đọc.
