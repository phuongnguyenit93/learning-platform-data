# `forEachRemaining()`: duyệt phần còn lại từ vị trí hiện tại

Trong chương **Hợp đồng `Iterator<E>` trong Java** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta tìm hiểu phương thức `forEachRemaining()` của `Iterator<E>`. Phương thức này cho phép xử lý lần lượt tất cả phần tử còn lại của một lượt duyệt bằng một hành động (`Consumer`), bắt đầu đúng từ vị trí mà iterator đang đứng. Nó hữu ích khi đã đọc một phần dữ liệu bằng `next()` và muốn xử lý phần còn lại mà không cần viết lại vòng lặp.

## 1. Chữ ký và mục đích

Từ Java 8, `Iterator<E>` cung cấp phương thức mặc định:

```java
default void forEachRemaining(Consumer<? super E> action)
```

Phương thức nhận một `Consumer` để xử lý từng phần tử. Kiểu `Consumer<? super E>` cho phép truyền vào một hành động chấp nhận `E` hoặc một kiểu cha của `E`. Phương thức trả về `void`: nó thực hiện hành động trên các phần tử còn lại và không tạo danh sách kết quả.

Hợp đồng của phương thức có thể diễn đạt như sau:

- Gọi `action` cho từng phần tử còn lại của iterator.
- Dừng khi đã xử lý hết phần tử hoặc khi `action` ném ngoại lệ.
- Giữ thứ tự duyệt nếu iterator có quy định thứ tự.
- Chuyển tiếp ngoại lệ do `action` ném ra cho bên gọi.
- Ném `NullPointerException` nếu `action` là `null`.

`forEachRemaining()` là phương thức mặc định (`default method`), vì vậy một lớp triển khai `Iterator` có thể thừa hưởng cách thực hiện có sẵn mà không cần tự viết lại phương thức này. Lớp iterator chuyên biệt vẫn có thể ghi đè nếu có cách duyệt tối ưu, miễn là giữ đúng hợp đồng.

## 2. Phương thức bắt đầu từ vị trí hiện tại

Iterator lưu trạng thái của một lượt duyệt. Mỗi lần `next()` thành công, iterator trả về phần tử kế tiếp và tiến trạng thái sang vị trí sau phần tử đó. `forEachRemaining()` tiếp tục từ vị trí này; nó không quay lại đầu tập hợp.

Ví dụ, với dãy `10, 20, 30, 40`:

```text
Ban đầu:                 ^ 10  20  30  40
Sau iterator.next():     10 ^ 20  30  40
Sau forEachRemaining():  10  20  30  40 ^
```

Dấu `^` biểu diễn vị trí sẽ đọc tiếp. Sau khi `next()` trả về `10`, `forEachRemaining()` chỉ xử lý `20`, `30` và `40`. Phần tử `10` đã được lấy ra khỏi phần còn lại của lượt duyệt.

`ListIterator<E>` cũng kế thừa phương thức này. Khi gọi `forEachRemaining()` trên một `ListIterator`, phương thức tiếp tục theo chiều tiến bằng `next()` từ vị trí con trỏ hiện tại; nó không duyệt ngược bằng `previous()`.

## 3. Ví dụ sử dụng với `Iterator`

Đoạn mã sau đọc phần tử đầu tiên bằng `next()`, sau đó thu thập các phần tử còn lại bằng `forEachRemaining()`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<Integer> numbers = Arrays.asList(10, 20, 30, 40);
Iterator<Integer> iterator = numbers.iterator();

Integer first = iterator.next();
System.out.println(first); // 10

List<Integer> remaining = new ArrayList<>();
iterator.forEachRemaining(remaining::add);

System.out.println(remaining); // [20, 30, 40]
System.out.println(iterator.hasNext()); // false
```

`remaining::add` là tham chiếu phương thức tương đương với lambda `value -> remaining.add(value)`. Với mỗi phần tử còn lại, `forEachRemaining()` gọi hành động này để thêm giá trị vào danh sách `remaining`.

Ta cũng có thể xử lý trực tiếp mà không lưu kết quả:

```java
Iterator<String> iterator = Arrays.asList("An", "Bình", "Chi").iterator();

iterator.next(); // Đã lấy "An".
iterator.forEachRemaining(name -> System.out.println("Xin chào " + name));
```

Hành động được gọi cho `Bình` rồi `Chi`. Không có lời gọi nào xử lý lại `An` trong cùng lượt duyệt.

## 4. Cách hoạt động của triển khai mặc định

Triển khai mặc định của `Iterator` về cơ bản tương đương với vòng lặp sau:

```java
import java.util.Objects;
import java.util.function.Consumer;

