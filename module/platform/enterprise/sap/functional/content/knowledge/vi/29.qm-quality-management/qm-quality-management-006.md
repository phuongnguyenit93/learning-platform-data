# Ghi kết quả từng đặc tính và xử lý thiếu mẫu hoặc kết quả ngoài dung sai

## 1. Mục tiêu và phạm vi

Trong **SAP Quality Management (SAP QM)**, việc nhận được một lô hàng không có nghĩa lô đó đã được xác nhận đạt chất lượng. Người kiểm tra cần biết **đã lấy đủ mẫu chưa**, **đã ghi kết quả cho từng đặc tính cần kiểm chưa**, **đặc tính nào đạt hoặc không đạt**, rồi mới đưa ra quyết định sử dụng lô theo thẩm quyền. Nhập đại một giá trị để hoàn tất màn hình hoặc kết luận lô đạt chỉ vì trung bình các số đo nằm trong dung sai có thể làm mất dấu vết lỗi thực tế.

Bài thuộc chương **Quản lý chất lượng SAP QM** của module `SAP_FUNCTIONAL`, đặt trọng tâm vào kiểm chứng quy trình nghiệp vụ giữa QM, mua hàng/MM, quản lý kho và các tác động FI/CO khi có phát sinh xử lý hàng không phù hợp. Sau bài này, người học có thể:

1. Đọc một **inspection lot** và ánh xạ **inspection characteristic** với tiêu chuẩn, đơn vị, cỡ mẫu và quy tắc đánh giá đúng phiên bản.
2. Ghi kết quả định lượng theo từng mẫu/đặc tính, phân biệt kết quả thực đo với giá trị tổng hợp và trạng thái **characteristic valuation**.
3. Xử lý trường hợp **thiếu mẫu thực tế**, **thiếu kết quả đã nhập** và **số đo ngoài giới hạn dung sai** theo quy trình có chứng cứ.
4. Phân biệt **ghi kết quả**, **đánh giá đặc tính**, **usage decision (UD)** và **stock posting**; đối chiếu với PO, goods receipt, batch, tồn kho và chứng từ kế toán nếu có.
5. Lập biên bản sai lệch có thể truy đến dữ liệu chủ, người đo, thiết bị, ngày giờ và quyết định cuối cùng.

Các mã vật tư, lô kiểm tra, PO và số liệu bên dưới là **dữ kiện mô phỏng** để thực hành; không phải dữ liệu sản xuất của doanh nghiệp. Tên ứng dụng, transaction, trường và trạng thái thay đổi theo SAP ERP/SAP S/4HANA, bản triển khai Fiori, sampling procedure, valuation mode, inspection plan, workflow và phân quyền. Những mã màn hình như `QA32`, `QE51N`, `QA11` chỉ là **ví dụ thường gặp**, cần xác nhận cách truy cập và luồng thực tế ở tenant đang học.

## 2. Các đối tượng QM phải hiểu trước khi nhập kết quả

| Đối tượng | Vai trò | Câu hỏi kiểm soát |
|---|---|---|
| **Inspection lot** | Đơn vị nghiệp vụ để kiểm chất lượng một lượng hàng/sự kiện kiểm cụ thể | Đúng material, plant, batch, origin, quantity, trạng thái, chứng từ nguồn? |
| **Inspection plan / task list** | Quy định công đoạn kiểm và các đặc tính cần thực hiện | Plan có hiệu lực ở ngày lập lot? Đúng revision và operation? |
| **Master Inspection Characteristic (MIC)** | Định nghĩa đặc tính, loại định lượng/định tính, đơn vị, cách ghi và đánh giá | Có giới hạn min/max, mã lựa chọn hoặc công thức đúng không? |
| **Sampling procedure / sample determination** | Xác định số mẫu, phương pháp kiểm và quy tắc đánh giá tùy cấu hình | Cỡ mẫu đã được xác định đúng theo lot size, inspection severity, AQL hoặc quy tắc khác? |
| **Inspection point / sample ID** | Gắn phép đo với mẫu, vị trí hoặc thời điểm kiểm khi thiết kế sử dụng | Có truy được giá trị về đúng mẫu/điểm kiểm? |
| **Results recording** | Lưu giá trị phép đo, mã kết quả, người ghi và thông tin cần thiết | Bao nhiêu giá trị đã được đo, nhập và lưu thành công? |
| **Characteristic valuation** | Đánh giá đặc tính là chấp nhận, loại hoặc còn mở theo quy tắc | Kết quả và trạng thái từng đặc tính có khớp tiêu chuẩn? |
| **Defect / quality notification** | Ghi nhận và điều tra sự không phù hợp nếu được yêu cầu | Có mô tả lỗi, số đo, batch, thiết bị, nguyên nhân và hành động xử lý? |
| **Usage decision (UD)** | Quyết định sử dụng lô theo mã quyết định, quyền và chính sách | Đã đủ dữ liệu và phê duyệt để chấp nhận, từ chối hoặc xử lý khác? |
| **Stock posting** | Chuyển trạng thái/số lượng tồn kho theo quyết định và cấu hình | Chứng từ kho đã post chưa, đã đúng số lượng và stock type chưa? |

**Inspection lot không đồng nghĩa batch.** Một batch có thể có nhiều inspection lot phát sinh từ các sự kiện khác nhau; một lot cần được truy về chứng từ hàng đến, số lượng và trạng thái riêng. **Kết quả đo không phải chứng từ nhập/xuất kho.** Việc ghi một số đo trong QM tự nó không làm 500 đơn vị hàng chuyển từ quality inspection stock sang unrestricted-use stock.

Luồng tổng quát:

