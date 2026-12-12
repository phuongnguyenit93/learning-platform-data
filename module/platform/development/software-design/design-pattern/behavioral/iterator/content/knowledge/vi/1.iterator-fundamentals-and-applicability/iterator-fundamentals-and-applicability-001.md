# Bài toán duyệt phần tử khi mã sử dụng phụ thuộc cấu trúc lưu trữ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận ra sự phụ thuộc giữa mã sử dụng và cấu trúc lưu trữ khi duyệt dữ liệu.
- Giải thích cách mẫu Iterator tách thao tác duyệt khỏi cách một tập hợp tổ chức phần tử.
- Tự cài đặt một `Iterator` và một `Iterable` đơn giản trong Java.
- Chọn `Iterator`, `ListIterator`, vòng lặp `for-each` hoặc API duyệt của collection phù hợp.
- Xử lý việc thêm, xóa phần tử trong lúc duyệt; phân biệt fail-fast, snapshot và weakly consistent iterator.
- Xác định các trường hợp biên cần kiểm thử.

## Vấn đề: mã sử dụng biết quá nhiều về nơi dữ liệu được lưu

Giả sử một ứng dụng quản lý các cuốn sách trong thư viện. Phiên bản đầu lưu sách bằng mảng hoặc `ArrayList`, vì vậy mã hiển thị danh sách thường được viết như sau:

```java
for (int i = 0; i < books.size(); i++) {
    System.out.println(books.get(i).title());
}
```

Đoạn mã này giả định rằng tập hợp hỗ trợ truy cập phần tử theo chỉ số. Nếu sau đó thư viện đổi sang danh sách liên kết, cây tìm kiếm hoặc một cấu trúc dữ liệu chỉ tạo phần tử khi cần, cách duyệt trên có thể không còn phù hợp. Với `LinkedList`, chẳng hạn, mỗi lần gọi `get(i)` phải đi qua các nút để đến vị trí tương ứng; lặp từ đầu đến cuối bằng `get(i)` có thể khiến tổng chi phí tăng từ tuyến tính lên bậc hai.

Vấn đề sâu hơn hiệu năng là **mã sử dụng đang phụ thuộc vào cách lưu trữ**. Mỗi nơi cần duyệt đều có thể phải biết:

- Phần tử nằm ở chỉ số, nút liên kết hay nhánh nào.
- Cách chuyển từ phần tử hiện tại sang phần tử kế tiếp.
- Điều kiện nào cho biết đã đến cuối cấu trúc.
- Cách xử lý khi cấu trúc thay đổi trong lúc duyệt.

Khi cấu trúc lưu trữ thay đổi, nhiều đoạn mã phía sử dụng có thể phải sửa theo. Nếu mỗi kiểu dữ liệu lại có một cách duyệt riêng, logic duyệt còn bị lặp lại ở nhiều nơi. Điều này làm tăng liên kết giữa các thành phần và khiến việc thay thế cấu trúc dữ liệu khó khăn.

Một số cấu trúc còn không có khái niệm chỉ số tự nhiên. Khi duyệt cây, chương trình phải chọn thứ tự tiền thứ tự, trung thứ tự, hậu thứ tự hoặc theo chiều rộng. Khi duyệt đồ thị, chương trình cần theo dõi các đỉnh đã thăm để tránh lặp vô hạn. Khi đọc dữ liệu từ luồng, phần tử tiếp theo có thể chỉ được tạo ra khi người dùng yêu cầu. Ép tất cả những cấu trúc này vào một vòng lặp dựa trên chỉ số là không hợp lý.

## Ý tưởng của mẫu Iterator

Mẫu Iterator cung cấp một đối tượng đại diện cho tiến trình duyệt. Mã phía sử dụng yêu cầu phần tử kế tiếp thông qua một giao diện thống nhất, thay vì tự truy cập cấu trúc bên trong tập hợp.

Hai trách nhiệm được tách ra:

1. **Tập hợp (aggregate)** quản lý dữ liệu và tạo iterator thích hợp.
2. **Iterator** giữ trạng thái duyệt, biết cách lấy phần tử tiếp theo và nhận biết khi nào đã hết phần tử.

