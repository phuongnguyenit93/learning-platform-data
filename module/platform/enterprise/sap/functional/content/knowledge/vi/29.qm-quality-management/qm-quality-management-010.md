# Kiểm tra lô tái kiểm và điều kiện đưa hàng trở lại tồn có thể sử dụng

## 1. Tại sao “đã tái kiểm đạt” chưa đủ để cho xuất hàng?

Trong sản xuất, một nhóm sản phẩm lỗi có thể được làm lại (*rework*), kiểm tra lần hai (*reinspection*) và được chấp nhận. Nhưng **kết quả kiểm tra đạt**, **quyết định sử dụng (usage decision – UD)**, **nhập thành phẩm** và **tồn có thể sử dụng** là những sự kiện khác nhau. Nếu nhầm lẫn, SAP có thể hiển thị kết quả chất lượng đúng trong khi kho chưa có hàng unrestricted-use, hoặc kho đã đưa hàng ra giao trước khi được người có thẩm quyền giải phóng.

Bài học thuộc chương **Quản lý chất lượng SAP QM**, trong dịch vụ **SAP_FUNCTIONAL**. Phạm vi của dịch vụ là cấu hình và kiểm chứng nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là **xác định đúng lô/nhóm hàng cần tái kiểm, kiểm soát điều kiện release, truy từ chứng từ QM sang PP/MM và chứng minh hàng thực sự có thể sử dụng**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **rework confirmation**, **QM inspection results**, **UD**, **QM stock posting** và **goods receipt thành phẩm**.
2. Kiểm tra một inspection lot có đúng **material, plant, batch, origin, đối tượng nguồn, số lượng, đặc tính và trạng thái** không.
3. Thiết kế quy tắc “**chỉ release phần đạt**”, giữ phần chưa kiểm/không đạt ngoài tồn có thể sử dụng theo chính sách.
4. Truy vết nhóm thành phẩm tái kiểm đến **lô linh kiện thay thế**, xác định đúng phạm vi cách ly khi phát hiện lỗi muộn.
5. Đối soát số lượng **PP yield/scrap ↔ QM accept/reject ↔ MM stock/GR/PGI**; kiểm tra tác động FI/CO mà không cộng trùng.
6. Viết các test case dương tính, âm tính, biên, gửi thông điệp lặp và chứng minh **không có material movement trái phép**.

> **Giới hạn sản phẩm:** Tên app, transaction code, inspection lot origin, loại inspection, cách post tồn, stock type, movement type và liên kết giữa PP–QM–MM phụ thuộc SAP ERP/ECC, S/4HANA, cấu hình QM, định giá, batch management và quyền truy cập. Ví dụ dưới đây nêu **yêu cầu kiểm chứng**, không áp đặt một quy trình transaction hay một tài khoản FI cố định cho mọi hệ thống.

## 2. Nguồn tình huống nha-may: chọn đúng nhánh

**PRACTICE_CONTEXT_ID = nha-may**; dữ liệu thực hành **NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy**, nhà máy **NM01**, tháng **06/2026**, giờ Việt Nam. Các mã lệnh, lô và chứng từ là định danh bài tập; **bỏ qua thuế**.

Bài dùng hai phạm vi **tách biệt**:

1. **Ca chính – MO-06:** lắp ráp 100 bộ V6, làm lại 6 bộ, **tái kiểm 5 đạt và 1 loại**, GR 95, PGI 30; truy lô thành phẩm TP-14/TP-16 để xử lý cảnh báo chất lượng của G-16.
2. **Ca minh họa bổ sung độc lập – ME-20/A2:** đồng sản phẩm SP-A có **200 kg A2 chờ kiểm**; kiểm tra điều kiện giải phóng để đối soát tồn đồng sản phẩm khả dụng **700 → 900 kg**. Ca ME-20 dùng đơn vị **kg**, không cộng với các bộ V6 hoặc với chi phí MO-06.

Các nhánh **thu hồi TH-14**, **trả nhà cung cấp IQ-06/RTV-06**, **MTO SO-M6**, **lập lịch máy MX-01** và **PM-22** không được ghép số vào hai phép đối soát trên. Nếu lấy một nhánh để chạy test khác, phải **khôi phục baseline riêng** trước khi thực thi.

## 3. Tái kiểm là một mắt xích trong chuỗi chứng từ, không phải một nút bấm

### 3.1. Sáu khái niệm dễ bị lẫn

| Khái niệm | Phản ánh sự kiện gì? | Có tự làm hàng trở thành tồn khả dụng không? |
|---|---|---|
| **PP confirmation** | Ghi nhận công đoạn, sản lượng, thời gian, scrap hoặc rework trên order | **Không tự suy ra** hàng đã GR hoặc đạt QM |
| **Rework** | Sửa lỗi/thay linh kiện trên đơn vị sản phẩm chưa đủ điều kiện | Không; phải xem kết quả kiểm tra lại |
| **Inspection lot** | Đối tượng tập hợp yêu cầu/kết quả kiểm tra, gắn nguồn phát sinh | Không; lot mở không chứng minh chấp nhận |
| **Inspection results** | Kết quả đo, định tính/định lượng và trạng thái đặc tính | Không; kết quả đạt có thể chưa có UD/phê duyệt |
| **Usage decision (UD)** | Quyết định sử dụng/không sử dụng theo catalog và quyền | **Chưa chắc** thay đổi stock type hoặc tạo GR |
| **Material document / stock posting** | Ghi nhận chuyển động vật tư giữa các loại tồn hoặc nhập/xuất | Phải tra đúng movement, quantity, trạng thái và stock type |

Ví dụ, **90 bộ đạt từ lần đầu** vào ngày 15/06 trong MO-06 **vẫn đang chờ nhập kho** theo dữ kiện. Không thể chỉ xem PP confirmation rồi kết luận đã có 90 bộ tồn unrestricted-use. Tương tự, **6 bộ làm lại** ngày 16 chưa được tính thành 6 bộ tốt ngày đó; tới ngày 17, chỉ **5 đạt, 1 loại**.

### 3.2. Hai cách biểu diễn tình trạng hàng cần phân biệt

1. **Hàng đang trong quá trình sản xuất/rework:** chưa có FG goods receipt; kiểm soát bằng trạng thái order, confirmation, kết quả chất lượng và quy tắc nhập hàng. Không mặc nhiên có “quality inspection stock” trong MM cho từng bộ đang làm lại.
2. **Hàng đã nhận vào kho dưới trạng thái quality/blocked:** đã có material document/stock type tại MM; muốn đưa sang unrestricted-use phải kiểm tra UD và **stock posting/transfer hoặc bước được thiết kế**. Đây là tình huống thường gặp với hàng nhận từ sản xuất hoặc đồng sản phẩm đã GR và chờ kiểm.

