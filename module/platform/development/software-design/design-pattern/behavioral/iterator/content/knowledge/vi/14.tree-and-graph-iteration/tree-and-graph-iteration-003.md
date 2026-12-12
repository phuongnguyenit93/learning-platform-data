# Cài đặt iterator duyệt rộng bằng hàng đợi

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích nguyên tắc duyệt rộng (Breadth-First Search — BFS) theo từng mức.
- Dùng hàng đợi FIFO để cài đặt iterator BFS cho cây.
- Tạo iterator độc lập, giữ trạng thái hàng đợi riêng cho từng lượt duyệt.
- Mở rộng thuật toán sang đồ thị bằng tập `visited` để xử lý chu trình và cạnh trùng.
- Phân tích độ phức tạp thời gian, bộ nhớ và chính sách khi cấu trúc thay đổi trong lúc duyệt.
- Kiểm thử thứ tự BFS, cây rỗng, cây lệch, đồ thị có chu trình và iterator fail-fast.

## Duyệt rộng là gì?

Duyệt rộng (Breadth-First Search — BFS) thăm các nút theo khoảng cách từ nút bắt đầu. Với cây, thuật toán thăm nút gốc trước, sau đó lần lượt thăm các nút ở mức kế tiếp từ trái sang phải (hoặc theo thứ tự con mà collection quy định). Chỉ khi đã thăm hết các nút ở mức hiện tại, thuật toán mới chuyển xuống mức sâu hơn.

Ví dụ cây:

```text
             A
          /  |  \
         B   C   D
        / \      |
       E   F     G
```

Thứ tự BFS là `A, B, C, D, E, F, G`. Đây là thứ tự theo từng mức, khác với duyệt sâu (DFS), vốn đi sâu theo một nhánh trước khi quay lui.

BFS phù hợp khi cần:

- Tìm đường đi có ít cạnh nhất trong đồ thị không trọng số.
- Xử lý cấu trúc phân cấp theo từng tầng, chẳng hạn thư mục, danh mục hoặc cây tổ chức.
- Tìm các nút gần nút bắt đầu trước.
- Phát thông tin theo từng mức hoặc từng vòng lân cận.

## Vì sao BFS dùng hàng đợi FIFO?

Hàng đợi FIFO (First In, First Out) đảm bảo nút được phát hiện trước sẽ được xử lý trước. Khi lấy một nút ra, thuật toán đưa các nút con của nó vào cuối hàng đợi. Nhờ vậy, tất cả nút cùng mức được đưa vào hàng đợi trước các nút ở mức sâu hơn.

Quy trình tổng quát:

1. Tạo hàng đợi rỗng.
2. Nếu có nút bắt đầu, thêm nút đó vào hàng đợi.
3. Khi hàng đợi chưa rỗng, lấy nút ở đầu hàng đợi.
4. Đưa các nút con của nút vừa lấy vào cuối hàng đợi theo thứ tự đã chọn.
5. Trả nút vừa lấy cho client.
6. Khi hàng đợi rỗng, lượt duyệt kết thúc.

```mermaid
flowchart TD
    A[Bắt đầu iterator] --> B{Có nút gốc?}
    B -->|Có| C[Đưa gốc vào queue]
    B -->|Không| H[Iterator rỗng]
    C --> D{Queue rỗng?}
    D -->|Có| I[Hết phần tử]
    D -->|Không| E[Lấy nút đầu queue]
    E --> F[Đưa các nút con vào cuối queue]
    F --> G[Trả nút vừa lấy]
    G --> D
```

Hàng đợi giữ các nút đã được phát hiện nhưng chưa được trả cho client. Vì hàng đợi là trạng thái của một lượt duyệt, mỗi iterator cần có hàng đợi riêng.

## Mô phỏng trạng thái hàng đợi

Với cây ví dụ ở trên, trạng thái hàng đợi thay đổi như sau. Phần tử bên trái là phần tử sẽ được lấy tiếp theo.

| Bước | Nút trả về | Các nút được thêm vào cuối | Queue sau bước |
|---:|---|---|---|
| Khởi tạo | — | A | `[A]` |
| 1 | A | B, C, D | `[B, C, D]` |
| 2 | B | E, F | `[C, D, E, F]` |
| 3 | C | — | `[D, E, F]` |
| 4 | D | G | `[E, F, G]` |
| 5 | E | — | `[F, G]` |
| 6 | F | — | `[G]` |
| 7 | G | — | `[]` |

