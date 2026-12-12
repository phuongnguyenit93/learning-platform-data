# Chọn khóa, sao chép hoặc collection đồng thời theo yêu cầu đọc và ghi

*Chương: Duyệt đồng thời và lựa chọn chính sách nhất quán*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator cho phép mã sử dụng duyệt tuần tự phần tử mà không cần biết cấu trúc lưu trữ bên trong. Khi nhiều luồng cùng đọc và cập nhật collection, việc chọn iterator còn liên quan đến cách phối hợp truy cập: khóa để bảo vệ một trạng thái dùng chung, sao chép để tạo ảnh chụp ổn định, hoặc dùng collection đồng thời có hợp đồng duyệt riêng.

Không có một giải pháp phù hợp cho mọi workload. Khóa có thể bảo vệ các bất biến trên nhiều thao tác nhưng làm các luồng phải chờ nhau. Sao chép giúp người đọc duyệt một trạng thái ổn định nhưng tốn bộ nhớ và có thể không sao chép sâu phần tử. Collection đồng thời hỗ trợ truy cập nhiều luồng theo những bảo đảm cụ thể, nhưng iterator thường không đại diện cho ảnh chụp nguyên tử của toàn bộ dữ liệu. Cần chọn dựa trên tần suất đọc/ghi, phạm vi nhất quán và loại thao tác nghiệp vụ.

Các đoạn mã minh họa độc lập và lược bỏ phần `import` khi không ảnh hưởng đến nội dung. `List.of` yêu cầu Java 9 trở lên; `List.copyOf` yêu cầu Java 10 trở lên.

## 1. Bắt đầu từ yêu cầu nhất quán

Trước khi chọn collection hoặc iterator, hãy xác định chính xác người đọc cần nhìn thấy trạng thái nào.

- **Duyệt nhất quán trong toàn bộ lượt:** người đọc cần một trạng thái không đổi từ phần tử đầu đến phần tử cuối, dù luồng khác cập nhật dữ liệu.
- **Duyệt được trong khi cập nhật:** người đọc có thể chấp nhận nhìn thấy một phần thay đổi mới, miễn là iterator tuân theo hợp đồng của collection và không làm hỏng cấu trúc.
- **Đọc trạng thái mới nhất ở từng thao tác:** mỗi lần truy vấn cần phản ánh trạng thái hiện tại tại thời điểm truy vấn, nhưng không nhất thiết toàn bộ lượt duyệt tạo thành một ảnh chụp.
- **Cập nhật nguyên tử một quy tắc nghiệp vụ:** nhiều thao tác phải được thực hiện như một đơn vị, ví dụ kiểm tra số chỗ còn trống rồi đặt chỗ.

Các yêu cầu này khác nhau. Iterator snapshot phù hợp với lượt đọc ổn định; iterator weakly consistent phù hợp với việc duyệt trong lúc collection thay đổi; khóa hoặc thao tác nguyên tử cần thiết khi phải bảo vệ bất biến xuyên suốt nhiều bước.

## 2. Dùng khóa khi cần bảo vệ một trạng thái chung

Khóa (lock) đảm bảo tại một thời điểm chỉ luồng nắm khóa mới được thực hiện phần mã được bảo vệ bằng cùng khóa. Trong Java, `synchronized` là cách trực tiếp để bảo vệ thao tác trên collection thông thường.

### 2.1. Duyệt synchronized collection đúng cách

`Collections.synchronizedList` tạo một wrapper đồng bộ hóa các thao tác riêng lẻ trên danh sách. Tuy nhiên, việc lặp qua iterator cần được đồng bộ thủ công trên chính đối tượng wrapper trong suốt lượt duyệt:

```java
List<String> names = Collections.synchronizedList(new ArrayList<>());
names.add("An");
names.add("Bình");
names.add("Chi");

synchronized (names) {
    Iterator<String> cursor = names.iterator();
    while (cursor.hasNext()) {
        System.out.println(cursor.next());
    }
}
```

