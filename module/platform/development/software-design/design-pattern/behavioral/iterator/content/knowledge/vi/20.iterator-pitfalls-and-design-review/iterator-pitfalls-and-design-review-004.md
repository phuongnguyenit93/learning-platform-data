# Tái sử dụng cùng iterator cho nhiều lượt duyệt độc lập

Iterator là một cursor có trạng thái. Mỗi lần gọi `next()` làm cursor tiến đến phần tử tiếp theo; khi đã đi hết nguồn, iterator ở trạng thái cạn. Interface `Iterator` của Java không có phương thức đưa cursor trở về đầu. Vì vậy, một đối tượng iterator đã được dùng cho một lượt duyệt không thể mặc nhiên được dùng lại như một lượt duyệt độc lập thứ hai.

Để duyệt cùng dữ liệu nhiều lần, cần phân biệt hai việc:

- **Tái sử dụng nguồn dữ liệu:** yêu cầu một iterator mới từ một đối tượng `Iterable` có thể tạo cursor mới.
- **Tái sử dụng cùng đối tượng iterator:** tiếp tục gọi phương thức trên đúng cursor đã tiến triển. Việc này tiếp tục từ vị trí hiện tại hoặc không còn phần tử, không bắt đầu một lượt mới.

Phân biệt hai khái niệm này giúp tránh lỗi kết quả rỗng ở lượt thứ hai, lỗi vòng lặp lồng nhau và lỗi thiết kế API giữ cursor dùng chung.

## 1. Iterator là cursor tiến một chiều

Một iterator thường có trạng thái nội bộ tương ứng với vị trí tiếp theo cần trả về. Ví dụ:

```java
List<String> colors = List.of("đỏ", "xanh", "vàng");
Iterator<String> iterator = colors.iterator();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}

System.out.println(iterator.hasNext()); // false
```

Sau vòng lặp, cursor đã cạn. Gọi `hasNext()` lần nữa vẫn trả về `false`; gọi `next()` sẽ ném `NoSuchElementException`. Gọi `hasNext()` không đặt lại vị trí, và interface `Iterator` không định nghĩa thao tác `rewind()` hoặc `reset()`.

Lỗi thường gặp là lưu iterator rồi gọi lại phương thức xử lý:

```java
Iterator<String> iterator = colors.iterator();

printAll(iterator); // In đủ ba màu
printAll(iterator); // Không in gì vì iterator đã cạn
```

```java
static <T> void printAll(Iterator<T> iterator) {
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

Lần gọi thứ hai không phải là lượt duyệt mới. Phương thức `printAll` nhận một cursor đang cạn nên vòng lặp không chạy. Nếu hợp đồng của `printAll` yêu cầu có thể gọi nhiều lần để duyệt lại dữ liệu, nhận một `Iterable<T>` hoặc một factory tạo iterator sẽ phù hợp hơn.

## 2. Yêu cầu iterator mới từ Iterable

`Iterable<T>` cung cấp phương thức `iterator()` để mã gọi yêu cầu một cursor. Với collection tiêu chuẩn như `ArrayList`, mỗi lần gọi `iterator()` tạo iterator mới có vị trí ban đầu độc lập:

```java
List<String> colors = List.of("đỏ", "xanh", "vàng");

Iterator<String> firstPass = colors.iterator();
Iterator<String> secondPass = colors.iterator();

System.out.println(firstPass.next());  // đỏ
System.out.println(firstPass.next());  // xanh
System.out.println(secondPass.next()); // đỏ
```

Hai cursor cùng đọc một nguồn nhưng theo dõi vị trí riêng. Tiến `firstPass` không làm `secondPass` tiến theo. Sau khi một cursor cạn, có thể gọi `colors.iterator()` để lấy cursor mới cho lượt tiếp theo.

Hãy truyền `Iterable<T>` cho phương thức cần duyệt dữ liệu nhiều lần:

```java
static void printTwice(Iterable<String> source) {
    System.out.println("Lượt 1:");
    for (String value : source) {
        System.out.println(value);
    }

    System.out.println("Lượt 2:");
    for (String value : source) {
        System.out.println(value);
    }
}

