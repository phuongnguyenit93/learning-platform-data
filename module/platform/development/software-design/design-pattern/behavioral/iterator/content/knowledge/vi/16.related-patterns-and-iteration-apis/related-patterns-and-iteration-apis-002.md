# Iterator và Strategy khi thay đổi thuật toán hoặc thứ tự duyệt

Iterator và Strategy giải quyết hai phần khác nhau của một bài toán duyệt. Iterator quản lý tiến trình của một lượt duyệt: phần tử tiếp theo là gì, còn phần tử hay không và trạng thái cursor hiện tại. Strategy đóng gói thuật toán hoặc quy tắc lựa chọn có thể thay thế: duyệt theo chiều rộng hay chiều sâu, ưu tiên nhánh nào trước hoặc sắp xếp các phần tử kề theo tiêu chí nào.

Khi kết hợp hai mẫu, collection giữ dữ liệu và cung cấp điểm bắt đầu; Strategy quyết định cách khám phá dữ liệu; Iterator giữ trạng thái của một lượt chạy cụ thể. Nhờ vậy, ứng dụng có thể đổi thuật toán hoặc thứ tự duyệt mà không phải tạo một lớp collection riêng cho từng biến thể và không buộc client quản lý queue, stack hay cursor.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm của Iterator và Strategy trong một API duyệt.
- Nhận biết khi nào thuật toán duyệt hoặc thứ tự phần tử nên được đóng gói thành Strategy.
- Thiết kế giao diện Strategy tạo một Iterator mới cho mỗi lượt duyệt.
- Cài đặt BFS và DFS trên cùng một đồ thị mà không thay đổi mô hình dữ liệu.
- Tách thuật toán khám phá khỏi chính sách sắp xếp các đỉnh kề.
- Giải thích tính độc lập trạng thái giữa các iterator và những rủi ro khi Strategy có trạng thái dùng chung.
- Kiểm thử thứ tự, tính tái sử dụng và các trường hợp biên bằng JUnit 5.

## Hai mẫu giải quyết hai trách nhiệm khác nhau

**Iterator** cung cấp cách truy cập tuần tự các phần tử mà không để lộ cấu trúc lưu trữ. Một iterator cụ thể giữ trạng thái riêng như queue, stack, cursor, tập đỉnh đã thăm hoặc phần tử kế tiếp đã chuẩn bị. Client thường chỉ cần `hasNext()` và `next()`.

**Strategy** đóng gói một thuật toán hoặc quy tắc có thể thay thế trong cùng một ngữ cảnh. Client hoặc cấu hình ứng dụng chọn Strategy; đối tượng sử dụng Strategy gọi nó thông qua một interface ổn định. Trong bài toán duyệt đồ thị, Strategy có thể chọn BFS, DFS hoặc một cách ưu tiên đỉnh kề.

| Thành phần | Trách nhiệm | Ví dụ trong duyệt đồ thị |
|---|---|---|
| Graph / collection | Lưu dữ liệu và quan hệ | Danh sách đỉnh, danh sách cạnh đi ra |
| Strategy | Chọn thuật toán hoặc quy tắc duyệt | BFS, DFS, ưu tiên đỉnh kề theo tên |
| Iterator | Thực hiện một lượt duyệt cụ thể | Queue, stack, visited của lượt hiện tại |
| Client | Tiêu thụ kết quả | In đỉnh, tính toán, dựng báo cáo |

Có thể hình dung quan hệ như sau:

```mermaid
flowchart LR
    C[Client] -->|yêu cầu lượt duyệt| G[Graph]
    G -->|nhận Strategy| S[Traversal Strategy]
    S -->|tạo iterator mới| I[Iterator]
    I -->|hasNext / next| C
    I -->|đọc quan hệ| G
```

Iterator không nhất thiết phải biết client muốn BFS hay DFS. Nó chỉ cung cấp giao diện tiêu thụ phần tử. Strategy không nhất thiết phải giữ cursor dùng chung; nó tạo một iterator mang trạng thái riêng cho lượt chạy. Đây là ranh giới giúp thay đổi thuật toán mà vẫn giữ cách client đọc kết quả.

## Khi nào nên dùng Strategy cho thuật toán duyệt?

Không phải mọi collection đều cần Strategy. Nếu một collection luôn có đúng một thứ tự duyệt tự nhiên và không có yêu cầu thay đổi thuật toán, triển khai `Iterable<T>` với một iterator mặc định thường đơn giản và dễ hiểu hơn.

Strategy hữu ích khi có ít nhất một trong các tình huống sau:

- Ứng dụng cần chọn BFS hoặc DFS tùy mục đích, nhưng vẫn muốn dùng chung graph.
- Thuật toán duyệt có thể thay đổi theo cấu hình, loại dữ liệu hoặc yêu cầu hiệu năng.
- Nhiều client cần cùng một giao diện nhưng chọn thứ tự duyệt khác nhau.
- Muốn kiểm thử thuật toán riêng mà không thay đổi collection hoặc mã xử lý kết quả.
- Cần kết hợp thuật toán khám phá với một chính sách thứ tự láng giềng có thể thay thế.

Ví dụ: tìm các node ở gần điểm bắt đầu thường phù hợp với BFS; phân tích nhánh sâu hoặc duyệt cấu trúc theo chiều sâu có thể dùng DFS. Cả hai thao tác trên cùng một đồ thị nhưng cho thứ tự kết quả khác nhau.

Không nên tạo Strategy chỉ để bọc một dòng code cố định mà không có biến thể thực tế. Một interface không đem lại lợi ích nếu không có khả năng thay thế, cấu hình hoặc kiểm thử độc lập đáng kể.

## Thiết kế giao diện TraversalStrategy

Một Strategy nên tạo iterator cho một điểm bắt đầu cụ thể:

```java
public interface TraversalStrategy<V> {
    Iterator<V> createIterator(DirectedGraph<V> graph, V start);
}
```

Ngữ nghĩa quan trọng của phương thức này là **mỗi lần gọi phải tạo một iterator mới**. Queue, stack, visited và các trạng thái tiến trình thuộc về iterator được tạo ra, không thuộc về Strategy dùng chung giữa nhiều client.

Collection có thể cung cấp một phương thức trả về `Iterable<V>`:

```java
public Iterable<V> traverseFrom(V start, TraversalStrategy<V> strategy) {
    requireVertex(start);
    Objects.requireNonNull(strategy, "strategy");
    return () -> strategy.createIterator(this, start);
}
```

Đoạn mã tạo một `Iterable` có thể yêu cầu iterator mới mỗi khi client gọi `iterator()`. Strategy được chọn tại thời điểm gọi `traverseFrom`, còn tiến trình thực tế bắt đầu khi `iterator()` được gọi. Điều này cho phép cùng một `Iterable` được duyệt lại nếu Strategy tuân thủ hợp đồng tạo trạng thái mới.

Có thể chọn Strategy ngay tại nơi gọi:

```java
Iterable<String> traversal = graph.traverseFrom(
        "A", new BreadthFirstStrategy<>());

for (String vertexId : traversal) {
    System.out.println(vertexId);
}
```

Client không cần biết BFS dùng queue hay DFS dùng stack. Nếu cần thay thuật toán, chỉ thay Strategy:

```java
Iterable<String> traversal = graph.traverseFrom(
        "A", new DepthFirstStrategy<>());
```

## Tách thuật toán khỏi thứ tự duyệt láng giềng

Thuật toán BFS xác định cách xử lý theo từng lớp khoảng cách; DFS ưu tiên đi sâu trước khi quay lui. Tuy nhiên, cả hai vẫn cần một quy tắc để quyết định xét các đỉnh kề theo thứ tự nào.

Ví dụ một đỉnh A có các láng giềng B, C và D. Nếu danh sách kề giữ thứ tự thêm vào, iterator có thể trả kết quả theo thứ tự đó. Nếu ứng dụng muốn ưu tiên tên tăng dần hoặc ưu tiên theo trọng số, có thể truyền một `Comparator<V>` để sắp xếp bản sao danh sách kề trước khi đưa các phần tử vào frontier.

`Comparator` cũng là một dạng Strategy nhỏ: nó thay thế quy tắc so sánh mà không thay đổi BFS hoặc DFS. Có thể kết hợp hai lựa chọn độc lập:

| Thuật toán | Chính sách láng giềng | Ý nghĩa |
|---|---|---|
| BFS | Thứ tự thêm vào | Duyệt theo lớp, giữ thứ tự cấu trúc |
| BFS | Tên tăng dần | Duyệt theo lớp, trong mỗi lớp ưu tiên tên nhỏ hơn |
| DFS | Thứ tự thêm vào | Đi sâu theo thứ tự lưu trữ |
| DFS | Tên tăng dần | Đi sâu theo nhánh có tên nhỏ hơn trước |

Khi dùng comparator trong DFS với stack, cần đẩy các láng giềng theo thứ tự ngược để phần tử ưu tiên nhất nằm trên đỉnh stack và được lấy ra trước.

## Ví dụ Java: graph dùng chung với BFS và DFS Strategy

