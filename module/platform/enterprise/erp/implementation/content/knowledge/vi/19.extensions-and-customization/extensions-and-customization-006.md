# Không hard-code cấu trúc tổ chức hoặc tham số có thể thay đổi

> **Chương:** Mở rộng và tùy chỉnh  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện hard-code trong cấu hình, mã nguồn, truy vấn, workflow, báo cáo và tích hợp ERP.
2. Giải thích vì sao cấu trúc pháp nhân, đơn vị, kho, vai trò và tham số nghiệp vụ có thể thay đổi theo thời gian hoặc theo phạm vi.
3. Thiết kế giải pháp dùng cấu hình, dữ liệu tham chiếu, metadata, rule engine hoặc API để thay thế các giá trị bị gắn cứng.
4. Xác định ranh giới giữa logic ổn định có thể nằm trong mã nguồn và dữ liệu/chính sách cần được quản trị bên ngoài mã nguồn.
5. Kiểm soát hiệu lực, phân cấp phạm vi, bảo mật, version, migration và kiểm thử khi cấu trúc tổ chức hoặc tham số thay đổi.

## 2. Hard-code trong ERP là gì?

Hard-code là việc đặt trực tiếp một giá trị, mã định danh, tên tổ chức, ngưỡng nghiệp vụ hoặc giả định có thể thay đổi vào mã nguồn hay logic triển khai, khiến việc điều chỉnh phải sửa code hoặc build lại thành phần.

Ví dụ:

- Mã pháp nhân C01 được viết trực tiếp trong điều kiện tạo bút toán.
- Báo cáo chỉ lấy dữ liệu của kho WH-HN vì tên kho được gắn cố định trong truy vấn.
- Mọi PO trên 100 triệu VND đều chuyển cho một user có tên cụ thể.
- Tên phòng ban “Mua hàng miền Bắc” được so sánh trực tiếp trong extension.
- Mã thuế, tài khoản kế toán hoặc ngày khóa kỳ được nhúng vào logic xử lý.
- Một giao diện chỉ nhận đúng một mã kho, một currency hoặc một company code.

Hard-code có thể hoạt động tốt trong lần triển khai đầu tiên. Vấn đề xuất hiện khi doanh nghiệp mở pháp nhân, đổi cơ cấu phòng ban, thay hạn mức, thêm kho, thay chính sách hoặc cần dùng cùng một extension cho đơn vị khác. Khi đó, một thay đổi nghiệp vụ có thể kéo theo sửa code, build, kiểm thử hồi quy, phê duyệt và triển khai lại.

**Nguyên tắc:** logic nghiệp vụ ổn định có thể được hiện thực trong code; dữ liệu tổ chức, giá trị chính sách và quy tắc có khả năng thay đổi cần được quản lý bằng cấu hình hoặc dữ liệu có kiểm soát.

## 3. Nhận diện các nhóm giá trị không nên gắn cứng

### 3.1. Cấu trúc tổ chức

| Nhóm | Ví dụ | Vì sao có thể thay đổi |
|---|---|---|
| Tập đoàn/pháp nhân | Group, legal entity, company code | Thành lập, sáp nhập, tái cấu trúc, thoái vốn |
| Business unit | Khối sản xuất, phân phối, dịch vụ | Tách/gộp đơn vị, thay đổi mô hình kinh doanh |
| Phòng ban/cost center | Procurement, AP, Sales, Maintenance | Điều chuyển trách nhiệm, đổi cơ cấu hoặc ngân sách |
| Địa điểm/site | Nhà máy, chi nhánh, văn phòng | Mở/đóng địa điểm, thay đổi địa chỉ hoặc phạm vi |
| Kho/vị trí | Warehouse, subinventory, bin | Thêm kho, đổi mã, di chuyển hoặc thuê ngoài |
| Nhóm mua/bán | Buyer group, sales team | Tái phân công danh mục và địa bàn |
| Người duyệt | User, manager, approver | Nghỉ việc, luân chuyển, ủy quyền |
| Quan hệ liên công ty | Trading partner, intercompany pair | Thay đổi pháp nhân và mô hình giao dịch |

Không nên giả định một phòng ban luôn thuộc một pháp nhân, một kho luôn thuộc một đơn vị hoặc một người luôn giữ cùng vai trò. Các quan hệ này cần được mô hình hóa bằng dữ liệu tổ chức có hiệu lực.

### 3.2. Tham số nghiệp vụ

| Nhóm | Ví dụ | Owner thường gặp |
|---|---|---|
| Hạn mức/phê duyệt | Ngưỡng PO, hạn mức tín dụng, mức duyệt chi | Procurement, Finance, Credit |
| Dung sai | Price tolerance, receipt tolerance, rounding | AP, Warehouse, Controller |
| Chính sách tồn kho | Negative inventory, lot/serial, shelf life | Inventory, Quality |
| Điều khoản | Payment terms, dunning interval, credit days | AP, AR, Treasury |
| Tài chính | Kỳ kế toán, tỷ giá, chart mapping, posting rule | Controller, Tax, Treasury |
| Thuế/chứng từ | Tax code, invoice type, numbering rule | Tax/Legal/Finance |
| Vận hành | SLA, retry limit, batch schedule, timeout | Process Owner, IT Operations |
| Tích hợp | Endpoint, message type, mapping version | Integration Owner |

Giá trị có thể thay đổi theo pháp nhân, loại giao dịch, nhóm hàng, tiền tệ hoặc ngày hiệu lực. Một con số duy nhất trong code thường không đủ mô tả các chiều này.

### 3.3. Giả định về môi trường và hệ thống ngoài

Không gắn cứng endpoint DEV/TEST/PROD, tenant ID, tên queue, email nhận thông báo, thư mục import, credential hoặc mã dịch vụ của đối tác. Các giá trị này cần được inject theo môi trường và quản lý bằng cơ chế bảo mật phù hợp.

## 4. Vì sao hard-code gây rủi ro?

### 4.1. Chi phí thay đổi tăng nhanh

Khi ngưỡng PO được gắn cứng trong nhiều extension, thay đổi từ 100 triệu lên 150 triệu có thể yêu cầu tìm kiếm nhiều repository, sửa từng chỗ, build nhiều package và kiểm thử nhiều luồng. Nếu một nơi bị bỏ sót, cùng một quy trình có thể cho kết quả khác nhau.

