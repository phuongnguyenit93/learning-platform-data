# Cài đặt iterator duyệt sâu bằng ngăn xếp tường minh

Khi duyệt cây theo chiều sâu (Depth-First Search, DFS), lời gọi đệ quy thường dùng call stack của Java để ghi nhớ nhánh đang đi và những nút còn phải quay lại. Có thể cài đặt cùng hành vi bằng một **ngăn xếp tường minh** do iterator quản lý. Cách này giúp kiểm soát trạng thái duyệt, tránh tràn call stack khi cây rất sâu và cho phép trả từng phần tử theo nhu cầu của caller.

Trong bài này, iterator duyệt cây theo thứ tự **preorder**: thăm nút hiện tại trước, sau đó lần lượt duyệt các cây con từ trái sang phải. Ngăn xếp giữ iterator của các danh sách con đang mở. Khi một danh sách con hết phần tử, iterator lấy frame khỏi ngăn xếp và quay lại nhánh trước đó.

Với đồ thị, DFS cần thêm tập **visited** để tránh đi lặp vô hạn qua chu trình và tránh thăm lại đỉnh đã được phát hiện qua một đường khác. Phần cuối bài mở rộng ý tưởng ngăn xếp sang đồ thị và kiểm thử các trường hợp biên.

## 1. DFS preorder và trạng thái cần lưu

Xét cây:

~~~text
             A
           /   \
          B     C
         / \     \
        D   E     F
~~~

Thứ tự preorder là:

~~~text
A, B, D, E, C, F
~~~

Thuật toán thực hiện ba việc:

1. Lấy nút ở vị trí hiện tại và trả nó về caller.
2. Ghi nhớ các nút con để tiếp tục duyệt sau nút hiện tại.
3. Khi một nhánh đã hết, quay lại nhánh gần nhất còn phần tử chưa duyệt.

Nếu dùng stack các nút, ta đẩy các con theo thứ tự ngược để nút con trái được lấy ra trước. Với cây có nhiều con, thao tác này có thể đẩy toàn bộ anh em của một nút vào stack cùng lúc.

Một lựa chọn khác là stack các **iterator con**. Mỗi frame giữ vị trí đang duyệt trong danh sách con của một nút. Khi frame trên cùng hết phần tử, ta pop frame đó; frame cha vẫn giữ nguyên vị trí nên có thể tiếp tục với anh em kế tiếp.

~~~mermaid
flowchart TD
    A["Khởi tạo: push iterator chứa root"] --> B{"Stack còn frame?"}
    B -->|Không| Z["Hết lượt duyệt"]
    B -->|Có| C{"Frame trên cùng còn phần tử?"}
    C -->|Không| D["Pop frame"]
    D --> B
    C -->|Có| E["Lấy nút kế tiếp"]
    E --> F["Push iterator các con của nút"]
    F --> G["Đệm nút để next() trả về"]
    G --> H["hasNext() = true"]
    H --> B
~~~

Stack iterator con thường giữ số frame tỷ lệ với chiều sâu hiện tại của cây. Nó không cần đẩy tất cả anh em của một nút vào stack cùng lúc.

## 2. Mô hình nút cây bất biến

Để xác định rõ ngữ nghĩa khi đang duyệt, ví dụ dùng một cây không cho thay đổi danh sách con sau khi tạo. Mỗi nút có một giá trị và danh sách các nút con theo thứ tự:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

final class TreeNode<E> {
    private final E value;
    private final List<TreeNode<E>> children;

    TreeNode(E value, List<TreeNode<E>> children) {
        this.value = value;
        Objects.requireNonNull(children, "children");

        List<TreeNode<E>> copy = new ArrayList<>();
        for (TreeNode<E> child : children) {
            copy.add(Objects.requireNonNull(child, "child"));
        }
        this.children = Collections.unmodifiableList(copy);
    }

    E value() {
        return value;
    }

    List<TreeNode<E>> children() {
        return children;
    }
}
~~~

Danh sách con được sao chép và bọc không cho sửa, nên cấu trúc cây không bị thay đổi qua tham chiếu danh sách ban đầu. Ví dụ giả định mỗi nút chỉ có một cha và không có chu trình; nếu cùng một nút con được gắn dưới nhiều cha, cấu trúc đó là DAG chứ không còn là cây thuần túy. Giá trị value vẫn có thể là null; iterator không dùng null để báo hết dữ liệu. Đối tượng nút và các nút con phải khác null.

Ví dụ tạo cây:

~~~java
import java.util.Arrays;

