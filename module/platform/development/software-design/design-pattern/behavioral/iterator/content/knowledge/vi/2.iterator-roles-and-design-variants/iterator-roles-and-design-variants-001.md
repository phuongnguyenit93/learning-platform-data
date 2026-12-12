# Iterator: khai báo giao thức kiểm tra và lấy phần tử tiếp theo

## Mục tiêu

Sau bài học này, bạn có thể:

- Giải thích vì sao một iterator cần tách thao tác kiểm tra còn phần tử khỏi thao tác lấy phần tử tiếp theo.
- Mô tả vai trò của tập hợp, iterator cụ thể và mã khách trong mẫu Iterator.
- Cài đặt giao thức `hasNext()` và `next()` bằng Java, bao gồm hành vi khi đã duyệt hết.
- Chọn cách duyệt phù hợp khi collection thay đổi, khi cần duyệt nhiều lần hoặc khi cần duyệt theo chiều ngược.

## Vấn đề: mã sử dụng không nên phụ thuộc cấu trúc lưu trữ

Giả sử một ứng dụng quản lý danh sách tài liệu. Ban đầu, tài liệu nằm trong mảng. Sau đó, nhóm phát triển chuyển sang `ArrayList`, một danh sách liên kết hoặc một nguồn dữ liệu đọc từng phần. Nếu mã hiển thị tài liệu phải biết cách lấy phần tử ở chỉ số nào, cách đi qua nút kế tiếp hoặc cách tải trang dữ liệu, mỗi lần thay đổi cấu trúc lưu trữ đều có thể buộc nhiều nơi trong ứng dụng thay đổi.

Mẫu Iterator giải quyết vấn đề này bằng cách cung cấp một đối tượng chuyên trách duyệt tuần tự. Mã khách chỉ yêu cầu một phần tử tiếp theo và kiểm tra xem còn phần tử hay không. Tập hợp vẫn quản lý dữ liệu và cách lưu trữ; iterator quản lý vị trí duyệt.

Trong Java, hai kiểu trừu tượng quan trọng là:

- `Iterable<T>`: một đối tượng có thể cung cấp iterator thông qua phương thức `iterator()`.
- `Iterator<T>`: giao thức để duyệt các phần tử, chủ yếu qua `hasNext()` và `next()`.

Sự tách biệt này cho phép mã khách làm việc với `Iterable<T>` hoặc `Iterator<T>` thay vì phụ thuộc vào mảng, danh sách hay cấu trúc dữ liệu cụ thể.

## Giao thức cốt lõi: hasNext() và next()

Một vòng duyệt thông thường có dạng:

```java
Iterator<String> iterator = documents.iterator();

while (iterator.hasNext()) {
    String document = iterator.next();
    System.out.println(document);
}
```

Hai phương thức có trách nhiệm khác nhau.

| Phương thức | Trách nhiệm | Quy tắc khi sử dụng |
|---|---|---|
| `hasNext()` | Cho biết iterator còn phần tử để trả về hay không. | Không làm tiến vị trí duyệt. Có thể gọi nhiều lần liên tiếp mà không bỏ qua phần tử. |
| `next()` | Trả về phần tử kế tiếp và tiến vị trí duyệt. | Mỗi lần gọi thành công lấy đúng một phần tử. Nếu đã hết, phải ném `NoSuchElementException`. |

Có thể hình dung trạng thái của iterator như một con trỏ đứng trước phần tử sắp được trả về:

```text
Dữ liệu:       [ A ] [ B ] [ C ]
                  ^
               vị trí đầu

hasNext()  -> true       (vị trí không đổi)
next()     -> A          (vị trí chuyển đến trước B)
hasNext()  -> true
next()     -> B
next()     -> C
hasNext()  -> false
next()     -> NoSuchElementException
```

Điểm quan trọng là `hasNext()` không tiêu thụ phần tử. Nếu gọi `hasNext()` ba lần trước `next()`, phần tử được trả về vẫn là phần tử kế tiếp ban đầu. Điều này giúp mã khách kiểm tra điều kiện trước khi lấy dữ liệu mà không làm mất dữ liệu.