Hệ thống thực tế có thể bố trí cả hai trong cùng quy trình, nhưng **phải đọc chứng từ** mới biết đã đi tới bước nào. Câu “đưa hàng trở lại tồn có thể sử dụng” phải có **oracle riêng** cho từng tình trạng.

## 4. Mô hình trạng thái kiểm soát của lô tái kiểm

~~~mermaid
flowchart TD
    A["Lệnh/lot nguồn và các đơn vị cần làm lại"] --> B["Rework: thay thế hoặc sửa chữa"]
    B --> C["PP/MES confirmation + material issue có tham chiếu"]
    C --> D["QM reinspection: mẫu, kết quả, lỗi, đặc tính"]
    D --> E{"Đủ kết quả và quyền ra quyết định?"}
    E -->|Không| F["Giữ trạng thái chờ; không tự release"]
    E -->|Có| G{"Phân loại từng số lượng"}
    G --> H["Đạt và được phép nhận/release"]
    G --> I["Không đạt: scrap/blocked/rework lại theo phê duyệt"]
    H --> J["GR hoặc stock posting phù hợp thiết kế"]
    I --> K["Chứng từ xử lý lỗi, truy xuất hoặc cách ly"]
    J --> L["Đọc MM stock, batch, FI/CO, availability"]
    L --> M{"Quantity + authorization + reference khớp?"}
    M -->|Có| N["Công bố số lượng khả dụng có bằng chứng"]
    M -->|Không| O["Chặn giao, phân tích sai lệch và sửa theo quy trình"]
    F --> O
~~~

**Sơ đồ là logic kiểm thử**, không khẳng định hệ thống tự sinh một inspection lot **mới** mỗi lần rework. Một giải pháp có thể quản lý tái kiểm trong **inspection lot ban đầu**, qua inspection point/operation bổ sung, hoặc lot tái kiểm được tạo bằng cơ chế riêng. Phải ghi rõ **thiết kế của hệ thống thử**, lot origin, quan hệ predecessor/successor, phương pháp lưu kết quả và stock relevance.

### 4.1. Các rào kiểm soát trước khi release

| Rào kiểm soát | Cần kiểm tra | Nếu chưa đạt |
|---|---|---|
| **Đúng đối tượng** | Production order, lot, material, plant, batch, serial khi áp dụng | Không thay đổi trạng thái nhóm hàng khác |
| **Đúng số lượng** | Lot quantity, rework quantity, số mẫu, accept/reject và remaining | Không release phần chưa được quyết định |
| **Kết quả hợp lệ** | Đủ đặc tính bắt buộc, giới hạn, defect và đánh giá | Giữ pending hoặc theo workflow ngoại lệ |
| **Quyền và phê duyệt** | Role được phép record results, UD, stock posting | Role trái quyền bị từ chối ở backend |
| **Trạng thái nguồn** | Order/lot không bị hủy, reversed hoặc đã xử lý toàn bộ | Không post/release lặp |
| **Khả năng xuất kho** | Material document, stock type, batch status, storage location, ATP | Không gọi “usable” chỉ vì UD ACCEPT |
| **Truy xuất** | Lô vật tư thay G-16, TP-16 và các chứng từ giao hàng | Không gỡ hold nếu còn sự cố lô liên quan |

## 5. Dữ liệu gốc của ca chính MO-06

### 5.1. Các mốc nghiệp vụ

| Mốc, giờ Việt Nam | Dữ kiện phải giữ |
|---|---|
| **13/06/2026** | Phê duyệt **EC-06** cho MO-06 giữ **BOM B1** |
| **14/06** | MO-06 release cho **100 bộ V6**; cấp **100 thân và 200 vòng G1 lô G-14** |
| **15/06** | **90 đạt lần đầu**, **6 chờ làm lại**, **4 loại**; toàn bộ **100 bộ** đã qua lắp ráp |
| **16/06** | Cấp thêm **6 vòng G1 lô G-16** để thay 6 vòng cũ; nhân công rework **120.000 đồng** |
| **16/06 14:00** | MES ghi sự kiện làm lại **CF-16** |
| **16/06 14:20** | CF-16 tới ERP |
| **16/06 14:25** | Cùng CF-16 gửi lặp, **không được tăng sản lượng/issue/cost lần nữa** |
| **17/06** | Trong 6 bộ tái kiểm: **5 đạt, 1 loại**; nhập kho toàn bộ **95 bộ tốt** |
| **17/06** | Xuất **30 bộ từ nhóm đạt lần đầu** cho KH-06 theo **PX-06** |

Nhà máy NM01 có BOM **B1**: mỗi V6 dùng **1 thân 50.000 đồng** và **2 G1 giá 5.000 đồng/vòng**; B1 hiệu lực đến hết 14/06. **B2** dùng G2 từ 15/06 cho lệnh mới, không thay đổi MO-06 đã release theo EC-06. MO-07/B2 chỉ để kiểm tra phiên bản trên **bản sao riêng**; không liên quan lượng tái kiểm của MO-06.

### 5.2. Trạng thái tại 15/06 và 17/06

| Trạng thái | Sau lắp ráp 15/06 | Sau tái kiểm 17/06 |
|---|---:|---:|
| Đạt lần đầu | **90 bộ** | **90 bộ** |
| Chờ làm lại/tái kiểm | **6 bộ** | **0 bộ** |
| Đạt sau làm lại | **0 bộ** | **5 bộ** |
| Loại từ lần đầu | **4 bộ** | **4 bộ** |
| Loại sau làm lại | **0 bộ** | **1 bộ** |
| Tổng đạt cuối ở mốc | **90** | **95** |
| Tổng đã loại cuối ở mốc | **4** | **5** |
| **Bảo toàn số bộ gốc** | **90 + 6 + 4 = 100** | **90 + 5 + 4 + 1 = 100** |

**Không được ghi 90 + 6 + 5 = 101 bộ tốt.** Sáu bộ rework là **cùng sáu bộ đã đếm trong 100 bộ ban đầu**, sau tái kiểm biến thành năm đạt và một loại. Mục tiêu của QM là **quyết định đúng từng bộ**, không đẩy sản lượng bằng cách cộng thêm một vòng công đoạn.

## 6. Quy trình tái kiểm sáu bộ: từ PP/MES đến QM

### Bước 1 — Chốt phạm vi tái kiểm

Xác định **MO-06**, sản phẩm **V6**, số lượng phải làm lại **6 bộ**, nguyên nhân cần thay một vòng G1/bộ và thời điểm ghi nhận. Lưu liên kết giữa sáu bộ với nhóm kết quả ngày 15/06; nếu dùng serial/handling unit/batch split trong hệ thống thật thì ghi đúng định danh.

Tình huống **không cung cấp số inspection lot SAP cụ thể**. Không tự dựng mã lot thành chứng từ đã tồn tại. Trong bài SIT, phải lấy **lot ID thực** từ hệ thống sau khi điều kiện trigger được xác nhận; nếu không tạo lot mới theo thiết kế, đối chiếu **inspection point hoặc result record** tương đương trên lot hiện hữu.

