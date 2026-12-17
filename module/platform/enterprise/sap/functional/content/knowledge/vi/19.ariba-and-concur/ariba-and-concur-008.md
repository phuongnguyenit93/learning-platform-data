# Ánh xạ nhân viên, thẻ doanh nghiệp, tạm ứng, thuế, tiền tệ và đối tượng chi phí từ Concur sang kế toán

Báo cáo chi phí tổng cộng 10.000.000 không đồng nghĩa phải trả thêm cho nhân viên 10.000.000. Một phần có thể do công ty chịu trách nhiệm thanh toán thẻ, một phần đã được ứng trước, và một phần là thuế được tách khỏi chi phí. Đúng tổng tiền nhưng sai người nhận, sai tài khoản tạm ứng hoặc sai cost object vẫn là sai nghiệp vụ.

Bài hướng dẫn thiết kế và kiểm chứng ánh xạ từ **Concur Expense** sang hệ thống kế toán SAP trong phạm vi SAP Functional. Người học nối dữ liệu nhân viên, payment type, cash advance, tax, currency và allocation tới actual accounting documents; không kết luận chỉ bằng trạng thái Approved của expense report.

## 1. Mục tiêu và mô hình áp dụng

### 1.1. Kết quả cần đạt

Sau bài, người học có thể:

1. Nối Concur employee/user với đúng company và đối tượng công nợ nhân viên ở kế toán.
2. Phân biệt người kê khai, người chịu chi phí, bên thanh toán và bên được trả tiền.
3. Ánh xạ từng payment type/card program tới đích offset phù hợp.
4. Tách phát hành tạm ứng, chi tiền, sử dụng tạm ứng, hoàn trả và số dư.
5. Kiểm net, tax, reclaim và gross mà không cộng thuế hai lần.
6. Tách transaction, card billing, reimbursement và accounting currencies.
7. Giữ đúng cost object theo allocation và loại đối tượng.
8. Đối chiếu report/financial document/FI references, xử lý reject/retry mà không tạo trùng.

### 1.2. Phạm vi và dữ kiện cần chốt

Bài dùng thiết kế chức năng của ca **CX198** với đích SAP S/4HANA FI/CO. Quy trình chính ghi nhận expense report, tạm ứng nhân viên và phần thẻ do công ty chịu thanh toán. Đây là fixture học tập, chưa phải xác nhận mọi capability đều có trong một tenant.

Trước cấu hình, phải ghi rõ:

~~~text
Concur edition, product và release:
Financial system/deployment/release:
Integration method và version:
Expense Report/Cash Advance có nằm trong scope:
Nguồn tạo và cập nhật employee/user:
Employee payable qua FI, payroll hay kênh khác:
Card programs/payment types thực tế:
Cash advance issuance/use/return model:
Tax và reclaim configuration:
Currency/rounding/posting-date rules:
Cost object types và allocation mapping:
Phản hồi acknowledgment/posting confirmation/payment:
Owner nghiệp vụ và owner tích hợp:
~~~

SAP có các đường tích hợp và tài liệu theo deployment/edition. Không trộn hướng dẫn của S/4HANA Public Edition, on-premise/private edition, SAP ERP, Business ByDesign hoặc một ERP khác thành cùng một cấu hình.

Nếu reimbursement qua payroll, Concur Pay hoặc đơn vị thanh toán khác, cần thiết kế clearing và payment ownership riêng. Không đồng thời trả qua FI và một kênh khác cho cùng khoản chỉ vì cả hai hệ thống đều có chức năng payment.

Không có PRACTICE_CONTEXT riêng được cung cấp. Mọi mã, tài khoản, amounts và điều kiện CX198 là giả lập; các phần mở rộng độc lập, không cộng vào ca chính.

### 1.3. Chứng từ nguồn và chứng từ kế toán

| Đối tượng | Ý nghĩa cần kiểm |
|---|---|
| Concur user/employee profile | Identity, organization, currency và dữ liệu phục vụ ghi sổ |
| Company card transaction | Giao dịch từ chương trình thẻ, assignment và amounts của card feed |
| Expense entry/itemization | Chi tiết khoản chi, loại chi phí, payment type và tax |
| Allocation | Phân bổ amount/cost object của entry hoặc itemization theo cấu hình |
| Cash advance | Khoản ứng, trạng thái phát hành, sử dụng/hoàn trả và số dư |
| Expense report | Tập expense entries và quy trình review/approval |
| Financial document | Đối tượng chuyển tới kế toán theo integration |
| FI/CO document | Actual debit/credit, creditor, tax, currency và cost assignment |
| Payment/clearing | Sự kiện trả tiền/đối trừ, riêng với expense posting |

