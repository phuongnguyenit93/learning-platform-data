# Kiểm tra đảo giao dịch cùng tác động lên chứng từ trước và sau

## 1. Bối cảnh nghiệp vụ và mục tiêu

Trong SAP, một giao dịch đã ghi sổ có thể cần **đảo (reversal)** khi người dùng post nhầm số lượng, tài khoản, ngày hoặc đối tượng tham chiếu. Nhưng việc đảo không chỉ tạo một dòng số âm: nó có thể ảnh hưởng **document flow, trạng thái đơn hàng, tồn kho, công nợ, thuế, giá trị kế toán, chi phí sản xuất và dữ liệu tích hợp**. Ví dụ, một outbound delivery đã post goods issue (PGI) và lập hóa đơn; nếu chỉ đảo bút toán FI, chứng từ giao hàng, xuất kho và hóa đơn SD có thể vẫn ở trạng thái đã hoàn tất, tạo sai lệch giữa các phân hệ.

Đây là bài thuộc chương **Kiểm thử nghiệp vụ** của **SAP_FUNCTIONAL**, nơi người học thực hành cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu **dữ liệu chủ, chứng từ và bút toán giữa các phân hệ** để nhận diện sai lệch. Trọng tâm là **kiểm thử đảo giao dịch, theo dõi chứng từ trước/sau và chứng minh tác động ròng**. Bài viết dành cho người làm SAP Functional, kiểm thử tích hợp (SIT), kiểm thử chấp nhận (UAT) và hỗ trợ đóng kỳ.

Sau bài, người học có thể:

1. Phân biệt **reversal**, **cancellation**, **reset clearing**, **returns**, **credit/debit memo** và **correction/reposting**.
2. Xác định đúng **ứng dụng tạo nghiệp vụ gốc** và chức năng đảo phù hợp trong **FI, MM, SD, PP**, kể cả phụ thuộc giữa chứng từ trước và sau.
3. Định nghĩa ba điểm đo **trước giao dịch (S0)**, **sau giao dịch gốc (S1)** và **sau đảo (S2)**; đối chiếu quantity, value, status, document flow và audit trail.
4. Viết ca kiểm thử thành công, bị chặn và ngoại lệ như **clearing đã thực hiện, hàng đã tiêu thụ, billing đã tạo, kỳ hạch toán đã đóng, batch/serial và giao tiếp EWM**.
5. Phát hiện tình trạng **đảo kỹ thuật thành công nhưng một hệ quả nghiệp vụ chưa được khôi phục**, và lưu bằng chứng đủ để truy nguyên.

**Giả định:** bài sử dụng khái niệm phổ biến trong SAP ERP/ECC và SAP S/4HANA. Mã giao dịch SAP GUI được nêu để nhận diện luồng, nhưng SAP Fiori, Public Cloud, embedded/decentralized EWM, movement types, reversal reason, negative posting và các bước tự động có thể khác theo phiên bản/cấu hình. Các mã chứng từ, vật tư, tài khoản, số tiền, ngày, thuế suất trong ví dụ đều **giả định đào tạo**, không phải số liệu hệ thống thực hoặc hướng dẫn hạch toán pháp lý.

## 2. Phân biệt các thao tác dễ bị gọi chung là “đảo”

| Nghiệp vụ | Ý nghĩa | Bằng chứng mong đợi | Điều không được suy ra |
|---|---|---|---|
| **Reversal** | Ghi giao dịch đối ứng có **tham chiếu giao dịch gốc** để vô hiệu tác động theo quy tắc của ứng dụng. | Original document, reversal document, số tiền/lượng, posting date, reversal reason, liên kết chứng từ. | Bản ghi gốc bị xóa khỏi audit trail. |
| **Cancellation** | Hủy chứng từ nghiệp vụ đã phát sinh, ví dụ hủy SD billing hoặc MM invoice bằng công cụ tương ứng; thường sinh chứng từ hủy/đảo. | Original–cancellation document flow, trạng thái hủy, FI posting đối ứng khi có. | Mọi chứng từ trước đó như delivery, PO hoặc goods movement cũng tự hủy. |
| **Reset Clearing** | Xóa quan hệ tất toán giữa các khoản mở đã được clearing; có thể kết hợp đảo clearing document. | Clearing number/date được reset, open item hiện lại nếu phù hợp, tài liệu FI liên quan. | Reset clearing đã tự đảo hóa đơn mua/bán gốc. |
| **Return** | Giao dịch **trả hàng vật lý** sau mua/bán, thường có chứng từ trả, goods movement và chứng từ thương mại. | Return delivery, stock movement, credit memo liên quan theo quy trình. | Return là cùng một thao tác với đảo giao dịch post nhầm ngay lập tức. |
| **Credit/debit memo** | Giảm/tăng giá trị phải thu/phải trả, doanh thu, thuế theo nguyên nhân được phê duyệt. | Chứng từ điều chỉnh và bút toán tài chính theo reference. | Stock tự tăng/giảm nếu không có logistics movement. |
| **Correction/Repost** | Đăng chứng từ đúng sau khi đã đảo hoặc điều chỉnh chứng từ sai. | Chứng từ đúng mới, reference tới lỗi/đảo và biên bản thay đổi. | Repost tự xóa được các hệ quả còn treo từ chứng từ gốc. |

**Quy tắc chọn luồng:** nếu sự kiện gốc phát sinh ở **MM, SD hoặc PP**, phải sử dụng **chức năng đảo của chính phân hệ nguồn** khi nghiệp vụ yêu cầu để đảm bảo cập nhật **logistics status, PO history, invoice history hoặc order confirmation**. Gọi **FB08** trực tiếp lên FI document được sinh bởi một giao dịch MM/SD không phải cách thay thế chức năng đảo MM/SD.

### 2.1. “Đảo hoàn toàn” nghĩa là gì?

Ở mức số học, kết quả ròng của một giao dịch và bản đảo có thể bằng không:

~~~text
Tác động ròng = Tác động từ chứng từ gốc
              + Tác động từ chứng từ đảo

Ví dụ lượng xuất:
    −10 EA (GI gốc) + 10 EA (GI reversal) = 0 EA

Ví dụ tiền ở cùng đơn vị tiền/khoản mục:
    Nợ chi phí 1.000.000 + Có chi phí 1.000.000 = 0
~~~

Tuy nhiên **số ròng bằng 0 là điều kiện cần, chưa phải điều kiện đủ**. Còn phải kiểm:

- **Original còn tồn tại**, được liên kết với reversal; truy được ai, khi nào, lý do nào.
- **Trạng thái nghiệp vụ** được điều chỉnh: delivery có thể trở lại “GI not yet started”; invoice được đánh dấu cancelled; confirmation production bị cancelled; PO history thêm dòng đảo.
- **Những chứng từ đã phát sinh sau** có thể tạo ràng buộc: đã clearing invoice, đã lập billing, đã sử dụng hàng nhập, đã chuyển kho hoặc đã settlement.
- **Tồn kho sau đảo** có thể không khớp S0 nếu đã có giao dịch khác trong thời gian giữa S1 và S2.
- **Số tiền trong kỳ** có thể khác do post reversal sang kỳ mở khác, tỷ giá, valuation, thuế, negative postings hoặc các nghiệp vụ tiếp theo.

### 2.2. Ba trạng thái bắt buộc của một kịch bản kiểm thử

| Điểm đo | Thời điểm | Thông tin phải chụp |
|---|---|---|
| **S0 – Before** | Trước khi tạo giao dịch gốc | Stock/available quantity, FI balance/open items, PO/SO/order status, document flow, dữ liệu chủ và ngày hạch toán. |
| **S1 – Original Posted** | Sau khi post giao dịch gốc và xác nhận đã xử lý | Số chứng từ gốc, reference, movement/condition, quantity, currency, amount, FI postings, trạng thái nghiệp vụ. |
| **S2 – Reversed** | Sau khi đảo và mọi bước liên quan hoàn tất | Số chứng từ đảo, liên kết gốc–đảo, quantity/value ròng, trạng thái nguồn và chứng từ downstream, logs, số liệu sau cùng. |

Nếu có chỉnh sửa lại đúng nghiệp vụ sau đảo, ghi thêm **S3 – Reposted Correctly**. **Không dùng số ở S3 để che sai lệch giữa S1 và S2**.

## 3. Chuỗi phụ thuộc chứng từ: vì sao không thể đảo tùy thứ tự?

~~~mermaid
flowchart TD
    A["Procure-to-Pay: PO"] --> B["Goods Receipt (GR)"]
    B --> C["Supplier Invoice"]
    C --> D["Payment / Clearing"]
    D -. "Kiểm và reset clearing nếu cần" .-> C
    C -. "Cancel MM invoice đúng ứng dụng" .-> B
    B -. "Cancel material document/GR" .-> A
    E["Order-to-Cash: Sales Order"] --> F["Outbound Delivery"]
    F --> G["Post Goods Issue (PGI)"]
    G --> H["Billing Invoice"]
    H --> I["Payment / Clearing"]
    I -. "Giải quyết clearing trước" .-> H
    H -. "Cancel billing" .-> G
    G -. "Reverse GI khi đủ điều kiện" .-> F
~~~

**Sơ đồ là mô hình phụ thuộc để kiểm thử, không phải quy tắc cứng “luôn đảo mọi mắt xích”.** Có ca chỉ cần đảo supplier invoice mà giữ GR; có ca chỉ cần đảo PGI và chưa hề lập billing; một số luồng đơn hàng có đặc thù về invoicing, partial delivery, EWM hoặc thuế. Chọn **đúng phạm vi giao dịch đã sai** rồi kiểm các downstream documents có ngăn thao tác hoặc cần điều chỉnh hay không.