### Bước 2 — Kiểm tra linh kiện thay thế và chi phí có tham chiếu

Sáu vòng **G-16** đã được cấp trên **phiếu vật tư riêng**, giá **6 × 5.000 = 30.000 đồng**. Các vòng cũ đã được tháo. Hệ thống phải liên kết **material issue với MO-06**, tránh backflush lần nữa khi rework confirmation tới:

~~~text
Rework quantity                           6 bộ
Replacement G1 each reworked set          1 vòng
G-16 issue                                6 vòng
Value of replacement G-16                 30.000 đồng
Rework labor                              120.000 đồng
Rework labor per set (for reference)      20.000 đồng/bộ
~~~

Chi phí bổ sung **30.000 vật tư** và **120.000 nhân công** đã nằm trong **tổng chi phí MO-06 7.650.000 đồng** của tình huống. **Không coi đây là một đợt sản xuất sáu bộ mới**, cũng không cộng các khoản này thêm lần nữa khi tính lãi/lỗ cuối lệnh.

### Bước 3 — Kiểm tra bản ghi CF-16 đến trễ và lặp

| Lần ghi nhận | Thời điểm | Điều phải có trong evidence |
|---|---|---|
| Event gốc tại MES | **14:00 16/06** | Event ID **CF-16**, production order, operation, rework quantity 6 |
| ERP tiếp nhận | **14:20 16/06** | Confirmation target ID, trạng thái xử lý và tham chiếu source |
| MES gửi lặp | **14:25 16/06** | Retry/correlation trùng CF-16, không có target confirmation/issue/cost tăng thêm |

Kiểm tra đồng thời ba tập kết quả: **PP confirmation 6**, **MM issue G-16 6 vòng trên phiếu riêng**, **CO labor 120.000**. Nếu ERP đã commit lúc 14:20 nhưng phản hồi bị mất, việc retry 14:25 không được tạo **6 bộ rework và 6 vòng cấp phát lần hai**.

**Một nguyên tắc quan trọng:** chưa thể kết luận duplicate chỉ vì hai log có cùng timestamp gần nhau. Phải so **source event ID, target document number, operation, business key và trạng thái**, bởi một order có thể có nhiều confirmations hợp lệ. Trong ca này, **cùng CF-16** mới là dấu hiệu gửi lặp.

### Bước 4 — Tái kiểm và ghi kết quả

Đến **17/06**, sáu bộ được kiểm tra lại: **5 đạt, 1 loại**. Bộ kiểm thử cần xác minh:

- **Inspection scope:** có đúng sáu bộ thuộc nhánh rework của MO-06, không lẫn 90 bộ đạt lần đầu.
- **Kế hoạch/đặc tính kiểm:** phép đo, giới hạn, kết quả định lượng/định tính, status required characteristics và mẫu theo quy tắc đã phê duyệt.
- **Phân loại:** năm đơn vị **ACCEPT**, một đơn vị **REJECT/SCRAP** theo quyết định được duyệt.
- **Dấu vết chất lượng:** defect record, người kiểm, timestamp, kết quả trước/sau rework, thay thế G-16.
- **UD/approval:** quyết định đúng role và không thể tự release sáu bộ khi chỉ năm đạt.
- **Stock/GR:** kiểm soát bước nhập năm bộ bổ sung vào nhóm hàng tốt, không GR nhầm một bộ phế.

Trong hệ thống thực, catalog code/UD code cụ thể phải lấy từ **cấu hình**. Không suy rằng đặt tên ACCEPT trên file Excel sẽ tự chuyển hàng sang unrestricted stock.

### Bước 5 — Chốt trạng thái để tránh tái mở sai

Sau khi quyết định **5 đạt, 1 loại**, kiểm tra sáu bộ **không còn pending reinspection**; những record đã xử lý phải có version/audit, và không cho chạy lại cùng stock posting để tăng số đạt. Nếu lot/công đoạn cần được mở lại do bổ sung kết quả, chỉ role được duyệt mới thay đổi và phải theo dõi **chứng từ kho đã phát sinh trước đó**.

## 7. Điều kiện để đưa thành phẩm tái kiểm trở thành tồn có thể sử dụng

### 7.1. Phân tách ba cổng kiểm soát

| Cổng | Câu hỏi | Điều kiện PASS trong ca MO-06 |
|---|---|---|
| **QM – chất lượng** | Hàng có kết quả và quyết định sử dụng hợp lệ chưa? | **5 bộ** qua tái kiểm đạt; **1 bộ** không được release |
| **PP – sản xuất** | Kết quả có được ghi nhận đúng order, không trùng/không thiếu? | Tổng **95 good, 5 scrap**, rework confirmation không đúp |
| **MM – tồn khả dụng** | Có GR/stock posting hợp lệ và đúng stock type/batch không? | **95 bộ tốt** được nhập kho 17/06, rồi giảm **30 bộ** theo PX-06 |

Một bộ tái kiểm đạt ở QM nhưng **chưa có FG goods receipt** vẫn không được tự đếm vào tồn thành phẩm SAP. Một bộ đã GR nhưng còn ở **quality inspection hoặc blocked stock** cũng **chưa chắc** được phép bán/giao. Cần đọc **stock type, batch status, availability và posting** theo cấu hình.

### 7.2. Kết quả stock của ca chính

Tình huống cho rằng **toàn bộ 95 bộ tốt được nhập kho ngày 17/06**; đã xuất **30 bộ thuộc nhóm đạt lần đầu**. Với giả định không có movement khác:

~~~text
Good first-pass                         90 bộ
Good after reinspection                  5 bộ
Total accepted good                     95 bộ
FG goods receipt                        95 bộ
Delivery PX-06 / goods issue            30 bộ (first-pass only)
Ending FG quantity                      65 bộ
Ending FG = 60 first-pass + 5 reworked  65 bộ
~~~

Đây là **số tồn thành phẩm theo trạng thái cuối ca**, không phải bằng chứng một stock type cụ thể mà người kiểm thử chưa tra được. Khi chạy SAP thật phải kiểm tra năm bộ TP-16 đã nằm **unrestricted-use** hoặc ở phân đoạn được phép sử dụng theo business rule; nếu vẫn bị **QM/block/batch hold**, không thể gọi cả 65 bộ “có thể bán ngay”.

### 7.3. Chuyển trạng thái không được tự tăng tổng lượng

Nếu trong cấu hình có **stock posting từ quality inspection sang unrestricted**, phép chuyển đơn thuần phải **giảm quality** và **tăng unrestricted bằng cùng lượng**, không tạo thêm stock. Trong ca MO-06, dữ liệu chỉ cho kết quả **95 bộ tốt được GR**; không có bảng stock type trước/sau từng bộ. Do đó:

- Kiểm tra **có bước stock posting nào thực sự xảy ra** trước khi nói hàng “đã trở lại kho”.
- Nếu FG chưa GR, **GR đúng một lần** cho lượng tốt được chấp thuận.
- Nếu FG đã ở quality inspection stock, **chuyển đúng lượng được release**, không tạo GR thứ hai.
- Nếu một phần bị reject, **giữ reject ngoài unrestricted** và xử lý scrap/rework theo chứng từ hợp lệ.

Không tự lập thêm một GR **5 bộ** sau GR **95 bộ** đã cho: 95 **đã bao gồm năm bộ tái kiểm đạt**.

## 8. Truy xuất lô: phân biệt TP-14 và TP-16

Để thử khả năng truy xuất, tình huống gắn **TP-14** cho **90 bộ đạt lần đầu** và **TP-16** cho **5 bộ đạt sau làm lại**. Các mã này là **mã truy vết của ca**, không được mặc định chúng đều là số SAP batch được tạo tự động; cần ghi mapping vào batch/serial/production event hoặc business trace ID được hệ thống hỗ trợ.

### 8.1. Bản đồ vật tư–lệnh–thành phẩm–giao hàng

~~~mermaid
flowchart LR
    A["G-14 / vòng G1 cấp ban đầu"] --> B["MO-06 / first pass"]
    B --> C["90 bộ đạt / TP-14"]
    B --> D["6 bộ rework pending"]
    E["G-16 / sáu vòng thay"] --> F["Rework CF-16"]
    D --> F
    F --> G["Tái kiểm: 5 đạt / TP-16"]
    F --> H["1 bộ loại"]
    C --> I["PX-06: 30 bộ giao KH-06"]
    C --> J["60 bộ TP-14 trong kho"]
    G --> K["5 bộ TP-16 trong kho"]
~~~

**Không sử dụng mũi tên giản lược này để suy ra mọi vòng G-14 đều nằm trong TP-14.** Một số sản phẩm làm lại giữ một vòng cũ và thay một vòng G-16; muốn truy xuất **từng serial/batch** cần đối chiếu issue, rework record và consumption mapping thực tế. Sơ đồ chỉ khẳng định **đường liên hệ cần điều tra**.

### 8.2. Số lượng theo lô sau PX-06

| Nhóm thành phẩm | Số đạt | Giao PX-06 | Còn trong kho | Quan hệ với G-16 |
|---|---:|---:|---:|---|
| **TP-14 (đạt lần đầu)** | **90** | **30** | **60** | Không thuộc nhóm 5 tái kiểm dùng G-16 |
| **TP-16 (đạt sau làm lại)** | **5** | **0** | **5** | Có dùng vòng thay lô **G-16** |
| **Tổng** | **95** | **30** | **65** | 90 + 5; 60 + 5 |

Quan hệ đích của PX-06 phải được kiểm tra trên **delivery/batch determination/picking/PGI material document**, không chỉ bằng lời xác nhận của người giao hàng.

### 8.3. Chỉ G-16 phát sinh cảnh báo: cách ly đúng phạm vi

Nếu **lô linh kiện G-16 lỗi** theo nhánh kiểm thử của ca:

1. **Giữ/cách ly 5 bộ TP-16 còn trong kho**, tránh bị pick/PGI trong lúc đánh giá chất lượng.
2. **Truy hồ sơ 1 bộ đã loại** sau tái kiểm; hàng scrap không được ghi trở lại unrestricted.
3. **Không tự phát lệnh thu hồi 30 bộ PX-06** vì dữ liệu xác định chúng đều từ **TP-14**, không chứa TP-16.
4. Kiểm tra batch/serial links, material docs, rework event CF-16 và xác nhận tình trạng 5 TP-16 còn trong kho.
5. Nếu số liệu truy xuất thật cho thấy giao dịch ngoài phạm vi ca, phải **mở rộng đánh giá theo bằng chứng mới**, không giữ một quyết định cách ly hẹp một cách máy móc.

**Kết quả tồn sau khi đặt hold** tùy loại hold. Với cách ly logic đối với năm TP-16 theo rule được duyệt:

~~~text
Physical finished goods in warehouse    65 bộ
First-pass TP-14 remaining              60 bộ
Rework TP-16 held                        5 bộ
FG usable for sale under this hold      60 bộ
FG held/investigation                    5 bộ
Already delivered PX-06                 30 bộ (TP-14)
~~~

Đây là **một trạng thái kiểm thử ngoại lệ sau ca chính**, không thay đổi kết quả vật lý **65 bộ tồn cuối** của ca chính. Nếu công ty dùng status lô hoặc quality notification thay vì chuyển MM stock type, phải chứng minh ATP/picking bị chặn tương ứng; **không mặc định việc đánh dấu hold tự sinh material document**.

## 9. Khi nào được giải tỏa một lô đang hold?

Khi phát hiện G-16 có vấn đề, việc cho **TP-16** trở lại tồn có thể sử dụng phải là **quyết định mới**, có bằng chứng mới. Lịch sử “đã đạt ngày 17/06” **không tự xóa** cảnh báo phát hiện muộn.

| Điều kiện | Bằng chứng cần | Nếu chưa đạt |
|---|---|---|
| Root cause và phạm vi | Notification/defect, supplier batch G-16, consumption/trace map | Giữ cách ly, không release dựa trên suy đoán |
| Tái kiểm bổ sung | Kết quả đặc tính theo quy trình có hiệu lực, người kiểm | Không cập nhật quality disposition |
| Đánh giá rủi ro | Tác động an toàn/chức năng, tiêu chí accept/rework/scrap | Chờ QA/process owner quyết định |
| Thẩm quyền | Người duyệt được cấp quyền UD/batch status/stock posting | Không cho role thường tự gỡ hold |
| Chứng từ kho | Lot status, batch status, material document nếu chuyển stock | Không gắn nhãn unrestricted nếu stock chưa đổi |
| Bảo toàn lượng | Trước/sau của **5 bộ TP-16** và 60 TP-14 | Không tạo hàng mới khi giải hold |
| Truy xuất downstream | PX-06 và các delivery mới giữa lúc hold | Không mở rộng/hủy recall trái bằng chứng |

Nếu tái kiểm bổ sung cho **cả 5 TP-16 đạt**, việc cho chúng trở lại usable có thể được phép **chỉ khi tất cả điều kiện trên thỏa**. Nếu có **k** bộ trong năm bộ không đạt (k là biến của **kịch bản bổ sung**, không phải dữ kiện NM-06), số được xem xét release tối đa là **5 − k**, trước khi kiểm tra stock type và quyền. Không tự thay dữ kiện gốc 5 đạt sau rework thành một kết quả mới.

## 10. Ca minh họa độc lập: SP-A lô A2 của mẻ ME-20

