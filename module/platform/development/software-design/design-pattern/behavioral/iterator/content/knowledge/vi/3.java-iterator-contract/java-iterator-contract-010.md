# Ngoại lệ trong hành động forEachRemaining() và giới hạn bảo đảm trạng thái

Trong Java, **Iterator<E>** cung cấp hai cách duyệt tuần tự thường gặp: client tự điều khiển từng bước bằng **hasNext()** và **next()**, hoặc giao phần tử còn lại cho một hành động bằng **forEachRemaining()**. Cách thứ hai gọn hơn khi cần xử lý toàn bộ phần còn lại, nhưng nó cũng làm thay đổi nơi điều khiển luồng và cách lỗi xuất hiện.

Khi dùng **forEachRemaining()**, cần hiểu rõ ba điều: ngoại lệ từ hành động được truyền về caller, những tác động phụ đã xảy ra không tự được hoàn tác, và hợp đồng chung không đưa ra bảo đảm đủ mạnh để khôi phục vị trí iterator sau khi hành động ném lỗi. Bài học này phân tích hợp đồng đó, cách collection có thể phản ứng khi bị sửa trong lúc duyệt, và cách kiểm thử mà không phụ thuộc vào chi tiết triển khai.

## 1. forEachRemaining() xử lý phần còn lại của lượt duyệt

Phương thức **forEachRemaining(Consumer<? super E> action)** có từ Java 8. Nó gọi hành động được truyền vào cho từng phần tử còn lại của iterator, cho đến khi hết phần tử hoặc hành động ném ngoại lệ.

Phần tử được xem là còn lại dựa trên vị trí hiện tại của iterator tại thời điểm gọi. Nếu client đã gọi **next()** trước đó, phần tử vừa lấy không được xử lý lần nữa:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

System.out.println(iterator.next()); // An
iterator.forEachRemaining(System.out::println);
// Binh
// Chi
~~~

Nếu thứ tự duyệt của iterator được xác định, các hành động được thực hiện theo thứ tự đó. **forEachRemaining()** là thao tác duyệt tuần tự; nó không biến iterator thành một pipeline song song.

### Luồng xử lý cơ bản

Triển khai mặc định của **Iterator** hoạt động tương đương với vòng lặp sau:

~~~java
while (iterator.hasNext()) {
    action.accept(iterator.next());
}
~~~

Trong mỗi vòng:

1. **hasNext()** kiểm tra còn phần tử hay không.
2. **next()** lấy phần tử tiếp theo và cập nhật trạng thái duyệt.
3. **action.accept(element)** xử lý phần tử đó.
4. Vòng lặp tiếp tục cho đến khi hết phần tử hoặc một lời gọi ném ngoại lệ.

Một số iterator có thể ghi đè **forEachRemaining()** để duyệt trực tiếp trên mảng, buffer hoặc cấu trúc nội bộ nhằm giảm chi phí gọi phương thức. Vì vậy, đoạn vòng lặp trên là mô tả triển khai mặc định, không phải lời hứa rằng mọi iterator đều dùng đúng chuỗi lệnh nội bộ này.

~~~mermaid
flowchart TD
    A["Vị trí iterator hiện tại"] --> B{"hasNext()?"}
    B -->|Có| C["next(): lấy phần tử"]
    C --> D["action.accept(element)"]
    D -->|Hoàn tất| B
    D -->|Ném ngoại lệ| E["Truyền ngoại lệ về caller"]
    B -->|Không| F["Kết thúc bình thường"]
~~~

## 2. Ngoại lệ từ action được truyền về caller

Tham số **action** có kiểu **Consumer<? super E>**. Phương thức **accept()** của **Consumer** không khai báo checked exception, nên các hành động thông thường thường ném **RuntimeException** khi có lỗi.

Nếu **action.accept(element)** ném ngoại lệ, **forEachRemaining()** truyền ngoại lệ đó về caller. Việc duyệt dừng tại lỗi đầu tiên; các phần tử tiếp theo chưa được đưa cho action trong lần gọi đó.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<Integer> values = new ArrayList<>(Arrays.asList(10, 20, 30, 40));
Iterator<Integer> iterator = values.iterator();

try {
    iterator.forEachRemaining(value -> {
        System.out.println("Đang xử lý " + value);
        if (value == 30) {
            throw new IllegalStateException("Không xử lý được 30");
        }
    });
} catch (IllegalStateException exception) {
    System.out.println("Dừng vì: " + exception.getMessage());
}
~~~

