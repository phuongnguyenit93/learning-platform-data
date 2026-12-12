# Cài đặt `hasNext()` theo kích thước logic

Trong chương **Tự cài đặt iterator cho tập hợp dùng mảng** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta xây dựng iterator cho một tập hợp lưu phần tử trong mảng. Một điểm dễ gây lỗi là xác định khi nào lượt duyệt kết thúc: độ dài mảng cho biết sức chứa hiện có, còn kích thước logic cho biết số phần tử thực sự thuộc tập hợp. Phương thức `hasNext()` phải dựa vào ranh giới phần tử hợp lệ đó.

## 1. Phân biệt sức chứa và kích thước logic

Một mảng Java có độ dài cố định sau khi được tạo. Khi dùng mảng làm vùng lưu trữ cho một tập hợp có thể tăng dần, ta thường dành trước nhiều ô hơn số phần tử hiện có để tránh phải cấp phát lại sau mỗi lần thêm.

Hai đại lượng cần phân biệt:

- **Sức chứa (capacity):** số ô mà mảng hiện tại có thể lưu, chính là `array.length`.
- **Kích thước logic (size):** số phần tử đang thực sự thuộc tập hợp.

Ví dụ, một tập hợp có thể dùng mảng dài 8 nhưng mới chứa 3 phần tử. Ba ô đầu là dữ liệu hợp lệ; năm ô còn lại chỉ là vùng dự phòng. Với mảng `int`, các ô chưa được gán có giá trị mặc định `0`; với mảng tham chiếu, chúng có giá trị mặc định `null`. Những giá trị mặc định đó không tự động trở thành phần tử của tập hợp.

```text
Mảng backing array (capacity = 8)
Chỉ số:       0    1    2    3    4    5    6    7
             +----+----+----+----+----+----+----+----+
Dữ liệu:     | 12 | 25 | 40 |  0 |  0 |  0 |  0 |  0 |
             +----+----+----+----+----+----+----+----+
              <--- size = 3 --->
```

Trong hình, các giá trị `0` ở những ô dự phòng chỉ là trạng thái mặc định của mảng. Nếu iterator dùng `array.length` làm giới hạn, nó sẽ trả về cả những ô chưa thuộc tập hợp. Vì vậy, với tập hợp dùng mảng, giới hạn duyệt thông thường là `size`.

## 2. Con trỏ và điều kiện của `hasNext()`

Giả sử iterator dùng biến `cursor` để lưu chỉ số của phần tử sẽ được đọc tiếp. Khi bắt đầu, `cursor` bằng `0`. Sau mỗi lần `next()` thành công, con trỏ tăng một đơn vị. Nếu tập hợp có `size` phần tử, các chỉ số hợp lệ là từ `0` đến `size - 1`; vị trí kết thúc là `size`.

Do đó, điều kiện cốt lõi là:

```java
public boolean hasNext() {
    return cursor < size;
}
```

Phép so sánh dùng `<` vì `cursor` đang chỉ vị trí kế tiếp, còn `size` là chỉ số ngay sau phần tử cuối cùng. Khi `cursor == size`, không còn phần tử để đọc.

Ví dụ với `size = 3`:

| `cursor` | Điều kiện `cursor < size` | Ý nghĩa |
|---:|---|---|
| 0 | `true` | Có thể đọc phần tử ở chỉ số 0. |
| 1 | `true` | Có thể đọc phần tử ở chỉ số 1. |
| 2 | `true` | Có thể đọc phần tử ở chỉ số 2. |
| 3 | `false` | Đã đi qua phần tử cuối cùng. |

`hasNext()` chỉ trả lời câu hỏi còn phần tử hay không. Nó không tăng `cursor`, không lấy phần tử và không thay đổi `size`. Vì vậy, gọi `hasNext()` nhiều lần liên tiếp khi trạng thái không đổi phải cho cùng một kết quả.

## 3. Vì sao không dùng `array.length`?

Xét tập hợp có sức chứa 8 nhưng chỉ có 3 phần tử. Nếu viết:

```java
public boolean hasNext() {
    return cursor < elements.length;
}
```

iterator sẽ cho rằng còn phần tử cho tới khi `cursor` đạt 8. Nó có thể trả về các giá trị mặc định ở những ô chưa được thêm vào tập hợp. Đây là lỗi ranh giới giữa vùng cấp phát và dữ liệu hợp lệ.

Một số điều kiện sai thường gặp:

| Điều kiện | Vấn đề |
|---|---|
| `cursor < elements.length` | Duyệt qua cả các ô dự phòng chưa thuộc tập hợp. |
| `cursor <= size` | Khi `cursor == size`, đã đứng sau phần tử cuối; điều kiện vẫn cho phép đọc và có thể truy cập ngoài vùng dữ liệu hợp lệ. |
| `cursor < size - 1` | Dừng trước phần tử cuối cùng. |
| `cursor <= elements.length` | Vừa dùng sai ranh giới, vừa cho phép chỉ số bằng độ dài mảng, vốn luôn ngoài phạm vi. |

