# Khởi tạo expectedModCount khi tạo iterator

## Mục tiêu

Sau bài học này, bạn có thể:

- Giải thích vì sao iterator ghi nhận phiên bản cấu trúc của collection tại thời điểm được tạo.
- Phân biệt `modCount` của collection với `expectedModCount` của từng iterator.
- Theo dõi điều gì xảy ra khi collection bị thay đổi cấu trúc sau khi iterator đã được tạo.
- Giải thích vì sao thao tác xóa qua chính iterator có thể tiếp tục duyệt mà không tự gây `ConcurrentModificationException`.
- Nhận biết thay đổi cấu trúc và thay đổi giá trị phần tử.
- Hiểu giới hạn best-effort của fail-fast và chọn chiến lược phù hợp khi cần cập nhật đồng thời.

## Ý tưởng: iterator ghi nhớ phiên bản mà nó bắt đầu quan sát

Một iterator cần biết vị trí phần tử kế tiếp, nhưng trong nhiều collection nó còn cần phát hiện xem cấu trúc dữ liệu có bị thay đổi ngoài lượt duyệt hiện tại hay không.

Một kỹ thuật thường dùng là lưu hai bộ đếm:

- `modCount` thuộc về collection. Nó tăng khi collection thực hiện một thay đổi cấu trúc theo quy tắc của triển khai.
- `expectedModCount` thuộc về iterator. Nó ghi nhận giá trị `modCount` mà iterator quan sát tại thời điểm được tạo hoặc sau khi iterator tự thực hiện một thay đổi được phép.

Khi iterator chuẩn bị thực hiện một thao tác cần kiểm tra, nó so sánh hai giá trị. Nếu chúng khác nhau, collection đã có thay đổi cấu trúc mà iterator chưa đồng bộ. Iterator có thể ném `ConcurrentModificationException`.

Mô hình khái quát:

~~~text
Collection:
    modCount = 5

Tạo iterator:
    expectedModCount = modCount
    expectedModCount = 5

Iterator bắt đầu duyệt:
    expectedModCount == modCount
    5 == 5  -> tiếp tục

Mã khác thêm một phần tử:
    modCount = 6
    expectedModCount vẫn là 5

Iterator kiểm tra:
    expectedModCount != modCount
    5 != 6  -> ConcurrentModificationException
~~~

Điểm mấu chốt của bài học là thời điểm khởi tạo: iterator ghi nhận phiên bản hiện tại khi `iterator()` tạo ra nó. Nếu collection đã được thay đổi trước thời điểm đó, iterator mới ghi nhận phiên bản mới và có thể bắt đầu một lượt duyệt bình thường.

## Vì sao cần expectedModCount riêng cho từng iterator?

Collection có thể có nhiều iterator cùng tồn tại. Mỗi iterator giữ vị trí duyệt riêng và cần biết phiên bản cấu trúc mà chính nó đang quan sát.

Ví dụ, hai iterator được tạo khi `modCount` bằng 3:

~~~text
Collection:
    modCount = 3

iteratorA:
    expectedModCount = 3
    cursor = 0

iteratorB:
    expectedModCount = 3
    cursor = 0
~~~

Nếu iteratorA gọi `next()`, nó chỉ thay đổi cursor của A. Hai giá trị phiên bản vẫn bằng nhau và B vẫn hợp lệ.

Nếu iteratorA gọi `remove()` và thao tác đó làm collection thay đổi cấu trúc, `modCount` tăng lên 4. IteratorA có thể cập nhật `expectedModCount` của chính nó thành 4 sau khi xóa thành công. IteratorB vẫn giữ giá trị 3, nên lần kiểm tra tiếp theo của B có thể phát hiện thay đổi:

~~~text
Sau iteratorA.remove():

Collection:
    modCount = 4

iteratorA:
    expectedModCount = 4   -> đã đồng bộ

iteratorB:
    expectedModCount = 3   -> phiên bản cũ
~~~

Vì thế, một iterator có thể tiếp tục sau khi tự xóa phần tử, trong khi iterator khác trên cùng collection có thể bị fail-fast.

## Thế nào là thay đổi cấu trúc?

`modCount` thường đại diện cho thay đổi cấu trúc (structural modification), chứ không phải bộ đếm mọi lần ghi dữ liệu.

