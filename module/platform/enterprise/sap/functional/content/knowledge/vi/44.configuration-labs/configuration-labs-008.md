# Thực hiện đóng kỳ mẫu có GR/IR, WIP, phân bổ và settlement

## 1. Mục tiêu và phạm vi phòng lab

Đóng kỳ trong SAP không chỉ là thao tác khóa quyền ghi sổ. Một doanh nghiệp sản xuất phải hoàn tất và đối chiếu **nhập hàng – hóa đơn nhà cung cấp – GR/IR**, rồi bảo đảm **nguyên liệu tiêu hao, activity costs, chi phí phân bổ**, **work in process (WIP)** và **production order settlement** được tính đúng theo kỳ. Chạy settlement khi chứng từ nguồn hoặc phân bổ chưa hoàn tất sẽ làm phát sinh kết quả tạm thời; xóa số dư GR/IR chỉ để báo cáo bằng không có thể che khoản hàng đã nhận nhưng chưa có invoice.

Bài thuộc chương **Thực hành cấu hình**, module **SAP_FUNCTIONAL**. Người học thực hành cấu hình và kiểm chứng nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Đề bài là **thực hiện một kỳ đóng sổ mẫu có GR/IR, WIP, phân bổ và settlement**.

Sau khi hoàn thành, người học phải có khả năng:

1. Chuẩn bị môi trường sandbox/QA, dữ liệu chủ, quyền ghi sổ, kỳ kế toán và tiền điều kiện của close.
2. Truy vết một **valuated goods receipt (GR)**, invoice verification và tài khoản **GR/IR**, giải thích khoản chưa invoice mà không lập chứng từ khống.
3. Tập hợp actual costs của hai production orders, chạy phân bổ từ cost center sang order và không đếm trùng chi phí nội bộ.
4. Tính **WIP cho lệnh dở dang**, **variance cho lệnh đã hoàn tất**, rồi kiểm chứng settlement và các FI/CO postings liên quan.
5. Lập lịch phụ thuộc, xử lý ngoại lệ, xác định job nào cần chạy lại sau late posting.
6. Bàn giao biên bản close với số liệu đầu vào, số chứng từ gốc, kết quả đối chiếu, log, owner và phê duyệt.

**Phạm vi giải pháp của lab:** sử dụng mô hình **Product Cost by Order** với các bước period-end kiểu truyền thống, có results analysis/WIP, variance calculation và order settlement theo cấu hình. **Event-Based Production Cost Posting, Material Ledger actual costing, Product Cost Collector** và cách tính WIP khác có thể đòi hỏi trình tự khác. Các mã và bút toán dưới đây chỉ là **dữ liệu giả định**, không tự động đúng cho mọi SAP ECC/S/4HANA release.

> Chỉ chạy trong **SAP QA/sandbox** với dữ liệu và tài khoản được phép thử. Không tự mở/khóa kỳ, sửa account determination, chạy assessment diện rộng hoặc settle orders của production. Người hướng dẫn/costing controller phải chấp thuận cấu hình và phạm vi.

## 2. Từ chứng từ mua hàng đến sản phẩm dở dang: các điểm chốt

| Khái niệm | Sự kiện nghiệp vụ / kế toán | Điều dễ nhầm |
| --- | --- | --- |
| **Purchase order (PO)** | Đặt hàng với giá, số lượng, supplier, plant | Trong luồng tiêu chuẩn, PO không phải vendor invoice đã post |
| **Goods receipt (GR)** | Nhập kho; nếu valuated GR có thể ghi tồn kho và GR/IR | PO quantity không phải toàn bộ quantity đã nhận |
| **Invoice receipt / verification (IR)** | Hóa đơn được xác minh, ghi AP/tax và xử lý GR/IR | Payment block không nhất thiết là chưa post FI |
| **GR/IR** | Clearing account giữa GR và invoice | Số dư khác 0 có thể hợp lệ vì hàng đã nhận còn chờ invoice |
| **Material issue to production** | Giảm raw material, ghi actual material cost vào order | Confirmation đã lưu không có nghĩa goods movement đã post |
| **Activity allocation** | Ghi chi phí activity từ sender cost center tới order | Không phải vendor expense mới từ bên ngoài |
| **Assessment/allocation** | Phân phối chi phí đã có tới receivers theo cycle/driver | Sender và receiver cùng tồn tại trên báo cáo nhưng không được cộng thành chi phí doanh nghiệp hai lần |
| **Production goods receipt** | Thành phẩm nhập kho, order được ghi credit theo giá định giá | GR value có thể khác actual debits của order |
| **WIP / results analysis** | Định giá sản xuất dở dang theo method và order status | Không nhất thiết bằng residual của mọi production order |
| **Variance calculation** | Phân tích chênh lệch giá thành trên order đủ điều kiện | Net residual chưa được kiểm status/config chưa phải final variance |
| **Settlement** | Kết chuyển WIP, variance hoặc cost đến receiver đúng thiết kế | Job báo completed không chứng minh từng order đã post đúng FI |
| **Period closing gate** | Quy tắc PASS/FAIL kèm evidence và owner | “Đã chạy job” không có nghĩa “đã đối chiếu” |

S/4HANA Universal Journal có thể lưu chi phí sơ cấp/thứ cấp theo kiến trúc FI/CO thống nhất, nhưng các **cost object line items, material documents và kế toán G/L** vẫn có ý nghĩa khác nhau. Không lấy một screenshot journal rồi suy rằng tất cả flow đã đúng.

## 3. Dữ liệu mẫu và các giả định kế toán

### 3.1. Hệ thống, kỳ và đối tượng

Giả sử công ty muốn đóng kỳ **P11/2026**, kết thúc ngày **30/11/2026**, tiền tệ **VND**, trong môi trường thử nghiệm. Mọi giá trị và số lượng chỉ dùng cho bộ chứng từ của bài, **không có tồn đầu kỳ hoặc phát sinh ngoài lab**. Dùng số document do hệ thống cấp khi thực hiện thật; các ID gợi nhớ bên dưới không phải SAP document numbers bắt buộc.

