# Thiết lập phê duyệt hoặc workflow phù hợp với nền tảng và loại chứng từ

## 1. Thiết kế phê duyệt từ hành vi nghiệp vụ cần kiểm soát

Phê duyệt mua hàng không chỉ là đưa một công việc vào hộp thư của cấp quản lý. Một cấu hình đầy đủ phải xác định:

- Chứng từ hoặc dòng chứng từ nào cần phê duyệt.
- Tại thời điểm nào hệ thống đánh giá điều kiện.
- Giá trị, currency, tổ chức và loại mua nào quyết định tuyến duyệt.
- Người nào được duyệt, theo trách nhiệm nào.
- Điều gì bị chặn khi chưa duyệt.
- Khi từ chối hoặc yêu cầu làm lại, chứng từ được xử lý ra sao.
- Khi nội dung đã duyệt thay đổi, có cần phê duyệt lại không.
- Bằng chứng nào chứng minh quyết định thuộc đúng phiên bản của chứng từ.

Một workflow có work item nhưng chứng từ vẫn được phát hành ngoài chủ đích chưa đạt yêu cầu. Một chứng từ bị giữ mãi vì không tìm thấy approver cũng chưa phải quy trình vận hành tốt. Cấu hình cần vừa bảo vệ quyết định mua hàng vừa có đường xử lý ngoại lệ rõ.

Bài học thuộc phạm vi SAP Functional: chuyển chính sách thành điều kiện cấu hình, chọn cơ chế được nền tảng hỗ trợ và chứng minh kết quả bằng chứng từ, quyền và nhật ký. Không thực hiện một workflow thật trong lúc đọc bài.

Không có bộ tình huống thực hành riêng được giao. Các tên PUR-AP, U-LAP, CC-X, các mức tiền và chứng từ ví dụ là dữ liệu giả lập của bài. Chúng không phải hạn mức chuẩn SAP hoặc chính sách mặc định của một doanh nghiệp.

## 2. Chọn cơ chế theo nền tảng trước khi chọn màn hình

### 2.1. Cơ chế classic và flexible khác nhau

**Classic release procedure** sử dụng các đối tượng như release group, release code, release strategy, prerequisites và release indicators. Ở procedure có classification, characteristics cùng class mô tả điều kiện chọn strategy.

**Flexible workflow** sử dụng workflow scenarios được hỗ trợ, start conditions, step conditions, recipients, thứ tự xử lý và exception handling. Việc cấu hình quy trình thường thực hiện qua ứng dụng Manage Workflows tương ứng với business object.

Cả hai đều có thể phục vụ phê duyệt, nhưng không cấu hình thay thế nhau bằng cách đổi tên. Một release code không tự trở thành recipient rule của flexible workflow; một characteristic không tự là start condition trong app.

### 2.2. Ma trận quyết định ban đầu

| Môi trường | Hướng kiểm đầu tiên | Điều cần tránh |
|---|---|---|
| SAP ERP/ECC có quy trình đang chạy | Classic release và SAP Business Workflow hiện hữu theo phạm vi triển khai | Giả định có toàn bộ apps flexible workflow của S/4HANA |
| SAP S/4HANA on-premise hoặc Private Edition | Khả năng classic/flexible của release, business object và document type thực tế | Cho rằng mọi chứng từ đều đã chuyển sang flexible |
| SAP S/4HANA Cloud Public Edition | Configuration activities, workflow scenarios và apps được phát hành cho scope | Áp nguyên transaction/customizing của on-premise |
| Central Procurement | Scenario tại hub và quan hệ với connected system | Dùng workflow ID và trạng thái của local procurement như thể cùng đối tượng |
| Tích hợp hệ thống phê duyệt ngoài | Quyền quyết định, interface, trạng thái ERP và audit của hai phía | Email hoặc ACK tích hợp tự được coi là release ERP |

Ma trận định hướng cách khảo sát. Không dùng nó để suy một tenant cụ thể đã kích hoạt chức năng nào.

SAP khuyến nghị flexible workflow cho purchase orders trong tài liệu S/4HANA tương ứng, đồng thời nêu các khả năng như Manage Workflows và Approval Details phụ thuộc cơ chế được chọn. Việc một business workflow truyền thống vẫn tồn tại không có nghĩa hai cơ chế được dùng chồng cho cùng một quy trình. [SAP – Configure Flexible Workflow for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/c1acc9fa4c2041be952bb7c1c8f902ae.html?locale=en-us)

### 2.3. Fiori không tự có nghĩa flexible workflow

My Inbox có thể là điểm người dùng xử lý tasks của những scenarios được tích hợp. Việc có một tile hoặc một task trên Fiori chưa nói đầy đủ backend đang dùng classic release, một SAP Business Workflow truyền thống hay flexible workflow.

Muốn xác định cơ chế, đọc business object, scenario, document-type activation, release fields và workflow instance thực tế. Không thiết kế cấu hình chỉ từ giao diện của người duyệt.

### 2.4. Ghi phiên bản và phạm vi

Một bảng khảo sát nên có deployment, release, system/client hoặc tenant, business object, document category/type, app tạo chứng từ, app phê duyệt, scenario đang dùng và trạng thái cấu hình.

Tên app có thể được thay thế hoặc scenario cũ không được phát triển thêm ở release mới. Không hard-code workflow template ID từ một tài liệu cũ vào thiết kế mới. Tìm scenario được hỗ trợ cho đúng release, bao gồm local hay centrally managed document.

## 3. Loại chứng từ quyết định đối tượng phê duyệt

### 3.1. Purchase requisition: phê duyệt nhu cầu

PR phê duyệt yêu cầu mua nội bộ. Cần biết release **từng dòng** hay **toàn PR**. Hai cách có thể cho tuyến duyệt khác nhau dù PR có cùng tổng tiền.

| Cách duyệt | Đối tượng | Câu hỏi quan trọng |
|---|---|---|
| Item-level | Một PR item | Điều kiện và approver của từng item là gì? |
| Overall/header-level | PR như một tổng thể | Giá trị nào dùng làm tổng và phải duyệt bao nhiêu cấp? |

SAP hỗ trợ cấu hình flexible workflow cho overall và item-level release của PR trong scenarios liên quan. Preconditions được cung cấp phụ thuộc cấp phê duyệt. Thiết lập document type và scenario phải khớp nhau. [SAP – Manage Workflows for Purchase Requisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/bacc21e14d6c4b0fbf53dca3218abdd5.html?q=flexible+workflow)

Không lấy cấu hình ví dụ NB/NBS làm quy tắc không đổi. Document types và settings của khách hàng có thể khác. Đọc cấu hình tenant thay vì suy từ tên NB.

PR được duyệt chưa tự có supplier commitment giống PO, cũng chưa chứng minh PO đã được duyệt. Đường convert hoặc source assignment cần được kiểm riêng theo quy trình.

### 3.2. Purchase order: phê duyệt cam kết mua

PO thường được duyệt ở mức chứng từ theo scenario hỗ trợ. Item data có thể tham gia điều kiện, nhưng điều đó không tự biến quyết định thành release từng dòng PO độc lập.

Phải xác định sau phê duyệt PO được phép làm gì: phát output cho supplier, thực hiện bước tiếp theo nào và có những restrictions nào. Đừng mặc định mọi nền tảng đều chặn GR, invoice và payment bằng cùng một release status.

Nếu chính sách yêu cầu cấm phát hành trước duyệt, test đúng output channel, bao gồm giao diện mua hàng hoặc tích hợp đang sử dụng trong scope. Một screenshot “In Approval” chưa chứng minh không có message gửi supplier.

### 3.3. Purchase contract và scheduling agreement

Hợp đồng có validity, target amount/quantity và business object riêng. Không sao chép start conditions hoặc restart behavior của PO rồi kết luận contract approval đã đúng.

Flexible workflow cho purchase contracts có ứng dụng và tính năng riêng. SAP còn phân biệt approval step với review step: review phục vụ theo dõi, không phải quyền approve/reject. [SAP – Manage Workflows for Purchase Contracts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/0b59376b880845b8a190bd5a339eed14.html)

Scheduling agreement, release documents hoặc call-offs có thể có luồng khác tùy giải pháp. Cần đọc khả năng được hỗ trợ; không cho rằng mọi purchasing document dùng chung một app Manage Workflows.

### 3.4. Service entry sheet: xác nhận dịch vụ đã thực hiện

PO approval cho phép mua dịch vụ, còn service entry approval xác nhận công việc đã thực hiện theo phạm vi. Hai quyết định khác nhau.

Với lean services, dùng scenario và ứng dụng dành cho service entry sheets. Người nghiệm thu có thể được xác định theo accounting object, trách nhiệm hoặc cấu hình được hỗ trợ. Không dùng app của lean services làm bằng chứng legacy external services có cùng workflow.

SAP mô tả việc submit SES để phê duyệt, xử lý approve/reject trong My Inbox và tác động tiếp theo, như tạo goods receipt sau approval trong quy trình lean-services được tài liệu nêu. [SAP – Approval Process of Service Entry Sheets](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/ddb5845dfd6744ffbfada3470be8e36d.html?version=2023.latest)

Vì approval có thể dẫn tới logistics/accounting effects, cần đọc document flow. Phê duyệt không chỉ là một task được đánh dấu hoàn thành.

### 3.5. Supplier invoice: phê duyệt hoặc giải tỏa theo trạng thái hóa đơn