Với một danh sách kiểu `ArrayList`, các thao tác như thêm hoặc xóa phần tử làm thay đổi số phần tử hay cấu trúc danh sách. Ngược lại, thay thế giá trị tại một vị trí hiện có bằng `set(index, value)` không làm thay đổi kích thước danh sách.

| Thao tác ví dụ trên ArrayList | Thay đổi cấu trúc? | Ảnh hưởng thường thấy tới modCount |
|---|---|---|
| `add(value)` | Có | Tăng |
| `add(index, value)` | Có | Tăng |
| `remove(index)` | Có | Tăng |
| `clear()` khi danh sách có phần tử | Có | Tăng |
| `set(index, value)` | Không | Không tăng |
| Đọc `get(index)` | Không | Không tăng |

Đây là cách phân loại theo hành vi của `ArrayList`; mỗi collection tự định nghĩa những thao tác nào được xem là thay đổi cấu trúc theo hợp đồng và cách triển khai của nó. Không nên giả định `modCount` là API công khai hoặc mọi collection đều dùng đúng cơ chế nội bộ giống nhau.

Ví dụ với `ArrayList`:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
Iterator<String> iterator = names.iterator();

names.set(1, "Chi"); // Thay giá trị, không đổi kích thước

System.out.println(iterator.next()); // An
System.out.println(iterator.next()); // Chi
~~~

Iterator không nhất thiết ném `ConcurrentModificationException` khi phần tử hiện có bị thay thế bằng `set()`. Trong ví dụ `ArrayList`, iterator đọc phần tử từ danh sách và có thể thấy giá trị mới tại vị trí chưa duyệt.

Ngược lại:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
Iterator<String> iterator = names.iterator();

names.add("Chi"); // Thay đổi cấu trúc sau khi tạo iterator

iterator.next();  // Có thể ném ConcurrentModificationException
~~~

Lời gọi `add()` làm thay đổi cấu trúc. Iterator cũ vẫn giữ phiên bản đã ghi nhận khi được tạo.

## Khởi tạo expectedModCount trong iterator của collection tùy chỉnh

Ta có thể minh họa cơ chế bằng một collection nhỏ tên `VersionedList<E>`. Collection quản lý danh sách nội bộ và một bộ đếm `modCount`. Mỗi iterator mới ghi nhận giá trị bộ đếm vào `expectedModCount`.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class VersionedList<E> implements Iterable<E> {
    private final List<E> elements = new ArrayList<>();
    private int modCount;

    public int size() {
        return elements.size();
    }

    public void add(E value) {
        elements.add(value);
        modCount++;
    }

    public E get(int index) {
        return elements.get(index);
    }

    // Thay giá trị hiện có, không thay đổi cấu trúc.
    public E set(int index, E value) {
        return elements.set(index, value);
    }

    public E removeAt(int index) {
        E removed = elements.remove(index);
        modCount++;
        return removed;
    }

    @Override
    public Iterator<E> iterator() {
        return new VersionedIterator();
    }

    private final class VersionedIterator implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;

        // Chụp phiên bản ngay khi đối tượng iterator được tạo.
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
                throw new IllegalStateException(
                    "Cần gọi next() trước khi remove()"
                );
            }

            VersionedList.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;

            // Iterator đã tự thay đổi collection nên đồng bộ phiên bản.
            expectedModCount = modCount;
        }
    }
}
~~~

Dòng quan trọng nhất nằm trong phần khởi tạo của iterator:

~~~java
private int expectedModCount = modCount;
~~~

Mỗi lần gọi `iterator()`, `new VersionedIterator()` tạo một đối tượng mới. Khi đối tượng đó được tạo, biểu thức khởi tạo đọc giá trị `modCount` hiện tại của collection và lưu vào trường riêng của iterator.

Ví dụ:

~~~java
VersionedList<String> names = new VersionedList<>();
names.add("An");   // modCount = 1
names.add("Binh"); // modCount = 2

Iterator<String> first = names.iterator();
// first.expectedModCount = 2

names.add("Chi");  // modCount = 3

Iterator<String> second = names.iterator();
// second.expectedModCount = 3
~~~

`first` được tạo trước lần thêm Chi nên giữ phiên bản 2. `second` được tạo sau lần thêm Chi nên giữ phiên bản 3. Khi kiểm tra, first phát hiện sai khác còn second bắt đầu trên cấu trúc hiện tại.

## Theo dõi các mốc thời gian của expectedModCount

