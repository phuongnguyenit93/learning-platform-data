# IllegalStateException khi remove() sai trạng thái

Trong Java, **Iterator<E>.remove()** là thao tác tùy chọn dùng để xóa khỏi collection phần tử mà Iterator vừa trả về bằng **next()**. Khi một Iterator hỗ trợ xóa, nó chỉ cho phép gọi **remove()** một lần sau mỗi lần gọi **next()**. Nếu chưa gọi **next()**, hoặc đã xóa phần tử vừa lấy rồi mà tiếp tục gọi **remove()**, Iterator phải ném **IllegalStateException**.

Ngoại lệ này phản ánh **trạng thái của lượt duyệt**: yêu cầu xóa hiện tại không gắn với một phần tử hợp lệ vừa được trả về. Hiểu quy tắc này giúp tránh lỗi khi tự cài đặt Iterator, đồng thời giúp phân biệt lỗi trạng thái với trường hợp Iterator hoàn toàn không hỗ trợ xóa.

## Hợp đồng của Iterator.remove()

Một Iterator tuần tự thường được dùng qua hai thao tác:

- **hasNext()** cho biết còn phần tử tiếp theo hay không. Lời gọi này không lấy phần tử và không thay đổi quyền xóa phần tử vừa lấy.
- **next()** trả về phần tử tiếp theo và cập nhật trạng thái của Iterator. Sau lời gọi thành công này, một Iterator có hỗ trợ xóa cho phép gọi **remove()** để xóa chính phần tử vừa trả về.

Theo hợp đồng của **java.util.Iterator**, **remove()** xóa phần tử cuối cùng được trả về bởi Iterator. Đây là thao tác tùy chọn và chỉ được gọi một lần cho mỗi lần gọi **next()**. Hai điều kiện quan trọng là:

1. Phải có ít nhất một lần gọi **next()** thành công kể từ khi Iterator được tạo hoặc kể từ lần **remove()** gần nhất.
2. Phần tử do lần **next()** gần nhất trả về chưa bị xóa bởi **remove()**.

Nếu Iterator hỗ trợ xóa nhưng một trong hai điều kiện trên không thỏa mãn, lời gọi **remove()** ném **IllegalStateException**. Sau khi xóa thành công, Iterator phải chuyển sang trạng thái không cho xóa lại phần tử đó. Một lần **next()** thành công tiếp theo sẽ thiết lập quyền xóa mới cho phần tử vừa nhận.

## Máy trạng thái của quyền xóa

Có thể hiểu quy tắc bằng hai trạng thái:

| Trạng thái hiện tại | Thao tác | Kết quả và trạng thái tiếp theo |
| --- | --- | --- |
| Chưa có phần tử hợp lệ vừa được trả về | **remove()** | Ném **IllegalStateException**; vẫn chưa có phần tử để xóa. |
| Chưa có phần tử hợp lệ vừa được trả về | **next()** thành công | Trả về phần tử; chuyển sang trạng thái được phép **remove()**. |
| Được phép **remove()** | **hasNext()** | Chỉ kiểm tra còn phần tử hay không; vẫn được phép xóa phần tử vừa nhận. |
| Được phép **remove()** | **next()** thành công | Trả về phần tử mới; quyền xóa gắn với phần tử mới nhất. |
| Được phép **remove()** | **remove()** thành công | Xóa phần tử vừa nhận; chuyển về trạng thái chưa được phép **remove()**. |
| Chưa được phép **remove()** sau khi đã xóa | **remove()** lần nữa | Ném **IllegalStateException**. |

Sơ đồ chuyển trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> ChuaDuocXoa
    ChuaDuocXoa --> DuocXoa: next() thành công
    DuocXoa --> DuocXoa: next() thành công / đổi phần tử mục tiêu
    DuocXoa --> ChuaDuocXoa: remove() thành công
    ChuaDuocXoa --> ChuaDuocXoa: remove() / IllegalStateException
    ChuaDuocXoa --> ChuaDuocXoa: hasNext()
    DuocXoa --> DuocXoa: hasNext()
~~~

Điểm dễ nhầm là **hasNext()** không làm mất quyền xóa. Ví dụ, sau khi gọi **next()**, Client có thể gọi **hasNext()** rồi gọi **remove()**; thao tác xóa vẫn nhắm đến phần tử mà **next()** vừa trả về. Ngược lại, nếu gọi **next()** thêm một lần nữa trước khi xóa, phần tử mục tiêu chuyển sang phần tử mới nhất.

## Những chuỗi thao tác hợp lệ và không hợp lệ

Giả sử Iterator hỗ trợ **remove()** và đang duyệt các phần tử **A**, **B**, **C**:

| Chuỗi lời gọi | Hợp lệ? | Giải thích |
| --- | --- | --- |
| **remove()** ngay sau khi tạo Iterator | Không | Chưa có lần **next()** thành công nào. |
| **next(); remove()** | Có | Xóa phần tử vừa được **next()** trả về. |
| **next(); hasNext(); remove()** | Có | **hasNext()** không thay đổi phần tử mục tiêu. |
| **next(); remove(); remove()** | Không ở lần **remove()** thứ hai | Phần tử vừa nhận đã bị xóa; chưa có **next()** mới. |
| **next(); next(); remove()** | Có | Xóa phần tử do lần **next()** thứ hai trả về; phần tử đầu không bị xóa. |
| **next(); remove(); next(); remove()** | Có | Mỗi lần **next()** thành công mở ra một quyền xóa mới. |

Ví dụ với Iterator của một danh sách:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

iterator.next();       // "An"
iterator.hasNext();    // true, không làm mất quyền remove()
iterator.remove();     // xóa "An"

iterator.next();       // "Binh"
iterator.remove();     // xóa "Binh"

// iterator.remove();  // IllegalStateException: chưa next() lần nữa
System.out.println(names); // [Chi]
~~~

Trong ví dụ, **remove()** thay đổi collection thông qua chính Iterator. Đây là cách xóa phần tử an toàn theo hợp đồng của Iterator trong khi duyệt. Nếu Client gọi trực tiếp **names.remove(...)** trong lúc một Iterator của **ArrayList** đang hoạt động, Iterator có thể phát hiện sửa đổi cấu trúc ngoài luồng và ném **ConcurrentModificationException** ở một thao tác duyệt tiếp theo.

## Phân biệt IllegalStateException với các ngoại lệ khác

Không phải mọi lỗi khi gọi **remove()** đều là **IllegalStateException**. Cần xác định chính xác hợp đồng nào bị vi phạm:

| Ngoại lệ | Nguyên nhân | Ví dụ |
| --- | --- | --- |
| **IllegalStateException** | Iterator có hỗ trợ xóa, nhưng trạng thái hiện tại không cho phép xóa: chưa gọi **next()** hoặc đã gọi **remove()** sau lần **next()** gần nhất. | **next(); remove(); remove()**. |
| **UnsupportedOperationException** | Iterator không hỗ trợ thao tác xóa. Đây là một thao tác tùy chọn trong giao diện **Iterator**. | Gọi **remove()** trên một Iterator lấy từ collection không cho phép sửa đổi. |
| **NoSuchElementException** | Client gọi **next()** khi không còn phần tử. | Duyệt hết collection rồi tiếp tục gọi **next()**. |
| **ConcurrentModificationException** | Iterator fail-fast phát hiện collection bị sửa đổi cấu trúc ngoài các thao tác được Iterator cho phép. | Gọi **list.add(...)** trong khi một Iterator của **ArrayList** đang được dùng. |

**IllegalStateException** và **UnsupportedOperationException** nói về hai vấn đề khác nhau. Ngoại lệ thứ nhất nói rằng **thời điểm gọi không hợp lệ** đối với trạng thái Iterator. Ngoại lệ thứ hai nói rằng **loại Iterator này không cung cấp thao tác xóa**. Nếu một Iterator không hỗ trợ xóa, Client phải tuân theo **UnsupportedOperationException**; không nên dựa vào việc kiểm tra trạng thái trước để suy đoán rằng lời gọi sẽ ném **IllegalStateException**.

Mặc định, phương thức **remove()** trong giao diện **Iterator** ném **UnsupportedOperationException**. Lớp triển khai chỉ cần ghi đè phương thức này khi muốn cung cấp khả năng xóa. Vì vậy, trước khi thiết kế Client phụ thuộc vào **remove()**, hãy kiểm tra hợp đồng của collection hoặc Iterator cụ thể mà Client nhận được.

## Cài đặt remove() đúng trạng thái

Khi tự cài đặt Iterator có hỗ trợ xóa, cần lưu lại vị trí của phần tử được trả về gần nhất. Một giá trị sentinel như **-1** có thể biểu thị rằng hiện không có phần tử nào đủ điều kiện để xóa. Sau khi xóa thành công, đặt lại sentinel để ngăn lần gọi tiếp theo xóa trùng.

Ví dụ dưới đây minh họa một collection đơn giản dùng **ArrayList** làm nơi lưu trữ. Iterator quản lý vị trí duyệt, vị trí phần tử cuối cùng được trả về và phát hiện sửa đổi cấu trúc bên ngoài. **remove()** cập nhật cả collection lẫn con trỏ để phần tử kế tiếp không bị bỏ qua.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class RemovableSequence<E> implements Iterable<E> {
    private final ArrayList<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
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
                    throw new IllegalStateException(
                        "Call next() once before remove()");
                }

                elements.remove(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;

                modCount++;
                expectedModCount = modCount;
            }
        };
    }

    @Override
    public String toString() {
        return elements.toString();
    }
}
~~~

