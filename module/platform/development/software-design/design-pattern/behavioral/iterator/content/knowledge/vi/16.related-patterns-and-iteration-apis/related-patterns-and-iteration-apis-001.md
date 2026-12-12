# Iterator và Composite khi duyệt cấu trúc phân cấp

## Mục tiêu

Sau bài học này, bạn có thể:

- Giải thích cách mẫu Composite biểu diễn cấu trúc phân cấp bằng các đối tượng thành phần và đối tượng chứa.
- Phân biệt trách nhiệm của Composite với trách nhiệm của Iterator.
- Thiết kế iterator duyệt toàn bộ cây theo chiều sâu (depth-first) hoặc chiều rộng (breadth-first).
- Phân biệt iterator duyệt các con trực tiếp với iterator duyệt toàn bộ hậu duệ.
- Chọn cách duyệt đệ quy, iterator tường minh hoặc API như `Iterable` và `Spliterator` theo nhu cầu.
- Xác định hợp đồng khi cấu trúc cây thay đổi trong lúc duyệt và xử lý chu trình nếu cấu trúc thực tế là đồ thị.
- Viết kiểm thử cho thứ tự, cây rỗng, nút lá, iterator độc lập và trạng thái hết phần tử.

## Bài toán: một cấu trúc có nhiều cấp

Nhiều mô hình trong phần mềm có dạng phân cấp:

- Thư mục chứa thư mục con và tệp.
- Thành phần giao diện chứa các thành phần giao diện khác.
- Danh mục chứa danh mục con và sản phẩm.
- Cây cú pháp chứa biểu thức con.
- Tổ chức chứa phòng ban và nhân viên.

Ví dụ, một cây thư mục:

~~~text
workspace/
├── docs/
│   ├── guide.md
│   └── api.md
└── images/
    └── logo.png
~~~

Mã khách muốn xử lý từng nút theo một thứ tự xác định, nhưng không muốn viết riêng logic cho thư mục, thư mục con và tệp ở mọi nơi. Composite giúp biểu diễn các cấp bằng một kiểu thành phần chung. Iterator giúp duyệt các thành phần theo một chính sách mà không để mã khách tự quản lý ngăn xếp hoặc hàng đợi.

Hai mẫu giải quyết hai vấn đề liên quan nhưng khác nhau:

- **Composite** mô hình hóa quan hệ chứa và cấu trúc phân cấp.
- **Iterator** mô hình hóa cách đi qua các phần tử và lưu trạng thái vị trí duyệt.

Một đối tượng Composite không tự quyết định duy nhất một thứ tự duyệt. Cùng một cây có thể được duyệt theo chiều sâu, chiều rộng, chỉ các nút lá hoặc chỉ các nút thỏa điều kiện.

## Composite cung cấp cấu trúc thành phần

Mẫu Composite thường có ba vai trò:

| Vai trò | Trách nhiệm | Ví dụ cây thư mục |
|---|---|---|
| Component | Định nghĩa giao diện chung cho nút lá và nút chứa. | `TreeNode` |
| Leaf | Đại diện đối tượng không chứa thành phần con. | `FileNode` |
| Composite | Chứa và quản lý danh sách thành phần con. | `DirectoryNode` |

Một giao diện đơn giản cho cây:

~~~java
import java.util.List;

interface TreeNode {
    String name();

    // Chỉ trả về các con trực tiếp của nút này.
    List<TreeNode> children();
}
~~~

Nút lá không có con:

~~~java
import java.util.List;
import java.util.Objects;

final class FileNode implements TreeNode {
    private final String name;

    FileNode(String name) {
        this.name = Objects.requireNonNull(name);
    }

    @Override
    public String name() {
        return name;
    }

    @Override
    public List<TreeNode> children() {
        return List.of();
    }
}
~~~

Nút Composite giữ danh sách con:

~~~java
import java.util.List;
import java.util.Objects;

final class DirectoryNode implements TreeNode {
    private final String name;
    private final List<TreeNode> children;

