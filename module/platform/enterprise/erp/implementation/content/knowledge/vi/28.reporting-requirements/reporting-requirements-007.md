# Phân biệt dữ liệu thời gian thực, batch và ảnh chụp chốt kỳ

## 1. Vì sao phải phân biệt ba chế độ dữ liệu?

ERP phục vụ nhiều loại quyết định. Nhân viên kho cần biết lượng hàng còn có thể xuất ngay; kế toán cần xử lý một tập chứng từ theo lịch; controller cần số liệu đã khóa để lập báo cáo cuối tháng. Ba nhu cầu này khác nhau về thời điểm dữ liệu, mức độ hoàn chỉnh, cách xử lý giao dịch đến muộn và khả năng tái lập kết quả.

**Dữ liệu thời gian thực (real-time)** phản ánh thay đổi nghiệp vụ gần như ngay khi sự kiện xảy ra và được hệ thống xử lý. **Batch processing** gom nhiều bản ghi hoặc giao dịch để xử lý theo lịch hoặc theo một đợt có kiểm soát. **Ảnh chụp chốt kỳ (period-close snapshot)** lưu một trạng thái dữ liệu tại mốc chốt đã xác định, sau khi áp dụng các quy tắc cutoff, đối soát và phê duyệt.

Ba cách này không chỉ khác nhau ở tốc độ. Chúng còn khác nhau về tính nhất quán, phạm vi, khả năng cập nhật, cách xử lý lỗi, chi phí, audit trail và mục đích sử dụng. Một dashboard cập nhật từng phút không tự động là báo cáo đã chốt; một batch chạy thành công không chứng minh dữ liệu đã đầy đủ; một snapshot bất biến không có nghĩa mọi giao dịch trong kỳ đều đã được ghi nhận đúng.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — lựa chọn chế độ dữ liệu phải gắn với yêu cầu báo cáo, quy trình, kiến trúc tích hợp, kế hoạch đóng kỳ và trách nhiệm của chủ dữ liệu.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa real-time, near-real-time, batch và period-close snapshot.
2. Phân biệt thời điểm nghiệp vụ, thời điểm hệ thống nhận dữ liệu và thời điểm dữ liệu được xử lý.
3. Chọn chế độ dữ liệu phù hợp với từng báo cáo và quyết định ERP.
4. Thiết kế cutoff, watermark, lịch batch, snapshot version và quy tắc xử lý giao dịch đến muộn.
5. Đối chiếu số liệu giữa nguồn, vùng staging, ERP và kho dữ liệu báo cáo.
6. Phân biệt dashboard vận hành với số liệu đã được controller ký chốt.
7. Xây dựng tiêu chí kiểm thử, freshness SLA, reconciliation và sign-off.

## 2. Bốn khái niệm thời gian cần thống nhất

Trước khi so sánh chế độ dữ liệu, cần định nghĩa các mốc thời gian. Một giao dịch có thể xảy ra tại một thời điểm, được gửi đi sau đó, được ERP ghi nhận muộn hơn và xuất hiện trong báo cáo ở một thời điểm khác.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Event time / business time | Thời điểm sự kiện thực tế xảy ra theo nghiệp vụ | Hàng được giao lúc 16:20 |
| Transaction time / recorded time | Thời điểm hệ thống ghi nhận giao dịch | ERP post lúc 16:24 |
| Ingestion time | Thời điểm dữ liệu được đưa vào nền tảng tích hợp hoặc kho dữ liệu | Data platform nhận lúc 16:25 |
| Processing time | Thời điểm job hoặc consumer xử lý bản ghi | Batch hoàn tất lúc 17:00 |
| Snapshot time | Thời điểm ảnh chụp được tạo | Snapshot tồn kho 23:00 ngày 30/06 |
| Effective date | Ngày một giá trị hoặc quy tắc có hiệu lực | Cost center mới hiệu lực từ 01/07 |
| Posting date | Ngày hạch toán vào kỳ kế toán | Chứng từ post vào ngày 30/06 |

Không được coi các mốc này là một. Ví dụ, hàng giao lúc 30/06 nhưng chứng từ chỉ được post vào ERP ngày 01/07. Báo cáo theo event time có thể xếp vào tháng 6; báo cáo theo posting date có thể xếp vào tháng 7. Chính sách kế toán và định nghĩa báo cáo phải quyết định cách phân loại.

### 2.1. Event time và processing time

Event time cho biết sự kiện thuộc thời điểm nghiệp vụ nào. Processing time cho biết hệ thống xử lý sự kiện khi nào. Khoảng cách giữa hai mốc là một nguồn gây chênh lệch.

Ví dụ:
- Một phiếu nhập kho được xác nhận lúc 23:55 ngày cuối tháng.
- Thiết bị kho mất kết nối.
- Sự kiện được đồng bộ về ERP lúc 00:20 ngày hôm sau.
- Batch tích hợp hoàn tất lúc 01:00.

Nếu báo cáo chỉ lọc theo processing time, giao dịch có thể rơi sang ngày hoặc kỳ mới dù nghiệp vụ xảy ra trước cutoff. Nếu báo cáo chỉ lọc theo event time mà không kiểm tra trạng thái ghi sổ, nó có thể hiển thị giao dịch chưa được ERP chấp nhận. Cần giữ cả hai mốc và định nghĩa rõ trường nào dùng cho báo cáo.

### 2.2. Timezone và lịch làm việc

Timestamp phải có timezone hoặc được chuẩn hóa theo một quy tắc đã công bố. Hệ thống ERP, ngân hàng, nhà cung cấp cloud và thiết bị nhà máy có thể dùng timezone khác nhau. Báo cáo chốt kỳ phải quy định:
- Múi giờ chuẩn của pháp nhân hoặc sổ kế toán.
- Cách chuyển timestamp UTC sang giờ địa phương.
- Lịch ngày làm việc, ngày nghỉ và giờ cutoff.
- Quy tắc xử lý sự kiện nằm sát ranh giới ngày/tháng.
- Cách ghi nhận thời điểm khi thiết bị nguồn không đồng bộ đồng hồ.

