# Truy cập tuần tự theo giao thức và thứ tự do iterator quy định

Khi một chương trình cần xử lý từng phần tử của một tập dữ liệu, mã sử dụng thường chỉ cần biết **phần tử tiếp theo là gì** và **khi nào việc duyệt kết thúc**. Nó không nhất thiết phải biết dữ liệu đang được lưu trong mảng, danh sách liên kết, cây hay một cấu trúc khác. Mẫu Iterator tạo ra ranh giới đó: đối tượng nguồn cung cấp một bộ duyệt, còn mã khách hàng dùng một giao thức thống nhất để lấy lần lượt các phần tử.

Giao thức chỉ mô tả cách yêu cầu phần tử kế tiếp. Thứ tự mà các phần tử xuất hiện được quyết định bởi iterator cụ thể do nguồn dữ liệu cung cấp. Vì vậy, muốn hiểu đúng một vòng lặp, ta cần xem cả hai điều: giao thức duyệt hoạt động ra sao và nguồn dữ liệu cam kết thứ tự nào.

Sau bài học này, bạn có thể:

- Mô tả trạng thái và hợp đồng của `Iterator` qua `hasNext()` và `next()`.
- Phân biệt `Iterable`, `Iterator` và `ListIterator` trong Java.
- Xác định thứ tự duyệt được bảo đảm bởi kiểu collection, thay vì suy đoán từ cách nó đang được cài đặt.
- Chọn cách xử lý phù hợp khi collection thay đổi trong lúc duyệt hoặc được nhiều luồng truy cập.
- Kiểm thử các trường hợp biên như nguồn rỗng, iterator đã cạn và thao tác xóa không hợp lệ.

## 1. Truy cập tuần tự là một giao thức

Hãy tưởng tượng một ứng dụng cần in các mã đơn hàng. Nếu mã ứng dụng phải biết dữ liệu nằm ở chỉ số nào, cách lần theo nút kế tiếp hoặc cách đi qua các nhánh của cây, nó sẽ phụ thuộc vào cấu trúc lưu trữ. Khi cấu trúc thay đổi, phần xử lý đơn hàng cũng có thể phải thay đổi theo.

Iterator thay thế sự phụ thuộc đó bằng một giao thức nhỏ:

| Thao tác | Ý nghĩa | Quy tắc cần nhớ |
| --- | --- | --- |
| `hasNext()` | Kiểm tra còn phần tử để đọc hay không | Không tiêu thụ hoặc di chuyển qua phần tử kế tiếp |
| `next()` | Trả về phần tử kế tiếp trong thứ tự duyệt | Tiến trạng thái của iterator đúng một phần tử |
| `remove()` | Xóa phần tử vừa được trả về, nếu được hỗ trợ | Là thao tác tùy chọn và có quy tắc trạng thái riêng |

Một vòng duyệt điển hình có dạng:

```java
Iterator<Order> iterator = orders.iterator();

while (iterator.hasNext()) {
    Order order = iterator.next();
    process(order);
}
```

`hasNext()` cho biết có thể gọi `next()` hay không. `next()` lấy phần tử hiện tại của lượt duyệt rồi chuyển iterator đến vị trí kế tiếp. Khi không còn phần tử, `hasNext()` trả về `false`; nếu vẫn gọi `next()`, iterator phải báo `NoSuchElementException` theo hợp đồng của Java.

Có thể hình dung trạng thái cơ bản như sau:

```text
Trước phần tử đầu tiên
        |
        | hasNext() == true
        v
   Có phần tử kế tiếp -- next() --> Trả phần tử và tiến một bước
        |                                  |
        | hasNext() == false               | lặp lại
        v                                  |
      Đã cạn <-----------------------------+
        |
        | next()
        v
 NoSuchElementException
```

Việc gọi `hasNext()` nhiều lần liên tiếp phải cho cùng một câu trả lời nếu nguồn dữ liệu không thay đổi theo cách ảnh hưởng đến iterator. Các lần gọi đó không được làm mất phần tử. Đây là điểm quan trọng khi mã khách hàng kiểm tra điều kiện ở nhiều nơi trước khi gọi `next()`.

Iterator không dùng một giá trị đặc biệt như `null` để báo hết dữ liệu. `null` có thể là một phần tử hợp lệ trong một số collection; trạng thái kết thúc được biểu diễn bằng `hasNext()` và ngoại lệ khi gọi `next()` sau khi đã cạn.

## 2. `Iterable` cung cấp iterator, `Iterator` thực hiện việc duyệt

