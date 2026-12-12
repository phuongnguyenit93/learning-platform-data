# Ghi rõ bảo đảm thứ tự, khả năng sửa đổi và giới hạn an toàn luồng

Mẫu Iterator tách cách duyệt phần tử khỏi cấu trúc lưu trữ. Mã gọi có thể dùng cùng một cách `hasNext()` và `next()` để đi qua danh sách, tập hợp hoặc một cấu trúc dữ liệu tự xây dựng mà không cần truy cập trực tiếp vào bên trong. Tuy nhiên, giao diện `Iterator` chỉ mô tả cách lấy phần tử tiếp theo; nó không tự xác định thứ tự duyệt, quyền sửa đổi hay mức an toàn khi nhiều luồng cùng truy cập.

Khi thiết kế hoặc sử dụng một API duyệt dữ liệu, hãy làm rõ ba câu hỏi:

1. Các phần tử được trả về theo thứ tự nào, và thứ tự đó có được bảo đảm không?
2. Iterator có cho phép xóa hoặc thay thế phần tử không? Collection có thể thay đổi trong lúc duyệt không?
3. Điều gì xảy ra nếu một luồng khác đọc hoặc sửa collection trong khi iterator đang hoạt động?

Những câu trả lời này thuộc về hợp đồng của collection và iterator cụ thể. Không nên suy ra chúng chỉ từ tên `Iterator` hoặc từ việc vòng lặp hiện tại chạy thành công.

## 1. Thứ tự duyệt phụ thuộc vào collection

`Iterator` trả về các phần tử theo trình tự mà collection cung cấp. Bản thân interface `Iterator` không yêu cầu mọi collection phải duyệt theo thứ tự thêm vào, thứ tự tăng dần hay một thứ tự ổn định giữa các lần chạy.

Một số collection có thứ tự rõ ràng:

| Collection | Thứ tự duyệt thường được bảo đảm |
| --- | --- |
| `ArrayList`, `LinkedList` | Theo vị trí phần tử trong danh sách, từ đầu đến cuối. |
| `LinkedHashSet` | Theo thứ tự chèn. |
| `TreeSet` | Theo thứ tự tự nhiên của phần tử hoặc `Comparator` được cung cấp. |
| `LinkedHashMap` | Theo thứ tự chèn mặc định; có thể cấu hình chế độ theo thứ tự truy cập. Các view như `keySet()` và `entrySet()` tuân theo thứ tự của map. |
| `TreeMap` | Theo thứ tự khóa tự nhiên hoặc `Comparator`. Các view của map tuân theo thứ tự khóa đó. |

Ngược lại, `HashSet` và `HashMap` không cam kết thứ tự duyệt. Thứ tự quan sát được có thể thay đổi theo dữ liệu, cách băm, dung lượng hoặc phiên bản triển khai. Nếu kết quả cần ổn định, không được dựa vào thứ tự tình cờ của chúng.

Ví dụ, đoạn mã sau có thứ tự xác định vì `LinkedHashSet` giữ thứ tự chèn:

```java
Set<String> steps = new LinkedHashSet<>();
steps.add("Phân tích");
steps.add("Thiết kế");
steps.add("Kiểm thử");

for (String step : steps) {
    System.out.println(step);
}
// Phân tích
// Thiết kế
// Kiểm thử
```

Nếu đổi `LinkedHashSet` thành `HashSet`, chương trình vẫn duyệt được các phần tử, nhưng không còn hợp đồng bảo đảm thứ tự như trên. Khi thứ tự là một yêu cầu nghiệp vụ, hãy chọn collection có thứ tự phù hợp hoặc sắp xếp dữ liệu theo tiêu chí được công bố trước khi duyệt.

Với iterator tự cài đặt, cần mô tả rõ thứ tự: theo thứ tự chèn, theo khóa, theo chiều sâu, theo chiều rộng hay theo một quy tắc khác. Nếu collection thay đổi, cũng cần nêu thứ tự đó có còn được giữ hay iterator đang duyệt một phiên bản dữ liệu đã chụp lại.