### 4.2. Tạo ra các nhánh logic khó duy trì

Ví dụ:

~~~text
if company == "C01":
    use approval flow A
else if company == "C02":
    use approval flow B
else if company == "C03":
    use approval flow C
~~~

Khi thêm C04, developer phải sửa và phát hành code. Sau nhiều lần mở rộng, các nhánh điều kiện trở thành một bản sao không chính thức của cấu trúc tổ chức và chính sách nghiệp vụ.

### 4.3. Dữ liệu lịch sử có thể bị diễn giải sai

Nếu extension đọc ngưỡng hiện tại để đánh giá một giao dịch cũ, kết quả kiểm toán có thể khác với chính sách tại thời điểm giao dịch phát sinh. Cần lưu effective date hoặc tham chiếu phiên bản quyết định để giải thích đúng lịch sử.

### 4.4. Làm suy yếu bảo mật và phân tách nhiệm vụ

Gắn cứng user ID hoặc approver cụ thể khiến luồng duyệt không tự cập nhật khi nhân sự thay đổi. Gắn cứng company code trong điều kiện truy vấn còn có thể làm lộ dữ liệu của pháp nhân khác hoặc bỏ sót dữ liệu cần xử lý.

### 4.5. Khó tái sử dụng và triển khai nhiều pháp nhân

Extension dùng được cho pháp nhân đầu tiên có thể không phù hợp với pháp nhân thứ hai vì khác currency, tax, calendar, chart of accounts, warehouse hoặc approval policy. Nếu cấu trúc tổ chức nằm trong code, mỗi pháp nhân dễ trở thành một nhánh sản phẩm riêng.

### 4.6. Tăng rủi ro khi nâng cấp ERP

Khi nâng phiên bản nền tảng, các nhánh tùy chỉnh gắn với cấu trúc cũ có thể không còn đúng. Đội triển khai phải phân tích lại từng điều kiện và kiểm thử lại. Cấu hình hóa có quản trị giúp tách thay đổi chính sách khỏi thay đổi nền tảng.

## 5. Phân biệt logic ổn định và giá trị có thể thay đổi

Không phải mọi literal trong code đều là hard-code xấu. Một số giá trị là hằng số kỹ thuật hoặc chuẩn giao thức ổn định, ví dụ số phiên bản định dạng cố định trong parser hoặc tên trường bắt buộc của API contract. Cần đánh giá khả năng thay đổi và quyền sở hữu trước khi chọn nơi lưu.

| Nội dung | Thường phù hợp ở đâu | Ví dụ |
|---|---|---|
| Thuật toán/logic tổng quát | Source code | Tính tổng dòng, kiểm tra cấu trúc thông điệp |
| Quy tắc giao thức ổn định | Code/schema được version | Tên field theo API contract đã công bố |
| Mã pháp nhân/kho/phòng ban | Master/organization data | C01, WH-HN, CC-410 |
| Ngưỡng nghiệp vụ | Parameter/rule configuration | PO approval threshold |
| Quan hệ người duyệt | Role/organization/workflow data | Manager theo hierarchy hiện hành |
| Tỷ giá/thuế/lịch | Reference/configuration data | Rate type, tax code, fiscal calendar |
| Endpoint/credential | Environment configuration/secret vault | API URL, token reference |
| Nội dung hiển thị | Localization/resource bundle | Nhãn tiếng Việt, tiếng Anh |
| Mapping hệ thống ngoài | Integration configuration | External warehouse code ↔ ERP warehouse ID |

### 5.1. Câu hỏi quyết định

Trước khi đặt một giá trị trong code, hãy hỏi:

1. Giá trị có thể đổi khi doanh nghiệp mở thêm đơn vị, đổi chính sách hoặc thay đối tác không?
2. Ai có thẩm quyền quyết định giá trị: developer hay process/data owner?
3. Giá trị có khác theo pháp nhân, địa điểm, loại giao dịch hoặc ngày hiệu lực không?
4. Có cần người nghiệp vụ thay đổi mà không phát hành code không?
5. Có cần lưu lịch sử và giải thích giao dịch cũ theo giá trị tại thời điểm đó không?
6. Giá trị có nhạy cảm hoặc phụ thuộc môi trường không?

Nếu câu trả lời cho một trong các câu hỏi trên là có, cần xem xét đưa giá trị ra cấu hình hoặc dữ liệu được quản trị.

## 6. Mô hình hóa cấu trúc tổ chức bằng dữ liệu

### 6.1. Dùng ID ổn định thay cho tên hiển thị

Tên phòng ban hoặc kho có thể đổi, được dịch hoặc trùng giữa các pháp nhân. Logic không nên phụ thuộc chuỗi tên hiển thị.

Ví dụ mô hình:

~~~text
OrganizationUnit
  organization_id: ORG-0042
  organization_type: LEGAL_ENTITY
  code: C01
  display_name: Minh Phat Trading Co.
  parent_organization_id: GROUP-01
  effective_from: 2027-01-01
  effective_to: null
  status: ACTIVE

OrganizationUnit
  organization_id: ORG-0075
  organization_type: WAREHOUSE
  code: WH-HN
  display_name: Hanoi Distribution Warehouse
  parent_organization_id: ORG-0042
  effective_from: 2027-01-01
  effective_to: null
  status: ACTIVE
~~~

Các mã và tên trên là dữ liệu giả định. Trong hệ thống thật, ID phải được sinh và quản trị theo quy tắc master data. Không tái sử dụng ID của đơn vị đã đóng cho một đơn vị mới.

### 6.2. Mô hình quan hệ có hiệu lực

Một bảng quan hệ tổ chức nên có:

- Relationship ID.
- Parent organization ID.
- Child organization ID.
- Relationship type.
- Effective from/effective to.
- Status.
- Source/approval ID.

Ví dụ, kho WH-HN thuộc pháp nhân C01 từ đầu năm. Nếu kho được chuyển sang pháp nhân C02, cần kết thúc quan hệ cũ và tạo quan hệ mới có ngày hiệu lực. Không sửa ngược dữ liệu cũ khiến giao dịch lịch sử bị hiểu như thể kho luôn thuộc C02.

