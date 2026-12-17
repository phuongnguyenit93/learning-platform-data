# So sánh giao dịch lỗi với trường hợp đúng có điều kiện tương đương

## 1. Mục tiêu và tư duy chẩn đoán

Một giao dịch bị lỗi trong SAP có thể **không lưu được**, lưu được nhưng **không tạo chứng từ tiếp theo**, tạo chứng từ nhưng **sai tài khoản/số lượng/số tiền**, hoặc ghi sổ đúng mà **báo cáo lại sai**. Cách điều tra nhanh và đáng tin cậy là đặt nó cạnh **một giao dịch đúng có điều kiện tương đương**, rồi tìm khác biệt có thể giải thích kết quả.

Đối với **SAP_FUNCTIONAL**, phương pháp này giúp kiểm chứng các quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời đối chiếu **dữ liệu chủ → điều kiện nghiệp vụ → chứng từ nguồn → chứng từ tiếp theo → bút toán FI/CO** để xác định sai lệch thực sự. Người làm nghiệp vụ cần trả lời:

1. **Đúng/sai theo tiêu chuẩn nào?** Dựa vào yêu cầu nghiệp vụ, cấu hình và kết quả mong đợi đã được phê duyệt; không chỉ dựa vào cảm giác khác với giao dịch trước.
2. **Hai giao dịch có thực sự tương đương?** Cùng loại nghiệp vụ, phạm vi tổ chức, thời gian, tình trạng nguồn và các điều kiện quyết định kết quả.
3. **Khác nhau ở đâu?** Tại dữ liệu chủ, điều kiện xác định, trạng thái chứng từ, quyền, cấu hình, thời điểm hay bước thực thi?
4. **Sự khác biệt đó có quan hệ nhân quả?** Kiểm chứng bằng bằng chứng và một phép thử thay đổi có kiểm soát, tránh kết luận từ tương quan.
5. **Cần sửa gì và sửa ở tầng nào?** Dữ liệu nhập, master data, điều kiện cấu hình, chương trình mở rộng hay chứng từ đã hạch toán; không “sửa cho khớp” báo cáo.

**Kết quả học tập:** người học có thể lập ma trận so sánh chuẩn hóa, chọn giao dịch đối chứng thích hợp, truy document flow, thiết kế phép thử chỉ thay đổi một điều kiện, đánh giá nguyên nhân và xây dựng biên bản UAT/defect có bằng chứng tái lập.

> **Phạm vi:** bài tập mang tính phương pháp, sử dụng ví dụ giả lập từ FI, CO, MM, SD, PP và logistics. Mã giao dịch, tên màn hình và đường đi hệ thống phụ thuộc SAP ECC/S/4HANA, Fiori/SAP GUI, thiết kế tổ chức, version và cấu hình. Không có SPECIAL_NOTE hay dữ liệu thực hành cụ thể khác được giao.

## 2. Thế nào là “điều kiện tương đương”?

### 2.1. Đối chứng phù hợp và đối chứng không hợp lệ

**Giao dịch đối chứng (control transaction)** là một trường hợp đã xử lý đúng, có cùng **ý nghĩa nghiệp vụ** và có đủ điều kiện nền giống giao dịch lỗi để việc so sánh có ích. Mã chứng từ, người nhập hoặc số thứ tự có thể khác; nhưng những trường ảnh hưởng trực tiếp đến logic SAP không được bỏ qua.

Có hai cách so sánh:

- **Matched pair theo nghiệp vụ:** hai giao dịch cùng cấu hình và các yếu tố chi phối; đối chiếu đầu ra với cùng một tiêu chuẩn. Nếu có nhiều khác biệt, chưa thể quy kết nguyên nhân.
- **Phép thử thay một biến (controlled variation):** cố ý giữ tất cả điều kiện nền như nhau, chỉ thay **một trường nghi vấn** (ví dụ cost center đang khóa so với cost center hợp lệ), nhằm kiểm chứng liệu trường đó quyết định lỗi. Hai trường hợp không giống hệt nhau ở biến thử, nhưng **tương đương về các yếu tố còn lại**.

Cần phân biệt **điều kiện bắt buộc giống nhau** với **biến được phép khác có chủ đích**. Không thể tuyên bố “hai hóa đơn giống hệt” khi khác company code, tax code, posting date hoặc nguồn GR/IR, bởi các yếu tố này có thể làm thay đổi bút toán hợp lệ.

### 2.2. Ma trận điều kiện so sánh

| Nhóm điều kiện | Cần đối chiếu | Khi nào sự khác biệt làm đối chứng không còn hợp lệ? |
| --- | --- | --- |
| **Hệ thống và trạng thái cấu hình** | SAP client, môi trường, release, customizing/transport đang hiệu lực | So test với production có cấu hình hoặc enhancement khác mà không ghi nhận |
| **Phạm vi tổ chức** | Company code, controlling area, plant, purchasing/sales organization, storage location, valuation area | Khác company/plant dẫn tới account determination, thuế hoặc chính sách tồn khác |
| **Quy trình** | Document type, item category, account assignment category, movement type, billing type, transaction/app | Một giao dịch PO nhập kho so với PO expense, hoặc GI 201 so với 261 |
| **Dữ liệu chủ** | Material/BP/supplier/customer, valuation class, UoM, tax classification, cost center/order/WBS | Dữ liệu chủ khác có thể tạo luồng xử lý khác dù số tiền giống |
| **Tiền tệ và thuế** | Document/local currency, tax code, rate type, exchange-rate date, rounding | Ngày hoặc tax code khác làm amount FI khác hợp lệ |
| **Số lượng/giá/đơn vị** | Quantity, UoM, conversion factor, PO price, pricing conditions, tolerances | Cùng 10 “đơn vị” nhưng một bên BOX, bên kia EA |
| **Thời gian** | Document/posting/translation date, fiscal period, ngày hiệu lực master và condition records | So hai ngày khác kỳ, khác tỷ giá hoặc khác hiệu lực |
| **Trạng thái chứng từ nguồn** | PO released, GR đủ/chưa đủ, invoice đã post, delivery picked/PGI, order firmed | Đối chứng đã đủ bước, giao dịch lỗi chưa đủ nguồn |
| **Quyền và người thực hiện** | Authorization, role, workflow approver, user exits/BAdIs theo user/group | Lỗi chỉ xảy ra với một user; cần kiểm tra quyền hoặc logic mở rộng |
| **Cách chạy** | App/transaction, input variant, batch job, run mode, selection criteria | Giao dịch manual khác background batch hoặc variant |
| **Bút toán/báo cáo** | Ledger, G/L, cost object, currency type, account mapping, report filters | Báo cáo cùng tên nhưng lọc kỳ/version hoặc loại currency khác |

