# Giới hạn sửa đổi qua iterator của CopyOnWriteArrayList

**CopyOnWriteArrayList<E>** được thiết kế cho tình huống nhiều lượt đọc và ít lần ghi. Mỗi thao tác thay đổi cấu trúc tạo một mảng nền mới, sau đó công bố mảng mới cho các thao tác đọc. Iterator được tạo ra giữ tham chiếu đến mảng tại thời điểm bắt đầu duyệt, nên nó tiếp tục đọc snapshot đó ngay cả khi danh sách hiện tại được thêm, xóa hoặc thay thế phần tử.

Hệ quả quan trọng là iterator của **CopyOnWriteArrayList** chỉ dùng để đọc. Các thao tác **Iterator.remove()** và **ListIterator.add()**, **ListIterator.set()**, **ListIterator.remove()** đều không được hỗ trợ và ném **UnsupportedOperationException**. Nếu cần thay đổi dữ liệu, hãy gọi phương thức cập nhật trực tiếp trên danh sách; iterator đang tồn tại vẫn nhìn thấy snapshot cũ, còn iterator được tạo sau đó sẽ nhìn thấy trạng thái mới.

Bài học này giải thích vì sao giới hạn đó là một phần của chính sách snapshot, cách cập nhật dữ liệu an toàn qua API của danh sách, và chi phí cần cân nhắc khi chọn copy-on-write.

## 1. Cách CopyOnWriteArrayList tổ chức dữ liệu

Danh sách duy trì một mảng tham chiếu làm trạng thái hiện tại. Khi có thao tác ghi, implementation tạo một bản sao mảng với nội dung mới rồi công bố mảng đó. Iterator lấy mảng hiện tại tại thời điểm tạo và dùng mảng này cho toàn bộ lượt duyệt.

~~~mermaid
flowchart TD
    A["Danh sách hiện tại: mảng A"] --> B["Tạo iterator I"]
    B --> C["I giữ snapshot A"]
    A --> D["Thêm / xóa / thay thế qua list"]
    D --> E["Tạo và công bố mảng B"]
    C --> F["I tiếp tục đọc A"]
    E --> G["Iterator mới J đọc B"]
~~~

Hai trạng thái có thể cùng tồn tại:

- Snapshot A vẫn được iterator cũ giữ để tiếp tục duyệt.
- Mảng B là trạng thái hiện tại của danh sách và được iterator mới sử dụng.

Nhờ đó, iterator không phải phối hợp cursor với các thao tác ghi đang xảy ra trên mảng mà nó đang đọc. Nó không ném **ConcurrentModificationException** chỉ vì danh sách bị thay đổi sau khi iterator được tạo.

## 2. Iterator là snapshot và không hỗ trợ chỉnh sửa

Iterator của **CopyOnWriteArrayList** cung cấp khả năng duyệt xuôi, nhưng không hỗ trợ xóa phần tử qua iterator:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

Iterator<String> iterator = names.iterator();
System.out.println(iterator.next()); // An

iterator.remove(); // UnsupportedOperationException
~~~

Tương tự, **ListIterator** hỗ trợ duyệt xuôi/ngược và truy vấn chỉ số, nhưng các thao tác thay đổi đều bị từ chối:

Mỗi thao tác dưới đây được thử trên một iterator riêng:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> setIterator = names.listIterator();
setIterator.next();
setIterator.set("Anh"); // UnsupportedOperationException
~~~

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> addIterator = names.listIterator();
addIterator.add("Chi"); // UnsupportedOperationException
~~~

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> removeIterator = names.listIterator();
removeIterator.next();
removeIterator.remove(); // UnsupportedOperationException
~~~

Các thao tác trên không được hỗ trợ vì việc sửa trực tiếp snapshot mà iterator đang đọc sẽ phá vỡ tính ổn định của lượt duyệt. Không có cách dùng **remove()** hoặc **set()** qua iterator để cập nhật danh sách hiện tại.

### 2.1. Phân biệt thao tác của iterator và thao tác của list

