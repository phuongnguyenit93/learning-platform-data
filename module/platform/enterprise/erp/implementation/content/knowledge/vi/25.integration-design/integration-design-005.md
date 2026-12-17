# Thời điểm đồng bộ, độ trễ cho phép và phụ thuộc thứ tự

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chọn đồng bộ đồng bộ tức thời, bất đồng bộ theo sự kiện hoặc xử lý theo lô dựa trên nhu cầu nghiệp vụ và thời gian phản hồi.
2. Phân biệt xác nhận kỹ thuật đã nhận thông điệp với kết quả nghiệp vụ đã được ERP đích ghi nhận.
3. Xác định độ trễ cho phép, thời gian chờ, ngưỡng cảnh báo và cách đo end-to-end theo từng loại giao dịch.
4. Nhận diện phụ thuộc thứ tự giữa dữ liệu chủ, đơn hàng, giao/nhận, hóa đơn và thanh toán.
5. Thiết kế retry, idempotency, correlation ID, version/sequence và cơ chế tra cứu khi mất phản hồi hoặc thông điệp đến sai thứ tự.
6. Xử lý an toàn các trường hợp gửi lại, kết quả không rõ, cập nhật đến muộn, hai người sửa đồng thời và tải cao.
7. Xây dựng test case và tiêu chí nghiệm thu cho thời điểm đồng bộ, độ trễ và tính đúng đắn của thứ tự xử lý.

Bài thuộc chương **Thiết kế tích hợp** của module **ERP_IMPLEMENTATION**. Khi triển khai ERP, các hệ thống bán hàng, mua hàng, kho, kế toán, ngân hàng, hóa đơn điện tử và nền tảng đối tác cần trao đổi dữ liệu theo đúng thời điểm. Một thông điệp đến quá muộn có thể làm người dùng nhìn thấy tồn kho hoặc công nợ cũ; một thông điệp đến sai thứ tự có thể tạo đơn trước khi có khách hàng/hàng hóa, ghi hóa đơn trước khi có căn cứ nhận hàng hoặc ghi đè một thay đổi mới bằng dữ liệu cũ. Thiết kế tích hợp phải trả lời ba câu hỏi cùng lúc: **khi nào gửi, chờ bao lâu và điều kiện nào phải hoàn tất trước khi xử lý tiếp**.

## 1. Ba quyết định cần tách biệt

### 1.1. Thời điểm đồng bộ

Thời điểm đồng bộ xác định khi nào dữ liệu được gửi hoặc lấy từ hệ thống nguồn:

- Ngay khi người dùng lưu hoặc xác nhận giao dịch.
- Khi giao dịch đạt một trạng thái cụ thể, chẳng hạn đã duyệt.
- Khi phát sinh sự kiện nghiệp vụ như nhận hàng, giao hàng hoặc ghi sổ.
- Theo lịch định kỳ, ví dụ mỗi 5 phút, mỗi giờ hoặc cuối ngày.
- Theo yêu cầu của người dùng hoặc tác vụ đối soát.

Không phải mọi thay đổi đều cần gửi ngay. Thay đổi địa chỉ liên hệ có thể được đồng bộ gần thời gian thực; dữ liệu tổng hợp báo cáo có thể cập nhật theo lịch. Ngược lại, trạng thái đơn đã được chấp nhận hoặc lệnh thanh toán cần quy tắc thời điểm và kiểm soát rõ hơn.

### 1.2. Độ trễ cho phép

Độ trễ là khoảng thời gian từ mốc bắt đầu đã định nghĩa đến mốc kết thúc đã định nghĩa. Cần ghi rõ đang đo:

- **Độ trễ gửi/nhận:** từ khi nguồn phát thông điệp đến khi đích hoặc middleware nhận được.
- **Độ trễ xử lý kỹ thuật:** từ khi nhận đến khi validate, transform và lưu được dữ liệu.
- **Độ trễ kết quả nghiệp vụ:** từ khi nguồn gửi yêu cầu đến khi có kết quả nghiệp vụ cuối cùng, ví dụ số đơn bán đã được tạo hoặc thông báo từ chối.
- **Độ trễ cập nhật/độ mới dữ liệu (freshness):** từ thời điểm dữ liệu nguồn thay đổi đến khi người dùng/hệ thống đích nhìn thấy phiên bản mới.
- **Độ trễ hàng đợi:** thời gian thông điệp chờ trước khi được worker xử lý.

Các phép đo này không thay thế nhau. Middleware báo đã nhận thông điệp sau 100 ms không có nghĩa ERP đã tạo đơn trong 100 ms.

### 1.3. Phụ thuộc thứ tự

Phụ thuộc thứ tự xác định sự kiện nào phải xảy ra trước sự kiện nào. Ví dụ:

- Khách hàng, hàng hóa, đơn vị tính và điều khoản phải sẵn sàng trước khi tạo đơn.
- Đơn bán phải tồn tại trước khi tạo delivery tham chiếu đơn đó.
- Receipt phải được ghi nhận trước khi match hóa đơn mua vào nếu hợp đồng nghiệp vụ yêu cầu nhận đủ hàng.
- Một thay đổi phiên bản mới phải được xử lý theo phiên bản gốc; bản tin cũ đến muộn không được làm lùi dữ liệu.

Đồng bộ nhanh không sửa được phụ thuộc sai. Nếu một giao dịch cần dữ liệu chủ nhưng được gửi trước khi dữ liệu chủ sẵn sàng, hệ thống vẫn có thể từ chối hoặc tạo tham chiếu mồ côi dù độ trễ mạng rất thấp.

## 2. Chọn mô hình đồng bộ

### 2.1. Đồng bộ đồng bộ tức thời (synchronous request-response)

Nguồn gửi yêu cầu và chờ đích trả kết quả trong cùng luồng tương tác.

**Phù hợp khi:**

- Người dùng cần biết ngay giao dịch được chấp nhận hay từ chối.
- Thao tác có thời gian xử lý tương đối ngắn và có thể đặt timeout thực tế.
- Hệ thống đích có API phản hồi rõ ràng và đủ khả năng chịu tải.
- Quy trình cần kết quả trước khi người dùng đi tiếp.

**Điểm cần kiểm soát:**

- Timeout của ứng dụng, gateway, middleware và ERP phải thống nhất.
- Timeout chỉ nói rằng bên gọi chưa nhận được phản hồi trong thời hạn; nó không chứng minh đích chưa ghi giao dịch.
- Phải có khóa idempotency hoặc cơ chế tra cứu trạng thái trước khi gửi lại.
- Không giữ kết nối người dùng quá lâu cho tác vụ kéo dài.

