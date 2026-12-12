# Viết bài xử lý danh sách bằng ListIterator theo cả hai hướng

ListIterator cho phép duyệt một List theo chiều tiến và chiều lùi, đồng thời cung cấp các thao tác chèn, thay thế và xóa phần tử tại vị trí con trỏ. Khi xử lý danh sách theo cả hai hướng, điều quan trọng là hiểu con trỏ đang nằm giữa hai phần tử nào và phần tử nào được xem là phần tử vừa trả về bởi next() hoặc previous().

Bài học này xây dựng một quy trình xử lý danh sách thực tế: duyệt từ đầu đến cuối để chuẩn hóa và bổ sung dữ liệu, sau đó quay lại từ cuối về đầu để loại bỏ các mục không còn hợp lệ. Cách làm thể hiện lợi ích của Iterator: mã xử lý chỉ dùng hợp đồng duyệt, không cần biết List lưu phần tử bằng mảng hay cấu trúc khác.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích vị trí con trỏ của ListIterator và sự khác nhau giữa next() với previous().
- Bắt đầu lượt duyệt từ đầu hoặc cuối danh sách bằng listIterator().
- Kết hợp hasNext(), next(), hasPrevious() và previous() để xử lý cả hai hướng.
- Dùng set(), add() và remove() đúng trạng thái khi đang duyệt.
- Viết một thao tác xử lý danh sách theo hai lượt và kiểm thử kết quả cùng các trường hợp biên.

## 1. ListIterator và vị trí con trỏ

ListIterator là một Iterator chuyên dùng cho List. Ngoài các thao tác hasNext(), next(), remove() và forEachRemaining() kế thừa từ Iterator, nó còn cung cấp hasPrevious(), previous(), nextIndex(), previousIndex(), set() và add().

Hãy hình dung con trỏ nằm giữa hai phần tử. Nó không trỏ trực tiếp vào một phần tử cố định. next() lấy phần tử bên phải con trỏ rồi dịch con trỏ sang phải; previous() lấy phần tử bên trái con trỏ rồi dịch con trỏ sang trái.

Với danh sách [A, B, C], các trạng thái chính như sau:

| Vị trí con trỏ | nextIndex() | previousIndex() | next() sẽ trả về | previous() sẽ trả về |
|---|---:|---:|---|---|
| Trước A | 0 | -1 | A | Không có |
| Giữa A và B | 1 | 0 | B | A |
| Giữa B và C | 2 | 1 | C | B |
| Sau C | 3 | 2 | Không có | C |

nextIndex() là chỉ số mà lần next() tiếp theo sẽ trả về; previousIndex() là chỉ số mà lần previous() tiếp theo sẽ trả về. Khi con trỏ ở đầu, previousIndex() là -1. Khi con trỏ ở cuối, nextIndex() bằng kích thước danh sách.

### Bắt đầu từ đầu danh sách

Lời gọi listIterator() không có tham số tạo con trỏ ở vị trí đầu tiên:

~~~java
List<String> names =
        new ArrayList<>(Arrays.asList("An", "Bình", "Chi"));
ListIterator<String> cursor = names.listIterator();

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}
~~~

Sau vòng lặp, con trỏ ở cuối danh sách. hasNext() trả về false vì không còn phần tử ở bên phải con trỏ.

### Bắt đầu từ cuối danh sách

Truyền kích thước danh sách vào listIterator(int index) để đặt con trỏ ở cuối:

~~~java
ListIterator<String> cursor = names.listIterator(names.size());

while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
~~~

Vòng lặp in Chi, Bình, An. Chỉ số truyền vào phải nằm trong khoảng từ 0 đến size(), nếu không listIterator(index) ném IndexOutOfBoundsException.

## 2. Chuyển hướng giữa next() và previous()

Hai thao tác next() và previous() di chuyển cùng một con trỏ theo hai hướng ngược nhau. Nếu vừa gọi next() và nhận được B, con trỏ đã nằm ngay sau B. Gọi previous() ngay sau đó sẽ trả về chính B và đưa con trỏ trở lại vị trí trước B.

