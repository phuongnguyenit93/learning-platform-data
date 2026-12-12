# Kiểu phần tử E, generic và an toàn kiểu khi duyệt

Trong Java, `Iterator<E>` là một giao diện generic. Ký hiệu `E` đại diện cho kiểu phần tử mà iterator trả về. Khi một collection chứa chuỗi, iterator tương ứng có kiểu `Iterator<String>`; khi collection chứa số nguyên, iterator có kiểu `Iterator<Integer>`. Nhờ khai báo kiểu này, trình biên dịch có thể kiểm tra kiểu dữ liệu ngay tại nơi tạo collection và nơi lấy phần tử, giúp mã duyệt không phải ép kiểu thủ công.

Kiểu `E` xuất hiện xuyên suốt hợp đồng giữa aggregate và iterator: `Iterable<E>.iterator()` trả về `Iterator<E>`, còn `Iterator<E>.next()` trả về một giá trị kiểu `E`. Khi cài đặt iterator, hãy giữ cùng tham số kiểu từ collection đến iterator để client nhận đúng kiểu phần tử mà không cần biết cấu trúc lưu trữ bên trong.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của tham số kiểu `E` trong `Iterator<E>` và `Iterable<E>`.
- Cài đặt aggregate và iterator generic để duyệt phần tử an toàn kiểu.
- Nhận biết lỗi do raw type, ép kiểu không an toàn và tính bất biến của generic.
- Sử dụng wildcard khi cần duyệt các collection có kiểu phần tử liên quan.
- Hiểu cách `ListIterator<E>` giữ kiểu phần tử khi duyệt hai chiều và cập nhật danh sách.

## `E` trong hợp đồng Iterator<E>

`E` là tên tham số kiểu (type parameter), không phải một kiểu Java cố định. Tên này có thể là `T`, `TElement` hoặc tên khác; `E` thường được dùng để gợi ý “Element”. Khai báo generic cho phép cùng một giao diện hoạt động với nhiều kiểu phần tử mà vẫn giữ kiểm tra kiểu tại thời điểm biên dịch.

| Thành phần | Hợp đồng liên quan đến `E` | Ý nghĩa |
|---|---|---|
| `Iterable<E>` | `Iterator<E> iterator()` | Aggregate cung cấp iterator có cùng kiểu phần tử |
| `Iterator<E>` | `E next()` | Mỗi lần lấy phần tử, client nhận giá trị kiểu `E` |
| `ListIterator<E>` | `E next()`, `E previous()`, `void set(E e)`, `void add(E e)` | Duyệt danh sách hai chiều và cập nhật phần tử theo cùng kiểu `E` |
| `Collection<E>` | Các thao tác thêm, lấy và duyệt phần tử dùng `E` | Collection giữ một kiểu phần tử nhất quán qua API generic |

Luồng kiểu dữ liệu có thể hình dung như sau:

```mermaid
flowchart LR
    A[Collection<E>] -->|iterator()| B[Iterator<E>]
    B -->|next() trả về E| C[Client nhận E]
```

Ví dụ, nếu `names` có kiểu `List<String>`, thì `names.iterator()` trả về `Iterator<String>`. Vì `next()` trả về `String`, client có thể gọi trực tiếp các phương thức của chuỗi mà không cần ép kiểu:

```java
import java.util.Iterator;
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name.toUpperCase());
}
```

Nếu collection có kiểu `List<Integer>`, iterator tương ứng là `Iterator<Integer>` và `next()` trả về `Integer`. Kiểu phần tử được truyền từ aggregate sang iterator, rồi từ iterator sang client.

## Cài đặt aggregate generic

Một aggregate tự cài đặt nên khai báo tham số kiểu ở cấp lớp, dùng kiểu đó cho dữ liệu nội bộ và trả về `Iterator<E>` từ `iterator()`.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

final class Shelf<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();

    public void add(E item) {
        items.add(item);
    }

    @Override
    public Iterator<E> iterator() {
        return items.iterator();
    }
}
```

`Shelf<E>` có thể lưu bất kỳ kiểu phần tử nào được chọn khi tạo đối tượng. Trường `items` là `List<E>`, vì vậy phương thức `add` chỉ nhận `E`, còn `iterator()` trả về iterator cùng kiểu. ConcreteAggregate ủy quyền lượt duyệt cho danh sách nội bộ nhưng giữ kín danh sách đó.

Client chọn kiểu cụ thể khi khai báo aggregate:

```java
Shelf<String> bookTitles = new Shelf<>();
bookTitles.add("Clean Code");
bookTitles.add("Refactoring");