Mã sử dụng chỉ cần biết cách gọi các thao tác của iterator. Nó không cần biết dữ liệu đang nằm trong mảng, danh sách liên kết, cây hay một nguồn dữ liệu được tạo lười.

```mermaid
classDiagram
    class Aggregate~E~ {
        +iterator() Iterator~E~
    }
    class ConcreteAggregate~E~ {
        -storage
        +iterator() Iterator~E~
    }
    class Iterator~E~ {
        +hasNext() boolean
        +next() E
    }
    class ConcreteIterator~E~ {
        -position
        -aggregate
        +hasNext() boolean
        +next() E
    }
    class Client
    Aggregate <|.. ConcreteAggregate
    Iterator <|.. ConcreteIterator
    ConcreteAggregate --> ConcreteIterator : tạo
    ConcreteIterator --> ConcreteAggregate : duyệt
    Client --> Iterator : sử dụng
```

Trong mô hình trên, `Aggregate` mô tả khả năng tạo iterator; `ConcreteAggregate` biết cấu trúc lưu trữ cụ thể; `Iterator` định nghĩa giao thức duyệt; `ConcreteIterator` hiện thực giao thức và giữ vị trí hiện tại. Tùy ngôn ngữ và thiết kế, iterator có thể giữ tham chiếu đến tập hợp, một nút hiện tại, một ngăn xếp phụ trợ hoặc một ảnh chụp dữ liệu.

Điểm quan trọng là trạng thái duyệt thuộc về từng iterator. Hai lần gọi `iterator()` thường tạo hai tiến trình duyệt độc lập. Một iterator có thể đang ở đầu tập hợp trong khi iterator khác đã đi qua vài phần tử. Vì thế, việc duyệt không cần dùng chung một biến chỉ số toàn cục trong tập hợp.

## Giao diện Iterator và Iterable trong Java

Java cung cấp sẵn hai giao diện cốt lõi để hiện thực ý tưởng này:

- `java.util.Iterator<E>` đại diện cho một tiến trình duyệt. Các thao tác chính là `hasNext()` và `next()`; `remove()` là thao tác tùy chọn.
- `java.lang.Iterable<E>` đại diện cho một đối tượng có thể cung cấp iterator thông qua `iterator()`.

Một lớp triển khai `Iterable<E>` có thể được dùng trong vòng lặp `for-each`:

```java
for (Book book : library) {
    System.out.println(book.title());
}
```

Với một đối tượng `Iterable`, vòng lặp trên về bản chất sử dụng iterator: lấy iterator, kiểm tra `hasNext()`, gọi `next()` để lấy từng phần tử. Vì vậy, lớp tập hợp chỉ cần cung cấp một cách duyệt hợp lệ là có thể hỗ trợ cú pháp `for-each`.

### Hợp đồng của Iterator

| Thao tác | Ý nghĩa | Điều cần nhớ |
|---|---|---|
| `hasNext()` | Cho biết còn phần tử để đọc hay không. | Không làm iterator tiến lên; có thể gọi nhiều lần liên tiếp. |
| `next()` | Trả về phần tử kế tiếp và tiến trạng thái duyệt. | Nếu đã hết phần tử, phải ném `NoSuchElementException`. |
| `remove()` | Xóa phần tử được trả về gần nhất bởi `next()`. | Là thao tác tùy chọn; chỉ được gọi tối đa một lần cho mỗi lần `next()`. |

Một iterator đã hết phần tử vẫn ở trạng thái hết. Gọi `hasNext()` tiếp tục trả về `false`; gọi `next()` phải báo `NoSuchElementException`. Không nên dùng `null` để biểu thị hết dữ liệu, vì `null` có thể là một phần tử hợp lệ trong một số collection.

`remove()` có quy tắc trạng thái riêng. Gọi trước lần `next()` đầu tiên, hoặc gọi hai lần liên tiếp mà chưa có `next()` ở giữa, phải dẫn đến `IllegalStateException`. Một iterator không hỗ trợ xóa có thể giữ cách triển khai mặc định và ném `UnsupportedOperationException`.

## Tự cài đặt một Iterable và Iterator

