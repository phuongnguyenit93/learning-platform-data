# Goods issue thủ công, backflush và ảnh hưởng đến tiêu hao vật tư

## 1. Mục tiêu và phạm vi

Khi thực hiện một lệnh sản xuất trên SAP, **xác nhận hoàn thành công đoạn** (*production confirmation*) và **ghi nhận xuất vật tư cho lệnh** (*goods issue, GI*) là hai sự kiện nghiệp vụ có liên quan nhưng không đồng nhất. Một công đoạn có thể được xác nhận mà bút toán xuất vật tư tự động bị lỗi; một vật tư có thể đã xuất thủ công trước khi công đoạn hoàn thành; và cùng một lượng vật tư có thể bị ghi nhận tiêu hao hai lần nếu người thực hiện không phân biệt cách xuất.

Bài học thuộc chủ đề **Thực hiện sản xuất** của module `SAP_FUNCTIONAL`, kết nối SAP PP với quản lý kho/MM, kiểm soát chi phí/CO và ghi sổ/FI. Sau bài học, người học có thể:

1. Giải thích cơ chế goods issue thủ công và backflush, điều kiện sử dụng và khác biệt về thời điểm hạch toán.
2. Theo dõi lượng yêu cầu theo BOM, lượng xuất thực tế, tồn kho và chi phí phát sinh trên một lệnh sản xuất.
3. Phân tích sai lệch giữa số lượng đã xác nhận sản xuất và lượng tiêu hao vật tư đã thực sự được ghi nhận.
4. Nhận diện lỗi backflush, xuất trùng, xuất thiếu, sai batch/storage location, sai ngày hạch toán và xử lý bằng chứng từ có thể truy vết.
5. Đối chiếu chứng từ lệnh sản xuất, movement type, material document, FI/CO và tồn kho trước khi kết luận một sai lệch đã được khắc phục.

Các tên giao dịch thường thấy trong SAP ERP/SAP S/4HANA như `MIGO`, `CO11N`, `CO15`, `CO13`, `CO03`, `MB51` hoặc `COGI` chỉ là **ví dụ điểm truy cập**: Fiori app, phân quyền, tên thao tác và cơ chế phát sinh movement phụ thuộc phiên bản và cấu hình doanh nghiệp. Hướng dẫn này tập trung vào **production order cho sản xuất rời rạc** và nguyên tắc đối chiếu; với process order, EWM hoặc tích hợp MES, cần ánh xạ lại bước thao tác/chứng từ tương ứng. Không coi số liệu giả định dưới đây là dữ liệu của một hệ thống SAP cụ thể.

## 2. Hiểu đúng goods issue thủ công và backflush

### 2.1. Goods issue thủ công

**Goods issue thủ công** là thao tác người có thẩm quyền ghi nhận lượng nguyên vật liệu thực tế xuất cho production order, thông thường bằng **movement type `261`** khi xuất từ kho cho lệnh. Chứng từ vật tư được tạo khi giao dịch được post thành công, làm giảm tồn kho của vật tư tại location/stock phù hợp và ghi nhận tiêu hao/chi phí cho đối tượng lệnh tùy cấu hình định giá và hạch toán.

Người thao tác cần xác định đúng:

- Production order, material, plant, storage location, batch/serial (nếu quản lý), loại stock và ngày hạch toán.
- Số lượng, đơn vị tính, reservation hoặc component item được tham chiếu; lượng còn yêu cầu và lượng đã xuất.
- Tình trạng tồn kho khả dụng, phân quyền, kỳ kế toán/kho đang mở và ràng buộc kho/EWM.

Thao tác thủ công hữu ích khi vật tư cần ghi nhận theo **lượng thực cấp phát**, xuất trước công đoạn, xuất không theo tỷ lệ cố định hoặc cần kiểm soát bằng scan/batch riêng. Việc tạo material document `261` không tự chứng minh rằng công đoạn đã hoàn thành hay thành phẩm đã nhập kho.

### 2.2. Backflush

**Backflush** là cơ chế hệ thống tự xác định lượng linh kiện/nguyên liệu cần tiêu hao từ dữ liệu kế hoạch (thường là BOM, phân bổ component vào operation và các thông số liên quan), sau đó **tự động đề nghị/ghi nhận GI khi có confirmation thích hợp**. Trong luồng sản xuất rời rạc phổ biến, bút toán tiêu hao vẫn là movement `261` vào production order, nhưng được kích hoạt qua confirmation thay vì người dùng vào màn hình GI riêng.

Điều kiện cần kiểm tra trong cấu hình thực tế gồm: chỉ báo backflush của component/material, quy tắc ưu tiên tại work center/operation hoặc production order, mapping component–operation, BOM quantity và UoM, kho cấp phát, batch determination, quyền và cấu hình xử lý lỗi. Không mặc định mọi component của một BOM đều backflush hoặc mọi confirmation đều phát sinh GI thành công.

**Điểm mấu chốt:** confirmation có thể là sự kiện kích hoạt tự động, nhưng **bằng chứng đã tiêu hao** vẫn phải là goods movement được post thành công (hoặc chứng từ tương đương trong thiết kế tích hợp). Trạng thái một lệnh đã xác nhận không đủ để kết luận mọi vật tư đã xuất.

### 2.3. Bảng so sánh hai phương thức

