# Đánh giá chi phí tạo iterator và chi phí mỗi bước duyệt

## Mục tiêu

Khi áp dụng mẫu Iterator, ta thường viết một vòng lặp rất ngắn:

~~~java
for (String item : items) {
    process(item);
}
~~~

Cú pháp ngắn không cho biết iterator được tạo với chi phí bao nhiêu, mỗi lần gọi hasNext() và next() thực hiện những thao tác gì, hay cấu trúc dữ liệu phải quét bao nhiêu phần tử phụ. Hai collection cùng chứa \(n\) phần tử vẫn có thể có thời gian duyệt và mức cấp phát bộ nhớ khác nhau đáng kể.

Bài học này thuộc phạm vi SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR: áp dụng Iterator để duyệt tuần tự mà mã sử dụng không phụ thuộc vào cách lưu trữ bên trong. Sau bài học, bạn có thể:

- Tách chi phí tạo iterator khỏi chi phí của từng bước duyệt.
- Ước lượng chi phí cho các collection phổ biến trong Java.
- Nhận ra công việc ẩn như tìm vị trí bắt đầu, lọc, sao chép hoặc cấp phát đối tượng.
- Thiết kế Iterator, Iterable và ListIterator có hành vi, chi phí dễ dự đoán.
- Đo hiệu năng và kiểm thử các trường hợp biên, kể cả khi collection bị thay đổi trong lúc duyệt.

## 1. Mô hình hóa tổng chi phí

Một lượt duyệt thường gồm ba phần:

1. Chuẩn bị dữ liệu hoặc vị trí bắt đầu.
2. Tạo iterator.
3. Lặp qua các phần tử, kiểm tra còn phần tử hay không và lấy từng phần tử.

Có thể mô hình hóa gần đúng thời gian của một lượt duyệt như sau:

\[
T(n) = C_{\text{chuẩn bị}} + C_{\text{tạo iterator}}
      + \sum_{i=1}^{n}(C_{\text{hasNext},i}+C_{\text{next},i}+C_{\text{xử lý},i})
\]

Trong đó:

- \(n\) là số phần tử thực sự được trả về.
- \(C_{\text{tạo iterator}}\) là chi phí tạo đối tượng iterator và thiết lập trạng thái ban đầu.
- \(C_{\text{hasNext}}\) là chi phí kiểm tra còn phần tử.
- \(C_{\text{next}}\) là chi phí lấy phần tử kế tiếp và cập nhật con trỏ.
- \(C_{\text{xử lý}}\) là công việc của mã gọi iterator trên mỗi phần tử.
- \(C_{\text{chuẩn bị}}\) là công việc xảy ra trước khi iterator bắt đầu duyệt, chẳng hạn sao chép, sắp xếp hoặc xây dựng cấu trúc dữ liệu.

Phân biệt hai loại chi phí đầu tiên rất quan trọng. list.iterator() có thể chỉ tạo một đối tượng nhỏ trong thời gian hằng số, nhưng biểu thức tạo list ngay trước đó có thể đã sao chép hàng nghìn phần tử. Nếu chỉ đo vòng lặp mà bỏ qua bước chuẩn bị, ta có thể đánh giá sai toàn bộ thao tác mà ứng dụng thực sự thực hiện.

Nếu mỗi bước có chi phí gần như không đổi \(c\), tổng chi phí thường có dạng:

\[
T(n) \approx C_{\text{tạo iterator}} + n \cdot c
\]

Với lượt duyệt rất ngắn, chi phí khởi tạo có thể chiếm tỷ trọng lớn. Với lượt duyệt dài, chi phí lặp lại trên từng phần tử thường chiếm ưu thế. Đây là lý do nên đo riêng thao tác tạo iterator và toàn bộ lượt duyệt khi phân tích hiệu năng.

Ngoài thời gian, hãy tính cả bộ nhớ:

- Một iterator tuần tự tốt thường chỉ giữ vài trường trạng thái, nên dùng \(O(1)\) bộ nhớ phụ.
- Một iterator sao chép toàn bộ collection để tạo snapshot cần \(O(n)\) bộ nhớ và \(O(n)\) thời gian chuẩn bị.
- Nếu next() tạo một đối tượng mới cho mỗi phần tử, lượt duyệt có thể tạo thêm \(O(n)\) đối tượng dù bản thân iterator chỉ có một đối tượng.

