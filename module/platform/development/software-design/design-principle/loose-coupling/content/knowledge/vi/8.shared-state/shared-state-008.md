# Đánh giá đồng bộ hóa và tranh chấp tài nguyên dùng chung

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt race condition, data race và resource contention.
- Nhận diện trạng thái mutable hoặc tài nguyên đang được nhiều luồng, tiến trình hay dịch vụ cùng truy cập.
- Đánh giá phạm vi critical section và mức độ khóa phù hợp với tài nguyên.
- Phân tích deadlock, starvation, lock convoy và ảnh hưởng của đồng bộ hóa đến hiệu năng.
- Chọn cơ chế đồng bộ hóa hoặc thiết kế quyền sở hữu trạng thái để giảm tranh chấp.
- Kiểm thử tính đúng đắn khi nhiều thao tác diễn ra đồng thời.

## 1. Trạng thái dùng chung tạo ra phụ thuộc giữa các thành phần

Hai thành phần có thể không gọi trực tiếp nhau nhưng vẫn phụ thuộc vào cùng một trạng thái hoặc tài nguyên. Ví dụ, nhiều request cùng cập nhật số dư một tài khoản, nhiều worker cùng xử lý một hàng đợi, nhiều tiến trình cùng ghi một tệp hoặc nhiều dịch vụ cùng sử dụng một giới hạn tốc độ của nhà cung cấp.

**Trạng thái dùng chung (shared state)** là dữ liệu hoặc tài nguyên có thể được nhiều thành phần truy cập. Nó có thể là biến trong bộ nhớ, cache, hàng đợi, tệp, bản ghi cơ sở dữ liệu, thiết bị hoặc dịch vụ bên ngoài.

Chia sẻ trạng thái có thể thuận tiện, nhưng nó tạo ra một dạng coupling: các thành phần cùng phụ thuộc vào cách dữ liệu được tổ chức, quy tắc cập nhật và thời điểm thay đổi. Nếu nhiều bên có thể ghi, việc xác định ai sở hữu quyết định và cách phối hợp trở nên khó hơn.

Khi các thao tác chạy đồng thời, thứ tự thực thi có thể khác nhau giữa các lần chạy. Nếu kết quả phụ thuộc vào thứ tự đó, hệ thống có thể gặp lỗi chỉ xuất hiện khi tải cao hoặc trong một khoảng thời gian ngắn.

Mục tiêu thiết kế là bảo đảm các thao tác trên tài nguyên dùng chung vẫn đúng và có thể dự đoán, đồng thời giới hạn số thành phần phải biết cách đồng bộ hóa. Một ranh giới tốt thường đặt quyền sở hữu trạng thái và quy tắc cập nhật ở một nơi rõ ràng.

## 2. Phân biệt race condition, data race và contention

Ba khái niệm liên quan nhưng không đồng nghĩa.

### 2.1. Race condition

**Race condition (điều kiện tranh đua)** xảy ra khi kết quả của hệ thống phụ thuộc vào thứ tự hoặc thời điểm tương đối của các thao tác đồng thời. Nếu thứ tự thay đổi, kết quả có thể khác hoặc vi phạm quy tắc nghiệp vụ.

Ví dụ, hai request cùng đọc số dư 1.000.000 đồng. Mỗi request muốn trừ 700.000 đồng. Nếu cả hai đều đọc giá trị cũ trước khi ghi, cả hai có thể cho rằng tài khoản đủ tiền và cùng thực hiện cập nhật. Kết quả cuối cùng có thể không phản ánh đúng quy tắc “không cho phép số dư âm”.

### 2.2. Data race

**Data race (tranh chấp dữ liệu)** là một dạng truy cập bộ nhớ đồng thời, trong đó ít nhất một thao tác ghi và các thao tác không được đồng bộ hóa theo mô hình bộ nhớ của ngôn ngữ hoặc nền tảng. Data race có thể làm kết quả đọc không nhất quán hoặc gây hành vi không xác định trong một số ngôn ngữ.

Một race condition có thể xuất hiện ở mức nghiệp vụ ngay cả khi mỗi thao tác đọc và ghi riêng lẻ đều an toàn theo runtime. Ví dụ, một chuỗi đọc rồi ghi trong nhiều bước có thể bị xen kẽ bởi request khác. Vì vậy, “mỗi lệnh là atomic” không có nghĩa “cả quy trình là atomic”.

### 2.3. Resource contention

