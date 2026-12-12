# Phân biệt nhiều iterator độc lập với chia sẻ một iterator giữa các luồng

Khi nhiều luồng cùng cần duyệt một collection, cần phân biệt hai cách tổ chức: mỗi luồng có **Iterator riêng**, hoặc nhiều luồng cùng gọi phương thức trên **một Iterator dùng chung**. Hai cách này không tương đương. Iterator thường giữ trạng thái duyệt có thể thay đổi như cursor, nên mỗi Iterator riêng có thể tiến độc lập; một Iterator được chia sẻ đồng thời có thể bị nhiều luồng cùng thay đổi trạng thái mà không có đồng bộ.

Việc tạo nhiều Iterator riêng cũng không tự làm cho collection nền an toàn khi sửa đổi đồng thời. Mỗi Iterator có cursor riêng, nhưng chúng vẫn có thể đọc cùng một cấu trúc dữ liệu. Vì vậy, thiết kế phải xem xét riêng trạng thái của Iterator, tính an toàn của collection và chính sách nhất quán mà Client cần.

## Hai lớp trạng thái: Iterator và collection nền

Một Iterator thường giữ vị trí của phần tử tiếp theo cần trả về. Với danh sách [A, B, C], hai Iterator mới có thể bắt đầu ở đầu:

~~~text
Collection dùng chung: [A] -> [B] -> [C]

Iterator thứ nhất: cursor = 0
Iterator thứ hai:  cursor = 0
~~~

Khi Iterator thứ nhất gọi next(), cursor của nó tiến đến phần tử kế tiếp. Iterator thứ hai vẫn ở đầu:

~~~text
Collection dùng chung: [A] -> [B] -> [C]

Iterator thứ nhất: cursor = 1  (đã trả về A)
Iterator thứ hai:  cursor = 0  (chưa đọc phần tử nào)
~~~

Đây là ý nghĩa của các lượt duyệt độc lập: mỗi Iterator giữ trạng thái cursor riêng. Dữ liệu bên dưới vẫn có thể là cùng một collection. Nếu collection không bị sửa đổi và được công bố an toàn cho các luồng đọc, nhiều Iterator riêng thường có thể duyệt đồng thời mà không tranh chấp cursor của nhau.

Với các collection chuẩn như ArrayList, gọi iterator() nhiều lần tạo các đối tượng Iterator riêng. Tuy nhiên, giao diện Iterable không hứa rằng mọi triển khai tùy chỉnh đều phải trả về một Iterator mới ở mỗi lần gọi. Nếu xây dựng Iterable riêng, hãy bảo đảm và ghi rõ hợp đồng tạo lượt duyệt độc lập nếu Client cần khả năng đó.

## Tạo một Iterator cho mỗi luồng

Ví dụ sau dùng một List không thay đổi. Mỗi tác vụ tạo Iterator riêng nên hai cursor không ảnh hưởng lẫn nhau:

~~~java
import java.util.Iterator;
import java.util.List;
import java.util.Arrays;
import java.util.Collections;

public final class IndependentIterators {
    static void printAll(String worker, Iterable<String> source) {
        Iterator<String> iterator = source.iterator();
        while (iterator.hasNext()) {
            System.out.println(worker + ": " + iterator.next());
        }
    }

    public static void main(String[] args) {
        List<String> values = Collections.unmodifiableList(
            Arrays.asList("A", "B", "C"));

        Thread first = new Thread(
            () -> printAll("worker-1", values));
        Thread second = new Thread(
            () -> printAll("worker-2", values));

        first.start();
        second.start();
    }
}
~~~

Mỗi worker sẽ duyệt toàn bộ danh sách. Thứ tự các dòng được in xen kẽ tùy lịch chạy của hai luồng, nhưng mỗi lượt duyệt có cursor riêng và đều bắt đầu từ A. Ví dụ này minh họa đọc đồng thời trên dữ liệu bất biến; nó không phân chia công việc để mỗi phần tử chỉ được xử lý một lần.