| Nội dung | Goods issue thủ công | Backflush |
|---|---|---|
| Ai/sự kiện kích hoạt | Người được phân quyền post GI | Confirmation hoặc sự kiện sản xuất đã cấu hình kích hoạt tự động |
| Nguồn lượng xuất | Lượng thực cấp phát/người dùng nhập, có thể tham chiếu reservation | Lượng hệ thống tính từ BOM, sản lượng xác nhận và quy tắc cấu hình |
| Thời điểm ghi nhận | Lúc post chứng từ GI | Lúc GI tự động được post thành công trong/đi kèm xử lý confirmation |
| Điểm kiểm soát | Kiểm material, order, location, batch, quantity, posting date | Kiểm chỉ báo backflush, master data, confirmation, lỗi goods movement |
| Rủi ro điển hình | Quên post, xuất nhầm lượng/đối tượng, post trùng | Lỗi tự động xuất, sai định mức, sai batch/kho, confirmation lặp |
| Dấu vết kiểm toán | Material document tham chiếu order/reservation | Material document và liên kết với confirmation/order, log lỗi khi chưa post |

Một production order có thể đồng thời chứa **component thủ công** và **component backflush**. Cần thống nhất quy tắc cho từng component để không ghi `261` thủ công rồi để hệ thống tiếp tục backflush cùng phần đã xuất, trừ khi đây là nghiệp vụ có chủ đích và lượng còn lại đã được điều chỉnh/đối chiếu rõ ràng.

### 2.4. Luồng chứng từ nhìn từ các phân hệ

```mermaid
flowchart LR
    A[BOM, routing, master data] --> B[Production order và component reservation]
    B --> C{Phương thức xuất vật tư}
    C -- Thủ công --> D[Post GI 261 cho production order]
    C -- Backflush --> E[Confirmation operation/order]
    E --> F{GI tự động post thành công?}
    F -- Có --> G[Material document GI 261]
    F -- Không --> H[Goods movement error / cần xử lý]
    D --> I[Tồn kho giảm và tiêu hao ghi vào lệnh]
    G --> I
    H --> J[Kiểm log, sửa nguyên nhân và xử lý lại]
    J --> G
    E --> K[Trạng thái xác nhận và dữ liệu sản lượng]
    I --> L[Đối chiếu chi phí thực tế của production order]
```

Luồng trên thể hiện logic, không bắt buộc mọi hệ thống sử dụng đúng tên app/giao dịch. Goods receipt thành phẩm là bước riêng, thường thấy movement `101` vào kho từ production order; **không được nhầm `101` với xuất nguyên liệu `261`**.

## 3. Bài toán thực hành: một lệnh có hai cách xuất vật tư

Doanh nghiệp giả định sản xuất thành phẩm `FG-VALVE-01` tại plant `P100`. Lệnh sản xuất `PRD-260401` được phát hành cho **100 EA thành phẩm**. Để cô lập cơ chế GI, bài tập giả định không có scrap, không thay thế BOM, không thay đổi định mức, không hoàn trả nguyên vật liệu, tất cả stock đều thuộc unrestricted use và không có giao dịch kho nào khác trong kỳ quan sát.

### 3.1. Dữ liệu nền

| Thuộc tính | Giá trị |
|---|---|
| Production order | `PRD-260401` — mã minh họa, loại sản xuất rời rạc |
| Plant / storage location xuất nguyên liệu | `P100` / `RM01` |
| Thành phẩm / số lượng mục tiêu | `FG-VALVE-01`, `100 EA` |
| Component A | `RM-STEEL-01`, **2 EA** cho 1 EA thành phẩm; **xuất thủ công** |
| Component B | `RM-SEAL-01`, **0,5 KG** cho 1 EA thành phẩm; **backflush** |
| Tồn đầu kỳ của A | `250 EA` tại `P100/RM01` |
| Tồn đầu kỳ của B | `70 KG` tại `P100/RM01` |
| Giá định lượng tham khảo của A | `30.000 VND/EA` |
| Giá định lượng tham khảo của B | `80.000 VND/KG` |
| Đợt xác nhận thứ nhất | `40 EA` thành phẩm tốt |
| Đợt xác nhận thứ hai | `60 EA` thành phẩm tốt |
| Ngày nghiệp vụ mô phỏng | Đợt 1: `10/04/2026`; đợt 2: `11/04/2026`; cùng kỳ kế toán mở |

**Lưu ý đơn vị:** `EA` của thép là đơn vị giả định cho linh kiện dạng chiếc; `KG` của vật liệu B là đơn vị khối lượng. Không cộng trực tiếp `200 EA` với `50 KG`. Giá trong bảng phục vụ minh họa tính chi phí; giá trị hạch toán thật có thể chịu ảnh hưởng của standard price, moving average price, actual costing, price difference, tỷ giá và quy tắc account determination.

### 3.2. Kế hoạch tiêu hao theo BOM

```text
Planned component A = 100 EA FG × 2 EA A / EA FG = 200 EA A
Planned component B = 100 EA FG × 0,5 KG B / EA FG = 50 KG B

Planned value A = 200 EA × 30.000 VND/EA = 6.000.000 VND
Planned value B = 50 KG × 80.000 VND/KG = 4.000.000 VND
Planned material value of this scope = 10.000.000 VND
```

`10.000.000 VND` chỉ là **giá trị vật tư theo định mức của hai component**. Nó không bao gồm lao động, máy, overhead, vật tư khác, chi phí chênh lệch giá hoặc chi phí nhập kho thành phẩm. Không đồng nhất con số này với tổng giá thành hoàn thành hay trị giá thành phẩm nhận kho.

### 3.3. Timeline thao tác chuẩn