Hãy nhớ: `size` là số phần tử, không phải chỉ số cuối cùng. Với `size` phần tử, vị trí đọc hợp lệ cuối cùng là `size - 1`, còn điều kiện tiếp tục là `cursor < size`.

## 4. Cài đặt tập hợp mảng và iterator

Ví dụ sau cài đặt một tập hợp số nguyên có mảng nội bộ. Mảng bắt đầu với sức chứa 4; khi đầy, lớp tăng sức chứa. Biến `size` chỉ tăng khi một phần tử được thêm thành công.

```java
import java.util.Arrays;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntArrayCollection implements Iterable<Integer> {
    private int[] elements = new int[4];
    private int size;

    public void add(int value) {
        if (size == elements.length) {
            elements = Arrays.copyOf(elements, elements.length * 2);
        }

        elements[size] = value;
        size++;
    }

    public int size() {
        return size;
    }

    public int capacity() {
        return elements.length;
    }

    @Override
    public Iterator<Integer> iterator() {
        // Giới hạn lượt duyệt là số phần tử tại thời điểm tạo iterator.
        final int[] data = elements;
        final int endExclusive = size;

        return new Iterator<Integer>() {
            private int cursor;

            @Override
            public boolean hasNext() {
                return cursor < endExclusive;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException("Đã duyệt hết tập hợp");
                }

                return data[cursor++];
            }
        };
    }
}
```

Trong ví dụ này, `elements.length` được dùng để quyết định khi nào cần tăng sức chứa; `size` được dùng để xác định số phần tử hợp lệ. Khi tạo iterator, `endExclusive` ghi nhận kích thước logic tại thời điểm đó. Iterator dùng điều kiện `cursor < endExclusive`, do đó chỉ duyệt phần tử đã tồn tại lúc iterator được tạo.

Ta cũng giữ tham chiếu `data` tới mảng tại thời điểm tạo iterator. Lớp chỉ hỗ trợ thêm phần tử và không sửa các vị trí cũ, nên những phần tử trong phạm vi `0` đến `endExclusive - 1` vẫn giữ nguyên. Nếu lần thêm sau làm mảng tăng sức chứa, mảng cũ vẫn được iterator tham chiếu giữ lại cho đến khi iterator không còn được sử dụng.

## 5. Quan sát kết quả với mảng chưa đầy

```java
IntArrayCollection numbers = new IntArrayCollection();
numbers.add(12);
numbers.add(25);

System.out.println(numbers.size());     // 2
System.out.println(numbers.capacity()); // 4

Iterator<Integer> iterator = numbers.iterator();
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Kết quả:

```text
2
4
12
25
```

Mặc dù mảng có bốn ô, iterator chỉ trả về hai phần tử đã thêm. Khi `cursor` chuyển từ 1 sang 2, điều kiện `2 < 2` trở thành `false`; các ô dự phòng không được đọc.

Có thể sử dụng trực tiếp trong vòng lặp `for-each` vì `IntArrayCollection` triển khai `Iterable<Integer>`:

```java
for (Integer number : numbers) {
    System.out.println(number);
}
```

Vòng lặp `for-each` sử dụng iterator do `iterator()` cung cấp. Vì thế, điều kiện `hasNext()` vẫn quyết định đúng lúc kết thúc lượt duyệt.

## 6. Chọn ranh giới duyệt khi kích thước thay đổi

Một câu hỏi thiết kế quan trọng là iterator có nhìn thấy phần tử được thêm sau khi iterator được tạo hay không. Có hai cách xác định ranh giới, và mỗi cách cần được dùng nhất quán với hợp đồng của tập hợp.

**Giới hạn cố định tại thời điểm tạo iterator**

```java
final int endExclusive = size;