~~~java
List<String> names =
        new ArrayList<>(Arrays.asList("A", "B", "C"));
ListIterator<String> cursor = names.listIterator();

System.out.println(cursor.next());     // A
System.out.println(cursor.next());     // B
System.out.println(cursor.previous()); // B
System.out.println(cursor.next());     // B
System.out.println(cursor.next());     // C
~~~

Việc chuyển hướng không tạo ra một lượt duyệt mới và cũng không đặt lại con trỏ. Nó tiếp tục từ vị trí hiện tại. Vì vậy, nếu chương trình gọi next() rồi previous() liên tiếp, phần tử vừa lấy có thể được trả về lần thứ hai.

Khi không còn phần tử theo hướng đang duyệt, hasNext() hoặc hasPrevious() trả về false. Gọi next() khi hasNext() là false, hoặc gọi previous() khi hasPrevious() là false, sẽ ném NoSuchElementException. Vòng lặp nên kiểm tra đúng điều kiện trước khi lấy phần tử.

## 3. Xử lý theo chiều tiến: chuẩn hóa và chèn dữ liệu

Lượt duyệt tiến thường phù hợp với việc đọc từng mục theo thứ tự, loại bỏ mục không hợp lệ và chuẩn hóa giá trị. Có thể dùng set() để thay thế phần tử vừa được next() trả về.

Ví dụ, danh sách công việc có thể chứa khoảng trắng thừa hoặc mục trống:

~~~java
List<String> tasks = new ArrayList<>(Arrays.asList(
        "  urgent: fix bug  ",
        "   ",
        "normal: update docs",
        "obsolete: old task",
        "urgent: patch release"
));

ListIterator<String> cursor = tasks.listIterator();
while (cursor.hasNext()) {
    String raw = cursor.next();

    if (raw == null || raw.trim().isEmpty()) {
        cursor.remove();
        continue;
    }

    String task = raw.trim();
    cursor.set(task);

    if (task.startsWith("urgent:")) {
        cursor.add("[review]");
    }
}
~~~

Lượt duyệt trên thực hiện ba việc:

- Xóa mục null hoặc chỉ chứa khoảng trắng bằng remove().
- Chuẩn hóa mục hợp lệ bằng trim() và set().
- Chèn một nhãn [review] ngay sau mỗi mục bắt đầu bằng urgent:.

Sau khi add() chèn nhãn, con trỏ nằm ngay sau phần tử mới được thêm. Vì vậy, lần next() tiếp theo lấy mục gốc kế tiếp, không lặp lại nhãn vừa chèn. Đây là điểm cần nhớ để tránh vòng lặp xử lý lại chính phần tử vừa thêm.

add() chèn phần tử tại vị trí con trỏ. Nó không thay thế phần tử vừa trả về bởi next(). Nếu cần thay thế phần tử hiện tại, dùng set(); nếu cần xóa phần tử hiện tại, dùng remove().

## 4. Xử lý theo chiều lùi: rà soát và loại bỏ mục cũ

Sau lượt duyệt tiến ở trên, con trỏ đang ở cuối danh sách. Có thể tiếp tục dùng chính ListIterator đó để quay lại từ cuối về đầu. Ví dụ, loại bỏ các công việc đã lỗi thời:

~~~java
while (cursor.hasPrevious()) {
    String task = cursor.previous();

    if (task.startsWith("obsolete:")) {
        cursor.remove();
    }
}
~~~

previous() trả về phần tử bên trái con trỏ rồi dịch con trỏ sang trái. Khi remove() được gọi sau previous(), phần tử vừa trả về bị xóa khỏi danh sách. Vòng lặp tiếp tục từ vị trí con trỏ đã điều chỉnh, vì vậy không cần tự giảm chỉ số.

Nếu danh sách ban đầu là:

~~~java
[
  "  urgent: fix bug  ",
  "   ",
  "normal: update docs",
  "obsolete: old task",
  "urgent: patch release"
]
~~~