### 6.3. Không suy luận cấu trúc từ mã hoặc tên

Tránh logic như:

- Mã bắt đầu bằng VN thì coi là pháp nhân Việt Nam.
- Tên kho chứa chữ HN thì mặc định thuộc miền Bắc.
- Cost center có tiền tố 4 thì coi là phòng ban Finance.
- Email người dùng chứa chuỗi procurement thì tự cấp quyền Buyer.

Các quy tắc này dễ sai khi mã được đổi, có ngoại lệ hoặc nhiều đơn vị dùng cùng cách đặt tên. Nếu cần phân loại, dùng thuộc tính có định nghĩa, owner và ngày hiệu lực.

## 7. Thay hard-code bằng tham số có cấu trúc

### 7.1. Parameter registry

Một tham số được quản trị cần có tối thiểu:

| Trường | Mục đích |
|---|---|
| Parameter ID | Định danh ổn định |
| Parameter name | Tên nghiệp vụ |
| Data type | Boolean, integer, decimal, date, text, lookup |
| Value | Giá trị được duyệt |
| Unit/basis | Tiền tệ, %, ngày, dòng/tổng chứng từ |
| Scope type/ID | Global, legal entity, BU, warehouse, transaction type |
| Effective from/to | Khoảng hiệu lực |
| Owner/confirmer/approver | Trách nhiệm và phê duyệt |
| Source/decision ID | Chính sách hoặc quyết định gốc |
| Version/status | Version và trạng thái |
| Test IDs | Ca kiểm thử liên quan |

### 7.2. Ví dụ tham số theo phạm vi

~~~yaml
parameter_id: P2P.PO_APPROVAL_THRESHOLD
data_type: decimal
unit: VND
scope:
  type: LEGAL_ENTITY
  id: C01
value: 100000000
effective_from: 2027-01-01
effective_to: null
source_id: FIN-POL-07
owner_role: PROCUREMENT_PROCESS_OWNER
approval_status: APPROVED
~~~

Đây là ví dụ cấu trúc dữ liệu, không phải schema chuẩn của một ERP cụ thể. Hệ thống cần xác thực kiểu dữ liệu, scope, đơn vị, quyền sửa và khoảng hiệu lực trước khi sử dụng.

### 7.3. Không chỉ đưa con số ra ngoài code

Một cấu hình chỉ có key/value vẫn chưa đủ nếu không xác định:

- Key có duy nhất trong phạm vi nào?
- Nếu không tìm thấy giá trị thì hệ thống làm gì?
- Nếu có hai giá trị cùng hiệu lực thì chọn giá trị nào?
- Người dùng nào được sửa?
- Thay đổi có áp dụng ngay cho giao dịch đang mở không?
- Cần test nào sau khi đổi?

Thiết kế phải quy định rõ các trường hợp thiếu, trùng, hết hiệu lực hoặc không hợp lệ. Không để hệ thống tự lấy một giá trị mặc định không rõ nguồn.

## 8. Phân cấp cấu hình và quy tắc phân giải giá trị

### 8.1. Scope hierarchy

Một tham số có thể được cấu hình ở nhiều cấp:

~~~text
Global
  -> Legal Entity
      -> Business Unit
          -> Site / Warehouse
              -> Transaction Type
~~~

Ví dụ, group policy đặt nguyên tắc PO cần duyệt độc lập; C01 quy định ngưỡng theo VND; nhóm mua nguyên vật liệu có quy tắc bổ sung; một kho có lịch nhận hàng riêng.

Không giả định cấp cụ thể nào luôn ghi đè cấp khác. Quy tắc precedence phải được định nghĩa và kiểm thử. Một số chính sách global là bất biến đối với cấp dưới; một số tham số cho phép override trong giới hạn; một số chỉ có giá trị tại một scope.

### 8.2. Quy trình phân giải

Một resolver có thể hoạt động theo trình tự:

1. Xác định context giao dịch: pháp nhân, BU, site/kho, loại giao dịch, ngày hiệu lực.
2. Tìm tham số ở scope cụ thể nhất được chính sách cho phép.
3. Nếu không có, tìm cấp kế thừa tiếp theo.
4. Bỏ qua giá trị đã hết hiệu lực hoặc chưa đến ngày hiệu lực.
5. Kiểm tra không có xung đột nhiều giá trị cùng mức ưu tiên.
6. Nếu không tìm thấy giá trị hợp lệ, dừng an toàn hoặc chuyển xử lý ngoại lệ theo loại tham số.
7. Ghi lại Parameter ID, version và value source dùng cho giao dịch.

### 8.3. Ví dụ pseudocode

~~~text
function resolveParameter(parameterId, transactionContext, effectiveDate):
    candidates = loadApprovedValues(parameterId)
    candidates = filterByEffectiveDate(candidates, effectiveDate)
    candidates = filterByAllowedScope(candidates, transactionContext)
    candidates = sortByConfiguredPrecedence(candidates)

    if candidates is empty:
        raise ConfigurationMissing(parameterId)

    if topCandidatesHaveSamePriority(candidates):
        raise ConfigurationConflict(parameterId)

    return selectedValueWithSourceAndVersion(candidates[0])
~~~

Đây là pseudocode giải thích nguyên tắc. Cách triển khai thực tế phụ thuộc API/configuration framework của ERP. Với tham số kiểm soát tài chính, mặc định an toàn thường là **không cho giao dịch tiếp tục** khi thiếu hoặc xung đột cấu hình; không tự chọn giá trị tùy tiện.

## 9. Quản lý ngày hiệu lực và lịch sử thay đổi

### 9.1. Vì sao cần effective dating?

Một tham số có thể thay đổi theo thời gian. Ví dụ ngưỡng PO của C01 là 100 triệu đến hết tháng 3, sau đó đổi thành 150 triệu từ đầu tháng 4. Nếu chỉ lưu giá trị hiện tại, hệ thống và kiểm toán không thể giải thích tại sao một PO cũ được duyệt theo ngưỡng khác.

Mỗi bản ghi nên có:

- Effective from.
- Effective to hoặc trạng thái không có ngày kết thúc.
- Version/decision ID.
- Người phê duyệt và ngày phê duyệt.
- Ngày ghi nhận thay đổi (recorded at).
- Lý do và bằng chứng.

