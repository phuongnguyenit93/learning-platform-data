# Xử lý cây rỗng, nút lá và cây lệch sâu

Khi xây dựng iterator cho cây, ba trường hợp cần được xử lý ngay từ đầu là cây rỗng, nút lá và cây có chiều cao rất lớn do các nút nối lệch về một phía. Những trường hợp này ảnh hưởng trực tiếp đến điều kiện dừng, cách đưa nút vào cấu trúc phụ và mức sử dụng call stack.

Bài học dùng cây nhị phân để minh họa iterator duyệt inorder. Iterator được hiện thực bằng một stack tường minh, không dùng lời gọi đệ quy. Cách làm này xử lý được cây không có root, cây chỉ có một nút và cây lệch sâu mà không phụ thuộc vào giới hạn stack của thread.

## 1. Cây rỗng và nút lá là hai trạng thái khác nhau

Một cây nhị phân có thể biểu diễn bằng tham chiếu root. Nếu root là `null`, cây không có nút nào. Nếu root khác `null`, cây có ít nhất một nút.

~~~text
Cây rỗng:

root = null


Cây có một nút lá:

    root
      |
      v
     [A]
    /   \
  null  null


Cây có nút trong và các nút lá:

        [A]
       /   \
     [B]   [C]
           / \
         null null
~~~

Nút lá là nút không có con trái và không có con phải. Nút lá vẫn là phần tử hợp lệ của cây và phải được iterator trả về đúng một lần.

| Trường hợp | Điều kiện | Hành vi iterator |
|---|---|---|
| Cây rỗng | `root == null` | Không có phần tử; `hasNext()` trả `false`. |
| Nút lá | `left == null && right == null` | Trả giá trị của nút một lần, sau đó không còn phần tử từ nhánh đó. |
| Nút chỉ có con trái | `left != null && right == null` | Duyệt nhánh trái rồi trả nút; không cố truy cập con phải. |
| Nút chỉ có con phải | `left == null && right != null` | Trả nút rồi tiếp tục nhánh phải theo thứ tự inorder. |

Không nên dùng giá trị phần tử `null` để đại diện cho cây rỗng. Root là tham chiếu nút, còn giá trị bên trong nút là dữ liệu. Một cây có thể chứa nút với giá trị null nếu hợp đồng dữ liệu cho phép; iterator vẫn phải phân biệt nút đó với việc không có nút.

## 2. Cây lệch sâu và giới hạn của đệ quy

Cây cân bằng có chiều cao xấp xỉ `log2(n)`, nhưng cây không nhất thiết cân bằng. Nếu mỗi nút chỉ có một con phải, cây có dạng:

~~~text
[A]
  \
  [B]
    \
    [C]
      \
      [D]
        \
        [E]
~~~

Một cây như vậy có `n` nút nhưng chiều cao gần bằng `n`. Nếu duyệt bằng đệ quy, mỗi lời gọi giữ một frame trên call stack. Khi cây quá sâu, chương trình có thể ném `StackOverflowError`.

Ví dụ đệ quy inorder:

~~~java
void traverse(Node node) {
    if (node == null) {
        return;
    }

    traverse(node.left);
    visit(node.value);
    traverse(node.right);
}
~~~

Thuật toán này đúng về thứ tự, nhưng độ sâu lời gọi bằng chiều cao cây. Với cây lệch hàng chục nghìn hoặc hàng trăm nghìn nút, call stack có thể không đủ.

Dùng stack tường minh chuyển phần trạng thái cần lưu từ call stack sang heap. Iterator kiểm soát số nút đang chờ bằng một đối tượng `Deque`, nên không cần lồng nhiều lời gọi phương thức.

## 3. Thứ tự inorder và trạng thái iterator

Duyệt inorder của cây nhị phân thực hiện theo thứ tự:

1. Duyệt cây con trái.
2. Trả về giá trị của nút hiện tại.
3. Duyệt cây con phải.

Với cây:

