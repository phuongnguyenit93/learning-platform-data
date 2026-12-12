# Làm phẳng các iterator lồng nhau có tập hợp con rỗng

Khi một nguồn dữ liệu chứa nhiều tập hợp con, Client thường cần duyệt tất cả phần tử như thể chúng nằm trong một chuỗi duy nhất. Ví dụ, một lịch làm việc có nhiều ngày, mỗi ngày chứa danh sách công việc; một số ngày có thể không có công việc nào. Nếu mỗi tập hợp con có Iterator riêng, ta có thể xây dựng một Iterator bên ngoài để chọn tập hợp con hiện tại và một Iterator bên trong để duyệt các phần tử của tập hợp đó.

Chiến lược này gọi là **làm phẳng (flatten)**: duyệt lần lượt từng tập hợp con, bỏ qua các tập hợp con rỗng và trả về từng phần tử theo thứ tự ban đầu. Một Iterator làm phẳng tốt phải xử lý đúng nguồn rỗng, tập hợp con rỗng ở đầu/giữa/cuối, nhiều tập hợp con rỗng liên tiếp và trường hợp toàn bộ tập hợp con đều rỗng.

## Bài toán và kết quả mong muốn

Giả sử nguồn đầu vào có các nhóm sau:

~~~text
Nhóm 1: []
Nhóm 2: [A, B]
Nhóm 3: []
Nhóm 4: [C]
Nhóm 5: []

Kết quả duyệt phẳng: A, B, C
~~~

Client muốn sử dụng một giao thức duyệt duy nhất:

~~~java
for (String item : flattened) {
    System.out.println(item);
}
~~~

Client không cần tự viết vòng lặp lồng nhau, không cần kiểm tra nhóm nào rỗng và không cần biết phần tử đang đến từ nhóm nào. Iterator làm phẳng chịu trách nhiệm chuyển giữa các nhóm và chỉ trả về phần tử thực sự tồn tại.

Làm phẳng theo cách này **giữ nguyên thứ tự nhóm** và **giữ nguyên thứ tự phần tử trong từng nhóm**. Nó không sắp xếp, không loại bỏ phần tử trùng lặp và không thay đổi dữ liệu nguồn.

## Hai Iterator phối hợp với nhau

Thiết kế cần hai trạng thái duyệt:

- **Outer Iterator** duyệt các tập hợp con theo thứ tự.
- **Inner Iterator** duyệt phần tử của tập hợp con hiện tại.

Iterator làm phẳng giữ tham chiếu đến cả hai. Khi inner Iterator hiện tại còn phần tử, next() trả về phần tử đó. Khi inner Iterator hết phần tử, hasNext() chuyển sang nhóm tiếp theo và lấy Iterator mới. Nếu nhóm mới rỗng, nó tiếp tục chuyển nhóm cho đến khi tìm được phần tử hoặc outer Iterator cũng hết.

~~~text
Outer Iterator
     |
     v
 [nhóm 1] ---> [nhóm 2] ---> [nhóm 3] ---> [nhóm 4]
     |             |             |             |
     v             v             v             v
   []          [A, B]           []            [C]
                   |                           |
             Inner Iterator              Inner Iterator
                   |                           |
                   +---------- A, B -----------+---- C
~~~

Một trạng thái tối thiểu gồm:

| Trạng thái | Vai trò |
| --- | --- |
| Outer Iterator | Chọn tập hợp con kế tiếp. |
| Inner Iterator hiện tại | Trả về phần tử trong tập hợp con đang duyệt. |
| Inner Iterator rỗng ban đầu | Biểu thị rằng chưa chọn nhóm nào hoặc nhóm trước đã hết. |

Không cần lưu toàn bộ phần tử đã làm phẳng vào một List mới. Iterator có thể làm việc theo kiểu lazy: chỉ lấy nhóm tiếp theo khi Client gọi hasNext() hoặc next() và nhóm hiện tại không còn phần tử. Nhờ đó, bộ nhớ phụ gần như hằng số, không tính bộ nhớ mà các Iterator của nguồn tự sử dụng.

## Quy tắc chuyển qua tập hợp con rỗng

