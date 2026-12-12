# Thời gian giữ khóa và nguy cơ gọi mã bên ngoài trong lúc khóa

Iterator giúp mã duyệt tuần tự các phần tử mà không cần biết collection lưu dữ liệu bằng mảng, danh sách liên kết hay cấu trúc khác. Tuy nhiên, iterator không tự làm cho collection an toàn khi nhiều luồng cùng truy cập. Khi collection được chia sẻ giữa các luồng, lớp quản lý dữ liệu cần bảo vệ những thao tác đọc và ghi liên quan bằng một cơ chế đồng bộ phù hợp.

Một lỗi thiết kế thường gặp là giữ khóa trong suốt vòng lặp rồi gọi callback, listener hoặc phương thức do thành phần khác cung cấp. Cách làm này khiến thời gian giữ khóa phụ thuộc vào mã bên ngoài. Một callback chậm có thể chặn mọi luồng đang cần collection; callback gọi ngược vào hệ thống còn có thể gây deadlock hoặc làm thay đổi collection ngay giữa lúc iterator đang duyệt.

Mục tiêu của bài học là xác định phần trạng thái nào cần khóa, rút ngắn vùng mã chạy trong khóa và lựa chọn hợp đồng iterator phù hợp với nhu cầu nhất quán dữ liệu.

## 1. Khóa bảo vệ điều gì?

Khóa dùng để bảo vệ một trạng thái được chia sẻ và các bất biến liên quan đến trạng thái đó. Ví dụ, một lớp quản lý danh sách công việc có thể cần bảo đảm rằng việc thêm hoặc xóa phần tử không diễn ra đồng thời với thao tác sao chép danh sách. Nếu mọi thao tác truy cập cấu trúc nội bộ đều tuân theo cùng một khóa, lớp có thể tạo ra một bản sao nhất quán tại một thời điểm.

Vùng mã nằm trong khóa nên chỉ gồm những thao tác ngắn cần thiết để đọc hoặc cập nhật trạng thái được bảo vệ. Việc sao chép một danh sách có thể cần khóa vì cấu trúc nguồn không được thay đổi trong lúc sao chép. Việc gửi email, ghi log ra hệ thống từ xa, gọi listener hoặc thực thi quy tắc nghiệp vụ do bên gọi truyền vào thường không cần nằm trong vùng khóa.

Ví dụ, `Collections.synchronizedList` đồng bộ hóa các thao tác riêng lẻ trên danh sách được bọc. Khi duyệt danh sách bằng iterator, tài liệu Java yêu cầu bên gọi tự đồng bộ trên chính danh sách được trả về để tránh cấu trúc bị thay đổi đồng thời trong lúc duyệt:

```java
List<String> names = Collections.synchronizedList(new ArrayList<>());

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        iterator.next();
    }
}
```

Đoạn mã trên bảo vệ cấu trúc danh sách trong toàn bộ lượt duyệt và chỉ thực hiện thao tác nội bộ ngắn. Nếu thêm ghi log, I/O, lời gọi mạng hoặc callback tùy ý vào vòng lặp, khóa có thể bị giữ trong thời gian dài. Cũng cần bảo đảm mọi luồng truy cập cấu trúc đều dùng cùng đối tượng khóa; truy cập trực tiếp vào danh sách nền hoặc dùng một khóa khác sẽ phá vỡ bảo đảm này.

## 2. Thế nào là gọi mã bên ngoài?

Gọi mã bên ngoài là gọi một phương thức mà lớp đang giữ khóa không kiểm soát đầy đủ hành vi, thời gian chạy hoặc các khóa mà phương thức đó có thể lấy. Một số ví dụ thường gặp:

- Gọi `Consumer`, `Predicate`, `Function`, `Comparator` hoặc listener do bên gọi truyền vào.
- Gọi phương thức trên đối tượng miền dữ liệu mà lớp hiện tại không sở hữu vòng đời hoặc không biết cách cài đặt.
- Thực hiện I/O, truy cập mạng, chờ tác vụ khác hoặc ghi log qua một dịch vụ bên ngoài.
- Gọi `equals`, `hashCode` hoặc `toString` trên kiểu đối tượng có thể được ghi đè bởi mã khác, nếu thao tác đó diễn ra trong vùng khóa.

