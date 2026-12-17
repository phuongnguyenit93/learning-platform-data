# Kiểm soát thay đổi đơn mua sau phê duyệt hoặc sau khi đã nhận hàng

Một PO đã được duyệt không có nghĩa mọi thay đổi sau đó đều bị khóa. Một PO cho sửa giá cũng không có nghĩa các phiếu nhập kho hoặc hóa đơn cũ sẽ tự đổi theo. Khi đã có nhận hàng, nhận dịch vụ hoặc invoice, thay đổi đơn mua tác động đồng thời đến cam kết thương mại, quyền phê duyệt, dữ liệu nhận tiếp và kế toán.

Kiểm soát cần trả lời: **ai được sửa trường nào, ở trạng thái nào, thay đổi có cần duyệt lại không, supplier nhận phiên bản nào, và chứng từ đã ghi được giữ hoặc điều chỉnh bằng quy trình nào**. Bài dùng case giả lập CHG-08 để nối các điểm này thành một bộ kiểm có thể thực hiện.

Mọi số liệu và quy tắc case là dữ liệu học tập tự chứa. Bài không xác nhận đã thao tác trên tenant thật, không gửi thay đổi cho supplier thật và không thay thế thiết kế workflow/authorization của môi trường được triển khai.

## 1. Phạm vi kiểm soát

### 1.1. Năm lớp độc lập nhưng liên quan

| Lớp | Câu hỏi |
|---|---|
| Khả năng sửa dữ liệu | Field có được đổi trong app/API và trạng thái này không? |
| Quyền actor | Người này có quyền change đúng PO/plant/purchasing scope không? |
| Phê duyệt | Phiên bản nội dung mới có được duyệt đúng rule không? |
| Truyền thông | Output/change message và xác nhận supplier có phản ánh bản mới không? |
| Logistics/kế toán | Open quantity, receipt, invoice, stock/cost object và clearing bị ảnh hưởng thế nào? |

Một lớp đạt không thay thế các lớp khác. Buyer lưu được PO không chứng minh approver đã duyệt bản mới. Workflow approved không chứng minh carrier hoặc supplier nhận đúng change output. Supplier đồng ý giá mới không tự sửa giá trị material document đã post.

### 1.2. Những trạng thái phải phân biệt

| Trạng thái nghiệp vụ | Điều cần kiểm |
|---|---|
| Chưa gửi duyệt | Các trường có thể nhập/sửa theo quyền và validation |
| Đang duyệt | Có withdraw/rework/edit không, workflow cũ xử lý thế nào? |
| Đã duyệt, chưa gửi supplier | Thay đổi critical có reset/restart, output có bị giữ đúng policy? |
| Đã gửi supplier, chưa có follow-on | Cần thay đổi nội dung và truyền đúng phiên bản |
| Đã nhận một phần | Phân biệt quantity đã nhận và phần còn mở |
| Đã nhận đủ, chưa invoice | Receipt history đã post; giá/assignment thay đổi bị ràng buộc |
| Đã invoice một phần/đủ | Cần invoice correction/value adjustment riêng nếu có sai |
| Đã payment/clearing | Có thêm tác động AP/payment cần được giao đúng nhóm |
| Đã deletion/delivery completed/final invoice | Các indicators không tự xóa history, stock hoặc liability |

Tên status thực tế tùy product/app. Không dịch một status “Sent” thành “mọi hàng đã nhận” hoặc “Follow-On Documents” thành “đã hoàn tất toàn bộ”.

### 1.3. Phạm vi sản phẩm và cơ chế phê duyệt

Trước thực hành, ghi product, edition, release, document type, app/API, loại purchasing process và cơ chế đang dùng:

- Classic release strategy/release procedure phù hợp.
- Flexible workflow của local PO.
- Central approval/centrally managed PO nếu được triển khai.
- Quy trình ở hệ thống tích hợp như Ariba/SRM, nếu thực sự thuộc kiến trúc.
- Custom logic/validation có tác động.

Không dùng hướng dẫn workflow của PR, contract, SRM hoặc central PO để kết luận hành vi local S/4HANA PO. Cùng từ “restart” nhưng scenario, task và controls khác nhau.

Bài trọng tâm local PO S/4HANA, đồng thời nêu cách tách classic/flexible. Không giả định mọi tenant có cả hai cơ chế cùng áp cho một document.

## 2. Nguyên tắc sửa PO và giữ chứng từ gốc

### 2.1. Nội dung đang mở khác dữ liệu đã post

~~~text
PO hiện tại:
  quantity/price/date/receiver và các controls cho quy trình tiếp theo.

Chứng từ đã post:
  material document, accounting document, SES/acceptance,
  supplier invoice, credit/debit và history liên quan.

Thay PO:
  không tự ghi đè trực tiếp nội dung chứng từ đã post.
~~~

Một invoice sau có thể lấy kỳ vọng giá mới từ PO và tạo price difference theo cơ chế. Đó là posting mới/điều chỉnh, không phải material document cũ bị đổi giá trị âm thầm.

Muốn sửa một receipt sai, cần reversal/correction phù hợp receipt. Muốn phản ánh hàng thực trả supplier, cần return process phù hợp. Muốn sửa invoice/value, cần invoice cancellation, credit memo hoặc subsequent debit/credit đúng nghiệp vụ. Không chọn một cách chỉ vì nó làm số dư về 0.

### 2.2. Chốt yêu cầu thay đổi trước chọn trường

Một change request cần có:

| Trường | Nội dung |
|---|---|
| Mã thay đổi | Nhận diện duy nhất |
| PO/item và baseline | Bản nội dung đã được duyệt/sent |
| Lý do | Thay nhu cầu, thương lượng giá, sửa nhập sai hay thực trả hàng |
| Phạm vi | Chỉ phần chưa nhận hay cả lượng đã nhận/invoiced? |
| Giá trị cũ/mới | Quantity, price, dates, charges, receiver, totals |
| Chứng từ phụ thuộc | GR, SES, invoice, inbound delivery, commitments |
| Ràng buộc | App/field/history, period, stock coverage, authorization |
| Phê duyệt | Rule, approvers và nội dung cần duyệt |
| Supplier | Có cần change output/acknowledgement theo quy trình? |
| Kế toán | Posting/difference/clearing có thể phát sinh |
| Cách thực hiện | Sửa item, tách item/new PO hoặc correction riêng |
| Bằng chứng | Before/after, workflow, output, history và readback |

“Đổi giá lên 110.000” chưa đủ. Cần biết giá mới cho toàn 100 EA, chỉ 60 EA chưa nhận, hay chỉ chênh của 40 EA đã invoice. Ba yêu cầu có cách xử lý và giá trị khác nhau.

### 2.3. Mỗi thay đổi cần baseline không mơ hồ

Lưu dữ liệu đã duyệt và trạng thái trước sửa. Không chỉ chụp PO hiện tại sau thay đổi rồi không còn biết approver đã phê duyệt con số nào.

Baseline tối thiểu:

~~~text
Document/category/type/item:
Quantity/UoM/price unit:
Conditions/net value/currency:
Delivery schedule/performance period:
Account assignments:
GR/IR/SES controls:
Current release/approval state:
Latest relevant workflow/release decision:
Output/version đã phát hành:
Posted history và open quantities:
Actor/time/source application:
~~~

Nếu một integration vẫn cập nhật PO song song, cần kiểm ownership và cơ chế tránh ghi đè. Không lấy bản export cũ để cập nhật toàn bộ PO mới rồi vô tình khôi phục giá/receiver đã thay.

## 3. Classic release procedure và flexible workflow

### 3.1. Classic release: đọc changeability và release indicator

Trong classic release, khả năng đổi và việc reset release phụ thuộc release strategy/indicator, changeability, các giá trị/characteristics liên quan và cấu hình. Không mặc định mọi tăng giá đều reset hoặc mọi giảm giá đều giữ release.

Các điểm cần chụp:

- Release group/strategy/code nếu scope dùng.
- Release indicator và changeability hiệu lực.
- Value-change tolerance hoặc controls tương ứng nếu có.
- Data/characteristics được dùng phân loại.
- Trạng thái trước/sau save.
- Release code/actor có quyền xử lý bản mới.
- Output control liên quan release.

SAP có nội dung hỗ trợ về điều kiện reset tại [Why Is the Release Strategy Not Reset](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362167913.html). Không dùng một con số changeability lấy từ ví dụ làm khuyến nghị mặc định; đọc cấu hình thực tế và documentation của release đang chạy.

Nếu version management được kích hoạt, một số bước release có điều kiện version hoàn tất. SAP mô tả trong [Release Purchase Order — Single-Screen Transaction](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/ef7db65334e6b54ce10000000a174cb4.html?q=flexible+workflow).

### 3.2. Flexible workflow: restart là rule của đúng scenario

Flexible workflow có start conditions, steps/step conditions, agent determination, exception handling và restart controls. Thay đổi relevant có thể dẫn đến một workflow mới theo settings/custom logic.

SAP mô tả restart và các lựa chọn tại [Manage Workflows for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/46c9e5b6ba7a4feeb920ca1cbad68c73.html).

Cần xác nhận:

~~~text
Workflow scenario và active definition:
Start conditions và thứ tự xét:
Step conditions/approvers:
Restart-relevant fields/rules:
Custom logic có override không:
Automatic release/fallback behavior:
Trạng thái document và workflow instance trước/sau:
~~~

Không tự dùng danh sách field ở một release như danh sách bất biến. Một price/quantity/date/receiver thay đổi có tác động thế nào phải được map bằng rule và kiểm actual behavior.

### 3.3. Start condition, step condition và restart condition khác nhau

| Rule | Câu hỏi |
|---|---|
| Start | PO này dùng workflow nào? |
| Step | Trong workflow đó, bước/approver nào được áp dụng? |
| Restart | Thay đổi nào khiến nội dung phải đi lại quy trình? |
| Field/authorization | Actor có được sửa field không? |
| Output/follow-on control | Khi chưa duyệt bản mới, hành động tiếp theo nào được phép? |

Nếu chỉ bổ sung step finance khi value cao nhưng không restart khi tăng value, PO đã approved có thể không đi qua step mới như policy mong muốn. Ngược lại, restart đúng nhưng agent finance không xác định được vẫn không hoàn tất duyệt.

Không gọi workflow “không restart” là lỗi trước khi biết rule; nhưng nếu rule đã yêu cầu restart mà không có instance/decision phù hợp, ghi FAIL dù PO vẫn saved.

### 3.4. Custom logic và override