Ca **ME-20** giúp thấy rõ sự khác biệt giữa **sản lượng đã tạo ra** và **hàng sẵn sàng sử dụng**, nhưng **không phải sản lượng V6** và không dùng các số chi phí của MO-06.

### 10.1. Các lượng đã cho

Theo dữ liệu mẻ **ME-20**, ngày **20/06/2026**, đơn vị là **kg**:

| Đầu ra của mẻ | Lượng | Trạng thái ban đầu |
|---|---:|---|
| **SP-A, lô A1** | **400 kg** | Đạt |
| **SP-A, lô A2** | **200 kg** | **Chờ QM**, chưa được giải phóng |
| **SP-B, lô B1** | **300 kg** | Đạt |
| Phụ phẩm **PP-20** | **60 kg** | Lô phụ phẩm riêng |
| Hao hụt | **40 kg** | Không nhập kho |

Phương trình bảo toàn mẻ theo khối lượng: **600 SP-A + 300 SP-B + 60 PP-20 + 40 hao hụt = 1.000 kg**. Đây là **khối lượng mẻ**, không phải “1.000 kg usable stock”.

### 10.2. Kiểm tra release A2

Trước khi A2 được QM chấp nhận:

~~~text
Usable co-products:
  SP-A A1       400 kg
  SP-A A2         0 kg  (200 kg still pending QM)
  SP-B B1       300 kg
  Total usable  700 kg
~~~

Sau khi **QM giải phóng A2 200 kg** theo quy tắc được duyệt và **stock posting/batch status** cũng cho phép sử dụng:

~~~text
Usable co-products:
  SP-A A1       400 kg
  SP-A A2       200 kg
  SP-B B1       300 kg
  Total usable  900 kg

Increase in usable = 900 - 700 = 200 kg
Total produced co-products remains 900 kg
~~~

**Release A2 không tăng sản lượng đã sản xuất**: tổng SP-A vẫn **600 kg**, tổng đồng sản phẩm vẫn **900 kg**. Nó chỉ chuyển **200 kg** từ nhóm chờ kiểm sang nhóm được phép sử dụng. **60 kg phụ phẩm PP-20 và 40 kg hao hụt** không được cộng vào “usable co-products 900 kg”.

### 10.3. Phép trộn theo lô sau khi A2 đạt

Tình huống sau release thử phối **50 kg A1 + 30 kg A2 → 80 kg A3**, ghi **cả hai lô cha**:

| Trạng thái sau chuyển phối | A1 | A2 | A3 | Tổng SP-A |
|---|---:|---:|---:|---:|
| Trước phối | 400 | 200 | 0 | **600 kg** |
| Tiêu dùng cho A3 | −50 | −30 | +80 | **0 kg chênh ròng** |
| Sau phối | **350** | **170** | **80** | **600 kg** |

**Không cộng 80 kg A3 lên tổng 600 kg SP-A** vì A3 được hình thành từ chính A1 và A2. Bằng chứng cần lưu là **hai nguồn lô cha**, lệnh/phiếu chuyển phối và lot lineage, giúp truy xuất ngược nếu A2 bị phát hiện lỗi sau đó.

### 10.4. Điều không được gộp với MO-06

MO-06 dùng **bộ V6, thân, vòng G1**, còn ME-20 dùng **kg NL-40, nước và đồng sản phẩm SP-A/SP-B**. Không đổi 200 kg A2 thành 200 bộ tái kiểm; không cộng chi phí phân bổ ME-20 vào **7.650.000 đồng MO-06**. Mọi phép tính stock **700 → 900 kg** chỉ thuộc ca **ME-20**, không thay đổi tồn cuối **65 bộ V6**.

## 11. Đối chiếu PP–QM–MM–CO/FI cho đúng một ca

### 11.1. Ca MO-06: lượng, vật tư, giá trị

| Phân hệ | Điều phải khớp | Dữ kiện cuối ca MO-06 |
|---|---|---|
| **PP** | Order/BOM/rework, yield và scrap | 100 bộ xử lý, **95 đạt**, **5 loại** |
| **QM** | Kết quả tái kiểm và disposition | 6 rework → **5 đạt + 1 loại**, không release 6 |
| **MM materials** | Goods issue vòng G1 và tồn | **206 vòng issue** gồm 200 G-14 + 6 G-16; cuối **14 vòng** |
| **MM finished goods** | GR/PGI và nguồn lô | GR **95**, PX-06 xuất **30** từ TP-14, còn **65** |
| **CO** | Actual order cost, receipt credit, variance | **7.650.000 − 7.125.000 = 525.000 đồng** trước settlement |
| **FI** | FG inventory, COGS, settlement receiver | FG tồn chuẩn **4.875.000**, COGS PX-06 **2.250.000** |

Đối soát vật tư của MO-06:

~~~text
Initial body stock                 105 cái
Body issue                        100 cái
Body ending                         5 cái

Initial G1 stock                  220 vòng
Initial G-14 issue                200 vòng
Replacement G-16 issue             6 vòng
G1 ending                         14 vòng

206 issued G1 = 190 on 95 good
              +  10 on 5 scrap
              +   6 removed during rework
~~~

**Chi phí MO-06** bao gồm vật tư **5.000.000 thân + 1.030.000 vòng**, nhân công **1.000.000 + 120.000**, overhead **500.000**. **Không cộng WIP giản lược 360.000 vào chi phí**: đó là giá trị tham chiếu của sáu bộ chờ làm lại tại ngày 15/06, đã nằm trong chi phí vật tư cấp. Cuối ngày 17 còn **0 bộ chờ rework** theo ca.

### 11.2. Giá trị của các lượng đã release

Theo tình huống, **95 bộ tốt GR** ở **giá chuẩn 75.000 đồng/bộ**, nên tổng giá nhập **7.125.000 đồng**. **30 bộ PGI** có giá vốn chuẩn **2.250.000**, tồn **65 bộ × 75.000 = 4.875.000**. Chênh lệch bất lợi **525.000 đồng** được xử lý qua settlement tới đối tượng nhận đã phê duyệt, **chưa phân bổ vào COGS** của ca.

Khi đặt hold năm TP-16 ở kịch bản lỗi G-16, **số lượng và giá trị sổ kho vật lý** không mặc nhiên giảm. Nếu 5 bộ chuyển sang blocked stock nhưng vẫn trong cùng phạm vi định giá, **không tự khẳng định phát sinh một khoản lỗ 5 × 75.000**; giá trị cần kiểm tra theo **movement, valuation và chính sách dự phòng/scrap** của doanh nghiệp. Không được lấy “hold” làm một hoạt động quyết toán chi phí giả định.

### 11.3. Bảo đảm dữ liệu QM không làm biến dạng FI

