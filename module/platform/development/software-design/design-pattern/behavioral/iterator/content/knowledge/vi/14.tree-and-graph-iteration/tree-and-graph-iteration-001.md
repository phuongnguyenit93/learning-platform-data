# Chọn thứ tự tiền tự, trung tự, hậu tự theo cấu trúc cây

*Chương: Duyệt cây, đồ thị và cấu trúc phân cấp*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator cho phép mã sử dụng duyệt tuần tự các phần tử mà không cần biết dữ liệu được lưu bằng mảng, danh sách liên kết hay cấu trúc nào khác. Với cây nhị phân, cùng một tập nút có thể được duyệt theo nhiều thứ tự. Việc chọn tiền tự (preorder), trung tự (inorder) hay hậu tự (postorder) quyết định nút cha và nút con xuất hiện ở vị trí nào trong chuỗi kết quả.

Không có một thứ tự tốt nhất cho mọi bài toán. Tiền tự hữu ích khi cần xử lý nút cha trước các nút con; trung tự thường dùng để đọc dữ liệu theo thứ tự trong cây tìm kiếm nhị phân; hậu tự phù hợp khi cần xử lý các nút con trước nút cha, chẳng hạn tính kích thước cây hoặc giải phóng cấu trúc từ dưới lên. Một iterator có thể đóng gói thuật toán duyệt để client chỉ nhận lần lượt từng giá trị.

## 1. Cấu trúc cây và thứ tự duyệt

Trong cây nhị phân, mỗi nút có tối đa hai nhánh con: trái và phải. Duyệt cây là thăm các nút theo một quy tắc xác định. Ba thứ tự cơ bản khác nhau ở vị trí xử lý nút gốc so với hai cây con:

- **Preorder (tiền tự):** gốc, cây con trái, cây con phải.
- **Inorder (trung tự):** cây con trái, gốc, cây con phải.
- **Postorder (hậu tự):** cây con trái, cây con phải, gốc.

Xét cây sau:

```text
          A
         / \
        B   C
       / \   \
      D   E   F
```

Kết quả duyệt tương ứng:

| Thứ tự | Quy tắc | Chuỗi kết quả |
|---|---|---|
| Preorder | Gốc → Trái → Phải | `A, B, D, E, C, F` |
| Inorder | Trái → Gốc → Phải | `D, B, E, A, C, F` |
| Postorder | Trái → Phải → Gốc | `D, E, B, F, C, A` |

Các thuật ngữ “trái” và “phải” chỉ có ý nghĩa khi cấu trúc là cây nhị phân hoặc một cây có quy ước nhánh trái/phải tương đương. Với cây nhiều nhánh (n-ary tree), preorder và postorder có thể tổng quát hóa bằng cách duyệt các con theo thứ tự được định nghĩa; inorder không có một định nghĩa phổ quát cho cây nhiều nhánh.

## 2. Preorder: xử lý nút cha trước

Preorder thăm nút hiện tại trước, sau đó duyệt cây con trái rồi cây con phải. Quy tắc này phù hợp khi thông tin của nút cha cần được xử lý trước khi đi sâu vào các nút con.

Các ứng dụng thường gặp:

- In hoặc tuần tự hóa cấu trúc cây theo cách có thể tái tạo lại cây khi kết hợp thông tin rỗng hoặc ranh giới nhánh.
- Sao chép cây từ gốc xuống các nhánh.
- Hiển thị cấu trúc phân cấp theo thứ tự cha trước con, ví dụ cây thư mục hoặc cây thành phần giao diện.
- Tạo đường dẫn hoặc ngữ cảnh kế thừa từ nút cha xuống nút con.

Thuật toán đệ quy:

Các hàm đệ quy dưới đây được đặt bên trong lớp sở hữu `Node`, vì vậy chúng có thể truy cập các trường `value`, `left` và `right` ở phạm vi `private`.

```java
static <E> void preorder(Node<E> node, Consumer<E> visitor) {
    if (node == null) {
        return;
    }

    visitor.accept(node.value);       // 1. Gốc
    preorder(node.left, visitor);     // 2. Cây con trái
    preorder(node.right, visitor);    // 3. Cây con phải
}
```

Khi gọi `preorder(root, visitor)`, callback nhận giá trị của gốc trước. Sau đó toàn bộ cây con trái được xử lý trước khi thuật toán chuyển sang cây con phải.

## 3. Inorder: xử lý nút giữa hai cây con