~~~text
          [8]
         /   \
       [3]   [10]
       / \      \
     [1] [6]    [14]
         / \    /
        [4] [7][13]
~~~

Thứ tự inorder là:

~~~text
1, 3, 4, 6, 7, 8, 10, 13, 14
~~~

Iterator dùng stack để lưu các nút đã đi qua nhánh trái nhưng chưa trả về. Khi khởi tạo, nó đẩy root và toàn bộ đường đi xuống con trái nhất. Nút ở đỉnh stack là nút tiếp theo cần trả về.

Sau khi lấy một nút khỏi stack, iterator đi vào cây con phải của nút đó và đẩy toàn bộ đường trái của cây con phải vào stack. Như vậy, nút tiếp theo luôn nằm ở đỉnh stack.

| Trạng thái | Stack (đỉnh ở bên phải) | Phần tử tiếp theo |
|---|---|---|
| Khởi tạo | 8, 3, 1 | 1 |
| Trả 1 | 8, 3 | 3 |
| Trả 3, đẩy nhánh trái của 6 | 8, 6, 4 | 4 |
| Trả 4 | 8, 6 | 6 |
| Trả 6, đẩy nhánh trái của 7 | 8, 7 | 7 |
| Trả 7 | 8 | 8 |
| Trả 8, đẩy đường trái của 10 | 10, 14, 13 | 13 |
| Trả 13 | 10, 14 | 14 |
| Trả 14 | 10 | 10 |
| Trả 10 | Rỗng | Hết |

Các giá trị trong stack là các nút, không phải giá trị phần tử. Điều này cho phép cây có giá trị null nếu thiết kế node cho phép, vì `ArrayDeque` không cần chứa null node.

## 4. Hiện thực cây và InOrderIterator không đệ quy

Ví dụ sau định nghĩa cây nhị phân bất biến. Node giữ giá trị, con trái và con phải. Root có thể null để biểu diễn cây rỗng.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class BinaryTree<E> implements Iterable<E> {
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
        return new InOrderIterator<>(root);
    }

    private static final class InOrderIterator<E> implements Iterator<E> {
        private final Deque<Node<E>> stack = new ArrayDeque<>();

        private InOrderIterator(Node<E> root) {
            pushLeftPath(root);
        }

        private void pushLeftPath(Node<E> node) {
            Node<E> current = node;

            while (current != null) {
                stack.push(current);
                current = current.left;
            }
        }

        @Override
        public boolean hasNext() {
            return !stack.isEmpty();
        }

        @Override
        public E next() {
            if (stack.isEmpty()) {
                throw new NoSuchElementException();
            }

            Node<E> current = stack.pop();
            pushLeftPath(current.right);
            return current.value;
        }

        @Override
        public void remove() {
            throw new UnsupportedOperationException(
                "Iterator của BinaryTree chỉ hỗ trợ đọc."
            );
        }
    }
}
~~~

Điểm quan trọng của triển khai:

- Khi root null, `pushLeftPath(null)` không đẩy nút nào. Stack rỗng ngay từ đầu.
- Khi gặp nút lá, iterator pop nút đó rồi gọi `pushLeftPath(null)`; stack chỉ còn các tổ tiên đang chờ.
- Khi cây lệch sâu, vòng lặp `while` đưa các nút vào stack mà không tạo lời gọi đệ quy.
- Mỗi nút được đẩy vào stack một lần và pop ra một lần.
- `hasNext()` chỉ kiểm tra stack, không tiêu thụ nút.
- `next()` ném `NoSuchElementException` khi stack rỗng.
- `remove()` được công bố rõ là không hỗ trợ vì cây ví dụ bất biến.

Constructor không cần từ chối root null: cây rỗng là trạng thái hợp lệ. Nếu ứng dụng yêu cầu cây luôn có root, điều kiện đó nên nằm trong hợp đồng của Aggregate và được kiểm tra ở constructor; iterator vẫn cần xác định rõ hành vi nếu nhận cấu trúc rỗng.