### 2.2. Bất đồng bộ theo sự kiện/thông điệp (asynchronous messaging)

Nguồn gửi thông điệp vào hàng đợi hoặc phát sự kiện; hệ thống đích xử lý độc lập và gửi kết quả sau.

**Phù hợp khi:**

- Hai hệ thống không cần cùng trực tuyến trong một thời điểm.
- Khối lượng tăng đột biến và cần hấp thụ bằng hàng đợi.
- Kết quả nghiệp vụ có thể đến sau, nhưng cần theo dõi trạng thái.
- Có nhiều bước xử lý hoặc phụ thuộc giữa các hệ thống.

**Điểm cần kiểm soát:**

- Biên nhận kỹ thuật và kết quả nghiệp vụ là hai thông điệp/trạng thái khác nhau.
- Cần correlation ID, message ID, business key, retry, dead-letter queue và đối soát.
- Hàng đợi phải có giới hạn tuổi, dung lượng và cơ chế cảnh báo backlog.
- Phải quản lý bản tin trùng, đến sai thứ tự và bản tin cũ.

### 2.3. Đồng bộ theo lô (batch/scheduled)

Dữ liệu được gom lại và xử lý theo lịch hoặc cửa sổ thời gian.

**Phù hợp khi:**

- Dữ liệu không cần cập nhật tức thời.
- Khối lượng lớn và có thể tối ưu theo batch.
- Cần kiểm soát kỳ chốt, tổng hợp hoặc đối soát.
- Nguồn/đích chỉ cho phép trao đổi theo cửa sổ.

**Điểm cần kiểm soát:**

- Cut-off, watermark và phạm vi từng batch.
- Bản ghi mới, cập nhật, hủy và tombstone.
- Xử lý lại một batch mà không tạo trùng.
- Báo cáo số bản ghi, tổng giá trị, lỗi và thời gian hoàn tất.

### 2.4. So sánh mô hình

| Tiêu chí | Đồng bộ tức thời | Bất đồng bộ | Theo lô |
|---|---|---|---|
| Kết quả cho người dùng | Có thể ngay trong yêu cầu | Trả sau qua callback, event hoặc màn hình trạng thái | Sau khi batch hoàn tất |
| Phụ thuộc trạng thái mạng | Cao trong lúc gọi | Có thể chịu gián đoạn nhờ queue bền vững | Phụ thuộc cửa sổ chạy |
| Hấp thụ tải đột biến | Hạn chế nếu không có bảo vệ | Tốt hơn nếu queue và consumer được thiết kế đúng | Tốt với tải theo đợt |
| Kiểm soát thứ tự | Theo luồng gọi, vẫn cần version/lock | Cần partition, sequence và xử lý out-of-order | Theo batch, watermark và dependency |
| Rủi ro timeout | Kết quả có thể không rõ | Kết quả chờ xử lý hoặc chờ xác nhận | Job có thể dở dang |
| Ví dụ | Kiểm tra điều kiện trước khi xác nhận đơn | Tạo đơn từ EDI và trả kết quả sau | Đồng bộ bảng giá hoặc tổng hợp báo cáo |

Một giải pháp có thể kết hợp nhiều mô hình. Ví dụ, API nhận yêu cầu đồng bộ và trả mã tiếp nhận nhanh, sau đó xử lý tạo đơn bất đồng bộ và gửi kết quả nghiệp vụ. Phải mô tả rõ phản hồi đầu tiên có ý nghĩa gì để người gọi không hiểu nhầm rằng đơn đã được tạo.

## 3. Phân biệt ACK kỹ thuật và kết quả nghiệp vụ

### 3.1. Các lớp xác nhận

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| **Transport/technical ACK** | Thông điệp hoặc tệp đã tới gateway/middleware/đích tiếp nhận | HTTP 202, ACK EDI cho biết tệp đã nhận |
| **Processing status** | Hệ thống đang validate, xếp hàng hoặc xử lý | RECEIVED, QUEUED, PROCESSING |
| **Business response** | Nghiệp vụ đã được chấp nhận, từ chối hoặc chấp nhận một phần | ORD có số SO, dòng được nhận và dòng bị từ chối |
| **Final outcome** | Trạng thái cuối cùng có thể đối chiếu với chứng từ đích | SO-8101 đã được tạo và truy vấn xác nhận |

Không dùng ACK kỹ thuật làm bằng chứng duy nhất để thông báo “đơn đã tạo”. Một tệp EDI được nhận có thể vẫn bị từ chối do thiếu mapping hàng hóa, sai khách hàng hoặc vi phạm điều kiện nghiệp vụ.

### 3.2. Hợp đồng phản hồi cần quy định

Mỗi giao diện cần định nghĩa:

- Mã tiếp nhận và message ID.
- Correlation ID để nối yêu cầu với phản hồi.
- Business key để xác định giao dịch cần tạo hoặc cập nhật.
- Trạng thái kỹ thuật và trạng thái nghiệp vụ.
- Mã đơn đích khi đã tạo.
- Kết quả theo đầu chứng từ hoặc từng dòng.
- Mã lỗi, mô tả, khả năng retry và hướng xử lý.
- Thời điểm nhận, bắt đầu xử lý, hoàn tất và phản hồi.
- Nơi tra cứu trạng thái nếu callback/response bị mất.

Với giao diện chấp nhận một phần, phản hồi phải chỉ rõ dòng nào được chấp nhận, dòng nào bị từ chối, số lượng/giá trị tương ứng và thao tác tiếp theo. Nếu hợp đồng yêu cầu nguyên đơn (all-or-nothing), hệ thống không được tạo một phần chứng từ khi còn dòng lỗi.

## 4. Đặt ngân sách độ trễ và thời gian chờ

### 4.1. Xác định mốc đo

Trước khi đặt SLA/SLO, vẽ đường đi của một giao dịch:

1. Người dùng hoặc hệ thống nguồn tạo yêu cầu.
2. Nguồn ghi nhận yêu cầu và phát thông điệp.
3. Middleware nhận, xác thực, transform và đưa vào hàng đợi.
4. ERP đích nhận và xử lý.
5. ERP ghi chứng từ hoặc trả lỗi nghiệp vụ.
6. Kết quả được lưu, gửi về nguồn và hiển thị cho người dùng.

Nếu chỉ đo thời gian ở bước 3, dự án không biết người dùng đã có kết quả cuối ở bước 6 hay chưa. Cần lưu timestamp ở các mốc, dùng cùng quy ước múi giờ và có correlation ID để tính end-to-end.

### 4.2. Chọn ngưỡng theo mức độ quan trọng

