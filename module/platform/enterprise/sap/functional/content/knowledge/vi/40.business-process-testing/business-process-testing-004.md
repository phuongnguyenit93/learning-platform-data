# Kiểm thử luồng chuẩn cùng các biến thể giao từng phần hoặc xử lý nhiều lần

## 1. Mục tiêu bài học: chứng minh giao dịch đúng từ đầu đến cuối

Trong một dự án SAP, việc tạo thành công **sales order**, **purchase order** hoặc **production order** chưa đủ để khẳng định quy trình đã hoạt động đúng. Một đơn hàng có thể được giao **hai đợt**, hóa đơn có thể phát hành **mỗi đợt**, hoặc một sự kiện giao hàng từ OMS/WMS bị gửi **lặp lại do timeout**. Khi đó, bài kiểm thử chỉ chạy “một đơn → một chứng từ → hoàn tất” thường bỏ sót lỗi **ghi trùng, tính sai lượng còn mở, ghi nhận doanh thu trước khi xuất hàng, tồn kho âm hoặc lệch FI/CO**.

Bài thuộc chương **Kiểm thử nghiệp vụ** của module **SAP_FUNCTIONAL**. Phạm vi thực hành của module là cấu hình và kiểm chứng quy trình SAP trong **tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics**, đồng thời **đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch**. Chủ đề trực tiếp là **kiểm thử luồng chuẩn cùng các biến thể giao từng phần hoặc xử lý nhiều lần**.

Kết thúc bài, người học cần có khả năng:

1. Xây dựng **kịch bản E2E (end-to-end)** cho một luồng chuẩn, có dữ liệu đầu vào, điểm kiểm, kỳ vọng và bằng chứng.
2. Phân biệt **partial fulfillment**, **multiple legitimate events**, **retry cùng một sự kiện**, **reversal/cancellation** và **reprocessing sau lỗi**.
3. Tính và kiểm **ordered quantity, delivered/received quantity, invoiced quantity, open quantity** theo từng item, đơn vị tính và trạng thái chứng từ.
4. Đối chiếu **SD/MM/PP/QM/WM-EWM với FI/CO** sau mỗi mốc có ý nghĩa hạch toán, không chỉ kiểm thông báo “success”.
5. Viết kịch bản dương tính, âm tính, biên và kiểm hồi quy đủ để phát hiện **duplicate posting, thiếu chứng từ đối ứng, lỗi mapping hoặc sai cut-off**.
6. Quản lý **test data, quyền người dùng, evidence, defect và tiêu chí nghiệm thu** cho SIT/UAT có thể tái thực thi.

> Quy tắc trọng tâm: **“Xử lý hai lần” chưa cho biết hệ thống đúng hay sai.** Hai lần giao hàng hợp lệ có thể tạo hai chứng từ; **phát lại cùng một sự kiện có business key không đổi** thì không được vô tình tạo hai tác động kinh tế. Phải định nghĩa “lần” theo **event và item** thay vì chỉ đếm số thông báo/API calls.

## 2. Những khái niệm phải phân biệt trước khi thiết kế ca kiểm thử

| Khái niệm | Mô tả | Ví dụ và kỳ vọng |
| --- | --- | --- |
| **Happy path / luồng chuẩn** | Giao dịch đủ điều kiện, đi qua các bước được phê duyệt, kết quả khớp | SO 100 EA → delivery 100 → PGI 100 → billing 100; chứng từ và FI khớp |
| **Partial delivery / giao từng phần** | Cùng nhu cầu gốc được thực hiện bởi nhiều delivery hoặc nhiều lần thực hiện theo thiết kế | SO 100 EA → delivery 60 → delivery 40; tổng delivered không vượt quantity được phép |
| **Partial receipt / nhận từng phần** | PO hoặc lệnh cung ứng được nhập nhiều lần hợp lệ | PO 200 kg → GR 120 kg → GR 80 kg; PO history nhận đủ 200 kg |
| **Multiple legitimate events** | Hai sự kiện **khác event ID hoặc document item** với lượng thực khác nhau | Shipment A 60 EA và shipment B 40 EA đều cần xử lý |
| **Retry/replay** | Gửi lại **chính sự kiện ban đầu**, thường do timeout hoặc hàng đợi lỗi | Gửi lại Shipment A với cùng source event ID; không được tự tạo PGI lần hai |
| **Reversal/cancellation** | Đảo hoặc hủy một chứng từ đã ghi, có tham chiếu hợp lệ | Hủy PGI sai hoặc credit/cancel billing theo nghiệp vụ và quyền |
| **Reprocess after error** | Xử lý lại bản ghi chưa hoàn tất; phải biết bên đích đã post chưa | Queue báo timeout nhưng FI invoice đã có: không post invoice thứ hai |
| **Split / batch split** | Tách quantity theo batch, lot hoặc warehouse item trong một chứng từ nghiệp vụ | Delivery 100 EA gồm batch A 70 và B 30; không nhân đôi tổng 100 |
| **Residual / open quantity** | Lượng còn phải thực hiện sau các chứng từ hợp lệ và điều chỉnh | Đặt 100, đã giao 70, còn mở 30 theo quy tắc hoàn thành item |
| **Stock posting / accounting posting** | Sự kiện làm biến động tồn kho hoặc bút toán | Picking có thể chưa giảm IM; PGI hợp lệ thường giảm tồn và ghi COGS |

Điểm khác biệt quan trọng:

- **Delivery được tạo** không đồng nghĩa đã **PGI**; **warehouse task được confirm** chưa chắc đã làm giảm tồn IM.
- **Invoice được tạo trong SD** chưa chắc đã **chuyển được FI-AR**; cần xem trạng thái accounting và chứng từ kế toán.
- **PO** và **SO** thường chưa tạo AP/AR; sự kiện ghi sổ là **goods movement, invoice verification hoặc billing**, tùy quy trình.
- **Đảo chứng từ** phải được net đúng theo tham chiếu và kỳ; không xóa dấu vết lần post ban đầu.
- **Số tổng bằng nhau** không chứng minh từng item/batch/plant đã đúng; hai sai lệch khác chiều có thể bù nhau.

Các quy tắc phụ thuộc **SAP ECC hay S/4HANA, cấu hình item category, delivery/billing relevance, movement type, batch, QM, EWM và phương thức interface**. Trong kịch bản kiểm thử phải ghi rõ điều kiện nào là **giả định của bài**, điều kiện nào cần lấy từ **customizing dự án**, tránh khẳng định một hành vi chuẩn là bắt buộc trong mọi hệ thống.

## 3. Thiết kế chiến lược kiểm thử theo lớp và phạm vi nghiệp vụ

### 3.1. Phân biệt cấp kiểm thử

