# Nhiều iterator độc lập trên cùng một tập hợp

Trong chương **Vai trò, cộng tác và biến thể thiết kế Iterator** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta xét một tình huống thường gặp: nhiều đoạn mã cần duyệt cùng một tập hợp, nhưng mỗi đoạn mã phải giữ tiến độ riêng. Mẫu Iterator giải quyết việc này bằng cách đặt trạng thái của từng lượt duyệt trong một đối tượng iterator riêng, trong khi các iterator vẫn có thể cùng đọc dữ liệu do một tập hợp quản lý.

## 1. Vì sao cần nhiều iterator?

Giả sử một ứng dụng có danh sách sách trong thư viện. Một thành phần đang hiển thị danh sách từ đầu đến cuối; một thành phần khác cần tìm một cuốn sách; đồng thời một báo cáo cũng cần duyệt toàn bộ danh sách. Nếu tất cả cùng dùng một con trỏ duyệt, mỗi lần một thành phần đọc phần tử kế tiếp sẽ làm thay đổi vị trí mà các thành phần còn lại nhìn thấy. Kết quả là các lượt duyệt can thiệp lẫn nhau.

Với mẫu Iterator, tập hợp cung cấp một iterator cho mỗi lượt duyệt. Mỗi iterator quản lý trạng thái riêng, chẳng hạn vị trí hiện tại, phần tử vừa trả về và thông tin cần thiết để xác định phần tử tiếp theo. Các iterator có thể tiến với tốc độ khác nhau mà không làm thay đổi con trỏ của nhau.

Điểm cần phân biệt là **trạng thái duyệt độc lập** và **dữ liệu độc lập**:

- Trạng thái duyệt độc lập: mỗi iterator có con trỏ và tiến độ riêng.
- Dữ liệu dùng chung: các iterator có thể cùng tham chiếu tới một tập hợp và đọc cùng các phần tử.
- Bản sao dữ liệu: chỉ tồn tại khi thiết kế chủ động tạo snapshot hoặc bản sao; việc tạo iterator mới tự nó không đồng nghĩa sao chép tập hợp.

## 2. Vai trò của tập hợp và iterator

Trong cấu trúc mẫu Iterator, các vai trò liên quan đến nhiều lượt duyệt được phân chia như sau:

| Vai trò | Trách nhiệm khi có nhiều lượt duyệt |
|---|---|
| Aggregate | Cung cấp điểm bắt đầu để tạo iterator. |
| Concrete Aggregate | Quản lý dữ liệu và tạo một iterator mới cho mỗi yêu cầu duyệt. |
| Iterator | Định nghĩa các thao tác duyệt như `hasNext()` và `next()`. |
| Concrete Iterator | Giữ con trỏ và trạng thái riêng của một lượt duyệt cụ thể. |
| Client | Có thể tạo, giữ và sử dụng nhiều iterator mà không cần biết cấu trúc lưu trữ. |

Trong Java, `Iterable<E>` thường đóng vai trò giao diện tập hợp có thể duyệt; phương thức `iterator()` cung cấp đối tượng `Iterator<E>`. Cách cài đặt thông dụng là mỗi lần gọi `iterator()` sẽ tạo một đối tượng iterator mới. Mỗi đối tượng giữ trạng thái của chính nó, còn dữ liệu nền vẫn do tập hợp quản lý.

## 3. Ví dụ: hai iterator tiến độc lập

Lớp `Shelf` dưới đây lưu một danh sách sách không thay đổi sau khi được tạo. Mỗi lần gọi `iterator()`, lớp trả về iterator của danh sách, và iterator đó có con trỏ riêng. Ví dụ dùng `List.copyOf`, có từ Java 10, để tạo danh sách bất biến từ dữ liệu đầu vào.

```java
import java.util.Collection;
import java.util.Iterator;
import java.util.List;

final class Shelf implements Iterable<String> {
    private final List<String> books;

    Shelf(Collection<String> books) {
        this.books = List.copyOf(books);
    }

    @Override
    public Iterator<String> iterator() {
        return books.iterator();
    }
}
```

Hai iterator có thể được sử dụng xen kẽ:

```java
Shelf shelf = new Shelf(List.of("Dune", "Solaris", "Neuromancer"));

Iterator<String> first = shelf.iterator();
Iterator<String> second = shelf.iterator();

System.out.println(first.next());  // Dune
System.out.println(first.next());  // Solaris
System.out.println(second.next()); // Dune
System.out.println(second.next()); // Solaris
System.out.println(first.next());  // Neuromancer
```

Kết quả cho thấy `first` đã đọc đến `Neuromancer`, trong khi `second` mới đọc đến `Solaris`. Lời gọi `next()` trên `first` không làm thay đổi vị trí của `second`. Cả hai cùng đọc danh sách `books`, nhưng mỗi đối tượng iterator giữ tiến độ riêng.

Có thể biểu diễn tiến độ sau từng thao tác như sau:

| Thao tác vừa thực hiện | `first` sẽ đọc tiếp | `second` sẽ đọc tiếp |
|---|---|---|
| Tạo cả hai iterator | `Dune` | `Dune` |
| `first.next()` | `Solaris` | `Dune` |
| `first.next()` | `Neuromancer` | `Dune` |
| `second.next()` | `Neuromancer` | `Solaris` |
| `second.next()` | `Neuromancer` | Hết phần tử |

Bảng này mô tả vị trí đọc tiếp theo, không phải một bản sao dữ liệu riêng cho từng iterator.

## 4. Nhiều iterator giúp lồng các vòng duyệt

Một trường hợp dễ thấy là vòng lặp lồng nhau. Với một đối tượng `Iterable` có thể tạo iterator mới, mỗi vòng `for-each` có iterator riêng:

```java
List<String> shelves = List.of("Khoa học", "Lịch sử");
Shelf shelf = new Shelf(List.of("Dune", "Solaris"));

for (String section : shelves) {
    for (String book : shelf) {
        System.out.println(section + ": " + book);
    }
}
```

Vòng lặp bên trong bắt đầu một lượt duyệt mới trên `shelf` mỗi khi vòng ngoài chuyển sang khu vực tiếp theo. Vì vậy, cả hai khu vực đều có thể duyệt từ cuốn đầu tiên. Nếu `Shelf.iterator()` trả về một iterator dùng chung đã được tạo từ trước, vòng lặp thứ hai có thể bắt đầu ở giữa danh sách hoặc không còn phần tử nào. Điều đó làm hỏng kỳ vọng thông thường khi sử dụng `Iterable` trong các vòng lặp lồng nhau.

Nhiều iterator cũng hữu ích khi các thành phần có vòng đời khác nhau. Ví dụ, một thành phần giao diện có thể tạm dừng sau vài lần gọi `next()` rồi tiếp tục sau đó; một thành phần xuất báo cáo vẫn có thể duyệt toàn bộ dữ liệu bằng iterator riêng.

## 5. Tránh dùng chung một iterator có trạng thái

Một lỗi thiết kế là lưu duy nhất một iterator trong tập hợp rồi trả về chính đối tượng đó ở mọi lần gọi `iterator()`:

```java
// Minh họa cách thiết kế có vấn đề; không dùng cho Iterable cần nhiều lượt duyệt.
private final Iterator<String> sharedIterator = books.iterator();

@Override
public Iterator<String> iterator() {
    return sharedIterator;
}
```

Ở thiết kế này, các bên nhận cùng một đối tượng. Nếu thành phần thứ nhất gọi `next()`, thành phần thứ hai cũng nhìn thấy con trỏ đã tiến. Lượt duyệt thứ hai không bắt đầu từ đầu, và các vòng lặp lồng nhau có thể bỏ sót dữ liệu.

Với một `Iterable` đại diện cho nguồn dữ liệu có thể duyệt lặp lại, cách thiết kế phù hợp là tạo iterator mới trong mỗi lần gọi `iterator()`. Nếu nguồn dữ liệu thực sự chỉ đọc được một lần, chẳng hạn một luồng dữ liệu tiêu thụ được, API nên thể hiện rõ tính chất một lần đó thay vì khiến người gọi nghĩ rằng có thể bắt đầu nhiều lượt duyệt độc lập.

