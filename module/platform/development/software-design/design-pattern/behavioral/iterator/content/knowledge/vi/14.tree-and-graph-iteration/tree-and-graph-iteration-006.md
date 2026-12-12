# Duyệt đồ thị có chu trình với tập đỉnh đã thăm

Đồ thị có thể chứa chu trình: từ một đỉnh, ta đi theo các cạnh và quay lại đỉnh đã gặp trước đó. Vì vậy, thuật toán duyệt không thể chỉ dựa vào việc lấy đỉnh kế tiếp rồi tiếp tục vô hạn. Mỗi lượt duyệt cần ghi nhận những đỉnh đã được phát hiện bằng một tập `visited`. Trước khi đưa một đỉnh vào hàng đợi hoặc ngăn xếp, thuật toán kiểm tra xem đỉnh đó đã được thăm chưa.

Tập `visited` bảo đảm mỗi đỉnh chỉ được đưa vào quá trình xử lý một lần. Nhờ đó, BFS và DFS kết thúc ngay cả khi đồ thị có chu trình, self-loop hoặc nhiều đường đi cùng dẫn đến một đỉnh. Khi cài đặt iterator cho đồ thị, trạng thái `visited` thuộc về từng iterator, còn cấu trúc các đỉnh và cạnh được chia sẻ từ đồ thị.

Sau bài học này, bạn có thể:

- Giải thích vì sao duyệt đồ thị cần tập đỉnh đã thăm.
- Cài đặt BFS và DFS để xử lý đồ thị có chu trình.
- Phân biệt thời điểm đánh dấu đã thăm khi đưa đỉnh vào hàng đợi/ngăn xếp.
- Xây dựng `Iterator` hoặc `Iterable` cho lượt duyệt đồ thị.
- Xử lý đồ thị có hướng, vô hướng, self-loop và nhiều thành phần liên thông.
- Phân biệt duyệt đồ thị với bài toán phát hiện chu trình.
- Kiểm thử thứ tự duyệt, đỉnh lặp và trường hợp biên bằng JUnit 5.

## 1. Vì sao đồ thị có chu trình cần `visited`?

Trong cây, nếu cấu trúc thực sự là cây và mỗi nút chỉ có một đường cha, việc đi xuống các nút con không tự quay lại tổ tiên. Đồ thị tổng quát không có bảo đảm đó. Một chu trình có thể khiến thuật toán quay lại đỉnh đã xử lý:

```text
      A ----> B
      ^       |
      |       v
      D <---- C
```

Nếu thuật toán chỉ duyệt mọi cạnh đi ra mà không ghi nhận trạng thái, đường đi `A -> B -> C -> D -> A` có thể được lặp lại mãi. Một đồ thị không có chu trình vẫn có thể có nhiều đường khác nhau dẫn đến cùng đỉnh:

```text
        A
       / \
      B   C
       \ /
        D
```

Đỉnh `D` được phát hiện từ cả `B` và `C`. Nếu không có `visited`, thuật toán có thể xử lý `D` nhiều lần và tiếp tục mở rộng các cạnh của nó nhiều lần.

Quy tắc chung là:

1. Khi phát hiện một đỉnh lần đầu, đánh dấu nó đã thăm.
2. Chỉ đưa đỉnh chưa được thăm vào hàng đợi hoặc ngăn xếp.
3. Xử lý các đỉnh đang chờ cho đến khi cấu trúc chờ rỗng.

Với `Set<V> visited`, thao tác `visited.add(vertex)` vừa kiểm tra vừa đánh dấu. Nếu kết quả là `true`, đây là lần đầu gặp đỉnh và có thể đưa nó vào cấu trúc chờ. Nếu kết quả là `false`, đỉnh đã được ghi nhận và không cần thêm lần nữa.

## 2. Phân biệt phát hiện, đưa vào chờ và xử lý

Trong BFS và DFS, một đỉnh có thể được phát hiện trước thời điểm nó được xử lý. Cần phân biệt ba thời điểm:

- **Phát hiện:** thuật toán gặp đỉnh qua một cạnh.
- **Đánh dấu đã thăm:** ghi đỉnh vào `visited` để các đường đi khác không đưa nó vào lần nữa.
- **Xử lý:** lấy đỉnh khỏi hàng đợi/ngăn xếp và thực hiện công việc của thuật toán.

