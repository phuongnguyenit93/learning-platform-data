# Đánh giá xung đột nhiệm vụ theo phạm vi pháp nhân khi một người kiêm hai vai trò

## 1. Vì sao phải đánh giá xung đột nhiệm vụ theo pháp nhân?

Trong ERP, một người có thể được giao nhiều vai trò vì quy mô đội ngũ nhỏ, mô hình shared service, nhu cầu hỗ trợ nhiều công ty thành viên hoặc thay đổi nhân sự. Việc một người kiêm hai vai trò không tự động là sai. Rủi ro xuất hiện khi tổng quyền của người đó cho phép thực hiện các bước nghiệp vụ vốn phải được tách biệt, chẳng hạn vừa tạo nhà cung cấp vừa xử lý hóa đơn, vừa lập lệnh thanh toán vừa phê duyệt lệnh đó, hoặc vừa ghi nhận hàng vừa tự phê duyệt điều chỉnh tồn.

Đánh giá xung đột nhiệm vụ (Segregation of Duties, SoD) phải xét **một con người, toàn bộ quyền hiệu lực, phạm vi tổ chức và khả năng thực hiện các hành động nghiệp vụ có xung đột**. Trong mô hình nhiều công ty, phạm vi pháp nhân (legal entity/company code) đặc biệt quan trọng: cùng một vai trò có thể được cấp cho người dùng ở một công ty nhưng không được cấp ở công ty khác; quyền toàn tập đoàn hoặc quyền dùng chung lại có thể làm phát sinh rủi ro xuyên pháp nhân.

Trong dịch vụ **ERP_IMPLEMENTATION**, SoD là một phần của thiết kế quy trình, mô hình vai trò, phân quyền, kiểm soát nội bộ, kiểm thử và hỗ trợ vận hành. Nếu chỉ kiểm tra từng role riêng lẻ, doanh nghiệp có thể bỏ sót xung đột do một người được gán nhiều role. Nếu chỉ nhìn tên role mà không kiểm tra phạm vi pháp nhân, có thể tạo cảnh báo giả hoặc bỏ qua quyền toàn cục.

Mục tiêu là xác định:

- Người nào có thể thực hiện những hành động nào?
- Các hành động đó áp dụng cho pháp nhân, tổ chức mua, nhà máy, kho, ledger hoặc đối tượng nào?
- Hai vai trò có tạo ra quyền kết hợp cho phép một người khởi tạo và tự kiểm soát cùng giao dịch không?
- Xung đột là thực tế, tiềm ẩn, chỉ xảy ra trong một số điều kiện hay chỉ là cảnh báo do dữ liệu phân quyền chưa đầy đủ?
- Có thể loại bỏ xung đột bằng thiết kế role, giới hạn phạm vi hoặc tách người không?
- Nếu phải chấp nhận rủi ro còn lại, kiểm soát bù nào có thể phát hiện và ngăn hậu quả?

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt role conflict, user access, transaction conflict và vi phạm thực tế.
- Xác định phạm vi pháp nhân và các chiều tổ chức liên quan khi đánh giá SoD.
- Hợp nhất quyền trực tiếp, kế thừa, dẫn xuất, ủy quyền và quyền khẩn cấp của cùng một người.
- Dùng ma trận xung đột để đánh giá hai vai trò hoặc nhiều vai trò kết hợp.
- Phân biệt xung đột trong cùng pháp nhân với quyền hỗ trợ nhiều pháp nhân.
- Ưu tiên rủi ro, chọn cách xử lý và thiết kế kiểm soát bù có bằng chứng.
- Kiểm thử role, phạm vi, workflow, quyền API và tình huống nhân sự thay đổi.
- Duy trì SoD qua recertification, giám sát và quản lý ngoại lệ.

## 2. Khái niệm nền tảng

### 2.1. Person, account, role và permission

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Person/identity** | Con người hoặc danh tính chịu trách nhiệm | Nhân viên E017 |
| **User account** | Tài khoản đăng nhập vào ứng dụng | ERP_E017, SSO account |
| **Role** | Nhóm quyền được cấp theo công việc | AP Processor, Vendor Master Maintainer |
| **Permission/authorization** | Hành động cụ thể trên đối tượng và phạm vi | Create vendor, change bank detail, post invoice |
| **Organizational scope** | Phạm vi dữ liệu mà quyền áp dụng | Legal entity LE01, purchasing org P01 |
| **Workflow authority** | Quyền phê duyệt hoặc giải phóng một bước | Approve PO, release payment |

Một người có thể có nhiều account trong các hệ thống khác nhau. Khi đánh giá SoD, cần liên kết các account về cùng person/identity theo quy trình quản lý danh tính. Nếu chỉ so username, hệ thống có thể bỏ sót một người đang dùng hai tài khoản để thực hiện hai vai trò đối nghịch.

Ngược lại, tài khoản kỹ thuật hoặc service account không được tự động coi là một nhân viên. Phải xác định owner, mục đích, credential custody, phạm vi quyền và cách giám sát. Tài khoản dùng chung cho nhiều người làm giảm khả năng quy trách nhiệm và có thể che giấu xung đột.

### 2.2. Role conflict và transaction violation

- **Role conflict:** tổ hợp quyền được cấp cho một người có khả năng cho phép thực hiện hai hành động không nên nằm trong cùng một người.
- **Transaction violation:** người dùng thực tế đã thực hiện một tổ hợp thao tác bị cấm trên cùng giao dịch hoặc đối tượng.
- **Potential conflict:** quyền có thể tạo ra rủi ro nhưng còn phụ thuộc điều kiện, workflow, dữ liệu hoặc kiểm soát bổ sung.
- **False positive:** công cụ báo xung đột nhưng quyền thực tế không thể kết hợp do giới hạn kỹ thuật đã được kiểm chứng.
- **Compensating control:** kiểm soát bù được thiết kế để giảm rủi ro còn lại khi không thể loại bỏ xung đột.

Một role conflict là bằng chứng về mức phơi nhiễm quyền, không tự chứng minh người dùng đã gian lận hoặc đã vi phạm. Cần phân biệt kết quả phân tích quyền với log giao dịch thực tế.

### 2.3. Nguyên tắc tối thiểu cần nhớ

1. Đánh giá quyền của **người**, không chỉ từng role hoặc từng account.
2. Đánh giá quyền hiệu lực tại một thời điểm, bao gồm ngày bắt đầu/kết thúc và quyền tạm thời.
3. Đánh giá phạm vi pháp nhân cùng các chiều tổ chức liên quan.
4. Đánh giá khả năng kết hợp hành động trên cùng giao dịch, master data hoặc tài sản.
5. Kiểm tra quyền thực thi thật, bao gồm quyền gián tiếp qua menu, API, batch, workflow hoặc role kế thừa.
6. Không coi hai pháp nhân khác nhau là tự động an toàn nếu có quyền toàn cục, dữ liệu dùng chung hoặc giao dịch liên công ty.
7. Không coi một kiểm soát bù là hiệu quả nếu người bị xung đột vẫn có thể tự thực hiện, tự sửa hoặc tự phê duyệt kiểm soát đó.

## 3. Phạm vi pháp nhân trong mô hình phân quyền ERP

### 3.1. Legal entity/company code

Pháp nhân là phạm vi tổ chức có ý nghĩa pháp lý và tài chính, thường được thể hiện bằng company code hoặc cấu trúc tương đương trong ERP. Một người có thể được cấp quyền ở một, nhiều hoặc toàn bộ pháp nhân.

Ví dụ:

- LE01: Công ty sản xuất.
- LE02: Công ty thương mại.
- LE03: Công ty dịch vụ.

Một kế toán AP có thể chỉ xử lý hóa đơn tại LE01. Một shared service có thể xử lý AP cho cả LE01, LE02 và LE03. Phạm vi pháp nhân cần được ghi rõ trong assignment, không suy ra từ tên role.

### 3.2. Pháp nhân không phải chiều tổ chức duy nhất

Quyền có thể còn bị giới hạn theo:

- Company code/legal entity.
- Purchasing organization và purchasing group.
- Sales organization, distribution channel và division.
- Plant, storage location, warehouse và bin.
- Controlling area, cost center, profit center.
- Ledger, chart of accounts và fiscal year.
- Business partner group, supplier account group hoặc customer group.
- Workflow, approval limit, currency và loại chứng từ.