## 6. Nhiều iterator không đồng nghĩa tập hợp được sao chép

Hãy xem hai iterator của cùng một `ArrayList`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(second.next()); // An
```

Hai iterator bắt đầu ở đầu danh sách. Tuy nhiên, cả hai cùng tham chiếu tới `names`. Nếu dữ liệu nền thay đổi, hành vi của từng iterator phụ thuộc vào hợp đồng của collection và iterator đó.

Với `ArrayList`, iterator là fail-fast theo hướng best-effort. Nếu một iterator thay đổi cấu trúc danh sách thông qua `remove()` của chính nó, iterator khác có thể phát hiện thay đổi cấu trúc ngoài lượt duyệt của mình và ném `ConcurrentModificationException` ở một thao tác tiếp theo. Thao tác `hasNext()` không nhất thiết là nơi phát hiện thay đổi; không nên dựa vào việc một lời gọi cụ thể chắc chắn ném ngoại lệ. Tài liệu Java cũng nhấn mạnh fail-fast không phải cơ chế đồng bộ và không thể bảo đảm phát hiện mọi sửa đổi đồng thời.

Quy tắc thực hành:

- Không sửa đổi cấu trúc collection trực tiếp trong khi đang duyệt bằng iterator, trừ khi hợp đồng của collection cho phép.
- Nếu cần xóa phần tử qua một iterator thông thường và thao tác được hỗ trợ, dùng `remove()` của chính iterator đó sau một lần `next()` hợp lệ.
- Không giả định `remove()` trên iterator thứ nhất sẽ cập nhật trạng thái nội bộ của iterator thứ hai.
- Kiểm tra tài liệu của kiểu collection khi cần biết iterator là fail-fast, snapshot hay weakly consistent.

## 7. Chia sẻ iterator giữa các luồng

Mỗi iterator có con trỏ riêng không làm cho đối tượng tập hợp nền trở nên an toàn khi nhiều luồng truy cập. Có hai vấn đề cần xem xét riêng:

1. **Trạng thái iterator:** nếu hai luồng cùng gọi `next()` trên một iterator duy nhất, chúng đang tranh chấp trên cùng trạng thái con trỏ. Không nên chia sẻ một iterator có trạng thái giữa nhiều luồng nếu API không cam kết hỗ trợ việc đó.
2. **Dữ liệu tập hợp:** hai iterator khác nhau vẫn có thể cùng đọc một collection có thể thay đổi. Việc một luồng sửa dữ liệu trong khi luồng khác duyệt có thể gây lỗi hoặc kết quả không nhất quán tùy hợp đồng collection.

Một số cách xử lý phổ biến:

- **Dữ liệu bất biến:** tạo một snapshot bất biến rồi chia sẻ snapshot đó; mỗi luồng tạo iterator riêng trên snapshot. Ví dụ `Shelf` ở trên dùng `List.copyOf`.
- **Đồng bộ hóa:** dùng cùng một cơ chế khóa cho cả thao tác duyệt và thao tác sửa dữ liệu nếu ứng dụng yêu cầu một góc nhìn nhất quán.
- **Collection đồng thời:** chọn kiểu dữ liệu có hợp đồng duyệt phù hợp với ứng dụng. Một số iterator của collection đồng thời có tính chất weakly consistent, nghĩa là chúng có thể phản ánh một phần thay đổi phát sinh sau khi iterator được tạo, theo quy tắc của collection cụ thể.
- **Snapshot theo yêu cầu:** sao chép dữ liệu tại thời điểm bắt đầu công việc nếu cần một lượt duyệt ổn định và chấp nhận chi phí bộ nhớ, thời gian sao chép.

Không có một lựa chọn duy nhất phù hợp cho mọi ứng dụng. Quyết định phụ thuộc vào việc dữ liệu có được phép thay đổi trong lúc đọc, có cần nhìn thấy thay đổi mới hay không và chi phí tạo snapshot có chấp nhận được không.

## 8. Mỗi iterator có thể mang một chiến lược duyệt riêng

Các iterator độc lập không nhất thiết phải duyệt theo cùng một cách. Một tập hợp có thể cung cấp nhiều phương thức tạo iterator để phục vụ các mục đích khác nhau, chẳng hạn:

- Iterator tiến duyệt từ đầu đến cuối.
- Iterator lùi duyệt từ cuối về đầu, nếu cấu trúc dữ liệu hỗ trợ.
- Iterator lọc chỉ trả về phần tử thỏa điều kiện.
- Iterator phân trang chỉ tải hoặc phát ra một nhóm phần tử tại một thời điểm.

Mỗi chiến lược cần giữ trạng thái riêng. Ví dụ, iterator lọc có thể giữ phần tử kế tiếp đã tìm thấy để `hasNext()` không phải làm mất phần tử đó; iterator phân trang có thể giữ số trang và vị trí trong trang hiện tại. Chi tiết này được ẩn sau giao diện iterator, giúp client sử dụng các cách duyệt khác nhau mà không phụ thuộc vào cách lưu trữ.

Khi tạo nhiều iterator với chiến lược khác nhau trên cùng dữ liệu có thể thay đổi, cần xác định rõ liệu các iterator nhìn thấy cùng một phiên bản dữ liệu hay mỗi iterator dùng snapshot riêng. Đây là một phần của hợp đồng API, không nên để người dùng phải đoán.

## 9. Kiểm thử tính độc lập của các iterator

Một iterator có thể hoạt động đúng khi được dùng riêng lẻ nhưng vẫn có lỗi khi nhiều client cùng duyệt. Vì vậy, cần kiểm thử sự độc lập giữa các lượt duyệt, bên cạnh kiểm thử `hasNext()` và `next()` thông thường.

Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShelfTest {
    @Test
    void iteratorsKeepIndependentPositions() {
        Shelf shelf = new Shelf(List.of("Dune", "Solaris", "Neuromancer"));
        Iterator<String> first = shelf.iterator();
        Iterator<String> second = shelf.iterator();

        assertEquals("Dune", first.next());
        assertEquals("Solaris", first.next());

        // Iterator thứ hai vẫn bắt đầu từ phần tử đầu tiên.
        assertEquals("Dune", second.next());

        // Tiến độ của iterator thứ nhất không bị thay đổi bởi iterator thứ hai.
        assertEquals("Neuromancer", first.next());
        assertEquals("Solaris", second.next());
        assertFalse(first.hasNext());
    }
}
```

