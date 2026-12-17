# Phân tích GR/IR, khoản mở công nợ và tiền đang chuyển

## 1. Mục tiêu và bối cảnh khóa sổ

Trong quy trình **Đối chiếu và khóa sổ** (financial close), kế toán không chỉ kiểm tra tổng số dư trên sổ cái. Một số tài khoản có **số dư hợp lý nhưng các dòng chưa đối ứng chưa được giải quyết**, trong khi có khoản đã thanh toán công nợ nhưng **ngân hàng chưa xác nhận dòng tiền**. Ba nhóm đặc biệt quan trọng là:

1. **GR/IR – Goods Receipt / Invoice Receipt:** tài khoản trung gian ghi nhận chênh lệch giữa nhận hàng và nhận hóa đơn trong quy trình mua hàng.
2. **Khoản mở công nợ (open items) AP/AR:** hóa đơn, credit memo, payment, residual item hoặc các khoản đặc biệt chưa được clearing đúng ở ngày chốt sổ.
3. **Tiền đang chuyển (cash in transit/bank clearing):** khoản đã ghi nhận qua tài khoản thanh toán trung gian nhưng chưa được đối chiếu hoàn tất với sao kê và tài khoản ngân hàng chính.

Bài thuộc mô-đun **SAP_FUNCTIONAL** và kết nối nghiệp vụ **FI-GL, FI-AP, FI-AR, MM-Purchasing/Inventory Management, SD-Billing và Bank Accounting**. Mục tiêu là **đối chiếu dữ liệu chủ, chứng từ MM/SD/FI và các bút toán**, tìm nguyên nhân lệch trong kỳ, kiểm chứng hướng xử lý và bảo toàn lịch sử kiểm toán.

Sau bài học, người học có thể:

- Xác định đúng **ngày khóa sổ (key date)**, phạm vi company code, kỳ kế toán, loại tiền và trạng thái clearing.
- Truy một số dư GR/IR từ G/L tới **PO item, goods receipt, invoice receipt, invoice difference** và lựa chọn giữa **F.13, MR11, F.19** theo bản chất.
- Giải thích vì sao **tổng công nợ ròng** có thể bằng đúng trial balance nhưng vẫn còn open items quá hạn hoặc thanh toán chưa được phân bổ.
- Phân biệt **thanh toán đã giảm AP/AR** với việc **bank statement đã đối chiếu và clearing bank subaccount**, đồng thời tính đúng tiền đang chuyển.
- Lập bộ bằng chứng cuối kỳ với **số chứng từ, ngày hạch toán, clearing document/date, chủ xử lý và trạng thái quyết toán**.

**Phạm vi hệ thống:** transaction SAP GUI tham chiếu môi trường SAP ERP hoặc SAP S/4HANA on-premise/private edition. SAP S/4HANA Cloud Public Edition và các phiên bản Fiori có ứng dụng tương đương, không nhất thiết có toàn bộ transaction GUI. Các ID, tài khoản G/L, ngày tháng và giá trị VND trong ví dụ là **giả định đào tạo**. Không áp dụng số liệu minh họa vào hệ thống vận hành nếu chưa có dữ liệu thực tế và phê duyệt nghiệp vụ.

## 2. Khóa sổ theo thời điểm: cùng số dư chưa chắc cùng dữ liệu

### 2.1. Thời điểm chốt và các ngày khác nhau

Trước khi mở báo cáo, thiết lập cùng một **cut-off**, ví dụ **30/11/2026 cuối ngày** (giờ doanh nghiệp quy định), cùng company code, ledger, kỳ tài chính, currency và phạm vi tài khoản. Một chứng từ có thể có nhiều ngày:

| Ngày | Ý nghĩa | Ví dụ kiểm soát |
|---|---|---|
| **Document date** | Ngày trên hóa đơn hoặc chứng từ nguồn. | Hóa đơn ghi 29/11, nhận được 02/12. |
| **Posting date** | Ngày nghiệp vụ được ghi sổ vào kỳ tài chính. | MIRO post ngày 02/12 không tự là chi phí/công nợ 30/11. |
| **Entry date/time** | Thời điểm người dùng/hệ thống nhập chứng từ. | Chứng từ backdated được nhập 03/12 nhưng posting date 30/11 nếu kỳ còn mở. |
| **Clearing date** | Ngày đánh dấu item đã đối ứng/cleared. | Invoice mở tại 30/11 nhưng được clearing ngày 02/12. |
| **Bank value date** | Ngày ngân hàng áp dụng giá trị giao dịch. | Ngân hàng ghi nhận tiền 30/11, EBS được import 01/12. |
| **Due date / baseline date** | Mốc phân tích tuổi nợ và thanh toán. | Invoice đến hạn 25/11, còn mở ngày 30/11 thì quá hạn 5 ngày theo lịch. |

**Báo cáo open at key date** phải phản ánh trạng thái **tại ngày chốt**. Một item có posting date trước hoặc bằng ngày chốt nhưng clearing **sau** ngày chốt có thể là **open tại ngày chốt**, dù hôm nay hiện ở danh sách cleared items. Ngược lại, không kéo một invoice post trong tháng 12 vào số dư tháng 11 chỉ vì document date của hóa đơn là tháng 11.

Trong SAP GUI, `FBL1N` (supplier), `FBL5N` (customer), `FBL3N`/`FAGLL03` hoặc tương đương cho G/L và các Fiori line-item apps đều cần **chế độ chọn dữ liệu và key date** đúng. Đừng chỉ xuất “open items as of now” rồi coi đó là số liệu đã khóa.

### 2.2. Đơn vị đối chiếu

| Nhóm | Mức so khớp tối thiểu | Đối chiếu tổng |
|---|---|---|
| GR/IR | Company code + G/L + PO number/item + currency + ngày post + reference | Số dư GR/IR trong trial balance, GR/IR items tại key date. |
| AP | Company code + supplier + document/item + clearing key + currency + special G/L | Open AP subledger ↔ reconciliation account trong G/L. |
| AR | Company code + customer + document/item + clearing key + currency + special G/L | Open AR subledger ↔ reconciliation account trong G/L. |
| Bank clearing | Company code + house bank/account ID + bank subaccount + payment ID + statement ID + currency | Bank clearing open items ↔ bank statement ↔ bank G/L. |

Khi chứng từ bằng **ngoại tệ**, phải giữ nguyên **document currency**, **local/company-code currency** và nếu có **group currency**. Số dư bằng nhau theo một đồng tiền nhưng khác ở đồng tiền khác có thể là **tỷ giá, chênh lệch đánh giá cuối kỳ hoặc quy tắc clearing**, không phải mất chứng từ.

