# Lợi ích đóng gói cấu trúc lưu trữ và giảm phụ thuộc của mã sử dụng

*Chương: Bản chất và phạm vi áp dụng mẫu Iterator*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator được dùng để duyệt tuần tự các phần tử mà mã sử dụng không cần biết dữ liệu được lưu trữ bên trong như thế nào. Bài học này tập trung vào lợi ích thiết kế đó: đối tượng tập hợp quản lý dữ liệu và cung cấp cách bắt đầu duyệt, còn mã sử dụng chỉ làm việc với từng phần tử được trả về.

## 1. Vấn đề khi mã sử dụng biết quá nhiều về cấu trúc lưu trữ

Giả sử một chương trình cần in tên các bài hát trong danh sách phát. Nếu mã sử dụng nhận trực tiếp một `ArrayList`, nó có thể duyệt bằng chỉ số:

```java
List<String> tracks = new ArrayList<>();
tracks.add("Mùa xuân");
tracks.add("Ngày mới");

for (int index = 0; index < tracks.size(); index++) {
    System.out.println(tracks.get(index));
}
```

Cách viết này phù hợp với `ArrayList`, vì truy cập một phần tử theo chỉ số thường có độ phức tạp O(1). Nhưng nếu thay cấu trúc bên trong bằng `LinkedList`, `get(index)` phải đi qua các nút để tìm phần tử. Duyệt toàn bộ danh sách bằng cách gọi `get` lặp lại có thể tốn O(n²), dù mục đích của chương trình chỉ là đọc lần lượt từng bài hát.

Vấn đề sâu hơn xuất hiện khi lớp chứa dữ liệu để lộ mảng, danh sách cụ thể, nút liên kết hoặc các phương thức thao tác nội bộ. Khi đó, mã sử dụng có thể:

- Phụ thuộc vào cách truy cập như chỉ số, con trỏ nút hoặc khóa nội bộ.
- Tự cài đặt lại logic tìm phần tử kế tiếp ở nhiều nơi.
- Phải sửa khi cấu trúc lưu trữ hoặc thuật toán duyệt thay đổi.
- Vô tình dựa vào chi tiết triển khai chưa từng được cam kết trong API.

Đây là dạng phụ thuộc không cần thiết. Mã sử dụng thường chỉ cần biết phần tử tiếp theo là gì, chứ không cần biết phần tử đó nằm ở ô mảng nào hay được nối với nút nào.

## 2. Iterator tạo ranh giới giữa cách duyệt và cách lưu trữ

Iterator tách hai trách nhiệm:

1. **Tập hợp** sở hữu dữ liệu, kiểm soát cấu trúc lưu trữ và tạo một đối tượng duyệt.
2. **Iterator** giữ trạng thái duyệt, xác định phần tử kế tiếp và cung cấp phần tử đó qua một giao diện thống nhất.

Mã sử dụng gọi các thao tác của giao diện Iterator để lấy từng phần tử. Nó không trực tiếp truy cập các trường hoặc nút nội bộ.

```mermaid
flowchart LR
    Client["Mã sử dụng"] -->|"iterator(), hasNext(), next()"| Cursor["Iterator<T>"]
    Aggregate["Tập hợp / Iterable<T>"] -->|"tạo iterator"| Cursor
    Cursor -->|"truy cập theo cách riêng"| Storage["Cấu trúc lưu trữ nội bộ"]
```

Trong Java, hai giao diện thường gặp là:

- `Iterable<T>` biểu diễn một đối tượng có thể cung cấp iterator thông qua `iterator()`.
- `Iterator<T>` biểu diễn một lượt duyệt. `hasNext()` cho biết còn phần tử hay không; `next()` trả về phần tử tiếp theo và tiến trạng thái duyệt.

Vòng lặp `for-each` sử dụng cơ chế `Iterable`:

```java
for (String track : playlist) {
    System.out.println(track);
}
```

Về ý nghĩa, vòng lặp trên tương đương với việc lấy iterator rồi gọi `hasNext()` và `next()` cho đến khi hết phần tử. Vì mã sử dụng chỉ cần hợp đồng `Iterable<String>`, nó không phải biết iterator đang đi qua mảng, danh sách liên kết hay một cấu trúc khác.

## 3. Ví dụ: danh sách phát ẩn cấu trúc nút liên kết

