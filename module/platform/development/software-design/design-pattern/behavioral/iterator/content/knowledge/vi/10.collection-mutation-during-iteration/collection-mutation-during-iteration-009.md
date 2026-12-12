# Ảnh hưởng của một iterator sửa tập hợp lên iterator khác

Hai iterator được tạo từ cùng một collection có **trạng thái duyệt riêng**, nhưng chúng cùng đọc và thao tác trên **một cấu trúc dữ liệu chung**. Vì vậy, việc di chuyển iterator thứ nhất không tự làm thay đổi con trỏ của iterator thứ hai; ngược lại, nếu iterator thứ nhất thêm hoặc xóa phần tử, cấu trúc mà iterator thứ hai đang dựa vào đã thay đổi. Với các collection fail-fast như `ArrayList` và `LinkedList`, iterator thứ hai có thể ném `ConcurrentModificationException` ở lần thao tác tiếp theo.

Đây là điểm cần phân biệt khi một chương trình mở nhiều lượt duyệt trên cùng danh sách: cursor thuộc về từng iterator, còn dữ liệu thuộc về collection. Một iterator có thể cập nhật trạng thái của chính nó sau khi sửa collection, nhưng không thể tự cập nhật trạng thái nội bộ của các iterator khác.

Sau bài học này, bạn có thể:

- Phân biệt trạng thái riêng của mỗi iterator với cấu trúc collection được chia sẻ.
- Giải thích vì sao `Iterator A.remove()` có thể làm `Iterator B` fail-fast.
- Phân biệt thay đổi cấu trúc với thay thế giá trị không làm đổi kích thước.
- Chọn cách xử lý khi cần nhiều lượt duyệt và có thao tác thêm, xóa.
- So sánh fail-fast, snapshot iterator và iterator weakly consistent.
- Kiểm thử ảnh hưởng của một iterator sửa collection lên iterator khác.

## 1. Hai iterator độc lập nhưng dùng chung dữ liệu

Mỗi lần gọi `collection.iterator()` tạo một đối tượng iterator với con trỏ riêng. Với danh sách `[A, B, C]`, hai iterator mới đều bắt đầu trước phần tử đầu tiên:

```text
Collection dùng chung: [ A ] [ B ] [ C ]

Iterator A: cursor trước A
Iterator B: cursor trước A
```

Nếu `A.next()` trả về `A`, chỉ con trỏ của iterator A tiến lên. Iterator B vẫn ở đầu danh sách và lần `B.next()` tiếp theo cũng trả về `A`, miễn là collection chưa thay đổi theo cách ảnh hưởng đến lượt duyệt.

```java
List<String> names = new ArrayList<>(Arrays.asList("A", "B", "C"));
Iterator<String> iteratorA = names.iterator();
Iterator<String> iteratorB = names.iterator();

System.out.println(iteratorA.next()); // A
System.out.println(iteratorA.next()); // B
System.out.println(iteratorB.next()); // A
```

Hai iterator không dùng chung cursor. Tuy nhiên, chúng cũng không có bản sao riêng của danh sách. Cả hai tham chiếu đến cùng collection `names`, nên thay đổi cấu trúc collection có thể ảnh hưởng đến tính hợp lệ của cả hai lượt duyệt.

## 2. Iterator sửa collection có thể tiếp tục, iterator còn lại có thể bị vô hiệu

Các collection thông thường như `ArrayList` thường dùng bộ đếm thay đổi cấu trúc (`modCount`) để hỗ trợ cơ chế fail-fast. Iterator ghi lại phiên bản cấu trúc khi được tạo. Khi iterator tự xóa phần tử bằng `remove()`, collection tăng bộ đếm và iterator thực hiện thao tác đó cập nhật phiên bản mà chính nó mong đợi. Vì vậy, iterator đã thực hiện thay đổi có thể tiếp tục duyệt.

Iterator khác vẫn giữ phiên bản cũ. Nó không được thông báo để điều chỉnh cursor hoặc cập nhật phiên bản. Khi iterator đó gọi một thao tác có kiểm tra thay đổi, collection có thể ném `ConcurrentModificationException`.

```java
List<String> names = new ArrayList<>(Arrays.asList("A", "B", "C"));
Iterator<String> iteratorA = names.iterator();
Iterator<String> iteratorB = names.iterator();

System.out.println(iteratorA.next()); // A
System.out.println(iteratorB.next()); // A

iteratorA.remove();                  // Xóa A qua iteratorA
System.out.println(iteratorA.next()); // B: iteratorA tiếp tục được

System.out.println(iteratorB.next()); // ArrayList ném ConcurrentModificationException
```

