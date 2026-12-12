# Sai trạng thái lastReturned sau remove(), add() hoặc đổi hướng

Một `ListIterator` không chỉ lưu vị trí duyệt hiện tại. Nó còn phải nhớ phần tử nào vừa được trả về để quyết định `remove()` hoặc `set()` có hợp lệ hay không. Trạng thái này thường được biểu diễn bằng biến `lastReturned` (chỉ số hoặc tham chiếu đến nút vừa trả về).

Nhiều lỗi iterator xuất hiện khi cập nhật cursor đúng nhưng quên cập nhật `lastReturned`, hoặc cập nhật hai biến theo cùng một quy tắc dù `next()`, `previous()`, `remove()` và `add()` có tác động khác nhau. Hậu quả có thể là xóa nhầm phần tử, bỏ qua phần tử kế tiếp, cho phép `remove()` hai lần hoặc cho phép `set()` sau `add()`.

Bài học này phân tích mô hình trạng thái của `ListIterator`, xây dựng một implementation dùng chỉ số, theo dõi từng chuyển trạng thái và lập kiểm thử cho các chuỗi thao tác dễ gây lỗi.

## 1. Phân biệt cursor và lastReturned

Hãy tưởng tượng danh sách có các phần tử:

~~~text
index:    0    1    2
        +----+----+----+
        | A  | B  | C  |
        +----+----+----+
~~~

`cursor` là vị trí nằm giữa các phần tử. Nó chỉ vị trí mà lần gọi `next()` tiếp theo sẽ đọc. `previous()` đọc phần tử ngay trước cursor.

- `next()` trả về phần tử tại `cursor`, sau đó tăng cursor lên một.
- `previous()` giảm cursor đi một, sau đó trả về phần tử tại cursor mới.
- `lastReturned` lưu vị trí phần tử được trả về gần nhất bởi `next()` hoặc `previous()`.
- `lastReturned = -1` biểu thị chưa có phần tử hợp lệ để `remove()` hoặc `set()`.

Ví dụ với danh sách `[A, B, C]`:

| Thao tác | Phần tử trả về | cursor sau thao tác | lastReturned |
|---|---|---:|---:|
| Tạo iterator ở đầu | — | 0 | -1 |
| `next()` | A | 1 | 0 |
| `next()` | B | 2 | 1 |
| `previous()` | B | 1 | 1 |
| `previous()` | A | 0 | 0 |

Lưu ý rằng `previous()` cập nhật `lastReturned` theo phần tử nó vừa trả về. Không được giữ nguyên chỉ số của lần `next()` trước đó nếu hướng duyệt đã thay đổi.

Trong mô hình dùng chỉ số, `lastReturned` là chỉ số của phần tử trong danh sách hiện tại. Với linked list, implementation thường lưu tham chiếu đến node vừa trả về; quy tắc hợp lệ của thao tác vẫn giống nhau nhưng cách điều chỉnh con trỏ khác.

## 2. Quy tắc hợp lệ của remove(), set() và add()

Hợp đồng `ListIterator` quy định:

- `remove()` chỉ hợp lệ sau một lần `next()` hoặc `previous()` thành công, và trước khi một thao tác `remove()` hoặc `add()` khác tiêu thụ quyền đó.
- `set(E)` chỉ hợp lệ sau `next()` hoặc `previous()` thành công, miễn là chưa có `remove()` hoặc `add()` kể từ lần trả về đó.
- `add(E)` chèn phần tử tại cursor. Sau khi thêm, cursor nằm sau phần tử mới và quyền gọi `remove()` hoặc `set()` dựa trên phần tử trả về trước đó bị hủy.
- `next()` và `previous()` đều thay thế `lastReturned` bằng phần tử mà chính lời gọi đó vừa trả về.

Có thể mô tả trạng thái bằng hai thành phần:

| Thành phần | Ý nghĩa |
|---|---|
| `cursor` | Ranh giới giữa phần đã duyệt và phần chưa duyệt |
| `lastReturned` | Phần tử gần nhất mà `remove()` hoặc `set()` có thể tác động |