SAP mô tả expense reports/cash advances được chuyển thành financial documents với document identifiers. Một report có thể tạo nhiều financial documents trong các trường hợp như intercompany hoặc cấu trúc ghi sổ. Vì vậy, không yêu cầu cứng một report luôn chỉ có một FI document. [Definitions — SAP Help](https://help.sap.com/docs/sap-concur/sap-integration-with-concur-solutions-for-sap-s-4hana-cloud-setup-guide/definitions).

## 2. Sáu chiều ánh xạ phải đọc cùng nhau

| Chiều | Câu hỏi chính | Ví dụ lỗi |
|---|---|---|
| Nhân viên/company | Giao dịch thuộc ai và legal entity nào? | Đúng expense nhưng ghi công nợ người khác |
| Payment type/card program | Ai đã chi, ai chịu thanh toán, offset vào đâu? | Thẻ công ty lại trả thêm cho nhân viên |
| Tạm ứng | Đã ứng bao nhiêu, dùng bao nhiêu, còn bao nhiêu? | Đưa tạm ứng thành chi phí lần thứ hai |
| Thuế | Amount nào là tax và được reclaim bao nhiêu? | Gross vào expense rồi vẫn cộng input tax |
| Tiền tệ | Amount/rate/date nào là nguồn chuẩn cho mỗi currency? | Đổi tỷ giá lần thứ hai cho amount đã converted |
| Cost object | Chi phí thuộc cost center/WBS/order nào? | Header default ghi đè allocation của entry |

Một mapping sheet chỉ có Expense Type → G/L là chưa đủ. G/L đúng nhưng credit vào employee payable thay card clearing vẫn sai. Credit đúng nhưng company/cost center không hợp lệ cũng chưa đạt.

### 2.1. Mapping cần cả rule và data contract

Đối với mỗi field/rule:

~~~text
Source object/field/code:
Ý nghĩa và grain: profile/report/entry/itemization/allocation:
Điều kiện áp dụng:
Target object/field:
Lookup hoặc conversion:
Default và precedence:
Required/validity/company restrictions:
Error/fallback khi thiếu:
Version/effective date:
Owner và evidence readback:
~~~

Tên field tùy edition và integration. Không đưa một Custom17, OrgUnit2 hoặc connected-list level từ demo vào production khi chưa đối chiếu tenant thực tế.

### 2.2. Chỉ tiêu cần tách

~~~text
Expense report gross.
Recognized expense.
Recoverable input tax.
Employee reimbursable amount trước advance.
Cash advance applied.
Net employee payable.
Corporate card clearing/liability.
Cash/bank đã chi.
Cost allocation theo object.
~~~

Các chỉ tiêu này là các lớp của cùng giao dịch. Không cộng report gross, employee payable và card payable làm ba khoản spend độc lập.

## 3. Case CX198: dữ kiện chung

### 3.1. Tổ chức, nhân viên và master

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company | C198 |
| Nhân viên | EMP198 |
| Concur employee/user key | CQ-EMP198 |
| Login | login198, chỉ là nhãn học tập |
| Đối tượng payable nhân viên ở ERP | V-EMP198 |
| Reimbursement currency | VND |
| Company/accounting currency của main case | VND |
| Cost centers | CC198A, CC198B, active và thuộc C198 |
| WBS | WBS198-01, active và được phép nhận chi phí trong C198 |
| Thẻ công ty | CARD198, định danh token/masked của lab |
| Card program | CP198, công ty chịu thanh toán |
| Tạm ứng | ADV198, 3.000.000 VND đã chi trước report |
| Report | RPT198 |
| Các payment types của lab | PM-EMP và PM-CARD |
| Other events/FX/discount/fees | Không có trong main case |

PM-EMP và PM-CARD là nhãn đặc tả, không phải mã chuẩn Concur. PM-EMP là nhân viên tự chi được hoàn; PM-CARD là chi phí qua card program công ty thanh toán, offset vào clearing trong fixture.

Tax ở mục 3.2 là điều kiện tính toán đã giả định của lab, không khẳng định thuế suất hoặc quyền khấu trừ của một giao dịch thật.

### 3.2. Ba expense entries

| Entry | Khoản chi | Payment | Gross | Tax tách riêng trong fixture | Expense |
|---|---|---|---:|---:|---:|
| E1 | Lưu trú | PM-EMP | 3.300.000 | 300.000 | 3.000.000 |
| E2 | Di chuyển nội địa | PM-EMP | 1.200.000 | 0 | 1.200.000 |
| E3 | Vé công tác qua CARD198 | PM-CARD | 5.500.000 | 500.000 | 5.000.000 |
| Tổng | | | 10.000.000 | 800.000 | 9.200.000 |

Trong main case, tax 800.000 được giả định recoverable toàn bộ và hạch toán riêng. Không có personal expense, cash advance return hoặc card statement posting trong report này.

### 3.3. Cost allocations

E1 expense net 3.000.000:

~~~text
CC198A: 60% = 1.800.000.
CC198B: 40% = 1.200.000.
~~~

E2 expense 1.200.000 toàn bộ vào CC198A. E3 expense net 5.000.000 toàn bộ vào WBS198-01.

Expected chi phí theo cost object:

~~~text
CC198A: 1.800.000 + 1.200.000 = 3.000.000.
CC198B: 1.200.000.
WBS198-01: 5.000.000.
Tổng expense theo objects: 9.200.000.
Recoverable tax riêng: 800.000.
~~~

Fixture không charge recoverable tax vào expense cost objects. Nếu ERP dùng document splitting hoặc thêm dimensions cho tax/clearing lines, cần đọc actual derivation; không lấy line count hoặc bổ sung dimensions làm phát sinh thêm expense.

### 3.4. Nhãn tài khoản chức năng

| Nhãn | Chức năng |
|---|---|
| EXP-HOTEL | Expense lưu trú |
| EXP-TRANSPORT | Expense di chuyển |
| EXP-AIR | Expense vé công tác |
| TAX-IN | Recoverable input tax theo fixture |
| AP-EMP | Payable của V-EMP198 |
| ADV-EMP | Tài khoản theo dõi tạm ứng nhân viên |
| CARD-CLR | Clearing cho CP198/CARD198 |
| BANK | Bank/cash account dùng để minh họa settlement |

Đây không phải số G/L hoặc hướng dẫn lập hệ thống tài khoản pháp định. Các bút toán trong bài trình bày **logic chức năng**; actual integration có thể tổng hợp, net hoặc tách tài liệu theo configuration. Người kiểm phải chứng minh cùng tác động và references, không ép đúng từng dòng hoặc số tài liệu của ví dụ.

### 3.5. Checkpoint cuối của main case

~~~text
Expense: 9.200.000.
Recoverable tax: 800.000.
Employee reimbursable gross: E1 + E2 = 4.500.000.
Company card portion: E3 = 5.500.000.
Advance đã chi và áp dụng: 3.000.000.
Advance còn mở: 0.
Net employee payable sau apply: 1.500.000.
Card clearing credit: 5.500.000.
Chưa trả phần employee 1.500.000 hoặc settle card 5.500.000.
~~~

Đã có bank outflow 3.000.000 của advance trước report; không ghi thêm bank outflow 10.000.000 chỉ vì report gross là 10.000.000.

## 4. Ánh xạ nhân viên và đối tượng công nợ

### 4.1. Identity khác payment identity

Concur employee ID, login, personnel/person ID, ERP business partner/supplier account và bank/payee setup phục vụ những mục đích khác nhau.

Đối với EMP198, mapping cần chứng minh:

~~~text
CQ-EMP198 → EMP198 → V-EMP198 trong company C198.
Reimbursement currency: VND.
Cost object defaults: được xác nhận.
Kênh reimbursement: FI trong fixture.
Payment details: quản lý tại nguồn được chỉ định.
~~~

Không lấy email hoặc display name làm khóa duy nhất. Hai người có thể cùng tên; email/login có thể thay đổi, còn references lịch sử phải giữ đúng người.

V-EMP198 là tài khoản nghiệp vụ đại diện payable của nhân viên trong fixture. Không cần dùng cùng số ID với Concur employee ID; cần mapping đúng và có thể audit.

### 4.2. Source of truth và quyền cập nhật

Thiết kế phải nêu nguồn nào quản lý:

- Identity, employment status và organization.
- Manager/approver nếu dùng trong Concur.
- Company và ERP payable identity.
- Reimbursement currency.
- Cost object defaults.
- Card assignment.
- Cash advance account information.
- Payment channel và dữ liệu thanh toán.

Không để hai import jobs cùng ghi đè một field mà không có precedence. Cũng không sửa profile cục bộ để invoice/report đi qua rồi import kế tiếp đổi lại.

SAP nêu employee replication là một lựa chọn cần chốt theo mô hình HR/ERP; tài liệu đào tạo cũng có giới hạn theo deployment. Do đó, trước tiên chọn phương pháp maintenance được hỗ trợ, sau đó kiểm identity và dữ liệu downstream. [Setting up Employee Replication — SAP Learning](https://learning.sap.com/courses/integrating-sap-with-concur-solutions-expense-edition-ics/setting-up-employee-replication_cf7a5c57-6d32-4699-8599-c7dc2bd27f8b).

### 4.3. Validity theo company và ngày

V-EMP198 phải có scope/accounting setup phù hợp C198 ở thời điểm posting. Một tài khoản có ở ERP không tự chứng minh được dùng cho company khác hoặc không bị block.

Clone MOVE198 chuyển nhân viên từ C198 sang C298. Cần thiết kế:

1. Effective date và report/expense dates.
2. Company nguồn được snapshot trên report.
3. Payable account và payment channel áp dụng.
4. Cost object validity trước/sau chuyển.
5. Báo cáo cũ đã approved/posted xử lý thế nào.
6. Có intercompany process được hỗ trợ hay không.

Không dùng company hiện tại trong profile để tự viết lại mọi report lịch sử. Không post sang C298 chỉ vì lookup theo login hôm nay trả về công ty mới.

### 4.4. Termination, khóa user và report còn mở

Ngừng cho nhân viên đăng nhập không tự xóa khoản payable hoặc advance còn mở. Cần quy trình cho reports pending, card transactions chưa vào report, advances chưa tất toán và final reimbursement.

Owner HR/identity chịu trạng thái user; Finance/AP chịu balances và settlement. Không dùng việc user inactive để loại report posted khỏi liability reconciliation.

### 4.5. Data contract cho employee

| Field/ngữ nghĩa | Expected CX198 | Kiểm tại đích |
|---|---|---|
| Employee/user key | CQ-EMP198 | Nối report đúng EMP198 |
| Company | C198 | FI company đúng |
| Employee payable | V-EMP198 | Vendor/BP line đúng creditor |
| Currency | VND | Employee reimbursement và payable currency phù hợp |
| Advance account/key | ADV-EMP/ADV198 | Balance và usage nối đúng nhân viên |
| Default cost object | Theo policy | Không ghi đè allocation đã chọn |
| Active/validity | Hợp lệ cho ca | Không bỏ validation tại posting |
| Payment channel | FI | Không trả đồng thời qua kênh khác |

### 4.6. Đúng amount nhưng sai creditor

Nếu RPT198 tạo AP-EMP 4.500.000 cho V-EMP298, bút toán vẫn cân nhưng FAIL. Sửa cost center không chữa sai creditor.

Cần kiểm source employee fields, vendor determination/mapping và scope company. Sau correction, đọc target/reference/history; không chỉ đổi tên hiển thị ở report.

## 5. Payment type và thẻ doanh nghiệp

### 5.1. Tên payment type không đủ để xác định credit account

Một thẻ mang tên doanh nghiệp không tự chứng minh công ty là bên trực tiếp thanh toán mọi giao dịch. Cần đọc card program, billing/payment responsibility và configuration thật.

| Nhóm chức năng | Ai chi/trách nhiệm trong thiết kế? | Câu hỏi cho mapping |
|---|---|---|
| Cash/out-of-pocket | Nhân viên đã chi khoản được hoàn | Employee payable nào và bao nhiêu? |
| Cá nhân chịu billing và tự trả | Nhân viên chịu thanh toán theo chương trình | Có vào employee reimbursement không? |
| Công ty thanh toán card program | Công ty trả card provider theo quy trình | Clearing hoặc card creditor nào, lúc nào settle? |
| Individually billed/company paid | Billed và paid chia trách nhiệm | Connector hỗ trợ cơ chế nào và credit party nào? |
| Company-paid khác | Công ty trả trực tiếp hoặc đích offset đặc thù | Supported payment type và offset behavior là gì? |
| Personal/non-reimbursable | Khoản riêng, không được ghi như business expense | Theo dõi employee receivable/card liability hoặc loại khỏi reimbursement ra sao? |

Các chữ viết tắt như IBIP, IBCP hoặc CBCP phải được giải nghĩa theo tài liệu và program thực tế. Không đổi tên hiển thị của một payment type để giả lập một cơ chế settlement khác.

Một số hướng dẫn/release có phạm vi hỗ trợ payment types khác nhau. Đối chiếu đúng integration/deployment/version trước khi kết luận Company Paid hoặc IBCP đã được hỗ trợ. Tài liệu Definitions của S/4HANA Cloud nêu các posting types/offset khác nhau giữa cash/IBIP và company-paid; bài chỉ dùng pattern CARD-CLR đã xác nhận trong fixture. [Definitions — SAP Help](https://help.sap.com/docs/sap-concur/sap-integration-with-concur-solutions-for-sap-s-4hana-cloud-setup-guide/definitions).

### 5.2. Ma trận payment của CX198

| Payment label trong lab | Source amount | Debit logic | Credit logic |
|---|---:|---|---|
| PM-EMP, E1 | 3.300.000 | EXP-HOTEL 3.000.000 + TAX-IN 300.000 | AP-EMP 3.300.000 |
| PM-EMP, E2 | 1.200.000 | EXP-TRANSPORT 1.200.000 | AP-EMP 1.200.000 |
| PM-CARD, E3 | 5.500.000 | EXP-AIR 5.000.000 + TAX-IN 500.000 | CARD-CLR 5.500.000 |

Bảng không tạo bank payment. Offset CARD-CLR chưa phải employee payable và không được thêm vào số tiền hoàn nhân viên.

Một report có thể chứa cả PM-EMP và PM-CARD. Không chọn credit account cho cả report chỉ dựa trên một header payment field nếu source financial data phân loại theo entry.

### 5.3. Card feed, card assignment và report matching

Data contract của CARD198:

~~~text
Card program và payment code:
Token/masked card identifier:
Employee assignment và thời gian hiệu lực:
Card transaction ID:
Transaction date và card posting date:
Merchant/currency/transaction amount:
Billing/posted currency và amount:
Report/entry matched:
Personal/business flag:
Account/clearing determination:
Statement/payment references nếu có:
~~~

Không cần xuất số thẻ đầy đủ để kiểm mapping. Token hoặc masked ID theo công cụ được cấp là đủ để nối giao dịch với program/nhân viên trong scope.

Một transaction được import vào Available Expenses chưa chứng minh đã thành expense posted. Ngược lại, một ảnh hóa đơn thủ công và giao dịch feed của cùng khoản không được ghi thành hai expenses nếu chúng đã được match.

Clone CARD-MATCH198 có một vé E3 trị giá 5.500.000, một e-receipt và một card transaction. Expected là một khoản chi E3 với evidence ghép đúng, không phải 11.000.000.

### 5.4. Card charge chưa vào report

Một giao dịch thẻ chưa được kê khai có thể vẫn cần theo dõi liability/accrual theo quy trình kế toán riêng. Bài không coi report queue là toàn bộ số dư thẻ doanh nghiệp.

Nếu tổ chức ghi card statement trước report, phải có cơ chế clearing/accrual cho report posting để không ghi expense lần hai. Thiết kế phải nêu trình tự:

~~~text
Card feed vào Concur.
Statement/accrual ở kế toán nếu có.
Expense report approved/posted.
Clearing giữa statement và report.
Card settlement/payment.
Residual và aging.
~~~

Trong main CX198, chưa có statement/accrual posting trước report. Vì vậy, E3 debit expense/tax và credit CARD-CLR. Không áp bút toán này nguyên xi vào một môi trường đã debit expense từ card statement mà chưa xác nhận offset design.

### 5.5. Hai cách thanh toán card không được trộn

Main case dùng clearing. Một thiết kế khác có thể dùng payable tới card provider hoặc bước chuyển clearing sang provider payable.

Ví dụ settlement logic riêng của fixture:

~~~text
Khi statement/liability được đối chiếu:
Nợ CARD-CLR: 5.500.000
    Có AP-CARD-PROVIDER: 5.500.000

Khi trả provider:
Nợ AP-CARD-PROVIDER: 5.500.000
    Có BANK: 5.500.000
~~~

Hoặc dùng một đường settle clearing được hỗ trợ khác. Hai cách là lựa chọn thiết kế, không phải các bước cộng thêm bắt buộc. Nếu dùng direct settlement thì không ghi lại liability cùng amount qua một tuyến thứ hai.

Card provider là bên settlement của program; merchant trên hóa đơn có thể là bên cung cấp hàng/dịch vụ. Không thay employee vendor bằng tên merchant để giải quyết card clearing.

### 5.6. Personal corporate-card expense

Clone PERSONAL198 độc lập: card transaction 500.000 là chi tiêu riêng, công ty vẫn chịu thanh toán provider theo program. Đề fixture quy định theo dõi khoản nhân viên phải hoàn lại, không ghi business expense.

Logic chức năng:

~~~text
Nợ employee receivable/personal clearing: 500.000
    Có CARD-CLR: 500.000
~~~

Khi thu hồi, dùng quy trình repayment/offset được xác nhận. Không ghi thêm employee reimbursement 500.000. Không coi đánh dấu Personal đồng nghĩa card liability đối với provider biến mất.

Cơ chế actual personal-expense posting và recovery phụ thuộc payment type/integration. Chưa xác minh capability thì ghi BLOCKED/NOT RUN cho clone, không tự tạo journal thay quy trình.

### 5.7. Refund và chargeback

Clone REFUND198 là refund card 1.100.000, cùng reference với khoản trước đó; fixture giả định tax 100.000 và expense 1.000.000 được điều chỉnh tương ứng.

Cần kiểm:

- Refund/credit amount và sign.
- Original card transaction/report references.
- Expense/tax reversal treatment.
- Card clearing debit thay vì employee reimbursement.
- Statement settlement hoặc outstanding credit.
- Currency/rate nếu refund khác ngày hoặc billing amount.

Refund trên card không tự nghĩa tiền được trả vào tài khoản cá nhân nhân viên. Credit từ supplier không tự là bank refund đã thực hiện.

## 6. Ánh xạ expense type và account code

### 6.1. Expense type không phải toàn bộ account determination

CX198 có:

| Expense type | Account label | Điều kiện khác |
|---|---|---|
| Lưu trú | EXP-HOTEL | Tax/reclaim và allocation của E1 |
| Di chuyển | EXP-TRANSPORT | E2 không tax trong fixture |
| Vé công tác | EXP-AIR | Payment PM-CARD, WBS198-01 |

Account code có thể phụ thuộc company, expense type và các dimensions được thiết kế. Payment type quyết định offset; tax mapping quyết định tax lines; cost object mapping quyết định CO assignment.

Không map mọi khoản công tác vào một G/L chỉ để tài liệu cân. Không sửa account code của tax hoặc advance thành expense code để vượt lỗi validation.

SAP yêu cầu expense types dùng valid SAP G/L account codes và tax fields tương ứng trong cấu hình tài chính theo guide của integration. [Financial Posting Configuration — SAP Help](https://help.sap.com/docs/sap-concur/sap-integration-with-concur-solutions-for-sap-s-4hana-cloud-setup-guide/financial-posting-configuration).

### 6.2. Itemization và allocations

Một expense entry có thể itemize nhiều loại chi phí. Ví dụ hotel bill có room charge, meal hoặc personal item; không tự gán tất cả theo header expense type nếu itemizations có account/tax khác.

Main E1 không có thêm itemization ngoài net/tax và hai allocations đã nêu. Extension itemized cần fields/keys và expectations riêng.

Kiểm grain của mapping:

~~~text
Report header defaults.
Expense entry values.
Itemization-specific values nếu có.
Allocation values.
Tax/reclaim components.
Payment/offset classification.
~~~

“Cost center ở header là A” không cho phép bỏ allocation B ở E1. “Report có hotel entry” cũng không chứng minh mọi debit line phải vào EXP-HOTEL.

## 7. Tạm ứng: phát hành khác chi phí

### 7.1. Bốn sự kiện phải tách

| Sự kiện | Ý nghĩa | Chưa chứng minh |
|---|---|---|
| Yêu cầu/phê duyệt advance | Được phép ứng theo policy | Tiền đã chi |
| Financial posting của advance | Ghi nhận khoản phải trả/tạm ứng theo design | Bank transfer đã hoàn tất |
| Chi advance | Tiền thực chi cho nhân viên | Đã có chi phí hợp lệ |
| Apply/return | Quyết toán khoản ứng bằng expenses hoặc hoàn lại | Mọi remaining amount đều tự biến mất |

Concur cho phép cash advance offset phần out-of-pocket/non-personal phù hợp payment type theo configuration. Không dùng phần thẻ công ty của CX198 để tiêu advance nhân viên. [Account for a Cash Advance — SAP Help](https://help.sap.com/docs/concur-expense/concur-expense-standard-edition-end-user-help/account-for-cash-advance).

### 7.2. Advance ADV198 trước report

Fixture: advance 3.000.000 đã được phát hành hợp lệ và đã chi qua FI. Để trình bày logic, tách hai sự kiện:

~~~text
Advance financial posting:
Nợ ADV-EMP: 3.000.000
    Có AP-EMP: 3.000.000

Advance payment:
Nợ AP-EMP: 3.000.000
    Có BANK: 3.000.000
~~~

Sau đó:

~~~text
ADV-EMP debit balance: 3.000.000.
AP-EMP của advance: 0 sau payment/clearing.
Bank outflow đã có: 3.000.000.
Expense từ advance issuance: 0.
~~~

Actual integration có thể dùng cơ chế tài khoản/clearing khác. Cần xác nhận tài khoản theo dõi advance và payment references; không ghi thêm hai lần nếu source đã tạo các effects này.

### 7.3. Report posting trước khi apply advance

Ba entries E1/E2/E3 tạo logic:

~~~text
Nợ EXP-HOTEL: 3.000.000
Nợ EXP-TRANSPORT: 1.200.000
Nợ EXP-AIR: 5.000.000
Nợ TAX-IN: 800.000
    Có AP-EMP: 4.500.000
    Có CARD-CLR: 5.500.000
~~~

Đây là presentation trước netting advance để nhìn rõ sources. Tổng debit/credit 10.000.000.

Không thêm Nợ expense 3.000.000 vì “đã ứng trước”. Advance là nguồn tài trợ, không phải một khoản hotel/taxi mới.

### 7.4. Apply ADV198

Eligible employee expenses E1+E2 là 4.500.000, đủ dùng toàn advance 3.000.000.

Logic apply:

~~~text
Nợ AP-EMP: 3.000.000
    Có ADV-EMP: 3.000.000
~~~

Checkpoint:

~~~text
AP-EMP của report: 4.500.000 - 3.000.000 = 1.500.000.
ADV-EMP: 3.000.000 - 3.000.000 = 0.
CARD-CLR: 5.500.000, không bị advance này giảm.
Expense: 9.200.000.
Tax: 800.000.
~~~

Actual FI document có thể net AP và thể hiện advance usage ngay trong cùng lần post hoặc nhiều tài liệu. Không yêu cầu phải có một journal riêng đúng như minh họa; cần bridge tổng effects và references ADV198/RPT198.

### 7.5. Bridge main case

~~~text
Expense 9.200.000 + tax 800.000 = report gross 10.000.000.

Employee gross 4.500.000 + card 5.500.000 = 10.000.000.

Advance đã chi 3.000.000
+ employee payable còn 1.500.000
+ card clearing chưa settle 5.500.000
= 10.000.000.
~~~

Vế cuối nối phần đã tài trợ và phần chưa thanh toán tại checkpoint; không phải ba khoản expense độc lập.

Nếu sau đó trả employee 1.500.000:

~~~text
Nợ AP-EMP: 1.500.000
    Có BANK: 1.500.000
~~~

AP employee mới về 0 cho scope này; report expense không tăng thêm. Main checkpoint chưa thực hiện payment này.

### 7.6. Advance lớn hơn eligible expenses

Clone ADV-HIGH198 độc lập:

~~~text
Advance đã chi: 6.000.000.
Eligible employee expenses: 4.500.000.
Company-card E3: 5.500.000.
Apply advance: 4.500.000.
Net employee payable: 0.
Advance còn chưa quyết toán: 1.500.000.
~~~

Không áp hết 6.000.000 bằng cách trừ sang card expense. Không tự ghi employee payable −1.500.000 rồi coi đã thu hồi tiền.

Fixture cho phép giữ số dư advance hoặc return theo policy đã chốt. Nếu return toàn residual và thực thu bank:

~~~text
Nợ BANK hoặc tài khoản nhận hoàn ứng theo design: 1.500.000
    Có ADV-EMP: 1.500.000
~~~

Phải có sự kiện nhận tiền/clearing tương ứng. Một dòng Cash Advance Return trong report không tự chứng minh tiền đã vào bank; target có thể cần clearing trung gian theo supported process.

### 7.7. Advance nhỏ, không advance và nhiều advance

Các clone độc lập với report gross vẫn 10.000.000:

| Clone | Advance available/applied | Employee payable sau apply | Advance residual |
|---|---:|---:|---:|
| ADV-NONE | 0 | 4.500.000 | 0 |
| ADV-SMALL | 1.000.000 | 3.500.000 | 0 |
| ADV-MAIN | 3.000.000 | 1.500.000 | 0 |
| ADV-HIGH | 6.000.000 / apply 4.500.000 | 0 | 1.500.000 |

Nhiều advances cần allocation và references riêng. Một advance không được áp 3.000.000 vào hai reports rồi credit ADV-EMP tổng 6.000.000 khi chỉ có 3.000.000 available.

Không lấy số dư advance hiện tại để thay amount đã apply trong lịch sử. Giữ advance ID, report use/return records và cumulative balance.

### 7.8. Company-card cash withdrawal khác employee-initiated advance

Rút tiền mặt bằng thẻ công ty có source card transaction, billing liability và currency khác một advance do employee request. Không dùng bút toán AP-EMP issuance của main case cho mọi card cash advance.

Nếu triển khai card cash advance, phải xác nhận support/version, account code, card transaction mapping, expense eligibility, issued/confirmed state và return behavior. Chưa có fixture thì NOT RUN, không coi tests ADV198 đã bao phủ.

## 8. Cấu hình và xác minh payment/advance

### 8.1. Mapping register

| Dimension | Expected CX198 | Validation trọng tâm |
|---|---|---|
| Employee | CQ-EMP198 → V-EMP198/C198 | Không sai người/company |
| PM-EMP | Credit AP-EMP | Eligible reimbursement trước advance 4.500.000 |
| CP198/PM-CARD | Credit CARD-CLR | Không thêm employee payable 5.500.000 |
| ADV198 issuance | Theo dõi ADV-EMP | Không đưa vào expense |
| ADV198 usage | Offset employee amount | Không offset card portion |
| Advance return | Giảm balance với đúng source | Không giả định cash receipt từ status |
| Payment channel | FI trong fixture | Không trả trùng với payroll/Concur Pay |

### 8.2. Chứng cứ cần đọc

~~~text
Concur employee/profile/company/payment data.
Payment type code và card program settings.
Card transaction/report/entry matching.
Advance ID, issue/payment/usage/return records.
Financial document identifiers.
Actual AP/clearing/advance accounts và amounts.
Payment/clearing references trong scope.
Posting feedback/confirmation.
~~~

Nếu tài liệu chưa đủ rõ về một payment type, dừng ở thiết kế và kiểm supported scope trước khi post. Không sửa code nguồn hoặc ép G/L mapping chỉ để integration chấp nhận một behavior không được hỗ trợ.

## 9. Thuế: map code và amount cùng ngữ nghĩa

### 9.1. Không dùng tỷ lệ làm toàn bộ tax mapping

Hai tax codes có thể cùng tỷ lệ số học nhưng khác country, tax treatment, recoverability hoặc account determination. Không map chỉ bằng “cùng 10%”.

Data contract thuế cần:

~~~text
Expense type và tax authority/context:
Country/location/date của giao dịch:
Net/gross và inclusive/exclusive basis:
Tax amount/components:
Recoverable/reclaim amount và rate:
Nonrecoverable portion:
ERP tax code/condition mapping theo integration:
Tax jurisdiction nếu áp dụng:
Currency và precision:
Receipt/evidence requirements theo policy đã chốt:
Owner tax configuration:
~~~

Bài không xác định điều kiện pháp lý khấu trừ. Với giao dịch thật, tax owner cung cấp expected codes, amounts và evidence theo phạm vi tổ chức.

### 9.2. Tax amount khác reclaim amount

Trong main E1:

~~~text
Gross: 3.300.000.
Net expense trước nonrecoverable portion: 3.000.000.
Tax: 300.000.
Recoverable tax theo fixture: 300.000.
Nonrecoverable portion: 0.
~~~

Trong main E3 tương tự: gross 5.500.000, expense 5.000.000, recoverable tax 500.000.

Không debit EXP-HOTEL 3.300.000 rồi debit TAX-IN thêm 300.000 mà vẫn credit AP-EMP 3.300.000. Cách đó hoặc mất cân, hoặc tạo một offset giả để che ghi expense/tax trùng.

### 9.3. Code fields phải đối chiếu đúng guide

Trong cấu hình Concur–SAP, các trường tax condition và tax reclaim code có ý nghĩa cụ thể theo integration/localization. Không mặc định mọi field chứa chữ Tax Code đều nhận cùng một mã FI tax code.

SAP guide mô tả cập nhật account codes và tax configuration để khớp SAP financial system. Nếu có tax-code replication, cần biết field nào do ERP quản lý và không sửa cục bộ như field tự do. [Financial Posting Configuration — SAP Help](https://help.sap.com/docs/sap-concur/sap-integration-with-concur-solutions-for-sap-s-4hana-cloud-setup-guide/financial-posting-configuration).

Một release note của SAP mô tả xuất tax codes từ S/4HANA Public Cloud vào Concur và thay đổi các ERP Tax Code/ERP Reclaim Tax Code fields tương ứng. Đây là capability phải kiểm theo release/edition của tenant, không dùng menu cũ để suy quyền sửa code. [Export of Tax Configuration from S/4HANA Public Cloud to SAP Concur — SAP Help](https://help.sap.com/docs/concur-expense/concur-expense-standard-edition-release-notes/export-of-tax-configuration-from-s-4hana-public-cloud-to-sap-concur).

### 9.4. Mapping matrix thuế của CX198

| Entry | Tax treatment của lab | Expected FI |
|---|---|---|
| E1 | Tax 300.000 recoverable toàn bộ | Expense 3.000.000, TAX-IN 300.000 |
| E2 | Không có tax trong fixture | Expense 1.200.000, tax 0 |
| E3 | Tax 500.000 recoverable toàn bộ | Expense 5.000.000, TAX-IN 500.000 |

Tax labels của lab không là mã thuế pháp định. Tenant phải map sang mã hợp lệ của C198 và scope tương ứng.

Không lấy E2 tax 0 để kết luận “mọi taxi không có thuế”. Đó chỉ là dữ kiện của case; loại giao dịch không tự thay expected tax của hóa đơn thật.

### 9.5. Nonrecoverable-tax clone

Clone TAX-NR198 độc lập, cùng gross/payment split/advance như main nhưng toàn tax 800.000 không được reclaim trong fixture.

Expected logic:

~~~text
Expense E1: 3.300.000.
Expense E2: 1.200.000.
Expense E3: 5.500.000.
Total expense: 10.000.000.
Recoverable tax riêng: 0.

Employee gross: 4.500.000.
Card clearing: 5.500.000.
Advance apply: 3.000.000.
Net employee payable: 1.500.000.
~~~

Nếu nonrecoverable tax được capitalized hoặc phân loại theo process khác, cần fixture riêng. Trong TAX-NR198, cả ba khoản là expense, không mua asset/inventory.

Cost allocations của clone giữ tỷ lệ của từng entry:

~~~text
E1 gross expense:
  A60% = 1.980.000.
  B40% = 1.320.000.
E2 expense A: 1.200.000.
E3 expense WBS: 5.500.000.

A total: 3.180.000.
B total: 1.320.000.
WBS total: 5.500.000.
Tổng: 10.000.000.
~~~

Gross payable không đổi chỉ vì tax chuyển từ recoverable account sang expense. Không giảm số tiền trả nhân viên 300.000 của E1 chỉ vì tổ chức không reclaim được tax đó.

### 9.6. Partial reclaim và foreign tax

Nếu chỉ một phần tax được reclaim, cần phân tách recoverable amount và nonrecoverable amount trước khi phân bổ expense. Không làm tròn reclaim từng allocation một cách tùy ý rồi cộng lại khác source tax.

Foreign tax cần country/location/tax treatment và code phù hợp. Không đổi mọi expense ngoài nước về domestic tax code để interface post được. Một no-tax/non-domestic mapping cũng phải là lựa chọn được tax owner xác nhận, không phải fallback che missing tax configuration.

### 9.7. Tax validation tại đích

Kiểm actual:

1. Company/country/context và tax code phù hợp.
2. Tax base và amount giữ đúng gross/net basis.
3. Reclaim amount không vượt tax source.
4. Nonrecoverable phần nào vào expense hoặc đích được thiết kế.
5. Employee/card offset vẫn bằng gross hợp lệ.
6. Total debit/credit cân theo currency.
7. Tax lines và expense cost objects không bị join/cộng trùng.
8. Evidence đúng receipt/entry/version.

Một tài liệu FI cân không tự chứng minh tax code đúng. Một tax code đúng nhưng tax amount sai hoặc thiếu reclaim split cũng FAIL.

## 10. Tiền tệ: mỗi amount cần currency và basis

### 10.1. Các currency thường phải phân biệt

| Currency context | Câu hỏi |
|---|---|
| Transaction currency | Hóa đơn/giao dịch gốc định giá bằng tiền gì? |
| Card billing/posted currency | Issuer ghi nợ program bao nhiêu và bằng tiền gì? |
| Employee reimbursement currency | Nhân viên được hoàn theo currency nào? |
| Financial document currency | Tài liệu gửi/post sang kế toán dùng currency gì? |
| Company/local currency | Kế toán company biểu diễn amounts theo tiền gì? |
| Group/reporting currency | Báo cáo/ledger khác chuyển đổi thế nào? |

Tên gọi và dữ liệu cụ thể phụ thuộc solution. Không cộng 100 USD với 2.500.000 VND như cùng một amount hoặc coi chúng là hai expenses.

SAP Concur phân biệt exchange-rate processing và các currency liên quan tới thẻ/tạm ứng; cần cấu hình rates phù hợp và nguồn amount theo loại giao dịch. [Exchange Rates — SAP Help](https://help.sap.com/docs/concur-expense/concur-expense-professional-edition-administration-guides/exchange-rates).

### 10.2. Main case không có FX

RPT198 dùng VND cho source amounts, reimbursement, financial document và company currency trong fixture. Vì vậy, không có FX difference trong phép tính chính.

Đây là cách cô lập payment/advance/tax/allocation. Nó không chứng minh hệ thống đã xử lý đúng multi-currency. Các FX clones sau độc lập với main.

### 10.3. Clone FX-EMP198

Nhân viên chi 100 USD, không tax/advance/card trong clone. Fixture quy định reimbursement VND theo rate 25.000 VND/USD:

~~~text
Transaction: 100 USD.
Reimbursement: 100 × 25.000 = 2.500.000 VND.
FI document currency của clone: VND.
Expense debit: 2.500.000 VND.
AP-EMP credit: 2.500.000 VND.
~~~

Giữ transaction amount 100 USD và rate/date/source như evidence. Nếu financial data đã có reimbursement amount 2.500.000 VND, không nhân thêm 25.000 lần nữa.

Không lấy tỷ giá ngày kiểm bài trên Internet hoặc tỷ giá hôm nay để thay rate fixture. Các số rate ở đây là giả lập; không mô tả thị trường hay quy định tỷ giá.

### 10.4. Clone FX-CARD198

Card program công ty thanh toán, original transaction 100 USD. Issuer billing amount của fixture là 2.530.000 VND; không có tax/fee line riêng ngoài dữ kiện.

Expected design của clone dùng billing/posted VND amount đã được xác nhận làm amount card report/FI:

~~~text
Expense debit: 2.530.000 VND.
CARD-CLR credit: 2.530.000 VND.
Employee payable: 0.
Original transaction retained: 100 USD.
~~~

Không lấy rate của FX-EMP198 để ép card expense xuống 2.500.000 rồi gọi phần 30.000 là lỗi. Chênh này phải được giải thích bởi card billing basis; nếu phí được tách hoặc có separate FX rule, cần dữ liệu thật và expected riêng.

Card original amount, billing amount và reimbursement/display amounts có thể đều hiện trong source. Chỉ chọn trường amount đúng cho posting design; không cộng cả ba.

### 10.5. FI currency conversion có thể là bước khác

Nếu FI document currency khác company/group currency, ERP có thể dùng rate type/date riêng cho các currency đó. Đây là chuyển đổi accounting, khác việc Concur đã quy đổi expense sang reimbursement currency.

Mapping specification phải nêu:

~~~text
Amount source được gửi tới FI:
Document currency:
Local/group currencies:
Exchange-rate type/date và nguồn:
Có truyền rate/local amounts hay ERP derive:
Hành vi nếu source và target rate khác:
FX accounts nếu có settlement differences:
Stored precision và rounding:
~~~

Không gắn mọi chênh currency vào G/L expense. Settlement FX hoặc translation difference cần source và loại tài khoản theo design.

### 10.6. Posting date và rate date

Giữ expense transaction date, card posting date, report submit/approval/payment-processing dates, document date, FI posting date và extraction time.

Chọn FI posting date trong integration là quyết định chức năng có ảnh hưởng kỳ và rate derivation; không tự chọn ngày hôm nay hoặc backdate để tránh period closed.

Nếu report approved tháng trước nhưng import tháng này, cần xác định posting-date rule. Một profile currency đổi sau chuyến đi cũng cần snapshot/effective-date policy, không tự revalue mọi report cũ.

### 10.7. Currency precision

Mã currency giống nhau chưa đủ chứng minh scale đúng. Source và target có thể có cách biểu diễn decimals theo interfaces/configuration.

Kiểm:

- Raw numeric amount và currency code.
- Stored precision so với display precision.
- Entry/itemization/allocation rounding.
- Tax/reclaim rounding.
- Total financial document.
- Residual handling được chốt trước.
- Amount sign cho credit/refund/advance return.

Clone ROUND198: amount 101 đơn vị tiền của lab chia 50/50; fixture quy định whole-unit allocations 51/50. Không tự làm tròn cả hai thành 51 rồi post tổng 102. Quy tắc này là giả định kiểm, không phải default SAP.

## 11. Đối tượng chi phí và allocation mapping

### 11.1. Cost object type là một phần của khóa

CC198A là cost center; WBS198-01 là project WBS. Không map cả hai vào một target field cost center chỉ vì cùng xuất hiện trong connected list.

Data contract tối thiểu:

~~~text
Source list và hierarchy levels:
Financial system/company:
Cost object type:
Object ID/code và description:
Controlling/project context nếu cần:
Validity/status:
Real/statistical assignment:
Allowed G/L/expense type combinations:
Header/entry/allocation field mapping:
Default/override precedence:
~~~

Hai objects có cùng code nhưng khác type/system/company không được coi là một. Không dùng description để join khi codes/hierarchy mới là khóa.

### 11.2. Replication và employee defaults

Cost objects cần tồn tại/được cung cấp trong scope trước khi user defaults hoặc reports tham chiếu tới chúng. Lịch cập nhật phải phản ánh dependencies và effective dates của nguồn.

Tài liệu implementation mapping của SAP dành phần riêng cho cost object types, connected-list structure, employee/vendor determination và allocation mapping. Đây là các quyết định phải ghi rõ trước thử Financial Posting. [Explaining the Implementation Mapping Document — SAP Learning](https://learning.sap.com/courses/integrating-sap-with-concur-solutions-expense-edition-ics/explaining-the-implementation-mapping-document_a243a0a9-aef6-4631-980d-fe0ab29c0d8b).

Không kết luận mọi cost object type đều có trong mọi deployment. Chốt capability của integration/version; nếu một order type không được hỗ trợ thì cần design riêng, không đổi nhãn thành cost center để gửi.

### 11.3. Default không ghi đè actual allocation

Employee default của EMP198 có thể là CC198A. Tuy nhiên:

- E1 đã split A60/B40.
- E2 vào A.
- E3 vào WBS198-01.

Header/profile A không được thay toàn report bằng A. Phải đọc financial document tại grain allocation/itemization được integration dùng.

Nếu source report hiện split đúng nhưng payload chỉ có header default, kiểm field mapping và export semantics. Nếu payload đúng nhưng ERP sai, kiểm inbound mapping/derivation và validity.

### 11.4. Gross allocation khác expense allocation

Một interface có thể biểu diễn allocation amounts theo gross. Với E1, gross split tương ứng:

| Segment | Gross | Recoverable tax theo tỷ lệ fixture | Expense net |
|---|---:|---:|---:|
| A60% | 1.980.000 | 180.000 | 1.800.000 |
| B40% | 1.320.000 | 120.000 | 1.200.000 |
| Tổng | 3.300.000 | 300.000 | 3.000.000 |

Bảng giúp kiểm data semantics; không bắt FI phải có hai tax lines đúng như bảng. Nếu tax được tổng hợp thành một line, bridge vẫn phải giữ expense net và tax totals đúng.

Không post gross A1.980.000/B1.320.000 như expense rồi thêm tax300.000. Cũng không lấy percentage của cả report để phân bổ chỉ vì E1 có split60/40.

### 11.5. Expected CO của main case

| Expense account | Cost object | Amount |
|---|---|---:|
| EXP-HOTEL | CC198A | 1.800.000 |
| EXP-HOTEL | CC198B | 1.200.000 |
| EXP-TRANSPORT | CC198A | 1.200.000 |
| EXP-AIR | WBS198-01 | 5.000.000 |
| Tổng | | 9.200.000 |

TAX-IN 800.000 được tách riêng theo fixture. Employee payable, card clearing và advance balance không phải expense cost-center totals.

Nếu FI document splitting tạo thêm profit center/segment dimensions, cần phân biệt derived reporting dimensions với real CO receiver. Không cộng một amount lần nữa chỉ vì nó mang cả cost center và profit center.

### 11.6. Statistical object và intercompany

Nếu một cost center đi cùng order/WBS, thiết kế phải chỉ rõ real/statistical assignment và G/L/CO restrictions. Không coi việc có hai object fields là hai lần expense.

Intercompany report cần company determination, cost receiver, balancing/intercompany accounts và tài liệu được hỗ trợ. Nó có thể tạo nhiều financial/FI documents, vì vậy reconcile ở report scope với company/currency tương ứng.

Main CX198 chỉ C198; không tự post cost object của C298 rồi trông chờ hệ thống tự tạo intercompany đúng.

### 11.7. Inactive hoặc closed cost object

Clone CLOSED-WBS198: WBS198-01 bị khóa trước posting. Source report có thể còn value do snapshot/import lag.

Expected:

1. Không tự thay bằng CC198A để post qua.
2. Ghi target validation/error và report state.
3. Master/project owner xác nhận object/status.
4. Business owner xác nhận object thay thế nếu cần.
5. Correction tại nguồn được phép, đủ approval nếu thay đổi phân bổ.
6. Reprocess và đọc actual target.
7. Giữ lịch sử original/corrected mapping.

Có trong dropdown không chứng minh target sẽ chấp nhận tại mọi thời điểm. Approved report không bỏ qua validity của target accounting.

## 12. Financial Posting và feedback loop

### 12.1. Import, acknowledgment, posting và confirmation khác nhau

Một quy trình có thể có các checkpoint:

~~~text
Report/advance đủ điều kiện trong Concur.
Financial document vào queue.
Integration lấy/import document.
Acknowledgment xác nhận tiếp nhận theo protocol.
ERP validation và actual posting.
Posting confirmation/feedback về Concur.
Payment/remittance update nếu nằm trong scope riêng.
~~~

SAP Learning nhấn mạnh process chạy xong không tự nghĩa expenses đã posted; cần Document Protocol và Posted Document để đọc accounts, amounts và cost objects. [Setting Up Financial Posting — SAP Learning](https://learning.sap.com/courses/integrating-sap-with-concur-solutions-expense-edition-ics/setting-up-financial-posting_e361781a-0b30-4a01-9c87-55ce60d05db3).

Không dùng acknowledgment làm bằng chứng bank transfer. “Processing Payment” theo workflow/integration cũng không đủ chứng minh nhân viên đã nhận tiền.

### 12.2. Mapping register phải gắn với actual financial data

Lưu:

~~~text
Report ID/version.
Financial document ID/type.
Company và employee identity snapshot.
Payment posting types.
Expense/tax/advance/card components.
Entry/itemization/allocation keys.
Currencies và amounts/rates.
Target accounting document(s), fiscal year/company.
Acknowledgment/posting confirmation.
Failure/correction/retry references.
~~~

Một report có nhiều financial documents cần đối chiếu tất cả trạng thái. Không đánh report PASS nếu employee part posted nhưng card/tax part fail.

### 12.3. Điều kiện nghiệm thu target

- Debit/credit đúng amount/currency.
- Expense accounts và real cost receivers đúng.
- Tax/reclaim đúng treatment/amount.
- AP employee đúng identity và net settlement scope.
- Card clearing/liability không bị trả thêm cho employee.
- Advance usage/return và residual đúng.
- References nối nguồn–đích.
- Posting date/period đúng rule.
- Feedback phản ánh actual posting.
- Không có duplicate từ retry/manual fallback.

Đủ các điều trên mới có cơ sở kết luận mapping đạt trong scope đã kiểm.

## 13. Correction, retry và tránh ghi trùng

### 13.1. Phân loại lỗi trước khi xử lý

| Lớp lỗi | Ví dụ CX198 | Owner chính |
|---|---|---|
| Identity/company | CQ-EMP198 map sai V-EMP198 hoặc company | Employee/master-data và FI/AP owner |
| Account/payment | PM-CARD bị credit AP-EMP | Concur accounting và FI integration owner |
| Card matching | E-receipt và feed thành hai expenses | Employee/processor và card administrator |
| Advance | ADV198 áp trùng hoặc dùng sai employee | Cash advance administrator và FI/AP |
| Tax | Sai reclaim code hoặc gross/net | Tax owner và integration mapping |
| Currency | Amount đúng code nhưng sai scale/rate | Finance currency/configuration owner |
| Cost object | WBS bị map thành cost center | CO/project master và integration |
| Target validity | Kỳ đóng, account/object bị block | FI/CO owner |
| Feedback | Posted nhưng confirmation chưa về | Integration owner với FI xác nhận commit |
| Reporting | Amount nhân theo tax/splits/attempts | Report owner |

Owner integration không tự quyết tax recoverability hoặc cost center thay thế. Processor không tự sửa company để tránh một posting error mà thiếu căn cứ nghiệp vụ.

### 13.2. Retry theo business state

Trước khi gửi lại RPT198 hoặc một financial document:

1. Xác định ID/type/version và tất cả parts trong scope report.
2. Đọc target documents theo source references.
3. Kiểm target đã commit chưa, không chỉ source status.
4. Kiểm queued retries và manual fallback trước đó.
5. Phân biệt failed validation với lost response.
6. Sửa source data/configuration tại nơi được chỉ định.
7. Dùng reprocess/resend được hỗ trợ.
8. Đọc lại accounting effects và feedback.
9. Xác nhận không có expense/AP/advance usage trùng.

Nếu ERP đã tạo expense 9.200.000/tax 800.000 nhưng confirmation thất lạc, tạo report mới cùng receipt không phải cách sửa. Message attempt mới không tự là một giao dịch chi phí mới.

### 13.3. Correction sau posting

Một report đã posted cần xem supported correction/delta/reversal behavior. Không xóa original references để gửi lại toàn gross như báo cáo mới.

Correction plan phải nêu:

~~~text
Original report/financial/FI documents.
Trạng thái employee payment/card settlement/advance.
Dữ liệu sai và business decision sửa.
Supported action: correction/delta/reversal/repost.
Accounts/cost objects/tax/currency effects expected.
Ảnh hưởng đến open items/clearing.
Original/corrected references.
Người duyệt và người thực hiện.
Readback sau correction.
~~~

Nếu employee 1.500.000 đã trả rồi mới phát hiện tax/expense classification sai, không tự trả 1.500.000 lần nữa sau repost. Nếu credit/refund làm phát sinh employee receivable hoặc card credit, xử lý theo quy trình thực tế.

### 13.4. Delta không mặc định là full report reversal

Một thay đổi cost allocation có thể không đổi gross payable nhưng đổi CO receiver. Một refund có thể giảm expense/tax và card liability. Một change employee identity có thể cần correction phức tạp hơn một G/L reclassification.

Không dùng một bút toán delta mẫu cho mọi thay đổi. Xác định supported integration behavior, source/target state và expected cumulative effects.

### 13.5. Manual fallback

Nếu tổ chức cho phép posting thủ công trong downtime, cần:

- Phê duyệt fallback và phạm vi tài liệu cụ thể.
- Liên kết source report/financial document với FI manual document.
- Cách ngăn integration queue tạo lại effects.
- Cách xử lý acknowledgment/confirmation và payment state.
- Đối chiếu employee/card/advance components.
- Tiêu chí trở lại luồng chuẩn.

Main CX198 chưa có fallback được phê duyệt. Không tự post manual journal để thay report đang lỗi và đánh integration PASS.

## 14. Runbook triển khai mapping

### 14.1. Trước cấu hình

~~~text
Environment/product/edition/release:
Integration version và supported scope:
Company/employee population:
Master-data sources và schedules:
Employee payable/payment channel:
Card programs và payment codes:
Advance account/usage/return design:
Expense type/account codes:
Tax/reclaim/country mapping:
Currency amounts/rates/date/precision:
Cost object list/hierarchy/types:
Posting date/period/document settings:
Feedback/payment status ownership:
Roles và evidence locations:
~~~

Không bắt đầu bằng việc chọn một clearing G/L bất kỳ rồi xử lý ý nghĩa payment type sau. Mapping sheet cần được business owner hiểu và phê duyệt theo quy trình dự án trước khi dùng vào nghiệp vụ thật.

### 14.2. Thứ tự thực hiện

1. Chốt company và supported cost object types.
2. Kiểm master validity và đưa cost objects vào Concur.
3. Chốt employee/user maintenance, payable identity và currency.
4. Kiểm card assignment/payment code/clearing.
5. Cấu hình expense account codes và allocation mapping.
6. Chốt tax/reclaim mapping.
7. Chốt advance issuance/use/return mapping.
8. Chốt currency/rounding/posting-date rules.
9. Chọn bộ reports/advances nhỏ và độc lập để test.
10. Đọc source financial data trước posting.
11. Kiểm target postings và feedback từng bước.
12. Chỉ mở rộng lịch tự động khi scope cần thiết đã được kiểm.

SAP mô tả các quyết định company designation, vendor determination, posting date, payment và allocation trong implementation mapping document. Không lấy vị trí field của demo làm hợp đồng dữ liệu khi tenant đã customized. [Explaining the Implementation Mapping Document — SAP Learning](https://learning.sap.com/courses/integrating-sap-with-concur-solutions-expense-edition-ics/explaining-the-implementation-mapping-document_a243a0a9-aef6-4631-980d-fe0ab29c0d8b).

### 14.3. Kiểm source CX198 trước import

~~~text
Report RPT198 thuộc CQ-EMP198/C198.
E1 PM-EMP gross 3.300.000 / tax 300.000.
E2 PM-EMP gross 1.200.000 / tax 0.
E3 PM-CARD gross 5.500.000 / tax 500.000.
Recoverable tax theo fixture:800.000.
Cost allocation theo entry đúng.
ADV198 đã chi 3.000.000, available và apply đúng.
Không personal expense hoặc duplicate card transaction.
Currency main:VND.
Posting/approval states đủ điều kiện theo integration.
~~~

Các chuỗi trên là checkpoint dữ liệu, không yêu cầu tenant có tên status nguyên văn như ví dụ. Eligibility phải theo workflow và tài liệu của integration đang dùng.

### 14.4. Kiểm target sau posting

1. Tìm toàn bộ FI documents theo financial document/report references.
2. Đọc company/year/document/line/currency.
3. Đối chiếu expenses 9.200.000 và tax 800.000.
4. Đối chiếu AP employee gross 4.500.000 và advance usage 3.000.000.
5. Chứng minh net employee payable 1.500.000.
6. Đối chiếu CARD-CLR 5.500.000.
7. Chứng minh ADV-EMP về 0 trong scope ADV198.
8. Đối chiếu CC198A 3.000.000, CC198B 1.200.000, WBS 5.000.000.
9. Kiểm feedback/confirmation.
10. Giữ riêng payment/clearing chưa thực hiện.

Không chỉ so debit tổng10.000.000 với credit tổng10.000.000. Cần đúng accounts, creditor, objects và source components.

### 14.5. Không chạy payment thật để kiểm posting

Bài kiểm actual accounting trong sandbox/test được dự án cho phép. Với payment, có thể dùng evidence sẵn, simulation/proposal hoặc fixture theo quyền được giao; không cần gửi tiền thật hoặc tạo bank medium thật để chứng minh mapping.

Kết quả phải nói rõ phần nào đã đọc, phần nào đã chạy và phần nào chỉ là expected design. “Mapping viết xong” không đồng nghĩa integration đã được cấu hình/chạy trên tenant.

## 15. Bộ evidence và grain đối chiếu

### 15.1. Evidence pack

| Nhãn | Nội dung |
|---|---|
| E-SCOPE | Edition/release/integration và supported payment/advance scope |
| E-EMP | Employee/company/payable identity/currency mapping |
| E-CARD | Program/payment code/token assignment và transaction matching |
| E-ADV | Issue/payment/use/return records và cumulative balance |
| E-EXP | Report/entry/itemization/expense type/account codes |
| E-TAX | Gross/net/tax/reclaim/code/context |
| E-FX | Transaction/billing/reimbursement/accounting amounts và rates |
| E-CO | Cost object types/IDs/validity và allocations |
| E-FIN | Financial document IDs/payload snapshot trong scope |
| E-FI | Actual accounts/debit/credit/CO/tax/currency/period |
| E-FEEDBACK | Import/acknowledgment/posting confirmation/errors |
| E-SETTLE | Employee/card/advance payment và clearing evidence |
| E-RESULT | Bridges, expected/actual, gaps và owners |

Các nhãn này phục vụ học tập, không phải SAP object types.

### 15.2. Khóa liên kết

~~~text
Concur user/employee key và ERP employee/payable key.
Company/financial system.
Report ID/version.
Financial document ID/type.
Expense entry/itemization/allocation keys.
Card program/token/transaction ID.
Advance ID và usage/return references.
FI company/document/fiscal year/line.
Currency/ledger context.
Original/correction/refund references.
Message attempt/acknowledgment/confirmation IDs.
Posting/extraction timestamps.
~~~

Report ID đơn lẻ không thay mọi khóa downstream. Một report có nhiều financial documents, một entry có nhiều allocations/tax lines, một financial document có nhiều attempts.

### 15.3. Không nhân amount theo joins

Nếu E1 gross 3.300.000 nối với hai allocations và hai tax/evidence rows, header gross không được tự cộng bốn lần thành 13.200.000.

Chọn measure và grain:

- Report gross: một lần ở report hoặc tổng entries không trùng.
- Entry gross/net/tax: đúng entry/itemization grain.
- Expense allocation: đúng allocation/CO line.
- AP employee: đúng payable/offset line và currency.
- Advance: issue/use/return theo advance ID và actual records.
- Card: transaction/clearing/settlement theo program và references.
- Process attempts: đếm lần xử lý, không dùng như số business transactions.

Khi đối chiếu FI với Concur, không lấy dòng tax hoặc card clearing cộng vào expense cost objects. Khi đối chiếu cash flow, không cộng cả payable chưa trả vào bank outflow.

### 15.4. Cutoff và snapshot

Giữ transaction/card posting/report approval/import/FI posting/payment/confirmation times. Hai reports chụp trước và sau advance application có thể khác net employee payable nhưng đều đúng cho từng checkpoint.

Nếu report source đã apply advance nhưng FI chưa xử lý usage, đó là pending/failed integration component cần owner, không được coi bridge đã hoàn tất.

Nếu payment xảy ra sau extraction, phải đối chiếu ở cutoff chung. Không dùng số dư AP hiện tại để phủ nhận payable lịch sử của checkpoint trước payment.

## 16. Ma trận kiểm thử đề xuất

Đây là kế hoạch kiểm, chưa phải biên bản đã thực thi trên tenant.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Edition/release/integration | Chốt support của report, payment types và advances |
| T02 | Employee identity | CQ-EMP198 nối đúng EMP198/V-EMP198/C198 |
| T03 | Sai creditor | Cân journal vẫn FAIL nếu payable sai người |
| T04 | Company chuyển hiệu lực | Report cũ/mới dùng đúng snapshot và mapping |
| T05 | User inactive | Không tự loại liability/advance còn mở |
| T06 | Reimbursement channel | Không trả trùng qua FI và payroll/Concur Pay |
| T07 | PM-EMP | Employee gross 4.500.000 trước advance |
| T08 | PM-CARD | CARD-CLR 5.500.000, không AP employee bổ sung |
| T09 | Card assignment | Đúng program/token/employee/effective dates |
| T10 | Receipt/feed matching | Một E3 không thành hai expenses |
| T11 | Card chưa report | Theo dõi riêng, không xem report là toàn card balance |
| T12 | Statement trước report | Có offset design, không expense hai lần |
| T13 | IBCP/company-paid variant | Chỉ dùng nếu support/configuration được xác nhận |
| T14 | Personal card charge | Không business expense hoặc reimbursement sai |
| T15 | Card refund | Sign, original reference, tax và clearing đúng |
| T16 | Expense account codes | E1/E2/E3 đúng G/L và company scope |
| T17 | Itemization extension | Account/tax/allocation theo grain được hỗ trợ |
| T18 | Advance issuance | ADV-EMP 3.000.000, expense 0 |
| T19 | Advance payment | Có payment/clearing riêng, không suy từ approved |
| T20 | Main advance apply | Apply 3.000.000 vào employee portion, residual 0 |
| T21 | Main employee payable | Net1.500.000, không10.000.000 hoặc4.500.000 |
| T22 | ADV-NONE | Employee payable 4.500.000 |
| T23 | ADV-SMALL | Apply 1.000.000, payable 3.500.000 |
| T24 | ADV-HIGH | Apply 4.500.000, residual 1.500.000 |
| T25 | Advance return | Balance giảm với actual return/clearing evidence |
| T26 | Multiple advances/reports | Không áp cùng balance nhiều lần |
| T27 | Card cash withdrawal | Fixture và support riêng, không reuse employee advance |
| T28 | Main tax | Expense 9.200.000/tax 800.000/gross 10.000.000 |
| T29 | TAX-NR198 | Expense 10.000.000/tax riêng 0; offsets không đổi |
| T30 | Partial/foreign tax | Có codes/context/reclaim expected riêng |
| T31 | Tax replication | Field ownership và mapping đúng release |
| T32 | FX-EMP198 | 100USD →2.500.000VND theo fixture, không convert lần hai |
| T33 | FX-CARD198 | Billing2.530.000VND vào card clearing, employee 0 |
| T34 | FI/local/group currency | Rate/date/basis giữ riêng |
| T35 | Precision | Tổng allocation/tax/financial document cân theo rule |
| T36 | Main CO | A 3.000.000 / B 1.200.000/WBS 5.000.000 expense |
| T37 | Gross allocation semantics | E1 gross/net/tax split đúng, không tax hai lần |
| T38 | Default vs allocation | Profile A không ghi đè B/WBS |
| T39 | Closed WBS | Có reject/correction theo owner, không auto fallback |
| T40 | Intercompany/statistical | Scope riêng, không suy từ case C198 |
| T41 | Import/ack/post/confirm | Phân biệt từng checkpoint và actual target effects |
| T42 | Partial report success | Đối chiếu mọi financial documents, không bỏ part failed |
| T43 | Timeout/retry | Đọc target commit trước, không duplicate |
| T44 | Correction/delta | Cumulative expense/AP/advance/card effects đúng |
| T45 | Posted nhưng chưa paid | Không xóa liability hoặc gắn bank outflow giả |
| T46 | Report joins/cutoff | Không nhân amounts, snapshot cùng basis |

Các ca extension chưa chuẩn bị phải ghi BLOCKED/NOT RUN. Không dùng main VND case để đánh multi-currency hoặc personal-card behavior đã PASS.

## 17. Bài tập độc lập

### 17.1. Quy ước

Các câu độc lập. Dùng CX198 trừ khi câu ghi khác. Thuế/rates là fixture số học; không áp vào nghiệp vụ thật. Không có payment hoặc other events ngoài đề.

### 17.2. Đề bài

**A — Tổng và bên được trả.** E1 gross 3.300.000, E2 gross 1.200.000 đều employee-paid; E3 gross 5.500.000 company-card. Chưa advance. Tính report gross, employee gross và card clearing. Có được trả toàn 10.000.000 cho employee không?

**B — Main advance.** ADV198 3.000.000 đã chi, eligible employee expenses 4.500.000. Tính applied advance, employee payable, advance residual và card clearing. Report expense có tăng thêm 3.000.000 không?

**C — Thuế recoverable.** E1 tax 300.000, E3 tax 500.000 recoverable toàn bộ. Tính total expense, input tax và gross. Nếu report debit expense 10.000.000 rồi debit tax 800.000 nữa thì lỗi gì?

**D — Thuế không reclaim.** Clone TAX-NR198 có cùng gross nhưng tax 800.000 không reclaim, đưa vào expense theo đề. Tính expense và employee payable sau advance3.000.000. Có được giảm reimbursement E1 đi 300.000 không?

**E — Advance lớn.** Advance đã chi 6.000.000, eligible employee expenses 4.500.000, card 5.500.000. Tính residual và employee payable. Có dùng card amount để áp hết advance không? Trước khi nói residual đã được trả lại, cần bằng chứng gì?

**F — Allocation.** E1 expense3.000.000 chia A 60% / B 40%, E2 expense 1.200.000 toàn A, E3 expense 5.000.000 toàn WBS. Tính totals. Nếu ERP total expense 9.200.000 nhưng toàn vào A thì có PASS không?

**G — Hai nguồn currency.** Clone cash có100USD đổi theo25.000 thành2.500.000VND. Clone card độc lập có100USD được issuer billed2.530.000VND và design dùng billing amount. Có lấy rate cash ép card về2.500.000 không? Có nhân2.500.000 lần nữa với25.000 không?

**H — Lost confirmation.** Target đã có FI expense 9.200.000/tax 800.000 và các offsets đúng. Concur chưa nhận posting confirmation. Người dùng định tạo report mới cùng receipts. Cần xử lý gì trước?

**I — Card personal.** Company-card transaction500.000 là personal, company vẫn phải trả issuer. Fixture dùng employee receivable/personal clearing. Có ghi business expense hoặc hoàn500.000 cho employee không?

**J — Report grain.** Một E1 gross 3.300.000 nối với hai allocations và hai evidence rows, report xuất tổng13.200.000. Có sửa source gross xuống 825.000 để khớp báo cáo không? Cần kiểm measure nào?

### 17.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | Gross 10.000.000; employee 4.500.000; card 5.500.000. Không trả card portion thêm cho employee. |
| B | Apply 3.000.000; employee payable 1.500.000; advance residual 0; card clearing 5.500.000. Advance không tạo expense mới. |
| C | Expense 9.200.000, input tax 800.000, gross 10.000.000. Debit gross expense rồi thêm tax là ghi trùng tax nếu không có supported reclassification hợp lệ. |
| D | Expense 10.000.000, tax riêng 0; employee payable sau advance vẫn1.500.000. Không giảm reimbursement chỉ vì tax không reclaim trong fixture. |
| E | Apply 4.500.000, residual 1.500.000, employee payable 0. Không áp sang card portion. Cần return/receipt/clearing evidence theo design, không chỉ source label. |
| F | A 3.000.000 / B 1.200.000/WBS 5.000.000. All-A mapping FAIL dù total đúng. |
| G | Hai clones dùng amount basis khác. Cash 2.500.000, card 2.530.000 theo fixture. Không dùng rate cash thay issuer billing và không convert reimbursement amount lần hai. |
| H | Đọc financial document/target references và mọi parts, kiểm commit/queued retries, sửa feedback/reprocess theo supported process. Không tạo report business mới để thay confirmation. |
| I | Theo fixture: debit employee receivable/personal clearing, credit card clearing 500.000. Không business expense/reimbursement 500.000. |
| J | Lỗi join grain; entry gross vẫn 3.300.000. Kiểm entry/allocation/evidence keys và measure đúng. Không sửa source đúng để khớp report sai. |

### 17.4. Viết bridge main case

~~~text
Debit expenses:
  Hotel 3.000.000.
  Transport 1.200.000.
  Air 5.000.000.
  Total 9.200.000.
Debit recoverable tax 800.000.
Total report 10.000.000.

Employee gross 4.500.000.
Less advance usage 3.000.000.
Employee payable remaining 1.500.000.
Card clearing 5.500.000.

Advance paid 3.000.000
+ employee remaining 1.500.000
+ card remaining 5.500.000
= 10.000.000.
~~~

Nếu muốn so cash đã chi tại checkpoint, chỉ có advance payment 3.000.000 theo đề. Employee 1.500.000 và card 5.500.000 vẫn chưa được thanh toán; không đổi tên chúng thành cash outflow.

### 17.5. Câu hỏi giải thích

1. Vì sao Concur employee ID khác ERP payable identity?
2. Vì sao “thẻ doanh nghiệp” chưa đủ xác định người được trả?
3. Vì sao card feed và e-receipt không phải hai expenses?
4. Vì sao advance issuance không là chi phí công tác?
5. Vì sao tax recoverability đổi expense nhưng có thể không đổi gross payable?
6. Vì sao một amount không có currency/basis chưa đủ để mapping?
7. Vì sao gross allocation không được post nguyên thành expense rồi cộng tax?
8. Vì sao cost object type phải nằm trong khóa?
9. Vì sao acknowledgment không thay posting confirmation hoặc bank payment?
10. Vì sao một report có thể cần đối chiếu nhiều financial/FI documents?

Trả lời bằng source field, rule và actual target evidence; không chỉ liệt kê tên màn hình.

## 18. Nghiệm thu và bàn giao

### 18.1. Điều kiện đạt

1. Edition/release/integration và supported payment/advance scope rõ.
2. Nhân viên/company/payable identity đúng.
3. Payment type/card program dẫn tới đúng offset và settlement responsibility.
4. Card matching không tạo trùng expense.
5. Advance issue/payment/use/return và residual có bridge.
6. Expense accounts, tax/reclaim và gross/net đúng.
7. Currency amount/rate/date/precision đúng context.
8. Actual allocations giữ đúng cost object types/IDs và amounts.
9. Import/acknowledgment/posting/confirmation/payment phân biệt.
10. Retry/correction không tạo trùng hoặc trả trùng.
11. Source–financial document–FI–settlement references nối được.
12. Kết quả ghi rõ PASS/FAIL/BLOCKED/NOT RUN theo checkpoint.

Một FI document cân chỉ đáp ứng phép kiểm nợ/có. Không thay được kiểm creditor, card clearing, advance balance, tax và cost receivers.

### 18.2. Mẫu defect

~~~text
Title: [mapping dimension][case] Sai lệch cụ thể
Environment/product/edition/release/integration:
Report/financial document IDs:
Employee/company/payable mapping:
Entry/itemization/allocation/card/advance references:
Source payment/tax/currency/cost-object data:
Expected accounts/amounts/objects:
Actual FI documents/lines:
Import/ack/post/confirm/payment states:
Prior correction/retry/manual fallback:
Business impact:
Evidence và timestamps:
Owner nghiệp vụ/master/configuration/integration:
Tiêu chí đóng:
~~~

Ví dụ: “RPT198 E3 company-card 5.500.000 bị credit AP-EMP thay CARD-CLR, làm employee net payable 7.000.000 sau advance thay 1.500.000”. Mô tả này chỉ ra payment offset sai; không quy nhầm cho cost-center allocation.

### 18.3. Mẫu bàn giao

~~~text
Case/clone:
Environment/edition/release/integration:
Company/employee/payable/payment channel:
Report/financial/FI references:
Payment types/card programs và matching:
Advance issue/payment/use/return/balance:
Expense account mapping:
Tax codes/base/reclaim/gross-net:
Currencies/amounts/rates/dates:
Cost objects/allocations:
Posting date/period:
Employee/card/advance/expense/tax bridge:
Feedback và payment/clearing:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN:
Exceptions/owners:
Evidence:
Việc tiếp theo:
~~~

HR/identity owner xác nhận nhân viên; card administrator xác nhận program/assignment; advance administrator xác nhận balances/use; tax owner xác nhận treatment; FI/CO xác nhận accounts và objects; integration owner xác nhận mapping/trace/feedback. Process owner tổng hợp kết quả, không tự quyết thay chuyên trách.

## 19. Tài liệu tham khảo

Chọn đúng edition/deployment/release và integration version. CX198, account labels, IDs, tax treatments và exchange rates là dữ liệu học tập; không phải cấu hình chuẩn, hướng dẫn thuế hoặc tỷ giá thực tế.

- [Definitions — SAP Help](https://help.sap.com/docs/sap-concur/sap-integration-with-concur-solutions-for-sap-s-4hana-cloud-setup-guide/definitions): financial documents, posting types và offset theo integration scope.
- [Financial Posting Configuration — SAP Help](https://help.sap.com/docs/sap-concur/sap-integration-with-concur-solutions-for-sap-s-4hana-cloud-setup-guide/financial-posting-configuration): expense account codes và tax configuration.
- [Setting up Employee Replication — SAP Learning](https://learning.sap.com/courses/integrating-sap-with-concur-solutions-expense-edition-ics/setting-up-employee-replication_cf7a5c57-6d32-4699-8599-c7dc2bd27f8b): employee maintenance và dependencies trong scope mô tả.
- [Explaining the Implementation Mapping Document — SAP Learning](https://learning.sap.com/courses/integrating-sap-with-concur-solutions-expense-edition-ics/explaining-the-implementation-mapping-document_a243a0a9-aef6-4631-980d-fe0ab29c0d8b): company/vendor determination, allocation và các quyết định mapping.
- [Account for a Cash Advance — SAP Help](https://help.sap.com/docs/concur-expense/concur-expense-standard-edition-end-user-help/account-for-cash-advance): association, eligible out-of-pocket expenses và remaining advance.
- [Exchange Rates — SAP Help](https://help.sap.com/docs/concur-expense/concur-expense-professional-edition-administration-guides/exchange-rates): exchange-rate feature và các context liên quan.
- [Export of Tax Configuration from S/4HANA Public Cloud to SAP Concur — SAP Help](https://help.sap.com/docs/concur-expense/concur-expense-standard-edition-release-notes/export-of-tax-configuration-from-s-4hana-public-cloud-to-sap-concur): capability tax-code export theo release.
- [Setting Up Financial Posting — SAP Learning](https://learning.sap.com/courses/integrating-sap-with-concur-solutions-expense-edition-ics/setting-up-financial-posting_e361781a-0b30-4a01-9c87-55ce60d05db3): import, acknowledgment, posting, confirmation và đọc protocol/posted document.

Tài liệu mô tả cơ chế và phạm vi. Kết luận mapping cần actual financial data, FI/CO documents, balances và feedback cùng company, currency, thời điểm và source references.
