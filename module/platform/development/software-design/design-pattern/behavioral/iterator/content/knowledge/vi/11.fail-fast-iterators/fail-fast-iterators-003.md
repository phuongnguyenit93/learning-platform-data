# Vì sao không dùng ConcurrentModificationException để bảo đảm đồng bộ

`ConcurrentModificationException` (CME) là tín hiệu cho biết một iterator fail-fast đã phát hiện một thay đổi collection mà nó xem là không hợp lệ trong lúc duyệt. Ngoại lệ này giúp phát hiện sớm một số lỗi lập trình, nhưng **không khóa collection, không điều phối các luồng và không bảo đảm mọi thay đổi đồng thời đều bị phát hiện**. Vì vậy, không thể dùng việc chờ CME, bắt CME hoặc dựa vào nó để làm cơ chế đồng bộ hóa.

Tên ngoại lệ dễ gây hiểu nhầm: “concurrent modification” không nhất thiết có nghĩa là có nhiều thread. Một luồng duy nhất cũng có thể gây CME nếu sửa cấu trúc collection trực tiếp trong khi iterator đang hoạt động. Ngược lại, hai luồng cùng truy cập một collection không đồng bộ có thể tạo ra race condition mà iterator không ném CME. Muốn an toàn khi truy cập đồng thời, ứng dụng phải dùng khóa hoặc cấu trúc dữ liệu concurrent có hợp đồng phù hợp.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích mục đích và giới hạn của iterator fail-fast.
- Phân biệt lỗi sửa collection trong một luồng với truy cập đồng thời từ nhiều luồng.
- Giải thích vì sao CME không cung cấp mutual exclusion, atomicity hay memory visibility.
- Chọn cách đồng bộ hóa khi duyệt collection có thể bị thread khác thay đổi.
- So sánh synchronized collection, snapshot iterator và weakly consistent iterator.
- Viết kiểm thử xác nhận hành vi fail-fast mà không xem CME là bảo đảm an toàn luồng.

## Iterator fail-fast phát hiện điều gì?

Nhiều collection trong Java, chẳng hạn `ArrayList` và `HashMap`, cung cấp iterator fail-fast. Iterator ghi nhận trạng thái cấu trúc của collection tại thời điểm được tạo. Khi một thao tác duyệt tiếp theo phát hiện trạng thái đã thay đổi ngoài những thao tác được thực hiện thông qua chính iterator, nó có thể ném `ConcurrentModificationException`.

Trong các implementation như `ArrayList`, cơ chế thường dựa trên bộ đếm thay đổi cấu trúc:

- Collection tăng `modCount` khi có thay đổi cấu trúc, ví dụ thêm hoặc xóa phần tử.
- Iterator lưu giá trị tại thời điểm tạo trong `expectedModCount`.
- Khi gọi `next()` hoặc một thao tác liên quan, iterator so sánh hai giá trị.
- Nếu khác nhau, iterator ném CME.

Đây là cách triển khai phổ biến, không phải một giao thức khóa được quy định cho mọi collection. Khái niệm “thay đổi cấu trúc” cũng phụ thuộc collection. Với `ArrayList`, thay phần tử tại vị trí có sẵn bằng `set()` thường không làm thay đổi cấu trúc; thêm hoặc xóa phần tử thì có. Các collection khác có thể có quy tắc riêng.

Ví dụ một lỗi có thể xuất hiện ngay cả trong một luồng:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Bình")) {
        names.remove(name); // Sửa collection ngoài iterator.
    }
}
```

Sau khi `names.remove(name)` thay đổi cấu trúc danh sách, lần thao tác tiếp theo của iterator có thể phát hiện `modCount` khác `expectedModCount` và ném CME. Đây không phải tình huống có hai thread; một thread đã tự làm iterator mất hiệu lực.

Nếu mục tiêu là xóa phần tử đang duyệt, hãy dùng `Iterator.remove()` khi iterator hỗ trợ:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Bình")) {
        iterator.remove();
    }
}
```