- **Results recording** không tạo thêm 5 thành phẩm.
- **UD ACCEPT** không tự cộng 5 bộ vào FI inventory nếu GR 95 đã bao gồm chúng.
- **Re-inspection retry** không nhân đôi material issue G-16 hay nhân công làm lại.
- **Stock transfer quality → unrestricted** nếu có chỉ chuyển loại tồn theo chứng từ, không nhân đôi tổng 95.
- **Scrap/reversal** phải có material documents, cost object, posting period và approvals; không dùng một “Reject” label để tự ghi FI loss.
- **Giá vốn 30 bộ đã giao** là 2.250.000 theo ca, **không phân bổ thêm 525.000** chỉ vì tái kiểm tạo scrap.

## 12. Kiểm thử ngoại lệ và quyền giải phóng lô

### 12.1. Ma trận các điều kiện chặn

| Trường hợp | Tình huống | Expected result cần xác nhận |
|---|---|---|
| **Thiếu kết quả** | Một đặc tính tái kiểm bắt buộc chưa có kết quả | Không được release nếu policy yêu cầu đầy đủ |
| **Thiếu UD** | Đã record pass nhưng chưa có quyết định được duyệt | Không coi lô đã được phép dùng |
| **UD từ role sai** | Người không có quyền cố release | Backend từ chối, không phát sinh movement trái quyền |
| **Có UD nhưng chưa GR** | Sản phẩm đã đạt nhưng còn ở công đoạn chưa nhập | Không tự hiện FG unrestricted trước material document |
| **Có UD nhưng stock vẫn quality** | Tồn đã GR vào quality inspection | Không coi stock unrestricted nếu stock posting chưa hoàn tất |
| **Phần reject** | Trong sáu bộ rework có một loại | Không đưa một bộ loại vào GR 95 |
| **Hold phát hiện muộn** | G-16 báo lỗi sau ngày 17 | Chặn năm TP-16, giữ đường truy xuất tới một bộ scrap |
| **PGI nhầm nhóm** | Cố chọn TP-16 cho PX-06 theo ca | Không cho kết luận PX-06 chứa TP-16; xác minh allocation/chứng từ thực |
| **MES retry** | CF-16 lặp 14:25 | Không thêm yield, issue, activity hoặc material doc |
| **Stock posting retry** | Gửi lại cùng request release | Không chuyển stock hai lần hoặc tạo lượng khả dụng vượt baseline |
| **Đổi kết quả sau posting** | Sửa disposition khi đã GR/PGI | Cần quy trình change/reversal/hold được duyệt; không sửa trạng thái lịch sử âm thầm |

**Điểm an toàn:** không mặc định có thể đổi từ blocked stock sang unrestricted chỉ bằng transaction chung; cần đúng **movement type/quyền/inspection relevance** của hệ thống thực. Thử negative phải chứng minh **không có side effects**, không chỉ xem màn hình cảnh báo.

## 13. Bộ test case SIT/UAT theo dữ liệu đã cung cấp

Các test dưới đây là **đặc tả**, không phải kết quả chạy SAP. Chỉ dùng các mã và phép tính trong nhánh liên quan; test lỗi phải chạy trên **bản sao độc lập** hoặc hoàn nguyên có kiểm soát.

| TC | Input / hành động | Expected result |
|---|---|---|
| **QM01 – Order and BOM** | MO-06 release 14/06, EC-06 | Order dùng B1 với **100 thân + 200 G1**, không đổi B2 tự động |
| **QM02 – First-pass partition** | 15/06 ghi 90 đạt, 6 rework, 4 scrap | **90 + 6 + 4 = 100**, không ghi 96 đạt |
| **QM03 – Rework scope** | Mở tập 6 bộ rework của MO-06 | Có đúng link order/operation, không lẫn 90 đạt |
| **QM04 – Issue G-16** | Thay 1 G1 trên mỗi bộ rework | Chỉ **6 G-16 = 30.000 đồng**, material doc riêng |
| **QM05 – CF-16 first arrival** | MES 14:00 → ERP 14:20 | 6 rework, activity labor **120.000** được ghi một lần |
| **QM06 – CF-16 duplicate** | Gửi lại lúc 14:25 | Không thêm 6 issue/6 confirmation/120.000 |
| **QM07 – Pending 16/06** | Sáu bộ rework chưa tái kiểm | Không tăng good output/FG GR trước 17/06 |
| **QM08 – Reinspection result** | 17/06 tái kiểm sáu bộ | **5 ACCEPT + 1 REJECT**; không release cả sáu |
| **QM09 – Required characteristics** | Một characteristic bắt buộc thiếu dữ liệu | Chặn hoặc xử lý ngoại lệ đúng design, không tự coi PASS |
| **QM10 – UD authorization** | Người không được cấp quyền ra UD | Bị từ chối và không có stock movement trái phép |
| **QM11 – FG GR quantity** | Hoàn tất sau tái kiểm 17/06 | FG GR ròng **95 bộ**, gồm 90 + 5; không thêm GR 5 nếu đã có 95 |
| **QM12 – FG inventory** | GR 95, PX-06 GI 30 | Còn **65 bộ**, theo chuẩn **4.875.000 đồng** |
| **QM13 – TP-14 trace** | PX-06 giao 30 từ first-pass | TP-14 remaining **60**, TP-16 remaining **5** |
| **QM14 – G-16 alert** | Lỗi chỉ thuộc G-16 | Hold **5 TP-16**, truy **1 scrap**, không tự recall 30 PX-06 |
| **QM15 – Unauthorized unblock** | Role thiếu quyền cố gỡ hold TP-16 | Không thay batch status/stock type hoặc tạo PGI |
| **QM16 – Release after investigation** | Năm TP-16 có kết quả bổ sung & approval hợp lệ | Chỉ khi đủ QM/stock/role conditions mới cho usable; không nhân stock |
| **QM17 – Double stock transfer** | Retry request stock posting của cùng năm bộ | Không làm unrestricted tăng 10 khi chỉ có 5 cần chuyển |
| **QM18 – G1 mass check** | 220 G1 đầu, 200 G-14 + 6 G-16 issue | Còn **14 G1**, tổng issue **206** |
| **QM19 – Final PP yield** | Sau tái kiểm xong | **95 good, 5 scrap, 0 pending**, WIP giữa kỳ không giữ cuối kỳ |
| **QM20 – Order value** | Đối soát CO/MO-06 | Actual **7.650.000**, FG GR **7.125.000**, variance **525.000** |
| **QM21 – ME-20 A2 before UD** | A1 400, A2 pending 200, B1 300 kg | Usable co-products **700 kg** |
| **QM22 – ME-20 A2 release** | A2 200 đạt và được phép stock release | Usable co-products **900 kg**, sản lượng không tăng |
| **QM23 – ME-20 A3 lineage** | Phối 50 A1 + 30 A2 thành 80 A3 | A1 **350**, A2 **170**, A3 **80**, total SP-A **600 kg** |
| **QM24 – ME-20 duplicate release** | Replay UD/stock posting A2 | Không ghi tăng usable thêm 200 lần thứ hai |
| **QM25 – No cross-branch merge** | So sổ MO-06 với ME-20/SO-M6/PM | Không cộng kg, V6 hay chi phí từ ca độc lập |
| **QM26 – FI and COGS** | PX-06 đã GI 30 theo giá chuẩn | COGS **2.250.000**, FG tồn **4.875.000**; không phân variance vào COGS ca |
| **QM27 – Wrong lot mapped** | Bản sao cố gắn 30 PX-06 vào TP-16 | Phát hiện reference bất nhất; không sign-off truy xuất |
| **QM28 – Closed-period/reversal** | Test sửa UD khi đã có stock/PGI | Theo quyền, kỳ và correction/reversal rule; không xóa chứng từ đã post |

