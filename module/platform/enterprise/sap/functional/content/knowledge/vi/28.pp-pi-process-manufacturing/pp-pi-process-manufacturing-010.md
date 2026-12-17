# Đảo phiếu nhập sai lô rồi xác nhận lại số lượng và giá trị trước khi quyết toán

> **Chương:** Sản xuất theo mẻ SAP PP-PI  
> **Học phần:** SAP_FUNCTIONAL — Cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Ngữ cảnh thực hành:** **nha-may**, hồ sơ giả lập **NM-06 – Lệnh sản xuất, chất lượng và chi phí nhà máy**, chỉ sử dụng nhánh **Mẻ phối trộn ME-20** và các kiểm chứng phụ thuộc trực tiếp vào nhánh này.  
> **Phạm vi:** Nhà máy **NM01**, ngày phối trộn **20/06/2026**, giờ Việt Nam, đơn vị **kg, g và đồng Việt Nam (VND)**; bỏ qua thuế theo tình huống. Các nhánh MO-06, SO-M6, MX-01, PM-22 và số liệu của chúng độc lập, **không** đem cộng vào ME-20.

## 1. Mục tiêu: sửa đúng lịch sử nhập kho, không chỉ sửa số tồn hiện tại

Bài học mô phỏng một sai sót thường gặp sau khi hoàn thành một mẻ PP-PI: cùng một mã thành phẩm **SP-A** thực tế được phân thành hai lô **A1** và **A2**, nhưng người thực hiện hoặc giao diện hệ thống đã nhập nhầm **200 kg** thuộc A2 vào A1. Nếu chỉ nhìn tổng 600 kg SP-A, sự cố có vẻ không nghiêm trọng; song dấu vết chất lượng, khả năng sử dụng, truy xuất và báo cáo tồn theo lô đều sai.

Sau bài này, người học có thể:

1. Chỉ ra **sự khác nhau giữa sai vật tư, sai lô, sai stock type và sai giá trị**, cũng như nguyên nhân tổng lượng/tổng giá trị vẫn có thể đúng dù sai lô.
2. Xác minh dữ kiện gốc của **ME-20**, lập **baseline số lượng – trạng thái QM – giá trị** trước khi thao tác.
3. Tìm **đúng material document và dòng nhận 200 kg sai lô**, kiểm tra nguồn tạo (nhập thủ công, confirmation/process message hoặc hệ thống tích hợp) và điều kiện hủy.
4. Thực hiện quy trình logic **reverse chứng từ sai → kiểm tác động → post lại 200 kg vào A2**, giữ chứng từ gốc và chứng từ đảo để bảo đảm audit trail.
5. Đối chiếu **cân bằng khối lượng 1.000 kg**, số lượng SP-A 600 kg, SP-B 300 kg, phụ phẩm 60 kg và hao hụt 40 kg.
6. Kiểm chứng **giá trị 12.600.000 VND** của mẻ, credit phụ phẩm **600.000 VND**, phần phân bổ **12.000.000 VND** theo tỷ trọng **3:1** cho SP-A/SP-B, trước khi quyết toán.
7. Ngăn nhập lặp, ngăn giải phóng lô A2 chưa đạt QM và phân biệt lỗi lô với nhánh kiểm thử **bỏ phiếu phụ phẩm PP-20** hoặc **trộn A3**.

**Kết quả cuối bắt buộc của nhánh sửa sai:** tồn sản xuất SP-A theo lô là **A1 = 400 kg, A2 = 200 kg**; SP-B tại **B1 = 300 kg**; phụ phẩm **PP-20 = 60 kg**; hao hụt **40 kg**. A2 còn **chờ kiểm** thì tổng đồng sản phẩm **khả dụng** là **700 kg**, không phải 900 kg. Phép phân bổ giá trị theo mô hình bài là **SP-A = 9.000.000 VND; SP-B = 3.000.000 VND**; không quyết toán dựa trên số tồn sai theo lô.

## 2. Ranh giới dữ liệu thực hành nha-may

### 2.1. Dữ kiện bất biến của mẻ ME-20

| Thuộc tính | Dữ kiện từ nhánh phối trộn | Ý nghĩa kiểm chứng |
|---|---|---|
| Nhà máy / mẻ | **NM01 / ME-20** | Khóa đối tượng kiểm thử PP-PI, MM, QM, CO/FI |
| Ngày phối trộn | **20/06/2026** | Kiểm ngày hiệu lực công thức, chứng từ và kỳ |
| Công thức danh nghĩa | 1.000 kg = **200 kg** nguyên liệu nồng độ **50%** + **800 kg** nước | Mục tiêu hoạt chất **100 kg** |
| Nguyên liệu thực tế | **NL-40** nồng độ **40%**, dùng **250 kg** | 250 × 40% = **100 kg hoạt chất** |
| Nước thực tế | **750 kg** | 250 + 750 = **1.000 kg** |
| Sức chứa bồn | **1.000 kg** | Không cho phép nhập quá năng lực trong phép thử |
| Phiếu cân | **250.000 g** nguyên liệu | Bằng **250 kg** sau khi đổi đơn vị |
| Công thức sử dụng | **CT-02**, hiệu lực từ **18/06** | Phải là phiên bản phù hợp vào ngày 20/06 |
| Lô nguyên liệu được dùng | **NL-40**, hạn **30/06**, đã đạt kiểm nghiệm | Hợp lệ theo dữ kiện bài |
| Lô nguyên liệu bị loại | **NL-39** hết hạn **19/06**; **NL-41** chưa được duyệt | Không dùng làm nguyên liệu của ME-20 |
| Đồng sản phẩm SP-A | **600 kg**: A1 **400 kg đạt**, A2 **200 kg chờ kiểm** | Trọng tâm sửa sai nhập nhầm A1 thay A2 |
| Đồng sản phẩm SP-B | **300 kg**, lô **B1** đạt | Không được điều chỉnh khi sửa SP-A |
| Phụ phẩm PP-20 | **60 kg**, giá trị thu hồi **10.000 VND/kg** | Credit/giảm chi phí **600.000 VND** |
| Hao hụt | **40 kg** | Ghi nhận riêng, không nhập kho |
| Chi phí mẻ trước credit phụ phẩm | **12.600.000 VND** | Tổng cần đối chiếu ở mô hình học tập |
| Chi phí ròng phân bổ | **12.000.000 VND** | 12,6 triệu − 0,6 triệu |
| Tỷ trọng phân bổ đã duyệt | **SP-A : SP-B = 3 : 1** | SP-A 9 triệu; SP-B 3 triệu |
| Nhánh lỗi chính | **200 kg đáng lẽ nhập A2 lại được nhập A1** | Đảo phiếu sai, nhập đúng A2, kiểm lại tổng 600 |

**Quy ước quan trọng:** Các bảng số tiền trong bài là **baseline định lượng do tình huống quy định**. Giá trị nhập kho thực tế trên SAP có thể theo **standard price, moving average, price difference, Material Ledger/Actual Costing, valuation type và settlement configuration**. Vì vậy các phép chia 9 triệu/600 kg và 3 triệu/300 kg là **định mức phân bổ để xác nhận theo tình huống**, không được tự khẳng định đây luôn là giá FI từng material document trước khi settlement.

### 2.2. Các nhánh liên quan nhưng phải tách riêng

Trong cùng ngữ cảnh ME-20 có hai bài kiểm thử biến thể:

- **Nhánh V-BYP:** Cố ý **bỏ phiếu nhập phụ phẩm PP-20**; số đầu ra được giải thích chỉ còn **940 kg kể cả hao hụt**, đồng thời thiếu **600.000 VND** credit phụ phẩm. Phải nhập bù **đúng phiếu PP-20**, không tăng SP-A/B. Đây là **biến thể độc lập**, không mặc định xảy ra đồng thời với nhập nhầm lô A1.
- **Nhánh V-A3:** Sau khi **QM giải phóng A2**, phối **50 kg A1 + 30 kg A2 → 80 kg A3**, giữ đủ hai lô cha; còn **350 kg A1 và 170 kg A2**. Đây là kiểm chứng truy xuất tiếp theo, **không** nằm trong trạng thái cuối của nhánh sửa sai chính nếu chưa mở rộng.

Để đối chiếu chính xác, **khôi phục baseline mẻ trước mỗi nhánh**. Không vừa trừ 60 kg phụ phẩm vừa chuyển 80 kg A3 rồi kết luận thiếu hàng trong bảng sửa sai A2; đó là các trạng thái kiểm thử khác nhau.

### 2.3. Dữ kiện không được tự bổ sung

Đề **không cung cấp** số material document SAP, số process order SAP thật, storage location, valuation area, inspection type, ngày ký duyệt/usage decision thực tế của A2, số lượng đã xuất bán, thời gian settle, G/L accounts hoặc giá chuẩn trong material master. Khi minh họa, sử dụng các ký hiệu **DOC-OK-400, DOC-ERR-200, DOC-REV-200, DOC-NEW-A2** để **đặt tên logic**, không coi là số chứng từ đang tồn tại; khi kiểm thử hệ thống phải lấy **material document number + year + item** thật và quan hệ tham chiếu tương ứng.