List<String> colors = List.of("đỏ", "xanh", "vàng");
printTwice(colors);
```

Mỗi vòng `for-each` yêu cầu iterator từ `source`. Với `List`, hai vòng lặp vì thế bắt đầu từ đầu. Phương thức cũng thể hiện rõ yêu cầu của nó: cần một nguồn có thể cung cấp iterator cho mỗi lượt duyệt, chứ không cần một cursor đã được người gọi tiến triển.

Tuy nhiên, kiểu `Iterable` tự nó không đảm bảo mọi triển khai đều tạo cursor mới hoặc có thể duyệt lại. Một lớp tự viết có thể trả về cùng iterator đã lưu trong field. Nếu API hứa hỗ trợ nhiều lượt duyệt, chính lớp đó phải thực hiện hợp đồng và có kiểm thử tương ứng.

## 3. Không lưu iterator dùng chung bên trong Iterable

Một anti-pattern là tạo iterator một lần trong constructor rồi trả về đúng đối tượng đó mỗi khi có lời gọi `iterator()`:

```java
// Thiết kế sai nếu lớp hứa hỗ trợ nhiều lượt duyệt
public final class BadCatalog implements Iterable<String> {
    private final Iterator<String> cursor;

    public BadCatalog(List<String> values) {
        this.cursor = values.iterator();
    }

    @Override
    public Iterator<String> iterator() {
        return cursor;
    }
}
```

Mọi vòng lặp trên `BadCatalog` đều nhận cùng một cursor. Lượt đầu tiêu thụ dữ liệu, khiến lượt sau bắt đầu từ vị trí đã tiến hoặc đã cạn. Hai vòng lặp lồng nhau trên cùng đối tượng cũng có thể làm vòng trong tiêu thụ mất phần tử mà vòng ngoài cần.

Giải pháp là lưu nguồn dữ liệu hoặc trạng thái bất biến cần thiết, rồi tạo iterator mới trong mỗi lần gọi:

```java
public final class Catalog implements Iterable<String> {
    private final List<String> values;

    public Catalog(List<String> values) {
        this.values = List.copyOf(values);
    }

    @Override
    public Iterator<String> iterator() {
        return values.iterator();
    }
}
```

Ở đây, `Catalog` lưu danh sách bất biến và trả về một iterator mới của danh sách trong mỗi lần gọi. Người dùng có thể duyệt nhiều lần hoặc tạo hai cursor đồng thời. Việc `List.copyOf()` cũng ngăn cấu trúc dữ liệu nguồn bị thay đổi thông qua list đầu vào sau khi tạo catalog; đây là bản sao nông nên các đối tượng phần tử mutable vẫn có thể thay đổi trạng thái bên trong.

Không nhất thiết mọi `Iterable` đều phải tạo snapshot. Nếu collection nền được phép thay đổi, các iterator mới có thể cùng quan sát collection đó và vẫn chịu quy tắc sửa đổi của triển khai, chẳng hạn fail-fast. Hãy chọn và công bố chính sách dữ liệu phù hợp với API.

## 4. Khi chỉ có Iterator một lần: tạo bản lưu để duyệt lại

Không phải nguồn nào cũng có thể tạo iterator mới. Một iterator đọc từ file đang mở, socket, cursor cơ sở dữ liệu hoặc kết quả phân tích dữ liệu trực tuyến có thể chỉ tiêu thụ được một lần. Khi cần nhiều lượt xử lý trên dữ liệu đó, một lựa chọn là đọc iterator một lần và lưu các phần tử vào collection:

```java
static <T> List<T> materialize(Iterator<T> source) {
    List<T> values = new ArrayList<>();
    while (source.hasNext()) {
        values.add(source.next());
    }
    return List.copyOf(values);
}

Iterator<String> incoming = readIncomingValues();
List<String> snapshot = materialize(incoming);