**QM16** là kịch bản kiểm tra điều kiện release sau một cảnh báo mới, **không phải** dữ kiện gốc đã chứng minh năm TP-16 được release lần hai. **QM22–QM24** thuộc **ME-20**, dùng **kg**, hoàn toàn độc lập với MO-06.

### 13.1. Một test BDD cho lô tái kiểm MO-06

~~~gherkin
Feature: Reinspection và chỉ giải phóng phần đạt của MO-06
  # Kịch bản kiểm thử từ nha-may; không phải API chuẩn SAP.

  Scenario: Sáu bộ làm lại cho năm đạt và một loại
    Given MO-06 đã qua công đoạn lắp ráp 100 bộ
      And 90 bộ đạt lần đầu, 6 bộ chờ làm lại, 4 bộ loại
      And 6 vòng G-16 đã được issue riêng cho rework
      And confirmation CF-16 đã được xử lý một lần
    When kết quả tái kiểm ngày 17/06 ghi nhận 5 đạt và 1 loại
      And người có quyền hoàn tất quyết định theo quy tắc QM
    Then tổng yield tốt cuối cùng là 95 bộ
      And tổng scrap cuối cùng là 5 bộ
      And số pending rework là 0 bộ
      And FG GR được phép chỉ cho 95 bộ tốt trong ca chính
      And không phát sinh GR bổ sung làm tổng vượt 95 bộ

  Scenario: Chặn sử dụng năm bộ TP-16 khi G-16 bị cảnh báo
    Given kho có 60 bộ TP-14 và 5 bộ TP-16
      And PX-06 trước đó đã xuất 30 bộ từ TP-14
    When phát hiện chỉ lô thay thế G-16 có rủi ro
    Then 5 bộ TP-16 phải được giữ ngoài lượng được phép giao
      And truy được hồ sơ 1 bộ scrap sau rework
      And không tự suy 30 bộ PX-06 thuộc phạm vi thu hồi
      And mọi bước gỡ hold cần kết quả kiểm tra mới và quyền duyệt
~~~

## 14. Hồ sơ bằng chứng nên lưu

| EV | Chủ đề | Bằng chứng cần có |
|---|---|---|
| **EV01** | Phạm vi master/order | MO-06, B1, EC-06, material/plant, change status |
| **EV02** | First-pass outcome | PP confirmations/quality results 90–6–4 ngày 15/06 |
| **EV03** | G-16 issue | Material document sáu vòng, batch G-16 và order reference |
| **EV04** | MES retry | CF-16 14:00, ERP 14:20 và retry 14:25, target confirmation duy nhất |
| **EV05** | Chi phí làm lại | CO rework labor 120.000 và G-16 30.000, không trùng |
| **EV06** | Reinspection result | Six-unit inspection scope, 5 accept, 1 reject, result/UD status |
| **EV07** | Role/authorization | Ai record results, ai UD, ai stock posting; negative-test log |
| **EV08** | FG receipt | Material document GR 95 sau khi phần tốt đủ điều kiện |
| **EV09** | PX-06 | Delivery/PGI 30 từ TP-14, reference lô trên actual documents |
| **EV10** | Finished goods end | 60 TP-14 + 5 TP-16 = 65; report đúng thời điểm và stock type |
| **EV11** | G-16 alert hold | Defect/batch links, hold 5 TP-16, 1 scrap, không bịa recall PX-06 |
| **EV12** | CO/FI bridge | 7.650.000 actual, 7.125.000 FG GR, 525.000 variance, COGS/FG |
| **EV13** | A2 independent case | ME-20/SP-A A2 200 kg pending→release, 700→900 usable kg |
| **EV14** | A3 genealogy | 50 A1 + 30 A2 → 80 A3; còn 350 A1 và 170 A2 |
| **EV15** | Sign-off | Reviewer, date, environment, defects, evidence paths và quyền ký |

**Chưa thu bằng chứng trên SAP thì không ghi “PASS”.** Chụp inspection lot với **số lô, loại đối tượng, quantity, material/plant/batch, trạng thái, người ký, ngày giờ**; chụp MM stock theo **stock type và timestamp**; ghi material document/year/item và FI/CO reference nếu phát sinh. Screenshots của màn hình “Saved” không thay thế bằng chứng hàng đã **post** hoặc thực sự **available**.

### 14.1. Các công cụ tra cứu mang tính định hướng

| Đích kiểm tra | Ví dụ giao diện khi hệ thống hỗ trợ |
|---|---|
| Inspection lot / results / UD | **QA03, QE51N, QA11, QA32** hoặc Fiori QM apps tương ứng |
| Production order / confirmation | **CO03**, các danh sách PP confirmation phù hợp |
| Material movement, stock by type/batch | **MIGO**, material document display, stock overview reports/Fiori |
| Batch trace / status | Batch master, batch where-used hoặc công cụ genealogy phù hợp |
| FI/CO cost and posting | Journal/accounting document, production order cost analysis và settlement report |

Không coi transaction code ở đây là thao tác chắc chắn có trên mọi hệ thống. Khả năng thực tế phải dựa **role, release, customizing và dữ liệu của môi trường kiểm thử**; không ghi nguyên văn một bước “chạy QA11 là tự giải phóng stock” khi chưa chứng minh movement.

## 15. Bài tập tự kiểm tra theo đúng dữ kiện nha-may

### Đề bài

**Câu 1.** Ngày 15/06 MO-06 có 90 bộ đạt, 6 chờ làm lại, 4 loại. Có thể coi 96 bộ đã đạt hoặc 90 bộ đã nhập kho thành phẩm không? Cần xem những chứng từ nào?

**Câu 2.** Sự kiện CF-16 ngày 16/06 tới ERP lúc 14:20 và gửi lặp 14:25. Kể tên ba dấu vết cần kiểm tra để chứng minh **không nhân đôi** việc làm lại.

**Câu 3.** Tái kiểm 6 bộ cho 5 đạt, 1 loại. Tính good output cuối, scrap cuối và số chờ tái kiểm cuối.