**Resource contention (tranh chấp tài nguyên)** xảy ra khi nhiều thao tác cùng cần một tài nguyên có giới hạn và phải chờ nhau. Tài nguyên có thể là một mutex, connection pool, CPU, ổ đĩa, hàng đợi, một hàng dữ liệu bị khóa hoặc giới hạn request của dịch vụ bên ngoài.

Contention có thể xảy ra dù hệ thống hoàn toàn đúng về mặt đồng bộ hóa. Ví dụ, một mutex bảo vệ dữ liệu chính xác nhưng mọi request đều phải chờ cùng một khóa, khiến throughput giảm khi tải tăng.

| Khái niệm | Câu hỏi cần đặt ra | Hệ quả thường gặp |
| --- | --- | --- |
| Race condition | Kết quả có phụ thuộc vào thứ tự chạy không? | Kết quả nghiệp vụ sai hoặc không ổn định. |
| Data race | Có truy cập bộ nhớ xung đột mà thiếu đồng bộ hóa không? | Dữ liệu không nhất quán hoặc hành vi không an toàn theo mô hình bộ nhớ. |
| Resource contention | Có nhiều bên phải chờ cùng một tài nguyên không? | Độ trễ tăng, throughput giảm và thời gian chờ biến động. |

Một thiết kế cần kiểm tra cả tính đúng đắn lẫn khả năng mở rộng. Chỉ thêm khóa có thể loại bỏ một race condition nhưng cũng có thể tạo contention nghiêm trọng.

## 3. Vì sao thao tác đọc rồi ghi dễ gây lỗi?

Nhiều cập nhật có dạng “đọc giá trị hiện tại, tính giá trị mới, rồi ghi lại”. Nếu chuỗi này không được bảo vệ như một thao tác thống nhất, các request có thể xen vào nhau.

Ví dụ minh họa:

~~~ts
async function withdraw(accountId: string, amount: number): Promise<void> {
  const account = await repository.findById(accountId);
  if (account.balance < amount) {
    throw new Error("Insufficient funds");
  }

  account.balance -= amount;
  await repository.save(account);
}
~~~

Giả sử số dư ban đầu là 1.000.000 đồng và hai request cùng rút 700.000 đồng. Cả hai có thể đọc số dư cũ trước khi request nào lưu kết quả. Mỗi request đều vượt qua kiểm tra, mặc dù tổng số tiền muốn rút lớn hơn số dư.

Một lịch thực thi có thể là:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Repository
    A->>DB: Đọc số dư = 1.000.000
    B->>DB: Đọc số dư = 1.000.000
    A->>A: Kiểm tra đủ tiền
    B->>B: Kiểm tra đủ tiền
    A->>DB: Ghi số dư = 300.000
    B->>DB: Ghi số dư = 300.000
    Note over A,DB: Cả hai request có thể báo thành công dù đã chấp nhận tổng số tiền vượt số dư ban đầu.
~~~

Đây là lỗi logic do toàn bộ thao tác kiểm tra và cập nhật không được thực hiện như một đơn vị nhất quán. Cần chọn cơ chế bảo vệ phù hợp với nơi lưu trạng thái và phạm vi triển khai.

## 4. Xác định tài nguyên và vùng cần bảo vệ

Trước khi chọn mutex, lock hoặc transaction, hãy xác định chính xác tài nguyên nào đang được chia sẻ và bất biến nào cần giữ.

Ví dụ:

- Một biến đếm số lượng request đang hoạt động.
- Một bản ghi tài khoản có số dư.
- Một tệp nhật ký được nhiều worker ghi.
- Một cache chứa trạng thái phiên đăng nhập.
- Một hàng đợi công việc có nhiều consumer.
- Một quota dùng chung cho tất cả instance gọi API đối tác.

Với mỗi tài nguyên, hãy trả lời:

1. Ai được đọc và ai được ghi?
2. Có bao nhiêu luồng, tiến trình hoặc instance cùng truy cập?
3. Những thao tác nào phải được xem là một đơn vị nguyên tử?
4. Bất biến nào phải luôn đúng trước và sau cập nhật?
5. Tài nguyên nằm trong một tiến trình, một máy hay nhiều máy?
6. Khi một bên bị dừng giữa chừng, trạng thái có thể phục hồi như thế nào?