    DirectoryNode(String name, List<? extends TreeNode> children) {
        this.name = Objects.requireNonNull(name);
        this.children = List.copyOf(children);
    }

    @Override
    public String name() {
        return name;
    }

    @Override
    public List<TreeNode> children() {
        return children;
    }
}
~~~

`DirectoryNode` và `FileNode` đều là `TreeNode`. Mã khách có thể gọi `name()` và `children()` mà không cần ép kiểu để kiểm tra một nút có phải thư mục hay tệp. Với nút lá, danh sách con rỗng.

Trong ví dụ này, cấu trúc được làm bất biến sau khi tạo: `List.copyOf` tạo danh sách con không thể sửa qua tham chiếu được trả về. Điều này giúp hợp đồng duyệt đơn giản và tránh việc một iterator đang giữ iterator con bị thay đổi bất ngờ.

Hợp đồng của `TreeNode.children()` nên quy định danh sách trả về luôn khác null và không chứa phần tử null. Các iterator ở bài này dùng `null` để biểu thị trạng thái hết phần tử, nên mỗi nút thực tế phải là một đối tượng hợp lệ. `List.copyOf` trong `DirectoryNode` từ chối phần tử null ngay lúc tạo.

## Composite không đồng nghĩa với một kiểu duyệt

Phương thức `children()` chỉ trả về các con trực tiếp. Nó không tự đi sâu vào các cấp bên dưới.

Với cây:

~~~text
root
├── docs
│   └── guide.md
└── images
    └── logo.png
~~~

`root.children()` chỉ trả `docs` và `images`. Nó không trả `guide.md` hay `logo.png`. Muốn duyệt toàn bộ cây, phải định nghĩa chính sách đệ quy hoặc iterator kết hợp các danh sách con.

Điều này quan trọng vì nhiều API dễ bị hiểu nhầm:

- Iterator của danh sách con chỉ duyệt một cấp.
- Iterator của cây có thể duyệt nút gốc và mọi hậu duệ.
- Iterator lá chỉ trả về các nút không có con.
- Iterator theo điều kiện có thể bỏ qua một số nút nhưng vẫn duyệt qua con của chúng.

Hãy đặt tên và mô tả API để người gọi biết rõ iterator trả về tập phần tử nào và thứ tự ra sao.

## Iterator và Composite phân chia trách nhiệm

Có thể đặt phương thức `iterator()` trực tiếp trên đối tượng cây hoặc cung cấp một lớp iterator bên ngoài.

~~~text
DirectoryNode / FileNode
        |
        | children()
        v
    Cấu trúc cây
        ^
        |
   PreOrderIterator
        |
        | next()
        v
   TreeNode kế tiếp
        |
        v
      Mã khách
~~~

Composite quản lý quan hệ cha-con. Iterator quản lý trạng thái duyệt như ngăn xếp các iterator con, nút kế tiếp và thứ tự ghé thăm.

Nhờ tách trách nhiệm:

- Có thể thêm kiểu duyệt mới mà không thay đổi cách Composite lưu trữ.
- Có thể thay cấu trúc nội bộ của nút chứa mà không bắt mã khách tự viết lại vòng lặp.
- Nhiều iterator có thể duyệt cùng cây độc lập, mỗi iterator có trạng thái riêng.
- Mã khách có thể dừng sớm sau một số nút mà không phải tạo trước danh sách toàn bộ cây.

## Duyệt chiều sâu trước (pre-order depth-first)

Duyệt pre-order ghé thăm một nút trước khi duyệt các con của nó. Với mỗi nút, ta xử lý nút hiện tại, sau đó đi sâu vào từng nhánh theo thứ tự con.

Với cây ví dụ, thứ tự pre-order là:

~~~text
root
docs
guide.md
images
logo.png
~~~

Quy tắc:

1. Trả về nút gốc.
2. Nếu nút hiện tại có con, duyệt con đầu tiên trước.
3. Khi một nhánh hết, quay lại nhánh cha gần nhất còn con chưa duyệt.
4. Kết thúc khi mọi iterator con trong ngăn xếp đều hết phần tử.