## 2. Chi phí của các thao tác trong API

### Iterable.iterator()

Iterable<T> mô tả một đối tượng có thể cung cấp iterator. Với collection có thể duyệt nhiều lần, mỗi lời gọi iterator() thường tạo một iterator mới với vị trí bắt đầu độc lập.

Iterator thường lưu trạng thái tối thiểu: chỉ số hiện tại, tham chiếu đến nút hiện tại, hoặc tham chiếu đến cấu trúc dữ liệu bên dưới. Tạo iterator như vậy thường là \(O(1)\), nhưng đây không phải cam kết độ phức tạp chung của mọi lớp triển khai Iterable.

Không nên giả định iterator luôn rẻ. Việc xác định phần tử đầu tiên, tìm vị trí bắt đầu hoặc tạo snapshot có thể làm chi phí khởi tạo tăng lên.

### hasNext()

hasNext() trả lời liệu còn phần tử để đọc hay không. Trong iterator đơn giản, thao tác này chỉ so sánh chỉ số với giới hạn hoặc kiểm tra tham chiếu kế tiếp, nên có chi phí \(O(1)\).

Một API tốt giữ hasNext() không có tác dụng phụ quan sát được: gọi nhiều lần liên tiếp không làm mất phần tử. Tuy nhiên, iterator có bộ lọc hoặc đọc dữ liệu theo kiểu lazy có thể phải kiểm tra nhiều phần tử nguồn trước khi tìm được phần tử tiếp theo. Khi đó, một lần hasNext() có thể tốn nhiều hơn hằng số.

### next()

next() trả về phần tử kế tiếp và tiến trạng thái iterator. Với mảng hoặc danh sách liên kết, thao tác này thường là \(O(1)\). Với iterator có bộ lọc, phân trang hoặc tính toán giá trị, chi phí có thể phụ thuộc số phần tử nguồn cần kiểm tra.

Nếu đã hết phần tử, next() phải ném NoSuchElementException. Mã gọi nên kiểm tra hasNext() trước khi gọi next() khi chưa biết chắc iterator còn phần tử.

### ListIterator

ListIterator bổ sung khả năng đi lùi, lấy chỉ số, thêm, thay thế và xóa phần tử. Các thao tác này tiện lợi nhưng chi phí phụ thuộc cấu trúc danh sách:

- Bắt đầu từ đầu ArrayList thường có chi phí hằng số.
- Tạo ListIterator tại chỉ số giữa LinkedList cần đi đến nút tương ứng, thường tốn \(O(\min(k,n-k))\) với chỉ số \(k\).
- remove() hoặc add() trên ArrayList có thể phải dịch chuyển nhiều phần tử.
- Trên LinkedList, chèn hoặc xóa tại vị trí iterator đang đứng thường chỉ cập nhật một số liên kết, nhưng việc tìm vị trí đó vẫn có thể tốn \(O(n)\).

Vì vậy, không thể đánh giá ListIterator chỉ bằng số lượng phương thức mà nó cung cấp. Cần xét cả cấu trúc dữ liệu và vị trí bắt đầu.

## 3. So sánh chi phí trên các collection Java phổ biến

Bảng dưới đây mô tả hành vi điển hình của các triển khai Java phổ biến. Đây là ước lượng để phân tích và thiết kế; hợp đồng Iterator không quy định mọi lớp phải có các độ phức tạp này. Chi tiết triển khai cũng có thể thay đổi giữa các phiên bản JDK.

