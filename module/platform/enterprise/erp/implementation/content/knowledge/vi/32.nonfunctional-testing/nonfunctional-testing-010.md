# Nghiệm thu đợt tải tăng bằng độ trễ phân vị 95, số đơn còn chờ và thời gian xử lý hết hàng đợi

## 1. Mục tiêu và bối cảnh kiểm thử phi chức năng

Một quy trình ERP có thể chạy đúng với vài giao dịch trong SIT/UAT nhưng vẫn thất bại khi nhiều yêu cầu đến liên tục, phản hồi bị trễ hoặc thông điệp được gửi lại. Khi tải tăng, hệ thống có thể nhận yêu cầu nhanh nhưng xử lý nghiệp vụ chậm, hàng đợi tăng dần, kết nối cơ sở dữ liệu cạn, khóa dữ liệu kéo dài hoặc kết quả được ghi ở ERP nhưng không trả về cho hệ thống gửi.

Kiểm thử tải phải chứng minh hệ thống vừa đáp ứng thời gian xử lý, vừa hoàn tất đúng công việc và không để lại yêu cầu không rõ kết quả. Với tích hợp đơn hàng vào ERP, ba phép đo quan trọng là:

- **Độ trễ phân vị 95 (p95 latency):** thời gian từ khi hệ thống nhận yêu cầu đến khi có kết quả nghiệp vụ cuối cùng.
- **Số đơn còn chờ (pending orders):** số yêu cầu tạo đơn hợp lệ chưa có kết quả nghiệp vụ cuối cùng hoặc chưa xác định được đơn đích tương ứng.
- **Thời gian xử lý hết hàng đợi (queue drain time):** thời gian từ khi dừng phát tải đến khi toàn bộ công việc còn tồn được xử lý xong và hàng đợi trở về 0.

Ba phép đo này bổ sung cho nhau. p95 thấp không chứng minh mọi yêu cầu đều hoàn tất; một số ít yêu cầu có thể treo lâu mà không làm p95 vượt ngưỡng. Hàng đợi về 0 cũng chưa chứng minh đơn được tạo đúng nếu hệ thống đã loại bỏ thông điệp hoặc trả sai mã đơn. Vì vậy, kiểm thử phải đo độ trễ, theo dõi backlog và đối soát kết quả nghiệp vụ.

Bài học thuộc chương **Kiểm thử phi chức năng** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Do đó, kiểm thử tải không chỉ đo API hoặc middleware mà phải theo dõi đến chứng từ ERP, trạng thái nghiệp vụ, dữ liệu và khả năng vận hành sau khi tải dừng.

Sau bài học, người học có thể:
- Thiết kế workload có tải chuẩn, yêu cầu duy nhất và yêu cầu gửi lặp.
- Đo p95 từ lúc nhận yêu cầu đến kết quả nghiệp vụ, không nhầm với ACK kỹ thuật.
- Định nghĩa và theo dõi số yêu cầu/đơn còn chờ.
- Đo thời gian xả hàng đợi sau khi dừng phát tải.
- Đối soát số lượt gửi, khóa nghiệp vụ, đơn hàng, dòng hàng và tổng giá trị.
- Phát hiện duplicate, unknown outcome, mất thông điệp và xử lý sai thứ tự.
- Phân tích bottleneck ở ứng dụng, ERP, database và integration layer.
- Lập báo cáo nghiệm thu tải với bằng chứng và giới hạn đo rõ ràng.

**Phạm vi:** ngưỡng và số liệu của tình huống PO-4711 là dữ liệu mô phỏng. Mục tiêu tải trong bài là p95 không quá 3 giây ở 20 lượt gửi/giây và hàng đợi hết tồn trong 120 giây sau khi dừng gửi. Không được tuyên bố đạt nếu chưa thực sự đo trong môi trường kiểm thử.

## 2. Phân biệt load, stress, spike, endurance và capacity test

| Loại kiểm thử | Mục đích | Ví dụ |
|---|---|---|
| Load test | Đánh giá hệ thống ở tải dự kiến | 20 yêu cầu/giây trong workload đã định |
| Stress test | Tăng tải vượt mức dự kiến để tìm giới hạn và cách suy giảm | Tăng dần đến khi latency/error tăng mạnh |
| Spike test | Kiểm tra phản ứng với thay đổi tải đột ngột | Từ 5 lên 40 yêu cầu/giây trong thời gian ngắn |
| Endurance/soak test | Kiểm tra ổn định trong thời gian dài | Giữ tải ổn định nhiều giờ để tìm memory leak/queue growth |
| Capacity test | Xác định năng lực tối đa theo SLO | Tìm throughput cao nhất vẫn giữ p95 và error budget |
| Recovery test | Kiểm tra phục hồi sau gián đoạn | Dừng worker, mất kết nối hoặc khởi động lại consumer |

Tình huống PO-4711 là một bài load test với mục tiêu tải cụ thể và phần quan sát xả hàng đợi sau khi ngừng gửi. Các nhánh stress, spike, endurance và recovery có thể bổ sung trong kế hoạch phi chức năng, nhưng không được gộp kết quả của chúng vào lần nghiệm thu workload chính.

## 3. Ba chỉ số nghiệm thu và ý nghĩa

### 3.1. p95 latency

p95 là giá trị mà ít nhất 95% số lần đo có độ trễ bằng hoặc thấp hơn giá trị đó, theo phương pháp tính percentile đã thống nhất. Nếu p95 là 2,8 giây thì phần lớn yêu cầu hoàn tất trong 2,8 giây; vẫn có thể có một nhóm nhỏ chậm hơn.

p95 giúp đánh giá trải nghiệm và hiệu năng ở phần lớn tải. Nó ít bị một vài outlier chi phối hơn giá trị lớn nhất, nhưng vẫn cần xem p99, max và số yêu cầu chưa có kết quả để tránh bỏ sót tail latency.

