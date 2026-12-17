# Đối chiếu luồng MM đến FI qua nhận hàng, hóa đơn và thanh toán

## 1. Mục tiêu và phạm vi

Trong quy trình mua hàng trên SAP, **tạo đơn mua hàng (PO)**, **nhận hàng (goods receipt — GR)**, **ghi nhận hóa đơn (invoice receipt — IR)** và **thanh toán (payment)** là những sự kiện khác nhau. Mỗi sự kiện có chứng từ, thời điểm và ảnh hưởng đến kế toán riêng. Một đơn hàng đã nhận đủ chưa chắc đã có hóa đơn; một hóa đơn đã ghi sổ chưa chắc đã thanh toán; và số dư **GR/IR** có thể tồn tại vì chênh lệch thời điểm, số lượng, giá hoặc khóa đối chiếu.

Bài thuộc chương **Tích hợp liên phân hệ** của module **SAP_FUNCTIONAL**, kết nối nghiệp vụ MM với kho, công nợ phải trả FI-AP, kế toán tổng hợp FI-GL và kiểm soát chi phí khi có chênh lệch. Kết thúc bài, người học có thể:

1. Vẽ được luồng PO → GR → IR → payment và xác định chứng từ logistics/FI phát sinh.
2. Giải thích biến động **Inventory, GR/IR clearing, Input VAT, Vendor/AP, Bank/bank clearing** tại mỗi bước.
3. Đối chiếu các lần nhận hàng và hóa đơn **từng phần**, số dư theo ngày và theo kỳ.
4. Nhận diện **lệch số lượng, lệch giá, hóa đơn chưa post, thanh toán chưa clear, lệch kỳ** bằng dữ liệu thực.
5. Truy từ PO item qua material document, logistics invoice, FI accounting document và clearing document trước khi quyết định điều chỉnh.

Phạm vi chính là **mua nguyên vật liệu tồn kho có định giá**, không có account assignment trực tiếp vào cost center/project; GR và hóa đơn đều được post hợp lệ. Kết quả thật có thể khác theo price control, account determination, thuế, tỷ giá, điều kiện giá, thiết kế invoice verification và quy trình ngân hàng. Các tên giao dịch như `ME23N`, `MIGO`, `MIRO`, `FB03`, `FBL1N`, `FAGLL03`, `F110` và `F-53` chỉ là gợi ý nhận diện chức năng; môi trường SAP S/4HANA, SAP ERP hoặc Fiori có thể dùng màn hình và quyền khác nhau. Mã và dữ liệu ở bài này **đều là mô phỏng**.

## 2. Sơ đồ chứng từ MM–FI trong quy trình mua hàng

| Chặng | Sự kiện | Chứng từ và bằng chứng | Ảnh hưởng FI điển hình trong ví dụ |
|---|---|---|---|
| **PO** | Purchasing đặt hàng theo giá, lượng, lịch giao và nhà cung cấp | PO header/item, điều kiện giá, delivery schedule, PO history | Chưa ghi nợ tồn kho hay phải trả nhà cung cấp chỉ từ việc tạo PO |
| **Goods receipt** | Kho nhận hàng cho PO, post movement `101` | Material document, stock change, PO history; có thể có accounting document | **Nợ Inventory / Có GR/IR** khi GR có định giá |
| **Invoice receipt** | AP/Invoice Verification nhận và post hóa đơn | Logistics invoice, PO/GR reference, trạng thái kiểm invoice và accounting document | **Nợ GR/IR, Nợ Input VAT / Có Vendor/AP**, cùng price difference nếu có |
| **Payment** | AP/Treasury thanh toán hóa đơn đã duyệt | Payment document, vendor clearing document, payment medium, bank reference | **Nợ Vendor/AP / Có Bank hoặc Bank clearing** |

**PO** chủ yếu ghi nhận cam kết mua; một số doanh nghiệp còn theo dõi commitment/budget control riêng. **GR** ghi nhận đã nhận vật tư và tác động tồn kho; **IR** ghi nhận công nợ nhà cung cấp; **payment** xử lý công nợ và ngân hàng. Không xem *invoice posted* đồng nghĩa *invoice paid*, hay *goods receipt posted* đồng nghĩa *invoice received*.

```mermaid
flowchart LR
    A[PO trong MM] --> B[GR 101 và material document]
    B --> C[FI: Nợ Inventory / Có GR-IR]
    B --> D[PO history]
    D --> E[Invoice Verification: IR]
    E --> F[FI: Nợ GR-IR + Tax / Có Vendor AP]
    F --> G[Vendor open item]
    G --> H[Payment và clearing]
    H --> I[FI: Nợ AP / Có Bank hoặc Bank clearing]
    I --> J[Đối chiếu bank statement]
```