Trong Java, hai interface này có trách nhiệm khác nhau:

- `Iterable<T>` biểu diễn một nguồn có thể cung cấp iterator thông qua `iterator()`.
- `Iterator<T>` biểu diễn một lượt duyệt cụ thể, giữ trạng thái hiện tại và cung cấp các thao tác lấy phần tử.

Một collection như `List` hoặc `Set` thường triển khai `Iterable`, nên có thể gọi `iterator()` hoặc dùng vòng lặp `for-each`. Bản thân `Iterator` không phải collection và không phải nơi lưu toàn bộ dữ liệu; nó là đối tượng điều khiển tiến trình duyệt.

Ví dụ sau tạo một nguồn số nguyên trong khoảng nửa mở `[batDau, ketThuc)`. Iterator trả các số theo thứ tự tăng dần và chỉ giữ giá trị kế tiếp cần trả về.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SoNguyenTrongKhoang implements Iterable<Integer> {
    private final int batDau;
    private final int ketThuc;

    public SoNguyenTrongKhoang(int batDau, int ketThuc) {
        if (ketThuc < batDau) {
            throw new IllegalArgumentException(
                "ketThuc phai lon hon hoac bang batDau"
            );
        }
        this.batDau = batDau;
        this.ketThuc = ketThuc;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int hienTai = batDau;

            @Override
            public boolean hasNext() {
                return hienTai < ketThuc;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return hienTai++;
            }
        };
    }
}
```

Sử dụng nguồn này bằng `for-each`:

```java
for (int so : new SoNguyenTrongKhoang(3, 7)) {
    System.out.println(so);
}
```

Kết quả là `3`, `4`, `5`, `6`. Khoảng có hai đầu bằng nhau là nguồn rỗng; ví dụ `new SoNguyenTrongKhoang(5, 5)` không trả về phần tử nào. Đầu mút `ketThuc` không thuộc kết quả.

Vòng `for-each` trên một đối tượng `Iterable` về bản chất sử dụng iterator: lấy iterator một lần, kiểm tra `hasNext()`, rồi gọi `next()` cho mỗi lượt. Vì vậy, dùng `for-each` không bỏ qua giao thức Iterator; cú pháp này chỉ giúp mã ngắn và dễ đọc hơn.

Ví dụ triển khai cũng cho thấy ba nguyên tắc khi tự viết iterator:

1. **Giữ trạng thái tối thiểu cần thiết.** Ví dụ chỉ cần biết số nguyên tiếp theo.
2. **Không thay đổi trạng thái trong `hasNext()`.** Việc kiểm tra còn dữ liệu không được làm tiêu thụ dữ liệu.
3. **Kiểm tra điều kiện trước khi trả phần tử.** Khi đã cạn, `next()` ném `NoSuchElementException` thay vì trả một giá trị giả.

Mỗi lần gọi `iterator()` trong ví dụ tạo một đối tượng iterator mới với trạng thái riêng, nên có thể duyệt nguồn từ đầu nhiều lần. Đây là hành vi do lớp này thiết kế; với nguồn dữ liệu đặc biệt, chẳng hạn một luồng chỉ đọc được một lần, không nên mặc định rằng mọi lần gọi `iterator()` đều tạo ra một lượt duyệt độc lập. Hãy xem hợp đồng của nguồn dữ liệu cụ thể.

## 3. Thứ tự duyệt do iterator của nguồn dữ liệu quy định

Giao diện `Iterator` quy định cách lấy phần tử kế tiếp, nhưng không tự đặt ra thứ tự cho mọi collection. Thứ tự được xác định bởi iterator mà collection trả về và hợp đồng của kiểu collection đó.

| Nguồn dữ liệu trong Java | Thứ tự duyệt thường được bảo đảm |
| --- | --- |
| `ArrayList` | Theo thứ tự chỉ số, từ phần tử ở vị trí 0 trở đi |
| `LinkedList` | Theo thứ tự các phần tử trong danh sách |
| `LinkedHashSet` | Theo thứ tự chèn được duy trì bởi cấu trúc này |
| `TreeSet` | Theo thứ tự tự nhiên hoặc comparator được cấu hình |
| `HashSet` | Không có cam kết thứ tự duyệt ổn định |
| `HashMap.entrySet()` | Không có cam kết thứ tự duyệt ổn định của `HashMap` |
| `TreeMap.entrySet()` | Theo thứ tự khóa của comparator hoặc thứ tự tự nhiên |
| `LinkedHashMap.entrySet()` | Theo thứ tự liên kết được cấu hình, thường là thứ tự chèn hoặc thứ tự truy cập |

Ví dụ, nếu cần xử lý các mục theo thứ tự người dùng thêm vào, `LinkedHashSet` thể hiện yêu cầu đó rõ ràng hơn `HashSet`. Nếu cần sắp xếp theo khóa, `TreeSet` hoặc `TreeMap` có thể phù hợp. Nếu chỉ cần kiểm tra từng phần tử và không quan tâm thứ tự, `HashSet` có thể đáp ứng.

Không nên dựa vào kết quả quan sát được của `HashSet` hoặc `HashMap` trong một lần chạy để kết luận rằng thứ tự đó được bảo đảm. Thứ tự có thể thay đổi khi dữ liệu, dung lượng, cách băm hoặc phiên bản triển khai thay đổi. Nếu thứ tự là một phần của yêu cầu nghiệp vụ, hãy chọn collection có hợp đồng thứ tự phù hợp hoặc sắp xếp dữ liệu một cách tường minh trước khi xử lý.

Với `Map`, cần chọn góc nhìn muốn duyệt: `keySet()` cho khóa, `values()` cho giá trị hoặc `entrySet()` cho cặp khóa-giá trị. Thứ tự quan sát được vẫn phụ thuộc vào kiểu Map cụ thể.

Một lượt duyệt thường phản ánh thứ tự của iterator tại thời điểm và theo cách triển khai của nguồn đó. Không phải mọi iterator đều chụp một bản sao dữ liệu tại thời điểm tạo. Có iterator đọc trực tiếp cấu trúc đang tồn tại, có iterator chụp ảnh trạng thái, và có iterator cho phép quan sát thay đổi theo các quy tắc riêng. Vì thế, đừng suy ra chính sách nhất quán dữ liệu chỉ từ tên interface `Iterator`.

## 4. Duyệt danh sách theo hai chiều với `ListIterator`

`ListIterator<E>` mở rộng khả năng của `Iterator<E>` cho các danh sách. Ngoài `hasNext()` và `next()`, nó còn hỗ trợ `hasPrevious()`, `previous()`, truy vấn vị trí tương đối và một số thao tác cập nhật danh sách.

Ví dụ, chuẩn hóa tên trong một `List` ngay trong lúc duyệt:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> ten = new ArrayList<>(Arrays.asList(" An ", "Binh ", " Chi"));
ListIterator<String> iterator = ten.listIterator();

while (iterator.hasNext()) {
    String giaTri = iterator.next();
    iterator.set(giaTri.trim());
}

System.out.println(ten); // [An, Binh, Chi]
```