**Nguyên tắc quan trọng:** nếu khác **hơn một yếu tố có thể tạo kết quả**, chỉ ghi nhận là “giao dịch tham khảo”, chưa dùng làm bằng chứng kết luận nguyên nhân. Cần tìm đối chứng gần hơn, hoặc thiết kế nhiều phép thử phân biệt từng yếu tố.

### 2.3. Những điều kiện thường bị bỏ sót

- **Ngày hiệu lực của master/condition**: cost center, giá mua, định mức, nguồn cung hoặc pricing record có thể hợp lệ ở ngày A nhưng không ở ngày B.
- **Trạng thái xử lý**: một PO chỉ được tạo chưa có nghĩa đã released; một outbound delivery chưa PGI thì chưa có goods issue.
- **Đơn vị tính**: số lượng trên PO, GR, invoice, production confirmation có thể dùng đơn vị khác nhau.
- **Các khoản điều chỉnh**: reversal, subsequent debit/credit, revaluation, settlement, actual costing làm giá trị ròng thay đổi.
- **Partner và account assignment**: cùng material nhưng khác valuation class, tax classification, cost center, order hoặc WBS có thể dẫn tới FI/CO khác.
- **Hàng/đơn đã bị xử lý trước đó**: item partial GR, partial invoice, return hay blocked stock ảnh hưởng lượng còn có thể thực hiện.
- **Tự động hóa và phiên bản**: một giao dịch chạy batch với customizing mới, giao dịch còn lại được post trước transport.

## 3. Phân loại “lỗi” trước khi chọn giao dịch đối chứng

| Loại sai lệch | Biểu hiện | Bằng chứng đầu tiên cần giữ |
| --- | --- | --- |
| **Lỗi validation khi nhập/lưu** | Hệ thống không cho Save/Post, có message | Message đầy đủ gồm class/number nếu có, trường, thời điểm, screenshot |
| **Lỗi workflow/quyền** | Không release/approve/execute được | Role, authorization check, trạng thái workflow và user |
| **Không phát sinh chứng từ sau** | Đã có PO nhưng không GR, có delivery nhưng không billing | Document flow, status và job/interface log |
| **Sai quantity/UoM** | Nhập 10, xuất 120 hoặc tồn không khớp | Dòng nguồn, đơn vị tính, conversion, movement/reversal |
| **Sai giá/thuế/FX** | Amount khác expected, rounding, tax hoặc exchange rate | Pricing/tax/rate inputs, ngày, calculation và FI lines |
| **Sai G/L/CO object** | Hạch toán được nhưng sai tài khoản hoặc cost center/order/WBS | Material/accounting document, account determination, coding block |
| **Sai kế hoạch PP/MRP** | Không có đề xuất, số lượng/ngày không đúng | MRP master, stock/requirements, planning run, firming |
| **Sai báo cáo** | Chứng từ đúng nhưng tổng/kỳ/ratio sai | Dữ liệu nguồn, grain, currency type, filter, aggregation formula |

“Không post” và “post sai” cần cách xử lý khác nhau. Khi transaction bị từ chối trước khi tạo accounting document, **không được bịa một FI document** để làm bằng chứng. Khi chứng từ đã post, phải dùng **reversal/correction** hợp lệ; thay đổi master data về sau thường không tự sửa bút toán lịch sử.

## 4. Chuỗi chứng cứ từ giao dịch nguồn đến kết quả

```mermaid
flowchart TD
    E["Yêu cầu nghiệp vụ + expected result"] --> S["Giao dịch lỗi và giao dịch đối chứng"]
    S --> M["Ma trận điều kiện: giống / khác / chưa biết"]
    M --> D{"Có điều kiện nền tương đương?"}
    D -->|Không| N["Chọn đối chứng khác hoặc tách từng giả thuyết"]
    D -->|Có| T["Truy dữ liệu chủ, config, status, document flow"]
    T --> A["So output: message, quantity, amount, FI/CO, report"]
    A --> H["Đề xuất giả thuyết nguyên nhân"]
    H --> X["Thử thay một biến trong môi trường cho phép"]
    X --> V{"Bằng chứng xác nhận?"}
    V -->|Không| N
    V -->|Có| C["Root cause, correction proposal, owner"]
    C --> R["Regression test + đối chiếu kết quả cuối"]
```

### 4.1. Bằng chứng tối thiểu của một cặp

Mỗi cặp giao dịch cần ghi hai cột **Lỗi (F)** và **Đúng (C)** cùng nguồn xác minh:

| Trường | F — giao dịch lỗi | C — đối chứng đúng | So sánh |
| --- | --- | --- | --- |
| Document type / app | Giá trị cụ thể | Giá trị cụ thể | Match hoặc không |
| Company/plant | Giá trị cụ thể | Giá trị cụ thể | Match hoặc không |
| Date/period | Giá trị cụ thể | Giá trị cụ thể | Match hoặc nêu nguyên nhân |
| Material/BP/order | Giá trị cụ thể | Giá trị cụ thể | Thuộc tính nào phải giống? |
| Quantity/UoM/price | Dữ liệu gốc + chuẩn hóa | Dữ liệu gốc + chuẩn hóa | Cùng điều kiện tính? |
| Tax/currency/rate | Mã và ngày hiệu lực | Mã và ngày hiệu lực | Cùng logic? |
| Account assignment | G/L, cost center/order/WBS | G/L, cost center/order/WBS | Biến nghi vấn hay nền? |
| State/authorization | Released/blocked/posted… | Released/blocked/posted… | Tình trạng có tương đương? |
| Actual outcome | Message, document flow, FI/CO | Message, document flow, FI/CO | Khoanh điểm khác |
| Evidence | ID chứng từ, screenshot, log | ID chứng từ, screenshot, log | Có thể tái lập? |

Mã document ID chỉ là khóa tìm chứng từ. Khi kiểm tra các dòng, nên dùng **company code, fiscal year, document number, item**, cùng các tham chiếu PO item, material document/year/item, delivery item, order hoặc batch/serial. **Không ghép dữ liệu chỉ theo material + ngày** vì nhiều chứng từ có thể cùng ngày.

### 4.2. Những điểm SAP Functional thường kiểm

- **FI/CO:** accounting document/Universal Journal, G/L, amount theo currency type, tax code, payment/clearing, cost center/order/WBS, posting period và reversal.
- **MM:** PR/PO item, account assignment, PO history, goods receipt, invoice verification, GR/IR, movement và valuation.
- **SD:** sales order, pricing, customer master/BP, delivery, pick/PGI, billing, FI-AR và trạng thái chứng từ.
- **PP/QM:** material master MRP, BOM, routing, production version, planned/production order, confirmation, goods movements, inspection lot/UD.
- **Logistics:** storage location, stock type, batch/serial, warehouse documents, inbound/outbound deliveries và các bước chưa hoàn tất.

Các transaction SAP GUI thường dùng như **ME23N**, **MIGO**, **MIRO**, **VA03**, **VL03N**, **VF03**, **MD04**, **CO03**, **FB03** hoặc ứng dụng Fiori tương đương có thể giúp xem chứng từ; tùy môi trường, các giao dịch này có thể không được cung cấp. Dùng chức năng kiểm tra được cấp quyền và **không sửa trực tiếp bảng dữ liệu SAP**.

## 5. Quy trình chẩn đoán tám bước

### Bước 1 — Xác định expected result

Chốt yêu cầu đã duyệt: **đầu vào, điều kiện đủ, kết quả phải tạo, hạn mức/dung sai, ngày hiệu lực và nguồn bút toán**. Ví dụ không thể kết luận AP invoice “sai thuế” nếu chưa xác nhận tax code, tax base và cách rounding hợp lệ.

**Đầu ra:** một câu tiêu chí có thể kiểm: “Với company C100, invoice dịch vụ VND có giá trị 12.500.000 VND, mã thuế test 10% và cost center hợp lệ, hệ thống cho post; Nợ expense 12.500.000, Nợ tax 1.250.000, Có AP 13.750.000” (toàn bộ giá trị là **giả lập**).

### Bước 2 — Ghi lại giao dịch lỗi trước khi thay đổi

Thu thập error message, ID chứng từ và trạng thái, screenshot input, account assignment, time/user, application log/job log nếu có. Với giao dịch đã post, giữ số material/accounting document, ngày và bảng đối chiếu FI/CO.

**Không thay master hoặc tùy tiện post lại nhiều lần trong production** để “xem lỗi có lặp không”; có thể tạo posting trùng và làm sai số liệu. Mọi test tạo chứng từ phải ở môi trường và phạm vi được phép.

### Bước 3 — Chọn đối chứng đúng

Ưu tiên giao dịch **cùng process variant, organization và thời kỳ hiệu lực**, đã có bằng chứng đạt yêu cầu. Một giao dịch cùng số tiền nhưng ở company code khác **không** phải đối chứng đáng tin nếu account determination, tax procedure hoặc currency khác.

Nếu không có cặp tự nhiên, tạo **dữ liệu thử có kiểm soát** trong môi trường UAT với những điều kiện cố định; chỉ sửa một biến nghi vấn, và ghi rõ đây là **so sánh giả lập**, không phải chứng từ production.

### Bước 4 — Lập bảng Delta

Ghi hai cột F/C và phân loại từng trường là:

- **MATCH:** bằng nhau hoặc tương đương đã chứng minh (ví dụ currency, amount và UoM đã chuẩn hóa).
- **DIFFERENT — CONTROLLED:** cố ý khác duy nhất một trường cần thử.
- **DIFFERENT — CONFOUNDING:** khác có thể tạo kết quả nhưng chưa được kiểm soát; chưa thể kết luận.
- **UNKNOWN:** chưa đọc được trạng thái hoặc nguồn; phải bổ sung bằng chứng.

Đây là bước quan trọng nhất. Không bỏ qua trường “ít thấy” như posting date, storage location, partner function, condition validity hoặc trạng thái order.

### Bước 5 — Xác định điểm tách đầu tiên

So luồng từ đầu tới cuối: cả hai đã **qua bước nào giống nhau**, và **lần đầu khác ở bước nào**? Ví dụ cùng lưu PO, nhưng chỉ một item tạo GR; phải kiểm status PO/stock/authorization trước khi điều tra invoice. Nếu cả hai GR và invoice giống nhau nhưng FI khác G/L, tập trung vào account determination, valuation class hoặc posting data.

### Bước 6 — Xây giả thuyết có thể kiểm chứng

