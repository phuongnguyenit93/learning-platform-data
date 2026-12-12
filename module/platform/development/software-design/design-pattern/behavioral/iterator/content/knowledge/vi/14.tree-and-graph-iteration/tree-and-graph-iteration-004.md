# Ẩn cấu trúc nút và chỉ trả về dữ liệu cần cho mã sử dụng

Khi duyệt cây hoặc đồ thị, cấu trúc bên trong thường gồm các node, liên kết cha-con, cạnh và tập hợp node đã thăm. Mã sử dụng thường chỉ cần giá trị nghiệp vụ như tên phòng ban, mã thành phố hoặc thông tin sản phẩm. Nếu iterator trả trực tiếp đối tượng Node, mọi consumer sẽ phụ thuộc vào cách collection tổ chức liên kết và có thể vô tình sửa cấu trúc nội bộ.

Một thiết kế tốt giữ Node hoặc Vertex ở phạm vi private và cung cấp iterator trả về kiểu dữ liệu mà consumer thực sự cần. Với cây, iterator có thể trả giá trị theo thứ tự preorder hoặc level-order. Với đồ thị, iterator có thể trả các đỉnh đạt được từ một điểm bắt đầu, đồng thời dùng tập visited để tránh lặp vô hạn khi có chu trình.

Đề bài này tập trung vào ranh giới API: **ẩn cấu trúc nút, công bố thứ tự duyệt và chỉ trả dữ liệu cần thiết**. Iterator chịu trách nhiệm đi qua cấu trúc; mã sử dụng không cần biết một phần tử được lưu bằng node nào hoặc có bao nhiêu liên kết.

## Vì sao không nên trả Node ra ngoài?

Giả sử một cây tổ chức lưu node như sau:

~~~text
Node
 ├─ value
 ├─ parent
 └─ children
      ├─ Node
      └─ Node
~~~

Nếu API trả Iterator<Node<Employee>>, consumer phải biết các chi tiết như node.value, node.children hoặc node.parent. Khi thay cây bằng một cấu trúc khác, chẳng hạn mảng liên kết hoặc bảng tra cứu, consumer cũng phải thay đổi theo.

Việc để lộ Node còn tạo ra các rủi ro:

- Consumer có thể thay đổi liên kết cha-con và làm hỏng cây.
- Consumer có thể giữ tham chiếu Node lâu hơn vòng đời của collection.
- Mỗi consumer có thể tự chọn cách duyệt khác nhau và xử lý chu trình không nhất quán.
- Kiểu Node trở thành một phần API công khai, khiến việc thay đổi cấu trúc lưu trữ khó khăn.

Thay vào đó, API nên trả Iterator<T> hoặc Iterable<T>:

~~~java
for (Employee employee : organization.employeesPreOrder()) {
    print(employee.name());
}
~~~

Consumer chỉ nhìn thấy Employee. Nó không thể truy cập node cha, danh sách con hoặc trạng thái visited của iterator. Nếu consumer cần thêm thông tin duyệt như độ sâu hoặc đường dẫn, hãy trả một đối tượng kết quả nhỏ, bất biến, chẳng hạn Visit<T>(T value, int depth), thay vì trả Node nội bộ.

## Thiết kế hợp đồng trước khi cài đặt

Trước khi viết iterator cho cây hoặc đồ thị, cần công bố những quyết định mà consumer có thể quan sát:

| Câu hỏi | Quyết định cần ghi rõ |
|---|---|
| Iterator trả gì? | Giá trị nghiệp vụ T, DTO duyệt hoặc cặp khóa-giá trị; tránh trả Node nội bộ |
| Duyệt theo thứ tự nào? | Preorder, inorder, postorder, breadth-first hoặc depth-first |
| Bắt đầu từ đâu? | Root của cây hoặc đỉnh bắt đầu của đồ thị |
| Có thể gặp một giá trị nhiều lần không? | Cây có thể chứa hai node cùng giá trị; đồ thị cần quy tắc visited |
| Xử lý chu trình thế nào? | Đánh dấu đỉnh đã lên lịch hoặc đã thăm để không lặp vô hạn |
| Khi hết phần tử? | hasNext() trả false; next() ném NoSuchElementException |
| Ai được sửa cấu trúc? | Collection quản lý thay đổi; iterator chỉ đọc hoặc hỗ trợ thao tác sửa đổi được công bố |
| Thay đổi trong lúc duyệt? | Fail-fast, snapshot hoặc chính sách khác phải được mô tả rõ |