Không so snapshot tạo theo UTC với báo cáo vận hành theo giờ địa phương mà không quy đổi cùng ranh giới thời gian.

## 3. Dữ liệu thời gian thực (real-time)

Real-time là cách xử lý trong đó dữ liệu được cập nhật ngay hoặc với độ trễ rất nhỏ sau khi sự kiện xảy ra. Trong hệ thống phân tán, “real-time” thường là mục tiêu độ trễ được định nghĩa, không có nghĩa mọi hệ thống đều thay đổi trong cùng một mili giây.

### 3.1. Đặc điểm

- Sự kiện được truyền qua API, event stream, message broker hoặc cơ chế đồng bộ trực tiếp.
- Dữ liệu mới có thể xuất hiện trong dashboard hoặc ứng dụng ngay sau khi được chấp nhận.
- Phù hợp với quyết định cần phản hồi nhanh.
- Có thể hiển thị trạng thái tạm thời nếu một phần quy trình chưa hoàn tất.
- Cần xử lý timeout, retry, duplicate, thứ tự sự kiện và dependency outage.
- Có thể cần eventual consistency giữa các hệ thống.

### 3.2. Ví dụ ERP

| Nghiệp vụ | Dữ liệu cần cập nhật nhanh | Lý do |
|---|---|---|
| Bán hàng | Trạng thái đơn và tồn khả dụng | Tránh nhận đơn vượt khả năng cung ứng |
| Kho | Receipt, picking, shipment status | Điều phối hoạt động kho |
| Sản xuất | Lệnh, sản lượng và sự cố dây chuyền | Phản ứng với tiến độ sản xuất |
| Treasury | Trạng thái inquiry thanh toán | Theo dõi lệnh đang chờ |
| Dịch vụ khách hàng | Trạng thái giao hàng và hóa đơn | Trả lời yêu cầu khách hàng |
| Kiểm soát | Cảnh báo giao dịch vượt hạn mức | Phát hiện ngoại lệ sớm |

### 3.3. Real-time không đồng nghĩa dữ liệu đã hoàn chỉnh

Một dashboard real-time có thể hiển thị:
- Đơn hàng vừa được gửi nhưng chưa được ERP xác nhận.
- Thanh toán đã được ngân hàng tiếp nhận nhưng chưa có kết quả từng lệnh.
- Hàng đã được WMS pick nhưng goods issue chưa được ERP post.
- Sản lượng đã được MES ghi nhận nhưng chưa qua bước xác nhận cuối.

Vì vậy, mỗi chỉ số cần có trạng thái và thời điểm cập nhật. Ví dụ, “payment file received” không được hiển thị như “payment completed”; “picked quantity” không đồng nghĩa “goods issued”.

### 3.4. Near-real-time

Near-real-time là cập nhật với độ trễ ngắn nhưng có thể theo chu kỳ, chẳng hạn mỗi 1, 5 hoặc 15 phút. Nó thường dùng polling, micro-batch, CDC hoặc event processing có độ trễ chấp nhận được.

Near-real-time phù hợp khi:
- Không cần phản hồi tức thời cho từng giao dịch.
- Nguồn không hỗ trợ event push.
- Cần giảm tải API hoặc hệ thống nguồn.
- Có thể chấp nhận dữ liệu chậm vài phút.

Cần ghi rõ freshness target, ví dụ dữ liệu phải xuất hiện trong báo cáo trong vòng 5 phút ở điều kiện bình thường, và định nghĩa cách xử lý khi vượt ngưỡng.

## 4. Batch processing

Batch processing là cách thu thập và xử lý một tập bản ghi theo lịch, theo cửa sổ hoặc theo sự kiện kích hoạt. Một batch có thể chạy theo giờ, cuối ngày, cuối tuần, cuối tháng hoặc khi đủ số lượng bản ghi.

### 4.1. Đặc điểm

- Xử lý nhiều bản ghi trong một lần.
- Có thể tối ưu throughput và chi phí.
- Dễ tạo control total trước/sau khi nạp.
- Phù hợp với dữ liệu khối lượng lớn hoặc không cần phản hồi tức thời.
- Có cửa sổ xử lý và thời điểm hoàn tất rõ.
- Có thể phát sinh backlog, file lỗi, bản ghi bị reject hoặc chạy trễ.
- Cần khả năng restart, rerun và chống nạp trùng.

### 4.2. Ví dụ ERP

| Batch | Tần suất | Nội dung |
|---|---|---|
| Customer/product sync | Mỗi 15 phút hoặc mỗi giờ | Đồng bộ master thay đổi |
| Bank statement import | Hàng ngày hoặc nhiều lần/ngày | Nhập sao kê và đối soát |
| Sales order import | Theo micro-batch | Nạp đơn từ kênh bán |
| Inventory valuation | Theo lịch nghiệp vụ | Tính giá trị tồn |
| Payroll posting | Theo kỳ lương | Ghi nhận chi phí và phải trả |
| Cost allocation | Cuối ngày/cuối kỳ | Phân bổ chi phí |
| Data warehouse load | Theo giờ hoặc đêm | Tải dữ liệu phân tích |
| Historical migration | Theo từng wave | Chuyển dữ liệu lịch sử |

### 4.3. Các thành phần của batch

Một batch được quản lý tốt cần có:
- Batch ID và source system.
- Khoảng thời gian dữ liệu bao phủ.
- Snapshot hoặc watermark đầu vào.
- Số bản ghi dự kiến, nhận, thành công, reject và pending.
- Tổng số lượng và tổng tiền theo currency/UoM.
- Phiên bản schema và mapping.
- Start/end time, processing duration.
- Error file hoặc exception register.
- Retry/rerun policy.
- Người vận hành và người nghiệm thu.

