# Phân biệt lỗi sửa đổi trong một luồng với tranh chấp giữa nhiều luồng

Khi một collection thay đổi trong lúc đang được duyệt, Java có thể ném **ConcurrentModificationException**. Tên ngoại lệ dễ khiến người học nghĩ rằng luôn có nhiều thread cùng truy cập, nhưng điều đó không đúng: một chương trình chạy trên một thread vẫn có thể tự làm iterator mất hiệu lực nếu sửa cấu trúc collection trực tiếp trong vòng lặp.

Lỗi này khác với tranh chấp dữ liệu giữa nhiều thread. **ConcurrentModificationException** là cơ chế fail-fast best-effort của một số iterator để phát hiện thay đổi ngoài dự kiến. Nó không phải khóa, không bảo vệ dữ liệu và không chứng minh rằng có thread thứ hai. Ngược lại, khi nhiều thread truy cập một collection không được đồng bộ hóa, chương trình có thể gặp race condition mà không hề nhận được ngoại lệ này.

Bài học phân biệt hai tình huống, giải thích giới hạn của fail-fast và hướng dẫn chọn cách duyệt, đồng bộ hóa hoặc collection concurrent phù hợp.

## 1. Hai tình huống có nguyên nhân khác nhau

### 1.1. Sửa collection trong cùng một thread

Vòng lặp **for-each** trên **ArrayList** sử dụng iterator. Nếu thân vòng lặp gọi trực tiếp **list.remove()** để xóa phần tử, collection bị thay đổi cấu trúc bên ngoài iterator. Iterator vẫn giữ thông tin về phiên bản cấu trúc cũ; ở lần kiểm tra tiếp theo, nó có thể phát hiện sai khác và ném **ConcurrentModificationException**.

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "Binh", "Chi"));

for (String name : names) {
    if ("An".equals(name)) {
        names.remove(name); // Thay đổi cấu trúc ngoài iterator
    }
}
~~~

Đây là ví dụ một thread tự sửa collection mà nó đang duyệt. Không có thread thứ hai, nhưng iterator của **ArrayList** có thể phát hiện thay đổi và ném ngoại lệ khi vòng lặp yêu cầu phần tử tiếp theo.

### 1.2. Nhiều thread cùng truy cập

Giả sử một thread duyệt **ArrayList**, trong khi thread khác thêm hoặc xóa phần tử. Nếu không có đồng bộ hóa, thao tác đọc và ghi có thể xen kẽ ngoài dự đoán:

~~~java
List<String> names = new ArrayList<>();

// Thread A
for (String name : names) {
    process(name);
}

// Thread B
names.add("Lan");
~~~

Đây là truy cập đồng thời không được bảo vệ. Thread A có thể thấy trạng thái collection thay đổi giữa các lần gọi iterator; thread B cũng có thể ghi trong khi thread A đọc. Kết quả có thể là **ConcurrentModificationException**, dữ liệu quan sát không nhất quán, cập nhật bị mất hoặc hành vi khó dự đoán khác.

Không có bảo đảm rằng một race condition sẽ luôn tạo ra **ConcurrentModificationException**. Ngoại lệ có thể xuất hiện hoặc không, tùy implementation, thời điểm và cách các thao tác xen kẽ.

### 1.3. So sánh nhanh

| Khía cạnh | Sửa trong cùng một thread | Tranh chấp giữa nhiều thread |
|---|---|---|
| Số thread | Một thread cũng đủ gây lỗi | Có ít nhất hai thread truy cập cùng trạng thái |
| Nguyên nhân | Sửa cấu trúc collection ngoài iterator đang duyệt | Đọc/ghi hoặc ghi/ghi không được phối hợp bằng đồng bộ hóa |
| Ví dụ | Gọi **list.remove()** bên trong vòng **for-each** | Một thread duyệt, thread khác gọi **add()** |
| Vai trò của ConcurrentModificationException | Có thể phát hiện thao tác sửa ngoài iterator | Có thể xuất hiện nhưng không đáng tin cậy để phát hiện race |
| Cách xử lý | Dùng iterator để sửa, **removeIf()** hoặc tạo collection kết quả | Dùng khóa chung hoặc collection concurrent theo đúng ngữ nghĩa |

## 2. ConcurrentModificationException là gì?

