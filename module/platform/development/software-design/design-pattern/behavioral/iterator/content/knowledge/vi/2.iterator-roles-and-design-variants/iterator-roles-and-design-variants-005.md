# Luồng cộng tác từ tạo iterator đến kết thúc lượt duyệt

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt trách nhiệm của `Aggregate`, `ConcreteAggregate`, `Iterator`, `ConcreteIterator` và `Client`.
- Mô tả chuỗi lời gọi từ lúc client yêu cầu iterator đến khi lượt duyệt kết thúc.
- Giải thích iterator lưu trạng thái duyệt ở đâu và vì sao mỗi lượt duyệt thường cần một trạng thái riêng.
- Đọc và thiết kế luồng duyệt ngoài, duyệt trong, duyệt lười và các biến thể theo cấu trúc dữ liệu.
- Chọn chính sách phù hợp khi nguồn dữ liệu thay đổi hoặc cần giải phóng tài nguyên.

## Các vai trò tham gia

Mẫu Iterator tách việc quản lý dữ liệu khỏi việc điều khiển một lượt duyệt. Trong mô hình kinh điển có năm vai trò:

| Vai trò | Trách nhiệm | Câu hỏi mà vai trò trả lời |
|---|---|---|
| `Aggregate` | Khai báo thao tác tạo iterator. | Làm thế nào để yêu cầu một lượt duyệt? |
| `ConcreteAggregate` | Quản lý dữ liệu và tạo iterator phù hợp với cấu trúc lưu trữ. | Dữ liệu được tổ chức ra sao và iterator nào có thể duyệt nó? |
| `Iterator` | Khai báo giao thức duyệt, thường gồm kiểm tra phần tử tiếp theo và lấy phần tử đó. | Client được phép làm gì với lượt duyệt? |
| `ConcreteIterator` | Cài đặt thuật toán duyệt và giữ trạng thái của một lượt duyệt cụ thể. | Phần tử tiếp theo nằm ở đâu và phải chuyển trạng thái thế nào? |
| `Client` | Yêu cầu iterator, gọi các thao tác theo giao thức và xử lý phần tử nhận được. | Khi nào tiếp tục, dừng hoặc xử lý từng phần tử? |

Trong Java, `Iterable<E>` thường đóng vai trò `Aggregate`; `Iterator<E>` là giao diện iterator. Một lớp collection như `Playlist` hoặc `Catalog` đóng vai trò `ConcreteAggregate`, còn đối tượng được trả về từ `iterator()` là `ConcreteIterator`. Client có thể là một phương thức nghiệp vụ, vòng lặp `for-each` hoặc một thành phần xử lý dữ liệu.

Điều quan trọng là không chuyển trạng thái duyệt vào một biến dùng chung của aggregate. Aggregate quản lý dữ liệu; iterator quản lý vị trí hoặc cấu trúc phụ trợ của riêng lượt duyệt. Nhờ vậy, hai client có thể duyệt cùng một aggregate độc lập.

## Chuỗi cộng tác từ đầu đến cuối

Luồng thông thường bắt đầu khi client gọi factory method `iterator()` trên aggregate. Aggregate tạo một concrete iterator, khởi tạo trạng thái cần thiết rồi trả iterator cho client. Sau đó client lặp qua hai thao tác: hỏi còn phần tử hay không và lấy phần tử kế tiếp.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as ConcreteAggregate
    participant I as ConcreteIterator
    C->>A: iterator()
    A->>I: tạo iterator với trạng thái ban đầu
    I-->>A: iterator mới
    A-->>C: trả Iterator
    loop Mỗi bước duyệt
        C->>I: hasNext()
        I->>I: kiểm tra trạng thái duyệt
        I-->>C: true hoặc false
        opt Nếu còn phần tử
            C->>I: next()
            I->>A: đọc phần tử (nếu cần)
            A-->>I: phần tử hiện tại
            I->>I: cập nhật cursor
            I-->>C: trả phần tử
        end
    end
    Note over C,I: hasNext() trả false thì client kết thúc vòng lặp
