# Quy định hành vi khi tập hợp thay đổi trong thời gian duyệt

Khi thiết kế một collection tùy chỉnh có hỗ trợ Iterator, cần xác định điều gì xảy ra nếu dữ liệu thay đổi trong lúc một iterator đang hoạt động. Một phần tử được thêm, xóa hoặc thay thế có thể làm thay đổi vị trí cursor, khiến iterator bỏ sót phần tử, trả lại phần tử hai lần hoặc đọc một trạng thái không nhất quán.

Java Collections Framework sử dụng nhiều chính sách khác nhau. Một số iterator có tính **fail-fast** và có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc ngoài iterator. Một số iterator duyệt trên **snapshot** được chụp tại thời điểm tạo. Collection đồng thời như `ConcurrentHashMap` có iterator **weakly consistent**, cho phép duyệt trong lúc cập nhật diễn ra theo hợp đồng riêng. Không có một chính sách đúng cho mọi collection; lớp tùy chỉnh phải chọn và công bố chính sách phù hợp với mục đích sử dụng.

## 1. Vì sao thay đổi collection ảnh hưởng đến iterator?

Iterator thường giữ trạng thái để biết phần tử tiếp theo cần trả về. Với danh sách dựa trên mảng, trạng thái có thể là một chỉ số `cursor`. Với danh sách liên kết, nó có thể là tham chiếu tới nút tiếp theo. Với cây, nó có thể là một stack các nút đang chờ duyệt.

Giả sử danh sách ban đầu có ba phần tử:

```text
Chỉ số:     0       1       2
Phần tử:   "An"   "Binh"  "Chi"
                         ^
                      cursor = 2
```

Nếu client xóa phần tử ở chỉ số `0` mà iterator không biết, phần tử ở chỉ số `2` dịch chuyển về chỉ số `1`. Iterator vẫn giữ `cursor = 2`, nên có thể bỏ qua phần tử cuối. Nếu thêm phần tử trước vị trí cursor, iterator có thể đọc lại một phần tử đã đi qua. Với cấu trúc phức tạp hơn, thay đổi còn có thể làm mất liên kết tới nút tiếp theo hoặc làm thứ tự duyệt không còn xác định.

Vì vậy, hợp đồng iterator cần nói rõ:

- Iterator có nhìn thấy phần tử được thêm sau khi nó được tạo không?
- Phần tử bị xóa trước khi iterator đọc tới sẽ được bỏ qua, gây lỗi hay vẫn xuất hiện từ snapshot?
- Nếu giá trị của một phần tử được thay thế nhưng kích thước collection không đổi, iterator có nhìn thấy giá trị mới không?
- Thay đổi qua chính iterator có được hỗ trợ không?
- Nếu nhiều luồng cùng đọc và ghi, cần khóa, snapshot hay chính sách nhất quán yếu?

## 2. Thay đổi cấu trúc và thay đổi nội dung

Khi thiết kế collection dựa trên danh sách, nên phân biệt hai loại thay đổi.

**Thay đổi cấu trúc (structural modification)** làm thay đổi số phần tử hoặc tổ chức cấu trúc theo cách ảnh hưởng tới việc duyệt. Ví dụ thường gặp là thêm hoặc xóa phần tử. Một số collection cũng xem những thao tác khác là thay đổi cấu trúc tùy theo cách cài đặt.

**Thay đổi nội dung không làm thay đổi cấu trúc** chỉ thay giá trị tại vị trí đã có, chẳng hạn `List.set(index, value)`. Iterator dựa trên chỉ số vẫn có thể tiếp tục ở vị trí kế tiếp. Nó có thể nhìn thấy giá trị mới nếu phần tử chưa được đọc, tùy hợp đồng của collection.

Trong Java, `ArrayList` dùng cơ chế fail-fast dựa trên bộ đếm thay đổi cấu trúc. Việc thay thế giá trị tại một vị trí bằng `set()` không được xem là thay đổi cấu trúc, trong khi `add()` và `remove()` làm thay đổi kích thước và tăng bộ đếm này. Đây là một ví dụ hữu ích để thiết kế hợp đồng cho collection tùy chỉnh.