TreeNode<String> d = new TreeNode<>("D", Collections.emptyList());
TreeNode<String> e = new TreeNode<>("E", Collections.emptyList());
TreeNode<String> f = new TreeNode<>("F", Collections.emptyList());

TreeNode<String> b = new TreeNode<>("B", Arrays.asList(d, e));
TreeNode<String> c = new TreeNode<>("C", Collections.singletonList(f));
TreeNode<String> root = new TreeNode<>("A", Arrays.asList(b, c));
~~~

Trong ví dụ, root là gốc của cây. Cây rỗng được biểu diễn bằng root null ở lớp Iterable bên dưới; giá trị null bên trong một nút vẫn là dữ liệu hợp lệ.

## 3. Cài đặt DepthFirstTreeIterator bằng stack iterator con

Implementation giữ một stack các iterator đang duyệt danh sách con. Nó cũng có một ô đệm nextNode cùng cờ ready, để **hasNext()** có thể chuẩn bị phần tử tiếp theo mà không làm caller mất phần tử đó.

~~~java
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class DepthFirstTreeIterator<E> implements Iterator<E> {
    private final Deque<Iterator<TreeNode<E>>> path = new ArrayDeque<>();
    private TreeNode<E> nextNode;
    private boolean ready;

    DepthFirstTreeIterator(TreeNode<E> root) {
        if (root != null) {
            path.push(Collections.singleton(root).iterator());
        }
    }

    @Override
    public boolean hasNext() {
        if (ready) {
            return true;
        }

        while (!path.isEmpty()) {
            Iterator<TreeNode<E>> siblings = path.peek();

            if (!siblings.hasNext()) {
                path.pop();
                continue;
            }

            TreeNode<E> node = siblings.next();
            if (!node.children().isEmpty()) {
                path.push(node.children().iterator());
            }

            nextNode = node;
            ready = true;
            return true;
        }

        return false;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Tree traversal is exhausted");
        }

        TreeNode<E> result = nextNode;
        nextNode = null;
        ready = false;
        return result.value();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException("Tree iterator is read-only");
    }
}
~~~

### 3.1. Vai trò của từng thành phần

| Thành phần | Vai trò |
|---|---|
| path | Stack chứa iterator của danh sách nút anh em ở mỗi cấp |
| siblings | Iterator trên cùng, đại diện cho nhánh đang được duyệt |
| nextNode | Nút đã tìm thấy để trả về ở lần gọi next() |
| ready | Phân biệt ô đệm đang có nút với ô đệm rỗng; không dùng giá trị nút hoặc value làm sentinel |

Khi **hasNext()** tìm thấy một nút, nó đẩy iterator danh sách con của nút đó lên stack rồi lưu nút vào ô đệm. Lần gọi **hasNext()** tiếp theo trả true ngay vì ready đã bật. Chỉ **next()** mới lấy nút khỏi ô đệm và trả giá trị cho caller.

Việc đẩy iterator con trước khi trả nút đảm bảo rằng lần gọi tiếp theo sẽ đi vào cây con trước khi quay lại anh em tiếp theo. Đây là thứ tự preorder.

### 3.2. Vì sao dùng cờ ready thay vì nextNode == null?

Giá trị của một nút có thể null. Nếu code dùng nextNode == null để biểu thị chưa tìm được phần tử, một nút có giá trị null sẽ bị bỏ qua hoặc bị xem như hết lượt duyệt.

Trong implementation trên, nextNode là tham chiếu đến đối tượng TreeNode, luôn khác null khi đã tìm thấy nút. Cờ ready biểu diễn trạng thái ô đệm. Giá trị result.value() được trả nguyên vẹn, kể cả khi nó là null.

### 3.3. Iterator của Iterable tạo trạng thái độc lập

Đặt iterator vào một Iterable để caller có thể dùng vòng **for-each**:

~~~java
import java.util.Iterator;

final class DepthFirstTree<E> implements Iterable<E> {
    private final TreeNode<E> root;

    DepthFirstTree(TreeNode<E> root) {
        this.root = root;
    }

    @Override
    public Iterator<E> iterator() {
        return new DepthFirstTreeIterator<>(root);
    }
}
~~~

Mỗi lần gọi **iterator()** tạo một stack và ô đệm mới. Vì vậy, hai lượt duyệt có trạng thái độc lập:

~~~java
DepthFirstTree<String> tree = new DepthFirstTree<>(root);

for (String value : tree) {
    System.out.println(value);
}

Iterator<String> first = tree.iterator();
Iterator<String> second = tree.iterator();
~~~

