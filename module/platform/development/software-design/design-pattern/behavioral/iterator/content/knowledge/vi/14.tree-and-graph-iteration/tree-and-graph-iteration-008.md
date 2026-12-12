# Quy định thứ tự, chi phí bộ nhớ và hành vi khi cấu trúc thay đổi

Trong chương **Duyệt cây, đồ thị và cấu trúc phân cấp** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, một iterator cho cây hoặc đồ thị cần công bố ba điều trước khi client sử dụng: phần tử được trả về theo thứ tự nào, iterator cần giữ bao nhiêu trạng thái và điều gì xảy ra nếu cấu trúc dữ liệu thay đổi trong lúc duyệt. Ba quyết định này ảnh hưởng trực tiếp đến kết quả, hiệu năng và độ an toàn của chương trình.

Khác với danh sách tuyến tính, cây và đồ thị có nhiều đường đi. Một cây có thể được duyệt theo chiều sâu hoặc chiều rộng; một đồ thị còn có chu trình, nhiều đường tới cùng một đỉnh và có thể không liên thông. Vì vậy, iterator phải xác định quy tắc thứ tự và cách tránh thăm lặp trước khi bắt đầu trả phần tử.

## 1. Thứ tự duyệt là một phần của hợp đồng iterator

Với một cấu trúc phân cấp, cùng một tập nút có thể tạo ra nhiều chuỗi kết quả khác nhau tùy chiến lược duyệt. Iterator không nên để client phải đoán thứ tự; tên hoặc tài liệu API cần nêu rõ chiến lược được sử dụng.

Các chiến lược thường gặp:

| Chiến lược | Cách đi | Trường hợp phù hợp |
|---|---|---|
| Preorder DFS | Thăm nút hiện tại trước, sau đó lần lượt duyệt các cây con | Duyệt cấu trúc phân cấp, xuất cây, xử lý nút cha trước nút con. |
| Postorder DFS | Duyệt các cây con trước, sau đó thăm nút hiện tại | Tính kích thước thư mục, giải phóng cấu trúc từ dưới lên, tính kết quả phụ thuộc nút con. |
| Inorder DFS | Với cây nhị phân: duyệt trái, nút hiện tại, rồi phải | Duyệt cây tìm kiếm nhị phân theo thứ tự khóa. |
| BFS (level order) | Duyệt theo từng tầng, từ gần gốc ra xa | Tìm đường đi ít cạnh nhất trong đồ thị không trọng số, xử lý theo cấp. |

`Inorder` có ý nghĩa chuẩn đối với cây nhị phân vì mỗi nút có nhánh trái và nhánh phải. Với cây tổng quát có số con tùy ý, cần định nghĩa một thứ tự riêng thay vì mặc nhiên gọi là inorder.

Xét cây sau:

```text
             A
           / | \
          B  C  D
         / \    |
        E   F   G
```

Nếu thứ tự con của mỗi nút là từ trái sang phải:

- Preorder DFS: `A, B, E, F, C, D, G`.
- Postorder DFS: `E, F, B, C, G, D, A`.
- BFS: `A, B, C, D, E, F, G`.

Ba thứ tự đều hợp lệ nhưng phục vụ mục đích khác nhau. Nếu client cần cha trước con, preorder thường phù hợp. Nếu kết quả của nút cha phụ thuộc kết quả các nút con, postorder thường tự nhiên hơn. Nếu cần xử lý từng cấp hoặc tìm đường đi ít cạnh, BFS là lựa chọn thích hợp.

## 2. Thứ tự con và thứ tự láng giềng phải ổn định

DFS và BFS chỉ xác định cách đi sâu hoặc đi rộng; thứ tự cụ thể giữa các nhánh còn phụ thuộc thứ tự mà cấu trúc cung cấp các nút con hoặc láng giềng.

Ví dụ, nếu `A` có các con theo thứ tự `[B, C, D]`, preorder sẽ thăm `B` trước `C`, rồi `D`. Nếu cùng các con được lưu trong một `HashSet`, thứ tự lặp không được bảo đảm. Kết quả có thể thay đổi giữa các lần chạy hoặc giữa các implementation.

Để có kết quả xác định:

- Dùng `List` hoặc cấu trúc có thứ tự rõ ràng để lưu các nút con.
- Với đồ thị, lưu danh sách láng giềng theo thứ tự đã quy định, hoặc sắp xếp láng giềng trước khi đưa vào frontier.
- Nếu thứ tự theo khóa hoặc tên là yêu cầu nghiệp vụ, nêu rõ quy tắc so sánh và cách xử lý hai phần tử bằng nhau.
- Không dựa vào thứ tự tình cờ của một collection không cam kết thứ tự.

Việc sắp xếp láng giềng có chi phí bổ sung. Nếu một đỉnh có `d` láng giềng, sắp xếp danh sách đó tốn `O(d log d)`. Trên toàn đồ thị, chi phí này có thể cộng thành `O(Σ d(v) log d(v))`, ngoài chi phí duyệt cơ bản `O(V + E)`.

## 3. DFS dùng ngăn xếp, BFS dùng hàng đợi

Hai chiến lược phổ biến khác nhau chủ yếu ở cấu trúc frontier, tức nơi giữ các nút đã phát hiện nhưng chưa được xử lý.

**DFS (Depth-First Search)** dùng ngăn xếp (stack). Khi lấy một nút ra, iterator đưa các nút con vào ngăn xếp. Với ngăn xếp LIFO, nếu muốn duyệt con theo thứ tự từ trái sang phải, cần đẩy các con theo thứ tự ngược lại.

**BFS (Breadth-First Search)** dùng hàng đợi (queue). Khi lấy một nút ra, iterator thêm các láng giềng chưa thăm vào cuối hàng đợi. FIFO bảo đảm tất cả nút ở tầng gần hơn được xử lý trước tầng xa hơn.

| Thuộc tính | DFS | BFS |
|---|---|---|
| Frontier | Stack | Queue |
| Thứ tự | Đi sâu một nhánh rồi quay lui | Xử lý theo từng tầng |
| Bộ nhớ frontier trên cây | Thường gắn với chiều cao và số nhánh đang chờ; có thể `O(n)` trong trường hợp rộng | `O(w)`, với `w` là độ rộng lớn nhất của một tầng; trường hợp xấu nhất `O(n)` |
| Đồ thị | Stack và tập `visited` có thể cần `O(V)` | Queue và tập `visited` có thể cần `O(V)` |
| Ứng dụng điển hình | Tìm cấu trúc sâu, kiểm tra chu trình, xử lý hậu tố | Tìm theo lớp, đường đi ít cạnh trong đồ thị không trọng số |

Với cây, DFS đệ quy thường dùng ngăn xếp lời gọi có độ sâu `O(h)`, trong đó `h` là chiều cao cây. DFS lặp trên cây tổng quát cần lưu các nút con đang chờ; lượng trạng thái frontier có thể tăng theo số nhánh, tối đa `O(n)`. Không nên khẳng định mọi cài đặt DFS đều chỉ dùng `O(h)` bộ nhớ.

## 4. Cài đặt preorder DFS lặp cho cây

Ví dụ dưới đây sử dụng cây tổng quát. Mỗi nút lưu danh sách con theo thứ tự đã xác định. Iterator dùng `ArrayDeque` làm stack, trả nút cha trước rồi mới đến các nút con.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class TreeNode<T> {
    private final T value;
    private final List<TreeNode<T>> children = new ArrayList<>();

    TreeNode(T value) {
        this.value = value;
    }

    T value() {
        return value;
    }

    List<TreeNode<T>> children() {
        return List.copyOf(children);
    }

    void addChild(TreeNode<T> child) {
        children.add(Objects.requireNonNull(child, "child"));
    }
}

final class PreorderIterator<T> implements Iterator<T> {
    private final Deque<TreeNode<T>> pending = new ArrayDeque<>();

    PreorderIterator(TreeNode<T> root) {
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
            throw new NoSuchElementException("Đã duyệt hết cây");
        }

        TreeNode<T> current = pending.pop();
        List<TreeNode<T>> children = current.children();

        // Stack là LIFO: đẩy ngược để lấy con trái trước.
        for (int i = children.size() - 1; i >= 0; i--) {
            pending.push(children.get(i));
        }