### 3.1. Bảng nơi phát sinh và nơi kiểm tra

| Nguồn gốc nghiệp vụ | Chứng từ gốc | Công cụ đảo/hủy phổ biến | Phải kiểm thêm |
|---|---|---|---|
| **FI** – journal entry nhập trực tiếp | FI accounting document | **FB08** hoặc **Reverse Journal Entries/Manage Journal Entries**; **F.80** mass reversal nếu được phép | Reversal reason/date, clearing status, G/L, công nợ, tax, negative posting. |
| **FI** – open item đã được clearing | Clearing document, invoice/payment items | **FBRA** – reset clearing hoặc reset and reverse theo tình huống | Các open items được mở lại đúng; chứng từ thanh toán/bank đã xử lý chưa. |
| **MM** – nhập/xuất/chuyển kho | Material document (ví dụ GR 101) | **MIGO → Cancellation** theo material document; app material document phù hợp | Reversal movement (ví dụ 102 đối với 101), stock/batch/serial, PO history, valuation/FI. |
| **MM** – Logistics Invoice Verification | Supplier invoice document | **MR8M** (giao diện phù hợp), app Reverse Supplier Invoice nếu có | Invoice history, GR/IR, AP, input tax, payment/clearing. |
| **SD** – billing | Billing document | **VF11** hoặc app Cancel Billing Documents | Cancellation billing doc, document flow, AR, revenue và VAT. |
| **SD** – goods issue cho delivery | Delivery PGI và material document | **VL09** hoặc app Reverse GI / nghiệp vụ EWM tương ứng | Billing đã hủy nếu có; status GI, stock, COGS, delivery flow. |
| **PP** – production order confirmation | Confirmation record, goods movements liên quan | **CO13** hoặc app Cancel Production Order Confirmation | Status/yield/actual activity, backflush GI, auto GR, COGI/CO1P/COFC nếu có. |
| **Kho EWM/WMS** | Goods movements/warehouse tasks và delivery confirmation | Chức năng reverse trên **EWM/WMS** theo kiến trúc | Message/queue, ERP material doc, HU/bin, GI/GR đồng bộ, không replay trùng. |

**Phân biệt giao dịch:** FI reversal có thể đưa balance của một tài khoản về mức S0, nhưng không nhất thiết tạo **chứng từ material movement đảo**. Mục tiêu đối chiếu SAP Functional là phát hiện cả sự khác biệt ở document flow, quantity và valuation, không chỉ FI tổng.

### 3.2. Các ràng buộc cần kiểm trước khi thử

1. **Original đã post thực sự chưa?** Draft, parked, held, simulated hoặc tài liệu mới tạo chưa phải cùng loại với posted transaction.
2. **Đã bị đảo chưa?** Tìm reversal reference và log để tránh thao tác lặp.
3. **Có downstream document?** Invoice/clearing/billing, production confirmation, stock transfer, QM stock posting, warehouse tasks.
4. **Kỳ hạch toán còn mở?** Kiểm posting date, fiscal year, period và quyền nhập theo **OB52** hoặc app tương ứng. Không tự backdate.
5. **Stock hiện có đủ điều kiện để đảo?** Đã xuất dùng, split batch, serial number, quality stock, storage location, HU hay thuộc stock đặc biệt chưa?
6. **Có tích hợp kho/tax/eDocument ngoài hệ thống?** Xác định bên nắm quyền post và cơ chế reverse, message acknowledgment.
7. **Có dữ liệu FI/CO phát sinh sau?** Payment clearing, foreign currency valuation, settlement, transfer price, GR/IR adjustment, profit center/segment.

## 4. Thiết kế phép đối chiếu “trước – gốc – đảo”

### 4.1. Bộ khóa truy vết

Để không ghép nhầm các giao dịch có cùng amount, ghi tối thiểu:

| Khóa/chiều | Ý nghĩa |
|---|---|
| **Business scenario + source system** | P2P/O2C/PP/FI, ECC/S/4HANA/EWM, company code, plant. |
| **Original document ID** | Với accounting/material document ghi **document number + fiscal year + company code hoặc plant** theo ứng dụng. |
| **Reversal/cancellation document ID** | Chứng từ đảo, reversal year/date, reversal reason, reference gốc. |
| **Predecessor/successor reference** | PO item, invoice document, sales order/delivery item, production order/confirmation. |
| **Material, batch, serial, storage location** | Quantity/stock type, đơn vị cơ sở và phân đoạn hàng. |
| **G/L, tax code, cost object, currency** | Các dòng FI/CO, posting date, document/functional/local currency. |
| **Event timestamp & integration ID** | Phân biệt post đã xong ở nguồn với xác nhận chưa đến hệ đích. |
| **Source of truth trước/sau** | Chứng từ giao dịch, stock, FI line items, document flow và log thực tế. |

### 4.2. Công thức kiểm tra ròng có điều kiện

Giả sử cùng một phạm vi, cùng đơn vị đo và **không có giao dịch thứ ba xen giữa**:

~~~text
Delta_gốc = S1 − S0
Delta_đảo = S2 − S1
Delta_ròng = S2 − S0 = Delta_gốc + Delta_đảo

Điều kiện đối ứng kỳ vọng:
    Delta_gốc + Delta_đảo = 0

Kiểm lượng trên material/batch/stock type:
    Q_post_ròng = Q_original_posted + Q_reversal_posted

Kiểm tài khoản FI cùng currency:
    Amount_ròng = Σ FI(original) + Σ FI(reversal)
~~~

**Khi phát sinh giao dịch thứ ba**, phải đưa tác động hợp lệ của giao dịch đó vào phương trình:

~~~text
S2_expected = S0 + Δ(other legitimate transactions) + Δ(original) + Δ(reversal)
             = S0 + Δ(other legitimate transactions)   [nếu đảo đối ứng đầy đủ]
~~~

Đối với hóa đơn xuất đã được thanh toán, câu hỏi không chỉ là **tổng AR ròng**; còn phải kiểm **open item/clearing** và ảnh hưởng của chứng từ thanh toán. Đối với GR/PGI, phải kiểm **stock theo đúng plant/SLoc/batch/type** cùng **book inventory/accounting**, vì tổng stock của plant có thể che chênh ở một batch.

### 4.3. Khi nào amount ròng không đơn giản bằng 0?

| Trường hợp | Vì sao số S2 có thể khác S0 | Cách ghi nhận |
|---|---|---|
| **Đảo sang kỳ sau** | Số **lũy kế nhiều kỳ** có thể bù nhau nhưng **kỳ gốc** vẫn có phát sinh; kỳ đảo ghi đối ứng. | So từng fiscal period và cumulative, không kết luận “kỳ gốc đã xóa”. |
| **Ngoại tệ** | Amount trong document currency đối ứng, nhưng local currency có thể chứa conversion/FX valuation riêng. | So document currency, local currency, valuation và clearing differences. |
| **Stock valuation thay đổi** | Price control, inventory revaluation, GR/IR, material ledger hoặc các giao dịch xen giữa ảnh hưởng giá trị. | So material document/accounting document thực tế, phân tích price difference/valuation. |
| **Negative posting** | Có thể giảm transaction figures thay vì tăng cả turnover Nợ/Có như reversal thường. | So **balance và chỉ báo negative posting**; không so gross turnover một cách máy móc. |
| **Downstream chưa xử lý** | Payment clearing, billing, EWM confirmation, production backflush còn tồn. | Ghi là **reversal chưa hoàn chỉnh theo nghiệp vụ**, dù chức năng có thể trả success. |
| **Partial quantity** | Chỉ một phần giao dịch được đảo/hủy bằng quy trình được hỗ trợ; phần còn lại vẫn hợp lệ. | Đối chiếu theo item/event và số lượng mục tiêu, không ép về S0 toàn bộ. |

**Tách ba kết quả kiểm thử:** (a) **technical reversal success** – tạo được chứng từ đảo; (b) **business state restored** – quantity/status nghiệp vụ đúng; (c) **financial/control reconciliation passed** – FI/CO, công nợ, thuế và audit trail đúng. Một kết quả (a) không tự chứng minh (b) và (c).

## 5. Kiểm thử đảo FI: chứng từ kế toán, clearing và kỳ hạch toán

### 5.1. FI document được post trực tiếp

**Tình huống FI độc lập:** người dùng ghi nhầm khoản chi phí dịch vụ **1.200.000 VND** vào công nợ phải trả phát sinh, chưa có thuế và **chưa clearing**. Giả định hai tài khoản G/L ban đầu có số dư bằng 0 trong riêng phạm vi bài test; currency VND, không có chứng từ khác ảnh hưởng.

| Mốc | Tài khoản chi phí | Tài khoản phải trả/chi phí phải trả | Tổng Nợ/Có | Chứng từ |
|---|---:|---:|---|---|
| **S0** | 0 | 0 | 0 | Chưa ghi giao dịch |
| **S1 – FI gốc** | Nợ **1.200.000** | Có **1.200.000** | Cân | FI document giả định **F-1001** |
| **S2 – FI reversal** | Có **1.200.000** | Nợ **1.200.000** | Cân | Reversal document **F-1002** |
| **Ròng sau hai document** | **0** | **0** | Cân | Hai số chứng từ cùng còn trong lịch sử |

Chức năng thường gặp **FB08** hoặc app **Reverse Journal Entries/Manage Journal Entries** cần **reversal reason, posting date** và reference. Khi thành công phải kiểm:

1. **F-1001** vẫn xem được và được đánh dấu **đã đảo**, liên kết với **F-1002**.
2. Hai document có đúng **company code, fiscal year, currency, G/L, tax code/cost center nếu có**.
3. Sau đảo số dư ròng theo từng account/cost object được khôi phục theo giả định; **CO actual** nếu được tạo từ FI cũng phải kiểm tác động liên quan.
4. FI source list và chứng từ FI có **reversal date/reason**; không xóa dòng gốc khỏi báo cáo kiểm toán.