| Loại luồng | Độ mới/kết quả mong muốn | Cách thiết kế gợi ý |
|---|---|---|
| Kiểm tra giá hoặc hạn mức trước xác nhận | Người dùng cần kết quả trong phiên thao tác | API tức thời, timeout ngắn, thông báo rõ khi chưa xác định |
| Tạo đơn từ đối tác | Có thể chấp nhận xử lý sau vài giây, cần kết quả nghiệp vụ cuối | Queue/API tiếp nhận, idempotency và callback/tra cứu |
| Cập nhật master data | Cần đồng bộ gần thời gian thực hoặc theo SLA thống nhất | Event, version, mapping và theo dõi freshness |
| Báo cáo quản trị | Có thể trễ theo kỳ refresh | Batch/warehouse, hiển thị thời điểm dữ liệu |
| Đối soát cuối ngày | Hoàn tất trong cửa sổ chốt đã thống nhất | Batch có manifest, checkpoint và báo cáo lỗi |

Không đặt một SLA chung cho mọi giao diện. Luồng thanh toán, tạo đơn, cập nhật địa chỉ và báo cáo có mức ảnh hưởng khác nhau.

### 4.3. Percentile và độ trễ hàng đợi

Độ trễ trung bình có thể che khuất một nhóm giao dịch rất chậm. Nên theo dõi:

- **p50:** một nửa yêu cầu hoàn tất không quá thời gian này.
- **p95:** 95% yêu cầu hoàn tất không quá thời gian này.
- **p99:** 99% yêu cầu hoàn tất không quá thời gian này.
- **Max/oldest age:** yêu cầu lâu nhất hoặc tuổi của thông điệp cũ nhất trong queue.
- **Backlog drain time:** thời gian xử lý hết hàng đợi sau khi ngừng gửi.
- **Business completion rate:** tỷ lệ yêu cầu có kết quả nghiệp vụ cuối trong thời hạn.

Đo riêng technical ACK latency và business outcome latency. Tách số liệu thành công, từ chối nghiệp vụ, lỗi kỹ thuật và yêu cầu chưa rõ kết quả.

### 4.4. Timeout không phải kết quả thất bại

Khi bên gọi hết thời gian chờ, có ít nhất ba khả năng:

1. Đích chưa nhận hoặc chưa xử lý yêu cầu.
2. Đích đã xử lý nhưng phản hồi bị mất hoặc đến muộn.
3. Đích đang xử lý và chưa có kết quả cuối.

Vì vậy, trạng thái phù hợp có thể là **UNKNOWN/PENDING RECONCILIATION**. Trước khi gửi lại, phải tra cứu theo business key hoặc idempotency key tại nơi có thẩm quyền. Không tự kết luận “thất bại” chỉ từ timeout.

### 4.5. Chính sách retry

Một chính sách retry nên quy định:

- Chỉ retry lỗi tạm thời như timeout, 429 hoặc lỗi dịch vụ có thể phục hồi.
- Không retry vô hạn lỗi nghiệp vụ như mã hàng không tồn tại hoặc thiếu quyền.
- Dùng backoff tăng dần và jitter để tránh nhiều hệ thống retry cùng lúc.
- Có giới hạn số lần/thời gian retry.
- Lưu số lần thử, lỗi gần nhất và thời điểm thử tiếp theo.
- Đưa lỗi kéo dài vào dead-letter/exception queue để người có trách nhiệm xử lý.
- Trước khi retry lệnh tạo/cập nhật, tra cứu trạng thái đích hoặc dùng idempotency đã được hợp đồng hỗ trợ.

Không tạo message ID mới đồng nghĩa với một giao dịch nghiệp vụ mới. Message ID phân biệt lần truyền; business key/idempotency key xác định hành động nghiệp vụ cần được thực hiện một lần theo hợp đồng.

## 5. Thiết kế khóa, idempotency và đối soát

### 5.1. Phân biệt bốn mã

| Mã | Mục đích | Có thay đổi khi gửi lại? |
|---|---|---|
| **Business key** | Xác định một yêu cầu nghiệp vụ trong phạm vi nguồn/đối tác/pháp nhân/thao tác | Không, nếu vẫn là cùng hành động tạo |
| **Message ID** | Nhận diện một lần truyền thông điệp | Có thể khác ở mỗi lần gửi |
| **Correlation ID** | Nối các thông điệp, log và phản hồi của cùng một luồng xử lý | Giữ nhất quán trong luồng |
| **Payload fingerprint/hash** | So sánh nội dung đã chuẩn hóa để phát hiện cùng khóa nhưng dữ liệu khác | Giống khi nội dung chuẩn hóa giống nhau |

Không dùng riêng số PO, message ID hoặc tổng tiền làm khóa. Một số PO có thể xuất hiện ở nhiều đối tác; message ID mới có thể được tạo khi gửi lại; hai đơn khác nhau có thể có cùng tổng tiền.

### 5.2. Khóa nghiệp vụ có phạm vi

Một business key cần bao gồm các thành phần đủ để phân biệt chủ thể và thao tác, chẳng hạn:

- Hệ thống nguồn.
- Mã đối tác đã xác minh.
- Tổ chức bán/pháp nhân.
- Loại thao tác: tạo mới, sửa, hủy hoặc bổ sung.
- Số PO hoặc mã giao dịch nguồn.

Phạm vi khóa phải được thống nhất trong hợp đồng API/EDI. Không dùng tên hiển thị hoặc dữ liệu có thể thay đổi làm thành phần định danh nếu không có quy tắc ổn định.

### 5.3. So sánh payload sau chuẩn hóa

Khi cùng business key được gửi lại:

1. Chuẩn hóa số lượng và đơn vị tính về quy ước chung.
2. Chuẩn hóa thứ tự dòng theo khóa dòng ổn định.
3. Chuẩn hóa định dạng tiền tệ, số thập phân, ngày và giá trị mặc định theo hợp đồng.
4. Tạo fingerprint/hash của nội dung chuẩn hóa.
5. So sánh với nội dung đã xử lý trước đó.

Kết quả:

- **Cùng khóa, cùng nội dung:** trả lại kết quả/chứng từ đã có; không tạo thêm tác động.
- **Cùng khóa, khác nội dung:** trả xung đột hoặc yêu cầu quy trình sửa được phê duyệt; không âm thầm biến yêu cầu tạo thành yêu cầu cập nhật.
- **Khác khóa:** xử lý như giao dịch nghiệp vụ khác sau khi kiểm tra quyền và dữ liệu.

### 5.4. Idempotency phải tồn tại ở nơi ghi nhận

