# Đối chiếu hai khoảng hiệu lực của cùng nhân viên với phân bổ chi phí lương và bút toán hồi tố

## 1. Một người, hai khoảng phân công và nhiều mốc thời gian

Khi một nhân viên chuyển đơn vị giữa kỳ, không thể đối chiếu chi phí lương chỉ bằng trạng thái hiện tại. Cùng một người có thể có hai khoảng phân công, nhiều dòng chi phí và một khoản bổ sung được phát hiện sau khi bảng lương gốc đã khóa. Người đối chiếu phải nối đúng danh tính, ngày hiệu lực, đầu vào công, kết quả tính lương và bút toán.

Bài học dùng HR-07 để giải thích đường truy từ NV-07/A và NV-07/B đến TS-A/TS-B, L-07, các chứng từ JL-07-A/B, rồi từ OT-07 đến RET-07 và JL-RET-07. Phần thanh toán chỉ được dùng để phân biệt chi phí, khoản phải trả và tiền ra. Phần quyền giúp xác định ai được xác nhận lịch sử và ai không còn được sửa hồ sơ hiện tại.

Sau bài học, người học cần làm được các việc:

- Đọc hai khoảng hiệu lực mà không tạo thêm một nhân viên.
- Phân biệt ngày quyết định, ngày làm việc, ngày xử lý và kỳ ghi sổ.
- Giải thích được chi phí 4.400.000 tại CC-A và 5.300.000 tại CC-B.
- Giữ L-07 đã khóa, chỉ ghi phần chênh 150.000 về CC-A theo ngày 14/07.
- Đối chiếu báo cáo theo kỳ ghi sổ với báo cáo theo tháng làm việc.
- Xác định bằng chứng để sửa MAP-07, gửi bù và bỏ chặn.
- Kiểm replay ở mức nghiệp vụ, bao gồm chi phí và thanh toán.

SAP Payroll hỗ trợ chia kỳ thành các phần để tính lương khi có thay đổi liên quan trong kỳ. Các split và partial periods là công cụ truy kết quả trong những triển khai payroll tương ứng; cách hiện thực cụ thể phụ thuộc giải pháp, release, country version và schema. [SAP – Partial Period Remuneration](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7c34f095ebc426796540c2f47e15046/353ac2531bb9b44ce10000000a174cb4.html)

## 2. Phạm vi dữ kiện HR-07

### 2.1. Điều kiện của ca

Công ty giả lập NS01, giờ Việt Nam, tiền VND. Các mức tiền và cách hạch toán chỉ phục vụ kiểm thử. Bỏ qua thuế, bảo hiểm và những khoản không được cung cấp. Không dùng hồ sơ hoặc thông tin ngân hàng thật.

NV-07 vào làm ngày 01/07/2026 theo TD-07, login U-07. Quyết định DC-07 được duyệt ngày 13/07 nhưng có hiệu lực từ **00:00 ngày 16/07**. A dùng CC-A, B dùng CC-B, cả hai thuộc NS01.

| Khóa phân công logic | Từ ngày | Đến hết ngày | Đơn vị | Cost center | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Một nhân viên có hai bản ghi phân công. Nhập lại TD-07 hoặc DC-07 cùng mã và nội dung vẫn chỉ có một nhân viên. QL-A/QL-B là người duyệt công theo dữ kiện, không tự được suy là line manager trong mọi hệ thống.

### 2.2. Những technical keys chưa được cung cấp

NV-07, CC-A, L-07 và JL-RET-07 là nhãn nghiệp vụ của ca. Ca không cung cấp PERNR, person external ID, employment ID, BP, controlling area, technical company code hoặc số tài khoản G/L thực tế.

Vì vậy bảng học tập phải có chỗ “cần xác nhận” cho technical keys. Không tự lấy U-07 làm PERNR hoặc BP, không lấy NS01 làm controlling area và không tự đặt account number rồi gọi là chuẩn SAP.

Một kết luận mapping logic có thể dựa vào nhãn của ca. Một kết luận runtime sẵn sàng vận hành cần khóa kỹ thuật thật, context, cấu hình được triển khai và readback thật. Hai loại kết luận không đồng nhất.

## 3. Chia bài toán thành bốn lớp dữ liệu

Một dòng “NV-07 → B → CC-B” không đủ diễn tả lịch sử, nguồn công và bút toán. Cần tách ít nhất bốn lớp:

| Lớp | Câu hỏi | Dữ liệu HR-07 |
|---|---|---|
| Danh tính | Đây là ai, khóa nào ổn định? | NV-07, liên hệ với login U-07 |
| Phân công hiệu lực | Ngày đó thuộc đâu? | NV-07/A và NV-07/B |
| Giao dịch nguồn | Công hoặc khoản nào phát sinh? | TS-A, TS-B, OT-07 |
| Kết quả nghiệp vụ | Đã tính, ghi sổ và chi như thế nào? | L-07, RET-07, journals, payments |

Danh tính nối các lớp nhưng không thay ngày hiệu lực. Ngày hiệu lực chọn phân công nhưng không tự chứng minh số tiền đã tính đúng. Chứng từ đúng tổng chưa chứng minh phân bổ cost center đúng. Một payment đúng người cũng chưa chứng minh expense đúng nơi chịu phí.

Sơ đồ khái niệm:

~~~mermaid
flowchart LR
  I[Một danh tính NV-07] --> A[Hai khoảng A và B]
  A --> T[Đầu vào công theo ngày]
  T --> P[L-07 và RET-07]
  P --> J[Chứng từ chi phí và phải trả]
  P --> C[Tệp chi cho một người]
  J --> R[Đối chiếu theo kỳ và theo tháng công]
  C --> B[Kết quả thanh toán]
~~~

Sơ đồ thể hiện đường truy vết, không bắt buộc mọi môi trường dùng cùng ứng dụng hoặc interface. Nếu payroll ở ngoài S/4HANA, vẫn cần bridge từ kết quả payroll đến FI/CO. Nếu dùng SAP HCM Payroll hoặc Employee Central Payroll, cần đọc các structures và posting results được giải pháp cung cấp.

## 4. Identity, assignment và business event

### 4.1. Một người không đồng nghĩa một dòng dữ liệu

NV-07/A và NV-07/B là khóa phân công của ca. Chúng không tự là hai employee IDs, hai employments hoặc hai người nhận lương. Một người có thể xuất hiện nhiều dòng trong dataset lịch sử.

U-07 là login. Tài khoản truy cập, định danh nhân viên, personnel number và BP thuộc những miền khóa khác nhau. Bảng identity mapping nên ghi system, client hoặc tenant, loại đối tượng, source key, target key và nguồn xác nhận.

| Loại tham chiếu | Ví dụ | Vai trò |
|---|---|---|
| Business identity | NV-07 | Nhận diện cùng người |
| Login | U-07 | Kiểm truy cập và thao tác |
| Assignment key | NV-07/A, NV-07/B | Nhận diện khoảng phân công |
| Business decision | TD-07, DC-07 | Nhận diện quyết định |
| Time input | TS-A, TS-B, OT-07 | Nhận diện nguồn giờ và khoản |
| Payroll result reference | L-07, RET-07 | Nối kết quả tính |
| Journal/payment reference | JL-07-A, BK-RET-07 | Nối kết quả kế toán và tiền |