| Thuộc tính | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| Company code | **C100** | Sổ kế toán nguồn |
| Plant / storage location | **1100 / 0001** | Kho vật tư và thành phẩm |
| Controlling area | **A100** | Phạm vi cost centers / production orders |
| Cost center utility | **CC-UTIL** | Sender allocation có primary expense |
| Cost center sản xuất | **CC-LAB** | Nguồn activity costs |
| Raw material | **RM-100**, đơn vị **kg** | Giá trị ghi nhận cố định **50.000 VND/kg** trong bài |
| Finished good | **FG-100**, đơn vị **EA** | Giá ghi nhận FG GR giả định **85.000 VND/EA** |
| Purchase order | **PO-LAB-01**, item 10 | Mua **200 kg** RM-100 |
| Production order A | **ORD-A** | Sản xuất và nhập kho **100 EA**, đủ điều kiện tính variance |
| Production order B | **ORD-B** | Đang sản xuất **60 EA** kế hoạch, **chưa GR thành phẩm** |
| Supplier invoice | Đã invoice **180 kg** | Có 20 kg đã nhận nhưng chưa invoice |
| Kỳ / thuế | P11/2026, VAT minh họa **10%** | Không xét chênh tỷ giá và chi phí mua khác |

**Giả định bắt buộc để bài có một đáp án định lượng:** RM-100 được nhập và xuất cùng giá **50.000 VND/kg**, không price difference, không trả hàng, không scrap, không cước vận chuyển, không stock chuyển kho hoặc giao dịch khác. GR của nguyên liệu **có định giá**, invoice 180 kg cùng đơn giá, VAT được hạch toán riêng. ORD-A ghi FG GR đủ 100 EA ở giá **85.000/EA**; ORD-B chưa nhập FG, đủ điều kiện **WIP = eligible actual costs** theo results-analysis method của lab. Đơn vị không chạy actual costing của Material Ledger trong lần thực hành này.

Nếu sandbox dùng giá kiểm soát/valuation/settlement khác, cần **điều chỉnh fixture và expected postings theo cấu hình được duyệt**, không sửa tùy tiện tài khoản hoặc ép kết quả hệ thống phải bằng ví dụ.

### 3.2. Tập phát sinh có chủ đích

| Mã | Sự kiện | Số lượng / số tiền đúng | Phân hệ |
| --- | --- | --- | --- |
| E01 | GR RM-100 từ PO item 10 | **200 kg × 50.000 = 10.000.000 VND** | MM/IM → FI |
| E02 | Supplier invoice | **180 kg × 50.000 = 9.000.000 VND** trước VAT | MM-LIV → FI-AP |
| E03 | GI RM-100 tới ORD-A | **100 kg = 5.000.000 VND** | MM/PP → CO |
| E04 | GI RM-100 tới ORD-B | **20 kg = 1.000.000 VND** | MM/PP → CO |
| E05 | Actual activity tới ORD-A | **3.000.000 VND** | PP/CO |
| E06 | Actual activity tới ORD-B | **400.000 VND** | PP/CO |
| E07 | Utility expense tại CC-UTIL | **1.600.000 VND primary cost** | FI/CO |
| E08 | CO assessment CC-UTIL → ORD-A | **1.000.000 VND** | CO |
| E09 | CO assessment CC-UTIL → ORD-B | **600.000 VND** | CO |
| E10 | Production GR cho ORD-A | **100 EA × 85.000 = 8.500.000 VND** | PP/MM → FI/CO |
| E11 | Production GR cho ORD-B | **0 EA** | ORD-B dở dang |
| E12 | WIP, variance và settlement | Tính theo từng order | CO → FI/CO |

**E07 khác E08/E09:** E07 là **nguồn utility cost 1.600.000** đã ghi ở cost center. E08/E09 là việc **chuyển 1.000.000 + 600.000** từ nguồn đó tới receivers, không tạo thêm 1.600.000 external expense mới.

### 3.3. Kết quả mẫu tự tính trước khi thao tác

~~~text
MM và FI-AP
  Valuated GR                   200 x 50.000 = 10.000.000
  Supplier invoice net          180 x 50.000 =  9.000.000
  GR/IR còn Có                   20 x 50.000 =  1.000.000
  VAT đầu vào của invoice       9.000.000 x 10% = 900.000
  AP gross                      9.000.000 + 900.000 = 9.900.000

RM-100
  GR 200 kg - GI A 100 kg - GI B 20 kg = 80 kg cuối kỳ
  Inventory value 80 x 50.000 = 4.000.000 VND

Production order ORD-A
  Material 5.000.000 + activity 3.000.000
    + allocated utility 1.000.000 = actual debit 9.000.000
  Finished-goods receipt credit = 100 x 85.000 = 8.500.000
  Net residual/variance theo rule lab = +500.000

Production order ORD-B
  Material 1.000.000 + activity 400.000
    + allocated utility 600.000 = actual debit 2.000.000
  No finished-goods receipt in this period
  WIP (actual-cost method của lab) = 2.000.000

FG-100 inventory from ORD-A = 100 EA / 8.500.000 VND
~~~

**Không dùng kết quả “GR/IR = 0” làm tiêu chí hoàn thành bài.** Trong lab này số **Có 1.000.000 VND** là hợp lý vì **20 kg đã nhận còn chờ hóa đơn**.

## 4. Chuẩn bị cấu hình, dữ liệu chủ và quyền

### 4.1. Checklist preflight

Trước khi chạy bất kỳ transaction nào, kiểm tra:

1. **MM purchasing:** supplier/BP, purchasing data, material–plant, PO 200 kg, UoM, price unit, receipt tolerance, GR-based invoice verification nếu áp dụng và account determination GR/IR.
2. **Inventory valuation:** valuation area, material type, valuation class, price control của RM-100 và FG-100, tax code, correct stock type, plant–SLoc và movement 101/261 phù hợp; nguyên liệu phải có đủ 200 kg sau GR.
3. **PP master:** BOM, routing/production version, order type, work center, confirmation setup, order status, settlement rule, costing variant, WIP/results-analysis key và variance calculation phù hợp.
4. **CO cost centers:** CC-UTIL có primary cost 1.600.000, CC-LAB có activity types/rates cho 3.000.000 và 400.000, cost elements/secondary accounts và receiver production orders hợp lệ.
5. **Allocation cycle:** một cycle **chỉ cho lab** có sender CC-UTIL và receiver ORD-A/ORD-B, nhận đủ eligible costs và phân bổ lần lượt 1M/0,6M theo fixed amount hoặc tracing factor 62,5%/37,5%; không đụng cycle thực của công ty.
6. **WIP/variance/settlement:** methods và account determination cho WIP of open order, variance of completed order, settlement receiver và posting period; kiểm xem hệ thống dùng **traditional period-end** hay **event-based actual posting**.
7. **FI/MM/CO periods:** có quyền post đúng kỳ P11/2026. Không tự mở kỳ FI bằng customizing hay chạy chuyển kỳ MM cho toàn client nếu chưa được người quản trị cho phép.
8. **Reports/authorization:** truy được PO history, material document, invoice document, vendor open items, stock, G/L, cost center, production order cost, results analysis và settlement logs.

**Trường hợp không có một chức năng:** ghi **BLOCKED_BY_CONFIG** kèm thiếu sót và xin fixture/cấu hình được phê duyệt. Không tự đổi order status hoặc định giá vật tư để “khớp đáp án”.

### 4.2. Transaction và ứng dụng tham khảo

| Công việc | SAP GUI hoặc chức năng thường gặp | Phạm vi xác minh |
| --- | --- | --- |
| Xem PO/history | **ME23N** | Item, receipt và invoice references |
| GR/GI/material document | **MIGO**, **MB51** hoặc Fiori tương đương | Movement, quantity, posting date, reversal |
| Supplier invoice | **MIRO**, **MIR4** | FI posting, vendor, tax, GR/IR |
| GR/IR reconciliation | **MB5S** nếu release hỗ trợ, cộng G/L line items | Outstanding và aging theo PO/item |
| Inventory | **MMBE**, **MB52** hoặc app stock | Quantity/stock category/plant/SLoc |
| Production order | **CO03**, order cost report | Status, actual debit, FG receipt credit |
| Activity allocation | PP confirmation hoặc **KB21N** nếu thiết kế dùng | Activity type, sender/receiver, actual cost |
| Assessment | Cycle/report chạy assessment, ví dụ **KSU5** | Tracing factor, sender/receiver, posting log |
| WIP/results analysis | Ví dụ **KKAO** theo thiết kế | WIP calculation và status |
| Variance | Ví dụ **KKS1/KKS2** tùy loại order | Variance categories và result |
| Settlement | Ví dụ **CO88/KO88** theo cấu hình order | Settlement rules, result và FI/CO doc |
| G/L và accounting docs | **FB03** hoặc Fiori G/L/Journal apps | Company code, fiscal year, accounts, period |
| Period controls | Ví dụ **OB52**, **MMPV** hoặc apps tương ứng | Người có quyền điều hành mới thay đổi |

**Các tên giao dịch chỉ để định hướng**, không phải thao tác bắt buộc trong mọi ECC/S/4HANA. Một số giải pháp có **Fiori apps, Universal Allocation, event-based production cost posting hoặc actual costing** làm thay đổi phương pháp và thời điểm hạch toán. Không cố sử dụng KKAO/CO88 khi hệ thống thực tế không vận hành loại results analysis/settlement đó.

## 5. Lập lịch close theo quan hệ phụ thuộc

~~~mermaid
flowchart TB
  G0["G0: Xác nhận phạm vi, cut-off,<br/>posting periods và test data"] --> G1["G1: MM GR/GI, invoice verification,<br/>GR/IR and stock"]
  G0 --> G2["G2: PP confirmations, activities,<br/>production GR, order status"]
  G0 --> G3["G3: FI actual expense<br/>CC-UTIL and AP"]
  G1 --> G4["G4: CO kiểm actual costs<br/>trước allocation"]
  G2 --> G4
  G3 --> G4
  G4 --> G5["G5: CO assessment<br/>CC-UTIL to ORD-A/B"]
  G5 --> G6["G6: WIP ORD-B,<br/>variance ORD-A"]
  G6 --> G7["G7: Settlement<br/>đúng receiver/period"]
  G7 --> G8["G8: FI-MM-CO reconciliation<br/>GR/IR, inventory, WIP, variance"]
  G8 --> G9["G9: Review và ký khóa kỳ"]
~~~

Đây là **lịch mẫu theo phụ thuộc**, không phải DAG cứng của toàn bộ SAP. **G1, G2 và G3 có thể làm song song** sau G0; G5 chỉ chạy khi chi phí nguồn trên cost centers/orders đã đầy đủ. Nếu có **late GI, invoice, activity hoặc expense** sau G5–G7, phải đánh giá chạy lại bước downstream bị ảnh hưởng.

| Gate | Owner gợi ý | Điều kiện chấp nhận / bằng chứng |
| --- | --- | --- |
| **G0** | FI controller | P11/2026 và scope C100/1100 được thống nhất; snapshot/cut-off xác định |
| **G1** | MM + AP | GR 200 kg; invoice 180 kg; GR/IR Có 1M có PO/item và owner |
| **G2** | PP + warehouse | A: GI 100 kg, FG GR 100 EA; B: GI 20 kg, chưa FG GR; activity đúng |
| **G3** | FI + CO | Utility expense 1,6M posted đúng CC-UTIL, không trùng |
| **G4** | CO analyst | Trước utility allocation, A material/activity 8M, B 1,4M |
| **G5** | CO analyst | Assessment A 1M, B 0,6M; sender/receiver đối ứng, có document |
| **G6** | Costing controller | WIP B 2M; variance A 0,5M, kết quả theo method/order status |
| **G7** | CO + FI | Settlement logs không lỗi, FI/CO postings và receiver đúng |
| **G8** | FI/MM/CO | RM còn 80 kg/4M; FG 100 EA/8,5M; GR/IR, WIP, variance khớp |
| **G9** | FI close owner | Exception/snapshot/sign-off đủ; quyền period đóng theo quy trình |