### Cài đặt PreOrderIterator

Có thể dùng một ngăn xếp chứa iterator của các danh sách con. Mỗi khung trong ngăn xếp đại diện cho danh sách con đang được duyệt tại một cấp.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

final class PreOrderIterator implements Iterator<TreeNode> {
    private final Deque<Iterator<TreeNode>> parents =
        new ArrayDeque<>();

    private TreeNode next;

    PreOrderIterator(TreeNode root) {
        this.next = Objects.requireNonNull(root);
    }

    @Override
    public boolean hasNext() {
        return next != null;
    }

    @Override
    public TreeNode next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        TreeNode current = next;

        Iterator<TreeNode> childIterator =
            current.children().iterator();

        if (childIterator.hasNext()) {
            parents.push(childIterator);
        }

        advance();
        return current;
    }

    private void advance() {
        next = null;

        while (!parents.isEmpty()) {
            Iterator<TreeNode> children = parents.peek();

            if (children.hasNext()) {
                next = children.next();
                return;
            }

            parents.pop();
        }
    }
}
~~~

Cách hoạt động của `next()`:

- Lưu nút kế tiếp vào biến `current` để trả về.
- Lấy iterator danh sách con của nút đó.
- Nếu có con, đẩy iterator con lên đỉnh ngăn xếp.
- Gọi `advance()` để tìm nút tiếp theo.
- Trả nút hiện tại cho mã khách.

`advance()` luôn ưu tiên iterator ở đỉnh ngăn xếp. Khi iterator con hết phần tử, nó bị lấy ra khỏi ngăn xếp; iterator của cấp cha tiếp tục từ vị trí đã dừng.

### Theo dõi trạng thái ngăn xếp

Giả sử cây có cấu trúc:

~~~text
root
├── docs
│   └── guide.md
└── images
    └── logo.png
~~~

| Nút vừa trả về | Hành động trước khi tìm nút kế tiếp | Nút kế tiếp |
|---|---|---|
| `root` | Đẩy iterator `[docs, images]` | `docs` |
| `docs` | Đẩy iterator `[guide.md]` lên trên iterator của root | `guide.md` |
| `guide.md` | Iterator con hết, quay lại iterator của root | `images` |
| `images` | Đẩy iterator `[logo.png]` | `logo.png` |
| `logo.png` | Các iterator con hết; mọi khung được lấy khỏi ngăn xếp | Hết |

Ngăn xếp chỉ lưu iterator của các cấp đang hoạt động, không cần đẩy tất cả nút con của mọi cấp vào một danh sách kết quả. Với cây có chiều cao `h`, phần trạng thái điều hướng của cách triển khai này thường là `O(h)`, ngoài bộ nhớ do chính cấu trúc cây sử dụng.

### Duyệt bằng đệ quy và bằng iterator

Một hàm đệ quy có thể viết ngắn hơn:

~~~java
void visit(TreeNode node) {
    process(node);

    for (TreeNode child : node.children()) {
        visit(child);
    }
}
~~~

Đệ quy phù hợp khi cây nông, thao tác đơn giản và không cần tạm dừng giữa các phần tử. Iterator tường minh hữu ích khi:

- Người gọi cần điều khiển thời điểm lấy phần tử kế tiếp.
- Có thể dừng duyệt sớm.
- Muốn ghép iterator với filtering hoặc mapping adapter.
- Cây có thể rất sâu và không muốn phụ thuộc vào call stack của JVM.
- Muốn có nhiều chính sách duyệt khác nhau qua cùng một giao diện.

### Post-order: xử lý con trước cha

Một chiến lược DFS khác là post-order. Với mỗi nút, iterator duyệt hết các cây con trước rồi mới trả về nút cha. Thứ tự trên cây ví dụ là:

~~~text
guide.md
api.md
docs
logo.png
images
root
~~~