Khối `synchronized (names)` ngăn các luồng khác thực hiện thao tác thông qua cùng wrapper trong khi lượt duyệt đang diễn ra. Nếu chỉ đồng bộ từng lần gọi `hasNext()` và `next()` riêng rẽ, luồng ghi có thể chen vào giữa hai lời gọi và làm lượt duyệt không được bảo vệ.

Phải khóa trên wrapper được trả về bởi `Collections.synchronizedList`, không phải danh sách nền mà wrapper bọc. Nếu ứng dụng giữ cả hai tham chiếu và các luồng đồng bộ trên những đối tượng khác nhau, chúng không cùng tuân theo một khóa.

### 2.2. Dùng khóa riêng trong lớp sở hữu collection

Thường nên giữ collection và khóa ở phạm vi `private`, sau đó cung cấp các phương thức nghiệp vụ. Cách này giúp mọi luồng sử dụng cùng một cơ chế bảo vệ:

```java
final class TaskRegistry {
    private final Object lock = new Object();
    private final List<String> tasks = new ArrayList<>();

    public void add(String task) {
        synchronized (lock) {
            tasks.add(task);
        }
    }

    public boolean remove(String task) {
        synchronized (lock) {
            return tasks.remove(task);
        }
    }

    public void printAll() {
        synchronized (lock) {
            for (String task : tasks) {
                System.out.println(task);
            }
        }
    }
}
```

Khóa riêng tránh để client vô tình khóa nhầm đối tượng hoặc giữ khóa quá lâu. Mọi thao tác đọc/ghi lên `tasks` phải tuân theo cùng quy tắc; chỉ khóa ở một số phương thức sẽ không bảo vệ được dữ liệu trước những truy cập không khóa.

### 2.3. Ưu điểm và giới hạn của việc giữ khóa trong lúc duyệt

Giữ khóa trong suốt lượt duyệt cho phép người đọc quan sát một trạng thái không bị luồng khác thay đổi qua cùng khóa. Cách này đơn giản và có thể cần thiết khi thuật toán phải đọc nhiều phần tử như một đơn vị nhất quán.

Tuy nhiên, nếu vòng lặp thực hiện I/O, gọi callback, chờ mạng hoặc tính toán lâu, các luồng ghi phải chờ trong toàn bộ khoảng thời gian đó. Callback cũng có thể gọi ngược vào code khác và tạo nguy cơ deadlock nếu thứ tự lấy khóa không được thiết kế cẩn thận. Hãy giữ vùng khóa ngắn và tránh gọi mã bên ngoài khi đang giữ khóa nếu không cần thiết.

## 3. Sao chép để tạo snapshot rồi duyệt ngoài khóa

Nếu cần duyệt ổn định nhưng không muốn giữ khóa trong toàn bộ quá trình xử lý, có thể sao chép cấu trúc collection trong một vùng khóa ngắn. Sau khi tạo snapshot, thả khóa và duyệt bản sao:

```java
final class TaskRegistry {
    private final Object lock = new Object();
    private final List<String> tasks = new ArrayList<>();

    public void add(String task) {
        synchronized (lock) {
            tasks.add(task);
        }
    }

    public List<String> snapshot() {
        synchronized (lock) {
            return new ArrayList<>(tasks);
        }
    }
}

TaskRegistry registry = new TaskRegistry();
registry.add("compile");
registry.add("test");

List<String> view = registry.snapshot();
for (String task : view) {
    process(task); // không giữ lock của registry trong lúc xử lý
}
```

Việc tạo bản sao phải diễn ra trong vùng đồng bộ nếu collection nguồn không tự an toàn luồng. Sao chép một `ArrayList` đang bị luồng khác sửa đổi mà không có phối hợp vẫn có thể đọc trạng thái không nhất quán hoặc gặp lỗi.

Trong ví dụ trên, mọi luồng ghi vào `tasks` cũng phải dùng cùng `lock` trong `TaskRegistry`. Với ví dụ độc lập `synchronized (accounts)`, mọi thao tác cấu trúc trên `accounts` phải tuân theo cùng khóa đó; chỉ khóa ở phía đọc không thể bảo vệ trước một writer không đồng bộ.