Chỉ khóa trong bộ nhớ của middleware không đủ. Middleware có thể khởi động lại, hết thời gian lưu khóa hoặc hai worker cùng xử lý. Điểm ghi nhận có thẩm quyền (thường là ERP đích hoặc một sổ idempotency bền vững được thiết kế đúng) phải bảo đảm hai lần gửi cùng khóa không tạo hai chứng từ.

Thiết kế nên có:

- Ràng buộc duy nhất hoặc transaction/locking theo business key.
- Lưu kết quả đã tạo và mã chứng từ đích.
- Cơ chế tra cứu sau khi timeout hoặc restart.
- Bảo vệ cạnh tranh khi hai yêu cầu cùng tới.
- Chính sách lưu khóa dài hơn cửa sổ retry và thời gian có thể gửi lại từ đối tác.
- Đối soát định kỳ giữa sổ idempotency và chứng từ thực tế.

Không tuyên bố “exactly once delivery” chỉ vì queue có bảo đảm giao thông điệp. Thực tế thường là giao ít nhất một lần, kết hợp idempotency ở nơi ghi nhận để đạt một tác động nghiệp vụ duy nhất.

## 6. Phụ thuộc thứ tự và xử lý bản tin đến sai thứ tự

### 6.1. Phụ thuộc dữ liệu và phụ thuộc nghiệp vụ

| Sự kiện cần xử lý | Điều kiện thường phải có trước | Cách xử lý khi thiếu |
|---|---|---|
| Tạo đơn bán | Đối tác/khách hàng, tổ chức bán, hàng hóa, đơn vị, điều khoản và mapping | Giữ chờ, từ chối có mã lỗi hoặc đưa vào exception theo hợp đồng |
| Sửa đơn bán | Đơn gốc tồn tại, quyền sửa và phiên bản hiện tại | Tra cứu đơn hoặc giữ chờ; không tạo đơn mới |
| Giao hàng | Đơn bán được xác nhận, tồn/giữ hàng và địa điểm hợp lệ | Không tạo delivery mồ côi |
| Lập hóa đơn bán | Sự kiện giao hàng hoặc điều kiện hợp đồng cho phép lập trước | Chờ sự kiện/điều kiện, hoặc xử lý luồng hóa đơn trước giao riêng |
| Nhận hàng | PO hoặc căn cứ nhận được phê duyệt, item và kho hợp lệ | Giữ nhận hàng chờ mapping hoặc xử lý ngoại lệ |
| Match hóa đơn mua | PO/receipt và quy tắc match phù hợp | Chờ receipt hoặc đưa vào quy trình ứng trước theo chính sách |
| Thanh toán | AP/AR hoặc khoản ứng trước hợp lệ, tài khoản và phê duyệt | Chặn lệnh thanh toán cho đến khi đủ điều kiện |

Đây là dependency phổ biến, không phải thứ tự cứng cho mọi doanh nghiệp. Hợp đồng có thể cho phép hóa đơn trước giao/nhận, ứng trước hoặc giao không qua PO. Những ngoại lệ đó cần luồng riêng, người phê duyệt và cách hạch toán rõ ràng.

### 6.2. Thứ tự trong một đối tượng

Với cùng một đơn:

- Sự kiện tạo đơn phải có trước sự kiện sửa đơn.
- Phiên bản 2 không được áp dụng trước khi xác minh đơn gốc và điều kiện sửa.
- Bản tin phiên bản 1 đến muộn không được ghi đè phiên bản 2.
- Một thông điệp bổ sung dòng phải tham chiếu đúng đơn và đúng loại thao tác.

Không nhất thiết tuần tự hóa mọi giao dịch của toàn doanh nghiệp. Có thể xử lý song song giữa các đối tác/đơn khác nhau, nhưng phải bảo đảm thứ tự hoặc khóa theo cùng một aggregate/business key.

### 6.3. Sequence, version và optimistic concurrency

Timestamp một mình không đủ để xác định thứ tự vì đồng hồ các hệ thống có thể lệch, sự kiện có thể được phát lại hoặc xử lý chậm. Nên dùng:

- Version/sequence tăng theo từng đối tượng.
- Expected version khi cập nhật.
- ETag/If-Match hoặc cơ chế optimistic concurrency tương đương nếu API hỗ trợ.
- Quy tắc phát hiện bản tin cũ (stale event).
- Buffer/hold khi thiếu phiên bản trước.
- Tra cứu trạng thái đích khi không rõ kết quả.

Nếu người dùng đọc phiên bản V1, người khác đã cập nhật thành V2, lệnh sửa dựa trên V1 phải bị từ chối xung đột. Người dùng cần tải bản mới và quyết định lại thay đổi; không tự áp thay đổi cũ lên phiên bản mới.

### 6.4. Out-of-order và event time

Phải phân biệt:

- **Event time:** thời điểm nghiệp vụ xảy ra ở nguồn.
- **Ingestion time:** thời điểm middleware nhận.
- **Processing time:** thời điểm worker xử lý.
- **Commit time:** thời điểm đích ghi nhận thành công.

Một event có event time cũ nhưng đến sau có thể là bản tin trễ hợp lệ. Dùng version/sequence và trạng thái đối tượng để quyết định, không chỉ so timestamp nhận. Bản tin cũ có thể được lưu để audit nhưng không được làm lùi trạng thái đã cập nhật.

## 7. Tình huống thực hành chính: PO-4711 gửi lại sau khi mất phản hồi

### 7.1. Bối cảnh và dữ kiện

Đây là môi trường mô phỏng, thời gian Việt Nam ngày **18/06/2026**. Đối tác A gửi đơn mua tới công ty bán VN01; ở phía SAP, kết quả là đơn bán. Hai dòng hàng:

| Dòng | Mã hàng | Số lượng | Đơn giá | Thành tiền |
|---|---|---:|---:|---:|
| 10 | M1 | 3 chiếc | 100.000 đồng | 300.000 đồng |
| 20 | M2 | 5 chiếc | 80.000 đồng | 400.000 đồng |
| **Tổng** |  | **8 chiếc** |  | **700.000 đồng** |

Giả định ca chính:

- Nguồn là EXT, đối tác A, tổ chức bán VN01, thao tác tạo và số PO-4711.
- Đối tác A mua cho khách A-01; đối tác B mua cho khách B-01.
- Chấp nhận nguyên đơn trong ca chính.
- So sánh nội dung sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng.
- Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh.
- Mã thông điệp phân biệt từng lần truyền; không dùng riêng PO, message ID hoặc tổng tiền làm khóa.

### 7.2. Diễn biến ca chính