### Vì sao cần cả hai phương thức?

Nếu chỉ có `next()`, mã khách phải gọi thử và dùng một giá trị đặc biệt để nhận biết đã hết dữ liệu. Cách đó không an toàn nếu giá trị đặc biệt cũng có thể là một phần tử hợp lệ. Chẳng hạn, `null` có thể là phần tử được lưu trong collection; vì vậy không thể mặc định `next() == null` có nghĩa là kết thúc.

Với hai phương thức riêng biệt:

1. `hasNext()` trả lời câu hỏi về trạng thái duyệt.
2. `next()` trả về dữ liệu thực tế.
3. `NoSuchElementException` biểu thị việc gọi `next()` khi không còn phần tử.

Nhờ đó, iterator có thể duyệt collection chứa `null` mà không nhập nhằng giữa dữ liệu và tín hiệu kết thúc.

### Các phương thức còn lại của Iterator

Trong Java, `Iterator<T>` còn có:

- `remove()`: xóa phần tử cuối cùng được trả về bởi `next()`, nếu iterator hỗ trợ thao tác này. Đây là thao tác tùy chọn; triển khai mặc định ném `UnsupportedOperationException`. Theo hợp đồng, không thể gọi `remove()` trước lần `next()` đầu tiên hoặc gọi lặp lại mà chưa có lần `next()` tiếp theo.
- `forEachRemaining(Consumer<? super T> action)`: thực hiện hành động với các phần tử còn lại. Đây là phương thức mặc định có từ Java 8.

Không phải iterator nào cũng hỗ trợ xóa. Mã khách cần biết hợp đồng của collection đang dùng và không nên giả định rằng mọi iterator đều cho phép `remove()`.

## Các vai trò cộng tác trong mẫu Iterator

Một triển khai điển hình có bốn vai trò:

| Vai trò | Trách nhiệm | Ví dụ trong Java |
|---|---|---|
| Aggregate | Định nghĩa cách lấy iterator. | `Iterable<T>` |
| Concrete Aggregate | Lưu trữ phần tử và tạo iterator phù hợp. | Một collection hoặc lớp tự xây dựng triển khai `Iterable<T>` |
| Iterator | Khai báo giao thức duyệt. | `Iterator<T>` |
| Concrete Iterator | Giữ trạng thái duyệt và cài đặt cách lấy phần tử tiếp theo. | Một lớp hoặc đối tượng ẩn danh triển khai `Iterator<T>` |

Mã khách là nơi sử dụng iterator. Mã khách không cần biết Concrete Aggregate đang dùng mảng, danh sách hay một cấu trúc khác. Nó chỉ cần một đối tượng đáp ứng giao thức.

Trong Java, phương thức `iterator()` đóng vai trò điểm tạo iterator. Một lớp triển khai `Iterable<T>` có thể tạo một iterator mới cho mỗi lượt duyệt. Mỗi iterator giữ con trỏ riêng, do đó hai lượt duyệt có thể tiến độc lập.

## Tự cài đặt một Iterable và Iterator

Ví dụ dưới đây mô phỏng một kệ tài liệu. Kệ lưu tài liệu trong `ArrayList`, nhưng người dùng chỉ nhận được giao thức `Iterable<T>` và `Iterator<T>`.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Shelf<T> implements Iterable<T> {
    private final List<T> items = new ArrayList<>();
    private int modCount;

    public void add(T item) {
        items.add(item);
        modCount++;
    }

    @Override
    public Iterator<T> iterator() {
        return new Iterator<T>() {
            private int cursor;
            private final int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < items.size();
            }

            @Override
            public T next() {
                checkForComodification();

                if (cursor >= items.size()) {
                    throw new NoSuchElementException(
                        "Không còn tài liệu để duyệt"
                    );
                }

                T item = items.get(cursor);
                cursor++;
                return item;
            }
        };
    }
}
```

Ta có thể sử dụng lớp này như sau:

```java
Shelf<String> shelf = new Shelf<>();
shelf.add("Thiết kế hướng đối tượng");
shelf.add("Mẫu Iterator");
shelf.add("Kiểm thử phần mềm");