Ví dụ sau minh họa một `Catalog<E>` lưu các phần tử trong `ArrayList`, nhưng không để mã phía sử dụng truy cập trực tiếp danh sách nội bộ. Lớp tạo iterator riêng; iterator giữ vị trí hiện tại và kiểm tra thay đổi cấu trúc của catalog.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Catalog<E> implements Iterable<E> {
    private final List<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private int cursor;
            private int lastReturned = -1;
            private int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < elements.size();
            }

            @Override
            public E next() {
                checkForComodification();
                if (cursor >= elements.size()) {
                    throw new NoSuchElementException();
                }

                lastReturned = cursor;
                return elements.get(cursor++);
            }

            @Override
            public void remove() {
                checkForComodification();
                if (lastReturned < 0) {
                    throw new IllegalStateException();
                }

                elements.remove(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;
                modCount++;
                expectedModCount = modCount;
            }
        };
    }
}
```

`cursor` là vị trí sẽ được đọc tiếp theo. `next()` ghi nhớ chỉ số vừa trả về trong `lastReturned`, rồi tăng `cursor`. Khi iterator tự xóa phần tử đó, các phần tử phía sau dịch sang trái nên `cursor` phải lùi về vị trí vừa xóa. `lastReturned` được đặt lại để ngăn việc xóa lặp khi chưa gọi `next()` lần nữa.

`modCount` tăng mỗi khi catalog thay đổi cấu trúc. Iterator ghi nhận giá trị này lúc được tạo trong `expectedModCount`. Nếu mã khác thêm phần tử vào catalog trong khi iterator đang hoạt động, hai giá trị không còn khớp và iterator ném `ConcurrentModificationException`. Khi chính iterator gọi `remove()`, nó cập nhật cả hai giá trị để tiếp tục duyệt hợp lệ.

Ví dụ này không phải collection an toàn luồng: `modCount` không cung cấp đồng bộ hay bảo đảm khả năng nhìn thấy thay đổi giữa các luồng. Phần kiểm tra chỉ minh họa cách phát hiện thay đổi ngoài iterator trong một collection đơn giản. Nếu nhiều luồng cùng truy cập, cần khóa hoặc chọn collection được thiết kế cho truy cập đồng thời.

Có thể sử dụng lớp như sau:

```java
Catalog<String> catalog = new Catalog<>();
catalog.add("Thiết kế hướng đối tượng");
catalog.add("Mẫu thiết kế");
catalog.add("Cấu trúc dữ liệu");

// Mã sử dụng chỉ cần Iterable, không cần biết catalog dùng ArrayList.
for (String title : catalog) {
    System.out.println(title);
}

// Xóa an toàn phần tử thỏa điều kiện thông qua iterator.
Iterator<String> iterator = catalog.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    if (title.equals("Mẫu thiết kế")) {
        iterator.remove();
    }
}
```

Đây là một ví dụ học tập để làm rõ hợp đồng và trạng thái của iterator. Trong ứng dụng thực tế, hãy ưu tiên các collection chuẩn của Java nếu chúng đã đáp ứng yêu cầu. Nếu tự viết collection, cần định nghĩa rõ iterator có hỗ trợ xóa hay không, nhìn thấy những thay đổi nào và có yêu cầu an toàn luồng hay không.

## Duyệt các collection chuẩn trong Java

### List, Set và Queue

Các collection phổ biến như `ArrayList`, `LinkedList`, `HashSet`, `TreeSet` và các triển khai `Queue` đều cung cấp iterator. Mã sử dụng có thể duyệt chúng qua `Iterable` mà không cần biết chi tiết cấu trúc.

```java
List<String> names = List.of("An", "Bình", "Chi");
Set<String> uniqueNames = new java.util.HashSet<>(names);
Queue<String> queue = new java.util.ArrayDeque<>(names);

for (String name : names) {
    System.out.println(name);
}

Iterator<String> setIterator = uniqueNames.iterator();
while (setIterator.hasNext()) {
    System.out.println(setIterator.next());
}

while (!queue.isEmpty()) {
    System.out.println(queue.remove());
}
```

Thứ tự duyệt phụ thuộc vào loại collection. `ArrayList` duyệt theo thứ tự chỉ số; `LinkedHashSet` giữ thứ tự chèn; `TreeSet` duyệt theo thứ tự sắp xếp; `HashSet` không cam kết thứ tự ổn định. Nếu thứ tự là yêu cầu nghiệp vụ, hãy chọn collection có hợp đồng thứ tự phù hợp hoặc sắp xếp dữ liệu một cách tường minh.

### Map

`Map<K, V>` không triển khai `Iterable` trực tiếp. Muốn duyệt map, hãy chọn một trong các view mà map cung cấp:

```java
Map<String, Integer> stock = Map.of(
    "Bút", 12,
    "Vở", 25,
    "Thước", 8
);