Không phải mọi vùng mã truy cập cùng dữ liệu đều cần khóa. Nếu dữ liệu bất biến sau khi tạo, hoặc mỗi thành phần sở hữu một bản sao riêng không thể ghi chồng lên nhau, có thể không cần đồng bộ hóa. Khóa chỉ có ý nghĩa khi nó bảo vệ một bất biến trước các thao tác có thể xung đột.

## 5. Critical section và phạm vi khóa

**Critical section (vùng tới hạn)** là đoạn thao tác trên tài nguyên dùng chung cần được thực hiện theo một quy tắc loại trừ hoặc đồng bộ hóa. Với mutex, tại một thời điểm chỉ một chủ sở hữu được vào vùng được bảo vệ bởi mutex đó.

Phạm vi khóa cần đủ rộng để bảo vệ toàn bộ bất biến, nhưng đủ hẹp để tránh giữ tài nguyên lâu hơn cần thiết.

### 5.1. Khóa quá hẹp

Nếu chỉ khóa thao tác ghi nhưng để bước đọc và kiểm tra ở ngoài, hai request vẫn có thể cùng đọc giá trị cũ rồi lần lượt ghi kết quả. Khóa không bảo vệ trọn vẹn chuỗi đọc, kiểm tra và cập nhật.

Ví dụ về cách nghĩ sai:

~~~ts
const current = await readBalance(accountId);
if (current >= amount) {
  await mutex.runExclusive(async () => {
    await writeBalance(accountId, current - amount);
  });
}
~~~

Hai request có thể đọc cùng một số dư trước khi lấy khóa. Dù ghi được tuần tự, phép tính vẫn dùng dữ liệu cũ. Vùng cần bảo vệ phải bao gồm việc đọc lại giá trị hiện tại, kiểm tra điều kiện và cập nhật, hoặc dùng một thao tác atomic tại nơi lưu trữ.

### 5.2. Khóa quá rộng

Nếu khóa được giữ trong lúc gọi mạng, chờ người dùng, đọc tệp lớn hoặc thực hiện tính toán không liên quan, các request khác phải chờ lâu. Điều này làm giảm concurrency và có thể tạo hàng đợi chờ khóa.

Một nguyên tắc thực tế:

- Chuẩn bị dữ liệu không phụ thuộc trạng thái dùng chung trước khi lấy khóa.
- Giữ vùng tới hạn tập trung vào việc đọc, kiểm tra và cập nhật trạng thái cần bảo vệ.
- Giải phóng khóa ngay khi bất biến đã được bảo đảm.
- Không giữ khóa qua một thao tác I/O chậm nếu có thể dùng transaction, trạng thái trung gian hoặc thiết kế khác.

Không thể rút ngắn vùng khóa bằng cách bỏ một bước cần thiết để bảo vệ bất biến. Cần ưu tiên tính đúng đắn, sau đó đo hiệu năng và điều chỉnh cấu trúc.

## 6. Granularity: khóa thô và khóa mịn

**Lock granularity (độ hạt khóa)** mô tả phạm vi tài nguyên mà một khóa bảo vệ.

| Cách khóa | Ví dụ | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| Khóa thô (coarse-grained) | Một khóa bảo vệ toàn bộ danh sách tài khoản. | Dễ hiểu, ít nguy cơ xung đột giữa nhiều khóa. | Các thao tác trên tài khoản khác nhau vẫn phải chờ nhau. |
| Khóa mịn (fine-grained) | Mỗi tài khoản có một khóa riêng. | Các thao tác trên tài khoản khác nhau có thể chạy song song. | Quản lý nhiều khóa phức tạp hơn; thao tác nhiều tài khoản cần quy tắc lấy khóa. |

Khóa thô có thể phù hợp khi dữ liệu nhỏ, tải thấp và ưu tiên sự đơn giản. Khi contention được đo thấy rõ, khóa mịn có thể tăng concurrency. Tuy nhiên, thêm nhiều khóa mà không có quy tắc thứ tự có thể làm tăng nguy cơ deadlock.

Hãy chọn độ hạt dựa trên bất biến và mô hình truy cập. Nếu hai tài khoản cần chuyển tiền cho nhau, khóa theo từng tài khoản có thể cho phép các giao dịch không liên quan chạy song song, nhưng giao dịch liên quan vẫn cần khóa cả hai tài khoản theo một thứ tự nhất quán.

## 7. Các cơ chế đồng bộ hóa phổ biến

Không có một cơ chế phù hợp cho mọi loại tài nguyên. Cần chọn theo phạm vi chia sẻ, mức độ xung đột và yêu cầu nhất quán.

