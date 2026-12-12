# Nhầm fail-fast với an toàn luồng hoặc dùng vòng retry thiếu căn cứ

Iterator fail-fast giúp phát hiện một số thay đổi cấu trúc xảy ra trong khi duyệt collection. Khi iterator phát hiện trạng thái không còn phù hợp với phiên bản mà nó ghi nhận, nó có thể ném `ConcurrentModificationException` (CME). Cơ chế này hữu ích để tìm lỗi sử dụng iterator, nhưng không đồng bộ hóa truy cập, không ngăn luồng khác sửa dữ liệu và không bảo đảm mọi thay đổi đều được phát hiện.

Một lỗi thiết kế phổ biến là xem CME như bằng chứng rằng collection đã được bảo vệ khỏi race condition, hoặc bắt ngoại lệ rồi chạy lại vòng lặp cho đến khi không còn lỗi. Cả hai cách đều đặt quá nhiều kỳ vọng vào fail-fast. Khi review thiết kế Iterator, cần xác định rõ ai được phép sửa collection, người đọc cần nhìn thấy phiên bản dữ liệu nào và tác vụ có thể được thực hiện lại an toàn hay không.

## Fail-fast thực sự có ý nghĩa gì?

Các iterator fail-fast thường ghi nhận một dấu mốc về cấu trúc collection khi được tạo. Với các collection như `ArrayList`, dấu mốc nội bộ thường được biểu diễn bằng bộ đếm thay đổi cấu trúc. Nếu collection bị thêm hoặc xóa phần tử ngoài iterator, một thao tác tiếp theo trên iterator có thể phát hiện dấu mốc đã đổi và ném CME.

Tên `ConcurrentModificationException` dễ khiến người đọc nghĩ rằng phải có nhiều luồng mới xảy ra ngoại lệ. Trên thực tế, thay đổi không phù hợp có thể đến từ chính luồng đang duyệt:

```java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));

for (String name : names) {
    if (name.startsWith("B")) {
        names.remove(name); // sửa cấu trúc collection ngoài iterator
    }
}
```

Vòng lặp for-each sử dụng iterator ở bên dưới. Việc gọi `names.remove()` sửa collection trực tiếp trong khi iterator vẫn đang hoạt động. Với một implementation như `ArrayList`, ví dụ ba phần tử này thậm chí có thể kết thúc mà không ném CME: sau khi xóa `Binh`, vị trí đọc tiếp theo có thể bằng kích thước mới, khiến `hasNext()` trả về `false` trước khi iterator kiểm tra dấu mốc thay đổi. Nếu còn phần tử để gọi `next()`, implementation có thể phát hiện thay đổi ở lần gọi đó. Chi tiết này phụ thuộc implementation; hợp đồng fail-fast không bảo đảm ngoại lệ luôn xuất hiện. Không thấy CME cũng không chứng minh thao tác sửa collection là an toàn.