**Three-way match** thường là đối chiếu **PO, GR và invoice**. Tuy nhiên, việc sử dụng **GR-based invoice verification**, quantity/price tolerance, payment block và workflow có thể khiến invoice được **park**, không thể post, được post nhưng **blocked for payment**, hoặc được cho phép post. Không suy kết quả hạch toán chỉ từ PDF hóa đơn hoặc một trạng thái cảnh báo trong logistics.

## 3. Dữ liệu thực hành xuyên suốt

Doanh nghiệp giả định mua một nguyên vật liệu tại plant `P100`, nhận hàng thành **hai đợt 60/40 EA**. Tiền tệ chứng từ và ghi sổ đều là VND, không có chuyển đổi ngoại tệ, phí mua, giảm giá, trả hàng, scrap, tiêu hao hoặc giao dịch kho khác. Giá trị nhập kho trong bài trùng với đơn giá PO; không có chênh lệch định giá ở luồng chuẩn.

| Thuộc tính | Dữ liệu giả lập |
|---|---|
| Company code / plant / storage location | `1000` / `P100` / `RM01` |
| Purchasing organization / group | `P010` / `G01` |
| Vendor | `SUP-010` |
| PO / item | `4500007821` / `10` |
| Material / đơn vị | `RM-BEAR-01` / `EA` |
| PO quantity | `100 EA` |
| Giá thuần theo PO | `100.000 VND/EA` |
| Giá trị thuần PO | **10.000.000 VND** |
| Thuế đầu vào trong bài tập | **10% giá thuần**, giả định được khấu trừ đầy đủ |
| Tổng giá trị invoice gross dự kiến | **11.000.000 VND** |
| Stock đầu kỳ của vật tư tại location này | `0 EA` |
| Invoice verification | Giả định hóa đơn khớp với receipt của từng đợt |
| Kỳ kế toán | Tháng 11/2026, đều là ngày hạch toán hợp lệ |

**Lưu ý:** thuế 10% được đưa ra **chỉ để tính bút toán mô phỏng**, không phải khẳng định mức thuế áp dụng cho một mặt hàng hoặc hóa đơn thực tế ở Việt Nam. Tax code, tính được khấu trừ hay không, phí và thời điểm kê khai phải lấy từ nghiệp vụ đã được duyệt và quy định hiện hành.

| Ngày posting | Sự kiện | Qty | Net (VND) | Input tax (VND) | Gross (VND) |
|---|---|---:|---:|---:|---:|
| 02/11/2026 | Tạo PO `4500007821/10` | 100 EA | 10.000.000 (đơn hàng) | — | — |
| 03/11/2026 | GR1 `101` | **60 EA** | 6.000.000 | — | — |
| 05/11/2026 | IR1 cho 60 EA | 60 EA | 6.000.000 | 600.000 | **6.600.000** |
| 09/11/2026 | Payment1 | — | — | — | **6.600.000** |
| 12/11/2026 | GR2 `101` | **40 EA** | 4.000.000 | — | — |
| 14/11/2026 | IR2 cho 40 EA | 40 EA | 4.000.000 | 400.000 | **4.400.000** |
| 18/11/2026 | Payment2 | — | — | — | **4.400.000** |

Để thực hành truy vết, sử dụng các ID hoàn toàn **minh họa**:

| Sự kiện | Chứng từ logistics | Chứng từ FI |
|---|---|---|
| GR1, 60 EA | Material document `5000011601` / năm 2026 / item 1 | `5100011601` |
| IR1 | Logistics invoice `5100081601` / 2026 | `5200011601` |
| Payment1 | — | Payment/clearing `2000011601` |
| GR2, 40 EA | Material document `5000011640` / năm 2026 / item 1 | `5100011640` |
| IR2 | Logistics invoice `5100081640` / 2026 | `5200011640` |
| Payment2 | — | Payment/clearing `2000011640` |

Trên hệ thống thật, **số material document, số logistics invoice và số FI accounting document thuộc những đối tượng và dải số khác nhau**. Không dò quan hệ bằng cách đoán đuôi số. Cần kiểm document flow/reference, company code, fiscal year, item, vendor và currency.

## 4. Bút toán thực hành từ GR đến payment

### 4.1. Tạo PO — chưa có phát sinh inventory/AP

```text
PO qty        = 100 EA
PO unit price = 100.000 VND/EA
PO net        = 100 × 100.000 = 10.000.000 VND

Ngay khi tạo PO:
Inventory delta = 0
GR/IR delta     = 0
Vendor/AP delta = 0
Bank delta      = 0
```

PO là căn cứ mua hàng, không tự làm kho tăng 100 EA hay tự ghi AP bằng tổng tiền dự kiến. Trong mô hình có commitments/budget control, cần phân biệt số cam kết quản trị với nợ phải trả trên FI.

### 4.2. GR1 — nhận 60 EA