```

Sơ đồ mô tả ý nghĩa cộng tác, không bắt buộc mọi iterator phải gọi ngược aggregate ở mỗi bước. Iterator trên mảng có thể giữ một tham chiếu đến mảng và đọc trực tiếp. Iterator trên cây có thể giữ một ngăn xếp các nút cần thăm. Iterator snapshot có thể duyệt bản sao đã tạo lúc khởi tạo. Trong tất cả trường hợp, client vẫn dùng cùng một giao thức.

### Bước 1: Client yêu cầu một lượt duyệt

Client gọi `aggregate.iterator()`. Đây là điểm tạo ra một đối tượng có trạng thái riêng. Aggregate quyết định cách khởi tạo dựa trên cấu trúc dữ liệu và chính sách duyệt đã chọn.

Với một danh sách, trạng thái ban đầu có thể là cursor ở vị trí đầu tiên. Với cây nhị phân duyệt trung thứ tự, iterator có thể chuẩn bị một ngăn xếp chứa đường đi đến nút tiếp theo. Với đồ thị, nó có thể cần hàng đợi và tập hợp các đỉnh đã thăm. Client không cần biết những chi tiết đó.

Một thiết kế thông thường trả về iterator mới cho mỗi lần gọi `iterator()`, nhờ đó các lượt duyệt không dùng chung cursor. Một nguồn dữ liệu một lần, chẳng hạn một luồng sự kiện hoặc cursor truy vấn, có thể có giới hạn khác; khi đó API cần công bố rõ việc chỉ được duyệt một lần.

### Bước 2: Iterator bắt đầu ở trạng thái trước phần tử đầu tiên

Sau khi được tạo, iterator chưa trả phần tử nào. Nó lưu đủ thông tin để xác định phần tử đầu tiên khi client gọi `next()`. Trạng thái có thể là một chỉ số, một nút hiện tại, một ngăn xếp, một hàng đợi, một ảnh chụp hoặc một bộ đệm cho phần tử được tạo lười.

Không nên giả định cursor luôn là số nguyên. Một iterator trên danh sách liên kết thường giữ tham chiếu đến nút tiếp theo; iterator trên cây có thể giữ nhiều nút trong ngăn xếp; iterator trên kết quả truy vấn có thể giữ vị trí trong bộ đệm dữ liệu.

### Bước 3: Client hỏi `hasNext()`

`hasNext()` trả lời liệu có thể lấy thêm một phần tử hay không. Lời gọi này không được làm client mất một phần tử. Nếu client gọi `hasNext()` nhiều lần liên tiếp mà nguồn dữ liệu không thay đổi, kết quả phải nhất quán và lần `next()` sau đó vẫn trả đúng phần tử kế tiếp.

Một iterator tạo phần tử lười có thể cần đọc trước một giá trị để biết còn dữ liệu hay không. Khi làm vậy, nó cần lưu giá trị đã đọc vào bộ đệm. Những lần `hasNext()` tiếp theo chỉ kiểm tra bộ đệm, không yêu cầu nguồn tạo thêm phần tử hoặc bỏ qua giá trị đang chờ.

### Bước 4: Client gọi `next()` để nhận phần tử

Khi `hasNext()` trả về `true`, client gọi `next()`. Iterator lấy phần tử kế tiếp theo thứ tự duyệt đã định nghĩa, cập nhật trạng thái nội bộ để lần gọi sau tiến đến phần tử tiếp theo, rồi trả phần tử cho client.

Nếu không còn phần tử, `next()` phải ném `NoSuchElementException`. Không nên trả `null` để báo kết thúc, vì `null` có thể là dữ liệu hợp lệ trong một số collection. `hasNext()` và `next()` có hai vai trò riêng: kiểm tra khả năng tiếp tục và thực hiện một bước duyệt.

### Bước 5: Client xử lý và quyết định có tiếp tục hay không

Client nhận giá trị và thực hiện nghiệp vụ: hiển thị, tính tổng, lọc, ghi ra tệp hoặc gửi sang thành phần khác. Sau đó client hỏi `hasNext()` lần nữa. Client có thể dừng sớm khi đạt điều kiện, chẳng hạn tìm thấy phần tử cần tìm hoặc đã đủ số kết quả.

Iterator không cần biết client xử lý phần tử ra sao. Ngược lại, client không cần biết iterator đã dùng cấu trúc phụ trợ nào để tìm phần tử tiếp theo. Đây là ranh giới cộng tác quan trọng của mẫu.

### Bước 6: Kết thúc lượt duyệt

Khi `hasNext()` trả về `false` và nguồn dữ liệu không thay đổi theo cách có thể mở rộng lượt duyệt, vòng lặp kết thúc. Với một collection ổn định, iterator ở trạng thái đã hết; những lần `hasNext()` sau vẫn trả về `false`, còn `next()` tiếp tục ném `NoSuchElementException`. Với iterator weakly consistent hoặc nguồn có thể thay đổi, hãy dựa vào hợp đồng cụ thể thay vì giả định mọi iterator đều nhìn thấy cùng một trạng thái kết thúc.

Giao diện `Iterator` chuẩn của Java không có thao tác `close()`. Với iterator duyệt một collection trong bộ nhớ, thường không cần bước giải phóng riêng. Nếu iterator giữ tài nguyên bên ngoài như cursor cơ sở dữ liệu, file hoặc kết nối, API cần xác định cách đóng tài nguyên. Có thể cung cấp một kiểu iterator mở rộng `AutoCloseable`, hoặc dùng một abstraction có vòng đời rõ ràng như `Stream` trong `try-with-resources`. Không nên giả định rằng thoát khỏi vòng lặp `for-each` sẽ tự đóng mọi tài nguyên mà iterator đang giữ.

## Ví dụ cộng tác bằng Java

Ví dụ `Playlist` dưới đây (Java 10 trở lên vì dùng `List.copyOf`) tạo một iterator có cursor riêng. Mỗi lần gọi `iterator()` chụp danh sách bài hát tại thời điểm tạo iterator. Vì vậy, một lượt duyệt không bị thay đổi bởi các lần thêm bài hát sau đó; iterator mới sẽ nhìn thấy dữ liệu mới.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Playlist implements Iterable<String> {
    private final List<String> tracks = new ArrayList<>();

    public void add(String title) {
        tracks.add(title);
    }

    @Override
    public Iterator<String> iterator() {
        List<String> snapshot = List.copyOf(tracks);

        return new Iterator<>() {
            private int cursor;

            @Override
            public boolean hasNext() {
                return cursor < snapshot.size();
            }

            @Override
            public String next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return snapshot.get(cursor++);
            }
        };
    }
}
```

