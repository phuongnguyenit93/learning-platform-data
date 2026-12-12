# Kiểm thử iterator lọc, cây, đồ thị có chu trình và dừng sớm

Iterator thường được kiểm thử bằng một danh sách nhỏ và một vòng lặp đơn giản. Cách đó chưa đủ khi iterator có logic lọc, duyệt cấu trúc phân cấp, đi qua đồ thị có chu trình hoặc phải dừng ngay khi tìm được kết quả. Những trường hợp này dễ bộc lộ lỗi về trạng thái nội bộ: phần tử bị bỏ qua, trả lặp, duyệt vô hạn hoặc đọc thừa dữ liệu sau khi đã có kết quả.

Bài học thuộc phạm vi `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`: thiết kế iterator để mã sử dụng duyệt phần tử mà không phụ thuộc cấu trúc lưu trữ. Các ví dụ dùng Java và tập trung vào hợp đồng của `Iterator`, cách cài đặt `Iterable` khi cần tạo nhiều lượt duyệt, và cách kiểm thử các trường hợp biên.

Sau bài học, người học có thể:

- Kiểm tra hợp đồng `hasNext()`, `next()` và `remove()`, bao gồm trạng thái hết phần tử.
- Cài đặt và kiểm thử iterator lọc có cơ chế lưu trước phần tử phù hợp.
- Duyệt cây theo thứ tự xác định và phân biệt cây với đồ thị có chu trình.
- Dùng tập `visited` để mỗi đỉnh của đồ thị chỉ được trả về một lần.
- Xác minh iterator dừng sớm mà không đọc thừa phần tử từ nguồn.

## 1. Hợp đồng cần kiểm thử của Iterator

Một `Iterator<T>` có hai thao tác duyệt cơ bản:

- `hasNext()` trả về `true` khi còn phần tử có thể lấy.
- `next()` trả về phần tử tiếp theo và tiến trạng thái duyệt.

Một implementation đúng cần duy trì các quy tắc sau:

1. Gọi `hasNext()` nhiều lần liên tiếp không làm thay đổi phần tử kế tiếp mà `next()` sẽ trả về. Với iterator có logic tìm kiếm, `hasNext()` có thể chuẩn bị trước phần tử, nhưng phải lưu trạng thái đó để lần gọi tiếp theo không bỏ qua nó.
2. Khi `hasNext()` trả về `false`, gọi `next()` phải ném `NoSuchElementException`.
3. Sau khi trả về phần tử cuối cùng, `hasNext()` phải trả về `false`; các lần gọi tiếp theo vẫn phải giữ trạng thái hết dữ liệu.
4. `remove()` là thao tác tùy chọn. Nếu implementation không hỗ trợ, nó nên ném `UnsupportedOperationException`. Nếu hỗ trợ, nó chỉ xóa phần tử được trả về bởi lần gọi `next()` gần nhất và không được gọi lặp lại cho cùng phần tử.
5. Iterator thường không bảo đảm an toàn khi nhiều luồng cùng dùng một instance. Không chia sẻ cùng một iterator giữa các luồng nếu implementation không định nghĩa rõ cách đồng bộ.

Các bài kiểm thử nên gọi xen kẽ `hasNext()` và `next()`, thay vì chỉ dùng một vòng lặp. Một lỗi phổ biến là `hasNext()` tự tiêu thụ phần tử để kiểm tra điều kiện, nhưng không lưu lại phần tử đó. Lần `next()` sau sẽ trả về phần tử tiếp theo và làm mất phần tử đã kiểm tra.

Ví dụ kiểm tra hợp đồng tối thiểu:

```java
Iterator<Integer> iterator = Arrays.asList(10, 20).iterator();

assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext()); // Không được làm mất 10.
assertEquals(10, iterator.next());
assertTrue(iterator.hasNext());
assertEquals(20, iterator.next());
assertFalse(iterator.hasNext());
assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
```