```mermaid
flowchart TD
    A[PO hoặc nghiệp vụ nguồn] --> B[Goods receipt / tạo inspection lot theo cấu hình]
    B --> C[Kiểm plan, MIC, sample determination]
    C --> D[Lấy mẫu và ghi kết quả từng đặc tính]
    D --> E{Đủ mẫu và kết quả hợp lệ?}
    E -- Chưa --> F[Giữ trạng thái mở; xử lý thiếu mẫu hoặc dữ liệu]
    F --> D
    E -- Có --> G[Valuation của từng đặc tính]
    G --> H{Có kết quả ngoài dung sai / defect?}
    H -- Có --> I[Containment, điều tra, xử lý không phù hợp]
    H -- Không --> J[Trình usage decision theo thẩm quyền]
    I --> J
    J --> K[Post stock theo phương án được phê duyệt]
    K --> L[Đối chiếu tồn kho, chứng từ và chi phí]
```

Nhánh ngoài dung sai không mặc nhiên đồng nghĩa **hủy toàn bộ vật tư**. Quyết định phải xét sampling plan, mức độ nghiêm trọng, quy trình chấp nhận sai lệch, phân loại lô và khả năng kiểm lại/sàng lọc. Tùy cấu hình, một characteristic có thể được valuation tự động ngay khi có đủ hoặc chỉ một phần số đo; một ngoại lệ đã xác định có thể được cảnh báo trước khi hoàn tất toàn bộ mẫu.

## 3. Tình huống thực hành chung

Doanh nghiệp giả định nhận `500 EA` nắp nhựa từ nhà cung cấp qua PO. Loại vật tư yêu cầu kiểm kích thước trước khi có thể phát hành sang sản xuất. SAP QM tạo một inspection lot liên quan đến goods receipt. Bộ phận QA kiểm hai kích thước trên mỗi mẫu, dùng thước đo đã hiệu chuẩn và ghi từng số đo. **Phép đo là không phá hủy**, nên lấy mẫu không tạo tiêu hao vật tư trong ví dụ này.

### 3.1. Dữ liệu đầu vào

| Thuộc tính | Dữ liệu mô phỏng |
|---|---|
| Material | `CAP-20-A` — nắp nhựa |
| Plant / storage location nhận | `P100` / `RCV1` |
| Batch | `B-261005` |
| Nhà cung cấp | `VEND-Q01` |
| Purchase order / item | `4500017290` / `10` |
| Material document GR | `5000029001` (mã ví dụ) |
| Inspection lot | `100000029006` |
| Lot origin | Ví dụ luồng **inspection at goods receipt for purchase order** (thường origin `01` khi được cấu hình) |
| Lot quantity | `500 EA` |
| Thời điểm ghi nhận GR | `05/10/2026, 08:30` giờ Việt Nam |
| Thời điểm QA bắt đầu ghi nhận | `05/10/2026, 10:30` giờ Việt Nam |
| Trạng thái kho giả định sau GR | `500 EA` ở **quality inspection stock**; chưa có UD hoặc chuyển stock |
| Sampling rule của bài | Lấy **5 mẫu vật lý khác nhau**, ký hiệu `S01`–`S05`, từ cùng lô để đo cả hai đặc tính |
| Quy tắc đánh giá của bài | **Mỗi phép đo phải nằm trong khoảng cho phép**, số lỗi chấp nhận `Ac=0`, mốc từ chối `Re=1`; đủ 5 kết quả/đặc tính để hoàn tất một đánh giá đầy đủ |

`Ac=0` và `Re=1` là **giả định riêng của bài học**, không phải quy tắc chung mặc định của mọi inspection lot SAP. Trong hệ thống thật, phải đọc sampling procedure, sampling scheme, valuation mode, specification, inspection characteristic, trạng thái chuyển kế hoạch và thiết lập dynamic modification. Không tự dùng quy tắc Ac/Re của ví dụ cho một lô có AQL, tolerance interval, average-value valuation hoặc tính theo số lỗi cho phép khác.

### 3.2. Đặc tính chất lượng cần ghi

| Mã đặc tính minh họa | Nội dung | Kiểu | Đơn vị | Giới hạn dưới | Giới hạn trên | Kết quả yêu cầu |
|---|---|---|---|---:|---:|---|
| `MIC-DIA` | Đường kính ngoài nắp | Định lượng | `mm` | `19,90` | `20,10` | `5` giá trị riêng, mỗi mẫu một giá trị |
| `MIC-HGT` | Chiều cao nắp | Định lượng | `mm` | `11,90` | `12,10` | `5` giá trị riêng, mỗi mẫu một giá trị |

Giới hạn trong ví dụ đều **bao gồm giá trị ở biên**: `19,90 ≤ DIA ≤ 20,10` và `11,90 ≤ HGT ≤ 12,10`. Một giá trị bằng đúng `20,10 mm` được coi là đạt **theo quy tắc bài tập**, còn `20,11 mm` là ngoài dung sai. Thực tế cần kiểm cả số chữ số thập phân, cách làm tròn, phép đo/thiết bị, UoM và specification được SAP áp dụng; không làm tròn một số ngoài giới hạn để chuyển thành đạt.

**Phân biệt các số lượng:** `lot quantity = 500 EA` là số hàng được kiểm theo lô; `sample size = 5 EA` là số mẫu vật lý phải lấy; `recorded results count` là số phép đo thực sự nhập **cho từng đặc tính**. Không thể suy diễn đã đủ mẫu từ việc chỉ nhìn thấy “số lượng kiểm tra = 500” hoặc từ việc một đặc tính đã đủ năm số đo.

## 4. Quy trình ghi kết quả đúng theo từng đặc tính

### Bước 1 — Xác định đúng lot và dữ liệu nguồn

Từ worklist inspection lot hoặc ứng dụng quản lý lô (ví dụ `QA32`), mở lot `100000029006` và xác minh material `CAP-20-A`, plant `P100`, batch `B-261005`, PO/item, GR material document, lot quantity `500 EA`, inspection type/origin, trạng thái, ngày lập và thời điểm nhận hàng.