**Normal reversal** thường tạo posting đối ứng tăng transaction figures phía Nợ/Có; **negative posting** có thể hạch toán dấu âm theo cơ chế được bật, khiến turnover Nợ/Có khác. Cả hai cần kiểm **net balance**, chỉ báo và cấu hình. Không gán negative posting là tính năng mặc định cho mọi company code.

### 5.2. Tại sao đã clearing lại cần FBRA?

Giả sử hóa đơn phải trả **AP-01 = 5.500.000 VND** đã được thanh toán/tất toán bằng payment **PAY-01**; line item hóa đơn có **clearing document number**. Lúc này **FB08** trực tiếp đảo một journal đang chứa cleared item có thể bị từ chối.

~~~mermaid
flowchart TD
    A["FI invoice đã cleared?"] --> B{"Có clearing document?"}
    B -->|Không| C["Kiểm điều kiện rồi reversal qua ứng dụng nguồn"]
    B -->|Có| D["Kiểm payment/bank, partial clearing, ảnh hưởng kỳ"]
    D --> E["FBRA: Reset Clearing hoặc Reset and Reverse phù hợp"]
    E --> F["Đối chiếu open items và clearing references"]
    F --> G["Reversal invoice qua phân hệ nguồn nếu cần"]
    G --> H["Đối chiếu AP/AR, bank, tax và FI"]
~~~

**FBRA** có chức năng **Reset Clearing** và tùy tình huống **Reset and Reverse** clearing document. Reset clearing chỉ tác động quan hệ tất toán; **không đồng nghĩa đã reverse hóa đơn gốc hoặc chuyển tiền ngân hàng trở lại**. Nếu khoản thanh toán đã được đối chiếu ngân hàng, phải đánh giá thêm luồng bank statement/clearing và chủ sở hữu quy trình thanh toán.

Kiểm chứng cần có:

- Trước: line item được marked **Cleared**, có clearing number/date.
- Sau reset: các line items cần thiết trở lại **Open**, clearing references được xử lý đúng.
- Nếu có reversal: tạo **FI reversal document** của đúng clearing/posting theo phương thức được chọn.
- Không phát sinh một payment hoặc FI invoice trùng từ việc retry khi chỉ mới reset clearing.

### 5.3. Kỳ đã khóa và ngày đảo

Giao dịch gốc post ở **30/11/2027** nhưng đến **05/12/2027** mới phát hiện sai; giả sử kỳ 11 đã đóng, kỳ 12 mở. **Reversal reason/customizing** có thể cho phép đảo với **posting date của kỳ 12**.

Nếu amount gốc là 1.200.000 VND:

| Kỳ | Tác động nghiệp vụ sai | Tác động reversal | Ròng theo kỳ |
|---|---:|---:|---:|
| 11/2027 | +1.200.000 VND chi phí | 0 | **+1.200.000** |
| 12/2027 | 0 | −1.200.000 VND chi phí | **−1.200.000** |
| **Cộng hai kỳ** | +1.200.000 | −1.200.000 | **0** |

Vì vậy **kết quả cộng hai kỳ = 0 không có nghĩa báo cáo tháng 11 được viết lại**. Khi kiểm sau đảo cần lưu cả **posting date, document date, fiscal period, reversal reason, date control** và ảnh hưởng đóng kỳ. Không tự mở kỳ hoặc backdate để khớp một báo cáo.

## 6. Kiểm thử đảo MM: PO, Goods Receipt, Supplier Invoice

### 6.1. Trường hợp chỉ đảo nhập kho

**Tình huống MM-A độc lập:** có **PO-2001**, item 10 mua **100 EA** vật tư **RM-01**, giá **50.000 VND/EA** chưa thuế, plant **VN01**, SLoc **RM01**, giả sử giá trị GR đúng bằng PO net và không có giao dịch khác. Hàng đã GR bằng movement **101**.

~~~text
S0: stock ở plant/SLoc/batch kiểm thử = 0 EA
S1: 101 – GR 100 EA → stock = +100 EA
    Giá trị GR = 100 × 50.000 = 5.000.000 VND
    Minh họa: Nợ inventory 5.000.000 / Có GR-IR 5.000.000

S2: đảo bằng MIGO Cancellation tham chiếu material document gốc
    movement reversal thường là 102 – 100 EA
    stock ròng = +100 − 100 = 0 EA
    giá trị inventory/GR-IR ròng kỳ vọng = 0 theo giả định
~~~

Sau khi đảo, cần thấy **material document mới**, link tới **material document gốc**, và **PO history** có dòng cancellation/reversal. **PO item vẫn tồn tại** vì đảo GR không tự xóa PO; open-to-receive quantity và delivery status cần được kiểm lại.

**Phân biệt hủy một material document và xử lý một phần số lượng:** chức năng **Cancel Material Document** theo reference thông thường đảo nguyên lượng/items của document theo cơ chế hỗ trợ. Nếu nghiệp vụ muốn **đảo/điều chỉnh một phần**, cần dùng **movement/return/correction flow được phép** và tham chiếu đúng, không giả định màn hình “Cancel document” cho chỉnh tùy ý từng dòng. **Movement 102** cho hủy GR nhập nhầm khác với **return delivery/return to vendor**, thường là movement **122** hoặc luồng returns phù hợp; hai nghiệp vụ có ý nghĩa chứng từ khác.

### 6.2. Trường hợp GR đã có supplier invoice

**Tình huống MM-B độc lập:** giữ thông số PO 100 EA × 50.000 VND nhưng hiện có cả **supplier invoice** đã post qua **MIRO**, input VAT **10% được khấu trừ** theo giả định, hóa đơn chưa thanh toán/clearing. Đây là ví dụ kế toán đơn giản, không có freight, price difference, withholding tax hay sai biệt GR/IR.

| Mốc | Nợ | Có | Chứng từ |
|---|---|---|---|
| **S1a – GR** | Inventory **5.000.000** | GR/IR **5.000.000** | Material document **GR-2001** |
| **S1b – IR** | GR/IR **5.000.000**, Input VAT **500.000** | AP vendor **5.500.000** | MM invoice **IR-2001** và FI journal |
| **S2a – Cancel IR** | AP vendor **5.500.000** | GR/IR **5.000.000**, Input VAT **500.000** | **MR8M**/Reverse Supplier Invoice, IR cancellation |
| **S2b – Cancel GR** | GR/IR **5.000.000** | Inventory **5.000.000** | GR reversal **102** |

**Kiểm toán số học theo từng account:**

~~~text
Inventory net = +5.000.000 (GR) −5.000.000 (GR reversal) = 0
GR/IR net     = −5.000.000 +5.000.000 −5.000.000 +5.000.000 = 0
Input VAT net = +500.000 −500.000 = 0
Vendor AP net = −5.500.000 +5.500.000 = 0
Stock EA net  = +100 −100 = 0
~~~

**Thứ tự khuyến nghị cho ca có phụ thuộc:** kiểm supplier invoice **đã thanh toán/clearing chưa**; xử lý/đảo invoice qua **MM Invoice Verification** khi cần, sau đó mới cancel GR theo đúng material document và điều kiện tồn kho. SAP có nhiều loại invoice (credit memo, subsequent debit/credit, ERS, invoice theo từng GR) và một số kịch bản cho phép cách xử lý khác; cần dựa trên **document flow và thông báo thực tế**, không coi thứ tự trên là quy tắc tuyệt đối cho mọi ứng dụng.

**MR8M không phải FB08:** MR8M/ứng dụng Supplier Invoice cập nhật **MM invoice history và FI document** liên quan. Nếu chỉ tìm cách tạo đối ứng ở FI thì **PO history và invoice document status** vẫn có thể sai. Một supplier invoice đã paid hoặc cleared có thể cần xử lý payment/clearing trước khi được cancel.

### 6.3. GR 100 EA nhưng 30 EA đã xuất dùng

**Tình huống MM-C độc lập:** sau GR 100 EA, kho đã xuất **30 EA** cho cost center bằng movement **201**, còn **70 EA** trong cùng stock segment. Giả sử 30 EA chưa được đảo/thu hồi và hệ thống yêu cầu đủ loại tồn tại thời điểm reversal.

~~~text
GR 101             +100 EA
Goods issue 201     −30 EA
Stock còn           70 EA
Yêu cầu cancel GR −100 EA ngay → có thể bị chặn do thiếu stock phù hợp
~~~

Cách xử lý là kiểm **hàng thực tế, batch/serial/stock type, GI và trách nhiệm nghiệp vụ**, sau đó chỉ thực hiện thao tác bù trừ có căn cứ. Nếu GI 30 EA cũng được xác nhận là **nhập nhầm/xuất nhầm**, có thể đảo GI đó bằng movement reversal phù hợp (thường **202** với 201) để khôi phục **100 EA**, rồi xử lý GR 102. Nếu 30 EA đã **thực sự tiêu thụ**, không được đảo GI 201 chỉ để tạo tồn ảo; việc cancel GR có thể không phù hợp và cần quy trình điều chỉnh khác được duyệt.

**Lưu ý valuation:** S0/S2 có thể không khớp giá trị khi vật tư dùng **moving average price, material ledger, price differences, actual costing** hoặc có các giao dịch khác. Cần đọc FI documents của material movements, không tự nhân mọi reversal bằng đơn giá PO.

### 6.4. Chỉ báo cần đối chiếu trong MM