Ví dụ sau cài đặt một `Playlist` bằng danh sách liên kết đơn. Lớp `Node` và các tham chiếu `head`, `tail` đều là chi tiết riêng tư. Bên ngoài chỉ nhìn thấy khả năng thêm bài hát và duyệt qua `Iterable<String>`.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class Playlist implements Iterable<String> {
    private static final class Node {
        private final String value;
        private Node next;

        private Node(String value) {
            this.value = value;
        }
    }

    private Node head;
    private Node tail;

    public void add(String value) {
        Node node = new Node(value);
        if (head == null) {
            head = node;
        } else {
            tail.next = node;
        }
        tail = node;
    }

    @Override
    public Iterator<String> iterator() {
        return new Iterator<String>() {
            private Node current = head;

            @Override
            public boolean hasNext() {
                return current != null;
            }

            @Override
            public String next() {
                if (!hasNext()) {
                    throw new NoSuchElementException("Playlist đã hết phần tử");
                }

                String value = current.value;
                current = current.next;
                return value;
            }
        };
    }
}
```

Mã sử dụng không cần biết `Playlist` có `head`, `tail` hay `Node`:

```java
Playlist playlist = new Playlist();
playlist.add("Mùa xuân");
playlist.add("Ngày mới");

for (String track : playlist) {
    System.out.println(track);
}
```

`iterator()` tạo một đối tượng duyệt mới với con trỏ `current` riêng. Vì vậy, hai lượt duyệt có trạng thái độc lập:

```java
Iterator<String> first = playlist.iterator();
Iterator<String> second = playlist.iterator();

