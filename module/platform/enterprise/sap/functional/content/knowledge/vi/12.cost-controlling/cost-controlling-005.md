# Internal order để tập hợp, theo dõi và quyết toán chi phí

Internal order giúp theo dõi chi phí của một công việc có mục tiêu riêng: một hội chợ, chiến dịch giới thiệu sản phẩm, đợt sửa chữa văn phòng hoặc hoạt động đào tạo. Người phụ trách có thể xem công việc đã tiêu tốn bao nhiêu, còn nghĩa vụ mua hàng nào và cuối cùng bộ phận nào chịu chi phí. Muốn kiểm chứng đúng, phải nối được dữ liệu chủ của order với chứng từ phát sinh và chứng từ settlement.

Trong bài này, **quyết toán chi phí — settlement** là chuyển chi phí từ đối tượng tập hợp sang đối tượng nhận theo quy tắc đã xác định. Settlement khác với thanh toán hóa đơn nhà cung cấp. Một order có số dư bằng 0 sau settlement vẫn có thể có lịch sử chi phí lớn, hóa đơn chưa trả tiền hoặc cam kết mua hàng chưa kết thúc.

## 1. Phạm vi hệ thống và kết quả cần đạt

### 1.1. Xác định edition trước khi thực hành

Bài tập trung vào overhead internal order trong SAP ERP và SAP S/4HANA on-premise hoặc private edition có hỗ trợ chức năng tương ứng. Không dùng hướng dẫn này để mặc định rằng mọi hệ thống mang tên S/4HANA đều có cùng giải pháp.