| Đối tượng gọi phương thức | Phương thức | Hỗ trợ? | Kết quả |
|---|---|---|---|
| **Iterator** | **hasNext()**, **next()** | Có | Duyệt snapshot |
| **Iterator** | **remove()** | Không | Ném **UnsupportedOperationException** |
| **ListIterator** | **hasPrevious()**, **previous()**, **nextIndex()**, **previousIndex()** | Có | Duyệt snapshot theo hai hướng |
| **ListIterator** | **add()**, **set()**, **remove()** | Không | Ném **UnsupportedOperationException** |
| **CopyOnWriteArrayList** | **add()**, **remove()**, **set()** | Có | Cập nhật trạng thái hiện tại bằng mảng mới |
| **CopyOnWriteArrayList** | **removeIf()**, **replaceAll()**, **sort()** | Có | Thực hiện cập nhật trực tiếp trên danh sách |

Khả năng duyệt và khả năng sửa là hai hợp đồng riêng. Việc một **ListIterator** cho phép gọi **previous()** không có nghĩa là nó hỗ trợ **add()**, **set()** hay **remove()**.

## 3. Cập nhật trực tiếp qua CopyOnWriteArrayList

Nếu muốn thêm, xóa hoặc thay thế phần tử, gọi phương thức trên chính danh sách:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

names.add("Chi");
names.set(0, "Anh");
names.remove("Binh");

System.out.println(names); // [Anh, Chi]
~~~

Mỗi thao tác cập nhật tạo trạng thái mảng mới. Iterator đã được tạo trước các thao tác này tiếp tục đọc snapshot cũ; iterator tạo sau sẽ đọc trạng thái mới.

### 3.1. Iterator cũ và iterator mới nhìn thấy dữ liệu khác nhau

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

Iterator<String> oldIterator = names.iterator();

names.add("Chi");
names.set(0, "Anh");
names.remove("Binh");

List<String> oldView = new ArrayList<>();
oldIterator.forEachRemaining(oldView::add);

List<String> currentView = new ArrayList<>();
names.iterator().forEachRemaining(currentView::add);

System.out.println(oldView);     // [An, Binh]
System.out.println(currentView); // [Anh, Chi]
~~~

Iterator cũ không thấy phần tử mới, cũng không thấy việc thay thế "An" thành "Anh" hoặc xóa "Binh". Iterator mới được tạo sau cập nhật nhìn thấy trạng thái hiện tại.

Điều này hữu ích khi một lượt đọc cần ổn định dù các thread khác tiếp tục cập nhật danh sách. Tuy nhiên, nếu nghiệp vụ yêu cầu lượt đọc luôn phản ánh dữ liệu mới nhất, snapshot cũ có thể không phù hợp.

### 3.2. Dùng removeIf() thay cho Iterator.remove()

**CopyOnWriteArrayList** hỗ trợ **removeIf(predicate)** như một thao tác của danh sách:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(
                Arrays.asList("An", "", "Binh", ""));

names.removeIf(String::isEmpty);

System.out.println(names); // [An, Binh]
~~~

Không cần lấy iterator rồi xóa từng phần tử. Phương thức **removeIf()** cập nhật trạng thái hiện tại của danh sách; iterator được tạo trước đó vẫn giữ snapshot ban đầu.

Nếu predicate có tác dụng phụ hoặc phụ thuộc trạng thái thay đổi bên ngoài, cần thiết kế cẩn thận. Predicate nên tập trung quyết định phần tử có thỏa điều kiện xóa hay không.

### 3.3. Dùng replaceAll() hoặc set() để thay thế phần tử

Có thể thay thế phần tử qua phương thức của danh sách:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("an", "binh"));

names.replaceAll(String::toUpperCase);
names.set(0, "ANH");

System.out.println(names); // [ANH, BINH]
~~~

Iterator được tạo trước khi gọi **replaceAll()** hoặc **set()** vẫn trả về các giá trị trong snapshot cũ. Một iterator mới sẽ quan sát các giá trị đã cập nhật.

## 4. Snapshot là bản sao cấu trúc, không phải bản sao sâu phần tử

Mảng nền được sao chép, nhưng các đối tượng được lưu trong mảng không được clone sâu. Snapshot giữ các tham chiếu phần tử tại thời điểm tạo iterator.

~~~java
final class Task {
    private String label;

    Task(String label) {
        this.label = label;
    }

    String getLabel() {
        return label;
    }

    void setLabel(String label) {
        this.label = label;
    }
}

CopyOnWriteArrayList<Task> tasks =
        new CopyOnWriteArrayList<>(Arrays.asList(new Task("Draft")));