### 3.2. Pending orders

Pending order là yêu cầu tạo đơn đã được tiếp nhận nhưng chưa có kết quả nghiệp vụ cuối cùng được xác nhận. Cần phân biệt:
- Yêu cầu đang chờ xử lý trong queue.
- Yêu cầu đã được SAP ghi đơn nhưng phản hồi chưa quay lại bên gửi.
- Yêu cầu trùng đang chờ tra cứu đơn gốc.
- Yêu cầu bị lỗi cuối cùng và đã có response reject.
- Yêu cầu không rõ trạng thái (unknown).

Không được coi mọi yêu cầu chưa có response là chưa tạo đơn. Có thể chứng từ đã được ghi thành công ở ERP nhưng phản hồi bị mất.

### 3.3. Queue drain time

Queue drain time là thời gian từ mốc dừng phát tải đến khi mọi công việc được tiếp nhận trước đó đạt trạng thái cuối theo hợp đồng và hàng đợi công việc trở về 0.

Cần phân biệt queue message count với pending business order count. Một message duplicate có thể còn trong queue để tra cứu nhưng không tạo đơn mới. Ngược lại, queue transport có thể rỗng trong khi vẫn còn yêu cầu unknown chưa được đối chiếu. Vì vậy, phải theo dõi cả trạng thái queue và kết quả nghiệp vụ.

### 3.4. Không dùng một chỉ số thay thế hai chỉ số còn lại

| Kết quả quan sát | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| p95 đạt | Phần lớn yêu cầu có kết quả nhanh | Không chứng minh mọi yêu cầu hoàn tất |
| Queue = 0 | Không còn message trong queue được đo | Không chứng minh không mất message hoặc không còn unknown |
| Pending orders = 0 | Không còn yêu cầu tạo đơn đang chờ theo định nghĩa | Không chứng minh dữ liệu đơn đúng |
| Đủ số đơn | Số chứng từ đạt kỳ vọng | Không chứng minh không có duplicate hoặc sai dòng |
| Drain dưới 120 giây | Backlog được xử lý trong cửa sổ | Không chứng minh p95 trong lúc tải đạt |

## 4. Định nghĩa SLI, SLO và điều kiện pass

### 4.1. Service Level Indicator (SLI)

SLI là phép đo thực tế:
- Business-result latency.
- Request throughput.
- Count pending request/order.
- Queue depth.
- Queue drain time.
- Success, rejection, timeout và unknown count.
- Duplicate suppression count.
- Order/line/value reconciliation.

### 4.2. Service Level Objective (SLO)

Với nhánh tải PO-4711:
- Offered load: **20 lượt gửi/giây**.
- Tổng số lượt gửi: **1.100**.
- Số khóa tạo đơn nghiệp vụ duy nhất: **1.000**.
- p95 từ lúc nhận yêu cầu đến kết quả nghiệp vụ: **không quá 3 giây**.
- Queue drain time: **không quá 120 giây sau khi dừng gửi**.
- Kết quả nghiệp vụ cuối: **1.000 đơn**, **2.000 dòng**, tổng giá trị **700.000.000 đồng**.
- 100 lượt gửi lặp không được tạo thêm đơn hoặc dòng.
- Lỗi và yêu cầu chưa rõ kết quả phải được báo cáo riêng.

### 4.3. Điều kiện pass phải đồng thời đạt

Không kết luận pass chỉ vì p95 <= 3 giây. Cần đồng thời:
1. Đạt tải đầu vào đã định.
2. p95 đạt theo cách tính và điểm đo đã công bố.
3. Queue drain trong 120 giây.
4. Pending business requests trở về 0 hoặc có disposition hợp lệ theo hợp đồng; với workload hợp lệ này, không được để request unknown.
5. Đúng 1.000 business orders và 2.000 lines.
6. Tổng giá trị đúng 700 triệu đồng.
7. Không có đơn/dòng phát sinh do retry trùng.
8. Tất cả lỗi, reject và unknown có số lượng, nguyên nhân và bằng chứng.
9. Không có dữ liệu bị mất hoặc sai chủ sở hữu/đối tác.
10. Hệ thống ổn định sau khi backlog đã được xử lý.

Nếu chưa có số đo, kết quả phải ghi **Not Run/Not Measured**, không ghi Pass.

## 5. Workload PO-4711: dữ liệu chuẩn và khóa nghiệp vụ

### 5.1. Hợp đồng giả lập

Môi trường mô phỏng, giờ Việt Nam, ngày **18/06/2026**. Đối tác A gửi đơn mua tới công ty bán VN01. Ở phía SAP, kết quả là đơn bán (Sales Order).

Một yêu cầu gồm:
- Source system: EXT.
- Partner: A.
- Sales organization: VN01.
- Operation: Create.
- PO number: PO-4711.

Khóa yêu cầu nghiệp vụ là tổ hợp các thuộc tính trên. Message ID phân biệt từng lần truyền nhưng không đại diện cho một yêu cầu kinh doanh mới.

### 5.2. Hai dòng hàng

| Dòng | Material | Quantity | Unit price | Line amount |
|---|---|---:|---:|---:|
| 10 | M1 | 3 | 100.000 | 300.000 |
| 20 | M2 | 5 | 80.000 | 400.000 |
| **Tổng** | | **8** | | **700.000** |

- Không thuế.
- Tổng một đơn: **700.000 đồng**.
- Tổng số lượng: **8 chiếc**.
- So sánh nội dung sau khi chuẩn hóa quantity, UOM và thứ tự dòng.
- Không dùng riêng PO number, message ID hoặc tổng tiền làm khóa.
- Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh.

### 5.3. Vì sao phải có partner trong khóa?

Đối tác A và B có thể cùng sử dụng PO number PO-4711. A mua cho A-01, B mua cho B-01. Nếu chỉ dùng PO number làm khóa, hệ thống có thể trả nhầm đơn của A cho B hoặc chặn một giao dịch hợp lệ của B.

