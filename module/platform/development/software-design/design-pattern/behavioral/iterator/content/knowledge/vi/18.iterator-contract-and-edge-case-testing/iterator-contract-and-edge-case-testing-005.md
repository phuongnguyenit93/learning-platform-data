# Kiểm thử `next()` trực tiếp và `next()` sau khi đã hết phần tử

Một iterator thường được sử dụng qua vòng lặp `while (iterator.hasNext())`, nhưng mã gọi iterator cũng có thể gọi `next()` trực tiếp. Vì vậy, kiểm thử chỉ chạy vòng lặp `while` chưa đủ để xác nhận hợp đồng của `Iterator`. Ta cần kiểm tra cả trường hợp iterator rỗng, gọi `next()` khi vẫn còn phần tử và gọi `next()` sau khi phần tử cuối cùng đã được trả về.

Trong Java, `Iterator<E>` mô tả cách truy cập tuần tự các phần tử mà không yêu cầu mã sử dụng biết cấu trúc lưu trữ bên trong. Hợp đồng của `next()` rất rõ: trả về phần tử kế tiếp nếu còn phần tử; nếu không còn, ném `NoSuchElementException`. Một iterator không được dùng `null` để báo hết phần tử, vì `null` cũng có thể là một phần tử hợp lệ của collection.

## 1. Phân biệt `hasNext()` và `next()`

- `hasNext()` trả về `true` nếu iterator còn phần tử tiếp theo, và `false` nếu đã hết. Phương thức này giúp mã gọi quyết định có nên tiếp tục duyệt.
- `next()` lấy và trả về phần tử tiếp theo, đồng thời chuyển vị trí duyệt sang phần tử kế tiếp. Nếu không còn phần tử, phương thức phải ném `NoSuchElementException`.

Hai phương thức có nhiệm vụ khác nhau. `hasNext()` kiểm tra khả năng tiếp tục; `next()` thực sự lấy phần tử. Gọi `hasNext()` nhiều lần liên tiếp không được làm mất phần tử hoặc khiến iterator tiến thêm. Ngược lại, gọi `next()` trực tiếp là hợp lệ: mã gọi không bắt buộc phải gọi `hasNext()` ngay trước mỗi lần gọi `next()`.

Ví dụ cách dùng phổ biến:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

Ví dụ gọi trực tiếp:

```java
Iterator<String> iterator = names.iterator();
String first = iterator.next();
String second = iterator.next();
```

Đoạn thứ hai chỉ an toàn nếu biết trước iterator có ít nhất hai phần tử. Nếu không chắc, hãy kiểm tra `hasNext()` hoặc xử lý `NoSuchElementException` theo hợp đồng của API mà bạn đang xây dựng.

## 2. Hành vi bắt buộc khi iterator đã hết phần tử

Giả sử iterator chứa hai phần tử `"An"` và `"Bình"`:

| Lần gọi | Kết quả mong đợi | Trạng thái sau lời gọi |
| --- | --- | --- |
| `next()` lần thứ nhất | Trả về `"An"` | Còn `"Bình"` |
| `next()` lần thứ hai | Trả về `"Bình"` | Đã hết phần tử |
| `hasNext()` | `false` | Vẫn hết phần tử |
| `next()` tiếp theo | Ném `NoSuchElementException` | Vẫn hết phần tử |
| Gọi `next()` thêm lần nữa | Tiếp tục ném `NoSuchElementException` | Vẫn hết phần tử |

Điểm cần kiểm tra là `next()` phải ném đúng loại ngoại lệ khi không còn phần tử, thay vì trả về `null`, trả về phần tử cuối lần nữa, hoặc ném một ngoại lệ không phù hợp như `IndexOutOfBoundsException` do truy cập danh sách nội bộ không được kiểm tra.

Với iterator rỗng, lời gọi `next()` đầu tiên cũng phải ném `NoSuchElementException`. Đây là trường hợp biên quan trọng vì nó phát hiện triển khai chỉ kiểm tra trạng thái sau khi đã trả về ít nhất một phần tử.

## 3. Ví dụ cài đặt một iterator đơn giản

