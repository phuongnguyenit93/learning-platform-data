# Xây dựng iterator duyệt cây thư mục giả lập theo chiều sâu và chiều rộng

Mẫu Iterator cho phép mã sử dụng duyệt các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Trong bài thực hành này, ta áp dụng mẫu đó để mô hình hóa một cây thư mục giả lập và cung cấp hai cách duyệt: theo chiều sâu (Depth-First Search, DFS) và theo chiều rộng (Breadth-First Search, BFS).

Mục tiêu là xây dựng một `Iterable<FsNode>` cho mỗi thứ tự duyệt. Mỗi lần gọi `iterator()` phải tạo trạng thái duyệt độc lập; `hasNext()` phải có thể được gọi nhiều lần mà không làm mất phần tử; `next()` phải ném `NoSuchElementException` khi hết dữ liệu. Ta cũng sẽ kiểm tra thứ tự kết quả, hành vi khi dùng `forEachRemaining()` và chi phí bộ nhớ của từng thuật toán.

## 1. Bài toán và quy ước duyệt

Một cây thư mục giả lập gồm hai loại node:

- **Thư mục** có tên và danh sách node con.
- **Tệp** có tên và không có node con.

Ta chọn quy ước duyệt **pre-order** cho DFS: trả về node hiện tại trước, rồi duyệt lần lượt từng nhánh con từ trái sang phải. Với BFS, trả về các node theo từng tầng: root trước, sau đó toàn bộ node ở tầng kế tiếp theo thứ tự con đã khai báo.

Ví dụ cây sau:

```text
project/
├── src/
│   ├── main/
│   │   └── App.java
│   └── README.md
├── test/
│   └── AppTest.java
└── pom.xml
```

Hai thứ tự duyệt khác nhau:

| Lần | DFS pre-order | BFS theo tầng |
|---:|---|---|
| 1 | project | project |
| 2 | src | src |
| 3 | main | test |
| 4 | App.java | pom.xml |
| 5 | README.md | main |
| 6 | test | README.md |
| 7 | AppTest.java | AppTest.java |
| 8 | pom.xml | App.java |

Thứ tự giữa các node cùng cha phụ thuộc thứ tự trong danh sách `children`. Việc xác định rõ quy ước này giúp kiểm thử có kết quả mong đợi ổn định.

## 2. Mô hình hóa node thư mục và tệp

Ta dùng một lớp `FsNode` bất biến. Danh sách con được sao chép khi tạo node và chỉ đọc qua getter. Điều này giữ cho cấu trúc cây không thay đổi trong suốt quá trình duyệt, giúp ví dụ tập trung vào Iterator thay vì xử lý đồng thời.

Ví dụ tương thích Java 8:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

final class FsNode {
    private final String name;
    private final boolean directory;
    private final List<FsNode> children;

    private FsNode(String name, boolean directory, List<FsNode> children) {
        this.name = Objects.requireNonNull(name, "name");

        List<FsNode> copy =
                new ArrayList<FsNode>(Objects.requireNonNull(children, "children"));

        for (FsNode child : copy) {
            Objects.requireNonNull(child, "child");
        }

        if (!directory && !copy.isEmpty()) {
            throw new IllegalArgumentException("A file cannot have children");
        }

        this.directory = directory;
        this.children = Collections.unmodifiableList(copy);
    }

    static FsNode directory(String name, FsNode... children) {
        return new FsNode(name, true, Arrays.asList(children));
    }

    static FsNode file(String name) {
        return new FsNode(name, false, Collections.<FsNode>emptyList());
    }

    String name() {
        return name;
    }

    boolean isDirectory() {
        return directory;
    }