## 3. Cơ sở SAP PP-PI: mẻ, đồng sản phẩm và bút toán

### 3.1. Process order và các đối tượng cần đi qua

SAP **Production Planning for Process Industries (PP-PI)** quản lý các quá trình theo **process order**, **master recipe**, pha sản xuất (phase), vật tư/nguồn lực, confirmations, goods movements và dữ liệu điều khiển quá trình. Đối với ME-20, một phép kiểm thực tế cần đi theo:

~~~mermaid
flowchart LR
    A["CT-02 có hiệu lực<br/>Mẻ ME-20 / NL-40"] --> B["Cân 250 kg NL-40<br/>+ 750 kg nước"]
    B --> C["Process order / phases<br/>Confirmation hoặc process message"]
    C --> D["Goods receipt outputs<br/>SP-A A1 + A2 / SP-B B1 / PP-20"]
    D --> E["MM Material Docs<br/>Batch + stock type + quantity"]
    E --> F["QM Inspection Lots<br/>A1 đạt, A2 chờ kiểm"]
    E --> G["FI/CO / order actuals<br/>By-product credit + cost split"]
    F --> H["Stock available & traceability"]
    G --> I["Validation trước settlement"]
~~~

Giả định vật tư **batch-managed** để phân biệt A1/A2 và mã lô phải được lưu trên **từng dòng goods movement**. Một GR đã post **không thể thay trực tiếp trường batch của chứng từ gốc** như chỉnh một nhãn hiển thị: cần sửa theo **cơ chế reversal/reposting** được hệ thống và quy trình cho phép.

### 3.2. Co-products khác by-product

| Khái niệm | Vai trò trong ME-20 | Tác động điều khiển chi phí |
|---|---|---|
| **SP-A** | Đồng sản phẩm **600 kg**, hai lô A1/A2 | Nhận phần cost allocation đã duyệt **9 triệu** |
| **SP-B** | Đồng sản phẩm **300 kg**, lô B1 | Nhận **3 triệu** |
| **PP-20** | Phụ phẩm thu hồi **60 kg** | Ghi giảm chi phí mẻ **600 nghìn** theo giả định |
| **40 kg hao hụt** | Phần khối lượng mất, **không nhập kho** | Chi phí đã phản ánh trong tổng mẻ; không ghi một kho ảo 40 kg |

Trong **joint production**, các co-products có thể có **order item/settlement receiver** và **apportionment structure** riêng; by-product thường không có order item như co-product và có thể được ghi nhận bằng **negative component** trong material list. Về SAP, chi phí thực tế trước cuối kỳ có thể được tập hợp ở **order header** rồi phân bổ cho co-product items theo **equivalence numbers/apportionment structure** khi xử lý cuối kỳ. Không suy ra mọi process order tự chia ngay chi phí 3:1 chỉ vì đề có phép tính mẫu: phải kiểm tra **master data, apportionment structure, costing variant và settlement rule** của hệ thống được triển khai.

**Không sửa tỷ lệ phân bổ 3:1 để che việc nhập sai batch.** Batch correction và cost apportionment là **hai chiều kiểm soát khác nhau**. Trường hợp trọng số thử **2:1** là một nhánh riêng, không phải điều kiện để hoàn tất sửa A2.

### 3.3. Material document, batch stock và FI/CO

Khi nhận hàng từ process order, SAP tạo **material document** và, tùy loại giao dịch/valuation, có **accounting document** phản ánh lượng và giá trị. Thông tin cần lưu tối thiểu: **material, batch, plant, storage location, stock type, quantity, UoM, movement type, process order reference, posting/document date, document number/year/item** và FI/CO reference nếu phát sinh.

**Ví dụ movement type:** goods receipt từ order thường dùng **101**, reversal đối ứng có thể là **102** khi hủy material document theo luồng thông thường. Tuy nhiên **không cố định “mọi hủy GR = 102”**: luồng tạo GR từ **process order confirmation/process messages/API** có thể đảo theo cơ chế và movement type được hệ thống thiết kế (ví dụ SAP Help cho một số cancel-confirmation APIs ghi nhận **131**), hoặc kèm các chuyển động khác. Chọn thao tác dựa trên **nguồn chứng từ và quan hệ hạch toán thực**, không tự tạo một movement type bất kỳ chỉ để tăng/giảm số tồn.

### 3.4. Trạng thái QM không phải số lượng đã sản xuất

Trong dữ kiện:

- **A1 400 kg** đã đạt; nếu được chuyển vào loại stock sử dụng tự do theo cấu hình thì có thể dùng.
- **A2 200 kg** đã sản xuất nhưng **chưa đạt bước kiểm tra cuối**; nó có thể được quản lý ở **quality inspection stock**, **blocked/hold** hoặc trạng thái kiểm soát khác theo giải pháp, và **chưa tính là hàng khả dụng**.
- **B1 300 kg** đã đạt.

Đừng đồng nhất **tổng receipts** với **unrestricted-use stock**. Nhận hàng A2 vào trạng thái cần kiểm có thể đã tạo **giá trị tồn kho kế toán** nhưng **không thể dùng/giao** trước quyết định QM. Sau reversal và repost, phải đối chiếu cả **stock quantity theo batch** và **inspection lot/status của A2**, không chỉ G/L inventory.

## 4. Baseline cân bằng vật chất và giá trị trước khi phát sinh lỗi

### 4.1. Khối lượng đầu vào 1.000 kg

**Hoạt chất trong nguyên liệu đầu vào chuẩn:**

~~~text
Theo công thức danh nghĩa:
  200 kg NL 50% × 50% = 100 kg hoạt chất
  200 kg NL + 800 kg nước = 1.000 kg mẻ

Theo thực tế NL-40:
  250 kg NL-40 × 40% = 100 kg hoạt chất
  250 kg NL-40 + 750 kg nước = 1.000 kg mẻ

Phiếu cân:
  250.000 g ÷ 1.000 = 250 kg
~~~

Không dùng **200 kg nguyên liệu 50%** làm lượng GI thực khi nhà máy đã chọn **250 kg NL-40 40%**; hai công thức cùng cho 100 kg hoạt chất nhưng vật tư và nước khác nhau. Bồn giới hạn **1.000 kg**, không cộng thêm 250 kg lên 1.000 kg như một thành phần ngoài mẻ.

### 4.2. Đầu ra và hao hụt phải cân bằng

| Đầu ra của ME-20 | Số lượng (kg) | Loại ghi nhận | Bằng chứng yêu cầu |
|---|---:|---|---|
| **SP-A / A1** | **400** | Co-product đạt | Material receipt A1; QM status đạt |
| **SP-A / A2** | **200** | Co-product chờ kiểm | Material receipt A2; QM hold/inspection |
| **SP-B / B1** | **300** | Co-product đạt | Material receipt B1 |
| **PP-20** | **60** | By-product thu hồi | Phiếu nhập phụ phẩm, định giá thu hồi |
| **Hao hụt** | **40** | Loss ghi nhận riêng | Confirmation/scrap/yield reconciliation theo thiết kế |
| **Tổng** | **1.000** | Bằng đầu vào | 400 + 200 + 300 + 60 + 40 |

~~~text
Physical input = 250 + 750                = 1.000 kg
SP-A total     = 400 + 200                =   600 kg
SP-B total     = 300                      =   300 kg
By-product     = 60                       =    60 kg
Process loss   = 40                       =    40 kg
Mass accounted = 600 + 300 + 60 + 40      = 1.000 kg
Unexplained physical difference           =     0 kg
~~~

**Không ghi 40 kg hao hụt thành “stock”.** Đây là chỉ tiêu **đối chiếu khối lượng**, không phải dòng nhập kho của một vật tư ảo. Tùy cấu hình, hao hụt có thể đi qua phase confirmation/scrap và báo cáo yield/loss.

### 4.3. Chi phí ròng của mẻ và phân bổ 3:1

| Hạng mục | Công thức | Giá trị (VND) |
|---|---|---:|
| Chi phí mẻ trước giảm trừ | Dữ liệu tình huống | **12.600.000** |
| Giá trị phụ phẩm PP-20 | 60 × 10.000 | **600.000** |
| Chi phí ròng cho đồng sản phẩm | 12.600.000 − 600.000 | **12.000.000** |
| SP-A theo trọng số 3 phần | 12.000.000 × 3/4 | **9.000.000** |
| SP-B theo trọng số 1 phần | 12.000.000 × 1/4 | **3.000.000** |
| Tổng phân bổ đồng sản phẩm | 9.000.000 + 3.000.000 | **12.000.000** |
| Tổng đầu ra được giải thích về giá trị | 9.000.000 + 3.000.000 + 600.000 | **12.600.000** |

**Giá trị đơn vị tính từ mô hình bài:**

- SP-A: **9.000.000 ÷ 600 = 15.000 VND/kg**.
- SP-B: **3.000.000 ÷ 300 = 10.000 VND/kg**.
- PP-20: **60 × 10.000 = 600.000 VND**.
- A1: **400 × 15.000 = 6.000.000 VND**.
- A2: **200 × 15.000 = 3.000.000 VND**.
- B1: **300 × 10.000 = 3.000.000 VND**.