Sau khi trả `A`, hàng đợi chứa toàn bộ nút ở mức 1. Các nút `E`, `F`, `G` chỉ được thêm sau khi lần lượt xử lý cha của chúng ở mức 1. Vì vậy chúng không thể vượt lên trước `C` hoặc `D`.

## Iterator BFS cho cây

Với cây, mỗi nút có một danh sách các nút con. Cây không có chu trình và mỗi nút (trừ gốc) có đúng một cha, nên iterator không cần tập `visited`. Chỉ cần hàng đợi các nút đang chờ.

### Thiết kế trạng thái

Một `BreadthFirstIterator<E>` cần giữ:

- `queue`: các nút đã phát hiện nhưng chưa được trả về.
- `expectedModCount`: phiên bản cấu trúc tại thời điểm tạo iterator, nếu cây chọn fail-fast.
- Tham chiếu đến cây để đọc danh sách con và kiểm tra phiên bản.

`hasNext()` chỉ kiểm tra hàng đợi còn nút hay không. Nó không được lấy nút ra hoặc thêm nút con. `next()` lấy nút đầu hàng đợi, thêm các con của nút đó vào cuối hàng đợi rồi trả giá trị của nút. Nếu hàng đợi rỗng, `next()` ném `NoSuchElementException`.

### Ví dụ Java hoàn chỉnh

Lớp `BreadthFirstTree<E>` dưới đây cho phép tạo một nút gốc và thêm nút con. `Node<E>` chỉ cung cấp giá trị để đọc; danh sách con được giữ nội bộ. Iterator mặc định của cây là BFS.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Queue;

public final class BreadthFirstTree<E> implements Iterable<E> {
    public static final class Node<E> {
        private final E value;
        private final Object ownerToken;
        private final List<Node<E>> children = new ArrayList<>();

        private Node(E value, Object ownerToken) {
            this.value = value;
            this.ownerToken = ownerToken;
        }

        public E value() {
            return value;
        }
    }

    private final Object ownerToken = new Object();
    private Node<E> root;
    private int modCount;

    public Node<E> setRoot(E value) {
        if (root != null) {
            throw new IllegalStateException("Root already exists");
        }
        root = new Node<>(value, ownerToken);
        modCount++;
        return root;
    }

    public Node<E> addChild(Node<E> parent, E value) {
        if (parent == null || parent.ownerToken != ownerToken) {
            throw new IllegalArgumentException("Parent does not belong to this tree");
        }
        Node<E> child = new Node<>(value, ownerToken);
        parent.children.add(child);
        modCount++;
        return child;
    }

    public boolean isEmpty() {
        return root == null;
    }

    @Override
    public Iterator<E> iterator() {
        return new BreadthFirstIterator();
    }

    private final class BreadthFirstIterator implements Iterator<E> {
        private final Queue<Node<E>> pending = new ArrayDeque<>();
        private final int expectedModCount = modCount;

        private BreadthFirstIterator() {
            if (root != null) {
                pending.add(root);
            }
        }

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return !pending.isEmpty();
        }

        @Override
        public E next() {
            checkForComodification();
            if (pending.isEmpty()) {
                throw new NoSuchElementException();
            }

            Node<E> current = pending.remove();
            pending.addAll(current.children);
            return current.value;
        }
    }
}
```

Sử dụng cây:

```java
BreadthFirstTree<String> tree = new BreadthFirstTree<>();
BreadthFirstTree.Node<String> root = tree.setRoot("A");

BreadthFirstTree.Node<String> b = tree.addChild(root, "B");
BreadthFirstTree.Node<String> c = tree.addChild(root, "C");
tree.addChild(root, "D");
tree.addChild(b, "E");
tree.addChild(b, "F");
tree.addChild(c, "G");