Ví dụ sau dùng Java 17. `DirectedGraph<V>` giữ danh sách kề theo thứ tự thêm vào. `TraversalStrategy<V>` tạo iterator cho một lượt duyệt. Hai Strategy BFS và DFS có thể nhận comparator tùy chọn để sắp xếp láng giềng. Mỗi iterator tạo queue hoặc stack và tập visited riêng.

Để dễ đọc, các kiểu được đặt trong một lớp bao ngoài. Trong dự án thực tế, có thể tách các kiểu `public` thành file riêng.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

public final class TraversalExample {
    public interface TraversalStrategy<V> {
        Iterator<V> createIterator(DirectedGraph<V> graph, V start);
    }

    public static final class DirectedGraph<V> {
        private final Map<V, List<V>> adjacency = new LinkedHashMap<>();

        public void addVertex(V vertex) {
            Objects.requireNonNull(vertex, "vertex");
            adjacency.computeIfAbsent(vertex, ignored -> new ArrayList<>());
        }

        public void addEdge(V from, V to) {
            addVertex(from);
            addVertex(to);
            adjacency.get(from).add(to);
        }

        public Iterable<V> traverseFrom(V start, TraversalStrategy<V> strategy) {
            requireVertex(start);
            Objects.requireNonNull(strategy, "strategy");
            return () -> strategy.createIterator(this, start);
        }

        private void requireVertex(V vertex) {
            if (!adjacency.containsKey(vertex)) {
                throw new IllegalArgumentException("Unknown start vertex: " + vertex);
            }
        }

        private List<V> orderedNeighbors(
                V vertex, Comparator<? super V> comparator) {
            List<V> result = new ArrayList<>(adjacency.get(vertex));
            if (comparator != null) {
                result.sort(comparator);
            }
            return result;
        }
    }

    public static final class BreadthFirstStrategy<V>
            implements TraversalStrategy<V> {
        private final Comparator<? super V> neighborOrder;

        public BreadthFirstStrategy() {
            this(null);
        }

        public BreadthFirstStrategy(Comparator<? super V> neighborOrder) {
            this.neighborOrder = neighborOrder;
        }

        @Override
        public Iterator<V> createIterator(DirectedGraph<V> graph, V start) {
            return new Iterator<>() {
                private final Queue<V> pending = new ArrayDeque<>();
                private final Set<V> visited = new HashSet<>();

                {
                    pending.add(start);
                    visited.add(start);
                }

                @Override
                public boolean hasNext() {
                    return !pending.isEmpty();
                }

                @Override
                public V next() {
                    if (pending.isEmpty()) {
                        throw new NoSuchElementException();
                    }
                    V current = pending.remove();
                    for (V neighbor : graph.orderedNeighbors(current, neighborOrder)) {
                        if (visited.add(neighbor)) {
                            pending.add(neighbor);
                        }
                    }
                    return current;
                }
            };
        }
    }