| Giờ Việt Nam | Sự kiện | Kết quả cần ghi nhận |
|---|---|---|
| 09:00:00 | A gửi MSG-A1 cho PO-4711 | Ghi nhận business key và correlation ID COR-A |
| 09:00:02 | SAP lưu SO-8101 nhưng phản hồi bị mất | Đích đã có một đơn; bên gửi chưa biết kết quả |
| 09:00:10 | A gửi MSG-A2 cùng nội dung | Tra cứu business key tại đích, liên kết lại SO-8101 và trả đúng số đơn cho A |
| 09:00:12 | Phản hồi của A1 về muộn | Giữ một kết quả cuối và lịch sử hai lần truyền; không tạo đơn mới |
| 09:01:00 | B gửi MSG-B1 cũng dùng PO-4711 với cùng hai dòng | Tạo SO-8102 cho B vì business key khác đối tác; dùng COR-B |
| 09:02:00 | A gửi MSG-A3 cùng khóa tạo nhưng đổi M2 thành 6 chiếc | Trả xung đột; không tạo đơn mới và không sửa SO-8101 |

Sau A2, A có đúng một đơn SO-8101, đủ hai dòng, 8 chiếc và 700.000 đồng. Sau B1, có hai đơn độc lập SO-8101 và SO-8102, tổng 16 chiếc và 1.400.000 đồng. A3 không làm tăng số đơn hay thay đổi số lượng. Nếu xem riêng payload A3 như một nội dung mới, dòng M2 sẽ có 6 chiếc và tổng đơn 780.000 đồng; nhưng hợp đồng ca chính quy định cùng khóa tạo với nội dung khác phải trả xung đột, không tự coi đó là sửa đơn.

### 7.3. Điều gì phải được đo?

Trong timeline trên:

- A1 được gửi lúc 09:00:00; đích đã lưu SO-8101 lúc 09:00:02.
- A2 được gửi lại lúc 09:00:10, tức 10 giây sau A1.
- Phản hồi A1 đến lúc 09:00:12, tức 12 giây sau lần gửi đầu và 2 giây sau A2.

Các mốc này chứng minh có tình huống kết quả đã ghi ở đích nhưng phản hồi bị trễ. Chúng **không tự chứng minh** hệ thống đạt SLA 2 giây hoặc 3 giây, vì cần đo đầy đủ thời điểm nhận, xử lý, commit và trả kết quả cho từng yêu cầu. Không ghi nhận timeout của A1 thành lỗi tạo đơn nếu SO-8101 đã tồn tại.

### 7.4. Luồng xử lý đề xuất

1. Nhận yêu cầu, xác thực đối tác và tạo correlation ID.
2. Tạo business key theo EXT + đối tác + tổ chức bán VN01 + thao tác tạo + số PO.
3. Chuẩn hóa payload và tính fingerprint.
4. Tra cứu business key tại điểm ghi nhận có thẩm quyền.
5. Nếu chưa có, thực hiện tạo đơn trong transaction/khóa phù hợp và lưu liên kết key–SO.
6. Nếu đã có cùng fingerprint, trả lại SO đã tạo.
7. Nếu đã có nhưng fingerprint khác, trả xung đột và yêu cầu quy trình thay đổi có thẩm quyền.
8. Lưu message ID của từng lần gửi, correlation ID, kết quả và thời điểm.
9. Trả kết quả qua kênh đã xác minh của đúng đối tác.

Nếu không tra cứu được trạng thái đích, giữ yêu cầu ở trạng thái chưa rõ kết quả để đối chiếu. Không mặc định SAP chưa tạo đơn.

## 8. Các nhánh kiểm thử độc lập

Các nhánh dưới đây là những lần thử riêng. **Đặt lại trạng thái trước mỗi nhánh; không cộng số đơn, dòng hoặc giá trị của các nhánh vào ca PO-4711 chính.**

### 8.1. ACK kỹ thuật và phản hồi nghiệp vụ từng dòng

Tệp EDI-12 chứa PO-4712 với hai dòng như PO-4711: dòng 10 M1 là 3 chiếc × 100.000 đồng = 300.000 đồng; dòng 20 M2 là 5 chiếc × 80.000 đồng = 400.000 đồng.

Chỉ thực hiện nhánh chấp nhận một phần nếu giao diện thử hỗ trợ bổ sung dòng vào đơn đã có. Nếu hợp đồng của giao diện không hỗ trợ thao tác này, phải áp dụng chính sách nguyên đơn hoặc quy trình sửa/đặt lại đơn đã được phê duyệt.

| Giờ | Sự kiện | Kết quả mong đợi |
|---|---|---|
| 10:00 | ACK-12 xác nhận tệp đã tới | Chỉ là xác nhận tiếp nhận kỹ thuật |
| 10:02 | ORD-12 trả kết quả cho SO-8201 | Dòng 10 được nhận trị giá 300.000; dòng 20 bị từ chối do thiếu mapping M2 |
| 10:10 | Sửa mapping và gửi bù riêng dòng 20 | Bổ sung 400.000 đồng vào SO-8201 theo thao tác bổ sung |

Phát lại cùng mã bổ sung không tạo dòng thứ ba. Kết quả cuối là một đơn có hai dòng, tổng 700.000 đồng. Nếu hợp đồng yêu cầu nguyên đơn, lần đầu không được tạo chứng từ khi dòng 20 còn lỗi. Phản hồi nghiệp vụ phải có số đơn, kết quả từng dòng và mã lỗi; ACK-12 một mình không đủ để xác nhận đơn đã hoàn tất.

### 8.2. Tạm ngừng và kết quả chưa rõ

Sau khi mất phản hồi, thử truy vấn kết quả tại các mốc **5, 15 và 30 giây**. Nếu sau lần thứ ba vẫn chưa xác định được trạng thái:

- Đưa yêu cầu vào danh sách cần xác minh.
- Giao khóa nghiệp vụ, correlation ID, message ID và người phụ trách.
- Ngăn tác vụ nền và nhân viên cùng xử lý một yêu cầu.
- Tra cứu chứng từ tại SAP hoặc điểm ghi nhận có thẩm quyền.
- Thử xóa trạng thái tạm trong bộ mô phỏng để xác minh tra cứu đích vẫn hoạt động khi khóa trong bộ nhớ hết hạn.

Kết quả chưa rõ phải tiếp tục ở trạng thái pending/reconciliation; không tự tạo lại đơn hoặc thông báo thất bại khi chưa có bằng chứng.

### 8.3. Sự kiện đến sai thứ tự

Trong nhánh riêng, bản sửa hợp lệ phiên bản 2 đổi M2 thành 6 chiếc đến trước bản tạo phiên bản 1 có M2 là 5 chiếc. Phiên bản 2 phải được duyệt theo quy trình sửa đơn, độc lập với MSG-A3.

