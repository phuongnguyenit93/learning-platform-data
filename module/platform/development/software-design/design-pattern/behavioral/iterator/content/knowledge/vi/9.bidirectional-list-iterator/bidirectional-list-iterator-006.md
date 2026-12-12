# nextIndex() và previousIndex() tại đầu, giữa và cuối danh sách

Trong Java, **ListIterator<E>** duyệt một List theo cả hai chiều và cung cấp hai phương thức chỉ số: **nextIndex()** và **previousIndex()**. Hai phương thức này mô tả vị trí hiện tại của con trỏ duyệt, giúp Client biết phần tử tiếp theo sẽ được lấy ở chỉ số nào hoặc phần tử trước đó nằm ở chỉ số nào.

Điểm quan trọng là con trỏ của ListIterator nằm **giữa hai phần tử**, không nằm trên một phần tử. Vì thế, với danh sách có n phần tử, con trỏ có n + 1 vị trí hợp lệ: trước phần tử đầu, giữa các phần tử và sau phần tử cuối. Ở vị trí con trỏ k, **nextIndex() trả về k** và **previousIndex() trả về k - 1**. Quy tắc này đúng cả ở đầu và cuối danh sách.

## Con trỏ nằm giữa các phần tử

Giả sử List chứa ba phần tử ở các chỉ số 0, 1 và 2:

~~~text
Chỉ số phần tử:       0        1        2
Danh sách:           [A]      [B]      [C]

Vị trí con trỏ:     ^0       ^1       ^2       ^3
                    đầu     giữa     giữa     cuối
~~~

Các vị trí con trỏ được đánh số từ 0 đến size. Nếu con trỏ ở vị trí k:

- Phần tử mà **next()** sẽ trả về nằm tại chỉ số k, nếu k nhỏ hơn size.
- Phần tử mà **previous()** sẽ trả về nằm tại chỉ số k - 1, nếu k lớn hơn 0.
- **nextIndex()** trả về k, kể cả khi con trỏ đã ở cuối danh sách.
- **previousIndex()** trả về k - 1, kể cả khi con trỏ đang ở đầu danh sách.

Do đó, tại đầu danh sách, nextIndex bằng 0 và previousIndex bằng -1. Tại cuối danh sách có n phần tử, nextIndex bằng n và previousIndex bằng n - 1. Giá trị -1 hoặc size không phải chỉ số của một phần tử hiện có; chúng biểu thị rằng một hướng duyệt đã hết phần tử.

## Giá trị ở đầu, giữa và cuối danh sách

Với danh sách [A, B, C], bảng sau thể hiện các vị trí:

| Vị trí con trỏ | nextIndex() | previousIndex() | Phần tử next() có thể trả về | Phần tử previous() có thể trả về |
| --- | ---: | ---: | --- | --- |
| Trước A (đầu) | 0 | -1 | A | Không có |
| Giữa A và B | 1 | 0 | B | A |
| Giữa B và C | 2 | 1 | C | B |
| Sau C (cuối) | 3 | 2 | Không có | C |

Với List rỗng, con trỏ duy nhất nằm ở vị trí 0. Khi đó nextIndex trả về 0 và previousIndex trả về -1. Không có phần tử nào để lấy theo cả hai hướng.

Hai phương thức chỉ số không thay đổi con trỏ. Có thể gọi nextIndex() hoặc previousIndex() nhiều lần và nhận cùng một kết quả nếu chưa có thao tác làm dịch chuyển con trỏ. Chúng cũng không kiểm tra xem phần tử có tồn tại theo hướng đó hay không; hãy dùng hasNext() và hasPrevious() trước khi gọi next() hoặc previous().

## next() và previous() làm thay đổi chỉ số như thế nào?

ListIterator bắt đầu ở đầu danh sách khi gọi **listIterator()** không tham số. Mỗi lần next thành công, nó trả về phần tử tại vị trí con trỏ rồi dịch con trỏ sang phải một vị trí. Mỗi lần previous thành công, nó trả về phần tử ngay bên trái con trỏ rồi dịch con trỏ sang trái một vị trí.

Với [A, B, C], các bước sau minh họa sự thay đổi:

| Thao tác | Phần tử nhận được | Vị trí con trỏ sau thao tác | nextIndex() | previousIndex() |
| --- | --- | ---: | ---: | ---: |
| Tạo ListIterator | — | 0 | 0 | -1 |
| next() | A | 1 | 1 | 0 |
| next() | B | 2 | 2 | 1 |
| previous() | B | 1 | 1 | 0 |
| previous() | A | 0 | 0 | -1 |

Chú ý rằng sau khi gọi next() để nhận B, gọi previous() ngay sau đó sẽ trả lại chính B. Tương tự, sau khi gọi previous() để nhận B, gọi next() ngay sau đó cũng trả lại B. Hai thao tác di chuyển con trỏ qua một phần tử theo hai hướng ngược nhau.

Sơ đồ chuyển động:

~~~text
Trước A        Giữa A/B       Giữa B/C        Sau C
  ^               ^              ^              ^
  0  --next A-->  1  --next B-->  2  --next C--> 3
  0 <--prev A--   1 <--prev B--   2 <--prev C--  3
~~~

Nếu gọi next() khi hasNext() là false, hoặc previous() khi hasPrevious() là false, ListIterator ném NoSuchElementException. nextIndex() và previousIndex() vẫn trả về các giá trị biên hợp lệ như bảng trên.

## Bắt đầu duyệt tại một vị trí bất kỳ

List cung cấp hai cách tạo ListIterator:

- **listIterator()** tạo con trỏ ở đầu danh sách, vị trí 0.
- **listIterator(index)** tạo con trỏ ngay trước phần tử ở index. Index có thể nằm từ 0 đến size, bao gồm cả size để đặt con trỏ ở cuối danh sách.

Ví dụ:

~~~java
List<String> letters = new ArrayList<>(
    Arrays.asList("A", "B", "C", "D"));

ListIterator<String> iterator = letters.listIterator(2);

System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.next());           // C
System.out.println(iterator.previous());       // C
~~~

Khi index bằng 2, con trỏ nằm giữa B và C. Vì thế next() trả về C ở chỉ số 2, còn previous() trả về B ở chỉ số 1. Sau khi next() trả về C, con trỏ đi đến vị trí 3; gọi previous() sẽ quay lại và trả về C.

Index nhỏ hơn 0 hoặc lớn hơn size không phải vị trí hợp lệ và sẽ làm listIterator(index) ném IndexOutOfBoundsException. Với danh sách bốn phần tử, các vị trí hợp lệ là 0, 1, 2, 3 và 4.

## Kiểm tra chỉ số tại hai đầu danh sách

Đoạn chương trình sau in chỉ số con trỏ tại đầu, giữa và cuối:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

public final class ListIteratorIndexDemo {
    private static void printPosition(
            String label, ListIterator<?> iterator) {
        System.out.println(
            label + ": nextIndex=" + iterator.nextIndex()
            + ", previousIndex=" + iterator.previousIndex());
    }

    public static void main(String[] args) {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C"));

        ListIterator<String> atStart = values.listIterator();
        printPosition("start", atStart);

        atStart.next(); // A
        printPosition("after A", atStart);

        atStart.next(); // B
        printPosition("after B", atStart);

        ListIterator<String> atEnd =
            values.listIterator(values.size());
        printPosition("end", atEnd);

        atEnd.previous(); // C
        printPosition("before C", atEnd);

        ListIterator<String> empty =
            new ArrayList<String>().listIterator();
        printPosition("empty", empty);
    }
}
~~~

Kết quả:

~~~text
start: nextIndex=0, previousIndex=-1
after A: nextIndex=1, previousIndex=0
after B: nextIndex=2, previousIndex=1
end: nextIndex=3, previousIndex=2
before C: nextIndex=2, previousIndex=1
empty: nextIndex=0, previousIndex=-1
~~~

Đoạn mã tạo một Iterator ở cuối bằng listIterator(values.size()). Tại vị trí đó không còn next nhưng vẫn có previous. Sau khi previous() trả về C, con trỏ trở lại vị trí ngay trước C nên nextIndex là 2 và previousIndex là 1.