Khóa phải có namespace đủ để phân biệt nguồn, đối tác, tổ chức bán và loại thao tác. Cần kiểm tra uniqueness theo đúng phạm vi nghiệp vụ và hợp đồng tích hợp.

## 6. Idempotency và phân biệt lần truyền với yêu cầu nghiệp vụ

### 6.1. Hai định danh khác nhau

- **Business idempotency key:** nhận diện một yêu cầu tạo đơn trong phạm vi nguồn/đối tác/tổ chức/thao tác/PO.
- **Message ID:** nhận diện một lần truyền cụ thể như MSG-A1, MSG-A2 hoặc MSG-A3.

Một business key có thể có nhiều message ID khi sender retry. Việc message ID mới xuất hiện không có nghĩa phải tạo đơn mới.

### 6.2. Kiểm tra payload khi trùng khóa

Khi nhận lại cùng business key:
1. Tra cứu yêu cầu gốc và chứng từ ERP.
2. Chuẩn hóa dòng, quantity, UOM, thứ tự và các trường thuộc hợp đồng.
3. So sánh payload đã chuẩn hóa.
4. Nếu cùng nội dung, trả lại kết quả của chứng từ đã tạo.
5. Nếu nội dung khác, trả conflict theo hợp đồng; không tự tạo mới hoặc sửa chứng từ.
6. Ghi message ID mới liên kết với business key gốc.

Không so sánh chuỗi JSON thô nếu thứ tự thuộc tính hoặc định dạng không mang ý nghĩa nghiệp vụ. Cũng không bỏ qua các trường có ý nghĩa như partner, material, quantity hoặc sales organization.

### 6.3. Khóa phải tồn tại bền vững

Bộ nhớ khóa tạm của middleware/iFlow có thể hết hạn, bị xóa hoặc mất khi restart. Chỉ dựa vào khóa trong middleware không chứng minh SAP chưa ghi đơn. Trước khi retry, cần tra cứu trạng thái tại hệ thống đích theo business key/reference và kiểm tra chứng từ đã commit.

## 7. Diễn biến ca chính PO-4711

| Giờ | Sự kiện | Kết quả mong đợi |
|---|---|---|
| 09:00:00 | A gửi MSG-A1 cho PO-4711 | Ghi nhận yêu cầu, khóa nghiệp vụ và COR-A |
| 09:00:02 | SAP lưu SO-8101 rồi mất phản hồi | Đích đã có một đơn; sender chưa biết kết quả |
| 09:00:10 | A gửi MSG-A2 cùng nội dung | Tra cứu khóa, liên kết SO-8101 và trả đúng số đơn |
| 09:00:12 | Phản hồi của A1 về muộn | Giữ một kết quả cuối và lịch sử hai lần truyền |
| 09:01:00 | B gửi MSG-B1 cùng PO-4711 và hai dòng | Tạo SO-8102 độc lập cho B, dùng COR-B |
| 09:02:00 | A gửi MSG-A3 cùng khóa nhưng M2 tăng lên 6 | Trả conflict; không tạo đơn mới hoặc âm thầm sửa SO-8101 |

Sau A2:
- A có đúng một đơn SO-8101.
- Đơn có hai dòng, 8 chiếc, 700.000 đồng.
- A1 và A2 là hai lần truyền của cùng một yêu cầu.

Sau B1:
- A có SO-8101 và B có SO-8102.
- Hai đơn độc lập, tổng 16 chiếc và 1.400.000 đồng.

A3:
- Không làm tăng số đơn.
- Không thay đổi số lượng của SO-8101.
- Muốn sửa M2 từ 5 lên 6 phải dùng quy trình thay đổi đơn có thẩm quyền.

## 8. Định nghĩa p95 latency đúng điểm đo

### 8.1. Điểm bắt đầu và kết thúc

Trong bài này:
- **Start:** thời điểm hệ thống tích hợp nhận đầy đủ request ở ingress và có thể gắn correlation ID.
- **End:** thời điểm có kết quả nghiệp vụ cuối cùng, ví dụ SAP đã commit SO và kết quả có thể truy xuất/trả về sender, hoặc yêu cầu được reject cuối cùng theo hợp đồng.

Không lấy thời điểm nhận HTTP request ở load generator làm start nếu request còn chờ ở proxy hoặc network trước ingress mà không được đo. Không lấy ACK kỹ thuật “đã nhận” làm end.

### 8.2. ACK kỹ thuật không phải business result

Nếu API trả ACK sau 50 ms nhưng SAP chỉ tạo đơn sau 5 giây, latency nghiệp vụ là khoảng thời gian từ ingress đến khi kết quả đơn hàng cuối cùng sẵn sàng, không phải 50 ms.

Với xử lý bất đồng bộ:
- Ghi nhận ingress timestamp.
- Liên kết message/correlation/business key.
- Theo dõi đến SAP document commit.
- Theo dõi response/callback/query result.
- Ghi thời điểm kết quả nghiệp vụ được xác nhận.

Nếu hợp đồng chỉ định ACK là kết quả cuối cho một thao tác tiếp nhận, cần ghi rõ loại ACK và tiêu chí. Với PO-4711, ACK truyền nhận không thay thế kết quả tạo đơn.

### 8.3. Đo cả request duy nhất và request lặp

Trong 1.100 lượt gửi:
- 1.000 lượt đầu là yêu cầu tạo đơn có business key duy nhất.
- 100 lượt sau là retry của 100 yêu cầu trong số đó, dùng message ID mới.

Nên báo:
- p95 toàn bộ 1.100 lượt.
- p95 của 1.000 lần tạo mới.
- p95 của 100 lần gửi lặp/tra cứu.