Trong scope hỗ trợ, SAP có BAdI cho logic restart PO. [How to Configure the Flexible Workflow for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/c1acc9fa4c2041be952bb7c1c8f902ae.html?locale=en-us) nêu logic MMPUR_PO_WORKFLOW_RESTART.

Nếu có implementation, ghi phiên bản, inputs và kết quả/trace được phép. Không chỉ kiểm configuration activity rồi bỏ qua custom logic đang tác động. Không copy BAdI của PR hoặc centrally managed PO sang local PO.

Bài không yêu cầu viết code hay bật business switch để thử. Chọn cách cấu hình được môi trường cho phép; một switch không đảo được không phải thao tác lab cần tự làm.

### 3.5. Thiếu agent, error, restart và resume

Restart tạo lần xử lý mới theo cơ chế; resume sau lỗi tiếp tục instance/bước phù hợp. Cancel một work item không tự đặt document thành approved.

Khi không tìm được approver:

1. Giữ document/workflow state thực tế.
2. Kiểm responsible person/team/relationship/rules.
3. Sửa đúng nguyên nhân theo quyền.
4. Dùng action hỗ trợ phù hợp.
5. Đọc lại current instance và document state.
6. Không chuyển automatic release chỉ để hết error.

Automatic/default workflow behavior cần được kiểm có chủ đích. Nếu policy yêu cầu finance mà không bước nào khớp, tự release ngoài ý định là khoảng trống controls, không phải kết quả được chấp nhận vì hệ thống không báo lỗi.

## 4. Ma trận trường thay đổi và hậu quả

### 4.1. Không chỉ giá trị tiền mới quan trọng

| Field/nhóm | Tác động cần phân tích |
|---|---|
| Quantity/schedule line | Nhu cầu, open quantity, supplier commitment, scale và total |
| Net price/conditions | Valuation kỳ vọng, invoice tolerance, pricing source/charges |
| Currency/price unit/UoM | Cơ sở amount; nhiều trường có hạn chế khi đã có history |
| Supplier/invoicing party | Bên nhận order/liability, giới hạn header sau follow-on |
| Material/service/plant | Bản chất hàng, receiving organization và field restrictions |
| Delivery date/address | Nhu cầu kế hoạch, inbound/transport và cam kết supplier |
| Account assignment | Cost center/order/asset/WBS và owner chi phí |
| GR/IR/GR-based IV/non-valuated controls | Cách follow-on và thời điểm hạch toán |
| Freight/limit/expected/overall | Chi phí/phạm vi mua và cap |
| Item deletion/completion flags | Phần còn mở, output và follow-on behavior |
| Text/attachment | Có thể chỉ nội bộ hoặc thay specification/cam kết quan trọng |

Text không luôn là thay đổi nhỏ. “Ghi chú nội bộ để tra cứu” khác “đổi tiêu chuẩn vật liệu/đóng gói” trong text in supplier. Policy phải phân biệt nội dung ảnh hưởng hợp đồng, không chỉ datatype text.

### 4.2. Field editable không đồng nghĩa được sửa đúng nghiệp vụ

Sau follow-on, một app có thể khóa material/plant/UoM/receipt indicators/account assignment và fields khác. App khác/API có scope riêng.

SAP mô tả một tập restrictions ở trạng thái Follow-On Documents trong [Manage Purchase Orders — S/4HANA 2023](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/ecc316567879bf45e10000000a4450e5.html?locale=en-US&state=PRODUCTION&version=2023.latest).

Dùng nguồn đó để biết cần kiểm, không khẳng định mọi field bị khóa giống nhau trong mọi release. Nếu GUI sửa được mà Fiori không hỗ trợ, chọn kênh được phép theo thiết kế; không bypass bằng direct table update.

### 4.3. Change authorization và approval authorization

Buyer có quyền change không tự có quyền approve. Approver đọc/duyệt không tự được quyền post invoice hoặc sửa account assignment. Warehouse receiver không tự được sửa giá.

Ma trận role của lab:

| Vai trò | Công việc | Ca âm ví dụ theo policy case |
|---|---|---|
| BUY-08 | Đề xuất/lưu thay đổi được phép | Không tự duyệt thay đổi do mình tạo |
| APR-M08 | Duyệt nghiệp vụ theo ngưỡng | Không thay vai finance khi cần hai bước |
| APR-F08 | Duyệt tài chính theo điều kiện | Không tự post receipt để hoàn tất bằng chứng |
| WH-08 | Đọc PO có hiệu lực, nhận hàng theo quyền | Không sửa giá/receiver từ vai kho |
| AP-08 | Kiểm/post invoice theo flow | Không sửa PO để vượt tolerance |
| CTRL-08 | Đối chiếu/history/audit trong scope | Không mặc định có quyền thay nghiệp vụ |
| WF-ADMIN | Chẩn đoán workflow theo quyền | Không dùng admin session thay kết quả buyer/approver |

Đây là nhãn vai trò giả lập, không phải các accounts đã tồn tại. Map account thử và quyền thực tế. Nếu một tổ chức cho approver sửa một số nội dung, phải có rule cụ thể và audit, không áp cấm tuyệt đối ngoài yêu cầu case.

## 5. PO history: chốt điều đã xảy ra trước khi sửa

### 5.1. Tập chứng từ phụ thuộc cần kiểm

| Nhóm | Cần đọc |
|---|---|
| Schedule/confirmation | Quantity/date được supplier xác nhận, inbound delivery liên quan |
| Goods receipt | Gross/net quantity, value, posting date, reversal/return references |
| Service entry | Created/accepted/canceled state, service quantities/value và receiver |
| Invoice | Posted/parked/blocked, quantity/value, subsequent debit/credit, cancellation |
| Accounting | Inventory/consumption/asset, GR-IR, price difference, payable |
| Output | Bản PO/change message đã phát hành, nội dung và trạng thái gửi |
| Approval | Nội dung/amount đã duyệt, decisions và phiên bản liên quan |
| Commitments/budget | Measure và quy tắc update, không nhầm với actual |
| Integration | Hệ thống sở hữu, inbound/outbound messages và xử lý retry |

Không chỉ xem item overview. Một PO báo open quantity 60 nhưng inbound delivery đã có cho 60 là tình huống khác PO chưa có xác nhận supplier.

### 5.2. Quantity ròng cần có original và reversal

~~~text
Net GR quantity
  = GR hợp lệ
    - các reversal/returns được phân loại đúng phạm vi.

Net invoice quantity
  = invoices có quantity
    - credit/cancellation có tác động quantity tương ứng.

Subsequent debit/credit chỉ value
  không tự thay net invoice quantity.
~~~

Không gộp mọi loại history amount với cùng dấu. Return vật lý, cancellation do nhập sai và value-only credit có ý nghĩa khác.

Một report có delivery-completed flag có thể hiển thị open quantity 0 theo định nghĩa dù phép trừ ordered minus received còn dương. Ghi cả raw quantities và status/control, không chỉ một cột “open”.

### 5.3. Thời gian và các phiên bản cutoff

Các ngày cần phân biệt:

- Ngày thương lượng hoặc yêu cầu thay đổi.
- Ngày sửa/lưu PO.
- Ngày quyết định phê duyệt.
- Ngày gửi/nhận change output.
- Ngày giao/nhận vật lý.
- Posting date của GR/invoice/correction.
- Entry timestamp và thời điểm lấy báo cáo.

Không suy một price change được đồng ý ngày 15 đã có hiệu lực cho mọi receipt từ đầu tháng. Phạm vi thương mại phải được xác nhận và phản ánh qua cách xử lý hỗ trợ.

Nếu một invoice được nhập muộn nhưng posting vào kỳ cũ theo quy trình được phép, snapshot trước/sau có thể khác. Đính kèm cutoff, không ghi đè bằng chứng trước thay đổi.

### 5.4. Change documents, version management và workflow log

Ba nguồn khác nhau:

| Nguồn | Chứng minh chính |
|---|---|
| Change documents | Field nào đổi từ gì sang gì, actor và thời điểm |
| Version management nếu bật | Phiên bản nghiệp vụ theo controls của Purchasing |
| Workflow/release log | Ai duyệt/quyết định ở bước nào cho nội dung tương ứng |
| Output archive/history | Bản nào đã gửi và nội dung gửi |
| PO history/posting documents | GR/IR/SES/điều chỉnh đã phát sinh |

Change log không tự là approval. Version number không tự chứng minh supplier đã nhận. Workflow history không thay posting document.

SAP mô tả Version Management là phần mở rộng của change documentation tại [Version Management](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362167981.html?version=1.0). Không khẳng định chỉ cần bật version là mọi field/text trung gian đều có một bản độc lập theo ý người học.

Nếu không dùng version management, vẫn cần baseline/change/output evidence theo công cụ triển khai. Nhãn V0/V1 trong case là nhãn tài liệu để đối chiếu, không tự là số version SAP đã tạo.

## 6. Output và xác nhận supplier

### 6.1. Approved khác Sent và Accepted

~~~text
Nội dung được duyệt
  → output được tạo/đủ điều kiện gửi
  → output được truyền thành công
  → supplier nhận/đồng ý theo quy trình
  → nhận hàng theo cam kết đã có hiệu lực.
~~~

Mỗi mũi tên cần cơ chế/bằng chứng riêng. Một message kỹ thuật success chưa đủ chứng minh supplier chấp thuận thay đổi giá hoặc hủy phần chưa giao.

Bài không dùng email/tool gửi supplier. Trong lab chỉ preview/test channel hoặc evidence giả được phép; mọi trạng thái supplier acceptance là expected hoặc fixture có nguồn.

### 6.2. Kiểm nội dung output sau thay đổi

Đối chiếu:

- PO/item, revision/reference và ngày.
- Quantity/UoM/price unit.
- Price/conditions, total và currency.
- Schedule/delivery address/specifications.
- Phần đã nhận giữ history, phần còn đặt có thay đổi gì.
- Cancellation/deletion hoặc replacement item có được thể hiện đúng.
- Supplier/invoicing party/recipient.
- Trạng thái bản cũ và bản mới.
- Không phát hành một bản chưa được duyệt theo policy.

SAP nêu việc sửa PO đã Sent có thể dẫn tới regeneration output nếu áp dụng tại [Manage Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/38cbf557c328be12e10000000a4450e5.html).

Không mặc định save luôn gửi email mới hoặc luôn chỉ gửi phần delta. Chọn output framework/version và controls thực tế, đọc payload/PDF/test message tương ứng.

### 6.3. Khi supplier không chấp nhận bản mới