## 3. Chính sách fail-fast

Với chính sách fail-fast, iterator ghi lại phiên bản cấu trúc của collection khi được tạo. Trước các thao tác duyệt, iterator so sánh phiên bản đã ghi với phiên bản hiện tại. Nếu chúng khác nhau, iterator ném `ConcurrentModificationException`.

```text
Collection                         Iterator
----------                         --------
modCount = 4  ------------------->  expectedModCount = 4

collection.add(element)
modCount = 5

iterator.next()
5 != 4  ------------------------->  ConcurrentModificationException
```

Lợi ích của fail-fast là phát hiện sớm một cách sử dụng dễ dẫn tới kết quả sai. Thay vì âm thầm bỏ sót hoặc lặp phần tử, chương trình báo rằng collection đã bị thay đổi ngoài cơ chế mà iterator cho phép.

Tuy nhiên, `ConcurrentModificationException` không phải cơ chế đồng bộ. Fail-fast chỉ là nỗ lực phát hiện lỗi tốt nhất (best-effort), không phải bảo đảm rằng mọi thay đổi đồng thời đều được phát hiện. Một chương trình không được dựa vào việc ngoại lệ chắc chắn xuất hiện để bảo đảm tính đúng đắn hoặc an toàn luồng.

### Tự cài đặt collection fail-fast

Ví dụ `Playlist<E>` dưới đây lưu phần tử trong `ArrayList`. Lớp tăng `modCount` khi thêm hoặc xóa phần tử. Iterator ghi lại `expectedModCount` và kiểm tra phiên bản trước khi duyệt.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Playlist<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();
    private int modCount;

    public int size() {
        return items.size();
    }

    public void add(E element) {
        items.add(element);
        modCount++;
    }

    public E set(int index, E element) {
        // Thay giá trị tại chỗ, không thay đổi cấu trúc.
        return items.set(index, element);
    }

    public E removeAt(int index) {
        E removed = items.remove(index);
        modCount++;
        return removed;
    }

    @Override
    public Iterator<E> iterator() {
        return new PlaylistIterator();
    }

    private final class PlaylistIterator implements Iterator<E> {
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
                throw new NoSuchElementException();
            }
            lastReturned = cursor;
            return items.get(cursor++);
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned < 0) {
                throw new IllegalStateException();
            }

            Playlist.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;
            expectedModCount = modCount;
        }
    }
}
```

Iterator có thể xóa phần tử vừa trả về bằng `remove()`. Sau khi xóa, nó đưa `cursor` về vị trí vừa bị xóa vì phần tử tiếp theo đã dịch chuyển vào vị trí đó. Đồng thời, nó cập nhật `expectedModCount` để tiếp tục duyệt bình thường. Nếu client gọi `Playlist.removeAt()` trực tiếp trong lúc iterator đang hoạt động, phiên bản thay đổi mà iterator không cập nhật; thao tác duyệt tiếp theo sẽ phát hiện sai khác.

### Dùng sai cách: sửa collection trực tiếp trong vòng lặp

```java
Playlist<String> playlist = new Playlist<>();
playlist.add("An");
playlist.add("Binh");
playlist.add("Chi");