Một số collection như **ArrayList** dùng cơ chế fail-fast. Collection theo dõi thay đổi cấu trúc bằng một bộ đếm nội bộ. Khi iterator được tạo, nó ghi nhận phiên bản cấu trúc hiện tại. Nếu một thao tác làm thay đổi cấu trúc xảy ra ngoài iterator, giá trị ghi nhận có thể không còn khớp với collection.

Với iterator của **ArrayList**, những thay đổi cấu trúc thường gồm thêm hoặc xóa phần tử. Thay thế giá trị tại một vị trí bằng **set()** không làm thay đổi kích thước hay cấu trúc theo nghĩa này. Tuy nhiên, điều đó không làm cho việc truy cập đồng thời trở nên an toàn.

Mô hình khái quát:

~~~mermaid
flowchart TD
    A["Tạo iterator"] --> B["Ghi nhận phiên bản cấu trúc"]
    B --> C["Đọc phần tử"]
    C --> D{"Phiên bản còn khớp?"}
    D -->|Có| E["Tiếp tục duyệt"]
    E --> C
    D -->|Không| F["Có thể ném ConcurrentModificationException"]
~~~

Đây là mô tả khái niệm. Cách kiểm tra và thời điểm phát hiện phụ thuộc implementation; không nên xem sơ đồ là cam kết rằng mọi thay đổi đều được phát hiện ngay lập tức.

### 2.1. Fail-fast chỉ là best-effort

Tài liệu Java nhấn mạnh rằng hành vi fail-fast không thể được bảo đảm tuyệt đối. Collection không thể luôn biết chắc mọi thay đổi bất hợp lệ, đặc biệt khi nhiều thread cùng truy cập mà không đồng bộ hóa.

Vì vậy:

- Không dùng **ConcurrentModificationException** như cơ chế khóa hoặc đồng bộ hóa.
- Không bắt ngoại lệ này để quyết định rằng dữ liệu vẫn an toàn để tiếp tục sử dụng.
- Không viết test yêu cầu mọi thay đổi cấu trúc đều phải ném ngoại lệ.
- Không suy ra số lượng thread từ tên hoặc sự xuất hiện của ngoại lệ.

Fail-fast giúp phát hiện một số lỗi lập trình sớm. Trách nhiệm bảo vệ trạng thái dùng chung vẫn thuộc về thiết kế đồng bộ hóa của ứng dụng.

### 2.2. Thay đổi phần tử và thay đổi cấu trúc

Với **ArrayList**, cần phân biệt thay thế một giá trị với thay đổi kích thước:

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

names.set(1, "Bao"); // Thay giá trị, không thay đổi kích thước

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Lệnh **set()** không phải thay đổi cấu trúc nên thông thường không làm iterator fail-fast của **ArrayList** mất hiệu lực. Iterator có thể đọc giá trị mới khi đi đến vị trí đó. Nhưng nếu một thread khác gọi **set()** đồng thời trong khi thread đang đọc, vẫn cần đồng bộ hóa để bảo đảm khả năng nhìn thấy và tính nhất quán của dữ liệu.

## 3. Cách sửa collection an toàn trong một thread

Nếu chỉ có một thread và mục tiêu là lọc hoặc xóa phần tử trong lúc duyệt, hãy dùng thao tác được iterator hoặc collection cung cấp.

### 3.1. Dùng Iterator.remove()

**Iterator.remove()** xóa phần tử vừa được trả về bởi **next()** và cho phép iterator cập nhật trạng thái của chính nó:

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "", "Binh", ""));

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh]
~~~

Nếu cần duyệt hai chiều, **ListIterator.remove()** cũng có thể xóa phần tử vừa được trả về bởi **next()** hoặc **previous()**, khi implementation hỗ trợ.

Các quy tắc trạng thái vẫn áp dụng: phải có một lần di chuyển thành công trước khi gọi **remove()**, và không được gọi xóa hai lần liên tiếp mà chưa di chuyển tiếp. Nếu iterator không hỗ trợ xóa, thao tác ném **UnsupportedOperationException**.

### 3.2. Dùng Collection.removeIf()

Nếu mục tiêu là xóa mọi phần tử thỏa điều kiện, **removeIf(predicate)** thường diễn đạt ý định rõ hơn:

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "", "Binh", ""));