| Thời điểm | Người/cơ chế thực hiện | Sự kiện | Kết quả GI kỳ vọng |
|---|---|---|---|
| Trước xác nhận đợt 1 | Thủ kho | Xuất thủ công A `80 EA` cho `PRD-260401` | `261`, A giảm `80 EA` |
| Đợt 1: xác nhận `40 EA` tốt | Operator / confirmation | Hệ thống backflush B theo `40 × 0,5` | `261`, B giảm `20 KG` nếu post thành công |
| Trước xác nhận đợt 2 | Thủ kho | Xuất thủ công A `120 EA` | `261`, A giảm `120 EA` |
| Đợt 2: xác nhận `60 EA` tốt | Operator / confirmation | Hệ thống backflush B theo `60 × 0,5` | `261`, B giảm `30 KG` nếu post thành công |

Giả định A không có chỉ báo backflush và B không được thủ kho xuất thủ công trong luồng chuẩn. Sản lượng xác nhận theo từng đợt `40 + 60 = 100 EA`, không có xác nhận trùng. Lượng backflush của B giả định tỷ lệ trực tiếp với **good yield** trong case không có scrap. Nếu thực tế có scrap, rework, fixed scrap hoặc rounding theo lượng đóng gói, phải dùng công thức và cài đặt của hệ thống để xác định lượng thực xuất.

### 3.4. Tính tồn kho, tiêu hao và giá trị sau từng đợt

| Mốc | A xuất lũy kế (`EA`) | A tồn (`EA`) | B xuất lũy kế (`KG`) | B tồn (`KG`) | Giá trị tiêu hao lũy kế (`VND`) |
|---|---:|---:|---:|---:|---:|
| Đầu kỳ | 0 | 250 | 0 | 70 | 0 |
| Sau đợt 1 | 80 | 170 | 20 | 50 | 4.000.000 |
| Sau đợt 2 | 200 | 50 | 50 | 20 | **10.000.000** |

Kiểm chứng độc lập:

```text
GI_A = 80 + 120 = 200 EA
GI_B = (40 × 0,5) + (60 × 0,5) = 20 + 30 = 50 KG

Remaining_A = 250 - 200 = 50 EA
Remaining_B = 70 - 50 = 20 KG

Material cost after confirmation 1:
  (80 × 30.000) + (20 × 80.000) = 4.000.000 VND
Material cost after confirmation 2, cumulative:
  (200 × 30.000) + (50 × 80.000) = 10.000.000 VND
```

Nếu số lượng xuất thực tế và cấu hình giá đúng như giả định, chi phí vật tư ghi nhận cho lệnh tương ứng hai phần: A `6.000.000 VND`, B `4.000.000 VND`. Khi lấy số trong SAP, phải phân biệt **giá trị material document**, **actual cost được gán cho order** và **số tổng hợp trên báo cáo chi phí**; chúng có thể khác theo thời điểm cập nhật và quy tắc định giá.

## 4. Thực hành thao tác và đối chiếu trên SAP

### Bước 1 — Kiểm tra production order và dữ liệu chủ

Trước khi post, mở lệnh `PRD-260401` và ghi nhận: plant, order type, thành phẩm, số lượng, trạng thái phát hành, BOM/components, reservation, routing/operation, storage location cấp phát, chỉ báo backflush, batch/serial, đơn vị tính, quantity đã withdraw và ngày nghiệp vụ. Kiểm tra vật tư A dùng GI thủ công, B dùng GI tự động theo thiết kế của case.

Các nơi cấu hình có thể ảnh hưởng đến GI gồm material master, BOM, work center/operation, production order/component assignment, production version và custom setting của confirmation/goods movements. **Không tự sửa master data trên môi trường vận hành chỉ để làm bài**; dùng sandbox hoặc thực hiện theo quy trình phê duyệt. Không khẳng định chỉ báo backflush ở một màn hình duy nhất có hiệu lực trong mọi cấu hình.

### Bước 2 — Xuất thủ công component A cho đợt 1

Từ thao tác post goods movement phù hợp với tenant (ví dụ `MIGO` hoặc Fiori app tương ứng):

1. Chọn nghiệp vụ **Goods Issue** và tham chiếu production order hoặc reservation phù hợp.
2. Chọn material `RM-STEEL-01`, plant `P100`, storage location `RM01`, lượng **`80 EA`**, movement type **`261`**, batch nếu được yêu cầu và posting date `10/04/2026`.
3. Xem trước/kiểm tra dữ liệu, rồi post. Lưu **material document number, document year, item**, số lượng và thông điệp hệ thống.
4. Đọc lại stock và movement history của lệnh: A phải giảm từ `250` còn `170 EA` nếu không có giao dịch khác; quantity issued cho A tăng lên `80 EA`.

Nếu lỗi shortage, storage location, batch hoặc kỳ hạch toán, dừng và xử lý nguyên nhân; **không đổi sang kho khác, cho phép âm hoặc đặt ngày khác chỉ để ép chứng từ chạy**.

### Bước 3 — Xác nhận sản lượng đợt 1 để backflush B

Trong giao diện confirmation của operation/order phù hợp (ví dụ `CO11N`, `CO15` hoặc Fiori app), nhập **good yield `40 EA`**, operation, ngày và các thông số bắt buộc khác. Kiểm tra phần goods movements được đề xuất nếu hệ thống cho phép xem trước. Theo giả định:

- B tự tính `40 × 0,5 = 20 KG`.
- Khi post thành công, hệ thống sinh GI `261` của B cho `PRD-260401`.
- Tồn B từ `70` còn `50 KG`; actual issued quantity B lũy kế là `20 KG`.

Sau khi lưu confirmation, kiểm tra **hai dấu vết riêng**: confirmation record thể hiện `40 EA` và material document thể hiện `20 KG B` đã thực post. Nếu chỉ confirmation được lưu còn movement chưa post, không đánh dấu bước này là hoàn tất về kho/chi phí.

### Bước 4 — Thực hiện đợt 2

