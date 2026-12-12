# Chi phí bộ nhớ của con trỏ, ngăn xếp, ảnh chụp và tập đã thăm

Iterator giúp mã ứng dụng duyệt phần tử qua một giao diện thống nhất. Tuy nhiên, một vòng lặp `for-each` trông đơn giản vẫn có thể giữ thêm nhiều dữ liệu trong bộ nhớ. Chi phí phụ thuộc vào trạng thái mà iterator phải duy trì: một con trỏ đến vị trí hiện tại, một ngăn xếp để quay lại nhánh trước, một ảnh chụp của collection, hoặc một tập hợp ghi nhớ các phần tử đã gặp.

Trong mẫu Iterator, cần đánh giá đồng thời hai phần: **bộ nhớ phụ trợ của quá trình duyệt** và **bộ nhớ vốn có của cấu trúc dữ liệu**. Một iterator trên `ArrayList` thường chỉ giữ vài trường trạng thái, trong khi thuật toán duyệt đồ thị có thể cần hàng triệu mục trong hàng đợi và tập `visited`. Hai cách duyệt đều dùng `Iterator`, nhưng đặc tính bộ nhớ rất khác nhau.

## 1. Bốn loại trạng thái thường gặp

Ký hiệu `n` là số phần tử, `h` là chiều cao cây, `V` là số đỉnh và `E` là số cạnh của đồ thị. Các độ phức tạp dưới đây mô tả bộ nhớ phụ trợ, không tính collection hoặc cấu trúc dữ liệu đã tồn tại trước khi bắt đầu duyệt.

| Trạng thái | Dữ liệu được giữ | Bộ nhớ phụ trợ thường gặp | Khi nào cần |
|---|---|---:|---|
| Con trỏ (cursor) | Vị trí hiện tại, tham chiếu đến phần tử kế tiếp, trạng thái kiểm tra | `O(1)` | Duyệt tuần tự một collection |
| Ngăn xếp (stack) | Các vị trí cần quay lại hoặc các nhánh chưa xử lý | `O(h)` đến `O(n)` | Duyệt cây theo chiều sâu, phân tích cú pháp, quay lui |
| Ảnh chụp (snapshot) | Bản sao danh sách tham chiếu tại một thời điểm | `O(n)` | Cần duyệt trên một tập phần tử ổn định theo thời điểm tạo ảnh |
| Tập đã thăm (visited set) | Những phần tử đã xử lý để tránh lặp | `O(V)` | Duyệt đồ thị có chu trình hoặc nhiều đường dẫn đến cùng đỉnh |

Các cấu trúc có thể xuất hiện cùng lúc. Ví dụ, duyệt đồ thị theo chiều rộng thường dùng cả hàng đợi và tập `visited`; tổng bộ nhớ phụ trợ vẫn là `O(V)` vì mỗi đỉnh chỉ được đưa vào mỗi cấu trúc hữu hạn lần. Khi phân tích một thuật toán, hãy cộng các vùng nhớ có thể cùng tồn tại rồi rút gọn theo bậc tăng trưởng lớn nhất.

## 2. Con trỏ: lựa chọn tiết kiệm cho duyệt tuần tự

Một iterator tuần tự thường chỉ cần tham chiếu đến collection, chỉ số hoặc node tiếp theo, cùng một vài trường như vị trí cuối cùng đã trả về và bộ đếm phiên bản dùng để phát hiện sửa đổi. Số trường này không tăng theo số phần tử, vì vậy bộ nhớ phụ trợ là `O(1)`.

Với `ArrayList`, iterator điển hình lưu chỉ số kế tiếp. Với `LinkedList`, iterator có thể giữ tham chiếu đến node kế tiếp. Chi tiết triển khai có thể thay đổi theo JDK, nhưng hợp đồng `Iterator` không yêu cầu tạo bản sao toàn bộ collection.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

