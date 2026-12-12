# Kiểm thử phát hiện thay đổi mà không giả định mọi iterator có cùng thời điểm ném lỗi

Iterator **fail-fast** được thiết kế để phát hiện một số sửa đổi cấu trúc xảy ra ngoài chính Iterator trong khi lượt duyệt đang diễn ra. Khi phát hiện, Iterator có thể ném **ConcurrentModificationException**. Tuy nhiên, hợp đồng của Java mô tả fail-fast là cơ chế phát hiện lỗi theo best-effort: chương trình không được dựa vào ngoại lệ này để bảo đảm tính đúng đắn, đồng bộ luồng hoặc dự đoán rằng mọi loại Iterator sẽ ném lỗi tại cùng một lời gọi.

Vì vậy, kiểm thử cần gắn với chính sách của collection cụ thể. Với một ArrayList, có thể viết kiểm thử xác nhận một sửa đổi cấu trúc bên ngoài được phát hiện ở thao tác next() trong triển khai Java thông dụng. Với collection snapshot hoặc weakly consistent, hành vi đúng có thể là tiếp tục duyệt mà không ném ConcurrentModificationException. Không nên viết một kiểm thử chung áp đặt cùng thời điểm ném lỗi cho mọi Iterator.

## Fail-fast phát hiện điều gì?

Nhiều collection fail-fast dùng một bộ đếm sửa đổi cấu trúc, thường được đặt tên **modCount**. Khi tạo Iterator, Iterator lưu giá trị hiện tại vào một biến riêng, thường gọi là **expectedModCount**. Ở những thao tác được triển khai để kiểm tra, Iterator so sánh hai giá trị:

~~~text
Khi tạo Iterator:
expectedModCount = modCount

Khi collection thay đổi cấu trúc ngoài Iterator:
modCount tăng

Khi Iterator thực hiện một thao tác có kiểm tra:
expectedModCount != modCount
    -> có thể ném ConcurrentModificationException
~~~

Tên modCount và expectedModCount là chi tiết triển khai thường gặp, không phải thành phần công khai của giao diện Iterator. Ý tưởng chung là phát hiện collection đã thay đổi cấu trúc kể từ khi Iterator được tạo hoặc kể từ lần sửa đổi hợp lệ gần nhất do chính Iterator thực hiện.

Ví dụ, với ArrayList, các thao tác thêm hoặc xóa phần tử làm thay đổi cấu trúc. Thay thế giá trị tại một chỉ số hiện có bằng set(index, value) không làm thay đổi kích thước và không được xem là sửa đổi cấu trúc của ArrayList. Iterator vì thế có thể tiếp tục sau thao tác set; việc phần tử nào được đọc phụ thuộc vị trí cursor và thời điểm thay giá trị.

## Không phải mọi thay đổi đều là sửa đổi cấu trúc

Trước khi viết kiểm thử, cần phân loại thao tác:

| Thao tác | Ví dụ với ArrayList | Có thay đổi cấu trúc? |
| --- | --- | --- |
| Thêm phần tử | add(value), add(index, value) | Có |
| Xóa phần tử | remove(index), remove(value), clear() khi có phần tử | Có |
| Thay thế phần tử hiện có | set(index, value) | Không |
| Cập nhật trường của đối tượng đang nằm trong List | person.setActive(false) | Không làm thay đổi cấu trúc List |
| Gán lại biến vòng lặp | item = item.trim() | Không thay đổi List |

Khái niệm sửa đổi cấu trúc và cơ chế đếm sửa đổi phụ thuộc vào hợp đồng của từng collection. Không nên suy luận từ ArrayList rằng mọi collection đều xem cùng một thao tác là structural modification. Hãy kiểm tra tài liệu của lớp đang được dùng.

## Vì sao thời điểm ném ngoại lệ có thể khác nhau?

Giao diện Iterator quy định hành vi của hasNext(), next() và các thao tác khác, nhưng không quy định tất cả Iterator phải kiểm tra sửa đổi tại cùng một điểm. Một triển khai có thể kiểm tra ở next(), một triển khai khác có thể kiểm tra ở một thao tác khác, và Iterator không fail-fast có thể không ném ngoại lệ vì sửa đổi đồng thời.

Trong một số triển khai Java phổ biến của ArrayList, **hasNext()** chỉ so sánh cursor với size, còn **next()** kiểm tra modCount trước khi trả về phần tử. Vì vậy, sau một sửa đổi bên ngoài:

- Gọi hasNext() có thể chỉ trả về true hoặc false mà không phát hiện sửa đổi.
- Gọi next() có thể ném ConcurrentModificationException.
- Nếu điều kiện vòng lặp khiến hasNext() trả về false và vòng lặp kết thúc ngay, sẽ không có lời gọi next() tiếp theo để phát hiện sửa đổi.

Ví dụ minh họa trường hợp cuối với ArrayList:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B"));
Iterator<String> iterator = values.iterator();

