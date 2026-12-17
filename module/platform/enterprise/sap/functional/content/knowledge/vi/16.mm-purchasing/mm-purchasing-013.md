# Chọn flexible workflow hay giải pháp mở rộng khi yêu cầu duyệt vượt phạm vi chuẩn

## 1. Quyết định cần đưa ra là phạm vi mở rộng

Yêu cầu “duyệt mua hàng phức tạp hơn” chưa đủ để kết luận phải viết workflow riêng. Phần khó có thể nằm ở điều kiện chọn quy trình, danh sách người duyệt, dữ liệu tổ chức bị thiếu, cách duyệt lại sau thay đổi hoặc một chuỗi xử lý nằm ngoài chứng từ mua hàng.

Đối với SAP Functional, cần chuyển yêu cầu thành những quy tắc có thể kiểm chứng, thử khả năng chuẩn của đúng edition/release, rồi xác định phần mở rộng nhỏ nhất đáp ứng nghiệp vụ. Kết quả cần giải thích được vì sao chọn cấu hình, BAdI, phát triển on-stack hay quy trình side-by-side; ai chịu trách nhiệm vận hành và làm sao chứng minh PO được duyệt trên đúng phiên bản dữ liệu.

SAP mô tả flexible workflow cho purchase order (PO) hỗ trợ duyệt tự động, một bước hoặc nhiều bước, có thể xác định người duyệt theo user, role hoặc team và xử lý work item qua My Inbox. Nguồn: [SAP Help – Flexible Workflow for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/adbae5bcd5994f159bf2847a11397b61/fbc1a9b4600745c1939276a0d9ce62ec.html).

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Tách yêu cầu phê duyệt thành dữ liệu, điều kiện, người nhận, quyết định và vòng đời.
- Phân biệt thiếu cấu hình, thiếu dữ liệu tổ chức và khoảng thiếu chức năng thật.
- Chọn giữa flexible workflow chuẩn, flexible workflow có điểm mở rộng và quy trình bên ngoài.
- Mô tả điều kiện start/step, thứ tự workflow, recipient và restart không mâu thuẫn.
- Nhận diện giới hạn theo business object, edition, release và landscape.
- Thiết kế ca kiểm chứng ở biên giá trị, thiếu agent, thay đổi chứng từ và lỗi tích hợp.
- Ghi quyết định có bằng chứng thay vì dựa vào tên công nghệ.

### 1.2. Phạm vi và cách đọc nguồn

PO là đối tượng chính của bài. Purchase requisition (PR), service entry sheet (SES), supplier invoice và central procurement chỉ được dùng để làm rõ ranh giới; mỗi đối tượng có workflow scenario và khả năng riêng.

Nguồn SAP trong bài có cả SAP S/4HANA 2025/Private Edition và Public Edition 2602/2608. Chúng minh họa các khả năng đã được tài liệu mô tả, không tạo thành một danh sách tính năng dùng chung cho mọi hệ thống. Khi triển khai phải ghi edition, release, feature availability, scenario và extension contract thực tế.

Bài không phải hướng dẫn migration từ classic release strategy. Nếu hệ đang sử dụng classic release procedure hoặc workflow cũ, cần khảo sát riêng cơ chế đang active và kế hoạch chuyển đổi.

Toàn bộ company code, PO, user alias, ngưỡng tiền, dữ liệu rủi ro và kết quả kiểm chứng trong ví dụ là giả định học tập. Không có thay đổi cấu hình, transport, post hoặc phát hành PO trên hệ thống thật.

## 2. Bốn phương án thường bị gọi chung là “workflow custom”

### 2.1. Cấu hình flexible workflow chuẩn

Dùng scenario, start conditions, step conditions, recipient rules và hành động được SAP cung cấp. Không thêm logic riêng.

Ví dụ: chọn workflow theo company code và tổng net amount, thêm bước quản lý, rồi bước tài chính ở mức cao hơn, nếu các điều kiện/role tương ứng có trong release.

Lợi ích là giữ vòng đời chứng từ và approval details trong ứng dụng chuẩn. Tuy nhiên, cấu hình vẫn cần được thiết kế, kiểm chứng, quản lý phiên bản và vận hành. “Không code” không đồng nghĩa “không có thiết kế”.

### 2.2. Flexible workflow có điểm mở rộng được hỗ trợ

Giữ workflow engine và scenario chuẩn, bổ sung phần thiếu qua extension point phù hợp, chẳng hạn:

- Một điều kiện nghiệp vụ chưa có trong danh sách chuẩn.
- Quy tắc tìm approver theo bảng trách nhiệm riêng.
- Quy tắc quyết định thay đổi nào phải duyệt lại.

Đây là giải pháp mở rộng, nhưng chưa phải thay toàn bộ quy trình chuẩn. BAdI xác định người duyệt không tự trở thành một engine tạo mọi nhánh xử lý mong muốn.

### 2.3. Phát triển on-stack

Một phần logic hoặc ứng dụng custom chạy trong môi trường SAP S/4HANA và cần gần dữ liệu/giao dịch tại đó. Phải xác minh extension point, released objects và hình thức phát triển được hỗ trợ.

Đối với Public Edition, developer extensibility chịu các giới hạn ABAP Cloud và sử dụng released APIs/objects; tài liệu 2602 được dẫn cũng nêu điều kiện landscape ba hệ thống. Nguồn: [SAP Help – Developer Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/657285a09f7148d894c27bb8e17827cf.html).

Không suy rằng có quyền phát triển ABAP thì được sửa workflow template của SAP, cập nhật bảng trạng thái release hoặc dùng đối tượng chưa released trên Public Edition.

### 2.4. Side-by-side và điều phối liên hệ thống

Quy trình hoặc ứng dụng chạy bên ngoài lõi, thường trên SAP BTP, phối hợp nhiều hệ thống, dữ liệu và tác vụ. SAP mô tả side-by-side extensibility dùng APIs, events và cơ chế tích hợp được cung cấp, với vòng đời tương đối độc lập với SAP S/4HANA. Nguồn: [SAP Help – Side-by-Side Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/55a7cb346519450cb9e6d21c1ecd6ec1/355e0a161b1f40bc88872f4d1a8d4bf0.html).

SAP Build Process Automation có thể là công cụ điều phối, nhưng việc chọn tên sản phẩm chưa giải quyết:

- Sự kiện nào khởi tạo quy trình?
- API nào đọc/cập nhật đúng đối tượng?
- Hệ nào có quyền quyết định PO được release?
- Quyết định cũ có bị vô hiệu khi PO thay đổi không?
- Lỗi và dữ liệu chậm được xử lý thế nào?

Một external process có trạng thái Completed không tự chứng minh PO trong SAP đã được release.

### 2.5. Bảng phân biệt

| Phương án | Phần được giữ chuẩn | Phần khách hàng chịu trách nhiệm chính |
|---|---|---|
| Flexible workflow cấu hình | Scenario, engine, lifecycle, task theo chuẩn | Quy tắc, cấu hình, master data và kiểm chứng |
| Flexible workflow + BAdI | Engine và lifecycle chuẩn | Logic condition/agent/restart và dữ liệu liên quan |
| On-stack extension | Tùy phạm vi tích hợp được thiết kế | Code, extension contract, giao dịch và vận hành |
| Side-by-side orchestration | Core business object và interfaces đã chọn | Process ngoài lõi, integration, consistency và đối soát |
| Thay quy trình chuẩn bằng giải pháp riêng | Chỉ những phần được giữ lại theo thiết kế | Vòng đời duyệt, task, audit, lỗi, nâng cấp và tích hợp |

Các phương án có thể kết hợp. Chẳng hạn quy trình thẩm định supplier bên ngoài hoàn tất trước khi tạo PO, còn quyết định release PO vẫn dùng flexible workflow.

## 3. Viết yêu cầu đủ rõ trước khi tìm tính năng

### 3.1. Từ lời nói sang quy tắc kiểm chứng được

Yêu cầu ban đầu:

> PO lớn phải có tài chính duyệt, hàng đặc biệt cần thêm chuyên gia và không ai được tự duyệt.

Cần làm rõ bằng một bảng:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Business object | PO, PR, SES hay invoice? Local hay centrally managed? |
| Approval unit | Cả chứng từ hay từng item? |
| Event | Tạo, submit, thay đổi, resubmit hay khởi tạo từ hệ khác? |
| Amount basis | Net/gross, currency nào, tỷ giá/thời điểm nào? |
| Scope | Company code, purchasing organization/group, plant, document type? |
| Special condition | “Đặc biệt” được lưu ở đâu, giá trị nào được coi là đúng? |
| Recipient | Role, team, manager, account object owner hay ma trận riêng? |
| Completion rule | Một người hay tất cả người nhận; thứ tự nào? |
| Rejection/rework | Dừng, trả sửa, duyệt lại hay lặp bước theo chính sách nào? |
| Change relevance | Trường nào đổi thì quyết định cũ không còn giá trị? |
| No-agent case | Dừng để điều tra hay chuyển tới tuyến được phép nào? |
| Deadline | Chỉ nhắc quá hạn hay tự chuyển cấp/ra quyết định? |
| Evidence | Cần chứng minh ai duyệt nội dung nào và lúc nào? |

Không dùng một cột “mô tả yêu cầu” để giấu các lựa chọn trên. Nếu chưa rõ amount basis, chưa thể kiểm chứng quy tắc ngưỡng tiền.

### 3.2. Tách năm câu hỏi có logic khác nhau