Iterator không tự quyết định thứ tự nghiệp vụ. Ví dụ, duyệt preorder có thể phù hợp khi muốn xử lý node cha trước các node con; breadth-first phù hợp khi cần xử lý theo từng cấp. Mã sử dụng cần chọn đúng phương thức thể hiện ý định thay vì tự viết lại thuật toán trên Node.

## Cây: trả về giá trị theo preorder và breadth-first

Với cây, mỗi node có một giá trị và danh sách node con. Ví dụ sau cung cấp một Branch<T> để mô tả dữ liệu lúc khởi tạo, nhưng cấu trúc runtime Node<T> được giữ private. Hai iterator chỉ trả về T.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;

public final class ValueTree<T> implements Iterable<T> {
    public record Branch<T>(T value, List<Branch<T>> children) {
        public Branch {
            Objects.requireNonNull(value, "value");
            children = List.copyOf(children);
        }
    }

    private static final class Node<T> {
        private final T value;
        private final List<Node<T>> children;

        private Node(T value, List<Node<T>> children) {
            this.value = value;
            this.children = List.copyOf(children);
        }
    }

    private final Node<T> root;

    public ValueTree(Branch<T> root) {
        this.root = copyOf(Objects.requireNonNull(root, "root"));
    }

    private static <T> Node<T> copyOf(Branch<T> branch) {
        List<Node<T>> children = new ArrayList<>();
        for (Branch<T> child : branch.children()) {
            children.add(copyOf(child));
        }
        return new Node<>(branch.value(), children);
    }

    @Override
    public Iterator<T> iterator() {
        return new PreOrderIterator<>(root);
    }

    public Iterable<T> breadthFirstValues() {
        return () -> new BreadthFirstIterator<>(root);
    }

    private static final class PreOrderIterator<T> implements Iterator<T> {
        private final Deque<Node<T>> pending = new ArrayDeque<>();

        private PreOrderIterator(Node<T> root) {
            pending.push(root);
        }

        @Override
        public boolean hasNext() {
            return !pending.isEmpty();
        }

        @Override
        public T next() {
            if (pending.isEmpty()) {
                throw new NoSuchElementException();
            }

            Node<T> current = pending.pop();
            for (int i = current.children.size() - 1; i >= 0; i--) {
                pending.push(current.children.get(i));
            }
            return current.value;
        }
    }

    private static final class BreadthFirstIterator<T> implements Iterator<T> {
        private final Queue<Node<T>> pending = new ArrayDeque<>();

        private BreadthFirstIterator(Node<T> root) {
            pending.add(root);
        }

        @Override
        public boolean hasNext() {
            return !pending.isEmpty();
        }

        @Override
        public T next() {
            if (pending.isEmpty()) {
                throw new NoSuchElementException();
            }

            Node<T> current = pending.remove();
            pending.addAll(current.children);
            return current.value;
        }
    }
}
~~~

Branch<T> là dữ liệu đầu vào để xây dựng cây. Sau khi khởi tạo, ValueTree sao chép dữ liệu vào các Node private và không trả những Node đó ra ngoài. Node giữ value và children; consumer chỉ nhận T.

iterator() chọn preorder: trả node hiện tại trước, rồi lần lượt đi vào các cây con từ trái sang phải. breadthFirstValues() trả một Iterable khác, dùng hàng đợi để xử lý toàn bộ node ở một cấp trước khi xuống cấp tiếp theo.

Thứ tự preorder được giữ bằng stack: đẩy các con theo thứ tự ngược để node con đầu tiên được lấy ra trước. Breadth-first dùng queue FIFO: lấy node ở đầu hàng đợi rồi thêm các con vào cuối.

### Dùng ValueTree từ mã ứng dụng

~~~java
ValueTree.Branch<String> company =
    new ValueTree.Branch<>("Company", List.of(
        new ValueTree.Branch<>("Engineering", List.of(
            new ValueTree.Branch<>("Platform", List.of()),
            new ValueTree.Branch<>("Mobile", List.of())
        )),
        new ValueTree.Branch<>("Sales", List.of(
            new ValueTree.Branch<>("Domestic", List.of()),
            new ValueTree.Branch<>("International", List.of())
        ))
    ));