### 4.4. Rerun an toàn

Rerun không được tạo bản ghi hoặc bút toán trùng. Cần xác định:
- Batch có thể chạy lại toàn bộ hay chỉ phần lỗi?
- Khóa nghiệp vụ nào chống duplicate?
- Bản ghi nào đã commit ở đích?
- Có cần reset hoặc reverse trong môi trường thử không?
- Có giữ nguyên batch ID hay tạo run ID mới liên kết với lần trước?
- Control total nào phải được chạy lại?

Không xóa log của batch lỗi để làm sạch màn hình. Giữ run history để chứng minh nguyên nhân và kết quả khắc phục.

## 5. Ảnh chụp chốt kỳ (period-close snapshot)

Snapshot là bản ghi nhận trạng thái dữ liệu tại một thời điểm xác định, theo một phạm vi và quy tắc cụ thể. Snapshot chốt kỳ được tạo để lưu lại số liệu sau cutoff và các bước kiểm soát cần thiết, phục vụ báo cáo, kiểm toán, so sánh và tái lập.

### 5.1. Đặc điểm

- Có snapshot ID, thời điểm chụp, timezone và phạm vi.
- Có định nghĩa dữ liệu bao gồm/loại trừ.
- Thường được tạo sau khi hoàn thành batch, đối soát và các bước đóng kỳ.
- Có thể được phê duyệt hoặc khóa để không bị thay đổi âm thầm.
- Có thể lưu số liệu tổng hợp, dữ liệu chi tiết hoặc cả hai.
- Có thể tạo phiên bản điều chỉnh nếu phát hiện sai sót sau chốt.
- Phải lưu lineage, mapping version và bằng chứng phê duyệt.

### 5.2. Snapshot không phải một bản sao dashboard

Dashboard real-time thường phản ánh trạng thái hiện tại và tiếp tục thay đổi. Snapshot chốt kỳ phản ánh một trạng thái đã xác định, có thể tái lập. Nếu dashboard thay đổi sau khi một giao dịch mới được post, snapshot tháng trước vẫn phải giữ nguyên trừ khi có quy trình restatement được phê duyệt.

### 5.3. Snapshot có thể là nhiều lớp

Một kỳ có thể có:
- Preliminary snapshot: ảnh chụp sơ bộ để kiểm tra.
- Close candidate: phiên bản ứng viên sau các batch và đối soát.
- Approved close snapshot: phiên bản được controller phê duyệt.
- Restated snapshot: phiên bản điều chỉnh có lý do và audit trail.

Không ghi đè snapshot đã được phê duyệt. Nếu cần điều chỉnh, tạo version mới, giữ bản cũ và nêu rõ lý do, phạm vi ảnh hưởng, người phê duyệt.

## 6. So sánh real-time, batch và snapshot

| Tiêu chí | Real-time | Batch | Period-close snapshot |
|---|---|---|---|
| Mục tiêu | Phản ứng nhanh với thay đổi | Xử lý tập dữ liệu theo đợt | Lưu trạng thái tại mốc kiểm soát |
| Độ trễ | Rất thấp hoặc theo freshness SLA | Theo lịch/cửa sổ | Sau cutoff và quy trình chốt |
| Tính cập nhật | Liên tục | Theo từng lần chạy | Cố định theo version |
| Tính hoàn chỉnh | Có thể còn pending/partial | Hoàn chỉnh trong phạm vi batch nếu đã đối soát | Hoàn chỉnh theo tiêu chí chốt đã duyệt |
| Cách xử lý lỗi | Retry/event handling | Reject, rerun, restart | Exception, adjustment hoặc restatement |
| Audit | Event log và trace | Batch log/control total | Snapshot metadata/sign-off |
| Phù hợp | Vận hành và cảnh báo | Tác vụ khối lượng lớn | Báo cáo kỳ và kiểm toán |
| Rủi ro chính | Trạng thái tạm bị hiểu là cuối | Batch trễ hoặc thiếu dòng | Snapshot sai phạm vi hoặc bị ghi đè |
| Chi phí | Hạ tầng và vận hành liên tục | Tối ưu theo cửa sổ | Lưu trữ, quản trị version và sign-off |

Không có chế độ nào tốt nhất cho mọi báo cáo. Chế độ phù hợp phụ thuộc quyết định cần hỗ trợ, độ trễ chấp nhận được, yêu cầu audit và cách nghiệp vụ định nghĩa trạng thái hoàn tất.

## 7. Chọn chế độ theo loại báo cáo

### 7.1. Báo cáo tác nghiệp

Báo cáo cần hỗ trợ hành động tức thời thường dùng real-time hoặc near-real-time:
- Đơn chờ xác nhận.
- Tồn khả dụng và đơn đã giữ hàng.
- Queue giao dịch lỗi.
- Trạng thái payment inquiry.
- Tiến độ sản xuất.
- Shipment đang vận chuyển.

Các báo cáo này phải hiển thị freshness timestamp, trạng thái dữ liệu và cảnh báo khi nguồn không cập nhật.

### 7.2. Báo cáo quản trị trong ngày

Báo cáo doanh số trong ngày, năng suất kho, backlog mua hàng hoặc chi phí tạm tính có thể dùng near-real-time hoặc batch thường xuyên. Cần nêu rõ đây là số liệu tạm tính, có thể thay đổi khi chứng từ được post, đảo hoặc điều chỉnh.

### 7.3. Báo cáo tài chính và đóng kỳ

Báo cáo trial balance, P&L, balance sheet, aging, inventory valuation và fixed asset register cần dùng dữ liệu đã ghi sổ và kiểm soát theo kỳ. Thông thường cần batch cuối kỳ, đối soát subledger/GL và snapshot được phê duyệt.