- Nếu chưa xác minh được đơn gốc, giữ phiên bản 2 chờ hoặc tra cứu trạng thái gốc theo hợp đồng.
- Khi đơn gốc đã tồn tại, áp dụng phiên bản 2 với expected version đúng.
- Thử dừng sau khi API mô phỏng đã cập nhật nhưng trước khi xác nhận thông điệp.
- Phát lại phiên bản 2 không được lặp tác động.
- Gửi phiên bản 1 đến muộn không được làm lùi dữ liệu hoặc ghi đè phiên bản 2.

Đây là kiểm thử version/order. Không cộng nó vào ca tạo PO-4711 và không dùng MSG-A3 làm bằng chứng rằng sửa đơn đã được phê duyệt.

### 8.4. Hai người sửa cùng một đơn

Trong một nhánh khác, dùng bản sao SO-8101 của A sau MSG-A2; không trộn với yêu cầu tạo MSG-A3. SUA-1 và SUA-2 có quyền sửa; XEM chỉ có quyền đọc. Giả định API hỗ trợ ETag/If-Match:

| Lúc | Thao tác | Trạng thái đích |
|---|---|---|
| 11:00 | Hai người cùng đọc V1 | 3 M1, 5 M2, tổng 700.000 đồng |
| 11:01 | SUA-1 ghi 6 M2 với V1; mạng mất phản hồi sau khi lưu | Đích đã là V2: 3 M1, 6 M2, tổng 780.000 đồng |
| 11:02 | SUA-2 gửi 4 M2 với V1 | Từ chối do phiên bản cũ; giữ V2 và 780.000 đồng |
| 11:03 | SUA-1 tra cứu; SUA-2 tải bản mới và bỏ thay đổi dựa trên V1 | Một đơn, một lần sửa thành công |
| 11:04 | XEM thử sửa bằng V2 | Từ chối do thiếu quyền; dữ liệu giữ nguyên |

Đối chiếu lịch sử theo người sửa, khóa đơn và version trước/sau. Không tự gửi lại thay đổi của SUA-2 bằng version mới. Phân biệt lỗi quyền, xung đột phiên bản và phản hồi bị mất.

Trong bài kiểm thử RAP, chụp trạng thái đối tượng trước và sau mỗi yêu cầu để chứng minh yêu cầu bị từ chối không làm thay đổi dữ liệu và yêu cầu mất phản hồi đã được ghi nhận ở đích hay chưa.

### 8.5. Kiểm thử tải và khả năng phục hồi backlog

Trong nhánh tải độc lập:

- Phát **1.000 yêu cầu tạo có business key khác nhau**.
- Sau đó gửi lặp **100 yêu cầu** trong số đó bằng message ID mới nhưng cùng business key.
- Mỗi đơn có hai dòng mẫu như PO-4711.

Kết quả mong đợi:

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng lượt gửi | 1.100 |
| Số đơn nghiệp vụ duy nhất | 1.000 |
| Số dòng trong các đơn | 2.000 |
| Giá trị mỗi đơn | 700.000 đồng |
| Tổng giá trị | **700.000.000 đồng** |

Mục tiêu mô phỏng: phân vị 95 từ lúc nhận đến kết quả nghiệp vụ không quá **3 giây ở 20 lượt/giây**; backlog hết trong **120 giây sau khi dừng gửi**. Báo riêng lỗi và yêu cầu chưa rõ kết quả. Đây là mục tiêu kiểm thử, không phải kết quả đã đo; chỉ kết luận đạt khi có số đo và log thực tế.

### 8.6. Hóa đơn mua vào đến trước phiếu nhận

Đây là luồng mua hàng độc lập, không liên kết với SO-8101:

- Nhà cung cấp C gửi INV-C trước phiếu nhận GR-C của PO-C.
- Theo quy tắc bài tập, chờ nhận đủ **4 chiếc × 50.000 đồng = 200.000 đồng** rồi mới xét ghi nhận.
- Khi GR-C đến, kiểm tra lại PO, số lượng, giá và tham chiếu.
- Gửi lặp INV-C chỉ tạo một khoản phải trả **200.000 đồng**.

Nhánh này kiểm tra phụ thuộc receipt–invoice và idempotency của AP. Đây là giả định riêng của bài tập; doanh nghiệp có thể có quy trình ứng trước hoặc hóa đơn trước nhận khác, nhưng phải thiết kế luồng kế toán riêng và được Finance phê duyệt.

## 9. Thiết kế giám sát và vận hành

### 9.1. Chỉ số theo dõi

Mỗi giao diện nên có dashboard hoặc log truy vấn được với:

- Số thông điệp nhận, xử lý, thành công, từ chối và chưa rõ kết quả.
- Technical ACK latency và business outcome latency.
- p50, p95, p99 và thời gian lâu nhất.
- Tuổi thông điệp cũ nhất và kích thước backlog.
- Tỷ lệ retry, số lần retry trung bình và lỗi theo mã.
- Số bản tin trùng được loại bỏ đúng.
- Số xung đột cùng business key nhưng payload khác.
- Số bản tin đến sai thứ tự hoặc bị giữ chờ dependency.
- Tỷ lệ callback/response đến muộn hoặc không đến.
- Thời gian drain backlog sau khi ngừng phát sinh.

Không chỉ báo “tỷ lệ API thành công”. Một API có thể trả 202 cho mọi yêu cầu nhưng nhiều giao dịch vẫn nằm ở trạng thái chưa có kết quả nghiệp vụ.

### 9.2. Cảnh báo và escalation

Thiết lập ngưỡng cảnh báo theo hợp đồng:

- Queue age vượt SLA.
- Business outcome chưa có sau thời gian chờ.
- Retry vượt giới hạn hoặc dead-letter queue tăng.
- Tỷ lệ lỗi mapping/validation tăng đột biến.
- Cùng business key xuất hiện nhiều fingerprint khác nhau.
- Phản hồi không khớp đối tác hoặc không tìm được chứng từ đích.
- Sự kiện phiên bản cũ đến sau phiên bản mới.

Khi cảnh báo xảy ra, runbook cần chỉ rõ người trực, owner nghiệp vụ, cách tra cứu trạng thái đích, quyền replay và tiêu chí escalation. Nhân viên không tự replay lệnh tạo khi chưa xác minh trạng thái.

### 9.3. Nhật ký có thể đối soát

Một bản ghi theo dõi nên có:

- Source system, partner ID đã xác minh và business key.
- Message ID, correlation ID, payload fingerprint.
- Thời điểm nguồn phát, middleware nhận, đích commit và kết quả gửi về.
- Trạng thái kỹ thuật/nghiệp vụ, số chứng từ đích và kết quả từng dòng.
- Số lần thử, lỗi gần nhất, người xử lý và quyết định.