| Cấu trúc | Tạo iterator / tìm điểm bắt đầu | Chi phí mỗi bước lấy phần tử | Chi phí duyệt toàn bộ |
|---|---:|---:|---:|
| Mảng (T[]) | \(O(1)\) nếu đã có mảng | \(O(1)\) | \(O(n)\) |
| ArrayList | \(O(1)\) | \(O(1)\) | \(O(n)\) |
| LinkedList từ đầu | \(O(1)\) | \(O(1)\) | \(O(n)\) |
| LinkedList.listIterator(k) | \(O(\min(k,n-k))\) để đến vị trí | \(O(1)\) sau khi định vị | \(O(n)\) nếu duyệt hết |
| HashSet / HashMap | Có thể phải quét bảng để tìm bucket đầu tiên | Phụ thuộc bucket và phần tử trống cần bỏ qua | Thường \(O(\text{capacity}+n)\) |
| TreeSet / TreeMap | Thường \(O(\log n)\) để tìm phần tử đầu | \(O(1)\) trung bình khấu hao trên cả lượt duyệt | \(O(n)\) sau khi định vị |

Một số điểm cần đọc kỹ:

**ArrayList:** iterator giữ chỉ số và số lần sửa đổi cấu trúc được ghi nhận. Lấy phần tử tiếp theo truy cập mảng nền theo chỉ số, nên mỗi bước thường có chi phí hằng số. Các phần tử nằm liên tiếp trong bộ nhớ giúp tận dụng cache CPU tốt.

**LinkedList:** iterator giữ tham chiếu đến nút hiện tại và chuyển sang nút kế tiếp. Mỗi bước cũng thường là \(O(1)\), nhưng các nút nằm rải rác trong bộ nhớ. Việc lần theo con trỏ có thể gây cache miss, vì vậy cùng là \(O(n)\), duyệt LinkedList thường chậm hơn duyệt ArrayList trong nhiều tình huống thực tế. Dùng get(i) trong vòng lặp trên LinkedList còn có thể khiến tổng chi phí tăng lên \(O(n^2)\); iterator tránh được việc tìm lại nút từ đầu ở mỗi bước.

**HashSet và HashMap:** iterator phải tìm các bucket có phần tử và bỏ qua bucket rỗng. Vì vậy, thời gian toàn lượt duyệt phụ thuộc cả số phần tử lẫn dung lượng bảng băm (capacity). Một bảng rất thưa có thể mất thời gian quét đáng kể dù số phần tử thực tế không lớn. Không nên mô tả mọi lần next() là \(O(1)\) một cách tuyệt đối mà bỏ qua chi phí quét bucket.

**TreeSet và TreeMap:** cấu trúc cây cân bằng cần tìm phần tử nhỏ nhất để bắt đầu, thường tốn \(O(\log n)\). Khi đã có vị trí đầu, việc chuyển sang phần tử kế tiếp có chi phí \(O(1)\) trung bình khấu hao trên toàn lượt duyệt. Một số bước riêng lẻ có thể đi qua nhiều liên kết cây, nhưng tổng số bước đi qua các liên kết vẫn tuyến tính theo số phần tử.

Kết luận từ bảng không phải là luôn chọn collection có số \(O(1)\) nhiều nhất. Hãy xét tổng thời gian, vị trí truy cập, tính liên tục của bộ nhớ, số lần sửa đổi và ngữ nghĩa mà ứng dụng cần.

## 4. Tự cài đặt iterator có chi phí dễ dự đoán

Ví dụ sau tạo một Iterable nhìn trên mảng có sẵn. Mỗi lời gọi iterator() tạo một đối tượng iterator mới; iterator chỉ giữ chỉ số hiện tại và tham chiếu đến mảng.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ArrayView<T> implements Iterable<T> {
    private final T[] values;

    public ArrayView(T[] values) {
        this.values = Objects.requireNonNull(values);
    }

    @Override
    public Iterator<T> iterator() {
        return new Iterator<T>() {
            private int cursor = 0;

            @Override
            public boolean hasNext() {
                return cursor < values.length;
            }

            @Override
            public T next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return values[cursor++];
            }
        };
    }
}
~~~

Có thể phân tích chi phí của ví dụ:

- Tạo ArrayView chỉ lưu một tham chiếu đến mảng: \(O(1)\).
- Gọi iterator() tạo một đối tượng iterator và khởi tạo cursor: \(O(1)\) thời gian và \(O(1)\) bộ nhớ phụ.
- Gọi hasNext() so sánh chỉ số với độ dài mảng: \(O(1)\).
- Gọi next() kiểm tra giới hạn, đọc một ô mảng và tăng chỉ số: \(O(1)\).
- Duyệt đủ \(n\) phần tử: \(O(n)\) thời gian, \(O(1)\) bộ nhớ phụ.