**Câu 4.** Đến 17/06, 95 bộ đã GR và PX-06 giao 30 từ nhóm đạt lần đầu. Tính tồn thành phẩm và phân tách thành TP-14, TP-16.

**Câu 5.** Nếu **chỉ G-16** bị phát hiện có vấn đề sau ngày 17, cần giữ bao nhiêu bộ tại kho, truy hồ sơ bao nhiêu bộ scrap và có tự động thu hồi 30 PX-06 không?

**Câu 6.** Phân biệt chứng cứ cho câu “QM đã cho pass” với câu “MM đã đưa hàng sang tồn unrestricted”. Tại sao phải kiểm tra cả hai?

**Câu 7.** MO-06 có 220 vòng G1 đầu kỳ, cấp 200 G-14 và 6 G-16; tính tồn cuối và giải thích 206 vòng theo nhóm good/scrap/tháo bỏ.

**Câu 8.** Trong ca ME-20 độc lập, A1 đạt 400 kg, A2 chờ kiểm 200 kg, B1 đạt 300 kg. Tính usable co-products trước và sau khi A2 được release.

**Câu 9.** Sau khi A2 được release, dùng 50 kg A1 và 30 kg A2 tạo 80 kg A3. Tính tồn A1/A2/A3 và tổng SP-A; vì sao không tăng 80 kg thành “sản lượng mới”?

**Câu 10.** Khi một UD đã hoàn tất nhưng stock vẫn ở quality inspection, nguyên nhân có thể là gì? Bạn phải kiểm tra trạng thái/chứng từ nào trước khi cho chạy lại posting?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. **Không.** Sáu bộ chờ làm lại chưa đạt; 90 bộ tốt ban đầu vẫn **chờ GR** theo ca. Cần PP confirmation, results/lot status và MM material document/stock trước khi gọi là FG inventory.
2. **Source event CF-16 với timestamp**, **target ERP confirmation và status**, **material document G-16 cùng CO rework labor** trước/sau retry. Chỉ một lượng **6 rework**, **6 vòng issue**, **120.000 đồng** labor.
3. Good = **90 + 5 = 95 bộ**; scrap = **4 + 1 = 5 bộ**; chờ tái kiểm cuối = **0 bộ**.
4. Tồn = **95 − 30 = 65 bộ**; **TP-14 còn 60 bộ**, **TP-16 còn 5 bộ**.
5. **Hold 5 TP-16** tại kho và truy hồ sơ **1 bộ loại** sau rework; **không tự thu hồi 30 PX-06** do đã xác định đó là TP-14.
6. QM pass cần kết quả, characteristic status, UD/approval và lot/reference; MM unrestricted cần **material document/stock type/batch status, quantity và posting date**. Có pass mà chưa stock posting hoặc GR thì chưa đủ để dùng.
7. Tồn G1 = **220 − 200 − 6 = 14 vòng**. Phân bổ **190 trên 95 good + 10 trên 5 scrap + 6 vòng tháo bỏ = 206**.
8. Trước release usable = **400 + 300 = 700 kg**; sau release A2 **200 kg** thì usable **900 kg**. Sản lượng đồng sản phẩm đã tạo vẫn là **900 kg**.
9. A1 **350 kg**, A2 **170 kg**, A3 **80 kg**; tổng SP-A **600 kg**. A3 lấy từ lô cha nên **−50 −30 +80 = 0**, không phải output tăng thêm.
10. Có thể **UD chưa kéo theo stock posting**, lỗi quyền/điều kiện/posted status hoặc báo cáo dùng timestamp/stock type sai. Kiểm tra **inspection lot, stock posting status, material document, report filters** rồi mới quyết định reprocess; tránh double-post.

</details>

## 16. Checklist nghiệm thu việc tái kiểm và giải phóng tồn

- [ ] Xác định đúng **PRACTICE_CONTEXT nha-may, NM-06, MO-06**; ME-20/A2 là ca minh họa **độc lập**, không trộn kg và bộ.
- [ ] MO-06 giữ **BOM B1** theo EC-06; không tự áp B2/G2 cho lệnh đã release.
- [ ] Trạng thái **15/06 = 90 đạt lần đầu, 6 chờ làm lại, 4 loại**, không gọi 90 chờ GR là inventory đã post.
- [ ] Phiếu issue **6 G-16** đã được đối soát với CF-16; MES 14:20/14:25 không tạo thêm issue/confirmation/cost.
- [ ] Tái kiểm 17/06 có **5 đạt, 1 loại**, đủ results/decision được duyệt, không release 6 bộ.
- [ ] Tổng cuối **95 good, 5 scrap, 0 pending**, không cộng rework quantity như sản lượng mới.
- [ ] **GR 95** đã bao gồm năm bộ tái kiểm đạt; không tạo GR 5 lần nữa.
- [ ] **PX-06/PGI 30** đều từ nhóm first-pass **TP-14**; tồn **60 TP-14 + 5 TP-16 = 65**.
- [ ] Trong nhánh lỗi riêng **G-16**, giữ **5 TP-16**, truy một bộ phế; không tự recall 30 PX-06.
- [ ] Đã chứng minh **QM result/UD → material document/stock status → usability/ATP**, không bỏ qua cổng kho.
- [ ] Có test role không được phép, missing characteristics, retry, stock posting lặp, batch status và reversal.
- [ ] Ca ME-20/A2 có **700 kg usable trước release**, **900 kg sau release**, total co-products giữ nguyên; A3 truy được cả A1/A2.
- [ ] FI/CO của MO-06 khớp **7.650.000 actual, 7.125.000 FG GR, 525.000 variance, 2.250.000 COGS chuẩn**; không tự tính lỗ từ hold.
- [ ] Bằng chứng gồm lot/status/quantity, PP confirmation, issue và GR/PGI material docs, stock report, người duyệt, timestamp, reversal reference và sign-off.

**Kết luận nghiệp vụ:** một nhóm hàng tái kiểm chỉ được đưa trở lại sử dụng khi **đúng lô, đúng lượng, đủ kết quả, có quyết định được phép, chứng từ tồn đã xử lý và kiểm soát truy xuất vẫn bảo toàn**. Với MO-06, sáu bộ làm lại **không biến thành sáu thành phẩm mới**: sau tái kiểm chỉ **năm đạt, một loại**, tổng good **95**, GR **95**, xuất **30 TP-14** và tồn **65 gồm 60 TP-14 + 5 TP-16**. Khi chỉ G-16 có rủi ro, khoanh vùng đúng **năm TP-16** chứ không suy thu hồi 30 đã giao. Trên ca độc lập ME-20, giải phóng A2 **200 kg** chuyển usable từ **700 lên 900 kg** mà **không làm tăng sản lượng mẻ**. Hai kết quả cùng chứng minh: **quyết định chất lượng và thay đổi khả dụng phải được truy vết bằng chứng từ, không được suy ra từ một trạng thái đơn lẻ**.