### 9.2. Ví dụ lịch sử tham số

| Parameter ID | Scope | Value | Effective from | Effective to | Decision |
|---|---|---:|---|---|---|
| P2P.PO_APPROVAL_THRESHOLD | C01 | 100.000.000 VND | 2027-01-01 | 2027-03-31 | DEC-014 |
| P2P.PO_APPROVAL_THRESHOLD | C01 | 150.000.000 VND | 2027-04-01 | — | DEC-022 |

Khoảng hiệu lực không nên chồng lấn cho cùng một parameter/scope/priority nếu chính sách không cho phép. Kiểm tra ngày bắt đầu và kết thúc, timezone nếu có thời điểm trong ngày, và giao dịch đang mở khi chính sách đổi.

### 9.3. Thay đổi có áp dụng cho giao dịch đang mở?

Đây là quyết định nghiệp vụ, không phải mặc định kỹ thuật. Cần xác định:

- Giao dịch tạo trước ngày hiệu lực nhưng chưa duyệt xong dùng rule cũ hay mới?
- Giao dịch đã duyệt nhưng được sửa sau ngày hiệu lực có phải duyệt lại?
- Hợp đồng hoặc PO nhiều đợt giao hàng có giữ điều kiện cũ không?
- Một invoice nhận sau ngày hiệu lực nhưng liên quan PO cũ áp dụng tolerance nào?
- Báo cáo lịch sử lấy tham số tại ngày giao dịch hay tham số hiện hành?

Quyết định phải được ghi trong Decision Log và kiểm thử bằng giao dịch tạo trước, tại và sau ngày hiệu lực.

## 10. Thay hard-code người dùng và tuyến phê duyệt

### 10.1. Không gắn user ID cụ thể vào logic

Tránh viết quy tắc kiểu:

~~~text
if purchaseOrder.amount >= threshold:
    approver = "USER_1024"
~~~

Người dùng có thể nghỉ việc, đổi chức danh hoặc chuyển đơn vị. Thay vào đó, quy trình nên tham chiếu:

- Role hoặc approval authority.
- Organization hierarchy có hiệu lực.
- Hạn mức theo vai trò/pháp nhân.
- Quy tắc ủy quyền và thời hạn.
- Quy trình xử lý khi không tìm thấy approver hợp lệ.

Ví dụ, PO của cost center thuộc C01 được gửi tới người quản lý có thẩm quyền trong hierarchy hiện hành, sau đó tới cấp phê duyệt bổ sung nếu tổng giá trị vượt ngưỡng.

### 10.2. Tách định nghĩa role và assignment

| Thành phần | Nội dung |
|---|---|
| Role definition | Các quyền chức năng mà vai trò được phép thực hiện |
| Role assignment | Người nào được gán role nào, ở phạm vi nào |
| Approval authority | Hạn mức và loại giao dịch người đó có thể duyệt |
| Organization relationship | Người dùng thuộc đơn vị/pháp nhân nào và quan hệ báo cáo |
| Delegation | Người thay thế, phạm vi, thời hạn và quyền được ủy quyền |

Không dùng tên phòng ban hoặc email làm cơ sở duy nhất để cấp quyền. Việc gán role cần dựa trên identity đã xác thực, quan hệ tổ chức và chính sách truy cập.

### 10.3. Kiểm soát SoD

Thay hard-code approver bằng role không tự động bảo đảm an toàn. Cần kiểm tra:

- Người tạo PO có thể tự duyệt không?
- Người sửa tài khoản ngân hàng nhà cung cấp có thể duyệt thay đổi đó không?
- Người nhập invoice có thể tự duyệt invoice exception không?
- Người có quyền quản trị cấu hình có thể tự triển khai thay đổi lên PROD không?
- Ủy quyền có vượt hạn mức hoặc kéo dài quá ngày hiệu lực không?

Các kiểm soát SoD phải được thể hiện trong role catalog, approval matrix, test case và audit log.

## 11. Kiến trúc mở rộng theo hướng cấu hình hóa

### 11.1. Tách logic, policy và dữ liệu

Một kiến trúc tham khảo:

~~~text
ERP Transaction / Extension Entry Point
              |
              v
       Context Resolver
   (entity, BU, site, type, date)
              |
              v
       Configuration Service
   (parameter, rule, effective date)
              |
              v
       Policy / Rule Evaluation
   (approval, tolerance, eligibility)
              |
              v
       ERP Business API / Workflow
              |
              v
       Audit and Decision Trace
~~~

Trong mô hình này:

- Extension chịu trách nhiệm điều phối logic ổn định.
- Context Resolver xác định pháp nhân, đơn vị, kho, loại giao dịch và ngày hiệu lực.
- Configuration Service trả về giá trị đã duyệt, đúng scope và version.
- Policy/Rule Evaluation áp dụng quy tắc và trả kết quả có giải thích.
- ERP API/Workflow thực hiện giao dịch và kiểm soát quyền.
- Audit lưu tham số, phiên bản, context và quyết định đã sử dụng.

Không phải ERP nào cũng có Configuration Service độc lập. Có thể dùng bảng cấu hình, workflow engine, business rule engine hoặc cơ chế parameter chuẩn của sản phẩm. Điều quan trọng là **một nguồn chuẩn, quyền quản trị rõ và hành vi nhất quán**.

### 11.2. Pattern phù hợp

| Pattern | Khi phù hợp | Lưu ý |
|---|---|---|
| Configuration table | Tham số có kiểu và scope rõ | Có validation, effective date, audit và cache policy |
| Metadata-driven design | Trường, form, mapping hoặc workflow thay đổi theo cấu trúc dữ liệu | Metadata phải có schema, version và owner |
| Rule engine | Nhiều điều kiện nghiệp vụ, có thể thay đổi thường xuyên | Có thứ tự ưu tiên, giải thích kết quả và regression |
| Reference data service | Nhiều hệ thống cần cùng danh mục/mã chuẩn | Có source of truth, ID và đồng bộ |
| Organization service/hierarchy | Quy tắc theo pháp nhân, đơn vị và quan hệ báo cáo | Quản lý quan hệ theo thời gian |
| Environment variables/secret vault | Endpoint, credential, runtime setting | Không dùng để lưu chính sách nghiệp vụ phức tạp |
| Feature flags | Bật/tắt chức năng theo môi trường hoặc đơn vị | Có owner, thời hạn, cleanup và kiểm soát truy cập |