Ba chi tiết trong phần cài đặt quyết định tính đúng đắn:

1. **Đánh dấu phần tử hợp lệ:** **next()** gán **lastReturned** bằng vị trí phần tử vừa trả về. Khi Iterator mới được tạo, giá trị là **-1**, do đó **remove()** trước **next()** sẽ thất bại.
2. **Kiểm tra và xóa một lần:** **remove()** kiểm tra **lastReturned**. Nếu giá trị không hợp lệ, nó ném **IllegalStateException**. Nếu hợp lệ, nó xóa phần tử và đặt **lastReturned** về **-1**, ngăn xóa lần thứ hai.
3. **Điều chỉnh con trỏ:** Khi một phần tử bị xóa khỏi **ArrayList**, các phần tử phía sau dịch sang trái một vị trí. Đặt **cursor = lastReturned** để lần **next()** kế tiếp đọc phần tử vừa dịch vào vị trí đó, không bỏ qua phần tử.

**modCount** và **expectedModCount** trong ví dụ chỉ minh họa chính sách fail-fast cho sửa đổi cấu trúc bên ngoài Iterator. Sau khi Iterator tự xóa phần tử, nó cập nhật cả hai giá trị để tiếp tục duyệt bình thường. Cơ chế phát hiện này không phải đồng bộ luồng và không bảo đảm an toàn khi nhiều luồng cùng truy cập.

## Kiểm tra hành vi bằng ví dụ

Đoạn chương trình sau kiểm tra hai trạng thái không hợp lệ và một chuỗi xóa hợp lệ:

~~~java
public final class IteratorRemoveDemo {
    private static void expectIllegalState(
            String description, Runnable operation) {
        try {
            operation.run();
            throw new AssertionError(
                "Expected IllegalStateException: " + description);
        } catch (IllegalStateException expected) {
            System.out.println(description + ": "
                + expected.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        RemovableSequence<String> sequence =
            new RemovableSequence<>();
        sequence.add("A");
        sequence.add("B");
        sequence.add("C");

        Iterator<String> iterator = sequence.iterator();

        expectIllegalState(
            "remove before next", iterator::remove);

        System.out.println(iterator.next()); // A
        iterator.hasNext();                  // không đổi quyền remove
        iterator.remove();                   // xóa A

        System.out.println(iterator.next()); // B
        iterator.remove();                   // xóa B

        expectIllegalState(
            "remove twice", iterator::remove);

        System.out.println(iterator.next()); // C
        System.out.println(sequence);        // [C]
    }
}
~~~

Kết quả dự kiến:

~~~text
remove before next: IllegalStateException
A
B
remove twice: IllegalStateException
C
[C]
~~~

Nếu bỏ lần gọi **next()** giữa hai lần **remove()**, Iterator không có phần tử mới để xóa nên phải từ chối lần xóa thứ hai. Khi gọi **next()** để nhận **C**, quyền xóa được cấp lại cho phần tử **C**.

## Lưu ý khi dùng Iterator trong Client

Khi Client cần xóa phần tử trong lúc duyệt, hãy giữ tham chiếu Iterator và gọi **iterator.remove()** sau khi đã nhận phần tử cần xóa. Vòng lặp for-each không cung cấp biến Iterator cho Client, vì vậy không thể gọi **remove()** trực tiếp trên Iterator ẩn bên trong vòng lặp.

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isBlank()) {
        iterator.remove();
    }
}
~~~

Không gọi **remove()** trước **next()**, không gọi lặp lại sau khi đã xóa phần tử hiện tại, và không sửa collection trực tiếp trong khi Iterator đang duyệt nếu hợp đồng của collection không cho phép. Với **ListIterator<E>**, quy tắc tương tự áp dụng cho phần tử cuối cùng được trả về bởi **next()** hoặc **previous()**; ngoài ra, thao tác **add()** cũng ảnh hưởng đến trạng thái cho phép **remove()** và **set()**.

Khi kiểm thử một Iterator tự cài đặt, tối thiểu hãy xác minh: **remove()** trước **next()** ném **IllegalStateException**; **next()** rồi **remove()** xóa đúng phần tử; gọi **remove()** hai lần liên tiếp bị từ chối; **next()** tiếp theo vẫn trả về đúng phần tử kế tiếp; và Iterator không hỗ trợ xóa ném **UnsupportedOperationException**. Những kiểm tra này xác nhận hợp đồng trạng thái và giúp Client sử dụng Iterator nhất quán.