Chỉ tiêu chính của tình huống là p95 không quá 3 giây. Phân tách nhóm giúp nhận biết đường xử lý duplicate nhanh có che giấu việc tạo đơn mới chậm hay không.

## 9. Cách tính p95 và xử lý yêu cầu chưa có kết quả

### 9.1. Phương pháp percentile

Chọn một phương pháp tính percentile và giữ nhất quán trong báo cáo. Với nearest-rank:
1. Thu thập latency của các lượt có kết quả.
2. Sắp xếp tăng dần.
3. Tính vị trí \(r = \lceil 0.95 \times N \rceil\).
4. Giá trị ở vị trí r là p95.

Nếu đủ 1.100 lượt có kết quả cuối, vị trí nearest-rank là **1.045**. Nếu công cụ dùng phương pháp nội suy khác, ghi rõ phương pháp và không so trực tiếp các kết quả tính theo cách khác nhau.

### 9.2. Không loại request treo khỏi báo cáo

Nếu chỉ tính p95 từ các request đã hoàn tất, hệ thống có thể trông nhanh dù một số request bị treo hoặc mất. Vì vậy:
- Báo số request có business result.
- Báo số lỗi terminal.
- Báo số unknown.
- Báo số pending ở thời điểm kết thúc tải và sau cửa sổ drain.
- Không loại âm thầm các request chưa có kết quả khỏi mẫu.
- Đánh dấu các request không có kết quả trong cửa sổ quan sát là SLA miss/unknown theo quy tắc đo đã thống nhất.

Đối với workload hợp lệ PO-4711, kỳ vọng cả 1.100 lượt gửi đều được trả kết quả cuối: lần tạo mới trả số đơn; lần gửi lặp trả lại số đơn đã tồn tại. Nếu còn unknown, completeness không đạt dù p95 của nhóm hoàn tất nhỏ hơn 3 giây.

### 9.3. Báo thêm tail latency

Ngoài p95, nên báo:
- p50: trải nghiệm trung vị.
- p90: nhóm chậm hơn phần lớn.
- p99: tail latency.
- Max: yêu cầu chậm nhất.
- Count vượt 3 giây.
- Count timeout/error/unknown.

Các số bổ sung giúp xác định độ phân tán và những yêu cầu chậm bất thường. Chúng không thay đổi ngưỡng p95 của tình huống.

## 10. Pending orders và queue depth

### 10.1. Định nghĩa vận hành

Nên theo dõi riêng các bộ đếm:

| Bộ đếm | Định nghĩa |
|---|---|
| Ingress requests | Tổng lượt gửi được hệ thống nhận |
| Unique business keys | Số yêu cầu nghiệp vụ duy nhất |
| Pending messages | Message đã nhận nhưng chưa có trạng thái xử lý cuối |
| Pending business requests | Business key chưa có kết quả nghiệp vụ cuối |
| Pending order creations | Khóa tạo đơn chưa có chứng từ đích được xác nhận |
| Duplicate retries | Lượt gửi lặp đã nhận diện |
| Unknown outcomes | Chưa xác định SAP đã tạo chứng từ hay chưa |
| Terminal errors/rejections | Yêu cầu đã có kết quả lỗi cuối cùng |
| Created orders | Số đơn bán thực sự đã commit |

Không cộng duplicate retry thành pending order mới. Duplicate chỉ là một lần truyền khác của yêu cầu đã có.

### 10.2. Đo theo thời gian

Ghi các bộ đếm:
- Trước khi phát tải.
- Trong giai đoạn gửi.
- Ngay khi dừng gửi (T0).
- Sau T0 theo chu kỳ đã định.
- Khi queue về 0.
- Hết cửa sổ quan sát.

Nên vẽ queue depth và pending business requests theo thời gian. Một đường queue tăng liên tục trong khi throughput thấp hơn arrival rate là dấu hiệu hệ thống không ổn định ở tải đó.

### 10.3. Queue bằng 0 nhưng vẫn có unknown

Một middleware có thể chuyển message sang dead-letter hoặc xóa message sau timeout, làm queue hiển thị 0 dù chưa xác định đơn đã được tạo chưa. Vì vậy:
- Kiểm tra dead-letter và retry queue.
- Đối soát business key với chứng từ SAP.
- Kiểm tra correlation table.
- Xác nhận mọi unknown đã được giải quyết hoặc disposition.
- Không kết luận hết tồn chỉ từ một biểu đồ queue.

## 11. Queue drain time và tiêu chí 120 giây

### 11.1. Mốc bắt đầu

T0 là thời điểm load generator dừng gửi request cuối cùng. Ghi:
- Timestamp dừng gửi.
- Số request đã gửi.
- Queue depth tại T0.
- Pending business requests tại T0.
- Pending order creations và duplicate retries.
- Throughput xử lý tại T0.

### 11.2. Mốc kết thúc

Drain hoàn tất khi:
- Queue liên quan đến workload trở về 0.
- Không còn pending business request.
- Không còn unknown chưa được đối chiếu.
- Mọi yêu cầu hợp lệ đã có kết quả cuối.
- Chứng từ và dòng hàng đã được kiểm tra theo expected result.

Nên yêu cầu queue giữ ở mức 0 trong khoảng ổn định được định nghĩa trước trong test plan để tránh kết luận sớm khi message mới vừa chuyển sang queue khác. Khoảng ổn định là tham số của kế hoạch đo, không được nhầm với ngưỡng 120 giây của đề bài.

### 11.3. Cách tính

\[
T_{\text{drain}} = t_{\text{drain complete}} - t_0
\]

Điều kiện của PO-4711:

\[
T_{\text{drain}} \leq 120\ \text{giây}
\]

Ví dụ minh họa:
- T0 = 09:00:55.
- Queue và pending requests trở về 0 lúc 09:02:20.
- Drain time = 85 giây.
- Kết quả đạt ngưỡng thời gian nếu dữ liệu và outcome cũng đúng.