Kho post GR `101` theo PO, **valuated goods receipt** như giả định. Bút toán khái niệm:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Inventory — nguyên vật liệu | **6.000.000** | — |
| GR/IR clearing | — | **6.000.000** |
| **Tổng** | **6.000.000** | **6.000.000** |

Stock tăng lên **60 EA**. GR/IR có **dư Có 6.000.000 VND** do đã nhận hàng nhưng chưa có invoice tương ứng. **AP vẫn chưa phát sinh** trong mô hình này.

### 4.3. IR1 — hóa đơn của 60 EA

Vì invoice đã được xác nhận đúng số lượng và giá, logistics invoice được post với gross 6.600.000 VND:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| GR/IR clearing | **6.000.000** | — |
| Input VAT (giả định khấu trừ được) | **600.000** | — |
| Vendor/AP — `SUP-010` | — | **6.600.000** |
| **Tổng** | **6.600.000** | **6.600.000** |

Kho vẫn có **60 EA**. Riêng phần GR1/IR1, GR/IR có **Có 6 triệu từ GR** và **Nợ 6 triệu từ IR** nên **số dư đại số bằng 0**. Vendor subledger xuất hiện **open item 6.600.000 VND**. *Số dư tài khoản bằng 0* chưa đủ chứng minh **mọi open item GR/IR đã được clear đúng cặp**, nếu hệ thống theo dõi và clearing ở cấp dòng.

### 4.4. Payment1 — thanh toán invoice 1

Mô hình đơn giản thanh toán trực tiếp từ Bank:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Vendor/AP — `SUP-010` | **6.600.000** | — |
| Bank | — | **6.600.000** |
| **Tổng** | **6.600.000** | **6.600.000** |

Nếu payment **đã post và đã clear đúng invoice**, công nợ invoice 1 về **0**. Không ghi giảm stock hay tăng GR/IR khi thanh toán. Với cấu hình **bank clearing account**, payment có thể Có tài khoản trung gian trước và bank statement sau đó mới giảm tài khoản ngân hàng chính; đây là **hai chặng hạch toán của cùng một dòng tiền**, không phải hai lần chi.

### 4.5. GR2, IR2 và Payment2

| Nghiệp vụ | Nợ | Có |
|---|---|---|
| GR2, 40 EA | Inventory **4.000.000** | GR/IR **4.000.000** |
| IR2, 40 EA | GR/IR **4.000.000** + Input VAT **400.000** | Vendor/AP **4.400.000** |
| Payment2 | Vendor/AP **4.400.000** | Bank **4.400.000** |

Kiểm chéo:

```text
Goods received total    = 60 + 40 = 100 EA
GR value total          = 6.000.000 + 4.000.000 = 10.000.000 VND
IR net value total      = 6.000.000 + 4.000.000 = 10.000.000 VND
Input tax total         =   600.000 +   400.000 =  1.000.000 VND
Vendor gross AP total   = 6.600.000 + 4.400.000 = 11.000.000 VND
Paid total              = 6.600.000 + 4.400.000 = 11.000.000 VND
```

### 4.6. Số dư sau từng mốc

Bảng này đo **biến động do riêng PO** và giả định không có giao dịch khác. "AP còn mở" là tổng tiền invoice đã post nhưng chưa được thanh toán/clear; "Bank đã chi" là lượng tiền đã thanh toán lũy kế, luôn ghi số dương để dễ đọc.

| Sau sự kiện | Stock tăng (EA) | Inventory tăng (VND) | GR/IR còn dư | AP còn mở (VND) | Input VAT lũy kế (VND) | Bank chi lũy kế (VND) |
|---|---:|---:|---|---:|---:|---:|
| Tạo PO | 0 | 0 | 0 | 0 | 0 | 0 |
| GR1 | **60** | **6.000.000** | **Có 6.000.000** | 0 | 0 | 0 |
| IR1 | 60 | 6.000.000 | **0** | **6.600.000** | 600.000 | 0 |
| Payment1 | 60 | 6.000.000 | 0 | **0** | 600.000 | **6.600.000** |
| GR2 | **100** | **10.000.000** | **Có 4.000.000** | 0 | 600.000 | 6.600.000 |
| IR2 | 100 | 10.000.000 | **0** | **4.400.000** | **1.000.000** | 6.600.000 |
| Payment2 | **100** | **10.000.000** | **0** | **0** | **1.000.000** | **11.000.000** |

**Giải thích chênh lệch 11 triệu và 10 triệu:** doanh nghiệp chi **11.000.000 VND** gồm **giá hàng 10.000.000** và **input VAT 1.000.000** trong giả định. Tăng giá trị nguyên vật liệu chỉ **10.000.000 VND**. Không lấy toàn bộ **gross invoice** làm giá trị vật tư tồn kho khi phần thuế được hạch toán riêng; với thuế không được khấu trừ, nguyên tắc định giá có thể khác.