for (String value : tree) {
    System.out.println(value);
}
```

Kết quả:

```text
A
B
C
D
E
F
G
```

### Vì sao dùng Queue và ArrayDeque?

`Queue<Node<E>>` diễn tả đúng vai trò FIFO của thuật toán. `ArrayDeque` là lựa chọn hiệu quả cho queue một luồng: thêm cuối bằng `add` và lấy đầu bằng `remove`. Nó không cho phép phần tử `null`, nhưng queue đang chứa đối tượng `Node<E>` được tạo bằng `new`, không phải giá trị `E`; vì vậy cây vẫn có thể chứa giá trị `null` nếu hợp đồng cho phép.

Không nên dùng `ArrayList.remove(0)` làm hàng đợi cho BFS. Mỗi lần xóa đầu danh sách có thể phải dịch chuyển các phần tử còn lại, làm tăng chi phí không cần thiết. Cũng không dùng `Stack` hoặc cấu trúc LIFO vì chúng tạo thứ tự DFS thay vì BFS.

## Vì sao cây không cần visited?

Trong một cây hợp lệ, mỗi nút chỉ có một đường đi từ gốc và không có chu trình. Khi xử lý một nút, các con của nó chưa thể được phát hiện từ một nhánh khác. Do đó, chỉ cần đưa mỗi nút con vào queue một lần.

Nếu cấu trúc có thể chia sẻ nút giữa nhiều cha hoặc có cạnh quay lại nút đã thăm, nó không còn là cây thuần túy mà mang đặc tính đồ thị. Khi đó cần `visited` để ngăn một đỉnh được thêm vào queue nhiều lần.

## Mở rộng BFS sang đồ thị

Đồ thị có thể có chu trình, self-loop hoặc nhiều đường đi đến cùng một đỉnh. Ví dụ:

```text
    A ----- B
    |     / |
    |    /  |
    C ----- D
```

Nếu chỉ dùng queue mà không đánh dấu đã thăm, thuật toán có thể đưa `A` vào queue từ `B`, rồi lại đưa `B` vào từ `A` mãi mãi. Cần một tập `visited` để ghi nhận các đỉnh đã được phát hiện.

Quy tắc quan trọng: đánh dấu đỉnh đã thăm **ngay khi đưa vào queue**, không chờ đến khi lấy nó ra. Điều này bảo đảm một đỉnh chỉ được xếp hàng một lần dù có nhiều cạnh cùng trỏ đến nó.

```mermaid
flowchart TD
    A[Khởi tạo queue và visited] --> B[Đánh dấu start, enqueue start]
    B --> C{Queue rỗng?}
    C -->|Có| H[Kết thúc]
    C -->|Không| D[Dequeue vertex]
    D --> E[Xét từng neighbor]
    E --> F{Neighbor đã visited?}
    F -->|Có| E
    F -->|Không| G[Đánh dấu visited và enqueue]
    G --> E
    E --> C
```

### Mã giả BFS cho đồ thị

```text
queue = empty FIFO queue
visited = empty set

visited.add(start)
queue.add(start)

while queue is not empty:
    current = queue.removeFirst()
    visit(current)

    for each neighbor of current:
        if visited.add(neighbor):
            queue.addLast(neighbor)
```

`Set.add(value)` trả `true` khi phần tử mới được thêm. Có thể dùng kết quả này để kết hợp kiểm tra và đánh dấu trong một thao tác logic. Với một đồ thị có nhiều luồng cập nhật, bản thân `HashSet` và queue này không an toàn luồng; ví dụ giả định cấu trúc đồ thị ổn định trong lượt duyệt.

### Ví dụ iterator BFS cho đồ thị

Ví dụ sau nhận adjacency map, trong đó mỗi khóa là một đỉnh và giá trị là danh sách các đỉnh kề. Iterator chỉ duyệt các đỉnh có thể đi tới từ `start`. Nó yêu cầu đỉnh khác `null` vì `ArrayDeque` không chấp nhận `null`.

```java
import java.util.ArrayDeque;
import java.util.Collection;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

public final class GraphTraversal {
    private GraphTraversal() {
    }

    public static <V> Iterator<V> breadthFirst(
            Map<V, ? extends Collection<V>> adjacency,
            V start) {
        Objects.requireNonNull(adjacency, "adjacency");
        Objects.requireNonNull(start, "start");

        return new Iterator<V>() {
            private final Queue<V> pending = new ArrayDeque<>();
            private final Set<V> visited = new HashSet<>();

            {
                visited.add(start);
                pending.add(start);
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
                Collection<V> neighbors = adjacency.get(current);
                if (neighbors != null) {
                    for (V neighbor : neighbors) {
                        Objects.requireNonNull(neighbor, "neighbor");
                        if (visited.add(neighbor)) {
                            pending.add(neighbor);
                        }
                    }
                }
                return current;
            }
        };
    }
}
```

Ví dụ sử dụng:

```java
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

