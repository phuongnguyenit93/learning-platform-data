# next(): trả phần tử tiếp theo và cập nhật trạng thái duyệt

## Mục tiêu

Sau bài học này, bạn có thể:

- Diễn giải chính xác hợp đồng của phương thức **Iterator<E>.next()** trong Java.
- Theo dõi vị trí phần tử kế tiếp và phần tử vừa trả về trong một iterator.
- Cài đặt **next()** sao cho mỗi lần gọi thành công trả về đúng một phần tử và cập nhật trạng thái đúng một lần.
- Xử lý trạng thái hết phần tử, phần tử **null**, thao tác **remove()** và thay đổi collection trong khi duyệt.
- Viết kiểm thử cho các chuyển trạng thái quan trọng của iterator.

## Hợp đồng của next()

Trong Java, **Iterator<E>** là giao diện tổng quát dùng để duyệt một chuỗi phần tử có kiểu **E**. Phương thức **next()** có kiểu trả về **E** và thực hiện hai việc gắn liền nhau:

1. Trả về phần tử tiếp theo trong thứ tự duyệt.
2. Tiến trạng thái iterator để lần lấy tiếp theo hướng đến phần tử sau phần tử vừa trả về.

Một lần gọi thành công tương ứng với đúng một phần tử được tiêu thụ. Nếu iterator không còn phần tử nào, **next()** phải ném **NoSuchElementException**.

~~~java
E next();
~~~

Hãy phân biệt ba khái niệm:

- **Phần tử kế tiếp:** phần tử mà iterator sẽ trả về nếu gọi **next()** ngay lúc này.
- **Phần tử vừa trả về:** phần tử được lấy bởi lần gọi **next()** thành công gần nhất.
- **Vị trí duyệt:** trạng thái nội bộ xác định phần tử kế tiếp sẽ là phần tử nào.

Hợp đồng này không yêu cầu mã khách phải gọi **hasNext()** trước mọi lần gọi **next()**. Nếu người gọi biết chắc vẫn còn phần tử, có thể gọi trực tiếp. Tuy nhiên, vòng lặp thông thường nên kiểm tra **hasNext()** để tránh gọi **next()** sau khi đã hết dữ liệu.

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Mỗi vòng lặp chỉ gọi **next()** một lần, vì vậy mỗi phần tử được trả về đúng một lần trong lượt duyệt thông thường.

## Trạng thái của iterator sau mỗi lần next()

Với một danh sách có thể truy cập bằng chỉ số, cách đơn giản để mô hình hóa iterator là dùng biến **cursor**. Biến này lưu chỉ số của phần tử sẽ được trả về tiếp theo, không phải chỉ số phần tử vừa trả về.

Giả sử dữ liệu ban đầu là:

~~~text
Chỉ số:       0       1       2
Dữ liệu:    [ An ]  [ Bình ] [ Chi ]
              ^
            cursor
~~~

Diễn tiến của các lần gọi:

| Thời điểm | Giá trị trả về | cursor sau thao tác | Phần tử kế tiếp |
|---|---|---:|---|
| Trước lần gọi đầu | Chưa có | 0 | An |
| Gọi next() lần 1 | An | 1 | Bình |
| Gọi next() lần 2 | Bình | 2 | Chi |
| Gọi next() lần 3 | Chi | 3 | Không còn |
| Gọi next() lần 4 | Ném NoSuchElementException | 3 | Không còn |

Sau khi lấy phần tử ở vị trí **cursor**, iterator phải chuyển **cursor** sang vị trí tiếp theo. Nếu đã ở cuối dữ liệu, iterator giữ trạng thái hết phần tử và báo lỗi khi **next()** được gọi.

Một cách hình dung khác là iterator luôn đứng ở khoảng giữa hai phần tử:

~~~text
Trước khi lấy:
      cursor
        |
        v
      [ A ] [ B ] [ C ]
        0     1     2

Sau next() trả về A:
              cursor
                |
                v
      [ A ] [ B ] [ C ]
        0     1     2
~~~

Với cấu trúc dữ liệu không có chỉ số, chẳng hạn danh sách liên kết hoặc nguồn dữ liệu phát sinh theo yêu cầu, trạng thái có thể là tham chiếu tới nút hiện tại, một bộ đọc, hoặc bộ đệm. Dù biểu diễn thế nào, ý nghĩa hợp đồng vẫn giữ nguyên: trả phần tử kế tiếp và chuyển trạng thái để không trả lại phần tử đó trong lần gọi thành công tiếp theo.

## Cài đặt next() với cursor

Ví dụ sau tạo một kệ lưu các phần tử trong **ArrayList**. Iterator giữ hai chỉ số:

- **cursor**: vị trí của phần tử kế tiếp cần trả về.
- **lastReturned**: vị trí phần tử được trả về gần nhất, phục vụ cho thao tác **remove()**.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Shelf<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();
    private int modCount;

    public void add(E item) {
        items.add(item);
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new ShelfIterator();
    }

    private final class ShelfIterator implements Iterator<E> {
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
            return cursor < items.size();
        }

        @Override
        public E next() {
            checkForComodification();

            if (cursor >= items.size()) {
                throw new NoSuchElementException(
                    "Không còn phần tử để duyệt"
                );
            }

            E item = items.get(cursor);
            lastReturned = cursor;
            cursor++;
            return item;
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Cần gọi next() trước và chưa remove phần tử đó"
                );
            }

            items.remove(lastReturned);
            modCount++;

            if (lastReturned < cursor) {
                cursor--;
            }

            lastReturned = -1;
            expectedModCount = modCount;
        }
    }
}
~~~

Điểm quan trọng nằm ở thứ tự thao tác trong **next()**:

1. Kiểm tra collection có bị sửa đổi ngoài iterator hay không theo chính sách fail-fast của ví dụ.
2. Kiểm tra **cursor** còn nằm trong phạm vi phần tử hay không.
3. Lấy phần tử tại **cursor**.
4. Ghi nhận chỉ số vừa trả về vào **lastReturned**.
5. Tăng **cursor** đúng một lần.
6. Trả phần tử cho mã khách.

Phần tử được lấy trước khi con trỏ tăng. Vì vậy, nếu thao tác lấy phần tử thất bại, iterator chưa đánh dấu một phần tử mới là đã trả về. Sau khi lấy thành công, trạng thái được cập nhật trước khi phương thức trả kết quả cho mã khách.

### Sử dụng iterator

~~~java
Shelf<String> shelf = new Shelf<>();
shelf.add("Thiết kế hướng đối tượng");
shelf.add("Mẫu Iterator");
shelf.add("Kiểm thử phần mềm");

Iterator<String> iterator = shelf.iterator();

System.out.println(iterator.next()); // Thiết kế hướng đối tượng
System.out.println(iterator.next()); // Mẫu Iterator

iterator.remove();                   // Xóa "Mẫu Iterator"

System.out.println(iterator.next()); // Kiểm thử phần mềm
System.out.println(iterator.hasNext()); // false
~~~

Sau khi xóa phần tử thứ hai, danh sách trở thành:

~~~text
Trước remove(): [Thiết kế hướng đối tượng, Mẫu Iterator, Kiểm thử phần mềm]
Sau remove():   [Thiết kế hướng đối tượng, Kiểm thử phần mềm]
~~~

Iterator điều chỉnh **cursor** để phần tử sau phần tử bị xóa không bị bỏ qua. Đây là lý do cần phân biệt vị trí kế tiếp với vị trí vừa trả về.

## Quan hệ giữa next() và remove()

Theo hợp đồng của **Iterator**, **remove()** xóa phần tử cuối cùng được trả về bởi **next()**, nếu iterator hỗ trợ thao tác này. Đây là thao tác tùy chọn; một iterator không hỗ trợ xóa có thể ném **UnsupportedOperationException**.

Quy tắc trạng thái quan trọng:

- Không thể gọi **remove()** trước khi gọi **next()** thành công.
- Sau một lần **next()** thành công, có thể gọi **remove()** một lần.
- Sau khi đã gọi **remove()**, phải có một lần **next()** thành công khác trước khi gọi **remove()** tiếp.
- Nếu iterator hỗ trợ xóa, nó phải cập nhật trạng thái nội bộ để phần tử kế tiếp không bị bỏ qua hoặc trả lại sai.

Trong ví dụ **ShelfIterator**, **lastReturned = -1** biểu thị hiện không có phần tử hợp lệ để xóa. Sau khi **next()** trả phần tử, **lastReturned** nhận chỉ số của phần tử đó. Sau khi **remove()** xóa phần tử, giá trị được đặt lại thành **-1**.

Ví dụ:

~~~java
Iterator<String> iterator = shelf.iterator();

iterator.remove(); // IllegalStateException: chưa next()

String first = iterator.next();
iterator.remove(); // Hợp lệ nếu iterator hỗ trợ remove()

iterator.remove(); // IllegalStateException: chưa next() lần nữa
~~~

Nếu phần tử bị xóa nằm trước **cursor**, chỉ số của các phần tử phía sau sẽ giảm một. Vì vậy iterator phải giảm **cursor** một đơn vị. Nếu quên điều chỉnh, lần gọi **next()** tiếp theo có thể bỏ qua một phần tử.

## Xử lý khi đã hết phần tử