### 7.1. Mutex

Mutex (mutual exclusion) cho phép một luồng hoặc tác vụ sở hữu khóa tại một thời điểm. Nó phù hợp để bảo vệ trạng thái mutable trong một tiến trình hoặc một runtime có hỗ trợ cơ chế khóa tương ứng.

Mutex không tự bảo vệ dữ liệu trong tiến trình khác hoặc instance khác. Nếu ứng dụng chạy nhiều container, mỗi container có mutex riêng; các mutex đó không phối hợp với nhau.

### 7.2. Semaphore

Semaphore giới hạn số tác vụ có thể sử dụng một nhóm tài nguyên cùng lúc. Ví dụ, một connection pool có thể chỉ cho phép tối đa 20 thao tác đồng thời. Semaphore phù hợp khi tài nguyên có số lượng hữu hạn và không cần loại trừ tuyệt đối một tác vụ duy nhất.

### 7.3. Read-write lock

Read-write lock cho phép nhiều reader cùng đọc khi không có writer, còn writer cần quyền độc quyền theo quy tắc của cơ chế. Nó hữu ích khi đọc nhiều và ghi ít. Nếu writer thường xuyên phải chờ reader hoặc ngược lại, cần xem chính sách fairness và đo thời gian chờ thực tế.

### 7.4. Atomic operation

Atomic operation thực hiện một cập nhật không thể bị xen giữa theo mức bảo đảm của nền tảng. Ví dụ, thao tác tăng bộ đếm nguyên tử tránh tình trạng hai luồng cùng đọc rồi ghi đè kết quả.

Atomic counter chỉ giải quyết phép cập nhật bộ đếm. Nó không tự bảo vệ một bất biến phức tạp gồm nhiều trường hoặc nhiều tài nguyên. Với các quy tắc nhiều bước, cần transaction, lock hoặc mô hình cập nhật khác.

### 7.5. Transaction và khóa ở cơ sở dữ liệu

Khi trạng thái nằm trong cơ sở dữ liệu, transaction và cơ chế đồng thời của database thường là nơi phù hợp để bảo vệ cập nhật. Ví dụ, thay vì đọc số dư về ứng dụng rồi mới quyết định cập nhật, có thể dùng một câu lệnh điều kiện:

~~~sql
UPDATE accounts
SET balance_minor = balance_minor - :amount
WHERE account_id = :account_id
  AND balance_minor >= :amount;
~~~

Ứng dụng kiểm tra số hàng được cập nhật. Nếu không có hàng nào được cập nhật, tài khoản không tồn tại hoặc số dư không đủ theo điều kiện đã đặt; hệ thống có thể phân biệt hai trường hợp bằng truy vấn phù hợp nếu nghiệp vụ yêu cầu.

Đối với chuyển tiền giữa hai tài khoản, cần bảo đảm cả hai cập nhật cùng thành công hoặc cùng rollback trong một transaction. Nếu dùng khóa hàng, có thể khóa các tài khoản theo thứ tự định danh ổn định để giảm nguy cơ hai giao dịch khóa chéo. Cú pháp và mức cô lập cụ thể tùy database; cần kiểm tra tài liệu và hành vi của hệ quản trị đang dùng.

### 7.6. Optimistic concurrency control

Optimistic concurrency control giả định xung đột không thường xuyên. Mỗi bản ghi có version hoặc concurrency token. Khi cập nhật, ứng dụng chỉ ghi nếu version vẫn là giá trị đã đọc:

~~~sql
UPDATE documents
SET content = :new_content,
    version = version + 1
WHERE document_id = :id
  AND version = :expected_version;
~~~

Nếu số hàng cập nhật bằng không, dữ liệu đã bị thay đổi bởi một thao tác khác. Caller có thể đọc lại, hợp nhất hoặc báo xung đột. Cách này hữu ích khi đọc nhiều, ghi ít và không muốn giữ khóa trong thời gian dài.

## 8. Deadlock, starvation và lock convoy

Đồng bộ hóa có thể tạo ra vấn đề mới nếu cách lấy và giữ khóa không được thiết kế cẩn thận.

### 8.1. Deadlock

Deadlock (bế tắc) xảy ra khi các tác vụ chờ nhau theo vòng tròn và không tác vụ nào có thể tiếp tục.

Ví dụ:

- Giao dịch A giữ khóa tài khoản 1 và chờ khóa tài khoản 2.
- Giao dịch B giữ khóa tài khoản 2 và chờ khóa tài khoản 1.
- A và B đều không thể tiếp tục để giải phóng khóa đang giữ.

