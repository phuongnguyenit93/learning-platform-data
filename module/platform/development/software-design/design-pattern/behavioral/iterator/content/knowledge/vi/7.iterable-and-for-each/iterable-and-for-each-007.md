# Phân biệt nguồn có thể duyệt lại với iterator chỉ tiến một lượt

Trong chương **`Iterable<T>`, vòng lặp `for-each` và tái sử dụng lượt duyệt** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta cần phân biệt hai thứ thường bị nhầm lẫn: nguồn dữ liệu có thể tạo nhiều lượt duyệt và đối tượng iterator đang giữ trạng thái của một lượt duyệt cụ thể. Mẫu Iterator tách cách lấy phần tử khỏi cách lưu trữ; hiểu rõ ranh giới này giúp chọn đúng kiểu API cho danh sách có thể đọc lại, cursor đọc file, kết quả truy vấn hoặc luồng dữ liệu chỉ tiêu thụ một lần.

## 1. `Iterable<T>` là nguồn cung cấp iterator

Trong Java, `Iterable<T>` biểu diễn một đối tượng có thể cung cấp một iterator thông qua phương thức `iterator()`:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
}
```

Một đối tượng `Iterable` thường đại diện cho một tập hợp hoặc nguồn dữ liệu. Client yêu cầu iterator khi muốn bắt đầu một lượt duyệt. Với các collection thông dụng như `List`, mỗi lần gọi `iterator()` sẽ tạo một iterator mới, bắt đầu ở đầu danh sách và có trạng thái con trỏ riêng.

```java
List<String> names = List.of("An", "Bình", "Chi");

Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // An
```

`first` đã tiến qua hai phần tử nhưng `second` vẫn bắt đầu từ `An`. Cả hai iterator cùng đọc một danh sách, song mỗi iterator giữ trạng thái riêng. Tạo iterator mới không đồng nghĩa sao chép danh sách; nó chỉ tạo một lượt duyệt mới trên nguồn dữ liệu đó.

Với nguồn dữ liệu có thể duyệt lại, mỗi lần gọi `iterator()` cần cung cấp một iterator mới hoặc một cursor mới có trạng thái bắt đầu phù hợp. Đó là điều giúp client có thể duyệt nhiều lần, lồng vòng lặp hoặc cho nhiều thành phần theo dõi tiến độ riêng.

## 2. `Iterator<T>` là cursor của một lượt duyệt

`Iterator<T>` giữ trạng thái của một lượt duyệt cụ thể. Các thao tác quan trọng là:

- `hasNext()` kiểm tra còn phần tử tiếp theo hay không.
- `next()` trả về phần tử kế tiếp và tiến trạng thái iterator.
- `remove()` là thao tác tùy chọn để xóa phần tử được trả về gần nhất bởi `next()`.

Khi một iterator đã đi qua tất cả phần tử, nó ở trạng thái kết thúc. Giao diện `Iterator` không có thao tác chuẩn để đặt con trỏ về đầu. Gọi `hasNext()` tiếp tục trả về `false`; gọi `next()` tiếp tục ném `NoSuchElementException`.

```java
Iterator<String> cursor = names.iterator();

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}