Với BFS, nên đánh dấu ngay khi thêm đỉnh vào hàng đợi. Nếu chỉ đánh dấu khi lấy ra, nhiều đỉnh cha có thể cùng thêm một đỉnh vào hàng đợi trước khi đỉnh đó được xử lý. Điều này làm tăng số bản sao trong hàng đợi và khiến thuật toán phải kiểm tra lặp.

```text
BFS bắt đầu tại A:

1. visited = {A}, queue = [A]
2. Lấy A; gặp B và C -> đánh dấu ngay, queue = [B, C]
3. Lấy B; gặp D -> đánh dấu, queue = [C, D]
4. Lấy C; gặp D nhưng D đã thăm -> bỏ qua
5. Lấy D; nếu gặp A thì A đã thăm -> bỏ qua
6. Queue rỗng -> kết thúc
```

Với DFS dùng ngăn xếp, cũng nên đánh dấu khi đẩy đỉnh vào ngăn xếp. Cách này ngăn một đỉnh được nhiều nhánh thêm vào stack trước khi nó được lấy ra.

## 3. Duyệt BFS bằng hàng đợi

Breadth-First Search (BFS) duyệt theo từng lớp khoảng cách tính từ đỉnh bắt đầu. Nó dùng hàng đợi FIFO: đỉnh được phát hiện trước sẽ được xử lý trước.

```java
import java.util.ArrayList;
import java.util.ArrayDeque;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

static <V> List<V> breadthFirstOrder(
        Map<V, ? extends Collection<V>> graph,
        V start) {

    Objects.requireNonNull(start, "start");
    if (!graph.containsKey(start)) {
        throw new IllegalArgumentException("Unknown start vertex: " + start);
    }

    Set<V> visited = new HashSet<>();
    Queue<V> queue = new ArrayDeque<>();
    List<V> order = new ArrayList<>();

    visited.add(start);
    queue.add(start);

    while (!queue.isEmpty()) {
        V current = queue.remove();
        order.add(current);

        Collection<? extends V> neighbors = graph.get(current);
        if (neighbors != null) {
            for (V neighbor : neighbors) {
                if (visited.add(neighbor)) {
                    queue.add(neighbor);
                }
            }
        }
    }

    return order;
}
```

`visited.add(neighbor)` là điểm quyết định: chỉ khi thêm thành công mới đưa `neighbor` vào queue. Vì vậy, mỗi đỉnh chỉ được xếp hàng một lần, kể cả khi có self-loop hoặc nhiều cạnh cùng hướng đến nó.

Ví dụ đồ thị có hướng:

```text
A -> B
|    |
v    v
C -> D -> A
```

Từ `A`, BFS thăm `A`, sau đó các đỉnh kề `B`, `C`, rồi `D`. Khi xử lý `D`, cạnh quay về `A` bị bỏ qua vì `A` đã nằm trong `visited`. Thứ tự chính xác giữa các đỉnh cùng một lớp phụ thuộc thứ tự duyệt các láng giềng trong cấu trúc dữ liệu.

## 4. Duyệt DFS bằng ngăn xếp

Depth-First Search (DFS) đi sâu theo một nhánh trước khi quay lui. Có thể cài đặt đệ quy hoặc dùng ngăn xếp tường minh. Phiên bản lặp tránh nguy cơ tràn call stack khi đồ thị rất sâu:

```java
import java.util.ArrayList;
import java.util.ArrayDeque;
import java.util.Collection;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

static <V> List<V> depthFirstOrder(
        Map<V, ? extends Collection<V>> graph,
        V start) {

    Objects.requireNonNull(start, "start");
    if (!graph.containsKey(start)) {
        throw new IllegalArgumentException("Unknown start vertex: " + start);
    }

    Set<V> visited = new HashSet<>();
    List<V> order = new ArrayList<>();
    visited.add(start);
    order.add(start);

    Deque<Iterator<? extends V>> stack = new ArrayDeque<>();
    Collection<? extends V> firstNeighbors = graph.get(start);
    if (firstNeighbors != null) {
        stack.push(firstNeighbors.iterator());
    }

    while (!stack.isEmpty()) {
        Iterator<? extends V> neighbors = stack.peek();
        if (!neighbors.hasNext()) {
            stack.pop();
            continue;
        }

        V neighbor = neighbors.next();
        if (visited.add(neighbor)) {
            order.add(neighbor);
            Collection<? extends V> nextNeighbors = graph.get(neighbor);
            if (nextNeighbors != null) {
                stack.push(nextNeighbors.iterator());
            }
        }
    }

    return order;
}
```