## 3. Bản đồ luồng dữ liệu cần truy

```mermaid
flowchart TD
    PO["MM: Purchase Order / PO Item"]
    GR["MM: Goods Receipt / Material Document"]
    IR["MM: Invoice Receipt / Supplier Invoice"]
    WRX["FI: GR/IR Clearing Account (WRX)"]
    AP["FI-AP: Supplier Open Items"]
    AR["FI-AR: Customer Open Items"]
    SD["SD: Sales / Billing"]
    PMT["Payment / Receipt Run"]
    BCL["Bank Clearing / Subaccount"]
    EBS["Bank Statement / EBS"]
    BANK["Bank Main G/L"]
    CLOSE["FI: Reconciliation / Close"]
    PO --> GR
    PO --> IR
    GR --> WRX
    IR --> WRX
    IR --> AP
    SD --> AR
    AP --> PMT
    AR --> PMT
    PMT --> BCL
    EBS --> BCL
    EBS --> BANK
    WRX --> CLOSE
    AP --> CLOSE
    AR --> CLOSE
    BCL --> CLOSE
    BANK --> CLOSE
```

**Nguyên tắc:** tài khoản **GR/IR không phải công nợ nhà cung cấp**. GR/IR phản ánh GR chưa khớp IR theo PO item; supplier AP được ghi khi hóa đơn nhà cung cấp được post. Tương tự, AP đã được clearing bởi payment **không chứng minh** bank clearing đã khớp sao kê.

## 4. Phân tích GR/IR theo PO item

### 4.1. Cơ chế kế toán

Với PO mua hàng tồn kho có GR/IR và giả sử **GR được định giá**, cấu hình minh họa:

| Sự kiện | Debit (Nợ) | Credit (Có) | Ý nghĩa |
|---|---|---|---|
| Nhận hàng 101 (GR), giá trị 100 triệu | Inventory 100 triệu | GR/IR 100 triệu | Hàng đã nhận, chưa có invoice tương ứng. |
| Nhận hóa đơn (IR) cho 70 triệu | GR/IR 70 triệu | Supplier AP 70 triệu | Hóa đơn đã nhận cho một phần hàng. |
| Số dư ròng | | **GR/IR có 30 triệu** | Lượng đã nhận **nhiều hơn lượng đã lập hóa đơn**, theo giả định giá không đổi. |

Với hóa đơn nhận **trước** hàng, GR/IR có thể có **dư Nợ** (invoiced but not received). Không thể dùng **số dư G/L gộp** để kết luận tất cả PO đã đối chiếu: một PO dư Có 30 triệu có thể bù một PO dư Nợ 30 triệu trên tổng sổ cái, mặc dù hai khoản mở khác bản chất và khác đối tượng.

**Cấu hình liên quan:** account determination GR/IR thường dùng **transaction key `WRX`** qua `OBYC` theo chart/valuation grouping. Không nhầm `WRX` với account key thuế hoặc tài khoản supplier reconciliation. Một số quy trình (non-valuated GR, service entry sheet, account-assigned PO, consignment, freight, GR-based invoice verification) có bút toán hoặc cơ chế clearing khác; trước tiên đọc **FI document thực tế**.

### 4.2. Chứng từ và trường phải đối chiếu

| Nguồn SAP | Chứng từ/đối tượng | Trường quan trọng |
|---|---|---|
| `ME23N` hoặc app Display Purchase Order | PO header, item, PO History | PO/item, ordered qty, GR qty, IR qty, amount, price unit, tax, account assignment, final invoice/delivery completed flags. |
| `MIGO`, `MB51` hoặc Display Material Document | GR 101, reversal 102, return 122 nếu phù hợp | Material document + fiscal year + item, posting date, quantity, UoM, amount, PO/item. |
| `MIRO` / `MIR4` | Supplier invoice và credit memo | Invoice document, PO reference, quantities, net value, currency, invoice block, FI document. |
| `FBL3N`/`FAGLL03` hoặc G/L line items | Dòng GR/IR | G/L, amount, debit/credit, PO/item reference, open/cleared, clearing doc/date. |
| `F.13` hoặc Clear Open Items Automatically | Kết quả clearing | Grouping criteria, simulation/proposal, số dòng match và những dòng chưa clear. |
| Fiori `Reconcile GR/IR Accounts` | Tập PO items có chênh lệch | Sai khác quantity/amount, status, người phụ trách, lý do giải trình. |

### 4.3. Chẩn đoán theo dấu GR/IR và vòng đời chứng từ

| Hiện tượng | Giả thuyết chính | Kiểm chứng |
|---|---|---|
| GR/IR **Có** theo PO item | Hàng đã nhận nhưng thiếu invoice hoặc IR ít hơn GR. | Xem PO History và nhà cung cấp; so GR qty/amount với IR qty/amount. |
| GR/IR **Nợ** theo PO item | Đã nhận hóa đơn nhưng còn thiếu GR hoặc có reversal GR. | Kiểm tra pending inbound, vật tư transit, 102/122 và lịch giao hàng. |
| GR/IR bằng 0 nhưng có **nhiều open line items** | Dòng debit/credit chưa được clearing hoặc grouping không khớp. | Xem F.13 simulation, PO/item, document currency, assignment/reference và clearing criteria. |
| GR/IR có giá trị lệch dù số lượng GR = IR | Khác giá, price unit, UoM, freight/other charges, invoice price variance, tỷ giá hoặc account split. | So giá trị G/L và invoice; đọc FI/CO documents, `OBYC` và valuation. |
| Một PO item có nhiều GR, nhiều IR | Partial delivery, partial billing, credit memo hoặc reversal hợp lệ. | Xây **dòng thời gian net** theo từng PO item; không ghép một GR với một invoice tùy tiện. |
| Số dư chỉ xuất hiện cuối tháng | Cut-off GR trước IR; chênh lệch ngày hạch toán. | Xác minh GR 30/11, IR 01/12; không kéo ngược invoice. |
| GR/IR cũ tồn nhiều tháng | Quên invoice, GR sai, PO đã đóng hoặc đã final invoice nhưng số dư còn. | Tạo case xử lý với MM và AP; quyết định nghiệp vụ có còn chứng từ tương lai hay không. |

## 5. F.13, MR11 và F.19: ba nghiệp vụ khác nhau

### 5.1. F.13 — clearing các dòng đã cân

**`F.13`** (hoặc app **Clear Open Items Automatically**) tìm các **open items** trên G/L, supplier, customer theo criteria để thực hiện **automatic clearing** khi nhóm đủ điều kiện có số dư bằng không. Với GR/IR, grouping theo **PO number + item** và các tiêu chí cấu hình là điều cốt lõi. Trong môi trường áp dụng, xem **`OB74`** hoặc quy tắc Prepare Automatic Clearing để biết additional criteria.