Ví dụ không sao chép mảng. Vì thế, nếu mã khác thay đổi một phần tử của mảng trước khi iterator đọc đến vị trí đó, iterator sẽ thấy giá trị mới. Đây là một lựa chọn ngữ nghĩa dạng live view. Nếu API cần snapshot, việc sao chép phải được tính riêng: tạo bản sao tốn \(O(n)\) thời gian và \(O(n)\) bộ nhớ.

ArrayView.iterator() trả về iterator mới ở mỗi lần gọi. Hai iterator có thể được dùng độc lập:

~~~java
String[] names = {"An", "Bình", "Chi"};
ArrayView<String> view = new ArrayView<>(names);

Iterator<String> first = view.iterator();
Iterator<String> second = view.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // An
~~~

Nếu Iterable vô tình giữ một iterator dùng chung rồi trả lại iterator đó cho mọi lời gọi, hai vòng lặp có thể làm dịch chuyển trạng thái của nhau. Với một nguồn dữ liệu có thể duyệt lại, việc tạo cursor độc lập thường là kỳ vọng tự nhiên của người dùng API.

## 5. Những chi phí ẩn thường bị bỏ sót

### Sao chép hoặc chuẩn bị dữ liệu

~~~java
List<String> copy = new ArrayList<>(source);
Iterator<String> iterator = copy.iterator();
~~~

copy.iterator() thường rẻ, nhưng tạo copy cần đọc và sao chép \(n\) phần tử, tốn \(O(n)\) thời gian và \(O(n)\) bộ nhớ. Nếu chỉ cần duyệt một lần và không cần snapshot, bản sao có thể là chi phí không cần thiết. Nếu cần snapshot để cô lập lượt duyệt khỏi thay đổi bên ngoài, chi phí đó có thể là lựa chọn có chủ đích.

Tương tự, sắp xếp trước khi duyệt thường tốn \(O(n\log n)\), còn lọc trước để tạo collection mới thường tốn \(O(n)\) thời gian và có thể thêm bộ nhớ \(O(n)\). Hãy tính các bước này vào thao tác thực tế mà bạn đang tối ưu.

### Dung lượng bảng băm

Một HashSet chứa ít phần tử nhưng có bảng nội bộ lớn có thể cần quét nhiều bucket trống. Khi phân tích, ghi nhận cả size và capacity; chỉ ghi số phần tử là chưa đủ để giải thích thời gian duyệt.

### Cấp phát trong từng bước

Một iterator chỉ tạo một đối tượng vẫn có thể tạo rất nhiều rác bộ nhớ nếu next() tạo wrapper, tuple hoặc bản sao mới cho mỗi phần tử. Nếu API không cần đối tượng kết quả mới, hãy trả về phần tử đang có hoặc giữ trạng thái tính toán gọn nhẹ.

### Duyệt có lọc hoặc biến đổi lazy

Giả sử iterator bỏ qua các phần tử không thỏa điều kiện. Để trả về một phần tử phù hợp, nó có thể phải đọc nhiều phần tử nguồn. Khi đó, chi phí cho mỗi phần tử được trả về không nhất thiết là hằng số. Hãy đếm tổng số phần tử nguồn đã kiểm tra, thay vì chỉ đếm số phần tử mà mã gọi nhận được.

### Xóa phần tử trong lúc duyệt

Iterator.remove() có thể có chi phí khác nhau tùy cấu trúc. Xóa khỏi ArrayList thường cần dịch các phần tử phía sau; xóa lặp lại nhiều lần có thể làm tổng chi phí tăng mạnh. Với LinkedList, xóa nút hiện tại sau khi iterator đã định vị thường chỉ cần cập nhật liên kết. Nếu thuật toán xóa nhiều phần tử, hãy đo cả thao tác xóa chứ không chỉ next().

## 6. Thay đổi collection và duyệt đồng thời

Hiệu năng chỉ là một phần của chất lượng iterator. API phải quy định rõ điều gì xảy ra khi collection thay đổi trong lúc duyệt.

