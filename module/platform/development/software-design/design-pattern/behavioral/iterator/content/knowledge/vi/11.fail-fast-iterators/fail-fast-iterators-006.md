# Chọn điểm kiểm tra thay đổi theo hợp đồng của iterator tự cài đặt

Iterator fail-fast thường lưu lại dấu mốc thay đổi cấu trúc của collection khi được tạo. Ở những thao tác duyệt hoặc sửa đổi tiếp theo, iterator có thể so sánh dấu mốc hiện tại với dấu mốc đã lưu và ném `ConcurrentModificationException` nếu phát hiện collection đã bị thay đổi ngoài iterator. Khi tự cài đặt iterator, câu hỏi thiết kế quan trọng là **kiểm tra ở thao tác nào**: `hasNext()`, `next()`, `remove()` hay tất cả các thao tác công khai.

Không có một vị trí kiểm tra duy nhất phù hợp cho mọi iterator. Kiểm tra trong `next()` bảo vệ nơi phần tử thực sự được lấy; kiểm tra cả `hasNext()` giúp phát hiện thay đổi sớm hơn, ngay khi client hỏi còn phần tử hay không; kiểm tra trong `remove()` bảo vệ thao tác thay đổi collection. Iterator hai chiều còn cần cân nhắc `previous()`, `add()` và `set()`. Hãy chọn điểm kiểm tra theo hợp đồng mà collection muốn công bố và áp dụng nhất quán.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của `modCount` và `expectedModCount` trong iterator fail-fast.
- So sánh kiểm tra thay đổi tại `hasNext()`, `next()` và `remove()`.
- Chọn thời điểm kiểm tra phù hợp với hành vi mà API công bố.
- Cài đặt iterator tùy chỉnh có kiểm tra thay đổi cấu trúc và vẫn cho phép `Iterator.remove()`.
- Phân biệt thay đổi cấu trúc với thay đổi giá trị không làm thay đổi cấu trúc.
- Viết kiểm thử cho thời điểm phát hiện thay đổi và trạng thái iterator sau khi tự xóa phần tử.

## Dấu mốc thay đổi của collection

Một cách triển khai fail-fast phổ biến là collection duy trì bộ đếm thay đổi cấu trúc, thường được gọi là `modCount`. Khi tạo iterator, iterator chụp giá trị đó vào `expectedModCount`.

```text
Collection                         Iterator
----------                         --------
modCount = 4
                                   expectedModCount = 4

Collection thêm một phần tử
modCount = 5

Iterator gọi thao tác có kiểm tra
                                   5 != 4
                                   ném ConcurrentModificationException
```

Quy trình tổng quát:

1. Collection tăng `modCount` khi có thay đổi cấu trúc, ví dụ thêm hoặc xóa phần tử.
2. `iterator()` tạo iterator và ghi lại `expectedModCount = modCount`.
3. Tại các điểm kiểm tra đã chọn, iterator so sánh hai giá trị.
4. Nếu khác nhau, iterator ném `ConcurrentModificationException` trước khi tiếp tục thao tác dựa trên trạng thái cũ.
5. Nếu chính iterator thực hiện một thay đổi cấu trúc được hỗ trợ, nó cập nhật `expectedModCount` theo `modCount` mới để tiếp tục hợp lệ.

`modCount` là quy ước triển khai, không phải trường bắt buộc trong giao diện `Iterator`. Iterator của một collection khác có thể dùng version stamp, trạng thái node, snapshot hoặc cơ chế riêng. Dù dùng cách nào, mục tiêu là phát hiện một số thay đổi ngoài quy tắc mà lượt duyệt cho phép.

### Thay đổi cấu trúc và thay đổi giá trị

Không phải mọi lần cập nhật dữ liệu đều làm iterator mất hiệu lực. Với một danh sách dạng mảng như `ArrayList`:

- Thêm hoặc xóa phần tử làm thay đổi kích thước và vị trí các phần tử, thường được xem là thay đổi cấu trúc.
- Thay giá trị ở một vị trí đã tồn tại bằng `set(index, value)` không thay đổi kích thước, nên thường không tăng `modCount`.
- Cập nhật trạng thái bên trong một đối tượng phần tử cũng không phải thay đổi cấu trúc của danh sách.