Iterator<Task> iterator = tasks.iterator();
Task task = tasks.get(0);
task.setLabel("Reviewed");

System.out.println(iterator.next().getLabel()); // Reviewed
~~~

Iterator vẫn giữ tham chiếu đến cùng đối tượng **Task**. Việc đổi trường **label** không thay đổi cấu trúc danh sách, nên iterator cũ cũng quan sát được giá trị trường mới khi đọc đối tượng đó.

Do đó, snapshot của **CopyOnWriteArrayList** ổn định về cấu trúc tham chiếu trong mảng, nhưng không bảo đảm trạng thái bất biến sâu của các phần tử. Nếu một thread thay đổi trường của đối tượng trong khi thread khác đọc, ứng dụng vẫn cần đồng bộ hóa hoặc dùng đối tượng immutable để bảo đảm khả năng nhìn thấy và tính nhất quán của trường đó. Nếu cần dữ liệu bất biến sâu, hãy dùng phần tử immutable hoặc tự thiết kế cơ chế sao chép phù hợp.

## 5. Hành vi khi có nhiều thread

**CopyOnWriteArrayList** phù hợp với tình huống nhiều thread đọc và một số thread ghi. Các thao tác ghi được phối hợp nội bộ và công bố mảng mới; iterator đọc snapshot mà không cần khóa ngoài trong suốt lượt duyệt.

Ví dụ một thread có thể duyệt trong khi thread khác thêm phần tử:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

Iterator<String> snapshot = names.iterator();

// Một thread khác có thể thực hiện:
names.add("Chi");

// Thread đang duyệt vẫn đọc snapshot đã tạo:
snapshot.forEachRemaining(System.out::println);
// An
// Binh
~~~

Iterator không nhìn thấy "Chi" vì phần tử này được thêm sau khi snapshot được tạo. Một iterator mới sẽ nhìn thấy "Chi".

### 5.1. Không có ConcurrentModificationException chỉ vì list thay đổi

Với iterator snapshot, thay đổi danh sách hiện tại không làm cursor của iterator cũ mất hiệu lực. Vì vậy, không nên viết code chờ **ConcurrentModificationException** để phát hiện cập nhật:

~~~java
CopyOnWriteArrayList<Integer> values =
        new CopyOnWriteArrayList<>(Arrays.asList(1, 2, 3));
Iterator<Integer> iterator = values.iterator();

values.add(4);

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// Không ném ConcurrentModificationException vì iterator đọc snapshot.
~~~

Điều này khác với iterator fail-fast của một số collection như **ArrayList**, nơi sửa đổi cấu trúc ngoài iterator có thể làm lần duyệt tiếp theo ném **ConcurrentModificationException**. Hai loại iterator cung cấp hai chính sách quan sát thay đổi khác nhau.

### 5.2. Snapshot không bảo đảm một chuỗi nghiệp vụ nguyên tử

Iterator snapshot chỉ ổn định tập tham chiếu mà nó duyệt. Nó không biến nhiều thao tác trên danh sách thành một giao dịch nguyên tử và không tự bảo vệ trạng thái mutable bên trong các phần tử.

Ví dụ, nếu ứng dụng cần kiểm tra danh sách rồi chỉ thêm khi số lượng nhỏ hơn giới hạn, hai thread vẫn có thể cùng đọc một trạng thái rồi cùng quyết định thêm. Nếu điều kiện nghiệp vụ phải được bảo đảm tuyệt đối, cần khóa hoặc một cơ chế nguyên tử ở cấp ứng dụng.

## 6. Chi phí và giới hạn của copy-on-write

Ưu điểm của **CopyOnWriteArrayList** đến từ việc đọc snapshot mà không phải phối hợp khóa trong suốt quá trình duyệt. Đổi lại, các thao tác ghi có chi phí đáng kể:

| Hoạt động | Đặc điểm chi phí |
|---|---|
| Tạo iterator | Thường O(1), giữ tham chiếu đến mảng snapshot |
| Duyệt n phần tử | O(n), không cần khóa ngoài cho iterator |
| Thêm hoặc xóa một phần tử | Thường O(n) do tạo mảng mới và sao chép tham chiếu |
| Thay thế phần tử | Có thể tạo mảng mới, chi phí O(n) |
| Giữ nhiều iterator cũ | Các snapshot cũ tiếp tục được giữ trong bộ nhớ cho đến khi không còn tham chiếu |