// Khi cần cả khóa và giá trị, entrySet thường là lựa chọn phù hợp.
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}

// Chỉ cần khóa hoặc giá trị thì duyệt view tương ứng.
for (String item : stock.keySet()) {
    System.out.println(item);
}

for (Integer quantity : stock.values()) {
    System.out.println(quantity);
}
```

`entrySet()`, `keySet()` và `values()` là các view gắn với map. Đặc tính iterator và việc thay đổi map trong lúc duyệt phụ thuộc vào triển khai map cụ thể.

## Khi cần duyệt hai chiều: ListIterator

`Iterator<E>` chỉ đi theo một chiều. Với `List`, Java cung cấp `ListIterator<E>` để duyệt tiến hoặc lùi và cập nhật phần tử tại vị trí đang duyệt. Ngoài `hasNext()` và `next()`, giao diện này có `hasPrevious()`, `previous()`, `nextIndex()`, `previousIndex()`, `add()` và `set()`.

```java
List<String> steps = new ArrayList<>(List.of("Phân tích", "Thiết kế", "Kiểm thử"));
ListIterator<String> cursor = steps.listIterator();

while (cursor.hasNext()) {
    String step = cursor.next();
    if (step.equals("Thiết kế")) {
        cursor.set("Thiết kế chi tiết");
        cursor.add("Rà soát thiết kế");
    }
}

while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
```

Có thể tạo `ListIterator` bắt đầu tại một vị trí bằng `list.listIterator(index)`. Chỉ số hợp lệ nằm trong khoảng từ `0` đến `list.size()`; giá trị ngoài khoảng sẽ gây `IndexOutOfBoundsException`.

Chọn `ListIterator` khi bài toán thật sự cần đi lùi, chèn hoặc thay thế phần tử tại vị trí duyệt. Nếu chỉ cần đọc tuần tự, `Iterator` hoặc `for-each` đơn giản hơn.

## Thay đổi collection trong lúc duyệt

Thêm hoặc xóa phần tử có thể làm thay đổi vị trí tiếp theo mà iterator dự kiến đọc. Nếu đang dùng collection fail-fast như `ArrayList` hoặc `HashSet`, việc sửa đổi cấu trúc trực tiếp qua collection trong lúc iterator đang duyệt thường dẫn đến `ConcurrentModificationException`.

Ví dụ không an toàn:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

for (String name : names) {
    if (name.equals("An")) {
        names.remove(name); // Lần next() kế tiếp phát hiện thay đổi cấu trúc.
    }
}
```

Nếu cần xóa ngay trong quá trình duyệt, dùng `Iterator.remove()`:

```java
Iterator<String> it = names.iterator();
while (it.hasNext()) {
    String name = it.next();
    if (name.equals("Bình")) {
        it.remove();
    }
}
```

Với điều kiện lọc đơn giản, `removeIf` thường ngắn gọn hơn:

```java
names.removeIf(name -> name.equals("Bình"));
```

Không gọi `remove()` trước `next()` hoặc gọi lặp hai lần sau cùng một lần `next()`. Không giả định mọi iterator đều hỗ trợ xóa; ví dụ iterator được tạo từ `List.of(...)` không cho phép sửa đổi và thao tác xóa sẽ ném `UnsupportedOperationException`.

Việc thay thế giá trị của một phần tử không nhất thiết là thay đổi cấu trúc. Chẳng hạn, `List.set(index, value)` thay giá trị tại vị trí hiện có và không làm thay đổi kích thước danh sách. Tuy nhiên, quy tắc cụ thể cần xem theo hợp đồng của collection và iterator đang dùng.

## Duyệt đồng thời và ý nghĩa của fail-fast

Tên `ConcurrentModificationException` dễ khiến người học nghĩ lỗi chỉ xuất hiện khi có nhiều luồng. Thực tế, một luồng duy nhất cũng có thể gây lỗi nếu sửa cấu trúc collection trực tiếp trong khi iterator đang hoạt động.