`set()` thay phần tử vừa được trả về. `ListIterator` cũng có thể đi lùi bằng `previous()` sau khi đã có vị trí thích hợp. `add()` chèn phần tử tại vị trí con trỏ; sau khi chèn, con trỏ nằm sau phần tử mới. `remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`, nếu thao tác được hỗ trợ.

Hãy dùng `Iterator` khi chỉ cần duyệt một chiều. Chọn `ListIterator` khi bài toán thật sự cần đi tới, đi lui hoặc cập nhật tại vị trí hiện tại của một danh sách. `ListIterator` không áp dụng cho mọi collection; nó là giao thức chuyên biệt cho `List`.

## 5. Thay đổi collection trong lúc duyệt

Một iterator thường gắn với trạng thái của nguồn dữ liệu. Nếu mã khác thay đổi cấu trúc nguồn khi lượt duyệt đang diễn ra, iterator có thể không còn hoạt động theo cách dự kiến.

Với nhiều collection thông thường như `ArrayList`, iterator có cơ chế **fail-fast**: nếu collection bị thay đổi cấu trúc ngoài iterator trong khi duyệt, một thao tác tiếp theo có thể ném `ConcurrentModificationException`. Thay đổi cấu trúc thường gồm thêm hoặc xóa phần tử; thay giá trị tại một vị trí có sẵn, chẳng hạn `ArrayList.set()`, không phải thay đổi cấu trúc.

Fail-fast là cơ chế phát hiện lỗi trong quá trình phát triển, không phải bảo đảm đồng bộ hóa. Java mô tả cơ chế này theo hướng best-effort: chương trình không được dựa vào việc ngoại lệ chắc chắn xuất hiện ở mọi tình huống sửa đổi. Ngoại lệ cũng có thể xảy ra khi chỉ một luồng sửa collection, nên từ “concurrent” trong tên ngoại lệ không có nghĩa là bắt buộc phải có nhiều luồng.