| Thành phần | Trước đảo | Sau đảo kỳ vọng |
|---|---|---|
| **PO** | Item có GR/IR history | PO vẫn tồn tại; history chứa thêm reversal/cancellation, open qty/values được đánh giá lại. |
| **Material document** | GR 101 hoặc movement nguồn, chưa có reversal | Document gốc + document reversal, đúng year/item/reference. |
| **Warehouse stock** | Quantity/stock type/batch tăng theo GR | Quantity ròng đối ứng trong đúng plant/SLoc/batch/stock type nếu điều kiện không đổi. |
| **MM invoice** | IR đã post | IR original + cancellation document, trạng thái và PO history đúng. |
| **FI** | Inventory/GRIR/AP/VAT tùy nghiệp vụ | Amount/currency ròng, tax, price difference và open items được xử lý phù hợp. |
| **QM/EWM** | GR có thể sinh inspection lot, HU/WT/GR EWM | Kiểm **QM lot/usage decision, warehouse stock và interface**; không suy từ MM reversal rằng mọi bước liên quan tự hoàn tác. |

## 7. Chứng từ đảo không phải dữ liệu bị xóa

Một sơ đồ truy nguyên hợp lệ:

~~~mermaid
flowchart LR
    A["PO hoặc FI/SD/PP document gốc"] --> B["Posted document gốc"]
    B --> C["Material/FI/Invoice document có tác động"]
    C --> D["Reversal hoặc Cancellation document"]
    D --> E["Giá trị ròng, trạng thái và document flow cập nhật"]
    E --> F["Chứng từ mới được post đúng nếu cần"]
    B -. "Giữ để audit" .-> G["Lịch sử trước và sau"]
    D -. "Reference, reason, date, user" .-> G
    F -. "Cross-reference" .-> G
~~~

Không nên dùng thao tác **delete/change trực tiếp bảng dữ liệu** để làm biến mất chứng từ gốc. Một quy trình reversal tốt có bằng chứng về **chứng từ đã sai**, **chứng từ đối ứng**, **hệ quả sau đảo** và **chứng từ đúng mới** nếu nghiệp vụ cần repost.

## 8. Kiểm thử đảo SD: billing rồi đến goods issue

### 8.1. Chuỗi Order-to-Cash

Một luồng giao bán phổ biến:

~~~mermaid
flowchart TD
    A["Sales Order"] --> B["Outbound Delivery"]
    B --> C["PGI: 601, trừ stock và ghi COGS"]
    C --> D["Billing: doanh thu, output VAT, A/R"]
    D --> E["Payment/Clearing nếu có"]
    E -. "Xử lý payment/clearing nếu cần" .-> D
    D -. "VF11: cancel billing" .-> F["Billing cancellation + FI đối ứng"]
    F --> G["VL09: reverse goods issue"]
    G --> H["Delivery GI status mở lại; stock/COGS đối ứng"]
~~~

**Kịch bản:** thành phẩm **FG-01**, outbound delivery **DL-3001** giao **10 EA**, giá bán chưa thuế **500.000 VND/EA**, output VAT giả định **10%**, **standard cost 300.000 VND/EA**. Giả sử doanh nghiệp dùng stock valued thông thường, sales invoice đã billing/transfer to accounting, chưa nhận thanh toán, không có rebate/freight, currency VND.

| Mốc | Logistics quantity | FI posting minh họa | Status/tài liệu cần nhìn |
|---|---|---|---|
| **S0 – Trước PGI** | Stock **10 EA** khả dụng theo phạm vi test | Chưa có COGS/revenue/VAT của delivery | SO và delivery chưa PGI/billing. |
| **S1a – PGI** | **601: −10 EA**, stock còn **0 EA** | Nợ **COGS 3.000.000** / Có **Inventory 3.000.000** | Material doc PGI, delivery GI completed. |
| **S1b – Billing** | Stock giữ 0 EA | Nợ **AR 5.500.000** / Có **Revenue 5.000.000**, Có **Output VAT 500.000** | Billing doc, accounting doc, delivery đã billed. |
| **S2a – VF11 cancel billing** | Stock vẫn 0 EA | Nợ **Revenue 5.000.000**, Nợ **VAT 500.000** / Có **AR 5.500.000** | Billing cancellation doc và FI đối ứng. |
| **S2b – VL09 reverse GI** | **602: +10 EA**, stock lại **10 EA** | Nợ **Inventory 3.000.000** / Có **COGS 3.000.000** | GI reversal doc; delivery GI status trở lại chưa post theo luồng chuẩn. |

Phép đối chiếu ròng theo giả định:

~~~text
Stock:   −10 EA (PGI) +10 EA (Reverse PGI)          = 0 EA ròng
COGS:    +3.000.000 −3.000.000                        = 0 VND ròng
Revenue: −5.000.000 +5.000.000                        = 0 VND ròng
VAT out: −500.000 +500.000                            = 0 VND ròng
AR:      +5.500.000 −5.500.000                        = 0 VND ròng
~~~

**Thứ tự có ý nghĩa:** trong quy trình **LE-SHP** chuẩn, nếu delivery đã được **billing toàn bộ hoặc một phần**, **goods issue reversal** chỉ thực hiện được **sau khi billing liên quan đã được hủy**. Đảo GI trước khi cancel billing có thể bị SAP chặn. Đồng thời, chức năng GI reversal theo delivery thông thường **đảo cho toàn bộ delivery**, không phải tùy chọn giảm **2 trong 10 EA** bằng một lần VL09.

**Không dùng return delivery để thay thao tác đảo GI post nhầm:** Nếu hàng **đã thật sự rời kho/giao cho khách** rồi mới trả lại, phải dùng **sales returns flow** và đánh giá refund/credit memo/kiểm hàng trả. Khi PGI bị post **nhầm trước khi hàng rời kho**, reverse GI có thể phù hợp hơn; nhưng phải kiểm kho EWM, trạng thái vận chuyển, POD và hóa đơn điện tử trước.

### 8.2. “Cancel billing” không tự khôi phục tồn kho

Trong ví dụ trên, ngay sau **S2a**:

~~~text
Revenue ròng = 0 VND
VAT ròng     = 0 VND
AR ròng      = 0 VND
Nhưng stock vẫn thiếu 10 EA so S0
Và COGS vẫn đang ghi 3.000.000 VND
~~~

Đây là trường hợp điển hình chứng minh **FI/net sales đã đúng nhưng tác động logistics chưa hoàn tất**. Biên bản kiểm thử phải ghi **PARTIAL BUSINESS REVERSAL** sau S2a và chỉ đánh dấu đầy đủ sau khi điều kiện GI reversal được xử lý và stock/COGS khớp.

### 8.3. Kiểm chứng document flow và trạng thái

| Đối tượng | Sau VF11 | Sau VL09 |
|---|---|---|
| **Sales order** | Vẫn tồn tại, có chuỗi documents liên quan | Vẫn tồn tại, không tự xóa; open requirements/status tùy nghiệp vụ. |
| **Outbound delivery** | Vẫn có reference billing gốc và cancellation | GI status cập nhật theo reversal; có thể xử lý lại sau đó. |
| **Billing** | Billing gốc + cancellation document, reference và FI đối ứng | Giữ dấu vết đã cancel, không xóa. |
| **Material document** | PGI vẫn tồn tại, chưa có cancellation GI | PGI material document và reversal material document. |
| **Stock và COGS** | Chưa đổi so với S1a | Cần đối ứng theo lượng/giá trị thực tế. |
| **Payment/credit management** | Nếu đã clearing cần giải quyết phụ thuộc | Kiểm lại open item, credit exposure theo cấu hình. |
| **EWM/WMS** | Hàng có thể đã pick/ship; trạng thái warehouse vẫn cần xử lý | Reverse phải được thực hiện ở **đúng hệ thống sở hữu** và đồng bộ ERP. |

**Giới hạn EWM:** với kho phân tán, thao tác VL09 trên ERP có thể không áp dụng hoặc bị chặn theo tích hợp. Cần xem chức năng reverse GI tại **EWM**, delivery integration và message/queue thay vì tạo reversal ở hai nơi. Một số luồng có logistics/sales billing đặc thù như valued stock in transit, proof of delivery, intercompany invoice nên phép đối chiếu cần mở rộng theo document flow thực tế.

## 9. Kiểm thử đảo PP: production confirmation và goods movements liên quan

### 9.1. Một confirmation có thể gây nhiều tác động

Khi người dùng **CO11N/CO15** hoặc ứng dụng tương đương xác nhận sản xuất:

- Ghi **yield, scrap, activity quantities, actual time** theo operation/order.
- Nếu component có **backflush indicator**, có thể tạo **goods issue cho component** (thường movement **261**).
- Nếu operation control key/production scheduling profile bật **automatic goods receipt**, có thể tạo **goods receipt thành phẩm** (thường **101**).
- Có thể cập nhật **confirmation status**, actual costs, reservation/dependent requirements và dữ liệu năng lực.
- Với **EWM** hoặc công nghệ sản xuất đặc thù, goods movement có thể đi qua delivery, queue hoặc cơ chế deferred posting.

Vì vậy **CO13 – Cancel Production Order Confirmation** không chỉ là “đổi CNF thành PCNF”; phải kiểm **toàn bộ confirmations, activity postings và goods movements thực sự đã được tạo hoặc bị lỗi**.

### 9.2. Tình huống kiểm thử PP độc lập

**Production order PP-4001** có kế hoạch làm **10 EA** thành phẩm **FG-PP**, cần **2 EA** linh kiện **RM-PP** cho mỗi thành phẩm. Không có scrap. Trước xác nhận, trong phạm vi kiểm thử có **20 EA** linh kiện và **0 EA** thành phẩm; hệ thống dùng backflush cho linh kiện, bật auto GR cho thành phẩm, các bước post thành công.