Nếu thay danh sách không thay đổi ở ví dụ bằng một ArrayList có thể bị sửa đổi trong khi hai luồng đang duyệt, hai Iterator riêng vẫn có thể phát hiện sửa đổi cấu trúc theo cơ chế fail-fast của ArrayList. Hai cursor độc lập không bảo vệ collection khỏi thao tác thêm hoặc xóa đồng thời.

## Chia sẻ một Iterator giữa nhiều luồng

Một cách viết dễ gây lỗi là tạo Iterator một lần rồi đóng nó vào nhiều tác vụ:

~~~java
Iterator<String> shared = values.iterator();

Runnable worker = () -> {
    while (shared.hasNext()) {
        String value = shared.next();
        System.out.println(value);
    }
};

new Thread(worker).start();
new Thread(worker).start();
~~~

Iterator thông thường không cam kết an toàn khi nhiều luồng cùng sử dụng. Cả **hasNext()** và **next()** có thể đọc hoặc cập nhật cursor. Đặc biệt, cặp thao tác kiểm tra rồi lấy phần tử không phải một thao tác nguyên tử:

1. Luồng thứ nhất gọi hasNext() và nhận true.
2. Trước khi luồng thứ nhất gọi next(), luồng thứ hai cũng gọi hasNext() và nhận true.
3. Cả hai luồng cùng gọi next() trên một trạng thái cursor đang bị chia sẻ.

Tùy cách triển khai và thời điểm xen kẽ, kết quả có thể là hai luồng cùng nhận một phần tử, một phần tử bị bỏ qua, trạng thái cursor bị cập nhật không như dự kiến hoặc một lời gọi next() thất bại vì không còn phần tử. Không nên dựa vào một kết quả cụ thể của cuộc đua này; đây là truy cập dữ liệu dùng chung mà không có đồng bộ.

Ngay cả khi một lần chạy thử không biểu hiện lỗi, mã vẫn không có bảo đảm về thứ tự hoặc tính duy nhất của phần tử được nhận. Việc đặt riêng hasNext() và next() ở hai câu lệnh cũng không tạo ra một vùng tới hạn.

## Nhiều Iterator riêng không có nghĩa là chia việc

Nếu mỗi worker tạo Iterator mới từ cùng một Iterable và duyệt từ đầu đến cuối, mỗi worker sẽ xử lý toàn bộ phần tử. Điều đó phù hợp khi các worker cần tính toán độc lập trên cùng dữ liệu, nhưng gây xử lý trùng nếu mục tiêu là phân phối từng phần tử cho đúng một worker.

| Mục tiêu | Cách tổ chức phù hợp |
| --- | --- |
| Hai luồng cùng tính hai kết quả khác nhau từ toàn bộ dữ liệu | Mỗi luồng có Iterator riêng trên dữ liệu chỉ đọc hoặc snapshot. |
| Mỗi phần tử chỉ được một worker nhận để xử lý | Chia snapshot thành các phạm vi không chồng lấp hoặc dùng hàng đợi đồng thời. |
| Nhiều luồng cùng quan sát dữ liệu có thể thay đổi | Dùng collection đồng thời và hiểu chính sách Iterator của collection đó. |
| Một luồng cần tiếp tục lượt duyệt mà luồng khác đã bắt đầu | Chuyển giao Iterator tuần tự với quyền sở hữu rõ ràng, hoặc đồng bộ mọi thao tác trên Iterator. |

Đừng tạo nhiều Iterator rồi giả định chúng tự động chia nhau các phần tử. Iterator mới thường bắt đầu một lượt duyệt mới; việc phân chia công việc phải được thiết kế riêng.

## Cách 1: Duyệt trên snapshot bất biến với Iterator riêng

Nếu mỗi worker cần duyệt cùng một tập dữ liệu ổn định, có thể tạo một snapshot rồi công bố snapshot cho các luồng. Mỗi worker tạo Iterator riêng trên snapshot:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class SnapshotIteration {
    public static void main(String[] args) {
        List<String> mutableTasks =
            Collections.synchronizedList(new ArrayList<>());
        mutableTasks.add("Compile");
        mutableTasks.add("Test");
        mutableTasks.add("Package");

        List<String> snapshot;
        synchronized (mutableTasks) {
            snapshot = Collections.unmodifiableList(
                new ArrayList<>(mutableTasks));
        }

        Runnable worker = () -> {
            for (String task : snapshot) {
                processTask(task);
            }
        };

        new Thread(worker).start();
        new Thread(worker).start();
    }

    private static void processTask(String task) {
        System.out.println(Thread.currentThread().getName()
            + " processes " + task);
    }
}
~~~

