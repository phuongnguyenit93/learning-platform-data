# Thực hành điều chỉnh kế hoạch khi nhà cung cấp giao chậm và truy sai lệch đến master data, phiên bản hoặc thời điểm chuyển

## 1. Mục tiêu và phạm vi thực hành

Trong SAP Integrated Business Planning (SAP IBP), kế hoạch cung cầu có thể sai lệch so với thực tế ngay cả khi phép tính tồn kho hoàn toàn đúng. Một xác nhận giao hàng mới từ nhà cung cấp có thể chưa được chuyển vào IBP; người lập kế hoạch có thể đang xem nhầm phiên bản; hoặc dữ liệu chủ như thời gian cung ứng, lịch làm việc và nguồn cung không phản ánh điều kiện thực tế. Bài thực hành này đặt người học vào vai **supply planner** phối hợp với **purchasing**, **inventory control** và bộ phận tích hợp SAP.

Sau bài học, người học có thể:

1. Đọc và đối chiếu nhu cầu, tồn kho đầu kỳ, lịch nhận hàng và mức tồn kho an toàn để lượng hóa ảnh hưởng của một lô hàng giao chậm.
2. Tạo một phương án cung ứng có thể kiểm tra bằng số, giữ nguyên dấu vết của xác nhận mua hàng từ hệ thống nguồn.
3. Phân biệt sự khác nhau giữa **sai dữ liệu chủ**, **xem/sửa sai phiên bản kế hoạch** và **dữ liệu chuyển sang IBP chưa đến thời điểm hoặc chưa thành công**.
4. Truy vết từ dữ liệu kế hoạch đến đơn mua hàng, xác nhận giao hàng, nhập kho và — khi phát sinh giao dịch thực tế — ghi nhận tồn kho/kế toán liên quan.
5. Lập bằng chứng trước–sau và điều kiện phê duyệt để chuyển phương án kế hoạch thành hành động nghiệp vụ.

Phạm vi chính là **lập kế hoạch cung cầu dựa trên các kỳ thời gian (time-series)** trong SAP IBP. Tên planning area, key figure, planning level, master data type, ứng dụng và cơ chế tích hợp cụ thể phụ thuộc thiết kế của từng doanh nghiệp. Các nhãn viết bằng chữ in hoa trong bài là **tên minh họa để ánh xạ sang hệ thống thực tế**, không phải lời khẳng định rằng mọi tenant SAP IBP đều có sẵn các key figure đó. Với môi trường **order-based planning**, cần truy theo đơn hàng và ngày xác nhận ở cấp chứng từ; không thay trực tiếp thao tác cho time-series bằng một thao tác sửa bucket.

## 2. Tình huống và dữ liệu đầu vào

Công ty sản xuất giả định có một nguyên vật liệu dùng tại nhà máy `PLT01`. Cuối ngày 30/10/2026, nhóm lập kế hoạch chốt bộ dữ liệu đầu kỳ cho bốn tuần tiếp theo. Sau đó, nhà cung cấp xác nhận lùi lịch giao một đơn mua hàng. Nhiệm vụ là giữ được nhu cầu đã duyệt và tồn kho an toàn, đồng thời tìm được nguyên nhân nếu các màn hình kế hoạch hiển thị khác nhau.

| Thuộc tính | Dữ liệu thực hành |
|---|---|
| Material / Product | `RM-ALU-01` — nguyên liệu đầu vào |
| Plant / Location | `PLT01` |
| Nhà cung cấp chính | `VEND-A` |
| Đơn mua hàng cần theo dõi | `4500001234`, dòng `10` (mã mô phỏng) |
| Đơn vị kế hoạch | `EA`; toàn bộ số lượng trong bài tính bằng `EA` |
| Tồn kho khả dụng đầu W1 | `160 EA` |
| Tồn kho an toàn tối thiểu cuối mỗi tuần | `40 EA` |
| Lịch kế hoạch | Tuần từ **thứ Hai đến hết Chủ nhật**, múi giờ nghiệp vụ `Asia/Ho_Chi_Minh` |
| Phạm vi thời gian | W1: 02–08/11/2026; W2: 09–15/11/2026; W3: 16–22/11/2026; W4: 23–29/11/2026 |
| Đơn mua hàng bị ảnh hưởng | `150 EA`, ban đầu xác nhận nhận ở W2, sau đó chuyển sang W3 |

Các receipt khác đã được nhóm purchasing xác nhận hoặc chốt làm giả định bài tập; **không có tồn kho chuyển từ nhà máy khác, không có hao hụt, không có đơn mua/nhập kho ngoài bảng và không có thay đổi nhu cầu trong bốn tuần**. Giả định chưa có giao dịch xuất/nhập kho mới kể từ snapshot tồn kho đầu kỳ. Vì vậy, có thể dùng phép tính đơn giản để cô lập ảnh hưởng của lô giao chậm. Trên hệ thống thật, cần bổ sung các ràng buộc theo ngày, năng lực, lot size, hàng đang vận chuyển và xác nhận thực tế.