Khái niệm cấu trúc phụ thuộc vào collection. Với cây, thêm hoặc xoay node có thể làm thay đổi cấu trúc duyệt. Với bảng băm, thêm hoặc xóa entry có thể thay đổi cấu trúc bucket. Hãy định nghĩa rõ thao tác nào làm iterator mất hiệu lực trong collection tự cài đặt.

## Chọn kiểm tra tại hasNext()

`hasNext()` trả lời câu hỏi liệu iterator còn phần tử để trả về hay không. Phương thức này không lấy phần tử và không nên dịch chuyển cursor. Có hai lựa chọn thường gặp.

**Kiểm tra trong `hasNext()`:** trước khi trả lời, iterator xác minh collection chưa bị thay đổi ngoài iterator. Nếu collection đã đổi, client nhận CME ngay tại câu hỏi “còn phần tử không?”. Cách này phù hợp khi hợp đồng muốn mọi tương tác với iterator đều phát hiện thay đổi sớm.

```java
@Override
public boolean hasNext() {
    checkForComodification();
    return cursor < elements.size();
}
```

**Không kiểm tra trong `hasNext()`:** phương thức chỉ tính toán dựa trên trạng thái hiện có và việc phát hiện thay đổi được để cho `next()` hoặc thao tác trạng thái tiếp theo. Đây là lựa chọn có trong một số iterator của JDK. Khi đó, `hasNext()` có thể trả về một kết quả trước khi `next()` ném CME.

```java
@Override
public boolean hasNext() {
    return cursor < elements.size();
}
```

Hai lựa chọn có hành vi quan sát khác nhau:

| Tình huống | Kiểm tra trong `hasNext()` | Chỉ kiểm tra trong `next()` |
|---|---|---|
| Collection bị sửa trước lời gọi `hasNext()` | Có thể ném CME ngay tại `hasNext()` | Có thể trả `true` hoặc `false` theo trạng thái đang đọc |
| Client chỉ gọi `hasNext()` rồi dừng | Thay đổi có thể được phát hiện | Thay đổi có thể không được phát hiện trong lượt đó |
| Client gọi tiếp `next()` | CME đã được báo sớm hoặc vẫn được kiểm tra lại | CME được báo trước khi lấy phần tử |
| Chi phí mỗi vòng lặp | Thêm một phép kiểm tra version | Ít phép kiểm tra hơn |

Nếu hợp đồng yêu cầu phát hiện sớm ở mọi lần tương tác, hãy kiểm tra cả `hasNext()`. Nếu mục tiêu là bảo vệ thao tác thực sự đọc phần tử và muốn giảm số lần kiểm tra, có thể chỉ kiểm tra `next()` cùng các thao tác sửa đổi. Dù chọn cách nào, `next()` vẫn phải kiểm tra trước khi truy cập phần tử bằng cursor cũ.

## Kiểm tra tại next()

`next()` là điểm kiểm tra quan trọng nhất vì đây là thao tác tiêu thụ phần tử. Iterator cần xác minh version trước khi truy cập collection hoặc di chuyển cursor. Nếu collection đã thay đổi cấu trúc, cursor hoặc chỉ số có thể không còn trỏ đến phần tử mà lượt duyệt dự định trả về.

```java
@Override
public E next() {
    checkForComodification();
    if (cursor >= elements.size()) {
        throw new NoSuchElementException();
    }

    lastReturned = cursor;
    return elements.get(cursor++);
}
```

Thứ tự kiểm tra cũng ảnh hưởng đến ngoại lệ được nhìn thấy. Trong ví dụ, CME được kiểm tra trước điều kiện hết phần tử. Nếu collection đã thay đổi và cursor cũng đang ở cuối, thao tác sẽ báo CME thay vì `NoSuchElementException`. Đây là quyết định nhất quán với hợp đồng fail-fast: iterator đã bị vô hiệu hóa do thay đổi cấu trúc. Nếu muốn một thứ tự khác, cần xác định rõ và áp dụng thống nhất; không để thứ tự kiểm tra trở thành kết quả tình cờ.