Đây là ví dụ cách tính, không phải số đo thực tế của hệ thống.

## 12. Tính toán workload PO-4711

### 12.1. Số lượt gửi và thời lượng phát tải

- Unique create requests: 1.000.
- Duplicate retries: 100.
- Tổng lượt gửi: \(1.000 + 100 = 1.100\).
- Offered rate: 20 lượt/giây.

Nếu phát đều ở 20 lượt/giây:

\[
T_{\text{send}} = \frac{1.100}{20} = 55\ \text{giây}
\]

Thời lượng 55 giây là phép tính từ tốc độ và số lượt gửi; khi chạy thật phải ghi lại tốc độ thực tế, khoảng dừng, retry của load generator và số request được ingress nhận.

### 12.2. Số đơn, dòng và số lượng

Mỗi đơn có:
- Dòng 10: 3 chiếc M1.
- Dòng 20: 5 chiếc M2.
- Tổng 2 dòng và 8 chiếc.

Với 1.000 business keys duy nhất:
- Đơn bán: **1.000**.
- Dòng hàng: \(1.000 \times 2 = 2.000\) dòng.
- Tổng số lượng: \(1.000 \times 8 = 8.000\) chiếc.

100 lượt duplicate không tạo thêm đơn, dòng hoặc số lượng.

### 12.3. Tổng giá trị

Một đơn:

\[
3 \times 100.000 + 5 \times 80.000 = 700.000\ \text{đồng}
\]

1.000 đơn:

\[
1.000 \times 700.000 = 700.000.000\ \text{đồng}
\]

Kết quả mong đợi:
- Tổng giá trị 1.000 đơn: **700.000.000 đồng**.
- Tổng giá trị không phải 770 triệu đồng; 100 retry không tạo thêm nghĩa vụ hoặc doanh thu.
- Không thuế theo hợp đồng giả lập.

## 13. Thiết kế kịch bản tải và trình tự chạy

### 13.1. Chuẩn bị trước test

1. Xác nhận môi trường test và phiên bản ERP/integration.
2. Tạo 1.000 business keys duy nhất.
3. Tạo 100 retry trỏ đến 100 key đã có trong tập 1.000.
4. Mỗi key có hai dòng M1/M2 đúng quantity và price.
5. Chuẩn bị partner, sales organization và mapping hợp lệ.
6. Xác nhận đường trả kết quả COR và partner routing.
7. Reset trạng thái trước test, bảo đảm không còn SO hoặc idempotency record từ lần chạy cũ.
8. Ghi snapshot và baseline count.
9. Kiểm tra đồng hồ, log, queue metrics và load generator.
10. Chạy smoke test nhỏ trước khi phát tải chính.

### 13.2. Phát tải

- Gửi 1.000 yêu cầu tạo đơn với key khác nhau.
- Sau đó gửi lặp 100 yêu cầu trong số các key đó, dùng message ID mới.
- Giữ tốc độ mục tiêu 20 lượt/giây.
- Không thay payload trong các retry hợp lệ.
- Gắn message ID, business key và correlation ID.
- Ghi thời điểm gửi và ingress nhận.
- Không gửi thêm các yêu cầu ngoài workload vào môi trường trong cửa sổ đo nếu chưa được kiểm soát.

### 13.3. Dừng và quan sát

1. Ghi T0 khi gửi request cuối.
2. Dừng phát tải.
3. Theo dõi queue, pending, throughput và lỗi.
4. Ghi mốc queue drain.
5. Tiếp tục đối soát business keys với SO.
6. Kiểm tra 100 retry đều liên kết về đơn gốc.
7. Kiểm tra số lượng đơn, dòng, quantity và amount.
8. Báo riêng error, unknown, dead-letter và timeout.
9. Kiểm tra tài nguyên sau khi backlog được xử lý.
10. Lưu báo cáo và raw measurement theo retention của môi trường.

## 14. Kiểm soát môi trường và độ tin cậy của phép đo

### 14.1. Môi trường

Ghi rõ:
- ERP application instance và version.
- Integration flow/worker count.
- Database version và cấu hình tài nguyên.
- Network route và gateway.
- Queue/broker configuration.
- Số lượng worker/consumer.
- Connection pool và timeout.
- Cache và warm-up state.
- Dataset size và baseline state.
- Các workload khác chạy đồng thời.

Không so sánh hai lần test nếu cấu hình khác nhau mà không ghi rõ khác biệt.

### 14.2. Load generator

Load generator phải đủ năng lực phát 20 lượt/giây ổn định. Theo dõi:
- CPU/memory của generator.
- Số connection/socket.
- DNS/TLS setup nếu ảnh hưởng.
- Client-side queue.
- Request scheduling delay.
- Network errors.

Nếu generator tự nghẽn và chỉ phát được 12 lượt/giây, không thể kết luận ERP đạt tải 20 lượt/giây.

### 14.3. Đồng hồ và timestamp

- Dùng monotonic clock trong load generator để đo duration.
- Đồng bộ đồng hồ giữa các hệ thống bằng cơ chế thời gian chuẩn của hạ tầng.
- Ghi timezone rõ ràng cho timestamp nghiệp vụ.
- Dùng correlation ID để ghép log qua nhiều hệ thống.
- Không tính latency bằng cách trừ hai timestamp từ máy không đồng bộ mà không hiệu chỉnh.

## 15. Observability và dữ liệu cần thu thập

### 15.1. Request-level telemetry

Mỗi lượt gửi nên có:
- Message ID.
- Business idempotency key.
- Correlation ID.
- Partner/source/sales organization.
- PO number.
- Attempt number.
- Ingress timestamp.
- Technical ACK timestamp.
- SAP request/start/commit timestamp nếu có.
- Business result timestamp.
- Target sales order ID.
- Outcome: created, duplicate-linked, conflict, rejected, unknown.
- Error code và retry count.