Post-order phù hợp khi thao tác trên nút cha phụ thuộc kết quả của các con, chẳng hạn tính tổng dung lượng thư mục, giải phóng tài nguyên theo thứ tự từ dưới lên hoặc tính giá trị của cây biểu thức. Iterator post-order thường phải ghi nhớ trạng thái của từng khung (ví dụ đã mở rộng con hay chưa) để biết khi nào một nút đã sẵn sàng được trả về.

| Thứ tự | Quy tắc | Tác vụ ví dụ |
|---|---|---|
| Pre-order | Trả cha trước, sau đó duyệt con. | Hiển thị cây, tạo đường dẫn hoặc đánh số nút khi vào nhánh. |
| Post-order | Duyệt con trước, trả cha sau. | Tính tổng từ lá lên, xóa cây hoặc đánh giá biểu thức. |
| Breadth-first | Duyệt hết một cấp trước cấp tiếp theo. | Tìm nút gần gốc nhất hoặc hiển thị theo tầng. |

## Duyệt chiều rộng trước (breadth-first)

Breadth-first ghé thăm các nút theo từng cấp: xử lý gốc, rồi toàn bộ con trực tiếp, sau đó mới tới các cháu.

Với cùng cây, thứ tự breadth-first là:

~~~text
root
docs
images
guide.md
logo.png
~~~

Khác với pre-order dùng ngăn xếp, breadth-first dùng hàng đợi FIFO:

1. Đưa nút gốc vào hàng đợi.
2. Lấy nút đầu hàng đợi và trả về.
3. Đưa các con trực tiếp của nút đó vào cuối hàng đợi.
4. Lặp lại cho tới khi hàng đợi rỗng.

~~~java
import java.util.ArrayDeque;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Queue;

final class BreadthFirstIterator implements Iterator<TreeNode> {
    private final Queue<TreeNode> pending = new ArrayDeque<>();

    BreadthFirstIterator(TreeNode root) {
        pending.add(root);
    }

    @Override
    public boolean hasNext() {
        return !pending.isEmpty();
    }

    @Override
    public TreeNode next() {
        if (pending.isEmpty()) {
            throw new NoSuchElementException();
        }

        TreeNode current = pending.remove();

        for (TreeNode child : current.children()) {
            pending.add(child);
        }

        return current;
    }
}
~~~

Khác biệt về bộ nhớ:

| Chiến lược | Cấu trúc điều khiển | Bộ nhớ phụ điển hình |
|---|---|---|
| DFS pre-order | Ngăn xếp iterator con | `O(h)` với cách lưu iterator theo cấp |
| BFS | Hàng đợi nút đang chờ | `O(w)`, với `w` là bề rộng tối đa của frontier |

DFS thường tiết kiệm bộ nhớ với cây rộng nhưng nông. BFS hữu ích khi cần tìm nút gần gốc nhất theo số cạnh hoặc xử lý theo từng cấp, nhưng hàng đợi có thể lớn nếu một cấp có rất nhiều nút.

Không có thứ tự nào luôn đúng. Chọn theo yêu cầu nghiệp vụ: tìm kiếm theo độ sâu, xử lý theo cấp, hiển thị cây, tính toán kích thước hoặc thu thập các nút thỏa điều kiện.

## Đưa iterator cây vào Iterable

Nếu muốn mã khách dùng enhanced for, có thể bọc gốc cây trong một đối tượng triển khai `Iterable<TreeNode>`:

~~~java
import java.util.Iterator;
import java.util.Objects;

final class Tree implements Iterable<TreeNode> {
    private final TreeNode root;

    Tree(TreeNode root) {
        this.root = Objects.requireNonNull(root);
    }

    @Override
    public Iterator<TreeNode> iterator() {
        return new PreOrderIterator(root);
    }
}
~~~

Sử dụng:

~~~java
Tree tree = new Tree(root);

for (TreeNode node : tree) {
    System.out.println(node.name());
}
~~~