## Chỉ số thay đổi khi thêm hoặc xóa

ListIterator không chỉ duyệt hai chiều mà còn có thể thêm, xóa hoặc thay thế phần tử nếu List hỗ trợ các thao tác đó. Những thay đổi này ảnh hưởng đến chỉ số vì vị trí con trỏ được xác định tương đối với cấu trúc List hiện tại.

**add(E)** chèn phần tử mới ngay trước phần tử mà next() sẽ trả về, nếu có, và sau phần tử mà previous() sẽ trả về, nếu có. Sau khi thêm, con trỏ nằm ngay sau phần tử mới. Vì vậy cả nextIndex và previousIndex đều tăng thêm một:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B", "C"));
ListIterator<String> iterator = values.listIterator(1);

iterator.add("X");
System.out.println(values);                   // [A, X, B, C]
System.out.println(iterator.nextIndex());     // 2
System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.next());           // B
~~~

Trước khi thêm, con trỏ ở vị trí 1, ngay trước B. Sau khi chèn X tại chỉ số 1, con trỏ chuyển đến vị trí 2, ngay trước B trong danh sách mới. Vì thế nextIndex là 2 và previousIndex là 1.

**remove()** xóa phần tử được trả về gần nhất bởi next() hoặc previous(). Nếu lần lấy gần nhất là next(), con trỏ lùi một vị trí sau khi xóa; cả nextIndex và previousIndex đều giảm một so với ngay trước remove(). Nếu lần lấy gần nhất là previous(), con trỏ giữ nguyên vị trí số vì phần tử bị xóa nằm ngay trước con trỏ; hai chỉ số không đổi so với ngay trước remove().

Ví dụ xóa phần tử vừa lấy bằng next():

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B", "C"));
ListIterator<String> iterator = values.listIterator();

iterator.next();   // A, cursor = 1
iterator.next();   // B, cursor = 2
iterator.remove(); // Xóa B, cursor trở về 1

System.out.println(values);                   // [A, C]
System.out.println(iterator.nextIndex());     // 1
System.out.println(iterator.previousIndex()); // 0
System.out.println(iterator.next());           // C
~~~

**set(E)** thay thế phần tử được trả về gần nhất bởi next() hoặc previous(), nếu ListIterator hỗ trợ. Thay thế không làm thay đổi kích thước List hoặc vị trí con trỏ, nên nextIndex và previousIndex giữ nguyên. set chỉ hợp lệ khi đã gọi next hoặc previous và chưa gọi add hoặc remove sau lần lấy phần tử đó.

## Quy tắc trạng thái khi dùng add(), set() và remove()

Các thao tác sửa đổi có quy tắc trạng thái riêng:

| Thao tác | Điều kiện | Ảnh hưởng đến con trỏ và chỉ số |
| --- | --- | --- |
| **next()** | hasNext() phải đúng | Con trỏ tiến một vị trí; cả hai chỉ số tăng một. |
| **previous()** | hasPrevious() phải đúng | Con trỏ lùi một vị trí; cả hai chỉ số giảm một. |
| **add(E)** | Có thể gọi tại vị trí con trỏ nếu List hỗ trợ | Chèn trước phần tử kế tiếp; con trỏ đi sau phần tử mới; cả hai chỉ số tăng một. |
| **remove() sau next()** | Phải có phần tử vừa được next() trả về; chưa remove hoặc add kể từ lần lấy đó | Xóa phần tử vừa trả về; con trỏ lùi một vị trí, cả hai chỉ số giảm một. |
| **remove() sau previous()** | Phải có phần tử vừa được previous() trả về; chưa remove hoặc add kể từ lần lấy đó | Xóa phần tử vừa trả về; con trỏ giữ nguyên vị trí số, hai chỉ số không đổi. |
| **set(E)** | Phải có phần tử vừa được next() hoặc previous() trả về; chưa add hoặc remove kể từ lần lấy đó | Thay thế phần tử; vị trí con trỏ và chỉ số không đổi. |