~~~text
Có bắt đầu workflow này không?
→ Start condition và workflow selection

Có thực hiện bước này không?
→ Step condition

Ai được nhận và hoàn tất bước?
→ Recipient/agent determination

Thay đổi có buộc duyệt lại không?
→ Restart/change policy

Sau reject, lỗi hoặc hết hạn thì làm gì?
→ Exception/lifecycle/operations
~~~

Một custom condition không tự giải quyết recipient. Một agent BAdI không tự quyết định toàn bộ workflow có được khởi tạo hay không. Một thông báo deadline không đồng nghĩa tự động escalation hoặc tự approve.

### 3.3. Tách phê duyệt khỏi validation

Ví dụ yêu cầu “PO phải có cost center hợp lệ” có thể là kiểm tra dữ liệu khi nhập/lưu. Nó không nhất thiết là một bước người duyệt.

Tương tự:

- Mandatory field: dữ liệu cần có.
- Validation: dữ liệu phải hợp lệ.
- Approval: người có trách nhiệm chấp thuận nghiệp vụ.
- Authorization: người dùng có quyền thực hiện chức năng.
- Output control: điều kiện và cơ chế gửi chứng từ.
- Budget/availability check: kiểm tra tài chính theo giải pháp áp dụng.

Các lớp có thể phối hợp. Đưa mọi validation vào workflow sẽ tạo nhiều task mà vẫn không bảo đảm dữ liệu được kiểm soát ở mọi kênh nhập.

Một PO được phê duyệt cũng chưa chứng minh đã gửi supplier, đã có GR, đã invoice hoặc đã payment. Những bước sau có bằng chứng riêng trong MM/FI/logistics.

### 3.4. Header và item là yêu cầu kiến trúc

