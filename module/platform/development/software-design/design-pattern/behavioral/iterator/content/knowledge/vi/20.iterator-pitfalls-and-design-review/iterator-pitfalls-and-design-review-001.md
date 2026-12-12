# Rò rỉ mảng hoặc nút nội bộ làm mất đóng gói tập hợp

*Chương: Lỗi thường gặp và tiêu chí đánh giá thiết kế*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator cho phép mã sử dụng duyệt tuần tự các phần tử mà không cần biết tập hợp lưu dữ liệu bằng mảng, danh sách liên kết hay cấu trúc nào khác. Mục tiêu đóng gói chỉ đạt được khi API giữ kín biểu diễn nội bộ. Nếu một lớp trả trực tiếp mảng nền, nút liên kết hoặc tham chiếu có thể sửa đổi đến cấu trúc riêng, mã bên ngoài có thể thay đổi dữ liệu mà không đi qua các quy tắc của tập hợp.

Rò rỉ biểu diễn nội bộ làm tăng liên kết giữa client và implementation, cho phép phá vỡ bất biến dữ liệu, tạo lỗi khó tái hiện và khiến việc thay đổi cấu trúc lưu trữ trở nên khó khăn. Iterator nên trả về phần tử theo hợp đồng công khai, không để lộ cách phần tử được nối hoặc đặt trong bộ nhớ.

Các ví dụ dùng `List.copyOf` (Java 10 trở lên) và `record` (Java 16 trở lên). Những đoạn mã kiểm thử sử dụng JUnit 5; phần khai báo `import` được lược bỏ khi không ảnh hưởng đến nội dung minh họa.

## 1. Đóng gói tập hợp có nghĩa là gì?

Một tập hợp quản lý dữ liệu thường phải duy trì một số bất biến. Với danh sách liên kết đơn, các bất biến có thể gồm:

- `head` trỏ đến nút đầu tiên; nếu danh sách rỗng thì `head` và `tail` đều là `null`.
- `tail` trỏ đến nút cuối cùng và `tail.next` luôn là `null`.
- `size` bằng số nút có thể đi tới từ `head`.
- Không có chu trình ngoài ý muốn trong chuỗi liên kết.
- Mọi thao tác thêm, xóa hoặc thay thế đều cập nhật các trường liên quan một cách nhất quán.

Với tập hợp dùng mảng, các bất biến có thể là `0 <= size <= elements.length`, các vị trí từ `0` đến `size - 1` chứa dữ liệu hợp lệ, còn các vị trí sau đó không được xem là phần tử của tập hợp.

Đóng gói có nghĩa lớp tập hợp sở hữu trách nhiệm bảo vệ những bất biến này. Client chỉ sử dụng các thao tác đã công bố như `add`, `remove`, `size`, `get` hoặc `iterator`. Nếu client có thể cầm trực tiếp mảng hoặc nút nội bộ, lớp tập hợp mất quyền kiểm soát việc dữ liệu bị thay đổi như thế nào.

```mermaid
flowchart LR
    Client["Mã sử dụng"] -->|"Iterable / Iterator / API nghiệp vụ"| API["Hợp đồng công khai"]
    API --> Collection["Tập hợp"]
    Collection --> Storage["Mảng hoặc các nút nội bộ"]
    Client -. "không được giữ tham chiếu" .-> Storage
```

Ranh giới này cho phép thay mảng bằng danh sách liên kết, hoặc thay đổi cách quản lý nút, mà client vẫn làm việc với cùng hợp đồng duyệt.

## 2. Rò rỉ mảng nền qua getter

Một lỗi thường gặp là trả trực tiếp mảng riêng tư từ getter:

```java
final class IntBuffer {
    private final int[] values;

    IntBuffer(int... initialValues) {
        this.values = initialValues.clone();
    }

    public int[] getValues() {
        return values; // lỗi: trả tham chiếu đến mảng nội bộ
    }
}
```