Không chọn một pattern chỉ vì công nghệ đang có sẵn. Đánh giá độ phức tạp, khả năng audit, performance, vận hành và năng lực hỗ trợ trước khi thiết kế.

### 11.3. Cấu hình cần được kiểm tra như dữ liệu có schema

Một parameter record cần validation:

- Parameter ID tồn tại trong catalog.
- Data type và unit hợp lệ.
- Scope ID tồn tại và đang có hiệu lực.
- Giá trị nằm trong miền cho phép.
- Effective period không xung đột.
- Owner/approver có thẩm quyền.
- Dependency đã sẵn sàng.
- Version và decision ID có thể truy vết.

Nếu cấu hình được lưu dưới JSON/YAML, cần schema validation và version migration. Không cho phép một file cấu hình sai kiểu hoặc thiếu trường quan trọng được nạp vào PROD.

## 12. Quản lý cache, đồng bộ và tính nhất quán

Khi tham số được đưa ra khỏi code, extension cần đọc dữ liệu cấu hình. Nếu cấu hình được cache hoặc đồng bộ nhiều nơi, thay đổi có thể không có hiệu lực đồng thời.

### 12.1. Câu hỏi cần giải quyết

- Giá trị được đọc mỗi giao dịch, theo request hay cache theo thời gian?
- Cache hết hạn khi nào và ai có quyền invalidate?
- Khi configuration service không khả dụng, hệ thống tiếp tục với giá trị cũ hay dừng?
- Có thể triển khai cấu hình mới trước khi extension mới được phát hành không?
- Hai extension version khác nhau có hiểu cùng schema cấu hình không?
- Khi thay đổi tham số, giao dịch đang chạy dùng snapshot nào?

### 12.2. Nguyên tắc an toàn

- Cấu hình trọng yếu có version và effective date.
- Ghi lại version tham số đã dùng cho quyết định giao dịch.
- Cache có TTL, invalidation và giám sát.
- Có kiểm tra tương thích giữa consumer và schema cấu hình.
- Không fallback im lặng sang một giá trị mặc định chưa được duyệt.
- Nếu không đọc được tham số kiểm soát tài chính hoặc quyền, dừng giao dịch hoặc chuyển ngoại lệ theo chính sách.
- Với tham số ít rủi ro, fallback chỉ được phép khi đã xác định rõ giá trị, owner và điều kiện sử dụng.

Không phải mọi tham số đều cần cùng một mức sẵn sàng. Một nhãn hiển thị có thể dùng giá trị mặc định; ngưỡng duyệt thanh toán hoặc điều kiện ghi sổ cần fail-safe rõ ràng.

## 13. Tích hợp và mapping không gắn cứng

### 13.1. Tách mã nội bộ và mã hệ thống ngoài

Không giả định mã kho, mã nhà cung cấp hoặc mã hàng của đối tác luôn giống mã ERP. Dùng bảng mapping có owner và ngày hiệu lực:

| Mapping ID | Source system | External code | ERP object | ERP ID | Effective from |
|---|---|---|---|---|---|
| MAP-WMS-001 | WMS | HN-01 | Warehouse | WH-HN | 2027-01-01 |
| MAP-WMS-002 | WMS | BD-02 | Warehouse | WH-BD | 2027-01-01 |
| MAP-CRM-010 | CRM | CUST-778 | Customer | CUST-100 | 2027-01-01 |

Đây là dữ liệu minh họa. Cần xử lý mapping không tìm thấy, mapping trùng, mapping hết hiệu lực và thay đổi mã từ hệ thống nguồn.

### 13.2. Contract và schema version

Các thành phần tích hợp nên dùng API contract/schema có version. Không gắn cứng URL hoặc mã đối tác trong code. Tách:

- Contract version và payload schema.
- Environment endpoint.
- Authentication/secret reference.
- External-to-ERP mapping.
- Retry, timeout, idempotency và error handling.
- Monitoring, reconciliation và owner hai đầu.

Khi đối tác đổi mã kho hoặc thay payload, cập nhật mapping/contract có kiểm soát và chạy regression. Không sửa điều kiện rải rác trong nhiều adapter mà không có inventory.

## 14. Localization và nhiều pháp nhân

Hard-code thường gây vấn đề lớn khi ERP triển khai nhiều quốc gia hoặc pháp nhân. Không gắn cứng:

- Tax code hoặc tax rate.
- Currency và precision.
- Fiscal calendar, timezone và holiday calendar.
- Number/date format, ngôn ngữ và chứng từ.
- Local chart of accounts và mapping group chart.
- Bank format, payment method và numbering rule.
- Quy tắc lưu trữ hoặc xử lý dữ liệu cá nhân.

Các giá trị này cần cấu hình theo pháp nhân/locale và có owner chuyên môn. Tuy nhiên, không phải mọi khác biệt đều nên được cho phép. Global core vẫn có thể quy định định nghĩa dữ liệu, nguyên tắc kiểm soát, quy trình phê duyệt và báo cáo tập đoàn.

Một extension tốt nhận context pháp nhân và locale từ nguồn chuẩn, sau đó lấy bộ tham số đã được phê duyệt. Nó không tự suy đoán quốc gia từ tiền tố mã hoặc tên hiển thị.

## 15. Kiểm soát bảo mật và quyền quản trị cấu hình

Đưa giá trị ra khỏi code không có nghĩa mọi người dùng đều được phép sửa. Cấu hình có thể điều khiển thanh toán, thuế, tồn kho, dữ liệu và quyền truy cập nên cần quản trị như tài sản quan trọng.

### 15.1. Phân tách vai trò

| Vai trò | Quyền/trách nhiệm |
|---|---|
| Business requester | Đề xuất thay đổi và nêu lý do |
| Parameter owner | Chịu trách nhiệm nội dung và phạm vi |
| Confirmer | Xác nhận nghiệp vụ/chính sách |
| Approver | Phê duyệt theo thẩm quyền |
| Configurator | Thực hiện thay đổi trong môi trường được phép |
| Release manager | Kiểm tra package, baseline và promote |
| Auditor/Control | Rà soát lịch sử và bằng chứng độc lập |