Điều kiện đơn giản để cho phép `remove()` và `set()` là `lastReturned >= 0`. Sau `remove()` hoặc `add()`, đặt `lastReturned = -1`. Sau `set()`, giữ nguyên `lastReturned` vì phần tử vừa trả về vẫn là phần tử có thể được thay thế tiếp.

## 3. Cập nhật trạng thái sau từng thao tác

### next()

Giả sử cursor đang ở vị trí `i`:

1. Nếu `i` bằng kích thước danh sách, ném `NoSuchElementException`.
2. Lưu `i` vào `lastReturned`.
3. Tăng cursor thành `i + 1`.
4. Trả về phần tử tại `i`.

~~~java
lastReturned = cursor;
return elements.get(cursor++);
~~~

### previous()

Nếu cursor đang ở vị trí `i`, phần tử được trả về nằm tại `i - 1`:

1. Nếu cursor bằng 0, ném `NoSuchElementException`.
2. Giảm cursor một đơn vị.
3. Gán cursor mới vào `lastReturned`.
4. Trả về phần tử tại cursor mới.

~~~java
int index = --cursor;
lastReturned = index;
return elements.get(index);
~~~

Một lỗi phổ biến là gán `lastReturned = cursor` trước khi giảm cursor. Khi đó, `lastReturned` trỏ đến phần tử sau phần tử vừa trả về. Lời gọi `remove()` tiếp theo có thể xóa nhầm phần tử.

### remove()

`remove()` xóa đúng phần tử vừa trả về. Sau khi xóa, cursor cần điều chỉnh tùy theo vị trí của phần tử:

~~~java
if (lastReturned < 0) {
    throw new IllegalStateException();
}

elements.remove(lastReturned);
if (lastReturned < cursor) {
    cursor--;
}
lastReturned = -1;
~~~

Điều kiện `lastReturned < cursor` xử lý hai hướng:

- Sau `next()`, cursor nằm sau phần tử vừa trả về. Xóa phần tử đó làm các phần tử sau dịch trái, vì vậy phải giảm cursor.
- Sau `previous()`, cursor nằm ngay trước phần tử vừa trả về. Xóa phần tử đó không yêu cầu giảm cursor.

Nếu luôn giảm cursor sau `remove()`, trường hợp xóa sau `previous()` có thể làm iterator lùi quá một vị trí. Nếu không bao giờ giảm cursor, trường hợp xóa sau `next()` có thể bỏ qua phần tử kế tiếp.

Sau khi xóa, đặt `lastReturned = -1`. Nếu không, một lần `remove()` tiếp theo có thể xóa tiếp phần tử ở cùng chỉ số dù chưa có `next()` hoặc `previous()` mới.

### add()

`add(E)` chèn phần tử ngay tại cursor:

~~~java
elements.add(cursor, element);
cursor++;
lastReturned = -1;
~~~

Cursor tăng vì phần tử mới được chèn trước vị trí mà `next()` sẽ đọc. `lastReturned` phải được vô hiệu hóa vì sau `add()` không còn phần tử nào được trả về bởi một thao tác đọc gần nhất mà `remove()` hoặc `set()` có thể tác động.

Sau `add()`, gọi `previous()` sẽ trả về phần tử vừa chèn; gọi `next()` sẽ trả về phần tử vốn nằm ở vị trí cursor trước khi chèn. Cả hai lời gọi đọc này đều thiết lập lại `lastReturned`.

### set()

`set(E)` thay thế phần tử được trả về gần nhất, không di chuyển cursor và không làm thay đổi cấu trúc danh sách:

~~~java
if (lastReturned < 0) {
    throw new IllegalStateException();
}
elements.set(lastReturned, element);
~~~

`set()` không đặt lại `lastReturned`. Vì vậy, một iterator có thể gọi `set()` nhiều lần cho cùng phần tử nếu chưa gọi `remove()` hoặc `add()` và chưa có lần `next()` hoặc `previous()` mới.

## 4. Theo dõi các chuỗi thao tác dễ sai

### Xóa sau next()

Với `[A, B, C]`, bắt đầu ở đầu:

| Bước | Thao tác | Danh sách | cursor | lastReturned |
|---|---|---|---:|---:|
| 1 | Tạo iterator | `[A, B, C]` | 0 | -1 |
| 2 | `next()` trả A | `[A, B, C]` | 1 | 0 |
| 3 | `remove()` | `[B, C]` | 0 | -1 |
| 4 | `next()` trả B | `[B, C]` | 1 | 0 |

Sau khi xóa A, B dịch từ chỉ số 1 về 0. Cursor cũng phải lùi về 0 để lần `next()` tiếp theo trả B.

### Xóa sau previous()

Bắt đầu ở cuối danh sách `[A, B, C]`, cursor bằng 3:

| Bước | Thao tác | Danh sách | cursor | lastReturned |
|---|---|---|---:|---:|
| 1 | `previous()` trả C | `[A, B, C]` | 2 | 2 |
| 2 | `remove()` | `[A, B]` | 2 | -1 |
| 3 | `previous()` trả B | `[A, B]` | 1 | 1 |

Ở bước 2, cursor vẫn bằng 2. Danh sách sau xóa có hai phần tử và cursor đang ở cuối danh sách. Nếu giảm cursor vô điều kiện, lần `previous()` kế tiếp sẽ trả A, bỏ qua B.

### Đổi hướng rồi xóa

Đổi hướng không tự làm mất quyền xóa. Phần tử được trả về bởi thao tác đọc gần nhất mới là phần tử được phép xóa:

~~~text
Danh sách: [A, B, C], cursor = 0
next()     -> trả A, cursor = 1, lastReturned = 0
next()     -> trả B, cursor = 2, lastReturned = 1
previous() -> trả B, cursor = 1, lastReturned = 1
remove()   -> xóa B, danh sách [A, C], cursor = 1, lastReturned = -1
next()     -> trả C
~~~

`previous()` vừa trả về B nên `remove()` xóa B. Nếu implementation giữ `lastReturned = 0` từ lần `next()` đầu tiên, nó sẽ xóa A thay vì B.

### next() rồi previous() hoặc previous() rồi next()

Hai thao tác đổi hướng liên tiếp có thể trả về cùng một phần tử:

- `next()` trả A rồi `previous()` trả lại A.
- `previous()` trả B rồi `next()` trả lại B.

Mỗi thao tác phải cập nhật `lastReturned` bằng chỉ số phần tử mà chính nó trả về. Sau chuỗi đổi hướng, `remove()` hoặc `set()` vẫn tác động lên phần tử vừa được trả về cuối cùng.

### add() rồi remove() hoặc set()

`add()` làm `lastReturned = -1`. Vì vậy:

~~~java
iterator.next();
iterator.add(newValue);
iterator.remove(); // IllegalStateException
iterator.set(replacement); // IllegalStateException
~~~

Muốn xóa hoặc thay thế một phần tử sau khi thêm, cần gọi `next()` hoặc `previous()` để xác định lại phần tử vừa trả về. Không được giữ quyền thao tác của phần tử trước `add()`.

## 5. Implementation minh họa dùng chỉ số

Lớp dưới đây triển khai `ListIterator<E>` trên một `List<E>`. Nó tập trung thể hiện quy tắc cursor và `lastReturned`; danh sách được giả định chỉ thay đổi qua iterator này trong lúc iterator còn hoạt động. Phần kiểm tra thay đổi cấu trúc bên ngoài được bàn ở mục tiếp theo.