**Chỉ báo nguy hiểm:** nếu report **trước allocation** đã cho ORD-A = 9M, ORD-B = 2M, phải kiểm cycle có từng chạy hoặc phát sinh khác; đừng cứ chạy KSU5 tiếp vì nghĩ lab yêu cầu.

## 6. Thực hành phần A — nhận hàng, invoice và kiểm GR/IR

### Bước A1 — Đối chiếu PO trước posting

Mở PO item 10 dành cho lab. Xác minh material RM-100, plant 1100, quantity 200 kg, giá 50.000 VND/kg, supplier, tax, item/account assignment và tolerance. Lưu screenshot/header cùng PO/item ID. Kiểm PO chưa có receipt hoặc invoice ngoài bài.

**Expected:** PO tổng tiền trước VAT **10.000.000 VND**, GR hiện bằng 0. Bản thân PO chưa phải vendor AP invoice.

### Bước A2 — Post goods receipt 200 kg

Nhập đúng **200 kg** vào SLoc 0001, đúng posting date P11/2026. Xác nhận **material document number/year**, movement, PO item reference, stock type và accounting document nếu là valuated GR.

Bút toán giả định khi GR được định giá như bài:

~~~text
Valuated GR:
  Dr Raw-material inventory    10.000.000
  Cr GR/IR                     10.000.000
~~~

Sau GR, IM tăng đúng 200 kg; inventory value của giao dịch 10M. Nếu nguyên liệu có **QM inspection**, nó có thể nằm trong QI stock chứ chưa unrestricted; kiểm category cụ thể.

### Bước A3 — Post supplier invoice 180 kg

Tạo invoice verification theo đúng PO/GR references, số lượng **180 kg**, giá **50.000 VND/kg**, VAT 10% giả định. Lưu invoice ID, trạng thái FI, accounting document, vendor và tax code.

~~~text
Invoice:
  Dr GR/IR                      9.000.000
  Dr Input VAT                    900.000
  Cr Vendor AP                  9.900.000

Outstanding GR/IR:
  Credit from GR              10.000.000
  Debit from IR                9.000.000
  Credit balance               1.000.000 = 20 kg x 50.000
~~~

Trước khi xác nhận invoice PASS, phải chắc nó đã **post kế toán**, không mới parked, error, rejected hoặc chỉ payment blocked.

### Bước A4 — Đối chiếu và phân loại số dư GR/IR

Theo **PO item**, kiểm:

- Net GR hợp lệ **200 kg**, supplier invoiced **180 kg**, open GR-not-invoiced **20 kg**.
- GR/IR G/L: **Có 1.000.000 VND**, đối ứng đúng FI lines ở cùng company code, ledger, currency và fiscal period.
- AP gross theo invoice **9.900.000 VND** chưa thanh toán trong giả định.
- Không có returns, reversals, duplicate invoice hoặc khác biệt price unit.
- Theo dõi **aging**, supplier owner và hạn nhận nốt invoice 20 kg.

**Gate G1 có thể PASS_WITH_APPROVED_EXCEPTION** nếu 20 kg/1M là khoản chờ invoice hợp lệ, được owner phê duyệt và giải thích. **Không dùng manual FI journal hoặc GR/IR account maintenance để ép khoản này về 0.** Một số chênh GR/IR cũ có thể cần xử lý bằng chức năng phù hợp (ví dụ MR11 trong phạm vi được phép), nhưng không áp dụng cho hàng thực sự còn thiếu invoice.

## 7. Thực hành phần B — GI, activity và GR sản xuất

### Bước B1 — Kiểm trạng thái ORD-A và ORD-B

Xác nhận **ORD-A** sản xuất 100 EA, có đủ điều kiện để ghi GI/confirmation/GR và đạt trạng thái tính variance cuối kỳ. **ORD-B** là order dở dang, không có FG GR, chưa đánh dấu hoàn thành trái ý định. Kiểm settlement rule, production order status, RA key/method và period.

Lưu report actual costs **trước khi post**. Nếu có goods movements/actual costs cũ trên cùng order, dùng order riêng cho lab; không sửa dữ liệu của bài khác để bắt đầu từ 0.

### Bước B2 — GI nguyên vật liệu tới hai orders

| Order | GI RM-100 | Giá trị ở 50.000 VND/kg |
| --- | ---: | ---: |
| **ORD-A** | 100 kg | 5.000.000 VND |
| **ORD-B** | 20 kg | 1.000.000 VND |
| **Tổng** | **120 kg** | **6.000.000 VND** |

Trong quy trình phù hợp có thể dùng movement **261** đối với goods issue tới production order; confirmation/backflush có thể post movement tự động. Kiểm material document item, plant/SLoc, order ID, quantity, posting date và CO actual material cost; đừng post cùng GI qua MIGO **và** backflush nếu cả hai đã thực hiện.

**Sau GI:** stock RM-100 ở phạm vi lab phải còn **200 − 120 = 80 kg**, inventory value **4.000.000 VND**. Nếu khác, xác minh reversals, QI/blocked, special stock, quantity UoM và material document chưa post.

### Bước B3 — Ghi actual activity

Theo PP confirmation/CO activity allocation của fixture, phản ánh **3.000.000 VND** vào ORD-A và **400.000 VND** vào ORD-B. Kiểm cost center **CC-LAB**, activity type, price, duration/yield, order receiver và FI/CO posting. Có thể dùng hoạt động xác nhận hoặc transaction phân bổ activity được cấu hình; **không tạo thêm manual allocation nếu confirmation đã ghi đủ chi phí**.