ValueTree<String> tree = new ValueTree<>(company);

// Preorder: cha trước, sau đó đến các nhánh con.
for (String department : tree) {
    System.out.println(department);
}

// Breadth-first: xử lý theo từng cấp.
for (String department : tree.breadthFirstValues()) {
    System.out.println(department);
}
~~~

Consumer không cần biết Node<String> tồn tại. Nó không cần gọi getChildren() hoặc tự quản lý stack/queue. Khi cách lưu trữ nội bộ thay đổi, vòng lặp trên Iterable<String> vẫn có thể giữ nguyên.

## Đồ thị: trả về giá trị và xử lý chu trình

Đồ thị khác cây ở chỗ một đỉnh có thể được nối với nhiều đỉnh khác, có thể có cạnh ngược và chu trình. Nếu iterator chỉ đi theo các cạnh mà không ghi nhận đỉnh đã thăm, nó có thể lặp vô hạn.

Ví dụ đồ thị:

~~~text
A ──> B ──> D
│     ^     │
v     │     v
C ────┘     E
      ^     │
      └─────┘
~~~

Khi duyệt từ A, B có thể được gặp từ A và C; E có cạnh quay lại C. Một tập visited ngăn việc thêm cùng một đỉnh vào hàng đợi hoặc stack nhiều lần. Iterator đánh dấu visited ngay khi lên lịch đỉnh, không đợi đến lúc lấy ra xử lý; cách này tránh đưa một đỉnh vào pending nhiều lần khi có nhiều đường dẫn đến nó.

ValueGraph.java dưới đây dùng danh sách kề. Các đỉnh và cạnh được lưu trong map nội bộ; iterator trả về giá trị đỉnh T. Phương thức tạo traversal chụp một bản sao cấu trúc kề, vì vậy các cạnh thêm sau khi tạo Iterable không làm thay đổi lượt duyệt đã tạo.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

public final class ValueGraph<T> {
    private final Map<T, Set<T>> adjacency = new LinkedHashMap<>();

    public void addVertex(T value) {
        Objects.requireNonNull(value, "value");
        adjacency.computeIfAbsent(value, ignored -> new LinkedHashSet<>());
    }

    public void addDirectedEdge(T from, T to) {
        addVertex(from);
        addVertex(to);
        adjacency.get(from).add(to);
    }

    public Iterable<T> breadthFirst(T start) {
        return traversal(start, true);
    }

    public Iterable<T> depthFirst(T start) {
        return traversal(start, false);
    }

    private Iterable<T> traversal(T start, boolean breadthFirst) {
        Objects.requireNonNull(start, "start");
        if (!adjacency.containsKey(start)) {
            throw new IllegalArgumentException("Unknown start vertex: " + start);
        }

        Map<T, List<T>> copy = new LinkedHashMap<>();
        adjacency.forEach((vertex, neighbors) ->
            copy.put(vertex, List.copyOf(neighbors))
        );
        Map<T, List<T>> snapshot = Collections.unmodifiableMap(copy);

        return () -> new GraphIterator<>(snapshot, start, breadthFirst);
    }

    private static final class GraphIterator<T> implements Iterator<T> {
        private final Map<T, List<T>> adjacency;
        private final Deque<T> pending = new ArrayDeque<>();
        private final Set<T> visited = new HashSet<>();
        private final boolean breadthFirst;

        private GraphIterator(
            Map<T, List<T>> adjacency,
            T start,
            boolean breadthFirst
        ) {
            this.adjacency = adjacency;
            this.breadthFirst = breadthFirst;
            pending.addLast(start);
            visited.add(start);
        }

        @Override
        public boolean hasNext() {
            return !pending.isEmpty();
        }

        @Override
        public T next() {
            if (pending.isEmpty()) {
                throw new NoSuchElementException();
            }

            T current = breadthFirst
                ? pending.removeFirst()
                : pending.removeLast();
            List<T> neighbors = adjacency.getOrDefault(current, List.of());

            if (breadthFirst) {
                for (T neighbor : neighbors) {
                    if (visited.add(neighbor)) {
                        pending.addLast(neighbor);
                    }
                }
            } else {
                for (int i = neighbors.size() - 1; i >= 0; i--) {
                    T neighbor = neighbors.get(i);
                    if (visited.add(neighbor)) {
                        pending.addLast(neighbor);
                    }
                }
            }

            return current;
        }
    }
}
~~~