Giả sử collection có ba phần tử A, B, C và `modCount = 3`.

| Thời điểm | Sự kiện | modCount | expectedModCount của iterator cũ |
|---|---|---:|---:|
| T0 | Collection có A, B, C | 3 | Chưa có iterator |
| T1 | Tạo iterator | 3 | 3 |
| T2 | Gọi `next()` trả A | 3 | 3 |
| T3 | Mã bên ngoài thêm D | 4 | 3 |
| T4 | Iterator kiểm tra phiên bản | 4 | 3 |
| T5 | Phát hiện sai khác | 4 | Ném `ConcurrentModificationException` |

Nếu tạo iterator mới tại T3 sau khi D đã được thêm, iterator mới sẽ ghi nhận 4:

~~~java
VersionedList<String> names = new VersionedList<>();
names.add("A");
names.add("B");

Iterator<String> oldIterator = names.iterator();

names.add("C");

Iterator<String> newIterator = names.iterator();

System.out.println(newIterator.next()); // A
System.out.println(newIterator.next()); // B
System.out.println(newIterator.next()); // C
~~~

`newIterator` không bị lỗi chỉ vì collection đã từng thay đổi. Nó được tạo sau thay đổi nên `expectedModCount` đã khớp với `modCount` hiện tại.

Không nên nhầm điều này với việc iterator cũ tự cập nhật phiên bản. Iterator cũ không tự biết thay đổi đã xảy ra; nó vẫn giữ giá trị được chụp khi tạo.

## Vì sao iterator.remove() cập nhật expectedModCount?

Iterator fail-fast không có nghĩa mọi thao tác thay đổi đều làm chính iterator đó mất hiệu lực. Hợp đồng `Iterator` cho phép iterator hỗ trợ `remove()` để xóa phần tử vừa trả về.

Khi iterator tự xóa phần tử, nó biết chính xác thay đổi mà nó vừa thực hiện. Vì vậy, triển khai có thể cập nhật `expectedModCount` sau khi xóa thành công:

~~~java
public void remove() {
    checkForComodification();

    if (lastReturned < 0) {
        throw new IllegalStateException();
    }

    collection.removeAt(lastReturned);
    cursor = lastReturned;
    lastReturned = -1;

    expectedModCount = modCount;
}
~~~

Nếu bỏ dòng cuối, lần kiểm tra kế tiếp có thể thấy `expectedModCount` cũ khác `modCount` mới và ném `ConcurrentModificationException`, dù thay đổi vừa rồi do chính iterator thực hiện hợp lệ.

Ví dụ với `VersionedList`:

~~~java
VersionedList<String> names = new VersionedList<>();
names.add("An");
names.add("Binh");
names.add("Chi");

Iterator<String> iterator = names.iterator();

System.out.println(iterator.next()); // An
iterator.remove();                   // Iterator tự xóa An

System.out.println(iterator.next()); // Binh
System.out.println(iterator.next()); // Chi
~~~

Sau `remove()`, iterator điều chỉnh cursor để phần tử kế tiếp không bị bỏ qua, vô hiệu hóa `lastReturned` để không xóa hai lần, và đồng bộ `expectedModCount` với phiên bản mới.

Các iterator khác trên cùng collection không được cập nhật theo cách này. Chúng vẫn giữ phiên bản cũ và có thể fail-fast ở lần kiểm tra tiếp theo.

## Fail-fast khi dùng enhanced for

Vòng lặp enhanced for trên một đối tượng `Iterable` sử dụng iterator. Vì vậy, nếu mã khách thay đổi cấu trúc collection trực tiếp trong thân vòng lặp, iterator có thể phát hiện sai khác phiên bản.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));

for (String name : names) {
    if (name.equals("Binh")) {
        names.remove(name); // Sửa collection bên ngoài iterator
    }
}
~~~

Với `ArrayList`, cách viết này có thể ném `ConcurrentModificationException` khi iterator thực hiện thao tác kiểm tra tiếp theo. Ngoại lệ có thể xuất hiện ở lần `next()` tiếp theo hoặc một thao tác khác tùy triển khai; không nên dựa vào một vị trí ném ngoại lệ cố định cho mọi collection.

Cách sửa là để iterator thực hiện thao tác xóa:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("Binh")) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Chi]
~~~

Hoặc dùng `removeIf` khi điều kiện xóa biểu đạt được bằng một predicate:

~~~java
names.removeIf(name -> name.equals("Binh"));
~~~

Với `ListIterator`, có thể dùng `add()` hoặc `remove()` của chính iterator để cập nhật danh sách trong khi duyệt theo hợp đồng.

## Những gì fail-fast không bảo đảm

Fail-fast hữu ích để phát hiện một số lỗi lập trình, nhưng không phải cơ chế đồng bộ hoặc bảo vệ dữ liệu trước truy cập đồng thời.

Cần nhớ các giới hạn sau:

1. **Best-effort:** Java Collections Framework mô tả fail-fast là nỗ lực phát hiện lỗi. Không có bảo đảm mọi sửa đổi cấu trúc đều được phát hiện.
2. **Không chỉ dành cho nhiều luồng:** một luồng duy nhất cũng có thể gây `ConcurrentModificationException` nếu sửa collection bên ngoài iterator đang hoạt động.
3. **Không thay thế khóa:** `modCount` không phải khóa và không làm các thao tác trên collection trở thành nguyên tử.
4. **Không dùng ngoại lệ để điều khiển luồng:** chương trình không nên dựa vào `ConcurrentModificationException` để quyết định đồng bộ hoặc khôi phục dữ liệu.
5. **Không phải mọi collection đều fail-fast:** một số collection đồng thời dùng iterator weakly consistent hoặc snapshot.
6. **Không phải mọi phương thức đều kiểm tra cùng thời điểm:** vị trí kiểm tra phụ thuộc triển khai. Ví dụ, không được suy luận rằng `hasNext()` của mọi iterator luôn kiểm tra `modCount`.

`modCount` trong ví dụ là một biến `int` bình thường. Nếu nhiều luồng truy cập collection mà không đồng bộ, việc đọc và ghi biến này không cung cấp bảo đảm an toàn bộ nhớ. Việc so sánh hai số nguyên không thay thế cơ chế khóa, cấu trúc đồng thời hoặc quy tắc chia sẻ dữ liệu.

## So sánh các chính sách iterator khi collection thay đổi

Không phải collection nào cũng dùng `expectedModCount`. Chính sách iterator có thể khác nhau tùy mục tiêu sử dụng.

| Chính sách | Hành vi khi collection thay đổi | Ví dụ |
|---|---|---|
| Fail-fast | Có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc ngoài iterator. | `ArrayList`, `HashMap`, `HashSet`. |
| Snapshot | Duyệt ảnh chụp dữ liệu tại thời điểm iterator được tạo. | `CopyOnWriteArrayList`. |
| Weakly consistent | Có thể quan sát một phần cập nhật đồng thời; không phải ảnh chụp cố định và không fail-fast chỉ vì collection thay đổi. | `ConcurrentHashMap`, `ConcurrentLinkedQueue`. |

### Snapshot iterator

`CopyOnWriteArrayList` tạo iterator trên một mảng snapshot. Nếu danh sách gốc thay đổi sau khi iterator được tạo, iterator hiện tại vẫn duyệt mảng đã chụp. Iterator mới có thể nhìn thấy phiên bản mới.

~~~java
CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>(List.of("An", "Binh"));

Iterator<String> oldIterator = names.iterator();

names.add("Chi");

while (oldIterator.hasNext()) {
    System.out.println(oldIterator.next());
}
// Old iterator chỉ thấy An, Binh.

Iterator<String> newIterator = names.iterator();
// New iterator thấy An, Binh, Chi.
~~~

Snapshot giúp lượt duyệt ổn định, nhưng tạo bản sao có chi phí bộ nhớ và thời gian khi cập nhật. Iterator của `CopyOnWriteArrayList` không hỗ trợ `remove()`, `set()` hoặc `add()`.

### Weakly consistent iterator

`ConcurrentHashMap` và các collection đồng thời khác có thể cung cấp iterator weakly consistent. Iterator không ném `ConcurrentModificationException` chỉ vì collection thay đổi đồng thời. Nó có thể phản ánh một số cập nhật nhưng không bảo đảm nhìn thấy toàn bộ thay đổi xảy ra sau thời điểm tạo iterator.

~~~java
ConcurrentHashMap<String, Integer> scores =
    new ConcurrentHashMap<>();

scores.put("An", 8);
scores.put("Binh", 9);

Iterator<String> iterator = scores.keySet().iterator();