### 15.2. Kiểm soát bắt buộc

- Role-based access cho xem, đề xuất, sửa, duyệt và triển khai cấu hình.
- SoD giữa người đề xuất, người phê duyệt và người thực hiện ở các thay đổi trọng yếu.
- Audit trail ghi giá trị cũ/mới, người, thời điểm, lý do và Change ID.
- Phê duyệt nhiều cấp khi thay đổi hạn mức, tax, posting, quyền hoặc scope dữ liệu.
- Không lưu credential trong parameter table hoặc repository.
- Review quyền quản trị cấu hình định kỳ và thu hồi quyền khi nhân sự chuyển vai trò.
- Cảnh báo khi có thay đổi ngoài change window hoặc khác baseline.

Không để developer tự sửa trực tiếp giá trị PROD rồi chỉ cập nhật file cấu hình sau đó. Trường hợp emergency phải có phê duyệt, log, kiểm tra hậu kỳ và đồng bộ baseline.

## 16. Kiểm thử để chứng minh không còn phụ thuộc vào giá trị gắn cứng

Kiểm thử không chỉ chứng minh một cấu hình hoạt động ở pháp nhân hiện tại. Cần chứng minh extension xử lý được **nhiều scope, nhiều giá trị và thay đổi có kiểm soát** mà không phải sửa code.

### 16.1. Các nhóm kiểm thử

| Nhóm test | Mục tiêu | Ví dụ |
|---|---|---|
| Positive | Giá trị hợp lệ được áp dụng đúng | C01 dùng ngưỡng đã duyệt |
| Negative | Giá trị thiếu/sai bị xử lý an toàn | Parameter không tồn tại, scope không hợp lệ |
| Boundary | Đúng dấu biên và đơn vị tính | Dưới, bằng, trên ngưỡng PO |
| Scope | Không lấy nhầm cấu hình của đơn vị khác | C01 không nhận threshold C02 |
| Effective date | Dùng đúng phiên bản tại thời điểm giao dịch | Giao dịch trước/sau ngày đổi chính sách |
| Hierarchy | Kế thừa và override theo quy tắc | Global → legal entity → warehouse |
| Conflict | Phát hiện nhiều giá trị cùng ưu tiên | Hai bản ghi cùng scope và ngày hiệu lực |
| Security | Chỉ người có quyền được xem/sửa/duyệt | Configurator không tự phê duyệt |
| Cache/consistency | Thay đổi có hiệu lực đúng thời điểm | Invalidate cache, consumer đồng bộ |
| Compatibility | Package cũ/mới hiểu đúng schema | Config schema version tương thích |
| Integration | Mapping ngoài/ERP được áp dụng đúng | Mã kho WMS được map theo bảng |
| Regression | Luồng hiện có không bị ảnh hưởng | P2P/O2C/GL vẫn đúng sau đổi tham số |

### 16.2. Bộ test tối thiểu cho tham số ngưỡng PO

Giả sử C01 có ngưỡng 100 triệu VND và C02 có ngưỡng 150 triệu VND:

| Test ID | Context/Input | Kết quả mong đợi |
|---|---|---|
| CFG-PO-01 | C01, PO 99.999.999 VND | Áp dụng nhánh dưới ngưỡng C01 |
| CFG-PO-02 | C01, PO 100.000.000 VND | Áp dụng đúng dấu biên theo policy |
| CFG-PO-03 | C01, PO 100.000.001 VND | Yêu cầu cấp duyệt bổ sung |
| CFG-PO-04 | C02, PO 120.000.000 VND | Không dùng ngưỡng C01; áp dụng rule C02 |
| CFG-PO-05 | C03 chưa có cấu hình | Dừng an toàn/chuyển xử lý cấu hình thiếu |
| CFG-PO-06 | C01 có hai giá trị cùng ưu tiên, cùng hiệu lực | Báo conflict, không tự chọn ngẫu nhiên |
| CFG-PO-07 | Giao dịch ngày trước khi ngưỡng mới có hiệu lực | Dùng phiên bản hiệu lực tại ngày giao dịch theo policy |
| CFG-PO-08 | User không có quyền sửa threshold | Bị từ chối và ghi audit |

### 16.3. Test thay đổi cấu trúc tổ chức

| Test ID | Thay đổi | Kết quả mong đợi |
|---|---|---|
| ORG-01 | Thêm pháp nhân C03 và cấu hình được duyệt | Extension dùng được cho C03 mà không sửa code |
| ORG-02 | Đổi tên hiển thị phòng ban nhưng giữ ID | Logic và quyền vẫn tham chiếu đúng ID |
| ORG-03 | Kết thúc quan hệ kho với C01 và gắn vào C02 từ ngày mới | Giao dịch lịch sử giữ quan hệ cũ; giao dịch mới dùng quan hệ mới |
| ORG-04 | Đơn vị hết hiệu lực | Không tạo giao dịch mới trái chính sách |
| ORG-05 | User chuyển từ C01 sang C02 | Quyền cũ được thu hồi/cập nhật theo effective date |
| ORG-06 | Người duyệt nghỉ việc hoặc không có người thay thế | Workflow chuyển escalation/exception đã định nghĩa, không gửi tới user ID cũ |

### 16.4. Test tích hợp và vận hành

- Mã kho bên WMS không có mapping: thông điệp vào error queue, không tự gán kho mặc định.
- Mapping đã hết hiệu lực: từ chối hoặc xử lý theo quy tắc chuyển đổi được duyệt.
- Configuration service mất kết nối: tham số trọng yếu fail-safe; cảnh báo được tạo.
- Cache còn giá trị cũ sau thay đổi: hệ thống phát hiện version mismatch hoặc chờ hiệu lực đã định nghĩa.
- Một package mới yêu cầu schema config version cao hơn: pipeline chặn promote nếu môi trường chưa tương thích.
- Thay đổi endpoint PROD không được xuất hiện trong DEV/UAT.

### 16.5. Bằng chứng cần lưu

Mỗi test cần ghi context pháp nhân, loại giao dịch, ngày hiệu lực, user/role, parameter ID/version, input, expected/actual, transaction ID, log và người xác nhận. Không chỉ lưu ảnh chụp một màn hình kết quả cuối.

## 17. Migration khi loại bỏ hard-code