Nếu root null, stack ban đầu rỗng, **hasNext()** trả false và **next()** ném **NoSuchElementException**. Không cần tạo một nút giả để biểu diễn cây rỗng.

## 4. Minh họa trạng thái stack khi duyệt

Với cây A có hai con B và C, B có D và E, C có F, các frame thay đổi như sau. Frame bên trái là đáy stack, frame bên phải là đỉnh stack:

| Thời điểm | Stack frame | Nút được chuẩn bị hoặc trả về |
|---|---|---|
| Bắt đầu | [root] | Chưa có |
| Lấy A | [children(A)] | A |
| Lấy B | [children(A), children(B)] | B |
| Lấy D | [children(A), children(B)] | D |
| B hết con | [children(A)] | Pop frame của B |
| Lấy E | [children(A)] | E |
| B hết | [children(A)] | Pop frame của B |
| Lấy C | [children(C)] | C |
| Lấy F | [children(C)] | F |
| C hết con, root hết con | [] | Hết |

Stack giữ vị trí của từng iterator con. Khi nhánh D kết thúc, frame của B vẫn biết phần tử kế tiếp là E. Khi nhánh B kết thúc, frame của A tiếp tục với C.

## 5. Mở rộng sang đồ thị: cần visited để tránh chu trình

Cây có một đường duy nhất từ gốc đến mỗi nút và không có chu trình. Đồ thị có thể có:

- Chu trình, ví dụ A → B → C → A.
- Nhiều đường khác nhau cùng dẫn đến một đỉnh.
- Đỉnh không liên thông với đỉnh bắt đầu.

Nếu dùng DFS trên đồ thị mà không theo dõi các đỉnh đã phát hiện, iterator có thể lặp vô hạn hoặc trả một đỉnh nhiều lần. Vì vậy, graph iterator cần một tập visited (hoặc discovered) và đánh dấu đỉnh ngay khi đưa nó vào stack.

~~~mermaid
flowchart TD
    A["Đỉnh bắt đầu"] --> B["Đưa vào stack và visited"]
    B --> C{"Còn đỉnh trong stack?"}
    C -->|Không| Z["Kết thúc"]
    C -->|Có| D["Pop đỉnh u"]
    D --> E["Xem từng láng giềng v"]
    E --> F{"v đã visited?"}
    F -->|Có| G["Bỏ qua"]
    F -->|Không| H["Đánh dấu visited và push v"]
    G --> I{"Còn láng giềng?"}
    H --> I
    I -->|Có| E
    I -->|Không| J["Trả u"]
    J --> C
~~~

Đánh dấu ngay khi phát hiện quan trọng: nếu chỉ đánh dấu khi lấy đỉnh khỏi stack, hai đỉnh cha khác nhau có thể cùng đưa một đỉnh chưa được xử lý vào stack. Điều này làm tăng bản sao pending và có thể tạo kết quả lặp.

Ví dụ pseudocode:

~~~text
visited.add(start)
trả start
push iterator của neighbors(start)

while stack iterator không rỗng:
    nếu iterator trên cùng đã hết:
        pop frame
    ngược lại:
        v = next từ iterator trên cùng
        nếu visited.add(v):
            push iterator của neighbors(v)
            trả v
~~~

Với graph, thứ tự láng giềng cần được xác định nếu ứng dụng yêu cầu thứ tự duyệt ổn định. Nếu danh sách adjacency không có thứ tự, DFS vẫn đúng về tính tiếp cận nhưng không nên kiểm thử bằng một thứ tự cụ thể.

### 5.1. Ví dụ GraphDepthFirstIterator

Đoạn code sau giả định adjacency list có thứ tự ổn định và không bị sửa trong lúc duyệt. Tập visited dùng equals() và hashCode() của đỉnh:

~~~java
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

final class GraphDepthFirstIterator<V> implements Iterator<V> {
    private final Map<V, List<V>> adjacency;
    private final java.util.Deque<Iterator<V>> path = new java.util.ArrayDeque<>();
    private final Set<V> discovered = new HashSet<>();
    private V nextVertex;
    private boolean ready;

    GraphDepthFirstIterator(V start, Map<V, List<V>> adjacency) {
        this.adjacency = Objects.requireNonNull(adjacency, "adjacency");
        if (start != null) {
            discovered.add(start);
            nextVertex = start;
            ready = true;
            List<V> neighbors = adjacency.get(start);
            if (neighbors != null && !neighbors.isEmpty()) {
                path.push(neighbors.iterator());
            }
        }
    }