Inorder duyệt cây con trái trước, xử lý nút hiện tại, rồi duyệt cây con phải. Đây là thứ tự đặc biệt hữu ích với cây tìm kiếm nhị phân (Binary Search Tree — BST).

Trong BST, mọi khóa ở cây con trái tuân theo quy tắc nhỏ hơn khóa nút hiện tại, còn khóa ở cây con phải tuân theo quy tắc lớn hơn (hoặc theo chính sách comparator và giá trị trùng lặp mà implementation định nghĩa). Vì vậy, inorder trả khóa theo thứ tự sắp xếp của BST.

```java
static <E> void inorder(Node<E> node, Consumer<E> visitor) {
    if (node == null) {
        return;
    }

    inorder(node.left, visitor);      // 1. Cây con trái
    visitor.accept(node.value);       // 2. Gốc
    inorder(node.right, visitor);     // 3. Cây con phải
}
```

Lưu ý: inorder của một cây nhị phân bất kỳ không tự động tạo ra chuỗi đã sắp xếp. Kết quả tăng dần chỉ đúng khi cây thỏa bất biến BST và thứ tự so sánh được duy trì.

Ứng dụng thường gặp:

- Liệt kê khóa BST theo thứ tự tăng dần.
- Kiểm tra thứ tự các khóa trong cây tìm kiếm.
- Duyệt cây biểu thức theo quy tắc cần đặt toán hạng trước và sau toán tử; cách thêm dấu ngoặc phụ thuộc cấu trúc và mục tiêu biểu diễn.

## 4. Postorder: xử lý nút cha sau các nút con

Postorder duyệt cây con trái, cây con phải rồi mới xử lý nút hiện tại. Khi callback được gọi cho một nút, các nút con của nó đã được xử lý.

```java
static <E> void postorder(Node<E> node, Consumer<E> visitor) {
    if (node == null) {
        return;
    }

    postorder(node.left, visitor);    // 1. Cây con trái
    postorder(node.right, visitor);   // 2. Cây con phải
    visitor.accept(node.value);       // 3. Gốc
}
```

Postorder phù hợp với các tác vụ cần hoàn tất phần con trước phần cha:

- Tính kích thước, chiều cao hoặc giá trị tổng hợp của cây từ các kết quả con.
- Tính giá trị biểu thức khi mỗi nút cha phụ thuộc kết quả của hai toán hạng.
- Xóa hoặc giải phóng cấu trúc từ lá lên gốc.
- Tạo biểu diễn hậu tố (postfix) của cây biểu thức.

Ví dụ, để tính số nút của cây, mỗi lời gọi có thể lấy kết quả từ hai cây con rồi cộng thêm nút hiện tại:

```java
static int size(Node<?> node) {
    if (node == null) {
        return 0;
    }
    return 1 + size(node.left) + size(node.right);
}
```

Đây là một phép tính theo tư duy postorder: kết quả của hai cây con được xác định trước khi kết hợp thành kết quả của nút cha.

## 5. Chọn thứ tự theo mục tiêu xử lý

Hãy bắt đầu từ quan hệ phụ thuộc giữa nút cha và nút con:

| Câu hỏi của bài toán | Thứ tự phù hợp | Lý do |
|---|---|---|
| Cần xử lý hoặc ghi nhận cha trước con? | Preorder | Nút hiện tại được thăm trước hai cây con |
| Cần đọc khóa BST theo thứ tự sắp xếp? | Inorder | Trái → Gốc → Phải theo bất biến BST |
| Cần kết quả của các con trước khi tính nút cha? | Postorder | Hai cây con được xử lý trước nút hiện tại |
| Cần xóa cây từ các nút lá lên gốc? | Postorder | Không xử lý cha trước khi xử lý các con |
| Cần xuất cấu trúc phân cấp theo thứ tự cha trước con? | Preorder | Mỗi nút xuất hiện trước các nhánh con |

Ví dụ với cây biểu thức `((a + b) * c)`:

```text
        *
       / \
      +   c
     / \
    a   b
```

- Preorder: `* + a b c` — dạng tiền tố (prefix).
- Inorder: `a + b * c` — cần dấu ngoặc nếu muốn giữ nguyên nhóm phép toán: `(a + b) * c`.
- Postorder: `a b + c *` — dạng hậu tố (postfix).