// Duyệt bằng giao thức Iterator một cách tường minh.
Iterator<String> iterator = shelf.iterator();

while (iterator.hasNext()) {
    String title = iterator.next();
    System.out.println(title);
}

// Java enhanced for cũng sử dụng iterator với đối tượng Iterable.
for (String title : shelf) {
    System.out.println(title);
}
```

### Đọc cách triển khai

- `Shelf<T>` là Concrete Aggregate. Nó sở hữu danh sách `items` và quyết định cách tạo iterator.
- `iterator()` trả về một Concrete Iterator. Đối tượng ẩn danh này giữ `cursor`, tức vị trí của phần tử tiếp theo.
- `hasNext()` so sánh `cursor` với số phần tử hiện tại. Phương thức không tăng `cursor`.
- `next()` kiểm tra trạng thái, lấy phần tử tại `cursor`, sau đó tăng con trỏ. Nếu không còn phần tử, nó ném `NoSuchElementException`.
- Mã khách chỉ gọi `iterator()`, `hasNext()` và `next()`. Nó không truy cập trực tiếp vào `items`.

Ví dụ cũng thể hiện một chính sách thay đổi collection: iterator ghi nhận `modCount` tại thời điểm được tạo. Nếu phương thức `add()` làm thay đổi cấu trúc kệ trong lúc iterator đang tồn tại, lần kiểm tra tiếp theo sẽ ném `ConcurrentModificationException`. Đây là chính sách fail-fast đơn giản để phát hiện việc sửa đổi cấu trúc trong quá trình duyệt.

Đây là ví dụ học tập, không phải collection an toàn cho đa luồng. `modCount` không có cơ chế đồng bộ; kiểm tra fail-fast không đảm bảo phát hiện mọi tranh chấp giữa các luồng và không thay thế khóa hay collection đồng thời chuyên dụng. Trong ứng dụng thực tế, cần chọn chính sách nhất quán với yêu cầu truy cập dữ liệu.

## Duyệt bằng for-each và Iterator tường minh

Với một đối tượng triển khai `Iterable<T>`, vòng lặp enhanced for thường là cách viết gọn:

```java
for (String title : shelf) {
    System.out.println(title);
}
```

Về ý tưởng, trình biên dịch chuyển vòng lặp này thành thao tác lấy iterator, kiểm tra `hasNext()` và gọi `next()`:

```java
for (Iterator<String> it = shelf.iterator(); it.hasNext(); ) {
    String title = it.next();
    System.out.println(title);
}
```

Dùng enhanced for khi chỉ cần duyệt lần lượt. Dùng iterator tường minh khi cần điều khiển lượt duyệt, chẳng hạn:

- Dừng sớm theo điều kiện và tiếp tục sử dụng chính iterator đó.
- Gọi `remove()` nếu iterator hỗ trợ xóa.
- Truyền iterator cho một phương thức khác để phương thức đó tiêu thụ các phần tử còn lại.
- Kết hợp nhiều iterator hoặc xây dựng một iterator biến đổi dữ liệu.

Không nên gọi `next()` vô điều kiện sau khi iterator đã hết. Mẫu an toàn thông thường là kiểm tra `hasNext()` trước mỗi lần lấy phần tử.

## Các biến thể thiết kế thường gặp

Giao thức `hasNext()` và `next()` giữ nguyên ý tưởng cốt lõi, nhưng iterator có thể khác nhau về nơi giữ trạng thái, hướng duyệt và cách phản ứng khi dữ liệu thay đổi.

### Iterator bên ngoài và duyệt bên trong

**Iterator bên ngoài (external iterator)** để mã khách điều khiển tiến độ. Mã khách gọi `hasNext()` và `next()`, vì thế có thể dừng, bỏ qua hoặc xử lý từng phần tử theo nhu cầu. `Iterator<T>` của Java là ví dụ quen thuộc.

**Duyệt bên trong (internal iteration)** để collection hoặc đối tượng cung cấp dữ liệu điều khiển vòng lặp và gọi hành động do mã khách cung cấp. Ví dụ, `Iterable.forEach(action)` hoặc Stream API. Cách này thường ngắn gọn khi muốn áp dụng một hành động cho toàn bộ dữ liệu; mã khách ít kiểm soát trực tiếp trạng thái con trỏ hơn.

### Iterator một chiều và hai chiều

`Iterator<T>` chuẩn duyệt theo chiều tiến. Khi cần đi tới và quay lui trong danh sách, Java cung cấp `ListIterator<T>`, một giao diện mở rộng `Iterator<T>` với các thao tác như:

- `hasPrevious()` và `previous()` để kiểm tra và lấy phần tử trước đó.
- `nextIndex()` và `previousIndex()` để xem vị trí chỉ số.
- `add(E)` và `set(E)` để cập nhật danh sách theo hợp đồng của `ListIterator`.

`ListIterator` chỉ phù hợp với danh sách. Không nên đưa các thao tác dựa trên chỉ số vào giao thức iterator tổng quát nếu mọi cấu trúc dữ liệu không thể hỗ trợ chúng.

### Iterator live, snapshot và fail-fast

Khi collection thay đổi trong lúc duyệt, iterator cần có chính sách rõ ràng:

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Live | Tiếp tục đọc từ collection hiện tại; thay đổi mới có thể ảnh hưởng đến phần tử được duyệt. | Khi muốn lượt duyệt phản ánh dữ liệu đang thay đổi và có thể định nghĩa được quy tắc nhất quán. |
| Snapshot | Duyệt ảnh chụp dữ liệu tại thời điểm tạo iterator; thay đổi sau đó không làm thay đổi lượt duyệt hiện tại. | Khi cần một lượt duyệt ổn định, chấp nhận chi phí tạo bản sao hoặc giữ ảnh chụp. |
| Fail-fast | Phát hiện một số thay đổi cấu trúc ngoài iterator và ném `ConcurrentModificationException`. | Khi muốn phát hiện sớm lỗi lập trình do sửa collection trong lúc duyệt. |
| Weakly consistent | Cho phép duyệt trong khi có cập nhật đồng thời; kết quả có thể phản ánh một phần thay đổi mà không cam kết là ảnh chụp tại một thời điểm. | Khi dùng collection đồng thời được thiết kế cho truy cập nhiều luồng. |

Ví dụ trong thư viện Java:

- Iterator của `ArrayList` có tính fail-fast theo cơ chế best-effort. Nếu cấu trúc danh sách bị sửa ngoài iterator trong lúc duyệt, iterator có thể ném `ConcurrentModificationException`. Không được dựa vào ngoại lệ này để đồng bộ luồng hoặc bảo đảm tính đúng đắn.
- Iterator của `CopyOnWriteArrayList` duyệt trên snapshot của mảng tại thời điểm tạo iterator. Các cập nhật sau đó không xuất hiện trong lượt duyệt hiện tại; thao tác xóa qua iterator không được hỗ trợ.
- Iterator của `ConcurrentHashMap` có tính weakly consistent. Nó có thể quan sát một số cập nhật đồng thời, không đại diện cho snapshot cố định và không ném `ConcurrentModificationException` chỉ vì map thay đổi.

Tên gọi chính sách giúp người thiết kế và người sử dụng hiểu dữ liệu nào có thể xuất hiện trong lượt duyệt. Khi chọn collection, hãy đọc hợp đồng của iterator cụ thể thay vì suy luận từ tên giao diện `Iterator`.

### Iterator lười và iterator biến đổi

Iterator không nhất thiết phải lưu sẵn toàn bộ kết quả. Một iterator lười (lazy iterator) có thể tính hoặc tải phần tử khi `next()` được gọi. Cách này hữu ích với dãy lớn, dữ liệu phân trang hoặc nguồn dữ liệu phát sinh theo yêu cầu.

Một iterator lọc (filtering iterator) có thể bọc iterator khác và chỉ trả về phần tử thỏa điều kiện. Khi `hasNext()` tìm phần tử phù hợp, nó có thể cần đọc trước từ iterator bên trong. Để vẫn tuân thủ giao thức, phần tử tìm được phải được lưu đệm: gọi `hasNext()` nhiều lần không được làm mất phần tử đó; `next()` mới tiêu thụ phần tử đã lưu đệm. Đây là ví dụ cho thấy iterator có thể kết hợp bằng cách bọc iterator khác mà không để mã khách biết cấu trúc nguồn.

## Những trường hợp biên cần kiểm tra

Khi cài đặt iterator, hãy kiểm tra ít nhất các tình huống sau:

1. **Collection rỗng:** `hasNext()` trả về `false` ngay từ đầu; gọi `next()` ném `NoSuchElementException`.
2. **Chỉ có một phần tử:** lần gọi `next()` đầu tiên trả về phần tử đó; lần kiểm tra tiếp theo trả về `false`.
3. **Gọi hasNext() nhiều lần:** kết quả không làm thay đổi phần tử mà lần `next()` tiếp theo sẽ trả về.
4. **Gọi next() sau khi hết:** phải báo `NoSuchElementException`, không trả về giá trị giả như `null`.
5. **Phần tử null:** nếu collection cho phép `null`, iterator vẫn phải phân biệt phần tử này với trạng thái kết thúc.
6. **Hai iterator trên cùng aggregate:** mỗi iterator mới nên có trạng thái duyệt độc lập nếu hợp đồng của collection hứa hỗ trợ nhiều lượt duyệt.
7. **Collection bị sửa khi đang duyệt:** xác minh chính sách live, snapshot, fail-fast hoặc weakly consistent đã chọn.
8. **remove():** kiểm tra iterator có hỗ trợ hay không và tuân thủ quy tắc chỉ xóa phần tử vừa được `next()` trả về.

Một lỗi thường gặp là tăng con trỏ ngay trong `hasNext()`. Khi đó, chỉ riêng việc kiểm tra điều kiện cũng có thể bỏ qua phần tử. Một lỗi khác là trả về `null` khi hết dữ liệu; cách này khiến mã khách không thể phân biệt kết thúc với một phần tử `null` hợp lệ.

## Quy trình thiết kế một iterator

Khi tự xây dựng iterator, hãy đi theo trình tự sau:

1. Xác định aggregate sở hữu dữ liệu và kiểu phần tử cần trả về.
2. Xác định thứ tự duyệt: tiến, lùi, theo bộ lọc, theo nhóm hay theo nguồn dữ liệu lười.
3. Chọn trạng thái tối thiểu cần giữ trong iterator, thường là tham chiếu tới aggregate và vị trí hiện tại.
4. Định nghĩa rõ `hasNext()` có kiểm tra gì và bảo đảm không tiêu thụ phần tử.
5. Định nghĩa `next()` lấy phần tử nào, cập nhật trạng thái ra sao và xử lý thế nào khi đã hết.
6. Quyết định có hỗ trợ `remove()` hay không; nếu không, giữ hành vi `UnsupportedOperationException`.
7. Công bố iterator qua `Iterable<T>` để mã khách không phụ thuộc cấu trúc lưu trữ.
8. Ghi rõ chính sách khi collection thay đổi và kiểm tra các trường hợp biên.

Giao thức nhỏ và rõ ràng giúp iterator dễ sử dụng, nhưng hợp đồng về trạng thái và thay đổi dữ liệu mới quyết định lượt duyệt có đáng tin cậy hay không.

## Tự kiểm tra

Hãy trả lời các câu hỏi sau sau khi đọc bài:

1. Vì sao `hasNext()` không nên tăng con trỏ duyệt?
2. Khi iterator đã hết phần tử, `next()` phải làm gì?
3. `Iterable<T>` khác `Iterator<T>` ở trách nhiệm nào?
4. Vì sao hai iterator được tạo từ cùng một collection có thể duyệt độc lập?
5. Fail-fast có bảo đảm collection an toàn cho đa luồng không? Vì sao?
6. Khi xây dựng iterator lọc, cần làm gì để nhiều lần gọi `hasNext()` không làm mất phần tử phù hợp?

Nếu có thể trả lời và giải thích các trường hợp biên ở trên, bạn đã nắm được hợp đồng cốt lõi để triển khai hoặc sử dụng Iterator trong Java.