## 2. Khả năng sửa đổi: collection và iterator là hai hợp đồng khác nhau

Một collection có thể cho phép sửa đổi nhưng iterator của nó vẫn có những giới hạn riêng. Ngược lại, một iterator có thể chỉ đọc dữ liệu dù đối tượng đứng sau nó còn được quản lý bởi một thành phần có quyền ghi.

### 2.1. Các thao tác sửa đổi của Iterator

`Iterator.remove()` là thao tác tùy chọn. Khi được hỗ trợ, nó xóa phần tử mà lần gọi `next()` gần nhất trả về. Phải gọi `next()` trước khi gọi `remove()`, và không được gọi `remove()` hai lần liên tiếp cho cùng một phần tử; vi phạm trạng thái gọi này sẽ dẫn đến `IllegalStateException`. Nếu iterator không hỗ trợ xóa, phương thức ném `UnsupportedOperationException`.

```java
List<String> names = new ArrayList<>(
    List.of("An", "Bình", "Chi", "Dũng")
);

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.length() <= 3) {
        iterator.remove();
    }
}

System.out.println(names); // [Bình, Dũng]
```

Xóa thông qua iterator là cách phù hợp khi cần loại bỏ phần tử ngay trong lúc duyệt. Nếu gọi `names.remove(...)` trực tiếp trong vòng lặp đang dùng iterator của `ArrayList`, iterator có thể phát hiện thay đổi cấu trúc và ném `ConcurrentModificationException`.

`ListIterator` mở rộng khả năng duyệt danh sách theo hai chiều và cung cấp thêm `add()` cùng `set()`:

- `next()` và `previous()` di chuyển con trỏ theo hai hướng.
- `remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`.
- `set(value)` thay thế phần tử được trả về gần nhất, nếu thao tác được hỗ trợ.
- `add(value)` chèn phần tử tại vị trí con trỏ, nếu thao tác được hỗ trợ.

Các thao tác này vẫn phụ thuộc vào chính sách của list. Việc có phương thức trong interface không có nghĩa mọi triển khai đều phải hỗ trợ mọi thao tác sửa đổi.

### 2.2. Collection có thể thay đổi, cố định kích thước hoặc bất biến

Java có nhiều kiểu chính sách sửa đổi dễ bị nhầm lẫn:

| Cách tạo collection | Hành vi sửa đổi điển hình |
| --- | --- |
| `new ArrayList<>(...)` | Cho phép thêm, xóa và thay thế phần tử. |
| `Arrays.asList(array)` | Danh sách có kích thước cố định, liên kết với mảng; cho phép `set()` nhưng không cho phép thêm hoặc xóa. |
| `Collections.unmodifiableList(list)` | View chỉ đọc; các thao tác sửa đổi qua view hoặc iterator của view bị từ chối. Thay đổi trên list nền vẫn có thể được nhìn thấy qua view. |
| `List.of(...)` | Danh sách bất biến; không cho phép thay thế, thêm hoặc xóa phần tử. |

Ví dụ, `Arrays.asList()` không phải là một `ArrayList` có thể thay đổi kích thước:

```java
List<String> fixed = Arrays.asList("đỏ", "xanh");
fixed.set(0, "vàng");       // Hợp lệ
// fixed.add("tím");        // UnsupportedOperationException
// fixed.remove("xanh");    // UnsupportedOperationException
```

Với `Collections.unmodifiableList`, cần nhớ đây là một view không cho phép ghi qua chính view đó, không phải bản sao độc lập của dữ liệu:

```java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]
```

Do đó, khi công bố API, hãy nói rõ iterator chỉ đọc, cho phép xóa qua iterator hay hỗ trợ đầy đủ thao tác của `ListIterator`. Cũng cần phân biệt view không sửa đổi được với snapshot bất biến: hai loại này có hành vi khác nhau khi dữ liệu nguồn thay đổi.

## 3. Sửa collection trong lúc duyệt và fail-fast