Với ví dụ trên, action đã chạy cho các giá trị trước điểm lỗi và cho chính giá trị gây lỗi. Giá trị tiếp theo không được xử lý sau khi ngoại lệ thoát khỏi lời gọi. Caller có thể bắt ngoại lệ để ghi log, chuyển thành lỗi ở tầng cao hơn hoặc dừng quy trình.

Không có cơ chế tự động thử lại action. Nếu cần retry, caller phải thiết kế rõ phần tử nào được phép thử lại, thao tác nào có thể lặp an toàn và cách ghi nhận kết quả đã hoàn tất.

### 2.1. Các nguồn ngoại lệ cần phân biệt

| Nguồn | Hành vi cần hiểu |
|---|---|
| **action** là null | Hợp đồng yêu cầu ném **NullPointerException**. |
| **action.accept(element)** ném ngoại lệ | Ngoại lệ được truyền về caller; quá trình xử lý dừng tại đó. |
| **hasNext()** hoặc **next()** ném ngoại lệ | Ngoại lệ từ iterator truyền ra ngoài; **forEachRemaining()** không tự sửa nguồn dữ liệu. |
| Iterator phát hiện thay đổi cấu trúc | Có thể ném **ConcurrentModificationException** nếu implementation dùng cơ chế fail-fast. |

Kiểm tra action null nên diễn ra ngay cả khi iterator đang rỗng. Hợp đồng của phương thức quy định **NullPointerException** cho action null; caller không nên dựa vào việc iterator có phần tử hay không để quyết định lỗi này có xuất hiện.

### 2.2. Ngoại lệ không đồng nghĩa với rollback

Giả sử action gửi một yêu cầu đến dịch vụ, ghi một dòng vào file hoặc cập nhật một đối tượng bên ngoài. Nếu hành động đó thực hiện một phần công việc rồi ném ngoại lệ, **forEachRemaining()** không thể tự hoàn tác tác động bên ngoài.

Ví dụ:

~~~java
iterator.forEachRemaining(order -> {
    auditLog.write("Bắt đầu " + order.getId());
    paymentService.charge(order);
});
~~~

Nếu **charge()** thất bại sau khi audit log đã ghi, dòng log vẫn tồn tại. Nếu dịch vụ thanh toán đã ghi nhận giao dịch nhưng client mất kết nối trước khi nhận phản hồi, caller còn phải xử lý khả năng kết quả không rõ ràng. Đây là vấn đề của tính lặp an toàn (idempotency), giao dịch và thiết kế quy trình nghiệp vụ; iterator không cung cấp giao dịch cho action.

Vì vậy:

- Đừng giả định các action trước đó sẽ được chạy ngược để hoàn tác.
- Đừng giả định action gây lỗi chưa tạo tác động phụ.
- Nếu xử lý cần tính nguyên tử, hãy dùng transaction hoặc cơ chế bù trừ ở tầng nghiệp vụ.
- Nếu có retry, thiết kế action có thể lặp an toàn hoặc lưu trạng thái hoàn tất theo từng phần tử.

## 3. Trạng thái iterator sau ngoại lệ không phải điểm phục hồi được bảo đảm

Đây là điểm dễ gây lỗi nhất khi caller muốn tiếp tục duyệt sau khi **forEachRemaining()** thất bại.

Triển khai mặc định gọi **next()** trước khi gọi action. Vì vậy, trong chính triển khai mặc định, iterator đã tiến qua phần tử được đưa vào action trước khi action chạy. Nếu action ném ngoại lệ, vòng lặp kết thúc và iterator đã thực hiện lời gọi **next()** đó.

Tuy nhiên, một lớp iterator có thể ghi đè **forEachRemaining()** để tối ưu. Nó có thể giữ cursor tạm trong biến cục bộ, xử lý nhiều phần tử, rồi chỉ cập nhật trạng thái nội bộ sau khi vòng xử lý hoàn tất. Nếu action ném ngoại lệ giữa chừng, việc cập nhật cursor cuối cùng có thể chưa xảy ra. Một implementation khác có thể cập nhật trạng thái sau mỗi phần tử.