Với synchronizedList, tài liệu Java yêu cầu đồng bộ trên chính wrapper khi duyệt bằng Iterator hoặc for-each. Đoạn mã giữ khóa trong lúc tạo bản sao, sau đó các worker chỉ đọc snapshot. Mỗi worker có Iterator riêng và không cần khóa trong khi duyệt snapshot.

Snapshot là bản sao nông: danh sách và thứ tự phần tử được chụp lại, nhưng các đối tượng bên trong không được sao chép sâu. Nếu phần tử là đối tượng có thể thay đổi, các worker vẫn tham chiếu đến cùng đối tượng đó. Cần bảo đảm các đối tượng được đọc an toàn hoặc tạo bản sao sâu khi yêu cầu nghiệp vụ đòi hỏi trạng thái độc lập.

Collections.unmodifiableList() tạo một view không cho Client sửa đổi cấu trúc của bản sao. Bản sao vẫn là bản sao nông: các đối tượng phần tử có thể thay đổi và vẫn được chia sẻ. Nếu collection cho phép null, cách sao chép này vẫn giữ được null. Với collection không đồng bộ, khóa chỉ có tác dụng nếu tất cả luồng sửa đổi đều tuân thủ cùng một giao thức khóa.

## Cách 2: Chia snapshot thành các phạm vi không chồng lấp

Nếu mục tiêu là mỗi phần tử chỉ được xử lý một lần, hãy xác định phạm vi chỉ số cho từng worker trên một snapshot ổn định:

~~~java
static void processRange(
        List<String> snapshot, int fromInclusive, int toExclusive) {
    for (int index = fromInclusive; index < toExclusive; index++) {
        processTask(snapshot.get(index));
    }
}

static void processInTwoParts(List<String> snapshot) {
    int middle = snapshot.size() / 2;

    Thread first = new Thread(
        () -> processRange(snapshot, 0, middle));
    Thread second = new Thread(
        () -> processRange(snapshot, middle, snapshot.size()));

    first.start();
    second.start();
}
~~~

Hai phạm vi [0, middle) và [middle, size) không chồng lấp, nên mỗi chỉ số thuộc đúng một worker. Ví dụ này dùng List snapshot để việc đọc theo chỉ số không bị thay đổi cấu trúc chen ngang. Với công việc có kích thước không đều, cần chia phạm vi cân bằng hơn hoặc dùng ExecutorService để quản lý tác vụ.

Một lựa chọn khác là dùng Spliterator.trySplit() hoặc parallelStream() khi nguồn dữ liệu và thao tác phù hợp với xử lý song song. Spliterator được thiết kế để mô tả và có thể chia nguồn phần tử cho xử lý tuần tự hoặc song song. Tuy nhiên, việc chia tách có hiệu quả và kết quả có thứ tự hay không phụ thuộc đặc tính của nguồn và pipeline.

## Cách 3: Đồng bộ khi buộc phải chia sẻ một Iterator

Trong một số thiết kế, một Iterator đại diện cho một luồng công việc chung và các worker cần lần lượt nhận phần tử từ cùng cursor. Khi đó, tất cả thao tác truy cập Iterator phải dùng chung một khóa. Ít nhất, hasNext() và next() phải nằm trong cùng vùng tới hạn:

~~~java
import java.util.Iterator;

final class SharedIteratorWorker<E> implements Runnable {
    private final Iterator<E> iterator;
    private final Object iteratorLock;

    SharedIteratorWorker(Iterator<E> iterator, Object iteratorLock) {
        this.iterator = iterator;
        this.iteratorLock = iteratorLock;
    }

    @Override
    public void run() {
        while (true) {
            E item;
            synchronized (iteratorLock) {
                if (!iterator.hasNext()) {
                    return;
                }
                item = iterator.next();
            }

            // Xử lý ngoài khóa để worker khác có thể nhận phần tử tiếp.
            processItem(item);
        }
    }