Sau khi snapshot được tạo, các thay đổi cấu trúc trên `tasks` không làm thay đổi danh sách `view`. Tuy nhiên, `new ArrayList<>(tasks)` là sao chép nông: nếu phần tử là object mutable, snapshot và collection nguồn vẫn giữ cùng tham chiếu đến các object đó.

### 3.1. Trả snapshot không sửa đổi

Nếu client chỉ cần đọc snapshot, có thể trả về một danh sách không sửa đổi:

```java
public List<String> snapshot() {
    synchronized (lock) {
        return List.copyOf(tasks);
    }
}
```

`List.copyOf` có từ Java 10, tạo danh sách không sửa đổi và không phản ánh những thay đổi cấu trúc về sau của nguồn. Nó từ chối phần tử `null`. Nếu dự án cần Java 8 hoặc nguồn có thể chứa `null`, có thể dùng bản sao riêng được bọc bởi `Collections.unmodifiableList`:

```java
public List<String> snapshot() {
    synchronized (lock) {
        return Collections.unmodifiableList(new ArrayList<>(tasks));
    }
}
```

Phải tạo `new ArrayList<>(tasks)` trước khi bọc. Chỉ gọi `Collections.unmodifiableList(tasks)` sẽ tạo view trên collection đang thay đổi, không phải snapshot.

### 3.2. Snapshot cấu trúc không phải snapshot sâu

Sao chép collection chỉ sao chép các tham chiếu phần tử. Nếu phần tử mutable tiếp tục bị thay đổi, client duyệt snapshot vẫn có thể quan sát trạng thái mới của cùng object.

```java
final class Account {
    private volatile String displayName;

    Account(String displayName) {
        this.displayName = displayName;
    }

    String displayName() {
        return displayName;
    }

    void rename(String name) {
        displayName = name;
    }
}

List<Account> accounts = new ArrayList<>();
accounts.add(new Account("Lan"));

List<Account> snapshot;
synchronized (accounts) {
    snapshot = new ArrayList<>(accounts);
}

accounts.get(0).rename("Lan Anh");
System.out.println(snapshot.get(0).displayName()); // Lan Anh
```

Ví dụ dùng `volatile` để thể hiện riêng việc công bố và đọc trường `displayName`; việc sao chép danh sách không tự cung cấp đồng bộ cho trạng thái mutable bên trong `Account`. Nếu cần snapshot cả giá trị, hãy chuyển từng phần tử thành DTO/record bất biến hoặc sao chép dữ liệu theo hợp đồng nghiệp vụ trong vùng đồng bộ thích hợp.

## 4. Dùng CopyOnWriteArrayList cho workload đọc nhiều, ghi ít

`CopyOnWriteArrayList<E>` tự quản lý việc sao chép mảng khi ghi. Iterator của nó giữ snapshot tại thời điểm tạo, vì vậy luồng khác có thể thêm hoặc xóa phần tử mà lượt duyệt hiện tại vẫn tiếp tục trên trạng thái cũ.

```java
CopyOnWriteArrayList<Runnable> listeners = new CopyOnWriteArrayList<>();

void publish() {
    for (Runnable listener : listeners) {
        listener.run();
    }
}
```

Listener có thể đăng ký hoặc hủy đăng ký trong khi `publish()` đang duyệt. Listener được thêm sau khi iterator được tạo chỉ xuất hiện ở lượt publish tiếp theo; listener bị xóa có thể vẫn được gọi trong lượt hiện tại nếu đã có trong snapshot.

Lựa chọn này phù hợp khi số lượt đọc lớn hơn nhiều so với số lần ghi và danh sách không quá lớn. Mỗi lần thêm, xóa hoặc thay thế thường tạo mảng mới, do đó ghi thường có chi phí O(n) theo số phần tử. Iterator không hỗ trợ `remove()`, `set()` hoặc `add()`; hãy thay đổi qua phương thức của collection.