## 5. Truy vết các chứng từ và khóa đối chiếu

### 5.1. Từ PO sang nhận hàng và ghi nhận giá trị

Mở lịch sử PO `4500007821/10` (ví dụ từ chức năng hiển thị PO), kiểm **ordered qty 100 EA**, hai lần nhận **60/40**, material/plant/storage location, movement `101`, ngày hạch toán và các dòng reversal/return nếu có.

Mỗi GR cần đối chiếu:

1. **Material document number + year + item** và PO/item tham chiếu.
2. **Movement type, posted qty, UoM, storage location, stock type, posting date**, có bị hủy bằng movement/reversal liên quan hay không.
3. **FI accounting document + company code + fiscal year**, kiểm giá trị debit Inventory/credit GR/IR.
4. **PO history** đã thể hiện đúng số lượng receipt chưa, có posting error hoặc đối tượng khác cùng PO được cộng lẫn không.

Với dữ liệu case, net received = 60 + 40 = **100 EA**, chưa có return/reversal nên stock tăng đúng **100 EA**. Trong môi trường thực, có thể phải trừ hàng trả, reversal và đối chiếu stock từng batch/location; không đếm gross tất cả dòng movement cùng chiều.

### 5.2. Từ invoice logistics sang FI-AP

Kiểm riêng **logistics invoice document**, **FI accounting document**, **vendor subledger item** và **trạng thái invoice**. Đối chiếu invoice line với PO/item hoặc GR reference, invoice quantity, net, tax code/amount, currency, tolerance và payment block. Một invoice **parked** khác invoice **posted**; invoice **posted nhưng blocked for payment** có thể đã phát sinh AP nhưng chưa đủ điều kiện thanh toán.

**Không dùng PO number làm khóa duy nhất** vì một PO có nhiều items; một item có thể nhiều GR, IR và credit memos. Một số hệ thống lưu data qua `EKKO/EKPO/EKBE`, material document và `BKPF/BSEG/ACDOCA` tùy kiến trúc/phiên bản. Nên đọc ứng dụng/document flow trước khi đối chiếu kỹ thuật.

### 5.3. GR/IR, vendor open items và ngân hàng

Đối chiếu GR/IR bằng **debit/credit, PO item, reference/assignment, company code, fiscal period và currency**. Không cộng tất cả item khác nhau để kết luận đã khớp. Một GR/IR balance net bằng 0 có thể vẫn cần kiểm **clearing status ở cấp line item** theo thiết kế quản lý account.

Ở vendor/AP, kiểm **company code + vendor**, invoice reference, số gross, due date, **open/cleared status**, clearing document/date. Một payment proposal hoặc thông báo ngân hàng ngoài SAP chưa chứng minh hóa đơn được **clear**; phải thấy payment đã post và nối đúng invoice. Nếu sử dụng bank clearing, đối chiếu thêm **bank statement**, ngày giá trị/ngày hạch toán và trạng thái khoản trung gian.

| Sự kiện | Khóa xác minh | Kết quả cần chứng minh |
|---|---|---|
| PO | PO number + item | Đúng material, vendor, price, quantity, company context |
| GR | Material document + year + item; PO reference | Hàng đã nhận và stock thật thay đổi đúng |
| FI từ GR | Accounting document + fiscal year + company code | Inventory debit / GR/IR credit đúng số |
| IR | Logistics invoice + year + item, PO/GR reference | Invoice đã post, quantity/price/tax đúng |
| FI từ IR | Accounting document + fiscal year + company code | GR/IR debit và AP credit đúng số |
| Payment | Payment document + clearing document/date + bank reference | Đúng vendor/invoice; AP được clear, ngân hàng được đối chiếu |

## 6. Các ca sai lệch độc lập cần chẩn đoán

Các ca A–D dưới đây **khởi đầu từ dữ liệu và mốc riêng nêu trong từng ca**, không cộng lỗi của một ca sang ca khác. Điều kiện VAT 10% và giá PO 100.000 VND/EA vẫn là giả định để kiểm số học.

### Ca A — GR mới 60 EA nhưng vendor gửi invoice 100 EA

Quay về **ngay sau GR1** và **trước khi post IR1**. PO đặt 100 EA, kho mới thực nhận **60 EA**, nhưng nhà cung cấp gửi invoice cho **100 EA**.

```text
GR đã post:                    60 EA × 100.000 = 6.000.000 VND
Invoice vendor gửi:           100 EA × 100.000 = 10.000.000 VND
Qty chưa GR:                  100 - 60 = 40 EA
Giá trị thuần chưa có GR:     40 × 100.000 = 4.000.000 VND
Thuế 10% tương ứng:           400.000 VND
Gross gap so với đã nhận:    4.400.000 VND
```