Sau `iteratorA.remove()`, danh sách là `[B, C]`. Iterator A đã điều chỉnh cursor và phiên bản mong đợi của nó. Iterator B vẫn có cursor và phiên bản được ghi nhận trước khi xóa. Nó không tự chuyển sang một lượt duyệt mới trên `[B, C]`.

Điều này cũng xảy ra nếu iterator A dùng `ListIterator.add()` để chèn phần tử. Thao tác thêm làm thay đổi cấu trúc collection; iterator A cập nhật trạng thái của mình, còn iterator B vẫn dựa trên cấu trúc cũ.

## 3. Phân biệt thay đổi cấu trúc và thay thế giá trị

Không phải mọi thay đổi phần tử đều làm iterator khác fail-fast. Cần phân biệt:

- **Thay đổi cấu trúc:** thêm hoặc xóa phần tử, làm thay đổi kích thước hoặc cách tổ chức các phần tử. Với `ArrayList`, `add()` và `remove()` là các ví dụ. Iterator khác có thể phát hiện thay đổi và ném `ConcurrentModificationException`.
- **Thay thế giá trị tại vị trí hiện có:** cập nhật nội dung một phần tử nhưng không thay đổi số lượng phần tử. Với `ArrayList`, `set(index, value)` không phải thay đổi cấu trúc và không tăng `modCount`.

Ví dụ, iterator B chưa đọc phần tử đầu tiên. Iterator A thay thế phần tử đó bằng `set()`. Iterator B có thể nhận giá trị mới khi đọc vị trí ấy:

```java
List<String> names = new ArrayList<>(Arrays.asList("A", "B"));
ListIterator<String> iteratorA = names.listIterator();
ListIterator<String> iteratorB = names.listIterator();

System.out.println(iteratorA.next()); // A
iteratorA.set("AA");                 // Thay giá trị, không đổi kích thước

System.out.println(iteratorB.next()); // AA
```

Iterator B không bị fail-fast trong ví dụ này vì `set()` không làm thay đổi cấu trúc `ArrayList`. Nó đọc phần tử từ collection tại thời điểm gọi `next()`, nên thấy giá trị đã được thay thế. Nếu B đã đọc phần tử A trước đó, giá trị đã trả về cho mã khách hàng không tự thay đổi.

Chính sách cụ thể vẫn phụ thuộc implementation. Không nên suy ra rằng mọi cập nhật giá trị của mọi collection đều được các iterator khác quan sát theo cùng một cách. Hãy dựa vào hợp đồng của collection đang sử dụng.

## 4. Sửa collection trực tiếp cũng ảnh hưởng đến mọi iterator đang mở

Nếu mã khách hàng gọi `list.add()` hoặc `list.remove()` trực tiếp trong khi nhiều iterator đang hoạt động, không iterator nào được cập nhật phiên bản mong đợi. Với `ArrayList`, các iterator cũ có thể fail-fast khi thực hiện thao tác tiếp theo có kiểm tra phiên bản.

```java
List<Integer> numbers = new ArrayList<>(Arrays.asList(10, 20, 30));
Iterator<Integer> a = numbers.iterator();
Iterator<Integer> b = numbers.iterator();

System.out.println(a.next()); // 10
System.out.println(b.next()); // 10

numbers.add(40);             // Sửa collection trực tiếp

a.next();                    // ArrayList có thể ném ConcurrentModificationException
b.next();                    // Iterator b cũng có phiên bản cũ
```

Thay đổi trực tiếp không chỉ làm một iterator khác bị ảnh hưởng. Tất cả iterator fail-fast đã được tạo trước thay đổi cấu trúc đều có thể trở nên không còn hợp lệ. Tạo iterator mới sau khi thay đổi sẽ bắt đầu một lượt duyệt dựa trên trạng thái hiện tại của collection.

Không nên dùng `list.remove(index)` hoặc `list.add(value)` để sửa danh sách trong khi một iterator đang duyệt nếu dự định tiếp tục dùng iterator đó. Hãy dùng thao tác cập nhật của chính iterator đang điều khiển lượt duyệt.

## 5. Cách xử lý khi có nhiều lượt duyệt

Lựa chọn cách làm phụ thuộc vào mục tiêu của chương trình:

| Nhu cầu | Cách xử lý phù hợp | Lý do |
| --- | --- | --- |
| Một lượt duyệt cần xóa phần tử | Dùng `iterator.remove()` | Iterator tự điều chỉnh trạng thái sau thao tác xóa |
| Một lượt duyệt cần chèn, thay thế và xóa | Dùng `ListIterator.add()`, `set()`, `remove()` | Các thao tác được phối hợp với cursor của lượt duyệt đó |
| Cần lượt duyệt thứ hai sau khi collection đã đổi | Tạo iterator mới sau khi kết thúc thay đổi | Iterator mới ghi nhận trạng thái collection hiện tại |
| Hai thuật toán cần dữ liệu ổn định trong toàn bộ lượt duyệt | Duyệt trên bản sao hoặc snapshot | Thay đổi collection gốc không làm thay đổi dữ liệu đã chụp |
| Nhiều luồng cần đọc và ghi với chính sách nhất quán đặc biệt | Chọn collection đồng thời phù hợp | Iterator có thể có hợp đồng weakly consistent hoặc snapshot |

### Một iterator chịu trách nhiệm cập nhật

Nếu thuật toán chỉ cần một lượt duyệt, hãy để iterator đó thực hiện việc xóa hoặc chèn. Ví dụ:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh", ""));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    if (iterator.next().isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh]
```

Nếu cần một lượt duyệt thứ hai, tạo iterator mới sau khi lượt cập nhật hoàn tất:

```java
for (String name : names) {
    System.out.println(name);
}
```

Không giữ iterator cũ rồi kỳ vọng nó tự đồng bộ theo các thay đổi mà iterator khác đã thực hiện.

### Dùng bản sao khi cần một góc nhìn ổn định

Nếu hai thuật toán phải duyệt dữ liệu mà không ảnh hưởng lẫn nhau, có thể tạo bản sao:

```java
List<String> original = new ArrayList<>(Arrays.asList("A", "B", "C"));
List<String> snapshot = new ArrayList<>(original);

Iterator<String> reader = snapshot.iterator();
Iterator<String> writer = original.iterator();

if (writer.hasNext()) {
    writer.next();
    writer.remove();
}

while (reader.hasNext()) {
    System.out.println(reader.next()); // A, B, C từ bản sao
}
```

Ở đây `reader` duyệt `snapshot`, còn `writer` sửa `original`. Hai iterator không còn dùng chung collection. Bản sao này là bản sao nông: các tham chiếu phần tử được sao chép, không tự sao chép sâu các đối tượng nằm bên trong. Nếu phần tử là đối tượng mutable và bị thay đổi nội dung, cả hai danh sách vẫn có thể tham chiếu đến cùng đối tượng đó.

## 6. Fail-fast không phải snapshot và không phải khóa đồng bộ

Fail-fast là cơ chế phát hiện một số thay đổi cấu trúc ngoài iterator. Với `ArrayList` và `LinkedList`, iterator thường ghi nhận bộ đếm thay đổi và ném `ConcurrentModificationException` khi phát hiện phiên bản không còn khớp.

Có ba điều cần nhớ:

1. Fail-fast là best-effort. Chương trình không được dựa vào việc ngoại lệ chắc chắn xuất hiện trong mọi tình huống.
2. Fail-fast không đồng bộ hóa các luồng và không ngăn hai luồng cùng sửa collection.
3. Iterator của hai collection có thể có chính sách khác nhau; không phải iterator nào cũng fail-fast.

Một snapshot iterator đọc từ ảnh chụp dữ liệu được tạo tại thời điểm iterator được khởi tạo. Ví dụ, iterator của `CopyOnWriteArrayList` duyệt mảng snapshot. Thay đổi collection sau khi tạo iterator không làm thay đổi chuỗi phần tử mà iterator đó nhìn thấy. Iterator của `CopyOnWriteArrayList` không hỗ trợ `remove()`, `set()` hoặc `add()`; các thao tác này ném `UnsupportedOperationException`.

Một số collection đồng thời, chẳng hạn `ConcurrentHashMap`, cung cấp iterator weakly consistent. Iterator không ném `ConcurrentModificationException` theo cách fail-fast thông thường và có thể phản ánh một phần thay đổi xảy ra trong lúc duyệt. Nó không phải snapshot nhất quán tại một thời điểm duy nhất. Nếu ứng dụng cần ảnh chụp chính xác, phải chọn cách tạo snapshot rõ ràng.

Với `Collections.synchronizedList`, cần đồng bộ trên chính danh sách trong toàn bộ vòng lặp theo hướng dẫn của wrapper. Khóa giúp các luồng tuân thủ cùng cơ chế đồng bộ không sửa danh sách đồng thời trong đoạn duyệt. Tuy nhiên, nếu cùng một luồng tạo hai iterator rồi dùng iterator A thay đổi cấu trúc, khóa không tự cập nhật trạng thái cũ của iterator B; iterator B vẫn có thể fail-fast.

## 7. Kiểm thử ảnh hưởng giữa hai iterator

Các kiểm thử nên thể hiện rõ hai cursor độc lập, collection được chia sẻ và sự khác nhau giữa thay đổi cấu trúc với thay thế giá trị. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class MultipleIteratorMutationTest {
    @Test
    void twoIteratorsHaveIndependentCursorsWithoutMutation() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> a = values.iterator();
        Iterator<String> b = values.iterator();

        assertEquals("A", a.next());
        assertEquals("B", a.next());
        assertEquals("A", b.next());
    }

    @Test
    void removeThroughOneArrayListIteratorInvalidatesTheOther() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> a = values.iterator();
        Iterator<String> b = values.iterator();

        assertEquals("A", a.next());
        assertEquals("A", b.next());
        a.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", a.next());
        assertThrows(ConcurrentModificationException.class, b::next);
    }

    @Test
    void directStructuralChangeCanInvalidateBothIterators() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> a = values.iterator();
        Iterator<String> b = values.iterator();

        values.add("C");

        assertThrows(ConcurrentModificationException.class, a::next);
        assertThrows(ConcurrentModificationException.class, b::next);
    }

    @Test
    void nonStructuralSetCanBeObservedByAnotherIterator() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> a = values.listIterator();
        ListIterator<String> b = values.listIterator();

        assertEquals("A", a.next());
        a.set("AA");

        assertEquals("AA", b.next());
        assertEquals(Arrays.asList("AA", "B"), values);
    }

    @Test
    void snapshotIteratorKeepsItsOriginalView() {
        CopyOnWriteArrayList<String> values =
            new CopyOnWriteArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> snapshot = values.iterator();

        values.add("C");

        assertEquals("A", snapshot.next());
        assertEquals("B", snapshot.next());
        assertFalse(snapshot.hasNext());
        assertThrows(UnsupportedOperationException.class, snapshot::remove);
    }
}
```