public boolean hasNext() {
    return cursor < endExclusive;
}
```

Iterator chỉ duyệt phần tử đã tồn tại khi được tạo. Đây là chính sách được dùng trong `IntArrayCollection` ở trên. Nếu tập hợp được thêm phần tử sau đó, lượt duyệt hiện tại không bao gồm phần tử mới; iterator được tạo sau sẽ thấy kích thước mới.

**Đọc theo kích thước hiện tại của tập hợp**

```java
public boolean hasNext() {
    return cursor < size;
}
```

Với chính sách này, iterator có thể nhìn thấy phần tử được thêm trước khi nó kiểm tra `hasNext()` lần tiếp theo. Nếu việc thêm tiếp tục diễn ra, lượt duyệt có thể kéo dài. Chính sách này cần quy định rõ cách xử lý khi dữ liệu thay đổi và không tự làm cho tập hợp an toàn khi nhiều luồng cùng truy cập.

Không có một chính sách phù hợp cho mọi cấu trúc dữ liệu. Iterator của collection tiêu chuẩn như `ArrayList` có hợp đồng riêng, trong đó sửa đổi cấu trúc ngoài iterator có thể dẫn đến `ConcurrentModificationException` theo cơ chế fail-fast best-effort. Nếu tự cài đặt iterator, cần mô tả rõ ranh giới duyệt và quy tắc thay đổi dữ liệu để client không phải suy đoán.

## 7. Trường hợp biên của `hasNext()`

Khi kiểm tra điều kiện duyệt, hãy xem xét các trạng thái sau:

| Trường hợp | `size` | `cursor` ban đầu | Kết quả `hasNext()` |
|---|---:|---:|---|
| Tập hợp rỗng | 0 | 0 | `false` |
| Một phần tử | 1 | 0 | `true` |
| Một phần tử đã đọc | 1 | 1 | `false` |
| Ba phần tử, chưa đọc | 3 | 0 | `true` |
| Ba phần tử, đã đọc hai | 3 | 2 | `true` |
| Ba phần tử, đã đọc hết | 3 | 3 | `false` |

Đặc biệt, khi tập hợp rỗng, `size` bằng 0 dù mảng có thể vẫn được cấp phát bốn ô. Điều kiện `cursor < size` trả về `false` ngay từ đầu. Đây là phép kiểm tra quan trọng để phát hiện việc nhầm lẫn giữa sức chứa và kích thước logic.

`next()` phải kiểm tra cùng ranh giới trước khi truy cập mảng. Nếu không còn phần tử, hợp đồng của `Iterator` yêu cầu ném `NoSuchElementException`; không trả về `0`, `null` hoặc một giá trị mặc định để biểu thị kết thúc.

## 8. Kiểm thử bằng JUnit 5

Các kiểm thử sau xác nhận rằng iterator dùng kích thước logic, xử lý tập hợp rỗng và giữ giới hạn đã chụp khi tạo iterator.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntArrayCollectionTest {
    @Test
    void emptyCollectionHasNoNextElement() {
        IntArrayCollection numbers = new IntArrayCollection();
        Iterator<Integer> iterator = numbers.iterator();

        assertEquals(0, numbers.size());
        assertEquals(4, numbers.capacity());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void partiallyFilledArrayStopsAtLogicalSize() {
        IntArrayCollection numbers = new IntArrayCollection();
        numbers.add(12);
        numbers.add(25);

        assertEquals(2, numbers.size());
        assertEquals(4, numbers.capacity());

        Iterator<Integer> iterator = numbers.iterator();
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext()); // Kiểm tra không làm cursor tiến lên.
        assertEquals(Integer.valueOf(12), iterator.next());
        assertEquals(Integer.valueOf(25), iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorKeepsTheLogicalSizeCapturedAtCreation() {
        IntArrayCollection numbers = new IntArrayCollection();
        numbers.add(7);

        Iterator<Integer> earlier = numbers.iterator();
        numbers.add(9);

        assertEquals(Integer.valueOf(7), earlier.next());
        assertFalse(earlier.hasNext());

        Iterator<Integer> later = numbers.iterator();
        assertEquals(Integer.valueOf(7), later.next());
        assertEquals(Integer.valueOf(9), later.next());
        assertFalse(later.hasNext());
    }
}
```

Kiểm thử `partiallyFilledArrayStopsAtLogicalSize` là trọng tâm của bài: mảng có sức chứa 4 nhưng chỉ có 2 phần tử. Iterator phải dừng sau đúng hai lần `next()`. Kiểm thử cuối xác nhận hợp đồng giới hạn cố định của ví dụ: iterator cũ giữ kích thước logic tại thời điểm tạo, còn iterator mới nhận kích thước sau khi thêm phần tử.

## 9. Checklist khi tự cài đặt

- Khởi tạo `size` bằng 0 và chỉ tăng khi thêm phần tử thành công.
- Dùng `array.length` để kiểm tra sức chứa và quyết định tăng mảng.
- Dùng `size` hoặc giới hạn logic đã chụp để xác định phần tử được phép duyệt.
- Khởi tạo `cursor` ở 0; dùng điều kiện `cursor < endExclusive` cho lượt duyệt có giới hạn cố định.
- Không thay đổi `cursor` trong `hasNext()`.
- Trong `next()`, kiểm tra còn phần tử trước khi truy cập `data[cursor]`, sau đó mới tăng con trỏ.
- Ném `NoSuchElementException` khi `next()` được gọi sau khi hết phần tử.
- Quy định rõ iterator có nhìn thấy phần tử được thêm sau khi tạo hay không.

## Ghi nhớ

`array.length` là sức chứa của vùng nhớ; `size` là số phần tử thực sự thuộc tập hợp. Với iterator có ranh giới cố định, chụp `size` thành `endExclusive` khi tạo iterator và cài đặt `hasNext()` bằng `cursor < endExclusive`. Điều kiện này dừng đúng sau phần tử cuối, kể cả khi mảng còn nhiều ô dự phòng. `hasNext()` chỉ kiểm tra trạng thái; `next()` mới lấy phần tử và tiến con trỏ.