| Chỉ tiêu (`EA`) | W1 | W2 | W3 | W4 |
|---|---:|---:|---:|---:|
| Nhu cầu đã duyệt (`DEMAND`) | 100 | 130 | 120 | 90 |
| Lịch nhận trước khi giao chậm (`RECEIPT_BASE`) | 80 | 150 | 80 | 100 |
| Phần thuộc PO `4500001234/10` trong lịch cũ | 0 | 150 | 0 | 0 |
| Lịch nhận sau khi nhà cung cấp dời hẹn (`RECEIPT_DELAYED`) | 80 | 0 | 230 | 100 |
| Phần thuộc PO `4500001234/10` sau khi dời hẹn | 0 | 0 | 150 | 0 |

Lịch mới ở W3 gồm `80 EA` vốn đã dự kiến nhận trong W3 và `150 EA` chuyển từ W2. **Không cộng thêm `150 EA` hai lần.** Các tuần trong bảng là *kỳ nhận hàng khả dụng*, không đồng nghĩa ngày tạo PO, ngày xuất kho phía nhà cung cấp hoặc ngày hàng bắt đầu vận chuyển.

**Dòng thời gian thông tin** dùng cho nhánh truy vết:

| Mốc theo giờ Việt Nam | Sự kiện / bằng chứng cần tìm |
|---|---|
| 30/10/2026, 16:00 | Snapshot kế hoạch cơ sở: PO còn hẹn W2 |
| 02/11/2026, 07:45 | Lần chuyển dữ liệu đến IBP gần nhất được đánh dấu thành công theo ví dụ; xảy ra trước xác nhận mới |
| 02/11/2026, 08:30 | Purchasing cập nhật/ghi nhận xác nhận nhà cung cấp: `150 EA` dời sang W3 trong hệ thống nguồn |
| 02/11/2026, 09:00 | Planner mở planning view và phát hiện khả năng dữ liệu đã cũ |
| 02/11/2026, 09:15 | Mốc giả định chạy tích hợp thành công tiếp theo để đối chiếu |
| 02/11/2026, 09:30 | Kiểm tra lại dữ liệu sau tích hợp và chạy lại phép tính kế hoạch |

Các thời điểm này là **dữ kiện mô phỏng**. Khi vận hành thật, phải lấy timestamp của lần xuất dữ liệu, nhận, xử lý, kích hoạt hoặc nạp vào planning area từ log tương ứng; không kết luận chỉ dựa vào giờ người dùng nhìn màn hình.

## 3. Công thức kiểm chứng độc lập với màn hình SAP IBP

Đặt `PAB` (*projected available balance*) là tồn kho khả dụng dự kiến cuối kỳ. Với tình huống đã đơn giản hóa:

```text
PAB[W0] = 160 EA
PAB[Wt] = PAB[Wt-1] + RECEIPT[Wt] - DEMAND[Wt]
GAP[Wt] = max(0, SAFETY_STOCK - PAB[Wt])
SAFETY_STOCK = 40 EA
```

`GAP` đo mức thiếu so với **tồn kho an toàn**, không mặc nhiên là lượng đơn hàng khách hàng bị thiếu. Nếu `PAB` vẫn không âm thì bài toán ở đây là *vi phạm mức dự trữ mục tiêu*; nếu `PAB < 0` thì còn có thiếu hụt để đáp ứng nhu cầu theo giả định không được giao hàng trễ. Cần phân biệt hai loại cảnh báo trước khi quyết định hành động.

**Trước khi nhà cung cấp dời lịch:**

| Chỉ tiêu (`EA`) | W1 | W2 | W3 | W4 |
|---|---:|---:|---:|---:|
| Tồn đầu tuần | 160 | 140 | 160 | 120 |
| Nhận hàng | 80 | 150 | 80 | 100 |
| Nhu cầu | 100 | 130 | 120 | 90 |
| `PAB` cuối tuần | **140** | **160** | **120** | **130** |
| `GAP` so với 40 | 0 | 0 | 0 | 0 |

**Sau khi nhận thông báo giao chậm, chưa có biện pháp xử lý:**

| Chỉ tiêu (`EA`) | W1 | W2 | W3 | W4 |
|---|---:|---:|---:|---:|
| Tồn đầu tuần | 160 | 140 | 10 | 120 |
| Nhận hàng | 80 | 0 | 230 | 100 |
| Nhu cầu | 100 | 130 | 120 | 90 |
| `PAB` cuối tuần | **140** | **10** | **120** | **130** |
| `GAP` so với 40 | 0 | **30** | 0 | 0 |