Không dùng `CopyOnWriteArrayList` cho danh sách lớn được cập nhật liên tục hoặc khi cần iterator nhìn thấy cập nhật mới ngay trong lượt duyệt. Snapshot cũng chỉ nông đối với các object phần tử.

## 5. Dùng collection đồng thời khi cần cập nhật thường xuyên

Java cung cấp nhiều collection đồng thời (concurrent collections) với cách phối hợp đọc/ghi và hợp đồng iterator riêng. Chúng thường phù hợp hơn việc khóa toàn bộ collection khi có nhiều luồng cập nhật thường xuyên.

| Collection | Mô hình sử dụng | Hành vi iterator điển hình |
|---|---|---|
| `ConcurrentHashMap` | Map đồng thời, truy cập theo khóa | Weakly consistent; có thể quan sát một phần cập nhật trong khi duyệt |
| `ConcurrentSkipListMap` / `ConcurrentSkipListSet` | Map/set đồng thời có thứ tự | Weakly consistent và duyệt theo thứ tự sắp xếp |
| `ConcurrentLinkedQueue` | Hàng đợi FIFO không khóa cho nhiều producer/consumer | Weakly consistent; không phải snapshot nguyên tử |
| `BlockingQueue` như `ArrayBlockingQueue` hoặc `LinkedBlockingQueue` | Trao đổi công việc giữa producer và consumer, có thao tác chờ | Duyệt không thay thế giao thức lấy/đưa phần tử; iterator có hợp đồng riêng của implementation |
| `CopyOnWriteArrayList` / `CopyOnWriteArraySet` | Đọc nhiều, ghi ít | Snapshot tại thời điểm tạo iterator |

Weakly consistent có nghĩa iterator có thể tiếp tục khi collection thay đổi và không ném `ConcurrentModificationException` chỉ vì những cập nhật được hỗ trợ. Nó không bảo đảm iterator thấy mọi cập nhật mới, cũng không đại diện cho ảnh chụp nguyên tử tại một thời điểm duy nhất.

### 5.1. ConcurrentHashMap và cập nhật theo khóa

`ConcurrentHashMap` hỗ trợ truy cập đồng thời hiệu quả theo khóa. Các thao tác như `putIfAbsent`, `remove(key, value)`, `replace` và `compute` giúp thực hiện một số cập nhật nguyên tử trên một ánh xạ:

```java
ConcurrentHashMap<String, Integer> counts = new ConcurrentHashMap<>();

counts.merge("login", 1, Integer::sum);
counts.merge("login", 1, Integer::sum);

for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
}
```

`merge` cập nhật giá trị cho khóa theo thao tác nguyên tử của map. Iterator trên `entrySet()` là weakly consistent: trong lúc duyệt, luồng khác có thể thêm, thay đổi hoặc xóa ánh xạ; iterator tiếp tục theo hợp đồng của `ConcurrentHashMap` và có thể phản ánh một phần thay đổi.

Không nên dùng một lượt duyệt weakly consistent để tính một tổng cần chính xác tuyệt đối trong khi các luồng vẫn ghi. Kết quả có thể phản ánh những thời điểm khác nhau. Nếu cần một báo cáo nhất quán, hãy chụp snapshot theo một cơ chế khóa/phiên bản hoặc tạm dừng cập nhật theo giao thức nghiệp vụ.

`ConcurrentHashMap` không cho phép khóa hoặc giá trị `null`. Hãy thiết kế API và logic kiểm tra phù hợp với hạn chế này.

### 5.2. ConcurrentSkipListMap và thứ tự duyệt

Nếu vừa cần cập nhật đồng thời vừa cần thứ tự sắp xếp theo khóa, `ConcurrentSkipListMap` hoặc `ConcurrentSkipListSet` có thể phù hợp. Iterator weakly consistent nhưng vẫn duyệt theo thứ tự tự nhiên hoặc comparator đã cấu hình.

```java
ConcurrentSkipListMap<Integer, String> jobs = new ConcurrentSkipListMap<>();
jobs.put(30, "deploy");
jobs.put(10, "compile");
jobs.put(20, "test");

for (Map.Entry<Integer, String> entry : jobs.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
// 10: compile, 20: test, 30: deploy
```