for (String name : playlist) {
    if (name.equals("Binh")) {
        playlist.removeAt(1); // Thay đổi ngoài iterator
    }
}
```

Vòng lặp `for-each` sử dụng iterator ở bên dưới. Khi `removeAt()` tăng `modCount`, iterator hiện tại vẫn giữ `expectedModCount` cũ. Ở lần kiểm tra tiếp theo, iterator ném `ConcurrentModificationException`.

### Cách đúng: xóa qua iterator

```java
Iterator<String> iterator = playlist.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Binh")) {
        iterator.remove();
    }
}
```

Thao tác `remove()` đi qua iterator nên iterator có thể cập nhật cursor và phiên bản mong đợi. Cách này chỉ hợp lệ nếu iterator công bố hỗ trợ xóa. Nếu collection chỉ đọc, `remove()` phải từ chối thao tác theo hợp đồng, thường bằng `UnsupportedOperationException`.

## 4. Chính sách snapshot

Một iterator snapshot duyệt trên bản chụp dữ liệu được tạo tại thời điểm bắt đầu. Thay đổi sau đó trên collection gốc không làm thay đổi các phần tử mà iterator snapshot nhìn thấy.

```java
public Iterator<E> snapshotIterator() {
    List<E> snapshot = new ArrayList<>(items);
    return java.util.Collections.unmodifiableList(snapshot).iterator();
}
```

Khi gọi `snapshotIterator()`, collection sao chép các tham chiếu phần tử sang một danh sách mới. Iterator đọc bản sao đó, vì vậy `add()` hoặc `removeAt()` trên collection gốc không làm thay đổi lượt duyệt đã bắt đầu. Iterator của view không sửa được cũng từ chối `remove()`.

Snapshot hữu ích khi:

- Client cần duyệt ổn định trong khi collection gốc tiếp tục được cập nhật.
- Lượt duyệt thường dài hoặc có callback có thể kích hoạt thay đổi dữ liệu.
- Cần tránh việc iterator quan sát trạng thái nửa cũ nửa mới.

Chi phí là tạo bản sao, thường cần thời gian và bộ nhớ `O(n)` cho `n` phần tử. Đây thường là bản sao nông (shallow copy): cấu trúc danh sách được sao chép, nhưng các object bên trong vẫn là cùng tham chiếu. Nếu một object bị thay đổi thuộc tính sau khi snapshot được tạo, iterator có thể nhìn thấy trạng thái mới của object đó. Muốn snapshot sâu cần sao chép chính các object theo chính sách riêng.

Việc tạo snapshot cũng phải đọc nguồn một cách an toàn. Nếu collection nguồn có thể bị thay đổi đồng thời, hãy tạo bản sao dưới cùng khóa mà các bên ghi sử dụng, hoặc lấy snapshot từ một nguồn có hợp đồng đồng thời phù hợp. Sao chép một `ArrayList` thông thường trong khi luồng khác đang sửa nó không tự tạo ra một snapshot nhất quán.

`CopyOnWriteArrayList` trong Java dùng ý tưởng copy-on-write. Iterator của nó duyệt snapshot tại thời điểm iterator được tạo và không hỗ trợ sửa collection qua `Iterator.remove()`. Cách này phù hợp khi số lượt đọc nhiều hơn số lần ghi, bởi mỗi lần ghi có thể phải sao chép mảng.

## 5. Chính sách weakly consistent

Một số collection đồng thời cung cấp iterator weakly consistent. Iterator không nhất thiết đại diện cho một snapshot cố định, nhưng cho phép collection tiếp tục thay đổi trong khi duyệt mà không dùng cơ chế fail-fast thông thường.

Ví dụ, iterator của `ConcurrentHashMap`:

- Không ném `ConcurrentModificationException` chỉ vì map bị thay đổi đồng thời.
- Có thể phản ánh một số cập nhật xảy ra sau khi iterator được tạo.
- Không bảo đảm nhìn thấy tất cả cập nhật phát sinh trong lúc duyệt.
- Không nhất thiết biểu diễn trạng thái map tại một thời điểm duy nhất.

```java
ConcurrentHashMap<String, Integer> scores = new ConcurrentHashMap<>();
scores.put("An", 8);
scores.put("Binh", 9);

Iterator<String> iterator = scores.keySet().iterator();
scores.put("Chi", 10);

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Ví dụ không nên giả định `"Chi"` chắc chắn xuất hiện trong lượt duyệt đã bắt đầu. Việc iterator nhìn thấy cập nhật nào phụ thuộc hợp đồng weakly consistent của collection. Nếu nghiệp vụ yêu cầu kết quả chính xác tại một thời điểm, hãy dùng snapshot hoặc cơ chế đồng bộ thích hợp.

## 6. Duyệt collection được đồng bộ hóa