Không lấy trực tiếp một dashboard vận hành làm số liệu chính thức nếu nó bao gồm giao dịch pending, dữ liệu chưa post hoặc nhiều nguồn chưa đối soát.

### 7.4. Báo cáo lịch sử và xu hướng

Data warehouse có thể tải batch định kỳ và giữ snapshot theo ngày/tháng. Nếu cần phân tích xu hướng theo cơ cấu tổ chức tại từng thời điểm, phải lưu effective date và lịch sử thay đổi master data; không áp dụng cấu trúc hiện tại lên mọi kỳ trong quá khứ.

## 8. Freshness, completeness và consistency

Ba tiêu chí này thường bị nhầm lẫn.

- **Freshness:** dữ liệu mới đến mức nào so với thời điểm nghiệp vụ.
- **Completeness:** dữ liệu trong phạm vi có đầy đủ không.
- **Consistency:** các hệ thống hoặc bảng liên quan có thống nhất theo cùng quy tắc không.

Dữ liệu có thể rất mới nhưng thiếu bản ghi; batch có thể đầy đủ về số dòng nhưng chưa nhất quán với subledger; snapshot có thể nhất quán nhưng đã cũ so với giao dịch phát sinh sau cutoff.

### 8.1. Chỉ số freshness

**Data age = thời điểm hiện tại − thời điểm sự kiện mới nhất đã xử lý.**

**Processing lag = processing time − event time.**

**Freshness SLA attainment = số lần cập nhật đạt SLA / tổng số lần cập nhật đủ điều kiện.**

Cần chọn mốc đo phù hợp. Nếu nguồn không gửi event time, chỉ có ingestion time, không thể kết luận chính xác độ trễ nghiệp vụ; cần ghi rõ giới hạn.

### 8.2. Chỉ số completeness

- Số bản ghi nhận / số bản ghi nguồn đủ điều kiện.
- Số khóa nguồn có bản ghi đích.
- Số bản ghi reject/pending.
- Số dòng chưa có mapping.
- Số tổ hợp tổ chức hoặc kỳ không được tải.

Completeness phải tính theo phạm vi và khóa nghiệp vụ. Hai tổng record count bằng nhau không chứng minh hai tập dữ liệu chứa cùng đối tượng.

### 8.3. Chỉ số consistency

- Tổng Nợ/Có theo sổ và kỳ.
- Open item khớp tài khoản kiểm soát.
- Tồn kho theo số lượng và giá trị khớp subledger/GL.
- Payment instruction khớp bank statement.
- Source-to-target mapping không có khóa mơ hồ.
- Tổng cấp tổ chức bằng tổng các đơn vị con theo cùng hierarchy.

## 9. Cutoff và cửa sổ dữ liệu

Cutoff là ranh giới thời gian dùng để xác định dữ liệu thuộc kỳ hoặc batch nào. Không có cutoff rõ, báo cáo real-time, batch và snapshot có thể sử dụng phạm vi khác nhau mà người xem không nhận ra.

### 9.1. Cutoff cần quy định

- Ngày và giờ.
- Timezone.
- Pháp nhân, sổ, plant, kho và loại giao dịch.
- Trường thời gian được dùng: event time, posting date hay transaction time.
- Trạng thái được bao gồm: posted, approved, completed, pending hay reversed.
- Cách xử lý chứng từ đang mở hoặc chưa commit.
- Lịch batch và watermark.
- Quy tắc giao dịch đến sau cutoff.
- Người phê duyệt thay đổi cutoff.

### 9.2. Ví dụ cutoff cuối tháng

Một doanh nghiệp chốt sổ tháng 06 lúc 23:59:59 giờ Việt Nam ngày 30/06. Báo cáo phải định nghĩa liệu giao dịch có event time trước cutoff nhưng posting date tháng 07 có được đưa vào số liệu tháng 06 hay không. Nếu chính sách yêu cầu chứng từ phải post vào tháng 06, giao dịch chưa post không thể tự động được tính vào sổ đã chốt chỉ vì event xảy ra trước cutoff.

### 9.3. Watermark

Watermark là mốc xác định dữ liệu đã được xử lý đến đâu. Batch incremental có thể dùng last successful timestamp, sequence number hoặc change token. Cần:
- Lưu watermark trước và sau mỗi lần chạy.
- Không nâng watermark khi batch chưa hoàn tất và đối soát.
- Có overlap window để bắt sự kiện đến muộn.
- Deduplicate theo business key/event ID.
- Có khả năng replay khoảng thời gian khi phát hiện thiếu dữ liệu.

Nếu chỉ lấy dữ liệu có timestamp lớn hơn watermark lần trước, sự kiện đến muộn với event time cũ có thể bị bỏ sót. Overlap window và cơ chế dedup giúp giảm rủi ro này.

## 10. Giao dịch đến muộn và điều chỉnh sau cutoff

Late-arriving data là dữ liệu nghiệp vụ xảy ra trước mốc báo cáo nhưng được gửi, ghi nhận hoặc xử lý sau mốc đó. Đây là tình huống thường gặp khi nhà máy mất mạng, ngân hàng trả kết quả trễ, chứng từ vận chuyển về chậm hoặc batch bị backlog.

### 10.1. Phân loại

- Late event: sự kiện xảy ra trước cutoff nhưng đến sau.
- Late posting: chứng từ được post sau cutoff.
- Late master change: thay đổi master có hiệu lực từ trước nhưng được ghi nhận muộn.
- Correction/reversal: điều chỉnh hoặc đảo giao dịch đã ghi nhận.
- Backdated posting: chứng từ post vào kỳ trước theo quyền và chính sách được phép.

### 10.2. Cách xử lý