names.removeIf(String::isEmpty);

System.out.println(names); // [An, Binh]
~~~

**removeIf()** có từ Java 8. Implementation của collection quản lý quá trình xóa theo hợp đồng của nó. Collection không hỗ trợ xóa có thể ném **UnsupportedOperationException**.

Predicate không nên tự sửa cấu trúc của chính collection đang được **removeIf()** xử lý. Hãy để predicate chỉ quyết định phần tử có cần xóa hay không.

### 3.3. Tạo collection kết quả mới

Khi muốn giữ nguyên nguồn hoặc không biết nguồn có hỗ trợ xóa hay không, hãy tạo collection kết quả:

~~~java
static List<String> nonEmptyNames(Iterable<String> source) {
    List<String> result = new ArrayList<>();

    for (String name : source) {
        if (name != null && !name.isEmpty()) {
            result.add(name);
        }
    }

    return result;
}
~~~

Cách này chỉ cần nguồn hỗ trợ duyệt. Nó không sửa collection ban đầu, phù hợp với danh sách chỉ đọc hoặc API nhận **Iterable** tổng quát. Đổi lại, kết quả cần thêm bộ nhớ O(n) trong trường hợp giữ lại n phần tử.

## 4. Cách bảo vệ collection khi có nhiều thread

Sửa collection từ một thread khác trong lúc đang duyệt không thể được giải quyết chỉ bằng **Iterator.remove()**. Cần một chính sách đồng bộ hóa được mọi thread liên quan tuân thủ.

### 4.1. Dùng synchronizedList và khóa trong toàn bộ lượt duyệt

**Collections.synchronizedList(list)** bọc một danh sách bằng các thao tác được đồng bộ hóa. Tuy nhiên, iterator trả về không tự đồng bộ hóa toàn bộ quá trình duyệt. Tài liệu Java yêu cầu khóa trên chính wrapper trong suốt thời gian duyệt:

~~~java
List<String> names = Collections.synchronizedList(
        new ArrayList<>(Arrays.asList("An", "Binh", "Chi")));

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
~~~

Các thread khác khi gọi phương thức trên wrapper cần lấy cùng khóa. Trong khi thread duyệt giữ khóa, các thao tác thông qua wrapper phải chờ đến khi khối đồng bộ kết thúc.

Nếu thực hiện nhiều thao tác cần nhất quán như kiểm tra rồi thêm, hãy đặt toàn bộ chuỗi thao tác trong cùng vùng khóa. Đồng bộ từng lời gọi riêng lẻ không tự làm cho một chuỗi nhiều bước trở thành nguyên tử.

Không lấy khóa trên danh sách nền thay vì wrapper nếu các thread khác đang đồng bộ trên wrapper. Mọi bên phải dùng cùng một đối tượng khóa.

### 4.2. Dùng collection concurrent

Java cung cấp các collection được thiết kế cho truy cập đồng thời. Iterator của chúng có hợp đồng khác nhau; cần chọn theo mức nhất quán mà ứng dụng cần.

| Collection | Hành vi iterator | Khi phù hợp |
|---|---|---|
| **ConcurrentHashMap** và các view của nó | Weakly consistent; không ném **ConcurrentModificationException** chỉ vì map thay đổi | Duyệt map trong khi thread khác cập nhật, chấp nhận nhìn thấy một phần thay đổi |
| **ConcurrentLinkedQueue** | Weakly consistent | Hàng đợi nhiều producer/consumer, cần duyệt an toàn trong lúc hoạt động |
| **CopyOnWriteArrayList** | Snapshot tại thời điểm tạo iterator | Rất nhiều lượt đọc, ít ghi; cần lượt duyệt ổn định |
| **Collections.synchronizedList()** | Iterator thường, caller phải khóa ngoài khi duyệt | Muốn giữ một List có thao tác được tuần tự hóa qua một khóa chung |

**Weakly consistent** nghĩa là iterator có thể phản ánh một số thay đổi xảy ra sau khi iterator được tạo, nhưng không hứa rằng sẽ thấy tất cả thay đổi hoặc thấy chúng tại một thời điểm snapshot duy nhất. Nó không ném **ConcurrentModificationException** chỉ vì collection thay đổi trong lúc duyệt.