Hai role cùng thuộc một pháp nhân vẫn có thể không xung đột nếu quyền áp dụng trên các quy trình/đối tượng tách biệt và hệ thống thực sự cưỡng chế ranh giới đó. Tuy nhiên, phải có bằng chứng cấu hình và kiểm thử; không được dựa trên mô tả công việc hoặc lời giải thích miệng.

### 3.3. Phạm vi dùng chung và quyền toàn cục

Một số quyền không bị giới hạn theo pháp nhân:

- Quản trị user, role, workflow hoặc cấu hình.
- Duy trì business partner dùng chung.
- Quản lý danh mục vật tư hoặc chart of accounts tập đoàn.
- Truy cập dữ liệu liên công ty.
- Duyệt giao dịch intercompany.
- Chạy batch/interface cho nhiều pháp nhân.

Nếu người dùng có một role toàn cục và một role giao dịch cục bộ, phải phân tích tổ hợp trên toàn bộ phạm vi mà role toàn cục có thể tác động. Không thể kết luận “khác company code nên không xung đột” nếu một quyền có thể thay đổi master dùng chung hoặc điều khiển workflow ở cả hai công ty.

### 3.4. Mô hình phạm vi cần ghi trong ma trận quyền

| Thành phần | Nội dung cần ghi |
|---|---|
| Person ID | Định danh con người thống nhất |
| Account ID | Tài khoản ở ERP, SSO, WMS, ngân hàng hoặc ứng dụng liên quan |
| Role ID/version | Role được gán và phiên bản |
| Permission/action | Create, change, display, post, release, approve, delete |
| Legal entity scope | Một pháp nhân, danh sách pháp nhân hoặc toàn cục |
| Other org scope | Purchasing org, plant, warehouse, ledger, cost center… |
| Object/transaction scope | Vendor, PO, invoice, payment, journal, inventory… |
| Validity | Ngày bắt đầu, ngày hết hạn, trạng thái |
| Assignment path | Trực tiếp, kế thừa, derived, group, delegated, emergency |
| Workflow limit | Hạn mức, loại chứng từ, điều kiện phê duyệt |

## 4. Cách xác định một tổ hợp quyền có xung đột

### 4.1. Điều kiện đánh giá

Một tổ hợp quyền cần được đưa vào phân tích khi:

1. Cùng một person/identity đang có các quyền liên quan.
2. Hai quyền nằm trong một cặp xung đột đã được định nghĩa theo quy trình.
3. Phạm vi pháp nhân hoặc phạm vi đối tượng có giao nhau, hoặc có quan hệ dùng chung/cross-entity làm phát sinh tác động.
4. Thời gian hiệu lực của các quyền chồng lấn.
5. Người dùng có thể thực thi cả hai hành động sau khi xét workflow, điều kiện, giới hạn và kiểm soát kỹ thuật.

Có thể mô tả logic sàng lọc:

\[
SoD\ Candidate = SamePerson \land ConflictRule \land ScopeOverlap \land TimeOverlap
\]

Sau đó cần xác minh khả năng thực thi:

\[
EffectiveConflict = SoD\ Candidate \land ExecutableCombination
\]

Trong đó **ExecutableCombination** xét cả quyền trực tiếp và gián tiếp, workflow, dữ liệu, hạn mức, trạng thái chứng từ và các chốt kiểm soát được cưỡng chế. Đây là mô hình khái niệm để tổ chức phân tích, không phải biểu thức cấu hình dùng nguyên xi cho mọi ERP.

### 4.2. Scope overlap

Hai phạm vi pháp nhân có thể:

- **Trùng hoàn toàn:** cả hai role đều áp dụng LE01.
- **Trùng một phần:** một role áp dụng LE01/LE02, role kia chỉ LE02.
- **Không trùng:** một role chỉ LE01, role kia chỉ LE03.
- **Một phạm vi toàn cục:** role không giới hạn pháp nhân nên có thể giao với mọi pháp nhân trong phạm vi hệ thống.
- **Giao nhau qua đối tượng dùng chung:** role ở LE01 có thể sửa master dùng chung được giao dịch ở LE02.

Nếu scope không được khai báo rõ, coi đó là điểm cần xác minh, không tự giả định scope hẹp.

### 4.3. Time overlap

Hai role chỉ tạo thành tổ hợp quyền hiện hành nếu thời gian hiệu lực chồng lấn. Cần kiểm tra:

- Ngày bắt đầu/kết thúc assignment.
- Quyền tạm thời hoặc emergency access.
- Ủy quyền phê duyệt trong kỳ nghỉ.
- Quyền tồn tại sau điều chuyển công tác.
- Tài khoản bị khóa nhưng role assignment chưa thu hồi.
- Role kế thừa từ group hoặc vị trí tổ chức.

Phân tích phải hỗ trợ truy vấn theo thời điểm để biết người dùng có quyền gì tại thời điểm giao dịch hoặc tại ngày audit.

### 4.4. Quyền thực tế, không chỉ tên role

Role có thể chứa nhiều transaction code, API scope, Fiori app, workflow task hoặc quyền dữ liệu. Cần phân tích:

- Quyền tạo, sửa, xóa, post, release và approve.
- Khả năng đổi trạng thái chứng từ.
- Khả năng sửa master data trước khi giao dịch sử dụng.
- Khả năng sửa workflow, hạn mức hoặc người phê duyệt.
- Khả năng chạy chương trình/batch thay mặt người dùng.
- Quyền debug, impersonation, proxy hoặc quản trị có thể vượt qua kiểm soát.

Một role tên “Display” có thể không rủi ro nếu chỉ đọc; nhưng nếu chứa API update hoặc quyền export/import ẩn, tên role không phản ánh quyền thật. Phải dựa vào permission và thử nghiệm.

## 5. Ma trận xung đột nhiệm vụ

### 5.1. Cấu trúc ma trận

Ma trận SoD ghi các cặp hành động không nên thuộc cùng một người trong cùng phạm vi kiểm soát.

| Conflict ID | Quy trình | Hành động A | Hành động B | Rủi ro chính | Mức tham khảo |
|---|---|---|---|---|---|
| SOD-AP-01 | Supplier/AP | Tạo/sửa supplier master, đặc biệt thông tin thanh toán | Nhập hoặc post hóa đơn | Tạo đối tượng và ghi nhận khoản phải trả không độc lập | High |
| SOD-AP-02 | AP/Payment | Nhập hoặc post hóa đơn | Tạo/duyệt/giải phóng thanh toán | Tự ghi nhận và tự chi tiền | Critical |
| SOD-PR-01 | Procurement | Tạo/sửa PO | Phê duyệt PO của chính mình | Tự khởi tạo và tự phê duyệt cam kết mua | High |
| SOD-PR-02 | Procurement | Tạo supplier hoặc thay đổi bank detail | Phê duyệt thay đổi supplier/bank detail | Tự tạo và tự xác nhận người nhận tiền | Critical |
| SOD-INV-01 | Inventory | Ghi nhận goods receipt | Phê duyệt điều chỉnh tồn kho cùng vật tư/kho | Tự ghi nhận và tự điều chỉnh số lượng | High |
| SOD-INV-02 | Inventory | Quản lý stock count/đếm kiểm kê | Post chênh lệch kiểm kê | Tự đếm và tự ghi nhận chênh lệch | High |
| SOD-GL-01 | Finance | Tạo/sửa journal | Approve/post journal của chính mình | Tự lập và tự phê duyệt bút toán | High |
| SOD-GL-02 | Finance master | Duy trì GL account hoặc mapping | Post journal vào tài khoản đó | Thay đổi cấu trúc và sử dụng thay đổi không độc lập | High |
| SOD-AR-01 | Order-to-cash | Tạo/sửa customer hoặc credit limit | Duyệt/giải phóng đơn vượt hạn mức | Tự thay đổi cơ sở tín dụng và tự cho phép giao dịch | High |
| SOD-AR-02 | AR/Cash | Ghi nhận receipt hoặc điều chỉnh công nợ | Đối soát ngân hàng hoặc phê duyệt write-off | Che giấu sai lệch tiền/công nợ | High |

Mức rủi ro là ví dụ để thiết kế thư viện rule. Doanh nghiệp phải hiệu chỉnh theo giá trị giao dịch, khả năng gian lận, yêu cầu pháp lý, workflow và kiểm soát bù.

### 5.2. Ma trận không chỉ là danh sách hai role

Một cặp role có thể chỉ xung đột khi:

- Cùng pháp nhân.
- Cùng loại chứng từ hoặc đối tượng.
- Hạn mức cho phép người dùng thực hiện cả hai bước.
- Một role có quyền update, role kia có quyền approve.
- Cả hai quyền cùng hiệu lực.

Vì vậy, rule nên mô tả hành động, phạm vi, điều kiện và loại trừ thay vì chỉ ghi “Role A + Role B = conflict”. Một cặp role có thể có nhiều permission set khác nhau theo phiên bản hoặc theo công ty.

### 5.3. Xung đột đơn lẻ và xung đột tích lũy

Một người có thể không vi phạm cặp hai vai trò nào riêng lẻ nhưng tổ hợp ba vai trò vẫn tạo ra rủi ro. Ví dụ:

- Role A: tạo supplier.
- Role B: tạo PO.
- Role C: post invoice.

Tùy workflow, người dùng có thể tạo đối tượng, cam kết mua và ghi nhận khoản phải trả dù không có quyền release payment. Cần phân tích đường đi end-to-end và các nhóm quyền tích lũy, không chỉ kiểm tra từng cặp đã định nghĩa.

## 6. Xung đột trong cùng pháp nhân và giữa các pháp nhân

### 6.1. Cùng pháp nhân: thường cần kiểm soát trực tiếp

Nếu một người vừa là AP Processor vừa là Payment Releaser trong LE01, người đó có thể ghi nhận hóa đơn và giải phóng thanh toán trong cùng pháp nhân. Đây là xung đột nghiêm trọng nếu hệ thống không bắt buộc người phê duyệt khác người lập.

Tương tự, Buyer và PO Approver cùng LE01 có thể cho phép tự phê duyệt đơn mua. Cần kiểm tra approval workflow có loại trừ người tạo, có kiểm tra identity hay chỉ kiểm tra role của người phê duyệt.

### 6.2. Khác pháp nhân: không tự động là an toàn

Ví dụ:

- Người E021 là Buyer tại LE01.
- Cùng người E021 là PO Approver tại LE02.

Nếu hai role chỉ tác động lên giao dịch riêng của từng pháp nhân, workflow không cho người dùng phê duyệt thay cho pháp nhân kia và không có master/approval scope dùng chung, cặp quyền có thể không tạo xung đột trực tiếp. Tuy nhiên, phải ghi nhận kết luận dựa trên scope và test.

Nếu E021 còn có quyền toàn cục thay đổi supplier master dùng chung hoặc được ủy quyền phê duyệt intercompany cho cả hai công ty, phải phân tích lại. Quyền toàn cục có thể làm hai phạm vi tách biệt trên giấy tờ trở thành một đường kiểm soát liên thông.

### 6.3. Shared service

Mô hình shared service thường tập trung AP, AR, Procurement hoặc master data cho nhiều pháp nhân. Không nên cấm mọi nhân viên shared service có quyền trên nhiều company code; cần phân chia theo quy trình và chốt kiểm soát:

- Người nhập hóa đơn không được tự giải phóng thanh toán.
- Người duy trì bank detail không được tự phê duyệt thay đổi.
- Người tạo PO không được tự duyệt PO vượt ngưỡng.
- Workflow phải xác định người phê duyệt theo pháp nhân và hạn mức.
- Báo cáo SoD phải lọc theo person và tổng scope pháp nhân.
- Giao dịch cross-company phải có owner và approval path riêng.

### 6.4. Bảng ví dụ kết luận theo phạm vi

| Person | Role A | Role B | Phạm vi | Kết luận sơ bộ |
|---|---|---|---|---|
| E017 | AP Processor | Payment Releaser | Cùng LE01 | Conflict nghiêm trọng; cần tách quyền |
| E018 | Buyer | PO Approver | Cùng LE02 | Conflict nếu có thể duyệt PO do chính mình tạo |
| E021 | Buyer | PO Approver | Buyer LE01, Approver LE02 | Có thể không conflict nếu scope thật sự tách biệt và không có quyền dùng chung |
| E022 | Vendor Master Global | AP Processor | Master toàn cục, AP LE02 | Conflict tiềm ẩn/có thể thực thi; cần kiểm tra master dùng chung và kiểm soát bank detail |
| E023 | Inventory Counter | Inventory Adjustment Poster | Cùng plant/kho | Conflict nếu cùng người có thể đếm và post điều chỉnh |

“Không conflict” chỉ được kết luận sau khi xác minh quyền, dữ liệu và workflow. Không dựa riêng vào việc role có tên khác hoặc company code khác.

## 7. Quy trình đánh giá SoD cho một người kiêm hai vai trò

### Bước 1. Xác định danh tính con người

Hợp nhất account theo person ID từ HR/Identity Management. Kiểm tra:

- Tài khoản ERP chính và phụ.
- Account ở WMS, CRM, ngân hàng, procurement portal và hệ thống vệ tinh.
- Tài khoản cũ chưa khóa sau khi chuyển công tác.
- Account dùng chung, service account hoặc tài khoản chạy batch có owner.
- Tài khoản được cấp qua group, vị trí tổ chức hoặc role bundle.

Nếu chưa xác định được account thuộc về ai, kết quả phải là data quality/access governance issue. Không kết luận không có conflict chỉ vì thiếu liên kết identity.

### Bước 2. Thu thập toàn bộ quyền hiệu lực

Lấy assignment tại thời điểm cần đánh giá. Bao gồm quyền trực tiếp, kế thừa, derived role, composite role, group, delegation, emergency access và quyền kỹ thuật có thể thay đổi dữ liệu hoặc workflow.

Không chỉ lấy danh sách role hiển thị trên màn hình người dùng. Phải giải mã role thành permission/action và organizational scope thực tế.

### Bước 3. Chuẩn hóa phạm vi pháp nhân

Với từng permission, xác định:

- Pháp nhân áp dụng.
- Có giới hạn theo plant, purchasing organization, warehouse, ledger hoặc cost center không.
- Có giá trị wildcard/toàn cục không.
- Đối tượng master có dùng chung giữa các pháp nhân không.
- Có thể tạo giao dịch liên công ty hoặc thay mặt công ty khác không.

Nếu role không có trường scope rõ, truy vết cấu hình thực tế và kiểm thử. Không tự gán phạm vi theo tên role.

### Bước 4. So với thư viện conflict rule

Ghép permission/action với conflict rule theo quy trình. Ví dụ:

- Create vendor + change bank detail.
- Post invoice + release payment.
- Create PO + approve same PO.
- Count inventory + post inventory adjustment.
- Maintain GL account + post journal vào phạm vi tài khoản đó.

Đánh giá từng cặp, sau đó đánh giá các tổ hợp nhiều role có thể tạo thành đường kiểm soát đầy đủ.

### Bước 5. Xác minh khả năng thực thi

Thử các đường nghiệp vụ:

- Người dùng có thể thực hiện bước A và bước B trên cùng chứng từ không?
- Workflow có loại trừ người khởi tạo không?
- Quyền phê duyệt có giới hạn theo pháp nhân và hạn mức không?
- Có thể thay đổi master data trước khi giao dịch sử dụng không?
- Có thể dùng API, batch hoặc ứng dụng khác để vượt qua chốt ở giao diện không?
- Có kiểm soát độc lập ở target system hay chỉ là cảnh báo trên báo cáo?

Kết quả kiểm thử cần gắn với role version, user, legal entity, dữ liệu thử và ngày chạy.

### Bước 6. Đánh giá rủi ro và chọn cách xử lý

Phân loại conflict, mức ảnh hưởng, khả năng xảy ra, khả năng phát hiện, phạm vi giao dịch và mức độ cấp thiết. Ưu tiên loại bỏ xung đột trước; chỉ dùng kiểm soát bù khi có lý do nghiệp vụ và người có thẩm quyền chấp nhận.

### Bước 7. Xác minh sau thay đổi

Sau khi sửa role hoặc scope, chạy lại SoD analysis, negative test và regression test. Kiểm tra quyền đã bị thu hồi thật ở mọi account, cache, session, API token và workflow đang mở.

## 8. Quyền gián tiếp và các đường cấp quyền cần kiểm tra

### 8.1. Direct và inherited access

Quyền của người dùng có thể đến từ:

- Gán role trực tiếp.
- Group/department/job position.
- Composite role chứa nhiều role con.
- Derived role theo company code hoặc organizational value.
- Quyền kế thừa từ nhóm quản trị.
- Workflow delegation/proxy.
- Emergency/firefighter access.
- API client, integration user hoặc batch job có thể hành động thay người dùng.

