# Aggregate và ConcreteAggregate: cung cấp điểm tạo iterator

Trong mẫu thiết kế Iterator, **Aggregate** là đối tượng tập hợp các phần tử và cung cấp một điểm truy cập để tạo iterator. **ConcreteAggregate** là lớp triển khai cụ thể: nó quản lý dữ liệu, quyết định iterator nào phù hợp và trả iterator đó cho bên sử dụng. Nhờ vậy, mã phía client chỉ yêu cầu một iterator rồi duyệt qua từng phần tử; client không cần biết tập hợp lưu dữ liệu bằng mảng, danh sách, cây hay nguồn dữ liệu khác.

Trong Java, vai trò này thường được thể hiện bằng `Iterable<T>` và phương thức `iterator()`. `Iterable` mô tả một đối tượng có thể cung cấp iterator; `Iterator<T>` mô tả cách đi qua các phần tử. Hai kiểu này có trách nhiệm khác nhau: aggregate tạo điểm bắt đầu cho lượt duyệt, còn iterator giữ trạng thái và thực hiện lượt duyệt.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích trách nhiệm của Aggregate và ConcreteAggregate trong Iterator.
- Xác định nơi tạo iterator và lý do nên trả về kiểu giao diện `Iterator<T>`.
- Cài đặt một aggregate đơn giản bằng `Iterable<T>` trong Java.
- Chọn cách tạo iterator phù hợp với chính sách thay đổi dữ liệu của collection.

## Aggregate và ConcreteAggregate đảm nhiệm điều gì?

Aggregate đại diện cho một tập hợp có thể được duyệt. Trong mô tả GoF, giao diện này thường khai báo một thao tác như `createIterator()`. ConcreteAggregate triển khai thao tác đó và tạo ra một ConcreteIterator tương ứng với cấu trúc dữ liệu mà nó quản lý.

| Vai trò | Trách nhiệm | Ví dụ trong Java |
|---|---|---|
| Aggregate | Khai báo điểm tạo iterator, che giấu cách lưu trữ | Một giao diện riêng hoặc `Iterable<T>` |
| ConcreteAggregate | Quản lý các phần tử và quyết định cách tạo iterator | `ArrayList<T>`, `TaskBoard<T>` |
| Iterator | Định nghĩa thao tác duyệt | `Iterator<T>` |
| ConcreteIterator | Giữ vị trí hiện tại và thực hiện thứ tự duyệt cụ thể | Iterator của `ArrayList`, hoặc một lớp iterator tự cài đặt |
| Client | Yêu cầu iterator và sử dụng nó qua giao diện | Vòng lặp `for-each` hoặc mã gọi `hasNext()`/`next()` |

Luồng tương tác cơ bản:

```mermaid
sequenceDiagram
    participant Client
    participant Aggregate as ConcreteAggregate
    participant Iterator as ConcreteIterator
    Client->>Aggregate: iterator()
    Aggregate->>Iterator: tạo iterator
    Iterator-->>Aggregate: iterator mới
    Aggregate-->>Client: Iterator<T>
    loop Khi còn phần tử
        Client->>Iterator: hasNext()
        Iterator-->>Client: true
        Client->>Iterator: next()
        Iterator-->>Client: phần tử kế tiếp
    end
```

Điểm quan trọng là ConcreteAggregate chịu trách nhiệm **cung cấp** iterator, nhưng client chỉ phụ thuộc vào hợp đồng `Iterator<T>`. Client không cần ép kiểu về lớp iterator cụ thể hoặc truy cập trực tiếp danh sách nội bộ.

## Điểm tạo iterator trong Java

Java cung cấp sẵn hai giao diện phù hợp với mẫu này:

- `Iterable<T>` có phương thức `iterator()` và đại diện cho đối tượng có thể cung cấp một lượt duyệt.
- `Iterator<T>` có các thao tác như `hasNext()` và `next()` để thực hiện lượt duyệt. `remove()` là thao tác tùy chọn; iterator không hỗ trợ xóa có thể giữ hành vi mặc định ném `UnsupportedOperationException`.