Phải kiểm **GR-based IV, tolerance, trạng thái invoice và PO history**. Nếu invoice chỉ nhận ở ngoài hoặc đang **parked/chưa post**, **không thể khẳng định FI có AP 11 triệu**. Nếu trong một cấu hình khác invoice **được phép post** cho 100 EA dù chỉ có GR 60 EA, bút toán và open GR/IR có thể xuất hiện lệch; theo giả định đơn giản cùng đơn giá và không có receipt khác, GR/IR có thể **dư Nợ 4.000.000 VND**. Hạch toán thực phải lấy từ FI document, không được áp suy luận này lên mọi cấu hình.

Hành động đúng là xác minh hàng 40 EA còn lại **đã đến nhưng chưa được post GR**, hay **vendor lập hóa đơn sai/sớm**, rồi xử lý theo quy trình có chứng từ. **Không tạo GR 40 EA khi chưa nhận hàng** và không ép điều kiện dung sai chỉ để thanh toán cho đủ invoice.

### Ca B — Đúng 60 EA nhưng invoice đơn giá 105.000 VND

Quay lại thời điểm GR1 **60 EA, giá PO 100.000 VND/EA**, chưa có IR. Nhà cung cấp lập invoice cho đúng 60 EA nhưng giá **105.000 VND/EA**. Giả định invoice đã qua bước kiểm tolerance/phê duyệt và được **post**:

| Chỉ tiêu | PO/GR | Invoice | Chênh lệch |
|---|---:|---:|---:|
| Quantity | 60 EA | 60 EA | 0 |
| Unit price | 100.000 | 105.000 | **+5.000** |
| Net value (VND) | 6.000.000 | 6.300.000 | **+300.000** |
| Input VAT 10% (VND) | 600.000 (tham chiếu) | 630.000 | +30.000 |
| Gross value (VND) | 6.600.000 (tham chiếu) | **6.930.000** | **+330.000** |

Ví dụ cân bút toán: **Nợ GR/IR 6.000.000 + Nợ price difference hoặc inventory adjustment 300.000 + Nợ Input VAT 630.000 = Có Vendor/AP 6.930.000**. **Tài khoản nhận 300.000 VND không cố định**: có thể vào tài khoản chênh lệch giá hoặc điều chỉnh giá trị inventory tùy standard/moving average price, stock coverage và account determination. Không lấy chênh lệch gross 330.000 làm **price variance thuần** 300.000.

Truy PO conditions, unit price/price unit, material price control, tax code, exchange rate (nếu có), invoice price tolerance và payment block. Nếu có tranh chấp giá, xử lý approval, credit memo hoặc chứng từ điều chỉnh hợp lệ; không sửa giá PO sau khi post để che lịch sử.

### Ca C — Invoice đã post, thanh toán còn thiếu

Quay về sau IR1 trong luồng chuẩn: stock **60 EA**, GR/IR phần GR1/IR1 net **0**, vendor/AP **Có 6.600.000 VND**. Nếu chưa payment thì vendor open **6.600.000 VND** dù GR/IR đã khớp.

Giả sử payment mới thực trả **6.000.000 VND**, không có discount, withholding tax hay phí cấn trừ:

```text
Invoice gross AP = 6.600.000 VND
Payment posted   = 6.000.000 VND
Chưa thanh toán  =   600.000 VND
```

Giá trị nợ kinh tế còn **600.000 VND**, nhưng dòng FI có thể được thể hiện theo **partial payment** (invoice gốc vẫn open cùng dòng thanh toán) hoặc **residual item** (invoice gốc cleared, mở item mới 600.000) tùy thao tác. Do đó phải kiểm **clearing document, open item, reason code, vendor reconciliation account và payment reference**; không kết luận sai chỉ vì invoice gốc vẫn xuất hiện là open.

Nếu bên vendor báo nhận đủ 6,6 triệu nhưng SAP còn open, kiểm payment file/bank statement, posted payment, account, company code và trường invoice reference. Không dùng manual clearing sai dòng để xóa aging.

### Ca D — GR và invoice thuộc hai kỳ kế toán

**Ca riêng:** GR **60 EA** được post ngày **30/11/2026**, invoice tương ứng được post **02/12/2026**, thanh toán **05/12/2026**.

| Mốc | Inventory tăng lũy kế | GR/IR | AP open | Diễn giải |
|---|---:|---|---:|---|
| Sau GR 30/11 | 6.000.000 | **Có 6.000.000** | 0 | Nhận hàng trước hóa đơn |
| Sau IR 02/12 | 6.000.000 | 0 | **6.600.000** | Hạch toán invoice và input VAT 600.000 |
| Sau payment 05/12 | 6.000.000 | 0 | 0 | Invoice đã được thanh toán/clear hợp lệ |