Tùy chính sách:
- Đưa vào kỳ hiện tại và ghi chú tác động tới kỳ trước.
- Mở lại kỳ trước theo thẩm quyền và quy trình kiểm soát.
- Tạo adjustment hoặc restatement.
- Giữ snapshot cũ và phát hành snapshot điều chỉnh mới.
- Đưa vào exception nếu thiếu bằng chứng hoặc vượt ngưỡng trọng yếu.

Không tự động sửa snapshot đã phê duyệt khi một giao dịch đến muộn. Phải có quyết định của controller, lý do, impact analysis và audit trail.

### 10.3. Late-arriving dimensions

Một giao dịch có thể đến trước khi dimension hoặc master mapping đã sẵn sàng. Ví dụ, sales order được tải vào data warehouse nhưng mapping sales region chưa có. Có thể giữ bản ghi ở trạng thái pending dimension, dùng unknown member theo quy tắc phân tích hoặc chờ dimension đến; nhưng không được âm thầm gán vào một khu vực sai.

## 11. Thiết kế batch và kiểm soát chạy lại

Batch cần có trạng thái rõ: Scheduled, Running, Completed, Completed with rejects, Failed, Cancelled hoặc Reconciled. Một batch Completed về kỹ thuật có thể vẫn còn reject hoặc mismatch nghiệp vụ.

### 11.1. Vòng đời batch

1. Schedule/trigger.
2. Xác nhận input và watermark.
3. Extract dữ liệu.
4. Validate schema và business rules.
5. Transform/map.
6. Load vào đích.
7. Ghi log accepted/rejected.
8. Tính control total.
9. Reconcile nguồn–đích.
10. Đóng batch hoặc mở exception.

### 11.2. Kiểm soát batch

- Batch ID và run ID riêng biệt.
- File name và checksum.
- Record count và distinct key count.
- Tổng tiền theo currency, tổng quantity theo UoM.
- Số bản ghi bị reject và lý do.
- Source/target document ID.
- Watermark và thời gian chạy.
- Mapping/schema version.
- Người vận hành và người kiểm tra.

### 11.3. Restart và rerun

Phân biệt restart job từ checkpoint với rerun dữ liệu. Restart tiếp tục từ vị trí xử lý đã lưu; rerun có thể đọc lại dữ liệu cũ. Cả hai cần idempotency và kiểm tra trạng thái đích.

Không xóa hoặc ghi đè batch history. Nếu cần chạy lại sau sửa lỗi, tạo run ID mới liên kết với batch gốc, ghi lý do và giữ kết quả trước/sau.

## 12. Thiết kế snapshot chốt kỳ

Snapshot chính thức phải có hợp đồng dữ liệu và quy trình phê duyệt.

### 12.1. Metadata bắt buộc

| Trường | Ý nghĩa |
|---|---|
| Snapshot ID | Mã duy nhất |
| Period | Kỳ báo cáo |
| Entity/ledger/scope | Phạm vi pháp nhân và sổ |
| Cutoff timestamp/timezone | Mốc chốt |
| Data as-of definition | Trường thời gian và trạng thái dùng để chọn dữ liệu |
| Created timestamp | Thời điểm tạo snapshot |
| Source systems | Các nguồn dữ liệu |
| Batch/run IDs | Các lượt batch được sử dụng |
| Mapping/schema version | Phiên bản biến đổi |
| Reconciliation status | Trạng thái đối soát |
| Approval status | Draft, reviewed, approved, restated |
| Approved by/time | Người duyệt và thời điểm |
| Content hash/checksum | Dấu kiểm tra tính toàn vẹn nếu áp dụng |
| Supersedes snapshot | Snapshot cũ bị thay thế bởi version mới nếu có |
| Retention classification | Chính sách lưu trữ |

### 12.2. Snapshot detail và aggregate

Snapshot aggregate lưu tổng theo tài khoản, pháp nhân hoặc dimension; snapshot detail lưu các dòng chứng từ hoặc đối tượng cần truy vết. Nhiều báo cáo cần cả hai: aggregate để trình bày nhanh, detail để drill-down và audit.

Nếu chỉ lưu aggregate, cần giữ nguồn chi tiết ở nơi khác với ID và version để có thể tái lập. Nếu chỉ lưu detail, cần bảo đảm phép tổng hợp và logic báo cáo có version để không thay đổi kết quả khi code được nâng cấp.

### 12.3. Bất biến và version

Snapshot approved nên được bảo vệ khỏi cập nhật trực tiếp. Sửa dữ liệu nguồn không làm thay đổi snapshot đã ký. Nếu có điều chỉnh:
1. Ghi nhận yêu cầu và lý do.
2. Đánh giá kỳ, số liệu và báo cáo bị ảnh hưởng.
3. Xác định có mở kỳ hay phát hành restatement.
4. Chạy lại batch/đối soát cần thiết.
5. Tạo snapshot version mới.
6. Phê duyệt và liên kết version cũ/mới.

## 13. Quy trình đóng kỳ và tạo snapshot

### Bước 1 — Xác nhận phạm vi kỳ

Chốt entity, ledger, kỳ, currency, timezone, posting date và cutoff.

### Bước 2 — Hoàn tất giao dịch nghiệp vụ

Các phòng ban hoàn tất receipt, shipment, invoice, production confirmation, expense và các chứng từ cần thiết theo lịch.

### Bước 3 — Chạy batch phụ thuộc

Chạy interface, allocation, depreciation, valuation, accrual hoặc các job theo trình tự đã được thiết kế.

### Bước 4 — Xử lý ngoại lệ

Xử lý reject, pending, mapping thiếu, giao dịch trùng, giao dịch đến muộn và các số dư chưa đối soát.

### Bước 5 — Đối chiếu subledger và GL

