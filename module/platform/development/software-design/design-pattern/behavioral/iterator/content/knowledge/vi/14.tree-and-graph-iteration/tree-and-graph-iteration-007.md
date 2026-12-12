# Phân biệt duyệt theo đỉnh, theo cạnh và phần tử trùng trong kết quả

Khi duyệt cây hoặc đồ thị, iterator có thể trả về **đỉnh**, **cạnh** hoặc một kết quả dẫn xuất như đường đi. Ba lựa chọn này mô tả ba đơn vị dữ liệu khác nhau. Duyệt đỉnh trả về các node được thăm; duyệt cạnh trả về các liên kết được xét; còn phần tử trùng trong kết quả có thể là một lần gặp lại cùng một đối tượng hoặc là hai đối tượng khác nhau có cùng giá trị hiển thị.

Để thiết kế iterator đúng, cần xác định rõ đơn vị được nhận diện và quy tắc lặp. Trong đồ thị có chu trình, một đỉnh có thể được gặp từ nhiều cạnh. Trong đa đồ thị, hai cạnh khác nhau có thể nối cùng một cặp đỉnh. Hai đỉnh khác nhau cũng có thể cùng nhãn như `"Kho"`. Nếu chỉ so sánh nhãn hoặc chỉ dùng một tập `visited` chung cho cả đỉnh và cạnh, iterator có thể bỏ mất dữ liệu hợp lệ hoặc trả kết quả lặp ngoài ý muốn.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt iterator trả về đỉnh, cạnh và đường đi.
- Chọn khóa định danh ổn định cho đỉnh và cạnh.
- Dùng tập `visited` để tránh thăm lặp đỉnh trong BFS/DFS trên đồ thị có chu trình.
- Giải thích vì sao hai đỉnh có cùng nhãn vẫn là hai phần tử khác nhau.
- Phân biệt duyệt mỗi cạnh một lần với duyệt mỗi quan hệ kề hoặc mỗi lần gặp cạnh.
- Xử lý cạnh song song, self-loop và đồ thị vô hướng.
- Kiểm thử thứ tự, tính duy nhất và các phần tử trùng hợp lệ trong kết quả.

## Đơn vị mà iterator trả về

Một cấu trúc phân cấp có thể cung cấp nhiều góc nhìn duyệt. Trước khi viết iterator, hãy trả lời câu hỏi: **một lần `next()` đại diện cho điều gì?**

| Chiến lược | Đơn vị trả về | Câu hỏi được trả lời | Ví dụ |
|---|---|---|---|
| Duyệt đỉnh (vertex traversal) | Một đỉnh/node | Những đỉnh nào được thăm và theo thứ tự nào? | BFS từ một đỉnh bắt đầu |
| Duyệt cạnh (edge traversal) | Một cạnh/quan hệ | Những cạnh nào được xét và theo thứ tự nào? | Duyệt toàn bộ cạnh của đồ thị |
| Duyệt đường đi (path traversal) | Một chuỗi đỉnh hoặc cạnh | Có những đường đi nào thỏa điều kiện? | Các đường đi từ A đến D |
| Duyệt cây theo thứ tự | Một node tại mỗi bước | Node xuất hiện theo preorder, inorder hay postorder? | Duyệt cây biểu thức |

Ví dụ đồ thị:

```text
       e1        e3
   A ------> B ------> D
    \                  ^
     \ e2              | e4
      ------> C --------
```

Nếu iterator trả về đỉnh theo BFS từ A, kết quả có thể là `A, B, C, D`. Nếu iterator trả về cạnh theo thứ tự thêm vào, kết quả có thể là `e1, e2, e3, e4`. Hai lượt duyệt có số lượng phần tử và ý nghĩa khác nhau. Không nên đặt tên chung chung như `iterator()` cho mọi chiến lược nếu client không thể biết đơn vị kết quả.

API rõ nghĩa hơn có thể là:

```java
Iterable<Vertex> breadthFirstFrom(String startVertexId);
Iterable<Vertex> depthFirstFrom(String startVertexId);
Iterable<Edge> edges();
Iterable<Edge> outgoingEdgesFrom(String vertexId);
Iterable<Path> pathsFromTo(String startId, String destinationId);
```

Một lớp có thể triển khai `Iterable<Vertex>` nếu thứ tự mặc định của nó là duyệt đỉnh. Các chiến lược khác nên có phương thức đặt tên riêng để người gọi biết `next()` sẽ trả về loại phần tử nào.

## Định danh đỉnh: không đồng nhất nhãn với danh tính

Đỉnh thường có một định danh duy nhất và một nhãn dành cho người dùng. Ví dụ hai kho hàng có thể cùng tên hiển thị `"Kho trung tâm"` nhưng vẫn là hai địa điểm khác nhau:

```text
Vertex(id = "WH-01", label = "Kho trung tâm")
Vertex(id = "WH-02", label = "Kho trung tâm")
```

Nếu `visited` lưu nhãn, khi gặp `WH-01` iterator sẽ đánh dấu `"Kho trung tâm"`; đến `WH-02`, iterator tưởng rằng đã thăm đỉnh này và bỏ qua nó. Đó là lỗi vì nhãn không phải khóa định danh.

Hãy chọn một khóa định danh ổn định, ví dụ `vertexId`, object identity hoặc một khóa miền nghiệp vụ duy nhất. Trong ví dụ của bài, mỗi đỉnh có `id` duy nhất và `visited` lưu ID:

```java
Set<String> visitedVertexIds = new HashSet<>();
```

Nếu dùng object làm phần tử của `HashSet`, cần định nghĩa `equals()` và `hashCode()` theo danh tính đỉnh. Không nên để equality chỉ dựa vào `label` khi nhãn có thể trùng. Cũng không nên thay đổi trường tham gia `equals()`/`hashCode()` trong lúc object đang nằm trong hash-based set.

## Duyệt đỉnh trên đồ thị có chu trình

Với cây thông thường, mỗi node có một đường đi duy nhất từ root và không có chu trình. Khi chuyển sang đồ thị, có thể có chu trình, cạnh ngược hoặc nhiều đường dẫn cùng dẫn đến một đỉnh. Nếu không theo dõi các đỉnh đã thăm, BFS hoặc DFS có thể lặp vô hạn hoặc trả cùng một đỉnh nhiều lần.

BFS dùng hàng đợi; DFS thường dùng stack hoặc lời gọi đệ quy. Cả hai thường duy trì `visited` theo ID đỉnh:

```mermaid
flowchart TD
    A[Đưa đỉnh bắt đầu vào frontier] --> B[Lấy đỉnh kế tiếp]
    B --> C{Đỉnh đã được thăm?}
    C -->|Có| B
    C -->|Không| D[Đánh dấu ID đã thăm]
    D --> E[Trả đỉnh cho client]
    E --> F[Xét các đỉnh kề]
    F --> G{Đỉnh kề chưa thăm?}
    G -->|Có| H[Đưa vào frontier]
    G -->|Không| I[Bỏ qua lần gặp này]
    H --> J{Frontier còn phần tử?}
    I --> J
    J -->|Có| B
    J -->|Không| K[Kết thúc]
```

Đánh dấu `visited` khi đưa đỉnh vào frontier thường tránh enqueue cùng một đỉnh nhiều lần từ các cạnh khác nhau. Nếu chỉ đánh dấu khi lấy ra khỏi queue, nhiều đỉnh cha có thể cùng enqueue một đỉnh trước khi nó được xử lý. Kết quả cuối có thể vẫn lọc được trùng, nhưng frontier phình to và cần thêm kiểm tra.

Với iterator BFS, trạng thái như queue và `visited` thuộc về **một iterator cụ thể**. Hai lần gọi `breadthFirstFrom("A").iterator()` phải có hai tập trạng thái độc lập nếu API hứa hỗ trợ nhiều lượt duyệt. Không đặt `visited` thành field dùng chung của graph nếu mỗi client cần lượt duyệt riêng.