| Cấp | Mục tiêu | Đầu ra mong đợi |
| --- | --- | --- |
| **Configuration/unit test** | Chứng minh rule đơn lẻ: loại chứng từ, movement, pricing, tolerance, account determination, status | Một điều kiện đầu vào và kết quả chi tiết có thể giải thích |
| **SIT (System Integration Testing)** | Chứng minh thông tin đi đúng giữa SD/MM/PP/WM-EWM/QM và FI/CO, kể cả API/IDoc/queue | Document flow, status, số lượng, accounting và log nguồn–đích khớp |
| **UAT (User Acceptance Testing)** | Người dùng nghiệp vụ kiểm tình huống thực và quyền/vai trò đúng | Biên bản nghiệm thu theo business rule, không chỉ ảnh chụp transaction thành công |
| **Regression test** | Sau sửa cấu hình/code, kiểm lại luồng chuẩn và các biến thể từng gặp lỗi | Không xuất hiện lỗi mới hoặc tái diễn, baseline được duy trì |
| **Negative/error-recovery test** | Cố ý tạo trạng thái không đủ điều kiện, lỗi interface, retry, đảo | Cơ chế chặn, cảnh báo, rollback/reprocess và phục hồi có kiểm soát |

Khi hệ thống đã có automated tests, chỉ tự động hóa thao tác ổn định và các **assertions nghiệp vụ** có thể so sánh. **Pass tại API/HTTP** không đủ thay cho pass của SAP document flow hoặc FI/CO.

### 3.2. Chọn chiều bao phủ thay vì chạy tổ hợp vô hạn

Các chiều cần xét có thể gồm **loại luồng × số đợt × trạng thái × thời điểm × đơn vị tính × tích hợp × chứng từ đảo**:

| Chiều | Giá trị cần có trong tập kiểm |
| --- | --- |
| Loại luồng | O2C; P2P; PP production; QM stock; chuyển kho/EWM nếu áp dụng |
| Số đợt | Một đợt đủ; hai đợt 60/40 hoặc 70/30; ba đợt; chưa đủ; vượt mức cho phép |
| Trạng thái | Created; released; picked/received; posted; billed; cleared; reversed; failed/pending |
| Message | Gửi lần đầu; cùng event replay; event mới; out-of-order; timeout/response lost |
| Dữ liệu | Một item; nhiều items; nhiều batches; nhiều SLoc; UoM quy đổi; giá/thuế thay đổi |
| Thời gian | Cùng kỳ; giáp cuối kỳ; kỳ sau; backposting có quyền; trạng thái cấm posting |
| Quyền/kiểm soát | User đúng vai trò; thiếu quyền; giới hạn credit/tolerance/QM/quality stock |
| Tác động kế toán | Valuated/non-valuated; inventory/COGS; GR/IR/AP; billing/AR; PP order cost |

Dùng **risk-based coverage**: luồng làm tăng tiền/công nợ hoặc có interface retry cần ưu tiên hơn các thay đổi nội bộ không ảnh hưởng giá trị. Kịch bản chọn phải có **mục tiêu phát hiện lỗi cụ thể**, không chỉ thêm một biến thể cho đủ số lượng test case.

## 4. Mẫu cấu trúc một test case SAP Functional có thể chạy lại

Mỗi test case nên độc lập và có thể phát hiện lỗi ở **đúng checkpoint**:

| Trường | Ví dụ cấu trúc |
| --- | --- |
| **Test Case ID / Title** | `O2C-PART-01 — SO 120 EA giao 70 + 50` |
| **Business rule** | Giao từng phần được phép; billing theo delivery, chỉ với quantity đã PGI |
| **Scope/version** | SAP client, company code, sales org, plant, SLoc, fiscal period, release |
| **Preconditions** | Master, stock, prices, tax, customer/vendor, batch, quyền và interface đều hợp lệ |
| **Test data** | Mã material, customer, UoM, SO quantity, price, delivery split, event IDs |
| **Steps** | Tạo SO; release delivery 1; pick/PGI; bill; delivery 2; PGI/bill; replay |
| **Checkpoint** | Sau mỗi step kiểm status, document IDs, quantities, posting và FI/CO |
| **Expected** | Tổng PGI 120; tổng billing 120; không ghi trùng khi replay; dư open phù hợp |
| **Evidence** | Screenshot/document export, document flow, material doc, FI doc, queue/API log |
| **Actual / Result** | Giá trị thực tế; PASS/FAIL/BLOCKED, sai khác, defect ID |
| **Owner / reviewer** | SD, WM/EWM, MM-IM, FI/CO, integration, người nghiệm thu |

**Dữ liệu kiểm thử phải kiểm soát được.** Không dùng lại SO/PO cũ không rõ trạng thái vì các giao dịch trước có thể làm sai lượng tồn mở hoặc thỏa điều kiện “duplicate” ngoài ý muốn. Nếu cần tái chạy, dùng **test data set mới** hoặc kịch bản reset/đảo hợp lệ trong môi trường test. Không thực hiện posting ảo ở production để chạy kiểm thử.

### 4.1. Chuẩn bị dữ liệu chủ và quyền

- **O2C:** sales area, customer/BP, material sales views, item category, schedule line, delivery block, partial-delivery control, pricing, tax, credit check (nếu dùng), warehouse và stock.
- **P2P:** supplier/BP, purchasing organization, material/plant, PO item, order unit ↔ base UoM, tolerance, GR-based invoice verification và QM nếu có.
- **PP:** BOM, routing/production version, work center, production order status, component stock, backflush rule và CO cost object.
- **FI/CO:** company code, valuation, G/L account determination, open posting period, tax code, cost element/object, price control và currency.
- **Integration:** external business key/event ID, correlation ID, source/target mapping, queue, retries và quyền tra log.

Lưu **snapshot dữ liệu trước test** (stock, đơn hàng, giá, công nợ/đối tượng chi phí nếu cần); chỉ so sánh **delta từ giao dịch của bài**. Tổng stock của toàn plant có thể chứa dữ liệu test khác không liên quan.

## 5. Kiểm thử O2C: từ sales order tới giao và công nợ

### 5.1. Luồng chuẩn một đợt

```mermaid
flowchart LR
    SO["Sales order<br/>quantity, item, price"] --> DV["Outbound delivery<br/>item, batch, SLoc"]
    DV --> PK["Picking / packing<br/>warehouse execution"]
    PK --> PGI["Post Goods Issue<br/>material document"]
    PGI --> COGS["IM / FI-CO<br/>inventory và COGS"]
    PGI --> BILL["Delivery-related billing<br/>khi đủ điều kiện"]
    BILL --> AR["FI-AR / revenue / tax<br/>accounting document"]
    AR --> REC["Đối chiếu<br/>open, billed, inventory, GL"]
```

Ví dụ giả định một đơn bán **100 EA** được giao đủ một lần, bán với giá cố định và luồng **delivery-related billing**. Những điểm kiểm bắt buộc:

1. **Sales order:** customer/sales org/material/quantity = 100, UoM, plant và giá; status chưa giao. Một SO không tự tạo COGS hay AR trong luồng thường gặp.
2. **Outbound delivery:** reference đúng SO item, số lượng 100, kho/plant/batch thích hợp. Không được giảm tồn IM chỉ vì delivery được lưu.
3. **Picking/packing:** số lượng và vị trí thực tế phù hợp delivery; với EWM, xác minh WT/HU và trạng thái kho. Các bước này **không thay PGI**.
4. **PGI:** xác nhận material document có quantity 100 theo reference và reversal status; tồn giảm đúng phân đoạn. Nếu hàng định giá, kiểm FI inventory/COGS và profitability/cost object theo thiết kế.
5. **Billing:** với billing sau PGI theo kịch bản, invoice quantity 100, net/tax/gross, customer/currency và trạng thái chuyển FI.
6. **FI-AR:** doanh thu, thuế đầu ra, phải thu và reference invoice khớp, không tạo thêm invoice khác; hoàn tất báo cáo về quantity delivered/billed.

**Giao dịch tham khảo** trong hệ thống có SAP GUI: **VA03** (xem SO), **VL03N** (xem delivery), **VF03** (xem billing), **MB51** hoặc ứng dụng material document, **FB03** (xem FI document). Ở S/4HANA có thể dùng Fiori apps tương ứng. Tcode không thay cho chứng cứ item-level và số liệu kỳ vọng.

### 5.2. Giao từng phần: những invariant phải giữ

Một SO đặt **Q** đơn vị; các delivery hợp lệ lần lượt có số lượng `d1, d2, ...` sau quy đổi về **base UoM**:

```text
Cumulative effective delivered = Σ(PGI quantity) − Σ(PGI reversal quantity)
Open delivery quantity         = Ordered quantity − Cumulative effective delivered
                             (có điều chỉnh hợp lệ theo rejection, overdelivery,
                              completion rule và business policy)

Nếu delivery-based billing theo lượng đã giao:
Cumulative billed quantity không vượt quantity đủ billing hợp lệ
sau khi xét cancellation, credit/debit memo và reference phù hợp.
```

**Không dùng một phép trừ mù** ở mọi quy trình: có **overdelivery tolerance, delivery completed indicator, rejection/cancellation, free goods, consignment, return, BOM sales item hoặc UoM conversion** thì cách hiểu open quantity có thể khác. Phải kiểm **status và business rules** bên cạnh phương trình.

Các kiểm điểm cho mỗi delivery:

- **Dòng SO nào?** Một đơn có thể chứa nhiều items; không cộng quantity của item 10 vào item 20 chỉ vì cùng material.
- **Mỗi delivery đang ở trạng thái nào?** Created không bằng PGI; một delivery chưa PGI không phải lượng đã xuất có hiệu lực.
- **Giao hàng ở plant/SLoc và batch nào?** Split theo batch có thể tạo thêm các dòng, nhưng tổng phải theo đúng parent item.
- **Billing reference và quantity nào?** Nếu invoice dựa trên delivery, lấy các delivery items hợp lệ; không tự lấy toàn bộ số lượng SO làm số hóa đơn.
- **Cut-off thuộc kỳ nào?** PGI cuối tháng và billing đầu tháng sau là rủi ro thời điểm cần ghi chú, không mặc định lỗi kế toán.

### 5.3. Những biến thể cần có trong bộ test O2C

| ID | Tình huống | Hành vi đúng cần xác nhận |
| --- | --- | --- |
| O2C-01 | Giao đủ 100/100 một lần | SO–delivery–PGI–billing–FI khép đúng, tồn/giá vốn/AR khớp |
| O2C-02 | Giao 60 rồi 40, billing theo từng delivery | Hai PGI và hai billing hợp lệ; tổng 100, open 0 theo policy |
| O2C-03 | Giao 60, phần 40 chưa có stock | Chỉ 60 được ghi PGI/bill; phần còn lại giữ open hoặc trạng thái phù hợp |
| O2C-04 | Delivery đã tạo 40 nhưng chưa PGI | Lượng 40 chưa tính là GI có hiệu lực; billing bị kiểm soát theo thiết kế |
| O2C-05 | Một delivery có batch split 30 + 30 | Một quantity nghiệp vụ 60, không nhân đôi do nhiều dòng batch |
| O2C-06 | Đảo PGI hợp lệ, rồi thực hiện lại | Material doc/reversal và tồn khớp; không còn COGS sai do cả hai phiên |
| O2C-07 | Cancellation/credit memo của invoice một phần | Doanh thu, tax, AR/reversal theo document reference, không đồng nhất với return kho |
| O2C-08 | Retry cùng sự kiện từ OMS/WMS | Không tự tạo PGI/billing lần hai; event result và SAP doc có thể truy vết |
| O2C-09 | Hai sự kiện hợp lệ đến sai thứ tự | Pending/sequence control rõ, không gộp hoặc thất lạc số lượng |
| O2C-10 | PGI thuộc P, billing thuộc P+1 | Cut-off exception, FI entries và revenue recognition theo chính sách đã duyệt |

**Lưu ý:** partial billing ngay trên **một delivery** không phải hành vi luôn khả dụng giống nhau trong mọi cấu hình. Nếu nghiệp vụ yêu cầu bill một phần của một delivery, phải xác nhận **item category, billing relevance/copy control và hình thức split** được hệ thống hỗ trợ; đừng viết test kỳ vọng “bill 50 trên delivery 70” khi thiết kế chưa cho phép.

## 6. Kiểm thử P2P: PO → goods receipt → invoice verification → AP

### 6.1. Luồng chuẩn và điểm hạch toán

```mermaid
flowchart LR
    PO["Purchase order<br/>item, order qty, price"] --> GR["Goods receipt<br/>material document"]
    GR --> IM["IM stock và GR/IR<br/>nếu valuated"]
    PO --> IV["Supplier invoice<br/>PO/GR reference"]
    GR --> IV
    IV --> AP["FI-AP, tax, GR/IR clearing<br/>theo account determination"]
    IM --> REC["PO history / stock / GL<br/>reconciliation"]
    AP --> REC
```

Với PO vật tư tồn kho **valuated GR** và invoice verification thông thường:

- **PO:** cam kết mua hàng và giá, chưa tự tạo AP trong luồng giả định.
- **GR:** tăng lượng tồn, có thể sinh **Nợ tồn kho / Có GR/IR** khi có định giá; kiểm chứng từ vật tư, plant/SLoc, stock type và posting date.
- **Invoice verification:** số invoice hợp lệ tạo AP/thuế và clearing GR/IR theo cấu hình; kiểm quantity, giá, currency, tax và invoice block nếu vượt tolerance.
- **Payment:** clearing open item thuộc bước tài chính khác; invoice được post **không có nghĩa** vendor đã được thanh toán.

