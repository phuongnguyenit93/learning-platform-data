# Đối chiếu xác nhận công đoạn từ MES đến trễ hoặc gửi lặp với tiêu hao vật tư và sản lượng đã ghi

## 1. Mục tiêu và phạm vi nghiệp vụ

Trong dây chuyền sản xuất có tích hợp **MES (Manufacturing Execution System)** với **SAP ERP/S/4HANA**, một công đoạn có thể đã hoàn thành thực tế nhưng thông điệp xác nhận đến ERP muộn; cũng có thể MES gửi lại cùng thông điệp vì chưa nhận được phản hồi. Nếu ERP coi mỗi lần nhận là một nghiệp vụ mới, **số lượng xác nhận, vật tư backflush, giờ công, chi phí và thành phẩm** có thể bị ghi hai lần. Nếu ERP bỏ thông điệp muộn mà không kiểm chứng, lệnh sản xuất lại thiếu hoạt động hoặc sai thời điểm ghi nhận.

Bài học thuộc chương **Thực hiện sản xuất** của module `SAP_FUNCTIONAL`. Nội dung kết hợp kiểm chứng sản xuất với **PP, MM/Inventory Management, QM, CO và FI**: truy dữ liệu chủ, lệnh, xác nhận công đoạn, phiếu xuất vật tư, nhập kho thành phẩm và chi phí để tìm nguyên nhân sai lệch. Sau bài, người học có thể:

1. Phân biệt **thời gian phát sinh công đoạn tại MES**, thời gian gửi/nhận/tạo chứng từ tại ERP và **posting date/kỳ kế toán**.
2. Nhận diện một **logical confirmation** được gửi lặp, thiết kế kiểm soát **idempotency** để thông điệp lặp không tạo tác động nghiệp vụ lần hai.
3. Đối chiếu **6 bộ làm lại** của `CF-16` với **6 vòng G1 lô `G-16` đã xuất riêng**, **120.000 đồng công làm lại**, và trạng thái **chờ tái kiểm**.
4. Giải thích vì sao **6 bộ hoàn thành thao tác làm lại không phải 6 bộ thành phẩm nhập kho**; chỉ có **5 bộ** vượt tái kiểm vào 17/06.
5. Tính lại **vật tư 206 vòng G1, sản lượng tốt 95 bộ, phế 5 bộ, tồn thành phẩm 65 bộ** và **chi phí lệnh 7.650.000 đồng** mà không cộng trùng.
6. Lập test tích hợp, record đối soát, defect và điều kiện nghiệm thu lại cho tình huống **message delayed/duplicate/out-of-order**.

**Ngữ cảnh thực hành được duyệt:** `PRACTICE_CONTEXT_ID=nha-may`, ca **NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy**, nhà máy **NM01**, **tháng 06/2026, giờ Việt Nam**. Bài chỉ khai thác nhánh **lắp ráp `MO-06` và xác nhận làm lại `CF-16`**, có nhắc luồng kho/thành phẩm liên quan để đối chiếu. Các nhánh **MO-07/B2, SO-M6, mẻ ME-20, lịch MX-01 và bảo trì PM-22** là **độc lập**, không cộng vật tư, chi phí hoặc sản lượng của chúng vào `MO-06`. Bỏ qua thuế theo dữ liệu thực hành.

Các tên giao diện, transaction và bản ghi ở đây mang tính **thiết kế kiểm thử**, không khẳng định một tenant SAP đã được cấu hình sẵn như vậy. Trong SAP thực tế, xác nhận công đoạn có thể xử lý qua giao diện khác nhau, một xác nhận có thể kích hoạt **automatic goods movement/backflush/automatic goods receipt** tùy thiết kế; người kiểm phải đọc actual configuration và document flow. **Không được chạy lại event trên PRD hoặc sửa trực tiếp bảng dữ liệu kế toán để minh họa bài.**

## 2. Phân biệt đúng các đối tượng trước khi đối soát

| Đối tượng | Ý nghĩa | Bằng chứng cần truy |
|---|---|---|
| **Production order `MO-06`** | Lệnh lắp ráp **100 bộ V6** phát hành **14/06/2026** | Order header, component list, status, operations |
| **BOM `B1`** | Mỗi bộ dùng **1 thân + 2 vòng G1**; `MO-06` giữ B1 theo `EC-06` ký **13/06** | BOM/production version đã chọn, change approval, order snapshot |
| **MES event `CF-16`** | **Một xác nhận thao tác làm lại** cho **6 bộ**, do MES ghi lúc **14:00 ngày 16/06** | Source business event ID, operation, quantity, event time |
| **Inbound message/delivery attempt** | Bản truyền event từ MES sang ERP; **14:20** và một lần lặp **14:25** | Interface/queue log, correlation ID, receipt timestamp, processing result |
| **ERP confirmation** | Kết quả nghiệp vụ ghi nhận công đoạn sau khi hợp lệ; phải gắn `CF-16` để tránh duplicate | Confirmation number/counter (nếu hệ thống sinh), order/operation, activities |
| **Material goods issue (GI)** | Chứng từ **cấp 6 vòng G1 từ lô `G-16` đã ghi riêng** | Material document, movement, order, quantity, batch, source reference |
| **Activity/labor cost** | **120.000 đồng** công làm lại, chỉ ghi **một lần** | Confirmation activity, CO/order cost posting và reference |
| **Quality disposition** | Sáu bộ làm lại **chờ tái kiểm** đến 17/06; kết quả **5 đạt, 1 loại** | QM inspection/usage decision hoặc hồ sơ phê duyệt tương ứng |
| **Finished-goods receipt (GR)** | **95 bộ tốt** được nhập kho ngày 17/06, **không** nhập thêm 6 do `CF-16` | Goods receipt document, quantity, batch/stock status |
| **Customer goods issue** | **30 bộ** thuộc nhóm đạt lần đầu đã xuất theo `PX-06` | Delivery/issue document, lot trace `TP-14` |
| **Order actual cost/settlement** | Tổng chi phí **7.650.000 đồng**, giá nhập chuẩn **7.125.000 đồng**, chênh lệch **525.000 đồng** | CO line items, material valuation, variance, settlement receiver |

**Ba điều không đồng nghĩa:**

- **“MES đã gửi xác nhận”** không đồng nghĩa **“ERP đã post xác nhận thành công”**.
- **“6 bộ đã làm lại”** không đồng nghĩa **“6 bộ đạt QM và được nhập kho”**.
- **“Thông điệp chứa số 6 vòng G1”** không đồng nghĩa **“ERP cần xuất thêm 6 vòng”**, vì phiếu cấp 6 vòng đã có và phải được liên kết theo tham chiếu.

Trong tình huống, **`G1` là mã loại vòng** còn **`G-14`, `G-16` là lô/batch** cấp phát. `G2` thuộc BOM B2 cho lệnh đối chứng khác, **không phải** lô `G-16`. Việc hiểu nhầm mã vật tư với mã lô có thể làm sai cả định mức và truy xuất chất lượng.

## 3. Dữ liệu chuẩn và dòng thời gian của lệnh `MO-06`

### 3.1. Cấu trúc và tồn đầu kỳ

Theo B1 được giữ theo **`EC-06`**, `MO-06` dùng:

| Thành phần | Định mức mỗi bộ | Số bộ | Nhu cầu chuẩn | Đơn giá |
|---|---:|---:|---:|---:|
| Thân V6 | 1 thân | 100 | **100 thân** | **50.000 đồng/thân** |
| Vòng `G1` | 2 vòng | 100 | **200 vòng G1** | **5.000 đồng/vòng** |

Kho vật tư đầu nhánh chính có **105 thân** và **220 vòng G1**, không có giao dịch khác. Vì vậy 14/06 cấp ban đầu **100 thân + 200 vòng G1 lô `G-14`**; ngày 16/06 cấp thêm **6 vòng G1 lô `G-16`**, để thay sáu vòng cũ khi làm lại. Không chỉnh BOM định mức từ **2 lên 2,06 vòng/bộ** chỉ vì có rework thực tế.

### 3.2. Timeline phải tách business time và interface time