System.out.println(cursor.hasNext()); // false
// cursor.next() lúc này ném NoSuchElementException.
```

Nếu muốn bắt đầu lại trên một nguồn có thể duyệt lại, hãy yêu cầu iterator mới từ nguồn:

```java
Iterator<String> anotherCursor = names.iterator();
System.out.println(anotherCursor.next()); // An
```

Không thể đặt lại `cursor` cũ bằng cách gọi `iterator()` trên chính nó; `iterator()` là phương thức của đối tượng `Iterable`, còn `cursor` là đối tượng `Iterator`.

## 3. Nguồn có thể duyệt lại và cursor một lượt khác nhau thế nào?

| Đặc điểm | Nguồn có thể duyệt lại | Iterator một lượt |
|---|---|---|
| Đại diện cho | Tập hợp hoặc nguồn có thể tạo lượt đọc mới | Tiến độ của một lượt đọc cụ thể |
| Điểm bắt đầu | Có thể yêu cầu iterator mới để bắt đầu lại | Bắt đầu tại trạng thái hiện tại của cursor |
| Trạng thái | Thường không lưu một con trỏ duyệt duy nhất dùng chung | Có con trỏ và trạng thái riêng |
| Nhiều lượt duyệt | Có thể tạo nhiều iterator, tùy hợp đồng nguồn | Một iterator chỉ tiến theo lượt của nó |
| Ví dụ | `List`, tập hợp bất biến, cấu trúc dữ liệu trong bộ nhớ | Một đối tượng `Iterator`, cursor file hoặc kết quả đang đọc tuần tự |

Điểm mấu chốt là iterator có thể chỉ tiến một lượt ngay cả khi nguồn của nó có thể được duyệt lại. Ví dụ, một `List` có thể cung cấp nhiều iterator; mỗi iterator sau khi dùng hết không quay lại đầu, nhưng ta có thể gọi `list.iterator()` lần nữa để bắt đầu một lượt mới.

Ngược lại, một nguồn như cursor đọc dữ liệu từ kết nối hoặc một luồng sự kiện có thể không thể phát lại dữ liệu cũ. Khi phần tử đã được tiêu thụ, nguồn có thể chỉ tiếp tục từ vị trí mới. Muốn phát lại, ứng dụng phải có cơ chế riêng như lưu snapshot, đọc lại nguồn gốc hoặc tạo một phiên truy vấn mới.

## 4. Cài đặt một `Iterable` có thể duyệt nhiều lần

Ví dụ sau bọc một danh sách bất biến. Mỗi lần gọi `iterator()` sẽ lấy iterator mới từ danh sách nội bộ:

```java
import java.util.Collection;
import java.util.Iterator;
import java.util.List;

final class ReusableNames implements Iterable<String> {
    private final List<String> values;

    ReusableNames(Collection<String> values) {
        this.values = List.copyOf(values);
    }

    @Override
    public Iterator<String> iterator() {
        return values.iterator();
    }
}
```

Client có thể duyệt nhiều lần:

```java
ReusableNames names = new ReusableNames(List.of("An", "Bình", "Chi"));

for (String name : names) {
    System.out.println(name);
}

for (String name : names) {
    System.out.println(name);
}
```

Cả hai vòng lặp đều bắt đầu từ `An`, vì mỗi vòng yêu cầu một iterator mới. `List.copyOf` tạo một bản sao bất biến của các phần tử tham chiếu trong danh sách đầu vào; nó không tự sao chép sâu các đối tượng phần tử. Trong ví dụ với `String`, điều này phù hợp vì `String` là bất biến.

## 5. Vòng lặp `for-each` sử dụng `Iterable`

Với đối tượng triển khai `Iterable<T>`, Java cho phép dùng vòng lặp `for-each`:

```java
for (String name : names) {
    System.out.println(name);
}
```

Về ý tưởng, trình biên dịch chuyển vòng lặp này thành thao tác lấy iterator, kiểm tra `hasNext()` và gọi `next()`:

```java
for (Iterator<String> iterator = names.iterator(); iterator.hasNext(); ) {
    String name = iterator.next();
    System.out.println(name);
}
```

Đoạn mã thứ hai làm rõ rằng mỗi lần thực hiện vòng lặp, `iterator()` được gọi một lần để lấy cursor cho vòng đó. Khi vòng lặp kết thúc, iterator tương ứng đã được tiêu thụ. Một vòng `for-each` tiếp theo chỉ bắt đầu lại từ đầu nếu `names.iterator()` cung cấp iterator mới.

Vòng lặp `for-each` cũng hỗ trợ mảng Java, nhưng mảng không triển khai `Iterable`. Trình biên dịch xử lý mảng bằng chỉ số; vì vậy không nên suy ra rằng mọi đối tượng có thể dùng với `for-each` đều là `Iterable`.

`Iterator` tự nó cũng không phải mục tiêu trực tiếp của `for-each`. Nếu chỉ có một iterator, hãy dùng vòng `while` với `hasNext()` và `next()`, hoặc bọc nguồn trong một `Iterable` với hợp đồng được xác định rõ.

## 6. Một `Iterable` trả về cùng iterator sẽ có hành vi một lượt

Hãy xem cách cài đặt sau:

```java
final class OneShotNames implements Iterable<String> {
    private final Iterator<String> cursor;

    OneShotNames(Collection<String> values) {
        this.cursor = values.iterator();
    }

    @Override
    public Iterator<String> iterator() {
        return cursor;
    }
}
```

Đối tượng này trả về cùng một cursor trong mọi lần gọi `iterator()`. Vòng lặp đầu tiên tiêu thụ cursor. Vòng lặp thứ hai nhận lại chính cursor đã ở cuối, nên không in phần tử nào:

```java
OneShotNames source = new OneShotNames(List.of("An", "Bình"));

