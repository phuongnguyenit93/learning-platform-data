# Client: sử dụng giao thức chung thay cho chi tiết lưu trữ

Trong mẫu thiết kế Iterator, **Client** là phần mã cần đọc lần lượt các phần tử của một tập hợp. Client chỉ cần biết cách yêu cầu phần tử kế tiếp và cách nhận biết khi nào đã duyệt hết. Nó không cần biết dữ liệu đang được lưu trong mảng, danh sách liên kết, cây hay một cấu trúc riêng của ứng dụng.

Để đạt được điều đó, Client làm việc với một giao thức chung: đối tượng tập hợp cung cấp một Iterator, còn Iterator cung cấp các thao tác duyệt. Trong Java, hai giao diện thường gặp cho giao thức này là **Iterable<T>** và **Iterator<T>**. Khi Client chỉ phụ thuộc vào các giao diện đó, cách tổ chức dữ liệu bên trong có thể thay đổi mà phần mã sử dụng vẫn giữ nguyên.

## Vì sao Client không nên phụ thuộc vào cấu trúc lưu trữ?

Giả sử ứng dụng có một danh sách bài hát. Nếu Client lấy trực tiếp mảng nội bộ rồi tự quản lý chỉ số, nó đang phụ thuộc vào cách Playlist lưu dữ liệu:

~~~java
String[] tracks = playlist.getTracks();
for (int i = 0; i < tracks.length; i++) {
    System.out.println(tracks[i]);
}
~~~

Đoạn mã này chỉ hoạt động với một API để lộ mảng. Nếu Playlist chuyển sang danh sách liên kết, cây hoặc cấu trúc có cách truy cập khác, Client phải thay đổi theo. Nhiều Client cùng làm như vậy sẽ khiến chi tiết lưu trữ lan ra khắp ứng dụng.

Ngay cả khi Client không lấy mảng trực tiếp, việc yêu cầu một API đặc thù như **get(index)** cũng có thể áp đặt cách truy cập theo chỉ số. Cách đó không phù hợp với mọi cấu trúc dữ liệu và có thể gây chi phí lớn với danh sách liên kết.

Hãy xác định đúng nhu cầu của Client: nếu nó chỉ cần đọc các phần tử theo thứ tự, hãy cung cấp khả năng duyệt tuần tự. Client không cần biết cách phần tử được tìm thấy hoặc phần tử kế tiếp được tính toán như thế nào.

## Các vai trò phối hợp

| Vai trò | Trách nhiệm | Biểu hiện thường gặp trong Java |
| --- | --- | --- |
| Client | Yêu cầu một lượt duyệt và xử lý từng phần tử nhận được. | Phương thức nhận **Iterable<T>** hoặc dùng **Iterator<T>**. |
| Aggregate | Định nghĩa cách Client yêu cầu một Iterator. | Giao diện **Iterable<T>** với phương thức **iterator()**. |
| ConcreteAggregate | Cung cấp dữ liệu và tạo Iterator phù hợp với cấu trúc của nó. | Một lớp tự cài đặt **Iterable<T>**, hoặc một collection có sẵn. |
| Iterator | Định nghĩa giao thức để kiểm tra và lấy phần tử kế tiếp. | Giao diện **Iterator<T>**. |
| ConcreteIterator | Giữ trạng thái của một lượt duyệt và thực hiện thuật toán duyệt cụ thể. | Đối tượng do **iterator()** trả về. |

Các vai trò này là trách nhiệm trong thiết kế, không bắt buộc dự án phải có các lớp mang đúng tên Aggregate hay ConcreteIterator. Một lớp collection có sẵn của Java có thể đảm nhiệm vai trò ConcreteAggregate; đối tượng iterator mà nó trả về đảm nhiệm vai trò ConcreteIterator.

**Iterable<T>** đóng vai trò giao thức phía tập hợp. Nó cho Client biết rằng có thể yêu cầu một Iterator. **Iterator<T>** đóng vai trò giao thức phía bộ duyệt. Nó cho Client biết cách kiểm tra và lấy phần tử tiếp theo. Hai giao diện tách biệt trách nhiệm tạo lượt duyệt khỏi trách nhiệm thực hiện lượt duyệt.

## Client sử dụng giao thức như thế nào?

Một lượt duyệt tường minh thường có bốn bước:

1. Client gọi **iterator()** trên đối tượng Iterable để lấy một Iterator.
2. Client gọi **hasNext()** để hỏi còn phần tử nào chưa được duyệt hay không.
3. Nếu còn, Client gọi **next()** để lấy phần tử tiếp theo. Lệnh gọi này tiến trạng thái của Iterator.
4. Client xử lý giá trị vừa nhận rồi lặp lại cho đến khi **hasNext()** trả về **false**.