**Snapshot iterator** như của **CopyOnWriteArrayList** đọc phiên bản mảng được chụp lúc tạo iterator. Thay đổi sau đó không xuất hiện trong lượt duyệt đang chạy. Mỗi thao tác ghi phải tạo bản sao mảng, nên kiểu này phù hợp hơn với workload đọc nhiều, ghi ít.

### 4.3. Collection concurrent không biến mọi chuỗi thao tác thành giao dịch

Một collection concurrent bảo vệ các thao tác mà API của nó cam kết. Nó không tự bảo đảm một quy trình nghiệp vụ gồm nhiều bước là nguyên tử.

Ví dụ, kiểm tra kích thước rồi thêm phần tử:

~~~java
if (queue.size() < limit) {
    queue.add(task);
}
~~~

Hai thread có thể cùng thấy kích thước nhỏ hơn giới hạn rồi cả hai cùng thêm. Nếu yêu cầu là không bao giờ vượt giới hạn, cần một cơ chế phối hợp nguyên tử phù hợp, chẳng hạn semaphore, khóa hoặc một cấu trúc dữ liệu chuyên biệt. Không thể dựa vào việc từng thao tác trên collection concurrent là thread-safe để suy ra toàn bộ chuỗi trên cũng an toàn.

## 5. Không chia sẻ một iterator có trạng thái giữa các thread

Iterator giữ trạng thái như cursor hoặc tham chiếu phần tử kế tiếp. **Iterator** và **ListIterator** thông thường không được thiết kế để nhiều thread cùng gọi **next()**, **previous()** hay **remove()** trên cùng một đối tượng mà không có đồng bộ hóa.

~~~java
Iterator<String> iterator = names.iterator();

// Thread A
if (iterator.hasNext()) {
    process(iterator.next());
}

// Thread B
if (iterator.hasNext()) {
    process(iterator.next());
}
~~~

Nếu hai đoạn chạy xen kẽ, một thread có thể làm tiến cursor trước khi thread còn lại gọi **next()**. Ngay cả khi mỗi lần gọi riêng lẻ không ném ngoại lệ, việc phối hợp giữa **hasNext()** và **next()** không được bảo vệ như một thao tác nguyên tử.

Nếu cần chia công việc cho nhiều thread, hãy dùng cơ chế chia dữ liệu hoặc collection concurrent phù hợp. Không đưa cùng một iterator vào nhiều tác vụ độc lập rồi kỳ vọng mỗi tác vụ nhận một phần tử riêng. Nếu bắt buộc dùng chung iterator, phải khóa quanh toàn bộ chuỗi kiểm tra và lấy phần tử, đồng thời cân nhắc việc khóa có thể làm mất lợi ích song song.

## 6. Chọn chiến lược theo tình huống

| Tình huống | Cách xử lý nên chọn |
|---|---|
| Một thread cần xóa phần tử đang duyệt | **Iterator.remove()** hoặc **ListIterator.remove()** |
| Một thread cần lọc collection theo điều kiện | **removeIf()** hoặc tạo collection kết quả |
| Một thread thay đổi collection qua **set()** nhưng không đổi cấu trúc | Hiểu hợp đồng của collection; vẫn tránh truy cập đồng thời không đồng bộ |
| Nhiều thread cùng dùng một List mutable | Dùng khóa chung hoặc wrapper đồng bộ hóa và khóa ngoài khi duyệt |
| Nhiều thread đọc/ghi với ngữ nghĩa cập nhật đồng thời | Chọn collection concurrent có iterator phù hợp |
| Đọc nhiều, ghi ít, muốn snapshot khi duyệt | **CopyOnWriteArrayList** |
| Nhiều bước cần nhất quán như một đơn vị | Khóa hoặc transaction ở tầng ứng dụng; collection concurrent đơn lẻ có thể chưa đủ |

Trước khi chọn giải pháp, hãy xác định rõ:

1. Có bao nhiêu thread có thể truy cập collection?
2. Có thao tác nào làm thay đổi cấu trúc trong khi iterator đang chạy không?
3. Lượt duyệt cần snapshot hay chấp nhận nhìn thấy một phần thay đổi?
4. Các thao tác cần nguyên tử chỉ là một lời gọi hay gồm nhiều bước?
5. Iterator có được chia sẻ giữa các thread không?