Phải xác định đường cấp quyền để biết role nào cần sửa. Thu hồi một role trực tiếp không giải quyết được nếu permission vẫn được cấp qua group hoặc role bundle khác.

### 8.2. Quyền quản trị có thể vượt qua SoD nghiệp vụ

Các quyền như user administration, role maintenance, workflow configuration, debug, impersonation, data import hoặc unrestricted API có thể làm thay đổi quyền của người khác hoặc bỏ qua kiểm soát. Chúng cần được đánh giá bằng một nhóm rule riêng:

- Ai có thể tự cấp role cho chính mình?
- Ai có thể thay đổi người phê duyệt?
- Ai có thể sửa approval limit hoặc workflow condition?
- Ai có thể sửa log, xóa dấu vết hoặc chạy lại giao dịch dưới service account?
- Ai có thể impersonate user hoặc dùng proxy để thực hiện hành động?

Không gộp mọi quyền quản trị vào một role “IT Admin” rồi coi là ngoại lệ mặc định. Quyền đặc quyền phải có owner, thời hạn, phê duyệt và giám sát.

### 8.3. Quyền đa hệ thống

Một quy trình có thể đi qua ERP, WMS, procurement portal, bank portal và data integration. Ví dụ, người dùng tạo payment proposal trong ERP và giải phóng thanh toán ở bank portal. Nếu phân tích chỉ ở ERP, SoD có thể bị bỏ sót.

Xây dựng bản đồ hệ thống theo luồng nghiệp vụ:

| Quy trình | Hệ thống có thể tham gia | Hành động cần nối |
|---|---|---|
| Procure-to-pay | Procurement portal, ERP, AP, bank portal | Tạo vendor → PO → GR → invoice → payment |
| Order-to-cash | CRM, ERP, WMS, bank reconciliation | Tạo customer → order → delivery → billing → receipt |
| Inventory | ERP, WMS, handheld scanner, MES | Count → adjustment → transfer → issue/receipt |
| Record-to-report | ERP Finance, consolidation, reporting | Maintain account → journal → approve → close |

Khi nhiều hệ thống dùng cùng SSO identity, hợp nhất quyền ở cấp person. Nếu không thể hợp nhất tự động, phải có quy trình đối chiếu account theo owner và bằng chứng.

### 8.4. Quyền kỹ thuật và service account

Service account có thể chạy interface, post batch hoặc cập nhật master. Cần kiểm tra:

- Có dùng credential chung với người dùng không?
- Ai sở hữu và ai được phép thay đổi cấu hình?
- Có thể khởi tạo và phê duyệt cùng giao dịch không?
- Có log phân biệt requester, service identity và business initiator không?
- Có giới hạn API theo operation, legal entity và data scope không?
- Credential có rotation, vault và expiry không?

Không gán service account thành người dùng cá nhân để làm báo cáo SoD có vẻ sạch. Cần phân tích quyền kỹ thuật và đường gọi nghiệp vụ riêng.

## 9. Đánh giá mức độ rủi ro

### 9.1. Các yếu tố

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Financial impact | Có thể gây thất thoát tiền, sai công nợ hoặc sai báo cáo bao nhiêu? |
| Operational impact | Có thể dừng mua hàng, xuất kho, sản xuất hoặc đóng sổ không? |
| Legal/compliance impact | Có ảnh hưởng thuế, hợp đồng, dữ liệu cá nhân hoặc nghĩa vụ kiểm soát không? |
| Fraud opportunity | Một người có thể tạo, sửa và che giấu giao dịch không? |
| Scope | Một pháp nhân hay nhiều công ty, nhiều hệ thống? |
| Frequency/volume | Quyền được dùng thường xuyên hay chỉ hiếm khi? |
| Detectability | Kiểm soát hiện tại có phát hiện kịp thời, độc lập và đầy đủ không? |
| Duration | Quyền tồn tại bao lâu, có ngày hết hạn không? |

### 9.2. Thang điểm minh họa

Có thể dùng thang 1–5 cho Impact và Likelihood:

\[
Inherent\ Risk = Impact \times Likelihood
\]

| Điểm | Phân loại minh họa |
|---:|---|
| 1–4 | Low |
| 5–9 | Medium |
| 10–16 | High |
| 17–25 | Critical |

Đây là thang ví dụ. Tổ chức phải phê duyệt định nghĩa từng mức, cách tính và ngưỡng escalation. Một số conflict như tự tạo/sửa thông tin nhận tiền và tự giải phóng payment có thể bị xếp Critical theo chính sách dù số điểm định lượng thấp.

### 9.3. Inherent risk và residual risk

- **Inherent risk:** rủi ro trước khi tính đến kiểm soát bù.
- **Control design:** kiểm soát có được thiết kế để xử lý đúng nguyên nhân và đúng phạm vi không?
- **Operating effectiveness:** kiểm soát có thực sự vận hành đúng, đủ tần suất và có bằng chứng không?
- **Residual risk:** rủi ro còn lại sau khi xem xét thiết kế và hiệu quả thực tế của kiểm soát.

Không tự giảm mức rủi ro chỉ vì đã viết một thủ tục hoặc đặt tên người review. Chỉ giảm residual risk khi có bằng chứng vận hành, ví dụ log review độc lập, mẫu kiểm tra, tỷ lệ ngoại lệ và xử lý phát hiện.

### 9.4. Ưu tiên xử lý

Ưu tiên cao khi:

- Có quyền tự tạo và tự phê duyệt giao dịch.
- Có quyền thay đổi người nhận tiền và giải phóng payment.
- Có quyền thay đổi master/configuration rồi sử dụng ngay.
- Quyền trải rộng nhiều pháp nhân hoặc hệ thống.
- Không có audit log hoặc kiểm soát phát hiện độc lập.
- Quyền đặc quyền có thể cấp thêm quyền hoặc xóa dấu vết.
- Người dùng sắp điều chuyển, nghỉ việc hoặc quyền tạm thời sắp hết hạn nhưng chưa được thu hồi.

## 10. Ví dụ đánh giá chi tiết theo pháp nhân

### 10.1. Tình huống E017 tại LE01

Người E017 được gán:

| Role | Permission chính | Scope |
|---|---|---|
| AP Invoice Processor | Nhập, park và post invoice | LE01 |
| Payment Releaser | Release payment batch | LE01 |

Hai role cùng hiệu lực. Hệ thống cho phép E017 post invoice và release payment cho cùng supplier trong LE01. Không có rule loại trừ người post invoice khỏi payment approval.

**Kết luận:** SOD-AP-02 là conflict thực thi, mức Critical theo ma trận minh họa. E017 có thể ghi nhận khoản phải trả và giải phóng tiền cho khoản đó. Cần tách một trong hai quyền hoặc thiết kế approval độc lập ở cấp payment. Chỉ thêm báo cáo sau thanh toán là không đủ nếu người dùng vẫn có thể tự release.

### 10.2. Tình huống E022 giữa master toàn cục và AP LE02

Người E022 có:

| Role | Permission chính | Scope |
|---|---|---|
| Vendor Master Maintainer | Tạo/sửa supplier, thay đổi bank detail | Toàn cục |
| AP Invoice Processor | Post invoice | LE02 |

Vendor master được dùng chung cho LE01, LE02 và LE03. E022 có thể thay đổi bank detail của supplier được dùng tại LE02 rồi post invoice của supplier đó. Nếu payment release do người khác thực hiện, xung đột vẫn có thể cho phép chuẩn bị một khoản phải trả tới người nhận đã bị thay đổi.

**Kết luận:** Conflict tiềm ẩn có khả năng thực thi; cần xem thêm quyền tạo supplier, xác minh bank detail, approval workflow và quyền payment. Hướng xử lý ưu tiên là tách quyền duy trì bank detail khỏi AP posting hoặc giới hạn quyền master theo pháp nhân/nhóm dữ liệu phù hợp. Nếu không thể tách, cần kiểm soát xác minh thay đổi bank detail độc lập trước khi dữ liệu có hiệu lực và kiểm tra giao dịch liên quan.

### 10.3. Tình huống E021 giữa LE01 và LE02

Người E021 có Buyer tại LE01 và PO Approver tại LE02. Kiểm tra cho thấy:

- Buyer chỉ tạo PO trong LE01.
- PO Approver chỉ duyệt PO trong LE02.
- Workflow kiểm tra company code và người tạo.
- Không có quyền toàn cục sửa approval routing.
- Không có delegation giữa hai pháp nhân.

**Kết luận sơ bộ:** Không có scope overlap cho cặp quyền này theo cấu hình đã kiểm tra. Lưu bằng chứng test và giới hạn kết luận cho role version, pháp nhân và thời gian đã đánh giá. Nếu sau này E021 nhận quyền intercompany hoặc quyền workflow toàn cục, phải chạy lại phân tích.

### 10.4. Tình huống E023 tại kho

Người E023 vừa thực hiện cycle count vừa có quyền post inventory adjustment trong cùng warehouse. Nếu hệ thống cho phép E023 tạo count result và tự post chênh lệch, đây là xung đột. Có thể tách người kiểm đếm và người duyệt adjustment; với sai lệch nhỏ, quy tắc hạn mức và báo cáo ngoại lệ có thể là kiểm soát bổ sung nếu được owner phê duyệt.

### 10.5. Bảng tổng hợp quyết định

| Person | Conflict | Phạm vi | Inherent risk | Hành động ưu tiên |
|---|---|---|---|---|
| E017 | AP Processor + Payment Releaser | Cùng LE01 | Critical | Tách quyền post invoice và release payment |
| E022 | Vendor Master Global + AP Processor | Master global, AP LE02 | High/Critical tùy payment path | Tách bank detail maintenance; xác minh độc lập |
| E021 | Buyer + PO Approver | LE01 và LE02 tách biệt | Low nếu scope được cưỡng chế | Ghi nhận bằng chứng, tái đánh giá khi thay đổi |
| E023 | Cycle Counter + Adjustment Poster | Cùng warehouse | High | Tách kiểm đếm và phê duyệt adjustment |

## 11. Thứ tự xử lý khi phát hiện conflict

Ưu tiên loại bỏ xung đột ở nguồn quyền. Kiểm soát bù chỉ dùng khi có lý do vận hành được phê duyệt và có thể chứng minh hiệu quả.

### 11.1. Thứ tự lựa chọn

1. **Remove access:** thu hồi permission hoặc role không cần thiết.
2. **Split role:** tách role gộp thành role nhỏ theo nhiệm vụ.
3. **Restrict scope:** giới hạn company code, purchasing org, plant, warehouse, ledger hoặc object.
4. **Separate person:** giao hai nhiệm vụ cho hai người khác nhau.
5. **Enforce workflow:** buộc người phê duyệt khác người tạo/lập, kiểm tra theo person ID và pháp nhân.
6. **Compensating control:** áp dụng kiểm soát bù độc lập khi không thể loại bỏ xung đột ngay.
7. **Risk acceptance:** chấp nhận residual risk có thời hạn, có người đủ thẩm quyền và điều kiện thu hồi.

Không dùng risk acceptance để thay thế việc thiết kế lại quyền nếu xung đột Critical có thể loại bỏ bằng cách đơn giản.

### 11.2. Chọn đúng tầng để sửa

| Nguyên nhân | Hướng xử lý |
|---|---|
| Role chứa quá nhiều permission | Tách role và rà soát role catalog |
| Scope company code quá rộng | Sửa derived role/organizational value |
| Role được kế thừa qua group | Sửa group membership hoặc rule provisioning |
| Workflow cho phép tự duyệt | Bổ sung maker-checker theo person ID |
| Delegation kéo dài | Giới hạn thời gian, phạm vi và loại chứng từ |
| Quyền API rộng hơn UI | Thu hẹp API scope và service authorization |
| Tài khoản cũ còn hoạt động | Thu hồi account/session/token và xác minh |
| Quy trình không thể tách người | Thiết kế kiểm soát bù độc lập, đo được |

Sửa đúng tầng giúp tránh tình trạng thu hồi một role nhưng quyền vẫn còn từ nguồn cấp khác.

## 12. Thiết kế kiểm soát bù có hiệu lực

### 12.1. Tiêu chí của một kiểm soát bù

Một kiểm soát bù chỉ đáng tin cậy khi:

- **Independent:** người kiểm tra không nằm trong tổ hợp quyền gây conflict và không thể tự sửa kết quả của mình.
- **Complete:** bao phủ toàn bộ giao dịch và pháp nhân trong phạm vi rủi ro.
- **Timely:** thực hiện trước khi hậu quả không thể đảo ngược, hoặc đủ nhanh để giảm thiệt hại.
- **Informed:** reviewer có đủ dữ liệu nguồn, chứng từ, thay đổi và dấu hiệu bất thường.
- **Evidence-based:** có log, chữ ký, timestamp, kết quả và lý do xử lý.
- **Enforced:** không thể bỏ qua âm thầm; ngoại lệ được ghi nhận và escalation.
- **Repeatable:** có tần suất, owner, SLA và tiêu chí pass/fail rõ ràng.

### 12.2. Ví dụ kiểm soát bù theo conflict

| Conflict | Kiểm soát bù có thể xem xét | Điều kiện để có hiệu lực |
|---|---|---|
| Vendor master + AP invoice | Reviewer độc lập xác minh thay đổi supplier/bank detail và kiểm tra invoice liên quan | Reviewer không có quyền sửa bank detail hoặc post invoice; kiểm tra trước khi payment |
| AP invoice + Payment Release | Payment approver khác người post invoice; xác nhận payee, invoice, amount và bank change | Workflow cưỡng chế khác person ID, không chỉ khác username |
| Buyer + PO Approver | Phê duyệt độc lập theo hạn mức và kiểm tra nguồn yêu cầu | Người tạo không thể tự approve qua delegation/proxy |
| Cycle count + Adjustment Poster | Người thứ hai xác nhận count variance và post adjustment | Có count sheet, reason code, threshold và audit |
| Journal preparer + poster | Reviewer độc lập kiểm tra journal, tài khoản, dimension và chứng từ | Reviewer có quyền từ chối và không phải người lập |

### 12.3. Ví dụ kiểm soát bù không đủ

- Báo cáo sau giao dịch nhưng không có người xem hoặc không có SLA.
- Reviewer chỉ ký hàng loạt mà không xem chứng từ hoặc thay đổi.
- Reviewer cũng có quyền thực hiện cả hai hành động bị xung đột.
- Người dùng có thể tự loại giao dịch khỏi báo cáo.
- Kiểm tra chỉ theo tổng tiền nên bỏ sót sai supplier hoặc sai pháp nhân.
- Cảnh báo có thể bị bỏ qua mà không cần lý do hoặc phê duyệt.
- Kiểm tra hàng tháng trong khi payment được giải phóng hàng ngày và khó thu hồi.

### 12.4. Hồ sơ kiểm soát bù

Mỗi control cần có:

- Control ID và conflict rule liên quan.
- Mục tiêu và rủi ro được xử lý.
- Phạm vi pháp nhân, đối tượng và loại giao dịch.
- Người thực hiện và người kiểm tra độc lập.
- Tần suất, thời hạn và ngưỡng cảnh báo.
- Nguồn dữ liệu và báo cáo đầu vào.
- Các bước review và tiêu chí kết luận.
- Bằng chứng lưu, nơi lưu và thời hạn lưu.
- Quy trình xử lý exception và escalation.
- Kết quả kiểm tra hiệu lực định kỳ.

## 13. Quản lý quyền khẩn cấp và ủy quyền

### 13.1. Emergency/firefighter access

Quyền khẩn cấp có thể cần thiết để xử lý sự cố đóng sổ, gián đoạn thanh toán hoặc lỗi vận hành. Đây là quyền có rủi ro cao vì có thể tạm thời mở rộng khả năng thực hiện nhiệm vụ.

Kiểm soát tối thiểu:

- Có lý do nghiệp vụ và incident/change reference.
- Người phê duyệt độc lập trước khi cấp, trừ tình huống khẩn cấp theo quy trình được phê duyệt.
- Scope giới hạn theo pháp nhân, hệ thống, transaction và thời gian.
- Tài khoản cá nhân được truy nguyên; không chia sẻ credential.
- Session recording hoặc audit log đầy đủ theo khả năng hệ thống.
- Thu hồi tự động khi hết hạn.
- Reviewer độc lập rà soát mọi hành động sau khi sử dụng.
- Ghi nhận ngoại lệ SoD và quyết định xử lý giao dịch phát sinh.

Không biến emergency access thành role thường trực để giải quyết thiếu nhân sự.