Không áp bút toán Nợ tồn kho/Có GR-IR cho mọi PO: **account-assigned PO, non-valuated GR, consignment, subcontracting, services hoặc GR-based IV** có logic riêng. Chọn chính xác item category và account assignment khi ghi expected results.

### 6.2. PO nhận nhiều lần và invoice nhiều lần

Với một PO đặt 200 kg được nhận 120 kg rồi 80 kg, giả định receipt hợp lệ và không có returns:

```text
Ordered quantity                      200 kg
First goods receipt                  120 kg
Second goods receipt                  80 kg
Effective received total             200 kg
Open receipt quantity                  0 kg
```

Sau **GR lần đầu 120**, chỉ lượng **120** được coi là đã nhận; **80** chưa nhập không được tăng stock chỉ vì PO đã tồn tại. Nếu một invoice đến cho **200** khi mới nhận 120, kiểm quantity tolerance/GR-based IV và trạng thái invoice: hệ thống có thể block hoặc xử lý theo cấu hình; **không tự giả định** nó được post hay bị từ chối.

Một PO item có thể có **nhiều material documents** và **nhiều supplier invoice items**; các chứng từ từ returns/reversals và invoice credit memo phải được net đúng. Nếu dùng GR-based invoice verification, kiểm reference receipt phù hợp từng lần; không gộp mù theo PO header.

### 6.3. Biến thể kiểm thử P2P

| ID | Tình huống | Kỳ vọng / điểm kiểm |
| --- | --- | --- |
| P2P-01 | GR đủ một lần; invoice đủ một lần | GR/IR/AP/stock/quantity khớp sau các event |
| P2P-02 | GR 120 rồi 80 theo PO 200 | Hai receipt hợp lệ, PO history tổng nhận 200, không double |
| P2P-03 | GR 120 nhưng invoice 200 | Phát hiện lượng vượt/thiếu GR; phản ứng theo GR-based IV và tolerance |
| P2P-04 | Invoice 120 rồi 80 sau hai GR | Tổng invoice 200, AP và GR/IR theo kỳ và price thực tế |
| P2P-05 | Receipt 80 từ interface bị retry cùng event ID | Chỉ một hiệu ứng nhận 80; nếu SAP đã post thì kết quả retry liên kết doc cũ |
| P2P-06 | GR reversal rồi receipt đúng | PO history, IM, GR/IR đảo đúng và receipt mới hợp lệ |
| P2P-07 | Return to vendor một phần | Lượng hoàn trả và FI stock/GR-IR/AP adjustment phụ thuộc chứng từ liên quan |
| P2P-08 | GR vào quality inspection stock | Không coi là unrestricted; lot/QM/UD/stock posting đúng nếu áp dụng |
| P2P-09 | UoM PO là BOX, base là EA | Quy đổi quantity đúng; check net/gross/price unit, không so 1 BOX = 1 EA |
| P2P-10 | GR và invoice ở hai kỳ | Open GR/IR cuối kỳ có giải thích, AP/stock không bị ghi lệch kỳ |

Kiểm **PO history** và **invoice/accounting status** thay vì lấy “số dòng chứng từ GR/IR” làm kết luận. Nếu PO có nhiều mặt hàng, cần ghép đúng **PO item + GR/invoice references** rồi mới SUM.

## 7. Biến thể PP, QM và WM/EWM: nhiều lần không luôn tạo thêm FI

### 7.1. Production order có partial confirmations và multiple goods receipts

Trong PP, một production order có thể xác nhận tiến độ nhiều lần, tiêu hao vật tư nhiều lần và nhập thành phẩm từng đợt. Ví dụ giả định lệnh sản xuất **150 EA**, có hai lần yield/GR hợp lệ **90 EA** rồi **60 EA**. Kịch bản cần xác minh:

1. **Order status và quantity:** order number, material, plant, target/confirmed/delivered yield, scrap, operation.
2. **Production confirmation:** từng lần xác nhận đúng yield/activity; nếu có automatic goods movements/backflush, kiểm thực tế document đã post, không suy từ “confirmation saved”.
3. **Component GI:** material documents (thường movement **261** trong luồng phù hợp), đúng reservation/order, batch, UoM và số lượng thực tế.
4. **Partial GR:** mỗi lần GR thành phẩm (thường **101** từ production order) tăng inventory và ghi trị giá theo valuation; không nhập đủ 150 ngay khi mới GR 90.
5. **CO cost collection:** tiêu hao, activity costs, order costs/credits, WIP/variance và settlement theo kỳ; không tự chia chi phí thực tế theo tỷ lệ 90/60 nếu không có costing rule hỗ trợ.
6. **Error/reprocess:** nếu backflush error được xử lý lại, kiểm phát sinh đúng **một lần** movement bị thiếu, không nhân đôi GI/GR.

**Partial confirmation không đồng nghĩa partial GR:** hai mốc có thể khác thời điểm hoặc cấu hình tự động. Một order có nhiều GR không nhất thiết là lỗi; **hai goods movements có cùng source event một cách ngoài ý muốn** mới là dấu hiệu cần phân tích.

### 7.2. QM: kiểm tra một phần, phân loại stock và usage decision

Đối với vật tư có inspection setup, nhập từng phần có thể tạo **các inspection lots theo quy tắc tạo/gom của QM**. Cần xem **material, plant, origin/type, lot quantity, sample/result, usage decision và stock postings**:

- **GR 100 vào QI** không cho phép kết luận toàn bộ 100 dùng được. Nếu 70 được post unrestricted, 30 bị giữ blocked, tổng lượng vẫn 100 nhưng khả dụng khác.
- **Có UD “Accepted”** không chứng minh 100 đã rời QI stock nếu stock posting chỉ được làm một phần; xem actual stock postings.
- **Hai lần GR** không mặc nhiên bằng hai inspection lots, vì lot creation/control có thể khác; kiểm theo cấu hình thực.
- **Lặp lại message** không nên tạo một goods receipt hoặc inspection obligation mới ngoài dự kiến.

Nếu QM không tham gia luồng, test case ghi **Not applicable**; không biến mọi receipt thành test QM chỉ vì SAP có phân hệ này.

### 7.3. WM/EWM: warehouse task khác goods movement

Ở classic WM hoặc EWM, một delivery có thể được pick ở nhiều bins, chuyển qua staging và đóng nhiều warehouse tasks. Các warehouse tasks **có thể nhiều** nhưng stock IM chỉ thay đổi ở điểm posting tương ứng theo quy trình. Các kiểm chứng:

- Phân biệt **stock item/quant**, **HU**, **transfer order/warehouse task**, **delivery**, **goods issue/goods receipt** và **material document**.
- Hai warehouse tasks 20 + 30 EA trong cùng delivery **50 EA** không phải hai lần PGI.
- Trong decentralized EWM, nếu goods issue đã xử lý ở kho nhưng **queue ERP đang pending/failed**, chưa được kết luận FI/IM đã phản ánh. Check message ID, reference và document đích.
- Retry sau timeout phải kiểm **posting đã tồn tại ở source/target** trước khi tạo document mới; không khắc phục bằng cách ghi thủ công thêm PGI để “đồng bộ”.
- Chuyển giữa bins cùng stock segment có thể không thay tổng IM; đừng đánh test fail vì material document không xuất hiện ở thao tác chỉ chuyển bin.

## 8. Kiểm thử việc xử lý nhiều lần: phân biệt event mới với replay

### 8.1. Cơ chế kiểm soát idempotency và thứ tự xử lý

Trong tích hợp OMS, WMS, 3PL, marketplace hoặc middleware, **cùng một message** có thể đến nhiều lần vì sender retry, timeout hoặc queue re-delivery. Một thiết kế tích hợp cần xác định **business key**, **event ID**, **correlation ID**, **nguồn**, **document item** và trạng thái hiệu ứng đã post.

```mermaid
flowchart TD
    A["Nhận event từ hệ thống nguồn<br/>source + event ID + item + quantity"] --> B{"Khóa sự kiện đã được xử lý?"}
    B -->|Có| C["Trả lại reference / kết quả cũ<br/>không post lại tác động kinh tế"]
    B -->|Không| D{"Dữ liệu đủ, nghiệp vụ hợp lệ,<br/>predecessor sẵn sàng?"}
    D -->|Chưa| E["Reject hoặc queue/pending<br/>kèm lý do và cách reprocess"]
    D -->|Có| F["Post SAP document theo rule"]
    F --> G{"Có kết quả cuối xác nhận?"}
    G -->|Có| H["Lưu event ID ↔ SAP document<br/>status + audit reference"]
    G -->|Timeout/không chắc| I["Tra hệ thống đích theo business key<br/>trước khi quyết định retry"]
    I --> B
```

Sơ đồ thể hiện **thiết kế kiểm soát cần kiểm thử**. **SAP không tự bảo đảm idempotency cho mọi API hoặc IDoc mà dự án sử dụng**; khả năng chống duplicate phụ thuộc API, external ID, custom enhancement và middleware. Test phải đánh giá **hành vi triển khai thực**, không chỉ dựa vào ý định thiết kế.

Một quy tắc thực dụng:

```text
Distinct valid event E1: delivery 60 EA  -> một hiệu ứng giao 60
Distinct valid event E2: delivery 40 EA  -> một hiệu ứng giao 40
Replay E1 với cùng identity             -> không sinh thêm giao 60
Replay E2 với cùng identity             -> không sinh thêm giao 40
Tổng effective delivered                -> 100 EA, không phải 200 EA
```

Trường hợp source không cung cấp event ID bền vững, cần định nghĩa khóa kết hợp đủ mạnh (**source system + object + item + event type + occurrence/version**) và cơ chế chống ghi trùng được phê duyệt. Chỉ dựa vào **material + quantity + timestamp gần nhau** có thể khóa nhầm hai giao hợp lệ hoặc cho lọt duplicate.

### 8.2. Ma trận lỗi message/retry

| ID | Điều kiện cố ý tạo | Expected behavior |
| --- | --- | --- |
| INT-01 | Một event gửi một lần | Tạo hoặc cập nhật đúng một business effect, lưu reference |
| INT-02 | Cùng event gửi lại nguyên payload | Không nhân đôi; trả reference hoặc trạng thái đã xử lý |
| INT-03 | Cùng ID nhưng payload khác quantity | Detect conflict; không silently thay chứng từ đã post |
| INT-04 | E2 đến trước E1 khi E2 cần E1 | Queue/reject theo policy, không post sai trình tự |
| INT-05 | Source timeout, target đã post | Query/ack hoặc reprocess an toàn, không post lần hai |
| INT-06 | Target lỗi thực sự, chưa post | Sau sửa nguyên nhân chỉ post một lần, traceable |
| INT-07 | Một event mới hợp lệ cho phần còn lại | Không bị nhận nhầm là duplicate của event cũ |
| INT-08 | Cancellation/reversal sau event đã post | Tạo nghiệp vụ đảo đúng reference, không xóa lịch sử |
| INT-09 | Nhiều consumer xử lý cùng message đồng thời | Bảo đảm không tạo hai effects qua locking/idempotency thực tế |
| INT-10 | Đợt lỗi tái gửi sau khi kỳ FI/MM đã đóng | Fail/exception theo policy kỳ, không tự backdate hoặc ghi trùng |

Một test retry **PASS** khi tài liệu đích và số lượng/giá trị thực tế không thay đổi ngoài ý định, đồng thời **có kết quả xử lý hoặc log rõ ràng**. Nếu cùng event không tạo duplicate nhưng mất acknowledgment, đó vẫn có thể là một lỗi về trải nghiệm tích hợp cần tách riêng.

### 8.3. Reversal, cancellation và correction: kiểm riêng với replay

- **Cancel invoice** thường có chứng từ hủy hoặc credit memo theo loại nghiệp vụ; kiểm trạng thái FI, AR/AP, tax và reference, không mặc định chỉ xóa invoice.
- **Reverse goods issue/receipt** phải làm đúng stock, COGS/inventory, GR/IR và status giao/nhận theo quyền. Không đảo GI đã giao thực nếu nghiệp vụ yêu cầu return.
- **Partial return** có dòng chứng từ riêng và có thể đi qua inspection/blocked stock; không suy nó cộng trực tiếp vào open SO quantity.
- **Repost correction** là event hoặc chứng từ điều chỉnh hợp lệ **có identity và lý do riêng**; không đồng nhất với retry của event gốc.
- **Late reprocessing** phải xem cut-off và posting period trước khi ký kết quả; hai bên ở khác kỳ có thể tạo timing difference hợp lệ nhưng phải ghi ngoại lệ.

## 9. Ví dụ thực hành E2E: Sales order 120 EA giao hai đợt

### 9.1. Dữ kiện và phạm vi giả định

Một công ty bán vật tư thành phẩm **FG-100**, plant **1100**, storage location **0001**. Chạy trong client test, không có currency conversion, batch split, free goods, return, discount, stock khác hoặc movement ngoài tình huống. Tồn kho ban đầu có ít nhất 120 EA unrestricted. Thuế suất minh họa **10%**, giá bán cố định **500.000 VND/EA**, giá vốn giả định **300.000 VND/EA**. Kịch bản được cấu hình cho **delivery-related billing sau PGI, một invoice cho mỗi delivery**, giao từng phần được cho phép.