Có thể quan sát rõ thời điểm tạo iterator và việc hai iterator giữ hai cursor độc lập:

```java
Playlist playlist = new Playlist();
playlist.add("Mở đầu");
playlist.add("Chủ đề chính");

Iterator<String> first = playlist.iterator();
Iterator<String> second = playlist.iterator();

System.out.println(first.next()); // Mở đầu
System.out.println(first.next()); // Chủ đề chính

playlist.add("Phần bổ sung");

// second có snapshot được tạo trước khi thêm bài mới.
while (second.hasNext()) {
    System.out.println(second.next());
}

// Iterator mới được tạo sau khi thêm sẽ nhìn thấy bài mới.
for (String title : playlist) {
    System.out.println(title);
}
```

Trong ví dụ này, `Playlist` là concrete aggregate; phương thức `iterator()` là điểm tạo; đối tượng ẩn danh là concrete iterator; `cursor` là trạng thái duyệt; đoạn mã gọi `next()` và `hasNext()` là client. `List.copyOf` tạo snapshot cấu trúc không cho sửa đổi và không chấp nhận phần tử `null`; đây là bản sao nông nên các đối tượng mutable bên trong vẫn được chia sẻ. Ví dụ giả định chỉ một luồng thay đổi `Playlist` trong lúc tạo snapshot; bản thân `ArrayList` và thao tác sao chép này không an toàn cho truy cập đồng thời. Nếu cần nhiều luồng, phải bổ sung đồng bộ hoặc chọn cấu trúc dữ liệu có chính sách đồng thời phù hợp.

## Duyệt ngoài và duyệt trong

Hai cách tổ chức cộng tác phổ biến khác nhau ở bên nào điều khiển từng bước duyệt.

| Cách duyệt | Bên điều khiển tiến trình | Ví dụ trong Java | Khi phù hợp |
|---|---|---|---|
| Duyệt ngoài (external iteration) | Client chủ động gọi `hasNext()` và `next()`. | Dùng trực tiếp `Iterator`, hoặc vòng lặp `for-each` với quyền dừng theo điều kiện của client. | Cần dừng sớm, xen kẽ nhiều lượt duyệt hoặc điều khiển chính xác thời điểm lấy phần tử. |
| Duyệt trong (internal iteration) | Aggregate hoặc pipeline nhận hành động cần thực hiện và tự điều khiển việc đi qua phần tử. | `Iterable.forEach(...)`, `Stream.forEach(...)`, `map`, `filter`, `reduce`. | Muốn mô tả thao tác xử lý dữ liệu ngắn gọn và giao quyền điều phối cho abstraction. |

Ví dụ duyệt ngoài:

```java
Iterator<String> iterator = playlist.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    if (title.equals("Chủ đề chính")) {
        break; // Client quyết định dừng sớm.
    }
    System.out.println(title);
}
```