Đồ thị trong ví dụ là đồ thị có hướng: addDirectedEdge(from, to) chỉ tạo cạnh từ from đến to. Muốn biểu diễn cạnh vô hướng, gọi phương thức hai lần theo hai hướng. LinkedHashMap và LinkedHashSet giữ thứ tự thêm để ví dụ có kết quả duyệt ổn định; nếu dùng HashMap/HashSet, không nên kiểm thử theo một thứ tự cụ thể.

### Vì sao cần visited?

Giả sử có cạnh A → B, B → C và C → A. Nếu iterator không ghi nhận visited, khi xử lý C nó lại thêm A vào pending, rồi tiếp tục quay vòng. Với visited.add(neighbor), chỉ lần đầu một đỉnh được thêm mới trả về true và được đưa vào pending. Các cạnh quay lại đỉnh đã gặp bị bỏ qua.

Iterator đánh dấu start là visited ngay trong constructor. Mỗi neighbor được đánh dấu ngay khi đưa vào pending. Vì vậy, một đỉnh có nhiều cạnh đi vào chỉ được xếp lịch một lần.

Traversal bắt đầu từ một đỉnh chỉ trả về các đỉnh có thể đi tới từ đỉnh đó. Các thành phần liên thông khác không được tự động thêm vào kết quả. Nếu nghiệp vụ cần duyệt toàn bộ đồ thị, API có thể cung cấp một phương thức khác lặp qua các đỉnh chưa thăm và khởi động traversal mới cho từng thành phần.

## Consumer chỉ nhận dữ liệu hoặc DTO duyệt

Một consumer có thể nhận Iterable<T> để xử lý giá trị:

~~~java
public final class LabelPrinter {
    public void printAll(Iterable<String> labels) {
        for (String label : labels) {
            System.out.println(label);
        }
    }
}
~~~

Nếu cần độ sâu hoặc đường đi, đừng trả Node chỉ để consumer đọc một trường. Hãy định nghĩa một kiểu kết quả công khai tối thiểu:

~~~java
public record Visit<T>(T value, int depth) {}
~~~

Khi đó iterator có thể trả Iterator<Visit<T>>. Consumer biết giá trị và độ sâu, nhưng vẫn không thể thay đổi danh sách con hoặc liên kết nội bộ. Với đồ thị, DTO có thể chứa giá trị đỉnh và thông tin cạnh đến nếu đó là phần nghiệp vụ cần dùng.

Chỉ đưa vào DTO những thông tin có ý nghĩa với consumer. Nếu cần ID ổn định để tham chiếu một đỉnh, công bố ID như một giá trị bất biến thay vì tham chiếu tới Vertex.

## Kiểm thử hợp đồng duyệt