Lớp sau tạo iterator chỉ đọc trên một bản sao của danh sách đầu vào. Biến `cursor` lưu vị trí phần tử tiếp theo cần trả về:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class ListBackedIterator<T> implements Iterator<T> {
    private final List<T> elements;
    private int cursor;

    ListBackedIterator(List<T> elements) {
        this.elements = new ArrayList<>(elements);
        this.cursor = 0;
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.size();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Iterator đã hết phần tử");
        }

        return elements.get(cursor++);
    }
}
```

`next()` kiểm tra trạng thái trước khi truy cập danh sách. Khi còn phần tử, biểu thức `elements.get(cursor++)` lấy đúng phần tử hiện tại rồi tăng `cursor`. Khi `cursor` bằng kích thước danh sách, phương thức ném `NoSuchElementException` và không thay đổi `cursor`. Vì vậy, mọi lần gọi `next()` tiếp theo vẫn nhận cùng loại ngoại lệ.

Ví dụ này dùng `ArrayList` nội bộ để tập trung minh họa hợp đồng iterator; cách cài đặt iterator trên cấu trúc liên kết có thể lấy phần tử tiếp theo bằng cách di chuyển tham chiếu nút. Dù cấu trúc lưu trữ là gì, hành vi quan sát được qua `Iterator` vẫn phải tuân theo hợp đồng trên. Lớp mẫu không ghi đè `remove()`, nên thao tác xóa không được hỗ trợ theo triển khai mặc định của `Iterator`.

## 4. Viết kiểm thử cho lời gọi `next()` trực tiếp

Với JUnit 5, `assertThrows` giúp xác nhận một lời gọi ném ngoại lệ theo mong đợi. Bài kiểm thử sau gọi `next()` mà không gọi `hasNext()` trước đó:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Arrays;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class ListBackedIteratorDirectNextTest {
    @Test
    void nextReturnsElementsInOrderWithoutCallingHasNextFirst() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Arrays.asList("An", "Bình")
        );

        assertEquals("An", iterator.next());
        assertEquals("Bình", iterator.next());
    }
}
```

Kiểm thử này xác nhận rằng `next()` tự xử lý việc lấy phần tử tiếp theo và không phụ thuộc vào một lời gọi `hasNext()` ngay trước nó. Hai kết quả cũng phải đúng thứ tự và không bị lặp.

Tiếp theo, kiểm tra iterator rỗng. Đây là phép thử trực tiếp cho điều kiện hết phần tử ngay từ đầu:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class EmptyIteratorTest {
    @Test
    void nextOnEmptyIteratorThrowsNoSuchElementException() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Collections.emptyList()
        );

        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Không cần gọi `hasNext()` trước `assertThrows`. Nếu bài kiểm thử gọi `hasNext()` rồi mới gọi `next()`, nó vẫn kiểm tra được ngoại lệ, nhưng chưa chứng minh `next()` hoạt động đúng khi được gọi trực tiếp.

## 5. Kiểm thử `next()` sau phần tử cuối cùng

Trường hợp này khác iterator rỗng: iterator đã trả về thành công ít nhất một phần tử rồi mới đi đến trạng thái hết. Hãy xác nhận lần gọi kế tiếp ném ngoại lệ và iterator vẫn ở trạng thái hết sau ngoại lệ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Arrays;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ExhaustedIteratorTest {
    @Test
    void nextAfterLastElementThrowsAndIteratorRemainsExhausted() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Arrays.asList("An")
        );

        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());

        assertThrows(NoSuchElementException.class, iterator::next);
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Lần gọi `next()` đầu tiên trả về phần tử cuối cùng. Những lần gọi sau đều phải ném `NoSuchElementException`; iterator không được quay lại phần tử cuối, trả về `null` hoặc tự đặt lại vị trí duyệt. Kiểm tra lặp lại giúp phát hiện lỗi cập nhật `cursor` hoặc xử lý trạng thái sau ngoại lệ.

## 6. Kiểm tra `hasNext()` không làm thay đổi vị trí duyệt

Một lỗi khác là triển khai `hasNext()` bằng cách lấy trước phần tử hoặc tăng con trỏ. Khi đó, gọi `hasNext()` hai lần có thể làm bỏ qua phần tử. Kiểm thử sau xác nhận các lần kiểm tra liên tiếp không tiêu thụ phần tử:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class HasNextTest {
    @Test
    void repeatedHasNextCallsDoNotConsumeTheNextElement() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Arrays.asList("An", "Bình")
        );

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
    }
}
```

## 7. Không dùng `null` để biểu thị hết phần tử

Một iterator có thể duyệt collection chứa `null`. Vì thế, `next()` trả về `null` không có nghĩa là đã hết phần tử. Chỉ `hasNext()` và ngoại lệ `NoSuchElementException` mới thể hiện hai trạng thái tương ứng của hợp đồng.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class NullElementTest {
    @Test
    void nextCanReturnNullWhenNullIsAnActualElement() {
        Iterator<String> iterator = new ListBackedIterator<>(
            Arrays.asList(null, "Bình")
        );

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals("Bình", iterator.next());
    }
}
```