Invoice workflow không tự đồng nghĩa PO approval. Các scenarios phổ biến được SAP mô tả gồm **Parked Invoice as Complete** và **Blocked Invoice**, với activation và điều kiện riêng. [SAP – Configure Flexible Workflow for Supplier Invoices](https://help.sap.com/docs/PRODUCT_ID/0e602d466b99490187fcbb30d1dc897c/ff92035b3da94a14a3d2d0faffad564c.html)

Một blocked invoice có thể đã có accounting posting nhưng bị chặn payment. Một parked invoice có trạng thái khác. Phải ghi rõ đối tượng được duyệt là gì và approval thay đổi trạng thái nào.

Không lấy “invoice workflow completed” để khẳng định tiền đã ra ngân hàng. Payment proposal, payment release và bank execution thuộc những bước riêng.

## 4. Chuyển chính sách thành bảng quyết định

### 4.1. Chính sách phải định nghĩa amount basis

“Trên 50 triệu cần kế toán duyệt” còn thiếu:

- Amount của một item hay toàn chứng từ?
- Net, gross, gồm thuế, planned delivery costs hay loại giá trị nào?
- Currency VND hay amount đã đổi sang currency policy?
- Ngày và tỷ giá nào nếu có chuyển đổi?
- Open value hay toàn value, đặc biệt với contracts?
- Item bị xóa, return item hoặc thay quantity có tham gia tổng không?
- Tại thời điểm create, submit hay save change?
- Trường chuẩn của workflow có đúng ý nghĩa policy không?

Không cộng net ở PR với gross ở PO rồi gọi là cùng threshold. Không dùng amount hiển thị trên email như nguồn duy nhất.

Nếu condition chuẩn không đáp ứng cách tính, cần đánh giá supported extensibility hoặc điều chỉnh thiết kế cùng owner. Không tự viết custom field amount không có nguồn tính và audit.

### 4.2. Chính sách PUR-AP giả lập

Trong bài này, PO thuộc company C-EX, purchasing organization P-EX, currency VND, loại document D-EX. Amount basis là **total net amount được chốt theo định nghĩa test**, không thuế, không exchange rate và không khoản phụ.

Mỗi PO phải có ít nhất một người duyệt độc lập với U-LAP:

| Amount A | Tuyến cần đủ, theo thứ tự |
|---|---|
| 0 < A ≤ 50.000.000 | QL-NC |
| 50.000.000 < A ≤ 200.000.000 | QL-NC → TC-DUYET |
| A > 200.000.000 | QL-NC → TC-DUYET → GD-DUYET |

QL-NC là người quản lý nhu cầu, TC-DUYET là người duyệt tài chính, GD-DUYET là người có hạn mức cao hơn. Đây là ba vai trò nghiệp vụ, không phải mặc nhiên tên technical role hoặc user SAP.

A ≤ 0, currency ngoài VND hoặc document type ngoài scope cần xử lý theo rule riêng được xác nhận. Không tự cho chúng vào nhánh giá trị thấp. Trong test, thiết lập validation/routing phù hợp để không phát hành ngoài chính sách.

### 4.3. Các điều kiện bổ sung

Ví dụ có thêm yêu cầu:

- Người lập không được tự duyệt bất kỳ bước nào.
- Mỗi chức năng phê duyệt bắt buộc cần quyết định của người có thẩm quyền; không bỏ qua vì không tìm thấy agent.
- Thiếu approver phải có exception và giữ trạng thái chưa được phát hành theo design.
- Reject không tự đổi thành approved.
- Deadline không tự approve.
- Sửa amount, supplier hoặc nội dung quan trọng phải được đánh giá restart/reapproval theo khả năng solution và policy.
- Người sửa workflow không tự được thực hiện mọi quyết định mua hàng.

Các yêu cầu này phải được ánh xạ vào tính năng hoặc validation thực tế. Không viết trong tài liệu là hệ thống đã cưỡng chế khi mới có một quy định trên giấy.

### 4.4. Boundary tests là một phần của policy

| Giá trị | Expected route |
|---|---|
| 49.999.999 | QL-NC |
| 50.000.000 | QL-NC |
| 50.000.001 | QL-NC → TC-DUYET |
| 200.000.000 | QL-NC → TC-DUYET |
| 200.000.001 | QL-NC → TC-DUYET → GD-DUYET |

Từ “từ 50 triệu” khác “trên 50 triệu”. Cần thống nhất toán tử trước khi cấu hình. Bài dùng đúng dấu ≤ và > như bảng.

## 5. PR item-level và overall: cùng dữ liệu có thể cho kết quả khác

PR-EX có hai items độc lập trong ví dụ:

| Item | Net value |
|---|---:|
| 10 | 40.000.000 |
| 20 | 30.000.000 |
| Tổng | 70.000.000 |

Để minh họa, dùng bảng threshold PUR-AP như policy thử cho từng cách, nhưng không cộng hai mô hình vào cùng execution.

### 5.1. Item-level branch

Nếu scope là từng item, mỗi item ≤ 50.000.000 nên mỗi item có tuyến QL-NC. Hai items có thể có accounting responsibility khác nhau. Phải resolve agent theo item, không lấy cost center của item 10 cho mọi dòng.

Hai work items không tự là hai PRs. Workflow references phải giữ PR number và item number.

### 5.2. Overall branch

Nếu scope là toàn PR, A = 70.000.000 và tuyến là QL-NC → TC-DUYET theo giả định policy của nhánh.

Không dùng result item-level làm bằng chứng overall control đã đạt. Nếu business muốn kiểm cả item responsibility và total approval, cần thiết kế scenario được hỗ trợ, không khởi động hai cơ chế chồng lên cùng một document mà không có mô hình rõ.

### 5.3. Partial release và conversion

Nếu chỉ item 10 được duyệt, kiểm hành vi convert item đó và item 20 theo quy trình. Một overall status tổng hợp không thay kết quả item-level.

Cần negative test: user không được convert item chưa đủ release nếu policy và configuration yêu cầu như vậy. Ghi đúng app/interface đã test; hành vi ở một app không tự chứng minh mọi tích hợp đã kiểm.

## 6. Classic release procedure: những đối tượng cần hiểu

### 6.1. Classification không chỉ là bảng ngưỡng tiền

Với procedure có classification, characteristics có thể dựa vào communication structures như CEBAN cho PR và CEKKO cho external purchasing documents trong các phạm vi được hỗ trợ. Class type 032 được dùng cho release strategies theo tài liệu SAP.

Class/characteristics giúp xác định strategy; release group, release codes, prerequisites và indicators quyết định luồng và status. SAP mô tả PR có procedure with/without classification, còn thiết kế classification cần phân biệt overall và item-level. [SAP Learning – Configuring Release Procedures](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/configuring-release-procedures-in-customizing)

Không tạo characteristic bằng tên trường đoán được. Xác định đúng structure/field, data type, currency/unit và giá trị runtime của release communication data.

### 6.2. Mapping policy tới classic objects

| Nhu cầu policy | Đối tượng classic cần kiểm |
|---|---|
| Chọn đúng chứng từ và ngưỡng | Characteristics, class và strategy values |
| Cấp duyệt | Release codes và người được phép release |
| Thứ tự QL trước TC | Release prerequisites |
| Trạng thái chưa được phát hành | Initial release indicator và permitted follow-on actions |
| Trạng thái duyệt đủ | Final release status/indicator |
| Sửa sau duyệt | Changeability, value tolerance và strategy redetermination |
| Tạo task cho approver | Business Workflow integration nếu được dùng |
| Chặn người không có thẩm quyền | Release authorization và các quyền nghiệp vụ liên quan |

Một release code được đặt tên TC không tự xác định đúng user hoặc giới hạn tổ chức. Phải kiểm role/authorization assignments và work item routing nếu có.

### 6.3. Không trộn condition determination với quyền thực hiện

Strategy được xác định đúng không có nghĩa mọi người nhìn thấy mã đó đều được release. Ngược lại, một user có quyền release code không bảo đảm document đã match đúng strategy.

Cần kiểm cả:
1. Document được chọn vào đúng strategy.
2. Release prerequisites hoạt động.
3. Người có quyền đúng thực hiện được.
4. Người không có quyền không thực hiện được.
5. Final indicator có đúng tác động business.

Một task biến mất khỏi inbox chưa tự chứng minh release status đã đổi. Đọc document release fields và actual result.

### 6.4. Changeability và value tolerance

Classic release có các controls về khả năng đổi và reset/redetermine khi document thay đổi, trong đó value tolerance có thể được dùng. Không mặc định mọi tăng giá đều reset, hoặc mọi giảm giá đều giữ approval.

Cần ghi policy cụ thể, giá trị cấu hình và test ở hai phía tolerance. Nếu đổi currency, document type hoặc tổ chức làm strategy khác, cần test transition chứ không chỉ amount increase.

Không dùng tolerance phần trăm như giấy phép sửa supplier hoặc specification sau duyệt. Những loại thay đổi đó cần được xem xét theo supported fields và control design.

## 7. Flexible workflow: tách chọn workflow và chọn bước

### 7.1. Workflow-level start conditions

Start conditions quyết định workflow definition nào được chọn khi business event của scenario xảy ra. Cần xác định event thật: save, submit, thay đổi restart-relevant hoặc một hành vi cụ thể của app. Không nói “tạo draft là bắt đầu duyệt” nếu chưa test trigger của scenario.

Các conditions khả dụng có thể gồm company code, document type, purchasing organization, purchasing group, currency, amount hoặc dữ liệu item, nhưng danh sách không giống nhau ở mọi business object, cấp duyệt và release.

Một thiết kế nên ghi rõ:

| Condition | Source field thực tế | Toán tử | Giá trị | Scope |
|---|---|---|---|---|
| Company | Field của business object | = | C-EX | Header |
| Document type | Field thực tế | = | D-EX | Header |
| Currency | Currency của basis | = | VND | Header/basis |
| Net amount | Giá trị được scenario cung cấp | > | 200.000.000 | Theo policy |
| Purchasing organization | Field thực tế | = | P-EX | Header |

Không tự giả định “material group có trong ít nhất một item” và “mọi item đều thuộc material group” là cùng condition. Cần đọc ý nghĩa AND/OR và điều kiện liên quan collection items trong app.

### 7.2. Step-level conditions

Sau khi chọn workflow, step conditions xác định bước nào được thực hiện. Một start condition đúng chưa bảo đảm mọi bước bắt buộc đều chạy.

Ví dụ dùng một workflow chung cho PO trong scope:

| Step | Condition logic | Recipient function | Bắt buộc trong thiết kế |
|---|---|---|---|
| 10 | A > 0 | QL-NC | Có |
| 20 | A > 50.000.000 | TC-DUYET | Có khi condition đạt |
| 30 | A > 200.000.000 | GD-DUYET | Có khi condition đạt |

Cấu trúc này chỉ được dùng nếu scenario hỗ trợ các fields và toán tử cần thiết. Không copy điều kiện giữa steps bằng description mà bỏ actual threshold.

Một lỗi thường gặp: workflow start cho A > 0 nhưng mọi approval step lại có điều kiện A > 200.000.000. Khi A = 80.000.000, không còn bước applicable. Hành vi thực tế có thể là automatic release theo scenario. Vì vậy cần test “workflow được chọn nhưng không có step áp dụng”, không chỉ “không workflow match”.

### 7.3. Hai cách thiết kế có thể hợp lệ

**Cách một:** Một workflow cho scope, thêm các bước có conditions như bảng trên.

**Cách hai:** Các workflows theo từng khoảng amount, mỗi workflow chứa đầy đủ tuyến cần thiết.

Trong cả hai, kết quả mong đợi là QL-NC → TC-DUYET → GD-DUYET khi A > 200.000.000. Không cấu hình một workflow chỉ QL, một workflow chỉ TC và một workflow chỉ GD rồi kỳ vọng hệ thống tự cộng chúng thành ba cấp.

Với mechanism first-match của các Manage Workflows scenarios được mô tả, hệ thống chọn một workflow phù hợp theo thứ tự. Nếu muốn ba cấp, workflow được chọn phải thể hiện đủ logic ba cấp hoặc dùng thiết kế được scenario hỗ trợ tương đương.

### 7.4. Đừng đánh đồng step skipped và approved

Một step có condition không đạt hoặc là optional không có agent có thể được skip theo scenario. Skip không phải quyết định của người duyệt.

Audit cần phân biệt:
- Step không applicable vì business condition.
- Step applicable và có người approve.
- Step bị skip do optional/agent behavior.
- Step bị cancel vì restart hoặc một branch khác.
- Step lỗi và chưa có quyết định.

Nếu policy cần một quyết định tài chính, trạng thái skip không thể tự được ghi là TC-DUYET approved.

## 8. Thứ tự workflow, overlap và fallback

### 8.1. First-match cần được thiết kế rõ

Trong flexible workflow cho PO, SAP mô tả thứ tự kiểm start conditions: workflow phù hợp đầu tiên được dùng. Nếu nhiều workflows cùng match, thứ tự quyết định kết quả. Tài liệu cũng mô tả default Automatic Release trong những conditions liên quan. [SAP – Configure Flexible Workflow for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/c1acc9fa4c2041be952bb7c1c8f902ae.html?locale=en-us)

Ví dụ lỗi:

| Thứ tự | Start condition | Steps |
|---|---|---|
| 1 | A > 0 | QL-NC |
| 2 | A > 50.000.000 | QL-NC → TC-DUYET |
| 3 | A > 200.000.000 | QL-NC → TC-DUYET → GD-DUYET |

A = 250.000.000 match workflow 1 trước, nên chỉ một cấp được dùng. Không có chuyện workflow 2 và 3 tự chạy nối tiếp để bù đủ approvals.

Có thể xử lý bằng intervals không overlap, hoặc sắp xếp đặc thù/giá trị cao trước nếu conditions và policy phù hợp. Một thiết kế đúng vẫn cần negative tests, vì thêm một workflow mới có thể thay thứ tự.

### 8.2. Ví dụ ordered definitions

Một phương án logic cho test PUR-AP:

| Ưu tiên | Điều kiện scope và amount | Route đầy đủ |
|---|---|---|
| 1 | Đúng scope; A > 200.000.000 | QL-NC → TC-DUYET → GD-DUYET |
| 2 | Đúng scope; 50.000.000 < A ≤ 200.000.000 | QL-NC → TC-DUYET |
| 3 | Đúng scope; 0 < A ≤ 50.000.000 | QL-NC |
| 4 | Nhóm ngoại lệ được design bao phủ | Một tuyến kiểm tra thủ công bắt buộc hoặc xử lý được hỗ trợ |
| Cuối | Delivered/default definition theo hướng dẫn scenario | Hành vi đã được hiểu và kiểm |

Hàng 4 không khẳng định mọi scenario có một condition “ngoại lệ” sẵn. Cần xây coverage bằng fields được hỗ trợ, hoặc dùng validation ngoài workflow để không cho chứng từ sai policy đi vào automatic fallback.

Nếu tất cả exceptions đã bị validation chặn trước, ghi bằng chứng của validation. Nếu cần business reviewer cho unmatched cases, phải có workflow manual thật sự match các cases đó và mandatory step có agent hợp lệ.

### 8.3. Automatic release có thể đúng hoặc sai theo policy

Một doanh nghiệp có thể cho phép một nhóm low-value được tự động release khi đủ điều kiện. Khi đó automatic release là một quyết định thiết kế, cần scope và bằng chứng.

PUR-AP giả lập yêu cầu mọi PO trong scope có ít nhất một approver độc lập. Vì vậy delivered automatic release không được vô tình trở thành đường cho PO chưa đủ policy. Không chỉ đặt custom workflow lên đầu rồi bỏ qua unmatched cases.

Cần kiểm cả:
1. Không start definition custom nào match.
2. Có definition match nhưng không step nào applicable.
3. Step applicable nhưng agent không tìm được.
4. Definition nằm ngoài validity hoặc chưa active.
5. Document type chưa kích hoạt scenario.

Năm tình huống có thể dẫn tới kết quả khác nhau. Không gộp chúng thành một nhãn “workflow không chạy”.

### 8.4. Không tự xóa default để đạt cảm giác an toàn

Một số scenario có chỉ dẫn giữ delivered/default workflow active ở cuối. Xóa hoặc deactivate tùy ý có thể gây Workflow Not Yet Started, lỗi hoặc hành vi khác theo business object.

Cách làm là đọc hướng dẫn scenario, giữ cấu hình được hỗ trợ và thiết kế coverage/validation phù hợp chính sách. Nếu mặc định chưa phù hợp, cần một phương án cụ thể đã test, không dùng một quy tắc chung “xóa automatic release” cho mọi chứng từ.

Purchase contract là ví dụ SAP mô tả default automatic approval và những điều kiện khi không workflow process được trigger. Không suy hành vi đó giống mọi PR/PO/SES. [SAP – Manage Workflows for Purchase Contracts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/0b59376b880845b8a190bd5a339eed14.html)

## 9. Xác định approver: dữ liệu trách nhiệm là một phụ thuộc

### 9.1. Vai trò nghiệp vụ khác user kỹ thuật

QL-NC, TC-DUYET và GD-DUYET là chức năng. Khi cấu hình cần resolve thành business users/agents thật trong environment.

Một bảng mapping người duyệt nên có:

| Cột | Ví dụ logic |
|---|---|
| Function | QL-NC hoặc TC-DUYET |
| Organizational scope | Company C-EX, purchasing organization P-EX |
| Accounting scope | Cost center/project nếu rule áp dụng |
| Effective validity | Từ/đến phù hợp |
| Source responsibility | HR manager, accounting responsible, team function hoặc user trực tiếp |
| Technical user/agent | Giá trị đã được xác minh |
| Authorization scope | App/task/action và organization cần có |
| Substitute | Cơ chế được hỗ trợ và thời hạn |
| Evidence | Record nguồn và kết quả runtime |

Không đưa password hoặc tokens vào bảng. Không chọn một user chỉ vì tên hiển thị có chữ “Finance”.

### 9.2. Manager-based determination

Nếu dùng Manager of Workflow Initiator hoặc chuỗi manager, cần employee–manager relationships đúng. Người tạo chứng từ có thể là technical interface user, purchaser thay mặt requester hoặc một loại initiator khác; phải xác định scenario dùng actor nào.

SAP chỉ rõ các agent determination dạng manager cần dữ liệu quan hệ employee–manager. Thiếu relationship là lỗi dependency, không được giải bằng cách đổi net amount để sang tuyến khác. [SAP – Configure Flexible Workflow for Purchase Requisitions](https://help.sap.com/docs/PRODUCT_ID/af9ef57f504840d2b81be8667206d485/91ab576eaf58475f8934d2dcef16edb3.html)

Đừng tự coi người chịu trách nhiệm cost center là HR line manager. Hai roles có thể do hai người khác nhau và phục vụ hai loại approval khác nhau.

### 9.3. Accounting-object responsibility

Nếu recipient là người chịu trách nhiệm accounting object, phải kiểm cost center/project hoặc object liên quan của đúng item. Nếu một PR có nhiều account assignments, cần xem rule xử lý collection và recipients thực tế.

Một cost center có tên người chịu trách nhiệm nhưng không có user mapping phù hợp vẫn có thể không resolve được agent. Cần kiểm source field mà scenario thật sự đọc.

Không dùng trách nhiệm của header hoặc item đầu tiên thay cho toàn bộ document khi design cần nhiều owners. Nếu overall release cần tổng hợp nhiều responsibilities mà standard scenario không hỗ trợ như mong muốn, phải thiết kế và kiểm extensibility phù hợp.

### 9.4. Teams and responsibilities

Các scenarios hỗ trợ có thể dùng team functions trong Responsibility Management. Team type, function, responsibility values và members cần khớp với recipient option của workflow.

SAP mô tả việc cấu hình teams/members/functions và ánh xạ trách nhiệm tới hoạt động/scenario, nhưng khả năng sử dụng cụ thể phụ thuộc application và scenario. Không giả định mọi chức năng của PR item-level đều có trên PR header hoặc PO. [SAP – Manage Teams and Responsibilities, Procurement](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/2f937a38a53349c8a1b3d5803541e4dc.html?version=2023.latest)

Trong test, chọn hai organizational scopes có approvers khác nhau để chứng minh rule không trả cùng một user cho tất cả documents.

### 9.5. Static user assignment

Gán user trực tiếp có thể phù hợp cho test hoặc một quy trình ít thay đổi, nhưng cần ownership khi người đó chuyển việc, nghỉ hoặc account bị khóa. Một workflow definition không tự cập nhật theo chính sách HR nếu chỉ chứa tên người.

Thay user trong structure hay responsibility source có thể tác động tasks mới và tasks đang chạy khác nhau. Phải kiểm runtime instance; không giả định mọi pending task tự chuyển sang người mới.

## 10. Một hoặc nhiều recipients trong một bước

### 10.1. Một người trong nhóm duyệt hay tất cả cùng duyệt?

“Gửi cho hai người tài chính” còn mơ hồ. Có thể là:
- Một trong hai người quyết định là đủ.
- Cả hai đều phải approve.
- Một người review, một người approval.
- Hai chức năng khác nhau phải được thực hiện nối tiếp.

Trong PR flexible workflow được tài liệu mô tả, có thể chọn một hoặc tất cả recipients cho step tương ứng. Không áp khả năng của scenario đó cho mọi business object mà chưa kiểm. [SAP – Manage Workflows for Purchase Requisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/bacc21e14d6c4b0fbf53dca3218abdd5.html?q=flexible+workflow)

Nếu policy đòi hai chức năng QL và TC, một step “one of QL/TC” không đáp ứng. Cần hai decisions theo thứ tự hoặc mô hình được hỗ trợ cho yêu cầu đó.

### 10.2. Người được xác định trùng ở hai cấp

Một người có thể đồng thời xuất hiện trong manager và finance responsibility. Điều đó không tự thỏa chính sách phân tách chức năng. PUR-AP yêu cầu function approvals độc lập theo thiết kế được chốt, nên phải kiểm người thực thi và quyền/hạn mức phù hợp.

Nếu business cho phép một cá nhân giữ nhiều chức năng ở một scope, chính sách cần nói rõ cách approvals được tính. Không dùng việc workflow tự resolve cùng user để mặc định đó là policy hợp lệ.

Đối với self-approval, phải kiểm cả creator, requester và initiator theo business definition. Chúng không luôn cùng technical user.

### 10.3. Mandatory và optional steps

Step có điều kiện A > 50.000.000 khác với step optional. Condition quyết định applicability; optional có thể thay cách xử lý khi không có agent trong những scenarios hỗ trợ.

SAP mô tả PR optional step có thể bị skip khi không tìm được approver; sau exclusion nếu không còn recipient, mandatory step có thể vào error theo scenario. Vì vậy không đặt TC-DUYET optional chỉ để giảm lỗi agent determination. [SAP – Workflow Features for Purchase Requisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/2c6e00fd27944d7aa6a2ff1231a76d29.html)

PUR-AP cần decision tài chính khi A > 50.000.000. Nếu thiếu agent, kết quả mong đợi là exception và giữ chưa release theo design, không skip cấp tài chính.

### 10.4. Substitute và forwarding

Substitution, delegation hoặc forwarding phải dùng cơ chế được solution hỗ trợ. Ghi ai ủy quyền, ai nhận, thời gian và phạm vi. Người thay vẫn cần authority và authorization theo policy.

Một task được forward không tự nâng hạn mức người nhận. Workflow administrator có thể có khả năng điều phối task nhưng không mặc nhiên được phê duyệt purchase thay business owner.

Test người thay có hiệu lực và hết hiệu lực; đọc actual actor trong audit. Nếu decision được ghi dưới người nhận, phải truy được nguồn substitution/forwarding khi cần.

## 11. Phân quyền và chống tự duyệt

### 11.1. Có task chưa chắc có quyền thực hiện

Một recipient được xác định đúng có thể:
- Không thấy task vì UI/catalog hoặc filter.
- Thấy task nhưng không mở được business document.
- Mở được nhưng không có action.
- Có action nhưng bị từ chối vì backend authorization/scope.
- Approve task nhưng business update lỗi do lock hoặc data inconsistency.

Cần xác định bước lỗi trước khi cấp role. Không cấp toàn bộ purchasing quyền rộng cho người duyệt chỉ vì một task không mở được.

### 11.2. Chống tự duyệt là yêu cầu phải hiện thực và test

Tùy scenario, có thể có exclusion hoặc supported custom logic để loại một số actors; nếu chuẩn không đáp ứng định nghĩa self-approval của business, cần giải pháp bổ sung được hỗ trợ.

Không viết “SAP luôn ngăn creator tự duyệt” cho mọi cơ chế. Phải có bằng chứng:
- U-LAP không nhận/không được thực hiện approval của chính chứng từ theo policy.
- Khi U-LAP trùng recipient, hệ thống có kết quả đúng theo design.
- Nếu exclusion làm không còn recipient, không automatic release ngoài policy.
- Substitute không trở thành đường lách self-approval.
- Administrative forwarding không bỏ qua authority.

Không dùng một user dùng chung để vừa tạo vừa duyệt trong test. Nếu mọi steps chạy dưới cùng account, không chứng minh segregation.

### 11.3. Tách những quyền khác nhau

| Quyền hoặc chức năng | Không tự bao gồm |
|---|---|
| Tạo PR/PO | Duyệt cùng chứng từ |
| Duyệt nhu cầu | Duyệt supplier invoice hoặc payment |
| Cấu hình workflow | Quyết định mua trong phạm vi mọi company |
| Quản trị workflow errors | Phê duyệt thay business owner |
| Nghiệm thu dịch vụ | Phát hành payment |
| Xem chứng từ | Sửa amount hoặc thay supplier |
| Duyệt invoice blocked | Tiền đã được ngân hàng chi |

Supplier invoice scenarios có các authorization checks riêng có thể được cấu hình theo tài liệu. Không suy chỉ từ My Inbox role rằng mọi invoice action đã được kiểm quyền theo mong muốn. [SAP – Configure Flexible Workflow for Supplier Invoices](https://help.sap.com/docs/PRODUCT_ID/0e602d466b99490187fcbb30d1dc897c/ff92035b3da94a14a3d2d0faffad564c.html)

### 11.4. Negative tests theo đúng scope

Test một approver company khác, một user chỉ có display, một creator trùng agent và một substitute không còn hiệu lực. Ghi app/interface, actor, timestamp, document version và actual denial message.

Một lần bị từ chối ở Fiori không chứng minh mọi API hoặc giao diện được dùng trong quy trình cũng bị chặn. Chọn các channels thật sự nằm trong phạm vi dự án, không bịa thêm một checklist cho những channels không tồn tại.

## 12. Approve, reject, review và rework

### 12.1. Quyết định có ý nghĩa khác nhau

Approve là quyết định theo authority. Reject biểu thị không chấp nhận theo workflow configuration. Review có thể chỉ là theo dõi mà không approve/reject. Request rework trả về để sửa trong scenarios hỗ trợ.

Không chuyển một bước kiểm tra bắt buộc thành reviewer chỉ để giảm số tasks. Người nhận notification review không tạo approval decision.

### 12.2. Reject không tự là delete

Khi reject, cần xác định document status, current instance và có được sửa/resubmit không. Không coi rejection là một goods movement reversal hoặc hủy mọi follow-on document.

PUR-AP policy mong đợi không release từ rejection. Nếu exception handling cho phép tiếp tục sang bước sau theo một cấu hình cụ thể, phải chứng minh toàn bộ kết quả vẫn đáp ứng policy; không chọn action “continue” chỉ để workflow khỏi treo.

### 12.3. Rework phải nối với phiên bản

PO-EX ban đầu 80.000.000 bị QL-NC yêu cầu sửa. Creator giảm quantity, amount còn 48.000.000. Rework behavior phụ thuộc restart conditions và action configuration.

Có thể lặp lại step, restart hay tiếp tục theo scenario. Business phải chốt quyết định của người duyệt cũ áp dụng cho nội dung nào. Không copy audit approval của 80.000.000 sang phiên bản 48.000.000 như thể họ đã ký cùng nội dung.

Ngược lại, nếu sửa từ 48.000.000 lên 80.000.000, kết quả cuối phải có TC-DUYET theo policy. Một cấu hình chỉ lặp QL mà không đánh giá route mới sẽ không đạt.

### 12.4. Withdrawal và cancellation

Withdraw from approval, cancel workflow instance và hủy business document không phải một thao tác đồng nghĩa. Scenario có thể để business object vẫn ở In Approval sau khi administrator cancel instance.

Cần đọc status thực tế sau mỗi action. Một task không còn trong inbox có thể do canceled, claimed bởi người khác hoặc lọc UI, không tự là approval hoàn tất.

## 13. Sửa chứng từ và phê duyệt lại

### 13.1. Approval phải gắn với nội dung được duyệt

Một PO đã duyệt 48.000.000 không tự có authority cho phiên bản 80.000.000. Chính sách có thể coi các thay đổi sau là quan trọng:

- Tăng quantity hoặc net price làm vượt hạn mức.
- Thay supplier, company hoặc purchasing organization.
- Thay cost center/project hoặc account assignment.
- Thay currency hoặc commercial terms có tác động cần kiểm.
- Thêm item hoặc đổi loại mua.
- Thay một custom field quyết định risk route.

Danh sách là yêu cầu phân tích policy, không phải tuyên bố tất cả fields trên đều restart chuẩn trong mọi scenario. Cần đối chiếu supported restart fields và extensibility của đúng business object/release. Một custom condition ở start không tự trở thành restart trigger.

### 13.2. Restart logic phải được ghi bằng bảng

| Thay đổi giả lập | Old amount | New amount | Kết quả nghiệp vụ yêu cầu |
|---|---:|---:|---|
| Tăng quantity | 48.000.000 | 80.000.000 | Route mới phải có QL-NC và TC-DUYET |
| Tăng net price | 180.000.000 | 230.000.000 | Route mới phải có đủ ba chức năng |
| Sửa ghi chú không ảnh hưởng policy | 80.000.000 | 80.000.000 | Không cần approval mới nếu policy và scenario cho phép |
| Đổi supplier quan trọng theo policy | 80.000.000 | 80.000.000 | Phải có review/reapproval được design xác định |
| Giảm amount | 230.000.000 | 180.000.000 | Quyết định reset/giữ do policy và supported behavior, không đoán |
| Đổi custom risk field | Không đổi | Không đổi | Reassessment theo design và extension được kiểm |

Cột cuối là expected business behavior. Phần cấu hình phải chỉ rõ đạt bằng native restart settings, supported custom logic, edit restriction hoặc một cơ chế được phê duyệt khác.

Nếu standard không restart khi đổi field mà policy bắt buộc, không được ghi “đã kiểm soát” chỉ vì field nằm trong start condition. Cần bổ sung giải pháp thật và test.

### 13.3. Cấu hình chuẩn và custom logic có thể tương tác

Một số scenarios có configuration activity để quản lý restart và BAdI/custom logic để thay behavior. Phải kiểm custom implementation đang active; đọc bảng chuẩn mà bỏ logic mở rộng có thể kết luận sai.

Không tắt restart để giảm số approval tasks khi chưa đánh giá critical changes. Không bật mọi field restart nếu business muốn cho phép những sửa nhỏ mà không tạo lại toàn route; cần cân bằng theo chính sách thực tế.

Test ít nhất hai thời điểm:
1. Sửa khi workflow đang chạy.
2. Sửa sau khi đã approved hoặc rejected, theo khả năng edit của scenario.

Hai thời điểm có thể có behavior khác nhau. Giữ old/new document values, instance IDs và results.

### 13.4. Pending task của phiên bản cũ

Nếu change khởi động instance mới, các tasks cũ cần được xử lý đúng theo engine. Negative test phải kiểm một approver còn mở tab task cũ không thể dùng quyết định đó làm release phiên bản mới ngoài design.

Không tự chấp nhận một email “đã duyệt” cho phiên bản cũ làm bằng chứng mới. Audit cần content version hoặc change reference đủ để biết họ đã xem gì.

### 13.5. Workflow definition mới và chứng từ đang chạy

Đổi definition không tự bảo đảm mọi running instance dùng rule mới. Active workflow content có thể có giới hạn chỉnh sửa; thường cần copy/new version và activation theo công cụ.

Ghi rõ:
- Definition/version được dùng bởi instance cũ.
- Definition mới có hiệu lực cho trường hợp nào.
- Documents pending được giữ hay phải migrate/restart theo change plan.
- Những approvals cũ có còn hợp lệ không.
- Ai được phép điều phối và bằng chứng sau chuyển đổi.

Không cancel hàng loạt pending instances chỉ để “lấy cấu hình mới” khi chưa có kế hoạch xử lý business statuses.

## 14. Deadlines, notification và escalation

### 14.1. Deadline là thời hạn xử lý, không phải chữ ký

PUR-AP giả lập đặt QL-NC xử lý trong một ngày làm việc, TC-DUYET trong hai ngày làm việc. Cần định nghĩa lịch và múi giờ, và xác nhận scenario hỗ trợ cách tính deadline nào.

Một timestamp cộng 24 giờ không tự bằng “một ngày làm việc”. Nếu công cụ chỉ hỗ trợ duration khác policy, cần thống nhất giải pháp hoặc cách đo, không ghi trong tài liệu là đã đạt.

Khi quá hạn, policy của bài yêu cầu reminder hoặc escalation tới người có authority, không automatic approve. Deadline action phải được cấu hình đúng và có test. Nếu chỉ báo cáo overdue thủ công, ghi rõ đó là control vận hành thay vì tính năng escalation tự động.

### 14.2. Notification không phải workflow state

Email hoặc Fiori notification giúp biết có task, nhưng không phải source quyết định. Người dùng không nhận email có thể vẫn có task trong My Inbox. Email đến thành công không chứng minh task update thành công.

Bảng theo dõi nên tách:
- Work item được tạo và agent được xác định.
- Notification được gửi.
- User thấy task.
- User thực hiện action.
- Business document update.
- Workflow và document đạt final state.

Không duyệt bằng cách trả lời một email thông thường nếu quy trình chưa có cơ chế được hỗ trợ cho email approval và xác thực/audit tương ứng. Bài này không thiết kế email approval ngoài hệ thống.

### 14.3. Escalation thay người hay thêm người?

Cần chốt action là reminder cho agent cũ, forward cho agent thay, thêm cấp xử lý hay báo workflow administrator. Không dùng từ “escalate” mà không chỉ rõ quyền quyết định chuyển thế nào.

Người nhận escalation cần authority theo amount và organization. Không gửi mọi PO overdue tới một administrator rồi để họ approve bằng quyền kỹ thuật.

Nếu task đã được xử lý ngay trước escalation, phải kiểm hệ thống không tạo một decision trùng hoặc một task còn có thể tác động lại. Ghi runtime references để phân biệt reminder và approval task.

## 15. Xử lý lỗi workflow mà không thay quyết định nghiệp vụ

### 15.1. Phân tầng lỗi

| Hiện tượng | Lớp cần kiểm |
|---|---|
| Không definition nào được chọn | Activation, validity, start conditions, order và event |
| Definition đúng nhưng không có step applicable | Step conditions và amount/source semantics |
| Step lỗi no agent | Responsibility data, exclusion, custom agent logic |
| Agent đúng nhưng không thấy task | Work item state, UI/filter/roles và identity |
| Task mở nhưng không được action | Authorization, task configuration và business restrictions |
| Action xong nhưng document vẫn chưa released | Business update errors, locks, remaining steps |
| Email không tới | Notification channel/template/delivery, tách khỏi workflow |
| App không có chức năng mong muốn | Feature support, scenario/version và deployment |

Không chữa mọi lỗi bằng cách restart. Restart có thể reevaluate definitions và thay route; resume có thể giữ instance hiện tại. Cần chọn hành động đúng.

### 15.2. No agent

PO 80.000.000 đã qua QL-NC nhưng TC-DUYET không resolve được vì team responsibility thiếu company C-EX. Expected của PUR-AP là document chưa được release và có exception theo design.

Các bước:
1. Ghi document, instance, step và actual error.
2. Kiểm source responsibility, organization, validity, user mapping và exclusion.
3. Sửa đúng dependency được phê duyệt.
4. Kiểm agent resolution.
5. Resume/reprocess theo chức năng được hỗ trợ.
6. Đọc lại task và business status.
7. Chỉ tiếp tục khi TC-DUYET có decision hợp lệ.

Không đặt step optional, không giảm amount và không chuyển document sang type khác để bỏ cấp tài chính.

### 15.3. Resume khác restart

Trong mô tả administration cho PR flexible workflow, SAP phân biệt resume giữ instance và tiếp tục từ nơi lỗi, còn restart tạo instance mới, hủy instance cũ và đánh giá lại start conditions. Cancel workflow không tự nhất thiết thay business object status. [SAP – Configure Flexible Workflow for Purchase Requisitions, Administration](https://help.sap.com/docs/PRODUCT_ID/af9ef57f504840d2b81be8667206d485/91ab576eaf58475f8934d2dcef16edb3.html)

Chỉ dẫn cần được kiểm theo scenario đang dùng. Một administrator phải biết action tác động tới approvals cũ ra sao và document có còn In Approval không.

Nếu lỗi là data inconsistency cần creator sửa/resubmit, không chỉ retry agent rule. Nếu lỗi là lock tạm thời, cần đọc retry/log trước khi tạo một instance khác.

### 15.4. Không cưỡng chế business status bằng sửa bảng

Không cập nhật trực tiếp workflow tables hoặc release fields để làm chứng từ approved. Điều đó phá audit và có thể để tasks cũ vẫn active.

Dùng chức năng administration và correction được hỗ trợ; giữ actor, lý do, approval cho thao tác vận hành khi quy trình yêu cầu, old/new status và documents liên quan.

Một quyền “administrator” phục vụ sửa lỗi kỹ thuật không thay financial authority. Quyết định mua vẫn phải do người có trách nhiệm thực hiện.

### 15.5. Hàng đợi ngoại lệ phải có owner

Mỗi exception cần severity theo tác động business, thời điểm phát hiện, người xử lý, next action và trạng thái. Không chỉ gửi notification rồi để document treo vô thời hạn.

Ví dụ entry:

~~~text
Business document: PO-EX-02
Scope: C-EX / P-EX / D-EX / VND
Amount snapshot: 80.000.000
Definition/version: giá trị runtime thật
Instance/step: giá trị runtime thật
Issue: TC-DUYET không resolve được
Current business status: đọc từ chứng từ
Policy impact: chưa đủ hai chức năng, chưa được phát hành theo design
Correction: responsibility C-EX được sửa theo reference
Recovery action: chức năng supported đã thực hiện
Readback: agent, task, decision và final document status
~~~

Các dòng “giá trị thật” là hướng dẫn điền evidence, không phải dữ liệu để gửi nguyên vào API.

## 16. Quy trình triển khai flexible workflow theo từng lớp

### Bước 1 — Xác nhận capability

Chọn business object và cấp release đúng. Kiểm app, scenario mới/cũ, supported conditions, restart, custom logic, substitute, rework và administration của đúng release.

Nếu scenario không hỗ trợ một yêu cầu, đánh giá supported extension hoặc redesign. Không bắt đầu bằng custom code khi chuẩn đã đáp ứng, và không hứa chuẩn làm được điều chưa được xác minh.

### Bước 2 — Chốt bảng policy và test trước cấu hình

Viết amount basis, operators, organizational scopes, routes, mandatory decisions, self-approval definition, changes và exception behavior. Lập expected outcomes cho ngưỡng và unmatched cases.

Policy owner phải hiểu hậu quả khi một condition không match. Một thuật ngữ “finance approval” chưa đủ nếu không có agent source và authority.

### Bước 3 — Activation/configuration theo business object

Kích hoạt scenario cho document type hoặc phạm vi cần thiết bằng configuration activity được hỗ trợ. Với PR, kiểm overall/item settings. Với invoice, chọn đúng blocked hay parked-as-complete. Với SES, kiểm lean-services scenario thay vì PO workflow.

Không chỉ tạo definition trong Manage Workflows rồi quên activation dependency. Không bật cùng một document type vào một mô hình mới mà chưa đánh giá quy trình cũ và dữ liệu đang chạy.

### Bước 4 — Chuẩn bị approver và authorization

Duy trì identities, manager relations, accounting responsibility hoặc teams theo rule. Gán quyền tối thiểu cần cho app/task và scope business. Kiểm exclusion/substitution và no-agent behavior.

Một user xuất hiện trong people picker chưa đủ chứng minh có authority và quyền execute. Cần runtime test bằng chính actor.

### Bước 5 — Tạo definitions và thứ tự

Tạo draft/copy, đặt name/description có ý nghĩa, validity, start conditions, steps, step conditions, recipients, one/all behavior nếu áp dụng và exception handling.

Xác định default/fallback theo hướng dẫn business object. Đọc lại order sau activation. Nếu workflow thứ tự cao chứa broad condition, nó có thể chặn những definitions phía dưới.

### Bước 6 — Cấu hình restart và notifications

Giữ policy thay đổi tách khỏi routing ban đầu. Kiểm custom logic overrides. Cấu hình notifications/deadlines/escalation chỉ trong capability được hỗ trợ, không lấy email làm business approval state.

### Bước 7 — Chạy test end-to-end

Tạo đúng document type bằng app/interface nằm trong scope. Lưu actual definition/instance, routes, actors, decisions và document status. Thử negative paths và edits, không chỉ happy path.

Chứng minh action business cần chặn đã bị chặn khi chưa đủ phê duyệt và thành công sau đủ phê duyệt, theo đúng design. Không chỉ chụp task trong inbox.

### Bước 8 — Triển khai và readback

Dùng transport/deployment/content lifecycle được nền tảng hỗ trợ. Nếu production content không được sửa trực tiếp theo giải pháp, làm change ở hệ thống cấu hình rồi chuyển đúng cơ chế.

Sau triển khai, đọc lại active content, order, validity, responsible data và một case được phép. Giữ reference cho runtime thực tế. Không tuyên bố production sẵn sàng chỉ vì test tenant hoạt động.

### Bước 9 — Bàn giao vận hành

Ghi owners của policy, configuration, responsibility master, workflow monitoring và authorization. Nêu xử lý người nghỉ việc, missing agent, overdue, edits và pending instances khi thay cấu hình.

## 17. Quy trình review classic release hiện có

### 17.1. Đọc thực tế trên chứng từ

Lấy một document mẫu ở từng ngưỡng và ghi release group/strategy, current releases, indicators và follow-on status. Không chỉ đọc customizing mà không biết runtime chọn strategy nào.

Với PR, xác nhận item/overall release và document-type settings. Với external purchasing documents, xác định đúng category/type.

### 17.2. Truy condition runtime

So communication data với characteristic values, data types, amount/currency và scope. Nếu strategy không được xác định, kiểm missing values, classification, intervals và active configuration.

Không sửa threshold trước khi biết runtime amount đang là gì. Một amount đúng 80.000.000 ở UI có thể chưa là cùng field hoặc currency mà strategy đang dùng.

### 17.3. Kiểm release codes và prerequisites

Mô phỏng đúng thứ tự. TC không được thực hiện trước QL nếu policy yêu cầu QL trước, trừ khi release design cố ý cho phép khác và đã được chốt.

Test actor có code nhưng sai organization hoặc scope. Kiểm role của người thay. Ghi cả business release result và authorization denial.

### 17.4. Kiểm initial/final indicators

Trước duyệt đủ, thử hành vi cần bị chặn. Sau duyệt đủ, thử lại. Với PR, cần biết trạng thái có cho convert sang RFQ/PO hay không; với PO, kiểm hành vi output và các controls trong scope của design.

Không dùng một release indicator có label “blocked” làm bằng chứng mọi follow-on actions đều bị chặn. Behavior mới là kết quả cần kiểm.

### 17.5. Kiểm changeability và thay strategy

Test tăng/giảm amount, đổi field quyết định strategy và cases đúng biên tolerance. Đọc release reset và strategy selection thực tế, không chỉ chụp change documents.

Nếu chuyển từ classic sang flexible, đây là một migration/change có scope riêng. Không xóa strategy hiện hữu rồi bật scenario trước khi xử lý running documents, integrations và business controls.

## 18. Tích hợp, đồng thời và dữ liệu gửi lại

### 18.1. ERP hay hệ thống ngoài giữ quyết định?

Nếu Ariba, portal, middleware hoặc một hệ thống khác tham gia, xác định rõ:
- Bên nào tạo business approval decision.
- Bên nào sở hữu final release state.
- ERP có workflow bổ sung hay chỉ nhận approved document.
- Technical communication user có quyền gì.
- Status và decision references được mapping thế nào.
- Failure/retry được xử lý ở đâu.

Không coi một HTTP success hay middleware ACK là ERP đã released. Cần document readback và approval history tương ứng.

### 18.2. Không phê duyệt cho phiên bản không xác định

Một external decision phải gắn document ID/item nếu cần, version/change reference, amount/currency và actor/time. Nếu ERP nội dung đã đổi sau khi gửi, phải có rule kiểm stale decision.

Không chỉ đối chiếu PO number và một flag Approved. Một approval 48.000.000 không đủ cho document 80.000.000 sau change.

### 18.3. Đồng thời giữa sửa và quyết định

Test một approver mở task trong lúc creator thay critical field theo chức năng cho phép. Expected là hệ thống giữ version/state đúng, restart/re-evaluate khi cần và không để approval cũ vượt route mới.

Không yêu cầu mọi solution khóa toàn bộ editing; chỉ cần hành vi được design và tested đáp ứng policy. Nếu solution cho sửa một số fields, restart configuration càng cần được giải thích.

### 18.4. Replay quyết định và event

Cùng business decision được gửi lại không được tạo phê duyệt hoặc follow-on effect thứ hai ngoài logic được hỗ trợ. Giữ event/decision reference và xử lý duplicate theo contract interface.

Workflow instance mới có thể hợp lệ khi restart; nó không tự là duplicate. Phải phân biệt reprocessing kỹ thuật với một business reapproval do nội dung thay đổi.

Trong test, kiểm cả document status và các follow-on effects được scenario có thể tạo, như SES GR theo flow của lean services. Không chỉ đếm inbox tasks.

## 19. Ma trận kiểm thử phê duyệt

### 19.1. Test data phải làm lộ khác biệt giữa các tuyến

Không chỉ tạo ba PO có amount ở giữa các khoảng. Boundary và overlap tests mới giúp phát hiện dấu ≥/>, workflow order và missing coverage.

| Case | Dữ liệu | Expected theo PUR-AP |
|---|---|---|
| T01 | 49.999.999 | QL-NC |
| T02 | 50.000.000 | QL-NC |
| T03 | 50.000.001 | QL-NC → TC-DUYET |
| T04 | 200.000.000 | QL-NC → TC-DUYET |
| T05 | 200.000.001 | QL-NC → TC-DUYET → GD-DUYET |
| T06 | 250.000.000 match nhiều definitions | Chỉ definition đúng ưu tiên được chọn và có đủ ba cấp |
| T07 | Không custom workflow match | Kết quả exception/fallback đúng design, không release ngoài policy |
| T08 | Workflow match nhưng không step applicable | Không vô tình bỏ toàn bộ mandatory approvals |
| T09 | Currency khác VND | Rule/validation riêng được thực hiện; không đưa vào tuyến low-value theo suy đoán |
| T10 | A ≤ 0 | Xử lý giá trị không hợp lệ theo design của test |

Mỗi case phải ghi document type, company/purchasing scope và amount basis. Chỉ giá trị amount giống nhau chưa tạo cùng một điều kiện.

### 19.2. Test người duyệt và quyền

| Case | Điều kiện | Expected |
|---|---|---|
| T11 | QL-NC và TC-DUYET là agents hợp lệ | Đúng actor, đúng thứ tự và business result |
| T12 | User chỉ có quyền xem | Không quyết định thay approver |
| T13 | User cùng chức năng nhưng sai company | Không duyệt ngoài scope policy |
| T14 | U-LAP trùng recipient | Self-approval control xử lý đúng design |
| T15 | Exclusion làm không còn agent | Không skip mandatory step ngoài policy |
| T16 | TC responsibility thiếu | Exception, giữ chưa release theo design |
| T17 | Substitute hợp lệ | Có thể thực hiện đúng scope và audit actor/source |
| T18 | Substitute hết hiệu lực | Không có đường lách quyền |
| T19 | Step cần tất cả recipients | Không hoàn thành chỉ từ một decision nếu configuration chọn all |
| T20 | Một trong nhóm là đủ | Một decision hợp lệ cho function đó, không tự thay các functions khác |

Không dùng account cấu hình workflow để chạy mọi vai trò. Test bằng identities thật của test environment và các roles được gán.

### 19.3. Test trạng thái và sửa chứng từ

| Case | Thao tác | Expected |
|---|---|---|
| T21 | QL reject | Document không được release theo PUR-AP |
| T22 | Request rework trong scenario hỗ trợ | Creator nhận đúng object; resubmit có instance/step behavior rõ |
| T23 | Approved 48.000.000 → 80.000.000 | Tuyến mới có TC-DUYET và approvals hợp lệ cho nội dung mới |
| T24 | 180.000.000 → 230.000.000 | Tuyến mới có GD-DUYET |
| T25 | Sửa note không critical | Behavior đúng policy, không restart chỉ vì mong muốn tùy ý |
| T26 | Đổi field critical không làm amount đổi | Control reapproval/edit restriction đáp ứng design |
| T27 | Approver mở task cũ sau restart | Không dùng stale decision để release phiên bản mới ngoài design |
| T28 | Admin cancel instance | Business status được đọc lại, không coi cancel là approve |
| T29 | Deadline hết | Reminder/escalation đúng scope, không auto-approve theo policy |
| T30 | Replay external decision | Không lặp business effect |

Expected route phải được chứng minh bằng actual instance và step results. Planned approval preview hữu ích để phát hiện cấu hình, nhưng không thay workflow đã chạy và document đã update.

### 19.4. Test hành động business bị kiểm soát

Với PUR-AP, trước đủ phê duyệt, kiểm hành động phát hành/output và các follow-on restrictions mà design đã xác định. Sau đủ phê duyệt, kiểm hành động được phép thành công.

Đối với PR, kiểm item chưa duyệt không được convert theo policy và settings. Đối với invoice, kiểm trạng thái posting/payment block đúng scenario. Đối với SES, đọc GR và downstream eligibility theo actual approval flow.

Không tuyên bố “workflow bảo vệ procure-to-pay” từ một test chỉ duyệt PO. Mỗi control có phạm vi.

### 19.5. Chọn mức kiểm phù hợp change

Nếu chỉ đổi mapping người duyệt của company C-EX, test agent resolution và authorization cùng vài documents tiêu biểu của scope đó. Nếu đổi thresholds hoặc workflow order, mở rộng kiểm boundary, overlap, fallback và critical changes.

Nếu thay scenario hoặc classic-to-flexible, scope lớn hơn: apps, integrations, running documents, outputs, statuses và administration đều cần kế hoạch.

Không chạy hàng trăm approvals cùng giá trị chỉ để có nhiều dòng PASS. Test cần chứng minh đúng rủi ro và behavior của change.

## 20. Chẩn đoán sai lệch theo triệu chứng

### 20.1. PO 250.000.000 chỉ tới QL-NC

Kiểm workflow selected ở runtime và order của definitions. Broad A > 0 đứng trước high-value route có thể đã match đầu tiên.

Nếu selected definition đúng nhưng thiếu TC/GD, kiểm step conditions và mandatory/applicability. Không tự thêm TC bằng forwarding rồi báo cấu hình đã sửa; cần sửa root cause và chạy case mới/readback theo scope.

### 20.2. Chứng từ approved ngay khi submit

Có thể do automatic-release definition, không custom match, definition ngoài validity, document type chưa dùng scenario như dự kiến hoặc không step nào applicable. Agent absence là một khả năng khác tùy scenario, nhất là optional steps.

Tra instance/approval details và actual status. Đừng kết luận user đã tự duyệt nếu không có decision evidence. Cũng đừng đổi amount để cố ép match mà chưa biết condition nào sai.

### 20.3. Work item error sau cấp đầu

Kiểm bước hiện tại, agent rule, exclusions, responsibility validity và technical user mapping. Nếu no agent ở TC, sửa source responsibility rồi recovery đúng supported action.

Không xóa cấp TC hoặc để optional chỉ để bước chạy tiếp. Business expected vẫn cần decision TC cho PO 80.000.000.

### 20.4. Approver thấy task nhưng không mở PO

Kiểm task UI, business object service, identity/roles, document authorization và lock/error thực tế. Không cấp full buyer rights nếu vấn đề chỉ là missing display scope.

Approver cần thông tin đủ để quyết định, nhưng không mặc nhiên cần sửa mọi điều khoản hoặc supplier master.

### 20.5. Email không có nhưng task tồn tại

Kiểm notification template, recipient address và delivery separately. Đây có thể là notification failure, không phải workflow routing failure.

Giữ task và document state. Không submit document lại chỉ để gửi email mới vì có thể tạo một workflow instance khác ngoài ý định.

### 20.6. Sửa amount mà không restart

Kiểm old/new values, document status lúc sửa, restart-relevant field, configured restart conditions và custom logic. Start condition A > 50.000.000 không tự chứng minh amount change đã được dùng làm restart trigger.

Nếu policy yêu cầu reapproval mà control thiếu, ghi exception cụ thể và xử lý configuration/extension/edit restriction đúng scope. Không giữ approval cũ cho higher amount chỉ vì document vẫn có nhãn approved.

### 20.7. PR 70.000.000 không có TC-DUYET

Kiểm level. Nếu hai items 40.000.000 và 30.000.000 đang dùng item-level policy, mỗi item có thể chỉ cần QL-NC trong test branch. Nếu yêu cầu là overall total 70.000.000, scenario/activation hoặc policy mapping có thể sai.

Một kết luận cần nói rõ mô hình. Không cộng work items của hai item để giả lập một overall approval.

### 20.8. Workflow completed nhưng PO chưa released

Kiểm work item có thực sự approved hay bị canceled/skipped, có steps còn lại không, business update errors và app status refresh. Technical process completion không tự là final business approval.

Nếu instance bị admin cancel và business object vẫn In Approval, dùng recovery path của solution. Không sửa release fields trực tiếp.

### 20.9. Invoice approved nhưng payment chưa có

Xác định approved scenario là parked-as-complete hay blocked invoice, accounting status, payment block và payment run. Một invoice task không thay payment authorization và bank execution.

Không tạo lại invoice vì chưa thấy tiền ra. Điều đó có thể sinh duplicate liability.

### 20.10. SES approved tạo GR ngoài dự kiến

Kiểm đây có phải lean-services flow có automatic follow-on effect không, invoice/follow-on documents đã có chưa và approval content/version. Không reverse task đơn lẻ mà không xem document flow.

Nếu cần withdraw/revoke, dùng chức năng được hỗ trợ với conditions đúng. Approval có liên hệ financial/logistics effects cần được sửa theo nguồn.

### 20.11. Policy đúng nhưng definition active sai version

Kiểm transport/deployment reference, active validity, order và runtime definition ID. Một file thiết kế được ký chưa chứng minh production đã dùng content đó.

Không sửa trực tiếp production khi solution yêu cầu chuyển content theo lifecycle. Lập change cụ thể và kiểm running instances theo kế hoạch.

## 21. Hồ sơ bàn giao đủ để review

### 21.1. Hồ sơ thiết kế

- Deployment, release, business objects và document types.
- Classic/flexible/scenario lựa chọn và lý do.
- PR item/overall level khi có.
- Amount basis, currency, thresholds, operators và validity.
- Workflows/strategies theo order và scope.
- Steps/release codes, prerequisites, mandatory decisions.
- Approver source, responsibility mapping và ownership.
- Self-approval, multi-recipient và substitution policy.
- Restart matrix cho edits.
- Reject, rework, deadline, escalation và unmatched behavior.
- Restrictions đối với output/follow-on processing.
- Extensions và limits của standard capability.

### 21.2. Hồ sơ cấu hình và runtime

| Nhóm | Nội dung cần giữ |
|---|---|
| Activation | Document type/scenario và cấp approval |
| Definition | ID/version, validity, active state và order |
| Conditions | Source fields, operators và actual values mẫu |
| Agents | Rule, source responsibility, resolved users |
| Authorization | App/task/business scope và negative results |
| Decisions | Actor, time, outcome, comments và document version |
| Recovery | Error, correction, admin action và readback |
| Deployment | Change/transport/content references |
| End-to-end | Document status và behavior trước/sau approval |
| Limits | Các document types/channels chưa test |

Chụp task không có document ID hoặc version không đủ để biết decision dành cho nội dung nào. Một approval comment cũng không thay final document release state.

### 21.3. Mẫu kết luận theo đúng mức bằng chứng

Sau khi có actual results, có thể viết:

> Đã xác minh PO loại D-EX trong C-EX/P-EX/VND dùng policy PUR-AP. Các ngưỡng 50.000.000 và 200.000.000 được xử lý đúng, bao gồm giá trị đúng biên. Workflow selected theo thứ tự và có đủ cấp cho high-value PO. TC-DUYET là bước bắt buộc khi A > 50.000.000; no-agent case giữ exception và chưa release theo design. U-LAP không tự duyệt, critical amount change được reassess và stale tasks không release nội dung mới ngoài policy. Document status cùng output behavior trước/sau được đọc lại theo references đính kèm.

Đây là mẫu expected conclusion của bài học. Nó không phải thông báo rằng một hệ thống SAP thực tế đã được cấu hình hoặc test trong lúc đọc tài liệu.

Nếu mới có design, ghi “đã hoàn tất thiết kế”. Nếu chỉ có workflow preview, ghi “đã mô phỏng tuyến”. Nếu đã chạy approvals nhưng chưa kiểm output, ghi giới hạn đó. Không dùng cùng một chữ “done” cho tất cả mức.

### 21.4. Ownership sau triển khai

| Chủ thể | Trách nhiệm điển hình |
|---|---|
| Policy owner | Hạn mức, authority, điều kiện bắt buộc và ngoại lệ |
| Purchasing process owner | Document behavior, output và follow-on flow |
| Configuration owner | Activation, definitions/strategies, conditions, restart |
| Responsibility data owner | Manager/accounting/team mappings và validity |
| Security owner | Roles, scope và segregation theo yêu cầu |
| Workflow operations | Errors, overdue, recovery và monitoring |
| Integration owner | External decisions/events, version mapping và retries |

Đây là gợi ý phân công, không quy định một người thật bắt buộc mang đúng chức danh. Cần người chịu trách nhiệm rõ cho từng dependency để workflow không hỏng khi nhân sự hoặc tổ chức đổi.

## 22. Bài tập thực hành

Tự giải trước khi đọc mục 23. Dùng policy PUR-AP của bài, VND, net amounts đã định nghĩa, không thuế và không FX. Các cases độc lập.

### Bài 1 — Chọn nền tảng và business object

Một đội dự án nói: “Chỉ cần tạo release strategy bằng class type 032 cho mọi PR/PO/SES trên Public Edition; người duyệt dùng My Inbox nên đó là flexible workflow.”

Chỉ ra các nhầm lẫn và liệt kê context phải xác nhận trước khi cấu hình.

### Bài 2 — PR item và overall

PR-EX có item 10 trị giá 40.000.000 và item 20 trị giá 30.000.000. Dùng bảng threshold của bài cho từng test branch.

Nêu expected route của item-level branch và overall branch. Nếu business muốn financial approval trên tổng 70.000.000, hai item approvals QL-NC riêng có tự đáp ứng không?

### Bài 3 — First-match

Ba active definitions có order:
1. A > 0, chỉ QL-NC.
2. A > 50.000.000, QL-NC → TC-DUYET.
3. A > 200.000.000, đủ ba cấp.

PO 250.000.000 có expected runtime route nào theo first-match? Vì sao cấu hình sai policy? Đưa ra hai cách thiết kế để khắc phục.

### Bài 4 — Boundary và amount basis

Nêu routes cho 50.000.000, 50.000.001, 200.000.000 và 200.000.001. Nếu policy viết gross value nhưng workflow đang dùng total net value, có thể báo đã đúng chỉ vì bốn case này test không thuế đều pass không?

### Bài 5 — No agent và optional

PO 80.000.000 đã QL approved, TC không có agent. Người cấu hình muốn đặt TC optional hoặc xóa cấp TC để không treo task.

Đánh giá cách làm. Nêu evidence và recovery đúng. Nếu user lập trùng TC, exclusion làm không còn agent thì phải coi là self-approval passed và auto-release không?

### Bài 6 — Restart

PO đã approved ở 48.000.000 được sửa lên 80.000.000. Workflow cũ chỉ có QL-NC. Một start condition cho >50.000.000 đã tồn tại nhưng amount edit không trigger restart.

Có đạt policy không? Cần kiểm/sửa lớp nào? Người duyệt mở tab task cũ có được dùng decision cũ để release nội dung mới không?

### Bài 7 — Phân quyền và nhiều recipients

Một step chứa QL-NC và TC-DUYET, chọn one recipient. Một người QL approve, PO 80.000.000 released.

Có đáp ứng hai chức năng theo policy không? Nếu một user có My Inbox tile nhưng không mở được chứng từ, có nên cấp full purchasing role ngay không?

### Bài 8 — Các loại trạng thái

Giải thích khác nhau giữa:
- PO approved và invoice/payment.
- SES approval của lean services và PO approval.
- Workflow canceled và business document canceled.
- Workflow preview và actual approval.
- Reviewer notification và approval decision.

### Bài 9 — Default và fallback

Custom workflow cho D-EX ngoài validity. Automatic Release default vẫn active. PO trong scope không đi tuyến manual mong muốn.

Có nên xóa default workflow cho mọi business object để sửa nhanh không? Thiết kế và test nào cần có để PUR-AP không vô tình release chứng từ thiếu approval?

### Bài 10 — Deployment và evidence

Test tenant có high-value route đúng, nhưng production runtime vẫn chỉ tới QL. Liệt kê điều cần kiểm. Một screenshot definition mới trong test có đủ báo production-ready không? Evidence tối thiểu sau triển khai là gì?

## 23. Đáp án và cách tự đối chiếu

### Bài 1

Classic classification release và flexible workflow là hai mechanisms khác nhau. Class type 032 thuộc thiết kế classification release trong phạm vi hỗ trợ, không phải một cách cấu hình chung cho mọi cloud document. My Inbox là UI xử lý tasks, không tự chứng minh cơ chế backend.

Cần xác nhận deployment/release, business object, local/central scenario, document type, PR item/overall level, supported workflow/approval capabilities, activation, apps, extensions và integration. SES lean services có scenario riêng, không lấy PO strategy áp thay.

### Bài 2

Item-level branch:
- Item 10: 40.000.000 → QL-NC của scope item.
- Item 20: 30.000.000 → QL-NC của scope item.

Overall branch:
- Tổng 70.000.000 → QL-NC → TC-DUYET theo giả định dùng threshold của bài.

Hai item approvals riêng không tự là financial approval cho tổng nếu policy yêu cầu overall decision. Phải chọn scenario/thiết kế phù hợp, không cộng số tasks để thay một business control.

### Bài 3

PO 250.000.000 match definition đầu tiên A > 0 nên chỉ vào QL-NC theo thiết kế first-match đã nêu. Definition 2 và 3 không tự nối tiếp.

Hai cách sửa logic:
1. Dùng các intervals không overlap và mỗi definition có route đầy đủ.
2. Dùng workflow chung có mandatory QL, thêm TC khi A > 50.000.000 và GD khi A > 200.000.000, nếu scenario hỗ trợ.

Có thể sắp xếp specific/high-value trước trong một thiết kế overlap được kiểm soát. Dù cách nào, cần test boundaries, overlap và fallback sau activation.

### Bài 4

| Amount | Route |
|---|---|
| 50.000.000 | QL-NC |
| 50.000.001 | QL-NC → TC-DUYET |
| 200.000.000 | QL-NC → TC-DUYET |
| 200.000.001 | QL-NC → TC-DUYET → GD-DUYET |

Không thể kết luận gross policy đã được hiện thực bằng net field chỉ vì các cases không thuế cùng số. Phải định nghĩa source amount đúng và có case phân biệt gross/net hoặc các thành phần policy thực sự dùng.

Cũng cần currency và conversion rules nếu triển khai có ngoại tệ; bài không tự đặt tỷ giá.

### Bài 5

TC là function bắt buộc khi A > 50.000.000. Đặt optional hoặc xóa cấp để tránh lỗi sẽ làm sai policy. Cần log step/instance, resolved recipients, responsibility records, validity, user mapping, exclusions và status document.

Sửa đúng source responsibility, kiểm agent, dùng resume/reprocess supported và đọc lại task/decision/business result. Exclusion làm mất agent không phải một approval; no-agent phải được xử lý theo exception design, không tự release thiếu TC.

Không giảm amount hoặc đổi document type để lách route.

### Bài 6

Chưa đạt. Phiên bản 80.000.000 cần TC-DUYET. Start condition chỉ giúp lựa definition khi trigger xảy ra; nó không tự làm edit trở thành restart-relevant.

Kiểm actual restart configuration, status khi sửa, custom logic và supported fields. Nếu field/behavior chuẩn không đáp ứng, cần supported extension hoặc edit/control design phù hợp. Test route mới, version linkage và stale task behavior.

Decision cũ không được làm release nội dung mới ngoài design. Giữ old/new amounts, instances và audit để chứng minh.

### Bài 7

Không đáp ứng. One-of QL/TC chỉ cần một decision trong step đó, không tự bảo đảm cả hai functions. Policy yêu cầu QL rồi TC cho 80.000.000; cần các decisions tương ứng theo cấu hình phù hợp.

My Inbox tile không đủ để xác định lỗi quyền. Kiểm task state, UI/service, document display/action scope, actual denial và identity. Cấp đủ quyền cần thiết theo scope, không cấp full purchasing chỉ vì task chưa mở.

### Bài 8

- PO approval chấp nhận cam kết mua trong scope; không chứng minh invoice approved hoặc payment đã ra.
- SES approval xác nhận dịch vụ thực hiện; trong lean-services flow có thể dẫn tới GR/downstream eligibility, khác PO approval trước mua.
- Cancel instance không tự bằng cancel business object; phải đọc document status.
- Preview cho biết planned route theo dữ liệu mô phỏng; actual instance và decisions mới là evidence thực thi.
- Reviewer có thể chỉ theo dõi; notification không thay approval action.

Mỗi cặp phải có business status và references riêng, không dùng task biến mất làm kết luận chung.

### Bài 9

Không xóa default tùy tiện cho mọi scenario. Có business objects có hướng dẫn giữ delivered/default active và hành vi lỗi/fallback riêng.

Cần sửa validity/activation của custom content theo policy, kiểm order, start/step conditions, coverage và validation cho unmatched/invalid cases. Nếu cần manual exception route, nó phải được supported scenario thật sự chọn và có mandatory agent.

Test không definition match, definition match nhưng không step, no agent, out-of-validity, wrong type/currency và hành động business bị kiểm soát. Đảm bảo mọi PO trong scope có decision hợp lệ thay vì chỉ trông chờ default behavior.

### Bài 10

Kiểm production deployment/reference, active definition/version, order, validity, activation theo type, restart/custom logic, responsibility data và current instance. Một running document có thể vẫn gắn version cũ; phải theo change plan.

Screenshot ở test chưa chứng minh production-ready. Sau triển khai cần readback active content, runtime selected workflow/strategy, route, resolved agents, decisions, permissions và final business status/output behavior của các cases được phép. Ghi những phần chưa test và xử lý pending instances rõ.

## 24. Những câu hỏi trước khi xác nhận cấu hình

Trước khi ký bàn giao, người review cần trả lời:

- Cơ chế được chọn có đúng deployment, release, business object và document type không?
- PR duyệt từng item hay toàn chứng từ, và policy có cùng scope không?
- Amount basis, currency và ngưỡng có định nghĩa rõ không?
- First-match/order và step conditions có cho đúng route ở các biên không?
- Unmatched, no-step và no-agent cases có kết quả phù hợp policy không?
- Người duyệt có đúng authority, responsibility data và authorization không?
- Self-approval, substitution và forwarding đã được kiểm theo actor thật chưa?
- Critical changes có được reassess và approvals có gắn đúng version không?
- Test run/preview, actual decision và business release đã được phân biệt chưa?
- Monitoring, recovery và content lifecycle đã có owner và evidence chưa?

Một workflow phù hợp không được chứng minh chỉ bằng việc tasks chạy hết. Bằng chứng cần nối chính sách tới conditions, agents, decisions và hành vi của đúng phiên bản chứng từ trên nền tảng thực tế.
