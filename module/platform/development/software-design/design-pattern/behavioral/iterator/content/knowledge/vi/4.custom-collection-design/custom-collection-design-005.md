# Chọn lớp iterator lồng nhau hoặc lớp iterator độc lập

## Mục tiêu bài học

Khi thiết kế một tập hợp tùy chỉnh trong Java, lớp tập hợp thường chịu trách nhiệm lưu trữ và quản lý phần tử, còn iterator chịu trách nhiệm giữ trạng thái của một lượt duyệt. Ta có thể đặt lớp iterator bên trong lớp tập hợp hoặc thiết kế nó thành một lớp độc lập.

Mẫu Iterator giúp mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Lựa chọn vị trí đặt lớp iterator ảnh hưởng đến quyền truy cập dữ liệu, mức độ phụ thuộc giữa các lớp, khả năng tái sử dụng và cách kiểm thử.

Sau bài này, bạn có thể:

- Phân biệt lớp lồng nhau không tĩnh, lớp lồng nhau tĩnh và lớp iterator độc lập.
- Chọn vị trí đặt iterator dựa trên mức độ gắn bó với cấu trúc lưu trữ.
- Cài đặt tập hợp tùy chỉnh trả về iterator mới cho mỗi lượt duyệt.
- Tách một thuật toán duyệt có thể tái sử dụng thành lớp iterator độc lập.
- Đánh giá các vấn đề về đóng gói, vòng đời, sửa đổi collection và kiểm thử.

Các ví dụ dùng Java 11 trở lên. Khi ghép từng đoạn vào lớp hoàn chỉnh, hãy bổ sung import từ `java.util` hoặc các package được nêu trong ví dụ.

## 1. Vai trò của hai lớp

Một tập hợp tùy chỉnh thường có hai trách nhiệm khác nhau:

- **Tập hợp** quản lý dữ liệu: thêm phần tử, lưu trữ, kiểm tra kích thước và bảo vệ các bất biến của cấu trúc.
- **Iterator** quản lý một lượt duyệt: vị trí hiện tại, phần tử tiếp theo, điều kiện kết thúc và những thao tác mà hợp đồng iterator cho phép.

Ví dụ, một tập hợp lưu số nguyên trong mảng có thể cần một iterator giữ chỉ số hiện tại. Mỗi lần gọi `iterator()`, tập hợp tạo một đối tượng iterator mới. Các iterator có con trỏ riêng nên có thể duyệt cùng một tập hợp độc lập với nhau.

Câu hỏi thiết kế không chỉ là “đặt lớp ở file nào?”. Điều cần quyết định là iterator có cần biết trực tiếp cách tập hợp lưu trữ dữ liệu hay không, và quy tắc duyệt đó có hữu ích ngoài tập hợp hiện tại hay không.

## 2. Iterator lồng nhau không tĩnh

Lớp lồng nhau không tĩnh (inner class) được khai báo bên trong lớp tập hợp và gắn với một đối tượng tập hợp cụ thể. Nó có thể truy cập trực tiếp các thành viên, kể cả trường `private`, của đối tượng bên ngoài.

Cách này phù hợp khi iterator cần đọc cấu trúc lưu trữ nội bộ mà không muốn tập hợp phải công khai các phương thức truy cập chỉ dành cho việc duyệt.

### Ví dụ: tập hợp số nguyên dùng mảng

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntSequence implements Iterable<Integer> {
    private int[] elements = new int[4];
    private int size;
    private int modCount;

    public void add(int value) {
        if (size == elements.length) {
            elements = Arrays.copyOf(elements, elements.length * 2);
        }

        elements[size++] = value;
        modCount++;
    }

    public int size() {
        return size;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Itr();
    }

    private final class Itr implements Iterator<Integer> {
        private int cursor;
        private final int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new java.util.ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < size;
        }

        @Override
        public Integer next() {
            checkForComodification();

            if (cursor >= size) {
                throw new NoSuchElementException();
            }

            return elements[cursor++];
        }
    }
}
~~~

Lớp `Itr` truy cập trực tiếp `elements`, `size` và `modCount`. Các trường này vẫn là `private`; tập hợp không cần thêm getter công khai chỉ để iterator đọc dữ liệu.

Cách dùng:

~~~java
IntSequence sequence = new IntSequence();
sequence.add(10);
sequence.add(20);
sequence.add(30);

for (int value : sequence) {
    System.out.println(value);
}
~~~