Không ghi credential, token hoặc dữ liệu nhạy cảm không cần thiết vào log tải.

### 15.2. Hạ tầng và ứng dụng

Theo dõi:
- CPU, memory, garbage collection.
- Thread/worker utilization.
- Connection pool usage.
- Database CPU, lock wait, query latency và transaction log.
- SAP dialog/background work process hoặc resource tương đương.
- Integration throughput, queue depth, consumer lag.
- HTTP 4xx/5xx, timeout và retry.
- Network latency và packet loss.
- Dead-letter count.
- Error distribution theo code.

### 15.3. Business telemetry

Đo:
- Orders created.
- Duplicate requests linked.
- Orders pending.
- Lines created.
- Total quantity and amount.
- Orders by partner.
- Orders by sales organization.
- Unknown outcomes.
- Conflict/rejection counts.
- Duplicate order/line count.
- Mapping và reconciliation gap.

Hạ tầng xanh không thay thế bằng chứng nghiệp vụ. Một API có thể trả 200 nhưng target order chưa được commit hoặc đã bị tạo hai lần.

## 16. Phân tích kết quả và bottleneck

### 16.1. Throughput và arrival rate

So sánh:
- Offered rate: tốc độ load generator gửi.
- Ingress accepted rate: tốc độ hệ thống nhận.
- Processing rate: tốc độ hoàn tất nghiệp vụ.
- Completion rate: tốc độ trả kết quả cuối.
- Queue growth: backlog tăng/giảm.

Nếu arrival rate lớn hơn processing rate trong thời gian dài, queue sẽ tăng. Sau khi dừng gửi, processing rate phải đủ để xả backlog trong 120 giây.

### 16.2. Phân tích latency theo chặng

Tách thời gian:
- Client → gateway.
- Gateway/ingress.
- Middleware mapping/validation.
- Queue wait.
- ERP application processing.
- Database commit.
- Response mapping/callback.
- Business result delivered.

p95 toàn luồng có thể vượt ngưỡng dù mỗi thành phần riêng lẻ có vẻ chấp nhận được. Cần dùng correlation ID và trace span để xác định chặng đóng góp lớn nhất.

### 16.3. Dấu hiệu bottleneck

| Dấu hiệu | Khả năng nguyên nhân | Hướng kiểm tra |
|---|---|---|
| p95 tăng cùng CPU cao | App worker thiếu hoặc xử lý CPU-bound | Profile, worker/concurrency |
| Queue tăng, CPU app thấp | Consumer không chạy đủ hoặc downstream chậm | Consumer lag, worker count |
| DB lock wait tăng | Tranh chấp khóa/transaction dài | Lock graph, transaction scope |
| Connection pool cạn | Pool nhỏ hoặc connection không được trả | Pool metrics, leak |
| SAP commit chậm | Work process hoặc DB contention | ERP trace, DB trace |
| Retry tăng mạnh | Timeout quá ngắn hoặc lỗi transient | Timeout policy, backoff |
| Duplicate tăng | Idempotency/race control sai | Business key, unique constraint |
| p95 đạt nhưng pending còn | Tail requests hoặc trạng thái unknown | Request-level trace, pending ledger |
| Queue = 0 nhưng thiếu SO | Message lost/dead-letter/drop | End-to-end reconciliation |
| Drain kéo dài sau khi dừng | Processing capacity thấp hơn backlog | Service rate, downstream dependency |

## 17. Xử lý lỗi, retry và yêu cầu chưa rõ kết quả

### 17.1. Không retry mù khi mất phản hồi

Nếu SAP đã commit SO nhưng middleware mất response, retry có thể tạo duplicate nếu không tra cứu business key tại đích. Quy trình:
1. Giữ request ở trạng thái Unknown.
2. Tra cứu theo business key/correlation.
3. Kiểm tra chứng từ đã commit trong SAP.
4. Nếu có, trả lại order ID hiện hữu.
5. Nếu chưa có và đã xác nhận trạng thái, tiếp tục xử lý theo hợp đồng.
6. Ghi lại lần gửi và quyết định.

### 17.2. Tạm ngừng và truy vấn lại

Nhánh thử độc lập kiểm tra truy vấn kết quả sau:
- 5 giây.
- 15 giây.
- 30 giây.

Nếu sau lần thứ ba vẫn chưa xác định:
- Đưa yêu cầu vào danh sách cần xác minh.
- Bàn giao khóa, correlation ID và người phụ trách.
- Không để tác vụ nền và nhân viên cùng xử lý.
- Khi hết hạn lưu khóa tạm, tra cứu chứng từ đích trước khi tạo lại.

### 17.3. Báo cáo error và unknown

Báo riêng:
- Validation reject.
- Technical error.
- Timeout.
- Retry.
- Unknown outcome.
- Dead-letter.
- Duplicate suppressed.
- Conflict do payload khác.

Không gộp tất cả vào một tỷ lệ success hoặc loại chúng khỏi mẫu latency mà không nêu quy tắc. Với bộ tải hợp lệ, mọi yêu cầu phải có kết quả cuối và mọi duplicate phải được liên kết đúng.

## 18. Nhánh thử đồng thời và tính nguyên tử

Đặt lại trạng thái trước nhánh thử:
- Hai lần gửi của A đến khi chưa có đơn.
- Tạo tranh chấp có kiểm soát.
- Chỉ một lượt được tạo đơn; lượt kia chờ hoặc truy vấn lại.
- Dừng tiến trình sau khi SAP ghi thành công nhưng trước khi middleware lưu kết quả.
- Kiểm tra chứng từ đích.

Kết quả mong đợi:
- Một business key chỉ tạo một SO.
- Retry trả lại SO đã tồn tại.
- Unique constraint/atomic operation ở hệ thống đích hoặc cơ chế tương đương bảo vệ race.
- Bộ nhớ khóa trong iFlow không được xem là bằng chứng đủ.
- Sau restart hoặc hết TTL vẫn không tạo đơn thứ hai.