Một giả thuyết tốt gồm **điều kiện → cơ chế SAP → kết quả dự đoán → bằng chứng sẽ xác nhận/bác bỏ**.

Ví dụ: “Cost center của giao dịch F bị khóa cho actual postings tại ngày posting; vì vậy bước post expense bị chặn, còn C dùng cost center hợp lệ nên post được.” Để kiểm tra cần đọc trạng thái/hiệu lực cost center, thông điệp và thử một case chỉ đổi cost center trong UAT.

Không nhầm **lỗi hiển thị** với lỗi nguồn: một báo cáo cộng cả dòng FI và dòng SD do join nhiều-nhiều sẽ có tổng sai dù mọi giao dịch gốc đều được post đúng.

### Bước 7 — Thử một biến và kiểm tra tác động dây chuyền

Trong môi trường được cấp quyền, giữ nguyên các trường nền và **chỉ đổi biến nghi vấn**. So kết quả trước/sau ở **validation → document flow → material movement → FI/CO → báo cáo**. Sau khi chạy, kiểm tra xem có chứng từ trùng, reversal chưa được tính, hay transaction dùng nguồn tỷ giá/ngày khác hay không.

Nếu thay một biến mà không đổi kết quả, giả thuyết cần điều chỉnh. Nếu thay hai hoặc nhiều biến cùng lúc, chưa thể quy nguyên nhân cho một yếu tố.

### Bước 8 — Chốt root cause và regression

Ghi rõ:

1. **Root cause** thuộc dữ liệu nhập, dữ liệu chủ, cấu hình, enhancement, authorization, thời điểm hay báo cáo.
2. **Correction** là thay đổi dữ liệu trước khi post, phê duyệt đúng, sửa mapping/config, repost/reverse hay thay công thức báo cáo.
3. **Owner/approver** chịu trách nhiệm và ảnh hưởng tới phân hệ khác.
4. **Regression test** với ca lỗi, ca đúng, ranh giới và ca ngoại lệ.
5. **Bằng chứng sau sửa** cho số lượng, giá trị, FI/CO và trạng thái cuối.

**Chỉ xác nhận Completed** khi kết quả được chứng minh, không chỉ khi thông báo lỗi biến mất.

## 6. Tình huống A — FI invoice lỗi do cost center không cho phép hạch toán

### 6.1. Đề bài giả lập

Trong company code `C100`, bộ dữ liệu UAT có hai chứng từ **supplier expense invoice nhập trực tiếp FI**, không đi qua PO/GR. Hai chứng từ có cùng supplier thử, company code, document type, posting date **20/11/2026**, document currency **VND**, G/L expense, tax code thử, số lượng và số tiền. Mã thuế **10% chỉ là giả định số học**, không đại diện quy định thuế thực tế.

Hai trường hợp chỉ khác **cost center của dòng expense**:

| Trường | C — giao dịch đúng | F — giao dịch lỗi |
| --- | --- | --- |
| Company code | `C100` | `C100` |
| Posting date / period | `20/11/2026` / kỳ thử | Như C |
| Supplier, document type | Cùng supplier và loại FI | Như C |
| Document currency | VND | VND |
| Expense trước thuế | **12.500.000 VND** | **12.500.000 VND** |
| Tax code mẫu | Thuế đầu vào 10%, được khấu trừ theo giả định | Như C |
| Expense G/L | `GL-EXP-6100` giả lập | Như C |
| **Cost center** | **`CC-OPS-01`** — được phép post actual | **`CC-OPS-02`** — bị khóa actual posting tại ngày thử |
| Kết quả | Post thành công, có accounting document | Bị từ chối tại bước validation/post theo giả định test |

Hai cost centers không giống nhau nhưng đây là **biến được chủ đích thay đổi**. Các điều kiện nền khác đã được cố định để tìm nguyên nhân.

### 6.2. Tự đối chiếu bút toán đúng

Giá trị thuế = `12.500.000 × 10% = 1.250.000 VND`; tổng phải trả = **13.750.000 VND**.

| Bên | Dòng hạch toán giả lập | Số tiền |
| --- | --- | ---: |
| **Nợ** | Expense `GL-EXP-6100`, real cost center `CC-OPS-01` | **12.500.000** |
| **Nợ** | VAT input `GL-VAT-IN`, theo giả định khấu trừ | **1.250.000** |
| **Có** | Supplier AP/reconciliation account | **13.750.000** |
| **Kiểm tra** | Tổng Nợ = Tổng Có | **13.750.000 = 13.750.000** |

Trong ca F **không có accounting document được post**, nên không được vẽ một bút toán 13.750.000 VND rồi coi đó là actual. Nếu có dữ liệu *parked* hoặc *held* thì cần phân biệt với **posted**.

### 6.3. Phép thử phân biệt nguyên nhân

1. Đọc trạng thái, ngày hiệu lực và quyền actual posting của `CC-OPS-02` tại **20/11/2026**.
2. Lưu **message ID/text** của lần simulation/post lỗi.
3. Giữ nguyên các trường và chỉ đổi `CC-OPS-02` thành `CC-OPS-01` trong giao dịch thử được phép; nếu post thành công, giả thuyết **được hỗ trợ**, nhưng cần loại các cơ chế authorization/substitution khác.
4. Thử lại với `CC-OPS-02` sau khi tình trạng khóa được xác minh trong môi trường UAT; khi phù hợp chính sách thì có thể sửa master có phê duyệt hoặc chọn đúng cost center, không tự mở khóa trong production.
5. Đối chiếu FI và CO actual line items cho ca thành công; ca thất bại chỉ có log/message, không có FI actual.

**Kết luận hợp lệ:** nếu bằng chứng xác minh trường hợp F dùng cost center khóa actual posting và chỉ điều kiện này gây từ chối, root cause là **cost object master/status tại thời điểm posting**, không phải VAT, exchange rate hay thiếu G/L. Nếu role của user hoặc validation riêng có khác, phải tiếp tục thử; không quy kết chỉ từ tên cost center.