Kiểu collection này phù hợp khi:

- Số lượt đọc lớn hơn nhiều số lần ghi.
- Mỗi lượt đọc cần một snapshot cấu trúc ổn định.
- Danh sách thường có kích thước vừa phải.
- Việc cập nhật có thể chấp nhận chi phí sao chép.

Không phù hợp khi:

- Collection thay đổi liên tục hoặc có tần suất ghi cao.
- Danh sách rất lớn và việc sao chép mảng thường xuyên gây áp lực bộ nhớ.
- Caller cần sửa phần tử qua iterator.
- Nghiệp vụ yêu cầu iterator đang chạy phải nhìn thấy ngay các phần tử vừa được thêm hoặc xóa.

Nếu cần cập nhật nhiều phần tử cùng lúc, cân nhắc một thao tác batch như **addAll()** hoặc **removeIf()** thay vì lặp qua nhiều thao tác ghi đơn lẻ. Điều này giúp implementation có cơ hội thực hiện việc sao chép ít lần hơn.

## 7. Kiểm thử giới hạn sửa đổi và snapshot bằng JUnit 5

Các test sau xác minh iterator cũ giữ snapshot, iterator mới thấy trạng thái mới, và các thao tác sửa qua iterator bị từ chối.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CopyOnWriteArrayListIteratorTest {
    @Test
    void iteratorKeepsSnapshotAfterListChanges() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        Iterator<String> oldIterator = names.iterator();

        names.add("Chi");
        names.set(0, "Anh");
        names.remove("Binh");

        List<String> oldValues = new ArrayList<>();
        oldIterator.forEachRemaining(oldValues::add);

        assertEquals(Arrays.asList("An", "Binh"), oldValues);
        assertEquals(Arrays.asList("Anh", "Chi"), new ArrayList<>(names));
    }

    @Test
    void iteratorRemoveIsUnsupported() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        Iterator<String> iterator = names.iterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }

    @Test
    void listIteratorSetIsUnsupported() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = names.listIterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.set("Anh"));
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }

    @Test
    void listIteratorAddIsUnsupported() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = names.listIterator();

        assertThrows(UnsupportedOperationException.class,
                () -> iterator.add("Chi"));
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }

    @Test
    void listIteratorRemoveIsUnsupported() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = names.listIterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }

    @Test
    void removeIfChangesTheListButNotAnExistingSnapshot() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "", "Binh"));
        Iterator<String> oldIterator = names.iterator();

        names.removeIf(String::isEmpty);

        List<String> oldValues = new ArrayList<>();
        oldIterator.forEachRemaining(oldValues::add);

        assertEquals(Arrays.asList("An", "", "Binh"), oldValues);
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }
}
~~~

## 8. Quy tắc lựa chọn

| Yêu cầu | Cách làm phù hợp |
|---|---|
| Duyệt ổn định trong khi thread khác cập nhật list | Tạo iterator snapshot của **CopyOnWriteArrayList** |
| Thêm phần tử | Gọi **list.add()** hoặc **list.addAll()** |
| Xóa theo điều kiện | Gọi **list.removeIf(predicate)** |
| Thay thế một phần tử | Gọi **list.set(index, value)** hoặc **list.replaceAll()** |
| Cần iterator sửa trực tiếp phần tử đang duyệt | Chọn collection có iterator hỗ trợ chỉnh sửa, chẳng hạn **ArrayList** hoặc **LinkedList** |
| Ghi thường xuyên trên danh sách lớn | Cân nhắc collection khác phù hợp với tần suất cập nhật |

**CopyOnWriteArrayList** cố ý tách quyền đọc snapshot khỏi quyền sửa danh sách. Iterator và ListIterator chỉ duyệt dữ liệu đã chụp; mọi thay đổi phải đi qua API của danh sách. Thiết kế này làm cho lượt đọc ổn định trước các thay đổi cấu trúc đồng thời, đổi lại mỗi lần ghi có thể phải sao chép toàn bộ mảng nền. Chọn kiểu collection theo tỷ lệ đọc/ghi và yêu cầu nhất quán của ứng dụng, không chỉ theo việc nó có triển khai **List<E>** hay không.