Ở W2, lượng hàng còn lại `10 EA` thấp hơn tồn kho an toàn `40 EA` đúng `30 EA`. Đây là vấn đề cần xử lý; **không thể lấy mức tồn W4 bằng `130 EA` để kết luận kế hoạch bốn tuần không có rủi ro**. Kế hoạch chỉ phục hồi dự trữ từ W3, trong khi rủi ro phát sinh ngay W2.

> Lưu ý mô hình: Công thức cộng trừ không thay thế supply heuristic/optimizer của SAP IBP. Kết quả hệ thống có thể khác nếu có công suất, lịch vận hành, minimum lot size, pegging, nguồn cung thay thế, rounding, lead time, ràng buộc tồn kho hoặc khác biệt planning level. Khi đó, trước hết phải giải thích được **điều kiện nào làm thay đổi kết quả**.

## 4. Quy trình thực hành trên SAP IBP

### Bước 1 — Chốt đối tượng so sánh và phiên bản kế hoạch

Trong planning view được doanh nghiệp cấp quyền (ví dụ qua SAP IBP Excel add-in hoặc giao diện lập kế hoạch tương ứng), chọn chính xác `RM-ALU-01`, `PLT01`, `EA` và bốn tuần trên. Ghi nhận:

- Planning area / key figure / planning level đang sử dụng; đơn vị và bucket ngày–tuần.
- Phiên bản dùng làm **cơ sở** (`V-BASE`) và phiên bản **mô phỏng** (`V-SIM`). Đây là tên minh họa; dùng tên phiên bản thực tế trong tenant.
- Thời gian snapshot, dữ liệu đầu vào, người duyệt kế hoạch và trạng thái lần chuyển dữ liệu gần nhất.
- Các measure tương ứng với `DEMAND`, `CONFIRMED_RECEIPT`, `PLANNED_RECEIPT`, `PROJECTED_STOCK` và `SAFETY_STOCK`, nếu cấu hình có tách các loại đó.

Không sửa trực tiếp phiên bản đã chốt cho vận hành. Nếu hệ thống hỗ trợ scenario, có thể mô phỏng trong scenario riêng và lưu chứng cứ về cách scenario liên kết với version; **scenario, version và dữ liệu nguồn không tự động là cùng một bản ghi**.

### Bước 2 — Xác nhận sự kiện trong hệ thống nguồn

Purchasing cần kiểm tra PO `4500001234`, dòng `10`, số lượng mở còn thực sự chưa nhận, xác nhận của nhà cung cấp, ngày nhận dự kiến và tình trạng hàng đang vận chuyển. Phân biệt:

- **Requested delivery date**: ngày doanh nghiệp yêu cầu nhà cung cấp giao.
- **Confirmed delivery date**: ngày phía nhà cung cấp thực sự xác nhận, nếu nghiệp vụ có lưu.
- **Goods receipt posting date**: ngày nhập kho đã được ghi nhận; không được tạo ra chỉ vì planning view thay đổi.

Trong dữ liệu giả lập, xác nhận mới khiến receipt thuộc PO chuyển `150 EA` từ W2 sang W3; tổng lượng mở của PO vẫn `150 EA`. Nếu PO đã nhập một phần, bị hủy, đổi đơn vị hoặc xác nhận thành nhiều đợt, phải cập nhật bảng theo **số lượng còn mở thực sự**, không dùng lại dữ kiện mô phỏng.

### Bước 3 — Tính lại tác động và nhận diện điểm thiếu

Tại `V-BASE`, lưu kế hoạch chốt trước sự kiện. Tại phiên bản làm việc, nạp xác nhận giao hàng đã đổi và tính lại, sau đó đối chiếu bằng công thức ở mục 3. Kết quả mong đợi ngay sau thay đổi là `PAB_W2 = 10 EA`, `GAP_W2 = 30 EA`.

Nếu bảng số liệu không khớp, **chưa nên dùng thao tác thủ công để ép key figure về số mong muốn**. Trước hết chuyển sang quy trình phân tích nguyên nhân ở mục 6; một kế hoạch tính đúng trên dữ liệu đầu vào sai vẫn dẫn đến quyết định sai.

### Bước 4 — Tạo phương án ứng phó có thể kiểm tra

Nhóm purchasing trao đổi với `VEND-A` và giả định có **xác nhận tăng tốc thực hiện được**: giao trước `30 EA` trong W2 từ chính lô đang bị dời sang W3; `120 EA` còn lại của lô chuyển sang W3. Các receipt W1, W3 gốc và W4 giữ nguyên.

| Chỉ tiêu (`EA`) | W1 | W2 | W3 | W4 |
|---|---:|---:|---:|---:|
| Nhu cầu đã duyệt | 100 | 130 | 120 | 90 |
| Nhận hàng sau khi giao chậm | 80 | 0 | 230 | 100 |
| Điều chỉnh tăng tốc so với lịch chậm | 0 | +30 | −30 | 0 |
| Nhận hàng phương án (`RECEIPT_SIM`) | **80** | **30** | **200** | **100** |
| `PAB` cuối tuần | **140** | **40** | **120** | **130** |
| `GAP` so với tồn kho an toàn | 0 | **0** | 0 | 0 |