for (Iterator<String> it = names.iterator(); it.hasNext();) {
    String name = it.next();
    System.out.println(name);
}
```

Vòng lặp trên chỉ cần một iterator đang hoạt động. Duyệt hết `n` phần tử thường mất `O(n)` thời gian và `O(1)` bộ nhớ phụ trợ. Nếu tạo đồng thời `k` iterator độc lập, trạng thái iterator có thể là `O(k)`; mỗi iterator vẫn có kích thước trạng thái hằng số.

### Dùng `ListIterator` khi cần cập nhật tại vị trí duyệt

`ListIterator` bổ sung khả năng đi lùi, xem chỉ số và thay đổi danh sách tại vị trí hiện tại. `remove`, `set` và `add` cho phép thực hiện thao tác qua chính iterator, theo những giới hạn của hợp đồng API.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Ẩn danh"));
ListIterator<String> it = names.listIterator();

while (it.hasNext()) {
    String name = it.next();
    if (name.equals("Ẩn danh")) {
        it.set("Chưa cập nhật tên");
    }
}
```

Iterator vẫn chỉ giữ một lượng trạng thái hằng số. Không cần tạo danh sách mới chỉ để thay một phần tử. Với `LinkedList`, việc tạo `listIterator(index)` có thể phải đi qua các node đến vị trí yêu cầu; sau khi iterator đã ở vị trí đó, thao tác tiến hoặc lùi qua node kế cận thường có chi phí hằng số. Với `ArrayList`, truy cập theo chỉ số thường có chi phí hằng số.

Nếu collection bị sửa cấu trúc trực tiếp trong lúc iterator đang hoạt động, nhiều implementation tiêu chuẩn có thể phát hiện và ném `ConcurrentModificationException`. Hãy dùng các phương thức cập nhật của iterator khi API hỗ trợ. Cơ chế fail-fast là biện pháp phát hiện lỗi trong quá trình phát triển; nó không phải khóa, không bảo đảm phát hiện mọi sửa đổi và không làm cho collection an toàn khi nhiều luồng cùng truy cập.

## 3. Ngăn xếp: giữ đường quay lại khi duyệt sâu

Thuật toán duyệt theo chiều sâu (DFS) cần nhớ nhánh hoặc vị trí sẽ tiếp tục sau khi xử lý một nhánh con. Khi dùng đệ quy, trạng thái này nằm trong call stack. Khi viết dạng lặp, chương trình thường tự quản lý bằng `Deque`.

Với cây nhị phân, DFS đệ quy có độ sâu ngăn xếp tỷ lệ với chiều cao `h`: `O(h)`. Cây cân bằng có `h` xấp xỉ `log₂(n)`; cây lệch có thể có `h = n`. Với cây có số con bất kỳ, cách cài đặt ảnh hưởng đến lượng trạng thái: đẩy tất cả node con vào stack có thể giữ `O(n)` node ở một nút có rất nhiều con. Một cách khác là giữ iterator của danh sách con ở từng mức, nhờ đó stack thường giữ `O(h)` iterator.

Ví dụ sau minh họa cách giữ iterator của các danh sách con. Giả sử `Node<T>` có hai thành phần `value` và `children`, trong đó `children` là `List<Node<T>>`:

```java
final class DepthFirstIterable<T> implements Iterable<T> {
    private final Node<T> root;

    DepthFirstIterable(Node<T> root) {
        this.root = root;
    }

    @Override
    public Iterator<T> iterator() {
        return new Iterator<>() {
            private final Deque<Iterator<Node<T>>> path = new ArrayDeque<>();
            private Node<T> nextNode;
            private boolean ready;

            {
                if (root != null) {
                    path.push(Collections.singleton(root).iterator());
                }
            }

            private boolean prepare() {
                if (ready) return true;

                while (!path.isEmpty()) {
                    Iterator<Node<T>> siblings = path.peek();
                    if (!siblings.hasNext()) {
                        path.pop();
                        continue;
                    }

                    Node<T> node = siblings.next();
                    if (!node.children.isEmpty()) {
                        path.push(node.children.iterator());
                    }
                    nextNode = node;
                    ready = true;
                    return true;
                }
                return false;
            }

            @Override
            public boolean hasNext() {
                return prepare();
            }

            @Override
            public T next() {
                if (!prepare()) throw new NoSuchElementException();
                ready = false;
                return nextNode.value;
            }
        };
    }
}
```