**Lưu ý kế toán:** Bảng là **cost split/expected financial bridge theo đề**, không tự coi số 15.000 hoặc 10.000 VND/kg là **giá standard price trong material master**. Nếu SAP định giá GR khác do price control, phần chênh phải được giải thích qua **price differences, actual costing hoặc settlement** đúng thiết kế. Không thay giá trị phiếu nhập chỉ để khớp bài khi chính sách valuation khác.

### 4.4. Khả dụng trước và sau QM

| Mốc | A1 SP-A khả dụng | A2 SP-A khả dụng | B1 SP-B khả dụng | Tổng đồng sản phẩm khả dụng |
|---|---:|---:|---:|---:|
| **Sau nhận hàng, trước QM release A2** | **400 kg** | **0 kg**; 200 kg chờ kiểm | **300 kg** | **700 kg** |
| **Sau khi A2 đạt và được giải phóng** | **400 kg** | **200 kg** | **300 kg** | **900 kg** |

Không cộng **PP-20 60 kg** vào tổng **đồng sản phẩm khả dụng** 700/900. Phụ phẩm là dòng riêng và điều kiện sử dụng của phụ phẩm nếu có cũng cần kiểm độc lập.

## 5. Phân tích lỗi nhập 200 kg SP-A vào lô A1 thay vì A2

### 5.1. Trạng thái sai thường đánh lừa báo cáo tổng

Trước khi sửa, tình huống lỗi là **200 kg SP-A đáng lẽ thuộc A2 lại được post vào A1**, trong khi số 400 kg đúng của A1 được giữ nguyên. Để minh họa luồng thao tác, ta **giả sử trong môi trường test có thể xác định một dòng vật liệu nhận sai riêng 200 kg**. Nếu thực tế 600 kg A1 nằm chung một material document line, cách hủy sẽ khác và phải được đánh giá tại mục 6.

| Chỉ tiêu | Expected đúng | Actual sau lỗi | Sai lệch Actual − Expected |
|---|---:|---:|---:|
| **SP-A / A1** | **400 kg** | **600 kg** | **+200 kg** |
| **SP-A / A2** | **200 kg** | **0 kg** | **−200 kg** |
| **Tổng SP-A** | **600 kg** | **600 kg** | **0 kg** |
| SP-B / B1 | 300 kg | 300 kg | 0 |
| PP-20 | 60 kg | 60 kg | 0 |
| Hao hụt | 40 kg | 40 kg | 0 |
| Tổng kể cả hao hụt | **1.000 kg** | **1.000 kg** | **0 kg** |

**Sai lệch gốc nằm ở chiều batch/status, không phải tổng sản lượng.** Một báo cáo chỉ nhóm theo material sẽ thấy 600 kg SP-A và có thể báo PASS giả. Khi batch A1 có trạng thái **đạt**, 200 kg nhập nhầm có thể được gán nhầm khả dụng dù A2 đáng lẽ phải chờ QM. Đây là rủi ro chất lượng và truy xuất nguồn gốc; không phát hành hàng từ phần 200 kg đang tranh chấp.

### 5.2. Sai lệch giá trị theo lô trong mô hình đơn giá bài

| Lô | Expected value (VND) | Actual sai giả định (VND) | Chênh lệch |
|---|---:|---:|---:|
| A1 (SP-A) | 400 × 15.000 = **6.000.000** | 600 × 15.000 = **9.000.000** | **+3.000.000** |
| A2 (SP-A) | 200 × 15.000 = **3.000.000** | **0** | **−3.000.000** |
| **Tổng SP-A** | **9.000.000** | **9.000.000** | **0** |
| B1 (SP-B) | **3.000.000** | **3.000.000** | **0** |
| PP-20 | **600.000** | **600.000** | **0** |
| **Tổng các dòng có giá trị** | **12.600.000** | **12.600.000** | **0** |

**3 triệu VND** ở đây là **giá trị phân bổ sai lô** theo đơn giá mô hình, **không phải** 3 triệu chênh lệch giá thành toàn mẻ hoặc loss. Một báo cáo G/L tổng hợp có thể không thấy vấn đề vì A1 và A2 cùng material/valuation; kiểm **batch-level quantity/value/stock type + QM status** mới phát hiện được.

## 6. Quy trình trước khi hủy: chọn đúng đối tượng và kiểm phụ thuộc

### 6.1. Dừng thao tác downstream có nguy cơ làm mất khả năng đảo

Trước khi reverse:

1. Gắn **hold** theo quy trình chất lượng/warehouse cho **phần 200 kg đang bị gắn sai lô**, ngăn picking, transfer, blending hoặc xuất bán. Nếu lô A1 có 400 kg hợp lệ, không giả định có thể cách ly đúng 200 kg chỉ bằng một flag trên toàn batch; cần **đối chiếu lượng vật lý, HU/bin, stock type** và phương án kho được phê duyệt.
2. Kiểm **đã có goods issue, stock transfer, putaway, warehouse task, batch split, usage decision QM, inspection lot, reservation hay settlement** dựa trên số nhận nhầm chưa.
3. Kiểm posting period: ngày nghiệp vụ **20/06/2026** thuộc kỳ nào và kỳ có còn mở không. Không tự backdate hoặc hủy trong kỳ đóng; lựa chọn correction posting date phải theo FI/MM.
4. Xác định **người xử lý được phép** đảo goods movement, người duyệt QM và kế toán; lưu change/incident ID.
5. Chụp bằng chứng **trước sửa** của process order, dòng material document, batch stock, QM, accounting/controlling; tránh mất dấu khi màn hình đã được cập nhật.

Nếu stock đã tiêu thụ/chuyển đi, **không ép reversal** gây negative stock trái chính sách hoặc phá thông tin lô. Xử lý/sửa các chứng từ downstream hợp lệ theo thứ tự được chuyên viên MM/EWM/QM/FI phê duyệt trước khi quay lại đảo phiếu nguồn. Nếu đã có quyết định QM hoặc batch usage liên quan, xác định tác động và cơ chế huỷ inspection lot/stock posting; không tự ghi đè lịch sử kiểm nghiệm.

### 6.2. Tìm chính xác material document sai

Trong môi trường có quyền, dùng **Material Documents Overview/Display Material Document/Manage Process Orders**, hoặc **MIGO/MB51/CO03-style display** ở phiên bản phù hợp để tìm:

| Trường | Expected khi tìm dòng sai | Chú ý |
|---|---|---|
| Process order | **ME-20** trong tình huống; đối chiếu số order SAP thật | Không giả số ME-20 chính là SAP order number trong mọi hệ thống |
| Material | **SP-A** | Tránh nhầm SP-B và PP-20 |
| Batch đã ghi | **A1** | Đây là batch sai của 200 kg |
| Batch phải ghi | **A2** | Đây là target của repost, phải đủ master/quality attributes |
| Quantity | **200 kg** | So với nguồn cân/confirmation và ledger của batch |
| Plant | **NM01** | Không lấy chứng từ cùng batch ở plant khác |
| Posting date | Theo chứng từ thật của ca **20/06/2026** nếu đúng ngày đã post | Có thể khác entry timestamp; cần kiểm thực tế |
| Document key | **Material document/year/item thực tế** | Bắt buộc để reverse đúng dòng |
| Origin | GR trực tiếp, process message, confirmation, MES hay API | Quyết định cơ chế đảo an toàn |
| Accounting/QM refs | FI journal, inspection lot, QM stock posting, warehouse refs | Xác định tác động downstream |

**Không tìm bằng một mình số 200 kg**: có thể nhiều lô cùng lượng. Phải chứng minh **material + plant + order reference + batch + posting/source key + document item** đồng thời phù hợp.

### 6.3. Chọn đường reversal đúng với nguồn chứng từ

| Trường hợp nguồn thực tế | Quy tắc nghiệp vụ | Bằng chứng sau xử lý |
|---|---|---|
| **GR sai là một material document item 200 kg riêng** | Dùng chức năng **Cancel/Reverse Material Document** có tham chiếu đúng chứng từ/dòng được hỗ trợ | Material document đảo liên kết original, stock A1 giảm 200 |
| **GR A1 600 kg chỉ là một item**, không tách riêng 200 kg | Không khẳng định có thể “cancel as-is chỉ 200”. Xem công cụ có **partial reversal được hỗ trợ** không; nếu không, cần kế hoạch **hủy cả item rồi post lại 400 A1 + 200 A2** với approval | Số lượng, giá trị, audit trail của toàn bộ affected postings |
| **GR do confirmation hoặc process message tự sinh** | Kiểm cơ chế reversal tương ứng, tránh vừa hủy confirmation vừa hủy material doc khiến **double reversal**, hoặc đảo cả GI hợp lệ | Confirmation/process message status, material movement reference, logs |
| **GR có QM inspection lot/warehouse downstream** | Kiểm restrictions, HUs, inspection lot và stock posting trước; xử lý theo thứ tự hợp lệ | Không có stuck/open QM docs hoặc warehouse quantity âm |
| **Phiếu đã settle/period closed** | Dừng để FI/CO/MM xác định correction/adjustment phù hợp, không trực tiếp ép hủy | Change approval, impact to settlement và financial reporting |