## Duyệt cạnh: một lần mỗi cạnh hay một lần mỗi đầu mút?

Trong đồ thị có hướng, cạnh `A -> B` là một đối tượng quan hệ có hướng từ A đến B. Trong đồ thị vô hướng, một cạnh nối A và B thường được lưu trong danh sách kề của cả hai đầu mút. Vì vậy, khi duyệt danh sách kề của mọi đỉnh, cùng một cạnh vật lý có thể được gặp hai lần: một lần từ A và một lần từ B.

Phải xác định rõ hợp đồng cạnh:

- **Mỗi cạnh một lần:** kết quả có đúng một phần tử cho mỗi đối tượng cạnh trong đồ thị. Dùng `edgeId` để nhận diện.
- **Mỗi lần gặp cạnh từ danh sách kề:** kết quả biểu diễn từng quan hệ kề được quan sát. Với đồ thị vô hướng, một cạnh có thể xuất hiện từ hai đầu mút.
- **Mỗi cạnh đi ra từ một đỉnh:** kết quả chỉ gồm các cạnh có nguồn là đỉnh đang xét; đây là góc nhìn adjacency, không phải toàn bộ cạnh của đồ thị.

### Cạnh song song

Đa đồ thị có thể có hai cạnh khác nhau nối cùng A và B:

```text
        e1
    A ======> B
        e2
```

Hai cạnh này có cùng `from` và `to`, nhưng là hai quan hệ riêng, có thể có trọng số hoặc loại khác nhau. Nếu `visitedEdges` chỉ lưu cặp `(fromId, toId)`, iterator sẽ gộp e1 và e2 thành một. Nếu hợp đồng là duyệt từng cạnh, hãy lưu `edgeId` duy nhất.

### Self-loop

Self-loop là cạnh nối một đỉnh với chính nó, ví dụ `A -> A`. Trong đồ thị có hướng, nó là một cạnh hợp lệ. Trong đồ thị vô hướng được biểu diễn bằng danh sách kề, cần quyết định self-loop xuất hiện một lần hay theo số lần liên kết được lưu. Dùng edge ID và quy tắc lưu trữ nhất quán giúp tránh vô tình đếm hai lần.

### Đồ thị vô hướng

Nếu một cạnh vô hướng được lưu bằng một object `Edge` duy nhất và tham chiếu đó được đưa vào danh sách kề của cả hai đầu mút, iterator toàn cục qua danh sách cạnh chính có thể trả cạnh đúng một lần. Nếu thuật toán duyệt qua adjacency list của từng đỉnh, hãy dùng `seenEdgeIds` khi muốn mỗi cạnh xuất hiện một lần:

```java
List<Edge> uniqueEdges = new ArrayList<>();
for (Edge edge : adjacencyEdges) {
    if (seenEdgeIds.add(edge.id())) {
        uniqueEdges.add(edge);
    }
}
```

Nếu mục tiêu là trả mỗi incidence (mối quan hệ giữa đỉnh và cạnh) thì không loại bỏ lần gặp thứ hai. Khi đó kiểu kết quả nên biểu diễn cả đỉnh đang xét và cạnh, để hai lần gặp có ý nghĩa rõ ràng.

## Phần tử trùng trong kết quả có thể hợp lệ

Từ “trùng” có ít nhất ba nghĩa khác nhau:

1. **Lặp cùng một định danh:** cùng một đỉnh được gặp lại do chu trình hoặc nhiều đường dẫn. Với BFS/DFS duyệt mỗi đỉnh một lần, thường phải loại bỏ lần gặp này bằng `visitedVertexIds`.
2. **Khác định danh, cùng giá trị hiển thị:** hai đỉnh khác nhau có cùng nhãn, hoặc hai cạnh khác nhau có cùng cặp đầu mút. Đây là các phần tử khác nhau và thường phải giữ lại.
3. **Lặp vị trí trong một đường đi:** một walk có thể đi qua cùng đỉnh nhiều lần. Nếu API liệt kê walk, việc lặp đỉnh là một phần của kết quả; không được dùng visited toàn cục để xóa nó nếu điều đó làm thay đổi định nghĩa walk.