Đoạn mã dùng một stack các iterator láng giềng để mô phỏng chính xác lời gọi DFS đệ quy: mỗi frame nhớ iterator của đỉnh hiện tại; thuật toán đi sâu vào một láng giềng chưa thăm trước khi tiếp tục láng giềng tiếp theo. Cách này giữ thứ tự duyệt theo thứ tự collection láng giềng và tránh đưa cùng một đỉnh vào stack từ nhiều nhánh.

DFS cũng phải đánh dấu đỉnh ngay khi phát hiện và trước khi đi sâu vào nó. Nếu chỉ đánh dấu sau khi xử lý xong, một đỉnh có thể được phát hiện từ nhiều nhánh đang mở và được xử lý lặp lại.

## 5. Cài đặt một BFS `Iterator` cho đồ thị

Có thể đóng gói trạng thái duyệt BFS vào một iterator. Iterator giữ hàng đợi các đỉnh chờ xử lý và tập `visited` riêng. Ví dụ dưới đây dùng `LinkedHashMap` và `LinkedHashSet` để giữ thứ tự thêm cạnh, giúp kết quả dễ dự đoán khi học và kiểm thử.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collection;
import java.util.ConcurrentModificationException;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

public final class Graph<V> {
    private final Map<V, Set<V>> outgoing = new LinkedHashMap<>();
    private int modCount;

    public void addVertex(V vertex) {
        Objects.requireNonNull(vertex, "vertex");
        if (!outgoing.containsKey(vertex)) {
            outgoing.put(vertex, new LinkedHashSet<>());
            modCount++;
        }
    }

    public void addDirectedEdge(V from, V to) {
        addVertex(from);
        addVertex(to);
        if (outgoing.get(from).add(to)) {
            modCount++;
        }
    }

    public void addUndirectedEdge(V first, V second) {
        addDirectedEdge(first, second);
        addDirectedEdge(second, first);
    }