Phép kiểm bảo toàn tổng lượng nhận trong bốn tuần:

```text
Baseline: 80 + 150 + 80 + 100 = 410 EA
Giao chậm: 80 +   0 + 230 + 100 = 410 EA
Phương án: 80 +  30 + 200 + 100 = 410 EA

PAB_W2 sau ứng phó = 140 + 30 - 130 = 40 EA
PAB_W3 sau ứng phó = 40 + 200 - 120 = 120 EA
```

Trong môi trường thật, `30 EA` W2 chỉ được coi là **confirmed receipt** khi đã có xác nhận đáng tin cậy và cơ chế tích hợp cập nhật phù hợp. Trước đó, ghi nó là **đề xuất/giả định mô phỏng** và đánh dấu rủi ro; một số planning setup sẽ đưa nó vào `PLANNED_RECEIPT` thay vì `CONFIRMED_RECEIPT`. Nếu lead time, ngày vận chuyển, lịch nhận hàng hoặc năng lực không cho phép giao W2, phương án này **không khả thi** chỉ vì công thức PAB cho kết quả đẹp.

Các biện pháp thay thế cần đánh giá nếu không thể tăng tốc `30 EA`: chuyển nội bộ từ location còn tồn khả dụng; sử dụng nguồn cung thay thế được phê duyệt; điều chỉnh lịch sản xuất hoặc cam kết khách hàng sau khi thống nhất nghiệp vụ. Mỗi phương án phải xét thời gian chuyển, MOQ/lot size, năng lực, chi phí và hậu quả cho nơi cung cấp/khách hàng. Không tự thay `DEMAND` hoặc giảm `SAFETY_STOCK` để che cảnh báo.

### Bước 5 — Phê duyệt và chuyển sang thực thi

Xuất bảng so sánh trước–sau, nguồn của mốc `30 EA`, người xác nhận và ràng buộc thực thi. Chủ sở hữu kế hoạch phê duyệt `V-SIM` theo quy trình doanh nghiệp; purchasing thay đổi xác nhận, lịch nhận hoặc chứng từ nguồn theo quyền nghiệp vụ, rồi đối chiếu vòng tích hợp trở lại IBP.

Phân biệt rõ:

1. **Lưu phiên bản hoặc mô phỏng trong IBP** chỉ lưu quyết định trong lớp kế hoạch.
2. **Release/export kế hoạch** có thể tạo hoặc đề xuất chứng từ thực thi tùy cấu hình; không giả định cứ lưu version là đơn mua hàng sẽ tự đổi.
3. **Nhập kho thực tế** cần chứng từ goods receipt trong hệ thống nguồn; sau nhập kho mới kiểm tra biến động tồn kho và tác động kế toán theo thiết kế MM/FI/CO hiện hành.

## 5. Bản đồ đối chiếu dữ liệu để truy sai lệch

| Lớp kiểm tra | Khóa/giá trị cần đối chiếu | Bằng chứng phù hợp | Dấu hiệu có vấn đề |
|---|---|---|---|
| Nhu cầu | Product × Location × Week × Version | Demand key figure và kế hoạch đã duyệt | Nhu cầu khác `100/130/120/90` nhưng không có quyết định đổi |
| Tồn kho | Material × Plant × thời điểm snapshot | Tồn khả dụng nguồn và timestamp nạp | Số `160 EA` bị lẫn hàng blocked, stock in transit hoặc dữ liệu quá cũ |
| PO / xác nhận | PO `4500001234`, item `10`, schedule/confirmation line, `EA`, ngày | PO và supplier confirmation hệ thống nguồn | W2 vẫn `150` dù nguồn đã xác nhận dời; hoặc W3 cộng hai lần |
| Dữ liệu chủ | Product, Location, Product–Location, Source of Supply, Lead Time, Calendar, UoM | Giá trị master data hiệu lực tại kỳ cần lập kế hoạch | Lô đề xuất bị đẩy sai tuần, sai quy đổi, nguồn cung không hợp lệ |
| Phiên bản / scenario | Planning area, version, scenario, copy/snapshot time | Header/filter planning view, lịch sử thao tác và so sánh hai phiên bản | Người dùng sửa `V-SIM` nhưng báo cáo lấy `V-BASE` |
| Tích hợp / thời điểm chuyển | Source update time, extraction window, last success, activation/load time, timezone | Log outbound/inbound, monitoring lỗi và số bản ghi | Xác nhận 08:30 nhưng bản nhận của IBP vẫn là dữ liệu 07:45 |
| Kết quả lập kế hoạch | Receipts, projected stock, constraints, run/time | Run log, planning view cùng filter/bucket | Đã nạp dữ liệu mới nhưng chưa chạy lại phép tính hoặc nhìn cache cũ |