**Cơ chế thường gặp:** SAP Help cho PP-PI nói **không sửa trực tiếp material document đã post** mà phải **reverse movement và post lại**, với lịch sử số reversal document. Với luồng cancel confirmation, một số APIs đảo **các goods movements liên quan** và movement type có thể khác cách hủy material document riêng. Vì vậy quyết định “chỉ hủy GR SP-A 200” hay “đảo cả confirmation” phải dựa trên **sự kiện nguồn và những goods movements đã phát sinh**, không là lựa chọn tùy ý của người kiểm thử.

### 6.4. Trường hợp một dòng sai, chứng từ gồm nhiều dòng khác

Một process-order confirmation có thể cùng lúc ghi **consumption, yield, co-products/by-product**. Nếu hủy một **confirmation tổng thể** làm đảo cả các dòng **NL-40, nước, SP-B, PP-20** vốn đúng, có nguy cơ tạo ra nhiều sai khác mới. Trước khi chọn cách hủy, xác định liệu **goods receipt 200 sai** có thể reverse **tách biệt** mà vẫn bảo toàn process confirmation và dữ liệu phase hay không. Nếu không, lập **kế hoạch tái ghi đầy đủ** các dòng affected đã được phê duyệt và kiểm soát **không nhân đôi vật tư đầu vào, sản lượng hoặc cost**.

## 7. Ba mốc đối soát: sai → đảo → ghi lại đúng A2

### 7.1. Mốc T0: đã post sai A1 thay A2

Để minh họa chứng từ, dùng **các nhãn logic**:

- **DOC-OK-400:** dòng nhập đúng **SP-A/A1 400 kg**.
- **DOC-ERR-200:** dòng nhập sai **SP-A/A1 +200 kg**, đáng lẽ vào A2.
- Các goods receipts **SP-B/B1 300 kg** và **PP-20 60 kg** đã có và đúng, không đụng tới.

Đây là **cấu trúc thao tác ví dụ** cho trường hợp có dòng sai riêng; không có số material document thực tế được cung cấp. Tồn sau lỗi: **A1 600, A2 0, B1 300, PP-20 60; hao hụt 40**. Dù mass balance 1.000 kg vẫn đủ, cần đánh lỗi **batch mismatch**, **QM risk** và **giá trị sai lô 3 triệu** trong mô hình.

### 7.2. Mốc T1: đảo đúng 200 kg khỏi A1

Giả sử reversal thành công và không có downstream dependency cản trở:

~~~text
DOC-ERR-200      : SP-A, batch A1, GR +200 kg
DOC-REV-200      : reverse DOC-ERR-200, net A1 -200 kg

A1 after reversal = 600 - 200 = 400 kg
A2 after reversal =             0 kg
SP-A in inventory =           400 kg (tạm thời)
~~~

**Không quyết toán và không tuyên bố đã mất vật chất 200 kg ở T1.** Đây là **trạng thái trung gian** sau đảo, trước khi ghi lại đúng lô. Về khối lượng, SAP đang chỉ có SP-A 400 kg trong receipts, trong khi sản lượng vật lý từ mẻ là 600 kg; thiếu **200 kg ở hệ thống ghi nhận**, không phải hao hụt sản xuất mới. Về giá trị theo mô hình, tổng SP-A ghi nhận còn **6 triệu**, thiếu tạm thời **3 triệu**.

### 7.3. Mốc T2: post lại 200 kg vào A2

Sau khi xác minh master batch A2 và điều kiện QM:

1. Tạo **material receipt mới** với tham chiếu **ME-20, material SP-A, batch A2, quantity 200 kg, UoM kg, plant NM01**, đúng posting period và stock type do QM quy định.
2. Nếu nguồn là MES/process message, cần đảm bảo message ID/correction reference **không chạy lại bản sai**. Tạo hoặc reprocess **một** thông điệp hợp lệ theo cơ chế tích hợp; không cho interface tự tạo thêm 200 kg A1 sau khi tester vừa sửa tay.
3. Lưu **DOC-NEW-A2**, material document/year/item, source reference, accounting document, inspection lot và log post.
4. Đối chiếu **A1 400 kg**, **A2 200 kg**, **SP-A tổng 600 kg**. Không thay đổi B1/PP-20.
5. Kiểm A2 vẫn ở **trạng thái chưa thể xuất sử dụng** trước khi QM có usage decision đạt; không đánh dấu unrestricted chỉ để dashboard hiện đủ 900 kg hàng khả dụng.

~~~text
A1 corrected       = 600 - 200         = 400 kg
A2 corrected       =   0 + 200         = 200 kg
SP-A corrected     = 400 + 200         = 600 kg
SP-B unchanged     =                   300 kg
PP-20 unchanged    =                    60 kg
Process loss       =                    40 kg
Mass accounted     = 600+300+60+40    = 1.000 kg
Unexplained mass   = 1.000-1.000      =     0 kg
~~~

**Không tăng lại SP-A lên 800 kg.** Chỉ cần một **repost 200 kg A2** để thay **receipt sai 200 kg A1** đã bị đảo. Reversing document và reposting document có thể cùng xuất hiện trên báo cáo **movement history**, nhưng **net quantities** phải được kiểm trên kết quả sau khi tính đúng dấu.

### 7.4. Bảng chứng minh cùng một nghiệp vụ qua ba trạng thái

| Đối tượng | T0 sai, trước đảo | T1 sau đảo, trước repost | T2 sau repost đúng | Target |
|---|---:|---:|---:|---:|
| SP-A/A1 (kg) | **600** | **400** | **400** | **400** |
| SP-A/A2 (kg) | **0** | **0** | **200** | **200** |
| **Tổng SP-A receipts (kg)** | **600** | **400** | **600** | **600** |
| SP-B/B1 (kg) | 300 | 300 | 300 | 300 |
| PP-20 (kg) | 60 | 60 | 60 | 60 |
| Hao hụt vật chất (kg) | 40 | 40 | 40 | 40 |
| **Khối lượng giải thích trên hệ thống (kg)** | **1.000** | **800** | **1.000** | **1.000** |
| **SP-A value mô hình (VND)** | **9.000.000** | **6.000.000** | **9.000.000** | **9.000.000** |
| **A1 value mô hình (VND)** | **9.000.000** | **6.000.000** | **6.000.000** | **6.000.000** |
| **A2 value mô hình (VND)** | **0** | **0** | **3.000.000** | **3.000.000** |

**Đọc đúng mốc T1:** 200 kg còn **chưa nhập lại về mặt hệ thống**, do đó đối soát thiếu 200 kg và 3 triệu là **expected temporary discrepancy**. Không đánh dấu một báo cáo chạy trong thời điểm này là “final correct”. Việc chốt chỉ thực hiện sau khi **T2 hoàn tất, QM và tài chính được kiểm**.

### 7.5. Đối chiếu hạch toán 200 kg qua ba chứng từ

Theo **giá phân bổ của ví dụ**, luồng chuyển giá trị giữa hai lô được thể hiện logic như sau:

| Dòng nghiệp vụ | A1 (VND) | A2 (VND) | Tổng SP-A (VND) |
|---|---:|---:|---:|
| Receipt sai +200 A1 | **+3.000.000** | 0 | **+3.000.000** |
| Reversal receipt sai | **−3.000.000** | 0 | **−3.000.000** |
| Repost receipt đúng +200 A2 | 0 | **+3.000.000** | **+3.000.000** |
| **Net của ba movements liên quan** | **0** | **+3.000.000** | **+3.000.000** |

Hàng **“Net của ba movements liên quan”** tính **receipt sai ban đầu, reversal và repost** từ trạng thái *chưa nhập phần 200 kg*, nên cộng ròng **+3 triệu vào A2**. Còn nếu so đúng **T0 (đã nhập sai A1)** với **T2 (đã sửa)** thì thay đổi là **A1 −3 triệu, A2 +3 triệu, tổng SP-A không đổi (0 VND)**. Phải xem cả **DOC-OK-400** và toàn bộ lịch sử; không cộng thêm 3 triệu vào tổng SP-A **9 triệu** ở T2.

**Đối với SAP FI:** các dấu và bút toán của từng movement phụ thuộc **valuation master, price control, account determination, actual costing và posting level**. Bảng trên diễn tả **value lineage theo đơn giá mẫu**, không đại diện nhật ký Nợ/Có cố định cho mọi S/4HANA tenant. Đảm bảo reversal tham chiếu đúng **original FI document**, không ghi manual journal bù vào G/L nếu goods movement reversal/repost đã tạo bút toán hợp lệ.

## 8. Kiểm chứng QM sau khi sửa batch và trước khi giải phóng hàng

### 8.1. Vì sao sửa batch quan trọng hơn một báo cáo tổng?

Khi **200 kg đúng ra ở A2 chờ kiểm** nhưng lại nằm ở **A1 đã đạt**, hệ thống có thể diễn giải số này thành **hàng có thể sử dụng** trước khi được kiểm nghiệm. Thậm chí nếu tồn tiền/tổng lượng đúng, người dùng kho có thể picking sai batch, quá trình phối trộn tiếp theo có thể dùng sai nguyên liệu đầu vào hoặc QA mất trace.

Để nghiệm thu:

| Nội dung QM/MM | Target của nhánh chính | Hành động |
|---|---|---|
| A1 | **400 kg**, trạng thái đã đạt | Xác nhận không còn extra 200 từ DOC-ERR-200 |
| A2 | **200 kg**, vẫn chờ kiểm trước UD | Kiểm inspection lot/reference, stock type đúng |
| B1 | **300 kg**, đã đạt | Không động vào khi sửa SP-A |
| Co-products đã sản xuất | **900 kg** | 600 SP-A + 300 SP-B |
| Co-products khả dụng trước release A2 | **700 kg** | 400 A1 + 300 B1 |
| Co-products khả dụng sau khi A2 đạt | **900 kg** | 400 A1 + 200 A2 + 300 B1 |
| PP-20 | **60 kg phụ phẩm** | Theo dõi riêng, không cộng vào co-products usable |

**Stock type không thể suy ra chỉ từ batch name.** QA cần xem inspection lot, usage decision, stock posting, status và quy trình phê duyệt của **A2**. Nếu GR có inspection-lot creation tự động, reversal/repost có thể tạo/hủy hoặc tham chiếu lại các inspection records theo cấu hình; nếu usage decision đã làm, không tự cho rằng mọi reversal sẽ còn được phép. Mọi thay đổi phải giữ lịch sử, không xóa dấu vết lô.

### 8.2. Khóa không cho giao hay phối trộn phần chưa đạt

Trước khi QM release A2:

- **Chỉ 400 kg A1 + 300 kg B1 = 700 kg đồng sản phẩm khả dụng** trong ca.
- **200 kg A2** là **đã sản xuất nhưng còn chờ QM**, không được tự tính vào 700.
- Không dùng thêm 200 A2 làm nguyên liệu cho lô mới, không chuyển unrestricted nếu chưa có quyết định đạt.
- Không phát hành/settle báo cáo tồn theo lô khi vẫn còn **sai batch, inspection reference hoặc tổng quantity**.

Khi A2 được kiểm tra đạt theo nhánh dữ kiện, tổng khả dụng tăng từ **700 lên 900 kg**. Đây là **chuyển trạng thái được phép dùng**, **không phải sản xuất thêm 200 kg**. Tổng số thành phẩm đã sản xuất **vẫn 900 kg**.

### 8.3. Kiểm tra một nhánh truy xuất tiếp theo: A3, sau khi A2 đã đạt

Biến thể V-A3 phải được **chạy sau khi khôi phục T2** và **QM cho phép dùng A2**:

| Đầu vào phối A3 | Lượng sử dụng | Giá trị mô hình |
|---|---:|---:|
| Từ A1 | **50 kg** | 50 × 15.000 = **750.000 VND** |
| Từ A2 | **30 kg** | 30 × 15.000 = **450.000 VND** |
| **Lô mới A3** | **80 kg** | **1.200.000 VND** theo mô hình không loss/added cost |

Sau chuyển/pha trộn theo giả định **không hao hụt, không thêm chi phí**: A1 **350 kg**, A2 **170 kg**, A3 **80 kg**. Tổng SP-A vẫn **350 + 170 + 80 = 600 kg**; tổng giá trị mô hình **5.250.000 + 2.550.000 + 1.200.000 = 9.000.000 VND**. Lưu **hai parent batches A1 và A2**; một trường free text chỉ ghi “lô A3” không thay **batch where-used/traceability**.

Đây là **test về lineage**, không phải chỉ thị cho phép pha trộn khi A2 chưa được QC giải phóng. Trạng thái khả dụng cuối của A3 còn phụ thuộc quy trình QM áp dụng cho lần phối mới; **không tự coi A3 đã unrestricted** nếu cần kiểm lại.

## 9. Đối soát CO/FI trước khi quyết toán mẻ

### 9.1. Chốt phạm vi kế toán và nguồn số tiền

Trước settlement, xác định **process order, period, company code/plant, valuation area, currency, co-product items, cost apportionment structure, settlement rule, price control và ledger**. Đây là cơ sở để so:

- **Process-order actual costs**, gồm tổng chi phí mẻ **12.600.000 VND** theo đề.
- **Goods receipts** của SP-A, SP-B và phụ phẩm; từng dòng movement, batch/stock type và FI journal (nếu có).
- **Credit phụ phẩm 600.000 VND** và số **12.000.000 VND** được phân bổ cho đồng sản phẩm.
- **Apportionment 3:1** vào SP-A **9.000.000** và SP-B **3.000.000**; co-product item/settlement receiver.
- **Giá trị thực theo S/4HANA**, bao gồm price control, price difference, Material Ledger/actual costing nếu dùng.

**Hai điều kiện độc lập:** (1) số lượng/giá trị tổng có thể tái lập và (2) **đúng batch, QM status, nguồn chứng từ và account**. T0 có thể cân bằng tổng số lượng và tổng tiền nhưng **không** được quyết toán vì 200 kg gắn sai A1/A2. T1 mới đảo, chưa repost thì không được coi chênh 200 kg hoặc 3 triệu là variance/hao hụt thực.

### 9.2. Bảng đối chiếu ba trạng thái theo mô hình chi phí bài tập

| Hạng mục | T0 nhập sai (VND) | T1 sau đảo (VND) | T2 sau ghi đúng (VND) |
|---|---:|---:|---:|
| Chi phí đầu vào ME-20 | **12.600.000** | **12.600.000** | **12.600.000** |
| SP-A total (A1 + A2) | 9.000.000 | **6.000.000** | 9.000.000 |
| SP-B / B1 | 3.000.000 | 3.000.000 | 3.000.000 |
| Giá trị thu hồi PP-20 | 600.000 | 600.000 | 600.000 |
| **Tổng giá trị đầu ra đã ghi nhận** | **12.600.000** | **9.600.000** | **12.600.000** |
| **Khoản đầu ra chưa được giải thích** | **0** | **3.000.000** | **0** |
| Sai lô SP-A? | **Có** | A2 còn thiếu | **Không** |
| Cho phép đi tiếp gate closing? | **KHÔNG** | **KHÔNG** | **Chỉ sau khi đạt các gate còn lại** |

Ở T1, **9,6 triệu** là tổng các đầu ra đã được ghi nhận trong **mô hình phân bổ minh họa**, không phải số dư tài khoản hoặc settlement amount chuẩn cho mọi hệ thống. Ở T0, dù tổng **12,6 triệu** có thể đúng, **batch và kiểm soát QM vẫn sai**. Đây là điểm mà kiểm thử chỉ so G/L total sẽ bỏ sót.

### 9.3. Phân bổ co-products và ranh giới với hạch toán SAP

~~~text
ME-20 gross process cost   = 12.600.000 VND
PP-20 recovery credit      = 60 kg × 10.000 = 600.000 VND
Net co-product cost pool   = 12.600.000 - 600.000
                           = 12.000.000 VND
Approved apportionment     = SP-A : SP-B = 3 : 1
SP-A share                 = 12.000.000 × 3/4 = 9.000.000
SP-B share                 = 12.000.000 × 1/4 = 3.000.000
Expected unallocated pool  = 0 VND (mô hình)
~~~

Theo nguyên lý **joint production** của SAP, actual costs thường tập hợp tại process order header và được phân bổ cho **co-product items** theo **apportionment structure/equivalence numbers**; settlement và xác định WIP/variance cần xem trên từng item. Trong thực tế, **giá GR theo standard price/moving average chưa chắc trùng 15.000 hoặc 10.000 VND/kg của bài**. Phải truy FI/CO và cost splitting theo cấu hình, không ép actual SAP FI GR thành đúng bảng bằng cách sửa thủ công chứng từ.

### 9.4. Bộ gate trước khi chạy settlement

| Gate | Điều kiện cần có | Bằng chứng |
|---|---|---|
| **C01 – Recipe/Input** | CT-02 hiệu lực; NL-40 hợp lệ; 250 kg NL-40 + 750 kg nước | Version, batch, phiếu cân |
| **C02 – Mass** | 600 + 300 + 60 + 40 = **1.000 kg** | Goods movements và loss/yield confirmations |
| **C03 – Reverse** | Đã đảo **đúng** phần receipt sai 200 kg A1, có tham chiếu original | Original/reversal material document numbers/year/items |
| **C04 – Repost** | A1 **400**, A2 **200**, SP-A **600**, không duplicate | New GR đúng A2 và stock report theo batch |
| **C05 – QM** | A2 **chờ kiểm** trước UD và không bị nhầm là unrestricted | Inspection lot, stock type, QM history |
| **C06 – Other outputs** | B1 **300**, PP-20 **60**, hao hụt **40** giữ nguyên | Co-/by-product receipts và loss |
| **C07 – Cost** | Pool **12m**, split SP-A **9m**, SP-B **3m**, credit PP-20 **600k** | Apportionment, co-product items, CO actuals |
| **C08 – FI/valuation** | Giá trị theo valuation rule được giải trình, đúng kỳ và G/L | FI journals, price differences, settlement rules |
| **C09 – Integration** | Không còn lỗi QM/EWM/MES và message retry sinh trùng | Message IDs, posted document list, logs |
| **C10 – Approval** | Có sign-off của PP-PI/MM/QM/CO-FI theo quy trình | Reconciliation sheet + reviewer/timestamp |