Post thủ công `261` cho A **`120 EA`** trước khi xác nhận đợt 2. Sau đó xác nhận **`60 EA` good yield** để backflush thêm **`30 KG B`**, với điều kiện dữ liệu và stock đều hợp lệ. Đọc lại material documents, lượng đã xuất và tồn kho:

| Đối tượng | Kỳ vọng sau đợt 2 | Cần chứng minh bằng dữ liệu |
|---|---|---|
| Xác nhận sản lượng | `40 + 60 = 100 EA` | Confirmation records, operation/order, ngày và mã người thao tác |
| GI thủ công A | `80 + 120 = 200 EA` | Hai movement `261` của A, đúng order/batch/location |
| GI backflush B | `20 + 30 = 50 KG` | Các movement `261` của B thực sự đã post |
| Tồn A | `50 EA` | Stock balance tại `P100/RM01`, đúng stock type |
| Tồn B | `20 KG` | Stock balance tại `P100/RM01`, đúng stock type |
| Giá trị hai component | `10.000.000 VND` theo giá giả định | Material valuation và chi phí thực tế theo order |

### Bước 5 — Kết nối với nhập kho thành phẩm và chốt lệnh

Nếu quy trình yêu cầu nhập kho thành phẩm, đối chiếu số lượng finished goods đã nhận kho qua **goods receipt**, thông thường movement `101` theo production order, với chứng từ GI của nguyên liệu `261`. Một lệnh có thể cho phép ghi nhận GR đồng thời với confirmation hoặc ở bước riêng tùy cấu hình; **sản lượng good yield đã xác nhận không tự chứng minh GR đã post**. Xem cả posting date, document date, quantity và storage location của thành phẩm.

Khi đóng kỳ, nhóm kiểm soát chi phí cần so sánh planned vs actual material consumption và các chi phí khác, đánh giá WIP, variance, settlement và period-end processing nếu thuộc quy trình doanh nghiệp. Trạng thái hoàn tất của lệnh (ví dụ confirmed/technically completed) không thay thế việc kiểm **tất cả goods movement lỗi chưa xử lý** hoặc material document đang treo.

## 5. Ảnh hưởng đến kho, tài chính và kiểm soát chi phí

### 5.1. Phân biệt ba loại số liệu

| Số liệu | Ý nghĩa | Nguồn kiểm chứng chính |
|---|---|---|
| **Planned requirement** | BOM/routing và số lượng lệnh dự kiến cần tiêu hao bao nhiêu | Order component / reservation / định mức hiệu lực |
| **Actual goods issue** | Lượng `261` đã post thành công trừ phần hoàn nhập/hủy hợp lệ | Material documents / goods movement history |
| **Physical usage** | Vật tư thực tế đã dùng tại xưởng | Nhật ký cấp phát, cân đong, quét batch, MES và kiểm kê công đoạn |

Ba số liệu này phải được đối chiếu, không mặc nhiên bằng nhau. Ví dụ, công nhân có thể đã dùng `50 KG B`, nhưng backflush đợt 2 lỗi nên SAP mới ghi `20 KG B`. Ngược lại, nếu post thêm `5 KG B` thủ công mà không dùng, SAP thể hiện đã tiêu hao `55 KG` dù thực tế chỉ dùng `50 KG`.

### 5.2. Phác họa bút toán khi dùng hàng tồn kho có định giá

Trong phương án phổ biến, **GI `261`** của vật tư có định giá làm giảm giá trị tồn kho và ghi nhận chi phí tiêu hao lên production order/cost object, với tài khoản do định giá và account determination xác định. Ví dụ khái niệm theo giá tham khảo:

| Sự kiện | Giảm giá trị tồn kho nguyên liệu | Ghi nhận phía tiêu hao/production order |
|---|---:|---:|
| GI A `80 EA` | `2.400.000 VND` | `2.400.000 VND` |
| Backflush B `20 KG` | `1.600.000 VND` | `1.600.000 VND` |
| GI A `120 EA` | `3.600.000 VND` | `3.600.000 VND` |
| Backflush B `30 KG` | `2.400.000 VND` | `2.400.000 VND` |
| **Tổng** | **10.000.000 VND** | **10.000.000 VND** |

Diễn giải bút toán thường gặp: **Nợ tài khoản tiêu hao/đối tượng chi phí sản xuất, Có tài khoản tồn kho nguyên vật liệu** đối với `261`; nghiệp vụ đảo/hoàn nhập cần chứng từ phù hợp và có tác động đối ứng. Tên tài khoản, nhóm G/L, cost element, dữ liệu CO và cách lên báo cáo có thể thay đổi theo hệ thống, nên không tự gán một mã tài khoản FI phổ quát.

**GI không phải chi phí giá vốn bán hàng (COGS) cuối cùng.** Chi phí được tập hợp trên production order và có thể qua WIP, variance và settlement theo quy trình. Giá trị `101` của thành phẩm, nếu có, phụ thuộc giá thành và cấu hình định giá riêng; không lấy tổng GI trong case làm bút toán `101` một cách máy móc.

### 5.3. Đối chiếu chéo một sai lệch

Khi thấy báo cáo `Actual material cost` thấp hơn kế hoạch, đi theo mạch kiểm chứng:

```text
BOM / order requirement
    -> Component assignment, backflush indicator
    -> Confirmed operation quantity
    -> Material documents 261/262, trạng thái post
    -> Tồn kho theo plant/storage location/batch
    -> Giá trị chứng từ FI/CO và actual cost production order
    -> So sánh với tiêu hao vật lý, phiếu cấp phát và kiểm kê
```

Nếu thiếu movement, điều tra tại chỗ phát sinh và log xử lý trước khi kết luận người sản xuất tiết kiệm vật tư. Nếu có movement nhưng chi phí khác, kiểm tra valuation, posting period, currency, giá và các cost posting khác; đừng quy mọi chênh lệch tiền về số lượng.

