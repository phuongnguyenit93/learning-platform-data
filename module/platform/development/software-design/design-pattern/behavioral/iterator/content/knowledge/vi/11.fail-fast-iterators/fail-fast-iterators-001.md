# Mục đích của ConcurrentModificationException trong iterator fail-fast

## Mục tiêu bài học

Iterator fail-fast giúp phát hiện sớm một số lỗi xảy ra khi cấu trúc collection bị thay đổi trong lúc iterator đang duyệt. Trong Java, nhiều iterator của các collection thông dụng có thể ném **ConcurrentModificationException** nếu phát hiện collection bị sửa đổi theo cách không được phép trong lượt duyệt hiện tại.

Tên ngoại lệ dễ gây hiểu nhầm: lỗi này không nhất thiết xuất phát từ nhiều luồng. Một đoạn mã chạy trên một luồng duy nhất vẫn có thể gặp ngoại lệ nếu sửa collection trực tiếp trong vòng for-each đang duyệt nó.

Trong module Iterator, mục tiêu là để mã sử dụng duyệt tuần tự mà không cần biết cấu trúc lưu trữ bên trong. Fail-fast là một cơ chế hỗ trợ phát hiện việc sử dụng iterator sai hợp đồng; nó không thay thế thiết kế đồng bộ và không làm collection an toàn khi truy cập đồng thời.

Sau bài này, bạn có thể:

- Giải thích mục đích của ConcurrentModificationException trong iterator fail-fast.
- Phân biệt thay đổi cấu trúc collection với thay đổi giá trị phần tử.
- Nhận biết vì sao sửa collection từ bên ngoài iterator có thể gây lỗi.
- Chọn cách xóa hoặc chèn phần tử phù hợp khi đang duyệt.
- Hiểu giới hạn best-effort của fail-fast và vì sao không được dùng ngoại lệ này làm cơ chế đồng bộ.
- Viết kiểm thử minh họa việc iterator phát hiện sửa đổi không hợp lệ.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. Fail-fast giải quyết vấn đề gì?

Iterator giữ trạng thái để biết phần tử kế tiếp cần trả về. Trạng thái đó có thể là một chỉ số, một nút trong danh sách liên kết hoặc một vị trí trong cấu trúc dữ liệu.

Giả sử iterator đang duyệt một danh sách:

~~~text
[A] -> [B] -> [C]
        ^
      iterator
~~~

Nếu một đoạn mã khác xóa B trực tiếp khỏi danh sách, cấu trúc nguồn thay đổi trong khi iterator vẫn giữ trạng thái được tạo theo cấu trúc cũ. Iterator có thể bỏ sót phần tử, truy cập sai vị trí hoặc tiếp tục với giả định không còn đúng.

Cơ chế fail-fast cố gắng phát hiện tình huống này. Khi iterator nhận ra collection đã bị sửa đổi cấu trúc từ bên ngoài theo cách không được hỗ trợ, nó ném **ConcurrentModificationException** để báo rằng lượt duyệt không còn đáng tin cậy.

Mục đích chính của ngoại lệ là **phát hiện sớm lỗi lập trình trong lúc phát triển và kiểm thử**. Nó giúp người viết nhận ra rằng collection đang bị thay đổi không đúng cách trong khi iterator vẫn hoạt động.

Fail-fast không có nghĩa iterator tự sửa dữ liệu, khôi phục collection hay tự khởi động lại lượt duyệt. Khi ngoại lệ xuất hiện, mã gọi cần xem lại cách phối hợp giữa thao tác duyệt và thao tác cập nhật.

## 2. ConcurrentModificationException không nhất thiết có nhiều luồng

Tên ConcurrentModificationException thường khiến người học nghĩ rằng ngoại lệ chỉ xảy ra khi hai thread cùng sửa collection. Thực tế, chỉ cần một luồng vừa duyệt collection bằng iterator vừa sửa collection trực tiếp từ bên ngoài iterator cũng có thể gây lỗi.

Ví dụ:

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Bình", "Chi"));

for (String name : names) {
    if (name.equals("An")) {
        names.remove(name);
    }
}
~~~

Vòng for-each trên một đối tượng Iterable sử dụng iterator ở bên dưới. Khi vòng lặp lấy phần tử, iterator giữ trạng thái duyệt riêng. Lệnh **names.remove(name)** lại sửa danh sách trực tiếp, không thông qua iterator đang duyệt.