Map<String, List<String>> graph = new LinkedHashMap<>();
graph.put("A", Arrays.asList("B", "C"));
graph.put("B", Arrays.asList("A", "D"));
graph.put("C", Arrays.asList("A", "D"));
graph.put("D", Arrays.asList("B", "C"));

Iterator<String> iterator = GraphTraversal.breadthFirst(graph, "A");
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Với thứ tự kề như trên, kết quả là `A, B, C, D`. Sau khi xử lý `A`, cả `B` và `C` được đánh dấu và xếp hàng. Khi xử lý `B`, cạnh quay lại `A` bị bỏ qua vì `A` đã nằm trong `visited`; `D` được thêm. Khi xử lý `C`, `D` đã được phát hiện nên không bị thêm lần thứ hai.

Iterator đồ thị ở ví dụ này giả định adjacency map và các danh sách kề không bị sửa đổi trong lúc duyệt. Nếu một danh sách kề được sửa khi vòng `for` đang đọc nó, iterator của collection nền có thể ném `ConcurrentModificationException`. Nếu cần fail-fast nhất quán cho toàn đồ thị, lớp đồ thị nên quản lý một `modCount` chung và iterator chụp `expectedModCount`. Nếu cần cập nhật đồng thời, phải chọn snapshot hoặc cấu trúc đồng thời và định nghĩa rõ semantics.

## Thứ tự BFS phụ thuộc thứ tự các nút con

BFS đảm bảo thứ tự theo mức, nhưng thứ tự giữa các nút cùng mức phụ thuộc thứ tự mà collection trả về các nút con hoặc láng giềng.

Trong `BreadthFirstTree`, các nút con được lưu trong `ArrayList`, vì vậy iterator duyệt theo thứ tự thêm con. Nếu thay bằng `HashSet`, thứ tự giữa các nút cùng mức không còn được bảo đảm. Với đồ thị, `LinkedHashMap` và danh sách kề có thứ tự giúp kết quả dễ dự đoán; nếu dùng map/set không cam kết thứ tự, BFS vẫn đúng về khoảng cách nhưng thứ tự giữa các đỉnh cùng mức có thể thay đổi.

Nếu ứng dụng yêu cầu kết quả xác định, hãy công bố quy tắc thứ tự láng giềng, ví dụ theo thứ tự thêm, theo mã định danh tăng dần hoặc theo một comparator. Có thể sắp xếp danh sách láng giềng trước khi thêm vào queue, nhưng việc sắp xếp làm tăng chi phí và cần được tính vào phân tích hiệu năng.

## Độ phức tạp thời gian và bộ nhớ

### Cây

Với cây có n nút, mỗi nút được đưa vào queue một lần và lấy ra một lần. Mỗi cạnh cha-con cũng được xét một lần. Vì cây có n - 1 cạnh nếu không rỗng:

- Thời gian duyệt toàn bộ cây: O(n).
- Bộ nhớ phụ của queue: O(w), với w là số nút lớn nhất cùng nằm chờ ở một mức/biên mức; trong trường hợp xấu nhất có thể O(n).
- Iterator trả từng phần tử nên không cần tạo danh sách kết quả O(n).

Với cây rất rộng, queue có thể chứa gần như toàn bộ một mức. Với cây lệch thành một chuỗi, queue thường chỉ chứa một nút tại mỗi bước.

### Đồ thị

Với đồ thị có V đỉnh và E cạnh, dùng adjacency list và `visited`:

- Thời gian: O(V + E) cho phần đồ thị có thể đi tới từ đỉnh bắt đầu.
- Bộ nhớ phụ: O(V) cho `visited` và queue trong trường hợp xấu nhất.
- Mỗi đỉnh được đưa vào queue tối đa một lần; mỗi cạnh được xét tối đa một lần theo hướng lưu trữ.

Nếu cần duyệt tất cả thành phần liên thông của đồ thị không liên thông, phải lặp qua toàn bộ tập đỉnh. Với mỗi đỉnh chưa được thăm, bắt đầu một lượt BFS mới nhưng dùng chung `visited`. Tổng độ phức tạp vẫn O(V + E).

## Iterator độc lập và tái sử dụng