## 5. Vì sao stack tường minh xử lý được cây lệch?

Giả sử cây có 5 nút nối theo nhánh trái:

~~~text
       [E]
       /
     [D]
     /
   [C]
   /
 [B]
 /
[A]
~~~

Khi iterator được tạo, `pushLeftPath(root)` lần lượt đẩy E, D, C, B, A. Đỉnh stack là A. Sau mỗi lần pop, iterator không gọi lại chính nó; nó chỉ đẩy đường trái của cây con phải nếu có.

Với cây lệch phải:

~~~text
[A]
  \
  [B]
    \
    [C]
      \
      [D]
~~~

Khởi tạo chỉ đẩy A vì không có con trái. Sau khi trả A, iterator đẩy đường trái của B, rồi tiếp tục như vậy. Stack có thể chỉ chứa một nút tại một thời điểm.

Stack phụ thuộc vào chiều cao cây:

- Cây cân bằng: chiều cao xấp xỉ `O(log n)`.
- Cây lệch: chiều cao có thể là `O(n)`.
- Cây rỗng: stack có 0 nút.

Cách lặp không loại bỏ nhu cầu lưu trạng thái. Nó chuyển trạng thái từ call stack sang heap và cho phép kiểm soát rõ ràng cấu trúc dữ liệu phụ.

## 6. Xử lý cây chỉ có một nút và cây có nhiều nút lá

Cây chỉ có một nút là trường hợp biên quan trọng vì root đồng thời là nút lá:

~~~text
root
 |
[A]
/ \
null null
~~~

Khi iterator được tạo, stack chứa A. Lần `next()` đầu trả A và stack trở thành rỗng. `hasNext()` sau đó trả false.

Với cây có nhiều nút lá, iterator không cần xử lý lá bằng một nhánh đặc biệt. Quy tắc chung `pushLeftPath(node)` tự bỏ qua null. Khi pop một nút lá, cả cây con phải lẫn đường trái của nó đều không tồn tại; stack còn lại chỉ chứa các tổ tiên đang chờ.

Ví dụ:

~~~text
       [8]
      /   \
    [4]   [12]
   /  \   /  \
 [2] [6] [10] [14]
~~~

Inorder là `2, 4, 6, 8, 10, 12, 14`. Tất cả bốn nút ở tầng dưới đều là lá và đều được trả về đúng một lần.

## 7. Phân biệt cây lệch với đồ thị có chu trình

Cây là cấu trúc phân cấp không có chu trình theo quan hệ cha-con. Một đồ thị tổng quát có thể chứa chu trình hoặc nhiều đường đi đến cùng một đỉnh. Vì vậy, thuật toán duyệt đồ thị thường cần tập `visited` để không lặp vô hạn.

Ví dụ đồ thị có chu trình:

~~~text
A ---- B
|      |
|      |
D ---- C
~~~

Nếu duyệt đồ thị mà không đánh dấu đỉnh đã thăm, iterator có thể đi A → B → C → D → A → ... mãi mãi. Với cây không có chu trình, một iterator duyệt đúng cấu trúc cha-con không cần tập visited để tránh quay vòng.

Nếu một cấu trúc được gọi là “cây” nhưng có thể chia sẻ cùng một node con từ nhiều cha hoặc có liên kết ngược, nó không còn là cây thuần theo giả định của thuật toán này. Khi đó cần xác định đó là DAG hay graph và bổ sung cơ chế visited phù hợp.

Bài học này tập trung vào cây nhị phân với mỗi node có tối đa một cha trong cấu trúc. Không dùng iterator inorder cho đồ thị tổng quát nếu chưa định nghĩa thứ tự duyệt và cách xử lý chu trình.

## 8. Độ phức tạp thời gian và bộ nhớ

Với cây có `n` nút và chiều cao `h`:

| Hoạt động | Độ phức tạp |
|---|---|
| Khởi tạo iterator | `O(h)` vì đẩy đường trái đầu tiên |
| Một lần `hasNext()` | `O(1)` |
| Một lần `next()` | `O(1)` khấu hao; một lần có thể đẩy nhiều nút |
| Duyệt toàn bộ cây | `O(n)` |
| Bộ nhớ stack phụ | `O(h)` |
| Cây cân bằng | `h = O(log n)` |
| Cây lệch sâu | `h = O(n)` |

Mỗi node được push và pop đúng một lần trong một lượt duyệt. Tổng công việc của các lần đẩy đường trái là tuyến tính theo số nút, dù một lần `next()` riêng lẻ có thể phải đẩy nhiều nút.

Dùng stack tường minh không biến cây lệch thành cây cân bằng. Nó tránh giới hạn call stack và cho phép iterator xử lý cây sâu bằng bộ nhớ heap có thể quản lý, nhưng bộ nhớ phụ vẫn có thể tăng đến O(n) ở cây lệch trái.

Nếu cây có thể lớn và cần thao tác tìm kiếm thường xuyên, cân nhắc cấu trúc tự cân bằng như AVL hoặc Red-Black Tree. Tuy nhiên, việc cân bằng cấu trúc là trách nhiệm của collection; iterator vẫn có thể dùng cùng ý tưởng duyệt inorder.

## 9. Kiểm thử cây rỗng, nút lá và cây lệch sâu