Một cách giảm nguy cơ là quy định thứ tự lấy khóa thống nhất, chẳng hạn luôn khóa tài khoản có ID nhỏ trước rồi đến tài khoản có ID lớn. Cần bổ sung timeout hoặc cơ chế phát hiện deadlock của database, và thiết kế retry có giới hạn khi transaction bị hủy an toàn.

### 8.2. Starvation

Starvation (thiếu cơ hội tiến triển) xảy ra khi một tác vụ liên tục không lấy được tài nguyên vì các tác vụ khác luôn được ưu tiên hoặc chiếm giữ tài nguyên. Một hệ thống có throughput tổng thể tốt vẫn có thể khiến một số request chờ rất lâu.

Có thể giảm nguy cơ bằng chính sách fairness phù hợp, giới hạn thời gian giữ khóa, giới hạn số lần retry và theo dõi độ trễ ở các phân vị cao. Fairness có thể làm giảm throughput trong một số trường hợp, vì vậy cần cân nhắc theo yêu cầu sản phẩm.

### 8.3. Lock convoy

Lock convoy xuất hiện khi nhiều tác vụ xếp hàng chờ cùng một khóa. Khi chủ sở hữu khóa bị tạm dừng hoặc chạy chậm, hàng đợi có thể kéo dài và làm giảm hiệu quả xử lý song song.

Hãy theo dõi thời gian chờ khóa, thời gian giữ khóa, số tác vụ đang chờ và tỷ lệ timeout. Nếu một khóa trở thành điểm nghẽn, xem xét giảm vùng tới hạn, chia nhỏ tài nguyên hoặc chuyển sang mô hình không chia sẻ trạng thái mutable.

## 9. Khi nào nên tránh chia sẻ trạng thái mutable?

Đồng bộ hóa không phải giải pháp đầu tiên cho mọi vấn đề. Một cách mạnh hơn để giảm coupling là hạn chế số thành phần có quyền thay đổi cùng một trạng thái.

### 9.1. Immutable data

Dữ liệu bất biến sau khi tạo có thể được nhiều thành phần đọc mà không cần khóa ghi. Khi cần thay đổi, tạo phiên bản mới rồi công bố tham chiếu mới theo cơ chế an toàn của nền tảng.

### 9.2. Message passing

Thay vì nhiều worker cùng sửa một đối tượng, gửi thông điệp mô tả yêu cầu cập nhật đến một thành phần sở hữu trạng thái. Thành phần đó xử lý các thông điệp theo thứ tự hoặc theo chính sách đã định nghĩa.

Ví dụ, một actor sở hữu trạng thái của một tài khoản và nhận các lệnh nạp, rút hoặc chuyển tiền. Các caller không truy cập trực tiếp số dư mutable; chúng gửi lệnh qua mailbox. Cách này làm rõ quyền sở hữu và có thể giảm xung đột ghi, nhưng cần xử lý backpressure, lưu trữ bền vững và phục hồi khi actor dừng.

### 9.3. Partitioning hoặc sharding

Chia tài nguyên theo khóa sở hữu, chẳng hạn phân vùng theo account ID. Mỗi phân vùng có thể được xử lý độc lập, giảm số tác vụ cạnh tranh trên cùng một vùng trạng thái. Các thao tác xuyên phân vùng sẽ phức tạp hơn và có thể cần phối hợp nhiều bên.

### 9.4. Single writer

Một thành phần duy nhất chịu trách nhiệm ghi một vùng dữ liệu, trong khi nhiều thành phần khác gửi yêu cầu hoặc chỉ đọc. Single writer làm rõ nơi bảo vệ bất biến và giảm nhu cầu khóa phân tán. Đổi lại, thành phần ghi có thể trở thành nút thắt nếu không có partitioning hoặc khả năng mở rộng phù hợp.

## 10. Đồng bộ hóa trong hệ phân tán

Khi ứng dụng chạy nhiều tiến trình hoặc nhiều máy, mutex trong bộ nhớ của một tiến trình không đủ để bảo vệ tài nguyên dùng chung giữa các instance.

### 10.1. Distributed lock

Distributed lock cho phép nhiều instance phối hợp quyền truy cập một tài nguyên thông qua một hệ thống điều phối chung. Ví dụ, một tác vụ định kỳ cần bảo đảm chỉ một worker thực hiện tại một thời điểm.