Trong ví dụ kiểm thử dùng JUnit 5, các lời gọi `assertTrue`, `assertFalse`, `assertEquals` và `assertThrows` đến từ `org.junit.jupiter.api.Assertions`.

## 2. Iterator lọc: kiểm tra trạng thái lưu trước

Iterator lọc nhận một iterator nguồn và một predicate. Nó chỉ trả về những phần tử thỏa điều kiện. Vì `Iterator` không có phương thức xem trước phần tử mà không tiến trạng thái, implementation cần giữ một phần tử phù hợp đã tìm được cùng một cờ cho biết bộ đệm có hợp lệ hay không.

Nếu dùng `null` làm dấu hiệu “chưa có phần tử”, iterator sẽ xử lý sai khi nguồn hợp lệ có thể chứa `null`. Vì vậy ví dụ dùng cờ boolean riêng.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<T> implements Iterator<T> {
    private final Iterator<T> source;
    private final Predicate<? super T> predicate;

    private T nextElement;
    private boolean ready;

    public FilteringIterator(
            Iterator<T> source,
            Predicate<? super T> predicate) {
        this.source = Objects.requireNonNull(source);
        this.predicate = Objects.requireNonNull(predicate);
    }

    private void prepareNext() {
        while (!ready && source.hasNext()) {
            T candidate = source.next();
            if (predicate.test(candidate)) {
                nextElement = candidate;
                ready = true;
            }
        }
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return ready;
    }

    @Override
    public T next() {
        prepareNext();
        if (!ready) {
            throw new NoSuchElementException();
        }

        T result = nextElement;
        nextElement = null;
        ready = false;
        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "FilteringIterator does not support remove");
    }
}
```

Phương thức `prepareNext()` đọc nguồn cho đến khi tìm được phần tử phù hợp hoặc nguồn cạn. Khi tìm thấy, nó đặt `ready = true` và giữ phần tử trong `nextElement`. Những lần gọi `hasNext()` tiếp theo chỉ trả lại trạng thái đã chuẩn bị, không đọc nguồn thêm. `next()` dùng cùng phương thức chuẩn bị nên vẫn hoạt động đúng ngay cả khi người gọi không gọi `hasNext()` trước.

Iterator này chủ động không hỗ trợ `remove()`. Nếu ủy quyền trực tiếp `remove()` cho iterator nguồn, lời gọi `hasNext()` có thể đã đọc trước phần tử phù hợp tiếp theo. Khi đó “phần tử cuối cùng được trả về” của iterator nguồn có thể khác với phần tử cuối cùng mà iterator lọc đã trả cho người dùng. Muốn hỗ trợ xóa cần thiết kế riêng trạng thái và quy tắc ánh xạ thao tác xóa.

### Các trường hợp cần có

| Trường hợp | Kết quả mong đợi |
|---|---|
| Nguồn rỗng | `hasNext()` là `false`; `next()` ném `NoSuchElementException`. |
| Không phần tử nào thỏa predicate | Duyệt đến hết nguồn, sau đó báo hết. |
| Mọi phần tử đều thỏa | Trả từng phần tử đúng thứ tự nguồn. |
| Có phần tử đầu và cuối thỏa | Không bỏ phần tử đầu, không bỏ phần tử cuối. |
| Gọi `hasNext()` lặp lại | Phần tử kế tiếp vẫn giữ nguyên. |
| Gọi `next()` không qua `hasNext()` | Vẫn trả đúng phần tử phù hợp tiếp theo. |
| Gọi `next()` sau khi hết | Ném `NoSuchElementException`. |
| Gọi `remove()` | Ném `UnsupportedOperationException`. |

Ví dụ kiểm thử:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class FilteringIteratorTest {
    @Test
    void filtersValuesAndKeepsPrefetchedValue() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                Arrays.asList(1, 2, 3, 4, 5, 6).iterator(),
                value -> value % 2 == 0);

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(2, iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals(4, iterator.next());
        assertEquals(6, iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void handlesEmptySourceAndNoMatches() {
        Iterator<Integer> empty = new FilteringIterator<>(
                Collections.<Integer>emptyList().iterator(),
                value -> true);
        assertFalse(empty.hasNext());
        assertThrows(NoSuchElementException.class, empty::next);

        Iterator<Integer> noMatch = new FilteringIterator<>(
                Arrays.asList(1, 3, 5).iterator(),
                value -> value % 2 == 0);
        assertFalse(noMatch.hasNext());
        assertFalse(noMatch.hasNext());
    }

    @Test
    void nextWorksWithoutCallingHasNextFirst() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                Arrays.asList(1, 2, 3, 4).iterator(),
                value -> value > 2);

        assertEquals(3, iterator.next());
        assertEquals(4, iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                Arrays.asList(2).iterator(),
                value -> true);

        assertEquals(2, iterator.next());
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
```