Thứ tự duyệt ảnh hưởng đến cách biểu diễn, nhưng không thay đổi cấu trúc cây. Nếu cần một định dạng có thể phân tích lại không mơ hồ, hãy quy định thêm dấu ngoặc, dấu phân cách hoặc ký hiệu đánh dấu nút rỗng.

## 6. Duyệt đệ quy và giới hạn độ sâu

Các thuật toán đệ quy ngắn gọn vì cấu trúc cây tự định nghĩa qua các cây con. Mỗi lời gọi xử lý một nút rồi gọi lại chính thuật toán trên các nhánh.

Với cây có `n` nút và chiều cao `h`:

- Thời gian của preorder, inorder và postorder đều là O(n), vì mỗi nút được thăm đúng một lần.
- Bộ nhớ ngăn xếp lời gọi thường là O(h).
- Cây cân bằng có chiều cao khoảng O(log n), nhưng cây lệch có thể có chiều cao O(n).
- Cây quá sâu có thể làm tràn ngăn xếp lời gọi (`StackOverflowError`) trong Java.

Nếu cây có thể rất sâu hoặc do dữ liệu bên ngoài tạo ra, iterator dùng `Deque`/stack tường minh thường kiểm soát được trạng thái duyệt tốt hơn đệ quy. Dùng stack không loại bỏ chi phí bộ nhớ; nó chuyển trạng thái từ call stack sang cấu trúc dữ liệu do chương trình quản lý.

## 7. Hiện thực iterator cho cả ba thứ tự

Một cách thiết kế là cung cấp `Iterable<E>` theo thứ tự được chọn. Mỗi lần gọi `iterator()` tạo trạng thái duyệt mới, còn cấu trúc nút vẫn được giữ bên trong `BinaryTree`.

Ví dụ dưới đây dùng stack tường minh và tạo iterator lười (lazy): chỉ khi client gọi `next()` hoặc `hasNext()` thì iterator mới chuẩn bị nút tiếp theo. `Node` không được trả ra ngoài; iterator chỉ trả về giá trị `E`.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class BinaryTree<E> implements Iterable<E> {
    public enum Order {
        PREORDER,
        INORDER,
        POSTORDER
    }

    public static final class Node<E> {
        private final E value;
        private final Node<E> left;
        private final Node<E> right;

        public Node(E value, Node<E> left, Node<E> right) {
            this.value = value;
            this.left = left;
            this.right = right;
        }
    }

    private final Node<E> root;

    public BinaryTree(Node<E> root) {
        this.root = root;
    }

    @Override
    public Iterator<E> iterator() {
        return new TreeIterator<>(root, Order.PREORDER);
    }

    public Iterable<E> traverse(Order order) {
        Objects.requireNonNull(order, "order");
        return () -> new TreeIterator<>(root, order);
    }

    private static final class Frame<E> {
        private final Node<E> node;
        private int state;

        private Frame(Node<E> node) {
            this.node = node;
        }
    }

    private static final class TreeIterator<E> implements Iterator<E> {
        private final Order order;
        private final Deque<Node<E>> stack = new ArrayDeque<>();
        private final Deque<Frame<E>> postorderStack = new ArrayDeque<>();
        private Node<E> current;
        private E nextValue;
        private boolean ready;

        private TreeIterator(Node<E> root, Order order) {
            this.order = order;
            switch (order) {
                case PREORDER:
                    if (root != null) stack.push(root);
                    break;
                case INORDER:
                    current = root;
                    break;
                case POSTORDER:
                    if (root != null) postorderStack.push(new Frame<>(root));
                    break;
                default:
                    throw new IllegalArgumentException("Unsupported traversal order");
            }
        }

        @Override
        public boolean hasNext() {
            prepareNext();
            return ready;
        }

        @Override
        public E next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            E result = nextValue;
            nextValue = null;
            ready = false;
            return result;
        }

        private void prepareNext() {
            if (ready) return;

            switch (order) {
                case PREORDER:
                    preparePreorder();
                    break;
                case INORDER:
                    prepareInorder();
                    break;
                case POSTORDER:
                    preparePostorder();
                    break;
                default:
                    throw new IllegalStateException("Unsupported traversal order");
            }
        }

        private void preparePreorder() {
            if (stack.isEmpty()) return;

            Node<E> node = stack.pop();
            if (node.right != null) stack.push(node.right);
            if (node.left != null) stack.push(node.left);

            nextValue = node.value;
            ready = true;
        }

        private void prepareInorder() {
            while (current != null) {
                stack.push(current);
                current = current.left;
            }

            if (stack.isEmpty()) return;

            Node<E> node = stack.pop();
            current = node.right;
            nextValue = node.value;
            ready = true;
        }

        private void preparePostorder() {
            while (!postorderStack.isEmpty()) {
                Frame<E> frame = postorderStack.peek();

                if (frame.state == 0) {
                    frame.state = 1;
                    if (frame.node.left != null) {
                        postorderStack.push(new Frame<>(frame.node.left));
                    }
                } else if (frame.state == 1) {
                    frame.state = 2;
                    if (frame.node.right != null) {
                        postorderStack.push(new Frame<>(frame.node.right));
                    }
                } else {
                    postorderStack.pop();
                    nextValue = frame.node.value;
                    ready = true;
                    return;
                }
            }
        }
    }
}
```

Trong `PREORDER`, iterator đẩy nhánh phải trước nhánh trái vì stack hoạt động theo nguyên tắc vào sau ra trước (LIFO); nhờ vậy nhánh trái được lấy ra trước. Trong `INORDER`, iterator đi xuống hết nhánh trái, lấy nút trên đỉnh stack rồi chuyển sang nhánh phải. Trong `POSTORDER`, mỗi `Frame` ghi nhớ đã xử lý nhánh trái hay chưa, nhánh phải hay chưa; chỉ khi cả hai hoàn tất thì nút mới được trả về.

Phương thức `iterator()` mặc định chọn preorder để `BinaryTree` có thể triển khai `Iterable<E>`. Phương thức `traverse(order)` cung cấp một `Iterable` riêng cho thứ tự khác. Mỗi lần lấy iterator từ kết quả `traverse` đều tạo một `TreeIterator` mới, do đó hai lượt duyệt không chia sẻ stack hoặc con trỏ.

Ví dụ tạo cây và chọn thứ tự:

```java
BinaryTree.Node<String> d = new BinaryTree.Node<>("D", null, null);
BinaryTree.Node<String> e = new BinaryTree.Node<>("E", null, null);
BinaryTree.Node<String> f = new BinaryTree.Node<>("F", null, null);