Phương thức hasNext() phải tìm được phần tử kế tiếp trước khi trả về true. Có thể mô tả thuật toán như sau:

1. Nếu inner Iterator hiện tại còn phần tử, trả về true.
2. Nếu inner Iterator đã hết, kiểm tra outer Iterator.
3. Nếu outer Iterator còn nhóm, lấy nhóm tiếp theo và tạo inner Iterator cho nhóm đó.
4. Nếu inner Iterator mới vẫn rỗng, quay lại bước 2.
5. Nếu outer Iterator hết và inner Iterator hiện tại cũng hết, trả về false.

Sơ đồ:

~~~mermaid
flowchart TD
    A[hasNext được gọi] --> B{Inner còn phần tử?}
    B -->|Có| C[Trả về true]
    B -->|Không| D{Outer còn nhóm?}
    D -->|Có| E[Lấy nhóm kế tiếp và tạo Inner]
    E --> B
    D -->|Không| F[Trả về false]
~~~

Điểm quan trọng là thuật toán phải dùng vòng lặp để bỏ qua nhiều nhóm rỗng liên tiếp. Nếu chỉ chuyển sang đúng một nhóm trong mỗi lần gọi hasNext(), Client sẽ phải gọi hasNext() nhiều lần để đi qua các nhóm rỗng, khiến hợp đồng trở nên khó dùng và dễ gây lỗi.

## Cài đặt FlatteningIterable

Ví dụ sau tạo một Iterable làm phẳng từ một nguồn Iterable chứa nhiều Iterable con. Lớp không lưu kết quả trung gian và không cần biết các nhóm được lưu bằng ArrayList, LinkedList hay một cấu trúc tùy chỉnh.

~~~java
import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class FlatteningIterable<E> implements Iterable<E> {
    private final Iterable<? extends Iterable<? extends E>> groups;

    public FlatteningIterable(
            Iterable<? extends Iterable<? extends E>> groups) {
        this.groups = Objects.requireNonNull(groups, "groups");
    }

    @Override
    public Iterator<E> iterator() {
        Iterator<? extends Iterable<? extends E>> outer =
            Objects.requireNonNull(groups.iterator(), "groups.iterator()");

        return new Iterator<E>() {
            private Iterator<? extends E> current =
                Collections.<E>emptyList().iterator();

            @Override
            public boolean hasNext() {
                while (!current.hasNext() && outer.hasNext()) {
                    Iterable<? extends E> group =
                        Objects.requireNonNull(outer.next(), "group");
                    current = Objects.requireNonNull(
                        group.iterator(), "group.iterator()");
                }
                return current.hasNext();
            }

            @Override
            public E next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return current.next();
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException(
                    "Removal is not supported by the flattened iterator");
            }
        };
    }
}
~~~

Các quyết định chính trong cài đặt:

1. **Khởi tạo inner Iterator rỗng:** trước khi chọn nhóm đầu tiên, không có phần tử nào sẵn sàng. Dùng Iterator của một List rỗng giúp tránh giá trị null cho trạng thái inner.
2. **Chuyển nhóm bằng while:** vòng lặp tiếp tục lấy nhóm cho đến khi inner có phần tử hoặc outer hết. Nhóm rỗng không làm Client phải xử lý thêm trường hợp đặc biệt.
3. **Kiểm tra null rõ ràng:** nguồn groups, Iterator bên ngoài, nhóm con và Iterator của nhóm con phải tồn tại. Một nhóm rỗng là hợp lệ; một tham chiếu nhóm null là dữ liệu đầu vào không hợp lệ và được báo bằng NullPointerException.
4. **next() gọi hasNext():** nếu không còn phần tử ở bất kỳ nhóm nào, next() ném NoSuchElementException theo hợp đồng Iterator.
5. **Không hỗ trợ remove():** ví dụ chủ động từ chối xóa để tránh tạo ra một hợp đồng xóa mơ hồ giữa nhiều nhóm. Nếu cần hỗ trợ, phải thiết kế và kiểm thử riêng trạng thái của Iterator con đã trả về phần tử gần nhất.

## Sử dụng với các nhóm rỗng ở nhiều vị trí