Ví dụ cùng PO item có **Có 100 triệu** (GR) và **Nợ 100 triệu** (IR), hệ thống có thể clear hai dòng dù chúng đã được post trước đó. Sau clearing:

- **G/L balance** trước và sau không đổi vì `F.13` không phải nghiệp vụ nhận thêm hàng hay hóa đơn.
- **Danh sách open items** giảm; mỗi dòng cleared có clearing document/date.
- Nếu chỉ có Nợ 70 và Có 100 triệu, **dư Có 30 triệu** còn lại sẽ không được `F.13` “xóa” chỉ vì đến kỳ khóa sổ.

Trước khi post clearing, chạy **test/simulation**, kiểm tra nhóm, currency và số lượng dòng; tuyệt đối không nới tiêu chí gộp để trừ các PO item không liên quan rồi xem đó là khớp.

### 5.2. MR11 — xử lý phần chênh GR/IR không còn chứng từ tương lai

**`MR11`** (GR/IR Account Maintenance; SAP S/4HANA có ứng dụng tương ứng) phục vụ trường hợp có chênh lệch **quantity** giữa GR và IR, hoặc chênh lệch **delivery costs** cần xử lý, **khi doanh nghiệp đã xác minh không còn nhận hàng/hóa đơn bổ sung theo PO item**.

Không coi MR11 như một chức năng clearing tự động cho tất cả số dư lâu ngày. Quy trình trước MR11:

1. Kiểm tra PO history, final delivery/final invoice và trạng thái trả hàng.
2. Xác nhận với **Purchasing, Warehouse và AP** rằng số lượng, hóa đơn hoặc credit memo tiếp theo **không còn dự kiến**.
3. Xác định đúng nguyên nhân, UoM, price control (standard/moving average), account assignment và kỳ.
4. Đánh giá **tài khoản đối ứng** của bút toán maintenance: có thể đi inventory, price difference, expense hoặc account assigned asset tùy cấu hình. Đây là **bút toán có tác động giá trị**, không giống F.13.
5. Chỉ thực hiện sau khi có approval, lưu số chứng từ MR11, kiểm tra FI/CO và liên kết PO item; thử **MR11SHOW** hoặc màn hình display/posting tương ứng khi có.

Nếu hóa đơn 30 triệu **sẽ đến trong tháng sau**, không post MR11 để triệt tiêu GR/IR ngày 30/11; số dư Có là khoản phải giải trình tại cut-off.

### 5.3. F.19 — phân loại lại số dư GR/IR cuối kỳ

**`F.19`** hoặc hoạt động **Repost/Analyze GR/IR Clearing** phục vụ phân tích **GR chưa invoiced** và **IR chưa có GR** tại key date để **trình bày đúng trên bảng cân đối kế toán**. Tùy cấu hình, chức năng tạo các **adjustment postings** lên tài khoản điều chỉnh/tạm và thường có thiết kế reverse trong kỳ kế tiếp.

- **Không tạo thêm GR hay IR gốc** và không sửa PO history.
- **Không thay cho F.13**: regrouping/reclassification và clearing open items là hai việc khác nhau.
- **Không thay cho MR11**: phân loại lại trình bày khác xử lý phần GR/IR không còn nghiệp vụ tương lai.
- Kiểm tra **key date, posting date, ledger, valuation area/company code, reversal date và account mapping** trước khi chạy.

| Công cụ | Mục tiêu | Khi nào phù hợp | Có thay đổi số dư kinh tế của PO item? |
|---|---|---|---|
| **F.13** | Clear những open items đủ điều kiện nhóm và cân zero. | GR/IR debit–credit đã match, nhưng vẫn open. | **Không** tạo GR/IR bổ sung; cập nhật clearing status. |
| **MR11** | Account maintenance cho chênh lệch không còn GR/IR dự kiến. | Có kết luận nghiệp vụ, approval rõ ràng. | **Có thể có** FI/CO adjustment cho chênh. |
| **F.19** | Reclassify/regroup GR/IR cho reporting key date. | Kỳ khóa sổ cần trình bày đúng số dư. | Thông thường chỉ điều chỉnh **trình bày cuối kỳ**, không “tất toán” nguyên nhân ở PO. |
| **MM correction / reversal / invoice** | Sửa nghiệp vụ thật. | GR sai, invoice sai, goods return, thiếu chứng từ. | **Có** tác động chứng từ MM/FI/PO history. |

## 6. Đối chiếu khoản mở công nợ AP và AR

### 6.1. Open item và reconciliation account

**Supplier AP** ghi nhận nghĩa vụ thanh toán theo nhà cung cấp; **Customer AR** ghi nhận khoản phải thu theo khách hàng. Trong FI, tài khoản subledger liên kết tới **reconciliation account** trong G/L theo master data. Điều tra cần kiểm tra đồng thời:

- **Bút toán gốc:** invoice, debit memo, credit memo, payment, down payment, special G/L, reversal.
- **Số dư subledger tại key date** theo supplier/customer và **G/L reconciliation account** đúng company code/currency.
- **Clearing status:** item còn mở hay đã clearing; clearing doc/date và reference nào kết nối invoice với payment/credit memo.
- **Aging / due date:** quá hạn mấy ngày, payment term, baseline date, payment block, dunning block, dispute.
- **Dòng tiền sau hóa đơn:** payment đã thực sự ra/vào bank chưa, hay chỉ đang đi qua bank clearing.

Ví dụ công cụ:

| Nghiệp vụ | SAP GUI thường dùng | Fiori/app tương ứng (nếu có) |
|---|---|---|
| AP line items theo ngày | `FBL1N`; màn hình supplier display | **Manage Supplier Line Items**. |
| AR line items theo ngày | `FBL5N`; màn hình customer display | **Manage Customer Line Items**. |
| G/L reconciliation account | `FBL3N`/`FAGLL03`, trial balance | **Display Line Items in General Ledger**, trial balance app. |
| AP clearing/payment | `F-53`, `F-44`, `F110` theo thiết kế | Post Outgoing Payments, Clear Supplier Open Items / Manage Payments. |
| AR incoming payment/clearing | `F-28`, `F-32`; EBS trong luồng tự động | Post/Clear Incoming Payments, Reprocess Bank Statement Items. |
| Reset clearing / reverse sai | `FBRA`, `FB08` theo thẩm quyền | Reset Cleared Items và ứng dụng reversal liên quan. |

**Phân biệt ba tình huống thường gặp:**