    public static final class DepthFirstStrategy<V>
            implements TraversalStrategy<V> {
        private final Comparator<? super V> neighborOrder;

        public DepthFirstStrategy() {
            this(null);
        }

        public DepthFirstStrategy(Comparator<? super V> neighborOrder) {
            this.neighborOrder = neighborOrder;
        }

        @Override
        public Iterator<V> createIterator(DirectedGraph<V> graph, V start) {
            return new Iterator<>() {
                private final Deque<V> pending = new ArrayDeque<>();
                private final Set<V> discovered = new HashSet<>();

                {
                    pending.push(start);
                    discovered.add(start);
                }

                @Override
                public boolean hasNext() {
                    return !pending.isEmpty();
                }

                @Override
                public V next() {
                    if (pending.isEmpty()) {
                        throw new NoSuchElementException();
                    }

                    V current = pending.pop();
                    List<V> neighbors = graph.orderedNeighbors(current, neighborOrder);
                    for (int i = neighbors.size() - 1; i >= 0; i--) {
                        V neighbor = neighbors.get(i);
                        if (discovered.add(neighbor)) {
                            pending.push(neighbor);
                        }
                    }
                    return current;
                }
            };
        }
    }
}
```

### Cách hoạt động của BFS Strategy

BFS dùng queue theo nguyên tắc FIFO. Khi tạo iterator, đỉnh bắt đầu được đưa vào queue và đánh dấu visited. Mỗi lần `next()` lấy đỉnh đầu queue, xét các láng giềng theo comparator (nếu có) và thêm những đỉnh chưa thăm vào cuối queue. Nhờ đánh dấu ngay khi enqueue, cùng một đỉnh không bị đưa vào queue nhiều lần qua các cạnh khác nhau.

### Cách hoạt động của DFS Strategy

DFS dùng stack theo nguyên tắc LIFO. Khi trả một đỉnh, iterator đẩy các láng giềng theo thứ tự ngược để láng giềng ưu tiên được pop trước. Tập `discovered` đánh dấu ngay khi đẩy vào stack, vì vậy mỗi đỉnh chỉ được xếp lịch một lần dù có nhiều cạnh cùng dẫn đến nó. Cách này tránh bản ghi trùng trong stack và vẫn xử lý được chu trình.

### Vì sao Strategy không giữ queue hoặc stack?

Các trường `pending` và `visited` nằm trong iterator ẩn danh được tạo bởi `createIterator()`. Strategy chỉ giữ cấu hình bất biến như comparator. Nếu hai client cùng dùng một đối tượng `BreadthFirstStrategy`, mỗi lần gọi `createIterator()` vẫn tạo queue và visited mới. Do đó, một client gọi `next()` không làm thay đổi vị trí của client kia.

## Thứ tự duyệt và tính ổn định

Thứ tự kết quả chỉ ổn định khi các yếu tố liên quan cũng ổn định:

- Thứ tự danh sách kề hoặc comparator xác định thứ tự láng giềng.
- Comparator phải có quy tắc nhất quán; không nên thay đổi kết quả so sánh giữa lúc duyệt.
- Nếu hai phần tử so sánh bằng nhau, thứ tự tương đối phụ thuộc thứ tự đầu vào và cách sắp xếp. Với `List.sort`, phép sắp xếp ổn định giữ thứ tự tương đối của phần tử bằng nhau.
- Graph không nên bị thay đổi trong lúc iterator đang chạy trừ khi API đã định nghĩa rõ live, snapshot hoặc fail-fast behavior.
- Nếu thứ tự là một phần của hợp đồng công khai, cần kiểm thử thứ tự thay vì chỉ kiểm tra tập phần tử.

BFS bảo đảm duyệt theo khoảng cách tính từ đỉnh bắt đầu: các đỉnh cách một cạnh được xử lý trước các đỉnh cách hai cạnh. DFS ưu tiên đi sâu theo một nhánh trước khi quay lại nhánh khác. Comparator chỉ quyết định thứ tự xét các láng giềng trong từng bước; nó không biến BFS thành DFS hoặc ngược lại.

## Chi phí thuật toán

Với danh sách kề, BFS và DFS thường có độ phức tạp thời gian O(V + E), trong đó V là số đỉnh và E là số cạnh có thể được xét từ vùng reachable. Queue/stack và tập visited cần O(V) bộ nhớ trong trường hợp thông thường.

Khi sắp xếp láng giềng tại mỗi đỉnh, chi phí bổ sung phụ thuộc bậc của từng đỉnh. Nếu d(v) là số láng giềng của v, tổng chi phí sắp xếp xấp xỉ tổng của O(d(v) log d(v)) trên các đỉnh được thăm. Có thể chấp nhận chi phí này nếu thứ tự ổn định hoặc ưu tiên nghiệp vụ quan trọng; nếu không, giữ thứ tự lưu trữ có thể rẻ hơn.

Không nên chọn Strategy chỉ dựa trên Big-O. BFS thường cần giữ frontier rộng hơn; DFS có thể dùng ít bộ nhớ frontier hơn trong một số đồ thị nhưng có thể đi sâu vào nhánh không phù hợp trước. Hãy chọn theo câu hỏi nghiệp vụ, kích thước dữ liệu và thứ tự kết quả mong muốn.

## Kiểm thử bằng JUnit 5

Kiểm thử cần xác nhận cùng một graph có thể dùng nhiều Strategy, comparator làm thay đổi thứ tự láng giềng, và iterator tạo ra có trạng thái độc lập:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class TraversalStrategyTest {
    private TraversalExample.DirectedGraph<String> sampleGraph() {
        var graph = new TraversalExample.DirectedGraph<String>();
        graph.addEdge("A", "B");
        graph.addEdge("A", "C");
        graph.addEdge("B", "D");
        graph.addEdge("C", "D");
        graph.addEdge("D", "A");
        return graph;
    }

    private List<String> collect(Iterable<String> values) {
        List<String> result = new ArrayList<>();
        values.forEach(result::add);
        return result;
    }

    @Test
    void bfsAndDfsUseDifferentAlgorithmsOnTheSameGraph() {
        var graph = sampleGraph();

        Iterable<String> bfs = graph.traverseFrom(
                "A", new TraversalExample.BreadthFirstStrategy<>());
        Iterable<String> dfs = graph.traverseFrom(
                "A", new TraversalExample.DepthFirstStrategy<>());

        assertEquals(List.of("A", "B", "C", "D"), collect(bfs));
        assertEquals(List.of("A", "B", "D", "C"), collect(dfs));
    }

    @Test
    void comparatorChangesNeighborOrderWithoutChangingBfs() {
        var graph = new TraversalExample.DirectedGraph<String>();
        graph.addEdge("A", "C");
        graph.addEdge("A", "B");

        Iterable<String> insertionOrder = graph.traverseFrom(
                "A", new TraversalExample.BreadthFirstStrategy<>());
        Iterable<String> alphabetical = graph.traverseFrom(
                "A", new TraversalExample.BreadthFirstStrategy<>(String::compareTo));

        assertEquals(List.of("A", "C", "B"), collect(insertionOrder));
        assertEquals(List.of("A", "B", "C"), collect(alphabetical));
    }

    @Test
    void eachIteratorGetsIndependentTraversalState() {
        var graph = sampleGraph();
        Iterable<String> traversal = graph.traverseFrom(
                "A", new TraversalExample.BreadthFirstStrategy<>());
        Iterator<String> first = traversal.iterator();
        Iterator<String> second = traversal.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void emptyGraphRejectsUnknownStart() {
        var graph = new TraversalExample.DirectedGraph<String>();

        assertThrows(IllegalArgumentException.class,
                () -> graph.traverseFrom(
                        "missing", new TraversalExample.BreadthFirstStrategy<>()));
    }

    @Test
    void isolatedVertexIsReturnedAndThenIteratorEnds() {
        var graph = new TraversalExample.DirectedGraph<String>();
        graph.addVertex("solo");
        Iterator<String> iterator = graph.traverseFrom(
                "solo", new TraversalExample.DepthFirstStrategy<>()).iterator();

        assertTrue(iterator.hasNext());
        assertEquals("solo", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(java.util.NoSuchElementException.class, iterator::next);
    }
}
```