| Trường | Giá trị |
| --- | --- |
| Sales order | SO-TEST-120, item 10 (mã kiểm thử minh họa; số thực tế do SAP cấp) |
| Ordered quantity | **120 EA** |
| Đợt 1 / external event | **70 EA** / `SHIP-001` |
| Đợt 2 / external event | **50 EA** / `SHIP-002` |
| Price / cost | **500.000** bán, **300.000** giá vốn giả định /EA |
| VAT | **10%** trong ví dụ; không đại diện chính sách thuế chung |
| Billing | Một invoice tương ứng mỗi delivery đã PGI |
| Retry | Gửi lại chính event `SHIP-001` với cùng source identity |
| Payment | Chưa thu tiền để dễ kiểm AR open items |

Các ký hiệu **SO-TEST-120**, **SHIP-001**, **SHIP-002** chỉ là khóa ví dụ; mọi lần chạy thật phải lưu **SAP sales order/delivery/material document/billing/FI numbers do hệ thống cấp**.

### 9.2. Bước kiểm đợt 1 — 70 EA

**Bước A.** Lập sales order 120 EA. Trước PGI: ordered 120, effective delivered 0, open delivery quantity 120 theo giả định, chưa có bút toán AR/COGS chỉ do SO.

**Bước B.** Lập delivery 1 cho 70, pick và PGI đúng 70. Kiểm material document, plant/SLoc, FI inventory/COGS và SD document flow. Sau PGI 1:

```text
Ordered                              120 EA
Delivered có hiệu lực (đợt 1)         70 EA
Open delivery quantity                50 EA
COGS phát sinh (70 × 300.000)    21.000.000 VND
Giảm giá trị inventory giả định   21.000.000 VND
```

**Bước C.** Billing theo delivery 1 đúng 70 EA và chuyển thành công sang FI. Theo giá/thuế giả định: **revenue net = 70 × 500.000 = 35.000.000 VND**, **VAT = 3.500.000 VND**, **AR gross = 38.500.000 VND**. Cần kiểm invoice document, accounting document và FI customer open item; chỉ đếm **một** invoice hợp lệ.

**Bước D.** Middleware gửi lại event **SHIP-001** với cùng identity và payload. **Expected**: số lượng delivered có hiệu lực vẫn **70 EA**, chỉ có **một hiệu ứng PGI 70** và **một hiệu ứng billing 70** trong kịch bản; hệ thống trả/log kết quả cũ hoặc exception có thể truy vết. Nếu xuất hiện PGI/billing thêm 70 hoặc thay đổi open quantity thành −20 thì **FAIL** và cần phân tích idempotency/business reference. Không mặc định mọi hệ thống tự động từ chối duplicate nếu dự án chưa triển khai kiểm soát đó.

### 9.3. Bước kiểm đợt 2 — 50 EA

Nhận event mới `SHIP-002`, tạo delivery 2 đúng **50 EA**, pick, PGI và billing. Sau đợt 2:

| Chỉ tiêu | Đợt 1 (70) | Đợt 2 (50) | Tổng có hiệu lực |
| --- | ---: | ---: | ---: |
| Quantity PGI | 70 EA | 50 EA | **120 EA** |
| Open quantity sau từng đợt | 50 EA | 0 EA | **0 EA cuối cùng** |
| Revenue net | 35.000.000 | 25.000.000 | **60.000.000 VND** |
| VAT đầu ra giả định | 3.500.000 | 2.500.000 | **6.000.000 VND** |
| AR gross trước thu tiền | 38.500.000 | 27.500.000 | **66.000.000 VND** |
| COGS | 21.000.000 | 15.000.000 | **36.000.000 VND** |
| Inventory value giảm | 21.000.000 | 15.000.000 | **36.000.000 VND** |

Trong mô hình đơn giản, PGI tạo **Nợ COGS / Có inventory** tương ứng và billing tạo **Nợ AR / Có revenue / Có output VAT**. Account determination, posting dates, chi phí, revenue recognition, chiết khấu và taxes thực tế có thể khác; bài kiểm thử phải đọc bút toán thật thay vì bắt khớp tài khoản minh họa trong mọi release.

**Điều kiện PASS:** không có PGI/invoice trùng do retry, tổng hiệu ứng là **120 EA**, tồn giảm đúng 120, doanh thu/AR/thuế/COGS khớp các assumptions, reference từ SO đến FI đầy đủ. Mỗi cột đợt phải có **document number và timestamp riêng**; không chỉ lưu tổng.

### 9.4. Biến thể âm tính quan trọng

Giả sử đợt 1 đã tạo delivery 70 nhưng chỉ pick 60, chưa PGI. Trong quy trình giả định yêu cầu quantity thực giao khớp trước khi post, **không được tính 70 là đã xuất** hoặc tự bill 70. Cần điều chỉnh việc pick/delivery hợp lệ, hoàn tất PGI đúng thực tế theo cấu hình trước khi xác nhận E2E PASS.

Nếu retry `SHIP-001` xuất hiện sau khi đợt 2 đã hoàn tất, quantity SO vẫn không được thay đổi thành 190. Nếu interface gửi **cùng ID `SHIP-001` nhưng quantity = 75**, phải nhận diện **payload conflict** và đưa vào cơ chế xử lý sửa đổi riêng; không âm thầm cập nhật PGI ban đầu.

Nếu tháng kết thúc sau PGI1 nhưng trước PGI2, phần **70 EA và 50 EA** thuộc hai mốc kế toán khác nhau theo actual posting; bài kiểm thử phải kiểm đúng **period, inventory/COGS, billing status và late-entry policy** thay vì cộng vào một kỳ bất kể ngày ghi sổ.

## 10. Ví dụ P2P độc lập: PO 200 kg nhận hai đợt và thử retry

Ví dụ này **độc lập** với kịch bản O2C phía trên, không cộng chung giá trị hoặc quantity.

Một PO đặt **200 kg** nguyên vật liệu với giá **80.000 VND/kg**, thuế VAT đầu vào giả định **10%**. Giả định hàng tồn kho có định giá, GR theo PO, không có chênh lệch giá, cước hoặc returns, và invoice verification theo đúng lượng GR đã ghi. Warehouse thực nhận **120 kg** ở event `RCV-101`, sau đó **80 kg** ở event `RCV-102`. Middleware phát lại **RCV-102** một lần vì mất response, không có receipt mới.

| Mốc | Effective GR | Stock tăng tích lũy | PO quantity chưa nhận | Giá trị GR lũy kế (trước VAT) |
| --- | ---: | ---: | ---: | ---: |
| Trước GR | 0 kg | 0 kg | 200 kg | 0 VND |
| Sau RCV-101 | 120 kg | 120 kg | 80 kg | 9.600.000 VND |
| Sau RCV-102 | 80 kg | 200 kg | 0 kg | 16.000.000 VND |
| Sau replay RCV-102 | **0 kg mới** | **200 kg** | **0 kg** | **16.000.000 VND** |