1. **Partial payment:** theo cách post, invoice gốc vẫn open **toàn bộ**, một dòng thanh toán đối ứng cũng open; **net outstanding** là tổng có dấu của các open items liên quan, không chỉ cộng invoice gốc.
2. **Residual item:** giao dịch clearing đóng invoice ban đầu và tạo **một item số dư còn lại**; ngày đến hạn, reference và thông tin quá hạn của residual cần xem theo payment term/rule.
3. **Payment on account / unallocated receipt:** tiền đã được ghi nhận trên supplier/customer nhưng chưa gắn invoice; có thể khiến **net balance đúng** nhưng nhiều open items chưa được phân bổ.

Không hủy invoice chỉ để xóa danh sách open items nếu nghiệp vụ hóa đơn còn hợp lệ. Clearing phải có chứng từ thật và quan hệ đối ứng đúng business partner.

### 6.2. Kiểm tra aging tại ngày chốt

Với mỗi item, lưu:

```text
ItemKey  = CompanyCode + BP + FI_Document + FiscalYear + LineItem
T       = KeyDate
OpenAtT = (PostingDate <= T) AND
          (ClearingDate is blank OR ClearingDate > T)
DaysPastDue = max(0, T - NetDueDate)  [ngày lịch, ví dụ đơn giản]
```

Biểu thức trên là **quy tắc phân tích minh họa**, không phải cú pháp báo cáo SAP để dán vào hệ thống. Trong thực tế còn có **noted items, special G/L, đảo kỳ, ngày clearing của reset/reversal, time zone và multi-ledger**; dùng phương pháp **open at key date** được hỗ trợ để tính chính thức.

Cần phân tách **giá trị chưa đến hạn** và **giá trị quá hạn**, ví dụ các nhóm: chưa đến hạn, quá hạn 1–30, 31–60, 61–90 và trên 90 ngày. Đối với nhiều dòng cùng một invoice (partial payment, credit memo, withholding tax), phải bảo đảm phương pháp phân bổ aging và netting được phê duyệt, tránh cộng đúp.

### 6.3. Vì sao AP/AR lệch tổng G/L?

| Triệu chứng | Phân loại nguyên nhân | Cách kiểm tra |
|---|---|---|
| Subledger AP/AR chưa cân reconciliation G/L | Khác key date, ledger, account, special G/L hoặc dòng manual G/L | So company code, reconciliation account, posting/clearing date, currency và authorization. |
| AP invoice vẫn open dù đã chạy thanh toán | Partial payment hoặc payment chưa được clearing với invoice | Xem clearing document, proposal/log của F110/F-53, supplier open item detail. |
| AR có payment âm và invoice dương nhưng net đúng | Payment on account chưa phân bổ | Dùng chứng từ payment, remittance advice và reference để match. |
| Hóa đơn đã cleared nhưng vẫn xuất hiện ở báo cáo ngày trước | Report **open at key date** đúng nếu clearing sau key date | So posting date và clearing date; không “sửa” dữ liệu đúng. |
| Có công nợ ghi sai khách hàng/nhà cung cấp | BP mapping, wrong reconciliation account, posting/ref allocation | Tra từng FI document và company-code BP master. |
| Số dư ngoại tệ đúng theo document currency nhưng khác local currency | Translation, exchange difference, valuation cuối kỳ | So exchange rate, payment exchange differences, `FAGL_FCV` hoặc ứng dụng valuation. |
| Tổng số dư bằng zero nhưng vẫn còn vài open items | Clearing chưa thực hiện hoặc grouping không khớp | Test clearing theo BP, currency, reference; không coi zero balance = zero open items. |

Đối chiếu AP/AR theo G/L cần lưu **số dư đầu kỳ + debit/credit phát sinh trong kỳ = số dư cuối kỳ**, rồi kiểm tra chênh từng invoice và từng clearing document.

## 7. Tiền đang chuyển và tài khoản ngân hàng trung gian

### 7.1. Vị trí của bank clearing trong luồng thanh toán

Ở nhiều cấu hình SAP, **house bank** có **G/L bank account chính** và các **bank subaccounts/clearing accounts** riêng cho:

- **Outgoing checks/outgoing transfers:** lệnh thanh toán đã được ghi nhận ở SAP, nhưng ngân hàng chưa báo nợ/thông tin sao kê chưa được post.
- **Incoming checks/incoming collections:** doanh nghiệp ghi nhận khoản thu qua tài khoản trung gian, chờ xác nhận đã vào tài khoản ngân hàng.
- Các bước khác như **bank transfer giữa hai tài khoản, cash pooling, payment service provider settlement**: thiết kế có thể có tài khoản trung gian khác và luồng reconciliation riêng.

SAP có thể ghi nhận payment vào **bank clearing** trước; khi có **Electronic Bank Statement (EBS)** hoặc sao kê thủ công, hệ thống hạch toán **bank G/L chính** và clear bank subaccount. Như vậy **AP invoice đã được cleared bởi payment** không chứng minh **bank đã ghi Nợ** cùng kỳ.

```mermaid
flowchart LR
    INV["AP Invoice: Có phải trả"]
    PAY["Payment run / outgoing payment"]
    CLR["Bank outgoing clearing: Dư Có chờ sao kê"]
    BANK["Bank main G/L"]
    STAT["Bank statement / EBS"]
    MATCH["Clearing document, đối chiếu statement"]
    INV --> PAY --> CLR
    STAT --> BANK
    STAT --> MATCH --> CLR
```

**Bút toán minh họa luồng thanh toán ra ngoài:**

| Sự kiện | Debit | Credit | Số tiền |
|---|---|---|---:|
| Tạo payment cho supplier | Supplier AP | Bank outgoing clearing | 40.000.000 VND |
| Sao kê ngân hàng xác nhận đã trừ tiền | Bank outgoing clearing | Bank main G/L | 40.000.000 VND |

Sau khi **hai dòng clearing** được đối ứng đúng, bank outgoing clearing hết open item tương ứng và **bank main** giảm đúng số tiền. Dòng thứ hai không được tạo trùng chỉ vì sao kê chưa được import ở lần đầu.

Đối với tiền vào, nếu doanh nghiệp dùng incoming clearing: lúc ghi nhận khoản thu **Debit incoming bank clearing / Credit customer AR**; khi sao kê ghi Có ngân hàng, **Debit bank main G/L / Credit incoming clearing**. Cách tổ chức chi tiết và thứ tự có thể khác tùy EBS posting rules/processing rules.

### 7.2. Đọc ba loại số dư