    List<FsNode> children() {
        return children;
    }
}
```

Lớp này đặt ra một số bất biến:

1. Tên node không được là `null`.
2. Danh sách con không được là `null` và không chứa node `null`.
3. Tệp không có con.
4. Danh sách con không thể bị sửa qua đối tượng được trả về.

Mô hình giả định đầu vào là một cây có hướng: mỗi node xuất hiện tại một vị trí và không có chu trình. Trong hệ thống tệp thực tế, symbolic link hoặc hard link có thể khiến cấu trúc giống đồ thị hơn cây. Phần cuối bài sẽ chỉ ra cách xử lý khi cần tránh thăm lặp.

## 3. Cài đặt DFS bằng ngăn xếp các iterator con

DFS cần quay lại node cha sau khi duyệt xong một nhánh. Cách trực tiếp là dùng stack. Ta có thể đẩy tất cả node con vào stack, nhưng cách đó phải đảo thứ tự con nếu muốn duyệt từ trái sang phải và có thể giữ nhiều node đang chờ.

Một cách gọn hơn là giữ **iterator của danh sách con ở mỗi mức**. Stack chứa đường đi hiện tại. Mỗi iterator nhớ vị trí tiếp theo trong danh sách anh em; khi danh sách hết, ta pop để quay lại mức cha.

```java
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class DepthFirstIterable implements Iterable<FsNode> {
    private final FsNode root;

    DepthFirstIterable(FsNode root) {
        this.root = java.util.Objects.requireNonNull(root, "root");
    }

    @Override
    public Iterator<FsNode> iterator() {
        final Deque<Iterator<FsNode>> path =
                new ArrayDeque<Iterator<FsNode>>();

        // Iterator này phát ra root trước tiên.
        path.push(Collections.singleton(root).iterator());

        return new Iterator<FsNode>() {
            private FsNode nextNode;
            private boolean ready;

            private boolean prepareNext() {
                if (ready) {
                    return true;
                }

                while (!path.isEmpty()) {
                    Iterator<FsNode> siblings = path.peek();

                    if (!siblings.hasNext()) {
                        path.pop();
                        continue;
                    }

                    FsNode node = siblings.next();

                    // Đặt iterator con lên stack để lần gọi kế tiếp đi sâu.
                    if (node.isDirectory() && !node.children().isEmpty()) {
                        path.push(node.children().iterator());
                    }

                    nextNode = node;
                    ready = true;
                    return true;
                }

                return false;
            }

            @Override
            public boolean hasNext() {
                return prepareNext();
            }

            @Override
            public FsNode next() {
                if (!prepareNext()) {
                    throw new NoSuchElementException();
                }

                FsNode result = nextNode;
                nextNode = null;
                ready = false;
                return result;
            }
        };
    }
}
```

Điểm đáng chú ý nằm ở phương thức `prepareNext()`:

- Nếu đã chuẩn bị một node, phương thức trả về ngay. Vì vậy gọi `hasNext()` nhiều lần không bỏ qua node đó.
- Nếu iterator ở đỉnh stack đã hết, ta pop và tiếp tục kiểm tra iterator của mức cha.
- Nếu tìm được node, ta ghi nhận node đó là phần tử kế tiếp. Với thư mục có con, iterator của danh sách con được push lên stack.
- Khi stack rỗng, không còn node nào để trả về.

Ta push iterator con trước khi trả node cha, nhưng chỉ đọc phần tử con ở lần chuẩn bị tiếp theo. Do đó thứ tự kết quả vẫn là pre-order: cha trước, rồi đến nhánh con đầu tiên.

Mỗi lần gọi `iterator()` tạo một stack và các biến trạng thái mới. Hai vòng lặp có thể duyệt cùng cây độc lập mà không dùng chung cursor.

## 4. Cài đặt BFS bằng hàng đợi

BFS xử lý các node theo tầng. Cấu trúc phù hợp là hàng đợi FIFO: lấy node ở đầu hàng, sau đó thêm các node con vào cuối hàng.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class BreadthFirstIterable implements Iterable<FsNode> {
    private final FsNode root;

    BreadthFirstIterable(FsNode root) {
        this.root = java.util.Objects.requireNonNull(root, "root");
    }

    @Override
    public Iterator<FsNode> iterator() {
        final Deque<FsNode> queue = new ArrayDeque<FsNode>();
        queue.addLast(root);

        return new Iterator<FsNode>() {
            @Override
            public boolean hasNext() {
                return !queue.isEmpty();
            }

            @Override
            public FsNode next() {
                if (queue.isEmpty()) {
                    throw new NoSuchElementException();
                }

                FsNode current = queue.removeFirst();

                if (current.isDirectory()) {
                    for (FsNode child : current.children()) {
                        queue.addLast(child);
                    }
                }

                return current;
            }
        };
    }
}
```

Mỗi lần gọi `next()`, iterator lấy node đầu hàng đợi. Nếu node đó là thư mục, các con được thêm theo thứ tự danh sách. Các node con sẽ được xử lý sau những node đã nằm trong hàng đợi, vì vậy thuật toán đi hết một tầng trước khi sang tầng kế tiếp.

Ở đây `hasNext()` chỉ kiểm tra hàng đợi, không làm thay đổi trạng thái. `next()` ném `NoSuchElementException` khi hàng đợi rỗng, đúng hợp đồng của Iterator.