Với ArrayList, thao tác xóa làm thay đổi cấu trúc danh sách. Ở lần iterator kiểm tra sửa đổi tiếp theo, implementation có thể phát hiện sự khác biệt và ném ConcurrentModificationException.

Một ví dụ khác là thêm phần tử trong vòng for-each:

~~~java
List<Integer> values =
        new ArrayList<>(List.of(1, 2, 3));

for (Integer value : values) {
    if (value == 2) {
        values.add(4);
    }
}
~~~

Đây cũng là sửa đổi cấu trúc từ bên ngoài iterator. Không cần có thread thứ hai thì vấn đề vẫn xuất hiện.

Vì vậy, hãy hiểu chữ “concurrent” trong tên ngoại lệ theo nghĩa collection bị sửa đổi trong khi iterator đang hoạt động, chứ không phải bằng chứng rằng chương trình chắc chắn có race condition giữa nhiều luồng.

## 3. Thay đổi cấu trúc là gì?

Iterator fail-fast thường quan tâm đến **structural modification**: thay đổi cấu trúc collection theo cách có thể làm mất hiệu lực trạng thái duyệt.

Với ArrayList, các thao tác thường làm thay đổi cấu trúc gồm:

- Thêm phần tử bằng add hoặc addAll.
- Xóa phần tử bằng remove, removeAll hoặc clear.
- Thay đổi số phần tử theo một thao tác cập nhật cấu trúc khác.

Ngược lại, thay thế giá trị tại một vị trí đang tồn tại bằng **set(index, element)** không làm thay đổi kích thước ArrayList và thường không được xem là structural modification đối với iterator của ArrayList.

Ví dụ:

~~~java
List<String> values =
        new ArrayList<>(List.of("A", "B", "C"));

Iterator<String> iterator = values.iterator();

values.set(1, "X"); // Thay giá trị ở vị trí có sẵn

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Với ArrayList, thay giá trị bằng set không làm thay đổi số phần tử hay vị trí các phần tử. Vì vậy, iterator thông thường không ném ConcurrentModificationException chỉ vì thao tác thay giá trị này.

Tuy nhiên, không nên áp đặt quy tắc nội bộ của ArrayList lên mọi collection. Ý nghĩa của thay đổi cấu trúc và cách iterator phản ứng phụ thuộc vào hợp đồng và implementation cụ thể. Hãy đọc tài liệu của collection đang dùng nếu cần dựa vào hành vi đó.

## 4. Cơ chế phát hiện thường dùng: modCount và expectedModCount

Để hiểu fail-fast, có thể xem cách một số collection như ArrayList triển khai iterator.

Collection giữ một bộ đếm thay đổi cấu trúc, thường được gọi là **modCount**. Khi tạo iterator, iterator ghi nhận giá trị hiện tại vào **expectedModCount**.

Ví dụ minh họa ý tưởng:

~~~java
final class ExampleIterator<E> implements Iterator<E> {
    private final ExampleList<E> list;
    private int cursor;
    private int expectedModCount;

    ExampleIterator(ExampleList<E> list) {
        this.list = list;
        this.expectedModCount = list.modCount;
    }

    private void checkForComodification() {
        if (expectedModCount != list.modCount) {
            throw new ConcurrentModificationException();
        }
    }

    @Override
    public boolean hasNext() {
        return cursor < list.size;
    }

    @Override
    public E next() {
        checkForComodification();

        if (cursor >= list.size) {
            throw new NoSuchElementException();
        }

        return list.elementAt(cursor++);
    }
}
~~~

Đây là mã minh họa nguyên lý, không phải bản sao đầy đủ của ArrayList trong JDK.

Cách hoạt động:

1. Khi tạo iterator, giá trị modCount hiện tại được lưu vào expectedModCount.
2. Iterator thực hiện thao tác duyệt và so sánh hai giá trị ở những điểm kiểm tra mà implementation quy định.
3. Nếu collection bị sửa đổi cấu trúc từ bên ngoài, modCount thay đổi.
4. Khi phát hiện modCount khác expectedModCount, iterator ném ConcurrentModificationException.

Nếu iterator tự thực hiện thao tác cập nhật được hỗ trợ, chẳng hạn **Iterator.remove()**, implementation có thể cập nhật expectedModCount sau khi sửa collection. Như vậy, iterator biết thay đổi đó do chính nó thực hiện và tiếp tục duyệt với trạng thái đã được điều chỉnh.