**Không coi C01–C10 là các status code SAP cố định.** Đây là acceptance gates của bài. Chỉ khi T2 đúng và các gate được xác nhận mới tiếp tục xử lý closing/settlement theo lịch và quyền thực tế.

## 10. Biến thể độc lập: bỏ phiếu phụ phẩm PP-20

### 10.1. Không kết hợp mặc định với lỗi batch A1/A2

Hồ sơ **nha-may** có một negative test riêng: **bỏ phiếu nhập 60 kg phụ phẩm PP-20**. Trước khi chạy biến thể này, **khôi phục baseline đúng A1=400, A2=200, B1=300**; đừng để đồng thời còn sai 200 kg A1/A2.

| Chỉ tiêu | Baseline | Không nhập PP-20 | Sai lệch |
|---|---:|---:|---:|
| SP-A | 600 kg | 600 kg | 0 |
| SP-B | 300 kg | 300 kg | 0 |
| PP-20 | **60 kg** | **0 kg** | **−60 kg** |
| Hao hụt | 40 kg | 40 kg | 0 |
| **Mass accounted** | **1.000 kg** | **940 kg** | **−60 kg** |
| Credit phụ phẩm | **600.000 VND** | **0** | **−600.000 VND** |

Nếu PP-20 chưa có phiếu, tổng chỉ **600 + 300 + 40 = 940 kg**. Lúc đó thiếu **60 kg vật chất đã thu hồi** và **600.000 VND credit**; không tự tăng A/B để bù. Phải **post đúng PP-20 60 kg**, với order reference/định giá thích hợp. Nếu movement đã tồn tại mà báo cáo chưa thấy, kiểm account, kỳ, stock type và report filters **trước khi tạo phiếu mới**.

**Chốt giá thành bị ảnh hưởng:** Tỷ trọng 3:1 của net cost pool **12 triệu** chỉ phù hợp khi đã ghi credit **600k**. Khi phụ phẩm bị bỏ sót, không được chạy settlement với nguồn chi phí sai rồi giải thích bằng manual journal hoặc thay đổi tỷ trọng. Đây là **lỗi phiếu phụ phẩm**, khác với lỗi **sai lô SP-A**, phải mở defect và retest riêng.

### 10.2. Biến thể chi phí 2:1 không phải cách sửa batch

Một test khác thay tỷ trọng đã duyệt 3:1 bằng **2:1**, giữ cost pool12m:

| Tỷ trọng | SP-A | SP-B | Tổng |
|---|---:|---:|---:|
| **3:1 chuẩn của ME-20** | **9.000.000** | **3.000.000** | **12.000.000** |
| **2:1 thử riêng** | **8.000.000** | **4.000.000** | **12.000.000** |

Giữ đúng **trọng số 3:1** cho ca sửa A2. Không dùng **8m/4m** của test 2:1 làm kết quả dự kiến của bài chính; việc đổi trọng số là test cấu hình **apportionment**, không giải quyết sai batch hoặc QM.

## 11. Chẩn đoán khó khăn khi đảo/ghi lại và điểm đứt liên phân hệ

| Triệu chứng | Nguyên nhân cần xác minh | Hành động |
|---|---|---|
| Receipt sai A1 nằm chung một dòng **600 kg** | Không có item riêng 200 kg | Kiểm partial reversal có được hỗ trợ; nếu không, cancel/repost đủ 400 A1 + 200 A2 theo approval |
| Không thể đảo vì A1 stock không đủ | Hàng đã cấp/transfer/warehouse task | Truy batch where-used, dependent postings, xử lý theo thứ tự |
| Không thấy batch A2 khi post | Batch master/classification hoặc điều kiện QM chưa đủ | Sửa master sau kiểm chứng và đúng phân quyền |
| Reversal làm mất/đổi inspection lot | QM inspection type/origin, UD đã làm hoặc stock posting phụ thuộc | QM owner kiểm nguồn inspection và audit trail; không xóa lịch sử |
| Confirmation cancellation đảo cả GI và SP-B | Goods movements liên kết cùng process confirmation | Không cancel mù quáng; xác định phạm vi, reprocess các dòng affected theo kế hoạch |
| MES gửi lại receipt 200 A1 cũ | Message correlation/retry không idempotent | Chặn retry trùng, so SAP material documents với source events |
| Tồn batch đúng nhưng journal value không khớp giá mô hình | Standard/actual price, moving average, ML, posting date | Reconcile valuation + FI/CO, không sửa lượng đúng |
| Order actual/co-product allocation khác 9/3 | Apportionment, source structure, cost posting, by-product credit | Kiểm cấu hình và receivers, không điều chỉnh batch để che lỗi cost |
| PP-20 thiếu 60 kg và credit 600k | Thiếu by-product GR hoặc hệ thống ghi nhầm vật tư | Kiểm log và post bổ sung **đúng PP-20**, không tăng A/B |
| A2 200 kg nhìn như unrestricted khi chưa kiểm | Thiếu QM stock control hoặc master/status mapping sai | Ngăn xuất dùng, kiểm inspection lot/type/UD |
| Chênh ở kỳ đảo khác kỳ nhập | Period closed, posting date/ledger khác | FI/CO và MM phê duyệt correction theo kỳ, đối soát cả hai |

**Không tự coi batch-to-batch transfer là đã sửa được nguồn receipt.** Một stock transfer có thể làm A1=400 và A2=200 trên báo cáo tồn, nhưng chứng từ GR gốc có thể vẫn ghi A1, QM inspection lot không đúng nguồn và quá trình MES tiếp tục phát lại lỗi. Đề bài yêu cầu **reverse sai rồi repost**, hoặc phương án thay thế có approval/audit trail khi reversal bị hạn chế; không đánh PASS chỉ vì hiện tại có đúng hai số tồn.

### 11.1. Cây quyết định

~~~mermaid
flowchart TD
    A["ME-20 A1=600, A2=0<br/>Target A1=400, A2=200"] --> B{"Đã xác định đúng<br/>material document item?"}
    B -- "Chưa" --> C["Tìm origin, year/item,<br/>batch, order, MES message"]
    B -- "Có" --> D{"Có downstream stock/QM/EWM<br/>cản reversal?"}
    D -- "Có" --> E["Containment, phê duyệt sequence<br/>và xử lý phụ thuộc"]
    D -- "Không" --> F["Reverse theo nguồn posting<br/>không đảo nhầm các dòng khác"]
    F --> G["T1: A1=400, A2=0<br/>Chưa chốt"]
    G --> H["Repost SP-A A2 +200<br/>đúng QM stock status"]
    H --> I["T2: A1=400, A2=200<br/>SP-A=600"]
    I --> J{"Mass/value/QM/CO/FI<br/>và approval đã đạt?"}
    J -- "Không" --> K["Defect và retest<br/>NO-GO settlement"]
    J -- "Có" --> L["Closing/settlement<br/>theo kế hoạch đã duyệt"]
~~~

### 11.2. Không chạy retry hoặc reversal hai lần

Trước khi retry do giao diện báo timeout, **tra cứu material document trên SAP**, không mặc định lần gửi trước chưa post. Cùng một receipt 200 kg có thể đã được xử lý nhưng hệ thống trung gian thiếu response; resend thiếu idempotency sẽ cộng **200 kg lần hai**. Tương tự, nếu đã reverse original 200 kg, một yêu cầu đảo thứ hai phải bị kiểm soát. Lưu **source event ID, original material doc, reversal doc, new GR doc, message processing status** và người phê duyệt.

## 12. Bộ ca kiểm thử UAT (26 ca)