Sau khi gọi add(), không thể gọi set() hoặc remove() cho đến khi next() hoặc previous() thành công để xác định phần tử cần thao tác. Sau khi gọi remove(), cũng phải gọi next() hoặc previous() trước khi set hoặc remove tiếp. set() có thể được gọi nhiều lần trên cùng phần tử vừa trả về, miễn là chưa có add() hoặc remove() xen giữa.

Các thao tác sửa đổi là tùy chọn. Một List bất biến hoặc ListIterator không hỗ trợ sửa đổi có thể ném UnsupportedOperationException. Không nên giả định mọi ListIterator đều cho phép add, set và remove.

## Phân biệt chỉ số con trỏ với chỉ số phần tử vừa trả về

Một lỗi phổ biến là xem nextIndex() như chỉ số phần tử vừa lấy. Thực tế:

- Sau next(), phần tử vừa trả về nằm ở **previousIndex()**.
- Sau previous(), phần tử vừa trả về nằm ở **nextIndex()**.

Ví dụ, con trỏ ban đầu ở vị trí 1 trong [A, B, C]. Gọi next() trả về B và đưa con trỏ đến vị trí 2. Khi đó nextIndex là 2, còn previousIndex là 1; phần tử vừa trả về B có chỉ số 1. Gọi previous() ngay sau đó trả về B và đưa con trỏ về vị trí 1; lúc này nextIndex là 1 và previousIndex là 0.

Vì vậy, nếu cần biết vị trí phần tử vừa lấy để hiển thị hoặc ghi log, phải xét hướng thao tác vừa thực hiện. nextIndex và previousIndex mô tả hai phần tử mà hai hướng có thể trả về từ vị trí con trỏ hiện tại, không phải một thuộc tính cố định của phần tử đang được chọn.

## Các trường hợp biên cần kiểm tra

| Trường hợp | Kết quả cần xác minh |
| --- | --- |
| List rỗng | nextIndex là 0, previousIndex là -1; hasNext và hasPrevious đều false. |
| Con trỏ ở đầu List không rỗng | nextIndex là 0, previousIndex là -1. |
| Con trỏ ở giữa | nextIndex là k, previousIndex là k - 1. |
| Con trỏ ở cuối List có n phần tử | nextIndex là n, previousIndex là n - 1. |
| Gọi next ở cuối | Ném NoSuchElementException; chỉ số không thay đổi. |
| Gọi previous ở đầu | Ném NoSuchElementException; chỉ số không thay đổi. |
| Tạo listIterator(size) | Con trỏ ở cuối; chỉ có thể previous nếu List không rỗng. |
| Tạo listIterator(-1) hoặc listIterator(size + 1) | Ném IndexOutOfBoundsException. |
| Gọi add tại đầu hoặc cuối | Chèn đúng vị trí con trỏ và cập nhật nextIndex/previousIndex. |
| Xóa phần tử duy nhất | List rỗng; con trỏ về vị trí 0, nextIndex 0 và previousIndex -1. |
| Gọi set trước next/previous hoặc sau add/remove | Ném IllegalStateException. |

## Checklist đọc và kiểm soát ListIterator

- Hãy xem con trỏ là một khoảng giữa các phần tử, có các vị trí từ 0 đến size.
- Tại vị trí k, nextIndex là k và previousIndex là k - 1.
- Dùng hasNext() hoặc hasPrevious() trước khi gọi next() hoặc previous().
- Dùng listIterator(index) để bắt đầu tại một vị trí cụ thể, trong khoảng từ 0 đến size.
- Sau next(), phần tử vừa trả về có chỉ số previousIndex().
- Sau previous(), phần tử vừa trả về có chỉ số nextIndex().
- Sau add(), con trỏ nằm sau phần tử mới; sau remove(), kiểm tra hướng lấy phần tử để hiểu việc điều chỉnh cursor.
- Chỉ dùng add(), set() và remove() khi ListIterator cụ thể hỗ trợ các thao tác đó.

Hiểu nextIndex() và previousIndex() theo vị trí con trỏ giúp Client duyệt hai chiều mà không nhầm chỉ số phần tử với trạng thái lượt duyệt. Đây cũng là cơ sở để chèn, xóa và thay thế phần tử đúng vị trí khi sử dụng ListIterator trong Java.