**Giá trị cost object trước utility assessment:**

~~~text
ORD-A debits: material 5.000.000 + activity 3.000.000 = 8.000.000
ORD-B debits: material 1.000.000 + activity   400.000 = 1.400.000
~~~

### Bước B4 — GR thành phẩm ORD-A, giữ ORD-B dở dang

Post production GR **100 EA FG-100** cho ORD-A, giá nhận giả định **85.000/EA**, tổng **8.500.000 VND**. Kiểm inventory FG, material document và **credit trên production order** (theo cách hệ thống trình bày). Không post GR cho ORD-B.

| Order | Actual debit trước allocation | FG GR credit | Cost debit − GR credit |
| --- | ---: | ---: | ---: |
| ORD-A | 8.000.000 | 8.500.000 | **−500.000 VND** |
| ORD-B | 1.400.000 | 0 | **+1.400.000 VND** |

**−500.000 của ORD-A chưa phải variance cuối:** thiếu utility allocation 1M; nếu kết chuyển ở đây sẽ tính sai kỳ. Đây là số liệu chứng minh **G4 baseline trước allocation**, không phải kết quả nghiệm thu G6.

## 8. Thực hành phần C — FI/CO utility expense và phân bổ

### Bước C1 — Xác nhận nguồn primary expense 1.600.000

Kiểm một giao dịch utility/service expense riêng đã được FI ghi nhận với **cost center CC-UTIL**, amount **1.600.000 VND**, đúng kỳ P11/2026. Khoản này **không phải** invoice nguyên liệu 180 kg ở Bước A3. Nếu invoice dịch vụ có VAT, xử lý theo chứng từ/thực tế của sandbox; để tính bài này **bỏ qua VAT utility**.

Bút toán minh họa từ source expense:

~~~text
  Dr Utility expense / CC-UTIL    1.600.000
  Cr Vendor AP / source account   1.600.000
~~~

Không post thêm expense nếu fixture đã có primary cost 1.6M; kiểm G/L/cost center line item ID để chống trùng.

### Bước C2 — Kiểm cycle assessment

Chuẩn bị cycle riêng, có **sender CC-UTIL** và **receiver ORD-A, ORD-B**. Khi cycle dùng tỷ lệ:

- ORD-A **62,5%** = **1.000.000 VND**.
- ORD-B **37,5%** = **600.000 VND**.
- Tổng **100%** = **1.600.000 VND**.

Kiểm eligible primary cost elements, controlling area, cycle period, secondary assessment cost element/account, receiver order status, driver/fixed amount, quyền và run history. Nếu có **test run/simulation**, đối chiếu expected trước actual run; chức năng simulation và cách báo logs phụ thuộc ứng dụng.

**Quan trọng:** cycle đang có posting cùng kỳ có thể cần kiểm reversal/reposting theo thiết kế trước khi chạy lại. Một thao tác “retry” của job chưa chắc idempotent; không chạy lặp đến khi thấy báo xanh.

### Bước C3 — Thực hiện assessment và kiểm chứng

Kết quả kỳ vọng trong phạm vi sender costs của fixture:

~~~text
Sender CC-UTIL:
  Eligible primary debit       +1.600.000
  Assessment sender credit     -1.600.000
  Net sender eligible balance           0

Receivers:
  ORD-A assessment debit       +1.000.000
  ORD-B assessment debit         +600.000
  Total receivers              +1.600.000
~~~

**Bảng chi phí orders sau allocation:**

| Order | Material | Activity | Utility allocation | Tổng actual debits |
| --- | ---: | ---: | ---: | ---: |
| ORD-A | 5.000.000 | 3.000.000 | 1.000.000 | **9.000.000** |
| ORD-B | 1.000.000 | 400.000 | 600.000 | **2.000.000** |
| **Tổng** | **6.000.000** | **3.400.000** | **1.600.000** | **11.000.000** |

Báo cáo tổng cost center và production order có thể hiển thị cả chi phí sender và receiver. Đối chiếu **internal cost flow**, không cộng mọi positive line thành chi phí từ ngoài doanh nghiệp. **G5 PASS** khi sender/receiver cộng trừ đúng, đúng production order, kỳ và run IDs, không duplicated postings.

## 9. Thực hành phần D — WIP cho ORD-B và variance cho ORD-A

### Bước D1 — Xác nhận method trước khi tính

Trong model **classic Product Cost by Order** của lab:

- **ORD-A:** đã giao đủ 100 EA và ở trạng thái được phép **variance calculation**; mục tiêu không còn ghi WIP cho số lượng đã hoàn tất theo method giả định.
- **ORD-B:** chưa nhập FG, đang open, có **2.000.000 VND eligible actual costs**, kết quả **WIP theo actual costs**.
- Có RA key/settlement profile, cost component/costing variant và receiver account assignment phù hợp.

Ở hệ thống khác, WIP có thể tính theo phương pháp khác hoặc được post gần realtime; **không áp dụng số 2M nếu order status, valuation method hoặc capitalization policy không tương thích**.

### Bước D2 — Chạy WIP/results analysis cho ORD-B

Dùng công cụ WIP được triển khai (ví dụ task results analysis truyền thống), kiểm **selection, fiscal period, order status, costs and errors**. Kết quả mô hình:

~~~text
ORD-B actual debit:
  RM issue                    1.000.000
  Activity                     400.000
  Utility assessment           600.000
  FG GR credit                       0
  WIP theo actual-cost method 2.000.000 VND
~~~

Khi mới **chạy tính WIP**, có thể **chưa có FI accounting document**. Trong phương án results-analysis/settlement của lab, bước settlement tiếp theo phải tạo effect ghi nhận WIP vào tài khoản balance sheet.

Bút toán FI **minh họa khi WIP recognition post qua settlement**:

~~~text
  Dr WIP balance-sheet asset         2.000.000
  Cr Change in WIP / result account  2.000.000
~~~