for (String name : source) {
    System.out.println(name); // An, Bình
}

for (String name : source) {
    System.out.println(name); // Không có phần tử
}
```

Đây là một API dễ gây bất ngờ vì kiểu `Iterable` thường khiến client kỳ vọng có thể yêu cầu lượt duyệt mới. Nếu nguồn thực sự chỉ dùng được một lần, cần thể hiện điều đó rõ ràng trong tên, tài liệu và hợp đồng API. Một cách đơn giản là trả trực tiếp `Iterator<T>` từ phương thức tạo cursor, để người gọi hiểu rằng họ đang nhận một lượt duyệt cụ thể.

Nếu buộc phải biểu diễn nguồn một lượt bằng `Iterable`, có thể kiểm tra lần yêu cầu thứ hai và ném ngoại lệ thay vì âm thầm trả về cursor đã cạn:

```java
final class ExplicitOneShot<T> implements Iterable<T> {
    private final Iterator<T> cursor;
    private boolean claimed;

    ExplicitOneShot(Iterator<T> cursor) {
        this.cursor = cursor;
    }

    @Override
    public Iterator<T> iterator() {
        if (claimed) {
            throw new IllegalStateException("Nguồn này chỉ hỗ trợ một lượt duyệt");
        }

        claimed = true;
        return cursor;
    }
}
```

Đây là ví dụ minh họa cho hợp đồng một lượt, không phải một collection dùng chung an toàn cho nhiều luồng. Biến `claimed` cần được đồng bộ nếu nhiều luồng có thể cùng yêu cầu iterator. Trong thiết kế API mới, nếu chỉ cung cấp một cursor, trả về `Iterator<T>` trực tiếp thường diễn đạt ý định rõ hơn.

## 7. Tái duyệt không đồng nghĩa với snapshot hoặc an toàn đồng thời

Việc mỗi lần gọi `iterator()` tạo iterator mới chỉ nói về trạng thái cursor. Nó không tự đảm bảo dữ liệu nền bất biến, không bảo đảm hai iterator nhìn thấy cùng một phiên bản dữ liệu và không làm collection an toàn khi nhiều luồng cùng sửa đổi.

Ví dụ, `ArrayList` thường tạo iterator độc lập cho mỗi lần gọi `iterator()`, nhưng iterator của nó là fail-fast theo hướng best-effort. Nếu cấu trúc danh sách bị sửa đổi ngoài iterator trong khi duyệt, thao tác tiếp theo có thể ném `ConcurrentModificationException`. Cơ chế này giúp phát hiện một số lỗi lập trình; nó không phải cơ chế khóa và không bảo đảm phát hiện mọi thay đổi đồng thời.

Nếu cần nhiều lượt duyệt ổn định, có thể tạo snapshot trước:

```java
List<String> snapshot = List.copyOf(mutableNames);

for (String name : snapshot) {
    // Lượt duyệt trên snapshot.
}