Không gộp người chỉ theo họ tên. Không tạo người mới để giải quyết một lỗi cost center. Không xóa mapping khi nhân viên nghỉ việc vì lịch sử cần phục vụ truy chứng từ.

### 4.2. Business reference khác message ID

TD-07, DC-07 và OT-07 là business references. Message ID, correlation ID, run ID và attempt ID dùng theo dõi lần truyền hoặc xử lý.

Một message ID mới không tự tạo nghiệp vụ mới. Replay DC-07 cùng mã và nội dung phải giữ một người và timeline đúng. Nếu nội dung thực sự được sửa, cần chính sách version/correction rõ; không coi mọi payload khác nhau cùng reference là duplicate hoặc tự ghi đè im lặng.

Sau timeout, chưa thể biết chắc đích chưa ghi. Trước retry cần tra trạng thái theo business reference, identity mapping, application result và side effects. Không đổi source ID để ép tạo mới khi kết quả lần trước chưa rõ.

## 5. Kiểm hai khoảng hiệu lực

### 5.1. Ngày kết thúc bao gồm và mốc kết thúc loại trừ

Theo dữ kiện, A kéo dài đến hết 15/07 và B bắt đầu 16/07. Để kiểm theo timestamp có thể dùng khoảng nửa mở:

~~~text
A = [01/07/2026 00:00, 16/07/2026 00:00)
B = [16/07/2026 00:00, 01/09/2026 00:00)
~~~

Dấu ngoặc vuông ở đầu nghĩa bao gồm thời điểm bắt đầu; ngoặc tròn cuối nghĩa loại trừ thời điểm kết thúc. Mốc kết thúc A trùng mốc bắt đầu B, nên hai khoảng liên tục.

Nếu ứng dụng lưu end date bao gồm cả ngày, phải chuyển đổi đúng trước khi so. Không cộng hoặc trừ ngày một cách máy móc giữa những API có quy ước khác.

### 5.2. Phê duyệt ngày 13/07 không làm B có hiệu lực từ 13/07

DC-07 được phê duyệt sớm để chuẩn bị cho 16/07. Extract đưa B bắt đầu 13/07 nhầm approval date với effective date.

Extract giữ A đến hết 16/07 trong khi B bắt đầu 16/07 tạo overlap. Extract kết thúc A ngày 14/07 và B bắt đầu 16/07 tạo gap ngày 15/07. Cả hai có thể gây sai headcount, quyền hoặc chi phí.

Cần đọc các mốc:

| Mốc đọc | Kết quả mong đợi |
|---|---|
| 01/07 | A, CC-A, cùng NV-07 |
| 15/07 | A, CC-A |
| 16/07 lúc 00:00 | B, CC-B |
| 31/07 | B, CC-B |
| 31/08 | B trong phạm vi đã cho |
| 01/09, nhánh TV-07 riêng | Không còn quyền đăng nhập/giao dịch của U-07 |

Current record ngày 31/07 là B không đủ nghiệm thu. Một timeline B bắt đầu sai từ 13/07 vẫn có current record B ở ngày 31/07. Phải đọc lịch sử và kiểm biên.

### 5.3. Hiệu lực và thời điểm xử lý phải được lưu riêng

| Mốc | Ý nghĩa trong ca |
|---|---|
| 13/07 | DC-07 được duyệt |
| 16/07 00:00 | Điều chuyển bắt đầu có hiệu lực |
| 31/07 18:00 | Bảng công đầu tiên được duyệt |
| 14/07 | Ngày làm việc của OT-07 |
| 05/08 | QL-A xác nhận OT-07 bị sót |
| 06/08 | HR duyệt hồi tố và ghi phần chênh |
| 07/08 | Thanh toán phần hồi tố |

Ngày công trả lời “phân công nào chịu phí?”. Ngày xử lý cho biết lúc nào dữ liệu được xử lý. Ngày ghi sổ cho biết kỳ kế toán. Giữ cả ba tránh việc dùng current assignment để thay lịch sử.

## 6. Các bảng mapping và bảng nối tối thiểu

### 6.1. Identity map

| Source reference | Target cần xác nhận | Kiểm soát |
|---|---|---|
| NV-07 | Employee/workforce key thực | Một người xuyên suốt |
| U-07 | User đích thực | Login không tự là PERNR/BP |
| TD-07/DC-07 | Event references tương ứng | Replay không thêm người |

### 6.2. Organization and cost map

| Nhãn nguồn | Đối tượng cần resolve | Context và validity |
|---|---|---|
| A | Đơn vị A, CC-A đích | System/client, company và controlling context thật |
| B | Đơn vị B, CC-B đích | Context thật, hợp lệ cho khoảng B |
| NS01 | Company code kỹ thuật | Phải được xác nhận; không suy là controlling area |

A/B cùng NS01 không làm điều chuyển này tự trở thành company code transfer. Không đổi company code để giúp CC-B được nhận.

Một cost center local key có thể cần controlling area mới duy nhất. Ví dụ độc lập: local key 0000007100 tồn tại trong C001 và C002. Nhãn nguồn chưa có mapping được duyệt thì không được chọn record đầu tiên. Cũng không tự ghép NS01 vào khóa vì NS01 chỉ là nhãn công ty đã biết.

### 6.3. Effective assignment map

| Employee | Start | End bao gồm | Unit | Cost center | Source decision |
|---|---|---|---|---|---|
| NV-07 | 01/07 | 15/07 | A | CC-A | TD-07 |
| NV-07 | 16/07 | 31/08 | B | CC-B | DC-07 |

### 6.4. Transaction bridge

| Input | Ngày hoặc phần kỳ | Assignment cần chọn | Output |
|---|---|---|---|
| TS-A | Công và phép thuộc A | NV-07/A, CC-A | L-07, JL-07-A |
| TS-B | Công, OT và phụ cấp thuộc B | NV-07/B, CC-B | L-07, JL-07-B |
| OT-07 | Ngày làm 14/07 | NV-07/A, CC-A | RET-07, JL-RET-07 |
| ADV-07 | Tạm ứng 10/07 | Cùng employee NV-07 | OFF-07, khoản còn phải trả |
| CHI-07 | Một người nhận | NV-07 | BK-07 |
| CHI-RET-07 | Một người nhận bổ sung | Cùng NV-07 | BK-RET-07 |

Bảng nối tránh join toàn bộ lịch sử assignment với toàn bộ payroll theo mỗi employee ID. Một transaction có ngày gốc phải chọn đúng interval hoặc dùng snapshot/reference đã được thiết kế.

## 7. Nguồn account assignment cần được giải thích

Cost center trong payroll result không nhất thiết chỉ đến từ master hiện tại. Nó có thể liên quan organizational assignment, cost distribution hoặc assignment cụ thể từ đầu vào. Người đối chiếu cần biết field nguồn, partial period và rule ưu tiên.