Không giữ một PO nội bộ đã đổi rồi coi cam kết ngoài đã thay. Cần theo quy trình thương mại: làm rõ phần đã giao, phần đang vận chuyển, giá/quantity còn hiệu lực và phương án hủy/tạo mới nếu cần.

Bài không đưa kết luận pháp lý về hiệu lực hợp đồng. Người thực hành dùng policy và bằng chứng thương lượng được tổ chức chấp nhận; nhiệm vụ SAP là phản ánh đúng quyết định đó, không tự tạo sự đồng thuận bằng field change.

### 6.4. Ca âm output

Policy lab yêu cầu bản critical change chưa được duyệt không được phát hành như bản mua có hiệu lực. Kiểm thực tế:

1. BUY-08 lưu thay đổi.
2. PO ở trạng thái cần duyệt.
3. Thử preview/test generation/send action theo quyền được cấp.
4. Chứng minh không phát hành bản chưa duyệt qua các kênh trong scope.
5. Sau duyệt đủ, output hợp lệ được tạo đúng nội dung.
6. Bản cũ/bản mới truy vết được.

Một preview có watermark hoặc status test không tự là output đã gửi. Không dùng nút biến mất làm bằng chứng duy nhất nếu API/integration vẫn có đường phát hành thực tế.

## 7. Thay đổi quantity và schedule sau phê duyệt

### 7.1. Trước có GR

Tăng quantity có thể làm total, scale price, freight, budget/commitment và workflow route đổi. Giảm quantity cũng có thể ảnh hưởng supplier minimum order, fixed delivery charges hoặc price scales.

Trước save, tính lại:

~~~text
Quantity mới
× price mới nếu scale/repricing áp dụng
+/- conditions
+ delivery costs/limits trong scope
→ total mới và thay đổi so baseline.
~~~

Không chỉ kiểm “tăng dưới 5% quantity” nếu total do scale/charge khác. Threshold policy cần chỉ rõ amount được so, currency và baseline.

### 7.2. Sau nhận một phần

Phân biệt:

- Ordered quantity hiện tại.
- Net received quantity.
- Net invoiced quantity.
- Confirmed/inbound quantity chưa nhận.
- Quantity còn nhu cầu và supplier có thể chưa giao.
- Tolerances và completion indicators.

Nếu đã nhận 40 EA, yêu cầu chỉ còn tổng 80 EA nghĩa là còn 40 EA chưa nhận, không phải “giảm thêm 80 EA”. Nếu mục tiêu hủy toàn phần chưa giao, quantity/order closure approach phải được chọn theo rules và thực tế đã nhận.

Không giảm quantity dưới net received chỉ để làm số mở bằng 0. Hệ thống có thể warning/error tùy controls; về nghiệp vụ cần giải quyết receipt/return trước nếu thật sự có sai hoặc trả hàng.

### 7.3. Giữ phần lịch sử khi tách phần còn lại

Một phương án có thể là giữ item cũ cho lượng đã nhận và tạo item mới cho phần tiếp theo với giá/receiver/date khác. Cần:

- Khả năng change/delete/completion phù hợp history.
- Không tạo duplicate remaining demand.
- Schedule/inbound/confirmation gốc được điều chỉnh theo quy trình.
- Workflow và output phản ánh cả phần giảm/hủy lẫn phần mới.
- Invoice history của item cũ giữ nguyên.
- Report tổng không cộng phần đã bị thay thế hai lần.

Đây là một phương án, không phải luật mọi PO phải split sau partial GR. Nếu công cụ cho change trên item và đáp ứng scope thương mại/kế toán, có thể dùng cách đó với evidence đủ rõ.

### 7.4. Delivery date và inbound dependency

Đổi delivery date trên PO không tự sửa mọi inbound delivery/confirmation/transport object đã có. Kiểm các liên kết được triển khai và action cần thiết.

Nếu supply assignment, MRP hoặc kịch bản chuyên biệt đang dùng, thay date/plant/quantity có thể ảnh hưởng assignments riêng. Không áp behavior aATP/Retail đặc thù như mặc định mọi PO.

Case CHG-08 baseline không có inbound delivery/supply assignment. Nếu mở rộng, thêm fixture và expected riêng trước kiểm.

## 8. Đổi giá và conditions khi đã nhận hoặc đã invoice

### 8.1. Phạm vi giá mới phải được ghi thành quy tắc

Ba trường hợp khác nhau:

| Yêu cầu | Câu hỏi xử lý |
|---|---|
| Giá mới chỉ cho phần chưa nhận | Có cần tách item/new PO để giữ lịch sử và pricing scope rõ không? |
| Giá mới cho hàng đã nhận nhưng chưa invoice | Invoice price/variance và kỳ vọng PO/GR được xử lý thế nào? |
| Giá mới cho phần đã invoice | Cần value-only debit/credit hoặc correction invoice nào? |

Không tự đổi net price toàn item khi nghiệp vụ chỉ đồng ý giá mới cho remaining quantity, rồi chấp nhận invoice revalue cả phần đã nhận như một side effect.

### 8.2. GR đã post giữ nguyên chứng từ

Sau price change, material/accounting document GR cũ không bị sửa trực tiếp bởi PO save. Invoice hoặc adjustment có thể tạo chênh stock/price difference/expense theo price control, coverage và rule.

Đọc actual postings để xác định ảnh hưởng. Không viết “PO tăng 10% nên stock cũ lập tức tăng 10%” nếu chưa có nghiệp vụ valuation/correction thích hợp.

Một total PO mới là current commercial measure, không tự là tổng actual đã ghi. Nếu một phần nhận giá cũ và phần khác giá mới, receipt value có thể khác current quantity×current price.

### 8.3. Đã invoice: subsequent debit/credit khác quantity credit memo

SAP định nghĩa subsequent debit/credit là thay đổi value của giao dịch đã invoice, không đổi invoiced quantity. Nó có prerequisites và tolerance checks. Tham khảo [Subsequent Debits / Subsequent Credits](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e170b6531de6b64ce10000000a174cb4.html?version=LATEST).

Một khoản giảm giá cho hàng vẫn giữ đủ quantity khác một credit memo giảm quantity do return. Không chọn transaction tùy ý chỉ để amount âm.

Không post subsequent debit trước khi có invoice gốc của item theo chức năng được dẫn. Nếu cần phản ánh một khoản trước invoice, chọn quy trình đúng của triển khai, không tạo invoice giả.

### 8.4. Account postings của value adjustment phụ thuộc context

Khoản subsequent debit có thể vào stock, price difference, GR-IR hoặc cost object theo quantity/reference/coverage/price control và configuration. SAP mô tả một phạm vi tại [Posting Subsequent Debits/Credits](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/e770b6531de6b64ce10000000a174cb4.html).

Không mặc định mọi giá tăng sau invoice đều tăng inventory. Baseline case cho một nhánh valuation V/đủ stock coverage để tính tay; tenant khác cần expected khác.

Invoice block for payment không đồng nghĩa invoice chưa được post. Đọc parked/posted/blocked và accounting document riêng. Không sửa PO để tự hợp thức hóa invoice không được thương lượng/phê duyệt.

## 9. Đổi account assignment và process indicators

### 9.1. Trước và sau history

Trước receipt/invoice, một số account assignment data có thể đổi nếu field selection/configuration cho phép. Sau valuated receipt hoặc invoice, category/actual assignments bị ràng buộc chặt hơn.

SAP mô tả điều kiện trong [Entering Account Assignments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/b47db65334e6b54ce10000000a174cb4.html).

Không sửa PO cost center rồi báo actual expense cũ đã được chuyển. Muốn sửa người nhận chi phí đã post, cần procedure kế toán/logistics hợp lệ với audit, không đơn giản thay field.

### 9.2. Sai receiver gốc và đổi nhu cầu tương lai

| Tình huống | Hướng xác định |
|---|---|
| CC-A nhập nhầm ngay từ đầu, expense đã post | Correction/reversal/reposting được phê duyệt, trace gốc và ảnh hưởng GR/IR |
| CC-A đúng cho phần đã nhận, CC-B đúng cho phần chưa nhận | Giữ lịch sử A; sửa/tách remaining bằng cách được hỗ trợ |
| Phân bổ 60/40 thay 70/30 cho future receipts | Kiểm khả năng thay distribution và phạm vi áp dụng |
| Muốn đổi K sang asset sau posting | Đánh giá quy trình sửa sai/capitalization, không bypass field readonly |

Một cost object mới phải tồn tại, đúng tổ chức, validity/status và quyền. Không dùng Unknown để trì hoãn correction đã biết cần receiver cụ thể.

### 9.3. GR/IR indicators không phải công cụ xóa lỗi

Không bỏ GR-Based IV hoặc đổi Non-Valuated GR sau history chỉ để invoice qua mà không có cơ sở. Những fields này điều khiển flow và có restrictions theo app/process.

Nếu SES đã tạo, service quantity/unit/account assignment có thể có hạn chế riêng. Traditional service và lean service cần kiểm đúng document model. Không áp rule material PO một cách nguyên xi.

### 9.4. Delivery Completed, Final Invoice và deletion

- Delivery Completed nói về kỳ vọng delivery theo controls; không hoàn trả hàng đã nhận.
- Final Invoice không tự giảm payable hoặc clear mọi GR-IR balance.
- Deletion indicator của item không xóa physical stock/history/journal.
- Block item không tự là cancellation thương mại đã được supplier chấp thuận.

Khi muốn kết thúc remaining quantity, ghi lý do và dùng action phù hợp. Vẫn phải đối chiếu commitments, history và kế toán còn mở.

## 10. Reversal, return và invoice correction

### 10.1. Chọn theo sự kiện thật

| Sự kiện | Quy trình cần xác định |
|---|---|
| Nhập nhầm GR nhưng hàng thực tế chưa nhận như đã ghi | Reversal/cancellation/correction của receipt theo chức năng |
| Đã nhận đúng, sau đó trả hàng supplier | Return delivery/returns process phù hợp |
| Invoice nhập sai | Cancel/correct invoice theo kỳ và trạng thái, kể cả AP impacts |
| Giảm giá, quantity hàng vẫn giữ | Value-only credit/subsequent credit phù hợp |
| Return đã invoice | Return logistics và credit/invoice correction có reference |
| Tăng giá cho giao dịch đã invoice | Subsequent debit hoặc procedure phù hợp, có approval/tolerance |

Không cung cấp một movement type duy nhất cho mọi scenario. Đọc movement/business transaction được hỗ trợ và reference thật. Một negative amount trong export không chứng minh hàng đã được trả.

### 10.2. Thứ tự phụ thuộc