| ID | Given — dữ kiện | When — thao tác | Then — expected |
|---|---|---|---|
| **PI-ME20-01** | CT-02 hiệu lực từ 18/06 | Kiểm recipe ngày20/06 | CT-02 hợp lệ |
| **PI-ME20-02** | NL-40 40%, NL-39 hết hạn, NL-41 chưa duyệt | Kiểm nguyên liệu chọn | Chỉ NL-40 dùng được theo ca |
| **PI-ME20-03** | Target 100 kg hoạt chất | Tính input | 250kg NL-40 + 750kg nước = **1.000kg** |
| **PI-ME20-04** | Phiếu cân250.000g | Đổi UoM | **250kg**, không phải 250.000kg |
| **PI-ME20-05** | A1=400, A2=200, B1=300, PP20=60, loss40 | Reconcile mass | **1.000kg**, gap0 |
| **PI-ME20-06** | Cost12,6m, byproduct60×10k | Reconcile pool | Credit600k, net **12m** |
| **PI-ME20-07** | Ratio3:1 | Tính cost shares | A**9m**, B**3m** |
| **PI-ME20-08** | Sai receipt200 A1 thay A2 | So batch stock | A1**600**, A2**0** ⇒ FAIL_BATCH |
| **PI-ME20-09** | Có document item sai200 riêng | Trace origin và posting | Đúng doc/year/item, batch, order và refs |
| **PI-ME20-10** | Original sai đã xác minh | Reverse đúng receipt200 | Reversal ref, A1 **600→400** |
| **PI-ME20-11** | Sau đảo, chưa repost | Thử chốt settlement | **NO-GO**: thiếu200kg và 3m value |
| **PI-ME20-12** | T1 A1=400,A2=0 | Post SP-A A2 +200 | A1**400**, A2**200**, SP-A**600** |
| **PI-ME20-13** | A2 chờ QM | Kiểm inspection/status | 200kg A2 chưa unrestricted |
| **PI-ME20-14** | A1=400 đạt, B1=300 đạt | Tính available | **700kg** trước QM A2 |
| **PI-ME20-15** | A2 có UD đạt | So status/availability | **900kg** available, không tăng produced |
| **PI-ME20-16** | T2 đúng batch | So value mô hình | A1**6m**, A2**3m**, SP-A**9m** |
| **PI-ME20-17** | T2 + các đầu ra khác đúng | So toàn mẻ | **1.000kg**, 12,6m giải thích đủ |
| **PI-ME20-18** | Một item nhập sai 600 A1 | Thử partial reversal không được hỗ trợ | Không tự hủy 200; lập kế hoạch xử lý approved |
| **PI-ME20-19** | GR từ confirmation có GI/co-products liên quan | Xem phạm vi đảo | Không đảo nhầm B1/PP-20/consumption |
| **PI-ME20-20** | MES gửi lại receipt200 sai | Test idempotency | Không tạo thêm 200kg A1 hay FI trùng |
| **PI-ME20-21** | Reset baseline, bỏ PP20 | Chạy V-BYP | **940kg**, thiếu60kg/credit600k |
| **PI-ME20-22** | V-BYP đang thiếu PP20 | Post by-product đúng | PP20**60kg**, credit**600k**; A/B không đổi |
| **PI-ME20-23** | Reset baseline, đổi thử ratio2:1 | Recalculate cost | A**8m**, B**4m**, total12m; tách nhánh |
| **PI-ME20-24** | T2 và A2 đã đạt QM | Phối A1 50 + A2 30 thành A3 80 | A1**350**, A2**170**, A3**80**, giữ hai lô cha |
| **PI-ME20-25** | T2 đúng, FI GR khác cost/kg bài tập | So valuation/price differences | Phân biệt price control và cost split, không sửa giá tùy tiện |
| **PI-ME20-26** | C01–C10 đã đạt | Review trước settlement | Có sign-off PP-PI/MM/QM/CO; mới cho phép chốt |

**Mỗi UAT cần lưu:** case ID, ME-20/SAP actual process-order key, plant NM01, ngày/period, source event, material/year/item original/reversal/repost, batch, stock type, quantity/UoM, accounting references, valuation rules, QM inspection reference, expected/actual, status, defect ID, retest evidence và reviewer. Không tổng hợp ca phụ phẩm hay A3 vào cùng snapshot nhánh sửa A2 nếu không chủ ý mở rộng scope.

## 13. Mô hình kiểm chứng tự động, không truy vấn sửa bảng sản xuất

### 13.1. Dữ liệu tối thiểu để đối soát

Một chương trình kiểm soát chỉ nên đọc dữ liệu qua **report, CDS view/API được hỗ trợ, exports hoặc monitoring layer được phê duyệt**. Không dùng script viết trực tiếp vào stock/ACDOCA/material-document tables; post và reverse luôn phải thông qua ứng dụng/quy trình SAP được cấp quyền.

~~~text
ScenarioBaseline {
  context_id: "nha-may",
  batch_process: "ME-20",
  plant: "NM01",
  date: "2026-06-20",
  recipe: "CT-02",
  feedstock_lot: "NL-40",
  input_raw_kg: 250,
  input_water_kg: 750,
  outputs_kg: {SP_A_A1: 400, SP_A_A2: 200, SP_B_B1: 300,
               byproduct_PP20: 60, loss: 40},
  pre_byproduct_cost_vnd: 12600000,
  byproduct_credit_vnd: 600000,
  apportionment: {SP_A: 3, SP_B: 1}
}

MovementEvidence {
  sap_process_order_key
  original_material_document, year, item
  reversal_material_document, year, item
  new_receipt_material_document, year, item
  material, batch, plant, storage_location, stock_type
  signed_quantity_kg, posting_date, movement_type
  fi_journal_reference, qm_inspection_lot, source_message_id
  processing_status, retest_timestamp, reviewer
}
~~~

### 13.2. Pseudocode kiểm tra nguyên tắc “đã đảo rồi ghi lại”

~~~text
movements = read_supported_posted_movements(order="ME-20", plant="NM01")
movements = match_originals_reversals_and_reposts(movements)

# Sum có dấu, không cộng trị tuyệt đối của cả original và reversal.
net_by_material_batch = aggregate_signed_movements(movements)

assert net_by_material_batch["SP-A","A1"] == 400
assert net_by_material_batch["SP-A","A2"] == 200
assert net_by_material_batch["SP-B","B1"] == 300
assert net_by_material_batch["PP-20"] == 60
assert reported_process_loss_kg("ME-20") == 40

assert 250 + 750 == 400 + 200 + 300 + 60 + 40
assert 12600000 - 600000 == 12000000
assert 12000000 * 3 / 4 == 9000000
assert 12000000 * 1 / 4 == 3000000

assert has_linked_reversal_for_wrong_A1_200()
assert has_one_valid_repost_for_A2_200()
assert no_duplicate_MES_or_confirmation_goods_movement()
assert A2_is_not_unrestricted_before_QM_approval()
assert all_valuation_and_CO_FI_reconciliations_explained()
~~~

**Giới hạn pseudocode:** Không phải mã ABAP/API thật; các hàm kiểm tra và stock categories phải triển khai theo SAP edition, document model, vật tư/QM và nguồn posting. Dòng **all_valuation...** mang ý nghĩa *đối chiếu giá thực tế theo price control*, không so cứng toàn bộ FI journal với đơn giá mẫu 15.000/10.000 nếu valuation của hệ thống không dùng chúng.

### 13.3. Bảo vệ trước ba lỗi “PASS giả”

1. **Chỉ đọc snapshot tồn sau sửa:** A1/A2 có thể đúng sau **stock transfer**, nhưng original GR vẫn sai. Phải kiểm **original → reversal → new receipt** và QM lineage.
2. **Chỉ so total material:** SP-A luôn có thể bằng 600 ở cả T0 và T2. Bắt buộc đối chiếu **batch/stock type/inspection lot**.
3. **Chỉ so total cost:** 9m SP-A + 3m SP-B + 0,6m PP-20 bằng 12,6m ở T0 nhưng **sai lô và rủi ro xuất dùng**; không biến một số tổng đúng thành kết luận sổ sách và chất lượng đều đúng.

## 14. Bài thực hành tự đánh giá

### Phần A — Reversal và tái nhập đúng lô

1. Vì sao SP-A total vẫn **600 kg** dù thực tế A1 chứa **600 kg**, A2 **0 kg**?
2. Trước khi reverse cần tìm những khóa nào để không hủy nhầm chứng từ B1 hoặc PP-20?
3. Tại trạng thái **T1**, A1 và A2 có số lượng nào? Có được chuyển phần 200 kg tạm thời chưa post thành **hao hụt mới** không?
4. Sau **T2**, A1 và A2 còn bao nhiêu? Trong hai lô này, lô nào cần giữ chờ kiểm?
5. Nếu một material document line chứa **600 kg A1**, có thể hủy “as-is” riêng đúng 200 kg mà không kiểm chức năng hủy một phần không?
6. Vì sao không hủy cả process confirmation nếu chưa biết nó đã tự tạo những goods movements nào?
7. Vì sao **batch-to-batch transfer 200 kg** có thể chưa đủ để nghiệm thu yêu cầu **đảo phiếu nhập sai lô**?

### Phần B — Mass balance và giá trị

1. Công thức chuẩn 200 kg nguyên liệu 50% tương đương bao nhiêu kg nguyên liệu NL-40 40% để giữ **100 kg hoạt chất**? Nước thay đổi thế nào?
2. **250.000 g** bằng bao nhiêu kg? Có vượt bồn 1.000 kg nếu thêm đúng lượng nước thực tế không?
3. Kiểm tổng **SP-A 600, SP-B 300, PP-20 60, loss 40** có bằng đầu vào không?
4. Tính credit phụ phẩm, net cost pool, phân bổ **3:1**, và giá trị mô hình của A1/A2/B1.
5. Trước khi QM duyệt A2, tổng **co-products usable** là bao nhiêu? Sau khi duyệt là bao nhiêu? Vì sao không cộng 60 kg by-product?
6. Trong biến thể độc lập **bỏ PP-20**, số khối lượng và giá trị còn thiếu trong đối soát là bao nhiêu?
7. Nếu kiểm cấu hình tỷ trọng **2:1** trên bản sao, số phân bổ SP-A và SP-B là bao nhiêu? Được dùng nó để sửa batch A2 không?

### Phần C — Liên kết và điều kiện quyết toán

1. Sau khi A2 được QC release, phối **50 kg A1 + 30 kg A2 → A3 80 kg**. Bao nhiêu kg còn trong A1/A2, và tổng SP-A có đổi không?
2. Giá trị mô hình của 80 kg A3 khi không có loss/added cost là bao nhiêu?
3. FI đang định giá hàng theo standard price khác 15.000 VND/kg SP-A trong bài. Có được báo lỗi giá trị FI ngay không?
4. Hãy nêu ít nhất **năm gate** phải qua trước settlement. Cho một ví dụ **tổng giá trị đúng nhưng NO-GO**.