for (String title : bookTitles) {
    System.out.println(title);
}

Shelf<Integer> scores = new Shelf<>();
scores.add(8);
scores.add(10);

for (Integer score : scores) {
    System.out.println(score + 1);
}
```

Trong `Shelf<String>`, trình biên dịch kiểm tra lời gọi `add` phải nhận `String` và vòng lặp phải nhận từng phần tử như `String`. Trong `Shelf<Integer>`, cùng mã triển khai hoạt động với `Integer`. Dấu `<>` cho phép trình biên dịch suy luận tham số kiểu từ vế trái.

Lời gọi sai kiểu sẽ bị phát hiện khi biên dịch:

```java
Shelf<String> names = new Shelf<>();
names.add("Lan");
// names.add(42); // Lỗi biên dịch: int không thể dùng làm String.
```

Đây là lợi ích chính của generic: lỗi không tương thích kiểu được phát hiện sớm, gần với vị trí dữ liệu được đưa vào collection.

## Tự cài đặt iterator mà vẫn giữ kiểu E

Khi cần quy tắc duyệt riêng, ConcreteAggregate có thể tạo một lớp iterator generic. Tham số `E` của iterator phải nhất quán với tham số `E` của aggregate.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class SnapshotIterator<E> implements Iterator<E> {
    private final List<E> snapshot;
    private int cursor;

    SnapshotIterator(List<E> items) {
        this.snapshot = new ArrayList<>(items);
    }

    @Override
    public boolean hasNext() {
        return cursor < snapshot.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Không còn phần tử để duyệt");
        }
        return snapshot.get(cursor++);
    }
}

final class SnapshotShelf<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();

    public void add(E item) {
        items.add(item);
    }

    @Override
    public Iterator<E> iterator() {
        return new SnapshotIterator<>(items);
    }
}
```

`SnapshotIterator<E>` không cần biết `E` là `String`, `Integer` hay một lớp do ứng dụng định nghĩa. Nó chỉ lưu `List<E>` và trả về `E`. `SnapshotShelf<E>` tạo iterator mới cho mỗi lượt duyệt; constructor của iterator sao chép danh sách để cố định tập phần tử tại thời điểm tạo. Đây là bản sao nông, nên các đối tượng phần tử bên trong vẫn có thể được thay đổi thông qua những tham chiếu khác.

Hợp đồng `Iterator<E>` cũng quy định hành vi khi duyệt hết phần tử: `hasNext()` trả về `false`, và `next()` được gọi khi không còn phần tử phải ném `NoSuchElementException`. Việc trả đúng `E` không thay thế yêu cầu tuân thủ các quy tắc trạng thái này.

## Generic giúp tránh ép kiểu không an toàn

Với collection generic, kiểu phần tử được khai báo một lần và được kiểm tra ở các thao tác tiếp theo:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> cities = new ArrayList<>();
cities.add("Hà Nội");
cities.add("Đà Nẵng");

Iterator<String> it = cities.iterator();
while (it.hasNext()) {
    String city = it.next();
    System.out.println(city.length());
}
```

Nếu bỏ generic và dùng raw type, trình biên dịch không còn kiểm tra nhất quán kiểu phần tử:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List rawCities = new ArrayList(); // Raw type: trình biên dịch phát cảnh báo.
rawCities.add("Hà Nội");
rawCities.add(42);                // Vẫn được chấp nhận.

Iterator<String> it = rawCities.iterator(); // Chuyển đổi không được kiểm tra.
while (it.hasNext()) {
    String city = it.next();      // Có thể ném ClassCastException.
    System.out.println(city);
}
```

Lời gọi `rawCities.add(42)` lọt qua biên dịch vì `rawCities` không có tham số kiểu. Khi `next()` trả về phần tử `Integer` nhưng mã client yêu cầu `String`, phép ép kiểu do trình biên dịch chèn vào có thể thất bại lúc chạy và gây `ClassCastException`.