Ví dụ tạo nguồn có nhóm rỗng ở đầu, giữa và cuối:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class FlatteningDemo {
    public static void main(String[] args) {
        List<List<String>> groups = Arrays.asList(
            Collections.<String>emptyList(),
            Arrays.asList("A", "B"),
            Collections.<String>emptyList(),
            Arrays.asList("C"),
            Collections.<String>emptyList()
        );

        Iterable<String> flattened =
            new FlatteningIterable<>(groups);

        for (String item : flattened) {
            System.out.println(item);
        }
    }
}
~~~

Kết quả:

~~~text
A
B
C
~~~

Các nhóm rỗng bị bỏ qua tự động. Thứ tự phần tử trong mỗi nhóm và thứ tự các nhóm được giữ nguyên.

## Vì sao hasNext() phải bỏ qua mọi nhóm rỗng?

Hợp đồng của Iterator cho phép Client gọi hasNext() để biết liệu next() có thể trả về phần tử hay không. Một lời gọi hasNext() nên đủ để chuẩn bị trạng thái cần thiết cho lần next() kế tiếp. Ví dụ:

~~~java
Iterator<String> iterator =
    new FlatteningIterable<>(groups).iterator();

boolean firstCheck = iterator.hasNext();
boolean secondCheck = iterator.hasNext();

System.out.println(firstCheck);  // true
System.out.println(secondCheck); // true
System.out.println(iterator.next()); // A
~~~

Hai lần hasNext() liên tiếp đều trả về true và không tiêu thụ phần tử A. Iterator có thể đã tiến outer Iterator qua một hoặc nhiều nhóm rỗng để tìm thấy A, nhưng inner Iterator vẫn chưa trả về A. Đây là hành vi chuẩn bị trạng thái, không phải lấy phần tử.

Một cài đặt sai thường gặp là tăng inner cursor trong hasNext(), hoặc chỉ kiểm tra nhóm hiện tại mà không bỏ qua nhóm rỗng:

~~~java
// Ý tưởng sai: chỉ chuyển đúng một nhóm rồi trả về ngay.
if (!current.hasNext() && outer.hasNext()) {
    current = outer.next().iterator();
}
return current.hasNext();
~~~

Nếu outer chứa ba nhóm rỗng liên tiếp, hasNext() đầu tiên có thể trả về false dù phía sau vẫn còn nhóm có phần tử. Client sẽ tưởng toàn bộ lượt duyệt đã kết thúc. Dùng while thay cho if khắc phục lỗi này.

## Xử lý nguồn ngoài rỗng và mọi nhóm đều rỗng

Hai tình huống cần được phân biệt:

- **Outer rỗng:** không có nhóm con nào. Inner bắt đầu rỗng, outer cũng hết, nên hasNext() trả về false ngay.
- **Outer có nhóm nhưng mọi nhóm đều rỗng:** hasNext() lần lượt tạo Iterator cho từng nhóm, bỏ qua chúng và cuối cùng trả về false.

Ví dụ:

~~~java
List<List<String>> noGroups = Collections.emptyList();
List<List<String>> onlyEmptyGroups = Arrays.asList(
    Collections.<String>emptyList(),
    Collections.<String>emptyList(),
    Collections.<String>emptyList()
);

Iterator<String> first =
    new FlatteningIterable<>(noGroups).iterator();
Iterator<String> second =
    new FlatteningIterable<>(onlyEmptyGroups).iterator();

System.out.println(first.hasNext());  // false
System.out.println(second.hasNext()); // false
~~~

Trong cả hai trường hợp, gọi next() phải ném NoSuchElementException. Client không cần biết vì sao không còn phần tử: không có nhóm, hoặc tất cả nhóm đều rỗng.

Nếu nguồn bên ngoài có vô hạn nhóm rỗng trước nhóm chứa phần tử, hasNext() phải đi qua vô hạn nhóm và không thể trả về. Đây là đặc tính của nguồn vô hạn, không phải lỗi có thể giải quyết bằng một giới hạn tùy ý mà không làm thay đổi ngữ nghĩa. Khi làm việc với nguồn lazy hoặc vô hạn, cần xác định giới hạn duyệt hoặc điều kiện dừng ở tầng Client.