Hoặc dùng `removeIf()` khi điều kiện xóa có thể biểu diễn bằng predicate:

```java
names.removeIf(name -> name.startsWith("B"));
```

Các cách này thể hiện rõ thao tác thay đổi dữ liệu và cho phép collection quản lý trạng thái duyệt theo hợp đồng của nó.

## Vì sao CME không phải cơ chế đồng bộ hóa?

Đồng bộ hóa cần bảo đảm các thao tác phối hợp theo một quy tắc có thể dự đoán. CME không cung cấp những bảo đảm đó.

| Bảo đảm cần có | Đồng bộ hóa thực sự cần gì? | CME có cung cấp không? |
|---|---|---|
| Mutual exclusion | Chỉ một thread tại một thời điểm được vào vùng tới hạn theo cùng một khóa | Không. Ngoại lệ không khóa collection |
| Memory visibility | Quan hệ happens-before để thread đọc thấy các ghi phù hợp của thread khác | Không. Việc ném/bắt CME không tạo giao thức visibility cho dữ liệu collection |
| Atomicity | Một chuỗi thao tác được thực hiện như một đơn vị không bị xen ngang | Không. Iterator có thể đọc một phần rồi mới phát hiện thay đổi |
| Phát hiện mọi race | Cơ chế kiểm soát truy cập hoặc công cụ đồng bộ có quy tắc xác định | Không. Fail-fast chỉ là best-effort |
| Khôi phục trạng thái | Quy tắc rollback, retry hoặc xây dựng lại dữ liệu | Không. CME không hoàn tác thay đổi đã xảy ra |

Một thread có thể thay đổi collection sau khi iterator kiểm tra `modCount` nhưng trước khi iterator đọc liên kết hoặc phần tử tiếp theo. Nếu không có khóa hoặc cơ chế đồng bộ phù hợp, các thao tác đó có thể xen kẽ. Một lần kiểm tra phát hiện được thay đổi ở một thời điểm không làm cho những lần đọc trước và sau trở thành nguyên tử.

Đối với nhiều thread, các biến trạng thái nội bộ như bộ đếm sửa đổi của collection thông thường cũng không nhất thiết được đọc/ghi qua `volatile`, khóa hoặc atomic operation. Không được giả định thread đọc iterator sẽ luôn nhìn thấy mọi lần ghi của thread khác. Theo Java Memory Model, ứng dụng phải tạo quan hệ happens-before thích hợp, ví dụ bằng cùng một monitor, lock, volatile protocol hoặc cấu trúc concurrent được thiết kế cho mục đích đó.

Tài liệu Java mô tả hành vi fail-fast là best-effort và cảnh báo không thể bảo đảm chắc chắn trong sự hiện diện của sửa đổi đồng thời không được đồng bộ hóa. Vì vậy, CME chỉ nên được xem là tín hiệu phát hiện lỗi, không phải điều kiện để quyết định dữ liệu có an toàn hay không.

## Một race condition không nhất thiết tạo ra CME

Giả sử thread A đang duyệt một `ArrayList`, còn thread B thêm phần tử. Một số kết quả có thể xảy ra:

1. Thread A quan sát thấy bộ đếm thay đổi và ném CME.
2. Thread A không quan sát thấy thay đổi đúng lúc kiểm tra và tiếp tục một phần thao tác.
3. Các thao tác đọc và ghi xen kẽ theo thứ tự khác nhau, tạo kết quả không nhất quán với kỳ vọng của ứng dụng.

Không có bảo đảm rằng mọi lần chạy sẽ đi theo cùng một nhánh. Việc thử nghiệm thấy CME xuất hiện nhiều lần cũng không biến hành vi best-effort thành bảo đảm của API.

Ngoài ra, bắt CME rồi tiếp tục dùng iterator cũ là cách xử lý không an toàn:

```java
try {
    while (iterator.hasNext()) {
        process(iterator.next());
    }
} catch (ConcurrentModificationException ex) {
    // Không nên giả định iterator vẫn có trạng thái hợp lệ để tiếp tục.
}
```

Sau CME, iterator có thể không còn đáp ứng mục tiêu của lượt duyệt. Nếu nghiệp vụ cần thử lại, hãy tạo một lượt duyệt mới trên dữ liệu được bảo vệ bằng chính sách đồng bộ hoặc snapshot phù hợp. Việc bắt ngoại lệ không thay thế bước đó.

## Cách 1: Đồng bộ hóa toàn bộ lượt duyệt

Nếu cần dùng collection thông thường giữa nhiều thread, một cách đơn giản là bảo vệ cả thao tác đọc, ghi và toàn bộ lượt duyệt bằng cùng một khóa. Với `Collections.synchronizedList`, tài liệu yêu cầu client đồng bộ thủ công trên chính đối tượng list khi lặp qua nó.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> shared = Collections.synchronizedList(new ArrayList<>());
shared.add("An");
shared.add("Bình");

// Reader giữ monitor trong suốt lượt duyệt.
synchronized (shared) {
    Iterator<String> iterator = shared.iterator();
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

Các phương thức của synchronized wrapper tự đồng bộ trên cùng monitor. Vì vậy, thread ghi dùng `shared.add(...)` cũng phải lấy monitor đó; thao tác thêm sẽ chờ cho đến khi reader rời khỏi khối `synchronized`. Nếu thread khác sửa một backing list riêng hoặc truy cập collection qua đường không tuân theo cùng khóa, bảo vệ này không còn đủ.

Điểm cốt yếu là khóa được giữ **trong toàn bộ thời gian duyệt**, không chỉ lúc lấy iterator hoặc gọi từng `next()`. Nếu nhả khóa giữa các lần gọi, thread khác vẫn có thể thay đổi collection giữa hai bước. Cần cân nhắc thời gian giữ khóa vì lượt duyệt dài có thể làm các thread ghi phải chờ lâu.

Với collection tự cài đặt, có thể dùng `synchronized` method hoặc `ReentrantLock`, miễn là tất cả thao tác đọc/ghi liên quan và lượt duyệt tuân theo cùng một quy tắc khóa. Không nên khóa một đối tượng trong khi writer khóa một đối tượng khác.

## Cách 2: Dùng snapshot khi cần lượt đọc ổn định

Nếu reader cần duyệt dữ liệu tại một thời điểm và không cần nhìn thấy cập nhật mới trong lượt đó, snapshot là một lựa chọn. Snapshot được tạo dưới cơ chế đồng bộ phù hợp, sau đó reader duyệt bản sao mà không giữ khóa trong toàn bộ quá trình xử lý.

Ví dụ với synchronized list:

```java
List<String> snapshot;
synchronized (shared) {
    snapshot = new ArrayList<>(shared);
}

for (String item : snapshot) {
    process(item);
}
```

Việc sao chép diễn ra khi giữ cùng monitor mà writer sử dụng, nên danh sách được chụp nhất quán theo chính sách khóa đó. Sau khi bản sao được tạo, writer có thể tiếp tục thay đổi `shared` trong khi reader xử lý snapshot.

Một số điểm cần cân nhắc:

- Tạo snapshot thường tốn O(n) thời gian và O(n) bộ nhớ.
- Bản sao danh sách thường là **bản sao nông**: các tham chiếu phần tử được sao chép, còn đối tượng phần tử mutable vẫn được chia sẻ.
- Nếu cần snapshot sâu, phải định nghĩa cách sao chép đối tượng theo quy tắc miền nghiệp vụ.
- Nếu sao chép collection trong khi writer sửa mà không có khóa hoặc cơ chế snapshot an toàn, bản sao vẫn có thể không nhất quán.

`CopyOnWriteArrayList` là một lựa chọn khác cho workload có nhiều lượt đọc và ít ghi. Iterator của nó duyệt một snapshot mảng tại thời điểm iterator được tạo, không ném CME do các lần ghi sau đó và không hỗ trợ `Iterator.remove()`. Đổi lại, mỗi lần ghi tạo bản sao mảng mới, nên chi phí ghi và bộ nhớ có thể cao.

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names = new CopyOnWriteArrayList<>();
names.add("An");
names.add("Bình");

Iterator<String> snapshotIterator = names.iterator();
names.add("Chi");

while (snapshotIterator.hasNext()) {
    System.out.println(snapshotIterator.next()); // Chỉ thấy An, Bình.
}
```

Iterator được tạo trước khi thêm Chi nên vẫn duyệt snapshot gồm An và Bình. Iterator mới được tạo sau đó sẽ nhìn thấy cả ba phần tử. Đây là chính sách snapshot của collection, không phải bằng chứng rằng CME có thể đồng bộ hóa một `ArrayList`.

## Cách 3: Chọn collection concurrent theo hợp đồng cần thiết

Một số collection trong `java.util.concurrent` được thiết kế cho truy cập đồng thời và cung cấp iterator weakly consistent hoặc snapshot. Những iterator này không dùng CME làm cơ chế điều phối. Client cần hiểu rõ mức nhất quán mà từng collection cung cấp.

| Collection | Hành vi iterator điển hình | Khi phù hợp |
|---|---|---|
| `ConcurrentHashMap` | Weakly consistent; không ném CME do cập nhật đồng thời; có thể phản ánh một số thay đổi trong lúc duyệt | Duyệt map trong khi thread khác cập nhật, không cần snapshot tuyệt đối |
| `ConcurrentLinkedQueue` | Weakly consistent; có thể quan sát phần tử theo hợp đồng của queue trong khi cập nhật đồng thời | Hàng đợi concurrent cần duyệt không khóa toàn bộ |
| `CopyOnWriteArrayList` | Snapshot tại thời điểm tạo iterator; không nhìn thấy ghi sau thời điểm đó | Nhiều reader, ít writer và cần lượt duyệt ổn định |
| `Collections.synchronizedList` | Các thao tác riêng được đồng bộ; client phải giữ monitor trong toàn bộ lượt duyệt | Muốn dùng list thông thường với một khóa chung |

Weakly consistent không có nghĩa là snapshot. Iterator có thể nhìn thấy một số cập nhật sau khi tạo, nhưng không nhất thiết nhìn thấy tất cả thay đổi xảy ra trong lúc duyệt. Nếu thuật toán cần một trạng thái chính xác tại một thời điểm, hãy chọn snapshot hoặc khóa để bảo vệ thao tác chụp dữ liệu.

Không nên chuyển collection sang loại concurrent chỉ để tránh CME. Hãy chọn dựa trên thứ tự, tính nhất quán, tần suất đọc/ghi, khả năng chấp nhận dữ liệu cũ và chi phí bộ nhớ.

## So sánh các lựa chọn

| Nhu cầu | Giải pháp nên xem xét | Đánh đổi |
|---|---|---|
| Một thread xóa phần tử đang duyệt | `Iterator.remove()` hoặc `removeIf()` | Chỉ áp dụng nếu collection hỗ trợ thao tác xóa |
| Nhiều thread cùng dùng list và cần trạng thái được bảo vệ | Synchronized wrapper hoặc lock chung | Phải giữ khóa trong toàn bộ lượt duyệt; có thể giảm mức song song |
| Reader cần ảnh chụp ổn định rồi xử lý lâu | Tạo snapshot dưới khóa hoặc dùng collection copy-on-write | Tốn bộ nhớ; bản sao thường nông |
| Đọc trong khi cập nhật, chấp nhận quan sát weakly consistent | Collection concurrent phù hợp | Không có snapshot nhất quán tuyệt đối |
| Muốn phát hiện lỗi sửa collection trong lúc duyệt đơn luồng | Iterator fail-fast | Chỉ là best-effort, không phải cơ chế bảo vệ |

## Kiểm thử bằng JUnit 5

Kiểm thử fail-fast nên xác nhận hành vi cụ thể của implementation, không khẳng định rằng CME luôn xuất hiện khi có nhiều thread. Có thể dùng một thay đổi cấu trúc xác định trong cùng thread để kiểm tra iterator của `ArrayList`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class FailFastIteratorTest {
    @Test
    void arrayListIteratorDetectsExternalStructuralChange() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        values.add("C"); // Thay đổi cấu trúc ngoài iterator.

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void iteratorRemoveIsAnAllowedMutationPath() {
        List<String> values = new ArrayList<>(List.of("A", "B", "C"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals("B", iterator.next());
        assertEquals(List.of("B", "C"), values);
    }
}
```

Có thể kiểm thử chính sách snapshot của `CopyOnWriteArrayList`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class SnapshotIteratorTest {
    @Test
    void copyOnWriteIteratorSeesSnapshotAtCreation() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(List.of("A", "B"));
        Iterator<String> iterator = values.iterator();

        values.add("C");

        List<String> seen = new ArrayList<>();
        iterator.forEachRemaining(seen::add);

        assertEquals(List.of("A", "B"), seen);
        assertEquals(List.of("A", "B", "C"), values);
    }
}
```

Hai kiểm thử này chứng minh hai hợp đồng khác nhau: iterator fail-fast của `ArrayList` phát hiện một thay đổi cấu trúc ngoài iterator trong tình huống đơn luồng xác định; iterator của `CopyOnWriteArrayList` tiếp tục duyệt snapshot cũ. Chúng không chứng minh CME là cách đồng bộ thread.

Để kiểm thử logic đồng bộ hóa nhiều thread, hãy kiểm tra chính sách khóa hoặc API concurrent đã chọn bằng các test có điều phối thread rõ ràng. Tránh viết test chỉ khởi chạy hai thread rồi kỳ vọng CME xuất hiện: kết quả đó phụ thuộc lịch thực thi và không phải bảo đảm của Java.

## Lỗi thiết kế thường gặp

- **Bắt CME rồi tiếp tục iterator cũ:** iterator có thể đã mất trạng thái hợp lệ; hãy thiết kế lại lượt duyệt hoặc tạo snapshot mới.
- **Dùng CME như tín hiệu khóa:** ngoại lệ không ngăn thread khác truy cập collection.
- **Chỉ khóa lúc gọi `iterator()`:** writer vẫn có thể sửa collection giữa các lần `hasNext()` và `next()`.
- **Chỉ khóa từng lần đọc:** các bước trong toàn bộ lượt duyệt không còn được bảo vệ như một đơn vị.
- **Cho rằng không có CME nghĩa là không có race:** fail-fast best-effort, nên không ném ngoại lệ không chứng minh dữ liệu an toàn.
- **Coi mọi concurrent iterator là snapshot:** weakly consistent iterator có hợp đồng khác snapshot iterator.
- **Quên đồng bộ writer trên cùng monitor:** synchronized wrapper chỉ giúp khi mọi thao tác phối hợp đúng trên cùng đối tượng khóa.
- **Dùng copy-on-write cho workload ghi dày:** mỗi lần ghi có thể sao chép mảng và làm tăng chi phí đáng kể.

## Ghi nhớ

`ConcurrentModificationException` là tín hiệu phát hiện một số thay đổi collection không phù hợp với iterator fail-fast. Nó có thể xảy ra trong một thread và cũng có thể không xuất hiện khi nhiều thread truy cập không đồng bộ. CME không cung cấp khóa, memory visibility, atomicity hay khả năng rollback. Hãy dùng `Iterator.remove()` cho thao tác xóa được iterator hỗ trợ, đồng bộ hóa toàn bộ lượt duyệt bằng cùng một khóa, tạo snapshot nhất quán hoặc chọn collection concurrent theo mức nhất quán mà ứng dụng cần.