    public Iterator<V> breadthFirstIterator(V start) {
        Objects.requireNonNull(start, "start");
        if (!outgoing.containsKey(start)) {
            throw new IllegalArgumentException("Unknown start vertex: " + start);
        }

        return new Iterator<V>() {
            private final Queue<V> pending = new ArrayDeque<>();
            private final Set<V> visited = new HashSet<>();
            private final int expectedModCount = modCount;

            {
                visited.add(start);
                pending.add(start);
            }

            private void checkForComodification() {
                if (modCount != expectedModCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return !pending.isEmpty();
            }

            @Override
            public V next() {
                checkForComodification();
                if (pending.isEmpty()) {
                    throw new NoSuchElementException();
                }

                V current = pending.remove();
                for (V neighbor : outgoing.get(current)) {
                    if (visited.add(neighbor)) {
                        pending.add(neighbor);
                    }
                }
                return current;
            }
        };
    }

    public Iterable<V> breadthFirst(V start) {
        return () -> breadthFirstIterator(start);
    }

    public List<V> depthFirstOrder(V start) {
        Objects.requireNonNull(start, "start");
        if (!outgoing.containsKey(start)) {
            throw new IllegalArgumentException("Unknown start vertex: " + start);
        }

        Set<V> visited = new HashSet<>();
        List<V> order = new ArrayList<>();
        visited.add(start);
        order.add(start);
        Deque<Iterator<V>> frames = new ArrayDeque<>();
        frames.push(outgoing.get(start).iterator());

        while (!frames.isEmpty()) {
            Iterator<V> neighbors = frames.peek();
            if (!neighbors.hasNext()) {
                frames.pop();
                continue;
            }

            V neighbor = neighbors.next();
            if (visited.add(neighbor)) {
                order.add(neighbor);
                frames.push(outgoing.get(neighbor).iterator());
            }
        }
        return order;
    }
}
```

Iterator chỉ duyệt các đỉnh có thể đi tới từ `start`. Nếu đồ thị có nhiều thành phần liên thông, các đỉnh không thể đi tới từ `start` sẽ không xuất hiện trong lượt duyệt này. Muốn duyệt toàn bộ đồ thị, cần một vòng lặp ngoài chọn từng đỉnh chưa thăm làm gốc mới và dùng chung tập `visited` cho cả rừng duyệt.

`breadthFirst()` trả về `Iterable`, nên mỗi lần gọi `iterator()` tạo một lượt BFS mới với queue và `visited` riêng. Hai iterator có thể bắt đầu ở cùng đỉnh mà không chia sẻ trạng thái duyệt. Tuy vậy, cả hai vẫn tham chiếu đến cùng `Graph`; nếu graph thay đổi cấu trúc trong khi iterator đang chạy, ví dụ này dùng `modCount` để phát hiện và ném `ConcurrentModificationException` theo kiểu fail-fast best-effort. `modCount` không phải khóa đồng bộ và không làm `Graph` an toàn khi nhiều luồng cùng truy cập; nếu cần đồng thời, phải đồng bộ hóa hoặc dùng cấu trúc dữ liệu có chính sách đồng thời phù hợp.

## 6. Đồ thị có hướng, vô hướng và các trường hợp đặc biệt

Tập `visited` dùng được cho cả đồ thị có hướng lẫn vô hướng. Sự khác nhau nằm ở cách lưu cạnh:

- Đồ thị có hướng lưu cạnh `u -> v` mà không tự động có cạnh `v -> u`.
- Đồ thị vô hướng thường lưu hai chiều `u -> v` và `v -> u`.

Trong đồ thị vô hướng, khi duyệt từ `A` sang `B`, danh sách láng giềng của `B` lại chứa `A`. Vì `A` đã được đánh dấu, thuật toán bỏ qua cạnh quay lại đó. Đây là hành vi bình thường, không phải lỗi.

Các trường hợp cần chú ý:

| Trường hợp | Hành vi của `visited` |
| --- | --- |
| Chu trình dài nhiều đỉnh | Đỉnh bắt đầu đã thăm nên cạnh quay về bị bỏ qua |
| Self-loop `A -> A` | `A` đã thăm trước khi xét láng giềng nên không được xếp hàng lần nữa |
| Hai cạnh cùng hướng đến một đỉnh | Lần đầu thêm thành công; lần sau `visited.add()` trả `false` |
| Nhiều nhánh hội tụ tại một đỉnh | Chỉ nhánh phát hiện đầu tiên đưa đỉnh vào queue/stack |
| Đỉnh cô lập | Được duyệt nếu chọn làm điểm bắt đầu |
| Thành phần không liên thông với điểm bắt đầu | Không được duyệt trong một lượt BFS/DFS từ điểm bắt đầu đó |

Trong ví dụ `Graph<V>`, láng giềng được lưu bằng `LinkedHashSet`, nên cạnh trùng lặp không được lưu hai lần. Dù cấu trúc có loại bỏ cạnh trùng, `visited` vẫn cần thiết vì chu trình và nhiều đường đi có thể cùng dẫn đến một đỉnh.

## 7. Duyệt toàn bộ đồ thị có nhiều thành phần

BFS hoặc DFS bắt đầu tại một đỉnh chỉ thăm được thành phần có thể tiếp cận từ đỉnh đó theo hướng cạnh. Nếu muốn xử lý mọi đỉnh, kể cả các thành phần rời nhau, cần một vòng lặp ngoài:

```java
import java.util.ArrayList;
import java.util.ArrayDeque;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.Set;

static <V> List<V> breadthFirstForest(
        Map<V, ? extends Collection<V>> graph) {

    Set<V> visited = new HashSet<>();
    List<V> order = new ArrayList<>();

    for (V root : graph.keySet()) {
        if (!visited.add(root)) {
            continue;
        }

        Queue<V> queue = new ArrayDeque<>();
        queue.add(root);

        while (!queue.isEmpty()) {
            V current = queue.remove();
            order.add(current);

            Collection<? extends V> neighbors = graph.get(current);
            if (neighbors != null) {
                for (V neighbor : neighbors) {
                    if (visited.add(neighbor)) {
                        queue.add(neighbor);
                    }
                }
            }
        }
    }

    return order;
}
```

Điểm quan trọng là `visited` được tạo một lần bên ngoài vòng lặp gốc và dùng chung cho mọi thành phần. Nếu tạo lại `visited` cho mỗi root, các đỉnh đã thăm ở thành phần trước có thể bị xử lý lại khi gặp qua một cạnh hoặc dữ liệu không nhất quán.

Với đồ thị có hướng, “thành phần” ở đây có nghĩa là vùng có thể tiếp cận theo chiều cạnh từ mỗi root chưa thăm; nó không nhất thiết là thành phần liên thông mạnh. Nếu bài toán cần thành phần liên thông mạnh, cần thuật toán chuyên biệt như Kosaraju hoặc Tarjan.

## 8. Duyệt đồ thị không đồng nghĩa với phát hiện chu trình

Tập `visited` đủ để tránh xử lý lặp trong BFS/DFS. Nhưng chỉ một tập boolean đã thăm không đủ để xác định chính xác một cạnh có tạo chu trình trong mọi loại đồ thị.

Với đồ thị có hướng, thuật toán phát hiện chu trình DFS thường dùng ba trạng thái:

- `WHITE`: chưa được phát hiện.
- `GRAY`: đang nằm trên đường DFS hiện tại.
- `BLACK`: đã duyệt xong mọi cạnh đi ra.

Gặp cạnh từ một đỉnh đang xét đến đỉnh `GRAY` là dấu hiệu có back edge và có chu trình có hướng. Gặp đỉnh `BLACK` chỉ cho biết đỉnh đó đã hoàn tất; cạnh này không tự chứng minh chu trình.

Với đồ thị vô hướng, khi duyệt một cạnh đến đỉnh đã thăm, cần phân biệt cạnh quay lại cha trực tiếp với cạnh nối đến một đỉnh đã thăm khác. Có thể lưu `parent` để bỏ qua cạnh ngược về cha; cạnh đến một đỉnh đã thăm không phải cha có thể chứng minh chu trình.

Hãy xác định rõ mục tiêu:

| Mục tiêu | Trạng thái cần thiết |
| --- | --- |
| Duyệt mỗi đỉnh tối đa một lần | Tập `visited` |
| Tìm đường đi ngắn nhất theo số cạnh trong đồ thị không trọng số | BFS với `visited` và `parent` |
| Phát hiện chu trình trong đồ thị có hướng | Trạng thái DFS ba màu hoặc tập recursion stack |
| Phát hiện chu trình trong đồ thị vô hướng | `visited` kết hợp `parent` |

## 9. Độ phức tạp và lựa chọn cấu trúc dữ liệu

Với biểu diễn danh sách kề và tập `visited` dựa trên hash, BFS và DFS xử lý mỗi đỉnh có thể tiếp cận một lần và xét mỗi cạnh một số lần hằng số:

- Thời gian: O(V + E), với `V` là số đỉnh và `E` là số cạnh trong phần đồ thị được duyệt.
- Bộ nhớ phụ: O(V) cho `visited` và queue/stack trong trường hợp xấu nhất.

`HashSet` cung cấp kiểm tra và thêm trung bình O(1), giả định `hashCode()` phân bố hợp lý. `TreeSet` có thể dùng nếu cần thứ tự sắp xếp, nhưng thao tác thêm/kiểm tra thường O(log V). Không nên dùng `List.contains()` cho `visited` trong đồ thị lớn vì mỗi lần kiểm tra có thể O(V), làm tổng thời gian tăng đáng kể.

Các đối tượng dùng làm đỉnh trong `HashSet` và khóa của `Map` cần có `equals()`/`hashCode()` nhất quán và ổn định trong suốt thời gian nằm trong tập/map. Nếu các trường tham gia `hashCode()` thay đổi sau khi thêm đỉnh, `visited.contains()` có thể không tìm thấy đỉnh đã thêm. Có thể dùng ID bất biến làm đại diện đỉnh nếu đối tượng nghiệp vụ mutable.

Ví dụ `Graph<V>` dùng `LinkedHashMap` và `LinkedHashSet` để thứ tự duyệt có thể tái lập. Nếu dùng `HashMap`/`HashSet`, thứ tự láng giềng không được bảo đảm; kiểm thử nên xác nhận tập đỉnh hoặc các thuộc tính cần thiết thay vì phụ thuộc thứ tự không được cam kết.

## 10. Kiểm thử đồ thị có chu trình với JUnit 5

Các kiểm thử quan trọng gồm chu trình, self-loop, hai nhánh hội tụ, nhiều iterator độc lập, đỉnh không thể tiếp cận và thay đổi cấu trúc trong lúc duyệt.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class GraphIteratorTest {
    @Test
    void breadthFirstTerminatesOnDirectedCycle() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("B", "C");
        graph.addDirectedEdge("C", "A");
        graph.addDirectedEdge("C", "D");

        List<String> actual = new ArrayList<>();
        graph.breadthFirst("A").forEach(actual::add);

        assertEquals(Arrays.asList("A", "B", "C", "D"), actual);
        assertEquals(4, actual.size());
    }

    @Test
    void breadthFirstVisitsConvergingVertexOnlyOnce() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("A", "C");
        graph.addDirectedEdge("B", "D");
        graph.addDirectedEdge("C", "D");

        List<String> actual = new ArrayList<>();
        graph.breadthFirst("A").forEach(actual::add);

        assertEquals(Arrays.asList("A", "B", "C", "D"), actual);
        assertEquals(1L, actual.stream().filter("D"::equals).count());
    }

    @Test
    void selfLoopDoesNotRequeueTheSameVertex() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "A");

        Iterator<String> iterator = graph.breadthFirstIterator("A");

        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void undirectedCycleVisitsEachVertexOnce() {
        Graph<Integer> graph = new Graph<>();
        graph.addUndirectedEdge(1, 2);
        graph.addUndirectedEdge(2, 3);
        graph.addUndirectedEdge(3, 1);

        List<Integer> actual = new ArrayList<>();
        graph.breadthFirst(1).forEach(actual::add);

        assertEquals(Arrays.asList(1, 2, 3), actual);
    }

    @Test
    void eachIterableIteratorHasIndependentVisitedState() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("B", "C");

        Iterable<String> traversal = graph.breadthFirst("A");
        Iterator<String> first = traversal.iterator();
        Iterator<String> second = traversal.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void iteratorDetectsStructuralGraphMutation() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        Iterator<String> iterator = graph.breadthFirstIterator("A");

        graph.addDirectedEdge("B", "C");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void unknownStartVertexIsRejected() {
        Graph<String> graph = new Graph<>();
        graph.addVertex("A");

        assertThrows(IllegalArgumentException.class,
            () -> graph.breadthFirstIterator("missing"));
    }

    @Test
    void depthFirstUsesVisitedToTerminateOnCycle() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("A", "C");
        graph.addDirectedEdge("B", "D");
        graph.addDirectedEdge("D", "A");
        graph.addDirectedEdge("C", "D");

        assertEquals(Arrays.asList("A", "B", "D", "C"),
            graph.depthFirstOrder("A"));
    }
}
```

Trong các kiểm thử trên, thứ tự kết quả ổn định vì `Graph` lưu đỉnh và láng giềng bằng các collection có thứ tự chèn. Nếu đổi implementation sang collection không cam kết thứ tự, hãy điều chỉnh kiểm thử để xác nhận tập đỉnh được thăm và mỗi đỉnh xuất hiện đúng một lần.

## 11. Lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Không dùng `visited` | Chu trình có thể làm duyệt vô hạn | Đánh dấu đỉnh khi phát hiện lần đầu |
| Chỉ đánh dấu khi lấy khỏi queue/stack | Một đỉnh có thể được thêm vào nhiều lần | Đánh dấu ngay khi enqueue/push |
| Dùng một `visited` chung cho mọi iterator | Lượt duyệt thứ hai bỏ qua các đỉnh của lượt đầu | Mỗi iterator tạo trạng thái `visited` riêng |
| Tạo lại `visited` cho từng thành phần | Có thể xử lý lại đỉnh đã thăm ở thành phần khác | Dùng một tập chung khi duyệt toàn đồ thị |
| Dùng `List.contains()` cho tập đã thăm | Kiểm tra tuyến tính làm tăng độ phức tạp | Dùng `HashSet` hoặc cấu trúc set phù hợp |
| Nghĩ `visited` đủ để phát hiện mọi chu trình | Phân loại cạnh chu trình trong đồ thị có hướng bị sai | Dùng trạng thái DFS ba màu hoặc recursion stack |
| Dùng đỉnh mutable làm khóa hash | Có thể không tìm lại được đỉnh trong `visited` | Dùng khóa bất biến hoặc giữ `equals/hashCode` ổn định |
| Giả định thứ tự duyệt của `HashSet` | Kiểm thử dễ phụ thuộc thứ tự không được bảo đảm | Dùng collection có thứ tự hoặc kiểm thử không phụ thuộc thứ tự |

Khi duyệt đồ thị có chu trình, hãy đặt `visited` làm trạng thái riêng của mỗi lượt duyệt và đánh dấu đỉnh ngay khi phát hiện trước khi đưa nó vào queue hoặc stack. Cách này bảo đảm mỗi đỉnh chỉ được xử lý một lần, giúp BFS/DFS kết thúc và đạt độ phức tạp O(V + E) với danh sách kề. Nếu mục tiêu là phát hiện chu trình thay vì chỉ duyệt an toàn, cần thêm trạng thái hoặc thông tin cha phù hợp với đồ thị có hướng hay vô hướng.