Với SAP IBP, một key figure có thể được hiển thị trên planning level tổng hợp. Chẳng hạn `Product × Week` gộp nhiều nhà máy có thể cho số đúng ở tổng nhưng sai tại `Product × Location × Week`. Luôn so sánh **cùng khóa, cùng đơn vị, cùng time bucket, cùng version và cùng snapshot** trước khi kết luận khác biệt.

## 6. Quy trình chẩn đoán ba nguyên nhân trọng tâm

Giả sử có báo cáo: “Lịch nhận hoặc tồn kho trên IBP không giống xác nhận của purchasing”. Đặt ba câu hỏi theo thứ tự để giảm thời gian khoanh vùng.

```mermaid
flowchart TD
    A[Chênh lệch receipt hoặc PAB] --> B{Cùng product, location, week, UoM và version?}
    B -- Không --> V[Chuẩn hóa bộ lọc và kiểm tra version/scenario]
    B -- Có --> C{Xác nhận nguồn đã đến IBP sau lần đồng bộ thành công?}
    C -- Không --> T[Kiểm tra lịch chuyển, lỗi tích hợp, timestamp và timezone]
    C -- Có --> D{Receipt nguồn đúng nhưng đề xuất kế hoạch vẫn sai?}
    D -- Có --> M[Kiểm tra nguồn cung, lead time, calendar, UoM và run]
    D -- Không --> E[Đối chiếu công thức, key figure và trạng thái dữ liệu]
    V --> R[Đọc lại và so sánh cùng snapshot]
    T --> R
    M --> R
    E --> R
```

### Nhánh A — Master data làm đề xuất cung ứng rơi sai kỳ

**Triệu chứng:** xác nhận PO chính đã được nạp đúng: receipt W2 bằng `0`, W3 bằng `230` trước ứng phó. Tuy nhiên, khi planner thử tạo **đề xuất bổ sung 30 EA từ một nguồn cung được phép** để có hàng ở W2, engine chỉ đề xuất đến W3 hoặc không lập được nguồn cung. Đây không nhất thiết là lỗi PO: dữ liệu của *nguồn cung đề xuất* có thể sai.

**Dữ kiện kiểm thử riêng cho nhánh này:** purchasing xác nhận bằng chứng rằng nguồn dự phòng `VEND-B` có thể cung ứng `30 EA` trong **7 ngày lịch** và đủ điều kiện nhận ở W2; master data tại thời điểm chạy lại ghi **14 ngày lịch** cho lane `VEND-B → PLT01`. Giả định mọi ràng buộc còn lại đều đáp ứng và ngày tạo đề xuất cho phép đạt W2 nếu dùng 7 ngày. Hai mốc 7/14 ngày là dữ kiện lỗi mô phỏng, **không áp sang nhánh B/C**.

Các bước phân tích:

1. Kiểm tra giá trị hiệu lực của `Product–Location`, nguồn cung hợp lệ, thời gian cung ứng/transportation lead time, lịch vận chuyển và nhận hàng, lot size, minimum order quantity, UoM, quota/source priority và nguồn cung đã được bật trong phiên bản chạy hay chưa.
2. Xác nhận **đơn vị của lead time** (ngày lịch, ngày làm việc hay số period), ngày bắt đầu tính và cách bucket hóa. Không coi `7` và `14` là tương đương nếu cấu hình lịch khác.
3. So sánh dữ liệu chủ ở nguồn quản trị với dữ liệu đã nạp sang IBP, nhất là effective date và lần chuyển master data gần nhất.
4. Chỉ sửa master data khi chủ sở hữu đã xác nhận `14` là sai và phê duyệt `7`; nếu `14` thực ra đúng, phải tìm phương án cung ứng khác. Sau sửa, chạy lại đúng planning engine và xem liệu `30 EA` có xuất hiện đúng hạn hay không.

**Kết luận hợp lệ:** master data ảnh hưởng đến **khả năng sinh đề xuất cung ứng**; không có căn cứ để tự sửa ngày confirmed receipt của PO chỉ bằng cách thay lead time. Nếu PO đã xác nhận ngày giao trễ, việc sửa lead time sẽ không tự biến lời hứa của nhà cung cấp thành cam kết sớm hơn.

### Nhánh B — Sai phiên bản hoặc scenario khi so sánh

**Triệu chứng:** người lập kế hoạch đã thử phương án `30 EA` đến W2 và `200 EA` đến W3 trong `V-SIM`, nhưng báo cáo vẫn cho số W2=`0`, W3=`230`. Có thể báo cáo đang lọc `V-BASE` sau khi nạp thông tin giao chậm, còn thay đổi nằm ở `V-SIM`.