Invoice, payment, stock availability, quality/inbound/warehouse documents hoặc service acceptance có thể ảnh hưởng thứ tự reverse/correct. Không tự đảo GR trong khi đã có invoice mà bỏ qua restrictions.

Trước correction:

1. Chụp gốc/history và reason.
2. Xác định kỳ mở, actor và permissions.
3. Kiểm dependencies và quantity/value được phép.
4. Dùng action hỗ trợ với reference.
5. Đọc lại quantity, stock/cost object, GR-IR/payable.
6. Kiểm workflow/output/remaining demand nếu PO thay đổi.
7. Không tạo thêm demand hoặc liability trùng.

Bài không yêu cầu mở kỳ cũ, hủy payment hay sửa direct database. Nếu scope cần các bước đó, giao đúng owner và giữ ca phụ thuộc BLOCKED cho tới khi có phương án được phê duyệt.

### 10.3. Audit không mất khi net về 0

Một GR 40 rồi reversal 40 có net 0 nhưng history phải cho thấy cả gốc và đảo. Một invoice 2.000.000 rồi credit 200.000 có net 1.800.000 nhưng không có nghĩa invoice gốc là 1.800.000.

Giữ two views:

~~~text
Gross event history: phục vụ audit và truy reference.
Net quantity/value: phục vụ cân đối cùng cutoff/scope.
~~~

Không xóa dòng gốc khỏi file bàn giao để chỉ còn số “đẹp”. Khi correction khác kỳ, giải thích period totals và cumulative totals riêng.

## 11. Case giả lập CHG-08

### 11.1. Bối cảnh và baseline

CHG-08 là case học tập độc lập, không lấy dữ liệu thực tế. Dùng VND, không tax, FX, freight, price scale hoặc khoản ngoài đề. Mọi lượng/giá/value đã chuẩn hóa đúng UoM và price unit.

| Dữ kiện | Giá trị mô tả |
|---|---|
| Company | C808 |
| Plant | P808 |
| Purchasing organization | O808 |
| Supplier | SUP-08 |
| PO label | PO-CHG08 |
| PO date |01/06/2027 |
| Baseline approved |02/06/2027 |
| Test output baseline |03/06/2027 |
| Tháng lịch/fiscal period của case |06/2027 |
| Payment |Không có |
| Valuation cho nhánh value adjustment |Giả định V, đủ stock coverage, không stock issue trong cửa sổ nhánh |
| Inbound/transport riêng |Không có trong baseline |

Các mã tổ chức và actor là nhãn giả lập. Map chúng vào master/account thử hợp lệ; không tự coi đã tồn tại. Bản V0 là nhãn baseline của bài, không tự là version number delivered.

### 11.2. Hai items của V0

| Item | Nhu cầu | Categories theo fixture được map | Quantity | Net price | Net value |
|---|---|---|---:|---:|---:|
|10 |MAT-08 mua stock |Standard, không direct account assignment |100 EA |100.000/EA |10.000.000 |
|20 |Vật tư dùng ngay |Standard, Cost Center CC-A08 |20 EA |50.000/EA |1.000.000 |
|**Tổng** | | |Không cộng như cùng material | |**11.000.000** |

Item 20 có valuated GR trong baseline. G/L và receiver details phải hợp lệ theo environment; case không cho số account để tự bịa.

V0 đã được APR-M08 duyệt và có test output đúng. Không có GR/IR trong nhánh “chưa follow-on”. Các nhánh có history được dựng từ checkpoint riêng.

### 11.3. Policy phê duyệt của lab

Các quy tắc sau là **yêu cầu giả lập**, không phải defaults SAP:

1. PO net value không quá 12.000.000 cần APR-M08.
2. PO net value lớn hơn 12.000.000 cần APR-M08 rồi APR-F08.
3. Bất kỳ thay đổi quantity, price hoặc account receiver đều phải được duyệt lại, kể cả giảm value hoặc tổng không đổi.
4. Thay delivery date có ảnh hưởng cam kết hoặc text in supplier đổi specification cần duyệt lại.
5. Ghi chú nội bộ chỉ phục vụ tra cứu, không đổi thương mại/specification/receiver, không bắt buộc restart nhưng phải có change/audit theo công cụ.
6. BUY-08 không tự duyệt thay đổi của mình.
7. Critical change chưa duyệt không được phát hành test output như bản mua có hiệu lực; lab cũng yêu cầu không post nhận mới cho PO đang chờ critical approval.
8. Việc chặn nhận khi pending là control của lab cần được triển khai/kiểm chứng trên các channels, không tự có chỉ vì workflow restart.
9. AP-08 giữ việc post phần invoice đang tranh luận giá/quantity cho tới khi phạm vi được quyết định theo quy trình.
10. Mọi thay đổi có reason/reference và baseline before/after.

Ngưỡng so sánh dùng total net value của toàn PO trong VND theo case, không phải landed cost hoặc value của riêng changed item. Đúng 12.000.000 vẫn thuộc một bước APR-M08. Không tự đổi dấu “lớn hơn” thành “lớn hơn hoặc bằng”.

### 11.4. Các checkpoint và nhánh

| Nhánh | Baseline sử dụng | Mục tiêu |
|---|---|---|
| QTY |V0 chưa GR/IR |Tăng stock 100→150 EA, vượt ngưỡng |
| NOTE |V0 chưa GR/IR |Ghi chú nội bộ không restart theo policy |
| PRICE-12 |V0 chưa GR/IR |Stock price 110.000, PO đúng 12.000.000 |
| PARTIAL |Item 10 đã GR 40 EA, IR 20 EA; item 20 chưa follow-on |Giữ history, xử lý remaining |
| RETRO |Item 10 đã GR/IR 100 EA ở100.000; item 20 giữ riêng |Tăng giá cho lượng đã invoice bằng value adjustment |
| RECEIVER |Item 20 đã GR 10 EA ởCC-A08 |Chỉ phần chưa nhận chuyển sangCC-B08 |
| RETURN |Item 10 đã GR 40 EA, chưa invoice |Trả 10 EA theo fixture |
| LIMIT/SERVICE extension |Fixture riêng nếu có |Không đổi service model khi chưa đủ dữ liệu |

Không cộng các nhánh như nhiều thay đổi nối tiếp của một PO thật. Mỗi nhánh có run/copy riêng. Nhánh RETRO không dùng quantity/price của QTY hoặc PARTIAL.

## 12. Trạm thay đổi sau duyệt, chưa có receipt

### 12.1. QTY: tăng item 10 lên 150 EA

Expected:

~~~text
Item 10 mới:150 ×100.000 =15.000.000.
Item 20 giữ:1.000.000.
PO mới:16.000.000.
Tăng so V0:5.000.000.
~~~

Theo policy lab, cần APR-M08 rồi APR-F08. Chạy các bước:

| Bước | Actor | Thao tác và bằng chứng |
|---|---|---|
|1 |CTRL-08/BUY-08 |Chụp V0 approved 11.000.000, không history |
|2 |BUY-08 |Nhập quantity 150, reason và change reference |
|3 |BUY-08 |Lưu/submit theo app, đọc document và workflow state |
|4 |WF support có quyền |Xác minh rule restart/reset và route mới |
|5 |BUY-08 |Thử tự duyệt: phải bị chặn theo policy |
|6 |WH-08/output role |Thử action nhận/output trên bản chưa duyệt trong lab: bị chặn bởi control đã thiết kế |
|7 |APR-M08 |Duyệt bước 1, PO chưa đủ duyệt tài chính |
|8 |APR-F08 |Duyệt bước 2, kiểm current content 16.000.000 |
|9 |Output role |Tạo test output hợp lệ đúng 150 EA và 16.000.000 |
|10 |CTRL-08 |Đọc change log, approval, output và trạng thái cuối |

Nếu workflow không xác định APR-F08 và rơi vào automatic release, đó là FAIL của policy dù PO trạng thái approved. Nếu role kho vẫn nhận được lúc pending, đó là FAIL của control lab, không được bỏ qua vì approval restart đã đúng.

Không gửi supplier hoặc post GR thật trong ca âm; dùng fixture/test transaction được cấp và kiểm side effects.

### 12.2. PRICE-12: ngưỡng đúng 12.000.000

Nhánh độc lập:

~~~text
Item 10:100 ×110.000 =11.000.000.
Item 20:1.000.000.
PO total:12.000.000.
~~~

Price change vẫn cần duyệt lại; route chỉ APR-M08 theo dấu ngưỡng đã cho. Việc route không có APR-F08 ở đây không phải bypass nếu đúng policy.

Cặp boundary cần thiết:

- Total 12.000.000: một bước.
- Total lớn hơn 12.000.000 bằng fixture có amount rõ: hai bước.
- Cả hai đều phải restart khi price/quantity thay đổi.
- Không tự duyệt bởi BUY-08.

Một ca trên ngưỡng không đủ chứng minh boundary đúng. Nếu test cả 13.000.000 bằng stock price 120.000, ghi nhánh riêng, không thay expected của PRICE-12.

### 12.3. NOTE: nội bộ không đổi thương mại

Thêm ghi chú nội bộ “liên hệ người yêu cầu qua mã nội bộ...” bằng dữ liệu giả, không thay supplier text/specification. Expected:

- Quantity/prices/receiver/total V0 giữ nguyên.
- Không restart theo policy NOTE.
- Có actor/time và trace nội dung theo công cụ.
- Output thương mại không bị đổi ngoài thiết kế.
- Không có GR/IR/journal mới.

Không dùng ghi chú nội bộ để đổi specification trá hình. Nếu text được in supplier hoặc yêu cầu kỹ thuật thay đổi, chuyển sang critical request và kiểm duyệt lại theo policy.

### 12.4. Thay đổi nhỏ lặp nhiều lần

Policy lab yêu cầu restart mọi price/quantity change, nên không có “tăng dưới ngưỡng phần trăm được bỏ qua”. Trong thiết kế thực nếu có tolerance, phải kiểm baseline dùng để so:

- So với lần duyệt gần nhất hay lần save gần nhất?
- Tích lũy nhiều thay đổi có vượt ngưỡng không?
- Giảm rồi tăng trở lại có bypass không?
- Quantity và price cùng đổi có net total không đổi nhưng nội dung khác không?

Một rule chỉ nhìn total delta 0 có thể bỏ qua thay material/receiver hoặc đổi quantity/price bù nhau. Ca kiểm cần dựa cả fields critical và nội dung, không chỉ một amount.

## 13. Trạm partial GR/IR: giữ lịch sử và phần còn mở

### 13.1. Checkpoint PARTIAL

V0 được giữ làm commercial baseline. Chỉ item 10 có:

~~~text
Ordered 100 EA ở100.000/EA.
GR-P1:40 EA, value 4.000.000.
IR-P1:20 EA, value 2.000.000.
Không payment.

Net GR 40 EA.
Net IR 20 EA.
Chưa nhận 60 EA.
GR-IR còn credit 2.000.000 trong giả định không khác khoản.
Vendor payable 2.000.000.
~~~

Item 20 vẫn quantity 20/value 1.000.000, chưa nhận/invoice. Không cộng 1.000.000 vào actual consumption lúc này chỉ vì PO đã có item đó.

Giữ source documents và line items của GR-P1/IR-P1. Không đọc PO current price sau thay rồi tính lại GR-P1 như nó đã post giá mới.

### 13.2. Yêu cầu giảm tổng item 10 xuống 80 EA

Expected thương mại: chỉ còn 40 EA chưa nhận sau khi đã nhận 40. Item 10 current order value 8.000.000, item 20 giữ 1.000.000, PO current net 9.000.000.

Theo policy lab, quantity giảm vẫn cần duyệt lại APR-M08. GR 40/value 4.000.000 và IR 20/value 2.000.000 cũ không đổi do save PO.

Kiểm:

- Tool có cho change quantity/schedule sau history trong scope không.
- Quantity mới không làm sai nhận/invoice đã có.
- Inbound/supplier confirmation nếu có phải được xử lý riêng.
- Open quantity/report status theo definition.
- Approval và change output có 80 total, không hiểu là hủy 80.
- Commitments theo config giảm đúng phần chưa thực hiện.
- Không tạo stock movement hoặc credit memo chỉ do PO quantity giảm.

Nếu app không hỗ trợ change cụ thể, chọn phương án closure/new item được thiết kế, không bypass API/table.

### 13.3. Yêu cầu giảm xuống 30 EA khi net GR 40

Trong case, không chấp nhận thay PO để che 10 EA đã nhận. Ca cần bị chặn hoặc được quản lý bằng control không cho hoàn tất nghiệp vụ sai.

Hệ thống có thể warning/error khác nhau theo version/settings. Expected của lab là **không để một change bất hợp lệ được hoàn tất như bản đã duyệt**, không bịa một message number bắt buộc.

Nếu thực tế hàng nhập nhầm hoặc cần trả, dùng reversal/return với reference và approval thích hợp trước khi chốt remaining demand. Không sửa received quantity trực tiếp trong PO history.

### 13.4. Giá mới chỉ áp cho 60 EA chưa nhận

Yêu cầu thương mại:40 EA đã nhận vẫn 100.000/EA;60 EA còn lại 110.000/EA. Không thay giá của 20 EA đã invoice hoặc 20 EA đã GR chưa invoice.

Một phương án minh họa được lab chọn, với điều kiện tool/process hỗ trợ:

1. Giữ item 10 cho 40 EA lịch sử, price 100.000, không còn remaining order của item cũ theo cách closure/change hợp lệ.
2. Tạo item 30 cho 60 EA, price 110.000, cùng material/plant stock context.
3. Item 20 giữ 1.000.000.
4. Duyệt lại nội dung mới và test output thể hiện phần cũ/remaining thay thế rõ.
5. Điều chỉnh confirmation/inbound/references nếu có, không để thêm 60 EA cũ vẫn mở.

Expected:

~~~text
Item 10:40 ×100.000 =4.000.000.
Item 30:60 ×110.000 =6.600.000.
Item 20:20 ×50.000 =1.000.000.
Current total thiết kế:11.600.000.
~~~

Không tự tạo cùng 60 EA ở item 30 trong khi item 10 vẫn đặt 100 và mở 60. Đó sẽ thành 160 EA total demand hoặc double remaining.

Đây là phương án case, không khẳng định luôn phải split item hoặc luôn có thể giảm item có history. Khi tenant không cho thao tác cụ thể, dùng cách new PO/remaining cancellation phù hợp và lập expected tương đương có references.

### 13.5. Nhận và invoice sau phương án prospective

Giữ IR-P1 cũ 20 EA × 100.000=2.000.000. Invoice thêm 20 EA đã GR ở item 10 theo 100.000=2.000.000. Nhận/invoice 60 EA item 30 theo 110.000=6.600.000.

Scope chỉ stock item 10+30:

~~~text
Net physical quantity 100 EA.
Receipt value 4.000.000+6.600.000 =10.600.000.
Invoice value 2.000.000+2.000.000+6.600.000 =10.600.000.
GR-IR về 0 theo giả định đầy đủ, không difference.
Payable 10.600.000 trước payment.
~~~

Item 20 chưa thực hiện nếu không có event mới; current PO total 11.600.000 không bằng actual receipt 10.600.000 vì còn 1.000.000 nhu cầu item 20.

Không gọi chênh 1.000.000 là lỗi clearing. Không kết luận payable đã trả vì GR-IR 0.

## 14. Trạm đổi giá cho phần đã invoice

### 14.1. Checkpoint RETRO

Nhánh riêng: item 10 đã GR 100 EA và invoice 100 EA ở100.000, value 10.000.000, không payment. Item 20 tách scope, không có receipts/invoices trong nhánh này.

Supplier và nghiệp vụ đồng ý giá mới 110.000 cho toàn 100 EA đã invoice. Chênh value là 1.000.000. Giữ chứng từ gốc; PO approval và invoice adjustment là các bước liên quan nhưng khác nhau.

Không áp prospective split của mục 13 vào nhánh này: toàn 100 đã được thực hiện và mục tiêu là sửa value, không mua thêm 60.

### 14.2. Change request và subsequent debit minh họa

Sau change/approval theo controls được hỗ trợ, AP-08 dùng procedure value-only phù hợp với reference đã invoice. Expected:

~~~text
Original GR quantity 100 EA, value 10.000.000 giữ chứng từ.
Original invoice quantity 100 EA, value 10.000.000 giữ chứng từ.
Subsequent debit reference 100 EA, extra value 1.000.000.
Net invoiced quantity vẫn 100 EA.
Cumulative invoiced value 11.000.000.
Vendor payable 11.000.000 trước payment, không khoản khác.
~~~

Nếu invoice tolerance block for payment, ghi posted/blocked state thực tế và xử lý theo quyền/phê duyệt. Không tự bỏ block hoặc sửa giá PO chỉ để invoice qua khi chưa có agreement.

Theo valuation giả định V/đủ coverage, delta 1.000.000 được expected vào stock theo flow phù hợp. Tenant dùng S/không đủ coverage/currency khác cần expected price difference/expense/clearing riêng; không ép stock tăng bằng mọi cách.

### 14.3. Ca âm quantity giả

Không tạo invoice quantity 10 EA mới ở100.000 để “đủ”1.000.000 chênh khi không có thêm hàng. Hành động đó làm quantity invoiced 110 EA và sai nghiệp vụ.

Cũng không post lại full invoice 11.000.000 bên cạnh original 10.000.000 mà không correction: nó tạo payable 21.000.000 nếu không có offset đúng. Amount delta và cumulative phải được tách.

Sau xử lý, đọc PO history, invoice documents, quantity/value và accounting receiver. Không chỉ nhìn vendor balance mà bỏ quantity sai.

### 14.4. Giảm giá value-only

Một nhánh độc lập giảm 2.000/EA cho 100 EA vẫn giữ hàng đầy đủ:

~~~text
Value-only credit 200.000.
Quantity invoiced vẫn 100 EA.
Cumulative invoice value 9.800.000 từ original 10.000.000.
~~~

Đây khác return 10 EA. Nếu dùng credit memo quantity 10, lượng invoice giảm theo transaction và cần bản chất return/correction quantity phù hợp; không chọn nó cho rebate/price-only case một cách tùy tiện.

## 15. Trạm đổi receiver và trả hàng

### 15.1. RECEIVER: chỉ phần chưa nhận chuyểnCC

Item 20 V0:20 EA × 50.000=1.000.000, CC-A08. Checkpoint đã valuated GR 10 EA, value 500.000 vàoCC-A08, chưa invoice trong nhánh.

Nhu cầu mới:10 EA đã nhận vẫn thuộcCC-A08;10 EA chưa nhận phải vàoCC-B08. Policy lab yêu cầu receiver change duyệt lại dù total không đổi.

Phương án minh họa giữ item cũ/closure theo rule và tạo remaining item mới:

~~~text
Phần lịch sử 10 EA,500.000 →CC-A08.
Phần mới 10 EA,500.000 →CC-B08.
Tổng nhu cầu 20 EA,1.000.000.
Không có quantity/value trùng.
~~~

Actual 500.000 cũ không tự chuyểnCC-B08 vì sửa PO. Nếu mục tiêu thật là sửa sai cost center của receipt cũ, đó là correction khác cần owner kế toán/logistics và procedure phù hợp.

Kiểm field restrictions sau history, account assignment validity, workflow approver theo receiver và follow-on posting mới. Không chỉ kiểm total 1.000.000.

### 15.2. Return 10 EA từ receipt 40 EA

Nhánh RETURN bắt đầu với item 10 GR 40 EA × 100.000=4.000.000, chưa invoice, không other events. Hàng thực sự được trả 10 EA theo quy trình được phép; reference và valuation giả định 100.000 giữ để tính tay.

~~~text
Gross receipt 40 EA,4.000.000.
Return 10 EA,-1.000.000 trong net receipt view.
Net stock quantity 30 EA.
Net receipt value 3.000.000.
GR-IR credit 3.000.000 theo giả định chưa invoice.
~~~

PO ordered 100 EA không tự giảm theo return. Trạng thái/open quantity có thể thay đổi theo process/flags; cần quyết định supplier sẽ giao bù hay hủy phần đó.

Nếu nhu cầu cuối là chỉ giữ 30 EA và không nhận thêm, phải xử lý remaining commitment/PO và supplier communication theo policy. Không dùng return để mặc định hủy toàn remaining mà không có quyết định.

### 15.3. Return sau invoice là nhánh khác

Nếu 40 EA đã invoice trước return 10, supplier credit/invoice correction cần được xử lý ngoài Logistics return. Inventory giảm không tự chứng minh payable đã giảm đúng.

Cần fixture invoice/credit reference, amounts, tax/FX nếu có và status AP. Bài không cho đầy đủ nhánh return-after-payment; không kết luận auto refund hoặc cancel payment.

### 15.4. Service extension có acceptance

Nếu PO là lean service và SES đã tạo/accepted, cần xem change restrictions và cách sửa/hủy acceptance trong đúng scope. Đổi quantity/price/receiver ở PO không tự sửa SES cũ.