`path` giữ một iterator cho mỗi danh sách con đang đi qua. Với cây có chiều cao `h`, phần trạng thái đường đi thường là `O(h)`. Cách này tránh đẩy toàn bộ con của một node vào stack cùng lúc. Mỗi lần gọi `iterator()` tạo trạng thái duyệt riêng, nên hai vòng lặp lồng nhau có thể tiến độc lập.

Ví dụ giả định cây không bị sửa cấu trúc trong lúc duyệt. Iterator của từng danh sách con có thể có quy tắc sửa đổi riêng; với `ArrayList`, thay đổi cấu trúc trong khi iterator con đang hoạt động thường dẫn đến `ConcurrentModificationException`. Nếu cây có chu trình hoặc một node có thể xuất hiện qua nhiều nhánh, stack đường đi không tự loại bỏ việc thăm lặp; khi đó cần thêm tập `visited`.

## 4. Ảnh chụp: đổi bộ nhớ lấy ngữ nghĩa ổn định

Ảnh chụp là bản sao các tham chiếu phần tử tại một thời điểm. Tạo ảnh chụp của `n` phần tử thường cần `O(n)` bộ nhớ và `O(n)` thời gian sao chép. Sau khi tạo xong, vòng lặp đọc danh sách ảnh chụp có thể tiếp tục ngay cả khi danh sách nguồn thay đổi, vì iterator đang duyệt một collection riêng.

```java
List<String> snapshot = List.copyOf(source);

for (String item : snapshot) {
    process(item);
}
```

`List.copyOf` tạo danh sách không thể sửa đổi và từ chối phần tử `null`. Nếu cần ảnh chụp có thể sửa đổi hoặc cần chấp nhận `null`, có thể dùng `new ArrayList<>(source)`. Cả hai cách đều sao chép cấu trúc danh sách và các tham chiếu phần tử; chúng **không sao chép sâu** các đối tượng nằm bên trong. Nếu một đối tượng phần tử bị thay đổi, cả danh sách nguồn và ảnh chụp vẫn tham chiếu đến cùng đối tượng đó.

Ảnh chụp hữu ích khi một tác vụ cần duyệt đúng tập phần tử đã ghi nhận lúc bắt đầu. Đổi lại, nó giữ thêm tham chiếu đến `n` phần tử và có thể kéo dài thời gian sống của các đối tượng đó. Với collection rất lớn, chi phí này có thể đáng kể. Việc tạo ảnh chụp từ một collection không an toàn luồng trong lúc luồng khác đang sửa nó cũng không tự trở nên an toàn; cần đồng bộ phù hợp hoặc dùng API có ngữ nghĩa đồng thời được xác định rõ.

`CopyOnWriteArrayList` là một lựa chọn khác cho tình huống đọc nhiều, ghi ít. Iterator của nó duyệt mảng nền tại thời điểm iterator được tạo, nên không phản ánh các cập nhật sau đó và không ném `ConcurrentModificationException` do các cập nhật ấy. Mỗi lần ghi có thể sao chép mảng, tốn thời gian và bộ nhớ tỷ lệ với kích thước danh sách. Vì vậy, kiểu collection này phù hợp khi số lần đọc vượt trội số lần ghi và danh sách có kích thước phù hợp.

## 5. Tập đã thăm: ngăn xử lý lặp trong đồ thị

Trong đồ thị, một đỉnh có thể được tiếp cận từ nhiều đường đi và có thể có chu trình. Nếu iterator chỉ giữ vị trí hiện tại hoặc stack, thuật toán có thể xử lý một đỉnh nhiều lần hoặc lặp vô hạn. Tập `visited` ghi nhớ những đỉnh đã được phát hiện.

```java
static void breadthFirstSearch(Node start) {
    if (start == null) return;

    Set<Node> visited = new HashSet<>();
    Deque<Node> queue = new ArrayDeque<>();
    visited.add(start);
    queue.addLast(start);

    while (!queue.isEmpty()) {
        Node current = queue.removeFirst();
        process(current);

        for (Node neighbor : current.neighbors()) {
            if (visited.add(neighbor)) {
                queue.addLast(neighbor);
            }
        }
    }
}
```