        return current.value();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "PreorderIterator không hỗ trợ xóa nút"
        );
    }
}
```

`children()` trả về bản sao không sửa đổi được của danh sách con tại thời điểm được gọi. Trong `next()`, iterator chụp danh sách con của nút hiện tại rồi đẩy các nút vào stack theo thứ tự ngược. Điều này giữ thứ tự preorder từ trái sang phải. Lớp minh họa không có khóa hoặc bộ đếm phiên bản; hợp đồng sử dụng của ví dụ yêu cầu không thêm/xóa nút trong lúc iterator đang hoạt động. Bản sao danh sách con của một nút không phải snapshot của toàn bộ cây.

Đoạn code minh họa việc duyệt một cây không có chu trình và không chia sẻ một nút con dưới nhiều cha. Nó chưa cài đặt phát hiện thay đổi toàn cây; phần sau sẽ xác định các chính sách mutation phù hợp. Nếu cho phép đồ thị tổng quát có chu trình hoặc nhiều đường tới cùng một đỉnh, cần thêm tập `visited` như khi duyệt graph.

Ví dụ dùng `List.copyOf()`, có từ Java 10. Việc sao chép danh sách con tại mỗi nút giúp iterator không phụ thuộc vào một view danh sách có thể bị sửa ngay trong lúc đang đẩy các con. Tổng số phần tử được sao chép qua cả lượt duyệt tỷ lệ với số cạnh của cây, còn bản sao tạm thời lớn nhất tỷ lệ với số con của một nút.

## 5. Cài đặt BFS cho đồ thị và tránh thăm lặp

Đồ thị có thể chứa chu trình. Nếu iterator chỉ đưa mọi láng giềng vào queue mà không ghi nhận các đỉnh đã phát hiện, nó có thể thêm một đỉnh nhiều lần hoặc lặp vô hạn.

Với đồ thị không trọng số, BFS thường giữ:

- `queue`: các đỉnh đã phát hiện nhưng chưa xử lý.
- `visited`: các đỉnh đã được phát hiện, để không đưa cùng một đỉnh vào queue nhiều lần.
- `graph`: nguồn cung cấp danh sách láng giềng theo thứ tự xác định.

Mã dưới đây thể hiện phần cốt lõi của một iterator BFS. `Graph<V>` là một abstraction có phương thức `neighbors(vertex)` trả về các láng giềng theo thứ tự đã công bố.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

interface Graph<V> {
    Iterable<V> neighbors(V vertex);
}

final class BreadthFirstIterator<V> implements Iterator<V> {
    private final Graph<V> graph;
    private final Deque<V> queue = new ArrayDeque<>();
    private final Set<V> visited = new HashSet<>();

    BreadthFirstIterator(Graph<V> graph, V start) {
        this.graph = Objects.requireNonNull(graph, "graph");
        V initial = Objects.requireNonNull(start, "start");
        visited.add(initial);
        queue.addLast(initial);
    }

    @Override
    public boolean hasNext() {
        return !queue.isEmpty();
    }

    @Override
    public V next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Đã duyệt hết phần reachable");
        }

        V current = queue.removeFirst();
        Iterable<V> neighbors = Objects.requireNonNull(
            graph.neighbors(current), "neighbors"
        );
        for (V neighbor : neighbors) {
            V nextVertex = Objects.requireNonNull(neighbor, "neighbor");
            if (visited.add(nextVertex)) {
                queue.addLast(nextVertex);
            }
        }

        return current;
    }
}
```

Trong ví dụ này, `visited.add(neighbor)` vừa kiểm tra vừa đánh dấu một đỉnh mới. `Set.add()` trả về `false` nếu đỉnh đã có trong tập, vì vậy đỉnh đó không được đưa vào queue lần nữa. Việc đánh dấu ngay khi thêm vào queue ngăn hai đỉnh cha cùng đưa một láng giềng vào queue trước khi láng giềng ấy được lấy ra.

`HashSet` yêu cầu các đỉnh có `equals()` và `hashCode()` nhất quán. Nếu kiểu đỉnh có định danh riêng, cần định nghĩa hai phương thức đó theo định danh. Nếu không, hai đối tượng biểu diễn cùng một đỉnh có thể bị xem là hai đỉnh khác nhau. Ví dụ này yêu cầu `graph`, `start`, danh sách láng giềng và từng đỉnh đều khác `null`.

Iterator trên chỉ duyệt các đỉnh reachable từ `start`. Với đồ thị không liên thông, muốn duyệt mọi thành phần liên thông cần một vòng ngoài chọn lần lượt một đỉnh chưa thăm làm điểm bắt đầu mới, đồng thời dùng chung tập `visited` cho toàn bộ lượt duyệt.

## 6. Độ phức tạp thời gian và bộ nhớ

Ký hiệu:

- `V`: số đỉnh (vertex) của đồ thị.
- `E`: số cạnh (edge) của đồ thị.
- `n`: số nút của cây.
- `h`: chiều cao cây.
- `w`: độ rộng lớn nhất của một tầng cây.

Với biểu diễn danh sách kề, DFS và BFS thăm mỗi đỉnh tối đa một lần và xét mỗi cạnh tối đa một số lần hằng số (tùy đồ thị có hướng hay vô hướng). Do đó, thời gian duyệt toàn bộ đồ thị là `O(V + E)`. Iterator bắt đầu từ một đỉnh chỉ đi qua phần reachable; nếu phần đó có `V_r` đỉnh và `E_r` cạnh thì chi phí của lượt duyệt là `O(V_r + E_r)`. Duyệt toàn bộ đồ thị không liên thông cần vòng ngoài khởi động ở từng đỉnh chưa thăm.

| Chiến lược | Thời gian | Bộ nhớ phụ điển hình | Ghi chú |
|---|---:|---:|---|
| Preorder DFS trên cây | `O(n)` | Stack frontier tối đa `O(n)` trong trường hợp tổng quát; DFS đệ quy dùng `O(h)` call stack | Mỗi nút được thăm một lần. |
| Postorder DFS trên cây | `O(n)` | `O(h)` với triển khai đệ quy; triển khai lặp cần stack và trạng thái quay lui | Cần biết khi nào tất cả con đã được xử lý. |
| BFS trên cây | `O(n)` | `O(w)`, tối đa `O(n)` | Queue có thể chứa phần lớn một tầng. |
| DFS trên đồ thị | `O(V + E)` | `O(V)` cho `visited` và frontier trong trường hợp xấu nhất | Cần phát hiện chu trình/thăm lặp. |
| BFS trên đồ thị | `O(V + E)` | `O(V)` cho `visited` và queue trong trường hợp xấu nhất | Tìm đường đi ít cạnh trong đồ thị không trọng số nếu lưu thêm predecessor. |
| Tạo danh sách kết quả eager | `O(V_r)` để duyệt và lưu phần reachable | `O(V_r)` cho toàn bộ kết quả | Nếu duyệt mọi thành phần, thay `V_r` bằng `V`. |

Các mức bộ nhớ trên không bao gồm cấu trúc cây hoặc đồ thị gốc. Nếu iterator sao chép toàn bộ danh sách kề hoặc toàn bộ cây tại thời điểm tạo, chi phí snapshot cũng có thể là `O(V + E)` cho đồ thị hoặc `O(n)` cho cây.

Với đồ thị có hướng, mỗi cạnh thường được xét từ đỉnh nguồn. Với đồ thị vô hướng được lưu hai chiều trong danh sách kề, mỗi cạnh thường xuất hiện trong danh sách của cả hai đầu mút; điều đó chỉ làm số lần xét cạnh tăng một hệ số hằng số, nên độ phức tạp tiệm cận vẫn là `O(V + E)`.

## 7. Iterator lazy và tạo danh sách kết quả eager

Một iterator lazy tính phần tử kế tiếp khi client gọi `next()`. Nó chỉ cần giữ frontier, tập `visited` và trạng thái hiện tại. Cách này phù hợp khi:

- Client có thể dừng sớm sau một số phần tử.
- Cấu trúc lớn và không muốn lưu toàn bộ kết quả.
- Cần xử lý từng phần tử ngay khi được phát hiện.

Một cách khác là duyệt toàn bộ cây/đồ thị trước rồi lưu kết quả vào `List<V>`. Cách eager giúp nhiều client đọc lại kết quả dễ dàng, nhưng cần thêm bộ nhớ `O(V_r)` cho phần reachable và phải xác định thời điểm snapshot. Nếu duyệt toàn bộ đồ thị, chi phí lưu kết quả là `O(V)`.

```java
List<String> traversalOrder = new ArrayList<>();
Iterator<String> iterator = new BreadthFirstIterator<>(graph, start);

iterator.forEachRemaining(traversalOrder::add);

// Có thể duyệt lại kết quả đã materialize.
for (String vertex : traversalOrder) {
    System.out.println(vertex);
}
```

Không nên tạo một danh sách kết quả đầy đủ nếu client chỉ cần tìm phần tử đầu tiên thỏa điều kiện. Khi đó, iterator lazy cho phép dừng ngay khi tìm thấy kết quả, giảm công việc và bộ nhớ thực tế.