## 7. Tình huống B — MM ba bên: PO, GR và invoice khác nhau

**Đây là một ca độc lập**, không cộng số với tình huống A.

### 7.1. Bộ dữ liệu và cặp so sánh

Hai PO items thử cho cùng supplier, company/plant, material, unit **EA**, giá **200.000 VND/EA**, cùng điều kiện tax/FX và cùng chế độ kiểm invoice. Cả hai đều đặt **50 EA** và đã GR **50 EA** đúng số lượng trước invoice. Giả định có **GR-based invoice verification** và quy tắc tolerance được xác nhận trong môi trường UAT.

| Điều kiện | C — đúng | F — nghi vấn |
| --- | --- | --- |
| PO quantity × price | 50 × 200.000 = **10.000.000 VND** | Như C |
| GR quantity | **50 EA** | **50 EA** |
| Invoice quantity | **50 EA** | **51 EA** |
| Invoice net trước thuế | **10.000.000 VND** | **10.200.000 VND** |
| Sai lệch so PO/GR | **0 EA / 0 VND** | **+1 EA / +200.000 VND** |
| Tax/currency | Cùng rule, giả định không có thuế để đơn giản hóa | Như C |

**Điểm khác có kiểm soát:** invoice item quantity. Không kết luận SAP nhất thiết **chặn hoàn toàn** ca F: tùy cấu hình tolerance và xử lý invoice verification, hệ thống có thể báo cảnh báo, block invoice để thanh toán, từ chối hoặc cho ghi. Kỳ vọng phải lấy từ **quy tắc đã phê duyệt** và dữ liệu cấu hình hệ thống.

### 7.2. Cách điều tra

- So **PO item**, material, UoM, giá PO và điều kiện có hiệu lực.
- So **PO history**, GR material document và số lượng đã nhận ròng (sau reversal/return).
- So invoice item, quantity, amount, tax, currency, trạng thái blocked và sự kiện điều chỉnh.
- Xem **GR/IR** và accounting documents tương ứng; với vật tư nhập kho, giá trị có thể qua inventory, GR/IR và price differences chứ không phải expense trực tiếp.
- Kiểm tra **tolerance keys** và tham số GR-based invoice verification theo cấu hình được duyệt, không suy tự động từ dòng tiền chênh 200.000.

**Kết quả điều tra:** nếu mọi yếu tố nền tương đương, F có invoice quantity lớn hơn GR **1 EA**, thì đó là khác biệt đầu vào đủ để giải thích **amount lệch 200.000 VND**. Nhưng **cơ chế block/post** còn cần xác nhận qua tolerance và thực tế xử lý. Không sửa PO tăng 1 EA hoặc tạo GR giả chỉ để làm invoice đi qua khi không có hàng thực nhận.

## 8. Tình huống C — SD: đối chứng tưởng giống nhưng thực ra không tương đương

Một sales order của khách A được release, khách B bị **credit block**. Cả hai có cùng material, sales area, quantity, đơn giá và currency. Người kiểm thử vội kết luận “SAP xử lý không nhất quán”.

Tuy nhiên, **A và B là hai business partners khác nhau**, nên còn phải đối chiếu:

- Credit segment, credit limit và **credit exposure** tại thời điểm kiểm tra.
- Credit check rule, risk class, payment terms, hạn thanh toán, overdue items.
- Customer/BP block, partner functions, pricing/tax classification nếu ảnh hưởng quy trình.
- Document type, sales area, item category, credit management settings.
- Ngày/time chạy kiểm tra; exposure và tài liệu có thể đã đổi.
- Workflow phê duyệt/override và lịch sử kiểm tra tín dụng.

Nếu A có exposure thấp, B đã vượt hạn mức, **hai giao dịch không tương đương ở điều kiện quyết định kết quả**; block của B có thể là **đúng yêu cầu**. Phương án kiểm tra đáng tin là tạo hai order UAT cùng customer/credit segment, cùng quy tắc và trạng thái exposure được kiểm soát, chỉ thay **mức exposure hoặc một credit condition** đã lựa chọn, rồi đối chiếu quyết định. Không tự tắt credit check hoặc mở block khách thật để thử.

Trong S/4HANA Advanced Credit Management và các hệ thống tích hợp, nơi lưu dữ liệu/rule và cách kiểm tra có thể khác. Phải lấy kết quả từ **credit check log, document status và cấu hình được dùng** thay vì suy từ màn hình order đơn lẻ.

## 9. Tình huống D — PP/MRP: cùng nhu cầu nhưng lượng đề xuất khác

**Ca độc lập:** hai vật tư được đặt trong điều kiện kiểm thử có **cùng nhu cầu ròng giả định 45 EA**, cùng procurement type, calendar, safety stock, stock/receipts và planning run. Điểm khác có chủ đích là lot-sizing:

| Điều kiện | C — PD + EX | F — PD + FX |
| --- | --- | --- |
| Thiếu ròng mô hình đơn giản | **45 EA** | **45 EA** |
| Lot size | **EX (lot-for-lot)** | **FX (fixed lot size = 60 EA)** |
| Đề xuất dự kiến nếu không ràng buộc khác | **45 EA** | **60 EA** |
| Dư dự kiến sau khi bù thiếu | **0 EA** so với mức mục tiêu | **15 EA** so với mức mục tiêu |

**Không gọi F là lỗi chỉ vì đề xuất 60 khác 45.** Nếu mục tiêu nghiệp vụ của F là sản xuất theo mẻ 60, đây là kết quả hợp lệ. Chỉ khi chính sách F yêu cầu EX hoặc fixed lot size không được duyệt mới có sai lệch cấu hình/master. Trước khi kết luận còn phải kiểm minimum/maximum lot size, rounding, planning calendar, open receipts, firmed planned orders và khác biệt ngày nhu cầu.