**hasNext()** chỉ kiểm tra khả năng tiếp tục; nó không lấy hoặc tiêu thụ phần tử. **next()** mới là thao tác lấy phần tử và dịch chuyển con trỏ duyệt. Theo hợp đồng của Java, gọi **next()** khi không còn phần tử phải ném **NoSuchElementException**.

Ví dụ, một Client có thể nhận bất kỳ nguồn dữ liệu nào triển khai Iterable:

~~~java
static void printAll(Iterable<String> source) {
    Iterator<String> iterator = source.iterator();
    while (iterator.hasNext()) {
        String item = iterator.next();
        System.out.println(item);
    }
}
~~~

Tham số có kiểu **Iterable<String>** thể hiện chính xác điều Client cần: một nguồn các chuỗi có thể được duyệt. Client không cần biết nguồn đó là Playlist, ArrayList hay một kiểu collection khác. Vòng lặp for-each của Java cũng dựa trên cơ chế này:

~~~java
static void printAll(Iterable<String> source) {
    for (String item : source) {
        System.out.println(item);
    }
}
~~~

Hai cách viết đều sử dụng giao thức Iterable/Iterator. Cách viết tường minh hữu ích khi cần điều khiển Iterator trực tiếp; for-each thường gọn hơn khi chỉ cần duyệt từ đầu đến cuối.

## Ví dụ Java: Playlist ẩn mảng nội bộ

Lớp Playlist dưới đây lưu bài hát trong một mảng riêng. Mảng và chỉ số lưu trữ đều là chi tiết nội bộ. Lớp chỉ công khai khả năng thêm bài hát và tạo Iterator. Client nhận Iterable nên không phụ thuộc vào mảng.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class Playlist implements Iterable<String> {
    private String[] tracks;
    private int size;
    private int modCount;

    Playlist(String... initialTracks) {
        Objects.requireNonNull(initialTracks, "initialTracks");
        tracks = Arrays.copyOf(initialTracks, initialTracks.length);
        for (String track : tracks) {
            Objects.requireNonNull(track, "track");
        }
        size = tracks.length;
    }

    void add(String track) {
        Objects.requireNonNull(track, "track");
        if (size == tracks.length) {
            int newCapacity = Math.max(4, tracks.length * 2);
            tracks = Arrays.copyOf(tracks, newCapacity);
        }
        tracks[size++] = track;
        modCount++;
    }

    @Override
    public Iterator<String> iterator() {
        return new Iterator<String>() {
            private int cursor;
            private final int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException(
                        "Playlist changed during iteration");
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < size;
            }

            @Override
            public String next() {
                checkForComodification();
                if (cursor >= size) {
                    throw new NoSuchElementException();
                }
                return tracks[cursor++];
            }
        };
    }
}

public final class PlaylistClient {
    static void printAll(Iterable<String> source) {
        Iterator<String> iterator = source.iterator();
        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }

    public static void main(String[] args) {
        Playlist roadTrip = new Playlist("First song", "Second song");
        printAll(roadTrip);

        List<String> favorites = Arrays.asList("Quiet song", "Final song");
        printAll(favorites);
    }
}
~~~

Có ba điểm đáng chú ý:

- Playlist triển khai Iterable và tạo một Iterator mới mỗi khi Client yêu cầu **iterator()**. Mỗi Iterator có biến **cursor** riêng, vì vậy hai lượt duyệt có thể bắt đầu độc lập.
- Client chỉ nhận Iterable. Cùng một phương thức **printAll** xử lý được Playlist và List mà không cần ép kiểu, kiểm tra kiểu cụ thể hoặc truy cập trường **tracks**.
- Thuật toán tìm phần tử kế tiếp nằm trong Iterator do Playlist tạo ra. Nếu cách lưu trữ thay đổi, Playlist có thể thay thuật toán bên trong mà không buộc Client viết lại vòng lặp.

Trong ví dụ, **modCount** được tăng khi Playlist thêm phần tử. Iterator lưu lại giá trị tại thời điểm được tạo và kiểm tra nó trong **hasNext()** lẫn **next()**. Đây là cơ chế phát hiện sửa đổi cấu trúc trong lúc duyệt, được trình bày chi tiết hơn ở phần sau. Nó không làm cho Playlist an toàn khi nhiều luồng cùng truy cập.

## Chọn mức trừu tượng phù hợp cho API của Client

Kiểu tham số nên phản ánh đúng thao tác Client cần thực hiện:

| Kiểu tham số | Khi nên dùng | Khả năng Client nhận được |
| --- | --- | --- |
| **Iterable<T>** | Client cần tự bắt đầu một lượt duyệt tuần tự. | Có thể gọi **iterator()** hoặc dùng for-each. Không có thao tác lấy kích thước hay truy cập theo chỉ số. |
| **Iterator<T>** | Một thành phần khác đã tạo lượt duyệt và Client chỉ cần tiêu thụ các phần tử còn lại. | Có thể gọi **hasNext()** và **next()** trên đúng trạng thái duyệt được truyền vào. |
| **Collection<T>** hoặc **List<T>** | Client thực sự cần thao tác rộng hơn như kiểm tra kích thước, thêm/xóa phần tử hoặc truy cập theo chỉ số. | Có thêm các thao tác mà Iterable không cung cấp. |
| **ListIterator<T>** | Client cần duyệt hai chiều hoặc cập nhật phần tử trong một List theo hợp đồng của ListIterator. | Có **hasPrevious()**, **previous()**, **add()**, **set()** và các thao tác liên quan. |

Không nên khai báo tham số là **List<T>** nếu Client chỉ cần duyệt. Kiểu cụ thể hơn khiến lời gọi bị giới hạn vào những nguồn dữ liệu triển khai List, dù thao tác thực tế không cần các khả năng của List. Ngược lại, cũng không nên dùng Iterable nếu Client thật sự cần thêm phần tử hoặc lấy phần tử theo chỉ số; khi đó hãy chọn giao diện thể hiện đúng nhu cầu.

Iterable cung cấp một điểm vào mặc định là **iterator()**. Với cấu trúc có nhiều thứ tự duyệt, chẳng hạn cây cần duyệt trước thứ tự hoặc sau thứ tự, API có thể cung cấp thêm các phương thức như **preOrderIterator()** và **postOrderIterator()**, mỗi phương thức trả về một Iterator. Client chọn thứ tự cần dùng qua giao thức công khai mà vẫn không phải truy cập các nút hoặc liên kết nội bộ của cây.

Một cách tổ chức khác là dùng adapter: một lớp bọc cấu trúc dữ liệu hiện có và triển khai Iterable. Adapter chuyển thao tác **iterator()** thành lượt duyệt phù hợp. Cách này hữu ích khi không thể hoặc không muốn sửa lớp lưu trữ gốc, nhưng Client vẫn cần một giao diện duyệt thống nhất.

## Khi cấu trúc hoặc dữ liệu thay đổi

Giả sử Playlist chuyển từ mảng sang danh sách liên kết. Client vẫn có thể gọi **printAll(playlist)** vì hợp đồng Iterable không đổi. Phần cần thay đổi là cách Playlist tạo Iterator: thay vì đọc **tracks[cursor]**, Iterator có thể giữ tham chiếu đến nút hiện tại và chuyển sang nút kế tiếp. Client không cần biết sự thay đổi đó.

Tuy nhiên, giữ nguyên giao thức không tự động bảo đảm mọi hành vi đều giống nhau. **Thứ tự duyệt là một phần hành vi mà Client quan sát được.** Nếu cấu trúc mới trả về phần tử theo thứ tự khác, kết quả xử lý của Client cũng có thể khác. Khi thay đổi cách lưu trữ, cần quyết định rõ thứ tự duyệt có phải được giữ ổn định hay không.

Hành vi khi tập hợp bị sửa trong lúc duyệt cũng phụ thuộc vào thiết kế của Iterator. Một số lựa chọn thường gặp:

- **Fail-fast:** Iterator phát hiện một số sửa đổi cấu trúc và ném **ConcurrentModificationException**. ArrayList sử dụng cơ chế phát hiện kiểu này, nhưng việc phát hiện chỉ mang tính best-effort. Nó giúp phát hiện lỗi sử dụng phổ biến, không phải cơ chế đồng bộ luồng.
- **Snapshot:** Iterator duyệt trên bản chụp dữ liệu tại thời điểm tạo. Thay đổi về sau không làm thay đổi các phần tử mà lượt duyệt đó nhìn thấy, nhưng việc tạo bản chụp có thể tốn bộ nhớ và thời gian.
- **Weakly consistent:** Một số collection đồng thời cho phép duyệt trong khi dữ liệu thay đổi. Iterator có thể phản ánh một phần thay đổi theo hợp đồng của collection, không nhất thiết là một ảnh chụp chính xác tại một thời điểm.
- **Có đồng bộ bên ngoài:** Ứng dụng khóa tập hợp trong suốt khoảng thời gian cần duyệt để ngăn sửa đổi không mong muốn. Cách này cần được thiết kế cẩn thận để tránh giữ khóa quá lâu hoặc gây deadlock.

Ví dụ Playlist ở trên chọn fail-fast cho thao tác **add**. Nếu Client tạo Iterator rồi thêm một bài hát trước khi duyệt xong, lần gọi **hasNext()** hoặc **next()** tiếp theo sẽ phát hiện **modCount** thay đổi và ném ngoại lệ. Cơ chế này minh họa một chính sách cụ thể; nó không phải yêu cầu bắt buộc của mọi Iterator.