Mỗi lần gọi `iterator()` phải tạo một hàng đợi mới. Nếu collection lưu queue duyệt ở một trường dùng chung, hai client sẽ can thiệp vào trạng thái của nhau.

```java
Iterator<String> first = tree.iterator();
Iterator<String> second = tree.iterator();

System.out.println(first.next());  // A
System.out.println(first.next());  // B
System.out.println(second.next()); // A
```

Iterator thứ hai bắt đầu lại từ gốc vì nó có queue riêng. Tương tự, vòng `for-each` thứ hai trên cây tạo iterator mới và duyệt lại từ đầu nếu cây không thay đổi.

Đừng lưu một `Iterator` duy nhất trong collection rồi trả lại cho mọi lời gọi `iterator()`. Cách đó làm cho collection chỉ duyệt được một lần và không hỗ trợ duyệt lồng nhau.

## Thay đổi cây trong lúc duyệt

Trong ví dụ `BreadthFirstTree`, thêm gốc hoặc thêm nút con làm thay đổi cấu trúc. `modCount` tăng sau mỗi thao tác thành công. Iterator chụp `expectedModCount` khi được tạo và kiểm tra trước `hasNext()`/`next()`.

Nếu client thêm nút con trong khi iterator đang chạy, iterator cũ ném `ConcurrentModificationException` ở lần kiểm tra tiếp theo. Client có thể tạo iterator mới để duyệt cấu trúc hiện tại.

Một chính sách khác là snapshot iterator: khi tạo iterator, chụp danh sách nút theo BFS rồi duyệt bản sao. Khi đó thay đổi cây không ảnh hưởng lượt duyệt hiện tại, nhưng tạo iterator tốn O(n) thời gian và O(n) bộ nhớ. Cần chọn một semantics và công bố rõ.

Fail-fast chỉ là best-effort. `modCount` bình thường không làm cây thread-safe, không khóa cấu trúc trong lúc đọc và không bảo đảm phát hiện mọi race condition. Nếu nhiều luồng cùng cập nhật cây, hãy đồng bộ hóa các thao tác trên toàn bộ invariant hoặc dùng thiết kế cây đồng thời phù hợp.

## Các lỗi thường gặp khi cài BFS iterator

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng stack thay queue | Thuật toán biến thành DFS. | Dùng queue FIFO. |
| Đưa các con vào đầu queue | Đảo thứ tự xử lý và có thể không còn là BFS mong muốn. | Thêm các con vào cuối queue theo thứ tự đã công bố. |
| `hasNext()` lấy nút khỏi queue | Gọi `hasNext()` nhiều lần làm mất phần tử. | Chỉ kiểm tra `queue.isEmpty()`. |
| `next()` không kiểm tra queue rỗng | Trả giá trị sai hoặc phát sinh ngoại lệ không đúng hợp đồng. | Ném `NoSuchElementException` khi hết. |
| Để queue trong collection | Nhiều iterator chia sẻ cursor và trạng thái chờ. | Tạo queue mới trong mỗi iterator. |
| Không dùng `visited` cho đồ thị | Chu trình có thể làm thuật toán lặp vô hạn; đỉnh có nhiều đường vào bị xếp hàng nhiều lần. | Đánh dấu khi enqueue. |
| Đánh dấu visited khi dequeue | Một đỉnh có thể được enqueue nhiều lần trước khi lần đầu được lấy ra. | Đánh dấu ngay khi phát hiện và đưa vào queue. |
| Dùng `null` làm tín hiệu hết | Không phân biệt dữ liệu null với trạng thái kết thúc. | Dùng `hasNext()` và ném `NoSuchElementException`. |
| Bỏ qua thứ tự con/láng giềng | Kết quả giữa các nút cùng mức có thể không xác định. | Công bố và kiểm thử thứ tự láng giềng. |
| Coi modCount là khóa đồng bộ | Vẫn có data race và trạng thái cây không nhất quán. | Dùng đồng bộ hóa hoặc cấu trúc đồng thời phù hợp. |

## Kiểm thử BFS iterator