Đây là nhánh concurrency/race riêng, không cộng vào số liệu tải 1.100 lượt gửi của ca chính.

## 19. Nhánh chấp nhận một phần EDI-12

Đây là nhánh độc lập, chỉ áp dụng khi hợp đồng interface hỗ trợ bổ sung dòng vào đơn đã có.

- Tệp EDI-12 chứa PO-4712 với hai dòng như PO-4711.
- ACK-12 lúc 10:00 chỉ xác nhận tệp đã đến.
- ORD-12 lúc 10:02 gắn SO-8201 với dòng 10 được chấp nhận trị giá 300.000 đồng.
- Dòng 20 bị từ chối do thiếu mapping M2.
- Response phải nêu số đơn, dòng 10 đã nhận và lỗi dòng 20.
- Lúc 10:10, sửa mapping và gửi bù riêng dòng 20 trị giá 400.000 đồng vào SO-8201.
- Phát lại cùng mã bổ sung không tạo dòng thứ ba.

Expected result cuối: một đơn, hai dòng, tổng 700.000 đồng. Nếu hợp đồng yêu cầu nguyên đơn (all-or-nothing), lần đầu không tạo chứng từ; không áp dụng partial acceptance trái hợp đồng.

## 20. Nhánh sự kiện đến sai thứ tự và optimistic concurrency

### 20.1. Event version 2 đến trước version 1

Một bản sửa hợp lệ version 2 đổi M2 thành 6 chiếc đến trước bản tạo version 1 có 5 chiếc M2:
- Version 2 phải được duyệt theo quy trình sửa đơn.
- Đọc trạng thái gốc hoặc giữ chờ theo hợp đồng.
- Thử dừng sau khi API mô phỏng cập nhật nhưng trước khi xác nhận thông điệp.
- Phát lại version 2 không lặp tác động.
- Version 1 đến muộn không được làm lùi trạng thái.

Nhánh này độc lập với MSG-A3, vốn là yêu cầu tạo lại cùng khóa nhưng payload khác và phải conflict.

### 20.2. Hai người sửa cùng SO-8101

Theo hợp đồng thử, SUA-1 và SUA-2 được phép sửa; XEM chỉ có quyền đọc.

| Thời điểm | Thao tác | Kết quả |
|---|---|---|
| 11:00 | Hai người cùng đọc V1 | 3 M1, 5 M2, tổng 700.000 |
| 11:01 | SUA-1 ghi 6 M2 với V1, mất phản hồi sau khi lưu | V2, 3 M1, 6 M2, tổng 780.000 |
| 11:02 | SUA-2 gửi 4 M2 với V1 | Từ chối phiên bản cũ, giữ V2 và 780.000 |
| 11:03 | SUA-1 tra cứu; SUA-2 tải bản mới và bỏ thay đổi cũ | Một lần sửa thành công |
| 11:04 | XEM thử sửa bằng V2 | Từ chối vì thiếu quyền |

Nếu giao diện hỗ trợ, dùng ETag/If-Match hoặc version check tương đương. Phải phân biệt version conflict, access denied và lost response. Đây là nhánh concurrency riêng, không trộn vào phép đo load create chính.

## 21. Kịch bản hóa đơn mua vào INV-C độc lập

Nhánh này kiểm tra luồng mua hàng riêng:
- Nhà cung cấp C gửi INV-C trước GR-C của PO-C.
- Theo quy tắc bài tập, chờ nhận đủ 4 chiếc × 50.000 đồng/chiếc.
- Khi GR-C đến, kiểm tra lại PO-C, số lượng, giá và reference.
- Gửi lặp INV-C chỉ tạo một khoản phải trả **200.000 đồng**.

Không liên kết hóa đơn mua vào INV-C với đơn bán SO-8101. Đây là ca độc lập, không cộng số liệu vào tải PO-4711.

## 22. Đối soát kết quả tải sau khi drain

### 22.1. Đối soát theo business key

Với mỗi trong 1.000 business keys:
- Có đúng một Sales Order.
- Order thuộc đúng partner và sales organization.
- Có đủ hai dòng M1/M2.
- Quantity và unit price khớp.
- Tổng mỗi đơn 700.000 đồng.
- Retry trả đúng order ID hiện hữu.
- Không có duplicate SO hoặc duplicate line.

### 22.2. Đối soát theo số lượng và giá trị

| Chỉ tiêu | Expected |
|---|---:|
| Unique business keys | 1.000 |
| Total message attempts | 1.100 |
| Duplicate retries | 100 |
| Sales Orders | 1.000 |
| Sales Order lines | 2.000 |
| Quantity per order | 8 |
| Total quantity | 8.000 |
| Value per order | 700.000 đồng |
| Total order value | 700.000.000 đồng |
| Additional orders from retry | 0 |
| Additional lines from retry | 0 |

### 22.3. Đối soát theo đối tác

Trong ca chính PO-4711:
- A có một đơn SO-8101.
- B có một đơn SO-8102 dù cùng PO number.
- A2 phải trả SO-8101.
- B1 phải trả SO-8102.
- A3 phải conflict và không thay đổi SO-8101.

Trong workload tải, mỗi business key khác nhau tạo một đơn theo đúng namespace đối tác. Không chỉ so tổng 1.000 đơn; cần group theo partner/source/sales organization để phát hiện trả nhầm chứng từ.

## 23. Báo cáo kết quả và bằng chứng nghiệm thu

Báo cáo cần có:

### 23.1. Cấu hình test
- Environment/build.
- ERP và integration version.
- Dataset release.
- Load generator version.
- Worker/consumer/connection pool.
- Database và resource profile.
- Thời gian warm-up và thời gian phát tải.
- Offered rate và actual ingress rate.