Ví dụ hai đỉnh có cùng label:

```java
List<String> labels = List.of("Kho", "Kho", "Cửa hàng");
```

Hai giá trị `"Kho"` trong kết quả không nhất thiết là lỗi. Chúng có thể đến từ hai vertex ID khác nhau. Nếu client cần hiển thị tên, hãy trả `Vertex` hoặc một projection có cả ID và label thay vì chỉ trả label rồi dùng `Set<String>` để khử trùng.

Hãy ghi rõ chính sách trong tên và tài liệu API:

| API | Chính sách trùng phù hợp |
|---|---|
| `breadthFirstFrom(start)` | Mỗi vertex ID tối đa một lần trong một lượt duyệt |
| `edges()` | Mỗi edge ID một lần; cạnh song song vẫn là phần tử riêng |
| `outgoingEdgesFrom(v)` | Mỗi cạnh đi ra được lưu tại v một lần theo cấu trúc adjacency |
| `allWalksFromTo(a, b)` | Có thể lặp vertex nếu walk cho phép; cần giới hạn độ dài hoặc điều kiện kết thúc |
| `simplePathsFromTo(a, b)` | Không lặp vertex trong từng path, nhưng các path khác nhau có thể cùng chứa một vertex |

## Ví dụ Java: đồ thị có hướng và iterator BFS

Ví dụ sau dùng Java 17. Mỗi đỉnh có ID duy nhất và label; mỗi cạnh có ID duy nhất. Đồ thị giữ danh sách cạnh theo thứ tự thêm vào và danh sách cạnh đi ra theo từng đỉnh. `breadthFirstFrom()` trả về `Iterable<Vertex>`; mỗi lần gọi `iterator()` tạo queue và tập visited mới.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

public final class DirectedGraph {
    public record Vertex(String id, String label) { }
    public record Edge(String id, Vertex from, Vertex to) { }

    private final Map<String, Vertex> vertices = new LinkedHashMap<>();
    private final Map<String, List<Edge>> outgoing = new LinkedHashMap<>();
    private final List<Edge> allEdges = new ArrayList<>();
    private final Set<String> edgeIds = new HashSet<>();

    public Vertex addVertex(String id, String label) {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(label, "label");
        if (vertices.containsKey(id)) {
            throw new IllegalArgumentException("Vertex ID đã tồn tại: " + id);
        }

        Vertex vertex = new Vertex(id, label);
        vertices.put(id, vertex);
        outgoing.put(id, new ArrayList<>());
        return vertex;
    }

    public Edge addEdge(String id, String fromId, String toId) {
        Objects.requireNonNull(id, "id");
        if (edgeIds.contains(id)) {
            throw new IllegalArgumentException("Edge ID đã tồn tại: " + id);
        }

        Vertex from = requireVertex(fromId);
        Vertex to = requireVertex(toId);
        Edge edge = new Edge(id, from, to);
        edgeIds.add(id);
        allEdges.add(edge);
        outgoing.get(fromId).add(edge);
        return edge;
    }

    public Iterable<Vertex> breadthFirstFrom(String startId) {
        Vertex start = requireVertex(startId);
        return () -> new Iterator<>() {
            private final Queue<Vertex> pending = new ArrayDeque<>();
            private final Set<String> visitedVertexIds = new HashSet<>();

            {
                pending.add(start);
                visitedVertexIds.add(start.id());
            }

            @Override
            public boolean hasNext() {
                return !pending.isEmpty();
            }

            @Override
            public Vertex next() {
                if (pending.isEmpty()) {
                    throw new NoSuchElementException();
                }

                Vertex current = pending.remove();
                for (Edge edge : outgoing.get(current.id())) {
                    Vertex neighbor = edge.to();
                    if (visitedVertexIds.add(neighbor.id())) {
                        pending.add(neighbor);
                    }
                }
                return current;
            }
        };
    }