`visited.add(neighbor)` vừa kiểm tra vừa ghi nhận phần tử mới, tránh một lần tra cứu riêng. Mỗi đỉnh được thêm vào hàng đợi tối đa một lần. Trong trường hợp tổng quát, tập đã thăm dùng `O(V)` bộ nhớ; hàng đợi cũng có thể giữ tới `O(V)` đỉnh. Thời gian duyệt đồ thị bằng danh sách kề là `O(V + E)` với giả định thao tác trên tập băm có chi phí trung bình hằng số.

`HashSet` xác định phần tử trùng nhau theo `equals` và `hashCode`. Nếu hai node khác nhau về danh tính nhưng được xem là bằng nhau theo giá trị, chúng có thể bị gộp thành một phần tử đã thăm. Khi thuật toán cần phân biệt từng object, có thể tạo tập dựa trên `IdentityHashMap`:

```java
Set<Node> visited = Collections.newSetFromMap(new IdentityHashMap<>());
```

Lựa chọn này dùng so sánh tham chiếu (`==`). Nó phù hợp với đồ thị đối tượng khi danh tính node là tiêu chí nhận diện. Cần giữ quy tắc `equals`/`hashCode` ổn định trong thời gian node nằm trong `HashSet`; thay đổi trường tham gia hai phương thức đó có thể khiến việc tìm node trong tập hoạt động sai.

## 6. Cộng chi phí khi các cấu trúc phối hợp

Một thuật toán có thể dùng nhiều cấu trúc cùng lúc. Hãy xác định số lượng phần tử tối đa mà mỗi cấu trúc giữ, sau đó cộng chúng:

| Tình huống | Cấu trúc đồng thời | Bộ nhớ phụ trợ |
|---|---|---:|
| Duyệt `ArrayList` tuần tự | Một iterator | `O(1)` |
| DFS cây nhị phân | Stack đệ quy hoặc stack tường minh | `O(h)` |
| DFS cây nhiều nhánh, đẩy mọi node con | Stack các node đang chờ | Có thể `O(n)` |
| BFS đồ thị | Hàng đợi và `visited` | `O(V)` |
| Duyệt bản sao danh sách | Snapshot và iterator của snapshot | `O(n)` |
| Duyệt cây có thể lặp node | Stack đường đi và `visited` | Thường `O(h + V)`, tối đa `O(V)` theo kích thước đồ thị |

Các con số Big-O giúp so sánh xu hướng khi dữ liệu tăng. Chúng không cho biết chính xác số byte. Một `HashSet` thường có chi phí lớn hơn một mảng tham chiếu cùng số phần tử do bảng băm, node hoặc vùng chứa nội bộ và hệ số tải. `ArrayDeque` cũng cần vùng lưu trữ cho các phần tử đang chờ. Boxing kiểu nguyên thủy thành `Integer`, `Long` tạo thêm object và tham chiếu; khi cần tối ưu ở quy mô lớn, cấu trúc chuyên dụng cho kiểu nguyên thủy có thể giảm overhead.

Iterator còn có thể giữ collection hoặc node hiện tại thông qua tham chiếu. Một iterator tồn tại lâu sau khi vòng lặp kết thúc có thể khiến collection và các phần tử liên quan chưa được garbage collector thu hồi. Hãy tránh lưu iterator lâu hơn vòng đời tác vụ cần nó.

## 7. Chọn ngữ nghĩa API theo yêu cầu bộ nhớ

Trước khi chọn cách duyệt, hãy trả lời ba câu hỏi: chương trình cần thấy những thay đổi nào, cần ghi nhớ những gì đã xử lý, và số lượng phần tử tối đa có thể giữ cùng lúc là bao nhiêu?

- **Chỉ cần duyệt tuần tự:** ưu tiên iterator dựa trên con trỏ. Đây thường là lựa chọn có bộ nhớ phụ trợ `O(1)`.
- **Cần xóa hoặc cập nhật phần tử đang duyệt:** xem xét `Iterator.remove()` hoặc các thao tác của `ListIterator`, theo đúng khả năng của collection.
- **Cần tập phần tử ổn định tại thời điểm bắt đầu:** cân nhắc snapshot và chấp nhận chi phí `O(n)`. Xác định rõ snapshot là nông hay sâu và có cho phép `null` hay không.
- **Cần duyệt cây hoặc cấu trúc phân cấp:** chọn DFS hoặc BFS theo thứ tự kết quả mong muốn. Ước lượng kích thước stack hoặc frontier ở trường hợp xấu nhất.
- **Cần duyệt đồ thị có chu trình hoặc đường đi hội tụ:** dùng `visited` với tiêu chí nhận diện node phù hợp. Đưa chi phí `O(V)` vào ngân sách bộ nhớ.
- **Nhiều luồng cùng đọc và ghi:** chọn collection đồng thời dựa trên ngữ nghĩa iterator mà API công bố. Fail-fast không thay thế đồng bộ; weakly consistent và snapshot iterator cũng mang những cam kết khác nhau.