Số dư Có **GR/IR 6.000.000 VND** tại **30/11** có thể hoàn toàn hợp lệ do cutoff. Hãy đối chiếu **document date, posting date, entry timestamp, fiscal period**, trạng thái kỳ và thời điểm nhận invoice; không backdate khi thiếu bằng chứng hoặc kỳ đã đóng để ép tài khoản về 0.

### Ca E — GR/IR tổng bằng 0 nhưng PO item vẫn lệch

Giả định một PO có **item 10** GR/IR **Có 4.000.000 VND**, còn **item 20** GR/IR **Nợ 4.000.000 VND**. Tổng G/L có thể hiển thị **0**, nhưng hai khoản này không tự khớp vì thuộc các item/nguồn giao dịch khác nhau.

Kiểm **company code, account, PO number/item, assignment/reference, currency, posting period, reversal và clearing document**. Chỉ kết luận đã khớp khi từng nhóm chứng từ hợp lệ được giải thích và open-item clearing phù hợp, không dùng bút toán bù ngang giữa các item để làm bằng số dư.

### Ca F — Cơ chế doanh nghiệp khác mô hình bài tập

| Điều kiện thực tế | Điểm khác cần giải thích |
|---|---|
| Standard price hoặc moving average price | Chênh lệch giá có thể đi vào inventory/price difference account theo thiết kế |
| PO account assignment vào cost center, project, asset | Debit đối ứng GR/IR có thể vào expense/asset/cost object, không phải inventory |
| Non-valuated GR, service entry sheet, đặc thù movement | Thời điểm ghi giá trị FI khác luồng GR `101` có định giá |
| Credit memo, return, reversal `102` hoặc invoice cancellation | Cần trừ/đối chiếu reverse, không cộng mọi chứng từ theo gross |
| Non-deductible tax, withholding, delivery costs | Giá trị stock/expense, VAT và AP khác cách tách 10% giản lược |
| Mua bán ngoại tệ | Exchange difference phát sinh khi GR/IR/payment, phải xét currency và rate |
| Bank clearing/house bank subaccount | Payment và bank statement có thể ghi hai bước với chứng từ clearing riêng |
| Open-item-managed GR/IR | Balance net 0 có thể khác trạng thái từng line đã được cleared |

## 7. Quy trình chẩn đoán nguyên nhân gốc

Khi báo cáo “MM đúng mà FI lệch”, trước tiên chốt cùng **company code, PO/item, vendor, currency, posting date/kỳ**. Sau đó xác định điểm đứt trong chuỗi:

```mermaid
flowchart TD
    A[Lệch MM - FI] --> B{Cùng khóa và kỳ?}
    B -- Không --> C[Chuẩn hóa bộ lọc, document status, currency]
    B -- Có --> D{GR 101 và stock đúng?}
    D -- Không --> E[Truy nhận hàng, reversal, batch, location]
    D -- Có --> F{FI document từ GR đúng amount?}
    F -- Không --> G[Kiểm valuation, account determination, lỗi posting]
    F -- Có --> H{IR đã post, đúng qty, price, tax?}
    H -- Không --> I[Kiểm invoice status, GR-based IV, tolerance]
    H -- Có --> J{AP open và payment clearing đúng?}
    J -- Không --> K[Truy vendor item, clearing, payment, bank statement]
    J -- Có --> L[Đối chiếu GR-IR, AP, stock, tax, bank theo kỳ]
    C --> L
    E --> L
    G --> L
    I --> L
    K --> L
```

**Bốn nguyên tắc chẩn đoán:**

1. **Phạm vi giống nhau:** báo cáo PO item không so trực tiếp với tổng account cả company code; chọn cùng posting period, currency, đối tượng và cách loại reversal.
2. **Trạng thái khác nhau:** `Parked`, `Posted`, `Blocked for payment`, `Open`, `Cleared`, `Reversed` không đồng nghĩa. Chứng từ nguồn có thể tồn tại nhưng FI chưa ghi.
3. **Số đo khác nhau:** số EA, net VND, gross VND, input tax, stock valuation và AP đều có định nghĩa khác nhau; không lấy amount gross để tính inventory khi tax được tách.
4. **Điều chỉnh phải có chứng cứ:** reverse GR, cancel invoice, credit memo, release payment block, GR/IR maintenance đều cần xác nhận nghiệp vụ, người duyệt và dấu vết trước/sau. Không dùng `MRBR` hoặc `MR11` như giải pháp mặc định chỉ để xóa chênh lệch.

## 8. Mẫu bảng đối chiếu giao việc giữa MM và FI