Không phải mọi collection đều dùng đúng tên trường, thuật toán hoặc thời điểm kiểm tra như ví dụ. Đây là một kỹ thuật triển khai phổ biến, không phải yêu cầu bắt buộc của giao diện Iterator.

## 5. Vì sao không nên dựa vào thời điểm ngoại lệ xuất hiện?

Fail-fast được tài liệu Java mô tả là cơ chế phát hiện theo hướng best-effort. Điều đó có nghĩa implementation cố gắng phát hiện sửa đổi không hợp lệ, nhưng không bảo đảm mọi lần sửa đổi đều dẫn tới ngoại lệ.

Không nên giả định rằng:

- Mọi lần gọi hasNext() đều kiểm tra modCount.
- Ngoại lệ luôn xuất hiện ngay tại câu lệnh sửa collection.
- Mọi implementation của List đều kiểm tra ở cùng một phương thức.
- Nếu chương trình không ném ngoại lệ thì lượt duyệt chắc chắn đúng.
- Có thể dùng ConcurrentModificationException để điều phối thứ tự thực thi giữa các thread.

Ví dụ, implementation ArrayList có thể kiểm tra sửa đổi ở next() và một số thao tác khác, trong khi hasNext() chỉ kiểm tra còn phần tử hay không. Do đó, vị trí phát hiện cụ thể phụ thuộc implementation và đường đi của chương trình.

Đoạn mã sau không nên được xem là một cách kiểm tra an toàn:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("An")) {
        names.remove(name);
    }
}
~~~

Dù một lần chạy cụ thể có ném ngoại lệ hay không, việc sửa collection trực tiếp khi iterator đang duyệt vẫn là cách sử dụng không đúng với chính sách fail-fast của collection thông thường.

**Nguyên tắc:** sửa collection thông qua iterator hoặc API được thiết kế cho thao tác đó. Đừng viết logic phụ thuộc vào việc ngoại lệ có xuất hiện ở một dòng cụ thể hay không.

## 6. Cách cập nhật collection đúng trong lúc duyệt

Nếu cần xóa phần tử trong khi duyệt, hãy dùng **Iterator.remove()** khi iterator hỗ trợ thao tác này.

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "", "Bình", "", "Chi"));

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.isBlank()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Bình, Chi]
~~~

Ở đây, iterator điều khiển cả việc lấy phần tử lẫn xóa phần tử vừa trả về. Implementation có thể cập nhật trạng thái nội bộ và bộ đếm kỳ vọng để tiếp tục lượt duyệt.

Nếu mục tiêu chỉ là loại bỏ các phần tử thỏa điều kiện, **removeIf()** thường diễn đạt rõ ý định hơn:

~~~java
names.removeIf(String::isBlank);
~~~

Với **ListIterator**, có thể dùng **add()**, **remove()** và **set()** theo đúng trạng thái mà hợp đồng của ListIterator quy định. Những thao tác này phối hợp với iterator hiện tại, khác với việc gọi trực tiếp list.add hoặc list.remove từ bên ngoài.

Lưu ý rằng các thao tác cập nhật qua iterator cũng có thể là thao tác tùy chọn. Nếu collection không hỗ trợ xóa hoặc chèn, implementation có thể ném UnsupportedOperationException.

## 7. Fail-fast không phải cơ chế đồng bộ

ConcurrentModificationException không khóa collection, không ngăn thread khác sửa dữ liệu và không bảo đảm tính nhất quán giữa các luồng.

Ví dụ, nếu hai thread cùng truy cập một ArrayList thông thường mà không có cơ chế đồng bộ phù hợp, việc một thread duyệt còn thread kia sửa danh sách có thể dẫn đến race condition. Iterator fail-fast có thể phát hiện một số tình huống, nhưng việc phát hiện đó không phải bảo đảm an toàn.

Nếu cần chia sẻ collection giữa nhiều luồng, hãy chọn giải pháp dựa trên yêu cầu thực tế:

- **Đồng bộ hóa truy cập:** dùng một khóa chung để bảo vệ cả quá trình duyệt và sửa đổi, nếu ứng dụng cần loại trừ lẫn nhau.
- **Snapshot:** duyệt trên bản chụp dữ liệu ổn định nếu chấp nhận chi phí sao chép và không cần thấy các thay đổi mới trong lượt duyệt.
- **Collection đồng thời:** chọn kiểu dữ liệu có hợp đồng iterator phù hợp, chẳng hạn iterator weakly consistent hoặc snapshot.