Đối chiếu inspection plan đang áp dụng cho lot, revision/effective date, operation, hai MIC, đơn vị `mm`, giới hạn, sampling procedure, yêu cầu ghi **single values** và số lượng mẫu tính ra đúng `5`. Nếu thấy lot áp dụng kế hoạch khác với bảng, phải xác định phiên bản có hiệu lực, thay đổi plan hoặc assignment tại thời điểm lot được tạo; **không sửa thông số hiện hành rồi giả định lô cũ tự đổi theo**.

### Bước 2 — Lấy và định danh mẫu

Lấy đúng năm mẫu `S01`–`S05` theo hướng dẫn lấy mẫu, ghi vị trí/hộp/batch nếu quy trình yêu cầu, ngày giờ, người lấy và điều kiện môi trường/thiết bị. Ghi vào phiếu lấy mẫu hoặc hệ thống quản lý mẫu tương ứng để nối được mẫu vật lý đến inspection lot và kết quả đo.

Kiểm thiết bị đo có hiệu chuẩn còn hiệu lực, độ phân giải phù hợp dung sai và phương pháp đo đã được duyệt. Nếu thiếu hai mẫu, chỉ ghi **ba mẫu đã thực sự lấy** và mở vấn đề để bổ sung; không khai đủ năm chỉ vì vật tư đang còn trong kho.

### Bước 3 — Ghi single results cho mỗi MIC

Trong màn hình results recording phù hợp (ví dụ `QE51N`, hoặc ứng dụng Fiori thay thế), chọn lot/operation/characteristic, nhập từng phép đo đúng sample ID, đơn vị và precision. Kiểm chứng trước khi lưu:

1. `MIC-DIA` có đúng năm giá trị đường kính gắn với `S01`–`S05`.
2. `MIC-HGT` có đúng năm giá trị chiều cao gắn với **cùng bộ mẫu**, trừ khi kế hoạch quy định lấy mẫu độc lập.
3. Giá trị nhập là **số đo nguyên gốc**, không thay một loạt single values bằng một trung bình, không copy giá trị mẫu cũ vào mẫu chưa đo.
4. Mọi result/valuation/status đã được **lưu thành công** và có thể đọc lại sau khi refresh màn hình.

Trong hệ thống có kết nối thiết bị đo hoặc LIMS, phải đối chiếu interface ID, timestamp, sample label và lỗi mapping. Nếu giao diện chỉ hiển thị giá trị tổng hợp, cần truy dữ liệu gốc theo chế độ result recording thực tế; không suy ra đã nhập đủ single values khi chỉ thấy một average.

### Bước 4 — Đánh giá từng đặc tính, sau đó mới xét UD

Kiểm valuation/status của **từng** MIC, số giá trị thực nhập so với cỡ mẫu và cảnh báo ngoài tolerance. Khi đủ dữ liệu, dùng quy tắc đánh giá đã cấu hình để xác định characteristic accepted/rejected, đồng thời ghi defect nếu chính sách yêu cầu. Đối chiếu toàn lot, các đặc tính còn mở, các deviation được phê duyệt, và quyền của người ra **usage decision**.

Một màn hình thể hiện `MIC-DIA = accepted` không đủ kết luận **inspection lot accepted** nếu `MIC-HGT` chưa hoàn tất hoặc có đặc tính bắt buộc khác. Ngược lại, `MIC-DIA` ngoài dung sai là bằng chứng cần containment và xử lý; chưa có nghĩa tự động chuyển toàn bộ 500 EA sang blocked stock nếu chưa có UD/stock posting theo cấu hình.

### Bước 5 — Quyết định sử dụng và đối chiếu kho

Khi lô đủ điều kiện ra quyết định, người có thẩm quyền dùng quy trình usage decision (ví dụ `QA11` hoặc ứng dụng tương ứng) với mã quyết định đúng nghiệp vụ, ghi lý do, thông tin nonconformance và các bước theo sau. Sau đó kiểm **stock posting thực tế**: bao nhiêu EA vẫn ở quality inspection stock, bao nhiêu vào unrestricted use, blocked stock, return/scrap hoặc quy trình xử lý khác.

Stock posting có thể là một bước trong màn hình UD hoặc quy trình tách biệt tùy cấu hình; **việc lưu UD không tự chứng minh đã hoàn thành mọi stock posting**. Kết luận phải dựa trên stock balance và material documents mới sau khi thao tác thành công. Nếu chưa đủ mẫu hoặc chưa đánh giá sai lệch, giữ lô theo trạng thái kiểm soát đã được phê duyệt, không giải phóng hàng bằng cách bỏ qua kiểm tra.

## 5. Ca A — Thiếu mẫu: chỉ có 3 trên 5 mẫu theo kế hoạch

Đây là **một ca độc lập**, bắt đầu từ dữ liệu ở mục 3 trước khi có usage decision. Nhân viên lấy mẫu phát hiện mới lấy được `S01`–`S03`; hai mẫu `S04` và `S05` chưa lấy vì bộ phận kho chưa bàn giao mẫu theo yêu cầu. Ba mẫu đã đo có kết quả:

| Sample ID | `MIC-DIA` (`mm`) | `MIC-HGT` (`mm`) | Tình trạng |
|---|---:|---:|---|
| `S01` | `20,00` | `11,98` | Đã lấy, đã đo cả hai |
| `S02` | `19,96` | `12,03` | Đã lấy, đã đo cả hai |
| `S03` | `20,05` | `12,01` | Đã lấy, đã đo cả hai |
| `S04` | — | — | Chưa lấy mẫu |
| `S05` | — | — | Chưa lấy mẫu |

**Đếm đúng số đo:**

```text
Sample size theo kế hoạch = 5 mẫu vật lý
Sample thực lấy          = 3 mẫu vật lý
Thiếu mẫu                = 5 - 3 = 2 mẫu

MIC-DIA: 3/5 single values, 0/3 giá trị ngoài dung sai đã đo
MIC-HGT: 3/5 single values, 0/3 giá trị ngoài dung sai đã đo

Tỷ lệ hoàn tất mỗi MIC = 3 / 5 × 100% = 60%
```