G/L thực tế và offset logic phụ thuộc RA/settlement configuration. **ORD-B vẫn là production order đang dở dang có actual costs**, nên không tự đòi report CO order balance phải bằng 0 chỉ vì FI đã nhận WIP.

### Bước D3 — Tính variance ORD-A

Sau G5:

~~~text
ORD-A actual debits      9.000.000
ORD-A FG GR credit       8.500.000
Net residual              +500.000 VND
Variance for lab method    500.000 VND
~~~

Trong lab, trạng thái ORD-A và costing method được giả định để **500.000 VND** là chênh lệch cần được settlement theo rule. Thực tế variance calculation có thể phân loại **input price, input quantity, resource usage, scrap, lot size** và dựa vào target costs; không dùng phép trừ trên để gọi tên mọi variance trong dự án khác.

**G6 PASS** khi ORD-B WIP = 2M và ORD-A variance = 0,5M, không có failed object, kỳ P11/2026 và phương pháp được xác nhận. Nếu thấy ORD-A residual **−0,5M** hoặc B WIP **1,4M**, kiểm cycle trước khi ghi “sai hệ thống”: đó là dấu hiệu **chưa phân bổ utility**.

## 10. Thực hành phần E — settlement và kết quả kế toán

### Bước E1 — Kiểm receiver/settlement rules

Trước actual run, xác nhận riêng:

1. **ORD-A:** receiver rule cho **variance/residual 500.000 VND**, ví dụ price difference/variance account hoặc đối tượng nhận được phê duyệt. Kiểm cấu hình valuation và order status.
2. **ORD-B:** results-analysis data/WIP 2.000.000 VND hợp lệ và account assignment cho capitalization/recognition theo method lab.
3. Kỳ **P11/2026**, posting permissions và FI/CO reconciliation accounts còn phù hợp.
4. Cả hai orders đều có thể được chọn trong settlement run; nếu có issue về rule hoặc receiver, đánh dấu BLOCKED trước actual posting.

### Bước E2 — Chạy test và actual settlement có kiểm soát

Sử dụng settlement function thích hợp (ví dụ **CO88** hoặc **KO88** nếu đúng loại order), test mode khi được hỗ trợ rồi actual mode theo quyền. Lưu **run ID**, processing log, order selection, FI/CO document numbers và error objects.

**Expected cho lab:**

| Order | Đã tính ở G6 | Mục đích settlement | Bằng chứng sau settlement |
| --- | ---: | --- | --- |
| **ORD-A** | Variance **500.000 VND** | Settle theo variance/price-difference receiver | FI/CO receiver posting, log và order status/amount |
| **ORD-B** | WIP **2.000.000 VND** | Ghi nhận WIP theo RA/settlement rule | WIP asset/result-account entries hoặc hiệu ứng được cấu hình |

Một settlement job **completed** có thể chứa orders bị skipped hoặc error. Phải đọc **object-level logs**, amount posted thực tế và loại settlement, không chỉ job header. Không lấy giá trị 8,5M FG GR để kết luận variance đã settle; chúng là hai giai đoạn hạch toán khác nhau.

### Bước E3 — Đối chiếu bút toán và cost object

Ở mô hình lab, **ORD-A** có actual debits 9M, FG GR credit 8,5M và 0,5M variance đã chuyển đi theo receiver. **ORD-B** còn dở dang có actual costs 2M, đồng thời FI có WIP recognition 2M theo thiết kế. Không tự áp quy tắc “mọi order balance = 0 sau settlement” cho order còn dở dang.

Nếu **ORD-B** có thêm GI hoặc activity **sau kết quả WIP/settlement**, phải **recalculate WIP và xem xét settlement lại**; kết quả FI hiện tại sẽ không còn là cuối cùng. Nếu **ORD-A** nhận thêm GI sau variance settlement, xem xét variance/settlement rerun và đối chiếu impact tới valuation. Không điều chỉnh số bằng manual journal để che chi phí nguồn đến muộn.

## 11. Đối chiếu liên phân hệ trước khóa kỳ

~~~mermaid
flowchart LR
  PO["PO 200 kg"] --> GR["GR 200 kg<br/>Inventory +10M / GR-IR Cr10M"]
  GR --> IV["Invoice 180 kg<br/>GR-IR Dr9M, AP9.9M"]
  GR --> GI["GI 120 kg<br/>A 100 / B 20"]
  GI --> COST["Order cost before allocation<br/>A 8M / B 1.4M"]
  UTIL["CC-UTIL primary 1.6M"] --> AL["Assessment<br/>A +1M / B +0.6M"]
  AL --> COST
  COST --> WIP["B WIP 2M"]
  COST --> VAR["A variance 0.5M"]
  WIP --> SET["Settlement / FI"]
  VAR --> SET
  GR --> STOCK["RM còn 80 kg / 4M"]
  IV --> REC["Cross-module review"]
  STOCK --> REC
  SET --> REC
~~~

**Lưu ý sơ đồ thể hiện hai thời điểm:** ORD-A **8M** và ORD-B **1,4M** là trước allocation; khi assessment completed, order cost **phải tăng lên 9M và 2M**. Không trộn hai snapshot để tính variance.

### 11.1. Ma trận bằng chứng cuối kỳ

| Đối tượng | Số liệu chốt theo bài | Evidence phải có |
| --- | --- | --- |
| PO / GR | **200 kg / 10.000.000 VND** | PO history, material document và FI posting |
| Invoice/AP | **180 kg**, net 9M, VAT 0,9M, **AP 9,9M** | Invoice verification và vendor G/L line |
| GR/IR | **Có 1M**, 20 kg chưa invoice | G/L + PO/item reconciliation và owner |
| RM stock | **80 kg / 4M** | GR 200 − GI 120, inventory/stock report cùng scope |
| FG stock | **100 EA / 8,5M** | Production GR ORD-A, FG inventory value |
| CC-UTIL | Eligible primary 1,6M; net sender after assessment 0 | Cost center actuals, sender credit, cycle log |
| ORD-A actual | **9M** debit, **8,5M** FG GR credit | PP/MM GI/GR và CO line items |
| ORD-B actual | **2M** debit, không FG GR | PP cost report và order status |
| WIP | **ORD-B 2M** recognized | Calculation log + FI recognition doc |
| Variance | **ORD-A 0,5M** settled | Variance log + receiver FI/CO doc |
| Close/sign-off | Phạm vi/kỳ/currency, các exceptions và approvals | Close checklist, timestamps và người ký |