Ví dụ **CopyOnWriteArrayList** cung cấp iterator duyệt trên snapshot được tạo tại thời điểm lấy iterator. Iterator đó không phản ánh các thay đổi về sau và không hỗ trợ remove qua iterator.

**ConcurrentLinkedQueue** cung cấp iterator weakly consistent: lượt duyệt có thể phản ánh một số thay đổi xảy ra sau khi iterator được tạo, nhưng không phải snapshot cố định. Hợp đồng này khác với fail-fast.

Không nên chọn collection đồng thời chỉ để tránh ngoại lệ. Hãy xác định ứng dụng cần snapshot, weak consistency hay đồng bộ chặt chẽ, rồi chọn collection và chính sách cập nhật tương ứng.

## 8. Phân biệt các hành vi iterator

| Loại iterator | Khi nguồn thay đổi | Điều cần hiểu |
|---|---|---|
| Fail-fast | Có thể ném ConcurrentModificationException khi phát hiện sửa đổi không được phép | Giúp phát hiện lỗi sử dụng; không bảo đảm phát hiện mọi thay đổi |
| Snapshot | Tiếp tục duyệt trạng thái dữ liệu tại thời điểm tạo snapshot | Không thấy các thay đổi xảy ra sau thời điểm chụp |
| Weakly consistent | Có thể phản ánh một phần thay đổi trong quá trình duyệt | Không cam kết snapshot cố định hoặc fail-fast |

Các loại iterator này phục vụ những yêu cầu khác nhau. Fail-fast phù hợp với nhiều collection thông thường trong môi trường mà việc sửa đổi ngoài iterator thường là lỗi lập trình. Snapshot và weakly consistent thường xuất hiện trong các collection được thiết kế cho những mô hình truy cập đồng thời cụ thể.

Giao diện Iterator không bắt buộc mọi implementation phải fail-fast. Vì thế, mã gọi nên dựa vào hợp đồng của collection cụ thể, không dựa vào giả định rằng mọi iterator đều ném ConcurrentModificationException khi nguồn thay đổi.

## 9. Kiểm thử hành vi fail-fast bằng JUnit 5