Trường hợp F báo thiếu hàng dù có 60 EA planned order thì cần đối chiếu **ngày nhận** với ngày cần dùng; lượng đúng nhưng ngày muộn vẫn là vấn đề. Dữ liệu MRP có thể được đọc qua **stock/requirements list** và kết quả run thích hợp; không cần sao chép cấu hình của vật tư C sang F nếu chính sách hai vật tư khác nhau.

## 10. Phân biệt nguyên nhân theo tầng hệ thống

| Tầng nguyên nhân | Dấu hiệu | Bằng chứng chẩn đoán |
| --- | --- | --- |
| **Input transaction** | Sai quantity, UoM, tax code, currency, account assignment | Màn hình item gốc, change history, field validation |
| **Master data** | Material valuation/lot size, BP credit, cost center lock, supplier tax classification | Dữ liệu chủ, hiệu lực, trạng thái, người sửa |
| **Customizing** | Account determination, tolerance, pricing, movement, tax procedure | Cấu hình đúng company/plant/process, transport history |
| **Workflow/authorization** | Chỉ một role bị lỗi hoặc tài liệu chưa approve | Workflow log, status, authorization check |
| **Enhancement/integration** | User exit/BAdI/interface biến đổi dữ liệu, status job lỗi | Application/interface log, mapping và version triển khai |
| **Timing/status** | Khác posting period, hiệu lực price/rate, GR/PGI chưa hoàn tất | Header dates, status, open items, task logs |
| **Posting/valuation** | Đúng số lượng nhưng sai G/L/amount/cost object | Material + accounting document, valuation, FI/CO |
| **Reporting/aggregation** | Chứng từ đúng nhưng dashboard sai | Grain, joins, currency type, filter, sign, ratio formula |

Không “đoán” nguyên nhân từ một triệu chứng. Ví dụ **accounting document không xuất hiện** có thể vì giao dịch chưa post, bị park, đang chờ workflow hoặc job thất bại; không nhất thiết là lỗi account determination. **Số liệu không khớp** có thể do so hai thời điểm/currency types khác nhau, không nhất thiết do mất posting.

### 10.1. Điều kiện cần để khẳng định root cause

Một kết luận nên có bốn yếu tố:

1. **Evidence:** dữ liệu/ảnh/log/chứng từ gốc chỉ rõ sự khác biệt.
2. **Mechanism:** mô tả vì sao cấu hình/quy trình SAP dùng khác biệt đó để tạo kết quả.
3. **Reproduction hoặc kiểm chứng độc lập:** kiểm soát biến và tái lập trong môi trường cho phép, hoặc có chứng cứ cấu hình đủ mạnh khi không an toàn để tái lập.
4. **Regression:** sau sửa, ca lỗi đạt yêu cầu và ca đúng không bị ảnh hưởng; các trường hợp biên vẫn đúng.

Nếu chỉ có hai giao dịch khác kết quả nhưng thiếu điều kiện đối chứng, ghi **“suspected cause”**, không ghi **“root cause confirmed”**.

## 11. Đo sai lệch số lượng, giá trị và thời điểm

### 11.1. Chuẩn hóa trước khi trừ

Chênh lệch có nghĩa khi so dữ liệu **cùng đối tượng, cùng currency type/UoM, cùng kỳ và cùng cấp aggregation**.

```text
Quantity_delta = Actual_quantity_in_target_UoM - Expected_quantity_in_target_UoM

Amount_delta   = Actual_amount_in_same_currency_type
               - Expected_amount_in_same_currency_type

Date_delta     = Actual_relevant_date - Expected_relevant_date
                 (sử dụng lịch/đơn vị ngày phù hợp)

Net_posted     = Original_postings + Reversals + Valid_adjustments
                 (theo quy ước dấu đã xác định)
```

Đối với **FI**, so Nợ/Có theo đúng dấu, G/L, company code, fiscal period và document/local/group currency; không cộng các currency types với nhau. Đối với **MM/PP**, chuẩn hóa UoM theo material và loại chuyển trạng thái kho không có tác động giá trị. Đối với **SD**, credit memo/reversal phải được tính theo quy ước dấu doanh thu/công nợ.

### 11.2. Sai lệch số học không đồng nghĩa với lỗi

- Chênh **1 VND** có thể là rounding theo dòng so với tổng, nhưng phải xem tax procedure và currency decimals.
- Chênh **200.000 VND** tại invoice có thể đúng bằng lượng vượt **1 EA × 200.000 VND**, cần kiểm quantity/tolerance.
- Chênh **ngày** có thể do factory calendar, planned delivery time hoặc goods receipt processing time.
- Chênh **tài khoản** có thể là kết quả hợp lệ do valuation class/account assignment category khác nhau.
- Chênh **báo cáo** có thể vì nguồn đã bao gồm adjustment nhưng bảng tổng hợp cộng thêm adjustment lần nữa.

**Tính toán định lượng giúp định hướng điều tra; chỉ chứng từ và quy tắc xử lý mới xác nhận nguyên nhân.**

## 12. Mẫu biên bản phân tích một cặp giao dịch

Có thể dùng cấu trúc sau để bàn giao giữa nghiệp vụ, SAP Functional và nhóm cấu hình/kỹ thuật:

| Mục | Nội dung cần ghi |
| --- | --- |
| **Defect ID / mức độ** | Mã lỗi, phạm vi ảnh hưởng, hệ thống/client |
| **Yêu cầu đúng** | Tiêu chí expected result, tài liệu/phê duyệt và ngày hiệu lực |
| **Giao dịch F** | ID/document item, người thao tác, ngày giờ, input, message, trạng thái |
| **Giao dịch C** | ID/document item đối chứng đã xác nhận đúng |
| **Tính tương đương** | Ma trận MATCH/DIFFERENT/UNKNOWN, biến được thay chủ đích |
| **Điểm tách đầu tiên** | Bước workflow/document flow đầu tiên cho kết quả khác |
| **Giả thuyết** | Nguyên nhân nghi vấn và dự đoán có thể kiểm chứng |
| **Thử nghiệm** | Môi trường, test data, biến thay, bằng chứng trước/sau |
| **FI/CO/stock impact** | Tài khoản, amount, quantity, posting period, open item, reversal |
| **Root cause** | Confirmed / suspected / rejected; bằng chứng và cơ chế |
| **Correction & owner** | Điều chỉnh nguồn, master, config, enhancement hoặc reporting |
| **Regression** | Ca lỗi, ca chuẩn, ca biên, kết quả Pass/Fail |
| **Phê duyệt** | Người kiểm thử, owner nghiệp vụ, người phê duyệt, thời điểm |

### 12.1. Ví dụ biên bản ngắn cho ca A

| Hạng mục | Kết quả giả lập |
| --- | --- |
| **Defect** | `DEF-FI-CC-004`: direct AP invoice không post |
| **Control** | Expense 12.500.000 + VAT 1.250.000 = AP 13.750.000 VND; cost center `CC-OPS-01` |
| **Failing** | Các điều kiện tương đương, cost center `CC-OPS-02`; thông báo không được post actual |
| **Delta** | Chỉ cost center thay có chủ đích; không có FI document ở ca F |
| **Bằng chứng** | Cùng company, posting date, G/L, currency, tax, supplier; trạng thái cost center F bị khóa tại ngày post |
| **Hypothesis** | Posting bị chặn bởi trạng thái cost center |
| **Correction đề nghị** | Chủ cost center xác nhận mã đúng hoặc phê duyệt mở khóa trong quy trình phù hợp; không bypass kiểm soát |
| **Regression** | Ca hợp lệ post được; ca bị khóa vẫn chặn nếu chưa được phê duyệt; FI/CO ghi đúng và không duplicate |

Đừng sử dụng biên bản ví dụ này làm bằng chứng kiểm thử thực tế: **mọi mã và kết quả đều là giả lập**.

## 13. Bộ kịch bản UAT

| Ca | Thiết kế cặp so sánh | Kết quả cần kiểm |
| --- | --- | --- |
| **U01 — Cost center hợp lệ/bị khóa** | Hai FI expense inputs, khác một CC | Ca bị khóa theo rule; ca hợp lệ có FI/CO đúng |
| **U02 — Cost center hết hiệu lực** | Cùng posting, CC chỉ khác ngày hiệu lực | Xác định chính xác validation theo ngày |
| **U03 — User authorization** | Cùng input, hai role khác nhau có kiểm soát | Phân biệt lỗi quyền với lỗi dữ liệu chủ |
| **U04 — FI posting period** | Cùng transaction, một ngày thuộc kỳ mở, một kỳ khóa | Đúng period control, không tự sửa posting date |
| **U05 — Tax code khác** | Giữ net amount, thay tax code theo UAT | Thuế và FI đúng với rule đã duyệt; không so là “giống nhau” |
| **U06 — Exchange-rate date** | Giữ USD amount, thay translation date | Local amount đúng tỷ giá/ngày, không quy nhầm làm lỗi rounding |
| **U07 — PO quantity** | 50 EA ở PO/GR, invoice 50 so 51 | Delta +1 EA, +200.000 VND; outcome theo tolerance |
| **U08 — PO account assignment** | K expense so PO stock nhập kho | Phân biệt luồng FI/CO hợp lệ; không so trực tiếp |
| **U09 — Valuation class** | GI cùng loại material nhưng valuation class khác | G/L determination hợp lệ theo class/config |
| **U10 — GR reversal** | Một giao dịch có GR đảo, đối chứng không có | So GR ròng và PO history, không đọc gross quantity |
| **U11 — GR/IR versus invoice** | Một PO đã GR, một chưa GR | Hiểu chênh lệch do trạng thái, không coi là đối chứng tương đương |
| **U12 — SD credit exposure** | Cùng customer, kiểm soát exposure khác nhau | Phân biệt credit block hợp lệ với lỗi rule |
| **U13 — SD pricing validity** | Cùng order input, ngày hiệu lực condition khác | Giá đúng condition record tại ngày quyết định |
| **U14 — Delivery PGI status** | Delivery đã PGI so chưa PGI | Chứng từ vật tư/COGS phát sinh đúng bước |
| **U15 — SD billing status** | Một delivery billed, một chưa billed | AR/revenue khác biệt có nguyên nhân status |
| **U16 — MRP lot size EX/FX** | Thiếu ròng 45 EA, EX so FX 60 | 45 và 60 theo cấu hình; không tự coi FX là lỗi |
| **U17 — MRP receipt date** | Cùng lot size, khác planned delivery time | Khác ngày đề xuất theo lịch phù hợp |
| **U18 — Production order confirmation** | Cùng lệnh, một chưa xác nhận đủ operation | Đúng trạng thái cost/quantity và goods movement |
| **U19 — QM stock status** | Cùng GR nhưng UD/stock posting khác nhau | Tồn quality/unrestricted khác hợp lệ; không bịa FI |
| **U20 — UoM BOX/EA** | Số lượng gốc khác, quy đổi cùng base UoM | Đối chiếu quantity chuẩn hóa đúng |
| **U21 — Batch/serial** | Hai lô cùng material, chỉ một lô bị block | Không gộp tồn khả dụng sai batch |
| **U22 — FI reversal** | Chứng từ còn hiệu lực so đã đảo | Net amounts và document trail đúng |
| **U23 — CO settlement** | Cost ở sender order và receiver sau settlement | Báo cáo không tính hai lần nguồn/receiver |
| **U24 — Reporting duplicate join** | Một item nối nhiều FI lines | Cấp chứng từ đúng, total không bị nhân |
| **U25 — Currency type** | Một báo cáo local VND, một group currency | Không so amount chưa đồng nhất currency type |
| **U26 — Cross-client config** | UAT client khác production | Ghi rõ config/transport version; không quy kết từ cặp khác môi trường |
| **U27 — Timing/cutoff** | Hai chứng từ ở hai thời điểm giá/stock khác | Phân biệt temporal confound với logic sai |
| **U28 — Regression tổng hợp** | Ca sửa lỗi + ca chuẩn + ca ranh giới | Không tái diễn lỗi, không gây sai lệch FI/CO/MM/SD mới |