~~~java
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class CursorListIterator<E> implements ListIterator<E> {
    private final List<E> elements;
    private int cursor;
    private int lastReturned = -1;

    public CursorListIterator(List<E> elements) {
        this(elements, 0);
    }

    public CursorListIterator(List<E> elements, int startIndex) {
        this.elements = Objects.requireNonNull(elements, "elements");
        if (startIndex < 0 || startIndex > elements.size()) {
            throw new IndexOutOfBoundsException(
                    "startIndex: " + startIndex);
        }
        this.cursor = startIndex;
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        lastReturned = cursor;
        return elements.get(cursor++);
    }

    @Override
    public boolean hasPrevious() {
        return cursor > 0;
    }

    @Override
    public E previous() {
        if (!hasPrevious()) {
            throw new NoSuchElementException();
        }
        int index = --cursor;
        lastReturned = index;
        return elements.get(index);
    }

    @Override
    public int nextIndex() {
        return cursor;
    }

    @Override
    public int previousIndex() {
        return cursor - 1;
    }

    @Override
    public void remove() {
        checkLastReturned();
        elements.remove(lastReturned);
        if (lastReturned < cursor) {
            cursor--;
        }
        lastReturned = -1;
    }

    @Override
    public void set(E element) {
        checkLastReturned();
        elements.set(lastReturned, element);
    }

    @Override
    public void add(E element) {
        elements.add(cursor, element);
        cursor++;
        lastReturned = -1;
    }

    private void checkLastReturned() {
        if (lastReturned < 0) {
            throw new IllegalStateException(
                    "No element is eligible for remove() or set()");
        }
    }
}
~~~

Implementation này phù hợp để học thuật toán trên danh sách chỉ số. Với `ArrayList`, truy cập theo chỉ số là hiệu quả. Với `LinkedList`, `get(index)` có thể phải đi qua nhiều node; một iterator chuyên dụng cho linked list nên giữ node kế tiếp và node vừa trả về để tránh truy cập chỉ số lặp lại.

Không dùng implementation minh họa này khi mã khác có thể thay đổi cấu trúc `elements` trong lúc iterator hoạt động. Khi đó, cursor và `lastReturned` có thể trở nên lỗi thời. Collection thực tế cần kiểm tra phiên bản cấu trúc hoặc kiểm soát quyền thay đổi.

## 6. Fail-fast khi collection bị sửa bên ngoài

Một iterator dựa trên chỉ số có thể kiểm tra `modCount` của collection. Khi iterator được tạo, nó lưu phiên bản hiện tại vào `expectedModCount`. Mỗi thao tác đọc hoặc sửa đổi kiểm tra hai giá trị:

~~~java
private void checkForComodification() {
    if (expectedModCount != owner.modCount) {
        throw new ConcurrentModificationException();
    }
}
~~~

Khi chính iterator gọi `remove()` hoặc `add()`, collection tăng `modCount`; iterator phải cập nhật `expectedModCount` tương ứng. Nếu một thành phần khác thêm hoặc xóa phần tử, `modCount` thay đổi nhưng `expectedModCount` không đổi, nên thao tác iterator tiếp theo có thể ném `ConcurrentModificationException`.

Không nên tăng phiên bản cấu trúc khi chỉ gọi `set()` để thay giá trị tại một vị trí nếu định nghĩa `modCount` chỉ theo dõi thay đổi cấu trúc. Thay thế phần tử không làm dịch chuyển cursor hoặc chỉ số của các phần tử khác.

Fail-fast là cơ chế phát hiện lỗi sử dụng trong môi trường đơn luồng hoặc khi có sửa đổi ngoài iterator; nó không phải cơ chế đồng bộ và không bảo đảm phát hiện mọi race condition. Nếu cần duyệt đồng thời, chọn collection có chính sách concurrency phù hợp hoặc tạo snapshot.