Nhiều iterator của collection thông thường trong Java, chẳng hạn iterator của `ArrayList` hoặc `HashMap`, có cơ chế fail-fast. Nếu collection bị thay đổi cấu trúc từ bên ngoài iterator trong lúc duyệt, iterator thường phát hiện và ném `ConcurrentModificationException`.

```java
List<String> tasks = new ArrayList<>(List.of("đọc", "viết", "kiểm tra"));
Iterator<String> it = tasks.iterator();

while (it.hasNext()) {
    String task = it.next();
    if (task.equals("viết")) {
        tasks.remove(task); // Thay đổi collection trực tiếp
    }
}
```

Đoạn mã trên vi phạm cách sử dụng an toàn của iterator fail-fast. Cách sửa phù hợp là gọi `it.remove()` nếu chính sách iterator cho phép, hoặc dùng một thao tác khác được thiết kế cho mục đích lọc, chẳng hạn `removeIf()`:

```java
tasks.removeIf(task -> task.equals("viết"));
```

Fail-fast là cơ chế phát hiện lỗi lập trình theo hướng best-effort, không phải bảo đảm tuyệt đối. Java không cam kết rằng mọi thay đổi bên ngoài đều sẽ được phát hiện, và không nên viết chương trình phụ thuộc vào việc `ConcurrentModificationException` chắc chắn xuất hiện. Đặc biệt, fail-fast không biến `ArrayList` hay `HashMap` thành collection an toàn luồng.

Một số thay đổi không làm thay đổi cấu trúc collection, ví dụ thay thế giá trị tại một vị trí hiện có trong `ArrayList` bằng `set()`. Thay đổi như vậy thường không kích hoạt cơ chế fail-fast dựa trên thay đổi cấu trúc. Tuy nhiên, việc phần tử được quan sát có phản ánh giá trị mới hay không vẫn phụ thuộc vào thời điểm và cách iterator đọc dữ liệu. Hãy dựa vào hợp đồng của triển khai thay vì suy rộng từ một lần chạy thử.

## 4. Iterator và an toàn luồng

Iterator thường là một đối tượng có trạng thái: nó giữ vị trí hiện tại trong quá trình duyệt. Vì vậy, không nên chia sẻ cùng một iterator cho nhiều luồng cùng gọi `next()` hoặc `remove()` nếu không có cơ chế đồng bộ phù hợp. Việc một collection hỗ trợ nhiều luồng cũng không tự động làm cho mọi iterator lấy từ collection đó có thể được chia sẻ an toàn.

### 4.1. Collection thông thường

`ArrayList`, `LinkedList`, `HashSet` và `HashMap` không tự cung cấp đồng bộ hóa cho thao tác đọc/ghi đồng thời. Nếu một luồng sửa collection trong khi luồng khác duyệt, chương trình có thể gặp lỗi, quan sát dữ liệu không nhất quán hoặc phát sinh ngoại lệ. Cần thiết kế quyền sở hữu dữ liệu, khóa hoặc cơ chế snapshot rõ ràng.

### 4.2. Synchronized wrapper

Có thể bọc collection bằng `Collections.synchronizedList()` hoặc các wrapper tương ứng. Khi duyệt, tài liệu Java yêu cầu đồng bộ trên chính đối tượng wrapper trong toàn bộ vòng lặp:

```java
List<String> shared = Collections.synchronizedList(
    new ArrayList<>(List.of("A", "B", "C"))
);

synchronized (shared) {
    Iterator<String> it = shared.iterator();
    while (it.hasNext()) {
        System.out.println(it.next());
    }
}
```

Khóa phải được giữ trong suốt quá trình duyệt để ngăn luồng khác sửa collection qua wrapper trong khoảng thời gian đó. Nếu chỉ đồng bộ lúc gọi `iterator()` rồi nhả khóa trước vòng lặp, việc duyệt vẫn có thể đụng độ với thao tác ghi.

### 4.3. Concurrent collection