### 11.2. Các phép kiểm không được bỏ qua

**Đúng grain và kỳ:** G/L journal number cần ghép company code/fiscal year; material document và invoice/settlement documents phải nối bằng reference, không ghép theo ngày và amount tương tự. Không lấy thông tin từ P12 để kết luận chứng từ thuộc P11 nếu chưa so posting date và policy.

**Đúng tài khoản:** stock quantity và value là hai phép đối chiếu khác nhau; WIP asset ở FI phải so với result của order đúng kỳ; GR/IR cần chi tiết theo PO/item và các reversals/clearing. Một tài khoản GR/IR **Có 1M** được giải thích hợp lệ khác với khoản chênh chưa biết nguyên nhân.

**Không đếm trùng:** primary expense CC-UTIL 1,6M và assessment 1,6M thuộc cùng dòng chảy chi phí; GI vào order, FG GR và settlement là các bước định giá/điều chuyển, không phải toàn bộ external expenses độc lập.

**Không bỏ open work:** ORD-B còn dở dang không phải sai khi vẫn có 2M actual costs ở cost object. Việc WIP được tính chưa đồng nghĩa FI đã post WIP asset — đọc settlement posting mới kết luận.

**Period closure:** chỉ sau khi các gate được ký, người có thẩm quyền mới thực hiện closing controls; không tự chạy **MMPV/OB52** để đóng kỳ trong môi trường dùng chung.

## 12. Thử nghiệm lỗi có chủ đích và cách khôi phục

| Case | Tình huống | Chênh lệch dự kiến | Khắc phục/kiểm chứng |
| --- | --- | --- | --- |
| N01 | Chạy assessment trước khi expense 1,6M được post | Eligible sender thiếu, không thể phân bổ đúng | FI post source hợp lệ, chạy lại cycle có kiểm soát |
| N02 | Chạy WIP/variance trước allocation | B WIP chỉ **1,4M**; A residual **−0,5M** trong lab | Không sign-off, xử lý G5 rồi tính lại G6 |
| N03 | Lặp assessment cycle sau khi đã post | Nguy cơ nhân đôi receiver hoặc kết quả bất thường | Kiểm run history, reversal/reposting được duyệt trước retry |
| N04 | Invoice 180 kg chưa thực post | GR/IR vẫn **Có 10M** chứ không phải 1M | Kiểm invoice accounting status, xử lý nguồn, đối chiếu lại |
| N05 | ORD-B bị TECO/GR FG ngoài ý định | WIP không thể mặc định 2M như lab | Kiểm order status/method, dùng fixture đúng |
| N06 | ORD-A thêm GI sau settlement | Actual costs đổi, variance 0,5M không còn đúng | Recalculate và settle/reconcile phần ảnh hưởng |
| N07 | FI/MM posting period P11 đã đóng | GI hoặc settlement có thể bị reject | Escalate owner, xử lý kỳ theo phê duyệt, không backdate tùy tiện |
| N08 | WIP calculation PASS nhưng settlement FI FAIL | Calculated WIP 2M khác recognized WIP | Check settlement log, account determination và FI posting |
| N09 | Manual FI journal để ép GR/IR bằng 0 | PO history vẫn có 20 kg chờ invoice | Điều tra và sửa journal theo quyền, phục hồi reconciliation |
| N10 | Warehouse/EWM message đến muộn | IM/production actuals sau snapshot thay đổi | Kiểm queue/document, đánh dấu downstream cần rerun |
| N11 | Settlement job header xanh nhưng ORD-B error | WIP chưa post vào FI | Xem order-level errors, G7 BLOCKED |
| N12 | Report cộng utility sender và receiver thành expense hai lần | Tổng chi phí bị nâng giả 1,6M | Xem secondary cost flows và loại double counting |

**Quy tắc recovery:** không sửa trực tiếp bảng FI/CO/MM, không tạo GR/GI/invoice khống để làm đẹp số, không retry message sau timeout khi chưa xác minh có SAP document ở đích. Mỗi lần xử lý lỗi cần **baseline → nguyên nhân → correction/reference → rerun task downstream → đối chiếu trước/sau**.

## 13. Bài tập cuối lab — các biến thể độc lập

### 13.1. Đề bài

**Các ca A–D độc lập**, đều bắt đầu từ baseline ở mục 3. Không cộng thay đổi giữa các ca trừ khi nêu rõ.

**Ca A — hóa đơn đến thiếu:** GR vẫn **200 kg**, đơn giá **50.000 VND/kg**, nhưng đến cuối kỳ chỉ invoice **170 kg** đúng giá, VAT đầu vào giả định **10%**. Các GI, activity và allocation không đổi.

**Ca B — GI tới ORD-B đến muộn:** sau khi tính WIP **2M**, phát hiện thêm một GI hợp lệ **4 kg RM-100** cho ORD-B thuộc cùng kỳ, **50.000 VND/kg**, không phát sinh activity hay FG GR thêm.

**Ca C — quên utility allocation của ORD-A:** order A có material **5M**, activity **3M**, FG GR credit **8,5M**, nhưng utility **1M** chưa được phân bổ. Không có posting khác.

**Ca D — settlement bị khóa kỳ:** WIP và variance calculation đúng số ở baseline nhưng settlement không tạo được FI posting vì period P11 bị khóa.

**Câu hỏi:**