Không ghi dữ liệu nhạy cảm đầy đủ vào log. Lưu tham chiếu an toàn đến payload hoặc bản lưu có kiểm soát quyền; bảo đảm nhật ký đủ để đối chiếu mà không làm lộ dữ liệu.

### 9.4. Bàn giao vận hành

Nhóm phát triển bàn giao hợp đồng API, version và kiểm thử trạng thái ứng dụng. Nhóm tích hợp bàn giao mapping, lịch sử gửi lại và bảng liên kết khóa tới chứng từ. Nhóm vận hành bàn giao cảnh báo, quyết định xử lý lại, người phê duyệt và xác nhận sau khôi phục. Các nhóm cần dùng cùng correlation ID và quy ước trạng thái để không tạo nhiều cách xử lý cho một giao dịch.

## 10. Bộ kiểm thử và tiêu chí nghiệm thu

### 10.1. Bộ test tổng hợp

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **SYNC-01** | Gửi yêu cầu và nhận technical ACK | ACK chỉ xác nhận tiếp nhận, không báo đơn đã tạo |
| **SYNC-02** | Đích commit nhưng response bị mất | Trạng thái là unknown; tra cứu đích trước khi retry |
| **SYNC-03** | Gửi lại cùng business key và payload | Trả lại chứng từ cũ; không tạo tác động thứ hai |
| **SYNC-04** | Cùng PO nhưng khác partner | Business key khác; tạo giao dịch riêng theo quyền |
| **SYNC-05** | Cùng business key nhưng payload thay đổi | Trả conflict; không biến lệnh tạo thành lệnh sửa |
| **SYNC-06** | Response cũ đến sau response mới | Không tạo kết quả nghiệp vụ thứ hai; giữ audit của cả hai lần gửi |
| **SYNC-07** | ACK EDI đến trước ORD | Chỉ đánh dấu đã nhận tệp; chờ kết quả nghiệp vụ |
| **SYNC-08** | Một dòng được nhận, một dòng bị từ chối | Trả rõ trạng thái và giá trị từng dòng hoặc rollback toàn bộ theo hợp đồng |
| **SYNC-09** | Version 2 đến trước version 1 | Giữ chờ/tra cứu; không áp sai thứ tự |
| **SYNC-10** | Version 1 đến muộn sau khi version 2 đã commit | Không làm lùi dữ liệu |
| **SYNC-11** | Hai người sửa cùng expected version | Một cập nhật thành công; cập nhật còn lại nhận conflict |
| **SYNC-12** | Người chỉ có quyền đọc gửi lệnh sửa | Từ chối quyền, không đổi dữ liệu |
| **SYNC-13** | Queue vượt SLA | Cảnh báo theo tuổi queue và business outcome |
| **SYNC-14** | 1.000 key mới và 100 lần gửi lặp | 1.000 đơn, 2.000 dòng; đo latency và backlog |
| **SYNC-15** | Invoice đến trước GR trong nhánh PO-C | Chờ đủ receipt theo quy tắc bài tập; chỉ một AP item |
| **SYNC-16** | Middleware restart hoặc mất khóa tạm | Tra cứu đích vẫn ngăn tạo trùng |
| **SYNC-17** | Đối tác không xác minh được đường trả kết quả | Không gửi dữ liệu đơn sang địa chỉ không được xác minh |
| **SYNC-18** | Dịch vụ đích không khả dụng kéo dài | Retry có giới hạn, chuyển exception và không tạo vô hạn |

### 10.2. Tiêu chí nghiệm thu

Một giao diện có thể được chấp nhận khi:

- Business key, message ID, correlation ID và payload fingerprint được định nghĩa và kiểm tra.
- ACK kỹ thuật và kết quả nghiệp vụ được phân biệt trong API/EDI và giao diện người dùng.
- Timeout không bị diễn giải thành thất bại nếu trạng thái đích chưa được xác minh.
- Gửi lại cùng key và cùng payload không tạo thêm chứng từ/dòng/tác động tài chính.
- Cùng key nhưng payload khác trả xung đột hoặc đi qua quy trình sửa đã duyệt.
- Đối tác khác nhau được cô lập theo phạm vi khóa và đường trả kết quả.
- Phụ thuộc master data, chứng từ gốc và version được thực thi đúng.
- Bản tin cũ đến muộn không ghi đè trạng thái mới.
- Latency, p95/p99, queue age, throughput và backlog drain được đo bằng log.
- Các lỗi, yêu cầu chưa rõ, retry và dead-letter có owner và quy trình xử lý.
- Bằng chứng có thể truy từ yêu cầu nguồn đến chứng từ đích và kết quả phản hồi.

Với bài kiểm thử tải, phải nộp số đo thực tế. Mục tiêu p95 không quá 3 giây ở 20 lượt/giây và backlog drain trong 120 giây là tiêu chí mô phỏng đã giao; không được ghi PASS nếu chưa chạy và chưa có số liệu.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Coi ACK kỹ thuật là kết quả nghiệp vụ | Người gửi tưởng đơn đã tạo dù ERP có thể từ chối | Tách ACK, processing status và business response |
| Coi timeout là thất bại | Retry tạo đơn trùng sau khi đích đã commit | Tra cứu business key/idempotency tại đích |
| Dùng message ID làm khóa nghiệp vụ | Mỗi lần gửi lại trở thành đơn mới | Tách business key và message ID |
| Dùng riêng số PO làm khóa | Hai đối tác khác nhau bị gộp đơn | Bao gồm source, partner, sales org và operation |
| Dùng tổng tiền làm fingerprint | Hai nội dung khác nhau có thể cùng tổng | Chuẩn hóa và so sánh đầy đủ dòng, số lượng, đơn vị và thứ tự |
| Chỉ khóa trong bộ nhớ iFlow | Restart/hết TTL làm mất khả năng chống trùng | Idempotency bền vững tại điểm ghi nhận có thẩm quyền |
| Không kiểm tra version | Bản tin cũ ghi đè bản tin mới | Expected version, sequence và stale-event handling |
| Retry vô hạn | Backlog tăng và hệ thống đích bị quá tải | Backoff, giới hạn retry, DLQ và escalation |
| Đo ACK thay cho business outcome | SLA báo đẹp nhưng người dùng chưa có kết quả | Đo end-to-end tới trạng thái nghiệp vụ cuối |
| Không phân biệt partial và all-or-nothing | Đích tạo đơn dở dang ngoài hợp đồng | Định nghĩa atomicity và phản hồi từng dòng |
| Để tác vụ nền và người dùng cùng replay | Một giao dịch được xử lý hai lần | Một owner/lease cho exception và idempotency ở đích |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Phân tích ca chính PO-4711