Không nên chọn snapshot chỉ vì muốn tránh `ConcurrentModificationException`: snapshot làm thay đổi ngữ nghĩa dữ liệu được nhìn thấy và có thể tăng mạnh bộ nhớ đỉnh. Tương tự, thêm `visited` cho một danh sách tuyến tính không có phần tử lặp có thể tạo chi phí không cần thiết. Cấu trúc phụ trợ nên phản ánh yêu cầu thực tế của phép duyệt.

## 8. Kiểm thử bộ nhớ và hành vi ở trường hợp biên

Kiểm thử đúng kết quả là cần thiết, nhưng chưa đủ để đánh giá chất lượng iterator. Hãy thiết kế dữ liệu và tình huống để làm lộ ra trạng thái phụ trợ tăng ngoài dự kiến:

1. **Collection rỗng và một phần tử:** `hasNext()` phải trả kết quả chính xác; `next()` trên iterator đã hết phải ném `NoSuchElementException`.
2. **Collection lớn:** duyệt toàn bộ và duyệt dừng sớm. Kiểm tra xem implementation có sao chép toàn bộ dữ liệu ngay cả khi người gọi chỉ lấy vài phần tử đầu hay không.
3. **Nhiều iterator đồng thời:** tạo hai iterator từ cùng một `Iterable`, xen kẽ gọi `next()` và xác nhận trạng thái của chúng độc lập.
4. **Sửa đổi trong lúc duyệt:** kiểm tra thao tác `remove`/`add`/`set` qua iterator và hành vi khi collection bị sửa trực tiếp. Kết quả cụ thể phụ thuộc hợp đồng collection; không viết kiểm thử yêu cầu mọi implementation đều ném `ConcurrentModificationException`.
5. **Cây lệch và cây rất rộng:** cây lệch làm lộ stack sâu; cây rộng làm lộ chi phí khi implementation đẩy tất cả node con vào stack.
6. **Đồ thị có chu trình và nhiều đường đến cùng node:** xác nhận mỗi node chỉ được xử lý theo đúng chính sách của thuật toán và quá trình duyệt kết thúc.
7. **Node trùng theo `equals`:** xác nhận `HashSet` hay tập theo identity phù hợp với định nghĩa một node trong bài toán.
8. **Snapshot có phần tử mutable hoặc `null`:** xác nhận tính nông của bản sao và quy tắc null của API được chọn.

Để so sánh bộ nhớ thực tế, chạy các trường hợp với kích thước đầu vào tăng dần và quan sát heap sau khi warm-up, dùng cùng dữ liệu và cùng điều kiện chạy. Có thể dùng profiler hoặc công cụ đo object layout khi cần tìm overhead cụ thể. Đừng suy ra số byte chính xác chỉ từ Big-O; JVM, JDK, kiến trúc và cách cấp phát đều ảnh hưởng kết quả.

## Kết luận

Con trỏ giữ trạng thái tối thiểu cho duyệt tuần tự; stack giữ đường đi cần tiếp tục; snapshot giữ các tham chiếu của tập dữ liệu tại một thời điểm; `visited` giữ lịch sử xử lý để kiểm soát chu trình và phần tử trùng. Chất lượng một API iterator phụ thuộc vào việc trạng thái đó có đúng với ngữ nghĩa mà người gọi cần, có giới hạn rõ ràng và có thể dự đoán khi dữ liệu tăng hay không. Hãy phân tích bộ nhớ phụ trợ cùng với thời gian chạy, quy tắc sửa đổi collection và hành vi đồng thời trước khi chọn cách triển khai.