**Kiểm thử:** mở hai views có cùng Product, Location, UoM, calendar, key figure và timestamp tương ứng. Ghi nhãn version rõ ràng:

| Phiên bản | W2 receipt | W3 receipt | PAB cuối W2 | Ý nghĩa |
|---|---:|---:|---:|---|
| `V-BASE` sau cập nhật giao chậm | 0 | 230 | 10 | Rủi ro nếu không ứng phó |
| `V-SIM` sau mô phỏng tăng tốc | 30 | 200 | 40 | Phương án cần được xác nhận khả thi |

Kiểm tra phiên bản đang active ở planning view, quyền ghi của scenario, thao tác copy version, thời gian snapshot, phạm vi copy key figure và bất kỳ filter “base/consensus” nào được báo cáo áp dụng. **Không copy ngược scenario sang base chỉ để hai màn hình bằng nhau**; cần phê duyệt theo quy trình. Một số key figure được cấu hình không phụ thuộc version nên phải kiểm tra metadata trước khi giải thích bằng version.

### Nhánh C — Thời điểm chuyển dữ liệu nguồn sang IBP

**Triệu chứng:** lúc 09:00 ngày 02/11/2026, hệ thống nguồn đã có xác nhận dời `150 EA` sang W3 từ 08:30, nhưng planning view IBP vẫn nhận W2=`150`, W3=`80`. Log cho thấy lần chuyển thành công gần nhất lúc 07:45. Bộ số này là **kế hoạch cũ**, chưa chắc là lỗi logic lập kế hoạch.

Quy trình truy vết từng điểm:

1. Xác nhận chính xác **thời gian lưu thay đổi** ở nguồn, key PO/item/schedule line, trạng thái chứng từ và hệ thống nguồn mà giao diện đang đọc.
2. Xem batch/real-time interface đang chịu trách nhiệm đưa xác nhận vào IBP, các mốc **extract → transfer → load/activation** và bản ghi lỗi/bị loại. Một trạng thái “job thành công” không thay cho bằng chứng dòng PO đã được xử lý.
3. Đối chiếu thời gian theo **cùng timezone**; nếu job có cutoff trước 08:30, bản ghi mới cần chờ lần chạy tiếp theo, trừ khi có đường đồng bộ khác.
4. Sau mốc tích hợp thành công 09:15 giả định, kiểm tra dữ liệu đầu vào trong planning area tại 09:30: PO W2=`0`, W3=`150` (riêng PO), và receipt tổng W2=`0`, W3=`230`.
5. Chạy lại tính toán nếu quy trình yêu cầu, tải lại planning view/correct version và đối chiếu `PAB` W2=`10`. Chỉ sau đó áp dụng mô phỏng nhận sớm `30 EA` để có `PAB` W2=`40`.

Nếu đến 09:30 kết quả vẫn cũ, không kết luận “đợi thêm là đủ”. Kiểm tra PO có nằm trong phạm vi tích hợp, bộ lọc theo organization/product/location, mapping từ schedule line sang kỳ nhận, lỗi UoM và việc dữ liệu đã nạp vào **đúng** planning area/version. Phân biệt **độ trễ nhận dữ liệu** với **khác biệt bucket ngày–tuần**: một lịch nhận lúc đầu tuần W3 dù chỉ lệch vài giờ so với cuối W2 vẫn được tổng hợp vào tuần khác.

### Bảng phân biệt nhanh

| Quan sát đầu tiên | Kiểm tra quyết định | Nguyên nhân khả dĩ | Thao tác đúng |
|---|---|---|---|
| Source dời PO nhưng IBP còn `150` ở W2 | Timestamp, interface và dòng PO đã load chưa | Chuyển dữ liệu chưa tới/chưa thành công | Sửa lỗi hoặc chạy đúng luồng chuyển; xác minh lại bản ghi |
| IBP đã nhận lịch giao chậm, report không thấy `30` W2 của phương án | Hai views có đúng version/scenario? | Sai phiên bản/bộ lọc | So sánh `V-BASE` với `V-SIM`, duyệt trước khi promote |
| Xác nhận PO trễ đã đúng, engine không tạo được nguồn bổ sung theo thời hạn khả thi | Source of supply, lead time, calendar, UoM, run log | Master data/ràng buộc lập kế hoạch | Xác minh với chủ sở hữu rồi hiệu chỉnh và tính lại |
| Mọi khóa và thời điểm đều khớp nhưng `PAB` vẫn lệch | Công thức, tồn khả dụng, demand, receipt, aggregation | Sai đầu vào khác hoặc logic model | Truy đến key figure và bản ghi thành phần |

## 7. Đối chiếu sang mua hàng, kho và tài chính

SAP IBP cung cấp cơ sở cho quyết định kế hoạch, nhưng để kết thúc vòng lặp nghiệp vụ cần kiểm tra bằng chứng từ các phân hệ:

| Chặng nghiệp vụ | Chứng cứ cần đối chiếu | Điểm cần tránh nhầm |
|---|---|---|
| Purchasing / MM | PO, item, schedule line, xác nhận NCC, thay đổi ngày/khối lượng | Ngày yêu cầu ≠ ngày NCC xác nhận; đề xuất kế hoạch ≠ PO đã thay đổi |
| Logistics / Inventory | Stock on hand, stock type, inbound delivery (nếu dùng), goods receipt, thời điểm posting | Stock in transit hoặc hàng blocked không mặc nhiên khả dụng để sản xuất |
| Production planning | Nhu cầu nguyên liệu, lịch cấp phát, planned/production orders, công suất | Việc đạt safety stock theo tuần không bảo đảm không thiếu vào một ngày trong tuần |
| FI / CO | Giá trị nhập kho, tài khoản hạch toán và chi phí vận chuyển khẩn cấp khi đã phát sinh chứng từ | Chỉnh số lượng/phiên bản trong IBP **không tự sinh bút toán FI** |

Ví dụ, nếu chi phí tăng tốc `30 EA` được nhà cung cấp báo giá, supply planner có thể đưa chi phí đó vào so sánh các phương án; chỉ bộ phận có thẩm quyền mới phê duyệt. Khi nhận hàng thực tế, đối chiếu lượng goods receipt, ngày posting, stock movement và chứng từ kế toán liên quan theo cấu hình. Nếu chưa có GR thì chưa có cơ sở nói tồn kho thực đã tăng `30 EA`.

## 8. Bài tập người học tự thực hiện

Thực hiện trên planning view mô phỏng hoặc bảng tính sử dụng dữ kiện ở mục 2. Nếu có quyền SAP IBP sandbox, ghi lại tên các key figure thực tế tương ứng. **Ba ca lỗi dưới đây là những ca kiểm tra độc lập; mỗi ca bắt đầu từ dữ liệu chuẩn mô tả riêng, không cộng dồn lỗi của ca này sang ca kia.**

**Phần A — Lượng hóa rủi ro và đề xuất phương án**

1. Tính `PAB` và `GAP` cho bốn tuần trước/sau khi dời PO. Nêu tuần vi phạm tồn kho an toàn và số EA cần bù sớm nhất.
2. Lập một `V-SIM` đưa `30 EA` từ W3 về W2; tính lại `PAB`, kiểm tra tổng receipts không đổi và ghi điều kiện về xác nhận NCC để chuyển từ mô phỏng sang thực hiện.
3. Phân tích một phương án khác khi NCC không thể nhận sớm `30 EA` (ví dụ chuyển nhà máy, nguồn cung thứ hai hoặc thống nhất dời lịch sản xuất). Liệt kê ít nhất ba điều kiện cần xác nhận trước khi phê duyệt.

**Phần B — Truy nguyên nhân**

1. *Ca chuyển dữ liệu:* source cập nhật PO lúc 08:30; lần chuyển thành công gần nhất 07:45; IBP lúc 09:00 còn W2=`150`, W3=`80`. Nêu bằng chứng cần lấy, nguyên nhân khả dĩ và dữ liệu đúng cần kiểm lại sau lần tích hợp tiếp theo.
2. *Ca phiên bản:* sau khi dữ liệu dời PO đã tới IBP, planner khẳng định đã mô phỏng W2=`30`, W3=`200`, nhưng báo cáo vẫn W2=`0`, W3=`230`. Tìm điểm khác nhau giữa `V-BASE` và `V-SIM` và chọn cách báo cáo rõ ràng cho người phê duyệt.
3. *Ca dữ liệu chủ:* PO trễ đã cập nhật đúng, nhưng một nguồn bổ sung đủ điều kiện giao `30 EA` trong 7 ngày lại bị lập kế hoạch 14 ngày. Chỉ ra khóa master data, điều kiện hiệu lực, lịch và log cần kiểm tra; giải thích vì sao không được tự sửa xác nhận PO nguồn.

**Phần C — Bằng chứng bàn giao**

Nộp một bản ghi thay đổi ngắn gồm: material–plant–week–UoM; snapshot và version; PO/item và bằng chứng nhà cung cấp; bảng số đầu vào/đầu ra; `GAP` trước–sau; xác nhận khả thi; thay đổi nào cần phê duyệt; log tích hợp; cùng người chịu trách nhiệm kiểm chứng khi có goods receipt. Không ghi “đã giải quyết” nếu mới chỉ lưu bản mô phỏng mà chưa chốt phương án thực thi.

## 9. Đáp án và tiêu chí tự đối chiếu

<details>
<summary>Hiển thị đáp án mẫu sau khi đã tự làm</summary>

### A. Kết quả số học