Loại bỏ hard-code khỏi extension đang vận hành là một thay đổi có rủi ro. Không nên chỉ thay literal bằng truy vấn cấu hình mà không có kế hoạch dữ liệu, fallback và kiểm thử.

### 17.1. Các bước migration

1. **Inventory:** tìm các literal liên quan organization, user, threshold, tax, currency, calendar, warehouse và endpoint trong source/config/report/interface.
2. **Classify:** phân biệt constant kỹ thuật ổn định, dữ liệu chủ, tham số nghiệp vụ, secret và environment setting.
3. **Identify owner:** xác định ai chịu trách nhiệm từng giá trị và nguồn chuẩn hiện tại.
4. **Define schema:** thiết kế Parameter ID, data type, scope, effective date, version, validation và access.
5. **Extract current values:** lấy giá trị đang dùng ở từng môi trường/pháp nhân; ghi nguồn và sai khác.
6. **Resolve conflicts:** xử lý giá trị trùng, thiếu, lỗi thời hoặc khác nhau ngoài phê duyệt.
7. **Load configuration:** nạp dữ liệu đã duyệt vào môi trường thử; không tự động coi giá trị cũ là giá trị đúng.
8. **Refactor extension:** chuyển sang resolver/config service hoặc cơ chế chuẩn của ERP.
9. **Parallel compare:** chạy logic cũ và mới trên dữ liệu kiểm thử để so sánh quyết định, không phát sinh giao dịch thật trùng.
10. **SIT/UAT/regression:** kiểm tra scope, biên, ngày hiệu lực, quyền, tích hợp và luồng đầu cuối.
11. **Cutover:** chốt version, backup, rollout, giám sát và điều kiện quay lui/forward-fix.
12. **Remove obsolete paths:** sau khi ổn định, xóa nhánh code cũ và cập nhật tài liệu.

### 17.2. Không duy trì fallback bí mật

Một anti-pattern phổ biến là:

~~~text
value = readConfiguration(parameterId)
if value is missing:
    value = 100000000
~~~

Nếu giá trị 100 triệu không còn là chính sách đúng, fallback này âm thầm đưa hard-code trở lại. Nếu cần fallback, phải là quyết định được phê duyệt, có scope, thời hạn, owner, log và cảnh báo. Với tham số trọng yếu, thiếu cấu hình thường phải dừng giao dịch thay vì tự dùng giá trị cũ.

### 17.3. Cutover và đối soát

Trước khi chuyển sang cơ chế mới:

- Đối chiếu giá trị cấu hình cũ với register đã duyệt.
- So sánh kết quả resolver mới với logic cũ trên tập dữ liệu đại diện.
- Xác nhận mọi pháp nhân/kho/loại giao dịch đều có cấu hình hợp lệ.
- Kiểm tra ngày hiệu lực và giao dịch đang mở.
- Kiểm tra quyền sửa, phê duyệt và audit.
- Đảm bảo endpoint/secret không bị đưa vào data migration hoặc log.
- Có phương án quay lại package trước hoặc forward-fix, tùy schema/data compatibility.

Không xóa bảng cấu hình cũ hoặc nhánh logic cũ trước khi đối soát, sign-off và xác nhận không còn consumer sử dụng.

## 18. Tình huống thực hành: mở thêm pháp nhân và thay đổi ngưỡng PO

> **Tình huống giả định:** Tập đoàn Minh Phát có hai pháp nhân C01 và C02, mỗi pháp nhân có kho riêng. Extension AP/P2P ban đầu được phát triển cho C01. Trong năm tiếp theo, tập đoàn thành lập C03, thay đổi hạn mức PO và điều chuyển một kho từ C01 sang C02. Các mã, số tiền và ngày dưới đây là dữ liệu học tập.

### 18.1. Hiện trạng có hard-code

Extension hiện tại:

- Chỉ nhận company code C01.
- Dùng một ngưỡng PO 100 triệu VND trong code.
- Chuyển mọi PO vượt ngưỡng tới user ID USER-100.
- Mapping kho WMS sang ERP được viết trực tiếp trong adapter.
- Tax code mặc định được gắn trong hàm tạo invoice.

Khi thêm C03, nhóm dự án phải sửa code và build lại. Khi USER-100 nghỉ việc, PO bị kẹt. Khi kho chuyển pháp nhân, báo cáo và quyền truy cập có thể vẫn gán theo cấu trúc cũ.

### 18.2. Thiết kế sau refactor

| Đối tượng | Nguồn chuẩn mới | Scope/thuộc tính |
|---|---|---|
| Pháp nhân và kho | Organization master | Organization ID, parent, type, effective date |
| Ngưỡng PO | Parameter registry | Parameter ID, legal entity, currency, basis, value, effective date |
| Người duyệt | Role + approval hierarchy | Role, organization scope, authority, delegation |
| Mapping kho WMS | Integration mapping | Source system, external warehouse code, ERP warehouse ID, validity |
| Tax code | Tax/reference configuration | Pháp nhân, transaction type, effective date, tax owner |

Extension chỉ gọi resolver theo context giao dịch. Không có nhánh riêng cho C01/C02/C03 trong source.

### 18.3. Dữ liệu tham số sau khi chuyển

| Parameter ID | Legal entity | Value | Effective from | Source |
|---|---|---:|---|---|
| P2P.PO_APPROVAL_THRESHOLD | C01 | 100.000.000 VND | 2027-01-01 | DEC-014 |
| P2P.PO_APPROVAL_THRESHOLD | C02 | 150.000.000 VND | 2027-01-01 | DEC-015 |
| P2P.PO_APPROVAL_THRESHOLD | C03 | 120.000.000 VND | 2027-04-01 | DEC-028 |

Các giá trị phải có confirmer/approver và policy source trong register đầy đủ. Bảng này chỉ tóm tắt cho tình huống.

### 18.4. Thay đổi quan hệ kho

Kho WH-02 ban đầu thuộc C01 đến hết ngày 31/03/2027. Từ ngày 01/04/2027, kho được chuyển sang C02:

| Relationship | Parent entity | Warehouse | Effective from | Effective to |
|---|---|---|---|---|
| REL-01 | C01 | WH-02 | 2027-01-01 | 2027-03-31 |
| REL-02 | C02 | WH-02 | 2027-04-01 | — |