## 5. Tạo cây và sử dụng hai Iterable

Ta tạo các node con trước rồi ghép thành node cha:

```java
FsNode root = FsNode.directory("project",
    FsNode.directory("src",
        FsNode.directory("main",
            FsNode.file("App.java")
        ),
        FsNode.file("README.md")
    ),
    FsNode.directory("test",
        FsNode.file("AppTest.java")
    ),
    FsNode.file("pom.xml")
);

Iterable<FsNode> depthFirst = new DepthFirstIterable(root);
Iterable<FsNode> breadthFirst = new BreadthFirstIterable(root);

for (FsNode node : depthFirst) {
    System.out.println(node.name());
}

for (FsNode node : breadthFirst) {
    System.out.println(node.name());
}
```

Cả hai đối tượng đều triển khai `Iterable<FsNode>`, nên mã gọi chỉ cần dùng vòng lặp `for-each`. Người sử dụng không cần biết DFS dùng stack hay BFS dùng queue. Đây chính là lợi ích của Iterator: thuật toán duyệt được đóng gói sau giao diện chuẩn.

Nếu muốn biểu diễn đường dẫn đầy đủ, có thể mở rộng node để lưu đường dẫn tương đối hoặc tạo một iterator trả về đối tượng kết quả gồm `path` và `node`. Không nên ghép đường dẫn bằng cách tra ngược cha nếu mô hình chưa lưu quan hệ cha; việc đó sẽ làm tăng độ phức tạp và trạng thái của iterator.

## 6. Kiểm thử thứ tự và hợp đồng Iterator

Kiểm thử nên xác nhận toàn bộ chuỗi kết quả. Chỉ kiểm tra số lượng node sẽ không phát hiện trường hợp sai thứ tự hoặc bỏ sót một node nhưng lặp lại node khác.