    private void processItem(E item) {
        System.out.println(Thread.currentThread().getName()
            + " processes " + item);
    }
}
~~~

Mọi worker phải nhận đúng cùng một đối tượng Iterator và cùng một đối tượng khóa. Vùng đồng bộ bao quanh cả hasNext() và next() giúp việc kiểm tra và nhận một phần tử diễn ra như một thao tác phối hợp; mỗi phần tử được lấy khỏi cursor bởi tối đa một worker. Phần xử lý được thực hiện ngoài khóa để tránh giữ khóa trong thời gian dài.

Khóa trên chỉ bảo vệ trạng thái Iterator. Nó không tự bảo vệ collection nền khỏi một luồng khác thêm hoặc xóa phần tử. Nếu collection nền không hỗ trợ sửa đổi đồng thời, cần ngăn sửa đổi trong thời gian duyệt hoặc tạo snapshot trước. Nếu mọi thay đổi cấu trúc cũng dùng cùng khóa nhưng xảy ra giữa hai lần nhận phần tử, Iterator fail-fast vẫn có thể phát hiện thay đổi và ném ConcurrentModificationException.

Nếu thao tác xử lý cần xóa đúng phần tử vừa nhận qua iterator.remove(), không thể để worker khác gọi next() trước khi worker hiện tại gọi remove(): remove() gắn với phần tử được trả về gần nhất trên Iterator dùng chung. Khi đó phải thực hiện next() và remove() trong cùng vùng đồng bộ, hoặc thiết kế lại để worker xử lý phần tử bằng định danh rồi xóa qua một API riêng an toàn cho collection. Việc giữ khóa trong suốt quá trình xử lý cũng có thể làm mất lợi ích song song.

## Sử dụng collection đồng thời không làm Iterator dùng chung trở nên an toàn

Các collection đồng thời bảo vệ những thao tác trên collection theo hợp đồng của chúng. Điều đó không đồng nghĩa một Iterator trả về từ collection có thể được nhiều luồng gọi đồng thời.

**ConcurrentHashMap** cho phép cập nhật và đọc đồng thời thông qua các phương thức của Map. Iterator trên entrySet(), keySet() hoặc values() là weakly consistent: nó không ném ConcurrentModificationException chỉ vì Map thay đổi đồng thời và có thể phản ánh một phần cập nhật trong quá trình duyệt. Tuy nhiên, Iterator của ConcurrentHashMap được thiết kế để một luồng sử dụng tại một thời điểm; hãy tạo Iterator riêng cho mỗi luồng thay vì chia sẻ một cursor.

**CopyOnWriteArrayList** tạo Iterator dựa trên snapshot tại thời điểm Iterator được tạo. Những thay đổi sau đó không xuất hiện trong lượt duyệt hiện tại và Iterator không hỗ trợ remove(). Mỗi Iterator có cursor riêng; việc chia sẻ cùng một Iterator vẫn khiến các luồng tranh chấp trạng thái cursor, dù mảng snapshot bên dưới không đổi.

| Collection | Chính sách lượt duyệt | Nhiều Iterator riêng | Một Iterator dùng chung đồng thời |
| --- | --- | --- | --- |
| ArrayList không bị sửa đổi | Đọc tuần tự theo thứ tự List | Có thể dùng cho nhiều lượt đọc sau khi collection được công bố an toàn | Không an toàn vì cursor Iterator không được đồng bộ |
| ArrayList bị sửa đổi cấu trúc | Iterator fail-fast best-effort | Các Iterator có thể phát hiện sửa đổi; truy cập đồng thời không được bảo đảm | Không an toàn; có thêm tranh chấp cursor |
| CopyOnWriteArrayList | Snapshot tại thời điểm tạo Iterator | Mỗi Iterator duyệt snapshot riêng của nó | Không an toàn; cursor của Iterator vẫn có trạng thái thay đổi |
| ConcurrentHashMap | Weakly consistent | Mỗi luồng có Iterator riêng; có thể quan sát một phần cập nhật theo hợp đồng | Không chia sẻ đồng thời; Iterator được thiết kế cho một luồng sử dụng tại một thời điểm |