Tất cả giá trị đã đo đều nằm trong khoảng cho phép, nhưng **không thể kết luận lô đạt** vì hai mẫu chưa được lấy và kiểm. `0/3` ngoài dung sai **không phải** `0/5`. Nếu một UI có thể cho phép lưu partial results, cần giữ trạng thái đặc tính/lô chưa hoàn tất theo quy trình; việc một phần số đo “trong dung sai” không đủ thay thế bước kiểm đủ mẫu.

### Xử lý đúng khi thiếu mẫu

1. **Xác định nguyên nhân:** hai mẫu thật sự chưa lấy, đã lấy nhưng mất nhãn, có mẫu nhưng chưa đo, hay đã đo nhưng dữ liệu chưa chuyển từ thiết bị/LIMS vào SAP? Bốn tình huống cần cách xử lý khác nhau.
2. **Đối chiếu sampling plan:** kiểm lot size `500 EA`, quy tắc cỡ mẫu `5`, inspection point/sample grouping, đặc tính bắt buộc, đơn vị và effective date. Nếu cỡ mẫu sai do dữ liệu chủ hoặc áp dụng sai plan, báo QA owner xử lý theo quy trình thay đổi có kiểm soát; không tự giảm `5` xuống `3` để hoàn thành.
3. **Thu thập hai mẫu còn thiếu:** lấy `S04`, `S05` từ đúng batch/lot theo quy trình, ghi người lấy, ngày giờ, vị trí, rồi đo từng MIC. Nếu không thể lấy thêm, QA đánh giá phương án kiểm lại, sampling exception hoặc xử lý lô theo chính sách đã phê duyệt; không nhập giá trị giả hoặc đánh dấu “skipped” tùy tiện.
4. **Nếu mẫu đã đo nhưng chưa nhập:** lấy bản ghi thiết bị có sample ID, đọc lại liệu kết quả đã được lưu ở inspection point/operation khác, tránh nhập trùng.
5. **Ghi nhận kết quả bổ sung và kiểm:** khi đủ `5/5` mỗi MIC và có valuation phù hợp, mới xem xét đưa lô sang bước usage decision.

**Ví dụ bổ sung hợp lệ**, chỉ để người học tính lại ca A sau khi thật sự lấy/đo thêm hai mẫu:

| Sample bổ sung | DIA (`mm`) | HGT (`mm`) | Kết quả theo giới hạn bài tập |
|---|---:|---:|---|
| `S04` | `20,04` | `12,00` | Cả hai đạt |
| `S05` | `19,99` | `11,97` | Cả hai đạt |

Khi đó `MIC-DIA = 5/5`, `MIC-HGT = 5/5` và **0 giá trị ngoài dung sai** cho mỗi đặc tính. Với quy tắc `Ac=0, Re=1` và không có vấn đề chất lượng bắt buộc khác, hai MIC có thể được đánh giá accepted. QA vẫn phải kiểm toàn bộ yêu cầu inspection lot và các quyền/phê duyệt khác trước khi UD.

### Khi nào “thiếu mẫu” khác “thiếu số đo”?

| Hiện tượng | Bằng chứng | Cách xử lý |
|---|---|---|
| Kế hoạch cần 5, mới lấy 3 | Biên bản lấy mẫu có `S01`–`S03`, chưa có `S04`–`S05` | Lấy bổ sung đúng procedure hoặc xử lý ngoại lệ đã duyệt |
| Đã lấy đủ 5, DIA chỉ có 3 kết quả | Biên bản 5 mẫu, phiếu/thiết bị đo DIA thiếu 2 dòng | Đo và nhập hai giá trị còn thiếu; không lấy mẫu mới nếu không cần |
| Thiết bị có đủ 5, SAP chỉ hiển thị 3 | LIMS/thiết bị có transaction/time + interface log | Tìm lỗi chuyển dữ liệu, mapping mẫu, validation hoặc posting; chỉ reprocess bản ghi hợp lệ |
| Lot dự kiến 5 nhưng màn hình chỉ đòi 3 | Kết quả sample determination và plan assignment khác thiết kế | Kiểm quy tắc mẫu, dynamic modification, revision/lot creation; xác minh quyết định thay đổi với QA |

## 6. Ca B — Đủ mẫu nhưng có kết quả ngoài dung sai

**Ca B độc lập với ca A**: bắt đầu lại từ inspection lot có `500 EA` và năm mẫu `S01`–`S05` đã lấy/đo đủ hai MIC. Không mang tình trạng thiếu mẫu từ ca A sang. Bảng kết quả:

| Sample ID | DIA (`mm`) | Đánh giá DIA theo khoảng `19,90–20,10` | HGT (`mm`) | Đánh giá HGT theo khoảng `11,90–12,10` |
|---|---:|---|---:|---|
| `S01` | `20,00` | Đạt | `12,01` | Đạt |
| `S02` | `19,98` | Đạt | `11,99` | Đạt |
| `S03` | **`20,17`** | **Không đạt** | `12,00` | Đạt |
| `S04` | `20,02` | Đạt | `12,04` | Đạt |
| `S05` | `19,99` | Đạt | `12,02` | Đạt |

Phép kiểm cần thực hiện:

```text
DIA S03 vượt giới hạn trên = 20,17 - 20,10 = 0,07 mm

DIA: 5/5 kết quả; 4 đạt, 1 ngoài dung sai
HGT: 5/5 kết quả; 5 đạt, 0 ngoài dung sai

DIA mean = (20,00 + 19,98 + 20,17 + 20,02 + 19,99)/5
         = 100,16 / 5 = 20,032 mm

HGT mean = (12,01 + 11,99 + 12,00 + 12,04 + 12,02)/5
         = 60,06 / 5 = 12,012 mm
```