Mỗi lần gọi `tree.iterator()` tạo một `PreOrderIterator` mới. Vì vậy, hai vòng lặp có trạng thái duyệt riêng:

~~~java
Iterator<TreeNode> first = tree.iterator();
Iterator<TreeNode> second = tree.iterator();

System.out.println(first.next().name());  // root
System.out.println(first.next().name());  // docs

System.out.println(second.next().name()); // root
~~~

Nếu trả về cùng một iterator được lưu sẵn trong đối tượng Tree, các vòng lặp sẽ chia sẻ cursor và có thể làm mất phần tử của nhau. `Iterable` nên tạo iterator mới cho mỗi lượt duyệt độc lập, trừ khi API mô tả rõ một cursor dùng chung.

## Duyệt chỉ nút lá hoặc lọc theo điều kiện

Composite thường chứa cả nút trung gian lẫn nút lá. Tùy tác vụ, mã khách có thể chỉ cần tệp, chỉ cần thư mục hoặc chỉ các nút có tên phù hợp.

Một lựa chọn là duyệt toàn cây rồi lọc ở vòng lặp:

~~~java
for (TreeNode node : tree) {
    if (node.children().isEmpty()) {
        processLeaf(node);
    }
}
~~~

Cách này đơn giản, nhưng mã khách vẫn phải biết cách xác định nút lá. Có thể đóng gói điều kiện thành một iterator lọc. Iterator lọc cần lưu phần tử phù hợp tiếp theo vì nó có thể phải đọc qua nhiều nút không thỏa điều kiện.

Một ví dụ rút gọn:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

final class FilteringIterator<T> implements Iterator<T> {
    private final Iterator<T> source;
    private final Predicate<? super T> predicate;

    private T next;
    private boolean ready;

    FilteringIterator(
            Iterator<T> source,
            Predicate<? super T> predicate) {
        this.source = Objects.requireNonNull(source);
        this.predicate = Objects.requireNonNull(predicate);
    }

    @Override
    public boolean hasNext() {
        if (ready) {
            return true;
        }

        while (source.hasNext()) {
            T candidate = source.next();

            if (predicate.test(candidate)) {
                next = candidate;
                ready = true;
                return true;
            }
        }

        return false;
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        T result = next;
        next = null;
        ready = false;
        return result;
    }
}
~~~

Khi dùng với cây:

~~~java
Iterator<TreeNode> leaves = new FilteringIterator<>(
    tree.iterator(),
    node -> node.children().isEmpty()
);

while (leaves.hasNext()) {
    processLeaf(leaves.next());
}
~~~

Trong adapter này, `hasNext()` có thể tiêu thụ một số phần tử nguồn để tìm nút phù hợp, nhưng chỉ cache một kết quả. Gọi `hasNext()` nhiều lần liên tiếp không làm mất phần tử đã cache và không kiểm tra predicate lặp trên cùng phần tử.

Đây là điểm khác biệt so với mapping iterator một-một: mapping thường chuyển đổi đúng một phần tử cho mỗi lần `next()`, còn filtering có thể bỏ qua nhiều phần tử nguồn trước khi trả một phần tử.

## Iterator và Visitor khi thao tác trên cây

Iterator trả lời câu hỏi: "Nút nào tiếp theo theo thứ tự duyệt này?"

Visitor trả lời câu hỏi: "Thực hiện thao tác nào khi gặp một loại nút?"

Hai mẫu có thể kết hợp:

~~~java
for (TreeNode node : tree) {
    visitor.visit(node);
}
~~~

Khi cấu trúc nút có nhiều loại và mỗi loại cần xử lý khác nhau, Visitor có thể cung cấp phương thức riêng cho từng loại. Iterator vẫn quyết định thứ tự đi qua cây.

| Tiêu chí | Iterator | Visitor |
|---|---|---|
| Trọng tâm | Trạng thái và thứ tự duyệt | Hành vi thực hiện trên từng loại phần tử |
| Mở rộng | Thêm chiến lược duyệt mới | Thêm thao tác mới trên cấu trúc phần tử |
| Biết loại nút | Không nhất thiết | Thường cần phân biệt loại phần tử |
| Kết hợp | Có thể cung cấp phần tử cho visitor | Có thể được gọi tại mỗi bước của iterator |