Không phải mọi lời gọi phương thức trong khóa đều nguy hiểm. Một phép đọc trường đơn giản hoặc thao tác nội bộ ngắn, có hợp đồng rõ ràng, có thể cần thiết để duy trì bất biến. Điểm cần xem xét là liệu lời gọi đó có thể chậm, chờ tài nguyên, gọi ngược vào lớp hiện tại, lấy thêm khóa hoặc thay đổi trạng thái đang được duyệt hay không.

## 3. Vì sao callback trong vòng lặp có thể gây vấn đề?

Giả sử lớp quản lý công việc cung cấp phương thức thông báo cho bên gọi về từng phần tử:

```java
void visitAll(Consumer<Job> callback) {
    synchronized (lock) {
        for (Job job : jobs) {
            callback.accept(job);
        }
    }
}
```

`callback.accept(job)` chạy khi `lock` vẫn đang được giữ. Lớp không thể biết callback sẽ chỉ cập nhật một biến hay sẽ ghi tệp, gọi dịch vụ từ xa, chờ một future hoặc gọi lại `visitAll`. Vì vậy, thời gian giữ khóa không còn được kiểm soát bởi lớp quản lý danh sách.

Các hệ quả chính gồm:

1. **Tranh chấp khóa tăng:** luồng khác muốn thêm, xóa hoặc duyệt dữ liệu phải chờ callback kết thúc. Khi callback chậm, hàng đợi chờ dài lên và thông lượng của toàn bộ thành phần giảm.
2. **Deadlock do thứ tự lấy khóa:** luồng A giữ `lock` của danh sách rồi callback lấy `serviceLock`. Cùng lúc, luồng B giữ `serviceLock` rồi gọi phương thức cần `lock` của danh sách. Mỗi luồng chờ khóa do luồng kia giữ nên cả hai không thể tiếp tục.
3. **Tái nhập làm thay đổi cấu trúc:** callback có thể gọi ngược vào API để thêm hoặc xóa phần tử. Khóa `synchronized` của Java có tính tái nhập, nên cùng luồng có thể lấy lại chính khóa đó. Điều này tránh tự deadlock trên cùng monitor nhưng không bảo đảm iterator còn hợp lệ sau khi cấu trúc thay đổi.
4. **Lỗi hoặc chờ đợi kéo dài giữ khóa:** nếu callback phát sinh lỗi, luồng có thể thoát khỏi phương thức trong khi các luồng khác đã phải chờ. Với `synchronized`, monitor được nhả khi thoát khối, kể cả do exception; với `ReentrantLock`, cần đặt `unlock()` trong `finally`. Dù khóa cuối cùng được nhả, thời gian chờ trước đó vẫn có thể rất lớn.

Iterator fail-fast của các collection như `ArrayList` có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc không được thực hiện qua iterator đó. Đây chỉ là cơ chế phát hiện lỗi theo hướng best-effort, không phải cơ chế đồng bộ và không phải bảo đảm rằng mọi truy cập đồng thời đều được phát hiện. Không nên dựa vào exception này để bảo vệ dữ liệu.

## 4. Sao chép nhanh dưới khóa, xử lý bên ngoài khóa

Với thao tác chỉ cần duyệt các phần tử đã có tại thời điểm bắt đầu, một cách thiết kế phổ biến là tạo snapshot trong vùng khóa ngắn rồi gọi callback sau khi nhả khóa:

```java
void visitAll(Consumer<Job> callback) {
    List<Job> snapshot;
    synchronized (lock) {
        snapshot = new ArrayList<>(jobs);
    }

    for (Job job : snapshot) {
        callback.accept(job);
    }
}
```

Trong ví dụ này, khóa chỉ được giữ khi sao chép cấu trúc `jobs`. Callback chạy sau khối `synchronized`, vì vậy có thể thực hiện công việc chậm hoặc gọi ngược vào lớp quản lý mà không giữ khóa danh sách. Các luồng khác cũng có thể tiếp tục cập nhật danh sách trong khi callback xử lý snapshot.