**Cả hai giá trị trung bình đều trong dung sai**, nhưng `MIC-DIA` có **một phép đo đơn lẻ ngoài dung sai**. Với **quy tắc bài tập `Ac=0/Re=1`**, `MIC-DIA` là **rejected**, còn `MIC-HGT` là **accepted**. Nếu tenant được cấu hình đánh giá theo mean, số lỗi chấp nhận khác 0, giới hạn thuộc một đặc tính phụ hoặc thuật toán khác, kết quả đánh giá tự động có thể khác: cần lấy đúng quy tắc của lot, không tự ép sang đáp án của ví dụ.

### Quy trình xử lý giá trị ngoài dung sai

1. **Giữ nguyên dữ liệu gốc:** lưu giá trị `20,17 mm`, sample `S03`, MIC, người đo, thiết bị, thời gian và kết quả valuation. Không sửa thành `20,07` cho “đạt”, không xóa single result chỉ để hết cảnh báo.
2. **Containment:** giữ lô trong phạm vi kiểm soát chất lượng theo chính sách, cảnh báo kho/nhà cung cấp/sản xuất về nguy cơ. Trạng thái physical stock và khả năng cấp phát phải được kiểm trên MM/EWM/WMS tương ứng; không suy đoán rằng defect record tự chuyển 500 EA sang blocked stock.
3. **Kiểm lỗi đo lường:** kiểm hiệu chuẩn thiết bị, phương pháp đo, độ lặp lại, sample ID, điều kiện đo, độ phân giải, đơn vị `mm`, đánh dấu chữ số thập phân và khả năng nhập nhầm. Nếu phép đo lại được phép, thực hiện theo SOP, lưu cả số cũ và số đo lại, ghi lý do/duyệt; không âm thầm ghi đè.
4. **Ghi defect hoặc quality notification** theo quy định nếu sự không phù hợp được xác nhận. Liên kết lot, batch, supplier, PO, đặc tính DIA, mức vượt `0,07 mm`, bằng chứng ảnh/phiếu đo, mức độ nghiêm trọng và người chịu trách nhiệm.
5. **Phân tích phạm vi ảnh hưởng:** một mẫu lỗi có thể khiến **lô thống kê bị từ chối** theo rule, nhưng không chứng minh cả `500 EA` đều hỏng. QA chọn sàng lọc 100%, lấy mẫu lại theo quy trình đã duyệt, yêu cầu NCC xử lý, trả hàng, sửa chữa hoặc xin chấp nhận sai lệch nếu chính sách cho phép.
6. **Quyết định sử dụng:** chỉ người có thẩm quyền được chọn UD và stock disposition tương ứng. Lưu lý do nếu chấp nhận có điều kiện hoặc nhận ngoại lệ; không chọn mã accepted chỉ để mở khóa kho.
7. **Đối chiếu hậu quả:** kiểm lot status, characteristic valuation, defect/notification, stock posting, chứng từ liên quan và phản hồi supplier. Có thể cần theo dõi corrective action/CAPA để giảm tái diễn.

### Sai lệch dữ liệu có thể khiến số `20,17` bị hiểu nhầm

| Nguồn lệch | Câu hỏi kiểm | Hệ quả |
|---|---|---|
| **UoM và precision** | Thiết bị gửi `2,017 cm` nhưng trường kết quả cần `mm`? | `2,017 cm = 20,17 mm`; nhập trực tiếp `2,017` vào trường `mm` là sai đơn vị |
| **MIC / plan revision** | Lot dùng spec `20,00 ± 0,10` hay revision khác? | Cùng phép đo có thể khác valuation nếu giới hạn khác; cần chứng minh revision hiệu lực |
| **Sample identity** | `S03` có đúng vật tư/batch/lot? | Đo nhầm sample làm defect gán sai lô |
| **Mean vs single result** | MIC đang áp dụng mean hay kiểm từng giá trị? | Mean đạt không xóa ngoại lệ của single value khi quy tắc yêu cầu từng mẫu đạt |
| **Measurement system** | Dụng cụ có hiệu chuẩn, điều kiện đo và sai số phù hợp? | Độ lệch `0,07 mm` cần điều tra nếu nghi ngờ độ tin cậy đo |
| **Result import** | Có record duplicate, bị đổi thứ tự hoặc decimal separator? | Dữ liệu ghi nhận không phản ánh phép đo gốc |

## 7. Ca C — Vừa thiếu mẫu vừa phát hiện ngoại lệ sớm

Ca C cũng **độc lập**: ở một lần kiểm khác theo cùng thông số mô phỏng, mới có `S01`–`S03` với giá trị DIA lần lượt `20,00`, `19,98`, **`20,17 mm`**; HGT của ba mẫu nằm trong dung sai. Hai mẫu `S04`, `S05` chưa lấy.

Có **hai vấn đề đồng thời** cần được ghi rõ:

- **Thiếu dữ liệu:** DIA và HGT mới có `3/5` số đo; mỗi MIC còn thiếu 2 kết quả và lô chưa hoàn tất phạm vi kiểm.
- **Phát hiện lỗi:** DIA S03 đã vượt giới hạn trên `0,07 mm`. Với quy tắc không chấp nhận mẫu lỗi của bài, có căn cứ kích hoạt xử lý không phù hợp ngay, dù chưa lấy đủ hai mẫu còn lại.

Không được báo cáo “lô đạt do hai giá trị còn lại nằm trong dung sai”, cũng không được xem việc ghi defect là đã giải quyết phần **thiếu mẫu**. Nhóm QA cần quyết định có tiếp tục lấy mẫu để hoàn thiện hồ sơ/phân loại phạm vi lỗi, hay dừng kiểm theo một stopping rule **thực sự được thiết lập và phê duyệt** khi đã vượt ngưỡng từ chối. Quy trình duyệt có thể cho phép dừng sớm ở một số sampling scheme, nhưng không tự suy rằng mọi tenant SAP đều có chức năng đó.

Mẫu biên bản vấn đề:

```text
Inspection lot: 100000029006
Characteristic: MIC-DIA
Spec: 19,90 - 20,10 mm
Planned sample count: 5
Measured sample count: 3
Missing sample IDs: S04, S05
Out-of-tolerance result: S03 = 20,17 mm
Deviation: +0,07 mm above upper limit
Immediate action: Containment + QA review; do not release stock
Pending: sample completion / authorized stop rule + deviation disposition
```