BinaryTree.Node<String> b = new BinaryTree.Node<>("B", d, e);
BinaryTree.Node<String> c = new BinaryTree.Node<>("C", null, f);
BinaryTree<String> tree = new BinaryTree<>(
    new BinaryTree.Node<>("A", b, c)
);

for (String value : tree.traverse(BinaryTree.Order.PREORDER)) {
    System.out.print(value + " ");
}
// A B D E C F

for (String value : tree.traverse(BinaryTree.Order.INORDER)) {
    System.out.print(value + " ");
}
// D B E A C F

for (String value : tree.traverse(BinaryTree.Order.POSTORDER)) {
    System.out.print(value + " ");
}
// D E B F C A
```

## 8. Độ phức tạp của iterator dùng stack

Với cây có `n` nút và chiều cao `h`, cả ba iterator ở trên thăm mỗi nút đúng một lần:

| Thứ tự | Thời gian toàn lượt | Bộ nhớ phụ trợ | Trạng thái chính |
|---|---:|---:|---|
| Preorder | O(n) | O(h), tối đa O(n) | Stack các nút chờ xử lý |
| Inorder | O(n) | O(h), tối đa O(n) | Stack đường đi chưa hoàn tất và con trỏ hiện tại |
| Postorder | O(n) | O(h), tối đa O(n) | Stack frame cùng trạng thái xử lý hai nhánh |

Đây là độ phức tạp tổng thể. Một lần gọi `next()` có thể phải đi qua nhiều nút chưa phát ra, nhất là trong inorder hoặc postorder; vì vậy không nên mặc định mỗi lần `next()` đều có thời gian O(1) trong trường hợp xấu nhất. Tuy nhiên, tổng chi phí của cả lượt vẫn là O(n).

## 9. Kiểm thử thứ tự và các trường hợp biên

Kiểm thử nên xác minh đúng chuỗi kết quả của từng thứ tự, đồng thời bao phủ cây rỗng, cây một nút, cây lệch và nhiều iterator độc lập.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class BinaryTreeTraversalTest {
    private BinaryTree<String> sampleTree() {
        BinaryTree.Node<String> d = new BinaryTree.Node<>("D", null, null);
        BinaryTree.Node<String> e = new BinaryTree.Node<>("E", null, null);
        BinaryTree.Node<String> f = new BinaryTree.Node<>("F", null, null);
        BinaryTree.Node<String> b = new BinaryTree.Node<>("B", d, e);
        BinaryTree.Node<String> c = new BinaryTree.Node<>("C", null, f);
        return new BinaryTree<>(new BinaryTree.Node<>("A", b, c));
    }

    @Test
    void returnsEachTraversalOrder() {
        BinaryTree<String> tree = sampleTree();

        assertIterableEquals(
            List.of("A", "B", "D", "E", "C", "F"),
            tree.traverse(BinaryTree.Order.PREORDER)
        );
        assertIterableEquals(
            List.of("D", "B", "E", "A", "C", "F"),
            tree.traverse(BinaryTree.Order.INORDER)
        );
        assertIterableEquals(
            List.of("D", "E", "B", "F", "C", "A"),
            tree.traverse(BinaryTree.Order.POSTORDER)
        );
    }

    @Test
    void emptyTreeHasNoElementsInAnyOrder() {
        BinaryTree<String> tree = new BinaryTree<>(null);

        for (BinaryTree.Order order : BinaryTree.Order.values()) {
            Iterator<String> cursor = tree.traverse(order).iterator();
            assertFalse(cursor.hasNext());
            assertThrows(NoSuchElementException.class, cursor::next);
        }
    }

    @Test
    void singleNodeAppearsOnceInEveryOrder() {
        BinaryTree<String> tree = new BinaryTree<>(
            new BinaryTree.Node<>("only", null, null)
        );

        for (BinaryTree.Order order : BinaryTree.Order.values()) {
            assertIterableEquals(List.of("only"), tree.traverse(order));
        }
    }

    @Test
    void iteratorsHaveIndependentState() {
        BinaryTree<String> tree = sampleTree();
        Iterator<String> first = tree.traverse(BinaryTree.Order.PREORDER).iterator();
        Iterator<String> second = tree.traverse(BinaryTree.Order.PREORDER).iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }
}
```