| Số | Phản ánh | Lỗi nếu so trực tiếp |
|---|---|---|
| **Bank statement closing balance** | Tiền ngân hàng thực ghi nhận đến statement cut-off/value date theo ngân hàng. | Có thể không cùng posting date với sổ SAP. |
| **Main bank G/L balance** | Những nghiệp vụ đã post vào G/L ngân hàng chính. | Chưa bao gồm payment đang nằm ở bank subaccount. |
| **Outstanding bank clearing** | Payment/receipt đã post trung gian nhưng chưa được clear bởi sao kê hoặc xử lý. | Không phải mọi dòng open đều là “ngân hàng chưa chuyển”; có thể do thiếu matching, phí, sai reference, payment bị trả lại. |

Đối chiếu cần tách:

1. **Timing difference hợp lệ:** tiền đã chuyển/ngân hàng ghi nhận nhưng sao kê tới chậm, clearing sẽ được xử lý sau.
2. **Reconciliation exception:** bank statement đã nhập nhưng dòng chưa post/clear vì **posting rule**, bank reference, account symbol, value date, fee hoặc thiếu posting.
3. **Sai nghiệp vụ:** payment duplicate, sai đối tượng, returned payment, reversal thiếu hoặc post nhầm account.
4. **Accounting policy/close:** outstanding bank clearing được phân loại vào dòng **cash, liabilities/receivables, payments in transit** theo chính sách và bản chất, không mặc nhiên net hết vào cash.

**Công cụ:** `F110` và payment log, `F-53`/`F-28` nếu thanh toán thủ công; bank statement monitor **Manage Bank Statements**, **Reprocess Bank Statement Items**, `FEBAN`/`FEBA` hoặc tương đương, `FBL3N`/`FAGLL03`, `FEB_BSPROC` hoặc app thực tế. Việc import statement có thể do EBS file, API, bank communication management và middlewares; phải kiểm tra **message ID và statement ID**.

### 7.3. Cut-off và tương quan với kỳ báo cáo

Giả sử bank statement value date là **30/11** nhưng được import **01/12**, điều tra cần phân biệt:

- **Bank value date** (ngày ngân hàng thực thi) không tự quyết định **FI posting date**.
- Nếu kế toán post vào **30/11**, cần kỳ **11/2026 còn mở** và chính sách back-posting cho phép.
- Nếu post vào **01/12**, bank G/L kỳ 11 chưa ghi dòng đó; bank reconciliation cần trình bày reconciling item dựa trên proof ngân hàng và thời điểm thanh toán.
- Nếu **payment bị trả lại**, phải xử lý returned payment, công nợ được mở lại hoặc bút toán đảo thích hợp; không đơn giản clear bank subaccount bằng bất kỳ dòng cùng số tiền.

## 8. Quy trình đối chiếu cuối kỳ có thứ tự

### Bước 1. Lập phạm vi và thu thập số dư

Xác định **company code, fiscal year/period, ledger, chart of accounts, valuation currency, cut-off T0, các G/L GR/IR, AP/AR reconciliation và bank subaccounts**. Xuất:

- Trial balance/G/L balance tại T0 và G/L line items tương ứng.
- AP/AR **open at key date**, gồm invoice, credit memo, payment, residual, special G/L.
- GR/IR open items nhóm theo PO item và thông tin PO History.
- Bank main/subaccounts, EBS statement ending balance và statement processing status.

Ghi nguồn báo cáo, biến thể selection, ngày trích xuất, người trích và currency. Nếu hai báo cáo được lấy ở **hai cut-offs khác nhau**, ghi tạm trạng thái **not comparable**, chưa yêu cầu sửa dữ liệu.

### Bước 2. Phân tích GR/IR và xử lý nghiệp vụ

1. Chọn những PO items có open GR/IR số dư khác zero tại T0, ưu tiên theo giá trị và tuổi nợ.
2. So **GR net quantities/values – IR net quantities/values**, đã tính reversal/returns/credit memo, price difference/FX và PO account assignment.
3. Nếu GR > IR: làm rõ còn invoice không, supplier đã gửi chưa, chứng từ tháng sau có đúng PO không.
4. Nếu IR > GR: hỏi Warehouse/Purchasing có hàng còn chờ, có GR post trễ, hàng trả lại hoặc invoice sai không.
5. Nếu amount = 0 nhưng open: chạy test `F.13`, kiểm tra grouping và clearing criteria.
6. Nếu số dư hợp lệ tại cuối kỳ: giữ open và dùng **F.19** theo yêu cầu báo cáo, không tự xóa.
7. Nếu chênh do nghiệp vụ sai: sửa/reverse **chứng từ gốc đúng**; nếu **không còn GR/IR tương lai** và có approval, xem `MR11` theo chính sách.
8. Chạy lại GR/IR exception list; lưu before/after và owner cho các khoản còn mở.

### Bước 3. Đối chiếu AP/AR theo ngày và theo chứng từ

1. Nhóm **supplier/customer, due date, reference, company code, currency** và số dư ròng.
2. Kiểm tra payment/credit memo đã post nhưng chưa clear; phân biệt **partial payment vs residual item vs on-account**.
3. Ghép các dòng với **clearing document/date** nếu đã clear sau T0 để giải thích vì sao còn open tại T0.
4. Kiểm tra **reconciliation accounts** và special G/L; nếu lệch số tổng, so từng FI document, posting key và địa chỉ company code/BP.
5. Phân loại: chưa đến hạn, quá hạn, tranh chấp, thiếu invoice, nhầm BP, unallocated cash, FX/revaluation.
6. Chỉ clear khi có matching đủ chứng từ/approval; với chargeback/credit memo hoặc invoice sai, đi theo luồng adjustment/reversal được phê duyệt.

### Bước 4. Đối chiếu bank clearing với EBS

1. Lấy sao kê và danh sách statement items, xác định closing balance, value date, reference/End-to-End ID và tiền tệ.
2. Tra outstanding bank subaccounts theo **payment document, house bank, account ID, posting date, currency, amount**.
3. Phân biệt **bank chưa thực hiện payment** với **bank đã thực hiện nhưng SAP chưa post statement**; chứng cứ phải có ở ngân hàng.
4. Nếu EBS **đã có** nhưng không match/post: vào app **Reprocess Bank Statement Items** hoặc chức năng tương ứng; kiểm tra account symbols, posting/processing rules, clearing references, charge và permission.
5. Nếu statement **chưa có**: kiểm tra feed, lịch import, duplication status; không tạo bút toán ngân hàng giả.
6. Kiểm tra **returned payment, fee, netting, split transactions, FX** trước khi clear.
7. Đối chiếu lại bank main, clearing và bank statement sau khi xử lý; ghi reconciliation items còn outstanding.

### Bước 5. Hậu kiểm FI/CO và ký xác nhận

Sau khi điều chỉnh, chạy lại:

- GR/IR totals vs G/L and PO-level exception.
- AP/AR open subledger vs reconciliation G/L và aging.
- Bank main + bank clearing reconciliation vs bank statement.
- Phân loại báo cáo cuối kỳ, revaluation ngoại tệ (nếu áp dụng) và adjustment/reversal.
- Log chứng từ post/clear/reverse, kỳ hạch toán, vai trò phê duyệt và người chịu trách nhiệm.

Chỉ đánh dấu **đã đối chiếu** khi **số dư, trạng thái, nguồn gốc chứng từ và những chênh lệch còn tồn** đều giải thích được. Một số dư khác zero **có thể hoàn toàn đúng** tại cut-off nếu là GR đã nhận nhưng chưa có invoice, công nợ còn hạn hoặc payment đang chuyển hợp lệ.

## 9. Bài thực hành A — GR/IR cuối kỳ

### 9.1. Đề bài

Tại company code `C100`, PO **`4500007290` item `10`** mua vật tư `RM-100`. Giá **1.000.000 VND/EA**, không có chiết khấu, delivery cost, VAT, FX hoặc chênh lệch định giá trong tình huống. Đến cuối ngày **30/11/2026**:

- Goods receipt: **100 EA**, tổng **100.000.000 VND**, đã post 101.
- Invoice receipt: **70 EA**, tổng **70.000.000 VND**, đã post và hợp lệ.
- Nhà cung cấp dự kiến gửi hóa đơn cho **30 EA** còn lại vào tháng 12.
- GR/IR G/L mẫu `191100` là open-item managed, account key `WRX` trỏ về đây. Không có dòng nào khác trên PO item.

Hãy trả lời: (a) bút toán, (b) GR/IR balance và dấu Nợ/Có, (c) lượng hàng chưa invoiced, (d) có được dùng `F.13` để xóa 30 triệu, dùng `MR11` hoặc `F.19` không, và (e) trạng thái sau khi hóa đơn bổ sung được post ngày 05/12.

### 9.2. Đáp án tự đối chiếu

| Giao dịch | Debit | Credit | Giá trị |
|---|---|---|---:|
| GR 101, 100 EA | Inventory | GR/IR `191100` | **100.000.000 VND** |
| IR, 70 EA | GR/IR `191100` | AP Supplier | **70.000.000 VND** |
| Số dư GR/IR tại 30/11 | | **GR/IR dư Có** | **30.000.000 VND** |

```text
GR qty - IR qty      = 100 - 70 = 30 EA
GR value - IR value  = 100.000.000 - 70.000.000
                     = 30.000.000 VND (GR/IR dư Có)
```

- **F.13:** không thể clear **số dư khác 0** của đúng nhóm PO item chỉ bằng automatic clearing.
- **MR11:** **không thích hợp** trong ca này vì nhà cung cấp còn invoice hợp lệ dự kiến đến.
- **F.19:** có thể thực hiện **regrouping/reclassification** cuối kỳ nếu chính sách báo cáo yêu cầu; số dư ở PO gốc vẫn là chênh GR/IR đang chờ hóa đơn.
- **Ngày 05/12:** nếu nhà cung cấp gửi thêm invoice **30 EA × 1.000.000 = 30.000.000 VND** với posting date tháng 12 và được MIRO post, thì GR/IR **Nợ thêm 30 triệu**, tổng G/L của PO item có **zero net**. Sau khi `F.13` clearing thành công theo criteria phù hợp, open GR/IR items của nhóm được đánh dấu cleared, nhưng **không thay đổi số dư kinh tế của tháng 11**.

**Phân biệt cut-off:** invoice post tháng 12 không “được tính ngược” thành invoice đã ghi tháng 11. Khi báo cáo 30/11, 30 triệu vẫn thuộc nhóm **goods received not invoiced**.

## 10. Bài thực hành B — khoản mở công nợ AP

### 10.1. Đề bài

Đây là một **ca độc lập** với bài A. Supplier `V-100` có invoice `5100001210` ghi nhận **120.000.000 VND** tại company code `C100` vào tháng 11, ngày đến hạn **25/11/2026**. Trước cut-off **30/11/2026** đã có:

- Khoản thanh toán đã post **75.000.000 VND**.
- Credit memo đã post **10.000.000 VND** và được chấp nhận áp dụng cho invoice.
- Không có khoản chiết khấu, WHT, FX, phí, invoice hoặc credit khác.
- Giả định invoice, payment và credit memo được **clear đúng và tạo một residual item** theo cơ chế clearing được chọn trên hệ thống.

Tính: (a) công nợ ròng còn phải trả, (b) open item kỳ vọng sau residual clearing, (c) ý nghĩa nếu thanh toán **chưa clearing** với hóa đơn, và (d) tình trạng quá hạn tại ngày chốt theo ngày đến hạn của invoice gốc.

### 10.2. Đáp án tự đối chiếu

| Nghiệp vụ trên AP | Ảnh hưởng công nợ (VND) |
|---|---:|
| Supplier invoice | **+120.000.000** |
| Payment áp dụng | **−75.000.000** |
| Credit memo áp dụng | **−10.000.000** |
| **Nợ phải trả ròng** | **35.000.000** |

```text
Remaining AP = 120.000.000 - 75.000.000 - 10.000.000
             = 35.000.000 VND
```

Với giả định **residual clearing** đã post, invoice gốc cùng payment/credit memo được cleared theo thiết kế và **một residual AP item 35.000.000 VND** còn open. Nếu thanh toán được post theo kiểu **partial payment** và **chưa clearing**, có thể tồn **invoice Có 120 triệu**, **payment Nợ 75 triệu**, **credit memo Nợ 10 triệu** cùng mở; **net open AP vẫn 35 triệu** dù số lượng dòng open khác nhau. Không được cộng hóa đơn 120 triệu và residual 35 triệu như hai nghĩa vụ riêng nếu residual đã thay thế invoice gốc qua clearing.

Từ ngày đến hạn invoice gốc 25/11 đến ngày chốt 30/11 là **5 ngày lịch quá hạn** theo phép tính đơn giản. **Ngày đến hạn của residual item** phải xem theo payment terms và cách hệ thống xử lý clearing; không mặc định luôn là ngày 25/11. Nếu report aging phân loại theo quy tắc khác, ghi rõ phương pháp được phê duyệt.

**Đối chiếu:** xem `FBL1N` hoặc Manage Supplier Line Items theo **open at 30/11**, clearing doc/date, total open AP theo supplier và reconciliation G/L; phân loại residual/unallocated payment, tránh kết luận chỉ từ G/L total.

## 11. Bài thực hành C — outgoing payment đang chuyển

### 11.1. Đề bài