iterator.next();       // cursor ở vị trí 1
values.remove("A");    // size còn 1, cursor vẫn là 1

if (iterator.hasNext()) {
    iterator.next();
}
// Với triển khai ArrayList phổ biến, hasNext() trả về false
// và không có lời gọi next() để phát hiện sửa đổi.
~~~

Đây là ví dụ về lý do fail-fast chỉ mang tính best-effort, không phải một kết quả để kiểm thử chung cho mọi JDK hoặc mọi Iterator. Không được viết kiểm thử yêu cầu hasNext() luôn ném ConcurrentModificationException sau mọi sửa đổi.

## Kiểm thử fail-fast theo collection cụ thể

Khi kiểm thử ArrayList, hãy tạo một tình huống xác định: có ít nhất một phần tử còn lại, tạo Iterator, sửa đổi cấu trúc trực tiếp qua List, rồi gọi next() — thao tác mà triển khai ArrayList thông dụng kiểm tra sửa đổi:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ArrayListFailFastTest {
    @Test
    void detectsExternalStructuralChangeAtNext() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        values.add("C"); // Sửa đổi cấu trúc ngoài Iterator.

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next);
    }
}
~~~

Kiểm thử này có chủ đích dùng **ArrayList** và gọi next() sau sửa đổi. Nó không khẳng định mọi Iterator phải ném ngoại lệ ở hasNext(), remove() hoặc cùng một thời điểm. Nếu thay ArrayList bằng một loại collection khác, hãy viết kiểm thử theo hợp đồng và thao tác phát hiện mà loại collection đó công bố.

Đừng tạo kiểm thử bằng cách chỉ gọi hasNext() rồi khẳng định ngoại lệ:

~~~java
// Không nên dùng làm một kiểm thử fail-fast tổng quát:
assertThrows(
    ConcurrentModificationException.class,
    iterator::hasNext);
~~~

Kiểm thử như vậy gắn với một giả định không được bảo đảm bởi giao diện Iterator. Với ArrayList phổ biến, hasNext() có thể không kiểm tra modCount.

## Kiểm thử thao tác sửa đổi hợp lệ qua chính Iterator

Fail-fast không có nghĩa Iterator cấm mọi thay đổi. Nếu Iterator hỗ trợ remove(), thao tác xóa qua chính Iterator là một phần của hợp đồng. Triển khai có thể cập nhật expectedModCount để tiếp tục duyệt:

~~~java
@Test
void iteratorRemoveKeepsTraversalValid() {
    List<String> values = new ArrayList<>(
        Arrays.asList("A", "B", "C"));
    Iterator<String> iterator = values.iterator();

    assertEquals("A", iterator.next());
    iterator.remove();

    assertEquals("B", iterator.next());
    assertEquals(Arrays.asList("B", "C"), values);
}
~~~

Kiểm thử này xác nhận Iterator có thể xóa phần tử vừa trả về và tiếp tục từ phần tử kế tiếp. Nếu Iterator không hỗ trợ remove(), hợp đồng yêu cầu UnsupportedOperationException; không nên dùng cùng kỳ vọng cho mọi collection.

Một kiểm thử riêng có thể xác nhận thay thế giá trị hiện có trên ArrayList không bị xem là sửa đổi cấu trúc:

~~~java
@Test
void replacingExistingArrayListElementIsNotStructuralChange() {
    List<String> values = new ArrayList<>(
        Arrays.asList("A", "B"));
    Iterator<String> iterator = values.iterator();

    assertEquals("A", iterator.next());
    values.set(1, "B2");

    assertEquals("B2", iterator.next());
}
~~~

Đây là kiểm thử cho hành vi cụ thể của ArrayList: set(index, value) thay giá trị mà không thay đổi kích thước hoặc cấu trúc. Không dùng ví dụ này để kết luận mọi collection có cùng chính sách với thao tác thay thế.

## Phân biệt fail-fast, snapshot và weakly consistent

Các loại Iterator có thể có chính sách khác nhau khi collection thay đổi:

| Chính sách | Ví dụ | Kết quả mong đợi khi collection thay đổi |
| --- | --- | --- |
| Fail-fast | ArrayList, HashSet và nhiều collection thông thường | Có thể phát hiện sửa đổi cấu trúc ngoài Iterator và ném ConcurrentModificationException ở một thao tác kiểm tra; việc phát hiện là best-effort. |
| Snapshot | CopyOnWriteArrayList | Iterator đọc ảnh chụp tại thời điểm tạo; thay đổi sau đó không xuất hiện trong lượt duyệt hiện tại và Iterator không hỗ trợ remove(). |
| Weakly consistent | ConcurrentHashMap | Iterator có thể phản ánh một phần thay đổi diễn ra trong khi duyệt, không phải snapshot nhất quán tại một thời điểm; không ném ConcurrentModificationException chỉ vì cập nhật đồng thời. |

Ví dụ snapshot:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> values =
    new CopyOnWriteArrayList<>(Arrays.asList("A", "B"));
Iterator<String> iterator = values.iterator();