| Thời điểm (Việt Nam, 2026) | Tại xưởng/MES | Tại ERP/kho/QM | Kết quả chuẩn của ca |
|---|---|---|---|
| **14/06** | Lắp ráp, cấp vật tư 100 thân + 200 vòng G1 `G-14`; có 1.000.000 đồng công và 500.000 đồng chi phí chung | Ghi các GI/cost thuộc lệnh theo thiết kế | Material cost ban đầu 6.000.000 đồng |
| **15/06** | **100 bộ đã qua lắp ráp** | **90 đạt ban đầu nhưng chờ nhập kho**; **6 chờ làm lại**, **4 loại** | `90 + 6 + 4 = 100`; không giả định 90 đã GR |
| **16/06 (trước/xung quanh CF-16)** | Thay **6 vòng G1** và thực hiện làm lại | **Phiếu xuất 6 vòng đã ghi riêng**; phải xác nhận được reference | Không auto-GI cùng 6 vòng lần nữa |
| **16/06 14:00** | MES ghi sự kiện **`CF-16`**: làm lại **6 bộ**, chi phí công **120.000 đồng** | Chưa suy đã post ERP tại 14:00 | Thời điểm phát sinh nghiệp vụ |
| **16/06 14:20** | MES event được truyền đến ERP | ERP nhận và xử lý `CF-16` lần đầu theo luật tích hợp | **Ghi công làm lại đúng một lần**, nối phiếu 6 vòng; 6 bộ **vẫn chờ tái kiểm** |
| **16/06 14:25** | MES/interface gửi lại **chính `CF-16`** | ERP nhận lần lặp | **Không thêm xác nhận/6 vòng/120.000 đồng/6 FG units** |
| **17/06** | Tái kiểm 6 bộ làm lại: **5 đạt, 1 loại** | Tổng **95 bộ tốt nhập kho**; xuất **30 bộ đạt lần đầu** theo `PX-06` | Cuối nhánh **95 tốt, 5 phế, 65 tồn FG, 0 WIP** |

**Điểm thời gian:** event được ghi tại MES lúc **14:00**, ERP nhận lần đầu lúc **14:20** (**trễ truyền 20 phút**) và nhận bản lặp lúc **14:25** (**25 phút từ event, 5 phút sau lần đầu**). Đề bài **không đưa ngưỡng SLA**, do đó không được tự kết luận chậm 20 phút đã vi phạm hợp đồng. Đây là **sự kiện được nhận sau thời gian phát sinh và có lần gửi lặp**, đủ để kiểm khả năng xử lý trễ và idempotency.

**Không cộng riêng thành phẩm 90 + 6 + 5:** sáu bộ làm lại **nằm trong 100 bộ đã qua lắp ráp**, không phải sáu bộ được sản xuất thêm. Sau tái kiểm, trạng thái đúng là **90 đạt lần đầu + 5 đạt sau làm lại + (4 loại ban đầu + 1 loại sau làm lại) = 100 bộ**.

## 4. Bốn loại thời gian trong tích hợp MES–ERP

### 4.1. Cần lưu giữ riêng các timestamp

| Thời gian | Ý nghĩa | Giá trị của `CF-16` hoặc cách kiểm |
|---|---|---|
| **Event/occurrence time** | Lúc công đoạn thực sự được xác nhận tại MES | **2026-06-16 14:00**, giờ Việt Nam |
| **Source publish/send time** | Lúc MES phát thông điệp qua connector/queue | **Đề không cung cấp**; phải xem MES outbound log |
| **ERP receive time** | Lúc inbound endpoint/queue nhận payload | **14:20**, retry **14:25** ngày 16/06 |
| **ERP processing/posting time** | Lúc rule tạo/xác nhận business effect hoặc accounting document | **Đề không cho timestamp chính xác**; cần lấy actual SAP log/doc header |
| **Business posting date / fiscal period** | Ngày/kỳ mà chứng từ vật tư, confirmation/activity, FI/CO được ghi | Phải kiểm chính sách kỳ **06/2026** và actual document, không tự sao event time thành posting date |

Ngày xảy ra thực tế **khác** ngày ERP biết sự kiện nếu event đến trễ qua ngày hoặc kỳ. Cần quy định rõ trường nào quyết định **manufacturing event date**, trường nào quyết định **FI/CO posting date**, và chính sách xử lý **kỳ đã khóa**. Trong ca chính, cả event và hai lần nhận đều ngày **16/06/2026**, nhưng không có dữ kiện xác nhận ERP post ngay tại 14:20; không nên tạo timestamp giả trong ticket.

### 4.2. Các câu hỏi khi xác nhận đến trễ

1. MES có **business event ID** và timestamp nguồn ổn định không? Có timezone/offset hay đang lưu local time không rõ múi giờ?
2. Đến lúc nhận, order `MO-06` còn cho phép confirmation không, có **operation status** hợp lệ và quyền tương ứng không?
3. Goods issue 6 vòng đã tồn tại chưa? Reference liên kết tới lệnh/công đoạn/rework nào?
4. Một sự kiện đến sau khi **QM disposition** đã xảy ra có được phép tác động lại lệnh không, hay chỉ được đối soát và xử lý ngoại lệ?
5. Nếu kỳ 06/2026 đã khóa khi event đến, yêu cầu approval/backdating/adjustment nào? **Không tự backdate FI** để khớp timestamp MES.
6. Có thể đối chiếu processing status giữa MES acknowledgement, queue và **chứng từ SAP** không, hay thông điệp “success” chỉ nghĩa đã nhận qua HTTP?

Đừng suy cứ **arrival time khác event time** là lỗi SAP. Mục đích kiểm thử là nhận đúng business effect **một lần, đúng lệnh/công đoạn/vật tư/chi phí**, đồng thời giữ được timeline để giải thích sai lệch.

## 5. Khóa chống gửi lặp: phân biệt event với lần truyền

### 5.1. Idempotency là gì?

**Idempotency** nghĩa là xử lý lại **cùng một logical event** có thể trả cùng trạng thái đã xử lý nhưng **không tạo tác động nghiệp vụ bổ sung**. Trong mô hình truyền thông thực tế, gửi **at least once** và retry khi timeout là bình thường; muốn có kết quả **một lần về mặt nghiệp vụ** phải có kiểm soát ở phía consumer hoặc lớp tích hợp, không chỉ trông chờ network luôn gửi đúng một lần.

Với `CF-16`, phải phân biệt:

```text
Logical business event:
  sourceSystem = MES của NM01 (tên technical system phải lấy từ config)
  order = MO-06
  operation = công đoạn làm lại (ID chưa được đề cung cấp)
  eventReference = CF-16
  action = REWORK_CONFIRMATION
  eventTime = 2026-06-16T14:00:00+07:00

Transport attempt 1:
  ERP receivedAt = 2026-06-16T14:20:00+07:00

Transport attempt 2:
  ERP receivedAt = 2026-06-16T14:25:00+07:00
  same logical CF-16, new delivery attempt
```

**Khóa nghiệp vụ đề xuất** cần có đủ phạm vi để duy nhất, chẳng hạn `(sourceSystem, plant, productionOrder, operation, eventReference, action, eventVersion)` với **giá trị operation/version lấy từ hệ thống thật**. Không tự dùng một tên file hoặc **technical message ID của mỗi lần retry** làm khóa duy nhất vì cùng sự kiện có thể mang envelope ID khác. Cũng **không** deduplicate chỉ dựa vào `quantity = 6`, phút 14:00 hoặc số tiền 120.000: hai confirmation hợp lệ khác nhau có thể trùng số lượng và tiền.

Nếu dữ liệu nguồn chưa có business event ID ổn định, phải yêu cầu thiết kế bổ sung **unique logical reference/version/correlation** và chính sách xử lý correction/cancellation, thay vì dùng so sánh mơ hồ để tự bỏ thông điệp.

### 5.2. Mẫu payload để thảo luận mapping, không phải SAP API contract

```json
{
  "sourceContext": "nha-may",
  "businessFactory": "NM01",
  "productionOrder": "MO-06",
  "eventReference": "CF-16",
  "eventType": "REWORK_CONFIRMATION",
  "eventTime": "2026-06-16T14:00:00+07:00",
  "operationId": null,
  "reworkedQuantity": 6,
  "quantityUom": "EA",
  "additionalG1ReplacementQuantity": 6,
  "additionalG1Batch": "G-16",
  "goodsIssueAlreadyPostedSeparately": true,
  "goodsIssueDocumentReference": null,
  "additionalLaborCostVnd": 120000,
  "qualityDisposition": "PENDING_REINSPECTION",
  "automaticFinishedGoodsReceipt": false
}
```

Các trường `operationId` và `goodsIssueDocumentReference` để **`null` vì nguồn thực hành không cho số chứng từ/operation kỹ thuật**. Trước khi cho phép post kết quả cuối, integration phải **tra/điền thông tin từ lệnh và phiếu xuất thực**, hoặc giữ event ở trạng thái chờ đối chiếu theo chính sách. Giá trị `automaticFinishedGoodsReceipt: false` diễn tả **yêu cầu kiểm soát của case**: không tự nhập thêm thành phẩm từ confirmation làm lại; **không khẳng định đây là một field có sẵn trong SAP**.