Kiểm thử fail-fast ở trên dựa trên hành vi của `ArrayList` trong một luồng. Không dùng kết quả đó để khẳng định mọi implementation đều ném ngoại lệ giống nhau. Với collection snapshot hoặc weakly consistent, hãy kiểm thử theo đúng hợp đồng mà collection công bố.

## 8. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ hai iterator có cursor riêng nên có thể sửa collection độc lập | Iterator còn lại có thể fail-fast vì cấu trúc chung đã đổi | Xem cursor là riêng nhưng collection là dữ liệu chia sẻ |
| Cho rằng `iteratorA.remove()` chỉ ảnh hưởng iterator A | Iterator B có thể giữ phiên bản cấu trúc cũ | Tạo lại iterator B sau khi thay đổi nếu cần lượt duyệt mới |
| Sửa collection trực tiếp trong lúc iterator đang chạy | Có thể nhận `ConcurrentModificationException` | Dùng thao tác cập nhật của iterator điều khiển lượt duyệt |
| Coi `set()` giống `add()` hoặc `remove()` | Nhầm thay thế giá trị với thay đổi cấu trúc | Phân biệt thay giá trị với thay đổi số lượng phần tử |
| Coi fail-fast là cơ chế thread-safe | Vẫn có race condition và lỗi nhất quán | Đồng bộ hóa hoặc dùng collection đồng thời phù hợp |
| Coi snapshot iterator là dữ liệu luôn mới nhất | Không thấy thay đổi xảy ra sau lúc tạo snapshot | Tạo iterator mới khi cần góc nhìn mới |
| Coi weakly consistent iterator là snapshot chính xác | Có thể suy luận sai về trạng thái tại một thời điểm | Đọc đúng chính sách nhất quán của collection |

Hai iterator có thể duyệt cùng một collection bằng hai cursor độc lập. Khi một iterator thay đổi cấu trúc collection, iterator đó có thể tiếp tục vì nó tự cập nhật trạng thái; iterator còn lại không được cập nhật theo và có thể fail-fast. Khi thiết kế nhiều lượt duyệt, hãy xác định rõ collection có được phép thay đổi trong lúc duyệt hay không, iterator cần nhìn thấy dữ liệu mới hay một snapshot, rồi chọn một iterator chịu trách nhiệm cập nhật hoặc một chính sách dữ liệu phù hợp.