Một bài kiểm thử bổ sung hữu ích là bọc iterator nguồn bằng một iterator đếm số lần gọi `next()`. Sau lần `hasNext()` đầu tiên, gọi `hasNext()` thêm nhiều lần và xác minh số lần đọc nguồn không tăng nếu phần tử phù hợp đã được lưu trước. Kiểm thử này phát hiện lỗi mà chỉ so sánh danh sách kết quả có thể bỏ sót.

## 3. Iterator duyệt cây: thứ tự và độ sâu

Cây có cấu trúc cha-con và không có chu trình. Một thứ tự duyệt phổ biến là preorder: thăm nút hiện tại trước, sau đó duyệt lần lượt từng cây con từ trái sang phải.

Có thể dùng đệ quy để viết preorder, nhưng iterator cần duy trì trạng thái qua nhiều lần gọi `next()`. Dùng một stack tường minh giúp tránh phụ thuộc vào call stack của JVM khi cây có độ sâu lớn.

Ví dụ node và preorder iterator:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class TreeNode<T> {
    final T value;
    final List<TreeNode<T>> children;

    TreeNode(T value, List<TreeNode<T>> children) {
        this.value = value;
        this.children = new ArrayList<>();
        for (TreeNode<T> child : Objects.requireNonNull(children)) {
            this.children.add(Objects.requireNonNull(child));
        }
    }
}

final class PreOrderIterator<T> implements Iterator<T> {
    private final Deque<TreeNode<T>> pending = new ArrayDeque<>();

    PreOrderIterator(TreeNode<T> root) {
        if (root != null) {
            pending.push(root);
        }
    }

    @Override
    public boolean hasNext() {
        return !pending.isEmpty();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        TreeNode<T> current = pending.pop();

        // Đẩy từ phải sang trái để lấy con trái trước.
        for (int i = current.children.size() - 1; i >= 0; i--) {
            pending.push(current.children.get(i));
        }

        return current.value;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "PreOrderIterator does not support remove");
    }
}
```

Với cây:

```text
        A
      / | \
     B  C  D
    / \
   E   F