### 13.2. Delegation/proxy

Ủy quyền phê duyệt phải có:

- Người ủy quyền và người nhận ủy quyền.
- Pháp nhân và loại chứng từ được phép duyệt.
- Hạn mức và thời gian hiệu lực.
- Điều kiện loại trừ giao dịch do người nhận tạo.
- Kiểm tra conflict trước khi kích hoạt.
- Log các giao dịch được duyệt thay.
- Tự hết hạn và xác nhận chấm dứt.

Khi người nhận ủy quyền vốn đã là người tạo giao dịch hoặc có role đối nghịch, delegation có thể tạo ra conflict mới. Phải chạy lại SoD trước khi áp dụng.

### 13.3. Quyền tạm thời và chuyển công tác

Khi nhân viên đổi pháp nhân hoặc vị trí:

1. Xác định ngày hiệu lực chuyển công tác.
2. Thu hồi role cũ và quyền kế thừa không còn cần thiết.
3. Cấp role mới theo phạm vi mới.
4. Xử lý workflow đang chờ và delegation.
5. Thu hồi session, token hoặc quyền API cũ nếu cần.
6. Chạy SoD trên tổng quyền sau thay đổi.
7. Lưu bằng chứng manager và role owner xác nhận.

Không chỉ cập nhật HR record mà giả định ERP tự thu hồi mọi quyền nếu provisioning chưa được kiểm chứng.

## 14. Quy trình triển khai SoD trong dự án ERP

### Giai đoạn 1. Khảo sát quy trình và kiểm soát

- Vẽ quy trình end-to-end theo procure-to-pay, order-to-cash, inventory, record-to-report và master data.
- Xác định các bước khởi tạo, sửa, phê duyệt, ghi sổ, thanh toán và đối soát.
- Ghi nhận vai trò thực tế, shared service, ngoại lệ nhân sự và hạn mức.
- Xác định pháp nhân, đơn vị tổ chức và đối tượng dùng chung.
- Xác định các kiểm soát hiện hữu và người sở hữu.

### Giai đoạn 2. Xây dựng SoD rule library

- Chuyển quy trình thành action/permission có thể kiểm tra.
- Xác định cặp xung đột và tổ hợp nhiều role.
- Ghi scope pháp nhân, scope tổ chức, điều kiện, mức rủi ro và lý do.
- Phân biệt hard conflict, potential conflict và cảnh báo cần review.
- Owner nghiệp vụ, Finance và Internal Control phê duyệt rule.

### Giai đoạn 3. Thiết kế role và scope

- Thiết kế role theo nhiệm vụ, không gộp tiện lợi nhiều quyền trái chiều.
- Tách role global và role local.
- Thiết kế derived role/organizational value theo pháp nhân.
- Quy định approval limit và workflow maker-checker.
- Rà soát quyền API, batch, service account và emergency access.

### Giai đoạn 4. Phân tích quyền người dùng

- Nạp danh sách person, account, role và permission.
- Hợp nhất identity giữa các hệ thống.
- Tính quyền hiệu lực từ mọi đường cấp.
- Chạy SoD theo person, legal entity, object và thời điểm.
- Xử lý false positive bằng bằng chứng cấu hình/test, không sửa rule chỉ để giảm cảnh báo.

### Giai đoạn 5. Remediation và kiểm soát bù

- Xếp hạng conflict theo rủi ro và giao dịch bị ảnh hưởng.
- Thu hồi/tách role hoặc giới hạn scope.
- Cấu hình workflow chặn tự phê duyệt.
- Thiết kế compensating control cho trường hợp không thể tách.
- Lập exception có thời hạn và người chấp nhận.

### Giai đoạn 6. Kiểm thử và nghiệm thu

- Test quyền cho từng pháp nhân và tổ hợp role.
- Test giao dịch do cùng người tạo và approve.
- Test cross-entity, global master, delegation và emergency access.
- Test account bị thu hồi, ngày hết hạn và role kế thừa.
- Test API/batch và negative authorization.
- Lưu evidence, sign-off và baseline quyền được duyệt.

### Giai đoạn 7. Vận hành sau go-live

- Đồng bộ HR lifecycle với access provisioning.
- Chạy SoD scan theo lịch và khi có thay đổi quyền.
- Recertification theo owner/pháp nhân.
- Theo dõi giao dịch vi phạm và kiểm soát bù.
- Đánh giá lại rule khi có quy trình, pháp nhân hoặc hệ thống mới.

## 15. Kiểm thử kỹ thuật và nghiệp vụ

### 15.1. Nguyên tắc kiểm thử

Mỗi test case cần xác định:

- Person/account được dùng.
- Role và permission version.
- Pháp nhân, tổ chức và dữ liệu thử.
- Hành động được phép hoặc phải bị chặn.
- Workflow/approval path.
- Log hoặc evidence mong đợi.
- Kết quả thực tế và người xác nhận.

Không chỉ kiểm tra người dùng có thấy menu hay không. Phải gọi đúng API/transaction hoặc chạy đúng quy trình để xác nhận target thực sự cho phép/từ chối hành động.

### 15.2. Bộ test case gợi ý

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **SOD-01** | Một người có AP Processor và Payment Releaser cùng LE01 | Phát hiện conflict; không tự post và release cùng payment nếu rule chặn |
| **SOD-02** | AP Processor chỉ LE01, Payment Releaser chỉ LE02 | Không báo conflict trực tiếp nếu scope được cưỡng chế và không có quyền dùng chung |
| **SOD-03** | Vendor Master Global và AP Processor LE02 | Phát hiện quyền dùng chung có thể tác động supplier LE02 |
| **SOD-04** | Buyer và PO Approver cùng LE01 | Người tạo PO không thể tự approve |
| **SOD-05** | Buyer LE01 và PO Approver LE02 | Kiểm tra scope và workflow tách biệt |
| **SOD-06** | Một role được cấp qua group, role kia trực tiếp | Phân tích tổng quyền vẫn phát hiện conflict |
| **SOD-07** | Hai account khác nhau thuộc cùng person | Hợp nhất identity và phát hiện conflict |
| **SOD-08** | Role hết hạn trước ngày đánh giá | Không tính quyền hết hiệu lực; vẫn giữ lịch sử as-of |
| **SOD-09** | Role bắt đầu hiệu lực cùng ngày với role hiện có | Tính đúng time overlap |
| **SOD-10** | Delegation làm người nhận có thêm quyền approve | Chạy lại SoD và phát hiện conflict mới |
| **SOD-11** | Emergency access có quyền post và approve | Có approval, time limit, log và post-use review |
| **SOD-12** | Thu hồi role trực tiếp nhưng quyền còn qua composite role | Test phải phát hiện quyền còn tồn tại |
| **SOD-13** | API có quyền update dù UI chỉ display | Negative test phải phát hiện API scope vượt quá |
| **SOD-14** | Service account post batch cho nhiều pháp nhân | Xác định owner, scope và log nguồn khởi tạo |
| **SOD-15** | Người tạo thay đổi bank detail rồi yêu cầu payment | Workflow yêu cầu xác minh/phê duyệt độc lập |
| **SOD-16** | Người kiểm kê có quyền post inventory adjustment | Chặn tự duyệt hoặc kích hoạt control bù đã duyệt |
| **SOD-17** | Role toàn cục sửa supplier master dùng chung | Đánh giá tác động trên mọi pháp nhân liên quan |
| **SOD-18** | Nhân viên chuyển từ LE01 sang LE02 | Thu hồi scope cũ, cấp scope mới và chạy SoD lại |
| **SOD-19** | Người dùng tự cấp role cho chính mình qua admin permission | Bị chặn hoặc được giám sát như privileged conflict |
| **SOD-20** | Reviewer kiểm soát bù cũng có role xung đột | Control không được coi là độc lập |
| **SOD-21** | Role có hạn mức thấp hơn giao dịch thực tế | Kiểm tra limit được cưỡng chế, không chỉ mô tả |
| **SOD-22** | Workflow loại trừ maker theo username nhưng người dùng có account phụ | Test theo person identity phải chặn self-approval |

### 15.3. Tiêu chí nghiệm thu