Hợp đồng chung của **Iterator.forEachRemaining()** quy định ngoại lệ được truyền về caller, nhưng không đưa ra một quy tắc phục hồi phổ quát cho vị trí iterator sau ngoại lệ. Do đó, code portable không được giả định rằng:

- Iterator chắc chắn đã tiến qua phần tử làm action thất bại.
- Iterator chắc chắn vẫn đứng trước phần tử làm action thất bại.
- Gọi **next()** sau lỗi sẽ luôn trả về phần tử kế tiếp chưa xử lý.
- Gọi lại **forEachRemaining()** sẽ tiếp tục đúng từ ranh giới công việc đã hoàn tất.
- Có thể gọi **remove()** sau lỗi để xóa chính xác phần tử gây lỗi.

### 3.1. Vì sao không nên tự suy ra cursor từ triển khai mặc định?

Đoạn mã giả của triển khai mặc định giúp hiểu thứ tự gọi **next()** và **accept()**, nhưng một implementation được phép cung cấp cách duyệt tối ưu phù hợp với hợp đồng. Caller chỉ nên dựa vào những bảo đảm công khai của giao diện và tài liệu của lớp cụ thể.

Ví dụ, đoạn sau có thể tạo cảm giác rằng chương trình sẽ tiếp tục ở phần tử sau giá trị 30:

~~~java
try {
    iterator.forEachRemaining(this::process);
} catch (RuntimeException exception) {
    // Có thể ghi log hoặc chuyển lỗi lên tầng gọi.
}

// Không tự giả định rằng next() sẽ trả về phần tử nào tại đây.
~~~

Nếu cần biết chính xác phần tử nào đã hoàn tất, hãy ghi nhận tiến độ trong chính action hoặc một bộ điều phối bên ngoài. Nếu cần quyết định có thể tiếp tục hay phải khởi tạo lượt duyệt mới, hãy thiết kế API nguồn dữ liệu hỗ trợ checkpoint, snapshot hoặc truy vấn theo khóa rõ ràng. Không dùng vị trí nội bộ chưa được đặc tả của iterator làm checkpoint bền vững.

### 3.2. Hành động có thể chạy một phần trước khi lỗi

Một action có thể thay đổi trạng thái rồi mới thất bại:

~~~java
import java.util.function.Consumer;

Consumer<Task> action = task -> {
    task.markStarted();
    validate(task);       // Có thể ném ngoại lệ
    task.markCompleted();
};
~~~

Nếu **validate()** ném ngoại lệ, **markStarted()** có thể đã có hiệu lực trong khi **markCompleted()** chưa chạy. Trạng thái nghiệp vụ của **Task** lúc đó là trạng thái một phần. Caller cần định nghĩa trạng thái lỗi, bước bù trừ hoặc quy trình khôi phục phù hợp. Không nên gộp trạng thái nghiệp vụ này với cursor của iterator: chúng là hai loại trạng thái khác nhau.

## 4. Không sửa collection tùy tiện bên trong action

Hợp đồng của **forEachRemaining()** quy định hành vi không xác định nếu action được chỉ định sửa collection theo bất kỳ cách nào, trừ khi lớp ghi đè phương thức đã quy định chính sách thay đổi đồng thời riêng. Việc sửa có thể bao gồm thêm hoặc xóa phần tử trực tiếp từ collection trong khi lượt duyệt đang chạy.

Ví dụ không nên dùng:

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh"));
Iterator<String> iterator = names.iterator();

iterator.forEachRemaining(name -> {
    if (name.isEmpty()) {
        names.remove(name); // Sửa collection trong action
    }
});
~~~

Với các iterator fail-fast như iterator của **ArrayList**, sửa cấu trúc collection từ bên ngoài iterator có thể dẫn đến **ConcurrentModificationException**. Tuy nhiên, fail-fast là cơ chế phát hiện lỗi best-effort, không phải cơ chế đồng bộ hóa và cũng không phải một bảo đảm rằng mọi lần sửa sai đều sẽ bị phát hiện.

### 4.1. Dùng iterator loop khi cần xóa có kiểm soát

Nếu mục tiêu là vừa duyệt vừa xóa phần tử, hãy dùng **next()** và **remove()** tường minh khi implementation hỗ trợ:

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}
~~~

Iterator quản lý thao tác xóa và cập nhật trạng thái duyệt theo hợp đồng của nó. **remove()** chỉ hợp lệ sau một lần **next()** thành công và chỉ được gọi một lần cho phần tử vừa trả về. Nếu iterator không hỗ trợ xóa, phương thức sẽ ném **UnsupportedOperationException**.