- `PAB` cơ sở cuối W1–W4: **140, 160, 120, 130 EA**; không vi phạm mức dự trữ `40 EA`.
- `PAB` sau giao chậm, chưa ứng phó: **140, 10, 120, 130 EA**; thiếu so với tồn kho an toàn tại **W2 là 30 EA**, chưa âm tồn kho.
- `RECEIPT_SIM` khi có `30 EA` W2 và phần còn lại W3: **80, 30, 200, 100 EA**. `PAB_SIM` cuối kỳ: **140, 40, 120, 130 EA**; `GAP` ở cả bốn tuần bằng `0 EA`.
- Tổng receipts của từng lịch đều bằng **410 EA**. Lô `150 EA` sau tăng tốc được phân thành **30 EA W2 + 120 EA W3**; W3 còn `80 EA` receipt khác nên tổng W3=`200 EA`.

### B. Chẩn đoán

- **Ca chuyển dữ liệu:** cập nhật lúc 08:30 muộn hơn lần chuyển 07:45; khả năng đầu tiên là data lag hoặc bản ghi PO chưa đi hết pipeline. Kiểm log theo PO/item, cutoff, timestamp và bản ghi bị loại. Khi đồng bộ thành công, lịch nguồn trễ phải cho receipt tổng **W2=0, W3=230** và `PAB_W2=10`, trước khi đưa phương án tăng tốc vào mô phỏng.
- **Ca phiên bản:** `V-BASE` sau giao chậm lưu receipt **0/230** ở W2/W3; `V-SIM` của phương án là **30/200**. Báo cáo phải nêu rõ tên version, snapshot và điều kiện khả thi; không xem chúng là cùng một kết quả.
- **Ca dữ liệu chủ:** kiểm nguồn `VEND-B → PLT01` cho `RM-ALU-01`, giá trị lead time hiệu lực, đơn vị ngày, calendar, lot size, UoM và planning run. Nếu tài liệu nghiệp vụ xác nhận giá trị đúng là 7 ngày, chủ sở hữu master data phê duyệt cập nhật rồi chạy lại; nếu 14 ngày đúng thì đề xuất nguồn thay thế không đạt yêu cầu. Ngày PO chính được xác định từ chứng từ/confirmation, không được “sửa gián tiếp” bằng master data.

### C. Các lỗi khiến bài thực hành không đạt

- Chỉ kiểm `PAB` cuối W4 mà bỏ qua điểm thấp nhất W2.
- Dời `150 EA` sang W3 nhưng vẫn giữ `150 EA` ở W2, khiến tổng receipt tăng giả `150 EA`.
- Coi `30 EA` mới đề xuất là hàng chắc chắn nhận, hoặc khẳng định đã có bút toán tài chính khi chưa ghi nhận nhập kho.
- So sánh khác version, khác time bucket hoặc khác planning level rồi kết luận sai master data.
- Bỏ qua lần tích hợp gần nhất và timestamp của bản ghi nguồn, hoặc tự đổi lead time để ép ra số đẹp mà không có xác nhận nghiệp vụ.

</details>

## 10. Checklist nghiệm thu phương án

Trước khi đóng vấn đề, người chịu trách nhiệm cần đánh dấu toàn bộ điều kiện sau:

- [ ] Product, location, đơn vị, time profile, version/scenario và thời điểm snapshot đã được ghi rõ.
- [ ] PO/item và ngày xác nhận thực tế được purchasing đối chiếu; không có số lượng nhập hoặc xác nhận bị đếm hai lần.
- [ ] Tồn kho đầu kỳ, demand và receipt được kiểm cùng nguồn/cùng kỳ; sai khác aggregation và UoM đã được giải thích.
- [ ] Công thức độc lập tái hiện được `PAB` và mức thiếu **30 EA ở W2** trong kịch bản giao chậm.
- [ ] Giải pháp `30 EA` W2 có bằng chứng khả thi về nhà cung cấp, lead time, logistics, MOQ và chi phí; hoặc có phương án thay thế được duyệt.
- [ ] Trường hợp sai lệch đã xác định là master data, version/scenario, thời điểm chuyển hay nguyên nhân khác **dựa trên chứng cứ**, không dựa vào suy đoán.
- [ ] Kết quả sau mô phỏng được lưu, so sánh với baseline và phê duyệt đúng quy trình.
- [ ] Nếu đã chuyển sang thực thi, chứng từ nguồn và dữ liệu IBP sau đồng bộ khớp; khi nhập kho, số lượng/stock movement và hạch toán liên quan được kiểm riêng.

**Nguyên tắc xuyên suốt:** thay đổi kế hoạch chỉ có giá trị vận hành khi **đúng dữ liệu đầu vào, đúng phiên bản, đúng thời điểm chuyển và có người xác nhận thực thi**. Số học của projected stock là bước kiểm nhanh để phát hiện rủi ro; truy vết master data, chứng từ và tích hợp mới giúp xử lý nguyên nhân gốc.