Distributed lock cần xác định:

- Cơ chế cấp và giải phóng quyền sở hữu.
- Lease hoặc thời hạn khóa để tránh khóa tồn tại vô hạn khi worker bị dừng.
- Cách xử lý khi worker giữ khóa bị treo lâu hơn lease.
- Khả năng phân vùng mạng và sự cố của hệ thống cấp khóa.
- Cách bảo đảm một worker cũ không tiếp tục ghi sau khi quyền sở hữu đã hết hạn.

Chỉ dựa vào thời gian lease có thể chưa đủ. Một worker có thể bị tạm dừng, lease hết hạn, worker khác nhận khóa rồi worker cũ tiếp tục chạy. **Fencing token** là số thứ tự tăng theo mỗi lần cấp quyền; hệ thống nhận ghi có thể từ chối thao tác mang token cũ hơn. Cơ chế này giúp ngăn chủ sở hữu cũ ghi đè sau khi mất quyền, nếu tài nguyên đích thực sự kiểm tra token.

Distributed lock làm tăng độ phức tạp vận hành. Nếu có thể dùng transaction, unique constraint, compare-and-set hoặc một cơ chế single-writer của nền tảng, hãy đánh giá các lựa chọn đó trước.

### 10.2. Không đồng nhất lock với transaction

Lock điều phối quyền truy cập trong một phạm vi; transaction xác định một nhóm thao tác dữ liệu được commit hoặc rollback theo các bảo đảm của hệ thống lưu trữ. Một distributed lock không tự động bảo đảm nhiều lần ghi ở nhiều hệ thống trở thành một transaction nguyên tử.

Nếu một quy trình cập nhật database rồi gọi API đối tác, lock không thể rollback tác dụng phụ đã xảy ra ở phía đối tác. Cần thiết kế trạng thái trung gian, idempotency, outbox, saga hoặc thao tác bù trừ tùy yêu cầu nghiệp vụ.

### 10.3. Shared quota và giới hạn tốc độ

Nếu nhiều instance cùng gọi một API đối tác có quota chung, bộ đếm cục bộ ở mỗi instance có thể khiến tổng lưu lượng vượt giới hạn. Cần một bộ điều phối quota dùng chung hoặc phân bổ ngân sách theo instance với giới hạn an toàn. Việc lựa chọn phải tính đến độ trễ, tính sẵn sàng và hành vi khi hệ thống điều phối không truy cập được.

## 11. Đo lường contention và ảnh hưởng đến hiệu năng

Không nên tối ưu khóa chỉ dựa trên cảm giác. Thu thập dữ liệu trong tải đại diện:

- **Lock wait time:** thời gian tác vụ chờ lấy khóa.
- **Lock hold time:** thời gian khóa được giữ.
- **Queue depth:** số tác vụ đang chờ tài nguyên.
- **Timeout và retry rate:** tần suất không lấy được tài nguyên hoặc phải thử lại.
- **Throughput:** số thao tác hoàn thành trong một đơn vị thời gian.
- **Latency percentiles:** độ trễ p50, p95 và p99 để thấy các request bị chậm kéo dài.
- **Conflict rate:** tỷ lệ cập nhật bị từ chối do version thay đổi hoặc transaction xung đột.

Nếu throughput giảm khi tăng số worker nhưng CPU vẫn thấp, có thể các worker đang chờ I/O hoặc khóa. Nếu lock hold time tăng, tìm thao tác chậm đang nằm trong critical section. Nếu wait time tăng trong khi hold time ổn định, số lượng tác vụ cạnh tranh có thể đã vượt khả năng phục vụ của tài nguyên.

Đo ở cả mức ứng dụng và tài nguyên lưu trữ. Một mutex có thời gian chờ thấp không chứng minh database không bị contention; ngược lại, database có thể khóa hàng trong lúc ứng dụng chờ connection pool.

## 12. Kiểm thử tính đúng đắn khi có truy cập đồng thời

Kiểm thử tuần tự không đủ để chứng minh một thao tác an toàn khi nhiều caller cùng chạy. Nên thiết kế kiểm thử tạo ra xung đột có chủ đích.

### 12.1. Kiểm thử invariant dưới tải đồng thời

Với tài khoản không cho phép số dư âm, tạo nhiều yêu cầu rút tiền đồng thời. Sau khi tất cả hoàn tất, xác minh:

- Số dư không âm.
- Tổng tiền rút thành công không vượt quá số dư ban đầu.
- Mỗi giao dịch thành công chỉ được ghi nhận một lần.
- Các request bị từ chối có lý do phù hợp.

Không chỉ kiểm tra rằng không có exception. Hãy kiểm tra trạng thái cuối và các bất biến nghiệp vụ.

### 12.2. Lặp lại với nhiều lịch thực thi

Race condition có thể khó tái hiện. Dùng barrier hoặc latch trong test để điều khiển các tác vụ cùng đọc dữ liệu trước khi tiếp tục ghi. Chạy lặp nhiều lần và tăng mức đồng thời để phát hiện lỗi phụ thuộc lịch thực thi.

Ví dụ pseudocode:

~~~ts
const barrier = new Barrier(2);

async function concurrentWithdraw(amount: number) {
  const balance = await repository.readBalance(accountId);
  await barrier.wait(); // Cả hai tác vụ đều đã đọc trước khi ghi.
  if (balance < amount) return "rejected";
  await repository.writeBalance(accountId, balance - amount);
  return "accepted";
}
~~~

Đoạn mã này cố ý tạo ra race để minh họa kiểm thử. Barrier đại diện cho công cụ đồng bộ hóa trong test; không nên dùng cách phối hợp này trong logic production.

### 12.3. Kiểm thử timeout, deadlock và phục hồi

Kiểm tra trường hợp khóa không được giải phóng đúng hạn, transaction bị hủy, worker dừng khi đang xử lý và lease hết hạn. Xác minh hệ thống có thể phục hồi mà không làm mất hoặc nhân đôi thao tác.

### 12.4. Kiểm thử ở đúng phạm vi

Unit test có thể kiểm tra logic phối hợp với mutex giả. Integration test cần kiểm tra transaction, isolation level, row lock và unique constraint của database thật hoặc môi trường tương thích. Kiểm thử hệ phân tán cần bao gồm nhiều instance, vì test trong một tiến trình không thể chứng minh distributed coordination hoạt động.

## 13. Kịch bản đánh giá: nhiều worker cập nhật cùng một quota

Giả sử một ứng dụng có 5 instance. Mỗi instance chạy nhiều worker và tất cả cùng gọi một API đối tác. Đối tác cho phép tối đa 1.000 request trong một cửa sổ thời gian. Mỗi instance đang dùng bộ đếm cục bộ và cho phép 1.000 request.

Thiết kế này có thể vượt quota vì mỗi instance không biết lưu lượng của các instance khác. Thêm mutex trong từng instance chỉ bảo vệ bộ đếm cục bộ; nó không tạo ra một giới hạn chung.

Để đánh giá thiết kế:

1. Xác định quota thuộc về toàn bộ ứng dụng hay từng credential/tenant.
2. Tìm tất cả nơi phát request và tất cả nơi đếm quota.
3. Xác định cửa sổ thời gian, cách reset và cách xử lý response 429 từ đối tác.
4. So sánh các phương án: quota coordinator dùng chung, token bucket phân tán, chia ngân sách cho từng instance hoặc giới hạn ở gateway.
5. Đánh giá hành vi khi coordinator mất kết nối: dừng gửi, dùng ngân sách dự phòng hay chấp nhận rủi ro có giới hạn.
6. Kiểm thử nhiều instance đồng thời và xác minh tổng request không vượt chính sách đã chọn.
7. Theo dõi quota còn lại, số lần bị giới hạn và thời gian chờ để điều chỉnh.

Một bộ đếm dùng chung giúp các instance phối hợp, nhưng nó cũng có thể trở thành điểm nghẽn hoặc điểm lỗi đơn. Cần chọn chính sách khi coordinator không sẵn sàng và đo ảnh hưởng đến độ trễ. Có thể dùng token bucket phân tán hoặc phân bổ ngân sách theo instance nếu mô hình lưu lượng cho phép.

## 14. Những sai lầm thường gặp

**Thêm mutex nhưng không bảo vệ toàn bộ bất biến.** Khóa chỉ thao tác ghi trong khi đọc và kiểm tra ở ngoài vẫn cho phép hai caller dùng cùng dữ liệu cũ. Xác định toàn bộ chuỗi thao tác cần nhất quán.

**Dùng mutex cục bộ cho dữ liệu nhiều instance.** Mỗi tiến trình có một khóa riêng. Cần cơ chế ở nơi tài nguyên được chia sẻ, hoặc thiết kế lại quyền sở hữu.