## 8. Truy sai lệch từ QM đến master data, chứng từ và tồn kho

### 8.1. Bản đồ dữ liệu cần đối chiếu

| Lớp | Khóa và dữ liệu | Bằng chứng | Sai lệch thường gặp |
|---|---|---|---|
| **Purchasing/MM** | PO `4500017290/10`, supplier `VEND-Q01`, material, GR `5000029001`, `500 EA` | PO, inbound delivery (nếu dùng), material document GR | Nhầm PO/item hoặc số lượng GR; lot gắn nguồn khác |
| **Batch/master data** | `CAP-20-A`, `P100`, `B-261005`, inspection type, QM views | Material master, batch, trạng thái kiểm | Nhầm batch, inspection type chưa bật hoặc được gán sai |
| **Inspection plan** | Plan/group/counter, operation, usage/effective date, MIC references | Plan assignment của lot, change history | Lot dùng revision cũ; giới hạn/spec không như phiếu kiểm mới |
| **Sampling** | Lot size, sample procedure, số mẫu `5`, sampling scheme, skip/dynamic rule | Sample calculation của lot, mẫu vật lý, sampling record | Lấy 3 nhưng UI hiểu 5, áp dụng sai sample size |
| **Results/valuation** | MIC, sample IDs, single values, UoM, user, timestamp, accepted/rejected/open | Result record, audit trail, log thiết bị/LIMS | Nhập trung bình thay single values, nhập sai unit, thay đổi kết quả cũ |
| **Defect/QN** | Sample S03, DIA `20,17 mm`, mức vượt và mức độ nghiêm trọng | Defect record, quality notification, RCA/CAPA | Lỗi bị bỏ qua hoặc không liên kết lô/batch/PO |
| **Usage decision** | UD code, ngày/giờ, người duyệt, lý do | Usage decision record, phê duyệt deviation | UD được chọn khi chưa đủ chứng cứ hoặc sai người duyệt |
| **Stock posting** | Quality stock, unrestricted, blocked, return/scrap, số lượng | Material documents, stock balance sau UD | UD hoàn tất nhưng 500 EA còn ở Q-stock; hoặc số lượng chuyển sai |
| **FI/CO** | Giá trị GR và chuyển stock, chi phí trả hàng, hủy, rework khi có | FI document, valuation, cost object, posting period | Gán bút toán tài chính chỉ từ một kết quả đo mà chưa có movement |

### 8.2. Ví dụ minh họa đối chiếu số lượng kho

Giả định GR đã đưa **toàn bộ `500 EA` vào quality inspection stock**; mẫu được kiểm không phá hủy, không phát sinh xuất kho mẫu. Trước khi quyết định sử dụng:

```text
Quality inspection stock: 500 EA
Unrestricted-use stock phát sinh từ lot: 0 EA
Blocked stock phát sinh từ lot: 0 EA
Tổng lượng của lot chưa có movement khác: 500 EA
```

Nếu ca A hoàn tất kiểm, mọi đặc tính đạt, QA duyệt **chấp nhận toàn bộ** và stock posting hoàn tất theo thiết kế, một kết quả hợp lệ của bài là chuyển `500 EA` sang unrestricted-use stock. Nhưng với ca B có DIA ngoài dung sai, **không tự chuyển 500 EA sang unrestricted** và cũng **không tự gán 500 EA là hàng hủy**.

Ví dụ **riêng biệt, có điều kiện**: QA đã tổ chức sàng lọc **100% tổng số 500 EA** theo tiêu chuẩn đã phê duyệt, có bằng chứng `480 EA` đạt và `20 EA` không đạt, quyết định chuyển `480 EA` sang unrestricted và `20 EA` sang blocked. Khi đã post thành công, kiểm:

| Stock type của riêng lot | Trước xử lý (`EA`) | Sau xử lý đã duyệt (`EA`) |
|---|---:|---:|
| Quality inspection | 500 | 0 |
| Unrestricted use | 0 | 480 |
| Blocked | 0 | 20 |
| Tổng | **500** | **500** |

**Các số `480/20` không được suy từ 1/5 mẫu ngoài dung sai.** Chúng chỉ là dữ liệu minh họa cho một đợt sàng lọc toàn bộ có kết quả và được QA phê duyệt. Nếu sau đó có scrap/return thực tế, sẽ phát sinh giao dịch stock mới theo quy trình, và tổng lượng tồn tại nhà máy có thể giảm; không âm thầm coi stock posting nội bộ là scrap.

### 8.3. Ảnh hưởng FI/CO cần giải thích đúng thời điểm

Trong quy trình nhập mua có định giá, **goods receipt** có thể phát sinh bút toán giá trị hàng tồn kho và đối ứng GR/IR tùy cấu hình; thời điểm, tài khoản và cách ghi phụ thuộc loại mua, định giá, movement và hệ thống. **Nhập số đo, valuation đặc tính hoặc mở defect không tự tạo bút toán FI cho số mm vượt dung sai.**

Tương tự, chuyển giữa quality inspection/unrestricted/blocked stock có thể không phát sinh thay đổi tổng giá trị hàng hóa nếu vẫn là cùng stock có định giá, trong khi trả nhà cung cấp, hủy, rework hoặc điều chỉnh giá trị **có thể** tạo hệ quả kế toán/CO theo nghiệp vụ. Do vậy, khi báo cáo chi phí chất lượng phải đối chiếu chứng từ kho/kế toán thực tế, fiscal period và cost object; không gắn ngay toàn bộ giá trị `500 EA` vào chi phí phế phẩm chỉ vì mẫu S03 bị loại.

## 9. Chẩn đoán khi kết quả trên SAP không giống phiếu kiểm