Một wrapper đồng bộ như `Collections.synchronizedList` đồng bộ hóa các thao tác riêng lẻ. Tuy nhiên, iterator của nó vẫn cần được bảo vệ trong suốt quá trình duyệt. Chỉ đồng bộ từng lần gọi `next()` hoặc `hasNext()` không đảm bảo toàn bộ lượt duyệt nhìn thấy một trạng thái nhất quán.

```java
List<String> names = Collections.synchronizedList(new ArrayList<>());
names.add("An");
names.add("Binh");

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

Mọi đoạn mã đọc hoặc ghi cần tuân thủ cùng khóa `names` trong thời gian cần bảo đảm nhất quán. Nếu một luồng cập nhật mà không lấy khóa đó, việc đồng bộ vòng lặp không thể bảo vệ collection khỏi thay đổi ngoài dự kiến. Khóa trong suốt lượt duyệt có thể làm luồng ghi phải chờ lâu; hãy cân nhắc snapshot nếu không muốn giữ khóa khi xử lý phần tử.

Không được nhầm synchronized với snapshot. Synchronized bảo vệ các thao tác bằng khóa chung khi mọi bên tuân thủ khóa đó. Snapshot tạo một cấu trúc dữ liệu riêng để lượt duyệt không phụ thuộc thay đổi cấu trúc nguồn sau thời điểm chụp.

## 7. Chọn chính sách nào cho collection tùy chỉnh?

| Chính sách | Hành vi khi collection thay đổi | Ưu điểm | Chi phí hoặc giới hạn | Phù hợp khi |
| --- | --- | --- | --- | --- |
| Fail-fast | Phát hiện một số thay đổi cấu trúc ngoài iterator và ném `ConcurrentModificationException` | Dễ phát hiện lỗi sử dụng; không cần sao chép toàn bộ dữ liệu | Best-effort, không bảo đảm an toàn luồng | Collection thông thường, chủ yếu dùng trong một luồng |
| Snapshot | Iterator tiếp tục đọc dữ liệu đã chụp | Lượt duyệt ổn định, không phụ thuộc thay đổi cấu trúc nguồn | Tốn bộ nhớ và thời gian sao chép | Đọc nhiều, ghi ít hoặc cần kết quả ổn định |
| Weakly consistent | Cho phép duyệt trong lúc cập nhật; có thể thấy một phần thay đổi | Hữu ích cho collection đồng thời, không cần khóa toàn lượt duyệt | Không có snapshot nhất quán tại một thời điểm | Chấp nhận quan sát dữ liệu thay đổi theo hợp đồng |
| Đồng bộ hóa toàn lượt duyệt | Giữ khóa trong khi duyệt và cập nhật | Có thể bảo đảm trạng thái nhất quán nếu mọi bên dùng cùng khóa | Chặn writer và có nguy cơ giảm thông lượng | Lượt duyệt cần trạng thái nhất quán và có thể giữ khóa |

Hãy chọn dựa trên ngữ nghĩa nghiệp vụ. Ví dụ, danh sách bài hát trong một màn hình có thể chấp nhận snapshot để UI hiển thị ổn định. Một cấu trúc quản lý phiên làm việc đồng thời có thể cần collection đồng thời. Một collection nội bộ trong thuật toán đơn luồng thường chỉ cần fail-fast để phát hiện lỗi lập trình.

## 8. Kiểm thử hành vi khi thay đổi trong lúc duyệt

Kiểm thử phải xác nhận hợp đồng được chọn, không chỉ xác nhận các phần tử trong trạng thái bình thường. Với `Playlist<E>` ở trên, JUnit 5 có thể kiểm tra thay đổi cấu trúc, xóa qua iterator và thay đổi nội dung không làm thay đổi cấu trúc:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class PlaylistIteratorTest {
    @Test
    void externalStructuralChangeIsDetected() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("An");
        playlist.add("Binh");
        Iterator<String> iterator = playlist.iterator();

        playlist.add("Chi");

        assertThrows(ConcurrentModificationException.class,
            iterator::hasNext);
    }

    @Test
    void iteratorCanRemoveItsLastReturnedElement() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("An");
        playlist.add("Binh");
        Iterator<String> iterator = playlist.iterator();

        assertEquals("An", iterator.next());
        iterator.remove();

        assertEquals("Binh", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void replacingAnElementDoesNotChangeStructuralVersion() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("An");
        playlist.add("Binh");
        Iterator<String> iterator = playlist.iterator();

        assertEquals("An", iterator.next());
        playlist.set(1, "Chi");

        assertEquals("Chi", iterator.next());
    }
}
```