Đối với **SAP S/4HANA Cloud Public Edition**, SAP xác nhận internal order không phải giải pháp được hỗ trợ cho triển khai thông thường; hướng thay thế là project qua Project Control/Project Builder, với phạm vi Project Financial Control. KBA cũng nêu ngoại lệ lịch sử cho một số khách hàng cũ. Ngoại lệ đó không phải khuyến nghị tạo mới internal order trong dự án Public Edition. Xem [SAP KBA 2853554 — Internal Order is not supported in SAP S/4HANA Cloud Public Edition](https://userapps.support.sap.com/sap/support/knowledge/en/2853554).

Trước buổi thực hành, ghi rõ product, release, cách truy cập GUI/Fiori và order type được cung cấp trong hệ thống đào tạo. Tên tab, trường và app có thể khác theo release, nội dung được kích hoạt và quyền người dùng. Các mã bắt đầu bằng Z và các mã order, cost center trong bài đều là dữ liệu minh họa.

### 1.2. Những việc người học cần làm được

Sau bài học, người học có thể:

- Chọn real order hay statistical order theo mục đích tập hợp chi phí.
- Giải thích quan hệ giữa order type, dữ liệu chủ, status và settlement rule.
- Phân biệt plan, budget, actual, commitment và số dư sau settlement.
- Đối chiếu hóa đơn, vật tư, hoạt động nội bộ và settlement trong một tình huống có hai kỳ.
- Xác định vì sao receiver sai, chi phí chưa được chuyển hết hoặc báo cáo cho ra số khác nhau.
- Đề xuất trình tự xử lý cuối kỳ và đóng order có bằng chứng.

Phần số liệu dùng quy trình quản trị chi phí; không đưa ra kết luận về điều kiện vốn hóa, thuế hoặc chuẩn mực kế toán cho doanh nghiệp cụ thể.

## 2. Chọn đúng đối tượng để theo dõi

### 2.1. Từ câu hỏi quản trị đến cách ghi nhận

Giả sử phòng Marketing tổ chức hai sự kiện trong cùng tháng. Nếu mọi chi phí ghi trực tiếp vào một cost center, báo cáo bộ phận cho biết tổng tiền nhưng chưa chắc tách được từng sự kiện. Tạo một đối tượng riêng cho mỗi sự kiện giúp người phụ trách đối chiếu mục tiêu, dự toán, phát sinh và phần chi phí được chuyển về bộ phận chịu trách nhiệm.

| Câu hỏi chính | Đối tượng nên xem xét | Lý do lựa chọn trong thiết kế |
|---|---|---|
| Bộ phận nào chịu chi phí hoạt động thường xuyên? | Cost center | Theo dõi trách nhiệm tổ chức ổn định |
| Một sự kiện đơn lẻ có tổng chi phí bao nhiêu? | Internal order, ở edition hỗ trợ | Có phạm vi và điểm kết thúc riêng |
| Một công việc cần nhiều cấp cấu trúc, giai đoạn và quan hệ phụ thuộc? | Project/WBS | Cần cấu trúc quản lý rộng hơn một mã tập hợp |
| Quy trình sản xuất cần quản lý vật tư, hoạt động và kết quả sản xuất? | Production/process order phù hợp | Phải đi theo mô hình sản xuất |
| Công việc bảo trì cần thông báo, tác nghiệp và thiết bị? | Maintenance order phù hợp | Chi phí gắn với quy trình bảo trì |
| Chỉ cần đánh dấu chi phí đã chịu thật tại cost center? | Statistical internal order, nếu phù hợp | Thêm chiều phân tích cho cùng chi phí |

Bảng là điểm xuất phát để phân tích yêu cầu, không thay thế thiết kế theo edition. Không tạo overhead internal order chỉ vì một nghiệp vụ khác cũng dùng từ “order”.

### 2.2. Real order và statistical order

**Real order** nhận chi phí thực. **Statistical order** nhận thông tin thống kê bên cạnh một đối tượng chịu chi phí thực. Statistical order không được settlement như một sender tập hợp chi phí thực. SAP trình bày sự khác biệt này trong [Using Overhead Orders](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/using-overhead-orders).

Ví dụ độc lập, đơn vị triệu VND:

| Cách thiết kế | Ghi nhận hóa đơn dịch vụ 12 | Giá trị trước settlement | Xử lý tiếp theo |
|---|---|---|---|
| Real order IO-R | Chi phí thực trên IO-R | IO-R thực: 12 | Có thể settle theo profile/rule |
| Statistical order IO-S cùng CC-MKT | Chi phí thực trên CC-MKT; thông tin trên IO-S | CC-MKT thực: 12; IO-S thống kê: 12 | Không settle IO-S |

Ở dòng statistical, tổng chi phí thực của ví dụ là **12**, không phải 24. Hai giá trị là hai góc nhìn của cùng một phát sinh. Khi xuất dữ liệu, cần giữ dấu hiệu real/statistical hoặc loại giá trị; bỏ dấu hiệu này rồi cộng mọi dòng sẽ làm báo cáo phóng đại chi phí.

Ở dòng real, nếu settlement 100% về CC-MKT thì order được credit 12, receiver được debit 12. Lịch sử phát sinh 12 trên order vẫn cần được giữ để đánh giá công việc. Không dùng số dư 0 làm số actual của sự kiện.

### 2.3. Quyết định thiết kế trước khi tạo master

Với sự kiện độc lập, nhóm triển khai cần chốt ba điểm:

1. Có cần real collector rồi chuyển chi phí cuối kỳ không?
2. Ai chịu chi phí cuối cùng, theo tiêu thức nào?
3. Người quản trị cần xem chi phí theo sự kiện ở thời điểm nào và bằng báo cáo nào?

Nếu chi phí phải chịu thực ngay trên cost center và chỉ cần phân tích thêm theo sự kiện, statistical order có thể đáp ứng. Nếu cần tạm tập hợp rồi chia cho nhiều bộ phận theo tỷ lệ được phê duyệt, real order thường phù hợp hơn trong phạm vi bài.

Đừng chờ cuối kỳ mới quyết định receiver. Khi chi phí đã phát sinh nhưng chưa có tiêu thức phân bổ, việc order còn số dư là biểu hiện của vấn đề thiết kế trách nhiệm, không chỉ là thiếu một thao tác chạy chương trình.

## 3. Dữ liệu chủ: biến mục tiêu quản trị thành dữ liệu có thể kiểm chứng

### 3.1. Order type đặt khung xử lý

Order được tạo với order type. Order type cung cấp các kiểm soát và giá trị mặc định như quản lý commitment, quản lý trạng thái, lựa chọn trường và tham số planning/budgeting/settlement. Master của order còn chứa các gán tổ chức cụ thể. Xem [Maintaining Internal Order Master Data](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/maintaining-internal-order-master-data).

Không suy ra hành vi chỉ từ tên order type. Hai doanh nghiệp đều đặt tên “Marketing” nhưng có thể thiết lập profile và quy định đóng order khác nhau.

Bảng sau là hồ sơ minh họa cho ca chính:

| Nhóm dữ liệu | Giá trị minh họa | Bằng chứng cần kiểm tra |
|---|---|---|
| Order | IO-EXPO-26 | Đúng sự kiện, không trùng sự kiện năm trước |
| Mô tả | Hội chợ giới thiệu sản phẩm 2026 | Có mục tiêu và phạm vi công việc |
| Order type | ZEVT | Loại overhead real order đã cấu hình |
| Controlling area | A100 | Phù hợp với master và receiver |
| Company code | VN10 | Đúng pháp nhân của chi phí |
| Object currency | VND | Báo cáo cùng loại tiền để đối chiếu |
| Responsible cost center | CC-MKT | Đơn vị quản lý công việc |
| Person responsible | Chủ nhiệm sự kiện | Đầu mối xác nhận phạm vi và phát sinh |
| Thời gian dự kiến | Tháng 6–7/2026 | Làm cơ sở theo dõi hóa đơn muộn |
| Statistical indicator | Không chọn | Sender nhận chi phí thực |
| Budget profile | Profile được cấp trong hệ thống | Phạm vi kiểm soát budget đã xác nhận |
| Settlement profile | Profile cho phép cost center | Được phép settle theo tỷ lệ |
| Receiver dự kiến | CC-MKT và CC-SALES | Được xác định trong settlement rule |
| Quy định nội bộ | Chuyển hết chi phí hợp lệ trước khi đóng | Là yêu cầu của ca, không quy luật cho mọi order |

### 3.2. Ba vai trò khác nhau của cost center

Trong khi đọc master, cần phân biệt:

| Khái niệm | Ý nghĩa cần xác nhận | Điều không được tự suy ra |
|---|---|---|
| Responsible/requesting cost center | Trách nhiệm quản lý hoặc yêu cầu công việc | Không tự động là receiver của mọi settlement |
| Actual-posted cost center trên statistical order | Đối tượng có thể được đề xuất để chịu chi phí thực | Không biến statistical order thành real collector |
| Cost center trong settlement rule | Đối tượng nhận chi phí khi settlement thực hiện | Không chỉ là mô tả trách nhiệm |

Ví dụ, CC-MKT chịu trách nhiệm tổ chức nhưng chi phí được chia 70% cho CC-MKT, 30% cho CC-SALES. Dữ liệu chủ ghi CC-MKT ở trường responsible cost center chưa đủ chứng minh 30% cho CC-SALES đã được cấu hình.

Nếu statistical order có cost center mặc định, còn phải kiểm tra cơ chế đề xuất/ghi đè khi người dùng nhập cost center khác. SAP mô tả các khả năng gán trong [Creating Event-Based Postings Within and Outside Management Accounting](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/creating-event-based-postings-within-and-outside-management-accounting). Kiểm tra trên chứng từ đã ghi sổ để xác định đối tượng thực tế, không chỉ nhìn giá trị đề xuất lúc nhập.

### 3.3. Chủ nhiệm order và quyền hệ thống

Tên người phụ trách là dữ liệu trách nhiệm nghiệp vụ. Việc người đó được tạo, release, đổi rule, chạy settlement hoặc đóng order còn phụ thuộc thiết kế authorization và quy trình được triển khai.

Hồ sơ bàn giao nên ghi rõ:

- Ai xác nhận chi phí thuộc sự kiện.
- Ai chấp thuận receiver và tiêu thức chia.
- Ai duy trì master/rule.
- Ai thực hiện settlement và ai đối chiếu kết quả.
- Ai xử lý PO còn mở hoặc hóa đơn đến sau ngày kết thúc.

Một người có thể đảm nhiệm nhiều vai trò ở hệ thống đào tạo. Trong vận hành, trách nhiệm vẫn cần được xác định rõ để biết ai giải thích một thay đổi tỷ lệ hoặc một chứng từ đến muộn.

## 4. Status gắn với vòng đời công việc

Bốn trạng thái hệ thống thường gặp là Created, Released, Technically Complete và Closed. Created không cho ghi actual; Released cho phép xử lý nghiệp vụ phù hợp. TECO có thể dùng khi hoạt động đã kết thúc nhưng còn hóa đơn chờ ghi nhận. Trạng thái hệ thống và user status cùng kiểm soát giao dịch. Xem [SAP Learning — Status Management](https://learning.sap.com/courses/internal-order-accounting/status-management_c5f78420-0e48-4e6d-b41c-95a24369fb38).

| Giai đoạn | Câu hỏi quản trị của ca hội chợ | Bằng chứng cần thu thập |
|---|---|---|
| Created — CRTD | Phạm vi, master, kế hoạch đã chuẩn bị đủ chưa? | Master và hồ sơ phê duyệt |
| Released — REL | Có thể bắt đầu mua hàng và ghi nhận chi phí chưa? | Status có hiệu lực, quyền và kỳ cho phép |
| Technically Complete — TECO | Công việc đã xong, còn chứng từ hoàn thiện nào? | Danh sách hóa đơn/PO còn xử lý |
| Closed — CLSD | Có thể kết thúc xử lý chi phí theo chính sách chưa? | Đối chiếu cuối cùng và phê duyệt đóng |

Bảng mô tả cách quản trị của bài; không phải ma trận đầy đủ mọi business transaction trên mọi cấu hình. Khi một giao dịch bị chặn, đọc thông báo status cụ thể và kiểm tra trạng thái đang có hiệu lực, thay vì thử đổi trạng thái liên tục.

**TECO không chứng minh đã thanh toán nhà cung cấp, không tạo settlement và không tự đưa số dư về 0.** Tương tự, settlement thành công không tự chứng minh order đã Closed.

Ví dụ user status “Chờ duyệt” có thể chặn release dù system status còn Created. Khi kiểm thử, cần xác định trạng thái nào đang cấm giao dịch và ai được thay đổi trạng thái đó. Không quy lỗi ngay cho quyền người dùng nếu thông báo thực chất đến từ status.

## 5. Tách các đại lượng trước khi đọc báo cáo

### 5.1. Các đại lượng trả lời những câu hỏi khác nhau

| Đại lượng | Câu hỏi được trả lời | Ví dụ về cách hiểu sai |
|---|---|---|
| Plan | Dự kiến công việc sử dụng bao nhiêu nguồn lực/chi phí? | Cho rằng có plan là hệ thống chắc chắn chặn vượt chi |
| Budget | Hạn mức đã cấp để kiểm soát theo thiết kế là bao nhiêu? | Cho rằng budget luôn bằng plan |
| Actual phát sinh | Những chi phí nào đã được ghi nhận? | Cho rằng chỉ hóa đơn đã trả tiền mới là actual |
| Commitment còn mở | Nghĩa vụ mua hàng nào còn chờ thực hiện? | Cộng toàn bộ giá PO với actual đã thay thế một phần PO |
| Settlement credit/debit | Bao nhiêu chi phí được chuyển giữa sender và receiver? | Xóa credit khỏi báo cáo mà không biết mục đích đối chiếu |
| Số dư thuần của order | Sau debit/credit, order còn giữ giá trị nào? | Dùng số dư thay cho tổng chi phí công việc |
| Assigned value của AVC | Giá trị được kiểm soát đã sử dụng hạn mức là bao nhiêu? | Dùng mọi credit trên order để giảm assigned value |

Plan và budget có quy trình duy trì, phê duyệt và phiên bản/phạm vi riêng. SAP mô tả budget gốc, cập nhật budget và điều kiện kích hoạt availability control trong [Budgeting and Availability Control on Internal Orders](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/budgeting-and-availability-control-on-internal-orders).

### 5.2. Công thức làm việc trong bài

Các công thức sau áp dụng cho dữ kiện minh họa đã loại trừ thuế, ngoại tệ và các ngoại lệ giá trị kiểm soát:

~~~text
Chi phí gốc ròng của sự kiện
  = debit nguồn hợp lệ - credit điều chỉnh nguồn hợp lệ

Số dư order sau settlement
  = số dư trước lần chạy - settlement credit ròng của lần chạy
  (nếu không có phát sinh khác trong khoảng đối chiếu)

Giá trị quản trị actual + commitment
  = chi phí gốc ròng + commitment còn mở

Chênh lệch actual so với plan
  = chi phí gốc ròng - plan cùng phạm vi

Khoảng còn lại theo budget trong ví dụ
  = current budget - assigned value của ví dụ
~~~

“Chi phí gốc” ở đây gồm hóa đơn, vật tư và phân bổ hoạt động nội bộ thuộc sự kiện; không gồm settlement credit chuyển chính chi phí đó đi. “Ròng” trong chi phí gốc nghĩa là đã trừ credit memo/đảo nguồn có liên quan. Nó khác với số dư thuần sau settlement.

Trong hệ thống thật, assigned value phải lấy theo logic AVC được cấu hình. SAP nêu các thành phần và ngoại lệ, bao gồm việc credit settlement về đối tượng không kiểm soát budget như cost center không được dùng để giảm assigned value theo logic được mô tả. Vì vậy settle về cost center không mặc nhiên khôi phục toàn bộ budget. Xem [Assigned Values for Internal Orders](https://help.sap.com/docs/SAP_ERP/af00d39e5df1457d89e9e619c6b60196/2913d553088f4308e10000000a174cb4.html?version=6.18.latest).

## 6. Nối chứng từ nguồn với order

### 6.1. Các đường phát sinh trong phạm vi bài

Một order có thể nhận chi phí từ nhiều quy trình. Không phải tất cả đều đi qua một hóa đơn FI nhập tay.

| Đường phát sinh | Cần tìm gì trong chứng từ? | Rủi ro khi đối chiếu |
|---|---|---|
| Hóa đơn dịch vụ | Account, order, kỳ ghi sổ, số tiền, tham chiếu | Nhầm ngày hóa đơn với kỳ ghi nhận |
| Mua hàng MM | Item, account assignment, PO history, GR/IR hoặc dịch vụ | Tính chi phí hai lần ở bước nhận và bước hóa đơn |
| Xuất vật tư | Material document, order nhận chi phí, giá trị xuất | Nhầm xuất vào order với mua vào tồn kho |
| Activity allocation | Sender cost center, activity type, số lượng, giá, receiver order | Quên chi phí nội bộ khi so với plan |
| Credit memo/đảo nguồn | Chứng từ bị điều chỉnh, dấu và đối tượng | Trừ cả credit memo lẫn chứng từ đã đảo hai lần |
| Reposting hợp lệ | Sender/receiver, chứng từ tham chiếu, lý do | Dùng chuyển CO để che một lỗi FI/MM chưa xử lý |

Trong S/4HANA, cost element được biểu diễn bằng G/L account; secondary costs cũng là một loại G/L account dùng cho luồng nội bộ. Không áp dụng máy móc hướng dẫn tạo cost element riêng của ERP cho S/4HANA. Xem [SAP Learning — Managing Master Data](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/managing-master-data-2).

### 6.2. Hóa đơn và thanh toán nằm ở các bước khác nhau

Ví dụ ghi nhận trực tiếp một dịch vụ 10 triệu cho real order, bỏ qua thuế:

~~~text
Ghi nhận dịch vụ:
  Nợ tài khoản chi phí 10, gán real order
  Có công nợ nhà cung cấp 10

Thanh toán sau đó:
  Nợ công nợ nhà cung cấp 10
  Có ngân hàng hoặc tài khoản trung gian thanh toán 10
~~~

Settlement là một luồng khác, chuyển chi phí đã tập hợp sang receiver. Việc nhà cung cấp đã được trả tiền không quyết định chi phí có nằm trên order hay không.

Với PO có nhận hàng/dịch vụ, thời điểm phát sinh actual và đối ứng phụ thuộc quy trình và cấu hình. Phải nối các chứng từ logistics–invoice–accounting để biết giá trị nào đã ghi nhận, thay vì lấy cả GR lẫn invoice rồi coi mọi số tiền dương là chi phí tăng thêm.

### 6.3. Commitment theo phần nghĩa vụ còn lại

Commitment phản ánh chi phí dự kiến từ nghĩa vụ chưa thực hiện. Để order cập nhật được commitment, cần kiểm tra kích hoạt và điều kiện nghiệp vụ phù hợp. Tài liệu [Creating Event-Based Postings Within and Outside Management Accounting](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/creating-event-based-postings-within-and-outside-management-accounting) mô tả nguồn PR, PO và funds commitment.

Ví dụ PO 80 triệu, đã thực hiện phần 60 triệu và tại thời điểm báo cáo hệ thống còn commitment 20 triệu:

~~~text
Actual thuộc phần đã thực hiện = 60
Commitment còn mở             = 20
Phạm vi actual + commitment   = 80
~~~

Không tính 60 + 80 = 140. Nếu chi phí phát sinh đã giảm bằng credit memo 5 nhưng nghĩa vụ còn lại vẫn 20, số quản trị là 55 + 20 = 75. Credit memo không mặc nhiên hủy phần dịch vụ chưa thực hiện.

Khi commitment khác dự kiến, kiểm tra lịch sử từng item, account assignment, chỉ báo hoàn tất và chứng từ giảm nghĩa vụ. Không xóa PO hoặc đánh dấu hoàn tất chỉ để làm báo cáo đẹp; cần xác nhận không còn nghĩa vụ thật.

## 7. Settlement: từ khung được phép đến receiver cụ thể

### 7.1. Settlement chuyển phần chi phí nào đi đâu?

Trong phạm vi overhead real order, settlement tự tạo phần credit trên sender và debit trên receiver cho phần chi phí được chuyển. Receiver có thể là đối tượng CO hoặc đối tượng khác được profile cho phép. Xem [SAP Learning — Settling Internal Orders](https://learning.sap.com/courses/internal-order-accounting/settling-internal-orders_e58da147-6199-44b9-866e-7cf90a994dce).

~~~text
Chứng từ nguồn hợp lệ
        |
        v
Real internal order: tập hợp và phân tích công việc
        |
        | settlement rule có hiệu lực
        +--------------------+
        v                    v
Receiver A               Receiver B
chịu phần chi phí A      chịu phần chi phí B
~~~

Quyết toán 100% trong ví dụ làm order hết số dư chi phí có thể settle. Nó không xóa chứng từ nguồn, không tạo thanh toán và không tự kết thúc vòng đời order.

Khi đọc hệ thống S/4HANA, phải xét journal entries của mô hình đang dùng. Không suy từ cách diễn đạt “nội bộ CO” trong tài liệu ERP rằng settlement nội bộ không có dòng Universal Journal. SAP giải thích cơ chế tích hợp này trong [Discussing the Universal Journal](https://learning.sap.com/courses/outlining-cost-management-and-profitability-analysis/discussing-the-concept-of-the-universal-journal_f62cf151-5562-44f5-8ff6-df16fb232e94).

### 7.2. Bốn lớp kiểm soát cần tách biệt

| Lớp | Câu hỏi | Ví dụ thiết kế trong bài |
|---|---|---|
| Settlement profile | Hệ thống cho phép/đòi hỏi những gì? | Cho phép cost center, cho chia theo tỷ lệ |
| Distribution rules trong settlement rule | Receiver nào nhận bao nhiêu, khi nào? | CC-MKT 70%, CC-SALES 30%, PER |
| Allocation structure | Chi phí nguồn được biểu diễn bằng cost element/account nào khi settle? | Nhóm nguồn hợp lệ được map theo thiết kế |
| Source structure, nếu dùng | Nhóm nguồn nào theo quy tắc receiver riêng? | Vật tư về một receiver, dịch vụ về receiver khác |

Settlement profile có thể kiểm soát yêu cầu settlement, loại receiver, phương pháp chia và giá trị mặc định. Allocation structure xử lý cách biểu diễn nguồn chi phí; source structure cho phép tách luồng theo nhóm nguồn. Xem [Settlement Parameters — SAP ERP](https://help.sap.com/docs/SAP_ERP_SPV/344eeec6ef34438dbce0a2cb90701130/3d87d0531d8b4208e10000000a174cb4.html?version=6.06.33).

Trong ca chính, mọi nhóm chi phí đều chia cùng tỷ lệ nên không cần đưa thêm một logic source structure riêng. Làm đơn giản như vậy giúp kiểm chứng receiver trước, sau đó mới mở rộng khi có nhu cầu thực.

### 7.3. Đọc một settlement rule có thể kiểm chứng

Quy tắc minh họa của IO-EXPO-26:

| Receiver category | Receiver | Tỷ lệ | Settlement type | Hiệu lực minh họa | Source assignment |
|---|---|---:|---|---|---|
| Cost center | CC-MKT | 70% | PER | Kỳ 6–7/2026 | Không tách nguồn |
| Cost center | CC-SALES | 30% | PER | Kỳ 6–7/2026 | Không tách nguồn |
| **Tổng phần chia** | | **100%** | | | |

Một lần kiểm tra rule phải trả lời đủ:

- Receiver tồn tại và được phép nhận trong phạm vi tổ chức/kỳ đang xử lý không?
- Tỷ lệ đúng với phê duyệt và có hiệu lực trong kỳ settlement không?
- Settlement type có phù hợp với mục đích chạy không?
- Nếu dùng source assignment, mỗi nhóm nguồn đi theo dòng nào?
- Profile có cho phép phương pháp chia và yêu cầu kiểm tổng như dự kiến không?
- Rule đã từng được sử dụng chưa, thay đổi hiện tại có ảnh hưởng đến kỳ nào?

Có thể chia theo percentage, equivalence numbers hoặc amount trong phạm vi được hỗ trợ. Không xem “tổng phải 100%” là luật cho mọi cấu hình; có profile cho phép settlement một phần. Với bài này, 100% là dữ kiện thiết kế và chính sách của sự kiện.

Theo [Distribution Rule — SAP ERP](https://help.sap.com/docs/SAP_ERP/344eeec6ef34438dbce0a2cb90701130/3a87d0531d8b4208e10000000a174cb4.html), PER xử lý chi phí theo kỳ; FUL xét chi phí tích lũy chưa được settle đến kỳ xử lý. Sau khi rule đã dùng, khả năng sửa bị giới hạn. FUL không có nghĩa là mỗi lần chạy lại ghi toàn bộ chi phí lịch sử thêm một lần.

### 7.4. Hai câu hỏi dễ bị trộn khi sửa cấu hình

**Câu hỏi 1: Receiver sai?** Ví dụ đúng ra CC-SALES nhận 30% nhưng rule lại ghi CC-ADMIN. Điểm cần kiểm tra là distribution rule, hiệu lực và lịch sử settlement.

**Câu hỏi 2: Receiver đúng nhưng account không như dự kiến?** Cần kiểm allocation structure, nhóm nguồn, receiver category và account được cấu hình. Sửa tên responsible cost center sẽ không giải quyết lỗi mapping account.

Ví dụ mở rộng độc lập: dịch vụ ngoài 40 và hoạt động nội bộ 10 phải được phản ánh thành hai nhóm settlement riêng để báo cáo. Nếu allocation structure chỉ bao phủ dịch vụ, tổng source 50 chưa đủ chứng minh cả 50 đã có mapping. Hồ sơ kiểm thử cần chỉ ra từng account/nhóm nguồn được bao phủ và kết quả thực tế, thay vì chỉ kiểm một tổng.

### 7.5. Receiver tài sản là một phạm vi khác

Chuyển về cost center thường phục vụ phân bổ trách nhiệm chi phí. Chuyển về fixed asset hoặc tài khoản G/L có tác động kế toán khác. Với investment order/AuC còn có investment profile, yêu cầu vốn hóa và quy trình hoàn thành tài sản riêng.

SAP mô tả các cách summary/line-item settlement và vai trò investment profile trong [Settlement Rules — Investment Management](https://help.sap.com/docs/SAP_ERP_SPV/d774ad24bc874914a10091b21c1eee6d/50a1c6535e601e4be10000000a174cb4.html). Việc hệ thống cho chọn asset receiver không tự chứng minh mọi chi phí của order đủ điều kiện vốn hóa. Ca chính bên dưới chỉ settle về cost center, không dùng AuC hay kết luận về vốn hóa.

## 8. Ca xuyên suốt: hội chợ hai tháng, settlement 70/30

### 8.1. Dữ kiện và giới hạn

Doanh nghiệp tổ chức hội chợ trong tháng 6 và hoàn tất các chi phí liên quan vào tháng 7/2026.

- Real overhead order: IO-EXPO-26, company code VN10, controlling area A100.
- Hai receiver thực: CC-MKT 70% và CC-SALES 30%.
- Rule PER có hiệu lực cho kỳ 6 và 7/2026.
- Profile và allocation structure cho phép settle toàn bộ các nhóm nguồn trong ca.
- Chính sách sự kiện yêu cầu settlement 100% trước khi đóng.
- Current budget tổng cho công việc: 130 triệu VND, không có supplement/return.
- Commitment management và AVC đã hoạt động đúng trong hệ thống giả định.
- Receiver là cost center không kiểm soát budget trong logic AVC đang xét.
- Đơn vị toàn bộ bảng số: **triệu VND**; dùng cùng loại tiền, cùng phạm vi giá trị.
- Bỏ qua thuế, tỷ giá, WIP, doanh thu, vốn hóa và các nguồn chi phí ngoài danh sách.
- Các số nhận dịch vụ và invoice mô tả cùng một chi phí đã ghi nhận; không cộng lại hai lần.
- Không có số dư đầu kỳ, không có settlement từ công việc khác vào order.

Plan của toàn sự kiện:

| Nhóm chi phí | Plan |
|---|---:|
| Dịch vụ gian hàng và nhà cung cấp ngoài | 70 |
| Vật tư sử dụng cho hội chợ | 20 |
| Hoạt động hỗ trợ nội bộ | 30 |
| **Tổng plan** | **120** |

Budget 130 khác plan 120 là chủ ý của tình huống. Không sửa một con số để làm hai khái niệm bằng nhau.

### 8.2. Tháng 6: tập hợp chi phí và nghĩa vụ còn lại

Các mã chứng từ sau chỉ là nhãn để truy vết trong bài, không phải số chứng từ tạo bởi một hệ thống SAP thật.

| Nhãn | Phát sinh tháng 6 | Chi phí nguồn tăng/(giảm) | Diễn giải |
|---|---|---:|---|
| PO-01 | PO dịch vụ tổng giá trị 80 | 0 tại bước đặt mua trong giả định | Tạo nghĩa vụ mua, chưa coi là actual |
| SV-01 | Phần dịch vụ đã thực hiện và ghi nhận | 60 | Chỉ đếm chi phí thực một lần |
| GI-01 | Xuất vật tư cho sự kiện | 18 | Nhận chi phí trên order |
| AC-01 | Hỗ trợ nội bộ 100 giờ × 0,20 | 20 | Credit cost center cung cấp hoạt động |
| CM-01 | Credit memo giảm giá phần dịch vụ SV-01 | (5) | Giảm chi phí nguồn trên cùng order |
| **Tổng nguồn tháng 6** | | **93** | **60 + 18 + 20 − 5** |

Cuối tháng 6, phần dịch vụ chưa thực hiện còn **commitment 20** theo dữ liệu hệ thống giả định. Credit memo 5 giảm giá phần đã thực hiện; không hủy nghĩa vụ của phần chưa thực hiện.

~~~text
Actual nguồn ròng tháng 6   = 60 + 18 + 20 - 5 = 93
Commitment mở cuối tháng 6  = 20
Actual + commitment        = 93 + 20 = 113
Current budget             = 130
Khoảng budget còn lại      = 130 - 113 = 17
Tỷ lệ sử dụng trong ca      = 113 / 130 ≈ 86,92%
~~~

Không kết luận hệ thống phát warning hay error chỉ từ 86,92%. Cần biết tolerance và business transaction group thực sự được cấu hình. Bài không đặt một ngưỡng mặc định của SAP.

Nếu chỉ nhìn hóa đơn dịch vụ ròng 55, người dùng sẽ bỏ sót vật tư 18 và hoạt động nội bộ 20. Nếu lấy tổng PO 80 cộng actual 93, người dùng sẽ trùng phần nghĩa vụ đã được thực hiện. Sổ đối chiếu phải chỉ rõ vì sao commitment còn đúng 20.

### 8.3. Chuẩn bị lần settlement tháng 6

Người thực hiện thu thập ảnh chụp hoặc bản trích xuất cùng thời điểm của:

1. Chi phí nguồn ròng 93 và danh sách SV-01, GI-01, AC-01, CM-01.
2. Commitment mở 20 theo item PO-01.
3. Rule CC-MKT 70%, CC-SALES 30%, PER, hiệu lực kỳ 6/2026.
4. Kết quả test run, bao gồm sender, receiver, số tiền, cảnh báo/lỗi.
5. Xác nhận không có phát sinh bổ sung giữa lúc chốt số và chạy thật.

Kết quả mong đợi:

~~~text
CC-MKT nhận    = 93 × 70% = 65,10
CC-SALES nhận  = 93 × 30% = 27,90
Tổng chuyển   = 65,10 + 27,90 = 93,00
Sender credit = 93,00
Số dư IO sau  = 93,00 - 93,00 = 0
~~~

Bảng kiểm biến động của lần chạy, không phải tổng số dư toàn bộ cost center:

| Đối tượng | Giá trị trước settlement thuộc ca | Debit settlement | Credit settlement | Giá trị sau settlement thuộc ca |
|---|---:|---:|---:|---:|
| IO-EXPO-26 | 93,00 | 0 | 93,00 | 0 |
| CC-MKT | 0 | 65,10 | 0 | 65,10 |
| CC-SALES | 0 | 27,90 | 0 | 27,90 |
| **Tổng trong miền sender + hai receiver** | **93,00** | **93,00** | **93,00** | **93,00** |

Bảng giữ nguyên tổng chi phí thực trong miền đối chiếu này; nó chỉ chuyển vị trí chịu chi phí. CC-MKT và CC-SALES ngoài thực tế có thể đang có nhiều chi phí khác, nên phải lọc được phần nhận từ IO-EXPO-26 để so sánh.

Sau settlement:

| Câu hỏi | Giá trị tháng 6 |
|---|---:|
| Chi phí nguồn ròng của hội chợ đã phát sinh? | 93 |
| Order còn giữ số dư sau settlement? | 0 |
| Receiver nhận tổng cộng? | 93 |
| Commitment dịch vụ còn mở? | 20 |
| Assigned value trong giả định AVC của ca? | 113 |
| Budget còn lại trong ca? | 17 |

Bốn số 93, 0, 20 và 113 cùng đúng vì chúng trả lời các câu hỏi khác nhau. Việc order hết số dư không giải phóng 93 triệu budget theo giả định receiver của bài.

### 8.4. Tháng 7: hoàn tất nguồn và settlement kỳ tiếp theo

| Nhãn | Phát sinh tháng 7 | Chi phí nguồn tăng | Commitment sau bước liên quan |
|---|---|---:|---:|
| SV-02 | Hoàn thành và ghi nhận phần dịch vụ còn lại | 20 | 0 |
| GI-02 | Vật tư bổ sung | 2 | Không có PO mở liên quan trong ca |
| AC-02 | Hỗ trợ bổ sung 25 giờ × 0,20 | 5 | Không có commitment liên quan trong ca |
| **Tổng nguồn tháng 7** | | **27** | **0 cuối kỳ** |

Chi phí kỳ 6 đã được chuyển hết. Trước lần settlement kỳ 7, order đang giữ thêm 27 của tháng 7:

~~~text
Actual nguồn ròng lũy kế = 93 + 27 = 120
Settlement kỳ 6         = 93
Số dư trước settle kỳ 7 = 120 - 93 = 27

CC-MKT nhận kỳ 7        = 27 × 70% = 18,90
CC-SALES nhận kỳ 7      = 27 × 30% = 8,10
Tổng settle kỳ 7        = 27
Số dư order sau kỳ 7    = 0
~~~

Đối chiếu lũy kế:

| Chỉ tiêu | Tháng 6 | Tháng 7 | Lũy kế |
|---|---:|---:|---:|
| Chi phí nguồn ròng | 93,00 | 27,00 | 120,00 |
| Settlement credit order | 93,00 | 27,00 | 120,00 |
| CC-MKT nhận | 65,10 | 18,90 | 84,00 |
| CC-SALES nhận | 27,90 | 8,10 | 36,00 |
| Số dư order cuối từng kỳ | 0 | 0 | 0 tại cuối tháng 7 |

Số dư cuối kỳ là một trạng thái tại thời điểm, không phải luồng phát sinh để cộng hai tháng. Cột lũy kế của dòng cuối chỉ trình bày số dư tại cuối kỳ 7.

Đối chiếu toàn sự kiện:

~~~text
Chi phí nguồn 120 = receiver CC-MKT 84 + receiver CC-SALES 36
Order sau cả hai lần settlement = 0
Commitment mở cuối kỳ 7 = 0
Assigned value giả định cuối kỳ 7 = 120
Budget còn lại = 130 - 120 = 10
~~~

### 8.5. So với plan bằng chi phí nguồn, không dùng số dư order

| Nhóm chi phí | Plan toàn sự kiện | Actual nguồn ròng lũy kế | Actual − plan |
|---|---:|---:|---:|
| Dịch vụ ngoài | 70 | 60 − 5 + 20 = 75 | +5 |
| Vật tư | 20 | 18 + 2 = 20 | 0 |
| Hoạt động nội bộ | 30 | 20 + 5 = 25 | −5 |
| **Tổng** | **120** | **120** | **0** |

Tổng không lệch plan nhưng cơ cấu đã thay đổi: dịch vụ ngoài cao hơn 5, hoạt động nội bộ thấp hơn 5. Người phụ trách cần giải thích thay đổi nguồn lực, không chỉ ghi “đúng kế hoạch” dựa trên tổng.

Nếu lấy số dư order 0 so với plan 120, báo cáo sẽ nói chi phí thấp hơn kế hoạch 120; kết luận đó sai đối với mục tiêu phân tích sự kiện. Cần loại settlement ra khỏi lớp phân tích chi phí nguồn nhưng vẫn giữ settlement trong lớp đối chiếu số dư.

### 8.6. Giới hạn khi suy từ chi phí sự kiện ra chi phí toàn doanh nghiệp

Actual 120 của sự kiện có hoạt động nội bộ 25. Khoản này là chi phí nhận từ cost center cung cấp hoạt động, không phải một hóa đơn ngoài mới 25. Nếu tổng hợp toàn doanh nghiệp, phải xét cả phía credit của đối tượng cung cấp và phạm vi dữ liệu nguồn để tránh cộng trùng.

Trong ca này:

- Miền đối chiếu settlement là IO-EXPO-26, CC-MKT và CC-SALES.
- Cost center cung cấp hỗ trợ, ví dụ CC-TECH, nằm ngoài bảng settlement và đã được credit khi phân bổ hoạt động.
- Mệnh đề “120 chuyển từ order sang hai receiver” không đồng nghĩa “settlement tạo thêm 120 chi phí cho doanh nghiệp”.
- Cũng không thể chỉ từ tổng actual của order mà kết luận doanh nghiệp đã chi tiền ra ngân hàng 120.

Khi trình bày kết quả với người quản lý, ghi rõ đang nói về chi phí nguồn của sự kiện, số dư collector, chi phí receiver hay dòng tiền.

## 9. Đối chiếu kết quả settlement bằng ba lớp bằng chứng

### 9.1. Lớp 1: nguồn và phạm vi chọn

Trước khi cộng số, thống nhất company code, controlling area, fiscal year, period, currency, ledger/valuation nếu áp dụng, loại giá trị và tập đối tượng.

Một tổng 93 theo VND đối tượng không thể đối chiếu trực tiếp với một tổng khác dùng currency khác. Một báo cáo có statistical postings không thể cộng như báo cáo chỉ có real costs.

Bảng đối chiếu nguồn tháng 6 nên giữ ít nhất:

| Nhãn | Nhóm nguồn | Order | Giá trị | Tham chiếu cần tìm |
|---|---|---|---:|---|
| SV-01 | Dịch vụ ngoài | IO-EXPO-26 | +60 | PO/item và chứng từ ghi nhận |
| CM-01 | Dịch vụ ngoài | IO-EXPO-26 | −5 | Hóa đơn/phần dịch vụ được giảm giá |
| GI-01 | Vật tư | IO-EXPO-26 | +18 | Chứng từ xuất và vật tư |
| AC-01 | Hoạt động nội bộ | IO-EXPO-26 | +20 | Sender, activity type, 100 giờ, đơn giá |
| **Tổng** | | | **93** | |

Nếu có reversal, phải giữ liên kết giữa chứng từ gốc và chứng từ đảo. Không coi cả hai dòng là hai lần thực hiện công việc.

### 9.2. Lớp 2: chứng từ settlement và thay đổi số dư

Khi hệ thống có app phù hợp, có thể dùng Display Settlement Documents để kiểm lịch sử, sender/receiver, giá trị, journal entries và rule của lần chạy. Tính năng này được SAP mô tả tại [Display Settlement Documents — S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/4ecc16bf6e5d4c7092cf5dbad73c7cbe.html).

Với lần tháng 6, cần chứng minh:

~~~text
Settlement credit sender - tổng debit receiver = 93 - (65,10 + 27,90) = 0
Số dư sender sau - (trước - credit) = 0 - (93 - 93) = 0
Tỷ trọng CC-MKT = 65,10 / 93 = 70%
Tỷ trọng CC-SALES = 27,90 / 93 = 30%
~~~

Nếu số tổng cân nhưng receiver sai, kiểm tra vẫn chưa đạt. Một rule 100% về CC-ADMIN có thể đưa order về 0 nhưng không đáp ứng phê duyệt 70/30.

Cũng phải xác nhận lần thực hiện là update run, có chứng từ được ghi nhận; test run thành công chỉ chứng minh kết quả mô phỏng ở thời điểm đó.

### 9.3. Lớp 3: hoàn tất nghiệp vụ

Số dư 0 là một bằng chứng kế toán trong phạm vi chọn. Để kết thúc công việc, cần thêm:

- Chủ nhiệm xác nhận các phần việc đã hoàn tất.
- Mua hàng xác nhận PO/commitment còn mở đã được xử lý đúng nghĩa vụ.
- Kế toán xác nhận hóa đơn đến muộn, credit memo và điều chỉnh đã được xem xét.
- Controller xác nhận chi phí nguồn, plan/budget và receiver được đối chiếu.
- Người có trách nhiệm xác nhận trạng thái kết thúc theo quy định.

Trong ca tháng 6, chưa thể đóng hồ sơ sự kiện chỉ bằng số dư 0 vì còn commitment 20 và công việc tháng 7. Trong ca cuối tháng 7, các điều kiện số học đã đáp ứng, nhưng vẫn cần bằng chứng hoàn tất và không có chi phí ngoài danh sách.

## 10. Chạy lại, sửa sai và xử lý phát sinh muộn

### 10.1. Chạy lại không có nghĩa là phân bổ thêm toàn bộ lần trước

SAP mô tả việc chạy settlement lặp trong kỳ theo phần phát sinh kể từ lần trước, cùng những giới hạn liên quan đến kỳ và lịch sử settlement. Khi đảo, phải xét thứ tự các lần chạy; không tùy ý đảo một lần cũ trong khi bỏ qua các lần sau. Xem [Settlement Methods — SAP ERP](https://help.sap.com/docs/SAP_ERP_SPV/8cf202ad62c04521b934c06b4a898efd/4687d0531d8b4208e10000000a174cb4.html).

Ví dụ độc lập, không cộng vào ca hội chợ:

- Order N đã có actual nguồn 50 và đã settle đủ 50.
- Rule trong cùng kỳ vẫn là CC-A 60%, CC-B 40%.
- Sau đó ghi thêm một hóa đơn hợp lệ 4 trong chính kỳ đó.
- Không có settlement kỳ sau, không có thay đổi rule và không có phát sinh khác.

Kỳ vọng cần kiểm bằng test run:

~~~text
Actual nguồn sau bổ sung   = 54
Đã settlement trước        = 50
Phần còn cần chuyển        = 4
CC-A nhận thêm             = 4 × 60% = 2,40
CC-B nhận thêm             = 4 × 40% = 1,60
Receiver lũy kế            = 54
~~~

Nếu người dùng tự ghi thêm một bút toán 54 lên receiver, họ sẽ làm sai lịch sử. Dùng chức năng settlement được hỗ trợ, đọc kết quả phần chênh lệch và kiểm chứng từ được tạo.

Nếu kết quả khác 4, đừng ép kết quả theo phép trừ đơn giản ngay. Kiểm tra kỳ đang chạy, settlement type, nguồn đủ điều kiện, rule có hiệu lực, các lần đảo và các kỳ sau đã được xử lý hay chưa.

### 10.2. Sửa receiver của một lần đã ghi sổ

Tình huống độc lập: chi phí 50 đã settle 100% vào CC-WRONG, trong khi phê duyệt yêu cầu CC-RIGHT. Việc sửa master/rule thành CC-RIGHT không tự chứng minh 50 lịch sử đã được chuyển khỏi CC-WRONG.

Trình tự xử lý cần được lập thành hồ sơ:

1. Xác định chứng từ settlement sai và toàn bộ lần chạy có liên quan.
2. Xác định kỳ, trạng thái sender/receiver và các hạn chế xử lý.
3. Mô phỏng phương án đảo và ảnh hưởng đến các lần sau theo chức năng của hệ thống.
4. Thực hiện reversal theo thứ tự được hỗ trợ và quy trình kiểm soát kỳ.
5. Duy trì rule đúng, xác nhận hiệu lực và chạy test settlement lại.
6. Thực hiện update run, đối chiếu cả receiver cũ lẫn receiver mới.
7. Lưu liên kết chứng từ sai, reversal và chứng từ thay thế.

Đích kiểm chứng là phần 50 sai được triệt tiêu đúng trên CC-WRONG và phần 50 đúng xuất hiện trên CC-RIGHT, với lịch sử rõ ràng. Không chỉ kiểm order về 0, vì trước khi sửa order đã có thể bằng 0.

Nếu thay đổi receiver chỉ có hiệu lực cho công việc từ kỳ sau, đó là thay đổi tương lai. Không đảo lịch sử hợp lệ chỉ vì receiver tương lai khác receiver quá khứ. Phải tách yêu cầu “sửa sai đã ghi sổ” và “đổi trách nhiệm từ ngày mới”.

### 10.3. Hóa đơn sau TECO hoặc sau lần settlement cuối

Khi có hóa đơn đến muộn, cần xác định:

| Câu hỏi | Hướng kiểm tra |
|---|---|
| Hóa đơn thực sự thuộc công việc nào? | Hợp đồng/PO, nghiệm thu, người xác nhận |
| Order có đang cho phép nghiệp vụ cần ghi không? | System status, user status, khóa và thông báo |
| Nên ghi ở kỳ nào theo quy trình kế toán? | Ngày nghiệp vụ, kỳ được mở, phê duyệt điều chỉnh |
| Có commitment cũ hoặc actual đã ghi trước đó không? | PO history, chứng từ nhận và hóa đơn |
| Sau ghi nhận còn cần settle thêm bao nhiêu? | Source delta và lịch sử settlement |
| Có thể kết thúc lại hồ sơ khi nào? | Đối chiếu bổ sung và xác nhận của chủ nhiệm |

Không bỏ order chỉ vì status đang gây chặn rồi ghi thẳng vào một cost center bất kỳ. Làm vậy có thể làm báo cáo sự kiện thiếu chi phí. Cũng không tùy ý mở lại kỳ hay trạng thái; cần xử lý theo chức năng được phép và quy trình của doanh nghiệp.

Khi TECO vẫn cho phép một loại ghi nhận muộn, hệ thống cho phép giao dịch không đồng nghĩa hồ sơ đã được phê duyệt nghiệp vụ. Người kiểm tra vẫn phải xác nhận hóa đơn đúng công việc và không bị ghi trùng.

### 10.4. Số dư 0 và điều kiện đóng phụ thuộc thiết kế

Trong bài, chính sách yêu cầu chuyển hết chi phí hợp lệ trước khi đóng. Tuy nhiên không áp dụng mệnh đề “mọi real order đều bắt buộc số dư 0 trong mọi cấu hình”.

Settlement profile có các lựa chọn về yêu cầu settlement. Một số thiết lập đòi hỏi settle hết khi đóng/đánh dấu xóa; thiết lập khác có hành vi khác. Statistical order cũng không xử lý như real sender. Kiểm tra profile và thông báo thực tế trước khi kết luận có lỗi.

Về quản trị, dù cấu hình cho phép một trạng thái với số dư còn lại, doanh nghiệp vẫn cần quyết định ai chịu chi phí và lý do giữ số dư. Khả năng kỹ thuật và tiêu chí nghiệm thu của quy trình phải được mô tả riêng.

## 11. Quy trình thực hành có đầu ra kiểm chứng

Thực hành trên hệ thống đào tạo đúng edition, với dữ liệu mẫu được cấp. Các bước dưới đây mô tả mục tiêu và bằng chứng; thao tác màn hình cụ thể phải theo release và quyền được cung cấp.

### 11.1. Lựa chọn công cụ

| Mục đích | Công cụ có thể gặp | Giới hạn cần biết |
|---|---|---|
| Tạo/xem/sửa master | SAP GUI KO01/KO02/KO03 hoặc app được cấp | Không suy rằng mọi user đều có đủ quyền |
| Master qua Fiori | Manage Internal Orders (Version 2), F1604A | Không bao phủ mọi loại order/chức năng |
| Duy trì actual settlement rule | Manage Settlement Rules – Internal Orders, F5695 | Chỉ trong phạm vi app hỗ trợ |
| Xem actual line items | Báo cáo order line items của release | Kiểm loại giá trị, sign và phạm vi |
| Settlement | Chức năng individual/collective settlement được triển khai | Xác nhận test/update và tham số kỳ |
| Xem lịch sử kết quả | Display Settlement Documents hoặc chức năng tương đương | Nối tới sender, receiver và chứng từ |

Theo [Manage Internal Orders (Version 2)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/699834a4b3f54786bf02a7f311a844cd.html?locale=en-US), F1604A không tạo/quản lý model order hoặc investment order. Không dùng việc thiếu một thao tác trên app này để kết luận toàn hệ thống không có chức năng.

Theo [Manage Settlement Rules – Internal Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a5c0cb745d8e42bfba04c5e2015c571f.html), F5695 xử lý actual settlement rules, không hỗ trợ planned settlement; một số order/rule như statistical, closed, locked hoặc settlement to one receiver không sửa được trong app theo phạm vi tài liệu. Phải xác định đúng nguyên nhân trước khi coi đó là lỗi quyền hoặc lỗi cấu hình.

### 11.2. Trước khi có phát sinh

| Bước | Thực hiện | Đầu ra cần có |
|---|---|---|
| 1 | Xác nhận edition/release và mục tiêu công việc | Phạm vi có hỗ trợ internal order |
| 2 | Chọn real/statistical | Lý do chọn phù hợp luồng chịu chi phí |
| 3 | Tạo master bằng order type được cấp | Order, tổ chức, currency, người phụ trách |
| 4 | Đọc profile và dữ liệu mặc định | Biết nội dung nào từ cấu hình, nội dung nào nhập riêng |
| 5 | Nhập/duy trì plan và budget theo bài | Phân biệt tổng plan 120 và budget 130 |
| 6 | Duy trì rule được phê duyệt | Receiver 70/30, PER, đúng hiệu lực |
| 7 | Release theo quy trình | Giao dịch được phép, có bằng chứng phê duyệt |

Nếu bước 1 cho thấy hệ thống là Public Edition triển khai mới, chuyển yêu cầu sang giải pháp project phù hợp. Không tiếp tục tìm cách tái tạo giao diện internal order chỉ để giống ảnh chụp của một edition khác.

### 11.3. Trong kỳ

Người học ghi nhận hoặc truy vấn các phát sinh đã được chuẩn bị trong hệ thống đào tạo. Sau mỗi nhóm nguồn, cần nối chứng từ đến order và xác nhận real/statistical.

Với ca hội chợ, hồ sơ tối thiểu tháng 6 gồm:

~~~text
IO-EXPO-26
  SV-01: dịch vụ ngoài            +60
  CM-01: giảm giá dịch vụ          -5
  GI-01: vật tư                  +18
  AC-01: hoạt động nội bộ        +20
  Nguồn ròng                     93
  Commitment PO-01 còn mở        20
~~~

Một bước kiểm thực tế có giá trị là đi từ tổng 93 xuống từng nguồn rồi quay lại tổng. Chỉ chụp màn hình tổng không đủ giải thích vì sao order nhận đúng chi phí.

Đối với commitment, chọn đúng item PO và thời điểm báo cáo. Nếu dữ liệu đào tạo có thêm PR hoặc funds commitment ngoài đề, tách riêng và báo rõ khác biệt dữ liệu; không âm thầm cộng vào đáp án của ca.

### 11.4. Cuối kỳ

| Bước | Mục đích | Điều kiện chấp nhận của ca tháng 6 |
|---|---|---|
| Chốt phạm vi dữ liệu | Tránh so hai thời điểm khác nhau | Có thời điểm và bộ lọc thống nhất |
| Đối chiếu nguồn | Chứng minh số cần chuyển | Actual nguồn ròng 93 |
| Đối chiếu commitment | Biết phần việc chưa xong | Commitment 20 có PO/item hỗ trợ |
| Kiểm rule | Chuyển đến đúng trách nhiệm | 70/30, PER, đúng kỳ |
| Chạy test | Phát hiện lỗi trước ghi sổ | Kết quả 65,10 và 27,90; xử lý thông báo |
| Chạy update | Ghi settlement thật | Có log/chứng từ của lần chạy |
| Đối chiếu sau chạy | Chứng minh biến động đầy đủ | Order 0, receiver tăng đúng 93 |
| Cập nhật hồ sơ công việc | Quyết định tiếp tục hay hoàn tất | Chưa đóng vì còn phần tháng 7 |

Nếu có thay đổi nguồn giữa test và update, kết quả update có thể khác test hợp lệ trước đó. Ghi lại chênh lệch và tính lại kết quả mong đợi; không sửa bút toán để ép khớp ảnh test cũ.

### 11.5. Sau khi hoàn tất công việc

Đối với cuối tháng 7, lập phiếu kiểm chứng có các trường:

| Trường | Giá trị kỳ vọng trong ca |
|---|---|
| Chi phí nguồn ròng toàn sự kiện | 120 |
| Plan toàn sự kiện | 120 |
| Chênh lệch tổng actual − plan | 0, có giải thích cơ cấu +5/0/−5 |
| Receiver CC-MKT lũy kế | 84 |
| Receiver CC-SALES lũy kế | 36 |
| Tổng settlement lũy kế | 120 |
| Số dư order | 0 |
| Commitment còn mở | 0 |
| Budget hiện hành | 130 |
| Assigned value theo giả định ca | 120 |
| Budget còn lại theo giả định ca | 10 |
| Chứng từ chưa xử lý | Không có trong dữ kiện; cần xác nhận vận hành |
| Kết luận trạng thái | Đề nghị đóng sau khi đủ phê duyệt và kiểm tra hệ thống |

“Đề nghị đóng” không có nghĩa bài tự động thực hiện thao tác trên hệ thống thật. Nội dung thực hành phải ghi rõ trạng thái quan sát được và ai có quyền thực hiện bước kết thúc.

## 12. Chẩn đoán sai lệch theo dấu vết

| Dấu hiệu | Cần kiểm tra đầu tiên | Cách kết luận có căn cứ |
|---|---|---|
| Không ghi actual được | Order đúng chưa, status nào cấm, kỳ và quyền | Giữ thông báo lỗi và trạng thái có hiệu lực |
| Statistical order không chạy settlement | Statistical indicator và đối tượng chịu thật | Xác nhận thiết kế; không tạo bút toán giả để đưa về 0 |
| Actual chỉ có 55 thay vì 93 trong ca tháng 6 | Bộ lọc account/nguồn có bỏ vật tư và activity không | Tìm đủ 55 + 18 + 20 |
| Actual + commitment ra 173 thay vì 113 | Có cộng PO gốc 80 thay commitment còn lại 20 không | Đối chiếu giảm nghĩa vụ tại item |
| Settlement không chọn được receiver | Profile, loại receiver, master, tổ chức, kỳ hiệu lực | Chỉ sửa sau khi xác định điều kiện nào không đạt |
| Một nhóm nguồn chưa được settle | Mapping allocation/source, rule, tính đủ điều kiện | Tách account/nhóm nguồn bị thiếu |
| Order về 0 nhưng bộ phận sai chịu chi phí | Receiver trên chứng từ đã ghi và rule đã dùng | Tổng cân chưa đủ; phải đúng receiver |
| Budget không “trả lại” sau settlement | Assigned-value logic và loại receiver | Không dùng balance order thay cho AVC |
| Receiver tổng không bằng sender credit | Bộ lọc kỳ, currency, sign, real/statistical, reversal | So đúng một lần chạy trước khi mở rộng |
| Sau chạy lại receiver cao bất thường | Có bút toán nhập tay trùng, rule đổi, chọn nhầm kỳ không | Nối từng tăng thêm đến chứng từ |
| Sửa rule rồi báo cáo cũ vẫn sai receiver | Lịch sử settlement có được đảo/xử lý lại không | Thay đổi master không đủ thay lịch sử |
| TECO nhưng có actual mới | Loại nghiệp vụ, status và hóa đơn muộn | Chứng minh phát sinh được phép và hợp lệ |
| Order 0 nhưng còn PO | Commitment/PO chưa hoàn tất | Tách điều kiện kế toán khỏi nghĩa vụ mua |
| Chênh lệch plan báo tiết kiệm 120 | Báo cáo đang dùng balance sau settlement không | Dùng actual nguồn 120 để so plan 120 |

Cách làm hữu ích là đặt một giả thuyết có thể bác bỏ. Ví dụ: “Báo cáo thiếu 20 vì chưa chọn secondary cost account của hoạt động nội bộ.” Sau đó kiểm AC-01 và bộ lọc. Nếu AC-01 không có trong hệ thống, giả thuyết sai; cần quay về chứng từ nguồn thay vì tiếp tục sửa layout.

Không chọn giải pháp trước khi xác định lớp sai lệch. Một sai master, một sai chứng từ nguồn, một sai rule và một sai bộ lọc báo cáo có cách sửa khác nhau dù đều biểu hiện thành “chi phí không đúng”.

## 13. Bài tập độc lập: chương trình đào tạo nội bộ

Bài này độc lập với hội chợ IO-EXPO-26. Không cộng số của hai tình huống. Tự lập kết quả trước khi đọc phần tự đối chiếu.

### 13.1. Dữ kiện

Hệ thống đào tạo thuộc edition hỗ trợ internal order. Công ty dùng real overhead order IO-TRAIN-26 cho khóa đào tạo trong kỳ 8–9/2026, company code VN10, controlling area A100.

- Rule PER: CC-HR nhận 60%, CC-OPS nhận 40%, có hiệu lực cả hai kỳ.
- Profile cho phép settlement 100% các nguồn của bài; chính sách yêu cầu hết số dư trước khi đóng.
- Plan toàn công việc: dịch vụ ngoài 60, vật tư 12, hỗ trợ nội bộ 18; tổng 90.
- Current budget 100, không có cập nhật budget.
- Commitment management và AVC đang hoạt động.
- Receiver là cost center không kiểm soát budget trong logic assigned value của bài.
- Không có số dư đầu kỳ, thuế, ngoại tệ, doanh thu, vốn hóa hoặc nguồn ngoài danh sách.
- Đơn vị: triệu VND; chỉ tính chi phí ghi nhận một lần, dù có nhiều chứng từ logistics/invoice liên quan.

Kỳ 8:

| Phát sinh | Giá trị |
|---|---:|
| PO dịch vụ ngoài tổng | 64 |
| Phần dịch vụ đã thực hiện và ghi nhận actual | 48 |
| Vật tư đã xuất vào order | 12 |
| Hỗ trợ nội bộ đã phân bổ | 15 |
| Credit memo giảm giá phần dịch vụ đã thực hiện | 3 |
| Commitment còn mở cuối kỳ theo hệ thống | 16 |

Credit memo không hủy phần dịch vụ chưa thực hiện. Chưa có settlement trước thời điểm tính số nguồn kỳ 8.

Kỳ 9:

| Phát sinh | Giá trị |
|---|---:|
| Thực hiện và ghi nhận phần dịch vụ còn lại | 16 |
| Hỗ trợ nội bộ bổ sung | 2 |
| Commitment còn mở cuối kỳ | 0 |

Không có phát sinh khác. Sau kỳ 8 đã settlement thành công toàn bộ phần đủ điều kiện đúng rule; kỳ 9 cần tiếp tục xử lý.

### 13.2. Yêu cầu

1. Tính actual nguồn ròng kỳ 8, actual + commitment và budget còn lại theo giả định AVC.
2. Tính số tiền settlement kỳ 8 cho mỗi receiver và số dư order sau chạy.
3. Giải thích vì sao không lấy actual kỳ 8 cộng nguyên giá PO 64.
4. Tính actual nguồn kỳ 9, settlement kỳ 9 và receiver lũy kế cuối công việc.
5. So actual nguồn lũy kế với plan theo từng nhóm chi phí; nêu một phát hiện quản trị dù tổng không lệch.
6. Phản biện nhận định: “Sau settlement kỳ 8 order về 0 nên budget khả dụng trở lại 100 và có thể đóng ngay.”
7. Một thực tập sinh định ghi thêm 15 vào CC-HR và 15 vào statistical order để “bù chi phí nội bộ còn thiếu”. Cần kiểm tra gì và vì sao không làm theo đề xuất này ngay?
8. Nếu lần settlement kỳ 8 thực tế đã ghi 100% về CC-HR, chỉ sửa rule thành 60/40 có đủ sửa lịch sử không? Nêu bằng chứng cần thu thập.
9. Nêu ít nhất năm điều kiện phải kiểm trước khi đề nghị đóng sau kỳ 9.
10. Nếu hệ thống thực hành là Public Edition triển khai mới, hướng thiết kế thay thế là gì?

### 13.3. Mẫu bảng tự làm

| Chỉ tiêu | Kỳ 8 | Kỳ 9 | Lũy kế hoặc cuối kỳ 9 |
|---|---:|---:|---:|
| Actual nguồn ròng | ? | ? | ? |
| Commitment cuối kỳ | ? | ? | Không cộng số dư hai kỳ |
| Settlement CC-HR | ? | ? | ? |
| Settlement CC-OPS | ? | ? | ? |
| Số dư order sau settlement | ? | ? | ? |
| Assigned value theo giả định | ? | ? | ? |
| Budget còn lại theo giả định | ? | ? | ? |

Đối với assigned value và budget còn lại, ghi rõ là giá trị lũy kế tại cuối mỗi kỳ trong phạm vi budget tổng của bài.

## 14. Tự đối chiếu bài tập

### 14.1. Kỳ 8

~~~text
Actual nguồn ròng = 48 + 12 + 15 - 3 = 72
Commitment còn mở = 16
Actual + commitment = 72 + 16 = 88
Budget còn lại = 100 - 88 = 12

CC-HR nhận  = 72 × 60% = 43,20
CC-OPS nhận = 72 × 40% = 28,80
Tổng nhận   = 72
Số dư order sau settlement = 72 - 72 = 0
~~~

PO 64 gồm phần đã thực hiện 48 và phần còn lại 16 trước tác động giảm giá của phần thực hiện. Actual đã có chi phí 48; cộng thêm toàn bộ 64 sẽ đếm phần đã thực hiện hai lần. Credit memo làm actual dịch vụ còn 45, trong khi commitment vẫn 16 theo dữ kiện.

### 14.2. Kỳ 9 và lũy kế

~~~text
Actual nguồn kỳ 9 = 16 + 2 = 18
CC-HR nhận kỳ 9   = 18 × 60% = 10,80
CC-OPS nhận kỳ 9  = 18 × 40% = 7,20

Nguồn lũy kế     = 72 + 18 = 90
CC-HR lũy kế     = 43,20 + 10,80 = 54
CC-OPS lũy kế    = 28,80 + 7,20 = 36
Tổng receiver    = 54 + 36 = 90
Số dư cuối       = 0
Commitment cuối  = 0
Assigned value cuối theo giả định = 90
Budget còn lại cuối = 100 - 90 = 10
~~~

Bảng kết quả:

| Chỉ tiêu | Cuối kỳ 8 | Phát sinh kỳ 9 hoặc cuối kỳ 9 theo nhãn | Lũy kế/cuối công việc |
|---|---:|---:|---:|
| Actual nguồn ròng | 72 | 18 phát sinh kỳ 9 | 90 |
| Commitment | 16 | 0 cuối kỳ 9 | 0 |
| Settlement CC-HR | 43,20 | 10,80 phát sinh kỳ 9 | 54 |
| Settlement CC-OPS | 28,80 | 7,20 phát sinh kỳ 9 | 36 |
| Số dư order sau chạy | 0 | 0 cuối kỳ 9 | 0 |
| Assigned value theo giả định | 88 | 90 cuối kỳ 9 | 90 |
| Budget còn lại theo giả định | 12 | 10 cuối kỳ 9 | 10 |

Không cộng 88 và 90 để tính assigned value toàn công việc: đây là hai giá trị lũy kế ở hai thời điểm, trong đó commitment kỳ 8 được thay thế bằng actual khi thực hiện phần còn lại.

### 14.3. Chênh lệch cơ cấu

| Nhóm chi phí | Plan | Actual nguồn toàn công việc | Actual − plan |
|---|---:|---:|---:|
| Dịch vụ ngoài | 60 | 48 − 3 + 16 = 61 | +1 |
| Vật tư | 12 | 12 | 0 |
| Hỗ trợ nội bộ | 18 | 15 + 2 = 17 | −1 |
| **Tổng** | **90** | **90** | **0** |

Dịch vụ ngoài vượt plan 1 được bù bởi hỗ trợ nội bộ thấp hơn plan 1. Người quản trị cần xác định có thay đổi cách thực hiện hay đơn giá/khối lượng, thay vì chỉ xác nhận tổng đúng 90.

### 14.4. Nhận định về budget và đóng order

Nhận định ở câu 6 sai vì:

- Số dư 0 sau settlement phản ánh chi phí đã chuyển đi, không phải chưa sử dụng budget.
- Assigned value kỳ 8 của bài vẫn 88 do actual nguồn 72 và commitment 16.
- Budget còn lại là 12 theo giả định, không phải 100.
- Commitment 16 còn mở và còn nghiệp vụ kỳ 9 nên chưa đủ điều kiện kết thúc công việc.

Trong vận hành, cần xác nhận logic AVC thực tế; không áp công thức giản lược của bài cho mọi loại receiver hay mọi loại giá trị.

### 14.5. Đề xuất ghi “bù” và câu hỏi statistical

Khoản hỗ trợ nội bộ 15 đã nằm trong actual nguồn 72. Trước khi ghi bất kỳ điều chỉnh nào, kiểm activity allocation gốc, sender, receiver, loại giá trị, bộ lọc account và mục đích của statistical order được nhắc đến.

Nếu thực tập sinh cộng thêm 15 như một chi phí mới chỉ vì chưa nhìn thấy trên layout, họ sẽ đếm lại phần đã ghi nhận. Nếu vừa ghi real cost center vừa có statistical order trên cùng giao dịch, cũng không cộng hai góc nhìn để coi thành hai khoản chi phí thực.

Không tự tạo thêm statistical order để thay đổi thiết kế real collector đang dùng. Mọi điều chỉnh phải xác định chứng từ nào sai hoặc thiếu và dùng nghiệp vụ sửa phù hợp.

### 14.6. Receiver lịch sử sai

Chỉ sửa rule thành 60/40 chưa đủ chứng minh chi phí kỳ 8 đã đúng. Cần chứng từ settlement đã ghi, tỷ lệ/receiver đã sử dụng, lịch sử reversal, kỳ xử lý và các lần chạy sau.

Nếu kỳ 8 thực sự đã chuyển 72 hoàn toàn về CC-HR, phần đúng sau xử lý lịch sử phải là CC-HR 43,20 và CC-OPS 28,80. Hồ sơ sửa phải chứng minh giảm phần CC-HR nhận thừa 28,80 và ghi phần CC-OPS còn thiếu 28,80 bằng trình tự được hệ thống hỗ trợ. Không tự ghi tay thêm 28,80 cho CC-OPS mà bỏ phần thừa trên CC-HR.

### 14.7. Điều kiện kết thúc và edition

Trước khi đề nghị đóng cuối kỳ 9, ít nhất phải kiểm:

1. Actual nguồn toàn công việc đủ 90 và có chứng từ hỗ trợ.
2. Receiver đúng 54/36, tổng settlement 90, không có lần chạy sai chưa xử lý.
3. Số dư order đúng yêu cầu profile và chính sách, trong bài là 0.
4. Commitment/PO còn mở bằng 0 có bằng chứng hoàn tất, không chỉ do bộ lọc.
5. Hóa đơn muộn, credit memo và điều chỉnh đã được xác nhận.
6. Plan/budget được đối chiếu, không dùng balance thay cho chi phí nguồn.
7. Status, kỳ và quyền cho phép thao tác kết thúc theo quy trình.
8. Chủ nhiệm công việc và bên kiểm soát đã xác nhận hồ sơ.

Với Public Edition triển khai mới, phân tích yêu cầu theo project/WBS và phạm vi Project Financial Control phù hợp. Không dùng ngoại lệ legacy của khách hàng cũ làm thiết kế mặc định.

## 15. Hồ sơ bàn giao một order đã đối chiếu

Một bản bàn giao hữu ích có thể ngắn nhưng phải nối được các lớp dữ liệu:

~~~text
Công việc / order:
Edition, release, company code, controlling area:
Phạm vi kỳ, currency và loại giá trị:

Thiết kế:
  Real/statistical:
  Owner:
  Profile và điều kiện kết thúc:
  Rule, receiver, tỷ lệ, hiệu lực:

Nguồn:
  Chi phí nguồn ròng:
  Chứng từ FI/MM/activity và điều chỉnh:
  Commitment còn mở và PO/item:

Settlement:
  Các lần chạy test/update:
  Chứng từ settlement/reversal:
  Sender credit:
  Receiver debit:
  Số dư còn lại và lý do:

Quản trị:
  Actual nguồn so với plan:
  Budget và assigned value theo cấu hình:
  Hóa đơn muộn / nghĩa vụ còn lại:
  Người xác nhận và trạng thái kết thúc:
~~~

Đối với IO-EXPO-26, hồ sơ đạt yêu cầu phải giải thích được đồng thời nguồn 120, receiver 84/36, số dư 0, commitment 0 và budget còn lại 10 theo giả định. Khi mỗi con số có mục đích và dấu vết riêng, người kiểm tra mới có thể phân biệt một hoạt động đã hoàn tất với một order chỉ vừa được đưa về số dư 0.