## 8. Cấu trúc thay đổi trong lúc iterator đang hoạt động

Một cây hoặc đồ thị có thể thay đổi khi iterator đang duyệt: thêm/xóa nút, thêm/xóa cạnh, đổi cha của nút, hoặc thay đổi danh sách láng giềng. Những thay đổi này ảnh hưởng đến frontier, tập `visited` và thứ tự kết quả.

Ví dụ, BFS đã đưa các láng giềng `B` và `C` của `A` vào queue. Nếu một luồng khác thêm cạnh `A -> D` sau thời điểm `A` được xử lý, iterator có thể không bao giờ phát hiện `D` nếu nó không quay lại `A`. Nếu xóa cạnh dẫn tới một đỉnh đang chờ, iterator có thể vẫn trả đỉnh đó vì nó đã được đưa vào queue trước đó.

Không có một hành vi chung tự động áp dụng cho mọi iterator cây/đồ thị. API cần chọn và công bố chính sách thay đổi:

1. Fail-fast: phát hiện thay đổi cấu trúc và báo lỗi.
2. Snapshot: duyệt trên cấu trúc được chụp tại một thời điểm.
3. Weakly consistent: cho phép thay đổi đồng thời và quy định iterator có thể phản ánh một phần cập nhật.
4. External locking: yêu cầu client khóa cấu trúc trong toàn bộ lượt duyệt.

Không nên để iterator âm thầm trộn các chính sách này. Client cần biết liệu nó đang đọc một phiên bản ổn định hay một cấu trúc có thể thay đổi trong lúc duyệt.

## 9. Chính sách fail-fast

Iterator fail-fast thường lưu một bộ đếm phiên bản cấu trúc tại thời điểm tạo, ví dụ `expectedModCount`. Mỗi lần cấu trúc thay đổi, collection tăng `modCount`. Trước thao tác duyệt tiếp theo, iterator so sánh hai giá trị; nếu khác nhau, iterator ném `ConcurrentModificationException`.

```java
final class MutableTree<T> {
    private int modCount;

    void addChild(TreeNode<T> parent, TreeNode<T> child) {
        parent.addChild(child);
        modCount++;
    }

    int modificationCount() {
        return modCount;
    }
}

// Trong iterator:
private final int expectedModCount = tree.modificationCount();

private void checkForComodification() {
    if (expectedModCount != tree.modificationCount()) {
        throw new ConcurrentModificationException();
    }
}
```

Đây là phác thảo cơ chế, không phải một lớp hoàn chỉnh: mọi đường thay đổi cấu trúc phải cập nhật cùng bộ đếm, và iterator phải kiểm tra ở các điểm thích hợp. Nếu client có thao tác xóa được iterator hỗ trợ, iterator cần cập nhật lại `expectedModCount` sau thay đổi do chính nó thực hiện.

Fail-fast giúp phát hiện một số lỗi sử dụng trong lúc phát triển, nhưng chỉ là best-effort. Nó không phải khóa, không làm dữ liệu an toàn giữa nhiều luồng và không bảo đảm mọi sửa đổi đồng thời đều được phát hiện. Không viết logic nghiệp vụ dựa trên việc chắc chắn nhận `ConcurrentModificationException`.

## 10. Chính sách snapshot

Iterator snapshot duyệt trên bản chụp của cấu trúc tại thời điểm xác định. Các thay đổi cấu trúc xảy ra sau đó không làm thay đổi tập phần tử hoặc cạnh mà lượt duyệt snapshot nhìn thấy. Nếu cấu trúc gốc có thể bị sửa đồng thời, phải tạo bản sao dưới cùng một khóa mà các luồng ghi sử dụng, hoặc từ một cấu trúc vốn bất biến; sao chép không đồng bộ trong lúc writer thay đổi có thể tạo ra snapshot không nhất quán hoặc phát sinh lỗi.

Ví dụ, có thể sao chép danh sách kề trước khi tạo iterator:

```java
Map<String, List<String>> snapshot = new HashMap<>();

for (Map.Entry<String, List<String>> entry : graph.entrySet()) {
    snapshot.put(entry.getKey(), List.copyOf(entry.getValue()));
}
```

Sau khi tạo snapshot, BFS có thể dùng `snapshot` để duyệt mà không bị ảnh hưởng bởi việc thêm hoặc xóa cạnh trong map gốc. Việc tạo snapshot cần thời gian và bộ nhớ tỷ lệ với kích thước cấu trúc, thường là `O(V + E)`.