Vòng for-each hoạt động vì `IntSequence` triển khai `Iterable<Integer>`. Java gọi `iterator()`, sau đó sử dụng `hasNext()` và `next()` để duyệt.

### Ưu điểm

- Iterator truy cập được trạng thái nội bộ mà không làm lộ cấu trúc lưu trữ ra API công khai.
- Mã của tập hợp và mã duyệt nằm gần nhau, thuận tiện khi cấu trúc dữ liệu thay đổi.
- Có thể giới hạn iterator ở mức `private` nếu người dùng chỉ cần nhận `Iterator<E>` qua `iterator()`.
- Mỗi đối tượng iterator có trạng thái riêng, không cần lưu con trỏ duyệt dùng chung trong tập hợp.

### Điểm cần cân nhắc

Một inner class không tĩnh giữ tham chiếu ngầm tới đối tượng bên ngoài. Điều này hợp lý khi iterator cần dùng trực tiếp dữ liệu của tập hợp, nhưng cũng có nghĩa là iterator giữ tập hợp đó còn sống trong suốt vòng đời của nó.

Iterator cũng gắn chặt với cách cài đặt tập hợp. Nếu thuật toán duyệt có thể dùng cho nhiều nguồn dữ liệu, đặt toàn bộ thuật toán bên trong một inner class có thể khiến việc tái sử dụng khó hơn.

Không nên biến mọi lớp hỗ trợ thành inner class chỉ vì chúng có liên quan đến tập hợp. Hãy đặt bên trong khi quan hệ sở hữu và nhu cầu truy cập dữ liệu nội bộ thực sự cần thiết.

## 3. Lớp lồng nhau tĩnh

Một lớp lồng nhau tĩnh (static nested class) cũng được khai báo trong lớp tập hợp, nhưng không giữ tham chiếu ngầm tới đối tượng bên ngoài. Nếu cần đọc dữ liệu của một tập hợp cụ thể, nó phải nhận tham chiếu đó một cách tường minh.

Ví dụ, có thể thay `Itr` ở trên bằng dạng sau:

~~~java
private static final class Itr implements Iterator<Integer> {
    private final IntSequence owner;
    private int cursor;
    private final int expectedModCount;

    private Itr(IntSequence owner) {
        this.owner = owner;
        this.expectedModCount = owner.modCount;
    }

    private void checkForComodification() {
        if (expectedModCount != owner.modCount) {
            throw new java.util.ConcurrentModificationException();
        }
    }

    @Override
    public boolean hasNext() {
        checkForComodification();
        return cursor < owner.size;
    }

    @Override
    public Integer next() {
        checkForComodification();

        if (cursor >= owner.size) {
            throw new NoSuchElementException();
        }

        return owner.elements[cursor++];
    }
}
~~~

Phương thức tạo iterator khi đó trả về:

~~~java
@Override
public Iterator<Integer> iterator() {
    return new Itr(this);
}
~~~

Lớp static nested vẫn có thể truy cập thành viên `private` của lớp bao ngoài thông qua tham chiếu `owner`. Khác biệt chính là mối liên hệ với đối tượng tập hợp được thể hiện rõ trong constructor và các trường của iterator.

Chọn lớp lồng nhau tĩnh khi muốn giữ lớp iterator ở gần tập hợp về mặt tổ chức mã, nhưng không cần tham chiếu ngầm tới đối tượng ngoài. Cách này cũng giúp người đọc nhận ra rõ ràng iterator đang thao tác trên đối tượng tập hợp nào.

## 4. Lớp iterator độc lập

Lớp iterator độc lập được khai báo bên ngoài lớp tập hợp. Nó có thể là lớp top-level trong cùng package hoặc trong package riêng. Nếu lớp độc lập cần đọc dữ liệu của tập hợp, thiết kế phải cung cấp một ranh giới truy cập rõ ràng.

Có hai tình huống phổ biến:

1. Iterator độc lập cần đọc một nguồn dữ liệu cụ thể. Khi đó, hãy truyền vào một giao diện hoặc một đối tượng nguồn với những thao tác tối thiểu cần thiết, thay vì mở rộng API công khai của tập hợp chỉ để phục vụ iterator.
2. Iterator thực hiện một thuật toán duyệt có thể tái sử dụng trên nhiều nguồn. Khi đó, hãy truyền vào một `Iterator<E>` hoặc `Iterable<E>` có sẵn. Lớp độc lập không cần biết cấu trúc lưu trữ.