Các collection trong `java.util.concurrent` có chính sách duyệt được thiết kế cho truy cập đồng thời. Cần đọc đúng loại bảo đảm mà từng triển khai cung cấp:

- Iterator của `ConcurrentHashMap` là *weakly consistent*: nó có thể phản ánh một phần thay đổi xảy ra sau khi iterator được tạo, không nhất thiết phản ánh tất cả và không đại diện cho snapshot tại một thời điểm duy nhất. Iterator này không dùng fail-fast theo cách của `HashMap` thông thường.
- Iterator của `CopyOnWriteArrayList` duyệt trên snapshot của mảng tại thời điểm iterator được tạo. Các thay đổi về sau không xuất hiện trong lượt duyệt đó. Iterator không hỗ trợ `remove()`, `set()` hoặc `add()`.

`CopyOnWriteArrayList` phù hợp khi số lần đọc và duyệt nhiều hơn đáng kể so với số lần ghi, vì mỗi lần ghi thường phải tạo bản sao mảng mới. Với thao tác ghi thường xuyên, chi phí sao chép và bộ nhớ có thể lớn.

Ví dụ về snapshot iterator:

```java
CopyOnWriteArrayList<String> events =
    new CopyOnWriteArrayList<>(List.of("mở", "đọc"));

Iterator<String> snapshot = events.iterator();
events.add("đóng");

while (snapshot.hasNext()) {
    System.out.println(snapshot.next());
}
// Lượt duyệt này chỉ in "mở" và "đọc".
```

Snapshot của iterator không có nghĩa mọi thao tác trên collection đều miễn phí hoặc mọi đối tượng phần tử đều bất biến. Snapshot ở đây là bản chụp cấu trúc chứa các tham chiếu phần tử; nếu bản thân một phần tử là đối tượng mutable, trạng thái bên trong đối tượng đó vẫn có thể thay đổi.

## 5. Thiết kế API Iterator có hợp đồng rõ ràng

Khi viết một lớp triển khai `Iterable<T>` hoặc trả về `Iterator<T>`, hãy mô tả ít nhất các điểm sau trong Javadoc hoặc tài liệu API:

- **Thứ tự:** có bảo đảm thứ tự hay không; nếu có thì theo thứ tự chèn, vị trí, khóa hay quy tắc nào.
- **Tính ổn định:** thay đổi dữ liệu trong lúc duyệt bị cấm, được phát hiện fail-fast, được phản ánh weakly consistent hay không ảnh hưởng đến snapshot hiện tại.
- **Quyền sửa đổi:** iterator chỉ đọc hay hỗ trợ `remove()`; với `ListIterator`, có hỗ trợ `add()` và `set()` không.
- **An toàn luồng:** iterator có thể được dùng đồng thời với thao tác ghi không; có thể chia sẻ cùng một iterator giữa các luồng không; caller có phải giữ khóa không.
- **Chi phí:** tổng thời gian duyệt, chi phí mỗi bước nếu đáng kể và chi phí tạo snapshot nếu có.

Ví dụ một lớp lưu danh sách bài hát và công bố snapshot không cho sửa đổi:

```java
public final class Playlist implements Iterable<String> {
    private final List<String> tracks;

    public Playlist(List<String> tracks) {
        this.tracks = List.copyOf(tracks);
    }

    @Override
    public Iterator<String> iterator() {
        return tracks.iterator();
    }
}
```

Lớp này giữ một bản sao danh sách đầu vào theo thứ tự phần tử của list truyền vào. `List.copyOf()` tạo danh sách không cho sửa đổi, vì vậy iterator không thể xóa phần tử. Mỗi lời gọi `iterator()` tạo một cursor riêng, cho phép nhiều caller duyệt độc lập. Vì dữ liệu cấu trúc không thay đổi, nhiều luồng có thể duyệt bằng các iterator riêng; không nên chia sẻ cùng một iterator đang di chuyển giữa các luồng. Đây là snapshot nông: nếu kiểu phần tử là mutable, trạng thái bên trong từng đối tượng không được sao chép sâu.