Vì vậy:

- Khai báo collection và iterator với tham số kiểu cụ thể, ví dụ `List<String>` và `Iterator<String>`.
- Tránh raw type trong mã mới; chỉ dùng khi phải tương tác với API cũ không generic và xử lý cảnh báo chuyển đổi một cách có kiểm soát.
- Không thay thế kiểm tra kiểu generic bằng ép kiểu thủ công sau mỗi lần gọi `next()`.

## Tính bất biến của generic và wildcard

Generic trong Java có tính bất biến (invariant). Dù `Integer` là kiểu con của `Number`, `Iterator<Integer>` không phải kiểu con của `Iterator<Number>`. `Iterator` chủ yếu cung cấp giá trị để đọc, nhưng Java vẫn áp dụng quy tắc bất biến chung cho tham số kiểu. Khi API muốn nhận iterator của bất kỳ kiểu con nào của `Number`, hãy biểu đạt điều đó bằng wildcard giới hạn trên `? extends Number`. Với collection có thao tác thêm phần tử như `List<E>`, tính bất biến còn ngăn mã thêm một `Double` vào danh sách vốn chỉ chứa `Integer` thông qua tham chiếu `List<Number>`.

```java
Iterator<Integer> integers = List.of(1, 2, 3).iterator();
// Iterator<Number> numbers = integers; // Lỗi biên dịch.
```

Khi cần đọc các giá trị thuộc nhiều kiểu con của một kiểu chung, dùng wildcard giới hạn trên `? extends`:

```java
import java.util.List;

static double sum(Iterable<? extends Number> values) {
    double total = 0;
    for (Number value : values) {
        total += value.doubleValue();
    }
    return total;
}

double integerTotal = sum(List.of(1, 2, 3));
double decimalTotal = sum(List.of(1.5, 2.5));
```

`Iterable<? extends Number>` cho phép phương thức nhận `Iterable<Integer>`, `Iterable<Double>` hoặc iterable của kiểu con khác của `Number`. Mỗi phần tử đọc ra được bảo đảm là một `Number`, nên phương thức có thể gọi `doubleValue()` an toàn. Kiểu chính xác của phần tử được giữ kín trong wildcard, vì thế không nên giả định rằng giá trị lấy ra luôn là `Integer` hoặc `Double`.

Với iterator trực tiếp, cách khai báo tương tự là:

```java
import java.util.Iterator;
import java.util.List;

Iterator<? extends Number> numbers = List.of(1, 2, 3).iterator();
Number value = numbers.next();
```

Wildcard `? extends Number` phù hợp khi iterator đóng vai trò nguồn cung cấp giá trị để đọc. `Iterator` không có thao tác thêm phần tử nhận tham số `E`; `remove()` nếu được hỗ trợ chỉ xóa phần tử vừa được duyệt khỏi collection nền, không nhận một giá trị mới. Với `Iterator<?>`, kiểu phần tử không xác định nên kết quả `next()` chỉ có thể được sử dụng an toàn như `Object`.

## `ListIterator<E>` cũng giữ an toàn kiểu

`ListIterator<E>` mở rộng `Iterator<E>` cho danh sách. Ngoài `hasNext()` và `next()`, nó hỗ trợ `hasPrevious()` và `previous()` để duyệt ngược, cùng các thao tác cập nhật tùy chọn như `set(E)` và `add(E)`. Các thao tác này vẫn sử dụng cùng kiểu `E` của danh sách.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;

List<String> steps = new ArrayList<>(List.of("Phân tích", "Triển khai"));
ListIterator<String> cursor = steps.listIterator();