Nhiều iterator của collection thông thường trong Java có cơ chế fail-fast. Nếu collection bị sửa đổi cấu trúc ngoài các thao tác được iterator cho phép, iterator có thể ném ConcurrentModificationException. Cơ chế này giúp phát hiện một số lỗi lập trình, nhưng chỉ mang tính best-effort; không được dùng nó như khóa đồng bộ hoặc bảo đảm an toàn luồng. Việc kiểm tra số lần sửa đổi thường có chi phí hằng số nhỏ trên mỗi bước, nhưng chi tiết phụ thuộc triển khai.

Một số collection đồng thời có ngữ nghĩa khác:

- Iterator của CopyOnWriteArrayList đọc trên snapshot của mảng tại thời điểm iterator được tạo. Việc tạo iterator thường chỉ lấy tham chiếu đến mảng snapshot, còn thao tác ghi phải sao chép mảng và có thể tốn \(O(n)\).
- Iterator của ConcurrentHashMap có tính weakly consistent: nó có thể phản ánh một phần thay đổi xảy ra trong lúc duyệt, không phải snapshot cố định và cũng không hoạt động theo kiểu fail-fast thông thường.

Khi thiết kế iterator riêng, hãy trả lời rõ các câu hỏi sau:

- Iterator đọc dữ liệu live hay snapshot?
- Sửa phần tử hiện có có được phản ánh trong lượt duyệt không?
- Thêm hoặc xóa phần tử trong lúc duyệt có được hỗ trợ không?
- remove() có được hỗ trợ không, và có giới hạn gọi một lần sau mỗi next() không?
- Nhiều luồng có thể dùng chung iterator hoặc cùng sửa collection không?

Đừng tuyên bố iterator thread-safe chỉ vì nó không ném ConcurrentModificationException. Nếu cần nhiều luồng duyệt đồng thời, hãy chọn cấu trúc dữ liệu và ngữ nghĩa đồng bộ phù hợp.

## 7. Đo hiệu năng đúng cách

Đo thời gian bằng một lần chạy System.nanoTime() quanh vòng lặp thường không đủ tin cậy cho thao tác rất ngắn. JIT có thể tối ưu mã sau nhiều lần chạy; kết quả còn bị ảnh hưởng bởi GC, cache CPU, tải hệ thống và cách dữ liệu được khởi tạo.

Với Java, JMH là lựa chọn phù hợp để viết microbenchmark. Ví dụ dưới đây tách thao tác tạo iterator khỏi thao tác tạo và duyệt hết danh sách:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class IteratorCostBenchmark {
    @Param({"10", "1000", "100000"})
    public int size;

    private List<Integer> values;

    @Setup(Level.Trial)
    public void setup() {
        values = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            values.add(i);
        }
    }

    @Benchmark
    public Iterator<Integer> createOnly() {
        return values.iterator();
    }

    @Benchmark
    public long createAndTraverse() {
        Iterator<Integer> iterator = values.iterator();
        long sum = 0;

        while (iterator.hasNext()) {
            sum += iterator.next();
        }

        return sum;
    }
}
~~~

Trong ví dụ:

- @Setup(Level.Trial) chuẩn bị dữ liệu ngoài phần đo của benchmark.
- createOnly() đo việc tạo iterator và trả kết quả cho JMH sử dụng.
- createAndTraverse() đo tạo iterator cùng một lượt duyệt hoàn chỉnh; giá trị tổng được trả về để kết quả phép duyệt có ý nghĩa quan sát được.
- @Param giúp so sánh danh sách nhỏ, vừa và lớn.

Khi đọc kết quả, không nên lấy thời gian createAndTraverse() chia cho size rồi xem đó là chi phí chính xác của một lần next(). Phép chia chỉ cho mức trung bình thô của toàn thao tác, bao gồm cả tạo iterator, kiểm tra điều kiện vòng lặp và cộng tổng. Muốn so sánh chi phí giữa nhiều triển khai, hãy chạy cùng kích thước dữ liệu, cùng JDK, cùng cấu hình JMH và nhiều lần fork; quan sát xu hướng thời gian theo \(n\), mức cấp phát và GC. Phần khởi tạo dữ liệu phải nằm ngoài vùng đo nếu mục tiêu là đo iterator.