Nếu chỉ cần in tên tất cả nút, iterator và một hàm xử lý đơn giản thường đủ. Nếu cần nhiều thao tác như tính dung lượng, kiểm tra quyền, xuất định dạng hoặc phân tích cú pháp trên nhiều loại nút, Visitor có thể giúp gom từng thao tác thành một đối tượng riêng.

## Khi nào dùng Spliterator hoặc Stream?

`Iterator` phù hợp cho một lượt duyệt tuần tự do mã khách điều khiển. Java còn có `Spliterator`, giao diện hỗ trợ duyệt và có thể chia một phần dữ liệu thành các phần nhỏ qua `trySplit()`.

Với cây, một `Spliterator` tùy chỉnh có thể chia các nhánh con để xử lý song song, nhưng việc chia cần cân bằng tải và giữ đúng các đặc tính được khai báo như thứ tự hoặc kích thước. Không nên khai báo `SIZED` hay `SUBSIZED` nếu không thể bảo đảm chính xác.

`Iterable` có phương thức `spliterator()` mặc định dựa trên iterator. Nếu chỉ triển khai `Iterator`, ứng dụng vẫn có thể dùng các API tuần tự:

Spliterator mặc định được tạo từ iterator thường không biết trước kích thước và không nhất thiết chia nhỏ hiệu quả. Nếu cần stream song song hoặc cần đặc tính như `ORDERED` và `SIZED`, hãy triển khai hoặc cung cấp `Spliterator` riêng và chỉ khai báo những đặc tính mà cây thật sự bảo đảm.

~~~java
tree.spliterator();

for (TreeNode node : tree) {
    process(node);
}
~~~

Có thể tạo stream từ iterable:

~~~java
import java.util.stream.StreamSupport;

Stream<TreeNode> nodes =
    StreamSupport.stream(tree.spliterator(), false);

nodes.forEach(node -> process(node));
~~~

Tham số `false` yêu cầu stream tuần tự. Muốn xử lý song song, cần đánh giá khả năng chia nhánh, tính an toàn luồng của thao tác xử lý và đặc tính thứ tự của cây. Không nên chỉ đổi sang `parallel()` vì nghĩ rằng mọi cây đều chia tải tốt.

## Thay đổi cấu trúc khi iterator đang duyệt

Iterator cây cần có hợp đồng rõ nếu Composite có thể thay đổi trong lúc duyệt.

Trong ví dụ `DirectoryNode` ở trên, danh sách con được sao chép bằng `List.copyOf` và không thể sửa sau khi tạo. Các trường tên và danh sách con đều là `final`. Với các nút được tạo theo cách này, cấu trúc phân cấp ổn định trong suốt lượt duyệt.

Nếu Composite có thể thay đổi, cần chọn một chính sách:

- **Không cho sửa trong lượt duyệt:** tài liệu hóa rằng cấu trúc phải ổn định cho tới khi iterator kết thúc.
- **Fail-fast:** cây duy trì phiên bản cấu trúc; iterator ghi nhận phiên bản lúc tạo và phát hiện thay đổi ngoài iterator.
- **Snapshot:** iterator duyệt ảnh chụp các danh sách con tại một thời điểm được xác định.
- **Weakly consistent:** cho phép cập nhật đồng thời và mô tả rõ phần tử nào có thể xuất hiện trong lượt duyệt.

Không được giả định iterator cây tự động an toàn chỉ vì nó dùng ngăn xếp. Các danh sách con vẫn có thể bị thay đổi bởi mã khác.

Nếu iterator giữ trực tiếp iterator của từng danh sách con kiểu `ArrayList`, việc sửa danh sách đó ngoài iterator có thể làm iterator con fail-fast. Ngoại lệ sẽ truyền qua iterator cây nếu không được bắt và chuyển đổi.