Fail-fast là cơ chế phát hiện một số thay đổi cấu trúc không được phép trong lúc duyệt. Nó giúp lỗi lập trình lộ ra sớm, nhưng **không phải cơ chế đồng bộ luồng**. Tài liệu Java xem việc phát hiện này là best-effort; không được dựa vào việc ngoại lệ chắc chắn xuất hiện để bảo đảm tính đúng đắn của chương trình.

Các chính sách duyệt thường gặp gồm:

| Chính sách | Ví dụ | Hành vi khi collection thay đổi |
|---|---|---|
| Fail-fast | `ArrayList`, `HashMap`, `HashSet` | Iterator có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc ngoài iterator. Đây không phải bảo đảm đồng bộ luồng. |
| Snapshot | `CopyOnWriteArrayList` | Iterator duyệt ảnh chụp mảng tại thời điểm tạo; không nhìn thấy thay đổi được thực hiện sau đó. Iterator không hỗ trợ xóa. |
| Weakly consistent | `ConcurrentHashMap` | Iterator có thể phản ánh một phần thay đổi xảy ra trong lúc duyệt, không ném `ConcurrentModificationException` chỉ vì những thay đổi đó và không đại diện cho một ảnh chụp nhất quán tại một thời điểm. |

Ví dụ với collection hỗ trợ cập nhật đồng thời:

```java
ConcurrentMap<String, Integer> counters = new ConcurrentHashMap<>();
counters.put("login", 3);
counters.put("search", 7);

for (Map.Entry<String, Integer> entry : counters.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
    counters.put("export", 1); // Iterator weakly consistent.
}
```

Ví dụ trên minh họa khả năng duyệt trong khi map được cập nhật; không nên suy ra rằng vòng lặp sẽ luôn nhìn thấy mục `export` vừa thêm. Kết quả quan sát phụ thuộc thời điểm và chính sách của iterator.

Nếu cần một ảnh chụp ổn định, có thể sao chép dữ liệu trước khi duyệt hoặc chọn cấu trúc có snapshot semantics. Nếu dùng collection được đồng bộ hóa như `Collections.synchronizedList`, cần tuân thủ hướng dẫn đồng bộ của nó; riêng thao tác duyệt thường phải giữ khóa trên chính collection trong toàn bộ vòng lặp:

```java
List<String> synchronizedNames =
    java.util.Collections.synchronizedList(new ArrayList<>());

synchronized (synchronizedNames) {
    for (String name : synchronizedNames) {
        System.out.println(name);
    }
}
```

Chọn chính sách theo yêu cầu dữ liệu: cần ảnh chụp nhất quán, chấp nhận thấy cập nhật mới dần dần, hay cần khóa để ngăn thay đổi trong suốt lượt duyệt. Không dùng fail-fast thay cho khóa, snapshot hoặc cấu trúc dữ liệu an toàn luồng.

## Chọn Iterator khi nào?

Iterator đặc biệt hữu ích khi:

- Muốn mã phía sử dụng duyệt dữ liệu mà không phụ thuộc cách lưu trữ.
- Một cấu trúc dữ liệu cần cung cấp nhiều thứ tự duyệt, chẳng hạn cây có duyệt theo chiều sâu hoặc chiều rộng.
- Muốn đóng gói trạng thái duyệt trong một đối tượng riêng, cho phép nhiều lượt duyệt độc lập.
- Muốn duyệt lười, chỉ tạo hoặc lấy phần tử tiếp theo khi phía sử dụng yêu cầu.
- Muốn cung cấp một giao diện tuần tự thống nhất cho các nguồn dữ liệu khác nhau.

Iterator không phải lúc nào cũng là lựa chọn cần thiết. Nếu chỉ làm việc với một mảng và cần phép toán theo chỉ số, vòng lặp chỉ số có thể diễn đạt ý định rõ hơn. Nếu cần lọc, ánh xạ hoặc tổng hợp dữ liệu theo kiểu khai báo, Stream API có thể phù hợp. Nếu cần duyệt hai chiều trên danh sách, dùng `ListIterator`. Nếu cần xử lý theo thứ tự ưu tiên, thao tác lấy phần tử của `Queue` hoặc `PriorityQueue` có thể phản ánh đúng ý nghĩa nghiệp vụ hơn việc tự viết một iterator.