## 6. Các sai lệch hay gặp và cách kiểm chứng nguyên nhân gốc

### 6.1. Confirmation thành công nhưng backflush không post

**Triệu chứng:** operator xác nhận `60 EA` ở đợt 2. Lệnh hiển thị đủ `100 EA` confirmed, nhưng material movement của B chỉ có `20 KG` từ đợt 1. Tồn B vẫn là `50 KG` thay vì `20 KG` và chi phí B mới là `1.600.000 VND` thay vì `4.000.000 VND` theo giá case.

**Giả định lỗi độc lập:** tại đợt 2, hệ thống không xác định được batch hợp lệ để xuất `30 KG B`, dù tổng stock ở storage location đủ. Tùy thiết kế, confirmation có thể đã được lưu còn goods movement được ghi vào danh sách xử lý lỗi, hoặc cả transaction bị chặn; phải đọc trạng thái thực, không đoán.

Quy trình:

1. Xác nhận confirmation record: good yield, operation, thời điểm, mã confirmation, trạng thái lưu thành công.
2. Kiểm movement history `261` của order/component và danh sách **goods movements with errors**; trong hệ thống hỗ trợ có thể xử lý bằng `COGI` hoặc ứng dụng tương đương. Kiểm mã lỗi, dòng component, batch, storage location, số lượng và tình trạng post.
3. Sửa **nguyên nhân hợp lệ**: batch determination, stock type, tồn kho khả dụng, master data, mapping, status của chứng từ hoặc quyền, theo owner nghiệp vụ.
4. Reprocess **đúng dòng lỗi đang chờ** và kiểm material document mới; không post thêm thủ công `30 KG` nếu chưa xác nhận rằng dòng lỗi cũ đã được loại bỏ/không còn có thể tự chạy, vì sẽ tạo nguy cơ xuất trùng.
5. Đối chiếu sau xử lý: B đã xuất `50 KG`, B còn `20 KG`, giá trị B tiêu hao `4.000.000 VND`; không còn dòng goods movement lỗi của đợt đó.

Nếu đơn vị hàng hóa chưa thật sự được cấp phát/tiêu hao tại xưởng, xử lý lỗi phải gắn với xác minh vật lý và thời điểm, tránh ghi một giao dịch trên giấy không khớp thực tế.

### 6.2. Xuất trùng vì dùng cả manual GI lẫn backflush

**Triệu chứng:** sau khi hai confirmation backflush B đã tạo `50 KG` GI đúng, nhân viên kho còn post thủ công `261` **`5 KG B`** cho cùng lệnh do hiểu nhầm còn thiếu. Giả định stock ban đầu B=`70 KG`, nghiệp vụ `5 KG` này có thể được post và vật tư thực tế đã dùng vẫn chỉ `50 KG`.

```text
Lượng B thực dùng:                50 KG
Lượng B ghi 261 bằng backflush:   50 KG
Lượng B GI thủ công không có căn cứ: +5 KG
Lượng B trên SAP trước sửa:       55 KG
Tồn B trên SAP trước sửa:         70 - 55 = 15 KG
Giá trị tiêu hao B trước sửa:     55 × 80.000 = 4.400.000 VND
Giá trị lệch do 5 KG:             5 × 80.000 = 400.000 VND
```

Đối chiếu batch, phiếu cấp phát và mức tiêu hao thực tế để phân biệt **xuất trùng** với **tiêu hao bổ sung có thật** (do hỏng vật tư, thay linh kiện, thất thoát). Nếu xác minh `5 KG` không tiêu hao, thực hiện **hủy/chứng từ hoàn nhập có tham chiếu hợp lệ**, trong các quy trình thường liên quan movement `262` để đảo `261`, theo quyền kiểm soát nghiệp vụ. Kiểm reference đến original material document, số lượng, kỳ hạch toán và tác động FI/CO. Sau xử lý đúng, số B tiêu hao phải trở lại `50 KG`, tồn B=`20 KG`, giá trị B=`4.000.000 VND` theo giả định.

Không tự post `262` chỉ vì actual lớn hơn planned: trường hợp có scrap, rework hoặc cấp phát bổ sung thật có thể khiến mức tiêu hao `55 KG` là hợp lệ, cần phân tích định mức và nguyên nhân trước khi đảo.

### 6.3. Xuất thủ công thiếu hoặc xuất nhầm order

**Triệu chứng độc lập:** sau hai đợt sản xuất, A chỉ có `180 EA` GI thay vì `200 EA`; B vẫn `50 KG`. Khi đó A trên SAP còn `250 - 180 = 70 EA`, chi phí A đang ghi nhận `5.400.000 VND`, thấp hơn kế hoạch `600.000 VND` theo giá giả định.

Cần phân biệt:

- Vật tư A **thực dùng `200 EA`** nhưng thủ kho chỉ post `180 EA`: thiếu `20 EA` chứng từ, phải truy phiếu cấp phát và post bổ sung hợp lệ sau khi đối chiếu batch/location/kỳ.
- Vật tư A **thực dùng `180 EA`** do cải tiến hoặc thay đổi thiết kế hợp lệ: `20 EA` là chênh lệch tiêu hao thực so với định mức, không được tự post thêm để ép actual bằng planned.
- `20 EA` đã được post nhưng **nhầm production order**, plant hoặc material: cần truy material document sai, quyết định đảo/sửa theo chứng từ và post lại đúng đối tượng; không tự cộng thêm `20 EA` vào order này mà bỏ nguyên sai sót ở order kia.