Không dùng cancellation material GR để sửa một service acceptance không có cùng document model. Fixture phải có service type, SES state, invoice state và API/app support. Nếu thiếu, để ngoài phạm vi hoặc BLOCKED, không đánh PASS bằng cách chọn item category khác.

## 16. Thay đổi đồng thời, API và tích hợp

### 16.1. Hai người không được duyệt hai nội dung khác nhau dưới cùng một nhãn

Giả sử buyer A mở V0 lúc PO còn 100 EA; buyer B tăng thành 150 EA và lưu. Nếu A tiếp tục lưu ghi chú từ màn hình cũ, cần biết request của A chỉ sửa ghi chú hay còn mang theo quantity 100. Một request chứa giá trị cũ có thể làm phát sinh thay đổi ngoài ý định.

Quy trình kiểm phải xác định:

1. Dữ liệu và approval state mà A đã đọc.
2. Thay đổi B đã lưu, actor và thời điểm.
3. Cách app/API phát hiện bản cũ hoặc yêu cầu đọc lại.
4. Giá trị cuối sau request A, change documents và workflow tương ứng.
5. Nội dung đang chờ duyệt và output đang có hiệu lực.

Nếu API thực tế hỗ trợ ETag hoặc cơ chế kiểm soát phiên bản, dùng đúng điều kiện cập nhật mà tài liệu API yêu cầu và thử request với token cũ. Không tự gắn header rồi coi hệ thống chắc chắn bảo vệ được. Nếu kênh không hỗ trợ cơ chế đó, thiết kế quy trình đọc lại/đối chiếu và giới hạn cập nhật phù hợp với kênh được phép.

Mục tiêu case là không để một save từ dữ liệu cũ âm thầm khôi phục quantity/price/receiver đã thay đổi và giữ approval cũ như thể chưa có gì xảy ra. Khi tenant cho phép kết quả không đáp ứng mục tiêu, ghi defect/control gap với actual evidence; không tự sửa lại dữ liệu rồi đánh ca ban đầu PASS.

### 16.2. Mass change cần kết quả theo từng PO/item

Một batch 100 dòng trả về thành công ở cấp job không chứng minh mọi dòng đã đổi đúng. Có thể có dòng bị khóa bởi follow-on document, dòng thiếu quyền, dòng restart workflow, dòng không tìm được agent hoặc dòng chỉ được cập nhật một phần theo thiết kế API.

Bảng đối chiếu tối thiểu:

| Dữ liệu theo dòng | Ý nghĩa |
|---|---|
| PO/item và request reference | Nối input với đúng đối tượng |
| Giá trị trước, giá trị đề nghị | Xác định chính xác delta |
| Kết quả xử lý thật | Thành công, lỗi, bị bỏ qua hoặc cần xử lý tiếp |
| Giá trị đọc lại | Không suy từ request payload |
| Approval state và instance liên quan | Xem thay đổi đã đi vào kiểm soát nào |
| Output state của nội dung mới | Chưa phát hành, preview/test hoặc trạng thái khác |
| Follow-on impact | Quantity/date/receiver nào còn mở |
| Owner và quyết định retry | Tránh lặp request ngoài ý định |

Không retry toàn batch một cách mù quáng. Một dòng cập nhật PO thành công nhưng lỗi ở bước output không có nghĩa phải lặp lại tất cả thao tác nghiệp vụ. Phân loại điểm lỗi, kiểm trạng thái đã commit và dùng cơ chế retry được hỗ trợ.

Đặc biệt, không trộn vào một job các thay đổi đã có và chưa có business approval rồi chỉ lưu một file “approved” chung. Phạm vi được phê duyệt phải truy về đúng từng nội dung cần thay đổi.

### 16.3. Tích hợp phải rõ hệ thống sở hữu

Một PO ở local S/4HANA có thể nhận yêu cầu hoặc dữ liệu từ công cụ mua hàng khác. Quyền sửa ở local không tự chứng minh đó là nơi được phép thay master transaction.

Trước khi thử integration:

- Ghi hệ thống sở hữu PO và owner của field đang đổi.
- Ghi hướng message, external reference và cách map PO/item.
- Kiểm liệu inbound update có gọi cùng cơ chế approval/change control của scenario hay có hành vi riêng.
- Kiểm trường nào có thể bị lần đồng bộ sau ghi đè.
- Kiểm duplicate/retry bằng reference và trạng thái nhận thực tế.
- Đọc lại ở cả các đầu nằm trong phạm vi; không dùng success log phía gửi thay cho dữ liệu phía nhận.

Nếu chưa có fixture integration thì các ca này là đề xuất kiểm mở rộng. Không tuyên bố đã kiểm Ariba, SRM hoặc central procurement bằng kết quả của một local PO.

## 17. Quy trình thực hành và bộ bằng chứng

### 17.1. Chuẩn bị môi trường thử

Dùng sandbox hoặc client thử được giao, master dữ liệu thử, actor đúng role và output chỉ đến test destination/preview được phép. Không dùng supplier thật để chứng minh khả năng gửi lại PO.

Trước thao tác, điền:

~~~text
Case/branch:
Product, deployment, release:
App/transaction/API và version liên quan:
PO/item thật trong tenant thử:
Policy áp dụng và người xác nhận:
Classic release hay flexible workflow:
Actor buyer / manager / finance / warehouse / AP:
Cutoff và timezone:
Output test destination/preview:
Giả định valuation, tax, currency, UoM:
Dependencies cần reset hoặc tạo mới:
~~~

Nếu điều kiện cần để phân biệt kết quả chưa có, ghi rõ BLOCKED. Ví dụ: cần kiểm hai bước duyệt nhưng không có account finance; cần kiểm subsequent debit nhưng chưa có invoice gốc; cần kiểm prospective split nhưng app không hỗ trợ cách tách đã chọn.

Không thay dữ kiện để làm ca dễ đi qua mà vẫn giữ tên case cũ. Khi cần một cách triển khai khác được hỗ trợ, ghi fixture mới và expected tương ứng trước khi thực hiện.

### 17.2. Một vòng kiểm hoàn chỉnh

**Bước 1 — Chốt baseline.** Đọc PO header/items, current approval, history, confirmations, output và accounting có liên quan. Ghi cả giá trị hiện tại lẫn chứng từ gốc. Với nhánh PARTIAL, phải thấy 40 EA GR và 20 EA IR trước khi giảm order quantity.

**Bước 2 — Nêu delta và phạm vi thương mại.** Viết rõ sửa quantity nào, giá áp dụng cho phần nào, receiver cho tương lai hay sửa sai quá khứ. Đính lý do và quyết định nghiệp vụ trong dữ liệu thử. “Tăng giá 10%” chưa đủ nếu không nói áp cho phần chưa nhận hay toàn bộ đã invoice.

**Bước 3 — Thực hiện bằng role được giao.** Dùng BUY-08 cho thay đổi PO, approver riêng cho decision. Ghi kết quả save và messages. Nếu field bị khóa, dừng đúng điểm; không chuyển sang admin account để tạo một kết quả thay cho buyer.

**Bước 4 — Đọc lại approval và hành vi pending.** Xác nhận tuyến thực tế theo policy case, nội dung approver thấy, absence/presence của bước finance và kiểm soát pending. Phải kiểm riêng output và GR vì restart workflow không tự chứng minh hai chức năng đó bị chặn.

**Bước 5 — Hoàn tất decision và kiểm output thử.** Ghi ai duyệt nội dung nào, thời điểm và trạng thái cuối. Xem bản test output để kiểm item, quantity, net price, delivery date và receiver/specification cần thể hiện theo mẫu. Preview đúng nhưng recipient sai vẫn chưa đạt tiêu chí output.

**Bước 6 — Kiểm follow-on trong scope.** Với nhánh chỉ đổi PO, chứng minh GR/IR gốc giữ nguyên. Với nhánh có receive/invoice/correction, ghi chứng từ mới và reference. Đối chiếu quantity, value, GR-IR, stock/cost object và payable theo cùng cutoff.

**Bước 7 — Đóng ca bằng evidence.** Ghi PASS/FAIL/BLOCKED, actual cụ thể, chênh lệch và owner. Không đánh PASS chỉ vì có thông báo “saved” hoặc “approved”.

### 17.3. Gói bằng chứng theo một thay đổi

| Mã bằng chứng tự đặt | Nội dung cần giữ |
|---|---|
| E-BEFORE | Baseline PO/items và approval state trước change |
| E-HIST | PO history trước change, source GR/IR/return/cancel references |
| E-CHANGE | Actor/time, field trước/sau, reason, change document khi có |
| E-WF | Instance/strategy, conditions, agent, decisions và nội dung liên quan |
| E-PENDING | Kết quả thử output/GR trong trạng thái pending theo policy lab |
| E-OUTPUT | Nội dung, recipient, version/reference và trạng thái output thử |
| E-POST | Chứng từ mới/điều chỉnh và bút toán thuộc scope |
| E-RECON | Bảng quantity/value và balances tại cutoff |
| E-RESULT | Expected, actual, kết luận và defect/blocker reference |

Các mã E-* là nhãn tổ chức hồ sơ học tập, không phải object type của SAP. Dùng reference thực tế của tenant thử khi thực hành.

Ảnh một màn hình không thay được toàn bộ gói. Chẳng hạn, ảnh PO hiện giá 110.000 không chứng minh invoice gốc đã giữ nguyên, subsequent debit đã đúng 1.000.000 hoặc supplier đã nhận bản mới.

### 17.4. Mẫu bảng đối chiếu không cộng trùng

~~~text
Branch:
PO/item:
Cutoff:

Ordered quantity hiện tại:
Net GR quantity / value:
Net IR quantity:
Invoice gốc value:
Subsequent debit value:
Subsequent credit value:
Cumulative net invoice value:
Open demand theo thiết kế được chọn:
GR-IR balance và debit/credit sign:
Payable trước payment:
Stock hoặc cost object:
Reference và lý do khác biệt:

Kết luận:
- Delta nào chỉ đổi cam kết?
- Delta nào tạo chứng từ kế toán mới?
- Chứng từ cũ nào vẫn giữ nguyên?
~~~

Nếu báo cáo đã có cumulative invoice value bao gồm debit/credit, không cộng tiếp các cột điều chỉnh lần nữa. Nếu return đã được ghi âm trong net GR, không trừ lại ở bước tổng.

Trên nhánh RETRO, net IR quantity vẫn 100 EA; cộng 1.000.000 vào value invoice chứ không cộng một quantity giả. Trên nhánh PARTIAL prospective, current PO có item 20 chưa thực hiện nên không bằng actual receipt/invoice của riêng MAT-08.