Một quy trình đo hữu ích:

1. Xác định câu hỏi: cần đo tạo iterator, duyệt toàn bộ, duyệt một đoạn hay duyệt kèm xóa?
2. Chuẩn bị cùng dữ liệu và trạng thái collection trước phần đo.
3. Dùng nhiều kích thước đầu vào để thấy chi phí tăng theo \(n\).
4. Cho benchmark trả về kết quả hoặc dùng Blackhole để tránh phép tính bị loại bỏ.
5. Chạy warm-up, nhiều iteration và nhiều fork theo cấu hình JMH phù hợp.
6. So sánh thời gian, lượng cấp phát và GC; kiểm tra lại bằng workload thực tế của ứng dụng.

Kiểm thử đơn vị nên xác nhận hành vi và trường hợp biên. Không nên đặt assertion kiểu “phải hoàn tất trong 2 ms” trong unit test thông thường vì kết quả phụ thuộc môi trường chạy.

## 8. Kiểm tra chất lượng API và trường hợp biên

Trước khi kết luận iterator vừa đúng vừa hiệu quả, hãy kiểm tra:

- **Collection rỗng:** hasNext() trả false; gọi next() phải ném NoSuchElementException.
- **Một phần tử:** trả đúng phần tử một lần, sau đó hết.
- **Gọi hasNext() nhiều lần:** không làm bỏ qua hoặc tiêu thụ phần tử.
- **Hai iterator cùng nguồn:** mỗi iterator có cursor riêng nếu API hứa hỗ trợ duyệt độc lập.
- **Vị trí ListIterator:** kiểm tra chỉ số 0, size, và các chỉ số ngoài phạm vi.
- **remove():** kiểm tra gọi trước next(), gọi hai lần liên tiếp, và gọi sau khi collection bị sửa đổi.
- **Thay đổi collection:** kiểm tra đúng ngữ nghĩa đã chọn, chẳng hạn fail-fast, live view hoặc snapshot.
- **Duyệt đồng thời:** kiểm tra bằng cấu trúc dữ liệu đồng thời nếu ứng dụng có nhiều luồng; không suy luận an toàn luồng từ một lần chạy thành công.

Chất lượng API cũng thể hiện ở việc người dùng có thể dự đoán chi phí. Tên phương thức và tài liệu nên cho biết thao tác nào có thể quét dữ liệu, sao chép snapshot hoặc định vị lại cursor. Nếu hasNext() có thể thực hiện một phép tìm kiếm dài, hãy ghi rõ hoặc thiết kế lại để người gọi không bất ngờ.

## 9. Cách ra quyết định khi tối ưu

Khi một lượt duyệt chậm, hãy tìm phần chi phí chiếm ưu thế trước:

- Nếu dữ liệu rất nhỏ và duyệt lặp lại thường xuyên, chi phí tạo nhiều iterator hoặc cấp phát đối tượng có thể đáng quan tâm.
- Nếu dữ liệu lớn, tổng số bước, cache locality và công việc trong next() thường quan trọng hơn.
- Nếu collection thưa, chi phí quét bucket của bảng băm có thể giải thích thời gian duyệt.
- Nếu dùng LinkedList, hãy duyệt bằng iterator thay vì gọi get(i) trong vòng lặp.
- Nếu cần snapshot để tránh ảnh hưởng từ thay đổi bên ngoài, hãy chấp nhận và đo chi phí sao chép.
- Nếu iterator lọc hoặc biến đổi dữ liệu, hãy tính số phần tử nguồn thực sự được kiểm tra và số đối tượng được tạo.

Độ phức tạp Big-O giúp nhận ra cách thuật toán tăng theo kích thước dữ liệu, nhưng không mô tả hết hằng số thời gian, cache miss, cấp phát và GC. Hai cách duyệt cùng \(O(n)\) vẫn có thể khác nhau rõ rệt trong thực tế. Hãy dùng phân tích độ phức tạp để đặt giả thuyết, benchmark để kiểm tra giả thuyết và kiểm thử để bảo đảm ngữ nghĩa iterator không bị thay đổi khi tối ưu.