Nếu cài đặt dùng `null` làm dấu hiệu hết phần tử, nó sẽ không thể phân biệt một phần tử `null` hợp lệ với trạng thái đã kết thúc. Kiểm thử này giúp phát hiện cách cài đặt sai đó. Nếu collection hoặc API cụ thể cấm `null`, hãy ghi rõ ràng buộc ấy trong hợp đồng riêng; đừng suy ra giới hạn này từ `Iterator`.

## 8. Danh sách trường hợp kiểm thử nên có

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Iterator rỗng, gọi `next()` ngay | Ném `NoSuchElementException` |
| Iterator có một phần tử, gọi `next()` | Trả về đúng phần tử |
| Iterator có nhiều phần tử, gọi `next()` liên tiếp | Trả về đủ phần tử, đúng thứ tự, không lặp hoặc bỏ sót |
| Gọi `hasNext()` nhiều lần trước `next()` | Không tiêu thụ hoặc bỏ qua phần tử |
| Gọi `next()` ngay sau phần tử cuối | Ném `NoSuchElementException` |
| Gọi `next()` nhiều lần sau khi hết | Mỗi lần đều ném `NoSuchElementException` |
| Phần tử thực tế là `null` và collection cho phép | `next()` trả về `null`, iterator vẫn tiếp tục nếu còn phần tử |

Trong kiểm thử, hãy gọi trực tiếp `next()` ở ít nhất một trường hợp mà không kiểm tra `hasNext()` trước. Nếu tất cả kiểm thử chỉ duyệt bằng `while (hasNext())`, lỗi trong nhánh hết phần tử của `next()` có thể bị che khuất vì mã gọi không bao giờ gọi đến nhánh đó.

## 9. Lỗi thường gặp khi kiểm thử iterator

- **Trả về `null` khi hết:** không tuân theo hợp đồng `Iterator.next()` và làm mơ hồ khi phần tử hợp lệ có giá trị `null`.
- **Trả về phần tử cuối nhiều lần:** con trỏ không được cập nhật hoặc nhánh hết phần tử không được kiểm tra đúng.
- **Ném `IndexOutOfBoundsException`:** thường cho thấy triển khai để thao tác truy cập danh sách nội bộ tự thất bại thay vì kiểm tra và ném `NoSuchElementException` theo hợp đồng.
- **Chỉ kiểm thử qua `while (hasNext())`:** chưa kiểm tra lời gọi trực tiếp khi iterator rỗng hoặc đã hết.
- **Để `hasNext()` thay đổi con trỏ:** có thể làm mất phần tử khi mã gọi kiểm tra nhiều lần.
- **Chỉ gọi `next()` sau khi kiểm tra `hasNext()` trong mọi bài thử:** bỏ sót chính đường đi cần kiểm tra của `next()` khi không còn phần tử.

Hợp đồng iterator là hành vi mà mọi cách cài đặt phải cung cấp cho mã sử dụng. Khi viết kiểm thử, hãy tập trung vào những gì người gọi quan sát được: giá trị trả về, thứ tự, trạng thái còn phần tử và loại ngoại lệ khi kết thúc. Nhờ vậy, cùng một bộ kiểm thử có thể áp dụng cho iterator dựa trên mảng, danh sách liên kết hoặc một nguồn dữ liệu khác.

## Ghi nhớ

- `next()` có thể được gọi trực tiếp mà không cần gọi `hasNext()` ngay trước đó.
- Khi không còn phần tử, `next()` phải ném `NoSuchElementException`, kể cả khi iterator rỗng ngay từ đầu.
- Sau khi hết phần tử, gọi `next()` thêm lần nữa vẫn phải ném `NoSuchElementException`.
- `hasNext()` kiểm tra khả năng tiếp tục và không tiêu thụ phần tử.
- `null` có thể là một phần tử hợp lệ; không dùng nó làm tín hiệu kết thúc iterator.
- Kiểm thử cả kết quả và hành vi ở biên giúp xác nhận hợp đồng, bất kể cấu trúc lưu trữ bên trong.