printAll(snapshot.iterator());
printAll(snapshot.iterator());
```

`materialize` tiêu thụ iterator gốc đúng một lần. Danh sách snapshot sau đó có thể tạo nhiều iterator độc lập. Cách này phù hợp khi dữ liệu hữu hạn và có thể lưu trong bộ nhớ.

Đổi lại, chi phí bộ nhớ tăng theo số phần tử, và phải đọc hết nguồn trước khi bắt đầu các lượt xử lý tiếp theo. Với nguồn rất lớn, vô hạn hoặc có độ trễ cao, không nên mặc định materialize toàn bộ. Có thể cần xử lý theo luồng một lần, ghi dữ liệu trung gian ra đĩa, phân trang hoặc thiết kế thuật toán giữ lại phần dữ liệu tối thiểu cần cho lượt tiếp theo.

Snapshot cấu trúc cũng không đồng nghĩa snapshot sâu. `List.copyOf()` bảo vệ cấu trúc danh sách, nhưng nếu phần tử là đối tượng mutable thì những thay đổi trên đối tượng đó vẫn được nhìn thấy qua các lượt duyệt. Nếu yêu cầu mỗi lượt có trạng thái phần tử hoàn toàn độc lập, cần sao chép hoặc chuyển đổi phần tử theo chính sách rõ ràng.

## 5. Dùng Supplier khi cần factory tạo iterator

Đôi khi một phương thức cần nhận khả năng tạo cursor thay vì nhận một `Iterable` đầy đủ. Có thể biểu đạt điều đó bằng `Supplier<Iterator<T>>`:

```java
static <T> void printTwice(Supplier<Iterator<T>> iteratorFactory) {
    printAll(iteratorFactory.get());
    printAll(iteratorFactory.get());
}

List<String> colors = List.of("đỏ", "xanh", "vàng");
printTwice(colors::iterator);
```

Mỗi lần gọi `get()` phải cung cấp một iterator mới theo hợp đồng của factory. Nếu supplier chỉ trả về một biến iterator đã lưu, lỗi cũ vẫn còn nguyên:

```java
Iterator<String> shared = colors.iterator();
Supplier<Iterator<String>> wrongFactory = () -> shared;
```

Đoạn này không phải factory tạo cursor mới; nó chỉ trả đi trả lại cùng một đối tượng. Khi dùng `Supplier`, hãy kiểm thử tính độc lập của kết quả qua nhiều lần gọi `get()`.

Chọn `Iterable<T>` khi đối tượng biểu diễn một nguồn có thể yêu cầu iterator theo cách tự nhiên, đặc biệt khi cần dùng `for-each`. Chọn `Supplier<Iterator<T>>` khi API thực sự cần một hàm tạo cursor và muốn làm rõ thời điểm tạo. Cả hai cách đều phụ thuộc vào hợp đồng của nguồn; kiểu tham số không tự làm cho dữ liệu có thể đọc lại.

## 6. Phân biệt Iterator, Iterable và Stream

Các API này có liên quan nhưng không thay thế nhau:

| Kiểu | Ý nghĩa | Khả năng dùng lại |
| --- | --- | --- |
| `Iterator<T>` | Một cursor có trạng thái đang duyệt nguồn. | Tiếp tục từ vị trí hiện tại; không có thao tác reset chuẩn. |
| `Iterable<T>` | Một đối tượng cung cấp iterator khi được yêu cầu. | Có thể duyệt lại nếu triển khai trả về cursor phù hợp và nguồn hỗ trợ điều đó. |
| `Stream<T>` | Pipeline xử lý dữ liệu theo kiểu khai báo. | Một stream chỉ được tiêu thụ một lần; thao tác terminal kết thúc việc sử dụng stream đó. |

Ví dụ stream không thể dùng lại sau thao tác terminal:

```java
Stream<String> stream = colors.stream();
long count = stream.count();

// stream.forEach(System.out::println);
// IllegalStateException: stream đã được vận hành hoặc đóng
```

Nếu cần hai pipeline độc lập, tạo stream mới từ nguồn có thể lặp lại:

```java
Supplier<Stream<String>> streamFactory = colors::stream;

long count = streamFactory.get().count();
streamFactory.get().forEach(System.out::println);
```

Tương tự như iterator factory, supplier chỉ tạo stream mới nếu nguồn phía dưới có thể cung cấp dữ liệu lần nữa. Một stream được tạo từ nguồn một lần dùng hoặc từ iterator đã tiêu thụ không tự nhiên trở thành có thể lặp lại.

## 7. Vòng lặp lồng nhau cần cursor mới cho mỗi lượt trong

Khi tạo tích Descartes hoặc so sánh mọi phần tử với mọi phần tử khác, vòng trong cần bắt đầu lại từ đầu cho mỗi phần tử của vòng ngoài. Với `Iterable` có thể lặp lại, dùng `for-each` thể hiện đúng ý định:

```java
List<Integer> values = List.of(1, 2, 3);
List<String> pairs = new ArrayList<>();