Nếu chỉ cần lọc một collection, có thể cân nhắc **Collection.removeIf(predicate)** khi collection hỗ trợ thao tác đó. Hãy đọc hợp đồng của collection và predicate; không sửa collection một cách lồng ghép trong predicate.

### 4.2. Duyệt đồng thời cần hợp đồng của collection

Không thể dùng **forEachRemaining()** để làm cho collection hoặc iterator trở nên thread-safe. Chia sẻ iterator có trạng thái giữa nhiều thread có thể khiến việc tiêu thụ phần tử không còn được phối hợp đúng. Mỗi thread có iterator riêng cũng chưa đủ nếu các thread cùng thay đổi collection mà không có đồng bộ thích hợp.

Các collection concurrent có thể cung cấp iterator weakly consistent hoặc snapshot, tùy lớp. Chẳng hạn, iterator của **CopyOnWriteArrayList** duyệt snapshot được chụp khi iterator được tạo; các thay đổi sau đó không xuất hiện trong snapshot của lượt duyệt này. Hành vi đó đến từ hợp đồng của collection cụ thể, không phải từ **forEachRemaining()**.

Khi action có thể chạy lâu hoặc gọi dịch vụ bên ngoài, cần đặc biệt thận trọng với thay đổi dữ liệu đồng thời. Hãy chọn một chính sách rõ ràng như khóa, snapshot, collection concurrent hoặc phân trang theo khóa. Không dựa vào việc iterator có ném **ConcurrentModificationException** để bảo vệ tính nhất quán.

## 5. Chọn forEachRemaining() hay vòng lặp tường minh?

| Tình huống | Cách phù hợp |
|---|---|
| Xử lý tất cả phần tử còn lại bằng cùng một action, không cần can thiệp cursor | Dùng **forEachRemaining()**. |
| Muốn dừng theo điều kiện do client quyết định | Dùng vòng lặp **while (hasNext())** và **break**. |
| Cần xóa phần tử hiện tại trong lúc duyệt | Dùng **next()** và **remove()** tường minh nếu được hỗ trợ. |
| Cần kiểm soát tiến độ từng phần tử | Dùng vòng lặp tường minh và lưu tiến độ ở một thành phần có hợp đồng rõ ràng. |
| Action có thể ném ngoại lệ và cần retry chính xác | Thiết kế cơ chế retry/checkpoint riêng; không suy ra vị trí từ iterator sau lỗi. |
| Nguồn có chính sách snapshot hoặc weakly consistent | Dựa vào tài liệu của implementation cụ thể. |

Vòng lặp tường minh giúp caller quyết định thời điểm lấy phần tử, ghi nhận kết quả và xử lý lỗi theo từng phần tử. **forEachRemaining()** phù hợp khi việc xử lý phần còn lại là một thao tác liền mạch và caller không cần điều khiển từng bước.

Nếu action có thể ném lỗi nhưng caller muốn tiếp tục với các phần tử sau, có thể bắt lỗi bên trong action. Cách này thay đổi ngữ nghĩa: ngoại lệ không còn thoát ra khỏi **forEachRemaining()**, nên phương thức tiếp tục duyệt:

~~~java
List<RuntimeException> failures = new ArrayList<>();

iterator.forEachRemaining(value -> {
    try {
        process(value);
    } catch (RuntimeException exception) {
        failures.add(exception);
    }
});

if (!failures.isEmpty()) {
    reportFailures(failures);
}
~~~

Chỉ dùng cách này nếu nghiệp vụ cho phép bỏ qua lỗi của một phần tử và tiếp tục. Nếu lỗi làm các phần tử sau không còn an toàn để xử lý, hãy để ngoại lệ thoát ra và dừng lượt duyệt. Cũng cần cân nhắc bộ nhớ nếu số lỗi có thể lớn; có thể ghi nhận theo lô hoặc dùng một bộ tổng hợp lỗi có giới hạn.

## 6. Kiểm thử ngoại lệ và giới hạn trạng thái

Kiểm thử **forEachRemaining()** nên xác minh các bảo đảm thuộc hợp đồng công khai. Đặc biệt, đừng viết assertion về vị trí iterator sau ngoại lệ nếu lớp cụ thể không công bố bảo đảm đó.