`Collection<T>` kế thừa `Iterable<T>`, vì vậy các collection tiêu chuẩn như `List`, `Set` và `Queue` đều có thể được duyệt bằng iterator. `ListIterator<T>` mở rộng khả năng của iterator cho danh sách, chẳng hạn duyệt ngược và cập nhật phần tử tại vị trí hiện tại.

Ví dụ, một lớp aggregate có thể ủy quyền việc tạo iterator cho collection nội bộ:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

final class TaskBoard<T> implements Iterable<T> {
    private final List<T> tasks = new ArrayList<>();

    public void add(T task) {
        tasks.add(task);
    }

    @Override
    public Iterator<T> iterator() {
        return tasks.iterator();
    }
}
```

`TaskBoard` là ConcreteAggregate. Nó sở hữu danh sách `tasks` và quyết định rằng iterator của `ArrayList` đáp ứng nhu cầu duyệt. Chữ ký trả về là `Iterator<T>`, nên client không bị ràng buộc vào lớp iterator nội bộ của `ArrayList`.

Client có thể sử dụng aggregate mà không cần biết trường `tasks` tồn tại:

```java
TaskBoard<String> board = new TaskBoard<>();
board.add("Phân tích yêu cầu");
board.add("Thiết kế API");
board.add("Viết kiểm thử");

for (String task : board) {
    System.out.println(task);
}
```

Vòng lặp `for-each` gọi `iterator()` để lấy iterator, sau đó lần lượt kiểm tra `hasNext()` và lấy phần tử bằng `next()`. Đây là cách Java sử dụng hợp đồng `Iterable` và `Iterator` ở phía client.

## Khi ConcreteAggregate tự tạo ConcreteIterator

Ủy quyền cho collection có sẵn là lựa chọn tốt khi thứ tự và chính sách duyệt mặc định đã phù hợp. Nếu aggregate cần một thứ tự riêng, lọc phần tử, duyệt cấu trúc cây hoặc xác định rõ dữ liệu nào thuộc về một lượt duyệt, nó có thể tạo iterator chuyên biệt.

Ví dụ sau tạo một iterator dựa trên bản chụp danh sách tại thời điểm gọi `iterator()`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

interface Aggregate<T> extends Iterable<T> {
    @Override
    Iterator<T> iterator();
}

final class TaskBoard<T> implements Aggregate<T> {
    private final List<T> tasks = new ArrayList<>();

    public void add(T task) {
        tasks.add(task);
    }

    @Override
    public Iterator<T> iterator() {
        return new SnapshotIterator<>(new ArrayList<>(tasks));
    }
}

final class SnapshotIterator<T> implements Iterator<T> {
    private final List<T> snapshot;
    private int cursor;

    SnapshotIterator(List<T> snapshot) {
        this.snapshot = snapshot;
    }

    @Override
    public boolean hasNext() {
        return cursor < snapshot.size();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Không còn phần tử để duyệt");
        }
        return snapshot.get(cursor++);
    }
}
```

Trong ví dụ này:

1. `Aggregate<T>` xác định hợp đồng tạo iterator bằng `iterator()`.
2. `TaskBoard<T>` quản lý dữ liệu và tạo một `SnapshotIterator<T>` mới mỗi khi client yêu cầu.
3. `SnapshotIterator<T>` giữ bản sao danh sách cùng biến `cursor`, nên trạng thái duyệt thuộc về từng iterator.
4. `next()` ném `NoSuchElementException` khi client gọi sau phần tử cuối, đúng hợp đồng của `Iterator`.

Với chính sách bản chụp, phần tử được thêm vào `TaskBoard` sau khi một iterator được tạo sẽ không xuất hiện trong lượt duyệt đó. Iterator được tạo sau sẽ nhận bản chụp mới. Đây là bản sao nông: thứ tự và tập tham chiếu phần tử được cố định, nhưng trạng thái bên trong từng đối tượng phần tử vẫn có thể thay đổi.