for (int left : values) {
    for (int right : values) {
        pairs.add(left + ":" + right);
    }
}
```

Nếu tự điều khiển cursor, tạo iterator trong bên trong vòng ngoài:

```java
Iterator<Integer> outer = values.iterator();
while (outer.hasNext()) {
    int left = outer.next();
    Iterator<Integer> inner = values.iterator();

    while (inner.hasNext()) {
        int right = inner.next();
        process(left, right);
    }
}
```

Không tạo `inner` một lần trước vòng ngoài rồi dùng lại. Sau lượt đầu tiên, iterator trong sẽ cạn; các lượt ngoài sau không còn dữ liệu để ghép. Cũng không dùng chung một iterator cho cả hai vòng, vì vòng trong sẽ tiêu thụ cursor mà vòng ngoài đang cần.

Nếu nguồn chỉ có một iterator một lần, việc gọi lại `iterator()` không khả thi. Hãy chuyển nguồn thành snapshot nếu dữ liệu hữu hạn và phù hợp với bộ nhớ, hoặc thiết kế thuật toán một lượt thay vì giả định vòng trong có thể khởi động lại.

## 8. Resettable iterator có phải giải pháp không?

Java không cung cấp thao tác reset trong `Iterator`. Một ứng dụng có thể định nghĩa interface riêng:

```java
public interface ResettableIterator<T> extends Iterator<T> {
    void reset();
}
```

Đây là hợp đồng mở rộng do ứng dụng tự thiết kế, không phải hành vi chuẩn của mọi iterator. Tài liệu của nó cần trả lời: reset đưa cursor về đầu nguồn hay về checkpoint; dữ liệu nguồn có thể thay đổi giữa hai lượt không; reset có đọc lại nguồn bên ngoài không; và `remove()` trước đó ảnh hưởng ra sao. Với nguồn file hoặc mạng, reset có thể cần mở lại tài nguyên, không phải chỉ gán lại một chỉ số.

Nếu chỉ cần duyệt một collection nhiều lần, yêu cầu iterator mới từ `Iterable` thường đơn giản hơn. Chỉ tạo resettable iterator khi việc giữ một cursor có khả năng quay lại là một phần cần thiết và có thể thực hiện rõ ràng trong miền ứng dụng.

## 9. Kiểm thử hợp đồng nhiều lượt duyệt

Một bộ kiểm thử nên xác nhận hành vi mà API cam kết, thay vì chỉ kiểm tra một vòng lặp đơn. Với một `Iterable` được thiết kế để lặp lại, có thể kiểm tra:

1. Hai lần gọi `iterator()` tạo cursor có tiến triển độc lập.
2. Mỗi lượt mới bắt đầu tại vị trí được công bố, thường là phần tử đầu tiên.
3. Duyệt hết iterator thứ nhất không làm iterator thứ hai cạn theo.
4. Vòng lặp lồng nhau tạo iterator trong mới ở mỗi lượt ngoài.
5. Nguồn rỗng cho kết quả rỗng ở mọi lượt; nguồn một phần tử vẫn có cùng kết quả ở lượt sau.
6. Iterator cạn trả `false` từ `hasNext()` và ném `NoSuchElementException` nếu gọi `next()`.
7. Nếu nguồn được công bố là một lần dùng, API không hứa có thể lặp lại; kiểm thử xác nhận hành vi được tài liệu hóa.

Ví dụ JUnit 5 kiểm tra hai cursor độc lập trên một `Iterable`:

```java
@Test
void iterableCreatesIndependentIteratorsForRepeatedPasses() {
    Iterable<Integer> source = List.of(10, 20, 30);
    Iterator<Integer> first = source.iterator();
    Iterator<Integer> second = source.iterator();

    assertEquals(Integer.valueOf(10), first.next());
    assertEquals(Integer.valueOf(10), second.next());
    assertEquals(Integer.valueOf(20), first.next());
    assertEquals(Integer.valueOf(20), second.next());

    assertEquals(List.of(10, 20, 30), collect(source.iterator()));
}