Với JUnit 5, ta có thể gom tên node thành danh sách:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class DirectoryTraversalTest {
    private FsNode sampleTree() {
        return FsNode.directory("project",
            FsNode.directory("src",
                FsNode.directory("main", FsNode.file("App.java")),
                FsNode.file("README.md")
            ),
            FsNode.directory("test", FsNode.file("AppTest.java")),
            FsNode.file("pom.xml")
        );
    }

    private List<String> names(Iterable<FsNode> iterable) {
        List<String> result = new ArrayList<String>();
        for (FsNode node : iterable) {
            result.add(node.name());
        }
        return result;
    }

    @Test
    void depthFirstUsesPreOrderAndPreservesSiblingOrder() {
        Iterable<FsNode> traversal =
                new DepthFirstIterable(sampleTree());

        assertEquals(Arrays.asList(
                "project", "src", "main", "App.java",
                "README.md", "test", "AppTest.java", "pom.xml"),
                names(traversal));
    }

    @Test
    void breadthFirstVisitsOneLevelAtATime() {
        Iterable<FsNode> traversal =
                new BreadthFirstIterable(sampleTree());

        assertEquals(Arrays.asList(
                "project", "src", "test", "pom.xml",
                "main", "README.md", "AppTest.java", "App.java"),
                names(traversal));
    }

    @Test
    void nextThrowsAfterTraversalIsExhausted() {
        Iterator<FsNode> iterator =
                new DepthFirstIterable(sampleTree()).iterator();

        iterator.forEachRemaining(node -> {});

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Các kiểm thử trên xác nhận thứ tự cụ thể và hành vi sau khi hết phần tử. Có thể bổ sung các ca sau để tăng độ bao phủ:

- **Root chỉ là tệp:** cả DFS và BFS trả về đúng một node.
- **Thư mục rỗng:** trả về thư mục đó nhưng không tạo thêm node.
- **Nhiều thư mục anh em:** xác nhận thứ tự con theo đúng danh sách đầu vào.
- **Gọi `hasNext()` nhiều lần:** kết quả phải ổn định cho đến khi gọi `next()`.
- **Nhiều iterator từ cùng Iterable:** mỗi iterator phải bắt đầu từ root và tiến độc lập.
- **Gọi `next()` sau khi cạn:** luôn ném `NoSuchElementException`.

Ví dụ kiểm tra iterator độc lập:

```java
@Test
void eachIteratorHasIndependentTraversalState() {
    Iterable<FsNode> traversal = new DepthFirstIterable(sampleTree());
    Iterator<FsNode> first = traversal.iterator();
    Iterator<FsNode> second = traversal.iterator();

    assertEquals("project", first.next().name());
    assertEquals("project", second.next().name());

    assertEquals("src", first.next().name());
    assertEquals("src", second.next().name());
}
```

Đây là yêu cầu quan trọng khi triển khai `Iterable`: trạng thái không được đặt ở field dùng chung của đối tượng `Iterable`. Nếu stack hoặc queue được tạo ở constructor của `Iterable` rồi dùng lại cho mọi iterator, vòng lặp thứ hai có thể bắt đầu giữa chừng hoặc thấy iterator đã cạn.

## 7. Kết hợp forEachRemaining() và duyệt từng phần

`forEachRemaining()` xử lý phần tử còn lại của iterator hiện tại. Nó không tạo iterator mới và không quay lại root. Ta có thể kết hợp `next()` với `forEachRemaining()` để xử lý root riêng rồi xử lý toàn bộ phần còn lại:

```java
Iterator<FsNode> iterator =
        new DepthFirstIterable(root).iterator();

FsNode first = iterator.next();
System.out.println("Root: " + first.name());

iterator.forEachRemaining(node ->
        System.out.println("Descendant: " + node.name()));
```

Nếu iterator đã được duyệt dở, consumer chỉ nhận phần hậu tố còn lại. Nếu iterator đã cạn, consumer không được gọi. Điều này cho phép API duyệt được sử dụng linh hoạt trong các tình huống cần dừng sớm, xử lý một phần rồi bàn giao phần còn lại cho một consumer.

Không nên gọi `depthFirst.forEach(...)` khi mục tiêu là tiếp tục một iterator đã duyệt dở. `Iterable.forEach` bắt đầu một lượt duyệt riêng thông qua Iterable, còn `Iterator.forEachRemaining` tiêu thụ trạng thái của iterator đang có.

## 8. Phân tích thời gian và bộ nhớ

Gọi `n` là tổng số node, `h` là chiều cao cây và `w` là số node lớn nhất ở một tầng.

| Thuật toán | Thời gian duyệt toàn bộ | Bộ nhớ phụ trợ | Trạng thái được giữ |
|---|---:|---:|---|
| DFS dùng stack iterator con | `O(n)` | `O(h)` | Một iterator cho mỗi mức đang đi qua |
| BFS dùng queue | `O(n)` | `O(w)` | Các node đang chờ ở những tầng kế tiếp |

DFS có lợi thế khi cây rất sâu nhưng mỗi node có ít con: stack thường tăng theo chiều cao. BFS có thể cần nhiều bộ nhớ nếu một tầng rất rộng. Trong trường hợp xấu nhất, cả hai có thể dùng `O(n)` bộ nhớ phụ trợ: cây lệch làm stack sâu, còn cây rất rộng làm queue lớn.

Hai thuật toán không tạo danh sách kết quả trung gian. Node được phát ra từng phần tử, do đó người gọi có thể dừng sớm mà không cần duyệt hết cây. Cây đầu vào vẫn chiếm `O(n)` bộ nhớ riêng; bảng trên chỉ tính trạng thái phụ trợ của iterator.

Nếu cài DFS bằng stack chứa trực tiếp các node con thay vì stack iterator, cần lưu ý thứ tự push. Để lấy con trái trước, phải push con theo thứ tự ngược. Ngoài ra, một thư mục có rất nhiều con có thể làm stack tăng mạnh ngay khi mở rộng thư mục. Stack iterator con tránh việc phải đẩy toàn bộ danh sách con lên stack cùng lúc.

## 9. Cây, đồ thị và tập đã thăm

Trong mô hình cây thuần túy, mỗi node có một cha và không có chu trình, nên DFS và BFS không cần tập `visited`. Mỗi node chỉ có một đường đi từ root.

Nếu mô hình được mở rộng để hỗ trợ symbolic link, hard link hoặc node con được chia sẻ giữa nhiều thư mục, cấu trúc có thể trở thành đồ thị. Khi đó cần quyết định ngữ nghĩa:

- Nếu muốn duyệt **mỗi lần xuất hiện theo đường dẫn**, có thể xử lý node nhiều lần nhưng phải có chính sách phát hiện chu trình để không lặp vô hạn.
- Nếu muốn duyệt **mỗi đối tượng node đúng một lần**, dùng tập đã thăm. Khi danh tính đối tượng là tiêu chí, tạo tập theo identity:

```java
Set<FsNode> visited =
        Collections.newSetFromMap(
                new IdentityHashMap<FsNode, Boolean>());
```

Khi thêm node vào stack hoặc queue, chỉ thêm nếu `visited.add(node)` trả về `true`. Tập này dùng thêm `O(V)` bộ nhớ với `V` là số node phân biệt. Cần chọn chính sách rõ ràng vì việc bỏ qua node lặp có thể làm mất những đường dẫn khác nhau trỏ đến cùng đối tượng.

Đối với hệ thống tệp thật, duyệt symbolic link còn phụ thuộc quy tắc có theo link hay không, quyền truy cập, file biến mất trong lúc duyệt và chu trình link. Bài thực hành này dùng cây trong bộ nhớ để học Iterator; không thực hiện I/O hoặc truy cập đĩa.

## 10. Những lỗi thường gặp khi tự triển khai

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng chung stack/queue giữa các iterator | Hai vòng lặp ảnh hưởng trạng thái nhau | Tạo trạng thái bên trong `iterator()` |
| `hasNext()` tiêu thụ node mỗi lần gọi | Gọi kiểm tra hai lần làm mất phần tử | Cache node kế tiếp bằng cờ `ready` |
| `next()` trả `null` khi hết | Vi phạm hợp đồng Iterator | Ném `NoSuchElementException` |
| DFS push con theo thứ tự xuôi vào stack node | Kết quả đảo thứ tự anh em | Push ngược hoặc dùng stack iterator con |
| BFS dùng stack thay queue | Kết quả trở thành duyệt sâu | Dùng FIFO với `removeFirst()` và `addLast()` |
| Thu thập toàn bộ kết quả trước khi trả iterator | Mất tính lazy và tăng bộ nhớ | Trả node khi `next()` được gọi |
| Không xác định chính sách node lặp | Có thể lặp vô hạn hoặc bỏ sót đường dẫn | Xác định tree hay graph và chính sách `visited` |

Trong ví dụ, `remove()` không được ghi đè nên hành vi mặc định của Iterator là ném `UnsupportedOperationException`. Đây là lựa chọn phù hợp cho cây bất biến. Nếu muốn hỗ trợ xóa node, cần thiết kế lại mô hình và xác định cách cập nhật quan hệ cha-con; không thể xóa an toàn chỉ bằng cách bỏ một phần tử khỏi iterator của danh sách con nếu còn cần giữ tính nhất quán của cây.

## 11. Bài tập mở rộng

1. **Duyệt chỉ tệp:** tạo một Iterable bọc DFS hoặc BFS và chỉ phát ra node có `isDirectory() == false`. Đảm bảo các thư mục vẫn được mở rộng để tìm tệp bên dưới.
2. **Giới hạn độ sâu:** thêm tham số `maxDepth`. Xác định rõ root có độ sâu 0 hay 1 và kiểm thử giới hạn bằng 0.
3. **Duyệt theo hậu thứ tự:** sửa DFS để phát thư mục sau khi duyệt hết con. Có thể dùng stack frame chứa iterator con và trạng thái đã phát node.
4. **Tìm kiếm dừng sớm:** viết hàm tìm tên tệp đầu tiên. Dừng ngay khi tìm thấy và không tiếp tục duyệt các node còn lại.
5. **Đếm node theo loại:** dùng `forEachRemaining` để đếm số tệp và thư mục, rồi so sánh với kết quả của vòng lặp `for-each`.
6. **Đồ thị có node chia sẻ:** cho phép hai thư mục tham chiếu cùng một node và thử cả hai chính sách: duyệt mỗi lần xuất hiện hoặc duyệt mỗi object một lần bằng identity set.

Với mỗi bài tập, hãy nêu thứ tự kết quả, cấu trúc phụ trợ được sử dụng, độ phức tạp thời gian và bộ nhớ, cùng các trường hợp biên.

## Kết luận

Hai Iterable cùng duyệt một cây nhưng cung cấp thứ tự khác nhau. DFS dùng stack các iterator con để ghi nhớ đường đi hiện tại và thường cần `O(h)` bộ nhớ; BFS dùng queue để xử lý từng tầng và cần tối đa `O(w)` bộ nhớ cho frontier. Đóng gói mỗi thuật toán sau `Iterable<FsNode>` giúp mã gọi sử dụng vòng lặp `for-each`, `Iterator` và `forEachRemaining()` mà không phụ thuộc cấu trúc nội bộ. Khi mở rộng từ cây sang đồ thị, cần xác định rõ chính sách node lặp và cân nhắc tập `visited`.