scores.put("Chi", 10);

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Không nên viết kiểm thử yêu cầu iterator weakly consistent luôn phải hoặc luôn không phải nhìn thấy Chi. Hợp đồng cho phép quan sát cập nhật theo cách yếu nhất quán, không tạo một snapshot chính xác tại một thời điểm.

## Kiểm thử thời điểm khởi tạo và đồng bộ phiên bản

Kiểm thử cần phân biệt iterator cũ, iterator mới và iterator tự thay đổi collection.

Ví dụ JUnit 5 cho `VersionedList` ở trên:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;

import org.junit.jupiter.api.Test;

class VersionedListTest {

    @Test
    void iteratorCreatedBeforeStructuralChangeDetectsMismatch() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();
        values.add("C");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void iteratorCreatedAfterStructuralChangeCapturesCurrentVersion() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        values.add("C");
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
    }

    @Test
    void iteratorRemoveUpdatesExpectedVersion() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals("B", iterator.next());
        assertEquals(1, values.size());
    }

    @Test
    void externalSetDoesNotChangeStructureInThisImplementation() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();
        values.set(1, "X");

        assertEquals("A", iterator.next());
        assertEquals("X", iterator.next());
    }

    @Test
    void twoIteratorsDoNotShareExpectedVersion() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        Iterator<String> first = values.iterator();
        Iterator<String> second = values.iterator();

        assertEquals("A", first.next());
        first.remove();

        assertThrows(
            ConcurrentModificationException.class,
            second::next
        );

        assertEquals("B", first.next());
    }

    @Test
    void failedNextAtEndDoesNotChangeCollectionVersion() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");

        Iterator<String> iterator = values.iterator();
        assertEquals("A", iterator.next());

        assertThrows(
            java.util.NoSuchElementException.class,
            iterator::next
        );

        assertEquals(1, values.size());
    }
}
~~~

Các kiểm thử xác minh:

- Iterator tạo trước thay đổi cấu trúc phát hiện phiên bản không khớp.
- Iterator tạo sau thay đổi ghi nhận phiên bản hiện tại và duyệt bình thường.
- `remove()` qua iterator cập nhật `expectedModCount`, nên lượt duyệt tiếp tục được.
- `set()` trong triển khai ví dụ không thay đổi bộ đếm cấu trúc.
- Hai iterator có phiên bản kỳ vọng riêng; thao tác xóa của iterator thứ nhất có thể làm iterator thứ hai fail-fast.
- Gọi `next()` sau khi hết phần tử ném `NoSuchElementException` mà không thay đổi collection.

Trong kiểm thử thực tế, hãy tránh phụ thuộc vào chi tiết nội bộ như giá trị số cụ thể của `modCount`. Hãy kiểm tra hành vi công khai của iterator và chỉ kiểm tra bộ đếm trực tiếp trong bài tập triển khai collection do bạn sở hữu.

## Quy trình thiết kế fail-fast iterator

Khi tự xây dựng collection có iterator fail-fast, hãy xác định:

1. Những thao tác nào làm thay đổi cấu trúc và khi nào `modCount` tăng.
2. Iterator được tạo tại thời điểm nào và `expectedModCount` được chụp ở đâu.
3. Những thao tác iterator nào kiểm tra phiên bản trước khi truy cập dữ liệu.
4. Nếu iterator hỗ trợ `remove()`, nó cập nhật `expectedModCount` sau khi thay đổi thành công ra sao.
5. Những iterator khác trên cùng collection sẽ phản ứng thế nào khi một iterator sửa đổi dữ liệu.
6. Các thao tác thay giá trị như `set()` có được xem là thay đổi cấu trúc trong triển khai hay không.
7. Collection có cần fail-fast, snapshot, weakly consistent hay đồng bộ hóa cho truy cập đồng thời.

`expectedModCount` là phiên bản mà một iterator ghi nhận khi bắt đầu lượt duyệt. Việc so sánh nó với `modCount` giúp phát hiện một số thay đổi cấu trúc ngoài iterator. Khi iterator tự thực hiện thao tác xóa được hỗ trợ, nó đồng bộ lại phiên bản của chính mình để tiếp tục duyệt. Hiểu rõ thời điểm chụp phiên bản và giới hạn best-effort giúp bạn sử dụng fail-fast đúng mục đích, không nhầm nó với cơ chế an toàn đa luồng.