## Thứ tự và độ phức tạp

Giả sử có k nhóm và tổng cộng n phần tử. Thuật toán chỉ tiến outer Iterator qua mỗi nhóm một lần và mỗi inner Iterator trả về mỗi phần tử một lần:

- Tổng số lần lấy nhóm là O(k).
- Tổng số lần trả về phần tử là O(n).
- Tổng thời gian duyệt là O(k + n), nếu các thao tác hasNext() và next() của Iterator con có chi phí O(1).
- Bộ nhớ phụ của Iterator làm phẳng là O(1), ngoài trạng thái mà các Iterator nguồn sử dụng.

Nếu nhiều nhóm rỗng liên tiếp, một lần gọi hasNext() có thể phải duyệt qua nhiều nhóm trước khi trả về. Chi phí đó vẫn được tính vào tổng O(k + n), nhưng độ trễ của riêng một lần gọi có thể cao nếu có rất nhiều nhóm rỗng.

Thuật toán giữ thứ tự:

~~~text
Nhóm 1: [A, B]
Nhóm 2: []
Nhóm 3: [C, D]

Kết quả: A, B, C, D
~~~

Không có phép sắp xếp hoặc gộp theo giá trị. Nếu cần trộn các nhóm theo thứ tự ưu tiên, chẳng hạn hợp nhất nhiều luồng đã sắp xếp, đó là một thuật toán khác (ví dụ dùng PriorityQueue), không phải flatten đơn giản.

## Chính sách null và tập hợp con

Một nhóm rỗng là đầu vào hợp lệ. Một nhóm null không phải nhóm rỗng: nó không có Iterator để duyệt. Cài đặt ở trên từ chối nhóm null bằng NullPointerException để lỗi dữ liệu được phát hiện ngay khi Iterator chuyển đến nhóm đó.

Phần tử null bên trong một nhóm được phép nếu Iterator con cho phép. hasNext() dựa vào trạng thái của Iterator con chứ không dựa vào giá trị phần tử, nên next() vẫn có thể trả về null hợp lệ. Client không được dùng null để suy luận rằng đã hết phần tử; hãy dùng hasNext().

Nếu nghiệp vụ muốn bỏ qua nhóm null thay vì từ chối, cần thay đổi chính sách rõ ràng:

~~~java
Iterable<? extends E> group = outer.next();
if (group == null) {
    continue; // Chỉ khi hợp đồng cho phép null nghĩa là nhóm vắng mặt.
}
current = group.iterator();
~~~

Không nên âm thầm bỏ qua null nếu null biểu thị lỗi dữ liệu. Hãy chọn một chính sách và ghi rõ trong hợp đồng của Iterable làm phẳng.

## Có nên hỗ trợ Iterator.remove()?

Iterator làm phẳng ở ví dụ không hỗ trợ remove(). Đây là lựa chọn an toàn cho một chiến lược chỉ kết hợp các lượt duyệt. Nếu muốn xóa phần tử vừa trả về, có thể lưu Iterator con đã trả về phần tử gần nhất và chuyển tiếp remove() đến Iterator đó.

Một triển khai có hỗ trợ xóa cần theo dõi ít nhất:

- **lastReturnedIterator:** Iterator con đã trả về phần tử gần nhất.
- **canRemove:** trạng thái cho biết phần tử đó chưa bị xóa và chưa có thao tác next() mới làm thay đổi mục tiêu xóa.

Sau khi next() thành công, lưu Iterator con hiện tại vào lastReturnedIterator và cho phép remove(). Khi remove() thành công, gọi remove() trên Iterator con đó và đặt canRemove về false. Gọi remove() trước next() hoặc gọi hai lần liên tiếp phải ném IllegalStateException. Nếu Iterator con không hỗ trợ remove(), ngoại lệ UnsupportedOperationException của nó được truyền lên.

Điều cần tránh là luôn gọi remove() trên inner Iterator hiện tại. Giữa lúc trả về phần tử và lúc Client gọi remove(), Client có thể đã gọi hasNext(), khiến Iterator làm phẳng chuyển qua một nhóm mới. Iterator con hiện tại khi đó có thể không còn là Iterator đã trả về phần tử cần xóa. Lưu lastReturnedIterator giúp giữ đúng mục tiêu xóa.