Weakly consistent mô tả cách lượt duyệt quan sát thay đổi của collection, không phải cam kết rằng một đối tượng Iterator có thể được chia sẻ an toàn giữa các luồng. Tương tự, fail-fast là cơ chế phát hiện lỗi best-effort, không phải khóa và không phải cơ chế đồng bộ.

## An toàn công bố và vòng đời collection

Ngay cả khi mỗi luồng có Iterator riêng, collection phải được công bố an toàn trước khi các luồng đọc. Ví dụ, tạo dữ liệu xong rồi gửi tác vụ qua ExecutorService hoặc lưu trong trường final được khởi tạo đúng cách giúp thiết lập quan hệ hiển thị theo các quy tắc bộ nhớ của Java.

Không nên khởi tạo collection trong một luồng rồi ghi vào một trường dùng chung không có đồng bộ trong khi luồng khác đọc trường đó. Nếu collection còn thay đổi, việc tạo Iterator và duyệt phải tuân theo chính sách đồng bộ hoặc chính sách đồng thời của collection.

Một thiết kế dễ hiểu thường có ba giai đoạn:

1. Tạo hoặc cập nhật collection trong một vùng sở hữu rõ ràng.
2. Công bố collection bất biến hoặc snapshot cho các worker.
3. Mỗi worker tạo Iterator riêng và duyệt dữ liệu đã được công bố.

Nếu nghiệp vụ yêu cầu dữ liệu thay đổi liên tục, chọn một collection đồng thời có hợp đồng phù hợp và tạo Iterator riêng cho từng worker. Đừng dùng một Iterator dùng chung làm phương tiện truyền dữ liệu giữa các luồng.

## Kiểm thử phân biệt hai cách tổ chức

Kiểm thử nhiều Iterator độc lập nên xác nhận trạng thái cursor riêng một cách xác định:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IndependentIteratorTest {
    @Test
    void iteratorsHaveIndependentCursors() {
        List<String> values = Arrays.asList("A", "B", "C");
        Iterator<String> first = values.iterator();
        Iterator<String> second = values.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());

        // Iterator thứ hai vẫn bắt đầu từ đầu.
        assertEquals("A", second.next());
        assertEquals("C", first.next());
        assertEquals("B", second.next());
    }
}
~~~

Kiểm thử này không cần tạo luồng thật để xác nhận hai đối tượng Iterator có cursor riêng. Việc kiểm thử trực tiếp trạng thái riêng giúp tránh phụ thuộc vào lịch chạy của hệ điều hành.

Với cơ chế chia sẻ Iterator có khóa, nên kiểm tra rằng phần tử được cấp phát đúng một lần trong nhiều worker. Có thể tạo tập dữ liệu với định danh duy nhất, cho worker nhận phần tử trong vùng đồng bộ rồi ghi nhận vào một collection kết quả đồng thời như ConcurrentHashMap.newKeySet(). Sau khi tất cả worker kết thúc, kiểm tra số lượng và tập định danh đã nhận. Không nên kiểm thử bằng cách kỳ vọng một thứ tự xen kẽ cố định giữa các luồng.

Không viết kiểm thử đòi hỏi một cuộc đua trên Iterator không đồng bộ phải luôn tạo ra một lỗi cụ thể. Race condition phụ thuộc lịch chạy; một lần chạy không lỗi không chứng minh cách chia sẻ là an toàn. Thay vào đó, kiểm tra thiết kế có khóa hoặc xác minh mỗi worker tạo Iterator riêng.

## Các trường hợp biên cần xem xét