    @Override
    public boolean hasNext() {
        if (ready) {
            return true;
        }

        while (!path.isEmpty()) {
            Iterator<V> neighbors = path.peek();
            if (!neighbors.hasNext()) {
                path.pop();
                continue;
            }

            V candidate = Objects.requireNonNull(neighbors.next(), "neighbor");
            if (discovered.add(candidate)) {
                List<V> children = adjacency.get(candidate);
                if (children != null && !children.isEmpty()) {
                    path.push(children.iterator());
                }
                nextVertex = candidate;
                ready = true;
                return true;
            }
        }

        return false;
    }

    @Override
    public V next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        V result = nextVertex;
        nextVertex = null;
        ready = false;
        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException("Graph iterator is read-only");
    }
}
~~~

Đoạn triển khai này đánh dấu đỉnh khi phát hiện và push iterator láng giềng của nó, do đó mỗi đỉnh được phát hiện tối đa một lần. Stack giữ các frame láng giềng nên thứ tự duyệt bám sát DFS đệ quy: đi sâu vào láng giềng đầu tiên trước khi xét láng giềng kế tiếp của cha. start == null biểu diễn không có đỉnh bắt đầu; các đỉnh và láng giềng trong đồ thị không được null.

Nếu định danh đỉnh dựa trên identity thay vì equals(), thay HashSet bằng tập tạo từ IdentityHashMap. Điều quan trọng là quy tắc visited phải khớp với định nghĩa “cùng một đỉnh” trong mô hình đồ thị của ứng dụng.

## 6. Độ phức tạp và giới hạn

Với cây có n nút và chiều cao h:

- Mỗi nút được lấy ra và trả về đúng một lần, nên tổng thời gian duyệt là **O(n)**.
- Mỗi frame iterator con được push và pop một lần. Stack có tối đa một frame cho mỗi cấp đang mở, nên bộ nhớ phụ cho stack là **O(h)**.
- Một lần gọi **hasNext()** có thể pop nhiều frame đã cạn; tổng số lần pop trong cả lượt duyệt vẫn tuyến tính.
- **next()** gọi **hasNext()**, nên một lời gọi riêng lẻ có thể mất O(h) khi phải quay lui qua nhiều nhánh đã hết, nhưng tổng chi phí cả lượt duyệt là O(n).

Với graph có V đỉnh và E cạnh, nếu dùng adjacency list và mỗi đỉnh được phát hiện một lần:

- Tổng thời gian là **O(V + E)** trong phần đồ thị được duyệt từ đỉnh bắt đầu.
- Bộ nhớ phụ là **O(V)** cho visited và stack; số đỉnh thực tế được thăm có thể nhỏ hơn tổng số đỉnh nếu graph không liên thông.

DFS chỉ từ một đỉnh bắt đầu không tự động duyệt các thành phần không liên thông. Nếu cần duyệt toàn bộ graph, caller phải lặp qua các đỉnh và khởi tạo DFS mới cho từng đỉnh chưa được visited, đồng thời chia sẻ cùng tập visited giữa các lượt.

## 7. Chính sách thay đổi cấu trúc trong khi duyệt

Iterator cây ở ví dụ sử dụng danh sách con bất biến, nên thứ tự cấu trúc không đổi trong lượt duyệt. Nếu dùng cây hoặc graph mutable, cần công bố chính sách rõ ràng:

| Chính sách | Cách thực hiện | Hệ quả |
|---|---|---|
| Snapshot | Sao chép cấu trúc adjacency/children trước khi tạo iterator | Lượt duyệt thấy trạng thái tại thời điểm snapshot |
| Fail-fast | Ghi nhận version khi tạo iterator, kiểm tra version ở hasNext()/next() | Có thể ném **ConcurrentModificationException** khi phát hiện thay đổi cấu trúc |
| Live traversal | Đọc trực tiếp cấu trúc hiện tại | Phần tử mới có thể xuất hiện hoặc bị bỏ qua tùy thời điểm; cần quy định chặt chẽ |
| Đồng bộ hóa | Dùng khóa chung trong suốt lượt duyệt và cập nhật | Ngăn thay đổi xen kẽ nếu mọi bên tuân thủ cùng khóa |

Không nên mặc định iterator DFS có thể an toàn trước mọi thay đổi cấu trúc. Với stack các iterator con, nếu danh sách con bị sửa ngoài iterator, từng iterator con có thể có chính sách fail-fast riêng. Nếu dùng graph adjacency mutable, việc thay đổi map hoặc danh sách láng giềng trong khi duyệt cũng cần được đồng bộ hóa hoặc snapshot.

## 8. Kiểm thử JUnit 5