    public Iterable<Edge> edges() {
        return () -> Collections.unmodifiableList(allEdges).iterator();
    }

    public Iterable<Edge> outgoingEdgesFrom(String vertexId) {
        List<Edge> edges = outgoing.get(requireVertex(vertexId).id());
        return () -> Collections.unmodifiableList(edges).iterator();
    }

    private Vertex requireVertex(String id) {
        Vertex vertex = vertices.get(id);
        if (vertex == null) {
            throw new IllegalArgumentException("Không có vertex: " + id);
        }
        return vertex;
    }
}
```

### Vì sao BFS dùng vertex ID?

Trong `breadthFirstFrom()`, tập `visitedVertexIds` lưu ID chứ không lưu label. Khi gặp hai đỉnh khác nhau có cùng label, cả hai ID vẫn được thêm vào tập và cả hai đỉnh đều được trả về. Khi có chu trình quay lại đỉnh đã thăm, `visitedVertexIds.add()` trả `false`, nên đỉnh đó không bị đưa vào queue lần thứ hai.

### Vì sao iterator cạnh không dùng visited vertex?

`edges()` trả các cạnh trong danh sách toàn cục `allEdges`. Hai cạnh song song có ID khác nhau vẫn được trả riêng. Dùng `visitedVertexIds` để lọc cạnh sẽ sai vì hai cạnh có thể cùng nối hai đỉnh đã thăm nhưng vẫn là hai quan hệ khác nhau.

`outgoingEdgesFrom(vertexId)` trả các cạnh đi ra từ một đỉnh theo thứ tự thêm vào. Nếu đồ thị vô hướng được cài đặt bằng cách gắn cùng một edge object vào adjacency list của hai đầu mút, một lượt duyệt adjacency toàn cục cần chính sách riêng để xác định có lọc edge ID hay giữ từng incidence.

Ví dụ trên giả định cấu trúc đồ thị không thay đổi trong khi iterator đang chạy. Nếu ứng dụng cần sửa đồ thị trong lúc duyệt, phải bổ sung hợp đồng fail-fast, snapshot hoặc đồng bộ hóa; các iterator trên danh sách nền hiện tại không tự cung cấp bảo đảm an toàn luồng.

## Kiểm thử bằng JUnit 5

Các kiểm thử nên xác nhận riêng thứ tự đỉnh, tính duy nhất theo ID, việc giữ nhãn trùng hợp lệ, và việc không gộp cạnh song song:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DirectedGraphTest {
    private DirectedGraph sampleGraph() {
        DirectedGraph graph = new DirectedGraph();
        graph.addVertex("A", "Trung tâm");
        graph.addVertex("B", "Kho");
        graph.addVertex("C", "Kho"); // Nhãn trùng, ID khác.
        graph.addVertex("D", "Cửa hàng");
        graph.addEdge("e1", "A", "B");
        graph.addEdge("e2", "A", "C");
        graph.addEdge("e3", "B", "D");
        graph.addEdge("e4", "C", "D");
        graph.addEdge("e5", "D", "A"); // Chu trình quay về A.
        return graph;
    }

    @Test
    void breadthFirstVisitsEachVertexIdOnce() {
        DirectedGraph graph = sampleGraph();
        List<String> ids = new ArrayList<>();

        for (DirectedGraph.Vertex vertex : graph.breadthFirstFrom("A")) {
            ids.add(vertex.id());
        }

        assertEquals(List.of("A", "B", "C", "D"), ids);
    }

    @Test
    void differentVerticesWithSameLabelAreBothReturned() {
        DirectedGraph graph = sampleGraph();
        List<String> labels = new ArrayList<>();

        graph.breadthFirstFrom("A").forEach(v -> labels.add(v.label()));

        assertEquals(List.of("Trung tâm", "Kho", "Kho", "Cửa hàng"), labels);
    }

    @Test
    void edgeIterationKeepsParallelEdgesDistinct() {
        DirectedGraph graph = new DirectedGraph();
        graph.addVertex("A", "A");
        graph.addVertex("B", "B");
        graph.addEdge("road-1", "A", "B");
        graph.addEdge("road-2", "A", "B");

        List<String> edgeIds = new ArrayList<>();
        graph.edges().forEach(edge -> edgeIds.add(edge.id()));

        assertEquals(List.of("road-1", "road-2"), edgeIds);
    }

    @Test
    void eachBreadthFirstIteratorHasIndependentState() {
        DirectedGraph graph = sampleGraph();
        Iterator<DirectedGraph.Vertex> first = graph.breadthFirstFrom("A").iterator();
        Iterator<DirectedGraph.Vertex> second = graph.breadthFirstFrom("A").iterator();

        assertEquals("A", first.next().id());
        assertEquals("A", second.next().id());
        assertEquals("B", first.next().id());
        assertEquals("B", second.next().id());
    }

    @Test
    void isolatedStartVertexIsStillVisited() {
        DirectedGraph graph = new DirectedGraph();
        graph.addVertex("solo", "Đỉnh độc lập");

        List<String> ids = new ArrayList<>();
        graph.breadthFirstFrom("solo").forEach(v -> ids.add(v.id()));

        assertEquals(List.of("solo"), ids);
    }

    @Test
    void nextAfterTraversalEndsThrowsNoSuchElementException() {
        DirectedGraph graph = new DirectedGraph();
        graph.addVertex("solo", "Đỉnh độc lập");
        Iterator<DirectedGraph.Vertex> iterator = graph.breadthFirstFrom("solo").iterator();

        assertEquals("solo", iterator.next().id());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Các kiểm thử trên phân biệt hai tình huống thường bị nhầm: cùng một đỉnh được gặp lại do chu trình phải được lọc theo ID trong BFS; hai đỉnh khác ID nhưng cùng label vẫn phải xuất hiện thành hai phần tử. Tương tự, hai cạnh song song có ID khác nhau phải được giữ lại khi hợp đồng là duyệt từng cạnh.

## Lỗi thiết kế thường gặp

- **Dùng label làm khóa visited:** hai đỉnh khác nhau có cùng nhãn bị gộp thành một.
- **Dùng visited vertex để lọc edge:** các cạnh hợp lệ giữa những đỉnh đã thăm có thể bị bỏ qua.
- **Chỉ dùng cặp đầu mút làm edge ID:** cạnh song song bị gộp, dù chúng có ý nghĩa riêng.
- **Không có visited khi duyệt đồ thị có chu trình:** BFS/DFS có thể lặp vô hạn hoặc trả một đỉnh nhiều lần.
- **Dùng visited toàn cục cho path traversal:** có thể loại bỏ các đường đi hợp lệ vì mỗi đường đi có trạng thái và quy tắc lặp riêng.
- **Không xác định cạnh vô hướng xuất hiện bao nhiêu lần:** một edge object có thể được nhìn thấy từ cả hai danh sách kề.
- **Chia sẻ queue hoặc visited giữa các iterator:** hai client làm thay đổi trạng thái duyệt của nhau.
- **Không mô tả thứ tự:** BFS, DFS và thứ tự thêm cạnh cho kết quả khác nhau; API phải công bố chiến lược.
- **Sửa graph trong lúc iterator chạy mà không có hợp đồng:** iterator có thể quan sát cấu trúc không nhất quán hoặc nhận lỗi từ collection nền.

## Ghi nhớ

Hãy xác định iterator trả về đỉnh, cạnh hay đường đi trước khi chọn cấu trúc trạng thái. Duyệt đỉnh trên đồ thị có chu trình thường dùng `visitedVertexIds` để trả mỗi đỉnh một lần; duyệt cạnh dùng `edgeId` để giữ riêng cạnh song song và kiểm soát việc gặp lại cùng cạnh từ nhiều danh sách kề. Hai đỉnh có cùng label vẫn là hai phần tử khác nhau nếu ID khác nhau. Chính sách loại bỏ trùng phải dựa trên danh tính của đơn vị duyệt và mục tiêu của API, không dựa trên chuỗi hiển thị.