### 5.3. Pseudocode kiểm soát idempotent effect

```text
onInbound(message):
    validate source, schema, quantity/UoM, order, operation, time, role
    key = stableBusinessKey(message)      # same for both CF-16 attempts

    if key exists as POSTED:
        return previousBusinessResultWithDuplicateFlag()

    if key exists as PROCESSING:
        check lock/recovery policy; do not post in parallel

    check order status and business preconditions
    verify existing G1 goods-issue reference for 6 units
    ensure mapping does not trigger a second backflush
    ensure this rework event does not trigger FG goods receipt

    persist/lock idempotency record per approved integration design
    post one authorized rework confirmation and one labor activity effect
    persist ERP confirmation/CO document refs and mark POSTED
    acknowledge business outcome; retain inbound attempts in audit log
```

**Lưu ý kỹ thuật:** `post` vào SAP và cập nhật bảng trạng thái integration có thể nằm ở **hai giao dịch khác nhau**. Một lỗi mạng sau khi SAP post nhưng trước khi lưu acknowledgement có thể khiến retry đến trong lúc ledger ghi `PROCESSING`. Cần phương án **tra cứu SAP theo external business reference để xác định đã post chưa**, giao dịch/lock đúng cách hoặc pattern inbox/outbox/compensation phù hợp. Đừng chạy lại `post` mù quáng khi chưa biết lần trước đã tạo document.

**Chỉ xác nhận đã xử lý khi nghiệp vụ đạt:** thông điệp được nhận về mặt kỹ thuật nhưng post thất bại **không được đánh `POSTED`**. Có thể trả ACK theo quy tắc transport riêng, nhưng phải tách **transport acknowledgement** khỏi **business posting success** và có cơ chế retry/dead-letter/alert.

## 6. Quy trình xử lý `CF-16` đúng khi vật tư đã ghi riêng

### 6.1. Hai đường ghi nhận phải cùng tham chiếu nhưng không nhân đôi

Từ dữ kiện, phiếu cấp thêm **6 vòng G1 lô `G-16`** ngày **16/06** **đã ghi riêng**. `CF-16` là xác nhận làm lại **6 bộ** và **120.000 đồng nhân công**. Trong hệ thống có cơ chế **backflush** theo confirmation, cần xác định rõ **vật tư nào đã post GI và vật tư nào còn phải backflush**; không được để cùng một sự kiện xuất thêm **6 vòng đã ghi**.

```mermaid
flowchart TD
  A[MES event CF-16 at 14:00] --> B[ERP inbound: 14:20]
  A --> C[Retry of same CF-16 at 14:25]
  B --> D{Stable logical event key already POSTED?}
  C --> D
  D -- Yes --> E[Return prior result, no new business effect]
  D -- No --> F[Verify MO-06, rework op, 6 EA and existing GI for G-16]
  F --> G{GI reference and rework preconditions valid?}
  G -- No --> H[Hold for reconciliation; no blind GI/FG receipt]
  G -- Yes --> I[One rework confirmation and labor cost 120000]
  I --> J[6 units pending QM reinspection]
  J --> K[17/06: QM 5 accepted, 1 rejected]
  K --> L[Total 95 accepted FG GR, 5 scrap]
```

Ba lớp đối soát:

| Lớp | Event/record mong đợi | Một lần gửi lặp được phép tạo thêm gì? |
|---|---|---|
| **MES/integration** | `CF-16` có một logical event, hai delivery attempts 14:20/14:25 | **Một dòng/audit retry**, có thể có ACK lặp; không là business event thứ hai |
| **PP/CO** | Một xác nhận làm lại cho **6 bộ**, một phần công làm lại **120.000 đồng** | **0** confirmation mới / **0 đồng** công mới |
| **MM/IM** | Một phiếu GI riêng **6 vòng G1 lô `G-16`**, tham chiếu `MO-06` | **0 vòng** xuất bổ sung do `CF-16` lặp |
| **QM/FG** | Sáu bộ chờ tái kiểm đến **17/06**; 5 đạt, 1 loại | **0 thành phẩm nhập thêm** ở cả 14:20 và 14:25 |

Trong SAP, goods movement từ confirmation có thể ghi riêng/được cấu hình tự động. Vì vậy điều kiểm là **tổng phát sinh thực theo order, batch và reference**. Nếu confirmation có auto GI theo định mức và phiếu GI cũng đã có, **phải có thiết kế ngăn double issue/mapping phù hợp trước khi chạy**, không sửa số lượng bằng một journal FI bù cuối kỳ.

### 6.2. Không xóa dấu vết retry

Idempotent **không đồng nghĩa xóa lần đến 14:25 khỏi nhật ký**. Nên giữ:

- Hai inbound delivery IDs (nếu kỹ thuật cấp hai ID khác nhau), cùng **logical event `CF-16`**.
- Thời gian MES, gửi, nhận, retry, xử lý; trạng thái `FIRST_POSTED`, `DUPLICATE_NO_EFFECT` hoặc nhãn tương đương.
- ERP confirmation document và CO posting được tạo **ở lần xử lý hợp lệ đầu tiên**.
- Reference tới **material document GI của 6 vòng G1** đã ghi riêng.
- Mã nguyên nhân retry/timeout, ai xử lý exception và kết quả reconciliation cuối cùng.

Không đoán transaction/API chuẩn nếu tenant chưa cho biết. Tùy landscape, bằng chứng có thể được lấy từ **MES outbound log, middleware monitor, IDoc/API message log, application log, production order confirmations, material document và CO line items**. Các công cụ như app monitor hoặc giao dịch SAP cụ thể cần kiểm quyền/version.

## 7. Đối chiếu sản lượng: xác nhận công đoạn ≠ nhập thành phẩm

### 7.1. Cân bằng trạng thái theo ngày

| Mốc | Đã qua lắp ráp / tổng lệnh | Đạt lần đầu | Chờ làm lại/tái kiểm | Loại | Đạt mới sau tái kiểm | Tổng tốt cuối |
|---|---:|---:|---:|---:|---:|---:|
| 14/06 sau cấp phát | Mục tiêu **100** | Chưa có kết quả QM | Chưa có kết luận | Chưa có kết luận | 0 | Chưa kết luận |
| **15/06** | **100** | **90** (chưa GR) | **6** | **4** | 0 | **90** hiện có kết quả đạt |
| **16/06 sau `CF-16`** | Vẫn **100**, không phải 106 | **90** | **6 sau làm lại, chờ tái kiểm** | **4** | 0 | **90** đã được xác nhận đạt |
| **17/06** | **100** | **90** | **0** | **5** (4+1) | **5** | **95** |

Đẳng thức cuối:

```text
100 bộ đã qua lắp ráp
= 90 bộ đạt lần đầu
+ 5 bộ đạt sau làm lại
+ 4 bộ loại trước làm lại
+ 1 bộ loại sau làm lại
= 95 bộ tốt + 5 bộ phế

Số bộ làm lại hoàn tất 16/06 = 6 (là công đoạn của cùng 6 bộ)
Không cộng thêm 6 vào 100 bộ đầu vào.
```

**Tình trạng ngày 15/06:** đề quy định **6 bộ còn dở dang**; **90 bộ hoàn tất chờ nhập kho**. Trong bài tập, WIP giản lược của sáu bộ là **`6 × 60.000 = 360.000 đồng`**, chỉ là **phân loại tại mốc 15/06**, **không phải** dòng chi phí cộng thêm vào cả lệnh. Không tự suy cùng công thức WIP áp dụng cho 16/06 hoặc một rule settlement mặc định của SAP.

### 7.2. Tách confirmation quantity với các trường yield/scrap/GR thực tế

Một inbound event có thể có nhiều trường lượng: **processing quantity**, **yield**, **scrap**, **rework count** và số lượng triggering goods receipt. Cần map đúng nghiệp vụ:

- `CF-16` xác nhận **6 bộ đã trải qua thao tác làm lại**, chưa có kết luận QM cho đến 17/06.
- **Không** ghi “6 bộ đạt chất lượng” ngay tại 14:20 hoặc 14:25.
- **Không** cho auto goods receipt thêm 6 V6 từ `CF-16`; tổng FG GR của ngày 17 là **95**, không phải `90 + 6 + 5` hay `95 + 6`.
- Việc **5 đạt, 1 loại** thuộc kết quả tái kiểm **17/06**; nếu QM đồng bộ muộn/có retry riêng, phải kiểm event identity của **QM** độc lập với `CF-16`.