~~~text
S0:
  RM-PP = 20 EA
  FG-PP =  0 EA
  Order confirmation = chưa xác nhận

S1 – confirmation yield 10 EA:
  Backflush GI 261: RM-PP −20 EA →  0 EA
  Auto GR 101:      FG-PP +10 EA → 10 EA
  Confirmation record chứa yield 10 EA và actual activity

S2 – Cancel đúng confirmation qua CO13, kiểm kết quả thực tế:
  GI component được đảo phù hợp (thường 262): RM-PP +20 EA
  GR thành phẩm được đảo phù hợp (thường 102): FG-PP −10 EA
  Confirmation bị cancel; actual activities/costs được đối ứng theo quy trình
~~~

**Kết quả kỳ vọng khi các nghiệp vụ đảo thực sự post hoàn tất:** RM-PP trở lại **20 EA**, FG-PP trở lại **0 EA** và confirmation gốc có dấu vết cancellation. **Không giả định mọi môi trường sẽ tự sinh đồng thời 262 và 102 ngay khi CO13 báo thành công**: kiểm backflush/auto GR configuration, queue, goods movement overview và lỗi trong post-processing. Có hệ thống chỉ đảo một số movement, hoặc movement đang chờ; khi đó kết quả phải được đánh giá **theo chứng từ post thực tế**.

### 9.3. CO13 thành công nhưng stock chưa quay về?

Kiểm theo thứ tự:

1. Mở **CO14/Display Confirmation** để xem record đã cancel và **Goods Movements Overview**.
2. Kiểm material documents của **261/101 gốc** và **262/102 tương ứng**, cùng plant/SLoc, batch và số lượng.
3. Tìm **postprocessing records** trong **COGI**, **CO1P**, **COFC** hoặc app xử lý lỗi tương ứng nếu goods movements/actual cost vẫn pending.
4. Kiểm phát sinh ngoài confirmation: **GR nhập tay, GI xuất tay, EWM-managed stock**, serial/batch/QM hoặc order đã settlement.
5. Chỉ khi đủ chứng từ đối ứng, xác nhận **stock/CO actual/confirmation status** đúng và log không còn lỗi trọng yếu.

**Lưu ý giới hạn:** trigger points có thể tạo hành động khác (như operation rework), và **hủy confirmation không mặc nhiên hoàn tác các trigger point effects**. SAP mô tả điều này rõ trong chức năng CO13. Với PP-PI, process message hoặc EWM delivery liên quan có thể yêu cầu hủy bằng quy trình khác.

### 9.4. Phân biệt cancel confirmation với đảo material document riêng

Nếu một **material document 261** đã được post **thủ công**, độc lập với confirmation, thì cancel confirmation **không phải** phương pháp mặc định để đảo GI thủ công. Ngược lại, nếu movement 261 là **backflush tự động từ confirmation**, chỉ đảo 261 bằng MIGO có thể để lại confirmation/activity sai hoặc làm cơ chế CO13 tạo reversal trùng. Kiểm **origin of goods movement** và **reference confirmation/order** trước khi chọn chức năng đảo.

## 10. Tác động tích hợp tới EWM, QM, FI/CO và chứng từ ngoài SAP

| Tích hợp | Tác động phát sinh khi giao dịch gốc | Sau đảo phải đối chiếu |
|---|---|---|
| **MM–FI** | GR có material document và accounting; IR tạo AP/tax/GR-IR | Cả **stock + PO history + MM invoice + FI** tương ứng đã đối ứng đúng. |
| **SD–FI** | PGI cập nhật inventory/COGS; billing cập nhật AR/revenue/VAT | VF11 và VL09 theo dependency; không chỉ reverse journal FI. |
| **PP–MM/CO** | Confirmation ghi activities và có thể tự sinh 261/101 | Confirmation status, goods movements, CO actual, WIP/settlement nếu có. |
| **QM** | GR có inspection lot, quality inspection stock hoặc usage decision/stock posting | Kiểm lot/status/UD và stock type; đảo GR không luôn hoàn tác UD hoặc decision đã thực hiện. |
| **EWM/3PL** | Warehouse tasks/HU, stock và GI/GR confirmations sang ERP | Reverse tại hệ chủ, interface message/queue, material doc ERP, không replay trùng. |
| **Tax/eDocument** | Billing hoặc supplier invoice có thuế, chứng từ điện tử | Chứng từ hủy/điều chỉnh hợp pháp, trạng thái eDocument, tax postings và reference. |
| **FI-AR/AP và ngân hàng** | Invoice đã thanh toán/clearing hoặc bank statement đã xử lý | Reset/đảo clearing đúng nghiệp vụ, bank/payment documents và open items. |
| **Group Reporting** | ACDOCA/ACDOCU đã release số trước khi reversal | Nếu kỳ/release đã chốt, kiểm lại data monitor/release hoặc adjustments theo governance. |

**Trường hợp đặc biệt quan trọng:** EWM báo GI reversal thành công nhưng ERP chưa có **reversal material document** vì queue lỗi. Không coi quy trình hoàn tất chỉ từ warehouse status; phải đối chiếu **event ID, queue/application log, ERP GI reversal, stock và FI**. Ngược lại, tạo reversal bằng tay trên ERP rồi replay message cũ có nguy cơ ghi đôi.

## 11. Quy trình kiểm thử end-to-end có thể tái hiện

### 11.1. Preflight – lập dữ liệu và điều kiện

1. Ghi **SAP release/edition**, client, company code, plant, storage location/warehouse, valuation area, currency, fiscal year/period và người chạy test.
2. Chọn **một giao dịch gốc cụ thể**; lưu source document/item, loại movement, price/tax/cost object, tham chiếu downstream.
3. Chụp **S0** của đúng material/batch/stock type/quantity và FI account/clearing, order/invoice status. Nếu stock hoặc account đã có số đầu kỳ, lưu **opening balance thực**, không giả sử bằng 0.
4. Nêu rõ mục tiêu nghiệp vụ: đảo **toàn bộ hay một phần**, post nhầm hay hàng thực tế trả, đảo cùng kỳ hay kỳ sau, có cần repost chứng từ đúng không.
5. Rà **dependency graph** và các bước cần xử lý trước: payment/clearing, billing, invoice, goods issue/receipt, confirmations, EWM/WM, QM, settlement.
6. Kiểm quyền thực thi, **reversal reason**, open posting period và giới hạn về tax/eDocument/serial/batch.

### 11.2. Thực thi và kiểm kết quả theo ba checkpoint

| Checkpoint | Hành động | Bằng chứng PASS |
|---|---|---|
| **S0** | Lấy nguồn trước khi post. | Ảnh chụp, export/report có timestamp, số dư/tồn/status, khóa chứng từ. |
| **S1** | Tạo giao dịch gốc đúng kịch bản. | Source document và FI/material/billing/confirmation liên quan **đã post thực sự**, số lượng/giá trị đúng. |
| **Prereversal** | Kiểm downstream, khóa kỳ, status và nguyên nhân đảo. | Chọn đúng chức năng và thứ tự; không còn phụ thuộc chưa giải quyết ngoài dự kiến. |
| **S2** | Đảo qua **đúng ứng dụng nguồn**; đọc message và lấy số reversal. | Reversal/cancellation document có reference, reason/date, status. |
| **Reconciliation** | So S0/S1/S2 ở mức item, currency, plant/SLoc/batch, cost object và posting period. | Quantity/value ròng theo expected; FI/CO và nguồn liên quan không còn sai lệch. |
| **S3 (nếu cần)** | Tạo lại giao dịch đúng bằng chức năng nghiệp vụ cho phép. | Chứng từ mới đúng số; gốc và reversal vẫn truy được. |

Nếu thao tác đảo bị SAP từ chối đúng thiết kế, **không chuyển qua một giao dịch khác để ép tạo thành công**. Ghi **negative test PASS**, lưu message ID/text và chứng từ downstream gây chặn. Thử lại chỉ sau khi thay đổi có kiểm soát đúng theo quy trình.

### 11.3. Giao dịch SAP GUI và công cụ hiển thị thường gặp

| Phân hệ | Giao dịch/app minh họa | Mục đích kiểm |
|---|---|---|
| **FI** | **FB03**, **FB08**, **FBRA**, **F.80**, Display Line Items hoặc Manage Journal Entries | FI original/reversal, clearing, open items, reason/date và account balances. |
| **MM/IM** | **MIGO**, **MB51**, **MMBE**, **ME23N**, Material Documents Overview | Material doc/item, movement và reversal, PO history, stock theo plant/SLoc/batch. |
| **MM Invoice Verification** | **MIRO**, **MIR4**, **MR8M** hoặc Supplier Invoices apps | Invoice gốc, cancellation, AP, input VAT và GR/IR. |
| **SD** | **VA03**, **VL03N**, **VL09**, **VF03**, **VF11** hoặc Fiori equivalent | Sales order, delivery, GI, billing/cancellation và document flow. |
| **PP** | **CO03**, **CO14**, **CO13**, **COGI**, **CO1P**, **COFC** khi có | Confirmation, cancellation, GI/GR backflush, lỗi xử lý và chi phí. |
| **EWM** | **/SCWM/PRDO**, **/SCWM/PRDI**, **/SCWM/MON** và apps tương ứng | Warehouse delivery, goods movement, warehouse tasks/HU, reversal status. |
| **Integration** | **SMQ1/SMQ2**, **SLG1**, IDoc/API monitor tùy kiến trúc | Reversal event/queue, lỗi nghiệp vụ và thông điệp chưa đồng bộ. |
| **FI/CO follow-up** | Accounting document display, cost object/report phù hợp, settlement/closing monitor | Giá trị, cost element, period, forex/tax/settlement ảnh hưởng. |