default void forEachRemaining(Consumer<? super E> action) {
    Objects.requireNonNull(action);

    while (hasNext()) {
        action.accept(next());
    }
}
```

Đây là cách diễn đạt ý tưởng của triển khai mặc định; khi tự cài đặt một iterator, ta thường không cần viết lại đoạn mã này. Vòng lặp kiểm tra `hasNext()`, lấy phần tử bằng `next()` rồi chuyển phần tử đó cho `action.accept()`.

Từ cách hoạt động này có thể rút ra ba điểm:

1. `hasNext()` chỉ kiểm tra còn phần tử hay không; nó không tự tiến iterator.
2. `next()` lấy phần tử và cập nhật vị trí duyệt trước khi hành động nhận giá trị.
3. Khi `hasNext()` trả về `false`, vòng lặp kết thúc và iterator đã hết phần tử còn lại.

## 5. Iterator tự cài đặt vẫn dùng được `forEachRemaining()`

Vì `forEachRemaining()` là phương thức mặc định của `Iterator`, một iterator tự cài đặt chỉ cần triển khai các thao tác cơ bản phù hợp với nguồn dữ liệu. Ví dụ dưới đây tạo một dãy số nguyên từ `start` đến trước `endExclusive`:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class NumberRange implements Iterable<Integer> {
    private final int start;
    private final int endExclusive;

    NumberRange(int start, int endExclusive) {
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

Sử dụng iterator của `NumberRange`:

```java
NumberRange range = new NumberRange(1, 5);
Iterator<Integer> iterator = range.iterator();

System.out.println(iterator.next()); // 1
iterator.forEachRemaining(System.out::println); // 2, 3, 4
```

`NumberRange` không cần ghi đè `forEachRemaining()`. Iterator ẩn danh do `iterator()` tạo ra đã thừa hưởng triển khai mặc định, và triển khai đó sử dụng `hasNext()` cùng `next()` mà lớp cung cấp.

Mỗi lần gọi `range.iterator()` tạo một lượt duyệt mới bắt đầu từ `start`. Nhưng nếu gọi `forEachRemaining()` lần thứ hai trên **cùng một iterator** sau khi lần đầu đã xử lý hết phần tử, lần gọi thứ hai không xử lý thêm giá trị nào.

## 6. So sánh với vòng lặp `while` và `Iterable.forEach()`

Ba cách duyệt dưới đây có mục đích gần nhau nhưng điểm bắt đầu khác nhau:

| Cách duyệt | Bắt đầu từ đâu? | Có thể dừng sớm theo điều kiện thông thường? |
|---|---|---|
| `while (iterator.hasNext())` | Vị trí hiện tại của iterator | Có, dùng `break` hoặc điều kiện vòng lặp. |
| `iterator.forEachRemaining(action)` | Vị trí hiện tại của iterator | Không có `break` trực tiếp trong `Consumer`. |
| `iterable.forEach(action)` | Đầu lượt duyệt do `Iterable` cung cấp | Không có `break` trực tiếp trong `Consumer`. |

Ví dụ, `Iterable.forEach()` thường xử lý toàn bộ phần tử của tập hợp:

```java
List<String> names = Arrays.asList("An", "Bình", "Chi");
names.forEach(System.out::println);
```

Trong khi đó, `Iterator.forEachRemaining()` chỉ xử lý phần còn lại của một iterator cụ thể:

```java
Iterator<String> iterator = names.iterator();
System.out.println(iterator.next()); // An
iterator.forEachRemaining(System.out::println); // Bình, Chi
```

Nếu cần dừng khi gặp một điều kiện, chẳng hạn chỉ tìm đến tên đầu tiên bắt đầu bằng một ký tự nhất định, vòng lặp `while` thường phù hợp hơn:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        System.out.println("Đã tìm thấy: " + name);
        break;
    }
}
```

`return` bên trong lambda chỉ kết thúc lần gọi lambda hiện tại; nó không kết thúc toàn bộ `forEachRemaining()`. Vì vậy, không dùng `return` như cách thay thế cho `break`.

## 7. Ngoại lệ và tác động của hành động

`forEachRemaining()` thực thi hành động do client cung cấp. Hành động có thể in dữ liệu, cập nhật một bộ tích lũy hoặc gọi một phương thức khác. Cần lưu ý các tình huống sau:

- **Hành động ném ngoại lệ:** ngoại lệ được chuyển tiếp cho bên gọi và quá trình duyệt dừng tại đó. Phương thức không tự bắt ngoại lệ để tiếp tục với phần tử sau.
- **Hành động là `null`:** lời gọi ném `NullPointerException`.
- **Iterator đã hết phần tử:** không có phần tử nào được chuyển cho hành động; lời gọi không làm phát sinh một phần tử giả.
- **Hành động thay đổi collection:** hợp đồng của `forEachRemaining()` quy định hành vi không xác định nếu hành động sửa đổi collection trong khi duyệt, kể cả gọi `remove()` hoặc phương thức thay đổi khác trên iterator, trừ khi lớp ghi đè đã quy định chính sách riêng. Không dựa vào fail-fast để xem đây là cách sửa dữ liệu an toàn.