Kiểm tra AP, AR, Inventory, Fixed Assets, Bank, tax và các tài khoản kiểm soát với GL.

### Bước 6 — Tạo close candidate

Tạo snapshot ứng viên, lưu metadata, batch ID, watermark, control total và report version.

### Bước 7 — Review và sign-off

Controller, chủ quy trình và người có thẩm quyền xem xét chênh lệch, ngoại lệ và bằng chứng.

### Bước 8 — Phê duyệt snapshot

Đánh dấu approved, khóa version và lưu audit evidence.

### Bước 9 — Phát hành báo cáo

Báo cáo chính thức phải hiển thị period, snapshot ID, trạng thái approved/restated và thời điểm dữ liệu.

### Bước 10 — Theo dõi điều chỉnh sau chốt

Giao dịch đến muộn được xử lý theo late adjustment policy, không âm thầm sửa bản đã ký.

## 14. Đối chiếu giữa real-time, batch và snapshot

Các báo cáo có thể hiển thị số khác nhau mà không nhất thiết là lỗi, nếu chúng có mốc thời gian và trạng thái khác nhau. Tuy nhiên, mọi chênh lệch phải giải thích được.

### 14.1. Cùng một chỉ số, ba góc nhìn

Ví dụ chỉ số doanh thu:
- Real-time: đơn hàng hoặc hóa đơn đã phát sinh gần đây theo trạng thái hiện tại.
- Batch: tổng hóa đơn đã post được tải vào kho dữ liệu đến watermark của batch.
- Snapshot: doanh thu trong kỳ đã chốt theo posting date và quy tắc kế toán.

Không so trực tiếp ba giá trị nếu định nghĩa khác nhau. Cần ghi rõ source, measure, filter, time field, status và as-of time.

### 14.2. Reconciliation bridge

Một reconciliation bridge giải thích từ số liệu nguồn tới số liệu đích:
- Opening balance.
- Transactions trong kỳ.
- Late-arriving records.
- Reversal/correction.
- Mapping/rounding/FX adjustments.
- Exclusions có phê duyệt.
- Closing balance.

Bridge phải cho thấy mỗi chênh lệch có nguyên nhân và owner, không dùng một dòng “Other adjustment” không có chi tiết để làm cân tổng.

### 14.3. Kiểm tra control total

Theo từng domain, so:
- Record count và distinct business key.
- Quantity theo UoM.
- Amount theo currency.
- Debit/credit và balance.
- Entity, plant, warehouse, account, partner và dimension.
- Status counts: posted, pending, rejected, reversed.
- Watermark, batch ID và snapshot ID.

## 15. Ví dụ: cùng một ngày bán hàng qua ba chế độ dữ liệu

Giả sử ngày 30/06 có các sự kiện:
- 15:00: website tạo đơn A trị giá 100 triệu.
- 16:00: ERP xác nhận đơn A.
- 18:00: WMS giao một phần đơn A, trị giá phân bổ 60 triệu.
- 23:50: thiết bị kho ghi nhận hoàn tất giao phần còn lại 40 triệu nhưng mất kết nối.
- 00:20 ngày 01/07: sự kiện giao hàng được đồng bộ.
- 00:45 ngày 01/07: ERP ghi nhận goods issue theo quy trình.

Ba báo cáo có thể cho kết quả khác nhau:
- Dashboard vận hành lúc 23:55 ngày 30/06 hiển thị 60 triệu đã giao trong ERP và 40 triệu đang chờ đồng bộ.
- Batch lúc 01:00 ngày 01/07 có thể tải sự kiện muộn, ghi nhận 100 triệu giao hàng theo trạng thái được ERP chấp nhận.
- Snapshot chốt kỳ tháng 06 chỉ bao gồm phần được ghi nhận theo chính sách cutoff và posting date đã phê duyệt. Nếu 40 triệu được post tháng 07, không tự động đưa vào snapshot tháng 06 chỉ vì thiết bị ghi event trước nửa đêm.

Điều quan trọng là báo cáo phải công bố định nghĩa. Nếu doanh nghiệp dùng event date để báo cáo giao hàng vận hành và posting date để báo cáo kế toán, cả hai có thể đúng theo mục đích riêng.

## 16. Data lineage và khả năng tái lập

Một số liệu báo cáo đáng tin cậy phải truy được từ chỉ số tới bản ghi nguồn và quy tắc xử lý.

### 16.1. Lineage tối thiểu

- Source system và source object.
- Source record ID hoặc business key.
- Event time và recorded time.
- Batch/run ID hoặc event ID.
- Transformation/mapping version.
- Target record/document ID.
- Report model/query version.
- Snapshot ID nếu là báo cáo chốt.
- Người phê duyệt và audit reference.

### 16.2. Reproducibility

Muốn tái lập một báo cáo kỳ trước, cần biết:
- Dữ liệu nguồn nào đã được sử dụng.
- Snapshot hoặc watermark nào.
- Mapping và hierarchy version nào.
- Quy tắc tính chỉ số và filter nào.
- Có late adjustment/restatement hay không.
- Báo cáo đang xem là bản approved hay bản hiện hành.

Nếu chạy lại cùng dữ liệu nhưng dùng mapping hoặc code mới, kết quả có thể khác. Vì vậy, cần version hóa logic và giữ snapshot đã phê duyệt.

## 17. Quản trị dữ liệu và phân quyền báo cáo

Không phải người dùng nào cũng được xem mọi dữ liệu real-time hoặc snapshot. Báo cáo phải tuân thủ quyền theo pháp nhân, đơn vị, tài khoản và mức độ nhạy cảm.

### 17.1. Phân quyền theo chế độ dữ liệu