Không nên chỉ kiểm tra một lần lúc tạo iterator. Thay đổi có thể xảy ra sau thời điểm tạo và trước bất kỳ lần `next()` nào. Kiểm tra ở thao tác sử dụng trạng thái duyệt giúp phát hiện trường hợp đó.

## Kiểm tra tại remove()

`Iterator.remove()` là thao tác tùy chọn. Khi được hỗ trợ, nó xóa phần tử mà lần gọi `next()` gần nhất đã trả về. Vì vậy, `remove()` cần kiểm tra hai điều độc lập:

1. Iterator chưa bị thay đổi collection từ bên ngoài: so sánh `expectedModCount` với `modCount`.
2. Trạng thái cho phép xóa: đã gọi `next()` và chưa gọi `remove()` cho chính phần tử đó.

```java
@Override
public void remove() {
    checkForComodification();
    if (lastReturned < 0) {
        throw new IllegalStateException();
    }

    elements.remove(lastReturned);
    if (lastReturned < cursor) {
        cursor--;
    }
    lastReturned = -1;
    modCount++;
    expectedModCount = modCount;
}
```

Sau khi xóa, các phần tử phía sau trong mảng dịch trái một vị trí, nên cursor phải giảm để không bỏ qua phần tử kế tiếp. Iterator cũng phải cập nhật `expectedModCount` theo thay đổi do chính nó thực hiện. Nếu không cập nhật, lần `next()` tiếp theo sẽ nhầm thao tác xóa hợp lệ của iterator với thay đổi bên ngoài và ném CME.

`remove()` phải kiểm tra version trước khi sử dụng `lastReturned`, vì một thay đổi bên ngoài có thể đã làm chỉ số đó trỏ đến phần tử khác. Thứ tự kiểm tra version rồi mới kiểm tra trạng thái xóa cũng giúp báo CME khi iterator đã bị vô hiệu hóa. Nếu iterator không hỗ trợ xóa, implementation có thể để hành vi mặc định ném `UnsupportedOperationException`.

## Các điểm kiểm tra trong ListIterator

Với `ListIterator<E>`, iterator có thêm trạng thái duyệt ngược và thao tác cập nhật. Hãy xem xét các phương thức theo mức độ phụ thuộc vào cấu trúc:

| Phương thức | Có cần kiểm tra version? | Lý do |
|---|---|---|
| `hasNext()` | Tùy hợp đồng fail-fast đã chọn | Chỉ trả lời còn phần tử hay không |
| `next()` | Có | Đọc phần tử theo cursor tiến |
| `hasPrevious()` | Tùy hợp đồng | Chỉ trả lời còn phần tử phía trước hay không |
| `previous()` | Có | Đọc phần tử theo cursor lùi |
| `nextIndex()` / `previousIndex()` | Tùy hợp đồng | Chỉ trả chỉ số, không truy cập phần tử; có thể chọn phát hiện sớm |
| `remove()` | Có | Sửa cấu trúc và dựa vào phần tử vừa trả về |
| `add(E)` | Có | Chèn phần tử theo vị trí cursor hiện tại |
| `set(E)` | Thường kiểm tra trạng thái iterator; version tùy định nghĩa cấu trúc | Thay giá trị phần tử vừa trả về, thường không thay đổi cấu trúc |

Nếu iterator chọn chính sách “mọi thao tác công khai đều fail-fast”, hãy kiểm tra trong cả `hasNext()`, `hasPrevious()`, các phương thức chỉ số và thao tác cập nhật. Nếu chọn kiểm tra có chọn lọc, tối thiểu các thao tác đọc hoặc sửa phần tử bằng cursor phải xác minh version trước khi sử dụng trạng thái nội bộ.

`set(E)` thường là cập nhật không cấu trúc vì không thay đổi số phần tử hay liên kết. Tuy nhiên, nó vẫn phải xác minh trạng thái cho phép `set()` theo hợp đồng `ListIterator`: cần có một lần `next()` hoặc `previous()` hợp lệ gần nhất, và không được có thao tác `add()` hoặc `remove()` làm mất quyền cập nhật đó. Việc có tăng `modCount` hay không phụ thuộc định nghĩa thay đổi cấu trúc của collection.