```

Preorder phải trả về `A, B, E, F, C, D`. Khi pop một nút, iterator đẩy các con theo thứ tự ngược vào stack để con trái nhất nằm trên đỉnh và được lấy trước.

Iterator này giả định đầu vào thực sự là cây: mỗi nút con thuộc một vị trí duy nhất và không có cạnh quay về tổ tiên. Nếu cùng một node được gắn dưới hai cha, node đó sẽ xuất hiện hai lần. Nếu cấu trúc có chu trình, iterator có thể duyệt vô hạn. Đó là lý do cần một iterator đồ thị riêng cho phần tiếp theo.

Các kiểm thử cho cây nên bao gồm:

- Cây rỗng: constructor nhận `null`, `hasNext()` trả `false`, `next()` ném `NoSuchElementException`.
- Một nút: chỉ trả nút gốc đúng một lần.
- Cây nhiều nhánh: xác minh đúng preorder và đúng thứ tự các con.
- Cây lệch sâu: duyệt được chuỗi dài mà không dùng đệ quy.
- Sau khi hết: gọi `hasNext()` nhiều lần vẫn trả `false`; gọi `next()` ném exception.

Ví dụ kiểm thử thứ tự:

```java
@Test
void traversesTreeInPreOrder() {
    TreeNode<String> root = new TreeNode<>("A", Arrays.asList(
            new TreeNode<>("B", Arrays.asList(
                    new TreeNode<>("E", Collections.emptyList()),
                    new TreeNode<>("F", Collections.emptyList()))),
            new TreeNode<>("C", Collections.emptyList()),
            new TreeNode<>("D", Collections.emptyList())));

    Iterator<String> iterator = new PreOrderIterator<>(root);
    List<String> actual = new ArrayList<>();
    iterator.forEachRemaining(actual::add);

    assertEquals(
            Arrays.asList("A", "B", "E", "F", "C", "D"),
            actual);
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

## 4. Iterator đồ thị có chu trình: đánh dấu đỉnh đã thăm

Đồ thị khác cây ở chỗ một đỉnh có thể được nối từ nhiều đỉnh khác và một đường đi có thể quay lại đỉnh đã gặp. Ví dụ, đồ thị có cạnh `A → B`, `B → C`, `C → A` tạo thành chu trình. Nếu iterator chỉ thêm các đỉnh kề vào hàng đợi mà không ghi nhận đỉnh đã thăm, nó có thể lặp mãi.

Một cách duyệt dễ kiểm thử là BFS (Breadth-First Search) với hàng đợi. Cần đánh dấu đỉnh ngay khi đưa vào hàng đợi, không đợi đến lúc lấy đỉnh ra. Làm như vậy sẽ ngăn cùng một đỉnh được thêm nhiều lần qua các đường đi khác nhau.

Ví dụ dưới đây giả định mỗi đỉnh có một ID duy nhất và ổn định:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

final class GraphNode<T> {
    final String id;
    final T value;
    final List<GraphNode<T>> neighbors = new ArrayList<>();

    GraphNode(String id, T value) {
        this.id = Objects.requireNonNull(id);
        this.value = value;
    }

    void connectTo(GraphNode<T> neighbor) {
        neighbors.add(Objects.requireNonNull(neighbor));
    }
}

final class BreadthFirstIterator<T> implements Iterator<T> {
    private final Queue<GraphNode<T>> pending = new ArrayDeque<>();
    private final Set<String> discovered = new HashSet<>();

    private GraphNode<T> nextNode;
    private boolean ready;

    BreadthFirstIterator(GraphNode<T> root) {
        if (root != null) {
            pending.add(root);
            discovered.add(root.id);
        }
    }

    private void prepareNext() {
        if (ready || pending.isEmpty()) {
            return;
        }

        GraphNode<T> current = pending.remove();

        for (GraphNode<T> neighbor : current.neighbors) {
            if (discovered.add(neighbor.id)) {
                pending.add(neighbor);
            }
        }

        nextNode = current;
        ready = true;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return ready;
    }

    @Override
    public T next() {
        prepareNext();
        if (!ready) {
            throw new NoSuchElementException();
        }

        GraphNode<T> result = nextNode;
        nextNode = null;
        ready = false;
        return result.value;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "BreadthFirstIterator does not support remove");
    }
}
```

Ở đây, `discovered.add(id)` vừa kiểm tra vừa đánh dấu đỉnh. Nó trả `true` chỉ khi ID chưa xuất hiện. Đỉnh gốc được đánh dấu ngay trong constructor, vì vậy cạnh tự nối về gốc không thể đưa gốc vào hàng đợi lần nữa. Đỉnh được phát hiện qua hai đường đi cũng chỉ được thêm một lần.

Nếu danh tính đỉnh được xác định bằng object identity thay vì ID, có thể dùng một tập dựa trên identity, chẳng hạn `Collections.newSetFromMap(new IdentityHashMap<>())`. Nếu dùng `equals()` và `hashCode()`, các phương thức đó phải phản ánh đúng khái niệm “cùng một đỉnh” và không thay đổi trong suốt lượt duyệt.

Xét đồ thị:

```text
      A ----> B
      |       |
      v       v
      C ----> D
      ^       |
      |_______|