Nếu các nhóm con có thể là view dùng chung hoặc có chính sách sửa đổi riêng, thao tác xóa còn có thể ảnh hưởng đến collection nền. Vì thế chỉ hỗ trợ remove() khi hợp đồng của nguồn và các Iterator con đã được xác định rõ.

## Nguồn thay đổi trong khi đang làm phẳng

Iterator làm phẳng không tự tạo ra một chính sách nhất quán mới cho các nguồn con. Nó kế thừa hành vi của outer Iterator và từng inner Iterator:

- Nếu nguồn ngoài là ArrayList và bị sửa đổi cấu trúc ngoài Iterator, outer Iterator có thể fail-fast theo best-effort.
- Nếu nhóm con hiện tại là ArrayList và bị sửa đổi cấu trúc bên ngoài inner Iterator, inner Iterator có thể phát hiện và ném ConcurrentModificationException.
- Nếu nhóm con dùng CopyOnWriteArrayList, inner Iterator duyệt snapshot của nhóm đó tại thời điểm được tạo.
- Nếu nguồn ngoài hoặc nhóm con là collection đồng thời, cách quan sát cập nhật tuân theo hợp đồng của collection cụ thể.

Vì inner Iterator thường chỉ được tạo khi cần chuyển sang nhóm, snapshot của từng nhóm có thể được tạo ở những thời điểm khác nhau. Nếu nghiệp vụ yêu cầu một ảnh chụp nhất quán của toàn bộ cấu trúc lồng nhau tại cùng một thời điểm, hãy tạo snapshot của cả nguồn ngoài và các nhóm con dưới một giao thức đồng bộ phù hợp trước khi tạo FlatteningIterable.

Không chia sẻ cùng một Iterator làm phẳng giữa nhiều luồng nếu chưa đồng bộ toàn bộ trạng thái outer, inner và thao tác chuyển nhóm. Cách đơn giản hơn thường là tạo một Iterator làm phẳng riêng cho mỗi luồng trên dữ liệu đã được công bố an toàn hoặc snapshot.

## Kiểm thử các trường hợp biên

Các kiểm thử nên tập trung vào thứ tự phần tử, khả năng bỏ qua nhóm rỗng và hợp đồng của Iterator:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class FlatteningIterableTest {
    @Test
    void skipsEmptyGroupsAndPreservesOrder() {
        List<List<String>> groups = Arrays.asList(
            Collections.<String>emptyList(),
            Arrays.asList("A", "B"),
            Collections.<String>emptyList(),
            Collections.singletonList("C"),
            Collections.<String>emptyList()
        );

        List<String> actual = new ArrayList<>();
        for (String value : new FlatteningIterable<>(groups)) {
            actual.add(value);
        }

        assertEquals(Arrays.asList("A", "B", "C"), actual);
    }

    @Test
    void emptyOuterAndAllEmptyGroupsHaveNoElements() {
        List<List<String>> emptyOuter = Collections.emptyList();
        List<List<String>> allEmpty = Arrays.asList(
            Collections.<String>emptyList(),
            Collections.<String>emptyList()
        );

        assertFalse(new FlatteningIterable<>(emptyOuter)
            .iterator().hasNext());
        assertFalse(new FlatteningIterable<>(allEmpty)
            .iterator().hasNext());
    }

    @Test
    void repeatedHasNextDoesNotConsumeNextElement() {
        List<List<String>> groups = Arrays.asList(
            Collections.<String>emptyList(),
            Collections.singletonList("A")
        );
        Iterator<String> iterator =
            new FlatteningIterable<>(groups).iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
    }

    @Test
    void nextAfterEndThrowsNoSuchElementException() {
        List<List<String>> groups = Collections.singletonList(
            Collections.<String>emptyList());
        Iterator<String> iterator =
            new FlatteningIterable<>(groups).iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        List<List<String>> groups = Collections.singletonList(
            Collections.singletonList("A"));
        Iterator<String> iterator =
            new FlatteningIterable<>(groups).iterator();

        iterator.next();
        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove);
    }
}
~~~