### Snapshot toàn cây cần một ranh giới nhất quán

Một cách làm đơn giản là sao chép danh sách con khi mỗi nút được thăm. Tuy nhiên, nếu các nút được sao chép ở những thời điểm khác nhau, kết quả có thể kết hợp trạng thái từ nhiều thời điểm. Đó chưa chắc là một snapshot nguyên tử của toàn cây.

Nếu yêu cầu một ảnh chụp nhất quán tại một thời điểm, cần một cơ chế bảo vệ việc sao chép toàn cấu trúc, chẳng hạn:

- Giữ cùng một khóa trong suốt quá trình tạo bản sao cây.
- Dùng cấu trúc bất biến và thay toàn bộ gốc bằng phiên bản mới.
- Dùng phiên bản hoặc giao dịch để đảm bảo mọi nút thuộc cùng một phiên bản logic.

Sau khi snapshot được tạo, iterator có thể duyệt bản sao mà không cần giữ khóa của cây gốc.

## Cây và đồ thị có chu trình là hai mô hình khác nhau

Composite thường biểu diễn cây: mỗi nút (trừ gốc) có một cha, và không có đường đi quay lại nút tổ tiên. Nhưng một số cấu trúc thực tế cho phép một đối tượng được tham chiếu từ nhiều nơi hoặc có liên kết vòng. Khi đó, dữ liệu gần với đồ thị hơn là cây.

Ví dụ chu trình:

~~~text
A -> B -> C
     ^    |
     |____|
~~~

Iterator DFS đơn giản có thể lặp vô hạn nếu cứ đi theo cạnh mà không ghi nhận nút đã thăm.

Nếu cần duyệt đồ thị, hãy dùng tập đã thăm dựa trên identity của đối tượng, không chỉ dựa vào tên hiển thị:

~~~java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

Set<TreeNode> visited =
    Collections.newSetFromMap(new IdentityHashMap<>());
~~~

Khi gặp một nút, chỉ mở rộng các con nếu `visited.add(node)` trả về `true`. Identity set phân biệt hai đối tượng khác nhau dù chúng có cùng tên hoặc `equals()` cho rằng chúng bằng nhau.

Cần quyết định rõ ý nghĩa của việc gặp lại một nút:

- Bỏ qua nút đã thăm để tránh chu trình.
- Trả nút lặp lại nhưng không mở rộng con lần nữa.
- Duyệt theo từng đường đi, chấp nhận một nút có thể xuất hiện nhiều lần.

Đây là chính sách của graph traversal, không nên âm thầm thêm vào iterator Composite dạng cây vì nó có thể thay đổi số lần xuất hiện của nút.

## Kiểm thử iterator trên Composite

Kiểm thử cần xác nhận thứ tự duyệt, cách xử lý nút lá, trạng thái hết phần tử và tính độc lập của các iterator.