Ví dụ duyệt trong:

```java
playlist.forEach(System.out::println);

playlist.stream()
        .filter(title -> title.startsWith("P"))
        .forEach(System.out::println);
```

`Iterable.forEach` trong Java có thể được hiện thực bằng cách dùng iterator ở bên trong, nhưng client chỉ truyền hành động cần thực hiện. Với Stream API, pipeline mô tả các bước xử lý và stream điều phối việc tiêu thụ phần tử. Duyệt trong giúp biểu đạt thao tác ở mức cao hơn; duyệt ngoài cho client quyền kiểm soát cursor trực tiếp.

## Các biến thể của ConcreteIterator

Giao diện bên ngoài có thể giữ nguyên trong khi trạng thái và thuật toán bên trong thay đổi theo cấu trúc dữ liệu.

### Cursor theo chỉ số hoặc theo nút

Với mảng hoặc danh sách truy cập ngẫu nhiên, iterator có thể giữ một chỉ số `cursor`. Với danh sách liên kết, nó có thể giữ tham chiếu đến nút kế tiếp. Cách theo nút tránh phải tìm lại vị trí từ đầu mỗi lần lấy phần tử. Client không cần biết lựa chọn này.

### Iterator trên cây và đồ thị

Iterator duyệt cây theo tiền thứ tự, trung thứ tự hoặc hậu thứ tự có thể giữ một ngăn xếp để ghi nhớ đường đi. Duyệt theo chiều rộng thường dùng hàng đợi. Iterator đồ thị thường cần thêm tập hợp các đỉnh đã thăm để tránh đi lại vô hạn qua chu trình.

Mỗi thứ tự duyệt là một chính sách khác nhau. Có thể cung cấp các factory method riêng như `preOrderIterator()` và `breadthFirstIterator()`, hoặc truyền một chiến lược duyệt vào aggregate. Tên API nên làm rõ thứ tự vì thứ tự có thể ảnh hưởng trực tiếp đến kết quả nghiệp vụ.

### Iterator đọc trực tiếp hoặc iterator snapshot

Iterator đọc trực tiếp nguồn dữ liệu có thể nhìn thấy trạng thái collection theo chính sách của triển khai. Với collection fail-fast như `ArrayList`, sửa đổi cấu trúc ngoài iterator thường được phát hiện và có thể gây `ConcurrentModificationException`; cơ chế này chỉ best-effort.

Iterator snapshot duyệt bản sao được chụp tại một thời điểm. `CopyOnWriteArrayList` là ví dụ: iterator duyệt ảnh chụp mảng và không nhìn thấy thay đổi về sau. Cách này hữu ích khi đọc nhiều và cập nhật ít, nhưng việc sao chép làm tăng chi phí bộ nhớ và ghi.

Một số collection đồng thời như `ConcurrentHashMap` cung cấp iterator weakly consistent. Iterator có thể quan sát một phần thay đổi diễn ra trong lúc duyệt mà không đại diện cho snapshot nhất quán. Vì vậy, API phải nêu rõ liệu lượt duyệt có phản ánh cập nhật mới hay không.

### Iterator chỉ đọc hoặc hỗ trợ sửa đổi

Iterator chỉ đọc không cung cấp thao tác xóa. Iterator chuẩn Java có `remove()` nhưng đây là thao tác tùy chọn; triển khai không hỗ trợ có thể ném `UnsupportedOperationException`. `ListIterator` mở rộng khả năng duyệt hai chiều và có thể hỗ trợ `add()` hoặc `set()`.

Nếu iterator cho phép sửa đổi, hợp đồng cần quy định chính xác thao tác nào hợp lệ sau mỗi lần `next()` hoặc `previous()`. Ví dụ, `Iterator.remove()` chỉ được gọi một lần sau một lần `next()`; gọi trước `next()` hoặc gọi lặp mà không có lần `next()` mới sẽ gây `IllegalStateException`.

## Ranh giới trách nhiệm khi nguồn dữ liệu thay đổi

Aggregate sở hữu dữ liệu và quyết định chính sách cung cấp iterator. Concrete iterator thực thi chính sách đó; client tuân theo hợp đồng đã công bố. Ba chính sách thường gặp là:

| Chính sách | Trách nhiệm và hành vi |
|---|---|
| Fail-fast | Iterator kiểm tra một số thay đổi cấu trúc ngoài iterator và có thể ném `ConcurrentModificationException`. Đây là cơ chế phát hiện lỗi best-effort, không phải khóa luồng. |
| Snapshot | Iterator tiếp tục duyệt bản sao đã tạo; thay đổi về sau của aggregate không tác động đến lượt duyệt đó. |
| Weakly consistent | Iterator cho phép cập nhật đồng thời và có thể phản ánh một phần thay đổi; lượt duyệt không nhất thiết tương ứng với trạng thái tại một thời điểm duy nhất. |

