# Phân biệt kết thúc lượt duyệt với phần tử có giá trị null

## Mục tiêu bài học

Trong Java, mẫu Iterator cho phép mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Để sử dụng đúng hợp đồng **Iterator<E>**, cần phân biệt rõ hai tình huống: lượt duyệt đã hết và phần tử kế tiếp có giá trị **null**.

Sau bài này, bạn có thể:

- Giải thích vai trò riêng của **hasNext()** và **next()**.
- Nhận biết rằng **null** có thể là một phần tử hợp lệ của một collection.
- Viết vòng lặp không dừng nhầm khi gặp phần tử **null**.
- Cài đặt iterator tùy chỉnh có thể trả về **null** mà vẫn báo kết thúc đúng hợp đồng.
- Kiểm thử collection rỗng, phần tử **null**, và hành vi gọi **next()** sau khi đã hết phần tử.

Các ví dụ dùng Java 11 trở lên. Khi ghép từng đoạn vào lớp hoàn chỉnh, hãy thêm import tương ứng từ **java.util**; ví dụ kiểm thử dùng JUnit 5.

## 1. Hợp đồng của Iterator<E>

Giao diện **Iterator<E>** tách việc kiểm tra còn phần tử hay không khỏi việc lấy phần tử:

- **hasNext()** trả về **true** nếu lượt duyệt còn phần tử tiếp theo; trả về **false** nếu đã hết.
- **next()** trả về phần tử kế tiếp và tiến trạng thái duyệt. Nếu không còn phần tử, phương thức phải ném **NoSuchElementException**.

Vì vậy, **hasNext()** là tín hiệu xác định lượt duyệt đã kết thúc. Giá trị trả về của **next()** là dữ liệu của phần tử, và dữ liệu đó có thể là **null** nếu nguồn cho phép.

Hai khái niệm này không thể thay thế cho nhau:

| Tình huống | hasNext() | next() |
|---|---:|---|
| Còn phần tử thông thường | true | Trả về phần tử đó |
| Phần tử kế tiếp có giá trị null | true | Trả về null |
| Đã hết phần tử | false | Ném NoSuchElementException nếu vẫn gọi |

Một iterator không dùng **null** làm dấu hiệu kết thúc theo hợp đồng chuẩn của Java. Mã gọi phải kiểm tra **hasNext()** trước khi gọi **next()**.

### Ví dụ với phần tử null

**ArrayList** cho phép lưu **null**, nên danh sách có thể chứa cả chuỗi thông thường và phần tử **null**:

~~~java
List<String> names = new ArrayList<>();
names.add("An");
names.add(null);
names.add("Chi");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name == null) {
        System.out.println("Gặp phần tử null");
    } else {
        System.out.println("Tên: " + name);
    }
}
~~~

Vòng lặp trên xử lý đủ ba phần tử. Khi iterator trả về **null**, **hasNext()** vẫn có thể trả về **true** vì phần tử tiếp theo vẫn tồn tại. Sau khi lấy phần tử cuối cùng, **hasNext()** mới trả về **false**.

## 2. Vì sao không được dùng next() != null để kiểm tra kết thúc?

Một cách viết sai thường gặp là:

~~~java
while (iterator.next() != null) {
    // Xử lý phần tử
}
~~~

Cách này có hai lỗi:

1. Nếu một phần tử hợp lệ có giá trị **null**, vòng lặp dừng sớm và bỏ qua những phần tử nằm sau nó.
2. Nếu lượt duyệt không có phần tử **null**, lần gọi **next()** sau phần tử cuối sẽ ném **NoSuchElementException**. Vòng lặp không tự kết thúc an toàn.

Tương tự, đoạn mã dưới đây cũng sai nếu **null** là dữ liệu hợp lệ:

~~~java
String value = iterator.next();

if (value == null) {
    break;
}
~~~

Điều kiện **value == null** chỉ cho biết phần tử vừa lấy có giá trị **null**. Nó không cho biết iterator đã hết.

Cách viết đúng là kiểm tra trạng thái trước khi lấy dữ liệu:

~~~java
while (iterator.hasNext()) {
    String value = iterator.next();

    if (value == null) {
        handleNullElement();
        continue;
    }

    process(value);
}
~~~

Nếu nghiệp vụ xem **null** là dữ liệu không hợp lệ, hãy xử lý nó như một trường hợp dữ liệu riêng: bỏ qua, ghi nhận lỗi, thay bằng giá trị mặc định hoặc từ chối đầu vào. Không biến nó thành tín hiệu kết thúc lượt duyệt.

## 3. Khả năng chứa null phụ thuộc vào nguồn dữ liệu

Kiểu **Iterator<E>** không quy định rằng mọi nguồn đều phải cho phép **null**. Quy tắc đó thuộc về collection hoặc thành phần cung cấp iterator.

Ví dụ:

~~~java
List<String> nullableNames = new ArrayList<>();
nullableNames.add("An");
nullableNames.add(null);
nullableNames.add("Chi");
~~~