Trên một hệ thống thật, thao tác rework có thể dùng operation confirmation với yield và quality status theo cấu hình. Không áp đặt rằng field `yield` luôn phải là 0 hoặc 6 trong mọi module: **điều bắt buộc là không cộng quantity công đoạn vào finished-good inventory trước khi đúng điều kiện GR/quality release**. Nếu automatic GR được cấu hình ở operation cuối, kiểm kỹ trigger và thiết kế xử lý/reversal hợp lệ.

### 7.3. Nhập, xuất kho và truy lô thành phẩm

Ngày **17/06** ghi nhận **95 bộ tốt nhập kho**, sau đó **30 bộ** từ nhóm đạt lần đầu xuất cho `KH-06` theo `PX-06`. Tồn thành phẩm cuối:

```text
FG receipt:  95 bộ
FG issue:    30 bộ
FG closing:  65 bộ
FG WIP cuối:  0 bộ theo dữ kiện
FG scrap:     5 bộ
```

Theo nhánh truy xuất có liên quan cùng `MO-06`, nhóm **`TP-14`** là **90 bộ đạt lần đầu**; **`TP-16`** là **5 bộ đạt sau làm lại**. Trong kho còn **60 bộ TP-14 + 5 bộ TP-16 = 65 bộ**; `PX-06` xuất **30 bộ TP-14**, **không có TP-16**. Đây là dữ liệu truy vết để chứng minh `CF-16` **không phải một lệnh xuất hoặc một lô nhập thêm**.

**Không triển khai nhánh thu hồi khách hàng vào phép tính chính:** dữ liệu trả hàng `RT-14A`, `RT-14B` thuộc kịch bản thu hồi tách riêng. Chỉ đối chiếu `PX-06` đã xuất 30 từ TP-14 để xác nhận closing stock **65** ở ca chính.

## 8. Đối chiếu vật tư: 200 vòng định mức, 6 vòng thay, tổng 206 vòng GI

### 8.1. Từ BOM đến goods issue và tồn cuối

| Vật tư | Đầu kỳ | GI ban đầu 14/06 | GI làm lại 16/06 | Tổng xuất | Tồn cuối |
|---|---:|---:|---:|---:|---:|
| **Thân V6** | **105** | **100** | 0 | **100** | **5** |
| **Vòng G1** | **220** | **200** (`G-14`) | **6** (`G-16`) | **206** | **14** |

Phép tính:

```text
Body: 105 - 100 = 5 thân
G1: 220 - (200 + 6) = 14 vòng G1
Net GI quantity of replacement rings for CF-16 = 6 vòng, one physical issue
Additional GI permitted for retry at 14:25 = 0 vòng
```

**Cấu trúc tiêu hao 206 vòng tại cuối `MO-06`:**

| Nơi quy thuộc thực tế | Vòng G1 | Kiểm chứng |
|---|---:|---|
| Trên **95 bộ tốt** | **190** | 95 × 2 vòng/bộ |
| Trên **5 bộ phế** | **10** | 5 × 2 vòng/bộ |
| **6 vòng tháo bỏ** khi làm lại | **6** | Theo phiếu thay 6 vòng |
| **Tổng xuất thực** | **206** | `190 + 10 + 6 = 206` |

Đây là **phân loại sau cùng**, không phải ba lần GI khác nhau sau ngày 16. Nếu ghi nhầm một phiếu xuất 6 vòng vì inbound retry, tổng issue sẽ thành **212** và tồn G1 chỉ còn **8 vòng**, trái với **14 vòng** chuẩn. Kiểm **material code, batch `G-16`, movement, amount, order assignment và external reference** trước khi xử lý chênh.

### 8.2. Không chuyển 6 vòng đã xuất thành “backflush chờ ghi”

Một kiểm soát phù hợp là yêu cầu nhận `CF-16` phải:

1. **Tra** được material document của 6 vòng G1 `G-16`, `MO-06` từ việc cấp phát riêng.
2. Chứng minh **material issue actual** đã ghi đủ 6 và không có goods movement khác cùng business reference.
3. Xác định trường `quantity used` ở MES chỉ là **mô tả vật tư đã dùng**, không phải lệnh xuất mới khi có reference.
4. Nếu thiết kế vẫn yêu cầu backflush, xác minh hệ thống **không tự động backflush trùng** và có rule reconciliation/exception theo từng component.
5. **Không** tạo bút toán FI điều chỉnh để làm khớp chỉ tiêu G1 khi nguyên nhân là material document trùng.

Nếu phiếu xuất chưa thấy nhưng MES báo đã thay 6 vòng, cần điều tra **material posting status, queue retry, material document reversal và reference mapping**. Không tự đặt `material posted = true` vì thấy một dòng trên MES; cũng không auto-post thêm GI rồi hy vọng người khác sẽ đảo một dòng.

## 9. Đối chiếu chi phí lệnh và FI/CO: nhân công làm lại chỉ tính một lần

### 9.1. Cầu nối từ tiêu hao sang actual order cost

| Thành phần chi phí `MO-06` | Phép tính / dữ liệu | Số tiền (đồng) |
|---|---|---:|
| Thân ban đầu | **100 × 50.000** | **5.000.000** |
| Vòng G1 ban đầu | **200 × 5.000** | **1.000.000** |
| Vòng G1 làm lại | **6 × 5.000** | **30.000** |
| **Tổng vật tư** | 5.000.000 + 1.000.000 + 30.000 | **6.030.000** |
| Công lắp ráp ban đầu | Đã phát sinh 14/06 | **1.000.000** |
| Chi phí chung | Đã phát sinh 14/06 | **500.000** |
| **Công làm lại từ `CF-16`** | Post đúng **một** lần | **120.000** |
| **Tổng actual order cost** | 6.030.000 + 1.000.000 + 500.000 + 120.000 | **7.650.000** |

```text
G1 vật tư = 206 × 5.000 = 1.030.000 đồng
Material total = 5.000.000 + 1.030.000 = 6.030.000 đồng
Non-material cost = 1.000.000 + 500.000 + 120.000 = 1.620.000 đồng
Order cost = 6.030.000 + 1.620.000 = 7.650.000 đồng
```

**Kết nối SAP:** goods issue vật tư thường phát sinh giảm stock và tăng chi phí/giá trị lệnh theo valuation; confirmation activity có thể phát sinh CO activity allocation; overhead theo quy tắc costing. **Tên G/L, cost element, activity type và quy tắc bút toán cụ thể không có trong đề**, phải truy order cost line items/FI journal theo cấu hình. Không tự khẳng định `CF-16` là nguồn ghi cả 6 vòng và 120.000 đồng khi **6 vòng đã có phiếu xuất riêng**.

### 9.2. Quy đổi thành phẩm theo giá chuẩn và chênh lệch cuối kỳ

Theo ca chính, **95 bộ tốt** được nhập kho ngày 17/06 với **giá nhập tiêu chuẩn 75.000 đồng/bộ**:

```text
FG receipt at standard = 95 × 75.000 = 7.125.000 đồng
Actual order cost      =                 7.650.000 đồng
Unfavorable variance   =                   525.000 đồng
```

**Không tự phân bổ 525.000 vào giá vốn 30 bộ**: tình huống nói rõ chênh lệch **chưa phân bổ vào giá vốn** trước quyết toán. Tồn và giá vốn ở **giá chuẩn**:

| Đối tượng | Số lượng | Đơn giá chuẩn | Thành tiền |
|---|---:|---:|---:|
| Thành phẩm nhập kho | **95** | **75.000** | **7.125.000** |
| Xuất cho `PX-06` | **30** | **75.000** | **2.250.000** |
| **Thành phẩm tồn kho** | **65** | **75.000** | **4.875.000** |

Trong **phép thử quyết toán riêng** của đề, chuyển đủ **525.000 đồng** đến **đối tượng nhận chênh lệch đã được phê duyệt**, đưa **số dư lệnh về 0**. Nếu muốn kiểm settlement, cần đối chiếu receiver, kỳ, settlement document và posting; không tự gán GL receiver hoặc giả định variance tự chạy vào COGS.

### 9.3. Sai lệch khi duplicate event được post như nghiệp vụ mới

Mỗi dòng dưới đây là **một ca lỗi giả định độc lập từ baseline 7.650.000 đồng**, không cộng dồn giữa các dòng. Hậu quả định lượng giúp định vị lỗi:

| Ca sai độc lập | Phần ghi sai thêm | Tổng cost sai | Variance giả định nếu GR vẫn 95 × 75.000 |
|---|---:|---:|---:|
| **D-A: ghi lại riêng công làm lại** | **+120.000** | **7.770.000** | **645.000** |
| **D-B: xuất lại riêng 6 vòng G1** | **+30.000** | **7.680.000** | **555.000** |
| **D-C: cả GI và công bị lặp cùng lúc** | **+150.000** | **7.800.000** | **675.000** |
| **Chuẩn một event đúng** | **+0** | **7.650.000** | **525.000** |

Ở ca **D-B**, G1 issue sai **212 vòng** và tồn sai **8 vòng** nếu không có điều chỉnh nào khác. Ở ca **D-A**, vật tư vẫn đúng nhưng CO labor cost cao hơn **120.000**. Ở ca **D-C**, hai chứng từ/hiệu ứng đều sai; đây là **một kịch bản lỗi riêng gồm hai loại duplicate effect**, không được cộng vào D-A hoặc D-B khi chấm bài.

**Cảnh báo:** số variance trên là kết quả **tính lại trong giả định chỉ đổi cost và giữ GR chuẩn**. Hệ thống có thể có activity rate/overhead, revaluation hoặc posting khác; vẫn phải kiểm CO actual line items thay vì mặc định đúng bằng các số giả định khi chạy SAP.

## 10. Kiểm thử theo checkpoint: trước khi MES gửi, sau lần đầu, sau retry, sau QM

### 10.1. Bộ test có điều kiện rõ ràng

| Test ID | Trạng thái/trigger | Expected assertion | Evidence |
|---|---|---|---|
| `MES-REWORK-00` | Sau 14/06: GI chuẩn, chưa rework | **100 thân + 200 G1** issued; initial labor **1.000.000**, overhead **500.000**; chưa cộng rework cost | Order component, material and CO documents |
| `MES-REWORK-01` | 15/06: kết quả công đoạn đầu | **90 đạt, 6 chờ làm lại, 4 loại**; 90 chưa GR; WIP đơn giản **360.000** theo giả định tại 15/06 | MES/QM state, order status, stock |
| `MES-REWORK-02` | 16/06 có phiếu cấp bổ sung | **6 vòng G1 `G-16` đã issued riêng**, tổng G1 206, còn 14 | Material doc, batch, order assignment |
| `MES-REWORK-03` | ERP nhận `CF-16` lần đầu **14:20** | **Một** logical confirmation **6 bộ**, labor **120.000**, **0 GI bổ sung từ inbound**, **0 FG GR** | Inbound log, ERP confirmation, CO docs, movement list |
| `MES-REWORK-04` | ERP nhận lại cùng `CF-16` **14:25** | **0 confirmation mới, 0 material GI, 0 labor cost, 0 FG GR**; lưu audit retry | Event key, first-result reference, duplicate log |
| `MES-REWORK-05` | 17/06 tái kiểm | 6 bộ rework → **5 đạt, 1 loại**; tổng **95 đạt, 5 phế, WIP 0** | QM disposition, order actual yield/scrap |
| `MES-REWORK-06` | 17/06 FG GR và PX-06 | FG GR **95**, customer issue **30 TP-14**, FG closing **65** | Material documents, TP-14/TP-16 trace, stock |
| `MES-REWORK-07` | Đối chiếu chi phí lệnh | Actual **7.650.000**, standard FG receipt **7.125.000**, variance **525.000** | Order cost details, valuation, settlement (nếu đã chạy) |

**Tiêu chuẩn test execution:** mỗi checkpoint phải ghi **expected vs actual**, trạng thái result (Passed/Failed/Blocked hoặc tương đương), mã chứng từ thực, client/build, user/role, timestamp, source/target và link bằng chứng. Nếu chỉ có dữ liệu bài tập mà chưa có kết quả chạy trên SAP, ghi **`PENDING_EXECUTION`**, không gắn `PASS` giả.

### 10.2. Bảng trạng thái lần nhận event

| Lần nhận `CF-16` | Cumulative logical confirmations | Cumulative replacement GI | Cumulative rework labor | Cumulative FG GR do CF-16 |
|---|---:|---:|---:|---:|
| Trước inbound, sau phiếu cấp 6 G1 | **0** | **6 vòng** qua phiếu riêng | **0 đồng** | **0** |
| **Sau 14:20, post lần đầu hợp lệ** | **1 event / 6 bộ** | **6 vòng**, không tăng | **120.000 đồng** | **0** |
| **Sau 14:25, retry cùng event** | **1 event / 6 bộ**, không tăng | **6 vòng**, không tăng | **120.000 đồng**, không tăng | **0** |
| **Sau QM 17/06 và GR hợp lệ** | `CF-16` vẫn **1 event** | **6 vòng** thuộc rework | **120.000 đồng** | **0 trực tiếp từ CF-16**; FG GR **95** từ quy trình nhập kho |

Chỉ tiêu **“cumulative replacement GI”** ở bảng trên là **6 vòng lô G-16 riêng**, không gồm **200 G1 ban đầu**. Khi lấy tổng order GI, phải cộng **200 + 6 = 206**, nhưng không cộng 6 từ mỗi delivery attempt.

### 10.3. Test logic retry và recover giữa chừng

Ngoài retry đơn giản, thiết kế các test giả lập:

1. **Mất ACK sau khi ERP đã post:** gửi lại `CF-16`; consumer tìm được confirmation đã post bằng business reference và trả lại kết quả cũ, không post lần nữa.
2. **ERP mới nhận, chưa post:** retry tới trong khi event đang `PROCESSING`; phải lock/serialize/queue hoặc giữ cho tới khi xác định trạng thái, không để hai worker cùng post.
3. **GI reference chưa liên kết:** `CF-16` đến nhưng phiếu 6 vòng chưa thể truy theo reference; giữ exception/reconciliation, không blind backflush.
4. **Message mới sửa nội dung:** cùng event reference nhưng payload thay đổi quantity/cost; phải **phân loại conflicting replay/correction**, không lặng lẽ bỏ hoặc ghi đè như retry giống hệt.
5. **Hai event thực sự khác nhau cùng quantity:** source tạo event ID khác, operation phù hợp; không được tự loại chỉ vì cùng số lượng 6, cùng thời gian hoặc cùng cost.
6. **QM update đến sau:** rework confirmation đã post nhưng quyết định tái kiểm đến muộn; kiểm sự liên kết giữa hai business events và điều kiện FG GR, không tự chuyển sáu bộ thành đạt trước khi có QM result.

## 11. Nhận diện lỗi độc lập: đến trễ, gửi lặp, mapping sai và thiếu kết quả QM

**Mỗi ca dưới đây khởi đầu từ dữ liệu chuẩn `MO-06` và chỉ thay điều kiện nêu; không cộng các lỗi giữa các ca.** Không tự phóng đại việc nhận muộn thành lỗi đã xảy ra khi SLA chưa được cho.

### Ca A — Retry 14:25 làm tăng labor lần thứ hai

**Triệu chứng:** ERP có hai dòng phân bổ công làm lại cùng `CF-16`, mỗi dòng **120.000 đồng**, nhưng material issue 6 vòng và FG receipt vẫn đúng. Order cost thành **7.770.000**, variance **645.000**.

**Điểm tra:** source event ID, posting reference trên CO line items, ERP confirmation counters, duplicate flags, inbound delivery IDs, retry/ACK timeout và user/process responsible. **Không sửa cost bằng điều chỉnh thủ công rồi đóng interface defect**; cần fix idempotency và xử lý document sai bằng reversal/adjustment được phê duyệt, sau đó retest.

### Ca B — Backflush thêm sáu vòng đã cấp

**Triệu chứng:** `CF-16` được post và cấu hình backflush tạo **GI 6 G1 lần nữa** dù phiếu cấp 6 vòng `G-16` đã ghi riêng. Chỉ lỗi GI: issue **212**, tồn **8**, material cost tăng **30.000**, actual order cost **7.680.000**, variance **555.000**.

**Điểm tra:** confirmation goods movements, material document references, batch `G-16`, backflush indicator, component allocation to operation, goods-movement errors/reprocessing queue và order status. Cần loại trừ việc 6 vòng khác thực sự được cấp hợp lệ; trong **ca giả định**, không có issue thứ hai hợp lệ. Sửa mapping/process để không double issue; reversal theo chứng từ gốc và quyền.

### Ca C — Ghi đôi cả GI và công từ cùng retry

**Triệu chứng:** lần 14:25 tạo thêm **GI 6 G1 + labor 120.000**, còn output FG giữ nguyên. Tổng order actual **7.800.000**, variance **675.000**, G1 tồn **8**. Đây là **một ca lỗi tổng hợp riêng**, không đem cộng thêm vào kết quả của ca A và B.