Không nhất thiết mọi hệ thống đều cho chạy đầy đủ giao dịch SAP GUI ở S/4HANA Cloud Public Edition. **Dùng app tương đương được hỗ trợ** và kiểm chính xác điều kiện business process.

## 12. Bộ kiểm thử UAT: reversal và tác động trước/sau

Các tình huống dưới đây là **ca độc lập**. Trong mỗi ca, chuẩn bị giao dịch **riêng hoặc snapshot đã khôi phục**, xác định các khoản/chiều có thể thay đổi. Một số ca negative **kỳ vọng bị hệ thống chặn**; đó vẫn là PASS nếu chặn đúng lý do.

| ID | Điều kiện/kích hoạt | Kết quả cần kiểm ở S1/S2 |
|---|---|---|
| **U01 – FI direct reversal** | Ghi FI 1.200.000 VND chưa cleared, dùng FB08. | Gốc + reversal cùng reference; G/L ròng 0; trạng thái reversed. |
| **U02 – FI already cleared** | Invoice FI đã cleared, thử reversal trực tiếp. | SAP chặn hoặc yêu cầu reset clearing; có thông báo và bằng chứng cleared. |
| **U03 – FBRA reset only** | Reset clearing, không chọn reverse clearing document nếu tình huống cho phép. | Open item status cập nhật; không đánh dấu invoice gốc đã đảo. |
| **U04 – FBRA reset and reverse** | Clearing document đủ điều kiện được reset và đảo. | Clearing references, payment/clearing FI và status tương ứng đúng; tránh duplicate. |
| **U05 – FI cross-period** | Gốc ở kỳ 11 đóng, đảo trong kỳ 12 mở. | Reversal post đúng kỳ được phép; hai kỳ riêng vẫn có tác động như expected. |
| **U06 – FI negative posting** | Company code/reversal reason đã cấu hình negative posting. | Net G/L đúng, negative indicator/turnover khác normal reversal hợp lệ. |
| **U07 – MM GR full reversal** | MIGO GR 101 100 EA, cancel tham chiếu document. | Material reversal 102 đúng 100 EA; PO history, stock, FI đối ứng. |
| **U08 – MM GR after consumption** | GR 100 EA nhưng 30 EA đã xuất dùng. | Direct reversal có thể bị chặn; xác định nguồn hàng đã dùng và xử lý chính sách. |
| **U09 – MM Invoice cancellation** | MIRO invoice 5.500.000, chưa paid, cancel bằng MR8M. | MM invoice cancellation + FI/AP/input VAT/GR-IR, PO history đúng; GR chưa tự hủy. |
| **U10 – GR + Invoice full chain** | Có GR và supplier invoice như mục 6.2. | Cancel IR và GR phù hợp; từng account và quantity ròng 0 theo giả định. |
| **U11 – MM return vs cancellation** | Hàng mua đã nhận nhưng thực sự trả nhà cung cấp. | Return movement và supplier credit, không đánh đồng với cancel nhầm GR. |
| **U12 – SD VF11** | Delivery PGI và billing đầy đủ, cancel billing. | Billing cancellation + FI sales/tax/AR đối ứng; tồn và COGS vẫn do PGI. |
| **U13 – SD VL09 before VF11** | Delivery đã billed; thử reverse PGI trước khi hủy billing. | Trong luồng LE-SHP chuẩn, bị chặn; lưu message và document flow. |
| **U14 – SD full GI reversal** | Billing đã cancel; VL09 reverse GI hợp lệ. | GI reversal của toàn delivery, stock/COGS đối ứng, delivery status cập nhật. |
| **U15 – SD partial quantity** | Muốn chỉ đảo 2 EA trong delivery GI 10 EA. | Không dùng VL09 để đảo một phần tùy ý trong luồng chuẩn; chọn business flow được duyệt. |
| **U16 – SD physical return** | Khách đã nhận hàng rồi trả lại. | Returns logistics + credit memo theo quy trình; không hủy sai ngày GI gốc. |
| **U17 – PP confirmation cancellation** | CO13 cancel một confirmation có backflush/auto GR. | Xác minh confirmation cancelled, 261/101 và reverse 262/102 thực post, actual activities. |
| **U18 – PP goods movement pending** | Cancel confirmation nhưng movement bị lỗi queue/COGI. | Giao diện báo cancelled chưa đủ; đánh FAIL business reconciliation nếu reversal pending. |
| **U19 – PP independent manual GI** | GI component thực hiện bằng MIGO, không phát sinh từ confirmation. | Không coi CO13 là cách mặc định hủy material GI thủ công. |
| **U20 – Duplicate reversal** | Cố đảo lại original đã reversed. | SAP thông báo đã đảo hoặc yêu cầu thao tác đặc biệt; không phát sinh số đối ứng lặp. |
| **U21 – Wrong reference/plant/batch** | Đảo nhầm fiscal year/item/batch hoặc material document khác. | Bị từ chối hoặc bị phát hiện ở preflight; không làm đổi stock ngoài phạm vi. |
| **U22 – EWM asynchronous reversal** | Kho đảo GI, ERP chưa nhận confirmation. | Kho có event/log, ERP chưa có material reversal; sau xử lý queue, delta ròng về expected. |
| **U23 – EWM duplicate message** | Gửi lại confirmation reversal đã được ERP xử lý. | Không sinh vật tư/FI duplicate; xác minh ID và idempotency theo interface. |
| **U24 – VAT/reversal eDocument** | Hóa đơn có tax/eDocument đã gửi; cancel theo luật/quy trình. | Tax account và eDocument state/reference đúng; kiểm yêu cầu pháp lý. |
| **U25 – Foreign-currency reversal** | FI document bằng USD, local currency VND, có tỷ giá/valuation liên quan. | Kiểm cả USD/VND, FX adjustments, posting period; không chỉ so gross USD. |
| **U26 – Stock split/batch/serial** | GI/GR gồm nhiều batch hoặc serial number. | Mỗi batch/serial/stock type có reference và quantity phù hợp; tổng đúng chưa đủ. |
| **U27 – QM inspection linked GR** | GR tạo inspection lot, đã UD/stock posting. | Kiểm lot/stock type/UD, dependency và cách hủy theo quy trình, không giả định tự hoàn tác. |
| **U28 – Duplicate correction** | Reversal S2 thành công rồi repost S3 số đúng. | S3 có số nghiệp vụ hợp lệ, gốc/reversal giữ audit trail, không nhân đôi FI/stock. |
| **U29 – CO actual/settlement** | Confirmation hoặc goods movement đã ảnh hưởng cost/settlement. | Kiểm CO actual, settlement status và posting periods; reversal không tự xóa mọi kỳ trước. |
| **U30 – Integration readiness** | Toàn bộ dependent documents đã xử lý, không còn queue lỗi. | Document flow, stock, FI/CO và trạng thái đều khớp; issue được phép đóng. |

### 12.1. Các phép kiểm bất biến (*invariants*)

Chọn invariants theo đúng phạm vi giao dịch, không máy móc yêu cầu tất cả với mọi ca:

| Nhóm | Bất biến cần chứng minh |
|---|---|
| **Document count/audit** | Có **một original và reversal/cancellation đúng reference**; không mất lịch sử hoặc tăng số đảo không được phép. |
| **Quantity** | Net quantity về expected theo material + plant + SLoc + batch + stock type; ghi rõ các transaction xen giữa. |
| **Inventory valuation** | Net inventory movements/price differences đúng; không suy từ EA nếu valuation biến động. |
| **FI debit/credit** | Từng accounting document cân; các account/currency đúng; reversal reason/date hợp lệ. |
| **AR/AP open items** | Không còn payable/receivable sai; nếu đã cleared thì xử lý lại clearing theo thiết kế. |
| **Tax/currency** | Tax base/code, input/output VAT, local currency và FX postings đúng nếu có. |
| **Business status** | PO history, delivery GI, billing cancellation, confirmation order status thể hiện đúng nghiệp vụ sau đảo. |
| **Integration** | Hệ nguồn/đích cùng trạng thái sau confirmation, không còn message chưa xử lý gây rủi ro double posting. |
| **Idempotency/negative** | Gửi hoặc đảo lại không ghi thêm một giao dịch ngoài mong đợi; thông báo chặn đúng. |

### 12.2. Mẫu bằng chứng UAT

~~~text
Test Case ID / Business Process:
SAP edition/release / System / Client / Company Code / Plant / SLoc:
Business Owner / Tester / Timestamp / Posting Period:
Original Source Document + Fiscal Year + Item:
Predecessor / Successor / Document Flow Reference:
Material / Batch / Serial / UoM / Currency / Valuation:
Before Snapshot S0 (stock/PO-SO status/FI/CO):
Original Posted S1 (material doc, invoice, confirmation, FI doc):
Reversal Reason / Date / App or Transaction / Authorization:
Downstream Dependency Checked (billing/payment/IR/EWM/QM):
Reversal Document S2 + Fiscal Year + Reference:
Reversal Quantity / Amount / Movement Type / Posting Level:
S0 Expected / S1 Actual / S2 Actual / Delta:
FI GL / AR-AP / Input-Output Tax / CO Cost Objects:
Invoice / Billing / PO History / Delivery / Order Status Before-After:
Integration Message ID / Queue / Log / Error if applicable:
Evidence Attachments: document flow, stock report, FI items, task log:
Result: PASS / FAIL / BLOCKED AS EXPECTED:
Root Cause / Retest Action / Approver / Closure Date:
~~~

**Báo cáo test cần ghi rõ cả kết quả không tạo được reversal**. Ví dụ U13 bị chặn vì billing chưa hủy là expected của negative test, không phải một lỗi hệ thống phải bỏ qua bằng cách post FI tay.

## 13. Chẩn đoán nguyên nhân khi số sau đảo không đúng