**Lưu ý:** “0 kg mới” ở replay không có nghĩa hàng biến mất; đó là yêu cầu **không tạo business effect bổ sung** cho cùng event. Nếu source message 80 kg thứ hai là **một receipt thực sự khác** có external event ID khác, phải kiểm vượt PO/tolerance hoặc quy tắc nhận thêm, **không gạt tự động thành replay**.

Sau hai GR, nếu nhà cung cấp gửi hai invoice hợp lệ lần lượt cho **120 kg và 80 kg** đúng đơn giá, tổng invoice trước VAT là **16.000.000 VND**, VAT giả định **1.600.000 VND**, tổng AP trước thanh toán **17.600.000 VND**. GR/IR cần được clearing theo những chứng từ và account determination thực tế. Nếu chỉ invoice đợt 1 **120 kg**, phần GR chưa invoice đúng kỳ có giá trị trước VAT giả định **80 × 80.000 = 6.400.000 VND**, là **open GR/IR có thể giải thích** — không phải lý do lập invoice giả 80 kg.

**Checklist kiểm:** kiểm material documents hai GR, PO history theo item, stock type/plant/SLoc, SAP invoice documents và FI/AP/GR-IR, status queue và cùng source event IDs. Nếu hàng vào **QI stock**, kiểm trạng thái QM riêng; không coi toàn bộ 200 kg unrestricted ngay khi GR.

## 11. Kỹ thuật chứng minh kết quả: invariant, dữ liệu và evidence

### 11.1. Các invariant định lượng

Một kiểm thử có chất lượng nên tự chứng minh được **số lượng, giá trị và quan hệ chứng từ**:

```text
O2C (kịch bản delivery-based đơn giản):
  Effective PGI qty = Σ PGI − Σ valid reversal
  Open qty          = ordered qty − effective PGI qty
  Billed qty        = Σ valid billing references − cancellation adjustments
  Quantity đủ billing phải có bằng chứng theo business rules
  Inventory delta   = − effective PGI qty (cùng stock segment)
  Revenue/AR/COGS   = FI postings hợp lệ, khớp billing/PGI assumptions

P2P (PO tồn kho có định giá, không returns):
  Effective GR qty  = Σ GR − Σ valid GR reversal/returns theo phạm vi
  Open receipt qty  = PO qty − effective GR qty, xét completion/tolerance
  Invoice qty       = Σ valid supplier invoice qty − credits theo rule
  GR/IR balance     = giá trị FI GR/IR đã post và clearing theo PO item
  Inventory delta   = + effective GR qty nếu không có movement khác

Integration:
  Count(business effects cho event ID đã xử lý) = 1
  Với các retries cùng identity, quantity/value delta bổ sung = 0
```

**Các công thức dùng trong phạm vi giả định** và cần sửa theo quy trình thật: UoM, value/price differences, partial returns, consignment, free goods, item completion, price control, non-valuated receipts, delivery-related billing rules và stock transfers. Đặc biệt **AR open balance** không bằng tổng invoice gross nếu đã có thanh toán, credit memo hoặc clearing.

### 11.2. Không nhân số lượng khi join tài liệu 1–n

Ví dụ một SO item 100 EA có **2 deliveries**, mỗi delivery có **2 batch splits**, và mỗi delivery có một FI posting. Nếu query join toàn bộ SO→delivery→batch→invoice→FI lines rồi SUM `delivery quantity`, một delivery 60 EA có thể bị tính thành 120 chỉ vì join ra hai batch rows, hoặc nhân thêm bởi các dòng FI thuế/doanh thu.

Cách xử lý:

1. Xác định **grain** theo phép kiểm: SO item, delivery item, batch item, material document item, billing item hoặc FI journal line.
2. Tổng hợp **độc lập** ở grain của từng nguồn theo business identity và trạng thái có hiệu lực.
3. Join bằng **reference document/item/currency/UoM/plant/period** đã được xác nhận và quản lý các quan hệ 1-n.
4. Kiểm number of rows và duplicates trước/sau join, đặc biệt với returns/reversals.
5. Chỉ so tổng sau khi chứng minh scope tương đương; giữ transaction-level detail để drill down.

### 11.3. Bộ bằng chứng và giao dịch tham khảo

| Phân hệ | Bằng chứng tối thiểu | Ví dụ giao dịch/ứng dụng |
| --- | --- | --- |
| SD sales | SO number/item, quantity, item status, schedule/confirmation, pricing | VA03 hoặc Fiori sales order apps |
| SD delivery | Delivery number/item, quantity, picked/PGI status, batch/plant/SLoc | VL03N hoặc delivery apps |
| SD billing | Billing doc/item, account transfer status, quantity/amount/tax | VF03 hoặc billing apps |
| MM purchase | PO history, GR/IR, order unit/price, GR references | ME23N và PO history |
| MM inventory | Material document, movement, reversal, stock type/quantity | MIGO display/MB51/MMBE hoặc Fiori equivalents |
| FI/CO | Accounting doc, company code, ledger, period, G/L, AR/AP, cost object | FB03, G/L/customer/vendor line item apps |
| PP | Production order, confirmations, GI/GR, order cost/status | CO03, goods movement/order cost reporting |
| QM | Inspection lot, UD, stock posting quantity | QA03/QA32/QA11 tùy quyền |
| EWM/WM | Warehouse task/transfer order, HU/bin, delivery, queue | /SCWM/MON và warehouse monitoring apps |
| Interface | Source event ID, delivery payload hash/version, retries, messages, mapping | Middleware dashboard, IDoc/API/queue logs phù hợp |

**Tcode là tham khảo, không phải đảm bảo giao dịch khả dụng** trên mọi SAP release. Lưu **ảnh và export dữ liệu** có company/plant/client/period cùng số chứng từ; che dữ liệu thực nhạy cảm nếu dùng trong tài liệu đào tạo. Đừng chỉ chụp toast “Document saved”.

### 11.4. Mẫu kết luận PASS / FAIL / BLOCKED

- **PASS:** tất cả expected assertions về quantity, posting, references, trạng thái và quyền đã được xác minh; không có duplicate/unexplained differences.
- **FAIL:** có sai lệch xác nhận được từ dữ liệu thực, kèm reproduction steps, số liệu kỳ vọng/thực tế và evidence.
- **BLOCKED:** thiếu master/config/permission/integration environment nên không thực thi được đầy đủ; không ép thành PASS khi chưa có bằng chứng.
- **PASS_WITH_APPROVED_EXCEPTION:** chỉ dùng nếu quy trình UAT cho phép, ghi owner, lý do, mức độ ảnh hưởng, ngày cam kết xử lý và người duyệt; không áp dụng cho lỗi duplicate financial posting nghiêm trọng nếu chưa có quyết định rủi ro hợp lệ.