Thứ tự sắp xếp được duy trì trong collection, nhưng lượt duyệt vẫn không phải snapshot nguyên tử nếu luồng khác cập nhật map cùng lúc.

### 5.3. BlockingQueue cho trao đổi công việc

Nếu bài toán là chuyển công việc từ producer sang consumer, `BlockingQueue` thường diễn đạt đúng mô hình hơn việc chia sẻ một danh sách rồi tự quản lý khóa:

```java
BlockingQueue<String> work = new LinkedBlockingQueue<>();

// Producer
work.put("resize-image");

// Consumer
String task = work.take();
process(task);
```

`put()` có thể chờ khi hàng đợi giới hạn đã đầy; `take()` chờ khi chưa có phần tử. Consumer nên dùng các thao tác lấy phần tử như `take()` hoặc `poll()` để xử lý công việc. Iterator của queue chủ yếu phục vụ quan sát và không phải cơ chế phân phối công việc; duyệt queue không lấy phần tử ra như `take()`.

## 6. Bảo vệ thao tác đơn lẻ và bảo vệ quy tắc nhiều bước

Một collection thread-safe bảo vệ các thao tác mà API cam kết, nhưng không tự làm cho một chuỗi thao tác của ứng dụng trở thành nguyên tử.

Ví dụ sai khi hai luồng cùng đặt chỗ:

```java
if (seats.size() > 0) {
    seats.remove(0);
    confirmBooking();
}
```

Ngay cả khi `seats` là một collection đồng thời, hai luồng vẫn có thể cùng thấy `size() > 0` trước khi một trong hai lấy phần tử. Quy tắc “kiểm tra còn chỗ và lấy một chỗ” cần được thực hiện như một thao tác nguyên tử hoặc dưới cùng một khóa:

```java
final class SeatPool {
    private final Object lock = new Object();
    private final Deque<String> available = new ArrayDeque<>();

    public String reserve() {
        synchronized (lock) {
            return available.pollFirst();
        }
    }
}
```

Ở đây, việc lấy phần tử đầu tiên được bảo vệ bằng một khóa chung. Nếu nghiệp vụ còn cần cập nhật hệ thống thanh toán, ghi cơ sở dữ liệu hoặc gọi dịch vụ ngoài, không nên giữ khóa nội bộ trong suốt các thao tác chậm đó. Thay vào đó, thiết kế một trạng thái đặt chỗ hoặc giao dịch phù hợp ở tầng nghiệp vụ.

Với `ConcurrentHashMap`, hãy ưu tiên các thao tác nguyên tử như `compute`, `merge`, `putIfAbsent` hoặc `replace` cho quy tắc trên một khóa. Nếu bất biến liên quan nhiều khóa hoặc nhiều collection, cần một cơ chế phối hợp rộng hơn; tính thread-safe của từng cấu trúc riêng lẻ không đảm bảo tính nguyên tử xuyên nhiều cấu trúc.

## 7. So sánh ba hướng thiết kế

| Tiêu chí | Khóa khi đọc/ghi và duyệt | Sao chép snapshot | Collection đồng thời |
|---|---|---|---|
| Trạng thái nhìn thấy khi duyệt | Có thể giữ ổn định nếu khóa bao trọn lượt | Cố định theo bản sao tại thời điểm chụp | Theo hợp đồng iterator, thường weakly consistent hoặc snapshot |
| Luồng ghi trong lúc duyệt | Phải chờ nếu dùng cùng khóa | Có thể cập nhật nguồn sau khi snapshot hoàn tất | Được hỗ trợ theo implementation |
| Chi phí bộ nhớ | Thường không cần bản sao | Tốn thêm bộ nhớ cho bản sao | Tùy cấu trúc; không nhất thiết sao chép toàn bộ |
| Chi phí ghi | Có thể chờ khóa | Tạo bản sao, thường O(n) | Tùy collection và thao tác |
| Bảo vệ bất biến nhiều bước | Có thể nếu cùng khóa bao trọn quy tắc | Không tự giải quyết cập nhật nghiệp vụ | Cần thao tác nguyên tử hoặc phối hợp riêng |
| Độ phức tạp thiết kế | Dễ bắt đầu, cần quản lý phạm vi khóa | Dễ đọc snapshot, cần chính sách sao chép | Cần hiểu rõ hợp đồng và mức nhất quán |