Sau cả hai lượt, kết quả là:

~~~java
[
  "urgent: fix bug",
  "[review]",
  "normal: update docs",
  "urgent: patch release",
  "[review]"
]
~~~

Lượt tiến xử lý từ đầu đến cuối; lượt lùi rà soát các phần tử còn lại từ cuối về đầu. Cả hai lượt dùng cùng một con trỏ, nên vị trí kết thúc của lượt trước chính là vị trí bắt đầu của lượt sau.

## 5. Chương trình tích hợp hoàn chỉnh

Đóng gói quy trình vào một phương thức giúp tách thuật toán khỏi dữ liệu đầu vào. Phương thức sau nhận List và thay đổi trực tiếp danh sách bằng các thao tác mà ListIterator hỗ trợ:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

public class TaskProcessor {

    public static void process(List<String> tasks) {
        ListIterator<String> cursor = tasks.listIterator();

        // Lượt tiến: loại mục trống, chuẩn hóa và chèn nhãn.
        while (cursor.hasNext()) {
            String raw = cursor.next();

            if (raw == null || raw.trim().isEmpty()) {
                cursor.remove();
                continue;
            }

            String task = raw.trim();
            cursor.set(task);

            if (task.startsWith("urgent:")) {
                cursor.add("[review]");
            }
        }

        // Con trỏ đang ở cuối: quay lại để loại mục lỗi thời.
        while (cursor.hasPrevious()) {
            String task = cursor.previous();

            if (task.startsWith("obsolete:")) {
                cursor.remove();
            }
        }
    }

    public static void main(String[] args) {
        List<String> tasks = new ArrayList<>(Arrays.asList(
                "  urgent: fix bug  ",
                "   ",
                "normal: update docs",
                "obsolete: old task",
                "urgent: patch release"
        ));

        process(tasks);
        System.out.println(tasks);
    }
}
~~~

Kết quả in ra:

~~~text
[urgent: fix bug, [review], normal: update docs, urgent: patch release, [review]]
~~~

Phương thức không cần truy cập chỉ số mảng hoặc tự dịch chuyển phần tử. ListIterator quản lý vị trí và điều chỉnh con trỏ khi chèn hoặc xóa. Mã xử lý chỉ cần tuân thủ hợp đồng của các thao tác.

## 6. Quy tắc dùng set(), add() và remove()

Ba thao tác cập nhật có điều kiện sử dụng khác nhau. Nắm rõ điều kiện giúp tránh IllegalStateException và tránh thay đổi nhầm phần tử.

| Thao tác | Tác dụng | Điều kiện và ảnh hưởng tới con trỏ |
|---|---|---|
| set(value) | Thay thế phần tử được next() hoặc previous() trả về gần nhất | Phải có lần next() hoặc previous() phù hợp; không được có add() hoặc remove() sau lần lấy phần tử đó |
| remove() | Xóa phần tử được next() hoặc previous() trả về gần nhất | Chỉ xóa một lần cho mỗi lần next()/previous() thành công; sau khi xóa không thể set() hoặc remove() lại cho phần tử đó |
| add(value) | Chèn phần tử ngay tại vị trí con trỏ | Có thể gọi tại vị trí hiện tại; con trỏ nằm sau phần tử mới chèn và set()/remove() chưa hợp lệ cho tới lần next()/previous() tiếp theo |

Một vài chuỗi thao tác hợp lệ:

- next() → set(value): thay phần tử vừa lấy.
- previous() → remove(): xóa phần tử vừa lấy khi đi lùi.
- next() → add(value) → next(): chèn sau phần tử vừa lấy, rồi lấy phần tử kế tiếp trong danh sách.
- previous() → set(value) → previous(): thay phần tử vừa lấy, rồi tiếp tục đi lùi.

Một số chuỗi thao tác không hợp lệ:

- remove() ngay sau khi tạo iterator, trước mọi lần next()/previous().
- remove() hai lần liên tiếp mà không có lần next()/previous() mới ở giữa.
- set() sau add() hoặc remove() mà chưa gọi next()/previous() mới.
- Gọi next() ở cuối danh sách hoặc previous() ở đầu danh sách.

Nếu iterator hoặc List không hỗ trợ cập nhật, thao tác tương ứng có thể ném UnsupportedOperationException. Không nên suy luận rằng mọi ListIterator đều có thể thay đổi danh sách chỉ vì giao diện có các phương thức cập nhật; cần dựa vào hợp đồng của implementation cụ thể.

## 7. Kiểm thử kết quả xử lý và chuyển hướng

Kiểm thử nên xác nhận cả thứ tự phần tử cuối cùng lẫn các chuyển động con trỏ quan trọng. Có thể dùng JUnit 5 để kiểm tra phương thức process():

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class TaskProcessorTest {

    @Test
    void processesTasksInForwardAndBackwardPasses() {
        List<String> tasks = new ArrayList<>(Arrays.asList(
                "  urgent: fix bug  ",
                "   ",
                "normal: update docs",
                "obsolete: old task",
                "urgent: patch release"
        ));

        TaskProcessor.process(tasks);

        assertEquals(Arrays.asList(
                "urgent: fix bug",
                "[review]",
                "normal: update docs",
                "urgent: patch release",
                "[review]"
        ), tasks);
    }
}
~~~

Ngoài kiểm thử tích hợp, nên kiểm tra trực tiếp hành vi hai chiều và cập nhật con trỏ:

~~~java
@Test
void canMoveForwardThenBackwardAcrossTheSameElement() {
    List<String> values =
            new ArrayList<>(Arrays.asList("A", "B", "C"));
    ListIterator<String> cursor = values.listIterator();

    assertEquals("A", cursor.next());
    assertEquals("B", cursor.next());
    assertEquals(1, cursor.previousIndex());
    assertEquals("B", cursor.previous());
    assertEquals("B", cursor.next());
    assertEquals("C", cursor.next());
}

@Test
void addAndRemoveAdjustTheListDuringTraversal() {
    List<String> values =
            new ArrayList<>(Arrays.asList("A", "B", "C"));
    ListIterator<String> cursor = values.listIterator();

    assertEquals("A", cursor.next());
    cursor.set("a");
    cursor.add("inserted");
    assertEquals("B", cursor.next());
    assertEquals("B", cursor.previous());
    cursor.remove();

    assertEquals(Arrays.asList("a", "inserted", "C"), values);
}
~~~

Trong ca thứ hai, set() thay A bằng a. add() chèn inserted sau a và đặt con trỏ sau phần tử mới. next() lấy B; previous() trả về lại B; remove() xóa B. Kết quả xác nhận các thao tác cập nhật áp dụng đúng phần tử được trả về gần nhất.

## 8. Các trường hợp biên cần xử lý

| Trường hợp | Hành vi cần kiểm tra |
|---|---|
| Danh sách rỗng | hasNext() và hasPrevious() đều false; không gọi next()/previous() |
| Danh sách có một phần tử | Có thể lấy phần tử bằng next(), quay lại bằng previous(), rồi kiểm tra lại ranh giới |
| Con trỏ ở đầu | previousIndex() bằng -1; previous() ném NoSuchElementException |
| Con trỏ ở cuối | nextIndex() bằng size(); next() ném NoSuchElementException |
| Chèn ở đầu hoặc cuối | add() chèn tại con trỏ hiện tại; kiểm tra thứ tự và vị trí con trỏ sau chèn |
| Xóa phần tử vừa lấy bằng previous() | Phần tử đó bị loại khỏi danh sách; lượt duyệt tiếp tục từ vị trí đã điều chỉnh |
| Nhiều mục liên tiếp cần xóa | Gọi remove() sau mỗi next()/previous() thành công; không gọi remove() lặp lại cho cùng phần tử |
| Mục null hoặc chuỗi trống | Kiểm tra trước khi gọi trim() hoặc thao tác trên nội dung phần tử |