## 7. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Quy tắc đúng |
|---|---|---|
| `previous()` không cập nhật `lastReturned` | `remove()` hoặc `set()` tác động lên phần tử của lần đọc trước | Mọi `next()` và `previous()` đều ghi lại phần tử vừa trả về |
| Gán `lastReturned = cursor` trước khi giảm cursor trong `previous()` | Trỏ sang phần tử kế tiếp, có thể xóa nhầm | Giảm cursor trước rồi lưu chỉ số mới |
| `remove()` luôn giảm cursor | Xóa sau `previous()` có thể làm lùi quá một phần tử | Chỉ giảm khi `lastReturned < cursor` |
| `remove()` không giảm cursor sau `next()` | Phần tử ngay sau phần tử bị xóa có thể bị bỏ qua | Điều chỉnh cursor khi phần tử bị xóa nằm trước cursor |
| Không đặt `lastReturned = -1` sau `remove()` | Có thể xóa hai lần mà không có lần đọc mới | Vô hiệu hóa trạng thái sau khi xóa thành công |
| `add()` giữ `lastReturned` cũ | `remove()` hoặc `set()` có thể tác động lên phần tử không còn hợp lệ | Sau add(), tăng cursor và đặt lastReturned về -1 |
| `set()` vô hiệu hóa `lastReturned` | Không cho phép thay thế lại phần tử vừa trả về dù hợp đồng cho phép | Giữ lastReturned sau set() |
| `hasNext()` hoặc `hasPrevious()` thay đổi trạng thái | Chỉ kiểm tra khả năng duyệt đã làm mất phần tử hoặc thay đổi quyền sửa | Hai phương thức chỉ trả về boolean |
| Dùng chỉ số với linked list | Mỗi lần `get(index)` có thể tốn O(n) | Dùng con trỏ node phù hợp với cấu trúc |
| Không kiểm tra sửa đổi ngoài iterator | Chỉ số cũ có thể trỏ nhầm phần tử sau khi danh sách đổi | Dùng modCount/expectedModCount hoặc snapshot |

## 8. Ma trận kiểm thử cho trạng thái lastReturned

Một bộ kiểm thử chỉ chạy từ đầu đến cuối danh sách chưa đủ để xác minh `ListIterator`. Cần kiểm thử các chuỗi thao tác vì lỗi thường chỉ xuất hiện sau khi đổi hướng hoặc sửa dữ liệu.

| Chuỗi thao tác | Kết quả cần xác minh |
|---|---|
| `remove()` ngay sau khi tạo iterator | `IllegalStateException` |
| `set()` ngay sau khi tạo iterator | `IllegalStateException` |
| `next(); remove()` | Xóa phần tử vừa trả về; cursor lùi một |
| `previous(); remove()` | Xóa phần tử vừa trả về; cursor giữ vị trí |
| `next(); previous(); remove()` | Xóa phần tử được `previous()` trả về |
| `previous(); next(); remove()` | Xóa phần tử được `next()` trả về |
| `next(); remove(); remove()` | Lần remove thứ hai ném `IllegalStateException` |
| `next(); add(X); remove()` | `IllegalStateException` |
| `next(); add(X); set(Y)` | `IllegalStateException` |
| `next(); set(X); set(Y)` | Cả hai lần set đều thay thế phần tử hợp lệ |
| `next(); add(X); previous()` | previous trả về phần tử vừa thêm |
| `previous(); add(X); next()` | next trả về phần tử vốn nằm sau vị trí chèn |
| Thay đổi cấu trúc từ bên ngoài | Iterator fail-fast hoặc tuân theo chính sách snapshot đã công bố |