<details>
<summary><strong>Đáp án và lập luận</strong></summary>

**Phần A**

1. A1 **thừa 200** và A2 **thiếu 200**, hai lỗi bù trừ khi gộp SP-A theo material. Batch và QM vẫn sai.
2. Process order, material SP-A, plant NM01, document number/year/item, source confirmation/message, batch A1, quantity 200, posting period, reversal/QM/FI/warehouse references.
3. T1: **A1 400, A2 0, SP-A đang post 400 kg**; 200 chưa repost là **khoảng thiếu tạm trên hệ thống**, không phải loss. Hao hụt mẻ **vẫn 40 kg**.
4. T2: **A1 400, A2 200**; A2 cần chờ QM, không được cho unrestricted trước khi đạt.
5. **Không được mặc định.** Cancel document “as-is” có thể đảo toàn item; kiểm partial reversal hoặc phê duyệt hủy toàn item/repost lại 400 và 200 theo đúng nguồn.
6. Vì process confirmation có thể sinh **consumption, SP-B/B1, PP-20**; hủy rộng có thể đảo dữ liệu đúng. Cần xem từng related movement.
7. Stock transfer có thể thay balance hiện tại nhưng không nhất thiết sửa **origin GR, QM inspection lot, integration event và audit trail** của receipt sai.

**Phần B**

1. **250 kg NL-40 × 40% = 100 kg hoạt chất**, thay 200 kg ×50%; lượng nước **750 kg** thay 800 kg.
2. **250 kg**; tổng 250+750 = **1.000 kg**, bằng sức chứa bồn.
3. **600+300+60+40 = 1.000 kg**, chênh **0**.
4. PP-20: **60×10.000=600.000**; pool **12.600.000−600.000=12.000.000**; A **9.000.000** (A1 **6.000.000**, A2 **3.000.000**), B1 **3.000.000 VND**.
5. Trước QM **400+300=700 kg**, sau QM **400+200+300=900 kg**. PP-20 là **phụ phẩm**, không thuộc tổng đồng sản phẩm.
6. **940 kg** có lời giải; còn thiếu **60 kg PP-20** và **600.000 VND** credit.
7. Theo ratio2:1, SP-A **8 triệu** và SP-B **4 triệu**, tổng12 triệu. Đây là thử cấu hình độc lập, không thay ratio3:1 hoặc batch correction.

**Phần C**

1. A1 **350 kg**, A2 **170 kg**, A3 **80 kg**, lưu hai lô cha; tổng SP-A **350+170+80 = 600 kg**.
2. 80×15.000 = **1.200.000 VND** theo giả định không thêm chi phí và cùng đơn giá phân bổ.
3. **Không.** Kiểm price control, valuation, journal/price differences và settlement rule; 15.000 là **cost rate của mô hình học tập**.
4. Ví dụ: recipe/inputs đúng; reverse original đúng; repost A2 đủ; QM status; mass balance; PP-20 credit; apportionment; FI valuation; duplicate detection; approval. T0 **total12,6 triệu đúng nhưng A1/A2 sai** ⇒ **NO-GO**.

</details>

## 15. Checklist SAP Functional trước settlement ME-20

- [ ] Sử dụng đúng **nha-may / NM-06 / ME-20 / NM01 / 20/06/2026**; không cộng dữ kiện MO-06, SO-M6, MX-01 hoặc PM-22.
- [ ] **CT-02** hiệu lực 18/06, **NL-40 40%** đã đạt và hạn30/06; không dùng NL-39 hết hạn hoặc NL-41 chưa được duyệt.
- [ ] Phiếu cân **250.000 g = 250 kg**, thêm **750 kg nước**, tổng **1.000 kg**, hoạt chất100 kg.
- [ ] Đã định danh đúng **source/material document item** nhận sai 200 kg SP-A/A1 và kiểm dependent QM/WM/EWM/FI.
- [ ] Có **reversal document liên kết original** và **repost duy nhất 200 kg đúng SP-A/A2**, không tạo extra 200 tại A1 hoặc double FI postings.
- [ ] Sau T2: **A1 400 kg, A2 200 kg, SP-A 600 kg**; không nhầm tổng đúng với batch đúng.
- [ ] **B1 300 kg, PP-20 60 kg, loss 40 kg** không bị thay đổi trong sửa A1/A2; mass-accounted **1.000 kg**.
- [ ] A2 **còn chờ kiểm** trước UD; co-products usable **700 kg**; sau QM release mới **900 kg**.
- [ ] Credit PP-20 **600.000**, net cost pool **12.000.000**, split ratio3:1 ⇒ SP-A**9.000.000**, SP-B**3.000.000** được xác nhận.
- [ ] Giá trị theo lô trong mô hình **A1 6m, A2 3m, B1 3m**; nếu FI khác, đã giải thích bằng **material valuation/price control/settlement**.
- [ ] Các test **bỏ PP-20**, **ratio2:1** và **pha A3** đã reset baseline, không cộng kết quả giữa nhánh.
- [ ] Không còn integration retry, inspection-lot mismatch, stock/quality change hoặc posting-period issue làm sai dữ liệu.
- [ ] Có before/after snapshots **T0/T1/T2**, material document refs, QM/CO/FI evidence, defect closure và business sign-off.
- [ ] **Chỉ chuyển sang settlement** khi toàn bộ control gates được duyệt theo kỳ và quyền thực tế.

**Kết luận:** Sửa sai lô thành công phải chứng minh **200 kg đã đảo khỏi receipt sai A1 và nhập đúng A2 với audit trail**, **mass balance 1.000 kg**, **tổng chi phí 12,6 triệu và phân bổ 9/3 triệu đúng tình huống**, đồng thời **A2 chưa được giải phóng trước khi QM duyệt**. Kết quả tổng SP-A vẫn 600 kg hoặc tổng cost vẫn 12,6 triệu **chưa đủ** để kết luận đã khắc phục lỗi.

## 16. Nguồn SAP chính thức để đối chiếu khi triển khai

Những tài liệu này giải thích **nguyên lý SAP chuẩn**, không thay hướng dẫn theo edition/release, cấu hình PP-PI, QM/EWM và FI/CO của doanh nghiệp:

1. [SAP Learning — Using Process Orders](https://learning.sap.com/courses/cost-object-controlling-in-sap-s-4hana/using-process-orders): process order phases, co-products/by-products, apportionment và settlement.
2. [SAP Learning — Performing Preliminary Costing for Process Orders](https://learning.sap.com/courses/cost-object-controlling-in-sap-s-4hana/performing-preliminary-costing-for-process-orders): co-product costing, equivalence numbers, apportionment structures và settlement rules.
3. [SAP Help — Reversing of Goods Movements](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/21aead0c98bd4755abdacd91c99e3393/578abf53f106b44ce10000000a174cb4.html): đảo goods movements của process order, log và re-posting.
4. [SAP Help — Cancellation of Goods Movements](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e72f747389b340229f7fa343975bfa57/7bdbc353b677b44ce10000000a174cb4.html): cancel material document, giới hạn “as-is” và reversal movement types.
5. [SAP Help — Co- and By-Products](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2bba750d1e124e1ea2a039bb1cd9b6c5/af04b753128eb44ce10000000a174cb4.html): co-product items và by-product valuation trong joint production.
6. [SAP Learning — Processing Inspection Lots for Goods Receipt from Production](https://learning.sap.com/courses/performing-quality-management-in-production/processing-of-inspection-lots-for-the-goods-receipt-for-the-production-order_df917051-61e8-48a4-b0c9-9e5eb5678406): inspection origin, stock type và usage decision sau sản xuất.
7. [SAP Learning — Using the Inspection Lot](https://learning.sap.com/courses/applying-sap-s-4hana-quality-management/using-the-inspection-lot_e117d3a1-e7ce-4aad-9246-c0f176f8e388): inspection lot lifecycle, batch, inventory postings và QA disposition.
8. [SAP Help — Cancel Confirmation (Process Orders API)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d35113ee62644d3abee1aaec148291d9/5779eea65d7f4c32a036ea23b7a9812e.html): cancel confirmation có thể đảo các goods movements liên quan, phải chống double reversal.
9. [SAP Help — Creating Goods Receipts, SAP Digital Manufacturing](https://help.sap.com/docs/sap-digital-manufacturing/execution/creating-goods-receipt-95b80983c3174ce1a9cb6caef8a678e7): receipt hàng sản xuất, co-/by-products, batches và integration.

> **Giới hạn áp dụng:** Dữ liệu và phép tính **ME-20** là tình huống học tập từ **nha-may**, không phải màn hình SAP thật. Phương pháp đảo/ghi lại phải tuân theo nguồn posting, **movement type, QM/EWM dependencies, quyền thao tác, kỳ kế toán và valuation policy**. Chỉ khi **batch/quantity/QM/financial lineage** đã đúng và có approval thì mới đủ điều kiện tiếp tục quyết toán.