## Chọn chính sách tạo iterator

ConcreteAggregate cần chọn cách tạo iterator dựa trên yêu cầu của collection và cách ứng dụng thay đổi dữ liệu.

| Cách tạo | Cách hoạt động | Khi phù hợp | Điều cần lưu ý |
|---|---|---|---|
| Ủy quyền cho collection nội bộ | Trả về `items.iterator()` | Cấu trúc lưu trữ đã có iterator phù hợp | Hành vi khi collection thay đổi phụ thuộc implementation bên dưới |
| Iterator tự cài đặt | Tạo đối tượng iterator với cursor và quy tắc duyệt riêng | Cần duyệt cây, lọc, duyệt theo thứ tự đặc biệt hoặc đọc dữ liệu theo từng phần | Phải tuân thủ hợp đồng `hasNext()` và `next()` |
| Iterator theo bản chụp | Sao chép các phần tử rồi duyệt bản sao | Muốn lượt duyệt không bị ảnh hưởng bởi việc thêm hoặc xóa khỏi aggregate sau thời điểm tạo | Tốn bộ nhớ để sao chép; bản sao thường chỉ là bản sao nông |
| Iterator đọc lười | Lấy phần tử khi client yêu cầu tiếp theo | Nguồn dữ liệu lớn, luồng dữ liệu hoặc truy vấn có thể đọc tuần tự | Cần xác định rõ lỗi, tài nguyên và thời điểm nguồn dữ liệu được tiêu thụ |

Một aggregate có thể cung cấp nhiều kiểu duyệt. `Iterable<T>` chỉ có một phương thức `iterator()` làm lượt duyệt mặc định. Nếu ứng dụng cần thứ tự khác, ConcreteAggregate có thể cung cấp phương thức có tên rõ nghĩa, chẳng hạn `descendingIterator()` hoặc `filteredIterator(...)`, với kiểu trả về vẫn là `Iterator<T>`.

## Vì sao nên tạo iterator mới cho mỗi lượt duyệt?

Iterator chứa trạng thái thay đổi trong quá trình duyệt, thường là vị trí hiện tại. Nếu aggregate lưu một iterator dùng chung trong field rồi trả lại cùng đối tượng cho mọi client, các lượt duyệt sẽ can thiệp vào nhau:

```java
// Không nên: mọi client dùng chung một cursor.
private Iterator<T> sharedIterator;

@Override
public Iterator<T> iterator() {
    return sharedIterator;
}
```

Giả sử client A đọc phần tử đầu tiên, cursor dùng chung đã tiến lên. Khi client B bắt đầu duyệt, B có thể nhận phần tử thứ hai thay vì phần tử đầu tiên. Một lượt duyệt mới cũng không tự động bắt đầu lại từ đầu.

Vì vậy, `iterator()` thông thường nên tạo hoặc lấy một iterator mới với trạng thái duyệt độc lập. Có thể kiểm tra điều này bằng hai iterator:

```java
Iterator<String> first = board.iterator();
Iterator<String> second = board.iterator();

System.out.println(first.next());  // Phần tử đầu tiên
System.out.println(second.next()); // Vẫn là phần tử đầu tiên
```

Kết quả trên đúng với ví dụ `SnapshotIterator` vì mỗi lần gọi `iterator()` tạo một đối tượng mới và cursor riêng. Với iterator được ủy quyền cho collection tiêu chuẩn, hãy dựa vào hợp đồng và tài liệu của implementation cụ thể.

## Thay đổi collection trong khi duyệt

Việc ConcreteAggregate tạo iterator cũng là nơi quan trọng để xác định cách một lượt duyệt phản ứng khi dữ liệu thay đổi:

- Với `ArrayList`, iterator thông thường có cơ chế fail-fast: một số thay đổi cấu trúc từ bên ngoài trong lúc duyệt có thể khiến thao tác tiếp theo ném `ConcurrentModificationException`. Đây là cơ chế phát hiện lỗi theo nỗ lực tốt nhất, không phải bảo đảm đồng bộ hóa hoặc bảo vệ an toàn luồng.
- Với iterator theo bản chụp, thay đổi danh sách gốc sau khi tạo iterator không làm thay đổi tập phần tử của bản chụp đó.
- Với iterator đọc lười hoặc nguồn dữ liệu bên ngoài, kết quả có thể phụ thuộc thời điểm đọc và trạng thái của nguồn.

Không nên suy luận rằng mọi iterator đều hỗ trợ sửa collection trong lúc duyệt. Hãy đọc hợp đồng của collection và iterator cụ thể, đồng thời quy định rõ ứng dụng có cho phép thêm, xóa hay cập nhật trong khi duyệt hay không. Nếu nhiều luồng cùng truy cập, cần thiết kế đồng bộ hóa hoặc chọn cấu trúc dữ liệu đồng thời phù hợp; fail-fast không thay thế các biện pháp đó.

## Lỗi thiết kế thường gặp

- **Để client truy cập trực tiếp collection nội bộ:** client phụ thuộc cấu trúc lưu trữ và có thể tự ý thay đổi dữ liệu, làm mất lợi ích đóng gói của Iterator.
- **Trả về lớp ConcreteIterator trong API công khai:** client bị phụ thuộc vào một cách triển khai. Hãy ưu tiên kiểu giao diện `Iterator<T>` trừ khi API thực sự cần công bố chức năng riêng.
- **Dùng chung một iterator cho nhiều lượt duyệt:** cursor bị chia sẻ và các client có thể làm sai trạng thái của nhau.
- **Không xử lý hết phần tử:** `next()` phải ném `NoSuchElementException` khi không còn phần tử; client nên kiểm tra `hasNext()` trước khi gọi.
- **Không xác định chính sách thay đổi dữ liệu:** client khó biết một lượt duyệt sẽ nhìn thấy phần tử mới, phát hiện thay đổi hay giữ nguyên bản chụp.

## Kiểm thử điểm tạo iterator

Khi kiểm thử một ConcreteAggregate, hãy kiểm tra cả hợp đồng tạo iterator lẫn chính sách duyệt mà aggregate công bố:

| Trường hợp | Điều cần xác minh |
|---|---|
| Aggregate rỗng | Iterator mới có `hasNext() == false`; gọi `next()` ném `NoSuchElementException` |
| Có một phần tử | Phần tử được trả về đúng một lần, sau đó `hasNext()` là `false` |
| Có nhiều phần tử | Thứ tự trả về đúng với thứ tự mà aggregate cam kết |
| Tạo hai iterator | Mỗi iterator bắt đầu ở vị trí đầu và có trạng thái độc lập |
| Thay đổi aggregate sau khi tạo iterator | Kết quả đúng với chính sách đã chọn, ví dụ bản chụp hoặc fail-fast |
| Duyệt đến cuối | Không lặp lại phần tử và xử lý đúng lời gọi `next()` vượt giới hạn |

Đối với ví dụ bản chụp, có thể tạo iterator thứ nhất, thêm phần tử mới vào board rồi tạo iterator thứ hai. Iterator thứ nhất phải duyệt tập phần tử cũ; iterator thứ hai phải bao gồm phần tử vừa thêm. Kiểm thử này xác nhận chính sách bản chụp được thực hiện tại thời điểm tạo iterator.

## Ghi nhớ

Aggregate xác định điểm bắt đầu cho việc duyệt; ConcreteAggregate quản lý dữ liệu và quyết định iterator cụ thể được tạo ra. Trong Java, `Iterable<T>.iterator()` là cách chuẩn để biểu diễn điểm tạo đó, còn `Iterator<T>` giữ hợp đồng duyệt. Khi thiết kế ConcreteAggregate, hãy trả về iterator có trạng thái độc lập, giữ kín cấu trúc lưu trữ và công bố rõ cách lượt duyệt phản ứng với thay đổi của collection.