Đặc biệt, **ConcurrentModificationException không có nghĩa là cấu trúc dữ liệu an toàn khi truy cập đồng thời**. Trong ví dụ, **modCount**, **size** và mảng không được bảo vệ bằng khóa hay cơ chế đồng bộ. Nhiều luồng cùng sửa hoặc đọc Playlist vẫn có thể tạo ra race condition. Nếu cần truy cập đồng thời, hãy chọn collection đồng thời, dùng snapshot hoặc thiết kế đồng bộ phù hợp với yêu cầu dữ liệu.

## Giới hạn của Iterator và vai trò của ListIterator

Iterator chuẩn của Java hỗ trợ duyệt một chiều. Phương thức **remove()** là thao tác tùy chọn; nếu Iterator không hỗ trợ xóa, lời gọi này ném **UnsupportedOperationException**. Client không nên giả định mọi Iterator đều cho phép sửa tập hợp.

Khi Client cần đi lùi và tiến trong một List, **ListIterator<T>** cung cấp giao thức phong phú hơn. Nó có thể kiểm tra phần tử trước đó bằng **hasPrevious()**, lấy phần tử trước bằng **previous()**, và hỗ trợ **add()** hoặc **set()** theo hợp đồng của ListIterator. Đổi lại, Client đang yêu cầu khả năng đặc thù của List thay vì chỉ yêu cầu duyệt tuần tự tổng quát.

Hãy chọn giao thức nhỏ nhất đáp ứng nhu cầu. Một Client chỉ in từng phần tử nên dùng Iterable. Một bộ xử lý nhận sẵn một luồng phần tử có thể nhận Iterator. Một trình biên tập danh sách cần đi lùi và thay thế phần tử có thể cần ListIterator.

## Các trường hợp biên cần kiểm tra

Khi triển khai hoặc sử dụng Iterator, hãy kiểm tra tối thiểu các tình huống sau:

| Trường hợp | Kết quả cần xác minh |
| --- | --- |
| Tập hợp rỗng | **hasNext()** trả về **false**; gọi **next()** ném **NoSuchElementException**. |
| Tập hợp có đúng một phần tử | Lấy được phần tử đó một lần; lần kiểm tra tiếp theo cho biết đã hết. |
| Đã lấy phần tử cuối | **hasNext()** trả về **false**; không trả lại phần tử cuối lần thứ hai. |
| Tạo hai Iterator từ cùng một Iterable | Mỗi Iterator có trạng thái riêng và có thể duyệt độc lập. |
| Tạo Iterator sau khi thêm phần tử | Lượt duyệt mới nhìn thấy dữ liệu theo chính sách của tập hợp. |
| Thêm phần tử sau khi Iterator được tạo | Xác minh đúng chính sách đã công bố; với Playlist ví dụ, thao tác tiếp theo ném **ConcurrentModificationException**. |
| Gọi **remove()** khi không hỗ trợ | Xác minh **UnsupportedOperationException** được ném theo hợp đồng. |
| Thay đổi cấu trúc lưu trữ | Client tiếp tục dùng cùng giao thức và thứ tự duyệt vẫn đáp ứng cam kết của API. |

Các kiểm tra này giúp phát hiện lỗi thường gặp: **hasNext()** vô tình làm mất phần tử, **next()** không báo hết dữ liệu, nhiều Iterator dùng chung một con trỏ, hoặc Client âm thầm dựa vào thứ tự và kiểu lưu trữ chưa được công bố.

## Tự kiểm tra thiết kế

Trước khi hoàn tất một API duyệt, hãy tự trả lời bốn câu hỏi:

1. Client chỉ cần duyệt tuần tự hay còn cần kích thước, truy cập theo chỉ số hoặc sửa dữ liệu?
2. Ai tạo Iterator và mỗi lượt duyệt có trạng thái độc lập hay không?
3. Thứ tự duyệt và hành vi khi dữ liệu thay đổi đã được xác định rõ chưa?
4. Nếu thay mảng bằng danh sách liên kết hoặc cấu trúc cây, phần mã Client có tiếp tục hoạt động qua cùng giao thức không?

Có thể luyện tập bằng cách giữ nguyên phương thức **printAll(Iterable<String>)**, thay phần lưu trữ của Playlist bằng một cấu trúc khác rồi cài đặt Iterator tương ứng. Nếu Client không cần thay đổi mà kết quả vẫn tuân thủ thứ tự và chính sách đã công bố, ranh giới giữa Client và chi tiết lưu trữ đã được đặt đúng.