## Ví dụ custom collection với chính sách kiểm tra rõ ràng

Ví dụ sau cài đặt `CheckedList<E>` trên `ArrayList<E>`. Chính sách của lớp là **kiểm tra thay đổi ở cả `hasNext()`, `next()` và `remove()`**. Vì vậy, một thay đổi cấu trúc bên ngoài được phát hiện ngay cả khi client chỉ hỏi `hasNext()`. Thay giá trị bằng `set()` không làm tăng `modCount` vì kích thước và vị trí phần tử không đổi.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class CheckedList<E> implements Iterable<E> {
    private final ArrayList<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    public E set(int index, E element) {
        return elements.set(index, element);
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<>() {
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
                if (lastReturned < cursor) {
                    cursor--;
                }
                lastReturned = -1;
                modCount++;
                expectedModCount = modCount;
            }
        };
    }
}
```

Các quyết định được thể hiện trong code:

- `add()` tăng `modCount` vì thêm phần tử làm thay đổi cấu trúc.
- `set()` thay giá trị ở vị trí có sẵn nên không tăng `modCount`.
- `iterator()` tạo iterator mới với cursor và `expectedModCount` riêng.
- `hasNext()`, `next()` và `remove()` đều gọi `checkForComodification()` trước khi dùng trạng thái duyệt.
- `remove()` cập nhật cursor, xóa `lastReturned`, tăng `modCount` và đồng bộ lại `expectedModCount`.
- `next()` ném `NoSuchElementException` khi không còn phần tử; `remove()` ném `IllegalStateException` nếu chưa có phần tử hợp lệ để xóa.

Đây là chính sách fail-fast cho một collection không đồng bộ. `modCount` không phải `volatile`, không khóa các thao tác và không tạo quan hệ happens-before. Code không an toàn cho truy cập đồng thời từ nhiều thread. Fail-fast chỉ giúp phát hiện một số thay đổi ngoài iterator theo nỗ lực tốt nhất.

## Khi nào nên kiểm tra ở đâu?

Hãy chọn chính sách dựa trên cách client sẽ dùng iterator:

| Mục tiêu API | Điểm kiểm tra phù hợp | Đánh đổi |
|---|---|---|
| Muốn phát hiện thay đổi ở lần tương tác đầu tiên, kể cả `hasNext()` | Mọi phương thức công khai có thể quan sát hoặc thay đổi trạng thái | Nhiều lần so sánh version hơn; hành vi dễ dự đoán và phát hiện sớm |
| Chỉ cần bảo vệ thao tác lấy phần tử và cập nhật | `next()`, `previous()` nếu có, `remove()` và `add()` | `hasNext()` có thể trả kết quả trước khi thay đổi được phát hiện |
| Iterator chỉ đọc | `next()`; `hasNext()` tùy hợp đồng | Không cần kiểm tra trong `remove()` vì thao tác không được hỗ trợ |
| Iterator hai chiều có chỉnh sửa | Các thao tác di chuyển và sửa đổi dùng cursor; các truy vấn chỉ số tùy chính sách | Cần quản lý trạng thái phức tạp hơn và đồng bộ version sau sửa đổi hợp lệ |

Một nguyên tắc hữu ích là đặt kiểm tra ngay trước thao tác đầu tiên phụ thuộc vào giả định cấu trúc chưa đổi. Đừng đợi đến sau khi đã đọc hoặc sửa phần tử mới kiểm tra. Nếu tài liệu API hứa phát hiện thay đổi tại mọi lần gọi iterator, hãy kiểm tra cả các phương thức truy vấn như `hasNext()` và `nextIndex()`.

Không nên cố làm cho thời điểm ném CME trở thành một bảo đảm chính xác về thời gian. Iterator fail-fast là cơ chế phát hiện lỗi best-effort. Hợp đồng của ứng dụng nên dựa trên khóa, snapshot hoặc collection concurrent nếu cần an toàn đồng thời.

## Kiểm thử điểm kiểm tra bằng JUnit 5

Các kiểm thử sau xác nhận chính sách cụ thể của `CheckedList`: thay đổi cấu trúc bên ngoài được phát hiện ở `hasNext()`, `next()` và `remove()`; thay đổi giá trị không cấu trúc không làm iterator mất hiệu lực; thao tác xóa qua chính iterator vẫn cho phép tiếp tục duyệt.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class CheckedListTest {
    private CheckedList<String> sample() {
        CheckedList<String> values = new CheckedList<>();
        values.add("A");
        values.add("B");
        values.add("C");
        return values;
    }

    @Test
    void hasNextDetectsExternalStructuralChange() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();
        values.add("D");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void nextDetectsExternalStructuralChange() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();
        values.add("D");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void removeDetectsExternalStructuralChangeBeforeChangingData() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();
        assertEquals("A", iterator.next());
        values.add("D");

        assertThrows(ConcurrentModificationException.class, iterator::remove);
        assertEquals(4, values.size());
    }

    @Test
    void iteratorRemoveUpdatesExpectedVersionAndContinues() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());
        assertEquals(2, values.size());
    }

    @Test
    void nonStructuralSetDoesNotInvalidateIterator() {
        CheckedList<String> values = sample();
        Iterator<String> iterator = values.iterator();
        values.set(1, "B2");

        assertEquals("A", iterator.next());
        assertEquals("B2", iterator.next());
    }

    @Test
    void exhaustedIteratorStillThrowsNoSuchElementException() {
        CheckedList<String> values = new CheckedList<>();
        values.add("only");
        Iterator<String> iterator = values.iterator();

        assertEquals("only", iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Không nên viết kiểm thử đa luồng chỉ với kỳ vọng “thread A sửa, thread B phải nhận CME”. Kết quả phụ thuộc lịch thực thi và fail-fast không cam kết phát hiện mọi race. Nếu cần kiểm thử đồng bộ hóa, hãy kiểm tra cơ chế khóa hoặc hợp đồng của collection concurrent bằng test được điều phối rõ ràng.

## Lỗi thiết kế thường gặp

- **Chỉ kiểm tra lúc tạo iterator:** thay đổi xảy ra sau khi tạo vẫn có thể làm cursor cũ mất hiệu lực.
- **Kiểm tra sau khi đọc phần tử:** iterator có thể đã truy cập vị trí sai trước khi phát hiện thay đổi.
- **Không thống nhất giữa `hasNext()` và `next()`:** client có thể nhận `true` rồi lập tức gặp CME ở `next()`; điều này có thể hợp lệ nếu hợp đồng chọn kiểm tra có chọn lọc, nhưng cần được mô tả rõ.
- **Không kiểm tra trong `remove()`:** iterator có thể xóa nhầm vị trí sau khi collection đã thay đổi từ bên ngoài.
- **Không cập nhật `expectedModCount` sau `remove()` hợp lệ:** iterator tự làm mất hiệu lực của chính nó.
- **Tăng `modCount` cho mọi lần `set()`:** có thể xem cập nhật giá trị không cấu trúc thành thay đổi cấu trúc không cần thiết.
- **Xem CME là đồng bộ hóa:** bộ đếm sửa đổi không khóa dữ liệu, không bảo đảm visibility và không thay thế concurrent collection.
- **Kiểm thử phụ thuộc race timing:** test không ổn định và dễ nhầm best-effort với bảo đảm của API.

## Ghi nhớ

Điểm kiểm tra thay đổi phải phù hợp với hợp đồng của iterator tự cài đặt. `next()` cần xác minh version trước khi lấy phần tử; `remove()` cần xác minh cả version lẫn trạng thái phần tử vừa trả về và phải cập nhật `expectedModCount` sau khi tự xóa. `hasNext()` có thể kiểm tra để phát hiện sớm hơn hoặc không kiểm tra nếu hợp đồng chọn phát hiện ở thao tác tiêu thụ phần tử. Với `ListIterator`, áp dụng cùng nguyên tắc cho `previous()`, `add()` và `set()`. Fail-fast chỉ là phát hiện best-effort, không phải cơ chế đồng bộ hóa.