Trong test trên, `assertIterableEquals` so sánh cả số lượng và thứ tự phần tử. Các ví dụ dùng `List.of(...)` yêu cầu Java 9 trở lên; JUnit 5 được dùng cho các annotation và assertion. Phần khai báo `import` ở những đoạn mã minh họa khác được lược bỏ để tập trung vào thuật toán.

Những trường hợp cần chú ý thêm:

- **Cây chỉ có nhánh trái:** kiểm tra stack không bỏ sót nút khi không có nhánh phải.
- **Cây chỉ có nhánh phải:** kiểm tra iterator vẫn tiến đúng khi nhánh trái luôn rỗng.
- **Cây lệch sâu:** xác minh phiên bản dùng stack không phụ thuộc độ sâu đệ quy của JVM.
- **Giá trị nút là `null`:** `ArrayDeque` lưu node chứ không lưu giá trị, nên iterator vẫn có thể trả `null` nếu API cho phép; `hasNext()` phải dựa trên trạng thái nút, không dựa vào `nextValue != null`.
- **Gọi `hasNext()` lặp lại:** không được tiêu thụ hoặc bỏ qua nút tiếp theo.
- **Gọi `next()` sau khi hết:** phải ném `NoSuchElementException`.
- **Tạo nhiều iterator:** mỗi iterator có stack và trạng thái riêng.

## 10. Cây tìm kiếm nhị phân và ý nghĩa của inorder

Inorder có một tính chất thường được khai thác trong BST: nếu bất biến cây tìm kiếm được duy trì, duyệt trái → gốc → phải sẽ cho các khóa theo thứ tự của comparator. Điều này giúp liệt kê dữ liệu đã sắp xếp mà không cần tạo một danh sách rồi gọi sort.

Ví dụ:

```text
          8
        /   \
       3     10
      / \      \
     1   6      14
        / \     /
       4   7   13
```

Inorder trả về `1, 3, 4, 6, 7, 8, 10, 13, 14`. Nếu cây không còn thỏa quy tắc BST do một khóa bị sửa hoặc liên kết bị thay đổi, inorder không thể tự sắp xếp lại dữ liệu; nó chỉ phản ánh cấu trúc cây hiện có.

Với khóa trùng, implementation cần có chính sách rõ: đặt giá trị trùng về một phía, lưu danh sách giá trị tại một nút, hoặc dùng khóa kết hợp để tạo thứ tự phân biệt. Comparator cũng phải nhất quán với cách cây xác định thứ tự và tính duy nhất.

## 11. Phân biệt DFS với BFS