### Ví dụ JUnit 5

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorStateTest {

    private List<String> values() {
        return new ArrayList<>(Arrays.asList("A", "B", "C"));
    }

    @Test
    void removeSauNextDieuChinhCursor() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        it.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", it.next());
    }

    @Test
    void removeSauPreviousKhongLuiCursorThemLanNua() {
        List<String> values = values();
        ListIterator<String> it =
                new CursorListIterator<>(values, values.size());

        assertEquals("C", it.previous());
        it.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", it.previous());
    }

    @Test
    void doiHuongCapNhatLastReturned() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        assertEquals("B", it.next());
        assertEquals("B", it.previous());
        it.remove();

        assertEquals(Arrays.asList("A", "C"), values);
        assertEquals("C", it.next());
    }

    @Test
    void previousRoiNextXoaPhanTuVuaDuocNextTraVe() {
        List<String> values = values();
        ListIterator<String> it =
                new CursorListIterator<>(values, 2);

        assertEquals("B", it.previous());
        assertEquals("B", it.next());
        it.remove();

        assertEquals(Arrays.asList("A", "C"), values);
        assertEquals("C", it.next());
    }

    @Test
    void addVoHieuHoaQuyenRemoveVaSet() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        it.add("X");

        assertEquals(Arrays.asList("A", "X", "B", "C"), values);
        assertThrows(IllegalStateException.class, it::remove);
        assertThrows(
                IllegalStateException.class,
                () -> it.set("Y"));
        assertEquals("B", it.next());
    }

    @Test
    void setCoTheLapLaiChoPhanTuVuaTraVe() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        it.set("A1");
        it.set("A2");

        assertEquals("A2", values.get(0));
        assertEquals("B", it.next());
    }

    @Test
    void removeHaiLanLienTiepKhongHopLe() {
        List<String> values = values();
        ListIterator<String> it = new CursorListIterator<>(values);

        assertEquals("A", it.next());
        it.remove();

        assertThrows(IllegalStateException.class, it::remove);
        assertEquals(Arrays.asList("B", "C"), values);
    }

    @Test
    void addTaiCursorVaDuyetLaiTheoHaiHuong() {
        List<String> values = values();
        ListIterator<String> it =
                new CursorListIterator<>(values, 1);

        it.add("X");

        assertEquals(Arrays.asList("A", "X", "B", "C"), values);
        assertEquals("X", it.previous());
        assertEquals("X", it.next());
        assertEquals(2, it.nextIndex());
        assertEquals(1, it.previousIndex());
    }

    @Test
    void cursorBanDauNamTrongKhoangHopLe() {
        List<String> values = values();

        assertThrows(
                IndexOutOfBoundsException.class,
                () -> new CursorListIterator<>(values, -1));
        assertThrows(
                IndexOutOfBoundsException.class,
                () -> new CursorListIterator<>(values, 4));
    }
}
~~~

Trong ví dụ trên, mỗi test kiểm tra cả danh sách sau thao tác và phần tử được trả về tiếp theo. Chỉ kiểm tra kích thước danh sách có thể bỏ sót lỗi cursor: danh sách có thể bị xóa đúng một phần tử nhưng iterator vẫn bỏ qua hoặc lặp một phần tử.

## 9. Cách rà soát implementation

Khi review một iterator tự cài đặt, hãy lần theo trạng thái sau từng lời gọi thay vì chỉ đọc riêng từng phương thức:

1. Sau `next()`, `lastReturned` có trỏ đúng phần tử vừa trả về không?
2. Sau `previous()`, cursor đã giảm trước khi ghi `lastReturned` chưa?
3. Sau `remove()`, cursor có điều chỉnh theo quan hệ giữa `lastReturned` và cursor không?
4. Sau `remove()` hoặc `add()`, `lastReturned` đã bị vô hiệu hóa chưa?
5. Sau `set()`, `lastReturned` có còn hợp lệ không?
6. `hasNext()` và `hasPrevious()` có giữ nguyên cursor lẫn `lastReturned` không?
7. Thay đổi cấu trúc ngoài iterator có được phát hiện hoặc xử lý theo hợp đồng không?

Nên viết test theo chuỗi thao tác có chủ đích: đọc xuôi, đọc ngược, đổi hướng, xóa, thêm rồi đọc lại. Những chuỗi này bộc lộ lỗi trạng thái nhanh hơn một vòng lặp đơn giản.

## 10. Nguyên tắc cần nhớ

- `cursor` biểu diễn vị trí giữa các phần tử; `lastReturned` biểu diễn phần tử đọc gần nhất.
- Cả `next()` và `previous()` đều cập nhật `lastReturned`.
- `remove()` chỉ giảm cursor khi phần tử bị xóa nằm trước cursor.
- `remove()` và `add()` vô hiệu hóa `lastReturned`; `set()` giữ trạng thái này.
- Đổi hướng không tự tiêu thụ quyền `remove()` hoặc `set()`, nhưng lần đọc mới phải thay thế phần tử được ghi nhớ.
- Không cho phép sửa đổi cấu trúc ngoài iterator mà không có chính sách phát hiện hoặc đồng bộ rõ ràng.

Một `ListIterator` đúng không chỉ trả về đúng phần tử ở lần đọc kế tiếp. Nó còn phải duy trì chính xác quyền thao tác trên phần tử vừa trả về qua mọi chuỗi `next()`, `previous()`, `remove()`, `set()` và `add()`.
