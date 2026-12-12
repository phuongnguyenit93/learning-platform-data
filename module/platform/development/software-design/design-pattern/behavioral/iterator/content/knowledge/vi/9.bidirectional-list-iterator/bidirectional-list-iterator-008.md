# remove(): xóa phần tử vừa được next() hoặc previous() trả về

ListIterator<E> cho phép duyệt danh sách theo cả hai chiều và chỉnh sửa danh sách tại vị trí đang duyệt. Một thao tác quan trọng là remove(): nó xóa phần tử được trả về gần nhất bởi next() hoặc previous(). Phần tử bị xóa được xác định bởi lịch sử di chuyển của iterator, không phải đơn giản là phần tử đang đứng cạnh cursor.

Quy tắc này hữu ích khi lọc danh sách, loại bỏ mục đã xử lý hoặc xóa phần tử khi đang duyệt ngược. Nếu gọi list.remove(index) trực tiếp trong lúc iterator hoạt động, cấu trúc danh sách có thể thay đổi ngoài iterator và làm mất hiệu lực lượt duyệt. Dùng iterator.remove() giúp iterator tự cập nhật trạng thái con trỏ theo hợp đồng.

## Cursor nằm giữa hai phần tử

ListIterator duy trì một vị trí gọi là cursor, nằm giữa hai phần tử liền kề. Phần tử mà next() sẽ trả về nằm bên phải cursor; phần tử mà previous() sẽ trả về nằm bên trái cursor.

Với danh sách [A, B, C, D], cursor ở vị trí 2 có nghĩa là:

~~~text
[A, B | C, D]
       ^
     cursor
~~~

Tại vị trí này:

- next() trả về C rồi dịch cursor sang phải, đến vị trí 3.
- previous() trả về B rồi dịch cursor sang trái, đến vị trí 1.
- nextIndex() trả về chỉ số mà next() sẽ trả về; ở vị trí 2, kết quả là 2.
- previousIndex() trả về chỉ số mà previous() sẽ trả về; ở vị trí 2, kết quả là 1.

Cursor không phải là một phần tử. Nó là ranh giới giữa phần đã duyệt và phần chưa duyệt. Cách hiểu này giải thích vì sao sau khi xóa phần tử vừa trả về, cursor cần giữ đúng vị trí logic trong danh sách mới.

## Hợp đồng của remove()

Theo hợp đồng ListIterator, remove() xóa phần tử được trả về gần nhất bởi next() hoặc previous(). Mỗi lần di chuyển thành công chỉ cho phép một lần remove() tương ứng. Nếu chưa gọi next()/previous(), hoặc phần tử vừa trả về đã bị xóa, hoặc add() đã được gọi sau lần di chuyển đó, remove() phải ném IllegalStateException.

Có thể ghi nhớ các quy tắc:

- next() hoặc previous() thành công xác định phần tử có thể bị xóa.
- remove() xóa đúng phần tử đó khỏi danh sách.
- Sau remove(), trạng thái phần tử vừa trả về được xóa; phải di chuyển tiếp bằng next() hoặc previous() trước khi remove() lần nữa.
- add() cũng làm mất quyền remove() đối với phần tử được trả về trước đó.
- Nếu implementation không hỗ trợ xóa, remove() có thể ném UnsupportedOperationException.

remove() không nhận chỉ số hay giá trị làm tham số. Iterator đã biết node/phần tử cần xóa nhờ trạng thái của lần di chuyển gần nhất.

## Xóa sau next(): cursor giữ vị trí trước phần tử kế tiếp

Giả sử danh sách là [A, B, C, D] và cursor đang ở vị trí 2, ngay trước C:

1. next() trả C. Cursor dịch sang vị trí 3, ngay trước D.
2. remove() xóa C khỏi danh sách.
3. Danh sách trở thành [A, B, D]. Cursor nằm ở vị trí 2, ngay trước D.

Trước khi xóa, nextIndex() là 3. Sau khi xóa phần tử nằm bên trái cursor, chỉ số cursor giảm còn 2. Lần next() tiếp theo trả D; iterator không bỏ qua D và cũng không trả lại C.

| Thời điểm | Danh sách | Thao tác / kết quả | nextIndex() |
|---|---|---|---:|
| Ban đầu | [A, B, C, D] | Cursor trước C | 2 |
| Sau next() | [A, B, C, D] | Trả C; cursor trước D | 3 |
| Sau remove() | [A, B, D] | Xóa C; cursor vẫn trước D | 2 |
| Sau next() tiếp theo | [A, B, D] | Trả D | 3 |

Ví dụ với ArrayList:

~~~java
List<String> names =
    new ArrayList<>(Arrays.asList("A", "B", "C", "D"));

ListIterator<String> iterator = names.listIterator(2);

String current = iterator.next(); // "C"
iterator.remove();

System.out.println(names);            // [A, B, D]
System.out.println(iterator.next());  // "D"
~~~

Điểm quan trọng là remove() xóa C, phần tử vừa được next() trả về, chứ không xóa D là phần tử kế tiếp.