1. Ca A: tính **GR/IR outstanding theo chiều Nợ/Có**, input VAT và vendor AP gross.
2. Ca B: tính **WIP mới** theo giả định actual-cost WIP và nêu các bước cần chạy lại.
3. Ca C: tính **net cost balance trước utility allocation**; vì sao không gọi đây là variance cuối?
4. Ca D: có thể báo PASS settlement và đóng kỳ không? Cần owner nào xử lý?
5. Liệt kê ít nhất **sáu nguồn bằng chứng** chứng minh baseline có thể nghiệm thu.

### 13.2. Đáp án tự đối chiếu

**Ca A:**

~~~text
GR value                     200 x 50.000 = 10.000.000 VND
Invoice net                  170 x 50.000 =  8.500.000 VND
Input VAT 10%                                 850.000 VND
AP gross                                    9.350.000 VND
GR/IR remaining Cr          10.000.000 - 8.500.000 = 1.500.000 VND
Receipt not invoiced                  30 kg x 50.000 = 1.500.000
~~~

Khoản **Có 1,5M** phải được đối chiếu theo PO/item và theo dõi, không tự đưa về 0.

**Ca B:** GI bổ sung **4 × 50.000 = 200.000 VND**. Actual order costs mới **2.000.000 + 200.000 = 2.200.000 VND**; do chưa GR FG và method không thay đổi, **WIP mới 2,2M**. Kiểm material document/CO debit, chạy lại **WIP calculation**, đánh giá **settlement/reversal or incremental posting** theo công cụ đang dùng nếu đã hạch toán WIP 2M, rồi đối chiếu FI WIP recognized.

**Ca C:** trước allocation, A có **8M actual debit − 8,5M FG credit = −500.000 VND**. Đây là trạng thái **chưa đủ chi phí**, không phải kết quả variance cuối. Sau 1M utility allocation, A actual = **9M**, residual = **+500.000 VND**, theo method lab được settle ở variance receiver. Nếu đã tính/settle trước đó, phải xem cách chạy lại và bút toán đối ứng.

**Ca D:** **G7 FAIL/BLOCKED**, không thể sign-off dựa vào log calculated WIP/variance khi FI postings chưa có. **FI period owner/controller** phải phê duyệt phương án xử lý kỳ, **CO costing** xử lý lỗi settlement và kiểm accounting documents; không tự sửa posting date cho qua period lock.

**Sáu chứng cứ tối thiểu:** (1) PO history + GR material doc; (2) invoice verification + FI/AP/tax; (3) GR/IR G/L line items theo PO; (4) RM inventory/giấy xuất 120 kg; (5) CC-UTIL primary cost + assessment log/receiver postings; (6) PP order cost reports A/B; ngoài ra cần (7) WIP/variance logs; (8) settlement FI docs; (9) close controller sign-off.

## 14. Mẫu biên bản close và tiêu chí nghiệm thu

### 14.1. Biên bản mẫu

~~~text
LAB_CLOSE_ID:       SAP-FUNC-CLOSE-P11-2026
SYSTEM_CLIENT:      QA / 100
COMPANY/PLANT:      C100 / 1100
FISCAL_PERIOD:      2026 / P11
CURRENCY:           VND
REAL_DOC_MAPPING:   PO-LAB-01 / ORD-A / ORD-B -> actual SAP document IDs
SNAPSHOT_TIME:      timestamp, timezone, report run IDs
GR_IR:              Credit 1.000.000 VND; 20 kg not invoiced; owner AP/MM
RM_INVENTORY:       80 kg / 4.000.000 VND
FG_INVENTORY:       100 EA / 8.500.000 VND
ASSESSMENT:         CC-UTIL 1.6M sender / ORD-A 1M / ORD-B 0.6M
ORD_A:              Actual 9M; FG GR credit 8.5M; variance 0.5M
ORD_B:              Actual 2M; FG GR 0; WIP 2M
SETTLEMENT:         posted FI/CO docs + receiver details + run logs
EXCEPTIONS:         IDs, values, reasons, owners, due dates, approvals
POSTING_PERIOD:     FI/MM/CO status, authorizations
SIGN_OFF:           MM/AP, PP, CO, FI controller, independent reviewer
STATE:              PASS / PASS_WITH_APPROVED_EXCEPTION / BLOCKED
~~~

### 14.2. Checklist nghiệm thu

- **GR/IR:** có receipt 200 kg, invoice 180 kg và **số dư Có 1.000.000 VND** liên kết PO/item, được giải thích và theo dõi.
- **Kho:** receipt 200 kg, issues 120 kg, **80 kg/4M RM** còn; production GR 100 EA, **8,5M FG** theo valuation đã chọn.
- **Cost flow:** primary utility cost 1,6M chỉ hạch toán một lần, assessment A 1M và B 0,6M có chứng từ đối ứng.
- **Order costing:** A actual 9M, FG GR credit 8,5M, variance 0,5M; B actual/WIP 2M và chưa GR FG.
- **WIP/settlement:** có bằng chứng tách **WIP calculation** và **WIP FI recognition**, settlement của từng order không bị skipped/error.
- **Đối chiếu:** G/L, AP, stock, GR/IR, CO line items, variance, WIP và accounting postings cùng company code/kỳ/currency, không trùng hoặc bỏ sót chứng từ.
- **Kiểm soát kỳ:** tất cả late-posting exceptions có owner/approval; các downstream jobs đã kiểm hoặc rerun sau delta.
- **Hồ sơ:** số chứng từ thực, reference, run logs, snapshots, test results và reviewer sign-off được lưu trước khi người có quyền thực hiện khóa kỳ.

**Tiêu chí hoàn thành bài học:** người học phải thực hiện được **một kỳ close mẫu có GR/IR, WIP, CO allocation và production order settlement**, giải thích được khoản GR/IR còn mở hợp lệ, tính đúng biến động tồn kho/chi phí, phân biệt **WIP đã tính với WIP đã ghi FI**, và bàn giao kết quả bằng **chứng từ liên phân hệ cùng báo cáo có thể kiểm thử lại**.