Đặt `Actual GI = tổng movement 261 hợp lệ − tổng movement đảo/hoàn nhập liên quan`, không lấy trực tiếp tổng các dòng màn hình mà bỏ qua reversal. Đối chiếu unit, order, reservation, batch và posting date ở cấp material document.

### 6.4. Lỗi ngày hạch toán và kỳ kế toán

Confirmation có thể xảy ra trong ngày xưởng báo sản lượng, nhưng GI được post bằng ngày khác do người dùng chọn sai ngày, do giao dịch lỗi được xử lý lại hoặc do kỳ hạch toán đã đóng. Điều đó có thể làm **actual cost theo tháng** hoặc báo cáo tồn cuối ngày khác với diễn biến vật lý.

Luôn tách ba mốc: **ngày giờ thao tác**, **posting date trên material document** và **ngày/giờ sản xuất hoặc confirmation thực tế**. Nếu có sự khác biệt, lưu bằng chứng và trao đổi với FI/MM/CO trước khi điều chỉnh. Không tùy ý backdate hoặc đổi fiscal period để khớp báo cáo; xử lý chứng từ sai theo quy tắc kỳ mở, kiểm soát và audit trail.

### 6.5. Scrap, rework và định mức thay đổi

Backflush thường dựa trên dữ liệu quantity confirmation và công thức/component configuration, nhưng **không tồn tại một công thức duy nhất đúng cho mọi tenant khi có scrap**. Với 100 đơn vị bắt đầu sản xuất, có thể có `90 EA` good yield và `10 EA` scrap. Mức B tiêu hao vật lý có thể tương ứng `100 × 0,5 = 50 KG`, nhưng hệ thống có thể tính theo yield, scrap, BOM scrap, operation scrap hoặc cách cấu hình khác.

Để phân tích, lấy actual good quantity, scrap quantity, component requirement, tỷ lệ hao hụt, confirmation data và lượng movement `261` thật. Nếu SAP backflush ra `45 KG` theo yield trong khi thực tế tiêu hao `50 KG`, phải kiểm thiết kế tính quantity/scrap và quyết định nghiệp vụ để ghi thêm `5 KG` hợp lệ, thay vì tự gán lỗi cho operator. Với rework, tránh đếm hai lần cùng vật tư khi đơn hàng sửa chữa riêng cũng được hạch toán tiêu hao.

### 6.6. Batch, warehouse và stock type không khớp

Một kho có thể cho thấy tổng tồn `50 KG B`, nhưng dòng backflush yêu cầu batch hoặc storage location không có stock đủ **unrestricted-use**. Lỗi “thiếu hàng” khi đó không đồng nghĩa tổng công ty hết vật tư. Kiểm theo **material × plant × storage location × batch × stock type**, số lượng khả dụng, kho EWM/WM liên quan, reservation và trạng thái hàng đang kiểm định/blocked.

Hành động sửa phải có bằng chứng về vị trí thực tế của vật tư; không chuyển batch hoặc stock type bằng chứng từ tùy tiện chỉ để vượt kiểm tra. Với hệ thống có EWM/MES, thời điểm xác nhận picking và posting GI có thể lệch, vì vậy kiểm cả luồng tích hợp.

## 7. Bảng chẩn đoán nhanh và điều kiện nghiệm thu

| Dấu hiệu | Kiểm đầu tiên | Nguyên nhân có thể | Bằng chứng đã khắc phục |
|---|---|---|---|
| Confirmed `100 EA`, B GI mới `20 KG` | Movement `261`, error log theo confirmation | Backflush đợt 2 chưa post | Material document B bổ sung hợp lệ `30 KG`; hết lỗi; B tồn `20 KG` |
| B GI `55 KG`, vật lý chỉ dùng `50 KG` | Nhật ký cấp phát, manual `261` và backflush `261` | Xuất trùng `5 KG` | Chứng từ reversal/return hợp lệ; B net GI `50 KG` |
| A GI `180 EA`, physical dùng `200 EA` | Phiếu cấp phát, reservation, order đúng | Quên post `20 EA` hoặc post nhầm order | Bút toán đúng đối tượng, A net GI `200 EA` |
| A thực dùng `180 EA`, kế hoạch `200 EA` | BOM hiện hành, đổi kỹ thuật, báo cáo thực tế | Tiết kiệm định mức/khác biệt quy trình | Giải trình variance, không tạo GI giả |
| GI đã post nhưng báo cáo CO tháng khác | Posting date, period, valuation | Sai kỳ hoặc báo cáo lấy kỳ khác | Chứng từ xử lý đúng kỳ/quy trình và số liệu được giải thích |
| Tổng tồn đủ, GI báo thiếu | Batch/storage location/stock type | Tồn không ở vị trí/trạng thái có thể xuất | Chứng minh vật tư hợp lệ và movement post được |
| Đã có `261`, stock đúng nhưng tiền lệch | Giá định giá, price difference, currency, FI/CO, period | Sai lệch định giá hoặc báo cáo | Đối chiếu quantity và value theo material document, order |

**Nghiệm thu một tình huống GI** phải dựa trên cả bốn mặt: (1) sản lượng đã confirmation đúng; (2) net `261/262` và tồn kho khớp với thực tế; (3) chi phí trên order/FI-CO được giải thích theo giá và thời gian hạch toán; (4) không còn goods movement lỗi hoặc chứng từ treo có thể sinh giao dịch trùng.

## 8. Bộ bằng chứng và quy trình giải quyết sự cố

Tại mỗi lần tìm sai lệch, nhóm PP/MM/CO nên thu thập một **bộ khóa đối chiếu nhất quán** thay vì chỉ ảnh chụp tổng số:

1. `Production order + order item + operation + confirmation ID` (nếu có), plant, material sản xuất và số good/scrap/rework.
2. Component material, BOM quantity/UoM, item/reservation, backflush indicator, planned requirement, issued quantity và nguồn cấp phát.
3. Material document number/year/item của từng `261`, `262`; ngày hạch toán, movement type, quantity, UoM, plant/storage location, batch và linked order.
4. Trạng thái backflush/goods movements with errors, thông điệp lỗi, người xử lý, số lần reprocess và kết quả.
5. Stock trước–sau đúng chiều vật tư/batch/storage location/stock type; phiếu cấp phát và số lượng vật lý xác nhận.
6. Giá/valuation và số actual cost theo order, fiscal period, dữ liệu FI/CO liên quan; nếu có `101`, kiểm tách riêng chứng từ thành phẩm.

Quy trình xử lý đề nghị:

```mermaid
flowchart TD
    A[Phát hiện lệch planned, physical và actual GI] --> B[Đóng băng snapshot và chốt khóa dữ liệu]
    B --> C{Confirmation có đúng sản lượng?}
    C -- Không --> D[Điều tra và sửa confirmation theo chứng từ gốc]
    C -- Có --> E{Net GI 261/262 có khớp vật lý?}
    E -- Không --> F[Kiểm missing, duplicate, wrong order, batch và error log]
    F --> G[Xử lý chứng từ/reprocess theo phê duyệt]
    D --> E
    G --> H[Đối chiếu lại stock, documents và order]
    E -- Có --> H
    H --> I{Giá trị FI/CO và kỳ đã giải thích?}
    I -- Không --> J[Kiểm valuation, account determination và period]
    J --> K[Đóng issue kèm audit trail]
    I -- Có --> K
```

Một lỗi GI có thể xuất phát từ dữ liệu chủ, cách vận hành, mapping tích hợp hoặc chứng từ tồn đọng. Khi sửa cần chọn đúng lớp nguyên nhân: sửa indicator/batch determination trong master data đã được duyệt; reprocess lỗi; đảo chứng từ sai và post lại đúng; hoặc điều chỉnh báo cáo/cách đối chiếu nếu không có lỗi nghiệp vụ. **Không dùng một movement bù trừ thiếu kiểm soát để xóa chênh lệch trên màn hình.**

## 9. Bài tập thực hành độc lập

Sử dụng bảng ở mục 3. Có thể thao tác trên sandbox SAP hoặc mô phỏng số liệu; khi không có quyền SAP, thay các chứng từ bằng bảng ghi lại `order, material, movement, quantity, posting date, status`. Mỗi tình huống bên dưới **bắt đầu từ dữ liệu gốc riêng**, không cộng dồn lỗi của tình huống trước vào tình huống sau.

### Phần A — Luồng chuẩn

1. Tính lượng planned A/B cho `100 EA FG`, lượng xuất ở từng đợt `40 EA` và `60 EA`, tồn A/B sau mỗi đợt và giá trị vật tư theo giá giả định.
2. Lập bảng movement dự kiến ghi `261`, component, số lượng, phương thức kích hoạt, order và thời điểm. Nêu rõ chứng cứ cần lưu sau khi confirmation.
3. Giải thích vì sao việc thấy confirmed `100 EA FG` mà chưa có material document B `30 KG` của đợt 2 **chưa** đủ điều kiện kết luận tiêu hao B đã hoàn tất.

### Phần B — Lỗi backflush (ca riêng)

Sau đợt 1, A đã xuất `80 EA`, B đã backflush `20 KG`. Đợt 2 A tiếp tục xuất `120 EA`; operator xác nhận thêm `60 EA`, nhưng `30 KG B` auto GI bị lỗi do batch không hợp lệ, chưa post, dù có đủ tổng tồn B. Hãy tính:

- Confirmation quantity, net GI A/B, tồn A/B trên SAP **trước khi xử lý lỗi**.
- Giá trị tiêu hao ghi trên order theo giá giả định, khoản thiếu so với dự kiến và chứng từ cần kiểm.
- Trình tự sửa lỗi, xử lý hàng đợi tự động và nghiệm thu sau khi material document `30 KG` được post thành công.

### Phần C — Xuất trùng (ca riêng)

Luồng chuẩn đã hoàn tất B backflush `50 KG`, nhưng xuất thủ công nhầm thêm `5 KG B` cho cùng order; vật lý xác nhận chỉ dùng `50 KG`. Tính net GI và stock B trước/sau khi đảo nghiệp vụ nhầm; tính phần giá trị chi phí bị ghi thừa và giải thích chứng từ nào cần tham chiếu.

### Phần D — Xuất thủ công thiếu (ca riêng)

Luồng chuẩn của B hoàn tất; A chỉ có `180 EA` GI sau hai đợt. Trình bày hai hướng xử lý đối nghịch khi **physical consumption là `200 EA`** và khi **physical consumption chỉ `180 EA`**; tính sự khác biệt chi phí A theo giá giả định. Tại sao không thể quyết định post bổ sung `20 EA` chỉ dựa vào planned BOM?

### Phần E — Tình huống cấu hình

Giả sử một sản phẩm khác xác nhận good yield `90 EA`, scrap `10 EA`; định mức B `0,5 KG` mỗi đơn vị bắt đầu sản xuất. Liệt kê dữ liệu cần biết để xác định lượng **backflush trên SAP** và lượng **physical consumption**. Không tự kết luận hệ thống luôn tính `45 KG` hay `50 KG` nếu chưa biết scrap treatment, component assignment và phương pháp confirmation.