values.add("C");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// Lượt duyệt này in A và B; không thấy C.
~~~

Kiểm thử snapshot có thể xác minh đúng tập phần tử mà Iterator đã chụp, thay vì chờ ConcurrentModificationException:

~~~java
@Test
void copyOnWriteIteratorReadsSnapshot() {
    CopyOnWriteArrayList<String> values =
        new CopyOnWriteArrayList<>(Arrays.asList("A", "B"));
    Iterator<String> iterator = values.iterator();

    values.add("C");

    List<String> observed = new ArrayList<>();
    iterator.forEachRemaining(observed::add);

    assertEquals(Arrays.asList("A", "B"), observed);
}
~~~

Với ConcurrentHashMap, kiểm thử nên xác minh các thuộc tính được bảo đảm như Iterator không dùng fail-fast và các phần tử đã tồn tại không bị lặp trong kết quả theo cách vi phạm hợp đồng. Không nên khẳng định chính xác phần tử được thêm đồng thời có luôn xuất hiện hoặc luôn vắng mặt; weakly consistent không cung cấp snapshot cố định để kiểm thử một thứ tự quan sát cụ thể.

## Không dùng kiểm thử đa luồng để đoán thời điểm fail-fast

Một kiểm thử khởi chạy hai luồng — một luồng duyệt, một luồng thêm hoặc xóa — thường phụ thuộc vào lịch chạy của hệ điều hành. Ngoại lệ có thể xảy ra trước, trong hoặc sau một thao tác, hoặc không xuất hiện nếu không có điểm kiểm tra phù hợp. Dùng sleep() để “đợi” hai luồng gặp nhau không làm kiểm thử đáng tin cậy hơn.

Để kiểm thử chính sách fail-fast của collection thông thường, một luồng là đủ: tạo Iterator, thực hiện sửa đổi cấu trúc bên ngoài theo trình tự xác định, rồi gọi thao tác mà triển khai cụ thể dùng để kiểm tra. Nếu mục tiêu là kiểm tra an toàn khi nhiều luồng truy cập, cần kiểm thử đồng bộ và tính nhất quán của cấu trúc dữ liệu bằng các cơ chế riêng; ConcurrentModificationException không phải tiêu chí an toàn luồng.

## Các lỗi thường gặp khi viết kiểm thử

| Giả định sai | Vì sao không đúng | Cách kiểm thử tốt hơn |
| --- | --- | --- |
| Mọi Iterator đều phải fail-fast | Snapshot và weakly consistent Iterator có chính sách khác. | Chọn kỳ vọng theo collection cụ thể. |
| hasNext() luôn phát hiện sửa đổi | Một số triển khai không kiểm tra modCount trong hasNext(). | Gọi thao tác kiểm tra đã biết của implementation, ví dụ next() của ArrayList thông dụng. |
| Mọi sửa đổi đều là structural modification | Thay giá trị hiện có hoặc trạng thái đối tượng có thể không đổi cấu trúc. | Phân loại thao tác theo hợp đồng collection. |
| ConcurrentModificationException chắc chắn xảy ra | Fail-fast chỉ best-effort. | Dùng kiểm thử tuần tự có mục tiêu và không dựa vào ngoại lệ làm bảo đảm đúng đắn. |
| Ngoại lệ chứng minh collection thread-safe | Ngoại lệ chỉ báo phát hiện sửa đổi, không đồng bộ dữ liệu. | Kiểm thử đồng bộ và tính nhất quán riêng. |
| Không có ngoại lệ nghĩa là sửa đổi hợp lệ | Iterator có thể không phát hiện thay đổi ở đường đi đó. | Không sửa cấu trúc ngoài Iterator; dùng API sửa đổi hợp lệ. |

## Checklist thiết kế kiểm thử

- Xác định chính xác loại collection và loại Iterator đang kiểm thử.
- Phân biệt structural modification với thay thế giá trị hoặc cập nhật trạng thái phần tử.
- Đọc hợp đồng của collection để biết Iterator fail-fast, snapshot hay weakly consistent.
- Với fail-fast, tạo tình huống tuần tự, xác định và gọi thao tác được implementation kiểm tra.
- Không giả định hasNext() luôn ném ConcurrentModificationException.
- Kiểm thử riêng đường sửa đổi hợp lệ qua Iterator.remove() hoặc ListIterator khi được hỗ trợ.
- Không kiểm thử timing của fail-fast bằng sleep() hoặc lịch chạy ngẫu nhiên của nhiều luồng.
- Không dùng ConcurrentModificationException làm cơ chế đồng bộ hoặc bảo đảm an toàn dữ liệu.

Một kiểm thử tốt xác nhận chính sách mà collection công bố và hành vi mà Client được phép dựa vào. Nó không ép mọi Iterator hoạt động giống nhau ở cùng một lời gọi. Giữ ranh giới đó giúp kiểm thử bền vững hơn khi đổi loại collection, thay đổi implementation hoặc chạy trên phiên bản Java khác.