Bộ kiểm thử nên bao phủ các trường hợp có ảnh hưởng đến điều kiện dừng và độ sâu. Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class BinaryTreeIteratorTest {
    private static <E> List<E> collect(Iterable<E> tree) {
        List<E> result = new ArrayList<>();

        for (E value : tree) {
            result.add(value);
        }

        return result;
    }

    @Test
    void emptyTreeHasNoElements() {
        BinaryTree<Integer> tree = new BinaryTree<>(null);
        Iterator<Integer> iterator = tree.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertEquals(0, collect(tree).size());
    }

    @Test
    void singleLeafIsReturnedExactlyOnce() {
        BinaryTree.Node<Integer> leaf =
            new BinaryTree.Node<>(42, null, null);
        BinaryTree<Integer> tree = new BinaryTree<>(leaf);

        assertEquals(Arrays.asList(42), collect(tree));
        assertEquals(42, tree.iterator().next());
    }

    @Test
    void inorderVisitsLeftNodeAndRightInOrder() {
        BinaryTree.Node<Integer> root =
            new BinaryTree.Node<>(
                8,
                new BinaryTree.Node<>(
                    3,
                    new BinaryTree.Node<>(1, null, null),
                    new BinaryTree.Node<>(
                        6,
                        new BinaryTree.Node<>(4, null, null),
                        new BinaryTree.Node<>(7, null, null)
                    )
                ),
                new BinaryTree.Node<>(
                    10,
                    null,
                    new BinaryTree.Node<>(
                        14,
                        new BinaryTree.Node<>(13, null, null),
                        null
                    )
                )
            );

        assertEquals(
            Arrays.asList(1, 3, 4, 6, 7, 8, 10, 13, 14),
            collect(new BinaryTree<>(root))
        );
    }

    @Test
    void deeplyLeftSkewedTreeDoesNotRequireRecursion() {
        final int depth = 20_000;
        BinaryTree.Node<Integer> root = null;

        for (int value = 0; value < depth; value++) {
            root = new BinaryTree.Node<>(value, root, null);
        }

        List<Integer> values = collect(new BinaryTree<>(root));

        assertEquals(depth, values.size());
        assertEquals(Integer.valueOf(0), values.get(0));
        assertEquals(Integer.valueOf(depth - 1), values.get(depth - 1));
    }

    @Test
    void deeplyRightSkewedTreeIsFullyVisited() {
        final int depth = 20_000;
        BinaryTree.Node<Integer> root = null;

        for (int value = depth - 1; value >= 0; value--) {
            root = new BinaryTree.Node<>(value, null, root);
        }

        List<Integer> values = collect(new BinaryTree<>(root));

        assertEquals(depth, values.size());
        assertEquals(Integer.valueOf(0), values.get(0));
        assertEquals(Integer.valueOf(depth - 1), values.get(depth - 1));
    }

    @Test
    void iteratorRemoveIsExplicitlyUnsupported() {
        BinaryTree<Integer> tree = new BinaryTree<>(
            new BinaryTree.Node<>(1, null, null)
        );
        Iterator<Integer> iterator = tree.iterator();

        iterator.next();
        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

Lưu ý khi kiểm thử:

- Test cây rỗng phải xác nhận cả `hasNext()` và ngoại lệ của `next()`.
- Test nút lá phải xác nhận phần tử chỉ xuất hiện một lần.
- Test cây cân đối xác nhận đúng thứ tự inorder.
- Test cây lệch trái buộc stack giữ đường đi sâu; test cây lệch phải kiểm tra chuỗi node không có nhánh trái.
- Dùng kích thước đủ lớn để phát hiện triển khai đệ quy không phù hợp, nhưng giữ giới hạn phù hợp với môi trường CI.
- Kiểm thử `remove()` theo đúng chính sách mà iterator công bố.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Giả định root luôn khác null | Cây rỗng gây NullPointerException | Cho phép root null và để stack rỗng |
| Không kiểm tra null khi đẩy con | Cấu trúc stack có thể lỗi | Chỉ push node khác null |
| Bỏ qua nút lá | Mất phần tử ở cuối nhánh | Pop mọi node đã được đưa vào stack |
| Dùng đệ quy trên cây lệch sâu | Có thể StackOverflowError | Dùng stack tường minh |
| `next()` trả null khi hết | Che giấu lỗi giao thức | Ném NoSuchElementException |
| `hasNext()` thay đổi trạng thái không kiểm soát | Có thể bỏ sót hoặc lặp phần tử | Chỉ kiểm tra stack; không pop trong hasNext |
| Dùng iterator cây cho graph có chu trình | Có thể duyệt vô hạn | Dùng visited và định nghĩa traversal riêng |

Đặc biệt, không được dùng `null` làm dấu hiệu hết dữ liệu nếu node có thể chứa giá trị null. Iterator trả về giá trị của node; trạng thái còn phần tử được quyết định bởi stack node.

## 11. Checklist hoàn thiện iterator cho cây

Trước khi hoàn tất iterator cho cấu trúc cây, hãy xác nhận:

1. Cây rỗng được biểu diễn rõ ràng và iterator tạo ra không có phần tử.
2. Nút lá vẫn được trả về đúng một lần.
3. Nút thiếu một trong hai nhánh được xử lý mà không truy cập null như một node thật.
4. Thứ tự duyệt được xác định rõ: inorder, preorder, postorder hoặc level-order.
5. Cây lệch sâu không phụ thuộc vào đệ quy nếu chiều cao có thể lớn.
6. `hasNext()` chỉ kiểm tra trạng thái và không tiêu thụ phần tử.
7. `next()` ném `NoSuchElementException` khi hết.
8. Bộ nhớ phụ được đánh giá theo chiều cao cây, không chỉ theo số nút.
9. Nếu cấu trúc có chu trình hoặc chia sẻ node, dùng thuật toán graph với visited thay vì giả định là cây.
10. Kiểm thử có cây rỗng, cây một nút, cây nhiều lá, cây lệch trái và cây lệch phải.

Iterator cho cây cần giữ đúng hợp đồng duyệt trong cả cấu trúc đơn giản lẫn trường hợp biên. Với cây rỗng, stack không có nút; với nút lá, iterator chỉ trả nút đó rồi tiếp tục; với cây lệch sâu, stack tường minh thay thế call stack đệ quy. Thiết kế trạng thái như vậy giúp lượt duyệt có điều kiện dừng rõ ràng, không bỏ sót nút và có thể xử lý cây có chiều cao lớn.