**Giữ khóa khi gọi mạng hoặc chờ I/O dài.** Điều này làm tăng thời gian chờ và có thể tạo lock convoy. Giới hạn critical section và tránh giữ khóa qua thao tác không cần thiết.

**Dùng khóa thô cho mọi tài nguyên.** Các thao tác độc lập bị tuần tự hóa. Đo contention rồi cân nhắc khóa mịn hoặc partitioning.

**Tạo nhiều khóa mà không có thứ tự.** Hai tác vụ có thể khóa tài nguyên theo thứ tự ngược nhau và gây deadlock. Đặt quy tắc thứ tự thống nhất.

**Retry vô hạn khi xung đột.** Retry không giới hạn có thể làm tải tăng thêm và gây starvation. Dùng giới hạn, backoff và chính sách xử lý xung đột rõ ràng.

**Coi distributed lock là bảo đảm tuyệt đối.** Lease có thể hết hạn trong khi worker cũ vẫn chạy. Cân nhắc fencing token và xác minh tài nguyên đích kiểm tra quyền sở hữu.

**Chỉ kiểm thử tuần tự.** Kiểm thử đơn lẻ không tạo ra lịch xen kẽ. Cần test đồng thời, test nhiều instance và xác minh invariant.

## 15. Quy trình lựa chọn cơ chế đồng bộ hóa

Khi nhiều thành phần cùng truy cập một tài nguyên, hãy tiến hành theo thứ tự:

1. **Xác định chủ sở hữu:** tài nguyên thuộc module, tiến trình, database hay dịch vụ nào?
2. **Xác định bất biến:** điều gì phải luôn đúng sau một hoặc nhiều thao tác?
3. **Xác định phạm vi truy cập:** các caller nằm trong một luồng, một tiến trình hay nhiều instance?
4. **Tìm giải pháp không chia sẻ mutable state:** xem xét immutable data, message passing, single writer hoặc partitioning.
5. **Chọn cơ chế phù hợp:** atomic operation, mutex, semaphore, read-write lock, transaction, optimistic concurrency hoặc distributed coordination.
6. **Định nghĩa vùng tới hạn:** bao gồm đầy đủ bước cần bảo vệ và loại bỏ công việc không liên quan khỏi thời gian giữ khóa.
7. **Xử lý lỗi đồng bộ hóa:** quy định timeout, thứ tự lấy khóa, retry, cancellation và phục hồi.
8. **Kiểm thử cạnh tranh:** tạo nhiều thao tác đồng thời và xác minh invariant, không chỉ xác minh request thành công.
9. **Đo hiệu năng:** theo dõi thời gian chờ, thời gian giữ khóa, throughput, latency và conflict rate.
10. **Đánh giá lại ranh giới:** bảo đảm một module có quyền sở hữu rõ ràng và caller không phải tự phối hợp chi tiết khóa nội bộ.

## 16. Checklist review

- Tài nguyên dùng chung và các bên truy cập đã được xác định chưa?
- Có race condition hoặc data race nào có thể làm sai bất biến không?
- Đã phân biệt lỗi đúng đắn với contention về hiệu năng chưa?
- Critical section có bảo vệ trọn vẹn thao tác cần nguyên tử không?
- Khóa có được giữ trong lúc gọi mạng hoặc chờ I/O không cần thiết không?
- Độ hạt khóa có phù hợp với mức độ độc lập giữa các tài nguyên không?
- Có quy tắc thứ tự lấy khóa để giảm deadlock không?
- Timeout, cancellation, retry và starvation được xử lý ra sao?
- Cơ chế đồng bộ hóa có hoạt động trên toàn bộ phạm vi triển khai không?
- Có thể giảm chia sẻ mutable state bằng immutable data, message passing hoặc single writer không?
- Kiểm thử có tạo truy cập đồng thời và xác minh bất biến cuối cùng không?
- Có số liệu về lock wait, hold time, queue depth và latency để đánh giá contention không?

Đồng bộ hóa và tranh chấp tài nguyên dùng chung cần được đánh giá cùng nhau. Cơ chế khóa phù hợp bảo vệ bất biến, còn thiết kế quyền sở hữu rõ ràng giúp giảm số thành phần phải phối hợp trực tiếp. Khi đo được contention, giới hạn critical section và kiểm thử các lịch thực thi đồng thời, nhóm có thể giữ tính đúng đắn mà vẫn duy trì khả năng mở rộng và bảo trì của hệ thống.