Đây là một **ca độc lập**, không cộng giá trị với A hoặc B. Company code `C100` có:

- **Main bank G/L** `112100`: số dư Nợ **250.000.000 VND** ngay trước payment.
- **Outgoing bank clearing** `112199`: số dư ban đầu **0 VND**.
- Ngày **30/11/2026**, hệ thống post payment **40.000.000 VND** trả supplier, đã clear đúng AP invoice: **Nợ Supplier AP / Có Outgoing bank clearing**.
- Sao kê ngân hàng cuối ngày 30/11 chứng minh ngân hàng **đã ghi Nợ 40 triệu**, ending balance **210.000.000 VND**, nhưng tới thời điểm chạy báo cáo SAP, statement **chưa được post**.
- Sau đó EBS được xử lý theo posting date được phép, tạo bút toán **Nợ clearing 40 triệu / Có main bank 40 triệu**, rồi clear đúng bank subaccount. Không có phí, tỷ giá, giao dịch khác.

Yêu cầu: tính (a) main bank G/L trước EBS, (b) dư bank clearing, (c) ngân hàng thực theo sao kê, (d) reconciling difference, và (e) số dư sau EBS.

### 11.2. Đáp án tự đối chiếu

| Mốc | Main bank G/L (Nợ) | Bank outgoing clearing | Bank statement | Giải thích |
|---|---:|---:|---:|---|
| Trước payment | 250.000.000 | 0 | 250.000.000 | Cân trước giao dịch. |
| Sau payment, trước EBS | **250.000.000** | **Có 40.000.000** | **210.000.000** | Bank main chưa giảm, clearing đang chờ EBS. |
| Sau EBS và clearing thành công | **210.000.000** | **0** | **210.000.000** | Bút toán ngân hàng và clearing khớp. |

```text
Main bank G/L trước EBS                 = 250.000.000 VND
Outstanding outgoing bank clearing      =  40.000.000 VND (Có)
Số dư có điều chỉnh để đối chiếu ngân hàng = 250.000.000 - 40.000.000
                                         = 210.000.000 VND
Bank statement                           = 210.000.000 VND

Sau EBS:
Dr Bank clearing 40.000.000 / Cr Main bank 40.000.000
Bank clearing ròng = 0, Main bank = 210.000.000
```

**Cảnh báo nghiệp vụ:** phép `Main bank − outgoing clearing` là **phép đối chiếu của đúng ca này**, không phải công thức báo cáo tài chính chung cho mọi bank subaccount. Giá trị phải trình bày trên bảng cân đối tùy bản chất, cut-off, chính sách phân loại và các khoản outstanding khác. Nếu EBS post với **posting date 01/12**, không sửa báo cáo 30/11 bằng cách giả định G/L main bank đã giảm từ tháng 11; giữ reconciling item và xử lý kỳ theo chính sách.

Trong bài này, AP invoice đã clear từ **payment** và **không cần tạo payment thứ hai**. Nguyên nhân main bank G/L chưa giảm là **EBS/statement chưa post và bank clearing còn open**.

## 12. Bài thực hành D — incoming cash chưa được phân bổ

Đây cũng là **ca độc lập** với ba ca trước, dùng để phân biệt **công nợ mở** và **tiền đang chuyển**.

Customer `C-200` có invoice **90.000.000 VND**. Doanh nghiệp đã xác nhận nhận tiền **50.000.000 VND** qua tài khoản incoming clearing (Nợ incoming clearing / Có Customer AR) nhưng bank statement chưa được post. Nếu **chưa clear payment đối ứng với invoice**, báo cáo AR có thể xuất hiện:

| Open items customer | Debit (VND) | Credit (VND) |
|---|---:|---:|
| Customer invoice | **90.000.000** | |
| Unallocated incoming payment | | **50.000.000** |
| **Net AR** | **40.000.000** | |

Người học cần kiểm tra **payment reference, remittance advice, customer ID và business partner**, rồi clear invoice với payment theo quyền và chính sách được giao. Bước này xử lý **phân bổ công nợ**; **incoming clearing 50 triệu** vẫn còn cho đến khi statement chứng minh tiền vào main bank và entry tương ứng được post/clear. Không tự động giả định bank đã nhận chỉ vì customer balance đã giảm.

Sau khi EBS hợp lệ: **Nợ Main bank / Có Incoming clearing 50 triệu** (theo mô hình bài tập). Với invoice đã thu đủ 50 triệu theo số được xác nhận, **AR net còn 40 triệu**; incoming clearing về **0**; main bank tăng **50 triệu**. Nếu bank statement thực chỉ có 49,9 triệu do phí hoặc thiếu tiền, phải xác định phí/short payment, không clear 50 triệu mù quáng.

## 13. Quy tắc phát hiện sai lệch và xử lý

| Phát hiện | Gợi ý nguyên nhân | Cách hành động đúng |
|---|---|---|
| GR/IR Có 30 triệu theo PO item | GR > IR; supplier chưa gửi hóa đơn | Ghi unmatched GR, làm việc với AP/MM, cân nhắc F.19 theo chính sách, chờ invoice. |
| GR/IR Nợ 30 triệu theo PO item | Invoice > GR hoặc reversal GR | Tra inbound, PO history, invoice duplication và missing GR. |
| GR/IR net zero nhưng open items còn | Chưa automatic clearing hoặc criteria mismatch | Simulate `F.13`, kiểm tra PO/item/grouping, post khi đủ điều kiện. |
| GR/IR số dư lâu năm, final invoice đã xác nhận | No further GR/IR hoặc nghiệp vụ lỗi | Xin xác nhận Purchasing/AP, đánh giá correction/MR11 theo policy, kiểm tra FI impact. |
| AP thanh toán rồi vẫn thấy invoice open | Partial payment/uncleared payment, wrong supplier/reference | Phân biệt payment on account/residual; clear đúng item hoặc xử lý sai đối tượng. |
| AR invoice+payment cùng open nhưng net nhỏ | Unallocated receipt | Match bank advice/reference và clear AR phù hợp, không tạo receipt mới. |
| AP/AR open at key date khác open today | Clearing diễn ra sau key date | Kiểm tra clearing date, giải thích số dư lịch sử đúng. |
| AP/AR chênh reconciliation G/L | Sai scope, special G/L, manual posting hoặc currency valuation | So FI doc/GL account, ledger/currency, special G/L, closing postings. |
| Bank main khác statement đúng số outstanding transfer | EBS chưa post hoặc subaccount chưa clear | Tra statement ID, payment document, bank clearing; post/clear đúng EBS. |
| EBS item lỗi auto posting | Posting/processing rule, account symbol, no match, fee, duplicate | Reprocess Bank Statement Items/FEBA theo status; không tạo payment/receipt trùng. |
| Bank statement đã clear nhưng balance vẫn lệch | Transaction ngoài phạm vi, FX, ngày hạch toán, reversal, phí | Chốt lại date/house bank/account ID, kiểm tra statement lines và FI docs. |
| G/L có chênh lệch ngoại tệ sau clearing | Exchange differences/valuation chưa post hoặc sai tỷ giá | Kiểm tra document/local currency, settlement gain/loss, valuation policy. |