System.out.println(first.next());  // Mùa xuân
System.out.println(first.next());  // Ngày mới
System.out.println(second.next()); // Mùa xuân
```

Việc tiến `first` không làm `second` tiến theo. Đây là lợi ích quan trọng khi nhiều phần mã cần duyệt cùng một tập hợp trong các lượt riêng biệt.

## 4. Những phụ thuộc được giảm bớt

Khi API công khai chỉ yêu cầu `Iterable<T>` hoặc trả về `Iterator<T>`, lớp tập hợp có thể thay đổi cách lưu trữ mà phần lớn mã sử dụng vẫn giữ nguyên.

| Khía cạnh | Khi để lộ cấu trúc lưu trữ | Khi cung cấp Iterator |
|---|---|---|
| Truy cập phần tử | Mã sử dụng có thể dựa vào chỉ số hoặc nút nội bộ | Mã sử dụng yêu cầu phần tử kế tiếp |
| Thay đổi cấu trúc | Có thể buộc sửa các vòng lặp và thuật toán ở phía gọi | Thường chỉ cần thay đổi phần triển khai tập hợp và iterator |
| Trạng thái duyệt | Có thể bị chia sẻ hoặc lặp lại trong nhiều đoạn mã | Mỗi iterator có trạng thái duyệt riêng |
| Trách nhiệm | Mã sử dụng phải biết cách đi đến phần tử tiếp theo | Tập hợp và iterator quản lý việc duyệt |

Các lợi ích chính gồm:

### 4.1. Che giấu biểu diễn dữ liệu

Lớp tập hợp có thể lưu phần tử trong mảng, danh sách liên kết, cây, hoặc lấy tuần tự từ một nguồn dữ liệu. Nếu hợp đồng duyệt được giữ ổn định, mã gọi không cần thay đổi theo biểu diễn nội bộ.

### 4.2. Giảm liên kết giữa các lớp

Mã sử dụng phụ thuộc vào một hợp đồng nhỏ (`Iterable`/`Iterator`) thay vì phụ thuộc vào lớp triển khai cụ thể. Điều này giúp thay thế cách lưu trữ, tái cấu trúc nội bộ và kiểm thử các thành phần độc lập dễ hơn.

### 4.3. Tập trung logic duyệt

Quy tắc tìm phần tử tiếp theo nằm trong iterator. Nếu cấu trúc là cây hoặc đồ thị, iterator có thể đóng gói thuật toán duyệt theo chiều sâu hay chiều rộng; phía gọi vẫn chỉ tiêu thụ lần lượt các phần tử. Nhiều cách duyệt khác nhau cũng có thể được cung cấp bằng các iterator riêng.

### 4.4. Hỗ trợ nhiều lượt duyệt độc lập

Mỗi lần gọi `iterator()` có thể tạo một con trỏ riêng. Một đoạn mã có thể duyệt từ đầu đến cuối trong khi một đoạn khác thực hiện lượt duyệt riêng, miễn là chính sách thay đổi dữ liệu của tập hợp cho phép điều đó.

## 5. Iterator không xóa bỏ mọi cam kết của API

Ẩn cấu trúc lưu trữ không có nghĩa là mã sử dụng không còn phụ thuộc vào bất kỳ đặc tính nào. API vẫn cần mô tả rõ những điều mà người gọi được phép dựa vào:

- **Thứ tự duyệt:** nếu người gọi cần thứ tự ổn định, lớp tập hợp phải cam kết thứ tự đó. Đổi từ một cấu trúc sang cấu trúc khác có thể làm thay đổi thứ tự nếu hợp đồng không quy định.
- **Độ phức tạp:** Iterator che giấu cách truy cập, nhưng không tự bảo đảm mọi thao tác có cùng chi phí. Nếu hiệu năng quan trọng, hãy ghi rõ chi phí duyệt và lấy phần tử.
- **Thay đổi trong lúc duyệt:** một số iterator của collection chuẩn Java có cơ chế fail-fast và có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc ngoài iterator. Đây là cơ chế phát hiện lỗi theo hướng best-effort, không phải bảo đảm đồng bộ luồng.
- **Khả năng xóa:** `Iterator.remove()` là thao tác tùy chọn; iterator không hỗ trợ có thể ném `UnsupportedOperationException`.
- **Truy cập ngẫu nhiên:** nếu thuật toán thực sự cần truy cập theo chỉ số hoặc đi lùi, `Iterable` đơn thuần có thể không đủ. Khi đó hãy chọn hợp đồng giàu chức năng hơn, chẳng hạn `List` hoặc `ListIterator`, và chấp nhận phụ thuộc vào các khả năng đó.

Vì vậy, mục tiêu là công khai đúng mức trừu tượng mà người gọi cần. Nếu API chỉ cần duyệt tuần tự, không nên buộc người gọi phụ thuộc vào kiểu lưu trữ cụ thể.

## 6. Khi nào nên áp dụng

Iterator đặc biệt hữu ích khi:

- Một đối tượng chứa nhiều phần tử nhưng muốn giữ cấu trúc lưu trữ ở trạng thái riêng tư.
- Có thể thay đổi cách lưu trữ trong tương lai mà không muốn sửa các thành phần tiêu thụ dữ liệu.
- Cần nhiều cách duyệt trên cùng dữ liệu, ví dụ duyệt xuôi, duyệt ngược, lọc hoặc duyệt theo cây.
- Muốn các hàm xử lý nhận `Iterable<T>` để làm việc với nhiều nguồn dữ liệu có cùng hợp đồng duyệt.

Không cần thêm một lớp iterator tùy chỉnh nếu collection chuẩn đã cung cấp chính xác hành vi cần thiết. Cũng không nên ép mọi thao tác thành duyệt tuần tự khi bài toán thực sự cần tìm kiếm theo chỉ số, cập nhật theo khóa hoặc truy cập ngẫu nhiên.

## 7. Kiểm tra hợp đồng và các trường hợp biên

Khi triển khai hoặc sử dụng iterator, nên kiểm tra tối thiểu các tình huống sau:

| Trường hợp | Điều cần xác minh |
|---|---|
| Tập hợp rỗng | `hasNext()` trả về `false` ngay từ đầu |
| Có một phần tử | `next()` trả đúng phần tử; lần gọi tiếp theo báo hết phần tử |
| Có nhiều phần tử | Mỗi phần tử được trả đúng một lần và đúng thứ tự đã cam kết |
| Gọi `next()` sau khi hết | Ném `NoSuchElementException` theo hợp đồng `Iterator` |
| Gọi `iterator()` nhiều lần | Mỗi iterator bắt đầu một lượt duyệt độc lập |
| Thay đổi tập hợp trong lúc duyệt | Hành vi tuân theo chính sách đã công bố; không giả định iterator luôn an toàn cho nhiều luồng |
| Thay đổi cấu trúc lưu trữ | Mã sử dụng chỉ dựa vào hợp đồng công khai vẫn hoạt động |

Một phép kiểm tra thiết kế hữu ích là thử thay phần lưu trữ bên trong bằng một cấu trúc khác, rồi chạy lại cùng mã sử dụng. Nếu phải sửa mã gọi chỉ vì cách lưu trữ đã đổi, hãy xem lại API có đang để lộ chi tiết triển khai hay không.

## Kết luận

Iterator đóng gói trạng thái và thuật toán duyệt phía sau một giao diện nhỏ. Tập hợp giữ quyền kiểm soát cách lưu trữ; mã sử dụng chỉ nhận các phần tử theo thứ tự được công bố. Ranh giới này làm giảm phụ thuộc, giúp thay đổi phần triển khai dễ hơn và cho phép nhiều lượt duyệt độc lập, đồng thời vẫn yêu cầu API mô tả rõ thứ tự, hiệu năng và chính sách thay đổi dữ liệu.