for (String name : snapshot) {
    // Một iterator mới trên cùng snapshot.
}
```

Snapshot này không phản ánh các thay đổi sau thời điểm tạo. Nếu cần quan sát dữ liệu mới, hãy tạo snapshot mới hoặc dùng cấu trúc dữ liệu có hợp đồng đồng thời phù hợp. Một số collection đồng thời cung cấp iterator weakly consistent; cần đọc tài liệu của collection cụ thể để biết iterator nhìn thấy thay đổi theo cách nào.

## 8. Chọn kiểu API theo vòng đời dữ liệu

| Tình huống | API phù hợp | Lý do |
|---|---|---|
| Danh sách trong bộ nhớ cần duyệt nhiều lần | `Iterable<T>` hoặc `Collection<T>` | Mỗi lượt có thể lấy iterator mới. |
| Một lượt xử lý tuần tự trong một phương thức | `Iterator<T>` | API diễn đạt rõ cursor có trạng thái. |
| Đọc một luồng sự kiện hoặc cursor đang mở | Iterator hoặc API cursor chuyên biệt | Dữ liệu được tiêu thụ theo tiến độ, có thể không phát lại được. |
| Cần lặp lại thao tác đọc nguồn ngoài | Nhà cung cấp tạo nguồn mới, ví dụ `Supplier<Stream<T>>` | Mỗi lần gọi nhà cung cấp tạo một phiên đọc mới theo hợp đồng. |
| Cần nhiều lượt duyệt cùng một phiên bản dữ liệu | Snapshot bất biến triển khai `Iterable<T>` | Mỗi lượt có iterator mới trên dữ liệu ổn định. |

Java `Stream<T>` cũng là một abstraction dùng một lần: sau khi một thao tác terminal đã tiêu thụ stream, không thể dùng lại chính stream đó cho một pipeline khác. Nếu cần chạy lại pipeline, hãy tạo stream mới từ nguồn hoặc dùng một nhà cung cấp tạo stream mới, thay vì lưu một stream đã tiêu thụ.

## 9. Kiểm thử khả năng duyệt lại

Kiểm thử nên xác nhận cả hai trường hợp: nguồn có thể tạo lượt duyệt mới và iterator riêng lẻ không tự quay lại đầu.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReusableNamesTest {
    @Test
    void eachIteratorStartsAtTheBeginning() {
        ReusableNames names = new ReusableNames(List.of("An", "Bình"));
        Iterator<String> first = names.iterator();
        Iterator<String> second = names.iterator();

        assertEquals("An", first.next());
        assertEquals("Bình", first.next());
        assertFalse(first.hasNext());

        assertEquals("An", second.next());
        assertEquals("Bình", second.next());
        assertFalse(second.hasNext());
    }

    @Test
    void enhancedForCanTraverseReusableSourceTwice() {
        ReusableNames names = new ReusableNames(List.of("An", "Bình"));
        List<String> firstPass = new java.util.ArrayList<>();
        List<String> secondPass = new java.util.ArrayList<>();

        for (String name : names) {
            firstPass.add(name);
        }
        for (String name : names) {
            secondPass.add(name);
        }

        assertEquals(List.of("An", "Bình"), firstPass);
        assertEquals(firstPass, secondPass);
    }

    @Test
    void oneShotIterableRejectsASecondIteratorRequest() {
        ExplicitOneShot<String> source = new ExplicitOneShot<>(
            List.of("An", "Bình").iterator()
        );

        Iterator<String> cursor = source.iterator();
        assertEquals("An", cursor.next());
        assertEquals("Bình", cursor.next());
        assertFalse(cursor.hasNext());

        assertThrows(IllegalStateException.class, source::iterator);
    }
}
```

Trong đoạn kiểm thử, `ReusableNames` và `ExplicitOneShot` là hai lớp đã được định nghĩa ở các phần trước. Kiểm thử thứ nhất xác nhận hai cursor có tiến độ riêng. Kiểm thử thứ hai xác nhận `for-each` bắt đầu một lượt mới khi nguồn cung cấp iterator mới. Kiểm thử cuối xác nhận nguồn một lượt báo lỗi rõ ràng khi client yêu cầu cursor lần thứ hai.

## 10. Checklist khi thiết kế nguồn có thể duyệt

- Xác định dữ liệu có thể được đọc lại hay chỉ được tiêu thụ một lần.
- Nếu nguồn có thể duyệt lại, mỗi lần gọi `iterator()` phải cung cấp một cursor mới bắt đầu theo hợp đồng đã công bố.
- Không lưu một iterator đã dùng làm trạng thái duy nhất rồi trả về cho mọi client nếu muốn hỗ trợ nhiều lượt duyệt.
- Nếu chỉ cung cấp một cursor, cân nhắc trả trực tiếp `Iterator<T>` và mô tả vòng đời của nó.
- Giải thích rõ dữ liệu có thể thay đổi trong lúc duyệt hay không và iterator nhìn thấy thay đổi theo quy tắc nào.
- Kiểm thử hai iterator độc lập, hai vòng `for-each`, iterator đã cạn và hành vi yêu cầu lượt duyệt thứ hai.

## Ghi nhớ

`Iterable<T>` là điểm để yêu cầu một iterator; `Iterator<T>` là cursor có trạng thái của một lượt duyệt. Một iterator đã cạn không tự quay lại đầu. Nguồn có thể duyệt lại cung cấp iterator mới khi được yêu cầu, còn nguồn một lượt cần công bố rõ tính chất tiêu thụ của nó. Vòng `for-each` lấy iterator từ `Iterable` cho mỗi lần thực hiện, vì vậy khả năng duyệt lại phụ thuộc vào cách nguồn cài đặt `iterator()` và hợp đồng mà nguồn cam kết.