- Real-time operational dashboard có thể hiển thị dữ liệu chi tiết cần thiết cho tác nghiệp.
- Batch monitoring có thể hiển thị lỗi, payload reference và trạng thái kỹ thuật cho đội vận hành.
- Period-close snapshot có thể chứa số liệu tài chính đã phê duyệt, cần quyền theo pháp nhân và vai trò.
- Dữ liệu nhân sự, ngân hàng, khách hàng và thông tin cá nhân phải được giới hạn theo chính sách.

### 17.2. Masking và export

Ẩn dữ liệu nhạy cảm theo vai trò; hạn chế export; ghi audit cho download; không đưa dữ liệu production chưa mask vào môi trường thử. Snapshot bất biến cũng phải có kiểm soát truy cập và retention.

## 18. Hiệu năng, lưu trữ và chi phí

Chế độ dữ liệu ảnh hưởng tới kiến trúc và chi phí:
- Real-time cần runtime hoạt động liên tục, monitoring và xử lý dependency.
- Batch cần compute theo cửa sổ, storage staging, log và khả năng rerun.
- Snapshot cần lưu trữ version, metadata, detail/aggregate và bằng chứng audit.

Không nên triển khai real-time cho mọi báo cáo nếu người dùng chỉ cần số liệu mỗi sáng. Ngược lại, batch một lần/ngày có thể không phù hợp cho điều phối tồn kho trong ngày. Snapshot không nên được tạo liên tục nếu không có nhu cầu và chính sách lưu trữ rõ.

Cần đánh giá:
- Tần suất và số lượng thay đổi.
- Kích thước dữ liệu và thời gian lưu.
- Tải truy vấn đồng thời.
- Tác động tới hệ thống ERP giao dịch.
- Chi phí integration platform/data warehouse.
- Backup, restore và retention.
- Khả năng truy vấn lịch sử và tái lập.

## 19. Chỉ số vận hành và chất lượng báo cáo

| KPI | Cách đo | Mục đích |
|---|---|---|
| Data freshness | Thời điểm hiện tại trừ event/record time mới nhất đã xử lý | Độ mới |
| Processing lag | Processing time trừ event time | Độ trễ xử lý |
| Batch on-time completion | Batch hoàn tất đúng lịch / batch đến hạn | Độ tin cậy lịch |
| Batch success with reconciliation | Batch pass cả kỹ thuật và đối soát / batch chạy | Chất lượng batch |
| Completeness rate | Bản ghi nguồn đủ điều kiện có kết quả đích / tổng nguồn đủ điều kiện | Độ đầy đủ |
| Reject rate | Bản ghi reject / bản ghi nhận | Chất lượng đầu vào |
| Late-arrival rate | Bản ghi đến sau watermark/cutoff / tổng bản ghi | Mức độ dữ liệu đến muộn |
| Snapshot approval lead time | Thời gian từ close candidate đến approval | Hiệu quả đóng kỳ |
| Restatement count | Số snapshot phải phát hành lại | Chất lượng chốt |
| Reconciliation variance | Chênh lệch theo count, amount, quantity và tổ chức | Tính nhất quán |

KPI cần có công thức, mẫu số, phạm vi, timezone, owner và nguồn đo. Không đánh giá freshness chỉ bằng thời điểm job kết thúc nếu job không xử lý hết dữ liệu nguồn.

## 20. Kiểm thử SIT/UAT cho ba chế độ dữ liệu

| Test ID | Chế độ | Kịch bản | Kết quả mong đợi |
|---|---|---|---|
| RPT-RT-01 | Real-time | Event hợp lệ được phát | Dashboard cập nhật trong freshness SLA |
| RPT-RT-02 | Real-time | Event bị lặp | Chỉ một hiệu ứng nghiệp vụ |
| RPT-RT-03 | Real-time | Consumer tạm dừng | Event được giữ, xử lý sau phục hồi |
| RPT-RT-04 | Real-time | Event đến sai thứ tự | State validation phát hiện và xử lý đúng |
| RPT-BAT-01 | Batch | Batch đủ dữ liệu | Count/amount/quantity khớp |
| RPT-BAT-02 | Batch | Một số dòng reject | Reject được báo cáo, không bị tính là thành công |
| RPT-BAT-03 | Batch | Rerun cùng input | Không tạo duplicate |
| RPT-BAT-04 | Batch | Batch chạy qua watermark | Không mất hoặc bỏ sót event đến muộn |
| RPT-SNP-01 | Snapshot | Tạo snapshot tại cutoff | Metadata, scope và as-of time chính xác |
| RPT-SNP-02 | Snapshot | Dữ liệu nguồn thay đổi sau chốt | Snapshot approved không đổi |
| RPT-SNP-03 | Snapshot | Phát hành restatement | Version mới liên kết bản cũ và có approval |
| RPT-TIME-01 | Thời gian | Event time trước cutoff, processing sau cutoff | Áp dụng đúng policy |
| RPT-TIME-02 | Thời gian | Timezone khác nhau | Chuyển đổi theo timezone chuẩn |
| RPT-REC-01 | Đối soát | Tổng toàn cục bằng nhưng sai entity | Control theo entity fail |
| RPT-REC-02 | Đối soát | Subledger không khớp GL | Close gate fail |
| RPT-SEC-01 | Bảo mật | User ngoài scope truy cập snapshot | Bị từ chối và ghi audit |

### 20.1. Tiêu chí nghiệm thu

- Freshness SLA được đo từ event/record time đúng định nghĩa.
- Batch có run history, control total và exception register.
- Rerun an toàn, không tạo giao dịch trùng.
- Snapshot có cutoff, timezone, scope, version và approval.
- Late-arriving data được xử lý theo policy.
- Subledger/GL và các tổng tổ chức được đối soát.
- Báo cáo hiển thị trạng thái preliminary/approved/restated.
- Người dùng có quyền đúng phạm vi.

## 21. Tình huống thực hành: báo cáo doanh thu và tồn kho cuối tháng