Snapshot ở đây là **bản sao nông**: danh sách mới có cấu trúc riêng nhưng các phần tử vẫn là những tham chiếu đến cùng đối tượng `Job`. Nếu callback thay đổi một `Job`, luồng khác có thể quan sát thay đổi đó. Muốn có ảnh chụp nhất quán cả trạng thái phần tử, hãy dùng đối tượng bất biến, sao chép sâu có kiểm soát hoặc cơ chế đồng bộ riêng cho trạng thái của từng phần tử.

Một lớp có thể đưa chính sách snapshot vào hợp đồng `Iterable`:

```java
final class JobRegistry implements Iterable<Job> {
    private final Object lock = new Object();
    private final List<Job> jobs = new ArrayList<>();

    public void add(Job job) {
        synchronized (lock) {
            jobs.add(job);
        }
    }

    @Override
    public Iterator<Job> iterator() {
        List<Job> snapshot;
        synchronized (lock) {
            snapshot = new ArrayList<>(jobs);
        }
        return Collections.unmodifiableList(snapshot).iterator();
    }
}
```

Iterator trả về duyệt trên snapshot và không cho phép `remove()` xóa phần tử khỏi danh sách snapshot. Các thay đổi xảy ra sau khi iterator được tạo sẽ không xuất hiện trong lượt duyệt đó. Hợp đồng này cần được ghi rõ trong tài liệu API để người gọi không nhầm nó với iterator sống trên collection gốc.

## 5. Khi cần quyết định cập nhật dựa trên từng phần tử

Đôi khi chương trình cần gọi một quy tắc bên ngoài để quyết định phần tử nào nên bị xóa hoặc cập nhật. Không nên gọi quy tắc đó khi đang giữ khóa:

```java
// Tránh thiết kế này: predicate có thể là mã tùy ý.
synchronized (lock) {
    Iterator<Job> iterator = jobs.iterator();
    while (iterator.hasNext()) {
        if (policy.shouldRemove(iterator.next())) {
            iterator.remove();
        }
    }
}
```

Có thể tách thành hai pha. Pha đầu tạo snapshot dưới khóa; pha tiếp theo gọi `policy.shouldRemove` trên snapshot sau khi đã nhả khóa. Nếu có phần tử cần thay đổi, lớp lấy lại khóa và áp dụng kết quả sau khi xác minh phần tử vẫn còn tồn tại và điều kiện cập nhật vẫn đúng. Một mã định danh bất biến hoặc số phiên bản có thể giúp nhận diện đúng phần tử và phát hiện dữ liệu đã đổi kể từ lúc chụp snapshot.

Việc xác minh lại rất quan trọng: trong khoảng thời gian chạy policy, luồng khác có thể đã xóa phần tử, thay thế nó hoặc thay đổi trạng thái khiến quyết định cũ không còn hợp lệ. Không được áp dụng mù quáng kết quả tính từ snapshot lên trạng thái hiện tại. Phần kiểm tra và cập nhật cuối cùng nên dùng các thao tác nội bộ ngắn, có thể dự đoán được, trong khóa.

Nếu API cung cấp `removeIf`, `forEach`, `replaceAll` hoặc một phương thức nhận callback khác, hãy xem xét chính xác callback được thực thi ở đâu. Nếu phương thức được gọi bên trong một vùng khóa hoặc một wrapper đồng bộ giữ khóa trong suốt thao tác, predicate hay consumer cũng có thể chạy khi khóa đang được giữ. Tên phương thức tiện ích không tự bảo đảm rằng callback an toàn khi chạy trong vùng khóa.

## 6. Chọn hợp đồng iterator theo nhu cầu nhất quán

Không có một loại iterator phù hợp cho mọi collection. API nên nói rõ người dùng sẽ quan sát dữ liệu như thế nào khi collection thay đổi:

| Cách duyệt | Hành vi khi collection thay đổi | Chi phí và lưu ý |
|---|---|---|
| Iterator fail-fast trên collection thông thường | Có thể phát hiện một số thay đổi cấu trúc và ném `ConcurrentModificationException`; không bảo đảm an toàn luồng | Không tạo snapshot; cần đồng bộ bên ngoài nếu collection được chia sẻ giữa các luồng |
| Iterator trên snapshot | Duyệt dữ liệu được sao chép tại thời điểm tạo snapshot | Tốn thời gian và bộ nhớ để sao chép; thay đổi về sau không xuất hiện trong lượt duyệt |
| Iterator của `CopyOnWriteArrayList` | Duyệt snapshot của mảng tại thời điểm iterator được tạo | Hợp với đọc nhiều, ghi ít; thao tác ghi sao chép mảng và có thể tốn kém |
| Iterator của collection đồng thời như `ConcurrentHashMap` | Thường là weakly consistent: có thể phản ánh một số cập nhật đồng thời nhưng không phải ảnh chụp nguyên tử toàn bộ collection | Cho phép truy cập đồng thời theo hợp đồng riêng của collection; không nên giả định nhìn thấy một trạng thái toàn cục duy nhất |

Nếu tự cài đặt `Iterator`, cần xác định rõ iterator là snapshot, fail-fast hay phản ánh dữ liệu đang thay đổi. Khóa riêng cho từng lần gọi `hasNext()` và `next()` có thể bảo vệ từng lần đọc, nhưng không tự tạo ra một lượt duyệt nhất quán: collection vẫn có thể đổi giữa hai lần gọi. Nếu cần nhất quán toàn lượt duyệt, hãy cân nhắc snapshot hoặc một API quản lý phạm vi duyệt có thời hạn rõ ràng. Tránh trả về iterator mà ngầm yêu cầu bên gọi giữ một khóa riêng từ lúc tạo đến khi duyệt xong nếu API không có cách an toàn để bảo đảm khóa luôn được nhả.

`ListIterator` cũng tuân theo các nguyên tắc này. `remove()`, `set()` và `add()` có thể cập nhật collection thông qua iterator theo hợp đồng của nó, nhưng các thao tác đó vẫn phải được bảo vệ đúng cách khi collection được chia sẻ. Không gọi listener hoặc callback giữa các thao tác cập nhật trong khi đang giữ khóa. Nếu cần thông báo về thay đổi, hãy ghi nhận sự kiện hoặc dữ liệu cần thông báo trong vùng khóa rồi phát thông báo sau khi nhả khóa.

## 7. Cách rà soát vùng khóa trong mã duyệt

Khi xem xét một vòng lặp iterator hoặc API nhận callback, hãy tự kiểm tra các câu hỏi sau:

- Khóa đang bảo vệ cấu trúc hoặc bất biến cụ thể nào? Mọi đường đọc và ghi có dùng cùng khóa không?
- Có thể giới hạn vùng khóa vào việc tạo snapshot, đọc trường nội bộ hoặc cập nhật cấu trúc không?
- Trong vùng khóa có callback, listener, I/O, logging từ xa, chờ future hoặc lời gọi phương thức không kiểm soát được không?
- Callback có thể gọi ngược vào API, lấy khóa khác hoặc thay đổi collection đang được duyệt không?
- Iterator có hợp đồng rõ ràng về snapshot, fail-fast hay weakly consistent không? Người gọi có đang dựa nhầm vào `ConcurrentModificationException` như một cơ chế an toàn luồng không?
- Nếu xử lý ngoài khóa rồi cập nhật lại, lớp có xác minh phần tử và điều kiện vẫn hợp lệ trước khi ghi không?
- Snapshot có đủ không, hay trạng thái bên trong từng phần tử cũng cần bất biến hoặc đồng bộ riêng?

Thời gian giữ khóa ngắn giúp giảm tranh chấp và làm hành vi đồng thời dễ dự đoán hơn. Với thiết kế iterator tốt, khóa bảo vệ những thao tác cần bảo vệ trên cấu trúc dữ liệu; phần xử lý nghiệp vụ và mã do bên gọi cung cấp được thực thi ngoài vùng khóa. Hợp đồng duyệt được mô tả rõ sẽ giúp người dùng API hiểu dữ liệu nào có thể thay đổi và chi phí nhất quán mà họ phải chấp nhận.