**Bài nộp tối thiểu:** bảng planned–actual–physical của A/B; bốn snapshot (đầu kỳ, sau đợt 1, sau đợt 2 và sau xử lý sự cố nếu có); danh sách chứng từ `261/262`, confirmation và error log; giải thích ảnh hưởng tồn kho và FI/CO; hành động khắc phục kèm người phê duyệt.

## 10. Đáp án tự đối chiếu

<details>
<summary>Mở đáp án sau khi hoàn thành bài tập</summary>

### A. Luồng chuẩn

| Chỉ tiêu | Đợt 1 | Đợt 2 | Tổng |
|---|---:|---:|---:|
| Good yield FG | 40 EA | 60 EA | **100 EA** |
| GI A thủ công | 80 EA | 120 EA | **200 EA** |
| GI B backflush | 20 KG | 30 KG | **50 KG** |
| Giá trị A | 2.400.000 VND | 3.600.000 VND | **6.000.000 VND** |
| Giá trị B | 1.600.000 VND | 2.400.000 VND | **4.000.000 VND** |

Stock cuối: A=`250−200=50 EA`, B=`70−50=20 KG`. Tổng material consumption value=`10.000.000 VND`. Người học cần chỉ ra **hai GI thủ công A, hai GI tự động B** cùng chứng từ hợp lệ, không chỉ ghi “lệnh đã confirmed”.

### B. Lỗi backflush đợt 2

- Sản lượng xác nhận lũy kế `100 EA`; GI A=`200 EA`, A tồn=`50 EA`.
- GI B mới=`20 KG`, B tồn trên SAP=`50 KG` vì `30 KG` đang lỗi; giá trị B mới=`1.600.000 VND`.
- Giá trị vật tư ghi nhận hiện có: A=`6.000.000` + B=`1.600.000` = **`7.600.000 VND`**, thiếu **`2.400.000 VND`** so với case chuẩn.
- Sau khi xử lý đúng error queue và post `30 KG B`: B GI=`50 KG`, B tồn=`20 KG`, tổng giá trị A+B=`10.000.000 VND`. Cần giữ log lỗi và số material document được sinh khi reprocess.

### C. Xuất trùng `5 KG B`

- Trước khi sửa: B net GI=`50+5=55 KG`, tồn=`70−55=15 KG`, cost B=`4.400.000 VND`.
- Phần ghi thừa giả định=`5 × 80.000 = 400.000 VND`.
- Sau chứng từ đảo/hoàn nhập hợp lệ `5 KG` (thường theo `262` hoặc chức năng cancel có tham chiếu): B net GI=`50 KG`, tồn=`20 KG`, cost B=`4.000.000 VND`. Kiểm cả original/cancellation document và FI/CO.

### D. Thiếu `20 EA A`

- Theo SAP trước xử lý: GI A=`180 EA`, A tồn=`70 EA`, cost A=`180 × 30.000 = 5.400.000 VND`, lệch `600.000 VND` so với planned A=`6.000.000 VND`.
- Nếu physical dùng `200 EA`, cần điều tra chứng từ bị bỏ sót hoặc post nhầm; nếu xác minh thiếu GI, post hợp lệ thêm `20 EA` rồi kiểm A tồn=`50 EA`, cost A=`6.000.000 VND`.
- Nếu physical dùng `180 EA`, giữ lượng thực nếu chứng minh đúng; phân tích variance/BOM/process, **không tạo GI giả `20 EA`**.

### E. Scrap và cấu hình

- Giá trị tiêu hao **lý thuyết vật lý** cho `100 EA` bắt đầu sản xuất theo định mức `0,5 KG` là `50 KG` nếu tất cả đã thực dùng định mức và không có thu hồi. Đây là giả định nghiệp vụ, không phải kết quả backflush mặc định.
- Muốn kết luận SAP sẽ post bao nhiêu, phải kiểm yield, scrap, BOM/component scrap, operation, phương thức confirmation/backflush, fixed quantity, rounding/UoM, cùng material document thật. Không đủ dữ kiện thì ghi **“chưa xác định lượng auto GI”**.

</details>

## 11. Checklist trước khi đóng sai lệch tiêu hao

- [ ] Đúng production order, operation, component, plant, storage location, batch và đơn vị tính.
- [ ] BOM định mức, trạng thái backflush và phương thức xuất của từng component được kiểm chứng.
- [ ] Đối chiếu xác nhận good yield, scrap, rework và tránh confirmation trùng.
- [ ] Tổng **net GI 261/262** được tính từ chứng từ đã post, không tính goods movements còn lỗi.
- [ ] Lượng physical usage có chứng cứ cấp phát/MES/kiểm kê để giải thích planned–actual variance.
- [ ] Tồn kho được kiểm theo stock type và batch/location, không chỉ theo tổng plant.
- [ ] Có danh sách material documents và reference của chứng từ hủy/hoàn nhập; không còn dòng lỗi có thể tự post trùng.
- [ ] Giá trị GI và chi phí order được đối chiếu theo valuation, posting date, fiscal period và account determination.
- [ ] Nếu có GR thành phẩm, đã kiểm riêng chứng từ `101`, không suy ra từ confirmation.
- [ ] Mọi sửa master data, đảo chứng từ, xử lý backflush và điều chỉnh kỳ có phê duyệt, lưu được dấu vết.

**Nguyên tắc thực hành:** hãy tách rõ *vật tư theo định mức*, *vật tư đã dùng thực tế* và *vật tư đã ghi chứng từ xuất kho*. Backflush giúp tự động hóa nghiệp vụ `261` theo confirmation, nhưng không miễn kiểm tra log và chứng từ. Chỉ khi ba lớp số liệu được đối chiếu cùng FI/CO và tồn kho, người thực hiện mới có cơ sở xác nhận sai lệch tiêu hao đã được giải quyết.