Các test nên kiểm tra thứ tự preorder, cây rỗng, cây một nút, giá trị null, nhiều lượt duyệt độc lập và trạng thái hết. Ví dụ dưới đây giả định các lớp TreeNode, DepthFirstTree và DepthFirstTreeIterator ở các mục trước nằm trong cùng package với test.

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DepthFirstTreeIteratorTest {
    private TreeNode<String> sampleTree() {
        TreeNode<String> d = new TreeNode<>("D", Collections.emptyList());
        TreeNode<String> e = new TreeNode<>("E", Collections.emptyList());
        TreeNode<String> f = new TreeNode<>("F", Collections.emptyList());
        TreeNode<String> b = new TreeNode<>("B", Arrays.asList(d, e));
        TreeNode<String> c = new TreeNode<>("C", Collections.singletonList(f));
        return new TreeNode<>("A", Arrays.asList(b, c));
    }

    @Test
    void visitsNodesInPreorder() {
        DepthFirstTree<String> tree = new DepthFirstTree<>(sampleTree());

        assertEquals(Arrays.asList("A", "B", "D", "E", "C", "F"),
                drain(tree.iterator()));
    }

    @Test
    void emptyTreeHasNoNextElement() {
        Iterator<String> iterator = new DepthFirstTree<String>(null).iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void singleNodeTreeReturnsExactlyOneValue() {
        TreeNode<String> root =
                new TreeNode<>("only", Collections.emptyList());
        Iterator<String> iterator = new DepthFirstTree<>(root).iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullValueIsStillAValidTreeElement() {
        TreeNode<String> root =
                new TreeNode<>(null, Collections.emptyList());
        Iterator<String> iterator = new DepthFirstTree<>(root).iterator();

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void eachIterableIteratorHasIndependentState() {
        DepthFirstTree<String> tree = new DepthFirstTree<>(sampleTree());
        Iterator<String> first = tree.iterator();
        Iterator<String> second = tree.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void removeIsNotSupported() {
        DepthFirstTree<String> tree = new DepthFirstTree<>(sampleTree());
        Iterator<String> iterator = tree.iterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    private static <T> java.util.List<T> drain(Iterator<T> iterator) {
        java.util.List<T> result = new java.util.ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }
}
~~~

Với graph, bổ sung test có chu trình A → B → C → A và cạnh A → C. Kết quả từ A phải chỉ trả mỗi đỉnh một lần:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class GraphDepthFirstIteratorTest {
    @Test
    void graphIteratorVisitsEachVertexOnceDespiteCycle() {
        Map<String, List<String>> adjacency = new HashMap<>();
        adjacency.put("A", Arrays.asList("B", "C"));
        adjacency.put("B", Collections.singletonList("C"));
        adjacency.put("C", Collections.singletonList("A"));

        GraphDepthFirstIterator<String> iterator =
                new GraphDepthFirstIterator<>("A", adjacency);
        List<String> actual = new ArrayList<>();
        iterator.forEachRemaining(actual::add);

        assertEquals(Arrays.asList("A", "B", "C"), actual);
    }
}
~~~

Với thứ tự láng giềng A là [B, C], B là [C], C là [A], iterator đi sâu vào B, sau đó C; các cạnh B → C và C → A được bỏ qua vì đỉnh đã nằm trong visited.

## 9. Checklist khi review iterator DFS

- Thứ tự duyệt đã được xác định rõ chưa (preorder, postorder hay thứ tự khác)?
- Stack giữ nút hay iterator con? Cách push có bảo toàn thứ tự anh em mong muốn không?
- **hasNext()** có thể gọi nhiều lần mà không làm mất phần tử không?
- **next()** sau khi hết có ném **NoSuchElementException** không?
- Giá trị phần tử null có được phân biệt với trạng thái hết không?
- Cây rỗng và cây một nút đã được kiểm thử chưa?
- Graph có tập visited và đánh dấu ngay lúc push chưa?
- Quy tắc bằng nhau của đỉnh trong visited có đúng với mô hình không?
- Chính sách khi cấu trúc bị thay đổi trong lúc duyệt đã được công bố chưa?

Ngăn xếp tường minh biến trạng thái DFS thành dữ liệu mà iterator có thể giữ giữa các lần gọi **next()**. Với cây, stack các iterator con giúp quay lui theo từng cấp và giữ thứ tự preorder. Với graph, thêm visited để xử lý chu trình và nhiều đường đi đến cùng đỉnh. Khi hợp đồng về thứ tự, trạng thái hết và thay đổi cấu trúc được xác định rõ, iterator có thể duyệt từng phần tử mà caller không cần tự quản lý thuật toán DFS.