Kiểm thử cần tập trung vào dữ liệu trả về, thứ tự được công bố, trạng thái hết phần tử và chu trình. Không kiểm tra kiểu Node hoặc cấu trúc stack/queue nội bộ vì đó là chi tiết triển khai.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class TreeAndGraphIterationTest {
    private ValueTree<String> sampleTree() {
        return new ValueTree<>(
            new ValueTree.Branch<>("A", List.of(
                new ValueTree.Branch<>("B", List.of(
                    new ValueTree.Branch<>("D", List.of())
                )),
                new ValueTree.Branch<>("C", List.of())
            ))
        );
    }

    @Test
    void treeIteratorTraVeGiaTriTheoPreOrder() {
        ValueTree<String> tree = sampleTree();

        List<String> actual = new ArrayList<>();
        tree.forEach(actual::add);

        assertEquals(List.of("A", "B", "D", "C"), actual);
    }

    @Test
    void treeBreadthFirstTraVeTheoTungCap() {
        ValueTree<String> tree = sampleTree();

        List<String> actual = new ArrayList<>();
        tree.breadthFirstValues().forEach(actual::add);

        assertEquals(List.of("A", "B", "C", "D"), actual);
    }

    @Test
    void treeIteratorNemNoSuchElementSauKhiHet() {
        Iterator<String> iterator = sampleTree().iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("D", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void graphBreadthFirstKhongLapDinhKhiCoChuTrinh() {
        ValueGraph<String> graph = new ValueGraph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("A", "C");
        graph.addDirectedEdge("B", "D");
        graph.addDirectedEdge("C", "B");
        graph.addDirectedEdge("D", "A");

        List<String> actual = new ArrayList<>();
        graph.breadthFirst("A").forEach(actual::add);

        assertEquals(List.of("A", "B", "C", "D"), actual);
    }

    @Test
    void graphDepthFirstTraVeTheoThuTuDfsDaCongBo() {
        ValueGraph<String> graph = new ValueGraph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("A", "C");
        graph.addDirectedEdge("B", "D");

        List<String> actual = new ArrayList<>();
        graph.depthFirst("A").forEach(actual::add);

        assertEquals(List.of("A", "B", "D", "C"), actual);
    }

    @Test
    void graphTraversalChiTraVeCacDinhTuStartCoTheDiToi() {
        ValueGraph<String> graph = new ValueGraph<>();
        graph.addDirectedEdge("A", "B");
        graph.addVertex("ISOLATED");

        List<String> actual = new ArrayList<>();
        graph.breadthFirst("A").forEach(actual::add);

        assertEquals(List.of("A", "B"), actual);
    }

    @Test
    void graphKhongChapNhanDinhBatDauKhongTonTai() {
        ValueGraph<String> graph = new ValueGraph<>();

        assertThrows(
            IllegalArgumentException.class,
            () -> graph.breadthFirst("missing")
        );
    }

    @Test
    void traversalDungSnapshotCanhTaiLucTaoIterable() {
        ValueGraph<String> graph = new ValueGraph<>();
        graph.addDirectedEdge("A", "B");

        Iterable<String> traversal = graph.breadthFirst("A");
        graph.addDirectedEdge("A", "C");

        List<String> actual = new ArrayList<>();
        traversal.forEach(actual::add);

        assertEquals(List.of("A", "B"), actual);
    }
}
~~~

Các kiểm thử trên xác nhận:

- Tree iterator trả giá trị theo preorder đã công bố.
- Breadth-first trả giá trị theo từng cấp.
- Graph traversal không lặp vô hạn khi có chu trình hoặc nhiều đường dẫn đến cùng đỉnh.
- DFS và BFS có thứ tự khác nhau nhưng xác định.
- Traversal từ một đỉnh không tự bao gồm thành phần không thể đi tới.
- API báo lỗi rõ khi đỉnh bắt đầu không tồn tại.
- Iterator của cây ném NoSuchElementException sau phần tử cuối.
- Traversal đồ thị giữ snapshot cạnh tại thời điểm tạo Iterable.

Nếu thứ tự neighbor không được bảo đảm bởi implementation, hãy kiểm thử tập kết quả hoặc điều kiện bao phủ thay vì assertion một danh sách theo thứ tự cố định. Nếu API công bố thứ tự chèn, kiểm thử thứ tự đó như một phần hợp đồng.

## Thay đổi cấu trúc lưu trữ mà không đổi consumer

Consumer nhận Iterable<T> nên không biết dữ liệu được lưu bằng Node, adjacency list hay một nguồn khác. Ví dụ, có thể thay cây liên kết bằng mảng các bản ghi có parent index, miễn iterator vẫn trả về cùng thứ tự và kiểu dữ liệu đã công bố.

| Thay đổi bên trong | API consumer có thể giữ |
|---|---|
| Node có danh sách con đổi sang mảng liên kết | Iterable<T> |
| Stack DFS đổi sang thuật toán duyệt khác | Iterator<T> với cùng thứ tự đã công bố |
| Danh sách kề đổi sang map hoặc ma trận kề | Iterable<T> cho traversal |
| Thêm cache hoặc snapshot nội bộ | Giá trị/DTO được trả về |

Kiểm thử hồi quy nên giữ các trường hợp về thứ tự, chu trình, đỉnh không thể đi tới, trạng thái rỗng và ngoại lệ. Không nên kiểm tra lớp nội bộ Node, Vertex, Deque hoặc Map cụ thể nếu đó không phải cam kết API.

## Chi phí và giới hạn

Với cây có n node, duyệt preorder hoặc breadth-first thăm mỗi node một lần, thường có chi phí O(n). Stack hoặc queue giữ các node đang chờ; bộ nhớ phụ phụ thuộc hình dạng cây, có thể lên tới O(n) trong trường hợp xấu nhất.

Với đồ thị có V đỉnh và E cạnh, BFS hoặc DFS dùng danh sách kề có chi phí O(V + E) cho phần đồ thị đạt được từ start. Tập visited dùng O(V) bộ nhớ; pending cũng có thể chứa O(V) đỉnh.

Ví dụ ValueTree được xây dựng bất biến sau constructor, nên iterator không phải xử lý thay đổi cấu trúc. ValueGraph tạo snapshot adjacency khi gọi breadthFirst() hoặc depthFirst(); chi phí sao chép cấu trúc là O(V + E), sau đó mỗi iterator duyệt trên snapshot đó. Snapshot này chỉ sao chép danh sách kề và tham chiếu giá trị T, không sao chép sâu đối tượng T.

ValueGraph trong ví dụ không đồng bộ cho nhiều luồng. Nếu một luồng sửa graph đồng thời với lúc tạo snapshot, việc sao chép map và tập neighbor vẫn cần cơ chế đồng bộ. Có thể bảo vệ mọi thao tác ghi và thao tác copy bằng cùng một lock, hoặc công bố graph bất biến sau khi xây dựng. Việc iterator ẩn Vertex không tự làm collection thread-safe.

Các giá trị T dùng làm khóa trong ValueGraph cần có equals() và hashCode() ổn định trong thời gian nằm trong map hoặc set. Nếu một trường tham gia equals()/hashCode() bị thay đổi sau khi thêm đỉnh, map hoặc visited có thể không tìm lại được đỉnh đúng cách. Khi cần lưu đối tượng mutable, nên dùng ID bất biến làm khóa và giữ dữ liệu mutable ở một lớp riêng.

## Những lỗi thiết kế thường gặp

**Trả Iterator<Node<T>> thay vì Iterator<T>**

Consumer bị buộc phụ thuộc vào Node và có thể sửa cấu trúc. Hãy trả giá trị hoặc DTO bất biến.

**Không công bố thứ tự duyệt**

Consumer có thể phụ thuộc vào thứ tự tình cờ của HashMap hoặc HashSet. Chọn thứ tự có ý nghĩa và kiểm thử nó, hoặc nói rõ kết quả không có thứ tự.

**Không dùng visited khi duyệt graph**

Chu trình hoặc nhiều cạnh đi vào có thể khiến đỉnh được xử lý lặp lại vô hạn. Đánh dấu visited khi lên lịch đỉnh.

**Trả trực tiếp collection children hoặc adjacency**

Consumer có thể thay đổi cạnh và node. Giữ cấu trúc private; nếu cần cung cấp thông tin, trả view không sửa được hoặc DTO.

**Dùng một iterator duy nhất làm trạng thái dùng chung**

Hai consumer sẽ chia sẻ cursor và làm ảnh hưởng lượt duyệt của nhau. Mỗi lần gọi iterator() nên tạo trạng thái duyệt riêng, trừ khi API công bố rõ một luồng duyệt dùng chung.

## Nguyên tắc áp dụng

- Giữ Node/Vertex và liên kết nội bộ ở phạm vi private.
- Trả Iterator<T> hoặc Iterable<T> khi consumer chỉ cần giá trị.
- Trả DTO bất biến khi consumer cần thêm metadata như độ sâu hoặc ID.
- Công bố rõ preorder, inorder, postorder, BFS hoặc DFS.
- Dùng visited để tránh lặp đỉnh trong đồ thị có chu trình.
- Tạo iterator mới với trạng thái pending/visited riêng cho mỗi lượt duyệt.
- Không để consumer sửa trực tiếp danh sách con hoặc danh sách kề.
- Kiểm thử hợp đồng quan sát được, không kiểm thử chi tiết cấu trúc Node nội bộ.

Ẩn cấu trúc nút giúp collection kiểm soát cách duyệt và bảo vệ bất biến của cây hoặc đồ thị. Khi iterator chỉ trả dữ liệu cần thiết, mã sử dụng có thể tập trung vào nghiệp vụ và tiếp tục hoạt động ngay cả khi cấu trúc lưu trữ bên trong được thay đổi.