SAP Learning mô tả release PO ở header level; không thể xem việc lọc item là đã có release độc lập cho từng item. Ngược lại, flexible workflow PR có lựa chọn overall release và item-level release. Nguồn: [SAP Learning – Processing Release Procedures for Purchase Orders](https://learning.sap.com/courses/exploring-operational-procurement-in-sap-s-4hana/processing-release-procedures-for-purchase-orders_b4d10eab-5570-4b08-b90f-e236ddddb2ae), [SAP Help – Flexible Workflow for Purchase Requisitions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/781017ca64e446909d6cd6b0ee0ce021-618.html?locale=en-US&version=2023.latest).

Nếu yêu cầu là “item 10 được gửi supplier trong khi item 20 vẫn chờ duyệt”, phải khảo sát lại thiết kế chứng từ, thời điểm duyệt và output. Thêm approver đọc item 10/20 trong một PO header workflow không tạo partial release.

Có thể xem xét duyệt nhu cầu ở PR item, tách PO theo quyết định nghiệp vụ hợp lệ hoặc thiết kế khác được hỗ trợ. Không tự tách PO để né ngưỡng duyệt.

### 3.5. Tạo tiêu chí đạt trước khi chọn công nghệ

Ví dụ tiêu chí:

~~~text
Khi PO thuộc company code V210 có net amount 700.000.000 VND,
người tạo không nhận task duyệt cho chính PO đó.
Bước quản lý hoàn tất trước bước tài chính.
Nếu người duyệt tài chính không được xác định, PO chưa được release.
Nếu đổi supplier sau approval, quyết định cũ không được dùng để
phát hành PO mới mà không đi qua chính sách duyệt lại.
~~~

Tiêu chí phải gắn với field, state, sự kiện và bằng chứng kiểm tra. Câu “đáp ứng best practice” không đủ để đánh giá fit hay gap.


## 4. Kiểm tra khả năng chuẩn theo đúng thứ tự

### 4.1. Xác nhận môi trường và cơ chế đang active

Bộ khóa khảo sát:

~~~text
Edition/release/feature package:
System/tenant và landscape:
Business object:
Local hay central scenario:
Document types:
Workflow scenario:
Cơ chế release đang dùng:
App cấu hình và app xử lý task:
Nguồn employee/manager/team/user:
Các extension đang active:
Các interfaces có thể tạo/thay đổi chứng từ:
~~~

Đừng xác định thiếu tính năng chỉ vì app không xuất hiện trong launchpad. Có thể thiếu role/catalog, scenario chưa active, document type chưa được cấu hình hoặc backend prerequisite chưa hoàn tất.

Với SAP S/4HANA/Private Edition, tài liệu cấu hình PO nêu các bước workflow customizing, event linkage, potential agents và thiết lập My Inbox. Đây là lý do cần kiểm tra nền tảng trước khi viết giải pháp thay thế. Nguồn: [SAP Help – Perform Customizing for the Flexible Workflow for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/7921e8c7ef4b4722b54b997639a6a0ad.html).

Không chép các transaction và đường dẫn IMG của Private/on-premise thành thao tác bắt buộc cho Public Edition. Public Edition phải theo configuration environment và business roles của landscape tương ứng.

### 4.2. Kiểm tra start condition và thứ tự workflow

Trong Manage Workflows for Purchase Orders, các workflow được kiểm tra theo thứ tự cấu hình; workflow khớp đầu tiên được chọn. Không phải mọi workflow có điều kiện khớp đều chạy nối tiếp. Nguồn: [SAP Help – Manage Workflows for Purchase Orders, SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/46c9e5b6ba7a4feeb920ca1cbad68c73.html).

Ví dụ thiết kế sai:

~~~text
Thứ tự 1: mọi PO thuộc V210 → quản lý duyệt
Thứ tự 2: PO thuộc V210 và amount > 500 triệu → tài chính duyệt
~~~

PO 700 triệu khớp workflow thứ nhất, nên không tự chạy thêm workflow thứ hai. Cách xử lý có thể là đặt workflow cụ thể trước workflow rộng, hoặc dùng một workflow có bước tài chính có điều kiện.

Cần lập bảng overlap:

| Nhóm dữ liệu | Workflow 1 có khớp? | Workflow 2 có khớp? | Workflow thực được chọn |
|---|---|---|---|
| V210, 100 triệu | Theo rule | Theo rule | Theo thứ tự thực |
| V210, 700 triệu | Theo rule | Theo rule | Theo thứ tự thực |
| Company code khác | Theo rule | Theo rule | Theo thứ tự thực |

Chỉ nhìn từng workflow riêng có thể bỏ sót lỗi precedence.

### 4.3. Dùng step conditions cho phần bổ sung trong một tuyến

Nếu mọi PO trong scope cần quản lý duyệt, còn PO lớn cần thêm tài chính, có thể thiết kế:

~~~text
Start: đúng scope PO

Step 1: quản lý, bắt buộc theo chính sách
Step 2: tài chính, có điều kiện amount
~~~

Cần xác nhận UI/release diễn đạt được chính xác điều kiện và ngưỡng. Nếu UI dùng “greater than”, giá trị đúng bằng ngưỡng không thuộc điều kiện đó. Không đổi yêu cầu “từ 500 triệu trở lên” thành “lớn hơn 500 triệu” mà không ghi nhận.

Nếu điều kiện chứa nhiều item, phải xác định phép lượng hóa:

~~~text
Có ít nhất một item thuộc nhóm nhạy cảm?
Tất cả item đều thuộc nhóm đó?
Tổng value của các item thuộc nhóm đó?
Hay tổng value toàn PO?
~~~

Bốn câu khác nhau. Một điều kiện chuẩn dạng “có ít nhất một item” không thay được yêu cầu tổng value của một tập item.

### 4.4. Xác minh recipient trước khi gọi là gap

Trước khi đề xuất agent BAdI, kiểm tra:

- User có tồn tại, active và được ánh xạ đúng employee không?
- Manager relationship có đúng hiệu lực không?
- Team có responsibility scope và function cần dùng không?
- Accounting object có người phụ trách phù hợp không?
- Role được chọn trong workflow có cùng nghĩa với “quản lý” nghiệp vụ yêu cầu không?
- User có quyền đọc/xử lý business object trong task không?

Chẳng hạn “manager của người khởi tạo” có thể khác “trưởng purchasing group”. Chọn role có chữ manager không đủ.

Nếu standard rule trả về sai người vì master data sai, custom rule chỉ che vấn đề dữ liệu. Nếu chính sách thật sự dùng ma trận purchasing organization × commodity × mức tiền không được standard rule biểu đạt, đó mới là ứng viên mở rộng.

### 4.5. Nhiều recipient không đồng nghĩa nhiều cấp duyệt

Một bước có ba recipient có thể được hoàn tất bởi một người hoặc tất cả người nhận tùy cấu hình. Nó không mặc định là ba cấp duyệt tuần tự.

| Ý định nghiệp vụ | Cấu trúc cần kiểm tra |
|---|---|
| Một trong các thành viên nhóm có thể duyệt | Một step, completion rule tương ứng |
| Tất cả thành viên cần xác nhận | Một step cần tất cả, nếu capability phù hợp |
| Quản lý xong rồi tài chính mới xử lý | Các step theo thứ tự |
| Hai hội đồng có quorum phức tạp | Kiểm tra capability; có thể vượt cấu trúc chuẩn |
| Cần chỉ theo dõi tiến độ | Review/notification phù hợp, không giả làm approval |

Review step ở tài liệu Public Edition cho phép theo dõi, không approve/reject/rework. Không dùng reviewer để thay chữ ký phê duyệt bắt buộc. Nguồn: [SAP Help – Manage Workflows for Purchase Orders, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/46c9e5b6ba7a4feeb920ca1cbad68c73.html).

### 4.6. Không tìm thấy agent và optional step

Tài liệu PO workflow mô tả optional step có thể bị bỏ qua khi không xác định được approver. Nếu mọi bước đều bị skip hoặc không applicable, workflow có thể được approve tự động theo hành vi được mô tả. Nguồn: [SAP Help – Manage Workflows for Purchase Orders, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/46c9e5b6ba7a4feeb920ca1cbad68c73.html).

Vì vậy phải phân biệt:

~~~text
Bước không cần theo chính sách
→ Điều kiện nghiệp vụ không áp dụng

Bước bắt buộc nhưng không tìm ra người duyệt
→ Lỗi dữ liệu/quy tắc cần xử lý

Bước được phép bỏ qua khi không có người
→ Chính sách ngoại lệ được thiết kế rõ
~~~

Không đánh dấu optional cho bước tài chính bắt buộc chỉ để workflow hết lỗi. Nếu có tuyến thay thế hợp lệ, xác định người/role thay thế và chứng minh nó vẫn đáp ứng chính sách.

“No agent” phải có expected result riêng trong kiểm chứng, không chỉ kiểm happy path.

### 4.7. Deadline, reminder, rework và restart

Yêu cầu “sau hai ngày chuyển cấp” cần tách:

1. Đánh dấu overdue.
2. Gửi reminder.
3. Chuyển recipient/escalate theo cơ chế được hỗ trợ.
4. Hủy task cũ và tạo task mới.
5. Cho phép hoặc không cho phép quyết định từ task cũ.

Không mặc định deadline chuẩn đáp ứng cả năm. Kiểm tra từng capability của scenario/release.

Tương tự, reject và request rework là hai kết quả nghiệp vụ khác nhau. Nếu dùng rework, phải xác định sau resubmit tiếp bước nào, lặp bước nào hoặc restart toàn bộ.

PO thay đổi là một vấn đề riêng: phải xác định trường nào làm quyết định cũ không còn hợp lệ. Đừng dùng reminder hoặc rework để thay chính sách duyệt lại sau thay đổi.

## 5. Khi cấu hình chưa đủ, chọn đúng điểm mở rộng

### 5.1. Bảng phân loại khoảng thiếu

| Khoảng thiếu đã được chứng minh | Hướng xem xét trước |
|---|---|
| Không có condition cho một thuộc tính nghiệp vụ | Custom condition, nếu scenario cho phép |
| Có condition nhưng không tìm được approver theo ma trận riêng | Agent determination extension |
| Cần duyệt lại theo thay đổi custom field | Restart extension và cơ chế change tương ứng |
| Cần kiểm tra dữ liệu trước khi lưu | Validation extension phù hợp, không ép thành approval |
| Cần bổ sung thông tin cho người duyệt | UI/context extension được hỗ trợ |
| Cần chuỗi nhiều business object, chờ phản hồi hệ ngoài | Side-by-side orchestration |
| Cần partial release từng PO item | Khảo sát lại approval unit/document design |
| Không có released interface/action cần thiết | Ghi gap chưa giải quyết; không giả lập bằng sửa bảng |

Mỗi lựa chọn phải đi kèm bằng chứng: standard behavior đã thử, extension point hiện có và dữ liệu đầu vào có thể lấy hợp lệ.

### 5.2. Custom condition: định nghĩa và đánh giá là hai phần

SAP cung cấp cặp BAdI SWF_WORKFLOW_CONDITION_DEF để bổ sung condition và SWF_WORKFLOW_CONDITION_EVAL để đánh giá condition. Cần scope theo scenario thích hợp. Nguồn: [SAP Help – How to Configure the Flexible Workflow for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/c1acc9fa4c2041be952bb7c1c8f902ae.html?locale=en-us).

Ví dụ yêu cầu: “PO có ít nhất một item thuộc nhóm kiểm soát nội bộ cần compliance approver”, nhưng condition chuẩn chưa biểu đạt được nhóm phân loại riêng ấy.

Thiết kế cần nêu:

~~~text
Condition ID và nhãn:
Business object/scenario:
Header hay item data được đọc:
Nguồn phân loại:
Ý nghĩa TRUE:
Ý nghĩa FALSE:
Xử lý UNKNOWN/missing data:
Thời điểm đánh giá:
Trường hợp thay đổi sau khi đã bắt đầu:
~~~

Không chỉ thêm nhãn condition vào app rồi coi là xong. Nếu evaluator đọc sai key hoặc trả sai kết quả, workflow hiển thị đẹp nhưng tuyến duyệt vẫn sai.

Đặc biệt, “không đọc được dữ liệu” không nên bị coi ngầm là FALSE của điều kiện cần thêm kiểm soát. Nếu FALSE dẫn tới bỏ bước bắt buộc, sự cố dữ liệu có thể làm PO đi tuyến nhẹ hơn.

Cần thiết kế trạng thái thiếu dữ liệu thành một nhánh xử lý được kiểm chứng, chẳng hạn chặn tại validation phù hợp hoặc đưa vào tuyến kiểm tra bắt buộc. Cách biểu đạt lỗi cụ thể phải theo contract của BAdI; không tự giả định evaluator hỗ trợ một trạng thái ba giá trị trên UI.

### 5.3. Agent determination: giữ quy tắc người nhận tách khỏi topology

BAdI MMPUR_WORKFLOW_AGENTS_V2 được dùng cho custom agent determination trong purchasing documents. SAP cũng nêu cần cân nhắc step context và các mức duyệt mà implementation hỗ trợ. Nguồn: [SAP Help – How to Configure the Flexible Workflow for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/c1acc9fa4c2041be952bb7c1c8f902ae.html?locale=en-us).

Đặc tả functional có thể mô tả bảng trách nhiệm giả định:

| Company code | Purchasing org | Nhóm rủi ro | Loại bước | Approver role key |
|---|---|---|---|---|
| V210 | O210 | Normal | Management | MGR-V210 |
| V210 | O210 | Controlled | Compliance | CMP-V210 |
| V210 | O210 | Bất kỳ | Finance | FIN-V210 |

Đây là mô hình nghiệp vụ, không phải tên bảng chuẩn SAP.

Pseudo-logic để trao đổi với developer:

~~~text
Nhận document key và ngữ cảnh step theo BAdI contract thực tế
→ đọc scope hiện tại bằng interface được phép
→ tìm rule đang có hiệu lực
→ ánh xạ role key sang business user hợp lệ
→ loại trùng và áp chính sách restricted agents
→ trả danh sách theo contract
→ nếu không có kết quả, giữ cơ chế lỗi/xử lý được thiết kế
~~~

Không dùng pseudo-logic này như code ABAP có thể copy. Signature, filter, tham số, nguồn dữ liệu và cách báo lỗi phải đọc trong BAdI documentation của hệ đích.

Nếu cần bảy cấp nhưng workflow chỉ cấu hình ba step, trả bảy user trong một lần gọi không tự tạo bảy cấp tuần tự. Ngược lại, cấu hình step thứ tư khi implementation chỉ biết ba mức có thể tạo no-agent error.

### 5.4. Exclusion và phân tách trách nhiệm

Yêu cầu “người tạo không tự duyệt” có thể có lựa chọn chuẩn như Exclude Purchase Order Creator trong release áp dụng. Cần kiểm tra trước khi thêm code. Nguồn: [SAP Help – Manage Workflows for Purchase Orders, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/46c9e5b6ba7a4feeb920ca1cbad68c73.html?locale=en-US&q=Manage+Teams+and+Responsibilities+-+Procurement&state=PRODUCTION&version=2608.500).

Nếu sau exclusion không còn recipient, phải kiểm chứng hành vi và tuyến xử lý. Không tự đưa người tạo trở lại danh sách “để không bị kẹt”.

Các yêu cầu khác cần phân tích riêng:

- Người sửa cuối cùng không được duyệt.
- Người đã duyệt cấp trước không được duyệt cấp sau.
- Người có quyền tạo supplier không được duyệt PO của supplier đó.
- Người thay thế có được giữ vai trò tách biệt không?

Một checkbox loại creator chưa chứng minh đáp ứng mọi quy tắc separation of duties.

### 5.5. Restart: custom field cũng có vòng đời

Đối với PO, điểm mở rộng được tài liệu nêu là MMPUR_PO_WORKFLOW_RESTART. Đối với PR, tên được nêu là MM_PUR_S4_PR_WFL_RESTART; không tráo tên hoặc scope giữa hai đối tượng. Nguồn: [SAP Help – Adaptation of App Behavior](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/259a396e6bdb4d08b130049880a3920f.html?locale=en-US), [SAP Help – Workflow Assistant for Purchasers](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/bfea4752095343f4bc3428e6ecb85440.html).

Đặc tả restart phải nêu:

| Sự thay đổi | Câu hỏi cần quyết định |
|---|---|
| Tăng amount | Mọi mức tăng hay chỉ vượt tolerance/ngưỡng? |
| Giảm amount | Có cần duyệt lại vì đổi scope/điều kiện khác không? |
| Supplier | Quyết định thẩm định/duyệt cũ có còn hợp lệ? |
| Account assignment | Người chịu chi phí mới có cần duyệt? |
| Controlled classification | Tuyến compliance cũ có cần thay đổi? |
| Chỉ sửa text | Có ảnh hưởng nghiệp vụ hay chỉ mô tả? |
| Dữ liệu ngoài SAP đổi | Có sự kiện/cập nhật nào khiến core đánh giá lại? |

Custom condition dựa trên external risk score không tự được đánh giá lại chỉ vì score đổi ở hệ ngoài. Phải có cơ chế cập nhật dữ liệu/sự kiện và chính sách xử lý document version đã duyệt.

Không tắt restart cho mọi thay đổi để tránh nhiều task. Cũng không restart cho mọi lần save nếu chính sách không cần, vì có thể gây vòng lặp và trì hoãn giao dịch.

### 5.6. Không mở rộng quá phạm vi hook

Các điều không được suy từ việc “có BAdI”:

- Được cập nhật bất kỳ field/bảng nào.
- Được gọi dịch vụ từ xa với thời gian chờ dài trong transaction.
- Được dùng thông tin chưa có trong input contract.
- Có thể tạo arbitrary parallel gateways hoặc subworkflow mới trong scenario.
- Có thể phát hành từng item của một PO header workflow.
- Có thể bỏ qua authorization bằng cách chạy dưới technical user.

Đặc tả chỉ nên yêu cầu output mà hook được thiết kế để cung cấp. Nếu nhu cầu vượt hook, chuyển sang khảo sát kiến trúc khác thay vì nhồi thêm side effects.


## 6. Khi nào nên khảo sát quy trình bên ngoài lõi?

### 6.1. Dấu hiệu cần một vòng đời rộng hơn PO

Side-by-side trở thành ứng viên khi yêu cầu chính là:

- Một hồ sơ bao gồm supplier onboarding, đánh giá kỹ thuật, pháp lý, ngân sách và nhiều PO.
- Chờ dữ liệu/ý kiến ngoài hệ thống qua nhiều ngày hoặc tuần.
- Có nhánh, vòng lặp, tài liệu và trạng thái không gắn trực tiếp với một PO.
- Người tham gia không có cùng mô hình user/role với approver SAP.
- Cần điều phối nhiều hệ thống mà PO approval chỉ là một điểm trong chuỗi.

Đây là dấu hiệu để khảo sát, không phải kết luận mọi yêu cầu “nhiều bước” phải dùng BTP. Flexible workflow chuẩn cũng có nhiều bước; khác biệt nằm ở business object, lifecycle và các tương tác được hỗ trợ.

### 6.2. Xác định một nơi chịu trách nhiệm release PO

Hai mô hình cần phân biệt:

| Mô hình | Quyết định bên ngoài | Quyết định trong SAP |
|---|---|---|
| Thẩm định trước, core release sau | Hồ sơ đủ điều kiện để tạo/submit PO | Flexible workflow quyết định release PO |
| Quy trình ngoài điều khiển approval PO | Quyết định approval theo thiết kế riêng | Cần interface/action được hỗ trợ để áp kết quả vào đúng lifecycle |
| Dùng ứng dụng ngoài để xem/xử lý task chuẩn | Trình bày task và gửi quyết định theo interface được hỗ trợ | Workflow chuẩn vẫn quản lý task và lifecycle |

Không xây hai engine cùng cho rằng mình là nơi quyết định release cuối cùng mà chưa có hợp đồng đồng bộ trạng thái. Nếu một bên approve và bên kia reject, phải có quy tắc rõ bên nào có giá trị đối với PO.

Với mô hình điều khiển ngoài, phải tìm được **action đúng nghiệp vụ**, không chỉ API đọc/tạo PO. API có quyền thay custom field chưa chắc có quyền release hoặc complete một standard approval task.

### 6.3. SAP Build Process Automation không thay thế hợp đồng với core

SAP Build Process Automation cung cấp APIs cho process/workflow instances, user tasks, messages và các thao tác lifecycle của chính nền tảng đó. Nguồn: [SAP Help – Using SAP Build Process Automation APIs](https://help.sap.com/docs/build-process-automation/sap-build-process-automation/using-sap-build-process-automation-apis?locale=en-US).

Khả năng complete một task của SAP Build Process Automation không chứng minh có thể complete task flexible workflow trong SAP S/4HANA bằng cùng API.

Bộ bằng chứng trước khi chọn tích hợp cần có:

~~~text
Tên và version interface:
Business object/key:
Action được hỗ trợ:
Release state của interface:
Edition/release và communication scenario liên quan:
Authentication/authorization:
Expected state trước và sau action:
Concurrency/version precondition:
Error/retry behavior:
Cách đọc lại kết quả:
~~~

Nếu chưa tìm được action hỗ trợ, ghi phần đó là gap còn mở. Có thể chọn mô hình thẩm định trước và giữ core release chuẩn thay vì hứa một API chưa được chứng minh.

### 6.4. Sự kiện không phải toàn bộ dữ liệu

Một event báo PO thay đổi không nhất thiết mang toàn bộ item, current approval status và version cần xử lý. Consumer phải biết nên đọc lại nguồn nào và trạng thái tại thời điểm nào.

Nếu dùng event-based trigger với SAP Build Process Automation, tài liệu nêu cần cấu hình tích hợp event tương ứng, gồm SAP Event Mesh trong phạm vi chức năng được dẫn. Nguồn: [SAP Help – Feature Prerequisites](https://help.sap.com/docs/PROCESS_AUTOMATION/a331c4ef0a9d48a89c779fd449c022e7/6dd4f6490c1f41adb5b9db7d48fc781b.html?locale=en-US&q=connector+trigger&state=PRODUCTION&version=Cloud).

Thiết kế cần tính tới:

- Event tới trễ hoặc thứ tự khác thời điểm cập nhật.
- Event được gửi lại.
- Consumer xử lý xong nhưng acknowledgement thất bại.
- PO đã bị thay đổi hoặc hủy khi callback quay lại.
- Quyền đọc của integration user không thấy đủ item.
- Source đã cập nhật nhưng trạng thái process ngoài chưa theo kịp.

Không tăng độ tin cậy bằng cách post hoặc approve lại mọi lần nhận cùng event. Cần idempotency và đối soát.

### 6.5. Correlation, phiên bản và idempotency

Ví dụ hợp đồng dữ liệu đề xuất:

~~~text
Business case ID:
Request version:
Source system:
PO number, nếu đã được tạo:
PO business version/change token theo interface thực tế:
Decision ID:
Policy version:
Approver identity:
Decision timestamp:
Decision result:
Scope của quyết định:
Correlation ID:
~~~

Một approval cũ chỉ có PO number thường không đủ khi PO thay supplier, amount hoặc account assignment.

Quy tắc đề xuất:

~~~text
Cùng Decision ID + cùng request/document version
→ xử lý lặp an toàn, không tạo quyết định/task thứ hai

Decision version khác current version
→ không áp vào PO hiện tại; chuyển đối soát/duyệt lại

Không xác nhận được trạng thái sau timeout
→ đọc lại nguồn trước khi retry mutation
~~~

Cơ chế cụ thể phụ thuộc interface. Không tự thêm header idempotency vào API rồi cho rằng server hỗ trợ; nếu API không hỗ trợ trực tiếp, thiết kế lớp kiểm soát phù hợp và kiểm chứng các tình huống race.

### 6.6. Hai trạng thái “hoàn tất” cần đối chiếu

| Bên ngoài | SAP core | Kết luận |
|---|---|---|
| Hồ sơ thẩm định hoàn tất | PO chưa tạo | Có thể chuẩn bị tạo PO theo thiết kế; chưa có PO được release |
| Process approve | PO còn In Approval | Chưa hoàn tất lifecycle core |
| Callback gửi thành công | Chưa đọc lại PO | Chỉ chứng minh request đã được gửi/tiếp nhận ở mức phản hồi tương ứng |
| Process hoàn tất | PO đã release đúng version | Có bằng chứng hai phía phù hợp theo scope |
| Process cũ hoàn tất | PO đã đổi supplier | Kết quả cũ cần xử lý theo change policy |
| Core reject | Process ngoài vẫn approve | Có bất nhất cần đối soát; không báo giao dịch thành công |

Logging phải cho phép truy từ business case sang process instance, PO, workflow/task và integration message.

## 7. Quy trình chọn phương án trong một buổi fit-gap

### 7.1. Thu thập bằng chứng theo từng requirement

Mẫu làm việc:

| ID | Quy tắc nghiệp vụ | Standard đã kiểm tra | Kết quả | Phần thiếu | Phương án | Cách kiểm chứng |
|---|---|---|---|---|---|---|
| R-01 | Điều kiện amount | App/condition của release | Fit/gap | Nêu chính xác | Config/extension | Boundary test |
| R-02 | Người duyệt | Role/team/rule | Fit/gap | Mapping hay logic | Master data/BAdI | Recipient test |
| R-03 | Duyệt lại | Field/change behavior | Fit/gap | Custom change | Restart hook | Change test |
| R-04 | Hệ ngoài | Released interface/event | Fit/gap/open | Lifecycle/action | Side-by-side | Integration test |

Một requirement có thể có nhiều phần fit và gap. Không đánh dấu cả yêu cầu “custom” chỉ vì một condition cần thêm code.

### 7.2. Loại trừ lỗi nền tảng trước

Trình tự điều tra:

1. Đúng object/scenario/document type chưa?
2. Workflow active và trong validity chưa?
3. Thứ tự start conditions có đúng không?
4. Step applicable không?
5. Role/team/manager data có đủ không?
6. Approver có user và authorization không?
7. Custom logic hiện có đang thay hành vi không?
8. Có lỗi runtime/integration nào không?
9. Sau các kiểm tra trên, capability chuẩn còn thiếu điều gì?

Cách này giúp tránh viết extension chỉ để chữa một manager relationship chưa được duy trì hoặc workflow đặt sai thứ tự.

### 7.3. Chọn theo các cổng bắt buộc

~~~mermaid
flowchart TD
    A["Yêu cầu đã có rule và acceptance criteria"] --> B["Xác nhận object, approval unit và release"]
    B --> C{"Chuẩn biểu đạt được đầy đủ?"}
    C -->|"Có"| D["Cấu hình flexible workflow và dữ liệu trách nhiệm"]
    C -->|"Chưa"| E{"Gap chỉ là condition, agent hoặc restart?"}
    E -->|"Có"| F{"Có extension point và dữ liệu được hỗ trợ?"}
    F -->|"Có"| G["Giữ flexible workflow, mở rộng phần thiếu"]
    F -->|"Chưa có"| H["Ghi gap mở và khảo sát thiết kế nghiệp vụ"]
    E -->|"Vòng đời rộng hơn"| I["Khảo sát orchestration side-by-side"]
    I --> J{"Có interfaces và state contract phù hợp?"}
    J -->|"Có"| K["Thiết kế ownership, version, lỗi và đối soát"]
    J -->|"Chưa"| H
    D --> L["Kiểm chứng boundary, negative và lifecycle"]
    G --> L
    K --> L
~~~

Không dùng chấm điểm để vượt qua cổng bắt buộc. Một phương án rẻ hoặc triển khai nhanh nhưng không có action release hợp lệ vẫn chưa đáp ứng requirement release.

### 7.4. So sánh chi phí sở hữu theo phạm vi thật

| Khía cạnh | Cấu hình chuẩn | BAdI trong workflow | Side-by-side |
|---|---|---|---|
| Rule thay đổi thường xuyên | Business configuration phù hợp nếu biểu đạt được | Cần quản trị rule và code contract | Cần quản trị process/rule ngoài lõi |
| Gần dữ liệu giao dịch | Có sẵn theo scenario | Cần dùng data access được hỗ trợ | Có latency/integration |
| Task và approval history | Theo chuẩn | Giữ chuẩn, thêm trace logic | Cần liên kết lịch sử nhiều phía |
| Triển khai/nâng cấp | Cấu hình và scenario version | Thêm custom code dependency | Thêm runtime/interface/process version |
| Lỗi thường gặp | Điều kiện, thứ tự, agent data | Logic, dữ liệu, performance | Mạng, callback, đồng bộ, duplicate |
| Vận hành | Workflow admin và master data owner | Thêm code/rule owner | Thêm integration/process platform owner |

Cần xác nhận entitlement, landscape, năng lực đội vận hành và quy trình transport. Không giả định một công cụ đã có tên trong hợp đồng là đã được cấu hình đầy đủ cho use case này.

### 7.5. Ghi quyết định kiến trúc có thể review

~~~text
Quyết định:
Scope và business object:
Edition/release/landscape:
Yêu cầu bắt buộc:
Khả năng chuẩn đã xác nhận:
Gap còn lại:
Phương án được chọn:
Phần chuẩn được giữ:
Extension point/interfaces:
Lý do phù hợp:
Phương án khác đã cân nhắc và hạn chế cụ thể:
Dữ liệu và lifecycle ownership:
Các giả định cần prototype:
Acceptance tests:
Vận hành và rollout:
~~~

Không kết luận “dùng custom vì chuẩn không linh hoạt” khi chưa nêu điều kiện, action hay lifecycle nào thiếu. Một reviewer phải nhìn được điều gì có thể làm quyết định thay đổi.

## 8. Ca chính: giữ core workflow, mở rộng logic phân loại

### 8.1. Bối cảnh giả định WF-FIT-01

Một doanh nghiệp mua vật tư và dịch vụ trong company code V210. Quyết định release PO ở cấp header. Nghiệp vụ đưa ra các quy tắc:

| ID | Yêu cầu |
|---|---|
| F1 | Mọi PO trong scope V210 phải qua quản lý mua hàng |
| F2 | Nếu total net amount **lớn hơn** 500.000.000 VND, thêm tài chính |
| F3 | Nếu có ít nhất một item thuộc phân loại Controlled của doanh nghiệp, thêm compliance |
| F4 | Thứ tự: quản lý → compliance nếu cần → tài chính nếu cần |
| F5 | Người tạo PO không được duyệt chính PO đó |
| F6 | Phân loại thiếu/không xác định không được đi tuyến nhẹ hơn |
| F7 | Thay supplier, thay phân loại kiểm soát hoặc thay đổi value theo chính sách phải được đánh giá duyệt lại |
| F8 | Cần xem approval details và người quyết định trong ứng dụng SAP |
| F9 | Không yêu cầu partial release theo item; không có chuỗi nhiều hệ thống trong ca này |

Amount basis của ca là total net PO amount; tất cả PO test dùng VND nên chưa có FX. F2 cố ý dùng “lớn hơn”, không phải “từ ngưỡng trở lên”.

Giả định khảo sát phục vụ bài học:

- Hệ đích có flexible workflow PO và các chức năng cấu hình cần thiết.
- Standard role/team có thể xác định quản lý và tài chính.
- Có lựa chọn chuẩn phù hợp để loại creator trong scope khảo sát.
- Phân loại Controlled là dữ liệu riêng; chưa có standard condition đáp ứng đúng “ít nhất một item” theo quy tắc doanh nghiệp.
- Có extension point condition và data access phù hợp cần prototype.
- Quy tắc compliance recipient cần mapping riêng theo purchasing organization.
- Chưa có kết quả chạy trên hệ thật; các bảng sau là thiết kế/expected.

### 8.2. Fit-gap theo requirement

| Requirement | Đánh giá trong ca | Hướng xử lý |
|---|---|---|
| F1 | Fit với standard workflow và recipient data đã giả định | Cấu hình step quản lý |
| F2 | Fit nếu condition amount đúng nghĩa và currency | Step condition tài chính |
| F3 | Gap nhỏ về condition | Bổ sung condition Controlled theo extension được hỗ trợ |
| F4 | Fit với chuỗi step | Cấu hình thứ tự 1–2–3 |
| F5 | Fit theo khả năng đã giả định | Exclusion và no-agent test |
| F6 | Không chỉ là condition TRUE/FALSE | Validation/tuyến xử lý thiếu dữ liệu được thiết kế rõ |
| F7 | Cần phân tích field chuẩn/custom và restart | Cấu hình trước, mở rộng phần chưa đáp ứng |
| F8 | Ưu tiên giữ scenario/lifecycle chuẩn | Flexible workflow vẫn là core approval |
| F9 | Không có lý do cần engine ngoài trong ca này | Chưa chọn side-by-side |

Phương án đề xuất là **flexible workflow chuẩn kết hợp condition và agent extension có giới hạn**, thêm kiểm soát dữ liệu/restart ở đúng vị trí. Không cần thay toàn bộ bằng quy trình ngoài chỉ vì F3 chưa có condition chuẩn.

### 8.3. Dữ liệu phân loại cần nhất quán

Đề xuất mô hình dữ liệu chức năng:

~~~text
Mỗi item:
- Classification key
- Classification effective date/version
- Classification source

Header hoặc context suy ra:
- Any item is Controlled
- Classification complete for all relevant items
- Classification policy version
~~~

Đây là các khái niệm dữ liệu, không phải danh sách field chuẩn hoặc tên kỹ thuật đã có trong SAP.

Quy tắc:

~~~text
Nếu mọi item liên quan có phân loại hợp lệ:
    AnyControlled = TRUE nếu có ít nhất một item Controlled
    Nếu không có item Controlled thì AnyControlled = FALSE

Nếu có item thiếu/không hợp lệ:
    Không kết luận AnyControlled = FALSE
    Xử lý thiếu dữ liệu trước khi cho PO đi tuyến phê duyệt tương ứng
~~~

Nếu header field được lưu thay vì tính động, cần bảo đảm item thay đổi thì giá trị tổng hợp được cập nhật. Không để header Normal trong khi item mới thêm là Controlled.

### 8.4. Thiết kế step dự kiến

| Step | Điều kiện | Recipient | Bắt buộc khi applicable |
|---:|---|---|---|
| 1 | PO thuộc scope đã xác định | Quản lý theo standard responsibility | Có |
| 2 | AnyControlled = TRUE | Compliance theo rule được hỗ trợ | Có |
| 3 | Total net amount > 500.000.000 VND | Tài chính theo standard responsibility | Có |

Các step conditional không được gọi là optional chỉ vì không chạy cho mọi PO. Trong ca này, khi compliance applicable mà không tìm thấy người, step không được tự bỏ qua.

Exclusion creator áp ở các bước theo capability và chính sách đã xác nhận. Nếu creator chính là người duy nhất trong rule compliance, expected là không release và có tình huống cần xử lý, không tự dùng tài khoản creator.

### 8.5. Test data và expected route

User alias giả định:

~~~text
U_MAI: creator
U_HUY: quản lý hợp lệ
U_AN: compliance hợp lệ
U_LAN: tài chính hợp lệ
~~~

| Test PO alias | Amount VND | Item classification | Expected route |
|---|---:|---|---|
| P-A | 120.000.000 | Tất cả Normal | U_HUY |
| P-B | 500.000.000 | Tất cả Normal | U_HUY |
| P-C | 500.000.001 | Tất cả Normal | U_HUY → U_LAN |
| P-D | 120.000.000 | Một Controlled, một Normal | U_HUY → U_AN |
| P-E | 800.000.000 | Một Controlled | U_HUY → U_AN → U_LAN |
| P-F | 800.000.000 | Một item Unknown | Không đi tuyến Normal; xử lý thiếu dữ liệu |
| P-G | 800.000.000 | Controlled, compliance rule chỉ trả creator | Không release bằng creator; xử lý no-eligible-agent |

Với P-B, amount bằng ngưỡng nên F2 không áp dụng. Với P-D, không lấy amount của item Controlled để so F2 vì F2 dùng total net PO amount.

### 8.6. Bằng chứng cần thu khi prototype

| Điểm kiểm chứng | Expected | Observed cần ghi |
|---|---|---|
| Workflow selection | Đúng workflow V210 | Definition/version được chọn |
| Step applicability | Đúng bảng route | Step được tạo/skip và reason |
| Recipient | Đúng user đủ điều kiện | Actual agent và exclusion |
| Unknown classification | Không đi tuyến nhẹ hơn | Message/state hoặc tuyến xử lý thực |
| Creator exclusion | Không self-approve | Task recipient sau exclusion |
| Approval decision | Chuyển đúng state | Task log và business object state |
| Restart | Theo change policy | Old/new instance và quyết định cũ |
| Approval details | Trace được rule/step | Dữ liệu thực hiển thị và giới hạn |

Không điền Observed bằng Expected. Nếu chưa chạy prototype thì trạng thái là “chưa kiểm chứng”, dù thiết kế có vẻ phù hợp.

### 8.7. Nếu prototype phát hiện giới hạn

Ví dụ evaluator không đọc được classification qua data source được hỗ trợ trong hệ đích. Không xử lý bằng direct table access trái extension contract.

Các hướng khảo sát tiếp:

- Dùng custom field/context được hỗ trợ và kiểm soát nguồn cập nhật.
- Thay đổi thời điểm xác định classification trước PO approval.
- Dùng released extension/data access khác nếu có.
- Nếu không có cách đáp ứng, giữ gap mở và xem lại kiến trúc.

Tương tự, nếu requirement thật là duyệt/release từng PO item độc lập, phải quay lại approval unit. Agent BAdI và condition mới không giải quyết giới hạn header release.


## 9. Ca đối chiếu: hồ sơ liên hệ thống trước khi tạo PO

### 9.1. Dữ kiện độc lập WF-ORC-02

Một doanh nghiệp có hồ sơ mua thiết bị dự án:

- Một hồ sơ có thể dẫn đến nhiều PR và PO.
- Supplier onboarding chạy ở hệ quản lý supplier.
- Kỹ thuật yêu cầu sửa specification nhiều lần.
- Pháp lý chấp thuận nội dung hợp đồng ở kho hồ sơ riêng.
- Việc cấp ngân sách dự án được quản lý ở một giải pháp khác.
- Một số phản hồi mất nhiều ngày.
- Sau khi hồ sơ sẵn sàng, Purchasing tạo/submit PO; PO vẫn phải được release trong SAP theo chính sách mua hàng.
- Chưa có requirement dùng quy trình ngoài để tự complete standard PO approval task.

Đơn vị muốn một trạng thái chung cho hồ sơ. Đây là yêu cầu rộng hơn việc chọn approver của một PO.

### 9.2. Phương án đề xuất

Dùng side-by-side để điều phối **hồ sơ trước mua**, giữ flexible workflow cho **release PO**.

~~~mermaid
flowchart LR
    A["Hồ sơ mua và version"] --> B["Thẩm định supplier"]
    A --> C["Kỹ thuật và pháp lý"]
    A --> D["Ngân sách dự án"]
    B --> E["Đối chiếu đủ điều kiện theo cùng version"]
    C --> E
    D --> E
    E --> F["Tạo hoặc chuẩn bị PR/PO qua cơ chế được hỗ trợ"]
    F --> G["Flexible workflow release PO trong SAP"]
    G --> H["Đọc lại PO state và liên kết hồ sơ"]
~~~

Sơ đồ là kiến trúc đề xuất. Nhánh song song, interfaces và action cụ thể phải được chứng minh trong prototype, không phải hành vi tự có sau khi mua nền tảng.

Phần bên ngoài quản lý request/specification/legal decisions. SAP quản lý PO, approval task và release status. Business case ID được liên kết để truy vết, nhưng không thay PO key hoặc workflow instance ID.

### 9.3. Những điểm phải chốt trước khi triển khai

| Vấn đề | Quyết định cần có |
|---|---|
| Khi nào được tạo PO? | Chỉ sau thẩm định hay cho tạo bản chuẩn bị trước? |
| “Hồ sơ đủ” nghĩa là gì? | Mọi quyết định cùng request version và còn hiệu lực |
| Supplier thay đổi | Thẩm định nào bị vô hiệu, PO nào cần cập nhật/duyệt lại |
| Specification thay đổi | Phần kỹ thuật/pháp lý/ngân sách nào phải chạy lại |
| Nhiều PO | Mỗi PO liên kết scope nào của hồ sơ |
| Interface tạo PO | Capability, authorization, duplicate prevention |
| PO bị reject | Hồ sơ về trạng thái nào, có được resubmit không |
| Hồ sơ bị hủy | PO đã tạo/đã release được xử lý theo quy trình nào |
| Phản hồi tới trễ | Có chấp nhận hay từ chối theo version |
| Đối soát | Báo cáo nào phát hiện hồ sơ “xong” nhưng PO chưa có/đang chờ |

Không dùng một field “External Approved = X” làm đủ bằng chứng cho mọi lần tạo/thay đổi PO. Tối thiểu phải hiểu quyết định áp dụng cho supplier, scope, amount/version và thời gian hiệu lực nào.

### 9.4. Ví dụ phản hồi cũ

~~~text
09:00: Request R-210, version 3, supplier S-A gửi thẩm định
11:00: Purchasing đổi request thành version 4, supplier S-B
14:00: Phản hồi APPROVED cho version 3 / S-A quay lại
~~~

Expected: không dùng approval version 3 để cho version 4/S-B đi tiếp. Process cần đánh dấu phản hồi cũ, lưu bằng chứng và tiếp tục thẩm định phù hợp với version 4.

Không giải quyết bằng cách sửa callback thành supplier S-B. Đó là thay nội dung quyết định của người duyệt, không phải mapping kỹ thuật đơn thuần.

### 9.5. Vì sao không dùng agent BAdI cho toàn bộ hồ sơ?

Agent BAdI trả người nhận cho một step theo contract; nó không thay một hệ quản lý hồ sơ nhiều business object, vòng đời hợp đồng và phản hồi liên hệ thống.

Có thể vẫn dùng custom agent rule trong PO workflow nếu chính sách PO cần. Nhưng việc đó là phần riêng, không phải cách biến PO workflow thành nơi chứa tất cả trạng thái supplier/legal/budget.

Nếu doanh nghiệp chỉ cần một bước compliance trên một PO và dữ liệu đã sẵn sàng trong core, ca WF-FIT-01 cho thấy extension nhỏ có thể phù hợp hơn. Hai ca khác nhau ở phạm vi và lifecycle, không chỉ số approver.

## 10. Kiểm chứng phương án trước khi kết luận fit

### 10.1. Mỗi test phải có bốn lớp bằng chứng

1. **Input**: PO/request version, dữ liệu, user và configuration version.
2. **Routing**: workflow nào được chọn, step nào applicable, recipient nào.
3. **Decision**: ai approve/reject/rework, task và thời điểm.
4. **Business result**: trạng thái PO/request sau quyết định và khả năng thực hiện bước tiếp theo.

Chỉ thấy task xuất hiện không đủ để kết luận lifecycle đúng. Chỉ thấy PO Released cũng chưa chứng minh đúng người và đúng phiên bản đã được duyệt.

### 10.2. Ma trận test tối thiểu theo loại rủi ro thiết kế

| Nhóm | Ca kiểm chứng | Kết quả cần quan sát |
|---|---|---|
| Scope | Đúng/sai company code và document type | Có/không vào đúng workflow |
| Ordering | Hai workflow cùng khớp | Đúng workflow ưu tiên |
| Validity | Trước/trong/sau thời hạn definition | Đúng phiên bản được dùng |
| Amount | Dưới, bằng, trên ngưỡng | Không sai toán tử |
| Currency | PO currency khác threshold currency | Kết quả theo quy tắc conversion thực |
| Item aggregation | Một item Controlled, tất cả Normal, item thiếu dữ liệu | Đúng phép “có ít nhất một” và unknown policy |
| Recipients | Một/nhiều người, duplicate mapping | Đúng completion rule |
| Exclusion | Creator nằm trong recipient list | Loại đúng, không tự bypass |
| No agent | Không có rule/user hiệu lực | Không release sai chính sách |
| Authorization | User đọc/xử lý không đủ quyền | Lỗi được hiểu và xử lý đúng |
| Decision | Approve, reject, rework | Đúng state và follow-on |
| Restart | Amount/supplier/classification đổi | Quyết định cũ xử lý đúng |
| Concurrent change | User sửa khi approver đang xem | Không áp quyết định sai version |
| Integration | Duplicate event/callback | Không tạo process/PO/task trùng |
| Failure | Timeout, lỗi API, source unavailable | Retry/đối soát theo thiết kế |
| Operations | Resume và restart | Không nhầm instance/lifecycle |
| Upgrade/transport | Destination thiếu mapping/logic | Phát hiện trước rollout |

Đây là gợi ý thiết kế test cho use case phê duyệt, không phải yêu cầu chạy tất cả trong mọi bài thay đổi nhỏ. Chọn các ca có tác động đến requirement thực tế; những ca về vòng đời và lỗi không được thay bằng nhiều test happy path tương tự nhau.

### 10.3. Biên tiền tệ cần kiểm tra thật

Với ngưỡng “> 500.000.000 VND”, bộ test cùng currency là:

~~~text
499.999.999 → không vượt
500.000.000 → không vượt
500.000.001 → vượt
~~~

Nếu amount của PO ở currency khác, cần ghi tỷ giá, currency và thời điểm conversion được dùng. Tài liệu PO workflow nêu condition total net amount có conversion theo tỷ giá tại thời điểm workflow triggered trong hành vi được mô tả. Nguồn: [SAP Help – Manage Workflows for Purchase Orders, SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/46c9e5b6ba7a4feeb920ca1cbad68c73.html).

Không tự tính bằng tỷ giá trên một website rồi kết luận routing SAP sai. So với đúng nguồn/configuration mà hệ sử dụng.

Trường hợp giá trị âm, returns hoặc document type ngoài scope cần có cách xử lý riêng; điều kiện “amount > 0” không tự bao phủ toàn bộ chính sách mua hàng.

### 10.4. Kiểm tra thay đổi sau quyết định

Ví dụ chuỗi test:

~~~text
Tạo PO Normal 400 triệu
→ quản lý approve
→ xác nhận trạng thái

Đổi PO thành Controlled và 700 triệu
→ submit/save theo luồng được phép
→ kiểm tra restart
→ xác nhận compliance và tài chính xuất hiện theo current data
→ kiểm tra task cũ không được dùng sai cho version mới
~~~

Cần ghi old/new values, workflow instance cũ/mới và step log. Nếu hệ không restart như expected, phân biệt:

- Trường không được coi restart-relevant.
- Custom restart logic trả kết quả khác.
- Điều kiện mới không được đánh giá do event/lifecycle không kích hoạt.
- Đang xem instance cũ hoặc dữ liệu preview khác runtime.
- Configuration mới chưa có hiệu lực.

Đừng tạo tay một task thay thế rồi coi là giải quyết xong change policy.

### 10.5. Kiểm tra fallback theo chính sách

Nếu workflow không match, hệ dùng gì? Nếu mọi step không applicable, kết quả ra sao? Nếu một condition exception xảy ra, có đi tuyến rộng hơn không?

Phải thử các ca này có chủ đích. Một workflow catch-all hoặc automatic release có thể hữu ích cho scope không cần duyệt, nhưng phải phù hợp chính sách và đặt đúng thứ tự. Không để rule lỗi rơi vào auto-release ngoài ý định.

Trong ca WF-FIT-01, F1 yêu cầu mọi PO trong scope được quản lý duyệt; fallback của scope đó phải giữ yêu cầu ấy. Không lấy default system behavior làm chính sách doanh nghiệp.

### 10.6. Phiếu ghi kết quả thực tế

~~~text
Test ID:
Requirement ID:
System/tenant, edition/release:
Configuration definition/version:
Extension version:
Test document/version:
User và master data snapshot:

Input:
Expected route:
Observed workflow/steps/agents:
Decision thực hiện:
Observed business state:
Evidence references:
PASS/FAIL/BLOCKED:
Nguyên nhân nếu fail:
Bước tiếp theo:
~~~

Chỉ đánh PASS khi observed đáp ứng tiêu chí. Một thiết kế đọc từ tài liệu có thể là “phù hợp về mặt phương án”; chưa phải “đã kiểm chứng trên hệ thống”.

## 11. Triển khai và vận hành là một phần của lựa chọn

### 11.1. Quản lý dependency, không chỉ workflow definition

Danh sách cần theo dõi có thể gồm:

- Workflow definitions, thứ tự, validity và activation.
- Custom condition definition/evaluation.
- Agent rule implementation và bảng/quy tắc trách nhiệm.
- Restart implementation/configuration.
- Custom fields và data population/validation.
- Team/functions, employee-manager relationships và business users.
- Business roles/authorizations.
- Email templates và notification settings.
- Communication arrangements, destinations, events và process artifacts.
- Monitoring, correlation và đối soát.

Không mặc định các phần này cùng được transport trong một gói hoặc cùng dùng một công cụ. Cần lập dependency và cách chuyển theo landscape thực tế.

Nếu workflow đến production trước condition/agent logic, runtime có thể không hoạt động như môi trường test. Nếu role/team data chưa có ở đích, definition hợp lệ cũng có thể không tìm ra recipient.

### 11.2. Definition mới và instance đang chạy

Khi sửa chính sách, cần trả lời:

~~~text
PO mới dùng definition nào?
PO đang In Approval giữ instance hiện tại hay xử lý theo kế hoạch nào?
PO đã release nhưng bị sửa dùng policy mới hay policy cũ?
Rule matrix thay đổi có tác động tới step chưa tạo hoặc task đang có không?
Quyết định nào phải giữ nguyên để audit?
~~~

Không giả định activate definition mới sẽ cập nhật mọi instance đang chạy. Ngược lại, cũng không giả định custom data/rule thay đổi không ảnh hưởng runtime; phải kiểm chứng thời điểm hệ đọc dữ liệu.

Tránh lập kế hoạch rollback bằng cách “xóa lịch sử duyệt”. Rollback cần giữ bằng chứng, khôi phục rule/definition thích hợp và xử lý có kiểm soát các instance bị ảnh hưởng.

### 11.3. Phân công ownership rõ

| Thành phần | Owner nghiệp vụ/kỹ thuật cần có |
|---|---|
| Chính sách và threshold | Process owner mua hàng/tài chính theo phân công |
| Classification | Chủ dữ liệu phân loại |
| Manager/team responsibility | Chủ dữ liệu tổ chức |
| Workflow definition | Functional/configuration owner |
| BAdI/custom rule | Development owner cùng functional rule owner |
| Interface/process ngoài | Integration/process platform owner |
| Task error và instance | Workflow administrator |
| Quyết định nghiệp vụ | Approver có thẩm quyền |
| Đối soát và audit | Đơn vị được giao theo quy trình |

Workflow administrator khắc phục lỗi runtime không mặc định là người có thẩm quyền duyệt thay. Developer sửa mapping cũng không tự có quyền phê duyệt PO.

### 11.4. Resume và restart có tác động khác nhau

SAP phân biệt Resume After Error giữ instance hiện tại và tiếp tục ở điểm lỗi; Restart Workflow tạo instance mới và kiểm tra lại start conditions. Nguồn: [SAP Help – Troubleshooting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/a07cd1f4aaa7474780e2fc5f393bf2ba.html).

Ví dụ:

- Thiếu manager mapping vừa được sửa: điều tra khả năng resume theo quy trình.
- Chính sách/tuyến hiện tại không còn phù hợp với document version: cần đánh giá restart hoặc xử lý business object đúng lifecycle.
- Tình trạng integration không rõ sau timeout: đọc lại state trước khi tạo instance mới.

Không dùng restart như nút “thử lại” cho mọi lỗi. Nó có thể chọn một workflow khác với definition/rules mới và tạo task mới.

Cũng không kết luận cancel một technical workflow instance là đã reject hoặc đóng PO. Cần đọc lại trạng thái business object và áp hành động nghiệp vụ phù hợp.

### 11.5. Theo dõi triệu chứng có ý nghĩa

Các chỉ số nên gắn với nguyên nhân và việc cần xử lý:

| Triệu chứng | Câu hỏi tiếp theo |
|---|---|
| No-agent tăng | Rule/mapping/user nào thiếu hoặc hết hiệu lực? |
| Nhiều PO đi fallback | Scope/condition/order có sai không? |
| Step bị skip bất thường | Điều kiện, optional flag hay dữ liệu không đủ? |
| Restart lặp nhiều lần | Field nào thay đổi, integration nào đang cập nhật? |
| Approvals quá hạn | Người nhận, workload hay reminder/escalation design? |
| External process xong, PO chưa release | Callback, interface hay core approval còn thiếu? |
| Email không đến | Notification/transmission issue hay task chưa được tạo? |

Không dùng số email làm số approval tasks. Một task có thể gửi nhiều reminder; thiếu email cũng không chứng minh không có task.


## 12. Bài tự thực hành chọn phương án

Các tình huống dưới đây độc lập. Không dùng dữ liệu của WF-FIT-01 hoặc WF-ORC-02 để bổ sung chỗ thiếu mà đề không cho.

### 12.1. Đề A — Đòi custom vì chưa tìm ra manager

Một PO workflow có condition đúng và đã tạo step quản lý, nhưng không tìm được approver. Nhóm nghiệp vụ đề xuất viết workflow mới.

Dữ kiện:

- Standard role Manager of Workflow Initiator được chọn.
- Initiator đã có business user.
- Quan hệ employee–manager chưa được duy trì.
- Yêu cầu nghiệp vụ chỉ cần đúng manager đó, không có ma trận riêng.

Yêu cầu:

1. Đây là gap cấu hình/dữ liệu hay gap capability đã được chứng minh?
2. Bước kiểm tra và xử lý phù hợp là gì?
3. Bằng chứng nào cho thấy đã khắc phục?
4. Viết workflow mới có giải quyết nguyên nhân gốc không?

### 12.2. Đề B — Điều kiện riêng nhưng lifecycle chuẩn

Một doanh nghiệp cần thêm approver môi trường nếu có item mang phân loại nội bộ E. Classification đã có nguồn dữ liệu ổn định. Tất cả PO vẫn release ở header; không có hệ ngoài tham gia quyết định.

Dữ kiện khảo sát:

- Release đích có custom condition extension và agent determination phù hợp.
- Standard conditions chưa biểu đạt phân loại E.
- Các bước quản lý/tài chính và approval details chuẩn đáp ứng.
- Nếu classification thiếu, PO không được bỏ qua bước kiểm soát.

Yêu cầu:

1. Có cần thay toàn bộ flexible workflow không?
2. Phần nào nên giữ chuẩn, phần nào mở rộng?
3. Cần đặc tả thêm những gì cho condition và agent?
4. Vì sao trả FALSE khi không đọc được classification là nguy hiểm?

### 12.3. Đề C — Duyệt từng item của PO

Doanh nghiệp muốn item 10 của một PO được release và gửi supplier ngay, còn item 20 của cùng PO chờ hội đồng tuần sau. Nhóm kỹ thuật đề xuất agent BAdI trả hai người duyệt khác nhau.

Yêu cầu:

1. Agent determination có tạo partial PO release không?
2. Cần khảo sát lại những quyết định nghiệp vụ nào?
3. Có thể lấy PR item approval để kết luận PO item release cũng có không?
4. Nêu một tiêu chí để đánh giá thiết kế thay thế.

### 12.4. Đề D — “API gọi được” nhưng chưa chứng minh release

Một prototype ngoài SAP đã:

- Tạo process instance.
- Hoàn tất task approve của process đó.
- Cập nhật thành công custom field DecisionStatus trên PO bằng một API.

PO trong SAP vẫn In Approval. Nhóm dự án báo use case “external PO approval” đã hoàn tất.

Yêu cầu:

1. Ba kết quả trên chứng minh điều gì?
2. Điều gì chưa được chứng minh?
3. Cần bổ sung hợp đồng lifecycle/interface nào?
4. Có nên cập nhật trực tiếp release status trong bảng để hoàn tất prototype không?

### 12.5. Đề E — Thứ tự workflow và biên ngưỡng

Giả định có hai workflow:

~~~text
W-General: company code K310
W-High: company code K310 và total net amount > 250.000.000 VND
~~~

Thứ tự hiện tại: W-General trước W-High. PO có amount 300.000.000 VND. Doanh nghiệp muốn PO lớn đi W-High.

Yêu cầu:

1. Workflow nào được chọn theo quy tắc first match?
2. Đây đã là bằng chứng cần custom condition chưa?
3. Có những cách cấu hình nào cần xem xét?
4. Nếu amount đúng 250.000.000 VND, W-High có khớp không?
5. Nếu yêu cầu thật là “từ 250 triệu”, cần ghi nhận gì?

Hãy viết quyết định và bằng chứng cần thu trước khi đọc phần đối chiếu.

## 13. Kết quả tự đối chiếu

### 13.1. Đề A

Đây là vấn đề dữ liệu tổ chức theo dữ kiện đề, chưa phải capability gap. Cần duy trì quan hệ employee–manager đúng hiệu lực, kiểm tra mapping user và quyền xử lý task, rồi xử lý instance lỗi theo quy trình phù hợp.

Bằng chứng là standard rule xác định đúng manager, task được chuyển tới user hợp lệ và decision dẫn tới business state expected. Nếu cần resume hoặc restart, phải ghi hành động đã chọn và ảnh hưởng instance.

Workflow mới vẫn cần biết ai là manager; hardcode user khác chỉ che dữ liệu thiếu và làm phát sinh bảo trì riêng.

### 13.2. Đề B

Phương án phù hợp là giữ flexible workflow và mở rộng phần thiếu:

- Condition cho phân loại E, gồm phép “có ít nhất một item”.
- Agent rule nếu standard responsibility chưa đáp ứng người duyệt môi trường.
- Kiểm soát missing classification.
- Change/restart policy khi item hoặc phân loại thay đổi.

Cần ghi source, key, effective version, TRUE/FALSE semantics, lỗi đọc dữ liệu và step context. Không trộn condition evaluation với việc tự post/update trạng thái PO.

Nếu missing data bị đổi thành FALSE, step môi trường có thể bị skip và PO đi tuyến nhẹ hơn dù chưa có bằng chứng rằng không có item E. Missing và Normal là hai trạng thái nghiệp vụ khác nhau.

### 13.3. Đề C

Agent BAdI chỉ xác định recipient theo contract, không tạo partial release capability cho PO header approval.

Cần làm rõ đơn vị phê duyệt, đơn vị gửi supplier, cách tách nhu cầu/chứng từ, contract và ảnh hưởng tổng value/ngưỡng. Có thể khảo sát phê duyệt ở PR item hoặc thiết kế document khác, nhưng phải chứng minh nó đáp ứng chính sách và không chia nhỏ để né kiểm soát.

PR item-level approval không chứng minh PO có item-level release. Tiêu chí thay thế phải gồm việc item được phép gửi đúng thời điểm, tổng nghĩa vụ mua không bị bỏ sót và mọi quyết định được truy vết.

### 13.4. Đề D

Prototype chứng minh lifecycle của process ngoài và quyền cập nhật một custom field theo API đã thử. Chưa chứng minh complete standard approval task hoặc release PO.

Cần xác định ai sở hữu quyết định cuối cùng, action/interface được hỗ trợ, expected state, document version, authorization, callback/retry và cách đọc lại core result.

Có thể đổi phạm vi prototype thành “thẩm định bên ngoài, core release sau” nếu phù hợp yêu cầu. Nếu vẫn cần external control of PO approval, phần action/lifecycle còn là gap chưa giải quyết.

Không cập nhật trực tiếp bảng release/workflow status để giả lập thành công. Cách đó không chứng minh tính đúng đắn của workflow engine, task history và business lifecycle.

### 13.5. Đề E

W-General khớp trước nên được chọn. Đây là lỗi thiết kế thứ tự/scope trong dữ kiện, chưa chứng minh cần custom.

Có thể xem xét:

- Đặt workflow cụ thể W-High trước workflow tổng quát.
- Hoặc dùng một workflow trong scope K310 có step bổ sung theo amount, nếu đáp ứng chính sách.
- Hoặc chia điều kiện scope rõ hơn để tránh overlap không mong muốn.

Amount đúng 250.000.000 không thỏa “> 250.000.000”. Nếu chính sách cần “từ 250 triệu”, phải xác định phép điều kiện phù hợp trong capability thực tế và kiểm chứng giá trị bằng ngưỡng; không âm thầm đổi ý nghĩa requirement.

## 14. Mẫu quyết định ngắn dùng trong dự án

~~~text
Requirement:
Business object / approval unit:
Edition, release, scenario:
Amount/currency/data semantics:
Expected approval and change behavior:

Standard evidence:
- Capability đã xác nhận:
- Configuration/master data đã kiểm tra:
- Prototype/test references:

Gap:
- Điều kiện:
- Agent:
- Restart/lifecycle:
- Integration, nếu có:

Chosen approach:
- Cấu hình chuẩn:
- Extension point:
- Side-by-side scope, nếu có:
- Core release ownership:

Open assumptions:
Acceptance tests:
Operational owner:
Deployment dependencies:
Observed result và giới hạn:
~~~

Bản quyết định nên đủ cụ thể để một người khác có thể chỉ ra requirement nào sẽ không được đáp ứng nếu bỏ một extension, hoặc vì sao một phần custom không cần thiết.

## 15. Thuật ngữ

| Thuật ngữ | Nghĩa trong bài |
|---|---|
| Flexible workflow | Cơ chế duyệt theo scenario và điều kiện được cung cấp cho business object |
| Workflow scenario | Phạm vi/template kỹ thuật của loại quy trình; cần đúng object và release |
| Start condition | Điều kiện chọn/khởi tạo workflow |
| Step condition | Điều kiện để một bước applicable |
| Recipient/agent | User có thể nhận/xử lý work item theo rule và quyền |
| Optional step | Thuộc tính cho phép hành vi bỏ qua trong trường hợp được hỗ trợ; không đồng nghĩa conditional |
| Review step | Bước theo dõi; không tự mang quyền approve/reject |
| Restart | Khởi tạo lại workflow theo lifecycle/action tương ứng |
| Resume | Tiếp tục instance lỗi hiện tại theo cơ chế được hỗ trợ |
| BAdI | Extension point có contract; không phải quyền sửa tùy ý |
| On-stack | Phần mở rộng chạy trong môi trường SAP S/4HANA |
| Side-by-side | Phần mở rộng chạy ngoài core, tích hợp qua interfaces được hỗ trợ |
| Released interface | Interface được công bố cho mục đích sử dụng mở rộng/tích hợp tương ứng |
| Correlation | Khóa liên kết hồ sơ, process, document, task và message |
| Idempotency | Xử lý lặp cùng yêu cầu mà không tạo thêm tác động ngoài ý định |
| Fit-gap | Đối chiếu requirement cụ thể với capability và bằng chứng đã kiểm tra |
| Expected/Observed | Kết quả mong đợi/kết quả thật đã quan sát được |

Quyết định có cơ sở bắt đầu từ rule và lifecycle rõ ràng, sau đó chọn khả năng chuẩn hoặc điểm mở rộng tương ứng. Khi phần cần điều phối vượt vòng đời một PO, phải xác định trách nhiệm của quy trình ngoài và chứng minh trạng thái core bằng bằng chứng riêng.