**Điểm tra:** event dedup hoàn toàn thất bại hay chỉ một downstream posting có khóa tham chiếu thiếu? Kiểm lock, duplicate key ở từng consumer, SAP confirmation/material/CO documents và lỗi mạng sau post. Sửa cả điều kiện ACK/retry và accounting reconciliation.

### Ca D — MES báo “6 bộ làm lại xong” bị hiểu thành 6 FG GR

**Triệu chứng giả định:** inbound `CF-16` kích hoạt **nhập thêm 6 bộ V6** ngay 16/06, trước khi QM quyết định. Nếu **sau đó vẫn nhập đúng 95 bộ** ngày 17 và không có xử lý điều chỉnh, tổng FG receipt sai thành **101 bộ**, sau xuất `PX-06` 30 còn **71**, chênh **+6 bộ** so với tồn đúng **65**; giá trị receipt thêm theo chuẩn là **6 × 75.000 = 450.000 đồng**.

**Bản chất:** không phải “sáu bộ mới được sản xuất”, mà là **sáu sản phẩm cũ đi qua công đoạn làm lại**; sau tái kiểm chỉ **5 đạt, 1 loại**. Kiểm operation control key, auto GR trigger, confirmation yield vs rework count, QM stock status, goods receipt references và reversal nếu có. **Không sử dụng số variance của ca A/B/C** để chấm ca D vì FG receipt cũng thay đổi.

### Ca E — Xác nhận đến sau một trạng thái/kỳ khác

Trong **nhánh giả định mới**, `CF-16` đến sau khi QM disposition hoặc sau khi **kỳ 06/2026 đã khóa** (khác với timeline nhận 14:20 trong dữ liệu chính). Consumer không được tự tạo confirmation backdated gây lệch order/cost mà thiếu kiểm soát; phải phân loại **late event**, tra order/quality/period status, xác minh có event đã post và xin cách xử lý theo **process owner + FI/CO** nếu cần adjustment.

Không đổi **event time thực là 16/06 14:00** chỉ để né lỗi giao diện; có thể phải giữ event time nguồn và posting date được cho phép khác nhau, với audit explanation.

### Ca F — Cùng số lượng nhưng khác business event hợp lệ

Hai sự kiện hợp lệ có cùng **6 EA** hoặc **120.000 đồng** nhưng khác **source confirmation ID, operation, order** không phải retry. Consumer bỏ sự kiện thứ hai chỉ vì **so quantity/time** sẽ làm thiếu actual labor hoặc thiếu thao tác. Trong ca `nha-may` chỉ có **một `CF-16` được cho**, nên không tự tạo event thứ hai để cộng vào số chuẩn; đây là **negative test về quy tắc idempotency**, không là khoản phát sinh có thật.

### Ca G — Thông điệp bị nhận nhưng chưa post

Interface trả HTTP/transport ACK, log ghi *received*, nhưng ERP báo validation error hoặc posting queue chưa xử lý. Nếu test chỉ nhìn ACK và đánh `PASSED`, báo cáo có thể **thiếu 120.000 đồng labor**, hoặc không có confirmation của sáu bộ.

Phải so `source publish → inbound receive → application validation → SAP confirmation/CO document → final status`; nếu chưa có business posting, ghi **`PENDING/ERROR/RETRY`** đúng bản chất, phân công owner xử lý và không khẳng định “đã hạch toán”.

## 12. Hồ sơ chứng cứ liên phân hệ cho `CF-16`

### 12.1. Ma trận evidence từ MES tới SAP

| Lớp | Bằng chứng nên có | Điều phải khẳng định được |
|---|---|---|
| **MES source** | `CF-16`, order `MO-06`, rework operation thực tế, **6 bộ**, event time 14:00, resend reason | Có **một logical confirmation** với payload/version xác định |
| **Integration/queue** | Inbound lần đầu **14:20**, lần lặp **14:25**, correlation ID, ACK, xử lý từng attempt | Retry vẫn ánh xạ cùng event, không post hai lần |
| **PP order confirmation** | Confirmation number/counter, operation, order, quantity, timestamps, status | **6 bộ đã làm lại**, không trở thành 6 bộ mới |
| **MM/IM GI** | GI vật tư ban đầu **100 thân + 200 G1**, GI làm lại **6 G1 batch G-16** với document references | Tổng G1 **206**, stock G1 **14**, không có GI trùng |
| **CO/FI** | Material/activity postings, `MO-06` order cost, G/L/cost element thực, reconciliation | Công làm lại **120.000** chỉ một lần, tổng cost **7.650.000** |
| **QM** | Kết quả trước/sau làm lại: **90/6/4** ngày 15 và **5 đạt/1 loại** ngày 17 | Không xuất kho/nhập thành phẩm cho sáu bộ khi chưa tái kiểm |
| **MM FG/warehouse** | FG GR **95**, GI giao **30** từ TP-14, closing FG **65** | Không nhập thành phẩm trùng, không xuất nhầm nhóm |
| **Settlement/period close** | Receipt valuation, variance **525.000**, approved receiver/settlement | Không đưa WIP **360.000** hoặc rework labor vào cost lần nữa |

**Các khóa đối chiếu tối thiểu:** `sourceSystem`, `CF-16`, MES eventTime, production order `MO-06`, operation ID thật, SAP plant/client, component material G1, batch `G-16`, material document/year, confirmation number/counter, CO document/year, QM result và FG GR document. Nếu không có số chứng từ kỹ thuật trong dữ liệu bài tập, để **`PENDING_REFERENCE`**, không tự bịa.

### 12.2. Mẫu record kiểm soát có thể tái sử dụng

```yaml
practiceContextId: nha-may
businessFactory: NM01
case: MES_REWORK_DEDUP
productionOrder: MO-06
logicalMesEvent: CF-16
mesEventTime: "2026-06-16T14:00:00+07:00"
erpReceivedAttempts:
  - "2026-06-16T14:20:00+07:00"
  - "2026-06-16T14:25:00+07:00"
businessExpected:
  reworkQuantityEA: 6
  replacementG1QuantityEA: 6
  replacementG1Batch: G-16
  replacementGoodsIssueAlreadySeparate: true
  additionalG1IssueFromRetryEA: 0
  reworkLaborVND: 120000
  additionalLaborFromRetryVND: 0
  finishedGoodsFromReworkEventEA: 0
  qualityStatusOn16June: PENDING_REINSPECTION
  acceptedAfterReinspectionOn17JuneEA: 5
  rejectedAfterReinspectionOn17JuneEA: 1
  overallGoodFinishedGoodsEA: 95
  finishedGoodsClosingEA: 65
  orderActualCostVND: 7650000
  varianceBeforeSettlementVND: 525000
actualSystemReferences:
  sapClient: PENDING_REFERENCE
  operationId: PENDING_REFERENCE
  firstConfirmationDocument: PENDING_REFERENCE
  separateG1GoodsIssueDocument: PENDING_REFERENCE
  coPostingDocument: PENDING_REFERENCE
  fgGoodsReceiptDocument: PENDING_REFERENCE
testStatus: PENDING_EXECUTION
```

Đây là **minh họa cấu trúc record nghiệm thu**, không phải định dạng chuẩn của SAP. Lưu **audit và evidence đúng quyền**, che thông tin cá nhân/hệ thống nhạy cảm; nếu chưa có kết quả actual thì không nâng `testStatus` thành `PASS`.

### 12.3. Phân vai khi có lệch

| Owner | Nội dung xác minh |
|---|---|
| MES key user/integration owner | Event identity, timestamps, retries, duplicate reason, outbound delivery log |
| Middleware/Basis/integration developer | Correlation mapping, idempotency persistence, ACK, queue, partial retry/timeout, external references |
| PP functional/production supervisor | MO-06, operation, rework quantity, confirmation, auto goods movement/auto GR rules |
| MM/warehouse owner | GI 6 G1 lô G-16, stock balance, duplicate movements/reversals, lot trace |
| QM owner | Reinspection status ngày 16–17, 5 accept/1 reject, release to stock |
| CO/FI controller | Actual cost, activity allocation, posting period, variance/settlement, ledger reconciliation |
| QA/test lead | Expected vs actual, regression scope, defect lifecycle, UAT sign-off evidence |

Không để một team duy nhất kết luận “interface xanh nên xưởng đã đúng”. Cần xác minh **sự kiện nguồn, business effect ở SAP, kho, QM và CO/FI** trong cùng bộ chứng cứ.