- Danh tính person được liên kết với account liên quan và có owner xác nhận.
- Role được giải mã tới permission/action, bao gồm quyền gián tiếp.
- Scope pháp nhân và các chiều tổ chức được khai báo, kiểm thử.
- Ma trận conflict được business/process owner và control owner phê duyệt.
- Hard conflict bị loại bỏ hoặc được chặn ở workflow/authorization.
- Không có self-approval qua account phụ, delegation, API hoặc batch.
- Quyền global/shared được đánh giá trên tất cả pháp nhân chịu ảnh hưởng.
- Emergency access có time limit, approval, log và review sau sử dụng.
- Compensating control có bằng chứng operating effectiveness.
- Exception có người chấp nhận, thời hạn, biện pháp bù và ngày rà soát.
- Negative test chứng minh hành động trái quyền bị từ chối ở backend.
- Có baseline role/user/scope và sign-off trước cutover.

## 16. Giám sát và rà soát quyền định kỳ

### 16.1. Khi nào phải chạy lại SoD?

Không chỉ chạy một lần trước go-live. Cần chạy lại khi:

- Nhân viên được tuyển mới, chuyển vị trí, chuyển pháp nhân hoặc nghỉ việc.
- Role hoặc permission được tạo mới, sửa hoặc xóa.
- Thay đổi company code, plant, purchasing organization hoặc scope toàn cục.
- Có delegation, emergency access hoặc quyền tạm thời.
- Thay đổi workflow, approval limit hoặc API integration.
- Sáp nhập pháp nhân, mở công ty mới hoặc thay đổi shared service.
- Phát hiện giao dịch bất thường hoặc control exception.
- Đến kỳ access recertification.

### 16.2. Access recertification

Rà soát định kỳ phải yêu cầu manager, role owner hoặc data/process owner xác nhận:

- Người dùng còn làm công việc đó không?
- Role có còn cần thiết không?
- Phạm vi pháp nhân có đúng không?
- Có quyền kế thừa hoặc account phụ không?
- Có conflict mới do kiêm nhiệm hoặc delegation không?
- Kiểm soát bù có còn vận hành và reviewer còn độc lập không?
- Quyền tạm thời đã được thu hồi chưa?

Kết quả phải là approve, modify, revoke hoặc exception có lý do. Không coi việc gửi email nhắc hoặc không nhận phản hồi là xác nhận quyền hợp lệ.

### 16.3. Giám sát giao dịch thực tế

Phân tích role conflict cần được kết hợp với transaction monitoring. Có thể cảnh báo:

- Cùng một person tạo và phê duyệt cùng PO, invoice, journal hoặc payment.
- Người sửa bank detail xuất hiện trong chuỗi phê duyệt hoặc giải phóng payment.
- Người kiểm kê cũng post adjustment cho cùng stock count.
- Người dùng thay đổi approval limit hoặc workflow trước khi duyệt giao dịch.
- Tài khoản đặc quyền sử dụng ngoài thời gian hoặc phạm vi được phê duyệt.
- Một account dùng nhiều IP/device hoặc nhiều session bất thường, nếu chính sách giám sát cho phép.

Log phải có person identity, account, action, object, legal entity, timestamp, workflow step và correlation/reference ID. Nếu thiếu trường pháp nhân hoặc người khởi tạo, cần khắc phục chất lượng log trước khi dựa vào báo cáo.

### 16.4. KPI vận hành SoD

| KPI | Ý nghĩa |
|---|---|
| Open SoD conflicts | Số conflict chưa xử lý theo severity và pháp nhân |
| Critical conflict aging | Tuổi của conflict Critical chưa đóng |
| Conflict remediation rate | Tỷ lệ conflict được loại bỏ hoặc kiểm soát theo kế hoạch |
| Residual risk exceptions | Số ngoại lệ còn hiệu lực theo owner và ngày hết hạn |
| Expired access removal | Tỷ lệ quyền tạm thời được thu hồi đúng hạn |
| Recertification completion | Tỷ lệ quyền được owner rà soát đúng kỳ |
| Self-approval attempts | Số lần workflow/API chặn người tự duyệt |
| Compensating control pass rate | Tỷ lệ kiểm soát bù thực hiện đạt yêu cầu |
| Reopened conflict rate | Tỷ lệ conflict mở lại sau khi đã đóng |
| Cross-entity exposure | Số người có quyền dùng chung/toàn cục cần review |

Không chỉ báo cáo tổng số conflict. Cần tách theo legal entity, process, owner, severity, nguồn cấp quyền và tuổi issue.

## 17. Quản lý ngoại lệ và chấp nhận rủi ro

### 17.1. Khi nào có thể xem xét ngoại lệ?

Một số đơn vị nhỏ hoặc ca trực có thể chưa đủ nhân sự để tách hoàn toàn nhiệm vụ. Ngoại lệ chỉ được xem xét khi:

- Có lý do nghiệp vụ cụ thể.
- Đã đánh giá phương án tách role, giới hạn scope hoặc thay đổi workflow.
- Không vi phạm điều kiện pháp lý/chính sách bắt buộc.
- Có kiểm soát bù độc lập và có thể chứng minh.
- Có người chấp nhận residual risk đúng thẩm quyền.
- Có thời hạn, kế hoạch giảm rủi ro và điều kiện thu hồi.

Conflict Critical có thể bị chính sách cấm chấp nhận ngoại lệ. Cần kiểm tra risk appetite và yêu cầu kiểm soát của doanh nghiệp trước khi phê duyệt.

### 17.2. Trường thông tin của một exception

- Exception ID và conflict rule ID.
- Person ID, account ID và các role liên quan.
- Legal entity, tổ chức và đối tượng bị ảnh hưởng.
- Hành động xung đột và lý do không thể tách.
- Inherent risk và residual risk.
- Control bù, owner, reviewer và tần suất.
- Ngày bắt đầu, ngày hết hạn và ngày rà soát.
- Người chấp nhận rủi ro và cấp phê duyệt.
- Bằng chứng kiểm soát, kết quả test và lịch sử gia hạn.
- Điều kiện thu hồi hoặc kế hoạch remediation.

### 17.3. Không được coi các trạng thái sau là giống nhau

| Trạng thái | Ý nghĩa |
|---|---|
| Remediated | Quyền đã được sửa và kiểm tra lại không còn conflict |
| Mitigated | Conflict còn nhưng kiểm soát bù đã được phê duyệt và xác minh |
| Accepted | Residual risk được người có thẩm quyền chấp nhận trong thời hạn |
| Deferred | Chưa xử lý, đang chờ kế hoạch hoặc nguồn lực |
| False positive | Phân tích ban đầu sai do dữ liệu/quy tắc; có bằng chứng sửa kết quả |
| Reopened | Conflict xuất hiện lại sau khi đã đóng |

Không chuyển issue sang Remediated chỉ vì người dùng hứa không sử dụng quyền hoặc manager gửi email xác nhận.

## 18. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Business/process owner | Xác định nhiệm vụ cần tách và hậu quả nghiệp vụ |
| Legal entity owner | Xác nhận phạm vi pháp nhân, người được quyền thực hiện nghiệp vụ |
| Data/role owner | Duy trì role definition, permission và scope |
| Line manager | Xác nhận nhu cầu quyền của nhân viên và thay đổi công việc |
| IAM/Security | Quản lý identity, provisioning, SoD scan và remediation kỹ thuật |
| Internal Control/Compliance | Phê duyệt conflict library, kiểm soát bù và ngoại lệ theo thẩm quyền |
| Finance/Treasury | Xác nhận rủi ro AP, payment, journal và bank master |
| IT/Application owner | Cấu hình workflow, authorization, API và audit log |
| Internal Audit | Đánh giá độc lập thiết kế và hiệu quả kiểm soát |
| End user | Sử dụng đúng quyền và báo cáo nhu cầu thay đổi |

### Nguyên tắc phân tách trách nhiệm

- Business owner quyết định nhiệm vụ có thể kiêm nhiệm hay không; IT không tự quyết định rủi ro nghiệp vụ.
- Role owner quản lý định nghĩa quyền; manager xác nhận nhu cầu của người dùng.
- Người sửa quyền không tự phê duyệt ngoại lệ cho chính mình.
- Người thực hiện kiểm soát bù phải độc lập với hành động bị xung đột.
- Internal Audit đánh giá độc lập, không trở thành người vận hành kiểm soát hằng ngày.

## 19. Mẫu biểu dùng trong dự án

### 19.1. Mẫu conflict rule