### 6.1. Kiểm tra phần còn lại và thứ tự

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ForEachRemainingTest {
    @Test
    void processesOnlyRemainingElementsInIterationOrder() {
        List<Integer> values = Arrays.asList(1, 2, 3, 4);
        Iterator<Integer> iterator = values.iterator();
        List<Integer> processed = new ArrayList<>();

        assertEquals(Integer.valueOf(1), iterator.next());
        iterator.forEachRemaining(processed::add);

        assertEquals(Arrays.asList(2, 3, 4), processed);
        assertFalse(iterator.hasNext());
    }
}
~~~

### 6.2. Kiểm tra ngoại lệ được truyền ra và dừng action tiếp theo

Đặt phương thức kiểm thử này trong cùng lớp **ForEachRemainingTest** ở mục trước; phương thức dùng các import đã khai báo tại đó.

~~~java
@Test
void relaysActionExceptionAndStopsFurtherActions() {
    Iterator<Integer> iterator = Arrays.asList(1, 2, 3, 4).iterator();
    List<Integer> processed = new ArrayList<>();

    IllegalStateException thrown = assertThrows(
            IllegalStateException.class,
            () -> iterator.forEachRemaining(value -> {
                processed.add(value);
                if (value == 2) {
                    throw new IllegalStateException("stop at two");
                }
            }));

    assertEquals("stop at two", thrown.getMessage());
    assertEquals(Arrays.asList(1, 2), processed);
    // Không kiểm tra next() trả về phần tử nào sau lỗi:
    // hợp đồng chung không bảo đảm vị trí phục hồi đó.
}
~~~

### 6.3. Kiểm tra action null

Đặt phương thức này trong cùng lớp **ForEachRemainingTest**. Dùng **Collections.emptyList()** để tương thích Java 8.

~~~java
@Test
void rejectsNullActionEvenWhenIteratorIsEmpty() {
    Iterator<Integer> iterator = java.util.Collections.<Integer>emptyList().iterator();

    assertThrows(NullPointerException.class,
            () -> iterator.forEachRemaining(null));
}
~~~

### 6.4. Những điều không nên khóa cứng trong test

- Không giả định mọi implementation cập nhật cursor theo cùng một thời điểm khi action ném lỗi.
- Không yêu cầu **ConcurrentModificationException** xuất hiện trong mọi trường hợp sửa collection.
- Không dùng một test của **ArrayList** để suy ra hành vi của mọi iterator tùy biến hoặc collection concurrent.
- Không giả định các tác động phụ của action được rollback khi có ngoại lệ.
- Không kiểm tra thứ tự nếu iterator không công bố thứ tự duyệt.

Nếu sản phẩm phụ thuộc vào hành vi sau lỗi của một iterator cụ thể, hãy kiểm tra tài liệu chính thức của lớp đó và viết test riêng cho implementation đã chọn. Test như vậy là kiểm tra một cam kết cụ thể của implementation, không phải quy tắc chung cho toàn bộ **Iterator<E>**.

## 7. Quy tắc thực hành

Khi dùng **forEachRemaining()**, hãy xác định trước:

1. Action có thể ném ngoại lệ nào và caller sẽ xử lý ngoại lệ đó ở đâu?
2. Những tác động phụ nào có thể đã xảy ra trước khi lỗi được ném?
3. Nghiệp vụ có cho phép bỏ qua một phần tử lỗi và tiếp tục không?
4. Action có sửa collection hoặc gọi code có thể sửa collection không?
5. Nếu cần tiếp tục sau lỗi, tiến độ được lưu ở đâu và có hợp đồng phục hồi nào?
6. Collection đang dùng có chính sách fail-fast, snapshot hay weakly consistent?

**forEachRemaining()** giúp xử lý gọn phần còn lại của một lượt duyệt. Nó bảo đảm action được gọi cho các phần tử theo hợp đồng duyệt cho đến khi hoàn tất hoặc phát sinh ngoại lệ; ngoại lệ từ action được truyền về caller. Nó không cung cấp rollback cho tác động phụ, giao dịch cho collection, hay một checkpoint chung để khôi phục cursor sau lỗi. Giữ rõ ranh giới giữa hợp đồng của iterator, chính sách của collection và trạng thái nghiệp vụ sẽ giúp chương trình xử lý lỗi có thể dự đoán và kiểm thử được.