Ví dụ không nên làm:

```java
// Không nên thay đổi cấu trúc names trong callback của forEachRemaining.
Iterator<String> iterator = names.iterator();
iterator.forEachRemaining(name -> {
    if (name.startsWith("B")) {
        names.remove(name);
    }
});
```

Nếu cần xóa phần tử khi duyệt, hãy dùng vòng lặp tường minh và `Iterator.remove()` khi iterator hỗ trợ thao tác này:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        iterator.remove();
    }
}
```

`remove()` là thao tác tùy chọn. Nếu iterator không hỗ trợ, nó có thể ném `UnsupportedOperationException`. Với `ListIterator`, có thể cân nhắc `remove()`, `set()` hoặc `add()` trong vòng lặp tường minh theo đúng hợp đồng của từng thao tác.

## 8. Duyệt đồng thời và trạng thái sau khi xử lý

`forEachRemaining()` không tạo khóa và không làm cho iterator an toàn khi nhiều luồng cùng truy cập. Nếu nhiều luồng cùng gọi phương thức trên một iterator, trạng thái con trỏ có thể bị tranh chấp. Nếu một luồng thay đổi collection nền trong khi luồng khác đang chạy `forEachRemaining()`, hành vi phụ thuộc vào hợp đồng của collection và iterator.

Với `ArrayList`, iterator có cơ chế fail-fast theo hướng best-effort khi phát hiện sửa đổi cấu trúc không được thực hiện qua chính iterator. Đây là cơ chế phát hiện lỗi, không phải bảo đảm đồng bộ và không bảo đảm phát hiện mọi thay đổi đồng thời. Một số collection đồng thời cung cấp iterator weakly consistent hoặc snapshot; cần đọc hợp đồng của kiểu dữ liệu cụ thể.

Sau khi `forEachRemaining()` xử lý hết phần tử, `hasNext()` thông thường trả về `false`. Gọi `next()` sau đó sẽ ném `NoSuchElementException` theo hợp đồng `Iterator`. `Iterator` không có phương thức đặt lại con trỏ; nếu cần duyệt lại một nguồn `Iterable`, hãy yêu cầu iterator mới bằng `iterable.iterator()`.

## 9. Kiểm thử các trường hợp biên

Khi kiểm thử `forEachRemaining()`, cần xác nhận phương thức bắt đầu từ vị trí hiện tại, xử lý đúng phần tử còn lại và xử lý được trường hợp rỗng. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ForEachRemainingTest {
    @Test
    void processesOnlyElementsAfterCurrentPosition() {
        Iterator<Integer> iterator = Arrays.asList(10, 20, 30).iterator();
        assertEquals(Integer.valueOf(10), iterator.next());

        List<Integer> visited = new ArrayList<>();
        iterator.forEachRemaining(visited::add);

        assertEquals(Arrays.asList(20, 30), visited);
        assertFalse(iterator.hasNext());
    }

    @Test
    void emptyIteratorDoesNotInvokeAction() {
        Iterator<Integer> iterator = new ArrayList<Integer>().iterator();
        List<Integer> visited = new ArrayList<>();

        iterator.forEachRemaining(visited::add);

        assertEquals(0, visited.size());
        assertFalse(iterator.hasNext());
    }

    @Test
    void nullActionIsRejected() {
        Iterator<Integer> iterator = Arrays.asList(1, 2).iterator();

        assertThrows(NullPointerException.class,
            () -> iterator.forEachRemaining(null));
    }
}
```

Các bài kiểm thử này bao phủ ba điểm quan trọng: iterator có thể đã tiến một phần trước khi gọi phương thức; iterator rỗng không gọi hành động; và hành động không hợp lệ phải được báo lỗi. Có thể bổ sung kiểm thử khi `Consumer` ném ngoại lệ để xác nhận ngoại lệ được truyền tới client.

## Ghi nhớ

- `Iterator.forEachRemaining(action)` xử lý toàn bộ phần tử còn lại bắt đầu từ vị trí hiện tại.
- Phương thức có từ Java 8, nhận `Consumer<? super E>` và trả về `void`.
- Triển khai mặc định lặp qua `hasNext()` và `next()`, sau đó chuyển từng giá trị cho `action.accept()`.
- Phương thức dừng khi hết phần tử hoặc khi hành động ném ngoại lệ; nó không có cơ chế `break` trực tiếp.
- Không sửa đổi collection trong callback trừ khi iterator cụ thể quy định rõ cách xử lý.
- Sau khi duyệt hết, hãy tạo iterator mới từ `Iterable` nếu cần bắt đầu một lượt duyệt khác.