| Triệu chứng người dùng báo | Giả thuyết cần kiểm | Bằng chứng phân biệt và hướng xử lý |
|---|---|---|
| “FB08 không đảo được document” | Có cleared item; chứng từ phát sinh từ MM/SD; kỳ đóng; thiếu quyền/reversal reason | Xem original document, clearing fields, source transaction, posting period; dùng chức năng nguồn/FBRA phù hợp. |
| “FBRA báo thành công nhưng invoice còn đó” | Chỉ mới **reset clearing**, chưa reverse invoice | Kiểm FI open item và source invoice; thực hiện bước reversal thích hợp nếu business yêu cầu. |
| “FI balance ròng = 0 nhưng debit/credit turnover tăng” | **Normal reversal** tăng các transaction figures | Kiểm reversal reason và negative posting indicator; so balance thay vì chỉ gross turnover. |
| “Đảo kỳ sau nhưng báo cáo kỳ trước còn số” | Reversal post ở **fiscal period khác** | So tháng gốc, tháng đảo và lũy kế; không coi đó là lỗi nếu chính sách yêu cầu. |
| “GR 102 bị chặn dù PO có 100 EA” | Stock đã tiêu thụ/di chuyển, khác batch/SLoc/QI hoặc có dependent posting | Kiểm **stock hiện tại**, goods movements, serial/batch và PO history; không tự dựng tồn giả. |
| “MIGO báo đảo thành công nhưng PO history vẫn sai” | Đảo nhầm item/material document, hoặc PO mapping/return khác với cancellation | Từ ME23N item → material doc → reversal reference, movement type, quantity. |
| “MR8M đã cancel mà vendor balance chưa về 0” | Còn payment/clearing, invoices khác, subsequent debit/credit, FX/tax difference | So AP line items từng document và clearing references; không lấy tổng vendor làm bằng chứng duy nhất. |
| “Chỉ chạy FB08 trên FI của GR mà stock không đổi” | Đã dùng sai công cụ cho chứng từ tích hợp MM | Kiểm material document và GR/IR; đảo bằng nghiệp vụ MM được hỗ trợ. |
| “VF11 đã hủy invoice nhưng delivery vẫn GI Completed” | Billing và PGI là **hai mốc độc lập** | Kiểm VL03N/document flow, PGI material document, VL09 sau khi điều kiện cho phép. |
| “VL09 bị chặn do billing” | Billing chưa cancel toàn bộ/partial | Kiểm tất cả billing liên quan delivery/item, VF11 và FI cancellation. |
| “Cần đảo 2 EA nhưng VL09 muốn đảo cả delivery” | Chức năng delivery GI reversal chuẩn **đảo toàn delivery** | Thiết kế partial return/split/correction theo business owner; không dùng VL09 như partial picker. |
| “Kho EWM đảo GI nhưng ERP chưa đổi stock” | Queue/confirmation chưa được nhận hoặc ERP posting lỗi | Xem EWM event, SMQ1/SMQ2/SLG1 và ERP material reversal; xử lý đúng bên sở hữu. |
| “CO13 cancelled nhưng components vẫn thiếu 20 EA” | Backflush reversal chưa post, lỗi COGI/CO1P, movement thủ công hoặc EWM | CO14 goods movement overview; material documents 261/262; integration errors. |
| “CO13 cancelled nhưng một rework operation vẫn còn” | Trigger point đã thực thi không tự hoàn tác | Kiểm production order operations, trigger points và follow-up riêng. |
| “Stock tổng giống S0 nhưng một batch sai” | Stock type/SLoc/batch/serial bị đổi hoặc chuyển kho | So từng dimension, không chỉ total plant stock. |
| “Tổng VND khác dù USD đã đối ứng” | Tax/FX valuation, tỷ giá/posting date, price difference | So document currency, local currency, account details, accrual/FX postings. |
| “Giao dịch đã đảo vẫn xuất hiện trong báo cáo” | Báo cáo hiển thị **lịch sử**, chọn gross turnover hoặc chưa lọc reversal | So original + reversal, posting dates, net amount và report filter. |
| “Lặp lại reversal làm stock tăng bất thường” | Duplicate GI/GR reversal hoặc interface retry sai | Tìm reversal reference, message ID, document counts trước khi xử lý lại. |

### 13.1. Cây quyết định xử lý

~~~mermaid
flowchart TD
    A["Cần kiểm tra giao dịch bị đảo?"] --> B{"Original đã post thật và thuộc ứng dụng nào?"}
    B --> C["FI / MM / SD / PP / EWM"]
    C --> D{"Có downstream document hoặc clearing?"}
    D -->|Có| E["Xác định phụ thuộc và xử lý theo quy trình nguồn"]
    D -->|Không| F["Chọn reversal/cancellation được hỗ trợ"]
    E --> F
    F --> G{"SAP tạo reversal document?"}
    G -->|Không| H["Giữ log, phân loại negative test hoặc lỗi cần sửa"]
    G -->|Có| I["Đối chiếu original–reversal reference"]
    I --> J{"Quantity/status/stock/AR-AP/FI-CO đúng?"}
    J -->|Không| K["Tìm movement/queue/clearing/period còn thiếu"]
    K --> J
    J -->|Có| L["Đóng kiểm thử với S0–S1–S2 và audit trail"]
~~~

### 13.2. Cách kết luận lỗi sau khi reverse

Không ghi root cause là “SAP không reset” hoặc “FI không khớp” nếu chưa có phép đo. Thay vào đó ghi một kết luận tái hiện được, ví dụ:

> **Delivery DL-3001:** Billing đã được hủy bằng VF11 và Revenue/VAT/AR ròng bằng 0 ở kỳ kiểm thử, nhưng GI original 601 chưa được đảo. Stock thành phẩm còn thiếu 10 EA và COGS đang ghi 3.000.000 VND. Cần thực hiện/kiểm tra VL09 ở đúng warehouse process sau khi xác minh điều kiện; đến thời điểm này business reversal mới hoàn tất một phần.

Một kết luận như trên có **chứng từ nguồn, nghiệp vụ đã thực hiện, số lượng/giá trị còn lệch và bước cần kiểm**. Việc báo chính xác **đang vướng bước nào** quan trọng hơn một dòng status PASS/FAIL chung.

## 14. Bài thực hành 1 – Đảo chuỗi giao bán

### 14.1. Đề bài

Đây là **ca độc lập** với các ví dụ trước. Trong môi trường QA, sales order **SO-T1** có outbound delivery **DL-T1** bán **12 EA** thành phẩm **FG-T1**. Trước PGI, plant/SLoc/batch kiểm thử có tồn **18 EA**. Giá bán chưa thuế **450.000 VND/EA**, VAT giả định **10%**, giá vốn **280.000 VND/EA**. Các dữ kiện:

- Người dùng đã post **PGI toàn bộ 12 EA** qua delivery.
- Đã tạo **billing toàn bộ** và FI accounting document; khách hàng **chưa thanh toán**, không có clearing.
- Sau đó phát hiện PGI và billing đều được thực hiện nhầm vì hàng chưa rời kho. Cần đảo chuỗi, không thực hiện return từ khách.
- Không có chuyển kho, thay đổi giá hoặc giao dịch khác xen vào; kỳ hạch toán còn mở, tích hợp EWM không áp dụng trong ca này.

**Yêu cầu:**

1. Tính **stock tại S1**, **COGS**, **net revenue**, **output VAT** và **gross receivable**.
2. Nêu **thứ tự** để đảo an toàn qua SD, xác định hai chứng từ đảo dự kiến.
3. Sau khi chỉ mới **cancel billing**, tính **stock/COGS còn tác động** và giải thích vì sao chưa được đánh dấu PASS toàn bộ.
4. Sau khi **reverse PGI**, tính stock và amount ròng của inventory, COGS, revenue, VAT, AR.
5. Lập 5 cột chứng cứ cần lưu cho delivery, billing và FI để người khác tái hiện.

### 14.2. Tự đối chiếu

~~~text
S0: stock = 18 EA

S1 – PGI:
  GI quantity    = 12 EA
  Stock sau PGI  = 18 − 12 = 6 EA
  COGS           = 12 × 280.000 = 3.360.000 VND

S1 – Billing:
  Net revenue    = 12 × 450.000 = 5.400.000 VND
  Output VAT     = 5.400.000 × 10% = 540.000 VND
  Gross A/R      = 5.400.000 + 540.000 = 5.940.000 VND

S2a – VF11 cancel billing:
  Revenue ròng = 0
  VAT ròng     = 0
  A/R ròng     = 0
  Stock        = 6 EA
  COGS vẫn ghi = 3.360.000 VND

S2b – VL09 reverse GI cho delivery 12 EA:
  Stock = 6 + 12 = 18 EA
  Inventory effect ròng = 0
  COGS effect ròng      = 0
  Revenue, VAT, A/R effect ròng = 0
~~~

**Thứ tự:** xác minh billing chưa cleared, **VF11** để có billing cancellation và FI đối ứng, tiếp theo **VL09** đảo GI theo delivery. Phải thấy material document cho PGI và material reversal, delivery goods movement status sau đảo, billing gốc/cancellation cùng FI accounting documents, và stock/VND balances theo đúng kỳ.

**Một số cột evidence quan trọng:** (i) Original delivery/item và PGI material doc; (ii) original billing/FI doc; (iii) billing cancellation doc/FI reversal; (iv) GI reversal material doc và movement; (v) stock, COGS, AR, revenue và VAT S0/S1/S2 kèm posting date/reference.

**Kiểm negative bổ sung:** nếu thử VL09 **trước** VF11 trong luồng chuẩn, mong đợi bị chặn vì delivery đã billing; test negative PASS khi thông báo đúng và không tạo GI reversal. Không dùng thao tác khác để bỏ qua điều kiện này.