Đây là snapshot nông nếu các đối tượng đỉnh là mutable. Danh sách kề được sao chép, nhưng đối tượng đỉnh vẫn có thể là cùng tham chiếu. Nếu thuộc tính của đỉnh thay đổi và ảnh hưởng đến kết quả, cần xác định rõ snapshot có bao gồm trạng thái đối tượng hay chỉ cấu trúc liên kết.

Snapshot phù hợp khi cần kết quả ổn định, khi xử lý lâu bên ngoài vùng khóa hoặc khi nhiều client cần đọc cùng một phiên bản cấu trúc. Chi phí tạo snapshot có thể đáng kể với đồ thị lớn hoặc cập nhật thường xuyên.

## 11. Chính sách weakly consistent và khóa ngoài

Một iterator weakly consistent cho phép collection thay đổi trong lúc duyệt mà không yêu cầu snapshot hoàn chỉnh và không ném `ConcurrentModificationException` chỉ vì thay đổi đó. Iterator có thể phản ánh một phần cập nhật theo hợp đồng của collection cụ thể; nó không bảo đảm nhìn thấy tất cả thay đổi phát sinh sau khi tạo iterator.

Ví dụ trong Java, iterator của một số collection đồng thời như `ConcurrentHashMap` có tính weakly consistent. Đây là chính sách được thiết kế cho kiểu collection đó; không thể tự động áp dụng cho iterator của một cây hoặc đồ thị tùy chỉnh.

Nếu cần một lượt duyệt không bị thay đổi cấu trúc xen vào, có thể dùng khóa ngoài:

```java
synchronized (graphLock) {
    Iterator<String> iterator = new BreadthFirstIterator<>(graph, start);
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
```

Mọi thao tác thay đổi graph phải lấy cùng `graphLock`. Nếu chỉ luồng duyệt lấy khóa mà luồng ghi không tuân theo, vùng khóa không bảo vệ được cấu trúc. Giữ khóa trong thời gian dài cũng làm luồng ghi phải chờ; nếu công việc xử lý phần tử lâu, hãy cân nhắc snapshot.

| Chính sách | Thay đổi trong lúc duyệt | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Fail-fast | Phát hiện best-effort và ném ngoại lệ | Dễ phát hiện lỗi lập trình | Không phải đồng bộ; không bảo đảm phát hiện mọi thay đổi. |
| Snapshot | Không phản ánh thay đổi cấu trúc sau thời điểm chụp | Kết quả ổn định, dễ lặp lại | Tốn thời gian và bộ nhớ để sao chép. |
| Weakly consistent | Có thể phản ánh một phần cập nhật theo hợp đồng | Cho phép đọc đồng thời với cập nhật | Kết quả không phải snapshot tại một thời điểm duy nhất. |
| External locking | Ngăn các luồng tuân theo cùng khóa sửa cấu trúc khi đang duyệt | Bảo vệ lượt duyệt trên trạng thái ổn định | Có thể làm giảm tính đồng thời và tăng thời gian chờ. |

## 12. Kiểm thử thứ tự và chi phí trạng thái

Kiểm thử iterator cây/đồ thị cần xác nhận cả thứ tự lẫn các trường hợp biên. Với cây, hãy kiểm tra cây rỗng, cây một nút, cây nhiều nhánh và thứ tự các con. Với đồ thị, cần kiểm tra chu trình, cạnh trùng, đỉnh không liên thông và điểm bắt đầu không có láng giềng.