### 23.2. Kết quả hiệu năng
- p50, p90, p95, p99 và max business-result latency.
- p95 nhóm create mới và duplicate retry.
- Số lượt vượt 3 giây.
- Throughput gửi/nhận/hoàn tất.
- Queue depth theo thời gian.
- Pending orders tại T0 và từng mốc.
- Drain time.
- CPU, memory, DB, lock, worker và integration metrics.

### 23.3. Kết quả nghiệp vụ
- Số message attempts.
- Số business keys duy nhất.
- Số đơn và dòng.
- Số lượng và tổng giá trị.
- Số duplicate suppressed.
- Số error/reject/timeout/unknown.
- Số dead-letter.
- Số order/line mismatch.
- Đối soát theo partner và business key.

### 23.4. Kết luận
Mỗi tiêu chí ghi:
- Threshold.
- Actual measured value.
- Pass/Fail/Not Measured.
- Evidence reference.
- Limitation.
- Defect ID nếu fail.
- Owner và next action.

Không ghi “đạt 3 giây” nếu chỉ có thời gian ACK. Không ghi “queue đã hết” nếu chưa kiểm tra pending business requests và unknown outcomes.

## 24. Nguyên nhân thường gặp khiến test tải cho kết quả sai

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Đo HTTP ACK thay business result | Latency báo thấp giả tạo | Đo đến khi ERP commit và kết quả nghiệp vụ sẵn sàng |
| Chỉ tính request thành công | Bỏ các request treo khỏi p95 | Báo unknown/pending riêng và coi là miss |
| Đếm message ID như đơn hàng | Retry tạo số đơn giả cao | Đếm theo business idempotency key và chứng từ |
| Dùng PO number làm khóa duy nhất | A và B bị gộp | Thêm source, partner, sales org và operation |
| Chỉ dùng cache khóa ở middleware | Restart/TTL có thể tạo duplicate | Tra cứu và bảo vệ ở hệ thống đích |
| Đo tốc độ gửi thay throughput hoàn tất | Tưởng hệ thống xử lý nhanh dù queue tăng | So offered, ingress, processing và completion |
| Queue bằng 0 được coi là đủ | Message có thể bị drop/dead-letter | Đối soát business key, dead-letter và unknown |
| Không đo T0 | Không tính được drain time | Ghi thời điểm dừng phát tải và queue tại T0 |
| Dùng một lần chạy duy nhất | Không phát hiện biến động | Lặp run có reset và cùng cấu hình |
| Load generator nghẽn | Tải thực thấp hơn mục tiêu | Theo dõi tài nguyên và actual ingress rate |
| Không reset dữ liệu trước test | Duplicate từ lần chạy cũ | Snapshot/reset và baseline reconciliation |
| Trộn nhánh concurrency/partial với load chính | Không biết kết quả thuộc workload nào | Reset và chạy từng nhánh độc lập |

## 25. Checklist nghiệm thu tải PO-4711

- [ ] Môi trường, build, dataset và cấu hình tải được ghi lại.
- [ ] Load generator chứng minh phát được 20 lượt/giây.
- [ ] Có 1.000 business keys duy nhất.
- [ ] Có 100 lượt gửi lặp bằng message ID mới.
- [ ] Tổng số lượt gửi được ingress nhận là 1.100.
- [ ] Khóa nghiệp vụ gồm source, partner, sales organization, operation và PO.
- [ ] Payload được chuẩn hóa trước khi so sánh duplicate.
- [ ] p95 đo từ ingress đến kết quả nghiệp vụ cuối cùng.
- [ ] ACK kỹ thuật được tách khỏi kết quả tạo đơn.
- [ ] p95 toàn bộ workload không quá 3 giây.
- [ ] p95 create và duplicate được báo riêng để phân tích.
- [ ] Request chưa có kết quả không bị loại âm thầm khỏi báo cáo.
- [ ] Pending order count và queue depth được ghi tại T0.
- [ ] Queue drain time không quá 120 giây sau khi dừng gửi.
- [ ] Queue về 0 và không còn unknown chưa đối chiếu.
- [ ] Có đúng 1.000 Sales Orders.
- [ ] Có đúng 2.000 dòng hàng.
- [ ] Có 8.000 chiếc tổng cộng.
- [ ] Tổng giá trị đúng 700.000.000 đồng.
- [ ] 100 retry không tạo thêm đơn hoặc dòng.
- [ ] A và B không bị gộp dù cùng PO number.
- [ ] A3 đổi quantity bị conflict, không sửa SO-8101.
- [ ] Error, reject, timeout, unknown và dead-letter được báo riêng.
- [ ] Có trace/correlation để nối request với chứng từ SAP.
- [ ] Có số liệu tài nguyên và bottleneck analysis.
- [ ] Kết quả được lặp lại theo số run đã định.
- [ ] Nhánh concurrency, partial acceptance, out-of-order và INV-C chạy riêng.
- [ ] Báo cáo ghi actual measurement, evidence, limitation và defect.
- [ ] Không tuyên bố pass nếu chưa có số đo.

**Ghi nhớ:** p95 cho biết phần lớn yêu cầu nhận được kết quả nhanh đến đâu; pending orders cho biết còn bao nhiêu yêu cầu nghiệp vụ chưa rõ kết quả; queue drain time cho biết hệ thống mất bao lâu để xử lý phần việc tồn sau khi ngừng phát tải. Với PO-4711, 1.100 lượt gửi chỉ đại diện cho 1.000 yêu cầu nghiệp vụ duy nhất vì có 100 lần gửi lặp. Nghiệm thu phải đồng thời chứng minh p95 không quá 3 giây, hàng đợi hết tồn trong 120 giây, đúng 1.000 đơn/2.000 dòng/700 triệu đồng và không có kết quả unknown hoặc duplicate không được giải thích.