Client không nên tự suy luận chính sách từ tên lớp hoặc từ việc một lần chạy không ném ngoại lệ. Hãy đọc hợp đồng của collection. Nếu cần một kết quả nhất quán, hãy chọn snapshot hoặc cơ chế đồng bộ phù hợp. Nếu cần cập nhật đồng thời, dùng collection được thiết kế cho mục tiêu đó. Không dựa vào fail-fast để ngăn race condition.

## Các lỗi cộng tác thường gặp

| Lỗi thiết kế | Hậu quả | Cách xử lý |
|---|---|---|
| Aggregate giữ một iterator duy nhất và trả lại cho mọi client | Hai client làm thay đổi cursor của nhau; lượt duyệt thứ hai có thể bắt đầu ở giữa hoặc đã hết. | Tạo iterator độc lập cho mỗi lượt duyệt, trừ khi API công bố rõ nguồn chỉ dùng một lần. |
| Client truy cập trực tiếp mảng, nút hoặc chỉ số nội bộ | Client phụ thuộc cách lưu trữ và khó thay đổi cấu trúc dữ liệu. | Đưa thao tác lấy phần tử tiếp theo vào iterator. |
| `hasNext()` làm mất phần tử hoặc tăng cursor mỗi lần gọi | Gọi kiểm tra nhiều lần làm bỏ qua phần tử. | Giữ `hasNext()` ổn định; nếu cần đọc trước, lưu phần tử trong bộ đệm. |
| `next()` trả về `null` khi hết | Không phân biệt được phần tử `null` với trạng thái kết thúc. | Ném `NoSuchElementException` khi hết. |
| Iterator không nêu chính sách thay đổi nguồn | Client không biết có thể thêm/xóa trong lúc duyệt hay không. | Công bố fail-fast, snapshot, weakly consistent hoặc quy tắc khác. |
| Iterator giữ tài nguyên ngoài nhưng không có cách đóng | Có thể rò rỉ cursor, file hoặc kết nối khi client dừng sớm. | Thiết kế vòng đời có `close()` hoặc dùng abstraction quản lý tài nguyên. |

## Cách kiểm tra một thiết kế Iterator

Khi xem xét một triển khai, hãy lần theo một lượt duyệt cụ thể và trả lời các câu hỏi sau:

1. Client gọi phương thức nào để lấy iterator? Factory có trả về một trạng thái duyệt mới hay không?
2. Concrete iterator lưu trạng thái gì: chỉ số, nút, ngăn xếp, hàng đợi, snapshot hay bộ đệm?
3. `hasNext()` có thể được gọi nhiều lần mà không làm mất phần tử không?
4. `next()` có trả đúng phần tử kế tiếp, cập nhật trạng thái và ném `NoSuchElementException` khi hết không?
5. Hai iterator trên cùng aggregate có thể tiến độc lập không?
6. Thứ tự duyệt và chính sách thay đổi collection có được công bố rõ không?
7. Nếu client dừng sớm, tài nguyên mà iterator đang giữ được giải phóng bằng cách nào?

Có thể kiểm thử bằng các tình huống: aggregate rỗng; chỉ có một phần tử; gọi `hasNext()` lặp lại; gọi `next()` sau khi hết; tạo hai iterator; sửa collection giữa hai bước duyệt; và dừng sớm khi iterator đang giữ tài nguyên. Với iterator hỗ trợ sửa đổi, bổ sung các trường hợp gọi `remove()` hoặc `ListIterator.add()`/`set()` sai thứ tự.

## Kết luận

Luồng cộng tác của Iterator bắt đầu khi client yêu cầu aggregate tạo một lượt duyệt. Concrete iterator khởi tạo trạng thái riêng, trả lời `hasNext()`, cung cấp phần tử qua `next()` và báo kết thúc khi không còn phần tử. Client chỉ điều khiển nhịp duyệt và xử lý giá trị; aggregate cùng iterator che giấu cấu trúc lưu trữ và thuật toán chuyển bước. Khi chọn biến thể, cần làm rõ ai điều khiển vòng lặp, trạng thái cursor được biểu diễn ra sao, thứ tự duyệt, chính sách cập nhật nguồn và vòng đời tài nguyên.