Các kiểm thử này kiểm tra kết quả theo thứ tự, không chỉ so sánh tập phần tử. Test comparator dùng thứ tự thêm vào C rồi B, sau đó dùng thứ tự chữ cái để xác nhận Strategy thay đổi thứ tự mà BFS vẫn giữ quy tắc theo lớp. Test iterator độc lập dùng cùng một `Iterable` và gọi `iterator()` hai lần.

## Những lỗi thiết kế thường gặp

- **Đặt queue hoặc stack trong Strategy dùng chung:** hai lượt duyệt tranh chấp trạng thái và không độc lập.
- **Strategy trả lại cùng một Iterator:** lượt duyệt thứ hai có thể bắt đầu giữa chừng hoặc đã cạn.
- **Để client tự quản lý frontier:** cấu trúc nội bộ bị lộ và mọi client phải biết chi tiết thuật toán.
- **Gộp comparator vào code BFS/DFS:** thay đổi quy tắc thứ tự buộc phải sửa thuật toán thay vì thay một chính sách riêng.
- **Nhầm comparator với thuật toán duyệt:** comparator chỉ sắp xếp láng giềng; BFS/DFS vẫn quyết định cách mở rộng frontier.
- **Đánh dấu visited quá muộn hoặc không nhất quán:** đồ thị có chu trình có thể tạo phần tử lặp hoặc làm frontier phình lớn.
- **Dùng Strategy mutable được chia sẻ:** cấu hình thay đổi giữa lượt duyệt có thể làm thứ tự không ổn định.
- **Không mô tả thứ tự:** client dựa vào kết quả cụ thể nhưng API không cam kết thứ tự nào.
- **Thay graph khi iterator đang chạy:** có thể làm iterator nhìn thấy trạng thái không nhất quán; cần quy định rõ chính sách thay đổi.

## Ghi nhớ

Iterator quản lý trạng thái của một lượt duyệt; Strategy chọn thuật toán hoặc quy tắc thứ tự có thể thay thế. Với graph, có thể dùng cùng một collection và cùng giao diện `Iterable<V>` để cung cấp BFS hoặc DFS. Strategy nên tạo iterator mới, còn queue, stack và visited phải thuộc về iterator đó. Comparator có thể thay đổi thứ tự xét láng giềng mà không thay đổi thuật toán. Hãy chọn Strategy khi ứng dụng thật sự cần biến thể duyệt, công bố rõ thứ tự kết quả và kiểm thử tính độc lập của từng lượt duyệt.