## 15. Bài thực hành 2 – Đảo GR sau khi hàng đã được dùng

### 15.1. Đề bài

Đây là **ca khác**, không cộng chứng từ với ca giao bán ở mục 14. Đơn vị mua **50 EA** nguyên liệu **RM-T2** theo PO, đơn giá **80.000 VND/EA** chưa thuế. Đã GR 50 EA (101), đã post supplier invoice có input VAT giả định **10% được khấu trừ**, chưa thanh toán/clearing. Sau đó **15 EA** đã được xuất cho cost center (201); hiện tại còn **35 EA** trong stock segment kiểm thử.

Kiểm tra xác nhận GR 50 EA và IR là **giao dịch nhập nhầm**. Tuy nhiên, nhân viên nghiệp vụ chưa xác minh việc xuất 15 EA có phải **xuất nhầm** hay đã thực sự tiêu thụ. Không có giao dịch khác trong ca.

**Yêu cầu:**

1. Tính **GR net, input VAT và invoice gross**.
2. Liệt kê các chứng từ gốc cần truy ra.
3. Giải thích tại sao **không nên cancel GR toàn bộ 50 EA ngay** khi stock còn 35 EA.
4. Nếu xuất 15 EA đã được xác minh là **xuất nhầm** và được phép reversal, trình bày thứ tự phụ thuộc hợp lý để đưa cả ba tác động trở về số trước (supplier invoice, 201 và 101).
5. Nếu 15 EA đã **thực sự tiêu thụ**, nêu quyết định phải đưa ra trước khi chọn cơ chế điều chỉnh.

### 15.2. Tự đối chiếu

~~~text
GR value     = 50 × 80.000 = 4.000.000 VND
Input VAT    = 4.000.000 × 10% = 400.000 VND
Invoice gross = 4.400.000 VND

Stock sau GR 101           = 50 EA
Stock sau issue 201 15 EA  = 50 − 15 = 35 EA

Nếu GI 201 15 EA cũng sai và được đảo đúng:
  Stock sau movement 202 = 35 + 15 = 50 EA
  Sau cancel GR 102      = 50 − 50 = 0 EA
~~~

**Chứng từ:** PO item và PO history, material document **101**, invoice document **MIRO** và FI, material document **201**, rồi các chứng từ đảo **MR8M**, **202** (nếu đúng nghiệp vụ) và **102**. Kiểm số stock, GR/IR, inventory, expense/cost center, AP và input VAT sau khi hoàn tất.

**Trình tự lựa chọn:** xác minh invoice không cleared để cancel qua MM Invoice Verification; đảo GI **201** chỉ nếu chính hoạt động xuất 15 EA là sai và có vật tư đủ điều kiện hoàn kho; sau khi stock được hoàn và dependency cho phép, đảo **GR 101** bằng nghiệp vụ MM. Thứ tự giữa xử lý invoice và GI cần theo các chặn/tình trạng chứng từ thực tế của hệ thống, nhưng **cả hai phải được kiểm** trước khi kết luận có thể đảo toàn bộ GR.

Nếu **15 EA đã thực sự dùng**, không được tạo movement 202 để làm xuất hiện tồn không có ngoài thực địa. Người làm Functional phải báo chênh vật lý–kế toán và yêu cầu process owner quyết định **mua hàng, điều chỉnh giá trị, stock correction hoặc xử lý giao dịch khác** theo thiết kế được duyệt. Mục tiêu kiểm thử là **khôi phục trạng thái đúng với nghiệp vụ thực**, không bắt mọi cách về con số 0.

## 16. Câu hỏi suy luận dành cho người kiểm thử

1. **Tại sao báo cáo doanh thu bằng 0 sau VF11 nhưng delivery vẫn không được nhận lại tồn?** Vì VF11 hủy billing và bút toán bán hàng; còn PGI/COGS của delivery cần reversal riêng.
2. **Tại sao FBRA reset clearing không làm xuất hiện hàng trong kho?** Vì clearing là quan hệ giữa open items FI, không phải movement nhập kho.
3. **Tại sao bản đảo có thể nằm trong tháng khác với chứng từ gốc?** Vì posting period/reversal reason, quy trình đóng kỳ và ngày cho phép post.
4. **Tại sao một confirmation bị cancel vẫn có thể để lại goods movements?** Vì xử lý tự động hoặc deferred movement có thể lỗi; có movement thủ công không thuộc confirmation; trigger points cũng không luôn hoàn tác.
5. **Tại sao không dùng tổng stock toàn plant để kiểm reversal?** Vì cần đúng plant/SLoc/stock type/batch/serial; tổng có thể khớp nhưng phân bổ kho sai.
6. **Nếu có một reversal document liên kết gốc, đã đủ điều kiện PASS chưa?** Chưa. Cần chứng minh **quantity, value, status, downstream/integration và kỳ hạch toán**.

## 17. Ghi nhớ khi làm SAP Functional

- Chọn **ứng dụng nguồn** để đảo; FI reversal không phải công cụ thay thế MM/SD/PP reversal.
- Luôn dựng **S0 – S1 – S2**, giữ original/reversal IDs và document flow; nếu repost thì ghi thêm **S3** riêng.
- **Reversal ≠ return ≠ credit memo ≠ reset clearing**; mỗi loại phục vụ nghiệp vụ và tác động chứng từ khác nhau.
- **FI:** xem clearing, open period, reversal reason và normal/negative posting.
- **MM:** kiểm PO history, material reversal, **stock thật**, invoice cancellation, FI/GRIR/AP/input tax.
- **SD:** nếu delivery đã billing, thường **cancel billing trước khi reverse PGI**; verify cả revenue/VAT/AR lẫn inventory/COGS.
- **PP:** CO13 phải được đối chiếu với confirmation, actual activities và **goods movements đã post thực sự**; xử lý lỗi COGI/CO1P/COFC khi có.
- **EWM/3PL:** xác minh **bên thực hiện reversal**, queue, sự kiện kho và ERP material document để tránh duplicate.
- Mục tiêu cuối cùng là **trạng thái nghiệp vụ chính xác, giá trị ròng có thể giải thích và lịch sử được bảo toàn**, không phải xóa dấu vết của sai sót.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức để kiểm tra khái niệm và các giới hạn của nghiệp vụ. Cần áp dụng theo **release, localization và customizing** thực tế:

1. [SAP Learning – Posting Cancellations, Return Deliveries, and Returns](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/posting-cancellations-return-deliveries-and-returns): đảo material document theo reference, phân biệt cancellation với return và các lưu ý valuation.
2. [SAP Help – Document Reversal (FI-GL)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/a580d1538cdf4608e10000000a174cb4.html): điều kiện reversal, reset cleared items, chức năng thuộc phân hệ nguồn và kỳ hạch toán.
3. [SAP Learning – Configuring Document Reversal](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-document-reversal): reversal reason, normal reversal và negative postings.
4. [SAP Help – FB08 and FBRA Differences](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361880465.html): phân biệt FI reversal, reset clearing và reset-and-reverse.
5. [SAP Help – Goods Issue Reversal (LE-SHP)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/021cbf53d25ab64ce10000000a174cb4.html): chứng từ GI reversal, điều kiện billing đã hủy, trạng thái delivery và giới hạn partial.
6. [SAP Help – Reverse Goods Issue](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/051cbf53d25ab64ce10000000a174cb4.html): chọn delivery và ghi log khi đảo GI.
7. [SAP Learning – Billing Transactions including VF11](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/getting-more-information-on-output-management-technical-information-and-basics-of-accounting-principles_bda9da6a-25a6-41b5-9371-0e2e1058a28e): giao dịch hủy SD billing.
8. [SAP Help – Negative Posting in Canceling Billing Documents](https://help.sap.com/docs/SAP_ERP/293e92f54872474fbed03a40a3262ccb/a97f839504ba4d6c83894e6ccf15b4c8.html): reversal reason và negative posting với VF11 theo cấu hình.
9. [SAP Help – Processing Incoming Invoices](https://help.sap.com/docs/SAP_ERP/930f133a36a843318dc3347afe00a9d6/f485deec7cb64acc988b685a7525e90e.html): MIRO/MIR4 và MR8M cho Logistics Invoice Verification.
10. [SAP Help – Goods Movements for Confirmation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/34de0103497c4b80a7c7fbf6952ff971/1604b753128eb44ce10000000a174cb4.html): backflush, automatic GR và ảnh hưởng từ production confirmation.
11. [SAP Help – Cancel Production Order Confirmation (CO13)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2bba750d1e124e1ea2a039bb1cd9b6c5/80bb73aebd4c472db9d0b5371d7effe4.html): chức năng hủy confirmation, từng confirmation và giới hạn trigger point.
12. [SAP KBA – Missing goods movements after canceling confirmations (3379004)](https://userapps.support.sap.com/sap/support/knowledge/en/3379004): kiểm CO14, COGI/CO1P/COFC khi không thấy goods movements đảo.
13. [SAP Help – Goods Issue Reversal in EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/dc252be566274d87b0d9c75f3171a794.html): điểm đảo GI theo luồng EWM.
14. [SAP Help – Displaying Goods Issue Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/f91bbf53d25ab64ce10000000a174cb4.html): từ delivery document flow truy material document và FI accounting documents.

> **Lưu ý kiểm thử:** Số chứng từ, tài khoản, movement, đơn vị tiền, thuế suất và số lượng trong bài chỉ để học. Trước khi đảo trong môi trường thực, phải xác định tác động đối với hàng vật lý, chứng từ pháp lý, kỳ tài chính và các hệ thống liên kết; chỉ thao tác theo quyền và quy trình của doanh nghiệp.