Nếu mục tiêu là xóa phần tử ngay trong lượt duyệt, hãy dùng `Iterator.remove()`:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        iterator.remove();
    }
}
```

Thao tác xóa được thực hiện qua chính iterator đang duyệt, nên implementation có thể cập nhật trạng thái duyệt tương ứng. Với các collection hỗ trợ thao tác hàng loạt, `removeIf()` cũng có thể diễn đạt rõ ý định lọc và xóa:

```java
names.removeIf(name -> name.startsWith("B"));
```

Hai cách trên giải quyết việc xóa theo hợp đồng của collection. Chúng không tự làm cho collection an toàn khi nhiều luồng cùng truy cập.

## Fail-fast không phải là cơ chế đồng bộ

Fail-fast là cơ chế phát hiện lỗi best-effort. Tài liệu Java quy định không thể bảo đảm phát hiện thay đổi không đồng bộ trong mọi trường hợp; chương trình đúng không được phụ thuộc vào việc CME chắc chắn xảy ra. Vì vậy, không thể dùng việc “không thấy CME” để kết luận rằng:

- Không có luồng nào khác sửa collection.
- Iterator luôn đọc một ảnh chụp dữ liệu nhất quán.
- Các phần tử đã đọc không bị thay đổi trong lúc xử lý.
- Thao tác trên collection có tính nguyên tử hoặc có thứ tự giữa các luồng.
- Chương trình không có race condition hoặc lỗi hiển thị bộ nhớ.

Bộ đếm phiên bản nội bộ của một collection cũng không phải khóa. Nó không giữ quyền sở hữu dữ liệu trong suốt lượt duyệt, không buộc các luồng khác chờ và không thay thế quan hệ happens-before mà cơ chế đồng bộ của Java cung cấp.

Ngay cả khi một collection phát hiện thay đổi cấu trúc, ngoại lệ chỉ báo rằng iterator không thể tiếp tục theo giả định ban đầu. Nó không hoàn tác những công việc đã thực hiện trước khi ngoại lệ xảy ra và cũng không khôi phục collection về trạng thái trước đó.

## Vì sao vòng retry bắt CME thường sai?

Một cách xử lý thường thấy là bắt CME rồi lặp lại toàn bộ thao tác:

```java
while (true) {
    try {
        for (Order order : sharedOrders) {
            sendReminder(order);
        }
        break;
    } catch (ConcurrentModificationException ex) {
        // Thử lại toàn bộ lượt duyệt.
    }
}
```

Vòng retry này không có đủ thông tin để biết phần nào đã hoàn thành. Nếu `sendReminder()` đã gửi thông báo cho một số đơn hàng trước khi iterator ném CME, lần thử tiếp theo có thể gửi lại các thông báo đó. Nếu tác vụ ghi dữ liệu, trừ tiền, tạo đơn hoặc phát sự kiện, việc chạy lại có thể tạo tác động trùng lặp.

Retry cũng không tạo ra một ảnh chụp nhất quán. Collection có thể tiếp tục thay đổi trong lần chạy mới; một phần tử có thể đã được thêm, bị xóa hoặc thay đổi nội dung. Nếu có luồng ghi liên tục, vòng lặp có thể thất bại lặp đi lặp lại và không bao giờ kết thúc. Việc thêm `sleep()` hoặc giới hạn số lần thử chỉ thay đổi tần suất hay giới hạn thời gian chờ, không xác lập được dữ liệu nào là đầu vào đúng của nghiệp vụ.

Một số rủi ro cần nhận diện khi review:

| Cách xử lý | Rủi ro |
|---|---|
| Bắt CME rồi tiếp tục dùng iterator cũ | Iterator đã mất hiệu lực theo hợp đồng fail-fast; lần gọi sau có thể tiếp tục thất bại |
| Tạo iterator mới và chạy lại từ đầu | Những phần tử đã xử lý có thể bị xử lý lặp |
| Chạy lại phần còn lại dựa trên chỉ số cũ | Collection có thể đã dịch vị trí, nên chỉ số không còn trỏ đến cùng phần tử |
| Retry vô hạn đến khi hết CME | Có thể không tiến triển nếu collection liên tục bị sửa |
| Coi lần chạy không ném CME là thành công nhất quán | Fail-fast best-effort, không cung cấp bảo đảm snapshot hay đồng bộ |

Retry chỉ có thể được cân nhắc khi ứng dụng có một giao thức retry rõ ràng: dữ liệu đầu vào của lần thử được xác định, tác động có tính idempotent hoặc có khóa chống trùng, số lần thử có giới hạn và điều kiện dừng được quy định. Bắt CME đơn thuần không cung cấp những thuộc tính đó.

## Chọn chính sách truy cập theo yêu cầu dữ liệu

Trước khi chọn Iterator hoặc collection, hãy trả lời câu hỏi: trong lúc duyệt, luồng ghi có được phép thay đổi dữ liệu không, và luồng đọc cần nhìn thấy điều gì?

### Một lượt duyệt nhất quán trong khi giữ khóa

Nếu cần duyệt collection trong khi không cho phép thao tác khác thay đổi cấu trúc, dùng cùng một khóa cho cả lượt duyệt và mọi thao tác ghi. Với `Collections.synchronizedList`, tài liệu yêu cầu đồng bộ trên chính đối tượng list trong lúc duyệt:

```java
List<String> sharedNames = Collections.synchronizedList(
        new ArrayList<>(List.of("An", "Binh", "Chi")));