Không nên chỉ chọn dựa trên nhãn “thread-safe”. Hãy hỏi liệu client cần snapshot, có chấp nhận bỏ qua cập nhật trong lượt hiện tại, cần thứ tự duyệt nào và thao tác nghiệp vụ có cần nguyên tử trên nhiều phần tử hay không.

## 8. Cách chọn theo tần suất đọc và ghi

| Đặc điểm workload | Hướng lựa chọn ban đầu | Lý do |
|---|---|---|
| Ít luồng, dữ liệu nhỏ, thao tác đơn giản | Collection thông thường với khóa rõ ràng nếu chia sẻ | Cách triển khai dễ hiểu, bảo vệ được bất biến |
| Đọc nhiều, ghi ít, cần lượt duyệt ổn định | `CopyOnWriteArrayList` hoặc snapshot được tạo dưới khóa | Người đọc không phải giữ khóa trong toàn bộ lượt duyệt |
| Đọc và ghi thường xuyên theo khóa | `ConcurrentHashMap` | Hỗ trợ cập nhật và truy cập đồng thời theo khóa |
| Cần thứ tự sắp xếp và cập nhật đồng thời | `ConcurrentSkipListMap` / `ConcurrentSkipListSet` | Kết hợp thứ tự với iterator weakly consistent |
| Nhiều producer/consumer trao đổi công việc | `BlockingQueue` hoặc queue đồng thời phù hợp | Cung cấp thao tác đưa/lấy phần tử theo giao thức queue |
| Cần báo cáo nhất quán trên nhiều phần tử | Snapshot dưới khóa, phiên bản bất biến hoặc giao dịch ở tầng nghiệp vụ | Tránh tổng hợp dữ liệu từ nhiều thời điểm không tương thích |

Đây là điểm xuất phát, không phải quy tắc tuyệt đối. Hãy đo workload thực tế và kiểm tra độ dài lượt duyệt, số lần ghi, kích thước collection, độ trễ cho phép và áp lực bộ nhớ.

## 9. Những lỗi thiết kế thường gặp

### 9.1. Khóa từng lời gọi iterator riêng lẻ

Đồng bộ riêng `hasNext()` và `next()` không bảo vệ toàn bộ lượt duyệt. Luồng ghi có thể chen vào giữa hai thao tác. Nếu cần khóa, giữ cùng khóa trong suốt phần thao tác cần nhất quán.

### 9.2. Tạo snapshot từ collection không được bảo vệ

Sao chép một `ArrayList` đang bị cập nhật đồng thời mà không có khóa hoặc giao thức phối hợp không tự tạo snapshot an toàn. Hãy đảm bảo việc sao chép đọc một trạng thái hợp lệ.

### 9.3. Nhầm unmodifiable view với snapshot

`Collections.unmodifiableList(source)` chặn sửa đổi qua view nhưng vẫn phản ánh thay đổi từ nguồn. Muốn snapshot, phải sao chép nguồn trước rồi mới bọc bản sao.

### 9.4. Nghĩ concurrent iterator là snapshot

Iterator của `ConcurrentHashMap` và nhiều collection đồng thời là weakly consistent. Không dùng chúng để khẳng định toàn bộ collection ở một trạng thái nguyên tử.

### 9.5. Tin rằng collection thread-safe làm phần tử thread-safe

Collection bảo vệ cấu trúc và thao tác theo hợp đồng của nó. Trạng thái mutable của object phần tử vẫn cần bất biến, khóa hoặc cơ chế đồng bộ riêng.

### 9.6. Giữ khóa trong khi gọi mã không kiểm soát

Gọi callback hoặc I/O trong vùng khóa có thể làm giảm thông lượng và tạo deadlock. Nếu có thể, tạo snapshot trong khóa rồi xử lý bên ngoài.