Client có thể thay đổi nội dung của tập hợp mà không gọi bất kỳ phương thức nào của `IntBuffer`:

```java
IntBuffer buffer = new IntBuffer(10, 20, 30);
int[] exposed = buffer.getValues();
exposed[0] = 999;

System.out.println(buffer.getValues()[0]); // 999
```

Lớp `IntBuffer` không còn kiểm soát việc cập nhật. Nếu sau này nó cần kiểm tra giá trị không âm, ghi log thay đổi, đồng bộ giữa các luồng hoặc thông báo cho listener, client có thể bỏ qua toàn bộ quy tắc đó bằng cách sửa mảng được trả về.

Một cách sửa phù hợp là trả về bản sao:

```java
public int[] getValues() {
    return values.clone();
}
```

Mỗi lần gọi getter, client nhận một mảng khác. Thay đổi mảng nhận được không ảnh hưởng đến mảng nền:

```java
IntBuffer buffer = new IntBuffer(10, 20, 30);
int[] copy = buffer.getValues();
copy[0] = 999;

System.out.println(buffer.getValues()[0]); // 10
```

Với mảng phần tử nguyên thủy như `int[]`, `clone()` sao chép toàn bộ giá trị. Với mảng chứa tham chiếu như `Task[]`, `clone()` chỉ tạo mảng mới nhưng vẫn giữ cùng tham chiếu đến các đối tượng `Task`. Client không thể thay vị trí trong mảng nội bộ, nhưng vẫn có thể thay đổi trạng thái các đối tượng được tham chiếu nếu chúng mutable.

## 3. Sao chép nông và sao chép sâu

Phải phân biệt bảo vệ cấu trúc mảng với bảo vệ trạng thái các phần tử.

```java
final class Task {
    private String title;

    Task(String title) {
        this.title = title;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String title) {
        this.title = title;
    }
}

final class TaskBoard {
    private final Task[] tasks;

    TaskBoard(Task[] tasks) {
        this.tasks = tasks.clone();
    }

    public Task[] getTasks() {
        return tasks.clone();
    }
}
```

`TaskBoard` đã sao chép mảng ở cả đầu vào lẫn đầu ra, nhưng các phần tử vẫn là những đối tượng `Task` có thể sửa đổi:

```java
Task original = new Task("Write tests");
TaskBoard board = new TaskBoard(new Task[] { original });

Task[] returned = board.getTasks();
returned[0].rename("Changed task");  // sửa đối tượng mà mảng nội bộ cùng tham chiếu
returned[0] = new Task("Other task"); // không thay phần tử trong mảng nội bộ
```

Nếu hợp đồng yêu cầu client không được thay đổi cả trạng thái phần tử, có một số lựa chọn:

- Dùng các đối tượng bất biến (immutable), không cung cấp setter hoặc phương thức thay đổi trạng thái.
- Trả về DTO hoặc bản sao giá trị mới cho từng phần tử.
- Chỉ công bố các phương thức đọc cần thiết thay vì trả đối tượng mutable.
- Nếu miền nghiệp vụ cho phép, cung cấp các thao tác cập nhật có kiểm soát trên chính tập hợp.

Ví dụ chuyển thành snapshot các giá trị bất biến:

```java
record TaskView(String title) {}

public List<TaskView> getTaskViews() {
    List<TaskView> result = new ArrayList<>();
    for (Task task : tasks) {
        result.add(new TaskView(task.getTitle()));
    }
    return List.copyOf(result);
}
```

`TaskView` là record bất biến theo cách sử dụng thông thường; `List.copyOf` tạo danh sách không sửa đổi. Cả cấu trúc danh sách trả về lẫn các giá trị `TaskView` đều không cho client sửa trạng thái của `TaskBoard`.