Các trường hợp nên có trong bộ kiểm thử:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Tạo hai iterator liên tiếp | Cả hai bắt đầu theo hợp đồng của tập hợp. |
| Tiến iterator thứ nhất nhiều lần | Con trỏ iterator thứ hai không tự tiến. |
| Tiến xen kẽ hai iterator | Mỗi iterator trả về đúng thứ tự và không bỏ phần tử do iterator kia đọc. |
| Lồng hai vòng `for-each` | Mỗi vòng trong bắt đầu một lượt duyệt mới như mong đợi. |
| Tạo iterator khi collection rỗng | Hành vi kết thúc tuân theo hợp đồng, thường là `hasNext()` trả `false`. |
| Sửa cấu trúc collection khi đang duyệt | Hành vi phù hợp với hợp đồng cụ thể; không giả định mọi iterator đều phản ứng giống nhau. |
| Nhiều luồng đọc cùng nguồn | Cơ chế chia sẻ dữ liệu và đồng bộ đáp ứng yêu cầu nhất quán của ứng dụng. |

## Ghi nhớ

- Mỗi lượt duyệt cần một iterator có trạng thái riêng; nhiều iterator có thể cùng đọc một tập hợp.
- `iterator()` thường nên tạo iterator mới để hỗ trợ các lượt duyệt độc lập và vòng lặp lồng nhau.
- Con trỏ độc lập không có nghĩa dữ liệu được sao chép. Thay đổi trên collection nền có thể ảnh hưởng đến các iterator khác theo hợp đồng của collection.
- Không chia sẻ một iterator có trạng thái giữa nhiều luồng nếu nó không được thiết kế để hỗ trợ truy cập đồng thời.
- Kiểm thử bằng cách tạo ít nhất hai iterator, tiến chúng xen kẽ và xác nhận vị trí của iterator này không làm thay đổi vị trí của iterator kia.