| Tình huống | Câu hỏi kiểm tra | Hướng xử lý có kiểm soát |
|---|---|---|
| Phiếu có 5 mẫu, SAP chỉ thấy 3 | Ghi ở sai MIC, operation, inspection point, result record hay interface đang lỗi? | Truy sample ID và log, reprocess bản ghi hợp lệ, tránh nhập trùng |
| SAP đòi 3 mẫu, SOP yêu cầu 5 | Plan/sampling scheme, lot size, dynamic modification, skip status và revision nào đang áp dụng? | Xác minh rule của lot với QA và owner master data, xử lý thay đổi theo quyền |
| Kết quả `20,17 mm` bị hiển thị đạt | Valuation theo mean, single value, tolerances, decimal/rounding hoặc có override? | Đọc rule đã cấu hình; đánh giá rủi ro và quyết định deviation có audit trail |
| Thiết bị ghi `2,017 cm`, SAP ghi `2,017 mm` | UoM conversion hoặc mapping có lỗi? | Xác minh giá trị gốc, chuyển `2,017 cm = 20,17 mm`, sửa kết quả theo quy trình lưu vết |
| Ghi đủ nhưng đặc tính còn mở | Có thiếu required field, user valuation, inspection point, defect link hoặc save bị lỗi? | Kiểm message/status theo MIC và chứng cứ đã lưu |
| Đã UD nhưng hàng vẫn ở quality stock | Stock posting thực sự đã được post, authorization, movement và error log? | Đối chiếu chứng từ stock; xử lý posting theo quy trình, không chỉ đổi mã UD |
| Lot gắn nhầm batch hoặc PO | Trace GR document, batch assignment, material và inspection lot origin | Điều tra nguồn gốc/correction theo MM/QM; không đổi tham chiếu để che dữ liệu sai |
| Bị chặn do thiếu mẫu dù người kiểm báo đủ | Sample record, ID, ngày giờ, duplicate và số lượng mỗi MIC | Kiểm bằng chứng; ghi bổ sung giá trị thiếu thật sự hoặc xử lý ngoại lệ có phê duyệt |

**Một sai khác có thể đến từ nhiều lớp khác nhau.** Ví dụ đặc tính DIA hiển thị “accepted” vì hệ thống được thiết lập tự đánh giá trung bình, trong khi SOP yêu cầu từng mẫu đạt; khi ấy đây là vấn đề **rule/specification và master data**, không thể chữa bằng thao tác kho. Ngược lại, nếu rule đúng mà người đo nhập nhầm `2,017 mm` thay vì `20,17 mm`, phải xử lý **chứng cứ kết quả** và mapping đơn vị, không tự đổi giới hạn MIC.

## 10. Bài tập người học tự giải

Người học sử dụng dữ liệu ở mục 3. Nếu không có SAP sandbox, trình bày bảng `inspection lot × MIC × sample ID × measured value × unit × result status` và bảng quyết định. Các ca **A, B, C là độc lập**, không cộng dồn kết quả hay chứng từ giữa chúng.

### Bài 1 — Ghi kết quả và nhận diện thiếu mẫu

Với dữ liệu ca A:

1. Xác định số mẫu kế hoạch, số mẫu thực có, số kết quả còn thiếu **cho từng MIC** và tỷ lệ hoàn tất.
2. Đánh giá câu “Cả ba mẫu đều trong dung sai nên có thể UD accepted toàn bộ lô” đúng hay sai, nêu lý do.
3. Đề xuất bước làm khi hai mẫu chưa được lấy và bước làm khi mẫu đã lấy/đo nhưng chưa lên SAP.
4. Sau khi đo S04 và S05 theo bảng bổ sung ở mục 5, xác định trạng thái hai MIC theo quy tắc `Ac=0/Re=1`, nêu các kiểm soát còn phải làm trước UD.

### Bài 2 — Tìm mẫu ngoài dung sai và giải thích valuation

Với ca B:

1. Đánh dấu tất cả số đo không đạt, tính độ lệch so với biên gần nhất và kết luận trạng thái `MIC-DIA`, `MIC-HGT` theo rule bài tập.
2. Tính trung bình DIA và giải thích vì sao trung bình nằm trong dung sai vẫn **không làm S03 đạt**.
3. Viết sáu trường tối thiểu của một defect record/quality notification cần liên kết với lô và nhà cung cấp.
4. Phân biệt ba quyết định: giữ lô để điều tra; trả lô cho supplier; sàng lọc 100% rồi xử lý phần đạt/không đạt. Điều kiện và bằng chứng nào phải có trước mỗi cách?

### Bài 3 — Đồng thời thiếu mẫu và có ngoại lệ

Với ca C, lập một bản ghi sự cố thể hiện **hai trạng thái chưa hoàn tất** và **ngoại lệ đã phát hiện**. Hãy giải thích tại sao không được chờ đo đủ năm mẫu mới báo cáo `20,17 mm`, nhưng cũng không được bỏ qua phần thiếu mẫu nếu không có stopping rule chính thức.

### Bài 4 — Đối chiếu tài liệu nguồn đến stock

1. Ghi chuỗi khóa từ PO/item đến GR, inspection lot, batch, MIC result, UD và material document stock posting.
2. Lập bảng số lượng stock trước UD trong case và, nếu QA đã sàng lọc 100% theo giả định `480/20`, tính ba stock type sau posting. Giải thích tại sao tỷ lệ `1/5` mẫu ngoài dung sai **không cho phép suy ra 100 EA hỏng trong lô 500 EA**.
3. Nêu khi nào có thể phát sinh tác động FI/CO và khi nào chưa có cơ sở ghi nhận chi phí chỉ từ kết quả kiểm.

### Bài 5 — Điều tra nguyên nhân sai lệch dữ liệu

Thiết bị lưu `2,017 cm` cho S03 nhưng SAP hiển thị `2,017 mm`; một báo cáo khác cho rằng đặc tính đạt. Hãy kiểm conversion, precision, MIC rule và log nhập kết quả. Nêu thứ tự sửa lỗi và cách bảo toàn audit trail để không làm mất phép đo gốc.