**ArrayList** cho phép **null**, vì vậy iterator của danh sách có thể trả về **null** như một phần tử bình thường.

Ngược lại, các collection bất biến được tạo bằng **List.of()** từ chối **null**:

~~~java
List<String> names = List.of("An", "Chi");

// Lệnh sau ném NullPointerException:
// List<String> invalid = List.of("An", null, "Chi");
~~~

Không nên suy luận rằng một iterator sẽ không bao giờ trả về **null** chỉ vì một collection cụ thể đang dùng không cho phép giá trị đó. Khi viết mã tổng quát nhận **Iterable<E>** hoặc **Iterator<E>**, hãy tuân theo hợp đồng của nguồn và giữ cách kiểm tra kết thúc bằng **hasNext()**.

Nếu ứng dụng không cho phép phần tử **null**, có thể xác thực dữ liệu ngay tại biên đầu vào:

~~~java
for (String name : names) {
    Objects.requireNonNull(name, "Tên không được null");
    process(name);
}
~~~

Đây là kiểm tra tính hợp lệ của dữ liệu. Nó không thay thế việc kiểm tra iterator còn phần tử hay không.

## 4. Cài đặt iterator tùy chỉnh vẫn phải hỗ trợ phần tử null

Khi tự cài đặt **Iterator<E>**, trạng thái kết thúc nên được biểu diễn bằng trạng thái duyệt, chẳng hạn chỉ số hiện tại, con trỏ hoặc trạng thái của cấu trúc dữ liệu. Không dùng giá trị của phần tử để quyết định đã hết hay chưa.

Ví dụ sau duyệt một mảng có thể chứa **null**:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ArrayIterator<E> implements Iterator<E> {
    private final E[] elements;
    private int cursor;

    public ArrayIterator(E[] elements) {
        this.elements = Objects.requireNonNull(elements, "elements");
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.length;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Đã duyệt hết mảng");
        }

        return elements[cursor++];
    }
}
~~~

Dùng iterator:

~~~java
String[] values = {"An", null, "Chi"};
Iterator<String> iterator = new ArrayIterator<>(values);

while (iterator.hasNext()) {
    String value = iterator.next();

    if (value == null) {
        System.out.println("Giá trị rỗng tại một vị trí trong mảng");
    } else {
        System.out.println(value);
    }
}
~~~

Trong cách cài đặt này:

- **cursor < elements.length** xác định còn phần tử hay không.
- **hasNext()** chỉ kiểm tra trạng thái; gọi nhiều lần không làm mất phần tử.
- **next()** kiểm tra trạng thái trước khi truy cập mảng.
- **elements[cursor++]** trả về phần tử rồi tăng chỉ số đúng một lần. Nếu phần tử đó là **null**, giá trị vẫn được trả về bình thường.
- Khi **cursor** đã bằng độ dài mảng, **next()** ném **NoSuchElementException**.

Điểm quan trọng là trạng thái duyệt được lưu riêng trong **cursor**. Nếu dùng **null** để đánh dấu đã hết, iterator sẽ không thể phân biệt phần tử **null** thật với trạng thái kết thúc.

## 5. Quan hệ giữa hasNext(), next() và for-each

Vòng lặp for-each trên một đối tượng **Iterable** sử dụng iterator ở bên dưới. Có thể hiểu cách duyệt:

~~~java
for (String name : names) {
    process(name);
}
~~~

tương đương về ý tưởng với:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    process(name);
}
~~~

Nếu danh sách chứa **null**, biến **name** trong thân vòng lặp có thể nhận **null**. For-each vẫn tiếp tục cho đến khi iterator báo hết. Vì vậy, khi xử lý dữ liệu có thể chứa **null**, hãy kiểm tra giá trị phần tử bên trong thân vòng lặp và để cơ chế lặp quyết định thời điểm kết thúc.

Cần phân biệt hai câu hỏi:

- **Còn phần tử để lấy không?** Kiểm tra bằng **hasNext()**.
- **Phần tử vừa lấy có giá trị gì?** Kiểm tra biến nhận kết quả từ **next()**.

Việc tách hai câu hỏi này giúp mã rõ ràng và tránh bỏ sót dữ liệu.

## 6. Kiểm thử hợp đồng với null và trạng thái kết thúc

Một iterator đáng tin cậy cần được kiểm tra ở cả trường hợp thông thường lẫn trường hợp biên. Với chủ đề này, hãy ưu tiên các tình huống sau:

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Collection rỗng | hasNext() trả về false ngay từ đầu |
| Một phần tử thông thường | Phần tử được trả về đúng một lần, sau đó hasNext() là false |
| Một phần tử null | hasNext() là true trước khi lấy; next() trả về null |
| Phần tử null nằm giữa hai phần tử khác | Vòng lặp xử lý null rồi vẫn lấy được phần tử phía sau |
| Nhiều phần tử null liên tiếp | Mỗi vị trí vẫn được duyệt đúng một lần |
| Gọi hasNext() nhiều lần | Không làm tiêu thụ hoặc bỏ qua phần tử |
| Gọi next() sau khi đã hết | Ném NoSuchElementException |