**Bối cảnh giả định:** Công ty phân phối VN01 dùng ERP, website, WMS và data warehouse. Tháng 06/2026, controller cần báo cáo chính thức doanh thu và tồn kho; trưởng kinh doanh cần dashboard trong ngày; trưởng kho cần theo dõi số lượng gần thời gian thực.

Dữ kiện:
- Dashboard lúc 23:55 ngày 30/06 hiển thị 12,4 tỷ đồng doanh thu đã post trong ERP.
- Website có đơn 0,8 tỷ đã gửi nhưng còn trạng thái pending ERP confirmation.
- WMS có 200 chiếc đã pick; ERP chưa ghi goods issue do interface đang chờ.
- Batch doanh thu chạy lúc 00:30 ngày 01/07 tải thêm 0,5 tỷ đồng hóa đơn có posting date 01/07.
- Một giao dịch 0,3 tỷ có event time 30/06 lúc 23:50 nhưng ERP post lúc 01/07 00:45.
- Snapshot close candidate được tạo lúc 02:00 ngày 01/07, sau batch và đối soát ban đầu.
- Controller chưa phê duyệt snapshot.

### Câu hỏi

1. Vì sao dashboard 12,4 tỷ không nhất thiết bằng số doanh thu trong snapshot tháng 06?
2. Đơn website 0,8 tỷ pending ERP confirmation có được tính là doanh thu đã post không?
3. 200 chiếc đã pick nhưng chưa goods issue cần hiển thị thế nào?
4. Batch 00:30 tải 0,5 tỷ có posting date 01/07 nên thuộc kỳ nào theo posting date?
5. Giao dịch 0,3 tỷ có event time 30/06 nhưng posting time 01/07 cần xử lý ra sao?
6. Snapshot close candidate lúc 02:00 đã là số liệu chính thức chưa?
7. Những đối soát nào cần hoàn thành trước khi controller ký?
8. Nếu phát hiện một hóa đơn tháng 06 bị thiếu sau khi snapshot approved, xử lý thế nào?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Dashboard được chụp lúc 23:55, phản ánh trạng thái ERP đã post tới thời điểm đó. Snapshot dùng cutoff, batch, posting date, đối soát và các quy tắc chốt kỳ; hai báo cáo khác thời điểm và có thể khác phạm vi.
2. Không. Đơn mới pending xác nhận ERP chưa phải doanh thu đã post. Có thể hiển thị trong pipeline hoặc order backlog với trạng thái riêng.
3. Hiển thị là picked/pending goods issue; không cộng vào số lượng đã ghi giảm tồn trong ERP cho tới khi có xác nhận theo quy trình. Cần đối chiếu WMS event và ERP material document sau khi interface phục hồi.
4. Theo posting date 01/07, khoản này thuộc kỳ tháng 07, trừ khi chính sách kế toán và quy trình điều chỉnh kỳ quy định khác.
5. Kiểm tra event evidence, chính sách cutoff và posting date. Không tự đưa vào tháng 06 chỉ vì event time trước nửa đêm. Nếu cần điều chỉnh kỳ, controller quyết định theo quy trình và lưu bằng chứng.
6. Chưa. Close candidate mới là bản ứng viên; cần đối soát, review, sign-off và trạng thái approved.
7. Đối chiếu sales invoice với GL, AR/subledger, tax; WMS/ERP inventory quantity và value; batch count/reject; giao dịch pending/late; entity, currency, posting date và cutoff.
8. Không sửa trực tiếp snapshot approved. Mở incident/adjustment, đánh giá trọng yếu và tác động, xin phê duyệt mở kỳ hoặc restatement, tạo snapshot version mới và liên kết bản cũ.

</details>

## 22. Checklist nghiệm thu yêu cầu báo cáo theo thời gian

1. **Mục đích báo cáo rõ:** quyết định vận hành, quản trị hay báo cáo chính thức.
2. **Chế độ dữ liệu được chọn:** real-time, near-real-time, batch hoặc snapshot có lý do.
3. **Freshness SLA được định nghĩa:** event time, recorded time và processing lag.
4. **Timezone và cutoff thống nhất:** pháp nhân, sổ, kỳ và lịch làm việc.
5. **Data contract rõ:** schema, semantics, trạng thái và đơn vị.
6. **Batch được quản trị:** ID, watermark, control total, reject, rerun và audit.
7. **Snapshot có metadata:** ID, scope, as-of, source, version và approval.
8. **Late-arriving policy được duyệt:** xử lý kỳ hiện tại, mở kỳ hoặc restatement.
9. **Đối soát đầy đủ:** count, amount, quantity, entity, subledger và GL.
10. **Lineage truy vết được:** source key, target ID, mapping version và report version.
11. **Bảo mật phù hợp:** quyền xem real-time, batch log và snapshot theo vai trò.
12. **Hiển thị trạng thái:** preliminary, pending, approved hoặc restated.
13. **Kiểm thử đủ nhánh:** duplicate, outage, late event, rerun, timezone và restatement.
14. **Vận hành có owner:** lịch batch, cảnh báo freshness, exception và escalation.
15. **Sign-off đúng thẩm quyền:** process owner, data owner, controller và IT/operations.

Việc phân biệt real-time, batch và ảnh chụp chốt kỳ giúp người dùng hiểu một con số đang phản ánh trạng thái nào và có thể dùng cho quyết định gì. Real-time hỗ trợ phản ứng nhanh; batch xử lý tập dữ liệu theo lịch với control total; snapshot lưu số liệu tại một mốc đã kiểm soát và phê duyệt. Khi mỗi báo cáo công bố rõ as-of time, cutoff, trạng thái, lineage và quy tắc late data, các phòng ban có thể sử dụng cùng một hệ thống mà không nhầm số liệu tác nghiệp với số liệu đã chốt.