```

Ngoài ra có thể có cạnh tự nối `D → D`. BFS bắt đầu từ A phải trả `A, B, C, D`; nó không được trả D hai lần hoặc quay lại A. Một đỉnh không thể đi tới từ A không nằm trong kết quả.

Kiểm thử nên tạo đồng thời các tình huống chu trình, cạnh trùng, cạnh tự nối và nhiều đường tới cùng đỉnh:

```java
@Test
void visitsEachReachableVertexOnceInBreadthFirstOrder() {
    GraphNode<String> a = new GraphNode<>("A", "A");
    GraphNode<String> b = new GraphNode<>("B", "B");
    GraphNode<String> c = new GraphNode<>("C", "C");
    GraphNode<String> d = new GraphNode<>("D", "D");
    GraphNode<String> isolated = new GraphNode<>("X", "X");

    a.connectTo(b);
    a.connectTo(c);
    a.connectTo(b); // Cạnh trùng.
    b.connectTo(d);
    c.connectTo(d); // Hai đường cùng tới D.
    d.connectTo(a); // Chu trình.
    d.connectTo(d); // Cạnh tự nối.

    Iterator<String> iterator = new BreadthFirstIterator<>(a);
    List<String> actual = new ArrayList<>();
    iterator.forEachRemaining(actual::add);

    assertEquals(Arrays.asList("A", "B", "C", "D"), actual);
    assertFalse(actual.contains(isolated.value));
    assertEquals(4, new HashSet<>(actual).size());
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

Đồ thị trong ví dụ được giữ nguyên trong lúc duyệt. Nếu ứng dụng cần cho phép thêm hoặc xóa cạnh đồng thời, phải định nghĩa riêng chính sách snapshot, đồng bộ hoặc weakly consistent. Không nên mặc định rằng một iterator tùy chỉnh tự an toàn trước thay đổi cấu trúc.

## 5. Kiểm thử dừng sớm và không đọc thừa

Dừng sớm xảy ra khi người gọi đã có kết quả cần thiết và không cần tiêu thụ phần còn lại. Ví dụ là tìm phần tử đầu tiên thỏa predicate. Một iterator đúng phải cho phép vòng lặp kết thúc ngay khi tìm thấy phần tử đó.

```java
import java.util.Iterator;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Predicate;

final class IteratorSearch {
    static <T> Optional<T> findFirst(
            Iterator<T> source,
            Predicate<? super T> predicate) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(predicate);

        while (source.hasNext()) {
            T value = source.next();
            if (predicate.test(value)) {
                return Optional.of(value);
            }
        }
        return Optional.empty();
    }
}
```

Hàm ví dụ dùng `Optional` nên quy ước các phần tử khớp không phải `null`. Với miền dữ liệu cho phép giá trị `null`, hãy dùng một kiểu kết quả có cờ `found` riêng để phân biệt “đã tìm thấy null” và “không tìm thấy”.

Để xác minh dừng sớm, dùng iterator đếm số lần gọi `next()`:

```java
final class CountingIterator<T> implements Iterator<T> {
    private final Iterator<T> delegate;
    int nextCalls;

    CountingIterator(Iterator<T> delegate) {
        this.delegate = delegate;
    }

    @Override
    public boolean hasNext() {
        return delegate.hasNext();
    }

    @Override
    public T next() {
        nextCalls++;
        return delegate.next();
    }
}
```

Kiểm thử:

```java
@Test
void findFirstStopsImmediatelyAfterTheMatch() {
    CountingIterator<Integer> source = new CountingIterator<>(
            Arrays.asList(1, 2, 3, 4, 5, 6).iterator());

    Optional<Integer> result = IteratorSearch.findFirst(
            source, value -> value > 3);

    assertEquals(Optional.of(4), result);
    assertEquals(4, source.nextCalls); // 5 và 6 chưa bị đọc.
}
```

Nếu predicate không bao giờ khớp, hàm phải đọc hết nguồn rồi trả `Optional.empty()`. Nếu nguồn rỗng, hàm không gọi `next()` lần nào. Hai trường hợp đó cũng cần được kiểm thử để bảo đảm việc dừng sớm không làm sai kết quả ở các nhánh còn lại.

Một số điểm cần phân biệt:

- `hasNext()` có thể chuẩn bị trước dữ liệu ở iterator lọc. Vì vậy, khi đo số lần tiêu thụ nguồn, hãy quan sát cả `next()` của iterator nguồn và xác định rõ phần tử nào đã được đọc để kiểm tra predicate.
- Không gọi `forEachRemaining()` nếu mục tiêu là dừng khi gặp một phần tử thỏa điều kiện; phương thức đó có chủ đích tiêu thụ toàn bộ phần còn lại.
- Với Stream API, các thao tác ngắn mạch như `findFirst()`, `findAny()`, `anyMatch()` và `limit()` thể hiện nhu cầu dừng sớm. Các pipeline song song có thể có hành vi phối hợp và tiêu thụ phần tử phức tạp hơn, nên kiểm thử số lần gọi chính xác thường phù hợp nhất với iterator tuần tự tự cài đặt.
- Dừng sớm không có nghĩa là iterator có thể quay lại trạng thái trước đó. Những phần tử đã lấy từ nguồn vẫn đã được tiêu thụ.

## 6. Bộ kiểm thử tổng hợp theo cấu trúc dữ liệu

Bộ kiểm thử tốt cần xác minh cả chuỗi giá trị đầu ra lẫn các thuộc tính của quá trình duyệt. Chỉ kiểm tra danh sách kết quả không đủ để phát hiện việc đọc thừa, gọi predicate quá nhiều hoặc trạng thái bị thay đổi khi gọi `hasNext()`.

| Nhóm iterator | Dữ liệu biên | Điều cần xác minh |
|---|---|---|
| Hợp đồng cơ bản | Rỗng, một phần tử, đã hết | `hasNext()`, `next()` và exception đúng hợp đồng |
| Lọc | Không khớp, khớp tất cả, khớp xen kẽ | Không mất, không lặp và giữ thứ tự nguồn |
| Lọc | Gọi `hasNext()` nhiều lần | Giá trị đã lưu trước vẫn là giá trị kế tiếp |
| Lọc | Predicate ném exception | Exception được truyền ra; nguồn đã đọc đến ứng viên gây lỗi |
| Cây | Rỗng, một nút, nhiều nhánh | Thứ tự preorder đúng và kết thúc đúng lúc |
| Cây | Nhánh sâu | Không phụ thuộc đệ quy của call stack |
| Đồ thị | Chu trình, tự nối, cạnh trùng | Mỗi đỉnh reachable chỉ xuất hiện một lần |
| Đồ thị | Hai đường tới cùng đỉnh | Đỉnh chỉ được đánh dấu và đưa vào hàng đợi một lần |
| Đồ thị | Đỉnh không liên thông | Không xuất hiện trong lượt duyệt bắt đầu từ gốc |
| Dừng sớm | Match đầu, match giữa, không match | Số phần tử nguồn đã đọc đúng với vị trí kết thúc |
| Mọi loại | Gọi `next()` sau khi hết | Ném `NoSuchElementException` |

Ngoài các trường hợp trong bảng, hãy kiểm thử tính ổn định của trạng thái: gọi `hasNext()` nhiều lần trước và sau một lần `next()`, xen kẽ `hasNext()` với `next()`, và gọi các phương thức sau khi iterator đã hết. Với iterator có hỗ trợ `remove()`, kiểm tra cả gọi trước `next()`, gọi hai lần liên tiếp và gọi sau khi `next()` tiếp theo đã được thực hiện.

## 7. Dùng Iterable để tạo lượt duyệt độc lập

`Iterator` thường là một đối tượng có trạng thái và chỉ tiến về phía trước. Nếu một cấu trúc dữ liệu cần hỗ trợ nhiều lượt duyệt, nên cung cấp `Iterable<T>` và tạo iterator mới trong mỗi lần gọi `iterator()`.

Ví dụ về một nguồn có thể duyệt nhiều lần:

```java
final class FilteredValues implements Iterable<Integer> {
    private final List<Integer> values;

    FilteredValues(List<Integer> values) {
        this.values = new ArrayList<>(values);
    }

    @Override
    public Iterator<Integer> iterator() {
        return new FilteringIterator<>(
                values.iterator(),
                value -> value % 2 == 0);
    }
}
```

Kiểm thử hai iterator độc lập:

```java
@Test
void iterableCreatesIndependentIterators() {
    FilteredValues values =
            new FilteredValues(Arrays.asList(1, 2, 3, 4));

    Iterator<Integer> first = values.iterator();
    Iterator<Integer> second = values.iterator();

    assertEquals(2, first.next());
    assertEquals(2, second.next());
    assertEquals(4, first.next());
    assertEquals(4, second.next());
}
```

Hai iterator có trạng thái duyệt riêng, nhưng chúng vẫn đọc cùng dữ liệu nền. Nếu dữ liệu nền bị thay đổi trong khi một iterator đang chạy, hành vi phụ thuộc vào chính sách của nguồn. Sao chép danh sách trong constructor ở ví dụ này giúp `FilteredValues` không bị ảnh hưởng bởi thay đổi cấu trúc từ danh sách đầu vào sau khi khởi tạo. Nó không biến các đối tượng phần tử mutable thành bất biến.

## 8. Nguyên tắc đánh giá kết quả kiểm thử

Khi một bài kiểm thử thất bại, hãy xác định lỗi nằm ở hợp đồng iterator hay ở giả định của cấu trúc dữ liệu:

- Nếu phần tử bị mất sau nhiều lần gọi `hasNext()`, kiểm tra cơ chế lưu trước.
- Nếu iterator đồ thị lặp vô hạn, kiểm tra thời điểm đánh dấu `visited` và quy tắc nhận diện đỉnh.
- Nếu thứ tự cây sai, kiểm tra thứ tự đẩy các con vào stack.
- Nếu đọc quá nhiều sau khi tìm thấy kết quả, kiểm tra vòng lặp có tiếp tục gọi `next()` hay vô tình dùng `forEachRemaining()`.
- Nếu kiểm thử phụ thuộc vào `ConcurrentModificationException`, cần xem lại giả định: fail-fast là cơ chế phát hiện best-effort, không phải bảo đảm đồng bộ.

Một iterator tốt làm cho quy tắc duyệt rõ ràng và có thể kiểm chứng. Iterator lọc cần lưu đúng ứng viên kế tiếp; iterator cây cần biểu diễn thứ tự bằng stack hoặc queue; iterator đồ thị cần ghi nhận đỉnh đã thăm; logic dừng sớm cần ngừng tiêu thụ nguồn ngay khi đạt điều kiện. Khi các trạng thái đó được kiểm thử độc lập cùng những trường hợp biên, mã sử dụng có thể dựa vào một hợp đồng duyệt ổn định mà không cần biết chi tiết cài đặt bên trong.