Có thể viết kiểm thử để minh họa một ArrayList iterator phát hiện sửa đổi cấu trúc từ bên ngoài:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class FailFastIteratorTest {

    @Test
    void externalStructuralModificationCanTriggerFailFast() {
        List<String> values =
                new ArrayList<>(List.of("A", "B", "C"));

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());

        values.add("D");

        assertThrows(
                ConcurrentModificationException.class,
                iterator::next
        );
    }

    @Test
    void iteratorRemoveKeepsTraversalConsistent() {
        List<String> values =
                new ArrayList<>(List.of("A", "", "B"));

        Iterator<String> iterator = values.iterator();

        while (iterator.hasNext()) {
            if (iterator.next().isBlank()) {
                iterator.remove();
            }
        }

        assertEquals(List.of("A", "B"), values);
    }

    @Test
    void replacingExistingArrayListElementIsNotStructural() {
        List<String> values =
                new ArrayList<>(List.of("A", "B", "C"));

        Iterator<String> iterator = values.iterator();

        values.set(1, "X");

        assertEquals("A", iterator.next());
        assertEquals("X", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
~~~

Kiểm thử đầu tiên dùng một sửa đổi cấu trúc rõ ràng: thêm phần tử sau khi iterator được tạo. Lần gọi next() tiếp theo của ArrayList iterator phát hiện bộ đếm sửa đổi không còn khớp và ném ConcurrentModificationException.

Kiểm thử thứ hai xác nhận xóa qua iterator vẫn tiếp tục duyệt đúng. Kiểm thử thứ ba minh họa rằng thay thế giá trị có sẵn bằng set() trong ArrayList không làm thay đổi cấu trúc và iterator có thể đọc giá trị mới.

Đây là kiểm thử hành vi của ArrayList trong JDK đang chạy. Không dùng chúng để khẳng định mọi implementation List hoặc mọi iterator đều phải có cùng thời điểm phát hiện.

Không viết kiểm thử yêu cầu một thao tác sửa đổi bên ngoài luôn ném ngoại lệ ở mọi implementation. Hợp đồng fail-fast chỉ cam kết best-effort; kiểm thử nên nhắm vào collection cụ thể mà ứng dụng đang sử dụng.

## 10. Những hiểu nhầm thường gặp

- **“ConcurrentModificationException chỉ xảy ra khi có nhiều thread.”** Sai. Một luồng duyệt và sửa collection từ bên ngoài iterator cũng có thể gặp ngoại lệ.
- **“Fail-fast bảo vệ collection khỏi race condition.”** Sai. Nó chỉ cố gắng phát hiện một số sửa đổi không hợp lệ; không khóa dữ liệu và không bảo đảm an toàn đa luồng.
- **“Không thấy ngoại lệ nghĩa là code đúng.”** Sai. Việc phát hiện là best-effort, phụ thuộc implementation và đường đi thực thi.
- **“Mọi lời gọi hasNext() đều kiểm tra sửa đổi.”** Không đúng với mọi implementation. Không dựa vào thời điểm kiểm tra cụ thể.
- **“Có thể bắt ConcurrentModificationException rồi tiếp tục iterator cũ.”** Không nên. Khi ngoại lệ xảy ra, trạng thái duyệt có thể không còn đáng tin cậy; hãy thiết kế lại thao tác cập nhật.
- **“Mọi Iterator đều fail-fast.”** Sai. Giao diện Iterator không bắt buộc tất cả implementation có cơ chế này.
- **“Iterator.remove() cũng là sửa đổi bên ngoài.”** Không. Đây là thao tác cập nhật được iterator hỗ trợ; implementation có thể đồng bộ trạng thái iterator sau khi xóa.

## 11. Checklist khi gặp ConcurrentModificationException

1. Iterator nào đang hoạt động khi collection bị thay đổi?
2. Có lời gọi add(), remove(), clear() hoặc thao tác cấu trúc nào được thực hiện trực tiếp trên collection trong lúc duyệt không?
3. Có thể chuyển thao tác xóa sang **Iterator.remove()** không?
4. Nếu cần lọc collection, **removeIf()** có phù hợp hơn không?
5. Nếu cần chèn trong lúc duyệt List, có thể dùng **ListIterator.add()** không?
6. Collection có được chia sẻ giữa nhiều thread không?
7. Nếu có truy cập đồng thời, ứng dụng cần đồng bộ, snapshot hay weakly consistent iterator?
8. Mã có đang dựa vào việc ngoại lệ xuất hiện ở một thời điểm cụ thể không?
9. Kiểm thử có xác minh hành vi của đúng implementation mà ứng dụng sử dụng không?

## Tự đánh giá

1. Mục đích chính của ConcurrentModificationException trong iterator fail-fast là gì?
2. Một chương trình chạy trên một thread có thể ném ConcurrentModificationException không? Vì sao?
3. Structural modification khác thay thế giá trị phần tử như thế nào?
4. modCount và expectedModCount được dùng để phát hiện điều gì?
5. Vì sao fail-fast chỉ được xem là best-effort?
6. Khi cần xóa phần tử trong lúc duyệt, nên dùng thao tác nào?
7. ConcurrentModificationException có bảo đảm collection an toàn khi truy cập đồng thời không?
8. Snapshot iterator khác weakly consistent iterator ở điểm nào?
9. Vì sao không nên bắt ngoại lệ rồi tiếp tục dùng iterator cũ?

**Gợi ý trả lời:** ConcurrentModificationException giúp phát hiện một số trường hợp collection bị sửa đổi cấu trúc từ bên ngoài iterator khi lượt duyệt đang diễn ra. Một thread duy nhất cũng có thể gây ra lỗi nếu gọi trực tiếp list.remove hoặc list.add trong for-each. Structural modification làm thay đổi cấu trúc hoặc kích thước collection; thay giá trị tại vị trí có sẵn của ArrayList thường không phải structural modification. Một số implementation dùng modCount và expectedModCount để so sánh trạng thái nguồn với trạng thái lúc tạo iterator. Cơ chế fail-fast là best-effort, không bảo đảm phát hiện mọi thay đổi và không phải đồng bộ hóa. Khi cần xóa trong lúc duyệt, dùng Iterator.remove() nếu được hỗ trợ hoặc API như removeIf(). Snapshot iterator duyệt dữ liệu chụp tại một thời điểm; weakly consistent iterator có thể phản ánh một phần thay đổi trong lúc duyệt. Sau ngoại lệ, không nên dựa vào trạng thái iterator cũ.