Ví dụ JUnit 5 với các lớp `TreeNode`, `FileNode`, `DirectoryNode`, `Tree` và hai iterator đã định nghĩa:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class CompositeIteratorTest {

    private TreeNode sampleTree() {
        return new DirectoryNode(
            "root",
            List.of(
                new DirectoryNode(
                    "docs",
                    List.of(
                        new FileNode("guide.md"),
                        new FileNode("api.md")
                    )
                ),
                new DirectoryNode(
                    "images",
                    List.of(new FileNode("logo.png"))
                )
            )
        );
    }

    private List<String> collect(Iterator<TreeNode> iterator) {
        List<String> names = new ArrayList<>();

        while (iterator.hasNext()) {
            names.add(iterator.next().name());
        }

        return names;
    }

    @Test
    void preOrderVisitsParentBeforeItsDescendants() {
        Tree tree = new Tree(sampleTree());

        assertEquals(
            List.of(
                "root", "docs", "guide.md", "api.md",
                "images", "logo.png"
            ),
            collect(tree.iterator())
        );
    }

    @Test
    void breadthFirstVisitsOneLevelAtATime() {
        Iterator<TreeNode> iterator =
            new BreadthFirstIterator(sampleTree());

        assertEquals(
            List.of(
                "root", "docs", "images", "guide.md",
                "api.md", "logo.png"
            ),
            collect(iterator)
        );
    }

    @Test
    void leafRootProducesOneElement() {
        Tree tree = new Tree(new FileNode("readme.txt"));

        assertEquals(
            List.of("readme.txt"),
            collect(tree.iterator())
        );
    }

    @Test
    void emptyCompositeProducesOnlyItsRoot() {
        Tree tree = new Tree(
            new DirectoryNode("empty", List.of())
        );

        assertEquals(List.of("empty"), collect(tree.iterator()));
    }

    @Test
    void nextAfterExhaustionThrowsNoSuchElementException() {
        Iterator<TreeNode> iterator =
            new PreOrderIterator(new FileNode("only.txt"));

        assertEquals("only.txt", iterator.next().name());
        assertFalse(iterator.hasNext());

        assertThrows(
            NoSuchElementException.class,
            iterator::next
        );
    }

    @Test
    void eachIterableRequestCreatesAnIndependentIterator() {
        Tree tree = new Tree(sampleTree());

        Iterator<TreeNode> first = tree.iterator();
        Iterator<TreeNode> second = tree.iterator();

        assertEquals("root", first.next().name());
        assertEquals("docs", first.next().name());

        assertEquals("root", second.next().name());
    }

    @Test
    void leafHasNoChildren() {
        TreeNode file = new FileNode("notes.txt");

        assertTrue(file.children().isEmpty());
    }
}
~~~

Các kiểm thử xác minh:

1. Pre-order xử lý cha trước các hậu duệ và giữ thứ tự anh em.
2. Breadth-first xử lý các nút cùng cấp trước khi xuống cấp tiếp theo.
3. Gốc là nút lá vẫn được trả về đúng một lần.
4. Composite rỗng vẫn có nút gốc; danh sách con rỗng không làm mất gốc.
5. Gọi `next()` sau khi hết iterator ném `NoSuchElementException`.
6. Mỗi lần gọi `Tree.iterator()` tạo trạng thái duyệt độc lập.
7. Nút lá trả về danh sách con rỗng.

Khi viết kiểm thử cho cây có thể thay đổi, hãy bổ sung kiểm thử đúng theo chính sách đã chọn: fail-fast, snapshot hoặc weakly consistent. Không kiểm thử một kết quả duyệt duy nhất nếu hợp đồng cho phép nhiều kết quả.

## Hướng dẫn chọn thiết kế

Trước khi công bố API duyệt một Composite, hãy xác định:

1. Component chung là gì và nút lá biểu diễn trường hợp không có con ra sao?
2. `children()` trả con trực tiếp hay mọi hậu duệ?
3. Iterator có bao gồm nút gốc không?
4. Thứ tự là pre-order, post-order, breadth-first hay một thứ tự nghiệp vụ khác?
5. Iterator có cần lazy và dừng sớm không?
6. Cấu trúc bất biến, fail-fast, snapshot hay weakly consistent?
7. Cấu trúc thật sự là cây hay có thể chứa tham chiếu chung và chu trình?
8. Có cần `Iterable` để dùng enhanced for hoặc `Spliterator` để hỗ trợ chia nhỏ không?
9. Có cần Visitor để tách các thao tác xử lý theo loại nút không?
10. Kiểm thử đã xác nhận thứ tự, nút lá, cây rỗng, trạng thái kết thúc và iterator độc lập chưa?

Composite cung cấp cách biểu diễn cấu trúc phân cấp qua giao diện thành phần chung. Iterator cung cấp cách duyệt cấu trúc đó theo một thứ tự có chủ đích và giữ trạng thái riêng cho mỗi lượt. Khi tách hai trách nhiệm, cùng một cây có thể hỗ trợ nhiều chiến lược duyệt mà mã khách vẫn làm việc qua một API nhất quán.