Đối tác A gửi PO-4711 từ EXT tới VN01. Dòng 10 là M1, 3 chiếc × 100.000 đồng; dòng 20 là M2, 5 chiếc × 80.000 đồng. A dùng khách A-01. A gửi MSG-A1 lúc 09:00:00; SAP đã lưu SO-8101 lúc 09:00:02 nhưng phản hồi mất. A gửi lại MSG-A2 lúc 09:00:10 với cùng nội dung; phản hồi A1 đến muộn lúc 09:00:12. Đối tác B dùng cùng số PO và hai dòng nhưng mua cho B-01. Sau đó A gửi MSG-A3 cùng khóa tạo nhưng đổi M2 thành 6 chiếc.

**Yêu cầu:** Xác định business key, vai trò message ID/correlation ID, số đơn và số dòng sau từng sự kiện; giải thích cách xử lý A3.

**Tự đối chiếu:** Business key gồm EXT, đối tác, tổ chức bán VN01, thao tác tạo và số PO. MSG-A1/A2/A3 và MSG-B1 nhận diện từng lần truyền; COR-A và COR-B nối các luồng. A2 phải liên kết lại SO-8101, không tạo đơn thứ hai. B có business key khác vì partner khác nên tạo SO-8102. A3 cùng khóa nhưng payload khác nên trả conflict, không sửa SO-8101. Sau A2: một đơn A, hai dòng, 8 chiếc, 700.000 đồng. Sau B1: hai đơn, 16 chiếc, 1.400.000 đồng. A3 không làm tăng số đơn hoặc số lượng.

### Bài 2 — Phân biệt ACK và kết quả nghiệp vụ

Tệp EDI-12 cho PO-4712 có dòng 10 trị giá 300.000 đồng và dòng 20 trị giá 400.000 đồng. ACK-12 lúc 10:00 xác nhận tệp đã tới. ORD-12 lúc 10:02 trả SO-8201, nhận dòng 10 và từ chối dòng 20 do thiếu mapping M2. Sau khi sửa mapping lúc 10:10, nhóm gửi bù dòng 20.

**Yêu cầu:** Vì sao ACK-12 chưa đủ để kết luận đơn hoàn tất? Cần có gì trong ORD-12 và cách xử lý gửi bù?

**Tự đối chiếu:** ACK chỉ chứng minh tệp tới nơi nhận. ORD-12 phải nêu SO-8201, dòng 10 được nhận 300.000 đồng, dòng 20 bị từ chối và mã lỗi. Gửi bù riêng dòng 20 trị giá 400.000 đồng bằng thao tác bổ sung tham chiếu SO-8201; phát lại cùng mã bổ sung không tạo dòng thứ ba. Nếu hợp đồng nguyên đơn, lần đầu không tạo chứng từ.

### Bài 3 — Xử lý kết quả chưa rõ

Sau khi mất phản hồi, nhóm thử truy vấn ở giây thứ 5, 15 và 30 nhưng vẫn không xác định được trạng thái. Bộ nhớ khóa tạm trong middleware có thể hết hạn.

**Yêu cầu:** Trạng thái nên là gì? Ai xử lý tiếp và cần kiểm tra ở đâu?

**Tự đối chiếu:** Giữ trạng thái pending/unknown cần đối soát; đưa vào danh sách có business key, correlation ID, message ID và owner. Tra cứu tại SAP/đích có thẩm quyền, không tạo lại chỉ vì khóa tạm hết hạn. Không để tác vụ nền và nhân viên đồng thời replay. Kết luận dựa trên chứng từ đích và lịch sử gửi.

### Bài 4 — Sự kiện sửa đến sai thứ tự

Trong nhánh độc lập, bản sửa phiên bản 2 với M2 là 6 chiếc đến trước bản tạo phiên bản 1 với M2 là 5 chiếc. Phiên bản 2 đã được phê duyệt.

**Yêu cầu:** Thiết kế cách xử lý để không mất thay đổi hoặc làm lùi dữ liệu khi phiên bản 1 đến muộn.

**Tự đối chiếu:** Tra cứu đơn gốc hoặc giữ version 2 chờ theo hợp đồng. Khi gốc tồn tại, áp dụng update với expected version; lưu version 2 và kết quả. Nếu API đã cập nhật nhưng phản hồi mất, retry version 2 phải idempotent. Version 1 đến muộn được nhận diện là stale và không ghi đè version 2.

### Bài 5 — Đo tải và độ trễ

Nhánh tải có 1.000 business key tạo mới, sau đó gửi lặp 100 yêu cầu trong số đó bằng message ID mới. Mỗi đơn có hai dòng, tổng 700.000 đồng. Mục tiêu p95 không quá 3 giây ở 20 lượt/giây và backlog hết trong 120 giây sau khi dừng gửi.

**Yêu cầu:** Tính số lượt gửi, số đơn, số dòng và tổng giá trị. Nêu các số đo phải nộp để kết luận đạt.

**Tự đối chiếu:** 1.100 lượt gửi; 1.000 đơn duy nhất; 2.000 dòng; tổng giá trị 1.000 × 700.000 = **700.000.000 đồng**. Cần nộp latency từ nhận đến kết quả nghiệp vụ, p50/p95/p99, throughput thực, backlog age/drain time, lỗi, retry, yêu cầu unknown và bằng chứng không tạo trùng. Chỉ kết luận đạt khi p95 thực đo ≤ 3 giây ở 20 lượt/giây và backlog drain ≤ 120 giây.

## Ghi nhớ

Thiết kế tích hợp phải quy định rõ **thời điểm phát, mốc đo độ trễ, ý nghĩa từng ACK và thứ tự phụ thuộc**. Đồng bộ tức thời, bất đồng bộ và batch phục vụ những nhu cầu khác nhau; không có một SLA phù hợp cho mọi luồng. Timeout có thể xảy ra sau khi đích đã commit, vì vậy phải tra cứu trạng thái trước khi retry. Business key xác định hành động nghiệp vụ; message ID phân biệt lần truyền; correlation ID nối luồng; fingerprint phát hiện payload thay đổi. Phụ thuộc thứ tự cần được bảo vệ bằng version/sequence, expected version và xử lý bản tin cũ. **Chỉ nghiệm thu khi có bằng chứng về kết quả nghiệp vụ cuối, độ trễ thực đo, không trùng tác động và khả năng phục hồi khi thông điệp đến trễ hoặc sai thứ tự.**