SAP nêu rằng dữ liệu assignment phục vụ posting có thể đến từ organizational assignment, cost distribution và các infotype về thời gian hoặc thu nhập. Khi một nguồn cụ thể cung cấp account assignment, nó có thể được dùng trong phạm vi wage type liên quan thay cho assignment mặc định. [SAP – Posting-Relevant Information from Master Data, Time Data and Organizational Management](https://help.sap.com/docs/ERP_HCM/e09772d353c6445c8cef2d8cbff5c0b0/b418dd5321e8424de10000000a174cb4.html)

Với HR-07, căn cứ đã rõ: TS-A thuộc CC-A, TS-B thuộc CC-B, phép 09/07 thuộc A, OT ban đầu 21/07 thuộc B, allowance 200.000 thuộc B và OT-07 ngày 14/07 thuộc A. Không thay các căn cứ này bằng ngày chạy payroll.

Trong triển khai thật, cần điền:

- input hoặc wage type đang xét;
- field và source cung cấp account assignment;
- ngày hoặc partial period;
- rule ưu tiên giữa assignment mặc định và assignment cụ thể;
- resolved cost center cùng technical context;
- payroll result và posting reference đầu ra.

Một mặc định có thể hợp lệ trong một trường hợp nhưng không được dùng để che giá trị không resolve được. Khi cost center thiếu, phải tạo ngoại lệ theo giải pháp thay vì đẩy toàn bộ chi phí vào nơi cũ.

## 8. MAP-07: giữ chặn đến khi timeline được đọc lại

Đích chưa có CC-B khi nhận DC-07. Mã MAP-07 là reference ngoại lệ nghiệp vụ của ca, không phải thông báo chuẩn có sẵn ở mọi tenant.

Chuỗi xử lý bắt buộc:

1. Ghi MAP-07 gắn với NV-07 và DC-07.
2. Chặn chốt lương cho riêng hồ sơ NV-07.
3. Xác định key và context CC-B thực tế còn thiếu.
4. Đồng bộ CC-B từ nguồn có thẩm quyền.
5. Xác minh master đích hợp lệ cho khoảng B.
6. Kiểm mapping source–target và gửi bù DC-07.
7. Đọc application outcome và đọc lại A/B.
8. Kiểm một người, hai khoảng đúng, không hở/chồng.
9. HR và kế toán ký xác nhận.
10. Chỉ sau đó mới bỏ chặn.

Không đưa CC-A cho cả tháng, không tạo NV-07 mới và không đổi company code để vượt lỗi. Tổng lương có thể vẫn đúng khi dùng CC-A toàn tháng, nhưng 5.300.000 chi phí của B sẽ bị sai nơi chịu phí.

ACK middleware không thay application result và readback. SAP mô tả replication requests có trạng thái xử lý khác nhau; việc không xác định được cost center là ví dụ lỗi dữ liệu/cấu hình tại xử lý ứng dụng. [SAP – Processing and Statuses of Replication Requests](https://help.sap.com/docs/successfactors-employee-central-integration-to-business-suite/replicating-employee-master-data-and-organizational-assignments-from-employee-central-to-sap-s-4hana-on-premise/processing-and-statuses-of-replication-requests)

Nguồn master cost center phải theo kiến trúc đã chốt. Nếu S/4HANA là nơi quản trị master, không tự đổi thành HR sở hữu master chỉ vì employee message đến trước. Đồng bộ master thành công cũng chưa thay việc employee event được xử lý lại đúng.

## 9. Đối chiếu bảng công và chi phí L-07

### 9.1. Đầu vào được duyệt

Lịch giả lập là thứ Hai đến thứ Sáu, 8 giờ mỗi ngày. Giờ thường và phép có lương cùng mức 50.000 VND/giờ. Giờ làm thêm đã duyệt trả trọn 75.000 VND/giờ và nằm ngoài giờ thường. Ngày 09/07 có 8 giờ phép có lương; số dư phép đầu tháng 16 giờ và cuối tháng 8 giờ. Phụ cấp một lần 200.000 VND thuộc B. Bảng công được duyệt lúc 18:00 ngày 31/07:

| Bảng công | Assignment tại ngày công | Cost center | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp |
|---|---|---|---:|---:|---:|---:|
| TS-A | NV-07/A | CC-A | 80 | 8 | 0 | 0 |
| TS-B | NV-07/B | CC-B | 96 | 0 | 4 | 200.000 |

Bốn giờ làm thêm ban đầu diễn ra ngày 21/07 nên thuộc B. QL-A và QL-B đã duyệt phần được giao. Quyền duyệt công không tự suy ra quyền sửa hồ sơ hiện tại hoặc quyền duyệt payment.

### 9.2. Kiểm số giờ trước khi tính tiền

~~~text
Giờ thường                 = 80 + 96 = 176 giờ
Giờ phép có lương          = 8 giờ
Giờ theo lịch              = 176 + 8 = 184 giờ
Giờ làm thêm ban đầu       = 4 giờ ngoài 184 giờ
Số dư phép cuối tháng      = 16 − 8 = 8 giờ
~~~

“184 giờ theo lịch” gồm 176 giờ làm thường và 8 giờ phép. Không gọi 184 giờ là 184 giờ thực làm. Không cộng bốn giờ thêm vào 184 rồi lại trả base cho chúng. Nếu loại thời gian bị mapping sai, số tiền có thể tình cờ vẫn khớp vì phép và giờ thường cùng đơn giá, nhưng số dư phép và dữ liệu nguồn vẫn sai.

### 9.3. Tính theo assignment và input cụ thể

~~~text
CC-A = (80 + 8) × 50.000
     = 4.400.000 VND

CC-B = 96 × 50.000 + 4 × 75.000 + 200.000
     = 4.800.000 + 300.000 + 200.000
     = 5.300.000 VND

L-07 = 4.400.000 + 5.300.000
     = 9.700.000 VND
~~~

Phép ngày 09/07 thuộc A và CC-A. Giờ thêm ngày 21/07 và allowance thuộc B, CC-B.

Không chia 9.700.000 theo 15/31 và 16/31. Tỷ lệ ngày lịch không phản ánh giờ công, giờ phép, mức OT hoặc khoản phụ cấp đã giao. Cũng không dồn cả tháng về current assignment B ngày 31/07: tổng vẫn có thể đúng nhưng CC-A mất 4.400.000. Ngược lại, gán cả tháng về CC-A che 5.300.000 của B.

Một bridge chi tiết có thể đọc như sau:

| Thành phần | Reference | Căn cứ | Cost center | Chi phí |
|---|---|---|---|---:|
| Giờ thường A | TS-A | Ngày công trong khoảng A | CC-A | 4.000.000 |
| Phép có lương | TS-A, 09/07 | A có hiệu lực ngày 09/07 | CC-A | 400.000 |
| Giờ thường B | TS-B | Ngày công trong khoảng B | CC-B | 4.800.000 |
| OT ban đầu | TS-B, 21/07 | B có hiệu lực ngày 21/07 | CC-B | 300.000 |
| Allowance | TS-B, khoản 200.000 | Quy tắc của ca | CC-B | 200.000 |

### 9.4. Journal L-07

| Reference | Ngày ghi sổ | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| JL-07-A | 31/07 | Chi phí CC-A | Lương phải trả | 4.400.000 |
| JL-07-B | 31/07 | Chi phí CC-B | Lương phải trả | 5.300.000 |

Ca không cung cấp số G/L, document type hoặc posting key thật. Không tự đặt số account. Khi đọc chứng từ cần kiểm company code kỹ thuật đã mapping, account assignment, cost center, posting date, amount, currency và reference về L-07. Nếu FI summarization hợp lệ, không bắt buộc mỗi employee có một dòng; cần bridge chứng minh tổng được tạo từ đúng input.

Một mapping cost center đúng chưa chứng minh wage type hoặc symbolic account đúng. Một G/L account đúng nhưng cost center sai vẫn không đạt. Sửa bảng mapping sau khi journal đã ghi sổ không tự sửa chứng từ cũ; phải theo quy trình điều chỉnh hoặc repost được phê duyệt.

SAP mô tả posting run đánh giá payroll result, xác định account assignment và tạo posting documents; posting run có số riêng để truy vết. [SAP – Technical Sequence of Posting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/749809c7d9fa45109f25cadf78827f31/b118dd5321e8424de10000000a174cb4.html)

## 10. Tạm ứng, phải trả và dòng thanh toán

### 10.1. Cấn ADV-07

Ngày 10/07, ADV-07 ghi Nợ tạm ứng, Có tiền gửi 1.000.000. Đây là tiền ứng trước, không phải chi phí lương thêm.

Ngày 31/07, L-07 tạo expense/payable 9.700.000. OFF-07 cấn 1.000.000:

~~~text
Tạm ứng sau OFF-07       = 1.000.000 − 1.000.000 = 0
Lương phải trả sau cấn   = 9.700.000 − 1.000.000 = 8.700.000
~~~

CHI-07 có một dòng NV-07, không phải hai dòng chỉ vì chi phí có hai cost center. Các dòng allocation và dòng người nhận thanh toán là những grain khác nhau.

### 10.2. BK-07 và hồi tố

BK-07 ngày 03/08 ghi Nợ lương phải trả, Có tiền gửi 8.700.000. Biên nhận tệp hoặc ACK chưa đủ để kết luận tất toán. Cần đọc booking/payment result tương ứng.

OT-07 phát hiện thêm 2 giờ ngày 14/07. Hai giờ × 75.000 = 150.000. RET-07 và JL-RET-07 ghi phần chênh về CC-A, còn BK-RET-07 ngày 07/08 thanh toán 150.000.

| Mốc | Tạm ứng còn lại | Lương phải trả còn lại |
|---|---:|---:|
| Sau ADV-07 | 1.000.000 | 0 |
| Sau JL-07-A/B và OFF-07 | 0 | 8.700.000 |
| Sau BK-07 | 0 | 0 |
| Sau JL-RET-07 | 0 | 150.000 |
| Sau BK-RET-07 | 0 | 0 |

### 10.3. Tổng kiểm soát

~~~text
Hai tệp lương       = 8.700.000 + 150.000
                    = 8.850.000 VND

Tiền ra gồm ADV-07 = 1.000.000 + 8.700.000 + 150.000
                    = 9.850.000 VND

Chi phí cùng phạm vi
                    = 9.700.000 + 150.000
                    = 9.850.000 VND
~~~

Không cộng tạm ứng 1.000.000 thêm lần nữa vào chi phí sau hồi tố. Tạm ứng giải thích dòng tiền ra và được cấn vào payable; nó không tạo thêm expense trong ca.

PAY-LAP không được duyệt bảng hoặc phát hành lệnh chi. PAY-DUYET kiểm tra, kế toán ghi sổ, thủ quỹ lập tệp và người được ủy quyền duyệt chi độc lập. Biết đầy đủ mapping keys không tự cấp quyền hoàn tất các bước.

## 11. OT-07: hồi tố giữ ngày gốc, kỳ ghi sổ theo xử lý

### 11.1. Resolution đúng

Ngày 05/08, QL-A xác nhận OT-07 gồm 2 giờ làm ngày 14/07 bị bỏ sót. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố. NV-07 đang ở B vào ngày xử lý nhưng ngày công 14/07 thuộc A.

| Yếu tố | Giá trị |
|---|---|
| Employee | NV-07, cùng identity với L-07 |
| Business reference | OT-07 |
| Work date | 14/07/2026 |
| Assignment tại ngày công | NV-07/A |
| Cost center | CC-A |
| QL-A xác nhận | 05/08 |
| HR duyệt bổ sung | 06/08 |
| Bảng bổ sung | RET-07 |
| Amount | 2 × 75.000 = 150.000 VND |
| Kỳ ghi sổ delta | Tháng 8 |

Phương án đưa 150.000 sang CC-B vì xử lý ngày 06/08 phải bị bác. Ngày làm việc chọn assignment; ngày xử lý và ngày posting chọn kỳ ghi sổ theo quy trình được giao.

SAP mô tả retroactive accounting là việc payroll kiểm lại các kỳ quá khứ khi master hoặc time data thay đổi; phần chênh được xử lý trong lần chạy sau. [SAP – Retroactive Accounting](https://help.sap.com/docs/ERP_HCM/3ad21cfaac994d858885102b9b53ec16/493ec2531bb9b44ce10000000a174cb4.html)

SAP cũng nêu posting date của retroactive accounting thường được lấy từ current payroll period, trừ trường hợp và cấu hình đặc biệt. Vì vậy phải tách work date của ca khỏi posting period tháng 8, không tự giả định journal hồi tố ghi ngược vào tháng 7. [SAP – Posting Period and Posting Date](https://help.sap.com/docs/ERP_HCM/8fb375a863b64f54beb41d4b699c3c2d/cc18dd5321e8424de10000000a174cb4.html?version=6.17.latest)

### 11.2. Giữ L-07 đã khóa

L-07 đã khóa ở 9.700.000. RET-07 chỉ ghi delta 150.000, không chạy lại toàn bộ L-07 như nghĩa vụ mới và không sửa trực tiếp journal đã khóa.

| Reference | Ngày | Kết quả |
|---|---|---|
| RET-07 | 06/08 | Bảng bổ sung 150.000 |
| JL-RET-07 | 06/08 | Nợ chi phí CC-A, Có lương phải trả 150.000 |
| CHI-RET-07 | Theo quy trình chi bổ sung | Một dòng NV-07, 150.000 |
| BK-RET-07 | 07/08 | Nợ lương phải trả, Có tiền gửi 150.000 |

Nếu mapping chỉ còn current row B, không khôi phục A thành assignment hiện tại để tính OT-07. Cần giữ lịch sử hoặc snapshot/reference để resolve work date.

### 11.3. Hai trục báo cáo

| Góc nhìn | Kết quả |
|---|---|
| Theo kỳ ghi sổ | Tháng 7: 9.700.000; tháng 8: 150.000 |
| Theo tháng làm việc sau hồi tố | CC-A: 4.550.000; CC-B: 5.300.000 |
| Tổng cùng phạm vi | 9.850.000 |

~~~text
CC-A sau hồi tố = 4.400.000 + 150.000 = 4.550.000
CC-B sau hồi tố = 5.300.000
Tổng            = 9.850.000 VND
~~~

Không ép báo cáo tháng 7 theo posting period 9.700.000 bằng báo cáo tháng làm việc sau hồi tố 9.850.000. Hai báo cáo có trục thời gian khác. Bridge OT-07 → RET-07 → JL-RET-07 phải giải thích 150.000.

Ca không có bảng lương thường kỳ tháng 8. Không tự cộng thêm bảng đó. Nhánh TV-07 không phát sinh lương mới.

### 11.4. Advance payment và cost center

SAP có tài liệu mô tả advance payment được gán theo cost center của nhân viên trong kỳ trả advance và có thể cần retroactive payroll run khi assignment thay đổi. Trong HR-07, ADV-07 là một khoản tạm ứng 10/07, còn assignment A vẫn có hiệu lực tại ngày đó. Khi triển khai thật, cần xác định rule posting advance của country version và cấu hình cụ thể. [SAP – Advance Payment Posting to Accounting](https://help.sap.com/docs/PRODUCT_ID/cf33d6eb1bff400a8d4dc15207f843ac/4c3ce153a217424de10000000a174cb4.html)

## 12. Hồi tố trong payroll và bút toán

### 12.1. Hồi tố không phải là tạo bảng lương mới cho cùng một tháng

Khi time data của kỳ đã chạy được bổ sung, hệ thống có thể tính lại kỳ quá khứ và tạo chênh lệch ở kỳ hiện tại. Bài tập quy định RET-07 chỉ ghi delta 150.000, giữ L-07 khóa. Đây là cách trình bày kiểm soát cho ca, không phải khẳng định mọi schema SAP đều tạo một chứng từ đúng tên RET-07.

Ở một triển khai khác, payroll result có thể chứa wage types chênh lệch và posting run có thể reversal/repost theo thiết kế. Người Functional phải đọc payroll result, split indicators và posting run thật trước khi kết luận journal nào được tạo.

SAP có ví dụ retroactive accounting trong đó kết quả kỳ cũ được so sánh và phần chênh được xử lý ở kỳ sau; chi tiết tài khoản phụ thuộc cấu hình. [SAP – Example: Posting Retroactive Accounting Data](https://help.sap.com/docs/ERP_HCM/8fb375a863b64f54beb41d4b699c3c2d/c618dd5321e8424de10000000a174cb4.html)

### 12.2. Cần đọc grain của payroll result

Một payroll result có thể tách theo:

- employee và payroll period;
- work center/basic pay split;
- cost accounting split;
- absence split;
- bank transfer split;
- wage type và account assignment.

SAP mô tả cost accounting split được dùng khi account assignment của employee đổi trong payroll period, còn WPBP split liên quan thay đổi work center/basic pay. [SAP – Wage Type Split](https://help.sap.com/docs/HR_RENEWAL/f64ac74576c84b47844ec3eea8a6a1d1/76cade537187424de10000000a174cb4.html?version=1.4.latest)

Do đó, khi reviewer thấy L-07 có một tổng 9.700.000, phải tìm bridge hoặc payroll result để biết nó gồm những phần nào. Khi thấy JL-07-A/B, phải kiểm tổng và reference về cùng L-07. Khi thấy RET-07, phải kiểm đây là delta, không phải một bản full rerun bị ghi thêm.

### 12.3. Hồi tố và account assignment

Nếu assignment lịch sử được sửa, payroll có thể phải phân bổ lại phần quá khứ. Một số triển khai có thể reversal phần cũ và posting phần đúng, hoặc ghi chênh lệch theo account assignment hiện tại tùy cấu hình. Không áp dụng “luôn ghi tháng cũ” hoặc “luôn ghi cost center hiện tại” cho mọi hệ thống.

Trong ca HR-07, expected result đã quy định rõ:

- work date OT-07 = 14/07;
- assignment = A;
- cost center = CC-A;
- processing/posting month = August;
- delta = 150.000;
- L-07 không bị sửa trực tiếp.

Kết luận của bài dựa trên expected result này; khi triển khai thật, cần đối chiếu với payroll schema, retro limit, posting date configuration, account assignment logic và document flow.

## 13. Bằng chứng từ source đến journal

Một evidence pack tốt không chỉ có ảnh chụp current assignment. Nó cần:

1. TD-07 và DC-07 với decision date, effective date, version và business reference.
2. Identity mapping NV-07 cùng technical IDs đã xác nhận.
3. Timeline assignment A/B và phép kiểm biên.
4. TS-A/TS-B với ngày công, loại giờ, trạng thái duyệt và cost center.
5. L-07 với tổng và các allocation lines.
6. JL-07-A/B với posting date, company code, cost center và currency.
7. OT-07, xác nhận QL-A, HR approval và work date.
8. RET-07, JL-RET-07 và CHI-RET-07.
9. ADV-07, OFF-07, BK-07 và BK-RET-07.
10. Readback sau replay và trạng thái cuối.

Bảng trace tối thiểu:

| Nguồn | Kiểm cần làm | Đầu ra |
|---|---|---|
| TS-A | Khoảng A, 80 giờ + 8 phép | JL-07-A 4.400.000 |
| TS-B | Khoảng B, 96 giờ + OT + allowance | JL-07-B 5.300.000 |
| OT-07 | Ngày 14/07, A/CC-A | JL-RET-07 150.000 |
| L-07 | Tổng 9.700.000, đã khóa | OFF-07, BK-07 |
| RET-07 | Chỉ delta, không trùng | BK-RET-07 |
| ADV-07 | Tạm ứng 1.000.000 | OFF-07 cấn vào payable |

Nếu FI tổng hợp nhiều employee hoặc wage type vào một dòng, bridge source cần được bảo toàn ở mức được phép. Không yêu cầu một dòng FI phải luôn bằng một dòng bảng công, nhưng cần giải thích tổng và account assignment.

## 14. Quyền, truy cập và báo cáo headcount

### 14.1. Mapping đúng không cấp authorization

Ngày 15/07, U-07 được nhập yêu cầu cho A; bị từ chối khi ghi B, tự duyệt công hoặc xem lương người khác. Từ ngày 16/07, U-07 được nhập cho B, QL-B duyệt công B; U-07 không được ghi A và QL-A không được sửa hồ sơ hiện tại NV-07.

Đây là các phép kiểm quyền độc lập với phép kiểm CC-A/CC-B. CC-B tồn tại và assignment B đúng không tự làm thao tác B được phép. Ngược lại, U-07 thấy tile Fiori không chứng minh backend có scope B.

Nhánh INC-07 của ca:

- 08:10 ngày 16/07: U-07 thấy ứng dụng nhưng thao tác cho B bị từ chối vì role thiếu phạm vi B.
- Sau thay đổi được phê duyệt: thử 09:00 bằng phiên mới.
- Kết quả mong đợi: B thành công, A vẫn bị từ chối.
- Giữ cả bằng chứng trước và sau sửa.

Không đổi cost center CC-B thành CC-A để chữa lỗi quyền. Đổi mapping sẽ làm sai dữ liệu nghiệp vụ và không cấp quyền backend.

### 14.2. QL-A có thể xác nhận lịch sử nhưng không lấy lại quyền hiện tại

Ngày 05/08, QL-A xác nhận OT-07 ngày 14/07 theo nhiệm vụ cũ. Việc này không cấp lại quyền sửa hồ sơ hiện tại NV-07. Nhóm payroll được đọc OT-07 đã duyệt để chạy hồi tố, không tự sửa L-07 đã khóa hoặc duyệt tệp chi.

Nếu bản sao kiểm thử còn role A cũ, hãy tái hiện lỗi, ghi actor/time/reference, thu hồi đúng nguồn cấp quyền và thử bằng phiên mới. Cần kiểm cả role trực tiếp, role kế thừa từ group và role tổng hợp. Xóa một dòng hiển thị trên UI không đủ nếu backend vẫn còn scope.

Bảng mapping có thể chứa liên hệ U-07 với user kỹ thuật đích để truy quyền. Không chứa password, token hoặc secret. Identity map không thay role assignment và organizational authorization.

### 14.3. TV-07 và lịch sử

TV-07 hiệu lực 00:00 ngày 01/09. Thử trên bản sao riêng:

- giữ identity, assignment history và chứng từ;
- U-07 không login hoặc thực hiện giao dịch;
- người có quyền lưu trữ chỉ tra được lịch sử trong phạm vi;
- không tạo bảng lương thường kỳ mới;
- không xóa mapping để thay cho revoke authorization.

Một hệ thống nguồn ghi termination không tự chứng minh mọi app đích đã chặn. Cần kiểm từng ứng dụng trong phạm vi triển khai.

### 14.4. Headcount tại ngày

Có 9 nhân viên nền ở A và 7 ở B, không thay đổi trong kỳ. Họ chỉ dùng để đếm, không nằm trong bảng lương thử.

| Ngày chốt | A | B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 | 9 | 7 | 16 |

Không báo 18 chỉ vì employee history có hai assignment rows của NV-07. Headcount as-of phải chọn assignment có hiệu lực tại ngày chốt và đếm distinct person theo định nghĩa báo cáo. Tổng 17 không đủ tự chứng minh composition; một người thiếu và một người trùng có thể bù trừ.

### 14.5. BI giữ đúng mức chi tiết

BI-A chỉ thấy số tổng hợp A, BI-AB thấy A và B, BI-0 không thấy dữ liệu. Cả ba không được xem lương cá nhân qua detail hoặc export. Chạy bằng account đúng role, kiểm cả đường xuất nếu app có chức năng đó.

Mapping lookup hoạt động không phải căn cứ mở export payroll. Count đúng nhưng lộ salary detail vẫn là lỗi quyền. Khi join dữ liệu analytics với cost, giữ ngày làm việc, kỳ ghi sổ và identity; không join cả hai history rows với L-07 để nhân đôi expense.

## 15. Monitoring và trạng thái cần phân tầng

### 15.1. Từ source đến application

| Mức trạng thái | Điều có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Đọc source | Payload/record được lấy | Mapping và đích đúng |
| Middleware nhận | Flow nhận/chuyển theo log | Assignment đã ghi |
| Staging/target nhận | Request tới nơi tiếp nhận | Validation master đã đạt |
| Application update | Record ghi hoặc bị từ chối rõ lỗi | Payroll/journal/payment xong |
| Readback nghiệp vụ | Identity, scope, timeline khớp | Downstream đã hoàn tất |
| Payroll/accounting/payment | Bước có result/reference | Có thể suy từ ACK trước đó |

SAP mô tả monitor cho replication request với các trạng thái Open, Pending, Failed, Successful và Outdated trong những luồng tương ứng. Cần đọc ý nghĩa trạng thái theo interface, không suy từ màu xanh middleware rằng cost center hoặc payroll đã đạt.

### 15.2. Mẫu log MAP-07

~~~text
Business reference: DC-07
Person reference: NV-07
Source assignment: NV-07/B
Effective period: 16/07/2026–31/08/2026
Source cost center: CC-B
Target technical key: lấy từ mapping được duyệt
Target context: system/client/company/controlling context thật
Failure stage: target master validation
Exception: MAP-07
Payroll readiness: blocked for NV-07
Correction reference: master sync + resend DC-07
Readback: one employee, intervals A/B
Release evidence: HR + accounting signatures
Attempt references: message/correlation/run IDs
~~~

Các trường “technical key thật” phải được điền từ môi trường; không gửi nguyên chuỗi mô tả vào API. Ghi message ID để điều tra, nhưng giữ DC-07 làm business reference.

### 15.3. Monitoring tool phụ thuộc đường tích hợp

SAP mô tả Data Replication Monitor, middleware monitoring, web service message monitoring, application logs và request viewers cho các kịch bản EC–S/4HANA. Tên transaction hoặc capability phụ thuộc interface và release. [SAP – Monitoring Tools for Data Replication from Employee Central](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EC_S4_HCM_INTEGRATION/ff6b495d894a4685accf7e4bfa75da1b/a754f7ac3ef84264b1cf89a0dfe4ef01.html)

Functional nên cung cấp business key, khoảng ngày và field lỗi để nhóm tích hợp tìm request đúng. Không cần cấp mọi người quyền đọc toàn bộ payload nhạy cảm.

## 16. Quy trình đối chiếu từ timeline đến bút toán

### Bước 1 — Chốt grain và nguồn chuẩn

Xác định record đang nói về person, employment, assignment, time input, payroll result, journal hay payment. Chốt HR là nguồn quyết định timeline, còn company/cost center master theo ownership được phê duyệt.

### Bước 2 — Đọc biên timeline

Đọc 15/07, 16/07 và 31/07; xác định không gap/overlap. Kiểm DC-07 approval date và effective date tách riêng. Ghi cả version hoặc source event.

### Bước 3 — Resolve account assignment cho từng input

Đối với TS-A, TS-B và OT-07, dùng work date hoặc rule được giao. Ghi source field, resolved cost center, context và reference. Không fallback im lặng khi CC-B thiếu.

### Bước 4 — Đối chiếu payroll input và L-07

Kiểm giờ thường, phép, OT, allowance, đơn giá và tổng. Đọc bridge TS-A/TS-B đến JL-07-A/B. Kiểm L-07 đã khóa và không có dòng ngoài phạm vi.

### Bước 5 — Xử lý MAP-07 nếu có

Hold hồ sơ, đồng bộ CC-B, resend DC-07, đọc application result và readback. Chỉ release sau chữ ký HR/kế toán. ACK không thay readback.

### Bước 6 — Xử lý hồi tố

Đọc OT-07 work date 14/07, chọn A/CC-A, tính delta 150.000, tạo RET-07 và JL-RET-07 ở tháng 8 theo ca. Không mở lại L-07 và không đưa delta về B.

### Bước 7 — Nối payable và payment

Kiểm ADV-07, OFF-07, CHI-07, BK-07, CHI-RET-07 và BK-RET-07. Đảm bảo một người nhận, payable 8.700.000 sau cấn và số dư cuối bằng 0.

### Bước 8 — Replay và quyền

Replay TD-07/DC-07/OT-07 hoặc thông báo BK-RET-07 theo phạm vi kiểm thử. Không tạo side effects mới. Kiểm INC-07 bằng phiên mới, TV-07 trên bản sao, và giữ actor/time/reference/results.

### Bước 9 — Bàn giao

Ghi mapping version, runtime reference, readback, payroll result, journal references, payment evidence, quyền thử và ngoại lệ còn mở. Nếu technical key thật chưa có, gọi tài liệu là mapping logic/template.

## 17. Ma trận kiểm tra

| Case | Điều kiện | Kết quả mong đợi |
|---|---|---|
| Hire identity | TD-07/NV-07/U-07 | Một employee, khóa liên hệ rõ |
| Replay hire | TD-07 cùng mã/nội dung | Không thêm employee |
| Approval vs effective | DC-07 duyệt 13/07, hiệu lực 16/07 | B không bắt đầu 13/07 |
| Boundary | Query 15/07 và 16/07 | A kết thúc 15, B bắt đầu 16 |
| Current record | Query 31/07 | B, nhưng vẫn phải kiểm lịch sử |
| Missing master | Đích chưa có CC-B | MAP-07, hold NV-07, không fallback |
| Resend | CC-B hợp lệ, resend DC-07 | Hai interval đúng, signatures trước release |
| Initial cost | TS-A/TS-B | CC-A 4.400.000, CC-B 5.300.000 |
| Payroll total | L-07 | 9.700.000 |
| Retro input | OT-07 ngày 14/07 | A/CC-A, delta 150.000 |
| Retro posting | RET-07/JL-RET-07 | Ghi tháng 8 theo ca |
| Locked payroll | L-07 đã khóa | Không sửa trực tiếp |
| Payment identity | CHI-07 | Một dòng NV-07, 8.700.000 sau cấn |
| Replay payment | BK-RET-07 gửi lại | Không thêm payment |
| Headcount | 15/07, 16/07, 31/07, TV-07 | 17, 17, 17, 16 |
| Fiori scope | INC-07 | 08:10 deny B; 09:00 allow B/deny A |
| BI | BI-A/AB/0 | Count theo scope, không salary detail |

Mỗi case cần actor, timestamp, channel, reference, expected result và actual readback. Một cột PASS không thay bằng chứng.

## 18. Chẩn đoán sai lệch thường gặp

| Triệu chứng | Kiểm đầu tiên | Không sửa bằng cách |
|---|---|---|
| Hai employee IDs cho cùng người | Namespace, identity key, replay state | Gộp theo tên |
| B bắt đầu từ 13/07 | Approval date và effective date | Chấp nhận vì DC-07 đã duyệt |
| Ngày 16/07 trả hai assignment | End-inclusive/end-exclusive conversion | Xóa một dòng lịch sử |
| Tổng đúng nhưng CC-A/CC-B sai | Source account assignment và work date | Đổi current cost center |
| CC-B không resolve | System/client/context/master validity | Fallback CC-A toàn tháng |
| OT-07 về CC-B | Ngày dùng resolve assignment | Dùng processing date |
| L-07 bị ghi lại full | Payroll result, lock state, retro delta | Rerun full payroll như bảng mới |
| CHI-07 có hai dòng | Payment grain và allocation bridge | Tạo hai employee recipients |
| ACK xanh nhưng payroll chưa ready | Application/readback | Bỏ hold theo ACK |
| B deny dù mapping đúng | App role/backend scope | Đổi CC-B thành CC-A |
| Headcount thành 18 | Distinct person/as-of date | Đếm assignment rows |
| Replay tạo khoản chi mới | Business reference/idempotency | Đổi message ID hoặc employee ID |

Trình tự điều tra nên là: xác định identity, xác định ngày, kiểm khóa cùng context, kiểm application result, rồi kiểm downstream posting/payment. Sửa ở lớp mapping khi nguyên nhân nằm ở authorization sẽ làm dữ liệu xấu hơn.

## 19. Hồ sơ bàn giao

Một bộ hồ sơ đủ cho reviewer gồm:

- phạm vi hệ thống, release, client/tenant và interface;
- nguồn chuẩn cho identity, organization, cost center và payroll input;
- data dictionary và technical IDs đã xác minh;
- timeline A/B, decision date, effective date và rule biên;
- source-to-target mapping, context, validity và failure policy;
- TS-A/TS-B, OT-07, L-07, RET-07 và bridge;
- JL-07-A/B, JL-RET-07, ADV-07, OFF-07, BK-07 và BK-RET-07;
- MAP-07 log, correction reference, readback và chữ ký;
- replay evidence không sinh side effect;
- authorization tests, INC-07, TV-07 và BI scope;
- những phần chưa được thử hoặc còn phụ thuộc cấu hình.

Ví dụ kết luận theo ca:

> Đã kiểm một NV-07 với hai khoảng liên tục: A/CC-A từ 01/07 đến hết 15/07 và B/CC-B từ 16/07 đến hết 31/08. L-07 phân bổ 4.400.000 cho CC-A và 5.300.000 cho CC-B. OT-07 có ngày làm việc 14/07 nên RET-07 bổ sung 150.000 về CC-A, ghi sổ tháng 8; L-07 vẫn khóa. Sau OFF-07, CHI-07 thanh toán 8.700.000 cho một NV-07; BK-RET-07 thanh toán thêm 150.000. Replay không tạo employee, assignment, chi phí hoặc khoản chi thứ hai. MAP-07 chỉ được bỏ chặn sau đồng bộ CC-B, gửi bù DC-07, readback và chữ ký HR/kế toán.

Nếu chưa có target technical keys hoặc readback thật, kết luận trên chỉ là expected result của bài học. Không báo production-ready từ bảng logic.

## 20. Bài tập thực hành

Tự giải trước khi xem mục 21. Dùng đúng dữ kiện HR-07; không đưa thêm thuế, bảo hiểm, nhân viên nền vào payroll hoặc một bảng lương thường kỳ tháng 8.

### Bài 1 — Timeline

Vẽ A và B theo ngày bao gồm và theo khoảng nửa mở. DC-07 duyệt 13/07, hiệu lực 16/07. Nêu lỗi nếu B bắt đầu 13/07 hoặc A kết thúc hết 16/07.

### Bài 2 — Identity và khóa

Giải thích vì sao NV-07/A và NV-07/B không phải hai employee IDs. Vì sao U-07 không tự là PERNR hoặc BP? Nêu ít nhất bốn cột cần có trong identity mapping.

### Bài 3 — MAP-07

Đích chưa có CC-B khi nhận DC-07. Đánh giá phương án gán toàn tháng về CC-A. Viết chuỗi xử lý đúng và điều kiện release. ACK middleware có đủ không?

### Bài 4 — Cost assignment

Tính giờ thường, giờ theo lịch, phép còn, chi phí CC-A, CC-B và L-07. Vì sao không chia 9.700.000 theo 15/31 và 16/31? Cost center nào nhận phép 09/07 và OT ngày 21/07?

### Bài 5 — Payroll posting

Viết bridge TS-A/TS-B đến JL-07-A/B. Nêu các trường cần đọc trên journal. Vì sao mapping đúng chưa chứng minh G/L account hoặc wage type đúng?

### Bài 6 — Retro

OT-07 gồm 2 giờ ngày 14/07, HR duyệt ngày 06/08. Tại sao 150.000 phải về CC-A? Tính báo cáo theo posting period và theo tháng làm việc sau hồi tố. Có sửa L-07 đã khóa không?

### Bài 7 — Payable và payment

Tính tạm ứng và phải trả sau OFF-07, tổng hai tệp lương và tiền ra gồm advance. Vì sao CHI-07 chỉ có một dòng NV-07? ACK tệp có đủ tất toán không?

### Bài 8 — Replay

Nếu DC-07, OT-07 hoặc BK-RET-07 được gửi lại với message ID mới, expected result là gì? Business reference và message ID khác nhau thế nào?

### Bài 9 — Quyền và headcount

Tính headcount A/B tại 15/07, 16/07, 31/07 và sau TV-07. Có được báo 18 vì NV-07 có hai assignment rows không? Có được chữa INC-07 bằng đổi CC-B thành CC-A không?

## 21. Đáp án và cách tự kiểm

### Bài 1

Biểu diễn đúng:

~~~text
A theo ngày bao gồm: 01/07–15/07
B theo ngày bao gồm: 16/07–31/08

A = [01/07 00:00, 16/07 00:00)
B = [16/07 00:00, 01/09 00:00)
~~~

B bắt đầu 13/07 là lỗi dùng ngày phê duyệt thay ngày hiệu lực. A hết 16/07 trong khi B bắt đầu 16/07 là overlap. Nếu A kết thúc 14/07 và B bắt đầu 16/07 là gap ngày 15/07.

Current record ngày 31/07 chỉ trả B, nên không đủ phát hiện lỗi timeline.

### Bài 2

NV-07/A và NV-07/B là hai assignment rows của cùng person/business identity. U-07 chỉ là login. Identity mapping cần tối thiểu person/business key, employment/workforce hoặc personnel key đích, login/user key, system/client/tenant, source field, target field, validity và source/reference xác nhận.

Không tạo employee mới để xử lý chuyển đơn vị. Replay TD-07/DC-07 cùng mã và nội dung vẫn một employee.

### Bài 3

Gán cả tháng về CC-A phải bác vì che thiếu CC-B và làm sai 5.300.000 thuộc B, dù grand total có thể vẫn bằng 9.700.000.

Chuỗi đúng: ghi MAP-07; block NV-07; xác định key/context CC-B; sync master từ nguồn chuẩn; validate effective master; kiểm mapping; resend DC-07; đọc application outcome; readback A/B; HR và kế toán ký; rồi mới release. ACK middleware không đủ.

### Bài 4

~~~text
Giờ thường = 80 + 96 = 176 giờ
Phép có lương = 8 giờ
Giờ theo lịch = 184 giờ
Phép còn = 16 − 8 = 8 giờ

CC-A = (80 + 8) × 50.000 = 4.400.000 VND
CC-B = 96 × 50.000 + 4 × 75.000 + 200.000
     = 5.300.000 VND
L-07 = 9.700.000 VND
~~~

Không chia theo ngày lịch vì dữ kiện cost đến từ giờ, loại giờ và allowance. Phép 09/07 về A/CC-A; OT 21/07 và allowance về B/CC-B. Cần kiểm từng cost center chứ không chỉ tổng.

### Bài 5

Bridge:

- TS-A → NV-07/A → CC-A → JL-07-A 4.400.000.
- TS-B → NV-07/B → CC-B → JL-07-B 5.300.000.

Trên journal đọc reference, posting date, company code kỹ thuật, account assignment, cost center, amount, currency, document status và liên hệ L-07. Không bịa G/L number. Cost center đúng chưa chứng minh wage type, symbolic account hoặc G/L account đúng; cần kiểm cấu hình và posting result tương ứng.

### Bài 6

OT-07 có work date 14/07, khi đó NV-07/A và CC-A có hiệu lực. Ngày 06/08 là ngày HR duyệt/xử lý, không phải ngày chọn assignment. Delta:

~~~text
2 × 75.000 = 150.000 VND
~~~

Theo posting period: tháng 7 = 9.700.000; tháng 8 = 150.000. Theo tháng làm việc sau hồi tố: CC-A = 4.550.000; CC-B = 5.300.000; tổng = 9.850.000. Giữ L-07 khóa, RET-07 chỉ ghi delta.

### Bài 7

~~~text
Tạm ứng sau OFF-07 = 0
Phải trả sau OFF-07 = 9.700.000 − 1.000.000 = 8.700.000

Hai tệp lương = 8.700.000 + 150.000 = 8.850.000
Tiền ra gồm advance = 1.000.000 + 8.700.000 + 150.000
                      = 9.850.000 VND
~~~

CHI-07 có một người nhận NV-07; hai cost centers chỉ là allocation grain. ACK tệp chưa đủ tất toán; cần BK-07 và BK-RET-07. Sau 07/08, payable và advance đều bằng 0.

### Bài 8

Replay cùng business reference và nội dung không tạo employee, assignment, RET-07, journal hoặc payment thứ hai. Message ID mới chỉ là lần vận chuyển/xử lý khác. Khi timeout, tra business reference và application/payment state trước retry. Kiểm side effects, không chỉ bảng nhận message.

### Bài 9

| Ngày | A | B | Tổng distinct |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 | 9 | 7 | 16 |

Không báo 18 vì NV-07/A và NV-07/B là hai lịch sử của một người. INC-07 là lỗi authorization, không chữa bằng đổi CC-B thành CC-A. BI-A/BI-AB/BI-0 chỉ được xem tổng hợp theo scope và không được xem lương cá nhân hoặc export.

## 22. Bộ câu hỏi trước khi ký xác nhận

Trước khi ký đối chiếu, reviewer cần trả lời được:

- Đây là một người hay hai người? Bằng chứng identity nào xác nhận?
- A kết thúc lúc nào, B bắt đầu lúc nào? Có phép kiểm đúng tại biên không?
- Mỗi khoản công đang dùng ngày nào để chọn assignment?
- Account assignment đến từ master, distribution hay input cụ thể?
- CC-A/CC-B đã resolve đúng technical context và validity chưa?
- MAP-07 đã có application result, readback và hai bên ký chưa?
- L-07 còn giữ trạng thái khóa và RET-07 chỉ là phần chênh chưa?
- Báo cáo đang dùng posting period hay work month?
- Một người nhận có bị nhân đôi do join với hai assignment rows không?
- Retry và replay đã kiểm cả payroll, journal và payment side effects chưa?
- QL-A chỉ xác nhận lịch sử hay đã bị cấp lại quyền hiện tại ngoài yêu cầu?
- Các kết luận đã có bằng chứng riêng cho dữ liệu, authorization, kế toán và tiền ra chưa?

Đối với HR-07, kết quả cần giữ là một NV-07, hai khoảng phân công liên tục, L-07 9.700.000 phân đúng CC-A/CC-B và RET-07 chỉ bổ sung 150.000 về CC-A theo ngày 14/07. Ngày ghi sổ tháng 8 không làm thay đổi nơi chịu phí của ngày công tháng 7. Bộ chứng từ và bảng nối phải cho phép người khác kiểm lại kết quả đó mà không dựa vào trạng thái hiện tại hoặc một ACK đơn lẻ.