Ví dụ kiểm thử thứ tự preorder và BFS có thể viết như sau (giả sử các lớp cây/đồ thị được tổ chức trong cùng package với test):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class TreeAndGraphIteratorTest {
    @Test
    void preorderVisitsParentBeforeChildrenInDeclaredOrder() {
        TreeNode<String> root = new TreeNode<>("A");
        TreeNode<String> b = new TreeNode<>("B");
        TreeNode<String> c = new TreeNode<>("C");
        TreeNode<String> d = new TreeNode<>("D");
        root.addChild(b);
        root.addChild(c);
        root.addChild(d);
        b.addChild(new TreeNode<>("E"));
        b.addChild(new TreeNode<>("F"));
        d.addChild(new TreeNode<>("G"));

        List<String> result = new ArrayList<>();
        new PreorderIterator<>(root).forEachRemaining(result::add);

        assertEquals(List.of("A", "B", "E", "F", "C", "D", "G"), result);
    }

    @Test
    void emptyTreeIteratorHasNoNextElement() {
        Iterator<String> iterator = new PreorderIterator<>(null);

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void breadthFirstTraversalVisitsEachReachableVertexOnce() {
        Graph<String> graph = vertex -> switch (vertex) {
            case "A" -> List.of("B", "C");
            case "B" -> List.of("A", "D");
            case "C" -> List.of("A", "D");
            case "D" -> List.of("B", "C");
            default -> List.of();
        };

        List<String> result = new ArrayList<>();
        new BreadthFirstIterator<>(graph, "A").forEachRemaining(result::add);

        assertEquals(List.of("A", "B", "C", "D"), result);
    }

    @Test
    void breadthFirstTraversalDoesNotVisitDisconnectedVertices() {
        Graph<String> graph = vertex -> switch (vertex) {
            case "A" -> List.of("B");
            case "B" -> List.of("A");
            case "X" -> List.of("Y");
            case "Y" -> List.of("X");
            default -> List.of();
        };

        List<String> result = new ArrayList<>();
        new BreadthFirstIterator<>(graph, "A").forEachRemaining(result::add);

        assertEquals(List.of("A", "B"), result);
    }
}
```

Đoạn test dùng switch expression của Java 14+. Nếu dự án dùng Java phiên bản cũ hơn, thay bằng `switch` statement hoặc một `Map<String, List<String>>` làm danh sách kề. Kiểm thử BFS với chu trình xác nhận `visited` ngăn thăm lặp; kiểm thử đồ thị không liên thông xác nhận iterator từ một điểm bắt đầu chỉ trả các đỉnh reachable.

Để kiểm tra chính sách mutation, có thể bổ sung các test riêng:

- Fail-fast: tạo iterator, thay đổi cấu trúc, xác nhận thao tác tiếp theo báo lỗi theo hợp đồng của implementation.
- Snapshot: tạo snapshot, thay đổi graph gốc, xác nhận iterator snapshot vẫn trả cấu trúc đã chụp.
- Weakly consistent: chỉ kiểm tra các bảo đảm được tài liệu collection cụ thể công bố; không khẳng định một kết quả chính xác cho mọi lịch chạy.
- External locking: dùng `CountDownLatch` hoặc `CyclicBarrier` để xác nhận writer phải chờ khi reader đang giữ khóa chung.

## 13. Checklist thiết kế iterator cho cây và đồ thị

- Công bố chiến lược duyệt: preorder, postorder, inorder, DFS hay BFS.
- Xác định thứ tự nút con hoặc láng giềng; không dựa vào collection không bảo đảm thứ tự nếu cần kết quả xác định.
- Với đồ thị, dùng `visited` để tránh chu trình và thăm lặp.
- Quy định iterator duyệt một thành phần reachable hay toàn bộ đồ thị, kể cả các thành phần không liên thông.
- Ước lượng frontier, `visited` và chi phí snapshot theo kích thước cấu trúc.
- Chọn lazy iterator khi muốn xử lý từng phần tử; chọn eager snapshot khi cần lưu và duyệt lại kết quả.
- Công bố chính sách khi cấu trúc thay đổi: fail-fast, snapshot, weakly consistent hoặc external locking.
- Nếu dùng khóa ngoài, mọi luồng ghi phải tuân theo cùng khóa.
- Kiểm thử cây rỗng, một nút, nhiều nhánh, graph có chu trình, graph không liên thông và hành vi mutation.

## Ghi nhớ

Iterator cho cây và đồ thị phải quy định rõ thứ tự duyệt, trạng thái cần giữ và hợp đồng khi cấu trúc thay đổi. DFS dùng stack để đi sâu; BFS dùng queue để duyệt theo tầng. Với graph, `visited` ngăn chu trình và bảo đảm mỗi đỉnh reachable được phát hiện một lần. Chi phí duyệt bằng danh sách kề là `O(V + E)`; bộ nhớ phụ phụ thuộc frontier, tập `visited` và việc có tạo snapshot hay không. Khi cấu trúc có thể thay đổi, hãy chọn rõ fail-fast, snapshot, weakly consistent hoặc khóa ngoài để client hiểu chính xác dữ liệu mà iterator có thể trả về.