## 10. Kiểm thử chính sách đọc/ghi

Kiểm thử nên xác nhận hợp đồng đã chọn, không dựa vào thời gian chạy ngẫu nhiên. Tránh dùng `Thread.sleep()` để hy vọng một luồng khác đã cập nhật đúng lúc; dùng `CountDownLatch`, `CyclicBarrier` hoặc các công cụ phối hợp để xác định thứ tự sự kiện.

Ví dụ kiểm thử snapshot thủ công:

```java
@Test
void snapshotDoesNotChangeWhenSourceChanges() {
    List<String> source = new ArrayList<>(List.of("A", "B"));
    List<String> snapshot;

    synchronized (source) {
        snapshot = List.copyOf(source);
    }

    source.add("C");

    assertEquals(List.of("A", "B"), snapshot);
    assertEquals(List.of("A", "B", "C"), source);
}
```

Ví dụ kiểm tra snapshot iterator của `CopyOnWriteArrayList`:

```java
@Test
void copyOnWriteIteratorKeepsItsCreationSnapshot() {
    CopyOnWriteArrayList<Integer> source =
        new CopyOnWriteArrayList<>(List.of(1, 2));
    Iterator<Integer> cursor = source.iterator();

    source.add(3);

    List<Integer> actual = new ArrayList<>();
    cursor.forEachRemaining(actual::add);

    assertEquals(List.of(1, 2), actual);
    assertEquals(List.of(1, 2, 3), source);
}
```

Với collection weakly consistent, không khẳng định một kết quả duyệt chính xác nếu cập nhật đồng thời có thể xuất hiện ở bất kỳ thời điểm nào. Thay vào đó, kiểm tra các bảo đảm được tài liệu API nêu, chẳng hạn iterator tiếp tục hợp lệ và không trả phần tử sai kiểu hoặc làm hỏng cấu trúc.

## 11. Checklist thiết kế trước khi đưa vào sử dụng

- Collection có được chia sẻ giữa nhiều luồng không? Nếu có, mọi truy cập có tuân theo một cơ chế phối hợp thống nhất không?
- Người đọc cần trạng thái ổn định trong toàn bộ lượt duyệt hay chấp nhận nhìn thấy một phần cập nhật?
- Nếu dùng khóa, khóa có bao trọn thao tác cần nguyên tử không? Có gọi callback hoặc I/O lâu trong vùng khóa không?
- Nếu dùng snapshot, việc tạo bản sao có được bảo vệ không? Bản sao nông hay sâu? Chi phí bộ nhớ có chấp nhận được không?
- Nếu dùng concurrent collection, iterator là weakly consistent hay snapshot? Thứ tự duyệt có được bảo đảm không?
- Các thao tác nghiệp vụ nhiều bước có được thực hiện nguyên tử không, hay chỉ từng lời gọi collection riêng lẻ được bảo vệ?
- Phần tử bên trong có mutable không? Trạng thái của phần tử được đồng bộ bằng cách nào?
- Kiểm thử có dùng cơ chế phối hợp luồng xác định thay vì dựa vào `sleep` hoặc thứ tự chạy tình cờ không?

## Kết luận

Chọn khóa khi cần bảo vệ một trạng thái chung hoặc một quy tắc nghiệp vụ nhiều bước; chọn snapshot khi cần duyệt ổn định mà không giữ khóa trong toàn bộ quá trình xử lý; chọn concurrent collection khi workload cần đọc và ghi đồng thời theo hợp đồng chuyên biệt. `CopyOnWriteArrayList` phù hợp với đọc nhiều, ghi ít; `ConcurrentHashMap` và các cấu trúc concurrent khác hỗ trợ những kiểu truy cập khác nhưng iterator thường không phải ảnh chụp nguyên tử. Hãy xác định yêu cầu nhất quán trước, bảo vệ cả cấu trúc lẫn trạng thái phần tử theo nhu cầu, và kiểm thử đúng hợp đồng mà API cam kết.