Không phải lúc nào cũng cần sao chép sâu. Sao chép sâu có thể tốn thời gian, bộ nhớ và khó xác định ranh giới khi đồ thị đối tượng có tham chiếu vòng hoặc chia sẻ đối tượng. Hãy chọn chính sách sao chép theo hợp đồng: cần bảo vệ mảng, bảo vệ cấu trúc collection hay bảo vệ cả trạng thái của phần tử.

## 4. Rò rỉ nút liên kết nội bộ

Với danh sách liên kết, việc công khai lớp `Node` hoặc trả về nút đầu tiên làm lộ cách biểu diễn dữ liệu:

```java
// Thiết kế có vấn đề: Node là kiểu công khai và next có thể bị sửa.
public final class Node<E> {
    public E value;
    public Node<E> next;
}

public Node<E> getHead() {
    return head;
}
```

Client có thể thay đổi liên kết, bỏ qua một phần danh sách hoặc tạo chu trình:

```java
Node<String> first = list.getHead();
first.next = null; // làm mất các nút còn lại khỏi chuỗi liên kết
```

Nếu client có thể thay `next`, nó có thể phá vỡ `size`, `tail`, thứ tự phần tử và các thao tác duyệt. Nếu client giữ một tham chiếu đến nút đã bị xóa, tham chiếu đó vẫn tồn tại và có thể tiếp tục quan sát hoặc sửa dữ liệu mà lớp tập hợp cho rằng đã loại bỏ.

Ngay cả khi các trường của `Node` là `private`, việc trả về chính đối tượng nút vẫn có thể làm lộ cấu trúc qua getter, setter hoặc các phương thức công khai khác. Chỉ đổi modifier không giải quyết được vấn đề nếu client vẫn có thể đi từ nút này sang nút khác.

## 5. Giữ Node là chi tiết triển khai riêng tư

Một danh sách liên kết tự cài đặt nên giữ lớp nút và các tham chiếu đầu/cuối ở phạm vi riêng tư. API công khai trả về giá trị phần tử thông qua iterator:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class LinkedSequence<E> implements Iterable<E> {
    private static final class Node<E> {
        private final E value;
        private Node<E> next;

        private Node(E value) {
            this.value = value;
        }
    }

    private Node<E> head;
    private Node<E> tail;
    private int size;

    public int size() {
        return size;
    }

    public void add(E value) {
        Node<E> node = new Node<>(value);
        if (head == null) {
            head = node;
        } else {
            tail.next = node;
        }
        tail = node;
        size++;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private Node<E> current = head;

            @Override
            public boolean hasNext() {
                return current != null;
            }

            @Override
            public E next() {
                if (current == null) {
                    throw new NoSuchElementException();
                }
                E value = current.value;
                current = current.next;
                return value;
            }
        };
    }
}
```

Client chỉ nhìn thấy `LinkedSequence<E>` và `Iterator<E>`. Nó không thể tham chiếu đến `Node<E>`, không thể thay `next`, và không cần biết danh sách liên kết đơn hoạt động ra sao.

```java
LinkedSequence<String> sequence = new LinkedSequence<>();
sequence.add("alpha");
sequence.add("beta");