Nên kiểm thử thứ tự duyệt và các tình huống ranh giới:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Cây rỗng | `hasNext()` trả `false`; `next()` ném `NoSuchElementException`. |
| Chỉ có nút gốc | Iterator trả gốc đúng một lần. |
| Cây nhiều mức | Trả toàn bộ nút theo thứ tự từng mức. |
| Cây lệch thành chuỗi | Trả từ gốc đến lá theo chuỗi. |
| Nút có nhiều con | Thứ tự cùng mức theo thứ tự thêm con. |
| Hai iterator trên cùng cây | Mỗi iterator có queue độc lập. |
| Thêm nút sau khi tạo iterator | Iterator cũ fail-fast theo hợp đồng của lớp. |
| Đồ thị có chu trình | Mỗi đỉnh reachable chỉ được trả một lần. |
| Self-loop | Đỉnh không bị thêm lại vào queue. |
| Hai đỉnh cùng trỏ đến một đỉnh | Đỉnh chung chỉ xuất hiện một lần. |
| Đồ thị không liên thông | Iterator từ start chỉ trả thành phần reachable; muốn toàn đồ thị cần vòng lặp ngoài. |

Ví dụ JUnit 5 cho cây:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class BreadthFirstTreeTest {
    @Test
    void visitsNodesLevelByLevel() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        BreadthFirstTree.Node<String> root = tree.setRoot("A");
        BreadthFirstTree.Node<String> b = tree.addChild(root, "B");
        BreadthFirstTree.Node<String> c = tree.addChild(root, "C");
        tree.addChild(root, "D");
        tree.addChild(b, "E");
        tree.addChild(b, "F");
        tree.addChild(c, "G");

        List<String> actual = new ArrayList<>();
        for (String value : tree) {
            actual.add(value);
        }

        assertEquals(Arrays.asList("A", "B", "C", "D", "E", "F", "G"), actual);
    }

    @Test
    void emptyTreeHasNoNext() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        Iterator<String> iterator = tree.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void eachIteratorHasItsOwnQueue() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        BreadthFirstTree.Node<String> root = tree.setRoot("A");
        tree.addChild(root, "B");
        tree.addChild(root, "C");

        Iterator<String> first = tree.iterator();
        Iterator<String> second = tree.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());
        assertEquals("A", second.next());
    }

    @Test
    void structuralChangeInvalidatesExistingIterator() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        BreadthFirstTree.Node<String> root = tree.setRoot("A");
        Iterator<String> iterator = tree.iterator();

        tree.addChild(root, "B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void nullElementValueCanBeReturned() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        tree.setRoot(null);

        Iterator<String> iterator = tree.iterator();
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
    }
}
```

Kiểm thử đồ thị nên xác nhận chu trình, self-loop và nhiều cạnh cùng đến một đỉnh không làm lặp kết quả:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class GraphTraversalTest {
    @Test
    void visitsReachableVerticesOnceDespiteCyclesAndSharedNeighbors() {
        Map<String, List<String>> graph = new LinkedHashMap<>();
        graph.put("A", Arrays.asList("A", "B", "C"));
        graph.put("B", Arrays.asList("A", "D"));
        graph.put("C", Arrays.asList("A", "D"));
        graph.put("D", Arrays.asList("B", "C"));
        graph.put("Unreachable", List.of("Unreachable"));

        Iterator<String> iterator = GraphTraversal.breadthFirst(graph, "A");
        List<String> actual = new ArrayList<>();
        while (iterator.hasNext()) {
            actual.add(iterator.next());
        }

        assertEquals(Arrays.asList("A", "B", "C", "D"), actual);
    }
}
```

Dùng một `LinkedHashMap` cùng danh sách kề có thứ tự để assertion về thứ tự cụ thể giữa các đỉnh cùng mức được xác định. `List.of` trong test yêu cầu Java 9 trở lên; nếu dự án dùng Java 8, thay bằng `Collections.singletonList`.

## Kết luận

BFS iterator dùng hàng đợi FIFO để trả các nút theo từng mức. Với cây, iterator chỉ cần queue các nút đang chờ; với đồ thị, cần thêm `visited` và đánh dấu đỉnh ngay khi enqueue để tránh chu trình và phần tử trùng. Mỗi iterator phải sở hữu queue riêng, `hasNext()` không thay đổi trạng thái và `next()` ném `NoSuchElementException` khi hết. Hãy công bố thứ tự con/láng giềng, chính sách khi cấu trúc thay đổi và chi phí bộ nhớ; dùng fail-fast như công cụ phát hiện lỗi best-effort chứ không thay cho đồng bộ luồng.