Ví dụ thứ hai phù hợp với một iterator lọc phần tử theo điều kiện.

### Ví dụ: FilteringIterator độc lập

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

final class FilteringIterator<E> implements Iterator<E> {
    private final Iterator<? extends E> source;
    private final Predicate<? super E> predicate;

    private E nextValue;
    private boolean ready;
    private boolean finished;

    FilteringIterator(
            Iterator<? extends E> source,
            Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepare() {
        if (ready || finished) {
            return;
        }

        while (source.hasNext()) {
            E candidate = source.next();

            if (predicate.test(candidate)) {
                nextValue = candidate;
                ready = true;
                return;
            }
        }

        finished = true;
    }

    @Override
    public boolean hasNext() {
        prepare();
        return ready;
    }

    @Override
    public E next() {
        prepare();

        if (!ready) {
            throw new NoSuchElementException();
        }

        E result = nextValue;
        nextValue = null;
        ready = false;
        return result;
    }
}
~~~

Dùng iterator này với một nguồn bất kỳ:

~~~java
List<String> names =
        Arrays.asList("An", null, "Bình", "Chi", null);

Iterator<String> filtered = new FilteringIterator<>(
        names.iterator(),
        name -> name == null || name.startsWith("C")
);

while (filtered.hasNext()) {
    System.out.println(filtered.next());
}
~~~

Ví dụ giữ lại phần tử `null` và các tên bắt đầu bằng chữ “C”. `FilteringIterator` không biết nguồn là `ArrayList`, `LinkedList` hay một tập hợp tùy chỉnh. Nó chỉ phụ thuộc vào hợp đồng `Iterator` và `Predicate`.

Lớp sử dụng hai cờ `ready` và `finished` để quản lý trạng thái đệm. Đây là chi tiết quan trọng: `nextValue` có thể là `null`, vì vậy không thể dùng `nextValue == null` để suy ra rằng chưa chuẩn bị được phần tử. Cờ `ready` cho biết có phần tử đang chờ, kể cả khi giá trị phần tử là `null`.

Trong ví dụ, `remove()` không được ghi đè nên sử dụng hành vi mặc định của `Iterator`, tức ném `UnsupportedOperationException`. Nếu thuật toán lọc cần hỗ trợ xóa, phải xác định rõ xóa phần tử từ nguồn có được hỗ trợ hay không và thiết kế hợp đồng tương ứng; không nên tự động giả định iterator nào cũng xóa được.

### Ưu điểm

- Có thể tái sử dụng thuật toán trên nhiều nguồn dữ liệu.
- Có thể kiểm thử độc lập bằng các iterator giả hoặc collection nhỏ.
- Giảm sự phụ thuộc vào cấu trúc lưu trữ cụ thể.
- Có thể đưa thuật toán duyệt thành một thành phần riêng nếu nó đủ ý nghĩa trong API của ứng dụng.

### Điểm cần cân nhắc

- Nếu iterator cần truy cập trực tiếp các trường `private` của tập hợp, lớp độc lập sẽ cần một giao diện truy cập hoặc một thiết kế nguồn dữ liệu khác.
- Nếu tạo nhiều getter chỉ để iterator độc lập đọc dữ liệu, tập hợp có thể vô tình để lộ chi tiết triển khai.
- Lớp công khai độc lập làm tăng bề mặt API và tạo thêm một kiểu cần duy trì tương thích.
- Nếu thuật toán chỉ có ý nghĩa với một cấu trúc dữ liệu cụ thể, tách riêng có thể khiến mã phải truyền qua nhiều tham số và lớp trung gian.

## 5. So sánh các lựa chọn

| Tiêu chí | Inner class không tĩnh | Static nested class | Iterator độc lập |
|---|---|---|---|
| Truy cập trường private của tập hợp | Trực tiếp qua đối tượng ngoài | Qua tham chiếu tập hợp được truyền vào | Cần API hoặc nguồn được truyền vào |
| Tham chiếu ngầm tới tập hợp | Có | Không | Không |
| Gắn bó với một cấu trúc lưu trữ | Thường cao | Thường cao | Có thể thấp nếu dựa trên Iterator/Iterable |
| Tái sử dụng thuật toán trên nhiều nguồn | Khó hơn | Có thể, nếu thiết kế tổng quát | Thuận lợi |
| Tổ chức mã | Nằm trong lớp tập hợp | Nằm trong lớp tập hợp | Nằm ngoài lớp tập hợp |
| Phạm vi hiển thị | Có thể private | Có thể private | Có thể package-private hoặc public |

Không có lựa chọn nào tốt nhất trong mọi trường hợp. Hãy chọn theo quan hệ giữa iterator và nguồn dữ liệu, phạm vi tái sử dụng và mức độ phức tạp mà API cần thể hiện.

## 6. Quy tắc chọn lớp iterator

Có thể dùng quy trình sau để quyết định:

**Bước 1: Iterator có cần truy cập trực tiếp cấu trúc nội bộ không?**

Nếu iterator cần đọc mảng, nút cây, con trỏ hoặc các trường nội bộ khác, inner class thường là lựa chọn gọn. Nếu không muốn có tham chiếu ngầm tới tập hợp, cân nhắc static nested class với tham chiếu được truyền rõ ràng.

**Bước 2: Thuật toán duyệt có dùng được cho nhiều nguồn không?**

Nếu thuật toán chỉ lọc, ánh xạ, ghép hoặc biến đổi một iterator có sẵn, lớp độc lập thường dễ tái sử dụng hơn. Hãy phụ thuộc vào giao diện `Iterator` thay vì kiểu tập hợp cụ thể.

**Bước 3: Có cần công khai lớp iterator như một phần API không?**

Phần lớn người dùng chỉ cần nhận `Iterator<E>` từ `iterator()`. Lớp triển khai có thể là `private` hoặc package-private. Chỉ công khai kiểu iterator cụ thể nếu người gọi thực sự cần những khả năng bổ sung mà giao diện chuẩn không thể hiện.

**Bước 4: Trạng thái duyệt thuộc về ai?**

Con trỏ duyệt thuộc về từng đối tượng iterator. Không đặt một chỉ số dùng chung trong tập hợp nếu muốn hỗ trợ nhiều lượt duyệt độc lập. Dữ liệu nguồn có thể được chia sẻ, nhưng trạng thái tiến của mỗi iterator phải riêng biệt.

**Bước 5: Xác định hành vi khi nguồn thay đổi.**

Nếu tập hợp cho phép sửa đổi cấu trúc trong lúc duyệt, hãy chọn và ghi rõ ngữ nghĩa: fail-fast, snapshot, weakly consistent hoặc một hợp đồng khác phù hợp với cấu trúc. Vị trí đặt lớp iterator không tự quyết định chính sách đồng thời.

## 7. Các nguyên tắc triển khai cần giữ

Dù chọn lớp lồng nhau hay lớp độc lập, iterator phải tuân thủ hợp đồng Java:

- `hasNext()` trả về `true` khi còn phần tử tiếp theo và không làm mất phần tử.
- `next()` trả về phần tử tiếp theo, cập nhật trạng thái đúng một lần và ném `NoSuchElementException` nếu đã hết.
- Giá trị `null` có thể là phần tử hợp lệ nếu nguồn cho phép. Không dùng `null` làm tín hiệu kết thúc.
- Mỗi lời gọi `iterator()` thường tạo một iterator mới với trạng thái duyệt riêng.
- `remove()` là thao tác tùy chọn. Chỉ hỗ trợ khi tập hợp có thể thực hiện nó theo hợp đồng rõ ràng.
- Nếu iterator dùng cơ chế fail-fast, bộ đếm thay đổi cấu trúc như `modCount` chỉ là cách phát hiện lỗi sử dụng best-effort, không phải khóa đồng bộ.
- Không để mã bên ngoài sửa trực tiếp mảng hoặc nút nội bộ của tập hợp; việc này có thể phá vỡ bất biến và khiến iterator không thể đảm bảo hành vi.

Một iterator có thể giữ tham chiếu tới tập hợp trong toàn bộ vòng đời của nó. Với tập hợp lớn hoặc iterator tồn tại lâu, hãy cân nhắc điều đó khi quản lý vòng đời đối tượng. Nếu dùng snapshot, cần cân nhắc chi phí sao chép dữ liệu và thời điểm snapshot được tạo.

## 8. Kiểm thử và trường hợp biên

Hãy kiểm thử hành vi quan sát được từ API, không chỉ kiểm thử lớp iterator riêng lẻ.

| Trường hợp | Điều cần xác nhận |
|---|---|
| Tập hợp rỗng | `hasNext()` trả về false; `next()` ném `NoSuchElementException` |
| Tập hợp có một phần tử | Phần tử được trả về đúng một lần |
| Nhiều phần tử | Duyệt đúng thứ tự theo hợp đồng |
| Hai iterator trên cùng tập hợp | Tiến độ của iterator thứ nhất không làm thay đổi tiến độ iterator thứ hai |
| Phần tử null | Giá trị null được trả về như dữ liệu nếu nguồn cho phép |
| Gọi hasNext() nhiều lần | Không làm thay đổi vị trí hiện tại |
| Sửa đổi cấu trúc khi đang duyệt | Hành vi đúng với chính sách đã chọn |
| Lọc không có phần tử phù hợp | Iterator lọc kết thúc đúng và next() ném ngoại lệ |
| Lọc có phần tử null | Trạng thái đệm vẫn phân biệt được null với không có phần tử |

Ví dụ kiểm thử hai iterator độc lập:

~~~java
IntSequence sequence = new IntSequence();
sequence.add(4);
sequence.add(8);

Iterator<Integer> first = sequence.iterator();
Iterator<Integer> second = sequence.iterator();

System.out.println(first.next());  // 4
System.out.println(first.next());  // 8

System.out.println(second.next()); // 4
~~~

Iterator thứ hai bắt đầu từ đầu dù iterator thứ nhất đã duyệt hết. Nếu cả hai dùng chung một con trỏ nằm trong `IntSequence`, ví dụ này sẽ không hoạt động đúng.

Với ví dụ fail-fast của `IntSequence`, có thể kiểm tra rằng thêm phần tử sau khi tạo iterator làm lần gọi tiếp theo tới `hasNext()` hoặc `next()` phát hiện thay đổi cấu trúc. Không nên xem đó là kiểm thử đồng bộ đa luồng; nó chỉ xác nhận chính sách fail-fast trong cách dùng thông thường.

## 9. Những lỗi thiết kế thường gặp

- **Lưu cursor trong tập hợp:** các iterator dùng chung trạng thái, khiến hai lượt duyệt can thiệp lẫn nhau.
- **Công khai lớp iterator mà không có nhu cầu API:** tăng số kiểu mà người dùng phải hiểu và duy trì.
- **Tạo getter công khai chỉ để iterator độc lập đọc trường private:** làm lộ chi tiết lưu trữ không cần thiết.
- **Tách lớp quá sớm:** thuật toán đơn giản và chỉ dùng cho một cấu trúc có thể dễ hiểu hơn khi nằm trong lớp lồng nhau private.
- **Dùng null để biểu diễn hết phần tử:** không thể phân biệt dữ liệu null hợp lệ với trạng thái kết thúc.
- **Nhầm fail-fast với thread-safe:** phát hiện một số thay đổi cấu trúc không có nghĩa là truy cập đồng thời an toàn.
- **Không xác định hỗ trợ remove():** người gọi có thể kỳ vọng một thao tác mà iterator không thực hiện được.

## Tự đánh giá

1. Khi iterator cần đọc trực tiếp mảng private của tập hợp, vì sao inner class là lựa chọn tự nhiên?
2. Static nested class khác inner class không tĩnh ở điểm nào về tham chiếu tới đối tượng ngoài?
3. Khi một thuật toán lọc có thể dùng cho nhiều nguồn dữ liệu, vì sao lớp iterator độc lập nhận một `Iterator<E>` thường phù hợp?
4. Vì sao không nên lưu cursor duyệt dùng chung trong tập hợp?
5. Khi nào nên giữ lớp iterator ở mức private thay vì công khai nó như một kiểu API?
6. Lớp iterator độc lập nên làm gì nếu cần truy cập dữ liệu nội bộ mà không muốn làm lộ cấu trúc lưu trữ?

**Gợi ý trả lời:** Inner class không tĩnh có thể truy cập trực tiếp thành viên của đối tượng tập hợp bao ngoài và giữ tham chiếu ngầm tới đối tượng đó. Static nested class không có tham chiếu ngầm; nó cần nhận rõ đối tượng tập hợp nếu cần đọc trạng thái. Iterator lọc có thể tái sử dụng nếu chỉ phụ thuộc vào giao diện `Iterator<E>`. Cursor phải thuộc từng iterator để các lượt duyệt độc lập. Giữ lớp private khi người dùng chỉ cần giao diện `Iterator<E>`; nếu lớp độc lập cần dữ liệu nội bộ, hãy truyền vào một nguồn hoặc giao diện tối thiểu thay vì mở các trường lưu trữ ra API công khai.