Giao dịch trước ngày 01/04 phải giữ được quan hệ pháp nhân cũ để truy vết; giao dịch sau ngày hiệu lực dùng quan hệ mới. Cần đánh giá tồn kho, quyền, cost center, tài khoản, intercompany và báo cáo trước khi thay đổi.

### 18.5. Bộ test cho tình huống

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| MP-ORG-01 | Tạo PO cho C03 sau ngày hiệu lực | Extension xử lý theo cấu hình C03 mà không build riêng |
| MP-ORG-02 | Tạo PO C02 trị giá 130 triệu | Áp dụng ngưỡng C02 150 triệu, theo policy |
| MP-ORG-03 | Tạo PO C03 trị giá 125 triệu từ 01/04 | Chuyển duyệt theo ngưỡng C03 120 triệu |
| MP-ORG-04 | Truy vấn giao dịch WH-02 trước 01/04 | Báo cáo giữ quan hệ C01 theo lịch sử |
| MP-ORG-05 | Giao dịch WH-02 sau 01/04 | Pháp nhân C02 được xác định theo quan hệ mới |
| MP-ORG-06 | USER-100 không còn là approver | Workflow tìm người theo role/hierarchy mới |
| MP-ORG-07 | WMS gửi mã kho không có mapping | Vào error queue, không gán kho mặc định |
| MP-ORG-08 | C03 thiếu tax configuration | Chặn giao dịch liên quan hoặc chuyển ngoại lệ đã định nghĩa |

### 18.6. Quyết định triển khai

Chỉ triển khai sau khi:

- Organization master và quan hệ có ngày hiệu lực được duyệt.
- Parameter register có đủ C01/C02/C03 và không xung đột.
- Role/approval hierarchy và delegation đã được kiểm thử.
- Mapping WMS và tax configuration đã được xác nhận.
- SIT/UAT có test âm tính, biên, scope và lịch sử.
- Dữ liệu tồn kho, giao dịch mở và báo cáo được đối soát.
- Có release plan, rollback/forward-fix, người trực và sign-off.

## 19. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Thay literal bằng một bảng key/value không có scope | Giá trị vẫn sai khi nhiều pháp nhân | Scope ID, precedence và effective date |
| Dùng tên hiển thị làm khóa | Đổi tên hoặc dịch tên làm hỏng logic | Dùng ID ổn định và thuộc tính có định nghĩa |
| Gắn cứng user ID approver | Workflow kẹt khi nhân sự thay đổi | Role, hierarchy, authority và delegation |
| Dùng một ngưỡng cho mọi giao dịch | Sai chính sách theo loại mua/pháp nhân | Parameter theo scope và basis |
| Không quản lý effective date | Giao dịch lịch sử dùng sai chính sách | Versioned/effective-dated configuration |
| Fallback về giá trị cũ khi thiếu cấu hình | Hard-code quay lại mà không ai biết | Fail-safe, exception và cảnh báo |
| Không kiểm tra xung đột cấu hình | Resolver chọn giá trị không xác định | Uniqueness và conflict validation |
| Cho nhiều nhóm tự sửa bảng tham số | Không rõ nguồn chuẩn và trách nhiệm | Owner, approval, access và audit |
| Không kiểm thử pháp nhân mới | Extension chỉ chạy ở đơn vị đầu tiên | Test thêm scope/organization mới |
| Không đánh giá cache | Một số node dùng giá trị cũ | Version, invalidation và monitoring |
| Mapping hệ thống ngoài nằm trong code | Đổi mã kho/đối tác phải build lại | Mapping table có owner và hiệu lực |
| Xóa logic cũ quá sớm | Khó phục hồi khi migration lỗi | Parallel compare, sign-off và cleanup theo giai đoạn |

## 20. Checklist rà soát extension trước khi phát hành

- [ ] Đã tìm và phân loại hard-code liên quan pháp nhân, BU, phòng ban, kho, user, hạn mức, thuế, tiền tệ và endpoint.
- [ ] Logic ổn định được phân biệt với dữ liệu tổ chức và tham số có thể thay đổi.
- [ ] Extension dùng ID ổn định, không phụ thuộc tên hiển thị hoặc tiền tố mã.
- [ ] Organization hierarchy và quan hệ có effective date được lấy từ nguồn chuẩn.
- [ ] Parameter registry có data type, unit/basis, scope, owner, approval, version và effective date.
- [ ] Quy tắc precedence, kế thừa, override và xử lý conflict đã được định nghĩa.
- [ ] Không có fallback bí mật về literal cũ cho tham số trọng yếu.
- [ ] Người duyệt được xác định bằng role/hierarchy và authority; có delegation được kiểm soát.
- [ ] SoD và quyền sửa/duyệt/triển khai cấu hình đã được kiểm tra.
- [ ] Configuration service/cache có version, invalidation và fail-safe.
- [ ] Mapping hệ thống ngoài có source code, ERP ID, owner và thời hạn hiệu lực.
- [ ] Localization, tax, currency, calendar và chart mapping không bị gắn cứng.
- [ ] Test có positive, negative, boundary, scope, effective date, conflict, security và regression.
- [ ] Đã kiểm thử thêm pháp nhân/kho mới mà không cần sửa code chỉ vì cấu trúc tổ chức mở rộng.
- [ ] Migration có inventory, conflict resolution, parallel compare và reconciliation.
- [ ] Audit trail ghi giá trị cũ/mới, người, thời điểm, lý do và version.
- [ ] Có release plan, backup/checkpoint, rollback/forward-fix và sign-off.

**Điểm cốt lõi:** Không hard-code cấu trúc tổ chức hoặc tham số có thể thay đổi giúp extension ERP tồn tại được qua nhiều pháp nhân, nhiều đợt tái cấu trúc và thay đổi chính sách. Muốn làm đúng, cần chuyển các giá trị đó thành **dữ liệu/cấu hình có ID, scope, owner, hiệu lực, phê duyệt và lịch sử**, đồng thời kiểm thử cách hệ thống xử lý khi cấu hình thiếu, xung đột hoặc thay đổi. Mã nguồn giữ logic ổn định; chính sách và dữ liệu biến động được quản trị theo quy trình của doanh nghiệp.