## Xóa sau previous(): cursor ở trước phần tử vừa trả về

Vẫn dùng danh sách [A, B, C, D], cursor bắt đầu ở vị trí 2, ngay trước C:

1. previous() trả B. Cursor dịch sang trái đến vị trí 1, ngay trước B.
2. remove() xóa B.
3. Danh sách trở thành [A, C, D]. Cursor vẫn ở vị trí 1, ngay trước C.

Trong trường hợp này, nextIndex() trước và sau remove() đều bằng 1. Phần tử bị xóa nằm bên phải cursor sau khi previous() trả về, nên xóa nó không làm thay đổi chỉ số cursor.

| Thời điểm | Danh sách | Thao tác / kết quả | nextIndex() |
|---|---|---|---:|
| Ban đầu | [A, B, C, D] | Cursor trước C | 2 |
| Sau previous() | [A, B, C, D] | Trả B; cursor trước B | 1 |
| Sau remove() | [A, C, D] | Xóa B; cursor vẫn trước C | 1 |
| Sau next() | [A, C, D] | Trả C | 2 |

Ví dụ:

~~~java
List<String> names =
    new ArrayList<>(Arrays.asList("A", "B", "C", "D"));

ListIterator<String> iterator = names.listIterator(2);

String current = iterator.previous(); // "B"
iterator.remove();

System.out.println(names);            // [A, C, D]
System.out.println(iterator.next());  // "C"
~~~

Hai trường hợp có cùng một hợp đồng: xóa phần tử được trả về gần nhất. Khác biệt nằm ở hướng di chuyển đã đưa cursor đến vị trí hiện tại. Khi tự cài đặt ListIterator, phải điều chỉnh chỉ số hoặc tham chiếu con trỏ theo hướng đó.

## Xóa nhiều phần tử khi duyệt xuôi

Một ứng dụng thường cần loại bỏ mọi mục thỏa điều kiện. Ví dụ, xóa các công việc đã hoàn tất:

~~~java
List<String> tasks = new ArrayList<>(Arrays.asList(
    "pending: prepare report",
    "done: send invoice",
    "done: archive request",
    "pending: review design"
));

ListIterator<String> iterator = tasks.listIterator();

while (iterator.hasNext()) {
    String task = iterator.next();
    if (task.startsWith("done:")) {
        iterator.remove();
    }
}

System.out.println(tasks);
// [pending: prepare report, pending: review design]
~~~

Vòng lặp gọi next() để lấy phần tử hiện tại. Nếu phần tử cần xóa, iterator.remove() xóa chính phần tử vừa lấy và giữ cursor ở vị trí phù hợp để vòng lặp tiếp tục. Không cần tự giảm chỉ số hoặc gọi tasks.remove(task).

Nếu gọi tasks.remove(task) trực tiếp trong vòng lặp, iterator của ArrayList thường phát hiện thay đổi cấu trúc ngoài nó và ném ConcurrentModificationException ở lần thao tác tiếp theo. Dùng iterator.remove() là cách được thiết kế cho thao tác này.

## Xóa nhiều phần tử khi duyệt ngược

ListIterator cũng có thể bắt đầu từ cuối danh sách và đi về đầu bằng previous(). Cách này hữu ích khi muốn xử lý theo thứ tự ngược hoặc xóa các phần tử ở cuối trước:

~~~java
List<String> files = new ArrayList<>(Arrays.asList(
    "report.tmp",
    "summary.txt",
    "cache.tmp",
    "readme.md"
));

ListIterator<String> iterator = files.listIterator(files.size());

while (iterator.hasPrevious()) {
    String file = iterator.previous();
    if (file.endsWith(".tmp")) {
        iterator.remove();
    }
}

System.out.println(files);
// [summary.txt, readme.md]
~~~

Mỗi lần previous() trả về một phần tử ở bên trái cursor. remove() xóa phần tử vừa trả về và cursor vẫn nằm tại khe trước phần tử kế tiếp trong hướng duyệt ngược. Vì vậy, lần previous() tiếp theo tiếp tục với phần tử đứng trước phần tử đã xóa.

## Những thao tác làm mất quyền remove()

remove() không thể được gọi tùy ý. ListIterator theo dõi phần tử được trả về gần nhất và trạng thái của các thao tác đã thực hiện kể từ lần di chuyển đó.

| Chuỗi thao tác | Kết quả của remove() |
|---|---|
| Tạo iterator; gọi remove() | IllegalStateException |
| next(); remove() | Xóa phần tử do next() trả về |
| previous(); remove() | Xóa phần tử do previous() trả về |
| next(); remove(); remove() | Lần remove() thứ hai ném IllegalStateException |
| next(); add(x); remove() | IllegalStateException vì add() đã hủy trạng thái phần tử vừa trả về |
| next(); set(x); remove() | Xóa phần tử vừa trả về, hiện mang giá trị x |