| Nhóm kiểm | Trường khuyến nghị | Tác dụng |
|---|---|---|
| Khóa chung | Company code, PO/item, vendor, material, plant, currency | Tránh nối nhầm hai PO hoặc invoice |
| Thời gian | Posting date, document date, entry timestamp, fiscal period | Xác định cutoff/lệch kỳ |
| Goods movement | Material document/year/item, movement type, qty, UoM, reversal ref | Xác nhận hàng và stock đã đổi |
| Invoice | Logistics invoice/year/item, PO/GR reference, net, tax, gross, status | Phân biệt hóa đơn thực post với bản nháp |
| Accounting | FI document/company code/year, G/L, debit, credit, amount | Theo dõi Inventory, GR/IR, tax và AP |
| Payment | Vendor line item, due date, payment document, clearing date, bank ref | Kiểm trả đúng và đã clearing |
| Kết luận | Root cause, evidence, owner, action, approval, recheck | Kiểm chứng và audit sau điều chỉnh |

Với dữ liệu đơn giản:

```text
Net received qty = Posted GR qty - Reversed/returned qty hợp lệ
Remaining PO qty = Ordered qty - Net received qty

Net GR/IR = Tổng debit GR/IR phù hợp - Tổng credit GR/IR phù hợp
  (theo quy ước này, âm là số dư Có)

AP outstanding về mặt kinh tế =
  Tổng AP credit hợp lệ - Tổng AP debit đã post, trừ/điều chỉnh
  theo credit memo, reversal và cách clearing thực tế
```

Các phép tính là **kiểm sơ bộ**; with overdelivery tolerance, final delivery flag, credit memo, currency conversion, returns hoặc GR/IR open-item management, cần đọc đúng document status và quy tắc hệ thống. Không coi số dư FI/GL net 0 là đủ khi PO/item hoặc vendor item vẫn unmatched.

## 9. Bài tập tự thực hành

Người học dùng dữ kiện mục 3 trên SAP sandbox hoặc bảng tính, ghi rõ tất cả số **VND, EA, posting date** và **bằng chứng chứng từ**. Những ca lệch ở mục 6 độc lập nhau.

### Bài 1 — Luồng chuẩn

1. Lập **Nợ/Có** của GR1, IR1, Payment1, GR2, IR2, Payment2 và giải thích vì sao tại bước tạo PO chưa có AP.
2. Tính snapshot **stock, inventory value, GR/IR, AP open, input tax, bank đã chi** sau từng sự kiện và kiểm tổng hai đợt.
3. Vẽ chuỗi khóa từ **PO/item → material document/year/item → FI GR → logistics invoice → FI AP → vendor open item → clearing/payment → bank statement**.
4. Giải thích tại sao **trả 11 triệu** nhưng **inventory tăng 10 triệu** theo giả định thuế của bài.

### Bài 2 — Invoice qty mismatch

Ca A: chỉ GR 60 EA nhưng invoice được vendor gửi cho 100 EA. Tính **gap EA**, **gap net**, **gap thuế** và **gap gross**. Phân biệt hướng phân tích khi invoice **chưa post** và khi invoice **đã được post** theo một cấu hình cho phép.

### Bài 3 — Invoice giá cao

Ca B: invoice 60 EA ở đơn giá 105.000 thay cho 100.000 VND/EA. Tính price difference thuần, VAT, AP gross và bút toán minh họa cân hai bên. Nêu dữ liệu cần kiểm để xác định 300.000 VND thuộc price difference hay inventory adjustment.

### Bài 4 — AP và cutoff

1. Ca C: invoice đã post 6.600.000 VND nhưng mới payment 6.000.000 VND. Phần còn thiếu là bao nhiêu? Vì sao open item có thể khác giữa **partial payment** và **residual item**?
2. Ca D: GR ngày 30/11, IR ngày 02/12, payment ngày 05/12. Tính GR/IR và AP tại cuối 30/11 và sau IR 02/12.
3. Ca E: tổng GR/IR = 0 nhưng item 10 dư Có 4 triệu, item 20 dư Nợ 4 triệu. Có thể kết luận đã cleared không? Vì sao?

### Bài 5 — Đề xuất xử lý

Nhân viên kho cho rằng PO history nhận đủ hàng, trong khi FI cho thấy số dư GR/IR khác 0. Viết một biên bản ngắn gồm **ít nhất tám trường dữ liệu chứng từ**, hai giả thuyết khác nhau và các bước kiểm chứng trước khi đề nghị reverse, credit memo hoặc xử lý GR/IR. Đưa điều kiện để kiểm tra kết quả sau khi sửa và ai phải phê duyệt.

## 10. Đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở đáp án sau khi đã tự giải bài tập</summary>

### Bài 1