private static <T> List<T> collect(Iterator<T> iterator) {
    List<T> result = new ArrayList<>();
    while (iterator.hasNext()) {
        result.add(iterator.next());
    }
    return result;
}
```

Đặt phương thức kiểm thử và helper trong cùng lớp test, với các import JUnit 5, `ArrayList`, `Iterator` và `List`. Việc xen kẽ `next()` giúp phát hiện triển khai trả về cùng cursor; lượt thứ ba xác nhận iterator mới vẫn đọc được toàn bộ nguồn sau khi hai cursor khác đã tiến triển.

Nếu kiểm thử một factory, gọi factory nhiều lần và kiểm tra kết quả theo cùng cách. Không nhất thiết phải dùng `assertNotSame()` làm bằng chứng duy nhất: hai iterator có thể là đối tượng khác nhau nhưng vẫn chia sẻ sai trạng thái cursor. Điều quan trọng là kiểm tra hành vi tiến triển độc lập.

## 10. Thay đổi collection và an toàn luồng

Các iterator mới có thể có vị trí độc lập nhưng vẫn dùng chung collection nền. Điều đó không có nghĩa chúng là snapshot hoặc an toàn luồng.

- Nếu collection như `ArrayList` bị thay đổi cấu trúc trong khi iterator đang hoạt động, iterator fail-fast có thể ném `ConcurrentModificationException`. Cơ chế này chỉ best-effort và không phải khóa.
- Nếu một iterator xóa phần tử bằng `remove()`, collection nền thay đổi; iterator khác trên cùng collection có thể bị ảnh hưởng theo chính sách của triển khai.
- Nếu cần snapshot ổn định cho nhiều lượt, tạo bản sao dữ liệu phù hợp trước khi duyệt.
- Không chia sẻ cùng một iterator cho nhiều thread cùng gọi `next()` nếu không có cơ chế đồng bộ được thiết kế rõ ràng.
- Collection concurrent có thể cung cấp iterator weakly consistent hoặc snapshot; hãy đọc và kiểm thử đúng bảo đảm của triển khai cụ thể.

Khi dữ liệu có thể thay đổi giữa các lượt, cần quyết định lượt thứ hai phải thấy dữ liệu mới nhất hay phải duyệt đúng snapshot của lượt đầu. Tạo iterator mới từ collection mutable thường có thể quan sát trạng thái collection tại thời điểm tạo cursor, còn bản sao snapshot cố định dữ liệu theo thời điểm sao chép. Hợp đồng API nên nói rõ lựa chọn này.

## 11. Chọn cách thiết kế phù hợp

| Nhu cầu | Cách tiếp cận phù hợp |
| --- | --- |
| Duyệt một collection nhiều lần | Nhận `Iterable<T>` và gọi `iterator()` cho mỗi lượt. |
| Tạo cursor theo yêu cầu | Truyền `Supplier<Iterator<T>>` có hợp đồng tạo iterator mới. |
| Dữ liệu đầu vào chỉ đọc một lần, cần nhiều lượt sau đó | Materialize vào collection hoặc lưu snapshot phù hợp. |
| Nguồn lớn hoặc vô hạn | Thiết kế xử lý một lượt, phân trang hoặc lưu trung gian; tránh giữ toàn bộ dữ liệu trong RAM. |
| Cần quay lại checkpoint | Định nghĩa cursor chuyên biệt với hợp đồng reset rõ ràng. |

Không truyền một `Iterator<T>` cho API cần tự khởi động nhiều lượt duyệt độc lập. Truyền nguồn `Iterable<T>` hoặc một factory nếu có thể tạo cursor mới; nếu nguồn chỉ dùng một lần, hãy biểu đạt rõ giới hạn đó và chọn chiến lược lưu hoặc xử lý một lượt. Làm rõ sự khác nhau giữa nguồn, cursor và snapshot giúp API Iterator dễ dùng đúng, dễ kiểm thử và ít phát sinh lỗi trạng thái dùng chung.