Iterator cũng không tự làm cho thao tác truy cập nhanh hơn. Nó chỉ tách giao thức duyệt khỏi cấu trúc lưu trữ. Chi phí của `next()` vẫn phụ thuộc vào cách iterator được cài đặt. Khi dùng `LinkedList`, duyệt bằng iterator là tuyến tính tổng thể; lặp chỉ số và gọi `get(i)` nhiều lần có thể kém hiệu quả. Khi duyệt cây, iterator có thể cần một ngăn xếp phụ trợ và có chi phí bộ nhớ tương ứng.

## Các trường hợp biên cần kiểm thử

Khi tự cài đặt iterator, hãy kiểm thử cả dữ liệu và trạng thái của tiến trình duyệt. Bảng sau là một bộ tiêu chí khởi đầu:

| Trường hợp | Hành vi mong đợi |
|---|---|
| Tập hợp rỗng | `hasNext()` trả về `false`; `next()` ném `NoSuchElementException`. |
| Tập hợp có một phần tử | Đọc được đúng một lần; lần đọc tiếp theo ném `NoSuchElementException`. |
| Gọi `hasNext()` nhiều lần | Không bỏ qua phần tử; kết quả không đổi nếu dữ liệu không đổi. |
| Đọc đến phần tử cuối | Iterator chuyển sang trạng thái hết sau khi trả về phần tử cuối. |
| Gọi `next()` sau khi hết | Ném `NoSuchElementException`, không trả về giá trị giả để báo hết. |
| Phần tử có giá trị `null` | Nếu collection cho phép `null`, iterator vẫn phân biệt phần tử đó với trạng thái hết. |
| Gọi `remove()` trước `next()` | Ném `IllegalStateException`. |
| Gọi `remove()` hai lần liên tiếp | Lần thứ hai ném `IllegalStateException`. |
| Xóa bằng iterator rồi duyệt tiếp | Không bỏ sót phần tử đứng sau phần tử vừa xóa. |
| Collection bị sửa từ bên ngoài | Hành vi đúng với chính sách đã công bố: fail-fast, snapshot hoặc weakly consistent. |
| Tạo hai iterator | Mỗi iterator có vị trí và tiến trình duyệt độc lập. |
| `ListIterator` ở đầu/cuối | `previous()` hoặc `next()` được kiểm soát bởi `hasPrevious()`/`hasNext()`; chỉ số biên hợp lệ. |

Ví dụ kiểm thử JUnit cho một vài hợp đồng quan trọng của `Catalog`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class CatalogTest {
    @Test
    void emptyCatalogHasNoNextElement() {
        Catalog<String> catalog = new Catalog<>();
        Iterator<String> iterator = catalog.iterator();

        assertEquals(false, iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorRemoveDoesNotSkipFollowingElement() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");
        catalog.add("C");
        Iterator<String> iterator = catalog.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertEquals(false, iterator.hasNext());
    }

    @Test
    void externalStructuralChangeIsDetected() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        Iterator<String> iterator = catalog.iterator();
        catalog.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

Khi kiểm thử iterator của collection chuẩn, tránh khẳng định những hành vi mà hợp đồng không bảo đảm. Ví dụ, fail-fast là best-effort nên không nên viết kiểm thử đa luồng đòi hỏi `ConcurrentModificationException` phải luôn xuất hiện. Hãy kiểm thử chính sách được tài liệu của collection công bố và dùng cơ chế đồng bộ phù hợp cho yêu cầu luồng.

## Kết luận

Iterator giải quyết bài toán phụ thuộc cấu trúc lưu trữ bằng cách đưa thao tác duyệt vào một giao diện riêng. Tập hợp chịu trách nhiệm cung cấp iterator; iterator chịu trách nhiệm giữ trạng thái và trả về phần tử kế tiếp; mã sử dụng làm việc với giao thức chung. Trong Java, `Iterable`, `Iterator` và `ListIterator` giúp áp dụng cách tách biệt này trực tiếp. Khi triển khai hoặc sử dụng iterator, cần hiểu rõ hợp đồng `hasNext()`/`next()`/`remove()`, chính sách thay đổi collection, đặc tính đồng thời và các trường hợp biên.