Nếu cần xóa phần tử ngay trong lúc duyệt, hãy dùng `Iterator.remove()` khi iterator hỗ trợ:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> ten = new ArrayList<>(Arrays.asList("An", "", "Binh", ""));
Iterator<String> iterator = ten.iterator();

while (iterator.hasNext()) {
    String giaTri = iterator.next();
    if (giaTri.trim().isEmpty()) {
        iterator.remove();
    }
}

System.out.println(ten); // [An, Binh]
```

`remove()` xóa phần tử mà lần gọi `next()` gần nhất trả về. Mỗi lần gọi `next()` chỉ cho phép một lần `remove()` tương ứng; gọi `remove()` trước lần `next()` đầu tiên hoặc gọi hai lần liên tiếp mà không có `next()` ở giữa sẽ vi phạm trạng thái và dẫn đến `IllegalStateException`. Một số iterator không hỗ trợ xóa và sẽ ném `UnsupportedOperationException`.

Khi cần thêm hoặc thay phần tử của danh sách trong lúc duyệt, cân nhắc `ListIterator.add()` và `ListIterator.set()`. Nếu thay đổi phức tạp, cách dễ kiểm soát hơn có thể là thu thập các thay đổi vào một danh sách phụ rồi áp dụng sau khi kết thúc lượt duyệt. Một lựa chọn khác là duyệt trên bản sao nếu yêu cầu nghiệp vụ cho phép xử lý một ảnh chụp dữ liệu.

## 6. Duyệt khi có nhiều luồng

Iterator không tự làm cho collection an toàn khi nhiều luồng cùng truy cập. Cần phân biệt ba câu hỏi:

1. Có thể đọc collection đồng thời hay không?
2. Nếu một luồng ghi trong khi luồng khác duyệt, iterator nhìn thấy những thay đổi nào?
3. Ứng dụng cần ảnh chụp nhất quán, dữ liệu mới nhất có thể, hay chỉ cần tránh lỗi truy cập?

Các collection thông thường như `ArrayList` không tự cung cấp bảo vệ cho việc đọc và ghi đồng thời. Nếu dùng collection được bọc bằng `Collections.synchronizedList`, mã duyệt phải tuân theo quy tắc đồng bộ hóa của wrapper; thông thường cần giữ khóa trên chính danh sách trong toàn bộ vòng lặp.

Một số collection đồng thời cung cấp chính sách iterator riêng:

- Iterator của `ConcurrentHashMap` là **weakly consistent**: có thể phản ánh một phần thay đổi xảy ra trong hoặc sau khi iterator được tạo, không nhất thiết là ảnh chụp tại một thời điểm duy nhất, và không dùng fail-fast theo cách của `HashMap` thông thường.
- Iterator của `CopyOnWriteArrayList` duyệt trên ảnh chụp mảng tại thời điểm iterator được tạo. Thay đổi về sau không xuất hiện trong lượt duyệt đó. Cách này hữu ích khi đọc nhiều và ghi ít, vì thao tác ghi phải tạo bản sao mảng.

Không có một chính sách iterator phù hợp cho mọi tình huống. Hãy chọn collection dựa trên tần suất đọc/ghi, yêu cầu nhất quán và chi phí bộ nhớ; sau đó đọc tài liệu của collection để hiểu chính xác iterator quan sát dữ liệu ra sao.

## 7. Kiểm thử hợp đồng và các trường hợp biên

Một bài kiểm thử iterator tốt cần xác nhận cả chuỗi phần tử lẫn quy tắc trạng thái. Với `SoNguyenTrongKhoang`, có thể dùng các kiểm tra sau (ví dụ theo phong cách JUnit 5):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SoNguyenTrongKhoangTest {
    @Test
    void duyetDungThuTuVaHasNextKhongTieuThuPhanTu() {
        Iterator<Integer> iterator =
            new SoNguyenTrongKhoang(2, 5).iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(Integer.valueOf(2), iterator.next());
        assertEquals(Integer.valueOf(3), iterator.next());
        assertEquals(Integer.valueOf(4), iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void khoangRongKhongCoPhanTu() {
        Iterator<Integer> iterator =
            new SoNguyenTrongKhoang(4, 4).iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Ngoài hai trường hợp trong ví dụ, hãy kiểm tra:

- Nguồn chỉ có một phần tử và nguồn có nhiều phần tử.
- Phần tử đầu và cuối đều xuất hiện đúng một lần, không bị bỏ sót hoặc lặp lại.
- Gọi `hasNext()` nhiều lần trước `next()` không làm thay đổi kết quả.
- Gọi `next()` sau khi iterator đã cạn tạo ra `NoSuchElementException`.
- Với iterator hỗ trợ xóa: xóa trước `next()` và xóa hai lần liên tiếp phải bị từ chối; xóa sau `next()` phải tác động đúng phần tử.
- Với collection có cam kết thứ tự, kết quả duyệt khớp thứ tự đó. Với collection không cam kết thứ tự, không viết kiểm thử phụ thuộc vào một thứ tự tình cờ.
- Nếu collection có thể bị sửa trong lúc duyệt, kiểm thử theo chính sách được tài liệu của collection cam kết; không coi `ConcurrentModificationException` là cơ chế khóa hay bảo đảm đồng bộ.

## 8. Lựa chọn và lỗi thường gặp

Iterator phù hợp khi thuật toán cần xử lý tuần tự, muốn tách cách duyệt khỏi cấu trúc lưu trữ hoặc muốn cung cấp một nguồn dữ liệu có thể duyệt mà không cần tạo sẵn toàn bộ kết quả. Nó cũng hữu ích khi việc tính phần tử tiếp theo có thể thực hiện từng bước.

Một số lỗi thường gặp và cách khắc phục:

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `next()` mà không kiểm tra còn phần tử | Có thể nhận `NoSuchElementException` | Dùng `hasNext()` làm điều kiện trước khi lấy phần tử |
| Làm thay đổi trạng thái trong `hasNext()` | Có thể bỏ qua hoặc tiêu thụ phần tử ngoài ý muốn | Chỉ kiểm tra trạng thái; tiến iterator trong `next()` |
| Giả định mọi collection có cùng thứ tự | Kết quả phụ thuộc vào kiểu collection hoặc triển khai | Xác định yêu cầu thứ tự và chọn collection có hợp đồng phù hợp |
| Sửa trực tiếp collection trong vòng lặp | Có thể phát sinh `ConcurrentModificationException` hoặc hành vi không được hỗ trợ | Dùng thao tác cập nhật của iterator, trì hoãn thay đổi hoặc dùng chính sách snapshot phù hợp |
| Dùng lại một iterator đã cạn cho lượt duyệt mới | Không có phần tử nào được trả về | Gọi `iterator()` để lấy lượt duyệt mới nếu nguồn hỗ trợ |
| Cho rằng fail-fast đồng nghĩa với thread-safe | Vẫn có thể xảy ra race condition và lỗi nhất quán | Dùng cơ chế đồng bộ hoặc collection đồng thời phù hợp |

Khi thiết kế một iterator riêng, hãy ghi rõ thứ tự phần tử, thời điểm nguồn dữ liệu được đọc, iterator có hỗ trợ `remove()` hay không và điều gì xảy ra nếu nguồn thay đổi. Những cam kết này giúp người dùng iterator viết được vòng lặp đúng mà không cần biết chi tiết nội bộ của cấu trúc lưu trữ.

## Bài tập vận dụng

1. Viết một lớp `ChuoiTheoThuTu` triển khai `Iterable<String>`, trả về các chuỗi theo đúng thứ tự được truyền vào. Đảm bảo `hasNext()` có thể được gọi nhiều lần mà không làm mất chuỗi.
2. Dùng `ListIterator` để duyệt một danh sách số nguyên từ cuối về đầu và tạo danh sách kết quả đảo ngược.
3. Tạo hai lượt iterator từ cùng một đối tượng `Iterable` tự cài đặt. Kiểm tra xem hai lượt duyệt có trạng thái độc lập hay không và giải thích vì sao đó là hành vi của lớp bạn viết.
4. Thử xóa một phần tử khỏi `ArrayList` bằng `list.remove(value)` trong vòng lặp iterator, sau đó so sánh với `iterator.remove()`. Giải thích vai trò của fail-fast và vì sao bài kiểm thử không nên phụ thuộc vào thời điểm chính xác ngoại lệ được ném.

Khi hoàn thành, bạn cần có khả năng trả lời hai câu hỏi cho bất kỳ vòng duyệt nào: **iterator tiến qua các phần tử bằng giao thức nào, và nguồn dữ liệu bảo đảm những phần tử đó xuất hiện theo thứ tự nào?** Hai câu trả lời này là cơ sở để đánh giá tính đúng đắn của việc truy cập tuần tự.