set() thay giá trị của phần tử vừa trả về nhưng không thay đổi cấu trúc danh sách. Vì thế, nó không làm mất khả năng remove() đối với phần tử đó. Ngược lại, add() chèn phần tử tại cursor và làm mất trạng thái lastReturned; remove() ngay sau add() là không hợp lệ.

Ví dụ:

~~~java
List<String> values =
    new ArrayList<>(Arrays.asList("old", "keep"));
ListIterator<String> iterator = values.listIterator();

iterator.next();       // "old"
iterator.set("new");   // Thay giá trị phần tử vừa trả về
iterator.remove();    // Xóa phần tử "new"

System.out.println(values); // [keep]
~~~

Sau khi remove() thành công, phải gọi next() hoặc previous() thành công trước khi gọi remove() lần nữa. Gọi hasNext(), hasPrevious(), nextIndex() hoặc previousIndex() không tạo quyền xóa mới vì chúng không trả về phần tử.

## Phân biệt IllegalStateException và ConcurrentModificationException

Hai ngoại lệ này biểu thị hai vấn đề khác nhau:

- **IllegalStateException** xuất hiện khi gọi remove() mà chưa có phần tử hợp lệ được next()/previous() trả về, hoặc trạng thái đó đã bị hủy bởi remove()/add() trước đó.
- **ConcurrentModificationException** có thể xuất hiện khi danh sách bị thay đổi cấu trúc trực tiếp bên ngoài iterator trong lúc iterator đang hoạt động, với các implementation fail-fast như ArrayList.
- **UnsupportedOperationException** có thể xuất hiện nếu danh sách hoặc iterator không hỗ trợ thao tác xóa.

Fail-fast chỉ là cơ chế phát hiện lỗi theo kiểu best-effort; nó không phải bảo đảm đồng bộ giữa nhiều luồng. Nếu nhiều luồng cùng sửa danh sách, cần dùng cơ chế đồng bộ hoặc cấu trúc dữ liệu có chính sách truy cập đồng thời phù hợp.

## Kiểm thử hợp đồng remove() bằng JUnit 5

Các kiểm thử nên bao phủ cả hai hướng di chuyển, trạng thái không hợp lệ và ảnh hưởng của add()/set():

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorRemoveTest {
    @Test
    void removeXoaPhanTuVuaDuocNextTraVe() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals("C", iterator.next());
        assertEquals(3, iterator.nextIndex());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B", "D"), values);
        assertEquals(2, iterator.nextIndex());
        assertEquals("D", iterator.next());
    }

    @Test
    void removeXoaPhanTuVuaDuocPreviousTraVe() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
        ListIterator<String> iterator = values.listIterator(2);

        assertEquals("B", iterator.previous());
        assertEquals(1, iterator.nextIndex());
        iterator.remove();

        assertEquals(Arrays.asList("A", "C", "D"), values);
        assertEquals(1, iterator.nextIndex());
        assertEquals("C", iterator.next());
    }

    @Test
    void removeTruocKhiDiChuyenNemIllegalStateException() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("A", "B"), values);
    }

    @Test
    void khongTheRemoveHaiLanSauMotLanDiChuyen() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("B"), values);
    }

    @Test
    void addLamMatQuyenRemovePhanTuTruocDo() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.add("X");

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("A", "X", "B"), values);
    }

    @Test
    void setVanChoPhepRemovePhanTuVuaDuocTraVe() {
        List<String> values =
            new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.set("A*");
        iterator.remove();

        assertEquals(Arrays.asList("B"), values);
    }
}
~~~

Hai kiểm thử đầu là trọng tâm: một kiểm thử xóa sau next(), kiểm thử còn lại xóa sau previous(). Chúng xác nhận iterator loại bỏ đúng phần tử vừa trả về và duy trì nextIndex() ở vị trí logic phù hợp. Các kiểm thử khác xác nhận remove() chỉ hợp lệ khi có lần di chuyển thành công gần nhất, add() hủy quyền xóa cũ và set() vẫn tác động lên phần tử vừa trả về.

## Nguyên tắc áp dụng

- Dùng ListIterator.remove() để xóa phần tử vừa được next() hoặc previous() trả về.
- Hiểu cursor là khe giữa hai phần tử; sau khi xóa, iterator giữ khe ở vị trí logic tương ứng trong danh sách mới.
- Sau next() rồi remove(), nextIndex() giảm một; sau previous() rồi remove(), nextIndex() giữ nguyên.
- Không gọi remove() trước khi di chuyển hoặc gọi lặp lại mà chưa next()/previous() mới.
- add() làm mất trạng thái phần tử vừa trả về; set() thay giá trị phần tử đó mà vẫn giữ khả năng remove().
- Không sửa cấu trúc danh sách trực tiếp qua list.remove() trong lúc iterator đang hoạt động.

Khi dùng đúng hợp đồng này, ListIterator có thể xóa an toàn phần tử vừa trả về theo cả hai hướng. Người gọi tập trung vào điều kiện nghiệp vụ, còn iterator chịu trách nhiệm cập nhật cursor và trạng thái duyệt sau khi danh sách thay đổi.