Với iterator snapshot, hãy tạo iterator, thay đổi collection gốc rồi xác nhận lượt duyệt vẫn trả đúng phần tử đã có tại thời điểm chụp. Với iterator weakly consistent, kiểm thử không nên yêu cầu một thứ tự hoặc tập phần tử vượt quá những gì tài liệu collection bảo đảm. Với collection đồng bộ, cần kiểm tra các đường cập nhật đều dùng cùng khóa và không giữ khóa lâu hơn yêu cầu.

Các trường hợp biên nên có trong bộ kiểm thử:

- Collection rỗng và collection chỉ có một phần tử.
- Thêm phần tử trước khi tạo iterator và sau khi tạo iterator.
- Xóa phần tử trước khi tạo iterator và sau khi tạo iterator.
- Thay giá trị tại một vị trí không làm thay đổi kích thước.
- Xóa phần tử qua `Iterator.remove()` khi được hỗ trợ.
- Gọi `remove()` trước `next()` hoặc gọi hai lần liên tiếp.
- Tạo hai iterator rồi dùng một iterator sửa collection.
- Duyệt snapshot trong khi collection nguồn thay đổi.
- Duyệt collection đồng thời theo đúng chính sách đồng bộ hoặc weak consistency.

## 9. Hợp đồng cần công bố cho người sử dụng

Một collection tùy chỉnh nên ghi rõ các điểm sau trong tài liệu API:

1. **Chính sách thay đổi:** fail-fast, snapshot, weakly consistent hay yêu cầu đồng bộ bên ngoài.
2. **Thời điểm quan sát:** iterator phản ánh dữ liệu tại lúc tạo, lúc gọi `next()` hay theo một chính sách nhất quán khác.
3. **Thao tác được phép:** `remove()` có hỗ trợ không; nếu có, trạng thái nào cho phép gọi?
4. **Phân loại thay đổi:** thao tác nào được xem là structural modification; thay giá trị tại chỗ có làm mất hiệu lực iterator không?
5. **An toàn luồng:** collection có hỗ trợ nhiều luồng cùng đọc/ghi hay caller phải đồng bộ?
6. **Thứ tự duyệt:** thứ tự có ổn định và được bảo đảm hay không?
7. **Tài nguyên:** iterator có giữ tài nguyên bên ngoài như file hoặc cursor cơ sở dữ liệu cần được đóng không?

Không nên chỉ ghi chung chung rằng iterator “an toàn khi collection thay đổi”. Hãy mô tả chính xác thay đổi nào được phép, iterator có thể quan sát gì và caller phải đồng bộ ra sao. Hợp đồng càng rõ, client càng ít phải đoán hành vi của implementation.

## Kết luận

Khi collection thay đổi trong thời gian duyệt, iterator cần một chính sách rõ ràng để bảo vệ tính đúng đắn của cursor và kết quả. Fail-fast giúp phát hiện một số thay đổi cấu trúc ngoài iterator; snapshot giữ nguyên tập phần tử tại thời điểm tạo; weakly consistent cho phép duyệt trong khi cập nhật theo bảo đảm giới hạn; đồng bộ hóa toàn lượt duyệt dùng khóa chung để giữ trạng thái nhất quán. Khi tự thiết kế collection, hãy phân biệt thay đổi cấu trúc với thay đổi nội dung, hỗ trợ cập nhật qua iterator theo đúng quy tắc trạng thái, và kiểm thử chính sách đã công bố.