Một defect nên ghi **defect ID, test case ID, environment/build, các business keys, steps, expected/actual, FI impact, severity, owner, root cause, fix evidence và regression coverage**. Sau sửa, chạy lại kịch bản gây lỗi **và luồng chuẩn liên quan**; không chỉ kiểm lỗi đã biến mất ở màn hình.

## 12. Bài tập tự kiểm tra

Hai bài dưới đây là **hai tình huống độc lập**; không cộng số liệu giữa chúng.

### Đề bài A — giao từng phần và gửi trùng

Một SO đặt **100 EA**, theo chính sách chỉ được billing theo các delivery đã PGI. Giá bán **400.000 VND/EA**, VAT giả định **10%**, giá vốn **250.000 VND/EA**. Đợt 1 PGI và billing thành công **45 EA**; đợt 2 PGI và billing thành công **30 EA**; chưa có sự kiện nào cho **25 EA** còn lại. Middleware phát lại đúng event của đợt 1, cùng identity và payload.

Câu hỏi:

1. Tổng effective PGI và SO open quantity hiện tại là bao nhiêu?
2. Tính revenue net, VAT, AR gross trước thanh toán và COGS của hai đợt thành công.
3. Sau replay đợt 1, tổng PGI và billing được phép thay đổi không? Điều gì là bằng chứng chống duplicate?
4. Nếu một delivery item 45 EA được chia hai batch 20+25, hệ thống nên tính thêm bao nhiêu EA?
5. Một invoice 100 EA được tạo do lấy quantity gốc của SO thay vì quantity PGI: sai lệch so với lượng hợp lệ là bao nhiêu EA và giá trị AR gross sai tăng bao nhiêu theo giả định?

### Đề bài B — nhận từng phần và replay

Một PO đặt **200 kg**, nhà kho nhận **120 kg** ở event R1, sau đó nhận hợp lệ **50 kg** ở event R2; middleware phát lại **cùng R2**. Không có return, không có receipt khác, không có overdelivery được phê duyệt. Giá vật tư giả định **80.000 VND/kg**, hàng tồn kho được định giá tại GR. Supplier invoice đã post cho **120 kg** đúng giá; không có invoice cho phần còn lại. Bỏ qua thuế và price differences trong bài B.

Câu hỏi:

1. Lượng thực nhận có hiệu lực, lượng PO còn chưa nhận và stock tăng là bao nhiêu?
2. Nếu replay R2 bị post như receipt mới, hệ thống sẽ hiển thị lượng nhận bao nhiêu và chênh so với thực tế bao nhiêu?
3. GR/IR còn chờ invoice theo dữ kiện là bao nhiêu VND?
4. Tìm ít nhất bốn nguồn bằng chứng phân biệt R2 hợp lệ với replay R2.

### Đáp án tự đối chiếu

**Bài A:**

1. Effective PGI = **45 + 30 = 75 EA**. Open quantity = **100 − 75 = 25 EA** theo giả định.
2. Revenue net = **75 × 400.000 = 30.000.000 VND**; VAT = **3.000.000 VND**; AR gross = **33.000.000 VND**; COGS = **75 × 250.000 = 18.750.000 VND**. Các giá trị phải đối chiếu với billing/FI và material postings.
3. **Không**. Replay cùng event phải có **0 effect bổ sung**; xác minh external event ID mapping, số PGI material documents, billing document references, FI documents và interface/retry log.
4. **0 EA bổ sung**. Hai batch components 20+25 chính là **45 EA** của delivery item, không phải lượng thêm ngoài 45.
5. Invoice đúng theo PGI hiện có là **75 EA**. Nếu invoice sai **100 EA** thì vượt **25 EA**; revenue net tăng giả **25 × 400.000 = 10.000.000 VND**, VAT tăng giả **1.000.000 VND**, AR gross tăng giả **11.000.000 VND**.

**Bài B:**

1. GR hiệu lực **120 + 50 = 170 kg**; PO còn chưa nhận **200 − 170 = 30 kg**; stock tăng **170 kg** theo giả định.
2. Nếu ghi duplicate R2, GR hệ thống thành **220 kg**, vượt thực nhận **50 kg**, đồng thời vượt PO gốc **20 kg**; điều này là lỗi test dù một tolerance/customizing nào đó cho phép tạo chứng từ. Chứng từ sai phải được xử lý theo quy trình đảo/điều chỉnh có kiểm soát.
3. Invoice đã xử lý cho 120 kg; phần GR 50 kg chưa invoice có giá trị trước thuế giả định **50 × 80.000 = 4.000.000 VND** tại GR/IR (nếu không có accounting variance/movement khác).
4. Kiểm **PO item/history**, **material document number/item** cho hai receipt hợp lệ, **source event ID và payload/correlation ID** của R2, **integration queue/retry status**, và **FI inventory/GR-IR deltas**. Chỉ một R2 hợp lệ có reference tạo effect; replay không làm thay quantity/value.

## 13. Checklist nghiệm thu bộ kiểm thử

- **Mục tiêu:** mỗi case ghi business rule, sản phẩm SAP, phiên bản/cấu hình, phạm vi plant/company code và lý do test biến thể?
- **Dữ liệu chuẩn:** SO/PO/production order, stock, UoM, prices, taxes, batch, partners, FI periods và quyền có thể tái lập?
- **Luồng chuẩn:** đã có bằng chứng item-level đi hết nguồn → document flow → posting → kế toán?
- **Giao từng phần:** đã test nhiều delivery/GR/confirmation, lượng open ở từng mốc, status, không giao/nhận trùng?
- **Repeated events:** phân biệt event mới và retry cùng ID, xử lý timeout, concurrent processing, out-of-order và payload conflict?
- **Reversal:** kiểm cancel/return/credit memo, reversal references, inventory/COGS/AR/AP/GR-IR và kỳ hạch toán?
- **Warehouse/QM:** nếu áp dụng, đã tách WT/TO, stock types, inspection lot/UD và material posting?
- **Đối chiếu:** quantity, base UoM, price unit, FI/CO amounts, tax và cost object được đối chiếu cùng kỳ, cùng pháp nhân?
- **Evidence:** lưu doc numbers, source IDs, timestamps, screenshots/exports, actual results và test run/build?
- **Defect và hồi quy:** mọi FAIL/BLOCKED có owner; fix được kiểm bằng các case gây lỗi và cả luồng chuẩn; không tự nhận PASS khi chưa xác minh?

**Tiêu chí hoàn thành bài học:** từ một nhu cầu nghiệp vụ, người học có thể thiết kế **luồng chuẩn và ít nhất hai biến thể giao từng phần/xử lý nhiều lần**, tính được **cumulative/open quantities**, phân biệt **giao dịch mới hợp lệ với replay**, và chứng minh bằng **chứng từ SAP liên phân hệ cùng FI/CO** rằng không có giao dịch bị bỏ, nhân đôi hoặc ghi sai kỳ.