## 11. Đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở đáp án mẫu sau khi hoàn tất bài tập</summary>

### Bài 1

- Cỡ mẫu yêu cầu **5**, thực tế đã lấy **3**, thiếu **2 mẫu**. `MIC-DIA = 3/5 = 60%`, `MIC-HGT = 3/5 = 60%`; còn thiếu **2 giá trị mỗi MIC**, tổng cộng **4 phép đo riêng** theo thiết kế của case.
- Chưa thể kết luận lot accepted dù `0/3` phép đo của mỗi đặc tính bị lỗi: bằng chứng chưa bao phủ đủ cỡ mẫu theo rule. Không nhập hai giá trị tự đặt để “đủ năm”.
- Khi S04, S05 được lấy/đo thật và cho kết quả DIA `20,04; 19,99 mm`, HGT `12,00; 11,97 mm`, cả hai MIC đạt `5/5`, số lỗi **0** theo `Ac=0/Re=1`. Vẫn cần kiểm các đặc tính/kiểm tra khác, quyền và quy trình UD.

### Bài 2

- DIA S03=`20,17 mm` vượt giới hạn trên `20,10 mm` đúng **`0,07 mm`**; các giá trị DIA khác và cả năm HGT đều đạt.
- DIA có `1/5` lỗi nên **rejected** theo `Ac=0/Re=1`, HGT có `0/5` lỗi nên **accepted**. Trung bình DIA=`20,032 mm` trong giới hạn nhưng không xóa một single result không đạt.
- Defect record tối thiểu: inspection lot `100000029006`, sample `S03`, MIC `MIC-DIA`, spec `19,90–20,10 mm`, actual `20,17 mm`, ngày/thiết bị/người đo, batch `B-261005` và PO supplier; tùy quy trình bổ sung severity, containment, owner, RCA/CAPA.
- Giữ lô/containment là bước đầu; return, sorting, rework, scrap hoặc chấp nhận ngoại lệ phải có đánh giá, người duyệt và nghiệp vụ stock tương ứng. Không kết luận cả 500 EA vật lý hỏng từ mẫu `1/5`.

### Bài 3

- DIA và HGT còn **thiếu hai kết quả mỗi đặc tính**; đồng thời DIA S03 đã có ngoại lệ `+0,07 mm`. Cần lập defect/containment ngay, xác minh stopping rule và quyết định xử lý mẫu còn thiếu; không đánh dấu accepted.

### Bài 4

- Chuỗi truy vết: `4500017290/10` → GR `5000029001` → lot `100000029006` → `CAP-20-A/P100/B-261005` → sample `S01`–`S05` và MIC result → characteristic valuation → UD → stock posting material document.
- Trước xử lý, stock của lot giả định `500 EA` quality inspection, `0 EA` unrestricted, `0 EA` blocked. Nếu có **kết quả sorting 100% riêng** `480 EA` đạt, `20 EA` không đạt, được duyệt và post đúng, stock mới tương ứng `0/480/20 EA`. `1/5` là tỷ lệ mẫu quan sát, không phải chứng cứ chứng minh đúng `100/500 EA` vật tư hỏng.
- Kết quả measurement/defect tự nó không tạo chi phí FI/CO. Cần chứng từ thực tế cho stock posting, return, scrap, rework, price adjustment hoặc nghiệp vụ kế toán liên quan.

### Bài 5

- `2,017 cm × 10 = 20,17 mm`; nếu trường kết quả yêu cầu `mm`, giá trị nhập `2,017 mm` là lỗi conversion. So sánh raw record với sample ID, interface/unit mapping, data validation và revision/spec của MIC. Giữ bản ghi gốc cùng lịch sử sửa; không dùng giá trị sai đơn vị để cho lot accepted.

</details>

## 12. Checklist nghiệm thu khi đóng một inspection lot

- [ ] Đã đối chiếu đúng material, plant, batch, PO/GR, inspection lot, lot quantity và trạng thái liên quan.
- [ ] Đã kiểm inspection plan, MIC, specification, UoM, revision, validity date và sample determination áp dụng **cho chính lô**.
- [ ] Số mẫu vật lý, sample ID và số single results của từng MIC đã được kiểm; thiếu mẫu/thiếu kết quả được giải thích và xử lý theo SOP.
- [ ] Giá trị đo gốc được giữ nguyên và có thể truy đến người đo, thiết bị, timestamp, phiếu mẫu hoặc interface/LIMS.
- [ ] Mỗi giá trị ngoài dung sai được đánh dấu, đánh giá theo rule cấu hình, ghi defect/notification và containment khi cần.
- [ ] Không dùng trung bình để che lỗi đơn lẻ khi rule yêu cầu từng phép đo đạt; cũng không áp một rule giả định cho mọi tenant.
- [ ] Valuation của các đặc tính và tình trạng hoàn tất kiểm được đối chiếu trước bước UD.
- [ ] Usage decision có mã, lý do, người duyệt và bằng chứng về disposition/ngoại lệ nếu có.
- [ ] Sau UD, các stock postings thực tế được kiểm theo material document, batch, stock type, số lượng và posting date; không chỉ nhìn trạng thái QM.
- [ ] Nếu có ảnh hưởng đến mua hàng, logistics, chi phí chất lượng hoặc FI/CO, từng số liệu được nối với chứng từ thực và fiscal period phù hợp.
- [ ] Không còn mismatch giữa dữ liệu chủ, kết quả phòng kiểm, hồ sơ lot, defect/notification và trạng thái kho chưa được giải thích.

**Nguyên tắc quyết định:** mỗi đặc tính phải có kết quả đúng mẫu, đúng giới hạn và đúng quy tắc đánh giá; thiếu mẫu phải để lại dấu vết chưa hoàn tất, còn kết quả ngoài dung sai cần được phản ánh trung thực và xử lý có thẩm quyền. Chỉ dùng **usage decision và chứng từ kho thực tế** để xác nhận hàng được phép sử dụng hay đã chuyển trạng thái. 