~~~text
CONFLICT RULE ID:
PROCESS / SUBPROCESS:
LEGAL ENTITY SCOPE:
ORG SCOPE:
ACTION A / PERMISSION:
ACTION B / PERMISSION:
OBJECT / TRANSACTION:
CONFLICT CONDITION:
EXCLUSIONS / WORKFLOW GUARD:
INHERENT SEVERITY:
BUSINESS RISK / RATIONALE:
OWNER / APPROVER:
RULE VERSION / EFFECTIVE DATE:
TEST CASES / EVIDENCE:
~~~

### 19.2. Mẫu đánh giá một người kiêm hai vai trò

~~~text
PERSON ID:
RELATED USER ACCOUNTS:
LEGAL ENTITY / ORG SCOPE:
ROLE A / PERMISSIONS / VALIDITY:
ROLE B / PERMISSIONS / VALIDITY:
OTHER INHERITED / GLOBAL / DELEGATED ACCESS:
CONFLICT RULE ID:
SCOPE OVERLAP:
TIME OVERLAP:
EXECUTABLE COMBINATION:
TRANSACTION / OBJECT TESTED:
INHERENT RISK:
REMEDIATION OPTIONS:
COMPENSATING CONTROL:
RESIDUAL RISK:
DECISION: REMOVE / RESTRICT / MITIGATE / ACCEPT / FALSE POSITIVE
OWNER / APPROVER / REVIEW DATE:
EVIDENCE REFERENCES:
~~~

### 19.3. Mẫu kiểm soát bù

~~~text
CONTROL ID / RELATED CONFLICT:
CONTROL OBJECTIVE:
LEGAL ENTITY / TRANSACTION SCOPE:
POPULATION / REPORT SOURCE:
FREQUENCY / SLA:
PERFORMER / INDEPENDENT REVIEWER:
REVIEW STEPS:
PASS / FAIL CRITERIA:
EXCEPTION / ESCALATION:
EVIDENCE LOCATION / RETENTION:
OPERATING EFFECTIVENESS RESULT:
LAST REVIEW / NEXT REVIEW:
~~~

## 20. Bài tập vận dụng

### Đề bài

Một tập đoàn có ba pháp nhân LE01, LE02 và LE03. Cùng một nhân viên E017 được gán các vai trò:

| Role | Quyền chính | Phạm vi |
|---|---|---|
| R1 – Vendor Master Maintainer | Tạo/sửa supplier và bank detail | Toàn cục |
| R2 – AP Invoice Processor | Nhập, park và post invoice | LE02 |
| R3 – Payment Releaser | Giải phóng payment batch | LE02 |
| R4 – Buyer | Tạo và sửa PO | LE01 |
| R5 – PO Approver | Phê duyệt PO trong workflow | LE03 |

Các dữ kiện bổ sung:

- Supplier master được dùng chung cho cả ba pháp nhân.
- Người post invoice không bị loại trừ khỏi payment release.
- Workflow PO chỉ cho phép duyệt trong đúng company code và chặn người tạo tự duyệt.
- E017 có một account ERP chính và một account ở bank portal; cả hai đã được liên kết cùng person ID.
- E017 được ủy quyền thay một approver LE02 trong 10 ngày; delegation có thể duyệt payment nhưng chưa được đưa vào báo cáo role thường kỳ.
- Control bù hiện tại chỉ là báo cáo payment cuối ngày do E017 tự xem.

**Yêu cầu:**

1. Liệt kê các quyền hiệu lực của E017 theo person, account, role, pháp nhân và thời gian.
2. Xác định cặp role nào tạo conflict thực thi, conflict tiềm ẩn hoặc không conflict theo dữ kiện.
3. Giải thích ảnh hưởng của supplier master toàn cục tới AP LE02.
4. Phân tích vì sao delegation 10 ngày làm thay đổi kết luận SoD.
5. Đánh giá control bù hiện tại có độc lập và kịp thời không.
6. Đề xuất thứ tự remediation, nêu quyền nào nên thu hồi/tách/giới hạn trước.
7. Nếu doanh nghiệp cần giữ một quyền vì thiếu nhân sự, hãy thiết kế exception và control bù có thời hạn.
8. Đề xuất test case để chứng minh sau remediation không còn self-approval hoặc quyền thanh toán không phù hợp.

### Gợi ý tự đối chiếu

- R2 và R3 cùng LE02 tạo conflict trực tiếp vì E017 có thể post invoice và release payment; việc dùng account khác ở bank portal không làm tách con người.
- R1 toàn cục kết hợp R2 LE02 tạo conflict tiềm ẩn có khả năng thực thi: E017 có thể sửa supplier/bank detail dùng ở LE02 rồi post invoice. Phải kiểm tra quyền phê duyệt thay đổi bank detail và payment path.
- R4 LE01 và R5 LE03 không tự động conflict nếu workflow cưỡng chế company code, không có scope dùng chung và không có delegation. Cần giữ bằng chứng kiểm thử.
- Delegation payment tại LE02 làm E017 có thêm quyền phê duyệt trong 10 ngày; phải đưa vào SoD scan theo validity và transaction scope. Không bỏ qua chỉ vì delegation không xuất hiện trong role report thường kỳ.
- Báo cáo cuối ngày do chính E017 xem không phải kiểm soát bù độc lập. Nó không ngăn payment sai và người dùng có thể bỏ qua cảnh báo.
- Ưu tiên thu hồi delegation không cần thiết; tách R2/R3; giới hạn R1 hoặc tách bank detail maintenance; cấu hình maker-checker theo person ID; chạy lại SoD và negative test.
- Nếu phải giữ một quyền tạm thời, exception phải có người chấp nhận đúng thẩm quyền, thời hạn ngắn, reviewer độc lập, xác minh bank change trước payment, báo cáo đầy đủ và ngày thu hồi cụ thể.

## 21. Checklist nghiệm thu đánh giá SoD

- [ ] Đã liên kết account về person ID thống nhất.
- [ ] Đã thu thập direct, inherited, derived, global, delegated và emergency access.
- [ ] Đã xác định legal entity và các chiều tổ chức của từng permission.
- [ ] Đã kiểm tra quyền dùng chung, service account, API và batch.
- [ ] Conflict library có action, object, scope, điều kiện và owner.
- [ ] Phân tích theo thời gian hiệu lực và hỗ trợ truy vấn lịch sử.
- [ ] Đánh giá từng cặp role và tổ hợp nhiều role.
- [ ] Phân biệt role conflict với transaction violation và false positive.
- [ ] Conflict cùng pháp nhân được đánh giá theo giao dịch thực tế.
- [ ] Quyền ở pháp nhân khác được xác minh scope và shared/global access.
- [ ] Workflow chặn self-approval theo person identity.
- [ ] Có negative test ở backend/API, không chỉ kiểm tra giao diện.
- [ ] Emergency access và delegation có thời hạn, phê duyệt và audit.
- [ ] Conflict ưu tiên cao đã được remove, split hoặc restrict scope.
- [ ] Control bù có reviewer độc lập, tần suất, SLA và evidence.
- [ ] Exception có residual risk, approver, expiry và remediation plan.
- [ ] Recertification và trigger chạy lại SoD đã được thiết lập.
- [ ] Dashboard theo dõi conflict aging, exception, expired access và self-approval attempt.
- [ ] Baseline quyền và sign-off được lưu trước cutover/go-live.

## 22. Ghi nhớ

Đánh giá xung đột nhiệm vụ khi một người kiêm hai vai trò phải bắt đầu từ **con người và toàn bộ quyền hiệu lực**, sau đó xét cặp hành động, phạm vi pháp nhân, chiều tổ chức, thời gian và khả năng thực thi. Hai role ở hai company code khác nhau có thể không xung đột trực tiếp nếu ranh giới được cưỡng chế; nhưng quyền toàn cục, master dùng chung, delegation hoặc giao dịch liên công ty có thể tạo đường kiểm soát xuyên pháp nhân.

Ưu tiên loại bỏ conflict bằng cách tách role, thu hẹp scope và thiết kế workflow maker-checker. Nếu phải dùng kiểm soát bù, kiểm soát đó cần độc lập, kịp thời, đầy đủ và có bằng chứng vận hành. Duy trì SoD đòi hỏi rà soát quyền theo vòng đời nhân sự, kiểm tra giao dịch thực tế, quản lý ngoại lệ có thời hạn và chạy lại phân tích sau mỗi thay đổi quan trọng. Đây là điều kiện để mô hình phân quyền ERP vừa hỗ trợ công việc liên pháp nhân vừa bảo vệ tính độc lập của kiểm soát nội bộ.