Một bộ UAT có chất lượng phải nêu **test input, điểm khác có chủ đích, expected behavior theo cấu hình, chứng từ/line item cần kiểm, kết quả thực tế, screenshot/log, delta và verdict**. Không đánh dấu Pass chỉ vì nút Save thành công nếu phần hạch toán hoặc số lượng vẫn sai.

## 14. Các chống mẫu cần tránh

1. **Chọn đối chứng chỉ vì cùng số tiền.** Hai giao dịch khác company, tax hoặc account assignment có thể có kết quả hợp lệ khác nhau.
2. **So giao dịch ở hai ngày mà không so hiệu lực.** Tỷ giá, điều kiện giá, trạng thái master và kỳ có thể đã đổi.
3. **Sửa đồng thời ba trường rồi kết luận một trường gây lỗi.** Phải kiểm soát biến hoặc ghi rõ không xác định được nhân quả.
4. **Dùng document flow chưa hoàn tất làm kết luận lỗi kế toán.** Có thể phải đợi GR, PGI, billing, invoice hoặc settlement.
5. **Chỉ so màn hình tổng.** Nhiều sai lệch chỉ lộ ở document/item, ledger, currency type và G/L.
6. **Đọc amount nhưng bỏ currency/UoM.** Giá trị tuyệt đối bằng nhau chưa chắc đồng nghĩa hai giao dịch tương đương.
7. **Đọc trạng thái hiện tại thay cho trạng thái lúc giao dịch.** Master hoặc approval có thể đổi sau posting.
8. **Đếm cả chứng từ gốc và reversal.** Cần tính ròng và tách sự kiện điều chỉnh.
9. **Sửa production để thử giả thuyết.** Chỉ làm ở môi trường được phép, có quyền và phê duyệt nếu ảnh hưởng số liệu.
10. **Đưa lỗi “do hệ thống” không có bằng chứng.** Cần root cause có cơ chế và cách tái lập hoặc bằng chứng độc lập.

## 15. Checklist nghiệm thu và câu hỏi tự kiểm tra

- [ ] Có expected result theo tài liệu nghiệp vụ/config được duyệt, không suy từ màn hình.
- [ ] Giao dịch F và C cùng process, tổ chức và thời gian phù hợp; mọi biến khác được liệt kê.
- [ ] Biến nghi vấn được cô lập; confounding differences và unknowns đã xử lý.
- [ ] Có lỗi/message, trạng thái và chứng từ nguồn được giữ nguyên để truy vết.
- [ ] Đã xác định **điểm tách đầu tiên** trong document flow, không chỉ so kết quả cuối.
- [ ] Dữ liệu chủ, hiệu lực, account determination, tax, currency, UoM, authorization và status được kiểm.
- [ ] Số lượng và giá trị được chuẩn hóa trước khi trừ; có xử lý reversal, rounding và kỳ.
- [ ] FI/CO, GR/IR, stock hoặc sales flow được đối chiếu đúng giao dịch liên quan.
- [ ] Root cause là **confirmed** có evidence + mechanism + validation hoặc được ghi **suspected** trung thực.
- [ ] Correction có owner/phê duyệt; chứng từ đã post được sửa bằng nghiệp vụ hợp lệ, không sửa bảng trực tiếp.
- [ ] Regression gồm ca lỗi, ca chuẩn và ca biên, kiểm tra không tạo duplicate hay tác động phụ.
- [ ] Hồ sơ bàn giao có input, output, delta, screenshots/logs, kết quả UAT và người xác nhận.

**Câu hỏi tự kiểm tra:**

1. Khi hai giao dịch FI có cùng amount nhưng khác company code, có đủ điều kiện để kết luận account determination sai không? Vì sao?
2. Trong ca A, tại sao không có accounting document ở giao dịch bị validation từ chối?
3. Trong ca B, một invoice 51 EA so với GR 50 EA có thể tạo delta bao nhiêu VND và vì sao không thể mặc định tất cả hệ thống SAP sẽ chặn?
4. Vì sao việc so hai sales orders của khách A và B chưa đủ chứng minh credit check bị lỗi?
5. Nếu planned order 60 EA cho nhu cầu thiếu 45 EA, có chắc MRP sai không?
6. Vì sao phải phân biệt root cause **confirmed** và **suspected**, ngay cả khi một thay đổi có vẻ làm lỗi biến mất?

**Điểm cốt lõi:** so sánh giao dịch lỗi với trường hợp đúng **chỉ có giá trị khi các điều kiện quyết định kết quả đã được đối chiếu**. SAP Functional cần xác định **điểm tách đầu tiên**, cô lập một biến có thể kiểm chứng, truy chứng từ từ nguồn đến FI/CO và chứng minh kết quả sửa bằng regression test. Đó là cách chuyển từ “giao dịch này khác giao dịch kia” sang một kết luận nguyên nhân có trách nhiệm và có thể kiểm toán.