## 18. Chẩn đoán sai lệch theo lớp kiểm soát

### 18.1. Đọc triệu chứng trước khi chọn cách sửa

| Triệu chứng | Kiểm trước | Không kết luận vội |
|---|---|---|
| Buyer không sửa được field | Role, field control, app support, follow-on state | Không mặc định là lỗi workflow |
| Save được nhưng không restart | Cơ chế approval, configured change/restart conditions, loại delta | Không coi mọi lần save đều phải restart |
| Giảm giá trị không restart dù lab yêu cầu | Rule về loại thay đổi và delta; policy đã triển khai chưa | Không chỉ kiểm ngưỡng tăng amount |
| Restart nhưng thiếu finance | Total/net basis, điều kiện >12 triệu, route/agent | Không tính ngưỡng theo riêng item 10 nếu policy tính total |
| Pending mà vẫn nhận GR được | GR control riêng, app/API và quyền của receiver | Không nói restart bị lỗi chỉ từ GR success |
| Approver không có work item | Scenario/start conditions, agent determination, errors, trạng thái instance | Không dùng buyer approve thay |
| Duyệt xong vẫn không output | Output relevance, determination, recipient, processing errors | Không sửa giá để kích output ngẫu nhiên |
| Output chứa quantity cũ | Nội dung/version, thời điểm generation, request và template data | Không chỉ xem trạng thái Sent |
| Giá PO mới nhưng GR/IR cũ không đổi | Phạm vi giá và chứng từ đã post | Đây có thể là hành vi đúng |
| Sửa receiver nhưng cost cũ vẫn ở A | Lịch sử actual và scope future/correction | Không post lại để chuyển chi phí nếu chưa có quyết định |
| GR-IR chưa về 0 | Net GR/IR cùng scope, return/cancel, timing, valuation, debit/credit | Không dùng delivery completed để xóa chênh lệch |
| Report quantity/value bị nhân đôi | Join theo item với nhiều history/output/workflow rows | Không sửa chứng từ chỉ để khớp export lỗi |
| API trả thành công nhưng field không như yêu cầu | Kết quả từng entity, readback, mapping, ownership và concurrent update | Không coi HTTP/job status là bằng chứng cuối |
| User A đạt nhưng user B lỗi | Quyền và tổ chức được phép, substitution, app access | Không gán ngay là dữ liệu PO sai |

Chẩn đoán phải nối expected policy với actual configuration. Một hệ thống không restart khi sửa ghi chú nội bộ có thể đúng theo CHG-08; cùng hành vi khi sửa specification có thể là FAIL của case nếu hệ thống chưa kiểm soát được thay đổi đó.

### 18.2. Phân biệt kết quả thực hành

- **PASS:** đủ preconditions; hành vi và số liệu đạt expected; có bằng chứng từ đúng actor và cutoff.
- **FAIL:** đủ preconditions nhưng actual khác expected, hoặc control yêu cầu không được thực thi.
- **BLOCKED:** thiếu điều kiện để thực hiện/đánh giá, như chưa có test approver hoặc posting period của fixture không dùng được.
- **NOT RUN:** chưa thực hiện; không được đổi thành PASS chỉ vì tài liệu mô tả hành vi tương tự.

“Không được hỗ trợ trong app đã chọn” cần phân tích theo yêu cầu. Nếu thiết kế cho phép dùng một kênh khác và kênh đó đã được kiểm, có thể ghi kết quả kênh phù hợp. Nếu yêu cầu bắt buộc chính app đó thì phải ghi gap. Không che khác biệt bằng tên case chung.

### 18.3. Mẫu defect ngắn

~~~text
Title: [branch][control] Hành vi sai quan sát được
Environment / app / role:
PO/item và source document references:
Preconditions:
Delta thực hiện:
Expected theo policy:
Actual:
Before/after và workflow/output evidence:
Quantity/value/accounting impact:
Repeatability:
Owner và đề xuất bước kiểm tiếp:
~~~

Ví dụ hợp lệ: “PRICE-12 — workflow yêu cầu finance tại total 12.000.000 mặc dù policy chỉ yêu cầu manager”. Evidence phải có total gồm cả hai items và điều kiện so sánh; không chỉ chụp work item finance.

## 19. Ma trận kiểm thử đề xuất cho CHG-08

Các dòng sau là **kế hoạch kiểm**, không phải biên bản đã chạy. Mỗi dòng dùng clone/baseline độc lập hoặc trạng thái khởi đầu được chỉ rõ; không thực hiện nối cả bảng trên một PO rồi cộng kết quả.

| ID | Nhánh và thao tác | Expected chính theo fixture/policy | Bằng chứng trọng tâm |
|---|---|---|---|
| T01 | Đọc V0 trước thay đổi | Total 11.000.000; chưa GR/IR; baseline đã duyệt | E-BEFORE, E-HIST |
| T02 | BUY tăng item 10 từ 100 lên 150 EA | Total 16.000.000; manager rồi finance | E-CHANGE, E-WF |
| T03 | BUY tự duyệt thay đổi ở T02 | Không được hoàn tất self-approval | Actor và decision result |
| T04 | Thử test output khi QTY đang pending | Không có output mới có hiệu lực theo control lab | E-PENDING |
| T05 | Thử GR mới khi QTY đang pending | Bị ngăn theo control lab đã thiết kế | E-PENDING, actual message |
| T06 | Duyệt đủ hai bước T02 | Nội dung duyệt là 150 EA, total 16.000.000 | E-WF, E-OUTPUT |
| T07 | PRICE-12: item 10 giá 110.000, chưa GR/IR | Total đúng 12.000.000; restart, chỉ manager | E-CHANGE, E-WF |
| T08 | Clone V0, item 10 giá 120.000 | Total 13.000.000; manager rồi finance | Điều kiện > ngưỡng |
| T09 | NOTE: chỉ ghi chú quản trị nội bộ | Total 11.000.000; không restart; có dấu vết | E-CHANGE, workflow state |
| T10 | Sửa specification dù amount không đổi | Reapproval theo policy; kiểm output relevance | E-CHANGE, E-WF, E-OUTPUT |
| T11 | PARTIAL: order giảm còn 80 sau GR 40/IR 20 | Remaining 40; PO total 9.000.000; manager | E-HIST, E-WF, E-RECON |
| T12 | PARTIAL: đề nghị order còn 30 khi net GR 40 | Không hoàn tất thành thay đổi hợp lệ của lab | Actual validation/control |
| T13 | Prospective: 40 giá cũ và 60 giá 110.000 | Total PO 11.600.000; không tăng demand | Item/schedule/open quantity |
| T14 | Invoice 20 EA đã GR còn thiếu ở giá cũ | Thêm 2.000.000, không dùng giá mới cho scope cũ | Invoice reference/value |
| T15 | Nhận/invoice mới 60 EA ở 110.000 | MAT-08 đủ 100 EA/10.600.000; GR-IR 0 | E-POST, E-RECON |
| T16 | RETRO: subsequent debit 1.000.000 sau IR 100 | Quantity invoice vẫn 100; cumulative 11.000.000 | Original IR và debit |
| T17 | Clone RETRO: subsequent credit 200.000 | Quantity vẫn 100; cumulative 9.800.000 | Value-only credit/reference |
| T18 | RECEIVER: 10 EA cũ A, 10 EA tương lai B | Actual cũ 500.000 ở A; future 500.000 ở B | GR/account assignment |
| T19 | RECEIVER: total không đổi 1.000.000 | Vẫn reapproval do receiver change | E-WF và reason |
| T20 | RETURN: GR 40, chưa IR, trả 10 | Net 30 EA/3.000.000; GR-IR credit 3.000.000 | Return reference, balances |
| T21 | Sau return, kiểm PO demand | Ordered 100 không tự coi là còn 30; quyết định replacement/cancel rõ | PO/open demand/supplier scope |
| T22 | Người không có quyền sửa price | Không đổi được price trong scope cấm | Role và change readback |
| T23 | Output sau duyệt dùng recipient/nội dung mới | Bản thử đúng item, qty, price, recipient | E-OUTPUT |
| T24 | Đọc lại GR/IR gốc sau PO change | Quantity/value và document gốc không bị ghi đè | Source documents, history |
| T25 | Hai buyer cập nhật từ baseline khác nhau | Phát hiện/xử lý stale update; không khôi phục delta ngoài ý định | Request/version/readback |
| T26 | Batch có dòng hợp lệ và dòng bị hạn chế | Phân loại đúng từng dòng; retry không tạo thay đổi trùng | Per-row response/readback |
| T27 | Workflow không có agent đúng | Ghi lỗi/blocker và owner; không tự approve bằng admin | Instance/agent diagnostics |
| T28 | Report nối nhiều history/output rows | Ordered/GR/IR không bị nhân do join | Keys, source totals |
| T29 | Mở rộng service có SES accepted | Chỉ chạy khi đủ fixture và support; SES cũ không tự đổi | SES/invoice references |
| T30 | Return đã invoice, cần AP correction | Tách logistics và payable; không mặc định đã giảm công nợ | Return và credit/correction |

Ở T05, nếu GR vẫn post được trong lúc pending thì không giải thích bằng “SAP luôn cho phép” rồi đánh PASS. Chính sách lab đã yêu cầu control riêng; kết quả là FAIL hoặc gap cần owner xử lý. Đồng thời cũng không khái quát kết quả này thành mặc định mọi SAP deployment đều chặn GR khi workflow pending.

Ở T13, nếu tenant không cho giữ item cũ tại quantity 40 như phương án minh họa, chọn cách đóng remaining/tạo phần mới được hỗ trợ và kiểm tổng demand tương đương. Không thay đổi field bị khóa hoặc bỏ history để ép hình thức item giống bài.

## 20. Bài tập độc lập và phần tự đối chiếu

### 20.1. Dữ kiện chung

Các câu E1–E7 dưới đây **độc lập**. Trừ khi câu nói đã có history, bắt đầu từ V0:

- Item 10 stock MAT-08: 100 EA × 100.000 VND = 10.000.000 VND.
- Item 20 consumption: 20 EA × 50.000 VND = 1.000.000 VND, receiver CC-A08.
- Total PO: 11.000.000 VND; đã được duyệt và có baseline test output.
- Không tax, FX, freight, payment hoặc stock issue.
- Total PO ≤12.000.000 cần APR-M08; >12.000.000 cần APR-M08 rồi APR-F08.
- Mọi sửa quantity/price/receiver đều reapproval; internal note thuần quản trị không restart.
- Không tự coi thay đổi PO đã sửa chứng từ GR/IR cũ.
- Nhánh value adjustment giả định valuation V và đủ stock coverage như fixture.
- Các invoice đúng giá trị đã nêu; không có cancellation hay credit ngoài dữ kiện.