Preorder, inorder và postorder là các dạng duyệt theo chiều sâu (Depth-First Search — DFS) cho cây nhị phân. Chúng đi sâu vào nhánh trước khi chuyển sang nhánh khác. Duyệt theo chiều rộng (Breadth-First Search — BFS), còn gọi là level-order, xử lý các nút theo từng tầng từ trên xuống.

Ví dụ với cây ban đầu:

- DFS preorder: `A, B, D, E, C, F`.
- BFS level-order: `A, B, C, D, E, F`.

BFS thường dùng hàng đợi FIFO thay vì stack. Nó phù hợp khi cần tìm nút gần gốc nhất theo số cạnh, hiển thị từng tầng hoặc xử lý dữ liệu theo cấp. Không gọi level-order là một biến thể của inorder; đó là chiến lược duyệt khác.

## 12. Mở rộng sang đồ thị cần tập visited

Cây là một trường hợp đặc biệt của đồ thị: có gốc, mỗi nút (trừ gốc) có một đường cha duy nhất và không có chu trình. Đồ thị tổng quát có thể có chu trình hoặc nhiều đường đi đến cùng một đỉnh. Nếu dùng thuật toán duyệt cây mà không theo dõi đỉnh đã thăm, chương trình có thể lặp vô hạn hoặc xử lý một đỉnh nhiều lần.

Với đồ thị, DFS thường cần tập `visited`:

```java
static <V> void dfs(
        V vertex,
        Map<V, List<V>> graph,
        Set<V> visited,
        Consumer<V> visitor) {
    if (!visited.add(vertex)) {
        return;
    }

    visitor.accept(vertex);
    for (V neighbor : graph.getOrDefault(vertex, List.of())) {
        dfs(neighbor, graph, visited, visitor);
    }
}
```

`visited.add(vertex)` vừa kiểm tra vừa đánh dấu đỉnh trong một thao tác trên tập hợp đơn luồng. Nếu đồ thị được chia sẻ và cập nhật đồng thời, cần xác định thêm chính sách nhất quán cho cả adjacency list lẫn tập `visited`; một `Set` riêng lẻ không làm toàn bộ thuật toán DFS trở thành nguyên tử.

Đối với bài toán cây nhị phân, không cần tập visited nếu cấu trúc thực sự là cây và không có liên kết vòng. Nếu cấu trúc có thể chứa tham chiếu chéo hoặc chu trình, hãy xử lý như đồ thị thay vì giả định đó là cây.

## 13. Chọn thứ tự duyệt và hợp đồng iterator

Một API rõ ràng có thể cung cấp enum thứ tự thay vì buộc client gọi những phương thức rời rạc hoặc biết cấu trúc node. Hợp đồng nên nói rõ:

- Thứ tự mặc định của `iterator()` là gì.
- Các thứ tự khác được yêu cầu qua phương thức nào.
- Mỗi lần yêu cầu iterator có tạo trạng thái duyệt độc lập không.
- Cấu trúc cây có được phép thay đổi trong khi iterator đang chạy không.
- Iterator là fail-fast, snapshot hay yêu cầu client đồng bộ.
- Có cho phép giá trị phần tử `null` không.
- `remove()` có hỗ trợ hay không; nếu không thì ném `UnsupportedOperationException`.

Trong ví dụ `BinaryTree`, `iterator()` mặc định preorder, `traverse(order)` chọn thứ tự khác và mỗi iterator giữ stack riêng. Ví dụ chưa hỗ trợ sửa đổi cây trong khi duyệt. Một implementation thực tế cần giữ node bất biến, tạo snapshot cấu trúc, hoặc công bố chính sách phát hiện thay đổi rõ ràng. Không nên để client sửa trực tiếp con trỏ trái/phải trong khi iterator đang dùng chúng.

## Kết luận

Chọn preorder khi cần xử lý gốc trước các cây con, inorder khi cần thứ tự trái–gốc–phải (đặc biệt để liệt kê BST theo thứ tự sắp xếp), và postorder khi kết quả của các cây con phải sẵn sàng trước khi xử lý nút cha. Cả ba thứ tự đều thăm mỗi nút một lần, có thời gian O(n) và bộ nhớ phụ trợ O(h) với stack hoặc đệ quy. Một Iterator có thể đóng gói trạng thái stack và chỉ trả về giá trị nút, giúp client chọn chiến lược duyệt mà không phụ thuộc vào biểu diễn nội bộ của cây.