## 7. Kiểm thử hai loại lỗi mà không phụ thuộc lịch chạy thread

### 7.1. Kiểm thử sửa cấu trúc trong cùng một thread

Đây là trường hợp xác định được với iterator fail-fast của **ArrayList**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CollectionMutationTest {
    @Test
    void externalStructuralChangeCanInvalidateArrayListIterator() {
        List<String> names =
                new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
        Iterator<String> iterator = names.iterator();

        assertEquals("An", iterator.next());
        names.remove("Binh"); // Cùng thread nhưng sửa ngoài iterator

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void iteratorRemoveIsTheSupportedSingleThreadRemovalPath() {
        List<String> names =
                new ArrayList<>(Arrays.asList("An", "", "Binh"));
        Iterator<String> iterator = names.iterator();

        while (iterator.hasNext()) {
            if (iterator.next().isEmpty()) {
                iterator.remove();
            }
        }

        assertEquals(Arrays.asList("An", "Binh"), names);
    }

    @Test
    void removeIfFiltersWithoutExternalStructuralMutation() {
        List<String> names =
                new ArrayList<>(Arrays.asList("An", "", "Binh"));

        names.removeIf(String::isEmpty);

        assertEquals(Arrays.asList("An", "Binh"), names);
    }
}
~~~

Test đầu chứng minh rằng **ConcurrentModificationException** có thể xảy ra trong một thread. Nó kiểm tra hành vi fail-fast của **ArrayList**, không phải một bảo đảm rằng mọi implementation đều phải ném ngoại lệ tương tự.

### 7.2. Kiểm thử collection concurrent theo hợp đồng của nó

Với collection concurrent, hãy kiểm tra những bảo đảm cụ thể như snapshot hoặc khả năng duyệt mà không bị fail-fast. Ví dụ với **CopyOnWriteArrayList**:

~~~java
@Test
void copyOnWriteIteratorKeepsSnapshotCreatedEarlier() {
    CopyOnWriteArrayList<String> names =
            new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
    Iterator<String> iterator = names.iterator();

    names.add("Chi");

    List<String> observed = new ArrayList<>();
    iterator.forEachRemaining(observed::add);

    assertEquals(Arrays.asList("An", "Binh"), observed);
    assertEquals(3, names.size());
}
~~~

Đặt test này trong cùng lớp **CollectionMutationTest** và thêm import **CopyOnWriteArrayList** nếu dùng chung file kiểm thử ở trên.

Không nên viết test đa luồng chỉ chờ **ConcurrentModificationException** rồi xem đó là tiêu chí thành công. Lịch chạy của thread không xác định và fail-fast không phải cơ chế phát hiện race được bảo đảm. Test concurrency nên đồng bộ hóa điểm bắt đầu/kết thúc bằng latch hoặc barrier, kiểm tra các invariant mà API cam kết, và tránh phụ thuộc vào một thứ tự xen kẽ tình cờ.

## 8. Quy tắc thực hành

- **ConcurrentModificationException** có thể xảy ra trong một thread; tên ngoại lệ không chứng minh có truy cập đồng thời.
- Fail-fast chỉ best-effort, không thay thế khóa và không bảo vệ dữ liệu.
- Khi một thread cần xóa phần tử đang duyệt, dùng thao tác của iterator hoặc **removeIf()**.
- Khi nhiều thread truy cập collection mutable, phải có chính sách đồng bộ hóa hoặc dùng collection concurrent.
- Đọc rõ khác biệt giữa iterator fail-fast, weakly consistent và snapshot.
- Không chia sẻ iterator có trạng thái cho nhiều thread nếu không đồng bộ hóa toàn bộ thao tác cần thiết.
- Collection concurrent bảo vệ các thao tác theo hợp đồng của nó, không tự làm mọi chuỗi nghiệp vụ nhiều bước trở thành nguyên tử.

Phân biệt sửa đổi trong một luồng với tranh chấp giữa nhiều luồng giúp chọn đúng cách khắc phục. Với một thread, hãy giữ cho iterator quản lý các thay đổi mà nó hỗ trợ. Với nhiều thread, hãy thiết kế đồng bộ hóa và ngữ nghĩa nhất quán ở cấp collection hoặc ứng dụng; đừng dùng **ConcurrentModificationException** làm hàng rào bảo vệ.