synchronized (sharedNames) {
    Iterator<String> iterator = sharedNames.iterator();
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
```

Các phương thức của wrapper đồng bộ hóa thao tác riêng lẻ. Khối `synchronized` ở trên giữ khóa trong toàn bộ lượt duyệt, vì vậy các thao tác qua wrapper phải chờ đến khi khối kết thúc. Mọi đường truy cập khác đến collection phải tuân theo cùng chính sách; không được giữ và sửa trực tiếp danh sách nền bên ngoài wrapper.

Giữ khóa trong khi xử lý từng phần tử có thể làm luồng ghi chờ lâu, đặc biệt nếu `process()` thực hiện I/O hoặc gọi dịch vụ bên ngoài. Khi có thể, chỉ sao chép dữ liệu dưới khóa rồi xử lý bản sao bên ngoài khóa.

### Chụp snapshot rồi xử lý bên ngoài khóa

Nếu nghiệp vụ chấp nhận xử lý dữ liệu tại thời điểm chụp, hãy tạo bản sao trong vùng được bảo vệ và duyệt bản sao:

```java
List<String> snapshot;
synchronized (sharedNames) {
    snapshot = new ArrayList<>(sharedNames);
}

for (String name : snapshot) {
    process(name);
}
```

Trong ví dụ này, `sharedNames` là danh sách đồng bộ ở phần trước. Việc tạo bản sao diễn ra trong cùng khóa mà các thao tác ghi qua wrapper sử dụng. Sau khi sao chép, luồng khác có thể thay đổi danh sách gốc mà không làm iterator của `snapshot` bị vô hiệu. Snapshot là bản sao nông: nếu phần tử là đối tượng mutable, các tham chiếu trong bản sao vẫn trỏ đến cùng đối tượng. Nếu cần ảnh chụp cả trạng thái bên trong đối tượng, phải dùng đối tượng bất biến hoặc sao chép dữ liệu theo hợp đồng nghiệp vụ.

Không sao chép một `ArrayList` đang bị nhiều luồng sửa mà không có đồng bộ rồi cho rằng bản sao luôn an toàn. Chính thao tác tạo snapshot cũng cần một cơ chế bảo vệ nhất quán với mọi bên ghi.

### Chọn collection concurrent hoặc snapshot chuyên dụng

Một số collection có hợp đồng iterator được thiết kế cho truy cập đồng thời:

| Cấu trúc | Hành vi duyệt | Phù hợp khi |
|---|---|---|
| `ArrayList` có khóa ngoài | Iterator thông thường; người dùng bảo vệ cả lượt duyệt bằng cùng khóa | Cần kiểm soát chặt thời điểm đọc và ghi |
| `Collections.synchronizedList(...)` | Các thao tác riêng lẻ được đồng bộ; lượt duyệt vẫn cần `synchronized(list)` | Muốn wrapper đồng bộ cho danh sách có tần suất ghi và đọc vừa phải |
| `CopyOnWriteArrayList` | Iterator duyệt snapshot tại thời điểm iterator được tạo; iterator không hỗ trợ `remove()` | Nhiều lượt đọc, ít thay đổi và chấp nhận chi phí sao chép khi ghi |
| `ConcurrentHashMap` | Iterator weakly consistent, không ném `ConcurrentModificationException`; có thể phản ánh một số thay đổi trong lúc duyệt | Duyệt map đồng thời khi không cần snapshot chính xác tại một thời điểm |

Các hợp đồng này không thể thay thế cho nhau. Iterator snapshot của `CopyOnWriteArrayList` tiếp tục nhìn thấy mảng tham chiếu đã chụp khi iterator được tạo; nó không phản ánh các lần thêm hoặc xóa sau đó. Iterator weakly consistent của `ConcurrentHashMap` không bảo đảm một ảnh chụp toàn bộ map tại một thời điểm. Hãy chọn theo yêu cầu nhất quán, không chỉ theo việc collection có ném CME hay không.

## Khi nào retry có thể chấp nhận được?

Retry không phải lúc nào cũng sai. Nó phù hợp khi hệ thống đã xác định rõ cách tạo lại đầu vào và kiểm soát tác động phụ. Ví dụ, một tác vụ có thể đọc snapshot có phiên bản, tính toán kết quả thuần túy, rồi ghi kết quả chỉ khi phiên bản vẫn còn hiện hành. Nếu phiên bản đã đổi, tác vụ bỏ kết quả cũ và bắt đầu lại từ một snapshot mới. Điều kiện kiểm tra phiên bản và thao tác ghi cần được thực hiện nguyên tử bằng khóa hoặc cơ chế compare-and-set phù hợp.

Với tác vụ bên ngoài như gửi thông báo hoặc gọi API thanh toán, cần thêm idempotency key hay cơ chế ghi nhận tiến độ để việc chạy lại không lặp tác động. Retry nên có giới hạn, khoảng chờ và chính sách khi hết số lần thử. CME không nên là tín hiệu duy nhất cho một giao thức retry nếu hệ thống không xác định được snapshot và trạng thái hoàn thành.

Nếu mục tiêu chỉ là đọc các phần tử mới nhất mà không yêu cầu một snapshot chính xác, collection concurrent với iterator weakly consistent có thể phù hợp hơn. Nếu nghiệp vụ yêu cầu xử lý đúng một tập dữ liệu tại một phiên bản cụ thể, hãy tạo snapshot hoặc giữ khóa; không suy ra tính nhất quán từ việc iterator không ném ngoại lệ.

## Tiêu chí review thiết kế Iterator

Khi đánh giá mã có duyệt collection được chia sẻ, hãy kiểm tra các điểm sau:

1. **Quyền sửa:** Có bao nhiêu nơi được phép thêm, xóa hoặc thay đổi phần tử trong lúc duyệt? Các nơi đó dùng cùng khóa hay giao thức đồng bộ không?
2. **Hợp đồng dữ liệu:** Người đọc cần snapshot, weakly consistent view hay dữ liệu được khóa ổn định trong toàn lượt duyệt?
3. **Thao tác xóa:** Nếu chỉ xóa phần tử hiện tại, mã có dùng `Iterator.remove()` hoặc API xóa phù hợp không?
4. **Xử lý CME:** CME có bị bắt để tiếp tục dùng iterator cũ hoặc retry vô hạn không? Nếu có retry, snapshot và điều kiện an toàn khi chạy lại được xác định ở đâu?
5. **Tác động phụ:** Nếu một lượt xử lý chạy lại, có thể gửi trùng thông báo, ghi trùng dữ liệu hoặc thực hiện hành động không thể hoàn tác không?
6. **Giới hạn đồng bộ:** Khóa có được giữ quá lâu qua I/O hoặc lời gọi bên ngoài không? Có thể chụp snapshot dưới khóa rồi xử lý bên ngoài không?
7. **Kiểm thử:** Có kiểm thử thay đổi cấu trúc cùng luồng, thay đổi từ luồng khác theo chính sách đồng bộ, và xác minh kết quả cuối không?
8. **Tài liệu hợp đồng:** Mã có nói rõ snapshot, weak consistency, fail-fast và giới hạn thread-safety để người dùng không suy diễn từ tên API không?

Một review tốt cần xem cả iterator lẫn vòng đời dữ liệu quanh iterator. Câu hỏi không chỉ là “có CME không?” mà là “nếu collection thay đổi đúng lúc này, tác vụ phải đọc tập phần tử nào, và kết quả đã tạo ra có còn hợp lệ không?”.

## Kết luận

Fail-fast giúp phát hiện một số thay đổi cấu trúc không phù hợp trong lúc duyệt; nó không khóa collection, không bảo đảm visibility giữa các luồng và không tạo snapshot. Bắt CME rồi chạy lại vòng lặp có thể lặp tác động phụ, bỏ lỡ tính nhất quán hoặc không bao giờ kết thúc. Hãy chọn rõ một chính sách: dùng iterator và khóa chung khi cần ổn định trong lượt duyệt, chụp snapshot khi muốn xử lý ngoài khóa, hoặc dùng collection concurrent khi hợp đồng weakly consistent phù hợp. Chỉ thiết kế retry khi có đầu vào phiên bản rõ ràng, tác động an toàn khi chạy lại và giới hạn thử cụ thể.