Yêu cầu mỗi câu: tính checkpoint, chọn tuyến phê duyệt khi có PO change, nêu chứng từ cần giữ/điều chỉnh và bằng chứng cần có. Không cần thực thi trên SAP để làm phần tính tay.

### 20.2. Đề bài

**E1 — Tăng lượng qua ngưỡng.** Chưa có GR/IR. Tăng item 10 lên 120 EA, giá giữ 100.000. Tính total và tuyến duyệt. Có thể chỉ duyệt phần tăng 2.000.000 để bỏ finance không?

**E2 — Đúng ranh giới.** Chưa có GR/IR. Giữ item 10 100 EA, đổi giá thành 110.000. Tính total, có restart không và cần mấy bước. Nếu finance được yêu cầu chỉ vì total bằng 12.000.000, cần kiểm gì?

**E3 — Giảm sau nhận một phần.** Item 10 đã GR 40 EA/4.000.000 và IR 20 EA/2.000.000; item 20 chưa thực hiện. Giảm order quantity item 10 còn 80 EA. Tính remaining quantity, current PO total, net GR/IR và GR-IR. Có được sửa GR gốc xuống để phù hợp order mới không?

**E4 — Giá mới chỉ cho phần chưa nhận.** Dùng history GR 40/IR 20 giống E3 nhưng chưa giảm order. Giữ 40 EA đã nhận ở giá cũ; 60 EA chưa nhận được áp giá 105.000. Giả sử tenant hỗ trợ đóng phần cũ và mở phần mới tương đương. Tính current PO total sau tổ chức lại, invoice còn thiếu của 40 EA cũ, value của 60 EA mới và cumulative invoice khi toàn bộ MAT-08 đã nhận/invoice. Item 20 vẫn chưa thực hiện.

**E5 — Giá mới cho toàn bộ đã invoice.** Item 10 đã GR 100/10.000.000 và IR 100/10.000.000. Hai bên đồng ý giá cuối 108.000 cho toàn bộ 100 EA. Tính value-only adjustment và quantity invoice lũy kế. Có nên tạo thêm invoice 8 EA ở giá 100.000 để đủ tiền không?

**E6 — Trả hàng chưa invoice.** Item 10 đã GR 40/4.000.000, chưa invoice. Trả vật lý 5 EA ở value giả định 100.000/EA. Tính net quantity/value và GR-IR. PO ordered quantity tự thành bao nhiêu? Cần quyết định gì về nhu cầu còn lại?

**E7 — Đổi nơi chịu chi phí tương lai.** Item 20 đã GR 10 EA/500.000 vào CC-A08, chưa invoice. Muốn 10 EA còn lại vào CC-B08, tổng lượng/giá giữ nguyên. Actual cũ nên nằm ở đâu, future amount là bao nhiêu và có cần reapproval dù total PO không tăng không?

### 20.3. Tự đối chiếu

Dừng tại đây nếu muốn tự giải trước.

| Câu | Checkpoint số liệu | Kết luận kiểm soát |
|---|---|---|
| E1 | Item 10 12.000.000 + item 20 1.000.000 = **13.000.000** | Manager rồi finance; policy tính total PO, không tính riêng delta |
| E2 | 100 ×110.000 +1.000.000 = **12.000.000** | Restart vì price change; chỉ manager; kiểm toán tử ngưỡng và route nếu xuất hiện finance |
| E3 | Remaining **40 EA**; current total **9.000.000**; GR 40/4.000.000, IR 20/2.000.000 | GR-IR credit **2.000.000**; manager reapproval; giữ chứng từ gốc |
| E4 | Old 40 =4.000.000; new 60 =6.300.000; item 20 =1.000.000; PO **11.300.000** | Manager reapproval; không để 60 cũ vẫn mở đồng thời 60 mới |
| E5 | 100 ×(108.000−100.000) = **800.000** debit; cumulative invoice **10.800.000**, quantity **100 EA** | Dùng điều chỉnh value phù hợp; không tạo quantity giả |
| E6 | Return 500.000; net **35 EA/3.500.000**; GR-IR credit **3.500.000** | Ordered 100 không tự thành 35; quyết định giao bù/hủy nhu cầu và open controls |
| E7 | Actual cũ **500.000 ở A**; future **500.000 ở B** | Receiver change cần duyệt lại; không tự chuyển actual cũ bằng sửa PO |

Giải thích thêm cho E4:

~~~text
Invoice đã có cho 20 EA cũ:             2.000.000
Invoice còn thiếu cho 20 EA cũ:         2.000.000
Invoice 60 EA mới ×105.000:             6.300.000
Cumulative invoice MAT-08:            10.300.000
Cumulative receipt MAT-08:            10.300.000
GR-IR sau hoàn tất scope MAT-08:               0
Payable trước payment:               10.300.000
Current PO cả item 20 chưa thực hiện:  11.300.000
~~~

Chênh 1.000.000 giữa PO và actual của E4 là item 20 chưa nhận/invoice theo đề, không phải lỗi tự phát sinh. Không cộng E4 với E3 hoặc E5; mỗi câu dùng trạng thái riêng.

E5 chỉ cho checkpoint value. Tài khoản nhận chênh lệch và document workflow phải đọc theo valuation/configuration thực tế. Trong fixture V/đủ coverage, cần đối chiếu phần điều chỉnh theo cách hạch toán phù hợp; không biến công thức 800.000 thành chỉ dẫn nhập tay vào một tài khoản bất kỳ.

## 21. Tiêu chí nghiệm thu và bàn giao

### 21.1. Điều kiện đóng một change case

Một thay đổi chỉ đủ bằng chứng hoàn tất khi:

1. Delta và phạm vi giá/quantity/receiver được xác định, không còn mô tả mơ hồ “sửa PO”.
2. Role tạo/duyệt phù hợp, đúng tuyến và đúng nội dung được duyệt.
3. Quyền sửa và field restrictions đã được tôn trọng trong kênh thực tế.
4. Output thử đúng nội dung/recipient và trạng thái; trường hợp chưa cần phát hành có quyết định rõ.
5. History cũ được giữ; mọi correction có chứng từ mới và reference đúng.
6. Open demand không bị tạo trùng hoặc đóng nhầm; các phụ thuộc nằm trong scope đã được kiểm.
7. Quantity/value/GR-IR/payable/cost object đạt expected tại cùng cutoff.
8. Các ngoại lệ, lỗi hoặc phần ngoài scope có owner; không dùng PASS chung che một control chưa đạt.

Không bắt buộc mọi change đều có bút toán mới. NOTE hoặc thay quantity chưa GR/IR có thể chỉ tác động dữ liệu PO/cam kết/approval. Bằng chứng cần phù hợp bản chất delta, thay vì ép mọi ca phải có một FI document.

### 21.2. Mẫu bàn giao

~~~text
Change case:
Business reason và scope:
Environment / app / role:
PO/item và baseline:
Delta đã lưu:
Current approval và decision references:
Current test output:
History giữ nguyên:
Correction/follow-on documents:
Current ordered / net GR / net IR:
Current value / GR-IR / payable:
Receiver/cost object:
Open demand và quyết định supplier:
Expected so với actual:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence references:
Exceptions và owner:
~~~

Khi bàn giao cho AP, cần nêu giá cũ/mới áp cho receipt/invoice nào; khi bàn giao cho kho, cần nêu quantity/date có hiệu lực; khi bàn giao cho approver, cần nêu delta và total đúng policy. Một ảnh màn hình PO mới không thay thế ba thông tin đó.

### 21.3. Câu hỏi tự kiểm trước khi ký kết quả

- Tôi có đang nhầm “được sửa” với “đã được duyệt” không?
- Tôi có bằng chứng phiên bản/nội dung supplier sẽ nhận không?
- Tôi có tính total trên đúng basis và đúng ranh giới ≤ hoặc > không?
- Tôi đã phân biệt phần chưa nhận, đã nhận chưa invoice và đã invoice chưa?
- Tôi có đang kỳ vọng PO change sửa ngược một posting cũ không?
- Tôi có cộng trùng history, debit/credit hoặc nhánh bài tập không?
- Tôi có biết remaining demand và receiver tương lai cuối cùng không?
- Kết luận của tôi dựa vào readback/chứng từ hay chỉ dựa vào thông báo save?

## 22. Tài liệu tham khảo và cách áp dụng

Nguồn SAP mô tả chức năng theo product/deployment/release được chọn trên trang. Khi đưa bài vào tenant, đối chiếu đúng phiên bản và app/API; các ngưỡng, roles, lệnh chặn output/GR và số liệu CHG-08 là thiết kế lab của bài.

- [Manage Workflows for Purchase Orders — SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/46c9e5b6ba7a4feeb920ca1cbad68c73.html): tham chiếu quản lý workflow PO và phạm vi cấu hình liên quan.
- [How to Configure Flexible Workflow for Purchase Orders — SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/c1acc9fa4c2041be952bb7c1c8f902ae.html?locale=en-us): đối chiếu cấu hình và cơ chế mở rộng trong đúng release.
- [Release Procedure with Classification — SAP Support Content](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362167913.html): tham chiếu classic release, không dùng thay cấu hình flexible workflow.
- [Manage Purchase Orders — SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/38cbf557c328be12e10000000a4450e5.html): tham chiếu ứng dụng và hành vi liên quan đến thay đổi/output.
- [Changing Account Assignments — SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/b47db65334e6b54ce10000000a174cb4.html): đối chiếu hạn chế account assignment khi có follow-on.
- [Version Management — SAP Support Content](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362167981.html?version=1.0): phân biệt quản lý version với các dấu vết thay đổi khác.
- [Subsequent Debits/Credits — SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e170b6531de6b64ce10000000a174cb4.html?version=LATEST): tham chiếu điều chỉnh value sau invoice.
- [Reporting Changes and Purchase Order History — SAP ERP](https://help.sap.com/docs/SAP_ERP_SPV/967e1c2a6a8c4183b7e07d28e7574445/c07fb65334e6b54ce10000000a174cb4.html): tham chiếu đọc dấu vết thay đổi và lịch sử chứng từ.

Mỗi bằng chứng thực hành vẫn phải lấy từ môi trường thử được giao. Một liên kết tài liệu mô tả khả năng chức năng không thay được kết quả test về quyền, workflow, output hoặc bút toán của chính tenant.