| Trường hợp | Câu hỏi cần kiểm tra |
| --- | --- |
| Collection rỗng | Mỗi Iterator trả về hasNext() false; worker kết thúc mà không gọi next(). |
| Collection có một phần tử | Nhiều Iterator riêng đều có thể đọc phần tử đó; cơ chế chia sẻ có khóa chỉ cấp phần tử một lần. |
| Hai Iterator cùng duyệt hết List | Có chấp nhận việc xử lý toàn bộ dữ liệu hai lần hay cần phân chia phạm vi? |
| Collection bị sửa trong lúc duyệt | Collection có fail-fast, snapshot hay weakly consistent? |
| Worker kết thúc sớm | Iterator dùng chung còn phần tử; worker khác có thể tiếp tục nhận hay không? |
| Xử lý phần tử thất bại | Phần tử đã được lấy khỏi cursor nhưng xử lý chưa hoàn tất; có cần retry hoặc ghi nhận trạng thái riêng? |
| Phần tử là đối tượng mutable | Nhiều worker có cùng sửa đối tượng đó không; ai chịu trách nhiệm đồng bộ? |
| Iterator được truyền qua nhiều thành phần | Thành phần nào sở hữu quyền gọi next(), remove() và tiêu thụ phần còn lại? |
| Collection snapshot | Các worker có hiểu rằng thay đổi sau khi tạo snapshot không xuất hiện trong lượt duyệt hiện tại? |

Đặc biệt, việc một worker đã gọi next() nhưng bị lỗi trước khi xử lý xong có thể làm phần tử không được xử lý. Iterator chỉ quản lý tiến trình duyệt; nó không cung cấp cơ chế xác nhận hoàn thành, thử lại hoặc đảm bảo xử lý đúng một lần. Nếu nghiệp vụ cần những bảo đảm đó, hãy dùng hàng đợi công việc có cơ chế acknowledgment/retry hoặc lưu trạng thái xử lý riêng.

## Chọn mô hình phù hợp

| Nhu cầu | Khuyến nghị |
| --- | --- |
| Mỗi luồng cần duyệt toàn bộ cùng một dữ liệu chỉ đọc | Tạo Iterator riêng trên collection đã được công bố an toàn hoặc trên snapshot. |
| Mỗi luồng cần một trạng thái duyệt độc lập | Không truyền cùng một Iterator; tạo lượt duyệt riêng và xác định vòng đời dữ liệu nền. |
| Phân chia phần tử để xử lý song song | Chia snapshot thành các phạm vi không chồng lấp, hoặc dùng Spliterator/parallelStream phù hợp. |
| Nhiều worker cần lần lượt nhận phần tử từ một cursor chung | Đồng bộ cặp hasNext()/next() trên cùng khóa hoặc dùng hàng đợi đồng thời chuyên dụng. |
| Collection thay đổi đồng thời | Chọn collection đồng thời và hiểu chính sách Iterator; mỗi luồng vẫn dùng Iterator riêng. |
| Cần snapshot nhất quán | Sao chép dưới một giao thức khóa phù hợp hoặc dùng collection có Iterator snapshot. |

## Checklist thiết kế

- Mỗi luồng có Iterator riêng hay đang chia sẻ một đối tượng Iterator?
- Nếu có nhiều Iterator, chúng có cùng duyệt toàn bộ dữ liệu hay đã được phân chia phạm vi?
- Collection nền có bị sửa đổi trong lúc các Iterator đang đọc không?
- Collection đã được công bố an toàn và các phần tử có an toàn khi đọc đồng thời không?
- Nếu chia sẻ một Iterator, mọi thao tác hasNext()/next() có nằm trong cùng vùng đồng bộ không?
- Khóa bảo vệ cursor có đồng thời bảo vệ collection nền không, hay cần chính sách riêng cho dữ liệu?
- Iterator của collection có fail-fast, snapshot hay weakly consistent?
- Có cần đảm bảo xử lý mỗi phần tử một lần, retry khi lỗi hoặc acknowledgment không?

Nhiều Iterator riêng giải quyết vấn đề **trạng thái duyệt độc lập**. Chúng không tự giải quyết vấn đề **chia việc**, **sửa đổi collection đồng thời** hoặc **an toàn của đối tượng phần tử**. Chia sẻ một Iterator giữa các luồng đòi hỏi đồng bộ rõ ràng vì cursor là trạng thái dùng chung. Khi xác định đúng nhu cầu, snapshot, phân vùng dữ liệu, collection đồng thời hoặc hàng đợi công việc thường tạo ra mô hình dễ kiểm soát hơn.