Nếu đầu vào được lấy từ một nguồn không bảo đảm thứ tự, chẳng hạn `HashSet`, bản sao vẫn giữ trình tự mà nguồn cung cấp tại thời điểm sao chép; nó không tự tạo ra thứ tự nghiệp vụ ổn định. Nếu cần thứ tự ổn định, hãy nhận một `List` có thứ tự đã xác định hoặc sắp xếp theo comparator được công bố.

## 6. Hiệu năng khi duyệt

Với `ArrayList`, iterator đi qua các phần tử theo thứ tự chỉ số và tổng chi phí duyệt toàn bộ danh sách là tuyến tính theo số phần tử. Với `LinkedList`, dùng iterator cũng cho phép đi tuần tự với tổng chi phí tuyến tính. Trái lại, lặp chỉ số rồi gọi `get(i)` trên `LinkedList` có thể dẫn đến chi phí bậc hai vì mỗi lần truy cập theo chỉ số phải đi qua các node.

```java
// Phù hợp với cả ArrayList và LinkedList khi chỉ cần duyệt tuần tự
for (String value : values) {
    process(value);
}

// Có thể tốn O(n^2) nếu values là LinkedList
for (int i = 0; i < values.size(); i++) {
    process(values.get(i));
}
```

Vòng lặp `for-each` trên một đối tượng `Iterable` sử dụng iterator ở phía dưới. Hãy chọn cách duyệt theo thao tác cần thực hiện: iterator cho duyệt tuần tự và xóa có kiểm soát; `ListIterator` khi cần di chuyển hai chiều hoặc cập nhật tại cursor; stream khi cần biểu đạt pipeline xử lý. Đừng chọn collection chỉ dựa trên tốc độ một phép thử nhỏ mà bỏ qua hợp đồng thứ tự và sửa đổi.

## 7. Kiểm thử hợp đồng và các trường hợp biên

Kiểm thử iterator nên xác nhận các bảo đảm mà API thực sự công bố:

1. **Thứ tự:** kiểm tra trình tự phần tử với collection có thứ tự; với collection không bảo đảm thứ tự, kiểm tra tập phần tử hoặc hành vi nghiệp vụ không phụ thuộc trình tự.
2. **Rỗng và một phần tử:** `hasNext()` phải trả về `false` với collection rỗng; sau phần tử cuối, `next()` ném `NoSuchElementException`.
3. **Xóa:** kiểm tra `remove()` trước `next()`, gọi `remove()` hai lần liên tiếp và xóa sau mỗi lần `next()`; xác nhận hành vi đúng với chính sách được công bố.
4. **Không hỗ trợ sửa đổi:** kiểm tra thao tác bị cấm ném `UnsupportedOperationException` đối với collection bất biến hoặc iterator chỉ đọc.
5. **Thay đổi bên ngoài:** nếu dùng iterator fail-fast, có thể kiểm tra hành vi phát hiện trong trường hợp triển khai đã quy định, nhưng không xây dựng tính đúng đắn của ứng dụng dựa trên việc ngoại lệ luôn xuất hiện.
6. **Đồng thời:** kiểm tra theo mô hình nhất quán được công bố, chẳng hạn snapshot không thấy phần tử thêm sau khi tạo iterator hoặc weakly consistent không giả định một snapshot tuyệt đối. Tránh kiểm thử dựa vào thời điểm thread chạy ngẫu nhiên.

Khi áp dụng mẫu Iterator, hãy coi thứ tự, quyền sửa đổi và an toàn luồng là các phần độc lập của hợp đồng. Việc nêu rõ chúng giúp người dùng API biết kết quả duyệt có ổn định không, thao tác nào được phép và cần phối hợp giữa các luồng ra sao. Nhờ đó, iterator thực hiện đúng vai trò của mẫu thiết kế: cung cấp một cách duyệt tuần tự nhất quán mà không buộc mã sử dụng phải biết cấu trúc lưu trữ bên trong.