for (String value : sequence) {
    System.out.println(value);
}
```

Iterator giữ tham chiếu nội bộ đến nút hiện tại nhưng chỉ trả `E`. Đây là ranh giới quan trọng: trạng thái điều hướng thuộc về iterator, còn dữ liệu nút vẫn do tập hợp sở hữu.

Iterator minh họa này chỉ đọc và chưa định nghĩa chính sách khi collection thay đổi trong lúc duyệt hoặc khi nhiều luồng truy cập. Một implementation thực tế cần công bố rõ chính sách đó, chẳng hạn fail-fast, snapshot hoặc yêu cầu đồng bộ.

Ví dụ trên minh họa việc đóng gói nút và duyệt chỉ đọc. Nếu cần hỗ trợ xóa qua iterator, hãy triển khai `remove()` với quy tắc trạng thái rõ ràng và cập nhật `head`, `tail`, `size` bên trong tập hợp. Không cần trả đối tượng `Node` ra ngoài để hỗ trợ thao tác đó.

## 6. Iterator không nên trả về node hoặc con trỏ nội bộ

Một lỗi khác là viết iterator có kiểu phần tử là `Node<E>` thay vì `E`:

```java
// Không nên công khai iterator kiểu này:
Iterator<Node<E>> iteratorNodes();
```

Khi client nhận `Node<E>`, nó biết danh sách có nút, có liên kết và có thể cố sử dụng những chi tiết đó. Nếu `Node` có phương thức `getNext()`, client có thể tự đi qua cấu trúc. Nếu node mutable, client có thể thay đổi dữ liệu. Nếu sau này tập hợp chuyển sang mảng, cây hoặc nguồn dữ liệu từ xa, API cũ trở thành trở ngại.

Hãy công bố iterator trả về phần tử miền nghiệp vụ:

```java
Iterator<E> iterator();
```

Nếu client cần thông tin vị trí, hãy cung cấp đúng thông tin ở mức API, chẳng hạn `IndexedValue<E>` bất biến hoặc phương thức truy vấn theo chỉ số. Không nên buộc client suy ra vị trí từ con trỏ nội bộ hoặc tự duyệt các liên kết.

Tương tự, không nên trả về `Spliterator<Node<E>>`, `Stream<Node<E>>` hoặc một mảng `Node<E>[]` nếu mục tiêu là giữ kín biểu diễn. Các API duyệt khác cũng cần giữ cùng ranh giới đóng gói như `Iterator`.

## 7. Unmodifiable view không giống defensive copy

Java cung cấp `Collections.unmodifiableList(source)` để tạo một view không cho sửa đổi thông qua view đó. Tuy nhiên, view vẫn liên kết với collection nguồn. Nếu mã khác thay đổi `source`, client đọc view có thể thấy thay đổi đó.

```java
List<String> source = new ArrayList<>(Arrays.asList("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]

view.add("D"); // UnsupportedOperationException
```

View bảo vệ quyền sửa đổi qua tham chiếu `view`, nhưng không tách client khỏi vòng đời và thay đổi của `source`. Nó hữu ích khi muốn cung cấp quyền đọc trên một collection vẫn được chủ sở hữu cập nhật.

Nếu cần snapshot cấu trúc tại thời điểm tạo, hãy sao chép rồi bọc hoặc dùng API tạo bản sao không sửa đổi:

```java
List<String> snapshot = List.copyOf(source);
source.add("D");

System.out.println(snapshot); // [A, B, C]
System.out.println(source);   // [A, B, C, D]
```

`List.copyOf` được hỗ trợ từ Java 10, trả về danh sách không sửa đổi và không phản ánh các thay đổi cấu trúc sau đó của nguồn. Đây vẫn là sao chép nông: nếu phần tử là đối tượng mutable, snapshot và nguồn có thể cùng tham chiếu đến đối tượng đó. Ngoài ra, `List.copyOf` không chấp nhận phần tử `null`.

| Cách trả dữ liệu | Client có thể sửa cấu trúc kết quả? | Thay đổi cấu trúc nguồn sau đó có xuất hiện? | Đối tượng phần tử mutable |
|---|---|---|---|
| Trả trực tiếp collection nội bộ | Có thể | Có, vì cùng đối tượng | Có thể sửa trực tiếp |
| `Collections.unmodifiableList(source)` | Không qua view | Có, vì là view | Vẫn có thể sửa nếu phần tử mutable |
| `new ArrayList<>(source)` | Có | Không, cấu trúc danh sách là bản sao | Vẫn có thể sửa nếu phần tử mutable |
| `List.copyOf(source)` | Không | Không, cấu trúc là snapshot | Vẫn là sao chép nông |
| Tạo DTO/giá trị bất biến cho từng phần tử | Tùy loại wrapper | Không nếu snapshot độc lập | Bản thân giá trị trả về không cho sửa |

Chọn cách trả về dựa trên hợp đồng mong muốn: view đọc luôn cập nhật, bản sao cấu trúc có thể chỉnh sửa, snapshot không sửa đổi, hay snapshot sâu với giá trị bất biến.

## 8. Sao chép đầu vào cũng quan trọng

Đóng gói có thể bị phá vỡ ngay khi khởi tạo nếu constructor giữ lại tham chiếu đến mảng hoặc collection do caller cung cấp:

```java
final class NumberSet {
    private final int[] values;

    NumberSet(int[] values) {
        this.values = values; // lỗi: caller vẫn giữ mảng gốc
    }
}
```

Caller có thể sửa mảng sau khi constructor chạy:

```java
int[] input = { 1, 2, 3 };
NumberSet numbers = new NumberSet(input);
input[0] = 100;
```

Để sở hữu dữ liệu đầu vào, constructor cần sao chép:

```java
NumberSet(int[] values) {
    this.values = values.clone();
}
```

Với `Collection<E>`, có thể tạo bản sao cấu trúc bằng `new ArrayList<>(input)` hoặc `List.copyOf(input)` tùy hợp đồng về khả năng sửa đổi và `null`. Nếu các phần tử mutable và cần tách biệt trạng thái, phải có chiến lược sao chép phần tử hoặc dùng kiểu bất biến.

Quy tắc áp dụng ở cả hai chiều:

- Không giữ lại tham chiếu mutable của caller nếu lớp cần toàn quyền sở hữu dữ liệu.
- Không trả trực tiếp tham chiếu mutable đến trạng thái nội bộ nếu client không được phép sửa.
- Xác định rõ bản sao là nông hay sâu và ghi rõ điều đó trong hợp đồng API.

## 9. Hệ quả khi biểu diễn nội bộ bị rò rỉ

Rò rỉ mảng hoặc node không chỉ là vấn đề phong cách. Nó có những hệ quả thiết kế và vận hành cụ thể:

### 9.1. Phá vỡ bất biến

Client có thể đặt `null` vào vị trí mà lớp không cho phép, làm mất nút giữa danh sách, tạo chu trình hoặc thay đổi kích thước mà không cập nhật bộ đếm. Các phương thức nội bộ sau đó có thể gặp `NullPointerException`, duyệt vô hạn hoặc trả kết quả sai.

### 9.2. Tăng liên kết với implementation

Client biết rằng dữ liệu nằm trong mảng hoặc danh sách liên kết có thể sử dụng chỉ số, tham chiếu node hoặc thứ tự liên kết trực tiếp. Khi implementation đổi sang cấu trúc khác, các client đó phải sửa theo.

### 9.3. Làm vô hiệu hóa kiểm soát thay đổi

Các phương thức `add`, `remove` hoặc `set` có thể chịu trách nhiệm kiểm tra đầu vào, cập nhật `size`, phát sự kiện hoặc phối hợp đồng bộ. Sửa mảng/nút trực tiếp bỏ qua các trách nhiệm này.

### 9.4. Tạo lỗi vòng đời và tham chiếu cũ

Client giữ một node sau khi node bị loại khỏi collection vẫn có thể giữ dữ liệu sống lâu hơn dự kiến. Nếu node đó được tái sử dụng hoặc tái nối, client có thể quan sát trạng thái không còn thuộc về tập hợp.

### 9.5. Gây khó khăn cho đồng thời

Khi nhiều luồng cùng giữ tham chiếu đến mảng hoặc node, tập hợp không còn một điểm kiểm soát để áp dụng khóa, snapshot hoặc quy tắc đồng bộ. Một wrapper không sửa đổi cũng không tự làm cho đối tượng nền thread-safe.

## 10. Thiết kế API duyệt mà vẫn giữ quyền sở hữu dữ liệu

Một API tập hợp nên công bố đúng năng lực mà client cần. Ví dụ:

```java
public interface Sequence<E> extends Iterable<E> {
    int size();
    boolean isEmpty();
    void add(E value);
    E get(int index);
}
```

Client có thể duyệt tuần tự bằng `Iterable<E>` hoặc dùng các thao tác được công bố. API không đề cập `Node`, `head`, `tail` hay mảng nền.

Nếu cần xuất dữ liệu, cung cấp phương thức có ngữ nghĩa rõ:

```java
public List<E> snapshot();
public E[] toArray(IntFunction<E[]> generator);
```

Các phương thức này phải quy định rõ bản sao, khả năng sửa đổi và cách xử lý phần tử mutable. `toArray` cần trả mảng mới, không được trả mảng nền của tập hợp. `snapshot` nên nói rõ là snapshot cấu trúc hay snapshot sâu.

Nếu muốn cung cấp view sống để đọc, hãy đặt tên và tài liệu API sao cho caller hiểu nó phản ánh thay đổi của nguồn. Không nên gọi một view là snapshot vì hai khái niệm có vòng đời khác nhau.

## 11. Kiểm thử để phát hiện rò rỉ tham chiếu

Kiểm thử đóng gói nên tập trung vào hành vi có thể quan sát từ API công khai. Không cần truy cập reflection vào trường private để xác nhận chi tiết nội bộ.

### 11.1. Kiểm tra mảng trả về là bản sao

```java
@Test
void returnedArrayCannotChangeInternalValues() {
    IntBuffer buffer = new IntBuffer(1, 2, 3);

    int[] returned = buffer.getValues();
    returned[0] = 99;

    assertArrayEquals(new int[] { 1, 2, 3 }, buffer.getValues());
}
```

Test này xác nhận thay đổi mảng nhận được không ảnh hưởng đến trạng thái nội bộ.

### 11.2. Kiểm tra constructor sao chép đầu vào

```java
@Test
void changingInputArrayDoesNotChangeCollection() {
    int[] input = { 4, 5, 6 };
    IntBuffer buffer = new IntBuffer(input);

    input[0] = 100;

    assertArrayEquals(new int[] { 4, 5, 6 }, buffer.getValues());
}
```

Test này xác nhận collection đã nhận quyền sở hữu bản sao khi khởi tạo.

### 11.3. Kiểm tra iterator chỉ trả phần tử

Với `LinkedSequence<E>`, client nhận `Iterator<E>` và chỉ có thể đọc các giá trị. Kiểm thử chuỗi phần tử không cần biết danh sách đang dùng nút:

```java
@Test
void iteratorReturnsValuesInSequenceOrder() {
    LinkedSequence<String> sequence = new LinkedSequence<>();
    sequence.add("one");
    sequence.add("two");

    List<String> actual = new ArrayList<>();
    sequence.forEach(actual::add);

    assertEquals(Arrays.asList("one", "two"), actual);
}
```

Không cần kiểm tra hoặc ép kiểu kết quả thành `Node`. Việc API không cung cấp kiểu node chính là một phần của ranh giới đóng gói.

### 11.4. Kiểm tra view và snapshot có hành vi khác nhau

```java
@Test
void unmodifiableViewReflectsSourceChanges() {
    List<String> source = new ArrayList<>(Collections.singletonList("A"));
    List<String> view = Collections.unmodifiableList(source);

    source.add("B");

    assertEquals(Arrays.asList("A", "B"), view);
    assertThrows(UnsupportedOperationException.class, () -> view.add("C"));
}

@Test
void copyOfDoesNotReflectLaterStructuralChanges() {
    List<String> source = new ArrayList<>(Collections.singletonList("A"));
    List<String> snapshot = List.copyOf(source);

    source.add("B");

    assertEquals(Collections.singletonList("A"), snapshot);
}
```

Hai test này làm rõ sự khác nhau giữa view không sửa đổi và snapshot. Khi API có hợp đồng cụ thể, hãy kiểm thử chính sách mà API công bố.

## 12. Danh sách rà soát khi review thiết kế

Khi review một tập hợp tùy chỉnh hoặc API duyệt, hãy kiểm tra:

| Câu hỏi | Dấu hiệu rủi ro | Hướng xử lý |
|---|---|---|
| Getter có trả mảng nội bộ? | Client có thể thay phần tử trực tiếp | Trả bản sao hoặc view có hợp đồng rõ |
| Constructor có giữ mảng/collection đầu vào? | Caller sửa dữ liệu sau khi tạo đối tượng | Sao chép đầu vào |
| API có trả `Node`, `head`, `tail`? | Client có thể đi theo liên kết hoặc sửa node | Giữ node private, trả `E` qua iterator |
| Iterator có trả đối tượng nội bộ? | Client có thể thay đổi cấu trúc qua phần tử trả về | Trả giá trị miền nghiệp vụ hoặc DTO bất biến |
| Kết quả có phải view hay snapshot? | Client hiểu sai vòng đời dữ liệu | Ghi rõ sự phản ánh thay đổi và quyền sửa đổi |
| Bản sao là nông hay sâu? | Phần tử mutable vẫn bị chia sẻ | Dùng phần tử bất biến hoặc sao chép theo hợp đồng |
| Thao tác sửa đổi có qua API tập hợp? | Bỏ qua kiểm tra và cập nhật bất biến | Công bố phương thức nghiệp vụ hoặc iterator có kiểm soát |
| Có nhiều luồng truy cập? | Tham chiếu nội bộ thoát ra ngoài khóa đồng bộ | Giữ quyền sở hữu, công bố chính sách thread-safety |

## 13. Chọn giải pháp theo yêu cầu

Không phải mọi API đều cần trả snapshot sâu. Lựa chọn phụ thuộc vào mục tiêu sử dụng:

- **Chỉ cần duyệt:** trả `Iterable<E>` hoặc `Iterator<E>` và giữ cấu trúc nội bộ private.
- **Cần đọc dữ liệu luôn cập nhật:** cung cấp view không sửa đổi, đồng thời mô tả rằng view phản ánh thay đổi từ nguồn.
- **Cần ảnh chụp cấu trúc:** tạo bản sao collection hoặc dùng `List.copyOf` nếu phù hợp với yêu cầu `null` và phiên bản Java.
- **Cần cô lập cả trạng thái phần tử:** dùng kiểu bất biến hoặc tạo bản sao/DTO cho từng phần tử.
- **Cần cập nhật dữ liệu:** cung cấp phương thức sửa đổi có kiểm soát hoặc iterator hỗ trợ thao tác theo hợp đồng.
- **Cần thay đổi cấu trúc lưu trữ trong tương lai:** không công khai mảng, node, chỉ số nội bộ hoặc các con trỏ của implementation.

Một API tốt làm cho thao tác hợp lệ trở nên dễ thực hiện và thao tác phá vỡ bất biến trở nên khó hoặc không thể thực hiện từ phía client.

## Kết luận

Trả trực tiếp mảng nền hoặc nút liên kết nội bộ khiến client nắm quyền thay đổi cấu trúc mà tập hợp cần tự bảo vệ. Hãy sao chép dữ liệu đầu vào và đầu ra khi cần tách quyền sở hữu, giữ `Node` cùng các con trỏ ở phạm vi private, và để iterator trả về phần tử theo hợp đồng `Iterable<E>`/`Iterator<E>`. Phân biệt rõ view không sửa đổi, bản sao cấu trúc và snapshot sâu để client hiểu đúng vòng đời dữ liệu. Khi biểu diễn nội bộ được giữ kín, tập hợp có thể thay đổi cách lưu trữ mà mã sử dụng vẫn tiếp tục hoạt động theo cùng hợp đồng.