Khi không còn phần tử, **hasNext()** trả về **false**. Nếu mã khách vẫn gọi **next()**, iterator phải ném **NoSuchElementException**.

~~~java
List<String> empty = List.of();
Iterator<String> iterator = empty.iterator();

System.out.println(iterator.hasNext()); // false
iterator.next(); // NoSuchElementException
~~~

Sau khi đã hết phần tử, gọi **next()** nhiều lần vẫn phải báo **NoSuchElementException**. Không được tự ý quay về đầu danh sách, trả về phần tử cuối cùng lần nữa, hoặc trả về một giá trị giả để biểu thị kết thúc.

Không nên dùng **null** làm tín hiệu hết dữ liệu. Một collection có thể chứa **null** hợp lệ. Iterator phải trả **null** như một phần tử bình thường nếu đó là dữ liệu tiếp theo; chỉ trạng thái hết phần tử mới dẫn đến **NoSuchElementException**.

~~~java
List<String> values = new ArrayList<>();
values.add(null);

Iterator<String> iterator = values.iterator();

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.next());    // null: phần tử hợp lệ
System.out.println(iterator.hasNext()); // false
iterator.next();                        // NoSuchElementException
~~~

Việc phân biệt giá trị trả về với trạng thái duyệt giúp mã khách xử lý được cả dữ liệu rỗng, dữ liệu có **null** và trạng thái kết thúc.

## Iterator lười và trạng thái đọc trước

Không phải iterator nào cũng lấy phần tử từ một mảng hoặc danh sách đã có sẵn. Một iterator có thể đọc dữ liệu từ tệp, trang kết quả, bộ sinh dãy hoặc nguồn dữ liệu bên ngoài. Khi đó, việc lấy phần tử tiếp theo có thể cần đọc hoặc tính toán dữ liệu.

Một triển khai lười thường dùng bộ đệm để lưu phần tử đã đọc trước. Có thể dùng biến **ready** để phân biệt bộ đệm đang chứa phần tử hay không, vì bản thân phần tử được lưu có thể là **null**.

~~~java
private E buffered;
private boolean ready;

public boolean hasNext() {
    if (!ready && sourceHasNext()) {
        buffered = readNextFromSource();
        ready = true;
    }
    return ready;
}

public E next() {
    if (!hasNext()) {
        throw new NoSuchElementException();
    }

    E result = buffered;
    buffered = null;
    ready = false;
    return result;
}
~~~

Trong mô hình này, **hasNext()** có thể đọc trước từ nguồn nhưng phải giữ phần tử trong bộ đệm. Nhiều lần gọi **hasNext()** không được làm mất phần tử đó. Khi **next()** được gọi, iterator trả phần tử đang lưu và xóa trạng thái bộ đệm để chuẩn bị cho lần đọc tiếp theo.

Nếu bỏ biến **ready** và chỉ kiểm tra **buffered != null**, iterator sẽ xử lý sai trường hợp nguồn dữ liệu thực sự trả về **null**. Trạng thái có dữ liệu phải được biểu diễn độc lập với giá trị dữ liệu.

## Thay đổi collection trong khi duyệt

Trạng thái iterator thường dựa trên kích thước hoặc cấu trúc collection. Nếu collection bị sửa từ bên ngoài trong lúc iterator đang hoạt động, vị trí duyệt có thể không còn tương ứng với dữ liệu ban đầu.

Java không quy định mọi iterator đều phải phản ứng giống nhau khi collection nền bị thay đổi ngoài các thao tác được iterator hỗ trợ. Một số iterator có cơ chế fail-fast và có thể ném **ConcurrentModificationException**. Một số iterator khác dùng snapshot hoặc chính sách weakly consistent để hỗ trợ cập nhật đồng thời theo hợp đồng riêng.

Trong ví dụ **ShelfIterator**, biến **expectedModCount** ghi nhận số lần thay đổi cấu trúc tại thời điểm tạo iterator. Mỗi lần **add()** hoặc **remove()** cập nhật **modCount**. Nếu mã khác thay đổi kệ trong khi iterator đang duyệt, lần kiểm tra tiếp theo có thể phát hiện sai khác và ném **ConcurrentModificationException**.

~~~java
Shelf<String> shelf = new Shelf<>();
shelf.add("A");

Iterator<String> iterator = shelf.iterator();
shelf.add("B"); // Sửa collection ngoài iterator

iterator.next(); // ConcurrentModificationException trong ví dụ này
~~~

Fail-fast chỉ là cơ chế phát hiện lỗi lập trình theo kiểu best-effort. Nó không bảo đảm phát hiện mọi sửa đổi đồng thời, không tạo ra đồng bộ giữa các luồng và không làm collection trở nên thread-safe. Nếu cần truy cập đồng thời, hãy chọn collection có hợp đồng phù hợp với yêu cầu của ứng dụng.