Với danh sách rỗng, hai vòng lặp while không chạy và phương thức xử lý không cần nhánh đặc biệt. Với danh sách một phần tử, lượt tiến có thể xử lý phần tử đó rồi lượt lùi có thể gặp lại nó. Đây là hành vi đúng vì hai lượt đi qua cùng danh sách từ hai phía.

## 9. Lỗi thường gặp khi duyệt ListIterator hai hướng

- **Nhầm phần tử mà previous() trả về:** previous() trả về phần tử bên trái con trỏ. Nếu vừa gọi next(), previous() có thể trả về chính phần tử vừa lấy.
- **Dùng chỉ số như khi duyệt mảng:** sau add() hoặc remove(), kích thước và vị trí phần tử thay đổi. Hãy tiếp tục dùng hasNext()/next() hoặc hasPrevious()/previous() thay vì tự tăng giảm chỉ số.
- **Gọi add() rồi chờ next() trả về phần tử vừa chèn:** sau add(), con trỏ đã nằm sau phần tử mới. next() sẽ lấy phần tử vốn nằm sau vị trí chèn; previous() ngay sau add() mới trả về phần tử vừa chèn.
- **Gọi set() khi chưa có phần tử vừa lấy:** set() không phải thao tác chèn. Cần next() hoặc previous() thành công trước đó và chưa có add()/remove() làm mất quyền set().
- **Xóa nhiều phần tử nhưng quên lấy phần tử mới:** mỗi lần remove() chỉ xóa phần tử được next()/previous() trả về gần nhất. Lần xóa kế tiếp cần một lần lấy phần tử mới.
- **Tạo iterator khác trong lúc đang cập nhật danh sách:** thay đổi cấu trúc qua một iterator khác hoặc trực tiếp qua List có thể làm iterator hiện tại fail-fast. Hãy dùng một iterator cho chuỗi thao tác cập nhật hoặc tuân thủ cơ chế đồng bộ thích hợp.
- **Giả định ListIterator luôn sửa được dữ liệu:** các danh sách không sửa được có thể ném UnsupportedOperationException khi gọi add(), set() hoặc remove().

## 10. Bài tập thực hành

1. Tạo danh sách tên học viên. Duyệt từ đầu đến cuối để loại bỏ tên rỗng và chuẩn hóa khoảng trắng. Sau đó duyệt từ cuối về đầu để xóa các tên có tiền tố test:.
2. Tạo danh sách số nguyên. Duyệt tiến để thay số âm bằng 0 qua set(). Duyệt lùi để xóa các số 0 liên tiếp theo một quy tắc bạn chọn. Viết rõ quy tắc để kết quả không phụ thuộc phỏng đoán.
3. Dùng listIterator(size()) để in danh sách theo thứ tự ngược. Bổ sung kiểm tra nextIndex() và previousIndex() ở đầu, giữa và cuối danh sách.
4. Chèn một nhãn sau mỗi phần tử thỏa điều kiện bằng add(). Giải thích vì sao vòng lặp tiến không lặp vô hạn trên phần tử vừa chèn.
5. Viết kiểm thử cho danh sách rỗng, danh sách một phần tử và trường hợp xóa phần tử cuối bằng previous() rồi remove().
6. Thay ArrayList bằng một List implementation không hỗ trợ cập nhật. Quan sát thao tác nào ném UnsupportedOperationException và giải thích dựa trên hợp đồng của implementation.

## Kết luận

ListIterator cho phép một thuật toán duyệt List theo chiều tiến rồi quay lại theo chiều lùi bằng cùng một con trỏ. next() và previous() lấy phần tử ở hai phía của con trỏ; set(), add() và remove() cập nhật phần tử theo các quy tắc trạng thái riêng. Khi chia bài toán thành lượt tiến để chuẩn hóa/chèn và lượt lùi để rà soát/xóa, mã xử lý rõ ràng và không phải tự quản lý chỉ số sau mỗi lần thay đổi danh sách.