## 14. Quy trình nghiệm thu tại ngày khóa sổ

Đề nghị lưu một **close package** gồm bảng số dư, chứng từ và trách nhiệm xử lý:

| Kiểm soát | Bằng chứng PASS | Owner khuyến nghị |
|---|---|---|
| Cut-off / scope | Company code, kỳ, ledger, currency, key date và báo cáo nguồn thống nhất | FI Close |
| GR/IR | PO-level list có GR/IR value/net qty, reason, next action; tổng khớp G/L | AP + Purchasing + Warehouse |
| F.13 | Simulation và log clearing thành công cho nhóm zero; remaining exceptions có giải thích | FI-GL |
| MR11 | Nếu dùng: approval rằng không còn GR/IR tương lai, FI impact và chứng từ maintenance | MM/AP/FI |
| F.19 | Nếu dùng: adjustment, tài khoản đối ứng, reversal date và presentation đúng | FI Close |
| AP/AR | Open at key date và reconciliation G/L khớp; aging, partial/residual, payment-on-account rõ | AP/AR |
| Bank clearing | Statement ending, payment/receipt refs, bank main + clearing, outstanding/reprocessing list | Bank Accounting/Treasury |
| FI/CO & currency | Bút toán hợp lệ, kỳ post đúng; tỷ giá, revaluation, chênh lệch được giải thích | FI-GL/CO |
| Audit | Chứng từ gốc, post/clear/reversal doc, thời gian, lý do, approver và ảnh đối chiếu | Process owner |

**Mẫu log một chênh lệch:**

```text
Company code: C100
Close key date: 30/11/2026
Object type: GR/IR | AP | AR | BANK_CLEARING
Source document / PO item / partner: <ID thực>
G/L account / currency: <ID> / <currency>
Opening balance / movement / closing balance: <amounts>
Expected status at cut-off: <status>
Actual status: <status>
Difference: <signed amount + unit>
Evidence: <material doc, invoice, FI doc, clearing doc, statement>
Root cause: <missing GR/IR, unmatched payment, pending EBS, ...>
Decision: <wait | clear | correct | reclassify | MR11 | escalate>
Accounting impact/period: <entry + fiscal period>
Owner / approval / target date: <fields>
T1 verification: <balance + status + evidence>
```

Một khoản **chưa clear** chưa chắc phải giải quyết bằng bút toán; một bút toán **đã cân Nợ/Có** chưa chắc đã giải quyết đúng nghiệp vụ. Chỉ nghiệm thu khi đối chiếu được **nguyên nhân, dữ liệu nguồn, FI amount, trạng thái open/cleared và thời điểm ghi nhận**.

## 15. Câu hỏi ôn tập

1. GR/IR của PO item dư Có 30 triệu, supplier xác nhận chưa xuất invoice. Tại sao không nên dùng MR11 để đóng số dư này?
2. F.13 chạy thành công với hai dòng GR/IR Nợ/Có cùng 100 triệu. Số dư GL có đổi không, và trạng thái open items thay đổi thế nào?
3. Vì sao tài khoản GR/IR tổng bằng zero **không đủ** để kết luận PO items đều khớp?
4. AP invoice thanh toán 75 triệu nhưng còn open invoice 120 triệu và open payment Nợ 75 triệu. Net outstanding là bao nhiêu, và đây có thể là kiểu thanh toán gì?
5. Invoice có posting date 20/11, clearing date 03/12. Trên report **open at 30/11** cần hiện item này không?
6. Bank main có 250 triệu, outgoing bank clearing có dư Có 40 triệu, ngân hàng báo 210 triệu. Đây là lỗi bắt buộc phải post payment thêm hay là reconciliation timing difference?
7. Khi bank statement đã nhập nhưng outgoing clearing vẫn còn open, bạn cần xem những document reference, amount, account symbol và posting rule nào?
8. MR11, F.19 và F.13 khác nhau ở điểm nào về mục tiêu nghiệp vụ và ảnh hưởng FI?

**Gợi ý:** (1) còn IR hợp lệ trong tương lai; (2) clearing status thay đổi, không tạo GR/IR mới; (3) dư Nợ PO A có thể bù dư Có PO B; (4) 45 triệu nếu chưa có credit memo, có thể partial payment chưa clearing; (5) có, vì clearing sau key date; (6) khả năng dòng payment đang chuyển, cần kiểm tra sao kê; (7) payment ID, statement ID, house bank, bank subaccount, match rule, date/currency; (8) clearing zero, maintenance quantity differences, regrouping reporting là ba mục đích khác nhau.

## 16. Tài liệu SAP tham khảo

Các nguồn SAP Help dưới đây giải thích nghiệp vụ tiêu chuẩn. Chọn đúng **release, deployment model, ledger, localization và cấu hình FI/MM/Bank** của tenant trước khi thao tác:

- [SAP Help — GR/IR Clearing Account (matching theo PO number và item, F.13)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/f47fd1538cdf4608e10000000a174cb4.html).
- [SAP Help — Clear GR/IR Clearing Account (MR11)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/72256b54f94c8f4ce10000000a4450e5.html).
- [SAP Help — Automatic Clearing (F.13)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/8db4855746fa0322e10000000a44147b.html).
- [SAP Help — Analyze GR/IR Clearing Accounts and Display Acquisition Tax (F.19)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/3c4386576d360722e10000000a44147b.html).
- [SAP Help — Reconcile GR/IR Accounts (F3302)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/17f3a45189524e78b4a80bf51ff2b741.html).
- [SAP Help — Manage Supplier Line Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/26b51d1773a04bcea7d2cc029bca45b4/86248754a0cd9d62e10000000a445394.html).
- [SAP Help — Manage Customer Line Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/37e57e54279c2457e10000000a44176d.html).
- [SAP Help — Bank Accounts and Bank Subaccounts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/848f8ce21bcd4f67bce77494799e2257/1e04c55368511d4be10000000a174cb4.html).
- [SAP Help — Reprocess Bank Statement Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a8aaa72cb39a48528b39b61623c15baa/bc1fe656fe590950e10000000a44147b.html).
- [SAP Help — Clearing Process and Residual Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/a21af993466648b994144cdd15ab1a39.html).