## Những lỗi thường gặp khi cài đặt next()

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Tăng **cursor** trong **hasNext()** | Chỉ kiểm tra còn phần tử cũng làm bỏ qua phần tử. | Chỉ thay đổi vị trí khi **next()** trả phần tử thành công. |
| Quên tăng **cursor** trong **next()** | Một phần tử bị trả về lặp lại vô hạn. | Tiến trạng thái đúng một lần sau khi lấy phần tử. |
| Tăng **cursor** trước khi xác nhận còn dữ liệu | Trạng thái có thể vượt khỏi phạm vi hợp lệ. | Kiểm tra hết phần tử trước khi truy cập. |
| Trả **null** khi đã hết | Mã khách không phân biệt được phần tử null với kết thúc. | Ném **NoSuchElementException**. |
| Không điều chỉnh cursor sau remove() | Phần tử đứng sau phần tử bị xóa có thể bị bỏ qua. | Giảm cursor khi phần tử bị xóa nằm trước cursor. |
| Cho phép remove() liên tiếp | Có thể xóa nhầm phần tử hoặc xóa hai lần cùng một phần tử. | Vô hiệu hóa lastReturned sau khi xóa. |
| Dùng chung trạng thái cursor cho nhiều iterator | Các lượt duyệt ảnh hưởng lẫn nhau. | Mỗi iterator mới giữ trạng thái riêng. |

## Kiểm thử hợp đồng next()

Kiểm thử cần xác nhận cả giá trị trả về lẫn trạng thái sau khi gọi. Chỉ kiểm tra danh sách kết quả cuối cùng có thể bỏ sót lỗi tăng con trỏ sai hoặc xóa sai phần tử.

Ví dụ dưới đây dùng JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class ShelfIteratorTest {

    @Test
    void nextReturnsElementsInOrderAndAdvances() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");
        shelf.add("B");

        Iterator<String> iterator = shelf.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotConsumeAnElement() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");

        Iterator<String> iterator = shelf.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
    }

    @Test
    void nullIsReturnedAsAValidElement() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add(null);

        Iterator<String> iterator = shelf.iterator();

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeAdjustsTheNextPosition() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");
        shelf.add("B");
        shelf.add("C");

        Iterator<String> iterator = shelf.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeRequiresOneSuccessfulNext() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");

        Iterator<String> iterator = shelf.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void externalStructuralChangeIsDetected() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("A");

        Iterator<String> iterator = shelf.iterator();
        shelf.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

Các trường hợp này xác minh:

1. **next()** trả phần tử theo đúng thứ tự và tiến vị trí.
2. **hasNext()** được gọi nhiều lần mà không làm tiêu thụ phần tử.
3. **null** được xử lý như dữ liệu, không phải dấu hiệu kết thúc.
4. **remove()** xóa phần tử vừa trả về và điều chỉnh vị trí phần tử kế tiếp.
5. **remove()** tuân thủ trạng thái hợp lệ sau mỗi lần **next()**.
6. Iterator fail-fast của ví dụ phát hiện thay đổi cấu trúc bên ngoài.

Với iterator đọc dữ liệu lười, nên bổ sung kiểm thử nguồn rỗng, nguồn có đúng một phần tử, nguồn có phần tử **null**, nhiều lần gọi **hasNext()** liên tiếp và trường hợp nguồn phát sinh lỗi trong lúc đọc.

## Quy trình tự kiểm tra khi viết next()

Trước khi hoàn thành một iterator, hãy tự trả lời các câu hỏi sau:

- **next()** lấy phần tử nào ở trạng thái hiện tại?
- Sau một lần gọi thành công, trạng thái nào phải thay đổi?
- Nếu không còn phần tử, phương thức ném ngoại lệ nào?
- Nếu phần tử tiếp theo là **null**, iterator có trả đúng giá trị đó không?
- Nếu iterator hỗ trợ **remove()**, nó có nhớ chính xác phần tử vừa trả về không?
- Khi xóa phần tử, vị trí phần tử kế tiếp có được điều chỉnh không?
- Nếu collection bị sửa từ bên ngoài, iterator phản ứng theo chính sách nào?
- Hai iterator được tạo từ cùng aggregate có giữ trạng thái độc lập không?

**next()** là điểm chuyển trạng thái quan trọng nhất của một iterator. Khi phương thức trả về đúng phần tử, cập nhật vị trí đúng một lần và xử lý rõ trạng thái hết dữ liệu, mã khách có thể duyệt tuần tự mà không cần biết cấu trúc lưu trữ bên trong.