## 13. Quy trình xử lý defect, correction và điều kiện retest

### 13.1. Một hồ sơ defect điển hình

**Title minh họa:** `MO-06/CF-16: ERP xử lý bản gửi lặp lúc 14:25 làm công làm lại ghi hai lần`.

| Trường defect | Dữ kiện cần ghi |
|---|---|
| Environment/build | QAS/client và interface build thực, **đề chưa cung cấp nên phải ghi khi test** |
| MES reference | `CF-16`, `MO-06`, event time **14:00 16/06** |
| Attempts | ERP nhận **14:20** và lặp **14:25** cùng ngày, giờ Việt Nam |
| Preconditions | 100 bộ đã qua lắp ráp; 6 rework pending; GI **6 G1 G-16 đã ghi riêng** |
| Expected | Một confirmation rework 6, labor **120.000**, **0 duplicate GI/FG** |
| Actual | Chỉ ghi **điều thực sự quan sát được** từ logs và SAP docs; không suy từ case giả định |
| Financial impact | Nếu labor bị lặp đơn lẻ: +**120.000**, cost sai **7.770.000**, variance sai **645.000** |
| Root cause hypothesis | Thiếu stable event key, ACK timeout, double processing, backflush mapping...; cần chứng minh |
| Fix/retest | Điều chỉnh integration hoặc config theo change approval; tái tạo riêng một fixture tương đương và gửi lại cùng event |

### 13.2. Khôi phục khi đã có posting sai

**Không xóa trực tiếp CO/FI/material documents hoặc thay đổi source confirmation tùy tiện** để làm sạch số. Chọn phương án sau khi có review nghiệp vụ:

1. **Đóng băng phạm vi bị ảnh hưởng:** xác định event IDs, orders, material documents, cost postings, dates và kỳ; ngăn retry tự động tạo thêm tác động.
2. **Tra hiệu lực posting:** nếu chỉ duplicate inbound log nhưng không tạo document → không cần reversal nghiệp vụ, chỉ sửa/kiểm idempotency và audit.
3. **Nếu đã tạo duplicate GI:** xác định chính xác GI sai và trạng thái downstream; cân nhắc **reversal** theo quy tắc IM/stock/QM cho chính chứng từ trùng, có chứng cứ và phê duyệt.
4. **Nếu duplicate activity/labor:** xử lý cancellation/reversal/correction qua cơ chế PP/CO được hỗ trợ, tránh bút toán “bù” làm báo cáo cost center/order mất traceability.
5. **Nếu tạo nhầm FG GR 6 bộ:** kiểm stock/quality/issue liên quan và xử lý nghiệp vụ đúng quyền trước khi tiếp tục giao hàng; không mặc định FG đã có thể đảo nếu đã bán hoặc chuyển kho.
6. **Rerun retest theo build mới** với fixture cô lập, xác nhận hai attempts của cùng event chỉ tạo **một** tác động; chạy regression với event khác hợp lệ và các luồng xác nhận khác.
7. **Finance/QM/PP/MM sign-off** trên stock, order cost, output và quality state, không chỉ nhìn status “Fixed” của interface ticket.

### 13.3. Điều kiện nghiệm thu lại

| Cấp kiểm | Tiêu chí tối thiểu |
|---|---|
| **Technical readiness** | Change/fix được phê duyệt và deploy đúng client; queue, log, stable event key và retry handling có evidence |
| **Business reprocessing** | `CF-16` có thể được nhận đầu tiên và gửi lại, nhưng ERP giữ **một confirmation 6 bộ**, **một labor cost 120.000**, **một GI 6 G1 đã có riêng**, **không auto FG GR** |
| **Material/quality reconciliation** | G1 issue **206**, tồn **14**; QM **95 đạt + 5 loại**, WIP cuối **0**; FG GR **95**, issue **30**, tồn **65** |
| **CO/FI reconciliation** | Cost **7.650.000**, FG receipt standard **7.125.000**, variance **525.000** trước settlement; không cộng WIP riêng hoặc nhân công lần hai |
| **Regression and sign-off** | Không mất event hợp lệ do dedup quá rộng; không làm hỏng confirmation bình thường, other orders, goods movements, QM; có owner và evidence |

Nếu MES retry đã được nhận nhưng chưa có đủ document refs để kiểm FI/MM/CO, trạng thái đúng là **`PENDING_EVIDENCE`**, không phải nghiệm thu hoàn tất. Không chốt sản xuất/settlement khi còn **duplicate effect chưa giải thích** trên order.

## 14. Bài tập thực hành độc lập

**Dùng duy nhất dữ kiện `nha-may` của nhánh `MO-06`** đã trình bày. Số liệu là **đồng**, đơn vị vật tư **thân, vòng G1**, sản lượng **bộ V6**; tất cả timestamps theo giờ Việt Nam. Các nhánh A–D ở phần lỗi là độc lập. Nếu mô phỏng trạng thái SAP, ghi rõ `ASSUMPTION` cho những trường ID, account hay integration behavior đề chưa cho.

### Bài 1 — Tái dựng timeline và trạng thái công đoạn

1. Xác định event time của `CF-16`, thời điểm ERP nhận đầu tiên và lần retry; tính độ lệch tính bằng phút.
2. Đến hết ngày **15/06**, phân 100 bộ thành các nhóm trạng thái nào? Vì sao **90 bộ tốt chưa tự được coi là FG GR**?
3. Sau **14:20 ngày 16/06**, đã có thể nhập thêm 6 bộ FG không? Nếu chưa, trạng thái phù hợp của sáu bộ là gì?
4. Đến **17/06**, tính tổng tốt/phế, FG GR, FG issue theo `PX-06`, tồn FG và WIP cuối.

### Bài 2 — Kiểm idempotency và hai luồng postings

1. Đề xuất stable business key đủ phân biệt `CF-16` với retry và một event khác cùng số lượng.
2. Khi inbound lần 14:25 đến, viết expected count **confirmation, labor, extra GI, FG GR** và kiểu ACK có thể trả.
3. Nếu MES đưa `additionalG1ReplacementQuantity=6` trong payload nhưng phiếu GI 6 vòng `G-16` đã có, consumer phải kiểm gì trước khi post?
4. Vì sao trông chờ mỗi transport message chỉ gửi một lần là không đủ? Trình bày ca mất ACK sau khi SAP đã post.
5. Một message mới có cùng business key nhưng khác quantity: nên phân loại là duplicate bình thường hay conflicting correction cần điều tra?

### Bài 3 — Đối chiếu vật tư, sản lượng và chi phí

1. Tính G1 còn sau GI 200 vòng ngày 14/06, sau cấp thêm 6 vòng, và giải thích tổng issued **206** phân bổ ra sao.
2. Tính order cost theo các khoản thân, G1, labor ban đầu, overhead và labor làm lại. Giải thích vì sao WIP **360.000** tại 15/06 không được cộng thêm.
3. Tính giá nhập 95 bộ ở giá chuẩn 75.000, variance trước quyết toán, giá vốn 30 bộ theo giá chuẩn và tồn FG 65 bộ.
4. Trong **hai ca riêng biệt**, lần 14:25 chỉ làm lặp **120.000 đồng labor** hoặc chỉ làm lặp **GI 6 vòng G1**. Tính order cost, variance và tồn G1 của mỗi ca.

### Bài 4 — Phân biệt luồng kiểm toán và lỗi quality

1. Viết sáu đầu mối evidence từ MES đến CO/FI đủ chứng minh **`CF-16` chỉ có một business effect**.
2. Nếu ERP cho FG GR thêm 6 bộ ngay 16/06 rồi vẫn GR 95 bộ ngày 17, tính FG receipt sai và tồn FG cuối nếu xuất 30; nêu phải chặn ở đâu.
3. Nếu log cho thấy inbound nhận 14:20 nhưng không có SAP confirmation document, nên đánh `PASSED`, `PENDING` hay `FAILED/BLOCKED` trong test tích hợp? Chỉ rõ điều kiện phân loại.
4. Nếu người kiểm chưa có quyền xem CO line items, cần ghi kết luận và hành động gì để không vô tình ký nghiệm thu sai?

### Bài 5 — Đề xuất checklist nghiệm thu rework interface

Thiết kế một hồ sơ có các cột:

```text
Case/test ID | MES event ID | Source event time |
ERP receive attempts | ERP posting status | Order/operation |
Material document ref/batch/quantity | ERP confirmation ref |
CO cost document/ref | QM disposition | FG GR/GI |
Expected vs actual | Defect/fix version |
Owner | Evidence link | Retest result | Sign-off
```