### Ví dụ kiểm thử bằng JUnit 5

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IteratorNullContractTest {

    @Test
    void distinguishesNullElementFromEndOfIteration() {
        List<String> values =
                new ArrayList<>(Arrays.asList("An", null, "Chi"));

        Iterator<String> iterator = values.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());

        assertTrue(iterator.hasNext());
        assertEquals("Chi", iterator.next());

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void emptyIteratorHasNoNextElement() {
        Iterator<String> iterator = new ArrayList<String>().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void customIteratorReturnsNullAndThenContinues() {
        String[] source = {"A", null, "C"};
        Iterator<String> iterator = new ArrayIterator<>(source);

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());

        assertNull(iterator.next());
        assertTrue(iterator.hasNext());

        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
~~~

Lớp kiểm thử cần đặt lớp **ArrayIterator** ở cùng package hoặc import từ package chứa lớp đó.

Kiểm thử không chỉ xác nhận rằng **next()** trả về **null**. Nó còn xác nhận rằng iterator vẫn báo còn phần tử sau giá trị **null**, không bỏ qua phần tử kế tiếp và ném ngoại lệ đúng khi đã thực sự hết.

## 7. Lưu ý khi collection thay đổi hoặc được duyệt đồng thời

Việc tách tín hiệu kết thúc khỏi giá trị phần tử vẫn đúng khi làm việc với collection có khả năng thay đổi hoặc collection đồng thời. Tuy nhiên, hành vi cụ thể khi nguồn dữ liệu thay đổi phụ thuộc vào hợp đồng của iterator đó.

Với nhiều iterator của collection thông thường, thay đổi cấu trúc collection từ bên ngoài iterator trong lúc duyệt có thể khiến iterator ném **ConcurrentModificationException**. Đây là cơ chế fail-fast nhằm phát hiện một số lỗi sử dụng, không phải cơ chế đồng bộ và cũng không bảo đảm phát hiện mọi thay đổi.

Một số collection đồng thời cung cấp iterator có tính nhất quán yếu hoặc duyệt trên ảnh chụp dữ liệu. Dù ngữ nghĩa nguồn khác nhau, mã gọi vẫn phải sử dụng **hasNext()** để biết iterator còn phần tử và xử lý **null** theo quy tắc dữ liệu của nguồn. Không dùng **null** để đoán rằng một lượt duyệt đồng thời đã hoàn tất.

Nếu dữ liệu có thể được sửa bởi luồng khác, hãy đọc tài liệu của collection cụ thể và xác định rõ kết quả duyệt cần phản ánh trạng thái nào. Không thể giải quyết vấn đề đồng thời chỉ bằng cách kiểm tra **value == null** hoặc đổi cách viết vòng lặp.

## 8. Checklist khi sử dụng Iterator<E>

Trước khi hoàn tất một đoạn mã duyệt, hãy kiểm tra:

1. Điều kiện tiếp tục vòng lặp có dựa trên **hasNext()** không?
2. Mã có giả định rằng **next()** không bao giờ trả về **null** không?
3. Collection hoặc nguồn dữ liệu có cho phép **null** không?
4. Nếu gặp **null**, chương trình có xử lý theo quy tắc nghiệp vụ mà vẫn tiếp tục duyệt không?
5. Iterator tùy chỉnh có dùng con trỏ hoặc trạng thái riêng để xác định kết thúc không?
6. **next()** có ném **NoSuchElementException** khi không còn phần tử không?
7. Đã kiểm thử collection rỗng, phần tử **null** ở đầu/giữa/cuối và nhiều phần tử **null** liên tiếp chưa?
8. Nếu collection có thể thay đổi trong lúc duyệt, hành vi đó đã được xác định theo hợp đồng của nguồn chưa?

## Tự đánh giá

1. Theo hợp đồng **Iterator<E>**, phương thức nào cho biết lượt duyệt đã hết?
2. Một iterator có thể trả về **null** từ **next()** trong trường hợp nào?
3. Vì sao vòng lặp **while (iterator.next() != null)** không phải cách kiểm tra kết thúc hợp lệ?
4. **next()** phải làm gì nếu được gọi khi iterator đã hết phần tử?
5. Khi tự cài đặt iterator trên mảng có phần tử **null**, nên dựa vào giá trị nào để xác định còn phần tử?

**Gợi ý trả lời:** **hasNext()** báo còn phần tử hay không. **next()** có thể trả về **null** nếu phần tử kế tiếp là **null** và nguồn dữ liệu cho phép giá trị đó. Dùng **next() != null** làm điều kiện dừng sẽ bỏ qua phần tử null hợp lệ và có thể gọi next sau khi đã hết, dẫn đến **NoSuchElementException**. Khi đã hết, **next()** phải ném ngoại lệ này. Iterator tùy chỉnh nên dựa vào trạng thái duyệt như chỉ số, con trỏ hoặc trạng thái cấu trúc dữ liệu, không dựa vào giá trị phần tử.