Bộ kiểm thử cần bao phủ:

| Trường hợp | Kết quả cần xác minh |
| --- | --- |
| Outer rỗng | hasNext() trả về false. |
| Một nhóm rỗng | Không trả về phần tử giả hoặc null thay cho nhóm rỗng. |
| Nhóm rỗng ở đầu | Iterator tìm được phần tử ở nhóm tiếp theo. |
| Nhóm rỗng ở giữa | Iterator tiếp tục đúng thứ tự sau nhóm trước. |
| Nhóm rỗng ở cuối | Sau phần tử cuối, hasNext() trả về false. |
| Nhiều nhóm rỗng liên tiếp | Một lần hasNext() tiếp tục tìm cho đến khi gặp phần tử hoặc hết nguồn. |
| Tất cả nhóm đều rỗng | hasNext() trả về false và next() ném NoSuchElementException. |
| Gọi hasNext() nhiều lần | Không tiêu thụ phần tử. |
| Gọi next() sau khi hết | Ném NoSuchElementException. |
| Nhóm null | Ném NullPointerException theo chính sách đã chọn. |
| Phần tử null | Có thể được trả về nếu Iterator con cho phép; không dùng null làm dấu kết thúc. |
| Hai lượt duyệt | Mỗi lần gọi iterator() có trạng thái riêng nếu nguồn ngoài và các nhóm hỗ trợ lượt duyệt độc lập. |

## Mở rộng cho nhiều tầng lồng nhau

Ví dụ trên làm phẳng hai tầng: một nguồn ngoài chứa các nhóm, mỗi nhóm chứa phần tử. Nếu dữ liệu có độ sâu lồng nhau không cố định, chẳng hạn thư mục chứa thư mục con, có thể dùng một ngăn xếp Iterator:

1. Đẩy Iterator gốc vào stack.
2. Xem Iterator ở đỉnh stack.
3. Nếu Iterator đó hết, lấy nó ra khỏi stack.
4. Nếu phần tử tiếp theo là một nhánh có thể duyệt, lấy Iterator của nhánh và đẩy vào stack.
5. Nếu phần tử tiếp theo là giá trị lá, giữ nó làm phần tử sẵn sàng cho next().

Cách này thường được gọi là duyệt sâu trước (depth-first traversal). Cần một quy tắc để phân biệt nút lá với nút chứa nhánh, và cần xử lý chu trình nếu cấu trúc có thể tham chiếu vòng. Đây là bài toán tổng quát hơn làm phẳng các nhóm một tầng; không nên dùng cùng một thuật toán hai Iterator nếu dữ liệu có độ sâu tùy ý.

## Checklist thiết kế Iterator làm phẳng

- Xác định rõ nguồn ngoài và kiểu của mỗi tập hợp con.
- Dùng một outer Iterator và một inner Iterator hiện tại.
- Dùng vòng lặp để bỏ qua mọi nhóm rỗng liên tiếp.
- Để hasNext() chuẩn bị nhóm kế tiếp nhưng không tiêu thụ phần tử của inner Iterator.
- Để next() gọi hasNext() và ném NoSuchElementException khi toàn bộ nguồn đã hết.
- Giữ nguyên thứ tự nhóm và thứ tự phần tử trong từng nhóm.
- Xác định chính sách cho nhóm null và phần tử null.
- Quyết định rõ remove() được hỗ trợ hay chủ động ném UnsupportedOperationException.
- Không giả định Iterator làm phẳng tự an toàn đa luồng hoặc tạo snapshot nhất quán.
- Kiểm thử outer rỗng, tất cả nhóm rỗng, nhóm rỗng ở mọi vị trí và gọi hasNext() lặp lại.

Làm phẳng các Iterator lồng nhau giúp Client nhìn thấy một chuỗi phần tử tuần tự dù dữ liệu được chia thành nhiều tập hợp con. Khi outer và inner Iterator được phối hợp đúng, nhóm rỗng được bỏ qua tự động, thứ tự dữ liệu được giữ nguyên và Client chỉ cần dùng giao thức Iterable/Iterator quen thuộc.