while (cursor.hasNext()) {
    String step = cursor.next();
    if (step.equals("Triển khai")) {
        cursor.set("Lập trình");
        cursor.add("Kiểm thử");
    }
}
```

Ở đây `next()` trả về `String`, còn `set` và `add` chỉ nhận `String`. Trình biên dịch ngăn việc đưa một giá trị có kiểu không phù hợp vào danh sách thông qua iterator. `ListIterator` không hỗ trợ mọi thao tác trong mọi implementation; nếu thao tác cập nhật không được hỗ trợ, lời gọi tương ứng có thể ném `UnsupportedOperationException`.

## Giới hạn của generic ở thời điểm chạy

Java triển khai generic bằng cơ chế type erasure (xóa thông tin tham số kiểu trong biểu diễn runtime). Vì vậy, generic chủ yếu giúp kiểm tra kiểu ở thời điểm biên dịch; không nên xem `Iterator<String>` như một đối tượng runtime có thể tự xác minh rằng mọi phần tử đều là chuỗi.

Một số hệ quả cần nhớ:

- Không thể kiểm tra trực tiếp `value instanceof Iterator<String>` vì `Iterator<String>` không phải kiểu có thể reify ở runtime. Có thể kiểm tra `value instanceof Iterator<?>` khi cần xác định đối tượng có phải iterator hay không.
- Không thể tạo mảng trực tiếp bằng `new E[capacity]` trong một lớp generic thông thường vì kiểu `E` bị xóa ở runtime. Hãy cân nhắc dùng `List<E>` hoặc một thiết kế nhận `Class<E>`/factory nếu thực sự cần tạo mảng có kiểu.
- Raw type và ép kiểu không được kiểm tra có thể phá vỡ bảo đảm mà generic cung cấp, khiến lỗi xuất hiện khi lấy phần tử.
- Tham số kiểu không tự cấm `null`. Nếu collection cho phép `null`, `next()` có thể trả về `null`; ứng dụng cần quy định rõ và kiểm tra null khi cần.

Do đó, hãy giữ kiểu generic xuyên suốt API và tránh để dữ liệu không được kiểm tra đi vào collection. Type erasure không làm mất lợi ích kiểm tra kiểu tại biên dịch, nhưng nó khiến việc trộn raw type và ép kiểu trở nên nguy hiểm.

## Các trường hợp nên kiểm tra

Khi kiểm thử aggregate và iterator generic, hãy xác minh cả kiểu phần tử lẫn hành vi duyệt:

| Trường hợp | Điều cần xác minh |
|---|---|
| Aggregate rỗng | `hasNext()` trả `false`; `next()` ném `NoSuchElementException` |
| Aggregate có một hoặc nhiều phần tử | Mỗi phần tử trả về đúng kiểu `E` và đúng thứ tự đã cam kết |
| Nhiều kiểu tham số | Cùng implementation hoạt động với `String`, `Integer` hoặc kiểu miền nghiệp vụ |
| Truyền phần tử sai kiểu | Trình biên dịch từ chối lời gọi với generic cụ thể |
| Hai iterator trên cùng aggregate | Mỗi iterator giữ trạng thái duyệt riêng theo chính sách đã thiết kế |
| Wildcard `? extends` | Có thể đọc mỗi phần tử như kiểu cha được giới hạn, chẳng hạn `Number` |
| Raw type hoặc ép kiểu không kiểm tra | Cảnh báo được nhận diện; không để lỗi `ClassCastException` lọt vào luồng xử lý bình thường |
| `ListIterator<E>` | `next`, `previous`, `set` và `add` tuân thủ kiểu `E` cùng trạng thái cursor |
| Giá trị `null` | Hành vi được xác định theo chính sách của aggregate và client |

Một bài kiểm tra hữu ích là tạo `Shelf<String>` và `Shelf<Integer>`, thêm phần tử hợp lệ, sau đó duyệt bằng `for-each`. Kiểm tra thêm rằng lời gọi `add` với kiểu không tương thích bị từ chối khi biên dịch. Với API nhận `Iterable<? extends Number>`, truyền cả danh sách số nguyên và số thực để xác minh phương thức chỉ dựa trên hợp đồng `Number`.

## Ghi nhớ

`E` nối kiểu phần tử của aggregate với kiểu phần tử mà iterator trả về. Hãy khai báo `Iterable<E>`, `Iterator<E>` và collection nội bộ bằng cùng tham số kiểu để client nhận phần tử đúng kiểu mà không ép kiểu thủ công. Wildcard `? extends` hữu ích khi đọc từ nhiều kiểu con; raw type và ép kiểu không kiểm tra làm suy yếu an toàn kiểu. `ListIterator<E>` tiếp tục giữ cùng hợp đồng kiểu khi duyệt hai chiều và cập nhật danh sách.