Nêu ít nhất **ba negative/regression cases**: duplicate retry, thiếu GI reference, và **sự kiện hợp lệ khác cùng quantity**. Từ đó đặt điều kiện go/no-go trước khi lệnh được quyết toán.

## 15. Đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở đáp án sau khi đã tự lập timeline, số dư và hồ sơ event</summary>

### Bài 1

- MES event **14:00 ngày 16/06**; ERP nhận lần đầu **14:20**, trễ truyền **20 phút**; lặp **14:25**, cách event **25 phút** và lần nhận đầu **5 phút**. Không có SLA nên không tự nói vi phạm ngưỡng.
- Ngày 15/06: **90 đạt lần đầu, 6 chờ làm lại, 4 loại = 100**. **90 còn chờ nhập kho**, nên confirmation/QM status không phải FG GR.
- Ngày 16/06, `CF-16` hoàn thành thao tác làm lại 6 bộ nhưng **sáu bộ vẫn chờ tái kiểm**; **0 FG GR mới** từ inbound event.
- Ngày 17/06: tái kiểm **5 đạt, 1 loại**; tổng **95 tốt, 5 phế**, **95 GR**, xuất **30**, còn **65 FG**, **WIP 0**.

### Bài 2

- Khóa đề xuất có **source system + plant/order + operation + event reference `CF-16` + action/version** ổn định qua retry; thông điệp gửi lại có thể có technical delivery ID khác nhưng không được tạo business posting mới.
- Sau 14:20: **1 logical event/6 bộ, labor 120.000, GI riêng 6 G1, FG GR 0**. Sau 14:25: **cũng y như vậy**, với số phát sinh **mới = 0** trên cả confirmation, GI, labor, FG. Có thể trả prior business acknowledgement có cờ duplicate, giữ retry audit log.
- Phải đối chiếu material document **6 vòng `G-16`**, order assignment/reference, backflush config và posting status trước khi có thêm GI.
- Mất ACK sau post làm retry trở lại; consumer tra posting theo stable business reference, **không được post lại mù quáng**. Payload khác với cùng key đòi **conflict/correction handling** và audit, không im lặng coi giống hệt.

### Bài 3

| Chỉ tiêu | Kết quả đúng |
|---|---:|
| G1 sau GI ban đầu 200 | **20 vòng** |
| G1 sau GI thay thêm 6 | **14 vòng** |
| G1 total issue | **206 = 190 trên 95 tốt + 10 trên 5 phế + 6 tháo bỏ** |
| Order cost | **7.650.000 đồng** |
| FG GR 95 × 75.000 | **7.125.000 đồng** |
| Variance bất lợi trước settlement | **525.000 đồng** |
| Giá vốn 30 bộ ở giá chuẩn | **2.250.000 đồng** |
| Tồn FG 65 bộ ở giá chuẩn | **4.875.000 đồng** |

Order cost = **5.000.000 thân + 1.030.000 G1 + 1.000.000 công ban đầu + 500.000 overhead + 120.000 công làm lại**. WIP **360.000** chỉ là cách phân loại sáu bộ tại 15/06, **không là chi phí mới**.

- **Chỉ labor duplicate:** cost **7.770.000**, variance **645.000**, G1 stock **14**.
- **Chỉ GI duplicate:** cost **7.680.000**, variance **555.000**, G1 stock **8** (issue **212**). Không gộp hai lỗi.

### Bài 4

- Bằng chứng: MES event `CF-16`/14:00; inbound attempts 14:20/14:25 và idempotency key; ERP PP confirmation; material doc issue 6 G1 `G-16`; CO labor **120.000**; QM 5/1 và stock FG 95/65; FI/CO cost reconciliation **7.650.000**. Không tự bịa document IDs.
- Nếu post nhầm thêm 6 FG: tổng GR **101** và tồn sau xuất 30 là **71**, sai +**6**; theo giá chuẩn receipt ghi thừa **450.000**. Chặn auto GR từ rework event/đúng QM gate và xử lý reversal nếu đã post theo phê duyệt.
- Inbound received không đồng nghĩa ERP business posted. Nếu chưa xử lý xong, ghi **`PENDING/BLOCKED`** với lý do và owner; nếu kiểm đủ đến assertion cần xác nhận ERP posting nhưng post fail, ghi **`FAILED`**; không `PASSED`.
- Thiếu quyền CO: ghi **`PENDING_EVIDENCE`** cho cost assertion và nhờ CO/FI owner có quyền cung cấp xác nhận; không dùng test PP/MM pass để bao luôn cost.

### Bài 5

Checklist cần **stable event ID, source/target timestamps, hai attempts, ERP confirmation reference, GI material reference `G-16`, CO activity posting, QM result, FG receipt/issue và owner sign-off**.

Regression gồm: (1) retry same business key không tạo effect; (2) GI reference thiếu được giữ exception, không blind backflush; (3) event hợp lệ khác cùng quantity không bị drop; (4) conflict payload được phân loại; (5) replay after lost ACK vẫn idempotent; (6) late event gặp order/period closed đi theo exception policy.

Để quyết toán: confirmed **95 FG, 5 scrap, 206 G1 issued, 14 G1 remaining, 65 FG stock**, order actual **7.650.000**, variance **525.000**, mọi retry có trạng thái rõ và người có quyền đã phê duyệt.

</details>

## 16. Checklist kết thúc đối soát xác nhận MES đến trễ/gửi lặp

- [ ] Chỉ dùng **`nha-may` / `NM01` / 06-2026** và nhánh `MO-06`; không cộng số MO-07, SO-M6, mẻ ME-20 hay chi phí PM-22.
- [ ] `MO-06` **100 bộ V6** giữ **BOM B1** theo **`EC-06`**, định mức **100 thân + 200 G1**; không tự nổ B2.
- [ ] Log nhận được **`CF-16` event 14:00**, inbound lần đầu **14:20**, retry **14:25 ngày 16/06**, có timezone và correlation.
- [ ] Cả hai delivery attempts được map về **một logical event**; technical ACK không thay bằng chứng business posting.
- [ ] Rework confirmation được ghi **đúng một lần cho 6 bộ**, không tăng thành **12 bộ** sau retry.
- [ ] **6 vòng G1 lô `G-16`** đã có GI riêng; `CF-16` không tạo lại GI hoặc backflush trùng.
- [ ] Chi phí công làm lại **120.000 đồng** được ghi **một lần**, có document/reference theo order.
- [ ] Ngày 16/06 **sáu bộ chờ tái kiểm**, không nhập thêm **6 FG** từ confirmation.
- [ ] Ngày 17/06 tái kiểm **5 đạt, 1 loại**; tổng **95 tốt, 5 phế**, WIP cuối **0**.
- [ ] Số G1 đã xuất **206**, gồm **190 trên hàng tốt + 10 trên hàng phế + 6 tháo bỏ**; G1 tồn **14**, thân tồn **5**.
- [ ] FG GR **95**, PX-06 xuất **30 TP-14**, FG tồn **65 = 60 TP-14 + 5 TP-16**.
- [ ] Tổng cost lệnh **7.650.000 đồng** gồm G1 **1.030.000** và labor rework **120.000** đúng một lần; WIP **360.000** tại 15/06 không cộng thêm.
- [ ] FG receipt chuẩn **7.125.000**, giá vốn 30 bộ chuẩn **2.250.000**, tồn 65 bộ chuẩn **4.875.000**, variance trước quyết toán **525.000**.
- [ ] Đã kiểm từng posting theo **MES event ID, order/operation, material document, batch, confirmation number, CO/FI journal, QM decision**, không chỉ tổng Nợ/Có.
- [ ] Có test retry/lost ACK, parallel processing, missing GI ref, conflicting payload, valid distinct event và late/closed-period handling đúng quyền.
- [ ] Mọi lỗi đều có root cause, owner, corrected posting/reversal hợp lệ, retest/regression và evidence; không đóng UAT khi còn thiếu xác nhận MM/QM/CO/FI trọng yếu.

**Nguyên tắc cuối:** đồng bộ MES–ERP đúng không chỉ là nhận đủ thông điệp. Phải bảo đảm **một sự kiện sản xuất → một hiệu ứng nghiệp vụ hợp lệ**, dù thông điệp đến muộn hay lặp lại, rồi đối chiếu tới **vật tư đã cấp, chất lượng, thành phẩm nhập–xuất và chi phí lệnh**. Chỉ khi `CF-16` không làm tăng vật tư/công/sản lượng lần hai và các số chuẩn của `MO-06` đều khớp, mới có cơ sở kết luận quy trình thực hiện sản xuất được kiểm chứng.