- GR1: Nợ Inventory **6.000.000**, Có GR/IR **6.000.000**.
- IR1: Nợ GR/IR **6.000.000**, Nợ Input VAT **600.000**, Có Vendor/AP **6.600.000**.
- Payment1: Nợ Vendor/AP **6.600.000**, Có Bank hoặc bank clearing **6.600.000**.
- GR2: Nợ Inventory **4.000.000**, Có GR/IR **4.000.000**.
- IR2: Nợ GR/IR **4.000.000**, Nợ Input VAT **400.000**, Có Vendor/AP **4.400.000**.
- Payment2: Nợ Vendor/AP **4.400.000**, Có Bank hoặc bank clearing **4.400.000**.
- Cuối luồng: stock tăng **100 EA**, Inventory **10.000.000 VND**, Input VAT **1.000.000 VND**, GR/IR net **0**, AP outstanding **0**, Bank đã chi **11.000.000 VND** theo giả định.
- Chênh **1 triệu** là thuế được tách theo case. Không tạo AP hay tăng tồn kho từ việc tạo PO.

### Bài 2

- Qty gap **40 EA**, net gap **4.000.000 VND**, tax gap giả định **400.000 VND**, gross gap **4.400.000 VND**.
- Nếu invoice **chưa post**, không ghi AP theo dữ liệu FI của case. Nếu **đã post**, phải đọc FI lines và trạng thái block/tolerance; có thể phát sinh số dư GR/IR chưa khớp. Không tự post GR cho hàng chưa có.

### Bài 3

- Invoice net **6.300.000 VND**, Input VAT **630.000 VND**, vendor/AP gross **6.930.000 VND**.
- Giá trị chênh thuần **300.000 VND**; gross invoice cao hơn gross theo PO **330.000 VND**.
- Bút toán minh họa: Nợ GR/IR **6.000.000** + Nợ Inventory adjustment/price difference **300.000** + Nợ Input VAT **630.000** = Có AP **6.930.000**. Tài khoản nhận khoản 300.000 phụ thuộc price control, stock coverage và cấu hình.

### Bài 4

- Payment còn thiếu **6.600.000 − 6.000.000 = 600.000 VND**; partial payment có thể giữ invoice gốc open và tạo dòng thanh toán, residual payment có thể clear invoice gốc và mở item mới **600.000**.
- Tại 30/11: Inventory tăng **6.000.000**, GR/IR **Có 6.000.000**, AP **0**. Sau IR 02/12: GR/IR **0** cho phần đã khớp, AP **6.600.000**, input tax **600.000**. Payment 05/12 mới có thể clear AP.
- Với item 10/20, **không thể kết luận đã cleared**: phải bóc PO/item, account, assignment, company code, currency, period và clearing doc.

### Bài 5

Hồ sơ tối thiểu gồm PO/item, vendor, material, company code, material document/year/item, FI GR document/year, logistics invoice, FI IR document, posting date, debit/credit GR/IR, AP clearing document và owner. Giả thuyết hợp lệ gồm **invoice chưa post dù GR đã post**, **invoice sai PO/item hoặc period**, **lệch quantity/price**, **đã reverse một bên** hoặc **GR/IR net 0 nhưng open items chưa cleared**. Mọi bước sửa phải có chứng từ gốc và người phê duyệt; kết quả kiểm lại dựa vào PO history, stock, FI/GRIR, AP, bank và cùng kỳ báo cáo.

</details>

## 11. Checklist nghiệm thu MM–FI

- [ ] Xác định đúng **company code, PO/item, vendor, material, plant, currency và fiscal period**.
- [ ] Tách PO, GR, IR và payment thành **bốn sự kiện** với số chứng từ và trạng thái riêng.
- [ ] GR đã xác minh material document `101`, lượng thực nhận, stock, reversal nếu có và FI reference.
- [ ] IR đối chiếu đúng invoice **net, input tax, gross**, quantity, price, tax code và trạng thái parked/posted/blocked.
- [ ] Số dư GR/IR tính theo **PO item/reference**, kiểm line-level clearing thay vì chỉ cộng số tổng.
- [ ] Vendor/AP open và payment/clearing document tham chiếu đúng invoice; bank/bank clearing được đối chiếu.
- [ ] Inventory, input tax, price variance và delivery costs không bị trộn vào gross invoice.
- [ ] Lệch kỳ được giải thích bằng **posting date, document date, entry timestamp** và period.
- [ ] Không tạo goods receipt, invoice, credit memo hoặc bút toán clearing **không có nghiệp vụ thật** để xóa chênh lệch.
- [ ] Mỗi sai lệch có **nguyên nhân, bằng chứng nguồn, chủ sở hữu, phê duyệt và số liệu trước/sau**.

**Nguyên tắc xuyên suốt:** chỉ khi nối được **hàng thực nhận**, **giá trị FI tại GR**, **hóa đơn thực sự post**, **vendor open item** và **payment đã clearing** theo cùng PO/item và kỳ, người đối chiếu mới kết luận luồng mua hàng MM–FI nhất quán. Chênh lệch cần được giải thích bằng dữ liệu và chứng từ, không chỉ bằng một con số tổng trên màn hình.
